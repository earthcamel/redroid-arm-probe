#!/usr/bin/env python3
# drive84a.py — 开 Zygisk (INSERT) + 装 PIF 模块（重启前）
import subprocess, time, os

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
LOG = open("/tmp/drive_log.txt", "a")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def sh_cmd(args, t=90, tag="c"):
    """shell timeout + 落文件（避开 capture_output 的管道挂死）"""
    out = f"/tmp/_o_{tag}.txt"
    q = " ".join("'" + str(a).replace("'", "'\\''") + "'" for a in args)
    cmd = f"timeout {t} {q} > {out} 2>&1"
    try:
        subprocess.run(cmd, shell=True, timeout=t + 20)
    except Exception as e:
        return f"__EXC__ {e}"
    try:
        return open(out, encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""

def say_sh(label, args, t=90, tag="c"):
    r = sh_cmd(args, t, tag)
    say(f"  {label}: " + r.replace("\n", " | ")[:400].strip())

say("=== 84a: magisk ===")
say_sh("ver", ADB + ["shell", "magisk -v"], 60)
say_sh("settings_before", ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60)

say("=== 84a: Zygisk INSERT ===")
say_sh("insert", ADB + ["shell", "magisk --sqlite \"INSERT OR REPLACE INTO settings (key,value) VALUES('zygisk',1)\""], 60)
say_sh("settings_after", ADB + ["shell", "magisk --sqlite \"SELECT key,value FROM settings\""], 60)

say("=== 84a: PIF 模块 ===")
mods = sh_cmd(ADB + ["shell", "ls /data/adb/modules"], 60)
say("  modules: " + mods.replace("\n", " ")[:300])
if "pif" not in mods.lower() and "integrity" not in mods.lower():
    say_sh("install", ADB + ["shell", "magisk --install-module /data/local/tmp/pif.zip"], 120)
say_sh("modules_after", ADB + ["shell", "ls /data/adb/modules"], 60)
say("=== 84a done ===")
LOG.close()
