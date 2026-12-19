#!/usr/bin/env python3
# launch_robust.py — redroid 启动鲁棒化：校验 binderfs、失败打日志、多策略重试
import subprocess, time, sys

def sh(cmd, t=180):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"<timeout/err {e}>"

def show(tag, s, n=1200):
    print(f"--- {tag} ---")
    print((s or "").strip()[:n])

print("### 1. binder 模块")
show("modprobe", sh("sudo modprobe binder_linux 2>&1; lsmod | grep -c binder"))
show("binderfs 目录", sh("ls /dev/binderfs 2>&1"))

def ensure_binderfs():
    """确保 binderfs 真挂上（有 binder-control 节点）"""
    if "binder-control" in sh("ls /dev/binderfs 2>&1"):
        return True
    sh("sudo mkdir -p /dev/binderfs")
    sh("sudo umount /dev/binderfs 2>/dev/null")
    r = sh("sudo mount -t binder binder /dev/binderfs 2>&1")
    ok = "binder-control" in sh("ls /dev/binderfs 2>&1")
    print(f"  mount -> {r.strip()[:80]} | nodes_ok={ok}")
    return ok

def try_launch(gpu, extra, keep_data):
    sh("sudo docker rm -f rd 2>/dev/null")
    if not keep_data:
        sh("rm -rf /tmp/rd/data; mkdir -p /tmp/rd/data")
    else:
        sh("mkdir -p /tmp/rd/data")
    cmd = ("sudo docker run -d --privileged --name rd "
           f"-v /dev/binderfs:/dev/binderfs {extra} "
           "-v /tmp/rd/data:/data -p 5555:5555 "
           f"redroid/redroid:13.0.0-latest androidboot.redroid_gpu_mode={gpu}")
    out = sh(cmd).strip()
    print(f"  docker run -> {out[:70]}")
    if not out or "Error" in out or "error" in out:
        show("run err", out, 400)
    for i in range(11):
        time.sleep(8)
        up = sh("sudo docker ps --format '{{.Status}}' --filter name=rd").strip()
        allst = sh("sudo docker ps -a --format '{{.Status}}' --filter name=rd").strip()
        print(f"  [{(i+1)*8}s] up='{up}' all='{allst}'")
        if up:
            return True
        if "Exited" in allst:
            show("容器退出日志", sh("sudo docker logs rd 2>&1 | tail -25"), 1500)
            show("inspect", sh("sudo docker inspect rd --format '{{.State.ExitCode}} {{.State.Error}}' 2>&1"), 400)
            return False
    return False

PLANS = [
    ("guest", "", False),
    ("guest", "", True),
    ("guest", "-v /dev/binder:/dev/binder", False),
    ("swiftshader", "", False),
    ("guest", "--device /dev/dri", False),
]

for idx, (gpu, extra, keep) in enumerate(PLANS, 1):
    print(f"===== attempt {idx}/{len(PLANS)} gpu={gpu} extra='{extra}' =====")
    if not ensure_binderfs():
        print("  !! binderfs 没挂上，跳过")
        continue
    if try_launch(gpu, extra, keep):
        print(f"STARTED_OK attempt={idx} gpu={gpu}")
        sys.exit(0)

print("ALL_FAIL")
sys.exit(1)