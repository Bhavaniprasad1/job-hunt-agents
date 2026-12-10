"""Tailored resume and cover letter files.

The tailored resume keeps the master resume's formatting: each paragraph's text is
replaced in place, so fonts, spacing, bullets and tables stay as they were.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document

from . import llm
from .config import Config

STOCK_PHRASES = ["thrilled", "delve", "leverage", "passionate", "fast-paced", "excited to apply",
                 "i am writing to express", "synergy", "dynamic", "cutting-edge", "—"]


def safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:60]


def resume_paragraphs(path: Path) -> list[str]:
    doc = Document(path)
    paras = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                paras.extend(p.text for p in cell.paragraphs)
    return paras


def _all_paragraphs(doc):
    yield from doc.paragraphs
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                yield from cell.paragraphs


def _set_text(paragraph, text: str) -> None:
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for r in runs[1:]:
        r.text = ""


def tailor_resume(cfg: Config, job: dict, description: str) -> Path:
    master = cfg.master_resume
    paras = resume_paragraphs(master)
    numbered = "\n".join(f"{i}: {t}" for i, t in enumerate(paras) if t.strip())
    system = ("You are a professional Python developer and resume writer. You tailor a master resume to one job "
              "description so it passes ATS, attracts recruiters and reads as written by a person.")
    prompt = f"""Rules:
{chr(10).join('- ' + r for r in cfg.resume_rules)}
- Keep each paragraph about the same length as the original. Do not add or remove paragraphs.
- Do not change names, contact details, company names, titles, dates, degrees or certifications.

Job: {job.get('Role')} at {job.get('Company')}
Job description:
{description[:12000]}

Master resume paragraphs (index: text):
{numbered}

Return only JSON: an object mapping paragraph index to its new text, for the paragraphs you change."""
    raw = llm.ask(system, prompt, max_tokens=8000)
    changes = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    doc = Document(master)
    for i, p in enumerate(_all_paragraphs(doc)):
        new = changes.get(str(i))
        if new and p.text.strip():
            if not cfg.resume_rules or "dash" not in " ".join(cfg.resume_rules).lower():
                _set_text(p, new)
            else:
                _set_text(p, new.lstrip("-–— ").replace(" – ", ", ").replace(" — ", ", "))
    out = cfg.path("tailored_resumes") / f"Resume_{safe_name(job['Company'])}_{safe_name(job['Role'])}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


def write_cover_letter(cfg: Config, job: dict, description: str) -> Path:
    c = cfg.candidate
    resume_text = "\n".join(t for t in resume_paragraphs(cfg.master_resume) if t.strip())
    system = "You write short cover letters that sound like the candidate wrote them on a good day."
    prompt = f"""Write a cover letter for {c.get('name')} applying to {job.get('Role')} at {job.get('Company')}.
Under 250 words, three or four short paragraphs. Specific to this company and role. Plain words, varied sentence
length, no em dashes, none of these phrases: {', '.join(STOCK_PHRASES[:-1])}. Only claim what the resume shows.
Start with "Dear Hiring Team," and end with "Sincerely," and the name.

Job description:
{description[:8000]}

Resume:
{resume_text[:8000]}"""
    text = llm.ask(system, prompt, max_tokens=1200).replace("—", ", ")
    doc = Document()
    for para in text.split("\n"):
        doc.add_paragraph(para)
    out = cfg.path("cover_letters") / f"CoverLetter_{safe_name(job['Company'])}_{safe_name(job['Role'])}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out
