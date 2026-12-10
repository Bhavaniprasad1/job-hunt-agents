"""Turn the tracker workbook into the numbers the dashboard shows. No Streamlit here, so it is testable."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

FUNNEL = ["Found", "Tailored", "Applied", "Interview", "Offer"]
APPLIED_OR_LATER = {"Applied", "Followed up", "Interview", "Offer", "Rejected"}


def load(path: Path) -> dict[str, pd.DataFrame]:
    sheets = pd.read_excel(path, sheet_name=None)
    for df in sheets.values():
        for col in df.columns:
            if any(k in str(col) for k in ("Date", "on", "by", "contact", "Started", "Finished")) and df[col].dtype == object:
                df[col] = pd.to_datetime(df[col], errors="coerce")
    return sheets


def kpis(apps: pd.DataFrame, needs: pd.DataFrame) -> dict[str, int | float]:
    stage = apps.get("Stage", pd.Series(dtype=str))
    applied = int(stage.isin(APPLIED_OR_LATER).sum())
    interviews = int(stage.isin({"Interview", "Offer"}).sum())
    today = pd.Timestamp(dt.date.today())
    applied_today = int((pd.to_datetime(apps.get("Applied on"), errors="coerce").dt.normalize() == today).sum()) if "Applied on" in apps else 0
    done = needs.get("Done", pd.Series(dtype=object))
    open_needs = int((~done.isin([True, "TRUE", "Handled", "Yes", 1])).sum()) if len(needs) else 0
    return {
        "Tracked": int(len(apps)),
        "Applied": applied,
        "Applied today": applied_today,
        "Interviews": interviews,
        "Rejected": int((stage == "Rejected").sum()),
        "Needs you": open_needs,
        "Response rate": round(100 * (interviews + int((stage == "Rejected").sum())) / applied, 1) if applied else 0.0,
    }


def funnel(apps: pd.DataFrame) -> pd.DataFrame:
    stage = apps.get("Stage", pd.Series(dtype=str))
    reached = {
        "Found": len(apps),
        "Tailored": int(stage.isin({"Tailored", "Ready to submit"} | APPLIED_OR_LATER).sum()),
        "Applied": int(stage.isin(APPLIED_OR_LATER).sum()),
        "Interview": int(stage.isin({"Interview", "Offer"}).sum()),
        "Offer": int((stage == "Offer").sum()),
    }
    return pd.DataFrame({"Stage": FUNNEL, "Jobs": [reached[s] for s in FUNNEL]})


def daily_applied(apps: pd.DataFrame, days: int = 14) -> pd.DataFrame:
    idx = pd.date_range(end=pd.Timestamp(dt.date.today()), periods=days)
    if "Applied on" not in apps or apps.empty:
        return pd.DataFrame({"Day": idx, "Applied": 0})
    counts = pd.to_datetime(apps["Applied on"], errors="coerce").dt.normalize().value_counts()
    return pd.DataFrame({"Day": idx, "Applied": [int(counts.get(d, 0)) for d in idx]})


def agent_performance(runs: pd.DataFrame) -> pd.DataFrame:
    if runs.empty:
        return pd.DataFrame(columns=["Agent", "Runs", "Jobs handled", "Failures", "Avg minutes", "Last run"])
    r = runs.copy()
    r["Minutes"] = (pd.to_datetime(r["Finished"]) - pd.to_datetime(r["Started"])).dt.total_seconds() / 60
    r["Failed"] = r["Result"].astype(str).str.startswith("Failed")
    g = r.groupby("Agent").agg(
        Runs=("Agent", "size"), **{"Jobs handled": ("Jobs handled", "sum")},
        Failures=("Failed", "sum"), **{"Avg minutes": ("Minutes", "mean")}, **{"Last run": ("Started", "max")},
    ).reset_index()
    g["Avg minutes"] = g["Avg minutes"].round(1)
    return g


def rejection_reasons(apps: pd.DataFrame) -> pd.DataFrame:
    rej = apps[apps.get("Stage") == "Rejected"] if "Stage" in apps else apps.iloc[0:0]
    if rej.empty:
        return pd.DataFrame(columns=["Reason", "Count"])
    return rej["Outcome note"].fillna("No reason given").value_counts().rename_axis("Reason").reset_index(name="Count")
