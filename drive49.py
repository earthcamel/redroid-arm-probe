#!/usr/bin/env python3
# drive49.py — 不做注册！直接用已注册号码 701-997-6600 走 Sign Up 页，看是否认得账号并走密码登录
# 目的：验证 g44 建的那个账号(261014214)能否用 密码 Dingtone2024 登录回来 → 账号持久化判据
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
NEWPW = os.environ.get("DT_PW", "Dingtone2024")
TARGET_ID = os.environ.get("TARGET_ID", "261014214")   # g44 建的账号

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
            say(f"    {n['cls']:<10} ({n['cx']},{n['cy']}) t='{n['text'][:26]}' rid={n['rid'][-30:]}")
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

say(f"目标: 用号码 {PHONE[:3]}**** 登录 g44 的账号 ID={TARGET_ID}，密码长度={len(NEWPW)}")

# ---------- 干净启动 ----------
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

# 拉 WelcomeActivity，找 Sign Up / 登录页
for rnd in range(6):
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(9)
    ns = parse(dump(f"w{rnd}"))
    low = " ".join([x["text"] for x in ns if x["text"]]).lower()
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns = parse(dump(f"w{rnd}b"))
        low = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if "sign up" in low or "phone number" in low:
        break

ns = show("entry")

# ★先试：引导页/signup 页有没有 Log In / Already have account
li = find(ns, text_sub="log in") or find(ns, text_sub="sign in") or find(ns, text_sub="already")
if li:
    say(f"  ★发现登录入口 '{li['text'][:22]}' → 点")
    tap(li["cx"], li["cy"]); time.sleep(10)
    ns = show("loginpage")

# ★核心：把已注册号码填进 Sign Up 页，看服务端是否认出老账号
ed = find(ns, rid_sub="signup_login_phone_number_area") or find(ns, cls="EditText")
if ed:
    say(f"  填已注册号码 {PHONE[:3]}**** 后 Continue（看是否认出老账号）")
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    typ(PHONE); time.sleep(2)
    ns = parse(dump("phonein"))
    say("  填后: " + " | ".join([x["text"] for x in ns if x["text"]])[:180])
    cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
    if cont:
        tap(cont["cx"], cont["cy"])
        time.sleep(12)
    ns = show("after_phone")

    t = " ".join([x["text"] for x in ns if x["text"]])
    low = t.lower()

    # 分支1：出现密码框 → 老账号，走密码登录
    ets = [x for x in ns if x["cls"] == "EditText"]
    pw_ed = find(ns, rid_sub="password") or find(ns, text_sub="password")
    if pw_ed or (len(ets) >= 1 and ("password" in low or "sign in" in low or "welcome back" in low)):
        say(f"  ★★ 认出老账号！密码框 {len(ets)} 个 → 填密码登录")
        target = None
        for e in ets:
            target = e; break
        if target:
            tap(target["cx"], target["cy"]); time.sleep(1)
            typ(NEWPW); time.sleep(2)
        ns2 = parse(dump("pwfilled"))
        for kw in ("log in", "sign in", "continue", "ok", "done", "submit"):
            b = find(ns2, text_sub=kw)
            if b:
                say(f"  点 '{b['text'][:14]}'")
                tap(b["cx"], b["cy"]); time.sleep(18)
                break
        ns = show("after_pw")

    # 分支2：仍要验证码 → 打印原文，说明没认出老账号
    elif "access code" in low or "verification" in low or "sms" in low:
        say("  ✗ 仍要求短信验证码 → 服务端没把该号认成可密码登录的老账号")
        say(f"     页面原文: {t[:260]}")
    else:
        say(f"  页面: {t[:260]}")

    # 收尾：不管哪条，看看进没进主界面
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
    say(f"  ★最终页: {t2[:320]}")
    id_now = None
    for n in ns:
        mm = re.search(r"ID[:\s]*(\d{6,})", n["text"])
        if mm:
            id_now = mm.group(1); break
    say(f"  ★现在账号 ID = {id_now}   目标 ID = {TARGET_ID}")
    if id_now == TARGET_ID:
        say("  ★★★ 判定: ✅✅✅ 密码登录成功，账号跨 run 恢复成立！")
    elif id_now:
        say(f"  ★★★ 判定: ID 不同（{id_now} vs {TARGET_ID}）→ 未恢复目标账号")
    else:
        say("  ★★★ 判定: 未登录（无 ID）")
else:
    say("  !! 没找到手机号输入框")
    show("nostart")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  logcat userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
LOG.close()