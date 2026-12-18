import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { queryClient } from "../lib/queryClient";
import { tokenStorage } from "../lib/storage";
import { authService } from "../services/authService";
import type {
  LoginRequest,
  OrganizationMembership,
  User,
} from "../types/auth";
import {
  AuthContext,
  type AuthContextValue,
} from "./AuthContextValue";

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [memberships, setMemberships] = useState<
    OrganizationMembership[]
  >([]);
  const [isInitializing, setIsInitializing] = useState(true);

  const clearSession = useCallback(() => {
    tokenStorage.clear();
    setUser(null);
    setMemberships([]);
    queryClient.clear();
  }, []);

  useEffect(() => {
    let isActive = true;
    const accessToken = tokenStorage.getAccessToken();

    if (!accessToken) {
      queueMicrotask(() => {
        if (isActive) {
          setIsInitializing(false);
        }
      });

      return () => {
        isActive = false;
      };
    }

    void authService
      .me()
      .then((currentSession) => {
        if (!isActive) {
          return;
        }

        setUser(currentSession.user);
        setMemberships(currentSession.memberships);
      })
      .catch(() => {
        if (isActive) {
          clearSession();
        }
      })
      .finally(() => {
        if (isActive) {
          setIsInitializing(false);
        }
      });

    return () => {
      isActive = false;
    };
  }, [clearSession]);

  const login = useCallback(async (payload: LoginRequest) => {
    const session = await authService.login(payload);

    tokenStorage.setTokens(
      session.tokens.access_token,
      session.tokens.refresh_token,
    );

    setUser(session.user);
    setMemberships(session.memberships);
  }, []);

  const logout = useCallback(async () => {
    const refreshToken = tokenStorage.getRefreshToken();

    try {
      await authService.logout(refreshToken);
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      memberships,
      isAuthenticated: Boolean(user),
      isInitializing,
      login,
      logout,
    }),
    [
      isInitializing,
      login,
      logout,
      memberships,
      user,
    ],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
