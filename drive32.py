#!/usr/bin/env python3
# drive31.py — 最后一击：点 Continue → 拿号 → 验证是否成功（private_phone/界面）
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
AREA = os.environ.get("AREA", "212")

def sh(a, t=30):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump(tag):
    x = ""
    for _attempt in range(4):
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

def show(tag, full=True):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:380])
    if full:
        for n in ns:
            if n["clk"] or n["cls"] in ("EditText", "Button"):
                say(f"    {n['cls']:<10} clk={int(n['clk'])} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-28:]}")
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
ns = clear_perm(3, "perm2")
num = find(ns, rid_sub="FindLayout")
if num:
    tap(num["cx"], num["cy"]); time.sleep(10)
ns = parse(dump("number_page"))
ent = find(ns, rid_sub="cl_international_media_number")
if ent:
    tap(ent["cx"], ent["cy"]); time.sleep(14)
ns = parse(dump("entry"))
us = find(ns, text_sub="united states")
if us:
    tap(us["cx"], us["cy"]); time.sleep(12)
ns = parse(dump("search"))
ed2 = find(ns, rid_sub="private_choose_search_edit") or find(ns, cls="EditText")
if ed2:
    tap(ed2["cx"], ed2["cy"]); time.sleep(1)
    typ(AREA); time.sleep(2)
    ns = parse(dump("typed"))
    sb = find(ns, rid_sub="private_choose_search_btn")
    if sb:
        tap(sb["cx"], sb["cy"])
    else:
        sh(["shell", "input keyevent 66"], 20)
    time.sleep(18)

# Notice
for i in range(3):
    ns = parse(dump(f"notice{i}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    okb = find(ns, rid_sub="btn_ok")
    if okb and ("notice" in txt.lower() or "911" in txt.lower() or "voip" in txt.lower()):
        tap(okb["cx"], okb["cy"]); time.sleep(14)
        continue
    break

ns = show("number_list")

# 点第一个号
cand = None
for n in ns:
    if re.search(r"\(\d{3}\)\s?\d{3}-\d{4}", n["text"]):
        cand = n
        break
if cand:
    say(f"  选号 '{cand['text'][:24]}' ({cand['cx']},{cand['cy']})")
    tap(cand["cx"], cand["cy"]); time.sleep(8)
    ns = parse(dump("picked"))
    # 点 Continue（关键最后一击）
    cb2 = find(ns, rid_sub="private_choose_continue_btn") or find(ns, text_sub="continue")
    if cb2:
        say(f"  点 Continue ({cb2['cx']},{cb2['cy']}) ← 最后一击")
        tap(cb2["cx"], cb2["cy"])
        time.sleep(20)
        ns = show("after_continue")
        # 可能还有确认弹窗（确认号/费用）
        for i in range(3):
            txt = " ".join([x["text"] for x in ns if x["text"]])
            if any(k in txt.lower() for k in ("confirm", "are you sure", "price", "$", "purchase", "buy")):
                say(f"  确认/付款弹窗: {txt[:200]}")
                yb = find(ns, rid_sub="button1") or find(ns, text_sub="ok") or find(ns, text_sub="confirm") or find(ns, text_sub="continue")
                if yb:
                    say(f"    点 '{yb['text'][:16]}'")
                    tap(yb["cx"], yb["cy"]); time.sleep(18)
                    ns = show(f"after_confirm{i}")
                    continue
            break
    else:
        say("  !! 没找到 Continue")
else:
    say("  未识别到号码")

# ---------- 最终判定 ----------
say("=== 最终判定 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  private_phone 表: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from private_phone'"], 25)[:500])
say("  local_user 表: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:500])
say("  requestPrivateNumber 相关:")
for l in f2.splitlines():
    if "PrivateNumber" in l or "privateNumber" in l:
        say("    " + l[:240])
ns = parse(dump("final"))
say("  末页文本: " + " | ".join([x["text"] for x in ns if x["text"]])[:380])
LOG.close()