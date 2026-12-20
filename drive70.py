#!/usr/bin/env python3
# drive70.py — Aurora 精确定位启动 → 匿名 → 搜 TextNow → 装（修正 monkey 失效）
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
                        desc=(n.get("content-desc") or ""), clickable=(n.get("clickable")=="true")))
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
    say(f"[{tag}] " + " | ".join([x["text"] or x["desc"] for x in ns if (x["text"] or x["desc"])])[:300])
    return ns

# 1. 装 Aurora
say("=== 1. 下+装 Aurora ===")
hx("rm -f /tmp/aurora.apk")
RAW = "https://raw.githubusercontent.com/earthcamel/redroid-arm-probe/main/aurora_store_77.apk"
EXPECT = 9950822
o = hx(f"for i in 1 2 3; do curl -sL --max-time 300 -C - -o /tmp/aurora.apk '{RAW}'; s=$(stat -c %s /tmp/aurora.apk 2>/dev/null || echo 0); echo $s; [ \"$s\" -ge {EXPECT} ] && break; sleep 5; done; stat -c %s /tmp/aurora.apk", 900)
size = int((o.strip().splitlines() or ["0"])[-1] or 0)
say(f"  size={size} (expect {EXPECT})")
if size < EXPECT:
    say("  ✗ Aurora 仍不完整，终止"); LOG.close(); raise SystemExit
r = adb(["install","-r","-g","/tmp/aurora.apk"], 300)
say("  " + r.strip()[-120:])

# 2. 精确定位 launcher activity
say("=== 2. 查 Aurora 的 launcher activity ===")
d = adb(["shell", f"cmd package resolve-activity --brief {AURORA_PKG}"], 40)
say("  resolve-activity: " + d.strip()[:200])
acts = adb(["shell", f"pm dump {AURORA_PKG} | grep -E 'Activity|activity' | head -30"], 45)
cands = set(re.findall(rf'({re.escape(AURORA_PKG)}/[A-Za-z0-9_.$]+)', acts + d))
say(f"  候选 activity {len(cands)}: {list(cands)[:6]}")

# 3. 启动（多路兜底）
say("=== 3. 启动 Aurora ===")
started = False
for cmd in ([d.strip().split()[-1]] if d.strip() and "/" in d.strip() else []) + list(cands) + [f"{AURORA_PKG}/.ui.main.AuroraActivity", f"{AURORA_PKG}/.MainActivity"]:
    comp = cmd if "/" in cmd else f"{AURORA_PKG}/{cmd}"
    out = adb(["shell", f"am start -W -n {comp}"], 60)
    ok = "Error" not in out and "does not exist" not in out
    say(f"  试 {comp[:60]} → {'OK' if ok else 'fail'} {out.strip().splitlines()[-1][:80] if out.strip() else ''}")
    if ok:
        time.sleep(14)
        cur = adb(["shell","dumpsys activity activities | grep -E 'mResumedActivity'"], 30)
        say("  当前: " + cur.strip()[-120:])
        if AURORA_PKG in cur:
            started = True
            break

ns = show("aur_now")
if not started:
    say("  ✗ Aurora 起不来，先把它自己列出来")
    say("  " + adb(["shell", f"pm list packages {AURORA_PKG}"], 25).strip())

# 4. 匿名登录
say("=== 4. 匿名登录（若在欢迎页）===")
for rnd in range(6):
    ns = parse(dump(f"an{rnd}"))
    txt = " ".join([(x["text"] or "") + " " + (x["desc"] or "") for x in ns])
    b = find(ns, text_sub="anonymous") or find(ns, text_sub="anon") or find(ns, text_sub="skip") \
        or find(ns, text_sub="next") or find(ns, text_sub="continue") or find(ns, text_sub="agree") \
        or find(ns, text_sub="accept") or find(ns, desc_sub="anonymous")
    if b:
        say(f"  点 '{(b['text'] or b['desc'])[:24]}'")
        tap(b["cx"], b["cy"]); time.sleep(9)
        continue
    if "search" in txt.lower() or "games" in txt.lower() or "apps" in txt.lower():
        say("  已在主界面")
        break
    time.sleep(4)
ns = show("aur_main")

# 5. 搜索
say("=== 5. 搜索 TextNow ===")
se = find(ns, cls="EditText") or find(ns, desc_sub="search") or find(ns, text_sub="search")
if se and se["cls"] != "EditText":
    tap(se["cx"], se["cy"]); time.sleep(6)
    ns = parse(dump("se2"))
    se = find(ns, cls="EditText")
if se:
    tap(se["cx"], se["cy"]); time.sleep(1)
    typ("TextNow"); time.sleep(2)
    adb(["shell","input keyevent 66"], 20)
    time.sleep(15)
    ns = show("aur_res")
else:
    say("  ✗ 无搜索框")

# 6. 装 TextNow
say("=== 6. 点 TextNow → 安装 ===")
hit = find(ns, text_sub="textnow")
if hit:
    tap(hit["cx"], hit["cy"]); time.sleep(15)
    ns = show("detail")
    b = find(ns, text_sub="install") or find(ns, desc_sub="install") or find(ns, text_sub="download")
    if b:
        say(f"  点 '{(b['text'] or b['desc'])[:20]}'")
        tap(b["cx"], b["cy"])
        for w in range(20):
            time.sleep(10)
            if TEXTNOW_PKG in adb(["shell", f"pm list packages {TEXTNOW_PKG}"], 25):
                say(f"  ★ TextNow 装上（{(w+1)*10}s）"); break
            if w % 4 == 0:
                say(f"    +{(w+1)*10}s " + " ".join([x["text"] for x in parse(dump(f"in{w}")) if x["text"]])[:120])
    else:
        say("  无 Install 按钮")
else:
    say("  ✗ 无 TextNow 结果")

# 7. 判 PairIP
say("=== 7. 跑 TextNow 判 PairIP ===")
if TEXTNOW_PKG in adb(["shell", f"pm list packages {TEXTNOW_PKG}"], 25):
    say("  installer: " + adb(["shell", f"pm dump {TEXTNOW_PKG} | grep -iE 'installerPackageName|firstInstallTime' | head -3"], 30).strip()[:200])
    adb(["shell","logcat -c"], 20)
    adb(["shell", f"monkey -p {TEXTNOW_PKG} -c android.intent.category.LAUNCHER 1"], 60)
    time.sleep(30)
    pid = adb(["shell", f"pidof {TEXTNOW_PKG}"], 20).strip()
    say(f"  pid={pid or '(空)'}")
    show("tn")
    lg = adb(["logcat","-d"], 70)
    open(os.path.join(SHOTS,"lc_tn2.txt"),"w").write(lg)
    sig=[l for l in lg.splitlines() if any(k in l for k in ("FATAL","AndroidRuntime","pairip","PairIP","Integrity","integrity","attest"))]
    say(f"  PairIP/crash 日志 {len(sig)}:")
    for l in sig[:10]: say("    "+l.strip()[:190])
    say("  ★判: " + ("活了（PairIP 放行）" if pid else "崩/退"))
else:
    say("  TextNow 未安装，无法判")

say("\n=== 收工 ===")
LOG.close()