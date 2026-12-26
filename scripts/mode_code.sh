#!/usr/bin/env bash
# Parallel Gemini agents in isolated git worktrees, context compressed by T-Zero.
set -euo pipefail
uv venv -q --python 3.12 "$RUNNER_TEMP/code"
uv pip install -q --python "$RUNNER_TEMP/code/bin/python" tzero-mcp==12.4.6 pytest
export PATH="$RUNNER_TEMP/code/bin:$PATH"
echo "T-Zero check: $(wc -c < scripts/multi_agent.py) -> $(env -u GEMINI_API_KEY tzero --pipe scripts/multi_agent.py < scripts/multi_agent.py | wc -c) bytes"
[ -n "${GEMINI_API_KEY:-}" ] || { echo "::error::multi_agent_code needs the GEMINI_API_KEY secret (gh secret set GEMINI_API_KEY)"; exit 1; }
python scripts/multi_agent.py "$RUNNER_TEMP/work" "$PWD/output/vm_${VM_ID}"
