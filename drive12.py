#!/usr/bin/env python3
# drive12.py — 不再跳过引导：走 RegisterGuideActivity → Get Started → 国家 → 选号页
# 假设：Get Started 这一步才触发设备注册（userId）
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
        out.append(dict(text=(n.get("text") or "").strip(),
                        rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1],
                        clk=n.get("clickable") == "true",
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2,
                        x1=x1, y1=y1, x2=x2, y2=y2))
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

def sig(ns):
    return " | ".join([x["text"] for x in ns if x["text"]])[:200]

# ---------- 0. 从零开始：pm clear 造真首次安装 ----------
say("=== 0. pm clear（造真首次安装）===")
say("  " + sh(["shell", f"pm clear {PKG}"], 40).strip()[:120])
sh(["logcat", "-c"], 20)
time.sleep(3)

# ---------- 1. 正常入口 SplashActivity ----------
say("=== 1. SplashActivity（正常入口）===")
say("  " + sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30).strip()[:140])
time.sleep(22)

# ---------- 2. 隐私页 ----------
for rnd in range(3):
    ns = parse(dump_xml(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    say(f"  [{rnd}] " + sig(ns))
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service")
    ag = find(ns, rid_sub="btn_agree")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(7)

# ---------- 3. 引导页：多策略滑/翻到最后一页 ----------
say("=== 2. RegisterGuide 引导页翻页 ===")
plans = [
    ("swipe 250ms", lambda: sh(["shell", "input swipe 950 1800 150 1800 250"], 30)),
    ("swipe 600ms", lambda: sh(["shell", "input touchscreen swipe 950 1800 150 1800 600"], 30)),
    ("swipe 中区", lambda: sh(["shell", "input swipe 950 1200 150 1200 300"], 30)),
    ("DPAD_RIGHT", lambda: sh(["shell", "input keyevent 22"], 20)),
    ("点右边缘", lambda: tap(660, 1000)),
    ("swipe 顶部", lambda: sh(["shell", "input swipe 900 600 200 600 300"], 30)),
]
done = False
for pi in range(8):
    ns = parse(dump_xml(f"gd{pi}"))
    s = sig(ns)
    say(f"  [gd{pi}] " + s[:150])
    low = s.lower()
    # 到最后一页 / 出现 Get Started / Log In
    gs = find(ns, text_sub="get started") or find(ns, text_sub="log in") or find(ns, text_sub="sign up")
    if gs:
        say(f"  >>> 出现 '{gs['text'][:22]}' ({gs['cx']},{gs['cy']}) → 点它")
        tap(gs["cx"], gs["cy"]); done = True
        time.sleep(12)
        break
    if "log in" in low or "get started" in low:
        done = True
        break
    name, fn = plans[pi % len(plans)]
    say(f"    动作: {name}")
    fn()
    time.sleep(4)

# ---------- 4. Get Started 之后：国家 → GO → 选号页 ----------
say("=== 3. Get Started 之后 ===")
for rnd in range(1, 10):
    ns = parse(dump_xml(f"after{rnd}"))
    s = sig(ns)
    say(f"  [a{rnd}] " + s[:170])
    low = s.lower()

    # 国家选择
    us = find(ns, text_sub="united states") or find(ns, text_sub="(+1)")
    if us and "welcome" not in low:
        say(f"    点国家 '{us['text'][:20]}'")
        tap(us["cx"], us["cy"]); time.sleep(10); continue
    # GO!
    go = find(ns, rid_sub="continue_click") or find(ns, text_sub="go!")
    if go:
        say(f"    点 GO! ({go['cx']},{go['cy']})")
        tap(go["cx"], go["cy"]); time.sleep(12); continue
    # 弹窗
    okb = find(ns, rid_sub="btn_ok")
    if okb:
        tap(okb["cx"], okb["cy"]); time.sleep(10); continue
    sk = find(ns, text_sub="skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8); continue
    # 已到选号页 → 搜一个区号
    et = find(ns, cls="EditText")
    sbtn = find(ns, rid_sub="private_choose_search_btn")
    if et and sbtn:
        if not et["text"]:
            tap(et["cx"], et["cy"]); time.sleep(1)
            sh(["shell", "input text 201"], 20); time.sleep(2)
        say("    搜索 201")
        tap(sbtn["cx"], sbtn["cy"]); time.sleep(16); continue
    # 已到主界面
    if "messages" in low or "contacts" in low:
        say("    >>> 到了主界面")
        break
    if "please wait" in low:
        time.sleep(15); continue
    time.sleep(8)

# ---------- 5. 关键：userId 有没有出现 ----------
say("=== 4. userId 判定 ===")
pid = sh(["shell", f"pidof {PKG}"], 20).strip()
say(f"  pid={pid}")
if pid:
    full = sh(["logcat", "-d", "--pid", pid.split()[0]], 120)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    reqs = [l.split("OkHttp  : ")[-1][:180] for l in full.splitlines() if "-->" in l and "END" not in l]
    say(f"  请求数 {len(reqs)}")
    say("\n".join(reqs[:18]))
    us = re.findall(r"userId=(\d+)", full)
    say(f"  >>> userId 集合: {sorted(set(us))}")
    body = [l.split("OkHttp  : ")[-1][:180] for l in full.splitlines() if any(k in l for k in ("Result", "ErrCode", "Reason"))]
    say("  结果行:\n" + "\n".join(body[-10:]))

say("=== 5. 账号表 ===")
say("local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 30)[:600])
say("mmkv local_info: " + sh(["shell", f"strings /data/data/{PKG}/files/mmkv/local_info | head -12"], 30)[:500])
LOG.close()