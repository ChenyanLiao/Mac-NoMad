# Mac-NoMad

**把 Apple Silicon Mac mini / Mac Studio 变成「移动供电 + 无物理显示器 + iPad 无线随航当主屏 + 跨网防失联救援底座」的可复现 AI Agent Skill。**

[English README](./README_EN.md) | [SKILL.md（给 Agent 读的主指令）](./SKILL.md)

---

## 这是什么？

这是一个遵循 **Agent Skills 规范** 的开源技能包。只要你的电脑上装有可运行本地命令的 AI Coding Agent（**Antigravity、Claude Code、Codex CLI、Cursor** 等），把仓库链接丢给它，它就会按**严格关卡制（Human-in-the-Loop）**引导你一步步复现整套系统：

- **零硬件欺骗器、零 BetterDisplay**：基于 [`nishtica/ipad-sidecar-display`](https://github.com/nishtica/ipad-sidecar-display)（MIT）本地编译，用独立子进程持有 `CGVirtualDisplay` 创建匹配 iPad 的 **2x HiDPI 虚拟屏**，纯无线将 iPad 设为唯一主屏；
- **回家即切回桌面高刷屏**：接上物理显示器（实测 4K 240Hz OLED，含随航镜像模式）自动回收虚拟屏，绝不抢占主屏与刷新率；
- **防出门失联救援底座**：Homebrew 公式版系统级 `tailscaled`（开机登录桌面前即联网）+ 原生屏幕共享（VNC `5900`）+ SSH（`22`）+ **`sidecar-rescue` 一键强杀重启 `SidecarRelay`** + 自动签名 **`唤醒随航.shortcut`**（不含任何密码！）；
- **解决 Shadowrocket / Fake-IP TUN 冲突**：完整收录实测踩出的重启后 `EOF` 坑（`always-real-ip` + `tun-excluded-routes` + `DIRECT` 规则）以及可选原生登录自启 `LaunchAgent`（`scutil --nc start`）；
- **充电宝供电优化**：`pmset`（`autorestart=0` 防包里自动开机闷烧）、随航在线时自动挂 `caffeinate -di` 且断开 10 分钟后自动释放省电、指数退避重试防无谓耗电；
- **实战排错手册**：收录 `SidecarErrorDomain (-201)`、`token 330 Connection interrupted`（用 `libimobiledevice` 通过 Type-C 直抓 iPad 日志）、`SidecarRelay` 忽略 `SIGTERM`、`Tailscale` vs `TailScope` 避坑等一手经验。

### 实测环境

- **支持机型**：全部 Apple Silicon **Mac mini / Mac Studio**（软件方案通用；注意 Mac mini 为 **C8 8 字口**，Mac Studio 为三孔接地 **C5 梅花口**且峰值功耗更高，外出仅建议用足功率 AC 户外电源，详阅 [架构与供电](./references/architecture-and-hardware.md)）
- **实测基准机**：M4 Mac mini（`Mac16,10`，16 GB），`macOS 27.3` + iPad Pro 2018 11"（`iPad8,1`），`iPadOS 26.7.1`
- **供电**：C8 高压直流 PD 转换模块（UPS 支架版，仅 Mac mini）+ 酷态科 10 号（~36 Wh，轻载约 2.5–3.5 小时）
- **实测成绩**：纯无线无头冷重启后 **~7 秒**自动创建 `1194×834`（物理 `2388×1668`）虚拟屏并连接 iPad 设为主屏；`sidecar-rescue` 重连 **~7 秒**成功

---

## 快速使用

### 方式一：直接发给 AI Agent（最省事）

把下面这段提示词直接发给你的 Antigravity / Claude Code / Codex CLI：

> 请安装并使用 https://github.com/ChenyanLiao/Mac-NoMad 这个 `mac-nomad` skill，帮我把这台 Mac mini / Mac Studio 配置成可移动、无显示器开机自动无线连 iPad 当主屏的小服务器。先读取 `SKILL.md` 并运行 `scripts/probe-env.sh` 探测环境，严格按 Phase 0–5 关卡制推进；涉及 `sudo` 或 macOS 系统隐私开关时停下来引导我操作，并用命令行校验通过后再继续。

### 方式二：安装到本机 Skills 目录

```bash
# Antigravity 全局技能目录
git clone https://github.com/ChenyanLiao/Mac-NoMad.git ~/.gemini/config/skills/mac-nomad

# Claude Code / Codex CLI（按需）
# git clone https://github.com/ChenyanLiao/Mac-NoMad.git ~/.claude/skills/mac-nomad
# git clone https://github.com/ChenyanLiao/Mac-NoMad.git ~/.codex/skills/mac-nomad
```

安装后在对话中直接说：「用 `mac-nomad` 帮我配置无头 Mac mini / Mac Studio + iPad 随航」即可触发。

---

## 目录结构

```text
Mac-NoMad/
├── SKILL.md                               # Agent 核心指令与 Phase 0–5 关卡流程
├── references/
│   ├── architecture-and-hardware.md       # 四层架构、供电方案、iPad 分辨率矩阵、触控代差
│   ├── proxy-and-tailscale.md             # Tailscale × Shadowrocket / Fake-IP 共存与 iPad 避坑
│   └── troubleshooting.md                 # -1010 / -201 / token 330 / 镜像误判 / 常用命令
├── scripts/
│   ├── probe-env.sh                       # Phase 0 只读环境探测
│   ├── patch-ipad-sidecar.py              # 幂等补丁脚本（动态分辨率 + 在线屏识别 + 保活退避）
│   ├── install-helper-scripts.sh          # 安装 ~/bin 快捷工具并更新 ~/.zshrc
│   ├── install-shadowrocket-autostart.sh  # 可选：Shadowrocket 原生登录自启 LaunchAgent
│   ├── make-rescue-shortcut.sh            # 生成并签名不含密码的「唤醒随航.shortcut」
│   └── verify-setup.sh                    # 全量验收巡检（含 Fake-IP DNS 检测）
└── templates/
    ├── sidecar-rescue.sh                  # 一键急救（pkill -9 -x SidecarRelay + 重试）
    ├── set-ipad-resolution.sh             # 动态切换虚拟屏逻辑分辨率
    ├── mac-power-mode.sh                  # travel / home / status 电源模式切换
    └── shadowrocket-autostart.sh          # scutil --nc start 原生拉起脚本
```

---

## 安全与隐私说明

- 所有本机与远程操作均**不会硬编码密码、Token、IP 或设备 UUID**；
- `make-rescue-shortcut.sh` 生成的 `.shortcut` 文件**不含 SSH 密码**，需在 iPad 导入后手动填写一次；
- 关闭 `FileVault` 与开启「自动登录」会降低设备丢失时的物理安全性，请根据自身使用场景权衡（也支持保留开机密码、通过 VNC 输入解锁的方案）；
- 上游项目代码从官方仓库克隆并本地 `swiftc` 编译，不分发未经审计的预编译二进制。

## 致谢与协议

- 上游无头随航底座：[`nishtica/ipad-sidecar-display`](https://github.com/nishtica/ipad-sidecar-display)（MIT License）
- 本仓库采用 [MIT License](./LICENSE) 开源。
