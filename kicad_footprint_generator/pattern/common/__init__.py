from . import calculator
from . import copper
from . import courtyard
from . import silkscreen
from . import mask
from .drawing import draw
from .families import middle_box

# helper facades mirroring Coffee structure

class grid_array:
    @staticmethod
    def build(pattern, element):
        from . import calculator as calc
        from . import copper as cu
        housing = element['housing']
        # Ensure pitch is present without touching absent horizontal/vertical pitch
        if 'pitch' not in housing:
            hp = housing.get('horizontalPitch')
            vp = housing.get('verticalPitch')
            if hp is not None and vp is not None:
                housing['pitch'] = max(hp, vp)
        housing.setdefault('verticalPitch', housing['pitch'])
        housing.setdefault('horizontalPitch', housing['pitch'])
        pad_params = calc.grid_array(pattern.__dict__, housing, 'bga')
        pad = {
            'type': 'smd',
            'width': pad_params['width'],
            'height': pad_params['height'],
            'shape': 'circle',
            'layer': ['topCopper', 'topMask', 'topPaste'],
        }
        cu.grid_array(pattern, element, pad)
        draw(pattern, pad_params['courtyard'], middle_box(housing), grid=True)


class dual:
    @staticmethod
    def build(pattern, element):
        from . import calculator as calc
        from . import copper as cu
        from . import mask as mk
        housing = element['housing']
        pad_params = calc.dual(pattern.__dict__, housing, 'sop')
        pad_params['order'] = 'round'
        pad_params['pad'] = {
            'type': 'smd',
            'shape': 'rectangle',
            'width': pad_params['width'],
            'height': pad_params['height'],
            'layer': ['topCopper', 'topMask', 'topPaste'],
        }
        cu.dual(pattern, element, pad_params)
        draw(pattern, pad_params['courtyard'], middle_box(housing))
        mk.dual(pattern, housing)
        from . import copper as cu2
        cu2.tab(pattern, element) if hasattr(cu2, 'tab') else None


class quad:
    @staticmethod
    def build(pattern, element):
        from . import calculator as calc
        from . import copper as cu
        from . import mask as mk
        housing = element['housing']
        housing.setdefault('columnSpan', housing.get('leadSpan'))
        housing.setdefault('rowSpan', housing.get('leadSpan'))

        option = 'qfn' if housing.get('qfn') else 'qfp'
        pad_params = calc.quad(pattern.__dict__, housing, option)
        row_pad = {
            'type': 'smd',
            'shape': 'rectangle',
            'width': pad_params['width1'],
            'height': pad_params['height1'],
            'distance': pad_params['distance1'],
            'layer': ['topCopper', 'topMask', 'topPaste'],
        }
        column_pad = {
            'type': 'smd',
            'shape': 'rectangle',
            'width': pad_params['height2'],
            'height': pad_params['width2'],
            'distance': pad_params['distance2'],
            'layer': ['topCopper', 'topMask', 'topPaste'],
        }
        cu.quad(pattern, element, {
            'rowPad': row_pad,
            'columnPad': column_pad,
            'distance1': pad_params['distance1'],
            'distance2': pad_params['distance2'],
        })
        draw(pattern, pad_params['courtyard'], middle_box(housing))
        mk.quad(pattern, housing)
        cu.tab(pattern, element)


def _chamfer(housing, w, l):
    """the cut corners of the base of a can, on the side of pin 1"""
    try:
        return float(housing.get('chamfer') or 0) or min(w, l) / 4
    except (TypeError, ValueError):
        return min(w, l) / 4


def _can(pattern, housing):
    """the round can on its base, and the plus above pad 1"""
    diameter = housing.get('bodyDiameter')
    diameter = diameter.get('nom') if isinstance(diameter, dict) else diameter
    if diameter:
        pattern.circle(0, 0, diameter / 2)
    one = pattern.pads['1']
    x, y, r = one.x, one.y - one.height / 2 - 0.5, 0.35
    pattern.line(x - r, y, x + r, y).line(x, y - r, x, y + r)


class two_pin:
    @staticmethod
    def build(pattern, element):
        from . import calculator as calc
        from . import mask as mk
        housing = element['housing']
        option = next((k for k in ('molded', 'radial', 'sodfl') if housing.get(k)), 'crystal' if housing.get('cae') else 'chip')
        pad_params = calc.two_pin(pattern.__dict__, housing, option)
        # CAE: pins must be left (1) and right (2)
        if housing.get('cae'):
            pad = {
                'shape': 'rectangle',
                'x': -pad_params['distance']/2,
                'y': 0,
                'width': pad_params['width'],
                'height': pad_params['height'],
            }
            if 'hole' in pad_params:
                if not housing.get('polarized'):
                    pad['shape'] = 'circle'
                pad['type'] = 'through-hole'
                pad['hole'] = pad_params['hole']
                pad['layer'] = ['topCopper', 'topMask', 'intCopper', 'bottomCopper', 'bottomMask']
            else:
                pad['type'] = 'smd'
                pad['layer'] = ['topCopper', 'topMask', 'topPaste']
            pattern.pad(1, pad)
            pad2 = dict(pad)
            pad2['x'] = -pad['x']
            if 'hole' in pad2:
                pad2['shape'] = 'circle'
            pattern.pad(2, pad2)
        else:
            # For chip: rotate 90° CCW so pad 1 is left, pad 2 is right (horizontal layout)
            if housing.get('chip'):
                pad = {
                    'shape': 'rectangle',
                    'x': -pad_params['distance']/2,
                    'y': 0,
                    'width': pad_params['width'],
                    'height': pad_params['height'],
                }
                if 'hole' in pad_params:
                    if not housing.get('polarized'):
                        pad['shape'] = 'circle'
                    pad['type'] = 'through-hole'
                    pad['hole'] = pad_params['hole']
                    pad['layer'] = ['topCopper', 'topMask', 'intCopper', 'bottomCopper', 'bottomMask']
                else:
                    pad['type'] = 'smd'
                    pad['layer'] = ['topCopper', 'topMask', 'topPaste']

                pattern.pad(1, pad)
                pad2 = dict(pad)
                pad2['x'] = -pad['x']
                if 'hole' in pad2:
                    pad2['shape'] = 'circle'
                pattern.pad(2, pad2)
            else:
                # CoffeeScript two-pin: placed vertically but with swapped width/height for horizontal visual
                pad = {
                    'shape': 'rectangle',
                    'x': 0,
                    'y': -pad_params['distance']/2,
                    'width': pad_params['height'],
                    'height': pad_params['width'],
                }
                if 'hole' in pad_params:
                    if not housing.get('polarized'):
                        pad['shape'] = 'circle'
                    pad['type'] = 'through-hole'
                    pad['hole'] = pad_params['hole']
                    pad['layer'] = ['topCopper', 'topMask', 'intCopper', 'bottomCopper', 'bottomMask']
                else:
                    pad['type'] = 'smd'
                    pad['layer'] = ['topCopper', 'topMask', 'topPaste']

                pattern.pad(1, pad)
                pad2 = dict(pad)
                pad2['y'] = -pad['y']
                if 'hole' in pad2:
                    pad2['shape'] = 'circle'
                pattern.pad(2, pad2)
        if housing.get('cae'):
            w, l = housing['bodyWidth']['nom'], housing['bodyLength']['nom']
            draw(pattern, pad_params['courtyard'], middle_box(housing, 'bodyLength', 'bodyWidth'), chamfer=_chamfer(housing, w, l), extra=lambda p: _can(p, housing))
        elif housing.get('radial'):
            r = housing['bodyDiameter']['nom'] / 2
            draw(pattern, pad_params['courtyard'], (-r, -r, r, r), marked=bool(housing.get('polarized')), can=True)
        else:
            draw(pattern, pad_params['courtyard'], middle_box(housing, 'bodyLength', 'bodyWidth'), marked=bool(housing.get('polarized')))
        mk.two_pin(pattern, housing)

