import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import ColumnChart from "./ColumnChart";

const money = (n: number) => `₹${n}`;
const bar = (container: HTMLElement, key: string) => container.querySelector<HTMLElement>(`[data-bar="${key}"]`)!;

describe("ColumnChart", () => {
  const columns = [
    { key: "a", label: "North", segments: [{ name: "Net", value: 300, className: "bg-primary" }, { name: "Refunded", value: 100, className: "bg-destructive" }] },
    { key: "b", label: "South", segments: [{ name: "Net", value: 100, className: "bg-primary" }, { name: "Refunded", value: 0, className: "bg-destructive" }] },
  ];

  it("scales bars against the tallest column", () => {
    const { container } = render(<ColumnChart title="Revenue by venue" columns={columns} formatValue={money} />);
    expect(bar(container, "a").style.height).toBe("100%");
    expect(bar(container, "b").style.height).toBe("25%");
  });

  it("splits a stacked bar in proportion to its segments", () => {
    const { container } = render(<ColumnChart title="Revenue by venue" columns={columns} formatValue={money} />);
    const segments = bar(container, "a").children;
    expect((segments[0] as HTMLElement).style.height).toBe("75%");
    expect((segments[1] as HTMLElement).style.height).toBe("25%");
  });

  it("uses a fixed scale when one is given", () => {
    const rates = [{ key: "a", label: "A", segments: [{ name: "Occupancy", value: 0.5, className: "bg-primary" }] }];
    const { container } = render(<ColumnChart title="Occupancy" columns={rates} formatValue={(n) => `${n * 100}%`} maxValue={1} />);
    expect(bar(container, "a").style.height).toBe("50%");
  });

  it("describes itself for assistive technology and labels the bars", () => {
    render(<ColumnChart title="Revenue by venue" columns={columns} formatValue={money} />);
    expect(screen.getByRole("img", { name: "Revenue by venue: 2 bars, highest ₹400" })).toBeInTheDocument();
    expect(screen.getByText("North")).toBeInTheDocument();
    expect(screen.getByTitle("North: Net ₹300, Refunded ₹100")).toBeInTheDocument();
  });

  it("shows a legend only for stacked charts and totals only for small charts", () => {
    const { rerender } = render(<ColumnChart title="T" columns={columns} formatValue={money} />);
    expect(screen.getByText("Refunded")).toBeInTheDocument();
    expect(screen.getByText("₹400")).toBeInTheDocument();

    const many = Array.from({ length: 13 }, (_, i) => ({
      key: String(i), label: `C${i}`, segments: [{ name: "Net", value: 10, className: "bg-primary" }],
    }));
    rerender(<ColumnChart title="T" columns={many} formatValue={money} />);
    expect(screen.queryByText("Refunded")).not.toBeInTheDocument();
    expect(screen.queryByText("₹10")).not.toBeInTheDocument();
  });

  it("copes with all-zero data without dividing by zero", () => {
    const zero = [{ key: "a", label: "A", segments: [{ name: "Net", value: 0, className: "bg-primary" }] }];
    const { container } = render(<ColumnChart title="T" columns={zero} formatValue={money} />);
    expect(bar(container, "a").style.height).toBe("0%");
  });
});
