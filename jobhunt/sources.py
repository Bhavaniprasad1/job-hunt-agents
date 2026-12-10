"""Where Scout finds jobs.

Search by role across the whole US (no company list needed):
  - JobSpy   (open source, no keys: LinkedIn, Indeed, ZipRecruiter, Glassdoor, Google Jobs)
             pip install python-jobspy
  Optional, if keys are set:
  - JSearch  (Google for Jobs: LinkedIn, Indeed, ZipRecruiter, Glassdoor, company career pages)
             key: JSEARCH_API_KEY  (RapidAPI, free plan)
  - Adzuna   (job search engine aggregating thousands of sites)
             keys: ADZUNA_APP_ID, ADZUNA_APP_KEY  (free plan)

Then read company career sites directly, including ones Scout discovered on its own:
  - Workday     (Walmart, CVS Health and many large employers)   {tenant}.wd{N}.myworkdayjobs.com
  - Greenhouse, Lever, Ashby (most tech companies and startups)

Every career site a search result points to is saved to discovered_boards.json in the
work folder, so the list of companies grows by itself and is searched on every run.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests

log = logging.getLogger(__name__)
TIMEOUT = 20
UA = {"User-Agent": "Mozilla/5.0 (job-hunt-agents)"}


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
    source: str = ""


@dataclass(frozen=True)
class Site:
    """A company career site Scout can read directly."""
    platform: str            # greenhouse | lever | ashby | workday
    slug: str                # board slug, or "tenant/site" for Workday
    host: str = ""           # Workday host, e.g. walmart.wd5.myworkdayjobs.com
    company: str = field(default="", compare=False)


def strip_html(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|/p|/li|/h\d)\s*/?>", "\n", s, flags=re.I)
    return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", s))


def iso_date(s) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------- discovery

WORKDAY_RE = re.compile(r"^(?P<tenant>[a-z0-9-]+)\.(?P<wd>wd\d+)\.myworkdayjobs\.com$")


def site_from_url(url: str, company: str = "") -> Site | None:
    """Recognise a company career site from any job URL."""
    try:
        u = urlparse(url)
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    parts = [p for p in u.path.split("/") if p]
    if host in ("boards.greenhouse.io", "job-boards.greenhouse.io") and parts:
        return Site("greenhouse", parts[0].lower(), company=company)
    if host == "jobs.lever.co" and parts:
        return Site("lever", parts[0].lower(), company=company)
    if host == "jobs.ashbyhq.com" and parts:
        return Site("ashby", parts[0], company=company)
    m = WORKDAY_RE.match(host)
    if m and parts:
        if re.fullmatch(r"[a-z]{2}-[A-Z]{2}", parts[0]):
            parts = parts[1:]
        if parts and parts[0] not in ("wday", "job"):
            return Site("workday", f"{m['tenant']}/{parts[0]}", host=host, company=company)
    return None


class SiteRegistry:
    """Career sites Scout has found, saved between runs."""

    def __init__(self, path: Path):
        self.path = path
        self.sites: dict[tuple, Site] = {}
        if path.exists():
            for d in json.loads(path.read_text(encoding="utf-8")):
                s = Site(**d)
                self.sites[(s.platform, s.slug)] = s

    def add(self, site: Site | None) -> bool:
        if site is None or (site.platform, site.slug) in self.sites:
            return False
        self.sites[(site.platform, site.slug)] = site
        return True

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([asdict(s) for s in self.sites.values()], indent=1), encoding="utf-8")

    def __iter__(self):
        return iter(self.sites.values())

    def __len__(self):
        return len(self.sites)


# ---------------------------------------------------------------- search by role

JOBSPY_SITES = ["indeed", "linkedin", "zip_recruiter", "glassdoor", "google"]


def jobspy(title: str, max_age_days: int = 30, results: int = 50, sites: list[str] | None = None) -> list[Posting]:
    """Search LinkedIn, Indeed, ZipRecruiter, Glassdoor and Google Jobs at once with the open-source
    JobSpy library (pip install python-jobspy). No API keys."""
    try:
        from jobspy import scrape_jobs
    except ImportError:
        log.warning("JobSpy not installed: pip install python-jobspy")
        return []
    df = scrape_jobs(
        site_name=sites or JOBSPY_SITES,
        search_term=title,
        google_search_term=f"{title} jobs in United States since last month",
        location="United States",
        country_indeed="USA",
        results_wanted=results,
        hours_old=max_age_days * 24,
        linkedin_fetch_description=True,
        verbose=0,
    )
    out = []
    for r in df.to_dict("records"):
        def val(k):
            v = r.get(k)
            return None if v is None or (isinstance(v, float) and v != v) else v
        url = val("job_url_direct") or val("job_url") or ""
        pay = ""
        if val("min_amount") and val("max_amount"):
            pay = f"\nSalary: ${int(val('min_amount')):,} - ${int(val('max_amount')):,} {val('interval') or ''}"
        job_type = str(val("job_type") or "fulltime").lower()
        posted = val("date_posted")
        site = site_from_url(url)
        out.append(Posting(
            str(val("company") or ""), str(val("title") or ""), str(val("location") or ""), url,
            str(val("description") or "") + pay, site.platform if site else "other",
            posted if isinstance(posted, dt.date) else iso_date(posted),
            full_time=("full" in job_type or job_type in ("", "none")),
            work_mode="Remote" if val("is_remote") else "", source=f"jobspy/{val('site') or ''}"))
    return out


def jsearch(title: str, max_age_days: int = 30, pages: int = 1) -> list[Posting]:
    key = os.environ.get("JSEARCH_API_KEY")
    if not key:
        return []
    age = "today" if max_age_days <= 1 else "3days" if max_age_days <= 3 else "week" if max_age_days <= 7 else "month"
    r = requests.get(
        "https://jsearch.p.rapidapi.com/search",
        params={"query": f"{title} in USA", "page": 1, "num_pages": pages, "country": "us",
                "date_posted": age, "employment_types": "FULLTIME"},
        headers={"X-RapidAPI-Key": key, "X-RapidAPI-Host": "jsearch.p.rapidapi.com"}, timeout=TIMEOUT * 2)
    r.raise_for_status()
    out = []
    for j in r.json().get("data", []):
        direct = next((o["apply_link"] for o in j.get("apply_options") or [] if o.get("is_direct")), None)
        url = direct or j.get("job_apply_link") or j.get("job_google_link")
        loc = ", ".join(x for x in (j.get("job_city"), j.get("job_state")) if x) or ("Remote" if j.get("job_is_remote") else "United States")
        out.append(Posting(
            j.get("employer_name", ""), j.get("job_title", ""), loc, url, j.get("job_description", ""),
            platform=(site_from_url(url).platform if site_from_url(url) else "other"),
            posted=iso_date(j.get("job_posted_at_datetime_utc")),
            full_time=(j.get("job_employment_type") or "FULLTIME").upper().startswith("FULL"),
            work_mode="Remote" if j.get("job_is_remote") else "", source="jsearch"))
    return out


def adzuna(title: str, max_age_days: int = 30) -> list[Posting]:
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        return []
    r = requests.get(
        "https://api.adzuna.com/v1/api/jobs/us/search/1",
        params={"app_id": app_id, "app_key": app_key, "what_phrase": title, "results_per_page": 50,
                "max_days_old": max_age_days, "full_time": 1, "content-type": "application/json"},
        timeout=TIMEOUT)
    r.raise_for_status()
    return [
        Posting((j.get("company") or {}).get("display_name", ""), j.get("title", ""),
                (j.get("location") or {}).get("display_name", ""), j.get("redirect_url", ""),
                strip_html(j.get("description", "")), "other", iso_date(j.get("created")),
                full_time=(j.get("contract_time") in (None, "full_time")), source="adzuna")
        for j in r.json().get("results", [])
    ]


# ---------------------------------------------------------------- company career sites

def greenhouse(site: Site) -> list[Posting]:
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{site.slug}/jobs", params={"content": "true"}, timeout=TIMEOUT)
    r.raise_for_status()
    return [Posting(site.company or site.slug, j["title"], (j.get("location") or {}).get("name", ""), j["absolute_url"],
                    strip_html(j.get("content", "")), "greenhouse", iso_date(j.get("updated_at")), source="greenhouse")
            for j in r.json().get("jobs", [])]


def lever(site: Site) -> list[Posting]:
    r = requests.get(f"https://api.lever.co/v0/postings/{site.slug}", params={"mode": "json"}, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json():
        cats = j.get("categories") or {}
        commit = (cats.get("commitment") or "").lower()
        desc = " ".join([j.get("descriptionPlain", ""), j.get("additionalPlain", "")] + [strip_html(x.get("content", "")) for x in j.get("lists", [])])
        out.append(Posting(site.company or site.slug, j["text"], cats.get("location", ""), j["hostedUrl"], desc, "lever",
                           dt.datetime.fromtimestamp(j["createdAt"] / 1000).date() if j.get("createdAt") else None,
                           full_time=not any(w in commit for w in ("part", "contract", "intern", "temp")),
                           work_mode=j.get("workplaceType", ""), source="lever"))
    return out


def ashby(site: Site) -> list[Posting]:
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{site.slug}", params={"includeCompensation": "true"}, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        comp = (j.get("compensation") or {}).get("compensationTierSummary", "")
        out.append(Posting(site.company or site.slug, j["title"], j.get("location", ""), j.get("jobUrl") or j.get("applyUrl"),
                           f"{j.get('descriptionPlain', '')}\n{comp}", "ashby", iso_date(j.get("publishedAt")),
                           full_time=j.get("employmentType", "FullTime") == "FullTime",
                           work_mode=j.get("workplaceType", "") or ("Remote" if j.get("isRemote") else ""), source="ashby"))
    return out


def _workday_posted(text: str) -> dt.date | None:
    t = (text or "").lower()
    today = dt.date.today()
    if "today" in t:
        return today
    if "yesterday" in t:
        return today - dt.timedelta(days=1)
    m = re.search(r"(\d+)\+?\s*days", t)
    return today - dt.timedelta(days=int(m.group(1))) if m else None


def workday(site: Site, titles: list[str], per_title: int = 20) -> list[Posting]:
    """Search one company's Workday career site by each target title, then read the matching postings."""
    tenant, career_site = site.slug.split("/", 1)
    base = f"https://{site.host}/wday/cxs/{tenant}/{career_site}"
    seen, out = set(), []
    for title in titles:
        r = requests.post(f"{base}/jobs", json={"appliedFacets": {}, "limit": per_title, "offset": 0, "searchText": title},
                          headers={**UA, "Accept": "application/json"}, timeout=TIMEOUT)
        r.raise_for_status()
        for j in r.json().get("jobPostings", []):
            path = j.get("externalPath")
            if not path or path in seen:
                continue
            seen.add(path)
            d = requests.get(base + path, headers={**UA, "Accept": "application/json"}, timeout=TIMEOUT)
            if d.status_code != 200:
                continue
            info = d.json().get("jobPostingInfo", {})
            out.append(Posting(
                site.company or tenant.title(), info.get("title") or j.get("title", ""),
                info.get("location") or j.get("locationsText", ""),
                info.get("externalUrl") or f"https://{site.host}/{career_site}{path}",
                strip_html(info.get("jobDescription", "")), "workday",
                iso_date(info.get("startDate")) or _workday_posted(j.get("postedOn", "")),
                full_time="full" in (info.get("timeType") or "Full time").lower(), source="workday"))
    return out


def read_site(site: Site, titles: list[str]) -> list[Posting]:
    if site.platform == "workday":
        return workday(site, titles)
    return {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}[site.platform](site)
