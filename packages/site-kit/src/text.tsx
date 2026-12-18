import type { Action, Img as ImgT, Mode, T } from "./types";

export function isPlaceholder(v: T): v is { $placeholder: { editor: string; published: string; field: string } } {
  return typeof v === "object" && v !== null && "$placeholder" in v;
}

/** Plain-text value of a prop in the given mode ("" when a published placeholder has no fallback). */
export function textOf(v: T, mode: Mode): string {
  if (v == null) return "";
  if (isPlaceholder(v)) return mode === "editor" ? v.$placeholder.editor : v.$placeholder.published;
  return v;
}

/** Renders a text prop. React escapes text, so no HTML from any model can reach the DOM. */
export function Txt({ v, mode, as: Tag = "span", className }: { v: T; mode: Mode; as?: any; className?: string }) {
  if (v == null || v === "") return null;
  if (isPlaceholder(v)) {
    const text = mode === "editor" ? v.$placeholder.editor : v.$placeholder.published;
    if (!text) return null;
    return (
      <Tag className={`${className ?? ""} ${mode === "editor" ? "dk-ph" : ""}`.trim()} data-field={mode === "editor" ? v.$placeholder.field : undefined}>
        {text}
      </Tag>
    );
  }
  return <Tag className={className}>{v}</Tag>;
}

export function Img({ img, sizes = "100vw", eager, className }: { img: ImgT | null | undefined; sizes?: string; eager?: boolean; className?: string }) {
  if (!img) return null;
  return (
    <img
      src={img.src}
      srcSet={img.srcset || undefined}
      sizes={img.srcset ? sizes : undefined}
      alt={img.alt}
      width={img.width ?? undefined}
      height={img.height ?? undefined}
      loading={eager ? "eager" : "lazy"}
      decoding={eager ? "sync" : "async"}
      {...(eager ? { fetchPriority: "high" as const } : {})}
      className={className}
      style={img.position && img.position !== "center" ? { objectPosition: `center ${img.position}` } : undefined}
      data-asset={img.asset_id}
    />
  );
}

const ICONS: Record<string, string> = {
  call: "M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z",
  whatsapp: "M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm5.3 14.1c-.2.6-1.3 1.2-1.8 1.2-.5.1-1 .2-3.3-.7a11.4 11.4 0 0 1-4.5-4c-.4-.5-1-1.6-1-2.9s.7-2 1-2.3c.2-.3.5-.3.7-.3h.5c.2 0 .4 0 .6.5l.9 2.1c.1.2.1.4 0 .5l-.3.5-.5.5c-.1.2-.3.3-.1.6.2.3.8 1.4 1.8 2.2 1.2 1 2.2 1.4 2.5 1.5.3.1.5.1.7-.1l.9-1.1c.2-.3.4-.2.7-.1l2 1c.3.1.5.2.6.3 0 .2 0 .7-.2 1.3z",
  directions: "M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z",
  booking: "M7 2v2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-2V2h-2v2H9V2zm-2 8h14v10H5z",
  form: "M20 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zm0 4-8 5-8-5V6l8 5 8-5z",
  link: "M10.6 13.4a1 1 0 0 0 1.4 1.4l4.6-4.6V13a1 1 0 1 0 2 0V7a1 1 0 0 0-1-1h-6a1 1 0 1 0 0 2h2.6z",
  star: "M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z",
};

export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const d = ICONS[name];
  if (!d) return null;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" focusable="false" className="dk-icon">
      <path d={d} fill="currentColor" />
    </svg>
  );
}

export function ActionLink({ a, variant = "primary", className = "" }: { a: Action; variant?: "primary" | "secondary" | "ghost"; className?: string }) {
  const external = a.type === "whatsapp" || a.type === "directions" || a.type === "link";
  return (
    <a
      href={a.href}
      className={`dk-btn dk-btn-${variant} ${className}`.trim()}
      data-dk-cta={a.type}
      {...(external ? { target: "_blank", rel: "noopener" } : {})}
    >
      <Icon name={a.type} />
      <span>{a.label}</span>
    </a>
  );
}

export function Stars({ value }: { value: number }) {
  const full = Math.round(value);
  return (
    <span className="dk-stars" role="img" aria-label={`${value} out of 5`}>
      {[0, 1, 2, 3, 4].map((i) => (
        <span key={i} className={i < full ? "on" : ""}>
          <Icon name="star" size={16} />
        </span>
      ))}
    </span>
  );
}
