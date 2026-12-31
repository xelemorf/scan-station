# Hardware

## E-paper status display

- **Waveshare 2.13 inch e-Paper HAT — V4, Rev 2.1 (black and red)**
  - 250 × 122 pixels, 3-color e-paper (black / white / red)
  - driver: `epd2in13b_V4` (vendor driver copied from Waveshare's e-Paper repo,
    [`vendor/waveshare_epd/`](../vendor/waveshare_epd/))
  - board photo: [docs/hardware/waveshare-2.13in-epaper-hat-b-v4-rev2.1.jpg](hardware/waveshare-2.13in-epaper-hat-b-v4-rev2.1.jpg)
  - mounted on the Raspberry Pi 40-pin GPIO header (the Pi must be the **Zero 2 WH** —
    the Zero 2 W with the header pre-soldered); BS jumper at `0`
    (4-line SPI, SPI0 CE0)
  - control pins (from [`vendor/waveshare_epd/epdconfig.py`](../vendor/waveshare_epd/epdconfig.py)):
    `RST=17, DC=25, CS=8, BUSY=24, PWR=18`
  - refresh: ~16 s full update (3-color OTP waveform, the only one the panel
    offers — see [`docs/EPD_DISPLAY.md`](EPD_DISPLAY.md))

## Scanner

- **Canon CanoScan LiDE 200** (USB `04a9:1905`) — the flatbed scanner with the
  4 hardware buttons (COPY / SCAN / PDF / E-MAIL) that scanbd polls.
- **Cable:** to connect it to the Raspberry Pi's micro-USB OTG port you need a
  **USB-A to Micro-USB OTG adapter or cable**. A **Mini-USB to Micro-USB cable**
  is the tidy one-cable alternative (being tested).

## Power

- **Use a minimum 15 W (5 V / 3 A) power supply.** The Canon CanoScan LiDE 200 draws
  its power over the same USB link as its data; a weaker supply (older 5 V/1 A
  phone chargers, weak USB ports) browns out under scan load and makes the
  station flaky. 15 W (5 V 3 A) is the minimum for stable operation.

- **Standalone:** no laptop or PC needs to be on — the Pi does the whole job.
  With a 15 W+ USB power bank the station works anywhere, not just at a fixed
  desk.

## Host

- **Raspberry Pi Zero 2 WH** — the Zero 2 W with its 40-pin GPIO header
  pre-soldered; the optional e-paper HAT needs it (a plain Zero 2 W has no GPIO
  header) — running **Raspberry Pi OS Lite**, the no-GUI build of Raspberry Pi OS
  based on the latest **Debian 13 "trixie"** (reference image 2026-12-25, kernel
  6.18.65+rpt-rpi-v7). Read-only root via `overlayroot=tmpfs` (root changes go to
  tmpfs; persistent edits via the lower layer / remount).

## Storage

- **microSD** — a cheap Lexar card is plenty: **Class 10, V30, UHS-I, A1** (the
  reference build uses 64 GB). The whole OS occupies **3.16 GB**; boot time is
  about **30 seconds**. A smaller card works fine if that's what you have — 32 GB
  cards are readily available — but avoid 16 GB and smaller: those are less
  performant.

_Whole-station photo: [`docs/hardware/scan-station.jpg`](hardware/scan-station.jpg) — the assembled station on
the Canon CanoScan LiDE 200 lid: Raspberry Pi + e-paper HAT showing the idle screen,
the USB hub/cabling, the printed function labels and the "Scan Station Usage" QR
sticker._

_Buttons/labels close-up: [`docs/hardware/scan-station-buttons.jpg`](hardware/scan-station-buttons.jpg) — the four
scanner buttons (COPY / SCAN / PDF / E-MAIL), the printed function labels and the
QR sticker._

## Mounting (as built)

- The **Raspberry Pi Zero 2 WH is secured to the scanner lid with Dual Lock tape**;
  the e-paper HAT sits on its GPIO header. A short USB cable runs from the Pi to
  the scanner, power comes in via a cable clipped to the lid; clear adhesive
  cable clips keep the cable runs tidy.
- **Fasten the cables to the scanner lid** so the lid's movement is taken up by
  the clipped runs and not by the connectors — otherwise continuously opening
  and closing the lid stresses the micro-USB ports (on the Pi and the scanner)
  and wears them out.
- **Do not fasten the cables at the very end of the scanner (where its USB
  connector is)** — a bundle there can prevent the lid from staying open and it
  will auto-close.
- **Support the micro-USB plugs:** a piece of soft adhesive foam underneath the
  micro-USB plugs holds them in place — they cannot move at all, so they put no
  stress on the micro-USB port while the scanner lid is handled.
- Printed on the lid: a "Scan Station Usage" QR code — it points to a **raw text
  copy of [`docs/USAGE.md`](USAGE.md)** on [pastebin.com](https://pastebin.com/)
  (the QR must encode the **raw link**, `https://pastebin.com/raw/<id>` — not the
  normal paste page) — and the 4 function labels (Paperless Single / Paperless
  Multi / BW Scanned / Color Scanned).

### The usage QR sticker — how to replicate it

The sticker is just a QR code whose payload is the **raw URL** of a plain-text
usage file (the original build does not publish its link here). To make your own:

1. Paste the text of [`docs/USAGE.md`](USAGE.md) into a paste host (e.g.
   [pastebin.com](https://pastebin.com/)).
   Make it **unlisted** (viewable without login, not public) and copy its
   **raw** URL — for pastebin that is `https://pastebin.com/raw/<id>` (not the
   normal page).
2. Encode that URL into a QR code, e.g. `qrencode -l M -s 8 -o usage-qr.png
   "<raw-url>"`, or any QR generator.
3. Print it ~4–5 cm wide and stick it on the scanner lid next to the four
   printed button labels (Paperless Single / Paperless Multi / BW Scanned /
   Color Scanned).
4. Test with a phone: it should open plain text directly (no login, no HTML
   page). If it opens the paste page, you copied the non-raw URL.
