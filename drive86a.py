#!/usr/bin/env python3
# drive86a.py — zygisk INSERT + PIF 安装（在重起容器之前）
import subprocess, os, time

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
LOG = open("/tmp/drive_log.txt", "a")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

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

say("=== 86a.1 zygisk INSERT ===")
say("  echo: " + sh_cmd(ADB + ["shell", "echo", "hi"], 15, "e0")[:100])
say("  " + sh_cmd(ADB + ["shell", "magisk --sqlite \"INSERT OR REPLACE INTO settings (key,value) VALUES('zygisk',1)\""], 60, "z1")[:200])
say("  settings: " + sh_cmd(ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60, "z2")[:200])

say("=== 86a.2 PIF 安装 ===")
say("  " + sh_cmd(ADB + ["shell", "magisk --install-module /data/local/tmp/pif.zip"], 120, "p1")[-300:])
say("  modules: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 60, "p2")[:200])
say("  pifpush: " + sh_cmd(ADB + ["push", "pif_husky.prop", "/data/local/tmp/pif_husky.prop"], 60, "p3a")[-200:])
say("  pif.prop: " + sh_cmd(ADB + ["shell", "for d in /data/adb/modules_update/playintegrityfix /data/adb/modules/playintegrityfix; do [ -d $d ] && cp /data/local/tmp/pif_husky.prop $d/pif.prop && echo wrote $d; done; grep -h -E 'spoofProvider|spoofVendingSdk|DEVICE_INITIAL_SDK_INT|FINGERPRINT' /data/adb/modules_update/playintegrityfix/pif.prop /data/adb/modules/playintegrityfix/pif.prop 2>/dev/null"], 30, "p3")[:400])
say("=== 86a.3 TrickyStore ===")
say("  push tricky: " + sh_cmd(ADB + ["push", "/tmp/tricky.zip", "/data/local/tmp/tricky.zip"], 120, "k1")[-200:])
say("  push keybox: " + sh_cmd(ADB + ["push", "/tmp/keybox.xml", "/data/local/tmp/keybox.xml"], 60, "k2")[-200:])
say("  install: " + sh_cmd(ADB + ["shell", "magisk --install-module /data/local/tmp/tricky.zip"], 180, "k3")[-500:])
say("  cfg: " + sh_cmd(ADB + ["shell", "mkdir -p /data/adb/tricky_store; cp /data/local/tmp/keybox.xml /data/adb/tricky_store/keybox.xml; printf 'com.android.vending\\ncom.google.android.gms!\\ncom.pinger.textfree\\ncom.henrikherzig.playintegritychecker\\n' > /data/adb/tricky_store/target.txt; ls -la /data/adb/tricky_store; cat /data/adb/tricky_store/target.txt"], 60, "k4")[:600])
say("  modules2: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules /data/adb/modules_update 2>/dev/null"], 30, "k5")[:300])
say("  secpatch0: " + sh_cmd(ADB + ["shell", "printf 'all=2026-12-05\\n' > /data/adb/tricky_store/security_patch.txt; cat /data/adb/tricky_store/security_patch.txt"], 30, "k4b")[:200])
say("=== 86a.4 LSPosed + pairipfix ===")
say("  push lsp: " + sh_cmd(ADB + ["push", "/tmp/lsposed.zip", "/data/local/tmp/lsposed.zip"], 120, "l1")[-200:])
say("  push pfix: " + sh_cmd(ADB + ["push", "/tmp/pairipfix.apk", "/data/local/tmp/pairipfix.apk"], 60, "l2")[-200:])
say("  install lsp: " + sh_cmd(ADB + ["shell", "magisk --install-module /data/local/tmp/lsposed.zip"], 240, "l3")[-500:])
say("  install pfix: " + sh_cmd(ADB + ["install", "-r", "/tmp/pairipfix.apk"], 120, "l4")[-200:])
say("  modules3: " + sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 30, "l5")[:300])
say("=== 86a done ===")
LOG.close()
