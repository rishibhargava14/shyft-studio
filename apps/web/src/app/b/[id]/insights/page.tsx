"use client";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { BarList, ColumnChart, StatTile, TableToggle, dayLabel } from "@/components/charts";
import { Card, ErrorState, Loading, TopBar } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { sectionName } from "@/lib/sections";

type Insights = {
  visits: number;
  taps: number;
  leads: number;
  cta: Record<string, number>;
  top_sections: { id: string; views: number }[];
  daily: { date: string; visits: number; taps: number; leads: number }[];
  previous: { visits: number; taps: number; leads: number };
  suggestion: string;
  digests: { week_start: string; visits: number; taps: number; leads: number; suggestion: string }[];
};
const CTA_LABEL: Record<string, string> = { call: "Call", whatsapp: "WhatsApp", directions: "Directions", booking: "Book", form: "Form", contact: "Form", callback: "Callback" };
const RANGES = [7, 28, 90];

export default function InsightsPage() {
  const { id } = useParams<{ id: string }>();
  const { t, lang } = useI18n();
  const [days, setDays] = useState(28);
  const [data, setData] = useState<Insights | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await api<Insights>(`/businesses/${id}/insights?days=${days}`));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [id, days]);
  useEffect(() => {
    void load();
  }, [load]);

  if (error && !data) return <main className="p-4"><ErrorState message={error} onRetry={load} /></main>;
  if (!data) return <Loading />;
  const note = t("vs_prev").replace("{n}", String(days));
  const labels = { visits: t("visits").toLowerCase(), taps: t("taps").toLowerCase(), leads: t("enquiries").toLowerCase() };
  const ctaRows = Object.entries(data.cta).map(([k, v]) => ({ label: CTA_LABEL[k] ?? k, value: v })).sort((a, b) => b.value - a.value);
  const secRows = data.top_sections.map((s) => ({ label: sectionName(s.id, lang), value: s.views }));

  return (
    <>
      <TopBar title={t("insights_title")} back={`/b/${id}`} />
      <main className="mx-auto max-w-lg space-y-5 p-4 pb-28">
        <div className="flex gap-2" role="group" aria-label="Date range">
          {RANGES.map((r) => (
            <button
              key={r}
              aria-pressed={days === r}
              onClick={() => setDays(r)}
              className={`tap whitespace-nowrap rounded-full border px-4 py-1.5 text-sm ${days === r ? "border-stone-900 bg-stone-900 font-semibold text-white" : "border-stone-300 bg-white"}`}
            >
              {days === r && "✓ "}
              {lang === "hi" ? `${r} दिन` : `${r} days`}
            </button>
          ))}
        </div>

        <div className={`space-y-5 transition-opacity ${loading ? "opacity-50" : ""}`}>
          <div className="grid grid-cols-2 gap-2">
            <div className="col-span-2">
              <StatTile hero label={t("visits")} value={data.visits} prev={data.previous.visits} periodNote={note} />
            </div>
            <StatTile label={t("taps")} value={data.taps} prev={data.previous.taps} />
            <StatTile label={t("enquiries")} value={data.leads} prev={data.previous.leads} />
          </div>

          <p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-950">
            💡 <strong>{t("tip")}:</strong> {data.suggestion}
          </p>

          <Card>
            {data.visits === 0 ? (
              <p className="text-stone-600">{t("no_data_yet")}</p>
            ) : (
              <ColumnChart title={t("chart_visits")} days={data.daily} labels={labels} />
            )}
            <TableToggle
              show={t("show_table")}
              hide={t("hide_table")}
              head={["Date", t("visits"), t("taps"), t("enquiries")]}
              rows={data.daily.map((d) => [dayLabel(d.date, true), d.visits, d.taps, d.leads])}
            />
          </Card>

          {ctaRows.length > 0 && (
            <Card>
              <BarList title={t("chart_taps")} rows={ctaRows} testId="cta-bars" />
              <TableToggle show={t("show_table")} hide={t("hide_table")} head={["Button", t("taps")]} rows={ctaRows.map((r) => [r.label, r.value])} />
            </Card>
          )}

          {secRows.length > 0 && (
            <Card>
              <BarList title={t("chart_sections")} rows={secRows} />
              <TableToggle show={t("show_table")} hide={t("hide_table")} head={["Section", "Views"]} rows={secRows.map((r) => [r.label, r.value])} />
            </Card>
          )}

          {data.digests.length > 0 && (
            <section>
              <h2 className="mb-2 font-bold">{t("past_weeks")}</h2>
              <ul className="space-y-2">
                {data.digests.map((d) => (
                  <li key={d.week_start}>
                    <Card className="!p-3 text-sm">
                      <p className="font-semibold">{dayLabel(d.week_start)} →</p>
                      <p>
                        {d.visits} {labels.visits} · {d.taps} {labels.taps} · {d.leads} {labels.leads}
                      </p>
                      <p className="mt-1 text-stone-600">💡 {d.suggestion}</p>
                    </Card>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </main>
      <AppNav id={id} />
    </>
  );
}
