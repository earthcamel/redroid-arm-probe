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
EMAIL = os.environ.get("MG_ADDR", "")
EPW = os.environ.get("MG_PW", "")
NEWPW = os.environ.get("DT_PW", "Dingtone2024")
if not EMAIL or not EPW:
    raise SystemExit("缺 MG_ADDR / MG_PW 环境变量（走 GitHub Secrets）")
say_early = f"  邮箱: {EMAIL[:3]}***{EMAIL[-14:]}  密码长度 {len(EPW)}"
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
            # ★只认最新一封（Dingtone 每次请求新码会让旧码失效，别读老码）
            msgs = sorted(msgs, key=lambda m: m.get("createdAt") or "", reverse=True)
            say(f"    [查{i+1}] 收件 {len(msgs)}")
            for m in msgs[:1]:
                det = api("/messages/" + m["id"], token=tok)
                subj = det.get("subject") or ""
                body = (det.get("text") or "") + " " + (det.get("intro") or "")
                say(f"      {m.get('createdAt','')} {subj[:46]} :: {body[:150]}".replace("\n", " "))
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
        # ★★ 码页是自绘数字键盘(ImageView code_keypad_*)，input text 无效 → 必须点键盘
        KEYPAD = {"0": "code_keypad_zero", "1": "code_keypad_one", "2": "code_keypad_two",
                  "3": "code_keypad_three", "4": "code_keypad_four", "5": "code_keypad_five",
                  "6": "code_keypad_six", "7": "code_keypad_seven", "8": "code_keypad_eight",
                  "9": "code_keypad_nine"}
        if ets2 and len(ets2) >= 2:
            digits = list(code)
            say(f"  点自绘键盘输入: {digits}")
            for d in digits:
                kb = find(ns2, rid_sub=KEYPAD[d])
                if kb:
                    tap(kb["cx"], kb["cy"]); time.sleep(0.7)
                else:
                    say(f"    !! 键盘键 {d} 没找到")
            ns_check = parse(dump("cellfilled"))
            ets_now = [x for x in ns_check if x["cls"] == "EditText"]
            filled = "".join([x["text"].strip() for x in ets_now if x["text"].strip()])
            say(f"  已填: '{filled}'  期望: '{code}'")
            if filled != code:
                say("  不一致 → 逐格点框+数字键兜底")
                for i, d in enumerate(digits):
                    kb2 = find(ns_check, rid_sub=KEYPAD[d])
                    if not kb2:
                        break
                    ex = [x for x in ns_check if x["cls"] == "EditText"]
                    if i < len(ex):
                        tap(ex[i]["cx"], ex[i]["cy"]); time.sleep(0.5)
                    tap(kb2["cx"], kb2["cy"]); time.sleep(0.7)
                    ns_check = parse(dump(f"cf{i}"))
                ets_now = [x for x in ns_check if x["cls"] == "EditText"]
                say("  兜底后: '" + "".join([x["text"].strip() for x in ets_now if x["text"].strip()]) + "'")
        elif ets2:
            tap(ets2[0]["cx"], ets2[0]["cy"]); time.sleep(1)
            typ(code); time.sleep(2)
        # ★★ 提交验证码：任何填码分支都必须执行（之前错缩进落在 elif 里，永远不跑）
        time.sleep(2)
        ns3 = parse(dump("codefilled"))
        say("  提交前页面: " + " | ".join([x["text"] for x in ns3 if x["text"]])[:180])
        b2 = (find(ns3, rid_sub="link_bind_email_continue")
              or find(ns3, text_sub="continue"))
        if b2:
            say(f"  点 Continue 提交验证码 ({b2['cx']},{b2['cy']})")
            tap(b2["cx"], b2["cy"])
        else:
            say("  用固定坐标 (628,98) 点 Continue")
            tap(628, 98)
        time.sleep(16)
        ns4 = show("mailbound")
        t4 = " ".join([x["text"] for x in ns4 if x["text"]])
        say(f"  ★绑定结果: {t4[:240]}")
        if "access code" in t4.lower() and "sent to" in t4.lower():
            say("  仍在码页 → 再点一次 Continue")
            tap(628, 98); time.sleep(15)
            ns4 = show("mailbound2")
            t4 = " ".join([x["text"] for x in ns4 if x["text"]])
            say(f"  ★重试结果: {t4[:240]}")
else:
    say("  !! 没找到邮箱输入框")

# ---------- 设密码 ----------
say("=== 设密码 ===")
sh(["shell", f"am start -n {PKG}/.activity.MoreMyAccountActivity"], 30)
time.sleep(10)
ns = parse(dump("myacct"))
say("  MyAccount: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
t_ma = " ".join([x["text"] for x in ns if x["text"]])
if "verify your email" in t_ma.lower():
    say("  ⚠ 邮箱仍待验证（绑定未生效）")
elif "link email" in t_ma.lower():
    say("  ⚠ 邮箱还没绑（未提交成功）")
else:
    say("  ✅ 邮箱项已不在待办列表（大概率已验证）")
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
# ---------- 记录本账号 ID ----------
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("finalmore"))
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(10)
    ns = parse(dump("finalmore2"))
say("  末页: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
id_a = None
for n in ns:
    mm = re.search(r"ID[:\s]*(\d{6,})", n["text"])
    if mm:
        id_a = mm.group(1); break
say(f"  ★Part A 账号 ID = {id_a}")

# ---------- Part B：设置页登出 → 用手机号+密码登录回来 ----------
say("=== Part B: 登出 → 密码登录 ===")
sh(["shell", f"am start -n {PKG}/.activity.MoreSettingsActivity"], 30)
time.sleep(10)
logged_out = False
for i in range(5):
    ns = parse(dump(f"st{i}"))
    t = " ".join([x["text"] for x in ns if x["text"]])
    say(f"  [设置{i}] {t[:200]}")
    lo = find(ns, text_sub="log out") or find(ns, text_sub="sign out")
    if lo:
        say(f"  找到登出 ({lo['cx']},{lo['cy']}) t='{lo['text'][:18]}'")
        tap(lo["cx"], lo["cy"]); time.sleep(8)
        ns2 = parse(dump("loconf"))
        t2 = " ".join([x["text"] for x in ns2 if x["text"]])
        say(f"  确认框: {t2[:160]}")
        done = False
        for kw in ("log out", "sign out", "ok", "yes", "confirm", "remove"):
            b = find(ns2, text_sub=kw)
            if b:
                say(f"  点确认 '{b['text'][:14]}'")
                tap(b["cx"], b["cy"]); time.sleep(12)
                done = True
                break
        if done:
            logged_out = True
            break
    # 往下滑找 Settings 底部
    sh(["shell", "input swipe 360 950 360 250 300"], 20)
    time.sleep(3)

if not logged_out:
    say("  Settings 里没找到登出 → 尝试 MoreMyAccount 底部")
    sh(["shell", f"am start -n {PKG}/.activity.MoreMyAccountActivity"], 30)
    time.sleep(9)
    for i in range(3):
        sh(["shell", "input swipe 360 950 360 250 300"], 20)
        time.sleep(2)
    ns = parse(dump("acctbot"))
    say("  MyAccount 底: " + " ".join([x["text"] for x in ns if x["text"]])[:200])

# 登出后看落在哪
ns = show("afterlogout")
t = " ".join([x["text"] for x in ns if x["text"]])
say(f"  登出后页面: {t[:220]}")

# 找登录入口
li = find(ns, text_sub="log in") or find(ns, text_sub="sign in")
if li:
    say(f"  点 Log In ({li['cx']},{li['cy']})")
    tap(li["cx"], li["cy"]); time.sleep(10)
    ns = show("loginform")

# 若在 Sign Up 页，试左上返回找登录
if not [x for x in ns if x["cls"] == "EditText"]:
    bk = find(ns, rid_sub="signup_login_back") or find(ns, rid_sub="login_back")
    if bk:
        say(f"  点左上返回 ({bk['cx']},{bk['cy']}) 找登录页")
        tap(bk["cx"], bk["cy"]); time.sleep(9)
        ns = show("backpage")

ets = [x for x in ns if x["cls"] == "EditText"]
say(f"  表单输入框 {len(ets)} 个")
if ets:
    # 手机号 + 密码
    say(f"  填 手机号 {PHONE[:3]}****  + 密码")
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ(PHONE); time.sleep(1.5)
    ns = parse(dump("phonein"))
    ets2b = [x for x in ns if x["cls"] == "EditText"]
    if len(ets2b) >= 2:
        tap(ets2b[1]["cx"], ets2b[1]["cy"]); time.sleep(1)
        typ(NEWPW); time.sleep(1)
    ns = parse(dump("loginfilled"))
    for kw in ("log in", "sign in", "continue", "next", "submit", "ok", "done"):
        b = find(ns, text_sub=kw)
        if b:
            say(f"  点 '{b['text'][:14]}'")
            tap(b["cx"], b["cy"]); time.sleep(18)
            break
    ns = show("afterlogin")
    time.sleep(8)
    clear_perm(3, "loginperm")
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(14)
    ns = parse(dump("loggedin"))
    mv3 = find(ns, rid_sub="MoreLayout")
    if mv3:
        tap(mv3["cx"], mv3["cy"]); time.sleep(10)
        ns = parse(dump("loggedin_more"))
    t3 = " | ".join([x["text"] for x in ns if x["text"]])
    say(f"  ★登录后: {t3[:300]}")
    id_b = None
    for n in ns:
        mm = re.search(r"ID[:\s]*(\d{6,})", n["text"])
        if mm:
            id_b = mm.group(1); break
    say(f"  ★Part B ID = {id_b}")
    if id_a and id_b and id_a == id_b:
        say("  ★★ 判定: ✅✅ 同一账号，密码登录成功，账号可跨 run 恢复！")
    else:
        say(f"  ★★ 判定: A={id_a} B={id_b} （需人工判断）")
else:
    say("  没找到登录表单 —— 记录当前页供下次分析")

LOG.close()
