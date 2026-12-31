#!/usr/bin/python3
"""scanner_display.py — scan-station e-paper status daemon (Waveshare epd2in13b_V4).

Data sources
  * /var/lib/scanner/display/status.json — written by the scan scripts through
    status_set.py at each milestone (scanning / page_done / uploading / ...).
  * /var/lib/scanner/mp — multipage spool (page-NNN.png = pages in the open batch).

The panel is a BWR 2.13" with a ~16 s full refresh, so this daemon is fully
event-driven: it renders a screen only when the desired screen changes, and each
screen is complete and static (no animation).
"""
import grp
import json
import os
import pwd
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image
import scanner_ui as ui

STATUS_DIR = "/var/lib/scanner/display"
STATUS_PATH = os.path.join(STATUS_DIR, "status.json")
MP_DIR = "/var/lib/scanner/mp"

DONE_HOLD = 120.0     # keep a "sent/saved" screen this long (new actions replace it at once)
ERROR_HOLD = 300.0    # keep an error screen this long
ACTIVE_MAX_AGE = 180.0   # scanning/encoding/page_done staleness guard (s)
UPLOAD_MAX_AGE = 900.0   # uploading staleness guard (s)
BLANK_AFTER = 180.0   # blank the panel to white after this long with nothing to report
POLL = 0.5

ACTION_TITLE = {"scan": "SCAN BUTTON", "copy": "COPY BUTTON", "file": "PDF BUTTON", "email": "E-MAIL BUTTON"}
VALID_ACTIONS = set(ACTION_TITLE)
VALID_PHASES = {"scanning", "encoding", "page_done", "uploading", "uploaded", "done", "error"}


def read_status():
    try:
        with open(STATUS_PATH) as fh:
            st = json.load(fh)
    except Exception:
        return None
    if not isinstance(st, dict):
        return None
    if st.get("action") not in VALID_ACTIONS or st.get("phase") not in VALID_PHASES:
        return None
    try:
        st["ts"] = float(st.get("ts", 0))
    except (TypeError, ValueError):
        return None
    return st


def _usb_scanner_present():
    """True when the CanoScan LiDE 200 (04a9:1905) is connected (bound to usb driver)."""
    try:
        names = os.listdir("/sys/bus/usb/devices")
    except OSError:
        return False
    for name in names:
        base = os.path.join("/sys/bus/usb/devices", name)
        try:
            with open(os.path.join(base, "idVendor")) as vh:
                if vh.read().strip() != "04a9":
                    continue
            with open(os.path.join(base, "idProduct")) as ph:
                if ph.read().strip() != "1905":
                    continue
        except OSError:
            continue
        # device dir can linger while unbound; "connected" requires the usb driver link
        if os.path.exists(os.path.join(base, "driver")):
            return True
    return False


_online_cache = [0.0, True]


def scanner_online(now=None):
    """Cached USB presence check (2 s) so decide() stays cheap."""
    now = time.time() if now is None else now
    if now - _online_cache[0] >= 2.0:
        _online_cache[0] = now
        _online_cache[1] = _usb_scanner_present()
    return _online_cache[1]


def mp_state():
    """Read the multipage spool.

    A page is counted as soon as its scan starts (page-NNN.pnm appears), so the
    display can refresh during the scan instead of waiting for it to finish.
    """
    done = []
    prog = []
    try:
        names = os.listdir(MP_DIR)
    except OSError:
        names = []
    for name in names:
        m = re.match(r"^page-(\d+)\.png$", name)
        if m:
            done.append(int(m.group(1)))
            continue
        m = re.match(r"^page-(\d+)\.pnm$", name)
        if m:
            prog.append(int(m.group(1)))
    both = set(done) | set(prog)
    last = max(both) if both else 0
    return {"count": len(both), "last": last, "next": last + 1, "open": bool(both)}


def hhmm(ts):
    return time.strftime("%H:%M", time.localtime(ts))


def mk(kind, *args):
    key = kind if not args else kind + "|" + "|".join(str(a) for a in args)
    return {"kind": kind, "args": args, "key": key}


def decide(now=None):
    """Pick the screen that should be visible right now."""
    now = time.time() if now is None else now
    st = read_status()
    mp = mp_state()
    act = st["action"] if st else None
    ph = st["phase"] if st else None
    age = (now - st["ts"]) if st else 1e9
    if age < 0:
        age = 0
    pages = int(st.get("pages", 0)) if st else 0

    # 1) errors stay visible for a while, regardless of action
    if st and ph == "error" and age < ERROR_HOLD:
        detail = str(st.get("detail", ""))
        if not detail and pages:
            detail = "%d pages kept" % pages
        return mk("error", ACTION_TITLE[act], str(st.get("message", "failed")), detail)

    # 2) multipage flow
    if act == "scan":
        if ph == "uploaded" and age < DONE_HOLD:
            return mk("uploaded", pages or mp["count"], hhmm(st["ts"]))
        # uploading: no "SENDING" page — keep showing the batch screen (spool
        # fallback below) until "SENT" lands; a failed upload shows the error screen.
        # scanning / page_done screens are derived straight from the spool below:
        # the page is counted as soon as page-NNN.pnm appears (= scan started), so
        # the 16 s refresh happens during the scan and page_done changes nothing.
        # fall through to fs-derived state

    # 3) single-page actions
    elif act in ("copy", "file", "email"):
        if ph in ("scanning", "encoding") and age < ACTIVE_MAX_AGE:
            return mk("single", act, "work")
        if ph == "uploading" and age < UPLOAD_MAX_AGE:
            return mk("single", act, "work")   # hold SCANNING… until SENT (no SENDING page)
        if ph in ("uploaded", "done") and age < DONE_HOLD:
            return mk("single", act, "done", hhmm(st["ts"]))
        # fall through

    # 4) fallback: multipage spool still has pages -> show the batch screen
    if mp["open"]:
        return mk("mp", mp["last"], mp["next"], mp["count"])
    return mk("idle", 1 if scanner_online(now) else 0)


def render(view):
    kind, args = view["kind"], view["args"]
    if kind == "blank":
        white = Image.new("1", (ui.W, ui.H), 255)
        return white, white.copy()
    if kind == "idle":
        return ui.render_idle(bool(args[0]) if args else True)
    if kind == "mp":
        return ui.render_mp(args[0], args[1], args[2])  # last, next, count
    if kind == "uploaded":
        return ui.render_uploaded(args[0], args[1])
    if kind == "error":
        return ui.render_error(args[0], args[1], args[2])
    if kind == "single":
        return ui.render_single(args[0], args[1], args[2] if len(args) > 2 else "")
    raise ValueError("unknown view %r" % (kind,))


def present(epd, black, red):
    """Draw a (black, red) image pair.  Rotated 180°: this HAT is mounted upside-down."""
    epd.init()
    b = black.transpose(Image.ROTATE_180)
    r = red.transpose(Image.ROTATE_180)
    epd.display(epd.getbuffer(b), epd.getbuffer(r))
    time.sleep(0.5)
    epd.sleep()


def _auto_send_seconds():
    try:
        with open("/etc/scanner/scan.env") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("MULTIPAGE_IDLE="):
                    return int(line.split("=", 1)[1])
    except Exception:
        pass
    return 60


def main():
    from waveshare_epd import epd2in13b_V4

    ui.AUTO_SEND = _auto_send_seconds()
    # the scan scripts run as saned; make sure they can write the status file
    try:
        os.makedirs(STATUS_DIR, exist_ok=True)
        os.chown(STATUS_DIR, pwd.getpwnam("saned").pw_uid, grp.getgrnam("scanner").gr_gid)
        os.chmod(STATUS_DIR, 0o775)
    except Exception as exc:
        print("warn: status dir setup: %s" % exc, flush=True)

    epd = epd2in13b_V4.EPD()
    shown = None
    # monotonic: the Pi has no RTC, the wall clock jumps forward when NTP syncs
    # after boot — a time.time() blank timer would expire instantly right then.
    last_active = time.monotonic()
    last_online = scanner_online()
    print("scanner_display: started (auto-send %ss, blank after %ss)" % (ui.AUTO_SEND, BLANK_AFTER), flush=True)
    while True:
        try:
            now = time.time()
            mono = time.monotonic()
            view = decide()
            online = scanner_online(now)
            if online != last_online:      # plug/unplug is activity too
                last_online = online
                last_active = mono
            if view["kind"] in ("idle", "blank"):
                if mono - last_active >= BLANK_AFTER:
                    view = mk("blank")     # white screen after 3 min quiet (burn-in guard)
            else:
                last_active = mono
        except Exception as exc:
            print("decide error: %s" % exc, flush=True)
            time.sleep(2)
            continue
        if view["key"] != shown:
            try:
                black, red = render(view)
                t0 = time.time()
                present(epd, black, red)
                shown = view["key"]
                print("shown %s (%.1fs)" % (view["key"], time.time() - t0), flush=True)
            except Exception as exc:
                print("display error: %s" % exc, flush=True)
                time.sleep(5)
                continue
        time.sleep(POLL)


if __name__ == "__main__":
    main()
