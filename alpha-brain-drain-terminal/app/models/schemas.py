"""Pydantic models — the wire format for the Brain-Drain Terminal API.

These models serve three purposes simultaneously:
  1. Runtime validation of the data the engine produces.
  2. Automatic OpenAPI / Swagger documentation at `/docs`.
  3. A single source of truth that a future TypeScript front-end can codegen
     types from, keeping Phase 2 in lockstep with the backend.

Everything here is read-only output (the engine generates it); we still model
it explicitly so the contract is enforced and self-documenting.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Controlled vocabularies
# ---------------------------------------------------------------------------
class SeniorityLevel(str, Enum):
    """Executive tiers we track for the 90-day attrition window."""

    DIRECTOR = "Director"
    PRINCIPAL = "Principal"
    VP = "VP"
    SVP = "SVP"
    C_SUITE = "C-Suite"


class EmploymentStatus(str, Enum):
    """Whether a reviewer is a current or former employee."""

    CURRENT = "current"
    FORMER = "former"


class RiskBand(str, Enum):
    """Human-readable banding of the numeric TVS index."""

    STABLE = "STABLE"          # TVS  < 40
    WATCH = "WATCH"            # 40 <= TVS < 60
    ELEVATED = "ELEVATED"      # 60 <= TVS < 80
    CRITICAL = "CRITICAL"      # TVS >= 80


# ---------------------------------------------------------------------------
# Stream 1 — Executive attrition
# ---------------------------------------------------------------------------
class ExecutiveDeparture(BaseModel):
    """A single Director/Principal/VP+ departure inside the rolling window."""

    full_name: str = Field(..., examples=["Jordan Avery"])
    title: str = Field(..., examples=["VP, Enterprise Sales"])
    seniority: SeniorityLevel
    department: str = Field(..., examples=["Revenue"])
    departure_date: date
    days_ago: int = Field(..., ge=0, description="Days before the analysis date.")
    tenure_years: float = Field(..., ge=0, description="Years at the company.")
    is_regretted: bool = Field(
        ..., description="True if HR classifies the exit as a regretted loss."
    )
    destination: str = Field(
        ..., description="Where the executive landed (competitor, startup, etc.)."
    )


class AttritionSummary(BaseModel):
    """Aggregate attrition signal over the rolling window."""

    window_days: int
    senior_headcount: int = Field(..., description="Starting senior headcount.")
    departures_in_window: int
    departures_last_30d: int = Field(
        ..., description="Used to detect acceleration vs. the prior 60 days."
    )
    attrition_rate_window: float = Field(
        ..., description="departures / starting headcount, over the window."
    )
    annualized_attrition_rate: float = Field(
        ..., description="Window rate scaled to a 12-month basis."
    )
    regretted_share: float = Field(
        ..., description="Fraction of departures flagged as regretted losses."
    )
    departures: List[ExecutiveDeparture]


# ---------------------------------------------------------------------------
# Stream 2 — Employee sentiment
# ---------------------------------------------------------------------------
class GlassdoorReview(BaseModel):
    """One synthesized Glassdoor-style review with its computed sentiment."""

    review_id: str
    posted_date: date
    rating: int = Field(..., ge=1, le=5, description="Star rating, 1–5.")
    job_title: str
    status: EmploymentStatus
    headline: str
    pros: str
    cons: str
    sentiment_score: float = Field(
        ..., ge=-1.0, le=1.0, description="Polarity from the NLP engine."
    )
    distress_keywords: List[str] = Field(
        default_factory=list,
        description="Flight-risk terms detected (e.g. 'burnout', 'restructuring').",
    )


class SentimentSummary(BaseModel):
    """Aggregate sentiment signal across all reviews."""

    review_count: int
    average_sentiment: float = Field(..., ge=-1.0, le=1.0)
    average_rating: float = Field(..., ge=1.0, le=5.0)
    negative_share: float = Field(
        ..., description="Fraction of reviews with sentiment < 0."
    )
    distress_mention_share: float = Field(
        ..., description="Fraction of reviews citing >=1 flight-risk keyword."
    )
    top_distress_keywords: List[str] = Field(
        default_factory=list, description="Most frequent flight-risk terms."
    )


# ---------------------------------------------------------------------------
# The Target Vulnerability Score (TVS)
# ---------------------------------------------------------------------------
class TVSBreakdown(BaseModel):
    """Transparent decomposition of the headline score.

    MBB / PE clients will not trust a black-box number, so we surface every
    sub-component and the weight applied to it. The weighted sum of the three
    sub-scores, times the acceleration multiplier, yields `tvs`.
    """

    attrition_subscore: float = Field(..., ge=0, le=100)
    sentiment_subscore: float = Field(..., ge=0, le=100)
    distress_subscore: float = Field(..., ge=0, le=100)
    acceleration_multiplier: float = Field(
        ..., description="Recent-departure acceleration factor (1.0 = steady)."
    )
    weights: dict[str, float] = Field(
        ..., description="The weight applied to each sub-score."
    )


class TargetVulnerabilityScore(BaseModel):
    """The headline output of the engine."""

    tvs: float = Field(..., ge=0, le=100, description="Index out of 100.")
    risk_band: RiskBand
    is_critical: bool = Field(
        ..., description="True when tvs >= the critical threshold (default 80)."
    )
    headline: str = Field(..., description="One-line analyst-facing verdict.")
    breakdown: TVSBreakdown


# ---------------------------------------------------------------------------
# Top-level API envelope
# ---------------------------------------------------------------------------
class AnalysisResponse(BaseModel):
    """The full payload returned by GET /api/v1/analyze/{company_ticker}."""

    company_ticker: str
    analysis_timestamp: datetime
    window_days: int
    is_synthetic: bool = Field(default=False, description="True if this is seeded demo data.")
    score: TargetVulnerabilityScore
    attrition: AttritionSummary
    sentiment: SentimentSummary


class HealthResponse(BaseModel):
    """Liveness probe payload."""

    status: str = "ok"
    service: str
    version: str
    nlp_backend: str = Field(..., description="Active sentiment engine.")


# ===========================================================================
# HISTORICAL CORE — 12-month time-series models
# ===========================================================================
# These power GET /api/v1/historical/{company_ticker}. Where the snapshot models
# above describe a single point in time, these describe a *trajectory*: 12 monthly
# observations plus the derived velocity / acceleration / valuation-impact metrics
# a strategy consultant needs to argue that a target is structurally declining.
class RiskLevel(str, Enum):
    """Graded structural-decline risk derived from the YoY attrition trend."""

    STABLE = "STABLE"          # attrition flat or improving
    ELEVATED = "ELEVATED"      # rising, but under the high-risk threshold
    HIGH = "HIGH"              # YoY attrition acceleration > 15% (per the brief)


class TrendDirection(str, Enum):
    """Direction label attached to a velocity metric."""

    IMPROVING = "improving"
    STABLE = "stable"
    DETERIORATING = "deteriorating"


class MonthlyDataPoint(BaseModel):
    """One month of the 12-point historical series."""

    month_timestamp: str = Field(
        ..., examples=["2025-01"], description="Calendar month, 'YYYY-MM'."
    )
    executive_departures: int = Field(
        ..., ge=0, description="Count of VP/Director-level exits that month."
    )
    key_developer_attrition_rate: float = Field(
        ..., ge=0.0, le=1.0, description="Monthly key-developer attrition (0–1)."
    )
    average_sentiment_score: float = Field(
        ..., ge=-1.0, le=1.0, description="Mean employee-review sentiment (−1..1)."
    )


class SentimentVelocity(BaseModel):
    """Rate of change of sentiment: last 3 months vs. the first 3 months."""

    first_quarter_avg: float = Field(..., description="Mean sentiment, months 1–3.")
    last_quarter_avg: float = Field(..., description="Mean sentiment, months 10–12.")
    absolute_change: float = Field(
        ..., description="last_quarter_avg − first_quarter_avg."
    )
    percent_change: Optional[float] = Field(
        None,
        description=(
            "Percent change vs. the first quarter. Null when the baseline is "
            "≈0 (percent change is undefined); read absolute_change instead."
        ),
    )
    trend: TrendDirection


class AttritionAcceleration(BaseModel):
    """Is talent leaving faster *now* than it was ~6 months ago?"""

    recent_quarter_avg: float = Field(
        ..., description="Mean dev-attrition rate, months 10–12 (now)."
    )
    six_months_ago_avg: float = Field(
        ..., description="Mean dev-attrition rate, months 4–6 (~6 months prior)."
    )
    absolute_change: float
    percent_change: Optional[float] = Field(
        None, description="Percent acceleration vs. ~6 months ago (null if baseline ≈0)."
    )
    is_accelerating: bool = Field(
        ..., description="True if attrition is higher now than 6 months ago."
    )
    exec_departures_recent: int = Field(
        ..., description="Total exec departures, months 10–12."
    )
    exec_departures_six_months_ago: int = Field(
        ..., description="Total exec departures, months 4–6."
    )


class PredictiveValuationImpact(BaseModel):
    """Year-over-year risk gate + the hypothetical valuation haircut."""

    yoy_attrition_acceleration_pct: Optional[float] = Field(
        None,
        description="Attrition change, first quarter → last quarter, as a percent.",
    )
    is_high_risk: bool = Field(
        ...,
        description="True when YoY attrition acceleration exceeds 15% (the brief's gate).",
    )
    risk_level: RiskLevel
    projected_valuation_usd: float = Field(
        ..., description="Mock pre-discount projected enterprise value (USD)."
    )
    discount_pct: float = Field(
        ..., ge=0.0, le=15.0, description="Applied haircut, 0 or within 5–15%."
    )
    valuation_discount_usd: float = Field(
        ..., description="Dollar value of the haircut."
    )
    adjusted_valuation_usd: float = Field(
        ..., description="Projected valuation after the brain-drain discount."
    )
    rationale: str = Field(..., description="One-line, IC-ready justification.")


class HistoricalAnalysisResponse(BaseModel):
    """Full payload for GET /api/v1/historical/{company_ticker}."""

    company_ticker: str
    generated_at: datetime
    is_synthetic: bool = Field(default=False, description="True if this is seeded demo data.")
    period_start: str = Field(..., examples=["2025-01"])
    period_end: str = Field(..., examples=["2025-12"])
    history: List[MonthlyDataPoint] = Field(
        ..., description="The 12 monthly observations, oldest → newest."
    )
    sentiment_velocity: SentimentVelocity
    attrition_acceleration: AttritionAcceleration
    valuation_impact: PredictiveValuationImpact


# ===========================================================================
# INGESTION DTOs — the write contract (POST real data in)
# ===========================================================================
class CompanyCreate(BaseModel):
    """Register / upsert a target company."""

    ticker: str = Field(..., examples=["ACME"], max_length=16)
    name: str = Field(default="", max_length=200)
    senior_headcount: int = Field(..., ge=1, description="Starting executive population.")
    projected_valuation_usd: float = Field(
        ..., ge=0, description="Pre-discount projected enterprise value (USD)."
    )


class DepartureIn(BaseModel):
    """One executive departure to ingest."""

    full_name: str
    title: str
    seniority: SeniorityLevel
    department: str = ""
    departure_date: date
    tenure_years: float = Field(default=0.0, ge=0)
    is_regretted: bool = False
    destination: str = ""


class ReviewIn(BaseModel):
    """One employee review to ingest. Sentiment is computed server-side."""

    external_id: Optional[str] = None
    posted_date: date
    rating: int = Field(..., ge=1, le=5)
    job_title: str = ""
    status: EmploymentStatus = EmploymentStatus.CURRENT
    headline: str = ""
    pros: str = ""
    cons: str = ""


class MonthlyPointIn(BaseModel):
    """One monthly time-series observation to ingest."""

    month_timestamp: str = Field(..., examples=["2025-01"], description="'YYYY-MM'.")
    executive_departures: int = Field(..., ge=0)
    key_developer_attrition_rate: float = Field(..., ge=0.0, le=1.0)
    average_sentiment_score: float = Field(..., ge=-1.0, le=1.0)


class CompanyImport(BaseModel):
    """Bulk one-shot import of a full company dataset."""

    company: CompanyCreate
    departures: List[DepartureIn] = Field(default_factory=list)
    reviews: List[ReviewIn] = Field(default_factory=list)
    monthly: List[MonthlyPointIn] = Field(default_factory=list)


class CompanyOut(BaseModel):
    """Company summary returned by read/list endpoints."""

    ticker: str
    name: str
    senior_headcount: int
    projected_valuation_usd: float
    is_synthetic: bool
    departures_count: int = 0
    reviews_count: int = 0
    monthly_points_count: int = 0


class IngestResult(BaseModel):
    """Acknowledgement of an ingestion operation."""

    ticker: str
    created: bool = Field(..., description="True if the company was newly created.")
    departures_ingested: int = 0
    reviews_ingested: int = 0
    monthly_points_ingested: int = 0
    message: str = "ok"
