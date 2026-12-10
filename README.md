# Job Hunt Agents

Three agents that run a full-time job search for you, every day, and report into one Excel tracker with a live dashboard.

| Agent | What it does | Code | Docs |
|---|---|---|---|
| **Scout** | Searches the whole US by role on LinkedIn, Indeed, ZipRecruiter, Glassdoor and Google Jobs (open-source JobSpy, no keys), learns each company's career site (Workday, Greenhouse, Lever, Ashby) on its own, scores each posting against your skills, drops roles that cannot work for you (clearance, citizens only, no sponsorship, export control, contract only), and adds strong matches to the tracker | `jobhunt/agents/scout.py` | [docs/scout.md](docs/scout.md) |
| **Artist** | Tailors your resume and writes a cover letter for each job, opens the application as a guest, fills every question from your saved answers, uploads the files and submits | `jobhunt/agents/artist.py` | [docs/artist.md](docs/artist.md) |
| **Radar** | Reads Gmail for confirmations, assessments, recruiter replies, interviews, rejections and bills due, updates each job's outcome and flags what needs you | `jobhunt/agents/radar.py` | [docs/radar.md](docs/radar.md) |

Anything an agent cannot do alone (a new portal account, a sign-in, a CAPTCHA, a question your answers don't cover) goes on the tracker's **Needs you** sheet with the link and the exact step. You clear it, tick **Done**, and the next round finishes the job. The agents never type passwords, never guess an answer and never send email.

## How it fits together

```
 config/candidate.toml ──► Scout ──► Artist ──► Radar
   (profile, skills,          │            │             │
    standard answers)         ▼            ▼             ▼
                      Job_Application_Tracker.xlsx  ◄────┘
                      Applications · Needs you · Run log · Agents
                                     │
                                     ▼
                          Dashboard (Streamlit)
```

Daily schedule (Windows Task Scheduler, local time):

| Run | Time | Command |
|---|---|---|
| Morning round | 6:40 AM, 140 min | `python -m jobhunt round --minutes 140` |
| Morning check-in | 9:43 AM | `python -m jobhunt check-in` |
| Midday round | 12:00 PM, 180 min | `python -m jobhunt round --minutes 180` |
| Evening check-in | 7:38 PM | `python -m jobhunt check-in` |
| Night round | 9:00 PM, 120 min | `python -m jobhunt round --minutes 120` |

## Setup on your laptop

**1. Install Python 3.11 or newer** from python.org. On Windows, tick **"Add python.exe to PATH"** in the installer.

**2. Download this project.**
```
git clone https://github.com/Bhavaniprasad1/job-hunt-agents.git
cd job-hunt-agents
```
No git? On GitHub click **Code → Download ZIP**, unzip it, and open a terminal in that folder.

**3. Install the packages and the browser the Artist uses.**
```
python -m pip install -r requirements.txt
python -m playwright install chromium
```

**4. Create your profile.** Copy `config/candidate.example.toml` to `config/candidate.toml` and fill in every section: your details, skills, target titles, and your **standard answers** (work authorization, sponsorship, salary, relocation, EEO). `candidate.toml` is git-ignored, so your details never get pushed.

**5. Add your Claude API key** (used to tailor resumes and write cover letters). Get one at console.anthropic.com, then:
```
setx ANTHROPIC_API_KEY "sk-ant-..."        (Windows, then open a new terminal)
export ANTHROPIC_API_KEY="sk-ant-..."      (Mac / Linux)
```

**6. Optional: extra job search keys.** Scout works with no keys. For even wider coverage, add free JSearch and Adzuna keys: steps in [docs/scout.md](docs/scout.md#optional-api-keys).

**7. Create the work folder and tracker.**
```
python -m jobhunt init
```
Then put your master resume (.docx) at the path it prints, for example `Desktop\Claude Agent Work\Master\Resume.docx`.

**8. Connect Gmail (read-only).** In Google Cloud Console, create a project, enable the **Gmail API**, create an **OAuth client ID** of type **Desktop app**, download it as `config/credentials.json`, then run:
```
python -m jobhunt email
```
A browser window asks you to sign in once; the token is saved to `config/token.json` (git-ignored).

**9. Sign in to portals once.** Run `python -m jobhunt apply --limit 1`. The Artist opens its own Chrome window with a saved profile; any portal you sign into there stays signed in for later runs.

**10. Schedule the daily runs (Windows).**
```
powershell -ExecutionPolicy Bypass -File scripts\install_windows_tasks.ps1
```
Remove them any time with the same command plus `-Remove`.

**11. Keep the laptop awake.** Settings → System → Power & battery → **"Make my device sleep after" = Never** when plugged in, and set **closing the lid to "Do nothing"**. A locked or dark screen is fine; sleep stops the runs.

**12. Open the dashboard.**
```
python -m jobhunt dashboard
```
It opens at http://localhost:8501 and refreshes every minute.

## Every day

- At the check-ins, open the **Needs you** sheet (or the dashboard), clear each item, and tick **Done**.
- Open the dashboard whenever you like to see applications, interviews, rejection reasons and how each agent is performing.

## Commands

| Command | What it does |
|---|---|
| `python -m jobhunt init` | Create the work folder and Excel tracker |
| `python -m jobhunt scout [--limit N]` | Find new matching jobs |
| `python -m jobhunt apply [--limit N] [--minutes M]` | Tailor and submit applications |
| `python -m jobhunt email [--days D]` | Read Gmail and update outcomes |
| `python -m jobhunt round --minutes M` | Scout, then apply, then email, stopping in time |
| `python -m jobhunt check-in` | Print the Needs you list and today's count |
| `python -m jobhunt dashboard` | Open the dashboard |

## The tracker

`Job_Application_Tracker.xlsx` in your work folder. Open it in Excel any time.

| Sheet | Holds |
|---|---|
| **Applications** | Company, role, location, work mode, match %, stage, sponsorship notes, link, resume and cover letter sent, applied on, follow-up date, last contact, notes, outcome note |
| **Needs you** | What only you can do, with the link, the step and why |
| **Run log** | Every agent run: start, finish, jobs handled, result |
| **Agents** | What each agent does |

Stages: Found → Tailored → Ready to submit → Applied → Followed up → Interview → Offer, or Rejected / Skipped.

## Project layout

```
jobhunt/
  agents/scout.py         Scout
  agents/artist.py       Artist (Playwright)
  agents/radar.py   Radar (Gmail API)
  dashboard/app.py        Streamlit dashboard
  dashboard/data.py       dashboard numbers
  answers.py              maps form questions to your standard answers
  sources.py              job search by role (JobSpy, JSearch, Adzuna), career sites (Workday, Greenhouse, Lever, Ashby), site discovery
  matching.py             scoring, exclusion filters, salary rule
  documents.py            tailored resume and cover letter (Claude API)
  tracker.py              Excel tracker
  config.py, cli.py
config/candidate.example.toml
scripts/install_windows_tasks.ps1
tests/
docs/                     one README per agent
claude-mode/              run the same agents as Claude scheduled tasks instead (no Python needed)
```

## Changing an agent

Each agent is one file in `jobhunt/agents/`. Run the tests after a change:
```
python -m pytest
```
Common changes: adjust `titles`, `skills` and `min_match` in your config, add patterns to `EXCLUDE_PATTERNS` in `matching.py`, or teach `answers.py` a new question.

## Claude mode

Prefer not to run Python? `claude-mode/` holds the same three agents as a Claude playbook plus five scheduled-task prompts. Follow `claude-mode/SETUP.md`.

## Limits

- Never types passwords or solves CAPTCHAs; those go on **Needs you**.
- Never guesses on work authorization, visa, salary or EEO questions; only your saved answers are used.
- Never sends email; the Radar reads only.
- Never invents experience; tailoring rewords and reorders what is in your master resume.
- Workday and other account-only portals are not automated; they land on **Needs you**.
