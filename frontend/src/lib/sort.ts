export type Direction = "asc" | "desc";

export interface SortState<K extends string> {
  key: K;
  dir: Direction;
}

/** First click sorts ascending, the next click flips direction, a different column starts over. */
export function nextSort<K extends string>(current: SortState<K> | null, key: K): SortState<K> {
  if (!current || current.key !== key) return { key, dir: "asc" };
  return { key, dir: current.dir === "asc" ? "desc" : "asc" };
}

/** Stable sort that compares numbers numerically and text naturally ("Room 2" before "Room 10"). */
export function sortRows<T, K extends string>(
  rows: T[],
  sort: SortState<K> | null,
  accessors: Record<K, (row: T) => string | number>,
): T[] {
  if (!sort) return rows;
  const get = accessors[sort.key];
  const factor = sort.dir === "asc" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const x = get(a);
    const y = get(b);
    const order = typeof x === "number" && typeof y === "number"
      ? x - y
      : String(x).localeCompare(String(y), undefined, { numeric: true });
    return order * factor;
  });
}
