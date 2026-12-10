# Setup for a new user

About 30 minutes. Needs a Claude plan with scheduled tasks, the Claude desktop app, and a Windows or Mac PC that stays on.

1. **Folder.** Create a work folder, for example `Desktop\Claude Agent Work`, with `Master`, `Tailored Resumes` and `Cover Letters` inside. Put your master resume (.docx) in `Master`.
2. **Profile.** Copy `claude-mode/candidate.example.md` to `config/candidate.md` and fill in every line.
3. **Playbook.** Open `claude-mode/SKILL.md`, replace `{WORK_FOLDER}`, `{MASTER_RESUME}`, `{TRACKER_URL}` and `{CANDIDATE_NAME}`, append the contents of your `candidate.md`, and save it as `Agent_Playbook.md` in the work folder.
4. **Tracker.** Ask Claude: "Make a Claude Sheet called Job Application Tracker using tracker/schema.md." Put its link in the playbook as `{TRACKER_URL}`.
5. **Gmail.** In Claude, Settings, Connectors, connect Gmail.
6. **Schedules.** In a Claude chat linked to your computer, paste each file in `claude-mode/schedules/` (with the placeholders filled in) and ask Claude to create it as a scheduled task at the time shown, attached to your work folder.
7. **PC.** Set sleep to Never when plugged in, and closing the lid to Do nothing. Keep the Claude app open; a locked screen is fine.
8. **Allow the folder.** Open each scheduled task's page in the Claude desktop app and allow the work folder if it shows a warning mark.

Each day: clear the `Needs you` sheet at the check-ins and tick Done.
