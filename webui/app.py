"""Authenticated local web interface for f*ck_data_brokers."""
from __future__ import annotations

import hmac
import os
import re
from datetime import date, datetime, time
from typing import Any, Literal
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field
from starlette.staticfiles import StaticFiles

from fuck_data_brokers import addresses, clock, errors, formcheck, inbound, laws, mailtext, mcp_server, person, records, replies, roster, storage, tracker
from . import ai_live, ai_resources, automation, cases, control, disclosures, local_ai, monitor, ollama_manager, tasks, views, web_auth
from .control import AutomationRequest, Input, Problem

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
require_auth = web_auth.require_auth
app = FastAPI(title="Privacy Desk", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
SEND_TOOL = "fdb_send"
# New CLI actions must be reviewed for the Web UI separately. In particular
# fdb_form_problem can queue a CLI follow-up outside our case approval workflow;
# fdb_telecom is a US/Canada-only CLI workflow with carrier-specific phone numbers.
WEB_TOOL_NAMES = frozenset({
    "fdb_status", "fdb_setup", "fdb_import_brokers", "fdb_add_broker", "fdb_find_brokers",
    "fdb_skip_brokers", "fdb_write_letters", "fdb_forms", "fdb_check_form",
    "fdb_form_demands_id", "fdb_send", "fdb_mark_sent", "fdb_check_inbox",
    "fdb_read_reply", "fdb_routine", "fdb_teach", "fdb_more", "fdb_apps",
    "fdb_business", "fdb_chase",
})

def web_tools():
    for name, description, fields, required in mcp_server.TOOLS:
        if name not in WEB_TOOL_NAMES:
            continue
        yield name, description, {k: v for k, v in fields.items() if k != "accept_warning" and not (name == "fdb_apps" and k == "on")}, required


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arguments: dict[str, Any] = Field(default_factory=dict)
    confirm_send: bool = False
    confirm_fetch: bool = False


@app.middleware("http")
async def security_headers(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        try:
            valid = (not origin or urlsplit(origin).netloc == request.headers.get("host"))
        except ValueError:
            valid = False
        if not valid or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
            return JSONResponse({"detail": "Fremder Ursprung abgewiesen."}, status_code=403)
        if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
            return JSONResponse({"detail": "JSON erforderlich."}, status_code=415)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", include_in_schema=False)
def index(request: Request):
    if not web_auth.signed_in(request):
        return RedirectResponse("/login", status_code=303)
    return FileResponse(STATIC / "index.html")


@app.get("/login", include_in_schema=False)
def login_page(request: Request):
    if web_auth.signed_in(request):
        return RedirectResponse("/", status_code=303)
    return FileResponse(STATIC / "login.html")


@app.post("/api/login")
def login(request: Request, response: Response, form: web_auth.Login):
    web_auth.login(request, response, form)
    return {"ok": True}


@app.post("/api/logout")
def logout(request: Request, response: Response, _: str = Depends(require_auth)):
    web_auth.logout(request, response)
    return {"ok": True}


@app.post("/api/account/password")
def change_password(request: Request, response: Response, form: web_auth.Change,
                    _: str = Depends(require_auth)):
    web_auth.change(request, response, form)
    return {"ok": True}


@app.get("/api/account")
def account(_: str = Depends(require_auth)):
    return {"username": web_auth.USERNAME, "session_hours": web_auth.SESSION_SECONDS // 3600}


@app.get("/api/health")
def health(_: str = Depends(require_auth)):
    return {"ok": True, "app": "privacy-desk"}


@app.get("/api/ha/status")
def ha_status(request: Request):
    # A dedicated read-only token never authenticates the rest of the app.
    token = os.environ.get("FDB_STATUS_TOKEN", "")
    supplied = request.headers.get("authorization", "")
    if len(token) < 32 or not hmac.compare_digest(supplied.encode(), ("Bearer " + token).encode()):
        raise HTTPException(401, "Status token required")
    desk = views.desk()
    return {"approvals": len(desk["approvals"]), "tasks": desk["tasks"]["active"],
            "waiting": desk["counts"]["waiting"], "held": desk["counts"]["held"],
            "timer": desk["system"]["timer"], "ai_failed": desk["ai_queue"]["failed"]}


@app.get("/api/tools")
def tools(_: str = Depends(require_auth)):
    definitions = []
    for name, description, fields, required in web_tools():
        choices = {}
        if "place" in fields:
            choices["place"] = [{"value": key, "label": value[0]} for key, value in laws.PLACES.items()]
        if "kind" in fields:
            choices["kind"] = [{"value": key, "label": key.replace("_", " ")}
                               for key in replies.MEANING if key != "unclear"]
        if "reply_only" in fields:
            choices["reply_only"] = [{"value": "", "label": "Nein (Standard)"}, {"value": "yes", "label": "Ja"}]
        if "undo" in fields:
            choices["undo"] = [{"value": "", "label": "Nicht wieder aufnehmen"}, {"value": "yes", "label": "Wieder aufnehmen"}]
        if "read_inbox" in fields:
            choices["read_inbox"] = [{"value": "", "label": "Nein"}, {"value": "yes", "label": "Ja, vorher Postfach prüfen"}]
        if "on" in fields:
            choices["on"] = [{"value": "", "label": "Nur Status anzeigen"},
                             {"value": "yes", "label": "Ja, einschließen"}, {"value": "no", "label": "Nein, ausschließen"}]
        definitions.append({
            "name": name, "description": description, "fields": fields, "required": required,
            "choices": choices, "requires_confirmation": name == SEND_TOOL,
        })
    return definitions


@app.get("/api/status")
def status_view(_: str = Depends(require_auth)):
    return tracker.status(storage.load())


@app.post("/api/tools/{name}")
def run_tool(name: str, request: ToolRequest, _: str = Depends(require_auth)):
    definition = next((item for item in web_tools() if item[0] == name), None)
    if definition is None:
        raise HTTPException(404, "Unbekannte Aktion")
    _, _, fields, required = definition
    unknown = set(request.arguments) - set(fields)
    if unknown:
        raise HTTPException(422, "Unbekannte Eingabefelder: " + ", ".join(sorted(unknown)))
    missing = [key for key in required if not str(request.arguments.get(key, "")).strip()]
    if missing:
        raise HTTPException(422, "Bitte Pflichtfelder ausfüllen: " + ", ".join(missing))
    for key, value in request.arguments.items():
        if not isinstance(value, (str, int, float, bool)) or len(str(value)) > 20000:
            raise HTTPException(422, f"Ungültiger oder zu langer Wert für {key}")
        value = str(value).strip()
        if key == "limit":
            try:
                number = int(value)
            except ValueError:
                raise HTTPException(422, "Die Anzahl muss eine ganze Zahl sein.") from None
            if not 1 <= number <= 9007199254740991:
                raise HTTPException(422, "Die Anzahl muss eine positive ganze Zahl sein.")
            value = str(number)
        if key == "place" and value not in laws.PLACES:
            raise HTTPException(422, "Bitte einen gültigen Rechtsraum auswählen.")
        if key == "kind" and value not in replies.MEANING:
            raise HTTPException(422, "Bitte eine gültige Antwortkategorie auswählen.")
        if key in {"reply_only", "undo", "read_inbox", "on"} and value not in {"yes", "no"}:
            raise HTTPException(422, f"Bitte für {key} Ja oder Nein auswählen.")
        request.arguments[key] = value
    if name == SEND_TOOL and not request.confirm_send:
        raise HTTPException(400, "Versand erfordert eine ausdrückliche Bestätigung.")

    if name == SEND_TOOL:
        raise HTTPException(409, "Versand bitte einzeln am Vorgang freigeben oder den Standardlauf verwenden.")
    if name == "fdb_check_form":
        if request.arguments.get("url") or not request.confirm_fetch:
            raise Problem("Nur die veröffentlichte Formularseite kann nach Bestätigung geprüft werden.")
    if name == "fdb_check_inbox":
        return {"ok": True, "result": automation.run("inbox")}
    if name == "fdb_import_brokers" and (storage.load().get("profile") or {}).get("place") == "eu":
        return {"ok": True, "result": automation.run("refresh", confirm_send=False)}
    if name == "fdb_routine" and (storage.load().get("profile") or {}).get("place") == "eu":
        return {"ok": True, "result": automation.run("all", confirm_send=False)}
    if name == "fdb_routine" and request.arguments.get("read_inbox") == "yes":
        if not automation.run("inbox")["ok"]:
            raise Problem("Postfachprüfung fehlgeschlagen.")
        request.arguments["read_inbox"] = "no"
    with control.exclusive():
        state = storage.load()
        refs = {part.strip().split(":")[0] for part in request.arguments.get("refs", "").split(",")}
        refs.add(request.arguments.get("ref", ""))
        if any(state["requests"].get(key, {}).get("state") == "cancelled" for key in refs):
            raise Problem("Aktion für diese Anfrage nicht möglich.")
        if any(r.get("pending") for r in state["requests"].values()):
            raise Problem("Zuerst den unklaren Versandstatus im betroffenen Vorgang prüfen.")
        if name == "fdb_write_letters" and (state.get("profile") or {}).get("place") == "eu":
            limit = int(request.arguments.get("limit", 20))
            match = request.arguments.get("match", "").casefold()
            keys = {k for k, b in state["brokers"].items() if cases.market_ok(state, k) and match in b["name"].casefold()}
            subset = dict(state, skip=list(set(state["brokers"]) - keys))
            made = tracker.prepare(subset, limit)
            storage.save(state)
            letters = [{"ref": r["ref"], "broker": state["brokers"][r["broker"]]["name"], "subject": r["subject"]} for r in made]
            return {"ok": True, "result": {"written": len(made), "letters": letters}}
        if name == "fdb_forms" and (state.get("profile") or {}).get("place") == "eu":
            plan = control.load()["schedule"]
            plan["form_limit"] = min(plan["form_limit"] if plan["form_limit"] is not None else plan["weekly_limit"], int(request.arguments.get("limit", 10)))
            match = request.arguments.get("match", "").casefold()
            subset = dict(state, skip=list(set(state.get("skip", [])) |
                                           {k for k, b in state["brokers"].items() if match not in b["name"].casefold()}))
            automation.fill_forms(subset, plan)
            storage.save(state)
            return {"ok": True, "result": {"forms": [{"ref": r["ref"], "broker": state["brokers"][r["broker"]]["name"]}
                    for r in state["requests"].values() if cases.form_ready(state, r)]}}
        if name == "fdb_check_form":
            r = lookup(state, request.arguments["ref"])
            published = addresses.form_url(cases.bundled().get(r["broker"], {}))
            if not published or published != formcheck.request_form(state, r):
                raise Problem("Nur die veröffentlichte Formularseite kann nach Bestätigung geprüft werden.")
            request.arguments["url"] = published
        if name == "fdb_read_reply":
            ref = request.arguments.get("ref") or replies.find_ref(state, request.arguments["text"])
            r = lookup(state, ref)
            if not r.get("sent_at"):
                raise Problem("Zuerst den Versand der Anfrage bestätigen.")
            kind = cases.record(state, {"ref": ref, "kind": "manual", "text": request.arguments["text"]})
            storage.save(state)
            return {"ok": True, "result": {"ref": ref, "kind": kind}}
        if name == "fdb_setup":
            raise Problem("Bitte Profil im Einrichtungsassistenten bearbeiten.")
        if name == "fdb_form_demands_id":
            r = lookup(state, request.arguments["ref"])
            if not cases.form_ready(state, r):
                raise Problem("Aktion für diese Anfrage nicht möglich.")
            if r["law"] == "gdpr":
                cases.require_id(r)
                storage.save(state)
                return {"ok": True, "result": {"ref": r["ref"], "kind": "wants_id",
                        "body": cases.suggestion(r, state["profile"].get("letter_language"))}}
        try:
            result = mcp_server.call_tool(name, request.arguments)
            if name in {"fdb_setup", "fdb_mark_sent", "fdb_form_demands_id", "fdb_chase", "fdb_routine"}:
                state = storage.load()
                automation.check_cases(state, control.load()["schedule"])
                storage.save(state)
            if isinstance(result, dict):
                # Suppress CLI instructions, profile fields and filesystem paths.
                for key in ("send_page", "forms_page", "page_for_the_person", "next", "tell_the_person"):
                    result.pop(key, None)
                if name == "fdb_forms":
                    for entry in result.get("forms", []):
                        entry.pop("enter", None)
            return {"ok": True, "result": result}
        except errors.Oops as exc:
            return {"ok": False, "error": "Eingaben und aktuellen Vorgang prüfen."}
        except Exception:
            return {"ok": False, "error": "Aktion fehlgeschlagen. Eingaben und Systemstatus prüfen."}


@app.get("/api/requests")
def requests_view(query: str = Query(default="", max_length=120), page: int = Query(default=1, ge=1),
                  _: str = Depends(require_auth)):
    state = storage.load()
    return tracker.listing(state, text=query, page=page, hide=False, size=50)


@app.get("/outbox/{page}", include_in_schema=False)
def outbox_page(page: str, _: str = Depends(require_auth)):
    if page not in {"send.html", "forms.html"}:
        raise HTTPException(404, "Seite nicht gefunden")
    raise HTTPException(410, "Bitte die geschützte Vorgangsansicht verwenden.")


@app.get("/api/profile")
def profile(_: str = Depends(require_auth)):
    state = storage.load()
    return state.get("profile") or {}


@app.exception_handler(RequestValidationError)
def validation_error(request, exc):
    if request.url.path in ("/api/login", "/api/account/password"):
        return JSONResponse({"detail": "Anmeldedaten prüfen. Neues Passwort: 8–128 Zeichen."}, 422)
    # FastAPI's default detail can echo the original input, including a secret.
    return JSONResponse({"detail": "Eingaben prüfen. Zeit als HH:MM, positive Anzahl und gültige Zeitzone verwenden."}, 422)


@app.exception_handler(Problem)
def controlled_error(_, exc):
    return JSONResponse({"detail": str(exc)}, 409)


@app.exception_handler(errors.Oops)
def state_error(_, exc):
    return JSONResponse({"detail": "Vorgang gesperrt. Bitte Datenbestand und laufende Aufgaben prüfen."}, 409)


api = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])


class UnmatchedDecision(Input):
    action: Literal["assign", "dismiss"]
    ref: str = Field(default="", max_length=32)
    confirm: bool = False


class RecoverMail(Input):
    ref: str = Field(max_length=32)
    subject: str = Field(default="", max_length=300)


@api.post("/inbox/recover")
def recover_mail(form: RecoverMail):
    with control.exclusive():
        cfg, state = control.load(), storage.load()
        request = state["requests"].get(form.ref)
        if not request or not request.get("sent_at") or request["state"] == "cancelled":
            raise Problem("Nur nach Antworten auf einen versendeten Vorgang suchen.")
        if len(state.get("unmatched_mail", [])) >= inbound.DISCOVERY_CAP:
            raise Problem("Zuerst offene Postfachhinweise bearbeiten.")
        _, value = control.credentials(cfg, state)
        before = {m["id"] for m in state.get("unmatched_mail", [])}
        missing = []
        found = inbound.inbox(state, password=value, gmail=control.imap, missing=missing,
                              recover_ref=form.ref, recover_subject=form.subject)
        if missing:
            raise Problem("Gmail-Posteingang nicht erreichbar.")
        for item in found:
            if item["kind"] == "candidate":
                cases.store_candidate(state, item)
        storage.save(state)
        queued = state.get("unmatched_mail", [])
        new = [m["id"] for m in queued if m["id"] not in before]
        subject = " ".join(form.subject.casefold().split())
        present = [m["id"] for m in queued if m["id"] in before and form.ref in m.get("candidates", [])
                   and (not subject or " ".join(m.get("local_subject", m.get("subject", "")).casefold().split()) == subject)]
        return {"ok": True, "found": len(found), "added": len(new), "ids": new + present}


@api.get("/inbox/message/{ident}")
def inbox_message(ident: str):
    if not re.fullmatch(r"[a-f0-9]{64}", ident):
        raise HTTPException(404, "Nachricht nicht gefunden.")
    entry = next((m for m in storage.load().get("inbox", []) if m.get("source_key") == ident), None)
    if entry is None:
        raise HTTPException(404, "Nachricht nicht gefunden.")
    return mailtext.preview_fields(entry, full=True)


@api.get("/inbox/unmatched/{ident}")
def unmatched_detail(ident: str):
    if not re.fullmatch(r"[a-f0-9]{64}", ident):
        raise HTTPException(404, "Nachricht nicht gefunden.")
    state = storage.load()
    entry = next((m for m in state.get("unmatched_mail", []) if m["id"] == ident), None)
    if entry is None:
        raise HTTPException(404, "Nachricht nicht gefunden.")
    return mailtext.preview_fields(entry, full=True)


@api.post("/inbox/unmatched/{ident}")
def decide_unmatched(ident: str, form: UnmatchedDecision):
    if not form.confirm or not re.fullmatch(r"[a-f0-9]{64}", ident):
        raise Problem("Zuordnung oder Ausblenden bitte bestätigen.")
    with control.exclusive():
        state = storage.load()
        cases.decide_candidate(state, ident, form.action, form.ref)
        storage.save(state)
    return {"ok": True}


@api.get("/desk")
def desk():
    return views.desk()


@api.get("/brokers")
def brokers():
    return views.brokers()


@api.get("/monitor")
def monitor_view():
    return monitor.view(storage.load())


@api.put("/monitor")
def monitor_save(form: monitor.WatchEdit):
    return monitor.configure(form)


@api.post("/monitor/check")
def monitor_check():
    return monitor.run(manual=True)


@api.post("/tasks")
def edit_task(form: tasks.Edit):
    return tasks.edit(form)


@api.post("/monitor/add")
def monitor_add(form: monitor.Finding):
    return monitor.record(form)


@api.post("/monitor/resolve")
def monitor_resolve(form: monitor.Resolve):
    return monitor.record(form)


@api.post("/monitor/prune")
def monitor_prune():
    return monitor.prune()


@api.post("/monitor/clear")
def monitor_clear():
    with control.exclusive():
        state = storage.load()
        state.pop("monitor", None)
        storage.save(state)
    return {"ok": True}


class Profile(Input):
    name: str = Field(min_length=1, max_length=160)
    email: str = Field(min_length=3, max_length=254)
    place: str
    email2: str = Field(default="", max_length=5200)
    alias_domain: str = Field(default="", max_length=180)
    city: str = Field(default="", max_length=120)
    region: str = Field(default="", max_length=120)
    country: str = Field(default="", max_length=120)
    reply_only: bool = False
    letter_language: Literal["de", "en"] = "en"


@api.post("/profile")
def save_profile(form: Profile):
    with control.exclusive():
        cfg, state = control.load(), storage.load()
        if not automation.paused(cfg) or any(r.get("pending") for r in state["requests"].values()):
            raise Problem("Erst die Automatik pausieren und unklaren Versand klären.")
        previous = state["profile"]
        form.email2 = disclosures.normalize_extra(form.email2, form.email)
        try:
            person.set_profile(state, **form.model_dump(exclude={"letter_language"}))
            state["profile"]["letter_language"] = form.letter_language
        except errors.Oops:
            raise Problem("Name, E-Mail-Adressen und Domain prüfen. Bei reiner Antwortadresse ist eine andere Suchadresse erforderlich.") from None
        if not state["brokers"]:
            roster.take(state, cases.bundled())
        if state["profile"] != previous:
            if not previous or previous["email"] != state["profile"]["email"]:
                state.pop("approved", None)
                state.pop("monitor", None)
            elif disclosures.profile_addresses(previous) != disclosures.profile_addresses(state["profile"]):
                monitor.remove_unknown_accounts(state)
            tracker.redraft(state)
            # Never silently change what a previous activation authorized.
            for r in state["requests"].values():
                if not r.get("sent_at") and r.pop("disclosure", None):
                    state.get("approved", {}).pop(r["broker"], None)
                if r.pop("supplement", None):
                    r.pop("draft_reply", None)
                    r["review"] = True
                if r.get("standard") and r["state"] not in replies.SETTLED:
                    r.update(standard="", review=True)
            cases.log(state, "Profil", "Datenschutzprofil gespeichert")
        storage.save(state)
    return {"ok": True}


class BrokerAction(Input):
    key: str
    skip: bool


@api.post("/brokers")
def broker_action(form: BrokerAction):
    with control.exclusive():
        state = storage.load()
        if form.key not in state["brokers"]:
            raise Problem("Unbekannter Broker.")
        skips = set(state.get("skip", []))
        if form.skip:
            skips.add(form.key)
            state.get("approved", {}).pop(form.key, None)
            refs = {r["ref"] for r in state["requests"].values() if r["broker"] == form.key}
            if any(state["requests"][ref].get("pending") for ref in refs):
                raise Problem("Bitte zuerst unklaren Versand klären.")
            records.clear_mail(state, lambda m: m["ref"] in refs, sent=False)
            for ref in refs:
                r = state["requests"][ref]
                if r["state"] == "draft" and not r["sent_at"]:
                    del state["requests"][ref]
                    for prior in state["requests"].values():
                        if prior.get("followup") == ref:
                            prior.pop("followup")
                            prior["review"] = True
        else:
            skips.discard(form.key)
        state["skip"] = sorted(skips)
        cases.log(state, "Broker", "Ausgeschlossen" if form.skip else "Wieder aufgenommen")
        storage.save(state)
    return {"ok": True}


class CatalogContact(Input):
    key: str
    recipient: str
    confirm: bool = False


@api.post("/brokers/contact")
def accept_catalog_contact(form: CatalogContact):
    if not form.confirm:
        raise Problem("Bitte den aktuellen Katalogkontakt bestätigen.")
    with control.exclusive():
        state = storage.load()
        current = state["brokers"].get(form.key)
        official = cases.bundled().get(form.key, {})
        from fuck_data_brokers import registry
        if not current or not registry.germany(official) or official.get("email") != form.recipient or official.get("category") not in ("broker", "business"):
            raise Problem("Kontakt nicht mehr aktuell.")
        if any(r["broker"] == form.key and (r.get("sent_at") or r.get("pending")) for r in state["requests"].values()):
            raise Problem("Bereits versandte Vorgänge behalten ihren bisherigen Empfänger.")
        current.update(official)
        state.get("approved", {}).pop(form.key, None)
        for r in state["requests"].values():
            if r["broker"] == form.key and r["state"] == "draft":
                r.update(standard="", review=True)
                r.pop("disclosure", None)
                r.pop("draft_reply", None)
                r.pop("ai_result", None)
        storage.save(state)
        return {"ok": True}


@api.post("/brokers/letter")
def broker_letter(form: disclosures.Selection):
    return disclosures.review(form)


class Permission(Input):
    key: str
    recipient: str
    allow: bool


@api.post("/brokers/approve")
def approve(form: Permission):
    with control.exclusive():
        state = storage.load()
        broker = state["brokers"].get(form.key)
        if not broker or not state.get("profile") or form.recipient != broker.get("email"):
            raise Problem("Empfänger geändert. Liste aktualisieren.")
        if form.allow:
            if state["profile"].get("reply_only") or views.channels(state)[form.key] not in ("available", "approved"):
                raise Problem("Empfänger nicht für die Automatik geeignet.")
            state.setdefault("approved", {})[form.key] = form.recipient
        else:
            state.get("approved", {}).pop(form.key, None)
            for request in state["requests"].values():
                if request["broker"] != form.key or request.get("sent_at") or not request.get("standard"):
                    continue
                if request.get("pending"):
                    raise Problem("Bitte zuerst unklaren Versand klären.")
                request.update(standard="", review=True)
                if request.pop("disclosure", None):
                    from fuck_data_brokers import templates
                    request["subject"], request["body"] = templates.minimal(request["ref"], state["profile"].get("letter_language"))
        cases.log(state, "Broker", "Empfänger freigegeben" if form.allow else "Freigabe zurückgenommen")
        storage.save(state)
    return {"ok": True}


@api.get("/mail")
def mail():
    return control.mail_view(control.load(), storage.load())


@api.post("/mail")
def save_mail(form: control.MailConfig):
    with control.exclusive():
        return control.test_mail(control.load(), storage.load(), form)


@api.post("/mail/test")
@api.post("/automation/test")
def test_mail():
    with control.exclusive():
        return control.test_mail(control.load(), storage.load())


@api.post("/mail/remove")
def remove_mail():
    with control.exclusive():
        cfg = control.load()
        cfg["schedule"]["enabled"] = False
        cfg["mail"] = {}
        control.save(cfg)
    return {"ok": True}


@api.get("/automation")
def automation_status():
    return views.summary(control.load(), storage.load())


@api.post("/automation")
def update_legacy(form: AutomationRequest):
    with control.exclusive():
        cfg, state = control.load(), storage.load()
        control.test_mail(cfg, state, control.MailConfig(address=form.gmail_address, app_password=form.app_password))
        return automation.configure(cfg, state, form, complete=True)


class Plan(control.Schedule):
    # Feature-branch clients without an explicit send flag remain draft-only.
    send_automatically: bool = False
    limit: int | None = Field(default=None, ge=1, le=9007199254740991)
    complete: bool = False


@api.put("/automation")
def update_schedule(form: Plan):
    if form.limit:
        form.weekly_limit = form.limit
    with control.exclusive():
        return automation.configure(control.load(), storage.load(), form, form.complete)


@api.post("/automation/pause")
def pause():
    # A running worker checks this durable switch before every new message.
    (storage.home() / "paused").touch(mode=0o600)
    control.sync_directory()
    return {"ok": True}


class Run(Input):
    task: Literal["all", "inbox", "daily", "weekly", "refresh"] = "all"
    confirm_send: bool = False


@api.post("/automation/run")
def run_now(form: Run):
    return automation.run(form.task, confirm_send=form.confirm_send)


@api.get("/automation/log")
def activity():
    return {"lines": storage.load().get("activity", [])}


@api.post("/ai/models")
def ai_models(form: local_ai.Settings):
    return {"models": local_ai.models(form)}


@api.post("/ai/resources")
def ai_resources_view(form: local_ai.Settings):
    report = ai_resources.inspect(form)
    if ollama_manager.managed(form):
        report.update(ollama_manager.limits())
        if ollama_manager.service_blocked(form, report["limit_mib"]):
            report.update(ready=False, reason="Ollama-Dienstlimit zu niedrig. Kleineres Modell oder höheres Limit wählen.")
    return report


@api.get("/ai/ollama")
def ollama_status():
    return {**ollama_manager.detect(), "download": ollama_manager.status()}


@api.post("/ai/pull")
def pull_ollama(form: ollama_manager.Pull):
    return ollama_manager.start(form)


@api.get("/ai/pull")
def pull_status():
    return ollama_manager.status()


class LiveMode(Input):
    text: bool = False


@api.post("/ai/live")
async def live_ai(form: LiveMode):
    return StreamingResponse(ai_live.events(form.text), media_type="application/x-ndjson",
                             headers={"X-Accel-Buffering": "no"})


@api.post("/ai/test")
def test_ai(form: local_ai.Settings):
    # Never use actual profile, messages or even the list of open cases for a probe.
    sample = {"law": "gdpr", "state": "sent", "category": "review", "body": ""}
    payload = local_ai.preview(form, {"profile": {}}, sample)["payload"]
    with ai_live.origin("test"):
        local_ai.analyze(form, payload)
    return {"ok": True}


@api.post("/ai/settings")
def ai_settings(form: local_ai.Settings):
    if form.enabled:
        local_ai.validate(form)
    with control.exclusive():
        cfg = control.load()
        cfg.update(ai=form.model_dump() if form.enabled else {}, ai_test=clock.now() if form.enabled else None)
        control.save(cfg)
    return {"ok": True}


def lookup(state, ref):
    r = state["requests"].get(ref)
    if not r:
        raise HTTPException(404, "Anfrage nicht gefunden.")
    return r


class Review(Input):
    ref: str = ""
    second: bool = False
    draft: str = Field(default="", max_length=8000)
    digest: str = ""


@api.post("/ai/preview")
@api.post("/ai/review")
def review(form: Review, request: Request):
    cfg, state = control.load(), storage.load()
    settings = local_ai.Settings(**cfg["ai"])
    if form.second:
        if not form.ref:
            raise Problem("Zweitmeinung nur für einen einzelnen Vorgang verfügbar.")
        settings = local_ai.secondary(settings)
    case = lookup(state, form.ref) if form.ref else None
    if case and case["state"] == "cancelled":
        raise Problem("Aktion für diese Anfrage nicht möglich.")
    data = local_ai.preview(settings, state, case, form.draft)
    if request.url.path.endswith("preview"):
        if not case:
            data["refs"] = [r["ref"] for r in local_ai.open_cases(state)]
        return data
    if not form.digest or not hmac.compare_digest(form.digest.encode(), data["digest"].encode()):
        raise Problem("Daten oder Einstellungen geändert. Bitte Vorschau neu öffnen.")
    before = cases.revision(state, case) if case else ""
    with ai_live.origin("second" if form.second else "manual"):
        answer = local_ai.analyze(settings, data["payload"])
    if (case and case.get("sent_at") and case.get("review") and not case.get("pending")
            and not case.get("draft_reply") and not form.second and local_ai.on_device(settings)):
        with control.exclusive():
            latest, fresh = control.load(), storage.load()
            current = fresh["requests"].get(form.ref)
            if (current and cases.revision(fresh, current) == before and latest["ai"] == cfg["ai"]):
                current.pop("ai_retry", None)
                current["ai_result"] = {**answer, "at": clock.now(), "model": settings.model,
                                        "with_excerpt": bool(settings.excerpts and case.get("excerpt")),
                                        "local": True, "source": cases.ai_source(fresh, current)}
                storage.save(fresh)
                answer = {**answer, "prepared": bool(cases.approval_message(latest, fresh, current))}
    return answer


@api.get("/cases/{ref}")
def detail(ref: str):
    state = storage.load()
    return views.case(state, lookup(state, ref))


class ApprovalMode(Input):
    confirm: bool = False


@api.post("/approvals/mode")
def approval_mode(form: ApprovalMode):
    if not form.confirm:
        raise Problem("Bitte die automatische Vorbereitung bestätigen.")
    with control.exclusive():
        cfg, state = control.load(), storage.load()
        settings = local_ai.Settings.model_validate(cfg["ai"])
        if not settings.enabled or not settings.model or not local_ai.on_device(settings):
            raise Problem("Bitte zuerst ein KI-Modell im CT einrichten.")
        # Explicit opt-in; keep all existing resource thresholds, model and cadence.
        cfg["ai"] = settings.model_copy(update={"automatic": True, "automatic_excerpt": True}).model_dump()
        plan = control.Schedule.model_validate({**cfg["schedule"], "enabled": True,
                                                "approval_only": True, "send_automatically": False,
                                                "scope": "catalog", "read_inbox": True})
        return automation.configure(cfg, state, plan)


class Approval(Input):
    digest: str = Field(min_length=64, max_length=64)
    confirm: bool = False


@api.get("/approvals/{ref}")
def approval_preview(ref: str):
    cfg, state = control.load(), storage.load()
    message = cases.approval_message(cfg, state, lookup(state, ref))
    if not message:
        raise Problem("Für diesen Vorgang liegt keine versandfertige E-Mail vor.")
    return message


@api.post("/approvals/{ref}")
def approve_mail(ref: str, form: Approval):
    if not form.confirm:
        raise Problem("Bitte den Versand dieser E-Mail bestätigen.")
    with control.exclusive():
        cfg, state = control.load(), storage.load()
        r = lookup(state, ref)
        message = cases.approval_message(cfg, state, r)
        if not message or not hmac.compare_digest(form.digest, message["digest"]):
            raise Problem("E-Mail oder Vorgang wurde geändert. Bitte erneut prüfen.")
        try:
            # Fresh inbox preflight invalidates a preview if a new reply arrived.
            cases.poll(cfg, state)
            storage.save(state)
            r = lookup(state, ref)
            updated = cases.approval_message(cfg, state, r)
            if not updated or not hmac.compare_digest(form.digest, updated["digest"]):
                raise Problem("Neue Antwort oder geänderter Vorgang. Bitte E-Mail erneut prüfen.")
            credentials = control.credentials(cfg, state)
            with control.smtp(*credentials) as server:
                delivered = cases.deliver(server, cfg, state, r, message["label"], message["body"],
                                          approve_ai=message["kind"] == "ai")
        except Problem:
            raise
        except Exception:
            raise Problem("Gmail-Versand unterbrochen. Status im Vorgang prüfen.") from None
        if not delivered:
            raise Problem("Adresse abgelehnt. Bitte Empfänger prüfen.")
        return {"ok": True}


@api.post("/forms/prepare")
def prepare_forms():
    with control.exclusive():
        state = storage.load()
        made = automation.fill_forms(state, control.load()["schedule"])
        if made:
            storage.save(state)
        return {"made": made}


class Decision(Input):
    action: Literal["save", "send", "done", "no_record", "wait", "extend", "deadline", "sent", "not_sent", "mark",
                    "verified", "reappeared", "minimal", "resume_form", "cancel", "restore", "needs_id"]
    revision: str
    body: str = Field(default="", max_length=8000)
    confirm: bool = False
    until: date | None = None


@api.post("/cases/{ref}")
def decide(ref: str, form: Decision):
    with control.exclusive():
        state, cfg = storage.load(), control.load()
        r = lookup(state, ref)
        if cases.revision(state, r) != form.revision:
            raise Problem("Anfrage inzwischen geändert. Bitte erneut öffnen.")
        action = form.action
        if action != "save" and not form.confirm:
            raise Problem("Bitte die Entscheidung bestätigen.")
        if r.get("pending"):
            if action == "sent":
                cases.finish(state, r, cfg["schedule"])
                return {"ok": True}
            if action != "not_sent":
                raise Problem("Zuerst im Gmail-Ordner „Gesendet“ nachsehen.")
            pending = r.pop("pending")
            if pending.get("new_reply") and r.pop("supplement", None):
                r.pop("draft_reply", None)
            r["review"] = True
        elif action in ("sent", "not_sent"):
            raise Problem("Kein ausstehender Versand.")
        elif action == "restore" and r["state"] == "cancelled":
            r.update(state=r.pop("prior_state"), review=True, standard="", disputed=r.pop("prior_disputed", False))
            r.pop("cancelled_at", None)
            if r["state"] == "draft" and not r.get("sent_at"):
                subset = dict(state, requests={ref: r})
                tracker.redraft(subset)
                if ref not in subset["requests"]:
                    raise Problem("Aktion für diese Anfrage nicht möglich.")
                r["owner"] = state["profile"]["email"].lower()
        elif r["state"] == "cancelled":
            raise Problem("Aktion für diese Anfrage nicht möglich.")
        elif action == "cancel" and not r.get("followup"):
            records.clear_mail(state, lambda item: item["ref"] == ref, sent=False)
            state.get("approved", {}).pop(r["broker"], None)
            r.update(prior_state=r["state"], prior_disputed=r.get("disputed", False), state="cancelled",
                     review=False, standard="", disputed=False, cancelled_at=clock.now())
            for key in ("draft_reply", "supplement", "ai_result", "ai_retry"):
                r.pop(key, None)
            if not r.get("sent_at") and r.pop("disclosure", None):
                from fuck_data_brokers import templates
                r["subject"], r["body"] = templates.minimal(ref, state["profile"].get("letter_language"))
        elif action == "needs_id" and r["law"] == "gdpr" and cases.form_ready(state, r):
            cases.require_id(r)
            storage.save(state)
            return {"ok": True}
        elif action == "resume_form" and r["state"] == "id_wall" and not r.get("sent_at"):
            r.update(state="draft", via="form", review=True, standard="")
            r.pop("category", None)
        elif action == "mark" and not cases.held(state, r) and (r["state"] in ("draft", "id_wall") or cases.form_ready(state, r)):
            if r.get("sent_at") and cases.form_ready(state, r):
                r.update(state="form", via="form", standard="")
                r.pop("category", None)
                r.pop("ai_result", None)
            if r["state"] == "id_wall":
                r.update(state="form", via="form")
                r.pop("category", None)
            tracker.mark_sent(state, [ref])
            if r.get("via") == "form" and r["law"] == "gdpr":
                r.update(due_at=cases.due_date(clock.now(), cfg["schedule"]["timezone"]), calendar_due=True)
            cases.adjust_due(r, cfg["schedule"])
            r.update(standard="", review=False)
        elif action == "minimal" and r["state"] == "draft" and not r.get("sent_at") and cases.minimal_case(state, r):
            from fuck_data_brokers import templates
            r.pop("disclosure", None)
            r["subject"], r["body"] = templates.minimal(ref, state["profile"].get("letter_language"))
            r.update(standard="", review=True, owner=state["profile"]["email"].lower())
        elif action == "save":
            if not form.body or not r.get("sent_at") or r["state"] in replies.SETTLED:
                raise Problem("Antworttext und offene Anfrage erforderlich.")
            if form.body != r.get("draft_reply"):
                r.pop("supplement", None)
            r.update(draft_reply=form.body, review=True)
        elif action == "send":
            if cfg["schedule"]["approval_only"]:
                raise Problem("Bitte die vollständige E-Mail im Freigabebereich bestätigen.")
            initial = r["state"] == "draft" and not r.get("sent_at")
            body = r["body"] if initial else r.get("draft_reply", "")
            if not body or (not initial and (not r.get("sent_at") or form.body != body)):
                raise Problem("Bitte den aktuellen Antworttext separat speichern und erneut prüfen.")
            if r.get("last_delivery", 0) > clock.now() - 60:
                raise Problem("Gerade erst gesendet. Bitte eine Minute warten.")
            try:
                credentials = control.credentials(cfg, state)
                with control.smtp(*credentials) as server:
                    delivered = cases.deliver(server, cfg, state, r, "request" if initial else "reply", body)
            except Problem:
                raise
            except Exception:
                raise Problem("Gmail-Versand unterbrochen. Status im Vorgang prüfen.") from None
            if not delivered:
                raise Problem("Adresse abgelehnt. Bitte Empfänger prüfen.")
            return {"ok": True}
        elif action == "deadline" and r.get("sent_at") and r["state"] not in replies.SETTLED:
            zone = ZoneInfo(cfg["schedule"]["timezone"])
            if not form.until or form.until < datetime.fromtimestamp(r["sent_at"], zone).date():
                raise Problem("Datum ab Versandtag wählen.")
            target = datetime.combine(form.until, time(23, 59, 59), tzinfo=zone)
            r.update(due_at=int(target.timestamp()), calendar_due=True)
        elif action in ("verified", "reappeared") and r["state"] in replies.SETTLED:
            if r.get("followup"):
                raise Problem("Dieser Vorgang hat bereits eine Folgeanfrage.")
            if action == "verified":
                r.update(verified_at=clock.now(), review=False, disputed=False)
            else:
                if not cases.minimal_case(state, r) or r["broker"] in state.get("skip", []):
                    raise Problem("Vorgang nicht für eine Folgeanfrage geeignet.")
                from fuck_data_brokers import templates
                new_ref = records.new_ref()
                subject, body = templates.minimal(new_ref, state["profile"].get("letter_language"))
                b = state["brokers"][r["broker"]]
                if new_ref in state["requests"] or any(x["broker"] == r["broker"] and x["state"] not in replies.SETTLED
                                                       for x in state["requests"].values()):
                    raise Problem("Es gibt bereits einen offenen Vorgang.")
                state["requests"][new_ref] = dict(ref=new_ref, broker=r["broker"], law=r["law"], state="draft",
                    subject=subject, body=body, sent_at=0, due_at=0, answers=[], review=True,
                    owner=state["profile"]["email"].lower(), **({} if b.get("email") else {"via": "form"}))
                r.update(followup=new_ref, review=False, disputed=False)
        elif action in ("done", "no_record", "wait", "extend") and r.get("sent_at") and not r.get("followup"):
            records.clear_mail(state, lambda item: item["ref"] == ref, sent=False)
            r.update(state=action if action in replies.SETTLED else "acknowledged", review=False, standard="", disputed=False)
            if action in replies.SETTLED:
                r.update(closed_at=clock.now(), evidence="manual")
            else:
                r.pop("closed_at", None)
                r.pop("evidence", None)
            r.pop("verified_at", None)
            if action == "extend":
                r.update(due_at=cases.due_date(r["sent_at"], cfg["schedule"]["timezone"], 3), calendar_due=True)
            r.pop("draft_reply", None)
            r.pop("supplement", None)
            r.pop("ai_result", None)
        else:
            raise Problem("Aktion für diese Anfrage nicht möglich.")
        note = {"cancel": "Vorgang beendet", "restore": "Zur Prüfung wieder geöffnet",
                "resume_form": "Formular erneut geöffnet", "minimal": "Minimierter Standardbrief erstellt", "verified": "Selbst nachgeprüft", "reappeared": "Wiedergefunden, Folgeentwurf erstellt",
                "deadline": "Antwortfrist angepasst", "save": "Antwortentwurf gespeichert", "not_sent": "Versand ausgeschlossen",
                "mark": "Manuell versendet", "done": "Löschung bestätigt", "no_record": "Kein Eintrag",
                "wait": "Antwort abwarten", "extend": "Verlängerung vermerkt"}[action]
        records.log(r, note)
        cases.log(state, "Entscheidung", note, ref=ref)
        storage.save(state)
        return {"ok": True}


@api.post("/system/updates")
def updates():
    return views.update_check()


app.include_router(api)
