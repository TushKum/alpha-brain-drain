"""Analysis orchestration — reads persisted data and produces the read DTOs.

This is the DB-backed replacement for the old generate-on-the-fly entrypoints.
A ticker with no ingested data yields ``None`` (the route turns that into a 404)
— the engine no longer fabricates numbers for unknown companies.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.models import Departure
from app.models.schemas import (
    AnalysisResponse,
    ExecutiveDeparture,
    HistoricalAnalysisResponse,
    MonthlyDataPoint,
    SeniorityLevel,
)
from app.repositories import company_repo
from app.services import historical, scoring


def _departure_to_dto(d: Departure, days_ago: int) -> ExecutiveDeparture:
    # Tolerate free-text seniority in real data; fall back to DIRECTOR if it's
    # not one of our tiers so a single odd row never 500s the whole analysis.
    try:
        seniority = SeniorityLevel(d.seniority)
    except ValueError:
        seniority = SeniorityLevel.DIRECTOR
    return ExecutiveDeparture(
        full_name=d.full_name,
        title=d.title,
        seniority=seniority,
        department=d.department,
        departure_date=d.departure_date,
        days_ago=days_ago,
        tenure_years=d.tenure_years,
        is_regretted=d.is_regretted,
        destination=d.destination,
    )


async def analyze_company(
    session: AsyncSession, ticker: str, settings: Optional[Settings] = None
) -> Optional[AnalysisResponse]:
    """Compute the snapshot TVS for a company from its persisted data."""
    settings = settings or get_settings()
    company = await company_repo.get_company_with_snapshot(session, ticker)
    if company is None:
        return None

    now = datetime.now(timezone.utc)
    as_of = now.date()
    window = settings.attrition_window_days

    # Keep only departures inside the rolling window; compute days_ago vs. today.
    in_window: List[ExecutiveDeparture] = []
    for d in company.departures:
        days_ago = (as_of - d.departure_date).days
        if 0 <= days_ago <= window:
            in_window.append(_departure_to_dto(d, days_ago))
    in_window.sort(key=lambda x: x.days_ago)

    attrition = scoring.build_attrition_summary(company.senior_headcount, in_window, window)
    sentiment, severity = scoring.summarize_scored_reviews(company.reviews)
    score = scoring.compute_tvs(attrition, sentiment, severity, company.ticker, settings)

    return AnalysisResponse(
        company_ticker=company.ticker,
        analysis_timestamp=now,
        window_days=window,
        is_synthetic=company.is_synthetic,
        score=score,
        attrition=attrition,
        sentiment=sentiment,
    )


async def historical_analysis(
    session: AsyncSession, ticker: str
) -> Optional[HistoricalAnalysisResponse]:
    """Compute the 12-month trajectory + metrics from persisted monthly points."""
    company = await company_repo.get_company_with_monthly(session, ticker)
    if company is None or not company.monthly_points:
        return None

    points = sorted(company.monthly_points, key=lambda p: p.month_timestamp)
    history = [
        MonthlyDataPoint(
            month_timestamp=p.month_timestamp,
            executive_departures=p.executive_departures,
            key_developer_attrition_rate=p.key_developer_attrition_rate,
            average_sentiment_score=p.average_sentiment_score,
        )
        for p in points
    ]

    return HistoricalAnalysisResponse(
        company_ticker=company.ticker,
        generated_at=datetime.now(timezone.utc),
        is_synthetic=company.is_synthetic,
        period_start=history[0].month_timestamp,
        period_end=history[-1].month_timestamp,
        history=history,
        sentiment_velocity=historical.compute_sentiment_velocity(history),
        attrition_acceleration=historical.compute_attrition_acceleration(history),
        valuation_impact=historical.compute_valuation_impact(
            company.projected_valuation_usd, history
        ),
    )
