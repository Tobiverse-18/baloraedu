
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

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } finally {
      tokenStorage.clearTokens();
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
    }),
    [
      user,
      loading,
      login,
      logout,
      refreshUser,
    ]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
