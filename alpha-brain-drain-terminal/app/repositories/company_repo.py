"""Company repository — the only module that talks to the ORM directly.

Services depend on these functions, never on SQLAlchemy sessions/queries spread
through business logic. Keeps the data-access surface small and swappable.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Company, Departure, MonthlyPoint, Review
from app.models.schemas import CompanyCreate


# --- Lookups ---------------------------------------------------------------
async def get_company_basic(session: AsyncSession, ticker: str) -> Optional[Company]:
    res = await session.execute(select(Company).where(Company.ticker == ticker.upper()))
    return res.scalar_one_or_none()


async def get_company_with_snapshot(session: AsyncSession, ticker: str) -> Optional[Company]:
    """Company eager-loaded with reviews + departures (for /analyze)."""
    res = await session.execute(
        select(Company)
        .where(Company.ticker == ticker.upper())
        .options(selectinload(Company.reviews), selectinload(Company.departures))
    )
    return res.scalar_one_or_none()


async def get_company_with_monthly(session: AsyncSession, ticker: str) -> Optional[Company]:
    """Company eager-loaded with its monthly time-series (for /historical)."""
    res = await session.execute(
        select(Company)
        .where(Company.ticker == ticker.upper())
        .options(selectinload(Company.monthly_points))
    )
    return res.scalar_one_or_none()


async def get_company_full(session: AsyncSession, ticker: str) -> Optional[Company]:
    """Company eager-loaded with all child collections (for a detail view)."""
    res = await session.execute(
        select(Company)
        .where(Company.ticker == ticker.upper())
        .options(
            selectinload(Company.reviews),
            selectinload(Company.departures),
            selectinload(Company.monthly_points),
        )
    )
    return res.scalar_one_or_none()


async def list_companies(session: AsyncSession) -> List[Tuple[Company, int, int, int]]:
    """All companies with (departures, reviews, monthly) counts."""
    res = await session.execute(select(Company).order_by(Company.ticker))
    companies = list(res.scalars().all())
    out: List[Tuple[Company, int, int, int]] = []
    for c in companies:
        dep = await session.scalar(select(func.count(Departure.id)).where(Departure.company_id == c.id))
        rev = await session.scalar(select(func.count(Review.id)).where(Review.company_id == c.id))
        mon = await session.scalar(select(func.count(MonthlyPoint.id)).where(MonthlyPoint.company_id == c.id))
        out.append((c, dep or 0, rev or 0, mon or 0))
    return out


# --- Writes ----------------------------------------------------------------
async def upsert_company(
    session: AsyncSession, data: CompanyCreate, *, is_synthetic: bool = False
) -> Tuple[Company, bool]:
    """Create the company, or update its mutable fields if it already exists."""
    company = await get_company_basic(session, data.ticker)
    created = company is None
    if company is None:
        company = Company(ticker=data.ticker.upper())
        session.add(company)
    company.name = data.name or company.name or data.ticker.upper()
    company.senior_headcount = data.senior_headcount
    company.projected_valuation_usd = data.projected_valuation_usd
    company.is_synthetic = is_synthetic
    await session.flush()
    return company, created


async def add_departures(session: AsyncSession, company: Company, rows: List[dict]) -> int:
    for r in rows:
        session.add(Departure(company_id=company.id, **r))
    await session.flush()
    return len(rows)


async def add_reviews(session: AsyncSession, company: Company, rows: List[dict]) -> int:
    for r in rows:
        session.add(Review(company_id=company.id, **r))
    await session.flush()
    return len(rows)


async def upsert_monthly_points(session: AsyncSession, company: Company, rows: List[dict]) -> int:
    """Insert monthly points, overwriting any existing point for the same month."""
    existing = await session.execute(
        select(MonthlyPoint).where(MonthlyPoint.company_id == company.id)
    )
    by_month = {mp.month_timestamp: mp for mp in existing.scalars().all()}
    for r in rows:
        stamp = r["month_timestamp"]
        if stamp in by_month:
            mp = by_month[stamp]
            mp.executive_departures = r["executive_departures"]
            mp.key_developer_attrition_rate = r["key_developer_attrition_rate"]
            mp.average_sentiment_score = r["average_sentiment_score"]
        else:
            session.add(MonthlyPoint(company_id=company.id, **r))
    await session.flush()
    return len(rows)


async def delete_company(session: AsyncSession, ticker: str) -> bool:
    res = await session.execute(delete(Company).where(Company.ticker == ticker.upper()))
    return res.rowcount > 0
