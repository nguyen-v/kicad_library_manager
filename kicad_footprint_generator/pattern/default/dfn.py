
from ..common import calculator, copper, families
from ..common.drawing import draw


def _fits(span, contact, body):
    # The drawing may allow a wider case and a narrower termination than
    # their nominal values. Reject a span that cannot fit even at the limits.
    least = contact.get('min') if isinstance(contact, dict) else None
    most = body.get('max') if isinstance(body, dict) else None
    return span + (least or calculator.middle(contact)) <= (most or calculator.middle(body)) + 1e-6


def build(pattern, element):
    housing = element['housing']
    settings = pattern.settings
    lead_count = int(housing.get('leadCount', 2))
    if lead_count not in (2, 3, 4):
        raise ValueError(f'a DFN of this kind has 2, 3 or 4 leads, not {lead_count}; more leads: son')

    # Compute small pad size via SON calculator for consistency with IPC
    son_housing = dict(housing)
    son_housing['bottom'] = True           # the metal does not come up at the side
    son_housing.pop('tabWidth', None)
    son_housing['bodyWidth'] = housing['bodyLength']      # the rows face each other along the length here, across the width in the other packages
    # A neighbour in the same column is `pitch` away, and only with 3 or 4 leads there is one. pitch1 is the way across the part:
    # taken for the neighbour (until 2026-12) it cut the pads of 2 lead parts that are wider than long.
    e = float(housing.get('pitch') or 0)
    if lead_count == 2:
        son_housing.pop('pitch', None)
    else:
        width = calculator.middle(housing['leadWidth'])
        if e <= width or not _fits(e, housing['leadWidth'], housing['bodyWidth']):
            raise ValueError('DFN contacts must fit across the body without touching. Check pitch and lead width.')
    pad_params = calculator.son(pattern.__dict__, son_housing)
    small_w = pad_params['width']
    small_h = pad_params['height']
    cy = pad_params['courtyard']
    rim = calculator.goals.look('bottom', settings['densityLevel'], housing['bodyLength']['nom']).side if calculator.nominal(pattern.__dict__) else 0.0

    spacing = float(housing.get('pitch1') or 0)
    if lead_count == 2 and (pad_params['trimmed'] or spacing <= 0):
        spacing = pad_params['distance']
    if spacing <= 0:
        raise ValueError('DFN requires the horizontal contact pitch (pitch1).')

    x, y = spacing / 2, e / 2 if lead_count > 2 else 0
    pads = [{'name': '1', 'x': -x, 'y': -y, 'w': small_w, 'h': small_h}]
    if lead_count == 2:
        pads.append({'name': '2', 'x': x, 'y': 0, 'w': small_w, 'h': small_h})
    else:
        pads.append({'name': '2', 'x': -x, 'y': y, 'w': small_w, 'h': small_h})
        if not _fits(spacing, housing['leadLength'], housing['bodyLength']):
            raise ValueError('DFN contact span exceeds the body length. Check pitch1 and lead length.')
        if lead_count == 3:
            tab_x = float(housing.get('pitch2') or 0) or x
            tab_l = calculator.middle(housing.get('largePadLength'))
            tab_w = calculator.middle(housing.get('largePadWidth'))
            if (min(tab_l, tab_w) <= 0 or not _fits(2 * abs(tab_x), housing['largePadLength'], housing['bodyLength'])
                    or not _fits(0, housing['largePadWidth'], housing['bodyWidth'])):
                raise ValueError('The large DFN contact must fit inside the body. Check its length, width and offset.')
            pads.append({'name': '3', 'x': tab_x, 'y': 0, 'w': round(tab_l + 2 * rim, 3), 'h': round(tab_w + 2 * rim, 3)})
        else:
            pads.append({'name': '3', 'x': x, 'y': y, 'w': small_w, 'h': small_h})
            pads.append({'name': '4', 'x': x, 'y': -y, 'w': small_w, 'h': small_h})

    for i, pad in enumerate(pads):
        for other in pads[:i]:
            if all(2 * abs(pad[axis] - other[axis]) <= pad[size] + other[size] + 1e-6
                   for axis, size in (('x', 'w'), ('y', 'h'))):
                raise ValueError('DFN copper pads touch or overlap. Check pitch, contact dimensions and offset.')

    # Emit pads
    copper.preamble(pattern, element)
    for p in pads:
        pad = {
            'type': 'smd',
            'shape': 'rectangle',
            'x': p['x'],
            'y': p['y'],
            'width': p['w'],
            'height': p['h'],
            'layer': ['topCopper', 'topMask', 'topPaste'],
        }
        pattern.pad(p['name'], pad)
    pattern.center(0, 0)

    either_way = lead_count == 2 and housing.get('componentType') in ('capacitor', 'crystal', 'diode_non_polarized', 'fuse', 'resistor')
    draw(pattern, cy, families.middle_box(housing, 'bodyLength', 'bodyWidth'), marked=not either_way)
