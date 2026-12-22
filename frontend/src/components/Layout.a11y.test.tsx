import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { catalogHandler, mockFetch, renderApp } from "../test/utils";

describe("Layout accessibility", () => {
  it("has a skip link that moves focus to the main content", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    const skip = await screen.findByRole("link", { name: "Skip to main content" });
    await userEvent.setup().click(skip);
    expect(screen.getByRole("main")).toHaveFocus();
  });

  it("puts the skip link first in the tab order", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    await screen.findByRole("link", { name: "Skip to main content" });
    await userEvent.setup().tab();
    expect(screen.getByRole("link", { name: "Skip to main content" })).toHaveFocus();
  });

  it("moves focus to the new page after navigating", async () => {
    mockFetch(catalogHandler(0));
    renderApp("/");
    await userEvent.setup().click(await screen.findByRole("link", { name: "Log in" }));
    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("main")).toHaveFocus());
  });
});
