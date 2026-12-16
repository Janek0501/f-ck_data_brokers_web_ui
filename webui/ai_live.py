"""Short-lived local subscribers. No event history or network listener."""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import socket
import stat
import time
from contextlib import contextmanager
from contextvars import ContextVar

from fuck_data_brokers import storage

source = ContextVar("ai_source", default="manual")
current = ContextVar("ai_session", default=None)
MAX_PACKET = 131072


@contextmanager
def origin(name):
    token = source.set(name)
    try:
        yield
    finally:
        source.reset(token)


def directory():
    root = storage.home()
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise PermissionError
    return root


@contextmanager
def listen(text):
    mode = "t" if text else "s"
    path = directory() / (".ai-" + mode + "-" + secrets.token_hex(6))
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.bind(str(path))
        try:
            path.chmod(0o600)
            sock.setblocking(False)
            yield sock
        finally:
            path.unlink(missing_ok=True)


async def events(text, seconds=1200):
    loop = asyncio.get_running_loop()
    until = loop.time() + seconds
    try:
        with listen(text) as sock:
            yield b'{"state":"ready"}\n'
            while (left := until - loop.time()) > 0:
                try:
                    data = await asyncio.wait_for(loop.sock_recv(sock, MAX_PACKET), min(10, left))
                except asyncio.TimeoutError:
                    yield b'{"state":"ping"}\n'
                else:
                    yield data + b"\n"
    except (OSError, AttributeError):
        yield b'{"state":"unavailable"}\n'


class Session:
    def __init__(self, settings, payload):
        self.model = settings.model
        self.prompt = str(payload.get("messages", [{}])[-1].get("content", ""))
        self.provider = settings.provider
        self.resources = {}
        self.timeout = settings.timeout_seconds
        self.context = settings.context if settings.provider == "ollama" else None
        self.started = time.monotonic()
        self.last = -1
        self.id = secrets.token_hex(6)

    def publish(self, state, content="", error=""):
        elapsed = time.monotonic() - self.started
        if state == "writing" and elapsed - self.last < .2:
            return
        self.last = elapsed
        event = dict(id=self.id, state=state, source=source.get(), model=self.model,
                     provider=self.provider, resources=self.resources, timeout=self.timeout, context=self.context,
                     elapsed=round(elapsed, 1), chars=len(content), error=error)
        try:
            root = directory()
            packets = {}
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
                sock.setblocking(False)
                for path in root.glob(".ai-[ts]-????????????"):
                    try:
                        info = path.lstat()
                        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
                            continue
                        text = path.name.startswith(".ai-t-")
                        if text not in packets:
                            fields = {}
                            if text and state not in ("failed", "deferred"):
                                fields = dict(prompt=self.prompt[:12000], truncated=len(self.prompt) > 12000,
                                              content=content[:18000])
                            packets[text] = json.dumps({**event, **fields}, ensure_ascii=False).encode()
                        if len(packets[text]) < MAX_PACKET:
                            sock.sendto(packets[text], str(path))
                    except ConnectionRefusedError:
                        path.unlink(missing_ok=True)
                    except OSError:
                        pass  # An observer must never delay inference.
        except (OSError, AttributeError, ValueError):
            pass


def writing(text):
    session = current.get()
    if session:
        session.publish("writing", text)

