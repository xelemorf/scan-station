#!/bin/bash
# page-encode.sh NNN — background multipage page encoder (spawned by scanner.sh scan).
# mp/page-NNN.pnm -> mp/page-NNN.png (1-bit B/W), then touch pulse and make sure the
# multipage finalizer is waiting. Runs while the scanner parks the head.
set -u
. /etc/scanner/scan.env
log() { logger -t scanner "$*"; }
disp() { timeout 2 python3 /opt/scanner/epd/status_set.py "$@" >/dev/null 2>&1 || true; }
MP=/var/lib/scanner/mp
FAILED=/var/lib/scanner/failed
mkdir -p "$FAILED"

nn="${1:-}"
[ -n "$nn" ] || exit 1
pnm="$MP/page-$nn.pnm"
png="$MP/page-$nn.png"
tmp="$MP/page-$nn.tmp.png"   # .png ext: PIL infers format from it

[ -f "$pnm" ] || { log "page-encode: $pnm missing"; exit 1; }

if python3 /opt/scanner/binarize.py "$pnm" "$tmp" "${BW_RATIO:-0.85}"; then
    mv -f "$tmp" "$png"        # png appears before pnm goes -> page index max stays valid
    rm -f "$pnm"
    touch "$MP/pulse"
    cnt=$(find "$MP" -maxdepth 1 -name 'page-*.png' | wc -l | tr -d ' ')
    disp scan page_done page="$((10#$nn))" pages="$cnt"
    log "scan: page $nn encoded"
    if ! pgrep -f '/opt/scanner/multipage-finalize.sh' >/dev/null 2>&1; then
        setsid /opt/scanner/multipage-finalize.sh </dev/null >/dev/null 2>&1 &
    fi
else
    rm -f "$tmp"
    mv -f "$pnm" "$FAILED/" 2>/dev/null
    disp scan error page="$((10#$nn))" message="encode failed" detail="page kept in failed/"
    log "page-encode: binarize failed for page $nn"
    exit 1
fi
exit 0
