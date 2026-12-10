"""Command line: `python -m jobhunt <command>`.

  init        create the tracker workbook and work folders
  scout       find new matching jobs
  apply       tailor, fill in and submit applications
  email       read Gmail and update outcomes
  round       scout + apply + email, stopping at --minutes
  check-in    print the Needs you list and today's numbers
  dashboard   open the dashboard in the browser
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import subprocess
import sys
from pathlib import Path

from .config import load_config
from .tracker import Tracker, create


def _summary(agent: str, result: dict) -> str:
    return f"{agent}: " + ", ".join(f"{k}={v}" for k, v in result.items() if not isinstance(v, (list, dict)) or v)


def cmd_init(cfg, args) -> None:
    for key in ("tailored_resumes", "cover_letters"):
        cfg.path(key).mkdir(parents=True, exist_ok=True)
    (cfg.work_folder / "Master").mkdir(parents=True, exist_ok=True)
    if not cfg.tracker_path.exists():
        create(cfg.tracker_path)
    print(f"Work folder ready: {cfg.work_folder}")
    print(f"Tracker: {cfg.tracker_path}")
    if not cfg.master_resume.exists():
        print(f"Put your master resume at: {cfg.master_resume}")


def run_agent(name: str, fn, cfg, tracker: Tracker, **kw) -> dict:
    started = dt.datetime.now()
    try:
        result = fn(cfg, tracker, **kw)
        handled = result.get("added", result.get("applied", sum(result.get("counts", {}).values()) if "counts" in result else 0))
        needs = "; ".join(result.get("alerts", [])[:10]) or (f"{result['needs_you']} on Needs you" if result.get("needs_you") else "")
        tracker.log_run(started, name, handled, _summary(name, result), needs)
    except Exception as e:  # noqa: BLE001
        logging.exception("%s failed", name)
        result = {"error": str(e)}
        tracker.log_run(started, name, 0, f"Failed: {e}"[:300], "Check the log")
    tracker.save()
    print(_summary(name, result))
    return result


def cmd_scout(cfg, args):
    from .agents import scout
    run_agent("Job Scout", scout.run, cfg, Tracker(cfg.tracker_path), limit=args.limit)


def cmd_apply(cfg, args):
    from .agents import applier
    deadline = dt.datetime.now() + dt.timedelta(minutes=args.minutes) if args.minutes else None
    run_agent("Applier", applier.run, cfg, Tracker(cfg.tracker_path), limit=args.limit, deadline=deadline)


def cmd_email(cfg, args):
    from .agents import email_agent
    run_agent("Email agent", email_agent.run, cfg, Tracker(cfg.tracker_path), days=args.days)


def cmd_round(cfg, args):
    from .agents import applier, email_agent, scout
    end = dt.datetime.now() + dt.timedelta(minutes=args.minutes)
    t = Tracker(cfg.tracker_path)
    run_agent("Job Scout", scout.run, cfg, t)
    run_agent("Applier", applier.run, cfg, t, deadline=end - dt.timedelta(minutes=10))
    run_agent("Email agent", email_agent.run, cfg, t)


def cmd_check_in(cfg, args):
    t = Tracker(cfg.tracker_path)
    open_items = [n for n in t.rows("Needs you") if n.get("Done") in (None, False, "", "FALSE")]
    print(f"Applied today: {t.applied_today()}   Open items: {len(open_items)}")
    for n in open_items:
        print(f"- {n['Company']} | {n['Role']}\n  {n['What to do']}\n  {n['Link']}")
    print("\nTick Done in the 'Needs you' sheet for each item you clear; the next round picks it up.")


def cmd_dashboard(cfg, args):
    app = Path(__file__).parent / "dashboard" / "app.py"
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(app), "--", "--config", str(cfg.source)], check=False)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="jobhunt", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default=None, help="path to candidate.toml (default config/candidate.toml)")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    s = sub.add_parser("scout"); s.add_argument("--limit", type=int)
    a = sub.add_parser("apply"); a.add_argument("--limit", type=int); a.add_argument("--minutes", type=int)
    e = sub.add_parser("email"); e.add_argument("--days", type=int, default=2)
    r = sub.add_parser("round"); r.add_argument("--minutes", type=int, default=120)
    sub.add_parser("check-in")
    sub.add_parser("dashboard")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    {"init": cmd_init, "scout": cmd_scout, "apply": cmd_apply, "email": cmd_email, "round": cmd_round,
     "check-in": cmd_check_in, "dashboard": cmd_dashboard}[args.cmd](cfg, args)


if __name__ == "__main__":
    main()
