#!/usr/bin/env python3
# drive50.py — 直接拉 PasswordLoginActivity，用 号码+密码 登录 g44 的账号 261014214
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
NEWPW = os.environ.get("DT_PW", "Dingtone2024")
TARGET_ID = os.environ.get("TARGET_ID", "261014214")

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

say(f"目标账号 {TARGET_ID} / 号码 {PHONE[:3]}**** / 密码长度 {len(NEWPW)}")

# ---------- 干净启动，过隐私页 ----------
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
# 让 App 完成初始化（getInfoBeforeLogin 等）
time.sleep(8)

# ---------- 直接拉密码登录页 ----------
say("=== 拉 PasswordLoginActivity ===")
out = sh(["shell", f"am start -n {PKG}/.activity.PasswordLoginActivity"], 30)
say("  am start 输出: " + out.strip().replace("\n", " ")[:200])
time.sleep(11)
ns = show("pwlogin")

t = " ".join([x["text"] for x in ns if x["text"]])
if "error" in out.lower() or "does not exist" in out.lower() or not ns:
    say("  直拉失败 → 退回 WelcomeActivity 再找入口")
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(9)
    ns = show("welcome")
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns = show("welcome2")

# ---------- 填表 ----------
ets = [x for x in ns if x["cls"] == "EditText"]
say(f"  输入框 {len(ets)} 个")
pw_ed = find(ns, rid_sub="password_login_edit")
if pw_ed:
    say("  ★找到 password_login_edit → 填密码")
    tap(pw_ed["cx"], pw_ed["cy"]); time.sleep(1)
    typ(NEWPW); time.sleep(2)
    # 若还有账号字段（手机/邮箱），先填
    ns2 = parse(dump("pwonly"))
    other = [x for x in ns2 if x["cls"] == "EditText" and "password" not in x["rid"]]
    if other:
        say(f"  另有 {len(other)} 个账号字段 → 填手机号")
        tap(other[0]["cx"], other[0]["cy"]); time.sleep(1)
        typ(PHONE); time.sleep(1.5)
        ns2 = parse(dump("bothfilled"))
    btn = find(ns2, rid_sub="password_login_btn") or find(ns2, text_sub="log in") or find(ns2, text_sub="continue")
    if btn:
        say(f"  点登录 ({btn['cx']},{btn['cy']}) t='{btn['text'][:16]}'")
        tap(btn["cx"], btn["cy"]); time.sleep(18)
        ns = show("afterlogin")
    else:
        say("  没找到登录按钮")
elif ets:
    say("  无 password_login_edit，按通用表单填（第1格账号, 第2格密码）")
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ(PHONE); time.sleep(1.5)
    ns2 = parse(dump("acc1"))
    ets2 = [x for x in ns2 if x["cls"] == "EditText"]
    if len(ets2) >= 2:
        tap(ets2[1]["cx"], ets2[1]["cy"]); time.sleep(1)
        typ(NEWPW); time.sleep(1.5)
        ns2 = parse(dump("acc2"))
    for kw in ("log in", "continue", "sign in", "ok", "submit"):
        b = find(ns2, text_sub=kw)
        if b:
            say(f"  点 '{b['text'][:14]}'")
            tap(b["cx"], b["cy"]); time.sleep(18)
            break
    ns = show("afterform")
else:
    say(f"  页面上没有输入框：{t[:240]}")

# ---------- 弹窗处理 + 进主界面看 ID ----------
for i in range(4):
    ns = parse(dump(f"pop{i}"))
    tp = " ".join([x["text"] for x in ns if x["text"]])
    if "password_login_alert" in "".join([x["rid"] for x in ns]) or "got it" in tp.lower() or "continue" in tp.lower():
        b = find(ns, rid_sub="password_login_alert_continue") or find(ns, text_sub="got it") or find(ns, text_sub="continue")
        if b:
            say(f"  弹窗 → 点 '{b['text'][:16]}'")
            tap(b["cx"], b["cy"]); time.sleep(9)
    else:
        break

time.sleep(6)
clear_perm(3, "post")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(14)
ns = parse(dump("main"))
if not find(ns, rid_sub="MoreLayout"):
    clear_perm(2, "post2")
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(12)
    ns = parse(dump("main2"))
mv = find(ns, rid_sub="MoreLayout")
if mv:
    tap(mv["cx"], mv["cy"]); time.sleep(11)
    ns = parse(dump("more"))
t2 = " | ".join([x["text"] for x in ns if x["text"]])
say(f"  ★最终页: {t2[:340]}")
id_now = None
for n in ns:
    mm = re.search(r"ID[:\s]*(\d{6,})", n["text"])
    if mm:
        id_now = mm.group(1); break
say(f"  ★现在 ID = {id_now}   目标 = {TARGET_ID}")
if id_now == TARGET_ID:
    say("  ★★★ ✅✅✅ 密码登录成功！账号 261014214 跨 run 恢复成立")
elif id_now:
    say(f"  ★★★ ID 不同（{id_now}）→ 登录了别的账号或新建了账号")
else:
    say("  ★★★ 未登录（无 ID）→ 看上面页面原文判断")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  logcat userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
for l in f2.splitlines():
    if any(k in l for k in ("PasswordLogin", "passwordLogin", "isPasswordLogin")):
        say("  " + l[:200])
LOG.close()