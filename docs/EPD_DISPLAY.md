# E-paper status display

**Waveshare 2.13 inch e-Paper HAT B — V4, Rev 2.1 (black and red)**, 250×122.
The HAT sits upside-down relative to the panel's native orientation, so every
image is rotated 180° before the driver call (`scanner_display.present()`).

**Why it exists:** when scanning a multi-page document it is easy to lose track
of which page has just been scanned — having the page number shown on the
display makes the process clearer and more convenient.

All 19 screens: [`docs/screenshots/`](screenshots/) · overview:
[`contact_sheet.png`](screenshots/contact_sheet.png).

## How it works

- **Status channel** — the scan scripts call
  `python3 /opt/scanner/epd/status_set.py ACTION PHASE [k=v ...]` which atomically
  rewrites `/var/lib/scanner/display/status.json` (`{ts, action, phase, page,
  pages, message, detail}`). It is best-effort and never blocks a scan:
  `timeout 2 ... || true`.
- **Daemon** — [`scanner-display.service`](../config/systemd/scanner-display.service) runs [`scanner_display.py`](../scripts/epd/scanner_display.py). Every 0.5 s
  `decide()` reads `status.json`, the multipage spool (`/var/lib/scanner/mp`) and
  the scanner's USB presence (`04a9:1905`, must be bound to the usb driver), picks
  a *view* (a key + render args), and only redraws when the key changes.
  Rendering lives in [`scanner_ui.py`](../scripts/epd/scanner_ui.py).
- **Refresh** — ~16 s per update: that is the panel's 3-color OTP waveform and
  the only one it offers (the controller's black/white mode is also 16 s; a
  custom partial-update LUT hangs this panel). So the UI is static frames and
  event-driven redraws, no animation.

## Screen behaviour

| state | screen | notes |
|---|---|---|
| idle | `Scanner: Online` · `READY` + the 4 button functions | scanner USB present |
| idle | `Scanner: Offline` · `ERROR` (red) | scanner unplugged; drawn from any screen/blank on change |
| blank | plain white | after 3 min quiet (burn-in guard); timer is `time.monotonic()`; any action / plug event wakes it |
| multipage | `SCAN BUTTON` · `N PAGES`; big red **LAST SCANNED** n, black **NEXT PAGE** n+1; footer `SCAN BUTTON: next sheet · COPY BUTTON: send now` / `auto-send 60 s after last page` | a page is counted as soon as its `page-NNN.pnm` exists (= scan started), so the 16 s redraw runs during the scan; `page_done` changes nothing |
| multipage sent | `SCAN BUTTON` · `DONE`; `✓ SENT`; `n pages → Paperless`; `uploaded HH:MM` | holds 120 s, a new action replaces it at once; NO "SENDING" screen — the batch screen holds until SENT |
| single COPY | `COPY BUTTON` · `PAPERLESS`; `SCANNING…`; `Single page · Paperless` | holds through upload |
| single COPY done | `COPY BUTTON` · `DONE`; `✓ SENT`; `Single page · Paperless`; `HH:MM` | |
| single PDF | `PDF BUTTON` · `FILE SHARE`; `SCANNING…`; `Black & white file · Single page` → `✓ SAVED` + same line + time | |
| single E-MAIL | `E-MAIL BUTTON` · `FILE SHARE`; `SCANNING…`; `Color file · Single page` → `✓ SAVED` + same line + time | |
| error | `<BUTTON>` · `ERROR`; red `FAILED`; message + detail | held 300 s; e.g. `upload failed` / `4 pages kept · auto retry`, `img2pdf failed`, `scan failed`, `save failed` / `check File share`, `convert failed` |

Timers: success screens 120 s, error screens 300 s, blank after 180 s idle.
A new action (any status write) replaces the current screen immediately.

## Files

- [`scripts/epd/scanner_display.py`](../scripts/epd/scanner_display.py) — daemon: state machine `decide()`, `render()`,
  display `present()`, blank/online timers.
- [`scripts/epd/scanner_ui.py`](../scripts/epd/scanner_ui.py) — all drawing (250×122 canvas, DejaVu fonts, black
  + red planes).
- [`scripts/epd/status_set.py`](../scripts/epd/status_set.py) — status writer used by the shell scripts.
- [`tests/test_decide.py`](../tests/test_decide.py) — offline state-machine tests (18 checks, no e-paper).

## Re-generating the screenshots

[`docs/screenshots/`](screenshots/) was rendered from the same [`scanner_ui.py`](../scripts/epd/scanner_ui.py) (3× nearest
scaling) — see [`docs/screenshots/contact_sheet.png`](screenshots/contact_sheet.png) for the labelled overview.
