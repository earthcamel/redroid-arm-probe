#!/usr/bin/env python3
# drive22.py — 扒 Email 入口那个 WebView：它到底加载哪个站（CDP /json/list + Runtime.evaluate）
import subprocess, re, time, os, json, urllib.request
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"

def sh(a, t=30):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump(tag):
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
        out.append(dict(text=(n.get("text") or "").strip(), rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1],
                        clk=n.get("clickable") == "true", cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def find(ns, rid_sub=None, text_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]:
            continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower():
            continue
        if cls and n["cls"] != cls:
            continue
        return n
    return None

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def cdp_targets(port=9300):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=15) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        return {"error": str(e)}

# ---------- 到 Sign Up 页 ----------
sh(["shell", f"pm clear {PKG}"], 40)
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(16)
for rnd in range(3):
    ns = parse(dump(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service"); ag = find(ns, rid_sub="btn_agree")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(6)

on = False
for rnd in range(6):
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(8)
    ns = parse(dump(f"w{rnd}"))
    low = " ".join([x["text"] for x in ns if x["text"]]).lower()
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns = parse(dump(f"w{rnd}b"))
        low = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if "sign up" in low:
        on = True
        break
say(f"=== 到 Sign Up: {on} ===")
ns = parse(dump("signup"))

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
say(f"pid={pid}")

# ---------- 1. 点 "Or" 行（可点，可能展开更多登录方式） ----------
say("=== 1. 点 Or 行 ===")
orr = find(ns, rid_sub="signup_login_email_facebook_or")
if orr:
    tap(orr["cx"], orr["cy"]); time.sleep(8)
    ns = parse(dump("after_or"))
    say("  → " + " | ".join([x["text"] for x in ns if x["text"]])[:260])
    for n in ns:
        if n["clk"] or n["cls"] in ("EditText", "Button"):
            say(f"    {n['cls']:<11} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-30:]}")

# ---------- 2. 点 Email 入口，然后扒 WebView ----------
say("=== 2. 点 Email 入口 → 扒 WebView ===")
em = find(ns, rid_sub="signup_login_email_layout")
if em:
    tap(em["cx"], em["cy"]); time.sleep(10)
else:
    say("  未找到 Email 入口")

# WebView devtools socket 枚举
say("  -- WebView sockets --")
socks = sh(["shell", f"cat /proc/net/unix | grep -i webview"], 25).strip()
say("  " + (socks[:600] or "(无)"))
names = re.findall(r"(@?[\w./-]*webview_devtools_remote[\w_]*)", socks)
say(f"  候选: {names[:5]}")

for nm in names[:3]:
    nm2 = nm.lstrip("@")
    sh(["forward", "--remove-all"], 10)
    out = sh(["forward", "tcp:9300", f"localabstract:{nm2}"], 20)
    time.sleep(2)
    tg = cdp_targets(9300)
    say(f"  [{nm2}] → {str(tg)[:500]}")

# ---------- 3. 同时 dump 当前页 ----------
say("=== 3. 当前页 ===")
ns3 = parse(dump("webview_page"))
say("  " + " | ".join([x["text"] for x in ns3 if x["text"]])[:400])
for n in ns3:
    if n["clk"] or n["cls"] in ("EditText", "Button"):
        say(f"    {n['cls']:<11} ({n['cx']},{n['cy']}) t='{n['text'][:30]}' rid={n['rid'][-30:]}")

say("=== 4. 判定 ===")
f2 = sh(["logcat", "-d", "--pid", pid], 50)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
# WebView 加载的 URL 常出现在 logcat
urls = re.findall(r"https?://[^\s\"'<>]+", f2)
say("  日志里的 URL: " + " | ".join(sorted(set(urls))[:8])[:500])
LOG.close()