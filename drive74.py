#!/usr/bin/env python3
# drive74.py — ★新号源：quackr 775 两个空号（Waiting=待接收，非死号）
#   流程：Sign Up → 填号 → Continue → 判定 → 发码 → 轮询 repo code.txt → 填码 → 看是否注册成功
#   判据纪律：所有判定取自"当前目标页面"的文本，且先断言确实在该页面
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "me.dingtone.app.im"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

CANDS = [p.strip() for p in os.environ.get("PHONELIST", "7759865200,7759802006").split(",") if p.strip()]
CODE_URL = "https://raw.githubusercontent.com/earthcamel/redroid-arm-probe/main/code.txt"
WAIT_S = int(os.environ.get("WAIT_S", "200"))

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def sh(a, t=45):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def hx(cmd, t=60):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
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

def page_blob(tag):
    ns = parse(dump(tag))
    blob = " ".join([(x["text"] or x["desc"]) for x in ns if (x["text"] or x["desc"])])
    return ns, blob

def resumed():
    """断言当前前台 Activity（判据必须来自目标页面，先确认自己在哪）"""
    o = sh(["shell", "dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity'"], 30)
    return o.strip()[:160]

# ---------- 1. 冷启动到 Sign Up ----------
say("=== 1. 冷启动 Dingtone → Sign Up ===")
blob = ""
ns = []
sh(["shell", f"pm clear {PKG}"], 40)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(17)

for rnd in range(3):
    ns, blob = page_blob(f"pv{rnd}")
    low = blob.lower()
    if not ("privacy" in low and "agree" in low):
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
    ns, blob = page_blob(f"w{rnd}")
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns, blob = page_blob(f"w{rnd}b")
    if "sign up" in blob.lower():
        break
say("  前台: " + resumed())
say("  页面: " + blob[:200])

# ---------- 2. 逐个号试 ----------
result = {}
for idx, phone in enumerate(CANDS):
    say(f"\n=== 2.{idx+1} 试 +1 {phone[:3]}-{phone[3:6]}-{phone[6:]} ===")
    ns, blob = page_blob(f"s{idx}")
    ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
        time.sleep(7)
        ns, blob = page_blob(f"s{idx}b")
        sk = find(ns, rid_sub="btn_skip")
        if sk:
            tap(sk["cx"], sk["cy"]); time.sleep(6)
            ns, blob = page_blob(f"s{idx}c")
        ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        say("  不在 Sign Up 页（判据：找不到 signup_login_phone_number_area），跳过")
        result[phone] = "no_signup_page"
        continue

    tap(ed["cx"], ed["cy"]); time.sleep(1)
    for _ in range(12):
        sh(["shell", "input keyevent 67"], 8)
    typ(phone); time.sleep(1.5)
    ns, blob = page_blob(f"f{idx}")
    say(f"  填后页面含 {phone[-4:]}: {phone[-4:] in blob.replace(' ','')}")
    cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
    if cont:
        tap(cont["cx"], cont["cy"])
    time.sleep(9)
    ns, blob = page_blob(f"r{idx}")
    low = blob.lower()
    say("  结果页: " + blob[:220])

    if "can not be verified" in low or "cannot be verified" in low:
        result[phone] = "blacklisted"
        say("  ✗ 判定：被拉黑（can not be verified）")
        continue
    if not ("verification" in low or "correct number" in low or "verify" in low):
        result[phone] = "not_accepted"
        say("  ✗ 判定：未接受（页面无验证提示）")
        continue

    # 接受 → 点 OK 发码
    result[phone] = "accepted"
    say("  ★ 判定：接受！点 OK 发码")
    ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
    if ok:
        tap(ok["cx"], ok["cy"]); time.sleep(6)
    ns, blob = page_blob(f"after_ok{idx}")
    say("  发码后页面: " + blob[:220])
    say("  前台: " + resumed())

    # 轮询 code.txt
    say(f"  轮询 code.txt（最多 {WAIT_S}s）…")
    code = None
    t0 = time.time()
    while time.time() - t0 < WAIT_S:
        raw = hx(f"curl -s --max-time 20 '{CODE_URL}?t=$(date +%s)'", 40)
        m = re.search(r"CODE=(\d{4,8})", raw)
        if m:
            code = m.group(1)
            say(f"  ★ 拿到码 {code}（{int(time.time()-t0)}s）")
            break
        el = int(time.time() - t0)
        if el % 30 < 6:
            say(f"    [{el}s] 尚无码")
        time.sleep(6)

    if not code:
        say("  ✗ 超时无码 ⇒ 该号可能收不到 Dingtone 短信")
        continue

    # 填码：先试 input text，再试自绘键盘
    ns, blob = page_blob(f"code{idx}")
    ets = [n for n in ns if n["cls"] == "EditText"]
    filled = False
    if ets:
        tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
        typ(code); filled = True
        say("  填码方式：EditText + input text")
    if not filled:
        # 自绘键盘：逐个点数字键
        keys = {n["text"]: n for n in ns if len(n["text"]) == 1 and n["text"].isdigit()}
        say(f"  自绘键盘可点数字 {sorted(keys)}")
        for ch in code:
            if ch in keys:
                tap(keys[ch]["cx"], keys[ch]["cy"]); time.sleep(0.7)
        filled = bool(keys)

    time.sleep(3)
    ns, blob = page_blob(f"filled{idx}")
    cont2 = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue") \
        or find(ns, rid_sub="btn_verify") or find(ns, text_sub="verify")
    if cont2:
        tap(cont2["cx"], cont2["cy"]); time.sleep(10)
    ns, blob = page_blob(f"final{idx}")
    say("  提交后页面: " + blob[:260])
    say("  前台: " + resumed())

    low = blob.lower()
    if "wrong" in low or "invalid" in low or "incorrect" in low:
        result[phone] = "wrong_code"
        say("  ✗ 码被拒（wrong/invalid）")
    elif "send message" in low or "messages" in low or "contacts" in low or "settings" in low:
        result[phone] = "REGISTERED"
        say("  ★★ 判定：注册成功（已进主界面）")
        break
    else:
        result[phone] = "code_submitted_unknown"
        say("  ? 已提交码，结果未明（页面文本见上）")

say("\n=== 汇总 ===")
for k, v in result.items():
    say(f"  +1 {k[:3]}-{k[3:6]}-{k[6:]}  →  {v}")
say("\n=== 收工 ===")
LOG.close()