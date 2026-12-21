#!/usr/bin/env python3
# drive73.py — 点主页 "Anonymous" 那行（不是 Settings）→ 看弹窗 → 换匿名号 → 重试
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
AURORA_PKG = "com.aurora.store"
RAW = "https://raw.githubusercontent.com/earthcamel/redroid-arm-probe/main/aurora_store_77.apk"
EXPECT = 9950822

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def adb(a, t=180):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def hx(cmd, t=420):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def dump(tag):
    x = ""
    for _ in range(4):
        adb(["shell", "uiautomator dump /sdcard/u.xml"], 45)
        x = adb(["shell", "cat /sdcard/u.xml"], 25)
        if "<" in x and "node" in x: break
        time.sleep(2)
    if "<" in x and "</hierarchy>" not in x: x = ""
    if "<" in x: open(os.path.join(SHOTS, f"u_{tag}.xml"), "w").write(x)
    return x

def parse(xml):
    out = []
    if "<" not in xml: return out
    try: root = ET.fromstring(xml[xml.index("<"):])
    except Exception: return out
    for n in root.iter("node"):
        b = n.get("bounds") or ""
        m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", b)
        if not m: continue
        x1,y1,x2,y2 = map(int, m.groups())
        if x2<=x1 or y2<=y1: continue
        out.append(dict(text=(n.get("text") or "").strip(), rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1+x2)//2, cy=(y1+y2)//2,
                        desc=(n.get("content-desc") or "")))
    return out

def tap(x,y): adb(["shell", f"input tap {x} {y}"], 25)
def back(): adb(["shell","input keyevent 4"], 20)

def find(ns, rid_sub=None, text_sub=None, desc_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]: continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower(): continue
        if desc_sub is not None and desc_sub.lower() not in n["desc"].lower(): continue
        if cls and n["cls"] != cls: continue
        return n
    return None

def show(tag, detail=False):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] or x["desc"] for x in ns if (x["text"] or x["desc"])])[:320])
    if detail:
        for n in ns:
            if n["text"] or n["desc"]:
                say(f"    ({n['cx']},{n['cy']}) [{n['cls']}] '{(n['text'] or n['desc'])[:40]}'")
    return ns

# ---- 装 + 起 ----
say("=== 装 Aurora ===")
hx("rm -f /tmp/aurora.apk")
o = hx(f"for i in 1 2 3; do curl -sL --max-time 300 -C - -o /tmp/aurora.apk '{RAW}'; s=$(stat -c %s /tmp/aurora.apk 2>/dev/null || echo 0); [ \"$s\" -ge {EXPECT} ] && break; sleep 5; done; stat -c %s /tmp/aurora.apk", 900)
size = int((o.strip().splitlines() or ["0"])[-1] or 0)
say(f"  size={size}")
if size < EXPECT:
    LOG.close(); raise SystemExit
say("  " + adb(["install","-r","-g","/tmp/aurora.apk"], 300).strip()[-60:])

say("=== 起到主页 ===")
adb(["shell", f"am start -W -n {AURORA_PKG}/.ComposeActivity"], 60)
time.sleep(14)
for rnd in range(6):
    ns = parse(dump(f"w{rnd}"))
    t = " ".join([(x["text"] or "") + " " + (x["desc"] or "") for x in ns])
    b = find(ns, text_sub="skip") or find(ns, text_sub="anonymous") or find(ns, text_sub="next") \
        or find(ns, text_sub="continue") or find(ns, text_sub="accept")
    if b and rnd < 4:
        tap(b["cx"], b["cy"]); time.sleep(8); continue
    if "settings" in t.lower() or "access denied" in t.lower():
        break
    time.sleep(4)
ns = show("home", detail=True)

# ---- 关键：点主页那行 Anonymous ----
say("=== 点主页 'Anonymous' 那行 ===")
an = find(ns, text_sub="anonymous")
if not an:
    say("  没找到 Anonymous 文本，尝试点顶栏账户区")
else:
    say(f"  点 ({an['cx']},{an['cy']}) 'Anonymous'")
    tap(an["cx"], an["cy"]); time.sleep(9)
    ns2 = show("anon_sheet", detail=True)
    # 弹窗里找 Change / 换一个 / Logout
    act = find(ns2, text_sub="change") or find(ns2, text_sub="switch") or find(ns2, text_sub="logout") \
        or find(ns2, text_sub="log out") or find(ns2, text_sub="sign out") or find(ns2, text_sub="retry")
    if act:
        say(f"  点 '{(act['text'] or act['desc'])[:24]}'")
        tap(act["cx"], act["cy"]); time.sleep(14)
        show("after_act", detail=True)
    else:
        say("  弹窗里没有 Change/Logout，列出的都是什么：见上")

# ---- 回主页看还拒不拒 ----
say("=== 回主页重判 ===")
adb(["shell", f"am start -W -n {AURORA_PKG}/.ComposeActivity"], 60)
time.sleep(14)
ns3 = show("home3")
t3 = " ".join([x["text"] for x in ns3 if x["text"]])
denied = "access denied" in t3.lower()
on_home = ("search" in t3.lower()) or ("games" in t3.lower()) or ("apps" in t3.lower()) or ("access denied" in t3.lower())
say(f"  在主页? {on_home} / 仍 Access denied? {denied}")

# ---- 若能搜，搜 TextNow ----
if on_home and not denied:
    say("=== 搜索 TextNow ===")
    se = find(ns3, cls="EditText") or find(ns3, desc_sub="search") or find(ns3, text_sub="search")
    if se and se["cls"] != "EditText":
        tap(se["cx"], se["cy"]); time.sleep(6)
        ns3 = parse(dump("se"))
        se = find(ns3, cls="EditText")
    if se:
        tap(se["cx"], se["cy"]); time.sleep(1)
        adb(["shell", f"input text TextNow"], 20); time.sleep(2)
        adb(["shell","input keyevent 66"], 20)
        time.sleep(16)
        ns4 = show("results")
        say(f"  结果里有 TextNow: {bool(find(ns4, text_sub='textnow'))}")
    else:
        say("  没搜到搜索框")

say("\n=== ★判 ===")
if denied:
    say("  换号后仍 Access denied ⇒ 病根=出口IP(机房被Google判VPN/Tor)，非账号")
else:
    say("  现在没被拒 ⇒ 可能是匿名账号问题，往下走")
say("\n=== 收工 ===")
LOG.close()