#!/usr/bin/env python3
# drive10.py — 核心变量：installer 从 null 改成 com.android.vending（Play），看账号是否落地
# 配合 workflow 里用 install-multiple -i com.android.vending 重装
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
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2, b=b))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def find(ns, rid_sub=None, text_sub=None, cls=None, exact=False):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]:
            continue
        if text_sub is not None:
            t = n["text"].strip()
            if exact:
                if t.lower() != text_sub.lower():
                    continue
            elif text_sub.lower() not in t.lower():
                continue
        if cls and n["cls"] != cls:
            continue
        return n
    return None

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

# ---------- 0. 安装来源与设备属性 ----------
say("=== 0. 安装来源 / 设备指纹 ===")
say(sh(["shell", f"dumpsys package {PKG} | grep -iE 'installerPackageName|firstInstallTime|versionName'"], 30)[:600])
for p in ("ro.product.model", "ro.product.brand", "ro.product.manufacturer", "ro.build.fingerprint",
          "ro.hardware", "ro.product.name", "ro.build.tags", "ro.kernel.qemu"):
    say(f"  {p} = {sh(['shell', f'getprop {p}'], 15).strip()}")

# ---------- 1. 隐私页 ----------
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

# ---------- 2. 主界面，等注册 ----------
say("=== 1. MainDingtone（等 60s 看是否注册）===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(20)
for i in range(4):
    ns = parse(dump_xml(f"m{i}"))
    sk = find(ns, text_sub="skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8); continue
    for kw in ("got it", "open", "later"):
        n = find(ns, text_sub=kw)
        if n and len(n["text"]) < 40:
            tap(n["cx"], n["cy"]); time.sleep(6); break
    say(f"  [{i}] " + " | ".join([x["text"] for x in ns if x["text"]][:7])[:170])
    time.sleep(15)

# ---------- 3. 账号证据 ----------
say("=== 2. 账号证据 ===")
say("local_user: " + sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 30)[:800])
pid_s = sh(["shell", f"pidof {PKG}"], 20).strip()
say(f"pid={pid_s}")
if pid_s:
    full = sh(["logcat", "-d", "--pid", pid_s.split()[0]], 90)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    reqs = [l for l in full.splitlines() if "-->" in l]
    say(f"  请求数 {len(reqs)}")
    say("\n".join(l[:170] for l in reqs[:15]))
    us = re.findall(r"userId=(\d+)", full)
    say(f"  userId 出现: {sorted(set(us))}")

# ---------- 4. 选号页验证号源 ----------
say("=== 3. 选号页（看 sold out 是否消失）===")
sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
time.sleep(10)
for rnd in range(1, 9):
    ns = parse(dump_xml(f"s{rnd}"))
    t_all = [x["text"] for x in ns if x["text"]]
    joint = " | ".join(t_all)
    say(f"--- s{rnd} :: " + joint[:165])
    okb = find(ns, rid_sub="btn_ok")
    if okb:
        tap(okb["cx"], okb["cy"]); time.sleep(10); continue
    nums = [t for t in t_all if re.search(r"\(\d{3}\)\s*\d{3}", t)]
    if nums:
        say(f">>> 出号 {len(nums)}: {nums[:8]}")
        node = next((n for n in ns if re.search(r"\(\d{3}\)\s*\d{3}", n["text"])), None)
        if node:
            tap(node["cx"], node["cy"]); time.sleep(10)
            say("  选号后: " + " | ".join([x["text"] for x in parse(dump_xml("picked")) if x["text"]])[:380])
        break
    if "please wait" in joint.lower():
        time.sleep(18); continue
    go = find(ns, rid_sub="continue_click")
    if go:
        tap(go["cx"], go["cy"]); time.sleep(8); continue
    et = find(ns, cls="EditText")
    sbtn = find(ns, rid_sub="private_choose_search_btn")
    clr = find(ns, rid_sub="private_choose_search_clear")
    if et:
        if et["text"] and clr:
            tap(clr["cx"], clr["cy"]); time.sleep(1)
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 201"], 20); time.sleep(2)
        if sbtn:
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(15)
        continue
    if "sold out" in joint.lower():
        say("  (仍 sold out)")
        break
    break
LOG.close()