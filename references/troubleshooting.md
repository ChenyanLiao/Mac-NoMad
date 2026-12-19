# 实战排错手册

所有条目均来自真实 **M4 Mac mini（macOS 27.3）+ iPad Pro 2018 11"（iPadOS 26.7.1）** 联调实录。

---

## 1. `SidecarErrorDomain (-201)` / `The device timed out.`（有线无线均失败）

### 排查步骤

1. **先做对照测试**：在 Mac 顶部「控制中心 → 屏幕镜像」手动点目标 iPad，看是只有 `Watchdog` 失败还是系统本身也失败。
2. **检查 Mac 端 `SidecarRelay` 是否僵死**（**重要发现**）：
   - 实测 macOS 27.3 的 `/usr/libexec/SidecarRelay` 会**忽略普通 `SIGTERM`**！普通的 `pkill -x SidecarRelay` 无法重启它。
   - 必须使用 **`pkill -9 -x SidecarRelay`**（`templates/sidecar-rescue.sh` 已内置此修复）。
3. **检查 Mac 端 `com.apple.sidecar` 日志**：
   ```bash
   /usr/bin/log show --last 3m \
     --predicate 'subsystem == "com.apple.sidecar" AND category != "core"' --style compact
   ```
   若看到 `AVC negotiate offer` 发出后整整 10 秒关闭并报 `(-201)`，且 `rapportd` 的 `anpi0` DirectLink 显示 `error: NoError`，说明**根因在 iPad 端**。
4. **通过 Type-C 只读诊断 iPad 内部日志**（需要 `brew install libimobiledevice`）：
   ```bash
   idevicepair validate
   ideviceinfo -k ProductVersion
   idevicesyslog | grep -iE "SidecarRelay|token 330|XPC publisher|RDLink"
   ```
   **真实经典特征**：
   ```text
   rapportd: XPC publisher triggered: token 330
   SidecarRelay[xxx]: === com.apple.sidecar-relay.server ===
   rapportd: ### XPC publisher reply failed: token 330, kResponseErr (Connection interrupted)
   ```
   出现该报错（往往伴随 `JetsamEvent` 中记录 `SidecarRelay`）时，说明 **iPad 端 `SidecarRelay` 状态卡死**。
5. **修复**：
   - **完整重启一次 iPad**（或经用户同意后用 `idevicediagnostics restart`）；重启后重新运行 `sidecar-rescue`，实测约 **7 秒一次成功**。
   - 若重启仍无效：在 iPad 上执行 **设置 → 通用 → 传输或还原 iPad → 还原 → 还原位置与隐私**（不丢个人数据，仅重置信任证书），重插 Type-C 点「信任」。

---

## 2. `(-1010)` / `(-501)` 无法连接弹窗循环轰炸

- 弹窗所属进程是 **`UserNotificationCenter`**（不是 `SidecarDisplayAgent`，也不是桌面小组件 `NotificationCenter`）。
- 常见诱因：iPad 不在蓝牙范围、深度休眠、关机或电量耗尽。
- `ipad-sidecar-display` 已内置窗口特征检测 + 清理 + 指数退避（`20s → 300s`）。
- 临时安静：`touch "$HOME/Library/Application Support/ipad-watchdog/pause"`；恢复：`rm "$HOME/Library/Application Support/ipad-watchdog/pause"`。

---

## 3. 接了物理显示器却被抢走主屏 / 分辨率被锁成 iPad 比例

- **情况 A（镜像模式误判无头）**：在家插着 4K/240Hz 显示器时，`watchdog.log` 仍输出 `开机默认：iPad 已设为主屏`。
  - **根因**：当随航设为「镜像」且 iPad 为 Master Mirror 时，`CGGetActiveDisplayList()` 不会返回被镜像的物理显示器，导致 `physicalDisplay()` 误判为无头模式。
  - **修复**：本技能的 [patch-ipad-sidecar.py](../scripts/patch-ipad-sidecar.py) 已将 `physicalDisplay()` 改为 **`CGGetOnlineDisplayList()`**，并在 `applyBootMainPreference()` 中加了 `physicalDisplay() != nil` 保护。
- **情况 B（macOS 记住了旧的 Mirror 拓扑）**：虚拟屏已经正常回收（`vdisplay.log` 出现 `实体屏在位，回收自动创建的虚拟屏`），但物理显示器仍显示 `Mirror: On` / `Master Mirror = Sidecar Display` 且分辨率被压成 iPad 比例（如 `1116×834`）。
  - **根因**：macOS WindowServer 记住了此前「物理屏镜像到 iPad」的组合，重新插线时自动恢复。
  - **修复**：在 **系统设置 → 显示器** 把 iPad 改为「用作单独显示器」并将物理显示器设为主屏（或用 `CGConfigureDisplayMirrorOfDisplay(cfg, d, kCGNullDirectDisplay)` + `CGCompleteDisplayConfiguration(cfg, .permanently)` 解除镜像并把物理显示器移回 `(0, 0)`）。提交 `.permanently` 后 macOS 会永久记住扩展模式。

---

## 4. `Tailscale` 重启后掉线（`EOF` / `unexpected state: NoState`）

- 参见 [Tailscale × Shadowrocket 共存指南](./proxy-and-tailscale.md)：检查 `dig +short controlplane.tailscale.com` 是否返回了 `198.18.x.x` 假 IP。在 Shadowrocket `[General]` 中加入 `always-real-ip = *.tailscale.com, *.tailscale.io, *.ts.net` 与 `tun-excluded-routes = 100.64.0.0/10` 即可根治。

---

## 5. `sidecar-rescue` 误报「已连接」

- 若虚拟屏名称中包含 `iPad` 字样，简单的 `grep -i iPad` 会把虚拟屏当成真实随航屏。
- 本技能补丁已将虚拟屏命名为 `虚拟屏 <W>x<H>`，且 `sidecar-rescue` 精确匹配 `Sidecar Display|Connection Type: AirPlay`。

---

## 6. Homebrew 7.0 非交互安装卡住 / `brew services` 警告

- Homebrew 7.0 在某些依赖安装时会打印 `Do you want to proceed with the installation? [y/n]`，Agent 运行时需留意标准输入提示并确认。
- `sudo brew services start tailscale` 提示 `Taking root:admin ownership of some tailscale paths` 属正常行为（因为系统级 `LaunchDaemon` 必须以 `root` 运行）。日后若需 `brew upgrade tailscale`，先按提示处理权限即可。

---

## 7. 常用诊断命令速查

```bash
# 查看在线/活动显示器与刷新率
system_profiler SPDisplaysDataType | grep -A 35 "Displays:"

# 查看守卫状态与日志
"$HOME/Library/Application Support/ipad-watchdog/ipad-here"
tail -n 30 "$HOME/Library/Application Support/ipad-watchdog/watchdog.log"
tail -n 30 "$HOME/Library/Application Support/ipad-watchdog/vdisplay.log"

# 检查 LaunchAgents / Tailscale Daemon
launchctl list | grep -E "ipad|shadowrocket"
tailscale status
scutil --nc status "Shadowrocket" | head -n 1

# 检查电源策略与保活断言
pmset -g | grep -E "autorestart|disksleep|displaysleep|womp|tcpkeepalive|sleep "

# 卸载随航工具
cd <work-dir>/ipad-sidecar-display/build/dist && ./uninstall.sh
```
