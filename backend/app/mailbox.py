"""The connection to the real mailbox at Hetzner (IMAP).

IMAP is the standard way for a mail program to read a mailbox that stays on
the server: the Hetzner webmail uses it, and so do Thunderbird and Outlook.
Everything done through IMAP (reading, read/unread, labels) is therefore
seen by the webmail too.

The `imap-tools` library hides the details of the IMAP protocol. The rest
of the app does not use this module directly, only through `app/emails.py`.

Sending is not here yet (it will use SMTP, a different protocol).
"""

import html
import re

from imap_tools import MailBox, MailMessage, MailMessageFlags
from imap_tools.errors import MailboxLoginError

from app.config import MAIL_HOST, MAIL_PASSWORD, MAIL_USER
from app.settings import get


def connect() -> MailBox:
    """Log in to the mailbox and open the Inbox.

    Use it with `with connect() as mailbox:` so the connection is closed
    afterwards. Raises RuntimeError with a readable message on failure.
    """
    if not MAIL_USER or not MAIL_PASSWORD:
        raise RuntimeError(
            "MAIL_USER or MAIL_PASSWORD is missing. Add both to the .env file "
            "in the repository root (see .env.example)."
        )
    try:
        # Port 993 with SSL (the default of MailBox) is the encrypted IMAP port.
        return MailBox(MAIL_HOST).login(MAIL_USER, MAIL_PASSWORD, initial_folder="INBOX")
    except MailboxLoginError:
        raise RuntimeError(
            f"The mail server refused the login for {MAIL_USER}. "
            "Check MAIL_USER (the full email address) and MAIL_PASSWORD in .env."
        ) from None
    except OSError as error:  # no network, wrong server name, ...
        raise RuntimeError(f"Could not reach the mail server {MAIL_HOST}: {error}") from None


def fetch_inbox(limit: int | None = None) -> list[dict]:
    """Return the newest `limit` emails of the Inbox, oldest first.

    Without `limit`, the setting `mail_fetch_limit` (admin page) is used: only
    the newest emails are copied, because the real Kulturraum mailbox holds
    thousands, which the app does not need.

    The emails are read without marking them as read (`mark_seen=False`, in
    IMAP terms "BODY.PEEK"): only the volunteers decide what counts as read.
    """
    with connect() as mailbox:
        # reverse=True: newest first, so `limit` keeps the newest ones.
        messages = mailbox.fetch(limit=limit or get("mail_fetch_limit"), reverse=True, mark_seen=False, bulk=True)
        emails = [to_email(message) for message in messages]
    return emails[::-1]


def to_email(message: MailMessage) -> dict:
    """Turn one message from the server into the dict the app uses.

    Same keys as the fake emails (message_id, sender, subject, received_at,
    body, references), plus `uid`: the number the server gives the email in this folder,
    needed to change its flags later, and `read`: whether it is marked as
    read in the webmail.
    """
    message_id = (message.headers.get("message-id") or ("",))[0].strip()
    if not message_id:
        # Rare, but possible: invent a stable one from the server's number.
        message_id = f"<uid-{message.uid}@{MAIL_HOST}>"
    return {
        "uid": message.uid,
        "message_id": message_id,
        # "Name <address>" like the fake emails; only the address if there is no name
        "sender": message.from_values.full if message.from_values else message.from_,
        "subject": message.subject or "(no subject)",
        "received_at": message.date.isoformat(),
        "read": MailMessageFlags.SEEN in message.flags,
        "body": message.text.strip() or html_to_text(message.html),
        "references": references(message),
    }


def references(message: MailMessage) -> list[str]:
    """The Message-IDs of the earlier emails this one answers, oldest first.

    When someone clicks "Reply", their email program fills two headers:
    `References` (the ids of the whole conversation so far) and
    `In-Reply-To` (the id of the email being answered). Both are lists of
    ids like `<abc@example.org>`. `matching.case_from_headers` uses them to
    find the case a reply belongs to, without asking a model.
    """
    ids = []
    for header in ("references", "in-reply-to"):
        for value in message.headers.get(header, ()):
            ids += re.findall(r"<[^<>\s]+>", value)
    return list(dict.fromkeys(ids))  # each id once, order kept


def html_to_text(text: str) -> str:
    """A rough plain-text version of an email that only has HTML (newsletters)."""
    text = re.sub(r"(?is)<(style|script|head)\b.*?</\1>", "", text)
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = (line.strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def set_read(uids: list[str], read: bool) -> None:
    """Mark emails as read (`read=True`) or unread in the mailbox.

    This is the standard IMAP flag "\\Seen", which every mail program shows.
    """
    if not uids:
        return
    with connect() as mailbox:
        mailbox.flag(uids, MailMessageFlags.SEEN, read)
