#!/usr/bin/env python3
# drive8.py — 目标：找到并走通"注册"入口，让 userId 落地
#  A. 隐私页 → 主界面，记录顶部连接状态
#  B. am start PasswordLoginActivity（登录/注册页）
#  C. More → Settings 翻注册入口
#  D. 选号页：点 Notice 的 OK，看服务端是否给号
#  E. 拉 Dingtone.db / local_info 完整字节，判断账号是否落地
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

def tx(ns, n=12):
    return " | ".join([x["text"] for x in ns if x["text"]][:n])[:300]

# ---------- A. 隐私页 + 主界面 ----------
for rnd in range(3):
    ns = parse(dump_xml(f"pv{rnd}"))
    blob = " ".join([x["text"] for x in ns if x["text"]]).lower()
    if not ("privacy" in blob and "agree" in blob):
        break
    cb = find(ns, rid_sub="fl_cb_rule_service") or find(ns, rid_sub="cb_rule_service")
    ag = find(ns, rid_sub="btn_agree")
    if cb:
        tap(cb["cx"], cb["cy"]); time.sleep(1); tap(cb["cx"], cb["cy"])
    if ag:
        tap(ag["cx"], ag["cy"])
    time.sleep(6)

say("=== A. MainDingtone ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(20)
for i in range(3):
    ns = parse(dump_xml(f"m{i}"))
    sk = find(ns, text_sub="skip")
    if sk:
        tap(sk["cx"], sk["cy"]); time.sleep(8); continue
    for kw in ("got it", "open", "how to use them", "later"):
        n = find(ns, text_sub=kw)
        if n and len(n["text"]) < 40:
            tap(n["cx"], n["cy"]); time.sleep(6); break
    time.sleep(12)
ns = parse(dump_xml("main"))
say("  顶部/主界面: " + tx(ns))

# ---------- B. 登录/注册页 ----------
say("=== B. PasswordLoginActivity ===")
out = sh(["shell", f"am start -n {PKG}/.activity.PasswordLoginActivity"], 30)
say("  " + out.strip().replace("\n", " ")[:170])
time.sleep(9)
ns = parse(dump_xml("login"))
say("  LOGIN 页: " + " | ".join([x["text"] for x in ns if x["text"]])[:450])
if not [x for x in ns if x["text"]]:
    say("  (登录页无文本，可能未导出或另有入口)")

# 登录页里找注册/邮箱入口
for kw in ("sign up", "register", "email", "create account"):
    n = find(ns, text_sub=kw)
    if n:
        say(f"  找到入口 '{n['text'][:26]}' ({n['cx']},{n['cy']})")
        tap(n["cx"], n["cy"]); time.sleep(8)
        ns2 = parse(dump_xml("signup"))
        say("  注册页: " + " | ".join([x["text"] for x in ns2 if x["text"]])[:450])
        break

# ---------- C. More → Settings ----------
say("=== C. More → Settings ===")
sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
time.sleep(9)
ns = parse(dump_xml("m2"))
more = find(ns, rid_sub="MoreLayout") or find(ns, text_sub="More", exact=True)
if more:
    tap(more["cx"], more["cy"]); time.sleep(7)
    ns = parse(dump_xml("more2"))
    say("  More: " + tx(ns, 16))
    st = find(ns, text_sub="Settings", exact=True)
    if st:
        tap(st["cx"], st["cy"]); time.sleep(8)
        ns = parse(dump_xml("settings"))
        say("  Settings 全文: " + " | ".join([x["text"] for x in ns if x["text"]])[:600])

# ---------- D. 选号页 + 点 Notice OK ----------
say("=== D. 选号页：Search → Notice OK ===")
sh(["shell", f"am start -n {PKG}/.phonenumberadbuy.choose.AdBuyPhoneNumberChooseWithUSActivity"], 30)
time.sleep(9)
nums_found = []
for rnd in range(1, 12):
    ns = parse(dump_xml(f"s{rnd}"))
    t_all = [x["text"] for x in ns if x["text"]]
    say(f"--- s{rnd} :: " + " | ".join(t_all[:9])[:170])

    # Notice 弹窗优先
    okb = find(ns, rid_sub="btn_ok")
    if okb:
        say(f"  Notice OK ({okb['cx']},{okb['cy']})")
        tap(okb["cx"], okb["cy"]); time.sleep(12); continue

    nums = [t for t in t_all if re.search(r"\(\d{3}\)\s*\d{3}", t)]
    if len(nums) >= 3:
        say(f">>> 出号！{len(nums)}: {nums[:10]}")
        nums_found = nums; break
    if "please wait" in " ".join(t_all).lower():
        say("  Please wait 20s"); time.sleep(20); continue

    go = find(ns, rid_sub="continue_click") or find(ns, text_sub="go!", exact=True)
    if go:
        tap(go["cx"], go["cy"]); time.sleep(8); continue

    et = find(ns, cls="EditText")
    sbtn = find(ns, rid_sub="private_choose_search_btn")
    clr = find(ns, rid_sub="private_choose_search_clear")
    if et:
        if et["text"] and clr:
            tap(clr["cx"], clr["cy"]); time.sleep(1)
        tap(et["cx"], et["cy"]); time.sleep(1)
        sh(["shell", "input text 212"], 20); time.sleep(2)
        if sbtn:
            say(f"  CLEAR+212+SEARCH ({sbtn['cx']},{sbtn['cy']})")
            tap(sbtn["cx"], sbtn["cy"]); time.sleep(14)
        continue
    loc = find(ns, rid_sub="include_locate") or find(ns, text_sub="Nearby Area Code")
    if loc:
        tap(loc["cx"], loc["cy"]); time.sleep(14); continue
    break

if nums_found:
    ns = parse(dump_xml("list"))
    node = next((n for n in ns if re.search(r"\(\d{3}\)", n["text"])), None)
    if node:
        say(f"=== 选号 {node['text']} ===")
        tap(node["cx"], node["cy"]); time.sleep(9)
        say("  pick 后: " + tx(parse(dump_xml("picked")), 14))

# ---------- E. 账号落地取证 ----------
say("=== E. 账号落地 ===")
say(sh(["shell", f"ls -la /data/data/{PKG}/databases/"], 30)[:900])
say("-- local_info hexdump 头 --")
say(sh(["shell", f"xxd -l 512 /data/data/{PKG}/files/mmkv/local_info"], 30)[:1400])
say("-- 库里搜 user 表 --")
say(sh(["shell", f"for d in /data/data/{PKG}/databases/*.db; do echo \"== $d\"; sqlite3 $d '.tables' 2>/dev/null; done"], 60)[:1200])

pid = sh(["shell", f"pidof {PKG}"], 20).strip()
if pid:
    full = sh(["logcat", "-d", "--pid", pid.split()[0]], 90)
    open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(full)
    keep = [l for l in full.splitlines() if any(k in l for k in ("-->", "<--", "userId", "60005", "Result", "ErrCode"))]
    say("=== 请求节选 ===")
    say("\n".join(l[:175] for l in keep[-30:]))
LOG.close()