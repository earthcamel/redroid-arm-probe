#!/usr/bin/env python3
# drive36.py — 专测广告收益：点 Yes → 等播完 → 关广告 → 看余额变化，重复 5 次测上限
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

def shot(n):
    sh(["shell", f"screencap -p /sdcard/{n}.png"], 30)
    sh(["pull", f"/sdcard/{n}.png", os.path.join(SHOTS, f"{n}.png")], 30)

def bal_of(ns):
    for n in ns:
        t = n["text"].strip()
        if re.fullmatch(r"[\d,]+\.\d\d", t):
            return t
        if "credits" in t.lower() and re.search(r"\d", t):
            return t
    return None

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
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(12)
ns = parse(dump("more"))
say(f"=== 起始余额: {bal_of(ns)} ===")
gfc = find(ns, text_sub="get free credits")
if gfc:
    tap(gfc["cx"], gfc["cy"]); time.sleep(12)

# ---------- 广告循环 5 次 ----------
say("=== ★广告收益循环 ===")
results = []
for attempt in range(5):
    ns = parse(dump(f"ad{attempt}"))
    bal_before = bal_of(ns)
    vid = find(ns, rid_sub="get_credits_video") or find(ns, text_sub="watch video")
    if not vid:
        say(f"[{attempt}] 无广告入口（余额 {bal_before}）→ 停")
        break
    say(f"[{attempt}] 余额 {bal_before}，点广告")
    tap(vid["cx"], vid["cy"]); time.sleep(6)

    # WiFi 提示 → Yes
    ns2 = parse(dump(f"wifi{attempt}"))
    txt2 = " ".join([x["text"] for x in ns2 if x["text"]])
    if "data plan" in txt2.lower() or "wifi" in txt2.lower():
        yes = find(ns2, text_sub="yes")
        if yes:
            say(f"   WiFi 提示 → 点 Yes ({yes['cx']},{yes['cy']})")
            tap(yes["cx"], yes["cy"])
            time.sleep(8)

    # 等广告播完
    done = False
    for w in range(12):
        time.sleep(10)
        ns3 = parse(dump(f"adw{attempt}_{w}"))
        t3 = " ".join([x["text"] for x in ns3 if x["text"]])
        if w == 0:
            shot(f"adplay_{attempt}_0")
        say(f"   +{(w+1)*10}s: {t3[:110]}")
        # 广告结束的迹象
        if any(k in t3.lower() for k in ("credits", "earned", "congrat", "you got", "reward")):
            shot(f"adplay_{attempt}_done")
            say(f"   >>> 广告完成迹象: {t3[:160]}")
            done = True
            # 点掉可能的 OK/Collect
            for kw in ("ok", "collect", "claim", "done", "close", "got it"):
                b = find(ns3, text_sub=kw)
                if b:
                    tap(b["cx"], b["cy"]); time.sleep(5)
                    break
            break
        # 广告页有 skip/关闭
        sk2 = find(ns3, text_sub="skip")
        if sk2:
            say(f"   +{(w+1)*10}s: 点 skip")
            tap(sk2["cx"], sk2["cy"]); time.sleep(4)
    if not done:
        say("   未捕捉到完成迹象（可能广告没填充/网络）")
        shot(f"adplay_{attempt}_end")

    # 回 Get Free Credits 看余额
    time.sleep(6)
    ns4 = parse(dump(f"after{attempt}"))
    back = find(ns4, rid_sub="get_credits_back")
    if back:
        tap(back["cx"], back["cy"]); time.sleep(8)
        ns5 = parse(dump(f"m{attempt}"))
        bal_after = bal_of(ns5)
        say(f"   → 余额 {bal_after}")
        results.append((attempt, bal_before, bal_after))
        g2 = find(ns5, text_sub="get free credits")
        if g2:
            tap(g2["cx"], g2["cy"]); time.sleep(12)
    else:
        # 可能还在广告页
        ns5 = parse(dump(f"m{attempt}b"))
        t5 = " ".join([x["text"] for x in ns5 if x["text"]])
        say(f"   → 当前页: {t5[:150]}")
        results.append((attempt, bal_before, bal_of(ns5)))

say("=== 广告收益汇总 ===")
for a, b, c in results:
    say(f"  第{a+1}次: {b} → {c}")

# ---------- 完整日志 ----------
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  --- 广告/奖励相关日志 ---")
for l in f2.splitlines():
    if any(k in l for k in ("NewAdReward", "AdConfig", "reward", "Reward", "Ad failed", "No fill", "no fill")):
        say("    " + l[:200])
LOG.close()