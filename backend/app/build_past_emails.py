"""Build the search index over the Kulturraum's past email conversations.

Run from the `backend` folder:

    uv run python -m app.build_past_emails

It reads the cleaned, anonymised conversations (`docs/KR_emails/threads.json`,
not in git), turns every email into a vector with the embedding model chosen
on the admin page, and saves the result to `backend/data/past_emails_index.json`
(not in git either). One embedding call per batch of emails: a few cents.

Run it again when the conversations file or the embedding model changes.
Without the index the app still works; the check of the past emails is then
skipped.
"""

import sys

from app.config import PAST_EMAILS_INDEX
from app.planning.past_emails import NotAvailable, build_index
from app.settings import get


def main() -> None:
    print(f"Embedding the past emails with {get('embedding_model')} ...")
    try:
        emails, conversations = build_index()
    except (NotAvailable, RuntimeError) as error:
        sys.exit(str(error))
    print(f"Done: {emails} emails from {conversations} conversations, saved to {PAST_EMAILS_INDEX}")


if __name__ == "__main__":
    main()
