# Night round

Schedule: `CRON_TZ=America/New_York 0 21 * * *`

Night job hunt round for {CANDIDATE_NAME}. Work until 11:00 PM ET, then stop.

1. Read the playbook at {WORK_FOLDER}\Agent_Playbook.md in full and follow it exactly (candidate profile, standard form answers, tracker layout, rules for all three agents). Master resume: {WORK_FOLDER}\Master\{MASTER_RESUME}.
2. Tracker: the Claude Sheet {TRACKER_URL} via the Claude Docs connector (call guide with topic.sheets first).
3. First, finish every Needs you row ticked Done since the evening check-in: submit those applications in the built-in browser on this computer.
4. Then, if today's applied count is under 50, run the Scout and Applier for more excellent matches, same rules as the playbook: tailored resume and natural cover letter saved in the Tailored Resumes and Cover Letters folders, guest applications where possible, answers only from the master resume and standard answers, standing approval to submit when every answer is covered. Never type passwords or solve CAPTCHAs; blockers go on Needs you for tomorrow morning.
5. Run the Email agent with Gmail (drafts only, never send).
6. Add Run log rows and end with the day's summary: found, applied, replies, interviews, rejections, and what is waiting for tomorrow.
