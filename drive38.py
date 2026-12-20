#!/usr/bin/env python3
# drive38.py — ★关键：绑邮箱 + 设密码，把账号钉住（跨 run 可恢复）
import subprocess, re, time, os, json, urllib.request, ssl, html
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
EMAIL = os.environ.get("MG_ADDR", "priyanair92@euploading.com")
EPW = os.environ.get("MG_PW", "Sunrise2024x")
NEWPW = os.environ.get("DT_PW", "Dingtone2024!")
API = "https://api.mail.tm"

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

def show(tag, full=True):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:340])
    if full:
        for n in ns:
            if n["clk"] or n["cls"] in ("EditText", "Button"):
                say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-30:]}")
    return ns

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
def api(path, data=None, token=None):
    req = urllib.request.Request(API + path, method="POST" if data is not None else "GET")
    req.add_header("accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(data).encode()
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())

def mail_code(rounds=8, gap=12):
    try:
        tok = api("/token", {"address": EMAIL, "password": EPW}).get("token")
    except Exception as e:
        say(f"  mail 登录失败 {type(e).__name__}: {str(e)[:80]}")
        return None
    for i in range(rounds):
        try:
            d = api("/messages", token=tok)
            msgs = (d.get("hydra:member") if isinstance(d, dict) else d) or []
            say(f"    [查{i+1}] 收件 {len(msgs)}")
            for m in msgs[:3]:
                det = api("/messages/" + m["id"], token=tok)
                subj = det.get("subject") or ""
                body = (det.get("text") or "") + " " + (det.get("intro") or "")
                say(f"      {subj[:50]} :: {body[:150]}".replace("\n", " "))
                for pat in (r"\b(\d{6})\b", r"\b(\d{5})\b", r"\b(\d{4})\b"):
                    mm = re.search(pat, subj + " " + body)
                    if mm:
                        return mm.group(1)
        except Exception as e:
            say(f"    [查{i+1}] {type(e).__name__}")
        time.sleep(gap)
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
clear_perm(3, "perm2")
say("=== 账号已建，开始钉账号 ===")

# ---------- 直接拉 MyAccount ----------
cands = [
    f"{PKG}/.activity.MoreMyAccountActivity",
    f"{PKG}/.activity.MoreSetupPasswordActivity",
    f"{PKG}/.activity.LinkEmailAddressForPasswordProtectionActivity",
]
for c in cands:
    out = sh(["shell", f"am start -n {c}"], 30)
    time.sleep(9)
    ns = parse(dump("acc_" + c.split(".")[-1]))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    say(f"[{c.split('.')[-1]}] {txt[:200]}")
    for n in ns:
        if n["clk"] or n["cls"] in ("EditText", "Button"):
            say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:24]}' rid={n['rid'][-28:]}")

# ---------- 走 More → My Account ----------
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("main"))
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(11)
ns = show("more")
acc = find(ns, text_sub="my account") or find(ns, rid_sub="more_my_account")
if acc:
    say(f"  进 My Account ({acc['cx']},{acc['cy']})")
    tap(acc["cx"], acc["cy"]); time.sleep(12)
    ns = show("account")

# 找 email / password 入口
for kw in ("email", "password", "link", "protect", "security"):
    b = find(ns, text_sub=kw)
    if b:
        say(f"  点 '{b['text'][:24]}'")
        tap(b["cx"], b["cy"]); time.sleep(11)
        ns = show(f"after_{kw}")

# ---------- 若在绑邮箱页，填邮箱 ----------
say("=== 绑邮箱 ===")
ns = parse(dump("bindmail"))
ets = [x for x in ns if x["cls"] == "EditText"]
txt = " ".join([x["text"] for x in ns if x["text"]])
if ets and ("email" in txt.lower() or "link" in txt.lower()):
    say(f"  填 {EMAIL}")
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ(EMAIL); time.sleep(2)
    ns = parse(dump("mailfilled"))
    for kw in ("continue", "next", "send", "verify", "ok", "submit", "link"):
        b = find(ns, text_sub=kw)
        if b:
            say(f"  点 '{b['text'][:18]}'")
            tap(b["cx"], b["cy"]); time.sleep(12)
            break
    ns = show("after_mailsubmit")
    # 收码
    code = mail_code(6, 12)
    say(f"  >>> 邮箱验证码 = {code}")
    if code:
        ns2 = parse(dump("mailcode"))
        ets2 = [x for x in ns2 if x["cls"] == "EditText"]
        if ets2:
            tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1)
            typ(code); time.sleep(2)
            for kw in ("verify", "confirm", "ok", "continue", "done"):
                b = find(ns2, text_sub=kw)
                if b:
                    tap(b["cx"], b["cy"]); time.sleep(12)
                    break
            show("maildone")
else:
    say("  当前页不是绑邮箱表单，记录页面")

# ---------- 试设密码 ----------
say("=== 设密码 ===")
sh(["shell", f"am start -n {PKG}/.activity.MoreSetupPasswordActivity"], 30)
time.sleep(10)
ns = show("setpw")
ets3 = [x for x in ns if x["cls"] == "EditText"]
if ets3:
    say(f"  密码框 {len(ets3)} 个，填 {NEWPW}")
    for e in ets3[:2]:
        tap(e["cx"], e["cy"]); time.sleep(1)
        typ(NEWPW); time.sleep(1)
    for kw in ("save", "continue", "ok", "done", "confirm", "submit"):
        b = find(ns, text_sub=kw)
        if b:
            say(f"  点 '{b['text'][:16]}'")
            tap(b["cx"], b["cy"]); time.sleep(12)
            break
    show("after_setpw")

# ---------- 导出凭据（含 tk） ----------
say("=== 凭据导出 ===")
pref = sh(["shell", f"cat /data/data/{PKG}/shared_prefs/pref_{PKG}_preferences.xml"], 25)
open(os.path.join(SHOTS, "prefs.xml"), "w").write(pref)
keep = [l for l in pref.splitlines() if any(k in l for k in
        ("token", "Token", "user", "User", "uid", "deviceId", "DeviceId", "phone", "Phone", "pass", "Pass", "email", "Email"))]
say("  prefs:")
for l in keep[:30]:
    say("    " + l[:180])
say("  db: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:400])
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
LOG.close()