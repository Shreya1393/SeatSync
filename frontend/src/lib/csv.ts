import { downloadFile } from "./download";

export type Cell = string | number | null | undefined;

function encode(cell: Cell): string {
  let text = cell === null || cell === undefined ? "" : String(cell);
  // Spreadsheets run text that starts with these characters as formulas (CSV injection).
  if (typeof cell === "string" && /^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** RFC 4180 CSV with a byte-order mark so Excel reads UTF-8 (for example the rupee sign). */
export function toCsv(rows: Cell[][]): string {
  return "\ufeff" + rows.map((row) => row.map(encode).join(",")).join("\r\n") + "\r\n";
}

export function downloadCsv(filename: string, rows: Cell[][]): void {
  downloadFile(filename, toCsv(rows), "text/csv;charset=utf-8");
}

/** 12345 -> "123.45", for money columns that should stay numeric in a spreadsheet. */
export function centsToDecimal(cents: number): string {
  return (cents / 100).toFixed(2);
}
