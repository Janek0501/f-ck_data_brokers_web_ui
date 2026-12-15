"""Opt-in HIBP email-range checks. Never send an email address or a complete digest."""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import re
from dataclasses import dataclass

from . import control

HOST = "haveibeenpwned.com"
LIMIT = 2 * 1024 * 1024


class Unavailable(Exception):
    """Fixed internal reason codes only. No raw URLs, provider responses or keys."""

    def __init__(self, reason, after=0):
        self.reason, self.after = reason, after
        super().__init__(reason)


@dataclass
class Result:
    breaches: list[str]
    size: int


def save_key(value):
    if not re.fullmatch(r"[a-fA-F0-9]{32}", value):
        raise control.Problem("Ungültiger HIBP-API-Schlüssel. Bitte den Schlüssel im HIBP-Konto prüfen.")
    return control.cipher(True).encrypt(value.encode("ascii")).decode("ascii")


def key_for(data):
    try:
        return control.cipher().decrypt(data["token"].encode("ascii")).decode("ascii")
    except Exception:
        raise Unavailable("access") from None


def account_id(address):
    # Local-only identifier. Changing the order of profile fields never relabels past results.
    return hashlib.sha256(address.strip().lower().encode()).hexdigest()[:32]


def lookup(address, key):
    # SHA-1 is required by HIBP's email range protocol. It is not used for secret storage.
    digest = hashlib.sha1(address.strip().lower().encode("utf-8"), usedforsecurity=False).hexdigest().upper()
    conn = http.client.HTTPSConnection(HOST, timeout=12)
    try:
        conn.request("GET", "/api/v3/breachedAccount/range/" + digest[:6],
                     headers={"User-Agent": "Privacy-Desk-Local-Monitor", "Accept": "application/json",
                              "hibp-api-key": key})
        response = conn.getresponse()
        if response.status == 404:
            return Result([], 0)
        if response.status in (401, 403):
            raise Unavailable("access")
        if response.status == 429:
            wait = str(response.getheader("Retry-After", ""))
            raise Unavailable("rate", int(wait) if re.fullmatch(r"\d{1,8}", wait) else 0)
        if response.status != 200:
            raise Unavailable("network")
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise Unavailable("format")
        size = len(raw)
        rows = json.loads(raw)
        del raw
        if not isinstance(rows, list) or not rows or len(rows) > 20000:
            raise Unavailable("format")
        # No persistence, logging or processing of other accounts' breach lists.
        for row in rows:
            suffix = row.get("hashSuffix") if isinstance(row, dict) else None
            if not isinstance(suffix, str) or not re.fullmatch(r"[0-9a-fA-F]{34}", suffix):
                raise Unavailable("format")
            if not hmac.compare_digest(suffix.upper(), digest[6:]):
                continue
            names = row.get("websites")
            if not isinstance(names, list) or any(
                    not isinstance(n, str) or not 1 <= len(n) <= 160 or not n.isprintable() for n in names):
                raise Unavailable("format")
            return Result(sorted(set(names)), size)
        return Result([], size)
    except Unavailable:
        raise
    except Exception:
        raise Unavailable("network") from None
    finally:
        conn.close()
