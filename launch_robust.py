#!/usr/bin/env python3
# launch_robust.py v2 — 先验 binder 模块（无模块立刻判本 runner 不可用），再五策略起 redroid
import subprocess, time, sys, os

RDROID_IMAGE = os.environ.get("RDROID_IMAGE", "redroid/redroid:13.0.0-latest")
EXTRA_PROPS = os.environ.get("RDROID_EXTRA_PROPS", "").strip()
KEEP_DATA = os.environ.get("RDROID_KEEP_DATA") == "1"

def sh(cmd, t=180):
    """无管道版：timeout -k + 落文件 + Popen.wait —— 避免 capture_output 在超时后被孙进程占管道卡死"""
    out = "/tmp/_lr_out.txt"
    try:
        with open(out, "wb") as f:
            p = subprocess.Popen(["timeout", "-k", "3", str(t), "/bin/bash", "-c", str(cmd)],
                                 stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            try:
                p.wait(timeout=t + 20)
            except subprocess.TimeoutExpired:
                p.kill()
                try:
                    p.wait(timeout=5)
                except Exception:
                    pass
        return open(out, encoding="utf-8", errors="ignore").read()
    except Exception as e:
        return f"<timeout {e}>"

def sec(t):
    print(f"\n===== {t} =====", flush=True)

# ---------- 0. 环境体检 ----------
sec("0. 内核 / binder 模块")
print("uname:", sh("uname -r").strip(), flush=True)
print("modprobe:", (sh("sudo modprobe binder_linux 2>&1 || true").strip() or "(静默)")[:200], flush=True)
lsm = sh("lsmod | grep -i binder").strip()
print("lsmod:", lsm or "(空)", flush=True)
ko = sh("find /lib/modules/$(uname -r) -name 'binder*' 2>/dev/null | head -3").strip()
print("ko 文件:", ko or "(无)", flush=True)
if not lsm:
    print("NO_BINDER_ON_THIS_RUNNER —— 试 modules-extra", flush=True)
    krel = sh("uname -r").strip()
    sh(f"sudo apt-get install -y -qq linux-modules-extra-{krel} 2>&1 | tail -2")
    sh("sudo depmod -a")
    sh("sudo modprobe binder_linux 2>&1")
    lsm = sh("lsmod | grep -i binder").strip()
    print("lsmod(2):", lsm or "(仍空)", flush=True)
    if not lsm:
        print("FATAL_NO_BINDER", flush=True)
        sys.exit(3)

# ---------- 1. binderfs ----------
sec("1. binderfs")
print("初始:", (sh("ls /dev/binderfs 2>&1").strip() or "(空/无)")[:200], flush=True)

def ensure_binderfs():
    if "binder-control" in sh("ls /dev/binderfs 2>&1"):
        print("  已挂载 OK", flush=True)
        return True
    sh("sudo mkdir -p /dev/binderfs")
    sh("sudo umount /dev/binderfs 2>/dev/null")
    r = sh("sudo mount -t binder binder /dev/binderfs 2>&1")
    ls = sh("ls /dev/binderfs 2>&1")
    ok = "binder-control" in ls
    print(f"  mount -> {(r.strip() or '(静默)')[:120]}", flush=True)
    print(f"  ls    -> {ls.strip()[:160]}", flush=True)
    return ok

print("mount 表:", (sh("mount | grep binderfs").strip() or "(未挂)")[:160], flush=True)

# ---------- 2. 五策略 ----------
def try_launch(gpu, extra, keep, net_host=False, wait=10):
    sh("sudo docker rm -f rd 2>/dev/null")
    if (not keep) and (not KEEP_DATA):
        sh("rm -rf /tmp/rd/data")
    sh("mkdir -p /tmp/rd/data")
    if net_host:
        cmd = ("sudo docker run -d --privileged --network host --name rd "
               "--dns 8.8.8.8 --dns 1.1.1.1 "
               f"-v /dev/binderfs:/dev/binderfs {extra} "
               "-v /tmp/rd/data:/data "
               f"{RDROID_IMAGE} androidboot.redroid_gpu_mode={gpu} "
               "androidboot.redroid_dns1=8.8.8.8 androidboot.redroid_dns2=1.1.1.1 "
               f"{EXTRA_PROPS}")
    else:
        cmd = ("sudo docker run -d --privileged --name rd "
               "--dns 8.8.8.8 --dns 1.1.1.1 "
               f"-v /dev/binderfs:/dev/binderfs {extra} "
               "-v /tmp/rd/data:/data -p 5555:5555 "
               f"{RDROID_IMAGE} androidboot.redroid_gpu_mode={gpu} "
               "androidboot.redroid_dns1=8.8.8.8 androidboot.redroid_dns2=1.1.1.1 "
               f"{EXTRA_PROPS}")
    out = sh(cmd).strip()
    print(f"  run -> {out[:70]}", flush=True)
    for i in range(wait):
        time.sleep(8)
        up = sh("sudo docker ps --format '{{.Status}}' --filter name=rd").strip()
        allst = sh("sudo docker ps -a --format '{{.Status}}' --filter name=rd").strip()
        print(f"  [{(i+1)*8}s] up='{up}' all='{allst}'", flush=True)
        if up:
            return True
        if "Exited" in allst:
            lg = sh("sudo docker logs rd 2>&1 | tail -25").strip()
            ic = sh("sudo docker inspect rd --format '{{.State.ExitCode}}|{{.State.Error}}' 2>&1").strip()
            print(f"  EXIT code={ic}", flush=True)
            print(f"  logs: {lg[:600] if lg else '(空 — init 未输出就退)'}", flush=True)
            return False
    return False

PLANS = [
    ("guest", "", False, True),                      # host 网络优先（bridge 出网不通）
    ("guest", "", False, False),
    ("guest", "-v /dev/binder:/dev/binder", False, False),
    ("swiftshader", "", False, False),
    ("guest", "-v /dev/dri:/dev/dri", False, False),
]

for idx, (gpu, extra, keep, nh) in enumerate(PLANS, 1):
    sec(f"2.{idx} attempt gpu={gpu} net={'host' if nh else 'bridge'} extra='{extra}'")
    if not ensure_binderfs():
        print("  !! binderfs 未就绪，跳过", flush=True)
        continue
    if try_launch(gpu, extra, keep, nh):
        print(f"STARTED_OK attempt={idx} gpu={gpu} net={'host' if nh else 'bridge'}")

        # ---- DNS 兜底：redroid 镜像里没有 /etc/resolv.conf ----
        time.sleep(10)
        sh("sudo docker exec rd sh -c 'printf \"nameserver 8.8.8.8\\nnameserver 1.1.1.1\\n\" > /etc/resolv.conf' 2>&1")
        print("resolv:", (sh("sudo docker exec rd cat /etc/resolv.conf 2>&1").strip() or "(读不到)")[:120], flush=True)
        # Android 侧 DNS（netd 属性）
        for prop in ("net.dns1", "net.dns2"):
            val = "8.8.8.8" if prop == "net.dns1" else "1.1.1.1"
            sh(f"sudo docker exec rd setprop {prop} {val} 2>&1")

        # ---- 默认路由兜底：redroid 的 netd 会清掉 docker 的默认路由 ----
        gw = sh("sudo docker inspect rd --format '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}' 2>&1").strip()
        if not gw or "/" in gw:
            gw = "172.17.0.1"
        print("docker gateway:", gw, flush=True)
        print("route(before):", sh("sudo docker exec rd ip route 2>&1").strip().replace("\n", " | ")[:200], flush=True)
        sh(f"sudo docker exec rd ip route add default via {gw} dev eth0 2>&1")
        sh(f"sudo docker exec rd ip route replace default via {gw} dev eth0 2>&1")
        print("route(after):", sh("sudo docker exec rd ip route 2>&1").strip().replace("\n", " | ")[:240], flush=True)
        print("ping 8.8.8.8:", sh("sudo docker exec rd ping -c 2 -W 3 8.8.8.8 2>&1 | tail -2").strip()[:200], flush=True)
        print("ping dingtone:", sh("sudo docker exec rd ping -c 2 -W 3 api.dingtone.me 2>&1 | tail -2").strip()[:200], flush=True)
        sys.exit(0)

# ---------- 3. 重启 docker daemon 再试（exit129 且 logs 空时的兜底） ----------
sec("3. 重启 docker daemon")
print("docker 版本(before):", sh("sudo docker version --format '{{.Server.Version}}' 2>&1").strip()[:80], flush=True)
print("restart:", (sh("sudo systemctl restart docker 2>&1 | tail -3").strip() or "(静默)")[:200], flush=True)
time.sleep(10)
print("docker 版本(after):", sh("sudo docker version --format '{{.Server.Version}}' 2>&1").strip()[:80], flush=True)
print("iommu/dmesg 尾部:", (sh("sudo dmesg 2>/dev/null | tail -8").strip() or "(无)")[:400], flush=True)

for idx, (gpu, extra, keep, nh) in enumerate(PLANS[:3], 1):
    sec(f"3.{idx} attempt(after restart) gpu={gpu} net={'host' if nh else 'bridge'} extra='{extra}'")
    if not ensure_binderfs():
        continue
    if try_launch(gpu, extra, keep, nh):
        print(f"STARTED_OK_AFTER_RESTART attempt={idx} gpu={gpu}", flush=True)
        sys.exit(0)

print("ALL_FAIL", flush=True)
sys.exit(1)