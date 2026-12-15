"""Opt-in model downloads. The browser cannot provide paths, endpoints or shell commands."""
from __future__ import annotations

import http.client
import json
import shutil
import threading
import time
from typing import Literal

from fuck_data_brokers import storage

from . import local_ai
from .control import Input, Problem

# Approximate download size, local threshold and host threshold, in MiB.
CATALOG = {"qwen2.5:3b": (1850, 3328, 5120), "qwen2.5:1.5b": (950, 2304, 4096)}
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
            deadline = time.monotonic() + 3600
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
    if shutil.disk_usage(storage.home()).free < (CATALOG[form.model][0] + 768) * 2**20:
        raise Problem("Zu wenig Speicherplatz für Download und Reserve.")
    with _LOCK:
        if _progress["state"] == "running":
            raise Problem("Ein Download läuft bereits.")
        _progress.clear()
        _progress.update(state="running", model=form.model, percent=0)
        threading.Thread(target=_pull, args=(form.model,), daemon=True).start()
        return dict(_progress)
