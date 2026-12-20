#!/usr/bin/env python3
# drive52.py — ★走免费号页：直接拉 FreeNumberIntroduceActivity / FreeNumberExtendPeriodActivity
#   dex 铁证 american_user_first_try_get_free_number_time → 美国用户首次可免费拿号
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
    x = ""
    for _ in range(4):
        sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
        x = sh(["shell", "cat /sdcard/u.xml"], 25)
        if "<" in x and "node" in x:
            break
        time.sleep(2)
    if "<" in x and "</hierarchy>" not in x:
        x = ""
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

def show(tag, detail=True):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:340])
    if detail:
        for n in ns:
            if n["clk"] or n["cls"] in ("EditText", "Button", "TextView"):
                say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:30]}' rid={n['rid'][-32:]}")
    return ns

def clear_perm(rounds=4, tag="perm"):
    for i in range(rounds):
        ns = parse(dump(f"{tag}{i}"))
        low = " ".join([x["text"] for x in ns if x["text"]]).lower()
        sk = find(ns, rid_sub="btn_skip")
        if sk and ("permission" in low or "phone access" in low):
            tap(sk["cx"], sk["cy"]); time.sleep(7); continue
        al = find(ns, text_sub="while using the app") or find(ns, text_sub="allow")
        if al and "allow" in al["text"].lower():
            tap(al["cx"], al["cy"]); time.sleep(5); continue
        return ns
    return parse(dump(tag + "end"))

# ---------- 建号 ----------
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
        break

ns = parse(dump("signup"))
ed = find(ns, rid_sub="signup_login_phone_number_area")
if ed:
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    typ(PHONE); time.sleep(2)
    ns = parse(dump("filled"))
cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont:
    tap(cont["cx"], cont["cy"]); time.sleep(9)
ns = parse(dump("confirm"))
ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
if ok:
    tap(ok["cx"], ok["cy"])

for i in range(15):
    time.sleep(10)
    ns = parse(dump(f"poll{i}"))
    act = find(ns, text_sub="activate now")
    if act:
        tap(act["cx"], act["cy"]); time.sleep(16)
        break
    if find(ns, text_sub="failed to send"):
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb:
            tap(okb["cx"], okb["cy"])
        continue

ns = parse(dump("after_act"))
det = find(ns, text_sub="continue")
if det:
    tap(det["cx"], det["cy"]); time.sleep(12)
    ns = parse(dump("after_details"))
ets = [x for x in ns if x["cls"] == "EditText"]
if ets:
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ("Jordan"); time.sleep(1)
    b = find(ns, text_sub="continue") or find(ns, text_sub="done")
    if b:
        tap(b["cx"], b["cy"]); time.sleep(12)

clear_perm(5, "perm")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(16)
clear_perm(3, "perm2")
say("=== 账号已建，开始找免费号 ===")

# ---------- 逐个拉免费号相关 Activity ----------
CANDS = [
    "FreeNumberIntroduceActivity",
    "FreeNumberExtendPeriodActivity",
]
for c in CANDS:
    say(f"--- am start {c} ---")
    out = sh(["shell", f"am start -n {PKG}/.activity.{c}"], 30)
    say("  " + out.strip().replace("\n", " ")[:160])
    time.sleep(11)
    ns = show("fn_" + c[:18])

    t = " ".join([x["text"] for x in ns if x["text"]])
    low = t.lower()

    # 找任何"领取/免费/获取"按钮
    for kw in ("get free", "free number", "get it", "claim", "obtain", "get now",
               "try it", "activate", "confirm", "continue", "ok", "got it"):
        b = find(ns, text_sub=kw)
        if b:
            say(f"  ★点击 '{b['text'][:26]}' ({b['cx']},{b['cy']}) rid={b['rid'][-26:]}")
            tap(b["cx"], b["cy"]); time.sleep(15)
            ns = show("fn_after_" + kw.replace(" ", "_")[:12])
            t2 = " ".join([x["text"] for x in ns if x["text"]])
            say(f"  ★结果: {t2[:280]}")
            break

# ---------- 主界面 Number tab 再走一遍（正规入口） ----------
say("=== 走 Number tab 正规入口 ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(14)
ns = parse(dump("main"))
say("  主界面: " + " | ".join([x["text"] for x in ns if x["text"]])[:250])
nl = find(ns, rid_sub="FindLayout")
if nl:
    tap(nl["cx"], nl["cy"]); time.sleep(11)
    ns = parse(dump("numtab"))
    say("  Number tab: " + " | ".join([x["text"] for x in ns if x["text"]])[:280])
    for n in ns:
        if n["clk"]:
            say(f"    clickable ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-30:]}")
    # 找 "Get Your First Phone Number" 那片区域 / free 字样
    fnode = find(ns, text_sub="free")
    if fnode:
        say(f"  ★发现 free 字样 '{fnode['text'][:40]}' ({fnode['cx']},{fnode['cy']})")

# ---------- 记日志里的免费号线索 ----------
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  --- 免费号相关日志 ---")
for l in f2.splitlines():
    if any(k in l for k in ("FreeNumber", "freeNumber", "GET_FREE", "getFreeNumber")):
        say("    " + l[:210])
LOG.close()