import { describe, expect, it } from "vitest";
import { nextSort, sortRows } from "./sort";

type Row = { name: string; n: number };
const rows: Row[] = [
  { name: "Room 10", n: 3 },
  { name: "Room 2", n: 3 },
  { name: "Room 1", n: 9 },
];
const accessors = { name: (r: Row) => r.name, n: (r: Row) => r.n };

describe("sort", () => {
  it("cycles ascending, descending and restarts on a new column", () => {
    const first = nextSort<"name" | "n">(null, "n");
    expect(first).toEqual({ key: "n", dir: "asc" });
    expect(nextSort(first, "n")).toEqual({ key: "n", dir: "desc" });
    expect(nextSort(nextSort(first, "n"), "name")).toEqual({ key: "name", dir: "asc" });
  });

  it("keeps the original order when no sort is selected", () => {
    expect(sortRows(rows, null, accessors)).toBe(rows);
  });

  it("sorts numbers numerically and text naturally", () => {
    expect(sortRows(rows, { key: "name", dir: "asc" }, accessors).map((r) => r.name)).toEqual(["Room 1", "Room 2", "Room 10"]);
    expect(sortRows(rows, { key: "n", dir: "desc" }, accessors).map((r) => r.name)).toEqual(["Room 1", "Room 10", "Room 2"]);
  });

  it("does not mutate the input", () => {
    const copy = [...rows];
    sortRows(rows, { key: "name", dir: "desc" }, accessors);
    expect(rows).toEqual(copy);
  });
});
