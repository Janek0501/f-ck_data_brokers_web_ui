"""Independent systemd tasks. Background work can never send email."""
import logging
import sys

from . import ai_queue, control, monitor

def main():
    try:
        job = sys.argv[1]
        if job == "ai":
            ai_queue.process(scheduled=True)
        elif job == "monitor":
            monitor.run()
        else:
            return 2
        return 0
    except (control.Problem, OSError, ValueError):
        logging.warning("Hintergrundprüfung verschoben.")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
