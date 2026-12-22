#!/usr/bin/env python3
# drive85.py — 重启后等设备回来（python 版，全文件重定向 + timeout -k）
import subprocess, os, time

SERIAL = os.environ.get("SERIAL", "127.0.0.1:5555")
ADB = ["adb", "-s", SERIAL]
LOG = open("/tmp/drive_log.txt", "a")

def say(s):
    print(s); LOG.write(str(s) + "\n"); LOG.flush()

def sh_cmd(args, t=60, tag="c"):
    out = f"/tmp/_o_{tag}.txt"
    q = " ".join("'" + str(a).replace("'", "'\\''") + "'" for a in args)
    cmd = f"timeout -k 3 {t} {q} > {out} 2>&1"
    try:
        subprocess.run(cmd, shell=True, timeout=t + 20)
    except Exception as e:
        return f"__EXC__ {e}"
    try:
        return open(out, encoding="utf-8", errors="ignore").read().strip()
    except Exception:
        return ""

say("=== 85: wait device ===")
say("  start-server: " + sh_cmd(["adb", "start-server"], 20, "ss")[:100])
t0 = time.time()
for i in range(1, 31):
    r = sh_cmd(["adb", "connect", "127.0.0.1:5555"], 12, "cn")
    st = sh_cmd(ADB + ["get-state"], 12, "st")
    say(f"  [{i}] {int(time.time()-t0)}s state={st[:60]} connect={r[:60]}")
    if st.strip() == "device":
        break
    time.sleep(5)

say("  docker: " + sh_cmd(["sudo", "docker", "ps", "-a", "--format", "{{.Status}}"], 20, "dp")[:200])
say("=== 85 done ===")
LOG.close()
