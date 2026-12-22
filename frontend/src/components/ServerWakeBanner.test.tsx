import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import ServerWakeBanner from "./ServerWakeBanner";

function Probe({ promise }: { promise: Promise<string> }) {
  useQuery({ queryKey: ["probe"], queryFn: () => promise });
  return null;
}

function setup(promise: Promise<string>, delayMs: number) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Probe promise={promise} />
      <ServerWakeBanner delayMs={delayMs} />
    </QueryClientProvider>,
  );
}

describe("ServerWakeBanner", () => {
  it("appears when a request is still in flight after the delay", async () => {
    setup(new Promise<string>(() => undefined), 30);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent(/waking up the demo server/i);
  });

  it("stays hidden when requests finish quickly", async () => {
    setup(Promise.resolve("ok"), 80);
    await new Promise((resolve) => setTimeout(resolve, 150));
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("disappears once the slow request completes", async () => {
    let finish: (value: string) => void = () => undefined;
    setup(new Promise<string>((resolve) => { finish = resolve; }), 30);
    await screen.findByRole("status");
    finish("ok");
    await waitFor(() => expect(screen.queryByRole("status")).not.toBeInTheDocument());
  });
});
