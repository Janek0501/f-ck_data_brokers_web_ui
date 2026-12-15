"""Inbox triage and one-message delivery. A draft in the CLI queue is never authorization."""
from __future__ import annotations

import calendar
import hashlib
import json
import os
import re
import smtplib
from copy import deepcopy
from datetime import datetime, timedelta
from email.utils import formatdate, make_msgid
from functools import lru_cache
from zoneinfo import ZoneInfo

from fuck_data_brokers import (addresses, clock, inbound, outbound, person, records, registry,
                                replies, storage, templates, tracker)

from . import control, local_ai
from .control import Problem


def log(state, action, summary, ok=True, ref=""):
    history = state.setdefault("activity", [])
    history.insert(0, {"at": clock.now(), "action": action, "summary": summary, "ok": ok, "ref": ref})
    del history[300:]


def persist(state):
    storage.save(state)
    with (storage.home() / "state.json").open("rb") as file:
        os.fsync(file.fileno())
    control.sync_directory()


def due_date(stamp, zone, months=1):
    """Estimated response date from sending, at end of day. Receipt may differ."""
    start = datetime.fromtimestamp(stamp, ZoneInfo(zone))
    year, m = divmod(start.month - 1 + months, 12)
    year += start.year
    end = start.replace(year=year, month=m + 1, day=min(start.day, calendar.monthrange(year, m + 1)[1]),
                        hour=23, minute=59, second=59, microsecond=0)
    while end.weekday() >= 5:
        end += timedelta(days=1)
    return int(end.timestamp())


def adjust_due(r, plan):
    if r.get("sent_at") and r["law"] == "gdpr" and not r.get("calendar_due"):
        r["due_at"] = due_date(r["sent_at"], plan["timezone"])
        r["calendar_due"] = True


def overdue(r):
    return bool(r["state"] in ("sent", "acknowledged", "answered") and r.get("due_at")
                and r["due_at"] < clock.now())


def attention(r):
    return bool(r.get("pending") or r.get("review") or r["state"] in ("form", "id_wall", "refused", "bounced")
                or (r["state"] == "draft" and (r.get("via") == "form" or not r.get("standard")))
                or (overdue(r) and r.get("reminded") and clock.now() > r["reminded"] + 14 * clock.DAY))


def suggestion(r):
    """Short, deliberately neutral options for human review, never a queue item."""
    if r["law"] != "gdpr" or not r.get("sent_at") or r["state"] in replies.SETTLED:
        return ""
    options = {
        "wants_id": "Please explain the reasonable doubts about my identity and which additional information "
                    "is necessary under Article 12(6) GDPR. Can you verify me via this existing channel "
                    "or offer a less intrusive alternative to an identity document?",
        "wants_details": "Please explain which additional detail is strictly necessary to process my request "
                         "and whether you can match the information already provided (Article 5(1)(c) GDPR).",
        "refused": "Please explain the specific reasons for not acting on my request, including any applicable "
                   "exception, and the complaint and judicial remedies available under Article 12(4) GDPR.",
        "use_form": "Please let me know whether you can process my request through this existing channel. "
                    "If a form is necessary, please explain why and identify the minimum required fields.",
        "extension": "Please clarify the reason for the extension and the expected response date "
                     "in light of Article 12(3) GDPR.",
        "unclear": "Please clarify which parts of my request have been addressed and which are still pending.",
    }
    text = options.get(r.get("category"))
    if not text and overdue(r):
        text = "Could you please confirm receipt and let me know the current status of my request?"
    if not text:
        return ""
    return "Dear privacy team,\n\nRegarding " + r["ref"] + ",\n" + text + "\n\nThank you."


def categorize(text, learned):
    # Risk indicators take precedence over a greeting or receipt confirmation.
    for pattern, kind in [
        (r"personalausweis|ausweiskopie|identit[äa]tsnachweis|reisepass|\bpassport\b|photo id|identity document", "wants_id"),
        (r"geburtsdatum|anschrift|date of birth|further personal|weitere (angaben|daten)", "wants_details"),
        (r"captcha|webform|formular|online portal", "use_form"),
        (r"fristverlänger|monate länger|extend (the |our )?(time|deadline)|extension", "extension"),
        (r"ablehn|abgelehnt|nicht löschen|verweigern|declin(e|ed)|cannot delete", "refused"),
        (r"klicken|bestätigungslink|click (here|the link)", "click_link"),
    ]:
        if re.search(pattern, text, re.I):
            return kind
    if re.search(r"\b(wir haben (ihre|deine) (personenbezogenen )?daten gelöscht|ihre daten wurden gelöscht)\b", text, re.I):
        return "done"
    if re.search(r"\b(wir haben ihre anfrage erhalten|eingang ihrer anfrage)\b", text, re.I):
        return "received"
    return replies.classify(text, learned)


def record(state, item):
    ref = item["ref"]
    r = state["requests"][ref]
    text = item.get("text", "")
    kind = item["kind"]
    if text:
        text = replies.without_our_words(text, replies.our_letters(state, r))
        kind = categorize(text, state.get("learned", ())) if len(text) <= 12000 else "unclear"
        if len(set(re.findall(r"req-[0-9a-f]{8}", text.lower())) - {ref}):
            kind = "unclear"
        number = replies.their_ref(text, text)
        if number:
            r.setdefault("their_ref", number)
    excerpt = local_ai.redact(text, state["profile"]) if text else ""
    r.update(category=kind, excerpt=excerpt)
    r.pop("ai_result", None)
    r.pop("ai_retry", None)
    if r.get("pending") or r.get("review") or (r["state"] in replies.SETTLED and kind != r["state"]):
        r["review"] = True
    elif kind in replies.SETTLED:
        records.clear_mail(state, lambda m: m["ref"] == ref, sent=False)
        r.update(state=kind, review=False)
        r.pop("draft_reply", None)
    elif kind == "received" and r["state"] in ("sent", "acknowledged"):
        r["state"] = "acknowledged"
    else:
        r["review"] = True
    records.log(r, "Antwort erfasst (" + kind + ").")
    inbox = state.setdefault("inbox", [])
    inbox.insert(0, {"ref": ref, "kind": kind, "at": clock.now(), "excerpt": excerpt})
    del inbox[500:]
    return kind


def poll(cfg, state):
    _, value = control.credentials(cfg, state)
    # Keep seen IDs and matched replies in the same commit, even on reconnect.
    copy = deepcopy(state)
    missing = []
    items = inbound.inbox(copy, password=value, missing=missing, gmail=control.imap)
    if missing:
        raise Problem("Gmail-Posteingang nicht erreichbar.")
    for item in items:
        record(copy, item)
    state.update(copy)
    return len(items)


def first_count(state, plan):
    now = datetime.fromtimestamp(clock.now(), ZoneInfo(plan["timezone"]))
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    used = 0
    for r in state["requests"].values():
        pending = r.get("pending", {})
        if r.get("sent_at", 0) >= monday.timestamp() or (pending.get("label") == "request" and not r.get("sent_at")):
            used += 1
    return used


@lru_cache(maxsize=1)
def bundled():
    return registry.usable(json.loads(registry.BUNDLED_LIST.read_text(encoding="utf-8"))["brokers"])


def usable(state, key):
    b = state["brokers"][key]
    address = b.get("email", "")
    return (key not in state.get("skip", []) and not key.startswith(("app-", "me-")) and
            not b.get("same_as") and not b.get("unseen") and tracker.business_ok(state, b, "") and
            state["profile"]["place"] in b.get("only", ["eu"]) and address and
            address == bundled().get(key, {}).get("email") and address == addresses.clean_email(address)
            and addresses.plain_domain(address) not in inbound.SHARED_MAIL
            and address not in {e.lower() for e in person.own_emails(state["profile"])})


def prepare(cfg, state):
    plan = cfg["schedule"]
    profile = person.need_profile(state)
    room = max(0, plan["weekly_limit"] - first_count(state, plan))
    waiting = sum(1 for r in state["requests"].values() if eligible(state, r, "request"))
    limit = max(0, room - waiting)
    if not limit:
        return 0
    if profile["place"] != "eu" or profile.get("alias_domain") or not plan["send_automatically"]:
        existing = sum(r["state"] == "draft" and not r.get("via") for r in state["requests"].values())
        return len(tracker.prepare(state, max(0, room - existing)))
    # Never recycle a previous reference or contact two companies at one mailbox.
    asked = {r["broker"] for r in state["requests"].values()}
    asked |= {state["brokers"].get(key, {}).get("same_as") for key in asked}
    taken = {state["brokers"].get(key, {}).get("email") for key in asked}
    candidates = []
    for key, broker in sorted(state["brokers"].items(), key=lambda pair: pair[1]["name"].lower()):
        if key in asked or not usable(state, key) or broker["email"] in taken:
            continue
        candidates.append(key)
        taken.add(broker["email"])
        if len(candidates) == limit:
            break
    subset = dict(state, skip=list(set(state["brokers"]) - set(candidates)))
    made = tracker.prepare(subset, len(candidates))
    for r in made:
        r["standard"] = state["brokers"][r["broker"]]["email"]
        r["owner"] = profile["email"].lower()
    return len(made)


def eligible(state, r, label):
    profile = state["profile"]
    if (r.get("pending") or r.get("review") or r.get("draft_reply") or r.get("via") == "form"
            or not r.get("standard") or profile["place"] != "eu" or profile.get("alias_domain")
            or r["law"] != "gdpr" or r.get("owner") != profile["email"].lower()
            or not usable(state, r["broker"]) or state["brokers"][r["broker"]]["email"] != r["standard"]
            or r.get("answers") or any(m["ref"] == r["ref"] for m in state.get("mail", []))):
        return False
    if label == "request":
        expected = templates.first_letter(profile, state["brokers"][r["broker"]], r["law"], r["ref"])
        return r["state"] == "draft" and not r.get("sent_at") and expected == (r["subject"], r["body"])
    return (label == "reminder" and r["state"] in ("sent", "acknowledged") and not r.get("reminded")
            and r.get("category", "received") == "received" and overdue(r)
            and r["subject"] == templates.first_letter(profile, state["brokers"][r["broker"]], r["law"], r["ref"])[0])


def revision(state, r):
    raw = json.dumps([r, state["profile"], state["brokers"][r["broker"]].get("email"),
                      [m for m in state.get("mail", []) if m["ref"] == r["ref"]]], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def finish(state, r, plan):
    item = r.pop("pending")
    label = item["label"]
    r["sent_ids"] = (r.get("sent_ids") or [])[-9:] + [item["id"]]
    if label == "request":
        tracker.mark_sent(state, [r["ref"]])
        r["sent_at"] = item["at"]
        adjust_due(r, plan)
    elif label == "reminder":
        r["reminded"] = item["at"]
    else:
        records.clear_mail(state, lambda m: m["ref"] == r["ref"], sent=False)
        r.update(state="answered", review=False, standard="")
        r.pop("draft_reply", None)
        r.pop("ai_result", None)
    r["last_delivery"] = item["at"]
    records.log(r, "Versand bestätigt (" + label + ").")
    log(state, "Versand", {"request": "Erstanfrage", "reminder": "Erinnerung", "reply": "Freigegebene Antwort"}[label],
        ref=r["ref"])
    persist(state)


def deliver(server, cfg, state, r, label, body=None):
    """Persist the in-flight marker BEFORE SMTP DATA. Never retry an ambiguous handoff."""
    plan = cfg["schedule"]
    broker = state["brokers"][r["broker"]]
    address = broker.get("email", "")
    sender = cfg["mail"]["address"]
    if (r.get("pending") or not address or address != addresses.clean_email(address) or
            not addresses.plain_domain(address) or broker.get("unseen") or r["broker"] in state.get("skip", [])
            or r.get("owner", sender) != sender or r["state"] in replies.SETTLED or records.form_waiting(r)):
        raise Problem("Empfänger oder Status ungeeignet. Bitte den Vorgang manuell prüfen.")
    if label == "request" and (r["state"] != "draft" or r.get("sent_at")):
        raise Problem("Diese Anfrage wurde bereits verschickt.")
    if label == "request" and first_count(state, plan) >= plan["weekly_limit"]:
        raise Problem("Wochenlimit erreicht.")
    subject = r["subject"]
    if label == "reminder":
        subject, body = templates.reminder_letter(state["profile"], broker, r["law"], r)
    if label == "reply":
        subject = "Re: " + subject
    message = outbound.make_email({"email": sender}, address, subject, body or r["body"])
    message["Date"] = formatdate()
    message["Message-ID"] = make_msgid(domain=sender.split("@")[1])
    r["pending"] = {"label": label, "at": clock.now(), "id": str(message["Message-ID"])}
    persist(state)
    try:
        refused = server.send_message(message, from_addr=sender, to_addrs=[address])
        if refused:
            raise smtplib.SMTPRecipientsRefused(refused)
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError) as exc:
        # A definite negative result is safe to retry unless the address is invalid.
        r.pop("pending")
        if isinstance(exc, smtplib.SMTPRecipientsRefused) and not outbound.limited(exc):
            r.update(review=True, category="bounced")
            log(state, "Versand", "Empfänger abgelehnt", False, r["ref"])
            persist(state)
            return False
        persist(state)
        raise Problem("SMTP hat die Nachricht abgelehnt. Später erneut prüfen.") from None
    except Exception:
        raise Problem("Versandstatus unklar. Gesendet-Ordner prüfen und den Fall manuell klären.") from None
    finish(state, r, plan)
    return True


def dispatch(cfg, state, label, limit=20):
    plan = cfg["schedule"]
    if not plan["enabled"] or not plan["send_automatically"] or (label == "reminder" and not plan["reminders"]):
        return 0
    items = [r for r in state["requests"].values() if eligible(state, r, label)]
    if label == "request":
        limit = min(limit, max(0, plan["weekly_limit"] - first_count(state, plan)))
    if not items or not limit:
        return 0
    sent = 0
    with control.smtp(*control.credentials(cfg, state)) as server:
        for r in items[:limit]:
            if (storage.home() / "paused").exists():
                break
            if deliver(server, cfg, state, r, label):
                sent += 1
    return sent
