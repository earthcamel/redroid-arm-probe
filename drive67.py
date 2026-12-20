#!/usr/bin/env python3
# drive67.py — ★原版 APK + redroid 真GMS：看 PairIP 放不放（不改包/不重签/不frida）
#   逻辑：reboot 后容器内 curl 下原版 APK → adb install → 启动 → 判"崩不崩"
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

# 候选：包名 + 几个直链源（原版、未改）
TARGETS = [
    ("TextNow", "com.enflick.android.TextNow",
     ["https://d.apkpure.com/b/APK/com.enflick.android.TextNow?version=latest",
      "https://apkpure.com/textnow-free-calls-texting/com.enflick.android.TextNow/download"]),
    ("TextFree", "com.pinger.textfree",
     ["https://d.apkpure.com/b/APK/com.pinger.textfree?version=latest"]),
]

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def sh(a, t=120):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def shx(a, t=180):
    """在宿主机（Ubuntu）执行"""
    try:
        r = subprocess.run(a, shell=True, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def dump(tag):
    x = ""
    for _ in range(3):
        sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
        x = sh(["shell", "cat /sdcard/u.xml"], 25)
        if "<" in x and "node" in x:
            break
        time.sleep(2)
    if "<" in x and "</hierarchy>" not in x:
        x = ""
    if "<" in x:
        open(os.path.join(SHOTS, f"u_{tag}.xml"), "w").write(x)
    return x

def parse(xml):
    out = []
    if "<" not in xml:
        return out
    try:
        root = ET.fromstring(xml[xml.index("<"):])
    except Exception:
        return out
    for n in root.iter("node"):
        b = n.get("bounds") or ""
        m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", b)
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        out.append(dict(text=(n.get("text") or "").strip(), rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1 + x2)//2, cy=(y1 + y2)//2))
    return out

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    return ns

# ---------- 设备环境自检（PairIP 吃的就是这些）----------
say("=== 环境自检（PairIP 判据）===")
say("  ro.product.model = " + sh(["shell", "getprop ro.product.model"], 20).strip())
say("  ro.build.tags    = " + sh(["shell", "getprop ro.build.tags"], 20).strip())
say("  ro.product.cpu.abi = " + sh(["shell", "getprop ro.product.cpu.abi"], 20).strip())
say("  build fingerprint = " + sh(["shell", "getprop ro.build.fingerprint"], 20).strip())
say("  GMS 版本 = " + sh(["shell", "dumpsys package com.google.android.gms | grep versionName | head -1"], 25).strip())
say("  Play Store 在? = " + ("YES" if "com.android.vending" in sh(["shell", "pm list packages com.android.vending"], 25) else "NO"))
say("  Play Integrity 客户端 = " + ("YES" if "integrity" in sh(["shell", "pm list packages | grep -i integrity"], 25) else "NO"))

# ---------- 逐 App：下原版 APK → 装 → 起 ----------
for name, pkg, urls in TARGETS:
    say(f"\n===== {name} ({pkg}) =====")
    got = None
    for u in urls:
        say(f"  试下: {u[:90]}")
        out = shx(f"cd /tmp && curl -sL --max-time 180 -A 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36' -o /tmp/{pkg}.apk '{u}' ; ls -l /tmp/{pkg}.apk 2>/dev/null | awk '{{print $5}}'", 240)
        size = (out.strip().splitlines() or ["0"])[-1].strip()
        try:
            n = int(size)
        except Exception:
            n = 0
        say(f"    得到 {n} 字节")
        if n > 3_000_000:
            # 校验是不是 zip(APK)
            head = shx(f"head -c 2 /tmp/{pkg}.apk | xxd -p", 30).strip()
            say(f"    文件头 {head} (504b=zip 正常)")
            if head.startswith("504b"):
                got = f"/tmp/{pkg}.apk"
                break
    if not got:
        say("  ✗ 下不到原版 APK，跳过")
        continue

    say("  装（原包，不改不签）…")
    r = sh(["install", "-r", "-g", got], 300)
    ok = "Success" in r
    say("  安装: " + r.strip()[-220:])
    if not ok:
        say("  ✗ 装失败")
        continue

    # 记录安装来源（PairIP 会看 installer）
    say("  installer: " + sh(["shell", f"pm dump {pkg} | grep -i installerPackageName | head -2"], 30).strip())

    say("  启动…")
    sh(["shell", "logcat -c"], 20)
    sh(["shell", f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1"], 60)
    time.sleep(22)

    # 判活：进程在不在 / 有没有崩
    pid = sh(["shell", f"pidof {pkg}"], 20).strip()
    say(f"  pid = {pid or '(空=已退)'}")
    ns = show(f"{pkg.split('.')[-1]}_ui")

    lg = sh(["logcat", "-d"], 60)
    open(os.path.join(SHOTS, f"logcat_{pkg}.txt"), "w").write(lg)
    crash = [l for l in lg.splitlines() if "FATAL" in l or "AndroidRuntime" in l
             or "pairip" in l.lower() or "Integrity" in l]
    say(f"  crash/pairip 相关日志 {len(crash)} 条：")
    for l in crash[:8]:
        say("    " + l.strip()[:190])

    verdict = "活（PairIP 放行？）" if pid else "崩/退（疑似 PairIP 拦）"
    say(f"  ★判: {verdict}")

say("\n=== 收工 ===")
LOG.close()