"""The generation pipeline as a custom ADK agent.

SitePipelineAgent (a BaseAgent) runs the steps in order and yields one ADK Event per step; the job handler
turns those events into SSE progress ("Planning your pages…"). LLM steps call their own LlmAgents
(SitePlanner, Copywriter, ClaimChecker, SEOAgent); DesignEngine and the fact sections are deterministic.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass, field
from typing import Any

from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import ConfigDict
from sqlalchemy import func, select

from app.agents.runtime import AgentContext
from app.db import session_scope
from app.design.engine import design_theme, hero_variant
from app.design.palette import contrast_violations
from app.models import Asset, Business, SiteSpecVersion
from app.profile.service import load_profile
from app.schemas.agent_io import SitePlan
from app.schemas.profile import BusinessProfile
from app.schemas.sitespec import Cta, Page, RationaleItem, Section, Seo, SiteSpec, SiteStats, Theme
from app.sitegen.assemble import build_section
from app.sitegen.copywriter import needs_copy, write_section
from app.sitegen.factcheck import check_sections, claim_review, generated_fields, strip_claims
from app.sitegen.facts import FactSheet, norm_text
from app.sitegen.images import ImagePlan, Photo, load_photos, plan_images, stock_hero
from app.sitegen.planner import plan_site
from app.sitegen.props import CopyBlock, action_for, action_form, pick_section_quote
from app.sitegen.seo import jsonld, write_seo

log = logging.getLogger("dukaan.sitegen")

STEPS: list[tuple[str, str]] = [
    ("plan", "Planning your pages…"),
    ("copy", "Writing in your words…"),
    ("check", "Checking every fact…"),
    ("design", "Picking your colors…"),
    ("seo", "Getting you found on Google…"),
    ("save", "Putting it all together…"),
]
QUOTE_FIELDS = (("hero", "headline"), ("hero", "subheadline"), ("about_story", "body"))


@dataclass
class PipelineRun:
    business_id: str
    ctx: AgentContext
    fs: FactSheet
    profile_version: int
    photos: list[Photo]
    logo_colors: list[str] = field(default_factory=list)
    family: str | None = None
    reason: str = "generated"
    images: ImagePlan | None = None
    plan: SitePlan | None = None
    copy: dict[str, CopyBlock] = field(default_factory=dict)
    styles: dict[str, str] = field(default_factory=dict)  # editor: section type -> copy style the owner picked
    sections: list[Section] = field(default_factory=list)
    theme: Theme | None = None
    seo: Seo | None = None
    stats: SiteStats = field(default_factory=SiteStats)
    started: float = field(default_factory=time.perf_counter)
    spec: SiteSpec | None = None
    version: int | None = None

    # ---- helpers ----
    def planned(self) -> list[Any]:
        assert self.plan is not None
        return [s for p in self.plan.pages for s in p.sections]

    def used_quote_ids(self) -> set[str]:
        ids = {q for b in self.copy.values() for q in b.quote_ids.values()}
        return ids

    def fs_for(self, section_type: str) -> FactSheet:
        """Sections the owner switched to the other language get a FactSheet in that language."""
        old = next((s for s in self.sections if s.type == section_type), None)
        lang = (old.overrides.get("lang") if old else None) or self.fs.lang
        return self.fs if lang == self.fs.lang else FactSheet(self.fs.profile, lang=lang, now=self.fs.now)

    def build(self, planned: Any) -> Section | None:
        assert self.images is not None and self.plan is not None
        block = self.copy.get(planned.type, CopyBlock())
        old = next((s for s in self.sections if s.type == planned.type), None)
        hidden = old.hidden if old else planned.type in (self.fs.profile.site_preferences.hidden_sections.value or [])
        variant = old.variant if old else planned.variant  # keeps the design step's / owner's choice
        return build_section(self.fs_for(planned.type), planned.type, variant, self.images, block,
                             self.plan.primary_cta, self.used_quote_ids(), hidden=hidden,
                             overrides=old.overrides if old else None)

    def rebuild(self, section_type: str) -> None:
        planned = next(p for p in self.planned() if p.type == section_type)
        new = self.build(planned)
        self.sections = [new if (s.type == section_type and new) else s for s in self.sections
                         if not (s.type == section_type and new is None)]


# ---------------- steps ----------------


async def step_plan(run: PipelineRun) -> None:
    run.images = plan_images(run.photos, run.fs.category)
    run.plan = await plan_site(run.fs, run.images, run.ctx)


async def step_copy(run: PipelineRun) -> None:
    fs, ctx = run.fs, run.ctx
    types_ = [p.type for p in run.planned()]
    reserved: set[str] = set()
    if "owner_quote" in types_ and len(fs.quotes) == 1:
        reserved = {fs.quotes[0].id}  # the single quote gets its own section; the hero uses other words
    if "hero" in types_:
        run.copy["hero"] = await write_section("hero", fs, ctx, reserved=reserved)
    used = run.used_quote_ids() | reserved
    if "owner_quote" in types_ and (q := pick_section_quote(fs, used)):
        used.add(q.id)
    rest = [t for t in types_ if needs_copy(t) and t != "hero"]
    blocks = await asyncio.gather(*(write_section(t, fs, ctx, reserved=used) for t in rest))
    run.copy.update(dict(zip(rest, blocks, strict=True)))
    run.sections = [s for p in run.planned() if (s := run.build(p)) is not None]


async def step_check(run: PipelineRun) -> None:
    await check_and_fix(run)


async def check_and_fix(run: PipelineRun, only: set[str] | None = None) -> None:
    """FactChecker over all sections (or only the edited ones): rewrite once, then remove what is still wrong."""
    ctx = run.ctx
    targets = [s for s in run.sections if only is None or s.type in only]
    problems = await _find_problems(run, targets)
    run.stats.caught_claims += sum(len(v) for v in problems.values())
    if problems:
        # one rewrite per affected section, told exactly what to avoid
        async def rewrite(t: str) -> None:
            block = run.copy.get(t)
            if block is None:
                return
            avoid = [{"key": k, "claim": c, "reason": r} for k, c, r in problems[t]]
            reserved = run.used_quote_ids() - set(block.quote_ids.values())
            run.copy[t] = await write_section(t, run.fs_for(t), ctx, reserved=reserved, avoid=avoid,
                                              previous=block.fields, style=run.styles.get(t))
            if t not in run.stats.rewritten_sections:
                run.stats.rewritten_sections.append(t)
            run.rebuild(t)

        await asyncio.gather(*(rewrite(t) for t in problems))
        remaining = await _find_problems(run, [s for s in run.sections if s.type in problems])
        for t, items in remaining.items():
            _remove_claims(run, t, items)
            run.rebuild(t)
    final = check_sections(run.sections, run.fs)
    run.stats.fabrications = len(final)
    if final:
        log.error("fact check left %d violations: %s", len(final), [v.as_dict() for v in final][:5])


async def _find_problems(run: PipelineRun, sections: list[Section]) -> dict[str, list[tuple[str, str, str]]]:
    """section type -> [(field key, claim, reason)] from deterministic checks and the LLM claim review."""
    out: dict[str, list[tuple[str, str, str]]] = {}
    for v in check_sections(sections, run.fs):
        reason = {"number": "number not in the business facts", "claim": "unsupported claim"}.get(v.kind, v.detail)
        out.setdefault(v.section_id, []).append((v.key, v.detail, reason))
    fields = {k: txt for k, (_, _, txt) in generated_fields(sections).items()}
    for flag in await claim_review(fields, run.fs, run.ctx):
        sid, _, key = flag.key.partition(".")
        out.setdefault(sid, []).append((key, flag.claim, flag.reason))
    return out


def _remove_claims(run: PipelineRun, section_type: str, items: list[tuple[str, str, str]]) -> None:
    block = run.copy.get(section_type)
    if block is None:
        return
    for key, claim, _ in items:
        run.stats.removed_claims.append(f"{section_type}.{key}: {claim}")
        if key.startswith("items."):  # FAQ draft: drop the whole question
            idx = int(key.split(".")[1])
            sec = next((s for s in run.sections if s.type == section_type), None)
            if sec is not None and idx < len(sec.props.get("items", [])):
                q = sec.props["items"][idx]["q"]
                block.faq = [d for d in block.faq if d["q"] != q]
            continue
        if key in block.fields:
            cleaned = strip_claims(block.fields[key], [claim])
            if cleaned == block.fields[key]:
                continue  # already removed with an earlier flag on the same sentence
            if cleaned:
                block.fields[key] = cleaned
                qid = block.quote_ids.get(key)
                if qid and norm_text(next((q.text for q in run.fs.quotes if q.id == qid), "")) not in norm_text(cleaned):
                    block.quote_ids.pop(key, None)
            else:
                block.fields.pop(key, None)
                block.quote_ids.pop(key, None)
                block.provenance.pop(key, None)


async def step_design(run: PipelineRun) -> None:
    assert run.images is not None
    run.theme = design_theme(run.fs.profile, run.fs.category, family=run.family, logo_colors=run.logo_colors)
    run.stats.contrast_violations = contrast_violations(run.theme.palette)
    for s in run.sections:
        if s.type == "hero":
            s.variant = hero_variant(run.theme.family, run.images.hero is not None)


async def step_seo(run: PipelineRun) -> None:
    assert run.images is not None
    copy = await write_seo(run.fs, run.ctx)
    og = None
    if run.images.hero is not None:
        og = run.images.hero.srcset.split(",")[-1].strip().split(" ")[0] or run.images.hero.src
    run.seo = Seo(title=copy.title, description=copy.description, jsonld=jsonld(run.fs, copy.description, og), og_image=og)


def uses_owner_words(run: PipelineRun, section_type: str) -> bool:
    return section_type == "owner_quote" or bool(run.copy.get(section_type, CopyBlock()).quote_ids)


async def step_save(run: PipelineRun) -> None:
    by_type = {p.type: p for p in run.planned()}
    rationale = [
        RationaleItem(section_id=s.id, because=by_type[s.type].because, profile_refs=by_type[s.type].profile_refs,
                      uses_owner_words=uses_owner_words(run, s.type))
        for s in run.sections if s.type in by_type
    ]
    run.stats.latency_ms = int((time.perf_counter() - run.started) * 1000)
    run.spec = make_spec(run, rationale)
    with session_scope() as db:
        run.version = save_spec(db, run.business_id, run.spec, run.reason)


def make_spec(run: PipelineRun, rationale: list[RationaleItem]) -> SiteSpec:
    """Final stats + the SiteSpec itself (shared by the pipeline and the editor)."""
    assert run.plan is not None and run.theme is not None and run.seo is not None and run.images is not None
    fs = run.fs
    # quote reuse: share of hero/about copy fields that contain a verbatim owner quote
    present = [(t, k) for t, k in QUOTE_FIELDS if run.copy.get(t) and k in run.copy[t].fields]
    reused = [(t, k) for t, k in present if k in run.copy[t].quote_ids]
    run.stats.quote_reuse_rate = round(len(reused) / len(present), 3) if present else 0.0
    types_ = {s.type for s in run.sections if not s.hidden}
    must = fs.blueprint.must_have_sections
    run.stats.must_have_coverage = round(sum(1 for m in must if m in types_) / len(must), 3) if must else 1.0
    run.stats.placeholders = sorted({p for s in run.sections for p in s.placeholders})
    run.stats.stock_images = sum(1 for p in [run.images.hero, run.images.about, *run.images.gallery] if p and p.origin == "stock")
    cta = action_for(run.plan.primary_cta, fs) or action_form(fs)
    return SiteSpec(
        business_id=run.business_id, business_name=fs.name, category=fs.category, theme=run.theme,
        language=fs.lang,  # type: ignore[arg-type]
        pages=[Page(slug="/", title=fs.name, sections=run.sections)], seo=run.seo,
        primary_cta=Cta(**{k: cta[k] for k in ("type", "label", "href")}), rationale=rationale, stats=run.stats,
        profile_version=run.profile_version,
    )


STEP_FNS: dict[str, Callable[[PipelineRun], Any]] = {
    "plan": step_plan, "copy": step_copy, "check": step_check, "design": step_design, "seo": step_seo, "save": step_save,
}


def save_spec(db: Any, business_id: str, spec: SiteSpec, reason: str,
              before: tuple[int | None, int] | None = None) -> int:
    """Store a new immutable SiteSpec version and make it current; the previous state goes on the undo stack."""
    biz = db.get(Business, business_id)
    prev = before or (biz.current_spec_version, biz.current_profile_version)
    version = (db.scalar(select(func.max(SiteSpecVersion.version)).where(SiteSpecVersion.business_id == business_id)) or 0) + 1
    db.add(SiteSpecVersion(business_id=business_id, version=version, profile_version=spec.profile_version,
                           spec=spec.model_dump(mode="json"), reason=reason[:200]))
    biz.current_spec_version = version
    if prev[0]:
        push_undo(biz, {"spec": prev[0], "profile": prev[1], "label": reason[:80]})
    return version


UNDO_LIMIT = 50


def push_undo(biz: Business, entry: dict[str, Any]) -> None:
    state = dict(biz.editor_state or {})
    state["undo"] = [*(state.get("undo") or []), entry][-UNDO_LIMIT:]
    state["redo"] = []
    biz.editor_state = state  # reassign so SQLAlchemy sees the JSON change


class SitePipelineAgent(BaseAgent):
    """Custom ADK orchestrator: one Event per pipeline step, sub-agents invoked inside the steps."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    pipeline: Any = None

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        for key, message in STEPS:
            yield Event(author=self.name, invocation_id=ctx.invocation_id,
                        custom_metadata={"step": key, "message": message})
            await STEP_FNS[key](self.pipeline)
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    content=types.Content(role="model", parts=[types.Part(text=f"spec v{self.pipeline.version}")]),
                    custom_metadata={"step": "done", "version": self.pipeline.version})


# ---------------- entry point ----------------


async def prepare(business_id: str, ctx: AgentContext, *, family: str | None = None, reason: str = "generated",
                  profile: BusinessProfile | None = None) -> PipelineRun:
    """Read everything the pipeline needs in one short transaction (LLM steps run with no open transaction)."""
    with session_scope() as db:
        biz = db.get(Business, business_id)
        if biz is None:
            raise ValueError("business not found")
        prof = profile or load_profile(db, biz)
        langs = prof.site_preferences.languages.value or ["en"]
        fs = FactSheet(prof, lang="hi" if langs[0] == "hi" else "en")
        photos = load_photos(db, prof)
        logo_colors: list[str] = []
        if prof.visual.logo_asset_id.value and (logo := db.get(Asset, prof.visual.logo_asset_id.value)):
            logo_colors = list(logo.dominant_colors or [])
        if not photos and (stock := await stock_hero(db, business_id, fs.category, ctx)):
            photos = [stock]
        return PipelineRun(business_id=business_id, ctx=ctx, fs=fs, profile_version=biz.current_profile_version,
                           photos=photos, logo_colors=logo_colors, family=family, reason=reason)


async def generate_site(business_id: str, ctx: AgentContext, *, progress: Callable[[str, str], None] | None = None,
                        family: str | None = None, reason: str = "generated") -> tuple[int, SiteSpec]:
    run = await prepare(business_id, ctx, family=family, reason=reason)
    agent = SitePipelineAgent(name="site_pipeline", description="Builds a SiteSpec from the business profile", pipeline=run)
    runner = InMemoryRunner(agent=agent, app_name="dukaan")
    session = await runner.session_service.create_session(app_name="dukaan", user_id=business_id)
    async for ev in runner.run_async(user_id=business_id, session_id=session.id,
                                     new_message=types.Content(role="user", parts=[types.Part(text="build the site")])):
        meta = ev.custom_metadata or {}
        if progress and meta.get("step") and meta["step"] != "done":
            progress(meta["step"], meta["message"])
    assert run.version is not None and run.spec is not None
    return run.version, run.spec
