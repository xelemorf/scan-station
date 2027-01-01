# AGENTS.md — Scan Station

Self-contained rules for AI coding agents working in this repository. Read this
first; `docs/` is optional background. If anything here disagrees with a doc,
this file wins.

## What this repo is

A button-driven document scanning station: the four hardware buttons of a
**Canon CanoScan LiDE 200** flatbed are polled by **scanbd** on a **Raspberry Pi
Zero 2 WH** (Raspberry Pi OS Lite, Debian 13 "trixie") and dispatch to scripts that
upload to **Paperless-ngx** or save to a CIFS/SMB share. An optional **Waveshare
2.13" e-Paper HAT B — V4, Rev 2.1 (black & red)** shows the status.

Buttons: **COPY** → Paperless single page · **SCAN** → Paperless multipage ·
**PDF** → B/W file to the share · **E-MAIL** → color file to the share.
**All modes scan at 300 dpi.**

This repo is a set of files to copy onto the Pi (see `docs/INSTALL.md`); it is not
an app that runs on a PC.

## Layout

- `config/` — scanbd config, systemd units, udev rules, `scan.env.example`
- `scripts/` — `scanner.sh` (scanbd action dispatcher), encoders
  (`page-encode.sh`, `single-encode.sh`, `multipage-finalize.sh`,
  `retry-failed.sh`, `binarize.py`, `pnm2png.py`), `epd/` (status display
  daemon/UI), `sbin/` (watchdog, notifier, network guard, cpu-perf)
- `vendor/waveshare_epd/` — Waveshare driver, unmodified (MIT-style file headers)
- `vendor/sane-backends/` — sane-backends 1.0.25 source tarball (GPL-2.0)
- `docs/` — INSTALL, HARDWARE, USAGE.md/.txt, EPD_DISPLAY, screenshots, photos
- `tests/test_decide.py` — offline state-machine tests for the display daemon

## Hard rules (contradicting one is a failure even if tests pass)

- **Never commit secrets.** `scan.env`, `curl.conf`, `smb.cred`, `smtp.json` and every
  token/password stay out of the repo; placeholders only (`<your paperless api token>`,
  `password=<password>`).
- **Do not switch the scan engine to the distro's modern SANE.** All scans call
  legacy sane-backends **1.0.25** built into `/opt/sane1025` (vendored tarball in
  `vendor/sane-backends/`); the modern genesys backend stalls the head at
  300–400 dpi on the Pi. The apt `sane-utils` is only for scanbd's button polling.
- **All scan modes are 300 dpi.** Do not change that.
- **Spelling: use "Color" (US), not "Colour"** — it matches the e-paper UI text
  (`Color file · Single page`) and the scanner config values.
- **Strip image metadata before adding or replacing any photo or screenshot.** No
  EXIF / eXIf / trailing Samsung capture-info, no device identifiers or dates in
  metadata. The QR sticker on the station photo stays pixelated (it encoded a
  private pastebin link). PNG screenshots must have nothing after `IEND`.
- **The e-paper display is optional.** Status writes in the scan scripts are
  best-effort (`timeout 2 … || true`); display errors or a missing service must
  never break scanning.
- **Licence is PolyForm Noncommercial 1.0.0** (see `LICENSE`). Do not relicense or
  add code under incompatible terms; `vendor/` keeps its upstream terms.
- **`docs/USAGE.md` and `docs/USAGE.txt` are a pair** — keep them in sync.
- **Timing numbers are measured** (see README "Measured timings"); don't edit them
  without re-measuring from scanner logs.

## Verify changes

- `python3 tests/test_decide.py` — must end with `FAILURES: []`.
- Relative links in the markdown must resolve (there is no link checker in CI; a
  small regex + `os.path.exists` check over `README.md` and `docs/*.md` works).
- Images added: confirm no EXIF (`PIL.Image.open(p).getexif()` empty) and no
  trailing data after `IEND` in PNGs.
- No CI / GitHub Actions is configured; verification is local.

## Non-goals

- No cloud services or network dependencies beyond the Pi itself + Paperless-ngx
  and the CIFS share.
- No new runtime dependencies beyond the apt packages listed in `docs/INSTALL.md`.
- No partial-refresh hacks for the e-paper (the panel only offers its ~16 s
  waveform; custom-LUT attempts hang the controller).
