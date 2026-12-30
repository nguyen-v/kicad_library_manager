"""
Pure (non-GUI) helpers for the footprint generator GUI(s).

This intentionally contains **no tkinter/wx** imports so it can be reused inside
KiCad (wxPython) and also by any future CLI / tests.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .generate import DEFAULT_SETTINGS, build_pattern


# Keep in sync with the original tkinter GUI list.
KINDS: List[str] = [
    "soic",
    "sop",
    "sopfl",
    "sotfl",
    "soj",
    "sol",
    "cfp",
    "son",
    "sot23",
    "sot223",
    "sot143",
    "sot89",
    "dip",
    "pak",
    "qfp",
    "qfn",
    "pqfn",
    "cqfp",
    "plcc",
    "lcc",
    "bga",
    "lga",
    "cga",
    "chip",
    "chip_array",
    "side_concave",
    "oscillator",
    "oscillator_side",
    "oscj",
    "oscl",
    "crystal",
    "cae",
    "melf",
    "molded",
    "pson",
    "dfn",
    "radial",
    "sod",
    "sodfl",
    "mounting_hole",
    "bridge",
    # "custom" exists but is currently advanced/manual (JSON-like); omitted for now.
]


FieldSpec = Tuple[str, str, Any, Optional[List[Any]]]
# (label, path, default, choices?)


def _size(label: str, path: str, low: float, high: float) -> List[FieldSpec]:
    """nominal, least and most of one dimension"""
    return [(f"{label} nom", f"{path}.nom", round((low + high) / 2, 4), None), (f"{label} min", f"{path}.min", low, None), (f"{label} max", f"{path}.max", high, None)]


def _body(width: Tuple[float, float], length: Tuple[float, float], height: float) -> List[FieldSpec]:
    return _size("Body width", "bodyWidth", *width) + _size("Body length", "bodyLength", *length) + [("Height max", "height.max", height, None)]


def _leads(count: Any, pitch: float, span: Optional[Tuple[float, float]], foot: Tuple[float, float], width: Tuple[float, float], choices: Optional[List[Any]] = None) -> List[FieldSpec]:
    return (
        [("Lead count", "leadCount", count, choices), ("Pitch", "pitch", pitch, None)]
        + (_size("Lead span", "leadSpan", *span) if span else [])
        + _size("Lead length", "leadLength", *foot)
        + _size("Lead width", "leadWidth", *width)
    )


def _families() -> Dict[str, List[FieldSpec]]:
    """
    The kinds that pattern/common/families.py draws. The defaults are the sizes of a common part, so that every kind starts with a real one.
    Rows of leads run along bodyLength, bodyWidth is across them. Parts with two ends: bodyLength is from end to end.
    """
    standoff: List[FieldSpec] = [("Standoff min (A1)", "standoff.min", 0.1, None)]
    return {
        # two rows
        "sopfl": _leads(8, 0.65, (2.7, 2.9), (0.2, 0.4), (0.25, 0.35)) + _body((2.2, 2.4), (2.8, 3.0), 0.95),
        "cfp": _leads(14, 1.27, (9.0, 9.6), (0.6, 1.0), (0.38, 0.48)) + _body((6.1, 6.5), (9.4, 9.9), 2.0) + standoff,
        "sol": _leads(8, 1.27, (7.4, 7.8), (0.7, 1.1), (0.35, 0.5)) + _body((6.4, 6.6), (5.0, 5.3), 3.5),
        "oscl": _leads(4, 5.08, (7.4, 7.8), (0.9, 1.3), (0.45, 0.6)) + _body((6.8, 7.0), (13.8, 14.2), 4.7),
        "oscj": _leads(4, 5.08, (8.8, 9.2), (1.6, 2.0), (0.41, 0.51)) + _body((8.7, 8.9), (13.8, 14.2), 4.7),
        # contacts on the wall of the body
        "chip_array": [("Component type", "componentType", "RESCAV", ["RESCAV", "CAPCAV", "INDCAV", "RESCAXE", "RESCAXS", "RESCAF", "CAPCAF", "INDCAF"])]
        + _leads(8, 0.8, None, (0.2, 0.4), (0.4, 0.6))
        + _size("End lead width (RESCAXS)", "leadWidth1", 0.0, 0.0)
        + _body((1.5, 1.7), (3.1, 3.3), 0.7),
        "oscillator_side": [("Variant", "variant", "side-concave", ["side-concave", "side-flat"])] + _leads(6, 2.54, None, (0.9, 1.1), (1.3, 1.5)) + _body((4.85, 5.15), (6.85, 7.15), 1.4),
        "side_concave": [("Component type", "componentType", "DIOSC", ["DIOSC", "LEDSC", "CAPSC", "FUSSC", "INDSC", "RESSC", "XTALSC"]), ("Lead count", "leadCount", 2, [2, 4]), ("Pitch (4 leads)", "pitch", 0.0, None)]
        + _size("Lead length", "leadLength", 0.3, 0.6)
        + _size("Lead width", "leadWidth", 0.7, 0.9)
        + _body((1.15, 1.35), (2.9, 3.1), 0.9),
        # four sides
        "plcc": [("Pitch", "pitch", 1.27, None), ("Row count", "rowCount", 5, None), ("Column count", "columnCount", 5, None)]
        + _size("Row span", "rowSpan", 9.78, 10.03)
        + _size("Column span", "columnSpan", 9.78, 10.03)
        + _size("Lead length", "leadLength", 1.4, 2.0)
        + _size("Lead width", "leadWidth", 0.33, 0.53)
        + _body((8.89, 9.04), (8.89, 9.04), 4.57),
        "lcc": [("Pin 1", "pinOne", "center", ["center", "corner"]), ("Pitch", "pitch", 1.27, None), ("Row count", "rowCount", 5, None), ("Column count", "columnCount", 5, None)]
        + _size("Lead length", "leadLength", 1.14, 1.4)
        + _size("Lead width", "leadWidth", 0.56, 0.71)
        + _body((8.69, 9.09), (8.69, 9.09), 2.0),
        # grids
        "lga": [("Contact shape", "shape", "square", ["square", "round"]), ("Row count", "rowCount", 8, None), ("Column count", "columnCount", 8, None), ("Horizontal pitch", "horizontalPitch", 0.8, None), ("Vertical pitch", "verticalPitch", 0.8, None)]
        + _size("Lead length", "leadLength", 0.45, 0.55)
        + _size("Lead width", "leadWidth", 0.45, 0.55)
        + _body((6.9, 7.1), (6.9, 7.1), 1.1),
        "cga": [("Row count", "rowCount", 8, None), ("Column count", "columnCount", 8, None), ("Pitch", "pitch", 1.27, None), ("Column diameter nom", "leadDiameter.nom", 0.51, None)] + _body((10.8, 11.2), (10.8, 11.2), 5.0),
        # transistors
        "sot223": _leads(4, 2.3, (6.7, 7.3), (0.75, 1.15), (0.66, 0.84), [4, 5, 6]) + _size("Tab lead width", "leadWidth2", 2.9, 3.1) + _body((3.3, 3.7), (6.3, 6.7), 1.8) + standoff,
        "sot143": [("Variant (reversed: wide lead is pin 2)", "variant", "standard", ["standard", "reversed"]), ("Pitch", "pitch", 1.92, None)]
        + _size("Lead span", "leadSpan", 2.1, 2.64)
        + _size("Lead length", "leadLength", 0.4, 0.6)
        + _size("Lead width", "leadWidth", 0.3, 0.5)
        + _size("Wide lead width", "leadWidth2", 0.76, 0.94)
        + _body((1.2, 1.4), (2.8, 3.04), 1.12)
        + standoff,
        "sot89": _leads(3, 1.5, (3.94, 4.25), (0.89, 1.2), (0.36, 0.48), [3, 5]) + _size("Middle lead width", "leadWidth2", 0.44, 0.56) + _size("Tab length", "tabLength", 2.6, 2.85) + _size("Tab width", "tabWidth", 1.5, 1.83) + _body((2.29, 2.6), (4.4, 4.6), 1.6),
        "pak": _leads(2, 4.57, (9.4, 10.41), (1.4, 1.78), (0.64, 0.89)) + _size("Tab width", "tabWidth", 4.95, 5.46) + _size("Tab length", "tabLength", 5.21, 5.5) + [("Tab ledge min", "tabLedge.min", 0.89, None), ("Tab ledge max", "tabLedge.max", 1.27, None), ("Body width max", "bodyWidth.max", 6.73, None), ("Body length max", "bodyLength.max", 6.22, None), ("Height max", "height.max", 2.39, None)],
        # two ends
        "sod": _size("Lead span", "leadSpan", 3.55, 3.85) + _size("Lead length", "leadLength", 0.25, 0.45) + _size("Lead width", "leadWidth", 0.45, 0.65) + _body((1.4, 1.7), (2.55, 2.85), 1.35),
        "melf": [("Component type", "componentType", "DIOMELF", ["DIOMELF", "RESMELF"])] + _size("Body length", "bodyLength", 3.3, 3.7) + _size("Body diameter", "bodyDiameter", 1.35, 1.5) + _size("Lead length", "leadLength", 0.25, 0.4),
        "crystal": _size("Lead span", "leadSpan", 12.3, 12.9) + _size("Lead length", "leadLength", 3.6, 4.2) + _size("Lead width", "leadWidth", 0.65, 0.85) + _body((4.5, 4.85), (11.2, 11.6), 4.3),
        "pson": _leads(8, 0.65, None, (0.35, 0.45), (0.25, 0.35))
        + _body((2.9, 3.1), (2.9, 3.1), 0.8)
        + [("Pull back (nom)", "pullBack.nom", 0.1, None)]
        + _size("Thermal pad width", "tabWidth", 1.4, 1.6)
        + _size("Thermal pad length", "tabLength", 2.2, 2.4),
    }


CALCULATION: FieldSpec = ("Calculation", "calculation", "minmax", ["minmax", "nominal"])  # for a form; element_from_fields takes it as an argument too

# Which way a dimension runs. Length and width are easy to swap, so every label says it.
TWO_ENDS = ("chip", "melf", "molded", "sod", "sodfl", "crystal", "side_concave", "dfn", "cae")
FOUR_SIDES = ("qfp", "cqfp", "qfn", "pqfn", "plcc", "lcc")
GRIDS = ("bga", "lga", "cga")
WAYS: List[Tuple[Tuple[str, ...], Dict[str, str]]] = [
    (("oscillator",), {"bodyLength": "from contact 1 to 2", "bodyWidth": "from contact 2 to 3", "padSeparationLength": "free space between contacts 1 and 2", "padSeparationWidth": "free space between contacts 2 and 3"}),
    (("pak",), {"bodyLength": "in the direction of the leads, without the tab", "bodyWidth": "across the leads", "leadSpan": "lead tip to end of tab", "leadLength": "foot on the board", "tabLength": "in the direction of the leads", "tabWidth": "across the leads", "tabLedge": "tab outside of the body"}),
    (TWO_ENDS, {"bodyLength": "from end to end", "bodyWidth": "across", "leadSpan": "tip to tip", "leadLength": "of one end, along the part", "leadWidth": "across", "leadSpace": "between the leads", "pitch": "between contacts of one end", "pitch1": "from end to end, middle to middle"}),
    (FOUR_SIDES, {"rowCount": "leads on the left, the same on the right", "columnCount": "leads at the top, the same at the bottom", "rowSpan": "left to right, tip to tip", "columnSpan": "top to bottom, tip to tip", "bodyWidth": "left to right, without leads", "bodyLength": "top to bottom, without leads", "tabWidth": "left to right", "tabLength": "top to bottom", "leadLength": "on the board, away from the body"}),
    (GRIDS, {"rowCount": "A, B, C, top to bottom", "columnCount": "1, 2, 3, left to right", "horizontalPitch": "between columns", "verticalPitch": "between rows", "bodyWidth": "left to right", "bodyLength": "top to bottom", "leadLength": "left to right", "leadWidth": "top to bottom"}),
    ((), {"bodyLength": "along the row of leads", "bodyWidth": "across, without leads", "leadSpan": "across, tip to tip", "leadLength": "foot on the board", "tabWidth": "across", "tabLength": "along the row of leads"}),
]


def way_of(kind: str, path: str) -> str:
    """which way the dimension runs on this kind of part, \"\" where there is nothing to mix up"""
    if kind in ("dip", "radial", "mounting_hole", "bridge"):
        return ""
    if kind == "sot89" and path.startswith("tab"):
        return "in the direction of the leads" if path.startswith("tabLength") else "across the leads"
    return next(ways for kinds, ways in WAYS if not kinds or kind in kinds).get(path.partition(".")[0], "")


def schema_for_kind(kind: str) -> List[FieldSpec]:
    """
    Return a list of field definitions: (label, dotted_path, default, choices?). The label ends with nom, min or max where there are several.
    """
    if kind == "sot89_5":  # its name until 2026-12
        kind = "sot89"
    out: List[FieldSpec] = []
    for label, path, default, choices in _fields(kind):
        end = path.partition(".")[2]
        words = re.sub(r",?\s*\(?\b(nom|min|max)\b\)?", "", label).strip() if end in ("nom", "min", "max") else label
        way = way_of(kind, path)
        out.append((words + (f" ({way})" if way else "") + (f" {end}" if words != label else ""), path, default, choices))
    return out


# Example dimensions that change with lead count. Keep user measurements
# intact when switching configurations in the form.
LEAD_EXAMPLES = {
    "sot223": {4: (2.3,), 5: (1.5,), 6: (1.27,)},
    "side_concave": {2: (0., .7, .9), 4: (.65, .3, .4)},
    "dfn": {2: (0., 1.4, 1.8, 1.6, 2.), 3: (.8, .35, .45, .5, .7), 4: (.8, .35, .45, .5, .7)},
}


def lead_example_changes(kind, fields):
    """Suggest a matching pitch and contact sizes only for untouched examples."""
    examples = LEAD_EXAMPLES.get(kind, {})
    target = examples.get(fields.get("leadCount"))
    if not target:
        return {}
    keys = ("pitch", "leadWidth.min", "leadWidth.max", "largePadLength.min", "largePadLength.max")[:len(target)]
    current = tuple(fields.get(key) for key in keys)
    if current not in examples.values() or current == target:
        return {}
    changes = dict(zip(keys, target))
    for base in ("leadWidth", "largePadLength"):
        if base + ".min" in changes and base + ".nom" in fields:
            mid = (fields[base + ".min"] + fields[base + ".max"]) / 2
            if abs(fields[base + ".nom"] - mid) > 1e-6:
                return {}
            changes[base + ".nom"] = round((changes[base + ".min"] + changes[base + ".max"]) / 2, 6)
    return changes


def _fields(kind: str) -> List[FieldSpec]:
    """

    Ported from the original tkinter GUI logic, with minor fixes:
    - Boolean fields are explicitly booleans (so wx can use checkboxes)
    """

    def rng(prefix: str, nom: str, mi: str, ma: str) -> List[FieldSpec]:
        return [
            (f"{prefix} nom", f"{nom}", 0.0, None),
            (f"{prefix} min", f"{mi}", 0.0, None),
            (f"{prefix} max", f"{ma}", 0.0, None),
        ]

    if kind in _families():
        return _families()[kind]

    if kind == "oscillator":  # lies along x: contact 1 at the bottom left, 2 at the bottom right
        return [
            ("Variant", "variant", "corner-concave", ["corner-concave"]),  # contacts on the walls: oscillator_side
            ("Lead count", "leadCount", 4, None),
            ("Body length nom", "bodyLength.nom", 3.2, None),
            ("Body length min", "bodyLength.min", 3.1, None),
            ("Body length max", "bodyLength.max", 3.3, None),
            ("Body width nom", "bodyWidth.nom", 2.5, None),
            ("Body width min", "bodyWidth.min", 2.4, None),
            ("Body width max", "bodyWidth.max", 2.6, None),
            ("Height max", "height.max", 1.2, None),
            ("Contact gap nom", "padSeparationLength.nom", 2.2, None),
            ("Contact gap min", "padSeparationLength.min", 2.1, None),
            ("Contact gap max", "padSeparationLength.max", 2.3, None),
            ("Contact gap nom", "padSeparationWidth.nom", 1.8, None),
            ("Contact gap min", "padSeparationWidth.min", 1.7, None),
            ("Contact gap max", "padSeparationWidth.max", 1.9, None),
        ]

    if kind == "sot23":
        return [
            ("Lead count", "leadCount", 6, None),
            ("Pitch", "pitch", 0.95, None),
            ("Lead span nom", "leadSpan.nom", 2.8, None),
            ("Lead span min", "leadSpan.min", 2.55, None),
            ("Lead span max", "leadSpan.max", 3.05, None),
            ("Lead length nom", "leadLength.nom", 0.45, None),
            ("Lead length min", "leadLength.min", 0.3, None),
            ("Lead length max", "leadLength.max", 0.6, None),
            ("Lead width nom", "leadWidth.nom", 0.4, None),
            ("Lead width min", "leadWidth.min", 0.3, None),
            ("Lead width max", "leadWidth.max", 0.5, None),
            ("Body width nom", "bodyWidth.nom", 1.6, None),
            ("Body width min", "bodyWidth.min", 1.45, None),
            ("Body width max", "bodyWidth.max", 1.75, None),
            ("Body length nom", "bodyLength.nom", 2.9, None),
            ("Body length min", "bodyLength.min", 2.75, None),
            ("Body length max", "bodyLength.max", 3.05, None),
            ("Height max", "height.max", 1.1, None),
            ("Standoff min (A1)", "standoff.min", 0.1, None),
        ]

    if kind == "sop":
        return [
            ("Lead count", "leadCount", 20, None),
            ("Pitch", "pitch", 0.5, None),
            ("Lead span nom", "leadSpan.nom", 4.9, None),
            ("Lead span min", "leadSpan.min", 4.7, None),
            ("Lead span max", "leadSpan.max", 5.1, None),
            ("Lead length min", "leadLength.min", 0.4, None),
            ("Lead length nom", "leadLength.nom", 0.55, None),
            ("Lead length max", "leadLength.max", 0.7, None),
            ("Lead width min", "leadWidth.min", 0.165, None),
            ("Lead width nom", "leadWidth.nom", 0.22, None),
            ("Lead width max", "leadWidth.max", 0.275, None),
            ("Body width nom", "bodyWidth.nom", 3.0, None),
            ("Body width min", "bodyWidth.min", 2.9, None),
            ("Body width max", "bodyWidth.max", 3.1, None),
            ("Body length nom", "bodyLength.nom", 5.1, None),
            ("Body length min", "bodyLength.min", 5.0, None),
            ("Body length max", "bodyLength.max", 5.2, None),
            ("Height max", "height.max", 1.1, None),
            ("Standoff min (A1)", "standoff.min", 0.1, None),
            ("Thermal pad width nom", "tabWidth.nom", 0.0, None),
            ("Thermal pad width min", "tabWidth.min", 0.0, None),
            ("Thermal pad width max", "tabWidth.max", 0.0, None),
            ("Thermal pad length nom", "tabLength.nom", 0.0, None),
            ("Thermal pad length min", "tabLength.min", 0.0, None),
            ("Thermal pad length max", "tabLength.max", 0.0, None),
        ]

    if kind == "soic":
        return [
            ("Lead count", "leadCount", 4, None),
            ("Pitch", "pitch", 2.5, None),
            ("Lead span nom", "leadSpan.nom", 6.4, None),
            ("Lead span min", "leadSpan.min", 6.1, None),
            ("Lead span max", "leadSpan.max", 6.7, None),
            ("Lead length nom", "leadLength.nom", 0.79, None),
            ("Lead length min", "leadLength.min", 0.48, None),
            ("Lead length max", "leadLength.max", 1.1, None),
            ("Lead width nom", "leadWidth.nom", 0.635, None),
            ("Lead width min", "leadWidth.min", 0.43, None),
            ("Lead width max", "leadWidth.max", 0.84, None),
            ("Body width nom", "bodyWidth.nom", 3.9, None),
            ("Body width min", "bodyWidth.min", 3.6, None),
            ("Body width max", "bodyWidth.max", 4.2, None),
            ("Body length nom", "bodyLength.nom", 4.725, None),
            ("Body length min", "bodyLength.min", 4.5, None),
            ("Body length max", "bodyLength.max", 4.95, None),
            ("Height max", "height.max", 2.9, None),
            ("Standoff min (A1)", "standoff.min", 0.1, None),
        ]

    if kind in ("sotfl", "soj"):
        if kind == "sotfl":
            base: List[FieldSpec] = [
                ("Component type", "componentType", "ICSOFL", ["ICSOFL", "TRXSOFL"]),
                ("Lead count", "leadCount", 3, [3, 5, 6]),
                ("Pitch", "pitch", 0.95, None),
                ("Lead span nom", "leadSpan.nom", 2.4, None),
                ("Lead span min", "leadSpan.min", 2.3, None),
                ("Lead span max", "leadSpan.max", 2.5, None),
            ]
        elif kind == "soj":
            base = [
                ("Lead count", "leadCount", 6, None),
                ("Pitch", "pitch", 1.1, None),
                ("Lead span nom", "leadSpan.nom", 3.45, None),
                ("Lead span min", "leadSpan.min", 3.25, None),
                ("Lead span max", "leadSpan.max", 3.65, None),
            ]
        base += [
            ("Lead length min", "leadLength.min", 0.4 if kind == "soj" else (0.3 if kind == "sotfl" else 0.4), None),
            ("Lead length nom", "leadLength.nom", 0.7 if kind == "soj" else (0.4 if kind == "sotfl" else 0.5), None),
            ("Lead length max", "leadLength.max", 0.9 if kind == "soj" else (0.5 if kind == "sotfl" else 0.6), None),
            ("Lead width min", "leadWidth.min", 0.4 if kind == "soj" else (0.37 if kind == "sotfl" else 0.3), None),
            ("Lead width nom", "leadWidth.nom", 0.5 if kind == "soj" else (0.44 if kind == "sotfl" else 0.4), None),
            ("Lead width max", "leadWidth.max", 0.6 if kind == "soj" else 0.5, None),
            ("Body width nom", "bodyWidth.nom", 3.1 if kind == "soj" else (1.8 if kind == "sotfl" else 3.9), None),
            ("Body width min", "bodyWidth.min", 2.9 if kind == "soj" else (1.7 if kind == "sotfl" else 3.7), None),
            ("Body width max", "bodyWidth.max", 3.3 if kind == "soj" else (1.9 if kind == "sotfl" else 4.1), None),
            ("Body length nom", "bodyLength.nom", 3.3 if kind == "soj" else (2.9 if kind == "sotfl" else 4.9), None),
            ("Body length min", "bodyLength.min", 3.1 if kind == "soj" else (2.7 if kind == "sotfl" else 4.7), None),
            ("Body length max", "bodyLength.max", 3.5 if kind == "soj" else (3.1 if kind == "sotfl" else 5.1), None),
            ("Height max", "height.max", 2.24 if kind == "soj" else (0.88 if kind == "sotfl" else 1.75), None),
        ]
        return base

    if kind in ("son", "dfn"):
        if kind == "son":
            base = [
                ("Lead count", "leadCount", 14, None),
                ("Pitch (e)", "pitch", 0.4, None),
                ("Body width nom", "bodyWidth.nom", 2.9, None),
                ("Body width min", "bodyWidth.min", 2.8, None),
                ("Body width max", "bodyWidth.max", 3.0, None),
                ("Body length nom", "bodyLength.nom", 2.9, None),
                ("Body length min", "bodyLength.min", 2.8, None),
                ("Body length max", "bodyLength.max", 3.0, None),
                ("Lead length min", "leadLength.min", 0.2, None),
                ("Lead length max", "leadLength.max", 0.4, None),
                ("Lead width min", "leadWidth.min", 0.15, None),
                ("Lead width max", "leadWidth.max", 0.25, None),
                ("Pull back (nom)", "pullBack.nom", 0.0, None),
                ("Height max", "height.max", 0.8, None),
            ]
            base += [
                ("Thermal pad width nom", "tabWidth.nom", 1.7, None),
                ("Thermal pad width min", "tabWidth.min", 1.6, None),
                ("Thermal pad width max", "tabWidth.max", 1.8, None),
                ("Thermal pad length nom", "tabLength.nom", 2.3, None),
                ("Thermal pad length min", "tabLength.min", 2.2, None),
                ("Thermal pad length max", "tabLength.max", 2.4, None),
            ]
            return base

        # DFN defaults
        base = []
        if kind == "dfn":
            base.append(("Component type", "componentType", "capacitor", ["capacitor", "capacitor_polarized", "crystal", "diode", "diode_non_polarized", "fuse", "inductor", "led", "resistor", "transistor"]))
        base += [
            ("Lead count", "leadCount", 2, [2, 3, 4] if kind == "dfn" else None),
            ("Pitch (e)", "pitch", 0.0, None),
            ("Body length nom", "bodyLength.nom", 2.0, None),
            ("Body length min", "bodyLength.min", 1.8, None),
            ("Body length max", "bodyLength.max", 2.2, None),
            ("Body width nom", "bodyWidth.nom", 1.6, None),
            ("Body width min", "bodyWidth.min", 1.4, None),
            ("Body width max", "bodyWidth.max", 1.8, None),
            ("Lead length min", "leadLength.min", 0.4, None),
            ("Lead length max", "leadLength.max", 0.8, None),
            ("Lead width min", "leadWidth.min", 1.4, None),
            ("Lead width max", "leadWidth.max", 1.8, None),
            ("Pull back (nom)", "pullBack.nom", 0.0, None),
            ("Height max", "height.max", 1.0, None),
        ]
        if kind == "dfn":
            base += [
                ("Pitch along length (e1)", "pitch1", 1.4, None),
                ("Large pad offset (e2)", "pitch2", 0.0, None),
                ("Large pad width nom", "largePadWidth.nom", 1.2, None),
                ("Large pad width min", "largePadWidth.min", 1.0, None),
                ("Large pad width max", "largePadWidth.max", 1.4, None),
                ("Large pad length nom", "largePadLength.nom", 1.8, None),
                ("Large pad length min", "largePadLength.min", 1.6, None),
                ("Large pad length max", "largePadLength.max", 2.0, None),
            ]
        return base

    if kind in ("qfp", "cqfp"):
        return [
            ("Pitch", "pitch", 0.5, None),
            ("Row count", "rowCount", 16, None),
            ("Column count", "columnCount", 16, None),
            ("Row span nom", "rowSpan.nom", 12.0, None),
            ("Row span min", "rowSpan.min", 11.9, None),
            ("Row span max", "rowSpan.max", 12.1, None),
            ("Column span nom", "columnSpan.nom", 12.0, None),
            ("Column span min", "columnSpan.min", 11.9, None),
            ("Column span max", "columnSpan.max", 12.1, None),
            ("Body width nom", "bodyWidth.nom", 10.0, None),
            ("Body length nom", "bodyLength.nom", 10.0, None),
            ("Lead length nom", "leadLength.nom", 0.6, None),
            ("Lead length min", "leadLength.min", 0.5, None),
            ("Lead length max", "leadLength.max", 0.7, None),
            ("Lead width nom", "leadWidth.nom", 0.22, None),
            ("Lead width min", "leadWidth.min", 0.17, None),
            ("Lead width max", "leadWidth.max", 0.27, None),
            ("Height max", "height.max", 1.6, None),
            ("Standoff min (A1)", "standoff.min", 0.1, None),
        ]

    if kind == "qfn":
        return [
            ("Pitch", "pitch", 0.5, None),
            ("Row count", "rowCount", 16, None),
            ("Column count", "columnCount", 16, None),
            ("Body width nom", "bodyWidth.nom", 9.0, None),
            ("Body width min", "bodyWidth.min", 8.9, None),
            ("Body width max", "bodyWidth.max", 9.1, None),
            ("Body length nom", "bodyLength.nom", 9.0, None),
            ("Body length min", "bodyLength.min", 8.9, None),
            ("Body length max", "bodyLength.max", 9.1, None),
            ("Lead length nom", "leadLength.nom", 0.4, None),
            ("Lead length min", "leadLength.min", 0.3, None),
            ("Lead length max", "leadLength.max", 0.5, None),
            ("Lead width nom", "leadWidth.nom", 0.25, None),
            ("Lead width min", "leadWidth.min", 0.18, None),
            ("Lead width max", "leadWidth.max", 0.30, None),
            ("Height max", "height.max", 1.0, None),
            ("Thermal pad width nom", "tabWidth.nom", 0.0, None),
            ("Thermal pad width min", "tabWidth.min", 0.0, None),
            ("Thermal pad width max", "tabWidth.max", 0.0, None),
            ("Thermal pad length nom", "tabLength.nom", 0.0, None),
            ("Thermal pad length min", "tabLength.min", 0.0, None),
            ("Thermal pad length max", "tabLength.max", 0.0, None),
        ]

    if kind == "pqfn":
        return [
            ("Pitch", "pitch", 0.5, None),
            ("Row count", "rowCount", 10, None),
            ("Column count", "columnCount", 10, None),
            ("Body width nom", "bodyWidth.nom", 7.0, None),
            ("Body width min", "bodyWidth.min", 6.9, None),
            ("Body width max", "bodyWidth.max", 7.1, None),
            ("Body length nom", "bodyLength.nom", 7.0, None),
            ("Body length min", "bodyLength.min", 6.9, None),
            ("Body length max", "bodyLength.max", 7.1, None),
            ("Lead length nom", "leadLength.nom", 0.4, None),
            ("Lead length min", "leadLength.min", 0.3, None),
            ("Lead length max", "leadLength.max", 0.5, None),
            ("Lead width nom", "leadWidth.nom", 0.25, None),
            ("Lead width min", "leadWidth.min", 0.18, None),
            ("Lead width max", "leadWidth.max", 0.30, None),
            ("Pull back (nom)", "pullBack.nom", 0.1, None),
            ("Height max", "height.max", 1.0, None),
            ("Thermal pad width nom", "tabWidth.nom", 0.0, None),
            ("Thermal pad width min", "tabWidth.min", 0.0, None),
            ("Thermal pad width max", "tabWidth.max", 0.0, None),
            ("Thermal pad length nom", "tabLength.nom", 0.0, None),
            ("Thermal pad length min", "tabLength.min", 0.0, None),
            ("Thermal pad length max", "tabLength.max", 0.0, None),
        ]

    if kind == "bga":
        return [
            ("Balls", "ballType", "collapsing", ["collapsing", "non-collapsing"]),
            ("Row count", "rowCount", 10, None),
            ("Column count", "columnCount", 10, None),
            ("Pitch", "pitch", 0.8, None),
            ("Lead (ball) diameter nom", "leadDiameter.nom", 0.4, None),
            ("Body width nom", "bodyWidth.nom", 10.0, None),
            ("Body width min", "bodyWidth.min", 9.8, None),
            ("Body width max", "bodyWidth.max", 10.2, None),
            ("Body length nom", "bodyLength.nom", 10.0, None),
            ("Body length min", "bodyLength.min", 9.8, None),
            ("Body length max", "bodyLength.max", 10.2, None),
            ("Height max", "height.max", 1.0, None),
        ]

    if kind == "cae":
        return (
            [
                ("Lead length nom", "leadLength.nom", 3.4, None),
                ("Lead length min", "leadLength.min", 3.3, None),
                ("Lead length max", "leadLength.max", 3.5, None),
            ]
            + [
                ("Lead width nom", "leadWidth.nom", 1.2, None),
                ("Lead width min", "leadWidth.min", 1.0, None),
                ("Lead width max", "leadWidth.max", 1.4, None),
            ]
            + [("Lead space", "leadSpace.nom", 4.6, None)]
            + [
                ("Body width nom", "bodyWidth.nom", 10.3, None),
                ("Body width min", "bodyWidth.min", 10.1, None),
                ("Body width max", "bodyWidth.max", 10.5, None),
            ]
            + [
                ("Body length nom", "bodyLength.nom", 10.3, None),
                ("Body length min", "bodyLength.min", 10.1, None),
                ("Body length max", "bodyLength.max", 10.5, None),
            ]
            + [
                ("Height max", "height.max", 10.8, None),
                ("Diameter", "bodyDiameter.nom", 10.0, None),
                ("Chamfer", "chamfer", "", None),
            ]
        )

    if kind in ("chip", "molded", "sodfl"):
        base: List[FieldSpec] = []
        if kind == "chip":
            base.append(("Component type", "componentType", "CAPC", ["CAPC", "RESC", "LEDC", "DIOC", "FUSC", "BEADC", "THRMC", "VARC", "INDC"]))
        if kind == "molded":
            base.append(
                (
                    "Component type",
                    "componentType",
                    "capacitor",
                    [
                        "capacitor",
                        "capacitor_polarized",
                        "diode",
                        "diode_non_polarized",
                        "fuse",
                        "inductor",
                        "inductor_precision",
                        "led",
                        "resistor",
                    ],
                )
            )
            base += [
                ("Lead span nom", "leadSpan.nom", 5.075, None),
                ("Lead span min", "leadSpan.min", 4.8, None),
                ("Lead span max", "leadSpan.max", 5.35, None),
            ]
        if kind == "sodfl":
            base += [
                ("Lead span nom", "leadSpan.nom", 5.2, None),
                ("Lead span min", "leadSpan.min", 5.05, None),
                ("Lead span max", "leadSpan.max", 5.35, None),
            ]
        base += [
            ("Body length nom", "bodyLength.nom", 4.25 if kind == "sodfl" else (4.275 if kind == "molded" else 2.0), None),
            ("Body length min", "bodyLength.min", 4.15 if kind == "sodfl" else (3.95 if kind == "molded" else 1.9), None),
            ("Body length max", "bodyLength.max", 4.35 if kind == "sodfl" else (4.6 if kind == "molded" else 2.1), None),
            ("Body width nom", "bodyWidth.nom", 2.6 if kind == "sodfl" else (2.575 if kind == "molded" else 1.25), None),
            ("Body width min", "bodyWidth.min", 2.5 if kind == "sodfl" else (2.25 if kind == "molded" else 1.15), None),
            ("Body width max", "bodyWidth.max", 2.7 if kind == "sodfl" else (2.9 if kind == "molded" else 1.35), None),
            ("Lead length nom", "leadLength.nom", 0.975 if kind == "sodfl" else (1.125 if kind == "molded" else 0.35), None),
            ("Lead length min", "leadLength.min", 0.75 if kind == "sodfl" else (0.75 if kind == "molded" else 0.2), None),
            ("Lead length max", "leadLength.max", 1.2 if kind == "sodfl" else (1.5 if kind == "molded" else 0.5), None),
            ("Height max", "height.max", 1.0 if kind == "sodfl" else (1.05 if kind == "molded" else 1.0), None),
        ]
        if kind == "molded":
            base += [
                ("Lead width nom", "leadWidth.nom", 1.25, None),
                ("Lead width min", "leadWidth.min", 0.95, None),
                ("Lead width max", "leadWidth.max", 1.65, None),
            ]
        if kind == "sodfl":
            base += [
                ("Lead width nom", "leadWidth.nom", 1.35, None),
                ("Lead width min", "leadWidth.min", 1.25, None),
                ("Lead width max", "leadWidth.max", 1.45, None),
            ]
        return base

    if kind == "radial":
        return [
            ("Lead span nom", "leadSpan.nom", 2.54, None),
            ("Lead diameter nom", "leadDiameter.nom", 0.6, None),
            ("Lead diameter max", "leadDiameter.max", 0.65, None),
            ("Body diameter nom", "bodyDiameter.nom", 5.0, None),
            ("Height max", "height.max", 7.0, None),
        ]

    if kind == "dip":
        return [
            ("Lead count", "leadCount", 8, None),
            ("Pitch", "pitch", 2.54, None),
            ("Lead span nom", "leadSpan.nom", 7.62, None),
            ("Lead diameter nom", "leadDiameter.nom", 0.5, None),
            ("Lead diameter max", "leadDiameter.max", 0.6, None),
            ("Body width nom", "bodyWidth.nom", 6.35, None),
            ("Body length nom", "bodyLength.nom", 9.8, None),
            ("Height max", "height.max", 5.08, None),
        ]

    if kind == "mounting_hole":
        return [
            ("Hole diameter", "holeDiameter", 3.2, None),
            ("Pad diameter", "padDiameter", 6.0, None),
        ]

    if kind == "bridge":
        return [
            ("Pad width", "padWidth", 1.0, None),
            ("Pad height", "padHeight", 1.0, None),
        ]

    # Fallback to SOIC schema
    return schema_for_kind("soic")


def _set_nested(obj: Dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    cur: Dict[str, Any] = obj
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value


def _grid_letter(row: int) -> str:
    """JEDEC row names skip I, O, Q, S, X and Z and continue at AA."""
    alphabet = "ABCDEFGHJKLMNPRTUVWY"
    result = ""
    while row:
        row, digit = divmod(row - 1, len(alphabet))
        result = alphabet[digit] + result
    return result


def element_from_fields(*, kind: str, density: str, name: str, fields: Dict[str, Any], calculation: str = "minmax") -> Dict[str, Any]:
    """
    Build an element dict compatible with the pattern builders.

    calculation: "minmax" (the formula of IPC-7351B, with the tolerances of the maker: what we use) or "nominal" (nominal sizes and their own goals, a recommendation of PCB Libraries).
    """
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    settings["densityLevel"] = (density or "N").strip().upper() or "N"
    fields = dict(fields or {})
    settings["calculation"] = "nominal" if "nominal" in (str(calculation), str(fields.pop("calculation", ""))) else "minmax"

    # Some builders assume this exists
    try:
        settings["ball"]["collapsible"] = str((fields or {}).get("ballType", "collapsing")) != "non-collapsing"
    except Exception:
        pass

    housing: Dict[str, Any] = {"polarized": True}
    for path, val in (fields or {}).items():
        _set_nested(housing, path, val)

    def _ensure_range_dict(key: str, *, default_nom: float = 0.0) -> None:
        """
        Normalize housing[key] into a {min, nom, max} dict when possible.

        Some older saved states / external callers may provide a plain float for fields that
        quad-family generators expect to be dicts (e.g. rowSpan/columnSpan for QFP/CQFP).
        """
        try:
            v = housing.get(key)
        except Exception:
            v = None
        if isinstance(v, dict):
            # Ensure required keys exist.
            try:
                if "nom" not in v:
                    v["nom"] = v.get("max", v.get("min", default_nom))
                if "min" not in v:
                    v["min"] = v.get("nom", default_nom)
                if "max" not in v:
                    v["max"] = v.get("nom", default_nom)
            except Exception:
                pass
            return
        if isinstance(v, (int, float)):
            fv = float(v)
            housing[key] = {"min": fv, "nom": fv, "max": fv}
            return

    def _ensure_max_dict(key: str, *, default_max: float = 0.0) -> None:
        """
        Normalize housing[key] into a {max} dict when possible (used by many builders).
        """
        try:
            v = housing.get(key)
        except Exception:
            v = None
        if isinstance(v, dict):
            try:
                if "max" not in v:
                    v["max"] = v.get("nom", v.get("min", default_max))
            except Exception:
                pass
            return
        if isinstance(v, (int, float)):
            housing[key] = {"max": float(v)}
            return

    # Oscillator special mapping: variant -> boolean flags
    if kind == "oscillator":
        variant = str(fields.get("variant", "corner-concave")).strip().lower()
        for k in ("corner-concave", "side-concave", "side-flat"):
            housing.pop(k, None)
        if variant in ("corner-concave", "side-concave", "side-flat"):
            housing[variant] = True

    # Force CAE to 2 leads
    if kind == "cae":
        housing["leadCount"] = 2
        housing["cae"] = True

    # Build pins
    lead_count = int(housing.get("leadCount", 0) or 0)
    is_grid = kind in ("bga", "cga", "lga")
    is_quad = kind in ("qfp", "qfn", "pqfn", "cqfp", "plcc", "lcc")
    letters = {}
    if is_grid and ("rowCount" in housing and "columnCount" in housing):
        row_count = int(housing["rowCount"])
        col_count = int(housing["columnCount"])
        letters = {i: _grid_letter(i) for i in range(1, row_count + 1)}
        pins = {f"{letters[row]}{col}": {} for row in range(1, row_count + 1) for col in range(1, col_count + 1)}
        lead_count = row_count * col_count
    elif is_quad and ("rowCount" in housing and "columnCount" in housing):
        row_count = int(housing["rowCount"])
        col_count = int(housing["columnCount"])
        lead_count = 2 * (row_count + col_count)
        pins = {str(i): {} for i in range(1, lead_count + 1)}
    else:
        if lead_count <= 0:
            lead_count = 1
        pins = {str(i): {} for i in range(1, lead_count + 1)}

    # For two-pin families, derive leadSpan/leadWidth if absent using body ranges
    two_pin_kinds = {"chip", "cae", "molded", "sodfl"}
    if kind in two_pin_kinds:
        bw_obj = housing.get("bodyWidth")
        bl_obj = housing.get("bodyLength")
        if "leadWidth" not in housing or not isinstance(housing.get("leadWidth"), dict):
            if isinstance(bw_obj, dict):
                mn = bw_obj.get("min", bw_obj.get("nom", bw_obj.get("max", 0.0)))
                mx = bw_obj.get("max", bw_obj.get("nom", bw_obj.get("min", 0.0)))
                housing["leadWidth"] = {"min": mn, "max": mx}
            elif isinstance(bw_obj, (int, float)):
                housing["leadWidth"] = {"min": float(bw_obj), "max": float(bw_obj)}
        if "leadSpan" not in housing or not isinstance(housing.get("leadSpan"), dict):
            if isinstance(bl_obj, dict):
                nom = bl_obj.get("nom", bl_obj.get("max", bl_obj.get("min", 0.0)))
                mn = bl_obj.get("min", nom)
                mx = bl_obj.get("max", nom)
                housing["leadSpan"] = {"min": mn, "nom": nom, "max": mx}
            elif isinstance(bl_obj, (int, float)):
                housing["leadSpan"] = {"min": float(bl_obj), "nom": float(bl_obj), "max": float(bl_obj)}
        lead_count = max(lead_count, 2)

    # Set polarized flag for chips based on component type
    if kind == "chip":
        comp_type = housing.get("componentType", "CAPC")
        housing["polarized"] = comp_type in ("LEDC", "DIOC")

    # Normalize quad-family range fields that generators expect as dicts.
    # (Defensive: prevents crashes if persisted state or external callers provide floats.)
    if kind in ("qfp", "cqfp"):
        _ensure_range_dict("rowSpan", default_nom=0.0)
        _ensure_range_dict("columnSpan", default_nom=0.0)
        _ensure_max_dict("height", default_max=0.0)
        _ensure_range_dict("leadLength", default_nom=0.0)
        _ensure_range_dict("leadWidth", default_nom=0.0)

    element = {
        "name": (name or "").strip(),
        "housing": housing,
        "pins": pins,
        "gridLetters": letters,
        "library": {"pattern": settings},
    }
    return element


def compute_auto_name(*, kind: str, density: str, name: str, fields: Dict[str, Any], calculation: str = "minmax") -> str:
    """
    Compute the auto-generated footprint name for the current inputs.
    """
    element = element_from_fields(kind=kind, density=density, name=name, fields=fields, calculation=calculation)
    # Avoid generating files; just build to derive name
    pat = build_pattern(kind, element)
    return str(getattr(pat, "name", "") or "")

