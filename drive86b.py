#!/usr/bin/env python3
# drive86b.py — 重起后：等设备回来 → 验证 zygisk/PIF/指纹 → TextFree 测
import subprocess, os, time, re

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
LOG = open("/tmp/drive_log.txt", "a")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def sh_cmd(args, t=60, tag="c"):
    out = f"/tmp/_o_{tag}.txt"
    try:
        with open(out, "wb") as f:
            p = subprocess.Popen(["timeout", "-k", "3", str(t)] + [str(a) for a in args],
                                 stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            try:
                p.wait(timeout=t + 15)
            except subprocess.TimeoutExpired:
                p.kill()
                try:
                    p.wait(timeout=5)
                except Exception:
                    pass
    except Exception as e:
        return f"__EXC__ {e}"
    try:
        return open(out, encoding="utf-8", errors="ignore").read().strip()
    except Exception:
        return ""

say("=== 86b.1 等设备 ===")
t0 = time.time()
dev = False
for i in range(1, 25):
    sh_cmd(["adb", "start-server"], 15, "ss")
    sh_cmd(["adb", "connect", "127.0.0.1:5555"], 15, "cn")
    st = sh_cmd(ADB + ["get-state"], 15, "st")
    say(f"  [{i}] {int(time.time()-t0)}s state={st[:50]}")
    if st.strip() == "device":
        dev = True
        break
    time.sleep(5)

if dev:
    say("=== 86b.2 验证 ===")
    say("  settings: " + sh_cmd(ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60, "v1")[:200])
    say("  modules: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 60, "v2")[:200])
    say("  fp: " + sh_cmd(ADB + ["shell", "getprop ro.build.fingerprint"], 30, "v3")[:150])
    say("  brand: " + sh_cmd(ADB + ["shell", "getprop ro.product.brand"], 30, "v4")[:80])
    say("  zygisk log: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'zygisk|playintegrity' | tail -5"], 60, "v5")[:300])

    say("=== 86b.3 TextFree ===")
    say("  install: " + sh_cmd(ADB + ["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 300, "i1")[-200:])
    say("  am: " + sh_cmd(ADB + ["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60, "i2")[:200])
    time.sleep(20)
    say("  top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 60, "i3")[:200])
    u = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u.xml && cat /sdcard/u.xml"], 60, "i4")
    say("  文字1: " + " | ".join(re.findall(r'text="([^"]+)"', u))[:400])

    # Play Store 的「Updating Google apps」把 TFSplash 顶走 → 踢掉它再拉一次
    say("  force-stop: " + sh_cmd(ADB + ["shell", "am force-stop com.android.vending"], 30, "i4b")[:80])
    time.sleep(3)
    say("  am2: " + sh_cmd(ADB + ["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60, "i4c")[:200])
    time.sleep(15)
    say("  top2: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 60, "i4d")[:200])
    u2 = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u.xml && cat /sdcard/u.xml"], 60, "i5")
    say("  文字2: " + " | ".join(re.findall(r'text="([^"]+)"', u2))[:400])

    say("  magisk logcat: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'zygisk|magisk' | tail -12"], 60, "m1")[:600])

    lc = sh_cmd(ADB + ["logcat", "-d"], 80, "i6")
    lines = [l for l in lc.splitlines() if re.search(r"ntegrity|pairip|PlayCore|zygisk|Accessibility", l, re.I)]
    say("\n".join(lines[-60:])[:3000])
else:
    say("  设备没回来 (dev False)")

say("=== 86b done ===")
LOG.close()
