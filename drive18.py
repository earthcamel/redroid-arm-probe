#!/usr/bin/env python3
# drive18.py — 一鼓作气：WelcomeActivity → 权限页 Skip → 邮箱注册 → 收码 → 建号
import subprocess, re, time, os, json, urllib.request, ssl
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"

# 像人的邮箱（mail.tm 会去掉点号）
ADDR = os.environ.get("MG_ADDR", "priyanair92@euploading.com")
PW   = os.environ.get("MG_PW", "Sunrise2024x")
API  = "https://api.mail.tm"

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
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:340])
    for n in ns:
        if n["clk"] or n["cls"] in ("EditText", "Button"):
            say(f"    {n['cls']:<11} ({n['cx']},{n['cy']}) t='{n['text'][:32]}' rid={n['rid'][-30:]}")
    return ns

# ---------- mail.tm ----------
def api(path, data=None, token=None):
    url = API + path
    req = urllib.request.Request(url, method="POST" if data is not None else "GET")
    req.add_header("accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(data).encode()
    if token:
        req.add_header("Authorization", "Bearer " + token)
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, context=ctx, timeout=30) as r:
        return json.loads(r.read().decode())

def get_token():
    d = api("/token", {"address": ADDR, "password": PW})
    return d.get("token")

def fetch_latest_code(tok, t0):
    """返回 (subject, body) 里最新的验证码"""
    msgs = api("/messages", token=tok).get("hydra:member", [])
    say(f"    邮箱里 {len(msgs)} 封")
    for m in msgs[:5]:
        mid = m["id"]
        det = api(f"/messages/{mid}", token=tok)
        body = (det.get("text") or "") + " " + (det.get("intro") or "")
        subj = det.get("subject") or ""
        say(f"    [{m.get('createdAt','')}] {subj[:60]} :: {body[:160]}".replace("\n", " "))
        for pat in (r"\b(\d{6})\b", r"\b(\d{5})\b", r"\b(\d{4})\b"):
            mm = re.search(pat, subj + " " + body)
            if mm:
                return mm.group(1)
    return None

# ---------- 0. 起 ----------
say("=== 0. pm clear + Splash ===")
say("  " + sh(["shell", f"pm clear {PKG}"], 40).strip()[:50])
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(18)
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

# ---------- 1. WelcomeActivity ----------
say("=== 1. WelcomeActivity ===")
sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
time.sleep(10)
ns = show("welcome")

# 权限页 → Skip / Agree
for rnd in range(4):
    ns = parse(dump_xml(f"perm{rnd}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    say(f"[perm{rnd}] {txt[:200]}")
    sk = find(ns, text_sub="skip") or find(ns, text_sub="not now") or find(ns, text_sub="later")
    if sk:
        say(f"  点 '{sk['text'][:16]}' ({sk['cx']},{sk['cy']})")
        tap(sk["cx"], sk["cy"]); time.sleep(9); continue
    ag = find(ns, text_sub="agree") or find(ns, text_sub="allow")
    if ag and "permission" in txt.lower():
        say(f"  点 '{ag['text'][:16]}'")
        tap(ag["cx"], ag["cy"]); time.sleep(9); continue
    break

ns = show("after_perm")

# ---------- 2. 找邮箱注册入口 ----------
say("=== 2. 找邮箱/注册入口 ===")
hit = None
for kw in ("email", "sign up", "register", "create account", "continue with"):
    hit = find(ns, text_sub=kw)
    if hit:
        say(f"  '{hit['text'][:30]}' ({hit['cx']},{hit['cy']})")
        tap(hit["cx"], hit["cy"]); time.sleep(9)
        ns = show("email_form")
        break
if not hit:
    say("  未找到邮箱入口，尝试直接点 Email 输入框")
    ets = [x for x in ns if x["cls"] == "EditText"]
    say(f"  当前 EditText {len(ets)} 个")

# ---------- 3. 填邮箱 ----------
ets = [x for x in parse(dump_xml("form2")) if x["cls"] == "EditText"]
say(f"=== 3. 表单 EditText {len(ets)} 个 ===")
for i, e in enumerate(ets[:4]):
    say(f"  #{i} ({e['cx']},{e['cy']}) t='{e['text'][:26]}' rid={e['rid'][-28:]}")

if ets:
    # 第一个填邮箱
    e = ets[0]
    tap(e["cx"], e["cy"]); time.sleep(1)
    sh(["shell", "input keyevent 123"], 15)  # move end
    typ(ADDR)
    time.sleep(2)
    ns = show("filled")
    # 找发送/下一步
    for kw in ("send", "verify", "next", "continue", "get code", "sign up", "register"):
        b = find(ns, text_sub=kw)
        if b:
            say(f"  点 '{b['text'][:22]}'")
            tap(b["cx"], b["cy"]); time.sleep(12)
            ns = show("after_send")
            break

    # ---------- 4. 收码 ----------
    say("=== 4. 从邮箱取验证码 ===")
    tok = None
    try:
        tok = get_token()
        say(f"  mail.tm token: {'ok' if tok else 'fail'}")
    except Exception as e:
        say(f"  mail.tm 错误: {e}")
    code = None
    if tok:
        for attempt in range(6):
            say(f"  -- 第 {attempt+1} 次查 --")
            try:
                code = fetch_latest_code(tok, 0)
            except Exception as e:
                say(f"     取信错误 {e}")
            if code:
                say(f"  >>> 验证码 {code}")
                break
            time.sleep(12)

    # ---------- 5. 填码 ----------
    if code:
        ns = parse(dump_xml("code_page"))
        ets2 = [x for x in ns if x["cls"] == "EditText"]
        say(f"=== 5. 验证码页 EditText {len(ets2)} 个 ===")
        if ets2:
            for e2 in ets2[:1]:
                tap(e2["cx"], e2["cy"]); time.sleep(1)
                typ(code); time.sleep(2)
            ns = show("code_filled")
            for kw in ("verify", "confirm", "submit", "next", "done", "ok"):
                b = find(ns, text_sub=kw)
                if b:
                    say(f"  点 '{b['text'][:20]}'")
                    tap(b["cx"], b["cy"]); time.sleep(14)
                    ns = show("after_code")
                    break
        else:
            say("  验证码页没有输入框")
    else:
        say("  !! 没取到验证码")

# ---------- 6. 判定 ----------
say("=== 6. 判定 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 30)[:400])
ns = show("final")
LOG.close()