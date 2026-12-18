/* Generated from Pydantic models by packages/schemas/gen.mjs. Do not edit. */

export type BusinessId = string;
export type BusinessName = string;
export type Category = string;
export type Family = "warm-artisan" | "clean-modern" | "bold-local" | "calm-premium";
export type Heading = string;
export type Body = string;
export type Google = string | null;
export type Radius = string;
export type Density = "cozy" | "comfortable" | "airy";
export type ContrastReport = {
  [k: string]: unknown;
}[];
export type Alternatives = string[];
export type Language = "en" | "hi";
export type Slug = string;
export type Title = string;
export type Id = string;
export type Type =
  | "hero"
  | "about_story"
  | "owner_quote"
  | "offerings_grid"
  | "menu_list"
  | "price_table"
  | "services_with_booking"
  | "gallery"
  | "reviews"
  | "hours_location_map"
  | "service_area"
  | "faq"
  | "contact_cta"
  | "whatsapp_float_button"
  | "sticky_call_bar"
  | "footer";
export type Variant = string;
export type Hidden = boolean;
export type Generated = boolean;
export type Placeholders = string[];
export type CopyBlock = {
  [k: string]: unknown;
} | null;
export type Sections = Section[];
export type Pages = Page[];
export type Title1 = string;
export type Description = string;
export type OgImage = string | null;
export type Canonical = string | null;
export type Type1 = "call" | "whatsapp" | "booking" | "directions" | "form";
export type Label = string;
export type Href = string;
export type SectionId = string;
export type Because = string;
export type ProfileRefs = string[];
export type UsesOwnerWords = boolean;
export type Rationale = RationaleItem[];
export type QuoteReuseRate = number;
export type MustHaveCoverage = number;
export type Fabrications = number;
export type CaughtClaims = number;
export type RewrittenSections = string[];
export type RemovedClaims = string[];
export type ContrastViolations = string[];
export type Placeholders1 = string[];
export type StockImages = number;
export type LatencyMs = number;
export type ProfileVersion = number;
export type ApiUrl = string;

export interface SiteSpec {
  business_id: BusinessId;
  business_name: BusinessName;
  category: Category;
  theme: Theme;
  language?: Language;
  pages: Pages;
  seo: Seo;
  primary_cta: Cta;
  rationale?: Rationale;
  stats?: SiteStats;
  profile_version?: ProfileVersion;
  api_url?: ApiUrl;
}
export interface Theme {
  family: Family;
  palette: Palette;
  fonts: Fonts;
  radius?: Radius;
  density?: Density;
  contrast_report?: ContrastReport;
  alternatives?: Alternatives;
}
export interface Palette {
  [k: string]: string;
}
export interface Fonts {
  heading: Heading;
  body: Body;
  google?: Google;
}
export interface Page {
  slug: Slug;
  title: Title;
  sections: Sections;
}
export interface Section {
  id: Id;
  type: Type;
  variant: Variant;
  props?: Props;
  provenance?: Provenance;
  hidden?: Hidden;
  generated?: Generated;
  placeholders?: Placeholders;
  copy_block?: CopyBlock;
  overrides?: Overrides;
}
export interface Props {
  [k: string]: unknown;
}
export interface Provenance {
  [k: string]: string[];
}
export interface Overrides {
  [k: string]: unknown;
}
export interface Seo {
  title: Title1;
  description: Description;
  jsonld: Jsonld;
  og_image?: OgImage;
  canonical?: Canonical;
}
export interface Jsonld {
  [k: string]: unknown;
}
export interface Cta {
  type: Type1;
  label: Label;
  href: Href;
}
export interface RationaleItem {
  section_id: SectionId;
  because: Because;
  profile_refs?: ProfileRefs;
  uses_owner_words?: UsesOwnerWords;
}
export interface SiteStats {
  quote_reuse_rate?: QuoteReuseRate;
  must_have_coverage?: MustHaveCoverage;
  fabrications?: Fabrications;
  caught_claims?: CaughtClaims;
  rewritten_sections?: RewrittenSections;
  removed_claims?: RemovedClaims;
  contrast_violations?: ContrastViolations;
  placeholders?: Placeholders1;
  stock_images?: StockImages;
  latency_ms?: LatencyMs;
}
