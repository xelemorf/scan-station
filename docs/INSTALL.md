# Installation

Reference build: **Raspberry Pi OS Lite** (no GUI, Debian 13 "trixie") on a
Raspberry Pi Zero 2 WH (the WH variant has its 40-pin GPIO header pre-soldered — needed for the optional e-paper HAT). Flash the card with **[Raspberry Pi Imager](https://www.raspberrypi.com/software/)**
— the go-to tool for flashing Raspberry Pi OS.
Everything from this repo is copied to the same paths the reference station uses.

## 1. OS, packages, SPI

```bash
sudo apt update
sudo apt install scanbd sane-utils img2pdf cifs-utils curl \
    python3-pil python3-gpiozero python3-spidev python3-rpi-lgpio \
    fonts-dejavu-core fonts-dejavu-mono
```

> **SANE version note:** `sane-utils` from apt is only what `scanbd` uses to poll
> the scanner's buttons. **The scans themselves do NOT use the distro's modern
> SANE — they use legacy sane-backends 1.0.25 built under `/opt/sane1025`**
> (see section 6).

Enable SPI for the e-paper HAT — either `sudo raspi-config` → Interface Options →
SPI → enable, or add to `/boot/firmware/config.txt` (the e-paper display is
**optional** — skip this and the `scanner-display` service if you don't fit one;
scanning works without it):

```
dtparam=spi=on
```

Reboot; `/dev/spidev0.0` must exist afterwards.

## 2. Directories and permissions

`scanbd` runs the action script as user `saned`, group `scanner` (created by the
scanbd/sane packages; `sudo groupadd scanner` if absent).

```bash
sudo install -d -o saned -g scanner -m 775 /var/lib/scanner
sudo install -d -o saned -g scanner -m 775 \
     /var/lib/scanner/mp /var/lib/scanner/work /var/lib/scanner/failed \
     /var/lib/scanner/display
```

## 3. Copy the files

```bash
sudo install -d /etc/scanbd/scripts /etc/scanbd/scanner.d /etc/scanner \
     /opt/scanner/epd /opt/scanner/epd/waveshare_epd

# scanbd config + action script
sudo cp config/scanbd/scanbd.conf        /etc/scanbd/scanbd.conf
sudo cp config/scanbd/scanner.d/scanner.conf /etc/scanbd/scanner.d/scanner.conf
sudo cp config/scanbd/dll.conf           /etc/scanbd/dll.conf
sudo install -D config/scanbd/sane-config.conf /etc/systemd/system/scanbd.service.d/sane-config.conf
sudo install -m 755 scripts/scanner.sh   /etc/scanbd/scripts/scanner.sh

# scanner scripts
sudo install -m 755 scripts/binarize.py scripts/pnm2png.py \
     scripts/page-encode.sh scripts/multipage-finalize.sh \
     scripts/single-encode.sh scripts/retry-failed.sh /opt/scanner/
sudo install -m 755 scripts/epd/scanner_display.py scripts/epd/scanner_ui.py \
     scripts/epd/status_set.py /opt/scanner/epd/
sudo cp -r vendor/waveshare_epd /opt/scanner/epd/waveshare_epd

# helpers / notifier
sudo install -m 755 scripts/sbin/* /usr/local/sbin/

# systemd units + udev rules
sudo cp config/systemd/* /etc/systemd/system/
sudo cp config/udev/*.rules /etc/udev/rules.d/
```

## 4. Config files (not in the repo — they hold secrets)

- `/etc/scanner/scan.env` — copy [`config/scan.env.example`](../config/scan.env.example) and set
  `PAPERLESS_URL` and `PAPERLESS_TOKEN`:

  ```bash
  sudo install -o root -g scanner -m 640 config/scan.env.example /etc/scanner/scan.env
  sudo edit /etc/scanner/scan.env
  ```

- `/etc/scanner/curl.conf` — Paperless API auth header, mode 640 root:scanner:

  ```
  header = "Authorization: Token <PAPERLESS_TOKEN>"
  ```

- `/etc/scanner/smb.cred` — credentials for the CIFS mount (mode 600 root):

  ```
  username=<user>
  password=<password>
  ```

- `/etc/scanner/smtp.json` (only for the optional [`scanner-notify.py`](../scripts/sbin/scanner-notify.py)), mode 600 root:

  ```json
  {"host": "smtp.example", "port": 587, "user": "u", "password": "p",
   "from": "scanstation@example", "to": "you@example"}
  ```

- Edit the CIFS share in [`config/systemd/mnt-scanned.mount`](../config/systemd/mnt-scanned.mount) before installing:
  `What=//fileserver.local/scanned` → your server/share.
  (`Options=credentials=/etc/scanner/smb.cred,...`) and create the mount point:
  `sudo mkdir -p /mnt/scanned`.

## 5. Enable services

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now scanbd.service scanner-display.service \
     scanner-retry.timer scanner-usb-watchdog.timer \
     scanner-automount-guard.service cpu-governor-performance.service \
     mnt-scanned.automount
sudo udevadm control --reload-rules && sudo udevadm trigger
```

The **e-paper display is optional** — skip [`scanner-display.service`](../config/systemd/scanner-display.service) (and the SPI
step) if you don't fit the HAT. The scan flow is identical without it: every
status write is best-effort (`timeout 2 … || true`) and never blocks a scan.

## 6. sane-backends 1.0.25 — the scan engine (required)

The station does **not** scan with the distro's modern SANE. It calls a legacy
**sane-backends 1.0.25** installed under `/opt/sane1025` for all scans
(Lineart, Gray, Color) — the modern `genesys` backend stalls the scan head at
300–400 dpi on the Pi Zero 2 WH, while 1.0.25 does 300 dpi cleanly. `scanner.sh`
hardcodes:

```
SANE1025_BIN=/opt/sane1025/bin/scanimage
SANE1025_LIB=/opt/sane1025/lib
SANE1025_CONF=/opt/sane1025/etc/sane.d
```

Install the build dependencies (as used for the reference build):

```bash
sudo apt install build-essential autoconf automake libtool gettext autopoint \
    autoconf-archive pkg-config libusb-1.0-0-dev libusb-dev libjpeg-dev \
    libpng-dev libtiff-dev libltdl-dev libcurl4-openssl-dev libsane-dev
```

Then build from the **sane-backends 1.0.25** source tarball, **vendored in this
repo**: [`vendor/sane-backends/sane-backends_1.0.25.orig.tar.gz`](../vendor/sane-backends/sane-backends_1.0.25.orig.tar.gz)
— genesys backend included.

**Where it came from (for verification):** Debian snapshot archive —
[sane-backends 1.0.25 page](https://snapshot.debian.org/package/sane-backends/1.0.25-1/) ·
[direct download](https://snapshot.debian.org/archive/debian/20151104T215018Z/pool/main/s/sane-backends/sane-backends_1.0.25.orig.tar.gz).
The SANE project no longer hosts this release, so the tarball is included here
and the build doesn't depend on the snapshot staying up. Check our copy against
it: SHA-256 `a4d7ba8d62b2dea702ce76be85699940992daf3f44823ddc128812da33dc6e2c`
(SHA-1 `05824922d91571e1fc2f5cdd270745783d593754`), same as the vendor README.

From the repo root:

```bash
tar xzf vendor/sane-backends/sane-backends_1.0.25.orig.tar.gz
cd sane-backends-1.0.25
./configure --prefix=/opt/sane1025 --disable-translations
make && sudo make install
```

Its `scanimage` has no `-o` flag — `scanner.sh` redirects stdout to the PNM file.
Adjust the three paths in `scanner.sh` if you install elsewhere. The apt
`sane-utils` / modern libs stay installed for `scanbd`'s button polling only.

## 7. Verify

```bash
systemctl status scanbd scanner-display
journalctl -u scanner-display | tail        # -> "shown idle|1"
journalctl -t scanner | tail                # scan/upload log
python3 tests/test_decide.py                # state machine tests, no hardware
```

Put a sheet on the glass and press a button: `journalctl -t scanner -f` should
show `scan_raw: mode=...` and the upload/save result; the e-paper (if fitted)
should switch to `SCANNING…` and then the result screen.

## Notes

- **Recommended: enable the filesystem overlay (overlayfs) in `raspi-config`.**
  This station is switched off by cutting power, and an unclean shutdown can
  corrupt a normal root filesystem on the SD card. In `sudo raspi-config` go to
  **Performance Options → Overlay File System** and enable it (install the package
  first if needed: `sudo apt install overlayroot`; then a reboot applies it — it
  adds `overlayroot=tmpfs` to the boot command line, as on the reference Pi).
  The root filesystem stays read-only with a RAM overlay, so a power cut cannot
  corrupt it. Since the changes are stored in RAM, any failed scans (which are
  highly unlikely) will be discarded at power loss.
  Persist changes through `overlayroot-chroot` (or temporarily
  disable the overlay) — edits made in the tmpfs overlay are lost on reboot.
- [`cpu-governor-performance.service`](../config/systemd/cpu-governor-performance.service) pins the CPU governor to `performance`;
  without it 300 dpi color scans stutter (USB throughput).
- **The e-paper display is optional** — the project works without it (skip
  [`scanner-display.service`](../config/systemd/scanner-display.service)); no scan depends on status writes succeeding.
- [`scanner-notify.py`](../scripts/sbin/scanner-notify.py) is optional: without `/etc/scanner/smtp.json` the udev
  notifier exits harmlessly.
