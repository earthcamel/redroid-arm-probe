#!/usr/bin/env python3
# drive81.py — Magisk + Zygisk + PlayIntegrityFix 能不能让 Play Integrity 过
import subprocess, os, time, re

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
LOG = open("/tmp/drive_log.txt", "w")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def sh(a, t=120):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__EXC__ {e}"

def dump(tag):
    x = ""
    for _ in range(3):
        sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
        x = sh(["shell", "cat /sdcard/u.xml"], 25)
        if "<" in x and "node" in x:
            break
        time.sleep(3)
    if "<" in x:
        open(os.path.join(SHOTS, f"u_{tag}.xml"), "w").write(x)
    return " | ".join(re.findall(r'text="([^"]+)"', x))[:400]

say("=== 1. magisk 在不在 ===")
say("  which: " + sh(["shell", "which magisk"]).strip())
say("  ver: " + sh(["shell", "magisk -v"]).strip()[:200])
say("  id: " + sh(["shell", "id"]).strip()[:120])
say("  modules: " + sh(["shell", "ls /data/adb/modules 2>&1"]).replace("\n", " ")[:200])

say("=== 2. 开 Zygisk ===")
say("  sqlite: " + sh(["shell", "magisk --sqlite \"UPDATE settings SET value=1 WHERE key='zygisk'\""], 60).strip()[:200])
say("  settings: " + sh(["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60).replace("\n", " ; ")[:400])

say("=== 3. 装 PIF 模块 ===")
say("  pif: " + sh(["shell", "ls -la /data/local/tmp/pif.zip"], 40).strip()[:200])
say("  install: " + sh(["shell", "magisk --install-module /data/local/tmp/pif.zip"], 120).strip()[:400])

say("=== 4. 重启 ===")
sh(["reboot"], 40)
time.sleep(15)
for i in range(12):
    time.sleep(10)
    st = sh(["get-state"], 20).strip()
    if st == "device":
        break
    sh(["connect", "127.0.0.1:5555"], 20)
say("  重启后状态: " + sh(["get-state"], 20).strip())
time.sleep(15)
sh(["root"], 30)
time.sleep(5)
say("  id: " + sh(["shell", "id"]).strip()[:120])

say("=== 5. 重启后确认 ===")
say("  modules: " + sh(["shell", "ls /data/adb/modules 2>&1"]).replace("\n", " ")[:200])
say("  fingerprint: " + sh(["shell", "getprop ro.build.fingerprint"]).strip()[:200])
say("  brand: " + sh(["shell", "getprop ro.product.brand"]).strip()[:80])

say("=== 6. 装 TextFree + 拉起 ===")
say(sh(["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 600)[-200:])
sh(["shell", "logcat -c"], 30)
say("  am start: " + sh(["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60)[:200].strip())
time.sleep(20)
say("  前台: " + sh(["shell", "dumpsys activity activities | grep topResumedActivity"]).strip()[:200])
say("  文字: " + dump("pif1"))
time.sleep(20)
say("  文字2: " + dump("pif2"))
say("  前台2: " + sh(["shell", "dumpsys activity activities | grep topResumedActivity"]).strip()[:200])

say("=== 7. integrity 相关 logcat ===")
lc = sh(["logcat", "-d"], 90)
lines = [l for l in lc.splitlines() if re.search(r"ntegrity|pairip|Finsky|PlayCore|gms", l, re.I)]
say("\n".join(lines[-120:])[:6000] or "(无)")
say("=== 收工 ===")
LOG.close()
