"""Prompt-free editor (§9): every action is a typed change that re-runs only what it touches, then fact-checks.

An edit loads the current SiteSpec back into a PipelineRun, changes one thing, re-runs only the affected step
for the affected section (Copywriter, DesignEngine or the deterministic section builder), runs the FactChecker
on what changed and saves a new SiteSpec version (and a new profile version when a fact changed). The previous
pointers go on the undo stack, so undo/redo is just moving the current-version pointers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import select

from app.agents.runtime import AgentContext
from app.db import session_scope
from app.design.engine import family_ranking
from app.design.palette import contrast_violations
from app.models import Asset, Business, SiteSpecVersion
from app.profile import paths
from app.profile.service import load_profile, save_profile
from app.schemas.agent_io import PlannedPage, PlannedSection, SitePlan
from app.schemas.profile import BusinessProfile, PhotoRef
from app.schemas.sitespec import SECTION_VARIANTS, RationaleItem, Seo, SiteSpec
from app.sitegen.assemble import IMAGE_SECTIONS, block_from
from app.sitegen.copywriter import STYLES, needs_copy, write_section
from app.sitegen.factcheck import check_sections, text_problems
from app.sitegen.facts import FactSheet
from app.sitegen.images import Photo, load_photos, plan_images, snapshot
from app.sitegen.pipeline import PipelineRun, check_and_fix, make_spec, save_spec, step_design, uses_owner_words
from app.sitegen.planner import availability, because, default_variant
from app.sitegen.seo import fallback_seo, jsonld

Action = Literal["copy", "variant", "move", "hide", "show", "photo", "crop", "fact", "add", "look"]
FIXED = ("whatsapp_float_button", "sticky_call_bar", "footer")  # always at the end, in this order
LANG_STYLES = ("lang:en", "lang:hi")
POSITIONS = ("top", "center", "bottom")

# Facts the owner can correct from each section ("Wrong info" / Facts tab)
SECTION_FACTS: dict[str, list[str]] = {
    "hero": ["identity.name", "identity.tagline", "contact.phone", "hours.weekly", "story.differentiators"],
    "about_story": ["story.origin", "story.differentiators", "identity.year_started", "identity.owner_name"],
    "owner_quote": ["identity.owner_name"],
    "offerings_grid": ["offerings"], "menu_list": ["offerings"], "price_table": ["offerings"],
    "services_with_booking": ["offerings", "hours.weekly"],
    "reviews": ["proof.rating", "proof.review_count"],
    "hours_location_map": ["hours.weekly", "location.address", "location.landmark_notes", "contact.phone",
                           "contact.google_maps_url"],
    "service_area": ["location.service_area"],
    "faq": ["hours.weekly", "location.address", "location.parking_notes"],
    "contact_cta": ["contact.phone", "contact.whatsapp", "contact.email"],
    "whatsapp_float_button": ["contact.whatsapp"],
    "sticky_call_bar": ["contact.phone", "contact.whatsapp"],
    "footer": ["identity.name", "location.address", "contact.phone", "contact.instagram"],
    "gallery": [],
}
FACT_KINDS: dict[str, str] = {
    "hours.weekly": "hours", "offerings": "offerings", "story.origin": "textarea", "location.landmark_notes": "textarea",
    "location.parking_notes": "textarea", "proof.rating": "number", "proof.review_count": "number",
    "identity.year_started": "number", "story.differentiators": "list", "location.service_area": "list",
    "contact.phone": "tel", "contact.whatsapp": "tel", "contact.email": "email",
}
FACT_LABELS: dict[str, dict[str, str]] = {
    "identity.name": {"en": "Business name", "hi": "बिज़नेस का नाम"},
    "identity.tagline": {"en": "Tagline", "hi": "टैगलाइन"},
    "identity.year_started": {"en": "Year you started", "hi": "किस साल शुरू किया"},
    "identity.owner_name": {"en": "Your name", "hi": "आपका नाम"},
    "contact.phone": {"en": "Phone", "hi": "फ़ोन"},
    "contact.whatsapp": {"en": "WhatsApp number", "hi": "WhatsApp नंबर"},
    "contact.email": {"en": "Email", "hi": "ईमेल"},
    "contact.instagram": {"en": "Instagram", "hi": "Instagram"},
    "contact.google_maps_url": {"en": "Google Maps link", "hi": "Google Maps लिंक"},
    "hours.weekly": {"en": "Opening hours", "hi": "खुलने का समय"},
    "location.address": {"en": "Address", "hi": "पता"},
    "location.landmark_notes": {"en": "Landmark / how to find you", "hi": "पहचान / कैसे पहुँचें"},
    "location.parking_notes": {"en": "Parking", "hi": "पार्किंग"},
    "location.service_area": {"en": "Areas you serve (one per line)", "hi": "आप किन इलाक़ों में जाते हैं (हर लाइन में एक)"},
    "offerings": {"en": "Items & prices", "hi": "चीज़ें और दाम"},
    "story.origin": {"en": "How you started", "hi": "आपने कैसे शुरू किया"},
    "story.differentiators": {"en": "What makes you different (one per line)", "hi": "आप अलग क्यों हैं (हर लाइन में एक)"},
    "proof.rating": {"en": "Google rating", "hi": "Google रेटिंग"},
    "proof.review_count": {"en": "Number of reviews", "hi": "रिव्यू की संख्या"},
}
NOTES = {
    "added": {"en": "You added this section.", "hi": "यह सेक्शन आपने जोड़ा।"},
    "no_change": {"en": "That's already how it is.", "hi": "यह पहले से ऐसा ही है।"},
}


class EditError(ValueError):
    """Shown to the owner as-is."""


class EditIn(BaseModel):
    action: Action
    section_id: str | None = None
    value: Any = None


@dataclass
class Editor:
    business_id: str
    ctx: AgentContext
    spec: SiteSpec
    run: PipelineRun
    profile: BusinessProfile
    before: tuple[int | None, int]
    rationale: list[RationaleItem]
    profile_changed: list[str] = field(default_factory=list)  # changed profile paths
    changed: list[str] = field(default_factory=list)  # section ids
    note: str | None = None

    @property
    def lang(self) -> str:
        return self.spec.language

    def section(self, section_id: str | None) -> Any:
        s = next((s for s in self.run.sections if s.id == section_id), None)
        if s is None:
            raise EditError("That part of the page isn't there any more.")
        return s


def _photos(db: Any, business_id: str, profile: BusinessProfile) -> list[Photo]:
    photos = load_photos(db, profile)
    if not photos:  # the stock texture used as a last resort, if one was picked earlier
        stock = db.scalar(select(Asset).where(Asset.business_id == business_id, Asset.is_stock.is_(True))
                          .order_by(Asset.created_at.desc()))
        if stock is not None:
            photos = [snapshot(stock, None, ["texture"])]
    return photos


def _plan_from(spec: SiteSpec, rationale: list[RationaleItem]) -> SitePlan:
    why = {r.section_id: r for r in rationale}
    return SitePlan(pages=[PlannedPage(slug="/", title=spec.business_name, sections=[
        PlannedSection(type=s.type, variant=s.variant, because=why[s.id].because if s.id in why else "",
                       profile_refs=why[s.id].profile_refs if s.id in why else [])
        for s in spec.all_sections()])], primary_cta=spec.primary_cta.type)


def open_editor(business_id: str, ctx: AgentContext) -> Editor:
    with session_scope() as db:
        biz = db.get(Business, business_id)
        if biz is None or not biz.current_spec_version:
            raise EditError("There's no website to change yet.")
        row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == business_id,
                                                      SiteSpecVersion.version == biz.current_spec_version))
        spec = SiteSpec.model_validate(row.spec)
        profile = load_profile(db, biz)
        photos = _photos(db, business_id, profile)
        logo_colors: list[str] = []
        if profile.visual.logo_asset_id.value and (logo := db.get(Asset, profile.visual.logo_asset_id.value)):
            logo_colors = list(logo.dominant_colors or [])
        before = (biz.current_spec_version, biz.current_profile_version)
    fs = FactSheet(profile, lang=spec.language)
    stats = spec.stats.model_copy(update={"caught_claims": 0, "rewritten_sections": [], "removed_claims": []})
    run = PipelineRun(business_id=business_id, ctx=ctx, fs=fs, profile_version=before[1], photos=photos,
                      logo_colors=logo_colors, family=spec.theme.family, images=plan_images(photos, fs.category),
                      plan=_plan_from(spec, spec.rationale), sections=list(spec.all_sections()), theme=spec.theme,
                      seo=spec.seo, stats=stats)
    run.copy = {s.type: block_from(s) for s in run.sections if s.copy_block}
    return Editor(business_id=business_id, ctx=ctx, spec=spec, run=run, profile=profile, before=before,
                  rationale=list(spec.rationale))


# ---------------- actions ----------------


async def act_copy(ed: Editor, sid: str | None, value: Any) -> str:
    s = ed.section(sid)
    if not needs_copy(s.type):
        raise EditError("This part uses your facts directly; change them under Facts.")
    run, t = ed.run, s.type
    if value in LANG_STYLES:
        lang = value.split(":")[1]
        if lang == ed.lang:
            s.overrides.pop("lang", None)
        else:
            s.overrides["lang"] = lang
        run.styles.pop(t, None)
        style = None
        label = "Hindi" if lang == "hi" else "English"
    elif value in STYLES:
        style = run.styles[t] = value
        label = value.replace("_", " ")
    else:
        raise EditError("Pick one of the options.")
    block = run.copy.get(t)
    reserved = run.used_quote_ids() - set(block.quote_ids.values() if block else [])
    run.copy[t] = await write_section(t, run.fs_for(t), ed.ctx, reserved=reserved,
                                      previous=block.fields if block else None, style=style)
    run.rebuild(t)
    await check_and_fix(run, {t})
    ed.changed.append(s.id)
    return f"{t}: {label}"


def act_variant(ed: Editor, sid: str | None, value: Any) -> str:
    s = ed.section(sid)
    options = list(SECTION_VARIANTS[s.type])
    if s.type == "hero" and not (s.props.get("image")):
        options = [v for v in options if v != "full-bleed"]
    if value in options:
        nxt = value
    else:
        nxt = options[(options.index(s.variant) + 1) % len(options)] if s.variant in options else options[0]
    if nxt == s.variant:
        ed.note = NOTES["no_change"][ed.lang]
    s.variant = nxt
    ed.run.rebuild(s.type)
    ed.changed.append(s.id)
    return f"{s.type}: layout {nxt}"


def act_move(ed: Editor, sid: str | None, value: Any) -> str:
    s = ed.section(sid)
    if s.type in FIXED:
        raise EditError("This one always stays at the bottom.")
    movable = [x for x in ed.run.sections if x.type not in FIXED]
    i = movable.index(s)
    j = i - 1 if value == "up" else i + 1
    if not 0 <= j < len(movable):
        raise EditError("It's already at the top." if value == "up" else "It's already at the bottom.")
    movable[i], movable[j] = movable[j], movable[i]
    ed.run.sections = movable + [x for x in ed.run.sections if x.type in FIXED]
    ed.changed.append(s.id)
    return f"{s.type}: moved {value}"


def _set_hidden_pref(ed: Editor, section_type: str, hidden: bool) -> None:
    cur = list(ed.profile.site_preferences.hidden_sections.value or [])
    new = sorted(set(cur) | {section_type}) if hidden else [x for x in cur if x != section_type]
    if new != cur:
        paths.set_field(ed.profile, "site_preferences.hidden_sections", new, "owner_edit", 1.0, "editor", True)
        ed.profile_changed.append("site_preferences.hidden_sections")


def act_hide(ed: Editor, sid: str | None, hidden: bool) -> str:
    s = ed.section(sid)
    if hidden and s.type == "hero":
        raise EditError("The top of the page can't be hidden — try another layout instead.")
    s.hidden = hidden
    _set_hidden_pref(ed, s.type, hidden)
    ed.changed.append(s.id)
    return f"{s.type}: {'hidden' if hidden else 'shown'}"


def act_photo(ed: Editor, sid: str | None, value: Any) -> str:
    s = ed.section(sid)
    if s.type not in IMAGE_SECTIONS:
        raise EditError("This part has no photo to change.")
    run = ed.run
    assert run.images is not None
    if value is None:
        s.overrides["image_asset_id"] = None
        s.overrides.pop("image_position", None)
    else:
        aid = str(value)
        if aid not in run.images.by_asset:
            with session_scope() as db:
                a = db.get(Asset, aid)
                if a is None or a.business_id != ed.business_id or a.kind != "image":
                    raise EditError("We couldn't find that photo.")
                refs = list(ed.profile.visual.photos.value or [])
                refs.append(PhotoRef(asset_id=a.id, tags=list(a.tags or []) or ["product"], caption=None))
                paths.set_field(ed.profile, "visual.photos", refs, "owner_edit", 1.0, "added in the editor", True)
                ed.profile_changed.append("visual.photos")
                run.photos = [*run.photos, snapshot(a, None, refs[-1].tags)]
                run.images.by_asset[a.id] = run.photos[-1]
        s.overrides["image_asset_id"] = aid
        s.overrides.pop("image_position", None)
    run.rebuild(s.type)
    if s.type == "hero":
        _refresh_seo(ed, keep_copy=True)
    ed.changed.append(s.id)
    return f"{s.type}: photo"


def act_crop(ed: Editor, sid: str | None, value: Any) -> str:
    s = ed.section(sid)
    if value not in POSITIONS or not s.props.get("image"):
        raise EditError("Pick top, middle or bottom.")
    s.overrides["image_position"] = value
    ed.run.rebuild(s.type)
    ed.changed.append(s.id)
    return f"{s.type}: crop {value}"


def apply_fact(profile: BusinessProfile, edit: dict[str, Any]) -> str:
    path = str(edit.get("path") or "")
    if path not in FACT_LABELS:
        raise EditError("That can't be changed here.")
    value = edit.get("value")
    try:
        if edit.get("item_id") and edit.get("remove"):
            paths.remove_item(profile, path, edit["item_id"], "owner_edit")
        elif edit.get("item_id"):
            paths.update_item(profile, path, edit["item_id"], value or {}, "owner_edit")
        elif path == "offerings" and isinstance(value, dict):
            paths.append_items(profile, path, [value], "owner_edit", 1.0, "added in the editor")
        else:
            if isinstance(value, str):
                value = value.strip() or None
            paths.set_field(profile, path, value, "owner_edit", 1.0, "edited by owner", True)
    except (paths.PathError, ValueError) as exc:
        raise EditError(f"Couldn't save that: {exc}") from exc
    return path


async def act_fact(ed: Editor, sid: str | None, value: Any) -> str:
    if not isinstance(value, dict):
        raise EditError("Nothing to save.")
    path = apply_fact(ed.profile, value)
    ed.profile_changed.append(path)
    await refresh_facts(ed, [path])
    return f"fact: {path}"


def addable(ed: Editor) -> list[str]:
    assert ed.run.images is not None
    present = {s.type for s in ed.run.sections}
    return [t for t in availability(ed.run.fs, ed.run.images) if t not in present]


async def act_add(ed: Editor, sid: str | None, value: Any) -> str:
    run = ed.run
    assert run.images is not None and run.plan is not None
    t = str(value)
    if t not in addable(ed):
        raise EditError("We don't have the facts for that section yet — add them under Facts first.")
    variant = default_variant(t, run.fs, run.images)
    planned = PlannedSection(type=t, variant=variant, because=NOTES["added"][ed.lang], profile_refs=[])
    run.plan.pages[0].sections.append(planned)
    if needs_copy(t):
        run.copy[t] = await write_section(t, run.fs, ed.ctx, reserved=run.used_quote_ids())
    new = run.build(planned)
    if new is None:
        raise EditError("We don't have the facts for that section yet — add them under Facts first.")
    # before the closing sections (contact, then the fixed bar/footer)
    tail = {"contact_cta", *FIXED}
    idx = next((i for i, s in enumerate(run.sections) if s.type in tail), len(run.sections))
    run.sections.insert(idx, new)
    if needs_copy(t):
        await check_and_fix(run, {t})
    ed.rationale.append(RationaleItem(section_id=new.id, because=because(t, run.fs, run.images, run.plan.primary_cta),
                                      profile_refs=[]))
    ed.changed.append(new.id)
    return f"{t}: added"


async def act_look(ed: Editor, sid: str | None, value: Any) -> str:
    """Try a different look: re-run only the DesignEngine with the next family, keeping every word."""
    run = ed.run
    order = [f for _, f in family_ranking(ed.profile, run.fs.category)]
    current = run.theme.family if run.theme else order[0]
    run.family = value if value in order else order[(order.index(current) + 1) % len(order)]
    await step_design(run)
    ed.changed.extend(s.id for s in run.sections)
    return f"new look: {run.family}"


# ---------------- facts → everywhere ----------------


def _touches(prov: dict[str, list[str]] | None, changed: list[str]) -> bool:
    flat = [p for ps in (prov or {}).values() for p in ps]
    return any(p == c or p.startswith(c + ".") or p.startswith(c + "[") for p in flat for c in changed)


def _refresh_seo(ed: Editor, keep_copy: bool = False) -> None:
    run = ed.run
    assert run.seo is not None and run.images is not None
    fs = run.fs
    title, desc = run.seo.title, run.seo.description
    allowed, support, verbatim = fs.allowed_numbers(), fs.support_corpus(), fs.verbatim_corpus()
    stale = fs.name.lower() not in title.lower() or any(
        text_problems(t, fs, allowed, support, verbatim) for t in (title, desc))
    if stale and not keep_copy:
        fb = fallback_seo(fs)
        title, desc = fb.title, fb.description
    hero = next((s for s in run.sections if s.type == "hero"), None)
    img = (hero.props.get("image") if hero else None) or None
    og = (img.get("srcset", "").split(",")[-1].strip().split(" ")[0] or img.get("src")) if img else None
    run.seo = Seo(title=title, description=desc, jsonld=jsonld(fs, desc, og), og_image=og)


async def refresh_facts(ed: Editor, changed_paths: list[str]) -> None:
    """A profile fact changed: rebuild every section from the new facts, re-check copy that relied on it."""
    run = ed.run
    run.fs = FactSheet(ed.profile, lang=ed.lang, now=run.fs.now)
    if any(p.startswith("visual.") for p in changed_paths):
        for s in run.sections:  # a new photo (e.g. a menu item from chat) must not silently replace the hero
            if s.type in IMAGE_SECTIONS and "image_asset_id" not in s.overrides and (s.props.get("image") or {}).get("asset_id"):
                s.overrides["image_asset_id"] = s.props["image"]["asset_id"]
        with session_scope() as db:
            run.photos = _photos(db, ed.business_id, ed.profile)
        run.images = plan_images(run.photos, run.fs.category)
    old = {s.id: s.model_dump(mode="json") for s in run.sections}
    for s in list(run.sections):
        run.rebuild(s.type)
    affected = {s.type for s in run.sections if s.copy_block and _touches(s.copy_block.get("provenance"), changed_paths)}
    affected |= {v.section_id for v in check_sections(run.sections, run.fs)}  # copy the new facts contradict
    await check_and_fix(run, affected)
    _refresh_seo(ed)
    ed.changed.extend(s.id for s in run.sections if old.get(s.id) != s.model_dump(mode="json"))


# ---------------- run one edit ----------------


async def apply_edit(business_id: str, ctx: AgentContext, body: EditIn) -> dict[str, Any]:
    ed = open_editor(business_id, ctx)
    a, sid, v = body.action, body.section_id, body.value
    if a == "copy":
        label = await act_copy(ed, sid, v)
    elif a == "variant":
        label = act_variant(ed, sid, v)
    elif a == "move":
        label = act_move(ed, sid, v)
    elif a in ("hide", "show"):
        label = act_hide(ed, sid, a == "hide")
    elif a == "photo":
        label = act_photo(ed, sid, v)
    elif a == "crop":
        label = act_crop(ed, sid, v)
    elif a == "fact":
        label = await act_fact(ed, sid, v)
    elif a == "add":
        label = await act_add(ed, sid, v)
    else:
        label = await act_look(ed, sid, v)
    return save_edit(ed, label)


def final_rationale(ed: Editor) -> list[RationaleItem]:
    run = ed.run
    present = {s.id for s in run.sections}
    if run.theme is not None:
        run.stats.contrast_violations = contrast_violations(run.theme.palette)
    return [r.model_copy(update={"uses_owner_words": uses_owner_words(run, r.section_id)})
            for r in ed.rationale if r.section_id in present]


def preview(ed: Editor) -> SiteSpec:
    """The spec this edit would produce, without saving anything (chat previews)."""
    return make_spec(ed.run, final_rationale(ed))


async def rebuild_with(business_id: str, ctx: AgentContext, mutate: Any, label: str, *, save: bool = True) -> dict[str, Any]:
    """Change the profile with `mutate(profile) -> changed paths`, rebuild the site from it (fact-checked) and
    save it as one undoable edit — or, with save=False, return the preview spec only."""
    ed = open_editor(business_id, ctx)
    changed = list(mutate(ed.profile))
    ed.profile_changed.extend(changed)
    await refresh_facts(ed, changed)
    if not save:
        return {"spec": preview(ed)}
    return save_edit(ed, label)


def save_edit(ed: Editor, label: str) -> dict[str, Any]:
    run = ed.run
    rationale = final_rationale(ed)
    with session_scope() as db:
        biz = db.get(Business, ed.business_id)
        if biz.current_spec_version != ed.before[0] or biz.current_profile_version != ed.before[1]:
            raise EditError("Your site changed in another window — please try again.")
        if ed.profile_changed:
            save_profile(db, biz, ed.profile, f"editor: {', '.join(sorted(set(ed.profile_changed)))}"[:200])
        run.profile_version = biz.current_profile_version
        spec = make_spec(run, rationale)
        version = save_spec(db, ed.business_id, spec, f"edit · {label}", before=ed.before)
    return {"version": version, "changed": list(dict.fromkeys(ed.changed)), "note": ed.note, "stats": spec.stats}


# ---------------- options for the bottom sheet ----------------


def fact_fields(profile: BusinessProfile, section_type: str, lang: str, provenance: dict[str, list[str]] | None) -> list[dict[str, Any]]:
    wanted = list(SECTION_FACTS.get(section_type, []))
    for ps in (provenance or {}).values():
        for p in ps:
            root = p.split("[")[0]
            if root in FACT_LABELS and root not in wanted:
                wanted.append(root)
    out = []
    for p in wanted:
        value = paths.get_value(profile, p)
        if p == "hours.weekly" and value is not None:
            value = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
        elif p == "offerings":
            value = [o.model_dump(mode="json") for o in (value or [])]
        out.append({"path": p, "label": FACT_LABELS[p][lang if lang in ("en", "hi") else "en"],
                    "kind": FACT_KINDS.get(p, "text"), "value": value})
    return out


def section_options(business_id: str, ctx: AgentContext, section_id: str) -> dict[str, Any]:
    ed = open_editor(business_id, ctx)
    s = ed.section(section_id)
    movable = [x for x in ed.run.sections if x.type not in FIXED]
    idx = movable.index(s) if s in movable else -1
    images = ed.run.images
    choices = [{"asset_id": p.asset_id, "src": p.src, "origin": p.origin} for p in (images.by_asset.values() if images else [])]
    variants = list(SECTION_VARIANTS[s.type])
    if s.type == "hero" and not s.props.get("image"):
        variants = [v for v in variants if v != "full-bleed"]
    why = next((r for r in ed.rationale if r.section_id == s.id), None)
    return {
        "id": s.id, "type": s.type, "variant": s.variant, "variants": variants, "hidden": s.hidden,
        "copy": needs_copy(s.type), "styles": [*STYLES, *LANG_STYLES],
        "lang": s.overrides.get("lang") or ed.lang,
        "can_move_up": idx > 0, "can_move_down": 0 <= idx < len(movable) - 1, "can_hide": s.type != "hero",
        "image": ({"current": (s.props.get("image") or {}).get("asset_id"),
                   "position": (s.props.get("image") or {}).get("position") or "center", "choices": choices}
                  if s.type in IMAGE_SECTIONS else None),
        "facts": fact_fields(ed.profile, s.type, ed.lang, s.provenance),
        "because": why.because if why else None,
        "addable": addable(ed),
    }


# ---------------- undo / redo / restore ----------------


def history(biz: Business) -> dict[str, Any]:
    st = biz.editor_state or {}
    undo, redo = st.get("undo") or [], st.get("redo") or []
    return {"can_undo": bool(undo), "can_redo": bool(redo),
            "undo_label": undo[-1]["label"] if undo else None, "redo_label": redo[-1]["label"] if redo else None}


def _move(biz: Business, src: str, dst: str) -> dict[str, Any]:
    st = dict(biz.editor_state or {})
    stack = list(st.get(src) or [])
    if not stack:
        raise EditError("Nothing to undo." if src == "undo" else "Nothing to redo.")
    entry = stack.pop()
    st[src] = stack
    st[dst] = [*(st.get(dst) or []), {"spec": biz.current_spec_version, "profile": biz.current_profile_version,
                                      "label": entry["label"]}]
    biz.editor_state = st
    biz.current_spec_version = entry["spec"]
    biz.current_profile_version = entry["profile"]
    return entry


def undo(db: Any, biz: Business) -> dict[str, Any]:
    return _move(biz, "undo", "redo")


def redo(db: Any, biz: Business) -> dict[str, Any]:
    return _move(biz, "redo", "undo")


def restore(db: Any, biz: Business, version: int) -> int:
    row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == biz.id, SiteSpecVersion.version == version))
    if row is None:
        raise EditError("That version doesn't exist.")
    before = (biz.current_spec_version, biz.current_profile_version)
    spec = SiteSpec.model_validate(row.spec)
    biz.current_profile_version = row.profile_version  # the facts that version was built from
    return save_spec(db, biz.id, spec, f"restored v{version}", before=before)
