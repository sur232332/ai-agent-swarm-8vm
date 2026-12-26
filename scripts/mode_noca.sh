#!/usr/bin/env bash
# NVIDIA NOCA controllers on a virtual X11 desktop. Every listener uses a port found by find_free_ports.py:
# MAIN_PORT = computer, MCP_PORT = browser, UI_PORT = terminal, SANDBOX_PORT = Chrome DevTools.
set -euo pipefail
OUT="$PWD/output/vm_${VM_ID}"; S="$PWD/scripts"; W="$RUNNER_TEMP/noca"; mkdir -p "$W/cred"
sudo apt-get update -qq
sudo apt-get install -y -qq xvfb xauth openbox x11-utils dbus-x11 at-spi2-core scrot libgirepository1.0-dev >/dev/null
git clone -q --depth 1 --branch v0.0.2 https://github.com/NVIDIA/NOCA.git "$W/src"
uv venv -q --python 3.12 "$W/ctl"
uv pip install -q --python "$W/ctl/bin/python" -r "$W/src/controllers/requirements.txt"
# pyautogui drags in python3-xlib 0.15, which overwrites python-xlib's "Xlib" folder in a random install order
# and has no XFIXES support. Keep only the version NOCA needs.
uv pip uninstall -q --python "$W/ctl/bin/python" python3-xlib
uv pip install -q --python "$W/ctl/bin/python" --reinstall python-xlib==0.33
(cd "$W/src/agent" && uv sync -q --locked --no-dev --python 3.12)

umask 077
openssl req -x509 -newkey rsa:3072 -noenc -sha256 -days 2 -keyout "$W/cred/key.pem" -out "$W/cred/cert.pem" -subj /CN=localhost \
  -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' -addext 'basicConstraints=critical,CA:FALSE' -addext 'extendedKeyUsage=serverAuth' 2>/dev/null
python3 -c "import secrets;print(secrets.token_urlsafe(32))" > "$W/cred/token"
umask 022

KEY="${GEMINI_API_KEY:-}"; unset GEMINI_API_KEY     # the desktop and its services never see the key
export DISPLAY=:77 XDG_SESSION_TYPE=x11
# Only processes holding this cookie may use the desktop.
export XAUTHORITY="$W/cred/xauthority"
(umask 077; touch "$XAUTHORITY"; xauth -q add :77 . "$(openssl rand -hex 16)")
Xvfb :77 -screen 0 1280x800x24 -nolisten tcp -auth "$XAUTHORITY" >"$W/xvfb.log" 2>&1 &
sleep 2
eval "$(dbus-launch --sh-syntax)"
openbox >"$W/openbox.log" 2>&1 &
# NOCA probes the window manager only once at start-up, so it must be ready first.
for i in $(seq 30); do
  xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q 'window id' && break
  [ "$i" = 30 ] && { echo "::error::openbox did not start"; exit 1; }
  sleep 1
done
CHROME=$(command -v google-chrome-stable || command -v google-chrome || command -v chromium)
"$CHROME" --user-data-dir="$W/profile" --no-first-run --no-default-browser-check --disable-gpu --disable-dev-shm-usage --password-store=basic \
  --remote-debugging-address=127.0.0.1 --remote-debugging-port="$SANDBOX_PORT" --window-size=1280,800 about:blank >"$W/chrome.log" 2>&1 &

export NOCA_SERVICE_AUTH_TOKEN_FILE="$W/cred/token" NOCA_SERVICE_TLS_CERT_FILE="$W/cred/cert.pem" NOCA_SERVICE_TLS_KEY_FILE="$W/cred/key.pem" \
  NOCA_SERVICE_TLS_CA_FILE="$W/cred/cert.pem" NOCA_SERVICE_AUTH_PUBLIC_DOCS=false
cd "$W/src/controllers"
export PYTHONPATH="$PWD"
# v0.0.2 hard-codes 0.0.0.0:8001 for the browser service; move it to our free port on loopback.
sed -i "s/port=8001/port=$MCP_PORT/; s/host=\"0.0.0.0\"/host=\"127.0.0.1\"/" browser_controller/launcher.py
grep -q "port=$MCP_PORT" browser_controller/launcher.py
"$W/ctl/bin/python" "$S/noca_x11_ready.py"
COMPUTER_INTERACTION_HOST=127.0.0.1 COMPUTER_INTERACTION_PORT="$MAIN_PORT" "$W/ctl/bin/python" -m computer_controller.run_server >"$W/computer.log" 2>&1 &
BROWSER_EXECUTABLE_PATH="$CHROME" BROWSER_CDP_URL="http://127.0.0.1:$SANDBOX_PORT" CDP_HOST=127.0.0.1 CDP_PORT="$SANDBOX_PORT" NOCA_BROWSER_ROOT="$W/browser" \
  "$W/ctl/bin/python" browser_controller/launcher.py >"$W/browser.log" 2>&1 &
TERMINAL_HOST=127.0.0.1 TERMINAL_PORT="$UI_PORT" TERMINAL_USE_RELOAD=false TERMINAL_WORKING_DIRECTORY="$W" \
  "$W/ctl/bin/python" terminal_controller/run_server.py >"$W/terminal.log" 2>&1 &
cd "$S/.."; unset PYTHONPATH

finish() { for f in computer browser terminal chrome; do echo "== $f"; tail -40 "$W/$f.log"; done > "${OUT}_services.log" 2>&1 || true; }
trap finish EXIT
for p in "$MAIN_PORT" "$MCP_PORT" "$UI_PORT" "$SANDBOX_PORT"; do
  for i in $(seq 60); do (exec 3<>"/dev/tcp/127.0.0.1/$p") 2>/dev/null && break; [ "$i" = 60 ] && { echo "::error::port $p never opened"; exit 1; }; sleep 1; done
done

cat > "$W/agent.toml" <<T
state_dir = "$W/state"
[models.default]
model = "${GEMINI_MODEL}"
base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
[services]
base_host = "127.0.0.1"
computer_use_port = $MAIN_PORT
browser_port = $MCP_PORT
terminal_use_port = $UI_PORT
ca_file = "$W/cred/cert.pem"
[limits]
max_steps = 25
max_model_requests = 60
T
export NOCA_AGENT_SERVICES__AUTH_TOKEN; NOCA_AGENT_SERVICES__AUTH_TOKEN=$(cat "$W/cred/token")
AGENT="$W/src/agent/.venv/bin/noca-agent"
python3 "$S/noca_smoke.py" "$AGENT" "$W/agent.toml" "$OUT"

if [ -n "$KEY" ]; then
  # Pick a model that still exists before handing the task to the agent.
  MODEL=$(GEMINI_API_KEY="$KEY" python3 - "$S" <<'P'
import sys
sys.path.insert(0, sys.argv[1])
import gemini
used = []
call = gemini._call
gemini._call = lambda m, b: (used.append(m), call(m, b))[1]
sys.stdout, out = sys.stderr, sys.stdout
gemini.ask("Reply with OK")
print(used[-1], file=out)
P
)
  sed -i "s/^model = .*/model = \"$MODEL\"/" "$W/agent.toml"
  NOCA_AGENT_MODELS__DEFAULT__API_KEY="$KEY" timeout 1500 "$AGENT" --config "$W/agent.toml" run --task-id "vm$VM_ID" \
    --query "$PROMPT_TASK" --mode sequential --approve-tools | tee "${OUT}_agent_result.json"
  scrot -o "${OUT}_final_desktop.png"
else
  echo "::notice::No GEMINI_API_KEY secret: controllers were tested, the AI agent task was skipped."
fi
