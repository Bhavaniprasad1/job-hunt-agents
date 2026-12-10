"""Job hunt dashboard. Run with:  python -m jobhunt dashboard   (or: streamlit run jobhunt/dashboard/app.py)

Reads the Excel tracker the agents write to and shows:
  - headline numbers (applied, applied today, interviews, needs you, response rate)
  - the pipeline funnel and applications per day
  - how each agent is performing (runs, jobs handled, failures, run time)
  - the Needs you list, every application, and rejection reasons
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from jobhunt.config import load_config  # noqa: E402
from jobhunt.dashboard import data  # noqa: E402

ACCENT = "#2563eb"

st.set_page_config(page_title="Job Hunt Agents", layout="wide")


@st.cache_data(ttl=60)
def _load(path: str, mtime: float):
    return data.load(Path(path))


def _args():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=None)
    a, _ = p.parse_known_args()
    return a


cfg = load_config(_args().config)
path = cfg.tracker_path
st.title("Job hunt agents")
if not path.exists():
    st.warning(f"No tracker yet at {path}. Run `python -m jobhunt init` first.")
    st.stop()

sheets = _load(str(path), path.stat().st_mtime)
apps, needs, runs = sheets["Applications"], sheets["Needs you"], sheets["Run log"]
k = data.kpis(apps, needs)
target = int(cfg.search.get("daily_target", 50))

st.caption(f"Tracker: {path}  ·  refreshes every minute  ·  daily target {target}")
cols = st.columns(6)
cols[0].metric("Applied", k["Applied"])
cols[1].metric("Applied today", f"{k['Applied today']} / {target}")
cols[2].metric("Interviews", k["Interviews"])
cols[3].metric("Rejected", k["Rejected"])
cols[4].metric("Needs you", k["Needs you"])
cols[5].metric("Response rate", f"{k['Response rate']}%")

left, right = st.columns(2)
with left:
    st.subheader("Pipeline")
    f = data.funnel(apps)
    st.plotly_chart(px.funnel(f, x="Jobs", y="Stage", color_discrete_sequence=[ACCENT]), use_container_width=True)
with right:
    st.subheader("Applications per day")
    d = data.daily_applied(apps)
    fig = px.bar(d, x="Day", y="Applied", color_discrete_sequence=[ACCENT])
    fig.add_hline(y=target, line_dash="dot", annotation_text="target")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Agent performance")
perf = data.agent_performance(runs)
st.dataframe(perf, use_container_width=True, hide_index=True)
if not runs.empty:
    st.plotly_chart(px.bar(runs, x="Started", y="Jobs handled", color="Agent", barmode="group"), use_container_width=True)

st.subheader("Needs you")
open_needs = needs[~needs["Done"].isin([True, "TRUE", "Handled", "Yes", 1])] if len(needs) else needs
if open_needs.empty:
    st.success("Nothing waiting on you.")
else:
    st.dataframe(open_needs.drop(columns=["Done"], errors="ignore"), use_container_width=True, hide_index=True,
                 column_config={"Link": st.column_config.LinkColumn("Link")})
    st.caption("Clear these, then tick Done in the 'Needs you' sheet of the Excel tracker.")

st.subheader("Applications")
stages = sorted(apps["Stage"].dropna().unique()) if "Stage" in apps else []
pick = st.multiselect("Stage", stages, default=stages)
view = apps[apps["Stage"].isin(pick)] if pick else apps
st.dataframe(view, use_container_width=True, hide_index=True,
             column_config={"Job link": st.column_config.LinkColumn("Job link"),
                            "Match %": st.column_config.ProgressColumn("Match %", min_value=0, max_value=1, format="%.0f%%")})

st.subheader("Why applications didn't go through")
rr = data.rejection_reasons(apps)
st.dataframe(rr, use_container_width=True, hide_index=True) if not rr.empty else st.caption("No rejections yet.")

st.subheader("Run log")
st.dataframe(runs.sort_values("Started", ascending=False) if not runs.empty else runs, use_container_width=True, hide_index=True)
