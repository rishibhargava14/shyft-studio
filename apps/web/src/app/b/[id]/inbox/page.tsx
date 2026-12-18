"use client";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Button, Card, Chip, EmptyState, ErrorState, Field, Loading, TopBar, inputCls } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type Lead = {
  id: string;
  code: number;
  kind: "contact" | "callback" | "booking" | "order";
  name: string;
  phone: string;
  message: string | null;
  service: string | null;
  status: string;
  slot: { id: string; label: string } | null;
  created_at: string;
};
type Slot = { id: string; service: string; label: string; capacity: number; booked: number };

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const DAY_LABEL: Record<string, string> = { mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat", sun: "Sun" };
const KIND_ICON = { contact: "📩", callback: "📞", booking: "📅", order: "🛍️" };
const digits = (p: string) => p.replace(/\D/g, "").replace(/^(?!91)(\d{10})$/, "91$1");
const when = (iso: string) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

export default function Inbox() {
  const { id } = useParams<{ id: string }>();
  const { t } = useI18n();
  const [leads, setLeads] = useState<Lead[] | null>(null);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [booking, setBooking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [l, s, site] = await Promise.all([
        api<Lead[]>(`/businesses/${id}/leads`),
        api<Slot[]>(`/businesses/${id}/slots`),
        api<{ spec: { pages: { sections: { type: string }[] }[] } }>(`/businesses/${id}/site`).catch(() => null),
      ]);
      setLeads(l);
      setSlots(s);
      setBooking(!!site?.spec.pages[0].sections.some((x) => x.type === "services_with_booking") || s.length > 0);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [id]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 15000);
    return () => clearInterval(timer);
  }, [load]);

  async function setStatus(lead: Lead, status: string) {
    const out = await api<Lead>(`/businesses/${id}/leads/${lead.id}`, { method: "PATCH", json: { status } });
    setLeads((cur) => cur?.map((x) => (x.id === out.id ? out : x)) ?? null);
    if (lead.kind === "booking") api<Slot[]>(`/businesses/${id}/slots`).then(setSlots);
  }

  if (error) return <main className="p-4"><ErrorState message={error} onRetry={load} /></main>;
  if (!leads) return <Loading />;

  return (
    <>
      <TopBar title={t("inbox_title")} back={`/b/${id}`} />
      <main className="mx-auto max-w-lg space-y-4 p-4 pb-28">
        {leads.length === 0 ? (
          <EmptyState title={t("inbox_empty")} body={t("inbox_empty_body")} />
        ) : (
          <ul className="space-y-3" data-testid="lead-list">
            {leads.map((l) => (
              <li key={l.id}>
                <Card className={l.status === "new" ? "border-brand/50 ring-1 ring-brand/20" : ""} data-testid="lead">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-semibold">
                        <span aria-hidden>{KIND_ICON[l.kind]}</span> {l.name} <span className="text-sm font-normal text-stone-500">#{l.code}</span>
                      </p>
                      <p className="text-sm text-stone-600">{when(l.created_at)}</p>
                    </div>
                    <span className="shrink-0 rounded-full bg-stone-100 px-2 py-0.5 text-xs font-semibold">{t(`st_${l.status}`)}</span>
                  </div>
                  {(l.slot || l.service) && <p className="mt-2 font-medium">{l.slot ? `${l.service ?? ""} · ${l.slot.label}` : l.service}</p>}
                  {l.message && <p className="mt-2 whitespace-pre-line text-stone-800">“{l.message}”</p>}
                  <div className="mt-3 flex flex-wrap gap-2">
                    <a href={`tel:${l.phone}`} className="tap inline-flex items-center rounded-xl border border-stone-300 px-4 py-2 font-semibold">
                      📞 {t("lead_call")}
                    </a>
                    <a href={`https://wa.me/${digits(l.phone)}`} target="_blank" rel="noreferrer" className="tap inline-flex items-center rounded-xl border border-stone-300 px-4 py-2 font-semibold">
                      💬 {t("lead_whatsapp")}
                    </a>
                    {l.kind === "booking" && l.status === "new" ? (
                      <>
                        <Button className="!py-2" onClick={() => setStatus(l, "confirmed")}>{t("lead_confirm")}</Button>
                        <Button variant="danger" className="!py-2" onClick={() => setStatus(l, "declined")}>{t("lead_decline")}</Button>
                      </>
                    ) : (
                      !["done", "declined", "confirmed"].includes(l.status) && (
                        <Button variant="secondary" className="!py-2" onClick={() => setStatus(l, "done")}>✓ {t("lead_done")}</Button>
                      )
                    )}
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        )}
        {booking && <SlotManager id={id} slots={slots} onChange={setSlots} />}
      </main>
      <AppNav id={id} />
    </>
  );
}

function SlotManager({ id, slots, onChange }: { id: string; slots: Slot[]; onChange: (s: Slot[]) => void }) {
  const { t } = useI18n();
  const [service, setService] = useState("");
  const [days, setDays] = useState<string[]>(["mon", "tue", "wed", "thu", "fri", "sat"]);
  const [times, setTimes] = useState("11:00, 15:00");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function add() {
    setBusy(true);
    setError(null);
    try {
      const list = times.split(/[,\s]+/).map((x) => x.trim()).filter(Boolean).map((x) => (/^\d:\d\d$/.test(x) ? `0${x}` : x));
      const r = await api<{ slots: Slot[] }>(`/businesses/${id}/slots`, { method: "POST", json: { service, days, times: list, weeks: 2 } });
      onChange(r.slots);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="slots" className="space-y-3 pt-4">
      <h2 id="slots" className="text-lg font-bold">{t("slots_title")}</h2>
      <p className="text-sm text-stone-600">{t("slots_hint")}</p>
      <Card className="space-y-3">
        <Field label={t("slots_service")}>
          <input className={inputCls} value={service} onChange={(e) => setService(e.target.value)} placeholder="Haircut" data-testid="slot-service" />
        </Field>
        <div>
          <span className="mb-1 block text-sm font-medium text-stone-700">{t("slots_days")}</span>
          <div className="flex flex-wrap gap-1.5">
            {DAYS.map((d) => (
              <Chip key={d} className="!px-3 !py-1.5 text-sm" selected={days.includes(d)} onClick={() => setDays(days.includes(d) ? days.filter((x) => x !== d) : [...days, d])}>
                {DAY_LABEL[d]}
              </Chip>
            ))}
          </div>
        </div>
        <Field label={t("slots_times")}>
          <input className={inputCls} value={times} onChange={(e) => setTimes(e.target.value)} inputMode="numeric" />
        </Field>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <Button block loading={busy} disabled={!service.trim() || !days.length} onClick={add}>{t("slots_add")}</Button>
      </Card>
      {slots.length === 0 ? (
        <p className="text-stone-600">{t("slots_none")}</p>
      ) : (
        <ul className="divide-y divide-stone-200 rounded-2xl border border-stone-200 bg-white">
          {slots.slice(0, 40).map((s) => (
            <li key={s.id} className="flex items-center justify-between gap-2 px-4 py-2.5">
              <span>
                <span className="font-medium">{s.service}</span> <span className="text-stone-600">· {s.label}</span>
              </span>
              {s.booked ? (
                <span className="text-sm font-semibold text-green-800">{s.booked}/{s.capacity} booked</span>
              ) : (
                <button
                  aria-label={`Remove ${s.service} ${s.label}`}
                  className="tap px-2 text-stone-500"
                  onClick={async () => {
                    await api(`/businesses/${id}/slots/${s.id}`, { method: "DELETE" });
                    onChange(slots.filter((x) => x.id !== s.id));
                  }}
                >
                  ✕
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
