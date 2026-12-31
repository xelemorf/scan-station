#!/bin/bash
# retry-failed.sh — retry Paperless uploads left in /var/lib/scanner/failed (scanner-retry.timer).
set -u
. /etc/scanner/scan.env
F=/var/lib/scanner/failed
[ -d "$F" ] || exit 0

shopt -s nullglob
for f in "$F"/*.png "$F"/*.pdf; do
    b=$(basename "$f")
    case "$b" in
        *.pdf) title="Multipage scan $b" ;;
        *)     title="Scan $b" ;;
    esac
    if curl -sk --fail -m 300 --config /etc/scanner/curl.conf \
          -F "document=@$f" -F "title=$title" \
          "$PAPERLESS_URL/api/documents/post_document/" >/dev/null; then
        rm -f "$f"
        logger -t scanner "retry: uploaded $b"
    fi
done
exit 0
