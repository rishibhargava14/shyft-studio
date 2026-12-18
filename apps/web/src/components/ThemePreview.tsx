"use client";
/** Mini hero preview for the "which look" this-or-that. Uses the same palette tokens site-kit uses. */
export type PreviewData = {
  family: string;
  label: string;
  palette: Record<string, string>;
  radius: string;
  fonts: { heading: string; body: string; google?: string };
  headline: string;
  sub: string;
  photo: string | null;
  variant: string;
};

export function ThemePreview({ p }: { p: PreviewData }) {
  const pal = p.palette;
  return (
    <div className="overflow-hidden text-left" style={{ background: pal.bg, color: pal.text, fontFamily: p.fonts.body, borderRadius: p.radius }}>
      {p.fonts.google && <link rel="stylesheet" href={`https://fonts.googleapis.com/css2?${p.fonts.google}&display=swap`} />}
      <div className={`flex ${p.variant === "full-bleed" ? "flex-col" : "flex-row"} gap-2 p-3`}>
        {p.photo && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={p.photo} alt="" className={`${p.variant === "full-bleed" ? "h-20 w-full" : "h-24 w-20"} object-cover`} style={{ borderRadius: p.radius }} />
        )}
        <div className="min-w-0 flex-1">
          <p className="text-lg leading-tight" style={{ fontFamily: p.fonts.heading, color: pal.text, fontWeight: 700 }}>
            {p.headline}
          </p>
          <p className="mt-1 line-clamp-2 text-xs" style={{ color: pal.muted }}>
            {p.sub}
          </p>
          <span className="mt-2 inline-block px-3 py-1 text-xs font-semibold" style={{ background: pal.primary, color: pal.on_primary, borderRadius: p.radius }}>
            Call now
          </span>
        </div>
      </div>
      <div className="flex gap-1 px-3 pb-3">
        {["primary", "accent", "surface", "text"].map((k) => (
          <span key={k} className="h-3 flex-1" style={{ background: pal[k], borderRadius: 4 }} />
        ))}
      </div>
    </div>
  );
}
