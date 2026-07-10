"""Fit scoring — pure, no I/O, no LLM.

A job's fit for a user is ``0.5 * keyword + 0.5 * semantic``:
- keyword: fraction of the user's CV terms (skills + past role titles) that appear in the
  job text, matched on word boundaries.
- semantic: cosine relevance of the job to the CV, supplied by the caller (pgvector).
"""

import re

KEYWORD_WEIGHT = 0.5
SEMANTIC_WEIGHT = 0.5

_STRONG = 0.75
_GOOD = 0.5


def clamp01(x: float) -> float:
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def normalize_terms(terms: list[str]) -> list[str]:
    """Lowercase, strip, drop blanks/very short tokens, de-dupe (order-preserving)."""
    seen: set[str] = set()
    out: list[str] = []
    for t in terms:
        t = (t or "").strip().lower()
        if len(t) < 2 or t in seen:
            continue
        seen.add(t)
        out.append(t)
    return out


def keyword_score(cv_terms: list[str], job_text: str) -> tuple[float, list[str]]:
    """Fraction of ``cv_terms`` present in ``job_text``. Returns (0..1, matched terms)."""
    terms = normalize_terms(cv_terms)
    if not terms:
        return 0.0, []

    text = job_text or ""
    matched = [t for t in terms if re.search(rf"\b{re.escape(t)}\b", text, re.IGNORECASE)]
    return len(matched) / len(terms), matched


def compute_fit(keyword: float, semantic: float) -> int:
    """Blend the two halves into a 0–100 integer score."""
    blended = KEYWORD_WEIGHT * clamp01(keyword) + SEMANTIC_WEIGHT * clamp01(semantic)
    return round(100 * blended)


def _semantic_label(semantic: float) -> str:
    s = clamp01(semantic)
    if s >= _STRONG:
        return "strong"
    if s >= _GOOD:
        return "good"
    return "weak"


def build_reason(matched: list[str], total_terms: int, semantic: float) -> str:
    """Human-readable explanation of the score — no LLM."""
    if total_terms and matched:
        shown = ", ".join(matched[:6])
        more = "" if len(matched) <= 6 else ", …"
        kw = f"Matched {len(matched)}/{total_terms} skills ({shown}{more})"
    elif total_terms:
        kw = f"Matched 0/{total_terms} skills"
    else:
        kw = "No CV skills on file"
    return f"{kw}; {_semantic_label(semantic)} semantic match ({clamp01(semantic):.2f})."
