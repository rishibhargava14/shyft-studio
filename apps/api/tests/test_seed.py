from app.db import session_scope
from app.models import Nudge
from app.seed import main


def test_seed_publishes_every_golden_business(client):
    rows = main()
    assert len(rows) == 6
    for r in rows:
        slug = r["url"].rsplit("/", 1)[-1]
        site = client.get(f"/public/sites/{slug}")
        assert site.status_code == 200, r
        assert site.json()["spec"]["stats"]["fabrications"] == 0
    with session_scope() as db:  # the demo has suggestions right away (e.g. new Google reviews for the bakery)
        assert db.query(Nudge).filter(Nudge.category == "reviews").count() >= 1
    assert main() == []  # idempotent
