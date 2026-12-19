# nomad-mac

**A reproducible AI Agent Skill to turn an Apple Silicon Mac mini or Mac Studio into a portable, headless mini-server that auto-connects an iPad via Sidecar as the sole primary HiDPI display — zero hardware dummy plugs required.**

[简体中文 README](./README.md) | [SKILL.md](./SKILL.md)

## What It Does

Give this skill repo to any AI Coding Agent with terminal access (**Antigravity, Claude Code, Codex CLI, Cursor**, etc.). It walks you through a strict **Human-in-the-Loop, gate-checked** setup (Phase 0–5):

- **No dummy plug & no BetterDisplay**: Clones [`nishtica/ipad-sidecar-display`](https://github.com/nishtica/ipad-sidecar-display) (MIT), applies an idempotent patch (`scripts/patch-ipad-sidecar.py`), and compiles locally with `swiftc` using a child-owned `CGVirtualDisplay` + `SidecarCore` reflection.
- **Seamless desktop coexistence**: Uses `CGGetOnlineDisplayList()` so mirrored or high-refresh external monitors (tested with 4K 240Hz OLED) are never misclassified as headless or robbed of Main Display status.
- **Power-bank-friendly**: `pmset` safety tuning (`autorestart=0` to prevent overheating in a bag), smart `caffeinate -di` (released automatically 10 min after disconnect), and exponential backoff (`20s → 300s`).
- **Off-grid rescue channel**: System-level Homebrew `tailscaled` (`LaunchDaemon`, starts before desktop login) + native macOS Screen Sharing (`5900`) + SSH (`22`) + `sidecar-rescue` (with `pkill -9 -x SidecarRelay` fix!) + a signed password-free **`唤醒随航.shortcut`** generator.
- **Battle-tested proxy coexistence**: Fixes the silent post-reboot `Tailscale EOF` failure caused by **Shadowrocket / Fake-IP DNS (`198.18.x.x`)** via `always-real-ip` and `tun-excluded-routes`, plus an optional native `scutil --nc start` login LaunchAgent.
- **Supported Macs**: Apple Silicon **Mac mini** and **Mac Studio** (identical software stack; note **Mac mini uses IEC C7/C8 figure-8** while **Mac Studio uses grounded IEC C5 cloverleaf** and requires a higher-wattage AC power station — never apply C8 HVDC modules to Mac Studio).
- **Tested matrix**: M4 Mac mini (`Mac16,10`) on `macOS 27.3` + iPad Pro 2018 11" (`iPad8,1`) on `iPadOS 26.7.1`. Pure-wireless cold reboot auto-creates `1194×834` (2x HiDPI = `2388×1668`) virtual display and promotes iPad to Main Display in **~7 seconds**.

## Quick Start

### Option 1: Prompt Your AI Agent

> Please install and follow the `nomad-mac` skill from https://github.com/ChenyanLiao/nomad-mac to configure this Mac mini / Mac Studio as a portable headless server with an iPad as its primary Sidecar display. Read `SKILL.md` first, run `scripts/probe-env.sh`, and proceed phase by phase with programmatic verification at every gate.

### Option 2: Install Globally

```bash
git clone https://github.com/ChenyanLiao/nomad-mac.git ~/.gemini/config/skills/nomad-mac
```

## Security Notes

- Contains **no hardcoded credentials, tokens, IPs, emails, or device IDs**.
- Generated `.shortcut` files omit SSH passwords; enter your Mac password once inside iPad Shortcuts.
- Disabling FileVault / enabling Automatic Login reduces physical theft protection; Option 2 (VNC unlock) is also documented.
- Watch out for third-party App Store lookalikes (`TailScope` is a management dashboard, not the official free **`Tailscale`** client by **Tailscale Inc.**).

## Credits & License

- Upstream headless Sidecar engine: [`nishtica/ipad-sidecar-display`](https://github.com/nishtica/ipad-sidecar-display) (MIT License).
- Released under the [MIT License](./LICENSE).
