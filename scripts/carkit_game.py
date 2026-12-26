
# --- swarm_8vm: game version of the template above --------------------------------------------------------------
# Rules of the game: ONE fixed body (no opening doors, no cabin) + 4 wheels. Panel lines stay as dark grooves.
from mathutils import Matrix, Vector

SPACING = .075
_road_cut = cut


class OnePiece:
    """Hands the template's cuts to the cutter but keeps the door outline as a drawn line: the body stays one skin."""

    def __init__(self, cutter):
        self._cutter, self.door = cutter, None

    def __getattr__(self, name):
        return getattr(self._cutter, name)

    def add_param(self, label, poly, grow=0.0):
        if label == 'door':
            self.door = poly
        elif label != 'gap':
            self._cutter.add_param(label, poly, grow)


def materials():
    M = finishes.materials((.09, .26, .22))
    M['tint'] = ck.material('Tinted window glass', (.012, .016, .02), 0, .05)
    M['lamp'] = ck.material('Headlamp glass', (.86, .87, .84), 0, .08)
    return M


def build(M):
    b = loft()
    cutter = ck.Cutter(b, grid=.02, spacing=SPACING, curvature_angle=.3, min_spacing=.034, metric='local')
    one = OnePiece(cutter)
    _road_cut(one)
    dom, tris, labels = cutter.triangulate()
    groups, parts = defaultdict(list), defaultdict(list)
    for tri, label in zip(tris, labels):
        groups[label].append(tri)
    body = parts['body']

    def skin(group, name, mat, **kw):
        body.append(ck.skin_piece(b, dom, groups[group], name, M[mat], **kw))
    skin('skin', 'Body shell', 'paint')
    uv = np.array(one.door)
    line = b.eval(uv[:, 0], uv[:, 1])
    for side in (1, -1):
        path = dt.resample_turns([(side * x, y, z) for x, y, z in line], .07, .3)
        body.append(ck.tube('Panel line', path, .0035, M['black'], 4, closed=True))
    for group, name in [('wind', 'Windscreen'), ('rear', 'Rear window'), ('quarter', 'Quarter light'), ('window', 'Side window')]:
        skin(group, name, 'tint', inset=.006)
        body.extend(dt.gasket(b, dom, groups[group], name, M, chrome=False, spacing=.06, turn=.35,
                              centre=group in ('wind', 'rear')))
    skin('grille', 'Radiator intake', 'black', inset=.015)
    skin('head', 'Headlamp', 'lamp', inset=.003)
    skin('tail', 'Tail lamp', 'red', inset=.003)
    return b, dom, groups, parts


def dress(b, dom, groups, parts, M):
    body, pivots = parts['body'], {}
    for y, axle in [(AXLE_F, 'F'), (AXLE_R, 'R')]:
        for side, letter in [(1, 'L'), (-1, 'R')]:
            key, p = 'wheel_' + axle + letter, (side * TRACK_F / 2, y, WHEEL_R)
            # dt.wheel applies `side` twice, so its right wheels show their back: build a left wheel and turn it round.
            parts[key] = dt.wheel('Wheel', p, 1, WHEEL_R, TYRE_W, .65 * WHEEL_R, M, hubcap=.31 * WHEEL_R, segments=36)
            if side < 0:
                turn = Matrix.Translation(p) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation(-Vector(p))
                for o in parts[key]:
                    o.data.transform(turn)
            pivots[key] = p
            body.append(ck.lathe('Wheel arch liner', [(1.112 * WHEEL_R, side * x * W) for x in (.29, .48)],
                                 M['arch'], 24, (0, y, WHEEL_R), (1, 0, 0), arc=(math.pi - .12, 2 * math.pi + .12)))
    body.append(ck.rbox('Floor', (0, 0, .15 * H), (.6 * W, .86 * L, .05), M['floor']))
    for t in np.linspace(3.5, 4.3, 5):
        u = np.linspace(-1.02, 1.02, 17)
        body.append(ck.tube('Grille bar', b.eval(u, np.full_like(u, t)), .006, M['satin'], 5))
    for y, view in [(0, 'front'), (12, 'rear')]:
        u = np.linspace(-3.1, 3.1, 40) + y
        body.append(ck.tube('Bumper ' + view, b.eval(u, np.full_like(u, 3.0)), .02, M['chrome'], 8))
    for side in (-1, 1):
        x, y, z = b.eval([6.08], [5.60])[0]
        body.append(ck.rbox('Handle', (side * x, y, z), (.031, .135, .026), M['chrome'], segments=1))
        x, y, z = b.eval([3.95], [7.2])[0]
        body.append(ck.rbox('Mirror', (side * (x + .085), y, z + .05), (.17, .09, .11), M['paint'], bevel=.035, segments=3))
        body.append(ck.rbox('Mirror glass', (side * (x + .09), y + .044, z + .05), (.13, .006, .08), M['mirror'], bevel=.002, segments=1))
    for u, view in ((0, -1), (12, 1)):
        x, y, z = b.eval([u], [3.0 if view < 0 else 3.35])[0]
        body.append(ck.rbox('Number plate', (0, y + view * .022, z), (.5, .012, .11), M['plate'], bevel=.003, segments=1))
    return pivots


_materials = materials


def materials():
    M = _materials()
    M['plate'] = ck.material('Number plate white', (.8, .8, .78), 0, .4)
    return M
