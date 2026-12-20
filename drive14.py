#!/usr/bin/env python3
# drive14.py — 精准诊断：splits/native库/abI、App 真实 socket（fd→inode）、全量日志里的 native 注册痕迹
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

# ---------- 0. 安装面：splits / abi / native 库 ----------
say("=== 0. 安装面 ===")
say("pm path:")
say(sh(["shell", f"pm path {PKG}"], 30)[:800])
say("primaryCpuAbi / nativeLibraryDir:")
say(sh(["shell", f"dumpsys package {PKG} | grep -iE 'primaryCpuAbi|secondaryCpuAbi|nativeLibraryDir|codePath'"], 30)[:600])
say("lib 目录:")
say(sh(["shell", f"ls -la /data/app/*/{PKG}*/lib/arm64 2>/dev/null || ls -la /data/app/*/{PKG}*/lib 2>/dev/null"], 30)[:900])
say("APK 内 .so 是否有:")
say(sh(["shell", f"unzip -l /data/app/*/{PKG}*/base.apk 2>/dev/null | grep -c '\\.so'"], 30).strip())
say("config split .so:")
say(sh(["shell", f"for f in /data/app/*/{PKG}*/split_config*.apk; do echo \"== $f\"; unzip -l $f 2>/dev/null | grep -E '\\.so' | head -6; done"], 60)[:1000])

# ---------- 1. 起 App ----------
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

sh(["logcat", "-c"], 20)
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(25)
for i in range(2):
    ns = parse(dump_xml(f"m{i}"))
    sk = find(ns, text_sub="skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
    time.sleep(10)

pid = sh(["shell", f"pidof {PKG}"], 20).strip().split()
pid = pid[0] if pid else "0"
say(f"=== pid={pid} ===")

# ---------- 2. App 真 socket（fd → inode → /proc/net/tcp） ----------
say("=== 1. App 的 socket inode ===")
inodes = set()
lst = sh(["shell", f"ls -l /proc/{pid}/fd"], 30)
for ln in lst.splitlines():
    m = re.search(r"socket:\[(\d+)\]", ln)
    if m:
        inodes.add(m.group(1))
say(f"  socket 数 {len(inodes)}")
def hex2ip(h):
    return ".".join(str(int(h[i:i+2], 16)) for i in (6, 4, 2, 0))
for f in ("/proc/net/tcp", "/proc/net/tcp6"):
    raw = sh(["shell", f"cat {f}"], 30)
    for ln in raw.splitlines()[1:]:
        p = ln.split()
        if len(p) < 10 or p[9] not in inodes:
            continue
        lip, lport = p[1].split(":")
        rip, rport = p[2].split(":")
        state = {"01": "ESTABLISHED", "02": "SYN_SENT", "06": "TIME_WAIT", "08": "CLOSE_WAIT"}.get(p[3], p[3])
        try:
            ips = hex2ip(rip[:8]) if f.endswith("tcp") else rip
            say(f"  {ips}:{int(rport,16)} state={state} inode={p[9]}")
        except Exception:
            pass

# ---------- 3. native 加载 / 注册痕迹（全量日志） ----------
say("=== 2. 全量日志里的 native / 注册 ===")
allog = sh(["logcat", "-d"], 90)
open(os.path.join(SHOTS, "logcat_all.txt"), "w").write(allog)
pat = ("Jus3", "tzim", "TpClient", "Seal", "seal", "nativeRest", "UnsatisfiedLink",
       "dlopen", "register", "Register", "deviceId", "DeviceId", "connect fail",
       "ConnectException", "UnknownHost", "SSLHandshake")
keep = [l for l in allog.splitlines() if any(k in l for k in pat)]
say(f"  命中 {len(keep)} 行")
say("\n".join(l[:180] for l in keep[-40:]) or "  (无)")

# ---------- 4. App 自己的请求（OkHttp 全量） ----------
say("=== 3. App 请求全量 ===")
f2 = sh(["logcat", "-d", "--pid", pid], 90)
reqs = [l.split("OkHttp  : ")[-1][:190] for l in f2.splitlines() if "-->" in l and "END" not in l]
say(f"  {len(reqs)} 条")
say("\n".join(reqs))
us = re.findall(r"userId=(\d+)", f2)
say(f"  userId 集合: {sorted(set(us))}")
LOG.close()