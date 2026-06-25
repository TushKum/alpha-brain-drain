"""================================  BLOCK 2  ================================
NLP ENGINE — sentiment scoring + flight-risk keyword detection
============================================================================
Two jobs:

  1. SENTIMENT: score each review's text on a continuous polarity scale from
     -1.0 (maximally negative) to +1.0 (maximally positive).

  2. DISTRESS DETECTION: a domain lexicon flags the specific "brain-drain"
     vocabulary the brief calls out — restructuring, burnout, stagnant, and the
     broader family of attrition-signal language. General-purpose sentiment
     under-weights these because, grammatically, "career growth is stagnant" is
     only mildly negative — but for *our* thesis it's a five-alarm signal.

DEPENDENCY STRATEGY
-------------------
TextBlob is the primary engine. If it (or its corpora) is unavailable, we fall
back to a small, dependency-free lexicon scorer so the service degrades
gracefully instead of 500-ing. The active backend is reported at /health so
operators always know which engine produced a score.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

# --- Primary backend: TextBlob (optional at runtime) ------------------------
try:  # pragma: no cover - import side effect
    from textblob import TextBlob

    _TEXTBLOB_AVAILABLE = True
except Exception:  # ImportError, or missing corpora at first use
    _TEXTBLOB_AVAILABLE = False


# ---------------------------------------------------------------------------
# Domain distress lexicon
# ---------------------------------------------------------------------------
# Each phrase maps to a severity weight in [0, 1]. These weights feed the
# distress *sub-score* in the TVS algorithm — they are NOT mixed into the raw
# polarity, which we keep as a clean, interpretable sentiment measure.
DISTRESS_LEXICON: dict[str, float] = {
    # Org instability
    "restructuring": 0.8, "reorg": 0.7, "reorganization": 0.7, "re-org": 0.7,
    "layoff": 0.9, "layoffs": 0.9, "rif": 0.9, "downsizing": 0.85,
    "hiring freeze": 0.7, "budget cut": 0.6, "budget cuts": 0.6,
    # Burnout / overwork
    "burnout": 0.85, "burned out": 0.85, "burnt out": 0.85,
    "overworked": 0.7, "underpaid": 0.6, "exhausted": 0.5,
    "work-life balance": 0.3, "long hours": 0.4,
    # Career stagnation
    "stagnant": 0.7, "no growth": 0.7, "no career growth": 0.8,
    "dead end": 0.7, "no promotion": 0.6, "passed over": 0.6,
    # Talent flight / morale
    "exodus": 0.9, "everyone is leaving": 0.9, "people are leaving": 0.8,
    "mass departure": 0.85, "brain drain": 0.95, "attrition": 0.6,
    "toxic": 0.7, "micromanage": 0.6, "micromanagement": 0.6,
    "low morale": 0.7, "checked out": 0.6,
    # Financial / leadership distress
    "stock is tanking": 0.7, "stock tanking": 0.7, "losing money": 0.5,
    "lost the plot": 0.6, "no vision": 0.6, "leadership turnover": 0.7,
}

# Precompile word-boundary patterns once (perf: this module scores 500+ docs
# per request). Phrases are matched case-insensitively as whole tokens.
_DISTRESS_PATTERNS: list[tuple[str, float, re.Pattern]] = [
    (phrase, weight, re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE))
    for phrase, weight in DISTRESS_LEXICON.items()
]

# ---------------------------------------------------------------------------
# Fallback polarity lexicon (only used when TextBlob is unavailable)
# ---------------------------------------------------------------------------
_FALLBACK_POSITIVE = {
    "great", "excellent", "amazing", "love", "best", "generous", "smart",
    "world-class", "exciting", "supportive", "fair", "strong", "growth",
    "mentorship", "balance", "clear", "energizing", "good", "solid", "flexible",
}
_FALLBACK_NEGATIVE = {
    "burnout", "toxic", "exodus", "stagnant", "restructuring", "reorg",
    "layoffs", "overworked", "underpaid", "micromanage", "tanking", "broken",
    "brutal", "exhausting", "checked", "leaving", "gutted", "lost", "run",
    "worst", "awful", "terrible", "bad", "downsizing",
}
_TOKEN_RE = re.compile(r"[a-zA-Z'\-]+")


@dataclass(frozen=True)
class SentimentResult:
    """The output of scoring a single piece of text."""

    polarity: float            # clamped to [-1.0, 1.0]
    distress_keywords: List[str]


def _fallback_polarity(text: str) -> float:
    """Tiny lexicon scorer used only when TextBlob can't be imported.

    Returns a normalized (pos - neg) / total polarity in [-1, 1]. Crude, but it
    keeps the endpoint alive and directionally correct in a minimal sandbox.
    """
    tokens = _TOKEN_RE.findall(text.lower())
    if not tokens:
        return 0.0
    pos = sum(t in _FALLBACK_POSITIVE for t in tokens)
    neg = sum(t in _FALLBACK_NEGATIVE for t in tokens)
    if pos == 0 and neg == 0:
        return 0.0
    return max(-1.0, min(1.0, (pos - neg) / (pos + neg)))


def detect_distress_keywords(text: str) -> List[Tuple[str, float]]:
    """Return the (phrase, severity) pairs present in ``text``.

    Whole-word/phrase matching avoids false positives like matching "rif" inside
    "terrific". Order follows the lexicon definition for stable output.
    """
    hits: list[tuple[str, float]] = []
    for phrase, weight, pattern in _DISTRESS_PATTERNS:
        if pattern.search(text):
            hits.append((phrase, weight))
    return hits


def score_text(text: str) -> SentimentResult:
    """Score one document: continuous polarity + distress keywords.

    Polarity comes from TextBlob's PatternAnalyzer when available (no corpora
    download required for `.sentiment.polarity`), else the fallback lexicon.
    """
    text = text or ""
    if _TEXTBLOB_AVAILABLE:
        try:
            polarity = float(TextBlob(text).sentiment.polarity)
        except Exception:
            # Defensive: if TextBlob chokes on a specific doc, don't fail the
            # whole batch — degrade that single score to the fallback.
            polarity = _fallback_polarity(text)
    else:
        polarity = _fallback_polarity(text)

    polarity = max(-1.0, min(1.0, polarity))
    keywords = [phrase for phrase, _ in detect_distress_keywords(text)]
    return SentimentResult(polarity=polarity, distress_keywords=keywords)


def active_backend() -> str:
    """Name of the live sentiment engine, surfaced at /health."""
    return "textblob" if _TEXTBLOB_AVAILABLE else "fallback-lexicon"
