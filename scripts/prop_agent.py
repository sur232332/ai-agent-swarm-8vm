"""Gemini writes a bpy script for any non-car object; it runs without the API key and gets 4 tries."""
import json
import os
import re
import subprocess
import sys

import gemini

bpy_python, plan_path, out = sys.argv[1:4]
here = os.path.dirname(os.path.abspath(__file__))
brief = json.load(open(plan_path))["brief"]
script = out + "_model.py"
RULES = f"""Write a Python script for Blender 5.3 (bpy, bmesh, mathutils) that models this object:
{brief}
Rules: define exactly one function `build()` that creates the mesh objects in the current, empty scene. Use bpy.data/bmesh, not bpy.ops.
Metres, Z up, front = +Y, resting on Z=0, centred on X/Y. Real modelled detail with bevelled edges (no raw cubes), smooth shading where round.
Use `from bl_common import material` -> material(name, (r,g,b), rough, metal, coat, emit) and separate material slots.
Under 38000 triangles after modifiers. No files, network, cameras or lights. Return only the code."""
CLEAN = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "HF_TOKEN", "GITHUB_TOKEN")}
prompt = RULES
for attempt in range(1, 5):
    code = gemini.ask(prompt)
    block = re.search(r"```(?:python)?\s*\n(.*?)```", code, re.S)
    code = block.group(1) if block else code
    with open(script, "w") as f:
        f.write(code)
    runner = ("import sys,runpy;sys.path.insert(0,sys.argv[1]);import bl_common as bl;bl.reset();"
              "runpy.run_path(sys.argv[2])['build']();import bpy;bpy.context.view_layer.update();bl.finish(sys.argv[3])")
    try:
        r = subprocess.run([bpy_python, "-c", runner, here, script, out], env=CLEAN, text=True, capture_output=True, timeout=600)
        log, ok = r.stdout + r.stderr, r.returncode == 0
    except subprocess.TimeoutExpired:
        log, ok = "timed out after 600 s", False
    print(f"attempt {attempt}: {'ok' if ok else 'failed'}\n{log[-1500:]}", flush=True)
    if ok:
        sys.exit(0)
    prompt = f"{RULES}\n\nYour previous script failed.\nSCRIPT:\n{code}\nERROR:\n{log[-2500:]}\nReturn the full corrected script."
sys.exit("no working model after 4 attempts")
