#!/bin/sh
# scanner-wait-net.sh — boot guard for the scan station.
# Wait until the network (WiFi) is actually ready, then bring up the scanned-share
# automount and prove the share answers (CIFS can fail if WiFi is still associating).
set -u
log() { logger -t scanner-guard "$*"; }

net_ready() {
    ip route get 192.0.2.20 >/dev/null 2>&1
}

i=0
while [ "$i" -lt 150 ]; do
    i=$((i + 1))
    net_ready && break
    sleep 2
done
if ! net_ready; then
    log "network never became ready (route to 192.0.2.20 missing after 300s)"
    exit 1
fi
log "network ready after ~$((i * 2))s"

j=0
while [ "$j" -lt 40 ]; do
    j=$((j + 1))
    systemctl start mnt-scanned.automount 2>/dev/null
    if timeout 8 ls /mnt/scanned/_USAGE.txt >/dev/null 2>&1; then
        log "scanned share automount OK (attempt $j)"
        /usr/local/sbin/scanner-notify.py online >/dev/null 2>&1 || log "notify online failed"
        exit 0
    fi
    sleep 3
done
log "scanned share automount FAILED after retries"
exit 1
