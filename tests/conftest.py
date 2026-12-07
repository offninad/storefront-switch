import os
from datetime import datetime, timezone

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql://postgres@127.0.0.1:5433/storefront_switch_test")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from app import config, db  # noqa: E402  (env must be set first)

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
AFTER_SUB = datetime(2026, 12, 21, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def conn():
    """Fresh schema and seed for every test, against the real PostgreSQL test database."""
    with db.connect() as c:
        db.reset(c)
        yield c


@pytest.fixture
def client(conn):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@pytest.fixture
def balance(conn):
    return lambda: db.fetch_account(conn, config.ACCOUNT_ID)["balance_minor"]
