import React, { createContext, useContext, useCallback, useEffect, useState, useRef } from 'react';
import { fetchApi, getAuthBaseUrl } from '@/lib/api';
import {
  USER_KEY,
  clearSession,
  getAccessToken,
  getAuthToken,
  getRefreshToken,
  getTokenExpiry,
  onAuthEvent,
  refreshSession,
  storeTokens,
} from '@/lib/auth';

export type AppRole = 'admin' | 'manager' | 'analyst' | 'viewer';

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  role: AppRole;
  /** Still on a temporary password: the API refuses everything until it is replaced. */
  mustChangePassword?: boolean;
}

interface AuthContextType {
  user: AuthUser | null;
  userRole: AppRole | null;
  isDomainValid: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
  getToken: () => Promise<string | null>;
  refreshAccessToken: () => Promise<string | null>;
}

function loadStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuthContext = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuthContext must be used within AuthContextProvider');
  }
  return context;
};

export const AuthContextProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUserState] = useState<AuthUser | null>(loadStoredUser);
  const [isLoading, setIsLoading] = useState(true);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Refresh a minute before the access token expires.
  const scheduleRefresh = useCallback(() => {
    if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    const expiresAt = getTokenExpiry(getAccessToken() ?? '');
    if (expiresAt === null) return;

    const delayMs = Math.max((expiresAt - 60) * 1000 - Date.now(), 5000);
    refreshTimerRef.current = setTimeout(() => void refreshSession(), delayMs);
  }, []);

  const refreshAccessToken = useCallback(
    async () => ((await refreshSession()) === 'ok' ? getAccessToken() : null),
    [],
  );

  // lib/auth owns the tokens; mirror what happens there into React state.
  useEffect(
    () =>
      onAuthEvent((event) => {
        if (event === 'token-refreshed') {
          scheduleRefresh();
        } else if (event === 'session-cleared') {
          if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
          setUserState(null);
        } else {
          setUserState((prev) => {
            if (!prev || prev.mustChangePassword) return prev;
            const next = { ...prev, mustChangePassword: true };
            localStorage.setItem(USER_KEY, JSON.stringify(next));
            return next;
          });
        }
      }),
    [scheduleRefresh],
  );

  // On mount: validate the stored session, refreshing it if it has expired
  useEffect(() => {
    if (getTokenExpiry(getAccessToken() ?? '') === null || !loadStoredUser()) {
      clearSession();
      setUserState(null);
      setIsLoading(false);
      return;
    }

    getAuthToken().finally(() => {
      scheduleRefresh();
      setIsLoading(false);
    });
    return () => {
      if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    };
  }, [scheduleRefresh]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await fetch(`${getAuthBaseUrl()}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      let err: { detail?: string | { message?: string } | { msg?: string }[]; message?: string };
      try {
        err = await res.json();
      } catch {
        err = { detail: 'Login failed' };
      }
      
      console.error('[Login Failed Details]:', err);
      
      let errorMsg = 'Login failed';
      if (err && err.detail) {
        if (typeof err.detail === 'string') {
          errorMsg = err.detail;
        } else if (Array.isArray(err.detail)) {
          errorMsg = err.detail.map((e) => e.msg || JSON.stringify(e)).join(', ');
        } else if (typeof err.detail === 'object') {
          errorMsg = err.detail.message || JSON.stringify(err.detail);
        }
      } else if (err && err.message) {
        errorMsg = err.message;
      }
      
      throw new Error(errorMsg);
    }

    const data = await res.json();
    const authUser: AuthUser = {
      id: data.user.id,
      email: data.user.email,
      name: data.user.name,
      role: data.user.role as AppRole,
      mustChangePassword: Boolean(data.must_change_password),
    };

    storeTokens(data.access_token, data.refresh_token);
    localStorage.setItem(USER_KEY, JSON.stringify(authUser));
    setUserState(authUser);

    scheduleRefresh();
  }, [scheduleRefresh]);

  const logout = useCallback(async () => {
    const refreshToken = getRefreshToken();

    // Best-effort server-side logout (blacklist refresh token)
    if (refreshToken) {
      try {
        await fetch(`${getAuthBaseUrl()}/auth/logout`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
      } catch { /* ignore — local cleanup still happens */ }
    }

    clearSession();
  }, []);

  const email = user?.email;
  const changePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    if (!email) throw new Error('Not signed in');
    await fetchApi('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    // Changing the password revokes every refresh token, so start a new session.
    try {
      await login(email, newPassword);
    } catch {
      clearSession(); // password was changed; ProtectedRoute sends the user to /login
    }
  }, [email, login]);

  return (
    <AuthContext.Provider
      value={{
        user,
        userRole: user?.role ?? null,
        isDomainValid: true,
        isLoading,
        login,
        logout,
        changePassword,
        getToken: getAuthToken,
        refreshAccessToken,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};
