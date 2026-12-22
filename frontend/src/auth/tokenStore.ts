const REFRESH_KEY = "seatsync.refresh";
let accessToken: string | null = null; // memory only

export const tokenStore = {
  getAccess: (): string | null => accessToken,
  getRefresh: (): string | null => localStorage.getItem(REFRESH_KEY),
  set(access: string, refresh: string): void {
    accessToken = access;
    localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear(): void {
    accessToken = null;
    localStorage.removeItem(REFRESH_KEY);
  },
};
