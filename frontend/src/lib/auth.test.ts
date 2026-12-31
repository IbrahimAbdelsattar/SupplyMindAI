import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';
import { fetchApi } from './api';
import { getAuthToken, getTokenExpiry, onAuthEvent, refreshSession, storeTokens } from './auth';
import { consumeSSE } from './stream';

const now = () => Math.floor(Date.now() / 1000);

function jwt(exp: number, extra: Record<string, unknown> = {}) {
  const bytes = new TextEncoder().encode(JSON.stringify({ exp, ...extra }));
  const body = btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  return `h.${body}.s`;
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const expired = () => jwt(now() - 10);
const fresh = () => jwt(now() + 900, { fresh: true });

let fetchMock: ReturnType<typeof vi.fn>;
let events: string[];
let stopListening: () => void;

beforeEach(() => {
  localStorage.clear();
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  events = [];
  stopListening = onAuthEvent((event) => events.push(event));
});

afterEach(() => {
  stopListening();
  vi.unstubAllGlobals();
});

/** Route mock calls: /auth/refresh to one handler, everything else to another. */
function serve(refresh: () => Response, api: (token: string | undefined) => Response) {
  fetchMock.mockImplementation(async (url: string, init: { headers: Record<string, string> }) =>
    url.endsWith('/auth/refresh') ? refresh() : api(init.headers.Authorization?.replace('Bearer ', '')),
  );
}
const refreshCalls = () => fetchMock.mock.calls.filter(([url]) => url.endsWith('/auth/refresh')).length;

describe('session refresh', () => {
  it('decodes base64url payloads', () => {
    const token = jwt(123, { name: '>>>???ÿÿ~~ إبراهيم' });
    expect(token).toMatch(/[-_]/);
    expect(getTokenExpiry(token)).toBe(123);
    expect(getTokenExpiry('garbage')).toBeNull();
  });

  it('exchanges the single-use token once for all concurrent callers', async () => {
    const next = fresh();
    storeTokens(expired(), 'r1');
    serve(() => json({ access_token: next, refresh_token: 'r2' }), (token) => json({ ok: token === next }));

    const results = await Promise.all([
      getAuthToken(),
      refreshSession(),
      fetchApi('/a'),
      fetchApi('/b'),
      consumeSSE('/c', { method: 'POST' }),
    ]);

    expect(refreshCalls()).toBe(1);
    expect(results.slice(0, 4)).toEqual([next, 'ok', { ok: true }, { ok: true }]);
    expect(localStorage.getItem('sm_refresh_token')).toBe('r2');
  });

  it('uses the token another tab already obtained', async () => {
    const stale = expired();
    storeTokens(fresh(), 'r2');
    expect(await refreshSession(stale)).toBe('ok');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('ends the session when the refresh token is rejected', async () => {
    storeTokens(expired(), 'r1');
    serve(() => json({}, 401), () => json({}, 401));
    await expect(fetchApi('/a')).rejects.toThrow('Session expired');
    expect(localStorage.getItem('sm_refresh_token')).toBeNull();
    expect(events).toEqual(['session-cleared']);
  });

  it('keeps the session through a server outage', async () => {
    storeTokens(expired(), 'r1');
    serve(() => json({}, 503), () => json({}, 401));
    await expect(fetchApi('/a')).rejects.toThrow('Could not verify');
    expect(localStorage.getItem('sm_refresh_token')).toBe('r1');
    expect(events).toEqual([]);
  });

  it('does not resurrect a session that was signed out mid-refresh', async () => {
    storeTokens(expired(), 'r1');
    serve(() => {
      localStorage.clear();
      return json({ access_token: fresh(), refresh_token: 'r2' });
    }, () => json({}));
    expect(await refreshSession()).toBe('unavailable');
    expect(localStorage.getItem('sm_access_token')).toBeNull();
  });

  it('announces a required password change', async () => {
    storeTokens(fresh(), 'r1');
    serve(() => json({}), () => json({ detail: 'Password change required' }, 403));
    await expect(fetchApi('/a')).rejects.toThrow('Password change required');
    expect(events).toEqual(['password-change-required']);
  });
});

describe('consumeSSE', () => {
  const callbacks = () => ({ onError: vi.fn(), onDone: vi.fn(), onResult: vi.fn() });
  beforeEach(() => storeTokens(fresh(), 'r1'));

  it('refreshes on 401 and carries on', async () => {
    const next = jwt(now() + 1800);
    serve(
      () => json({ access_token: next, refresh_token: 'r2' }),
      (token) => (token === next ? new Response('event: result\ndata: {"x":1}\n\n') : json({}, 401)),
    );
    const cb = callbacks();
    expect(await consumeSSE('/s', { callbacks: cb })).toMatchObject({ ok: true, result: { x: 1 } });
    expect(cb.onError).not.toHaveBeenCalled();
  });

  it.each([
    ['an HTTP failure', () => json({ detail: 'nope' }, 403)],
    ['an error event', () => new Response('event: error\ndata: {"message":"boom"}\n\n')],
  ])('reports %s exactly once', async (_, respond) => {
    serve(() => json({}), respond);
    const cb = callbacks();
    expect((await consumeSSE('/s', { callbacks: cb })).ok).toBe(false);
    expect(cb.onError).toHaveBeenCalledTimes(1);
    expect(cb.onDone).toHaveBeenCalledTimes(1);
  });

  it('cancels the download when the stream stalls', async () => {
    const cancel = vi.fn();
    serve(() => json({}), () => new Response(new ReadableStream({ cancel })));
    const cb = callbacks();
    await consumeSSE('/s', { heartbeatMs: 20, callbacks: cb });
    expect(cancel).toHaveBeenCalled();
    expect(cb.onError).toHaveBeenCalledWith('network', expect.stringContaining('stalled'));
  });

  it('stops without reporting an error when the caller aborts', async () => {
    const controller = new AbortController();
    fetchMock.mockImplementation((_url: string, init: RequestInit) => new Promise((_, reject) => {
      init.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
      controller.abort();
    }));
    const cb = callbacks();
    expect((await consumeSSE('/s', { signal: controller.signal, callbacks: cb })).ok).toBe(false);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(cb.onError).not.toHaveBeenCalled();
  });
});
