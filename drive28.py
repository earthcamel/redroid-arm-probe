#!/usr/bin/env python3
# drive28.py — 修正：建号后先清 Permission Request，再点 more_private_phone_new_add 进选号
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
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    if full:
        for n in ns:
            if n["clk"] or n["cls"] in ("EditText", "Button"):
                say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-30:]}")
    return ns

def clear_perm(rounds=4, tag="perm"):
    """反复清 Permission Request / 系统权限弹窗"""
    for i in range(rounds):
        ns = parse(dump(f"{tag}{i}"))
        txt = " ".join([x["text"] for x in ns if x["text"]])
        low = txt.lower()
        done = False
        # Dingtone 自家权限页
        sk = find(ns, rid_sub="btn_skip")
        if sk and ("permission" in low or "phone access" in low):
            say(f"    [{tag}{i}] Skip ({sk['cx']},{sk['cy']})")
            tap(sk["cx"], sk["cy"]); time.sleep(7); done = True
        # 系统权限弹窗
        if not done:
            al = find(ns, text_sub="while using the app") or find(ns, text_sub="allow") or find(ns, text_sub="don't allow")
            if al and "allow" in al["text"].lower():
                say(f"    [{tag}{i}] 系统权限 '{al['text'][:16]}'")
                tap(al["cx"], al["cy"]); time.sleep(5); done = True
        if not done:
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
        say(f"  Activate Now ({act['cx']},{act['cy']})")
        tap(act["cx"], act["cy"]); time.sleep(16)
        break
    if find(ns, text_sub="failed to send"):
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb:
            tap(okb["cx"], okb["cy"])
        continue

ns = show("after_act")
det = find(ns, text_sub="continue")
if det:
    tap(det["cx"], det["cy"]); time.sleep(12)
    ns = show("after_details")
ets = [x for x in ns if x["cls"] == "EditText"]
if ets and "details" in " ".join([x["text"] for x in ns]).lower():
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ("Jordan"); time.sleep(1)
    b = find(ns, text_sub="continue") or find(ns, text_sub="done")
    if b:
        tap(b["cx"], b["cy"]); time.sleep(12)
        ns = show("after_name")

# ---------- 关键修正：清权限 ----------
say("=== 清 Permission Request ===")
ns = clear_perm(5, "perm")
say("  perm 清完: " + " | ".join([x["text"] for x in ns if x["text"]])[:200])

# ---------- 进主界面 → Number ----------
say("=== 进 MainDingtone ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(16)
ns = clear_perm(3, "perm2")
ns = show("main")
num = find(ns, rid_sub="FindLayout")
if num:
    tap(num["cx"], num["cy"]); time.sleep(10)
ns = show("number_page")

# 点 Get Your First Phone Number
first = find(ns, rid_sub="more_private_phone_new_add") or find(ns, text_sub="first phone")
if first:
    say(f"  点 Get Your First Phone Number ({first['cx']},{first['cy']})")
    tap(first["cx"], first["cy"]); time.sleep(18)
    ns = show("pick_page", full=True)
else:
    say("  !! 未找到入口")

# ---------- 选号页操作 ----------
say("=== 选号页 ===")
for rnd in range(2):
    ets2 = [x for x in ns if x["cls"] == "EditText"]
    say(f"  EditText {len(ets2)}")
    if ets2:
        tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1)
        typ("212"); time.sleep(2)
        ns2 = parse(dump("typed"))
        sbtn = find(ns2, rid_sub="private_choose_search_btn") or find(ns2, text_sub="search")
        if sbtn:
            say(f"  点 Search ({sbtn['cx']},{sbtn['cy']})")
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(22)
            ns = show("result", full=True)
            break
    else:
        # 可能是国家选择页
        us = find(ns, text_sub="united states")
        if us:
            say("  点 United States")
            tap(us["cx"], us["cy"]); time.sleep(15)
            ns = show("us_page", full=True)
            ets3 = [x for x in ns if x["cls"] == "EditText"]
            if ets3:
                tap(ets3[0]["cx"], ets3[0]["cy"]); time.sleep(1)
                typ("212"); time.sleep(2)
                ns2 = parse(dump("typed2"))
                sbtn = find(ns2, rid_sub="private_choose_search_btn") or find(ns2, text_sub="search")
                if sbtn:
                    tap(sbtn["cx"], sbtn["cy"]); time.sleep(22)
                    ns = show("result", full=True)
                    break
        else:
            say("  页面节点:")
            for n in ns:
                if n["clk"] or n["cls"] == "EditText":
                    say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-30:]}")
            break

# ---------- 凭据 + 判定 ----------
say("=== 判定 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  private_phone: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from private_phone'"], 25)[:300])
say("  local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:300])
LOG.close()