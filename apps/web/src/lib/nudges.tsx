"use client";
import Link from "next/link";
import { useState } from "react";
import { Button, Card, inputCls } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export type NudgeAction = { id: string; label: string; href?: string; input?: "text" | "hours" };
export type Nudge = { id: string; category: string; title: string; body: string | null; actions: NudgeAction[]; status: string };

/** One nudge, answerable in one tap (or one short answer). */
export function NudgeCard({ bizId, nudge, onDone }: { bizId: string; nudge: Nudge; onDone: (msg?: string) => void }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState<string | null>(null);
  const [open, setOpen] = useState<NudgeAction | null>(null);
  const [text, setText] = useState("");
  const [hours, setHours] = useState({ open: "10:00", close: "14:00" });
  const [error, setError] = useState<string | null>(null);

  async function act(action: string, value?: unknown) {
    setBusy(action);
    setError(null);
    try {
      await api(`/businesses/${bizId}/nudges/${nudge.id}`, { method: "POST", json: { action, value } });
      onDone(action === "dismiss" || action === "mute" ? undefined : "✓");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card className="space-y-3" data-testid={`nudge-${nudge.category}`}>
      <div>
        <p className="font-semibold">{nudge.title}</p>
        {nudge.body && <p className="mt-1 text-sm text-stone-600">{nudge.body}</p>}
      </div>
      {open?.input === "text" && (
        <textarea className={inputCls} rows={3} value={text} onChange={(e) => setText(e.target.value)} aria-label={open.label} autoFocus />
      )}
      {open?.input === "hours" && (
        <div className="flex items-center gap-2">
          <input type="time" className={inputCls} value={hours.open} onChange={(e) => setHours({ ...hours, open: e.target.value })} aria-label="Opens" />
          <span>–</span>
          <input type="time" className={inputCls} value={hours.close} onChange={(e) => setHours({ ...hours, close: e.target.value })} aria-label="Closes" />
        </div>
      )}
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div className="flex flex-wrap gap-2">
        {open ? (
          <>
            <Button className="!py-2" loading={!!busy} onClick={() => act(open.id, open.input === "hours" ? hours : text)}>
              {t("save")}
            </Button>
            <Button variant="ghost" className="!py-2" onClick={() => setOpen(null)}>
              {t("cancel")}
            </Button>
          </>
        ) : (
          nudge.actions.map((a, i) =>
            a.href ? (
              <Link
                key={a.id}
                href={`/b/${bizId}/${a.href}`}
                onClick={() => void api(`/businesses/${bizId}/nudges/${nudge.id}`, { method: "POST", json: { action: a.id } }).catch(() => undefined)}
                className="tap inline-flex items-center rounded-xl border border-stone-300 bg-white px-4 py-2 font-semibold"
              >
                {a.label}
              </Link>
            ) : (
              <Button
                key={a.id}
                variant={i === 0 ? "primary" : "secondary"}
                className="!py-2"
                loading={busy === a.id}
                onClick={() => (a.input ? setOpen(a) : act(a.id))}
              >
                {a.label}
              </Button>
            ),
          )
        )}
      </div>
      {!open && (
        <button className="text-xs text-stone-500 underline" onClick={() => act("mute")}>
          {t("mute_category")}
        </button>
      )}
    </Card>
  );
}
