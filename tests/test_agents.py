import datetime as dt
from pathlib import Path

import pytest
from docx import Document

from jobhunt.agents import scout
from jobhunt.config import Board, load_config
from jobhunt.tracker import Tracker

EXAMPLE = Path(__file__).parents[1] / "config" / "candidate.example.toml"
STRONG = "Python FastAPI React TypeScript LLM RAG LangChain LangGraph AWS Lambda Docker Kubernetes PostgreSQL. We sponsor visas."


@pytest.fixture
def cfg(tmp_path):
    c = load_config(EXAMPLE)
    c.paths["work_folder"] = str(tmp_path)
    return c


def test_scout_filters_and_adds(cfg, monkeypatch):
    posts = [
        scout.Posting("Acme", "AI Engineer", "New York, NY", "https://a/1", STRONG, "greenhouse", dt.date.today()),
        scout.Posting("Acme", "AI Engineer II", "London, UK", "https://a/2", STRONG, "greenhouse", dt.date.today()),
        scout.Posting("Acme", "GenAI Engineer", "Remote - US", "https://a/3", STRONG + " Must be a U.S. citizen.", "greenhouse", dt.date.today()),
        scout.Posting("Acme", "Sales Manager", "Austin, TX", "https://a/4", STRONG, "greenhouse", dt.date.today()),
    ]
    monkeypatch.setitem(scout.FETCHERS, "greenhouse", lambda b: posts)
    cfg.boards = [Board("Acme", "greenhouse", "acme")]
    t = Tracker(cfg.tracker_path)
    out = scout.run(cfg, t)
    assert out["added"] == 1
    assert out["skipped"] == {"outside the US": 1, "US citizens only": 1}
    assert scout.run(cfg, t)["added"] == 0  # no duplicates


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
    from jobhunt.agents.applier import fill_form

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
