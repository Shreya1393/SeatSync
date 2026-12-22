import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { tokenStore } from "../auth/tokenStore";
import { USER, catalogHandler, errorResponse, jsonResponse, mockFetch, renderApp } from "../test/utils";

const PAIR = { access_token: "a1", refresh_token: "r1", token_type: "bearer", expires_in: 900 };

describe("auth flows", () => {
  it("logs in, stores the session and returns to the search page", async () => {
    mockFetch((url) => {
      if (url.pathname === "/auth/login") return jsonResponse(PAIR);
      if (url.pathname === "/auth/me") return jsonResponse(USER);
      return catalogHandler(2)(url);
    });
    renderApp("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Email"), "ann@example.com");
    await user.type(screen.getByLabelText("Password"), "correct-horse-1");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByRole("heading", { name: /find a seat/i })).toBeInTheDocument();
    expect(tokenStore.getRefresh()).toBe("r1");
    expect(screen.getByText("ann@example.com")).toBeInTheDocument();
  });

  it("shows the server message for bad credentials and stores nothing", async () => {
    mockFetch((url) =>
      url.pathname === "/auth/login"
        ? errorResponse(401, "invalid_credentials", "Invalid email or password")
        : catalogHandler(0)(url));
    renderApp("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Email"), "ann@example.com");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: /log in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
    expect(tokenStore.getRefresh()).toBeNull();
  });

  it("redirects anonymous visitors from /account to the login page", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/account");
    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
  });

  it("restores a session from the stored refresh token on page load", async () => {
    tokenStore.set("stale-access", "r-saved");
    mockFetch((url) => {
      if (url.pathname === "/auth/refresh") return jsonResponse(PAIR);
      if (url.pathname === "/auth/me") return jsonResponse(USER);
      return catalogHandler(0)(url);
    });
    renderApp("/account");
    expect(await screen.findByRole("heading", { name: /your account/i })).toBeInTheDocument();
    expect(screen.getByText("Ann Lee")).toBeInTheDocument();
  });

  it("shows field-level errors from the API on signup", async () => {
    mockFetch((url) =>
      url.pathname === "/auth/signup"
        ? errorResponse(422, "validation_error", "Request validation failed", [
            { field: "body.email", message: "value is not a valid email address", type: "value_error" },
          ])
        : catalogHandler(0)(url));
    renderApp("/signup");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Full name"), "Ann Lee");
    await user.type(screen.getByLabelText("Email"), "bad@x");
    await user.type(screen.getByLabelText("Password"), "longenough1");
    await user.click(screen.getByRole("button", { name: /sign up/i }));

    expect(await screen.findByText("value is not a valid email address")).toBeInTheDocument();
  });
});
