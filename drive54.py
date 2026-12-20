#!/usr/bin/env python3
# drive54.py — 把 redroid 伪装成美国真机(Samsung S21) + 走完 FreeNumberIntroduce 全部页，看能否触发"美国首次免费号"
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")

def sh(a, t=30):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def dump(tag):
    x = ""
    for _ in range(4):
        sh(["shell", "uiautomator dump /sdcard/u.xml"], 45)
        x = sh(["shell", "cat /sdcard/u.xml"], 25)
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
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        out.append(dict(text=(n.get("text") or "").strip(), rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1],
                        clk=n.get("clickable") == "true", cx=(x1 + x2) // 2, cy=(y1 + y2) // 2))
    return out

def tap(x, y):
    sh(["shell", f"input tap {x} {y}"], 25)

def typ(s):
    sh(["shell", f"input text {s}"], 25)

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

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    return ns

def clear_perm(rounds=4, tag="perm"):
    for i in range(rounds):
        ns = parse(dump(f"{tag}{i}"))
        low = " ".join([x["text"] for x in ns if x["text"]]).lower()
        sk = find(ns, rid_sub="btn_skip")
        if sk and ("permission" in low or "phone access" in low):
            tap(sk["cx"], sk["cy"]); time.sleep(7); continue
        al = find(ns, text_sub="while using the app") or find(ns, text_sub="allow")
        if al and "allow" in al["text"].lower():
            tap(al["cx"], al["cy"]); time.sleep(5); continue
        return ns
    return parse(dump(tag + "end"))

# ---------- ① 伪装美国真机指纹 ----------
say("=== 改设备指纹 ===")
say("  改前: " + sh(["shell", "getprop ro.product.model"], 15).strip() + " / " +
    sh(["shell", "getprop ro.product.manufacturer"], 15).strip() + " / " +
    sh(["shell", "getprop ro.build.tags"], 15).strip())

sh(["root"], 20)
time.sleep(3)
sh(["shell", "mount -o remount,rw /"], 25)
time.sleep(2)

# 用 resetprop 思路：直接改 build.prop（容器内可行），失败则只改 persist 属性
fp = "samsung/beyond1qltesq/beyond1q:13/TP1A.220624.014/G998USQS5CVDD:user/release-keys"
props = {
    "ro.product.model": "SM-G998U",
    "ro.product.manufacturer": "samsung",
    "ro.product.brand": "samsung",
    "ro.product.device": "beyond1q",
    "ro.product.name": "beyond1qltesq",
    "ro.build.product": "beyond1q",
    "ro.build.fingerprint": fp,
    "ro.build.tags": "release-keys",
    "ro.build.type": "user",
    "ro.debuggable": "0",
    "ro.secure": "1",
}
# 追加到 /system/build.prop 与 /vendor/build.prop（存在才改）
for path in ("/system/build.prop", "/vendor/build.prop"):
    ex = sh(["shell", f"ls {path}"], 15)
    if "No such" in ex or not ex.strip():
        continue
    say(f"  写 {path}")
    for k, v in props.items():
        # 先删旧行再追加（同名后者覆盖前者）
        sh(["shell", f"sed -i '/^{k}=/d' {path}"], 20)
        sh(["shell", f"echo '{k}={v}' >> {path}"], 20)
    tail = sh(["shell", f"tail -6 {path}"], 20)
    say("    尾部: " + tail.replace("\n", " ")[:220])

# 立刻生效（对已启动进程无效，但新读取会变）
for k, v in props.items():
    sh(["shell", f"setprop {k} {v}"], 15)

say("  重启容器内 Android 使 build.prop 生效")
sh(["shell", "reboot"], 15)
time.sleep(45)
# 等 device 回来
for i in range(12):
    out = subprocess.run(["adb", "connect", "127.0.0.1:5555"], capture_output=True, text=True).stdout
    time.sleep(10)
    ok = sh(["shell", "getprop ro.product.model"], 15).strip()
    if ok and "SM-G998U" in ok:
        break
say("  改后: " + sh(["shell", "getprop ro.product.model"], 15).strip() + " / " +
    sh(["shell", "getprop ro.product.manufacturer"], 15).strip() + " / " +
    sh(["shell", "getprop ro.build.tags"], 15).strip())

# ---------- ② 建号 ----------
say("=== 建号 ===")
sh(["shell", f"pm clear {PKG}"], 40)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(18)
for rnd in range(3):
    ns = parse(dump(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service"); ag = find(ns, rid_sub="btn_agree")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(6)

for rnd in range(6):
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(8)
    ns = parse(dump(f"w{rnd}"))
    low = " ".join([x["text"] for x in ns if x["text"]]).lower()
    sk = find(ns, rid_sub="btn_skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8)
        ns = parse(dump(f"w{rnd}b"))
        low = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if "sign up" in low:
        break

ns = parse(dump("signup"))
ed = find(ns, rid_sub="signup_login_phone_number_area")
if ed:
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    typ(PHONE); time.sleep(2)
    ns = parse(dump("filled"))
cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont:
    tap(cont["cx"], cont["cy"]); time.sleep(9)
ns = parse(dump("confirm"))
ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
if ok:
    tap(ok["cx"], ok["cy"])

for i in range(15):
    time.sleep(10)
    ns = parse(dump(f"poll{i}"))
    act = find(ns, text_sub="activate now")
    if act:
        tap(act["cx"], act["cy"]); time.sleep(16)
        break
    # 若这一版出现 "Get Free Number" 之类的对话框，立刻抓
    free = find(ns, text_sub="get free") or find(ns, text_sub="free number")
    if free:
        say(f"  ★★★ 建号过程中出现免费号入口: '{free['text'][:30]}'")
        tap(free["cx"], free["cy"]); time.sleep(14)
        show("free_dialog")
        break
    if find(ns, text_sub="failed to send"):
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb:
            tap(okb["cx"], okb["cy"])
        continue

ns = parse(dump("after_act"))
det = find(ns, text_sub="continue")
if det:
    tap(det["cx"], det["cy"]); time.sleep(12)
    ns = parse(dump("after_details"))
ets = [x for x in ns if x["cls"] == "EditText"]
if ets:
    tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
    typ("Jordan"); time.sleep(1)
    b = find(ns, text_sub="continue") or find(ns, text_sub="done")
    if b:
        tap(b["cx"], b["cy"]); time.sleep(12)

clear_perm(5, "perm")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(16)
clear_perm(3, "perm2")
say("  账号已建")

# ---------- ③ 走完 FreeNumberIntroduce 所有页（之前只点2页） ----------
say("=== FreeNumberIntroduce 全页走完 ===")
sh(["shell", f"am start -n {PKG}/.activity.FreeNumberIntroduceActivity"], 30)
time.sleep(11)
for step in range(6):
    ns = parse(dump(f"fn{step}"))
    t = " ".join([x["text"] for x in ns if x["text"]])
    say(f"  [页{step}] {t[:200]}")
    if not t.strip():
        break
    # 点按钮
    btn = None
    for kw in ("got it", "sounds good", "any else", "let's go", "lets go", "get started", "continue", "ok"):
        btn = find(ns, text_sub=kw)
        if btn:
            break
    if not btn:
        break
    say(f"    点 '{btn['text'][:20]}'")
    tap(btn["cx"], btn["cy"]); time.sleep(8)
    # 若跳到主界面就停
    if "dingtone" not in " ".join([x["text"] for x in ns if x["text"]]).lower()[:20]:
        pass

ns = show("after_intro")

# ---------- ④ Number tab 看有没有免费号 ----------
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(13)
ns = parse(dump("main"))
nl = find(ns, rid_sub="FindLayout")
if nl:
    tap(nl["cx"], nl["cy"]); time.sleep(11)
ns = parse(dump("numtab"))
say("  Number tab: " + " | ".join([x["text"] for x in ns if x["text"]])[:320])

# 点进去看号列表有没有 0 credits
cm = find(ns, rid_sub="cl_international_media_number")
if cm:
    tap(cm["cx"], cm["cy"]); time.sleep(11)
    ns = parse(dump("addnum"))
    say("  Add Number 页: " + " | ".join([x["text"] for x in ns if x["text"]])[:280])
    for kw in ("united states", "us ", "+1"):
        b = find(ns, text_sub=kw)
        if b:
            tap(b["cx"], b["cy"]); time.sleep(9); break
    ns = parse(dump("searchpage"))
    say("  搜索页: " + " | ".join([x["text"] for x in ns if x["text"]])[:260])
    se = find(ns, rid_sub="private_choose_search_edit") or find(ns, cls="EditText")
    if se:
        tap(se["cx"], se["cy"]); time.sleep(1)
        sh(["shell", "input keyevent 123"], 10)
        for _ in range(4):
            sh(["shell", "input keyevent 67"], 8)
        typ("212"); time.sleep(2)
        sb = find(ns, rid_sub="private_choose_search_btn") or find(ns, text_sub="search")
        if sb:
            tap(sb["cx"], sb["cy"]); time.sleep(12)
        ns = parse(dump("result"))
        say("  结果: " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
        # 看有无 free / 0 credit
        f2 = [x["text"] for x in ns if "free" in x["text"].lower() or "0 credit" in x["text"].lower()]
        say(f"  ★免费迹象: {f2 if f2 else '无'}")

# ---------- ⑤ 日志 ----------
pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f3 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f3)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f3)))}")
say(f"  设备: {sh(['shell', 'getprop ro.product.model'], 15).strip()} / {sh(['shell', 'getprop ro.build.tags'], 15).strip()}")
say("  --- 免费号/指纹相关 ---")
for l in f3.splitlines():
    if any(k in l for k in ("FreeNumber", "free number", "isSimulator", "clientInfo")):
        say("    " + l[:200])
LOG.close()