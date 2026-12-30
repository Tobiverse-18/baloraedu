
import AuthContext from './AuthContext.js';

import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react';

import authService from '../services/authService';
import tokenStorage from '../services/tokenStorage';
import { useSchool } from '../hooks/useSchool';

const LOGOUT_REDIRECT_KEY = 'balora_logout_redirect';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const { clearSelection } = useSchool();

  const login = useCallback(async (credentials) => {
    const data = await authService.login(credentials);

    clearSelection();
    setUser(data.user);

    return data.user;
  }, [clearSelection]);

  // Save the school login URL for logout redirection.
  const setLogoutRedirect = useCallback((path) => {
    if (
      typeof path === 'string' &&
      /^\/[^/]+$/.test(path) &&
      !['/login', '/register', '/schools'].includes(path)
    ) {
      sessionStorage.setItem(LOGOUT_REDIRECT_KEY, path);
    }
  }, []);

  const logout = useCallback(async () => {
    const redirectTo = sessionStorage.getItem(LOGOUT_REDIRECT_KEY);

    try {
      await authService.logout();
    } finally {
      tokenStorage.clearTokens();
      sessionStorage.removeItem(LOGOUT_REDIRECT_KEY);

      if (redirectTo) {
        window.location.replace(redirectTo);
        return;
      }

      clearSelection();
      setUser(null);
    }
  }, [clearSelection]);

  const refreshUser = useCallback(async () => {
    const profile = await authService.getProfile();

    setUser(profile);

    return profile;
  }, []);

  useEffect(() => {
    let mounted = true;

    const initializeAuth = async () => {
      if (
        !tokenStorage.getAccessToken() &&
        !tokenStorage.getRefreshToken()
      ) {
        clearSelection();
        setLoading(false);
        return;
      }

      try {
        const profile = await authService.getProfile();

        if (mounted) {
          setUser(profile);
        }
      } catch {
        tokenStorage.clearTokens();
        clearSelection();

        if (mounted) {
          setUser(null);
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    };

    initializeAuth();

    return () => {
      mounted = false;
    };
  }, [clearSelection]);

  const value = useMemo(
    () => ({
      user,
      loading,
      isAuthenticated: Boolean(user),
      login,
      logout,
      refreshUser,
      setLogoutRedirect,
    }),
    [
      user,
      loading,
      login,
      logout,
      refreshUser,
      setLogoutRedirect,
    ]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
