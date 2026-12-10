"""Score a posting against the candidate's skills and filter out roles that cannot work."""
from __future__ import annotations

import re
from dataclasses import dataclass

# Phrases that make a role a non-starter for someone who needs sponsorship.
EXCLUDE_PATTERNS: dict[str, str] = {
    "security clearance": r"\b(active|current|secret|top secret|ts/sci|dod)\b[^.]{0,40}\bclearance\b|\bclearance (is )?required\b",
    "US citizens only": r"\bmust be (a )?u\.?s\.? citizen\b|\bu\.?s\.? citizenship (is )?required\b|\bcitizens only\b",
    "no sponsorship": r"\b(no|not|unable to|cannot|will not|won't|does not|do not)\b[^.]{0,40}\bsponsor(ship)?\b|\bwithout (the need for )?(visa )?sponsorship\b",
    "export control (US person)": r"\bitar\b|\bexport control\b|\bu\.?s\.? person\b",
    "green card or citizen only": r"\b(gc|green card)( holders?)? (or|and|/) (usc|u\.?s\.? citizens?)\b|\busc\s*/\s*gc\b",
    "contract only": r"\b(c2c|corp to corp|corp-to-corp|1099)\b|\bcontract (only|position|role)\b",
}

YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to)?\s*(?:\d{1,2})?\s*\+?\s*years", re.I)


@dataclass
class Match:
    score: float
    found: list[str]
    missing: list[str]
    excluded_reason: str | None = None
    years_required: int | None = None

    @property
    def ok(self) -> bool:
        return self.excluded_reason is None


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def exclusion_reason(text: str) -> str | None:
    t = _norm(text)
    for reason, pattern in EXCLUDE_PATTERNS.items():
        if re.search(pattern, t):
            return reason
    return None


def years_required(text: str) -> int | None:
    vals = [int(m.group(1)) for m in YEARS_RE.finditer(text) if int(m.group(1)) <= 20]
    return min(vals) if vals else None


def skill_present(skill: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", text) is not None


def score_posting(text: str, skills: list[str], candidate_years: int = 0, max_years: int = 8, stretch_years: int = 2) -> Match:
    """Share of the candidate's skills that the posting asks for, weighted to the
    skills the posting actually mentions, minus a penalty for seniority gaps."""
    t = _norm(text)
    mentioned = [s for s in skills if skill_present(s, t)]
    # The posting's "asks" we can recognise are the skills it mentions. A posting that
    # mentions many of our skills is a strong match; one that mentions few is weak.
    coverage = len(mentioned) / max(8, min(len(skills), 14))
    score = min(1.0, coverage)
    yrs = years_required(text)
    if yrs is not None and candidate_years and yrs > candidate_years + stretch_years:
        score -= 0.1 * (yrs - candidate_years - stretch_years)
    reason = exclusion_reason(text)
    if reason is None and yrs is not None and yrs > max_years:
        reason = f"requires {yrs}+ years"
    missing = [s for s in skills[:12] if s not in mentioned]
    return Match(round(max(0.0, score), 2), mentioned, missing, reason, yrs)


def title_matches(title: str, targets: list[str]) -> bool:
    t = title.lower()
    if any(w in t for w in ("intern", "principal", "director", "vp ", "head of", "staff ")):
        return False
    return any(target.lower() in t for target in targets) or (
        ("ai" in t.split() or "ml" in t.split() or "python" in t) and "engineer" in t
    )


def salary_answer(posting_text: str, answers: dict) -> int:
    """Midpoint of a posted salary range, else the configured default."""
    nums = [
        int(n.replace(",", "")) * (1000 if k else 1)
        for n, k in re.findall(r"\$\s?(\d{2,3}(?:,\d{3})?)\s?(k)?", posting_text, re.I)
    ]
    nums = [n for n in nums if 30_000 <= n <= 600_000]
    if len(nums) >= 2 and answers.get("salary_when_range_posted") == "midpoint":
        return int(round((min(nums[:2]) + max(nums[:2])) / 2, -3))
    return int(answers.get("salary_when_none_posted", 0))
