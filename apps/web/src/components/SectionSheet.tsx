"use client";
import { useEffect, useRef, useState } from "react";
import { HoursPicker, OfferingForm, emptyWeek } from "@/components/editors";
import { Button, Chip, ErrorState, Field, Sheet, Spinner, inputCls } from "@/components/ui";
import { ApiError, api, upload } from "@/lib/api";
import { fmtPrice, type Offering, type Weekly } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { sectionName } from "@/lib/sections";

export type FactField = { path: string; label: string; kind: string; value: any };
export type SectionOptions = {
  id: string;
  type: string;
  variant: string;
  variants: string[];
  hidden: boolean;
  copy: boolean;
  styles: string[];
  lang: string;
  can_move_up: boolean;
  can_move_down: boolean;
  can_hide: boolean;
  image: { current: string | null; position: string; choices: { asset_id: string; src: string; origin: string }[] } | null;
  facts: FactField[];
  because: string | null;
  addable: string[];
};
export type EditFn = (action: string, sectionId: string | null, value?: unknown) => Promise<boolean>;
type Tab = "words" | "layout" | "photo" | "facts" | "missing";

export function SectionSheet({ bizId, sectionId, version, onClose, onEdit, busy, initialTab }: {
  bizId: string;
  /** Open on this tab (deep links from nudges, e.g. ?section=hero&tab=photo). */
  initialTab?: string | null;
  sectionId: string | null;
  version: number;
  onClose: () => void;
  onEdit: EditFn;
  busy: boolean;
}) {
  const { t, lang } = useI18n();
  const [opts, setOpts] = useState<SectionOptions | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab | null>(null);
  const [notRight, setNotRight] = useState(false);

  useEffect(() => {
    if (!sectionId) return;
    setError(null);
    api<SectionOptions>(`/businesses/${bizId}/site/sections/${sectionId}`)
      .then((o) => {
        setOpts(o);
        setTab((cur) => cur ?? (o.copy ? "words" : o.image ? "photo" : o.facts.length ? "facts" : "layout"));
      })
      .catch((e: ApiError) => setError(e.message));
  }, [bizId, sectionId, version]);

  useEffect(() => {
    setTab((initialTab as Tab | null | undefined) ?? null);
    setNotRight(false);
    setOpts(null);
  }, [sectionId, initialTab]);

  if (!sectionId) return null;
  const title = opts ? sectionName(opts.type, lang) : "";
  const tabs: Tab[] = opts ? [opts.copy && "words", "layout", opts.image && "photo", opts.facts.length > 0 && "facts"].filter(Boolean) as Tab[] : [];

  const pick = (which: "words" | "facts" | "look" | "missing") => {
    setNotRight(false);
    setTab(which === "look" ? "layout" : which === "words" && !opts?.copy ? "facts" : which);
  };

  return (
    <Sheet open onClose={onClose} title={title}>
      <div data-testid="section-sheet" data-section={sectionId}>
        {error && <ErrorState message={error} />}
        {!opts && !error && <div className="py-6 text-center"><Spinner /></div>}
        {opts && (
          <>
            {opts.hidden && <p className="mb-2 inline-block rounded-full bg-stone-100 px-2 py-0.5 text-xs text-stone-600">{t("hidden_badge")}</p>}
            <button
              onClick={() => setNotRight((v) => !v)}
              className="mb-3 w-full rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-left font-semibold text-amber-900"
              aria-expanded={notRight}
            >
              ⚑ {t("not_right")}
            </button>
            {notRight && (
              <div className="mb-4 grid grid-cols-2 gap-2" data-testid="not-right">
                <Chip onClick={() => pick("words")}>{t("nr_wording")}</Chip>
                <Chip onClick={() => pick("facts")}>{t("nr_wrong")}</Chip>
                <Chip onClick={() => pick("look")}>{t("nr_look")}</Chip>
                <Chip onClick={() => pick("missing")}>{t("nr_missing")}</Chip>
              </div>
            )}
            <div className="mb-4 flex gap-1 overflow-x-auto rounded-full bg-stone-100 p-1" role="tablist">
              {tabs.map((k) => (
                <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                  className={`flex-1 whitespace-nowrap rounded-full px-3 py-2 text-sm font-semibold ${tab === k ? "bg-white shadow" : "text-stone-600"}`}>
                  {t(`tab_${k}`)}
                </button>
              ))}
            </div>
            {busy && <p className="mb-3 flex items-center gap-2 text-sm text-stone-600" role="status"><Spinner small /> {t("saving")}</p>}
            <fieldset disabled={busy} className="disabled:opacity-60">
              {tab === "words" && <WordsTab opts={opts} onEdit={onEdit} />}
              {tab === "layout" && <LayoutTab opts={opts} onEdit={onEdit} />}
              {tab === "photo" && opts.image && <PhotoTab bizId={bizId} opts={opts} onEdit={onEdit} />}
              {tab === "facts" && <FactsTab opts={opts} onEdit={onEdit} />}
              {tab === "missing" && <MissingTab opts={opts} onEdit={onEdit} goFacts={() => setTab("facts")} />}
            </fieldset>
          </>
        )}
      </div>
    </Sheet>
  );
}

function WordsTab({ opts, onEdit }: { opts: SectionOptions; onEdit: EditFn }) {
  const { t } = useI18n();
  if (!opts.copy) return <p className="text-stone-600">{t("facts_only")}</p>;
  const styles = opts.styles.filter((s) => s !== `lang:${opts.lang}`);
  return (
    <div>
      <div className="grid grid-cols-2 gap-2">
        {styles.map((s) => (
          <Chip key={s} onClick={() => onEdit("copy", opts.id, s)} data-style={s}>
            {t(`st_${s}`)}
          </Chip>
        ))}
      </div>
      <p className="mt-3 text-sm text-stone-500">{t("words_note")}</p>
    </div>
  );
}

function LayoutTab({ opts, onEdit }: { opts: SectionOptions; onEdit: EditFn }) {
  const { t } = useI18n();
  return (
    <div className="space-y-2">
      {opts.variants.length > 1 && (
        <Button variant="secondary" block onClick={() => onEdit("variant", opts.id)}>↻ {t("another_layout")}</Button>
      )}
      <div className="flex gap-2">
        <Button variant="secondary" className="flex-1" disabled={!opts.can_move_up} onClick={() => onEdit("move", opts.id, "up")}>↑ {t("move_up")}</Button>
        <Button variant="secondary" className="flex-1" disabled={!opts.can_move_down} onClick={() => onEdit("move", opts.id, "down")}>↓ {t("move_down")}</Button>
      </div>
      {opts.can_hide && (
        <Button variant={opts.hidden ? "secondary" : "danger"} block onClick={() => onEdit(opts.hidden ? "show" : "hide", opts.id)}>
          {opts.hidden ? t("show") : t("hide")}
        </Button>
      )}
      <p className="pt-3 text-xs font-semibold uppercase tracking-wide text-stone-500">{t("whole_site")}</p>
      <Button variant="secondary" block onClick={() => onEdit("look", null)}>🎨 {t("different_look")}</Button>
    </div>
  );
}

function PhotoTab({ bizId, opts, onEdit }: { bizId: string; opts: SectionOptions; onEdit: EditFn }) {
  const { t } = useI18n();
  const img = opts.image!;
  const file = useRef<HTMLInputElement>(null);
  const [err, setErr] = useState<string | null>(null);
  const onFile = async (f: File | undefined) => {
    if (!f) return;
    setErr(null);
    try {
      const r = await upload<{ asset: { id: string } }>(`/businesses/${bizId}/assets`, f, f.name, { purpose: "editor" });
      await onEdit("photo", opts.id, r.asset.id);
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  return (
    <div className="space-y-4">
      <div>
        <p className="mb-2 font-semibold">{t("choose_photo")}</p>
        <div className="grid grid-cols-3 gap-2" data-testid="photo-choices">
          {img.choices.map((c) => (
            <button key={c.asset_id} onClick={() => onEdit("photo", opts.id, c.asset_id)} aria-pressed={img.current === c.asset_id}
              className={`aspect-square overflow-hidden rounded-xl border-2 ${img.current === c.asset_id ? "border-brand" : "border-transparent"}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={c.src} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
          <button onClick={() => onEdit("photo", opts.id, null)} aria-pressed={!img.current}
            className={`flex aspect-square items-center justify-center rounded-xl border-2 bg-stone-50 text-sm text-stone-500 ${!img.current ? "border-brand" : "border-stone-200"}`}>
            {t("no_photo")}
          </button>
        </div>
        <input ref={file} type="file" accept="image/*" className="hidden" onChange={(e) => onFile(e.target.files?.[0])} data-testid="photo-upload" />
        <Button variant="secondary" block className="mt-2" onClick={() => file.current?.click()}>📷 {t("upload_new")}</Button>
        {err && <p className="mt-2 text-sm text-red-700">{err}</p>}
      </div>
      {img.current && (
        <div>
          <p className="mb-2 font-semibold">{t("crop")}</p>
          <div className="flex gap-2">
            {(["top", "center", "bottom"] as const).map((p) => (
              <Chip key={p} selected={img.position === p} className="flex-1 text-center" onClick={() => onEdit("crop", opts.id, p)}>
                {t(`crop_${p}`)}
              </Chip>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function FactsTab({ opts, onEdit }: { opts: SectionOptions; onEdit: EditFn }) {
  const { t } = useI18n();
  return (
    <div className="space-y-5">
      <p className="text-sm text-stone-500">{t("facts_note")}</p>
      {opts.facts.map((f) => (
        <FactEditor key={f.path} field={f} onSave={(value) => onEdit("fact", opts.id, { path: f.path, ...value })} />
      ))}
    </div>
  );
}

function FactEditor({ field, onSave }: { field: FactField; onSave: (v: { value?: unknown; item_id?: string; remove?: boolean }) => Promise<boolean> }) {
  const { t } = useI18n();
  const initial = field.kind === "list" ? ((field.value as string[] | null) ?? []).join("\n") : field.value ?? "";
  const [v, setV] = useState<any>(field.kind === "hours" ? field.value ?? emptyWeek() : initial);
  const [editing, setEditing] = useState<string | null>(null);
  useEffect(() => setV(field.kind === "hours" ? field.value ?? emptyWeek() : initial), [field.value]); // eslint-disable-line react-hooks/exhaustive-deps

  if (field.kind === "offerings") {
    const items = (field.value as Offering[]) ?? [];
    return (
      <div data-testid={`fact-${field.path}`}>
        <p className="mb-2 font-semibold">{field.label}</p>
        <ul className="divide-y divide-stone-100 rounded-2xl border border-stone-200">
          {items.map((o) => (
            <li key={o.id} className="px-3 py-2">
              {editing === o.id ? (
                <OfferingForm initial={o} onCancel={() => setEditing(null)}
                  onSave={async (n) => { if (await onSave({ item_id: o.id, value: { name: n.name, price: n.price, is_bestseller: n.is_bestseller } })) setEditing(null); }} />
              ) : (
                <div className="flex items-center justify-between gap-2">
                  <span className="min-w-0"><span className="font-medium">{o.name}</span> <span className="text-sm text-stone-500">{fmtPrice(o.price)}</span></span>
                  <span className="flex shrink-0 gap-3 text-sm">
                    <button className="font-semibold text-brand" onClick={() => setEditing(o.id)} aria-label={`${t("edit")} ${o.name}`}>{t("edit")}</button>
                    <button className="text-red-700" onClick={() => onSave({ item_id: o.id, remove: true })} aria-label={`${t("remove")} ${o.name}`}>{t("remove")}</button>
                  </span>
                </div>
              )}
            </li>
          ))}
        </ul>
        {editing === "new" ? (
          <div className="mt-2 rounded-2xl border border-stone-200 p-3">
            <OfferingForm onCancel={() => setEditing(null)} onSave={async (n) => { if (await onSave({ value: n })) setEditing(null); }} />
          </div>
        ) : (
          <Button variant="secondary" block className="mt-2" onClick={() => setEditing("new")}>+ {t("add_item")}</Button>
        )}
      </div>
    );
  }

  const save = () => {
    let value: unknown = v;
    if (field.kind === "list") value = String(v).split("\n").map((x) => x.trim()).filter(Boolean);
    if (field.kind === "number") value = v === "" ? null : Number(v);
    return onSave({ value });
  };
  return (
    <div data-testid={`fact-${field.path}`}>
      {field.kind === "hours" ? (
        <>
          <p className="mb-2 font-semibold">{field.label}</p>
          <HoursPicker value={v as Weekly} onChange={setV} />
        </>
      ) : (
        <Field label={field.label}>
          {field.kind === "textarea" || field.kind === "list" ? (
            <textarea className={`${inputCls} min-h-24`} value={v} onChange={(e) => setV(e.target.value)} />
          ) : (
            <input className={inputCls} value={v ?? ""} onChange={(e) => setV(e.target.value)}
              type={field.kind === "email" ? "email" : field.kind === "tel" ? "tel" : "text"}
              inputMode={field.kind === "number" ? "decimal" : field.kind === "tel" ? "tel" : undefined} />
          )}
        </Field>
      )}
      <Button className="mt-2" block onClick={save}>{t("save")}</Button>
    </div>
  );
}

function MissingTab({ opts, onEdit, goFacts }: { opts: SectionOptions; onEdit: EditFn; goFacts: () => void }) {
  const { t, lang } = useI18n();
  return (
    <div className="space-y-2" data-testid="missing">
      {opts.addable.length ? (
        <>
          <p className="font-semibold">{t("add_section")}</p>
          {opts.addable.map((type) => (
            <Button key={type} variant="secondary" block onClick={() => onEdit("add", null, type)}>+ {sectionName(type, lang)}</Button>
          ))}
        </>
      ) : (
        <p className="text-stone-600">{t("nothing_to_add")}</p>
      )}
      {opts.facts.length > 0 && <Button variant="ghost" block onClick={goFacts}>{t("tab_facts")} →</Button>}
    </div>
  );
}
