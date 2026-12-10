"""Scout: finds full-time roles across the whole US that strongly match the candidate.

No company list is needed. Each run:
  1. Searches by role (every target title) across LinkedIn, Indeed, ZipRecruiter, Glassdoor and
     Google Jobs with the open-source JobSpy library (no keys), plus JSearch and Adzuna if keys are set.
  2. Learns every company career site those results point to (Workday, Greenhouse, Lever,
     Ashby) and saves it, so the company list grows by itself.
  3. Reads every known career site directly, including Workday sites such as Walmart and CVS.
  4. Filters, scores and adds the best matches to the tracker as Found.
Optional extra sites can be listed in config/candidate.toml under [[search.boards]].
"""
from __future__ import annotations

import datetime as dt
import logging
import re

import requests

from .. import sources
from ..config import Config
from ..matching import score_posting, title_matches
from ..sources import Posting, Site, SiteRegistry, site_from_url
from ..tracker import Tracker

log = logging.getLogger(__name__)

US_HINTS = ("united states", "usa", "u.s.", "remote - us", "remote, us", "us remote", "remote (us", "us-remote")
US_STATES = {
    "al", "ak", "az", "ar", "ca", "co", "ct", "de", "fl", "ga", "hi", "id", "il", "in", "ia", "ks", "ky", "la",
    "me", "md", "ma", "mi", "mn", "ms", "mo", "mt", "ne", "nv", "nh", "nj", "nm", "ny", "nc", "nd", "oh", "ok",
    "or", "pa", "ri", "sc", "sd", "tn", "tx", "ut", "vt", "va", "wa", "wv", "wi", "wy", "dc",
}
NON_US = ("canada", "india", "united kingdom", "london", "toronto", "bangalore", "bengaluru", "hyderabad",
          "mexico", "germany", "ireland", "poland", "philippines", "singapore", "brazil", "spain", "netherlands")


def is_us(location: str) -> bool:
    loc = (location or "").lower()
    if any(n in loc for n in NON_US):
        return False
    if not loc.strip() or loc.strip() == "remote" or any(h in loc for h in US_HINTS):
        return True
    tokens = set(re.split(r"[^a-z]+", loc))
    return bool(tokens & US_STATES)


def work_mode(p: Posting) -> str:
    if p.work_mode:
        return p.work_mode.title()
    t = f"{p.location} {p.description[:800]}".lower()
    return "Remote" if "remote" in t else "Hybrid" if "hybrid" in t else "Onsite"


def sponsorship_note(text: str) -> str:
    m = re.search(r"[^.\n]*\b(sponsor\w*|e-verify|visa)\b[^.\n]*", text, re.I)
    return m.group(0).strip()[:240] if m else "Not stated"


def gather(cfg: Config, registry: SiteRegistry, errors: list[str]) -> list[Posting]:
    titles = cfg.search.get("titles", [])
    max_age = int(cfg.search.get("max_age_days", 30))
    found: list[Posting] = []
    for b in cfg.boards:  # optional extra sites from the config
        registry.add(Site(b.platform.lower(), b.board, host=getattr(b, "host", ""), company=b.company))
    for title in titles:
        for search in (sources.jobspy, sources.jsearch, sources.adzuna):
            try:
                results = search(title, max_age)
            except Exception as e:  # noqa: BLE001  scrapers fail in many ways; keep going
                log.warning("%s '%s' failed: %s", search.__name__, title, e)
                errors.append(f"{search.__name__} '{title}': {e}")
                continue
            for p in results:
                registry.add(site_from_url(p.url, p.company))
            found += results
    for site in list(registry):
        try:
            found += sources.read_site(site, titles)
        except (requests.RequestException, ValueError, KeyError) as e:
            errors.append(f"{site.platform} {site.slug}: {e}")
    return found


def run(cfg: Config, tracker: Tracker, limit: int | None = None) -> dict:
    limit = limit or int(cfg.search.get("daily_target", 50))
    min_match = float(cfg.search.get("min_match", 0.75))
    cutoff = dt.date.today() - dt.timedelta(days=int(cfg.search.get("max_age_days", 30)))
    registry = SiteRegistry(cfg.work_folder / "discovered_boards.json")
    known_before = len(registry)
    errors: list[str] = []
    postings = gather(cfg, registry, errors)
    registry.save()

    skipped: dict[str, int] = {}
    seen: set = set()
    candidates = []

    def skip(why: str) -> None:
        skipped[why] = skipped.get(why, 0) + 1

    for p in postings:
        key = (p.company.lower().strip(), re.sub(r"\W+", " ", p.title.lower()).strip())
        if not p.url or key in seen:
            continue
        seen.add(key)
        if not title_matches(p.title, cfg.search.get("titles", [])):
            continue
        if not p.full_time:
            skip("not full time"); continue
        if p.posted and p.posted < cutoff:
            skip("older than cutoff"); continue
        if not is_us(p.location):
            skip("outside the US"); continue
        if tracker.has_job(p.url, p.company, p.title):
            skip("already tracked"); continue
        m = score_posting(p.description, cfg.skills, int(cfg.candidate.get("years_experience", 0)),
                          int(cfg.search.get("max_years_required", 8)),
                          int(cfg.search.get("stretch_years", 2)))
        if not m.ok:
            skip(m.excluded_reason); continue
        if m.score < min_match:
            skip("below match threshold"); continue
        candidates.append((m, p))

    candidates.sort(key=lambda x: x[0].score, reverse=True)
    for m, p in candidates[:limit]:
        tracker.add_job(
            Company=p.company, Role=p.title, Location=p.location, **{
                "Work mode": work_mode(p), "Match %": m.score, "Sponsorship notes": sponsorship_note(p.description),
                "Job link": p.url, "Platform": p.platform,
                "Notes": (f"Found via {p.source}. " + ("Missing: " + ", ".join(m.missing[:3]) if m.missing else "")).strip(),
            })
    return {"added": min(limit, len(candidates)), "searched": len(postings),
            "new_career_sites": len(registry) - known_before, "career_sites_known": len(registry),
            "skipped": skipped, "errors": errors[:10]}
