import { apiFetch } from "./client";
import type { TokenPair, User } from "./types";

export const authApi = {
  login: (email: string, password: string) =>
    apiFetch<TokenPair>("/auth/login", { method: "POST", body: { email, password } }),
  signup: (email: string, password: string, fullName: string) =>
    apiFetch<User>("/auth/signup", { method: "POST", body: { email, password, full_name: fullName } }),
  me: () => apiFetch<User>("/auth/me", { auth: true }),
  logout: (refreshToken: string, accessToken: string | null) =>
    apiFetch<void>("/auth/logout", {
      method: "POST",
      body: { refresh_token: refreshToken },
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : undefined,
    }),
};
