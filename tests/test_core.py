import datetime as dt
from pathlib import Path

import pytest

from jobhunt.agents.email_agent import classify, process
from jobhunt.answers import answer_for
from jobhunt.config import load_config
from jobhunt.dashboard import data
from jobhunt.matching import exclusion_reason, salary_answer, score_posting, title_matches
from jobhunt.tracker import Tracker

EXAMPLE = Path(__file__).parents[1] / "config" / "candidate.example.toml"


@pytest.fixture
def cfg(tmp_path):
    c = load_config(EXAMPLE)
    c.paths["work_folder"] = str(tmp_path)
    return c


@pytest.mark.parametrize("text,reason", [
    ("Active Secret clearance required.", "security clearance"),
    ("Candidates must be a U.S. citizen.", "US citizens only"),
    ("We are unable to sponsor visas for this role.", "no sponsorship"),
    ("This role is subject to ITAR.", "export control (US person)"),
    ("Contract position, C2C only.", "contract only"),
    ("We sponsor H-1B visas and welcome OPT candidates.", None),
])
def test_exclusions(text, reason):
    assert exclusion_reason(text) == reason


def test_score_strong_and_weak(cfg):
    strong = "Python, FastAPI, React, TypeScript, LLM, RAG, LangChain, LangGraph, AWS Lambda, Docker, Kubernetes, PostgreSQL, 3+ years"
    weak = "Java, Spring, Oracle Forms, COBOL, 10+ years"
    assert score_posting(strong, cfg.skills, 4).score >= 0.75
    m = score_posting(weak, cfg.skills, 4)
    assert m.score < 0.5 and m.excluded_reason == "requires 10+ years"


def test_titles(cfg):
    t = cfg.search["titles"]
    assert title_matches("Senior AI Engineer", t)
    assert title_matches("Full Stack Engineer, Python", t)
    assert not title_matches("Principal Software Engineer", t)
    assert not title_matches("Account Executive", t)


def test_salary(cfg):
    assert salary_answer("Pay range $100,000 - $120,000 per year", cfg.answers) == 110000
    assert salary_answer("Salary: $140k to $180k", cfg.answers) == 160000
    assert salary_answer("Competitive pay", cfg.answers) == 120000


def test_answers(cfg):
    assert answer_for("Will you now or in the future require visa sponsorship?", cfg) == "Yes"
    assert answer_for("Do you currently require sponsorship now?", cfg) == "No"
    assert answer_for("Are you legally authorized to work in the United States?", cfg) == "Yes"
    assert answer_for("Email*", cfg) == "you@example.com"
    assert answer_for("What is your favorite book?", cfg) is None


def test_tracker_roundtrip_and_dashboard(cfg):
    t = Tracker(cfg.tracker_path)
    jid = t.add_job(Company="Acme", Role="AI Engineer", **{"Job link": "https://x/1", "Match %": 0.9})
    assert t.has_job("https://x/1", "Acme", "AI Engineer")
    t.update_job(jid, Stage="Applied", **{"Applied on": dt.date.today()})
    t.needs_you(t.jobs()[0], "Sign in", "Login required")
    t.log_run(dt.datetime.now(), "Applier", 1, "ok")
    t.save()
    sheets = data.load(cfg.tracker_path)
    k = data.kpis(sheets["Applications"], sheets["Needs you"])
    assert k["Applied"] == 1 and k["Applied today"] == 1 and k["Needs you"] == 1
    assert data.funnel(sheets["Applications"]).set_index("Stage").loc["Applied", "Jobs"] == 1
    assert data.agent_performance(sheets["Run log"]).iloc[0]["Runs"] == 1


def test_email_classify_and_process(cfg):
    assert classify("Your application", "Unfortunately, we will not be moving forward") == "rejection"
    assert classify("Next steps", "Please complete the HackerRank assessment by Dec 20") == "assessment"
    assert classify("Statement", "Your credit card payment is due Jan 5") == "bill"
    t = Tracker(cfg.tracker_path)
    t.add_job(Company="Acme", Role="AI Engineer", Stage="Applied", **{"Job link": "https://x/1"})
    msgs = [{"from": "jobs@acme.com", "subject": "Acme application update", "date": dt.datetime.now(),
             "body": "Unfortunately, we decided to move forward with other candidates whose experience matches more closely."}]
    out = process(msgs, t)
    assert out["counts"] == {"rejection": 1}
    assert t.jobs()[0]["Stage"] == "Rejected"
