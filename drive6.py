#!/usr/bin/env python3
# drive6.py — 先让 App 进主界面完成账号初始化（userId），再进 AdBuy 选号页取号
# 关键修正：坐标一律从 uiautomator XML 按 resource-id 动态取，不硬编码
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
                        desc=(n.get("content-desc") or "").strip(),
                        rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1],
                        clk=n.get("clickable") == "true",
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2, b=b))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def longpress(x, y, ms=900):
    sh(["shell", f"input touchscreen swipe {x} {y} {x} {y} {ms}"], 40)

def find(ns, rid_sub=None, text_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]:
            continue
        if text_sub and text_sub.lower() not in (n["text"] + " " + n["desc"]).lower():
            continue
        if cls and n["cls"] != cls:
            continue
        return n
    return None

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def texts_of(ns):
    return " | ".join([n["text"] for n in ns if n["text"]])[:260]

# ============ 0. 当前页 ============
ns = parse(dump_xml("s0"))
say("=== S0 起始页 ===\n  " + texts_of(ns))
blob = " ".join([n["text"] for n in ns if n["text"]]).lower()

# ============ 1. 隐私页：动态取 checkbox 父容器 + Agree，最多 3 轮 ============
for rnd in range(3):
    ns = parse(dump_xml(f"pv{rnd}"))
    blob = " ".join([n["text"] for n in ns if n["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        say(f"=== 隐私页：第{rnd+1}轮检测，已不在隐私页 ===")
        break
    cb = find(ns, rid_sub="fl_cb_rule_service") or find(ns, rid_sub="cb_rule_service")
    ag = find(ns, rid_sub="btn_agree")
    say(f"=== 隐私页 第{rnd+1}轮 === cb={cb['b'] if cb else '-'} agree={(ag['cx'],ag['cy']) if ag else '-'}")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1)
        tap(cb["cx"], cb["cy"]); time.sleep(1)
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(6)
    # 若还在，试长按
    ns2 = parse(dump_xml(f"pv{rnd}b"))
    b2 = " ".join([n["text"] for n in ns2 if n["text"]]).lower()
    if "privacy" in b2 and "agree" in b2:
        say("  仍在隐私页 → 长按 checkbox 父容器")
        cb2 = find(ns2, rid_sub="fl_cb_rule_service")
        ag2 = find(ns2, rid_sub="btn_agree")
        if cb2:
            longpress(cb2["cx"], cb2["cy"])
        time.sleep(2)
        if ag2:
            tap(ag2["cx"], ag2["cy"])
        time.sleep(6)

ns = parse(dump_xml("s1"))
say("=== S1 隐私页之后 ===\n  " + texts_of(ns))

# ============ 2. 关键：adb root 后直拉主界面，让 native 建账号 ============
say("=== 2. adb root + am start MainDingtone（建账号）===")
say("  " + sh(["root"], 40).strip()[:80])
time.sleep(8)
sh(["wait-for-device"], 60)
out = sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
say("  " + out.strip().replace("\n", " ")[:200])
time.sleep(25)

for i in range(4):
    ns = parse(dump_xml(f"m{i}"))
    say(f"  [主界面 +{i*15+25}s] " + texts_of(ns))
    # Permission Request → Skip
    sk = find(ns, text_sub="skip")
    if sk:
        say(f"    点 Skip ({sk['cx']},{sk['cy']})")
        tap(sk["cx"], sk["cy"]); time.sleep(8); continue
    # 各种引导/礼物弹窗
    for kw in ("got it", "ok", "open", "how to use them", "continue", "later", "close"):
        n = find(ns, text_sub=kw)
        if n and len(n["text"]) < 40:
            say(f"    点 '{n['text'][:20]}' ({n['cx']},{n['cy']})")
            tap(n["cx"], n["cy"]); time.sleep(6)
            break
    time.sleep(15)

# ============ 3. 账号是否建成：读 local_info 的 app_register_time ============
say("=== 3. 账号落盘检查 ===")
say(sh(["shell", f"strings /data/data/{PKG}/files/mmkv/local_info | head -20"], 30))
say("  -- 全部 mmkv 里搜 userId 痕迹 --")
say(sh(["shell", f"for f in /data/data/{PKG}/files/mmkv/*; do o=$(strings $f | grep -iE 'userId|token|register' | head -5); [ -n \"$o\" ] && echo \"== $f\" && echo \"$o\"; done"], 90)[:2500])

# ============ 4. 进 AdBuy 选号页，点 Nearby 取号 ============
say("=== 4. am start AdBuy → 点 Nearby ===")
out = sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
say("  " + out.strip().replace("\n", " ")[:180])
time.sleep(10)

nums_out = []
for rnd in range(1, 13):
    ns = parse(dump_xml(f"r{rnd}"))
    tx = [n["text"] for n in ns if n["text"]]
    say(f"--- r{rnd} :: " + " | ".join(tx[:10])[:190])

    # Notice 弹窗 → OK
    ok = find(ns, text_sub="ok")
    if ok and len(ok["text"]) < 12:
        say(f"  Notice OK ({ok['cx']},{ok['cy']})")
        tap(ok["cx"], ok["cy"]); time.sleep(6); continue

    nums = [t for t in tx if re.search(r"\(\d{3}\)", t)]
    if len(nums) >= 3:
        say(f">>> 出号了！{len(nums)} 个: {nums[:10]}")
        nums_out = nums
        break

    if "please wait" in " ".join(tx).lower():
        say("  Please wait → 等 20s")
        time.sleep(20); continue

    loc = find(ns, rid_sub="include_locate")
    if loc:
        say(f"  点 Nearby ({loc['cx']},{loc['cy']})")
        tap(loc["cx"], loc["cy"]); time.sleep(12); continue

    # 新用户引导 Welcome 页的 GO!（上一发就断在这里）
    go = find(ns, rid_sub="continue_click") or find(ns, text_sub="go!")
    if go:
        say(f"  点 GO! ({go['cx']},{go['cy']})")
        tap(go["cx"], go["cy"]); time.sleep(8); continue

    et = find(ns, cls="EditText")
    if et:
        say(f"  输入区号 212 → ({et['cx']},{et['cy']})")
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 212"], 20); time.sleep(2)
        sh(["shell", "input keyevent 66"], 20); time.sleep(12); continue
    break

# ============ 5. 出号则选第一个号 ============
if nums_out:
    ns = parse(dump_xml("list"))
    node = None
    for n in ns:
        if re.search(r"\(\d{3}\)", n["text"]):
            node = n; break
    if node:
        say(f"=== 选号 {node['text']} ({node['cx']},{node['cy']}) ===")
        tap(node["cx"], node["cy"]); time.sleep(8)
        ns2 = parse(dump_xml("picked"))
        say("  pick 后: " + texts_of(ns2))

# ============ 6. 全量日志 ============
pid = sh(["shell", f"pidof {PKG}"], 20).strip()
say(f"=== logcat pid={pid} ===")
if pid:
    full = sh(["logcat", "-d", "--pid", pid.split()[0]], 90)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    keep = [l for l in full.splitlines() if any(k in l for k in
            ("OkHttp", "-->", "<--", "seal", "Seal", "userId", "60005", "register", "token"))]
    say("\n".join(l[:190] for l in keep[-60:]))
LOG.close()