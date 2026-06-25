"""================================  SCORING  ================================
THE TARGET VULNERABILITY SCORE (TVS) — pure analytics
============================================================================
Pure, side-effect-free scoring math + summary builders. This module knows
nothing about the database or HTTP; it operates on plain values and the Pydantic
DTOs. The analysis *service* loads persisted data and feeds it here.

        TVS = ( w_a·A  +  w_s·S  +  w_d·D ) · M      (clamped to 0–100)

  A = attrition sub-score   (how fast senior talent is leaving)
  S = sentiment sub-score   (how negative the workforce sounds)
  D = distress sub-score    (density of explicit flight-risk language)
  M = acceleration factor   (are departures speeding up right now?)
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable, List, Tuple

from app.config import Settings
from app.models.schemas import (
    AttritionSummary,
    ExecutiveDeparture,
    RiskBand,
    SentimentSummary,
    TargetVulnerabilityScore,
    TVSBreakdown,
)
from app.services.nlp_engine import DISTRESS_LEXICON


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


# --- Sub-scores ------------------------------------------------------------
def attrition_subscore(annualized_rate: float, *, half_life: float) -> float:
    """Saturating exponential CDF on the annualized senior-attrition rate."""
    return 100.0 * (1.0 - math.exp(-max(0.0, annualized_rate) / half_life))


def sentiment_subscore(average_polarity: float) -> float:
    """Linear inversion of mean polarity [-1,1] → 0–100 risk."""
    return (1.0 - _clamp(average_polarity, -1.0, 1.0)) / 2.0 * 100.0


def distress_subscore(mention_share: float, severity_among_flagged: float) -> float:
    """Blend prevalence of flight-risk language with its peak severity."""
    return _clamp(0.6 * mention_share + 0.4 * severity_among_flagged, 0.0, 1.0) * 100.0


def acceleration_multiplier(departures_in_window: int, departures_last_30d: int, window_days: int) -> float:
    """Up/down-weight by whether exits are accelerating vs. a uniform expectation."""
    if departures_in_window <= 0:
        return 1.0
    expected_recent = departures_in_window * (30.0 / window_days)
    ratio = departures_last_30d / max(expected_recent, 1e-9)
    return _clamp(1.0 + 0.10 * (ratio - 1.0), 0.90, 1.20)


# --- Banding + narrative ---------------------------------------------------
def _band_for(tvs: float, critical_threshold: float) -> RiskBand:
    if tvs >= critical_threshold:
        return RiskBand.CRITICAL
    if tvs >= 60.0:
        return RiskBand.ELEVATED
    if tvs >= 40.0:
        return RiskBand.WATCH
    return RiskBand.STABLE


def _headline_for(band: RiskBand, breakdown: TVSBreakdown, ticker: str) -> str:
    drivers = {
        "executive attrition": breakdown.attrition_subscore,
        "employee sentiment": breakdown.sentiment_subscore,
        "flight-risk chatter": breakdown.distress_subscore,
    }
    lead = max(drivers, key=drivers.get)
    accel = (
        "accelerating" if breakdown.acceleration_multiplier > 1.02
        else "decelerating" if breakdown.acceleration_multiplier < 0.98
        else "steady"
    )
    verdicts = {
        RiskBand.CRITICAL: f"CRITICAL brain-drain risk at {ticker}",
        RiskBand.ELEVATED: f"Elevated brain-drain risk at {ticker}",
        RiskBand.WATCH: f"{ticker} on watch for talent erosion",
        RiskBand.STABLE: f"{ticker} talent base appears stable",
    }
    return f"{verdicts[band]} — led by {lead}; departures {accel}."


# --- Summary builders ------------------------------------------------------
def build_attrition_summary(
    senior_headcount: int, departures: List[ExecutiveDeparture], window_days: int
) -> AttritionSummary:
    """Aggregate departures (already filtered to the window) into the signal."""
    n = len(departures)
    last_30 = sum(1 for d in departures if d.days_ago <= 30)
    regretted = sum(1 for d in departures if d.is_regretted)
    rate_window = n / senior_headcount if senior_headcount else 0.0
    annualized = rate_window * (365.0 / window_days)
    return AttritionSummary(
        window_days=window_days,
        senior_headcount=senior_headcount,
        departures_in_window=n,
        departures_last_30d=last_30,
        attrition_rate_window=round(rate_window, 4),
        annualized_attrition_rate=round(annualized, 4),
        regretted_share=round(regretted / n, 3) if n else 0.0,
        departures=departures,
    )


def summarize_scored_reviews(reviews: Iterable) -> Tuple[SentimentSummary, float]:
    """Aggregate already-NLP-scored review rows into the sentiment signal.

    Accepts any objects exposing ``sentiment_score``, ``distress_keywords`` and
    ``rating`` (ORM rows or DTOs). NLP is NOT re-run here — reviews are scored
    once, at ingest time. Returns (summary, severity_among_flagged).
    """
    reviews = list(reviews)
    keyword_counter: Counter = Counter()
    peak_severities: List[float] = []
    flagged = negatives = 0
    polarity_sum = 0.0
    rating_sum = 0

    for r in reviews:
        polarity = float(r.sentiment_score)
        polarity_sum += polarity
        rating_sum += int(r.rating)
        if polarity < 0:
            negatives += 1
        kws = list(r.distress_keywords or [])
        if kws:
            flagged += 1
            keyword_counter.update(kws)
            peak_severities.append(max(DISTRESS_LEXICON.get(k, 0.5) for k in kws))

    n = len(reviews) or 1
    severity = sum(peak_severities) / len(peak_severities) if peak_severities else 0.0
    summary = SentimentSummary(
        review_count=len(reviews),
        average_sentiment=round(polarity_sum / n, 4),
        average_rating=round(rating_sum / n, 2) if reviews else 0.0,
        negative_share=round(negatives / n, 3),
        distress_mention_share=round(flagged / n, 3),
        top_distress_keywords=[kw for kw, _ in keyword_counter.most_common(8)],
    )
    return summary, severity


# --- Headline computation --------------------------------------------------
def compute_tvs(
    attrition: AttritionSummary,
    sentiment: SentimentSummary,
    severity_among_flagged: float,
    ticker: str,
    settings: Settings,
) -> TargetVulnerabilityScore:
    """Blend the three sub-scores (× acceleration) into the final TVS index."""
    a = attrition_subscore(attrition.annualized_attrition_rate, half_life=settings.attrition_half_life)
    s = sentiment_subscore(sentiment.average_sentiment)
    d = distress_subscore(sentiment.distress_mention_share, severity_among_flagged)
    m = acceleration_multiplier(
        attrition.departures_in_window, attrition.departures_last_30d, attrition.window_days
    )
    weighted = (
        settings.attrition_weight * a + settings.sentiment_weight * s + settings.distress_weight * d
    )
    tvs = _clamp(weighted * m, 0.0, 100.0)

    breakdown = TVSBreakdown(
        attrition_subscore=round(a, 2),
        sentiment_subscore=round(s, 2),
        distress_subscore=round(d, 2),
        acceleration_multiplier=round(m, 3),
        weights={
            "attrition": settings.attrition_weight,
            "sentiment": settings.sentiment_weight,
            "distress": settings.distress_weight,
        },
    )
    band = _band_for(tvs, settings.critical_threshold)
    return TargetVulnerabilityScore(
        tvs=round(tvs, 2),
        risk_band=band,
        is_critical=tvs >= settings.critical_threshold,
        headline=_headline_for(band, breakdown, ticker),
        breakdown=breakdown,
    )
