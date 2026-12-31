import { authorizedFetch, getRefreshToken } from './auth';

type ApiFetchOptions = RequestInit & {
  responseType?: 'json' | 'text';
};

export function getApiBaseUrl(): string {
  const envApiUrl = import.meta.env.VITE_API_URL as string | undefined;
  const apiBase = (envApiUrl || '/api/v1').trim();
  return apiBase.replace(/\/$/, '');
}

export function getAuthBaseUrl(): string {
  const envApiUrl = import.meta.env.VITE_API_URL as string | undefined;
  if (envApiUrl && envApiUrl.startsWith('http')) {
    try {
      return new URL(envApiUrl).origin;
    } catch {
      return '';
    }
  }
  return '';
}

export async function fetchApi(endpoint: string, options: ApiFetchOptions = {}) {
  const { responseType = 'json', headers: optionHeaders, ...fetchOptions } = options;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(optionHeaders as Record<string, string> | undefined),
  };

  // Auth endpoints live at /auth on the backend (not under /api/v1).
  // All other endpoints use the configured API base URL.
  const url = endpoint.startsWith('/auth')
    ? `${getAuthBaseUrl()}${endpoint}`
    : `${getApiBaseUrl()}${endpoint}`;

  const response = await authorizedFetch(url, { ...fetchOptions, headers });

  if (!response.ok) {
    // The session is only over if it was cleared. A 401 while the refresh
    // endpoint is unreachable must not log the user out.
    if (response.status === 401) {
      throw new Error(
        getRefreshToken()
          ? 'Could not verify your session. Please try again.'
          : 'Session expired. Please log in again.',
      );
    }
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || `API error: ${response.status}`);
  }

  if (response.status === 204) {
    return null;
  }

  if (responseType === 'text') {
    return response.text();
  }

  return response.json();
}

export async function apiFetch<T>(endpoint: string, options: ApiFetchOptions = {}): Promise<T> {
  return fetchApi(endpoint, options) as Promise<T>;
}
