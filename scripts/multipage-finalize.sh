#!/bin/bash
# multipage-finalize.sh — flush the Paperless multipage session after MULTIPAGE_IDLE s of quiet.
set -u
. /etc/scanner/scan.env
log() { logger -t scanner "$*"; }
disp() { timeout 2 python3 /opt/scanner/epd/status_set.py "$@" >/dev/null 2>&1 || true; }

MP=/var/lib/scanner/mp
WORK=/var/lib/scanner/work
FAILED=/var/lib/scanner/failed
mkdir -p "$WORK" "$FAILED"

exec 201>"$MP/.finalize.lock"
flock -n 201 || exit 0            # single instance

while :; do
    [ -f "$MP/pulse" ] || exit 0  # session already flushed
    last=$(stat -c %Y "$MP/pulse" 2>/dev/null) || exit 0
    now=$(date +%s)
    if [ ! -f "$MP/flush" ] && [ $((now - last)) -lt "$MULTIPAGE_IDLE" ]; then
        sleep 1                   # no COPY flush pending: wait for idle timeout
        continue
    fi
    # background page encoders still working (page-NNN.pnm without .png)? keep waiting
    if [ -n "$(find "$MP" -maxdepth 1 -name 'page-*.pnm' -print -quit)" ]; then
        sleep 1
        continue
    fi
    break
done

exec 200>"$MP/.lock"
flock -w 180 200 || exit 1

# re-check the quiet window while holding the lock (a new page may have arrived)
last=$(stat -c %Y "$MP/pulse" 2>/dev/null) || exit 0
now=$(date +%s)
if [ ! -f "$MP/flush" ] && [ $((now - last)) -lt "$MULTIPAGE_IDLE" ]; then exit 0; fi
[ -z "$(find "$MP" -maxdepth 1 -name 'page-*.pnm' -print -quit)" ] || exit 0

pages=$(find "$MP" -maxdepth 1 -name 'page-*.png' | sort)
[ -n "$pages" ] || exit 0

cnt=$(printf '%s\n' $pages | wc -l | tr -d ' ')
disp scan uploading pages="$cnt"

out="$WORK/$(date +%Y%m%d-%H%M%S)-bw-multipage.pdf"
if ! img2pdf $pages -o "$out" 2>/dev/null; then
    log "multipage: img2pdf failed — moving pages to failed/"
    disp scan error pages="$cnt" message="img2pdf failed" detail="pages kept · auto retry"
    mv -f $pages "$FAILED/" 2>/dev/null
    rm -f "$MP/pulse" "$MP/flush"
    exit 1
fi

if curl -sk --fail -m 300 --retry 2 --retry-delay 3 --config /etc/scanner/curl.conf \
      -F "document=@$out" -F "title=Multipage scan $(date '+%Y-%m-%d %H:%M')" \
      "$PAPERLESS_URL/api/documents/post_document/"; then
    # status FIRST: the spool files are the daemon's fallback, so writing
    # "uploaded" after deleting them lets it fall back to idle for one refresh
    disp scan uploaded pages="$cnt"
    rm -f $pages "$MP/pulse" "$MP/flush" "$out"
    log "multipage: uploaded $out to paperless"
else
    disp scan error pages="$cnt" message="upload failed" detail="pages kept · auto retry"
    mv -f "$out" "$FAILED/" 2>/dev/null
    mv -f $pages "$FAILED/" 2>/dev/null
    rm -f "$MP/pulse" "$MP/flush"
    log "multipage: upload failed — moved to $FAILED"
fi
exit 0
