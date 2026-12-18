/** Prop shapes for every section. The API's props builder (apps/api/app/sitegen) produces exactly these. */

export type Placeholder = { $placeholder: { editor: string; published: string; field: string } };
export type T = string | Placeholder | null | undefined;
export type Mode = "editor" | "published";

export type Img = {
  src: string;
  srcset?: string;
  alt: string;
  width?: number | null;
  height?: number | null;
  is_stock?: boolean;
  attribution?: string | null;
  asset_id?: string;
  /** Crop focus chosen by the owner. */
  position?: "top" | "center" | "bottom" | null;
};

export type Action = { type: "call" | "whatsapp" | "directions" | "booking" | "form" | "link"; label: string; href: string };

export type HeroProps = {
  eyebrow?: T;
  headline: T;
  subheadline?: T;
  quote_credit?: T;
  image?: Img | null;
  cta: Action;
  secondary_cta?: Action | null;
  status_line?: T;
  rating?: { value: number; count?: number | null; label: string } | null;
};
export type AboutProps = { title: T; body: T; image?: Img | null; facts?: { label: string; value: string }[] };
export type QuoteProps = { quote: string; attribution: T; credit_label?: T };
export type PricedItem = { name: string; price_text: T; description?: T; badge?: T; image?: Img | null; duration?: T };
export type OfferingsProps = { title: T; intro?: T; items: PricedItem[]; note?: T };
export type MenuProps = { title: T; intro?: T; groups: { name: string; items: PricedItem[] }[]; note?: T };
export type PriceTableProps = { title: T; intro?: T; rows: PricedItem[]; note?: T; headers?: { item: string; price: string } };
export type ServicesProps = {
  title: T;
  intro?: T;
  items: PricedItem[];
  note?: T;
  booking?: {
    enabled: boolean;
    cta: Action;
    labels: { pick_slot: string; name: string; phone: string; submit: string; none: string; sent: string; error: string };
  } | null;
};
export type GalleryProps = { title: T; images: Img[]; stock_note?: T };
export type ReviewsProps = {
  title: T;
  rating?: { value: number; count?: number | null; label: string } | null;
  items: { id: string; author: string; rating?: number | null; text: string; date?: string | null; source_label: string }[];
  source_note?: T;
};
export type HoursMapProps = {
  title: T;
  address: T;
  landmark?: T;
  parking?: T;
  hours: { day: string; text: string; is_today?: boolean }[];
  hours_title: T;
  hours_note?: T;
  today_status?: T;
  map?: { lat: number; lng: number; label: string; show_label: string } | null;
  directions?: Action | null;
};
export type ServiceAreaProps = { title: T; intro?: T; areas: string[]; note?: T };
export type FaqProps = { title: T; items: { q: string; a: string }[] };
export type ContactProps = {
  title: T;
  body?: T;
  actions: Action[];
  form?: {
    enabled: boolean;
    kind: "contact" | "callback";
    labels: { name: string; phone: string; message: string; submit: string; sent: string; error: string };
  } | null;
};
export type FloatProps = { href: string; label: string };
export type StickyProps = { actions: Action[] };
export type FooterProps = {
  name: string;
  tagline?: T;
  address?: T;
  phone?: T;
  links: { label: string; href: string }[];
  credits: string[];
  made_with?: string;
};

export type SectionSpec = {
  id: string;
  type: string;
  variant: string;
  props: Record<string, unknown>;
  provenance?: Record<string, string[]>;
  hidden?: boolean;
  placeholders?: string[];
  generated?: boolean;
};

export type ThemeSpec = {
  family: "warm-artisan" | "clean-modern" | "bold-local" | "calm-premium";
  palette: Record<string, string>;
  fonts: { heading: string; body: string; google?: string | null };
  radius: string;
  density: "cozy" | "comfortable" | "airy";
};

export type Spec = {
  business_id: string;
  business_name: string;
  category: string;
  theme: ThemeSpec;
  language: "en" | "hi";
  pages: { slug: string; title: string; sections: SectionSpec[] }[];
  seo: { title: string; description: string; jsonld: Record<string, unknown>; og_image?: string | null; canonical?: string | null };
  primary_cta: Action;
  rationale?: { section_id: string; because: string; profile_refs: string[]; uses_owner_words?: boolean }[];
  api_url?: string;
  /** Live notice (holiday closure, special hours), resolved when the page is served. */
  banner?: Banner;
};

export type Banner = { text: string; tone?: "info" | "closed" } | null;

export type RenderOptions = {
  mode: Mode;
  /** Published slug: lets the runtime post leads / beacons for this site. */
  slug?: string;
  apiUrl?: string;
  banner?: Banner;
  /** Editor: highlight a section. */
  selectedSection?: string | null;
};
