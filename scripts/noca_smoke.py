"""Model-free NOCA check: real listeners, screenshot, terminal command, browser session."""
import json
import os
import subprocess
import sys

agent, cfg, out = sys.argv[1:4]
report = {"ports": {k: int(os.environ[k]) for k in ("MAIN_PORT", "MCP_PORT", "UI_PORT", "SANDBOX_PORT")}}


def run(*args):
    r = subprocess.run([agent, "--config", cfg, *args], text=True, capture_output=True, timeout=180)
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        data = {"stdout": r.stdout[-1500:]}
    if r.returncode:
        sys.exit(f"noca-agent {args[0]} failed ({r.returncode}): {json.dumps(data)[:2500]}\n{r.stderr[-1500:]}")
    return data


def request(service, path, body):
    d = run("lite-request", "--service", service, "--method", "POST", "--path", path, "--json", json.dumps(body), "--timeout", "90")
    res = d.get("data", d)
    if res.get("status_code", 0) >= 400:
        sys.exit(f"{service} {path}: {json.dumps(res)[:1500]}")
    return res


run("lite-start", "--session-id", "smoke")
tools = run("lite-tools")
json.dump(tools, open(out + "_noca_routes.json", "w"), indent=1)
report["terminal"] = request("terminal", "/command/execute", {"command": "uname -a && nproc", "timeout": 30}).get("body")
report["browser"] = request("browser", "/session/initiate", {}).get("body")
view = run("lite-view")


def screenshots(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from screenshots(v)
    elif isinstance(x, list):
        for v in x:
            yield from screenshots(v)
    elif isinstance(x, str) and x.endswith(".png") and os.path.exists(x):
        yield x


shot = next(screenshots(view), None)
if not shot:
    sys.exit("lite-view returned no screenshot: " + json.dumps(view)[:1500])
with open(shot, "rb") as a, open(out + "_desktop.png", "wb") as b:
    b.write(a.read())
listening = subprocess.check_output(["ss", "-Htln"], text=True)
report["reserved_ports_untouched"] = not any(f":{p} " in listening for p in (3000, 5678, 8000, 8001, 8002, 8010, 8090, 8792))
run("lite-terminate")
json.dump(report, open(out + "_noca_report.json", "w"), indent=1)
print(json.dumps(report, indent=1)[:3000])
if not report["reserved_ports_untouched"]:
    sys.exit("a reserved port is in use")
