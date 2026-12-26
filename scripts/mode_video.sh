#!/usr/bin/env bash
# Script -> CPU TTS -> auto-editor -> Remotion (Babylon.js) -> FFmpeg. Odd VMs 9:16, even VMs 16:9.
set -euo pipefail
OUT="$PWD/output/vm_${VM_ID}"; S="$PWD/scripts"; W="$RUNNER_TEMP/video"; PUB="$PWD/remotion/public"
mkdir -p "$W" "$PUB"
sudo apt-get update -qq
sudo apt-get install -y -qq ffmpeg espeak-ng libnss3 libdbus-1-3 libatk1.0-0 libasound2t64 libxrandr2 libxkbcommon0 \
  libxfixes3 libxcomposite1 libxdamage1 libgbm1 libcups2 libcairo2 libpango-1.0-0 libatk-bridge2.0-0 >/dev/null
uv venv -q --python 3.12 "$W/venv"
uv pip install -q --python "$W/venv/bin/python" neutts==2.0.1 piper-tts==1.9.2 auto-editor==31.13.0
export PATH="$W/venv/bin:$PATH"

python "$S/video_script.py" "$W/script.json"
(cd remotion && env -u GEMINI_API_KEY -u HF_TOKEN npm ci --no-audit --no-fund --silent)
env -u GEMINI_API_KEY python "$S/narrate.py" "$W/script.json" "$PUB" "$W/props.json"

unset GEMINI_API_KEY HF_TOKEN
cd remotion
npx remotion render src/index.ts SurTechInfo "$W/raw.mp4" --props="$W/props.json" --gl=swangle --concurrency=2 --log=warn
npx remotion still src/index.ts SurTechInfo "${OUT}_thumbnail.png" --props="$W/props.json" --gl=swangle --frame=45 --log=warn
ffmpeg -v error -y -i "$W/raw.mp4" -c:v copy -af loudnorm=I=-14:TP=-1.5:LRA=11 -ar 48000 -c:a aac -b:a 192k -movflags +faststart "${OUT}_video.mp4"
cp "$W/script.json" "${OUT}_script.json"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate:format=duration -of json "${OUT}_video.mp4" | tee "${OUT}_probe.json"
