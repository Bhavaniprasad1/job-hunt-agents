"""Email agent: reads Gmail and keeps the tracker's outcomes current.

Sorts each recent email into: confirmation, assessment, interview, recruiter reply,
rejection, offer, or bill due. Updates the matching job and puts anything the
candidate must act on onto 'Needs you'. It never sends email.

Gmail access uses the Gmail API with read-only scope. One-time setup:
  1. Create an OAuth client (Desktop app) in Google Cloud and download credentials.json
  2. Put it in config/ and run `jobhunt email` once to sign in; token.json is saved next to it.
"""
from __future__ import annotations

import base64
import datetime as dt
import re
from pathlib import Path

from ..config import Config
from ..tracker import Tracker

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

CATEGORIES: list[tuple[str, str]] = [
    ("offer", r"\boffer letter\b|\bpleased to offer\b|\bextend (you )?an offer\b"),
    ("rejection", r"not (be )?moving forward|decided to (pursue|move forward with) other|no longer under consideration|regret to inform|unfortunately,? (we|after)|position has been filled|not selected"),
    ("interview", r"\binterview\b|schedule (a|some) time|phone screen|availability for a (call|chat)|calendly"),
    ("assessment", r"\bassessment\b|coding (challenge|test|exercise)|hackerrank|codility|codesignal|take-?home|online test"),
    ("confirmation", r"thank you for (applying|your application|your interest)|application (has been )?(received|submitted)|we('ve| have) received your application"),
    ("recruiter", r"\brecruiter\b|talent acquisition|came across your (profile|resume)|quick chat|are you open to"),
    ("bill", r"payment (is )?due|statement is (ready|available)|minimum payment|amount due|autopay|credit card"),
]


def classify(subject: str, body: str) -> str | None:
    text = f"{subject}\n{body}".lower()
    for name, pattern in CATEGORIES:
        if re.search(pattern, text):
            return name
    return None


def rejection_reason(body: str) -> str:
    m = re.search(r"[^.]*(other candidates|more closely|experience|qualifications|filled|on hold|sponsor)[^.]*\.", body, re.I)
    return m.group(0).strip()[:200] if m else "No reason given"


def due_date(text: str) -> str:
    m = re.search(r"(due (on|by)?|by) ([A-Z][a-z]{2,8}\.? \d{1,2}(, \d{4})?|\d{1,2}/\d{1,2}(/\d{2,4})?)", text)
    return m.group(3) if m else "date not stated"


def gmail_service(config_dir: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    token = config_dir / "token.json"
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            creds = InstalledAppFlow.from_client_secrets_file(str(config_dir / "credentials.json"), SCOPES).run_local_server(port=0)
        token.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _body(payload) -> str:
    if payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", "ignore")
    return "\n".join(_body(p) for p in payload.get("parts", []) if p.get("mimeType", "").startswith(("text/", "multipart/")))


def fetch_messages(service, days: int = 2, max_results: int = 200) -> list[dict]:
    q = f"newer_than:{days}d -category:promotions -category:social"
    res = service.users().messages().list(userId="me", q=q, maxResults=max_results).execute()
    out = []
    for m in res.get("messages", []):
        msg = service.users().messages().get(userId="me", id=m["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        out.append({
            "id": m["id"], "from": headers.get("from", ""), "subject": headers.get("subject", ""),
            "date": dt.datetime.fromtimestamp(int(msg["internalDate"]) / 1000),
            "body": re.sub(r"<[^>]+>", " ", _body(msg["payload"]))[:6000],
        })
    return out


def match_job(msg: dict, jobs: list[dict]) -> dict | None:
    hay = f"{msg['from']} {msg['subject']} {msg['body'][:1500]}".lower()
    best = None
    for j in jobs:
        company = str(j.get("Company", "")).lower()
        if company and (company in hay or company.replace(" ", "") in hay.replace(" ", "")):
            if best is None or str(j.get("Role", "")).lower() in hay:
                best = j
    return best


def process(messages: list[dict], tracker: Tracker) -> dict:
    jobs = tracker.jobs()
    alerts: list[str] = []
    counts: dict[str, int] = {}
    for msg in messages:
        kind = classify(msg["subject"], msg["body"])
        if not kind:
            continue
        counts[kind] = counts.get(kind, 0) + 1
        if kind == "bill":
            alerts.append(f"Bill: {msg['subject']} (due {due_date(msg['body'])})")
            continue
        job = match_job(msg, jobs)
        when = msg["date"].date()
        if job is None:
            if kind in ("interview", "assessment", "recruiter", "offer"):
                alerts.append(f"{kind.title()}: {msg['subject']} from {msg['from']}")
            continue
        if kind == "confirmation":
            tracker.update_job(job["Id"], **{"Last contact": when, "Notes": "Confirmation received"})
        elif kind == "rejection":
            tracker.update_job(job["Id"], Stage="Rejected", **{"Last contact": when, "Outcome note": rejection_reason(msg["body"])})
        elif kind in ("interview", "offer"):
            tracker.update_job(job["Id"], Stage="Interview" if kind == "interview" else "Offer", **{"Last contact": when, "Outcome note": msg["subject"][:200]})
            tracker.needs_you(job, f"Reply to: {msg['subject']}", kind.title())
            alerts.append(f"{kind.title()}: {job['Company']}, {job['Role']}")
        elif kind == "assessment":
            tracker.update_job(job["Id"], **{"Last contact": when, "Notes": f"Assessment: {msg['subject'][:150]}"})
            tracker.needs_you(job, f"Complete the assessment: {msg['subject']} (due {due_date(msg['body'])})", "Assessment")
            alerts.append(f"Assessment: {job['Company']}, {job['Role']}")
        elif kind == "recruiter":
            tracker.update_job(job["Id"], **{"Last contact": when})
            tracker.needs_you(job, f"Recruiter wrote: {msg['subject']}", "Recruiter reply")
            alerts.append(f"Recruiter: {job['Company']}")
    overdue = [j for j in tracker.jobs("Applied")
               if isinstance(j.get("Follow up by"), (dt.date, dt.datetime)) and
               (j["Follow up by"].date() if isinstance(j["Follow up by"], dt.datetime) else j["Follow up by"]) <= dt.date.today()]
    return {"counts": counts, "alerts": alerts, "follow_ups_due": len(overdue)}


def run(cfg: Config, tracker: Tracker, days: int = 2) -> dict:
    config_dir = (cfg.source.parent if cfg.source else Path("config"))
    service = gmail_service(config_dir)
    return process(fetch_messages(service, days=days), tracker)
