# Communications

Email templates (HTML + text) cover verification, welcome, password reset, review request, signature request/reminder, approved, changes requested, declined, cancelled, completed, and expiry warning. Configure SMTP in `.env` for real delivery. Without SMTP, messages are recorded as **simulated** and are not delivered; this is labeled in the UI and communication history. In-app notifications support unread counts and mark-as-read. `python scripts/process_jobs.py` processes queued email/reminders.
