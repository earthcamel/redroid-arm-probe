#!/usr/bin/env python3
# drive29.py — 修正入口：点 cl_international_media_number(360,366) → 国家/区号 → 搜号 → 出号列表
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
                        clk=n.get("clickable") == "true", b=(x1, y1, x2, y2),
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def typ(s):
    sh(["shell", f"input text {s}"], 25)

def find(ns, rid_sub=None, text_sub=None, cls=None, clickable=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]:
            continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower():
            continue
        if cls and n["cls"] != cls:
            continue
        if clickable is not None and n["clk"] != clickable:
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
                say(f"    {n['cls']:<10} clk={int(n['clk'])} ({n['cx']},{n['cy']}) t='{n['text'][:24]}' rid={n['rid'][-30:]}")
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

# ---------- 建号（复用已验证流程） ----------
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
    ns = parse(dump("after_details"))
ets = [x for x in ns if x["cls"] == "EditText"]
if ets:
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ("Jordan"); time.sleep(1)
    b = find(ns, text_sub="continue") or find(ns, text_sub="done")
    if b:
        tap(b["cx"], b["cy"]); time.sleep(12)

ns = clear_perm(5, "perm")
say("=== 到 Number 页 ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(16)
ns = clear_perm(3, "perm2")
num = find(ns, rid_sub="FindLayout")
if num:
    tap(num["cx"], num["cy"]); time.sleep(10)
ns = show("number_page")

# ---------- 关键修正：点国际号那行 ViewGroup ----------
say("=== 点选号入口 ===")
target = find(ns, rid_sub="cl_international_media_number")
if not target:
    target = find(ns, rid_sub="iv_add_phone_number")
if target:
    say(f"  点 ({target['cx']},{target['cy']}) rid={target['rid'][-30:]}")
    tap(target["cx"], target["cy"])
else:
    say("  兜底点 (360,366)")
    tap(360, 366)
time.sleep(16)
ns = show("entry_page", full=True)

# ---------- 后续自适应：国家 → 区号 → 搜索 ----------
say("=== 选号流程 ===")
for step in range(4):
    ets2 = [x for x in ns if x["cls"] == "EditText"]
    txt = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if ets2:
        say(f"  [{step}] 有输入框 {len(ets2)}，填 212 搜号")
        tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1)
        typ("212"); time.sleep(2)
        ns2 = parse(dump(f"typed{step}"))
        sbtn = find(ns2, rid_sub="private_choose_search_btn") or find(ns2, text_sub="search")
        if sbtn:
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(22)
            ns = show("result", full=True)
        else:
            ns = show("nolbtn", full=True)
        break
    us = find(ns, text_sub="united states")
    if us:
        say(f"  [{step}] 选 United States")
        tap(us["cx"], us["cy"]); time.sleep(14)
        ns = show(f"us{step}", full=True)
        continue
    # 可能是区号列表
    a212 = find(ns, text_sub="212")
    if a212:
        say(f"  [{step}] 点 212")
        tap(a212["cx"], a212["cy"]); time.sleep(18)
        ns = show("area212", full=True)
        break
    say(f"  [{step}] 未识别页面: {txt[:150]}")
    for n in ns:
        if n["clk"]:
            say(f"      clk ({n['cx']},{n['cy']}) t='{n['text'][:24]}' rid={n['rid'][-26:]}")
    break

# ---------- 判定 ----------
say("=== 判定 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  private_phone: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from private_phone'"], 25)[:300])
# 抓面积码相关请求
say("  areaCode 请求: ")
for l in f2.splitlines():
    if "RecommendAreaCode" in l or "areaCode" in l.lower():
        say("    " + l[:200])
LOG.close()