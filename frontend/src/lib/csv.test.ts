import { describe, expect, it } from "vitest";
import { centsToDecimal, toCsv } from "./csv";

const body = (rows: Parameters<typeof toCsv>[0]) => toCsv(rows).replace("\ufeff", "");

describe("csv", () => {
  it("starts with a byte-order mark and ends each row with CRLF", () => {
    const csv = toCsv([["a", "b"], [1, 2]]);
    expect(csv.startsWith("\ufeff")).toBe(true);
    expect(csv).toBe("\ufeffa,b\r\n1,2\r\n");
  });

  it("quotes cells with commas, quotes and line breaks", () => {
    expect(body([["Room A, Floor 2", 'He said "hi"', "two\nlines"]]))
      .toBe('"Room A, Floor 2","He said ""hi""","two\nlines"\r\n');
  });

  it("neutralises spreadsheet formulas in text but leaves real numbers alone", () => {
    expect(body([["=SUM(A1)", "+1", "-2", "@cmd", "\tx"]])).toBe("'=SUM(A1),'+1,'-2,'@cmd,'\tx\r\n");
    expect(body([[-5, 0, 12.5]])).toBe("-5,0,12.5\r\n");
  });

  it("writes missing values as empty cells", () => {
    expect(body([["a", null, undefined, "d"]])).toBe("a,,,d\r\n");
  });

  it("formats cents as plain decimals", () => {
    expect(centsToDecimal(12345)).toBe("123.45");
    expect(centsToDecimal(5)).toBe("0.05");
    expect(centsToDecimal(0)).toBe("0.00");
  });
});
