#!/usr/bin/env python3
"""Runs `blender ... --python FILE -- ARGS` with the bpy module, so carKit works without a full Blender install."""
import runpy
import sys

if "--version" in sys.argv:
    import bpy
    print("Blender", bpy.app.version_string, "(bpy module)")
else:
    script = sys.argv[sys.argv.index("--python") + 1]
    runpy.run_path(script, run_name="__main__")
