"""Central configuration.

All settings come from the `.env` file in the repository root (see
`.env.example`). Other modules import the constants below instead of reading
environment variables themselves.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> parents[2] is the repository root
REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

# OpenRouter exposes an OpenAI-compatible API, so only the URL and key differ.
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# The models, prompts and limits are not here: they are settings a volunteer
# can change on the admin page (`app/settings.py`).

# Where the incoming emails come from:
#   "sample"  the invented emails in sample_data/fake_emails.json (default)
#   "imap"    the real Hetzner mailbox (`app/mailbox.py`), with the login below
MAIL_SOURCE = os.getenv("MAIL_SOURCE", "sample")

# The Hetzner mailbox. "mail.your-server.de" is literally the server's name for
# every konsoleH mailbox. The user name is the full email address. The password
# belongs in `.env` only, never in the code or in git.
MAIL_HOST = os.getenv("MAIL_HOST", "mail.your-server.de")
MAIL_USER = os.getenv("MAIL_USER", "")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")

# Input data for the local demo: invented emails, real calendar events
SAMPLE_DIR = REPO_ROOT / "backend" / "sample_data"

# The emails last copied from the mailbox (MAIL_SOURCE=imap), so the app does
# not ask the mail server every time the page refreshes. Ignored by git.
# `uv run python -m app.fetch_mail` copies them again.
INBOX_CACHE = REPO_ROOT / "backend" / "data" / "inbox.json"

# What the assistant knows about the Kulturraum: one Markdown file per topic,
# compiled from the real documents
KNOWLEDGE_DIR = REPO_ROOT / "backend" / "knowledge"

# The Kulturraum's past email conversations, cleaned and anonymised (see
# docs/KR_emails/README.md). Real emails, so the file is ignored by git and
# stays on this computer; another place can be set in `.env`.
PAST_EMAILS_FILE = Path(
    os.getenv("PAST_EMAILS_FILE", REPO_ROOT / "docs" / "KR_emails" / "threads.json")
)

# The search index built from them (`uv run python -m app.build_past_emails`):
# the text of every past email with its vector. Ignored by git.
PAST_EMAILS_INDEX = REPO_ROOT / "backend" / "data" / "past_emails_index.json"

# Local file where the graph saves the state of every case (SQLite, no Docker
# needed). Ignored by git. Delete the file to start all cases from scratch.
CASES_DB = REPO_ROOT / "backend" / "data" / "cases.sqlite"

# Long-term memory: the facts volunteers kept during reviews ("this week only
# 10 chairs"), shared by all cases. A LangGraph SqliteStore (`planning/memory.py`).
# Ignored by git. Delete the file to start with no facts.
MEMORY_DB = REPO_ROOT / "backend" / "data" / "memory.sqlite"

# Which later email belongs to which case (when an organiser wrote a new email
# instead of answering). A small JSON file next to the case database.
EMAIL_LINKS = REPO_ROOT / "backend" / "data" / "email_links.json"

# The replies a volunteer has sent. Sending is simulated for now: a reply is
# only written to this file. Ignored by git.
SENT_EMAILS = REPO_ROOT / "backend" / "data" / "sent_emails.json"

# Which invented sample emails a volunteer has read (a list of email ids).
# The real mailbox keeps this itself, as the webmail's read flag. Ignored by git.
SAMPLE_READ = REPO_ROOT / "backend" / "data" / "sample_read.json"

# Where the calendar is: "local" (the file below) or "google" (a Google
# calendar, see `app/google_calendar.py`).
CALENDAR_SOURCE = os.getenv("CALENDAR_SOURCE", "local")

# The local calendar, copied from the sample calendar on first use; the
# assistant adds confirmed events and volunteers can edit it. Ignored by git.
# Delete the file to go back to the sample calendar.
CALENDAR = REPO_ROOT / "backend" / "data" / "calendar.json"

# The Google calendar (only used with CALENDAR_SOURCE=google): its id, and the
# key of the service account it is shared with. The key is a secret: it stays
# in backend/data/, which is ignored by git.
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "")
GOOGLE_SERVICE_ACCOUNT_FILE = Path(
    os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", REPO_ROOT / "backend" / "data" / "google-service-account.json")
)

# What a volunteer changed on the admin page (models, limits, prompts). Only
# the changed values; the defaults are in `app/settings.py`. Ignored by git.
# Delete the file to go back to all defaults.
SETTINGS_FILE = REPO_ROOT / "backend" / "data" / "settings.json"

# Earlier versions of the Kulturraum documents: before a document is changed
# on the admin page, its old text is copied here, with the time in its name.
# Ignored by git.
DOCUMENT_HISTORY = REPO_ROOT / "backend" / "data" / "document_history"

# The help for users: the user guide (a small website), the one-page
# overviews and the intro films. Plain files, served as they are by the API
# at /api/help/ (see the end of `app/api.py`).
USER_HELP_DIR = REPO_ROOT / "docs" / "user"

# "Report a problem": one JSON file per report, with a snapshot of the case and
# of the app at that moment, for review later (`app/reports.py`). Ignored by git.
REPORTS_DIR = REPO_ROOT / "backend" / "data" / "reports"
# "Share a suggestion": the same snapshot, with a required comment, in a
# subfolder of the reports.
SUGGESTIONS_DIR = REPORTS_DIR / "suggestions"

# How many tokens the models used and what they cost, per day (`app/usage.py`).
# The daily cost limit is checked against it. Ignored by git. Delete the file
# to start counting from zero.
USAGE_FILE = REPO_ROOT / "backend" / "data" / "usage.json"

# Who may sign in (password hashes) and who is signed in now (`app/auth.py`).
# Ignored by git.
USERS_FILE = REPO_ROOT / "backend" / "data" / "users.json"
SESSIONS_FILE = REPO_ROOT / "backend" / "data" / "sessions.json"

# The real Kulturraum calendar (public Google calendar, iCal format). Not used
# by the code: `sample_data/sample_calendar.json` was copied from it once. The
# app works with its own calendar instead (CALENDAR_SOURCE above).
CALENDAR_ICAL_URL = os.getenv(
    "CALENDAR_ICAL_URL",
    "https://calendar.google.com/calendar/ical/"
    "56b887191c52d73b72bbd204d7cdd24bf140d80f37dce0b9630b375b07c799ae"
    "%40group.calendar.google.com/public/basic.ics",
)
