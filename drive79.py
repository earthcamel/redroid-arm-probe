#!/usr/bin/env python3
# drive79.py — TextFree 为什么进程死：显式 activity + crash buffer + 全量 ActivityTaskManager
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

def txt(x):
    return " | ".join(re.findall(r'text="([^"]+)"', x))[:400]

say("=== 1. 装 ===")
say(sh(["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 600)[-300:])
say("  pm: " + sh(["shell", "pm list packages | grep pinger"]).strip())
say("  " + sh(["shell", f"dumpsys package {PKG} | grep -E 'versionName|installerPackageName'"]).replace("\n", " ")[:200])

say("=== 2. launcher activity ===")
ra = sh(["shell", f"cmd package resolve-activity --brief {PKG}"], 50)
say(ra[:300].strip())
act = ""
for l in ra.splitlines():
    if "/" in l and PKG in l:
        act = l.strip()
        break
say("  取到 activity: " + (act or "(无)"))
say("  MAIN 列表: " + sh(["shell", f"dumpsys package {PKG} | grep -A3 'android.intent.action.MAIN'"], 50)[:400].replace("\n", " "))

say("=== 3. 清 log + 拉起 ===")
sh(["logcat", "-c"], 30)
sh(["logcat", "-c", "-b", "crash"], 30)
if act:
    say("  am start: " + sh(["shell", f"am start -n {act}"], 60)[:400].strip())
else:
    say("  monkey: " + sh(["shell", f"monkey -p {PKG} -c android.intent.category.LAUNCHER 1"], 60)[:300].strip())

for i in (1, 2):
    time.sleep(10)
    say(f"--- {i*10}s ---")
    say("  前台: " + sh(["shell", "dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'"], 30).strip()[:200])
    say("  pid: " + sh(["shell", f"pidof {PKG}"]).strip())
    x = dump(f"d{i}")
    say("  文字: " + txt(x))

say("=== 4. crash buffer ===")
say(sh(["logcat", "-d", "-b", "crash"], 60)[-3000:])

say("=== 5. main logcat（pinger/textfree/pairip/ActivityTaskManager）===")
lc = sh(["logcat", "-d"], 90)
lines = [l for l in lc.splitlines() if re.search(r"pinger|textfree|pairip|integrity|ActivityTaskManager|FATAL|died", l, re.I)]
say("\n".join(lines[-150:])[:7000] or "(无命中)")

say("=== 6. dmesg 最后 ===")
say(sh(["shell", "dmesg | tail -20"], 40)[-1500:])
say("=== 收工 ===")
LOG.close()
