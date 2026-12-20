#!/usr/bin/env python3
# drive61.py — 改本地 SP 骗过"免费号机会"判定：
#   local_info.xml:            queryed_free_chance = 1
#   sp_ad_buy_phone_number.xml: freeChanceForUSUsed = false
#   → 重启 App → 看 Number tab / 选号页是否出现"免费号"入口
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
BASE = f"/data/data/{PKG}/shared_prefs"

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

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:340])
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

# ---------- 看改动前的 SP 原值 ----------
say("=== ★SP 目录诊断 ===")
say("  1) /data/data/<pkg>/ 下有什么:")
say("    " + sh(["shell", f"ls -la /data/data/{PKG}/"], 25).replace("\n", " | ")[:600])
say("  2) shared_prefs 目录:")
sp_ls = sh(["shell", f"ls -la /data/data/{PKG}/shared_prefs/ 2>&1"], 25)
say("    " + sp_ls.replace("\n", " | ")[:800])
say("  3) 全盘找 .xml（限 pkg 目录）:")
say("    " + sh(["shell", f"find /data/data/{PKG} -name '*.xml' 2>/dev/null"], 30).replace("\n", " | ")[:900])
say("  4) 应用数据是不是在 /data/user/0/ :")
say("    " + sh(["shell", f"ls /data/user/0/{PKG}/shared_prefs/ 2>&1"], 25).replace("\n", " | ")[:600])
say("  5) 是否被锁（App 在跑时 uid 目录权限）:")
say("    " + sh(["shell", f"stat -c '%U:%G %a' /data/data/{PKG}/shared_prefs 2>&1"], 20))
say("  6) run-as 能否进（debuggable 才行）:")
say("    " + sh(["shell", f"run-as {PKG} ls shared_prefs 2>&1"], 20).replace("\n", " | ")[:400])

# ---------- 停 App → 改 SP ----------
say("=== 改 SP 骗本地判定 ===")
sh(["shell", f"am force-stop {PKG}"], 20)
time.sleep(3)

# 1) local_info.xml: queryed_free_chance = 1
p1 = f"{BASE}/local_info.xml"
exists1 = "No such" not in sh(["shell", f"ls {p1}"], 15)
if exists1:
    has = sh(["shell", f"grep -c queryed_free_chance {p1}"], 15).strip()
    if has and has != "0":
        sh(["shell", f"sed -i 's|<int name=\"queryed_free_chance\" value=\"[0-9-]*\" />|<int name=\"queryed_free_chance\" value=\"1\" />|g' {p1}"], 20)
    else:
        sh(["shell", f"sed -i 's|</map>|<int name=\"queryed_free_chance\" value=\"1\" /></map>|' {p1}"], 20)
    say("  local_info 改后: " + sh(["shell", f"grep -o 'queryed_free_chance[^/]*' {p1}"], 15).strip()[:120])
else:
    say(f"  {p1} 不存在")

# 2) sp_ad_buy_phone_number.xml: freeChanceForUSUsed = false
p2 = f"{BASE}/sp_ad_buy_phone_number.xml"
exists2 = "No such" not in sh(["shell", f"ls {p2}"], 15)
if exists2:
    sh(["shell", f"sed -i 's|<boolean name=\"freeChanceForUSUsed\" value=\"true\" />|<boolean name=\"freeChanceForUSUsed\" value=\"false\" />|g' {p2}"], 20)
    sh(["shell", f"sed -i 's|</map>|<boolean name=\"freeChanceForUSUsed\" value=\"false\" /></map>|' {p2}"], 20)
    say("  ad_buy 改后: " + sh(["shell", f"grep -o 'freeChanceForUSUsed[^/]*' {p2}"], 15).strip()[:120])
else:
    say(f"  {p2} 不存在，创建")
    sh(["shell", f"mkdir -p {BASE}"], 15)
    sh(["shell", f"printf '<?xml version=\\'1.0\\' encoding=\\'utf-8\\' standalone=\\'yes\\' ?>\\n<map>\\n    <boolean name=\"freeChanceForUSUsed\" value=\"false\" />\\n</map>\\n' > {p2}"], 20)
    sh(["shell", f"chown $(stat -c %u:%g {BASE}) {p2}"], 20)

# 复位权限
sh(["shell", f"chmod 660 {p1} {p2} 2>/dev/null"], 15)

# ---------- 重启 App，看免费号入口 ----------
say("=== 重启 App 看免费号入口 ===")
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(18)
clear_perm(3, "perm3")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(15)
clear_perm(3, "perm4")

ns = parse(dump("m"))
nl = find(ns, rid_sub="FindLayout")
if nl: tap(nl["cx"], nl["cy"]); time.sleep(11)
ns = show("numtab")
t = " ".join([x["text"] for x in ns if x["text"]])
say(f"  ★Number tab: {t[:300]}")
if "free" in t.lower():
    say("  ★★★ Number tab 出现 free 字样！")

# 进选号页看是否出现免费入口
cm = find(ns, rid_sub="cl_international_media_number")
if cm:
    tap(cm["cx"], cm["cy"]); time.sleep(11)
    ns = show("addnum")
    us = find(ns, text_sub="united states")
    if us: tap(us["cx"], us["cy"]); time.sleep(10)
    ns = show("choose")
    t2 = " ".join([x["text"] for x in ns if x["text"]])
    say(f"  ★选号页: {t2[:300]}")
    if "free" in t2.lower():
        say("  ★★★ 选号页出现 free 字样！")
    # 搜号
    se = find(ns, rid_sub="private_choose_search_edit") or find(ns, cls="EditText")
    if se:
        tap(se["cx"], se["cy"]); time.sleep(1)
        for _ in range(10):
            sh(["shell", "input keyevent 67"], 8)
        typ("212"); time.sleep(2)
        sb = find(ns, rid_sub="private_choose_search_btn") or find(ns, text_sub="search")
        if sb: tap(sb["cx"], sb["cy"]); time.sleep(13)
    ns = parse(dump("res"))
    t3 = " ".join([x["text"] for x in ns if x["text"]])
    say(f"  ★搜索结果: {t3[:340]}")
    ok2 = find(ns, rid_sub="btn_ok") or find(ns, text_sub="ok")
    if ok2: tap(ok2["cx"], ok2["cy"]); time.sleep(9)
    ns = parse(dump("res2"))
    t4 = " ".join([x["text"] for x in ns if x["text"]])
    say(f"  ★关弹窗后: {t4[:340]}")
    if "free" in t4.lower():
        say("  ★★★ 号列表出现 free！")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  --- freeChance 相关日志 ---")
for l in f2.splitlines():
    if any(k in l for k in ("freeChance", "FreeChance", "isUSPhoneAndHasFreeChance", "queryFreeChance")):
        say("    " + l[:200])
LOG.close()