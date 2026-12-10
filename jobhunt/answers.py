"""Map an application question to the candidate's standard answer.

Returns None when the question is not covered, so the Applier parks the job on
'Needs you' instead of guessing.
"""
from __future__ import annotations

import re

from .config import Config


def answer_for(question: str, cfg: Config, posting_text: str = "") -> str | None:
    from .matching import salary_answer

    q = re.sub(r"\s+", " ", question.lower()).strip(" *:?")
    c, a = cfg.candidate, cfg.answers
    first, _, last = c.get("name", "").partition(" ")
    rules: list[tuple[str, str | None]] = [
        (r"\bfirst name\b|^given name", first),
        (r"\blast name\b|surname|family name", last.split()[-1] if last else ""),
        (r"\bpreferred name\b", first),
        (r"^(full )?name$|^your name", c.get("name")),
        (r"e-?mail", c.get("email")),
        (r"phone|mobile", c.get("phone")),
        (r"linkedin", c.get("linkedin")),
        (r"github", c.get("github")),
        (r"website|portfolio", c.get("github") or c.get("linkedin")),
        (r"current (location|city)|^location|where are you (located|based)|city", c.get("location")),
        (r"sponsor", None),  # handled below, wording matters
        (r"(legally )?authori[sz]ed to work|eligible to work|right to work", a.get("authorized_now")),
        (r"visa|immigration status|work permit", a.get("visa")),
        (r"salary|compensation|pay expectation|desired pay", None),  # handled below
        (r"relocat", a.get("relocate")),
        (r"remote|hybrid|on-?site|in office|in-office", "Yes"),
        (r"\bgender\b|\bsex\b", a.get("gender")),
        (r"hispanic|latino", a.get("hispanic_latino")),
        (r"\brace\b|ethnic", a.get("race")),
        (r"veteran", a.get("veteran")),
        (r"disabilit", a.get("disability")),
        (r"years of (professional )?experience|how many years", str(c.get("years_experience", ""))),
        (r"how did you hear|source", "Company careers page"),
        (r"previously (worked|been employed)|former employee|worked (here|for us) before", "No"),
        (r"18 years|at least 18|legal age", "Yes"),
        (r"background check|drug (test|screen)", "Yes"),
        (r"current(ly)? employ|current company|current employer", None),
    ]
    if "sponsor" in q:
        future = any(w in q for w in ("future", "now or", "at any time", "will you", "eventually"))
        return a.get("sponsorship_now_or_future") if future or "now" not in q else a.get("sponsorship_now_only")
    if re.search(r"salary|compensation|pay expectation|desired pay", q):
        amount = salary_answer(posting_text, a)
        return f"{amount}" if amount else None
    for pattern, value in rules:
        if re.search(pattern, q):
            return value or None
    return None
