"""Load the fake emails into the database.

Run from the `backend` folder:   uv run python -m app.seed

Safe to run more than once: emails that are already stored are skipped.
"""

import json
from pathlib import Path

from app import db

SAMPLE_FILE = Path(__file__).resolve().parents[1] / "sample_data" / "fake_emails.json"


def main() -> None:
    emails = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))

    # `with` commits when the block ends without an error.
    with db.connect() as conn:
        db.init_schema(conn)
        added = sum(db.insert_email(conn, email) for email in emails)

    print(f"{added} new email(s) stored, {len(emails) - added} already present.")


if __name__ == "__main__":
    main()
