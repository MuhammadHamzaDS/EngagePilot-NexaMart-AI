import { api } from "../lib/api";
import type {
  AuthSessionResponse,
  CurrentUserResponse,
  LoginRequest,
  OrganizationMembership,
  TokenPair,
  User,
} from "../types/auth";

interface NormalizedCurrentUser {
  user: User;
  memberships: OrganizationMembership[];
}

function normalizeCurrentUserResponse(
  payload: CurrentUserResponse | User,
): NormalizedCurrentUser {
  if ("user" in payload) {
    return {
      user: payload.user,
      memberships: payload.memberships ?? [],
    };
  }

  return {
    user: payload,
    memberships: [],
  };
}

export const authService = {
  async login(payload: LoginRequest): Promise<AuthSessionResponse> {
    const response = await api.post<AuthSessionResponse>(
      "/auth/login/",
      payload,
    );

    return response.data;
  },

  async me(): Promise<NormalizedCurrentUser> {
    const response = await api.get<CurrentUserResponse | User>(
      "/auth/me/",
    );

    return normalizeCurrentUserResponse(response.data);
  },

  async logout(refreshToken: string | null): Promise<void> {
    if (!refreshToken) {
      return;
    }

    await api.post("/auth/logout/", {
      refresh_token: refreshToken,
    });
  },
};

export type {
  NormalizedCurrentUser,
  TokenPair,
};
