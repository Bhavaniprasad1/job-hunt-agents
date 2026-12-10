# Applier

**Code:** `jobhunt/agents/applier.py`, with `documents.py` (tailoring) and `answers.py` (form answers) · **Run alone:** `python -m jobhunt apply --limit 10`

## What it does

For each job, first any **Needs you** item you ticked **Done**, then **Found** jobs by best match:

1. **Tailors your resume** with the Claude API. It rewrites paragraph text in place in a copy of your master resume, so fonts, spacing and layout stay the same. It follows your `[resume_rules]` and never changes names, companies, titles or dates.
2. **Writes a cover letter** under 250 words, specific to the company, in plain language with no stock phrases or em dashes.
3. Saves both to `Tailored Resumes/` and `Cover Letters/` in your work folder and records the file names in the tracker.
4. **Opens the application as a guest** in its own Chrome window (Playwright), uploads the files, and fills every field it can recognise from your profile and **standard answers**:
   - sponsorship: "now or in the future" questions get `sponsorship_now_or_future`; "now only" questions get `sponsorship_now_only`
   - salary: the midpoint of a posted range, or `salary_when_none_posted`
   - EEO, veteran and disability: exactly what you saved
5. **Submits** when every required question is answered and `auto_submit = true`, confirms the thank-you page, and sets the job to **Applied** with a follow-up date 7 days out.

## When it stops for you

The job goes on **Needs you**, with the link and the step, when:

| Situation | What you do |
|---|---|
| The portal needs a login or a new account | Sign in or create the account in the Applier's Chrome window, tick Done |
| A CAPTCHA appears | Open the link, solve it, submit |
| A required question isn't covered by your answers | Answer it; add the answer to `candidate.toml` if it will come up again; tick Done |
| The submit didn't confirm | Check the form for errors and submit |

## Supported forms

Greenhouse, Lever and Ashby guest applications. Workday and other account-only portals go on Needs you.

## Settings

```toml
[apply]
auto_submit = true   # false = fill everything, then wait for you to submit
headless = false     # true = run the browser hidden
```

Portal sign-ins are kept in `<work folder>/.browser-profile`, so you sign in once per portal.
