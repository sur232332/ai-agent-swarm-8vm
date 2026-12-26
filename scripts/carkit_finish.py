"""carKit draft GLB -> game GLBs: Body + 4 wheels, forward = +Y, invisible collider, LOD0/LOD1. Usage: carkit_finish.py in.glb plan.json out_prefix"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                                             # the bpy module must load before bmesh
import bmesh
from mathutils import Matrix

import bl_common as bl

src, plan_path, out = sys.argv[1:4]
plan = json.load(open(plan_path))
bl.reset()
bpy.ops.import_scene.gltf(filepath=src)
turn = Matrix.Rotation(-math.pi / 2, 4, "Z")          # carKit's nose is -X, the game wants +Y
names = {"body": "Body", **{"wheel_" + k: "Wheel_" + k for k in ("FL", "FR", "RL", "RR")}}
found = {}
for o in bl.meshes():
    part = o.parent.name if o.parent else o.name
    if part not in names:
        sys.exit(f"unexpected part {part}: the game allows one body and 4 wheels only")
    found.setdefault(part, []).append((o, turn @ o.matrix_world.copy(), turn @ o.parent.matrix_world.translation))
if set(found) != set(names):
    sys.exit(f"missing parts: {set(names) - set(found)}")
final = {}
for part, items in found.items():
    for o, world, pivot in items:
        o.parent = None
        o.data.transform(Matrix.Translation(-pivot) @ world)
        o.matrix_world = Matrix.Translation(pivot)
    bpy.ops.object.select_all(action="DESELECT")
    for o, _, _ in items:
        o.select_set(True)
    bpy.context.view_layer.objects.active = items[0][0]
    if len(items) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = names[part]
    final[names[part]] = o
for o in list(bpy.context.scene.objects):
    if o not in final.values():
        bpy.data.objects.remove(o, do_unlink=True)
bpy.context.view_layer.update()
lo, _ = bl.bounds(bl.meshes())
for o in final.values():
    o.location.z -= lo.z
bpy.context.view_layer.update()
body = final["Body"]
axle = final["Wheel_FL"].location.z
if not (final["Wheel_FL"].location.y > 0 > final["Wheel_RL"].location.y and final["Wheel_FL"].location.x < 0):
    sys.exit("the car faces the wrong way")
lo, hi = bl.bounds(bl.meshes())
size, want = hi - lo, plan["body"]
wheelbase = final["Wheel_FL"].location.y - final["Wheel_RL"].location.y
for name, got, target, extra in (("length", size.y, want["length"], .15), ("width", size.x, want["width"], .45),
                                 ("height", size.z, want["height"], .03), ("wheelbase", wheelbase, want["wheelbase"], .002)):
    if not -.03 <= got - target <= extra:
        sys.exit(f"{name} is {got:.3f} m, planned {target:.3f} m")

b = bmesh.new()                                        # convex hull, strictly above the axles
for v in body.data.vertices:
    p = body.matrix_world @ v.co
    b.verts.new((p.x, p.y, max(p.z, axle + .06)))
hull = bmesh.ops.convex_hull(b, input=b.verts)
junk = {g for g in hull["geom_interior"] + hull["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
bmesh.ops.delete(b, geom=list(junk), context="VERTS")
bmesh.ops.dissolve_limit(b, angle_limit=.2, verts=b.verts, edges=b.edges)
bmesh.ops.triangulate(b, faces=b.faces)
me = bpy.data.meshes.new("Collider-colonly")
b.to_mesh(me)
b.free()
col = bpy.data.objects.new("Collider-colonly", me)
bpy.context.collection.objects.link(col)
for name, o in final.items():
    if o is not body:
        o.parent = body
        o.matrix_parent_inverse = body.matrix_world.inverted()
bl.finish(out, {"source": "carKit " + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "carkit.ref")).read().strip()[:7],
                "style": plan["style"], "paint": plan["paint"], "dimensions": plan["body"]})
