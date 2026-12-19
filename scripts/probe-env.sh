#!/bin/bash
set -euo pipefail

echo "=== OS & Hardware ==="
sw_vers
sysctl -n machdep.cpu.brand_string hw.model 2>/dev/null || true
echo "user=$(whoami)"
echo "LocalHostName=$(scutil --get LocalHostName 2>/dev/null || hostname)"

echo "=== Toolchain ==="
xcode-select -p 2>&1 || echo "XCODE_CLT=MISSING"
if [ -x /opt/homebrew/bin/brew ]; then
    /opt/homebrew/bin/brew --version | head -n 1
elif command -v brew >/dev/null 2>&1; then
    brew --version | head -n 1
else
    echo "HOMEBREW=MISSING"
fi

echo "=== Security & Login ==="
fdesetup status 2>&1 || true
echo "autoLoginUser=$(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null || echo NONE)"

echo "=== Ports (localhost) ==="
nc -z -G 1 127.0.0.1 22 >/dev/null 2>&1 && echo "PORT_22=OPEN" || echo "PORT_22=CLOSED"
nc -z -G 1 127.0.0.1 5900 >/dev/null 2>&1 && echo "PORT_5900=OPEN" || echo "PORT_5900=CLOSED"

echo "=== Power (pmset) ==="
pmset -g 2>/dev/null | grep -E "autorestart|disksleep|displaysleep|womp|tcpkeepalive|sleep " || true

echo "=== AirDrop ==="
defaults read com.apple.sharingd DiscoverableMode 2>/dev/null || echo "DEFAULT"

echo "=== Displays ==="
system_profiler SPDisplaysDataType 2>/dev/null | grep -A 30 "Displays:" || true

echo "=== Network & Fake-IP Proxy Detection ==="
ifconfig 2>/dev/null | grep -E "^(en[0-9]+|utun[0-9]+):|inet " | head -n 30 || true
if ifconfig 2>/dev/null | grep -q "198\.18\.0\.1"; then
    echo "WARNING: Active Fake-IP TUN (198.18.0.1) detected — follow references/proxy-and-tailscale.md!"
fi
if [ -d "/Applications/Shadowrocket.app" ]; then
    SR_STAT="$(scutil --nc status "Shadowrocket" 2>/dev/null | sed -n '1p' || true)"
    echo "SHADOWROCKET_APP=INSTALLED (${SR_STAT:-unknown})"
fi
if [ -x /opt/homebrew/bin/tailscale ]; then
    /opt/homebrew/bin/tailscale status 2>&1 | head -n 5 || true
else
    echo "TAILSCALE=NOT_INSTALLED"
fi

echo "=== Paired / USB iPad ==="
ioreg -p IOUSB -w 0 2>/dev/null | grep -i "iPad" || echo "USB_IPAD=NONE"
system_profiler SPBluetoothDataType 2>/dev/null | grep -iE "ipad" | head -n 10 || true

echo "=== Installed Companion Apps ==="
for app in "BetterDisplay.app" "Remote.app" "iPad随航.app"; do
    [ -d "/Applications/$app" ] && echo "APP_INSTALLED=$app"
done
