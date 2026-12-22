import { describe, expect, it } from "vitest";
import { buildIcs, escapeIcsText, foldLine, toIcsDate } from "./ics";

describe("ics", () => {
  it("formats instants as UTC basic-format timestamps", () => {
    expect(toIcsDate("2030-06-01T04:30:00Z")).toBe("20300601T043000Z");
    expect(toIcsDate("2030-06-01T10:00:00+05:30")).toBe("20300601T043000Z");
  });

  it("escapes characters that are special in iCalendar text", () => {
    expect(escapeIcsText("Room A, Floor 2; back\\front\nnext")).toBe("Room A\\, Floor 2\\; back\\\\front\\nnext");
  });

  it("folds long lines at 75 characters and loses nothing when unfolded", () => {
    const line = "DESCRIPTION:" + "x".repeat(200);
    const folded = foldLine(line);
    expect(folded.split("\r\n").every((l) => l.length <= 75)).toBe(true);
    expect(folded.replace(/\r\n /g, "")).toBe(line);
    expect(foldLine("SHORT")).toBe("SHORT");
  });

  it("builds a complete event with CRLF line endings", () => {
    const ics = buildIcs({
      uid: "b1", title: "Seats at Central Library", start: "2030-06-01T04:30:00Z", end: "2030-06-01T05:30:00Z",
      location: "Central Library, Gorakhpur", description: "2 seats", stamp: "2030-05-01T00:00:00Z",
    });
    expect(ics.startsWith("BEGIN:VCALENDAR\r\n")).toBe(true);
    expect(ics.endsWith("END:VCALENDAR\r\n")).toBe(true);
    expect(ics).toContain("UID:b1@seatsync\r\n");
    expect(ics).toContain("DTSTAMP:20300501T000000Z\r\n");
    expect(ics).toContain("DTSTART:20300601T043000Z\r\n");
    expect(ics).toContain("DTEND:20300601T053000Z\r\n");
    expect(ics).toContain("SUMMARY:Seats at Central Library\r\n");
    expect(ics).toContain("LOCATION:Central Library\\, Gorakhpur\r\n");
    expect(ics.replace(/\r\n/g, "")).not.toMatch(/[\r\n]/);
  });

  it("omits optional fields that are not provided", () => {
    const ics = buildIcs({ uid: "b2", title: "T", start: "2030-06-01T04:30:00Z", end: "2030-06-01T05:30:00Z" });
    expect(ics).not.toContain("LOCATION");
    expect(ics).not.toContain("DESCRIPTION");
  });
});
