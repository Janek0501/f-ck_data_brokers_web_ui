"""Optional alerts and domain checks. No outbound lookup of a person, URL or hash."""
from __future__ import annotations

import email
import email.policy
import hashlib
import http.client
import json
import re
from datetime import date
from email.utils import parseaddr
from html import unescape
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from pydantic import Field

from fuck_data_brokers import addresses, clock, inbound, storage
from . import cases, control


class Watch(control.Input):
    catalog: bool = False
    alerts: bool = False
    contacts: bool = False
    days: Literal[1, 7, 30] = 7
    domains: list[str] = Field(default_factory=list, max_length=100)


class Finding(control.Input):
    domain: str = Field(max_length=253)


class Resolve(control.Input):
    id: str
    resolved: bool


def domain(value):
    """Keep only public-looking DNS names. Never resolve a supplied name."""
    value = value.strip().casefold().removeprefix("www.")
    if not re.fullmatch(r"(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", value):
        raise control.Problem("Nur Domainnamen wie example.org eingeben, keine URLs, Namen oder E-Mail-Adressen.")
    return value


def public_catalog():
    # Fixed endpoint, HTTPS with certificate validation, no user parameters or redirects.
    conn = http.client.HTTPSConnection("haveibeenpwned.com", timeout=15)
    try:
        conn.request("GET", "/api/v3/breaches", headers={"User-Agent": "Privacy-Desk-Local-Monitor",
                                                      "Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        raw = response.read(12 * 1024 * 1024 + 1)
        if len(raw) > 12 * 1024 * 1024:
            raise ValueError
        rows = json.loads(raw)
        if not isinstance(rows, list) or not rows or len(rows) > 25000:
            raise ValueError
        return rows
    finally:
        conn.close()


def catalog_hits(domains):
    hits = []
    for item in public_catalog():
        if not isinstance(item, dict) or not isinstance(item.get("Name"), str) or "Domain" not in item:
            raise ValueError
        if type(item.get("IsVerified")) is not bool:
            raise ValueError
        if not item["Domain"] or item.get("IsVerified") is not True or item.get("IsFabricated") or item.get("IsSpamList"):
            continue
        name = item["Domain"].lower().removeprefix("www.")
        if name in domains:
            day = date.fromisoformat(item["BreachDate"]).isoformat()
            hits.append(("breach", name, item["Name"], day))
    return hits


def google_targets(message):
    """Extract destination domains from notification links. No HTML rendering or network access."""
    body = message.get_body(("html", "plain"))
    if not body:
        return []
    found = set()
    for url in re.findall(r'https://(?:www\.)?google\.com/url\?[^"\s<>]+', unescape(body.get_content()[:120000])):
        try:
            values = parse_qs(urlsplit(url).query, max_num_fields=50)
            dest = urlsplit((values.get("url") or values.get("q") or [""])[0])
            if dest.scheme in ("https", "http") and dest.hostname and not dest.username:
                found.add(domain(dest.hostname))
        except (ValueError, control.Problem):
            continue
        if len(found) == 20:
            break
    return sorted(found)


def aligned(message, expected):
    """Use only the first provider verdict and one From address."""
    addresses_ = message.get_all("From", [])
    if len(addresses_) != 1 or len(addresses_[0].addresses) != 1:
        return False
    top = str((message.get_all("Authentication-Results") or [""])[0]).strip().lower()
    return (top.startswith("mx.google.com;") and
            re.search(r"\bdmarc=pass\b[^;]*?\bheader\.from=" + re.escape(expected) + r"(?=[;\s]|$)", top))


def contact_hits(cfg, state):
    """An existing email can suggest a relevant contact. Never infer consent from it."""
    address, secret = control.credentials(cfg, state)
    eligible = {addresses.plain_domain(b["email"]) for key, b in state["brokers"].items()
                if b.get("email") and cases.usable(state, key)}
    # Replies to our own letters would be circular evidence.
    contacted = {addresses.plain_domain(state["brokers"][r["broker"]]["email"])
                 for r in state["requests"].values() if r.get("sent_at") and
                 state["brokers"].get(r["broker"], {}).get("email")}
    relevant = eligible - contacted - inbound.SHARED_MAIL - {addresses.plain_domain(address)}
    if not relevant:
        return []
    found = set()
    with control.imap() as box:
        box.login(address, secret)
        if box.select("INBOX", readonly=True)[0] != "OK":
            raise ValueError
        status, rows = box.uid("SEARCH", None, "SINCE", inbound.imap_day(clock.now() - 32 * clock.DAY))
        if status != "OK" or not rows or not isinstance(rows[0], bytes):
            raise ValueError
        ids = rows[0].split()[-500:]
        if not all(uid.isdigit() for uid in ids):
            raise ValueError
        for offset in range(0, len(ids), 40):
            batch = ids[offset:offset+40]
            query = "(BODY.PEEK[HEADER.FIELDS (FROM TO AUTHENTICATION-RESULTS)]<0.16384>)"
            status, data = box.uid("FETCH", b",".join(batch), query)
            headers = [part[1] for part in data or [] if isinstance(part, tuple) and len(part) >= 2]
            if status != "OK" or len(headers) != len(batch):
                raise ValueError
            for raw in headers:
                if not raw or len(raw) >= 16384:
                    raise ValueError
                msg = email.message_from_bytes(raw, policy=email.policy.default)
                sender = parseaddr(str(msg.get("From", "")))[1].lower()
                provider = addresses.plain_domain(sender) if "@" in sender else ""
                if provider not in relevant or not aligned(msg, provider):
                    continue
                if any(a.addr_spec.lower() == address.lower() for line in msg.get_all("To", []) for a in line.addresses):
                    found.add(provider)
    return [("contact", value, value, "") for value in sorted(found)]


def alert_hits(cfg, state):
    address, secret = control.credentials(cfg, state)
    hits = []
    with control.imap() as box:
        box.login(address, secret)
        if box.select("INBOX", readonly=True)[0] != "OK":
            raise ValueError
        # The query contains only provider addresses and a date. Never search by profile.
        since = inbound.imap_day(clock.now() - 32 * clock.DAY)
        for mailbox, provider, source in (("googlealerts-noreply", "google.com", "web"),
                                          ("noreply", "haveibeenpwned.com", "notice")):
            sender = mailbox + "@" + provider
            status, found = box.uid("SEARCH", None, "SINCE", since, "FROM", sender)
            if status != "OK" or not found or not isinstance(found[0], bytes):
                raise ValueError
            ids = found[0].split()
            if len(ids) > 150:
                raise ValueError  # Never silently describe incomplete coverage as a clean check.
            for uid in ids:
                query = "(BODY.PEEK[]<0.131072>)" if source == "web" else "(BODY.PEEK[HEADER.FIELDS (FROM AUTHENTICATION-RESULTS MESSAGE-ID DATE)])"
                status, data = box.uid("FETCH", uid, query)
                raw = next((p[1] for p in data or [] if isinstance(p, tuple) and len(p) > 1), b"")
                if status != "OK" or not raw:
                    raise ValueError
                msg = email.message_from_bytes(raw, policy=email.policy.default)
                if parseaddr(str(msg.get("From", "")))[1].lower() != sender or not aligned(msg, provider):
                    continue
                identity = str(msg["Message-ID"] or "").strip() or hashlib.sha256(raw).hexdigest()
                targets = google_targets(msg) if source == "web" else []
                for name in targets or [""]:
                    hits.append((source, name, identity, ""))
    return hits


def add(data, source, name, identity, day=""):
    uid = hashlib.sha256(json.dumps([source, name, identity]).encode()).hexdigest()[:32]
    items = data.setdefault("items", [])
    known = next((item for item in items if item["id"] == uid), None)
    if known:
        if source == "manual" and known.get("resolved"):
            known.update(resolved=False, at=clock.now())
            return 1
        return 0
    if len(items) >= 500:
        raise control.Problem("Fundliste voll. Bitte abgeschlossene Hinweise prüfen und bereinigen.")
    items.insert(0, {"id": uid, "source": source, "domain": name, "day": day,
                     "at": clock.now(), "resolved": False})
    return 1


def settings(state):
    return Watch.model_validate(state.get("monitor", {}).get("settings", {}))


def configure(form):
    form.domains = sorted({domain(n) for n in form.domains})
    with control.exclusive():
        state, cfg = storage.load(), control.load()
        if form.alerts or form.contacts:
            control.credentials(cfg, state)
        if form.catalog and not form.domains:
            raise control.Problem("Mindestens eine Domain für den lokalen Abgleich angeben.")
        data = state.setdefault("monitor", {})
        if settings(state) != form:
            data.update(settings=form.model_dump(), checks={})
        storage.save(state)
    return {"ok": True}


def run(manual=False):
    """Independent of mail scheduling. Never hold the write lock across external reads."""
    state, cfg = storage.load(), control.load()
    plan = settings(state)
    for source in ("catalog", "alerts", "contacts"):
        last = state.get("monitor", {}).get("checks", {}).get(source, {})
        if not getattr(plan, source) or (not manual and (last.get("next", 0) > clock.now() or
                not cfg["schedule"]["enabled"] or (storage.home() / "paused").exists())):
            continue
        try:
            if source == "catalog":
                hits = catalog_hits(set(plan.domains))
            elif source == "contacts":
                hits = contact_hits(cfg, state)
            else:
                hits = alert_hits(cfg, state)
        except Exception:
            hits = None  # Network, parser and credential errors never expose raw provider data.
        with control.exclusive():
            fresh, live = storage.load(), control.load()
            if (settings(fresh) != plan or cfg["mail"] != live["mail"] or state.get("profile") != fresh.get("profile") or
                    (not manual and (not live["schedule"]["enabled"] or (storage.home() / "paused").exists()))):
                return {"ok": True, "cancelled": True}
            data = fresh.setdefault("monitor", {})
            count = 0
            if hits is not None:
                for hit in hits:
                    try:
                        count += add(data, *hit)
                    except control.Problem:
                        hits = None
                        break
            now = clock.now()
            data.setdefault("checks", {})[source] = {"at": now, "ok": hits is not None, "new": count,
                "next": now + (plan.days * clock.DAY if hits is not None else 21600)}
            cases.log(fresh, "Datenschutz-Check", "Abgleich abgeschlossen" if hits is not None
                      else "Quelle nicht vollständig geprüft. Zugang, Speicher und Verbindung prüfen.", hits is not None)
            storage.save(fresh)
    return {"ok": True}


def view(state):
    data = state.get("monitor", {})
    return {"settings": settings(state).model_dump(), "checks": data.get("checks", {}),
            "items": data.get("items", []), "open": sum(not r["resolved"] for r in data.get("items", []))}


def record(form):
    with control.exclusive():
        state = storage.load()
        data = state.setdefault("monitor", {})
        if isinstance(form, Finding):
            name = domain(form.domain)
            add(data, "manual", name, name)
        else:
            row = next((r for r in data.get("items", []) if r["id"] == form.id), None)
            if not row:
                raise control.Problem("Hinweis nicht gefunden.")
            row["resolved"] = form.resolved
        storage.save(state)
    return {"ok": True}
