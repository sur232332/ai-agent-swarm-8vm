"""Find 4 free TCP ports for this VM and export them to $GITHUB_OUTPUT."""
import os
import re
import socket
import subprocess

EXCLUDED = {3000, 5678, 8000, 8001, 8002, 8010, 8090, 8792}
NAMES = ("MAIN_PORT", "MCP_PORT", "UI_PORT", "SANDBOX_PORT")


def bound_ports():
    try:
        out = subprocess.check_output(["ss", "-Htuln"], text=True)
    except (OSError, subprocess.CalledProcessError):
        return set()
    return {int(p) for p in re.findall(r":(\d+)\s", out)}


def is_free(port):
    for host in ("127.0.0.1", "0.0.0.0"):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
            except OSError:
                return False
    return True


def find(vm_id, count=len(NAMES)):
    taken = EXCLUDED | bound_ports()
    ports, port = [], 9100 + vm_id * 20
    while len(ports) < count:
        if port > 65535:
            raise SystemExit("no free ports left")
        if port not in taken and is_free(port):
            ports.append(port)
        port += 1
    return ports


if __name__ == "__main__":
    lines = [f"{n}={p}" for n, p in zip(NAMES, find(int(os.environ.get("VM_ID", "1"))))]
    print("\n".join(lines))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("\n".join(lines) + "\n")
