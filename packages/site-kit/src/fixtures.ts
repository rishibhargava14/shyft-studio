/** Demo data for the /dev/site-kit gallery, the Lighthouse demo page and tests. Fictional business. */
import type { SectionSpec, Spec, ThemeSpec } from "./types";

const IMG = (file: string, alt: string) => {
  const name = file.replace(/\.jpg$/, "");
  return {
    src: `/demo/${name}-960.webp`,
    srcset: [480, 960, 1600].map((w) => `/demo/${name}-${w}.webp ${w}w`).join(", "),
    alt,
    width: 1600,
    height: 1067,
  };
};

export const DEMO_THEMES: Record<ThemeSpec["family"], ThemeSpec> = {
  "warm-artisan": {
    family: "warm-artisan",
    palette: { bg: "#fbf6ef", surface: "#ffffff", text: "#2b1d14", muted: "#6b5a4e", primary: "#9b4320", on_primary: "#ffffff", primary_text: "#9b4320", accent: "#e7b75f", on_accent: "#111111", border: "#eadfd3", primary_soft: "#f3e3d6", text_on_soft: "#2b1d14", dark: "#22170f", on_dark: "#ffffff" },
    fonts: { heading: "'Fraunces', Georgia, serif", body: "'Nunito Sans', system-ui, sans-serif", google: "family=Fraunces:wght@600;700&family=Nunito+Sans:wght@400;600" },
    radius: "18px",
    density: "comfortable",
  },
  "clean-modern": {
    family: "clean-modern",
    palette: { bg: "#ffffff", surface: "#f5f7fa", text: "#0f172a", muted: "#475569", primary: "#1d4ed8", on_primary: "#ffffff", primary_text: "#1d4ed8", accent: "#14b8a6", on_accent: "#111111", border: "#e2e8f0", primary_soft: "#e3ebfb", text_on_soft: "#0f172a", dark: "#0c1222", on_dark: "#ffffff" },
    fonts: { heading: "'Inter Tight', system-ui, sans-serif", body: "'Inter', system-ui, sans-serif", google: "family=Inter+Tight:wght@600;700&family=Inter:wght@400;600" },
    radius: "10px",
    density: "airy",
  },
  "bold-local": {
    family: "bold-local",
    palette: { bg: "#fffdf5", surface: "#ffffff", text: "#1a1a1a", muted: "#4d4d4b", primary: "#c3221c", on_primary: "#ffffff", primary_text: "#b51f1a", accent: "#ffc800", on_accent: "#111111", border: "#e7e5dc", primary_soft: "#f9e2dc", text_on_soft: "#1a1a1a", dark: "#151515", on_dark: "#ffffff" },
    fonts: { heading: "'Poppins', system-ui, sans-serif", body: "'Hind', system-ui, sans-serif", google: "family=Poppins:wght@600;700&family=Hind:wght@400;600" },
    radius: "14px",
    density: "cozy",
  },
  "calm-premium": {
    family: "calm-premium",
    palette: { bg: "#f7f5f2", surface: "#ffffff", text: "#1f2421", muted: "#555c57", primary: "#355e4c", on_primary: "#ffffff", primary_text: "#355e4c", accent: "#c8a96a", on_accent: "#111111", border: "#e3e0da", primary_soft: "#e3e9e5", text_on_soft: "#1f2421", dark: "#191d1a", on_dark: "#ffffff" },
    fonts: { heading: "'Playfair Display', Georgia, serif", body: "'Source Sans 3', system-ui, sans-serif", google: "family=Playfair+Display:wght@600;700&family=Source+Sans+3:wght@400;600" },
    radius: "4px",
    density: "airy",
  },
};

const call = { type: "call" as const, label: "Call 90000 00999", href: "tel:+919000000999" };
const wa = { type: "whatsapp" as const, label: "Order on WhatsApp", href: "https://wa.me/919000000999" };
const dirs = { type: "directions" as const, label: "Get directions", href: "https://maps.google.com/?q=22.72,75.88" };

export function demoSections(heroVariant = "photo-left"): SectionSpec[] {
  return [
    {
      id: "hero",
      type: "hero",
      variant: heroVariant,
      props: {
        eyebrow: "Bakery · Palasia, Indore",
        headline: "We still bake everything fresh every morning",
        quote_credit: "— in the owner's own words",
        subheadline: "Cakes, biscuits and rusk from a family recipe book. Order on WhatsApp and pick up on your way home.",
        image: IMG("storefront.jpg", "Demo Bakery shop front"),
        cta: wa,
        secondary_cta: call,
        status_line: "Open today · 8am–10pm",
        rating: { value: 4.6, count: 418, label: "4.6 on Google · 418 reviews" },
      },
    },
    {
      id: "owner_quote",
      type: "owner_quote",
      variant: "large",
      props: { quote: "Our customers don't come for fancy cakes, they come because it tastes like home.", attribution: "Ramesh, owner", credit_label: "In their own words" },
    },
    {
      id: "menu",
      type: "menu_list",
      variant: "columns",
      props: {
        title: "Menu",
        intro: "Prices as on our counter today.",
        groups: [
          { name: "Cakes", items: [{ name: "Pineapple Cake (1 kg)", price_text: "₹650", badge: "Bestseller" }, { name: "Black Forest (1 kg)", price_text: "₹700" }, { name: "Custom Photo Cake", price_text: "₹1,100–₹1,600" }] },
          { name: "Biscuits & snacks", items: [{ name: "Jeera Biscuits (500 g)", price_text: "₹160", badge: "Bestseller" }, { name: "Milk Rusk (400 g)", price_text: "₹90" }, { name: "Veg Puff", price_text: { $placeholder: { editor: "Add a price", published: "Ask at the counter", field: "offerings" } } }] },
        ],
        note: "Eggless options available on request.",
      },
    },
    {
      id: "offerings",
      type: "offerings_grid",
      variant: "cards",
      props: {
        title: "Most loved",
        items: [
          { name: "Pineapple Cake", price_text: "₹650", description: "Soft, light, not too sweet.", image: IMG("cake.jpg", "Pineapple cake") },
          { name: "Jeera Biscuits", price_text: "₹160", description: "The recipe from 1987." },
          { name: "Milk Rusk", price_text: "₹90" },
        ],
      },
    },
    {
      id: "prices",
      type: "price_table",
      variant: "table",
      props: {
        title: "Rates",
        headers: { item: "Service", price: "Price" },
        rows: [{ name: "Visit & inspection", price_text: "₹199" }, { name: "Tap repair", price_text: "₹249" }, { name: "Blockage removal", price_text: "₹499–₹1,200", description: "Depends on the pipe" }],
        note: "We tell you the price before we start.",
      },
    },
    {
      id: "services",
      type: "services_with_booking",
      variant: "list",
      props: {
        title: "Services",
        items: [{ name: "Haircut (women)", price_text: "₹450", duration: "45 min" }, { name: "Hair spa", price_text: "₹1,200" }, { name: "Bridal makeup", price_text: "Call for price" }],
        booking: {
          enabled: true,
          cta: { type: "booking", label: "Book a time", href: "#book" },
          labels: { pick_slot: "Pick a time", name: "Your name", phone: "Phone number", submit: "Request booking", none: "No open times right now — please call us.", sent: "Thanks! We'll confirm on WhatsApp.", error: "Couldn't send. Please call us." },
        },
      },
    },
    {
      id: "about",
      type: "about_story",
      variant: "side-photo",
      props: {
        title: "Our story",
        body: "My father started this bakery in 1987 with one oven and a bicycle for deliveries. Our jeera biscuits are still his recipe.",
        image: IMG("cake.jpg", "Fresh cakes on the counter"),
        facts: [{ label: "Baking since", value: "1987" }, { label: "Google rating", value: "4.6★" }],
      },
    },
    {
      id: "gallery",
      type: "gallery",
      variant: "grid",
      props: { title: "Inside the shop", images: [IMG("storefront.jpg", "Shop front"), IMG("cake.jpg", "Cake"), { ...IMG("texture.jpg", "Abstract texture"), is_stock: true, attribution: "Stock texture" }] },
    },
    {
      id: "reviews",
      type: "reviews",
      variant: "cards",
      props: {
        title: "What customers say",
        rating: { value: 4.6, count: 418, label: "4.6 average from 418 Google reviews" },
        items: [
          { id: "r1", author: "Ritika J.", rating: 5, text: "Ordered a pineapple cake on WhatsApp and it was ready in two hours.", date: "Oct 2026", source_label: "Google review" },
          { id: "r2", author: "Aman Verma", rating: 5, text: "The jeera biscuits taste exactly like the ones my nani used to buy.", date: "Sep 2026", source_label: "Google review" },
        ],
      },
    },
    {
      id: "visit",
      type: "hours_location_map",
      variant: "split",
      props: {
        title: "Visit us",
        today_status: "Open today · 8am–10pm",
        address: "14, Chhappan Dukan Road, New Palasia, Indore",
        landmark: "Next to the Chhappan Dukan arch",
        hours_title: "Opening hours",
        hours: [
          { day: "Mon–Fri", text: "8am–10pm", is_today: true },
          { day: "Sat", text: "8am–10:30pm" },
          { day: "Sun", text: "9am–10:30pm" },
        ],
        map: { lat: 22.7244, lng: 75.8839, label: "Map", show_label: "Show map" },
        directions: dirs,
      },
    },
    {
      id: "area",
      type: "service_area",
      variant: "chips",
      props: { title: "Areas we cover", intro: "We reach within an hour in these areas.", areas: ["HSR Layout", "Koramangala", "BTM Layout", "Bellandur"] },
    },
    {
      id: "faq",
      type: "faq",
      variant: "accordion",
      props: { title: "Questions", items: [{ q: "Do you deliver?", a: "Yes, we deliver." }, { q: "Do you have eggless cakes?", a: "Yes — ask for eggless when you order." }] },
    },
    {
      id: "contact",
      type: "contact_cta",
      variant: "band",
      props: {
        title: "Order your cake today",
        body: "Message us on WhatsApp or call — we usually reply within minutes.",
        actions: [wa, call],
        form: { enabled: true, kind: "callback", labels: { name: "Your name", phone: "Phone number", message: "Message", submit: "Request a call back", sent: "Thanks! We'll call you soon.", error: "Couldn't send. Please call us." } },
      },
    },
    { id: "wa", type: "whatsapp_float_button", variant: "default", props: { href: wa.href, label: "Chat on WhatsApp" } },
    { id: "sticky", type: "sticky_call_bar", variant: "default", props: { actions: [{ ...call, label: "Call" }, { ...wa, label: "WhatsApp" }] } },
    {
      id: "footer",
      type: "footer",
      variant: "simple",
      props: {
        name: "Demo Bakery",
        tagline: "Your neighbourhood bakery in Palasia",
        address: "14, Chhappan Dukan Road, Indore",
        phone: "+91 90000 00999",
        links: [{ label: "Instagram", href: "https://instagram.com/demo" }, { label: "Google Maps", href: dirs.href }],
        credits: ["Shop photo from Google Maps"],
        made_with: "Made with Dukaan Sites",
      },
    },
  ];
}

export function demoSpec(family: ThemeSpec["family"] = "warm-artisan", heroVariant = "photo-left"): Spec {
  return {
    business_id: "demo",
    business_name: "Demo Bakery",
    category: "bakery_cafe",
    theme: DEMO_THEMES[family],
    language: "en",
    pages: [{ slug: "/", title: "Home", sections: demoSections(heroVariant) }],
    seo: {
      title: "Demo Bakery — fresh cakes & biscuits in Palasia, Indore",
      description: "Family bakery since 1987. Cakes, jeera biscuits and rusk baked fresh every morning. Order on WhatsApp.",
      jsonld: { "@context": "https://schema.org", "@type": "Bakery", name: "Demo Bakery" },
    },
    primary_cta: wa,
  };
}

/** Every section type with each of its variants, for the gallery. */
export function galleryVariants(): { type: string; variant: string; section: SectionSpec }[] {
  const variants: Record<string, string[]> = {
    hero: ["photo-left", "full-bleed", "split-card"],
    about_story: ["side-photo", "centered"],
    owner_quote: ["large", "card"],
    offerings_grid: ["cards", "compact"],
    menu_list: ["columns", "single"],
    price_table: ["table", "cards"],
    services_with_booking: ["list", "cards"],
    gallery: ["grid", "strip"],
    reviews: ["cards", "carousel"],
    hours_location_map: ["split", "stacked"],
    service_area: ["chips", "list"],
    faq: ["accordion", "list"],
    contact_cta: ["band", "card"],
    footer: ["simple"],
  };
  const byType = Object.fromEntries(demoSections().map((s) => [s.type, s]));
  return Object.entries(variants).flatMap(([type, vs]) =>
    vs.map((variant) => ({ type, variant, section: { ...byType[type], id: `${type}-${variant}`, variant } })),
  );
}
