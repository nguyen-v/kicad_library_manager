import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict

from .pattern.common import naming, thermal
from .pattern.qeda_pattern import QedaPattern
from .kicad_writer import write_kicad_mod


DEFAULT_SETTINGS = {
    'style': 'default',
    'densityLevel': 'N',
    'calculation': 'minmax',        # the formula of IPC-7351B, with the tolerances of the maker; or 'nominal': nominal sizes with goals of their own (pattern/common/goals.py)
    'decimals': 3,
    'polarityMark': 'dot',
    'preferManufacturer': True,
    'smoothPadCorners': False,
    'tolerance': {
        'default': 0.1,
        'fabrication': 0.1,
        'placement': 0.1,
    },
    'clearance': {
        'padToSilk': 0.2,
        'silkToPad': 0.2,  # KiCad silk_pad_clearance
        'padToPad': 0.2,
        'padToMask': 0.0,
        'leadToHole': 0.1,
    },
    'ratio': {
        'padToHole': 1.5,
        'cornerToWidth': 0.25,
    },
    'minimum': {
        'ringWidth': 0.2,
        'holeDiameter': 0.2,
        'maskWidth': 0.2,
        'spaceForIron': 0,
    },
    'maximum': {
        'cornerRadius': 0.2,
    },
    'lineWidth': {
        'default': 0.2,
        'silkscreen': 0.12,
        'assembly': 0.1,
        'courtyard': 0.05,
    },
    'fontSize': {
        'default': 1,
        'refDes': 1.2,
        'value': 1,
    },
    'ball': {
        'collapsible': True,
    },
}


def build_pattern(kind: str, element: Dict[str, Any]) -> QedaPattern:
    settings = element.get('library', {}).get('pattern', DEFAULT_SETTINGS)
    decimals = settings.get('decimals', 3)
    given = str(element.get("name") or "").strip()              # a name from the user wins
    housing = element.get("housing") or {}
    kind = kind.lower()
    if kind == "oscillator" and (housing.get("side-concave") or housing.get("side-flat")):
        kind = "oscillator_side"                                # forms that were saved before the two were separate
    if kind == "sot89_5":
        housing["leadCount"] = 5
    named = "sot89" if kind == "sot89_5" else kind
    level = settings.get("densityLevel", "N")
    pattern = QedaPattern(settings=settings, decimals=decimals, name=given or naming.name(named, housing, level))
    pattern.description, pattern.tags = naming.describe(named, housing, level)
    # route to builder dynamically (import relative to this package)
    from importlib import import_module
    mod_name = f"{__package__}.pattern.default.{kind}"
    try:
        mod = import_module(mod_name)
        build = getattr(mod, 'build')
    except Exception as e:
        raise ValueError(f'Unsupported kind: {kind} ({e})')
    build(pattern, element)
    if kind in thermal.KINDS:
        thermal.finish(pattern, housing)
    if given:
        pattern.name = given
    return pattern


def generate_footprint(kind: str, element: Dict[str, Any], out_dir: str, *, with_model: bool = False) -> str:
    pattern = build_pattern(kind, element)
    # Allow UI to override the auto-generated description.
    description = element.get("description") or element.get("description_override") or getattr(pattern, 'description', None)
    tags = getattr(pattern, 'tags', None)
    if not pattern.name or any(c in pattern.name for c in '/\\:\"\n\r\0'):
        raise ValueError("A footprint name must be a single valid file name.")
    model = None
    if with_model:
        from .step_model import generate_model
        model = generate_model(kind, element["housing"], pattern)
    content = write_kicad_mod(pattern.name, pattern.shapes, pattern.type, pattern.decimals,
                              model=model, descr=description, tags=tags)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    out_path = os.path.join(out_dir, f"{pattern.name}.kicad_mod")
    # Atomic write (avoids partially-written files on overwrite).
    tmp_path = ""
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=f".{pattern.name}.", suffix=".kicad_mod.tmp", dir=out_dir)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_path, out_path)
        tmp_path = ""
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except Exception:
                pass
    return out_path


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Generate KiCad .kicad_mod footprint (IPC-7351)')
    parser.add_argument('--kind', required=True, help='Footprint kind, e.g., soic, sot23, bga')
    parser.add_argument('--element', required=True, help='JSON file describing element and housing')
    parser.add_argument('--out', default='./kicad/footprints', help='Output directory (.pretty) or path')
    parser.add_argument('--step', action='store_true', help='Embed a coloured STEP model in the footprint')
    args = parser.parse_args()

    with open(args.element, 'r', encoding='utf-8') as f:
        element = json.load(f)
    path = generate_footprint(args.kind, element, args.out, with_model=args.step)
    print(path)

