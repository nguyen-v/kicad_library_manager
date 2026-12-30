"""Paste apertures and optional via grids for central exposed pads, in mm."""
from math import sqrt

from ...kicad_writer import PatternShape
from .calculator import middle


KINDS = ("sop", "son", "pson", "qfn", "pqfn")
VIA, DRILL = 0.55, 0.25


def finish(pattern, housing):
    width, height = middle(housing.get("tabWidth")), middle(housing.get("tabLength"))
    nx, ny = int(housing.get("viaColumns", 0)), int(housing.get("viaRows", 0))
    if bool(width) != bool(height) or min(width, height) < 0:
        raise ValueError("Set both exposed pad dimensions, or leave both at zero.")
    if not width:
        if nx or ny:
            raise ValueError("Thermal vias require an exposed pad.")
        return
    mode = housing.get("thermalPaste", "full")
    if mode not in ("none", "full", "windows"):
        raise ValueError("Choose full, windows or none for thermal paste.")
    if nx or ny:
        if min(nx, ny) < 1 or nx * ny > 500 or "viaPosition" in housing:
            raise ValueError("Specify both via counts, up to 500 vias, or explicit via positions.")
        if width < nx * (VIA + 0.2) or height < ny * (VIA + 0.2):
            raise ValueError("The thermal via grid does not fit inside the exposed pad.")

    count = housing.get("leadCount") or 2 * (housing["rowCount"] + housing["columnCount"])
    for pad in list(pattern.shapes):
        if pad.kind != "pad" or pad.type != "smd" or not pad.pad_name or int(pad.pad_name) <= count:
            continue
        if mode != "full":
            pad.layer = [layer for layer in pad.layer if layer != "topPaste"]
        if mode == "windows":
            # About one aperture per 1.3 mm with 60% total paste coverage.
            cols, rows = max(1, round(width / 1.3)), max(1, round(height / 1.3))
            dx, dy = width / cols, height / rows
            for i in range(cols):
                for j in range(rows):
                    pattern.shapes.append(PatternShape(
                        kind="pad", pad_name="", type="smd", shape="rect", layer=["topPaste"],
                        x=pad.x + (i - (cols - 1) / 2) * dx, y=pad.y + (j - (rows - 1) / 2) * dy,
                        width=dx * sqrt(0.6), height=dy * sqrt(0.6)))
        for x in _positions(width, nx):
            for y in _positions(height, ny):
                pattern.shapes.append(PatternShape(
                    kind="pad", pad_name=pad.pad_name, type="through-hole", shape="circle",
                    x=pad.x + x, y=pad.y + y, width=VIA, height=VIA, hole=DRILL,
                    layer=["intCopper"], property="heatsink"))


def _positions(size, count):
    if count == 1:
        return [0]
    return [(i / (count - 1) - 0.5) * (size - VIA - 0.2) for i in range(count)]
