# Job Scout

**Code:** `jobhunt/agents/scout.py` · **Run alone:** `python -m jobhunt scout --limit 50`

## What it does

1. Reads every company listed under `[[search.boards]]` in `config/candidate.toml`, straight from that company's public job board:
   - Greenhouse: `boards-api.greenhouse.io/v1/boards/<board>/jobs`
   - Lever: `api.lever.co/v0/postings/<board>`
   - Ashby: `api.ashbyhq.com/posting-api/job-board/<board>`
2. Keeps a posting only if:
   - the **title** matches your target titles (interns, principal, director and staff roles are dropped)
   - it is **full time**, in the **US**, and posted within `max_age_days`
   - it is **not already in the tracker**
   - it has **no deal-breaker**: security clearance, US citizens only, no sponsorship, ITAR / US person, green card or citizen only, contract only, or more than `max_years_required` years
   - its **match score** is at least `min_match`
3. Adds the best matches, highest score first, up to `daily_target`, as **Found**, with match %, work mode, the posting's sponsorship sentence, and the top skills it is missing.

## How the match score works

The score is the share of your `skills` the posting asks for, minus 0.1 for each year the posting requires beyond your `years_experience`. Tune it in `matching.py` (`score_posting`).

## Adding companies

Find the company's careers page. If the URL looks like one of these, add it:

| URL | Add |
|---|---|
| `boards.greenhouse.io/acme` or `job-boards.greenhouse.io/acme` | `platform = "greenhouse"`, `board = "acme"` |
| `jobs.lever.co/acme` | `platform = "lever"`, `board = "acme"` |
| `jobs.ashbyhq.com/acme` | `platform = "ashby"`, `board = "acme"` |

```toml
[[search.boards]]
company = "Acme"
platform = "greenhouse"
board = "acme"
```

## Output

Rows in **Applications** (Stage = Found) and one row in **Run log** with how many were added and why others were skipped.
