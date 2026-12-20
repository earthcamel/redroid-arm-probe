#!/usr/bin/env python3
# drive24.py — 点 OK 发码 → 轮询 quackr 号页收码 → 自动填码 → 注册
import subprocess, re, time, os, urllib.request, ssl, html
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
QURL = os.environ.get("QURL", "https://quackr.io/temporary-numbers/united-states/17019976600")

def sh(a, t=30):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump(tag):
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

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

def quackr_fetch():
    req = urllib.request.Request(QURL, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")

def quackr_probe(tag):
    """返回 (原文前120字, 候选码list)"""
    try:
        h = quackr_fetch()
        open(os.path.join(SHOTS, f"q_{tag}.html"), "w").write(h)
        s = re.sub(r"<script.*?</script>", " ", h, flags=re.S)
        s = re.sub(r"<style.*?</style>", " ", s, flags=re.S)
        txt = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())
        if "Waiting on incoming messages" in txt:
            return "WAITING", []
        # 短信区：去掉页面导航噪声后找 4-6 位码
        i = txt.find("Message")
        seg = txt[i:i + 1200] if i >= 0 else txt[:1200]
        codes = re.findall(r"(?<![0-9])(\d{4,6})(?![0-9])", seg)
        return txt[:140], codes
    except Exception as e:
        return f"ERR {type(e).__name__}: {str(e)[:120]}", []

# ---------- 到 Sign Up 页 ----------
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

on = False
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
        on = True
        break
say(f"=== Sign Up: {on} ===")
ns = parse(dump("signup"))

ed = find(ns, rid_sub="signup_login_phone_number_area")
if ed:
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    sh(["shell", f"input text {PHONE}"], 20); time.sleep(2)
    ns = parse(dump("filled"))
cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont:
    say(f"  Continue ({cont['cx']},{cont['cy']})")
    tap(cont["cx"], cont["cy"]); time.sleep(10)
ns = parse(dump("confirm"))
say("  确认页: " + " | ".join([x["text"] for x in ns if x["text"]])[:220])

# 点 OK 发码
ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
if ok:
    say(f"  点 OK ({ok['cx']},{ok['cy']}) → 应发码")
    tap(ok["cx"], ok["cy"])
else:
    say("  !! 没找到 OK")

# ---------- 轮询 quackr ----------
say("=== 轮询 quackr 收码 ===")
code = None
for i in range(10):
    time.sleep(12)
    head, codes = quackr_probe(f"p{i}")
    say(f"  [{i+1}] {head}")
    if codes:
        say(f"     候选: {codes}")
        code = codes[0]
        break

say(f"  >>> code = {code}")

# ---------- 填码 ----------
if code:
    ns = parse(dump("codepg"))
    say("  码页: " + " | ".join([x["text"] for x in ns if x["text"]])[:220])
    ets = [x for x in ns if x["cls"] == "EditText"]
    say(f"  EditText {len(ets)} 个")
    if ets:
        e = ets[0]
        tap(e["cx"], e["cy"]); time.sleep(1)
        sh(["shell", f"input text {code}"], 20); time.sleep(2)
        ns = parse(dump("codefilled"))
        for kw in ("continue", "verify", "submit", "done", "ok", "next"):
            b = find(ns, text_sub=kw)
            if b:
                say(f"  点 '{b['text'][:16]}'")
                tap(b["cx"], b["cy"]); time.sleep(15)
                break
        ns = parse(dump("aftercode"))
        say("  结果页: " + " | ".join([x["text"] for x in ns if x["text"]])[:350])
        for n in ns:
            if n["clk"] or n["cls"] in ("EditText", "Button"):
                say(f"    {n['cls']:<11} ({n['cx']},{n['cy']}) t='{n['text'][:28]}' rid={n['rid'][-30:]}")

# ---------- 判定 ----------
say("=== 判定 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:300])
ns = parse(dump("final"))
say("  末页: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
LOG.close()