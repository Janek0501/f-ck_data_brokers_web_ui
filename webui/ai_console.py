"""CT terminal observer and synthetic local model probe."""
import argparse
import asyncio
import json
import sys
import time

from . import ai_live, ai_resources, control, local_ai, ollama_manager


def safe(value):
    return "".join(c if c.isprintable() or c == "\n" else "?" for c in str(value))


def memory(values):
    for name, sample in values.items():
        available, minimum = sample["available"], sample["minimum"]
        label = "PVE" if name == "host" else "CT"
        print(label, "RAM verfügbar", available if available is not None else "?", "MiB · Minimum", minimum, "MiB",
              "· fehlen " + str(minimum - available) + " MiB" if available is not None and available < minimum else "")


def check(model):
    if model:
        saved = local_ai.Settings.model_validate(control.load()["ai"])
        if model not in ollama_manager.CATALOG:
            raise control.Problem("Für den separaten Test ein installiertes Katalogmodell wählen.")
        _, local_min, host_min = ollama_manager.CATALOG[model]
        settings = saved.model_copy(update={"enabled": True, "provider": "ollama", "model": model,
                                            "min_local_mib": local_min, "min_host_mib": host_min,
                                            "context": 4096, "timeout_seconds": max(600, saved.timeout_seconds),
                                            "endpoint": "http://127.0.0.1:11434", "fallback": "",
                                            "guard": "pve" if saved.guard == "pve" else "local"})
        print("Separater Test am lokalen Ollama-Standardport mit Ressourcenschutz.")
    else:
        settings = local_ai.Settings.model_validate(control.load()["ai"])
        if not settings.enabled or not settings.model:
            raise control.Problem("Keine aktive KI gespeichert. Optional --check MODELL für Ollama im CT verwenden.")
        if not local_ai.on_device(settings):
            raise control.Problem("Diagnose nur für einen Modellserver im CT. Externe Ziele bleiben unberührt.")
    print("Anbieter", settings.provider, "· Modell", safe(settings.model), "· Port", local_ai.endpoint(settings)[2])
    print("Zeitlimit", settings.timeout_seconds, "s · Schutz", settings.guard, "· Kontext", settings.context)
    if ollama_manager.managed(settings):
        cap = ollama_manager.limits()["limit_mib"]
        print("Ollama-Dienstlimit (MiB)", "unbekannt" if cap is None else cap or "unbegrenzt")
    if settings.guard != "off":
        memory(ai_resources.ram_comparison(settings, ai_resources.inspect(settings)))
    print("Modellliste wird geprüft …", flush=True)
    names = local_ai.models(settings)
    print("Modell vorhanden", "ja" if settings.model in names else "nein", flush=True)
    if settings.model not in names:
        raise control.Problem("Bitte Modellbezeichnung und Download prüfen.")
    sample = {"law": "gdpr", "state": "sent", "category": "review", "body": ""}
    payload = local_ai.preview(settings, {"profile": {}}, sample)["payload"]
    print("Test mit erfundenem Fall und regulärer Antwortprüfung …", flush=True)
    with ai_live.origin("test"):
        local_ai.analyze(settings, payload)
    print("Erfolg · Antwortformat gültig.")


async def watch(text):
    if text:
        print("Vertraulich · Text kann im Terminalverlauf bleiben. Keine Ausgabe weitergeben.")
    labels = {"checking": "Prüfung", "running": "Modellanfrage", "writing": "Antwort",
              "failed": "Fehler", "deferred": "Verschoben", "done": "Fertig"}
    last = ""
    previous = ""
    async for packet in ai_live.events(text):
        row = json.loads(packet)
        stage = row["state"]
        if stage == "ready":
            print("Warte auf Privacy Desk · 20 Minuten · Ende mit Strg+C", flush=True)
            continue
        if stage == "unavailable":
            raise control.Problem("Live-Kanal nicht verfügbar. Datenverzeichnis und Zugriffsrechte prüfen.")
        if stage == "ping":
            continue
        if last != row["id"]:
            last, previous = row["id"], ""
            print("\n", time.strftime("%H:%M:%S"), safe(row["source"]), safe(row["model"]))
            if text and row.get("prompt"):
                print("Anfrage", safe(row["prompt"]), "…" if row["truncated"] else "")
        if stage in ("running", "deferred"):
            memory(row["resources"])
        if stage == "writing" and text:
            partial = row["content"]
            print(safe(partial[len(previous):]), end="", flush=True)
            previous = partial
            continue
        if stage != "writing" and previous:
            print()
        print(labels[stage], row["elapsed"], "s ·", row["chars"], "Zeichen", safe(row["error"]), flush=True)
        if stage == "done" and text:
            answer = json.loads(row["content"])
            print("Einschätzung", safe(answer["analyse"]))
            print("Entwurf", safe(answer["entwurf"]), flush=True)
    print("Live-Ansicht beendet.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--text", action="store_true", help="Auch Anfragen und Antworten anzeigen")
    group.add_argument("--check", nargs="?", const="", metavar="MODELL", help="Lokaler Funktionstest mit Testdaten")
    args = parser.parse_args()
    start = time.monotonic()
    try:
        if args.check is not None:
            check(args.check)
        else:
            asyncio.run(watch(args.text))
    except KeyboardInterrupt:
        return 0
    except control.Problem as exc:
        print("Hinweis", safe(exc))
        return 1
    except (OSError, ValueError):
        print("Zugriff oder Konfiguration prüfen.")
        return 1
    finally:
        if args.check is not None:
            print("Dauer", round(time.monotonic() - start, 1), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
