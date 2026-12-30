from ..common import calculator, copper
from ..common.drawing import draw
from ..common.families import middle_box


def build(pattern, element):
    housing = element['housing']
    settings = pattern.settings
    housing['polarized'] = True
    housing.setdefault('leadWidth', housing.get('leadDiameter'))
    housing.setdefault('leadHeight', housing.get('leadDiameter'))

    # Round-off per IPC table
    pattern.sizeRoundoff = 0.05
    pad_params = calculator.through_hole(pattern.__dict__, housing)
    pad_params['distance'] = housing['leadSpan']['nom']
    pad_params['pitch'] = housing['pitch']
    pad_params['count'] = housing['leadCount']
    pad_params['order'] = 'round'
    pad_params['pad'] = {
        'type': 'through-hole',
        'shape': 'circle',
        'hole': pad_params['hole'],
        'width': pad_params['width'],
        'height': pad_params['height'],
        'layer': ['topCopper', 'topMask', 'intCopper', 'bottomCopper', 'bottomMask'],
    }
    copper.dual(pattern, element, pad_params)
    # first pad rectangular
    first_key = sorted(pattern.pads.keys(), key=lambda k: int(k) if k.isdigit() else k)[0]
    pattern.pads[first_key].shape = 'rect'

    # For DIP, body outline may be absent; approximate body dims for silkscreen/assembly
    if 'bodyWidth' not in housing:
        bw = housing['leadSpan']['nom'] - (housing.get('leadWidth', {}).get('nom', housing.get('leadDiameter', {}).get('max', 0)) * 2)
        housing['bodyWidth'] = {'nom': max(bw, 0)}
    if 'bodyLength' not in housing:
        housing['bodyLength'] = {'nom': housing.get('bodyLength', {}).get('nom', 0)}
    draw(pattern, {'M': 1.5, 'N': 0.8, 'L': 0.2}[settings['densityLevel']], middle_box(housing))

