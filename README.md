# Job Hunt Agents

Three Claude agents that run a full-time job search end to end, on a daily schedule, and report into one shared tracker.

| Agent | Job |
|---|---|
| Job Scout | Searches company career portals and job boards across the US for roles that strongly match the candidate's resume |
| Applier | Tailors the resume, writes a cover letter, fills in the application and submits it |
| Email agent | Watches Gmail for confirmations, assessments, recruiter replies, interviews, rejections and bills due |

## How it runs

The agents are Claude scheduled tasks. Each run starts a fresh Claude session on the candidate's Windows PC (Claude desktop app open, PC awake), reads the playbook, and works through the tracker.

| Task | Time (ET) | File |
|---|---|---|
| Morning round | 6:40 to 9:00 AM | `schedules/morning-round.md` |
| 10 AM check-in | 9:43 AM | `schedules/morning-check-in.md` |
| Midday round | 12:00 to 3:00 PM | `schedules/midday-round.md` |
| Evening check-in | 7:38 PM | `schedules/evening-check-in.md` |
| Night round | 9:00 to 11:00 PM | `schedules/night-round.md` |

Anything the agents cannot do alone (new portal accounts, sign-ins, CAPTCHAs, questions the standard answers don't cover) lands on the tracker's **Needs you** sheet. The candidate clears it at the check-ins and ticks Done; the next round picks it up.

## Layout

```
agents/        one playbook per agent
schedules/     the exact prompt each scheduled task runs
config/        candidate profile and standard form answers (private, see below)
tracker/       tracker sheet schema
SKILL.md       the combined playbook the runs read
```

## Changing how an agent works

1. Edit the agent's file in `agents/` (and `SKILL.md`, which the runs read).
2. Copy the updated `SKILL.md` to `Desktop\Claude Agent Work\Agent_Playbook.md` on the PC.
3. If a schedule's prompt changes, update the scheduled task in Claude to match the file in `schedules/`.

## Privacy

Personal details (contact info, work authorization, EEO answers) go in `config/candidate.md`, which is git-ignored. The repository itself holds no personal data, so it can be shared. New users start with `SETUP.md`.

## Hard limits

- Never types passwords or solves CAPTCHAs.
- Never guesses on work authorization, visa, salary or EEO questions; uses `config/candidate.md` only.
- Never sends email without the candidate's yes; drafts only.
- Never invents experience on a resume.
