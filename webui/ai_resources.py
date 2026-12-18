"""Admission checks for inference. A container's /proc is never labelled as PVE data."""
from __future__ import annotations

import json
import math
from pathlib import Path
import time

from fuck_data_brokers import clock

HOST_FILE = Path("/mnt/privacy-desk-host/status.json")
MAX_AGE = 90
CGROUP = Path("/sys/fs/cgroup")
MIB = 1024 * 1024


def host_sample():
    try:
        with HOST_FILE.open("rb") as stream:
            raw = stream.read(1025)
        if len(raw) > 1024:
            raise ValueError
        data = json.loads(raw)
        version, stamp, available, cpu = (data[key] for key in ("version", "at", "available_mib", "cpu_percent"))
        if (type(version) is not int or version != 1 or type(stamp) is not int or
                type(available) is not int or not 0 <= available <= 2**40 or
                type(cpu) not in (int, float) or not 0 <= cpu <= 100):
            raise ValueError
        age = clock.now() - stamp
        if not -5 <= age <= MAX_AGE:
            return None, "PVE-Messung veraltet oder Uhrzeit abweichend. Hostdienst prüfen."
        return {"age": max(0, age), "available_mib": available, "cpu_percent": cpu}, ""
    except FileNotFoundError:
        return None, "PVE-Messdatei fehlt. Nur-Lese-Mount und Hostdienst prüfen."
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return None, "PVE-Messdatei nicht lesbar oder ungültig."


def memory():
    fields = {}
    for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
        key, value = line.split(":", 1)
        if key in ("MemTotal", "MemAvailable"):
            fields[key] = int(value.split()[0]) * 1024
    available, total = fields["MemAvailable"], fields["MemTotal"]
    if not 0 <= available <= total or total <= 0:
        raise ValueError
    # In a namespaced LXC the cgroup root normally describes the whole CT.
    # Account for any tighter visible parent/service caps as well.
    groups = [CGROUP]
    if (CGROUP / "cgroup.controllers").exists():
        for row in Path("/proc/self/cgroup").read_text().splitlines():
            if row.startswith("0::/"):
                for part in Path(row[4:]).parts:
                    if part in ("..", ".", "/"):
                        break
                    groups.append(groups[-1] / part)
                break
    for group in groups:
        limit = group / "memory.max"
        if not limit.exists():
            continue
        value = limit.read_text().strip()
        if value == "max":
            continue
        cap = int(value)
        used = int((group / "memory.current").read_text())
        stats = dict(line.split() for line in (group / "memory.stat").read_text().splitlines())
        # Do not let cached pages of an unloaded model permanently close the queue.
        inactive = int(stats.get("inactive_file", 0))
        if min(used, inactive) < 0 or cap <= 0:
            raise ValueError
        total = min(total, cap)
        available = min(available, max(0, cap - max(0, used - inactive)))
    return {"available_mib": available // MIB, "total_mib": total // MIB}


def cpu_ticks():
    with Path("/proc/stat").open() as source:
        fields = source.readline().split()
    if not fields or fields[0] != "cpu" or len(fields) < 5:
        raise ValueError
    return sum(map(int, fields[1:9])), int(fields[4])


def local_sample():
    try:
        total, idle = cpu_ticks()
        result = memory()
        time.sleep(0.25)
        end, rest = cpu_ticks()
        if end <= total or not 0 <= rest - idle <= end - total:
            raise ValueError
        result["cpu_percent"] = math.ceil(100 * (end - total - rest + idle) / (end - total))
        return result
    except (OSError, ValueError, KeyError, IndexError):
        return None


def inspect(settings):
    local = local_sample()
    host, host_error = host_sample()
    reason = ""
    if settings.guard != "off":
        if not local:
            reason = "Lokale Linux-Messung nicht verfügbar."
        elif local["available_mib"] < settings.min_local_mib:
            reason = "Zu wenig RAM in der lokalen Umgebung."
        elif local["cpu_percent"] > settings.max_cpu:
            reason = "Lokale CPU-Auslastung zu hoch."
        elif settings.guard == "pve":
            if not host:
                reason = host_error
            elif host["available_mib"] < settings.min_host_mib:
                reason = "Zu wenig RAM auf dem PVE-Host."
            elif host["cpu_percent"] > settings.max_cpu:
                reason = "CPU-Auslastung des PVE-Hosts zu hoch."
    return {"ready": not reason, "reason": reason, "local": local, "host": host,
            "host_error": host_error, "max_age": MAX_AGE, "mode": settings.guard}


def ram_comparison(settings, report):
    result = {}
    if settings.guard == "off":
        return result
    for name, minimum in (("local", settings.min_local_mib), ("host", settings.min_host_mib)):
        if name == "host" and settings.guard != "pve":
            continue
        sample = report.get(name) or {}
        result[name] = {"available": sample.get("available_mib"), "minimum": minimum}
    return result
