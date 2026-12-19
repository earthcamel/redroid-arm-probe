#!/usr/bin/env python3
# drive5.py — 绕过 ViewFlipper：直拉 AdBuy 选号页；处理 Notice；点 Nearby 抓号
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)

ADBUY = "me.dingtone.app.im/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"
SEARCH = "me.dingtone.app.im/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSSearchActivity"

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
        out.append(dict(
            text=(n.get("text") or "").strip(),
            desc=(n.get("content-desc") or "").strip(),
            cls=(n.get("class") or "").split(".")[-1],
            rid=(n.get("resource-id") or ""),
            clickable=n.get("clickable") == "true",
            enabled=n.get("enabled") != "false",
            cx=(x1 + x2) // 2, cy=(y1 + y2) // 2,
        ))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def shot(name):
    try:
        d = subprocess.run(ADB + ["exec-out", "screencap", "-p"], capture_output=True, timeout=70).stdout
        open(os.path.join(SHOTS, name), "wb").write(d or b"")
        return len(d or b"")
    except Exception:
        return 0

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def snap(tag, do_shot=True):
    ns = parse(dump_xml(tag))
    if do_shot:
        shot(f"h_{tag}.png")
    return ns, [n["text"] for n in ns if n["text"]]

def click_text(ns, *kw, prefer_cls=None):
    """按文本找可点节点并点它"""
    cands = []
    for n in ns:
        t = (n["text"] + " " + n["desc"]).lower().strip()
        if not t:
            continue
        if any(k.lower() in t for k in kw):
            if len(t) < 40 and n["enabled"]:
                cands.append(n)
    if prefer_cls:
        cands.sort(key=lambda n: 0 if n["cls"] == prefer_cls else 1)
    cands.sort(key=lambda n: 0 if n["clickable"] else 1)
    if cands:
        n = cands[0]
        say(f"  TAP '{n['text'][:28]}' ({n['cx']},{n['cy']}) cls={n['cls']} clk={int(n['clickable'])}")
        tap(n["cx"], n["cy"])
        return True
    return False

# ---------- 1. 当前在哪 ----------
ns, texts = snap("a0")
say("=== A0 当前页 ===")
say("  " + " | ".join(texts[:12])[:300])

# ---------- 1.5 先过隐私页，让 App 自己完成设备注册 ----------
blob0 = " ".join(texts).lower()
if "privacy" in blob0 and "agree" in blob0:
    say("=== 1.5 隐私页：勾选 + Agree ===")
    def is_checked():
        n2 = parse(dump_xml("cbchk"))
        c = next((x for x in n2 if x["checkable"]), None)
        return (c is None) or c["checked"]

    ok = False
    for t in range(5):
        if t > 0 and is_checked():
            ok = True
            say(f"  ✓ 已勾选（第 {t} 次尝试后）")
            break
        if t == 0:
            say("  方式1: tap 父容器中心 (100,926)")
            tap(100, 926)
        elif t == 1:
            say("  方式2: 双击")
            tap(100, 926); time.sleep(0.4); tap(100, 926)
        elif t == 2:
            say("  方式3: TAB + SPACE（focusable=true）")
            sh(["shell", "input keyevent 61"], 20); time.sleep(1)
            sh(["shell", "input keyevent 62"], 20)
        elif t == 3:
            say("  方式4: 点文字行左侧 (140,940)")
            tap(140, 940)
        else:
            say("  方式5: 整行中心 (380,940)")
            tap(380, 940)
        time.sleep(3)
    if not ok and not is_checked():
        say("  ✗ 五种方式都没勾上")
    ns, texts = snap("a0b")

    ag = next((n for n in ns if n["cls"] == "Button" and n["text"].lower().strip() == "agree"), None)
    if ag is not None and not ag["enabled"]:
        say("  Agree 仍 disabled，再补一次勾选")
        tap(100, 926); time.sleep(3)
        ns, texts = snap("a0b2")
        ag = next((n for n in ns if n["cls"] == "Button" and n["text"].lower().strip() == "agree"), None)
    if ag is not None:
        say(f"  AGREE ({ag['cx']},{ag['cy']}) enabled={ag['enabled']}")
        tap(ag["cx"], ag["cy"]); time.sleep(8)
    ns, texts = snap("a0c")
    say("  after agree: " + " | ".join(texts[:10])[:220])

    # 给 App 时间做设备注册 / 拉配置（关键！否则 userId=0）
    say("=== 1.6 等 45s 让 App 完成设备注册 ===")
    for w in range(3):
        time.sleep(15)
        ns_w, t_w = snap(f"wait{w}", do_shot=False)
        say(f"  +{(w+1)*15}s: " + " | ".join(t_w[:8])[:160])
    grab_probe = sh(["shell", "pidof me.dingtone.app.im"], 20).strip()
    say(f"  pid={grab_probe}")
    if grab_probe:
        raw = sh(["logcat", "-d", "--pid", grab_probe.split()[0]], 45)
        ok = [l.strip()[:210] for l in raw.splitlines()
              if "OkHttp" in l or "60005" in l or "userId" in l]
        say("  === 注册/请求日志 ===\n" + ("\n".join(ok[-30:]) or "  (无 OkHttp 请求)"))
        open(os.path.join(SHOTS, "logcat_after_wait.txt"), "w").write(raw)

# ---------- 2. 直拉 AdBuy（不 root 先试）----------
say("=== 2. am start AdBuy（不 root） ===")
out = sh(["shell", f"am start -n {ADBUY}"], 30)
say("  " + out.strip().replace("\n", " ")[:220])
time.sleep(10)
ns, texts = snap("a1")
say("  A1: " + " | ".join(texts[:12])[:260])

need_root = ("Permission Denial" in out) or ("does not exist" in out) or (not texts)
if need_root:
    say("=== 3. 需要 root，执行 adb root 后重试 ===")
    say("  " + sh(["root"], 30).strip()[:120])
    time.sleep(8)
    sh(["wait-for-device"], 60)
    out2 = sh(["shell", f"am start -n {ADBUY}"], 30)
    say("  " + out2.strip().replace("\n", " ")[:220])
    time.sleep(10)
    ns, texts = snap("a2")
    say("  A2: " + " | ".join(texts[:12])[:260])

# ---------- 3.5 启动阶段 logcat（GMS/Firebase 初始化错误在这里）----------
def grab_logcat(tag):
    pid_s = sh(["shell", "pidof me.dingtone.app.im"], 25).strip()
    try:
        p = int(pid_s.split()[0]) if pid_s else 0
    except Exception:
        p = 0
    say(f"=== logcat[{tag}] pid={pid_s} ===")
    if not p:
        say("  (拿不到 pid)")
        return
    raw = sh(["logcat", "-d", "--pid", str(p)], 50)
    keep = []
    for ln in raw.splitlines():
        low = ln.lower()
        if any(k in low for k in ["advert", "gms", "firebase", "playcore", "google", "exception",
                                  "error", "fail", "http", "okhttp", "ssl", "timeout", "refused",
                                  "retry", " 500", " 403", " 401", "crash"]):
            keep.append(ln.strip()[:190])
    say("\n".join(keep[-45:]) if keep else "  (无相关日志)")
    with open(os.path.join(SHOTS, f"logcat_{tag}.txt"), "w") as f:
        f.write(raw)

grab_logcat("boot")

# ---------- 4. 处理 Notice / 弹窗，找 Nearby ----------
for rnd in range(1, 17):
    ns, texts = snap(f"r{rnd}")
    blob = " ".join(texts).lower()
    say(f"--- r{rnd} :: " + " | ".join(texts[:10])[:200])

    # 有号码列表 → 记录并停
    nums = [t for t in texts if re.search(r"\(\d{3}\)", t) or re.search(r"\b\d{3}[- ]\d{3}[- ]\d{4}\b", t)]
    if len(nums) >= 3:
        say(f">>> 号码列表出现！{len(nums)} 个: {nums[:10]}")
        break

    # Please wait… → 耐心等（服务端拉号码列表）
    if "please wait" in blob:
        say("  [Please wait] 等 15s 看服务端给不给")
        time.sleep(15); continue

    # 弹窗类按钮
    if click_text(ns, "ok", "got it", "don't show", "dont show", "agree", "continue", prefer_cls="Button"):
        time.sleep(4); continue

    # 新用户引导 GO!
    if click_text(ns, "go!"):
        time.sleep(7); continue

    # 选号页：优先点 include_locate 的父容器（Nearby Area Code 真可点层）
    loc = next((n for n in ns if "include_locate" in (n.get("rid") or "")), None)
    if loc is not None:
        say(f"  TAP locate container ({loc['cx']},{loc['cy']}) rid={loc['rid']}")
        tap(loc["cx"], loc["cy"]); time.sleep(9); continue

    # 退一步：EditText 输入 201 回车
    et = next((n for n in ns if n["cls"] == "EditText"), None)
    if et is not None:
        say(f"  TYPE 201 -> edit ({et['cx']},{et['cy']})")
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 201"], 20); time.sleep(2)
        sh(["shell", "input keyevent 66"], 20); time.sleep(9); continue

    # 付费/锁号页 → 记录后停
    if any(k in blob for k in ["view plans", "credits", "per year", "reserved", "purchase", "/year"]):
        say(">>> 到付费/锁号页，停")
        break

    # 其他：找任意 enabled Button（排除 Exit/Back）
    btn = next((n for n in ns if n["cls"] == "Button" and n["enabled"]
                and n["text"].lower().strip() not in ("exit", "back", "cancel", "close")), None)
    if btn:
        say(f"  ANY BTN '{btn['text'][:25]}' ({btn['cx']},{btn['cy']})")
        tap(btn["cx"], btn["cy"]); time.sleep(5); continue

    say("  没有可点目标，停")
    break

# ---------- 5. 若在号码列表，选第一个号 ----------
ns, texts = snap("list")
nums_nodes = [n for n in ns if re.search(r"\(\d{3}\)", n["text"])]
if nums_nodes:
    n = nums_nodes[0]
    say(f"=== 选号：{n['text']} ({n['cx']},{n['cy']}) ===")
    tap(n["cx"], n["cy"]); time.sleep(8)
    ns2, t2 = snap("after_pick")
    say("  pick 后: " + " | ".join(t2[:14])[:300])
    if click_text(ns2, "lock", "reserve", "select", "get", "confirm"):
        time.sleep(8)
        ns3, t3 = snap("after_lock")
        say("  lock 后: " + " | ".join(t3[:16])[:340])

say("=== FINAL ===")
ns, texts = snap("final")
say("final: " + " | ".join(texts[:20])[:420])

# 网络取证：号码列表为什么不来（按 App 自己的 pid 抓，别被系统噪声淹没）
say("=== logcat (Dingtone pid) ===")
pid = sh(["shell", "pidof me.dingtone.app.im"], 25).strip()
say(f"pid={pid}")
try:
    p = int(pid.split()[0]) if pid else 0
except Exception:
    p = 0
if p:
    net = sh(["logcat", "-d", "--pid", str(p)], 45)
    keep = []
    for ln in net.splitlines():
        low = ln.lower()
        if any(k in low for k in ["advert", "gms", "firebase", "playcore", "exception", "error", "fail",
                                  "http", "okhttp", "ssl", "timeout", "refused", "retry", "500", "403", "401"]):
            keep.append(ln.strip()[:190])
    say("\n".join(keep[-50:]) or "(App 无相关日志)")
else:
    say("(拿不到 pid)")
for n in ns:
    if n["clickable"] or n["cls"] in ("Button", "EditText"):
        say(f"    {n['cls']:<14} ({n['cx']},{n['cy']}) t='{n['text'][:35]}'")
LOG.close()