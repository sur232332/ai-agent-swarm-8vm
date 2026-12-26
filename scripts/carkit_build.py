"""Plan -> carKit project -> draft GLB. Usage: carkit_build.py carkit_dir plan.json out.glb  (BLENDER = blender or the bpy shim)"""
import json
import os
import shutil
import subprocess
import sys

kit, plan_path, out = map(os.path.abspath, sys.argv[1:4])
plan = json.load(open(plan_path))
car = "swarm-car"
new = [sys.executable, "car.py", "new", car, "--style", plan["style"], "--paint", plan["paint"]]
for k, v in plan["dimensions"].items():
    new += ["--" + k.replace("_", "-"), str(v)]
subprocess.run(new, cwd=kit, check=True)
with open(f"{kit}/cars/{car}/model.py", "a") as f:
    f.write(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "carkit_game.py")).read())
subprocess.run([sys.executable, "car.py", "build", car, "--draft"], cwd=kit, check=True)
shutil.copy(f"{kit}/build/drafts/{car}/{car}.glb", out)
