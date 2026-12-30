"""Parametric STEP package geometry, in millimetres.

X points right, Y up and Z away from the board surface. Each builder takes
nominal dimensions, maximum height and the footprint's contact positions.
Repeated contacts share geometry in the exported assembly.
"""
from __future__ import annotations

from math import copysign, cos, hypot, pi, radians, sin

from build123d import Axis, Box, Circle, Cylinder, Edge, Face, GeomType, Plane, Polygon, Pos, Rectangle, RectangleRounded, Rot, SlotOverall, Solid, Sphere, Vector, Wire, chamfer, extrude, fillet, loft, revolve

from .solid import Piece

BOTH = [(0, 0, 0), (0, 0, 180)]
SKIN = .03                          # metal on ceramic
EDGE = .025                         # how round an edge is that nobody rounded


# ------------------------------------------------------------------ shapes
def box(x0, y0, z0, x1, y1, z1, r=0.0):
    """r: all edges rounded"""
    shape = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    return rounded(shape, shape.edges(), min(r, .4 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))))


def rod(x, y, z, r, h):
    return Pos(x, y, z + h / 2) * Cylinder(r, h)


def plate(points, z, h):
    """a flat outline, h thick"""
    return Pos(0, 0, z) * extrude(Polygon(*points, align=None), h)


def rounded(shape, edges, r):
    """as round as it can be made"""
    for size in (r, r / 2, r / 4):
        if size < .008:
            break
        try:
            made = fillet(edges, size)
            if made.is_valid:
                return made
        except Exception:
            continue
    return shape


def smooth(shape, step=12):
    """KiCad draws a circle with a corner every 30 degrees, which shows on a large can. A round face cut into slices has a corner at least at every cut."""
    from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideAngle
    cut = ShapeUpgrade_ShapeDivideAngle(radians(step), shape.wrapped)
    return Solid(cut.Result()) if cut.Perform() and cut.Result().ShapeType() == shape.solid().wrapped.ShapeType() else shape


def molded(w, d, z0, z1, x=0.0, mid=.5, draft=8.0, cut=0.0, bevel=0.0):
    """A plastic body, widest where the halves of the mould meet: there runs a fine step. mid: how high that is; cut: the corner at pin 1 is cut off; bevel: the edge along pin 1 is slanted, as on every SO."""
    zm, slope, step, halves = z0 + (z1 - z0) * mid, sin(radians(draft)), min(.012, .004 * min(w, d)), []
    for ends, less in (((z0, zm), 0), ((zm, z1), step)):
        faces = []
        for z in ends:
            s = slope * abs(z - zm) + less
            a, b, c = w / 2 - s, d / 2 - s, cut
            faces.append(Pos(x, 0, z) * (Polygon((-a, -b), (a, -b), (a, b), (-a + c, b), (-a, b - c), align=None) if cut else Rectangle(2 * a, 2 * b)))
        halves.append(loft(faces, ruled=True))
    if bevel:
        # The drafted wall extends beyond the top edge. Keep the cutting face at
        # 45 degrees but move the other faces clear of the wall to avoid a lip.
        left = x - w / 2 + slope * (z1 - zm) + step
        size = 3 * bevel * 2 ** .5
        halves[1] -= Pos(left - bevel, 0, z1 + bevel) * Rot(0, 45, 0) * Box(size, d + 1, size)
    r = min(.08, .06 * min(w, d, 2 * (z1 - z0)))
    low, high = (rounded(half, half.edges().filter_by(lambda e: abs(e.center().Z - zm) > 1e-4), r) for half in halves)
    return low + high


BEND = 1.7                                          # the radius of a bend of a lead along the middle of the metal, in thicknesses


def strip(points, t, width, bend=None):
    """Sheet metal of thickness t, bent along its middle line in the plane x-z, `width` wide along y. bend: radius of the middle line in each corner, one number or a list."""
    n = len(points)
    unit = lambda a, b: ((b[0] - a[0]) / hypot(b[0] - a[0], b[1] - a[1]), (b[1] - a[1]) / hypot(b[0] - a[0], b[1] - a[1]))
    long = lambda k: hypot(points[k + 1][0] - points[k][0], points[k + 1][1] - points[k][1])
    left = lambda u: (-u[1], u[0])
    bends = list(bend) if isinstance(bend, (list, tuple)) else [bend or t] * (n - 2)
    sides = {1: [], -1: []}                 # what follows on each side: ('to', point) or ('arc', middle, end)
    first, last = unit(points[0], points[1]), unit(points[-2], points[-1])
    at = lambda p, u, s: (p[0] + left(u)[0] * s * t / 2, p[1] + left(u)[1] * s * t / 2)
    for s in sides:
        sides[s].append(('to', at(points[0], first, s)))
    for k in range(1, n - 1):
        p, u, v = points[k], unit(points[k - 1], points[k]), unit(points[k], points[k + 1])
        turn = u[0] * v[1] - u[1] * v[0]                # to the left when positive
        half = abs(turn) / (1 + u[0] * v[0] + u[1] * v[1] + 1e-12)         # the tangent of half the angle
        if half < 1e-6:
            continue
        room = min(long(k - 1) * (1 if k == 1 else .5), long(k) * (1 if k == n - 2 else .5))
        r = min(bends[k - 1], room / half * .999)
        for s in sides:
            own = r - s * copysign(t / 2, turn)
            if r - t / 2 < .01:                         # no room for a bend: a sharp corner
                m = (left(u)[0] + left(v)[0], left(u)[1] + left(v)[1])
                size = 2 / (m[0] ** 2 + m[1] ** 2)
                sides[s].append(('to', (p[0] + m[0] * size * s * t / 2, p[1] + m[1] * size * s * t / 2)))
                continue
            a, b = (p[0] - u[0] * r * half, p[1] - u[1] * r * half), (p[0] + v[0] * r * half, p[1] + v[1] * r * half)
            c = (a[0] + left(u)[0] * copysign(r, turn), a[1] + left(u)[1] * copysign(r, turn))
            way = unit(c, p)
            sides[s] += [('to', at(a, u, s)), ('arc', (c[0] + way[0] * own, c[1] + way[1] * own), at(b, v, s))]
    for s in sides:
        sides[s].append(('to', at(points[-1], last, s)))
    where = lambda p: Vector(p[0], -width / 2, p[1])
    edges = []

    def line(a, b):
        if hypot(a[0] - b[0], a[1] - b[1]) > 1e-6:
            edges.append(Edge.make_line(where(a), where(b)))
    for s in sides:
        now = sides[s][0][1]
        for what, *to in sides[s][1:]:
            if what == 'to':
                line(now, to[0])
            else:
                edges.append(Edge.make_three_point_arc(where(now), where(to[0]), where(to[1])))
            now = to[-1]
    line(sides[1][0][1], sides[-1][0][1])
    line(sides[1][-1][1], sides[-1][-1][1])
    return Solid.extrude(Face(Wire(edges)), Vector(0, width, 0))


def gull(span, foot, half_body, exit_z, t, width):
    """Out of the body, down, foot on the board. Inside of a bend the radius is about the thickness of the metal, as on real leads; close to the body only as much as there is room, so that the lead comes out straight."""
    tip, heel = span / 2, span / 2 - foot
    knee = min(max(half_body + .9 * t, heel - .14 * exit_z), tip - .1)
    heel = min(max(heel, knee + .02), tip - .05)
    return strip([(half_body - .1, exit_z), (knee, exit_z), (heel, t / 2), (tip, t / 2)], t, width, [max(1.2 * t, min(BEND * t, (knee - half_body) / .87)), BEND * t])


def straight(tip, foot, half_body, t, width):
    """a flat lead out of the bottom of the body; what is longer than the way to the body goes on under it"""
    lead = box(half_body - .1, -width / 2, 0, tip, width / 2, t)
    return lead + box(tip - foot, -width / 2, 0, half_body, width / 2, .03) if tip - foot < half_body - .005 else lead


def inward(span, foot, half_body, exit_z, t, width, curl=False):
    """Bent under the body: flat (SMA, tantalum, L leads), or rolled up like a J. Without room beside the body it comes out of the bottom."""
    x, z = span / 2 - t / 2, t / 2
    # The bottom of a drafted case is narrower than its mould seam. Anchor
    # short leads at the seam too, or the bend can hang clear of the case.
    start = [(half_body - max(.1, t), exit_z), (x, exit_z)] if x > half_body else [(x, exit_z)]
    bends = [1.2 * t] * (len(start) - 1)
    if not curl:
        return strip([*start, (x, z), (span / 2 - foot, z)], t, width, [*bends, min(BEND * t, max(1.2 * t, .6 * foot))])
    r = max(.6 * t, min(foot / 2 - t / 2, .8 * (start[-1][1] - z)))
    end = min(x - 2 * r, span / 2 - foot + t / 2)            # a contact that is longer than the curl is flat in between
    return strip([*start, (x, z), (end, z), (end, z + 1.25 * r)], t, width, [*bends, r, r])


def castellation(l, b, h, groove=True, top=True):
    """Metal on a wall at x = 0 of a ceramic body that lies at x < 0: under it l long, up the wall, b wide. Returns it and what is missing in the body."""
    r = min(.32 * b, .45 * l, .4) if groove else 0
    metal = box(-l, -b / 2, 0, 0, b / 2, SKIN)
    if top:
        metal += box(-.6 * l, -b / 2, h - SKIN, 0, b / 2, h)
    if not groove:
        return metal + box(-SKIN, -b / 2, 0, 0, b / 2, h), None
    metal += rod(0, 0, 0, r, h) & box(-r, -r, 0, 0, r, h)
    return metal - rod(0, 0, -.1, r - SKIN, h + .2), rod(0, 0, -.1, r - .001, h + .2)


def carve(body, cutter, places):
    return body - [Pos(x, y) * Rot(0, 0, a) * cutter for x, y, a in places] if cutter else body


# ------------------------------------------------------------------ marks and places
def dot(v, top, z, colour='marking'):
    """The mark of pin 1, for the packages that have one in reality: SO, QFP, PLCC, QFN, SON, BGA, LGA, SOT with six leads or more, oscillators. The others are known by their shape (SOT23, SOT89, SOT223, DPAK) or
    carry a band. It looks the same everywhere: printed on the flat top (x0, y0, x1, y1), as far from one edge as from the other, in the corner where pad 1 is. Where pad 1 is in the middle of a row, so is
    the dot. On metal it is black."""
    if not v.get('first'):
        return []
    (x0, y0, x1, y1), (px, py) = top, v['first']
    r = max(.07, min(.4, .05 * min(x1 - x0, y1 - y0)))
    middle, up = abs(px) < .1 * (x1 - x0), py > -1e-6
    x = (x0 + x1) / 2 if middle else x0 + 2.6 * r if px < 0 else x1 - 2.6 * r
    return [Piece('pin 1', rod(x, y1 - 2.6 * r if up else y0 + 2.6 * r, z - .01, r, .013), colour)]


def on(shape, z):
    """the flat part of the upper side at height z, as dot() wants it"""
    face = max((f for f in shape.faces() if f.geom_type == GeomType.PLANE and abs(f.center().Z - z) < 1e-4 and abs(f.normal_at().Z) > .99), key=lambda f: f.area)
    b = face.bounding_box()
    return b.min.X, b.min.Y, b.max.X, b.max.Y


def band(long, wide, h, colour='marking'):
    """the stripe of the cathode, or of plus"""
    return Piece('band', box(-.38 * long, -.44 * wide, h - .01, -.26 * long, .44 * wide, h + .003), colour)


def dual(n, pitch, x=0.0):
    """places of the leads of two rows: 1 at the top left, then around"""
    half = n // 2
    return [(-x, ((half - 1) / 2 - k) * pitch, 180) for k in range(half)] + [(x, (k - (half - 1) / 2) * pitch, 0) for k in range(half)]


def sot_places(n, p):
    rows = {3: ((p, -p), (0,)), 5: ((p, 0, -p), (-p, p)), 6: ((p, 0, -p), (-p, 0, p))}.get(n)
    return [(0, y, 180) for y in rows[0]] + [(0, y, 0) for y in rows[1]] if rows else dual(n, p)


def sides(v):
    """the positions along the left and right side, and along the top and bottom"""
    rows, cols, p = int(v.get('rowCount') or v.get('leadCount', 0) / 2), int(v.get('columnCount') or 0), v['pitch']
    return [((rows - 1) / 2 - k) * p for k in range(rows)], [((cols - 1) / 2 - k) * p for k in range(cols)]


def four(v, side, end, name='lead', colour='matte metal'):
    ys, xs = sides(v)
    return [Piece(name, side, colour, [(0, y, a) for a in (180, 0) for y in ys]), *([Piece(name, end, colour, [(x, 0, a) for a in (90, 270) for x in xs])] if xs else [])]


def tab(v, z0, z1):
    """the exposed pad, its corner at pin 1 cut"""
    if not v.get('tabWidth'):
        return []
    a, b = v['tabWidth'] / 2, v['tabLength'] / 2
    c = min(.3, .25 * min(a, b))
    return [Piece('exposed pad', plate([(-a, -b), (a, -b), (a, b), (-a + c, b), (-a, b - c)], z0, z1 - z0), 'matte metal')]


def dotted(v, body):
    return [Piece('body', body, 'chip'), *dot(v, on(body, v['height']), v['height'])]


# ------------------------------------------------------------------ leads that come out of plastic
def leaded(v, places, flat=False, bevel=0.0, mark=True):
    w, d, h = v['bodyWidth'], v['bodyLength'], v['height']
    t = .22 if h > 1.5 and v['leadWidth'] > .3 else .15 if h > .7 else .11
    low = .02 if flat else min(v.get('standoff') or .1, h * .1)
    if flat:
        one, body = straight(v['leadSpan'] / 2, v['leadLength'], w / 2, t, v['leadWidth']), molded(w, d, low, h, mid=min(.4, t / h))
    else:
        one, body = gull(v['leadSpan'], v['leadLength'], w / 2, low + (h - low) / 2, t, v['leadWidth']), molded(w, d, low, h, bevel=bevel)
    return [*(dotted(v, body) if mark else [Piece('body', body, 'chip')]), Piece('lead', one, 'matte metal', places), *tab(v, 0, low + .05)]


def sop(v):
    return leaded(v, dual(int(v['leadCount']), v['pitch']))


def soic(v):
    """JEDEC MS-012: the upper edge along pin 1 is slanted, 0.25 to 0.5 mm"""
    return leaded(v, dual(int(v['leadCount']), v['pitch']), bevel=min(.38, .2 * v['height'], .1 * v['bodyWidth']))


def sopfl(v):
    return leaded(v, dual(int(v['leadCount']), v['pitch']), flat=True)


def sot(v):
    return leaded(v, sot_places(int(v['leadCount']), v['pitch']), mark=int(v['leadCount']) > 5)


def sotfl(v):
    return leaded(v, sot_places(int(v['leadCount']), v['pitch']), flat=True, mark=int(v['leadCount']) > 5)


def sot223(v):
    """small leads on the left, a wide one on the right"""
    w, d, h, p, t, n = v['bodyWidth'], v['bodyLength'], v['height'], v['pitch'], .28, int(v.get('leadCount', 4)) - 1
    low = min(v.get('standoff') or .06, .1)
    one, wide = (gull(v['leadSpan'], v['leadLength'], w / 2, low + (h - low) / 2, t, b) for b in (v['leadWidth'], v.get('leadWidth2') or v['tabWidth']))
    places = [(0, ((n - 1) / 2 - k) * p, 180) for k in range(n)]
    return [Piece('body', molded(w, d, low, h), 'chip'), Piece('lead', one, 'matte metal', places), Piece('tab', wide, 'matte metal')]


def sot143(v):
    """three small leads and a wide one, its outer side in line with the lead across"""
    w, d, h, y, t, low = v['bodyWidth'], v['bodyLength'], v['height'], v['pitch'] / 2, .12, min(v.get('standoff') or .1, v['height'] * .1)
    one, wide = (gull(v['leadSpan'], v['leadLength'], w / 2, low + (h - low) / 2, t, v[b]) for b in ('leadWidth', 'leadWidth2'))
    inward_by, turned = (v['leadWidth2'] - v['leadWidth']) / 2, v.get('variant') == 'reversed'
    small, big = [(0, y if turned else -y, 180), (0, -y, 0), (0, y, 0)], [(0, -y + inward_by if turned else y - inward_by, 180)]
    return [Piece('body', molded(w, d, low, h), 'chip'), Piece('lead', one, 'matte metal', small), Piece('wide lead', wide, 'matte metal', big)]


def sot89(v):
    """flat leads; the middle one is one piece with the tab on the right"""
    w, d, h, p, s, t = v['bodyWidth'], v['bodyLength'], v['height'], v['pitch'], v['leadSpan'] / 2, .4 if v['height'] > 1.2 else .2
    one = straight(s, v['leadLength'], w / 2, t, v['leadWidth'])
    middle = box(-s, -v['leadWidth2'] / 2, 0, s - v['tabLength'] + .1, v['leadWidth2'] / 2, t) + box(s - v['tabLength'], -v['tabWidth'] / 2, 0, s, v['tabWidth'] / 2, t)
    outer = [(0, p, 180), (0, -p, 180)] + ([(0, -p, 0), (0, p, 0)] if int(v.get('leadCount', 3)) == 5 else [])
    return [Piece('body', molded(w, d, .02, h, mid=min(.4, t / h)), 'chip'), Piece('lead', one, 'matte metal', outer), Piece('tab', middle, 'matte metal')]


def pak(v):
    """DPAK, D2PAK: leads to the left, the tab to the right under the body"""
    w, d, h, s, b = v['bodyWidth'], v['bodyLength'], v['height'], v['leadSpan'], v['leadWidth']
    t, right = .5 if h < 3 else 1.27, s / 2
    x1 = right - (v.get('tabLedge') or 1.0)
    x0, zm = x1 - d, h * .4
    heel = min(-right + v['leadLength'], x0 - .1)
    one = strip([(x0 + .2, zm), (max(heel + .1, x0 - .9 * t), zm), (heel, t / 2), (-right, t / 2)], t, b, [1.1 * t, 1.4 * t])
    tw, c = v.get('tabWidth') or w * .8, .12 * w
    left = right - (v.get('tabLength') or d * .85)
    metal = plate([(left, -tw / 2), (right - c, -tw / 2), (right, -tw / 2 + c), (right, tw / 2 - c), (right - c, tw / 2), (left, tw / 2)], 0, t)
    n = int(v.get('leadCount') or len(v.get('rows') or [0, 0]))
    rows = v.get('rows') or [((n - 1) / 2 - k) * v['pitch'] for k in range(n)]
    places, stub = [(0, y, 0) for y in rows], x0 - .12 * d
    # where the leads were held together until they were cut apart they are wider
    held = box(max(x0 - .16 * d, heel + 1.5 * t), -.72 * b, zm - t / 2, x0 + .2, .72 * b, zm + t / 2)
    pieces = [Piece('lead', one, 'matte metal', places), Piece('shoulder', held, 'matte metal', places)]
    if len(rows) == 2:
        pieces.append(Piece('cut lead', box(stub, -.72 * b, zm - t / 2, x0 + .2, .72 * b, zm + t / 2), 'matte metal'))
    return [Piece('body', molded(d, w, .02, h, x=(x0 + x1) / 2, mid=.55), 'chip'), Piece('tab', metal, 'matte metal'), *pieces]


def rolled(v, curl):
    """SO with leads bent inwards: J or L"""
    w, d, h = v['bodyWidth'], v['bodyLength'], v['height']
    t = .15 if h < 1.5 else .2
    low = min(.6, h * .2)
    one = inward(v['leadSpan'], v['leadLength'], w / 2, low + (h - low) / 2, t, v['leadWidth'], curl)
    return [*dotted(v, molded(w, d, low, h)), Piece('lead', one, 'matte metal', dual(int(v['leadCount']), v['pitch']))]


def soj(v):
    return rolled(v, True)


def sol(v):
    return rolled(v, False)


def qfp(v):
    w, d, h = v['bodyWidth'], v['bodyLength'], v['height']
    t, low = .13, min(v.get('standoff') or .1, .15)
    side, end = (gull(span, v['leadLength'], half, low + (h - low) / 2, t, v['leadWidth']) for span, half in ((v['rowSpan'], w / 2), (v['columnSpan'], d / 2)))
    return [*dotted(v, molded(w, d, low, h)), *four(v, side, end), *tab(v, 0, low + .05)]


def plcc(v):
    """J leads on four sides; pin 1 is in the middle of the top side, the corner to its left is cut"""
    w, d, h, t = v['bodyWidth'], v['bodyLength'], v['height'], .25
    low = min(.6, .15 * h)
    side, end = (inward(span, v['leadLength'], half, low + (h - low) / 2, t, v['leadWidth'], True) for span, half in ((v['rowSpan'], w / 2), (v['columnSpan'], d / 2)))
    return [*dotted(v, molded(w, d, low, h, cut=.1 * min(w, d))), *four(v, side, end)]


# ------------------------------------------------------------------ ceramic with leads
def ceramic(v, leads, low):
    """Two layers of ceramic, on top a gold ring with the lid soldered on, and a gold corner at pin 1. """
    w, d, h = v['bodyWidth'], v['bodyLength'], v['height']
    lid, r = min(.25, .15 * h), max(.12, min(.5, .07 * min(w, d)))
    top, x, y, c = h - lid, -w / 2 + .25 * r, d / 2 - .25 * r, .08 * min(w, d)
    flat = lambda a, b, z, thick, name: Piece(name, Pos(0, 0, z) * extrude(RectangleRounded(a, b, c), thick), 'gold')
    return [Piece('body', box(-w / 2, -d / 2, low, w / 2, d / 2, top, EDGE), 'dark ceramic'), flat(.78 * w, .86 * d, top - .01, .02, 'seal ring'), flat(.72 * w, .8 * d, top, lid, 'lid'),
            Piece('gold corner', plate([(x, y), (x, y - 1.6 * r), (x + 1.6 * r, y)], top - .01, .02), 'gold'), *leads]


def cfp(v):
    low = min(v.get('standoff') or .1, .2 * v['height'])
    one = gull(v['leadSpan'], v['leadLength'], v['bodyWidth'] / 2, low + .4 * (v['height'] - low), .13, v['leadWidth'])
    return ceramic(v, [Piece('lead', one, 'gold', dual(int(v['leadCount']), v['pitch']))], low)


def cqfp(v):
    low = min(v.get('standoff') or .1, .2 * v['height'])
    side, end = (gull(span, v['leadLength'], half, low + .4 * (v['height'] - low), .13, v['leadWidth']) for span, half in ((v['rowSpan'], v['bodyWidth'] / 2), (v['columnSpan'], v['bodyLength'] / 2)))
    return ceramic(v, four(v, side, end, colour='gold'), low)


def boxed_oscillator(v, curl):
    """a metal can on a plastic frame, its leads bent under it"""
    w, d, h, t = v['bodyWidth'], v['bodyLength'], v['height'], .25
    low = min(.8, .2 * h)
    base = low + .2 * (h - low)
    one = inward(v['leadSpan'], v['leadLength'], w / 2, low + .1 * (h - low), t, v['leadWidth'], curl)
    can = Pos(0, 0, base) * extrude(RectangleRounded(.96 * w, .97 * d, .12 * w), h - base)
    can = rounded(can, can.edges().filter_by(lambda e: e.center().Z > h - 1e-4), .3)
    rim = Pos(0, 0, base) * extrude(RectangleRounded(w, d, .13 * w), min(.2, .1 * (h - base)))              # the edge it is welded at
    return [Piece('base', box(-w / 2, -d / 2, low, w / 2, d / 2, base, .05), 'black plastic'), Piece('can', can + rim, 'steel'), *dot(v, on(can, h), h, 'matte black'), Piece('lead', one, 'matte metal', dual(int(v['leadCount']), v['pitch']))]


def oscj(v):
    return boxed_oscillator(v, True)


def oscl(v):
    return boxed_oscillator(v, False)


# ------------------------------------------------------------------ contacts under the body
def contact(l, b, t, back):
    """a contact of a sawn package, round inside, 0 is the edge of the body"""
    x, r = .005 if not back else -back, min(b / 2, l / 2) * .98
    made = box(-back - l + r, -b / 2, 0, x, b / 2, t) + rod(-back - l + r, 0, 0, r, t) if b / 2 <= l / 2 else box(-back - l, -b / 2, 0, x, b / 2, t)
    return made


def qfn(v):
    """also SON: contacts under the edge of a sawn body"""
    w, d, h, l, b, back = v['bodyWidth'], v['bodyLength'], v['height'], v['leadLength'], v['leadWidth'], v.get('pullBack') or 0
    t = min(.2, h / 3)
    side, end = (Pos(size / 2, 0, 0) * contact(l, b, t, back) for size in (w, d))
    body = box(-w / 2, -d / 2, .02, w / 2, d / 2, h)
    body = rounded(body, body.edges().filter_by(lambda e: e.center().Z > .1), EDGE)
    return [*dotted(v, body), *four(v, side, end, 'contact'), *tab(v, 0, t)]


def on_board(v, z, contacts):
    """A chip on a small circuit board, z above the board that it is soldered to. Small ones are cast together and sawn apart, plastic and board end in one wall; on large ones the plastic is a flat hill."""
    w, d, h = v['bodyWidth'], v['bodyLength'], v['height']
    thick, large = max(.1, min(.36, .3 * (h - z))), min(v['bodyWidth'], v['bodyLength']) >= 15
    mask, top = min(.025, .2 * thick), z + thick
    side = lambda z0, z1: box(-w / 2, -d / 2, z0, w / 2, d / 2, z1)
    out = [Piece('laminate', side(z + mask, top - mask), 'laminate'), Piece('carrier', side(z, z + mask), 'chip carrier'), Piece('carrier', side(top - mask, top), 'chip carrier')]
    if large:
        a, b, x, y = .88 * w, .88 * d, -w / 2 + .012 * w, d / 2 - .012 * d
        body = loft([Pos(0, 0, height) * RectangleRounded(a - 2 * less, b - 2 * less, .5) for height, less in ((top, 0), (h, .5 * (h - top)))], ruled=True)
        body = rounded(body, body.edges().filter_by(lambda e: e.center().Z > h - 1e-4), .08)
        return [*out, *dotted(v, body), Piece('gold corner', plate([(x, y), (x, y - .045 * d), (x + .045 * d, y)], top - .01, .02), 'gold'), contacts]
    body = box(-w / 2, -d / 2, top, w / 2, d / 2, h)
    body = rounded(body, body.edges().filter_by(lambda e: e.center().Z > h - 1e-4), EDGE)
    return [*out, *dotted(v, body), contacts]


def bga(v):
    b = v['leadDiameter']
    return on_board(v, .8 * b, Piece('ball', Pos(0, 0, b / 2) * Sphere(b / 2), 'solder', v['places']))


def lga(v):
    a, b = v['leadLength'], v['leadWidth']
    one = Pos(0, 0, 0) * extrude(Circle(a / 2) if v.get('shape') == 'round' else Rectangle(a, b), .04)
    return on_board(v, .03, Piece('contact', one, 'gold', v['places']))


def cga(v):
    """columns of solder under a ceramic body"""
    w, d, h, r = v['bodyWidth'], v['bodyLength'], v['height'], v['leadDiameter'] / 2
    z = min(2.2, .45 * h)
    lid = min(.4, .2 * (h - z))
    top, x, y, c = h - lid, -.485 * w, .485 * d, .05 * min(w, d)
    flat = lambda a, z0, thick, name, colour, edge=0: Piece(name, rounded(s := Pos(0, 0, z0) * extrude(RectangleRounded(a * w, a * d, c), thick), s.edges().filter_by(lambda e: e.center().Z > z0 + thick - 1e-4), edge), colour)
    foot = Solid.make_cone(1.15 * r, r, .35 * r)                # solder that has crept up the column, not wider than the pad
    column = rod(0, 0, 0, r, z + .02) + foot + Pos(0, 0, z) * Rot(180, 0, 0) * foot
    return [Piece('body', box(-w / 2, -d / 2, z, w / 2, d / 2, top, EDGE), 'dark ceramic'), flat(.8, top - .01, .02, 'seal ring', 'gold'), flat(.76, top, lid, 'lid', 'steel', .08),
            Piece('gold corner', plate([(x, y), (x, y - .06 * d), (x + .06 * d, y)], top - .01, .02), 'gold'), Piece('column', column, 'solder', v['places'])]


def dfn(v):
    """Two to four bottom terminals. Ceramic elements sit on thin electrodes,
    while the lead frame of a plastic package is set into the case."""
    l, w, h, e, b, what = v['bodyLength'], v['bodyWidth'], v['height'], v['leadLength'], v['leadWidth'], v.get('componentType', 'inductor')
    top = h * .8 if what == 'crystal' else h
    ceramic = what == 'capacitor'
    plastic = what in ('diode', 'diode_non_polarized', 'transistor', 'capacitor_polarized')
    thickness = min(.055, .08 * h) if ceramic else min(.1, .22 * h)
    base = thickness if ceramic else min(.02, thickness / 2)
    edge = min(l, w, top - base)
    radius = EDGE
    if ceramic:
        radius = min(.12, .12 * edge)
    elif plastic or what.startswith('inductor'):
        radius = min(.055, .06 * edge)
    shell = box(-l / 2, -w / 2, base, l / 2, w / 2, top, radius)
    colour = {'crystal': 'white ceramic', 'inductor': 'ferrite', 'inductor_precision': 'ferrite', 'led': 'white plastic', 'capacitor': 'ceramic', 'resistor': 'white ceramic', 'fuse': 'white ceramic'}.get(what, 'chip')
    more = []
    if what == 'crystal':
        more = [Piece('seal ring', box(-l * .47, -w * .46, top - .01, l * .47, w * .46, top + .01), 'gold'), Piece('lid', box(-l * .45, -w * .43, top, l * .45, w * .43, h, .03), 'steel')]
    if what == 'led':                               # a white cup, filled
        deep = min(.3, .3 * h)
        cup = loft([Pos(0, 0, z) * RectangleRounded(k * l, k * w, .15 * w) for z, k in ((h - deep, .62), (h + .001, .74))], ruled=True)
        cut = .1 * w                                # the corner at the cathode is missing
        shell, more = shell - cup - Pos(-l / 2, w / 2, 0) * Rot(0, 0, 45) * Box(2 ** .5 * cut, 2 ** .5 * cut, 3 * h), [Piece('filling', loft([Pos(0, 0, z) * RectangleRounded(k * l, k * w, .15 * w) for z, k in ((h - deep, .62), (h - .02, .73))], ruled=True), 'phosphor')]
    places = v.get('places') or []
    if len(places) <= 2:
        if what in ('diode', 'capacitor_polarized'):
            more.append(top_band(shell, h))
        # Keep the contact centre on the specified pitch, respecting pullback.
        x = (l - e) / 2 - (v.get('pullBack') or 0)
        if v.get('pitch1'):
            x = min(x, v['pitch1'] / 2)
        places = [(-x, 0, 0), (x, 0, 0)]
    elif plastic:
        more.extend(dot(v, on(shell, h), h))

    terminals = []
    if len(places) == 3 and v.get('largePadWidth'):
        *places, big = places
        terminals.append(('large contact', v['largePadLength'], v['largePadWidth'], [big]))
    terminals.append(('contact', e, b, places))
    for name, length, width, at in terminals:
        r = min(.075, .12 * min(length, width))
        metal = extrude(RectangleRounded(length, width, r), thickness)
        if ceramic:
            metal = rounded(metal, metal.edges().filter_by(Plane.XY), thickness * .25)
        else:
            # Cut pockets so that even flush terminals have a visible metal
            # flank, without coincident side faces or an oversized outline.
            shell = carve(shell, metal, at)
        more.append(Piece(name, metal, 'matte metal', at))
    return [Piece('body', shell, colour), *more]


# ------------------------------------------------------------------ metal on the walls
def lcc(v):
    """ceramic with a groove at every contact"""
    w, d, h, lid = v['bodyWidth'], v['bodyLength'], v['height'], min(.3, .2 * v['height'])
    top = h - lid
    metal, groove = castellation(v['leadLength'], v['leadWidth'], top)
    side, end = Pos(w / 2, 0, 0) * metal, Pos(d / 2, 0, 0) * metal
    ys, xs = sides(v)
    body = carve(box(-w / 2, -d / 2, SKIN / 2, w / 2, d / 2, top - SKIN / 2), groove, [(x, y, 0) for x in (-w / 2, w / 2) for y in ys] + [(x, y, 0) for y in (-d / 2, d / 2) for x in xs])
    reach = .62 * v['leadLength'] + .1
    return [Piece('body', body, 'dark ceramic'), Piece('lid', box(-w / 2 + reach, -d / 2 + reach, top - SKIN, w / 2 - reach, d / 2 - reach, h, .06), 'gold'), *four(v, side, end, 'contact', 'gold')]


def chip_array(v):
    """resistors, capacitors or inductors in one row: concave (CAV) with grooves, flat (CAF), or convex (CAX) with metal that stands out"""
    w, d, h, what, n = v['bodyWidth'], v['bodyLength'], v['height'], v.get('componentType', 'RESCAV'), int(v['leadCount'])
    places = dual(n, v['pitch'], w / 2)
    outer = [p for p in places if abs(p[1]) > (n / 2 - 1) / 2 * v['pitch'] - 1e-6] if what.endswith('XS') and v.get('leadWidth1') else []
    body, pieces = box(-w / 2 + SKIN, -d / 2, SKIN, w / 2 - SKIN, d / 2, h - SKIN), []
    for some, b in ((outer, v.get('leadWidth1')), ([p for p in places if p not in outer], v['leadWidth'])):
        if some:
            metal, groove = castellation(v['leadLength'], b, h, groove=what.endswith('CAV'))
            body = carve(body, groove, some)
            pieces.append(Piece('contact', metal, 'matte metal', some))
    core = Piece('body', body, {'CAP': 'ceramic', 'IND': 'ferrite'}.get(what[:3], 'white ceramic'))
    glass = [Piece('glass', box(-w / 2 + .7 * v['leadLength'], -d / 2 + .05, h - SKIN - .01, w / 2 - .7 * v['leadLength'], d / 2 - .05, h - .003, .015), 'matte black')] if what[:3] == 'RES' else []
    return [core, *glass, *pieces]


def lidded(v, metal, groove, places, w, d):
    """a ceramic case with a metal lid, as crystals and oscillators have"""
    h = v['height']
    top = h * .75
    body = carve(box(-w / 2, -d / 2, SKIN / 2, w / 2, d / 2, top), groove, places)
    inner = min(w, d)
    lid = Pos(0, 0, top) * extrude(RectangleRounded(w - .14 * inner, d - .14 * inner, .1 * inner), h - top)
    lid = rounded(lid, lid.edges().filter_by(lambda e: e.center().Z > h - 1e-4), .04)
    ring = Pos(0, 0, top - .01) * extrude(RectangleRounded(w - .08 * inner, d - .08 * inner, .12 * inner), .02)                # the lid is welded onto it
    return [Piece('case', body, 'white ceramic'), Piece('seal ring', carve(ring, groove, places), 'gold'), Piece('lid', lid, 'steel'), *metal, *dot(v, on(lid, h), h, 'matte black')]


def oscillator(v):
    """Four contacts in the corners, each with a quarter of a groove. They are as big as the gaps between them leave. It lies along x, 1 at the bottom left."""
    w, d, h = v['bodyLength'], v['bodyWidth'], v['height']
    lx, ly = (w - v['padSeparationLength']) / 2, (d - v['padSeparationWidth']) / 2
    r, top = .45 * min(lx, ly), h * .75
    corner = rod(0, 0, -.1, r, top + .2)
    metal = []
    for sx in (-1, 1):                      # drawn at the corner itself: a quarter does not fit into another corner by turning when lx and ly differ
        for sy in (-1, 1):
            x, y = sx * w / 2, sy * d / 2
            foot = box(x - sx * lx, y - sy * ly, 0, x, y, SKIN) + (rod(x, y, 0, r + .001, top * .6) & box(x - sx * r, y - sy * r, 0, x, y, top * .6))
            metal.append(Piece('contact', foot - Pos(x, y) * rod(0, 0, -.1, r - SKIN, top + .2), 'gold'))
    return lidded(v, metal, corner, [(x, y, 0) for x in (-w / 2, w / 2) for y in (-d / 2, d / 2)], w, d)


def oscillator_side(v):
    w, d = v['bodyWidth'], v['bodyLength']
    places = dual(int(v['leadCount']), v['pitch'], w / 2)
    metal, groove = castellation(v['leadLength'], v['leadWidth'], v['height'] * .5, groove=v.get('variant') != 'side-flat', top=False)
    body = [Piece('contact', metal, 'gold', places)]
    return lidded(v, body, groove, places, w, d)


def side_concave(v):
    """a small board with a groove in the wall at each end, or two; the part itself under plastic"""
    l, w, h, what, n = v['bodyLength'], v['bodyWidth'], v['height'], v.get('componentType', 'DIOSC')[:3], int(v.get('leadCount', 2))
    if what == 'XTA':
        base, colour, over = .75 * h, 'white ceramic', None
    else:
        base, colour, over = .35 * h, 'white ceramic' if what in ('LED', 'RES', 'FUS') else 'chip carrier', {'LED': 'clear resin', 'CAP': 'ceramic', 'IND': 'ferrite', 'RES': 'matte black', 'FUS': 'white ceramic'}.get(what, 'chip')
    places = [(-l / 2, 0, 180), (l / 2, 0, 0)] if n == 2 else dual(n, v['pitch'], l / 2)
    metal, groove = castellation(v['leadLength'], v['leadWidth'], base)
    out = [Piece('base', carve(box(-l / 2, -w / 2, SKIN / 2, l / 2, w / 2, base - SKIN / 2), groove, places), colour), Piece('contact', metal, 'gold', places)]
    if not over:
        return [*out, Piece('lid', box(-l / 2 + .65 * v['leadLength'], -.45 * w, base - SKIN, l / 2 - .65 * v['leadLength'], .45 * w, h, .05), 'steel')]
    long = l - 1.3 * v['leadLength']
    top = [Piece('lens' if what == 'LED' else 'body', box(-long / 2, -w / 2, base - SKIN / 2, long / 2, w / 2, h, .08 if what == 'LED' else .03), over)]
    if what == 'LED':
        r = min(.1 * w, .28 * v['leadLength'])
        top.append(Piece('cathode', rod(-l / 2 + .32 * v['leadLength'], v['first'][1] if n > 2 and v.get('first') else 0, base - .005, .5 * r, .015), 'green plastic'))
        top.append(Piece('die', box(-.12 * w, -.12 * w, base - .01, .12 * w, .12 * w, base + .1), 'phosphor'))
    return [*out, *top, *([band(long, w, h)] if what == 'DIO' and n == 2 else [])]


# ------------------------------------------------------------------ parts with two ends
def chip(v):
    """a block with metal caps"""
    l, w, h, e = v['bodyLength'], v['bodyWidth'], v['height'], v['leadLength']
    what, t = v.get('componentType', 'CAPC')[:3], min(.03, h * .06)
    r = .12 * min(w, h)
    cap = box(l / 2 - e, -w / 2, 0, l / 2, w / 2, h)
    cap = rounded(cap, cap.edges().filter_by(lambda c: c.center().X > l / 2 - e + 1e-4), r)
    if what == 'RES':                           # a ceramic plate, the resistor on top under dark glass that is thicker in the middle
        glass = box(-l / 2 + .85 * e, -w / 2 + 2 * t, h - 3 * t, l / 2 - .85 * e, w / 2 - 2 * t, h - .3 * t)
        core = [Piece('ceramic', box(-l / 2 + t, -w / 2 + t, t, l / 2 - t, w / 2 - t, h - 2 * t, .4 * t), 'white ceramic'), Piece('glass', rounded(glass, glass.edges().filter_by(lambda c: c.center().Z > h - t), 1.5 * t), 'matte black')]
        cap = box(l / 2 - e, -w / 2, 0, l / 2, w / 2, h, t) - box(l / 2 - e - .1, -w / 2 + t, t, l / 2 - t, w / 2 - t, h - t)
    elif what == 'LED':
        base = min(.3 * h, .3)
        cap = box(l / 2 - e, -w / 2, 0, l / 2, w / 2, base)
        lens = box(-.32 * l, -w / 2, base, .32 * l, w / 2, h)
        lens = rounded(lens, lens.edges().filter_by(lambda c: c.center().Z > h - 1e-4), .1 * h)
        core = [Piece('board', box(-l / 2 + e, -w / 2 + t, t, l / 2 - e, w / 2 - t, base), 'white plastic'), Piece('lens', lens, 'clear resin'), Piece('die', box(-.13 * w, -.13 * w, base - .005, .13 * w, .13 * w, base + .3 * (h - base)), 'phosphor'),
                Piece('cathode', rod(-.41 * l, 0, base - .005, .05 * l, .015), 'green plastic')]
        return [*core, Piece('end', cap, 'gold', BOTH)]
    else:
        core = [Piece('body', box(-l / 2 + e, -w / 2 + t, t, l / 2 - e, w / 2 - t, h - t, .5 * r), {'CAP': 'ceramic', 'BEA': 'ferrite', 'IND': 'ferrite', 'FUS': 'white ceramic', 'VAR': 'dark ceramic'}.get(what, 'chip'))]
        if what == 'DIO':
            core.append(band(l - 2 * e, w, h - t))
    return [*core, Piece('end', cap, 'matte metal', BOTH)]


def bent_two(v):
    """SMA, SMB, SMC, tantalum, molded inductors: leads bent under the body"""
    s, h, l, b = v['leadSpan'], v['height'], v['leadLength'], v['leadWidth']
    long, wide, t, low = max(v['bodyWidth'], v['bodyLength']), min(v['bodyWidth'], v['bodyLength']), .2 if h > 1.2 else .12, .05
    long, what = min(long, s - 2 * t), v.get('componentType', 'diode')
    colour = {'capacitor_polarized': 'yellow plastic', 'inductor': 'ferrite', 'inductor_precision': 'ferrite', 'resistor': 'matte black', 'led': 'white plastic'}.get(what, 'chip')
    lead = inward(s, l, long / 2, low + (h - low) / 2, t, b)
    body = molded(long, wide, low, h)
    stripe = [top_band(body, h, 'matte black' if colour in ('yellow plastic', 'white plastic') else 'marking')] if what in ('diode', 'capacitor_polarized', 'led') else []
    return [Piece('body', body, colour), Piece('lead', lead, 'matte metal', BOTH), *stripe]


def top_band(body, height, colour='marking'):
    # Keep the ink on the flat face, inside the draft and rounded shoulders.
    x0, y0, x1, y1 = on(body, height)
    return band(x1 - x0, y1 - y0, height, colour)


def sod(v):
    """SOD-123, SOD-323: two gull wings"""
    long, wide, h, t = max(v['bodyWidth'], v['bodyLength']), min(v['bodyWidth'], v['bodyLength']), v['height'], .12
    low = min(.06, .1 * h)
    long = min(long, v['leadSpan'] - 2 * v['leadLength'])
    body = molded(long, wide, low, h)
    return [Piece('body', body, 'chip'), Piece('lead', gull(v['leadSpan'], v['leadLength'], long / 2, low + (h - low) / 2, t, v['leadWidth']), 'matte metal', BOTH), top_band(body, h)]


def sodfl(v):
    """SOD-123F: flat leads straight out at the bottom"""
    s, h, b, t = v['leadSpan'], v['height'], v['leadWidth'], .15
    long, wide = min(max(v['bodyWidth'], v['bodyLength']), s - .2), min(v['bodyWidth'], v['bodyLength'])
    lead = straight(s / 2, v['leadLength'], long / 2, t, b)
    body = molded(long, wide, .025, h, mid=min(.4, t / h))
    return [Piece('body', body, 'chip'), Piece('lead', lead, 'matte metal', BOTH), top_band(body, h)]


def melf(v):
    """A cylinder that lies on the board, with metal caps. A diode is glass: in a picture one sees the two studs in it and the crystal between them."""
    l, r, e, diode = v['bodyLength'], v['bodyDiameter'] / 2, v['leadLength'], v.get('componentType', 'DIOMELF').startswith('DIO')
    lying = lambda x, radius, long: Pos(x, 0, r) * Rot(0, 90, 0) * Cylinder(radius, long)
    cap = lying(l / 2 - e / 2, r, e)
    cap = rounded(cap, cap.edges().filter_by(lambda c: c.geom_type == GeomType.CIRCLE and c.center().X > l / 2 - 1e-4), .22 * r)
    cap = rounded(cap, cap.edges().filter_by(lambda c: c.geom_type == GeomType.CIRCLE and c.center().X < l / 2 - e + 1e-4), .06 * r)
    body = lying(0, .93 * r, l - 1.4 * e)
    if not diode:
        return [Piece('body', body, 'lacquer'), Piece('end', cap, 'bright metal', BOTH)]
    gap, inner = .03 * l, l / 2 - .8 * e
    ring = lying(-.24 * l, .945 * r, .1 * l) - lying(-.24 * l, .925 * r, .2 * l)
    return [Piece('body', body, 'amber glass'), Piece('stud', lying((inner + gap) / 2, .5 * r, inner - gap), 'copper', BOTH), Piece('crystal', box(-gap, -.25 * r, .75 * r, gap, .25 * r, 1.25 * r), 'dark ceramic'), Piece('end', cap, 'bright metal', BOTH), Piece('band', ring, 'matte black')]


def crystal(v):
    """HC-49: a can with two round ends, welded onto its base, on a plastic plate with flat leads"""
    s, l, w, h, b = v['leadSpan'], v['bodyLength'], v['bodyWidth'], v['height'], v['leadWidth']
    t, base = .2, min(.8, .2 * h)
    can = Pos(0, 0, base) * extrude(SlotOverall(.95 * l, .78 * w), h - base)
    can = rounded(can, can.edges().filter_by(lambda e: e.center().Z > h - 1e-4), .5)
    rim = Pos(0, 0, base) * extrude(SlotOverall(l * .995, .9 * w), min(.35, .12 * h))
    rim = rounded(rim, rim.edges(), .08)
    lead = box(s / 2 - v['leadLength'], -b / 2, 0, s / 2, b / 2, t)
    return [Piece('base', box(-l / 2, -w / 2, .05, l / 2, w / 2, base, .06), 'black plastic'), Piece('can', smooth(can + rim), 'steel'), Piece('lead', lead, 'matte metal', BOTH)]


def turned(profile):
    """a body of revolution round z from points (r, z) and arcs ((r, z), through (r, z))"""
    edges, now = [], None
    for p in profile:
        end, way = p if isinstance(p[0], tuple) else (p, None)
        if now and hypot(now[0] - end[0], now[1] - end[1]) > 1e-6:
            where = [Vector(q[0], 0, q[1]) for q in (now, way, end) if q]
            edges.append(Edge.make_three_point_arc(*where) if way else Edge.make_line(*where))
        now = end
    return revolve(Face(Wire(edges)), Axis.Z)


def cae(v):
    """An aluminium can on a plastic base; the minus side is printed black, the cut corners are at plus. Pad 1 is plus, on the left. Cans from 8 mm on have a cross pressed into the top where they give way."""
    w, d, h, b, l = v['bodyWidth'], v['bodyLength'], v['height'], v['leadWidth'], v['leadLength']
    c, base, r, gap = v.get('chamfer') or min(w, d) / 4, min(.1 * w, .25 * h), (v.get('bodyDiameter') or .95 * min(w, d)) / 2, v['leadSpace'] / 2
    z0, q, k = .05 + base, .12 * r, 2 ** -.5
    neck, deep, round_ = z0 + .16 * (h - z0), .075 * r, min(.05 * h, .3 * r)          # the can is rolled in here to hold its rubber plug
    can = turned([(0, z0), (r - .3 * q, z0), ((r, z0 + .3 * q), (r - .3 * q * (1 - k), z0 + .3 * q * (1 - k))), (r, neck - round_), ((r, neck + round_), (r - deep, neck)), (r, h - q), ((r - q, h), (r - q * (1 - k), h - q * (1 - k))), (0, h), (0, z0)])
    if r >= 3.9:
        can -= [Pos(0, 0, h) * Rot(0, 0, a) * Rot(45, 0, 0) * Box(1.1 * r, .09, .09) for a in (90, 210, 330)]
    edge = [(r * .87 * cos(a * pi / 180), r * .87 * sin(a * pi / 180)) for a in range(-48, 49, 4)]
    foot = plate([(-d / 2 + c, -w / 2), (d / 2, -w / 2), (d / 2, w / 2), (-d / 2 + c, w / 2), (-d / 2, w / 2 - c), (-d / 2, -w / 2 + c)], .05, base)
    return [Piece('base', rounded(foot, foot.edges(), .08), 'black plastic'), Piece('can', smooth(can), 'aluminium'), Piece('lead', box(gap, -b / 2, 0, gap + l, b / 2, .15), 'matte metal', BOTH),
            Piece('minus', plate(edge, h - .01, .013), 'matte black')]


MAKERS = {'chip': chip, 'chip_array': chip_array, 'melf': melf, 'molded': bent_two, 'sod': sod, 'sodfl': sodfl, 'dfn': dfn, 'side_concave': side_concave, 'cae': cae, 'crystal': crystal,
          'oscillator': oscillator, 'oscillator_side': oscillator_side, 'oscj': oscj, 'oscl': oscl, 'sot23': sot, 'sotfl': sotfl, 'sot143': sot143, 'sot223': sot223, 'sot89': sot89,
          'soic': soic, 'sop': sop, 'sopfl': sopfl, 'soj': soj, 'sol': sol, 'cfp': cfp, 'son': qfn, 'pson': qfn, 'qfn': qfn, 'pqfn': qfn, 'qfp': qfp, 'cqfp': cqfp, 'plcc': plcc, 'lcc': lcc,
          'bga': bga, 'lga': lga, 'cga': cga, 'pak': pak}
