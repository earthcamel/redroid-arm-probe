#!/usr/bin/env python3
# drive20.py — 轮询式把 Sign Up 页等出来（Permission Request 有时序随机），再走邮箱注册
import subprocess, re, time, os, json, urllib.request, ssl
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
ADDR = os.environ.get("MG_ADDR", "priyanair92@euploading.com")
PW = os.environ.get("MG_PW", "Sunrise2024x")
API = "https://api.mail.tm"

def sh(args, t=30):
    try:
        r = subprocess.run(ADB + args, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump_xml(tag):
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

def show(tag):
    ns = parse(dump_xml(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    for n in ns:
        if n["clk"] or n["cls"] in ("EditText", "Button"):
            say(f"    {n['cls']:<11} ({n['cx']},{n['cy']}) t='{n['text'][:30]}' rid={n['rid'][-32:]}")
    return ns

def api(path, data=None, token=None):
    req = urllib.request.Request(API + path, method="POST" if data is not None else "GET")
    req.add_header("accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(data).encode()
    if token:
        req.add_header("Authorization", "Bearer " + token)
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, context=ctx, timeout=30) as r:
        return json.loads(r.read().decode())

def poll_code(tok, rounds=8, gap=12):
    for i in range(rounds):
        try:
            d = api("/messages", token=tok)
            msgs = (d.get("hydra:member") if isinstance(d, dict) else d) or []
            say(f"    [查{i+1}] 收件 {len(msgs)}")
            for m in msgs[:4]:
                det = api("/messages/" + m["id"], token=tok)
                subj = det.get("subject") or ""
                body = (det.get("text") or "") + " " + (det.get("intro") or "")
                say(f"      {subj[:50]} :: {body[:170]}".replace("\n", " "))
                for pat in (r"\b(\d{6})\b", r"\b(\d{5})\b", r"\b(\d{4})\b"):
                    mm = re.search(pat, subj + " " + body)
                    if mm:
                        return mm.group(1)
        except Exception as e:
            say(f"    [查{i+1}] {type(e).__name__}: {str(e)[:80]}")
        time.sleep(gap)
    return None

# ---------- 0. 起 ----------
say("=== 0. pm clear + Splash ===")
sh(["shell", f"pm clear {PKG}"], 40)
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(16)
for rnd in range(3):
    ns = parse(dump_xml(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service")
    ag = find(ns, rid_sub="btn_agree")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(6)

# ---------- 1. 轮询拉 Sign Up 页 ----------
say("=== 1. 轮询拉 WelcomeActivity（最多 8 轮）===")
on_signup = False
for rnd in range(8):
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(8)
    ns = parse(dump_xml(f"w{rnd}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    low = txt.lower()
    say(f"  [w{rnd}] {txt[:170]}")

    # Permission Request → Skip / Agree
    sk = find(ns, rid_sub="btn_skip") or find(ns, text_sub="skip")
    if sk and ("permission" in low or "phone access" in low):
        say(f"    Skip ({sk['cx']},{sk['cy']})")
        tap(sk["cx"], sk["cy"]); time.sleep(9)
        ns = parse(dump_xml(f"w{rnd}b"))
        txt = " ".join([x["text"] for x in ns if x["text"]])
        low = txt.lower()
        say(f"    → {txt[:170]}")

    if "sign up" in low or "signup_login" in " ".join([x["rid"] for x in ns]):
        say("    >>> 到 Sign Up 页")
        on_signup = True
        break

    # 隐私页可能又来
    if "privacy" in low and "agree" in low:
        cb = find(ns, rid_sub="fl_cb_rule_service")
        ag = find(ns, rid_sub="btn_agree")
        if cb:
            tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
        if ag:
            tap(ag["cx"], ag["cy"])
        time.sleep(6)
        continue

    # 权限系统弹窗（Android 原生）
    allow = find(ns, text_sub="allow") or find(ns, text_sub="while using the app")
    if allow:
        say(f"    系统权限 '{allow['text'][:18]}'")
        tap(allow["cx"], allow["cy"]); time.sleep(6)
        continue

say(f"=== 到 Sign Up: {on_signup} ===")
ns = show("signup_now")

# ---------- 2. 点 Email 入口 ----------
if on_signup:
    say("=== 2. 点 Email 入口 ===")
    em = find(ns, rid_sub="signup_login_email_layout") or find(ns, text_sub="email")
    if em:
        say(f"  ({em['cx']},{em['cy']}) rid={em['rid'][-30:]}")
        tap(em["cx"], em["cy"]); time.sleep(9)
    else:
        say("  兜底点 (360,698)")
        tap(360, 698); time.sleep(9)
    ns = show("email_page")

    # ---------- 3. 填邮箱 ----------
    ets = [x for x in ns if x["cls"] == "EditText"]
    say(f"=== 3. EditText {len(ets)} ===")
    if ets:
        e = ets[0]
        say(f"  填 {ADDR} → ({e['cx']},{e['cy']})")
        tap(e["cx"], e["cy"]); time.sleep(1)
        for _ in range(25):
            sh(["shell", "input keyevent 67"], 10)
        typ(ADDR); time.sleep(2)
        ns = show("email_filled")
        for kw in ("continue", "next", "sign up", "send", "verify", "get code"):
            b = find(ns, text_sub=kw)
            if b:
                say(f"  点 '{b['text'][:18]}'")
                tap(b["cx"], b["cy"]); time.sleep(14)
                ns = show("after_continue")
                break

        # ---------- 4. 收码 ----------
        say("=== 4. 收码 ===")
        code = None
        try:
            tok = api("/token", {"address": ADDR, "password": PW}).get("token")
            say(f"  mail token {'ok' if tok else 'fail'}")
            if tok:
                code = poll_code(tok)
        except Exception as e:
            say(f"  mail 异常 {type(e).__name__}: {str(e)[:90]}")
        say(f"  >>> code={code}")

        if code:
            ns = parse(dump_xml("codepg"))
            ets2 = [x for x in ns if x["cls"] == "EditText"]
            say(f"=== 5. 码页 EditText {len(ets2)} ===")
            for e2 in ets2[:1]:
                tap(e2["cx"], e2["cy"]); time.sleep(1)
                typ(code); time.sleep(2)
            ns = show("code_filled")
            for kw in ("continue", "verify", "confirm", "next", "done", "submit"):
                b = find(ns, text_sub=kw)
                if b:
                    say(f"  点 '{b['text'][:16]}'")
                    tap(b["cx"], b["cy"]); time.sleep(15)
                    ns = show("after_code")
                    break
            # 可能设密码
            ets3 = [x for x in ns if x["cls"] == "EditText"]
            if ets3:
                say(f"=== 5b. 后续表单 {len(ets3)} 个（密码/昵称）===")
                for e3 in ets3[:2]:
                    tap(e3["cx"], e3["cy"]); time.sleep(1)
                    typ("Sunrise2024x"); time.sleep(1)
                ns = show("after_pw")
                for kw in ("continue", "done", "sign up", "finish", "ok"):
                    b = find(ns, text_sub=kw)
                    if b:
                        tap(b["cx"], b["cy"]); time.sleep(15)
                        ns = show("after_pw2")
                        break
else:
    say("=== 未到 Sign Up 页，尝试点引导页的 Log In ===")
    ns = parse(dump_xml("g_now"))
    lg = find(ns, text_sub="log in")
    if lg:
        say(f"  点 '{lg['text'][:18]}'")
        tap(lg["cx"], lg["cy"]); time.sleep(10)
        show("after_login")

# ---------- 6. 判定 ----------
say("=== 6. 判定 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 30)[:400])
show("final")
LOG.close()