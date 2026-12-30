from ..common import calculator, copper
from ..common.drawing import draw
from ..common.families import middle_box


def build(pattern, element):
    housing = element['housing']
    housing['polarized'] = True
    housing['son'] = True  # Flag for SON-specific silkscreen
    pad_params = calculator.son(pattern.__dict__, housing)
    pad_params.update({'pitch': housing['pitch'], 'count': housing['leadCount'], 'order': 'round'})
    pad_params['pad'] = {
        'type': 'smd',
        'shape': 'rectangle',
        'width': pad_params['width'],
        'height': pad_params['height'],
        'layer': ['topCopper', 'topMask', 'topPaste'],
    }

    copper.dual(pattern, element, pad_params)

    if 'width1' in pad_params:
        # adjust first pad width and x offset
        first_key = sorted(pattern.pads.keys(), key=lambda k: int(k) if k.isdigit() else k)[0]
        first_pad = pattern.pads[first_key]
        width1 = pad_params['width1']
        dx = (width1 - first_pad.width) / 2
        first_pad.x += dx
        first_pad.width = width1

    draw(pattern, pad_params['courtyard'], middle_box(housing))
    copper.tab(pattern, element)

