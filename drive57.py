#!/usr/bin/env python3
# drive56.py — 批量试 freereceivesms/sms-online 的新鲜美国号，找"Dingtone 不拒绝"的号
#   每号只判断：接受 / 拒绝(black list) ；接受的号立刻盯号页看能否拿码
import subprocess, re, time, os, urllib.request, ssl
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"

# freereceivesms 的一批号（本地抓到的，与 receive-sms.cc 完全不同）
CANDS = ["3664317539","2482529739","7432403272","6039950231","6162904619",
         "2772069899","3412178383","2363267797","5094900808","4916991900",
         "8046101470","4818250984","5158177357","5714788202","3142244371"]

UAH = {"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
       "Accept-Language":"en-US,en;q=0.9"}
CTX = ssl.create_default_context(); CTX.check_hostname=False; CTX.verify_mode=ssl.CERT_NONE

def sh(a, t=30):
    try:
        r = subprocess.run(ADB + a, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""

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
                        cls=(n.get("class") or "").split(".")[-1], cx=(x1 + x2)//2, cy=(y1 + y2)//2))
    return out

def tap(x, y): sh(["shell", f"input tap {x} {y}"], 25)
def typ(s): sh(["shell", f"input text {s}"], 25)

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

def webpage(url):
    try:
        req = urllib.request.Request(url, headers=UAH)
        with urllib.request.urlopen(req, context=CTX, timeout=18) as r:
            return r.read().decode("utf-8","ignore")
    except Exception as e:
        return None

def read_sms(num):
    """从 freereceivesms / sms-online 抓该号短信"""
    urls = [f"https://freereceivesms.com/us/{num}/",
            f"https://freereceivesms.com/us/{num}",
            f"https://sms-online.co/receive-free-sms/{num}"]
    for u in urls:
        b = webpage(u)
        if b and len(b) > 3000:
            items = []
            for m in re.finditer(r'<div[^>]*class="[^"]*(?:sms|msg|message)[^"]*"[^>]*>(.*?)</div>', b, re.S|re.I):
                t = re.sub(r"<[^>]+>"," ", m.group(1)); t = re.sub(r"\s+"," ",t).strip()
                if len(t) > 12: items.append(t)
            return items, u
    return None, None

# ---------- 启动到 Sign Up 页 ----------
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

say("=== 批量试号 START ===")
accepted, rejected, unknown = [], [], []
for idx, phone in enumerate(CANDS):
    # 确保在 Sign Up 页
    ns = parse(dump(f"s{idx}"))
    ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
        time.sleep(7)
        ns = parse(dump(f"s{idx}b"))
        sk = find(ns, rid_sub="btn_skip")
        if sk:
            tap(sk["cx"], sk["cy"]); time.sleep(6)
            ns = parse(dump(f"s{idx}c"))
        ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        say(f"[{idx+1}] 不在 Sign Up 页，终止批量")
        break
    tap(ed["cx"], ed["cy"]); time.sleep(1.5)
    # 清空（长按全选+删 或 多次退格）
    for _ in range(14):
        sh(["shell", "input keyevent 67"], 8)
    time.sleep(0.5)
    typ(phone); time.sleep(2.5)
    ns = parse(dump(f"f{idx}"))
    ftxt = " ".join([x["text"] for x in ns if x["text"]])
    if phone[-4:] not in ftxt.replace("-", "").replace(" ", ""):
        say(f"[{idx+1}] 填号未生效，重填")
        ed2 = find(ns, rid_sub="signup_login_phone_number_area")
        if ed2:
            tap(ed2["cx"], ed2["cy"]); time.sleep(1)
            for _ in range(14):
                sh(["shell", "input keyevent 67"], 8)
            typ(phone); time.sleep(2.5)
            ns = parse(dump(f"f{idx}b"))
    # Continue：rid → 文本 → 固定坐标(628,98) 三兜底
    cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
    if cont:
        tap(cont["cx"], cont["cy"])
    else:
        say(f"[{idx+1}] 用坐标点 Continue")
        tap(628, 98)
    time.sleep(9)
    ns = parse(dump(f"r{idx}"))
    t = " ".join([x["text"] for x in ns if x["text"]])
    low = t.lower()

    if "can not be verified" in low or "cannot be verified" in low:
        rejected.append(phone)
        say(f"[{idx+1}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  ✗ 拒（黑名单）")
    elif "phone number verification" in low or "is this your correct number" in low:
        accepted.append(phone)
        say(f"[{idx+1}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  ★接受！")
        # 立刻盯号页
        ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
        if ok:
            tap(ok["cx"], ok["cy"]); time.sleep(5)
        say("      抓号页看能否拿码…")
        for w in range(7):
            items, u = read_sms(phone)
            if items is None:
                say(f"        [{(w+1)*10}s] 抓站失败")
            else:
                say(f"        [{(w+1)*10}s] 短信 {len(items)} 条 url={u}")
                for it in items[:3]:
                    say(f"          · {it[:140]}")
                hit = [i for i in items if "ingtone" in i.lower() or "access code" in i.lower()]
                if hit:
                    say(f"        ★★★ 命中 Dingtone 码: {hit[0][:160]}")
                    break
            time.sleep(10)
        # 关掉弹窗回到 Sign Up
        eb = find(ns, rid_sub="button2") or find(ns, text_sub="ok") or find(ns, text_sub="wrong number")
        if eb:
            tap(eb["cx"], eb["cy"]); time.sleep(5)
        sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
        time.sleep(6)
    elif "enter your password" in low or "log in to dingtone and add this device" in low:
        accepted.append(phone)
        say(f"[{idx+1}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  ★★已注册+有密码(能收Dingtone码)")
    elif "invalid" in low:
        rejected.append(phone)
        say(f"[{idx+1}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  ✗ 格式非法")
    else:
        unknown.append((phone, t[:80]))
        say(f"[{idx+1}] +1 {phone[:3]}-{phone[3:6]}-{phone[6:]}  ? 未知: {t[:100]}")
        eb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if eb:
            tap(eb["cx"], eb["cy"]); time.sleep(4)
        sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
        time.sleep(6)

say("=== 汇总 ===")
say(f"  接受({len(accepted)}): {accepted}")
say(f"  拒绝({len(rejected)}): {len(rejected)} 个")
say(f"  未知({len(unknown)}): {[u[0] for u in unknown]}")
LOG.close()