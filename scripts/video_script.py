"""Narration script: Gemini when a key is set, otherwise the prompt itself split into scenes."""
import json
import os
import re
import sys

import gemini

VM, PROMPT = int(os.environ["VM_ID"]), os.environ["PROMPT_TASK"].strip()
ANGLES = ["surprising fact first", "problem then solution", "step-by-step how-to", "myth versus truth",
          "beginner question answered", "three quick tips", "before and after", "why it matters now"]
if gemini.available():
    d = gemini.ask(
        f"Write a 25-40 second English voice-over for the YouTube tech channel 'Sur Tech Info'.\nTopic: {PROMPT}\nAngle: {ANGLES[VM - 1]}.\n"
        "Only state facts you are sure of. Hook in the first sentence, no greeting. "
        'Return {"title": max 45 characters, "scenes": [4-6 of {"heading": max 28 characters, "text": 1-2 spoken sentences}]}.', as_json=True)
    scenes = [{"heading": str(s["heading"])[:40], "text": str(s["text"]).strip()} for s in d["scenes"] if str(s.get("text", "")).strip()][:8]
    title = str(d["title"])[:60]
else:
    parts = [p.strip() for p in re.split(r"(?<=[.!?։])\s+", PROMPT) if p.strip()][:8]
    title = parts[0] if len(parts[0]) <= 45 else "Sur Tech Info"
    scenes = [{"heading": " ".join(p.split()[:4])[:40], "text": p} for p in parts]
if not scenes:
    sys.exit("empty script")
json.dump({"title": title, "vertical": VM % 2 == 1, "variant": VM, "scenes": scenes}, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
print(title, len(scenes), "scenes")
