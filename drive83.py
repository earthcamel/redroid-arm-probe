#!/usr/bin/env python3
# drive82.py — Zygisk 用 INSERT 打开 + docker restart 重启 + 验证模块 + TextFree 测
import subprocess, os, time, re

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
LOG = open("/tmp/drive_log.txt", "w")
import time as _t
def ts(): return _t.strftime("%H:%M:%S")

def say(s):
    print(f"[{ts()}] " + str(s)); LOG.write(str(s) + "\n"); LOG.flush()

def sh(a, t=120):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__EXC__ {e}"

def hx(cmd, t=120):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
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

say("=== 1. magisk ===")
say("  ver: " + sh(["shell", "magisk -v"]).strip()[:120])
say("  settings(before): " + sh(["shell", "magisk --sqlite \"SELECT key,value FROM settings\""]).replace("\n", " ; ")[:300])

say("=== 2. 开 Zygisk (INSERT) ===")
say("  ins: " + sh(["shell", "magisk --sqlite \"INSERT OR REPLACE INTO settings (key,value) VALUES('zygisk',1)\""], 60).strip()[:300])
say("  settings(after): " + sh(["shell", "magisk --sqlite \"SELECT key,value FROM settings\""]).replace("\n", " ; ")[:300])

say("=== 3. PIF 模块 ===")
mods = sh(["shell", "ls /data/adb/modules"]).replace("\n", " ")[:200]
say("  modules: " + mods)
if "pif" not in mods.lower() and "integrity" not in mods.lower():
    say("  install: " + sh(["shell", "magisk --install-module /data/local/tmp/pif.zip"], 120)[-300:])
else:
    say("  (已存在模块目录)")

say("=== 4. docker restart 重启 ===")
say("  docker: " + hx("sudo docker restart rd", 120).strip()[:200])
time.sleep(25)
ok = False
for i in range(15):
    time.sleep(10)
    hx("adb connect 127.0.0.1:5555", 20)
    st = sh(["get-state"], 20).strip()
    if i % 3 == 0:
        say(f"  [{i}] state={st} | docker={hx('sudo docker ps -a --format \"{{.Status}}\" --filter name=rd').strip()[:80]}")
    if st == "device":
        ok = True
        break
say("  重启后 ok=" + str(ok) + " state=" + sh(["get-state"], 20).strip())
if ok:
    time.sleep(15)
    sh(["root"], 30)
    time.sleep(5)

say("=== 5. 重启后确认 ===")
say("  id: " + sh(["shell", "id"]).strip()[:100])
say("  settings: " + sh(["shell", "magisk --sqlite \"SELECT key,value FROM settings\""]).replace("\n", " ; ")[:300])
say("  modules: " + sh(["shell", "ls /data/adb/modules 2>&1"]).replace("\n", " ")[:300])
say("  fingerprint: " + sh(["shell", "getprop ro.build.fingerprint"]).strip()[:200])
say("  brand: " + sh(["shell", "getprop ro.product.brand"]).strip()[:80])
say("  zygisk log: " + sh(["shell", "logcat -d | grep -iE 'zygisk|playintegrity|pif' | tail -5"]).replace("\n", " / ")[:400])

say("=== 6. TextFree ===")
say(sh(["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 300)[-200:])
sh(["shell", "logcat -c"], 30)
say("  am start: " + sh(["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60)[:200].strip())
time.sleep(20)
say("  前台: " + sh(["shell", "dumpsys activity activities | grep topResumedActivity"]).strip()[:200])
say("  文字: " + dump("pif1"))
time.sleep(15)
say("  文字2: " + dump("pif2"))
say("  前台2: " + sh(["shell", "dumpsys activity activities | grep topResumedActivity"]).strip()[:200])

say("=== 7. integrity logcat ===")
lc = sh(["logcat", "-d"], 90)
lines = [l for l in lc.splitlines() if re.search(r"ntegrity|pairip|Finsky|PlayCore|gms", l, re.I)]
say("\n".join(lines[-120:])[:6000] or "(无)")
say("=== 收工 ===")
LOG.close()
