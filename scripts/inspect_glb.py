"""Check downloaded GLBs for Godot: python inspect_glb.py results/<run-id>   (needs trimesh, numpy; no Blender)"""
import glob
import json
import os
import re
import struct
import sys

import numpy as np
import trimesh

LIMIT = {"LOD0": 38000, "LOD1": 20000}
rows = []
for path in sorted(glob.glob(os.path.join(sys.argv[1], "**", "*_LOD?.glb"), recursive=True)):
    lod = path[-8:-4]
    raw = open(path, "rb").read()
    gltf = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
    scene = trimesh.load(path, process=False)
    lo, hi, tris, col_tris, bad = np.full(3, np.inf), np.full(3, -np.inf), 0, 0, []
    degenerate = 0
    col_lo, col_hi = np.full(3, np.inf), np.full(3, -np.inf)
    for node in scene.graph.nodes_geometry:
        m, geom = scene.graph[node]
        g = scene.geometry[geom]
        v = trimesh.transform_points(g.vertices, m)
        if re.search(r"-col(only)?", node + geom):
            col_tris += len(g.faces)
            col_lo, col_hi = np.minimum(col_lo, v.min(0)), np.maximum(col_hi, v.max(0))
            continue
        tris += len(g.faces)
        degenerate += int((g.area_faces < 1e-10).sum())
        lo, hi = np.minimum(lo, v.min(0)), np.maximum(hi, v.max(0))
        if not np.isfinite(v).all():
            bad.append("non-finite vertices")
    prims = [p for n in gltf["meshes"] if "-col" not in n["name"] for p in n["primitives"]]
    if tris > LIMIT[lod]:
        bad.append("too many triangles")
    if abs(lo[1]) > .01:
        bad.append(f"ground at Y={lo[1]:.3f}")
    if any("material" not in p for p in prims):
        bad.append("mesh part without material")
    if any("NORMAL" not in p["attributes"] for p in prims):
        bad.append("no normals")
    if max(hi - lo) > 12:
        bad.append(f"suspicious size {max(hi - lo):.1f} m")
    if not col_tris:
        bad.append("no collider")
    rows.append(dict(file=os.path.basename(path), lod=lod, tris=tris, kb=round(len(raw) / 1024),
                     size_m=[round(float(x), 2) for x in hi - lo], ground_y=round(float(lo[1]), 4),
                     center_xz=[round(float((lo[i] + hi[i]) / 2), 3) for i in (0, 2)],
                     materials=[m["name"] for m in gltf.get("materials", [])], collider_tris=col_tris,
                     collider_size_m=[round(float(x), 2) for x in col_hi - col_lo] if col_tris else None,
                     draw_calls=len(prims), degenerate=degenerate, problems=bad))
json.dump(rows, open(os.path.join(sys.argv[1], "inspection.json"), "w"), indent=1)
for r in rows:
    print(json.dumps(r))
sys.exit(any(r["problems"] for r in rows) or not rows)
