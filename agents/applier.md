# Agent 2: Applier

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

