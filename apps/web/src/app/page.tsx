"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Reveal } from "@/components/Reveal";
import { getToken } from "@/lib/api";
import { useI18n, LangToggle } from "@/lib/i18n";

// [slug, name, kind, hindi kind, image]
const TEMPLATES = [
  ["sharmas-bakery", "Sharma's Bakery", "Bakery", "बेकरी", "/landing/bakery.webp"],
  ["glow-salon", "Glow Salon", "Salon and bookings", "सैलून और बुकिंग", "/landing/salon.webp"],
  ["quickfix-plumbing", "QuickFix Plumbing", "Home services", "घरेलू सेवाएँ", "/landing/plumbing.webp"],
  ["dr-mehta-dental-clinic", "Dr. Mehta Dental", "Clinic", "क्लिनिक", "/landing/clinic.webp"],
  ["bright-minds-tutorials", "Bright Minds", "Tuition and coaching", "ट्यूशन और कोचिंग", "/landing/tuition.webp"],
  ["chai-adda-cafe", "Chai Adda", "Café", "कैफ़े", "/landing/cafe.webp"],
];

const ICONS: Record<string, string> = {
  chat: "M21 11.5a8.4 8.4 0 0 1-8.5 8.4 8.6 8.6 0 0 1-3.9-.9L3 21l1.9-5.1a8.4 8.4 0 1 1 16.1-4.4Z",
  calendar: "M7 3v4M17 3v4M4 8h16M5 5h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Zm3 9h2m4 0h2m-8 4h2m4 0h2",
  inbox: "M3 13h5l1.5 3h5L16 13h5M4 5h16l1 8v6H3v-6l1-8Z",
  pin: "M12 21s7-5.6 7-11a7 7 0 1 0-14 0c0 5.4 7 11 7 11Zm0-8.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  message: "M4 5h16v11H9l-5 4V5Z",
  globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm-9-9h18M12 3c2.5 2.4 3.8 5.4 3.8 9S14.5 18.6 12 21c-2.5-2.4-3.8-5.4-3.8-9S9.5 5.4 12 3Z",
  qr: "M4 4h6v6H4V4Zm10 0h6v6h-6V4ZM4 14h6v6H4v-6Zm10 3h3v3h-3v-3Zm3-3h3v3h-3v-3Z",
  bolt: "M13 2 4 14h6l-1 8 9-12h-6l1-8Z",
  spark: "M12 3v4m0 10v4M3 12h4m10 0h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18",
  check: "m4 12 5 5 11-11",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  star: "m12 3 2.6 5.6 6.1.7-4.5 4.2 1.2 6-5.4-3-5.4 3 1.2-6L3.3 9.3l6.1-.7L12 3Z",
  phone: "M6 3h4l2 5-2.5 1.5a12 12 0 0 0 5 5L16 12l5 2v4a2 2 0 0 1-2.2 2A16 16 0 0 1 4 5.2 2 2 0 0 1 6 3Z",
  sparkles: "M12 4l1.8 4.2L18 10l-4.2 1.8L12 16l-1.8-4.2L6 10l4.2-1.8L12 4Zm7 10 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z",
};

function Svg({ d, className = "h-5 w-5", strokeWidth = 1.8 }: { d: string; className?: string; strokeWidth?: number }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden>
      <path d={d} />
    </svg>
  );
}

const COPY = {
  en: {
    steps: [
      ["Tap or speak", "Answer a few questions in Hindi, English or Hinglish."],
      ["Show your menu", "We read photos of your menu board and visiting card."],
      ["Send a message", "Change your site the way you chat on WhatsApp."],
    ],
    how: "How it works",
    looks: "See real sample sites",
    looksSub: "Six live sample websites. Open one on your phone and tap around.",
    open: "Open sample",
    start: "Get started, it’s free",
    mine: "Go to my site",
    login: "Log in",
    msg: "New item: mango cheesecake ₹250",
    ask: "Add it to your menu? Reply YES",
    yes: "YES",
    item: "Mango cheesecake",
    nav: ["How it works", "Templates", "Included"],
    badge: "Made for Indian small businesses",
    heroLead: "Answer a few taps or send a voice note. Get a website that sounds like you — with your photos, menu, WhatsApp orders, maps and bookings.",
    heroSecondary: "See sample websites",
    trust: ["Live in about 2 minutes", "Hindi · English · Hinglish", "Free to start"],
    mockEyebrow: "Fresh every morning",
    mockTitle: "Sharma's Bakery",
    mockSub: "Cakes, cookies and rusk from our family recipe book.",
    mockCta: "Order on WhatsApp",
    mockTag: "Open now · Palasia, Indore",
    floatA: "New enquiry",
    floatB: "Table for 4, today 7 pm",
    floatC: "Google rating",
    floatD: "4.8 · 212 reviews",
    stripTitle: "Built for every kind of shop",
    strip: ["Bakeries", "Salons", "Clinics", "Cafés", "Tutors", "Plumbers", "Boutiques", "Electricians", "Gyms", "Kirana stores", "Photographers", "Tailors"],
    stats: [["2 min", "to a live website"], ["6", "ready-made templates"], ["₹0", "to start"], ["4", "design looks"]],
    featTitle: "Everything included. Nothing to install.",
    featSub: "These add-ons are already inside every website we build for you.",
    features: [
      ["WhatsApp orders", "One tap opens WhatsApp or starts a call, with the customer’s message ready to send."],
      ["Online bookings", "Customers pick a time slot you set. Every booking lands in your inbox."],
      ["Enquiries inbox", "Form messages arrive in your dashboard and on WhatsApp, so nothing is missed."],
      ["Google Maps", "One tap gives directions to your shop. The map loads only when a customer asks for it."],
      ["Change by message", "Send “New item: mango cheesecake ₹250”. You see the change before it goes live."],
      ["Your own domain", "Connect a domain you already own, or use the free address we give you."],
      ["QR poster & share card", "A ready A5 counter poster and a preview picture for WhatsApp and Instagram."],
      ["Fast & easy to find", "Light pages that load on 4G and are easy for Google to read. Download your site any time."],
    ],
    quoteTitle: "What you can do from day one",
    quotes: [
      ["Add a new cake from your phone. Send “New item: mango cheesecake ₹250”, check the preview, reply YES.", "Update your menu", "Try it on the Sharma's Bakery sample"],
      ["Customers pick a service and a time from your link. Each booking lands in your inbox and on WhatsApp.", "Take bookings", "Try it on the Glow Salon sample"],
      ["Send one voice note in Hindi. The site is built from what you say, and nothing is made up.", "Speak, don't type", "Try it on the QuickFix Plumbing sample"],
    ],
    ctaTitle: "Your shop deserves a website that looks the part.",
    ctaBody: "Answer a few taps. Share your link today.",
    ctaNote: "No credit card. No coding. Your website is yours to download.",
    footerLine: "Websites for Indian small businesses.",
    footerRight: "Made with care for shop owners.",
  },
  hi: {
    steps: [
      ["टैप करें या बोलें", "हिंदी, अंग्रेज़ी या हिंग्लिश में कुछ सवालों के जवाब दें।"],
      ["अपना मेन्यू दिखाएँ", "हम मेन्यू और विज़िटिंग कार्ड की फ़ोटो पढ़ते हैं।"],
      ["एक मैसेज भेजें", "WhatsApp की तरह चैट करके साइट बदलें।"],
    ],
    how: "यह कैसे काम करता है",
    looks: "नमूना वेबसाइट देखें",
    looksSub: "छह तैयार नमूना वेबसाइटें। फ़ोन पर एक खोलकर देखें।",
    open: "नमूना खोलें",
    start: "मुफ़्त में शुरू करें",
    mine: "मेरी साइट खोलें",
    login: "लॉग इन",
    msg: "नया आइटम: मैंगो चीज़केक ₹250",
    ask: "मेन्यू में जोड़ें? YES लिखें",
    yes: "YES",
    item: "मैंगो चीज़केक",
    nav: ["कैसे काम करता है", "टेम्पलेट", "सब कुछ शामिल"],
    badge: "भारत के छोटे बिज़नेस के लिए",
    heroLead: "कुछ टैप करें या वॉइस नोट भेजें। ऐसी वेबसाइट पाएँ जो आपकी तरह बोलती है — आपकी फ़ोटो, मेन्यू, WhatsApp ऑर्डर, नक्शा और बुकिंग के साथ।",
    heroSecondary: "नमूना वेबसाइट देखें",
    trust: ["लगभग 2 मिनट में लाइव", "हिंदी · अंग्रेज़ी · हिंग्लिश", "शुरू करना मुफ़्त"],
    mockEyebrow: "हर सुबह ताज़ा",
    mockTitle: "Sharma's Bakery",
    mockSub: "हमारी पारिवारिक रेसिपी से केक, कुकीज़ और रस्क।",
    mockCta: "WhatsApp पर ऑर्डर करें",
    mockTag: "अभी खुला है · पलासिया, इंदौर",
    floatA: "नई पूछताछ",
    floatB: "4 लोगों की टेबल, आज 7 बजे",
    floatC: "Google रेटिंग",
    floatD: "4.8 · 212 रिव्यू",
    stripTitle: "हर तरह की दुकान के लिए",
    strip: ["बेकरी", "सैलून", "क्लिनिक", "कैफ़े", "ट्यूशन", "प्लंबर", "बुटीक", "इलेक्ट्रिशियन", "जिम", "किराना", "फोटोग्राफर", "दर्ज़ी"],
    stats: [["2 मिनट", "लाइव वेबसाइट तक"], ["6", "तैयार टेम्पलेट"], ["₹0", "शुरू करने के लिए"], ["4", "डिज़ाइन लुक"]],
    featTitle: "सब कुछ शामिल। कुछ भी अलग से नहीं जोड़ना।",
    featSub: "ये सुविधाएँ हर वेबसाइट में पहले से हैं।",
    features: [
      ["WhatsApp ऑर्डर", "एक टैप में WhatsApp खुले या कॉल शुरू हो, ग्राहक का मैसेज तैयार।"],
      ["ऑनलाइन बुकिंग", "ग्राहक आपके तय समय में से स्लॉट चुनते हैं। हर बुकिंग आपके इनबॉक्स में आती है।"],
      ["पूछताछ इनबॉक्स", "फ़ॉर्म के मैसेज आपके डैशबोर्ड और WhatsApp दोनों पर आते हैं।"],
      ["Google मैप", "एक टैप में दुकान तक रास्ता। नक्शा तभी खुलता है जब ग्राहक माँगे।"],
      ["मैसेज से बदलाव", "“नया आइटम: मैंगो चीज़केक ₹250” भेजें। ऑनलाइन होने से पहले बदलाव दिखेगा।"],
      ["आपका अपना डोमेन", "अपना डोमेन जोड़ें, या हमारा दिया मुफ़्त पता इस्तेमाल करें।"],
      ["QR पोस्टर और शेयर कार्ड", "काउंटर के लिए तैयार A5 पोस्टर और WhatsApp-Instagram के लिए तस्वीर।"],
      ["तेज़ और आसानी से मिलने वाली", "4G पर तेज़ खुलने वाले हल्के पेज, Google के लिए आसान। साइट कभी भी डाउनलोड करें।"],
    ],
    quoteTitle: "पहले दिन से आप क्या कर सकते हैं",
    quotes: [
      ["फ़ोन से नया केक जोड़ें। “नया आइटम: मैंगो चीज़केक ₹250” भेजें, प्रीव्यू देखें, YES लिखें।", "मेन्यू अपडेट करें", "Sharma's Bakery नमूने पर आज़माएँ"],
      ["ग्राहक आपके लिंक से सेवा और समय चुनते हैं। हर बुकिंग इनबॉक्स और WhatsApp पर आती है।", "बुकिंग लें", "Glow Salon नमूने पर आज़माएँ"],
      ["हिंदी में एक वॉइस नोट भेजें। साइट आपकी बातों से बनती है, कुछ भी गढ़ा नहीं जाता।", "बोलें, टाइप न करें", "QuickFix Plumbing नमूने पर आज़माएँ"],
    ],
    ctaTitle: "आपकी दुकान को ऐसी वेबसाइट चाहिए जो प्रोफ़ेशनल दिखे।",
    ctaBody: "कुछ टैप करें। आज ही अपना लिंक शेयर करें।",
    ctaNote: "कोई कार्ड नहीं। कोई कोडिंग नहीं। वेबसाइट आपकी, कभी भी डाउनलोड करें।",
    footerLine: "भारत के छोटे बिज़नेस के लिए वेबसाइटें।",
    footerRight: "दुकानदारों के लिए प्यार से बनाया गया।",
  },
};

export default function Home() {
  const { t, lang } = useI18n();
  const c = COPY[lang];
  const [loggedIn, setLoggedIn] = useState(false);
  useEffect(() => setLoggedIn(!!getToken()), []);

  const cta = (cls = "") => (
    <Link href={loggedIn ? "/dashboard" : "/login"} className={`lp-btn-primary tap inline-flex items-center justify-center gap-2 rounded-full px-7 py-4 text-base font-bold text-white transition ${cls}`}>
      {loggedIn ? c.mine : c.start}
      <Svg d={ICONS.arrow} className="h-5 w-5" />
    </Link>
  );

  return (
    <main className="landing overflow-x-clip">
      {/* ---------- header ---------- */}
      <header className="sticky top-0 z-40 border-b border-[#ece6df]/80 bg-[#fdfaf6]/85 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-[#b4235a] to-[#e07a3a] text-white shadow-lg shadow-[#b4235a]/25">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M4 10 5.5 4h13L20 10M4 10h16v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2Zm2 4v6h12v-6" />
              </svg>
            </span>
            <span className="lp-display text-xl font-semibold tracking-tight">Dukaan Sites</span>
          </Link>
          <nav className="hidden items-center gap-7 text-sm font-medium text-[#5d5a70] md:flex" aria-label="Page sections">
            <a href="#how" className="transition hover:text-[#17142a]">{c.nav[0]}</a>
            <a href="#templates" className="transition hover:text-[#17142a]">{c.nav[1]}</a>
            <a href="#included" className="transition hover:text-[#17142a]">{c.nav[2]}</a>
          </nav>
          <div className="flex items-center gap-2">
            <LangToggle />
            {!loggedIn && (
              <Link href="/login" className="tap hidden items-center rounded-full border border-[#e2dbd2] bg-white px-4 py-2 text-sm font-semibold text-[#17142a] transition hover:border-[#b4235a]/40 sm:inline-flex">
                {c.login}
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* ---------- hero ---------- */}
      <section className="relative isolate overflow-hidden">
        <div className="lp-grid-bg absolute inset-0 -z-10" aria-hidden />
        <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden" aria-hidden>
          <span className="lp-orb lp-orb--rose left-[-10%] top-[-6rem] h-[26rem] w-[26rem]" />
          <span className="lp-orb lp-orb--gold right-[-8%] top-[2rem] h-[22rem] w-[22rem]" />
          <span className="lp-orb lp-orb--violet left-[35%] top-[24rem] h-[20rem] w-[20rem] opacity-40" />
        </div>

        <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pb-16 pt-12 md:grid-cols-[1.05fr_.95fr] md:pb-24 md:pt-20">
          <div>
            <span className="lp-enter inline-flex items-center gap-2 rounded-full border border-[#b4235a]/15 bg-white/80 px-4 py-1.5 text-xs font-semibold tracking-wide text-[#8a1844] shadow-sm backdrop-blur" style={{ animationDelay: ".05s" }}>
              <span className="lp-pulse-dot h-1.5 w-1.5 rounded-full bg-[#b4235a]" />
              {c.badge}
            </span>
            <h1 className="lp-enter lp-display mt-6 text-[2.6rem] leading-[1.04] text-[#17142a] sm:text-6xl lg:text-[4.25rem]" style={{ animationDelay: ".15s" }}>
              {lang === "en" ? (
                <>
                  Your website, <span className="lp-serif-italic lp-gradient-text">without writing a word.</span>
                </>
              ) : (
                <>{t("tagline")}</>
              )}
            </h1>
            <p className="lp-enter mt-6 max-w-xl text-lg leading-relaxed text-[#5d5a70]" style={{ animationDelay: ".25s" }}>
              {c.heroLead}
            </p>
            <div className="lp-enter mt-8 flex flex-wrap items-center gap-4" style={{ animationDelay: ".35s" }}>
              {cta()}
              <a href="#templates" className="tap inline-flex items-center justify-center rounded-full border border-[#ded7cd] bg-white/70 px-6 py-4 text-base font-semibold text-[#17142a] transition hover:border-[#b4235a]/40 hover:bg-white">
                {c.heroSecondary}
              </a>
            </div>
            <ul className="lp-enter mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm font-medium text-[#5d5a70]" style={{ animationDelay: ".45s" }}>
              {c.trust.map((x) => (
                <li key={x} className="flex items-center gap-2">
                  <span className="grid h-5 w-5 place-items-center rounded-full bg-[#e9f6ee] text-[#1f8f4e]"><Svg d={ICONS.check} className="h-3 w-3" strokeWidth={2.6} /></span>
                  {x}
                </li>
              ))}
            </ul>
          </div>

          {/* phone with a live-looking sample site */}
          <div className="relative mx-auto w-full max-w-[380px]">
            <div className="lp-phone relative rounded-[2.6rem] border-[9px] border-[#1a1626] bg-[#1a1626] p-1.5">
              <div className="overflow-hidden rounded-[2rem] bg-[#fdf6ee]">
                <div className="relative">
                  <img src="/landing/bakery.webp" alt="" width={900} height={600} className="h-44 w-full object-cover" />
                  <div className="absolute inset-0 bg-gradient-to-t from-[#1a0e08]/80 via-transparent to-transparent" />
                  <div className="absolute inset-x-3 bottom-3 text-white">
                    <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-white/80">{c.mockEyebrow}</p>
                    <p className="lp-display text-xl font-semibold leading-tight">{c.mockTitle}</p>
                  </div>
                </div>
                <div className="space-y-2.5 p-3.5">
                  <p className="text-[12px] leading-snug text-[#5a463b]">{c.mockSub}</p>
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#9b4320]">
                    <span className="lp-pulse-dot h-1.5 w-1.5 rounded-full bg-[#1f8f4e]" />
                    {c.mockTag}
                  </div>
                  <div className="rounded-xl bg-white p-2.5 shadow-[0_10px_24px_-16px_rgba(0,0,0,.4)]">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-semibold text-[#2b1d14]">Black forest</span>
                      <span className="font-bold text-[#9b4320]">₹450</span>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between text-[11px]">
                      <span className="font-semibold text-[#2b1d14]">Butter cookies</span>
                      <span className="font-bold text-[#9b4320]">₹180</span>
                    </div>
                    <div className="seq mt-1.5 flex items-center justify-between rounded-md bg-[#ffb21c] px-1.5 py-0.5 text-[11px] font-bold text-[#1b1f3b]" style={{ animationDelay: "3.4s" }}>
                      <span>{c.item}</span>
                      <span>₹250</span>
                    </div>
                  </div>
                  <a href="#templates" className="flex items-center justify-center gap-1.5 rounded-xl bg-[#1f8f4e] py-2.5 text-[12px] font-bold text-white">
                    <Svg d={ICONS.chat} className="h-3.5 w-3.5" />
                    {c.mockCta}
                  </a>
                </div>
                <div className="flex min-h-[92px] flex-col gap-1.5 bg-[#e9f7ee] p-3 text-[11px]">
                  <p className="seq max-w-[85%] self-end rounded-xl rounded-br-sm bg-[#c9efd5] px-2.5 py-1.5 text-[#14352a]" style={{ animationDelay: ".6s" }}>{c.msg}</p>
                  <p className="seq max-w-[85%] self-start rounded-xl rounded-bl-sm bg-white px-2.5 py-1.5 text-[#14352a] shadow-sm" style={{ animationDelay: "1.6s" }}>{c.ask}</p>
                  <p className="seq self-end rounded-xl rounded-br-sm bg-[#c9efd5] px-4 py-1.5 font-bold text-[#14352a]" style={{ animationDelay: "2.6s" }}>{c.yes}</p>
                </div>
              </div>
            </div>

            {/* floating glass cards */}
            <div className="lp-float-card absolute -left-6 top-16 hidden rounded-2xl border border-white/70 bg-white/85 p-3 pr-4 backdrop-blur-md sm:flex sm:items-center sm:gap-3">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-[#fbe9ef] text-[#b4235a]"><Svg d={ICONS.inbox} className="h-4 w-4" /></span>
              <span>
                <span className="block text-[11px] font-semibold uppercase tracking-wide text-[#8a1844]">{c.floatA}</span>
                <span className="block text-xs font-semibold text-[#17142a]">{c.floatB}</span>
              </span>
            </div>
            <div className="lp-float-card lp-float-card--late absolute -right-4 bottom-14 hidden rounded-2xl border border-white/70 bg-white/85 p-3 pr-4 backdrop-blur-md sm:flex sm:items-center sm:gap-3">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-[#fff3da] text-[#c47a12]"><Svg d={ICONS.star} className="h-4 w-4" /></span>
              <span>
                <span className="block text-[11px] font-semibold uppercase tracking-wide text-[#9a6a17]">{c.floatC}</span>
                <span className="block text-xs font-semibold text-[#17142a]">{c.floatD}</span>
              </span>
            </div>
          </div>
        </div>

        {/* stats */}
        <div className="mx-auto max-w-6xl px-5 pb-14">
          <Reveal className="grid grid-cols-2 gap-px overflow-hidden rounded-3xl border border-[#ece6df] bg-[#ece6df] shadow-[0_30px_60px_-40px_rgba(23,20,42,.35)] md:grid-cols-4">
            {c.stats.map(([big, small]) => (
              <div key={small} className="bg-white/90 px-6 py-6 text-center">
                <p className="lp-display text-3xl font-semibold text-[#17142a] md:text-4xl">{big}</p>
                <p className="mt-1 text-sm text-[#5d5a70]">{small}</p>
              </div>
            ))}
          </Reveal>
        </div>
      </section>

      {/* ---------- marquee strip ---------- */}
      <section className="border-y border-[#ece6df] bg-white/70 py-6" aria-label={c.stripTitle}>
        <p className="mb-4 text-center text-xs font-semibold uppercase tracking-[0.22em] text-[#8a8496]">{c.stripTitle}</p>
        <div className="lp-marquee-wrap relative overflow-hidden" aria-hidden>
          <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-24 bg-gradient-to-r from-[#fdfaf6] to-transparent" />
          <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-24 bg-gradient-to-l from-[#fdfaf6] to-transparent" />
          <div className="lp-marquee">
            {[...c.strip, ...c.strip].map((item, i) => (
              <span key={`${item}-${i}`} className="lp-display flex items-center gap-3 whitespace-nowrap text-xl text-[#8c8598]">
                {item} <span className="text-[#d7c9b8]">✦</span>
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- how it works ---------- */}
      <section id="how" className="mx-auto max-w-6xl px-5 py-20 md:py-28">
        <Reveal className="mx-auto max-w-2xl text-center">
          <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#b4235a]">{c.how}</span>
          <h2 className="lp-display mt-3 text-4xl font-semibold text-[#17142a] md:text-5xl">
            {lang === "en" ? <>Three easy steps to <span className="lp-serif-italic lp-gradient-text">your own website</span></> : <>अपनी वेबसाइट तक <span className="lp-serif-italic lp-gradient-text">तीन आसान कदम</span></>}
          </h2>
        </Reveal>
        <ol className="mt-14 grid gap-6 md:grid-cols-3">
          {c.steps.map(([title, body], i) => (
            <Reveal as="li" key={title} delay={i * 110}>
              <div className="lp-card relative h-full overflow-hidden rounded-3xl border border-[#ece6df] bg-white p-7">
                <span className="lp-display pointer-events-none absolute -right-2 -top-4 text-[6rem] font-semibold text-[#f4ede4] select-none" aria-hidden>0{i + 1}</span>
                <span className="relative grid h-12 w-12 place-items-center rounded-2xl bg-[#fbe9ef] text-[#b4235a]">
                  <Svg d={[ICONS.phone, ICONS.sparkles, ICONS.chat][i]} className="h-6 w-6" />
                </span>
                <h3 className="lp-display relative mt-6 text-2xl font-semibold text-[#17142a]">{title}</h3>
                <p className="relative mt-2 text-[#5d5a70]">{body}</p>
              </div>
            </Reveal>
          ))}
        </ol>
      </section>

      {/* ---------- templates ---------- */}
      <section id="templates" className="relative border-y border-[#ece6df] bg-white py-20 md:py-28">
        <div className="mx-auto max-w-6xl px-5">
          <Reveal className="flex flex-col items-start justify-between gap-4 md:flex-row md:items-end">
            <div className="max-w-xl">
              <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#b4235a]">Templates</span>
              <h2 className="lp-display mt-3 text-4xl font-semibold text-[#17142a] md:text-5xl">{c.looks}</h2>
              <p className="mt-3 text-lg text-[#5d5a70]">{c.looksSub}</p>
            </div>
            <a href="#templates" className="hidden items-center gap-2 text-sm font-bold text-[#b4235a] md:inline-flex">
              {c.open} <Svg d={ICONS.arrow} className="h-4 w-4" />
            </a>
          </Reveal>

          <ul className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {TEMPLATES.map(([slug, name, en, hi, img], i) => (
              <Reveal as="li" key={slug} delay={(i % 3) * 90}>
                <a href={`/s/${slug}`} className="lp-card group block h-full overflow-hidden rounded-3xl border border-[#ece6df] bg-white">
                  <div className="lp-shot relative aspect-[4/3] w-full">
                    <img src={img} alt={name} loading="lazy" width={900} height={675} className="h-full w-full object-cover" />
                    <div className="absolute inset-0 bg-gradient-to-t from-[#17142a]/65 via-[#17142a]/5 to-transparent" />
                    <span className="absolute left-4 top-4 rounded-full bg-white/90 px-3 py-1 text-xs font-bold text-[#17142a] backdrop-blur">
                      {lang === "hi" ? hi : en}
                    </span>
                    <div className="absolute inset-x-4 bottom-4 flex items-center justify-between text-white">
                      <span className="lp-display text-xl font-semibold drop-shadow">{name}</span>
                      <span className="grid h-9 w-9 place-items-center rounded-full bg-white/20 backdrop-blur transition group-hover:bg-white group-hover:text-[#b4235a]">
                        <Svg d={ICONS.arrow} className="h-4 w-4" />
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-2 px-5 py-4">
                    <span className="text-sm text-[#5d5a70]">{lang === "hi" ? hi : en}</span>
                    <span className="text-sm font-bold text-[#b4235a]">{c.open}</span>
                  </div>
                </a>
              </Reveal>
            ))}
          </ul>
        </div>
      </section>

      {/* ---------- everything included (add-ons) ---------- */}
      <section id="included" className="relative overflow-hidden py-20 md:py-28">
        <div className="pointer-events-none absolute inset-0 -z-10" aria-hidden>
          <span className="lp-orb lp-orb--gold left-[-12%] top-[30%] h-[22rem] w-[22rem] opacity-30" />
          <span className="lp-orb lp-orb--rose right-[-10%] top-[10%] h-[22rem] w-[22rem] opacity-30" />
        </div>
        <div className="mx-auto max-w-6xl px-5">
          <Reveal className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#b4235a]">Add-ons</span>
            <h2 className="lp-display mt-3 text-4xl font-semibold text-[#17142a] md:text-5xl">{c.featTitle}</h2>
            <p className="mt-3 text-lg text-[#5d5a70]">{c.featSub}</p>
          </Reveal>
          <ul className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {c.features.map(([title, body], i) => (
              <Reveal as="li" key={title} delay={(i % 4) * 80}>
                <div className="lp-feature h-full rounded-3xl border border-[#ece6df] bg-white/85 p-6 backdrop-blur transition hover:border-[#b4235a]/25 hover:bg-white">
                  <span className="lp-feature-icon grid h-11 w-11 place-items-center rounded-2xl bg-[#fbe9ef] text-[#b4235a]">
                    <Svg d={Object.values(ICONS)[i % Object.values(ICONS).length]} className="h-5 w-5" />
                  </span>
                  <h3 className="mt-5 text-lg font-bold text-[#17142a]">{title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#5d5a70]">{body}</p>
                </div>
              </Reveal>
            ))}
          </ul>
        </div>
      </section>

      {/* ---------- testimonials ---------- */}
      <section className="border-y border-[#ece6df] bg-white py-20 md:py-28">
        <div className="mx-auto max-w-6xl px-5">
          <Reveal className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-[0.22em] text-[#b4235a]">Examples</span>
            <h2 className="lp-display mt-3 text-4xl font-semibold text-[#17142a] md:text-5xl">{c.quoteTitle}</h2>
          </Reveal>
          <ul className="mt-14 grid gap-6 md:grid-cols-3">
            {c.quotes.map(([quote, who, where], i) => (
              <Reveal as="li" key={who} delay={i * 100}>
                <figure className="lp-card flex h-full flex-col rounded-3xl border border-[#ece6df] bg-[#fdfaf6] p-7">
                  <h3 className="lp-display text-2xl font-semibold text-[#17142a]">{who}</h3><p className="mt-3 flex-1 text-base leading-relaxed text-[#6e6e73]">{quote}</p>
                  <figcaption className="mt-6 flex items-center gap-3 border-t border-[#ece6df] pt-5">
                    <span>
                      <span className="block text-sm font-semibold text-[#b4235a]">{where}</span>
                    </span>
                  </figcaption>
                </figure>
              </Reveal>
            ))}
          </ul>
        </div>
      </section>

      {/* ---------- final call to action ---------- */}
      <section className="px-5 py-16 md:py-24">
        <Reveal className="lp-cta-band lp-noise relative mx-auto max-w-6xl overflow-hidden rounded-[2.5rem] px-6 py-16 text-center text-white shadow-[0_40px_80px_-40px_rgba(91,23,51,.7)] md:px-16 md:py-20">
          <div className="awning absolute inset-x-0 top-0 opacity-90" aria-hidden />
          <p className="text-xs font-bold uppercase tracking-[0.24em] text-[#ffcf8a]">Dukaan Sites</p>
          <h2 className="lp-display mx-auto mt-4 max-w-3xl text-4xl leading-tight md:text-5xl">{c.ctaTitle}</h2>
          <p className="mx-auto mt-4 max-w-xl text-lg text-white/80">{c.ctaBody}</p>
          <div className="mt-8 flex justify-center">
            <Link href={loggedIn ? "/dashboard" : "/login"} className="tap inline-flex items-center justify-center gap-2 rounded-full bg-white px-8 py-4 text-base font-bold text-[#3a1230] shadow-xl transition hover:-translate-y-0.5 hover:bg-[#fff4e6]">
              {loggedIn ? c.mine : c.start}
              <Svg d={ICONS.arrow} className="h-5 w-5" />
            </Link>
          </div>
          <p className="mt-5 text-sm text-white/60">{c.ctaNote}</p>
        </Reveal>
      </section>

      {/* ---------- footer ---------- */}
      <footer className="border-t border-[#ece6df] bg-white/60">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-5 py-10 md:flex-row md:items-center">
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-[#b4235a] to-[#e07a3a] text-white">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M4 10 5.5 4h13L20 10M4 10h16v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2Zm2 4v6h12v-6" />
              </svg>
            </span>
            <div>
              <p className="lp-display text-lg font-semibold text-[#17142a]">Dukaan Sites</p>
              <p className="text-sm text-[#5d5a70]">{c.footerLine}</p>
            </div>
          </div>
          <nav className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm font-medium text-[#5d5a70]" aria-label="Footer">
            <a href="#how" className="hover:text-[#17142a]">{c.nav[0]}</a>
            <a href="#templates" className="hover:text-[#17142a]">{c.nav[1]}</a>
            <a href="#included" className="hover:text-[#17142a]">{c.nav[2]}</a>
            <Link href={loggedIn ? "/dashboard" : "/login"} className="hover:text-[#17142a]">{loggedIn ? c.mine : c.login}</Link>
          </nav>
          <p className="text-xs text-[#8a8496]">{c.footerRight}</p>
        </div>
      </footer>
    </main>
  );
}
