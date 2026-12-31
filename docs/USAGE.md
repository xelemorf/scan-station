# Scan Station — usage

The "Scan Station Usage" QR code on the scanner lid opens a raw-text pasted copy
of this page (see [`docs/HARDWARE.md`](HARDWARE.md) for how to make your own QR sticker).

Plain-text quick reminder: [`docs/USAGE.txt`](USAGE.txt) — the same text, ready to
paste on the file share or behind the QR sticker.

Canon CanoScan LiDE 200 + Raspberry Pi Zero 2 WH (`scanstation.local`)

A quick reminder of how the station works — handy if it hasn't been used for months.

Buttons on the scanner (top row, left to right):

| Button | Scan | Where it goes |
|---|---|---|
| **COPY** | black & white document scan, 300 dpi | Paperless (Single page) |
| **SCAN** | black & white document scan, 300 dpi | Paperless (Multi page) |
| **PDF** | black & white document scan, 300 dpi | file share `\\fileserver.local\scanned\` |
| **E-MAIL** | color / photo scan, 300 dpi | file share `\\fileserver.local\scanned\` |

**All scan modes use 300 dpi.**

## How multipage (SCAN) works

1. Press **SCAN**: the scanner scans the page (~25 s). The B/W page is converted
   in the background (~4 s more); the button becomes live again when the scan
   ends (after the head returned to its starting point, +3 s).
2. Put the next page on the glass and press **SCAN** again after the scan ends —
   wait about **3 s after the head parks** before pressing again: the press is
   only registered after that short pause. You have 60 s from the previous page.
   Every press adds a page and restarts the 60 s quiet timer.
3. When 60 s pass without a new press, all pages are merged into ONE PDF and
   sent to Paperless (`Multipage scan YYYY-MM-DD HH:MM`). It appears there after
   OCR, roughly 1–2 minutes — refresh the browser page.
- A button press during the ~25 s scan is ignored (the scanner is busy); press
  again after the scan ends.
- **FINISH NOW**: while a multipage batch is open, press **COPY** (not SCAN) —
  the batch is merged and uploaded immediately, no need to wait for the 60 s
  quiet window.
- A single SCAN press = a 1-page PDF after the 60 s window.
- 10–30 page documents are fine: pages are stored on the Pi (~100 KB each).
  With the recommended filesystem overlay they sit in RAM (the tmpfs overlay) —
  at that size they easily fit in the ~200 MB free RAM. The Pi merges + uploads
  the PDF, Paperless does the OCR.

## What appears where

- COPY / SCAN → [Paperless](https://github.com/paperless-ngx/paperless-ngx): `https://paperless.example`
- PDF / E-MAIL → the file share (`\\fileserver.local\scanned`), move/import manually.

## Paperless on your phone

Recommended: **[Paperless Mobile](https://github.com/astubenbord/paperless-mobile)**
(Android, GPL-3.0) — a Paperless-ngx client to browse/search/upload documents from
the phone without the web UI.

## File names (date first, so they sort by date)

```
20261230-131735-color.png          color / photo scan (E-MAIL)
20261230-041903-bw-multipage.pdf   multipage PDF (Paperless only)
20261230-132315-bw.png             black & white document scan (PDF / COPY)
```

## Settings (leave them alone on the Pi)

- **Documents**: 300 dpi, scanned directly by the scanner in hardware Lineart
  (1-bit at scan time) with threshold 58% — no post-binarisation, so no speckle
  noise and no fold marks (`BW_MODE=Lineart`, `BW_THRESHOLD=58`,
  `BW_DYNAMIC_LINEART=0`).
- **Color**: 300 dpi, legacy genesys backend (sane-backends 1.0.25 in
  `/opt/sane1025`) — the modern backend stalls the head at 300–400 dpi on this
  Pi. The CPU governor must stay `performance` (1 GHz) or the Pi can't drain the
  USB stream and scans stutter / warp ([`cpu-governor-performance.service`](../config/systemd/cpu-governor-performance.service)).
- The file share is a CIFS mount of `\\fileserver.local\scanned` on the Pi; a
  boot guard waits for WiFi and re-mounts it automatically after boot.
