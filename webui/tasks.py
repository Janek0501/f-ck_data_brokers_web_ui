"""A local work list. Only user-created notes and temporary deferrals need extra storage."""
from __future__ import annotations

import hashlib
import json
import secrets
from typing import Literal

from pydantic import Field

from fuck_data_brokers import clock, storage
from . import cases, control, monitor


class Edit(control.Input):
    action: Literal["add", "remove", "defer", "restore"]
    id: str = Field(default="", max_length=32)
    kind: Literal["security", "closed_source", "new_broker", "disputed", "general"] = "general"
    title: str = Field(default="", max_length=140)


def issue(state, row, plan):
    r = state["requests"][row["ref"]]
    if row["pending"]:
        return "pending"
    if row["followup"] or row["state"] == "cancelled" or row.get("held"):
        return ""
    if row["disputed"]:
        return "disputed"
    if row.get("check_due"):
        return "recheck"
    if r["state"] == "id_wall":
        return "wants_id"
    if row["form"]:
        return "form"
    if r["state"] == "draft":
        if (row["review"] or not plan["send_automatically"] or not cases.eligible(state, r, "request")
                or not cases.permitted(state, r, plan)):
            return "bounced" if row["kind"] == "bounced" else "draft"
        return ""
    if row["review"] or r.get("draft_reply"):
        if r.get("supplement"):
            return "supplement"
        if row["kind"] == "use_form" and "captcha" in r.get("excerpt", "").lower():
            return "captcha"
        if row["kind"] and row["kind"] not in ("received", "done", "no_record"):
            return row["kind"]
        if row["state"] in ("refused", "bounced"):
            return row["state"]
        return "overdue" if row["overdue"] else "unclear"
    if row["overdue"]:
        if row["reminded"] and clock.now() <= row["reminded"] + 14 * clock.DAY:
            return ""
        if (plan["enabled"] and plan["send_automatically"] and plan["reminders"] and plan["reminder_limit"]
                and cases.eligible(state, r, "reminder") and cases.permitted(state, r, plan)):
            return ""
        return "overdue"
    return ""


def view(state, rows, plan, channels, *, ready=()):
    now = clock.now()
    deferred = state.get("deferred", {})
    items = []

    def add(source, kind, event, priority=2, **fields):
        raw = json.dumps([source, kind, event], sort_keys=True).encode()
        key = hashlib.sha256(raw).hexdigest()[:32]
        until = deferred.get(key, 0)
        items.append(dict(id=key, source=source, kind=kind, priority=priority,
                          until=until if priority and until > now else 0, **fields))

    for row in rows:
        if row["ref"] in ready:
            continue
        kind = issue(state, row, plan)
        if not kind:
            continue
        r = state["requests"][row["ref"]]
        priority = (0 if kind == "pending" else 1 if row["overdue"] or kind in
                    ("disputed", "wants_id", "retention", "bounced", "refused", "click_link") else 2)
        add("case", kind, [row["ref"], cases.revision(state, r), row["overdue"]], priority,
            ref=row["ref"], title=row["company"], due=row.get("recheck") if row["settled"] else row["due"],
            at=row["sent"], overdue=row["overdue"])
    for entry in state.get("unmatched_mail", []):
        add("mail", "unmatched", entry["id"], 1 if entry["kind"] == "click_link" else 2,
            mail=entry["id"], title=entry.get("local_subject") or entry["subject"] or entry["domain"], at=entry["at"])
    watch = monitor.view(state)
    for row in watch["items"]:
        if not row["resolved"]:
            add("finding", row["source"], [row["id"], row["at"]], 1 if row["source"] == "account" else 2,
                finding=row["id"], title=row.get("service") or row["domain"], account=row.get("account"), at=row["at"])
    for source, check in watch["checks"].items():
        if watch["settings"].get(source) and not check["ok"]:
            add("monitor", "incomplete", [source, check["at"]], 1, check=source, at=check["at"])
    for key in ("forms",):
        if channels.get(key):
            add("catalog", key, [key, channels[key]], 3, total=channels[key])
    for key, entry in state.get("notes", {}).items():
        add("note", entry["kind"], key, 0 if entry["kind"] == "security" else 2,
            note=key, title=entry["title"], at=entry["at"])
    items.sort(key=lambda i: (bool(i["until"]), i["priority"], i.get("due") or float("inf"), -(i.get("at") or 0)))
    return {"items": items, "active": sum(not i["until"] for i in items)}


def edit(form):
    from . import views
    with control.exclusive():
        state = storage.load()
        notes = state.setdefault("notes", {})
        now = clock.now()
        if form.action == "add":
            title = form.title.strip()
            if not title or not title.isprintable() or len(notes) >= 200:
                raise control.Problem("Kurztitel prüfen. Maximal 200 eigene Aufgaben.")
            notes[secrets.token_hex(12)] = {"title": title, "kind": form.kind, "at": now}
        else:
            active = {i["id"]: i for i in views.desk()["tasks"]["items"]}
            item = active.get(form.id)
            if not item:
                raise control.Problem("Aufgabe inzwischen geändert. Bitte neu laden.")
            deferred = state["deferred"] = {k: v for k, v in state.get("deferred", {}).items()
                                            if k in active and v > now and k != form.id}
            if form.action == "remove" and item["source"] == "note":
                del notes[item["note"]]
            elif form.action == "defer" and item["priority"]:
                deferred[form.id] = now + control.load()["schedule"]["defer_days"] * clock.DAY
            elif form.action != "restore":
                raise control.Problem("Bitte die Aufgabe am zugehörigen Vorgang bearbeiten.")
        storage.save(state)
    return {"ok": True}
