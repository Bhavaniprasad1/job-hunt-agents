"""Job Scout: reads company job boards directly and adds strong matches to the tracker.

Supported boards (all public, no login): Greenhouse, Lever, Ashby. Add companies in
config/candidate.toml under [[search.boards]].
"""
from __future__ import annotations

import datetime as dt
import html
import logging
import re
from dataclasses import dataclass

import requests

from ..config import Board, Config
from ..matching import exclusion_reason, score_posting, title_matches
from ..tracker import Tracker

log = logging.getLogger(__name__)
TIMEOUT = 20
US_HINTS = ("united states", "usa", "u.s.", "remote - us", "remote, us", "us remote", "remote (us")
US_STATES = (
    " al", " ak", " az", " ar", " ca", " co", " ct", " de", " fl", " ga", " hi", " id", " il", " in", " ia",
    " ks", " ky", " la", " me", " md", " ma", " mi", " mn", " ms", " mo", " mt", " ne", " nv", " nh", " nj",
    " nm", " ny", " nc", " nd", " oh", " ok", " or", " pa", " ri", " sc", " sd", " tn", " tx", " ut", " vt",
    " va", " wa", " wv", " wi", " wy", " dc",
)


@dataclass
class Posting:
    company: str
    title: str
    location: str
    url: str
    description: str
    platform: str
    posted: dt.date | None = None
    full_time: bool = True
    work_mode: str = ""


def _strip_html(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|/p|/li|/h\d)>", "\n", s, flags=re.I)
    return re.sub(r"<[^>]+>", " ", s)


def _ms_date(ms) -> dt.date | None:
    return dt.datetime.fromtimestamp(ms / 1000).date() if ms else None


def _iso_date(s) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def fetch_greenhouse(b: Board) -> list[Posting]:
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{b.board}/jobs", params={"content": "true"}, timeout=TIMEOUT)
    r.raise_for_status()
    return [
        Posting(b.company, j["title"], (j.get("location") or {}).get("name", ""), j["absolute_url"],
                _strip_html(j.get("content", "")), "greenhouse", _iso_date(j.get("updated_at")))
        for j in r.json().get("jobs", [])
    ]


def fetch_lever(b: Board) -> list[Posting]:
    r = requests.get(f"https://api.lever.co/v0/postings/{b.board}", params={"mode": "json"}, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json():
        cats = j.get("categories") or {}
        desc = " ".join([j.get("descriptionPlain", ""), j.get("additionalPlain", "")] +
                        [_strip_html(x.get("content", "")) for x in j.get("lists", [])])
        commitment = (cats.get("commitment") or "").lower()
        out.append(Posting(b.company, j["text"], cats.get("location", ""), j["hostedUrl"], desc, "lever",
                           _ms_date(j.get("createdAt")), full_time=("part" not in commitment and "contract" not in commitment and "intern" not in commitment),
                           work_mode=j.get("workplaceType", "")))
    return out


def fetch_ashby(b: Board) -> list[Posting]:
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{b.board}", params={"includeCompensation": "true"}, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        comp = (j.get("compensation") or {}).get("compensationTierSummary", "")
        out.append(Posting(b.company, j["title"], j.get("location", ""), j.get("jobUrl") or j.get("applyUrl"),
                           f"{j.get('descriptionPlain', '')}\n{comp}", "ashby", _iso_date(j.get("publishedAt")),
                           full_time=(j.get("employmentType", "FullTime") == "FullTime"),
                           work_mode=j.get("workplaceType", "") or ("Remote" if j.get("isRemote") else "")))
    return out


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}


def is_us(location: str) -> bool:
    loc = " " + location.lower().replace(",", " ")
    return any(h in loc for h in US_HINTS) or any(loc.rstrip().endswith(s) or s + " " in loc + " " for s in US_STATES) or loc.strip() in ("remote", "")


def work_mode(p: Posting) -> str:
    if p.work_mode:
        return p.work_mode.title()
    t = f"{p.location} {p.description[:600]}".lower()
    return "Remote" if "remote" in t else "Hybrid" if "hybrid" in t else "Onsite"


def sponsorship_note(text: str) -> str:
    m = re.search(r"[^.\n]*\b(sponsor\w*|e-verify|visa)\b[^.\n]*", text, re.I)
    return m.group(0).strip()[:240] if m else "Not stated"


def run(cfg: Config, tracker: Tracker, limit: int | None = None) -> dict:
    limit = limit or int(cfg.search.get("daily_target", 50))
    min_match = float(cfg.search.get("min_match", 0.75))
    max_age = int(cfg.search.get("max_age_days", 30))
    cutoff = dt.date.today() - dt.timedelta(days=max_age)
    added, skipped, errors = 0, {}, []
    candidates = []
    for b in cfg.boards:
        fetch = FETCHERS.get(b.platform.lower())
        if not fetch:
            errors.append(f"{b.company}: unknown platform {b.platform}")
            continue
        try:
            postings = fetch(b)
        except requests.RequestException as e:
            errors.append(f"{b.company}: {e}")
            continue
        for p in postings:
            if not title_matches(p.title, cfg.search.get("titles", [])):
                continue
            why = None
            if not p.full_time:
                why = "not full time"
            elif p.posted and p.posted < cutoff:
                why = "older than cutoff"
            elif not is_us(p.location):
                why = "outside the US"
            elif tracker.has_job(p.url, p.company, p.title):
                why = "already tracked"
            if why:
                skipped[why] = skipped.get(why, 0) + 1
                continue
            m = score_posting(p.description, cfg.skills, int(cfg.candidate.get("years_experience", 0)),
                              int(cfg.search.get("max_years_required", 8)))
            if not m.ok:
                skipped[m.excluded_reason] = skipped.get(m.excluded_reason, 0) + 1
                continue
            if m.score < min_match:
                skipped["below match threshold"] = skipped.get("below match threshold", 0) + 1
                continue
            candidates.append((m, p))
    candidates.sort(key=lambda x: x[0].score, reverse=True)
    for m, p in candidates[:limit]:
        tracker.add_job(
            Company=p.company, Role=p.title, Location=p.location, **{
                "Work mode": work_mode(p), "Match %": m.score, "Sponsorship notes": sponsorship_note(p.description),
                "Job link": p.url, "Platform": p.platform,
                "Notes": ("Missing: " + ", ".join(m.missing[:3])) if m.missing else "",
            })
        added += 1
    return {"added": added, "skipped": skipped, "errors": errors}


__all__ = ["run", "Posting", "exclusion_reason"]
