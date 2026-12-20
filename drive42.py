#!/usr/bin/env python3
# drive39.py — 直拉 LinkEmailAddressForPasswordProtectionActivity → 填邮箱 → 收码 → 绑 → 设密码
import subprocess, re, time, os, json, urllib.request, ssl
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
EMAIL = os.environ.get("MG_ADDR", "priyanair92@euploading.com")
EPW = os.environ.get("MG_PW", "Sunrise2024x")
NEWPW = os.environ.get("DT_PW", "Dingtone2024")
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

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    for n in ns:
        if n["clk"] or n["cls"] in ("EditText", "Button"):
            say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:24]}' rid={n['rid'][-28:]}")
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
        say(f"  mail 登录失败: {str(e)[:80]}")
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
                say(f"      {subj[:50]} :: {body[:170]}".replace("\n", " "))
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
say("=== 账号已建，直拉绑邮箱页 ===")

# ---------- 直拉绑邮箱 Activity（上次证明能打开） ----------
sh(["shell", f"am start -n {PKG}/.activity.LinkEmailAddressForPasswordProtectionActivity"], 30)
time.sleep(10)
ns = show("bindmail")

ed2 = find(ns, rid_sub="et_input_email") or find(ns, cls="EditText")
if ed2:
    say(f"  填 {EMAIL}")
    tap(ed2["cx"], ed2["cy"]); time.sleep(1)
    for _ in range(25):
        sh(["shell", "input keyevent 67"], 10)
    typ(EMAIL); time.sleep(2)
    ns = parse(dump("mailfilled"))
    cb = find(ns, rid_sub="ll_input_email_continue") or find(ns, text_sub="continue")
    if cb:
        say(f"  点 Continue ({cb['cx']},{cb['cy']})")
        tap(cb["cx"], cb["cy"]); time.sleep(12)
    ns = show("after_send")
    # ★确认框要点 Yes(button1)，否则码根本不发
    yes = find(ns, rid_sub="button1") or find(ns, text_sub="yes")
    if yes and ("correct email" in " ".join([x["text"] for x in ns if x["text"]]).lower()
                or "verification" in " ".join([x["text"] for x in ns if x["text"]]).lower()):
        say(f"  ★确认框 → 点 Yes ({yes['cx']},{yes['cy']})")
        tap(yes["cx"], yes["cy"]); time.sleep(14)
        ns = show("after_yes")

    # ---------- 收码 ----------
    say("=== 邮箱收码 ===")
    code = mail_code(8, 12)
    say(f"  >>> code = {code}")
    if code:
        ns2 = parse(dump("codepage"))
        say("  码页: " + " | ".join([x["text"] for x in ns2 if x["text"]])[:200])
        ets2 = [x for x in ns2 if x["cls"] == "EditText"]
        say(f"  输入框 {len(ets2)} 个，码 {code} 长度 {len(code)}")
        if ets2 and len(ets2) >= 2:
            # ★4 格：点第一格后连续打字，靠自动跳格（不要逐格 tap，会把焦点拉回去）
            digits = list(code)
            say(f"  点第一格后连打: {digits}")
            tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1.5)
            for d in digits:
                typ(d); time.sleep(1.2)
            ns_check = parse(dump("cellfilled"))
            say("  填后: " + " | ".join([x["text"] for x in ns_check if x["text"]])[:150])
            # 若某些格还是空，用 keyevent 数字键补（分格框最稳）
            ets_now = [x for x in ns_check if x["cls"] == "EditText"]
            filled = "".join([x["text"].strip() for x in ets_now if x["text"].strip()])
            say(f"  当前已填: '{filled}'")
            if len(filled) < len(digits):
                say("  用 keyevent 重填（清空后逐位）")
                kc = {"0": 7, "1": 8, "2": 9, "3": 10, "4": 11, "5": 12,
                      "6": 13, "7": 14, "8": 15, "9": 16}
                tap(ets_now[0]["cx"], ets_now[0]["cy"]); time.sleep(1)
                for _ in range(6):
                    sh(["shell", "input keyevent 67"], 10)
                time.sleep(1)
                for d in digits:
                    sh(["shell", f"input keyevent {kc[d]}"], 12); time.sleep(0.9)
                ns_check = parse(dump("cellfilled2"))
                say("  重填后: " + " | ".join([x["text"] for x in ns_check if x["text"]])[:150])
        elif ets2:
            tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1)
            typ(code); time.sleep(2)
            ns3 = parse(dump("codefilled"))
            for kw in ("verify", "confirm", "continue", "ok", "done", "submit"):
                b2 = find(ns3, text_sub=kw)
                if b2:
                    say(f"  点 '{b2['text'][:16]}'")
                    tap(b2["cx"], b2["cy"]); time.sleep(14)
                    break
            show("mailbound")
else:
    say("  !! 没找到邮箱输入框")

# ---------- 设密码 ----------
say("=== 设密码 ===")
sh(["shell", f"am start -n {PKG}/.activity.MoreMyAccountActivity"], 30)
time.sleep(9)
ns = parse(dump("myacct"))
say("  MyAccount: " + " | ".join([x["text"] for x in ns if x["text"]])[:260])
pw = find(ns, rid_sub="more_setup_password")
if pw:
    say(f"  点 Setup Password ({pw['cx']},{pw['cy']})")
    tap(pw["cx"], pw["cy"]); time.sleep(9)
    ns = show("setpw_a")
    if not [x for x in ns if x["cls"] == "EditText"]:
        # 再点一次（有时首次点击只触发动画）
        say("  再点一次 Setup Password")
        pw2 = find(ns, rid_sub="more_setup_password")
        if pw2:
            tap(pw2["cx"], pw2["cy"]); time.sleep(11)
            ns = show("setpw_b")
    if not [x for x in ns if x["cls"] == "EditText"]:
        # 兜底：直接拉 Activity
        sh(["shell", f"am start -n {PKG}/.activity.MoreSetupPasswordActivity"], 30)
        time.sleep(10)
        ns = show("setpw_c")
    ets3 = [x for x in ns if x["cls"] == "EditText"]
    if ets3:
        say(f"  密码框 {len(ets3)}，填 {NEWPW}")
        for e in ets3[:2]:
            tap(e["cx"], e["cy"]); time.sleep(1)
            typ(NEWPW); time.sleep(1)
        for kw in ("save", "ok", "done", "continue", "confirm", "submit", "set"):
            b3 = find(ns, text_sub=kw)
            if b3:
                say(f"  点 '{b3['text'][:14]}'")
                tap(b3["cx"], b3["cy"]); time.sleep(13)
                break
        show("after_setpw")
    else:
        say("  无密码输入框")
else:
    say("  MyAccount 里没看到 Setup Password")

# ---------- 导出凭据 ----------
say("=== 凭据导出 ===")
pref = sh(["shell", f"cat /data/data/{PKG}/shared_prefs/pref_{PKG}_preferences.xml"], 25)
open(os.path.join(SHOTS, "prefs.xml"), "w").write(pref)
keep = [l for l in pref.splitlines() if any(k in l for k in
        ("token", "Token", "user", "User", "uid", "deviceId", "DeviceId", "phone", "Phone", "pass", "Pass", "email", "Email"))]
say("  prefs:")
for l in keep[:30]:
    say("    " + l[:190])
say("  local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 25)[:400])
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
# Me 页看 ID 是否变化
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("finalmore"))
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(10)
    ns = parse(dump("finalmore2"))
    say("  末页: " + " | ".join([x["text"] for x in ns if x["text"]])[:280])
LOG.close()