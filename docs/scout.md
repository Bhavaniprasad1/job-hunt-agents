# Scout

**Code:** `jobhunt/agents/scout.py` and `jobhunt/sources.py` · **Run alone:** `python -m jobhunt scout --limit 50`

## What it does

**No company list needed.** Scout searches the whole US by role and finds every company hiring for your titles.

1. **Searches by role.** For each title in `titles` (AI Engineer, Python Developer, Full Stack Engineer...), it searches:
   - **JobSpy** (open source, **no keys**): LinkedIn, Indeed, ZipRecruiter, Glassdoor and Google Jobs at once
   - **JSearch** and **Adzuna** too, only if you add their free keys (optional)
2. **Learns career sites.** Every result that points to a company's own career site is saved to `discovered_boards.json` in your work folder:
   - **Workday** (Walmart, CVS Health and most large employers): `company.wd5.myworkdayjobs.com/...`
   - **Greenhouse**, **Lever**, **Ashby** (most tech companies and startups)
3. **Reads every known career site directly** on each run, searching Workday sites by your titles. The more Scout runs, the more companies it covers.
4. **Keeps a posting only if** the title matches, it is **full time**, in the **US**, posted within `max_age_days`, **not already tracked**, has **no deal-breaker** (security clearance, US citizens only, no sponsorship, ITAR / US person, green card or citizen only, contract only, too many years required), and its **match score** is at least `min_match`.
5. **Adds the best matches**, highest score first, up to `daily_target`, as **Found**, with match %, work mode, the posting's sponsorship sentence, where it was found, and the top skills it is missing.

## Optional API keys

| Service | Get a key | Set |
|---|---|---|
| **JSearch** | rapidapi.com → search "JSearch" → Subscribe to the free Basic plan → copy your **X-RapidAPI-Key** | `JSEARCH_API_KEY` |
| **Adzuna** | developer.adzuna.com → Register → copy **Application ID** and **Application Key** | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` |

```
setx JSEARCH_API_KEY "..."      (Windows; open a new terminal after)
setx ADZUNA_APP_ID "..."
setx ADZUNA_APP_KEY "..."
```

**Scout works without any keys** using JobSpy. Keys only add more coverage. Free plans cap searches per month, so keep `titles` to the roles you really want.

## How the match score works

The share of your `skills` the posting asks for, minus 0.1 for each year required beyond your `years_experience`. Tune it in `matching.py` (`score_posting`).

## Adding a career site by hand (optional)

```toml
[[search.boards]]
company = "Walmart"
platform = "workday"
board = "walmart/WalmartExternal"        # tenant/site from the careers URL
host = "walmart.wd5.myworkdayjobs.com"
```

## Good to know

JobSpy reads the job sites the way a browser does. If you search very heavily, LinkedIn may slow it down or block it for a while; the other sites and the career sites keep working. Keep `titles` to the roles you really want.

## Not covered

**Y Combinator (Work at a Startup)** and **Welcome to the Jungle** have no open job API and need a sign-in. Many of their postings still reach Scout through LinkedIn and Google Jobs, and YC startups mostly use Greenhouse, Lever or Ashby, which Scout learns automatically.

## Output

Rows in **Applications** (Stage = Found) and one row in **Run log**: how many were searched and added, how many new career sites were learned, and why others were skipped.
