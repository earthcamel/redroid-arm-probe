#!/usr/bin/env python3
# drive77.py — ★活跃号 202-763-0673（temp-sms：4秒前还在收 Google 码，SSR可读）
#   补足 drive56 的兜底：填号校验 + 重填 + 隐藏键盘 + Continue 三路点法
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
PKG = "me.dingtone.app.im"
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

CANDS = [p.strip() for p in os.environ.get("PHONELIST", "2027630673").split(",") if p.strip()]
CODE_URL = "https://raw.githubusercontent.com/earthcamel/redroid-arm-probe/main/code.txt"
WAIT_S = int(os.environ.get("WAIT_S", "300"))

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

def page(tag):
    ns = parse(dump(tag))
    blob = " ".join([(x["text"] or x["desc"]) for x in ns if (x["text"] or x["desc"])])
    return ns, blob

def active():
    return sh(["shell", "dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'"], 30).strip()[:140]

def digits_in_page(ns):
    """页面上已填的号码（去掉分隔）"""
    for n in ns:
        t = re.sub(r"\D", "", n["text"])
        if len(t) >= 10:
            return t[-10:]
    return ""

# ---------- 到 Sign Up ----------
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
say("  前台: " + active())
say("  页面: " + blob[:180])

# ---------- 单号深测 ----------
for idx, phone in enumerate(CANDS):
    say(f"\n=== 试 +1 {phone[:3]}-{phone[3:6]}-{phone[6:]} ===")
    ns, blob = page(f"s{idx}")
    ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30); time.sleep(7)
        ns, blob = page(f"s{idx}b")
        sk = find(ns, rid_sub="btn_skip")
        if sk:
            tap(sk["cx"], sk["cy"]); time.sleep(6)
            ns, blob = page(f"s{idx}c")
        ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        say("  ✗ 找不到号码输入框"); continue

    # 填号（校验 + 重填一次）
    for attempt in (1, 2):
        tap(ed["cx"], ed["cy"]); time.sleep(1)
        for _ in range(12):
            sh(["shell", "input keyevent 67"], 8)
        typ(phone); time.sleep(1.5)
        ns, blob = page(f"f{idx}_{attempt}")
        got = digits_in_page(ns)
        say(f"  第{attempt}次填号 → 页面上号码={got or '(空)'} 期望={phone}")
        if got == phone:
            break
    if digits_in_page(ns) != phone:
        say("  ✗ 号码始终没填进去"); continue

    # 收键盘（键盘会遮住 Continue）
    sh(["shell", "input keyevent 4"], 20); time.sleep(2)
    ns, blob = page(f"kb{idx}")

    # Continue 三路点法 + 判定
    jumped = False
    for round_i in range(3):
        cont = (find(ns, rid_sub="signup_login_continue")
                or find(ns, text_sub="continue")
                or find(ns, desc_sub="continue"))
        if not cont:
            say(f"  第{round_i+1}路：找不到 Continue 控件")
            break
        say(f"  第{round_i+1}路：点 Continue ({cont['cx']},{cont['cy']})")
        tap(cont["cx"], cont["cy"])
        time.sleep(6)
        ns, blob = page(f"r{idx}_{round_i}")
        low = blob.lower()
        if ("can not be verified" in low) or ("cannot be verified" in low):
            say("  ✗ 判定：被拉黑 → " + blob[:120]); jumped = True; break
        if ("verification" in low) or ("correct number" in low) or ("verify" in low):
            say("  ★ 判定：接受！→ " + blob[:160]); jumped = True; break
        if "sign up" in low and digits_in_page(ns) == phone:
            say(f"  仍在 Sign Up（未跳转），试 input keyevent 66 回车")
            sh(["shell", "input keyevent 66"], 20); time.sleep(6)
            ns, blob = page(f"r{idx}_{round_i}_ent")
            low = blob.lower()
            if ("verification" in low) or ("correct number" in low):
                say("  ★ 回车后接受！→ " + blob[:160]); jumped = True; break
            if ("can not be verified" in low):
                say("  ✗ 回车后被拉黑"); jumped = True; break
    if not jumped:
        say("  ? 三次都没跳转，页面: " + blob[:200])
        continue

    low = blob.lower()
    if "can not be verified" in low:
        continue

    # 接受 → 点 OK 发码
    ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
    if ok:
        tap(ok["cx"], ok["cy"]); time.sleep(6)
    ns, blob = page(f"ok{idx}")
    say("  发码后: " + blob[:200])
    say("  前台: " + active())

    # 轮询码
    say(f"  轮询 code.txt（{WAIT_S}s）…")
    code = None; t0 = time.time()
    while time.time() - t0 < WAIT_S:
        raw = hx(f"curl -s --max-time 20 '{CODE_URL}?t=$(date +%s)'", 40)
        m = re.search(r"CODE=(\d{4,8})", raw)
        if m:
            code = m.group(1); say(f"  ★ 码 {code}（{int(time.time()-t0)}s）"); break
        if int(time.time() - t0) % 40 < 6:
            say(f"    [{int(time.time()-t0)}s] 等码…")
        time.sleep(6)
    if not code:
        say("  ✗ 超时无码 ⇒ 该号收不到 Dingtone 短信"); continue

    # 填码
    ns, blob = page(f"cd{idx}")
    ets = [n for n in ns if n["cls"] == "EditText"]
    if ets:
        tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1); typ(code)
        say("  填码：EditText")
    else:
        keys = {n["text"]: n for n in ns if len(n["text"]) == 1 and n["text"].isdigit()}
        say(f"  填码：自绘键盘 可用数字={sorted(keys)}")
        for ch in code:
            if ch in keys:
                tap(keys[ch]["cx"], keys[ch]["cy"]); time.sleep(0.7)
    time.sleep(3)
    ns, blob = page(f"cf{idx}")
    c2 = (find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
          or find(ns, rid_sub="btn_verify") or find(ns, text_sub="verify"))
    if c2:
        tap(c2["cx"], c2["cy"]); time.sleep(10)
    ns, blob = page(f"fn{idx}")
    say("  提交后: " + blob[:240])
    say("  前台: " + active())

say("\n=== 收工 ===")
LOG.close()