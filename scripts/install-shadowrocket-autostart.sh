#!/bin/bash
set -euo pipefail

if [ ! -d "/Applications/Shadowrocket.app" ]; then
    echo "ERROR: /Applications/Shadowrocket.app not found." >&2
    exit 1
fi

SKILL_ROOT="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
BIN_DIR="$HOME/bin"
AGENT_DIR="$HOME/Library/LaunchAgents"
SCRIPT_DEST="$BIN_DIR/shadowrocket-autostart"
PLIST_DEST="$AGENT_DIR/com.local.shadowrocket-autostart.plist"
LOG_FILE="$HOME/Library/Logs/shadowrocket-autostart.log"

mkdir -p "$BIN_DIR" "$AGENT_DIR" "$HOME/Library/Logs"
cp "$SKILL_ROOT/templates/shadowrocket-autostart.sh" "$SCRIPT_DEST"
chmod +x "$SCRIPT_DEST"

cat > "$PLIST_DEST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key>
	<string>com.local.shadowrocket-autostart</string>
	<key>ProgramArguments</key>
	<array>
		<string>${SCRIPT_DEST}</string>
	</array>
	<key>RunAtLoad</key>
	<true/>
	<key>LimitLoadToSessionType</key>
	<string>Aqua</string>
	<key>StandardErrorPath</key>
	<string>${LOG_FILE}</string>
</dict>
</plist>
EOF

plutil -lint "$PLIST_DEST"
launchctl bootout "gui/$(id -u)/com.local.shadowrocket-autostart" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST_DEST"
echo "Installed and loaded: $PLIST_DEST"
echo "Reminder: ensure Shadowrocket [General] has always-real-ip and DIRECT rules for Tailscale before rebooting."
