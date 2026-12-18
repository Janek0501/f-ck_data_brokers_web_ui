"""Local web credentials and revocable, process-local HTTPS sessions.

The environment password bootstraps existing installations. Once changed, the
stored verifier takes precedence; a corrupt verifier must never restore it.
No mail credentials, profile data or external identity providers are involved.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from collections import deque
from getpass import getpass

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from fuck_data_brokers import storage
from .control import Problem, Vault

USERNAME = os.environ.get("FDB_WEB_USER", "admin")
BOOTSTRAP = os.environ.get("FDB_WEB_PASSWORD", "")
if len(BOOTSTRAP) < 20:
    raise RuntimeError("FDB_WEB_PASSWORD must be set to a random value of at least 20 characters")

FILE = "web-auth.json"
MARKER = ".web-auth-configured"
COOKIE = "__Host-privacy-desk"
SESSION_SECONDS = 12 * 60 * 60
MAX_SESSIONS = 64
ITERATIONS = 600_000
WINDOW = 60
PEER_LIMIT = 5
GLOBAL_LIMIT = 30
_LOCK = threading.RLock()
_SESSIONS = {}
_FAILURES = {}


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=1, max_length=256)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=256)
    new_password: SecretStr = Field(min_length=16, max_length=128)


def _path():
    return storage.home() / FILE


def _record():
    path = _path()
    try:
        record = json.loads(path.read_bytes())
        if (record["version"] != 1 or len(bytes.fromhex(record["salt"])) != 32
                or len(bytes.fromhex(record["digest"])) != 32
                or len(bytes.fromhex(record["revision"])) != 32):
            raise ValueError
        return record
    except FileNotFoundError:
        if (path.parent / MARKER).exists():
            raise Problem("Webzugang beschädigt. Passwort im CT zurücksetzen.") from None
        return None
    except (OSError, ValueError, TypeError, KeyError):
        raise Problem("Webzugang beschädigt. Passwort im CT zurücksetzen.") from None


def _revision(record):
    return record["revision"] if record else hashlib.sha256(BOOTSTRAP.encode()).hexdigest()


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)


def _matches(record, username, password):
    if len(password) > 256 or len(username) > 128:
        return False
    valid = (hmac.compare_digest(_hash(password, bytes.fromhex(record["salt"])), bytes.fromhex(record["digest"]))
             if record else hmac.compare_digest(password.encode(), BOOTSTRAP.encode()))
    return hmac.compare_digest(username.encode(), USERNAME.encode()) and valid


def _failure_buckets(request):
    now = time.monotonic()
    root = str(_path())
    peer = request.client.host if request.client else "unknown"
    # Bound memory and the total cost of unauthenticated password guesses.
    for key, events in list(_FAILURES.items()):
        while events and now - events[0] >= WINDOW:
            events.popleft()
        if not events:
            del _FAILURES[key]
    global_events = _FAILURES.get((root, ""), deque())
    peer_events = _FAILURES.get((root, peer), deque())
    if len(global_events) >= GLOBAL_LIMIT or len(peer_events) >= PEER_LIMIT:
        raise HTTPException(429, "Zu viele Anmeldeversuche. Bitte eine Minute warten.", headers={"Retry-After": str(WINDOW)})
    return now, ((root, ""), (root, peer))


def _verify(request, record, username, password, *, rate_limit=True):
    now, keys = _failure_buckets(request) if rate_limit else (None, ())
    if not _matches(record, username, password):
        for key in keys:
            _FAILURES.setdefault(key, deque()).append(now)
        raise HTTPException(401, "Benutzername oder Passwort falsch.")
    if rate_limit:
        _FAILURES.pop(keys[1], None)


def same_origin(request):
    # Cookies alone are not authorization for a cross-origin mutation. Login
    # itself also needs this check to prevent login CSRF.
    origin = request.headers.get("origin", "")
    return (origin == f"{request.url.scheme}://{request.headers.get('host', '')}"
            and request.headers.get("sec-fetch-site", "same-origin") == "same-origin")


def _token_key(token):
    return hashlib.sha256(token.encode()).digest()


def _prune():
    now = time.monotonic()
    for key, (expires, _, _) in list(_SESSIONS.items()):
        if expires <= now:
            del _SESSIONS[key]


def _issue(response, record):
    _prune()
    while len(_SESSIONS) >= MAX_SESSIONS:
        del _SESSIONS[next(iter(_SESSIONS))]
    token = secrets.token_urlsafe(32)
    _SESSIONS[_token_key(token)] = (time.monotonic() + SESSION_SECONDS, str(_path()), _revision(record))
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, secure=True,
                        httponly=True, samesite="strict", path="/")


def _session(request, record):
    token = request.cookies.get(COOKIE, "")
    if not token or len(token) != 43:
        return False
    item = _SESSIONS.get(_token_key(token))
    return bool(item and item[0] > time.monotonic() and item[1] == str(_path())
                and hmac.compare_digest(item[2], _revision(record)))


def signed_in(request):
    with _LOCK:
        return _session(request, _record())


def require_auth(request: Request):
    with _LOCK:
        record = _record()
        if _session(request, record):
            if request.method not in {"GET", "HEAD", "OPTIONS"} and not same_origin(request):
                raise HTTPException(403, "Fremder Ursprung abgewiesen.")
            return USERNAME
        # Keep explicit Basic headers for existing CLI/API integrations, but
        # never issue a challenge that triggers a browser dialog. Browser
        # navigation/fetch and expired cookies must use the session login.
        auth = request.headers.get("authorization", "")
        if (not request.cookies.get(COOKIE) and not request.headers.get("sec-fetch-mode")
                and not request.headers.get("origin") and auth.lower().startswith("basic ")):
            try:
                raw = base64.b64decode(auth[6:], validate=True).decode()
                user, password = raw.split(":", 1)
            except (ValueError, UnicodeError):
                raise HTTPException(401, "Anmeldung erforderlich.") from None
            _verify(request, record, user, password)
            return USERNAME
        raise HTTPException(401, "Anmeldung erforderlich.")


def login(request, response, form):
    if not same_origin(request):
        raise HTTPException(403, "Fremder Ursprung abgewiesen.")
    with _LOCK:
        record = _record()
        _verify(request, record, form.username, form.password.get_secret_value())
        previous = request.cookies.get(COOKIE, "")
        if previous:
            _SESSIONS.pop(_token_key(previous), None)
        _issue(response, record)


def logout(request, response):
    with _LOCK:
        _SESSIONS.pop(_token_key(request.cookies.get(COOKIE, "")), None)
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")


def _store(password):
    if not 16 <= len(password) <= 128:
        raise Problem("Neues Passwort: 16–128 Zeichen erforderlich.")
    salt = secrets.token_bytes(32)
    record = {"version": 1, "salt": salt.hex(), "digest": _hash(password, salt).hex(),
              "revision": secrets.token_hex(32)}
    Vault.replace(_path(), json.dumps(record).encode())
    Vault.replace(_path().parent / MARKER, b"1")
    _SESSIONS.clear()
    return record


def change(request, response, form):
    with _LOCK:
        record = _record()
        # Wrong current password gets a distinct status so the UI stays open.
        if not _session(request, record) or not same_origin(request):
            raise HTTPException(403, "Passwortänderung nur in einer angemeldeten Sitzung.")
        try:
            _verify(request, record, USERNAME, form.current_password.get_secret_value())
        except HTTPException as error:
            if error.status_code != 401:
                raise
            raise HTTPException(403, "Aktuelles Passwort falsch.") from None
        record = _store(form.new_password.get_secret_value())
        _issue(response, record)


def reset():
    """Root invokes this as the service user, without printing a password."""
    first = getpass("Neues Webpasswort (16–128 Zeichen): ")
    second = getpass("Wiederholen: ")
    if first != second:
        raise SystemExit("Passwörter stimmen nicht überein.")
    with _LOCK:
        _store(first)
    print("Webpasswort geändert. Alle bisherigen Sitzungen ungültig.")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["reset"]:
        raise SystemExit("Aufruf: python -m webui.web_auth reset")
    reset()
