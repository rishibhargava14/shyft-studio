"use client";
/* Small, dependency-free charts for the owner dashboard (light surface only, like the rest of the app).
   Follows the dataviz method: one series → one hue (validated: #257de0 on #ffffff passes every check),
   columns ≤ 24px with 4px rounded data-ends and a square baseline, hairline grid, text in text inks,
   hover + keyboard tooltips on every mark, and a table view for every chart. */
import { useId, useState } from "react";

export const VIZ = {
  series: "#257de0",
  grid: "#e7e7e7",
  axis: "#c2c2c2",
  ink: "#191919",
  ink2: "#666666",
  up: "#006c10",
  down: "#b42318",
};

const compact = (n: number) => (n >= 10000 ? `${Math.round(n / 1000)}K` : n.toLocaleString("en-IN"));

/** Clean axis max (1, 2, 5 × 10^k) and three ticks. */
export function niceTicks(max: number): number[] {
  if (max <= 0) return [0, 1, 2];
  const raw = max / 2;
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw) ?? raw;
  return [0, step, step * 2];
}

export function StatTile({ label, value, prev, hero, periodNote }: { label: string; value: number; prev?: number; hero?: boolean; periodNote?: string }) {
  const delta = prev === undefined ? null : value - prev;
  const pct = prev ? Math.round((Math.abs(value - prev) / prev) * 100) : null;
  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-3" data-testid={`stat-${label.toLowerCase().replace(/\s+/g, "-")}`}>
      <p className="text-sm" style={{ color: VIZ.ink2 }}>{label}</p>
      <p className={`${hero ? "text-5xl" : "text-2xl"} font-semibold`} style={{ color: VIZ.ink }}>{compact(value)}</p>
      {delta !== null && (
        <p className="text-xs" style={{ color: delta > 0 ? VIZ.up : delta < 0 ? VIZ.down : VIZ.ink2 }}>
          {delta > 0 ? "▲ +" : delta < 0 ? "▼ −" : "± "}
          {Math.abs(delta).toLocaleString("en-IN")}
          {pct !== null && delta !== 0 ? ` (${pct}%)` : ""} {periodNote && <span style={{ color: VIZ.ink2 }}>{periodNote}</span>}
        </p>
      )}
    </div>
  );
}

type Day = { date: string; visits: number; taps: number; leads: number };
const dayLabel = (iso: string, long = false) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", long ? { weekday: "short", day: "numeric", month: "short" } : { day: "numeric", month: "short" });

/** Daily visits: one series, so no legend — the title names it. */
export function ColumnChart({ title, days, labels }: { title: string; days: Day[]; labels: { visits: string; taps: string; leads: string } }) {
  const [hover, setHover] = useState<number | null>(null);
  const ticks = niceTicks(Math.max(...days.map((d) => d.visits), 0));
  const top = ticks[2];
  const H = 160;
  const tipId = useId();
  const h = hover !== null ? days[hover] : null;
  return (
    <figure className="relative">
      <figcaption className="mb-2 font-semibold" style={{ color: VIZ.ink }}>{title}</figcaption>
      <div className="relative pl-8" style={{ height: H + 24 }}>
        {ticks.map((tk) => (
          <div key={tk} className="absolute inset-x-0 pl-8" style={{ bottom: 24 + (tk / top) * H }}>
            <div style={{ borderTop: `1px solid ${tk === 0 ? VIZ.axis : VIZ.grid}` }} />
            <span className="absolute left-0 -translate-y-1/2 text-[11px] tabular-nums" style={{ color: VIZ.ink2 }}>{compact(tk)}</span>
          </div>
        ))}
        <div className="absolute bottom-6 left-8 right-0 flex items-end" style={{ height: H, gap: 2 }} onPointerLeave={() => setHover(null)}>
          {days.map((d, i) => (
            <button
              key={d.date}
              type="button"
              className="relative flex h-full flex-1 items-end justify-center outline-none focus-visible:bg-stone-100"
              aria-label={`${dayLabel(d.date, true)}: ${d.visits} ${labels.visits}`}
              aria-describedby={hover === i ? tipId : undefined}
              onPointerEnter={() => setHover(i)}
              onFocus={() => setHover(i)}
              onBlur={() => setHover(null)}
            >
              <span
                className="block w-full"
                style={{
                  maxWidth: 24,
                  height: d.visits ? Math.max(2, (d.visits / top) * H) : 0,
                  background: VIZ.series,
                  borderRadius: "4px 4px 0 0",
                  opacity: hover === null || hover === i ? 1 : 0.55,
                }}
              />
            </button>
          ))}
        </div>
        <div className="absolute bottom-0 left-8 right-0 flex justify-between text-[11px]" style={{ color: VIZ.ink2 }}>
          <span>{dayLabel(days[0].date)}</span>
          <span>{dayLabel(days[Math.floor(days.length / 2)].date)}</span>
          <span>{dayLabel(days[days.length - 1].date)}</span>
        </div>
        {h && (
          <div
            id={tipId}
            role="tooltip"
            className="pointer-events-none absolute top-0 z-10 whitespace-nowrap rounded-lg border bg-white px-3 py-2 text-sm shadow-md"
            style={{
              borderColor: "rgba(11,11,11,0.10)",
              left: `calc(2rem + ${((hover! + 0.5) / days.length) * 100}% - ${((hover! + 0.5) / days.length) * 2}rem)`,
              transform: `translateX(${hover! > days.length / 2 ? "-100%" : "0"})`,
            }}
          >
            <p className="text-xs" style={{ color: VIZ.ink2 }}>{dayLabel(h.date, true)}</p>
            <p>
              <strong style={{ color: VIZ.ink }}>{h.visits}</strong> <span style={{ color: VIZ.ink2 }}>{labels.visits}</span>
            </p>
            <p>
              <strong style={{ color: VIZ.ink }}>{h.taps}</strong> <span style={{ color: VIZ.ink2 }}>{labels.taps}</span>
            </p>
            <p>
              <strong style={{ color: VIZ.ink }}>{h.leads}</strong> <span style={{ color: VIZ.ink2 }}>{labels.leads}</span>
            </p>
          </div>
        )}
      </div>
    </figure>
  );
}

/** Ranked magnitudes: horizontal bars, one hue, the value at each bar's tip. */
export function BarList({ title, rows, testId }: { title: string; rows: { label: string; value: number }[]; testId?: string }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <figure data-testid={testId}>
      <figcaption className="mb-2 font-semibold" style={{ color: VIZ.ink }}>{title}</figcaption>
      <ul className="space-y-2">
        {rows.map((r) => (
          <li key={r.label} className="grid grid-cols-[7.5rem_1fr] items-center gap-2" title={`${r.label}: ${r.value}`}>
            <span className="truncate text-sm" style={{ color: VIZ.ink }}>{r.label}</span>
            <span className="flex items-center gap-2">
              <span
                className="block h-4"
                style={{ width: `calc(${(r.value / max) * 100}% - 2.5rem)`, minWidth: 2, background: VIZ.series, borderRadius: "0 4px 4px 0" }}
              />
              <span className="text-sm tabular-nums" style={{ color: VIZ.ink }}>{r.value.toLocaleString("en-IN")}</span>
            </span>
          </li>
        ))}
      </ul>
    </figure>
  );
}

/** The always-available table view (nothing is gated behind hover). */
export function TableToggle({ show, hide, head, rows }: { show: string; hide: string; head: string[]; rows: (string | number)[][] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-2">
      <button className="text-sm underline" style={{ color: VIZ.ink2 }} aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? hide : show}
      </button>
      {open && (
        <div className="mt-2 max-h-72 overflow-auto rounded-lg border border-stone-200">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-stone-50">
              <tr>{head.map((h) => <th key={h} className="px-3 py-1.5 text-left font-semibold">{h}</th>)}</tr>
            </thead>
            <tbody className="tabular-nums">
              {rows.map((r, i) => (
                <tr key={i} className="border-t border-stone-100">
                  {r.map((c, j) => <td key={j} className={`px-3 py-1.5 ${j ? "text-right" : ""}`}>{c}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export { dayLabel };
