"""Load the candidate profile, search settings and standard answers from TOML."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = Path(os.environ.get("JOBHUNT_CONFIG", "config/candidate.toml"))


@dataclass
class Board:
    company: str
    platform: str
    board: str
    host: str = ""   # Workday only, e.g. walmart.wd5.myworkdayjobs.com


@dataclass
class Config:
    candidate: dict[str, Any]
    search: dict[str, Any]
    answers: dict[str, Any]
    resume_rules: list[str]
    paths: dict[str, str]
    apply: dict[str, Any]
    schedule: dict[str, Any]
    boards: list[Board] = field(default_factory=list)
    source: Path | None = None

    @property
    def work_folder(self) -> Path:
        return Path(self.paths.get("work_folder", ".")).expanduser()

    def path(self, key: str) -> Path:
        return self.work_folder / self.paths[key]

    @property
    def tracker_path(self) -> Path:
        return self.path("tracker")

    @property
    def master_resume(self) -> Path:
        return self.work_folder / self.candidate["master_resume"]

    @property
    def skills(self) -> list[str]:
        return [s.lower() for s in self.search.get("skills", [])]


def load_config(path: str | Path | None = None) -> Config:
    p = Path(path) if path else DEFAULT_CONFIG
    if not p.exists():
        raise FileNotFoundError(
            f"{p} not found. Copy config/candidate.example.toml to config/candidate.toml and fill it in."
        )
    data = tomllib.loads(p.read_text(encoding="utf-8"))
    search = dict(data.get("search", {}))
    boards = [Board(**b) for b in search.pop("boards", [])]
    return Config(
        candidate=data.get("candidate", {}),
        search=search,
        answers=data.get("answers", {}),
        resume_rules=data.get("resume_rules", {}).get("rules", []),
        paths=data.get("paths", {}),
        apply=data.get("apply", {}),
        schedule=data.get("schedule", {}),
        boards=boards,
        source=p,
    )
