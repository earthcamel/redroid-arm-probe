#!/usr/bin/env python3
# drive72.py — 分辨 Aurora "Access denied" 是「IP」还是「匿名账号失效」
#   做法：进 Settings 换匿名账号(Change/Refresh) → 回主页搜索 → 看还拒不拒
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

def hx(cmd, t=400):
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
def typ(s): adb(["shell", f"input text {s}"], 25)

def find(ns, rid_sub=None, text_sub=None, desc_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]: continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower(): continue
        if desc_sub is not None and desc_sub.lower() not in n["desc"].lower(): continue
        if cls and n["cls"] != cls: continue
        return n
    return None

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] or x["desc"] for x in ns if (x["text"] or x["desc"])])[:320])
    return ns

# ---- 装 Aurora（同上一发，repo raw 取）----
say("=== 准备 Aurora ===")
hx("rm -f /tmp/aurora.apk")
o = hx(f"for i in 1 2 3; do curl -sL --max-time 300 -C - -o /tmp/aurora.apk '{RAW}'; s=$(stat -c %s /tmp/aurora.apk 2>/dev/null || echo 0); [ \"$s\" -ge {EXPECT} ] && break; sleep 5; done; stat -c %s /tmp/aurora.apk", 900)
size = int((o.strip().splitlines() or ["0"])[-1] or 0)
say(f"  size={size}")
if size < EXPECT:
    say("  ✗ 包不完整"); LOG.close(); raise SystemExit
say("  install: " + adb(["install","-r","-g","/tmp/aurora.apk"], 300).strip()[-80:])

# ---- 启动到主页 ----
say("=== 启动 ===")
adb(["shell", f"am start -W -n {AURORA_PKG}/.ComposeActivity"], 60)
time.sleep(14)
for rnd in range(6):
    ns = parse(dump(f"w{rnd}"))
    t = " ".join([(x["text"] or "") + " " + (x["desc"] or "") for x in ns])
    b = find(ns, text_sub="skip") or find(ns, text_sub="anonymous") or find(ns, text_sub="next") \
        or find(ns, text_sub="continue") or find(ns, text_sub="accept") or find(ns, text_sub="agree")
    if b:
        say(f"  点 '{(b['text'] or b['desc'])[:20]}'")
        tap(b["cx"], b["cy"]); time.sleep(8)
        continue
    if "search" in t.lower() or "games" in t.lower() or "apps" in t.lower() or "access denied" in t.lower():
        break
    time.sleep(4)
ns = show("home")

denied_before = "access denied" in " ".join([x["text"] for x in ns]).lower()
say(f"  首页是否 Access denied: {denied_before}")

# ---- 进 Settings ----
say("=== 进 Settings 换匿名账号 ===")
st = find(ns, text_sub="settings") or find(ns, desc_sub="settings")
if not st:
    # 可能要先展开抽屉
    mb = find(ns, desc_sub="menu") or find(ns, desc_sub="navigation")
    if mb:
        tap(mb["cx"], mb["cy"]); time.sleep(6)
        ns = parse(dump("drawer"))
        st = find(ns, text_sub="settings")
if st:
    tap(st["cx"], st["cy"]); time.sleep(9)
    ns = show("settings")
    # 找 Anonymous / Account 一项
    an = find(ns, text_sub="anonymous") or find(ns, text_sub="account")
    if an:
        tap(an["cx"], an["cy"]); time.sleep(9)
        ns = show("anon_page")
        # 找 Change / Refresh / 换号
        ch = find(ns, text_sub="change") or find(ns, text_sub="refresh") or find(ns, desc_sub="change") \
             or find(ns, text_sub="log out") or find(ns, text_sub="sign out")
        if ch:
            say(f"  点 '{(ch['text'] or ch['desc'])[:20]}'")
            tap(ch["cx"], ch["cy"]); time.sleep(12)
            show("after_change")
        else:
            say("  匿名页没找到 Change/Refresh 按钮，列出条目：")
            for n in ns[:20]:
                if n["text"] or n["desc"]:
                    say(f"    ({n['cx']},{n['cy']}) '{n['text'] or n['desc']}'")
    else:
        say("  Settings 里没找到 Anonymous/Account")
else:
    say("  没找到 Settings 入口")

# ---- 回主页重试搜索 ----
say("=== 回主页重试 ===")
adb(["shell", f"am start -W -n {AURORA_PKG}/.ComposeActivity"], 60)
time.sleep(12)
ns = show("home2")
t2 = " ".join([x["text"] for x in ns if x["text"]])
denied_after = "access denied" in t2.lower()
say(f"  换号后 Access denied: {denied_after}")

se = find(ns, cls="EditText") or find(ns, desc_sub="search") or find(ns, text_sub="search")
if se:
    if se["cls"] != "EditText":
        tap(se["cx"], se["cy"]); time.sleep(6)
        ns = parse(dump("se"))
        se = find(ns, cls="EditText")
    if se:
        tap(se["cx"], se["cy"]); time.sleep(1)
        typ("TextNow"); time.sleep(2)
        adb(["shell","input keyevent 66"], 20)
        time.sleep(15)
        ns = show("results")
        hit = find(ns, text_sub="textnow")
        say(f"  搜到 TextNow: {bool(hit)}")

# ---- 判词 ----
say("=== ★判 ===")
if denied_before and not denied_after:
    say("  换号后不拒 ⇒ 病根=匿名账号失效（不是 IP），Aurora 路可继续")
elif denied_after:
    say("  换号后仍拒 ⇒ 病根=出口 IP（机房被 Google 判 VPN/Tor），需借住宅腿")
else:
    say("  首页本来就没拒 ⇒ 上一发的 Access denied 可能是瞬时")

say("\n=== 收工 ===")
LOG.close()