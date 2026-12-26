"""Clean an image-to-3D mesh: stand it on the ground, limit triangles, export. Usage: finish_mesh.py in.glb out_prefix"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix

import bl_common as bl

bl.reset()
bpy.ops.import_scene.gltf(filepath=sys.argv[1])
objs = bl.meshes()
for o in objs:
    attrs = o.data.color_attributes
    if attrs:                                         # TripoSR stores colour per vertex
        m = bl.material("Scan", (1, 1, 1), .6)
        node = m.node_tree.nodes.new("ShaderNodeVertexColor")
        node.layer_name = attrs[0].name
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        m.node_tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
        o.data.materials.clear()
        o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
# TripoSR writes Z-up, front = +X, but GLB import assumes Y-up: undo that and turn the front to +Y.
upright = Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(-math.pi / 2, 4, "X")
for o in objs:
    world = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = Matrix.Identity(4)
    o.data.transform(upright @ world)
for o in list(bpy.context.scene.objects):
    if o not in objs:
        bpy.data.objects.remove(o, do_unlink=True)
bpy.context.view_layer.update()
lo, hi = bl.bounds(objs)
for o in objs:
    o.data.transform(Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
bpy.context.view_layer.update()
bl.finish(sys.argv[2], {"source": "TripoSR"})
