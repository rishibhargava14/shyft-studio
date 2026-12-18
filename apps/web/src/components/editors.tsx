"use client";
import { useState } from "react";
import { Button, Chip, Field, inputCls } from "@/components/ui";
import { DAYS, DAY_LABEL, type Day, type Offering, type Price, type Weekly } from "@/lib/format";

export const emptyWeek = (): Weekly => ({ mon: [], tue: [], wed: [], thu: [], fri: [], sat: [], sun: [] });

const PRESETS: { label: string; build: () => Weekly }[] = [
  { label: "Every day 9–9", build: () => Object.fromEntries(DAYS.map((d) => [d, [{ open: "09:00", close: "21:00" }]])) as Weekly },
  {
    label: "Mon–Sat 10–8, Sun closed",
    build: () => Object.fromEntries(DAYS.map((d) => [d, d === "sun" ? [] : [{ open: "10:00", close: "20:00" }]])) as Weekly,
  },
  {
    label: "Morning + evening",
    build: () =>
      Object.fromEntries(
        DAYS.map((d) => [d, d === "sun" ? [] : [{ open: "10:00", close: "13:30" }, { open: "17:00", close: "20:30" }]]),
      ) as Weekly,
  },
];

export function HoursPicker({ value, onChange }: { value: Weekly; onChange: (w: Weekly) => void }) {
  const w = { ...emptyWeek(), ...value };
  const setDay = (d: Day, ranges: Weekly[Day]) => onChange({ ...w, [d]: ranges });
  return (
    <div className="space-y-3" data-testid="hours-picker">
      <div className="flex flex-wrap gap-2">
        {PRESETS.map((p) => (
          <button key={p.label} type="button" onClick={() => onChange(p.build())} className="rounded-full border border-stone-300 bg-white px-3 py-2 text-sm">
            {p.label}
          </button>
        ))}
      </div>
      <div className="divide-y divide-stone-100 rounded-2xl border border-stone-200 bg-white">
        {DAYS.map((d) => {
          const ranges = w[d];
          const open = ranges.length > 0;
          return (
            <div key={d} className="flex flex-wrap items-center gap-2 px-3 py-2" data-day={d}>
              <span className="w-10 font-semibold">{DAY_LABEL[d]}</span>
              <button
                type="button"
                onClick={() => setDay(d, open ? [] : [{ open: "09:00", close: "21:00" }])}
                className={`rounded-full px-3 py-1 text-sm ${open ? "bg-green-100 text-green-800" : "bg-stone-100 text-stone-500"}`}
                aria-label={`${DAY_LABEL[d]} ${open ? "open" : "closed"}`}
              >
                {open ? "Open" : "Closed"}
              </button>
              {ranges.map((r, i) => (
                <span key={i} className="flex items-center gap-1">
                  <input
                    type="time"
                    aria-label={`${DAY_LABEL[d]} opens`}
                    value={r.open}
                    onChange={(e) => setDay(d, ranges.map((x, j) => (j === i ? { ...x, open: e.target.value } : x)))}
                    className="rounded-lg border border-stone-300 px-2 py-1"
                  />
                  –
                  <input
                    type="time"
                    aria-label={`${DAY_LABEL[d]} closes`}
                    value={r.close}
                    onChange={(e) => setDay(d, ranges.map((x, j) => (j === i ? { ...x, close: e.target.value } : x)))}
                    className="rounded-lg border border-stone-300 px-2 py-1"
                  />
                </span>
              ))}
              {open && ranges.length < 2 && (
                <button type="button" className="text-sm text-brand" onClick={() => setDay(d, [...ranges, { open: "17:00", close: "21:00" }])}>
                  + break
                </button>
              )}
            </div>
          );
        })}
      </div>
      <button type="button" className="text-sm font-semibold text-brand" onClick={() => onChange(Object.fromEntries(DAYS.map((d) => [d, w.mon])) as Weekly)}>
        Copy Monday to all days
      </button>
    </div>
  );
}

export function PriceEditor({ value, onChange }: { value: Price; onChange: (p: Price) => void }) {
  const num = (s: string) => (s === "" ? null : Number(s));
  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        {(["exact", "range", "on_request"] as const).map((t) => (
          <Chip key={t} type="button" selected={value.type === t} onClick={() => onChange({ ...value, type: t })} className="flex-1 !px-2 !py-2 text-center text-sm">
            {t === "exact" ? "Fixed" : t === "range" ? "From–to" : "On request"}
          </Chip>
        ))}
      </div>
      {value.type === "exact" && (
        <input className={inputCls} inputMode="decimal" placeholder="₹ price" aria-label="Price" value={value.amount ?? ""} onChange={(e) => onChange({ ...value, amount: num(e.target.value) })} />
      )}
      {value.type === "range" && (
        <div className="flex gap-2">
          <input className={inputCls} inputMode="decimal" placeholder="₹ from" aria-label="Lowest price" value={value.min ?? ""} onChange={(e) => onChange({ ...value, min: num(e.target.value) })} />
          <input className={inputCls} inputMode="decimal" placeholder="₹ to" aria-label="Highest price" value={value.max ?? ""} onChange={(e) => onChange({ ...value, max: num(e.target.value) })} />
        </div>
      )}
    </div>
  );
}

export function OfferingForm({ initial, onSave, onCancel }: { initial?: Partial<Offering>; onSave: (o: Partial<Offering>) => void; onCancel: () => void }) {
  const [o, setO] = useState<Partial<Offering>>({ name: "", price: { type: "exact" }, ...initial });
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (o.name?.trim()) onSave({ ...o, name: o.name.trim() });
      }}
    >
      <Field label="Name">
        <input className={inputCls} value={o.name ?? ""} onChange={(e) => setO({ ...o, name: e.target.value })} required aria-label="Item name" />
      </Field>
      <PriceEditor value={(o.price as Price) ?? { type: "exact" }} onChange={(p) => setO({ ...o, price: p })} />
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={!!o.is_bestseller} onChange={(e) => setO({ ...o, is_bestseller: e.target.checked })} /> Bestseller
      </label>
      <div className="flex gap-2">
        <Button type="button" variant="secondary" onClick={onCancel} className="flex-1">
          Cancel
        </Button>
        <Button type="submit" className="flex-1">
          Save
        </Button>
      </div>
    </form>
  );
}
