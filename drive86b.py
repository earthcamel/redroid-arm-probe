#!/usr/bin/env python3
# drive86b.py — 重起后：等设备回来 → 验证 zygisk/PIF/指纹 → Talkatone 测
import subprocess, os, time, re, sys, atexit

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]

def ui_dump(tag):
    return sh_cmd(ADB + ["shell", f"uiautomator dump /sdcard/ui_{tag}.xml && cat /sdcard/ui_{tag}.xml"], 60, f"ud_{tag}")

def ui_texts(x):
    return [t for t in re.findall(r'text="([^"]+)"', x) if t.strip()]

def ui_tap(x, needle):
    for m in re.finditer(r'<node[^>]*>', x):
        n = m.group(0)
        if needle in n:
            b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
            if b:
                cx = (int(b.group(1)) + int(b.group(3))) // 2
                cy = (int(b.group(2)) + int(b.group(4))) // 2
                sh_cmd(ADB + ["shell", f"input tap {cx} {cy}"], 30, "tap")
                return (cx, cy)
    return None
PKG = "com.pinger.textfree"
LOG = open("/tmp/drive_log.txt", "a")
atexit.register(lambda: LOG.close())

T0 = time.time()

def say(s):
    el = int(time.time() - T0)
    print(f"{s}  @{el}s"); LOG.write(f"{s}  @{el}s" + "\n"); LOG.flush()

def sh_cmd(args, t=60, tag="c"):
    out = f"/tmp/_o_{tag}.txt"
    try:
        with open(out, "wb") as f:
            p = subprocess.Popen(["timeout", "-k", "3", str(t)] + [str(a) for a in args],
                                 stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            try:
                p.wait(timeout=t + 15)
            except subprocess.TimeoutExpired:
                p.kill()
                try:
                    p.wait(timeout=5)
                except Exception:
                    pass
    except Exception as e:
        return f"__EXC__ {e}"
    try:
        return open(out, encoding="utf-8", errors="ignore").read().strip()
    except Exception:
        return ""

say("=== 86b.1 等设备 ===")
t0 = time.time()
dev = False
for i in range(1, 25):
    sh_cmd(["adb", "start-server"], 15, "ss")
    sh_cmd(["adb", "connect", "127.0.0.1:5555"], 15, "cn")
    st = sh_cmd(ADB + ["get-state"], 15, "st")
    say(f"  [{i}] {int(time.time()-t0)}s state={st[:50]}")
    if st.strip() == "device":
        dev = True
        break
    time.sleep(5)

if dev:
    for i in range(1, 5):
        sh_cmd(ADB + ["root"], 30, f"rt{i}")
        time.sleep(4)
        who = sh_cmd(ADB + ["shell", "id"], 15, f"id{i}")
        say(f"  root[{i}]: {who[:80]}")
        if "uid=0" in who:
            break
    say("=== 86b.2 验证 ===")
    say("  settings: " + sh_cmd(ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60, "v1")[:200])
    say("  modules: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 60, "v2")[:200])
    say("  fp: " + sh_cmd(ADB + ["shell", "getprop ro.build.fingerprint"], 30, "v3")[:150])
    say("  brand: " + sh_cmd(ADB + ["shell", "getprop ro.product.brand"], 30, "v4")[:80])
    say("  zygisk log: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'zygisk|playintegrity' | tail -5"], 60, "v5")[:300])
    say("  diag props: " + sh_cmd(ADB + ["shell", "getprop ro.debuggable; getprop ro.secure; getprop ro.build.type; getprop ro.boot.verifiedbootstate"], 30, "d1")[:200])
    say("  diag ps: " + sh_cmd(ADB + ["shell", "ps -A | grep -iE 'zygisk|magisk'"], 30, "d2")[:300])
    say("  diag pif dir: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules/playintegrityfix"], 30, "d3")[:300])
    say("  diag zygote maps: " + sh_cmd(ADB + ["shell", "cat /proc/$(pidof zygote64)/maps | grep -iE 'zygisk|magisk' | head -5"], 30, "d4")[:300])
    say("  diag logcat: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'pif|playintegrity|integrityfix' | tail -20"], 60, "d5")[:800])
    say("  ver gms: " + sh_cmd(ADB + ["shell", "dumpsys package com.google.android.gms | grep -m1 versionName"], 30, "g1")[:120])
    say("  tricky ps: " + sh_cmd(ADB + ["shell", "ps -A | grep -i tricky"], 30, "g4")[:200])
    say("  tricky dir: " + sh_cmd(ADB + ["shell", "ls -la /data/adb/tricky_store"], 30, "g5")[:300])
    say("  ver vending: " + sh_cmd(ADB + ["shell", "dumpsys package com.android.vending | grep -m1 versionName"], 30, "g2")[:120])
    for k in range(1, 4):
        v = sh_cmd(ADB + ["shell", "dumpsys package com.google.android.gms | grep -m1 versionName"], 30, f"gm{k}")
        say(f"  gms[{k}]: " + v[:120])
        if k < 3: time.sleep(45)

    say("=== 86b.3 TextFree 13.33 (xapk base+splits) ===")
    apks = sorted([p for p in os.listdir("/tmp/tfx") if p.endswith(".apk")])
    say("  tfx apks: " + ",".join(apks))
    sh_cmd(ADB + ["shell", "settings put global package_verifier_enable 0"], 30, "v1")
    sh_cmd(ADB + ["shell", "settings put global verifier_verify_adb_installs 0"], 30, "v2")
    say("  verifier: " + sh_cmd(ADB + ["shell", "settings get global package_verifier_enable; settings get global verifier_verify_adb_installs"], 30, "v3").replace("\n", ",")[:60])
    names = ["/tmp/tfx/" + p for p in apks]
    say("  install-multiple: " + sh_cmd(ADB + ["install-multiple", "-i", "com.android.vending", "-r", "-d"] + names, 420, "i1")[-400:])
    say("  inst logcat: " + sh_cmd(ADB + ["shell", "logcat -d -t 3000 | grep -iE 'PackageManager|installd|PackageInstaller|dex2oat|apk' | tail -40"], 60, "i2")[:2200])
    say("  inst ps: " + sh_cmd(ADB + ["shell", "ps -A | grep -iE 'installd|dex2oat'"], 30, "i3")[:400])
    say("  df data: " + sh_cmd(ADB + ["shell", "df -h /data"], 30, "i4")[:400])
    say("  vending enable: " + sh_cmd(ADB + ["shell", "pm enable --user 0 com.android.vending"], 30, "dv")[:200])
    time.sleep(2)
    sh_cmd(ADB + ["shell", "logcat -c"], 20, "lc0")
    sh_cmd(ADB + ["shell", "nohup logcat -v time -s server:V FirebaseAppCheck:V PIF:V TrickyStore:V > /data/local/tmp/srv.log 2>&1 &"], 20, "lc1")
    for attempt in range(1, 7):
        say(f"  --- try {attempt}: force-stop vending ---")
        sh_cmd(ADB + ["shell", "am force-stop com.android.vending"], 30, f"fs{attempt}")
        time.sleep(2)
        say("  am: " + sh_cmd(ADB + ["shell", f"am start -n {PKG}/com.pinger.textfree.call.activities.TFSplash"], 60, f"a{attempt}")[:200])
        time.sleep(8)
        top = sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 60, f"t{attempt}")
        say("  top: " + top[:200])
        u = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u.xml && cat /sdcard/u.xml"], 60, f"u{attempt}")
        say("  文字: " + " | ".join(re.findall(r'text="([^"]+)"', u))[:400])
        if "talkatone" in top:
            break

    say("  magisk logcat: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'zygisk|magisk' | tail -12"], 60, "m1")[:600])

    say("=== 86b.3b boot props ===")
    pcmd = "getprop ro.boot.verifiedbootstate; getprop ro.boot.flash.locked; getprop ro.secureboot.lockstate; getprop vendor.boot.verifiedbootstate; getprop ro.boot.vbmeta.device_state; getprop ro.boot.veritymode"
    say("  bp0: " + " ,".join(sh_cmd(ADB + ["shell", pcmd], 30, "bp0").splitlines())[:400])
    say("  bc: " + sh_cmd(ADB + ["shell", "getprop sys.boot_completed"], 30, "bc").strip()[:20])
    say("  pif svc: " + sh_cmd(ADB + ["shell", "sh /data/adb/modules/playintegrityfix/service.sh; echo rc=$?"], 40, "bp1")[-200:])
    say("  bp1: " + " ,".join(sh_cmd(ADB + ["shell", pcmd], 30, "bp2").splitlines())[:400])
    rps = ("which resetprop; "
           "resetprop -n ro.boot.verifiedbootstate green; "
           "resetprop -n ro.boot.flash.locked 1; "
           "resetprop -n ro.secureboot.lockstate locked; "
           "resetprop -n ro.boot.vbmeta.device_state locked; "
           "resetprop -n ro.boot.veritymode enforcing; "
           "resetprop -n vendor.boot.verifiedbootstate green; "
           "resetprop -n sys.oem_unlock_allowed 0; echo rc=$?")
    say("  rp: " + sh_cmd(ADB + ["shell", rps], 40, "rp1")[:400])
    say("  bp2: " + " ,".join(sh_cmd(ADB + ["shell", pcmd], 30, "rp2").splitlines())[:400])
    say("=== 86b.3c pif.prop check ===")
    say("  pifprop: " + sh_cmd(ADB + ["shell", "cat /data/adb/modules/playintegrityfix/pif.prop 2>&1 | tr '\\n' ' '"], 30, "po0")[:900])
    say("  secpatch: " + sh_cmd(ADB + ["shell", "cat /data/adb/tricky_store/security_patch.txt 2>&1 | tr '\\n' ' '"], 30, "po3")[:300])
    say("=== 86b.4 spic verdict ===")
    say("  install: " + sh_cmd(ADB + ["install", "-r", "/tmp/spic.apk"], 120, "s1")[-300:])
    say("  am: " + sh_cmd(ADB + ["shell", "am start -n com.henrikherzig.playintegritychecker/.MainActivity"], 60, "s2")[:200])
    time.sleep(10)
    u = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u.xml && cat /sdcard/u.xml"], 60, "s3")
    say("  ui1: " + " | ".join(re.findall(r'text="([^"]+)"', u))[:600])
    tgt = None
    for tm in re.finditer(r'<node[^>]*>', u):
        tag = tm.group(0)
        if 'Play Integrity' in tag and 'Request' in tag:
            b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
            if b:
                x1, y1, x2, y2 = map(int, b.groups())
                tgt = ((x1 + x2) // 2, (y1 + y2) // 2)
                break
    say(f"  btn: {tgt}")
    if tgt:
        sh_cmd(ADB + ["shell", f"input tap {tgt[0]} {tgt[1]}"], 30, "s4")
        time.sleep(15)
        u2 = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u2.xml && cat /sdcard/u2.xml"], 60, "s5")
        say("  ui2: " + " | ".join(re.findall(r'text="([^"]+)"', u2))[:1200])
    say("  spic logcat: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'integrity|playintegritychecker' | tail -20"], 60, "s6")[:1200])
    say("  tricky log: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'tricky|TrickyStore' | tail -25"], 60, "s7")[:1500])
    sh_cmd(ADB + ["shell", "input swipe 360 900 360 300 300"], 30, "s8")
    time.sleep(2)
    u3 = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u3.xml && cat /sdcard/u3.xml"], 60, "s9")
    say("  ui3: " + " | ".join(re.findall(r'text="([^"]+)"', u3))[:1200])

    say("--- 86b.4b target 去 ! 再测 ---")
    say("  tg: " + sh_cmd(ADB + ["shell", "sed -i 's/^com.google.android.gms!$/com.google.android.gms/' /data/adb/tricky_store/target.txt; cat /data/adb/tricky_store/target.txt"], 30, "tg1")[:200].replace("\n", " "))
    time.sleep(3)
    sh_cmd(ADB + ["shell", "am force-stop com.henrikherzig.playintegritychecker"], 30, "tg2")
    time.sleep(1)
    sh_cmd(ADB + ["shell", "am start -n com.henrikherzig.playintegritychecker/.MainActivity"], 60, "tg3")
    time.sleep(8)
    if tgt:
        sh_cmd(ADB + ["shell", f"input tap {tgt[0]} {tgt[1]}"], 30, "tg4")
        time.sleep(15)
    u5 = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u5.xml && cat /sdcard/u5.xml"], 60, "tg5")
    say("  ui5: " + " | ".join(re.findall(r'text="([^"]+)"', u5))[:800])

    say("=== 86b.5 KeyAttestation ===")
    say("  install: " + sh_cmd(ADB + ["install", "-r", "/tmp/keyatt.apk"], 120, "ka1")[-200:])
    say("  tg2: " + sh_cmd(ADB + ["shell", "grep -q keyattestation /data/adb/tricky_store/target.txt || echo io.github.vvb2060.keyattestation >> /data/adb/tricky_store/target.txt; cat /data/adb/tricky_store/target.txt"], 30, "ka2")[:300].replace("\n", " "))
    rs = sh_cmd(ADB + ["shell", "cmd package resolve-activity --brief io.github.vvb2060.keyattestation"], 30, "ka3")
    say("  resolve: " + rs.replace("\n", " ")[:200])
    comp = ""
    mm = re.search(r'([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)', rs)
    if mm:
        comp = mm.group(1)
    say("  am: " + sh_cmd(ADB + ["shell", f"am start -n {comp}" if comp else "am start -a android.intent.action.MAIN -p io.github.vvb2060.keyattestation"], 60, "ka3b")[:200])
    time.sleep(10)
    k1 = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/ka.xml && cat /sdcard/ka.xml"], 60, "ka4")
    say("  ka ui1: " + " | ".join(re.findall(r'text="([^"]+)"', k1))[:900])
    time.sleep(3)
    k2 = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/ka2.xml && cat /sdcard/ka2.xml"], 60, "ka5")
    say("  ka ui2: " + " | ".join(re.findall(r'text="([^"]+)"', k2))[:900])


    say("=== 86b.7 LSPosed Manager ===")
    say("  pkgs: " + sh_cmd(ADB + ["shell", "pm list packages | grep -i lsp"], 30, "m0")[:200])
    say("  install mgr: " + sh_cmd(ADB + ["shell", "pm install -r /data/adb/modules/zygisk_lsposed/manager.apk"], 120, "m1")[-200:])
    rs = sh_cmd(ADB + ["shell", "cmd package resolve-activity --brief org.lsposed.manager"], 30, "m2")
    say("  resolve: " + rs.replace("\n", " ")[:200])
    comp = ""
    m = re.search(r'([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)', rs)
    if m:
        comp = m.group(1)
    say("  am: " + sh_cmd(ADB + ["shell", f"am start -n {comp}" if comp else "am start -a android.intent.action.MAIN -p org.lsposed.manager"], 60, "m2b")[:300])
    time.sleep(8)
    say("  resumed: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep -m2 -iE 'ResumedActivity|topResumedActivity'"], 30, "m3").replace("\n", " ")[:300])
    x1 = ui_dump("m1")
    say("  ui: " + " | ".join(ui_texts(x1))[:900])
    say("  lsp log: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'lsposed|lspd' | tail -20"], 60, "m4")[:900])

    ui_tap(x1, "Never show")
    time.sleep(2)
    x2 = ui_dump("m2")
    say("  ui2: " + " | ".join(ui_texts(x2))[:900])
    for cand in ["Settings", "\u8bbe\u7f6e"]:
        if ui_tap(x2, cand):
            say("  tapped: " + cand)
            break
    time.sleep(3)
    x3 = ui_dump("m3")
    say("  ui3: " + " | ".join(ui_texts(x3))[:900])
    say("  x3raw: " + x3[:1800].replace("\n", " "))
    d3 = re.findall(r'content-desc="([^"]+)"', x3)
    say("  x3desc: " + " | ".join(t for t in d3 if t.strip())[:400])
    for cand in ["Developer mode", "Developer", "\u5f00\u53d1\u8005\u6a21\u5f0f", "\u5f00\u53d1\u8005"]:
        if ui_tap(x3, cand):
            say("  tapped: " + cand)
            break
    time.sleep(3)
    x4 = ui_dump("m4")
    say("  ui4: " + " | ".join(ui_texts(x4))[:900])
    tx = ""
    for k in range(1, 9):
        sh_cmd(ADB + ["shell", "input swipe 360 900 360 300 300"], 30, "sw")
        time.sleep(2)
        xk = ui_dump("m4_%d" % k)
        tx = " | ".join(ui_texts(xk))
        say("  ui4_%d: " % k + tx[:900])
        if "Developer" in tx:
            break
    if "Developer" in tx:
        sh_cmd(ADB + ["shell", "input swipe 360 800 360 500 400"], 30, "sw2")
        time.sleep(2)
        xd = ui_dump("m4d")
        say("  ui4d: " + " | ".join(ui_texts(xd))[:800])
        for m in re.finditer(r'<node[^>]*>', xd):
            if "Developer" in m.group(0):
                say("  devnode: " + m.group(0)[:400])
                break
        dv = None
        for m in re.finditer(r'<node[^>]*>', xd):
            if "Developer" in m.group(0):
                dv = m.group(0)
                break
        ymid = None
        if dv:
            bb = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', dv)
            if bb:
                ymid = (int(bb.group(2)) + int(bb.group(4))) // 2
        if ymid:
            for m in re.finditer(r'<node[^>]*>', xd):
                n = m.group(0)
                if 'checkable="true"' in n:
                    bb = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
                    if bb and int(bb.group(2)) <= ymid <= int(bb.group(4)):
                        cx = (int(bb.group(1)) + int(bb.group(3))) // 2
                        cy = (int(bb.group(2)) + int(bb.group(4))) // 2
                        say("  sw: " + n[:260])
                        sh_cmd(ADB + ["shell", f"input tap {cx} {cy}"], 30, "sw3")
                        break
        time.sleep(3)
        x6 = ui_dump("m6")
        say("  ui6: " + " | ".join(ui_texts(x6))[:900])
        say("  checked: " + ",".join(re.findall(r'checked="(true)"', x6))[:200])
        say("  lspctl2: " + sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl --help"], 60, "lc3")[-1500:])
        say("  modhelp: " + sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl module --help"], 60, "lc4")[:1200])
        say("  scopehelp: " + sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl scope --help"], 60, "lc5")[:1200])

    say("=== 86b.9 pairipfix enable ===")
    pl = sh_cmd(ADB + ["shell", "pm list packages | grep -i -E 'pairip|ahmedmani'"], 30, "pp0")
    say("  ppkg: " + pl[:300])
    mm = re.search(r'package:(\S+)', pl)
    ppkg = mm.group(1) if mm else ""
    if ppkg:
        say("  mlist: " + sh_cmd(ADB + ["shell", "su -c '/data/adb/modules/zygisk_lsposed/lspctl module list'"], 60, "pp1")[:800])
        say("  men: " + sh_cmd(ADB + ["shell", f"su -c '/data/adb/modules/zygisk_lsposed/lspctl module enable --user=0 {ppkg}'"], 60, "pp2")[:400])
        say("  sad: " + sh_cmd(ADB + ["shell", f"su -c '/data/adb/modules/zygisk_lsposed/lspctl scope add --user=0 {ppkg} com.pinger.textfree'"], 60, "pp3")[:400])
        say("  slist: " + sh_cmd(ADB + ["shell", f"su -c '/data/adb/modules/zygisk_lsposed/lspctl scope list {ppkg}'"], 60, "pp4")[:400])
    sh_cmd(ADB + ["shell", "am force-stop com.pinger.textfree"], 30, "pp5")
    time.sleep(2)
    say("  am: " + sh_cmd(ADB + ["shell", "am start -n com.pinger.textfree/com.pinger.textfree.call.activities.TFSplash"], 60, "pp6")[:200])
    time.sleep(10)
    say("  top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "pp7")[:200])
    uu = sh_cmd(ADB + ["shell", "uiautomator dump /sdcard/u9.xml && cat /sdcard/u9.xml"], 60, "pp8")
    say("  ui: " + " | ".join(re.findall(r'text="([^"]+)"', uu))[:600])
    say("  plog: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'pairip|PairIPFix' | tail -25"], 60, "pp9")[:1000])

    say("=== 86b.10 root shell check ===")
    say("  id: " + sh_cmd(ADB + ["shell", "id; cat /proc/self/attr/current"], 30, "x0")[:300].replace("\n", " "))
    say("  ls mod: " + sh_cmd(ADB + ["shell", "ls -la /data/adb/modules/zygisk_lsposed/ /data/adb/modules/zygisk_lsposed/bin 2>/dev/null"], 30, "x1")[:700].replace("\n", " "))
    say("  st: " + sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl status"], 30, "x2")[:300].replace("\n", " "))
    say("  str: " + sh_cmd(ADB + ["shell", "grep -a -o -E '.{0,90}ADB root shell.{0,90}' /data/adb/modules/zygisk_lsposed/bin/lspctl 2>/dev/null | head -3"], 30, "x3")[:500])
    say("  ldlog: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'lspd|lsposed' | tail -25"], 60, "x4")[:1000])
    say("  cat lspctl: " + sh_cmd(ADB + ["shell", "cat /data/adb/modules/zygisk_lsposed/lspctl"], 30, "x5")[:600].replace("\n", " | "))
    say("  dstr: " + sh_cmd(ADB + ["shell", "grep -a -o -E '.{0,120}ADB root shell.{0,120}' /data/adb/modules/zygisk_lsposed/daemon.apk 2>/dev/null | head -2"], 60, "x6")[:600])
    say("  dbg: " + sh_cmd(ADB + ["shell", "logcat -c; /data/adb/modules/zygisk_lsposed/lspctl module list; logcat -d | grep -iE 'lspd|LSPosed' | tail -20"], 60, "x7")[:1200].replace("\n", " | "))

    say("=== 86b.11 lspd db inspect ===")
    say("  pull: " + sh_cmd(ADB + ["pull", "/data/adb/lspd/config/modules_config.db", "/tmp/mc.db"], 60, "db0")[:200])
    sh_cmd(ADB + ["pull", "/data/adb/lspd/config/modules_config.db-wal", "/tmp/mc.db-wal"], 60, "db1")
    sh_cmd(ADB + ["pull", "/data/adb/lspd/config/modules_config.db-shm", "/tmp/mc.db-shm"], 60, "db2")
    try:
        import sqlite3
        con = sqlite3.connect('/tmp/mc.db')
        for r in con.execute("select type,name,sql from sqlite_master"):
            say("  schema: " + str(r)[:600])
        for t in [r[0] for r in con.execute("select name from sqlite_master where type='table'")]:
            try:
                rows = con.execute(f"select * from {t} limit 20").fetchall()
                say(f"  rows {t}: " + str(rows)[:800])
            except Exception as e:
                say(f"  rows {t} err {e}")
        con.close()
    except Exception as e:
        say("  db err: " + str(e)[:200])

    say("=== 86b.8 lspd files ===")
    say("  ls lspd: " + sh_cmd(ADB + ["shell", "ls -R /data/adb/lspd 2>/dev/null | head -60"], 30, "d0")[:500].replace("\n", " "))
    say("  grep dev: " + sh_cmd(ADB + ["shell", "grep -rli developer /data/adb/lspd /data/data/org.lsposed.manager /data/user/0/org.lsposed.manager 2>/dev/null | head"], 60, "d1")[:300])
    say("  sp: " + sh_cmd(ADB + ["shell", "ls /data/data/org.lsposed.manager/shared_prefs 2>/dev/null; head -c 600 /data/data/org.lsposed.manager/shared_prefs/*.xml 2>/dev/null"], 30, "d2")[:700].replace("\n", " "))
    say("  mgr strings: " + sh_cmd(ADB + ["shell", "grep -a -o -iE '.{0,40}developer.{0,60}' /data/adb/modules/zygisk_lsposed/manager.apk | head -20"], 60, "d3")[:900])
    say("  db tables: " + sh_cmd(ADB + ["shell", "ls -la /data/adb/lspd/config/"], 30, "d4")[:300].replace("\n", " "))
    say("=== 86b.6 lspctl ===")
    say("  ls lsp: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules/zygisk_lsposed"], 30, "lc0")[:300])
    say("  ps lsp: " + sh_cmd(ADB + ["shell", "ps -A | grep -i lsp"], 30, "lc1")[:300])
    say("  help: " + sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl --help"], 60, "lc2")[:1500])

    lc = sh_cmd(ADB + ["logcat", "-d"], 80, "i6")
    lines = [l for l in lc.splitlines() if re.search(r"ntegrity|pairip|PlayCore|pinger|talkatone|Finsky:|PIF     :", l, re.I)]
    say("\n".join(lines[-60:])[:3000])
else:
    say("  设备没回来 (dev False)")

say("=== 86b done ===")

say("=== 86b.12 scope fix + restart lspd + Talkatone ===")
try:
    pl3 = sh_cmd(ADB + ["shell", "pm list packages | grep -i pairip"], 30, "z0")
    mm3 = re.search(r'package:(\S+)', pl3)
    pk3 = mm3.group(1) if mm3 else ""
    say("  pkg: " + pk3)
    sh_cmd(ADB + ["pull", "/data/adb/lspd/config/modules_config.db", "/tmp/mc3.db"], 30, "z1")
    import sqlite3 as _sq
    con = _sq.connect("/tmp/mc3.db")
    con.execute("PRAGMA foreign_keys=OFF")
    con.execute("INSERT OR REPLACE INTO scope(module_pkg_name, app_pkg_name, user_id) VALUES (?,?,?)", (pk3, PKG, 0))
    con.execute("INSERT OR REPLACE INTO scope(module_pkg_name, app_pkg_name, user_id) VALUES (?,?,?)", (pk3, "com.android.settings", 0))
    con.commit()
    say("  scope now: " + str(con.execute("select * from scope").fetchall())[:300])
    con.close()
    say("  push: " + sh_cmd(ADB + ["push", "/tmp/mc3.db", "/data/adb/lspd/config/modules_config.db"], 30, "z2")[:120])
    sh_cmd(ADB + ["shell", "rm -f /data/adb/lspd/config/modules_config.db-wal /data/adb/lspd/config/modules_config.db-shm; chmod 600 /data/adb/lspd/config/modules_config.db"], 30, "z3")
    say("  stop: " + sh_cmd(ADB + ["shell", "su -c '/data/adb/modules/zygisk_lsposed/lspctl stop'"], 30, "z4")[:120])
    time.sleep(2)
    sh_cmd(ADB + ["shell", "sh /data/adb/modules/zygisk_lsposed/service.sh"], 60, "z5")
    time.sleep(5)
    say("  framework stop/start ...")
    sh_cmd(ADB + ["shell", "stop"], 30, "z6")
    time.sleep(3)
    sh_cmd(ADB + ["shell", "start"], 30, "z7")
    for i in range(1, 30):
        pp = sh_cmd(ADB + ["shell", "pidof com.android.systemui"], 15, f"sy{i}")
        if pp.strip():
            say(f"  sysui up at {i}: {pp.strip()[:40]}")
            break
        time.sleep(5)
    time.sleep(10)
    sh_cmd(ADB + ["root"], 30, "z8")
    time.sleep(3)
    sh_cmd(ADB + ["shell", "am force-stop com.android.vending"], 30, "z9")
    say("  vend off: " + sh_cmd(ADB + ["shell", "pm disable-user --user 0 com.android.vending 2>&1"], 30, "z9a")[:200])
    sh_cmd(ADB + ["shell", "logcat -c"], 30, "z9b")
    sh_cmd(ADB + ["shell", "am start -a android.settings.SETTINGS"], 30, "zc1")
    time.sleep(6)
    say("  canary: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'pairipfix|LSPosedFramework' | head -20"], 30, "zc2")[:800].replace("\n", " | "))
    sh_cmd(ADB + ["shell", "am force-stop com.android.settings"], 30, "zc3")
    time.sleep(2)
    sh_cmd(ADB + ["shell", "logcat -c"], 30, "zc4")
    say("  resolve tf: " + sh_cmd(ADB + ["shell", f"cmd package resolve-activity --brief {PKG}"], 30, "z9c").replace("\n", " ")[:200])
    time.sleep(1)
    say("  am tf: " + sh_cmd(ADB + ["shell", f"am start -n {PKG}/com.pinger.textfree.call.activities.TFSplash"], 30, "z10")[:200])
    time.sleep(2)
    say("  top2a: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep -E 'topResumedActivity|ResumedActivity' | head -3"], 30, "z11a")[:300])
    u2 = ui_dump("z12")
    say("  ui_tf_early: " + " | ".join(ui_texts(u2))[:700])
    say("  plog2: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'PairIPFix|pairip|LSPosed' | tail -25"], 30, "z12b")[:2500])
    say("  plog3: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'PairIPFix|LSPosedFramework' | head -40"], 30, "z12c")[:2500])
    say("  tfps: " + sh_cmd(ADB + ["shell", "ps -A | grep -i pinger"], 30, "z12g")[:200])
    say("  tfstack: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep -iE 'pinger|Task\\{' | head -25"], 30, "z12h")[:900])
    say("  atl: " + sh_cmd(ADB + ["shell", "logcat -d | grep -E 'ActivityTaskManager|market://' | tail -30"], 30, "z12i")[:2500])
    say("  exinfo: " + sh_cmd(ADB + ["shell", "dumpsys activity exit-info com.pinger.textfree | head -60"], 30, "z12j")[:1400])
    say("  tflog: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'talkatone|AndroidRuntime|FATAL' | tail -60"], 30, "z12k")[:1800])
    say("  tflic: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'license|pairip|isForeground' | tail -40"], 30, "z12l")[:2500])
    say("  tfnet: " + sh_cmd(ADB + ["shell", "logcat -d | grep -iE 'listAvailableDnx|Response Code|x-fbac|x-client|api\\\\.pinger' | tail -30"], 40, "z12m")[:2000])
    time.sleep(6)
    say("  top2b: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11b")[:200])
    u3 = ui_dump("z12c")
    say("  ui_tf_mid: " + " | ".join(ui_texts(u3))[:700])
    # --- tf sign-up probe (patch_lsp40) ---
    try:
        say("  tfsu: tap " + str(ui_tap(u3, 'Sign Up')))
        time.sleep(5)
        say("  tfsu_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11e")[:200])
        u5 = ui_dump("z12su")
        say("  ui_tf_su1: " + " | ".join(ui_texts(u5))[:900])
        nodes5 = re.findall(r'<node[^>]*>', u5)
        summ5 = []
        for n in nodes5[:60]:
            t = re.search(r'text="([^"]*)"', n)
            r = re.search(r'resource-id="([^"]*)"', n)
            b = re.search(r'bounds="([^"]*)"', n)
            summ5.append((t.group(1) if t else '') + '|' + (r.group(1) if r else '') + '|' + (b.group(1) if b else ''))
        say("  tfsu_nodes: " + " ~~ ".join(summ5)[:1500])
    except Exception as e:
        say("  tfsu err: " + str(e)[:200])
    # --- patch_lsp41: location perm OK -> android dialog -> next screen ---
    try:
        say("  tfok: tap " + str(ui_tap(u5, 'com.pinger.textfree:id/btn_ok')))
        time.sleep(4)
        u6 = ui_dump("z12ok")
        say("  tfok_texts: " + " | ".join(ui_texts(u6))[:600])
        if ("Allow" in u6) or ("While using" in u6) or ("while using" in u6):
            tap1 = ui_tap(u6, "While using") or ui_tap(u6, "Allow")
            say("  tfperm: tap " + str(tap1))
            time.sleep(3)
            u6 = ui_dump("z12ok2")
            say("  tfperm_texts: " + " | ".join(ui_texts(u6))[:600])
        say("  tfok_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11f")[:200])
        nodes6 = re.findall(r'<node[^>]*>', u6)
        summ6 = []
        for n in nodes6[:70]:
            t = re.search(r'text="([^"]*)"', n)
            r = re.search(r'resource-id="([^"]*)"', n)
            b = re.search(r'bounds="([^"]*)"', n)
            summ6.append((t.group(1) if t else '') + '|' + (r.group(1) if r else '') + '|' + (b.group(1) if b else ''))
        say("  tfok_nodes: " + " ~~ ".join(summ6)[:1600])
    except Exception as e:
        say("  tfok err: " + str(e)[:200])
    # --- patch_lsp42: tap permission allow (foreground) and dump next screen ---
    try:
        say("  tfpa: tap " + str(ui_tap(u6, "permission_allow_foreground_only_button")))
        time.sleep(4)
        u7 = ui_dump("z12pa")
        say("  tfpa_texts: " + " | ".join(ui_texts(u7))[:800])
        say("  tfpa_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11g")[:200])
        nodes7 = re.findall(r'<node[^>]*>', u7)
        summ7 = []
        for n in nodes7[:80]:
            t = re.search(r'text="([^"]*)"', n)
            r = re.search(r'resource-id="([^"]*)"', n)
            b = re.search(r'bounds="([^"]*)"', n)
            summ7.append((t.group(1) if t else '') + '|' + (r.group(1) if r else '') + '|' + (b.group(1) if b else ''))
        say("  tfpa_nodes: " + " ~~ ".join(summ7)[:1800])
    except Exception as e:
        say("  tfpa err: " + str(e)[:200])
    # --- patch_lsp43: enter area code 212 + continue ---
    try:
        say("  tfac: tap " + str(ui_tap(u7, "et_code_area")))
        time.sleep(1)
        sh_cmd(ADB + ["shell", "input text 212"], 30, "z12ac1")
        time.sleep(1)
        say("  tfac2: tap " + str(ui_tap(u7, "continue_btn")))
        time.sleep(5)
        u8 = ui_dump("z12ac")
        say("  tfac_texts: " + " | ".join(ui_texts(u8))[:800])
        say("  tfac_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11h")[:200])
        nodes8 = re.findall(r'<node[^>]*>', u8)
        summ8 = []
        for n in nodes8[:80]:
            t = re.search(r'text="([^"]*)"', n)
            r = re.search(r'resource-id="([^"]*)"', n)
            b = re.search(r'bounds="([^"]*)"', n)
            summ8.append((t.group(1) if t else '') + '|' + (r.group(1) if r else '') + '|' + (b.group(1) if b else ''))
        say("  tfac_nodes: " + " ~~ ".join(summ8)[:1800])
    except Exception as e:
        say("  tfac err: " + str(e)[:200])
    # --- patch_lsp44: retry CONTINUE (keyboard may swallow first tap) ---
    try:
        for k in range(3):
            d2 = ui_dump(f"z12c{k}")
            tnow = sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11i")[:200]
            say(f"  tfc{k}: top=" + tnow[:120])
            if "AreaCodesActivity" not in tnow:
                break
            say(f"  tfc{k}: tap " + str(ui_tap(d2, "continue_btn")))
            time.sleep(4)
        u9 = ui_dump("z12c9")
        say("  tfc_texts: " + " | ".join(ui_texts(u9))[:800])
        say("  tfc_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11j")[:200])
        nodes9 = re.findall(r'<node[^>]*>', u9)
        summ9 = []
        for n in nodes9[:80]:
            t = re.search(r'text="([^"]*)"', n)
            r = re.search(r'resource-id="([^"]*)"', n)
            b = re.search(r'bounds="([^"]*)"', n)
            summ9.append((t.group(1) if t else '') + '|' + (r.group(1) if r else '') + '|' + (b.group(1) if b else ''))
        say("  tfc_nodes: " + " ~~ ".join(summ9)[:1800])
    except Exception as e:
        say("  tfc err: " + str(e)[:200])
    # --- patch_lsp45: diagnose continue button ---
    try:
        d5 = ui_dump("z12d5")
        m5 = re.search(r'<node[^>]*continue_btn[^>]*>', d5)
        say("  d5_btn: " + (m5.group(0)[:400] if m5 else "none"))
        m6 = re.search(r'<node[^>]*et_code_area[^>]*>', d5)
        say("  d5_et: " + (m6.group(0)[:400] if m6 else "none"))
        say("  d5: tap et " + str(ui_tap(d5, "et_code_area")))
        time.sleep(1)
        sh_cmd(ADB + ["shell", "input keyevent 66"], 30, "z12e66")
        time.sleep(4)
        u10 = ui_dump("z12e66d")
        say("  d5_texts: " + " | ".join(ui_texts(u10))[:800])
        say("  d5_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11k")[:200])
        say("  d5_log: " + sh_cmd(ADB + ["shell", "logcat -d -t 300 | grep -iE 'pinger|textfree' | tail -25"], 30, "z12e1l")[:1500])
    except Exception as e:
        say("  d5 err: " + str(e)[:200])
    # --- patch_lsp46: 403 归因 —— 全 logcat + AppCheck + prefs + SPIC ---
    try:
        def _mask(t):
            return re.sub(r'[A-Za-z0-9_\-\.]{40,}', lambda m: '<long%d>' % len(m.group(0)), t)
        sh_cmd(ADB + ["shell", "logcat -c"], 20, "z15lc0")
        d6 = ui_dump("z15d6")
        say("  e6_btn: tap " + str(ui_tap(d6, "continue_btn")))
        time.sleep(8)
        lc = sh_cmd(ADB + ["shell", "logcat -d -v time"], 90, "z15lc")
        alln = lc.split("\n")
        keep = [l for l in alln if re.search(r"server  :|\|\|INFO\||\|\|ERROR\||\|\|WARN|Invalid response|Dnx|okhttp|OkHttp|AppCheck|App Check|Firebase|firebase|Integrity|integrit|retry|Retry|403|com\.pinger", l)]
        say("  e6_lc_n: total=%d keep=%d" % (len(alln), len(keep)))
        kk = [_mask(x)[:240] for x in keep]
        for i in range(0, min(len(kk), 120), 15):
            say("  e6_lc%03d: " % i + " // ".join(kk[i:i+15])[:2200])
        u11 = ui_dump("z15d7")
        say("  e6_texts: " + " | ".join(ui_texts(u11))[:600])
        say("  e6_top: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z15t")[:200])
        lsout = sh_cmd(ADB + ["shell", "ls -la /data/data/com.pinger.textfree/shared_prefs /data/data/com.pinger.textfree/files /data/data/com.pinger.textfree/databases 2>/dev/null"], 30, "z15ls")
        say("  e6_ls: " + lsout[:1500])
        # prefs: 只报 key 和值长度，不印值（公仓日志）
        pr = sh_cmd(ADB + ["shell", "cat /data/data/com.pinger.textfree/shared_prefs/*.xml 2>/dev/null"], 30, "z15pr")
        import xml.etree.ElementTree as ET
        kk2 = []
        try:
            root = ET.fromstring(pr[pr.find("<?xml"):])
            for el in root:
                nm = el.attrib.get("name", "?")
                val = el.text or el.attrib.get("value") or ""
                kk2.append("%s(len=%d)" % (nm, len(val)))
        except Exception as ex:
            kk2 = ["parse_err:" + str(ex)[:80], _mask(pr)[:200]]
        say("  e6_prefs_keys: " + ", ".join(kk2)[:1500])
        say("  e6_ver: " + sh_cmd(ADB + ["shell", "dumpsys package com.pinger.textfree | grep -E 'versionName|versionCode|firstInstallTime' | head -3"], 20, "z15v")[:300])
        # SPIC after reboot
        sh_cmd(ADB + ["shell", "am start -n com.henrikherzig.playintegritychecker/.MainActivity"], 30, "z15sp0")
        time.sleep(4)
        u12 = ui_dump("z15sp1")
        say("  e6_spic0: " + " | ".join(ui_texts(u12))[:500])
        say("  e6_spic_tap: " + str(ui_tap(u12, "Make Play Integrity Request")))
        time.sleep(7)
        u13 = ui_dump("z15sp2")
        say("  e6_spic1: " + " | ".join(ui_texts(u13))[:800])
    except Exception as e:
        say("  e6 err: " + str(e)[:200])
    # --- patch_lsp47: 全量 server 日志 + prefs 每文件 + tfa 库 ---
    try:
        def _mask7(t):
            return re.sub(r'[A-Za-z0-9_\-\.]{40,}', lambda m: '<long%d>' % len(m.group(0)), t)
        srv = sh_cmd(ADB + ["shell", "cat /data/local/tmp/srv.log 2>/dev/null"], 60, "z16srv")
        sl = [l for l in srv.split("\n") if l.strip()]
        say("  e7_srv_n: %d" % len(sl))
        kk = [_mask7(x)[:220] for x in sl]
        for i in range(0, min(len(kk), 260), 20):
            say("  e7_srv%03d: " % i + " // ".join(kk[i:i+20])[:2300])
        sh_cmd(ADB + ["pull", "/data/data/com.pinger.textfree/shared_prefs", "/tmp/tf_prefs"], 60, "z16p")
        sh_cmd(ADB + ["pull", "/data/data/com.pinger.textfree/databases/tfa", "/tmp/tfa.db"], 60, "z16d")
        import os, sqlite3
        import xml.etree.ElementTree as ET
        pl = []
        try:
            for fn in sorted(os.listdir("/tmp/tf_prefs")):
                try:
                    root = ET.parse("/tmp/tf_prefs/" + fn).getroot()
                    for el in root:
                        v = el.text or el.attrib.get("value") or ""
                        pl.append("%s:%s(len=%d)" % (fn.replace(".xml", "")[:22], el.attrib.get("name"), len(str(v))))
                except Exception:
                    pl.append(fn + ":parse_err")
        except Exception as e2:
            pl.append("lst_err " + str(e2)[:60])
        say("  e7_prefs: " + ", ".join(pl)[:1900])
        try:
            con = sqlite3.connect("/tmp/tfa.db")
            tb = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
            cnt = {}
            for t in tb[:25]:
                try:
                    cnt[t] = con.execute('select count(*) from "%s"' % t).fetchone()[0]
                except Exception:
                    cnt[t] = -1
            say("  e7_tfa: " + str(cnt)[:900])
            con.close()
        except Exception as e2:
            say("  e7_tfa_err: " + str(e2)[:200])
    except Exception as e:
        say("  e7 err: " + str(e)[:200])
    tb = sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11c")
    if "vending" in tb:
        sh_cmd(ADB + ["shell", "input keyevent 4"], 30, "z12e")
        time.sleep(2)
        say("  top2c: " + sh_cmd(ADB + ["shell", "dumpsys activity activities | grep topResumedActivity"], 30, "z11d")[:200])
        u4 = ui_dump("z12f")
        say("  ui_tf_back: " + " | ".join(ui_texts(u4))[:700])
    say("  lspdmod: " + sh_cmd(ADB + ["shell", "cat /data/adb/lspd/log/modules_*.log 2>/dev/null | tail -40"], 30, "z13c")[:1500])
    say("  lspdverb: " + sh_cmd(ADB + ["shell", "cat /data/adb/lspd/log/verbose_*.log 2>/dev/null | tail -80"], 30, "z13d")[:1800])
    say("  st2: " + sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl status"], 30, "z13")[:300].replace("\n", " "))
except Exception as e:
    say("  86b.12 err: " + str(e)[:200])


# ---------- 断言：LSPosed 是否真的可用（失败即非 0 退出，CI 应标红） ----------
say("=== ASSERT ===")
ok_srv = False
ok_en = False
ok_db = False
try:
    stq = sh_cmd(ADB + ["shell", "/data/adb/modules/zygisk_lsposed/lspctl status"], 30, "as0")
    say("  lspctl status: " + stq.replace("\n", " ")[:400])
    ok_srv = "System server: connected" in stq
    me = re.search(r'(\d+)\s+enabled', stq)
    ok_en = bool(me and int(me.group(1)) >= 1)
    say(f"  check connected={ok_srv} enabled={ok_en}")
except Exception as e:
    say("  status err " + str(e)[:200])

try:
    sh_cmd(ADB + ["pull", "/data/adb/lspd/config/modules_config.db", "/tmp/mc2.db"], 30, "as1")
    import sqlite3
    con = sqlite3.connect("/tmp/mc2.db")
    rows = con.execute("select module_pkg_name, user_id, enabled from modules_state").fetchall()
    sc = con.execute("select module_pkg_name, app_pkg_name, user_id from scope").fetchall()
    con.close()
    say("  db state: " + str(rows)[:300])
    say("  db scope: " + str(sc)[:300])
    ok_db = any(r[2] == 1 for r in rows) and any(r[1] == PKG for r in sc)
except Exception as e:
    say("  db err " + str(e)[:200])

say(f"  flags: srv={ok_srv} en={ok_en} db={ok_db}")
if ok_srv and ok_en and ok_db:
    say("=== ASSERT PASS ===")
    LOG.close()
    sys.exit(0)
else:
    say("=== ASSERT FAIL ===")
    LOG.close()
    sys.exit(1)
