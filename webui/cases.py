"""Inbox triage and one-message delivery. A draft in the CLI queue is never authorization."""
from __future__ import annotations

import calendar
import hashlib
import json
import os
import re
import secrets
import smtplib
import unicodedata
from copy import deepcopy
from datetime import date, datetime, timedelta
from email.utils import formatdate
from functools import lru_cache
from zoneinfo import ZoneInfo

from fuck_data_brokers import (addresses, clock, inbound, mailtext, outbound, person, records, registry,
                                replies, storage, templates, tracker)

from . import control, disclosures, local_ai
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


def require_id(r):
    r.update(state="acknowledged" if r.get("sent_at") else "id_wall",
             review=True, category="wants_id", standard="")
    r.pop("ai_result", None)
    records.log(r, "Ausweis im Formular verlangt")


def form_ready(state, r):
    # A reply may suggest a form, but can never supply the destination.
    if records.form_waiting(r):
        return not held(state, r)
    if (r.get("category") != "use_form" or not r.get("review") or not r.get("sent_at")
            or r.get("pending") or r.get("draft_reply") or r.get("followup")
            or r["state"] not in ("sent", "acknowledged", "answered") or r["law"] != "gdpr"
            or any(m["ref"] == r["ref"] for m in state.get("mail", []))):
        return False
    url = addresses.form_url(bundled().get(r["broker"], {}))
    return bool(market_ok(state, r["broker"], form=True) and url and url.startswith("https://") and url == addresses.form_url(state["brokers"][r["broker"]]))


def attention(r):
    if r["state"] == "cancelled":
        return False
    return bool(r.get("pending") or r.get("review") or r["state"] in ("form", "id_wall", "refused", "bounced")
                or (r["state"] == "draft" and (r.get("via") == "form" or not r.get("standard")))
                or (overdue(r) and r.get("reminded") and clock.now() > r["reminded"] + 14 * clock.DAY))


def suggestion(r, language="en"):
    """Short, deliberately neutral options for human review, never a queue item."""
    if r["law"] == "gdpr" and r["state"] == "id_wall" and not r.get("sent_at"):
        if language == "de":
            return ("Guten Tag,\n\nIhr Formular verlangt ein Ausweisdokument. Welche weniger eingreifende "
                    "Möglichkeit bieten Sie an, um meine Identität zu bestätigen und meinen Datenschutzantrag "
                    "ohne Ausweiskopie einzureichen?\n\nVielen Dank.\n" + r["ref"])
        return ("Dear privacy team,\n\nYour form requires an identity document. What less intrusive "
                "way can you offer to verify my identity and submit my privacy request without a copy "
                "of my ID?\n\nThank you.\n" + r["ref"])
    if r["law"] != "gdpr" or not r.get("sent_at") or r["state"] in replies.SETTLED:
        return ""
    options = {
        "retention": "Please specify the legal basis, categories retained, retention period and the uses restricted "
                     "during that period. Please erase any records that are no longer required.",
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
    if language == "de":
        choices = {
            "retention": "Welche Rechtsgrundlage, Datenarten und Fristen gelten für die Aufbewahrung? Welche Nutzungen sind gesperrt? Bitte löschen Sie alle nicht mehr erforderlichen Daten.",
            "wants_id": "Welche begründeten Zweifel an meiner Identität bestehen nach Art. 12 Abs. 6 DSGVO? Bitte prüfen Sie eine Bestätigung über diesen Kontaktweg ohne Ausweiskopie.",
            "wants_details": "Welche Angaben benötigen Sie zwingend? Können Sie die Anfrage anhand der vorhandenen Informationen zuordnen?",
            "refused": "Bitte nennen Sie die konkreten Gründe für Ihre Entscheidung und die Beschwerdemöglichkeiten und Rechtsbehelfe gemäß Art. 12 Abs. 4 DSGVO.",
            "use_form": "Bitte bearbeiten Sie mein Anliegen über diesen Kontaktweg. Falls ein Formular nötig ist, erläutern Sie bitte den Grund und die erforderlichen Felder.",
            "extension": "Bitte nennen Sie den Grund für die Verlängerung und das erwartete Antwortdatum gemäß Art. 12 Abs. 3 DSGVO.",
            "unclear": "Welche Teile meines Antrags sind erledigt, welche sind noch offen?",
        }
        note = choices.get(r.get("category")) or ("Bitte bestätigen Sie den Eingang und den Stand der Bearbeitung." if overdue(r) else "")
        return "Guten Tag,\n\nzu meiner Anfrage " + r["ref"] + " · " + note + "\n\nVielen Dank." if note else ""
    text = options.get(r.get("category"))
    if not text and overdue(r):
        text = "Could you please confirm receipt and let me know the current status of my request?"
    if not text:
        return ""
    return "Dear privacy team,\n\nRegarding " + r["ref"] + ",\n" + text + "\n\nThank you."


def categorize(text, learned):
    # Risk indicators take precedence over a greeting or receipt confirmation.
    for pattern, kind in [
        (r"aufbewahrungs(?:pflicht|frist|zeit|dauer)|gesetzlich.{0,50}aufbewahr|statutory retention|legal retention|retention (?:period|requirement|obligation)|required (?:by law )?to retain", "retention"),
        (r"not (?:yet )?(?:been )?(?:removed|deleted|erased)|no deletion|never deleted|nicht (?:vollständig )?gelöscht|nicht entfernt|teilweise gelöscht|partially deleted|unable to (?:delete|remove)", "unclear"),
        (r"personalausweis|ausweiskopie|identit[äa]tsnachweis|reisepass|\bpassport\b|photo id|identity document", "wants_id"),
        (r"geburtsdatum|anschrift|date of birth|further personal|weitere (angaben|daten)", "wants_details"),
        (r"captcha|web[ -]?form|online[ -]+form|formular|online portal|(?:submit|complete|fill out|use).{0,80}(?:privacy|request|opt[- ]?out) form", "use_form"),
        (r"fristverlänger|monate länger|extend (the |our )?(time|deadline)|extension", "extension"),
        (r"ablehn|abgelehnt|nicht löschen|verweigern|declin(e|ed)|cannot delete", "refused"),
        (r"klicken|bestätigungslink|click (here|the link)|one more step is required|confirm (?:your|the) (?:e-?mail|request)|verify your e-?mail", "click_link"),
    ]:
        if re.search(pattern, text, re.I):
            return kind
    if re.search(r"\b(but|except|unless|however|excluding|retain(?:ed|ing)?|außer|jedoch|aber|ausgenommen|behalten|weiterhin|teilweise|nicht vollständig)\b", text, re.I):
        return "unclear"
    if re.search(r"\b(wir haben (ihre|deine) (personenbezogenen )?daten gelöscht|ihre daten wurden gelöscht)\b", text, re.I):
        return "done"
    if re.search(r"\b(wir haben keine daten (zu|über) (sie|ihnen)|kein eintrag (zu ihnen )?gefunden)\b", text, re.I):
        return "no_record"
    if re.search(r"\b(wir haben ihre anfrage erhalten|eingang ihrer anfrage)\b", text, re.I):
        return "received"
    if re.search(r"\brequest (?:logged successfully|successfully (?:submitted|logged)|has been (?:successfully )?(?:submitted|logged))\b", text, re.I):
        return "received"
    kind = replies.classify(text, learned)
    if kind in replies.SETTLED and kind != replies.classify(text, ()):
        return "unclear"
    return kind


def record(state, item):
    ref = item["ref"]
    r = state["requests"][ref]
    if r["state"] == "cancelled":
        return "cancelled"
    text = item.get("text", "")
    display = text
    kind = item["kind"]
    prior_kind = r.get("category")
    source_key = str(item.get("source_key") or "")
    if not re.fullmatch(r"[a-f0-9]{64}", source_key):
        source_key = ""
    number = ""
    if text:
        original_text = text
        text = replies.without_our_words(text, replies.our_letters(state, r))
        # Keep readable paragraphs where the quote filter removed nothing.
        if text == " ".join(original_text.lower().replace("’", "'").split()):
            display = item.get("body", original_text)
        else:
            display = text
        kind = categorize(text, state.get("learned", ())) if len(text) <= 12000 else "unclear"
        if len(set(re.findall(r"req-[0-9a-f]{8}", text.lower())) - {ref}):
            kind = "unclear"
        number = replies.their_ref(original_text, text)
    if item.get("candidate_kind"):
        # Classification was made before masking. Never close an account from
        # an excerpt merely because the owner associated it with a case.
        kind = item["candidate_kind"]
        if kind in replies.SETTLED:
            kind = "unclear"
        number = item.get("external_id") or ""
    if number:
        r.setdefault("their_ref", number)
        identifiers = {}
        for value in [r["their_ref"], *r.get("their_refs", []), number]:
            identifiers.setdefault(value.casefold(), value)
        r["their_refs"] = list(identifiers.values())[-20:]
    # Only the encrypted desk state keeps this display text. The masked
    # excerpt below remains the sole mail-content input to the AI.
    local_text = mailtext.display_text(item.get("local_text", item.get("body", display)))
    local_subject = mailtext.display_text(item.get("local_subject", item.get("subject", "")), 300)
    if not local_text:
        source_key = ""  # a blank history row is not a recorded message
    document = item.get("document")
    if document:
        # Files may contain a data copy. Never treat attachment content as proof of deletion.
        kind = "document"
        r["documents"] = {"count": document["count"], "status": document["status"]}
        text += "\n" + document.get("text", "")
        display += "\n" + document.get("text", "")
    if text:
        mentions = [k for k, b in bundled().items() if k != r["broker"] and k in state["brokers"]
                    and market_ok(state, k) and len(b["name"]) >= 8 and
                    re.search(r"(?<!\w)" + re.escape(b["name"]) + r"(?!\w)", text, re.I)]
        if mentions:
            r["mentioned"] = sorted(set(r.get("mentioned", [])) | set(mentions))[:30]
    excerpt = local_ai.redact(display, state["profile"]) if display else ""
    if item.get("candidate_kind") == "received" and prior_kind in ("unconfirmed", "stranger") and not (r.get("pending") or r.get("draft_reply") or r.get("supplement")):
        r["review"] = False
    if kind == "received" and r.get("review") and prior_kind in ("click_link", "wants_id", "wants_details", "document", "retention", "use_form"):
        if r.get("pending"):
            r["pending"]["new_reply"] = True
        else:
            r.pop("draft_reply", None)
            r.pop("supplement", None)
            records.clear_mail(state, lambda m: m["ref"] == ref, sent=False)
        r.pop("ai_result", None)
        r.pop("ai_retry", None)
        r.pop("ai_attempts", None)
        records.log(r, "Weitere Eingangsbestätigung erfasst; offene Prüfung bleibt erhalten.")
        inbox = state.setdefault("inbox", [])
        inbox.insert(0, {"ref": ref, "kind": kind, "at": clock.now(), "excerpt": excerpt, "local_text": local_text, "local_subject": local_subject, "source_key": source_key})
        del inbox[500:]
        return kind
    if r.get("pending"):
        # A later message must survive the user's decision about an earlier SMTP handoff.
        r["pending"]["new_reply"] = True
    elif text or item["kind"] == "manual":
        if r.pop("supplement", None) or r.pop("draft_reply", None):
            r["review"] = True
        r.pop("draft_reply", None)
        records.clear_mail(state, lambda m: m["ref"] == ref, sent=False)
    r.update(category=kind, excerpt=excerpt, local_text=local_text, reply_subject=local_subject, source_key=source_key)
    r.pop("ai_result", None)
    r.pop("ai_retry", None)
    r.pop("ai_attempts", None)
    if r.get("pending") or r.get("review") or (r["state"] in replies.SETTLED and kind != r["state"]):
        r["review"] = True
        if r["state"] in replies.SETTLED and not r.get("followup"):
            r.pop("verified_at", None)
            r["disputed"] = True
    elif kind in replies.SETTLED and r["state"] not in replies.SETTLED:
        records.clear_mail(state, lambda m: m["ref"] == ref, sent=False)
        r.update(state=kind, review=False, closed_at=clock.now(), evidence="manual" if item["kind"] == "manual" else "mail")
        r.pop("draft_reply", None)
    elif kind in replies.SETTLED and kind == r["state"]:
        pass  # A repeat confirmation must not reset a verification or the original date.
    elif kind == "received" and r["state"] in ("sent", "acknowledged"):
        r["state"] = "acknowledged"
        r.setdefault("acknowledged_at", clock.now())
    else:
        r["review"] = True
    records.log(r, "Antwort erfasst (" + kind + ").")
    inbox = state.setdefault("inbox", [])
    inbox.insert(0, {"ref": ref, "kind": kind, "at": clock.now(), "excerpt": excerpt, "local_text": local_text, "local_subject": local_subject, "source_key": source_key})
    del inbox[500:]
    return kind


def poll(cfg, state):
    _, value = control.credentials(cfg, state)
    # Keep seen IDs and matched replies in the same commit, even on reconnect.
    if any(r.get("pending") for r in state["requests"].values()):
        try:
            found = inbound.sent_handoffs(state, value, control.imap)
        except Exception:
            # Absence / unavailable search is never a negative delivery confirmation.
            found = []
        for ref in found:
            finish(state, state["requests"][ref], cfg["schedule"])
    copy = deepcopy(state)
    missing = []
    items = inbound.inbox(copy, password=value, missing=missing, gmail=control.imap)
    if missing:
        raise Problem("Gmail-Posteingang nicht erreichbar.")
    for item in items:
        if item["kind"] == "candidate":
            store_candidate(copy, item)
        else:
            record(copy, item)
    state.update(copy)
    return len(items)


def store_candidate(state, item):
    queued = state.setdefault("unmatched_mail", [])
    previous = next((entry for entry in queued if entry["id"] == item["id"]), None)
    if item.get("refresh"):
        if (previous is None or previous.get("text_version") == mailtext.VERSION
                or item["domain"] != previous["domain"]):
            return
    elif previous is not None:
        return
    text = item.get("text", "")
    body = item.get("body", text)
    local_text = mailtext.display_text(body)
    refs = [ref for ref in item.get("candidates", []) if ref in state["requests"]][:100]
    suggested = item.get("suggested_ref") if item.get("suggested_ref") in refs else ""
    if not item.get("refresh"):
        rows = state.get("inbox", [])
        if any(row.get("source_key") == item["id"] and row.get("local_text") for row in rows):
            return
        if any(r.get("source_key") == item["id"] and r.get("local_text") for r in state["requests"].values()):
            return
        # Older records lack a message identity. Only deduplicate a recovered
        # reply if the exact readable body is already present for its unique
        # suggested case. A blank, CSS-only or merely masked history cannot
        # establish that the reply was shown.
        if item.get("recovered") and local_text and suggested:
            visible = [row for row in rows if row["ref"] == suggested and not row.get("source_key")
                       and row.get("local_text") == local_text]
            if visible:
                if len(visible) == 1:  # only enrich an unambiguous old history row
                    visible[0].update(source_key=item["id"], local_subject=mailtext.display_text(item.get("subject", ""), 300))
                return
            r = state["requests"][suggested]
            if not r.get("source_key") and r.get("local_text") == local_text:
                return
    analysis_text = text
    ai_text = body
    # When a quote identifies our original letter, don't classify that letter
    # as a new demand or give it back to the model as the broker's reply.
    quote_ref = suggested or (refs[0] if len(refs) == 1 else "")
    if quote_ref:
        letters = replies.our_letters(state, state["requests"][quote_ref])
        analysis_text = replies.without_our_words(text, letters)
        filtered = replies.without_our_words(body, letters)
        if filtered != " ".join(body.lower().replace("’", "'").split()):
            ai_text = filtered
    kind = "unreadable" if item.get("unreadable") else "document" if item.get("attachments") else categorize(analysis_text, ())
    if kind in replies.SETTLED:
        kind = "unclear"
    identifier = item.get("external_id") or ""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{3,40}", identifier):
        identifier = ""
    # The visible text and subject stay in encrypted local state, never in
    # an AI request. Do not retain HTML, attachment data or verification URLs.
    entry = {"id": item["id"], "at": previous["at"] if previous else item["at"], "domain": item["domain"],
                   "text_version": mailtext.VERSION,
                   "local_text": local_text,
                   "local_subject": mailtext.display_text(item.get("subject", ""), 300),
                   "subject": local_ai.redact(item.get("subject", ""), state["profile"])[:250],
                   "external_id": identifier, "kind": kind, "authenticated": bool(item["authenticated"]),
                   "excerpt": local_ai.redact(ai_text, state["profile"]), "attachments": item.get("attachments", 0),
                   "candidates": refs, "suggested_ref": suggested,
                   "recovered": bool(item.get("recovered") or previous and previous.get("recovered"))}
    if previous:
        queued.remove(previous)
    queued.append(entry)
    queued.sort(key=lambda entry: (entry["kind"] != "click_link", -entry["at"]))


def candidate_blocks(state, r):
    # Until a potentially related reply has been checked, a stale draft or
    # reminder must not be sent. Unknown providers are not assigned blindly.
    return any(r["ref"] in item.get("candidates", []) for item in state.get("unmatched_mail", []))


def decide_candidate(state, ident, action, ref=""):
    queued = state.get("unmatched_mail", [])
    item = next((entry for entry in queued if entry["id"] == ident), None)
    if not item:
        raise Problem("Nachricht bereits bearbeitet oder nicht gefunden.")
    if action == "assign":
        if mailtext.is_css_dump(item.get("excerpt", "")):
            raise Problem("Alten HTML-Auszug zuerst über den Posteingang erneut abrufen. Falls das Original fehlt, Antwort direkt im Vorgang erfassen.")
        if item.get("kind") == "unreadable" and not item.get("attachments"):
            raise Problem("Kein lesbarer Nachrichtentext. Bitte Original prüfen und Antwort direkt im Vorgang erfassen.")
        request = state["requests"].get(ref)
        if not request or not request.get("sent_at") or request["state"] == "cancelled":
            raise Problem("Nur einem bestehenden, versendeten Vorgang zuordnen.")
        assigned = {"ref": ref, "kind": "manual", "text": item["excerpt"],
                    "candidate_kind": item["kind"], "external_id": item["external_id"],
                    "local_text": item.get("local_text", ""), "local_subject": item.get("local_subject", ""), "source_key": item["id"]}
        if item.get("attachments"):
            assigned["document"] = {"count": item["attachments"], "status": "manual"}
        record(state, assigned)
    queued.remove(item)



def first_count(state, plan):
    now = datetime.fromtimestamp(clock.now(), ZoneInfo(plan["timezone"]))
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    minutes = plan.get("batch_minutes", 0)
    cutoff = clock.now() - minutes * 60 if minutes else monday.timestamp() - 1
    used = 0
    for r in state["requests"].values():
        pending = r.get("pending", {})
        if (r.get("sent_at") and r["sent_at"] > cutoff) or (pending.get("label") == "request" and not r.get("sent_at")):
            used += 1
    return used


@lru_cache(maxsize=1)
def bundled():
    return registry.german_snapshot()


def market_ok(state, key, *, form=False):
    """The shipped verified market and contact are the authority, never a reply or AI."""
    broker = state["brokers"].get(key, {})
    official = bundled().get(key, {})
    if not (registry.germany(official) and official.get("category") in ("broker", "business")
            and "eu" in broker.get("only", ()) and not key.startswith(("app-", "me-")) and not broker.get("same_as") and not broker.get("unseen")
            and key not in state.get("skip", []) and tracker.business_ok(state, official, "")):
        return False
    try:
        # A stale review is not refreshed merely by a successful HTTP request.
        if (datetime.fromtimestamp(clock.now(), ZoneInfo("Europe/Berlin")).date() - date.fromisoformat(official["checked"])).days > 365:
            return False
    except (ValueError, KeyError):
        return False
    if form:
        url = addresses.form_url(official)
        return bool(url and url.startswith("https://") and url == addresses.form_url(broker))
    return bool(official.get("email") and official["email"] == broker.get("email"))


def held(state, r):
    """Preserve old unsent drafts, but never offer them or count them against the batch."""
    if r.get("sent_at") or r.get("pending") or r["state"] not in ("draft", "form", "id_wall"):
        return False
    if (state.get("profile") or {}).get("place") != "eu":
        return False
    return not market_ok(state, r["broker"], form=bool(r.get("via") == "form" or records.form_waiting(r)))


def catalog_rank(item):
    key, b = item
    verified = bundled().get(key, {})
    return (0 if "DE" in verified.get("market", []) else 1, bool(b.get("business")), b["name"].casefold())



def usable(state, key):
    b = state["brokers"][key]
    address = b.get("email", "")
    return (market_ok(state, key) and key not in state.get("skip", []) and not key.startswith(("app-", "me-")) and
            not b.get("same_as") and not b.get("unseen") and tracker.business_ok(state, b, "") and
            state["profile"]["place"] in b.get("only", ()) and address and
            address == bundled().get(key, {}).get("email") and address == addresses.clean_email(address)
            and addresses.plain_domain(address) not in inbound.SHARED_MAIL
            and address not in {e.lower() for e in person.own_emails(state["profile"])})


def allowed(state, key, plan):
    profile = state.get("profile") or {}
    return bool(profile.get("place") == "eu" and not profile.get("alias_domain") and not profile.get("reply_only")
                and usable(state, key) and (plan["scope"] == "catalog" or
                state.get("approved", {}).get(key) == state["brokers"][key].get("email")))


def unsafe_reply(body, profile):
    """Block common accidental disclosures, even after a machine suggestion was edited."""
    flat = unicodedata.normalize("NFKC", body).casefold()
    flat = re.sub(r"req-[0-9a-f]{8}\b", "", flat)
    if re.search(r"@|https?://|www\.|\[(?:name|kennung|adresse|zahl|vertraulich|ort|email|e-mail|datum|signature|unterschrift|address|number)\]|"
                 r"\b(?:iban|passwort|password|api[_ -]?key|bearer)\b|(?:\d[ ./()+-]*){5,}", flat):
        return True
    for field in ("name", "city", "region", "country", "alias_domain"):
        value = unicodedata.normalize("NFKC", profile.get(field, "")).casefold().strip()
        if value and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", flat):
            return True
    return False


def new_recipients(state, plan, limit):
    """Use exactly the same ordering for preview and the weekly run."""
    if limit <= 0 or not state.get("profile"):
        return []
    # Never recycle a previous reference or contact two companies at one mailbox.
    asked = {r["broker"] for r in state["requests"].values()}
    asked |= {state["brokers"].get(key, {}).get("same_as") for key in asked}
    taken = {state["brokers"].get(key, {}).get("email") for key in asked}
    candidates = []
    mentioned = {k for r in state["requests"].values() for k in r.get("mentioned", ())}
    for key, broker in sorted(state["brokers"].items(), key=lambda item: (item[0] not in mentioned, catalog_rank(item))):
        if key in asked or not allowed(state, key, plan) or broker["email"] in taken:
            continue
        candidates.append(key)
        taken.add(broker["email"])
        if len(candidates) == limit:
            break
    return candidates


def permitted(state, r, plan):
    if r.get("disclosure"):
        key = r["broker"]
        return (plan["scope"] == "approved" and state.get("approved", {}).get(key) == r.get("standard")
                and disclosures.valid(state, r) and disclosures.can_select(state, r))
    return allowed(state, r["broker"], plan)


def automatic_items(state, plan, label):
    result, seen = [], set()
    for r in state["requests"].values():
        if not eligible(state, r, label) or not permitted(state, r, plan):
            continue
        if r["standard"] not in seen:
            result.append(r)
            seen.add(r["standard"])
    return result


def prepare(cfg, state):
    plan = cfg["schedule"]
    profile = person.need_profile(state)
    # Existing automatically generated, never-sent drafts can be safely
    # reduced to the currently approved minimal letter. Preserve disclosures.
    if plan.get("approval_only") and profile["place"] == "eu":
        for r in state["requests"].values():
            if (r["state"] == "draft" and not r.get("sent_at") and not r.get("pending")
                    and not r.get("via") and not r.get("disclosure") and not r.get("draft_reply")
                    and r.get("draft") and minimal_case(state, r) and allowed(state, r["broker"], plan)):
                subject, body = templates.minimal(r["ref"], profile.get("letter_language"))
                if (r["subject"], r["body"]) != (subject, body):
                    r.update(subject=subject, body=body)
                    records.log(r, "Ungesendeter Standardentwurf auf minimale Angaben reduziert.")
                r.update(standard=state["brokers"][r["broker"]]["email"], owner=profile["email"].lower())
    room = max(0, plan["weekly_limit"] - first_count(state, plan))
    waiting = (sum(r["state"] == "draft" and not r.get("via") and not held(state, r) for r in state["requests"].values())
               if plan.get("approval_only") else len(automatic_items(state, plan, "request")))
    limit = max(0, room - waiting)
    if not limit:
        return 0
    if profile["place"] != "eu" or profile.get("alias_domain") or not (plan["send_automatically"] or plan.get("approval_only")):
        existing = sum(r["state"] == "draft" and not r.get("via") and not held(state, r) for r in state["requests"].values())
        if profile["place"] == "eu":
            subset = dict(state, skip=list(set(state["brokers"]) - {k for k in state["brokers"] if market_ok(state, k) and (plan["scope"] == "catalog" or state.get("approved", {}).get(k) == state["brokers"][k].get("email"))}))
            return len(tracker.prepare(subset, max(0, room - existing)))
        return len(tracker.prepare(state, max(0, room - existing)))
    candidates = new_recipients(state, plan, limit)
    subset = dict(state, skip=list(set(state["brokers"]) - set(candidates)))
    made = tracker.prepare(subset, len(candidates))
    for r in made:
        r["standard"] = state["brokers"][r["broker"]]["email"]
        r["owner"] = profile["email"].lower()
    return len(made)


def minimal_case(state, r):
    p = state["profile"]
    return bool(p.get("place") == "eu" and r["law"] == "gdpr" and not r["broker"].startswith("app-")
                and not p.get("reply_only") and not p.get("alias_domain"))


def eligible(state, r, label):
    profile = state["profile"]
    if (mailtext.is_css_dump(r.get("excerpt", "")) or candidate_blocks(state, r) or r.get("pending") or r.get("review") or r.get("draft_reply") or r.get("via") == "form"
            or not r.get("standard") or profile["place"] != "eu" or profile.get("alias_domain")
            or r["law"] != "gdpr" or r.get("owner") != profile["email"].lower()
            or not usable(state, r["broker"]) or state["brokers"][r["broker"]]["email"] != r["standard"]
            or r.get("answers") or any(m["ref"] == r["ref"] for m in state.get("mail", []))):
        return False
    if label == "request":
        if r.get("disclosure"):
            return r["state"] == "draft" and not r.get("sent_at") and disclosures.valid(state, r)
        expected = templates.first_letter(profile, state["brokers"][r["broker"]], r["law"], r["ref"])
        return r["state"] == "draft" and not r.get("sent_at") and expected == (r["subject"], r["body"])
    return (label == "reminder" and r["state"] in ("sent", "acknowledged") and not r.get("reminded")
            and r.get("category", "received") == "received" and overdue(r)
            and r["subject"] == templates.first_letter(profile, state["brokers"][r["broker"]], r["law"], r["ref"])[0])


def revision(state, r):
    raw = json.dumps([r, state["profile"], state["brokers"][r["broker"]].get("email"),
                      [m for m in state.get("mail", []) if m["ref"] == r["ref"]]], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()



def ai_source(state, r):
    # A proposal is tied to the exact case, current profile and recipient.
    snapshot = {k: v for k, v in r.items() if k not in ("ai_result", "ai_retry", "ai_attempts")}
    return revision(state, snapshot)


def current_ai(state, r):
    result = r.get("ai_result") or {}
    return bool(result.get("source") and result["source"] == ai_source(state, r))


def prepared_ai(state, r):
    if (mailtext.is_css_dump(r.get("excerpt", "")) or not r.get("sent_at") or not r.get("review") or r.get("draft_reply") or r.get("supplement")
            or r.get("pending") or not current_ai(state, r)
            or r.get("category") in ("bounced", "stranger", "unconfirmed", "moved", "unreadable", "delayed")):
        return ""
    result = r["ai_result"]
    body = result.get("entwurf", "").strip()
    if not result.get("local") or not body or unsafe_reply(body, state["profile"]):
        return ""
    return body


def approval_message(cfg, state, r):
    """Offer one exact, independently validated email per case, without sending."""
    if (candidate_blocks(state, r) or held(state, r) or not control.mail_view(cfg, state)["sender_matches"] or not cfg["mail"].get("verified")
            or cfg["mail"].get("error") or r.get("pending") or r.get("followup")
            or r.get("last_delivery", 0) > clock.now() - 60):
        return None
    if r.get("category") in ("bounced", "stranger", "unconfirmed", "moved", "unreadable", "delayed"):
        return None
    if r["state"] == "draft" and not r.get("sent_at"):
        kind, label, body = "request", "request", r["body"]
    elif r.get("draft_reply"):
        kind, label, body = "reply", "reply", r["draft_reply"]
    elif not form_ready(state, r) and r.get("review") and r.get("category") in ("wants_id", "wants_details", "retention", "refused", "use_form", "extension") and suggestion(r, state["profile"].get("letter_language")):
        kind, label, body = "reply", "reply", suggestion(r, state["profile"].get("letter_language"))
    elif prepared_ai(state, r):
        kind, label, body = "ai", "reply", prepared_ai(state, r)
    elif r.get("review") and r.get("ai_attempts", 0) >= 3 and r.get("category") == "unclear" and suggestion(r, state["profile"].get("letter_language")):
        kind, label, body = "reply", "reply", suggestion(r, state["profile"].get("letter_language"))
    elif cfg["schedule"]["reminders"] and cfg["schedule"]["reminder_limit"] and eligible(state, r, "reminder"):
        kind, label, body = "reminder", "reminder", None
    else:
        return None
    try:
        message = delivery_content(cfg, state, r, label, body, approve_ai=kind == "ai")
    except Problem:
        return None
    message.update(kind=kind, label=label, ref=r["ref"], company=state["brokers"][r["broker"]]["name"])
    if kind == "ai":
        message["assessment"] = r["ai_result"]["analyse"]
    message["digest"] = hashlib.sha256(json.dumps([revision(state, r), message], sort_keys=True).encode()).hexdigest()
    return message


def finish(state, r, plan):
    item = r.pop("pending")
    label = item["label"]
    r["sent_ids"] = (r.get("sent_ids") or [])[-9:] + [item["id"]]
    if label == "request":
        tracker.mark_sent(state, [r["ref"]])
        r["sent_at"] = item["at"]
        adjust_due(r, plan)
        if plan.get("approval_only") and not item.get("new_reply"):
            r["review"] = False
            if (not r.get("disclosure") and minimal_case(state, r) and allowed(state, r["broker"], plan)
                    and (r["subject"], r["body"]) == templates.minimal(r["ref"], state["profile"].get("letter_language"))):
                r.update(standard=state["brokers"][r["broker"]]["email"], owner=state["profile"]["email"].lower())
    elif label == "reminder":
        r["reminded"] = item["at"]
    else:
        records.clear_mail(state, lambda m: m["ref"] == r["ref"], sent=False)
        r.update(state="answered", review=bool(item.get("new_reply")), standard="")
        if r.get("supplement"):
            r.setdefault("shared", []).append(r.pop("supplement"))
        r.pop("draft_reply", None)
        r.pop("ai_result", None)
    r["last_delivery"] = item["at"]
    records.log(r, "Versand bestätigt (" + label + ").")
    log(state, "Versand", {"request": "Erstanfrage", "reminder": "Erinnerung", "reply": "Freigegebene Antwort"}[label],
        ref=r["ref"])
    persist(state)


def delivery_content(cfg, state, r, label, body=None, *, approve_ai=False):
    """Validate and render the exact message without contacting SMTP."""
    plan = cfg["schedule"]
    broker = state["brokers"][r["broker"]]
    address = broker.get("email", "")
    sender = cfg["mail"].get("address", "")
    if mailtext.is_css_dump(r.get("excerpt", "")):
        raise Problem("Alter HTML-Auszug. Originalantwort im Vorgang erfassen, bevor erneut gesendet wird.")
    if candidate_blocks(state, r):
        raise Problem("Zuerst die noch nicht zugeordnete Postfachantwort prüfen.")
    if (not sender or r["state"] == "cancelled" or r.get("pending") or not address or address != addresses.clean_email(address) or
            not addresses.plain_domain(address) or broker.get("unseen") or r["broker"] in state.get("skip", [])
            or r.get("owner", sender) != sender or r["state"] in replies.SETTLED or records.form_waiting(r)):
        raise Problem("Empfänger oder Status ungeeignet. Bitte den Vorgang manuell prüfen.")
    if state["profile"].get("place") == "eu" and not market_ok(state, r["broker"]):
        raise Problem("Empfänger für Deutschland nicht belegt oder Kontakt geändert. Kein Versand.")
    if label == "request" and (r["state"] != "draft" or r.get("sent_at")):
        raise Problem("Diese Anfrage wurde bereits verschickt.")
    if label == "request" and first_count(state, plan) >= plan["weekly_limit"]:
        raise Problem("Versandlimit erreicht.")
    if not re.fullmatch(r"req-[0-9a-f]{8}", r["ref"]):
        raise Problem("Unbekanntes Referenzformat. Bitte manuell prüfen.")
    if label == "request":
        expected = templates.minimal(r["ref"], state["profile"].get("letter_language"))
        standard = (r["subject"], body or r["body"]) == expected and minimal_case(state, r) and not r.get("disclosure")
        enriched = (disclosures.can_select(state, r) and disclosures.valid(state, r)
                    and (body is None or body == r["body"]))
        if not (standard or enriched):
            raise Problem("Dieses Schreiben enthält zusätzliche Daten oder betrifft ein Konto. Bitte manuell prüfen.")
    subject = r["subject"]
    if label == "reminder":
        if not eligible(state, r, label) or not permitted(state, r, plan):
            raise Problem("Empfänger oder Status ungeeignet. Bitte den Vorgang manuell prüfen.")
        subject, body = templates.minimal(r["ref"], state["profile"].get("letter_language"), True)
    if label == "reply":
        if not r.get("sent_at"):
            raise Problem("Antwort nur für bereits versendete Anfragen möglich.")
        canned = suggestion(r, state["profile"].get("letter_language"))
        supplement = (r.get("supplement") and disclosures.can_select(state, r) and
                      disclosures.valid(state, r, reply=True) and body == r.get("draft_reply"))
        if r.get("supplement") and not supplement:
            raise Problem(disclosures.STALE)
        ai_approved = approve_ai and bool(body) and body == prepared_ai(state, r)
        if not supplement and not ai_approved and not plan["custom_replies"] and (not canned or body != canned):
            raise Problem("Freie Antworten sind gesperrt. Unveränderte Textvorlage verwenden.")
        if not body or (not supplement and body != canned and unsafe_reply(body, state["profile"])):
            raise Problem("Mögliche private Angaben oder Platzhalter im Text. Vor dem Versand entfernen.")
        subject = (disclosures.render(r["ref"], r["supplement"], True)[0] if supplement
                   else "Re: Privacy request [" + r["ref"] + "]")
    return {"from": sender, "to": address, "subject": subject, "body": body or r["body"]}


def deliver(server, cfg, state, r, label, body=None, *, approve_ai=False):
    """Persist the in-flight marker BEFORE SMTP DATA. Never retry an ambiguous handoff."""
    plan = cfg["schedule"]
    content = delivery_content(cfg, state, r, label, body, approve_ai=approve_ai)
    sender, address = content["from"], content["to"]
    message = outbound.make_email({"email": sender}, address, content["subject"], content["body"])
    message["Date"] = formatdate()
    if label != "request" and r.get("sent_ids"):
        previous = r["sent_ids"][-1]
        if re.fullmatch(r"<[^<>\s]+@[^<>\s]+>", previous):
            message["In-Reply-To"] = previous
            message["References"] = previous
    message["Message-ID"] = "<" + secrets.token_hex(18) + "@" + sender.split("@")[1] + ">"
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


def dispatch(cfg, state, label, limit=None):
    plan = cfg["schedule"]
    cap = plan["weekly_limit" if label == "request" else "reminder_limit"]
    limit = cap if limit is None else min(limit, cap)
    if not plan["enabled"] or plan.get("approval_only") or not plan["send_automatically"] or (label == "reminder" and not plan["reminders"]):
        return 0
    items = automatic_items(state, plan, label)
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
