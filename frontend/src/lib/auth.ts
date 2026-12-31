/**
 * Session storage and token refresh.
 *
 * Refresh tokens are single use: the backend revokes one as soon as it is
 * exchanged. Everything that needs a fresh token must therefore go through
 * refreshSession(), or two callers will race and log the user out.
 */
import { getAuthBaseUrl } from './api';

const ACCESS_TOKEN_KEY = 'sm_access_token';
const REFRESH_TOKEN_KEY = 'sm_refresh_token';
export const USER_KEY = 'sm_user';

/** Must match PASSWORD_CHANGE_REQUIRED in backend/auth/dependencies.py. */
const PASSWORD_CHANGE_REQUIRED = 'Password change required';

/** `invalid`: log in again. `unavailable`: server/network trouble, session may still be good. */
export type RefreshOutcome = 'ok' | 'invalid' | 'unavailable';

type AuthEvent = 'token-refreshed' | 'session-cleared' | 'password-change-required';

const listeners = new Set<(event: AuthEvent) => void>();

export function onAuthEvent(listener: (event: AuthEvent) => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function emit(event: AuthEvent) {
  listeners.forEach((listener) => listener(event));
}

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function storeTokens(access: string, refresh: string) {
  localStorage.setItem(ACCESS_TOKEN_KEY, access);
  localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
}

export function clearSession() {
  const hadSession = [ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY, USER_KEY].some(
    (key) => localStorage.getItem(key) !== null,
  );
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  if (hadSession) emit('session-cleared');
}

/** Read the `exp` claim (seconds). JWTs are base64url, which atob() alone rejects. */
export function getTokenExpiry(token: string): number | null {
  try {
    const base64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const bytes = Uint8Array.from(atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, '=')), (c) =>
      c.charCodeAt(0),
    );
    const { exp } = JSON.parse(new TextDecoder().decode(bytes));
    return typeof exp === 'number' ? exp : null;
  } catch {
    return null;
  }
}

function isUsable(token: string | null): token is string {
  const expiry = token ? getTokenExpiry(token) : null;
  return expiry !== null && expiry > Date.now() / 1000;
}

async function exchangeRefreshToken(staleToken: string | null): Promise<RefreshOutcome> {
  // Another tab may have refreshed while we waited for the lock.
  const current = getAccessToken();
  if (current !== staleToken && isUsable(current)) return 'ok';

  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    clearSession();
    return 'invalid';
  }

  try {
    const res = await fetch(`${getAuthBaseUrl()}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    // Signed out, or signed in as someone else, while the request was in flight.
    if (getRefreshToken() !== refreshToken) {
      return isUsable(getAccessToken()) ? 'ok' : 'unavailable';
    }
    if (res.status === 401) {
      clearSession();
      return 'invalid';
    }
    if (!res.ok) return 'unavailable';

    const data = await res.json(); // throws if a proxy answered with HTML
    storeTokens(data.access_token, data.refresh_token);
    emit('token-refreshed');
    return 'ok';
  } catch {
    return 'unavailable';
  }
}

let inFlight: Promise<RefreshOutcome> | null = null;

/**
 * Exchange the refresh token, at most once at a time across all tabs.
 * @param staleToken the access token that was rejected or has expired
 */
export function refreshSession(staleToken: string | null = getAccessToken()): Promise<RefreshOutcome> {
  if (!inFlight) {
    const run = () => exchangeRefreshToken(staleToken);
    const locked = navigator.locks
      ? navigator.locks.request('sm-token-refresh', run)
      : run();
    inFlight = Promise.resolve(locked).finally(() => {
      inFlight = null;
    });
  }
  return inFlight;
}

/** Get a valid access token, refreshing if expired. Null if not authenticated. */
export async function getAuthToken(): Promise<string | null> {
  const token = getAccessToken();
  if (!token) return null;
  if (isUsable(token)) return token;
  return (await refreshSession(token)) === 'ok' ? getAccessToken() : null;
}

/** fetch() with the Bearer token attached; on 401, refreshes once and retries. */
export async function authorizedFetch(
  url: string,
  init: Omit<RequestInit, 'headers'> & { headers?: Record<string, string> } = {},
): Promise<Response> {
  const send = (token: string | null) =>
    fetch(url, {
      ...init,
      headers: { ...init.headers, ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });

  const token = await getAuthToken();
  let response = await send(token);

  if (response.status === 401 && (await refreshSession(token)) === 'ok') {
    response = await send(getAccessToken());
    if (response.status === 401) clearSession();
  }

  if (response.status === 403) {
    const body = await response.clone().json().catch(() => null);
    if (body?.detail === PASSWORD_CHANGE_REQUIRED) emit('password-change-required');
  }

  return response;
}
