"""Golden-business evaluation (§13): `pnpm eval` or `python -m evals.run [--only id,id] [--dump DIR]`.

Runs discovery → interview → generation for every business in evals/businesses through the real API (in
process, fresh temporary database) and writes evals/report.md. Uses MOCK_MODE from the environment, so the same
command evaluates real models when keys are configured. Exits non-zero if an acceptance criterion fails.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "api"))

_tmp = Path(tempfile.mkdtemp(prefix="dukaan-eval-"))
os.environ.update({
    "DATABASE_URL": f"sqlite:///{(_tmp / 'eval.db').as_posix()}",
    "STORAGE_DIR": str(_tmp / "storage"),
    "RUN_WORKER": "false",
    "API_URL": "http://localhost:8000",
})
os.environ.setdefault("APP_SECRET", "eval-secret")

from fastapi.testclient import TestClient  # noqa: E402

from app.agents.runtime import flush_llm_calls  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.design.themes import contrast  # noqa: E402
from app.fixtures import golden  # noqa: E402
from app.migrate import upgrade  # noqa: E402
from app.services.jobs import run_pending  # noqa: E402
from evals.driver import run_golden  # noqa: E402

REPORT = ROOT / "evals" / "report.md"


def evaluate(client: TestClient, g: dict[str, Any]) -> dict[str, Any]:
    client.post("/auth/otp/request", json={"phone": g["owner_phone"]})
    token = client.post("/auth/otp/verify", json={"phone": g["owner_phone"], "code": "123456"}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    t0 = time.perf_counter()
    run = run_golden(client, g, h)
    interview_s = time.perf_counter() - t0
    biz = run["business_id"]
    t1 = time.perf_counter()
    job_id = client.post(f"/businesses/{biz}/generate", headers=h).json()["job_id"]
    asyncio.run(run_pending())
    gen_s = time.perf_counter() - t1
    job = client.get(f"/jobs/{job_id}", headers=h).json()
    if job["status"] != "done":
        return {"id": g["id"], "error": job.get("error") or job["status"]}
    spec = client.get(f"/businesses/{biz}/site", headers=h).json()["spec"]
    sections = spec["pages"][0]["sections"]
    types = [s["type"] for s in sections if not s.get("hidden")]
    musts = list(dict.fromkeys(spec_blueprint_musts(spec) + g.get("must_haves_extra", [])))
    missing = [m for m in musts if m not in types]
    pal = spec["theme"]["palette"]
    hero = sections[0]["props"]
    about = next((s["props"] for s in sections if s["type"] == "about_story"), {})
    return {
        "id": g["id"], "name": spec["business_name"], "category": spec["category"], "language": spec["language"],
        "questions": len([q for q in run["asked"] if q != "confirm"]),
        "fabrications": spec["stats"]["fabrications"],
        "caught": spec["stats"]["caught_claims"], "removed": spec["stats"]["removed_claims"],
        "must_have_coverage": round((len(musts) - len(missing)) / len(musts), 3) if musts else 1.0,
        "missing": missing,
        "has_voice": bool(g.get("voice_transcripts")),
        "quote_reuse": spec["stats"]["quote_reuse_rate"],
        "contrast_violations": spec["stats"]["contrast_violations"],
        "min_contrast": round(min(contrast(pal[a], pal[b]) for a, b in (("text", "bg"), ("on_primary", "primary"),
                                                                         ("primary_text", "bg"), ("muted", "bg"))), 2),
        "placeholders": spec["stats"]["placeholders"],
        "stock_images": spec["stats"]["stock_images"],
        "theme": spec["theme"]["family"], "sections": types,
        "headline": hero.get("headline"), "subheadline": hero.get("subheadline"),
        "about": about.get("body") if isinstance(about.get("body"), str) else None,
        "seo_title": spec["seo"]["title"], "cta": spec["primary_cta"]["label"],
        "interview_s": round(interview_s, 2), "generation_s": round(gen_s, 2),
        "spec": spec,
    }


def spec_blueprint_musts(spec: dict[str, Any]) -> list[str]:
    from app.blueprints.loader import blueprint_for

    return list(blueprint_for(spec["category"]).must_have_sections)


def report(results: list[dict[str, Any]], mock: bool) -> tuple[str, bool]:
    ok_rows = [r for r in results if "error" not in r]
    checks = {
        "0 fabrications across all golden businesses": all(r["fabrications"] == 0 for r in ok_rows),
        "must-have coverage 100%": all(r["must_have_coverage"] == 1.0 for r in ok_rows),
        "quote reuse > 0 for every business with a voice note": all(r["quote_reuse"] > 0 for r in ok_rows if r["has_voice"]),
        "no contrast (WCAG AA) violations": all(not r["contrast_violations"] for r in ok_rows),
        "every business generated": len(ok_rows) == len(results),
    }
    passed = all(checks.values())
    s = get_settings()
    lines = [
        "# Golden-business evaluation",
        "",
        f"Generated {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} by `pnpm eval` · "
        f"{'MOCK_MODE (deterministic agents, no API keys)' if mock else f'real models (LLM_PROVIDER={s.llm_provider})'}.",
        "",
        "## Acceptance criteria",
        "",
        *[f"- {'✅' if v else '❌'} {k}" for k, v in checks.items()],
        "",
        "## Summary",
        "",
        "| Business | Lang | Questions | Fabrications | Caught → removed | Must-haves | Quote reuse | Min contrast | Theme | Placeholders | Generation |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if "error" in r:
            lines.append(f"| {r['id']} | – | – | – | – | – | – | – | – | – | ❌ {r['error'][:60]} |")
            continue
        lines.append(
            f"| {r['name']} | {r['language']} | {r['questions']} | {r['fabrications']} | {r['caught']} → {len(r['removed'])} | "
            f"{r['must_have_coverage']:.0%} | {r['quote_reuse']:.0%} | {r['min_contrast']} | {r['theme']} | "
            f"{', '.join(r['placeholders']) or '–'} | {r['generation_s']} s |")
    lines += ["", "Quote reuse = share of hero/about copy fields that contain a verbatim owner quote. Min contrast = lowest "
              "ratio among the main text/background pairs (AA needs 4.5).", "", "## Per business", ""]
    for r in ok_rows:
        lines += [
            f"### {r['name']} ({r['category']})", "",
            f"- **Headline:** {r['headline']}",
            f"- **Subheadline:** {r['subheadline'] or '–'}",
            f"- **About:** {r['about'] or '–'}",
            f"- **Primary button:** {r['cta']} · **SEO title:** {r['seo_title']}",
            f"- **Sections:** {' → '.join(r['sections'])}",
            f"- **Removed claims:** {'; '.join(r['removed']) or 'none'} · **Stock images:** {r['stock_images']}",
            "",
        ]
    return "\n".join(lines), passed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated golden ids")
    ap.add_argument("--dump", help="directory to write each generated SiteSpec as JSON")
    args = ap.parse_args()
    upgrade()
    goldens = golden()
    ids = args.only.split(",") if args.only else sorted(goldens)
    from app.main import app

    results = []
    with TestClient(app) as client:
        for gid in ids:
            print(f"… {gid}", flush=True)
            results.append(evaluate(client, goldens[gid]))
    flush_llm_calls()
    if args.dump:
        out = Path(args.dump)
        out.mkdir(parents=True, exist_ok=True)
        for r in results:
            if "spec" in r:
                (out / f"{r['id']}.json").write_text(json.dumps(r["spec"], ensure_ascii=False, indent=1), encoding="utf-8")
    md, passed = report(results, get_settings().ai_is_mock)
    if not args.only:
        REPORT.write_text(md + "\n", encoding="utf-8")
    print(md)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
