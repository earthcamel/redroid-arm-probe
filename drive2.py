#!/usr/bin/env python3
# drive2.py — v2: 分离 checkbox / button 查找；全量 dump；XML 留档
import subprocess, re, time, os, shutil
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
        with open(os.path.join(SHOTS, f"u_{tag}.xml"), "w") as f:
            f.write(x)
    return x

def parse(xml):
    out = []
    if "<" not in xml:
        return out
    try:
        root = ET.fromstring(xml[xml.index("<"):])
    except Exception:
        return out
    parent = {c: p for p in root.iter() for c in p}
    for n in root.iter("node"):
        b = n.get("bounds") or ""
        m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", b)
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 - x1 <= 0 or y2 - y1 <= 0:
            continue
        out.append(dict(
            text=(n.get("text") or "").strip(),
            desc=(n.get("content-desc") or "").strip(),
            cls=(n.get("class") or "").split(".")[-1],
            clickable=n.get("clickable") == "true",
            checkable=n.get("checkable") == "true",
            checked=n.get("checked") == "true",
            enabled=n.get("enabled") != "false",
            cx=(x1+x2)//2, cy=(y1+y2)//2, x1=x1, y1=y1, x2=x2, y2=y2,
            raw=n, parent=parent.get(n),
        ))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def swipe(x1, y1, x2, y2, ms=300):
    sh(["shell", f"input swipe {x1} {y1} {x2} {y2} {ms}"], 35)

def shot(name):
    try:
        d = subprocess.run(ADB + ["exec-out", "screencap", "-p"], capture_output=True, timeout=70).stdout
        open(os.path.join(SHOTS, name), "wb").write(d or b"")
        return len(d or b"")
    except Exception:
        return 0

def find_checkbox(ns):
    for n in ns:
        if n["checkable"] and n["enabled"]:
            return n
    return None

def find_button(ns, words, skip_checkbox=True):
    # clickable 且文本命中（排除 checkbox 本身）
    for n in ns:
        if skip_checkbox and n["checkable"]:
            continue
        t = (n["text"] + " " + n["desc"]).lower()
        if n["clickable"] and any(w in t for w in words):
            return ("click-text", n)
    # 文本命中 → 往上找 clickable 祖先（最多 6 层）
    for n in ns:
        if skip_checkbox and n["checkable"]:
            continue
        t = (n["text"] + " " + n["desc"]).lower()
        if any(w in t for w in words):
            p = n["parent"]
            for _ in range(6):
                if p is None:
                    break
                if p.get("clickable") == "true":
                    b = p.get("bounds") or ""
                    m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", b)
                    if m:
                        x1, y1, x2, y2 = map(int, m.groups())
                        return ("click-ancestor", dict(cx=(x1+x2)//2, cy=(y1+y2)//2,
                                                      text=f"anc-of:{n['text'][:30]}",
                                                      cls=(p.get("class") or "").split(".")[-1]))
                p = p.getparent() if hasattr(p, "getparent") else None
                break
    return (None, None)

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s)
    LOG.write(s + "\n")
    LOG.flush()

xml = dump_xml("start")
ns = parse(xml)
say(f"=== START nodes={len(ns)} ===")
for n in ns[:25]:
    say(f"  {n['cls']:<22} clk={int(n['clickable'])} chk={int(n['checkable'])}/{int(n['checked'])} "
        f"({n['x1']},{n['y1']})-({n['x2']},{n['y2']}) text='{n['text'][:45]}'")

AGREE_BTN = ["agree", "confirm", "accept", "ok", "continue", "got it"]
NEXT_BTN = ["get started", "go!", "continue", "next", "ok", "allow", "start", "done"]
PICK = ["search phone", "nearby area code", "choose a phone number"]

stuck = 0
last_sig = None
for step in range(1, 15):
    xml = dump_xml(f"s{step}")
    ns = parse(xml)
    texts = [n["text"] for n in ns if n["text"]]
    sig = "|".join(texts[:8])[:200]
    say(f"--- step {step} nodes={len(ns)} ---")
    say("  " + " | ".join(texts[:15])[:300])
    shot(f"e{step:02d}.png")

    blob = " ".join(texts).lower()
    if any(w in blob for w in PICK):
        say(">>> 到选号页，停")
        break

    if sig == last_sig:
        stuck += 1
    else:
        stuck = 0
    last_sig = sig
    if stuck >= 3:
        say(">>> 连续 3 步无变化，停")
        break

    # 1) 先勾 checkbox（如果还没勾）
    cb = find_checkbox(ns)
    if cb and not cb["checked"]:
        say(f"  CHECK ({cb['cx']},{cb['cy']})")
        tap(cb["cx"], cb["cy"])
        time.sleep(4)
        continue

    # 2) 找按钮
    kind, b = find_button(ns, AGREE_BTN + NEXT_BTN)
    if b:
        say(f"  BTN [{kind}] ({b['cx']},{b['cy']}) '{b.get('text','')}'")
        tap(b["cx"], b["cy"])
        time.sleep(5)
        continue

    # 3) 没按钮 → 滑
    say("  swipe")
    swipe(600, 950, 110, 950)
    time.sleep(4)

say("=== FINAL ===")
xml = dump_xml("final")
ns = parse(xml)
texts = [n["text"] for n in ns if n["text"]]
say("final: " + " | ".join(texts[:25])[:500])
for n in ns[:20]:
    say(f"  {n['cls']:<22} clk={int(n['clickable'])} ({n['x1']},{n['y1']})-({n['x2']},{n['y2']}) text='{n['text'][:40]}'")
shot("e99_final.png")
LOG.close()