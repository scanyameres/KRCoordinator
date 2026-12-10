"""Copy the newest emails from the mailbox into the app.

Run from the `backend` folder (with MAIL_SOURCE=imap in `.env`):

    uv run python -m app.fetch_mail

The emails are stored in `backend/data/inbox.json`, which the app reads.
The app also does this by itself the first time it starts without that file.
Run it again to see emails that arrived since. Nothing is marked as read.
"""

import sys

from app.config import MAIL_SOURCE
from app.emails import refresh_inbox


def main() -> None:
    if MAIL_SOURCE != "imap":
        sys.exit("MAIL_SOURCE is not 'imap' in .env, so the app uses the invented emails.")
    try:
        emails = refresh_inbox()
    except RuntimeError as error:
        sys.exit(str(error))
    print(f"{len(emails)} emails copied from the mailbox:")
    for email in emails:
        print(f"  {email['received_at'][:16]}  {email['subject']}  ({email['sender']})")


if __name__ == "__main__":
    main()
