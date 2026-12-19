---
name: nomad-mac
description: >-
  Reproducible Human-in-the-Loop runbook and automation toolkit to turn an Apple Silicon Mac mini
  or Mac Studio (tested on M4 Mac mini + macOS 27.3 + iPad Pro 2018 11" / iPadOS 26.7.1) into a
  portable, power-bank/UPS-ready headless mini-server that auto-connects an iPad via Sidecar as the
  sole primary HiDPI display with zero hardware dummy plugs, full physical-monitor coexistence,
  Tailscale + VNC/SSH rescue channel (compatible with Shadowrocket/Fake-IP TUN proxies), optional
  proxy autostart, and a signed iPad Rescue Shortcut. Use this skill whenever a user asks to run a
  Mac mini or Mac Studio headless with an iPad as its main screen, configure Sidecar auto-connect on
  boot, power a Mac mini/Studio with a power bank, AC station, or C8 HVDC UPS module, or troubleshoot
  Sidecar -1010 / -201 / Tailscale Fake-IP conflicts.
---

# Mac-NoMad — Mac mini / Mac Studio Headless Sidecar Server

将 Apple Silicon **Mac mini / Mac Studio** 配置为**「移动供电 + 无物理显示器（Headless）+ iPad 无线随航自动作为唯一主屏 + 跨网防失联救援底座」**的双栖便携小服务器：
- **出门**：拔掉显示器插上移动电源，按电源键自动登录桌面 → 自动创建匹配 iPad 比例的 2x HiDPI 虚拟屏 → 纯无线连接 iPad 并设为唯一主屏；
- **回家**：插回物理显示器（如 4K/240Hz OLED）自动回收虚拟屏，绝不抢占物理主屏与刷新率。

> 架构细节与硬件/兼容矩阵按需阅读：
> - [架构、供电与 iPad 分辨率矩阵](./references/architecture-and-hardware.md)
> - [Tailscale × Shadowrocket / Fake-IP TUN 共存指南](./references/proxy-and-tailscale.md)
> - [实战排错手册（-1010 / -201 / token 330 / 镜像误判）](./references/troubleshooting.md)

## 执行铁律（必须严格遵守）

1. **关卡制推进（Human-in-the-Loop）**：macOS TCC 隐私沙盒禁止静默开启「屏幕共享」、关闭 `FileVault` 或跳过首次系统授权弹窗。遇到 GUI 开关时用 `open "x-apple.systempreferences:..."` 唤起对应设置页，清楚说明点哪个开关，等用户回复后**必须用命令行程序化校验通过**，再进入下一阶段。
2. **严禁伪造开启状态**：不要用 `kickstart` 等老旧命令行假开「屏幕共享」（会导致无 TCC 录屏权限而连接黑屏）。必须在系统设置 GUI 手动开启并校验 TCP `22` 与 `5900` 端口为 `OPEN`。
3. **安全审计优先**：克隆第三方开源项目（`nishtica/ipad-sidecar-display`）后先审计源码，再应用本技能的 [patch-ipad-sidecar.py](./scripts/patch-ipad-sidecar.py) 并使用本机 `swiftc` 编译；**严禁运行未审计的预编译二进制或 `curl | bash` 安装第三方随航工具**。
4. **先修逃生通道，再改显示配置**：必须先确保 SSH (`22`)、VNC (`5900`) 和系统级 `tailscaled` 全部就绪，再部署虚拟屏与开机自动随航守护。
5. **零硬编码敏感信息**：禁止在脚本、日志、Shortcuts 或提交记录中硬编码密码、Token、邮箱、IP 或设备 UUID。

---

## Phase 0：环境探测与需求确认

1. 运行只读探测脚本：
   ```bash
   bash ./scripts/probe-env.sh
   ```
   汇报探测到的：机型/芯片、macOS 版本、当前物理显示器（含刷新率）、`Xcode CLT` / `Homebrew` 状态、`FileVault` / 自动登录、`22` / `5900` 端口、`pmset`、AirDrop 模式、是否存在 **Fake-IP TUN 代理（如 Shadowrocket `198.18.0.1`）**、蓝牙/USB 可见的 iPad 名称。
2. 向用户确认 **3 个关键决策**：
   - **虚拟屏逻辑分辨率**：推荐匹配 iPad 原生 2x HiDPI（如 iPad Pro 11" 为 `1194x834`，可选 `1408x970` 更多空间；见 [分辨率表](./references/architecture-and-hardware.md)）。后续随时可通过 `set-ipad-resolution` 秒切，无需重编译。
   - **开机登录策略**：
     - **选项 1（推荐，真正开机即连）**：关闭 FileVault + 开启系统「自动登录」。
     - **选项 2（兼顾防盗）**：仅关闭 FileVault，保留登录密码（重启后通过 VNC 看到登录界面输密码，或蓝牙键盘盲敲）。
   - **供电方式与可选代理自启**：
     - **Mac mini**（C8 8字口）：AC 逆变户外电源 / 外接 C8 HVDC PD 供电模块（如酷态科 10 号支架版）/ 硬改 PD；
     - **Mac Studio**（C5 三孔梅花口，功耗更高）：**仅建议使用足功率 AC 逆变户外电源**，切勿套用 Mac mini 的 C8 HVDC 模块；
     - 若检测到 `Shadowrocket`，确认是否顺便部署原生开机自启 `LaunchAgent`。
3. 提醒用户趁物理显示器还在：
   - Mac 与 iPad 登录同一 Apple ID（开 2FA），开启 Wi-Fi / 蓝牙 / 接力；
   - 在 Mac 右上角「控制中心 → 屏幕镜像」手动点通一次 iPad 无线随航（完成首次信任握手）后再断开。

---

## Phase 1：安装基础工具与构建防失联逃生底座

1. **安装工具链**（若探测未安装）：
   - 运行 `xcode-select --install` 触发弹窗，引导用户点击安装并校验 `xcode-select -p`。
   - 引导用户在终端自行运行 Homebrew 官方安装命令（勿在无 TTY 下硬跑交互式 `sudo`）：
     ```bash
     /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
     ```
2. **安装系统级 `tailscaled`（开机登录桌面前即联网）**：
   - `brew install tailscale`（**必须是公式版，严禁装 App Store / GUI 版**，避免与 Shadowrocket 等 VPN 互抢隧道）。
   - 引导用户在终端执行（需输入 `sudo` 密码）：
     ```bash
     sudo "$(brew --prefix)/bin/brew services start tailscale"
     sudo "$(brew --prefix)/bin/tailscale up"
     ```
   - 用户打开打印出的 `https://login.tailscale.com/a/...` 链接登录（个人版免费，支持 Google / Apple ID）。**提醒用户记住该账号，iPad 端必须登录同一账号。**
   - 若本机存在 **Shadowrocket / Fake-IP TUN 代理**，立即按 [Tailscale × Shadowrocket 共存指南](./references/proxy-and-tailscale.md) 配置 `DIRECT` 规则 + **`always-real-ip`** + **`tun-excluded-routes`**（否则重启后必现 `EOF` 掉线！）。
3. **GUI 开启 SSH、屏幕共享、关闭 FileVault（并按需开启自动登录）**：
   - 唤起设置页：`open "x-apple.systempreferences:com.apple.Sharing-Settings.extension"`
   - 引导用户手动打开：**① 屏幕共享**；**② 远程登录（SSH）**（建议允许远程用户完全磁盘访问权限）；**③ 关闭 FileVault**（隐私与安全性 → 文件保险箱）；若选选项 1，再前往「用户与群组」开启自动登录。
   - **程序化校验**：`fdesetup status` 为 `Off`、`22` 与 `5900` 端口在 `127.0.0.1` 与 Tailscale IP 上均为 `OPEN`、`tailscale ip -4` 拿到 `100.x.y.z`。

---

## Phase 2：定制编译与部署无硬件随航引擎

本方案基于 MIT 开源项目 [`nishtica/ipad-sidecar-display`](https://github.com/nishtica/ipad-sidecar-display)（零硬件、无 BetterDisplay 依赖），通过独立子进程持有 `CGVirtualDisplay` 并反射调用 `SidecarCore`。

1. **拉取并审计源码**：
   ```bash
   git clone https://github.com/nishtica/ipad-sidecar-display.git <work-dir>/ipad-sidecar-display
   ```
   简要审计 `Sources/`、`build.sh`、`Packaging/install.sh`（确认无外联请求或恶意命令）。
2. **应用幂等生产级补丁** [patch-ipad-sidecar.py](./scripts/patch-ipad-sidecar.py)：
   ```bash
   python3 ./scripts/patch-ipad-sidecar.py <work-dir>/ipad-sidecar-display --default-size 1194x834
   ```
   补丁包含 6 项经实测验证的改进：
   1. `VirtualScreen.swift`：支持 `vdisplay-size` 动态分辨率（默认 `1194x834`，避免硬编码 `2560x1440`），且虚拟屏命名避开 `iPad` 字样防误判；
   2. `Watchdog.swift`：`physicalDisplay()` 改用 `CGGetOnlineDisplayList`（修复随航**镜像模式**下漏掉物理显示器、误判无头的 Bug）；
   3. `Watchdog.swift`：`applyBootMainPreference()` 仅在无物理屏时将 iPad 顶成主屏（保护桌面高刷显示器）；
   4. `Watchdog.swift`：增加 `mgr.responds(to: sel)` 防护、严格锁定目标设备不乱切其他设备；
   5. `Watchdog.swift`：增加指数退避（`20s → 300s`）、`force-reconnect` 急救标志、以及随航连接时挂 `caffeinate -di`（断开超 10 分钟自动释放省电）；
   6. `build.sh` / `install.sh`：支持 `ONLY_NATIVE_ARCH=1` 仅编译本机架构（快 ~2×），并对齐默认轮询间隔 `10` 秒。
3. **本地编译与部署**：
   ```bash
   cd <work-dir>/ipad-sidecar-display
   ONLY_NATIVE_ARCH=1 ./build.sh
   cd build/dist && ./install.sh
   ```
4. **验证 API 与锁定目标 iPad**：
   - 使用 `swift -e` 探测 `CGVirtualDisplay` 四大私有类与 `SidecarDisplayManager.devices`，记录目标 iPad 的 `identifier` UUID 并写入 `~/Library/Application Support/ipad-watchdog/target`；
   - 写入显式默认分辨率：`echo "1194x834" > "$HOME/Library/Application Support/ipad-watchdog/vdisplay-size"`；
   - 如用户首次运行弹出蓝牙/本地网络/录屏等 TCC 提示，引导其逐个点击允许。

---

## Phase 3：充电宝电源调优、快捷工具与可选代理自启

1. **部署通用辅助脚本到 `~/bin/` 并写入 `~/.zshrc`**：
   ```bash
   bash ./scripts/install-helper-scripts.sh
   ```
   安装：`sidecar-rescue`（注意内置 **`pkill -9 -x SidecarRelay`**，因为 `SidecarRelay` 会忽略普通 `SIGTERM`！）、`set-ipad-resolution`、`mac-power-mode`。
2. **配置充电宝安全电源参数**（引导用户在终端执行 `sudo`）：
   ```bash
   sudo /usr/bin/pmset -a autorestart 0 womp 1 tcpkeepalive 1 disksleep 0 displaysleep 20
   ```
   **关键安全底线**：外出放包时 `autorestart` 必须为 `0`，防止充电宝耗尽回电时 Mac mini 在密闭背包内自动开机积热！在家常电如需来电自启可运行 `mac-power-mode home`。
3. **降低无线干扰**：
   ```bash
   defaults write com.apple.sharingd DiscoverableMode "Contacts Only"
   ```
   （不强杀 `sharingd` 以保持当前连接，下次重启完全生效。）
4. **（可选）部署 Shadowrocket 原生登录自启**：
   若用户需要重启后自动拉起 Shadowrocket 上次选中的节点（**务必先完成 [共存指南](./references/proxy-and-tailscale.md) 里的 `always-real-ip` 与 `DIRECT` 规则！**）：
   ```bash
   bash ./scripts/install-shadowrocket-autostart.sh
   ```
   原理：基于原生 `scutil --nc start "Shadowrocket"` 登录后执行一次，无需辅助功能权限且尊重用户后续手动断开。

---

## Phase 4：iPad 端配置与生成签名「唤醒随航」快捷指令

1. **生成 Apple 官方签名的 `.shortcut` 文件**（不含任何密码！）：
   ```bash
   bash ./scripts/make-rescue-shortcut.sh \
     --host "<TAILSCALE_IP>" \
     --user "<MAC_USERNAME>" \
     --port 22 \
     --output "<OUTPUT_DIR>/唤醒随航.shortcut"
   ```
   用 `open -R` 在 Finder 中高亮文件，引导用户通过 AirDrop 或 iCloud 同步到 iPad → 编辑密码栏填一次 Mac 开机密码 → 添加到主屏幕。
2. **引导 iPad 端 3 项设置（明确避坑！）**：
   - 下载 **官方免费 `Tailscale`**（开发者 **`Tailscale Inc.`**，图标为 3×3 圆点矩阵；中国大陆区已下架，需用海外 Apple ID 下载）。**严禁误下第三方管理 App（如 `TailScope`），更不要把密码填进第三方 OAuth Client 框！**
   - 登录与 Mac mini 相同的账号后，前往 **iPad 系统设置 → VPN → Tailscale ⓘ → 关闭「按需连接 / Connect On Demand」**，避免与 iPad 端 Shadowrocket 互踢。
   - 可选装一个 VNC 客户端（如 Jump Desktop / RVNC Viewer），填入 `<TAILSCALE_IP>:5900` 与用户名（出门不想掏手机时可用手指在 iPad 上直接点击桌面）。
   - 如使用 iPhone 的 `Remote•Pro` 当日常无线键鼠，记得在 Mac 端打开一次并开启「登录时启动」。
   - 如需释放 iPad 满屏 `1194×834`（去掉边栏占用的 78pt），在 Mac **控制中心 → 屏幕镜像 → 目标 iPad** 中关闭「显示边栏」「显示触控栏」。

---

## Phase 5：端到端验收与无头冷启动演习

1. **软件侧全量巡检**：
   ```bash
   bash ./scripts/verify-setup.sh
   ```
   必须确认：`FileVault Off`、自动登录、SSH/VNC 端口 `OPEN`、`dig controlplane.tailscale.com` 返回**真实 IP（非 `198.18.x.x`！）**、`tailscale status` 与 `tailscale ping` 通畅、`Shadowrocket`（若使用）与 `tailscaled` 同时在线、`sidecar-rescue` 实测成功。
2. **热拔线测试**：拔掉物理显示器视频线，验证 `vdisplay.log` 自动创建目标分辨率 2x HiDPI 虚拟屏，`watchdog.log` 自动将 iPad 设为主屏。
3. **纯无线无头冷启动演习**：拔掉物理显示器与 Type-C 线，重启 Mac mini，等待 30–60 秒验收自动登录 → 虚拟屏创建 → 无线随航主屏 → 代理自启 → Tailscale 保持在线。
4. **重启后再次执行** `bash ./scripts/verify-setup.sh` 复核（真实案例中，正是这一步抓出了 Fake-IP DNS 导致 Tailscale 重启后 `EOF` 的隐蔽 Bug！）。
5. 交付用户的《随身速查卡》表格（含 Tailscale IP、MagicDNS、局域网主机名、SSH 端口/用户、VNC 地址、`sidecar-rescue` 绝对路径、`set-ipad-resolution`、`mac-power-mode` 和关键日志路径）。

如果演习中遇到 `-201` 超时、`token 330 Connection interrupted` 或 Tailscale `EOF`，请按 [实战排错手册](./references/troubleshooting.md) 逐项定位。
