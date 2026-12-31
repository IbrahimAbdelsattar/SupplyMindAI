/**
 * SSE (Server-Sent Events) consumer for POST-based streaming endpoints.
 *
 * Uses fetch + ReadableStream instead of EventSource because EventSource
 * doesn't support POST requests or custom Authorization headers.
 *
 * Features:
 * - Automatic retry on network errors and 5xx responses (up to 2 retries)
 * - Heartbeat timeout: detects stalled streams (no data for 30s)
 * - AbortController timeout per attempt (default 120s)
 * - Honours a caller-supplied AbortSignal
 * - Refreshes an expired session on 401 and retries once
 * - Exponential backoff between retries (1s, 2s)
 *
 * Usage:
 *   const result = await consumeSSE('/insights/generate/stream', {
 *     method: 'POST',
 *     body: JSON.stringify({ product_id: 'MX_IND' }),
 *     onToken: (text) => setBuffer(prev => prev + text),
 *     onStatus: (code, message) => setStatus(message),
 *     onResult: (data) => setResult(data),
 *     onError: (code) => setError(t(`ai:errors.${code}`)),
 *   });
 */

import { getApiBaseUrl } from './api';
import { authorizedFetch } from './auth';

/** Why a stream failed, as a key under `ai:errors`. */
export type SSEErrorCode = 'blocked' | 'unavailable' | 'failed' | 'network' | 'busy' | 'forbidden';

const SERVER_CODES: readonly string[] = ['blocked', 'unavailable', 'failed'];

function httpErrorCode(status: number): SSEErrorCode {
  if (status === 429) return 'busy';
  if (status === 401 || status === 403) return 'forbidden';
  return RETRYABLE_HTTP_CODES.has(status) ? 'network' : 'failed';
}

export interface SSECallbacks<T = Record<string, unknown>> {
  /** Called when the stream starts (before first event). */
  onStart?: () => void;
  /** Called for each 'status' event; translate by `code`, the message is English. */
  onStatus?: (code: string, message: string) => void;
  /** Called for each 'token' event with the incremental text. */
  onToken?: (text: string) => void;
  /** Called once when the final 'result' event arrives with parsed JSON. */
  onResult?: (data: T) => void;
  /** Called once if the stream fails, whether by an 'error' event, HTTP status, network or stall. */
  onError?: (code: SSEErrorCode, message: string) => void;
  /** Called once when the 'done' event arrives (always fires, even on error). */
  onDone?: (meta?: { elapsed_ms?: number }) => void;
}

export interface SSEResult<T = Record<string, unknown>> {
  ok: boolean;
  result?: T;
  error?: string;
  elapsed_ms?: number;
}

export interface SSEOptions<T = Record<string, unknown>> extends Omit<RequestInit, 'headers'> {
  callbacks?: SSECallbacks<T>;
  /** Max retry attempts on network/5xx errors (default: 2). */
  retries?: number;
  /** Per-attempt timeout in ms (default: 120000 = 2 min). */
  timeoutMs?: number;
  /** Stall timeout — no data arriving for this long triggers retry (default: 30000 = 30s). */
  heartbeatMs?: number;
}

const RETRYABLE_HTTP_CODES = new Set([502, 503, 504]);

function isRetryableError(err: unknown): boolean {
  if (err instanceof TypeError) {
    // fetch throws TypeError on network failure (DNS, connection refused, etc.)
    return true;
  }
  return false;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Internal: perform a single SSE fetch attempt with heartbeat timeout.
 */
async function attemptSSE<T>(
  url: string,
  headers: Record<string, string>,
  body: string | undefined,
  timeoutMs: number,
  heartbeatMs: number,
  callbacks: SSECallbacks<T> | undefined,
  signal: AbortSignal | null | undefined,
): Promise<{ result?: T; error?: string; code?: SSEErrorCode; elapsed_ms?: number; httpStatus?: number; retryable?: boolean }> {
  const controller = new AbortController();
  const timeout = setTimeout(
    () => controller.abort(new Error(`Timed out after ${timeoutMs / 1000}s`)),
    timeoutMs,
  );
  const forwardAbort = () => controller.abort(signal?.reason);
  if (signal?.aborted) forwardAbort();
  signal?.addEventListener('abort', forwardAbort);
  const cleanup = () => {
    clearTimeout(timeout);
    signal?.removeEventListener('abort', forwardAbort);
  };

  let response: Response;
  try {
    response = await authorizedFetch(url, {
      method: 'POST',
      headers,
      body,
      signal: controller.signal,
    });
  } catch (err) {
    cleanup();
    const retryable = isRetryableError(err);
    return {
      error: `Network error: ${err instanceof Error ? err.message : String(err)}`,
      code: 'network',
      retryable,
    };
  }

  if (!response.ok) {
    cleanup();
    const errBody = await response.text().catch(() => '');
    const retryable = RETRYABLE_HTTP_CODES.has(response.status);
    return {
      error: `HTTP ${response.status}: ${errBody || response.statusText}`,
      code: errBody.includes('"error":"blocked"') && response.status === 400 ? 'blocked' : httpErrorCode(response.status),
      httpStatus: response.status,
      retryable,
    };
  }

  const reader = response.body?.getReader();
  if (!reader) {
    cleanup();
    return { error: 'Response body is not readable', retryable: false };
  }

  const decoder = new TextDecoder();
  let buffer = '';
  let finalResult: T | undefined;
  let finalError: string | undefined;
  let finalCode: SSEErrorCode | undefined;
  let elapsedMs: number | undefined;

  // Heartbeat timer: reset on every data arrival, fires if no data for heartbeatMs
  let heartbeatTimer: ReturnType<typeof setTimeout> | undefined;
  let stallReject: ((reason: Error) => void) | undefined;
  const stallPromise = new Promise<never>((_, reject) => {
    stallReject = reject;
  });

  function resetHeartbeat() {
    if (heartbeatTimer) clearTimeout(heartbeatTimer);
    heartbeatTimer = setTimeout(() => {
      stallReject?.(new Error(`Stream stalled — no data for ${heartbeatMs / 1000}s`));
    }, heartbeatMs);
  }

  resetHeartbeat();

  try {
    // Race between reader and stall detection
    const readLoop = (async () => {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        resetHeartbeat();
        buffer += decoder.decode(value, { stream: true });

        // Process complete SSE events (separated by double newline)
        const events = buffer.split('\n\n');
        buffer = events.pop() ?? ''; // Keep incomplete last chunk

        for (const raw of events) {
          if (!raw.trim()) continue;

          let eventType = '';
          let eventData = '';

          for (const line of raw.split('\n')) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim();
            } else if (line.startsWith('data: ')) {
              eventData = line.slice(6);
            }
          }

          if (!eventType || !eventData) continue;

          let parsed: Record<string, unknown> = {};
          try {
            parsed = JSON.parse(eventData);
          } catch {
            parsed = { text: eventData };
          }

          switch (eventType) {
            case 'status':
              callbacks?.onStatus?.((parsed.code as string) ?? '', (parsed.message as string) ?? '');
              break;
            case 'token':
              callbacks?.onToken?.((parsed.text as string) ?? '');
              break;
            case 'result':
              finalResult = parsed as T;
              callbacks?.onResult?.(finalResult);
              break;
            case 'error':
              finalError = (parsed.message as string) ?? 'Unknown error';
              finalCode = SERVER_CODES.includes(parsed.code as string) ? (parsed.code as SSEErrorCode) : 'failed';
              break;
            case 'done':
              elapsedMs = (parsed.elapsed_ms as number) ?? undefined;
              break;
          }
        }
      }
    })();

    readLoop.catch(() => {}); // if the stall wins, cancelling the reader settles this later
    await Promise.race([readLoop, stallPromise]);
  } catch (err) {
    finalError = err instanceof Error ? err.message : String(err);
    finalCode = 'network';
    // Stop the download; releasing the lock alone leaves the connection open.
    await reader.cancel().catch(() => {});
  } finally {
    if (heartbeatTimer) clearTimeout(heartbeatTimer);
    cleanup();
    reader.releaseLock();
  }

  return {
    result: finalResult,
    error: finalError,
    code: finalCode,
    elapsed_ms: elapsedMs,
    retryable: false, // stalled streams should not auto-retry (partial data may exist)
  };
}

/**
 * Consume a POST-based SSE stream from the backend with automatic retry.
 *
 * @param endpoint - API path (e.g. '/insights/generate/stream')
 * @param options  - fetch options (method, body, headers) + SSECallbacks + retry config
 * @returns        - Promise that resolves with the final result or error
 */
export async function consumeSSE<T = Record<string, unknown>>(
  endpoint: string,
  options: SSEOptions<T> = {},
): Promise<SSEResult<T>> {
  const {
    callbacks,
    retries = 2,
    timeoutMs = 120_000,
    heartbeatMs = 30_000,
    signal,
    ...fetchOptions
  } = options;
  const { onStart, onDone } = callbacks ?? {};

  const headers = { 'Content-Type': 'application/json' };

  const url = `${getApiBaseUrl()}${endpoint}`;
  const body = fetchOptions.body as string | undefined;

  onStart?.();

  let lastError = '';
  let lastCode: SSEErrorCode = 'failed';

  for (let attempt = 0; attempt <= retries; attempt++) {
    if (attempt > 0) {
      const backoffMs = 1000 * Math.pow(2, attempt - 1); // 1s, 2s
      callbacks?.onStatus?.('reconnecting', 'Reconnecting...');
      await sleep(backoffMs);
      if (signal?.aborted) break;
    }

    const result = await attemptSSE<T>(url, headers, body, timeoutMs, heartbeatMs, callbacks, signal);

    // Success — no error or non-retryable error
    if (!result.error) {
      onDone?.({ elapsed_ms: result.elapsed_ms });
      return {
        ok: true,
        result: result.result,
        elapsed_ms: result.elapsed_ms,
      };
    }

    lastError = result.error;
    lastCode = result.code ?? 'failed';

    // Non-retryable (4xx, stalled with partial data, etc.) — bail immediately
    if (!result.retryable || signal?.aborted) {
      break;
    }
  }

  // An abort is the caller's own doing, not a failure to report back to them.
  if (!signal?.aborted) callbacks?.onError?.(lastCode, lastError);
  onDone?.();
  return { ok: false, error: lastError };
}
