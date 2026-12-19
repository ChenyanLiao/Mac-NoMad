#!/bin/bash
set -euo pipefail

MODE="${1:-status}"
case "$MODE" in
    travel)
        echo "切换为【移动充电宝模式】（autorestart=0 防背包内自动开机积热）..."
        sudo /usr/bin/pmset -a autorestart 0 womp 1 tcpkeepalive 1 disksleep 0 displaysleep 20
        /usr/bin/pmset -g
        ;;
    home)
        echo "切换为【家用常电服务器模式】（autorestart=1 断电恢复自动开机）..."
        sudo /usr/bin/pmset -a autorestart 1 womp 1 tcpkeepalive 1 disksleep 10 displaysleep 10
        /usr/bin/pmset -g
        ;;
    status)
        /usr/bin/pmset -g
        ;;
    *)
        echo "用法：$0 [travel|home|status]" >&2
        exit 1
        ;;
esac
