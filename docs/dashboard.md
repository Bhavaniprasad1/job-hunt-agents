# Dashboard

**Code:** `jobhunt/dashboard/app.py` (Streamlit) and `jobhunt/dashboard/data.py` · **Open:** `python -m jobhunt dashboard` → http://localhost:8501

Reads the Excel tracker and refreshes every minute:

- **Headline numbers:** applied, applied today vs your daily target, interviews, rejected, open Needs you items, response rate
- **Pipeline funnel:** Found → Tailored → Applied → Interview → Offer
- **Applications per day** for the last two weeks, with the target line
- **Agent performance:** runs, jobs handled, failures, average run time and last run for each agent, plus jobs handled per run
- **Needs you** with clickable links
- **Applications** table, filterable by stage, with match % bars
- **Why applications didn't go through:** rejection reasons grouped
- **Run log**
