"""Build one Section from facts + (fact-checked) copy + owner overrides. Shared by the pipeline and the editor."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from app.schemas.sitespec import Section
from app.sitegen.facts import FactSheet
from app.sitegen.images import ImagePlan
from app.sitegen.props import BUILDERS, CopyBlock

IMAGE_SECTIONS = ("hero", "about_story")


def block_from(section: Section | None) -> CopyBlock:
    if section is None or not section.copy_block:
        return CopyBlock()
    b = section.copy_block
    return CopyBlock(fields=dict(b.get("fields", {})), provenance=dict(b.get("provenance", {})),
                     quote_ids=dict(b.get("quote_ids", {})), faq=list(b.get("faq", [])))


def apply_overrides(props: dict[str, Any], overrides: dict[str, Any], images: ImagePlan, fs: FactSheet) -> None:
    if "image_asset_id" in overrides:
        aid = overrides["image_asset_id"]
        if aid is None:
            props["image"] = None
        elif (p := images.by_asset.get(aid)) is not None:
            props["image"] = p.img(p.caption or fs.name)
    if props.get("image") and overrides.get("image_position"):
        props["image"]["position"] = overrides["image_position"]


def build_section(fs: FactSheet, section_type: str, variant: str, images: ImagePlan, block: CopyBlock, primary: str,
                  used_quote_ids: set[str], *, overrides: dict[str, Any] | None = None, hidden: bool = False) -> Section | None:
    overrides = dict(overrides or {})
    if overrides.get("lang") and overrides["lang"] != fs.lang:
        fs = FactSheet(fs.profile, lang=overrides["lang"], now=fs.now)
    props, prov, phs = BUILDERS[section_type](fs, variant, images=images, copy=block, primary=primary,
                                              used_quote_ids=used_quote_ids)
    if not props:
        return None
    apply_overrides(props, overrides, images, fs)
    has_copy = bool(block.fields or block.faq)
    return Section(id=section_type, type=section_type, variant=variant, props=props, provenance=prov,  # type: ignore[arg-type]
                   generated=has_copy, placeholders=phs, hidden=hidden,
                   copy_block=asdict(block) if has_copy else None, overrides=overrides)
