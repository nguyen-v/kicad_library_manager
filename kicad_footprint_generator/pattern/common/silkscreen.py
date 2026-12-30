

def preamble(pattern, housing):
    line_width = pattern.settings['lineWidth']['silkscreen']
    
    # Calculate text position - above the component using real pad positions
    if 'bodyWidth' in housing and 'bodyLength' in housing:
        body_y = housing['bodyLength']['nom'] / 2
        
        # Find the actual maximum pad extent
        pad_extent = 0
        if pattern.pads:
            for pad in pattern.pads.values():
                # Calculate the farthest point of each pad from center
                pad_top = pad.y + pad.height / 2
                pad_extent = max(pad_extent, abs(pad_top))
        
        if pad_extent == 0:
            pad_extent = 0.7  # fallback if no pads found
        
        courtyard = pattern.settings.get('clearance', {}).get('courtyard', 0.25)
        text_y = -(max(body_y, pad_extent) + 1.25)
    else:
        text_y = -1.5  # fallback
    
    pattern.layer('topSilkscreen').lineWidth(line_width).attribute(
        'refDes',
        {
            'x': 0,
            'y': text_y,
            'halign': 'center',
            'valign': 'center',
        },
    )
    if 'silkscreen' in housing and housing['silkscreen']:
        # custom path support omitted for brevity
        pass
    return pattern


def body(pattern, housing):
    w = housing['bodyWidth']['nom']
    l = housing['bodyLength']['nom']
    lw = pattern.settings['lineWidth']['silkscreen']
    x = w / 2 + lw / 2
    y = l / 2 + lw / 2
    preamble(pattern, housing).rectangle(-x, -y, x, y)
