#!/usr/bin/env python3
"""Apply production patches to a cloned nishtica/ipad-sidecar-display repo.

Idempotent: safe to re-run on an already-patched checkout.
Fails loudly if an expected upstream snippet cannot be matched.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PATCH_MARKER = "// [mac-nomad patched]"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected 1 occurrence for {label}, found {count}")
    return text.replace(old, new, 1)


def parse_size(raw: str) -> tuple[int, int]:
    cleaned = raw.strip().lower().replace("×", "x")
    match = re.fullmatch(r"(\d{3,4})x(\d{3,4})", cleaned)
    if not match:
        raise ValueError(f"Invalid size '{raw}', expected WxH (e.g., 1194x834)")
    w, h = int(match.group(1)), int(match.group(2))
    if not (640 <= w <= 3840 and 480 <= h <= 2400):
        raise ValueError(f"Size out of range: {w}x{h} (allowed: W 640-3840, H 480-2400)")
    return w, h


def patch_virtual_screen(path: Path, default_w: int, default_h: int) -> None:
    text = path.read_text(encoding="utf-8")
    if PATCH_MARKER in text:
        text = re.sub(
            r"let vDefaultLogicalW: UInt32 = \d+",
            f"let vDefaultLogicalW: UInt32 = {default_w}",
            text,
            count=1,
        )
        text = re.sub(
            r"let vDefaultLogicalH: UInt32 = \d+",
            f"let vDefaultLogicalH: UInt32 = {default_h}",
            text,
            count=1,
        )
        path.write_text(text, encoding="utf-8")
        print(f"OK (updated default size): {path}")
        return

    config_block = f"""}}

{PATCH_MARKER}
// MARK: - 配置

/// 可随时写入 ~/Library/Application Support/ipad-watchdog/vdisplay-size（如 "1408x970"）覆盖，
/// 修改后重启 iPad随航.app 或切换虚拟屏开关即可生效，无需重编译。
let vSizeConfigFile = vBaseDir + "/vdisplay-size"
let vDefaultLogicalW: UInt32 = {default_w}
let vDefaultLogicalH: UInt32 = {default_h}

func loadVirtualScreenSize() -> (w: UInt32, h: UInt32, mmW: Double, mmH: Double) {{
    var w = vDefaultLogicalW
    var h = vDefaultLogicalH
    if let raw = try? String(contentsOfFile: vSizeConfigFile, encoding: .utf8) {{
        let cleaned = raw.trimmingCharacters(in: .whitespacesAndNewlines)
            .lowercased()
            .replacingOccurrences(of: "×", with: "x")
        let parts = cleaned.split(separator: "x")
        if parts.count == 2,
           let pw = UInt32(parts[0].trimmingCharacters(in: .whitespaces)),
           let ph = UInt32(parts[1].trimmingCharacters(in: .whitespaces)),
           (640...3840).contains(pw),
           (480...2400).contains(ph) {{
            w = pw
            h = ph
        }}
    }}
    let mmW = (Double(w) / 132.0) * 25.4
    let mmH = (Double(h) / 132.0) * 25.4
    return (w, h, mmW, mmH)
}}

// MARK: - 虚拟屏"""

    text = replace_once(
        text,
        "}\n\n// MARK: - 虚拟屏",
        config_block,
        "VirtualScreen config header",
    )
    text = replace_once(
        text,
        """    // ===== 配置（对齐 BetterDisplay 那块「虚拟 16:9」）=====
    /// 逻辑宽（HiDPI 的一半，物理 = 逻辑 × 2）
    private let logicalW: UInt32 = 2560
    private let logicalH: UInt32 = 1440
    private let refresh: Double = 60
    private let screenName = "虚拟 16:9"
    private let mmW: Double = 530.81
    private let mmH: Double = 298.58""",
        """    // ===== 配置（从 vdisplay-size 读取，默认 2x HiDPI 匹配 iPad）=====
    private var currentLogicalW: UInt32 = vDefaultLogicalW
    private var currentLogicalH: UInt32 = vDefaultLogicalH
    private let refresh: Double = 60""",
        "VirtualScreen properties",
    )
    text = replace_once(
        text,
        """        helper = p
        helperOut = out
        helperIn = inp
        displayID = did
        vlog("✅ 虚拟屏已创建  displayID=\\(did)  逻辑 \\(logicalW)x\\(logicalH) @\\(Int(refresh))Hz  helper pid=\\(p.processIdentifier)")""",
        """        let sz = loadVirtualScreenSize()
        currentLogicalW = sz.w
        currentLogicalH = sz.h
        helper = p
        helperOut = out
        helperIn = inp
        displayID = did
        vlog("✅ 虚拟屏已创建  displayID=\\(did)  逻辑 \\(currentLogicalW)x\\(currentLogicalH) @\\(Int(refresh))Hz  helper pid=\\(p.processIdentifier)")""",
        "VirtualScreen turnOn size capture",
    )
    text = replace_once(
        text,
        "        let targetW = Int(logicalW * 2), targetH = Int(logicalH * 2)",
        "        let targetW = Int(currentLogicalW * 2), targetH = Int(currentLogicalH * 2)",
        "VirtualScreen applyHiDPIMode",
    )
    text = replace_once(
        text,
        """    let logicalW: UInt32 = 2560
    let logicalH: UInt32 = 1440
    let refresh: Double = 60
    let screenName = "虚拟 16:9"
    let mmW: Double = 530.81
    let mmH: Double = 298.58""",
        """    let sz = loadVirtualScreenSize()
    let logicalW: UInt32 = sz.w
    let logicalH: UInt32 = sz.h
    let refresh: Double = 60
    // 名称避开 "iPad" 字样，防止外部脚本误判虚拟屏为真实随航屏
    let screenName = "虚拟屏 \\(logicalW)x\\(logicalH)"
    let mmW: Double = sz.mmW
    let mmH: Double = sz.mmH""",
        "VirtualScreen helper createDisplayObject",
    )

    path.write_text(text, encoding="utf-8")
    print(f"PATCHED: {path}")


def patch_watchdog(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if PATCH_MARKER in text:
        print(f"OK (already patched): {path}")
        return

    text = replace_once(
        text,
        """/// 已应用过的 boot time，用来区分「系统重启」和「面板自己重启」
let mainIpadDoneFile = base + "/main-ipad.done\"""",
        f"""/// 已应用过的 boot time，用来区分「系统重启」和「面板自己重启」
let mainIpadDoneFile = base + "/main-ipad.done"
{PATCH_MARKER}
/// 指数退避状态（格式："<失败次数> <下次允许时间戳>"）
let retryStateFile = base + "/retry-state"
/// 急救脚本触发强制重连标记（绕过退避与闲置检测）
let forceReconnectFile = base + "/force-reconnect"
/// 随航保活 caffeinate 进程 PID 与最近在线时间戳
let caffeinatePidFile = base + "/caffeinate.pid"
let lastConnectedFile = base + "/last-connected"
let caffeinateGraceSeconds: TimeInterval = 600   // 断开超过 10 分钟后释放 caffeinate 省电""",
        "Watchdog state file constants",
    )

    helpers = """// MARK: - 退避重试 & 随航保活（充电宝友好）

func readRetryState() -> (failures: Int, nextAllowed: TimeInterval) {
    guard let s = try? String(contentsOfFile: retryStateFile, encoding: .utf8) else { return (0, 0) }
    let parts = s.trimmingCharacters(in: .whitespacesAndNewlines).split(separator: " ")
    guard parts.count == 2, let f = Int(parts[0]), let t = TimeInterval(parts[1]) else { return (0, 0) }
    return (f, t)
}

func resetRetryState() {
    try? FileManager.default.removeItem(atPath: retryStateFile)
}

func recordFailureBackoff() {
    let cur = readRetryState()
    let failures = cur.failures + 1
    // 指数退避：20s → 40s → 80s → 160s → 300s 封顶，避免 iPad 离场时狂耗电量
    let delay = min(300.0, 20.0 * pow(2.0, Double(max(0, failures - 1))))
    let next = Date().timeIntervalSince1970 + delay
    try? "\\(failures) \\(Int(next))".write(toFile: retryStateFile, atomically: true, encoding: .utf8)
}

func isCaffeinatePidAlive(_ pid: pid_t) -> Bool {
    guard pid > 1, kill(pid, 0) == 0 else { return false }
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/bin/ps")
    p.arguments = ["-p", "\\(pid)", "-o", "comm="]
    let pipe = Pipe()
    p.standardOutput = pipe
    p.standardError = FileHandle.nullDevice
    guard (try? p.run()) != nil else { return false }
    p.waitUntilExit()
    let out = String(data: pipe.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
    return out.contains("caffeinate")
}

func ensureCaffeinate() {
    let now = "\\(Int(Date().timeIntervalSince1970))"
    try? now.write(toFile: lastConnectedFile, atomically: true, encoding: .utf8)
    if let s = try? String(contentsOfFile: caffeinatePidFile, encoding: .utf8),
       let pid = pid_t(s.trimmingCharacters(in: .whitespacesAndNewlines)),
       isCaffeinatePidAlive(pid) {
        return
    }
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/caffeinate")
    p.arguments = ["-di"]
    p.standardInput = FileHandle.nullDevice
    p.standardOutput = FileHandle.nullDevice
    p.standardError = FileHandle.nullDevice
    if (try? p.run()) != nil {
        try? "\\(p.processIdentifier)".write(toFile: caffeinatePidFile, atomically: true, encoding: .utf8)
        log("已启动随航保活 caffeinate -di (pid=\\(p.processIdentifier))")
    }
}

func maybeReleaseCaffeinate() {
    guard FileManager.default.fileExists(atPath: caffeinatePidFile) else { return }
    let now = Date().timeIntervalSince1970
    if let s = try? String(contentsOfFile: lastConnectedFile, encoding: .utf8),
       let last = TimeInterval(s.trimmingCharacters(in: .whitespacesAndNewlines)),
       now - last < caffeinateGraceSeconds {
        return
    }
    if let s = try? String(contentsOfFile: caffeinatePidFile, encoding: .utf8),
       let pid = pid_t(s.trimmingCharacters(in: .whitespacesAndNewlines)),
       isCaffeinatePidAlive(pid) {
        kill(pid, SIGTERM)
        log("随航已断开超 10 分钟，释放 caffeinate -di (pid=\\(pid)) 以省电")
    }
    try? FileManager.default.removeItem(atPath: caffeinatePidFile)
}

// MARK: - Sidecar"""

    text = replace_once(text, "// MARK: - Sidecar", helpers, "Watchdog backoff & caffeinate helpers")

    text = replace_once(
        text,
        """/// 实体屏：既不是虚拟屏，也不是 iPad 随航屏
func physicalDisplay() -> CGDirectDisplayID? {
    var n: UInt32 = 0
    CGGetActiveDisplayList(0, nil, &n)
    var ids = [CGDirectDisplayID](repeating: 0, count: Int(n))
    CGGetActiveDisplayList(n, &ids, &n)""",
        """/// 实体屏：既不是虚拟屏，也不是 iPad 随航屏。
/// 必须使用 CGGetOnlineDisplayList（含被镜像和休眠中的显示器），
/// 否则当 Sidecar 设为「镜像」且 iPad 为 Master 时，CGGetActiveDisplayList
/// 会漏掉物理显示器，误判为无头模式。
func physicalDisplay() -> CGDirectDisplayID? {
    var n: UInt32 = 0
    CGGetOnlineDisplayList(0, nil, &n)
    var ids = [CGDirectDisplayID](repeating: 0, count: Int(n))
    CGGetOnlineDisplayList(n, &ids, &n)""",
        "Watchdog physicalDisplay online list",
    )

    text = replace_once(
        text,
        """    try? FileManager.default.removeItem(atPath: mainIpadFile)
    return makeMain(ipad)
}""",
        """    try? FileManager.default.removeItem(atPath: mainIpadFile)
    // 接了实体显示器时不抢占主屏，仅在无头模式下自动把 iPad 设为主屏
    if physicalDisplay() != nil {
        return false
    }
    return makeMain(ipad)
}""",
        "Watchdog applyBootMainPreference headless guard",
    )

    text = replace_once(
        text,
        """            let id = (raw as? NSUUID)?.uuidString ?? (raw as? String) ?? ""
            return id == t
        }) {
            return (1, d, "目标设备可见")
        }
        if let d = devs.first { return (1, d, "目标不在，改连其他") }""",
        """            let id = (raw as? NSUUID)?.uuidString ?? (raw as? String) ?? ""
            let name = ($0.value(forKey: "name") as? String) ?? ""
            return id == t || name == t
        }) {
            return (1, d, "目标设备可见")
        }
        // 已显式锁定目标设备时，不回退误连其他设备
        return (0, nil, "目标设备不在")""",
        "Watchdog strict target locking",
    )

    text = replace_once(
        text,
        """    let sel = NSSelectorFromString("connectToDevice:completion:")
    let imp = mgr.method(for: sel)""",
        """    let sel = NSSelectorFromString("connectToDevice:completion:")
    guard mgr.responds(to: sel) else {
        return (false, "SidecarCore 缺少 connectToDevice:completion:")
    }
    let imp = mgr.method(for: sel)""",
        "Watchdog responds(to:) guard",
    )

    text = replace_once(
        text,
        """// 1) 人不在 → 不需要连
// 熄屏、锁屏、或长时间无操作且无音频，都算不在。
if !userIsHere() { exit(0) }

// 2) 屏已经在 → 按规则校正主屏归属
// 有实体屏时实体屏/iPad 由用户决定；没有实体屏时 iPad 必须在主屏位
if findIPad() != nil {
    // iPad 在线了，说明这一轮断开结束了，下次断开重新提示一次
    try? FileManager.default.removeItem(atPath: notifiedFile)
    if applyBootMainPreference() {
        log("开机默认：iPad 已设为主屏")
        exit(0)
    }
    if enforceMain() { log("主屏已归位") }
    exit(0)
}

// 3) 屏不在，看设备
let p = probeDevices()
if p.state <= 0 { exit(0) }   // 设备不可见：静默退出

// 4) 单实例锁：拿到锁才继续
if !acquireLock() { exit(0) }

// 5) 发起连接
let r = connect(p.device!)

if !r.ok {
    squashPopup()
    log("连接失败: \\(r.msg)")
    // 这个提示的用途是告诉用户「可以暂停自动重连」，不是提醒去重连——重连本来就一直在跑。
    // 有实体屏时 iPad 是副屏，掉了得说一声，用户才知道有这个开关。
    // 没有实体屏时不提示：iPad 是唯一的物理可见屏，它连不上用户什么都看不见，
    // 弹窗只会落在虚拟屏上——而虚拟屏没有物理输出，等于没提示。
    if physicalDisplay() != nil {
        postNotifyOnce()
    } else {
        log("连接失败，无实体屏，不提示（弹了也落在看不见的虚拟屏上）")
    }
    exit(0)
}

// 6) 等屏出现，期间继续盯弹窗
let dl = Date().addingTimeInterval(15)
while Date() < dl {
    if findIPad() != nil {
        try? FileManager.default.removeItem(atPath: notifiedFile)
        // 开机后第一次连上：无条件顶成主屏
        if applyBootMainPreference() {
            log("开机默认：iPad 已设为主屏")
            exit(0)
        }
        // 之后按规则定主屏：有实体屏时由用户选，没有实体屏则 iPad 必须在主屏位
        if enforceMain() {
            log("随航已就绪，主屏已归位")
        } else {
            log("随航已就绪，保持当前主屏")
        }
        exit(0)
    }
    if hasPopupWindow() {
        squashPopup()
        log("连接期间弹窗已拦截")
        exit(0)
    }
    RunLoop.current.run(until: Date().addingTimeInterval(0.3))
}

log("连接后 15 秒内未见显示器")
squashPopup()""",
        """let forced = FileManager.default.fileExists(atPath: forceReconnectFile)
if forced {
    try? FileManager.default.removeItem(atPath: forceReconnectFile)
    resetRetryState()
    log("收到强制重连指令（sidecar-rescue）")
}

// 1) 人不在 → 不需要连（除非强制急救触发）
// 熄屏、锁屏、或长时间无操作且无音频，都算不在。
if !forced && !userIsHere() {
    maybeReleaseCaffeinate()
    exit(0)
}

// 2) 屏已经在 → 按规则校正主屏归属 + 保活 caffeinate
// 有实体屏时实体屏/iPad 由用户决定；没有实体屏时 iPad 必须在主屏位
if findIPad() != nil {
    try? FileManager.default.removeItem(atPath: notifiedFile)
    resetRetryState()
    ensureCaffeinate()
    if applyBootMainPreference() {
        log("开机默认：iPad 已设为主屏")
        exit(0)
    }
    if enforceMain() { log("主屏已归位") }
    exit(0)
}

maybeReleaseCaffeinate()

if !forced {
    let rs = readRetryState()
    if Date().timeIntervalSince1970 < rs.nextAllowed { exit(0) }
}

// 3) 屏不在，看设备
let p = probeDevices()
if p.state <= 0 { exit(0) }

// 4) 单实例锁：拿到锁才继续
if !acquireLock() { exit(0) }

// 5) 发起连接
let r = connect(p.device!)

if !r.ok {
    squashPopup()
    recordFailureBackoff()
    log("连接失败: \\(r.msg)")
    if physicalDisplay() != nil {
        postNotifyOnce()
    } else {
        log("连接失败，无实体屏，不提示（弹了也落在看不见的虚拟屏上）")
    }
    exit(0)
}

// 6) 等屏出现，期间继续盯弹窗
let dl = Date().addingTimeInterval(15)
while Date() < dl {
    if findIPad() != nil {
        try? FileManager.default.removeItem(atPath: notifiedFile)
        resetRetryState()
        ensureCaffeinate()
        if applyBootMainPreference() {
            log("开机默认：iPad 已设为主屏")
            exit(0)
        }
        if enforceMain() {
            log("随航已就绪，主屏已归位")
        } else {
            log("随航已就绪，保持当前主屏")
        }
        exit(0)
    }
    if hasPopupWindow() {
        squashPopup()
        recordFailureBackoff()
        log("连接期间弹窗已拦截")
        exit(0)
    }
    RunLoop.current.run(until: Date().addingTimeInterval(0.3))
}

recordFailureBackoff()
log("连接后 15 秒内未见显示器")
squashPopup()""",
        "Watchdog main flow",
    )

    path.write_text(text, encoding="utf-8")
    print(f"PATCHED: {path}")


def patch_build_sh(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if "ONLY_NATIVE_ARCH" in text:
        print(f"OK (already patched): {path}")
        return

    old_block = """# ---------- 1. 后台守护 ----------
say "编译 watchdog（arm64 + x86_64）"
swiftc -O -target "arm64-apple-macos$MIN_MACOS" Sources/Watchdog.swift \\
    -framework IOKit -framework CoreAudio -o "$BUILD/w-arm"
swiftc -O -target "x86_64-apple-macos$MIN_MACOS" Sources/Watchdog.swift \\
    -framework IOKit -framework CoreAudio -o "$BUILD/w-x86"
lipo -create "$BUILD/w-arm" "$BUILD/w-x86" -output "$DIST/payload/ipad-watchdog"
chmod +x "$DIST/payload/ipad-watchdog"
ok "ipad-watchdog"

# ---------- 2. 自检工具 ----------
say "编译 ipad-here（arm64 + x86_64）"
swiftc -O -target "arm64-apple-macos$MIN_MACOS" Sources/IPadHere.swift \\
    -framework IOKit -framework CoreAudio -o "$BUILD/h-arm"
swiftc -O -target "x86_64-apple-macos$MIN_MACOS" Sources/IPadHere.swift \\
    -framework IOKit -framework CoreAudio -o "$BUILD/h-x86"
lipo -create "$BUILD/h-arm" "$BUILD/h-x86" -output "$DIST/payload/ipad-here"
chmod +x "$DIST/payload/ipad-here"
ok "ipad-here"

# ---------- 3. 菜单栏 app（内含虚拟屏）----------
say "编译菜单栏面板（arm64 + x86_64）"
swiftc -O -parse-as-library -target "arm64-apple-macos$MIN_MACOS" \\
    Sources/MenuBar.swift Sources/VirtualScreen.swift \\
    -framework SwiftUI -framework AppKit -o "$BUILD/m-arm"
swiftc -O -parse-as-library -target "x86_64-apple-macos$MIN_MACOS" \\
    Sources/MenuBar.swift Sources/VirtualScreen.swift \\
    -framework SwiftUI -framework AppKit -o "$BUILD/m-x86"
lipo -create "$BUILD/m-arm" "$BUILD/m-x86" -output "$BUILD/menu-bar"
ok "菜单栏面板（含虚拟屏）\""""

    new_block = """# ---------- 1. 后台守护 ----------
if [ "${ONLY_NATIVE_ARCH:-0}" = "1" ]; then
    HOST_ARCH="$(uname -m)"
    say "编译 watchdog（${HOST_ARCH}）"
    swiftc -O -target "${HOST_ARCH}-apple-macos$MIN_MACOS" Sources/Watchdog.swift \\
        -framework IOKit -framework CoreAudio -o "$DIST/payload/ipad-watchdog"
    chmod +x "$DIST/payload/ipad-watchdog"
    ok "ipad-watchdog"

    say "编译 ipad-here（${HOST_ARCH}）"
    swiftc -O -target "${HOST_ARCH}-apple-macos$MIN_MACOS" Sources/IPadHere.swift \\
        -framework IOKit -framework CoreAudio -o "$DIST/payload/ipad-here"
    chmod +x "$DIST/payload/ipad-here"
    ok "ipad-here"

    say "编译菜单栏面板（${HOST_ARCH}，含虚拟屏）"
    swiftc -O -parse-as-library -target "${HOST_ARCH}-apple-macos$MIN_MACOS" \\
        Sources/MenuBar.swift Sources/VirtualScreen.swift \\
        -framework SwiftUI -framework AppKit -o "$BUILD/menu-bar"
    ok "菜单栏面板（含虚拟屏）"
else
    say "编译 watchdog（arm64 + x86_64）"
    swiftc -O -target "arm64-apple-macos$MIN_MACOS" Sources/Watchdog.swift \\
        -framework IOKit -framework CoreAudio -o "$BUILD/w-arm"
    swiftc -O -target "x86_64-apple-macos$MIN_MACOS" Sources/Watchdog.swift \\
        -framework IOKit -framework CoreAudio -o "$BUILD/w-x86"
    lipo -create "$BUILD/w-arm" "$BUILD/w-x86" -output "$DIST/payload/ipad-watchdog"
    chmod +x "$DIST/payload/ipad-watchdog"
    ok "ipad-watchdog"

    # ---------- 2. 自检工具 ----------
    say "编译 ipad-here（arm64 + x86_64）"
    swiftc -O -target "arm64-apple-macos$MIN_MACOS" Sources/IPadHere.swift \\
        -framework IOKit -framework CoreAudio -o "$BUILD/h-arm"
    swiftc -O -target "x86_64-apple-macos$MIN_MACOS" Sources/IPadHere.swift \\
        -framework IOKit -framework CoreAudio -o "$BUILD/h-x86"
    lipo -create "$BUILD/h-arm" "$BUILD/h-x86" -output "$DIST/payload/ipad-here"
    chmod +x "$DIST/payload/ipad-here"
    ok "ipad-here"

    # ---------- 3. 菜单栏 app（内含虚拟屏）----------
    say "编译菜单栏面板（arm64 + x86_64）"
    swiftc -O -parse-as-library -target "arm64-apple-macos$MIN_MACOS" \\
        Sources/MenuBar.swift Sources/VirtualScreen.swift \\
        -framework SwiftUI -framework AppKit -o "$BUILD/m-arm"
    swiftc -O -parse-as-library -target "x86_64-apple-macos$MIN_MACOS" \\
        Sources/MenuBar.swift Sources/VirtualScreen.swift \\
        -framework SwiftUI -framework AppKit -o "$BUILD/m-x86"
    lipo -create "$BUILD/m-arm" "$BUILD/m-x86" -output "$BUILD/menu-bar"
    ok "菜单栏面板（含虚拟屏）"
fi"""

    text = replace_once(text, old_block, new_block, "build.sh ONLY_NATIVE_ARCH")
    path.write_text(text, encoding="utf-8")
    print(f"PATCHED: {path}")


def patch_install_sh(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    needle = '[ -f "$SUPPORT/interval" ] || echo "10" > "$SUPPORT/interval"'
    if needle in text:
        print(f"OK (already patched): {path}")
        return
    text = replace_once(
        text,
        'mkdir -p "$SUPPORT"\ncp "payload/$BIN_NAME" "$SUPPORT/$BIN_NAME"',
        f'mkdir -p "$SUPPORT"\n{needle}\ncp "payload/$BIN_NAME" "$SUPPORT/$BIN_NAME"',
        "install.sh default interval seed",
    )
    path.write_text(text, encoding="utf-8")
    print(f"PATCHED: {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Patch nishtica/ipad-sidecar-display for headless Mac mini / Mac Studio use.")
    parser.add_argument("repo_dir", help="Path to cloned ipad-sidecar-display repository")
    parser.add_argument("--default-size", default="1194x834", help="Default logical 2x HiDPI resolution (e.g., 1194x834)")
    args = parser.parse_args()

    w, h = parse_size(args.default_size)
    repo = Path(args.repo_dir).resolve()
    required = [
        repo / "Sources" / "VirtualScreen.swift",
        repo / "Sources" / "Watchdog.swift",
        repo / "build.sh",
        repo / "Packaging" / "install.sh",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        print(f"ERROR: Missing expected upstream files: {', '.join(missing)}", file=sys.stderr)
        return 1

    patch_virtual_screen(required[0], w, h)
    patch_watchdog(required[1])
    patch_build_sh(required[2])
    patch_install_sh(required[3])
    print(f"Done. Default virtual display logical size: {w}x{h} (2x HiDPI = {w*2}x{h*2})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
