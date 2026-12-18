"""Interface copy for generated sites (section titles, buttons, fallbacks) in every site language.

These strings are chrome, not claims about the business; anything factual comes from the profile.
"""

from __future__ import annotations

from typing import Any

LABELS: dict[str, dict[str, str]] = {
    "menu": {"en": "Menu", "hi": "मेन्यू"},
    "services": {"en": "Services & prices", "hi": "सेवाएँ और दाम"},
    "prices": {"en": "Prices", "hi": "दाम"},
    "offerings": {"en": "What we offer", "hi": "हम क्या देते हैं"},
    "about": {"en": "Our story", "hi": "हमारी कहानी"},
    "gallery": {"en": "Take a look", "hi": "एक झलक"},
    "reviews": {"en": "What customers say", "hi": "ग्राहक क्या कहते हैं"},
    "visit": {"en": "Visit us", "hi": "हमसे मिलें"},
    "hours": {"en": "Opening hours", "hi": "खुलने का समय"},
    "service_area": {"en": "Areas we cover", "hi": "हम इन इलाक़ों में आते हैं"},
    "faq": {"en": "Questions people ask", "hi": "अक्सर पूछे जाने वाले सवाल"},
    "contact": {"en": "Get in touch", "hi": "संपर्क करें"},
    "item": {"en": "Item", "hi": "आइटम"},
    "service": {"en": "Service", "hi": "सेवा"},
    "price": {"en": "Price", "hi": "दाम"},
    "bestseller": {"en": "Bestseller", "hi": "सबसे पसंदीदा"},
    "closed": {"en": "Closed", "hi": "बंद"},
    "open_today": {"en": "Open today · {hours}", "hi": "आज खुला है · {hours}"},
    "closed_today": {"en": "Closed today", "hi": "आज बंद है"},
    "map": {"en": "Map", "hi": "नक्शा"},
    "show_map": {"en": "Show map", "hi": "नक्शा दिखाएँ"},
    "directions": {"en": "Get directions", "hi": "रास्ता देखें"},
    "call": {"en": "Call {phone}", "hi": "कॉल करें {phone}"},
    "call_short": {"en": "Call", "hi": "कॉल"},
    "whatsapp": {"en": "Chat on WhatsApp", "hi": "WhatsApp पर बात करें"},
    "whatsapp_order": {"en": "Order on WhatsApp", "hi": "WhatsApp पर ऑर्डर करें"},
    "whatsapp_short": {"en": "WhatsApp", "hi": "WhatsApp"},
    "book": {"en": "Book a time", "hi": "समय बुक करें"},
    "book_short": {"en": "Book", "hi": "बुक"},
    "enquire": {"en": "Send an enquiry", "hi": "पूछताछ भेजें"},
    "rating_label": {"en": "{rating} on Google · {count} reviews", "hi": "Google पर {rating} · {count} रिव्यू"},
    "rating_only": {"en": "{rating} on Google", "hi": "Google पर {rating}"},
    "rating_avg": {"en": "{rating} average from {count} Google reviews", "hi": "{count} Google रिव्यू में औसत {rating}"},
    "google_review": {"en": "Google review", "hi": "Google रिव्यू"},
    "owner_words": {"en": "In their own words", "hi": "उनके अपने शब्दों में"},
    "quote_credit": {"en": "— in the owner's own words", "hi": "— मालिक के अपने शब्दों में"},
    "owner": {"en": "owner", "hi": "मालिक"},
    "since": {"en": "Since", "hi": "से"},
    "rating_fact": {"en": "Google rating", "hi": "Google रेटिंग"},
    "reviews_fact": {"en": "Reviews", "hi": "रिव्यू"},
    "form_name": {"en": "Your name", "hi": "आपका नाम"},
    "form_phone": {"en": "Phone number", "hi": "फ़ोन नंबर"},
    "form_message": {"en": "Message (optional)", "hi": "संदेश (ज़रूरी नहीं)"},
    "form_submit_callback": {"en": "Request a call back", "hi": "कॉल बैक माँगें"},
    "form_submit_contact": {"en": "Send", "hi": "भेजें"},
    "form_sent": {"en": "Thanks! We'll get back to you soon.", "hi": "धन्यवाद! हम जल्द संपर्क करेंगे।"},
    "form_error": {"en": "Couldn't send. Please call us instead.", "hi": "भेज नहीं पाए। कृपया कॉल करें।"},
    "pick_slot": {"en": "Pick a time", "hi": "समय चुनें"},
    "slot_none": {"en": "No open times right now — please call us.", "hi": "अभी कोई समय खाली नहीं — कृपया कॉल करें।"},
    "booking_sent": {"en": "Thanks! We'll confirm on WhatsApp.", "hi": "धन्यवाद! हम WhatsApp पर पक्का करेंगे।"},
    "booking_submit": {"en": "Request booking", "hi": "बुकिंग भेजें"},
    "made_with": {"en": "Made with Dukaan Sites", "hi": "Dukaan Sites से बनी"},
    "stock_note": {"en": "Some images are stock photos.", "hi": "कुछ तस्वीरें स्टॉक फ़ोटो हैं।"},
    "google_photo": {"en": "Photo from Google Maps", "hi": "Google Maps से फ़ोटो"},
    "years": {"en": "{n} years", "hi": "{n} साल"},
    "instagram": {"en": "Instagram", "hi": "Instagram"},
    "google_maps": {"en": "Google Maps", "hi": "Google Maps"},
    "email": {"en": "Email", "hi": "ईमेल"},
    # placeholders: (editor prompt, published fallback)
    "ph_price": {"en": "Add a price|Ask for price", "hi": "दाम जोड़ें|दाम पूछें"},
    "ph_offerings": {"en": "Add what you sell|Call us to know what's available today", "hi": "आप क्या बेचते हैं जोड़ें|आज क्या मिलेगा, कॉल करके पूछें"},
    "ph_address": {"en": "Add your address|Call us for directions", "hi": "पता जोड़ें|रास्ते के लिए कॉल करें"},
    "ph_hours": {"en": "Add your opening hours|Call us to check timings", "hi": "खुलने का समय जोड़ें|समय जानने के लिए कॉल करें"},
    "ph_area": {"en": "Add the areas you cover|Call us to check if we cover your area", "hi": "इलाक़े जोड़ें|अपना इलाक़ा पूछने के लिए कॉल करें"},
    "ph_about": {"en": "Tell customers your story|", "hi": "ग्राहकों को अपनी कहानी बताएँ|"},
    "ph_phone": {"en": "Add your phone number|", "hi": "फ़ोन नंबर जोड़ें|"},
}

DAY_NAMES = {
    "en": {"mon": "Mon", "tue": "Tue", "wed": "Wed", "thu": "Thu", "fri": "Fri", "sat": "Sat", "sun": "Sun"},
    "hi": {"mon": "सोम", "tue": "मंगल", "wed": "बुध", "thu": "गुरु", "fri": "शुक्र", "sat": "शनि", "sun": "रवि"},
}


def L(lang: str, key: str, **kw: Any) -> str:
    entry = LABELS[key]
    text = entry.get(lang) or entry["en"]
    return text.format(**kw) if kw else text


def placeholder(lang: str, key: str, field: str) -> dict[str, Any]:
    editor, published = L(lang, key).split("|", 1)
    return {"$placeholder": {"editor": editor, "published": published, "field": field}}
