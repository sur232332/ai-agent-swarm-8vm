"""Clean an image-to-3D mesh: stand it on the ground, limit triangles, export. Usage: finish_mesh.py in.glb out_prefix"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy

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
lo, hi = bl.bounds(objs)
for o in objs:
    if o.parent is None:
        o.location -= type(lo)(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
bpy.context.view_layer.update()
bl.finish(sys.argv[2], {"source": "TripoSR"})
