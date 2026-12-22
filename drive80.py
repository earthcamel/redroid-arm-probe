#!/usr/bin/env python3
# drive80.py — GMS 为什么在 App 起来那一秒死 + Play Store 是否 enabled
import subprocess, os, time, re

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
LOG = open("/tmp/drive_log.txt", "w")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def sh(a, t=90):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__EXC__ {e}"

say("=== A. 禁用包 / Play ===")
say("  disabled: " + sh(["shell", "pm list packages -d"]).strip()[:500])
say("  gms/vending: " + sh(["shell", "pm list packages | grep -iE 'gms|vending|gsf'"]).replace("\n", " ")[:400])
say("  vending: " + sh(["shell", "dumpsys package com.android.vending | grep -E 'enabled=|versionName='"], 40).replace("\n", " ")[:200])
say("  gms: " + sh(["shell", "dumpsys package com.google.android.gms | grep -E 'enabled=|versionName='"], 40).replace("\n", " ")[:200])
say("  ps gms: " + sh(["shell", "ps -A | grep -E 'gms|vending'"]).replace("\n", " ")[:300])

say("=== B. 装 + 拉起 ===")
say(sh(["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 600)[-200:])
sh(["logcat", "-c"], 30)
say("  am start: " + sh(["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60)[:200].strip())
time.sleep(25)

say("=== C. GMS 死前后原样上下文 ===")
lc = sh(["logcat", "-d", "-v", "time"], 90)
lines = lc.splitlines()
hit = [i for i, l in enumerate(lines) if ("gms" in l and "has died" in l) or ("gms" in l and "FATAL" in l)]
say(f"  命中 {len(hit)} 处")
shown = set()
for i in hit[:2]:
    for j in range(max(0, i - 45), min(len(lines), i + 15)):
        if j in shown:
            continue
        shown.add(j)
        say("  " + lines[j][:260])

say("=== D. 拉起后 30s 状态 ===")
say("  前台: " + sh(["shell", "dumpsys activity activities | grep -E 'topResumedActivity'"]).strip()[:200])
say("  ps gms: " + sh(["shell", "ps -A | grep -E 'gms|vending'"]).replace("\n", " ")[:300])
say("  pid: " + sh(["shell", f"pidof {PKG}"]).strip())

say("=== E. 等 20s 看 gms 会不会自愈 + 再拉一次 ===")
time.sleep(20)
say("  ps gms: " + sh(["shell", "ps -A | grep -E 'gms|vending'"]).replace("\n", " ")[:300])
sh(["shell", f"am force-stop {PKG}"], 30)
time.sleep(3)
sh(["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60)
time.sleep(15)
x = ""
sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
x = sh(["shell", "cat /sdcard/u.xml"], 25)
say("  文字: " + " | ".join(re.findall(r'text="([^"]+)"', x))[:400])
say("=== 收工 ===")
LOG.close()
