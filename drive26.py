#!/usr/bin/env python3
# drive26.py — 正确时序：OK → 轮询等弹窗(Error先关) → Continue Activation → Activate Now → userId → 选号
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

def typ(s):
    sh(["shell", f"input text {s}"], 25)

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

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    return ns

# ---------- 到 Sign Up ----------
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
say(f"=== Sign Up: {on} | 号 {PHONE} ===")
ns = parse(dump("signup"))

ed = find(ns, rid_sub="signup_login_phone_number_area")
if ed:
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    typ(PHONE); time.sleep(2)
    ns = parse(dump("filled"))

cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont:
    tap(cont["cx"], cont["cy"]); time.sleep(9)
ns = show("confirm")

ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
if ok:
    say(f"  点 OK ({ok['cx']},{ok['cy']})")
    tap(ok["cx"], ok["cy"])
else:
    say("  !! 无 OK")

# ---------- 轮询等待弹窗（关键修正） ----------
say("=== 轮询等 Continue Activation（最多 150s）===")
activated = False
for i in range(15):
    time.sleep(10)
    ns = parse(dump(f"poll{i}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    low = txt.lower()
    act = find(ns, text_sub="activate now")
    err = find(ns, text_sub="failed to send")
    if act:
        say(f"  [{i*10+10}s] 见 Continue Activation → 点 Activate Now ({act['cx']},{act['cy']})")
        tap(act["cx"], act["cy"])
        activated = True
        time.sleep(18)
        break
    if err:
        say(f"  [{i*10+10}s] 发码失败弹窗 → 关掉继续等")
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb:
            tap(okb["cx"], okb["cy"])
        time.sleep(4)
        continue
    if "access code" in low and find(ns, cls="EditText"):
        say(f"  [{i*10+10}s] 到验证码输入页 → 找 Skip/返回")
        skb = find(ns, text_sub="skip")
        if skb:
            tap(skb["cx"], skb["cy"]); time.sleep(10)
        break
    say(f"  [{i*10+10}s] {txt[:110]}")

say(f"=== activated={activated} ===")
ns = show("after_activate")

# ---------- 可能要求密码 ----------
for rnd in range(3):
    ns = parse(dump(f"pw{rnd}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    ets = [x for x in ns if x["cls"] == "EditText"]
    if ("password" in txt.lower() or "create" in txt.lower()) and ets:
        say(f"  密码页 {len(ets)} 框")
        for e in ets[:2]:
            tap(e["cx"], e["cy"]); time.sleep(1); typ("Sunrise2024x"); time.sleep(1)
        b = find(ns, text_sub="continue") or find(ns, text_sub="done") or find(ns, text_sub="next") or find(ns, text_sub="ok")
        if b:
            tap(b["cx"], b["cy"]); time.sleep(15)
            continue
    break

# ---------- userId ----------
say("=== userId ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
us = sorted(set(re.findall(r"userId=(\d+)", f2)))
say(f"  userId: {us}")
say("  local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:400])
say("  private_phone: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from private_phone'"], 25)[:300])

# ---------- 有 userId 就去选号 ----------
if us and any(u not in ("0", "") for u in us):
    say("=== 去选号 ===")
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(18)
    ns = parse(dump("main"))
    sk = find(ns, text_sub="skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns = parse(dump("main2"))
    num = find(ns, rid_sub="FindLayout")
    if num:
        tap(num["cx"], num["cy"]); time.sleep(10)
        ns = show("number_page")
        ed2 = [x for x in ns if x["cls"] == "EditText"]
        if ed2:
            tap(ed2[0]["cx"], ed2[0]["cy"]); time.sleep(1)
            typ("212")
            sbtn = find(ns, rid_sub="private_choose_search_btn")
            if sbtn:
                tap(sbtn["cx"], sbtn["cy"]); time.sleep(20)
                show("search_result")
else:
    say("  仍无 userId")
LOG.close()