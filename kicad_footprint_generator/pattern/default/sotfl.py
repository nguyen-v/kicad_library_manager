from ..common import calculator, mask
from ..common.drawing import draw
from ..common.families import middle_box


def build(pattern, element):
    housing = element['housing']
    housing['polarized'] = True
    housing['sot23'] = True  # Flag for SOT-23-specific silkscreen/assembly
    if housing['leadCount'] % 2 == 0 and housing['leadCount'] != 6:
        from .sop import build as sop_build
        return sop_build(pattern, element)

    # Ensure leadWidth1 and leadWidth2 are set for sotfl() function
    if 'leadWidth1' not in housing:
        housing['leadWidth1'] = housing['leadWidth']
    if 'leadWidth2' not in housing:
        housing['leadWidth2'] = housing['leadWidth']
    
    # Use custom SOTFL calculator
    pad_params = calculator.sotfl(pattern.__dict__, housing)

    if housing['leadCount'] == 3:
        left_count, left_pitch = 2, housing['pitch'] * 2
        right_count, right_pitch = 1, housing['pitch']
    elif housing['leadCount'] == 5:
        left_count, left_pitch = 3, housing['pitch']
        right_count, right_pitch = 2, housing['pitch'] * 2
    elif housing['leadCount'] == 6:
        left_count, left_pitch = 3, housing['pitch']
        right_count, right_pitch = 3, housing['pitch']
    else:
        raise ValueError(f"Wrong lead count ({housing['leadCount']})")

    pad = {
        'type': 'smd',
        'shape': 'rectangle',
        'width': pad_params['width1'],
        'height': pad_params['height1'],
        'layer': ['topCopper', 'topMask', 'topPaste'],
    }

    pad_left = dict(pad)
    pad_left['x'] = -pad_params['distance'] / 2
    y = -left_pitch * (left_count / 2 - 0.5)
    for i in range(1, left_count + 1):
        pad_left['y'] = y
        pattern.pad(i, pad_left)
        y += left_pitch

    pad_right = dict(pad)
    pad_right['x'] = pad_params['distance'] / 2
    y = right_pitch * (right_count / 2 - 0.5)
    for i in range(1, right_count + 1):
        pad_right['y'] = y
        pattern.pad(left_count + i, pad_right)
        y -= right_pitch

    draw(pattern, pad_params['courtyard'], middle_box(housing))
    mask.dual(pattern, housing)
