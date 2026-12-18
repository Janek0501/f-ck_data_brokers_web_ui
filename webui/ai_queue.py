"""One suggestion per timer tick. The case is the durable job, never a copy of the mail."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from fuck_data_brokers import clock, mailtext, storage

from . import ai_live, cases, control, local_ai, ollama_manager


def waiting(state):
    return sorted((r for r in local_ai.open_cases(state)
                   if not mailtext.is_css_dump(r.get("excerpt", "")) and r.get("review") and r.get("sent_at") and cases.market_ok(state, r["broker"]) and (r.get("category") or cases.overdue(r)) and not r.get("pending")
                   and r.get("category") not in ("wants_id", "wants_details", "retention", "refused", "use_form", "extension", "bounced", "stranger", "unconfirmed", "moved", "unreadable", "delayed")
                   and r.get("ai_attempts", 0) < 3
                   and not cases.current_ai(state, r) and not r.get("draft_reply")),
                  key=lambda r: (r.get("due_at") or 2**48, r.get("sent_at") or 0, r["ref"]))


def active(cfg):
    return (cfg["schedule"]["enabled"] and not (storage.home() / "paused").exists()
            and cfg["ai"].get("enabled") and cfg["ai"].get("automatic"))


def summary(cfg, state):
    jobs = waiting(state) if cfg["ai"].get("automatic") and cfg["ai"].get("enabled") else []
    return {"running": bool(active(cfg)), "count": len(jobs), "refs": [r["ref"] for r in jobs],
            "ready": sum(bool(cases.prepared_ai(state, r)) for r in local_ai.open_cases(state)),
            "failed": sum(r.get("ai_attempts", 0) >= 3 for r in local_ai.open_cases(state)), "last": state.get("ai_status")}


def process(*, scheduled=False):
    import fcntl
    with (storage.home() / "ai-worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return
        return _process(scheduled=scheduled)


def _process(*, scheduled=False):
    cfg = control.load()
    if not active(cfg):
        return
    state = storage.load()
    if scheduled and state.get("ai_status", {}).get("at", 0) + cfg["schedule"]["ai_minutes"] * 60 > clock.now():
        return
    case = next((r for r in waiting(state) if r.get("ai_retry", 0) <= clock.now()), None)
    if not case:
        return
    ref = case["ref"]
    before = cases.revision(state, case)
    settings = local_ai.Settings.model_validate(cfg["ai"])
    if not local_ai.on_device(settings):
        return
    # Do not keep the global mail lock while waiting for the model.
    try:
        if settings.night_only and datetime.fromtimestamp(clock.now(), ZoneInfo(cfg["schedule"]["timezone"])).hour >= 6:
            raise local_ai.Deferred("KI-Nachtbetrieb wartet auf 00:00 Uhr.")
        configured = settings
        settings = ollama_manager.choose(settings, prefer_small=True) if settings.fallback and case.get("category") != "document" else ollama_manager.choose(settings)
        payload = local_ai.preview(settings, state, case, background=True)["payload"]
        with ai_live.origin("automatic"):
            try:
                answer = local_ai.analyze(settings, payload)
                if answer.get("entwurf") and cases.unsafe_reply(answer["entwurf"], state["profile"]):
                    raise control.Problem("KI-Entwurf enthält möglicherweise private Angaben.")
            except local_ai.Deferred:
                raise
            except control.Problem:
                if not configured.fallback:
                    raise
                # Only the two explicitly authorised, resource-checked CT models.
                other = ollama_manager.choose(configured, prefer_small=settings.model != configured.fallback)
                if other.model == settings.model:
                    raise
                settings = other
                payload = local_ai.preview(settings, state, case, background=True)["payload"]
                answer = local_ai.analyze(settings, payload)
                if answer.get("entwurf") and cases.unsafe_reply(answer["entwurf"], state["profile"]):
                    raise control.Problem("KI-Entwurf enthält möglicherweise private Angaben.")
        with_excerpt = bool(settings.automatic_excerpt and case.get("excerpt"))
        kind = "done"
        message = "Vorschlag mit maskiertem Auszug" if with_excerpt else "Vorschlag aus Status und Kategorie"
    except local_ai.Deferred as exc:
        kind, message = "waiting", str(exc)
    except control.Problem as exc:
        kind, message = "error", str(exc)
    with control.exclusive():
        latest, state = control.load(), storage.load()
        current = state["requests"].get(ref)
        if (not active(latest) or latest["ai"] != cfg["ai"] or not current
                or cases.revision(state, current) != before):
            return
        now = clock.now()
        previous = state.get("ai_status", {})
        if kind == "done":
            current.pop("ai_retry", None)
            current.pop("ai_attempts", None)
            current["ai_result"] = {**answer, "at": now, "model": settings.model,
                                    "with_excerpt": with_excerpt, "local": local_ai.on_device(settings),
                                    "source": cases.ai_source(state, current)}
        elif kind == "error":
            # A broken response should not starve other cases.
            current["ai_attempts"] = current.get("ai_attempts", 0) + 1
            current["ai_retry"] = now + (900, 3600, 14400)[min(current["ai_attempts"] - 1, 2)]
        if kind == "waiting" and previous.get("message") == message and previous.get("ref") == ref:
            return
        state["ai_status"] = {"at": now, "ref": ref, "kind": kind, "message": message}
        cases.log(state, "Lokale KI", message, kind != "error", ref=ref)
        storage.save(state)
