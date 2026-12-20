#!/usr/bin/env python3
# drive13.py — 查 native 长连接：App 连哪些 IP:PORT、成败；域名连通性；native 库加载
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
                        cls=(n.get("class") or "").split(".")[-1],
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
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

def hex2ip(h):
    return ".".join(str(int(h[i:i+2], 16)) for i in (6, 4, 2, 0))

# ---------- 隐私页 ----------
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
    time.sleep(6)

# ---------- 进主界面 ----------
sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(20)
for i in range(2):
    ns = parse(dump_xml(f"m{i}"))
    sk = find(ns, text_sub="skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
    time.sleep(12)

pid = sh(["shell", f"pidof {PKG}"], 20).strip()
pid = pid.split()[0] if pid else "0"
say(f"=== pid={pid} ===")
ns = parse(dump_xml("main"))
say("  界面: " + " | ".join([x["text"] for x in ns if x["text"]][:6])[:150])

# ---------- 1. App 的 TCP 连接 ----------
say("=== 1. App 的 TCP 连接（/proc/net/tcp）===")
for f in ("/proc/net/tcp", "/proc/net/tcp6"):
    raw = sh(["shell", f"cat {f}"], 30)
    lines = raw.splitlines()
    if not lines:
        continue
    say(f"-- {f} 共 {len(lines)-1} 条 --")
    shown = 0
    for ln in lines[1:]:
        p = ln.split()
        if len(p) < 10:
            continue
        local, rem, st = p[1], p[2], p[3]
        if rem.split(":")[0] in ("00000000", "00000000000000000000000000000000"):
            continue  # 监听/未连
        lip, lport = local.split(":")
        rip, rport = rem.split(":")
        state = {"01": "ESTABLISHED", "02": "SYN_SENT", "06": "TIME_WAIT", "08": "CLOSE_WAIT", "0A": "LISTEN"}.get(st, st)
        try:
            rip_s = hex2ip(rip[:8]) if f.endswith("tcp") else rip
            say(f"   {rip_s}:{int(rport,16)}  <- {int(lport,16)}  {state}")
            shown += 1
        except Exception:
            pass
        if shown >= 25:
            break

# ---------- 2. socket fd / 线程 ----------
say("=== 2. App 持有 socket 数 ===")
say(sh(["shell", f"ls -l /proc/{pid}/fd | grep -c socket"], 25).strip())
say(sh(["shell", f"cat /proc/{pid}/net/tcp | wc -l"], 25).strip())

# ---------- 3. native 库加载 ----------
say("=== 3. native 库 ===")
say(sh(["shell", f"cat /proc/{pid}/maps | grep -oE '/data/app[^ ]*\\.so' | sort -u"], 40)[:1200])
say("=== 4. 域名解析 ===")
for d in ("res-im.dingtone.me", "dingtone.me", "dt-apigatewayv2.dt-pn1.com", "rpt.dingtone.me", "mms.dingtone.me"):
    r = sh(["shell", f"ping -c 1 -W 2 {d}"], 20).strip().splitlines()
    ip = r[0] if r else ""
    tc = sh(["shell", f"echo | toybox nc -w 4 {d} 443; echo exit=$?"], 25).strip().replace("\n", " ")
    say(f"  {d}: {ip[:60]} | tcp443: {tc[:80]}")

# ---------- 5. logcat：native / 连接 ----------
say("=== 5. logcat 关键行 ===")
full = sh(["logcat", "-d", "--pid", pid], 90)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
key = [l for l in full.splitlines() if any(k in l for k in
       ("Seal", "seal", "TpClient", "tintin", "native", "Native", "socket", "Socket",
        "connect", "Connect", "Disconnect", "dlopen", "Unsatisfied", "Jus3", "tzim",
        "-->", "Result", "ErrCode"))]
say("\n".join(l[:185] for l in key[-45:]) or "  (无)")
LOG.close()