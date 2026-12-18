"""Read models for the dashboard. Never serialize the raw state, config or mail server replies."""
import http.client
import os
import re
import shutil
from collections import Counter

from fuck_data_brokers import addresses, clock, formcheck, mailtext, registry, replies, storage, templates

from . import ai_queue, ai_resources, automation, cases, control, disclosures, local_ai, monitor, ollama_manager, tasks


def summary(cfg, state):
    plan = cfg["schedule"]
    jobs = state.get("jobs", {})
    last = max(jobs.values(), key=lambda row: row["at"], default={})
    due = automation.slots(cfg, state, clock.now())
    mail = control.mail_view(cfg, state)
    return {**plan, "enabled": not automation.paused(cfg), "last_run": last.get("at"),
            "last_result": last, "jobs": jobs, "next": due, "next_run": min(due.values(), default=None),
            "gmail_address": mail["address"], "password_configured": mail["configured"],
            "mail_configured": mail["sender_matches"] and mail["configured"],
            "used": cases.first_count(state, plan), "migration": cfg.get("migration", False)}


def row(state, r):
    return {"ref": r["ref"], "company": state["brokers"].get(r["broker"], {}).get("name", r["broker"]),
            "state": r["state"], "theirs": ", ".join(r.get("their_refs", []) or ([r["their_ref"]] if r.get("their_ref") else [])), "sent": r.get("sent_at"),
            "due": None if r["state"] == "cancelled" else r.get("due_at"), "overdue": cases.overdue(r), "review": cases.attention(r),
            "held": cases.held(state, r), "pending": bool(r.get("pending")), "kind": r.get("category", ""), "form": cases.form_ready(state, r),
            "has_ai": bool(r.get("ai_result")), "reminded": r.get("reminded"), "settled": r["state"] in replies.SETTLED,
            "verified": r.get("verified_at"), "closed": r.get("closed_at"), "evidence": r.get("evidence"),
            "followup": r.get("followup") if r.get("followup") in state["requests"] else None,
            "disputed": bool(r.get("disputed"))}


def channels(state):
    """Disjoint reachability groups, one per catalog key. Do not equate reach with exposure."""
    data = {}
    profile = state.get("profile") or {}
    used = {r["broker"] for r in state["requests"].values()}
    taken = {state["brokers"].get(k, {}).get("email") for k in used}
    for k, b in sorted(state["brokers"].items(), key=lambda pair: pair[1]["name"].lower()):
        if k.startswith("app-"):
            kind = "platform"
        elif k in state.get("skip", []) or b.get("same_as") or b.get("business") and not state.get("business"):
            kind = "excluded"
        elif not profile or profile.get("place") not in b.get("only", [profile.get("place")]):
            kind = "region"
        elif k in used:
            kind = "started"
        elif profile.get("place") == "eu" and registry.germany(cases.bundled().get(k, {})) and cases.bundled()[k].get("category") in ("credit", "tracking"):
            kind = cases.bundled()[k]["category"]
        elif profile.get("place") == "eu" and not cases.market_ok(state, k, form=not b.get("email")):
            kind = "region"
        elif not b.get("email") and addresses.form_url(b):
            kind = "forms"
        elif (profile.get("place") != "eu" or profile.get("alias_domain")
              or not cases.usable(state, k) or b["email"] in taken):
            kind = "manual"
        else:
            kind = "approved" if state.get("approved", {}).get(k) == b["email"] else "available"
            taken.add(b["email"])
        data[k] = kind
    return data


def progress(state, plan, rows):
    now = clock.now()
    for row_ in rows:
        if row_["settled"] and not row_["followup"] and not row_["disputed"]:
            previous = row_["verified"] or row_["closed"]
            row_["recheck"] = previous + plan["recheck_days"] * clock.DAY if previous else now
            row_["check_due"] = row_["recheck"] <= now
    active = [r for r in rows if not r["followup"] and r["state"] != "cancelled" and not r["held"]]
    breakdown = Counter(channels(state).values())
    # Counts in the history are events, not distinct people or a risk score.
    history = []
    for n in reversed(range(8)):
        start = now - (n + 1) * 7 * clock.DAY
        end = start + 7 * clock.DAY
        history.append({"end": end, "sent": sum(start < (r["sent"] or 0) <= end for r in rows),
                        "done": sum(r["state"] == "done" and start < (r["closed"] or 0) <= end for r in rows),
                        "empty": sum(r["state"] == "no_record" and start < (r["closed"] or 0) <= end for r in rows)})
    return {"channels": dict(breakdown), "history": history, "catalog": len(state["brokers"]),
            "contacted": len({r["broker"] for r in state["requests"].values() if r.get("sent_at")}),
            "ready": len(cases.automatic_items(state, plan, "request")) + breakdown["approved"]
                     + (breakdown["available"] if plan["scope"] == "catalog" else 0),
            "checked": sum(bool(r["verified"]) for r in active),
            "recheck": sum(bool(r.get("check_due")) for r in active),
            "new_findings": monitor.view(state)["open"],
            "unconfirmed": sum(r["pending"] for r in rows),
            "reminders": sum(bool(r["reminded"]) for r in rows),
            "returned": sum(bool(r["followup"]) for r in rows)}


def case(state, r):
    waiting = [m["body"] for m in state.get("mail", []) if m["ref"] == r["ref"]]
    version = cases.revision(state, r)
    plan = control.load()["schedule"]
    cases.adjust_due(r, plan)
    suitable = cases.minimal_case(state, r) and cases.market_ok(state, r["broker"])
    standard = (r["subject"], r["body"]) == templates.minimal(r["ref"], state["profile"].get("letter_language"))
    previous = r.get("verified_at") or r.get("closed_at")
    can_select = disclosures.can_select(state, r)
    form_body = ""
    if cases.form_ready(state, r):
        if r["law"] == "gdpr":
            form_body = templates.minimal(r["ref"], state["profile"].get("letter_language"))[1]
            form_body = (form_body.replace("der Absenderadresse dieser Nachricht", "der im Formular angegebenen E-Mail-Adresse")
                         .replace("per Antwort auf diese Nachricht", "per E-Mail")
                         .replace("the sender address of this email", "the email address in this form")
                         .replace("the sender address", "this email address"))
        else:
            form_body = r["body"]
    related = [{"name": state["brokers"][key]["name"], "key": key}
               for key in r.get("mentioned", []) if key in state["brokers"] and cases.market_ok(state, key)]
    complaint = ""
    if r.get("sent_at") and r["law"] == "gdpr" and (cases.overdue(r) or r.get("category") in ("refused", "retention")):
        company = state["brokers"][r["broker"]]["name"]
        sent = clock.day(r["sent_at"])
        complaint = (f"Betreff: Bitte um Prüfung nach Art. 77 DSGVO – {company}\n\n"
                     f"Am {sent} habe ich bei {company} ein Datenschutzersuchen gestellt (Referenz {r['ref']}). "
                     "Ich bitte um Prüfung des Sachverhalts und der Bearbeitung meines Ersuchens. "
                     "Den konkreten Sachverhalt, vorhandene Korrespondenz und etwaige Fristverlängerungen "
                     "reiche ich nach Prüfung als Belege ein.\n\n"
                     "Bitte teilen Sie mir das Ergebnis der Prüfung und gegebenenfalls das weitere Vorgehen mit.")
    return {"related": related, "complaint": complaint, "key": r["broker"], "can_select": can_select, "supplement": bool(can_select and disclosures.valid(state, r, True)),
            "shared": r.get("shared", []), "disclosure": r.get("disclosure"),
            "recheck": previous + plan["recheck_days"] * clock.DAY if previous else clock.now(),
            "can_repeat": suitable, "mail_safe": (suitable and standard and not r.get("disclosure")) or (can_select and disclosures.valid(state, r)),
            "can_minimize": suitable and not standard and not r.get("sent_at") and r["state"] == "draft",
            **row(state, r), "revision": version, "body": r["body"], "subject": r["subject"],
            "suggestion": cases.suggestion(r, state["profile"].get("letter_language")),
            "to": state["brokers"][r["broker"]].get("email"), "form_url": formcheck.request_form(state, r),
            "form_body": form_body,
            "catalog_form": addresses.form_url(cases.bundled().get(r["broker"], {})),
            "pending": r.get("pending"), "log": r.get("log", [])[-30:], "ai_result": None if mailtext.is_css_dump(r.get("excerpt", "")) else r.get("ai_result"),
            **mailtext.preview_fields({"excerpt": r.get("excerpt", ""), "local_text": r.get("local_text", ""), "local_subject": r.get("reply_subject", "")}, full=True), "documents": r.get("documents"), "draft": r.get("draft_reply", waiting[0] if waiting else ""),
            "law": r["law"], "skipped": r["broker"] in state.get("skip", [])}


def delivery_preview(state, plan):
    """A read-only snapshot. No lookups, no new references, no drafts."""
    if not state.get("profile") or not plan["send_automatically"]:
        return []
    available = max(0, plan["weekly_limit"] - plan["used"])
    automatic = cases.automatic_items(state, plan, "request")[:available]
    disclosures_by_key = {r["broker"]: r.get("disclosure") for r in automatic if r.get("disclosure")}
    initial = [r["broker"] for r in automatic]
    initial.extend(cases.new_recipients(state, plan, available - len(initial)))
    reminders = cases.automatic_items(state, plan, "reminder")[:plan["reminder_limit"]] if plan["reminders"] else []
    return [{"name": state["brokers"][key]["name"], "email": state["brokers"][key]["email"], "kind": kind,
             "disclosure": disclosures_by_key.get(key) if kind == "initial" else None}
            for kind, keys in (("initial", initial), ("reminder", [r["broker"] for r in reminders])) for key in keys]


def desk():
    cfg, state = control.load(), storage.load()
    plan = summary(cfg, state)
    for r in state["requests"].values():
        cases.adjust_due(r, plan)
    rows = [row(state, r) for r in state["requests"].values()]
    approvals = []
    if plan["mail_configured"]:
        for r in state["requests"].values():
            message = cases.approval_message(cfg, state, r)
            if message:
                approvals.append({k: message[k] for k in ("ref", "company", "kind", "to", "subject")})
    approvals.sort(key=lambda m: (m["kind"] == "request", m["kind"] == "reminder", m["company"].casefold()))
    report = progress(state, plan, rows)
    queued = {item["ref"] for item in state.get("mail", [])}
    for item in rows:
        item["review"] |= item["ref"] in queued or item.get("check_due", False)
    rows.sort(key=lambda item: (not item["pending"], not item["review"], not item["overdue"], -(item["sent"] or 0)))
    counts = {"known": len(state["brokers"]),
              "contacted": len({r["broker"] for r in state["requests"].values() if r.get("sent_at")}),
              "deleted": sum(r["state"] == "done" and not r["followup"] and not r["disputed"] for r in rows),
              "empty": sum(r["state"] == "no_record" and not r["followup"] and not r["disputed"] for r in rows),
              "open": sum((not r["settled"] or r["disputed"]) and r["state"] != "cancelled" and not r["held"] for r in rows),
              "held": sum(r["held"] for r in rows), "waiting": sum(r["state"] in ("sent", "answered", "acknowledged") for r in rows),
              "overdue": sum(r["overdue"] for r in rows), "review": sum(r["review"] for r in rows)}
    home = storage.home()
    heartbeat = control.read_json("heartbeat.json").get("at")
    system = {"timer": bool(heartbeat and 0 <= clock.now() - heartbeat < 900), "heartbeat": heartbeat,
              "free_mb": shutil.disk_usage(home).free // 2**20, "private": not home.stat().st_mode & 0o077,
              "backup_status": control.read_json("backup-status.json"), "external_key": bool(os.getenv("FDB_SECRET_KEY")), "version": os.getenv("FDB_REVISION", ""),
              "branch": os.getenv("FDB_BRANCH", "main"), "backup": os.getenv("FDB_BACKUP", "")}
    first_guard = "pve" if ai_resources.HOST_FILE.parent.is_dir() else "local"
    return {"profile": state.get("profile") or {}, "setup": cfg.get("setup_complete", False),
            "schedule": plan, "mail": control.mail_view(cfg, state),
            "ai": local_ai.Settings(**(cfg["ai"] or {"guard": first_guard})).model_dump(),
            "approvals": approvals, "ai_queue": ai_queue.summary(cfg, state), "ai_catalog": ollama_manager.CATALOG,
            "second_ai": bool(os.getenv("FDB_SECOND_AI_URL") and os.getenv("FDB_SECOND_AI_MODEL")),
            "ai_test": cfg.get("ai_test"), "counts": counts, "rows": rows, "system": system, "progress": report,
            "alias_coverage": disclosures.coverage(state),
            "tasks": tasks.view(state, rows, plan, report["channels"], ready={m["ref"] for m in approvals} if plan["approval_only"] else ()),
            "delivery_preview": delivery_preview(state, plan),
            "inbox": [mailtext.preview_fields(m) for m in state.get("inbox", [])], "unmatched_mail": [mailtext.preview_fields(m) for m in state.get("unmatched_mail", [])], "activity": state.get("activity", []),
            "law": local_ai.RULES, "source": local_ai.SOURCE}


def brokers():
    state = storage.load()
    groups = channels(state)
    requests = {}
    for r in state["requests"].values():
        requests.setdefault(r["broker"], []).append(r["ref"])
    skipped = set(state.get("skip", []))
    return [{"key": k, "name": b["name"], "email": b.get("email"), "url": addresses.form_url(b), "channel": groups[k],
             "approved": bool(b.get("email") and state.get("approved", {}).get(k) == b["email"]),
             "refs": requests.get(k, []), "skip": k in skipped, "source": b.get("source", ""),
             "market": cases.bundled().get(k, {}).get("market", []), "category": cases.bundled().get(k, {}).get("category", ""), "evidence": cases.bundled().get(k, {}).get("evidence", ""), "contact_source": cases.bundled().get(k, {}).get("contact_source", ""), "catalog_email": cases.bundled().get(k, {}).get("email", ""), "checked": cases.bundled().get(k, {}).get("checked", ""), "manual": bool(b.get("unseen") or k.startswith("app-") or b.get("business") and not state.get("business"))}
            for k, b in sorted(state["brokers"].items(), key=cases.catalog_rank)]


def update_check():
    branch = os.getenv("FDB_BRANCH", "main")
    repository = os.getenv("FDB_REPOSITORY", "Janek0501/f-ck_data_brokers_web_ui")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9._-]{0,99}", repository):
        raise control.Problem("Ungültige GitHub-Quelle. CT-Installation prüfen.")
    current = os.getenv("FDB_REVISION")
    if not current or not re.fullmatch(r"[a-zA-Z0-9._/-]{1,100}", branch):
        raise control.Problem("Keine CT-Versionsinformation vorhanden. Installer im CT verwenden.")
    conn = http.client.HTTPSConnection("api.github.com", timeout=10)
    try:
        conn.request("GET", f"/repos/{repository}/commits/" + branch,
                     headers={"User-Agent": "Privacy-Desk-CT", "Accept": "application/vnd.github.sha"})
        response = conn.getresponse()
        remote = response.read(128).decode().strip()
        if response.status != 200 or not re.fullmatch("[0-9a-f]{40}", remote):
            raise ValueError
        return {"current": current, "latest": remote, "different": remote != current}
    except (OSError, ValueError, http.client.HTTPException):
        raise control.Problem("GitHub ist nicht erreichbar oder das Abfragelimit wurde erreicht.") from None
    finally:
        conn.close()
