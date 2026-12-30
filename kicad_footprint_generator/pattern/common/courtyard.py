def preamble(pattern, housing):
    line_width = pattern.settings['lineWidth']['courtyard']
    pattern.layer('topCourtyard').lineWidth(line_width)
    return pattern


def body(pattern, housing, courtyard=None):
    settings = pattern.settings
    if courtyard is None:
        courtyard = housing.get('courtyard', {'M': 0.5, 'N': 0.25, 'L': 0.12}[settings['densityLevel']])
    body_width = housing['bodyWidth']['nom']
    body_length = housing['bodyLength']['nom']
    x = body_width / 2 + courtyard
    y = body_length / 2 + courtyard
    preamble(pattern, housing).rectangle(-x, -y, x, y)


def connector(pattern, housing, courtyard):
    body_width = housing['bodyWidth']['nom']
    body_length = housing['bodyLength']['nom']
    x = body_width / 2 + courtyard
    y = body_length / 2 + courtyard
    preamble(pattern, housing).rectangle(-x, -y, x, y)


def boundary(pattern, housing, courtyard=None):
    settings = pattern.settings
    if courtyard is None:
        courtyard = housing.get('courtyard', {'M': 0.5, 'N': 0.25, 'L': 0.12}[settings['densityLevel']])
    pads = list(pattern.pads.values())
    xmin = -housing['bodyWidth']['nom'] / 2
    ymin = -housing['bodyLength']['nom'] / 2
    xmax = housing['bodyWidth']['nom'] / 2
    ymax = housing['bodyLength']['nom'] / 2
    for v in pads:
        xmin = min(xmin, v.x - v.width / 2)
        xmax = max(xmax, v.x + v.width / 2)
        ymin = min(ymin, v.y - v.height / 2)
        ymax = max(ymax, v.y + v.height / 2)
    preamble(pattern, housing).rectangle(xmin - courtyard, ymin - courtyard, xmax + courtyard, ymax + courtyard)


def boundary_flex(pattern, housing, courtyard):
    """Follows body and pads: the contour of all their rectangles together. Every straight side is one line."""
    cx, cy = housing.get('centre', (0, 0))
    boxes = [(cx, cy, housing['bodyWidth']['nom'], housing['bodyLength']['nom'])] + [(p.x, p.y, p.width, p.height) for p in pattern.pads.values()]
    boxes = [tuple(round(v, 3) for v in (x - w / 2 - courtyard, y - h / 2 - courtyard, x + w / 2 + courtyard, y + h / 2 + courtyard)) for x, y, w, h in boxes]
    preamble(pattern, housing)
    for line in contour(boxes):
        pattern.line(*line)


SLIT = 0.25             # nothing fits between two pads that are this close, the courtyard goes straight past them
STEP = 0.05             # edges that lie closer together become one, the outer one


def contour(boxes, slit=SLIT):
    """the lines round the union of some rectangles (x0, y0, x1, y1), without the slits between them"""
    boxes = [list(b) for b in boxes]
    for k in range(4):
        out, at = -1 if k < 2 else 1, None
        for b in sorted(boxes, key=lambda b: -out * b[k]):
            at = b[k] if at is None or abs(at - b[k]) > STEP + 1e-9 else at
            b[k] = at
    xs, ys = (sorted({b[i] for b in boxes} | {b[i + 2] for b in boxes}) for i in (0, 1))
    at_x, at_y = ({v: k + 1 for k, v in enumerate(line)} for line in (xs, ys))
    cells = [[False] * (len(ys) + 1) for _ in range(len(xs) + 1)]             # cell i goes from line i-1 to line i, one empty cell all round
    for x0, y0, x1, y1 in boxes:
        for i in range(at_x[x0], at_x[x1]):
            for j in range(at_y[y0], at_y[y1]):
                cells[i][j] = True
    for line, count, look in ((xs, len(ys), lambda i, j: (i, j)), (ys, len(xs), lambda i, j: (j, i))):
        for j in range(1, count):
            filled = [i for i in range(1, len(line)) if cells[look(i, j)[0]][look(i, j)[1]]]
            for i, k in zip(filled, filled[1:]):
                if k - i > 1 and line[k - 1] - line[i] < slit:
                    for m in range(i + 1, k):
                        x, y = look(m, j)
                        cells[x][y] = True
    lines = []
    for along, across, cell in ((xs, ys, lambda i, j: cells[i][j]), (ys, xs, lambda i, j: cells[j][i])):
        for j in range(1, len(across) + 1):
            start = None
            for i in range(1, len(along) + 1):
                side = cell(i, j) - cell(i, j - 1) if i < len(along) else 0          # 1: the area begins here, -1: it ends here
                if start and side != start[1]:
                    ends = along[start[0] - 1], along[i - 1]
                    lines.append((ends[0], across[j - 1], ends[1], across[j - 1]) if along is xs else (across[j - 1], ends[0], across[j - 1], ends[1]))
                    start = None
                if side and not start:
                    start = (i, side)
    return lines


def quad(pattern, housing, courtyard):
    body_width = housing['bodyWidth']['nom']
    body_length = housing['bodyLength']['nom']
    first_pad, last_pad = pattern.extreme_pads()

    x1 = first_pad.x - first_pad.width / 2 - courtyard
    x2 = -body_width / 2 - courtyard
    x3 = last_pad.x - last_pad.width / 2 - courtyard
    if x1 > x2:
        x1 = x2
    if x2 > x3:
        x2 = x3
    x4 = -x3
    x5 = -x2
    x6 = -x1

    y1 = last_pad.y - last_pad.height / 2 - courtyard
    y2 = -body_length / 2 - courtyard
    y3 = first_pad.y - first_pad.height / 2 - courtyard
    if y1 > y2:
        y1 = y2
    if y2 > y3:
        y2 = y3
    y4 = -y3
    y5 = -y2
    y6 = -y1

    preamble(pattern, housing)
    pattern.moveTo(x1, y3).lineTo(x2, y3).lineTo(x2, y2).lineTo(x3, y2).lineTo(x3, y1).lineTo(x4, y1).lineTo(x4, y2).lineTo(x5, y2).lineTo(x5, y3).lineTo(x6, y3).lineTo(x6, y4).lineTo(x5, y4).lineTo(x5, y5).lineTo(x4, y5).lineTo(x4, y6).lineTo(x3, y6).lineTo(x3, y5).lineTo(x2, y5).lineTo(x2, y4).lineTo(x1, y4).lineTo(x1, y3)
