import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { setAuthLostHandler } from "../api/client";
import { tokenStore } from "../auth/tokenStore";
import { configure } from "@testing-library/react";

configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  vi.unstubAllGlobals();
  setAuthLostHandler(null);
  tokenStore.clear();
  sessionStorage.clear();
  localStorage.removeItem("seatsync.theme");
  document.documentElement.classList.remove("dark");
});
