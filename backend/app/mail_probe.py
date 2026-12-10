"""Look at the mailbox without changing anything (step 0 of the mail work).

Run from the `backend` folder:

    uv run python -m app.mail_probe

It logs in with the MAIL_* values from `.env` and prints:
- what the server can do (its "capabilities"),
- the folders and their exact names (needed later to save sent replies),
- whether the server accepts our own labels on emails (PERMANENTFLAGS),
- one line per email in the Inbox: its flags and labels, sender, subject.

Nothing is changed: no email is marked as read, moved or labelled.
"""

import sys

from imap_tools import MailMessageFlags

from app.config import MAIL_HOST, MAIL_USER
from app.mailbox import connect

LINE = "-" * 72


def main() -> None:
    try:
        mailbox = connect()
    except RuntimeError as error:
        sys.exit(str(error))

    with mailbox:
        client = mailbox.client  # the plain IMAP connection underneath
        print(f"Logged in to {MAIL_HOST} as {MAIL_USER}\n")

        print(f"{LINE}\nCAPABILITIES (what the server supports)")
        print(" ".join(sorted(client.capabilities)))

        print(f"\n{LINE}\nFOLDERS (exact names; the flags in brackets mark special folders)")
        for folder in mailbox.folder.list():
            print(f"  {folder.name:<30} {' '.join(folder.flags)}")

        # Opening the Inbox for writing (not read-only) makes the server say
        # which flags may be stored. Opening it changes nothing.
        client.select("INBOX")
        flags = client.response("FLAGS")[1]
        permanent = client.response("PERMANENTFLAGS")[1]
        print(f"\n{LINE}\nLABELS")
        print(f"  Flags in use:        {flags}")
        print(f"  Flags that can stay: {permanent}")
        if permanent and permanent[0] and b"\\*" in permanent[0]:
            print("  -> The server accepts our own labels (IMAP keywords). Good.")
        else:
            print("  -> No own labels possible: the app would have to use folders.")

        messages = list(mailbox.fetch(mark_seen=False, bulk=True))
        unread = sum(MailMessageFlags.SEEN not in message.flags for message in messages)
        print(f"\n{LINE}\nINBOX: {len(messages)} emails, {unread} unread\n")
        print(f"  {'uid':>5}  {'read':<5} {'other flags and labels':<24} {'date':<17} sender / subject")
        for message in messages:
            read = "yes" if MailMessageFlags.SEEN in message.flags else "no"
            others = " ".join(flag for flag in message.flags if flag != MailMessageFlags.SEEN)
            newsletter = "  [newsletter]" if "list-unsubscribe" in message.headers else ""
            no_id = "  [no Message-ID]" if "message-id" not in message.headers else ""
            print(
                f"  {message.uid:>5}  {read:<5} {others or '-':<24} "
                f"{message.date:%Y-%m-%d %H:%M}  {message.from_}\n"
                f"  {'':>5}  {message.subject or '(no subject)'}{newsletter}{no_id}"
            )

    print(f"\n{LINE}\nNothing was changed in the mailbox.")


if __name__ == "__main__":
    main()
