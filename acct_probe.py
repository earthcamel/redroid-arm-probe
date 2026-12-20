#!/usr/bin/env python3
# acct_probe.py — 目的：让 App 自己完成匿名注册，然后导出账号相关落盘物
# 复用 drive5.py 的隐私页过法（长按父容器有效），之后只观察不点选号。
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

def sh(args, t=30):
    try:
        r = subprocess.run(ADB + args, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump_xml(tag):
    sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
    x = sh(["shell", "cat /sdcard/u.xml"], 25)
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
        out.append(dict(text=(n.get("text") or "").strip(),
                        rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1],
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def longpress(x, y, ms=800):
    sh(["shell", f"input touchscreen swipe {x} {y} {x} {y} {ms}"], 40)

def shot(name):
    try:
        d = subprocess.run(ADB + ["exec-out", "screencap", "-p"], capture_output=True, timeout=70).stdout
        open(os.path.join(SHOTS, name), "wb").write(d or b"")
    except Exception:
        pass

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

# ---------- 1. 过隐私页 ----------
x = dump_xml("a0")
ns = parse(x)
texts = [n["text"] for n in ns if n["text"]]
blob = " ".join(texts).lower()
say("=== A0 ===\n  " + " | ".join(texts[:10])[:250])

if "privacy" in blob and "agree" in blob:
    say("=== 隐私页：长按父容器 → Agree ===")
    longpress(100, 926)
    time.sleep(3)
    tap(522, 1069)
    time.sleep(8)
    ns = parse(dump_xml("a1"))
    texts = [n["text"] for n in ns if n["text"]]
    say("  after: " + " | ".join(texts[:10])[:220])
    shot("h_a1.png")

# ---------- 2. 静置观察 90s（等 native 注册/取号流）----------
say("=== 静置 90s，每 20s 采样 ===")
for i in range(5):
    time.sleep(20)
    ns = parse(dump_xml(f"w{i}"))
    t = [n["text"] for n in ns if n["text"]]
    pid = sh(["shell", "pidof me.dingtone.app.im"], 20).strip()
    say(f"  +{(i+1)*20}s pid={pid or '-'} :: " + " | ".join(t[:8])[:170])

# ---------- 3. 导出账号落盘物 ----------
say("=== 导出 App 数据 ===")
BASE = "/data/data/me.dingtone.app.im"
say("-- 目录结构 --")
say(sh(["shell", f"ls -la {BASE}"], 30)[:1500])
say("-- shared_prefs --")
prefs = sh(["shell", f"ls {BASE}/shared_prefs"], 30).strip()
say(prefs or "(无)")
for f in (prefs or "").split():
    body = sh(["shell", f"cat {BASE}/shared_prefs/{f}"], 25)
    say(f"---- {f} ----\n{body[:3000]}")
    open(os.path.join(SHOTS, f"pref_{f}"), "w").write(body)
say("-- mmkv 文件 --")
say(sh(["shell", f"ls -la {BASE}/files/mmkv"], 30)[:2000])
say("-- mmkv 内容(strings) --")
say(sh(["shell", f"for f in {BASE}/files/mmkv/*; do echo \"== $f\"; strings $f | head -40; done"], 90)[:6000])
say("-- databases --")
say(sh(["shell", f"ls -la {BASE}/databases"], 30)[:1500])

# ---------- 4. 全量 logcat ----------
pid = sh(["shell", "pidof me.dingtone.app.im"], 20).strip()
p = int(pid.split()[0]) if pid else 0
say(f"=== 全量 logcat pid={p} ===")
if p:
    full = sh(["logcat", "-d", "--pid", str(p)], 90)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    say(f"  logcat 行数 {len(full.splitlines())}")
    # 只把请求行与关键行打到 job log
    keep = [l for l in full.splitlines() if any(k in l for k in
            ("OkHttp", "http", "seal", "Seal", "register", "Register", "login", "Login",
             "userId", "token", "native", "Jus", "tzim", "60005"))]
    say("\n".join(l[:200] for l in keep[-80:]) or "  (无关键行)")
LOG.close()