#!/bin/bash
set -euo pipefail

SUPPORT="$HOME/Library/Application Support/ipad-watchdog"
SIZE_FILE="$SUPPORT/vdisplay-size"
APP="/Applications/iPad随航.app"

if [ $# -ne 1 ]; then
    CUR=$(cat "$SIZE_FILE" 2>/dev/null || echo "1194x834（默认）")
    echo "当前虚拟屏逻辑分辨率：$CUR"
    echo "用法：$0 <宽x高>"
    echo "常见预设（2x HiDPI 物理像素为 2 倍）："
    echo "  $0 1194x834   # iPad Pro 11\"（默认清晰）"
    echo "  $0 1408x970   # iPad Pro 11\"（更多空间）"
    echo "  $0 1366x1024  # iPad Pro 12.9\""
    echo "  $0 1180x820   # iPad Air 10.9\" / 11\""
    echo "  $0 1133x744   # iPad mini 6 / 7"
    exit 0
fi

RES=$(echo "$1" | tr '[:upper:]×' '[:lower:]x' | tr -d ' ')
if ! echo "$RES" | grep -Eq '^[0-9]{3,4}x[0-9]{3,4}$'; then
    echo "错误：格式应为 宽x高（例如 1194x834 或 1408x970）" >&2
    exit 1
fi

W="${RES%x*}"
H="${RES#*x}"
if [ "$W" -lt 640 ] || [ "$W" -gt 3840 ] || [ "$H" -lt 480 ] || [ "$H" -gt 2400 ]; then
    echo "错误：超出支持范围（宽 640-3840，高 480-2400）" >&2
    exit 1
fi

mkdir -p "$SUPPORT"
echo "${W}x${H}" > "$SIZE_FILE"
echo "已设置虚拟屏逻辑分辨率为：${W}x${H}"

if pgrep -f "$APP/Contents/MacOS/iPad随航" >/dev/null 2>&1; then
    echo "正在重启 iPad随航.app 使新分辨率生效..."
    pkill -f "$APP/Contents/MacOS/iPad随航" 2>/dev/null || true
    sleep 1
    /usr/bin/open -a "$APP" --args --background
fi
echo "完成。请查看日志：$SUPPORT/vdisplay.log"
