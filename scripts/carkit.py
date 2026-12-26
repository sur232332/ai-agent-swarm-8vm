"""carKit: procedural car. One-piece body + 4 separate wheels, forward = Blender +Y, ground at Z 0.
Usage: python carkit.py plan.json output_prefix"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # must be loaded before bmesh
import bmesh
from mathutils import Matrix, Vector

import bl_common as bl

plan, out = json.load(open(sys.argv[1])), sys.argv[2]
L, W, H, G, R = (plan[k] for k in ("length", "width", "height", "ground", "wheel_radius"))
HOOD, TRUNK, SQ = plan["hood_height"], plan["trunk_height"], plan["squareness"]
HOOD, TRUNK = min(HOOD, H - .35), min(TRUNK, H - .2)
RS, RE = plan["roof_start"], max(plan["roof_end"], plan["roof_start"] + .2)
AX_F, AX_R = L * .5 - L * .19, -L * .5 + L * .2     # axle Y
TW = .2 + (R - .27) * .4                             # tyre width
TRACK = W / 2 - TW / 2 - .02


def smooth(a, b, t):
    t = min(max(t, 0), 1)
    return a + (b - a) * t * t * (3 - 2 * t)


def curve(keys, s):
    for (s0, v0), (s1, v1) in zip(keys, keys[1:]):
        if s <= s1:
            return smooth(v0, v1, (s - s0) / max(s1 - s0, 1e-6))
    return keys[-1][1]


BELT_F, BELT_R = HOOD + .02, max(TRUNK, HOOD) + .01
WS, RW = RS - .13, min(RE + (.1 if RE > .8 else .15), .985)   # windscreen base, rear-window base


def belt(s):
    return smooth(BELT_F, BELT_R, (s - WS) / (RW - WS))


def top(s):
    deck = curve([(0, HOOD - .2), (.05, HOOD - .1), (WS, HOOD), (RW, TRUNK), (.96, TRUNK - .02), (1, TRUNK - .12)], s)
    if WS < s < RW:
        roof = curve([(WS, belt(WS)), (RS, H - .025), ((RS + RE) / 2, H), (RE, H - .035), (RW, belt(RW))], s)
        return max(deck, roof)
    return deck


def half_width(s):
    return W / 2 * curve([(0, .8), (.07, .95), (.25, 1), (.75, 1), (.94, .95), (1, .84)], s)


def bottom(s):
    return G + curve([(0, .1), (.08, .02), (.5, 0), (.92, .03), (1, .14)], s)


def section(s, n=22):
    """Right half outline, bottom centre -> top centre."""
    w, z0, z1, zb = half_width(s), bottom(s), top(s), min(belt(s), top(s))
    cabin = z1 > zb + .03
    pts = []
    low = n // 2 + 2
    body_top = zb if cabin else z1
    for i in range(low + 1):
        a = -math.pi / 2 + (math.pi / 2 if cabin else math.pi) * i / low * (1.12 if cabin else 1)
        a = min(a, math.pi / 2)
        c, q = max(math.cos(a), 0), math.sin(a)
        x = w * c ** (2 / SQ)
        z = (z0 + body_top) / 2 + (body_top - z0) / 2 * math.copysign(abs(q) ** (2 / SQ), q)
        if cabin and a > 0:
            z = max(z, (z0 + body_top) / 2)
        pts.append((x, z))
    if cabin:
        # shoulder, inset glasshouse with tumblehome, crowned roof
        pts = pts[:-2]
        up = n - low + 2
        inset = w * .93
        roof_w = w * (.93 - .25 * (z1 - zb) / max(H - zb, .2))
        pts += [(w * .985, zb - .03), (inset, zb)]
        side = up * 2 // 3
        for i in range(1, side + 1):
            t = i / side
            pts.append((inset + (roof_w - inset) * t ** 1.25, zb + (z1 - .05 - zb) * t))
        for i in range(1, up - side + 1):
            t = i / (up - side)
            pts.append((roof_w * math.cos(t * math.pi / 2) ** .8 if t < 1 else 0, z1 - .05 + .05 * math.sin(t * math.pi / 2)))
    pts[0], pts[-1] = (0, z0), (0, z1)
    return pts


def resample(pts, n):
    d = [0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + math.dist(a, b))
    res, j = [], 0
    for i in range(n):
        t = d[-1] * i / (n - 1)
        while j < len(d) - 2 and d[j + 1] < t:
            j += 1
        k = (t - d[j]) / max(d[j + 1] - d[j], 1e-9)
        res.append(tuple(pts[j][m] + (pts[j + 1][m] - pts[j][m]) * k for m in (0, 1)))
    return res


bl.reset()
paint = bl.material("Car_Paint_Clearcoat", plan["color"], .22, .55, 1)
glass = bl.material("Tinted_Window_Glass", (.02, .03, .04), .05, .9)
trim = bl.material("Matte_Trim", (.02, .02, .022), .55, .1)
head = bl.material("Headlight_Emissive", (1, .95, .85), .1, 0, 1, 2.5)
tail = bl.material("Taillight_Emissive", (.75, .01, .01), .15, 0, 1, 1.6)
chrome = bl.material("Chrome", (.75, .75, .77), .12, 1)
rubber = bl.material("Tire_Rubber", (.018, .018, .018), .85)
MATS = [paint, glass, trim, head, tail, chrome]

NS, NP = 96, 34
bm = bmesh.new()
rings = []
for i in range(NS):
    s = i / (NS - 1)
    half = resample(section(s), NP)
    y = L / 2 - s * L
    bow = lambda x: .1 * (abs(x) / (W / 2)) ** 2 * (smooth(1, 0, s / .12) - smooth(0, 1, (s - .9) / .1))  # rounded nose/tail
    ring = [bm.verts.new((x, y - bow(x), z)) for x, z in half]
    ring += [bm.verts.new((-x, y - bow(x), z)) for x, z in half[-2:0:-1]]
    rings.append(ring)
for a, b in zip(rings, rings[1:]):
    for k in range(len(a)):
        bm.faces.new((a[k], a[(k + 1) % len(a)], b[(k + 1) % len(a)], b[k]))
bm.faces.new(rings[0])
bm.faces.new(rings[-1][::-1])
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("Body")
bm.to_mesh(me)
bm.free()
body = bpy.data.objects.new("Body", me)
bpy.context.collection.objects.link(body)
for m in MATS:
    me.materials.append(m)


def cut(name, radius, x, y, z, depth, mat):
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=48, radius1=radius, radius2=radius, depth=depth,
                          matrix=Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    m = bpy.data.meshes.new(name)
    b.to_mesh(m)
    b.free()
    m.materials.append(mat)
    o = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(o)
    mod = body.modifiers.new(name, "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", o
    mod.material_mode = "TRANSFER"
    return o


cutters = [cut(f"Arch{i}", R + .055, sx * (W / 2 - .02), y, R, TW * 2 + .12, trim)
           for i, (sx, y) in enumerate(((-1, AX_F), (1, AX_F), (-1, AX_R), (1, AX_R)))]
bpy.context.view_layer.objects.active = body
body.select_set(True)
for m in list(body.modifiers):
    bpy.ops.object.modifier_apply(modifier=m.name)
for o in cutters:
    bpy.data.objects.remove(o, do_unlink=True)

# Paint regions on the single skin
me = body.data
slot = {m.name: i for i, m in enumerate(me.materials)}
pillar = (RS + RE) / 2
for p in me.polygons:
    p.use_smooth = True
    if me.materials[p.material_index].name == trim.name:
        continue
    c, n = p.center, p.normal
    s = .5 - c.y / L
    x = abs(c.x) / (W / 2)
    kind = paint
    if WS < s < RW and c.z > belt(s) + .035:
        height = (c.z - belt(s)) / max(H - belt(s), .1)
        is_side = abs(n.x) > .55
        if is_side and height < .84 and RS - .1 < s < RE + .1 and abs(s - pillar) > .009:
            kind = glass
        elif not is_side and n.z < .93 and height < .86 and x < .72 and (s < RS or s > RE):
            kind = glass
    elif c.z < G + .1:
        kind = trim
    elif s < .06 and n.y > .3:
        if HOOD - .3 < c.z < HOOD - .17:
            kind = head if x > .5 else trim
        elif c.z < G + .24 and x < .7:
            kind = trim
    elif s > .955 and n.y < -.3 and TRUNK - .34 < c.z < TRUNK - .18 and x > .45:
        kind = tail
    p.material_index = slot[kind.name]


def lathe(name, profile, mats, seg=40):
    """Revolve (radius, x, material) around the local X axis."""
    b = bmesh.new()
    rows = [[b.verts.new((x, r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg))) for i in range(seg)]
            for r, x, _ in profile]
    for a, (r0, r1) in enumerate(zip(rows, rows[1:])):
        for i in range(seg):
            f = b.faces.new((r0[i], r0[(i + 1) % seg], r1[(i + 1) % seg], r1[i]))
            f.material_index, f.smooth = profile[a][2], True
    b.faces.new(rows[0])
    b.faces.new(rows[-1])
    return b


def wheel(name, side, y):
    h, rim = TW / 2, R * .68
    prof = [(rim * .97, -h * .8, 0), (rim * 1.05, -h, 0), (R * .93, -h, 0), (R, -h * .72, 0), (R, -h * .06, 0), (R * .985, 0, 0),
            (R, h * .06, 0), (R, h * .72, 0), (R * .93, h, 0), (rim * 1.05, h, 0), (rim * .98, h * .82, 1), (rim * .9, h * .8, 1),
            (rim * .86, h * .1, 2)]
    b = lathe(name, prof, None)
    for i in range(5):                                # spokes + hub
        rot = Matrix.Rotation(2 * math.pi * i / 5, 4, "X")
        geo = bmesh.ops.create_cube(b, size=1, matrix=rot @ Matrix.Translation((h * .62, 0, rim * .5)) @ Matrix.Diagonal((h * .22, rim * .24, rim * .86, 1)))
        fs = {f for v in geo["verts"] for f in v.link_faces}
        for v in geo["verts"]:
            local = rot.inverted() @ v.co
            if local.z > rim * .5:
                local.y *= .62
                v.co = rot @ local
        for f in fs:
            f.material_index = 1
        bmesh.ops.bevel(b, geom=list({e for f in fs for e in f.edges}), offset=.008, segments=2, affect="EDGES", material=1)
    geo = bmesh.ops.create_cone(b, cap_ends=True, segments=24, radius1=rim * .24, radius2=rim * .19, depth=h * .5,
                                matrix=Matrix.Translation((h * .62, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = 1
    if side < 0:
        bmesh.ops.transform(b, matrix=Matrix.Rotation(math.pi, 4, "Z"), verts=b.verts)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    m = bpy.data.meshes.new(name)
    b.to_mesh(m)
    b.free()
    for mt in (rubber, chrome, trim):
        m.materials.append(mt)
    o = bpy.data.objects.new(name, m)
    o.location = (side * TRACK, y, R)                 # origin = rotation axis
    bpy.context.collection.objects.link(o)
    return o


def rounded(name, size, loc, mat, bevel=.02):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1, matrix=Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(b, geom=b.edges[:], offset=min(bevel, min(size) * .45), segments=3, affect="EDGES")
    m = bpy.data.meshes.new(name)
    b.to_mesh(m)
    b.free()
    m.materials.append(mat)
    for p in m.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, m)
    o.location = loc
    bpy.context.collection.objects.link(o)
    return o


ym = L / 2 - (WS + .075) * L
parts = [rounded("Mirror", (.17, .09, .11), (sx * (half_width(WS + .07) + .05), ym, belt(WS) + .06), paint, .035) for sx in (-1, 1)]
parts += [rounded("Plate", (.5, .02, .11), (0, y, z), chrome, .008) for y, z in ((L / 2 + .003, G + .3), (-L / 2 - .003, TRUNK - .42))]
bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
body.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()                                 # still one single body mesh

for name, sx, y in (("Wheel_FL", -1, AX_F), ("Wheel_FR", 1, AX_F), ("Wheel_RL", -1, AX_R), ("Wheel_RR", 1, AX_R)):
    wheel(name, sx, y).parent = body

col = bpy.data.objects.new("Body-col", bpy.data.meshes.new("Body-col"))   # convex hull above the axles
b = bmesh.new()
for s in (0, .12, WS, RS, RE, RW, 1):
    for sx in (-1, 1):
        for z in (R + .08, belt(s)):
            b.verts.new((sx * half_width(s), L / 2 - s * L, min(z, top(s))))
        b.verts.new((sx * half_width(s) * .68, L / 2 - s * L, top(s)))
hull = bmesh.ops.convex_hull(b, input=b.verts)
bmesh.ops.delete(b, geom=list({g for g in hull["geom_interior"] + hull["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
b.to_mesh(col.data)
b.free()
bpy.context.collection.objects.link(col)
col.parent = body
bpy.context.view_layer.update()
bl.finish(out, {"shape": plan["shape"], "color": plan["color"]})
