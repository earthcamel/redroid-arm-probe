#!/usr/bin/env python3
# drive84b.py — 重启后：验证 zygisk/PIF/指纹 → 装 TextFree → 拉起 → 看对话框
import subprocess, os, time, re

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
LOG = open("/tmp/drive_log.txt", "a")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def sh_cmd(args, t=90, tag="c"):
    out = f"/tmp/_o_{tag}.txt"
    q = " ".join("'" + str(a).replace("'", "'\\''") + "'" for a in args)
    cmd = f"timeout {t} {q} > {out} 2>&1"
    try:
        subprocess.run(cmd, shell=True, timeout=t + 20)
    except Exception as e:
        return f"__EXC__ {e}"
    try:
        return open(out, encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""

def say_sh(label, args, t=90, tag="c"):
    r = sh_cmd(args, t, tag)
    say(f"  {label}: " + r.replace("\n", " | ")[:400].strip())

say("=== 84b: 重启后 ===")
say_sh("state", ["adb", "-s", SERIAL, "get-state"], 30)
say_sh("id", ADB + ["shell", "id"], 30)

say("=== 84b: zygisk / PIF / 指纹 ===")
say_sh("settings", ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60)
say_sh("modules", ADB + ["shell", "ls /data/adb/modules"], 60)
say_sh("fingerprint", ADB + ["shell", "getprop ro.build.fingerprint"], 30)
say_sh("brand", ADB + ["shell", "getprop ro.product.brand"], 30)
say_sh("zygisk_log", ADB + ["shell", "logcat -d | grep -iE 'zygisk|playintegrity|pif' | tail -6"], 60)

say("=== 84b: 装 TextFree ===")
say_sh("install", ADB + ["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 300, "inst")
say_sh("am_start", ADB + ["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60)

time.sleep(20)
say("=== 84b: 20s 后 ===")
say_sh("top", ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 60)
say_sh("uidump1", ADB + ["shell", "uiautomator dump /sdcard/u.xml; cat /sdcard/u.xml"], 60, "u1")
u1 = sh_cmd(ADB + ["shell", "cat /sdcard/u.xml"], 30)
say("  文字1: " + " | ".join(re.findall(r'text="([^"]+)"', u1))[:400])
time.sleep(15)
say_sh("uidump2", ADB + ["shell", "uiautomator dump /sdcard/u.xml; cat /sdcard/u.xml"], 60, "u2")
u2 = sh_cmd(ADB + ["shell", "cat /sdcard/u.xml"], 30)
say("  文字2: " + " | ".join(re.findall(r'text="([^"]+)"', u2))[:400])

say("=== 84b: integrity logcat ===")
lc = sh_cmd(ADB + ["logcat", "-d"], 80, "lc")
lines = [l for l in lc.splitlines() if re.search(r"ntegrity|pairip|Finsky|PlayCore|gms", l, re.I)]
say("\n".join(lines[-100:])[:5000] or "(无)")
say("=== 84b done ===")
LOG.close()
