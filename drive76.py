#!/usr/bin/env python3
# drive76.py — 批量判定：让 Dingtone 逐号表态（不点发码，省时间）
#   输出四分类：blacklisted / unsupported_area / accepted / other
#   判据全部取自当前页面的文本，并且先断言确实在 Sign Up 页
import subprocess, re, time, os, json
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "me.dingtone.app.im"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

CANDS = [p.strip() for p in os.environ.get(
    "PHONELIST",
    "2102237985,2108023513,2108031259,2109131271,2109131272,2109132555,"
    "2109133828,2109133830,2109135060,2109137528,2109137931,2109188024,"
    "2109190565,2109193010,7723168758,7723168978,7723170864,7723171053,"
    "7723171643,7723171980").split(",") if p.strip()]

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def sh(a, t=45):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump(tag):
    x = ""
    for _ in range(3):
        sh(["shell", "uiautomator dump /sdcard/u.xml"], 40)
        x = sh(["shell", "cat /sdcard/u.xml"], 25)
        if "<" in x and "node" in x:
            break
        time.sleep(1.5)
    if "<" in x and "</hierarchy>" not in x:
        x = ""
    if "<" in x and tag:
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
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2,
                        desc=(n.get("content-desc") or "")))
    return out

def tap(x, y): sh(["shell", f"input tap {x} {y}"], 25)
def typ(s): sh(["shell", f"input text {s}"], 25)

def find(ns, rid_sub=None, text_sub=None, desc_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]:
            continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower():
            continue
        if desc_sub is not None and desc_sub.lower() not in n["desc"].lower():
            continue
        if cls and n["cls"] != cls:
            continue
        return n
    return None

def page(tag=""):
    ns = parse(dump(tag))
    blob = " ".join([(x["text"] or x["desc"]) for x in ns if (x["text"] or x["desc"])])
    return ns, blob

def digits(ns):
    for n in ns:
        t = re.sub(r"\D", "", n["text"])
        if len(t) >= 10:
            return t[-10:]
    return ""

def to_signup():
    """确保停在 Sign Up 页（返回 (ns, blob)）"""
    ns, blob = page("chk")
    if find(ns, rid_sub="signup_login_phone_number_area"):
        return ns, blob
    # 关掉可能的 Tips 弹窗
    ok = find(ns, text_sub="ok")
    if ok:
        tap(ok["cx"], ok["cy"]); time.sleep(3)
        ns, blob = page("chk2")
        if find(ns, rid_sub="signup_login_phone_number_area"):
            return ns, blob
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(7)
    ns, blob = page("chk3")
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(6)
        ns, blob = page("chk4")
    return ns, blob

# ---------- 冷启动 ----------
say("=== 1. 冷启动 → Sign Up ===")
ns, blob = [], ""
sh(["shell", f"pm clear {PKG}"], 40)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(17)
for rnd in range(3):
    ns, blob = page(f"pv{rnd}")
    if not ("privacy" in blob.lower() and "agree" in blob.lower()):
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
    ns, blob = page(f"w{rnd}")
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns, blob = page(f"w{rnd}b")
    if "sign up" in blob.lower():
        break
say("  页面: " + blob[:150])

# ---------- 批量判定 ----------
say(f"\n=== 2. 批量判定 {len(CANDS)} 个号（只判定，不发码）===")
res = {}
for idx, phone in enumerate(CANDS):
    ns, blob = to_signup()
    ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        say(f"[{idx+1:2d}] 不在 Sign Up 页，停"); res[phone] = "no_page"; break

    # 填号（校验一次）
    tap(ed["cx"], ed["cy"]); time.sleep(0.8)
    for _ in range(12):
        sh(["shell", "input keyevent 67"], 8)
    typ(phone); time.sleep(1.2)
    ns, blob = page(f"f{idx}")
    if digits(ns) != phone:
        tap(ed["cx"], ed["cy"]); time.sleep(0.6)
        for _ in range(14):
            sh(["shell", "input keyevent 67"], 8)
        typ(phone); time.sleep(1.2)
        ns, blob = page(f"f{idx}b")
    if digits(ns) != phone:
        say(f"[{idx+1:2d}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  填号失败")
        res[phone] = "fill_fail"; continue

    sh(["shell", "input keyevent 4"], 15); time.sleep(1.5)   # 收键盘
    ns, blob = page("")
    cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
    if not cont:
        say(f"[{idx+1:2d}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  找不到 Continue")
        res[phone] = "no_continue"; continue
    tap(cont["cx"], cont["cy"])
    time.sleep(5.5)
    ns, blob = page(f"r{idx}")
    low = blob.lower()

    if "can not be verified" in low or "cannot be verified" in low:
        verdict = "blacklisted"
    elif "not support" in low or "not supported" in low:
        verdict = "unsupported_area"
    elif ("verification" in low) or ("correct number" in low):
        verdict = "ACCEPTED"
    elif "sign up" in low:
        verdict = "stayed_signup"
    else:
        verdict = "other:" + re.sub(r"\s+", " ", blob)[:60]
    res[phone] = verdict
    mark = "★" if verdict == "ACCEPTED" else " "
    say(f"[{idx+1:2d}]{mark} +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  → {verdict}")

    # 清场：有 Tips 就点 OK
    ok = find(ns, text_sub="ok")
    if ok:
        tap(ok["cx"], ok["cy"]); time.sleep(2)

say("\n=== 3. 汇总 ===")
from collections import Counter
cnt = Counter(res.values())
for k, v in cnt.most_common():
    say(f"  {k:20s} {v}")
acc = [p for p, v in res.items() if v == "ACCEPTED"]
say(f"\n★ 被接受 {len(acc)} 个: {acc}")
open("/tmp/accepted.json", "w").write(json.dumps(acc))
say("\n(接受名单已写 /tmp/accepted.json，下一发对它们发码)")

say("\n=== 收工 ===")
LOG.close()