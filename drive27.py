#!/usr/bin/env python3
# drive27.py — 建号(Activate Now) → 立刻 Get Your First Phone Number → 选号 → 导出凭据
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

def show(tag, full=False):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:340])
    if full:
        for n in ns:
            if n["clk"] or n["cls"] in ("EditText", "Button", "TextView"):
                say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-28:]}")
    return ns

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
say("=== 已提交号，等 Activate Now ===")

for i in range(15):
    time.sleep(10)
    ns = parse(dump(f"poll{i}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    act = find(ns, text_sub="activate now")
    if act:
        say(f"  Activate Now → 点 ({act['cx']},{act['cy']})")
        tap(act["cx"], act["cy"]); time.sleep(16)
        break
    if find(ns, text_sub="failed to send"):
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb:
            tap(okb["cx"], okb["cy"])
        continue

ns = show("after_act")

# Your Details 页 → Continue
det = find(ns, text_sub="continue")
if det and "details" in " ".join([x["text"] for x in ns]).lower():
    say("  Your Details → Continue")
    tap(det["cx"], det["cy"]); time.sleep(14)
    ns = show("after_details")

# 可能还要求填名字
ets = [x for x in ns if x["cls"] == "EditText"]
if ets:
    say(f"  填昵称（{len(ets)} 框）")
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ("Jordan"); time.sleep(1)
    b = find(ns, text_sub="continue") or find(ns, text_sub="done")
    if b:
        tap(b["cx"], b["cy"]); time.sleep(14)
        ns = show("after_name")

# ---------- 主界面 → Number → Get Your First Phone Number ----------
say("=== 进主界面 ===")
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
ns = show("number_page", full=True)

# 点 Get Your First Phone Number
first = find(ns, text_sub="get your first phone number") or find(ns, text_sub="first phone")
if first:
    say(f"  点 Get Your First Phone Number ({first['cx']},{first['cy']})")
    tap(first["cx"], first["cy"]); time.sleep(14)
    ns = show("pick_page", full=True)
else:
    say("  未找到 Get Your First Phone Number；试 International Phone Number")
    intl = find(ns, text_sub="international")
    if intl:
        tap(intl["cx"], intl["cy"]); time.sleep(14)
        ns = show("intl_page", full=True)

# ---------- 选号页：搜索 ----------
say("=== 选号搜索 ===")
ns = parse(dump("pick"))
ets2 = [x for x in ns if x["cls"] == "EditText"]
say(f"  EditText {len(ets2)}")
if ets2:
    tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1)
    typ("212"); time.sleep(2)
    ns = parse(dump("typed"))
    sbtn = find(ns, rid_sub="private_choose_search_btn") or find(ns, text_sub="search")
    if sbtn:
        say(f"  点 Search ({sbtn['cx']},{sbtn['cy']})")
        tap(sbtn["cx"], sbtn["cy"]); time.sleep(20)
        ns = show("result", full=True)
else:
    say("  选号页没有输入框，dump 全节点:")
    for n in ns:
        say(f"    {n['cls']:<11} clk={int(n['clk'])} ({n['cx']},{n['cy']}) t='{n['text'][:28]}' rid={n['rid'][-30:]}")

# ---------- 凭据导出 ----------
say("=== 凭据导出 ===")
for f in ("/data/data/%s/shared_prefs/pref_%s_preferences.xml" % (PKG, PKG),):
    out = sh(["shell", f"cat {f}"], 25)
    open(os.path.join(SHOTS, "prefs.xml"), "w").write(out)
    keep = [l for l in out.splitlines() if any(k in l for k in ("user", "User", "token", "Token", "deviceId", "DeviceId", "phone", "Phone"))]
    say("  " + "\n  ".join(keep[:25]))
say("  db local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:400])
say("  db private_phone: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from private_phone'"], 25)[:300])

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  ErrCode 出现: " + str(sorted(set(re.findall(r'ErrCode[\\\":= ]+(\\d+)', f2)))))
LOG.close()