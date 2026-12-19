#!/usr/bin/env python3
# drive4.py — ViewFlipper 多策略滑动 + 到选号页后继续选号
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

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
        out.append(dict(
            text=(n.get("text") or "").strip(),
            desc=(n.get("content-desc") or "").strip(),
            cls=(n.get("class") or "").split(".")[-1],
            clickable=n.get("clickable") == "true",
            checkable=n.get("checkable") == "true",
            checked=n.get("checked") == "true",
            enabled=n.get("enabled") != "false",
            cx=(x1 + x2) // 2, cy=(y1 + y2) // 2,
            x1=x1, y1=y1, x2=x2, y2=y2, raw=n,
        ))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def swipe(x1, y1, x2, y2, ms):
    sh(["shell", f"input touchscreen swipe {x1} {y1} {x2} {y2} {ms}"], 40)

def key(code):
    sh(["shell", f"input keyevent {code}"], 20)

def shot(name):
    try:
        d = subprocess.run(ADB + ["exec-out", "screencap", "-p"], capture_output=True, timeout=70).stdout
        open(os.path.join(SHOTS, name), "wb").write(d or b"")
        return len(d or b"")
    except Exception:
        return 0

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def snap(tag):
    ns = parse(dump_xml(tag))
    texts = [n["text"] for n in ns if n["text"]]
    return ns, texts

# ---------- 阶段判定 ----------
def is_privacy(texts):
    b = " ".join(texts).lower()
    return "privacy" in b and "agree" in b

def is_pick(texts):
    b = " ".join(texts).lower()
    return any(k in b for k in ["search phone number", "nearby area code", "choose a phone number"])

def is_guide(texts):
    b = " ".join(texts).lower()
    keys = ["low cost calls", "exclusive numbers", "local number", "get started",
            "second phone", "free", "welcome to dingtone"]
    return any(k in b for k in keys)

def is_plans(texts):
    b = " ".join(texts).lower()
    return any(k in b for k in ["credits", "view plans", "purchase", "$", "per year", "reserved"])

# ---------- 动作 ----------
def click_checkbox_or_agree(ns):
    cb = next((n for n in ns if n["checkable"]), None)
    if cb is not None and not cb["checked"]:
        say(f"  CHECK ({cb['cx']},{cb['cy']})")
        tap(cb["cx"], cb["cy"]); time.sleep(3); return True
    btn = next((n for n in ns if n["cls"] == "Button" and n["enabled"]
                and n["text"].lower() in ("agree", "confirm", "accept", "ok", "continue")), None)
    if btn:
        say(f"  AGREE BTN ({btn['cx']},{btn['cy']})")
        tap(btn["cx"], btn["cy"]); time.sleep(6); return True
    return False

SWIPE_PLANS = [
    (620, 600, 100, 600, 250),
    (620, 600, 100, 600, 800),
    (620, 1100, 100, 1100, 600),
    (620, 380, 100, 380, 400),
]

def advance_guide(ns, texts, tag):
    """ViewFlipper 无按钮 → 多策略滑动，直到页面变化"""
    base = "|".join(texts[:5])[:120]
    for i, (a, b, c, d, ms) in enumerate(SWIPE_PLANS, 1):
        say(f"  swipe#{i} ({a},{b})->({c},{d}) {ms}ms")
        swipe(a, b, c, d, ms)
        time.sleep(4)
        ns2, t2 = snap(f"{tag}_w{i}")
        if "|".join(t2[:5])[:120] != base:
            say(f"  >>> 页面变了 (swipe#{i})")
            return ns2, t2
    say("  swipe 全无效，试 DPAD_RIGHT")
    key(22); time.sleep(4)
    ns3, t3 = snap(f"{tag}_dp")
    if "|".join(t3[:5])[:120] != base:
        say("  >>> DPAD 生效")
        return ns3, t3
    return ns, texts

# ---------- 主流程 ----------
ns, texts = snap("start")
say(f"=== START nodes={len(ns)} ===")
say("  " + " | ".join(texts[:12])[:300])
shot("g00.png")

for step in range(1, 26):
    ns, texts = snap(f"s{step}")
    blob = " ".join(texts).lower()
    say(f"--- step {step} nodes={len(ns)} :: " + " | ".join(texts[:6])[:150])
    shot(f"g{step:02d}.png")

    if is_privacy(texts):
        say("  [隐私页]")
        if not click_checkbox_or_agree(ns):
            say("  找不到 Agree/checkbox")
        continue

    if is_pick(texts):
        say(">>> 已到选号页")
        break

    if is_plans(texts) and "reserved" in blob:
        say(">>> 到 Lock/reserved 页（付费墙前）")
        break

    if is_guide(texts):
        say("  [引导页 ViewFlipper] → 滑动")
        ns, texts = advance_guide(ns, texts, f"s{step}")
        # 引导页里若有 Get Started / GO 按钮，优先点
        btn = next((n for n in ns if n["cls"] == "Button" and n["enabled"]
                    and n["text"].lower() in ("get started", "go", "next", "start", "ok", "continue")), None)
        if btn:
            say(f"  GUIDE BTN ({btn['cx']},{btn['cy']}) '{btn['text']}'")
            tap(btn["cx"], btn["cy"]); time.sleep(6)
        continue

    # 其他页面：找任意前进按钮
    btn = next((n for n in ns if n["cls"] == "Button" and n["enabled"]
                and n["text"].lower() not in ("exit", "back", "cancel", "close", "no", "decline")), None)
    if btn:
        say(f"  ANY BTN ({btn['cx']},{btn['cy']}) '{btn['text']}'")
        tap(btn["cx"], btn["cy"]); time.sleep(5)
        continue
    say("  未知页 → swipe")
    swipe(620, 600, 100, 600, 500)
    time.sleep(4)

# ---------- 选号页：点 Nearby + 记录号码 ----------
ns, texts = snap("pick")
if is_pick(texts):
    say("=== 选号页动作 ===")
    for n in ns:
        if n["clickable"] or n["text"]:
            say(f"    {n['cls']:<14} clk={int(n['clickable'])} ({n['cx']},{n['cy']}) t='{n['text'][:30]}'")
    near = next((n for n in ns if "nearby" in n["text"].lower()), None)
    if near:
        say(f"  TAP Nearby ({near['cx']},{near['cy']})")
        tap(near["cx"], near["cy"]); time.sleep(8)
        ns2, t2 = snap("nearby")
        say("  nearby page: " + " | ".join(t2[:20])[:400])
        shot("g_nearby.png")
        nums = [t for t in t2 if re.search(r"\(\d{3}\)\s*\d{3}-\d{4}", t)]
        say(f"  号码数={len(nums)}: {nums[:8]}")

say("=== FINAL ===")
ns, texts = snap("final")
say("final: " + " | ".join(texts[:20])[:420])
for n in ns:
    if n["clickable"] or n["cls"] in ("Button", "CheckBox", "EditText"):
        say(f"    {n['cls']:<14} clk={int(n['clickable'])} ({n['cx']},{n['cy']}) t='{n['text'][:35]}'")
shot("g99_final.png")
LOG.close()