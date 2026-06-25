"""Ingestion orchestration — validate, NLP-score, and persist incoming data.

Reviews are scored by the NLP engine exactly once, here at write time, so the
read path never re-runs NLP. Each function commits its own unit of work.
"""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Company
from app.models.schemas import (
    CompanyCreate,
    CompanyImport,
    CompanyOut,
    DepartureIn,
    IngestResult,
    MonthlyPointIn,
    ReviewIn,
)
from app.repositories import company_repo
from app.services import nlp_engine


# --- Row mappers (DTO -> ORM kwargs) ---------------------------------------
def _departure_row(d: DepartureIn) -> dict:
    return dict(
        full_name=d.full_name,
        title=d.title,
        seniority=d.seniority.value,
        department=d.department,
        departure_date=d.departure_date,
        tenure_years=d.tenure_years,
        is_regretted=d.is_regretted,
        destination=d.destination,
    )


def _review_row(r: ReviewIn) -> dict:
    """Score the review text with the NLP engine, then map to ORM kwargs."""
    text = f"{r.headline}. {r.pros} {r.cons}"
    result = nlp_engine.score_text(text)
    return dict(
        external_id=r.external_id,
        posted_date=r.posted_date,
        rating=r.rating,
        job_title=r.job_title,
        status=r.status.value,
        headline=r.headline,
        pros=r.pros,
        cons=r.cons,
        sentiment_score=round(result.polarity, 4),
        distress_keywords=result.distress_keywords,
    )


def _monthly_row(m: MonthlyPointIn) -> dict:
    return dict(
        month_timestamp=m.month_timestamp,
        executive_departures=m.executive_departures,
        key_developer_attrition_rate=m.key_developer_attrition_rate,
        average_sentiment_score=m.average_sentiment_score,
    )


# --- Operations ------------------------------------------------------------
async def create_company(
    session: AsyncSession, data: CompanyCreate, *, is_synthetic: bool = False
) -> tuple[Company, bool]:
    company, created = await company_repo.upsert_company(session, data, is_synthetic=is_synthetic)
    await session.commit()
    return company, created


async def ingest_departures(
    session: AsyncSession, ticker: str, departures: List[DepartureIn]
) -> Optional[IngestResult]:
    company = await company_repo.get_company_basic(session, ticker)
    if company is None:
        return None
    n = await company_repo.add_departures(session, company, [_departure_row(d) for d in departures])
    await session.commit()
    return IngestResult(ticker=company.ticker, created=False, departures_ingested=n, message="departures ingested")


async def ingest_reviews(
    session: AsyncSession, ticker: str, reviews: List[ReviewIn]
) -> Optional[IngestResult]:
    company = await company_repo.get_company_basic(session, ticker)
    if company is None:
        return None
    n = await company_repo.add_reviews(session, company, [_review_row(r) for r in reviews])
    await session.commit()
    return IngestResult(ticker=company.ticker, created=False, reviews_ingested=n, message="reviews ingested + scored")


async def ingest_monthly(
    session: AsyncSession, ticker: str, points: List[MonthlyPointIn]
) -> Optional[IngestResult]:
    company = await company_repo.get_company_basic(session, ticker)
    if company is None:
        return None
    n = await company_repo.upsert_monthly_points(session, company, [_monthly_row(m) for m in points])
    await session.commit()
    return IngestResult(ticker=company.ticker, created=False, monthly_points_ingested=n, message="monthly points upserted")


async def import_company(
    session: AsyncSession, payload: CompanyImport, *, is_synthetic: bool = False
) -> IngestResult:
    """One-shot bulk import of a full company dataset."""
    company, created = await company_repo.upsert_company(
        session, payload.company, is_synthetic=is_synthetic
    )
    n_dep = await company_repo.add_departures(
        session, company, [_departure_row(d) for d in payload.departures]
    )
    n_rev = await company_repo.add_reviews(
        session, company, [_review_row(r) for r in payload.reviews]
    )
    n_mon = await company_repo.upsert_monthly_points(
        session, company, [_monthly_row(m) for m in payload.monthly]
    )
    await session.commit()
    return IngestResult(
        ticker=company.ticker,
        created=created,
        departures_ingested=n_dep,
        reviews_ingested=n_rev,
        monthly_points_ingested=n_mon,
        message="company imported",
    )


# --- Read helpers ----------------------------------------------------------
def _to_company_out(company: Company) -> CompanyOut:
    return CompanyOut(
        ticker=company.ticker,
        name=company.name,
        senior_headcount=company.senior_headcount,
        projected_valuation_usd=company.projected_valuation_usd,
        is_synthetic=company.is_synthetic,
        departures_count=len(company.departures),
        reviews_count=len(company.reviews),
        monthly_points_count=len(company.monthly_points),
    )


async def get_company(session: AsyncSession, ticker: str) -> Optional[CompanyOut]:
    company = await company_repo.get_company_full(session, ticker)
    return _to_company_out(company) if company is not None else None


async def list_companies(session: AsyncSession) -> List[CompanyOut]:
    rows = await company_repo.list_companies(session)
    return [
        CompanyOut(
            ticker=c.ticker,
            name=c.name,
            senior_headcount=c.senior_headcount,
            projected_valuation_usd=c.projected_valuation_usd,
            is_synthetic=c.is_synthetic,
            departures_count=dep,
            reviews_count=rev,
            monthly_points_count=mon,
        )
        for (c, dep, rev, mon) in rows
    ]


async def delete_company(session: AsyncSession, ticker: str) -> bool:
    ok = await company_repo.delete_company(session, ticker)
    await session.commit()
    return ok
