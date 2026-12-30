def _centroid(pattern):
    line_width = pattern.settings['lineWidth']['assembly']
    return (
        pattern.layer('topAssembly')
        .lineWidth(line_width)
        # Centroid markings removed per request
    )


def preamble(pattern, housing):
    settings = pattern.settings
    if 'bodyWidth' in housing and isinstance(housing['bodyWidth'], dict):
        w = housing['bodyWidth']['nom']
    elif 'bodyDiameter' in housing and isinstance(housing['bodyDiameter'], dict):
        w = housing['bodyDiameter']['nom']
    else:
        # Fallback for DIP: approximate width by lead span if body width absent
        w = housing.get('leadSpan', {}).get('nom', 0)
    if 'bodyLength' in housing and isinstance(housing['bodyLength'], dict):
        h = housing['bodyLength']['nom']
    elif 'bodyDiameter' in housing and isinstance(housing['bodyDiameter'], dict):
        h = housing['bodyDiameter']['nom']
    else:
        h = 0
    line_width = settings['lineWidth']['assembly']
    angle = 90 if w < h else 0
    # Rotate fabrication layer texts 90 degrees clockwise
    fab_angle = angle
    
    # Calculate reference text size based on component length
    component_length = max(w, h)  # Use the longer dimension as component length
    ref_text_size = min(component_length / 4, 0.8)
    
    # Font size is computed from text size as usual
    font_size = ref_text_size
    max_font = 0.66 * min(w, h)
    if font_size > max_font:
        font_size = max_font
    text_line_width = min(line_width, font_size / 5)
    
    # Calculate text position for VALUE (below component)
    body_y = max(w, h) / 2
    pad_y = 0.7  # estimated pad height/2 + margin
    courtyard = settings.get('clearance', {}).get('courtyard', 0.25)
    value_text_y = max(body_y, pad_y) + courtyard + 0.75
    
    (
        _centroid(pattern)
        .layer('topAssembly')
        .lineWidth(text_line_width)
        .attribute(
            'reference',
            {
                'text': '${REFERENCE}',
                'x': 0,
                'y': 0,
                'angle': fab_angle,
                'fontSize': font_size,
                'halign': 'center',
                'valign': 'center',
            },
        )
        .attribute(
            'value',
            {
                'text': pattern.name,
                'x': 0,
                'y': value_text_y,
                'angle': fab_angle,
                'fontSize': font_size,
                'halign': 'center',
                'valign': 'center',
            },
        )
        .attribute(
            'user',
            {
                'text': 'REF**',
                'x': 0,
                'y': 0,
                'angle': angle,
                'fontSize': font_size,
                'halign': 'center',
                'valign': 'center',
                'visible': False,
            },
        )
        .lineWidth(line_width)
    )
    return pattern


def body(pattern, housing):
    bw = housing['bodyWidth']['nom']
    bl = housing['bodyLength']['nom']
    x = bw / 2
    y = bl / 2
    preamble(pattern, housing).rectangle(-x, -y, x, y)


def polarized(pattern, housing):
    bw = housing.get('bodyWidth', {}).get('nom', housing.get('bodyWidth', {}).get('max', 0))
    bl = housing.get('bodyLength', {}).get('nom', housing.get('bodyLength', {}).get('max', 0))
    x = bw / 2
    y = bl / 2
    d = min(1, bw / 2, bl / 2)
    preamble(pattern, housing)
    pattern.moveTo(-x + d, -y).lineTo(x, -y).lineTo(x, y).lineTo(-x, y).lineTo(-x, -y + d).lineTo(-x + d, -y)
