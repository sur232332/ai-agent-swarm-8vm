"""Turn the prompt into a build plan: plan_3d.py plan.json carkit_dir. 8 VMs = 8 variants of the same idea."""
import json
import os
import random
import re
import sys

import gemini

VM, PROMPT = int(os.environ["VM_ID"]), os.environ["PROMPT_TASK"]
CAR = r"\b(car|sedan|suv|hatchback|coupe|taxi|vehicle|jeep|lada|vaz|bmw|opel|mercedes|audi|toyota|wagon)\b|машин|авто|седан|մեքենա"
sys.path.insert(0, os.path.join(sys.argv[2], "models"))
from parameters import STYLES, parameters  # noqa: E402  carKit's own proportions and limits

COLORS = ["#8c1414", "#1c3f7a", "#c9cbd0", "#161619", "#d8d5c8", "#1f5a34", "#b0641a", "#4a5058"]
DIMS = ("length", "width", "height", "wheelbase", "wheel_radius")


def car_plan(raw, style):
    """Keep every dimension the model asked for as long as carKit accepts the car."""
    dims, base = {}, parameters(style)
    for k in DIMS:
        v = raw.get(k)
        if isinstance(v, (int, float)):
            v = round(min(max(float(v), base[k] * .85), base[k] * 1.18), 3)
            try:
                parameters(style, **dims, **{k: v})
                dims[k] = v
            except ValueError as e:
                print(f"{k}={v} rejected by carKit: {e}")
    paint = str(raw.get("paint", "")).lower()
    return {"kind": "car", "style": style, "dimensions": dims,
            "paint": paint if re.fullmatch(r"#[0-9a-f]{6}", paint) else COLORS[VM - 1]}


def named_style():
    words = {"wagon": r"wagon|suv|jeep|универсал", "hatch": r"hatch|хэтч", "coupe": r"coupe|купе", "saloon": r"sedan|saloon|taxi|lada|vaz|седан"}
    return next((k for k, w in words.items() if re.search(w, PROMPT.lower())), None)


def offline():
    if not re.search(CAR, PROMPT, re.I):
        sys.exit("This prompt is not a car, and other models need the GEMINI_API_KEY secret.")
    rng = random.Random(f"{PROMPT}{VM}")
    style = named_style() or list(STYLES)[(VM - 1) % len(STYLES)]
    return car_plan({k: v * rng.uniform(.96, 1.04) for k, v in parameters(style).items() if k in DIMS[:3]}, style)


def online():
    raw = gemini.ask(
        f"Request: {PROMPT}\nYou are designer {VM} of 8; make variant {VM} clearly different from a default answer while obeying the request.\n"
        'If the request is a car, return {"kind":"car","style":one of ' + str(list(STYLES)) + ', "paint":"#rrggbb", '
        f"If the request names no body type use {list(STYLES)[(VM - 1) % len(STYLES)]!r}, if it names no colour stay near {COLORS[VM - 1]}. "
        "Add, only if the request needs it, length, width, height, wheelbase, wheel_radius in metres. Typical values: "
        + json.dumps({k: {d: parameters(k)[d] for d in DIMS} for k in STYLES}) + "}.\n"
        'Otherwise return {"kind":"prop","brief":"detailed modelling brief: parts, real dimensions in metres, PBR materials"}.', as_json=True)
    if raw.get("kind") == "car":
        style = raw.get("style") if raw.get("style") in STYLES else "saloon"
        if not named_style():                          # Gemini gives everyone the same body: share the styles out here
            mine = list(STYLES)[(VM - 1) % len(STYLES)]
            raw, style = (raw if mine == style else {"paint": raw.get("paint")}), mine
        return car_plan(raw, style)
    return {"kind": "prop", "brief": str(raw.get("brief") or PROMPT)}


plan = online() if gemini.available() else offline()
json.dump(plan, open(sys.argv[1], "w"), indent=1)
print(json.dumps(plan))
