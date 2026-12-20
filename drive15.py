#!/usr/bin/env python3
# drive15.py — 先预热 GMS（启 Play Store 触发 checkin），再启 Dingtone，看是否注册
# 依据：12-18 模拟器上 Me 页有 15.00 Credits（注册赠礼）；我们一直 0.00 → 未注册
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
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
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

# ---------- 0. GMS 现状 ----------
say("=== 0. GMS 现状 ===")
say("gms 包: " + (sh(["shell", "pm list packages | grep -E 'com.google.android.gms|com.android.vending'"], 30).strip().replace("\n", " ") or "无"))
say("gms 服务数: " + sh(["shell", "dumpsys activity services com.google.android.gms 2>/dev/null | grep -c 'ServiceRecord'"], 40).strip())
say("vending 进程: " + (sh(["shell", "pidof com.android.vending"], 20).strip() or "未运行"))

# ---------- 1. 预热 Play Store（触发 GMS checkin） ----------
say("=== 1. 启 Play Store 预热 GMS ===")
sh(["logcat", "-c"], 20)
out = sh(["shell", "monkey -p com.android.vending -c android.intent.category.LAUNCHER 1"], 40)
say("  monkey: " + out.strip().replace("\n", " ")[:140])
time.sleep(45)
say("  vending 进程: " + (sh(["shell", "pidof com.android.vending"], 20).strip() or "未运行"))
check = sh(["logcat", "-d"], 60)
open(os.path.join(SHOTS, "logcat_gms.txt"), "w").write(check)
key = [l for l in check.splitlines() if any(k in l for k in
       ("Checkin", "checkin", "GCM", "register", "Register", "device_id", "GServices",
        "DroidGuard", "attest", "Attestation", "config.fetch", "Setup"))]
say("  GMS 关键行 %d:" % len(key))
say("\n".join(l[:170] for l in key[-20:]) or "  (无)")
# 退出 Play
sh(["shell", "am force-stop com.android.vending"], 20)
time.sleep(3)

# ---------- 2. 干干净净起 Dingtone ----------
say("=== 2. pm clear + Dingtone ===")
say("  " + sh(["shell", f"pm clear {PKG}"], 40).strip()[:80])
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(22)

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
    time.sleep(7)

# ---------- 3. 等注册（观察 90s） ----------
say("=== 3. 等注册 90s ===")
for i in range(5):
    time.sleep(18)
    ns = parse(dump_xml(f"w{i}"))
    say(f"  +{(i+1)*18}s: " + " | ".join([x["text"] for x in ns if x["text"]][:6])[:150])

# ---------- 4. 判定 ----------
say("=== 4. 判定 ===")
pid = sh(["shell", f"pidof {PKG}"], 20).strip().split()
pid = pid[0] if pid else "0"
f2 = sh(["logcat", "-d", "--pid", pid], 90)
save = open(os.path.join(SHOTS, "logcat_full.txt"), "w")
save.write(f2); save.close()
reqs = [l.split("OkHttp  : ")[-1][:185] for l in f2.splitlines() if "-->" in l and "END" not in l]
say(f"  请求 {len(reqs)} 条:")
say("\n".join(reqs[:12]))
us = re.findall(r"userId=(\d+)", f2)
say(f"  userId 集合: {sorted(set(us))}")

# Me 页看余额
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(18)
ns = parse(dump_xml("main"))
sk = find(ns, text_sub="skip")
if sk:
    tap(sk["cx"], sk["cy"]); time.sleep(8)
more = find(ns, rid_sub="MoreLayout") or find(ns, text_sub="More")
if not more:
    ns = parse(dump_xml("main2"))
    more = find(ns, rid_sub="MoreLayout")
if more:
    tap(more["cx"], more["cy"]); time.sleep(9)
    ns2 = parse(dump_xml("more"))
    say("  More 页: " + " | ".join([x["text"] for x in ns2 if x["text"]])[:420])
    say("  >>> 余额行: " + " ".join([x["text"] for x in ns2 if "Credit" in x["text"] or re.fullmatch(r"[\d.]+", x["text"].strip())]))
LOG.close()