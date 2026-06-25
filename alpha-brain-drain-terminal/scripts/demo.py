"""End-to-end smoke test / demo for the Brain-Drain engine.

Run from the project root:
    python scripts/demo.py

It does two things:
  1. Drives the engine directly (Blocks 1–3) for a handful of tickers and prints
     a ranked TVS table — proving determinism and the scoring spread.
  2. Drives the HTTP surface (Block 4) via FastAPI's TestClient — proving the
     route, validation, and JSON envelope all work without a running server.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Make `app` importable when run as a loose script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.scoring import run_analysis  # noqa: E402

TICKERS = ["ACME", "NOVA", "HELIX", "ORION", "ZENITH", "VERTEX", "ATLAS", "QUARK"]


def demo_engine() -> None:
    print("\n=== ENGINE (Blocks 1–3): TVS ranked across sample tickers ===\n")
    rows = []
    for t in TICKERS:
        r = run_analysis(t)
        rows.append(r)

    rows.sort(key=lambda r: r.score.tvs, reverse=True)
    header = f"{'TICKER':<8}{'TVS':>7}  {'BAND':<10}{'ATTR':>6}{'SENT':>6}{'DIST':>6}{'ACCEL':>7}"
    print(header)
    print("-" * len(header))
    for r in rows:
        b = r.score.breakdown
        print(
            f"{r.company_ticker:<8}{r.score.tvs:>7.1f}  {r.score.risk_band.value:<10}"
            f"{b.attrition_subscore:>6.0f}{b.sentiment_subscore:>6.0f}"
            f"{b.distress_subscore:>6.0f}{b.acceleration_multiplier:>7.2f}"
        )

    # Determinism check: same ticker twice => identical score.
    a, b = run_analysis("ACME").score.tvs, run_analysis("ACME").score.tvs
    assert a == b, f"Non-deterministic! {a} != {b}"
    print(f"\n[ok] Determinism verified for ACME (TVS={a} on repeat).")

    # Spot-check one full payload's invariants.
    sample = run_analysis("HELIX")
    assert sample.sentiment.review_count == 500
    assert -1.0 <= sample.sentiment.average_sentiment <= 1.0
    assert 0.0 <= sample.score.tvs <= 100.0
    assert sample.attrition.window_days == 90
    print("[ok] Payload invariants hold (500 reviews, polarity & TVS in range).")


def demo_api() -> None:
    print("\n=== API (Block 4): exercising the HTTP surface ===\n")
    try:
        from fastapi.testclient import TestClient
    except Exception as exc:  # httpx missing, etc.
        print(f"[skip] TestClient unavailable ({exc}). Install httpx to test HTTP.")
        return

    from app.main import app

    client = TestClient(app)

    health = client.get("/api/v1/health")
    print("GET /api/v1/health ->", health.status_code, health.json())

    resp = client.get("/api/v1/analyze/ACME")
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    # Print a trimmed view of the full envelope.
    trimmed = {
        "company_ticker": payload["company_ticker"],
        "window_days": payload["window_days"],
        "seed": payload["seed"],
        "score": payload["score"],
        "attrition_summary": {
            k: payload["attrition"][k]
            for k in (
                "senior_headcount", "departures_in_window",
                "departures_last_30d", "annualized_attrition_rate",
                "regretted_share",
            )
        },
        "sentiment_summary": {
            k: payload["sentiment"][k]
            for k in (
                "review_count", "average_sentiment", "average_rating",
                "negative_share", "distress_mention_share",
                "top_distress_keywords",
            )
        },
        "first_departure": payload["attrition"]["departures"][0]
        if payload["attrition"]["departures"] else None,
    }
    print("\nGET /api/v1/analyze/ACME (trimmed) ->")
    print(json.dumps(trimmed, indent=2, default=str))

    # Validation: a bad ticker must 422.
    bad = client.get("/api/v1/analyze/THIS-IS-WAY-TOO-LONG")
    print("\nGET /api/v1/analyze/THIS-IS-WAY-TOO-LONG ->", bad.status_code,
          "(expected 422)")
    assert bad.status_code == 422
    print("\n[ok] API surface verified (health, analyze, validation).")


if __name__ == "__main__":
    demo_engine()
    demo_api()
    print("\nAll checks passed.\n")
