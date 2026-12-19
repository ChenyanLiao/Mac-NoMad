#!/bin/bash
set -euo pipefail

SUPPORT="$HOME/Library/Application Support/ipad-watchdog"
WATCHDOG="$SUPPORT/ipad-watchdog"
APP="/Applications/iPad随航.app"

is_connected() {
    /usr/sbin/system_profiler SPDisplaysDataType 2>/dev/null | grep -qiE "Sidecar Display|Connection Type: AirPlay"
}

echo "[sidecar-rescue] 1/4 清理可能卡死的随航进程..."
pkill -x SidecarDisplayAgent 2>/dev/null || true
pkill -x SidecarRelay 2>/dev/null || true
sleep 1
# macOS 27+ 的 SidecarRelay 会忽略普通 SIGTERM，必须补一次 SIGKILL 才能真正重启
pkill -9 -x SidecarRelay 2>/dev/null || true
sleep 3

echo "[sidecar-rescue] 2/4 解除暂停与退避，唤醒显示器..."
mkdir -p "$SUPPORT"
rm -f "$SUPPORT/pause" "$SUPPORT/retry-state" "$SUPPORT/panel.off" "$SUPPORT/vdisplay.off"
/usr/bin/caffeinate -u -t 5 >/dev/null 2>&1 &

echo "[sidecar-rescue] 3/4 确保 iPad随航.app 与虚拟屏在线..."
if [ -d "$APP" ] && ! pgrep -f "$APP/Contents/MacOS/iPad随航" >/dev/null 2>&1; then
    /usr/bin/open -a "$APP" --args --background
    sleep 2
fi

echo "[sidecar-rescue] 4/4 触发强制重连..."
for attempt in 1 2; do
    touch "$SUPPORT/force-reconnect"
    if [ -x "$WATCHDOG" ]; then
        "$WATCHDOG"
    else
        echo "[sidecar-rescue] 错误：未找到 $WATCHDOG" >&2
        exit 1
    fi
    sleep 1
    if is_connected; then
        echo "[sidecar-rescue] 成功（第 ${attempt} 次）：iPad 随航已连接。"
        exit 0
    fi
    if [ "$attempt" -eq 1 ]; then
        echo "[sidecar-rescue] 首次未连上，等待 3 秒后重试一次..."
        sleep 3
    fi
done

echo "[sidecar-rescue] 两次尝试均未连接，请确认 iPad 在附近且未关机（必要时重启一次 iPad），并查看日志：$SUPPORT/watchdog.log"
tail -n 6 "$SUPPORT/watchdog.log" 2>/dev/null || true
exit 1
