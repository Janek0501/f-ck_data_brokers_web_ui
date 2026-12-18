"""Configuration, private storage and mail account checks shared by HTTP and systemd."""
from __future__ import annotations

import imaplib
import json
import os
import re
import smtplib
import ssl
import tempfile
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from fuck_data_brokers import clock, storage


class Problem(Exception):
    """Only fixed, user-facing messages. Never pass a server response here."""


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Schedule(Input):
    enabled: bool = False
    scope: Literal["approved", "catalog"] = "approved"
    custom_replies: bool = False
    approval_only: bool = True
    recheck_days: int = Field(default=90, ge=1, le=2000000)
    defer_days: int = Field(default=7, ge=1, le=2000000)
    batch_minutes: int = Field(default=0, ge=0, le=2147483647)
    deadline_minutes: int = Field(default=0, ge=0, le=2147483647)
    ai_minutes: int = Field(default=5, ge=1, le=2147483647)
    form_limit: int | None = Field(default=None, ge=0, le=9007199254740991)
    reminder_limit: int = Field(default=20, ge=0, le=9007199254740991)
    weekly_limit: int = Field(default=20, ge=1, le=9007199254740991)
    weekday: int = Field(default=6, ge=0, le=6)
    time: str = Field(default="03:15", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    timezone: str = Field(default="Europe/Berlin", max_length=64)
    read_inbox: bool = True
    inbox_minutes: int = Field(default=60, ge=1, le=2147483647)
    daily_time: str = Field(default="08:00", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    send_automatically: bool = False
    reminders: bool = True

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Zeitzone unbekannt") from None
        return value


class AutomationRequest(Schedule):
    gmail_address: str = Field(min_length=6, max_length=254)
    app_password: SecretStr | None = Field(default=None, max_length=100)


class MailConfig(Input):
    provider: Literal["gmail"] = "gmail"
    address: str = Field(min_length=6, max_length=254)
    smtp_user: str = ""
    app_password: SecretStr | None = Field(default=None, max_length=100)
    smtp_host: Literal["smtp.gmail.com"] = "smtp.gmail.com"
    smtp_port: Literal[465, 587] = 465
    imap_host: Literal["imap.gmail.com"] = "imap.gmail.com"


_MUTEX = threading.RLock()


@contextmanager
def exclusive():
    # The CLI's nested lock counter is process-wide. Always take the thread
    # mutex first and additionally fail closed if the CT cannot lock files.
    if not _MUTEX.acquire(blocking=False):
        raise Problem("Ein Vorgang läuft bereits. Bitte einen Moment warten.")
    try:
        import fcntl
        with (storage.home() / "desk.lock").open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Problem("Ein Lauf ist aktiv oder die Dateisperre ist nicht verfügbar.") from None
            with storage.one_at_a_time(wait=0):
                yield
    finally:
        _MUTEX.release()


def read_json(name):
    try:
        raw = (storage.home() / name).read_bytes()
        value = json.loads(Vault.decode(name, raw) if name == "desk.json" else raw)
        if not isinstance(value, dict):
            raise ValueError
        return value
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise Problem("Konfiguration beschädigt. Bitte Sicherung prüfen. Versand bleibt gesperrt.") from None


def write_json(name, data):
    target = storage.home() / name
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode()
    Vault.replace(target, Vault.encode(name, raw) if name == "desk.json" else raw)


def sync_directory():
    fd = os.open(storage.home(), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def cipher(create=False):
    key = os.environ.get("FDB_SECRET_KEY")
    path = storage.home() / ".desk.key"
    if not key:
        if create and not path.exists() and not (storage.home() / ".sealed").exists():
            with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "wb") as file:
                file.write(Fernet.generate_key())
                file.flush()
                os.fsync(file.fileno())
        if not path.is_file():
            raise Problem("Schlüssel fehlt. Bitte CT-Konfiguration wiederherstellen.")
        key = path.read_bytes().strip()
    try:
        return Fernet(key)
    except (ValueError, TypeError):
        raise Problem("Ungültiger Schlüssel. Datensicherung prüfen.") from None


_importing = ContextVar("offline_migration", default=False)


@contextmanager
def _offline_import():
    token = _importing.set(True)
    try:
        yield
    finally:
        _importing.reset(token)


class Vault:
    """Keep local profiles, history, drafts, monitor settings and fallback copies private."""
    header = b"PD1."

    @classmethod
    def encode(cls, purpose, raw):
        return cls.header + cipher(True).encrypt(purpose.encode() + b"\0" + raw)

    @classmethod
    def decode(cls, purpose, raw):
        if not raw.startswith(cls.header):
            if _importing.get() and not (storage.home() / ".sealed").exists():
                return raw  # Initial, offline import from the previous release.
            raise Problem("Unverschlüsselte Daten nach der Migration. Wiederherstellung prüfen.")
        try:
            data = cipher().decrypt(raw[len(cls.header):])
        except InvalidToken:
            raise Problem("Daten oder Schlüssel ungültig. Automatik gesperrt.") from None
        prefix = purpose.encode() + b"\0"
        if not data.startswith(prefix):
            raise Problem("Datei verwechselt. Wiederherstellung prüfen.")
        return data[len(prefix):]

    @staticmethod
    def replace(target, data):
        fd, path = tempfile.mkstemp(dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(path, target)
            sync_directory()
        finally:
            Path(path).unlink(missing_ok=True)

    @classmethod
    def migrate_files(cls):
        root = storage.home()
        if (root / ".sealed").exists():
            return
        out = root / "outbox"
        if out.is_symlink():
            raise Problem("Alten Postausgang vor der Migration prüfen.")
        files = [(root / n, "state") for n in ("state.json", "state.bak", "state.tmp")]
        files += [(p, "archive") for p in out.glob("*") if p.suffix.lower() in (".eml", ".html")]
        files.append((root / "automation-state.json", "archive"))
        for path, purpose in files:
            if path.is_symlink():
                raise Problem("Alten Postausgang vor der Migration prüfen.")
            if path.is_file():
                raw = cls.decode(purpose, path.read_bytes())
                cls.replace(path, cls.encode(purpose, raw))
        cls.replace(root / ".sealed", b"PD1")


storage.codec = Vault


def save(cfg):
    write_json("desk.json", cfg)


def load():
    cfg = read_json("desk.json")
    if not cfg:
        if (storage.home() / "desk.json").exists():
            raise Problem("Leere Konfiguration. Bitte Sicherung prüfen.")
        return {"version": 1, "schedule": Schedule().model_dump(), "mail": {}, "ai": {}}
    if cfg.get("version") != 1:
        raise Problem("Unbekannte Konfigurationsversion. Bitte Installation prüfen.")
    cfg["schedule"] = Schedule.model_validate(cfg["schedule"]).model_dump()
    return cfg


def migrate():
    """Run offline as the service user, after taking the CT backup."""
    with exclusive(), _offline_import():
        storage.load()
        cfg = load()
        if (storage.home() / "desk.json").exists():
            if cfg["mail"].get("token"):
                decrypt(cfg["mail"])
            if not (storage.home() / ".sealed").exists():
                # Legacy activations did not include these disclosure choices.
                cfg["schedule"].update(enabled=False, scope="approved", custom_replies=False)
                cfg["migration"] = True
            if not cfg.get("germany_workflow"):
                cfg["schedule"].update(approval_only=True, send_automatically=False)
                if (storage.home() / ".sealed").exists() and cfg["schedule"]["enabled"]:
                    cfg["schedule"]["scope"] = "catalog"
                    cfg["prepare_on_upgrade"] = True
                cfg["germany_workflow"] = True
                # Only tune the explicitly known managed models. Preserve other providers/guards.
                from . import local_ai, ollama_manager
                ai = local_ai.Settings.model_validate(cfg["ai"])
                if ai.enabled and ai.model in ("qwen2.5:3b", "qwen2.5:7b") and ollama_manager.managed(ai):
                    ai = ai.model_copy(update={"context": min(ai.context, 4096),
                                               "timeout_seconds": max(ai.timeout_seconds, 600)})
                    if ai.automatic and ai.model == "qwen2.5:7b" and not ai.fallback and ai.guard != "off":
                        try:
                            if "qwen2.5:3b" in local_ai.models(ai):
                                ai = ai.model_copy(update={"fallback": "qwen2.5:3b"})
                        except Problem:
                            pass  # Existing model remains selected if Ollama is offline.
                    cfg["ai"] = ai.model_dump()
                # Existing history is retained. The next batch refreshes the curated catalog.
            save(cfg)
            Vault.migrate_files()
            return
        old = read_json("automation.json")
        plan = old or read_json("automation-config.json")
        mail = old if old.get("app_password") else read_json("mail-config.json")
        if plan or mail:
            cfg["schedule"] = Schedule(
                weekly_limit=min(int(plan.get("weekly_limit", plan.get("limit", 20))), 20),
                weekday=plan.get("weekday", 6),
                time=plan.get("time", "%02d:%02d" % (plan.get("hour", 3), plan.get("minute", 15))),
                timezone=plan.get("timezone", "Europe/Berlin"),
                read_inbox=plan.get("read_inbox", True), send_automatically=False
            ).model_dump()
            cfg["migration"] = True
            cfg["previous_run"] = plan.get("last_run") or read_json("automation-state.json").get("last_run")
            address = mail.get("gmail_address") or mail.get("address", "")
            if mail.get("app_password"):
                cfg["mail"] = encrypted(address.lower(), mail["app_password"].replace(" ", ""))
        save(cfg)
        # Removal happens only after successful write and decryption. Retain the
        # originals in the installer backup outside the service's data directory.
        if cfg["mail"]:
            decrypt(load()["mail"])
        for name in ("automation.json", "mail-config.json", "automation-config.json"):
            (storage.home() / name).unlink(missing_ok=True)
        Vault.migrate_files()


def encrypted(address, value):
    return {"address": address, "token": cipher(True).encrypt(value.encode()).decode()}


def decrypt(mail):
    try:
        return cipher().decrypt(mail["token"].encode()).decode()
    except (InvalidToken, KeyError, ValueError):
        raise Problem("App-Passwort nicht lesbar. Schlüssel prüfen oder Zugang neu einrichten.") from None


def matches(profile, address):
    return bool(profile and not profile.get("alias_domain") and
                profile.get("email", "").strip().lower() == address and
                re.fullmatch(r"[a-z0-9][a-z0-9.+_-]{0,63}@(gmail|googlemail)\.com", address))


def credentials(cfg, state):
    mail = cfg["mail"]
    address = mail.get("address", "")
    if not mail.get("token") or not matches(state.get("profile"), address):
        raise Problem("Gmail einrichten und Profiladresse abgleichen. Catch-all bleibt manuell.")
    return address, decrypt(mail)


@contextmanager
def smtp(address, value):
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, local_hostname="localhost",
                          timeout=25, context=ssl.create_default_context()) as server:
        server.login(address, value)
        yield server


def imap():
    return imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=ssl.create_default_context(), timeout=25)


def test_mail(cfg, state, form=None):
    if form:
        address = form.address.lower()
        if (form.smtp_user and form.smtp_user.lower() != address) or not matches(state.get("profile"), address):
            raise Problem("Gmail und Profil müssen dieselbe Gmail-Adresse ohne Catch-all verwenden.")
        value = form.app_password.get_secret_value().replace(" ", "") if form.app_password else ""
        if not value:
            address, value = credentials(cfg, state)
        if not re.fullmatch("[a-zA-Z0-9]{16}", value):
            raise Problem("Google-App-Passwort mit 16 Zeichen eingeben. Leerzeichen werden entfernt.")
    else:
        address, value = credentials(cfg, state)
    stage = "SMTP"
    try:
        with smtp(address, value):
            pass
        stage = "IMAP"
        with imap() as box:
            box.login(address, value)
            if box.select("INBOX", readonly=True)[0] != "OK":
                raise imaplib.IMAP4.error
    except Exception as exc:
        same = cfg["mail"].get("address") == address
        if same and (not form or not form.app_password):
            cfg["mail"]["error"] = stage
            save(cfg)
        if isinstance(exc, (smtplib.SMTPAuthenticationError, imaplib.IMAP4.error)):
            raise Problem(f"Gmail lehnt {stage} ab. Zwei-Faktor-Anmeldung, App-Passwort und Kontoberechtigungen prüfen.") from None
        raise Problem(f"{stage} konnte keine sichere Verbindung herstellen. DNS, Uhrzeit und Netzwerk prüfen.") from None
    cfg["mail"] = {**encrypted(address, value), "verified": clock.now()}
    save(cfg)
    return {"ok": True, "smtp": True, "imap": True, "message": "Gmail erfolgreich geprüft. Keine Testmail verschickt."}


def mail_view(cfg, state):
    mail = cfg["mail"]
    address = mail.get("address", "")
    return {"address": address, "configured": bool(mail.get("token")), "verified": mail.get("verified"),
            "sender_matches": matches(state.get("profile"), address), "error": mail.get("error", ""),
            "provider": "gmail", "password_saved": bool(mail.get("token")), "tuta_supported": False}


if __name__ == "__main__":
    migrate()
