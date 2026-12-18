from __future__ import annotations

import pytest
from evals.driver import run_golden, scripted_value

from app.agents.interview_agents import quote_problems, valid_quotes
from app.fixtures import golden
from app.interview import engine
from app.interview.engine import InterviewState, Turn, score, select_next_question
from app.profile import paths
from app.schemas.profile import BusinessProfile, Quote


def _profile(category="bakery_cafe", **values) -> BusinessProfile:
    p = BusinessProfile()
    paths.set_field(p, "identity.category", category, "answer", 1.0)
    for path, v in values.items():
        paths.set_field(p, path.replace("__", "."), v, "answer", 1.0)
    return p


def _full_required(category="bakery_cafe") -> BusinessProfile:
    return _profile(
        category,
        identity__name="X", location__address="1 Road", contact__phone="+91 90000 00000",
        hours__weekly={"mon": [{"open": "09:00", "close": "18:00"}]},
        offerings=[{"name": "Cake", "price": {"type": "exact", "amount": 100}}], primary_goal="calls",
        site_preferences__languages=["en"],
        **({"proof__certifications": ["BDS"]} if category == "clinic" else {}),
        **({"location__service_area": ["HSR"]} if category == "home_services" else {}),
        **({"audience__description": "Students"} if category == "tutor_coaching" else {}),
    )


# ---------------- scoring ----------------

def test_score_is_importance_times_missing_confidence():
    bank = engine.question_bank()
    p = _profile()
    assert score(bank["goal"], p, [], InterviewState()) == 5.0
    paths.set_field(p, "primary_goal", "calls", "lookup", 0.6)
    assert score(bank["goal"], p, [], InterviewState()) == pytest.approx(2.0)
    paths.set_field(p, "primary_goal", "calls", "answer", 1.0)
    assert score(bank["goal"], p, [], InterviewState()) == 0.0


def test_skip_penalises_similar_questions():
    bank = engine.question_bank()
    p = _profile()
    no_skip = score(bank["story_origin"], p, [], InterviewState())
    with_skip = score(bank["story_origin"], p, [Turn("story_customer", "skipped")], InterviewState())
    assert with_skip == no_skip - engine.SKIP_PENALTY


def test_session_targets_and_applies_to():
    bank = engine.question_bank()
    p = _profile("home_services")
    assert engine.applies(bank["service_area"], p, InterviewState())
    assert not engine.applies(bank["address"], p, InterviewState())
    assert not engine.applies(bank["look_pick_2"], p, InterviewState())  # depends on look_1
    st = InterviewState(signals={"look_1": "warm-artisan"})
    assert engine.applies(bank["look_pick_2"], p, st)
    assert score(bank["look_pick"], p, [], st) == 0.0


def test_photo_question_depends_on_missing_tag():
    bank = engine.question_bank()
    p = _profile()
    assert engine.applies(bank["photo_product"], p, InterviewState())
    paths.set_field(p, "visual.photos", [{"asset_id": "a1", "tags": ["product"]}], "answer", 1.0)
    assert not engine.applies(bank["photo_product"], p, InterviewState())


def test_selection_prefers_missing_required_fields():
    p = _profile()
    q = select_next_question(p, [], InterviewState())
    assert q is not None and q.id in ("goal", "phone", "offerings")


def test_stop_when_required_quote_and_taste_present():
    p = _full_required()
    st = InterviewState()
    assert not engine.is_done(p, [], st)  # no quote, no taste yet
    paths.set_field(p, "story.owner_quotes", [Quote(text="fresh every morning", source_id="t1")], "voice_note", 1.0)
    assert not engine.is_done(p, [], st)
    st.signals["look_1"] = "warm-artisan"
    assert engine.is_done(p, [], st)
    assert select_next_question(p, [], st) is None


def test_stop_after_14_questions():
    p = _profile()
    hist = [Turn(f"q{i}", "answered") for i in range(14)]
    assert engine.is_done(p, hist, InterviewState())
    hist_with_confirms = [Turn(f"q{i}", "answered") for i in range(13)] + [Turn("confirm", "answered")]
    assert not engine.is_done(p, hist_with_confirms, InterviewState())


def test_skipped_required_fields_do_not_block_stopping():
    p = _full_required()
    paths.set_field(p, "contact.phone", None, "answer", 0.0)
    st = InterviewState(signals={"look_1": "clean-modern"})
    paths.set_field(p, "story.owner_quotes", [Quote(text="we never rush", source_id="t")], "voice_note", 1.0)
    assert not engine.is_done(p, [], st)
    assert engine.is_done(p, [Turn("phone", "skipped")], st)


@pytest.mark.parametrize("category", ["bakery_cafe", "salon_spa", "home_services", "clinic", "tutor_coaching"])
def test_required_fields_satisfied_per_category(category):
    ok, missing = engine.required_satisfied(_full_required(category), [])
    assert ok, missing


# ---------------- verbatim quotes ----------------

def test_quotes_must_be_exact_substrings():
    t = "We still bake everything fresh every morning, nothing from yesterday goes on the shelf."
    assert quote_problems(t, ["bake everything fresh every morning"]) == []
    assert quote_problems(t, ["we bake fresh every morning"])  # paraphrase rejected
    long = " ".join(["word"] * 21)
    assert quote_problems(long, [long])  # > 20 words
    assert valid_quotes(t, ["bake  everything fresh", "made up line"]) == ["bake everything fresh"]


# ---------------- end to end through the API ----------------

@pytest.mark.parametrize("gid", ["sharmas_bakery", "quickfix_plumbing", "chai_adda", "mehta_dental"])
def test_golden_interview_completes_within_14_questions(client, auth, gid):
    g = golden()[gid]
    h = auth(g["owner_phone"])
    out = run_golden(client, g, h)
    asked = [q for q in out["asked"] if q != "confirm"]
    assert out["final"]["done"], out
    assert len(asked) <= 14, asked
    if len(asked) > 3:
        assert "confirm" in out["asked"], "confirm cards are shown every 3-4 answers"
    prof = client.get(f"/businesses/{out['business_id']}/profile", headers=h).json()["profile"]
    transcript_text = " ".join(g["voice_transcripts"].values())
    quotes = [q["text"] for q in prof["story"]["owner_quotes"]["value"]]
    assert quotes and all(q in " ".join(transcript_text.split()) for q in quotes)
    assert prof["visual"]["theme_family_pref"]["value"] or prof["identity"]["tagline"]["value"]
    assert prof["primary_goal"]["value"] == g["interview"]["goal"]


def test_interview_resume_and_language(client, auth):
    g = golden()["glow_salon"]
    h = auth(g["owner_phone"])
    biz = client.post("/businesses", headers=h, json=g["query"]).json()["business"]["id"]
    first = client.post(f"/businesses/{biz}/interview", headers=h, json={}).json()
    again = client.post(f"/businesses/{biz}/interview", headers=h, json={}).json()
    assert first["question"]["question_id"] == again["question"]["question_id"]
    hi = client.post(f"/businesses/{biz}/interview/language", headers=h, json={"language": "hi"}).json()["question"]
    assert hi["language"] == "hi" and any("ऀ" <= ch <= "ॿ" for ch in hi["title"] + hi["progress_text"])
    r = client.post("/interview/resume", json={"session_id": hi["session_id"], "token": first["resume_token"]})
    assert r.status_code == 200 and r.json()["business_id"] == biz
    assert client.post("/interview/resume", json={"session_id": hi["session_id"], "token": "nope"}).status_code == 404
    # answering a stale question id is refused without corrupting state
    r = client.post(f"/businesses/{biz}/interview/answer", headers=h, json={"question_id": "nope", "value": 1})
    assert r.status_code == 422


def test_confirm_card_fix_reasks_question(client, auth):
    g = golden()["bright_minds"]
    h = auth(g["owner_phone"])
    biz = client.post("/businesses", headers=h, json=g["query"]).json()["business"]["id"]
    base = f"/businesses/{biz}"
    q = client.post(f"{base}/interview", headers=h, json={}).json()["question"]
    answered = []
    for _ in range(10):
        if q["question_id"] == "confirm" or q["done"]:
            break
        body = scripted_value(q, g["interview"], client, base, h, g["id"])
        if body.get("status") != "skipped":
            answered.append(q["question_id"])
        q = client.post(f"{base}/interview/answer", headers=h, json=body).json()["question"]
    assert q["question_id"] == "confirm" and len(q["summary_points"]) >= 3
    q2 = client.post(f"{base}/interview/answer", headers=h, json={"question_id": "confirm", "value": {"fix": 0}}).json()
    assert q2["question"]["question_id"] in answered
