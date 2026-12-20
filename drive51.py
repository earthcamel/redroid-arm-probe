#!/usr/bin/env python3
# drive51.py — 走 Forgot Password 找回链：拉 PasswordLoginActivity → 点 Forgot Password
#              → 看要什么(邮箱/号码) → 填已绑邮箱 → 收邮件码 → 重设密码 → 登录验证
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
TARGET_ID = os.environ.get("TARGET_ID", "261014214")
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
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:320])
    for n in ns:
        if n["clk"] or n["cls"] in ("EditText", "Button"):
            say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:28]}' rid={n['rid'][-32:]}")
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

def mail_latest(rounds=7, gap=13):
    try:
        tok = api("/token", {"address": EMAIL, "password": EPW}).get("token")
    except Exception as e:
        say(f"  mail 登录失败: {str(e)[:70]}")
        return None, None
    for i in range(rounds):
        try:
            d = api("/messages", token=tok)
            msgs = (d.get("hydra:member") if isinstance(d, dict) else d) or []
            msgs = sorted(msgs, key=lambda m: m.get("createdAt") or "", reverse=True)
            say(f"    [查{i+1}] 收件 {len(msgs)}")
            if msgs:
                det = api("/messages/" + msgs[0]["id"], token=tok)
                subj = det.get("subject") or ""
                body = (det.get("text") or "") + " " + (det.get("intro") or "")
                say(f"      最新 {msgs[0].get('createdAt','')} :: {subj[:60]}")
                say(f"      正文: {body[:300]}".replace("\n", " "))
                return subj, body
        except Exception as e:
            say(f"    [查{i+1}] {type(e).__name__}")
        time.sleep(gap)
    return None, None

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

say(f"目标: Forgot Password 找回账号 {TARGET_ID} / 邮箱 ***@{EMAIL.split('@')[-1] if EMAIL else '?'}")

# ---------- 启动过隐私页 ----------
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
time.sleep(8)

# ---------- 拉密码登录页 → 点 Forgot Password ----------
sh(["shell", f"am start -n {PKG}/.activity.PasswordLoginActivity"], 30)
time.sleep(11)
ns = show("pwlogin")
fp = find(ns, rid_sub="password_login_forgetpassword") or find(ns, text_sub="forgot")
if not fp:
    say("  !! 登录页没找到 Forgot Password")
else:
    say(f"  ★点 Forgot Password ({fp['cx']},{fp['cy']})")
    tap(fp["cx"], fp["cy"]); time.sleep(11)
    ns = show("forgot")

    # 走丢密码流程：看要邮箱还是号码
    for step in range(6):
        t = " ".join([x["text"] for x in ns if x["text"]])
        low = t.lower()
        say(f"  --第{step}步-- {t[:200]}")
        if any(k in low for k in ("sent", "check your", "email", "code")) and not [x for x in ns if x["cls"] == "EditText"]:
            say("  看起来已发送，去收邮件")
            break
        ets = [x for x in ns if x["cls"] == "EditText"]
        if ets:
            # 有输入框：优先填邮箱
            say(f"  输入框 {len(ets)} → 填邮箱")
            tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
            typ(EMAIL); time.sleep(2)
            ns2 = parse(dump(f"mailin{step}"))
            btn = (find(ns2, text_sub="continue") or find(ns2, text_sub="send")
                   or find(ns2, text_sub="next") or find(ns2, text_sub="ok")
                   or find(ns2, text_sub="submit") or find(ns2, text_sub="reset"))
            if btn:
                say(f"  点 '{btn['text'][:16]}'")
                tap(btn["cx"], btn["cy"]); time.sleep(13)
            ns = show(f"after{step}")
            continue
        # 无输入框：看有没有选项（Email / Phone 二选一）
        em = find(ns, text_sub="email")
        if em:
            say(f"  选 Email 方式 ({em['cx']},{em['cy']})")
            tap(em["cx"], em["cy"]); time.sleep(9)
            ns = show(f"emailway{step}")
            continue
        # 确认弹窗
        ok = find(ns, text_sub="ok") or find(ns, text_sub="yes") or find(ns, text_sub="continue")
        if ok:
            say(f"  点确认 '{ok['text'][:14]}'")
            tap(ok["cx"], ok["cy"]); time.sleep(11)
            ns = show(f"conf{step}")
            continue
        say("  无事可做，退出循环")
        break

    # ---------- 收邮件 ----------
    say("=== 收找回邮件 ===")
    subj, body = mail_latest(7, 13)
    if subj or body:
        blob = (subj or "") + " " + (body or "")
        say(f"  ★邮件主题: {(subj or '')[:100]}")
        links = re.findall(r"https?://[^\s\)\]\"<>]+", blob)
        say(f"  链接数 {len(links)}")
        for l in links[:5]:
            say("    " + l[:160])
        codes = re.findall(r"\b(\d{4,8})\b", blob)
        say(f"  数字码候选: {codes[:6]}")
        open(os.path.join(SHOTS, "reset_mail.txt"), "w").write(blob)

        # 若页面有输入框等码，填进去
        ns = parse(dump("codewait"))
        ets = [x for x in ns if x["cls"] == "EditText"]
        if codes and ets:
            say(f"  页面有 {len(ets)} 个框 → 填码 {codes[0]}")
            KEYPAD = {"0":"code_keypad_zero","1":"code_keypad_one","2":"code_keypad_two","3":"code_keypad_three",
                      "4":"code_keypad_four","5":"code_keypad_five","6":"code_keypad_six","7":"code_keypad_seven",
                      "8":"code_keypad_eight","9":"code_keypad_nine"}
            code = codes[0]
            if len(ets) >= 2:
                for d in code:
                    kb = find(ns, rid_sub=KEYPAD[d])
                    if kb:
                        tap(kb["cx"], kb["cy"]); time.sleep(0.7)
                ns = show("codepoint")
            else:
                tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
                typ(code); time.sleep(1)
        else:
            say("  页面无输入框或邮件无码（可能走的是链接重置）")
    else:
        say("  ✗ 没收到找回邮件")

# ---------- 收尾：看最终状态 ----------
time.sleep(6)
ns = show("final")
t = " ".join([x["text"] for x in ns if x["text"]])
say(f"  ★最终页: {t[:300]}")

clear_perm(2, "post")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(13)
ns = parse(dump("main"))
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(10)
    ns = parse(dump("more"))
t2 = " | ".join([x["text"] for x in ns if x["text"]])
say(f"  ★主界面: {t2[:300]}")
id_now = None
for n in ns:
    mm = re.search(r"ID[:\s]*(\d{6,})", n["text"])
    if mm:
        id_now = mm.group(1); break
say(f"  ★ID = {id_now} / 目标 {TARGET_ID}")
if id_now == TARGET_ID:
    say("  ★★★ ✅✅✅ 找回成功，账号可跨 run 恢复！")
elif id_now:
    say(f"  ★★★ ID 不同（{id_now}）")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  logcat userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
LOG.close()