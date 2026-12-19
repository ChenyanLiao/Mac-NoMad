#!/bin/bash
set -euo pipefail

HOST=""
PORT="22"
USER_NAME="$(whoami)"
REMOTE_SCRIPT="$HOME/bin/sidecar-rescue"
SHORTCUT_NAME="唤醒随航"
OUTPUT=""

usage() {
    cat <<EOF
用法：$0 --host <TAILSCALE_IP_OR_HOST> [选项]

选项：
  --host HOST       必填。目标 Mac 的 Tailscale IP 或主机名（如 100.x.y.z）
  --port PORT       SSH 端口（默认：22）
  --user USER       SSH 用户名（默认：当前用户 $(whoami)）
  --script PATH     远程执行脚本路径（默认：$HOME/bin/sidecar-rescue）
  --name NAME       快捷指令名称（默认：唤醒随航）
  --output PATH     输出已签名 .shortcut 文件路径（默认：./<NAME>.shortcut）
  -h, --help        显示帮助

安全说明：本脚本绝不写入任何 SSH 密码；导入 iPad 后请在快捷指令中手动填入一次密码。
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --host) HOST="$2"; shift 2 ;;
        --port) PORT="$2"; shift 2 ;;
        --user) USER_NAME="$2"; shift 2 ;;
        --script) REMOTE_SCRIPT="$2"; shift 2 ;;
        --name) SHORTCUT_NAME="$2"; shift 2 ;;
        --output) OUTPUT="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "未知参数：$1" >&2; usage >&2; exit 1 ;;
    esac
done

if [ -z "$HOST" ]; then
    echo "错误：必须传入 --host <TAILSCALE_IP_OR_HOST>" >&2
    usage >&2
    exit 1
fi

if [ -z "$OUTPUT" ]; then
    OUTPUT="./${SHORTCUT_NAME}.shortcut"
fi

if ! command -v shortcuts >/dev/null 2>&1; then
    echo "错误：当前 macOS 缺少 shortcuts 命令行工具。" >&2
    exit 1
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
PLIST_PATH="$TMP_DIR/shortcut.plist"
UNSIGNED_PATH="$TMP_DIR/unsigned.shortcut"

python3 - "$PLIST_PATH" "$HOST" "$PORT" "$USER_NAME" "$REMOTE_SCRIPT" "$SHORTCUT_NAME" <<'PYEOF'
import plistlib, sys, uuid

out_path, host, port, user_name, remote_script, shortcut_name = sys.argv[1:]
ssh_uuid = str(uuid.uuid4()).upper()
res_uuid = str(uuid.uuid4()).upper()

doc = {
    "WFWorkflowActions": [
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.runsshscript",
            "WFWorkflowActionParameters": {
                "UUID": ssh_uuid,
                "WFSSHAuthenticationType": "Password",
                "WFSSHHost": host,
                "WFSSHPort": str(port),
                "WFSSHUser": user_name,
                "WFSSHScript": remote_script,
            },
        },
        {
            "WFWorkflowActionIdentifier": "is.workflow.actions.showresult",
            "WFWorkflowActionParameters": {
                "UUID": res_uuid,
                "Text": {
                    "Value": {
                        "attachmentsByRange": {
                            "{0, 1}": {
                                "OutputName": "Shell Script Result",
                                "OutputUUID": ssh_uuid,
                                "Type": "ActionOutput",
                            }
                        },
                        "string": "\ufffc",
                    },
                    "WFSerializationType": "WFTextTokenString",
                },
            },
        },
    ],
    "WFWorkflowClientVersion": "2700.0.4",
    "WFWorkflowHasOutputFallback": False,
    "WFWorkflowHasShortcutInputVariables": False,
    "WFWorkflowIcon": {
        "WFWorkflowIconGlyphNumber": 61440,
        "WFWorkflowIconStartColor": 463140863,
    },
    "WFWorkflowImportQuestions": [],
    "WFWorkflowInputContentItemClasses": [],
    "WFWorkflowMinimumClientVersion": 900,
    "WFWorkflowMinimumClientVersionString": "900",
    "WFWorkflowName": shortcut_name,
    "WFWorkflowOutputContentItemClasses": [],
    "WFWorkflowTypes": [],
}

with open(out_path, "wb") as f:
    plistlib.dump(doc, f, fmt=plistlib.FMT_BINARY)
PYEOF

plutil -lint "$PLIST_PATH"
cp "$PLIST_PATH" "$UNSIGNED_PATH"
shortcuts sign --mode anyone --input "$UNSIGNED_PATH" --output "$OUTPUT"
ls -lh "$OUTPUT"
echo "已生成签名快捷指令：${OUTPUT}（未包含任何密码，导入 iPad 后请手动填写 Mac 密码一次）"
