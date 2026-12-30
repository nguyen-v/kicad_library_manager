from ..common import calculator, mask
from ..common.drawing import draw
from ..common.families import middle_box


def build(pattern, element):
    housing = element['housing']
    housing['soj'] = True
    housing['polarized'] = True
    # Calculate pad parameters using custom SOJ calculator
    pad_params = calculator.soj(pattern.__dict__, housing)
    
    # Generate pin layout - dual package (similar to SOP but without thermal pad)
    pin_count = int(housing['leadCount'])
    pins_per_side = pin_count // 2
    pitch = housing['pitch']
    
    # Create pad template
    pad = {
        'type': 'smd',
        'shape': 'roundrect',
        'width': pad_params['width'],
        'height': pad_params['height'],
        'layer': ['topCopper', 'topMask', 'topPaste'],
        'roundrect_rratio': min(0.25, 0.1 / min(pad_params['width'], pad_params['height']))
    }
    
    # Generate left side pins (1 to pins_per_side)
    pad_distance = pad_params['distance']
    
    y = -(pins_per_side - 1) * pitch / 2
    for i in range(pins_per_side):
        pin_number = i + 1
        pad_left = dict(pad)
        pad_left['x'] = -pad_distance / 2
        pad_left['y'] = y
        pattern.pad(pin_number, pad_left)
        y += pitch  # Move down for next pin
    
    # Generate right side pins (pins_per_side+1 to pin_count)
    y = -(pins_per_side - 1) * pitch / 2
    for i in range(pins_per_side):
        pin_number = pin_count - i  # Count down from highest pin
        pad_right = dict(pad)
        pad_right['x'] = pad_distance / 2
        pad_right['y'] = y
        pattern.pad(pin_number, pad_right)
        y += pitch  # Move down for next pin
    
    draw(pattern, pad_params['courtyard'], middle_box(housing))
    mask.dual(pattern, housing)

