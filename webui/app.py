"""Authenticated local web interface for f*ck_data_brokers."""
from __future__ import annotations

import hmac
import logging
import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, ConfigDict, Field
from starlette.staticfiles import StaticFiles

from fuck_data_brokers import errors, laws, mcp_server, replies

log = logging.getLogger("privacy_desk")
BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
USERNAME = os.environ.get("FDB_WEB_USER", "admin")
PASSWORD = os.environ.get("FDB_WEB_PASSWORD", "")
if len(PASSWORD) < 20:
    raise RuntimeError("FDB_WEB_PASSWORD must be set to a random value of at least 20 characters")

security = HTTPBasic(auto_error=False)
app = FastAPI(title="Privacy Desk", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
SEND_TOOL = "fdb_send"


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arguments: dict[str, Any] = Field(default_factory=dict)
    confirm_send: bool = False


def require_auth(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, headers={"WWW-Authenticate": "Basic"})
    user_ok = hmac.compare_digest(credentials.username.encode(), USERNAME.encode())
    pass_ok = hmac.compare_digest(credentials.password.encode(), PASSWORD.encode())
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, headers={"WWW-Authenticate": "Basic"})
    return credentials.username


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    if request.url.path.startswith("/outbox/"):
        response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    else:
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", include_in_schema=False)
def index(_: str = Depends(require_auth)):
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health(_: str = Depends(require_auth)):
    return {"ok": True, "app": "privacy-desk"}


@app.get("/api/tools")
def tools(_: str = Depends(require_auth)):
    definitions = []
    for name, description, fields, required in mcp_server.TOOLS:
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
    return mcp_server.call_tool("fdb_status", {})


@app.post("/api/tools/{name}")
def run_tool(name: str, request: ToolRequest, _: str = Depends(require_auth)):
    definition = next((item for item in mcp_server.TOOLS if item[0] == name), None)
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
            if not 1 <= number <= 500:
                raise HTTPException(422, "Die Anzahl muss zwischen 1 und 500 liegen.")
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
    try:
        return {"ok": True, "result": mcp_server.call_tool(name, request.arguments)}
    except errors.Oops as exc:
        return {"ok": False, "error": str(exc)}
    except Exception:
        log.exception("Unexpected error while running tool %s", name)
        return {"ok": False, "error": "Unerwarteter interner Fehler. Details stehen im Dienstprotokoll."}



@app.post("/api/automation/run")
def run_automation_now(_: str = Depends(require_auth)):
    config = load_automation()
    if not config.get("gmail_address") or not config.get("app_password"):
        raise HTTPException(400, "Bitte zuerst Gmail-Zugangsdaten speichern.")
    os.environ.update({
        "FDB_SMTP_PASS": config["app_password"],
        "FDB_SMTP_USER": config["gmail_address"],
        "FDB_SMTP_HOST": "smtp.gmail.com",
        "FDB_SMTP_PORT": "587",
        "FDB_IMAP_HOST": "imap.gmail.com",
    })
    limit = max(1, min(int(config.get("weekly_limit", 20)), 20))
    try:
        routine = mcp_server.call_tool("fdb_routine", {"limit": str(limit), "read_inbox": "yes"})
        sending = mcp_server.call_tool("fdb_send", {"limit": str(limit)})
        result = {"ok": True, "routine": routine, "sending": sending}
        config["last_run"] = datetime.now(timezone.utc).isoformat()
        config["last_result"] = {"ok": True, "last_run": config["last_run"],
                                 "letters_written": routine.get("letters_written", 0),
                                 "sent": len(sending.get("sent", []))}
        save_automation(config)
        return result
    except Exception as exc:
        log.exception("Manual automation run failed")
        raise HTTPException(500, "Automatiklauf fehlgeschlagen: " + str(exc)[:300]) from None


@app.get("/api/requests")
def requests_view(query: str = Query(default="", max_length=120), page: int = Query(default=1, ge=1),
                  _: str = Depends(require_auth)):
    from fuck_data_brokers import storage, tracker
    with storage.one_at_a_time():
        state = storage.load()
        return tracker.listing(state, text=query, page=page, hide=False, size=50)


@app.get("/outbox/{page}", include_in_schema=False)
def outbox_page(page: str, _: str = Depends(require_auth)):
    if page not in {"send.html", "forms.html"}:
        raise HTTPException(404, "Seite nicht gefunden")
    from fuck_data_brokers import storage
    file = storage.outbox(page)
    if not file.is_file():
        raise HTTPException(404, "Noch keine Seite vorhanden. Bitte zuerst die passenden Entwürfe erstellen.")
    return FileResponse(file, media_type="text/html", headers={
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    })


@app.get("/api/profile")
def profile(_: str = Depends(require_auth)):
    from fuck_data_brokers import storage
    state = storage.load()
    return state.get("profile") or {}
