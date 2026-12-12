"""The incoming and the sent emails.

The incoming emails come from one of two places, chosen with MAIL_SOURCE in
`.env` (see `app/config.py`):

- "sample": the invented emails in `sample_data/fake_emails.json`.
- "imap":   the real mailbox at Hetzner (`app/mailbox.py`). The emails are
  copied into `data/inbox.json` once and read from there, so that the page,
  which asks for the emails twice a second, does not reach the mail server.
  `refresh_inbox` copies them again.

Every email has `read` (True / False). An email becomes read when a
volunteer opens it in the app or starts a case with it, and unread again
with "Start over" (`mark_read`). With the real mailbox this is the
webmail's read flag, so the app and the webmail always agree; an email read
in the webmail shows as read after the next copy (`refresh_inbox`). The
sample emails are remembered in `data/sample_read.json`.

"Sending" a reply still only stores it in a local file,
`data/sent_emails.json`. The rest of the application only uses the
functions below.
"""

import hashlib
import json
import threading
from datetime import datetime

from app import mailbox
from app.config import INBOX_CACHE, MAIL_SOURCE, SAMPLE_DIR, SAMPLE_READ, SENT_EMAILS


# ---------------------------------------------------------------------------
# Incoming emails
# ---------------------------------------------------------------------------
def load_emails() -> list[dict]:
    """Return all emails, oldest first, each with a short `id` that is safe to use in a URL."""
    if MAIL_SOURCE == "imap":
        if not INBOX_CACHE.exists():
            return refresh_inbox()  # first start: copy the emails once
        emails = json.loads(INBOX_CACHE.read_text(encoding="utf-8"))
        for email in emails:
            email.setdefault("read", False)  # copies made before `read` existed
        return emails
    return _load_sample_emails()


def get_email(email_id: str) -> dict | None:
    """Return one email by its id, or None if there is no such email."""
    return next((email for email in load_emails() if email["id"] == email_id), None)


def refresh_inbox() -> list[dict]:
    """Copy the newest emails from the mailbox into `INBOX_CACHE` and return them.

    Raises RuntimeError with a readable message if the mailbox cannot be read.
    """
    emails = mailbox.fetch_inbox()
    for email in emails:
        email["id"] = _short_id(email["message_id"])
    _save_inbox(emails)
    return emails


def _save_inbox(emails: list[dict]) -> None:
    INBOX_CACHE.parent.mkdir(exist_ok=True)
    INBOX_CACHE.write_text(json.dumps(emails, indent=2, ensure_ascii=False), encoding="utf-8")


def _load_sample_emails() -> list[dict]:
    emails = json.loads((SAMPLE_DIR / "fake_emails.json").read_text(encoding="utf-8"))
    read_ids = _sample_read_ids()
    for email in emails:
        # "<fake-001@example.org>" -> "fake-001"
        email["id"] = email["message_id"].strip("<>").split("@")[0]
        email["read"] = email["id"] in read_ids
    return emails


def _sample_read_ids() -> set[str]:
    """The ids of the sample emails a volunteer has read."""
    if not SAMPLE_READ.exists():
        return set()
    return set(json.loads(SAMPLE_READ.read_text(encoding="utf-8")))


def _short_id(message_id: str) -> str:
    """A short id made from the Message-ID.

    Real Message-IDs contain characters such as "/", "+" or "=" that do not
    belong in a web address, so the id is the start of their hash instead.
    The same Message-ID always gives the same id, so cases survive a refresh.
    """
    return hashlib.sha1(message_id.encode("utf-8")).hexdigest()[:12]


def mark_read(email_ids: list[str], read: bool = True) -> None:
    """Mark emails as read (or unread): in the app, and in the webmail too.

    Sample emails: only remembered in `SAMPLE_READ`. Real mailbox: stored in
    the local copy at once (so the page shows it), then sent to the mail
    server. A server failure is only printed: opening an email or starting
    a case must not fail because the mail server could not be reached.
    """
    if MAIL_SOURCE != "imap":
        read_ids = _sample_read_ids()
        read_ids = read_ids | set(email_ids) if read else read_ids - set(email_ids)
        SAMPLE_READ.parent.mkdir(exist_ok=True)
        SAMPLE_READ.write_text(json.dumps(sorted(read_ids), indent=2), encoding="utf-8")
        return
    emails = load_emails()
    for email in emails:
        if email["id"] in email_ids:
            email["read"] = read
    _save_inbox(emails)
    uids = [email["uid"] for email in emails if email["id"] in email_ids]
    try:
        mailbox.set_read(uids, read)
    except Exception as error:
        state = "read" if read else "unread"
        print(f"Could not mark {len(uids)} email(s) as {state} in the mailbox: {error}")


# ---------------------------------------------------------------------------
# Sent replies (simulated)
# ---------------------------------------------------------------------------
# Several cases can send at the same moment (each run has its own thread).
# Reading the list, adding to it and saving it must happen as one step, or
# two replies sent together would each save a list without the other one.
_sent_lock = threading.Lock()


def load_sent_emails() -> list[dict]:
    """Return every reply sent so far, oldest first."""
    if not SENT_EMAILS.exists():
        return []
    return json.loads(SENT_EMAILS.read_text(encoding="utf-8"))


def _save_sent_emails(sent: list[dict]) -> None:
    """Write the list to a temporary file first, then put it in place in one
    step, so a reader never finds a half-written (or empty) file."""
    SENT_EMAILS.parent.mkdir(exist_ok=True)
    temporary = SENT_EMAILS.with_suffix(".tmp")
    temporary.write_text(json.dumps(sent, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(SENT_EMAILS)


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
    with _sent_lock:
        _save_sent_emails(load_sent_emails() + [record])
    return record


def was_sent(case_id: str, body: str) -> bool:
    """True if a reply with exactly this text was sent in the case `case_id`."""
    return any(
        mail["case_id"] == case_id and mail["body"] == body for mail in load_sent_emails()
    )


def forget_sent_emails(case_id: str) -> None:
    """Remove the stored replies of one case (when the case starts over)."""
    with _sent_lock:
        _save_sent_emails([mail for mail in load_sent_emails() if mail["case_id"] != case_id])
