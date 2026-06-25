"""================================  BLOCK 1  ================================
DATA GENERATION
============================================================================
Live scraping of LinkedIn / Glassdoor is out of scope (ToS + sandbox), so this
module synthesizes *realistic* mock data for the two ingestion streams:

  Stream 1 — Executive attrition: Director/Principal/VP+ departures inside a
             rolling N-day window.
  Stream 2 — Employee sentiment:  Glassdoor-style reviews whose tone ranges
             from glowing to scathing, deliberately seeding flight-risk
             vocabulary ("restructuring", "burnout", "stagnant", ...).

DETERMINISM CONTRACT
--------------------
Every generator is seeded from the company ticker. A given ticker therefore
always produces the *same* dataset within a release. That matters for a
"terminal": an analyst refreshing the page must not see the score jitter, and
two desks pulling the same name must agree. The seed is returned in the API
payload so any result is fully reproducible.

NOTE: This is fixture data. When real connectors land in Phase 2, swap the
`generate_*` functions for adapters that hit the live sources — the function
signatures and return schemas are intentionally connector-shaped so nothing
downstream (NLP, scoring, API) needs to change.
"""

from __future__ import annotations

import hashlib
import random
from datetime import date, timedelta
from typing import List

from app.models.schemas import (
    EmploymentStatus,
    ExecutiveDeparture,
    GlassdoorReview,
    SeniorityLevel,
)

# ---------------------------------------------------------------------------
# Static fixture vocabularies
# ---------------------------------------------------------------------------
_FIRST_NAMES = [
    "Jordan", "Avery", "Morgan", "Riley", "Casey", "Taylor", "Devon", "Harper",
    "Quinn", "Reese", "Skyler", "Cameron", "Logan", "Parker", "Rowan", "Sasha",
    "Elliot", "Marlow", "Priya", "Dimitri", "Sofia", "Mateo", "Naomi", "Wei",
]
_LAST_NAMES = [
    "Avery", "Bennett", "Castellano", "Diallo", "Ferreira", "Goldberg", "Haddad",
    "Ibrahim", "Jensen", "Kowalski", "Larsson", "Mehta", "Nakamura", "Okafor",
    "Petrov", "Quintero", "Rossi", "Sandoval", "Tanaka", "Vasquez", "Whitfield",
]

# Seniority tiers we treat as "executive" for attrition, with the relative
# frequency we expect to see them churn (C-suite exits are rare but loud).
_SENIORITY_WEIGHTS = {
    SeniorityLevel.DIRECTOR: 0.40,
    SeniorityLevel.PRINCIPAL: 0.22,
    SeniorityLevel.VP: 0.25,
    SeniorityLevel.SVP: 0.09,
    SeniorityLevel.C_SUITE: 0.04,
}

_DEPARTMENTS = [
    "Revenue", "Engineering", "Product", "Finance", "Operations",
    "Marketing", "People", "Strategy", "Data & Analytics", "Legal",
]

_ROLE_BY_DEPARTMENT = {
    "Revenue": ["Enterprise Sales", "Revenue Operations", "Customer Success"],
    "Engineering": ["Platform Engineering", "Infrastructure", "Security"],
    "Product": ["Core Product", "Growth", "Platform Product"],
    "Finance": ["FP&A", "Corporate Finance", "Treasury"],
    "Operations": ["Business Operations", "Supply Chain", "Program Mgmt"],
    "Marketing": ["Brand", "Demand Generation", "Product Marketing"],
    "People": ["Talent Acquisition", "People Operations", "Total Rewards"],
    "Strategy": ["Corporate Strategy", "Corp Dev", "Partnerships"],
    "Data & Analytics": ["Data Platform", "Analytics", "Machine Learning"],
    "Legal": ["Commercial Legal", "Compliance", "Privacy"],
}

# Where departing executives land — a competitor exodus is a louder signal
# than a retirement, so the scoring layer can later weight `destination`.
_DESTINATIONS = [
    "Direct Competitor", "Well-funded Startup", "FAANG", "PE-backed Rival",
    "Stealth Venture", "Retirement / Sabbatical", "Consulting (MBB)",
    "Unknown / LinkedIn-dark",
]


def _ticker_seed(company_ticker: str) -> int:
    """Derive a stable 32-bit integer seed from a ticker string.

    We hash rather than use ``hash()`` because Python randomizes ``hash()`` per
    process (PYTHONHASHSEED); a cryptographic digest gives us cross-process
    stability so the same ticker is reproducible on every worker and restart.
    """
    digest = hashlib.sha256(company_ticker.strip().upper().encode()).hexdigest()
    return int(digest[:8], 16)


def _weighted_choice(rng: random.Random, weights: dict) -> SeniorityLevel:
    """Pick a seniority level according to ``_SENIORITY_WEIGHTS``."""
    population = list(weights.keys())
    return rng.choices(population, weights=list(weights.values()), k=1)[0]


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def health_latent(company_ticker: str) -> float:
    """A single ticker-derived 'health' latent in [0, 1].

    0.0 = a robust company (low attrition, positive sentiment); 1.0 = severe
    brain-drain risk. This ONE number drives every synthetic stream — snapshot
    attrition, review sentiment, and the 12-month trajectory — so a company's
    signals are internally consistent (a healthy snapshot is not paired with a
    collapsing history). Crucially it varies per ticker, so the model can show
    companies that are *fine* as well as companies that are sinking — without
    that contrast the predictor has no discriminative value.
    """
    rng = random.Random(_ticker_seed(company_ticker) ^ 0xC0FFEE)
    return rng.betavariate(1.7, 1.7)  # spread across [0,1], centred ~0.5


# ---------------------------------------------------------------------------
# Stream 1 — Executive attrition
# ---------------------------------------------------------------------------
def generate_executive_departures(
    company_ticker: str,
    window_days: int,
    *,
    as_of: date,
    health: float | None = None,
) -> tuple[int, List[ExecutiveDeparture]]:
    """Synthesize executive departures inside the rolling window.

    The *intensity* of attrition is itself ticker-derived, so different tickers
    land in different risk regimes (some healthy, some hemorrhaging talent).
    This is what makes the demo compelling — not every company scores 50.

    Returns
    -------
    (senior_headcount, departures)
        ``senior_headcount`` is the *starting* executive population (the
        denominator for the attrition rate); ``departures`` is the list of
        exits inside the window.
    """
    rng = random.Random(_ticker_seed(company_ticker))
    h = health_latent(company_ticker) if health is None else _clamp(health, 0.0, 1.0)

    # Starting executive headcount: mid-cap company, 120–600 senior leaders.
    senior_headcount = rng.randint(120, 600)

    # 90-day departure rate scales with health: a robust company sheds ~1% of
    # its senior bench, a company in crisis ~16%. Small jitter keeps it organic.
    base_rate = _clamp(_lerp(0.006, 0.16, h) + rng.uniform(-0.012, 0.012), 0.002, 0.45)
    expected = max(0, round(senior_headcount * base_rate))

    # Sample the actual count with Poisson-like dispersion around the mean.
    n_departures = max(0, min(senior_headcount, int(rng.gauss(expected, expected ** 0.5))))

    departures: List[ExecutiveDeparture] = []
    for _ in range(n_departures):
        # Skew departure timing toward the *recent* past for some tickers so
        # the acceleration detector in the scoring layer has signal to find.
        # A power curve (u**recency_bias) clusters exits near `as_of`.
        recency_bias = rng.uniform(0.6, 1.8)
        u = rng.random() ** recency_bias
        days_ago = int(u * window_days)
        departure_date = as_of - timedelta(days=days_ago)

        seniority = _weighted_choice(rng, _SENIORITY_WEIGHTS)
        department = rng.choice(_DEPARTMENTS)
        sub_role = rng.choice(_ROLE_BY_DEPARTMENT[department])
        title = f"{seniority.value}, {sub_role}"

        # Higher tiers are likelier to be classified as "regretted" losses.
        regret_prob = {
            SeniorityLevel.DIRECTOR: 0.55,
            SeniorityLevel.PRINCIPAL: 0.62,
            SeniorityLevel.VP: 0.72,
            SeniorityLevel.SVP: 0.82,
            SeniorityLevel.C_SUITE: 0.90,
        }[seniority]

        departures.append(
            ExecutiveDeparture(
                full_name=f"{rng.choice(_FIRST_NAMES)} {rng.choice(_LAST_NAMES)}",
                title=title,
                seniority=seniority,
                department=department,
                departure_date=departure_date,
                days_ago=days_ago,
                tenure_years=round(rng.uniform(0.8, 14.0), 1),
                is_regretted=rng.random() < regret_prob,
                destination=rng.choice(_DESTINATIONS),
            )
        )

    # Present most-recent first — that's how an analyst reads a departure feed.
    departures.sort(key=lambda d: d.days_ago)
    return senior_headcount, departures


# ---------------------------------------------------------------------------
# Stream 2 — Employee sentiment (Glassdoor-style reviews)
# ---------------------------------------------------------------------------
# Review fragments are bucketed by mood. We compose a review by sampling a
# headline / pros / cons from a mood bucket. The "negative" buckets deliberately
# embed the flight-risk vocabulary the brief calls out so the NLP + distress
# detectors have real signal to score.
_POSITIVE_HEADLINES = [
    "Best company I've worked for", "Genuinely great place to grow",
    "Smart people, real impact", "Leadership that actually listens",
]
_NEUTRAL_HEADLINES = [
    "Solid but not spectacular", "Fine place, mixed bag",
    "Decent job, average culture", "It's a paycheck with upside",
]
# NOTE: these intentionally pair the flight-risk vocabulary (restructuring,
# burnout, stagnant, exodus) with strong negative-valence words (terrible,
# awful, miserable) so the NLP polarity engine has real signal to score — the
# domain jargon alone reads as neutral to a general-purpose sentiment model.
_NEGATIVE_HEADLINES = [
    "Constant restructuring is exhausting and demoralizing",
    "Burnout culture — an absolutely miserable place to work",
    "Career growth is stagnant; deeply frustrating and disappointing",
    "Awful exodus of talent, terrible leadership",
    "Run while you still can — the worst experience of my career",
    "Leadership has lost the plot; morale is dreadful",
]

_POSITIVE_PROS = [
    "Compensation is top of market and equity refreshes are generous.",
    "Managers genuinely invest in your development and mentorship is real.",
    "The mission is exciting and the engineering culture is world-class.",
    "Strong work-life balance and a leadership team that communicates clearly.",
]
_NEUTRAL_PROS = [
    "Pay is fair and the benefits are reasonable.",
    "Some good teams if you can find the right manager.",
    "Flexible remote policy and decent tooling.",
    "Stable enough, with the occasional interesting project.",
]
_NEGATIVE_PROS = [
    "Hard to think of any good points — this place has become terrible.",
    "Almost nothing positive left; it's a sad shadow of what it was.",
    "A few smart colleagues, though most are miserable and interviewing elsewhere.",
    "Used to be wonderful before the latest reorg ruined everything.",
]

_POSITIVE_CONS = [
    "Growing fast so processes occasionally lag, but leadership fixes them quickly.",
    "Minor — onboarding could be a touch smoother.",
    "Honestly very few; the pace can be high but it's energizing.",
]
_NEUTRAL_CONS = [
    "Promotion cycles are slow and feedback can be inconsistent.",
    "Some org ambiguity and the roadmap shifts a bit too often.",
    "Compensation has not kept pace with the market this year.",
]
# These carry the heaviest flight-risk vocabulary, paired with strong negative
# sentiment so both the distress detector AND the polarity engine light up.
_NEGATIVE_CONS = [
    "Endless restructuring and reorgs — a chaotic, miserable mess where nobody "
    "knows who they report to.",
    "Severe burnout; people are overworked, underpaid, exhausted, and utterly "
    "checked out. Awful.",
    "Career growth is completely stagnant and the best people are leaving. "
    "It's a terrible, demoralizing place.",
    "Toxic leadership micromanages everything while the stock keeps tanking — "
    "a dreadful, hostile environment.",
    "Round after round of layoffs has gutted morale; it's a constant, painful "
    "exodus. Worst job I've had.",
    "Stagnant pay, broken promises, and a brutal burnout-driven culture. I "
    "genuinely hate coming to work here.",
]

_JOB_TITLES = [
    "Software Engineer", "Senior Product Manager", "Account Executive",
    "Data Scientist", "Engineering Manager", "Marketing Lead",
    "Financial Analyst", "Operations Manager", "UX Designer", "Recruiter",
]


def generate_glassdoor_reviews(
    company_ticker: str,
    review_count: int,
    *,
    as_of: date,
    health: float | None = None,
) -> List[GlassdoorReview]:
    """Synthesize ``review_count`` Glassdoor-style reviews for a ticker.

    The *mood distribution* is ticker-derived and intentionally correlated with
    the attrition regime in spirit: a company bleeding executives should also
    read as more negative. We don't share state between the two generators
    (they stay connector-shaped and independent), but both are seeded from the
    same ticker, so their tempers move together in a believable way.

    NOTE: sentiment_score is left at 0.0 here — the NLP engine (Block 2) is the
    single source of truth for polarity and fills it in. We keep generation and
    scoring strictly separated so the NLP layer can be swapped independently.
    """
    rng = random.Random(_ticker_seed(company_ticker) ^ 0x5EED)  # distinct stream
    h = health_latent(company_ticker) if health is None else _clamp(health, 0.0, 1.0)

    # Negativity propensity is driven by the same health latent as attrition, so
    # a robust company reads mostly positive (~12% negative) and a company in
    # crisis reads mostly negative (~78%). Small jitter keeps it organic.
    negativity = _clamp(_lerp(0.12, 0.78, h) + rng.uniform(-0.05, 0.05), 0.03, 0.92)

    reviews: List[GlassdoorReview] = []
    for i in range(review_count):
        roll = rng.random()
        # Bucket the review into negative / neutral / positive using the
        # ticker's negativity propensity as the tipping point.
        if roll < negativity:
            mood = "negative"
        elif roll < negativity + (1 - negativity) * 0.45:
            mood = "neutral"
        else:
            mood = "positive"

        if mood == "negative":
            headline = rng.choice(_NEGATIVE_HEADLINES)
            pros = rng.choice(_NEGATIVE_PROS)
            cons = rng.choice(_NEGATIVE_CONS)
            rating = rng.choices([1, 2, 3], weights=[0.5, 0.35, 0.15])[0]
        elif mood == "neutral":
            headline = rng.choice(_NEUTRAL_HEADLINES)
            pros = rng.choice(_NEUTRAL_PROS)
            cons = rng.choice(_NEUTRAL_CONS)
            rating = rng.choices([2, 3, 4], weights=[0.25, 0.5, 0.25])[0]
        else:
            headline = rng.choice(_POSITIVE_HEADLINES)
            pros = rng.choice(_POSITIVE_PROS)
            cons = rng.choice(_POSITIVE_CONS)
            rating = rng.choices([4, 5], weights=[0.45, 0.55])[0]

        # Reviews are spread across the last ~12 months (older context matters
        # less but is still part of the corpus a real scrape would return).
        posted = as_of - timedelta(days=rng.randint(0, 365))

        reviews.append(
            GlassdoorReview(
                review_id=f"{company_ticker.upper()}-RV-{i:04d}",
                posted_date=posted,
                rating=rating,
                job_title=rng.choice(_JOB_TITLES),
                status=rng.choices(
                    [EmploymentStatus.CURRENT, EmploymentStatus.FORMER],
                    weights=[0.55, 0.45],
                )[0],
                headline=headline,
                pros=pros,
                cons=cons,
                sentiment_score=0.0,        # filled by the NLP engine
                distress_keywords=[],       # filled by the NLP engine
            )
        )

    return reviews
