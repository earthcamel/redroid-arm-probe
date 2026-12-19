#!/usr/bin/env python3
# drive3.py — 精确按钮匹配（优先 android.widget.Button、排除长文本），走完 Dingtone 引导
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
    parent = {c: p for p in root.iter() for c in p}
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
            x1=x1, y1=y1, x2=x2, y2=y2,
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

def find_button(ns, words):
    # 1) 真 Button 类 + 文本精确命中
    for n in ns:
        if n["cls"] == "Button" and n["enabled"] and n["text"].lower().strip() in words:
            return ("button", n)
    # 2) 任意短文本节点精确等于目标词
    for n in ns:
        t = n["text"].lower().strip()
        if t in words and n["enabled"] and len(t) < 30:
            return ("exact", n)
    # 3) clickable + 短文本（< 30 字）包含目标词
    for n in ns:
        t = (n["text"] + " " + n["desc"]).lower().strip()
        if n["clickable"] and n["enabled"] and len(t) < 30 and any(w in t for w in words):
            return ("short", n)
    # 4) Button 类兜底（任意 enabled Button，排除 Exit/Back）
    for n in ns:
        if n["cls"] == "Button" and n["enabled"]:
            t = n["text"].lower().strip()
            if t not in ("exit", "back", "cancel", "close", "no", "decline"):
                return ("any-button", n)
    return (None, None)

AGREE = {"agree", "confirm", "accept", "ok", "continue", "got it", "allow", "i agree"}
NEXT = {"get started", "go", "go!", "continue", "next", "start", "done", "ok", "got it", "skip", "later"}
PICK = ["search phone number", "nearby area code", "choose a phone number", "pick a new"]

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def summary(tag):
    xml = dump_xml(tag)
    ns = parse(xml)
    texts = [n["text"] for n in ns if n["text"]]
    say(f"=== {tag} nodes={len(ns)} ===")
    say("  " + " | ".join(texts[:15])[:320])
    for n in ns:
        if n["cls"] in ("Button", "CheckBox") or n["clickable"]:
            say(f"    {n['cls']:<14} clk={int(n['clickable'])} chk={int(n['checkable'])}/{int(n['checked'])} "
                f"({n['cx']},{n['cy']}) t='{n['text'][:35]}'")
    return ns, texts

ns, texts = summary("start")
shot("f00.png")

stuck = 0
last = None
for step in range(1, 16):
    xml = dump_xml(f"s{step}")
    ns = parse(xml)
    texts = [n["text"] for n in ns if n["text"]]
    blob = " ".join(texts).lower()
    sig = "|".join(texts[:6])[:150]
    say(f"--- step {step} nodes={len(ns)} :: {sig[:120]}")
    shot(f"f{step:02d}.png")

    if any(w in blob for w in PICK):
        say(">>> 到选号页，停")
        break
    if sig == last:
        stuck += 1
    else:
        stuck = 0
    last = sig
    if stuck >= 4:
        say(">>> 4 步无变化，停")
        break

    # 未勾选 → 点 checkbox 的 clickable 父容器
    cb = next((n for n in ns if n["checkable"]), None)
    if cb is not None and not cb["checked"]:
        p = cb["parent"]
        if p is not None and p.get("clickable") == "true":
            b = p.get("bounds") or ""
            m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", b)
            if m:
                x1, y1, x2, y2 = map(int, m.groups())
                say(f"  CHECK parent ({ (x1+x2)//2 },{ (y1+y2)//2 })")
                tap((x1 + x2) // 2, (y1 + y2) // 2)
                time.sleep(3)
                continue
        say(f"  CHECK self ({cb['cx']},{cb['cy']})")
        tap(cb["cx"], cb["cy"])
        time.sleep(3)
        continue

    kind, b = find_button(ns, AGREE | NEXT)
    if b:
        say(f"  BTN [{kind}] ({b['cx']},{b['cy']}) '{b['text'][:30]}'")
        tap(b["cx"], b["cy"])
        time.sleep(5)
        continue

    say("  swipe")
    swipe(600, 900, 120, 900)
    time.sleep(4)

summary("final")
shot("f99_final.png")
LOG.close()