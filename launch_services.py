import os, sys, subprocess, time, socket

ROOT = r"C:\Users\zhanghaibo\WorkBuddy\2026-12-03-14-06-11\sc-enterprise"
PY = r"C:\Users\zhanghaibo\.workbuddy\binaries\python\envs\default\Scripts\python.exe"

SERVICES = [
    ("user-service",       r"services\user_service",       8102),
    ("asset-service",      r"services\asset_service",      8101),
    ("ai-service",         r"services\ai_service",         8103),
    ("compliance-service", r"services\compliance_service", 8104),
    ("gateway",            r"gateway",                     8200),
]

def port_open(p):
    s = socket.socket(); s.settimeout(0.3)
    try:
        s.connect(("127.0.0.1", p)); return True
    except Exception:
        return False
    finally:
        s.close()

# kill existing listeners via netstat parsed from python
import re
out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, encoding="gbk", errors="ignore").stdout
target_ports = {str(p) for _, _, p in SERVICES}
pids = set()
for line in out.splitlines():
    m = re.search(r":(\d+)\s+.*LISTENING\s+(\d+)", line)
    if m and m.group(1) in target_ports:
        pids.add(m.group(2))
for pid in pids:
    subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
if pids:
    print("killed old pids:", sorted(pids), flush=True)
time.sleep(0.6)

env = dict(os.environ)
env["PYTHONUTF8"] = "1"
flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW

procs = []
for name, rel, port in SERVICES:
    cwd = os.path.join(ROOT, rel)
    log = open(os.path.join(ROOT, "data", name + ".log"), "w", encoding="utf-8")
    err = open(os.path.join(ROOT, "data", name + ".err.log"), "w", encoding="utf-8")
    p = subprocess.Popen(
        [PY, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", str(port)],
        cwd=cwd, env=env, stdout=log, stderr=err, creationflags=flags,
    )
    procs.append((name, port, p.pid))
    print("launched %s :%d pid=%d" % (name, port, p.pid), flush=True)

# wait for ports
for i in range(30):
    time.sleep(1)
    up = [po for _, _, po in SERVICES if port_open(po)]
    if len(up) == len(SERVICES):
        print("ALL UP at %ds" % (i + 1), flush=True)
        break
else:
    print("only up:", up, flush=True)

for name, port, pid in procs:
    print("  %-18s :%-5d pid=%-6d %s" % (name, port, pid, "OK" if port_open(port) else "DOWN"), flush=True)
