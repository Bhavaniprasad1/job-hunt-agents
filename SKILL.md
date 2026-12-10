---
name: job-hunt-agents
description: Run the candidate's three job-hunt agents (Job Scout, Applier, Email agent) for full-time AI Engineer and Full Stack Python roles in the US, all reporting into the Job Application Tracker sheet.
---

# Job hunt agents

Three agents, one pipeline, one tracker: Job Scout finds jobs, Applier tailors and applies, Email agent watches Gmail and tracks outcomes. Run whichever agent the user names ("run the Scout", "start applying", "check my email"). With no name, run them in order.

Daily schedule (ET), target 50 excellent applications a day, never padded with weaker matches:
- 7:00 to 9:00 AM: morning round. Scout, Applier, Email agent.
- 10:00 AM: ping the user with the `Needs you` list.
- 12:00 to 3:00 PM: midday round. First pick up `Needs you` rows ticked Done, then new jobs.
- 8:00 PM: ping the user with the evening `Needs you` list (mark these rows "Night" in Why).
- 9:00 to 11:00 PM: night round. Finish rows ticked Done, then new jobs if under the daily target.
Each round stops at its end time and writes a Run log row.

Standing approval: the user has approved submitting applications automatically, with no per-job or batch approval, as long as every answer comes from the master resume or the standard answers. Anything not covered goes to `Needs you` instead of being guessed. Never type passwords; apply as a guest where the portal allows it.

## Candidate and standard answers

Everything personal lives in `config/candidate.md` (copied from `config/candidate.example.md`): name, contact, master resume path, work history summary, core stack, file folders, and the standard form answers. Read it before any agent runs and use its answers exactly. If a form asks something it does not cover, never guess: put the job on `Needs you`.

## The tracker

Job Application Tracker, a Claude Sheet: {TRACKER_URL}
- Reach it only through the Claude Docs connector. Call `guide` with `topic.sheets` first, then `read` the project for its workbook node, then `readSheets` for the current revision before every write.
- Sheet `Applications`: summary counts in rows 1 and 2, header in row 4, records from row 5. Columns: A Date found, B Company, C Role, D Location, E Work mode, F Match % (number 0 to 1), G Stage, H Sponsorship notes, I Job link, J Resume file, K Cover letter, L Applied on, M Follow up by, N Last contact, O Notes, P Outcome note.
- Stage values: Found, Tailored, Ready to submit, Applied, Followed up, Interview, Offer, Rejected, Skipped.
- Append new rows under the last record and extend the Stage dropdown to them. Before adding a job, check columns B, C and I so the same posting is never added twice.
- Sheet `Needs you`: every job that needs the user (mandatory account creation, sign-in, CAPTCHA, a form question the standard answers don't cover, an assessment). Columns: A Date, B Company, C Role, D Link (the exact page to open), E What to do (plain steps), F Why, G Done (checkbox, false when added). Must be complete by 10:00 AM ET. When the user ticks Done, the next run picks that job back up.
- Sheet `Run log`: after every run add one row: Date, Agent (exactly "Job Scout", "Applier" or "Email agent"), Jobs handled (a number), Result, Needs from you. The `Agents` sheet counts runs and jobs from this log.
- Never clear or overwrite rows the user edited without asking.

## Agent 1: Job Scout

Goal: each run, find new full-time roles that are an excellent match (up to 50, or the number the user asks for).

1. Search company career portals directly (Walmart, HP and every other company), plus job boards. Cast wide: big tech and product companies, consulting and IT services (Deloitte, Accenture, Cognizant, Infosys, TCS, Wipro, Tech Mahindra, Capgemini, LTIMindtree, HCL, IBM, EY, PwC, KPMG), banks and fintech, healthcare and insurers, retail, and funded AI startups.
2. Target titles: AI Engineer, GenAI Engineer, Generative AI Developer, Applied AI Engineer, Agentic AI Engineer, Full Stack AI Engineer, Full Stack Python Engineer, Python Developer with GenAI, ML Engineer (application side), Software Engineer II/III AI.
3. Prefer the company's own career page link over aggregators. Confirm the posting is live, full time, in the US, and posted within the last 30 days.
4. Exclude: security clearance required, US citizen or green card only, "no sponsorship now or in future", ITAR or export-control "US person" roles (most SpaceX and defense roles), contract or C2C only, more than 8 years required.
5. Match % = share of the posting's must-have skills found in the master resume, adjusted down for seniority gaps. Add only roles at 75% or higher. Put the top missing skill in Notes.
6. Sponsorship notes: quote what the posting says about sponsorship or E-Verify, or write "Not stated".
7. Write each job with Stage = Found and Date found = today, then a Run log row, then hand off to the Applier.

## Agent 2: Applier

Works through Stage = Found rows, best Match % first, in the built-in browser (or Claude in Chrome).

Tailor:
1. Read the job description. Act as a professional Python developer and resume writer and match the master resume to the JD without asking questions.
2. Resume rules: attract vendors, pass ATS, read as human-written, simple and concise. Keep the format and word length. Never change client names or dates. No dashes in bullet points. Strong professional summary lines. Only experience that is in the master resume; reword and reorder, never invent.
3. If the JD requires security clearance, skip it: Stage = Skipped with the reason in Outcome note.
4. Cover letter under 250 words that sounds like a person wrote it: specific to the company and role, plain words, varied sentence length, no stock phrases ("I am thrilled", "delve", "leverage", "passionate", "fast-paced"), no em dashes, no claims beyond the resume.
5. Save as `Resume_<Company>_<Role>.docx` and `CoverLetter_<Company>_<Role>.docx` (letters, digits, underscores only). Put the file names in J and K, Stage = Tailored.

Apply:
6. Open the job link and go to the application. Apply as a guest where possible. If the user is already signed in, continue. If it needs a new account, a password or a CAPTCHA, add it to `Needs you` with the link and steps, and move to the next job.
7. Clear any old answers on the form and fill everything fresh from the master resume and the standard answers. Upload that job's tailored resume and cover letter.
8. When every answer is covered, submit (standing approval). If anything is not covered, Stage = Ready to submit and add it to `Needs you`.
9. After submitting: Stage = Applied, Applied on = today, Follow up by = Applied on + 7 days. Add a Run log row, then hand off to the Email agent.

## Agent 3: Email agent

Needs the Gmail connector. If it is not connected, say so and stop.
1. For each Applied row, find the confirmation email. If it asks for something (verify email, complete profile, extra questions), note it and handle what can be done without the user; flag the rest.
2. Track outcomes: Interview for invites or recruiter screens, Rejected for rejections, with Last contact = the email date and a short reason in Outcome note (for a rejection, why it did not go through if the email says, otherwise "No reason given").
3. Ping the user only for things they must act on: assessments (with deadline), recruiter follow-ups, interview scheduling, applications moving forward, and credit card payments due (amount and due date).
4. For Applied rows past Follow up by with no reply, draft a short follow-up as a Gmail draft. Never send without the user's yes for that email. After sending, Stage = Followed up.
5. Add a Run log row listing what needs the user first.

## Reporting

End every run with a short summary: found, applied, replies, interviews, rejections, and anything that needs the user.
