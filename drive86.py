#!/usr/bin/env python3
# drive86.py — 一把梭: zygisk INSERT → PIF → kill/rm → 同 data 重起容器 → 等设备 → TextFree 测
import subprocess, os, time, re, threading

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "com.pinger.textfree"
os.makedirs("/tmp/shots", exist_ok=True)
LOG = open("/tmp/drive_log.txt", "a")


def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def _run_cmd(args, t, tag):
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

def sh_cmd(args, t=60, tag="c"):
    """看门狗：调用放子线程 + join 限时；卡住就报 __HUNG__ 并往下走"""
    box = {}
    def go():
        try:
            box["v"] = _run_cmd(args, t, tag)
        except Exception as e:
            box["v"] = f"__EXC__ {e}"
    th = threading.Thread(target=go, daemon=True)
    th.start()
    th.join(t + 25)
    if th.is_alive():
        return f"__HUNG__ {t+25}s tag={tag}"
    return box.get("v", "__NONE__")

def _sync():
    """实时把 /tmp/drive_log.txt 推到仓库 progress.txt（HTTP API，不走 git）"""
    import urllib.request, base64, json
    tok = os.environ.get("GH_TOKEN", "")
    url = "https://api.github.com/repos/earthcamel/redroid-arm-probe/contents/progress.txt"
    hdr = {"Authorization": "token " + tok, "Accept": "application/vnd.github+json"}
    while True:
        try:
            data = open("/tmp/drive_log.txt", "rb").read()
            sha = ""
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=15) as r:
                    sha = json.load(r).get("sha", "")
            except Exception:
                pass
            body = {"message": "progress", "content": base64.b64encode(data).decode()}
            if sha:
                body["sha"] = sha
            req = urllib.request.Request(url, data=json.dumps(body).encode(), method="PUT",
                                         headers={**hdr, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                r.read()
        except Exception:
            pass
        time.sleep(10)

threading.Thread(target=_sync, daemon=True).start()

say("=== 86.1 zygisk INSERT ===")
say("  echo: " + sh_cmd(ADB + ["shell", "echo", "hi"], 15, "e0")[:100])
say("  " + sh_cmd(ADB + ["shell", "magisk --sqlite \"INSERT OR REPLACE INTO settings (key,value) VALUES('zygisk',1)\""], 60, "z1")[:200])
say("  settings: " + sh_cmd(ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60, "z2")[:200])

say("=== 86.2 PIF 安装 ===")
say("  " + sh_cmd(ADB + ["shell", "magisk --install-module /data/local/tmp/pif.zip"], 120, "p1")[-300:])
say("  modules: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 60, "p2")[:200])

say("=== 86.3 kill + rm + 重起（保留 data）===")
say("  kill: " + sh_cmd(["sudo", "docker", "kill", "rd"], 30, "k1")[:200])
say("  rm: " + sh_cmd(["sudo", "docker", "rm", "-f", "rd"], 30, "k2")[:200])

env = os.environ.copy()
env.setdefault("RDROID_IMAGE", "redroid/redroid:13.0.0_mindthegapps_magisk")
env["RDROID_KEEP_DATA"] = "1"
try:
    subprocess.run("timeout -k 5 480 python3 -u launch_robust.py > /tmp/launch2.out 2>&1", shell=True, env=env, timeout=520)
except Exception as e:
    say("  launch exc " + str(e))
try:
    lo = open("/tmp/launch2.out", encoding="utf-8", errors="ignore").read()
except Exception:
    lo = ""
say("  launch tail: " + lo[-500:].replace("\n", " | "))

say("=== 86.4 等设备 ===")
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
    say("=== 86.5 验证 ===")
    say("  settings: " + sh_cmd(ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60, "v1")[:200])
    say("  modules: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 60, "v2")[:200])
    say("  fp: " + sh_cmd(ADB + ["shell", "getprop ro.build.fingerprint"], 30, "v3")[:150])
    say("  brand: " + sh_cmd(ADB + ["shell", "getprop ro.product.brand"], 30, "v4")[:80])

    say("=== 86.6 TextFree ===")
    say("  install: " + sh_cmd(ADB + ["install-multiple", "-i", "com.android.vending", "-r", "-d",
        "/tmp/tfx/com.pinger.textfree.apk", "/tmp/tfx/config.arm64_v8a.apk",
        "/tmp/tfx/config.en.apk", "/tmp/tfx/config.xxhdpi.apk"], 300, "i1")[-200:])
    say("  am: " + sh_cmd(ADB + ["shell", f"am start -n {PKG}/.call.activities.TFSplash"], 60, "i2")[:200])
    time.sleep(20)
    say("  top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 60, "i3")[:200])
    u = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u.xml && cat /sdcard/u.xml"], 60, "i4")
    say("  文字1: " + " | ".join(re.findall(r'text="([^"]+)"', u))[:400])
    time.sleep(15)
    u2 = sh_cmd(ADB + ["shell", "cat /sdcard/u.xml"], 30, "i5")
    say("  文字2: " + " | ".join(re.findall(r'text="([^"]+)"', u2))[:400])
    lc = sh_cmd(ADB + ["logcat", "-d"], 80, "i6")
    lines = [l for l in lc.splitlines() if re.search(r"ntegrity|pairip|Finsky|PlayCore|zygisk", l, re.I)]
    say("\n".join(lines[-80:])[:4000])
else:
    say("  设备没回来 (dev False)")

say("=== 86 done ===")
LOG.close()
