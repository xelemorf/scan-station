#!/bin/bash
# single-encode.sh ACTION TS RAW-PNM — background post-processing for the single-page
# actions (copy / file / email), spawned by scanner.sh so scanbd can poll the buttons
# again the moment scan_raw returns (i.e. right after the head has parked).
set -u
. /etc/scanner/scan.env
log() { logger -t scanner "$*"; }
disp() { timeout 2 python3 /opt/scanner/epd/status_set.py "$@" >/dev/null 2>&1 || true; }

ACTION="${1:-}"; TS="${2:-}"; raw="${3:-}"
[ -n "$ACTION" ] && [ -n "$TS" ] && [ -n "$raw" ] || exit 1

WORK=/var/lib/scanner/work
FAILED=/var/lib/scanner/failed
mkdir -p "$FAILED" "$WORK"

png_one() {   # $1 = out png; convert $raw (PNM) to PNG, drop the PNM on success
    python3 /opt/scanner/pnm2png.py "$raw" "$1" && rm -f "$raw"
}

case "$ACTION" in
    copy)
        gray="$WORK/$TS-gray.png"
        out="$WORK/$TS-bw.png"
        if png_one "$gray" && python3 /opt/scanner/binarize.py "$gray" "$out" "${BW_RATIO:-0.85}"; then
            rm -f "$gray"
            disp copy uploading page=1
            if curl -sk --fail -m 300 --retry 2 --retry-delay 3 \
                   --config /etc/scanner/curl.conf \
                   -F "document=@$out" -F "title=Scan $(date '+%Y-%m-%d %H:%M')" \
                   "$PAPERLESS_URL/api/documents/post_document/"; then
                rm -f "$out"; log "copy: uploaded $TS-bw.png to paperless"
                disp copy uploaded page=1
            else
                mv -f "$out" "$FAILED/"; log "copy: upload failed, kept in $FAILED"
                disp copy error page=1 message="upload failed" detail="kept in failed/ · retry 2min"
            fi
        else
            log "copy: convert failed"; rm -f "$gray" "$out" "$raw"
            disp copy error page=1 message="convert failed" detail="kept in failed/"
        fi
        ;;

    file)
        gray="$WORK/$TS-gray.png"
        out="$SCANNED_MOUNT/$TS-bw.png"
        if png_one "$gray" && python3 /opt/scanner/binarize.py "$gray" "$out" "${BW_RATIO:-0.85}"; then
            log "file: saved $out"
            disp file done page=1
        else
            log "file: convert failed"; rm -f "$out" "$raw"
            disp file error page=1 message="save failed" detail="check File share"
        fi
        rm -f "$gray"
        ;;

    email)
        out="$WORK/$TS-color.png"
        if png_one "$out"; then
            if mv -f "$out" "$SCANNED_MOUNT/$TS-color.png"; then
                log "email: saved $SCANNED_MOUNT/$TS-color.png"
                disp email done page=1
            else
                log "email: mv to share FAILED (kept in $WORK)"
                disp email error page=1 message="save failed" detail="check File share"
            fi
        else
            log "email: convert failed"; rm -f "$out" "$raw"
            disp email error page=1 message="convert failed" detail="kept in failed/"
        fi
        ;;

    *)
        log "single-encode: unknown action '$ACTION'"
        exit 1
        ;;
esac
exit 0
