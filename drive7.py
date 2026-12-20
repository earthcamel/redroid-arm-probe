#!/usr/bin/env python3
# drive7.py — 三件事一次做完：
#  A. 进主界面 → More → Me，看账号到底建没建（有无 ID / Credits）
#  B. 回主界面 → Number tab → + → United States → 选号页
#  C. 选号页：clear → 输入 212 → 点 Search（上一发缺的就是这两个）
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

def tx(ns, n=10):
    return " | ".join([x["text"] for x in ns if x["text"]][:n])[:240]

# ---------- 0. 隐私页 ----------
for rnd in range(3):
    ns = parse(dump_xml(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service") or find(ns, rid_sub="cb_rule_service")
    ag = find(ns, rid_sub="btn_agree")
    say(f"=== 隐私页 {rnd+1} === cb={cb['b'] if cb else '-'} agree={(ag['cx'],ag['cy']) if ag else '-'}")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(6)

# ---------- 1. 进主界面 ----------
say("=== 1. am start MainDingtone ===")
say("  " + sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30).strip().replace("\n", " ")[:150])
time.sleep(22)
for i in range(3):
    ns = parse(dump_xml(f"m{i}"))
    sk = find(ns, text_sub="skip")
    if sk:
        say(f"  Skip ({sk['cx']},{sk['cy']})")
        tap(sk["cx"], sk["cy"]); time.sleep(8); continue
    for kw in ("got it", "ok", "open", "how to use them", "later"):
        n = find(ns, text_sub=kw)
        if n and len(n["text"]) < 40:
            say(f"  点 '{n['text'][:18]}'")
            tap(n["cx"], n["cy"]); time.sleep(6)
            break
    time.sleep(12)
ns = parse(dump_xml("main"))
say("  主界面: " + tx(ns))

# ---------- 2. More → Me（账号状态） ----------
say("=== 2. More → 账号页 ===")
more = find(ns, rid_sub="MoreLayout") or find(ns, text_sub="More", exact=True)
if more:
    say(f"  点 More ({more['cx']},{more['cy']})")
    tap(more["cx"], more["cy"]); time.sleep(8)
    ns2 = parse(dump_xml("more"))
    say("  More: " + tx(ns2, 14))
    # Me 入口常见为头像/ID 行
    me = find(ns2, text_sub="ID") or find(ns2, text_sub="Me", exact=True) or find(ns2, text_sub="Account")
    if me:
        say(f"  点 '{me['text'][:16]}' ({me['cx']},{me['cy']})")
        tap(me["cx"], me["cy"]); time.sleep(8)
        ns3 = parse(dump_xml("me"))
        say("  ME 页全文: " + " | ".join([x["text"] for x in ns3 if x["text"]])[:500])
        shot_ok = True
    else:
        say("  More 页没找到 ID/Me 行，全量文本已存 u_more.xml")
else:
    say("  !! 没找到 More 入口")

# ---------- 3. 回主界面 → Number tab ----------
say("=== 3. Number tab ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(10)
ns = parse(dump_xml("m2"))
num = find(ns, rid_sub="FindLayout") or find(ns, text_sub="Number", exact=True)
if num:
    say(f"  点 Number ({num['cx']},{num['cy']})")
    tap(num["cx"], num["cy"]); time.sleep(10)
    ns = parse(dump_xml("numtab"))
    say("  Number 页: " + tx(ns, 16))

# ---------- 4. 选号页：clear → 212 → Search ----------
say("=== 4. 选号页搜索 ===")
out = sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
say("  " + out.strip().replace("\n", " ")[:140])
time.sleep(10)

nums_found = []
for rnd in range(1, 11):
    ns = parse(dump_xml(f"s{rnd}"))
    say(f"--- s{rnd} :: " + tx(ns))

    # Welcome GO!
    go = find(ns, rid_sub="continue_click") or find(ns, text_sub="go!", exact=True)
    if go:
        say(f"  GO! ({go['cx']},{go['cy']})")
        tap(go["cx"], go["cy"]); time.sleep(8); continue

    tx_all = [x["text"] for x in ns if x["text"]]
    nums = [t for t in tx_all if re.search(r"\(\d{3}\)\s*\d{3}", t) or re.search(r"\b\d{3}[- ]\d{3}[- ]\d{4}\b", t)]
    if len(nums) >= 3:
        say(f">>> 出号！{len(nums)} 个: {nums[:10]}")
        nums_found = nums
        break

    if "please wait" in " ".join(tx_all).lower():
        say("  Please wait → 等 20s")
        time.sleep(20); continue

    et = find(ns, cls="EditText")
    sbtn = find(ns, rid_sub="private_choose_search_btn") or find(ns, text_sub="Search", exact=True, cls="Button")
    clr = find(ns, rid_sub="private_choose_search_clear")
    if et and (et["text"] or "") and rnd > 1:
        # 输入框已有内容：先清空再输，然后点 Search 按钮
        if clr:
            say(f"  CLEAR ({clr['cx']},{clr['cy']})")
            tap(clr["cx"], clr["cy"]); time.sleep(1)
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 212"], 20); time.sleep(2)
        if sbtn:
            say(f"  SEARCH 按钮 ({sbtn['cx']},{sbtn['cy']})")
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(14)
        else:
            say("  !! 没找到 Search 按钮")
            sh(["shell", "input keyevent 66"], 20); time.sleep(12)
        continue

    if et and not (et["text"] or ""):
        say(f"  输入 212 ({et['cx']},{et['cy']})")
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 212"], 20); time.sleep(2)
        if sbtn:
            say(f"  SEARCH ({sbtn['cx']},{sbtn['cy']})")
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(14)
        continue

    loc = find(ns, rid_sub="include_locate") or find(ns, text_sub="Nearby Area Code")
    if loc:
        say(f"  Nearby ({loc['cx']},{loc['cy']})")
        tap(loc["cx"], loc["cy"]); time.sleep(14); continue

    rnd_opt = find(ns, text_sub="Random Number")
    if rnd_opt:
        say(f"  Random Number ({rnd_opt['cx']},{rnd_opt['cy']})")
        tap(rnd_opt["cx"], rnd_opt["cy"]); time.sleep(14); continue
    break

# ---------- 5. 出号则选第一个 ----------
if nums_found:
    ns = parse(dump_xml("list"))
    node = None
    for n in ns:
        if re.search(r"\(\d{3}\)", n["text"]):
            node = n; break
    if node:
        say(f"=== 选号 {node['text']} ({node['cx']},{node['cy']}) ===")
        tap(node["cx"], node["cy"]); time.sleep(8)
        say("  pick 后: " + tx(parse(dump_xml("picked")), 14))

# ---------- 6. 日志 ----------
pid = sh(["shell", f"pidof {PKG}"], 20).strip()
say(f"=== logcat pid={pid} ===")
if pid:
    full = sh(["logcat", "-d", "--pid", pid.split()[0]], 90)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    keep = [l for l in full.splitlines() if any(k in l for k in
            ("-->", "<--", "userId", "60005", "Disconnect", "seal", "Seal", "register"))]
    say("\n".join(l[:185] for l in keep[-50:]))
# 网络/长连接侧写（全日志，不按 pid）
net = sh(["logcat", "-d"], 60)
open(os.path.join(SHOTS, "logcat_all.txt"), "w").write(net)
keep2 = [l for l in net.splitlines() if any(k in l for k in
         ("Disconnect", "reconnect", "Seal", "seal", "TpClient", "tintin", "connect fail", "unreachable"))]
say("=== 连接侧写 ===\n" + ("\n".join(l[:185] for l in keep2[-25:]) or "(无)"))
LOG.close()