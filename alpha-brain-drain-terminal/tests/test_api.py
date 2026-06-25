"""End-to-end API tests for the production backend.

Covers the contract that matters: health, 404-for-unknown (no fabrication),
auth on writes, ingest → analyze round-trip, historical, and delete.
"""

from __future__ import annotations

from tests.conftest import API_KEY, sample_import

AUTH = {"X-API-Key": API_KEY}


async def test_health(client):
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


async def test_unknown_ticker_returns_404_not_fabricated(client):
    r = await client.get("/api/v1/analyze/ZZZZ")
    assert r.status_code == 404
    assert "No data found" in r.json()["detail"]


async def test_write_requires_api_key(client):
    payload = sample_import()
    # No key → rejected.
    r = await client.post("/api/v1/import", json=payload)
    assert r.status_code == 401
    # Bad key → rejected.
    r = await client.post("/api/v1/import", json=payload, headers={"X-API-Key": "nope"})
    assert r.status_code == 401


async def test_import_then_analyze_roundtrip(client):
    payload = sample_import("ACME")
    r = await client.post("/api/v1/import", json=payload, headers=AUTH)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["created"] is True
    assert body["reviews_ingested"] == 1
    assert body["monthly_points_ingested"] == 12

    r = await client.get("/api/v1/analyze/ACME")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["company_ticker"] == "ACME"
    assert data["is_synthetic"] is False  # real ingested data, not seeded
    assert data["sentiment"]["review_count"] == 1
    # NLP scored the review at ingest and surfaced the distress vocabulary.
    assert "burnout" in data["sentiment"]["top_distress_keywords"]
    assert 0.0 <= data["score"]["tvs"] <= 100.0


async def test_historical_after_import(client):
    await client.post("/api/v1/import", json=sample_import("NOVA"), headers=AUTH)
    r = await client.get("/api/v1/historical/NOVA")
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data["history"]) == 12
    # Our sample declines through the year → deteriorating sentiment velocity.
    assert data["sentiment_velocity"]["trend"] == "deteriorating"
    assert data["valuation_impact"]["projected_valuation_usd"] == 2_000_000_000


async def test_validation_rejects_bad_ticker(client):
    r = await client.get("/api/v1/analyze/THIS-IS-TOO-LONG")
    assert r.status_code == 422


async def test_delete_company(client):
    await client.post("/api/v1/import", json=sample_import("DELME"), headers=AUTH)
    r = await client.delete("/api/v1/companies/DELME", headers=AUTH)
    assert r.status_code == 200
    assert r.json()["deleted"] is True
    # Gone now → 404.
    r = await client.get("/api/v1/analyze/DELME")
    assert r.status_code == 404
