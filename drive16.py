#!/usr/bin/env python3
# drive16.py — ①GMS 预热 ②查 App 进程里 native .so 是否真加载 ③注册判定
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

# ---------- 1. GMS 预热 ----------
say("=== 1. Play Store 预热 GMS 45s ===")
sh(["logcat", "-c"], 20)
say("  " + sh(["shell", "monkey -p com.android.vending -c android.intent.category.LAUNCHER 1"], 40).strip().replace("\n", " ")[:120])
time.sleep(45)
say("  vending pid: " + (sh(["shell", "pidof com.android.vending"], 20).strip() or "未运行"))
g = sh(["logcat", "-d"], 60)
open(os.path.join(SHOTS, "logcat_gms.txt"), "w").write(g)
k = [l for l in g.splitlines() if any(x in l for x in ("Checkin", "checkin", "device_id", "DroidGuard", "attest", "GServices"))]
say(f"  GMS 关键行 {len(k)}: " + (" / ".join(l[-80:] for l in k[-4:]) if k else "(无)"))
sh(["shell", "am force-stop com.android.vending"], 20)
time.sleep(3)

# ---------- 2. 干净起 Dingtone ----------
say("=== 2. pm clear + Splash ===")
say("  " + sh(["shell", f"pm clear {PKG}"], 40).strip()[:60])
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(20)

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

# ---------- 3. native .so 是否真加载（关键） ----------
say("=== 3. native .so 加载检查 ===")
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
say(f"  pid={pid}")
maps = sh(["shell", f"cat /proc/{pid}/maps"], 60)
open(os.path.join(SHOTS, "maps.txt"), "w").write(maps)
say(f"  maps 行数 {len(maps.splitlines())}")
for lib in ("libJus3Util", "libtzim", "libmmkv", "libmp3lame"):
    hit = [l for l in maps.splitlines() if lib in l]
    say(f"  {lib}: {'✔ ' + hit[0].split()[-1][:120] if hit else '✘ 未映射'}")
sos = sorted({l.split()[-1] for l in maps.splitlines() if ".so" in l and l.split()})
say(f"  .so 总数 {len(sos)}")
say("\n".join("    " + s[:130] for s in sos if "dingtone" in s.lower() or "Jus" in s or "tzim" in s)[:900])

# ---------- 4. 等注册 ----------
say("=== 4. 等注册 60s ===")
for i in range(4):
    time.sleep(15)
    ns = parse(dump_xml(f"w{i}"))
    say(f"  +{(i+1)*15}s: " + " | ".join([x["text"] for x in ns if x["text"]][:6])[:140])

f2 = sh(["logcat", "-d", "--pid", pid], 90)
sv = open(os.path.join(SHOTS, "logcat_full.txt"), "w"); sv.write(f2); sv.close()
reqs = [l.split("OkHttp  : ")[-1][:180] for l in f2.splitlines() if "-->" in l and "END" not in l]
say(f"=== 5. 请求 {len(reqs)} 条 ===")
say("\n".join(reqs[:12]))
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
errs = [l for l in f2.splitlines() if any(k in l for k in ("UnsatisfiedLink", "dlopen", "Jus3", "tzim", "TpClient", "Seal"))]
say("=== native 日志 ===")
say("\n".join(l[:180] for l in errs[-15:]) or "  (无)")

# ---------- 5. Me 页余额 ----------
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(18)
ns = parse(dump_xml("main"))
sk = find(ns, text_sub="skip")
if sk:
    tap(sk["cx"], sk["cy"]); time.sleep(8)
    ns = parse(dump_xml("main2"))
more = find(ns, rid_sub="MoreLayout")
if more:
    tap(more["cx"], more["cy"]); time.sleep(9)
    ns2 = parse(dump_xml("more"))
    txt = " | ".join([x["text"] for x in ns2 if x["text"]])
    say("=== 6. More 页 ===")
    say("  " + txt[:420])
    bal = " ".join([x["text"] for x in ns2 if "Credit" in x["text"] or re.fullmatch(r"\d+\.\d\d", x["text"].strip())])
    say(f"  >>> 余额: {bal or '(未取到)'}")
LOG.close()