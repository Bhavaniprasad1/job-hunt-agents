import datetime as dt
from pathlib import Path

import pytest
from docx import Document

from jobhunt import sources
from jobhunt.agents import scout
from jobhunt.config import load_config
from jobhunt.sources import Posting, Site, SiteRegistry, site_from_url
from jobhunt.tracker import Tracker

EXAMPLE = Path(__file__).parents[1] / "config" / "candidate.example.toml"
STRONG = "Python FastAPI React TypeScript LLM RAG LangChain LangGraph AWS Lambda Docker Kubernetes PostgreSQL. We sponsor visas."
TODAY = dt.date.today()


@pytest.fixture
def cfg(tmp_path):
    c = load_config(EXAMPLE)
    c.paths["work_folder"] = str(tmp_path)
    return c


@pytest.mark.parametrize("url,expected", [
    ("https://walmart.wd5.myworkdayjobs.com/en-US/WalmartExternal/job/Bentonville-AR/Software-Engineer-III_R-123",
     Site("workday", "walmart/WalmartExternal", host="walmart.wd5.myworkdayjobs.com")),
    ("https://cvshealth.wd1.myworkdayjobs.com/CVS_Health_Careers/job/x", Site("workday", "cvshealth/CVS_Health_Careers", host="cvshealth.wd1.myworkdayjobs.com")),
    ("https://job-boards.greenhouse.io/stripe/jobs/123", Site("greenhouse", "stripe")),
    ("https://jobs.lever.co/acme/abc-123", Site("lever", "acme")),
    ("https://jobs.ashbyhq.com/Ramp/xyz", Site("ashby", "Ramp")),
    ("https://www.linkedin.com/jobs/view/123", None),
])
def test_site_from_url(url, expected):
    assert site_from_url(url) == expected


def test_is_us():
    assert scout.is_us("Bentonville, AR") and scout.is_us("Remote - US") and scout.is_us("New York, NY")
    assert not scout.is_us("Toronto, ON, Canada") and not scout.is_us("Bengaluru, India")


def test_scout_searches_by_role_and_learns_sites(cfg, monkeypatch):
    search_hits = [
        Posting("Walmart", "Senior AI Engineer", "Bentonville, AR",
                "https://walmart.wd5.myworkdayjobs.com/en-US/WalmartExternal/job/AI_R-1", STRONG, "workday", TODAY, source="jsearch"),
        Posting("Acme", "AI Engineer", "London, UK", "https://jobs.lever.co/acme/1", STRONG, "lever", TODAY, source="jsearch"),
        Posting("Defense Co", "GenAI Engineer", "Remote - US", "https://x.com/3", STRONG + " Must be a U.S. citizen.", "other", TODAY, source="jsearch"),
        Posting("Coffee Co", "Barista", "Seattle, WA", "https://x.com/4", STRONG, "other", TODAY, source="jsearch"),
    ]
    workday_hits = [Posting("Walmart", "Software Engineer III, GenAI", "Sunnyvale, CA",
                            "https://walmart.wd5.myworkdayjobs.com/WalmartExternal/job/2", STRONG, "workday", TODAY, source="workday")]
    calls = {"jsearch": 0}

    def fake_jsearch(title, age):
        calls["jsearch"] += 1
        return search_hits if calls["jsearch"] == 1 else []

    monkeypatch.setattr(sources, "jobspy", fake_jsearch)
    monkeypatch.setattr(sources, "jsearch", lambda title, age: [])
    monkeypatch.setattr(sources, "adzuna", lambda title, age: [])
    monkeypatch.setattr(sources, "read_site", lambda site, titles: workday_hits if site.platform == "workday" else [])
    t = Tracker(cfg.tracker_path)
    out = scout.run(cfg, t)
    assert out["added"] == 2                       # Walmart from search + Walmart from its Workday site
    assert out["new_career_sites"] == 2            # Walmart Workday + Acme Lever learned
    assert out["skipped"] == {"outside the US": 1, "US citizens only": 1}
    assert {j["Company"] for j in t.jobs()} == {"Walmart"}
    assert len(SiteRegistry(cfg.work_folder / "discovered_boards.json")) == 2
    assert scout.run(cfg, t)["added"] == 0         # nothing added twice


def test_workday_reader(monkeypatch):
    class R:
        def __init__(self, data, code=200): self._d, self.status_code = data, code
        def json(self): return self._d
        def raise_for_status(self): pass

    def post(url, json, headers, timeout):
        assert url == "https://walmart.wd5.myworkdayjobs.com/wday/cxs/walmart/WalmartExternal/jobs"
        return R({"jobPostings": [{"title": "AI Engineer", "externalPath": "/job/Bentonville/AI-Engineer_R-1", "postedOn": "Posted 3 Days Ago"}]})

    def get(url, headers, timeout):
        return R({"jobPostingInfo": {"title": "AI Engineer", "location": "Bentonville, AR", "jobDescription": "<p>Python, LLM</p>",
                                     "timeType": "Full time", "startDate": str(TODAY),
                                     "externalUrl": "https://walmart.wd5.myworkdayjobs.com/WalmartExternal/job/Bentonville/AI-Engineer_R-1"}})

    monkeypatch.setattr(sources.requests, "post", post)
    monkeypatch.setattr(sources.requests, "get", get)
    site = Site("workday", "walmart/WalmartExternal", host="walmart.wd5.myworkdayjobs.com", company="Walmart")
    jobs = sources.workday(site, ["AI Engineer", "Python Developer"])
    assert len(jobs) == 1 and jobs[0].company == "Walmart" and "Python" in jobs[0].description and jobs[0].full_time


def test_jobspy_parsing(monkeypatch):
    import sys, types
    import pandas as pd
    rows = [
        {"site": "linkedin", "title": "AI Engineer", "company": "Walmart", "location": "Bentonville, AR",
         "job_url": "https://www.linkedin.com/jobs/view/1",
         "job_url_direct": "https://walmart.wd5.myworkdayjobs.com/WalmartExternal/job/AI_R-1",
         "description": "Python LLM", "job_type": "fulltime", "date_posted": TODAY, "is_remote": False,
         "min_amount": 100000.0, "max_amount": 120000.0, "interval": "yearly"},
        {"site": "indeed", "title": "Python Developer", "company": "Acme", "location": "Remote",
         "job_url": "https://www.indeed.com/viewjob?jk=2", "job_url_direct": float("nan"),
         "description": "Django", "job_type": "contract", "date_posted": float("nan"), "is_remote": True,
         "min_amount": float("nan"), "max_amount": float("nan"), "interval": None},
    ]
    fake = types.ModuleType("jobspy")
    fake.scrape_jobs = lambda **kw: pd.DataFrame(rows)
    monkeypatch.setitem(sys.modules, "jobspy", fake)
    jobs = sources.jobspy("AI Engineer")
    assert jobs[0].platform == "workday" and jobs[0].url.startswith("https://walmart")
    assert "$100,000 - $120,000" in jobs[0].description and jobs[0].source == "jobspy/linkedin"
    assert jobs[1].url.startswith("https://www.indeed.com") and not jobs[1].full_time and jobs[1].work_mode == "Remote"


def test_jsearch_without_key_returns_nothing(monkeypatch):
    monkeypatch.delenv("JSEARCH_API_KEY", raising=False)
    assert sources.jsearch("AI Engineer") == []


FORM = """<html><body><form>
<label for=fn>First Name *</label><input id=fn required>
<label for=ln>Last Name *</label><input id=ln required>
<label for=em>Email *</label><input id=em type=email required>
<label for=rs>Resume/CV</label><input id=rs type=file>
<label for=sp>Will you now or in the future require sponsorship?</label>
<select id=sp required><option></option><option>Yes</option><option>No</option></select>
<label for=q>Why do you want to work here? *</label><textarea id=q required></textarea>
</form></body></html>"""


def test_fill_form_parks_unknown_questions(cfg, tmp_path):
    from playwright.sync_api import sync_playwright
    from jobhunt.agents.artist import fill_form

    resume = tmp_path / "r.docx"; Document().save(resume)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.set_content(FORM)
        missing = fill_form(page, cfg, "", resume, resume)
        assert page.input_value("#fn") == "Your" and page.input_value("#ln") == "Name"
        assert page.input_value("#em") == "you@example.com"
        assert page.input_value("#sp") == "Yes"
        assert missing == ["Why do you want to work here? *"]
        b.close()
