#!/usr/bin/env python3
# drive55.py — ★用 receive-sms.cc 活跃美国号注册 Dingtone → 盯号页拿真验证码 → 真验证号码
#   真验证成功 ⇒ 身份合格(可能触发首次免费号) + 可密码登录(账号持久化)
import subprocess, re, time, os, urllib.request, ssl
import xml.etree.ElementTree as ET

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
PKG = "me.dingtone.app.im"
NEWPW = os.environ.get("DT_PW", "Dingtone2024")
# receive-sms.cc 活跃美国号（本地实测三号都在收 TikTok/IG 验证码）
PHONES = ["2543207595", "2543207599", "2543207593"]

UAH = {"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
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

LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def show(tag):
    ns = parse(dump(tag))
    say(f"[{tag}] " + " | ".join([x["text"] for x in ns if x["text"]])[:300])
    return ns

def sms_site(num):
    """抓 receive-sms.cc 号页，返回全部短信文本（含时间）"""
    url = f"https://receive-sms.cc/US-Phone-Number/1{num}"
    try:
        req = urllib.request.Request(url, headers=UAH)
        with urllib.request.urlopen(req, context=CTX, timeout=20) as r:
            body = r.read().decode("utf-8", "ignore")
    except Exception as e:
        return None, f"{type(e).__name__}"
    items = []
    for m in re.finditer(r'<div class="col-12[^"]*">(.*?)</div>\s*</div>', body, re.S):
        t = re.sub(r"<[^>]+>", " ", m.group(1))
        t = re.sub(r"\s+", " ", t).strip()
        if len(t) > 12:
            items.append(t)
    return items, url

def wait_code(num, rounds=9, gap=10, tag="dt"):
    """轮询号页等 Dingtone 码；返回 (code, 命中的短信)"""
    seen = set()
    for i in range(rounds):
        items, url = sms_site(num)
        if items is None:
            say(f"    [轮询{i+1}] 抓站失败 {url}")
        else:
            say(f"    [轮询{i+1}] 短信 {len(items)} 条")
            for it in items:
                low = it.lower()
                hit = ("dingtone" in low) or ("access code" in low) or ("dt-" in low)
                if hit and it not in seen:
                    seen.add(it)
                    say(f"      ★命中: {it[:180]}")
                    mm = re.search(r"\b(\d{4,6})\b", it)
                    if mm:
                        return mm.group(1), it
            # 打印最新一条便于观察
            if items:
                say(f"      最新: {items[0][:150]}")
        time.sleep(gap)
    return None, None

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

# ---------- 逐号尝试：填号 → 发码 → 盯号页 ----------
verified = False
used_num = None
for phone in PHONES:
    say(f"=== 试号 +1 {phone[:3]}-{phone[3:6]}-{phone[6:]} ===")
    # 确保在 Sign Up 页
    sh(["shell", f"am start -n {PKG}/.activity.WelcomeActivity"], 30)
    time.sleep(8)
    ns = parse(dump("su"))
    if not find(ns, rid_sub="signup_login_phone_number_area"):
        sk = find(ns, rid_sub="btn_skip")
        if sk:
            tap(sk["cx"], sk["cy"]); time.sleep(7)
            ns = parse(dump("su2"))
    ed = find(ns, rid_sub="signup_login_phone_number_area")
    if not ed:
        say("  没到 Sign Up 页，跳过此号")
        continue
    tap(ed["cx"], ed["cy"]); time.sleep(1)
    # 清空
    for _ in range(12):
        sh(["shell", "input keyevent 67"], 8)
    typ(phone); time.sleep(2)
    ns = parse(dump("filled"))
    say("  填后: " + " | ".join([x["text"] for x in ns if x["text"]])[:160])
    cont = find(ns, rid_sub="signup_login_continue") or find(ns, text_sub="continue")
    if cont:
        tap(cont["cx"], cont["cy"]); time.sleep(10)
    ns = show("confirm")

    t = " ".join([x["text"] for x in ns if x["text"]])
    low = t.lower()
    if "already" in low or "registered" in low or "used" in low:
        say(f"  ✗ 该号已被注册 → 换下一个")
        continue
    # 点 OK 确认发码
    ok = find(ns, rid_sub="button1") or find(ns, text_sub="ok")
    if ok:
        say("  点 OK 发码")
        tap(ok["cx"], ok["cy"]); time.sleep(6)
    used_num = phone

    # ★盯号页等真码
    say("  === 盯 receive-sms.cc 号页等 Dingtone 码 ===")
    code, hit = wait_code(phone, rounds=9, gap=10)
    say(f"  >>> 拿到码: {code}")

    if code:
        # 码页填码（自绘键盘）
        ns = parse(dump("codepage"))
        t2 = " ".join([x["text"] for x in ns if x["text"]])
        say("  码页: " + t2[:180])
        KEYPAD = {"0":"code_keypad_zero","1":"code_keypad_one","2":"code_keypad_two","3":"code_keypad_three",
                  "4":"code_keypad_four","5":"code_keypad_five","6":"code_keypad_six","7":"code_keypad_seven",
                  "8":"code_keypad_eight","9":"code_keypad_nine"}
        ets = [x for x in ns if x["cls"] == "EditText"]
        if len(ets) >= 2:
            for d in code:
                kb = find(ns, rid_sub=KEYPAD[d])
                if kb:
                    tap(kb["cx"], kb["cy"]); time.sleep(0.8)
            ns = show("codefilled")
        elif ets:
            tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
            typ(code); time.sleep(1)
            ns = parse(dump("codefilled"))
        # 提交
        btn = (find(ns, rid_sub="bind_code_access_code_continue") or find(ns, rid_sub="continue")
               or find(ns, text_sub="continue") or find(ns, text_sub="verify") or find(ns, text_sub="ok"))
        if btn:
            tap(btn["cx"], btn["cy"])
        else:
            tap(628, 98)
        time.sleep(14)
        ns = show("aftercode")
        t3 = " ".join([x["text"] for x in ns if x["text"]])
        if any(k in t3.lower() for k in ("wrong", "invalid", "incorrect")):
            say("  ✗ 码不对，继续下一个号")
            continue
        verified = True
        say("  ★★★ 真验证似乎成功，继续后续流程")
        break
    else:
        say(f"  ✗ 号页 {9*10}s 内没等到 Dingtone 码 → 试下一个号")
        # 关掉可能的错误弹窗
        ns = parse(dump("err"))
        eb = find(ns, rid_sub="button2") or find(ns, text_sub="ok")
        if eb:
            tap(eb["cx"], eb["cy"]); time.sleep(5)
        continue

say(f"=== 验证结果: verified={verified} 用号={used_num} ===")

if verified:
    # 后续：Your Details → 昵称 → 权限 → 主界面
    ns = parse(dump("det"))
    det = find(ns, text_sub="continue")
    if det:
        tap(det["cx"], det["cy"]); time.sleep(12)
        ns = parse(dump("det2"))
    ets = [x for x in ns if x["cls"] == "EditText"]
    if ets:
        tap(ets[0]["cx"], ets[0]["cy"]); time.sleep(1)
        typ("Jordan"); time.sleep(1)
        b = find(ns, text_sub="continue") or find(ns, text_sub="done")
        if b:
            tap(b["cx"], b["cy"]); time.sleep(12)
    clear_perm(5, "perm")
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(15)
    clear_perm(3, "perm2")

    # 看 private_phone 有没有号（真验证是否送号）
    say("=== DB 检查（真验证后是否送号）===")
    for tbl in ("private_phone", "local_user", "local_user_data"):
        out = sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db 'select * from {tbl}'"], 25).strip()
        say(f"  [{tbl}] {out[:300] if out else '(空)'}")
    tabs = sh(["shell", f"sqlite3 /data/data/{PKG}/databases/Dingtone.db '.tables'"], 25).strip()
    say(f"  表: {tabs[:400]}")

    # Number tab
    sh(["shell", f"am start -n {PKG}/.activity.MainDingtone"], 30)
    time.sleep(13)
    ns = parse(dump("main"))
    nl = find(ns, rid_sub="FindLayout")
    if nl:
        tap(nl["cx"], nl["cy"]); time.sleep(11)
    ns = show("numtab")

    # Me 页 ID
    mv = find(ns, rid_sub="MoreLayout")
    if mv:
        tap(mv["cx"], mv["cy"]); time.sleep(10)
        ns = show("more")
    idn = None
    for n in ns:
        mm = re.search(r"ID[:\s]*(\d{6,})", n["text"])
        if mm:
            idn = mm.group(1); break
    say(f"  ★账号 ID = {idn}")

pid = (sh(["shell", f"pidof {PKG}"], 20).strip().split() or ["0"])[0]
f2 = sh(["logcat", "-d", "--pid", pid], 70)
open(os.path.join(SHOTS, "logcat_full.txt"), "w").write(f2)
say(f"  userId: {sorted(set(re.findall(r'userId=(\\d+)', f2)))}")
LOG.close()