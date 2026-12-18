import Link from "next/link";
import "@dukaan/site-kit/site-kit.css";
import { DEMO_THEMES, SiteRenderer, demoSpec, fontsHref, galleryVariants, type Spec } from "@dukaan/site-kit";
import { renderStatic } from "@/lib/render-site";

export const metadata = { title: "site-kit gallery" };

type Family = keyof typeof DEMO_THEMES;
const FAMILIES = Object.keys(DEMO_THEMES) as Family[];

function one(family: Family, section: Spec["pages"][number]["sections"][number]): Spec {
  const base = demoSpec(family);
  return { ...base, pages: [{ slug: "/", title: "Gallery", sections: [section] }] };
}

export default async function SiteKitGallery({ searchParams }: { searchParams: Promise<{ theme?: string; mode?: string }> }) {
  const sp = await searchParams;
  const families: Family[] = sp.theme === "all" ? FAMILIES : [FAMILIES.includes(sp.theme as Family) ? (sp.theme as Family) : "warm-artisan"];
  const mode = sp.mode === "editor" ? "editor" : "published";
  const variants = galleryVariants();
  // Each demo block is server-rendered to static HTML, exactly like a published site (no hydration). Hydrating
  // ~120 site trees inside this page failed intermittently in dev, and the sites never hydrate in production anyway.
  const html = (spec: Spec) => renderStatic(<SiteRenderer spec={spec} opts={{ mode }} />);
  const blocks = await Promise.all(variants.map((g) => Promise.all(families.map((f) => html(one(f, g.section))))));
  const floats = demoSpec(families[0]).pages[0].sections.filter((s) => s.type === "whatsapp_float_button" || s.type === "sticky_call_bar");
  const tab = (label: string, q: Record<string, string>, on: boolean) => (
    <Link
      key={label}
      href={{ query: { theme: sp.theme ?? "warm-artisan", mode, ...q } }}
      className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${on ? "border-stone-900 bg-stone-900 text-white" : "border-stone-300 bg-white"}`}
    >
      {label}
    </Link>
  );

  return (
    <div className="min-h-dvh bg-stone-100">
      {/* one stylesheet for every family shown: several hoisted <link>s here trip a hydration mismatch */}
      <link rel="stylesheet" href={fontsHref({ ...DEMO_THEMES[families[0]], fonts: { ...DEMO_THEMES[families[0]].fonts, google: families.map((f) => DEMO_THEMES[f].fonts.google).join("&") } }, "en") ?? undefined} precedence="default" />

      <header className="sticky top-0 z-50 border-b border-stone-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-2 px-4 py-3">
          <h1 className="mr-3 text-lg font-bold">site-kit gallery</h1>
          {FAMILIES.map((f) => tab(f, { theme: f }, families.length === 1 && families[0] === f))}
          {tab("all themes", { theme: "all" }, families.length > 1)}
          <span className="mx-2 h-5 w-px bg-stone-300" />
          {tab("published", { mode: "published" }, mode === "published")}
          {tab("editor", { mode: "editor" }, mode === "editor")}
          <Link href={`/dev/site-kit/demo?theme=${families[0]}`} className="ml-auto text-sm font-semibold text-orange-700 underline">
            Full demo page →
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-6xl space-y-10 px-4 py-8">
        <p className="text-sm text-stone-600">
          {variants.length} section variants × {families.length} theme{families.length > 1 ? "s" : ""}. All copy comes from the demo spec; placeholders show
          highlighted in editor mode and as their published fallback otherwise.
        </p>
        {variants.map((g, gi) => (
          <section key={g.section.id} id={g.section.id} className="space-y-3" data-testid="gallery-item">
            <h2 className="font-mono text-sm font-semibold text-stone-700">
              {g.type} <span className="text-stone-400">/</span> {g.variant}
            </h2>
            {families.map((f, fi) => (
              <div key={f} className="overflow-hidden rounded-xl border border-stone-300 bg-white shadow-sm">
                {families.length > 1 && <div className="border-b border-stone-200 bg-stone-50 px-3 py-1 font-mono text-xs text-stone-500">{f}</div>}
                <div dangerouslySetInnerHTML={{ __html: blocks[gi][fi] }} />
              </div>
            ))}
          </section>
        ))}
        <section className="space-y-3" data-testid="gallery-item">
          <h2 className="font-mono text-sm font-semibold text-stone-700">whatsapp_float_button + sticky_call_bar (mobile only)</h2>
          <div className="relative h-56 overflow-hidden rounded-xl border border-stone-300 bg-white [transform:translateZ(0)]">
            <div dangerouslySetInnerHTML={{ __html: await html({ ...demoSpec(families[0]), pages: [{ slug: "/", title: "x", sections: floats }] }) }} />
          </div>
        </section>
      </main>
    </div>
  );
}
