from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root, for `evals`

_tmp = Path(tempfile.mkdtemp(prefix="dukaan-test-"))
os.environ.update(
    {
        "MOCK_MODE": "true",
        "DATABASE_URL": f"sqlite:///{(_tmp / 'test.db').as_posix()}",
        "STORAGE_DIR": str(_tmp / "storage"),
        "RUN_WORKER": "false",
        "APP_SECRET": "test-secret",
        "API_URL": "http://testserver",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.migrate import upgrade  # noqa: E402
from app.security import rate_limiter  # noqa: E402

upgrade()


@pytest.fixture(autouse=True)
def _clean_db():
    yield
    from app.agents.runtime import flush_llm_calls

    flush_llm_calls()
    rate_limiter.reset()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client):
    def login(phone: str = "9876543210") -> dict[str, str]:
        client.post("/auth/otp/request", json={"phone": phone})
        token = client.post("/auth/otp/verify", json={"phone": phone, "code": "123456"}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    return login
