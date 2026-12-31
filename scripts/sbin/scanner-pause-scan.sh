#!/bin/bash
# scanner-pause-scan.sh ACTION — trigger a scan without killing scanbd:
# SIGUSR1 makes scanbd stop its polling threads (sane_close → device released),
# then scanner.sh runs as saned exactly like a button press, then SIGUSR2
# restarts the polling threads.  No stop/kill, no USB stack ripping.
set -u
ACTION="${1:-copy}"
log() { logger -t scanner-iter "$*"; }
PID=$(systemctl show -p MainPID --value scanbd)
[ "${PID:-0}" -gt 1 ] || { log "scanbd main pid unknown"; exit 1; }
threads() { ls /proc/"$PID"/task 2>/dev/null | wc -l; }
TH0=$(threads)
log "start $ACTION (scanbd $PID, threads $TH0)"
kill -USR1 "$PID" || { log "SIGUSR1 failed"; exit 1; }
i=0; while [ "$i" -lt 30 ]; do i=$((i+1)); sleep 0.3; [ "$(threads)" -lt "$TH0" ] && break; done
log "paused: threads=$(threads) (was $TH0, waited ${i}×0.3s)"
[ "$(threads)" -lt "$TH0" ] || { log "pause did not happen, aborting"; kill -USR2 "$PID" 2>/dev/null; exit 1; }
DEV=$(journalctl -u scanbd -n 300 --no-pager 2>/dev/null | grep -o 'genesys:libusb:[0-9:]*' | tail -1)
[ -n "$DEV" ] || DEV="genesys:libusb:001:$(printf '%03d' $(lsusb | grep '04a9:1905' | grep -o 'Device [0-9]*' | grep -o '[0-9]*' | sed 's/^0*//'))"
t0=$(date +%s)
runuser -u saned -g scanner -- env SCANBD_ACTION="$ACTION" SCANBD_DEVICE="$DEV" /etc/scanbd/scripts/scanner.sh
rc=$?
log "scan $ACTION rc=$rc secs=$(( $(date +%s) - t0 )) dev=$DEV"
sleep 1
kill -USR2 "$PID" 2>/dev/null
i=0; while [ "$i" -lt 60 ]; do i=$((i+1)); sleep 0.3; [ "$(threads)" -ge "$TH0" ] && break; done
log "resumed: threads=$(threads) (target $TH0)"
exit $rc
