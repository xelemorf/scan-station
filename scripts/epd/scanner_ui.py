#!/usr/bin/python3
"""scanner_ui.py — scan-station status screens for Waveshare epd2in13b_V4 (250x122 BWR).

All drawing is done on a landscape 250x122 canvas (as the user sees it); the
daemon rotates 180 before handing the buffer to the driver (this mounting is
upside-down relative to the panel's native orientation).

A "screen" is (black_image, red_image), both PIL mode '1', 255=white.
In the red image, a 0 bit renders RED on the panel.
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 250, 122
AUTO_SEND = 60  # seconds of quiet before a multipage batch auto-sends (set from scan.env)

_FONT_FILES = {
    "bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "reg": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
}
_font_cache = {}


def F(kind, size):
    key = (kind, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(_FONT_FILES[kind], size)
    return _font_cache[key]


class Canvas:
    def __init__(self):
        self.black = Image.new("1", (W, H), 255)
        self.red = Image.new("1", (W, H), 255)
        self.b = ImageDraw.Draw(self.black)
        self.r = ImageDraw.Draw(self.red)

    # --- helpers ---------------------------------------------------------
    def tw(self, s, font):
        box = self.b.textbbox((0, 0), s, font=font)
        return box[2] - box[0]

    def header(self, left, right=""):
        """Inverted (black) header bar with white text."""
        self.b.rectangle((0, 0, W - 1, 21), fill=0)
        f = F("bold", 12)
        self.b.text((6, 2), left, font=f, fill=255)
        if right:
            self.b.text((W - 6 - self.tw(right, f), 2), right, font=f, fill=255)

    def header_offline(self):
        """Black header bar: 'Scanner:' white, 'Offline' and 'ERROR' in red."""
        self.b.rectangle((0, 0, W - 1, 21), fill=0)
        f = F("bold", 12)
        self.b.text((6, 2), "Scanner:", font=f, fill=255)
        x = 6 + self.tw("Scanner:", f) + 4
        self.red_on_header((x, 2), "Offline", f)
        right = "ERROR"
        self.red_on_header((W - 6 - self.tw(right, f), 2), right, f)

    def red_on_header(self, xy, s, font):
        """Red text on the dark header bar (clears the black under the glyphs)."""
        mask = Image.new("1", (W, H), 0)
        ImageDraw.Draw(mask).text(xy, s, font=font, fill=255)
        self.black.paste(255, (0, 0), mask)
        self.red.paste(0, (0, 0), mask)

    def text(self, xy, s, font, fill=0, red=False):
        if red:
            self.r.text(xy, s, font=font, fill=0)
        else:
            self.b.text(xy, s, font=font, fill=fill)

    def center(self, y, s, font, red=False, fill=0):
        x = (W - self.tw(s, font)) // 2
        self.text((x, y), s, font, fill=fill, red=red)

    def line(self, y, x0=4, x1=W - 5):
        self.b.line((x0, y, x1, y), fill=0)


# ---------------------------------------------------------------------------
# Screen renderers.  Each takes simple data and returns (black, red).
# ---------------------------------------------------------------------------

def render_idle(online=True):
    c = Canvas()
    if online:
        c.header("Scanner: Online", "READY")
    else:
        c.header_offline()
    rows = [
        ("COPY BUTTON",  "Single page \u00b7 Paperless"),
        ("SCAN BUTTON",  "Multi page \u00b7 Paperless"),
        ("PDF BUTTON",   "Black & white file \u00b7 Fileshare"),
        ("E-MAIL BUTTON", "Color file \u00b7 Fileshare"),
    ]
    y = 27
    fl = F("bold", 10)
    fd = F("reg", 10)
    for label, desc in rows:
        c.text((6, y), label, fl, fill=0)
        c.text((100, y), desc, fd, fill=0)
        y += 24
    return c.black, c.red


def render_mp(last, next_page, count=None):
    """Multipage batch screen: last scanned page (red) + next page (black)."""
    count = last if count is None else count
    c = Canvas()
    c.header("SCAN BUTTON", ("%d PAGES" % count) if count else "BATCH")
    fcap = F("bold", 9)
    fbig = F("bold", 46)
    # left block
    c.text((8, 25), "LAST SCANNED", fcap, fill=0)
    if last > 0:
        c.text((8, 35), str(last), fbig, red=True)
    else:
        c.text((8, 35), "\u2014", fbig, red=True)
    # divider
    c.b.line((124, 26, 124, 94), fill=0)
    # right block
    c.text((132, 25), "NEXT PAGE", fcap, fill=0)
    c.text((132, 35), str(next_page), fbig, fill=0)
    # footer
    c.line(95)
    c.center(97, "SCAN BUTTON: next sheet \u00b7 COPY BUTTON: send now", F("reg", 9))
    c.center(109, "auto-send %d s after last page" % AUTO_SEND, F("reg", 9))
    return c.black, c.red


def render_uploading(pages):
    c = Canvas()
    c.header("SCAN BUTTON", "SENDING")
    c.center(27, "SENDING", F("bold", 26))
    c.center(58, "%d pages \u2192 Paperless" % pages, F("reg", 14), red=True)
    # indeterminate-ish progress bar (about 2/3)
    bar = (18, 88, 232, 108)
    c.b.rectangle(bar, outline=0, width=1)
    c.b.rectangle((21, 91, 21 + int((232 - 21 - 3) * 0.66), 105), fill=0)
    return c.black, c.red


def render_uploaded(pages, hhmm):
    c = Canvas()
    c.header("SCAN BUTTON", "DONE")
    c.center(24, "\u2713 SENT", F("bold", 30), red=True)
    c.center(66, "%d pages \u2192 Paperless" % pages, F("reg", 13))
    c.center(86, "uploaded %s" % hhmm, F("reg", 10))
    return c.black, c.red


def render_error(title, msg, detail=""):
    c = Canvas()
    c.header(title, "ERROR")
    c.center(24, "FAILED", F("bold", 28), red=True)
    if msg:
        c.center(62, msg, F("bold", 11))
    if detail:
        c.center(78, detail, F("reg", 10))
    return c.black, c.red


def render_single(action, phase, hhmm="", detail=""):
    """Single-page action screen.

    action: copy | file | email
    phase:  work | sending | done
    """
    meta = {
        "copy":  ("COPY BUTTON",  "Paperless",  "SENT"),
        "file":  ("PDF BUTTON",   "File share", "SAVED"),
        "email": ("E-MAIL BUTTON", "File share", "SAVED"),
    }[action]
    title, dest, done_word = meta
    subs = {
        "copy":  "Single page \u00b7 Paperless",
        "file":  "Black & white file \u00b7 Single page",
        "email": "Color file \u00b7 Single page",
    }
    sub = subs[action]
    c = Canvas()
    if phase == "work":
        c.header(title, "PAPERLESS" if action == "copy" else "FILE SHARE")
        c.center(26, "SCANNING\u2026", F("bold", 28))
        c.center(70, sub, F("reg", 13), red=True)
    elif phase == "sending":
        c.header(title, "PAPERLESS")
        c.center(26, "SENDING\u2026", F("bold", 28))
        c.center(70, "Single page \u2192 Paperless", F("reg", 13), red=True)
    elif phase == "done":
        c.header(title, "DONE")
        c.center(22, "\u2713 " + done_word, F("bold", 30), red=True)
        c.center(64, sub, F("reg", 13))
        if hhmm:
            c.center(84, hhmm, F("reg", 10))
    elif phase == "error":
        c.header(title, "ERROR")
        c.center(24, "FAILED", F("bold", 28), red=True)
        c.center(62, detail or "see scan logs", F("reg", 10))
    return c.black, c.red
