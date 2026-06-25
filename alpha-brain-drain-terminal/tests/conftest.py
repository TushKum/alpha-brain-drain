"""Pytest fixtures: an isolated, migrated SQLite DB + an async API client.

Each test gets a fresh database file under tmp_path, so tests are hermetic and
order-independent. The app's `get_session` dependency is overridden to use the
test database; nothing touches the real `brain_drain.db`.
"""

from __future__ import annotations

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import models  # noqa: F401  (register models)
from app.db.base import Base
from app.db.session import get_session
from app.main import app

API_KEY = "dev-key-please-change"  # matches the default in app/config.py


@pytest_asyncio.fixture
async def client(tmp_path):
    db_url = f"sqlite+aiosqlite:///{tmp_path}/test.db"
    engine = create_async_engine(db_url)

    @event.listens_for(engine.sync_engine, "connect")
    def _fk(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    TestSession = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

    async def _override_session():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_session] = _override_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()
    await engine.dispose()


def sample_import(ticker: str = "TESTCO") -> dict:
    """A minimal but realistic bulk-import payload."""
    return {
        "company": {
            "ticker": ticker,
            "name": "Test Co",
            "senior_headcount": 100,
            "projected_valuation_usd": 2_000_000_000,
        },
        "departures": [
            {
                "full_name": "Jane Doe",
                "title": "VP Engineering",
                "seniority": "VP",
                "department": "Engineering",
                "departure_date": "2026-06-01",
                "tenure_years": 4.2,
                "is_regretted": True,
                "destination": "Direct Competitor",
            }
        ],
        "reviews": [
            {
                "posted_date": "2026-05-01",
                "rating": 1,
                "job_title": "Engineer",
                "status": "former",
                "headline": "Burnout and restructuring everywhere",
                "pros": "none left",
                "cons": "Toxic leadership, constant layoffs, stagnant pay. Awful place.",
            }
        ],
        "monthly": [
            {"month_timestamp": f"2025-{m:02d}",
             "executive_departures": m // 3,
             "key_developer_attrition_rate": 0.03 + m * 0.016,
             "average_sentiment_score": 0.3 - m * 0.07}
            for m in range(1, 13)
        ],
    }
