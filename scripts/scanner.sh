#!/bin/bash
# scanner.sh — scanbd action dispatcher for the CanoScan LiDE 200 scan station.
# Buttons (SANE genesys sensor names): copy | scan | file | email
#   copy  -> Paperless single page: 300 dpi B/W document (adaptive threshold)
#   scan  -> Paperless multipage: 300 dpi B/W pages accumulate, flush after MULTIPAGE_IDLE s quiet
#   file  -> PDF button: 300 dpi B/W document scan            -> \\fileserver\scanned
#   email -> E-MAIL button: 300 dpi colour / photo scan       -> \\fileserver\scanned
# Files are named date-first: YYYYMMDD-HHMMSS-bw.png / -color.png / -bw-multipage.pdf
set -u
cd / || true

. /etc/scanner/scan.env

ACTION="${SCANBD_ACTION:-}"
DEV="${SCANBD_DEVICE:-}"
TS="$(date +%Y%m%d-%H%M%S)"
log() { logger -t scanner "$*"; }
# e-paper status push — best-effort, never blocks or fails a scan
disp() { timeout 2 python3 /opt/scanner/epd/status_set.py "$@" >/dev/null 2>&1 || true; }

WORK=/var/lib/scanner/work
FAILED=/var/lib/scanner/failed
MP=/var/lib/scanner/mp
mkdir -p "$WORK" "$FAILED" "$MP"

# legacy sane-backends 1.0.25 (2015 genesys) — the modern backend stalls the head at 300-400 dpi
# colour; 1.0.25 scans 300 dpi colour clean in ~30 s. Its scanimage has no -o → redirect stdout.
SANE1025_BIN=/opt/sane1025/bin/scanimage
SANE1025_LIB=/opt/sane1025/lib
SANE1025_CONF=/opt/sane1025/etc/sane.d

scan_raw() {     # $1 mode (Gray|Color|Lineart), $2 dpi, $3 outfile (raw PNM)
    local xopt=()
    if [ "$1" = "Lineart" ]; then
        xopt=(--threshold "${BW_THRESHOLD:-50}")
        if [ "${BW_DYNAMIC_LINEART:-1}" = "0" ]; then
            xopt+=(--disable-dynamic-lineart)
        fi
        if [ "${BW_SWDESPECK:-0}" = "1" ]; then
            xopt+=(--swdespeck --despeck "${BW_DESPECK:-2}")
        fi
    fi
    log "scan_raw: mode=$1 dpi=$2 ${xopt[*]:-no-extra}"
    LD_LIBRARY_PATH="$SANE1025_LIB" SANE_CONFIG_DIR="$SANE1025_CONF" \
        "$SANE1025_BIN" -d "$DEV" --mode "$1" --resolution "$2" "${xopt[@]}" --format=pnm > "$3"
}

# NOTE: every single-page action (copy/file/email) now scans PNM only and spawns
# /opt/scanner/single-encode.sh in the background (PNG encode, binarise, upload/move).
# scan_raw returning == the head has parked, so the script exits immediately and
# scanbd can poll the buttons again right away.

case "$ACTION" in

    copy)
        # a multipage batch is open? COPY = flush & upload it NOW (no 60 s wait)
        if [ -n "$(find "$MP" -maxdepth 1 \( -name 'page-*.png' -o -name 'page-*.pnm' \) -print -quit)" ]; then
            log "copy: multipage batch open -> flushing now"
            disp scan uploading pages="$(find "$MP" -maxdepth 1 -name 'page-*.png' | wc -l)"
            # flush marker: finalize must not race with an in-flight page encoder
            # (its pulse touch would otherwise reset the idle timer and swallow the flush)
            touch "$MP/flush" 2>/dev/null || true
            if ! pgrep -f '/opt/scanner/multipage-finalize.sh' >/dev/null 2>&1; then
                setsid /opt/scanner/multipage-finalize.sh </dev/null >/dev/null 2>&1 &
            fi
            exit 0
        fi
        raw="$WORK/$TS-gray.png.pnm"
        disp copy scanning page=1
        if scan_raw "${BW_MODE:-Gray}" 300 "$raw"; then
            setsid /opt/scanner/single-encode.sh copy "$TS" "$raw" </dev/null >/dev/null 2>&1 &
            log "copy: captured; converting/uploading in background"
        else
            rm -f "$raw"; log "copy: scan failed"; disp copy error page=1 message="scan failed"; exit 1
        fi
        ;;

    scan)
        # multipage: capture PNM under the page lock, then let page-encode.sh do the
        # slow PNG/binarize in the background so scanbd can poll the buttons again
        # ~15 s sooner (encoder runs while the head parks; pulse only after it's done).
        exec 200>"$MP/.lock"
        flock -w 180 200 || { log "scan: multipage lock timeout"; exit 1; }
        n=$(find "$MP" -maxdepth 1 \( -name 'page-*.png' -o -name 'page-*.pnm' \) -printf '%f\n' \
              | sed 's/^page-//; s/\..*$//' | sort -n | tail -1)
        n=${n:-0}
        nn=$(printf '%03d' $((10#$n + 1)))   # 10# = force decimal: "008" is invalid octal in bash
        pnm="$MP/page-$nn.pnm"
        # placeholder BEFORE the status push: the daemon counts a page from the
        # .pnm existing, so the "scanning" status can never be seen with no page
        # in the spool (that gap made it flash the main screen for one refresh)
        : > "$pnm"
        log "scan: multipage page $((10#$n + 1)) starting"
        disp scan scanning page=$((10#$n + 1))
        if ! scan_raw "${BW_MODE:-Gray}" 300 "$pnm"; then
            rm -f "$pnm"; log "scan: multipage page failed"; disp scan error page=$((10#$n + 1)) message="scan failed"; exit 1
        fi
        flock -u 200
        setsid /opt/scanner/page-encode.sh "$nn" </dev/null >/dev/null 2>&1 &
        log "scan: page $((10#$n + 1)) captured; encoding in background"
        ;;

    file)
        raw="$WORK/$TS-gray.png.pnm"
        disp file scanning page=1
        if scan_raw "${BW_MODE:-Gray}" 300 "$raw"; then
            setsid /opt/scanner/single-encode.sh file "$TS" "$raw" </dev/null >/dev/null 2>&1 &
            log "file: captured; converting in background"
        else
            rm -f "$raw"; log "file: scan failed"; disp file error page=1 message="scan failed"; exit 1
        fi
        ;;

    email)
        # scan to local disk first — writing the PNG straight onto the cifs mount makes the
        # scan stutter (stdout back-pressure); the background step moves it to the share
        raw="$WORK/$TS-color.png.pnm"
        disp email scanning page=1
        if scan_raw Color "${COLOR_DPI:-300}" "$raw"; then
            setsid /opt/scanner/single-encode.sh email "$TS" "$raw" </dev/null >/dev/null 2>&1 &
            log "email: captured; converting in background"
        else
            rm -f "$raw"; log "email: scan failed"; disp email error page=1 message="scan failed"; exit 1
        fi
        ;;

    *)
        log "unknown action '${ACTION}'"
        ;;
esac
exit 0
