#!/usr/bin/env python3
# drive63.py — 改「真」SP 文件：/data/data/<pkg>/shared_prefs/me.dingtone.app.im_preferences.xml
#   drive62 已确诊：local_info.xml / sp_ad_buy_phone_number.xml 都不存在，
#   真正的主 SP 是 <包名>_preferences.xml。本轮：读出全部键 → 置三个 key → 重启看免费号入口
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
BASE = f"/data/data/{PKG}/shared_prefs"
MAIN_SP = f"{BASE}/{PKG}_preferences.xml"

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

# ---------- 读真 SP ----------
say("=== 真 SP 文件诊断 ===")
say(f"  目标: {MAIN_SP}")
say("  存在? " + ("YES" if "No such" not in sh(["shell", f"ls {MAIN_SP}"], 15) else "NO"))
body = sh(["shell", f"cat {MAIN_SP}"], 25)
say(f"  字节数: {len(body)}  行数: {len(body.splitlines())}")
open(os.path.join(SHOTS, "sp_before.xml"), "w").write(body)

say("  --- 关键 key ---")
for k in ("queryed_free_chance", "freeChanceForUSUsed", "PrivatePhoneFreeChanceKey",
          "freeNumberTimes", "buyUIType"):
    hit = [l.strip() for l in body.splitlines() if k in l]
    say(f"    {k:<26} " + (("✅ " + hit[0][:110]) if hit else "✗ 无"))

keys = re.findall(r'<(?:int|boolean|long|string) name="([^"]+)"', body)
say(f"  --- 全部键 {len(keys)} 个（前 50）---")
say("    " + ", ".join(keys[:50]))

# ---------- 改真 SP ----------
say("=== 改真 SP ===")
sh(["shell", f"am force-stop {PKG}"], 20)
time.sleep(3)

cur = sh(["shell", f"cat {MAIN_SP}"], 25)
if len(cur) < 20 or "</map>" not in cur:
    say(f"  ✗ SP 读不出或无 </map>（len={len(cur)}），跳过")
else:
    def upsert_int(xml, key, val):
        if re.search(r'<int name="' + key + r'" value="[^"]*"', xml):
            return re.sub(r'<int name="' + key + r'" value="[^"]*"',
                          '<int name="' + key + '" value="' + val + '"', xml)
        return xml.replace("</map>", '    <int name="' + key + '" value="' + val + '" />\n</map>')

    def upsert_bool(xml, key, val):
        if re.search(r'<boolean name="' + key + r'" value="[^"]*"', xml):
            return re.sub(r'<boolean name="' + key + r'" value="[^"]*"',
                          '<boolean name="' + key + '" value="' + val + '"', xml)
        return xml.replace("</map>", '    <boolean name="' + key + '" value="' + val + '" />\n</map>')

    newx = cur
    newx = upsert_int(newx, "queryed_free_chance", "1")
    newx = upsert_int(newx, "PrivatePhoneFreeChanceKey", "1")
    newx = upsert_bool(newx, "freeChanceForUSUsed", "false")
    say(f"  改前 {len(cur)} → 改后 {len(newx)}")

    # 用 base64 传，彻底避开引号/换行地狱
    import base64
    b64 = base64.b64encode(newx.encode()).decode()
    sh(["shell", f"echo -n '{b64}' > /data/local/tmp/sp.b64"], 25)
    r = sh(["shell", "base64 -d /data/local/tmp/sp.b64 > /data/local/tmp/sp.xml && echo DECODED"], 25)
    say("  decode: " + r.strip()[:60])
    sh(["shell", f"cp /data/local/tmp/sp.xml {MAIN_SP}"], 20)
    owner = sh(["shell", f"stat -c %u:%g {BASE}"], 15).strip()
    sh(["shell", f"chown {owner} {MAIN_SP}"], 20)
    sh(["shell", f"chmod 660 {MAIN_SP}"], 15)
    chk = sh(["shell", f"cat {MAIN_SP}"], 25)
    say(f"  写入后字节: {len(chk)}")
    open(os.path.join(SHOTS, "sp_after.xml"), "w").write(chk)
    for k in ("queryed_free_chance", "PrivatePhoneFreeChanceKey", "freeChanceForUSUsed"):
        hit = [l.strip() for l in chk.splitlines() if k in l]
        say(f"    {k:<26} " + (("✅ " + hit[0][:100]) if hit else "✗ 写入失败"))

# ---------- 重启看入口 ----------
say("=== 重启 App 看免费号入口 ===")
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(18)
clear_perm(3, "perm3")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(15)
clear_perm(3, "perm4")

say("  --- SP 复查（App 重启后是否被覆盖）---")
sp_after = sh(["shell", f"cat {MAIN_SP}"], 25)
say(f"    重启后字节: {len(sp_after)}")
for k in ("queryed_free_chance", "PrivatePhoneFreeChanceKey", "freeChanceForUSUsed"):
    hit = [l.strip() for l in sp_after.splitlines() if k in l]
    say(f"    {k:<26} " + (("✅ " + hit[0][:90]) if hit else "❌ 被覆盖/丢失"))

ns = parse(dump("m"))
nl = find(ns, rid_sub="FindLayout")
if nl: tap(nl["cx"], nl["cy"]); time.sleep(11)
ns = show("numtab")
t = " ".join([x["text"] for x in ns if x["text"]])
say(f"  ★Number tab: {t[:300]}")
if "free" in t.lower():
    say("  ★★★ Number tab 出现 free 字样！")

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
    # Random Number 比搜索更快出号
    rnd = find(ns, text_sub="random number") or find(ns, text_sub="nearby area code")
    if rnd:
        say(f"  点 '{rnd['text'][:20]}'")
        tap(rnd["cx"], rnd["cy"]); time.sleep(14)
        ns = show("rnd")
        ok2 = find(ns, rid_sub="btn_ok") or find(ns, text_sub="ok")
        if ok2: tap(ok2["cx"], ok2["cy"]); time.sleep(10)
        ns = parse(dump("rnd2"))
        t3 = " ".join([x["text"] for x in ns if x["text"]])
        say(f"  ★号列表: {t3[:340]}")
        if "free" in t3.lower():
            say("  ★★★ 号列表出现 free！")
        # 点第一个号看详情
        ph = None
        for n in ns:
            if re.search(r"\(\d{3}\)\s*\d{3}-\d{4}", n["text"]):
                ph = n; break
        if ph:
            say(f"  点号 '{ph['text'][:24]}'")
            tap(ph["cx"], ph["cy"]); time.sleep(12)
            ns = show("numsheet")
            vp = find(ns, text_sub="view plans") or find(ns, text_sub="get access")
            if vp:
                say(f"  ★点 '{vp['text'][:20]}'（模拟器上会 CLOSE）")
                tap(vp["cx"], vp["cy"]); time.sleep(20)
                pk = sh(["shell", "dumpsys activity activities | grep -E 'mResumedActivity'"], 25)
                say(f"  ★当前 Activity: {pk.strip()[-140:]}")
                ns = parse(dump("after_vp"))
                say("  ★页面: " + " ".join([x["text"] for x in ns if x["text"]])[:300])

# ---------- ★全量 logcat（不过滤 pid，找 handlePhoneNumberResponse）----------
say("=== ★全量 logcat 找判定日志 ===")
sh(["shell", "logcat -c"], 20)          # 清空，只看这一轮
# 再进一次选号页，触发 handlePhoneNumberResponse
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(10)
ns2 = parse(dump("m2"))
nl2 = find(ns2, rid_sub="FindLayout")
if nl2: tap(nl2["cx"], nl2["cy"]); time.sleep(8)
ns2 = parse(dump("numtab2"))
cm2 = find(ns2, rid_sub="cl_international_media_number")
if cm2:
    tap(cm2["cx"], cm2["cy"]); time.sleep(12)
    us2 = find(parse(dump("addnum2")), text_sub="united states")
    if us2: tap(us2["cx"], us2["cy"]); time.sleep(12)
time.sleep(6)

full = sh(["logcat", "-d"], 90)
open(os.path.join(SHOTS, "logcat_all.txt"), "w").write(full)
say(f"  全量 logcat {len(full.splitlines())} 行")

say("  --- ★handlePhoneNumberResponse（typeUI / freeChance 真值）---")
hits = [l for l in full.splitlines() if "handlePhoneNumberResponse" in l]
if hits:
    for l in hits[-5:]:
        say("    " + l.strip()[:220])
else:
    say("    ✗ 这行日志没打出来")

say("  --- getPrivatePhoneBuyType ---")
hits2 = [l for l in full.splitlines() if "getPrivatePhoneBuyType" in l]
for l in hits2[-5:]:
    say("    " + l.strip()[:220])
if not hits2:
    say("    ✗ 无")

say("  --- DTSystemContextgetCountryCode ---")
hits3 = [l for l in full.splitlines() if "CountryCode" in l and "DTSystemContext" in l]
for l in hits3[-6:]:
    say("    " + l.strip()[:220])
if not hits3:
    say("    ✗ 无")

say("  --- 其他 freeChance/freeNumber 关键字 ---")
hits4 = [l for l in full.splitlines()
         if any(k in l for k in ("freeChance", "FreeChance", "freeNumber", "FreeNumber",
                                 "canApply", "CanApply", "privatePhoneInfoCanApply"))]
for l in hits4[-12:]:
    say("    " + l.strip()[:200])
if not hits4:
    say("    ✗ 无")

say("=== 收工 ===")
LOG.close()