"""===========================  HISTORICAL CORE  ===========================
12-MONTH TIME-SERIES SIMULATION + ANALYTICS ENGINE
============================================================================
Where `scoring.py` produces a *snapshot* TVS, this module produces a *trajectory*:
twelve monthly observations of executive departures, key-developer attrition, and
employee sentiment, plus the derived metrics a strategy consultant uses to argue a
target is in structural decline.

Three analytics primitives (each a pure function, trivially unit-testable):

  1. Sentiment Velocity      — % change of sentiment, last 3 months vs first 3.
  2. Attrition Acceleration  — is talent leaving faster now than ~6 months ago?
  3. Predictive Valuation Impact — if YoY attrition acceleration > 15%, flag
     "High Risk" and apply a hypothetical 5–15% haircut to projected valuation.

DETERMINISM
-----------
Like the snapshot engine, every series is seeded from the company ticker (reusing
`data_generator._ticker_seed`) so the same ticker always yields the same 12-month
history. The mock generator deliberately renders a "sinking ship": attrition
accelerating upward and sentiment sliding downward across the year, so the
frontend's historical charts tell a clear, dramatic decline story.

When a real warehouse lands in Phase 2, replace `generate_history(...)` with a
query against the time-series store — the analytics functions and the API consume
the same `MonthlyDataPoint` list either way, so nothing downstream changes.
"""

from __future__ import annotations

import random
from typing import List, Optional

from app.models.schemas import (
    AttritionAcceleration,
    MonthlyDataPoint,
    PredictiveValuationImpact,
    RiskLevel,
    SentimentVelocity,
    TrendDirection,
)
from app.services.data_generator import _ticker_seed, health_latent

# The 12-month window the brief specifies. Anchored to a fixed calendar year so
# month_timestamp values are stable regardless of when the analysis is run.
_BASE_YEAR = 2025
_MONTHS = 12

# Threshold (per the brief): YoY attrition acceleration above this flags HIGH risk.
HIGH_RISK_YOY_THRESHOLD_PCT = 15.0


# ---------------------------------------------------------------------------
# Small numeric helpers
# ---------------------------------------------------------------------------
def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _lerp(start: float, end: float, t: float) -> float:
    """Linear interpolation between ``start`` and ``end`` for t in [0, 1]."""
    return start + (end - start) * t


def _pct_change(baseline: float, current: float) -> Optional[float]:
    """Percent change from ``baseline`` to ``current``, guarded.

    Returns ``None`` when the baseline magnitude is ≈0 — percent change is
    mathematically undefined there, and callers should fall back to the absolute
    delta rather than emit an infinite/garbage number. We divide by ``abs(baseline)``
    so the *sign* of the result always reflects the true direction of movement,
    even when the baseline itself is negative (as sentiment often is).
    """
    if abs(baseline) < 1e-9:
        return None
    return (current - baseline) / abs(baseline) * 100.0


def _avg(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


# ===========================================================================
# MOCK DATA GENERATION — the "sinking ship"
# ===========================================================================
def generate_history(
    company_ticker: str, *, health: float | None = None
) -> List[MonthlyDataPoint]:
    """Synthesize 12 monthly data points whose *direction* tracks company health.

    Driven by the shared ``health`` latent (0 = robust, 1 = severe risk):
      * a robust company's sentiment holds/rises and attrition stays flat or
        eases — it is NOT painted as declining;
      * an at-risk company's sentiment slides negative and attrition climbs on a
        convex (accelerating) curve, with executive departures ramping up.

    This makes the trajectory consistent with the snapshot for the same ticker,
    and — critically — lets the tool show healthy companies, not only sinking
    ships. A predictor that only ever predicts decline has no value.
    """
    rng = random.Random(_ticker_seed(company_ticker) ^ 0x415A)
    h = health_latent(company_ticker) if health is None else _clamp(health, 0.0, 1.0)

    # `trend` is negative for healthy companies (improving) and positive for
    # at-risk ones (worsening); ~0 around a stable middle.
    trend = h - 0.35

    # --- Sentiment: starts modest, then moves with the trend ----------------
    sentiment_start = _lerp(0.40, 0.28, h)
    sentiment_end = _clamp(sentiment_start - trend * 1.30, -0.92, 0.72)

    # --- Key-developer attrition: flat/easing when healthy, convex rise when not
    attr_start = _lerp(0.03, 0.05, h)
    attr_end = _clamp(attr_start + trend * 0.40, 0.008, 0.30)
    attr_convexity = _lerp(1.0, 1.95, h)  # back-loaded acceleration only when rising

    # --- Executive departures: trickle when healthy, ramp when at-risk ------
    exec_start = _lerp(0.0, 1.0, h)
    exec_end = _clamp(exec_start + trend * 9.0, 0.0, 11.0)
    exec_convexity = _lerp(1.0, 1.8, h)

    history: List[MonthlyDataPoint] = []
    for m in range(_MONTHS):
        t = m / (_MONTHS - 1)  # progress 0.0 → 1.0 across the 12 months

        # Sentiment: linear slide + small monthly noise, clamped to [-1, 1].
        sentiment = _lerp(sentiment_start, sentiment_end, t)
        sentiment += rng.uniform(-0.05, 0.05)
        sentiment = _clamp(sentiment, -1.0, 1.0)

        # Attrition: convex (accelerating) rise + noise, clamped to [0, 1].
        attrition = _lerp(attr_start, attr_end, t ** attr_convexity)
        attrition += rng.uniform(-0.01, 0.01)
        attrition = _clamp(attrition, 0.0, 1.0)

        # Exec departures: convex rise, rounded to a non-negative integer.
        departures = _lerp(exec_start, exec_end, t ** exec_convexity)
        departures += rng.uniform(-0.6, 0.6)
        departures_int = max(0, round(departures))

        history.append(
            MonthlyDataPoint(
                month_timestamp=f"{_BASE_YEAR}-{m + 1:02d}",
                executive_departures=departures_int,
                key_developer_attrition_rate=round(attrition, 4),
                average_sentiment_score=round(sentiment, 4),
            )
        )

    return history


# ===========================================================================
# ANALYTICS 1 — Sentiment Velocity
# ===========================================================================
def compute_sentiment_velocity(history: List[MonthlyDataPoint]) -> SentimentVelocity:
    """Percent change in sentiment, last 3 months vs. the first 3 months.

    A strongly negative velocity means morale is collapsing fast — the single
    most important leading indicator a consultant flags to an IC.
    """
    first_q = _avg([p.average_sentiment_score for p in history[:3]])
    last_q = _avg([p.average_sentiment_score for p in history[-3:]])
    delta = last_q - first_q

    # Direction is keyed off the absolute delta (robust to a near-zero baseline,
    # where the percent figure is undefined). A small dead-band counts as stable.
    if delta < -0.02:
        trend = TrendDirection.DETERIORATING
    elif delta > 0.02:
        trend = TrendDirection.IMPROVING
    else:
        trend = TrendDirection.STABLE

    return SentimentVelocity(
        first_quarter_avg=round(first_q, 4),
        last_quarter_avg=round(last_q, 4),
        absolute_change=round(delta, 4),
        percent_change=(
            round(_pct_change(first_q, last_q), 2)
            if _pct_change(first_q, last_q) is not None
            else None
        ),
        trend=trend,
    )


# ===========================================================================
# ANALYTICS 2 — Attrition Acceleration
# ===========================================================================
def compute_attrition_acceleration(
    history: List[MonthlyDataPoint],
) -> AttritionAcceleration:
    """Is talent leaving faster now than ~6 months ago?

    We compare the most recent quarter (months 10–12, "now") against the quarter
    centred ~6 months earlier (months 4–6). Using quarters rather than single
    months smooths out one-off spikes so the signal reflects a real trend.
    """
    recent = history[-3:]            # months 10–12
    six_ago = history[3:6]           # months 4–6 (~6 months prior to "now")

    recent_avg = _avg([p.key_developer_attrition_rate for p in recent])
    prior_avg = _avg([p.key_developer_attrition_rate for p in six_ago])
    delta = recent_avg - prior_avg

    return AttritionAcceleration(
        recent_quarter_avg=round(recent_avg, 4),
        six_months_ago_avg=round(prior_avg, 4),
        absolute_change=round(delta, 4),
        percent_change=(
            round(_pct_change(prior_avg, recent_avg), 2)
            if _pct_change(prior_avg, recent_avg) is not None
            else None
        ),
        is_accelerating=delta > 0,
        exec_departures_recent=sum(p.executive_departures for p in recent),
        exec_departures_six_months_ago=sum(p.executive_departures for p in six_ago),
    )


# ===========================================================================
# ANALYTICS 3 — Predictive Valuation Impact
# ===========================================================================
def mock_projected_valuation(company_ticker: str) -> float:
    """A stable, ticker-seeded pre-discount enterprise value (USD).

    Used ONLY by the demo seeder to assign a believable projected valuation to a
    synthetic company. Real companies carry a real `projected_valuation_usd`,
    ingested via the API. Deterministic so the demo dollar impact is reproducible.
    """
    rng = random.Random(_ticker_seed(company_ticker) ^ 0x5A1E)
    # $400M – $8B, rounded to the nearest $10M for clean reporting.
    raw = rng.uniform(400e6, 8_000e6)
    return round(raw / 10e6) * 10e6


def _discount_for_severity(recent_attrition_rate: float) -> float:
    """Map the *current* attrition severity to a discount in the brief's 5–15% band.

    The >15% YoY acceleration *gate* decides whether a haircut applies at all; this
    function decides how big it is. We scale on the recent-quarter absolute attrition
    rate rather than the percent-acceleration, because a company already bleeding 27%
    of its key developers warrants a steeper haircut than one at 8% — even if the
    latter's percent-acceleration off a tiny baseline looks larger.

    Anchors: 8% recent attrition → 5% discount (just past the gate);
             28% recent attrition → 15% discount (a full-blown exodus).
    Linear between, clamped to [5, 15]. Every input is returned in the payload so an
    analyst can re-derive (or re-calibrate) the haircut.
    """
    lo_attr, hi_attr = 0.08, 0.28
    lo_disc, hi_disc = 5.0, 15.0
    slope = (hi_disc - lo_disc) / (hi_attr - lo_attr)
    return _clamp(lo_disc + slope * (recent_attrition_rate - lo_attr), lo_disc, hi_disc)


def compute_valuation_impact(
    projected_valuation: float, history: List[MonthlyDataPoint]
) -> PredictiveValuationImpact:
    """Year-over-year risk gate + the hypothetical valuation haircut.

    YoY acceleration is measured as the percent change in key-developer attrition
    from the first quarter of the year to the last quarter. Above the 15% gate the
    company is flagged HIGH risk and a 5–15% discount (scaled by severity) is
    applied to its ``projected_valuation`` (the company's real, ingested EV).
    """
    first_q = _avg([p.key_developer_attrition_rate for p in history[:3]])
    last_q = _avg([p.key_developer_attrition_rate for p in history[-3:]])
    yoy_accel = _pct_change(first_q, last_q)

    projected = projected_valuation

    # Gate: undefined baseline (≈0) cannot exceed the threshold → not high risk.
    is_high_risk = yoy_accel is not None and yoy_accel > HIGH_RISK_YOY_THRESHOLD_PCT

    if is_high_risk:
        # Gate passed (acceleration); size the haircut by current attrition severity.
        discount_pct = _discount_for_severity(last_q)
        risk_level = RiskLevel.HIGH
        rationale = (
            f"Key-developer attrition accelerated {yoy_accel:.1f}% YoY "
            f"(>{HIGH_RISK_YOY_THRESHOLD_PCT:.0f}% gate) and now runs at "
            f"{last_q * 100:.1f}% — structural brain drain; applying a "
            f"{discount_pct:.1f}% valuation haircut."
        )
    else:
        discount_pct = 0.0
        # Sub-threshold but still rising vs flat/improving → grade the residual risk.
        if yoy_accel is not None and yoy_accel > 0:
            risk_level = RiskLevel.ELEVATED
            rationale = (
                f"Attrition rose {yoy_accel:.1f}% YoY but stayed under the "
                f"{HIGH_RISK_YOY_THRESHOLD_PCT:.0f}% gate — monitor; no haircut applied."
            )
        else:
            risk_level = RiskLevel.STABLE
            rationale = "Attrition flat or improving YoY — no valuation impact."

    discount_usd = projected * discount_pct / 100.0
    adjusted = projected - discount_usd

    return PredictiveValuationImpact(
        yoy_attrition_acceleration_pct=round(yoy_accel, 2) if yoy_accel is not None else None,
        is_high_risk=is_high_risk,
        risk_level=risk_level,
        projected_valuation_usd=round(projected, 2),
        discount_pct=round(discount_pct, 2),
        valuation_discount_usd=round(discount_usd, 2),
        adjusted_valuation_usd=round(adjusted, 2),
        rationale=rationale,
    )

# Orchestration now lives in app/services/analysis_service.py, which reads the
# persisted 12-month series from the database and feeds these pure functions.
