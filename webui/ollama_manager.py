"""Opt-in model downloads. The browser cannot provide paths, endpoints or shell commands."""
from __future__ import annotations

import http.client
import json
import shutil
from pathlib import Path
import threading
import time
from typing import Literal

from fuck_data_brokers import storage

from . import local_ai
from .control import Input, Problem

# Approximate download size, local threshold and host threshold, in MiB.
CATALOG = {
    "qwen2.5:3b": (1850, 3328, 5120),
    "qwen2.5:1.5b": (950, 2304, 4096),
    "qwen2.5:7b": (4500, 6656, 7936),
    "qwen2.5:14b": (8600, 11776, 14336),
    "qwen2.5:32b": (19100, 24576, 28672),
    "qwen2.5:72b": (44900, 53248, 61440),
    "qwen3:1.7b": (1350, 2560, 4096),
    "qwen3:4b": (2400, 4096, 6144),
    "qwen3:8b": (5000, 7168, 9216),
    "qwen3:14b": (8900, 12288, 15360),
    "qwen3:30b": (18200, 23552, 27648),
    "qwen3:32b": (19100, 24576, 28672),
    "gemma3:4b": (3250, 5120, 7168),
    "gemma3:12b": (7850, 11264, 14336),
    "gemma3:27b": (16300, 21504, 25600),
    "llama3.1:8b": (4700, 6912, 8704),
    "mistral-small3.2:24b": (14350, 19456, 23552),
}
MODEL_HOME = Path("/var/lib/privacy-desk-ollama")
LIMIT_FILE = Path("/sys/fs/cgroup/system.slice/privacy-desk-ollama.service/memory.max")


def limits():
    # The dedicated service has its own cgroup. Never assume an unreadable limit is unlimited.
    cap = None
    try:
        raw = LIMIT_FILE.read_text().strip()
        cap = 0 if raw == "max" else max(1, int(raw) // 2**20)
    except (OSError, ValueError):
        pass
    try:
        free = shutil.disk_usage(MODEL_HOME if MODEL_HOME.is_dir() else storage.home()).free // 2**20
    except OSError:
        free = None
    return {"limit_mib": cap, "free_mib": free}


def managed(settings):
    return settings.provider == "ollama" and local_ai.endpoint(settings) == ("http", "127.0.0.1", 11434)


def service_blocked(settings, cap):
    return bool(cap and settings.model in CATALOG and managed(settings)
                and CATALOG[settings.model][1] > cap)


def validate_fallback(settings, installed):
    if not settings.fallback:
        return
    if not (settings.automatic and managed(settings) and settings.guard != "off"
            and settings.model in CATALOG and settings.fallback in CATALOG
            and settings.fallback in installed and CATALOG[settings.fallback][1] < CATALOG[settings.model][1]):
        raise Problem("Für die Ausweichwahl zwei installierte Katalogmodelle und aktive Lastprüfung verwenden.")


def choose(settings, *, prefer_small=False):
    """Only automatic jobs may use an explicitly authorised smaller local model."""
    if not settings.fallback:
        return settings
    from . import ai_resources
    if not managed(settings):
        raise Problem("Für die Ausweichwahl zwei installierte Katalogmodelle und aktive Lastprüfung verwenden.")
    installed = local_ai.models(settings)
    validate_fallback(settings, installed)
    if settings.model not in installed:
        raise Problem("Bitte ein verfügbares lokales Modell auswählen.")
    cap = limits()["limit_mib"]
    for name in ((settings.fallback,) if prefer_small else (settings.model, settings.fallback)):
        _, ram, host = CATALOG[name]
        if name == settings.model:
            ram, host = max(ram, settings.min_local_mib), max(host, settings.min_host_mib)
        candidate = settings.model_copy(update=dict(model=name, fallback="", min_local_mib=ram, min_host_mib=host, context=min(settings.context, 4096) if name == settings.fallback else settings.context))
        if not service_blocked(candidate, cap) and ai_resources.inspect(candidate)["ready"]:
            return candidate
    raise local_ai.Deferred("Keines der freigegebenen Modelle hat ausreichend Ressourcen.")



_LOCK = threading.Lock()
_progress = {"state": "idle"}


class Pull(Input):
    model: str
    confirm: Literal[True]


def detect():
    settings = local_ai.Settings()
    try:
        models = local_ai.models(settings)
    except Problem:
        return {"online": False, "models": [], "loaded_mib": None}
    loaded = None
    try:
        items = local_ai.transport(settings, running=True).get("models")
        if isinstance(items, list) and all(isinstance(item, dict) and type(item.get("size")) is int
                                           and item["size"] >= 0 for item in items):
            loaded = sum(item["size"] for item in items) // 2**20
    except Problem:
        pass
    return {"online": True, "models": models, "loaded_mib": loaded}


def status():
    with _LOCK:
        return dict(_progress)


def update(**fields):
    with _LOCK:
        _progress.update(fields)


def _pull(model):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=90)
    try:
        with local_ai.single_model():
            conn.request("POST", "/api/pull", json.dumps({"model": model, "stream": True}),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError
            deadline = time.monotonic() + 12 * 3600
            largest = 0
            while time.monotonic() < deadline:
                line = response.readline(16385)
                if not line or len(line) > 16384:
                    raise ValueError
                row = json.loads(line)
                if not isinstance(row, dict) or "error" in row:
                    raise ValueError
                if row.get("status") == "success":
                    if model not in local_ai.models(local_ai.Settings()):
                        raise ValueError
                    update(state="done", percent=100)
                    return
                size, done = row.get("total"), row.get("completed")
                if type(size) is int and type(done) is int and 0 <= done <= size and size >= largest and size:
                    largest = size
                    update(percent=min(99, 100 * done // size))
            raise ValueError
    except Problem as exc:
        update(state="error", message=str(exc))
    except (OSError, ValueError, RecursionError, http.client.HTTPException):
        update(state="error", message="Download fehlgeschlagen. Ollama, Internet und freien Speicher prüfen.")
    finally:
        conn.close()


def start(form):
    if form.model not in CATALOG:
        raise Problem("Nur Modelle aus der lokalen Auswahlliste können geladen werden.")
    free = limits()["free_mib"]
    if free is None or free < CATALOG[form.model][0] + 768:
        raise Problem("Zu wenig Speicherplatz für Download und Reserve.")
    with _LOCK:
        if _progress["state"] == "running":
            raise Problem("Ein Download läuft bereits.")
        _progress.clear()
        _progress.update(state="running", model=form.model, percent=0)
        threading.Thread(target=_pull, args=(form.model,), daemon=True).start()
        return dict(_progress)
