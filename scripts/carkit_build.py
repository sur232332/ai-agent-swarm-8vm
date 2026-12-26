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
# carKit compares "dimensions" with the outer bounds, but our mirrors stick out: rename the key and let carkit_finish.py compare.
model, config = f"{kit}/cars/{car}/model.py", f"{kit}/cars/{car}/car.json"
text = open(model).read()
if text.count("['dimensions']") != 1:
    sys.exit("carKit's template changed: update carkit_build.py")
cfg = json.load(open(config))
plan["body"] = cfg["body"] = cfg.pop("dimensions")
json.dump(cfg, open(config, "w"), indent=2)
json.dump(plan, open(plan_path, "w"), indent=1)
with open(model, "w") as f:
    f.write(text.replace("['dimensions']", "['body']") + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "carkit_game.py")).read())
subprocess.run([sys.executable, "car.py", "build", car, "--draft"], cwd=kit, check=True)
shutil.copy(f"{kit}/build/drafts/{car}/{car}.glb", out)
