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
say("  pif.prop: " + sh_cmd(ADB + ["shell", "for d in /data/adb/modules_update/playintegrityfix /data/adb/modules/playintegrityfix; do [ -f $d/pif.prop ] && sed -i 's/^spoofProvider=false/spoofProvider=true/' $d/pif.prop && echo patched $d; done; grep -h spoofProvider /data/adb/modules_update/playintegrityfix/pif.prop /data/adb/modules/playintegrityfix/pif.prop 2>/dev/null"], 30, "p3")[:300])
say("=== 86a done ===")
LOG.close()
