"use client";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { HoursPicker, OfferingForm, emptyWeek } from "@/components/editors";
import { PhotoPicker } from "@/components/PhotoPicker";
import { Button, Card, Chip, ErrorState, Loading, Sheet, TopBar, inputCls } from "@/components/ui";
import { api, upload } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { fmtPrice, summarizeWeek, type Offering, type Weekly } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

type CardT = {
  path: string;
  label: string;
  value: any;
  display: any;
  badge: string;
  source: string;
  confidence: number;
  confirmed: boolean;
};
type Review = { groups: { key: string; title: string; cards: CardT[] }[]; unconfirmed: number };

const CATEGORIES = [
  ["bakery_cafe", "Bakery / Café"],
  ["salon_spa", "Salon / Spa"],
  ["home_services", "Home services"],
  ["clinic", "Clinic"],
  ["tutor_coaching", "Tutor / Coaching"],
  ["other", "Other"],
];

function Badge({ text, confirmed }: { text: string; confirmed: boolean }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${confirmed ? "bg-green-100 text-green-800" : "bg-sky-100 text-sky-800"}`}>
      {confirmed ? "✓ confirmed" : text}
    </span>
  );
}

function ValueView({ card, onRemoveItem }: { card: CardT; onRemoveItem: (id: string, kind: "item" | "photo" | "text") => void }) {
  const v = card.value;
  switch (card.path) {
    case "hours.weekly":
      return (
        <ul className="text-sm text-stone-700">
          {summarizeWeek(v as Weekly).map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      );
    case "offerings":
      return (
        <ul className="divide-y divide-stone-100">
          {(v as Offering[]).map((o) => (
            <li key={o.id} className="flex items-center justify-between gap-2 py-2">
              <span className="min-w-0">
                <span className="block truncate">{o.name}</span>
                <span className="text-sm text-stone-500">{fmtPrice(o.price)}</span>
              </span>
              <button className="tap px-2 text-stone-400" aria-label={`Remove ${o.name}`} onClick={() => onRemoveItem(o.id, "item")}>
                ✕
              </button>
            </li>
          ))}
        </ul>
      );
    case "proof.reviews":
      return (
        <ul className="space-y-2">
          {v.map((r: any) => (
            <li key={r.id} className="flex gap-2 rounded-xl bg-stone-50 p-2 text-sm">
              <span className="flex-1">
                “{r.text}” <span className="text-stone-500">— {r.author}{r.rating ? `, ${r.rating}★` : ""}</span>
              </span>
              <button className="px-1 text-stone-400" aria-label={`Remove review by ${r.author}`} onClick={() => onRemoveItem(r.id, "item")}>
                ✕
              </button>
            </li>
          ))}
        </ul>
      );
    case "visual.photos":
      return (
        <div className="grid grid-cols-3 gap-2">
          {card.display.map((p: any) => (
            <div key={p.asset_id} className="relative">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={p.url} alt={p.caption ?? p.tags.join(", ")} className="aspect-square w-full rounded-lg object-cover" />
              <button
                className="absolute right-1 top-1 rounded-full bg-black/60 px-1.5 text-xs text-white"
                aria-label="Remove photo"
                onClick={() => onRemoveItem(p.asset_id, "photo")}
              >
                ✕
              </button>
              {p.attribution && <p className="mt-0.5 truncate text-[10px] text-stone-500">{p.attribution}</p>}
            </div>
          ))}
        </div>
      );
    case "visual.logo_asset_id":
      // eslint-disable-next-line @next/next/no-img-element
      return <img src={card.display.url} alt="Logo" className="h-16 w-16 rounded-lg object-contain" />;
    case "visual.brand_colors":
      return (
        <div className="flex gap-2">
          {v.map((c: string) => (
            <span key={c} className="h-8 w-8 rounded-full border border-stone-200" style={{ background: c }} title={c} />
          ))}
        </div>
      );
    case "story.differentiators":
      return (
        <ul className="list-disc pl-5 text-sm">
          {v.map((d: string) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      );
    case "proof.rating":
      return <p className="text-lg font-semibold">{v} ★</p>;
    default:
      return <p className="break-words">{String(card.display ?? v)}</p>;
  }
}

function FixSheet({ card, onClose, onSave }: { card: CardT; onClose: () => void; onSave: (value: any, itemId?: string) => void }) {
  const [text, setText] = useState(typeof card.value === "string" || typeof card.value === "number" ? String(card.value) : "");
  const [week, setWeek] = useState<Weekly>(card.path === "hours.weekly" ? card.value : emptyWeek());
  const [editing, setEditing] = useState<Offering | null>(null);

  if (card.path === "identity.category")
    return (
      <div className="grid grid-cols-2 gap-2">
        {CATEGORIES.map(([v, l]) => (
          <Chip key={v} selected={card.value === v} onClick={() => onSave(v)}>
            {l}
          </Chip>
        ))}
      </div>
    );
  if (card.path === "hours.weekly")
    return (
      <div className="space-y-4">
        <HoursPicker value={week} onChange={setWeek} />
        <Button block onClick={() => onSave(week)}>
          Save hours
        </Button>
      </div>
    );
  if (card.path === "offerings")
    return editing ? (
      <OfferingForm
        initial={editing}
        onCancel={() => setEditing(null)}
        onSave={(o) => onSave({ name: o.name, price: o.price, is_bestseller: o.is_bestseller }, editing.id)}
      />
    ) : (
      <ul className="divide-y divide-stone-100">
        {(card.value as Offering[]).map((o) => (
          <li key={o.id}>
            <button className="tap flex w-full justify-between py-2 text-left" onClick={() => setEditing(o)}>
              <span>{o.name}</span>
              <span className="text-stone-500">{fmtPrice(o.price)} ✎</span>
            </button>
          </li>
        ))}
      </ul>
    );
  if (typeof card.value === "string" || typeof card.value === "number")
    return (
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          onSave(typeof card.value === "number" ? Number(text) : text.trim());
        }}
      >
        <input className={inputCls} value={text} onChange={(e) => setText(e.target.value)} aria-label={card.label} autoFocus />
        <div className="flex gap-2">
          <Button type="button" variant="secondary" className="flex-1" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" className="flex-1">
            Save
          </Button>
        </div>
      </form>
    );
  return <p className="text-stone-600">Use ✕ on the items you want to remove.</p>;
}

function DiscoverInner() {
  useMe();
  const { t } = useI18n();
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const notes = (useSearchParams().get("notes") ?? "").split("|").filter(Boolean);
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fixing, setFixing] = useState<CardT | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api<Review>(`/businesses/${id}/discovery`).then(setReview).catch((e) => setError(e.message));
  }, [id]);
  useEffect(load, [load]);

  async function act(action: string, body: Record<string, unknown>) {
    try {
      setReview(await api<Review>(`/businesses/${id}/discovery/${action}`, { method: "POST", json: body }));
      setFixing(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function removeItem(card: CardT, itemId: string, kind: "item" | "photo" | "text") {
    if (kind === "photo") act("fix", { path: card.path, value: card.value.filter((p: any) => p.asset_id !== itemId) });
    else act("remove", { path: card.path, item_id: itemId });
  }

  async function addPhotos(files: File[]) {
    for (const [i, f] of files.entries()) {
      setBusy(`Reading photo ${i + 1} of ${files.length}…`);
      try {
        const r = await upload<{ review: Review }>(`/businesses/${id}/assets`, f, f.name, { purpose: "discovery" });
        setReview(r.review);
      } catch (e) {
        setError(`${f.name}: ${(e as Error).message}`);
      }
    }
    setBusy(null);
  }

  return (
    <>
      <TopBar back="/start" title={t("found_title")} />
      <main className="mx-auto max-w-lg space-y-4 p-4 pb-32">
        <p className="text-stone-600">{t("found_sub")}</p>
        {notes.map((n) => (
          <p key={n} className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
            {n}
          </p>
        ))}
        {error && <ErrorState message={error} onRetry={load} />}
        {!review && !error && <Loading />}
        {review?.groups.length === 0 && (
          <Card>
            <p>We didn't find anything yet — that's fine. Add photos below or continue and we'll ask a few quick questions.</p>
          </Card>
        )}
        {review?.groups.map((g) => (
          <section key={g.key} aria-labelledby={`g-${g.key}`}>
            <h2 id={`g-${g.key}`} className="mb-2 mt-4 text-sm font-bold uppercase tracking-wide text-stone-500">
              {g.title}
            </h2>
            <div className="space-y-3">
              {g.cards.map((c) => (
                <Card key={c.path} className={c.confirmed ? "border-green-200" : ""}>
                  <div data-testid={`card-${c.path}`}>
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-stone-500">{c.label}</span>
                      <Badge text={c.badge} confirmed={c.confirmed} />
                    </div>
                    <ValueView card={c} onRemoveItem={(itemId, kind) => removeItem(c, itemId, kind)} />
                    <div className="mt-3 flex gap-2">
                      {!c.confirmed && (
                        <button className="tap flex-1 rounded-xl bg-green-50 font-semibold text-green-800" onClick={() => act("confirm", { path: c.path })} aria-label={`Confirm ${c.label}`}>
                          ✓ Right
                        </button>
                      )}
                      <button className="tap flex-1 rounded-xl bg-stone-100 font-semibold" onClick={() => setFixing(c)} aria-label={`Fix ${c.label}`}>
                        ✎ Fix
                      </button>
                      <button className="tap rounded-xl bg-stone-100 px-4 text-stone-600" onClick={() => act("remove", { path: c.path })} aria-label={`Remove ${c.label}`}>
                        ✕
                      </button>
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          </section>
        ))}
        <PhotoPicker label={busy ?? "Add more photos"} hint="Menu, rate card, visiting card, products, Instagram screenshots" onFiles={addPhotos} />
      </main>
      <div className="fixed inset-x-0 bottom-0 border-t border-stone-200 bg-white p-4">
        <div className="mx-auto flex max-w-lg gap-2">
          {review && review.unconfirmed > 0 && (
            <Button variant="secondary" className="flex-1" onClick={() => act("confirm_all", { path: "*" })}>
              {t("confirm_all")}
            </Button>
          )}
          <Button className="flex-1" onClick={() => router.push(`/b/${id}/interview`)}>
            {t("looks_good")} →
          </Button>
        </div>
      </div>
      <Sheet open={!!fixing} onClose={() => setFixing(null)} title={fixing ? `Fix: ${fixing.label}` : ""}>
        {fixing && <FixSheet card={fixing} onClose={() => setFixing(null)} onSave={(value, itemId) => act("fix", { path: fixing.path, value, item_id: itemId })} />}
      </Sheet>
    </>
  );
}

export default function DiscoverPage() {
  return (
    <Suspense>
      <DiscoverInner />
    </Suspense>
  );
}
