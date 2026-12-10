# Midday round

Schedule: `CRON_TZ=America/New_York 0 12 * * *`

Midday job hunt round for {CANDIDATE_NAME}. Work until 3:00 PM ET, then stop.

1. Read the playbook at {WORK_FOLDER}\Agent_Playbook.md in full and follow it exactly (candidate profile, standard form answers, tracker layout, rules for all three agents). Master resume: {WORK_FOLDER}\Master\{MASTER_RESUME}.
2. Tracker: the Claude Sheet {TRACKER_URL} via the Claude Docs connector (call guide with topic.sheets first).
3. First, pick up every Needs you row ticked Done: the candidate has cleared the blocker (signed in, made the account). Finish and submit those applications in the built-in browser on this computer.
4. Then, if today's applied count is under the target of 50, run the Job Scout for more excellent matches (75%+, playbook exclusions) and the Applier on them: tailor the resume, write a natural cover letter, save both in the Tailored Resumes and Cover Letters folders, apply as a guest where possible, fill every question from the master resume and standard answers, upload and submit. Standing approval to submit applies when every answer is covered. Never type passwords or solve CAPTCHAs; blockers go on Needs you with link, steps and reason.
5. Run the Email agent with Gmail (drafts only, never send).
6. Add Run log rows and end with a short summary.
