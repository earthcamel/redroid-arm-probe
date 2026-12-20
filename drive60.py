#!/usr/bin/env python3
# drive60.py — 补漏：redroid(真ARM)上重验 ①offerwall ②View Plans ③五个没点过的入口
#   背景：技能里 offerwall/View Plans 的"死"结论是 x86 模拟器时代下的，redroid 从未验过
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
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1 + x2)//2, cy=(y1 + y2)//2))
    return out

def tap(x, y): sh(["shell", f"input tap {x} {y}"], 25)
def typ(s): sh(["shell", f"input text {s}"], 25)

def find(ns, rid_sub=None, text_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]: continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower(): continue
        if cls and n["cls"] != cls: continue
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
            if n["rid"] or n["text"]:
                say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:30]}' rid={n['rid'][-34:]}")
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
time.sleep(17)
for rnd in range(3):
    ns = parse(dump(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service"); ag = find(ns, rid_sub="btn_agree")
    if cb: tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag: tap(ag["cx"], ag["cy"])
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
    for _ in range(12):
        sh(["shell", "input keyevent 67"], 8)
    typ(PHONE); time.sleep(2)
    ns = parse(dump("filled"))
cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont: tap(cont["cx"], cont["cy"]); time.sleep(9)
ns = parse(dump("confirm"))
ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
if ok: tap(ok["cx"], ok["cy"])

for i in range(15):
    time.sleep(10)
    ns = parse(dump(f"poll{i}"))
    act = find(ns, text_sub="activate now")
    if act:
        tap(act["cx"], act["cy"]); time.sleep(16)
        break
    if find(ns, text_sub="failed to send"):
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb: tap(okb["cx"], okb["cy"])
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
    if b: tap(b["cx"], b["cy"]); time.sleep(12)

clear_perm(5, "perm")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(16)
clear_perm(3, "perm2")
say("=== 账号已建 ===")

# ---------- ① Get Free Credits 全貌 + ★offerwall ----------
say("=== ① Get Free Credits 面板 ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("main"))
mv = find(ns, rid_sub="MoreLayout")
if mv: tap(mv["cx"], mv["cy"]); time.sleep(11)
ns = show("more")
gfc = find(ns, text_sub="get free credits")
if gfc:
    tap(gfc["cx"], gfc["cy"]); time.sleep(13)
    ns = show("credits")
    # ★点 Complete an Offer（redroid 上从没试过）
    off = find(ns, text_sub="complete an offer") or find(ns, text_sub="offer")
    if off:
        say(f"  ★★ 点 Complete an Offer ({off['cx']},{off['cy']}) —— redroid 首次")
        tap(off["cx"], off["cy"]); time.sleep(18)
        ns = show("offer_after")
        t = " ".join([x["text"] for x in ns if x["text"]])
        say(f"  ★offer 结果: {t[:300]}")
        # 等 offer 列表加载（技能说卡 Please wait…）
        for w in range(8):
            time.sleep(10)
            ns = parse(dump(f"of{w}"))
            t = " ".join([x["text"] for x in ns if x["text"]])
            if t.strip():
                say(f"    +{(w+1)*10}s: {t[:240]}")
            # 找 offer 卡片（金额/App 名）
            cards = [x["text"] for x in ns if re.search(r"\d+\s*(credit|credits)|\+\s*\d+", x["text"], re.I)]
            if cards:
                say(f"    ★★★ 出现 offer 卡片: {cards[:6]}")
                break
    else:
        say("  没找到 Complete an Offer 入口")

    # 面板上还有什么没点过
    say("  === 面板其余入口 ===")
    for kw in ("i'm feeling lucky", "feeling lucky", "daily", "check in", "check-in",
               "invite", "download", "task", "reward"):
        n2 = find(ns, text_sub=kw)
        if n2:
            say(f"    有 '{n2['text'][:26]}' rid={n2['rid'][-30:]}")

# ---------- ② More 页五个没点过的入口 ----------
say("=== ② More 页未探索入口 ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("main2"))
mv2 = find(ns, rid_sub="MoreLayout")
if mv2: tap(mv2["cx"], mv2["cy"]); time.sleep(11)
ns = show("more2")

for kw in ("dingtone code", "get rewards", "membership", "feeling lucky", "free"):
    b = find(ns, text_sub=kw)
    if not b:
        say(f"  没找到 '{kw}'")
        continue
    say(f"  --- 点 '{b['text'][:26]}' ---")
    tap(b["cx"], b["cy"]); time.sleep(13)
    ns2 = show(f"in_{kw.replace(' ','_')[:12]}")
    t = " ".join([x["text"] for x in ns2 if x["text"]])
    say(f"  结果: {t[:280]}")
    # 若有输入框（优惠码）
    ets = [x for x in ns2 if x["cls"] == "EditText"]
    if ets:
        say(f"    ★有输入框 {len(ets)} 个（可能是优惠码）")
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(10)
    ns = parse(dump("bk"))
    mvb = find(ns, rid_sub="MoreLayout")
    if mvb: tap(mvb["cx"], mvb["cy"]); time.sleep(10)
    ns = parse(dump("more3"))

# ---------- ③ Number tab → 选号 → View Plans（redroid 上重验是否 CLOSE）----------
say("=== ③ View Plans 在 redroid 上重验 ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("m3"))
nl = find(ns, rid_sub="FindLayout")
if nl: tap(nl["cx"], nl["cy"]); time.sleep(11)
ns = parse(dump("numtab"))
say("  Number tab: " + " | ".join([x["text"] for x in ns if x["text"]])[:250])
cm = find(ns, rid_sub="cl_international_media_number")
if cm:
    tap(cm["cx"], cm["cy"]); time.sleep(11)
    ns = parse(dump("addnum"))
    say("  Add Number: " + " | ".join([x["text"] for x in ns if x["text"]])[:220])
    # 选 United States
    us = find(ns, text_sub="united states")
    if us: tap(us["cx"], us["cy"]); time.sleep(10)
    ns = parse(dump("search"))
    say("  搜索页: " + " | ".join([x["text"] for x in ns if x["text"]])[:220])
    se = find(ns, rid_sub="private_choose_search_edit") or find(ns, cls="EditText")
    if se:
        tap(se["cx"], se["cy"]); time.sleep(1)
        for _ in range(10):
            sh(["shell", "input keyevent 67"], 8)
        typ("212"); time.sleep(2)
        sb = find(ns, rid_sub="private_choose_search_btn") or find(ns, text_sub="search")
        if sb: tap(sb["cx"], sb["cy"]); time.sleep(13)
    ns = parse(dump("result"))
    say("  结果: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    # 弹窗 OK
    nb = find(ns, rid_sub="btn_ok") or find(ns, text_sub="ok")
    if nb:
        tap(nb["cx"], nb["cy"]); time.sleep(9)
        ns = parse(dump("result2"))
        say("  关弹窗后: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    # 点第一个号
    ph = None
    for n in ns:
        if re.search(r"\(\d{3}\)\s*\d{3}-\d{4}", n["text"]):
            ph = n; break
    if ph:
        say(f"  点号 '{ph['text'][:26]}'")
        tap(ph["cx"], ph["cy"]); time.sleep(12)
        ns = parse(dump("numsheet"))
        say("  号详情: " + " | ".join([x["text"] for x in ns if x["text"]])[:320])
        vp = find(ns, text_sub="view plans") or find(ns, text_sub="get access") or find(ns, rid_sub="btn_start_pay")
        if vp:
            say(f"  ★点 '{vp['text'][:22]}' → 看是否 CLOSE（模拟器上会）")
            tap(vp["cx"], vp["cy"]); time.sleep(20)
            ns = parse(dump("after_vp"))
            pk = sh(["shell", "dumpsys activity activities | grep -E 'mResumedActivity|ResumedActivity'"], 25)
            say(f"  ★当前 Activity: {pk.strip()[-160:]}")
            t = " ".join([x["text"] for x in ns if x["text"]])
            say(f"  ★页面: {t[:300]}")
            shot = "vp"
            sh(["shell", f"screencap -p /sdcard/{shot}.png"], 30)
            sh(["pull", f"/sdcard/{shot}.png", os.path.join(SHOTS, f"{shot}.png")], 30)

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
LOG.close()