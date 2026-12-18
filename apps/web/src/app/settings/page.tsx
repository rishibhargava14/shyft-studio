"use client";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Button, Card, Chip, ErrorState, Field, Loading, TopBar, inputCls } from "@/components/ui";
import { api, setToken } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { type Lang, useI18n } from "@/lib/i18n";

type CatalogueItem = { provider: string; label: string; models: string[]; needs_key?: boolean; extra?: string[] };
type ProviderRow = {
  kind: string;
  provider: string;
  model: string | null;
  origin: "owner" | "env" | "mock";
  key_hint: string | null;
  extra: Record<string, string>;
  catalogue: CatalogueItem[];
};
type Settings = { name: string | null; email: string | null; phone: string; language: Lang; muted_nudges: string[]; providers: ProviderRow[] };

const KIND: Record<string, { title: string; hi: string; why: string }> = {
  llm: { title: "Writing", hi: "लिखना", why: "Writes your website text and understands your update messages." },
  vision: { title: "Reading photos", hi: "फ़ोटो पढ़ना", why: "Reads your menu board, rate card and visiting card." },
  stt: { title: "Voice notes", hi: "वॉइस नोट", why: "Turns your voice answers and voice updates into text." },
  places: { title: "Finding your business", hi: "बिज़नेस ढूँढना", why: "Looks up your Google listing, hours and reviews." },
  stock: { title: "Stock photos", hi: "स्टॉक फ़ोटो", why: "Only used when you have no photo for the top of your page." },
  channel: { title: "WhatsApp updates", hi: "WhatsApp अपडेट", why: "Lets you send updates and get enquiries on your own WhatsApp." },
};
const NUDGES: [string, string][] = [
  ["reviews", "New Google reviews"],
  ["prices", "Checking your prices"],
  ["stock_photos", "Replacing sample photos"],
  ["faq", "Questions customers keep asking"],
  ["festival", "Festival opening hours"],
];
const ORIGIN = { owner: "Your key", env: "Server default", mock: "Demo mode (no key)" };

export default function SettingsPage() {
  const router = useRouter();
  const me = useMe();
  const { setLang } = useI18n();
  const [s, setS] = useState<Settings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);

  const load = useCallback(() => api<Settings>("/settings").then(setS).catch((e) => setError(e.message)), []);
  useEffect(() => {
    void load();
  }, [load]);
  const flash = (m: string) => {
    setSaved(m);
    setTimeout(() => setSaved(null), 1800);
  };

  async function patch(body: Partial<Settings>) {
    try {
      setS(await api<Settings>("/settings", { method: "PATCH", json: body }));
      if (body.language) setLang(body.language);
      flash("Saved");
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (error && !s) return <main className="p-4"><ErrorState message={error} onRetry={load} /></main>;
  if (!s) return <Loading />;
  const home = me?.businesses.length ? `/b/${me.businesses[me.businesses.length - 1].id}` : "/dashboard";

  return (
    <>
      <TopBar back={home} title="Settings" />
      <main className="mx-auto max-w-lg space-y-6 p-4 pb-16">
        <Profile s={s} onSave={patch} />

        <section aria-labelledby="sugg" className="space-y-2">
          <h2 id="sugg" className="text-lg font-bold">Suggestions we send you</h2>
          <p className="text-sm text-stone-600">At most 2 a week. Turn off anything you don't want.</p>
          <Card className="divide-y divide-stone-100 !p-0">
            {NUDGES.map(([k, label]) => {
              const on = !s.muted_nudges.includes(k);
              return (
                <label key={k} className="flex cursor-pointer items-center justify-between gap-3 px-4 py-3">
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    role="switch"
                    className="h-6 w-6 accent-[#c2410c]"
                    checked={on}
                    onChange={() => patch({ muted_nudges: on ? [...s.muted_nudges, k] : s.muted_nudges.filter((x) => x !== k) })}
                  />
                </label>
              );
            })}
          </Card>
        </section>

        <section aria-labelledby="ai" className="space-y-2">
          <h2 id="ai" className="text-lg font-bold">AI models & API keys</h2>
          <p className="text-sm text-stone-600">
            Optional. By default we use the server&apos;s setup. Add your own key from any provider and pick the model — your key is
            stored encrypted and never shown again.
          </p>
          <div className="space-y-3">
            {s.providers.map((p) => (
              <ProviderCard key={p.kind} row={p} onChange={(providers) => setS({ ...s, providers })} flash={flash} />
            ))}
          </div>
        </section>

        <div className="flex flex-wrap gap-2 pt-2">
          {me?.is_admin && (
            <Button variant="secondary" onClick={() => router.push("/admin/llm")}>
              AI call log (admin)
            </Button>
          )}
          <Button
            variant="danger"
            onClick={() => {
              setToken(null);
              router.replace("/login");
            }}
          >
            Log out
          </Button>
        </div>
      </main>
      {saved && (
        <div role="status" className="fixed inset-x-0 bottom-6 z-40 mx-auto w-fit rounded-full bg-stone-900 px-4 py-2 text-white">
          ✓ {saved}
        </div>
      )}
      {error && s && <p role="alert" className="fixed inset-x-4 bottom-16 rounded-xl bg-red-50 p-3 text-red-800">{error}</p>}
    </>
  );

}

function Profile({ s, onSave }: { s: Settings; onSave: (b: Partial<Settings>) => void }) {
  const { t } = useI18n();
  const [name, setName] = useState(s.name ?? "");
  const [email, setEmail] = useState(s.email ?? "");
  return (
    <section aria-labelledby="you" className="space-y-2">
      <h2 id="you" className="text-lg font-bold">You</h2>
      <Card className="space-y-3">
        <Field label="Your name">
          <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
        </Field>
        <Field label="Email (for enquiries and your weekly summary)">
          <input className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} type="email" inputMode="email" autoComplete="email" />
        </Field>
        <div>
          <span className="mb-1 block text-sm font-medium text-stone-700">Language</span>
          <div className="flex gap-2">
            {(["en", "hi"] as const).map((l) => (
              <Chip key={l} selected={s.language === l} onClick={() => onSave({ language: l })} className="!py-2">
                {l === "en" ? "English" : "हिंदी"}
              </Chip>
            ))}
          </div>
        </div>
        <p className="text-sm text-stone-600">
          WhatsApp number: <strong>{s.phone}</strong> — messages from this number update your website.
        </p>
        <Button onClick={() => onSave({ name, email })} disabled={name === (s.name ?? "") && email === (s.email ?? "")}>
          {t("save")}
        </Button>
      </Card>
    </section>
  );
}

function ProviderCard({ row, onChange, flash }: { row: ProviderRow; onChange: (p: ProviderRow[]) => void; flash: (m: string) => void }) {
  const { lang } = useI18n();
  const meta = KIND[row.kind] ?? { title: row.kind, hi: row.kind, why: "" };
  const known = row.catalogue.find((c) => c.provider === row.provider);
  const [open, setOpen] = useState(false);
  const [provider, setProvider] = useState(row.origin === "owner" ? row.provider : row.catalogue[0].provider);
  const [custom, setCustom] = useState("");
  const [model, setModel] = useState(row.origin === "owner" ? row.model ?? "" : "");
  const [key, setKey] = useState("");
  const [extra, setExtra] = useState<Record<string, string>>(row.extra ?? {});
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [test, setTest] = useState<string | null>(null);
  const isOther = provider === "__other";
  const choice = row.catalogue.find((c) => c.provider === provider);
  const needsKey = !isOther && choice?.needs_key === false ? false : true;
  const allowOther = row.kind === "llm" || row.kind === "vision";

  async function run(label: string, fn: () => Promise<{ providers: ProviderRow[] }>) {
    setBusy(label);
    setError(null);
    try {
      onChange((await fn()).providers);
      flash("Saved");
      setOpen(false);
      setKey("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card data-testid={`provider-${row.kind}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold">{lang === "hi" ? meta.hi : meta.title}</p>
          <p className="text-sm text-stone-600">{meta.why}</p>
          <p className="mt-1 text-sm">
            <span className="font-medium">{known?.label ?? row.provider}</span>
            {row.model && <span className="text-stone-600"> · {row.model}</span>}
          </p>
          <span className={`mt-1 inline-block rounded-full px-2 py-0.5 text-xs font-semibold ${row.origin === "owner" ? "bg-green-100 text-green-900" : "bg-stone-100 text-stone-700"}`}>
            {ORIGIN[row.origin]}
            {row.origin === "owner" && row.key_hint ? ` ${row.key_hint}` : ""}
          </span>
        </div>
        {!open && (
          <Button variant="secondary" className="!px-3 !py-2 text-sm" onClick={() => setOpen(true)}>
            Change
          </Button>
        )}
      </div>

      {open && (
        <div className="mt-3 space-y-3 border-t border-stone-100 pt-3">
          <Field label="Provider">
            <select className={inputCls} value={provider} onChange={(e) => { setProvider(e.target.value); setModel(""); }} data-testid={`provider-select-${row.kind}`}>
              {row.catalogue.map((c) => (
                <option key={c.provider} value={c.provider}>{c.label}</option>
              ))}
              {allowOther && <option value="__other">Other (any LiteLLM provider)</option>}
            </select>
          </Field>
          {isOther && (
            <Field label="Provider name (LiteLLM prefix, e.g. deepseek, together_ai, bedrock)">
              <input className={inputCls} value={custom} onChange={(e) => setCustom(e.target.value.trim())} />
            </Field>
          )}
          {(isOther || (choice?.models.length ?? 0) > 0) && (
            <Field label="Model">
              <input className={inputCls} value={model} onChange={(e) => setModel(e.target.value)} list={`models-${row.kind}`} placeholder={choice?.models[0] ?? "model name"} data-testid={`model-${row.kind}`} />
              <datalist id={`models-${row.kind}`}>
                {(choice?.models ?? []).map((m) => <option key={m} value={m} />)}
              </datalist>
            </Field>
          )}
          {needsKey && (
            <Field label={row.origin === "owner" ? "API key (leave empty to keep your saved key)" : "API key"}>
              <input className={inputCls} value={key} onChange={(e) => setKey(e.target.value)} type="password" autoComplete="off" spellCheck={false} data-testid={`key-${row.kind}`} />
            </Field>
          )}
          {(choice?.extra ?? []).map((x) => (
            <Field key={x} label={x.replace(/_/g, " ")}>
              <input className={inputCls} value={extra[x] ?? ""} onChange={(e) => setExtra({ ...extra, [x]: e.target.value })} />
            </Field>
          ))}
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <div className="flex flex-wrap gap-2">
            <Button
              className="!py-2"
              loading={busy === "save"}
              disabled={isOther && !custom}
              onClick={() =>
                run("save", () =>
                  api(`/settings/providers/${row.kind}`, {
                    method: "PUT",
                    json: { provider: isOther ? custom : provider, model: model || choice?.models[0] || null, api_key: key || null, extra },
                  }),
                )
              }
            >
              Save
            </Button>
            {row.origin === "owner" && (
              <Button variant="secondary" className="!py-2" loading={busy === "reset"} onClick={() => run("reset", () => api(`/settings/providers/${row.kind}`, { method: "DELETE" }))}>
                Use server default
              </Button>
            )}
            <Button variant="ghost" className="!py-2" onClick={() => setOpen(false)}>
              Cancel
            </Button>
          </div>
        </div>
      )}

      {row.kind === "llm" && !open && (
        <div className="mt-3">
          <button
            className="text-sm font-semibold text-brand-dark underline"
            disabled={busy === "test"}
            data-testid="llm-test"
            onClick={async () => {
              setBusy("test");
              setTest(null);
              try {
                const r = await api<{ ok: boolean; error?: string; model?: string; sample?: string }>("/settings/providers/llm/test", { method: "POST" });
                setTest(r.ok ? `✓ Works (${r.model}): “${r.sample}”` : `✕ ${r.error}`);
              } catch (e) {
                setTest(`✕ ${(e as Error).message}`);
              } finally {
                setBusy(null);
              }
            }}
          >
            {busy === "test" ? "Testing…" : "Test the connection"}
          </button>
          {test && <p className="mt-1 break-words text-sm" data-testid="llm-test-result">{test}</p>}
        </div>
      )}
    </Card>
  );
}
