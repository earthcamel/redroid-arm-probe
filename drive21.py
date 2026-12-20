#!/usr/bin/env python3
# drive21.py — 最后穷尽：Sign Up 页不填直接 Continue + 枚举该页全部入口(FB/微信/其他)
import subprocess, re, time, os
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
                        clk=n.get("clickable") == "true", en=n.get("enabled") != "false",
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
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

# 起 App → 到 Sign Up 页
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
    txt = " ".join([x["text"] for x in ns if x["text"]])
    low = txt.lower()
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns = parse(dump(f"w{rnd}b"))
        txt = " ".join([x["text"] for x in ns if x["text"]])
        low = txt.lower()
    say(f"[w{rnd}] {txt[:150]}")
    if "sign up" in low:
        on = True
        break

say(f"=== 到 Sign Up: {on} ===")
ns = parse(dump("signup"))
say("=== Sign Up 页全部节点（含不可点）===")
for n in ns:
    if n["text"] or n["clk"] or "signup" in n["rid"] or "login" in n["rid"]:
        say(f"  {n['cls']:<12} clk={int(n['clk'])} en={int(n['en'])} ({n['cx']},{n['cy']}) t='{n['text'][:28]}' rid={n['rid'][-34:]}")

# 1) 不填直接 Continue
say("=== 1. 空提交 Continue ===")
cont = find(ns, rid_sub="signup_login_continue")
if cont:
    say(f"  点 Continue ({cont['cx']},{cont['cy']})")
    tap(cont["cx"], cont["cy"]); time.sleep(10)
    ns2 = parse(dump("empty_cont"))
    say("  → " + " | ".join([x["text"] for x in ns2 if x["text"]])[:300])
else:
    say("  未找到 Continue")

# 2) 找 Facebook / 微信 / 其他登录入口
say("=== 2. 其他登录入口 ===")
ns3 = parse(dump("scan"))
cands = [(n["text"], n["rid"], n["cx"], n["cy"]) for n in ns3
         if any(k in (n["text"] + n["rid"]).lower() for k in ("facebook", "wechat", "weixin", "google", "apple", "twitter"))]
if cands:
    for t, r, x, y in cands:
        say(f"  '{t[:24]}' rid={r[-30:]} ({x},{y})")
    t, r, x, y = cands[0]
    say(f"  试第一个 ({x},{y})")
    tap(x, y); time.sleep(10)
    ns4 = parse(dump("alt_login"))
    say("  → " + " | ".join([x["text"] for x in ns4 if x["text"]])[:300])
else:
    say("  没有 FB/微信/Google 文本入口（可能都在 WebView 里）")

# 3) 点 back 看有没有别的路
say("=== 3. 返回上一页看路径 ===")
bk = find(ns3, rid_sub="signup_login_back")
if bk:
    tap(bk["cx"], bk["cy"]); time.sleep(8)
    ns5 = parse(dump("back1"))
    say("  → " + " | ".join([x["text"] for x in ns5 if x["text"]])[:280])

# 4) 判定
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 50)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"=== userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))} ===")
say("local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:300])
LOG.close()