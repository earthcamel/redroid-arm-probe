#!/usr/bin/env python3
# drive53.py — 查账号名下到底有没有号：dump private_phone/local_user + 走 ExtendPeriod 页按"发短信/打电话"触发激活
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")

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

def dbdump(label):
    say(f"--- DB {label} ---")
    for tbl in ("private_phone", "local_user", "local_user_data"):
        out = sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from {tbl}'"], 25)
        out = out.strip()
        say(f"  [{tbl}] {out[:400] if out else '(空/无表)'}")
    # 列一下所有表
    tabs = sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db '.tables'"], 25)
    say(f"  所有表: {tabs.strip()[:400]}")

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
say("=== 账号已建 ===")

# ---------- ① 先看本地有没有号 ----------
dbdump("建号后")

# ---------- ② 主界面 Number tab 看号区 ----------
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(12)
ns = parse(dump("main"))
nl = find(ns, rid_sub="FindLayout")
if nl:
    tap(nl["cx"], nl["cy"]); time.sleep(11)
ns = parse(dump("numtab"))
say("Number tab: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])

# ---------- ③ ExtendPeriod 页：按"发短信/打电话"看能否触发号激活 ----------
say("=== ExtendPeriod 页 ===")
sh(["shell", f"am start -n {PKG}/.activity.FreeNumberExtendPeriodActivity"], 30)
time.sleep(11)
ns = parse(dump("ext"))
say("  页: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])

# 先点 Sent a Text
st = find(ns, rid_sub="tv_send_text") or find(ns, text_sub="sent a text")
if st:
    say(f"  点 Sent a Text ({st['cx']},{st['cy']})")
    tap(st["cx"], st["cy"]); time.sleep(12)
    ns2 = parse(dump("aftertext"))
    say("  发短信后: " + " | ".join([x["text"] for x in ns2 if x["text"]])[:260])
    # 可能在 Messages 页，填收件人+内容发一条
    ets = [x for x in ns2 if x["cls"] == "EditText"]
    if ets:
        say(f"  短信页输入框 {len(ets)}")
        tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
        typ("+12025550143"); time.sleep(2)
        ns3 = parse(dump("to"))
        for kw in ("next", "done", "ok", "send", "continue"):
            b = find(ns3, text_sub=kw)
            if b:
                tap(b["cx"], b["cy"]); time.sleep(8); break
        ns3 = parse(dump("msgbody"))
        ets3 = [x for x in ns3 if x["cls"] == "EditText"]
        if ets3:
            tap(ets3[-1]["cx"], ets3[-1]["cy"]); time.sleep(1)
            typ("hi")
            time.sleep(2)
            sb = find(ns3, rid_sub="send") or find(ns3, text_sub="send")
            if sb:
                say("  点发送")
                tap(sb["cx"], sb["cy"]); time.sleep(12)
                ns3 = parse(dump("sent"))
                say("  发送后: " + " | ".join([x["text"] for x in ns3 if x["text"]])[:240])

# 回 ExtendPeriod 点 Extend My Number
sh(["shell", f"am start -n {PKG}/.activity.FreeNumberExtendPeriodActivity"], 30)
time.sleep(9)
ns = parse(dump("ext2"))
say("  回 ExtendPeriod: " + " | ".join([x["text"] for x in ns if x["text"]])[:260])
em = find(ns, rid_sub="tv_keep_number") or find(ns, text_sub="extend my number")
if em:
    say(f"  点 Extend My Number ({em['cx']},{em['cy']})")
    tap(em["cx"], em["cy"]); time.sleep(14)
    ns = parse(dump("afterext"))
    say("  延长结果: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])

# ---------- ④ 再看 DB + 日志 ----------
dbdump("延长尝试后")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
say("  --- FreeNumber/PrivatePhone 相关 ---")
for l in f2.splitlines():
    if any(k in l for k in ("FreeNumber", "freeNumber", "PrivatePhone", "extendFreeNumber", "USNewFreeNumber")):
        say("    " + l[:210])
LOG.close()