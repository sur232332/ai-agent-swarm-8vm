#!/usr/bin/env bash
# Headless Blender (bpy module). Image URL in the prompt -> TripoSR; car -> carKit; anything else -> Gemini-written bpy.
set -euo pipefail
OUT="$PWD/output"; S="$PWD/scripts"
sudo apt-get update -qq
sudo apt-get install -y -qq libegl1 libgl1 libxi6 libxrender1 libxkbcommon0 libsm6 libxfixes3 libxxf86vm1 >/dev/null
uv venv -q --python 3.13 "$RUNNER_TEMP/bl"
uv pip install -q --python "$RUNNER_TEMP/bl/bin/python" bpy==5.3.1
BPY="$RUNNER_TEMP/bl/bin/python"

URL=$(grep -oiE 'https://[^[:space:]"<>]+\.(png|jpe?g|webp)' <<<"$PROMPT_TASK" | head -1 || true)
if [ -n "$URL" ]; then
  # Same photo on every VM; each VM uses a different framing so you can pick the best result.
  curl -fsSL --max-time 60 --max-filesize 20000000 "$URL" -o "$RUNNER_TEMP/input_img"
  git clone -q --depth 1 https://github.com/VAST-AI-Research/TripoSR.git "$RUNNER_TEMP/tsr"
  uv venv -q --python 3.11 "$RUNNER_TEMP/tv"
  uv pip install -q --python "$RUNNER_TEMP/tv/bin/python" --index-strategy unsafe-best-match \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    'torch==2.5.1+cpu' 'torchvision==0.20.1+cpu' 'numpy<2' omegaconf==2.3.0 Pillow==10.1.0 einops==0.7.0 \
    transformers==4.35.0 trimesh==4.0.5 'rembg[cpu]' 'huggingface-hub<0.26' 'imageio[ffmpeg]' xatlas==0.0.9 \
    moderngl==5.10.0 scikit-image
  cp "$S/torchmcubes_shim.py" "$RUNNER_TEMP/tsr/torchmcubes.py"
  RATIO=$(python3 -c "print(round(0.66+0.03*$VM_ID,2))")
  # The API key is not needed here, so third-party code does not get it.
  (cd "$RUNNER_TEMP/tsr" && env -u GEMINI_API_KEY "$RUNNER_TEMP/tv/bin/python" run.py "$RUNNER_TEMP/input_img" \
     --device cpu --mc-resolution 192 --foreground-ratio "$RATIO" --model-save-format glb --output-dir "$RUNNER_TEMP/tsr_out")
  env -u GEMINI_API_KEY "$BPY" "$S/finish_mesh.py" "$RUNNER_TEMP/tsr_out/0/mesh.glb" "$OUT/vm_${VM_ID}_image3d"
else
  # carKit (MIT, https://github.com/octopodas/carKit) at the commit in carkit.ref
  KIT="$RUNNER_TEMP/carKit"; git init -q "$KIT"
  git -C "$KIT" fetch -q --depth 1 https://github.com/octopodas/carKit.git "$(cat carkit.ref)"
  git -C "$KIT" checkout -q FETCH_HEAD
  python3 "$S/plan_3d.py" "$RUNNER_TEMP/plan.json" "$KIT"
  KIND=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['kind'])" "$RUNNER_TEMP/plan.json")
  if [ "$KIND" = car ]; then
    unset GEMINI_API_KEY                               # nothing below needs the key
    (cd "$KIT" && npm ci --omit=dev --ignore-scripts --no-audit --no-fund --silent)
    printf '#!/bin/sh\nexec "%s" "%s" "$@"\n' "$BPY" "$S/blender_shim.py" > "$RUNNER_TEMP/blender"; chmod +x "$RUNNER_TEMP/blender"
    BLENDER="$RUNNER_TEMP/blender" "$BPY" "$S/carkit_build.py" "$KIT" "$RUNNER_TEMP/plan.json" "$RUNNER_TEMP/draft.glb"
    "$BPY" "$S/carkit_finish.py" "$RUNNER_TEMP/draft.glb" "$RUNNER_TEMP/plan.json" "$OUT/vm_${VM_ID}_car"
  else
    python3 "$S/prop_agent.py" "$BPY" "$RUNNER_TEMP/plan.json" "$OUT/vm_${VM_ID}_prop"
  fi
fi
ls -la "$OUT"
