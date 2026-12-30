"""One drawing for every package: silkscreen, fabrication layer and courtyard.

The outline on the silkscreen goes round the whole body and stops before the pads. A grid of balls has no outline: four squares of bare copper stand
outside the corners of the body and touch them, as a machine and the eye see them better than ink. The mark of pin 1 is a dot beside pad 1 that never
touches the outline, a pad or the body. A builder places its pads and calls draw(); nothing in here knows what kind of package it is."""
from __future__ import annotations

from math import cos, hypot, pi, sin

from . import assembly, copper, courtyard, silkscreen

OUT = 0.1                       # from the body to the middle of the outline
MORE = 0.1                      # a side may go this much further out when that takes it clear of the pads
SHORTEST, CRUMB = 0.2, 0.6      # shortest piece of outline; between two leads of one side it has to be longer, or it is only a crumb
DOT, DOT_LINE = 0.2, 0.1        # radius of the dot and the line round it
DOT_TO_LINE = 0.12              # free space between the dot and the outline
MARK, IN_YARD = 0.4, 0.05       # side of a square at the corner of a grid, smaller where the courtyard is so narrow that it would reach out


def draw(pattern, yard: float, box: tuple, marked: bool = True, grid: bool = False, chamfer: float = 0.0, extra=None, can: bool = False) -> None:
    """box: the body (x0, y0, x1, y1). grid: all pads are under the body: squares at the corners instead of an outline, the courtyard is a plain rectangle.
    chamfer: cut corners on the left, as the base of a can has them. extra(pattern) adds lines to the fabrication layer.
    can: the body is round and stands on its leads (through hole)"""
    s, (x0, y0, x1, y1) = pattern.settings, box
    line, gap = s['lineWidth']['silkscreen'], s['clearance']['padToSilk']
    copper.mask(pattern)
    pads = [(p.x - p.width / 2, p.y - p.height / 2, p.x + p.width / 2, p.y + p.height / 2) for p in pattern.pads.values()]
    shape = {'bodyWidth': {'nom': x1 - x0}, 'bodyLength': {'nom': y1 - y0}, 'centre': ((x0 + x1) / 2, (y0 + y1) / 2)}
    one = pattern.pads.get('1') or pattern.pads.get('A1') or next(iter(pattern.pads.values()))

    silkscreen.preamble(pattern, shape)
    if can:
        r, lines = (x1 - x0) / 2 + OUT, []
        ring = [(r * cos(k * pi / 18), r * sin(k * pi / 18)) for k in range(37)]
        pattern.circle(0, 0, round(r, 3))
    else:
        lines, ring = [] if grid else outline(box, pads, gap + line / 2, chamfer), []
    if grid:
        half = round(min(MARK, yard - IN_YARD), 2) / 2
        for x, y in ((x0 - half, y0 - half), (x1 + half, y0 - half), (x1 + half, y1 + half), (x0 - half, y1 + half)):
            x, y = round(x, 3), round(y, 3)
            pattern.mark(x, y, 2 * half)
            pads.append((x - half, y - half, x + half, y + half))
    for a, b in lines:
        pattern.line(*(round(v, 3) for v in (*a, *b)))
    if marked:
        below = len(pads) == 4 and one.y > (y0 + y1) / 2         # pad 1 at the bottom left, as on oscillators: a dot above it would be between two pads
        x, y = dot(one, pads, lines + list(zip(ring, ring[1:])), box, gap, line, 'corner' if grid else 'end' if len(pads) == 2 or below else 'row')
        pattern.lineWidth(DOT_LINE).fill(True).circle(x, y, DOT).fill(False).lineWidth(line)

    assembly.preamble(pattern, shape).lineWidth(s['lineWidth']['assembly'])
    if chamfer:
        corners = _corners(box, chamfer)
        for a, b in zip(corners, corners[1:] + corners[:1]):
            pattern.line(*(round(v, 3) for v in (*a, *b)))
    elif can:
        pattern.circle(0, 0, (x1 - x0) / 2)
    else:
        pattern.rectangle(x0, y0, x1, y1)
    if marked:
        r = min(0.2, (x1 - x0) / 6, (y1 - y0) / 6)
        in_x, in_y = min(0.6, (x1 - x0) / 4), min(0.6, (y1 - y0) / 4)
        pattern.lineWidth(0.1).fill(True).circle(round(min(max(one.x, x0 + in_x), x1 - in_x), 3), round(min(max(one.y, y0 + in_y), y1 - in_y), 3), round(r, 3)).fill(False)
    if extra:
        extra(pattern.lineWidth(s['lineWidth']['assembly']))

    if can:
        courtyard.preamble(pattern, shape).circle(0, 0, round((x1 - x0) / 2 + yard, 3))
    elif grid:
        courtyard.preamble(pattern, shape).rectangle(x0 - yard, y0 - yard, x1 + yard, y1 + yard)
    else:
        courtyard.boundary_flex(pattern, shape, yard)


def _corners(box: tuple, chamfer: float = 0.0) -> list[tuple]:
    """clockwise from the top left"""
    x0, y0, x1, y1 = box
    if not chamfer:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(x0 + chamfer, y0), (x1, y0), (x1, y1), (x0 + chamfer, y1), (x0, y1 - chamfer), (x0, y0 + chamfer)]


def _inside(a: tuple, b: tuple, q: tuple) -> tuple[float, float] | None:
    """which part of the line a-b lies in the rectangle q, as two numbers from 0 to 1"""
    lo, hi = 0.0, 1.0
    for k in (0, 1):
        way = b[k] - a[k]
        if abs(way) < 1e-9:
            if not q[k] < a[k] < q[k + 2]:
                return None
            continue
        u, v = sorted(((q[k] - a[k]) / way, (q[k + 2] - a[k]) / way))
        lo, hi = max(lo, u), min(hi, v)
    return (lo, hi) if hi - lo > 1e-9 else None


def outline(box: tuple, pads: list[tuple], keep: float, chamfer: float = 0.0) -> list[tuple]:
    """The lines round the body, without the parts that come closer than keep to a pad."""
    walls = [(p[0] - keep, p[1] - keep, p[2] + keep, p[3] + keep) for p in pads]
    out = [-OUT, -OUT, OUT, OUT]
    for k in range(4):                      # a side that only just touches the pads steps back from them
        others = [box[i] + out[i] for i in range(4)]
        side = lambda v: ((v, others[1]), (v, others[3])) if k in (0, 2) else ((others[0], v), (others[2], v))
        for step in (0, 0.02, 0.04, 0.06, 0.08, MORE):
            v = others[k] + (step if k > 1 else -step)
            if not any(_inside(*side(v), q) for q in walls):
                out[k] = v - box[k]
                break
    far = tuple(box[k] + out[k] for k in range(4))
    points = _corners(far, chamfer + OUT * 0.6 if chamfer else 0.0)         # 0.6: the slanted side stays as far from the body as the others
    chains: list[list[tuple]] = []
    for a, b in zip(points, points[1:] + points[:1]):
        length, free = hypot(b[0] - a[0], b[1] - a[1]), [(0.0, 1.0)]
        for q in walls:
            cut = _inside(a, b, q)
            if cut:
                free = [r for u, v in free for r in ((u, min(v, cut[0])), (max(u, cut[1]), v)) if r[1] - r[0] > 1e-6]
        at = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        for u, v in free:
            piece, corner = (at(u), at(v)), u == 0.0 or v == 1.0
            if (v - u) * length < (0.05 if corner else SHORTEST if len(free) == 1 else CRUMB):
                continue
            if u == 0.0 and chains and hypot(chains[-1][-1][1][0] - a[0], chains[-1][-1][1][1] - a[1]) < 1e-9:
                chains[-1].append(piece)
            else:
                chains.append([piece])
    if len(chains) > 1 and hypot(chains[0][0][0][0] - chains[-1][-1][1][0], chains[0][0][0][1] - chains[-1][-1][1][1]) < 1e-9:
        chains[0] = chains.pop() + chains[0]
    whole = lambda chain: sum(hypot(b[0] - a[0], b[1] - a[1]) for a, b in chain)
    return [piece for chain in chains if whole(chain) >= SHORTEST for piece in chain]


def _far(x: float, y: float, a: tuple, b: tuple) -> float:
    """from a point to a line"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0)))
    return hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def dot(one, pads: list[tuple], lines: list[tuple], box: tuple, gap: float, line: float, where: str) -> tuple[float, float]:
    """The free place nearest to where the dot belongs: above pad 1 of a row, before the end of a part with two pads, at the corner of a grid. Never nearer to another pad than to pad 1: at the corner of a full QFN it stands left of pad 1, not above the last one."""
    r = DOT + DOT_LINE / 2
    left, top = one.x - one.width / 2, one.y - one.height / 2
    want = {'row': (one.x, top - gap - r), 'end': (left - gap - r, one.y), 'corner': (box[0] - gap - r, one.y)}[where]
    off = lambda x, y, q: hypot(max(q[0] - x, 0, x - q[2]), max(q[1] - y, 0, y - q[3]))
    reach = max(3.0, box[2] - box[0], box[3] - box[1])
    n = int(reach / 0.05)
    # to the left and upwards costs less than towards the other pads
    places = sorted((hypot(i, j) * (1.0 if i <= 0 and j <= 0 else 1.5), i, j) for i in range(-n, n // 3) for j in range(-n, n // 3))
    near = [p for p in pads if off(*want, p) < 2 * reach]
    mine = left, top, left + one.width, top + one.height
    others = [p for p in near if hypot(p[0] - mine[0], p[1] - mine[1]) > 1e-3]
    clear = lambda x, y: where != 'row' or all(off(x, y, mine) <= off(x, y, p) + 1e-6 for p in others)
    for _, i, j in places:
        x, y = want[0] + i * 0.05, want[1] + j * 0.05
        if off(x, y, box) >= r and clear(x, y) and all(off(x, y, p) >= gap + r - 1e-6 for p in near) and all(_far(x, y, *k) >= DOT_TO_LINE + line / 2 + r - 1e-6 for k in lines):
            return round(x, 3), round(y, 3)
    return round(box[0] - reach, 3), round(box[1] - reach, 3)
