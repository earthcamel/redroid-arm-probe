#!/usr/bin/env python3
# drive35.py — 测广告能不能播/一次给多少/有无上限 + 导出全部凭据(为账号持久化铺路)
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

def shot(name):
    sh(["shell", f"screencap -p /sdcard/{name}.png"], 30)
    sh(["pull", f"/sdcard/{name}.png", os.path.join(SHOTS, f"{name}.png")], 30)

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:330])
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
say("=== 账号已建 ===")

# ---------- 导出凭据（为账号持久化铺路） ----------
say("=== 凭据导出 ===")
sh(["shell", "mkdir -p /sdcard/creds"], 20)
for f in (f"/data/data/{PKG}/shared_prefs/pref_{PKG}_preferences.xml",
          f"/data/data/{PKG}/databases/Dingtone.db",
          f"/data/data/{PKG}/files"):
    sh(["shell", f"cp -r {f} /sdcard/creds/ 2>/dev/null"], 30)
sh(["shell", "ls -la /sdcard/creds"], 20)
out = sh(["shell", f"cat /data/data/{PKG}/shared_prefs/pref_{PKG}_preferences.xml"], 25)
open(os.path.join(SHOTS, "prefs.xml"), "w").write(out)
keys = [l.strip() for l in out.splitlines() if any(k in l for k in
        ("user", "User", "token", "Token", "deviceId", "DeviceId", "phone", "Phone", "uid", "pwd", "Password"))]
say("  prefs 关键行:")
for l in keys[:30]:
    say("    " + l[:170])
say("  db 路径: " + sh(["shell", f"ls /data/data/{PKG}/databases/"], 20).replace("\n", " ")[:300])

# ---------- 去 Get Free Credits ----------
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(16)
ns = clear_perm(3, "perm2")
tabs = {"More": find(ns, rid_sub="MoreLayout"), "Messages": find(ns, rid_sub="MessagesLayout")}
say(f"  当前页: {' | '.join([x['text'] for x in ns if x['text']])[:150]}")

# 先看 More 页余额，再进 Get Free Credits
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(12)
ns = show("more")
bal0 = [n["text"] for n in ns if "credit" in n["text"].lower() or re.fullmatch(r"[\d,]+\.\d\d", n["text"].strip())]
say(f"  起始余额: {bal0}")

gfc = find(ns, text_sub="get free credits")
if gfc:
    tap(gfc["cx"], gfc["cy"]); time.sleep(14)
ns = show("free_credits")

# ---------- ★测广告：点 Watch Video Ads ----------
say("=== ★测视频广告 ===")
for attempt in range(4):
    ns = parse(dump(f"adpage{attempt}"))
    vid = find(ns, rid_sub="get_credits_video")
    if not vid:
        vid = find(ns, text_sub="watch video")
    if not vid:
        say(f"  [{attempt}] 找不到 Watch Video Ads 入口")
        show(f"noentry{attempt}")
        break
    say(f"  [{attempt}] 点 Watch Video Ads ({vid['cx']},{vid['cy']})")
    sh(["logcat", "-c"], 20)
    tap(vid["cx"], vid["cy"])
    # 等广告加载/播放
    played = False
    for w in range(6):
        time.sleep(10)
        ns2 = parse(dump(f"ad_w{attempt}_{w}"))
        txt = " ".join([x["text"] for x in ns2 if x["text"]])
        if w == 0:
            shot(f"ad_{attempt}_0")
        # 判断是否进了广告页（非本 App 包名 / 出现 skip/close / video）
        say(f"    +{(w+1)*10}s: {txt[:130]}")
        if any(k in txt.lower() for k in ("skip", "close", "download now", "install", "learn more", "advertisement")):
            played = True
            shot(f"ad_{attempt}_playing")
            # 尝试关闭/跳过
            for kw in ("skip", "close", "×", "x"):
                b = find(ns2, text_sub=kw)
                if b:
                    say(f"      点 '{b['text'][:12]}' 关广告")
                    tap(b["cx"], b["cy"]); time.sleep(6)
                    break
            break
    adlog = sh(["logcat", "-d"], 60)
    hits = [l for l in adlog.splitlines() if any(k in l for k in
            ("AdConfig", "reward", "Reward", "adLoad", "Ad failed", "onAdFailedToLoad",
             "No fill", "no fill", "ERROR_CODE", "Adapter", "AppLovin", "UnityAds", "ironSource", "vungle"))]
    say(f"    广告日志 {len(hits)} 行:")
    for l in hits[-12:]:
        say("      " + l[:190])
    # 回看余额
    time.sleep(5)
    ns3 = parse(dump(f"after_ad{attempt}"))
    say("    → " + " | ".join([x["text"] for x in ns3 if x["text"]])[:200])
    bk = find(ns3, rid_sub="get_credits_back")
    if bk:
        tap(bk["cx"], bk["cy"]); time.sleep(8)
        nb = show(f"more_after{attempt}")
        bal = [n["text"] for n in nb if "credit" in n["text"].lower() or re.fullmatch(r"[\d,]+\.\d\d", n["text"].strip())]
        say(f"    余额: {bal}")
        g2 = find(nb, text_sub="get free credits")
        if g2:
            tap(g2["cx"], g2["cy"]); time.sleep(12)

say("=== 完 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
for l in f2.splitlines():
    if "NewAdReward" in l or "GetMyBalance" in l:
        say("  " + l[:220])
LOG.close()