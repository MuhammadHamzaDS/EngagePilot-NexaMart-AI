import { createContext } from "react";

import type {
  LoginRequest,
  OrganizationMembership,
  User,
} from "../types/auth";

export interface AuthContextValue {
  user: User | null;
  memberships: OrganizationMembership[];
  isAuthenticated: boolean;
  isInitializing: boolean;
  login(payload: LoginRequest): Promise<void>;
  logout(): Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | undefined>(
  undefined,
);
