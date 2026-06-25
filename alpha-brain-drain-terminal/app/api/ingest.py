"""Write API — company registration + data ingestion.

All mutating endpoints require a valid `X-API-Key` (see app/api/deps.py). Reads
(list / get) are public. Reviews are NLP-scored on the way in.

    POST   /api/v1/companies                       register / upsert a company
    GET    /api/v1/companies                        list companies (+ counts)
    GET    /api/v1/companies/{ticker}               company detail
    DELETE /api/v1/companies/{ticker}               delete a company (+ children)
    POST   /api/v1/companies/{ticker}/departures    ingest executive departures
    POST   /api/v1/companies/{ticker}/reviews       ingest reviews (scored)
    POST   /api/v1/companies/{ticker}/monthly       ingest monthly time-series
    POST   /api/v1/import                           one-shot bulk import
"""

from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, HTTPException, Path, status

from app.api.deps import ApiKeyDep, SessionDep
from app.models.schemas import (
    CompanyCreate,
    CompanyImport,
    CompanyOut,
    DepartureIn,
    IngestResult,
    MonthlyPointIn,
    ReviewIn,
)
from app.services import ingest_service

router = APIRouter(tags=["ingestion"])


def _company_not_found(ticker: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Company '{ticker.upper()}' not found. Create it first via POST /api/v1/companies.",
    )


@router.post("/companies", response_model=IngestResult, status_code=status.HTTP_201_CREATED,
             summary="Register or update a target company")
async def create_company(data: CompanyCreate, session: SessionDep, _key: ApiKeyDep) -> IngestResult:
    company, created = await ingest_service.create_company(session, data)
    return IngestResult(
        ticker=company.ticker,
        created=created,
        message="company created" if created else "company updated",
    )


@router.get("/companies", response_model=List[CompanyOut], summary="List companies")
async def list_companies(session: SessionDep) -> List[CompanyOut]:
    return await ingest_service.list_companies(session)


@router.get("/companies/{ticker}", response_model=CompanyOut, summary="Company detail + counts")
async def get_company(ticker: Annotated[str, Path()], session: SessionDep) -> CompanyOut:
    out = await ingest_service.get_company(session, ticker)
    if out is None:
        raise _company_not_found(ticker)
    return out


@router.delete("/companies/{ticker}", summary="Delete a company and all its data")
async def delete_company(ticker: Annotated[str, Path()], session: SessionDep, _key: ApiKeyDep) -> dict:
    ok = await ingest_service.delete_company(session, ticker)
    if not ok:
        raise _company_not_found(ticker)
    return {"deleted": True, "ticker": ticker.upper()}


@router.post("/companies/{ticker}/departures", response_model=IngestResult,
             summary="Ingest executive departures")
async def ingest_departures(
    ticker: Annotated[str, Path()],
    departures: List[DepartureIn],
    session: SessionDep,
    _key: ApiKeyDep,
) -> IngestResult:
    result = await ingest_service.ingest_departures(session, ticker, departures)
    if result is None:
        raise _company_not_found(ticker)
    return result


@router.post("/companies/{ticker}/reviews", response_model=IngestResult,
             summary="Ingest employee reviews (NLP-scored on write)")
async def ingest_reviews(
    ticker: Annotated[str, Path()],
    reviews: List[ReviewIn],
    session: SessionDep,
    _key: ApiKeyDep,
) -> IngestResult:
    result = await ingest_service.ingest_reviews(session, ticker, reviews)
    if result is None:
        raise _company_not_found(ticker)
    return result


@router.post("/companies/{ticker}/monthly", response_model=IngestResult,
             summary="Ingest / upsert monthly time-series points")
async def ingest_monthly(
    ticker: Annotated[str, Path()],
    points: List[MonthlyPointIn],
    session: SessionDep,
    _key: ApiKeyDep,
) -> IngestResult:
    result = await ingest_service.ingest_monthly(session, ticker, points)
    if result is None:
        raise _company_not_found(ticker)
    return result


@router.post("/import", response_model=IngestResult, status_code=status.HTTP_201_CREATED,
             summary="Bulk import a full company dataset")
async def import_company(payload: CompanyImport, session: SessionDep, _key: ApiKeyDep) -> IngestResult:
    return await ingest_service.import_company(session, payload)
