import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { setAuthLostHandler } from "../api/client";
import { tokenStore } from "../auth/tokenStore";

afterEach(() => {
  vi.unstubAllGlobals();
  setAuthLostHandler(null);
  tokenStore.clear();
  sessionStorage.clear();
});
