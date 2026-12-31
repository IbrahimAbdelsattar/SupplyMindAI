import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { consumeSSE } from '@/lib/stream';

/**
 * The text of one field in a JSON reply that is still being written, so people
 * read sentences while they wait and never see raw JSON.
 */
export function partialField(json: string, field: string): string {
  const match = new RegExp(`"${field}"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)`, 's').exec(json);
  if (!match) return '';
  // A \\uXXXX escape may have arrived only in part.
  const text = match[1].replace(/\\u[0-9a-fA-F]{0,3}$/, '').replace(/\n/g, '\\n');
  try {
    return JSON.parse(`"${text}"`);
  } catch {
    return '';
  }
}

interface Options {
  endpoint: string;
  payload: Record<string, unknown>;
  /** Where the last result is kept in this browser; include everything it depends on. */
  cacheKey: string;
  /** The field that can be shown while the reply is being written. */
  previewField: string;
}

interface Stored<T> {
  result: T;
  elapsedMs: number | null;
}

function readStored<T>(cacheKey: string): Stored<T> | null {
  try {
    return JSON.parse(localStorage.getItem(cacheKey) ?? 'null');
  } catch {
    return null;
  }
}

/** Runs one streamed AI analysis at a time and remembers its last result. */
export function useAiAnalysis<T>({ endpoint, payload, cacheKey, previewField }: Options) {
  const { t, i18n } = useTranslation();
  const [stored, setStored] = useState<Stored<T> | null>(() => readStored<T>(cacheKey));
  const [status, setStatus] = useState<string | null>(null);
  const [raw, setRaw] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);

  // Another product, period or language: show what is known about it and drop the running request.
  useEffect(() => {
    setStored(readStored<T>(cacheKey));
    setStatus(null);
    setRaw('');
    setError(null);
    setIsStreaming(false);
    return () => controllerRef.current?.abort();
  }, [cacheKey]);

  const start = useCallback(async () => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const current = () => !controller.signal.aborted;

    setStored(null);
    setRaw('');
    setError(null);
    setStatus(t('ai:status.starting'));
    setIsStreaming(true);

    const outcome = await consumeSSE<T>(endpoint, {
      body: JSON.stringify({ ...payload, language: i18n.language.startsWith('ar') ? 'ar' : 'en' }),
      signal: controller.signal,
      callbacks: {
        onStatus: (code, message) => current() && setStatus(t(`ai:status.${code}`, message)),
        onToken: (text) => current() && setRaw((previous) => previous + text),
        onError: (code) => current() && setError(t(`ai:errors.${code}`)),
      },
    });
    if (!current()) return;

    setIsStreaming(false);
    if (outcome.ok && outcome.result) {
      const finished = { result: outcome.result, elapsedMs: outcome.elapsed_ms ?? null };
      setStored(finished);
      try {
        localStorage.setItem(cacheKey, JSON.stringify(finished));
      } catch {
        // Storage is full or blocked; the result is still on screen.
      }
    } else if (outcome.ok) {
      setError(t('ai:errors.failed'));
    }
  }, [endpoint, payload, cacheKey, t, i18n.language]);

  return {
    result: stored?.result ?? null,
    elapsedMs: stored?.elapsedMs ?? null,
    status,
    preview: isStreaming ? partialField(raw, previewField) : '',
    error,
    isStreaming,
    start,
  };
}
