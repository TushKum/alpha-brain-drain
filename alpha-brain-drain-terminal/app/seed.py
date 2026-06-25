"""Seed the database with synthetic, clearly-fictional DEMO companies.

This is the ONLY place the synthetic generators are used. Every record is
flagged ``is_synthetic=True``. The roster deliberately spans the full health
spectrum — robust companies AND companies in crisis — so the tool can be shown
discriminating between them (a predictor that only ever predicts decline is
worthless). Tickers/names are obviously fictional to avoid implying real issuers.

    python -m app.seed                 # seed the demo roster
    python -m app.seed MERI NRTH       # seed specific tickers from the roster

Creates tables if missing (idempotent), so it doubles as a dev bootstrap step.
"""

from __future__ import annotations

import asyncio
import random
import sys
from datetime import date

from app.config import get_settings
from app.db import models  # noqa: F401  (register models on Base)
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
from app.models.schemas import (
    CompanyCreate,
    CompanyImport,
    DepartureIn,
    MonthlyPointIn,
    ReviewIn,
)
from app.repositories import company_repo
from app.services import data_generator, historical
from app.services.data_generator import _ticker_seed
from app.services.ingest_service import import_company

# (ticker, full name, health latent 0=robust … 1=severe risk)
DEMO_ROSTER = [
    ("NRTH", "Northwind Logistics", 0.10),
    ("KETO", "Keystone Materials", 0.22),
    ("CEDR", "Cedar Park Foods", 0.34),
    ("AXIM", "Axiom Retail Group", 0.46),
    ("HLOS", "Helios Components", 0.60),
    ("VANTA", "Vantage Systems", 0.74),
    ("ORID", "Orion Dynamics", 0.84),
    ("MERI", "Meridian Health", 0.92),
]


async def _create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def _projected_valuation(ticker: str, headcount: int) -> float:
    """Odd-figure enterprise value, correlated with headcount (no round $10M tells)."""
    rng = random.Random(_ticker_seed(ticker) ^ 0x5A1E)
    raw = headcount * rng.uniform(5.5e6, 13.0e6)
    return round(raw / 1e5) * 1e5  # nearest $100k → believable odd figures


def _build_payload(ticker: str, name: str, health: float) -> CompanyImport:
    settings = get_settings()
    as_of = date.today()

    headcount, departures = data_generator.generate_executive_departures(
        ticker, settings.attrition_window_days, as_of=as_of, health=health
    )
    reviews = data_generator.generate_glassdoor_reviews(
        ticker, settings.seed_review_count, as_of=as_of, health=health
    )
    months = historical.generate_history(ticker, health=health)
    projected = _projected_valuation(ticker, headcount)

    return CompanyImport(
        company=CompanyCreate(
            ticker=ticker, name=name, senior_headcount=headcount,
            projected_valuation_usd=projected,
        ),
        departures=[
            DepartureIn(
                full_name=d.full_name, title=d.title, seniority=d.seniority,
                department=d.department, departure_date=d.departure_date,
                tenure_years=d.tenure_years, is_regretted=d.is_regretted,
                destination=d.destination,
            )
            for d in departures
        ],
        reviews=[
            ReviewIn(
                external_id=r.review_id, posted_date=r.posted_date, rating=r.rating,
                job_title=r.job_title, status=r.status, headline=r.headline,
                pros=r.pros, cons=r.cons,
            )
            for r in reviews
        ],
        monthly=[
            MonthlyPointIn(
                month_timestamp=p.month_timestamp,
                executive_departures=p.executive_departures,
                key_developer_attrition_rate=p.key_developer_attrition_rate,
                average_sentiment_score=p.average_sentiment_score,
            )
            for p in months
        ],
    )


async def seed(selected: list[str] | None) -> None:
    await _create_tables()
    roster = DEMO_ROSTER
    if selected:
        want = {s.strip().upper() for s in selected}
        roster = [r for r in DEMO_ROSTER if r[0] in want]

    async with AsyncSessionLocal() as session:
        for ticker, name, health in roster:
            await company_repo.delete_company(session, ticker)  # clean re-seed
            await session.commit()
            result = await import_company(
                session, _build_payload(ticker, name, health), is_synthetic=True
            )
            print(
                f"  {result.ticker:<6} h={health:<4} "
                f"{result.departures_ingested:>3} departures · "
                f"{result.reviews_ingested:>3} reviews · "
                f"{result.monthly_points_ingested:>2} months  ({name})"
            )
    await engine.dispose()


def main() -> None:
    selected = sys.argv[1:] or None
    print("Seeding synthetic demo companies across the health spectrum…")
    asyncio.run(seed(selected))
    print("Done.")


if __name__ == "__main__":
    main()
