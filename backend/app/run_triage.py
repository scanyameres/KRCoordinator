"""Label the stored emails and print the result.

Run from the `backend` folder:

    uv run python -m app.run_triage          # only emails without a label
    uv run python -m app.run_triage --redo   # label all emails again
"""

import sys

from app import db
from app.triage import build_triage_model, classify_email


def main() -> None:
    redo = "--redo" in sys.argv
    try:
        build_triage_model()  # fails early, with a readable message, if the key is missing
    except RuntimeError as error:
        sys.exit(str(error))

    with db.connect() as conn:
        db.init_schema(conn)
        emails = db.fetch_emails(conn, only_unlabelled=not redo)
        if not emails:
            print("Nothing to label. Run `uv run python -m app.seed` first, or use --redo.")
            return

        for email in emails:
            # One failing email (network, model error) must not stop the rest.
            try:
                result = classify_email(email["sender"], email["subject"], email["body"])
            except Exception as error:
                print(f"[failed]          {email['subject']}\n    {error}")
                continue

            db.save_triage(conn, email["id"], result.category, result.reason)
            conn.commit()  # keep each label even if a later email fails
            print(f"[{result.category:<14}]  {email['subject']}\n    {result.reason}")


if __name__ == "__main__":
    main()
