#!/bin/bash
set -euo pipefail

# Wait up to 30s after login for an active Wi-Fi/Ethernet IP before starting Shadowrocket
for _ in $(seq 1 15); do
    if /sbin/ifconfig en0 2>/dev/null | grep -q "inet " || /sbin/ifconfig en1 2>/dev/null | grep -q "inet "; then
        break
    fi
    sleep 2
done

# Give Shadowrocket helper a moment to finish initializing
sleep 2

if /usr/sbin/scutil --nc status "Shadowrocket" 2>/dev/null | sed -n '1p' | grep -qx "Connected"; then
    exit 0
fi

# Start the last selected Shadowrocket node/config once at login (respects later manual disconnects)
/usr/sbin/scutil --nc start "Shadowrocket" >/dev/null 2>&1 || true
