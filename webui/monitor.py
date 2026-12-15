"""Opt-in alerts and local catalog checks. Email range searches require separate consent."""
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

from pydantic import Field, SecretStr

from fuck_data_brokers import addresses, clock, inbound, storage
from . import cases, control, disclosures, personal

CATALOG_LIMIT = 12 * 1024 * 1024


class Watch(control.Input):
    catalog: bool = False
    alerts: bool = False
    contacts: bool = False
    days: Literal[1, 7, 30] = 7
    domains: list[str] = Field(default_factory=list, max_length=100)
    accounts: list[str] = Field(default_factory=list, max_length=disclosures.LIMIT + 1)


class WatchEdit(Watch):
    api_key: SecretStr | None = Field(default=None, max_length=128)
    forget_key: bool = False
    consent: bool = False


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


def public_catalog(stats=None):
    # Fixed endpoint, HTTPS with certificate validation, no user parameters or redirects.
    conn = http.client.HTTPSConnection("haveibeenpwned.com", timeout=15)
    try:
        conn.request("GET", "/api/v3/breaches", headers={"User-Agent": "Privacy-Desk-Local-Monitor",
                                                      "Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        raw = response.read(CATALOG_LIMIT + 1)
        if len(raw) > CATALOG_LIMIT:
            raise ValueError
        rows = json.loads(raw)
        if not isinstance(rows, list) or not rows or len(rows) > 25000:
            raise ValueError
        if stats is not None:
            stats.update(received_bytes=len(raw), entries=len(rows))
        return rows
    finally:
        conn.close()


def catalog_hits(domains, stats=None):
    hits = []
    for item in public_catalog(stats):
        if not isinstance(item, dict) or not isinstance(item.get("Name"), str) or "Domain" not in item:
            raise ValueError
        if type(item.get("IsVerified")) is not bool:
            raise ValueError
        if not item["Domain"] or item.get("IsVerified") is not True or item.get("IsFabricated") or item.get("IsSpamList"):
            continue
        name = item["Domain"].lower().removeprefix("www.")
        if name in domains:
            day = date.fromisoformat(item["BreachDate"]).isoformat()
            classes = item.get("DataClasses", [])
            if not isinstance(classes, list) or not item["Name"] or len(item["Name"]) > 160:
                raise ValueError
            fields = [v for v in classes if isinstance(v, str) and len(v) <= 75 and v.isprintable()][:24]
            title = item.get("Title") or item["Name"]
            if not isinstance(title, str) or not title.isprintable() or len(title) > 160:
                raise ValueError
            hits.append(("breach", name, item["Name"], day, {"service": title, "classes": fields}))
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
                query = "(BODY.PEEK[]<0.131072>)" if source == "web" else "(BODY.PEEK[HEADER.FIELDS (FROM TO AUTHENTICATION-RESULTS MESSAGE-ID DATE)])"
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
                    details = {}
                    if source == "notice":
                        recipients = {a.addr_spec.lower() for line in msg.get_all("To", []) for a in line.addresses}
                        match = recipients.intersection(disclosures.profile_addresses(state.get("profile")))
                        if len(match) == 1:
                            details["account"] = personal.account_id(match.pop())
                    hits.append((source, name, identity, "", details))
    return hits


def add(data, source, name, identity, day="", details=None):
    uid = hashlib.sha256(json.dumps([source, name, identity]).encode()).hexdigest()[:32]
    if source != "manual" and uid in data.get("reviewed", []):
        return 0
    items = data.setdefault("items", [])
    known = next((item for item in items if item["id"] == uid), None)
    if known:
        if source == "manual" and known.get("resolved"):
            known.update(resolved=False, at=clock.now())
            return 1
        if details:
            known.update(details)
        return 0
    if len(items) >= 500:
        raise control.Problem("Fundliste voll. Bitte abgeschlossene Hinweise prüfen und bereinigen.")
    items.insert(0, {"id": uid, "source": source, "domain": name, "day": day,
                     "at": clock.now(), "resolved": False, **(details or {})})
    return 1


def settings(state):
    return Watch.model_validate(state.get("monitor", {}).get("settings", {}))


def remove_unknown_accounts(state):
    """Prune on profile edit. Newly added addresses are never automatically opted in."""
    data = state.get("monitor", {})
    allowed = disclosures.profile_addresses(state.get("profile"))
    keep = {personal.account_id(a) for a in allowed}
    plan = settings(state)
    plan.accounts = [a for a in plan.accounts if a in allowed]
    data["settings"] = plan.model_dump()
    data.get("checks", {}).pop("accounts", None)
    data["items"] = [row for row in data.get("items", []) if not row.get("account") or row["account"] in keep]


def configure(form):
    form.domains = sorted({domain(n) for n in form.domains})
    form.accounts = list(dict.fromkeys(n.strip().lower() for n in form.accounts))
    plan = Watch.model_validate(form.model_dump(include=set(Watch.model_fields)))
    with control.exclusive():
        state, cfg = storage.load(), control.load()
        if form.alerts or form.contacts:
            control.credentials(cfg, state)
        if form.catalog and not form.domains:
            raise control.Problem("Mindestens eine Domain für den lokalen Abgleich angeben.")
        data = state.setdefault("monitor", {})
        before = settings(state)
        key = getattr(form, "api_key", None)
        value = key.get_secret_value().strip() if key else ""
        forget = getattr(form, "forget_key", False)
        if forget:
            if value or form.accounts:
                raise control.Problem("Vor dem Entfernen des Schlüssels alle Adressen abwählen.")
            data.pop("token", None)
        if value:
            data["token"] = personal.save_key(value)
        if form.accounts:
            if not set(form.accounts) <= set(disclosures.profile_addresses(state.get("profile"))):
                raise control.Problem(disclosures.INVALID)
            if not data.get("token"):
                raise control.Problem("Für den persönlichen Abgleich ist ein HIBP-Schlüssel mit K-Anonymität nötig.")
            if (value or set(form.accounts) - set(before.accounts)) and not getattr(form, "consent", False):
                raise control.Problem("Bitte den Abgleich eigener Adressen per Hash-Präfix bestätigen.")
        if plan != before or value or forget:
            checks = data.setdefault("checks", {})
            for source in SOURCES:
                if (before.days != plan.days or getattr(before, source) != getattr(plan, source)
                        or (source == "accounts" and (value or forget)) or
                        (source == "catalog" and before.domains != plan.domains)):
                    checks.pop(source, None)
            data["settings"] = plan.model_dump()
        storage.save(state)
    return {"ok": True}


def current(state, cfg, plan, manual):
    fresh, live = storage.load(), control.load()
    return (settings(fresh) == plan and cfg["mail"] == live["mail"] and state.get("profile") == fresh.get("profile")
            and state.get("monitor", {}).get("token") == fresh.get("monitor", {}).get("token")
            and (manual or (live["schedule"]["enabled"] and not (storage.home() / "paused").exists())))


def personal_hits(state, cfg, plan, manual, stats):
    if not set(plan.accounts) <= set(disclosures.profile_addresses(state.get("profile"))):
        raise personal.Unavailable("access")
    key = personal.key_for(state["monitor"])
    hits = []
    stats.update(accounts=[], received_bytes=0)
    for address in plan.accounts:
        if not current(state, cfg, plan, manual):
            raise personal.Unavailable("cancelled")
        try:
            result = personal.lookup(address, key)
        except personal.Unavailable as exc:
            stats.update(reason=exc.reason, retry_after=exc.after)
            break
        uid = personal.account_id(address)
        stats["accounts"].append({"account": uid, "matches": len(result.breaches)})
        stats["received_bytes"] += result.size
        for service in result.breaches:
            hits.append(("account", "", [uid, service], "", {"account": uid, "service": service}))
    return hits


SOURCES = ("catalog", "alerts", "contacts", "accounts")


def run(manual=False):
    """Serialise browser and timer checks without blocking consent changes or mail runs."""
    import fcntl
    with (storage.home() / "monitor.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise control.Problem("Ein Lauf ist aktiv oder die Dateisperre ist nicht verfügbar.") from None
        return _run(manual)


def _run(manual):
    """Independent of mail scheduling. Never hold the write lock across external reads."""
    state, cfg = storage.load(), control.load()
    plan = settings(state)
    for source in SOURCES:
        last = state.get("monitor", {}).get("checks", {}).get(source, {})
        if not getattr(plan, source) or (not manual and (last.get("next", 0) > clock.now() or
                not cfg["schedule"]["enabled"] or (storage.home() / "paused").exists())):
            continue
        if not current(state, cfg, plan, manual):
            return {"ok": True, "cancelled": True}
        if source == "accounts" and state.get("monitor", {}).get("retry_at", 0) > clock.now():
            if manual:
                raise control.Problem("HIBP-Limit erreicht. Bitte den nächsten Prüfzeitpunkt abwarten.")
            continue
        stats = {}
        try:
            if source == "catalog":
                hits = catalog_hits(set(plan.domains), stats)
            elif source == "contacts":
                hits = contact_hits(cfg, state)
            elif source == "accounts":
                hits = personal_hits(state, cfg, plan, manual, stats)
            else:
                hits = alert_hits(cfg, state)
        except personal.Unavailable as exc:
            stats.update(reason=exc.reason)
            hits = []
        except Exception:
            stats.update(reason="network")
            hits = []
        with control.exclusive():
            if not current(state, cfg, plan, manual):
                return {"ok": True, "cancelled": True}
            fresh = storage.load()
            data = fresh.setdefault("monitor", {})
            count = 0
            for hit in hits:
                try:
                    count += add(data, *hit)
                except control.Problem:
                    stats.update(reason="full")
                    break
            now = clock.now()
            ok = not stats.get("reason")
            retry = max(21600, stats.pop("retry_after", 0))
            if source == "accounts" and stats.get("reason") == "rate":
                data["retry_at"] = now + retry
            data.setdefault("checks", {})[source] = {"at": now, "ok": ok, "new": count, **stats,
                "next": now + (plan.days * clock.DAY if ok else retry)}
            cases.log(fresh, "Datenschutz-Check", "Abgleich abgeschlossen" if ok
                      else "Quelle nicht vollständig geprüft. Zugang, Speicher und Verbindung prüfen.", ok)
            storage.save(fresh)
    return {"ok": True}


def view(state):
    data = state.get("monitor", {})
    lookup = {personal.account_id(a): a for a in disclosures.profile_addresses(state.get("profile"))}

    def public(item):
        if "account" not in item:
            return dict(item)
        return {**item, "account": lookup.get(item["account"], "")}

    checks = dict(data.get("checks", {}))
    if "accounts" in checks:
        source = checks["accounts"]
        checks["accounts"] = {**source, "accounts": [public(r) for r in source.get("accounts", [])]}
    sizes = {}
    for filename in ("state.json", "state.bak", "desk.json"):
        try:
            sizes[filename] = (storage.home() / filename).stat().st_size
        except FileNotFoundError:
            sizes[filename] = 0
    return {"settings": settings(state).model_dump(), "checks": checks, "key_saved": bool(data.get("token")),
            "sizes": sizes, "catalog_limit": CATALOG_LIMIT, "max_findings": 500,
            "items": [public(r) for r in data.get("items", [])],
            "open": sum(not r["resolved"] for r in data.get("items", []))}


def prune():
    with control.exclusive():
        state = storage.load()
        data = state.setdefault("monitor", {})
        items = data.get("items", [])
        older = data.get("reviewed", [])
        data["reviewed"] = ([i["id"] for i in items if i["resolved"] and i["source"] != "manual"] + older)[:2000]
        data["items"] = [i for i in items if not i["resolved"]]
        storage.save(state)
    return {"ok": True}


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
