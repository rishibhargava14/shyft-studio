import "@dukaan/site-kit/site-kit.css";
import { DEMO_THEMES, SiteRenderer, demoSpec, fontsHref } from "@dukaan/site-kit";

export const metadata = { title: "Demo Bakery — site-kit demo" };

export default async function DemoPage({ searchParams }: { searchParams: Promise<{ theme?: string; hero?: string }> }) {
  const sp = await searchParams;
  const family = (sp.theme && sp.theme in DEMO_THEMES ? sp.theme : "warm-artisan") as keyof typeof DEMO_THEMES;
  const spec = demoSpec(family, sp.hero ?? (family === "bold-local" ? "full-bleed" : family === "calm-premium" ? "split-card" : "photo-left"));
  const href = fontsHref(spec.theme, spec.language);
  return (
    <>
      {href && <link rel="stylesheet" href={href} precedence="default" />}
      <SiteRenderer spec={spec} opts={{ mode: "published" }} />
    </>
  );
}
