#!/usr/bin/python3
"""Offline state-machine test for scanner_display.decide()."""
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "epd"))
import scanner_display as sd
sd.scanner_online = lambda now=None: True

TD = tempfile.mkdtemp(prefix="scanstatus-")
sd.STATUS_PATH = os.path.join(TD, "status.json")
sd.MP_DIR = os.path.join(TD, "mp")
os.makedirs(sd.MP_DIR)

T0 = 1000000.0
failures = []


def push(act, ph, ts=None, **kw):
    rec = {"ts": T0 if ts is None else ts, "action": act, "phase": ph}
    rec.update(kw)
    with open(sd.STATUS_PATH, "w") as fh:
        json.dump(rec, fh)


def touch(name):
    open(os.path.join(sd.MP_DIR, name), "w").close()


def rm(name):
    try:
        os.remove(os.path.join(sd.MP_DIR, name))
    except FileNotFoundError:
        pass


def check(label, ts, want):
    got = sd.decide(now=ts)
    ok = got["key"] == want
    print(("PASS " if ok else "FAIL ") + label + " -> " + got["key"] + ("" if ok else "  (want %s)" % want))
    if not ok:
        failures.append(label)


# idle
check("boot idle", T0, "idle|1")

# multipage: page 1 scanning
push("scan", "scanning", page=1)
touch("page-001.pnm")
check("scan p1 start (counted at start)", T0 + 1, "mp|1|2|1")
# page 1 done
rm("page-001.pnm"); touch("page-001.png")
push("scan", "page_done", page=1, pages=1)
check("p1 done", T0 + 2, "mp|1|2|1")
# p2 scanning - same screen, no redraw
push("scan", "scanning", page=2)
touch("page-002.pnm")
check("p2 scanning (counted at start)", T0 + 3, "mp|2|3|2")
# p2 done
rm("page-002.pnm"); touch("page-002.png")
push("scan", "page_done", page=2, pages=2)
check("p2 done", T0 + 4, "mp|2|3|2")
# COPY flush -> uploading
push("scan", "uploading", pages=2)
check("uploading -> batch screen (no SENDING page)", T0 + 5, "mp|2|3|2")
# uploaded
push("scan", "uploaded", pages=2)
rm("page-001.png"); rm("page-002.png")
check("uploaded", T0 + 6, "uploaded|2|" + time.strftime("%H:%M", time.localtime(T0 + 6)))
check("uploaded hold expired", T0 + 6 + 121, "idle|1")

# single copy flow
push("copy", "scanning", page=1)
check("copy scanning", T0 + 100, "single|copy|work")
push("copy", "encoding", page=1)
check("copy encoding (same)", T0 + 101, "single|copy|work")
push("copy", "uploading", page=1)
check("copy uploading keeps work screen", T0 + 102, "single|copy|work")
push("copy", "uploaded", page=1, ts=T0+103)
check("copy uploaded", T0 + 103, "single|copy|done|" + time.strftime("%H:%M", time.localtime(T0 + 103)))
check("copy done expired", T0 + 103 + 121, "idle|1")

# file done
push("file", "done", page=1, ts=T0+200)
check("file done", T0 + 200, "single|file|done|" + time.strftime("%H:%M", time.localtime(T0 + 200)))
# error screen
push("scan", "error", page=3, message="upload failed", detail="4 pages kept · auto retry", pages=4, ts=T0+300)
check("multipage error", T0 + 300, "error|SCAN BUTTON|upload failed|4 pages kept · auto retry")
check("error expired", T0 + 300 + 301, "idle|1")

# orphaned spool (no status): fallback mp screen
push("scan", "uploaded", pages=3, ts=T0)  # stale uploaded
touch("page-001.png"); touch("page-002.png")
check("orphan spool fallback", T0 + 10000, "mp|2|3|2")
rm("page-001.png"); rm("page-002.png")
check("back to idle", T0 + 10001, "idle|1")

print("FAILURES:", failures)
sys.exit(1 if failures else 0)
