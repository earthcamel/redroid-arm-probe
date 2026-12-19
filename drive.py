#!/usr/bin/env python3
# drive.py — 在 redroid 上自动推进 Dingtone 引导流程，每步 dump+截图+打印当前页文字
import subprocess, re, time, sys, os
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

def dump_xml():
    sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
    return sh(["shell", "cat /sdcard/u.xml"], 25)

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
        out.append({
            "text": (n.get("text") or "").strip(),
            "desc": (n.get("content-desc") or "").strip(),
            "cls": (n.get("class") or ""),
            "clickable": n.get("clickable") == "true",
            "checkable": n.get("checkable") == "true",
            "checked": n.get("checked") == "true",
            "enabled": n.get("enabled") != "false",
            "cx": (x1 + x2) // 2, "cy": (y1 + y2) // 2,
            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
            "node": n, "parent": parent.get(n),
        })
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def swipe(x1, y1, x2, y2, ms=300):
    sh(["shell", f"input swipe {x1} {y1} {x2} {y2} {ms}"], 35)

def shot(name):
    p = os.path.join(SHOTS, name)
    try:
        data = subprocess.run(ADB + ["exec-out", "screencap", "-p"],
                              capture_output=True, timeout=70).stdout
        with open(p, "wb") as f:
            f.write(data or b"")
        return len(data or b"")
    except Exception:
        return 0

# 各阶段要点的东西（按优先级）
AGREE_WORDS = ["i've read", "i have read", "agree", "accept"]
NEXT_WORDS  = ["get started", "go!", "go ", "continue", "next", "ok", "allow", "got it", "start"]
PICK_WORDS  = ["nearby", "search phone", "area code"]

def find_target(ns, words):
    # 1) checkbox 本身
    for n in ns:
        if n["checkable"] and n["enabled"]:
            return ("checkbox", n)
    # 2) clickable 且文本命中
    for n in ns:
        t = (n["text"] + " " + n["desc"]).lower()
        if n["clickable"] and any(w in t for w in words):
            return ("clickable-text", n)
    # 3) 文本命中，往上找 clickable 父
    for n in ns:
        t = (n["text"] + " " + n["desc"]).lower()
        if any(w in t for w in words):
            p = n["parent"]
            for _ in range(4):
                if p is None:
                    break
                cb = p.get("clickable") == "true"
                b = p.get("bounds") or ""
                m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", b)
                if cb and m:
                    x1, y1, x2, y2 = map(int, m.groups())
                    return ("parent-clickable", {"cx": (x1+x2)//2, "cy": (y1+y2)//2,
                                                 "text": n["text"][:40], "cls": p.get("class")})
                p = None  # 只往上一层
    return (None, None)

print("=== 当前页面 ===")
xml = dump_xml()
ns = parse(xml)
texts = [n["text"] for n in ns if n["text"]]
print("nodes:", len(ns))
print("texts:", " | ".join(texts[:25])[:500])
shot("d00_start.png")

log = open("/tmp/drive_log.txt", "w")

for step in range(1, 13):
    xml = dump_xml()
    ns = parse(xml)
    texts = [n["text"] for n in ns if n["text"]]
    blob = " ".join(texts).lower()
    line = f"[step {step}] nodes={len(ns)} texts={' | '.join(texts[:18])[:300]}"
    print(line)
    log.write(line + "\n")
    sz = shot(f"d{step:02d}.png")
    log.write(f"  shot_bytes={sz}\n")
    log.flush()

    # 到选号页就停
    if any(w in blob for w in ["search phone number", "nearby area code", "choose a phone number"]):
        print(">>> 已到选号页，停")
        log.write(">>> reached pick page\n")
        break

    words = AGREE_WORDS + NEXT_WORDS + PICK_WORDS
    kind, n = find_target(ns, words)
    if n:
        print(f"  TAP [{kind}] ({n['cx']},{n['cy']}) text='{n.get('text','')}' cls={n.get('cls','')}")
        log.write(f"  tap {kind} {n['cx']},{n['cy']}\n")
        tap(n["cx"], n["cy"])
        time.sleep(5)
        # 勾选后再点一次（有些页面勾完要单独点 Agree 按钮）
        if kind == "checkbox":
            xml2 = dump_xml()
            ns2 = parse(xml2)
            kind2, n2 = find_target(ns2, NEXT_WORDS)
            if n2:
                print(f"  TAP2 [{kind2}] ({n2['cx']},{n2['cy']}) text='{n2.get('text','')}'")
                log.write(f"  tap2 {kind2} {n2['cx']},{n2['cy']}\n")
                tap(n2["cx"], n2["cy"])
                time.sleep(5)
    else:
        # 引导页：滑到下一页
        print("  no button -> swipe")
        log.write("  swipe\n")
        swipe(620, 950, 100, 950)
        time.sleep(4)

print("=== 收尾 dump ===")
xml = dump_xml()
ns = parse(xml)
texts = [n["text"] for n in ns if n["text"]]
print("final texts:", " | ".join(texts[:30])[:600])
shot("d99_final.png")
log.write("final: " + " | ".join(texts[:30])[:600] + "\n")
log.close()