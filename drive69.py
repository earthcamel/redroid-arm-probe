#!/usr/bin/env python3
# drive69.py — ★F-Droid拿Aurora → redroid装 → 匿名 → 从Play拉TextNow原包 → 判PairIP
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
AURORA_URL = "https://f-droid.org/repo/com.aurora.store_77.apk"
AURORA_PKG = "com.aurora.store"
TEXTNOW_PKG = "com.enflick.android.TextNow"

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def adb(a, t=180):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def hx(cmd, t=300):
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
        if not m: continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 <= x1 or y2 <= y1: continue
        out.append(dict(text=(n.get("text") or "").strip(), rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1+x2)//2, cy=(y1+y2)//2,
                        desc=(n.get("content-desc") or "")))
    return out

def tap(x, y): adb(["shell", f"input tap {x} {y}"], 25)
def typ(s): adb(["shell", f"input text {s}"], 25)

def find(ns, rid_sub=None, text_sub=None, cls=None, desc_sub=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]: continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower(): continue
        if desc_sub is not None and desc_sub.lower() not in n["desc"].lower(): continue
        if cls and n["cls"] != cls: continue
        return n
    return None

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] or x["desc"] for x in ns if (x["text"] or x["desc"])])[:280])
    return ns

# ---------- 1. 拿 Aurora ----------
say("=== 1. 从 F-Droid 下 Aurora ===")
hx("rm -f /tmp/aurora.apk")
out = hx(f"curl -sL --max-time 180 -o /tmp/aurora.apk '{AURORA_URL}'; stat -c %s /tmp/aurora.apk 2>/dev/null || echo 0", 220)
size = (out.strip().splitlines() or ["0"])[-1].strip()
head = hx("head -c 4 /tmp/aurora.apk 2>/dev/null | xxd -p", 30).strip()
say(f"  size={size} head={head}")
if not head.startswith("504b"):
    say("  ✗ Aurora 下载失败，终止"); LOG.close(); raise SystemExit

# ---------- 2. 装 Aurora ----------
say("=== 2. 装 Aurora ===")
r = adb(["install", "-r", "-g", "/tmp/aurora.apk"], 300)
say("  " + r.strip()[-200:])
if "Success" not in r:
    say("  ✗ 装失败"); LOG.close(); raise SystemExit

# ---------- 3. 起 Aurora，匿名登录 ----------
say("=== 3. 启动 Aurora（匿名）===")
adb(["shell", "logcat -c"], 20)
adb(["shell", f"monkey -p {AURORA_PKG} -c android.intent.category.LAUNCHER 1"], 60)
time.sleep(18)
ns = show("aur0")

# 可能弹"检查更新/欢迎"页，找 Anonymous
clicked = False
for rnd in range(6):
    ns = parse(dump(f"aur{rnd}b"))
    t = " ".join([x["text"] for x in ns if x["text"]])
    # 匿名按钮
    b = find(ns, text_sub="anonymous") or find(ns, text_sub="skip") or find(ns, text_sub="continue") \
        or find(ns, text_sub="i agree") or find(ns, text_sub="accept")
    if b:
        say(f"  点 '{b['text'][:24]}'")
        tap(b["cx"], b["cy"]); time.sleep(10)
        clicked = True
        continue
    if "search" in t.lower() or "apps" in t.lower() or "games" in t.lower():
        say("  已进主界面")
        break
    time.sleep(4)
ns = show("aur_main")

# ---------- 4. 搜索 TextNow ----------
say("=== 4. 搜索 TextNow ===")
se = None
for n in ns:
    if n["cls"] == "EditText":
        se = n; break
if not se:
    sb = find(ns, desc_sub="search") or find(ns, text_sub="search")
    if sb:
        tap(sb["cx"], sb["cy"]); time.sleep(6)
        ns = parse(dump("aur_se"))
        for n in ns:
            if n["cls"] == "EditText":
                se = n; break
if se:
    tap(se["cx"], se["cy"]); time.sleep(1)
    typ("TextNow"); time.sleep(2)
    adb(["shell", "input keyevent 66"], 20)   # Enter
    time.sleep(14)
    ns = show("aur_res")
else:
    say("  ✗ 没找到搜索框")

# ---------- 5. 点 TextNow 结果 ----------
say("=== 5. 点结果 → 下载安装 ===")
hit = None
for n in ns:
    txt = (n["text"] or "") + " " + (n["desc"] or "")
    if "textnow" in txt.lower():
        hit = n; break
if hit:
    say(f"  点 '{hit['text'][:30]}'")
    tap(hit["cx"], hit["cy"]); time.sleep(14)
    ns = show("aur_detail")
    inst = find(ns, text_sub="install") or find(ns, desc_sub="install") or find(ns, text_sub="download")
    if inst:
        say(f"  点 '{inst['text'][:20]}'")
        tap(inst["cx"], inst["cy"])
        # 等下载安装
        for w in range(18):
            time.sleep(10)
            pk = adb(["shell", f"pm list packages {TEXTNOW_PKG}"], 25)
            if TEXTNOW_PKG in pk:
                say(f"  ★ TextNow 已装上（{(w+1)*10}s）")
                break
            if w % 3 == 0:
                nsx = parse(dump(f"aur_inst{w}"))
                say(f"    +{(w+1)*10}s: " + " ".join([x["text"] for x in nsx if x["text"]])[:140])
    else:
        say("  详情页没找到 Install 按钮")
else:
    say("  ✗ 结果里没有 TextNow")

# ---------- 6. 装上了就跑，判 PairIP ----------
say("=== 6. 跑 TextNow，判 PairIP ===")
pk = adb(["shell", f"pm list packages {TEXTNOW_PKG}"], 25)
say("  包在? " + ("YES" if TEXTNOW_PKG in pk else "NO"))
if TEXTNOW_PKG in pk:
    say("  installer: " + adb(["shell", f"pm dump {TEXTNOW_PKG} | grep -i installerPackageName | head -2"], 30).strip())
    adb(["shell", "logcat -c"], 20)
    adb(["shell", f"monkey -p {TEXTNOW_PKG} -c android.intent.category.LAUNCHER 1"], 60)
    time.sleep(28)
    pid = adb(["shell", f"pidof {TEXTNOW_PKG}"], 20).strip()
    say(f"  pid={pid or '(空)'}")
    ns = show("tn_ui")
    lg = adb(["logcat", "-d"], 70)
    open(os.path.join(SHOTS, "lc_textnow.txt"), "w").write(lg)
    sig = [l for l in lg.splitlines() if any(k in l for k in
           ("FATAL","AndroidRuntime","pairip","PairIP","Integrity","integrity","attest"))]
    say(f"  crash/PairIP 日志 {len(sig)} 条:")
    for l in sig[:10]:
        say("    " + l.strip()[:190])
    say("  ★判: " + ("活了（PairIP 放行！）" if pid else "崩/退"))

say("\n=== 收工 ===")
LOG.close()