"""Turn the prompt into a build plan. 8 VMs = 8 variants of the same idea."""
import json
import os
import random
import re
import sys

import gemini

VM, PROMPT = int(os.environ["VM_ID"]), os.environ["PROMPT_TASK"]
CAR = r"\b(car|sedan|suv|hatchback|coupe|taxi|vehicle|jeep|lada|vaz|bmw|opel|mercedes|audi|toyota|wagon)\b|машин|авто|седан|մեքենա"
# (min, max) in metres; the ranges keep every car buildable
LIMITS = {"length": (3.4, 5.4), "width": (1.55, 2.05), "height": (1.2, 1.95), "ground": (0.12, 0.28),
          "wheel_radius": (0.27, 0.42), "hood_height": (0.72, 1.15), "roof_start": (0.28, 0.45),
          "roof_end": (0.55, 0.9), "trunk_height": (0.8, 1.35), "squareness": (2.2, 6.0)}
SHAPES = {
    "sedan": dict(length=4.55, width=1.8, height=1.44, ground=.16, wheel_radius=.32, hood_height=.86, roof_start=.36, roof_end=.68, trunk_height=1.0, squareness=3.6),
    "suv": dict(length=4.6, width=1.9, height=1.72, ground=.22, wheel_radius=.37, hood_height=1.05, roof_start=.34, roof_end=.88, trunk_height=1.2, squareness=4.6),
    "hatchback": dict(length=4.0, width=1.75, height=1.48, ground=.16, wheel_radius=.31, hood_height=.9, roof_start=.34, roof_end=.86, trunk_height=1.05, squareness=3.6),
    "coupe": dict(length=4.5, width=1.85, height=1.3, ground=.13, wheel_radius=.34, hood_height=.8, roof_start=.4, roof_end=.62, trunk_height=.94, squareness=3.0),
    "classic": dict(length=4.12, width=1.61, height=1.44, ground=.18, wheel_radius=.3, hood_height=.92, roof_start=.36, roof_end=.7, trunk_height=.98, squareness=5.6),
}
COLORS = [[.55, .02, .02], [.02, .07, .3], [.75, .76, .78], [.015, .015, .018], [.8, .8, .76], [.03, .2, .08], [.6, .28, .02], [.2, .22, .25]]


def car_plan(raw, shape):
    plan = dict(SHAPES[shape], kind="car", shape=shape, color=COLORS[VM - 1])
    for k, (lo, hi) in LIMITS.items():
        if isinstance(raw.get(k), (int, float)):
            plan[k] = min(max(float(raw[k]), lo), hi)
    c = raw.get("color")
    if isinstance(c, list) and len(c) == 3 and all(isinstance(x, (int, float)) for x in c):
        plan["color"] = [min(max(float(x), 0), 1) for x in c]
    return plan


def offline():
    if not re.search(CAR, PROMPT, re.I):
        sys.exit("This prompt is not a car, and other models need the GEMINI_API_KEY secret.")
    rng = random.Random(f"{PROMPT}{VM}")
    low = PROMPT.lower()
    shape = next((s for s in SHAPES if s in low), "classic" if re.search(r"lada|vaz|классик", low) else list(SHAPES)[(VM - 1) % len(SHAPES)])
    return car_plan({k: v * rng.uniform(.97, 1.03) for k, v in SHAPES[shape].items()}, shape)


def online():
    raw = gemini.ask(
        f"Request: {PROMPT}\nYou are designer {VM} of 8; make variant {VM} clearly different from a default answer while obeying the request.\n"
        'If the request is a car, return {"kind":"car","shape":one of ' + str(list(SHAPES)) + ', "color":[linear r,g,b 0-1], '
        "and these numbers (metres; roof_start/roof_end are fractions of length from the nose): " + json.dumps(LIMITS) + "}.\n"
        'Otherwise return {"kind":"prop","brief":"detailed modelling brief: parts, real dimensions in metres, PBR materials"}.', as_json=True)
    if raw.get("kind") == "car":
        return car_plan(raw, raw.get("shape") if raw.get("shape") in SHAPES else "sedan")
    return {"kind": "prop", "brief": str(raw.get("brief") or PROMPT)}


plan = online() if gemini.available() else offline()
json.dump(plan, open(sys.argv[1], "w"), indent=1)
print(json.dumps(plan))
