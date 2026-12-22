import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { catalogHandler, mockFetch, renderApp, routes, withSession } from "../test/utils";

describe("Layout", () => {
  it("offers log in and sign up to anonymous visitors", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    expect(await screen.findByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign up" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "My bookings" })).not.toBeInTheDocument();
  });

  it("opens and closes the mobile menu", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    const user = userEvent.setup();
    const toggle = await screen.findByRole("button", { name: "Open menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.getAllByRole("link", { name: "Log in" })).toHaveLength(1);

    await user.click(toggle);
    expect(screen.getByRole("button", { name: "Close menu" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("link", { name: "Log in" })).toHaveLength(2);

    await user.click(screen.getByRole("button", { name: "Close menu" }));
    expect(screen.getAllByRole("link", { name: "Log in" })).toHaveLength(1);
  });

  it("shows the Admin link to admins only", async () => {
    mockFetch(withSession(routes({}), "admin"));
    const { unmount } = renderApp("/bookings");
    expect(await screen.findByRole("link", { name: "Admin" })).toBeInTheDocument();
    unmount();

    mockFetch(withSession(routes({}), "user"));
    renderApp("/bookings");
    expect(await screen.findByRole("link", { name: "My bookings" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Admin" })).not.toBeInTheDocument();
  });
});
