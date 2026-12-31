#!/bin/sh
# scanner-usb-watchdog.sh — keep scanbd actually polling the scanner.
# Runs every 30 s from scanner-usb-watchdog.timer. Handles:
#   - device on USB but scanbd inactive          -> start it
#   - scanbd alive but no polling threads        -> restart it
#   - still no polling (USB interface missing /
#     device enumerated half-way, e.g. after a
#     VirtualHere-style claim or a flaky replug)  -> USB unbind/bind re-probe
# Healthy = scanbd has 5 threads (main + libusb_event + 3 polling); a scanbd
# that logged "no devices, not starting any polling thread" has 4 or 2.
log() { logger -t scanner-watchdog "$*"; }

dev=$(for d in /sys/bus/usb/devices/*; do
        [ -f "$d/idVendor" ] || continue
        if [ "$(cat "$d/idVendor" 2>/dev/null)" = "04a9" ] && \
           [ "$(cat "$d/idProduct" 2>/dev/null)" = "1905" ]; then
            basename "$d"; break
        fi
      done)
[ -n "$dev" ] || exit 0          # scanner not on USB -> wait for udev add

nt() { pid=$(systemctl show -p MainPID --value scanbd); ls /proc/"$pid"/task 2>/dev/null | wc -l; }

if ! systemctl is-active --quiet scanbd; then
    log "scanner on USB ($dev) but scanbd inactive -> starting"
    systemctl start scanbd; sleep 2
fi

[ "$(nt)" -ge 5 ] && exit 0

log "scanner on USB ($dev) but scanbd has $(nt) thread(s) (not polling) -> restart scanbd"
systemctl restart scanbd; sleep 2
[ "$(nt)" -ge 5 ] && { log "recovered after scanbd restart"; exit 0; }

if ! ls -d /sys/bus/usb/devices/"$dev":1.* >/dev/null 2>&1; then
    log "no USB interface for $dev -> re-probing (unbind/bind)"
fi
echo "$dev" > /sys/bus/usb/drivers/usb/unbind 2>/dev/null || true
sleep 1
echo "$dev" > /sys/bus/usb/drivers/usb/bind 2>/dev/null
sleep 2
systemctl restart scanbd; sleep 2
if [ "$(nt)" -ge 5 ]; then
    log "recovered after USB re-probe ($dev)"
else
    log "STILL not polling after USB re-probe (threads=$(nt))"
fi
exit 0
