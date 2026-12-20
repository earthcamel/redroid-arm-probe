#!/usr/bin/env python3
# drive11.py — 诊断 sold out 的真相：抓搜索时完整请求+响应原文；并试 more alternatives / Random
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
                        cx=(x1 + x2) // 2, cy=(y1 + y2) // 2, b=b))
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

# ---------- 清日志 ----------
sh(["logcat", "-c"], 20)
say("=== logcat 已清空 ===")

# ---------- 选号页 + 搜索 ----------
sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
time.sleep(10)

for rnd in range(1, 9):
    ns = parse(dump_xml(f"s{rnd}"))
    t_all = [x["text"] for x in ns if x["text"]]
    joint = " | ".join(t_all)
    say(f"--- s{rnd} :: " + joint[:170])
    okb = find(ns, rid_sub="btn_ok")
    if okb:
        tap(okb["cx"], okb["cy"]); time.sleep(10); continue
    if "please wait" in joint.lower():
        time.sleep(18); continue
    go = find(ns, rid_sub="continue_click")
    if go:
        tap(go["cx"], go["cy"]); time.sleep(8); continue
    et = find(ns, cls="EditText")
    sbtn = find(ns, rid_sub="private_choose_search_btn")
    clr = find(ns, rid_sub="private_choose_search_clear")
    if et and not et["text"]:
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 201"], 20); time.sleep(2)
        if sbtn:
            say(f"  SEARCH ({sbtn['cx']},{sbtn['cy']})")
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(15)
        continue
    if "sold out" in joint.lower():
        say("  >>> 进入 sold out 页，抓完整响应")
        break

# ---------- 关键：完整请求/响应 ----------
pid = sh(["shell", f"pidof {PKG}"], 20).strip()
say(f"=== 完整网络日志 pid={pid} ===")
if pid:
    full = sh(["logcat", "-d", "--pid", pid.split()[0]], 120)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    say(f"  总行数 {len(full.splitlines())}")
    say("===== 请求行 =====")
    say("\n".join([l.split("OkHttp  : ")[-1][:200] for l in full.splitlines() if "-->" in l and "END" not in l]))
    say("===== 响应状态 =====")
    say("\n".join([l.split("OkHttp  : ")[-1][:170] for l in full.splitlines() if "<--" in l][:12]))
    say("===== 含结果关键词的行 =====")
    key = [l for l in full.splitlines() if any(k in l for k in
           ("Result", "ErrCode", "Reason", "areaCode", "phoneNumber", "npanxx", "sold", "Sold", "stock", "number"))]
    say("\n".join(l.split("OkHttp  : ")[-1][:190] for l in key[-40:]) or "  (无)")

# ---------- 试 more alternatives ----------
say("=== 试 more alternatives / Change ===")
ns = parse(dump_xml("sold"))
alt = find(ns, text_sub="more alternatives") or find(ns, text_sub="Change")
if alt:
    say(f"  点 '{alt['text'][:24]}' ({alt['cx']},{alt['cy']})")
    tap(alt["cx"], alt["cy"]); time.sleep(12)
    ns2 = parse(dump_xml("alt"))
    say("  之后: " + " | ".join([x["text"] for x in ns2 if x["text"]])[:420])
    # 若出现区号列表，挑第一个非 201 的试
    codes = [x["text"] for x in ns2 if re.fullmatch(r"\d{3}", x["text"].strip())]
    say(f"  可见区号: {codes[:12]}")
    if codes:
        c = next((x for x in ns2 if re.fullmatch(r"\d{3}", x["text"].strip())), None)
        if c:
            say(f"  点区号 {c['text']}")
            tap(c["cx"], c["cy"]); time.sleep(14)
            ns3 = parse(dump_xml("code"))
            say("  该区号页: " + " | ".join([x["text"] for x in ns3 if x["text"]])[:420])
            nums = [x["text"] for x in ns3 if re.search(r"\(\d{3}\)\s*\d{3}", x["text"])]
            say(f"  号码: {nums[:8]}")
else:
    say("  没找到 more alternatives / Change 入口")

# ---------- 再试 Nearby（getRecommendAreaCode） ----------
say("=== 试 Nearby Area Code ===")
sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
time.sleep(8)
ns = parse(dump_xml("nb0"))
go = find(ns, rid_sub="continue_click")
if go:
    tap(go["cx"], go["cy"]); time.sleep(8)
    ns = parse(dump_xml("nb1"))
loc = find(ns, rid_sub="include_locate") or find(ns, text_sub="Nearby Area Code")
if loc:
    say(f"  点 Nearby ({loc['cx']},{loc['cy']})")
    tap(loc["cx"], loc["cy"]); time.sleep(16)
    ns = parse(dump_xml("nb2"))
    say("  Nearby 后: " + " | ".join([x["text"] for x in ns if x["text"]])[:400])
    okb = find(ns, rid_sub="btn_ok")
    if okb:
        tap(okb["cx"], okb["cy"]); time.sleep(14)
        ns = parse(dump_xml("nb3"))
        say("  OK 后: " + " | ".join([x["text"] for x in ns if x["text"]])[:400])
LOG.close()