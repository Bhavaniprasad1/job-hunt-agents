"""The Excel tracker every agent reads and writes.

One workbook, four sheets:
  Applications  every job, its stage, files sent and outcome
  Needs you     what only the candidate can do (sign-ins, new accounts, CAPTCHAs)
  Run log       one row per agent run, for tracking how the agents perform
  Agents        what each agent does
"""
from __future__ import annotations

import datetime as dt
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

STAGES = [
    "Found", "Tailored", "Ready to submit", "Applied", "Followed up",
    "Interview", "Offer", "Rejected", "Skipped",
]

SHEETS: dict[str, list[str]] = {
    "Applications": [
        "Id", "Date found", "Company", "Role", "Location", "Work mode", "Match %", "Stage",
        "Sponsorship notes", "Job link", "Platform", "Resume file", "Cover letter",
        "Applied on", "Follow up by", "Last contact", "Notes", "Outcome note",
    ],
    "Needs you": ["Date", "Job id", "Company", "Role", "Link", "What to do", "Why", "Done"],
    "Run log": ["Started", "Finished", "Agent", "Jobs handled", "Result", "Needs from you"],
    "Agents": ["Agent", "What it does", "Stops for the candidate"],
}

AGENTS = [
    ("Job Scout", "Searches company job boards for full-time roles that strongly match the resume; skips clearance, citizen-only, no-sponsorship, export-control and contract roles.", "Nothing"),
    ("Applier", "Tailors the resume, writes a cover letter, fills in the application as a guest and submits when every answer is covered.", "New accounts, sign-ins, CAPTCHAs, unanswered questions"),
    ("Email agent", "Reads Gmail for confirmations, assessments, recruiter replies, interviews, rejections and bills due; updates outcomes.", "Sending email"),
]

HEADER_FILL = PatternFill("solid", fgColor="F3F3F3")


def _style_header(ws) -> None:
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
    ws.freeze_panes = "A2"
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = max(12, min(40, len(str(col[0].value)) + 6))


def create(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    for name, headers in SHEETS.items():
        ws = wb.create_sheet(name)
        ws.append(headers)
        _style_header(ws)
    for row in AGENTS:
        wb["Agents"].append(list(row))
    dv = DataValidation(type="list", formula1='"' + ",".join(STAGES) + '"', allow_blank=True)
    wb["Applications"].add_data_validation(dv)
    dv.add("H2:H5000")
    wb.save(path)
    return path


class Tracker:
    def __init__(self, path: Path):
        self.path = Path(path)
        if not self.path.exists():
            create(self.path)
        self.wb = load_workbook(self.path)

    # ---------- reading ----------
    def rows(self, sheet: str) -> list[dict[str, Any]]:
        ws = self.wb[sheet]
        headers = [c.value for c in ws[1]]
        out = []
        for i, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if any(v not in (None, "") for v in values):
                rec = dict(zip(headers, values))
                rec["_row"] = i
                out.append(rec)
        return out

    def jobs(self, stage: str | None = None) -> list[dict[str, Any]]:
        jobs = self.rows("Applications")
        return [j for j in jobs if stage is None or j.get("Stage") == stage]

    def has_job(self, link: str, company: str, role: str) -> bool:
        for j in self.jobs():
            if j.get("Job link") == link or (
                str(j.get("Company", "")).lower() == company.lower()
                and str(j.get("Role", "")).lower() == role.lower()
            ):
                return True
        return False

    def applied_today(self) -> int:
        today = dt.date.today()
        return sum(1 for j in self.jobs() if _as_date(j.get("Applied on")) == today)

    # ---------- writing ----------
    def add_job(self, **fields: Any) -> int:
        ws = self.wb["Applications"]
        headers = SHEETS["Applications"]
        new_id = max([int(j["Id"]) for j in self.jobs() if j.get("Id")] + [0]) + 1
        fields.setdefault("Date found", dt.date.today())
        fields.setdefault("Stage", "Found")
        fields["Id"] = new_id
        ws.append([fields.get(h) for h in headers])
        return new_id

    def update_job(self, job_id: int, **fields: Any) -> None:
        ws = self.wb["Applications"]
        headers = SHEETS["Applications"]
        for j in self.jobs():
            if j.get("Id") == job_id:
                for k, v in fields.items():
                    ws.cell(row=j["_row"], column=headers.index(k) + 1, value=v)
                return
        raise KeyError(f"job {job_id} not in tracker")

    def needs_you(self, job: dict[str, Any], what: str, why: str) -> None:
        open_items = [n for n in self.rows("Needs you") if n.get("Job id") == job.get("Id") and not n.get("Done")]
        if open_items:
            return
        self.wb["Needs you"].append(
            [dt.date.today(), job.get("Id"), job.get("Company"), job.get("Role"), job.get("Job link"), what, why, False]
        )

    def cleared_items(self) -> list[dict[str, Any]]:
        return [n for n in self.rows("Needs you") if n.get("Done") in (True, "TRUE", "Yes", "yes", 1)]

    def close_item(self, row: int) -> None:
        self.wb["Needs you"].cell(row=row, column=8, value="Handled")

    def log_run(self, started: dt.datetime, agent: str, handled: int, result: str, needs: str = "") -> None:
        self.wb["Run log"].append([started, dt.datetime.now(), agent, handled, result, needs])

    def save(self) -> None:
        self.wb.save(self.path)


def _as_date(v: Any) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return None


@contextmanager
def open_tracker(path: Path) -> Iterator[Tracker]:
    t = Tracker(path)
    try:
        yield t
    finally:
        t.save()
