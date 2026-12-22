#!/usr/bin/env python3
# drive78.py — TextFree (com.pinger.textfree) PairIP 翻案验证
#   条件: 原版 APK(未改) + redroid arm64 + MindTheGapps GMS + installer=com.android.vending
#   判据: ① logcat 有无 pairip/integrity 报错 ② 能不能出 UI (uiautomator)
import subprocess, os, time, re

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def sh(a, t=90):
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
    return x

def text_of(x):
    return " | ".join(re.findall(r'text="([^"]+)"', x))[:600]

def shot(tag):
    try:
        r = subprocess.run(ADB + ["exec-out", "screencap", "-p"], capture_output=True, timeout=60)
        p = os.path.join(SHOTS, f"{tag}.png")
        open(p, "wb").write(r.stdout or b"")
        say(f"  截图 {p} ({len(r.stdout or b'')}B)")
    except Exception as e:
        say(f"  截图失败 {e}")

say("=== 0. 设备 ===")
say(sh(["shell", "getprop ro.product.cpu.abi"])[:80].strip())
say(sh(["shell", "getprop ro.build.version.release"])[:40].strip())

say("=== 1. GMS 包检查 ===")
say(sh(["shell", "pm list packages | grep -iE 'gms|vending|gsf|gsm'"])[:300].strip() or "NO_GMS")

say("=== 2. 装 TextFree (install-multiple -i com.android.vending) ===")
parts = ["/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
         "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"]
missing = [p for p in parts if not os.path.exists(p)]
say("  parts: " + ", ".join(os.path.basename(p) + ("(MISSING)" if p in missing else "")
                            for p in parts))
say(sh(["shell", f"pm uninstall {PKG}"], 60))
say(sh(["install-multiple", "-i", "com.android.vending", "-r", "-d"] + parts, 600)[-800:])
say("  installer: " + sh(["shell", f"dumpsys package {PKG} | grep -i installerPackageName"])[:200].strip())

say("=== 3. 清 logcat → 拉起 ===")
sh(["logcat", "-c"], 30)
say(sh(["shell", f"monkey -p {PKG} -c android.intent.category.LAUNCHER 1"], 60)[:300].strip())
for i in (1, 2, 3):
    time.sleep(12)
    say(f"--- 第 {i} 段 ({(i)*12}s) ---")
    act = sh(["shell", "dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'"], 30).strip()
    say("  前台: " + act[:200])
    x = dump(f"tf{i}")
    say("  文字: " + text_of(x)[:400])
    shot(f"tf{i}")

say("=== 4. logcat 关键行 ===")
lc = sh(["logcat", "-d"], 90)
keys = [l for l in lc.splitlines() if re.search(r"pairip|integrity|VMTracker|FATAL EXCEPTION|AndroidRuntime|com\.pinger\.textfree.*(error|fail)", l, re.I)]
say("\n".join(keys[-80:])[:5000] or "(无 pairip/integrity/FATAL 行)")

say("=== 5. 进程活着吗 ===")
say(sh(["shell", f"pidof {PKG}"])[:80].strip() or "进程没了")
say("=== 收工 ===")
LOG.close()
