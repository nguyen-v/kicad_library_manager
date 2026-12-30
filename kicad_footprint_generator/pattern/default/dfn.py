
from ..common import calculator, copper, families
from ..common.drawing import draw


def _resolve_range(val, prefer='nom'):
    if isinstance(val, dict):
        return val.get(prefer, val.get('max', val.get('min', 0)))
    return float(val or 0)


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
    if lead_count == 2 or e <= 0:
        son_housing.pop('pitch', None)
    pad_params = calculator.son(pattern.__dict__, son_housing)
    small_w = pad_params['width']
    small_h = pad_params['height']
    cy = pad_params['courtyard']
    rim = calculator.goals.look('bottom', settings['densityLevel'], housing['bodyLength']['nom']).side if calculator.nominal(pattern.__dict__) else 0.0

    # Pitches
    # e: vertical distance between small pads (used for 4-pin configurations)
    # e1: horizontal distance between pads (pitch along length - main spacing for 2/3-pin)
    # e2: absolute X position for large pad center (optional override)
    e = float(housing.get('pitch', 0.0))
    e1 = float(housing.get('pitch1', 0.0))
    e2 = float(housing.get('pitch2', 0.0))

    # Place pads based on lead count
    pads = []
    if lead_count == 2:
        # 2-pin DFN: horizontal layout like chip components (pin 1 left, pin 2 right)
        # Use e1 (pitch along length) for horizontal spacing; pads that had to give way inside have a new middle
        spacing = pad_params['distance'] if pad_params['trimmed'] or e1 <= 0 else e1
        x_left = -spacing / 2.0
        x_right = spacing / 2.0
        
        pads.append({'name': '1', 'x': x_left, 'y': 0.0, 'w': small_w, 'h': small_h})
        pads.append({'name': '2', 'x': x_right, 'y': 0.0, 'w': small_w, 'h': small_h})
        
    elif lead_count == 3:
        # 3-pin DFN: pin 1 and 2 on left, pin 3 (large) on right
        # Use e1 for horizontal spacing between left column and right pad
        spacing = e1 if e1 > 0 else 2.0  # Default 2.0mm if e1 not specified
        x_left = -spacing / 2.0
        x_right = spacing / 2.0
        
        # Vertical spacing for pins 1 and 2 (use e if specified, otherwise small spacing)
        vertical_spacing = e if e > 0 else 0.8  # Default 0.8mm vertical spacing
        y_offset = vertical_spacing / 2.0
        
        pads.append({'name': '1', 'x': x_left, 'y': -y_offset, 'w': small_w, 'h': small_h})
        pads.append({'name': '2', 'x': x_left, 'y': y_offset, 'w': small_w, 'h': small_h})
        
        # Large pad (pad 3) on the right side
        tab_w = _resolve_range(housing.get('largePadWidth', {'nom': 1.2}))  # Default 1.2mm if not specified
        tab_l = _resolve_range(housing.get('largePadLength', {'nom': 1.8}))  # Default 1.8mm if not specified
        pads.append({'name': '3', 'x': x_right, 'y': 0.0, 'w': round(tab_l + 2 * rim, 3), 'h': round(tab_w + 2 * rim, 3)})
        
    elif lead_count == 4:
        # 4-pin DFN: 2 pads on left, 2 pads on right
        # Use e1 for horizontal spacing, e for vertical spacing
        h_spacing = e1 if e1 > 0 else 2.0  # Default 2.0mm horizontal spacing
        v_spacing = e if e > 0 else 0.8   # Default 0.8mm vertical spacing
        
        x_left = -h_spacing / 2.0
        x_right = h_spacing / 2.0
        y_offset = v_spacing / 2.0
        
        # Corrected pin ordering: pin 2 and 1 should be swapped
        pads.append({'name': '2', 'x': x_left, 'y': y_offset, 'w': small_w, 'h': small_h})   # top left (was pin 1)
        pads.append({'name': '1', 'x': x_left, 'y': -y_offset, 'w': small_w, 'h': small_h})  # bottom left (was pin 2)
        pads.append({'name': '3', 'x': x_right, 'y': y_offset, 'w': small_w, 'h': small_h})   # top right
        pads.append({'name': '4', 'x': x_right, 'y': -y_offset, 'w': small_w, 'h': small_h})  # bottom right

    # Emit pads
    copper.preamble(pattern, element)
    pin_num = 1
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
        name = p.get('name') or str(pin_num)
        pattern.pad(name, pad)
        pin_num += 1 if p.get('name') is None else 0
    pattern.center(0, 0)

    either_way = lead_count == 2 and housing.get('componentType') in ('capacitor', 'crystal', 'diode_non_polarized', 'fuse', 'resistor')
    draw(pattern, cy, families.middle_box(housing, 'bodyLength', 'bodyWidth'), marked=not either_way)
