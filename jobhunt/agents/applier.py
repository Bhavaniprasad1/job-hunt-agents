"""Applier: tailors the resume and cover letter, then fills in and submits guest applications.

Works on Greenhouse, Lever and Ashby application forms, which accept guest applications.
Anything it cannot finish alone goes on the tracker's 'Needs you' sheet:
  - the portal needs a login or a new account
  - a CAPTCHA appears
  - a required question is not covered by config/candidate.toml
It never types passwords and never guesses an answer.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
from pathlib import Path

from ..answers import answer_for
from ..config import Config
from ..documents import tailor_resume, write_cover_letter
from ..tracker import Tracker

log = logging.getLogger(__name__)

CAPTCHA_SELECTORS = "iframe[src*='recaptcha'], iframe[src*='hcaptcha'], iframe[src*='turnstile'], .g-recaptcha, .h-captcha"
LOGIN_HINTS = ("sign in", "log in", "create account", "create an account", "password")
SUCCESS_HINTS = ("thank you for applying", "application has been submitted", "application submitted",
                 "thanks for applying", "we have received your application", "application received")


def fetch_description(page, url: str) -> str:
    page.goto(url, wait_until="domcontentloaded")
    return page.inner_text("body")[:20000]


def _label_for(page, el) -> str:
    return el.evaluate("""e => {
        const id = e.id; let t = '';
        if (id) { const l = document.querySelector(`label[for="${CSS.escape(id)}"]`); if (l) t = l.innerText; }
        if (!t) { const l = e.closest('label'); if (l) t = l.innerText; }
        if (!t) { const f = e.closest('.field, .application-question, .form-field, [class*=Field], li, fieldset');
                  if (f) { const l = f.querySelector('label, legend, .text, .application-label'); if (l) t = l.innerText; } }
        return (t || e.getAttribute('aria-label') || e.name || e.placeholder || '').trim();
    }""")


def _required(el) -> bool:
    return bool(el.evaluate("e => e.required || e.getAttribute('aria-required') === 'true'"))


def open_application(page, job: dict) -> None:
    url = job["Job link"]
    page.goto(url, wait_until="domcontentloaded")
    platform = (job.get("Platform") or "").lower()
    if platform == "lever" and "/apply" not in page.url:
        page.goto(url.rstrip("/") + "/apply", wait_until="domcontentloaded")
    elif platform == "ashby" and "/application" not in page.url:
        page.goto(url.rstrip("/") + "/application", wait_until="domcontentloaded")
    else:
        for name in ("Apply", "Apply for this job", "Apply now"):
            btn = page.get_by_role("button", name=name)
            if btn.count():
                btn.first.click()
                break
    page.wait_for_timeout(1500)


def fill_form(page, cfg: Config, description: str, resume: Path, cover: Path) -> list[str]:
    """Fill every field it can. Returns the required questions it could not answer."""
    unanswered: list[str] = []
    files = page.locator("input[type=file]")
    for i in range(files.count()):
        f = files.nth(i)
        label = _label_for(page, f).lower()
        f.set_input_files(str(cover if "cover" in label else resume))
    fields = page.locator("input:not([type=hidden]):not([type=file]):not([type=submit]):not([type=checkbox]):not([type=radio]), textarea, select")
    for i in range(fields.count()):
        el = fields.nth(i)
        if not el.is_visible():
            continue
        label = _label_for(page, el)
        if not label:
            continue
        value = answer_for(label, cfg, description)
        tag = el.evaluate("e => e.tagName.toLowerCase()")
        if value is None:
            if "cover letter" in label.lower() and tag == "textarea":
                value = cover_text(cover)
            elif _required(el) and not el.input_value():
                unanswered.append(label)
                continue
            else:
                continue
        try:
            if tag == "select":
                _choose(el, value)
            else:
                el.fill("")
                el.fill(str(value))
        except Exception as e:  # noqa: BLE001
            log.warning("could not fill %s: %s", label, e)
            if _required(el):
                unanswered.append(label)
    # Radio groups and checkbox questions
    groups = page.locator("fieldset, [role=radiogroup]")
    for i in range(groups.count()):
        g = groups.nth(i)
        if not g.is_visible() or not g.locator("input[type=radio], input[type=checkbox]").count():
            continue
        question = g.locator("legend, label").first.inner_text() if g.locator("legend, label").count() else ""
        value = answer_for(question, cfg, description)
        if value is None:
            if g.evaluate("e => !!e.querySelector('[required], [aria-required=true]')"):
                unanswered.append(question)
            continue
        option = g.get_by_label(re.compile("^" + re.escape(str(value).split(",")[0]), re.I))
        if option.count():
            option.first.check()
        elif g.evaluate("e => !!e.querySelector('[required], [aria-required=true]')"):
            unanswered.append(question)
    return unanswered


def _choose(select, value: str) -> None:
    options = select.locator("option").all_inner_texts()
    v = str(value).lower()
    best = next((o for o in options if o.strip().lower() == v), None) or \
        next((o for o in options if v[:12] in o.lower() or o.lower()[:12] in v and o.strip()), None)
    if not best:
        raise ValueError(f"no option matches {value!r}")
    select.select_option(label=best)


def cover_text(path: Path) -> str:
    from docx import Document
    return "\n".join(p.text for p in Document(path).paragraphs)


def submit(page) -> bool:
    for name in ("Submit application", "Submit Application", "Submit", "Apply"):
        btn = page.get_by_role("button", name=name)
        if btn.count() and btn.first.is_enabled():
            btn.first.click()
            break
    else:
        return False
    page.wait_for_timeout(5000)
    body = page.inner_text("body").lower()
    return any(h in body for h in SUCCESS_HINTS)


def apply_one(page, cfg: Config, tracker: Tracker, job: dict) -> str:
    description = fetch_description(page, job["Job link"])
    if not job.get("Resume file"):
        resume = tailor_resume(cfg, job, description)
        cover = write_cover_letter(cfg, job, description)
        tracker.update_job(job["Id"], Stage="Tailored", **{"Resume file": resume.name, "Cover letter": cover.name})
    else:
        resume = cfg.path("tailored_resumes") / job["Resume file"]
        cover = cfg.path("cover_letters") / job["Cover letter"]

    open_application(page, job)
    if page.locator(CAPTCHA_SELECTORS).count():
        tracker.needs_you(job, "Open the link, solve the CAPTCHA and submit. The form is filled in for you if you keep the tab.", "CAPTCHA")
        return "needs_you"
    body = page.inner_text("body").lower()
    if page.locator("input[type=password]").count() or (not page.locator("input[type=file]").count() and any(h in body for h in LOGIN_HINTS)):
        tracker.needs_you(job, "Sign in or create an account on this portal, then tick Done. The next round finishes the application.", "Login or new account required")
        return "needs_you"

    unanswered = fill_form(page, cfg, description, resume, cover)
    if unanswered:
        tracker.update_job(job["Id"], Stage="Ready to submit")
        tracker.needs_you(job, "Answer these, add them to config/candidate.toml if they will come up again, then tick Done: " + "; ".join(unanswered[:6]), "Question not covered by standard answers")
        return "needs_you"
    if not cfg.apply.get("auto_submit", False):
        tracker.update_job(job["Id"], Stage="Ready to submit")
        tracker.needs_you(job, "Review and submit.", "auto_submit is off")
        return "needs_you"
    if submit(page):
        today = dt.date.today()
        tracker.update_job(job["Id"], Stage="Applied", **{"Applied on": today, "Follow up by": today + dt.timedelta(days=7)})
        return "applied"
    tracker.update_job(job["Id"], Stage="Ready to submit")
    tracker.needs_you(job, "The form is filled in but the submit did not confirm. Open the link, check for errors and submit.", "Submit not confirmed")
    return "needs_you"


def run(cfg: Config, tracker: Tracker, limit: int | None = None, deadline: dt.datetime | None = None) -> dict:
    from playwright.sync_api import sync_playwright

    target = int(cfg.search.get("daily_target", 50))
    room = max(0, target - tracker.applied_today())
    limit = min(limit or room, room)
    cleared_ids = {n["Job id"] for n in tracker.cleared_items()}
    queue = [j for j in tracker.jobs() if j.get("Id") in cleared_ids and j.get("Stage") not in ("Applied", "Followed up")]
    queue += sorted(tracker.jobs("Found") + tracker.jobs("Tailored"), key=lambda j: j.get("Match %") or 0, reverse=True)
    results = {"applied": 0, "needs_you": 0, "errors": 0}
    profile = cfg.work_folder / ".browser-profile"   # keeps the candidate's portal sign-ins between runs
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(profile), headless=bool(cfg.apply.get("headless", False)))
        page = ctx.new_page()
        for job in queue:
            if results["applied"] >= limit or (deadline and dt.datetime.now() >= deadline):
                break
            try:
                outcome = apply_one(page, cfg, tracker, job)
                results[outcome] += 1
                if job.get("Id") in cleared_ids:
                    for n in tracker.cleared_items():
                        if n["Job id"] == job["Id"]:
                            tracker.close_item(n["_row"])
            except Exception as e:  # noqa: BLE001
                log.exception("apply failed for %s", job.get("Company"))
                results["errors"] += 1
                tracker.update_job(job["Id"], Notes=f"Apply error: {e}"[:200])
            tracker.save()
        ctx.close()
    return results
