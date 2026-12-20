#!/usr/bin/env python3
# drive17.py — 把 WelcomeActivity（邮箱注册/登录页）拉出来，看清表单
# 依据：WelcomeActivity 内有 editEmailEmail / editEmailName / mVerifyEmailBtn / llLoginEmailView
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"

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
            say(f"    {n['cls']:<12} ({n['cx']},{n['cy']}) t='{n['text'][:34]}' rid={n['rid'][-34:]}")
    return ns

# ---------- 0. 干净起 ----------
say("=== 0. pm clear + Splash ===")
say("  " + sh(["shell", f"pm clear {PKG}"], 40).strip()[:60])
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(20)

# 隐私页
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
show("after_priv")

# ---------- 1. 三种方式拉 WelcomeActivity ----------
say("=== 1. 拉 WelcomeActivity ===")
tries = [
    ("直接", [f"am start -n {PKG}/.activity.WelcomeActivity"]),
    ("NEW_TASK", [f"am start -n {PKG}/.activity.WelcomeActivity", "-f", "0x10000000"]),
    ("MAIN/LAUNCHER", ["am start", "-a", "android.intent.action.MAIN", "-c",
                       "android.intent.category.LAUNCHER", "-n", f"{PKG}/.activity.WelcomeActivity"]),
]
got = False
for name, cmd in tries:
    out = sh(["shell"] + cmd, 30)
    say(f"  [{name}] " + out.strip().replace("\n", " ")[:130])
    time.sleep(9)
    ns = parse(dump_xml(f"w_{name}"))
    txt = " ".join([x["text"] for x in ns if x["text"]])
    if txt and ("email" in txt.lower() or "log in" in txt.lower() or "sign up" in txt.lower() or "password" in txt.lower()):
        say(f"  >>> {name} 成功显示: {txt[:220]}")
        got = True
        show(f"welcome_{name}")
        break
    say(f"      显示: {txt[:120] or '(空)'}")

# ---------- 2. 尝试切到邮箱注册 ----------
if got:
    say("=== 2. 找邮箱/注册入口 ===")
    ns = parse(dump_xml("wfinal"))
    for kw in ("email", "sign up", "register", "create", "@"):
        n = find(ns, text_sub=kw)
        if n:
            say(f"  点 '{n['text'][:26]}' ({n['cx']},{n['cy']})")
            tap(n["cx"], n["cy"]); time.sleep(8)
            ns2 = show("email_page")
            ets = [x for x in ns2 if x["cls"] == "EditText"]
            say(f"  输入框 {len(ets)} 个: " + ", ".join(f"({x['cx']},{x['cy']})" for x in ets[:4]))
            break

# ---------- 3. 备选：引导页第三页的 Log In ----------
say("=== 3. 备选：RegisterGuide 里找 Log In 文本 ===")
sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.registerguide.RegisterGuideActivity"], 30)
time.sleep(8)
ns = parse(dump_xml("guide"))
say("  guide 文本: " + " | ".join([x["text"] for x in ns if x["text"]])[:240])
ns_after = parse(dump_xml("guide2"))
say("  guide 节点:")
for n in ns_after:
    say(f"    {n['cls']:<14} clk={int(n['clk'])} ({n['cx']},{n['cy']}) t='{n['text'][:30]}' rid={n['rid'][-30:]}")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 60)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"=== userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))} ===")
LOG.close()