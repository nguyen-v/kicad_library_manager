from ..common import calculator, mask
from ..common.drawing import draw
from ..common.families import middle_box


def build(pattern, element):
    housing = element['housing']
    housing['sop'] = True
    housing['polarized'] = True
    
    # Normalize thermal pad dimensions
    thermal_pad_width = 0
    thermal_pad_length = 0
    if 'tabWidth' in housing and housing['tabWidth']['nom'] > 0:
        thermal_pad_width = housing['tabWidth']['nom']
        thermal_pad_length = housing['tabLength']['nom']
    
    # Calculate pad parameters
    pad_params = calculator.dual(pattern.__dict__, housing, 'sop')
    
    # Generate pin layout - dual package with thermal pad support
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
    
    # Add thermal pad if specified
    if thermal_pad_width > 0 and thermal_pad_length > 0:
        pad_thermal = {
            'type': 'smd',
            'shape': 'roundrect',
            'x': 0,
            'y': 0,
            'width': thermal_pad_width,
            'height': thermal_pad_length,
            'layer': ['topCopper', 'topMask', 'topPaste'],
            'roundrect_rratio': min(0.25, 0.1 / min(thermal_pad_width, thermal_pad_length))
        }
        pattern.pad(pin_count + 1, pad_thermal)

    draw(pattern, pad_params['courtyard'], middle_box(housing))
    mask.dual(pattern, housing)
