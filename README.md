# Scan Station

A button-driven document scanning station built around a **Canon CanoScan LiDE 200**,
a **Raspberry Pi Zero 2 WH** and a **Waveshare 2.13" e-Paper HAT B (V4, Rev 2.1, black & red)**.

> **Mission:** make scanning documents and feeding them into [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx) as
> painless as possible. The station scans **directly, without a laptop or PC
> being on** — it is fully standalone — and it can run from a power bank, so it
> isn't tied to a fixed spot in the house. Press a button, get a document in
> Paperless.

The scanner's own four hardware buttons become a tiny appliance:

| Button | What it does | Goes to |
|---|---|---|
| **COPY** | one page, 300 dpi black & white | Paperless-ngx |
| **SCAN** | multi-page batch → one merged PDF, 300 dpi (60 s quiet, or press **COPY** to send now) | Paperless-ngx |
| **PDF** | one black & white document scan, 300 dpi | file share (SMB/CIFS) |
| **E-MAIL** | one color / photo scan, 300 dpi | file share (SMB/CIFS) |

**All scan modes use 300 dpi.**

The e-paper HAT shows live status: `Scanner: Online/Offline`, the multi-page
counter (`LAST SCANNED` / `NEXT PAGE`), `✓ SENT` / `✓ SAVED` confirmations and
error screens. It refreshes ~16 s per update (3-color e-paper waveform) and
blanks to white after 3 min of quiet to avoid burn-in.

**Why the display?** When scanning a multi-page document, it is easy to lose
track of which page has just been scanned — having the page number shown on the
display makes the process clearer and more convenient.

![Scan Station](docs/hardware/scan-station.jpg)

![Scan Station buttons and printed function labels](docs/hardware/scan-station-buttons.jpg)

![all screens](docs/screenshots/contact_sheet.png)

## Hardware

- **Scanner:** Canon CanoScan LiDE 200 (USB `04a9:1905`), uses its 4 buttons via SANE.
  Connect it to the Pi's micro-USB OTG port with a **USB-A to Micro-USB OTG adapter or
  cable** (a Mini-USB to Micro-USB cable is being tested as the one-cable alternative).
- **Host:** **Raspberry Pi Zero 2 WH** — the WH variant has its 40-pin GPIO header
  pre-soldered; the optional e-paper HAT needs it (the plain board has no GPIO
  header) — running **Raspberry Pi OS Lite**, the no-GUI build of the latest
  **Debian 13 "trixie"** release (reference image 2026-12-25, kernel
  6.18.65+rpt-rpi-v7); SPI enabled for the e-paper.
- **Storage:** microSD — a cheap Lexar card (Class 10 / V30 / UHS-I / A1) is
  plenty: the whole OS takes ~3.16 GB and boots in ~30 s. Smaller cards work (32 GB
  are readily available) — but avoid 16 GB and under, they are less performant.
- **Display (optional):** Waveshare 2.13 inch e-Paper HAT B — **V4, Rev 2.1 (black and
  red)**, 250×122, `epd2in13b_V4` driver — the station scans fine without it. Close-up:
  [docs/hardware/waveshare-2.13in-epaper-hat-b-v4-rev2.1.jpg](docs/hardware/waveshare-2.13in-epaper-hat-b-v4-rev2.1.jpg)
- **Power:** **minimum 15 W (5 V / 3 A) PSU** — the scanner is bus-powered; weaker
  supplies brown out under scan load.
- **SD card:** enable the filesystem overlay (`raspi-config` → **Performance Options →
  Overlay File System**) — power is cut by pulling the plug; the overlay keeps the
  root read-only so the card cannot corrupt (see [`docs/INSTALL.md`](docs/INSTALL.md)). Changes live in
  RAM, so failed scans would be discarded on power loss.
- **Destination:** a Paperless-ngx server (API upload) and a CIFS file share for the
  PDF / E-MAIL outputs.

Details + installation notes: [`docs/HARDWARE.md`](docs/HARDWARE.md),
[`docs/INSTALL.md`](docs/INSTALL.md).

## How it works

`scanbd` polls the scanner's buttons through SANE. Each button is mapped to an
action in [`config/scanbd/scanner.d/scanner.conf`](config/scanbd/scanner.d/scanner.conf), which runs
`/etc/scanbd/scripts/scanner.sh` with `SCANBD_ACTION=copy|scan|file|email`.

- **Scanning** – [`scanner.sh`](scripts/scanner.sh) captures directly to a PNM file via the genesys
  backend (`scanimage`), then exits so `scanbd` can poll the buttons again while
  the head parks. A background encoder ([`page-encode.sh`](scripts/page-encode.sh) / [`single-encode.sh`](scripts/single-encode.sh))
  converts to 1-bit B/W (adaptive threshold, [`binarize.py`](scripts/binarize.py)) or PNG and uploads /
  moves the result.
- **Multi-page** – each `SCAN` press adds `page-NNN.png` to `/var/lib/scanner/mp`;
  a finalizer thread merges them into one PDF after 60 s quiet (`MULTIPAGE_IDLE`)
  or immediately when **COPY** is pressed (`mp/flush`). A page is counted on the
  display as soon as its capture starts.
- **Retry** – failed Paperless uploads stay in `/var/lib/scanner/failed/`;
  [`scanner-retry.timer`](config/systemd/scanner-retry.timer) re-tries every 2 min.
- **Watchdogs** – a USB watchdog restarts `scanbd` when the scanner is attached
  but nobody polls it; a boot guard waits for the network and (re)mounts the
  CIFS share; udev rules re-probe/rescan on USB add.
- **Display (optional)** – [`scanner-display.service`](config/systemd/scanner-display.service) runs [`scanner_display.py`](scripts/epd/scanner_display.py), which reads
  `status.json` (pushed by the scripts via [`status_set.py`](scripts/epd/status_set.py)) plus the mp spool and
  renders one of 19 screens ([`scanner_ui.py`](scripts/epd/scanner_ui.py)). It also reflects scanner
  USB presence (`Scanner: Online/Offline`) and blanks white after 3 min idle.
- **Notifier** (optional) – [`scanner-notify.py`](scripts/sbin/scanner-notify.py) sends a styled HTML e-mail on
  scanner attach/lost and on boot. Screenshots:
  [boot online](docs/screenshots/notifier-boot-online.png) ·
  [scanner lost](docs/screenshots/notifier-scanner-lost.png) ·
  [scanner back](docs/screenshots/notifier-scanner-back.png).

**AI coding agents:** start with [`AGENTS.md`](AGENTS.md) — repo rules, layout and verification in one file.

**LLM index:** [`llms.txt`](llms.txt) — a compact map of the docs for LLM tools.

## Repository layout

```
config/            files to copy onto the Pi
  scanbd/          scanbd.conf, scanner.d/scanner.conf, dll.conf, sane-config.conf
  systemd/         scanner-display, retry timer, watchdogs, mounts, governor
  udev/            60/61/62-canoscan-*.rules
  scan.env.example copy to /etc/scanner/scan.env (contains Paperless URL/token)
scripts/
  scanner.sh       scanbd action dispatcher (COPY/SCAN/PDF/E-MAIL)
  page-encode.sh, multipage-finalize.sh, single-encode.sh, retry-failed.sh
  binarize.py, pnm2png.py
  epd/             scanner_display.py, scanner_ui.py, status_set.py
  sbin/            scanner-notify.py, scanner-usb-watchdog.sh, scanner-wait-net.sh,
                   scanner-pause-scan.sh, cpu-perf.sh
vendor/waveshare_epd/   Waveshare epd2in13b_V4 driver (see its README)
vendor/sane-backends/   sane-backends 1.0.25 source tarball (legacy scan engine; see its README)
docs/              HARDWARE, INSTALL, USAGE.md + USAGE.txt, EPD_DISPLAY + screenshots/ + hardware/
tests/             test_decide.py (state machine tests, no hardware needed)
```

**Rebuild inputs:** every third-party piece the build needs is vendored under
`vendor/` — the Waveshare e-paper driver (`vendor/waveshare_epd/`) and the
sane-backends 1.0.25 source tarball (`vendor/sane-backends/`) — so a rebuild
doesn't depend on any external download staying online; everything else comes
from the Raspberry Pi OS packages listed in `docs/INSTALL.md`.

## Quick start

1. Flash **Raspberry Pi OS Lite** with [Raspberry Pi Imager](https://www.raspberrypi.com/software/) — the go-to tool for flashing Raspberry Pi OS.
2. See [`docs/INSTALL.md`](docs/INSTALL.md) — OS packages, SPI, file layout, config.
3. Run the state machine tests: `python3 tests/test_decide.py`.
4. [`docs/EPD_DISPLAY.md`](docs/EPD_DISPLAY.md) — what each screen means and how the display daemon works.

## Related

- **[Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx)** — the document
  management system the station feeds (OCR, full-text search, tags, archive).
- **[Paperless Mobile](https://github.com/astubenbord/paperless-mobile)** — a great
  Android client for Paperless-ngx (GPL-3.0). Recommended companion: check, search
  and upload documents from your phone without opening the web UI.
- **[RaspController](https://play.google.com/store/apps/details?id=it.Ettore.raspcontroller)**
  — handy Android app for reaching the Pi from your phone (shell, files, service
  control). A convenience, not part of the station itself.

The e-paper display is an add-on, not a dependency: status writes are wrapped
best-effort (`timeout 2 … || true`) and every scan path works with no display
attached.

## Measured timings

From the reference build's scanner log (300 dpi, Pi Zero 2 WH, CPU governor `performance`).
**The scan itself takes the same time in every mode (~26 s)** — what differs is only the post-processing:

- **Button press → scan captured:** ~26 s, both B/W and Color (300 dpi)
- **B/W single page, end to end (COPY / PDF):** **~30 s** — 26 s scan + ~3–4 s post-processing (encode/upload)
- **Color E-MAIL, end to end:** **~42–44 s** — 26 s scan + 15–18 s color post-processing (encode/save)
- **Multipage:** ~26 s scan + ~3 s background encode per page (the next SCAN is accepted
  once the head has parked — wait ~3 s after the scan ends); after the last page a 60 s quiet window, then the merged
  PDF uploads in ~2 s — pressing **COPY** to flush sends ~1–2 s after the last page's
  encoder finishes.
- **E-paper refresh:** ~16 s per update (18.6 s including init).

## Known limits

- The e-paper panel only offers one ~16 s refresh waveform (3-color); no partial
  refresh was achievable (custom-LUT attempts hang the controller). The UI is
  event-driven and batches its updates around that.
- 300 dpi color through the modern SANE genesys backend stalls on this Pi, so the
  station uses legacy sane-backends 1.0.25 in `/opt/sane1025` (see INSTALL).

## License

**PolyForm Noncommercial License 1.0.0** (SPDX: `PolyForm-Noncommercial-1.0.0`) —
free to use for non-commercial purposes: personal projects, study, research,
education, charities / public bodies. **Commercial use requires a separate
license** — open an issue or contact [@xelemorf](https://github.com/xelemorf) to
arrange one. See [`LICENSE`](LICENSE).

[`vendor/waveshare_epd/`](vendor/waveshare_epd/) is Waveshare sample code (see [`vendor/waveshare_epd/README.md`](vendor/waveshare_epd/README.md)).
