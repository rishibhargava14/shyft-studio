export const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;
export type Day = (typeof DAYS)[number];
export const DAY_LABEL: Record<Day, string> = { mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat", sun: "Sun" };
export type TimeRange = { open: string; close: string };
export type Weekly = Record<Day, TimeRange[]>;
export type Price = { type: "exact" | "range" | "on_request"; amount?: number | null; min?: number | null; max?: number | null; unit?: string | null; currency?: string };
export type Offering = { id: string; name: string; description?: string | null; price: Price; category?: string | null; is_bestseller?: boolean; photo_ids?: string[] };

export function fmtTime(t: string) {
  const [h, m] = t.split(":").map(Number);
  const suffix = h >= 12 ? "pm" : "am";
  const hh = h % 12 === 0 ? 12 : h % 12;
  return m ? `${hh}:${String(m).padStart(2, "0")}${suffix}` : `${hh}${suffix}`;
}

export function fmtRanges(r: TimeRange[]) {
  return r.length ? r.map((x) => `${fmtTime(x.open)}–${fmtTime(x.close)}`).join(", ") : "Closed";
}

/** Groups consecutive days with identical hours: "Mon–Fri 8am–10pm". */
export function summarizeWeek(w: Weekly): string[] {
  const out: string[] = [];
  let i = 0;
  while (i < DAYS.length) {
    const cur = fmtRanges(w[DAYS[i]] ?? []);
    let j = i;
    while (j + 1 < DAYS.length && fmtRanges(w[DAYS[j + 1]] ?? []) === cur) j++;
    out.push(`${i === j ? DAY_LABEL[DAYS[i]] : `${DAY_LABEL[DAYS[i]]}–${DAY_LABEL[DAYS[j]]}`}: ${cur}`);
    i = j + 1;
  }
  return out;
}

export function fmtPrice(p: Price | undefined | null): string {
  if (!p || p.type === "on_request") return "Price on request";
  const n = (v?: number | null) => (v == null ? "" : `₹${Number(v).toLocaleString("en-IN")}`);
  const unit = p.unit ? ` ${p.unit}` : "";
  if (p.type === "range") return `${n(p.min)}–${n(p.max)}${unit}`;
  return `${n(p.amount)}${unit}`;
}
