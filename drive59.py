#!/usr/bin/env python3
# drive58.py — ★专攻 2127290149 / 3057604842（Dingtone 支持区号 + 在收码站上）
#   填号 → 发码 → 盯 freereceivesms 号页 → 拿真码 → 真验证 → 设密码
import subprocess, re, time, os, urllib.request, ssl
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
NEWPW = os.environ.get("DT_PW", "Dingtone2024")
CANDS = ["2127290149", "3057604842"]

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

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    return ns

def webpage(url, timeout=18):
    try:
        req = urllib.request.Request(url, headers=UAH)
        with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
            return r.read().decode("utf-8","ignore")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def read_sms(num):
    """freereceivesms 号页 → 短信列表"""
    for u in (f"https://freereceivesms.com/us/{num}/", f"https://freereceivesms.com/us/{num}"):
        b = webpage(u)
        if b.startswith("__ERR__"):
            return None, b
        if len(b) < 3000:
            continue
        items = []
        # 该站短信常以 <tr> 或 div.row 承载
        for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', b, re.S|re.I):
            t = re.sub(r"<[^>]+>", " ", m.group(1)); t = re.sub(r"\s+", " ", t).strip()
            if len(t) > 15: items.append(t)
        if not items:
            for m in re.finditer(r'<div[^>]*>(.*?)</div>', b, re.S|re.I):
                t = re.sub(r"<[^>]+>", " ", m.group(1)); t = re.sub(r"\s+", " ", t).strip()
                if len(t) > 25 and ("code" in t.lower() or "verif" in t.lower() or "dingtone" in t.lower()):
                    items.append(t)
        return items, u
    return None, "no_url"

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

# ---------- 启动 ----------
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

verified = False
for phone in CANDS:
    say(f"===== 试 +1 {phone[:3]}-{phone[3:6]}-{phone[6:]} =====")
    ns = parse(dump("su"))
    ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
        time.sleep(8)
        ns = parse(dump("su2"))
        sk = find(ns, rid_sub="btn_skip")
        if sk: tap(sk["cx"], sk["cy"]); time.sleep(6)
        ns = parse(dump("su3"))
        ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        say("  不在 Sign Up 页")
        continue
    tap(ed["cx"], ed["cy"]); time.sleep(1.5)
    for _ in range(14):
        sh(["shell", "input keyevent 67"], 8)
    typ(phone); time.sleep(2.5)
    ns = parse(dump("f"))
    ftxt = " ".join([x["text"] for x in ns if x["text"]])
    say(f"  填后: {ftxt[:150]}")
    cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
    if cont: tap(cont["cx"], cont["cy"])
    else: tap(628, 98)
    time.sleep(10)
    ns = show("after")
    t = " ".join([x["text"] for x in ns if x["text"]])
    low = t.lower()

    if "password" in low and "log in" in low:
        say("  该号已注册且有密码 → 跳过")
        continue
    if "can not be verified" in low:
        say("  该号被拉黑 → 跳过")
        eb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if eb: tap(eb["cx"], eb["cy"]); time.sleep(4)
        continue
    if "phone number verification" not in low and "correct number" not in low:
        say(f"  未进入验证弹窗，页面: {t[:150]}")
        continue

    # ★接受 → 发码
    ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
    if ok:
        say("  点 OK 发码")
        tap(ok["cx"], ok["cy"]); time.sleep(8)

    # ★容器抓号页被 CF 拦 → 改从 GitHub raw 读"本地投递的码"
    #   本地流程：抓码 → echo 到 code.txt → git push（见 code_relay.sh）
    say("  === 等本地投递的码（轮询 raw.githubusercontent）===")
    code, hit = None, None
    items, u = None, None
    RAW = "https://raw.githubusercontent.com/earthcamel/redroid-arm-probe/main/code.txt"
    for w in range(36):   # 36 x 5s = 180s
        raw = webpage(RAW + f"?t={int(time.time())}", timeout=12)
        if raw and not raw.startswith("__ERR__"):
            v = raw.strip().splitlines()[0].strip() if raw.strip() else ""
            if re.fullmatch(r"\d{4,6}", v):
                code = v
                say(f"    [{(w+1)*5}s] ★拿到本地投递的码: {code}")
                break
            if w % 6 == 0:
                say(f"    [{(w+1)*5}s] code.txt = '{v[:40]}'（还没码）")
        else:
            if w % 6 == 0:
                say(f"    [{(w+1)*5}s] raw 读取失败 {raw}")
        # 同时试一次直抓（万一 CF 放行）
        if w % 4 == 0:
            its, uu = read_sms(phone)
            if its:
                for it in its[:4]:
                    if "ingtone" in it.lower() or "access code" in it.lower():
                        mm = re.search(r"\b(\d{4,6})\b", it)
                        if mm:
                            code, hit = mm.group(1), it
                            say(f"    ★直抓命中: {it[:150]}")
                            break
                if code:
                    break
        time.sleep(5)
    say(f"  >>> code={code}（None=本地没投递/超时）")

    if not code:
        say(f"  没等到码（抓站={'OK' if items else 'FAIL'}）")
        eb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if eb: tap(eb["cx"], eb["cy"]); time.sleep(4)
        continue

    # 填码（自绘键盘）
    ns = parse(dump("codepage"))
    KEYPAD = {"0":"code_keypad_zero","1":"code_keypad_one","2":"code_keypad_two","3":"code_keypad_three",
              "4":"code_keypad_four","5":"code_keypad_five","6":"code_keypad_six","7":"code_keypad_seven",
              "8":"code_keypad_eight","9":"code_keypad_nine"}
    ets = [x for x in ns if x["cls"] == "EditText"]
    if len(ets) >= 2:
        for d in code:
            kb = find(ns, rid_sub=KEYPAD[d])
            if kb: tap(kb["cx"], kb["cy"]); time.sleep(0.8)
    elif ets:
        tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1); typ(code); time.sleep(1)
    ns = show("codefilled")
    btn = (find(ns, rid_sub="continue") or find(ns, text_sub="continue")
           or find(ns, text_sub="verify") or find(ns, text_sub="ok"))
    if btn: tap(btn["cx"], btn["cy"])
    else: tap(628, 98)
    time.sleep(15)
    ns = show("aftercode")
    t3 = " ".join([x["text"] for x in ns if x["text"]])
    if any(k in t3.lower() for k in ("wrong","invalid","incorrect")):
        say("  ✗ 码不对")
        continue
    verified = True
    say("  ★★★ 号码真验证成功！")
    break

say(f"=== verified={verified} ===")
if verified:
    ns = parse(dump("det"))
    det = find(ns, text_sub="continue")
    if det: tap(det["cx"], det["cy"]); time.sleep(12)
    ns = parse(dump("det2"))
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
    say("=== DB（真验证后是否送号）===")
    for tbl in ("private_phone","local_user","local_user_data"):
        out = sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from {tbl}'"], 25).strip()
        say(f"  [{tbl}] {out[:300] if out else '(空)'}")
    # 设密码：已验证账号现在应该允许
    sh(["shell", f"am start -n {PKG}/.activity.MoreMyAccountActivity"], 30)
    time.sleep(10)
    ns = show("acct")
    pw = find(ns, rid_sub="more_setup_password")
    if pw:
        tap(pw["cx"], pw["cy"]); time.sleep(10)
        ns = show("setpw")
        ets3 = [x for x in ns if x["cls"] == "EditText"]
        if ets3:
            say(f"  ★密码框 {len(ets3)} 个 → 能设密码（说明前置已满足）")
            for e in ets3[:2]:
                tap(e["cx"], e["cy"]); time.sleep(1); typ(NEWPW); time.sleep(1)
            okb = find(ns, text_sub="ok") or find(ns, text_sub="save") or find(ns, text_sub="done")
            if okb: tap(okb["cx"], okb["cy"]); time.sleep(13)
            show("afterpw")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
LOG.close()