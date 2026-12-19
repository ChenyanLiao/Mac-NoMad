#!/bin/bash
set -euo pipefail

SKILL_ROOT="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
TPL_DIR="$SKILL_ROOT/templates"
BIN_DIR="$HOME/bin"
ZSHRC="$HOME/.zshrc"

mkdir -p "$BIN_DIR"
for name in sidecar-rescue set-ipad-resolution mac-power-mode; do
    cp "$TPL_DIR/${name}.sh" "$BIN_DIR/$name"
    chmod +x "$BIN_DIR/$name"
    echo "Installed: $BIN_DIR/$name"
done

touch "$ZSHRC"
if ! grep -q 'brew shellenv' "$ZSHRC" 2>/dev/null; then
    cat >> "$ZSHRC" <<'EOF'

# Homebrew (Apple Silicon)
if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
fi
EOF
fi
if ! grep -q 'HOME/bin' "$ZSHRC" 2>/dev/null; then
    cat >> "$ZSHRC" <<'EOF'

# Local user scripts (sidecar-rescue, set-ipad-resolution, mac-power-mode)
export PATH="$HOME/bin:$PATH"
EOF
fi
echo "Updated PATH entries in $ZSHRC (idempotent)."
