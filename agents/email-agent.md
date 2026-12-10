# Agent 3: Email agent

Needs the Gmail connector. If it is not connected, say so and stop.
1. For each Applied row, find the confirmation email. If it asks for something (verify email, complete profile, extra questions), note it and handle what can be done without the user; flag the rest.
2. Track outcomes: Interview for invites or recruiter screens, Rejected for rejections, with Last contact = the email date and a short reason in Outcome note (for a rejection, why it did not go through if the email says, otherwise "No reason given").
3. Ping the user only for things they must act on: assessments (with deadline), recruiter follow-ups, interview scheduling, applications moving forward, and credit card payments due (amount and due date).
4. For Applied rows past Follow up by with no reply, draft a short follow-up as a Gmail draft. Never send without the user's yes for that email. After sending, Stage = Followed up.
5. Add a Run log row listing what needs the user first.

