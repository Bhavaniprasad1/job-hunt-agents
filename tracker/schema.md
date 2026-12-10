# The tracker

Job Application Tracker, a Claude Sheet: {TRACKER_URL}
- Reach it only through the Claude Docs connector. Call `guide` with `topic.sheets` first, then `read` the project for its workbook node, then `readSheets` for the current revision before every write.
- Sheet `Applications`: summary counts in rows 1 and 2, header in row 4, records from row 5. Columns: A Date found, B Company, C Role, D Location, E Work mode, F Match % (number 0 to 1), G Stage, H Sponsorship notes, I Job link, J Resume file, K Cover letter, L Applied on, M Follow up by, N Last contact, O Notes, P Outcome note.
- Stage values: Found, Tailored, Ready to submit, Applied, Followed up, Interview, Offer, Rejected, Skipped.
- Append new rows under the last record and extend the Stage dropdown to them. Before adding a job, check columns B, C and I so the same posting is never added twice.
- Sheet `Needs you`: every job that needs the user (mandatory account creation, sign-in, CAPTCHA, a form question the standard answers don't cover, an assessment). Columns: A Date, B Company, C Role, D Link (the exact page to open), E What to do (plain steps), F Why, G Done (checkbox, false when added). Must be complete by 10:00 AM ET. When the user ticks Done, the next run picks that job back up.
- Sheet `Run log`: after every run add one row: Date, Agent (exactly "Job Scout", "Applier" or "Email agent"), Jobs handled (a number), Result, Needs from you. The `Agents` sheet counts runs and jobs from this log.
- Never clear or overwrite rows the user edited without asking.

