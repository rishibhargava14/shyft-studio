import type { Lang } from "./i18n";

export const SECTION_NAMES: Record<string, { en: string; hi: string }> = {
  hero: { en: "Top of the page", hi: "पेज का ऊपरी हिस्सा" },
  about_story: { en: "Your story", hi: "आपकी कहानी" },
  owner_quote: { en: "In your words", hi: "आपके शब्दों में" },
  offerings_grid: { en: "What you offer", hi: "आप क्या देते हैं" },
  menu_list: { en: "Menu", hi: "मेन्यू" },
  price_table: { en: "Prices", hi: "दाम" },
  services_with_booking: { en: "Services & booking", hi: "सेवाएँ और बुकिंग" },
  gallery: { en: "Photos", hi: "फ़ोटो" },
  reviews: { en: "Reviews", hi: "रिव्यू" },
  hours_location_map: { en: "Address & hours", hi: "पता और समय" },
  service_area: { en: "Areas you cover", hi: "इलाक़े" },
  faq: { en: "Questions", hi: "सवाल" },
  contact_cta: { en: "Contact", hi: "संपर्क" },
  whatsapp_float_button: { en: "WhatsApp button", hi: "WhatsApp बटन" },
  sticky_call_bar: { en: "Call bar", hi: "कॉल बार" },
  footer: { en: "Bottom of the page", hi: "पेज का निचला हिस्सा" },
};

export const sectionName = (type: string, lang: Lang) => SECTION_NAMES[type]?.[lang] ?? type;

/** Sections the tour skips: always-there chrome, not decisions worth explaining. */
export const TOUR_SKIP = new Set(["whatsapp_float_button", "sticky_call_bar", "footer"]);

export type Rationale = { section_id: string; because: string; profile_refs: string[]; uses_owner_words?: boolean };
export type SpecSection = { id: string; type: string; variant: string; hidden?: boolean };

/** 5–7 tour steps: the explained, visible sections in page order. */
export function tourSteps(sections: SpecSection[], rationale: Rationale[]): Rationale[] {
  const why = new Map(rationale.map((r) => [r.section_id, r]));
  const steps = sections
    .filter((s) => !s.hidden && !TOUR_SKIP.has(s.type) && why.has(s.id))
    .map((s) => why.get(s.id)!);
  if (steps.length <= 7) return steps;
  // keep the top, anything in the owner's words, then fill in page order
  const keep = new Set<string>([steps[0].section_id]);
  steps.filter((r) => r.uses_owner_words).forEach((r) => keep.size < 7 && keep.add(r.section_id));
  steps.forEach((r) => keep.size < 7 && keep.add(r.section_id));
  return steps.filter((r) => keep.has(r.section_id));
}
