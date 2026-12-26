"""Shared Blender helpers: materials, triangle counts, preview render, LODs, GLB export."""
import json
import math
import sys

import bpy
from mathutils import Vector

MAX_LOD0, MAX_LOD1 = 38000, 20000
COL = ("-col", "-colonly")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, rough=.5, metal=0., coat=0., emit=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .03
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.endswith(COL)]


def tris(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in objs:
        me = o.evaluated_get(dg).to_mesh()
        total += sum(len(p.vertices) - 2 for p in me.polygons)
    return total


def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))


def ground():
    """Put the model on Z = 0, centred on X/Y."""
    bpy.context.view_layer.update()
    lo, hi = bounds(meshes())
    move = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in bpy.context.scene.objects:
        if o.parent is None:
            o.matrix_world.translation += move
    bpy.context.view_layer.update()


def add_collider(limit=32):
    """One physics-only mesh ("-colonly": invisible StaticBody3D in Godot): a box per separate part, so open
    shapes such as shelters stay walkable. A part that would fill the interior keeps its own triangles."""
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = bounds(meshes())
    whole = max((hi.x - lo.x) * (hi.y - lo.y) * (hi.z - lo.z), 1e-9)
    parts = []
    for o in meshes():
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = [o.matrix_world @ v.co for v in me.vertices]
        root = list(range(len(co)))

        def find(i):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i
        for e in me.edges:
            root[find(e.vertices[0])] = find(e.vertices[1])
        groups = {}
        for p in me.polygons:
            groups.setdefault(find(p.vertices[0]), []).append(tuple(p.vertices))
        for faces in groups.values():
            pts = [co[i] for f in faces for i in f]
            a, b = Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))
            if max(b - a) >= .25:
                parts.append(((b - a).length, a, b, faces, co))
        ev.to_mesh_clear()
    parts.sort(key=lambda t: -t[0])
    verts, polys = [], []
    for _, a, b, faces, co in parts[:limit]:
        n, d = len(verts), b - a
        if d.x * d.y * d.z > .25 * whole and len(faces) > 6:
            index = {v: n + k for k, v in enumerate(dict.fromkeys(i for f in faces for i in f))}
            verts += [co[v] for v in index]
            polys += [tuple(index[i] for i in f) for f in faces]
        else:
            verts += [(x, y, z) for x in (a.x, b.x) for y in (a.y, b.y) for z in (a.z, b.z)]
            polys += [tuple(n + i for i in f) for f in
                      ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    if polys:
        me = bpy.data.meshes.new("Collider-colonly")
        me.from_pydata(verts, [], polys)
        bpy.context.collection.objects.link(bpy.data.objects.new("Collider-colonly", me))


def decimate(objs, target):
    have = tris(objs)
    if have > target:
        for o in objs:
            if tris([o]) > 200:
                o.modifiers.new("LOD", "DECIMATE").ratio = target / have * .97
    bpy.context.view_layer.update()


def export(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, export_yup=True)


def preview(path):
    lo, hi = bounds(meshes())
    c, size = (lo + hi) / 2, max((hi - lo).length, .01)
    sc = bpy.context.scene
    extras = []

    def add(name, data, loc):
        o = bpy.data.objects.new(name, data)
        o.location = loc
        sc.collection.objects.link(o)
        extras.append(o)
        return o

    # Back off just far enough that every corner of the bounding box is inside the 16:9 frame.
    view = Vector((.95, 1.2, .5)).normalized()
    into = view.to_track_quat("Z", "Y").inverted()
    tx, ty = 18 / 50, 18 / 50 * 9 / 16
    corners = [into @ (Vector((x, y, z)) - c) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    dist = max(q.z + max(abs(q.x) / tx, abs(q.y) / ty) for q in corners) * 1.08
    cam = add("Cam", bpy.data.cameras.new("Cam"), c + view * dist)
    cam.data.lens = 50
    cam.data.clip_end = size * 20
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    for loc, watts, s in (((.8, 1.2, 1.4), 90, 1.2), ((-1.4, .3, 1.), 45, 1.6), ((.2, -1.4, 1.1), 60, .8)):
        l = bpy.data.lights.new("L", "AREA")
        l.energy, l.size = watts * size * size / 4, s * size
        o = add("L", l, c + Vector(loc) * size)
        o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler()
    g = bpy.data.meshes.new("Ground")
    r = size * 6
    g.from_pydata([(-r, -r, lo.z), (r, -r, lo.z), (r, r, lo.z), (-r, r, lo.z)], [], [(0, 1, 2, 3)])
    g.materials.append(material("Preview_Ground", (.18, .19, .2), .45))
    add("Ground", g, (0, 0, 0))
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.6, .7, .85, 1), .35
    sc.world = w
    hidden = [o for o in sc.objects if o.name.endswith(COL)]
    for o in hidden:
        o.hide_render = True
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", 48, True
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in extras:
        bpy.data.objects.remove(o, do_unlink=True)


def finish(out, info=None):
    """Check the budget, render, export LOD0 + LOD1 and write a report."""
    objs = meshes()
    if not objs:
        sys.exit("nothing was modelled")
    decimate(objs, MAX_LOD0)
    n0 = tris(objs)
    if n0 > MAX_LOD0:
        sys.exit(f"LOD0 has {n0} triangles, limit {MAX_LOD0}")
    preview(out + "_preview.png")
    export(out + "_LOD0.glb")
    decimate(objs, min(MAX_LOD1, max(n0 // 3, 500)))
    n1 = tris(objs)
    export(out + "_LOD1.glb")
    lo, hi = bounds(objs)
    report = dict(info or {}, lod0_tris=n0, lod1_tris=n1, size_m=[round(x, 3) for x in hi - lo],
                  objects=[o.name for o in bpy.context.scene.objects])
    if not all(math.isfinite(x) for x in report["size_m"]):
        sys.exit("invalid geometry")
    json.dump(report, open(out + "_report.json", "w"), indent=1)
    print(json.dumps(report))
