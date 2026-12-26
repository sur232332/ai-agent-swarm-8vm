#!/usr/bin/env bash
# Start the 8 GitHub VMs, wait, and download all artifacts.
#   ./run_swarm.sh <3d_gen|video_render|multi_agent_code|noca_test> "<prompt>" [--no-wait]
#   ./run_swarm.sh --download <run-id>
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
WF=8-vm-agent-swarm.yml
export TMPDIR=/mnt/linux_extra/tmp GH_PAGER=
usage() { sed -n '2,4p' "$0" | cut -c3-; exit 2; }
latest() { gh run list --workflow "$WF" --event workflow_dispatch --limit 1 --json databaseId -q '.[0].databaseId // 0'; }

fetch() {
  local id=$1 dir="$PWD/results/$1"
  [ -d "$dir" ] && { echo "Already downloaded: $dir"; return; }
  gh run download "$id" -D "$dir"
  echo "Artifacts from $(find "$dir" -mindepth 1 -maxdepth 1 -type d | wc -l)/8 VMs: $dir"
}

[ $# -ge 2 ] || usage
if [ "$1" = --download ]; then fetch "$2"; exit; fi
mode=$1 prompt=$2 wait=${3:-}
case $mode in 3d_gen|video_render|multi_agent_code|noca_test) ;; *) usage ;; esac

before=$(latest)
gh workflow run "$WF" --ref main -f task_mode="$mode" -f prompt_task="$prompt"
id=$before
for _ in $(seq 30); do
  sleep 2; id=$(latest); [ "$id" != "$before" ] && break
done
[ "$id" != "$before" ] || { echo "The run did not appear; check: gh run list" >&2; exit 1; }
echo "Run $id: $(gh run view "$id" --json url -q .url)"
[ "$wait" = --no-wait ] && { echo "Later: ./run_swarm.sh --download $id"; exit; }

while :; do
  s=$(gh run view "$id" --json status,jobs -q '.status + " " + ([.jobs[]|select(.status=="completed")]|length|tostring)') || s="unknown 0"
  printf '\r%s: %s/8 VMs finished   ' "${s% *}" "${s#* }"
  [ "${s% *}" = completed ] && break
  sleep 15
done
echo
gh run view "$id" --json jobs -q '.jobs[]|"\(.name): \(.conclusion)"'
fetch "$id"
[ "$(gh run view "$id" --json conclusion -q .conclusion)" = success ]
