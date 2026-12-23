"""Sign-in: who may use the app.

Two small files in `backend/data/` (ignored by git):

- `users.json`     {user name: {"salt", "hash"}}. Only a hash of the password
                   is kept: it can check a password, but not be turned back
                   into it.
- `sessions.json`  {hash of a token: {"user", "expires"}}. At sign-in the
                   browser gets a long random token as a cookie and sends it
                   with every request; here we look up whose it is. Kept in a
                   file, so a restart of the API signs nobody out.

`require_user` runs before every address of the API (see `api.py`) and
answers 401 to anyone who is not signed in.

Add a user, or give one a new password, from the `backend` folder:

    uv run python -m app.auth NAME
"""

import hashlib
import hmac
import json
import secrets
import sys
import threading
import time
from getpass import getpass
from pathlib import Path

from fastapi import HTTPException, Request

from app.config import SESSIONS_FILE, USERS_FILE

COOKIE = "krc_session"
SESSION_SECONDS = 7 * 24 * 60 * 60  # sign in again after a week

# What works without signing in: signing in and out, and the diagram on the
# locked page (it shows how the assistant works, never an email). Everything
# not listed here is closed, also addresses added later.
PUBLIC_PATHS = {"/api/login", "/api/logout", "/api/session", "/api/graph"}

# Requests run in several threads: one at a time may use the files.
_lock = threading.Lock()


def _read(file: Path) -> dict:
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def _write(file: Path, content: dict) -> None:
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")


def _user_key(name: str) -> str:
    """"User" and " user " are the same person."""
    return name.strip().lower()


def _hash_password(password: str, salt: str) -> str:
    """scrypt is slow on purpose, so guessing many passwords takes long. The
    random salt gives two users with the same password different hashes."""
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def _hash_token(token: str) -> str:
    """Tokens are stored hashed too: the file alone lets nobody in."""
    return hashlib.sha256(token.encode()).hexdigest()


# --- Users -------------------------------------------------------------------
def set_password(name: str, password: str) -> None:
    """Add a user, or change the password (which signs them out everywhere)."""
    user = _user_key(name)
    if not user or not password:
        raise ValueError("A user needs a name and a password.")
    salt = secrets.token_hex(16)
    with _lock:
        users = _read(USERS_FILE)
        users[user] = {"salt": salt, "hash": _hash_password(password, salt)}
        _write(USERS_FILE, users)
        sessions = _read(SESSIONS_FILE)
        _write(SESSIONS_FILE, {key: s for key, s in sessions.items() if s["user"] != user})


# --- Sessions ----------------------------------------------------------------
def sign_in(name: str, password: str) -> tuple[str, str] | None:
    """Check the password. Return (user, new token), or None if it is wrong."""
    user = _user_key(name)
    with _lock:
        stored = _read(USERS_FILE).get(user)
    # An unknown name takes as long as a wrong password, so the time of the
    # answer does not tell which names exist.
    expected = stored or {"salt": "00" * 16, "hash": ""}
    if not hmac.compare_digest(_hash_password(password, expected["salt"]), expected["hash"]):
        return None

    token = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        # Expired sessions are cleaned up on the way.
        sessions = {key: s for key, s in _read(SESSIONS_FILE).items() if s["expires"] > now}
        sessions[_hash_token(token)] = {"user": user, "expires": now + SESSION_SECONDS}
        _write(SESSIONS_FILE, sessions)
    return user, token


def sign_out(token: str) -> None:
    """Forget the session: its token is worthless from now on."""
    with _lock:
        sessions = _read(SESSIONS_FILE)
        if sessions.pop(_hash_token(token), None):
            _write(SESSIONS_FILE, sessions)


def current_user(request: Request) -> str | None:
    """The user who sent this request, or None if nobody is signed in."""
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with _lock:
        session = _read(SESSIONS_FILE).get(_hash_token(token))
        users = _read(USERS_FILE)
    # A user removed from users.json is out at once.
    if session is None or session["expires"] <= time.time() or session["user"] not in users:
        return None
    return session["user"]


def require_user(request: Request) -> None:
    """Runs before every address of the API: 401 unless public or signed in."""
    if request.url.path not in PUBLIC_PATHS and current_user(request) is None:
        raise HTTPException(status_code=401, detail="Please sign in.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: uv run python -m app.auth NAME")
    first = getpass("Password (not shown while typing): ")
    if first != getpass("Again: "):
        sys.exit("The two passwords differ. Nothing was changed.")
    try:
        set_password(sys.argv[1], first)
    except ValueError as error:
        sys.exit(str(error))
    print(f"Saved. {_user_key(sys.argv[1])} can sign in now.")
