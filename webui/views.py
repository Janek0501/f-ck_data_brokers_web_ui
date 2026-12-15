"""Read models for the dashboard. Never serialize the raw state, config or mail server replies."""
import http.client
import os
import re
import shutil

from fuck_data_brokers import addresses, clock, formcheck, records, replies, storage

from . import ai_queue, ai_resources, automation, cases, control, local_ai, ollama_manager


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
            "state": r["state"], "theirs": r.get("their_ref", ""), "sent": r.get("sent_at"),
            "due": r.get("due_at"), "overdue": cases.overdue(r), "review": cases.attention(r),
            "pending": bool(r.get("pending")), "kind": r.get("category", ""), "form": records.form_waiting(r),
            "has_ai": bool(r.get("ai_result")), "reminded": r.get("reminded"), "settled": r["state"] in replies.SETTLED}


def case(state, r):
    waiting = [m["body"] for m in state.get("mail", []) if m["ref"] == r["ref"]]
    version = cases.revision(state, r)
    cases.adjust_due(r, control.load()["schedule"])
    return {**row(state, r), "revision": version, "body": r["body"], "subject": r["subject"],
            "suggestion": cases.suggestion(r),
            "to": state["brokers"][r["broker"]].get("email"), "form_url": formcheck.request_form(state, r),
            "pending": r.get("pending"), "log": r.get("log", [])[-30:], "ai_result": r.get("ai_result"),
            "excerpt": r.get("excerpt", ""), "draft": r.get("draft_reply", waiting[0] if waiting else ""),
            "law": r["law"], "skipped": r["broker"] in state.get("skip", [])}


def desk():
    cfg, state = control.load(), storage.load()
    plan = summary(cfg, state)
    for r in state["requests"].values():
        cases.adjust_due(r, plan)
    rows = [row(state, r) for r in state["requests"].values()]
    queued = {item["ref"] for item in state.get("mail", [])}
    for item in rows:
        item["review"] |= item["ref"] in queued
    rows.sort(key=lambda item: (not item["pending"], not item["review"], not item["overdue"], -(item["sent"] or 0)))
    counts = {"known": len(state["brokers"]),
              "contacted": len({r["broker"] for r in state["requests"].values() if r.get("sent_at")}),
              "deleted": sum(r["state"] == "done" for r in rows),
              "empty": sum(r["state"] == "no_record" for r in rows),
              "open": sum(not r["settled"] for r in rows),
              "waiting": sum(r["state"] in ("sent", "answered", "acknowledged") for r in rows),
              "overdue": sum(r["overdue"] for r in rows), "review": sum(r["review"] for r in rows)}
    home = storage.home()
    heartbeat = control.read_json("heartbeat.json").get("at")
    system = {"timer": bool(heartbeat and 0 <= clock.now() - heartbeat < 900), "heartbeat": heartbeat,
              "free_mb": shutil.disk_usage(home).free // 2**20, "private": not home.stat().st_mode & 0o077,
              "external_key": bool(os.getenv("FDB_SECRET_KEY")), "version": os.getenv("FDB_REVISION", ""),
              "branch": os.getenv("FDB_BRANCH", "main"), "backup": os.getenv("FDB_BACKUP", "")}
    first_guard = "pve" if ai_resources.HOST_FILE.parent.is_dir() else "local"
    return {"profile": state.get("profile") or {}, "setup": cfg.get("setup_complete", False),
            "schedule": plan, "mail": control.mail_view(cfg, state),
            "ai": local_ai.Settings(**(cfg["ai"] or {"guard": first_guard})).model_dump(),
            "ai_queue": ai_queue.summary(cfg, state), "ai_catalog": ollama_manager.CATALOG,
            "second_ai": bool(os.getenv("FDB_SECOND_AI_URL") and os.getenv("FDB_SECOND_AI_MODEL")),
            "ai_test": cfg.get("ai_test"), "counts": counts, "rows": rows, "system": system,
            "inbox": state.get("inbox", []), "activity": state.get("activity", []),
            "law": local_ai.RULES, "source": local_ai.SOURCE}


def brokers():
    state = storage.load()
    requests = {}
    for r in state["requests"].values():
        requests.setdefault(r["broker"], []).append(r["ref"])
    skipped = set(state.get("skip", []))
    return [{"key": k, "name": b["name"], "email": b.get("email"), "url": addresses.form_url(b),
             "refs": requests.get(k, []), "skip": k in skipped, "source": b.get("source", ""),
             "manual": bool(b.get("unseen") or k.startswith("app-") or b.get("business") and not state.get("business"))}
            for k, b in sorted(state["brokers"].items(), key=lambda p: p[1]["name"].casefold())]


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
