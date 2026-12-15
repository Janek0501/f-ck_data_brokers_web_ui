"""Small, restart-safe scheduler. Times are local wall-clock slots, checkpoints are UTC epochs."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fuck_data_brokers import clock, errors, pages, roster, storage, tracker

from . import cases, control, local_ai
from .control import Problem

TASKS = {"inbox": "Posteingang", "daily": "Fristen", "weekly": "Wochenlauf", "refresh": "Brokerliste"}


def paused(cfg):
    return not cfg["schedule"]["enabled"] or (storage.home() / "paused").exists()


def slots(cfg, state, now):
    if paused(cfg):
        return {}
    plan = cfg["schedule"]
    zone = ZoneInfo(plan["timezone"])
    due = {}
    for task in ("inbox", "daily", "weekly"):
        job = state.get("jobs", {}).get(task, {})
        start = cfg.get("since", now)
        after = max(job.get("success", 0), start)
        if task == "inbox":
            if not plan["read_inbox"]:
                continue
            at = max(start, job.get("success", 0) + plan["inbox_minutes"] * 60)
        else:
            local = datetime.fromtimestamp(after, zone)
            hour, minute = map(int, plan["daily_time" if task == "daily" else "time"].split(":"))
            target = local.replace(hour=hour, minute=minute, second=0, microsecond=0, fold=0)
            if task == "weekly":
                target += timedelta(days=(plan["weekday"] - local.weekday()) % 7)
            if target.timestamp() <= after:
                target += timedelta(days=7 if task == "weekly" else 1)
            at = int(target.timestamp())
        due[task] = max(at, job.get("retry", 0))
    return due


def configure(cfg, state, schedule, complete=False):
    plan = schedule.model_dump(include=set(control.Schedule.model_fields))
    if plan["enabled"]:
        if not state.get("profile"):
            raise Problem("Zuerst das Datenschutzprofil speichern.")
        if plan["read_inbox"] or plan["send_automatically"]:
            control.credentials(cfg, state)
            if not cfg["mail"].get("verified") or cfg["mail"].get("error"):
                raise Problem("Bitte zuerst Gmail erfolgreich testen.")
        if plan["send_automatically"] and (not plan["read_inbox"] or state["profile"]["place"] != "eu"):
            raise Problem("Automatischer Versand setzt Postfachprüfung und ein EU-/EWR-Profil voraus.")
        if paused(cfg) or cfg["schedule"] != plan:
            cfg["since"] = clock.now()
    cfg["schedule"] = plan
    if complete:
        cfg["setup_complete"] = True
        cfg["migration"] = False
    control.save(cfg)
    if plan["enabled"]:
        (storage.home() / "paused").unlink(missing_ok=True)
    cases.log(state, "Zeitplan", "Automatik aktiviert" if plan["enabled"] else "Automatik pausiert")
    storage.save(state)
    return {"ok": True, **plan}


def refresh(state):
    if any(r.get("pending") for r in state["requests"].values()):
        raise Problem("Liste unverändert. Zuerst unklaren Versand klären.")
    result = roster.load_brokers(state)
    fallback = result.get("from", "").startswith("the list shipped")
    return f"{result['new']} neue Broker" + (" · lokale Liste als Ersatz" if fallback else "")


def check_cases(state, plan):
    queued = {m["ref"] for m in state.get("mail", [])}
    for r in state["requests"].values():
        if r.get("pending"):
            continue
        cases.adjust_due(r, plan)
        if r["ref"] in queued or (cases.overdue(r) and not r.get("standard")):
            r["review"] = True
        if r.get("standard") and r["state"] == "draft" and not cases.eligible(state, r, "request"):
            r["review"] = True


def ai_suggestions(cfg, state):
    settings = local_ai.Settings.model_validate(cfg["ai"])
    if not (settings.enabled and settings.automatic):
        return
    # Background mode never includes free text, even when enabled for manual reviews.
    settings.excerpts = False
    waiting = [r for r in local_ai.open_cases(state) if r.get("review") and r.get("category") and
               not r.get("ai_result") and not r.get("pending")]
    for r in waiting[:2]:
        if paused(cfg):
            break
        try:
            payload = local_ai.preview(settings, state, r)["payload"]
            r["ai_result"] = local_ai.analyze(settings, payload)
            cases.log(state, "Lokale KI", "Vorschlag aus Status und Kategorie", ref=r["ref"])
        except Problem:
            cases.log(state, "Lokale KI", "Vorschlag nicht verfügbar. Server und Modell prüfen.", False)
            break


def run(task="scheduled", *, confirm_send=None):
    with control.exclusive():
        cfg, state = control.load(), storage.load()
        plan, now = cfg["schedule"], clock.now()
        if task == "scheduled":
            control.write_json("heartbeat.json", {"at": now})
            todo = [key for key, when in slots(cfg, state, now).items() if when <= now]
        else:
            todo = (["inbox"] if plan["read_inbox"] else []) + ["daily", "weekly"] if task == "all" else [task]
        if not todo:
            return {"ok": True, "results": []}
        if not state.get("profile") and task != "refresh":
            raise Problem("Bitte zuerst das Profil einrichten.")
        auto = not paused(cfg) and plan["send_automatically"]
        may_send = auto and ("weekly" in todo or ("daily" in todo and plan["reminders"]))
        if may_send and confirm_send is False:
            raise Problem("Den manuellen Lauf mit Standardversand bitte bestätigen.")
        if may_send and "inbox" not in todo:
            todo.insert(0, "inbox")
        results = []
        polled = False
        for key in todo:
            if task == "scheduled" and paused(cfg):
                break
            if key not in TASKS:
                raise Problem("Aufgabe unbekannt.")
            try:
                if key == "inbox":
                    summary = f"{cases.poll(cfg, state)} neue Antworten"
                    polled = True
                elif key == "refresh":
                    summary = refresh(state)
                else:
                    check_cases(state, plan)
                    if key == "weekly":
                        summary = refresh(state)
                        made = cases.prepare(cfg, state)
                        waiting_forms = sum(r.get("via") == "form" and r["state"] == "draft"
                                            for r in state["requests"].values())
                        tracker.prepare_forms(state, max(0, plan["weekly_limit"] - waiting_forms))
                        pages.write_forms_page(state)
                        pages.write_send_page(state)
                        summary += f" · {made} neue Entwürfe"
                    else:
                        summary = f"{sum(cases.overdue(r) for r in state['requests'].values())} überfällig"
                    storage.save(state)
                    if auto and (key == "weekly" or plan["reminders"]):
                        if not polled or not plan["read_inbox"]:
                            raise Problem("Versand gesperrt. Postfachprüfung fehlgeschlagen.")
                        count = cases.dispatch(cfg, state, "request" if key == "weekly" else "reminder")
                        summary += f" · {count} versendet"
                ok = True
            except Exception as exc:
                # A failed SMTP handoff might already have been accepted.
                # Reload the durable marker, never save a stale memory snapshot.
                state = storage.load()
                ok = False
                summary = str(exc) if isinstance(exc, Problem) else {
                    "inbox": "Postfach nicht gelesen. Gmail-Zugang und Netzwerk prüfen.",
                    "refresh": "Quelle nicht erreichbar. Liste beibehalten.",
                }.get(key, "Lauf unterbrochen. Versandstatus und Verbindung prüfen.")
            job = state.setdefault("jobs", {}).setdefault(key, {})
            job.update(at=clock.now(), ok=ok, summary=summary)
            if ok:
                job.update(success=clock.now(), failures=0, retry=0)
            else:
                failures = job.get("failures", 0) + 1
                job.update(failures=failures, retry=clock.now() + [900, 3600, 14400, 43200][min(failures - 1, 3)])
            cases.log(state, TASKS[key], summary, ok)
            storage.save(state)
            results.append({"task": key, **job})
        if polled and not paused(cfg):
            ai_suggestions(cfg, state)
            storage.save(state)
        return {"ok": all(row["ok"] for row in results), "results": results}


def main():
    try:
        return 0 if run()["ok"] else 1
    except (errors.Oops, Problem, ValueError, OSError):
        logging.error("Privacy Desk blockiert. Sperre, Konfiguration und Zustand prüfen.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
