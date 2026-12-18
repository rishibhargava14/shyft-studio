"use client";
import { createContext, useContext, useEffect, useState } from "react";

export type Lang = "en" | "hi";

const STRINGS: Record<string, { en: string; hi: string }> = {
  tagline: { en: "Your website, without writing a word.", hi: "आपकी वेबसाइट, बिना एक शब्द लिखे।" },
  login_title: { en: "Log in with your phone", hi: "अपने फ़ोन से लॉग इन करें" },
  phone: { en: "Phone number", hi: "फ़ोन नंबर" },
  send_code: { en: "Send code", hi: "कोड भेजें" },
  enter_code: { en: "Enter the 6-digit code", hi: "6 अंकों का कोड डालें" },
  verify: { en: "Continue", hi: "आगे बढ़ें" },
  start_title: { en: "Let's find your business", hi: "चलिए आपका बिज़नेस ढूंढते हैं" },
  biz_name: { en: "Business name", hi: "बिज़नेस का नाम" },
  city: { en: "City", hi: "शहर" },
  or_link: { en: "Or paste your Google Maps, Instagram or website link", hi: "या अपना Google Maps, Instagram या वेबसाइट लिंक डालें" },
  upload_photos: { en: "Upload photos", hi: "फ़ोटो डालें" },
  upload_hint: { en: "Visiting card, menu board, rate card, shop front, products", hi: "विज़िटिंग कार्ड, मेन्यू, रेट कार्ड, दुकान, प्रोडक्ट" },
  find: { en: "Find my business", hi: "मेरा बिज़नेस ढूंढें" },
  found_title: { en: "Here's what we found", hi: "हमें यह मिला" },
  found_sub: { en: "Check each card. Tap ✓ if it's right, ✎ to fix, ✕ to remove.", hi: "हर कार्ड देखें। सही है तो ✓, बदलना है तो ✎, हटाना है तो ✕" },
  looks_good: { en: "All good, continue", hi: "सब सही है, आगे बढ़ें" },
  confirm_all: { en: "Everything is right", hi: "सब सही है" },
  skip: { en: "Skip", hi: "छोड़ें" },
  not_sure: { en: "I'm not sure", hi: "पता नहीं" },
  next: { en: "Next", hi: "आगे" },
  save: { en: "Save", hi: "सेव करें" },
  cancel: { en: "Cancel", hi: "रद्द करें" },
  retry: { en: "Try again", hi: "फिर कोशिश करें" },
  loading: { en: "Loading…", hi: "लोड हो रहा है…" },
  gen_title: { en: "Building your website", hi: "आपकी वेबसाइट बन रही है" },
  gen_note: {
    en: "Usually under a minute. Everything on it comes from what you told us — nothing made up.",
    hi: "आमतौर पर एक मिनट से कम। इसमें सब कुछ आपकी बताई बातों से है — कुछ भी मनगढ़ंत नहीं।",
  },
  step_plan: { en: "Planning your pages", hi: "आपके पेज की योजना" },
  step_copy: { en: "Writing in your words", hi: "आपके शब्दों में लिख रहे हैं" },
  step_check: { en: "Checking every fact", hi: "हर बात की जाँच" },
  step_design: { en: "Picking your colors", hi: "आपके रंग चुन रहे हैं" },
  step_seo: { en: "Getting you found on Google", hi: "Google पर दिखने की तैयारी" },
  step_save: { en: "Putting it all together", hi: "सब कुछ जोड़ रहे हैं" },
  gen_failed: { en: "Something went wrong while building. Your answers are safe.", hi: "बनाते समय कुछ गड़बड़ हुई। आपके जवाब सुरक्षित हैं।" },
  try_again: { en: "Try again", hi: "फिर से कोशिश करें" },
  site_ready: { en: "Your website is ready", hi: "आपकी वेबसाइट तैयार है" },
  why_title: { en: "Why it looks like this", hi: "यह ऐसी क्यों दिखती है" },
  phone_view: { en: "Phone", hi: "फ़ोन" },
  desktop_view: { en: "Computer", hi: "कंप्यूटर" },
  your_words: { en: "your words", hi: "आपके शब्द" },
  build_again: { en: "Build again", hi: "फिर से बनाएँ" },
  facts_checked: { en: "facts checked, nothing made up", hi: "हर बात जाँची गई, कुछ भी मनगढ़ंत नहीं" },
  // tour
  tour_step: { en: "Step {n} of {total}", hi: "{total} में से {n}" },
  tour_back: { en: "Back", hi: "पीछे" },
  tour_skip: { en: "Skip tour", hi: "टूर छोड़ें" },
  tour_done_title: { en: "That's your website", hi: "यह रही आपकी वेबसाइट" },
  tour_done_body: { en: "Put it online now, or change anything first — no typing needed.", hi: "अभी ऑनलाइन करें, या पहले कुछ भी बदलें — कुछ लिखना नहीं पड़ेगा।" },
  take_tour: { en: "Take the tour", hi: "टूर देखें" },
  publish: { en: "Publish", hi: "ऑनलाइन करें" },
  make_changes: { en: "Make changes", hi: "बदलाव करें" },
  different_look: { en: "Try a different look", hi: "दूसरा लुक आज़माएँ" },
  // editor
  edit_hint: { en: "Tap any part of your site to change it.", hi: "बदलने के लिए साइट के किसी भी हिस्से पर टैप करें।" },
  undo: { en: "Undo", hi: "वापस" },
  redo: { en: "Redo", hi: "फिर से" },
  history: { en: "Versions", hi: "पुराने वर्ज़न" },
  restore: { en: "Restore", hi: "वापस लाएँ" },
  current: { en: "Current", hi: "अभी वाला" },
  saving: { en: "Updating your site…", hi: "साइट अपडेट हो रही है…" },
  done_undo: { en: "Done.", hi: "हो गया।" },
  not_right: { en: "Something's not right here", hi: "यहाँ कुछ ठीक नहीं है" },
  nr_wording: { en: "The wording", hi: "शब्द" },
  nr_wrong: { en: "Wrong information", hi: "ग़लत जानकारी" },
  nr_look: { en: "Doesn't look like us", hi: "हमारे जैसा नहीं दिखता" },
  nr_missing: { en: "Something's missing", hi: "कुछ छूट गया है" },
  tab_words: { en: "Words", hi: "शब्द" },
  tab_layout: { en: "Layout", hi: "लेआउट" },
  tab_photo: { en: "Photo", hi: "फ़ोटो" },
  tab_facts: { en: "Facts", hi: "जानकारी" },
  st_shorter: { en: "Shorter", hi: "छोटा करें" },
  st_longer: { en: "Longer", hi: "थोड़ा लंबा" },
  st_warmer: { en: "Warmer", hi: "ज़्यादा अपनापन" },
  st_formal: { en: "More formal", hi: "ज़्यादा औपचारिक" },
  st_my_words: { en: "Use my words more", hi: "मेरे शब्द ज़्यादा" },
  "st_lang:hi": { en: "Rewrite in Hindi", hi: "हिंदी में लिखें" },
  "st_lang:en": { en: "Rewrite in English", hi: "अंग्रेज़ी में लिखें" },
  words_note: { en: "We only use facts you gave us, and check every line.", hi: "हम सिर्फ़ आपकी दी हुई जानकारी लेते हैं और हर लाइन जाँचते हैं।" },
  facts_only: { en: "This part shows your facts exactly. To change it, fix the facts.", hi: "यह हिस्सा आपकी जानकारी सीधे दिखाता है। बदलने के लिए जानकारी ठीक करें।" },
  another_layout: { en: "Try another layout", hi: "दूसरा लेआउट" },
  move_up: { en: "Move up", hi: "ऊपर करें" },
  move_down: { en: "Move down", hi: "नीचे करें" },
  hide: { en: "Hide this part", hi: "यह हिस्सा छिपाएँ" },
  show: { en: "Show this part", hi: "यह हिस्सा दिखाएँ" },
  whole_site: { en: "Whole website", hi: "पूरी वेबसाइट" },
  choose_photo: { en: "Pick a photo", hi: "फ़ोटो चुनें" },
  upload_new: { en: "Upload a new photo", hi: "नई फ़ोटो डालें" },
  crop: { en: "Which part of the photo matters most?", hi: "फ़ोटो का कौन सा हिस्सा सबसे ज़रूरी है?" },
  crop_top: { en: "Top", hi: "ऊपर" },
  crop_center: { en: "Middle", hi: "बीच" },
  crop_bottom: { en: "Bottom", hi: "नीचे" },
  no_photo: { en: "No photo", hi: "कोई फ़ोटो नहीं" },
  facts_note: { en: "Changes here update your whole website — and anything else that uses them.", hi: "यहाँ बदलाव पूरी वेबसाइट पर लागू होगा।" },
  add_item: { en: "Add an item", hi: "नई चीज़ जोड़ें" },
  remove: { en: "Remove", hi: "हटाएँ" },
  edit: { en: "Edit", hi: "बदलें" },
  add_section: { en: "Add to your website", hi: "वेबसाइट में जोड़ें" },
  nothing_to_add: { en: "Everything we have facts for is already on your site. Add a fact and it can show up here.", hi: "जिसकी जानकारी है, वह सब साइट पर है। नई जानकारी जोड़ें तो यहाँ दिखेगी।" },
  hidden_badge: { en: "hidden", hi: "छिपा हुआ" },
  // publishing
  pub_title: { en: "Put your website online", hi: "अपनी वेबसाइट ऑनलाइन करें" },
  pub_address: { en: "Your website address", hi: "आपकी वेबसाइट का पता" },
  pub_address_hint: { en: "Letters, numbers and dashes. You can change it later.", hi: "अक्षर, नंबर और डैश। बाद में बदल सकते हैं।" },
  pub_available: { en: "Available", hi: "उपलब्ध है" },
  pub_go: { en: "Publish my website", hi: "मेरी वेबसाइट ऑनलाइन करें" },
  pub_live: { en: "You're live!", hi: "आपकी वेबसाइट ऑनलाइन है!" },
  pub_live_body: { en: "Anyone can open your website now. Share it with your customers.", hi: "अब कोई भी आपकी वेबसाइट खोल सकता है। ग्राहकों को भेजें।" },
  pub_changes: { en: "You have changes that aren't live yet.", hi: "कुछ बदलाव अभी ऑनलाइन नहीं हैं।" },
  pub_changes_go: { en: "Publish changes", hi: "बदलाव ऑनलाइन करें" },
  copy: { en: "Copy", hi: "कॉपी करें" },
  copied: { en: "Copied", hi: "कॉपी हो गया" },
  open_site: { en: "Open", hi: "खोलें" },
  share_title: { en: "Tell your customers", hi: "ग्राहकों को बताएँ" },
  share_whatsapp: { en: "WhatsApp message", hi: "WhatsApp मैसेज" },
  send_whatsapp: { en: "Send on WhatsApp", hi: "WhatsApp पर भेजें" },
  share_insta: { en: "Instagram bio", hi: "Instagram बायो" },
  kit_title: { en: "Launch kit", hi: "लॉन्च किट" },
  kit_poster: { en: "QR poster for your counter (A5)", hi: "काउंटर के लिए QR पोस्टर (A5)" },
  kit_poster_dl: { en: "Download poster (PDF)", hi: "पोस्टर डाउनलोड करें (PDF)" },
  kit_og: { en: "Picture shown when your link is shared", hi: "लिंक शेयर करने पर दिखने वाली तस्वीर" },
  kit_og_dl: { en: "Download picture", hi: "तस्वीर डाउनलोड करें" },
  domain_title: { en: "Use your own domain", hi: "अपना डोमेन जोड़ें" },
  domain_body: { en: "Already bought a domain (like sharmabakery.in)? Connect it here. Buying one happens at your domain company.", hi: "पहले से डोमेन लिया है (जैसे sharmabakery.in)? यहाँ जोड़ें। डोमेन ख़रीदना आपकी डोमेन कंपनी से होता है।" },
  domain_connect: { en: "Connect", hi: "जोड़ें" },
  domain_records: { en: "Add this at your domain company (DNS settings):", hi: "अपनी डोमेन कंपनी की DNS सेटिंग में यह जोड़ें:" },
  domain_verify: { en: "Check now", hi: "अभी जाँचें" },
  domain_ok: { en: "Connected", hi: "जुड़ गया" },
  domain_wait: { en: "Not pointing to us yet — DNS changes can take up to a few hours.", hi: "अभी नहीं जुड़ा — DNS बदलाव में कुछ घंटे लग सकते हैं।" },
  domain_remove: { en: "Remove domain", hi: "डोमेन हटाएँ" },
  dns_type: { en: "Type", hi: "टाइप" },
  dns_name: { en: "Name", hi: "नाम" },
  dns_value: { en: "Value", hi: "वैल्यू" },
  takeaway_title: { en: "Your website is yours", hi: "आपकी वेबसाइट आपकी है" },
  takeaway_body: { en: "Download it any time — it works on any web host, even offline.", hi: "कभी भी डाउनलोड करें — यह किसी भी होस्ट पर, ऑफ़लाइन भी चलती है।" },
  dl_site: { en: "Download my website (.zip)", hi: "मेरी वेबसाइट डाउनलोड करें (.zip)" },
  dl_data: { en: "Download my data (.json)", hi: "मेरा डेटा डाउनलोड करें (.json)" },
  unpublish: { en: "Take my website offline", hi: "वेबसाइट ऑफ़लाइन करें" },
  edit_site: { en: "Edit website", hi: "वेबसाइट बदलें" },
  // ---- day-to-day (phase 7) ----
  nav_home: { en: "Home", hi: "होम" },
  nav_site: { en: "Website", hi: "वेबसाइट" },
  nav_updates: { en: "Updates", hi: "अपडेट" },
  nav_inbox: { en: "Enquiries", hi: "पूछताछ" },
  nav_insights: { en: "Visits", hi: "विज़िट" },
  home_live: { en: "Your website is live", hi: "आपकी वेबसाइट लाइव है" },
  home_not_live: { en: "Your website isn't online yet", hi: "आपकी वेबसाइट अभी ऑनलाइन नहीं है" },
  home_unpublished_changes: { en: "You have changes that aren't online yet.", hi: "कुछ बदलाव अभी ऑनलाइन नहीं हैं।" },
  home_no_site: { en: "Let's finish your website", hi: "चलिए आपकी वेबसाइट पूरी करें" },
  home_continue: { en: "Continue", hi: "आगे बढ़ें" },
  publish_now: { en: "Publish", hi: "पब्लिश करें" },
  for_you: { en: "Needs your answer", hi: "आपका जवाब चाहिए" },
  nothing_for_you: { en: "Nothing needs you right now. 🎉", hi: "अभी आपको कुछ करने की ज़रूरत नहीं। 🎉" },
  this_week: { en: "Last week", hi: "पिछला हफ़्ता" },
  visits: { en: "Visits", hi: "विज़िट" },
  taps: { en: "Button taps", hi: "बटन टैप" },
  enquiries: { en: "Enquiries", hi: "पूछताछ" },
  send_update: { en: "Send an update", hi: "अपडेट भेजें" },
  send_update_hint: { en: "Closed tomorrow? New item? Just tell us.", hi: "कल बंद है? नया आइटम? बस बता दीजिए।" },
  mute_category: { en: "Don't ask me about this again", hi: "यह दोबारा मत पूछना" },
  chat_title: { en: "Updates", hi: "अपडेट" },
  chat_intro: {
    en: "Message us like you'd message a friend. We'll show you the change before anything goes online.",
    hi: "जैसे दोस्त को मैसेज करते हैं वैसे लिखें। ऑनलाइन होने से पहले हम आपको बदलाव दिखाएँगे।",
  },
  chat_placeholder: { en: "Type an update…", hi: "अपडेट लिखें…" },
  chat_send: { en: "Send", hi: "भेजें" },
  chat_photo: { en: "Attach a photo", hi: "फ़ोटो जोड़ें" },
  chat_voice: { en: "Voice note", hi: "वॉइस नोट" },
  chat_preview: { en: "See the change", hi: "बदलाव देखें" },
  chat_mock_note: {
    en: "This is your updates chat. Connect WhatsApp in Settings to do the same from your phone.",
    hi: "यह आपकी अपडेट चैट है। फ़ोन से यही करने के लिए सेटिंग्स में WhatsApp जोड़ें।",
  },
  inbox_title: { en: "Enquiries", hi: "पूछताछ" },
  inbox_empty: { en: "No enquiries yet", hi: "अभी कोई पूछताछ नहीं" },
  inbox_empty_body: { en: "When someone fills the form on your website, it shows up here and on WhatsApp.", hi: "जब कोई आपकी वेबसाइट पर फ़ॉर्म भरेगा, वह यहाँ और WhatsApp पर दिखेगा।" },
  lead_call: { en: "Call", hi: "कॉल" },
  lead_whatsapp: { en: "WhatsApp", hi: "WhatsApp" },
  lead_done: { en: "Mark done", hi: "पूरा हुआ" },
  lead_confirm: { en: "Confirm", hi: "पक्का करें" },
  lead_decline: { en: "Decline", hi: "मना करें" },
  st_new: { en: "New", hi: "नया" },
  st_contacted: { en: "Contacted", hi: "संपर्क किया" },
  st_done: { en: "Done", hi: "पूरा" },
  st_confirmed: { en: "Confirmed", hi: "पक्का" },
  st_declined: { en: "Declined", hi: "मना किया" },
  slots_title: { en: "Booking times", hi: "बुकिंग के समय" },
  slots_hint: { en: "Customers can only pick times you add here.", hi: "ग्राहक सिर्फ़ यहाँ जोड़े गए समय चुन सकते हैं।" },
  slots_service: { en: "Service", hi: "सर्विस" },
  slots_days: { en: "Days", hi: "दिन" },
  slots_times: { en: "Times (e.g. 11:00, 16:30)", hi: "समय (जैसे 11:00, 16:30)" },
  slots_add: { en: "Add times for the next 2 weeks", hi: "अगले 2 हफ़्तों के समय जोड़ें" },
  slots_none: { en: "No open times yet.", hi: "अभी कोई समय नहीं।" },
  insights_title: { en: "How your website is doing", hi: "आपकी वेबसाइट कैसी चल रही है" },
  vs_prev: { en: "vs the {n} days before", hi: "पिछले {n} दिनों से" },
  chart_visits: { en: "Visits per day", hi: "हर दिन की विज़िट" },
  chart_taps: { en: "Button taps by type", hi: "किस बटन पर कितने टैप" },
  chart_sections: { en: "Most viewed parts of your page", hi: "पेज के सबसे ज़्यादा देखे गए हिस्से" },
  show_table: { en: "Show as table", hi: "टेबल में देखें" },
  hide_table: { en: "Hide table", hi: "टेबल छिपाएँ" },
  no_data_yet: { en: "No visits yet — share your link to get started.", hi: "अभी कोई विज़िट नहीं — शुरू करने के लिए अपना लिंक शेयर करें।" },
  tip: { en: "Tip", hi: "सुझाव" },
  past_weeks: { en: "Weekly summaries", hi: "हफ़्ते की रिपोर्ट" },
};

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: string) => string }>({
  lang: "en",
  setLang: () => {},
  t: (k) => STRINGS[k]?.en ?? k,
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    const saved = window.localStorage.getItem("dukaan.lang");
    if (saved === "hi" || saved === "en") setLangState(saved);
  }, []);
  const setLang = (l: Lang) => {
    window.localStorage.setItem("dukaan.lang", l);
    setLangState(l);
  };
  const t = (k: string) => STRINGS[k]?.[lang] ?? STRINGS[k]?.en ?? k;
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);

export function LangToggle() {
  const { lang, setLang } = useI18n();
  return (
    <div className="flex rounded-full border border-stone-300 bg-white p-0.5 text-sm" role="group" aria-label="Language">
      {(["en", "hi"] as const).map((l) => (
        <button
          key={l}
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          className={`rounded-full px-3 py-1 ${lang === l ? "bg-stone-900 text-white" : "text-stone-600"}`}
        >
          {l === "en" ? "English" : "हिंदी"}
        </button>
      ))}
    </div>
  );
}
