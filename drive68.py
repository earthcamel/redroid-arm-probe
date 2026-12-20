#!/usr/bin/env python3
# drive68.py — 拿到原版 APK（多源多 UA），装进 redroid，判 PairIP
import subprocess, re, time, os
import xml.etree.ElementTree as ET

SHOTS = "/tmp/shots"
os.makedirs(SHOTS, exist_ok=True)
LOG = open("/tmp/drive_log.txt", "w")
def say(s):
    print(s); LOG.write(s + "\n"); LOG.flush()

def hx(cmd, t=300):
    """宿主机命令"""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

UA_ANDROID = "Dalvik/2.1.0 (Linux; U; Android 13; SM-G998U Build/TP1A.220624.014)"
UA_CHROME  = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

# 源候选：apkpure 直链(多域名) / apkmirror CDN / apkcombo
SOURCES = {
 "com.enflick.android.TextNow": [
   ("apkpure-d",     "https://d.apkpure.com/b/APK/com.enflick.android.TextNow?version=latest", UA_ANDROID),
   ("uptodown-page", "https://textnow.en.uptodown.com/android", UA_CHROME),
   ("uptodown-dl",   "https://textnow.en.uptodown.com/android/download", UA_CHROME),
   ("aptoide-search","https://en.aptoide.com/search?query=textnow", UA_CHROME),
   ("apkmirror-app", "https://www.apkmirror.com/apk/textnow/textnow-free-calls-texting/", UA_CHROME),
 ],
 "com.pinger.textfree": [
   ("apkpure-d",     "https://d.apkpure.com/b/APK/com.pinger.textfree?version=latest", UA_ANDROID),
   ("uptodown-page", "https://textfree.en.uptodown.com/android", UA_CHROME),
   ("apkmirror-app", "https://www.apkmirror.com/apk/pinger/textfree-free-text-calls/", UA_CHROME),
 ],
}

def extract_apk_links(html):
    """页面里找可能的 APK/下载链"""
    out = []
    for pat in (r'(https?://[^"\' ]+\.apk[^"\' ]*)',
                r'href="([^"]*/download/[^"]*)"',
                r'href="([^"]*apk[^"]*)"'):
        for m in re.findall(pat, html, re.I):
            if m not in out:
                out.append(m)
    return out[:12]

def try_grab(pkg, url, ua):
    out = f"/tmp/{pkg}.apk"
    hx(f"rm -f {out}")
    cmd = (f"curl -sL --max-time 240 --compressed "
           f"-H 'User-Agent: {ua}' -H 'Accept: */*' -H 'Accept-Language: en-US,en;q=0.9' "
           f"-o {out} '{url}'; stat -c %s {out} 2>/dev/null || echo 0")
    sz = (hx(cmd, 280).strip().splitlines() or ["0"])[-1].strip()
    try:
        n = int(sz)
    except Exception:
        n = 0
    head = hx(f"head -c 4 {out} 2>/dev/null | xxd -p", 30).strip() if n else ""
    return n, head, out

say("=== 找原版 APK ===")
picked = {}
for pkg, cands in SOURCES.items():
    say(f"\n----- {pkg} -----")
    for label, url, ua in cands:
        n, head, out = try_grab(pkg, url, ua)
        kind = "APK(zip)" if head.startswith("504b") else ("HTML/challenge" if n else "empty")
        say(f"  {label:<20} {n:>10}B  head={head[:8]:<8} → {kind}")
        if head.startswith("504b") and n > 3_000_000:
            picked[pkg] = out
            say("  ★ 拿到真 APK")
            break
        # 是 HTML 的话，抽里面的下载链当下一跳
        if n > 20000:
            try:
                html = open(out, encoding="utf-8", errors="ignore").read()
            except Exception:
                html = ""
            links = extract_apk_links(html)
            say(f"     页面 {len(html)}B，抽到候选链 {len(links)}: {links[:4]}")
            for lk in links[:3]:
                if lk.startswith("/"):
                    from urllib.parse import urljoin
                    lk = urljoin(url, lk)
                n2, head2, _ = try_grab(pkg + "_h", lk, UA_CHROME)
                say(f"       -> {lk[:70]} {n2}B head={head2[:8]} ")
                if head2.startswith("504b") and n2 > 3_000_000:
                    hx(f"mv /tmp/{pkg}_h.apk {out}")
                    picked[pkg] = out
                    say("  ★ 二跳拿到真 APK")
                    break
            if pkg in picked:
                break
        time.sleep(2)

say(f"\n=== 拿到 {len(picked)} 个 APK: {list(picked)} ===")
if not picked:
    say("✗ 全部源失败，本轮只能交付诊断")

# 拿到就装 + 跑
def adb(a, t=240):
    try:
        r = subprocess.run(["adb","-s",os.environ.get("SERIAL","127.0.0.1:5555")]+a,
                           capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__ERR__{type(e).__name__}"

def dump(tag):
    x=""
    for _ in range(3):
        adb(["shell","uiautomator dump /sdcard/u.xml"],45)
        x=adb(["shell","cat /sdcard/u.xml"],25)
        if "<" in x and "node" in x: break
        time.sleep(2)
    if "<" in x and "</hierarchy>" not in x: x=""
    if "<" in x: open(os.path.join(SHOTS,f"u_{tag}.xml"),"w").write(x)
    return x

def parse(xml):
    out=[]
    if "<" not in xml: return out
    try: root=ET.fromstring(xml[xml.index("<"):])
    except Exception: return out
    for n in root.iter("node"):
        b=n.get("bounds") or ""
        m=re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]",b)
        if not m: continue
        x1,y1,x2,y2=map(int,m.groups())
        if x2<=x1 or y2<=y1: continue
        out.append(dict(text=(n.get("text") or "").strip(),rid=(n.get("resource-id") or ""),
                        cls=(n.get("class") or "").split(".")[-1],cx=(x1+x2)//2,cy=(y1+y2)//2))
    return out

for pkg, apk in picked.items():
    say(f"\n===== 装 {pkg} =====")
    r = adb(["install","-r","-g",apk], 360)
    say("  install: " + r.strip()[-260:])
    if "Success" not in r:
        continue
    adb(["shell","logcat -c"],20)
    adb(["shell",f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1"],60)
    time.sleep(25)
    pid = adb(["shell",f"pidof {pkg}"],20).strip()
    say(f"  pid={pid or '(空)'}")
    ns=parse(dump(pkg.split('.')[-1]))
    say("  界面: " + " | ".join([x["text"] for x in ns if x["text"]])[:260])
    lg=adb(["logcat","-d"],70)
    open(os.path.join(SHOTS,f"lc_{pkg}.txt"),"w").write(lg)
    sig=[l for l in lg.splitlines() if any(k in l for k in
         ("FATAL","AndroidRuntime","pairip","PairIP","integrity","Integrity","attest"))]
    say(f"  crash/PairIP/integrity 日志 {len(sig)} 条:")
    for l in sig[:10]:
        say("    "+l.strip()[:190])
    say("  ★判: " + ("活了（PairIP 未拦）" if pid else "崩/退"))

say("\n=== 收工 ===")
LOG.close()