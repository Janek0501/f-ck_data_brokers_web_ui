"""Broker-specific opt-ins. A profile is a source of choices, never a mailing list."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import unicodedata

from pydantic import Field

from fuck_data_brokers import addresses, person, records, replies, storage, templates
from . import control

LIMIT = 20
STALE = "Daten oder Einstellungen geändert. Bitte Vorschau neu öffnen."
INVALID = "Nur eigene, im Profil gespeicherte Adressen und den geprüften Profilnamen auswählen."


def profile_addresses(profile):
    return [s.lower() for s in person.own_emails(profile or {})]


def coverage(state):
    """References for explicitly selected aliases, separate from the anonymous counts export."""
    addresses_ = {a: {"address": a, "drafts": [], "sent": []}
                  for a in profile_addresses(state.get("profile"))[1:]}
    for r in state["requests"].values():
        first = r.get("disclosure") or {}
        sent = r.get("shared", []) + ([first] if r.get("sent_at") else [])
        drafts = ([first] if not r.get("sent_at") else []) + [r.get("supplement") or {}]
        for kind, choices in (("sent", sent), ("drafts", drafts)):
            for address in {a for choice in choices for a in choice.get("aliases", [])}:
                if address in addresses_:
                    addresses_[address][kind].append(r["ref"])
    return list(addresses_.values())


def normalize_extra(raw, sender):
    values = list(dict.fromkeys(x.lower() for x in re.split(r"[\s,;]+", raw.strip()) if x))
    if (len(values) > LIMIT or sender.lower() in values or
            any(len(v) > 254 or v != addresses.clean_email(v) or not addresses.plain_domain(v)
                or ".." in v or v.startswith(".") or ".@" in v for v in values)):
        raise control.Problem("Bis zu 20 weitere gültige Adressen ohne die Absenderadresse eintragen.")
    return ", ".join(values)


class Selection(control.Input):
    key: str = Field(max_length=180)
    recipient: str = Field(max_length=254)
    ref: str = Field(default="", max_length=24)
    revision: str = Field(default="", max_length=64)
    aliases: list[str] = Field(default_factory=list, max_length=LIMIT)
    include_name: bool = False
    # Reserved reference for the new request shown on the confirmation page.
    reserved: str = Field(default="", max_length=24)
    digest: str = Field(default="", max_length=64)
    confirm: bool = False


def selected(profile, emails, include_name):
    allowed = profile_addresses(profile)[1:]
    if (len(set(emails)) != len(emails) or any(address not in allowed for address in emails)
            or (profile.get("reply_only") and not emails)):
        raise control.Problem(INVALID)
    normalize_extra(",".join(emails), profile["email"])
    name = profile["name"] if include_name else ""
    if name and (len(name) > 160 or not all(c.isalpha() or unicodedata.category(c).startswith("M")
                                            or c in " .-'’" for c in name)):
        raise control.Problem(INVALID)
    return {"aliases": emails, "name": name, "sender": profile["email"].lower(),
            "reply_only": bool(profile.get("reply_only")), "language": profile.get("letter_language", "en")}


def render(ref, choice, reply=False):
    """Fixed text with a neutral subject. No Cc/Bcc, attachments, locations or personal URLs."""
    de = choice["language"] == "de"
    name, aliases = choice["name"], choice["aliases"]
    subject, _ = templates.minimal(ref, choice["language"])
    if not name and not aliases:
        if reply or choice["reply_only"]:
            raise control.Problem(INVALID)
        return templates.minimal(ref, choice["language"])
    if reply:
        subject = "Re: " + subject
    if de:
        lines = ["Guten Tag,", "", ("ergänzend zu meiner Anfrage " + ref + " bitte ich um eine erneute Prüfung."
                                  if reply else "Bitte prüfen Sie, ob Sie Daten über mich verarbeiten."),
                 "Nutzen Sie die Absenderadresse nur für die Antwort." if choice["reply_only"] else
                 "Bitte berücksichtigen Sie auch die Absenderadresse dieser Nachricht.",
                 "Zur Zuordnung gebe ich diese Angaben für diesen Antrag frei.", ""]
        if name:
            lines.append("Name – " + name)
        lines.extend("Weitere E-Mail-Adresse – " + value for value in aliases)
        lines += ["", "Bitte prüfen Sie jede Adresse einzeln und vermeiden Sie Verwechslungen mit Namensgleichen. "
                  "Nutzen Sie die Angaben ausschließlich für diesen Antrag. Bitte erstellen, ergänzen oder verknüpfen Sie damit keine Profile.",
                  "Soweit die DSGVO anwendbar ist, widerspreche ich der Direktwerbung einschließlich des damit verbundenen Profilings "
                  "nach Art. 21 Abs. 2 DSGVO und bitte um Löschung gemäß Art. 17 DSGVO, soweit dessen Voraussetzungen vorliegen.",
                  "Bitte bestätigen Sie das Ergebnis oder erläutern Sie, welche Zuordnung noch offen ist. "
                  "Bitte antworten Sie ausschließlich an die Absenderadresse.", "", "Vielen Dank.", ref]
    else:
        lines = ["Dear privacy team,", "", ("Please review my request " + ref + " again with these additional details."
                                         if reply else "Please check whether you process information about me."),
                 "Use the sender address only for correspondence." if choice["reply_only"] else
                 "Please also check the sender address of this email.",
                 "I authorise use of the following details to locate my records for this request.", ""]
        if name:
            lines.append("Name – " + name)
        lines.extend("Additional email address – " + value for value in aliases)
        lines += ["", "Check each address separately and avoid matching namesakes. Use these details only to process this request. "
                  "Please do not create, enrich or link profiles with them.",
                  "Where the GDPR applies, I object under Article 21(2) to direct marketing and related profiling, and request erasure "
                  "where the conditions of Article 17 are met.",
                  "Please confirm the outcome or explain any remaining difficulties with matching. "
                  "Please reply only to the sender address.", "", "Thank you.", ref]
    return subject, "\n".join(lines)


def valid(state, r, reply=False):
    """Reconstruct the only permitted message from the **current** profile and recipient."""
    choice = r.get("supplement" if reply else "disclosure")
    if not choice:
        return False
    b = state["brokers"].get(r["broker"], {})
    if not b.get("email") or choice["recipient"] != b["email"] or choice["company"] != b.get("name"):
        return False
    try:
        now = selected(state["profile"], choice["aliases"], bool(choice["name"]))
        if {**now, "company": b["name"], "recipient": b["email"]} != choice:
            return False
        subject, body = render(r["ref"], choice, reply)
        return (r.get("draft_reply") == body if reply else
                (r["subject"], r["body"]) == (subject, body))
    except (KeyError, TypeError, control.Problem):
        return False


def can_select(state, r):
    from . import cases
    if r["state"] == "cancelled" or not cases.market_ok(state, r["broker"]):
        return False
    p = state.get("profile") or {}
    b = state["brokers"].get(r["broker"], {})
    return bool(p.get("place") == "eu" and not p.get("alias_domain") and r["law"] == "gdpr"
                and not r["broker"].startswith("app-") and r["broker"] not in state.get("skip", [])
                and not r.get("pending") and not r.get("followup") and not b.get("unseen") and not b.get("same_as")
                and b.get("email") and b["email"] == addresses.clean_email(b["email"])
                and b["email"] not in profile_addresses(p)
                and r.get("owner", p["email"].lower()) == p["email"].lower()
                and r["state"] not in replies.SETTLED and not records.form_waiting(r)
                and (r["state"] == "draft" or r.get("sent_at")))


def review(form):
    # Import locally to let both the dispatch guard and the API share validation.
    from . import cases, views
    with control.exclusive():
        state, plan = storage.load(), control.load()["schedule"]
        p, b = state.get("profile"), state["brokers"].get(form.key)
        if not p or not b or not form.recipient or b.get("email") != form.recipient:
            raise control.Problem(STALE)
        new = not form.ref
        if new:
            if (plan["scope"] != "approved" and not plan["approval_only"]) or views.channels(state)[form.key] not in ("available", "approved"):
                raise control.Problem("Empfänger nicht für die Automatik geeignet.")
            ref = form.reserved or records.new_ref()
            if not re.fullmatch(r"req-[a-f0-9]{8}", ref) or ref in state["requests"]:
                raise control.Problem(STALE)
            r = dict(ref=ref, broker=form.key, law="gdpr", state="draft", sent_at=0, due_at=0, answers=[])
        else:
            ref = form.ref
            r = state["requests"].get(ref)
            if (not r or r["broker"] != form.key or cases.revision(state, r) != form.revision
                    or not can_select(state, r)):
                raise control.Problem(STALE)
        reply = bool(r.get("sent_at"))
        choice = selected(p, form.aliases, form.include_name)
        choice.update(recipient=b["email"], company=b["name"])
        subject, body = render(ref, choice, reply)
        data = {"key": form.key, "company": b["name"], "recipient": b["email"], "from": choice["sender"],
                "subject": subject, "body": body, "reserved": ref, "reply": reply, "automatic": new}
        encoded = json.dumps([data, form.revision, p, plan["scope"]], sort_keys=True).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        if not form.confirm:
            return {**data, "digest": digest}
        if not hmac.compare_digest(form.digest.encode(), digest.encode()):
            raise control.Problem(STALE)
        if new:
            state.setdefault("approved", {})[form.key] = b["email"]
        elif not reply:
            state.get("approved", {}).pop(form.key, None)
        # The weekly planner must reuse exactly the reviewed text and reference.
        if reply:
            r.update(draft_reply=body, supplement=choice, review=True, standard="")
        else:
            r.update(subject=subject, body=body, review=not new, owner=choice["sender"],
                     standard=b["email"] if new else "")
            if form.aliases or form.include_name:
                r["disclosure"] = choice
            else:
                r.pop("disclosure", None)
            state["requests"][ref] = r
        cases.log(state, "Broker", "Empfänger freigegeben" if new else "Schreiben vorbereitet",
                  ref=ref if ref in state["requests"] else "")
        storage.save(state)
    return {"ok": True, "ref": ref if ref in state["requests"] else ""}
