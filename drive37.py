#!/usr/bin/env python3
# drive37.py — 广告完成后 back 退出 → 回 Get Free Credits 读余额 → 循环 10 次测上限
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
ROUNDS = int(os.environ.get("ROUNDS", "10"))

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
                        pkg=(n.get("package") or ""),
                        clk=n.get("clickable") == "true", cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def typ(s):
    sh(["shell", f"input text {s}"], 25)

def key(code):
    sh(["shell", f"input keyevent {code}"], 20)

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

def bal(ns):
    for n in ns:
        t = n["text"].strip()
        if re.fullmatch(r"[\d,]+\.\d\d", t):
            return float(t.replace(",", ""))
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
b0 = bal(ns)
say(f"=== 起始余额 {b0} ===")
gfc = find(ns, text_sub="get free credits")
if gfc:
    tap(gfc["cx"], gfc["cy"]); time.sleep(12)

# ---------- 广告循环 ----------
say(f"=== ★广告 {ROUNDS} 轮 ===")
series = []
for r in range(ROUNDS):
    ns = parse(dump(f"r{r}"))
    cur = bal(ns)
    vid = find(ns, rid_sub="get_credits_video") or find(ns, text_sub="watch video")
    if not vid:
        t = " ".join([x["text"] for x in ns if x["text"]])
        say(f"[{r}] 无入口（余额 {cur}）页面: {t[:120]}")
        break
    say(f"[{r}] 余额 {cur} → 点广告")
    tap(vid["cx"], vid["cy"]); time.sleep(6)

    # WiFi Yes
    ns2 = parse(dump(f"wifi{r}"))
    if "data plan" in " ".join([x["text"] for x in ns2 if x["text"]]).lower():
        yes = find(ns2, text_sub="yes")
        if yes:
            tap(yes["cx"], yes["cy"]); time.sleep(8)

    # 等 "Reward granted"
    got = False
    for w in range(15):
        time.sleep(10)
        ns3 = parse(dump(f"w{r}_{w}"))
        t3 = " ".join([x["text"] for x in ns3 if x["text"]])
        if not t3:
            continue
        if "reward granted" in t3.lower() or "reward" in t3.lower():
            say(f"   +{(w+1)*10}s: ★{t3[:130]}")
            got = True
            # 关闭广告：先找 X/close，再 back
            closed = False
            for kw in ("close", "×", "x", "skip", "no thanks", "done"):
                b = find(ns3, text_sub=kw)
                if b and b["text"]:
                    tap(b["cx"], b["cy"]); time.sleep(4); closed = True; break
            if not closed:
                key(4); time.sleep(4)
            break
        if w % 3 == 0:
            say(f"   +{(w+1)*10}s: {t3[:110]}")

    # 确保退出广告，回 App
    for _ in range(3):
        ns4 = parse(dump(f"x{r}"))
        pk = set(n["pkg"] for n in ns4 if n["pkg"])
        if any(PKG in p for p in pk) and not any("ad" in p.lower() for p in pk):
            break
        key(4); time.sleep(4)

    # 回 More 读余额
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(8)
    ns5 = parse(dump(f"mm{r}"))
    if not find(ns5, text_sub="get free credits"):
        mv2 = find(ns5, rid_sub="MoreLayout")
        if mv2:
            tap(mv2["cx"], mv2["cy"]); time.sleep(9)
            ns5 = parse(dump(f"mm2{r}"))
    nv = bal(ns5)
    say(f"   → 余额 {nv} (got={got})")
    series.append((r, cur, nv, got))
    g2 = find(ns5, text_sub="get free credits")
    if g2:
        tap(g2["cx"], g2["cy"]); time.sleep(10)

say("=== 汇总 ===")
for r, a, b, g in series:
    say(f"  第{r+1}轮: {a} → {b}  reward={g}")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
for l in f2.splitlines():
    if "NewAdReward" in l or "GetMyBalance" in l:
        say("  " + l[:210])
LOG.close()