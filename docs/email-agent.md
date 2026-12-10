# Email agent

**Code:** `jobhunt/agents/email_agent.py` · **Run alone:** `python -m jobhunt email --days 2`

## What it does

Reads the last few days of Gmail (read-only) and sorts each email:

| Kind | What happens |
|---|---|
| Confirmation | Job's Last contact and Notes updated |
| Rejection | Stage = **Rejected**, with the reason from the email in **Outcome note** |
| Interview | Stage = **Interview**, added to **Needs you** |
| Assessment | Added to **Needs you** with the due date |
| Recruiter reply | Added to **Needs you** |
| Offer | Stage = **Offer**, added to **Needs you** |
| Bill due (credit card, statement) | Listed in the run's alerts with the due date |

It matches an email to a job by the company name. Emails it cannot match but that look important (interviews, assessments, recruiters) still show up in the run's alerts. It also counts Applied jobs past their follow-up date.

It **never sends, deletes or labels email**. It uses the `gmail.readonly` scope only.

## One-time Gmail setup

1. Go to console.cloud.google.com and create a project.
2. **APIs & Services → Library**, enable **Gmail API**.
3. **OAuth consent screen**: External, add your own Gmail as a test user.
4. **Credentials → Create credentials → OAuth client ID → Desktop app**. Download the JSON.
5. Save it as `config/credentials.json`.
6. Run `python -m jobhunt email` and sign in once. The token is saved to `config/token.json`.

Both files are git-ignored.

## Tuning

Patterns for each kind are in `CATEGORIES` at the top of the file. Add a phrase there if a company's emails are being missed.
