"""The packages of IPC-7351 that the older builders do not cover, all made the same way: the leads of the part give the pads (calculator.py, goals.py),
drawing.py draws silkscreen, fabrication layer and courtyard, and naming.py gives the name.

Rows of leads point to the left and right, bodyWidth goes across them and bodyLength along them. Parts with two ends lie along x. Pin 1 is at the top left."""
from __future__ import annotations

from . import calculator as calc
from .drawing import draw

LAYERS = ['topCopper', 'topMask', 'topPaste']
nom = calc.middle


def row(pattern, h: dict, family: str, size, across: dict, length=None, width=None, plastic: float | None = None, tab: float = 0.0, pitch: bool = True) -> dict:
    """The pads of two rows that face each other: {width, height, distance, courtyard}. width goes away from the part.
    plastic: the body over the heels, for leads that come out of it above the board; tab: the thermal pad between the rows"""
    own = {**h, 'leadLength': length or h['leadLength'], 'leadWidth': width or h['leadWidth']}
    if not pitch:
        own.pop('pitch', None)
    params = calc._aim(pattern.__dict__, calc._params(pattern.__dict__, own), family, size)
    calc._span(params, across)
    pad = calc._pad(calc._limits(calc._ipc7351(params), pattern.__dict__, own, plastic, tab), pattern.__dict__)
    return {**pad, 'courtyard': params['courtyard']}


def put(pattern, number, x: float, y: float, w: float, h: float, shape: str = 'rectangle') -> None:
    """Two pads may have the same number (a lead and the tab that it runs into)."""
    kept = dict(pattern.pads)
    pattern.pad(number, {'type': 'smd', 'shape': shape, 'x': round(x, 4), 'y': round(y, 4), 'width': round(w, 4), 'height': round(h, 4), 'layer': LAYERS})
    if str(number) in kept:
        pattern.pads[f'{number}+'] = pattern.pads[str(number)]
        pattern.pads[str(number)] = kept[str(number)]


def dual(pattern, count: int, pitch: float, pad: dict, wide_ends: float | None = None) -> None:
    """1 at the top left, down, and up again on the right"""
    half = count // 2
    for k in range(count):
        left = k < half
        place = k if left else count - 1 - k
        put(pattern, k + 1, (-1 if left else 1) * pad['distance'] / 2, (place - (half - 1) / 2) * pitch, pad['width'], wide_ends if wide_ends and place in (0, half - 1) else pad['height'])


def around(pattern, rows: int, columns: int, pitch: float, side: dict, end: dict, centre: bool) -> None:
    """Four sides, counted against the clock. centre: pin 1 in the middle of the top side, as chip carriers have it, else at the top of the left side."""
    x, y = side['distance'] / 2, end['distance'] / 2
    at = lambda k, n: (k - (n - 1) / 2) * pitch
    places = [(-x, at(k, rows), side['width'], side['height']) for k in range(rows)] + [(at(k, columns), y, end['height'], end['width']) for k in range(columns)]
    places += [(x, -at(k, rows), side['width'], side['height']) for k in range(rows)] + [(-at(k, columns), -y, end['height'], end['width']) for k in range(columns)]
    first = 2 * rows + columns + (columns - 1) // 2 if centre else 0            # the top side runs from right to left
    for k in range(len(places)):
        put(pattern, k + 1, *places[(first + k) % len(places)])


def middle_box(h: dict, across: str = 'bodyWidth', along: str = 'bodyLength') -> tuple:
    w, l = nom(h[across]) / 2, nom(h[along]) / 2
    return -w, -l, w, l


# ------------------------------------------------------------------ two rows
TWO_ROWS = {'sopfl': 'flat', 'cfp': 'sop', 'sol': 'inward_l', 'oscl': 'inward_l', 'oscj': 'jlead'}             # the form of the leads, as goals.py has it


def two_rows(pattern, element, kind: str) -> None:
    h = element['housing']
    n = int(h['leadCount'])
    if n < 4 or n % 2:
        raise ValueError(f'{kind} has two equal rows: leadCount has to be even and at least 4, not {n}')
    pad = row(pattern, h, TWO_ROWS[kind], h['pitch'], h['leadSpan'], plastic=nom(h['bodyWidth']) if kind == 'cfp' else None)            # there the body lies over the heels
    dual(pattern, n, h['pitch'], pad)
    draw(pattern, pad['courtyard'], middle_box(h))


def side_contacts(pattern, element, short: str) -> None:
    """metal on the walls of the two long sides: chip arrays, ceramic oscillators"""
    h = element['housing']
    n = int(h['leadCount'])
    if n < 4 or n % 2:
        raise ValueError(f'{short} has two equal rows: leadCount has to be even and at least 4, not {n}')
    pad = row(pattern, h, 'side', h['pitch'], h['bodyWidth'])
    ends = None
    if short == 'RESCAXS' and nom(h.get('leadWidth1')):
        ends = row(pattern, h, 'side', h['pitch'], h['bodyWidth'], width=h['leadWidth1'])['height']
    dual(pattern, n, h['pitch'], pad, ends)
    draw(pattern, pad['courtyard'], middle_box(h), marked=short.startswith('OSC'))


# ------------------------------------------------------------------ four sides
def four_sides(pattern, element, kind: str) -> None:
    h = element['housing']
    rows, columns, pitch = int(h['rowCount']), int(h['columnCount']), h['pitch']
    centre = str(h.get('pinOne', 'center')) != 'corner'
    if kind == 'plcc':
        family, size, x, y = 'jlead', None, h['rowSpan'], h['columnSpan']
    else:
        family, size, x, y = 'side', pitch, h['bodyWidth'], h['bodyLength']
    side, end = row(pattern, h, family, size, x), row(pattern, h, family, size, y)
    calc._corners(side, end, h, pattern.settings['clearance']['padToPad'], pattern.__dict__)
    around(pattern, rows, columns, pitch, side, end, centre)
    draw(pattern, side['courtyard'], middle_box(h))


# ------------------------------------------------------------------ grids
def grid(pattern, element, kind: str) -> None:
    h = element['housing']
    rows, columns = int(h['rowCount']), int(h['columnCount'])
    h.setdefault('verticalPitch', h.get('pitch'))
    h.setdefault('horizontalPitch', h.get('pitch'))
    px, py = h['horizontalPitch'], h['verticalPitch']
    h.setdefault('pitch', px)
    pads = calc.grid_array(pattern.__dict__, h, kind)
    square = kind == 'lga' and str(h.get('shape', 'square')) != 'round'
    letters = element["gridLetters"]
    for r in range(rows):
        letter = letters[r + 1] if r + 1 in letters else letters[str(r + 1)]
        for c in range(columns):
            put(pattern, f'{letter}{c + 1}', (c - (columns - 1) / 2) * px, (r - (rows - 1) / 2) * py, pads['width'], pads['height'], 'rectangle' if square else 'circle')
    draw(pattern, pads['courtyard'], middle_box(h), grid=True)


# ------------------------------------------------------------------ transistors
def sot223(pattern, element) -> None:
    """leads on the left, one wide lead on the right that carries the heat"""
    h = element['housing']
    n, pitch = int(h['leadCount']), h['pitch']
    if not 4 <= n <= 6 or pitch <= nom(h['leadWidth']) or (n - 2) * pitch + nom(h['leadWidth']) > nom(h['bodyLength']) + 1e-6:
        raise ValueError('SOT-223 needs 3 to 5 separate leads opposite the tab. Check pitch, lead width and body length.')
    form = calc._sot_form(pattern.__dict__, h)
    small = row(pattern, h, form, pitch, h['leadSpan'], plastic=nom(h['bodyWidth']))
    wide = row(pattern, h, form, pitch, h['leadSpan'], width=h['leadWidth2'], plastic=nom(h['bodyWidth']), pitch=False)
    for k in range(n - 1):
        put(pattern, k + 1, -small['distance'] / 2, (k - (n - 2) / 2) * pitch, small['width'], small['height'])
    put(pattern, n, wide['distance'] / 2, 0, wide['width'], wide['height'])
    draw(pattern, small['courtyard'], middle_box(h))


def sot143(pattern, element) -> None:
    """Four leads, one of them wide, its outer side in line with the lead across. The turned variant has the wide one as pin 2, below pin 1."""
    h = element['housing']
    pitch, turned = h['pitch'], str(h.get('variant', 'standard')) == 'reversed'
    form = calc._sot_form(pattern.__dict__, h)
    small, wide = (row(pattern, h, form, pitch, h['leadSpan'], width=h[k], plastic=nom(h['bodyWidth']), pitch=False) for k in ('leadWidth', 'leadWidth2'))
    x, y, inward = small['distance'] / 2, pitch / 2, (nom(h['leadWidth2']) - nom(h['leadWidth'])) / 2
    put(pattern, 1, -x, -y if turned else -y + inward, small['width'], small['height'] if turned else wide['height'])
    put(pattern, 2, -x, y - inward if turned else y, small['width'], wide['height'] if turned else small['height'])
    put(pattern, 3, x, y, small['width'], small['height'])
    put(pattern, 4, x, -y, small['width'], small['height'])
    draw(pattern, small['courtyard'], middle_box(h))


def sot89(pattern, element) -> None:
    """Flat leads on the left; the middle one widens into the tab, which reaches out on the right. With 5 leads two more sit beside the tab."""
    h = element['housing']
    n, pitch = int(h['leadCount']), h['pitch']
    if n not in (3, 5):
        raise ValueError('SOT89 has 3 or 5 leads')
    side = row(pattern, h, 'flat', None, h['leadSpan'])
    mid = row(pattern, h, 'flat', None, h['leadSpan'], width=h['leadWidth2'])
    tab = row(pattern, h, 'tab', None, h['leadSpan'], length=h['tabLength'], width=h['tabWidth'], pitch=False)
    x, foot = side['distance'] / 2, tab['distance'] / 2 - tab['width'] / 2
    out = -x - side['width'] / 2
    put(pattern, 1, -x, -pitch, side['width'], side['height'])
    put(pattern, 2, (out + foot + 0.1) / 2, 0, foot + 0.1 - out, mid['height'])        # up to the tab and into it, so that they are one piece of copper
    put(pattern, 3, -x, pitch, side['width'], side['height'])
    if n == 5:
        put(pattern, 4, x, pitch, side['width'], side['height'])
        put(pattern, 5, x, -pitch, side['width'], side['height'])
    put(pattern, 2, tab['distance'] / 2, 0, tab['width'], tab['height'])
    draw(pattern, tab['courtyard'] if n == 3 else side['courtyard'], middle_box(h))


def pak(pattern, element) -> None:
    """DPAK, D2PAK: gull wings on the left, a flat tab on the right that lies under the body"""
    h = element['housing']
    n, pitch = int(h['leadCount']), h['pitch']
    for key in ('bodyWidth', 'bodyLength', 'tabWidth', 'tabLength'):
        h[key] = h[key] if isinstance(h.get(key), dict) else {'min': h[key], 'nom': h[key], 'max': h[key]}
        h[key].setdefault('nom', nom(h[key]))
    pad = calc.pak(pattern.__dict__, h)
    for k in range(n):
        put(pattern, k + 1, -pad['distance1'] / 2, (k - (n - 1) / 2) * pitch, pad['width1'], pad['height1'])
    put(pattern, n + 1, pad['distance2'] / 2, 0, pad['width2'], pad['height2'])
    right = nom(h['leadSpan']) / 2 - nom(h.get('tabLedge'), 0)
    draw(pattern, pad['courtyard'], (right - nom(h['bodyLength']), -nom(h['bodyWidth']) / 2, right, nom(h['bodyWidth']) / 2))


# ------------------------------------------------------------------ two ends, along x
def two_ends(pattern, element, option: str, marked: bool) -> None:
    h = element['housing']
    pad = calc.two_pin(pattern.__dict__, h, option)
    for number, x in ((1, -pad['distance'] / 2), (2, pad['distance'] / 2)):
        put(pattern, number, x, 0, pad['width'], pad['height'])
    draw(pattern, pad['courtyard'], middle_box(h, 'bodyLength', 'bodyWidth'), marked)


def sod(pattern, element) -> None:
    two_ends(pattern, element, 'sod', True)


def melf(pattern, element) -> None:
    h = element['housing']
    h['bodyWidth'] = dict(h['bodyDiameter'])
    h['leadWidth'] = dict(h['bodyDiameter'])
    h.setdefault('leadSpan', dict(h['bodyLength']))
    two_ends(pattern, element, 'melf', str(h.get('componentType', 'DIOMELF')) == 'DIOMELF')


def crystal(pattern, element) -> None:
    two_ends(pattern, element, 'crystal', False)


def side_concave(pattern, element) -> None:
    """a groove in the wall at each end, or two at each end"""
    h = element['housing']
    short, n = str(h.get('componentType', 'DIOSC')), int(h.get('leadCount', 2))
    if n == 2:
        h.setdefault('leadSpan', dict(h['bodyLength']))
        return two_ends(pattern, element, 'concave', short in ('DIOSC', 'LEDSC'))
    if n != 4 or not h.get('pitch'):
        raise ValueError('a side concave part has 2 or 4 contacts, and with 4 it needs the pitch')
    if h['pitch'] <= nom(h['leadWidth']) or h['pitch'] + nom(h['leadWidth']) > nom(h['bodyWidth']) + 1e-6:
        raise ValueError('The two contacts on each end must fit across the body without touching. Check pitch and lead width.')
    pad = row(pattern, h, 'side', h['pitch'], h['bodyLength'])
    dual(pattern, 4, h['pitch'], pad)
    draw(pattern, pad['courtyard'], middle_box(h, 'bodyLength', 'bodyWidth'))


def corner_contacts(pattern, element) -> None:
    """Metal in the four corners of a ceramic body: crystals and oscillators. The body lies along x, as in every data sheet: 1 at the bottom left, 2 beside it,
    3 above 2. bodyLength and padSeparationLength go along x, the widths along y; the separation is the gap between two contacts."""
    h = element['housing']
    ends = lambda v: {k: float(v.get(k, nom(v))) for k in ('min', 'nom', 'max')} if isinstance(v, dict) else dict.fromkeys(('min', 'nom', 'max'), float(v or 0))
    lead, span = {}, {}
    for side in ('Length', 'Width'):
        whole, gap = ends(h.get('body' + side)), ends(h.get('padSeparation' + side))
        if not 0 < gap['nom'] < whole['nom']:
            raise ValueError(f'the gap between the contacts (padSeparation{side} {gap["nom"]:g} mm) has to be smaller than the body (body{side} {whole["nom"]:g} mm)')
        lead[side] = {'min': max(0.05, (whole['min'] - gap['max']) / 2), 'nom': (whole['nom'] - gap['nom']) / 2, 'max': (whole['max'] - gap['min']) / 2}
        span[side] = (whole['nom'] + gap['nom']) / 2
    pad = calc.corner_concave(pattern.__dict__, {**h, 'leadLength': lead['Length'], 'leadWidth': lead['Width']}, span['Length'], span['Width'])
    x, y = pad['distance1'] / 2, pad['distance2'] / 2
    for number, sx, sy in ((1, -1, 1), (2, 1, 1), (3, 1, -1), (4, -1, -1)):
        put(pattern, number, sx * x, sy * y, pad['width'], pad['height'])
    draw(pattern, pad['courtyard'], middle_box(h, 'bodyLength', 'bodyWidth'))
