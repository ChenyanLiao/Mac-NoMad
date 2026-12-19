# Tailscale × Shadowrocket / Fake-IP TUN 共存指南

在同时使用 **Tailscale** 和 **Shadowrocket（或其他 Fake-IP TUN 代理工具）** 的 macOS / iPadOS 上，直接按默认方式安装极易发生两大故障：**① 双 VPN 互抢隧道循环断连；② 重启后 Tailscale 卡死在 `EOF` / `NoState`。**

以下是经实测验证的完整共存方案。

---

## 1. macOS 端：必须装公式版 `tailscaled`

- **正确**：`brew install tailscale` + `sudo brew services start tailscale`（注册为 `/Library/LaunchDaemons/sh.brew.tailscale.plist`，在**登录桌面前即开机启动**，不占 macOS NetworkExtension Packet Tunnel 槽位）。
- **错误**：不要装 Mac App Store 版或 `--cask` GUI 版 Tailscale，否则与 Shadowrocket 等 VPN 扩展互相顶掉。

---

## 2. Shadowrocket 必改两处配置（治重启后 `EOF`）

### 第一处：置顶添加 4 条 `DIRECT` 规则

Shadowrocket 首页「全局路由」必须使用 **「配置」（规则分流）** 模式（不要选「代理」全局模式），并在规则列表**最顶部**加入：

```text
IP-CIDR,100.64.0.0/10,DIRECT
DOMAIN-SUFFIX,ts.net,DIRECT
DOMAIN-SUFFIX,tailscale.com,DIRECT
DOMAIN-SUFFIX,tailscale.io,DIRECT
```

*(可选：对 `100.64.0.0/10` 勾选 `no-resolve`。)*

### 第二处：在 `[General]` 中加入 `always-real-ip`（核心！）

**真实踩坑记录**：只加 `DIRECT` 规则时，登录当次可能正常；**但重启 Mac mini 后，Shadowrocket 的 Fake-IP DNS（`198.18.0.2`）会把 `controlplane.tailscale.com` 解析成虚假 IP（如 `198.18.0.14`）**。`tailscaled` 为了防路由回环会绕开 `utun` 网卡直连该假 IP，导致反复报错：

```text
register request: Post "https://controlplane.tailscale.com/machine/register": all connection attempts failed (pq-https: EOF, https: EOF)
unexpected state: NoState
```

**根治步骤**：
1. 打开 **Shadowrocket → 配置 → 编辑当前配置的纯文本**；
2. 在 **`[General]`** 段落中添加或追加（**如已有同名键，用英文逗号追加到末尾，切勿覆盖原内容**）：
   ```ini
   always-real-ip = *.tailscale.com, *.tailscale.io, *.ts.net
   tun-excluded-routes = 100.64.0.0/10
   ```
   若 `[General]` 中存在 `private-ip-answer = false`，请改为 `true`。
3. 保存配置后，在 Shadowrocket 首页开关**关→开**一次。

### 验证命令

```bash
# 必须返回真实公网 IP，绝不能是 198.18.x.x！
dig +short controlplane.tailscale.com

# 验证两端在线与点对点直连
tailscale status
tailscale ping -c 2 <IPAD_TAILSCALE_IP>
```

---

## 3. Shadowrocket 登录自启（可选）

使用 `scripts/install-shadowrocket-autostart.sh` 部署 `com.local.shadowrocket-autostart.plist`：
- 调用 macOS 原生 **`scutil --nc start "Shadowrocket"`**（无需辅助功能权限或脆弱的 AppleScript 模拟点击）；
- 登录后等待 `en0`/`en1` 拿到 IP（最多 30 秒），仅在当前不是 `Connected` 时拉起**上次选中的节点/策略组**；
- 平时手动断开后不会反复强制重连；
- **建议**：在 Shadowrocket 首页默认选中一个「自动选择 / URL-Test」策略组，防止单个节点失效导致断网。

> 若遇到启动后代理抖动，顺手关闭 Wi-Fi 自动代理发现：`networksetup -setproxyautodiscovery Wi-Fi off`。

---

## 4. iPad 端避坑：`Tailscale` vs `TailScope` & 按需连接

1. **认准正版 App**：
   - 官方组网客户端叫 **`Tailscale`**，开发者是 **`Tailscale Inc.`**，图标为 **3×3 圆点矩阵**，**完全免费**。
   - 中国大陆区 App Store 已下架官方 `Tailscale`，需切换**海外 Apple ID**（美区/港区/台区等，仅切换 App Store 账号即可，不必退 iCloud）下载。
   - **切勿误下 `TailScope`**（第三方 Tailnet 管理客户端，需要 OAuth Client / API Token，不能组网，也不要把邮箱密码填进它的凭据框；若误填请立即卸载并修改账号密码 + 开启 2FA）。
2. **关闭按需连接防互踢**：
   - 在 iPad 打开 **设置 →（通用 → VPN 与设备管理 →）VPN → Tailscale ⓘ → 关闭「按需连接 / Connect On Demand」**。
   - 日常在 iPad 上网用 Shadowrocket；需要执行「唤醒随航」快捷指令或 VNC 救援时，手动切到 Tailscale 再操作。
