#!/usr/bin/env python3
# drive23.py — 填真实美国号(quackr) → Continue → 抓发包方式(HTTP/native)与响应
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")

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

# 到 Sign Up 页
sh(["shell", f"pm clear {PKG}"], 40)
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
say(f"=== Sign Up: {on} | 填号 {PHONE} ===")
ns = parse(dump("signup"))

# 填手机号
ed = find(ns, rid_sub="signup_login_phone_number_area")
if ed:
    say(f"  输入框 ({ed['cx']},{ed['cy']})")
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    sh(["shell", f"input text {PHONE}"], 20); time.sleep(2)
    ns = parse(dump("filled"))
    say("  填入后: " + " | ".join([x["text"] for x in ns if x["text"]])[:200])
else:
    say("  !! 没找到手机号输入框")

# 清日志 → 点 Continue → 抓包
sh(["logcat", "-c"], 20)
cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont:
    say(f"  点 Continue ({cont['cx']},{cont['cy']})")
    tap(cont["cx"], cont["cy"])
else:
    say("  !! 没找到 Continue")

time.sleep(14)
ns2 = parse(dump("after"))
say("=== 点后页面 ===")
say("  " + " | ".join([x["text"] for x in ns2 if x["text"]])[:400])
for n in ns2:
    if n["clk"] or n["cls"] in ("EditText", "Button"):
        say(f"    {n['cls']:<11} ({n['cx']},{n['cy']}) t='{n['text'][:30]}' rid={n['rid'][-32:]}")

# 抓全部日志里的网络痕迹
allog = sh(["logcat", "-d"], 90)
open(os.path.join(SHOTS, "logcat_all.txt"), "w").write(allog)
say("=== 网络痕迹 ===")
net = [l for l in allog.splitlines() if any(k in l for k in
       ("OkHttp", "http", "HTTP", "TpClient", "tzim", "Jus3", "seal", "Seal",
        "accessCode", "AccessCode", "sms", "SMS", "register", "Register"))]
say(f"  命中 {len(net)} 行")
for l in net[-40:]:
    say("  " + l[:200])

# 当前页 XML 存
say("=== 存图 ===")
sh(["shell", "screencap -p /sdcard/s.png"], 30)
sh(["pull", "/sdcard/s.png", os.path.join(SHOTS, "after_continue.png")], 30)
say("  done")
LOG.close()