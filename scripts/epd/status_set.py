#!/usr/bin/python3
"""status_set.py — push scan-station display status.

Usage: status_set.py ACTION PHASE [key=value ...]

Writes /var/lib/scanner/display/status.json atomically (scripts run as saned;
the display daemon reads it as root). Never used as a hard dependency: callers
should ignore failures.
"""
import json
import os
import sys
import time

STATUS_DIR = "/var/lib/scanner/display"
STATUS_PATH = os.path.join(STATUS_DIR, "status.json")


def main(argv):
    if len(argv) < 3:
        print("usage: status_set.py ACTION PHASE [key=value ...]", file=sys.stderr)
        return 2
    rec = {"ts": time.time(), "action": argv[1], "phase": argv[2]}
    for kv in argv[3:]:
        key, sep, val = kv.partition("=")
        if not sep or not key:
            continue
        if val.lstrip("-").isdigit():
            rec[key] = int(val)
        else:
            rec[key] = val
    try:
        os.makedirs(STATUS_DIR, exist_ok=True)
        tmp = os.path.join(STATUS_DIR, "status.%d.tmp" % os.getpid())
        with open(tmp, "w") as fh:
            json.dump(rec, fh)
        os.replace(tmp, STATUS_PATH)
        return 0
    except Exception as exc:  # best effort only
        print("status_set: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
