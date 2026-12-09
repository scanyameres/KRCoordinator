"""Database access for emails.

Plain SQL with psycopg, no ORM. There is one table so far (`emails`); every
function takes an open connection so callers decide when to commit.
"""

import sys

import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL

SCHEMA = """
CREATE TABLE IF NOT EXISTS emails (
    id              SERIAL PRIMARY KEY,
    message_id      TEXT UNIQUE NOT NULL,   -- id given by the mail server
    sender          TEXT NOT NULL,
    subject         TEXT NOT NULL,
    body            TEXT NOT NULL,
    received_at     TIMESTAMPTZ NOT NULL,
    category        TEXT,                   -- set by triage; NULL = not labelled yet
    category_reason TEXT                    -- one sentence explaining the label
);
"""


def connect() -> psycopg.Connection:
    """Open a connection whose rows come back as dictionaries.

    Exits with a readable hint when the database is not reachable, which
    almost always means the Docker container is not running.
    """
    try:
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    except psycopg.OperationalError as error:
        sys.exit(
            "Could not connect to the database.\n"
            "Is Docker Desktop running, and did you run `docker compose up -d` "
            "in the repository root?\n"
            f"Details: {error}"
        )


def init_schema(conn: psycopg.Connection) -> None:
    """Create the tables if they do not exist yet."""
    conn.execute(SCHEMA)


def insert_email(conn: psycopg.Connection, email: dict) -> bool:
    """Store one email. Returns False if its message_id is already stored."""
    cursor = conn.execute(
        """
        INSERT INTO emails (message_id, sender, subject, body, received_at)
        VALUES (%(message_id)s, %(sender)s, %(subject)s, %(body)s, %(received_at)s)
        ON CONFLICT (message_id) DO NOTHING
        """,
        email,
    )
    return cursor.rowcount == 1


def fetch_emails(conn: psycopg.Connection, only_unlabelled: bool = True) -> list[dict]:
    """Return emails, oldest first. By default only those without a label."""
    where = "WHERE category IS NULL" if only_unlabelled else ""
    return conn.execute(f"SELECT * FROM emails {where} ORDER BY received_at").fetchall()


def save_triage(conn: psycopg.Connection, email_id: int, category: str, reason: str) -> None:
    """Write the triage label and its explanation for one email."""
    conn.execute(
        "UPDATE emails SET category = %s, category_reason = %s WHERE id = %s",
        (category, reason, email_id),
    )
