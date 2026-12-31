#!/usr/bin/env python3
"""Scanner station event notifier — styled HTML emails (same look as the
roaming-online-alert mails).

Events:
  online  -> the Pi just came up (called by scanner-wait-net.sh after
             network + scanned-share automount are proven)
  lost    -> CanoScan LiDE 200 disappeared from the USB bus (udev remove)
  back    -> it re-enumerated after a lost (udev add; state-gated so boot
             enumeration stays silent)

Usage: scanner-notify.py <online|lost|back>
Config: /etc/scanner/smtp.json (root, 0600)
State:  /var/lib/scanner/notify-state.json (per-boot; /var is overlay RAM ->
        a fresh boot has no 'lost' record, so the boot enumeration is quiet).
"""
import json, os, socket, subprocess, sys, time
import smtplib
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

CFG = "/etc/scanner/smtp.json"
STATE = "/var/lib/scanner/notify-state.json"
EVENT = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()

ACCENT = "#1B5FAF"
ACCENT_SOFT = "#E8F0FA"
INK = "#221E24"
INK_SOFT = "#5A5460"
BORDER = "#E6E0E5"
CODE_BG = "#F7F4F6"
OK_EDGE = "#0E7C56"
OK_BG = "#EDFAF3"
WARN_EDGE = "#C2740A"
WARN_BG = "#FFF8EC"
BAD_EDGE = "#B3261E"
BAD_BG = "#FCEDEA"
SANS = ("-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif")
MONO = "ui-monospace,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SENDER = "Scanner Pi"
ADDR = "scanstation.local"


# --------------------------------------------------------------------- helpers
def run(cmd, timeout=10):
    try:
        p = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True,
                           text=True, timeout=timeout)
        return p.stdout.strip(), p.returncode
    except Exception:
        return "", 1


def read_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def write_state(s):
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        tmp = STATE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(s, f)
        os.replace(tmp, STATE)
    except Exception:
        pass


def scanner_attached():
    out, _ = run("lsusb")
    return "04a9:1905" in out


def uptime():
    try:
        t = float(open("/proc/uptime").read().split()[0])
        m = int(t // 60)
        return f"{m // 60}h {m % 60}m"
    except Exception:
        return "?"


def ipaddr():
    out, _ = run("hostname -I")
    return out.split()[0] if out.strip() else ADDR


def facts():
    return {
        "hostname": socket.gethostname(),
        "addr": ipaddr(),
        "uptime": uptime(),
        "attached": scanner_attached(),
        "when": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
    }


# ------------------------------------------------------------------ html build
def code(t):
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="margin:12px 0;border-collapse:collapse;"><tr>'
            f'<td style="background:{CODE_BG};border-left:3px solid {ACCENT};'
            f'border-radius:0 6px 6px 0;padding:12px 14px;">'
            f'<pre style="margin:0;font-family:{MONO};font-size:13px;line-height:1.6;'
            f'color:{INK};white-space:pre-wrap;word-break:break-word;">'
            f'{t}</pre></td></tr></table>')


def row(k, v):
    return (f'<tr><td style="padding:9px 12px;font-family:{SANS};font-size:13px;'
            f'color:{INK_SOFT};border-bottom:1px solid {BORDER};white-space:nowrap;">{k}</td>'
            f'<td style="padding:9px 12px;font-family:{MONO};font-size:13px;color:{INK};'
            f'border-bottom:1px solid {BORDER};word-break:break-word;">{v}</td></tr>')


def note_box(txt, edge=ACCENT, bg=ACCENT_SOFT):
    return (f'<div style="font-family:{SANS};font-size:13px;line-height:1.65;'
            f'color:{INK_SOFT};background:{bg};border-left:3px solid {edge};'
            f'border-radius:0 6px 6px 0;padding:11px 14px;margin-top:14px;">{txt}</div>')


def build_html(ev, d):
    when = d["when"]
    if ev == "online":
        title = "🟢 Scanner Pi is online"
        subject = "🟢 Scanner Pi is online [sent by Scanner Pi]"
        subtitle = (f"Sent by <strong style=\"color:#FFFFFF;\">{SENDER}</strong> &mdash; "
                    f"self-reported by the Pi at boot.")
        strip_bg, strip_edge = OK_BG, OK_EDGE
        strip = f"✅ Network up · scanned share automounted &nbsp;·&nbsp; {when}"
        intro = "The Raspberry Pi scan station is up and on the network. Here is its state:"
        attach_line = "attached (04a9:1905 CanoScan LiDE 200)" if d["attached"] else "NOT attached"
        note = ""
        foot = ("This mail was sent by the scan station itself, right after its boot guard "
                "confirmed the network and the scanned-share automount. No repeats this boot.")
    elif ev == "lost":
        title = "🔴 Scanner Pi lost the scanner"
        subject = "🔴 Scanner Pi lost the scanner (USB disconnected) [sent by Scanner Pi]"
        subtitle = (f"Sent by <strong style=\"color:#FFFFFF;\">{SENDER}</strong> &mdash; "
                    f"self-reported by the Pi when the USB device vanished.")
        strip_bg, strip_edge = BAD_BG, BAD_EDGE
        strip = f"⛔ CanoScan LiDE 200 gone from the USB bus &nbsp;·&nbsp; {when}"
        intro = ("The scan station no longer sees the scanner on USB. Scanning is not "
                 "possible until it re-enumerates.")
        attach_line = "NOT attached"
        note = note_box(
            "<strong>What usually causes this:</strong> USB power. The LiDE 200 draws up "
            "to 500 mA from the Pi's OTG port &mdash; a marginal PSU lets it drop mid-scan "
            "(kernel: USBDEVFS_CONTROL -110 &rarr; device descriptor error -71 &rarr; "
            "disconnect). Check the PSU rating, the OTG adapter/cable, then replug the "
            "scanner. The Pi will retry scanbd automatically when it sees the device again.",
            edge=WARN_EDGE, bg=WARN_BG)
        foot = ("This mail was sent by the scan station itself when udev reported the "
                "scanner gone (ACTION==remove).")
    else:  # back
        title = "🟢 Scanner Pi got the scanner back"
        subject = "🟢 Scanner Pi got the scanner back (USB re-enumerated) [sent by Scanner Pi]"
        subtitle = (f"Sent by <strong style=\"color:#FFFFFF;\">{SENDER}</strong> &mdash; "
                    f"self-reported by the Pi when the scanner re-appeared.")
        strip_bg, strip_edge = OK_BG, OK_EDGE
        strip = f"✅ Scanner re-enumerated on USB &nbsp;·&nbsp; {when}"
        intro = ("The CanoScan LiDE 200 is back on the USB bus. scanbd is being restarted "
                 "so the buttons work again.")
        attach_line = "attached (04a9:1905 CanoScan LiDE 200)" if d["attached"] else "NOT attached"
        note = ""
        foot = ("This mail was sent by the scan station itself when udev reported the "
                "scanner back (ACTION==add), after a lost event in this boot.")

    rows = "".join([
        row("Sent by", SENDER),
        row("Hostname", d["hostname"]),
        row("Address", d["addr"]),
        row("Uptime", d["uptime"]),
        row("Scanner", attach_line),
        row("Detected", when),
    ])

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title></head>
<body style="margin:0;padding:0;background:#EDF1F6;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="background:#EDF1F6;padding:26px 14px;"><tr><td align="center">
<table role="presentation" width="600" cellpadding="0" cellspacing="0"
       style="max-width:600px;width:100%;background:#FFFFFF;border-radius:12px;
              overflow:hidden;box-shadow:0 2px 10px rgba(27,60,100,.10);">

  <tr><td style="background:{INK};padding:30px 32px;">
    <div style="font-family:{MONO};font-size:11px;letter-spacing:.22em;
                color:#7FB2F0;font-weight:700;">SENT&nbsp;BY&nbsp;{SENDER.upper()}</div>
    <div style="font-family:{SANS};font-size:27px;line-height:1.2;color:#FFFFFF;
                font-weight:700;letter-spacing:-.02em;margin-top:7px;">{title}</div>
    <div style="font-family:{SANS};font-size:14px;line-height:1.5;
                color:#AEBBCB;margin-top:6px;">{subtitle}</div>
  </td></tr>

  <tr><td style="background:{strip_bg};padding:13px 32px;border-bottom:1px solid {BORDER};">
    <div style="font-family:{SANS};font-size:13px;color:{strip_edge};font-weight:600;">{strip}</div>
  </td></tr>

  <tr><td style="padding:24px 32px 8px 32px;">
    <div style="font-family:{SANS};font-size:15px;line-height:1.7;color:{INK};">{intro}</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
           style="border-collapse:collapse;margin:14px 0 6px 0;">{rows}</table>
    {note}
  </td></tr>

  <tr><td style="padding:22px 32px 30px 32px;">
    <div style="border-top:1px solid {BORDER};padding-top:16px;font-family:{SANS};
                font-size:12px;line-height:1.7;color:{INK_SOFT};">
      🛰 &nbsp;{foot}<br>
      <span style="font-family:{MONO};font-size:11px;color:{ACCENT};">
        {d['hostname']} · {d['addr']} · scan station</span>
    </div>
  </td></tr>
</table></td></tr></table></body></html>"""


def build_text(ev, d):
    if ev == "online":
        head = "Scanner Pi is ONLINE\n\nThe Raspberry Pi scan station is up and on the network.\n"
        tail = "Sent by the scan station itself, right after its boot guard confirmed network + automount."
    elif ev == "lost":
        head = "Scanner Pi LOST the scanner\n\nThe CanoScan LiDE 200 disappeared from the USB bus.\nScanning is not possible until it re-enumerates.\n"
        tail = "Usual cause: USB power — the scanner draws up to 500 mA from the OTG port.\nCheck the PSU, the OTG adapter/cable, then replug; scanbd restarts automatically."
    else:
        head = "Scanner Pi GOT THE SCANNER BACK\n\nThe CanoScan LiDE 200 re-enumerated on USB.\nscanbd is being restarted so the buttons work again.\n"
        tail = "Sent by the scan station itself when udev reported the scanner back."
    return (head + "\n" +
            f"  Sent by .......... {SENDER}\n"
            f"  Hostname ......... {d['hostname']}\n"
            f"  Address .......... {d['addr']}\n"
            f"  Uptime ........... {d['uptime']}\n"
            f"  Scanner .......... {'attached' if d['attached'] else 'NOT attached'}\n"
            f"  Detected ......... {d['when']}\n\n--\n{tail}\n")


# ------------------------------------------------------------------------ send
def send_html(ev, subject, html, text):
    with open(CFG) as f:
        c = json.load(f)
    msg = EmailMessage()
    msg["From"] = c["from"]
    msg["To"] = c["to"]
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="gmail.com")
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(c["host"], int(c.get("port", 587)), timeout=30) as s:
        s.ehlo()
        s.starttls()
        s.login(c["user"], c["password"])
        s.send_message(msg)


def main():
    now = time.time()
    ev = EVENT
    if ev not in ("online", "lost", "back"):
        print("usage: scanner-notify.py <online|lost|back>", file=sys.stderr)
        return 2
    d = facts()
    st = read_state()

    if ev == "online":
        if now - float(st.get("online_ts", 0)) < 600:
            return 0
        send_html("online", "🟢 Scanner Pi is online [sent by Scanner Pi]",
                  build_html("online", d), build_text("online", d))
        st["online_ts"] = now
        write_state(st)
        return 0

    if ev == "lost":
        # debounce: one "lost" mail per event; repeated remove uevents (unbind/bind
        # probes, USB flapping) inside 5 min stay silent
        if st.get("last") == "lost" and now - float(st.get("lost_ts", 0)) < 300:
            st["lost_ts"] = now
            write_state(st)
            return 0
        st["last"] = "lost"
        st["lost_ts"] = now
        write_state(st)
        send_html("lost", "🔴 Scanner Pi lost the scanner (USB disconnected) [sent by Scanner Pi]",
                  build_html("lost", d), build_text("lost", d))
        return 0

    # back
    if st.get("last") != "lost":
        return 0
    send_html("back", "🟢 Scanner Pi got the scanner back (USB re-enumerated) [sent by Scanner Pi]",
              build_html("back", d), build_text("back", d))
    st["last"] = "back"
    st["back_ts"] = now
    write_state(st)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"scanner-notify: {e}", file=sys.stderr)
        sys.exit(1)
