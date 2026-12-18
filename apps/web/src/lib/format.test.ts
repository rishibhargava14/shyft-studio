import { describe, expect, it } from "vitest";
import { fmtPrice, fmtTime, summarizeWeek, type Weekly } from "./format";

describe("format", () => {
  it("formats times in 12h", () => {
    expect(fmtTime("08:00")).toBe("8am");
    expect(fmtTime("21:30")).toBe("9:30pm");
    expect(fmtTime("12:00")).toBe("12pm");
  });
  it("groups identical days", () => {
    const r = [{ open: "08:00", close: "22:00" }];
    const w: Weekly = { mon: r, tue: r, wed: r, thu: r, fri: r, sat: [], sun: [] };
    expect(summarizeWeek(w)).toEqual(["Mon–Fri: 8am–10pm", "Sat–Sun: Closed"]);
  });
  it("never invents a price", () => {
    expect(fmtPrice({ type: "on_request" })).toBe("Price on request");
    expect(fmtPrice({ type: "exact", amount: 1250 })).toBe("₹1,250");
    expect(fmtPrice({ type: "range", min: 1100, max: 1600 })).toBe("₹1,100–₹1,600");
  });
});
