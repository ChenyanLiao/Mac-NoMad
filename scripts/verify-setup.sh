#!/bin/bash
set -euo pipefail

PASS=0
WARN=0
FAIL=0

ok()   { printf "✅ %s\n" "$1"; PASS=$((PASS+1)); }
warn() { printf "⚠️  %s\n" "$1"; WARN=$((WARN+1)); }
bad()  { printf "❌ %s\n" "$1"; FAIL=$((FAIL+1)); }

echo "=== 1. FileVault & Auto-login ==="
if fdesetup status 2>/dev/null | grep -qi "Off"; then
    ok "FileVault is Off"
else
    bad "FileVault is not Off: $(fdesetup status 2>&1 || true)"
fi

AUTO_USER="$(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null || true)"
if [ -n "$AUTO_USER" ]; then
    ok "autoLoginUser=$AUTO_USER"
else
    warn "autoLoginUser not set (Option 2 requires VNC/keyboard login after reboot)"
fi

echo "=== 2. Remote Rescue Ports (localhost) ==="
nc -z -G 1 127.0.0.1 22 >/dev/null 2>&1 && ok "SSH port 22 OPEN" || bad "SSH port 22 CLOSED"
nc -z -G 1 127.0.0.1 5900 >/dev/null 2>&1 && ok "VNC port 5900 OPEN" || bad "VNC port 5900 CLOSED"

echo "=== 3. Tailscale & Fake-IP DNS Check ==="
TS_BIN=""
if [ -x /opt/homebrew/bin/tailscale ]; then TS_BIN="/opt/homebrew/bin/tailscale"
elif command -v tailscale >/dev/null 2>&1; then TS_BIN="$(command -v tailscale)"
fi

if [ -n "$TS_BIN" ]; then
    TS_IP="$($TS_BIN ip -4 2>/dev/null | head -n 1 || true)"
    if [ -n "$TS_IP" ]; then
        ok "Tailscale online: $TS_IP"
        nc -z -G 2 "$TS_IP" 22 >/dev/null 2>&1 && ok "SSH over Tailscale ($TS_IP:22) OPEN" || bad "SSH over Tailscale CLOSED"
        nc -z -G 2 "$TS_IP" 5900 >/dev/null 2>&1 && ok "VNC over Tailscale ($TS_IP:5900) OPEN" || bad "VNC over Tailscale CLOSED"
    else
        bad "Tailscale not connected: $($TS_BIN status 2>&1 | head -n 3)"
    fi
else
    bad "tailscale binary not found"
fi

if [ -f /Library/LaunchDaemons/sh.brew.tailscale.plist ]; then
    ok "System LaunchDaemon sh.brew.tailscale.plist present"
else
    warn "sh.brew.tailscale.plist missing (GUI Tailscale cannot start before login)"
fi

if command -v dig >/dev/null 2>&1; then
    CP_IP="$(dig +short controlplane.tailscale.com 2>/dev/null | grep -E '^[0-9]+\.' | head -n 1 || true)"
    if echo "$CP_IP" | grep -qE '^198\.18\.'; then
        bad "controlplane.tailscale.com resolved to Fake-IP $CP_IP! Add always-real-ip in Shadowrocket [General]"
    elif [ -n "$CP_IP" ]; then
        ok "controlplane.tailscale.com real IP: $CP_IP"
    else
        warn "Could not resolve controlplane.tailscale.com"
    fi
fi

echo "=== 4. Proxy (Optional) ==="
if [ -d "/Applications/Shadowrocket.app" ]; then
    SR_STATUS="$(scutil --nc status "Shadowrocket" 2>/dev/null | sed -n '1p' || true)"
    [ -z "$SR_STATUS" ] && SR_STATUS="unknown"
    [ "$SR_STATUS" = "Connected" ] && ok "Shadowrocket Connected" || warn "Shadowrocket status: $SR_STATUS"
fi

echo "=== 5. Power & Wireless ==="
AUTORESTART="$(pmset -g 2>/dev/null | awk '$1=="autorestart"{print $2}')"
[ "$AUTORESTART" = "0" ] && ok "pmset autorestart=0 (safe for backpack/power bank)" || warn "pmset autorestart=$AUTORESTART (set to 0 for travel!)"
AIRDROP="$(defaults read com.apple.sharingd DiscoverableMode 2>/dev/null || echo DEFAULT)"
[ "$AIRDROP" = "Contacts Only" ] || [ "$AIRDROP" = "Off" ] && ok "AirDrop=$AIRDROP" || warn "AirDrop=$AIRDROP (recommend 'Contacts Only' to cut AWDL stutter)"

echo "=== 6. Headless Sidecar Components ==="
[ -d "/Applications/iPad随航.app" ] && ok "/Applications/iPad随航.app installed" || bad "/Applications/iPad随航.app missing"
SUPPORT="$HOME/Library/Application Support/ipad-watchdog"
[ -x "$SUPPORT/ipad-watchdog" ] && ok "ipad-watchdog installed" || bad "ipad-watchdog missing"
[ -s "$SUPPORT/target" ] && ok "Target iPad locked ($(cat "$SUPPORT/target"))" || warn "No target UUID locked in $SUPPORT/target"
[ -f "$SUPPORT/vdisplay-size" ] && ok "vdisplay-size=$(cat "$SUPPORT/vdisplay-size")" || warn "vdisplay-size not set (using compiled default)"
launchctl print "gui/$(id -u)/com.local.ipad-watchdog" >/dev/null 2>&1 && ok "LaunchAgent com.local.ipad-watchdog loaded" || bad "LaunchAgent com.local.ipad-watchdog not loaded"

for f in sidecar-rescue set-ipad-resolution mac-power-mode; do
    if [ -x "$HOME/bin/$f" ] && bash -n "$HOME/bin/$f" 2>/dev/null; then
        ok "$HOME/bin/$f executable & valid"
    else
        bad "$HOME/bin/$f missing or invalid"
    fi
done

echo "=== 7. Displays Snapshot ==="
system_profiler SPDisplaysDataType 2>/dev/null | grep -A 24 "Displays:" || true

echo ""
echo "Summary: PASS=$PASS WARN=$WARN FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
