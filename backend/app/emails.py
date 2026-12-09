"""The incoming and the sent emails.

For now the incoming emails are read from `sample_data/fake_emails.json`
(invented data), and "sending" a reply only stores it in a local file,
`data/sent_emails.json`. Later this module will read from and send through
the real mailbox instead; the rest of the application only uses the
functions below.
"""

import json
from datetime import datetime

from app.config import SAMPLE_DIR, SENT_EMAILS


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


def load_sent_emails() -> list[dict]:
    """Return every reply sent so far, oldest first."""
    if not SENT_EMAILS.exists():
        return []
    return json.loads(SENT_EMAILS.read_text(encoding="utf-8"))


def _save_sent_emails(sent: list[dict]) -> None:
    SENT_EMAILS.parent.mkdir(exist_ok=True)
    SENT_EMAILS.write_text(json.dumps(sent, indent=2, ensure_ascii=False), encoding="utf-8")


def send_email(case_id: str, body: str) -> dict:
    """"Send" a reply in the case `case_id`. Simulated: it is only stored.

    The recipient and the subject come from the email that started the case.
    Returns the stored record.
    """
    first = get_email(case_id) or {}
    record = {
        "case_id": case_id,
        "date": datetime.now().isoformat(timespec="seconds"),
        "to": first.get("sender", ""),
        "subject": f"Re: {first.get('subject', '')}".strip(),
        "body": body,
    }
    _save_sent_emails(load_sent_emails() + [record])
    return record


def forget_sent_emails(case_id: str) -> None:
    """Remove the stored replies of one case (when the case starts over)."""
    _save_sent_emails([mail for mail in load_sent_emails() if mail["case_id"] != case_id])
