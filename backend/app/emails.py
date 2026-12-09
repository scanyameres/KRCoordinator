"""The incoming emails.

For now they are read from `sample_data/fake_emails.json` (invented data).
Later this module will read from the mailbox or the database instead; the
rest of the application only uses the two functions below.
"""

import json

from app.config import SAMPLE_DIR


def load_emails() -> list[dict]:
    """Return all emails, each with a short `id` that is safe to use in a URL."""
    emails = json.loads((SAMPLE_DIR / "fake_emails.json").read_text(encoding="utf-8"))
    for email in emails:
        # "<fake-001@example.org>" -> "fake-001"
        email["id"] = email["message_id"].strip("<>").split("@")[0]
    return emails


def get_email(email_id: str) -> dict | None:
    """Return one email by its id, or None if there is no such email."""
    return next((email for email in load_emails() if email["id"] == email_id), None)
