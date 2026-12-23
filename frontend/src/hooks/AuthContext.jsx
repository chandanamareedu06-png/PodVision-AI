import { createContext, useCallback, useEffect, useMemo, useState } from 'react';
import {
  clearAuthToken,
  fetchCurrentUser,
  getAuthToken,
  loginUser,
  logoutUser,
  registerUser,
  setUnauthorizedHandler,
} from '../services/index.js';

export const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => getAuthToken());
  const [isLoading, setIsLoading] = useState(() => Boolean(getAuthToken()));
  const [sessionError, setSessionError] = useState(null);

  const resetSession = useCallback(() => {
    clearAuthToken();
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      resetSession();
      setSessionError('Your session expired. Please sign in again.');
    });

    return () => setUnauthorizedHandler(null);
  }, [resetSession]);

  const refreshUser = useCallback(
    async ({ signal } = {}) => {
      const storedToken = getAuthToken();
      if (!storedToken) {
        setUser(null);
        setToken(null);
        setIsLoading(false);
        return null;
      }

      setIsLoading(true);
      setSessionError(null);

      try {
        const result = await fetchCurrentUser({ signal });
        setToken(storedToken);
        setUser(result.user);
        return result.user;
      } catch (err) {
        if (err?.name === 'AbortError') return null;

        if (err?.status === 401 || err?.status === 403) {
          resetSession();
        } else {
          setUser(null);
          setSessionError(err?.message || 'Could not verify your current session.');
        }
        return null;
      } finally {
        setIsLoading(false);
      }
    },
    [resetSession]
  );

  useEffect(() => {
    if (!getAuthToken()) {
      setIsLoading(false);
      return;
    }

    const controller = new AbortController();
    refreshUser({ signal: controller.signal });
    return () => controller.abort();
  }, [refreshUser]);

  const login = useCallback(async (credentials) => {
    setSessionError(null);
    const result = await loginUser(credentials);
    if (!result.token) {
      throw new Error(
        'Login succeeded, but the backend did not return an auth token. Verify the auth response format with Member 2.'
      );
    }

    setToken(result.token);
    if (result.user) {
      setUser(result.user);
      return result;
    }

    const profile = await fetchCurrentUser();
    setUser(profile.user);
    return { ...result, user: profile.user };
  }, []);

  const register = useCallback(async (payload) => {
    setSessionError(null);
    const result = await registerUser(payload);

    if (result.token) {
      setToken(result.token);
      if (result.user) {
        setUser(result.user);
        return { ...result, autoAuthenticated: true };
      }
      const profile = await fetchCurrentUser();
      setUser(profile.user);
      return { ...result, user: profile.user, autoAuthenticated: true };
    }

    return { ...result, autoAuthenticated: false };
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Token is already cleared in authService.logoutUser() finally block.
    } finally {
      resetSession();
      setSessionError(null);
    }
  }, [resetSession]);

  const value = useMemo(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(user && token),
      isLoading,
      sessionError,
      clearSessionError: () => setSessionError(null),
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, token, isLoading, sessionError, login, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
