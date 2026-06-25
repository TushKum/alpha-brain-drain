"""Read API — analysis endpoints (now backed by the database).

Routes stay thin: validate the ticker, delegate to the analysis service, and
404 when a company has no ingested data. The engine never fabricates results for
an unknown ticker.

    GET /api/v1/analyze/{company_ticker}
    GET /api/v1/analyze/{company_ticker}/summary
    GET /api/v1/historical/{company_ticker}
    GET /api/v1/health
"""

from __future__ import annotations

import logging
import re
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app import __version__
from app.api.deps import SessionDep
from app.models.schemas import (
    AnalysisResponse,
    HealthResponse,
    HistoricalAnalysisResponse,
    TargetVulnerabilityScore,
)
from app.services import analysis_service, nlp_engine

logger = logging.getLogger("brain_drain.api")

router = APIRouter()

_TICKER_RE = re.compile(r"^[A-Za-z0-9.\-]{1,8}$")


def _validate_ticker(company_ticker: str) -> str:
    ticker = company_ticker.strip().upper()
    if not _TICKER_RE.match(ticker):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid ticker. Expected 1–8 alphanumeric characters (dots/dashes allowed).",
        )
    return ticker


def _not_found(ticker: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=(
            f"No data found for '{ticker}'. Ingest data via "
            f"POST /api/v1/companies (+ /departures, /reviews, /monthly) or "
            f"POST /api/v1/import, or load demo data with `python -m app.seed`."
        ),
    )


@router.get("/health", response_model=HealthResponse, tags=["ops"], summary="Liveness + active NLP backend")
async def health() -> HealthResponse:
    return HealthResponse(
        service="Alpha Brain-Drain Terminal",
        version=__version__,
        nlp_backend=nlp_engine.active_backend(),
    )


@router.get(
    "/analyze/{company_ticker}",
    response_model=AnalysisResponse,
    tags=["analysis"],
    summary="Full brain-drain snapshot for a company ticker",
)
async def analyze_company(
    company_ticker: Annotated[str, Path(examples=["ADD"])],
    session: SessionDep,
) -> AnalysisResponse:
    ticker = _validate_ticker(company_ticker)
    result = await analysis_service.analyze_company(session, ticker)
    if result is None:
        raise _not_found(ticker)
    logger.info("Analyzed %s -> TVS=%.1f (%s)", ticker, result.score.tvs, result.score.risk_band.value)
    return result


@router.get(
    "/analyze/{company_ticker}/summary",
    response_model=TargetVulnerabilityScore,
    tags=["analysis"],
    summary="Just the TVS score (no raw data)",
)
async def analyze_company_summary(
    company_ticker: Annotated[str, Path()],
    session: SessionDep,
) -> TargetVulnerabilityScore:
    ticker = _validate_ticker(company_ticker)
    result = await analysis_service.analyze_company(session, ticker)
    if result is None:
        raise _not_found(ticker)
    return result.score


@router.get(
    "/historical/{company_ticker}",
    response_model=HistoricalAnalysisResponse,
    tags=["historical"],
    summary="12-month time-series + velocity / acceleration / valuation impact",
)
async def historical_analysis(
    company_ticker: Annotated[str, Path(examples=["ADD"])],
    session: SessionDep,
) -> HistoricalAnalysisResponse:
    ticker = _validate_ticker(company_ticker)
    result = await analysis_service.historical_analysis(session, ticker)
    if result is None:
        raise _not_found(ticker)
    return result
