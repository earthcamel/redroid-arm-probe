#!/usr/bin/env python3
# aurora_drive.py — install-stage driver for Aurora Store 4.7 (onboarding wizard + search)
import subprocess, time, re, sys

S = "127.0.0.1:5555"
ADB = ["adb", "-s", S]

def sh_cmd(args, t=30, tag="c"):
    out = f"/tmp/_ao_{tag}.txt"
    try:
        with open(out, "wb") as f:
            p = subprocess.Popen(["timeout", "-k", "3", str(t)] + [str(a) for a in args],
                                 stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            try:
                p.wait(timeout=t + 15)
            except subprocess.TimeoutExpired:
                p.kill()
                try:
                    p.wait(timeout=5)
                except Exception:
                    pass
    except Exception as e:
        return f"__EXC__ {e}"
    try:
        return open(out, encoding="utf-8", errors="ignore").read().strip()
    except Exception:
        return ""

def dump(tag):
    return sh_cmd(ADB + ["shell", f"uiautomator dump /sdcard/a_{tag}.xml >/dev/null 2>&1; cat /sdcard/a_{tag}.xml"], 40, tag)

def nodes(x):
    out = []
    for m in re.finditer(r'<node[^>]*>', x):
        n = m.group(0)
        t = re.search(r'text="([^"]*)"', n); d = re.search(r'content-desc="([^"]*)"', n)
        rid = re.search(r'resource-id="([^"]*)"', n)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
        cl = 'clickable="true"' in n
        cx = cy = None
        if b:
            cx = (int(b.group(1)) + int(b.group(3))) // 2
            cy = (int(b.group(2)) + int(b.group(4))) // 2
        out.append(dict(text=(t.group(1) if t else '')[:60], desc=(d.group(1) if d else '')[:40],
                        rid=(rid.group(1) if rid else '')[-40:], click=cl, cx=cx, cy=cy, raw=n))
    return out

def show(tag, x):
    ns = nodes(x)
    print(f"--- {tag}: {len(ns)} nodes", flush=True)
    for n in ns:
        if n['text'] or n['desc'] or n['click']:
            print("   t=%r d=%r rid=%s click=%s at=%s" % (n['text'], n['desc'], n['rid'], n['click'], (n['cx'], n['cy'])), flush=True)
    return ns

def tap(x, y):
    sh_cmd(ADB + ["shell", f"input tap {x} {y}"], 20, "tap")

NEXT = ('Next', 'Continue', 'Skip', 'Accept', 'Agree', 'Got it', 'Done', 'Allow', 'OK', 'Agree & Continue', 'Finish')

def main():
    print("fs:", sh_cmd(ADB + ["shell", "am force-stop com.aurora.store"], 20, "fs"), flush=True)
    print("am:", sh_cmd(ADB + ["shell", "am start -n com.aurora.store/com.aurora.store.MainActivity"], 30, "st")[:200], flush=True)
    time.sleep(10)

    for i in range(12):
        x = dump(f"w{i}")
        ns = show(f"w{i}", x)
        tgt = None
        for n in ns:
            if n['text'] in NEXT or n['desc'] in NEXT:
                tgt = n
                break
        if tgt is None:
            break
        print("tap", tgt['text'], tgt['cx'], tgt['cy'], flush=True)
        tap(tgt['cx'], tgt['cy'])
        time.sleep(5)

    # login chooser: tap Anonymous (no Google account); retry if token dispenser says Access denied
    for attempt in range(1, 6):
        tag = f"l{attempt}"
        x = dump(tag); ns = show(tag, x)
        blob = ' '.join([n['text'] for n in ns])
        if 'Access denied' in blob:
            print('access denied (attempt %d), wait 30s' % attempt, flush=True)
            time.sleep(30)
        anon = None
        for n in ns:
            if n['text'] == 'Anonymous' or n['desc'] == 'Anonymous':
                anon = n; break
        if anon is None:
            break
        print('tap Anonymous', anon['cx'], anon['cy'], flush=True)
        tap(anon['cx'], anon['cy']); time.sleep(12)

    # main screen: try tap search field
    x = dump("s0"); ns = show("s0", x)
    sfield = None
    for n in ns:
        hay = (n['text'] + ' ' + n['desc'] + ' ' + n['rid']).lower()
        if 'search' in hay:
            sfield = n
            break
    if sfield:
        print("search field:", sfield['text'], sfield['desc'], sfield['rid'], flush=True)
        tap(sfield['cx'], sfield['cy']); time.sleep(3)
        x = dump("s1"); show("s1", x)
        print("type:", sh_cmd(ADB + ["shell", "input text Talkatone"], 20, "tx")[:100], flush=True)
        time.sleep(2)
        sh_cmd(ADB + ["shell", "input keyevent 66"], 20, "en")
        time.sleep(6)
        x = dump("s2"); show("s2", x)
    else:
        print("no search field found", flush=True)

    print("top:", sh_cmd(ADB + ["shell", "dumpsys activity activities | grep -E 'topResumedActivity' | head -3"], 30, "top")[:300], flush=True)

if __name__ == "__main__":
    main()
