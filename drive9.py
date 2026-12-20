#!/usr/bin/env python3
# drive9.py — 最后一格：搜索有号的区号 → 出号列表 → 选号 → 看锁号/价格页
# 已知：Search 接口是通的（212 aresold out），Notice 必须点 OK，Please wait 约 20s
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
AREACODES = ["201", "213", "404", "323", "501", "917", "305"]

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

def find(ns, rid_sub=None, text_sub=None, cls=None, exact=False):
    for n in ns:
        if rid_sub and rid_sub not in n["rid"]:
            continue
        if text_sub is not None:
            t = (n["text"] + " " + n["desc"]).strip()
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

def tx(ns, n=12):
    return " | ".join([x["text"] for x in ns if x["text"]][:n])[:320]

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

# ---------- 进选号页 ----------
say("=== 进 AdBuy 选号页 ===")
sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
time.sleep(10)

# 先过 GO!
ns = parse(dump_xml("g0"))
go = find(ns, rid_sub="continue_click") or find(ns, text_sub="go!", exact=True)
if go:
    say(f"  GO! ({go['cx']},{go['cy']})")
    tap(go["cx"], go["cy"]); time.sleep(8)

found = []          # 找到的号码
winner_code = None
for ci, code in enumerate(AREACODES):
    say(f"=== 试区号 {code} ===")
    ok = False
    # 输入 + 搜索（最多 3 轮：清空/输入/点搜索/处理 Notice）
    for rnd in range(1, 7):
        ns = parse(dump_xml(f"c{ci}_{rnd}"))
        t_all = [x["text"] for x in ns if x["text"]]
        joint = " | ".join(t_all)
        say(f"  [{code}/{rnd}] " + joint[:180])

        okb = find(ns, rid_sub="btn_ok")
        if okb:
            say(f"    Notice OK ({okb['cx']},{okb['cy']})")
            tap(okb["cx"], okb["cy"]); time.sleep(12); continue

        nums = [t for t in t_all if re.search(r"\(\d{3}\)\s*\d{3}", t)]
        if len(nums) >= 1:
            say(f"    >>> 出号 {len(nums)} 个：{nums[:8]}")
            found = nums; winner_code = code; ok = True
            break

        if "sold out" in joint.lower():
            say("    该区号已售罄")
            alt = find(ns, text_sub="more alternatives") or find(ns, text_sub="Change")
            if alt:
                say(f"    点 '{alt['text'][:20]}'")
                tap(alt["cx"], alt["cy"]); time.sleep(10)
            break

        if "please wait" in joint.lower():
            say("    Please wait 20s"); time.sleep(20); continue

        go2 = find(ns, rid_sub="continue_click")
        if go2:
            tap(go2["cx"], go2["cy"]); time.sleep(8); continue

        et = find(ns, cls="EditText")
        sbtn = find(ns, rid_sub="private_choose_search_btn")
        clr = find(ns, rid_sub="private_choose_search_clear")
        if et:
            if et["text"] and clr:
                tap(clr["cx"], clr["cy"]); time.sleep(1)
            tap(et["cx"], et["cy"]); time.sleep(1)
            sh(["shell", f"input text {code}"], 20); time.sleep(2)
            if sbtn:
                say(f"    SEARCH ({sbtn['cx']},{sbtn['cy']})")
                tap(sbtn["cx"], sbtn["cy"]); time.sleep(15)
            continue
        # 号码页/其他页：尝试 Change 回去
        ch = find(ns, text_sub="Change")
        if ch:
            tap(ch["cx"], ch["cy"]); time.sleep(8); continue
        break
    if ok:
        break
    # 回选号页（返回键 + 重新拉起）
    sh(["shell", "input keyevent 4"], 15); time.sleep(3)
    sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
    time.sleep(8)

# ---------- 选号 ----------
if found:
    ns = parse(dump_xml("list"))
    node = None
    for n in ns:
        if re.search(r"\(\d{3}\)\s*\d{3}", n["text"]):
            node = n; break
    if node:
        say(f"=== 选号 {node['text']} ({node['cx']},{node['cy']}) ===")
        tap(node["cx"], node["cy"]); time.sleep(10)
        ns2 = parse(dump_xml("picked"))
        say("  pick 后: " + " | ".join([x["text"] for x in ns2 if x["text"]])[:400])
        for kw in ("select", "continue", "next", "get it", "reserve", "lock"):
            b = find(ns2, text_sub=kw)
            if b:
                say(f"  点 '{b['text'][:18]}'")
                tap(b["cx"], b["cy"]); time.sleep(10)
                ns3 = parse(dump_xml("after"))
                say("  之后: " + " | ".join([x["text"] for x in ns3 if x["text"]])[:450])
                break

# ---------- 账号表 ----------
say("=== local_user 表 ===")
say(sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user'"], 40)[:1200])
say("=== local_user_data 表结构 ===")
say(sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db '.schema local_user_data'"], 40)[:900])
say(sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from local_user_data limit 5'"], 40)[:1200])
say("=== private_phone 表 ===")
say(sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from private_phone'"], 40)[:900])

pid = sh(["shell", f"pidof {PKG}"], 20).strip()
if pid:
    full = sh(["logcat", "-d", "--pid", pid.split()[0]], 90)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    keep = [l for l in full.splitlines() if any(k in l for k in ("-->", "Result", "ErrCode", "userId"))]
    say("=== 请求节选 ===")
    say("\n".join(l[:175] for l in keep[-25:]))
LOG.close()