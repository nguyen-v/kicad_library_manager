from __future__ import annotations

import os
from dataclasses import dataclass
from math import ceil, sqrt
from typing import Dict, Optional

from . import goals


@dataclass
class Range:
    min: float
    max: float
    nom: Optional[float] = None


def _density_value(map_: Dict[str, float], density: str) -> float:
    return map_[density]


# KiCad's embedded Python environment may have stdout/stderr in a state where printing
# raises `OSError: [Errno 9] Bad file descriptor`. This module historically had many
# debug `print(...)` statements; make them safe and disabled by default.
#
# Enable by setting KICAD_LIBRARY_MANAGER_FPGEN_DEBUG=1 in the environment.
import builtins as _builtins  # noqa: E402

_DEBUG = bool(str(os.environ.get("KICAD_LIBRARY_MANAGER_FPGEN_DEBUG", "")).strip())


def _safe_print(*args, **kwargs) -> None:  # noqa: ANN001
    if not _DEBUG:
        return
    try:
        _builtins.print(*args, **kwargs)
    except OSError:
        return
    except Exception:
        return


# Override module-local `print` used by legacy debug statements.
print = _safe_print  # type: ignore[assignment]


def _round(x: float, step: float) -> float:
    return round(x / step) * step if step else x


def _ceil_to(x: float, step: float) -> float:
    return ceil(x / step) * step if step else x


def nominal(pattern: dict) -> bool:
    """Which of the two ways to calculate: with the tolerances of the maker, as IPC-7351B has it (the default), or from the nominal sizes."""
    return pattern['settings'].get('calculation', 'minmax') == 'nominal'


def middle(value, fallback: float = 0.0) -> float:
    """the nominal size of a field, or the middle of its range"""
    if not isinstance(value, dict):
        return float(value or fallback)
    if value.get('nom') is not None:
        return float(value['nom'])
    ends = [float(value[k]) for k in ('min', 'max') if value.get(k) is not None]
    return sum(ends) / len(ends) if ends else fallback


def _span(params: dict, value, back: float = 0.0) -> None:
    """the size over both rows of leads, less what they are set back from the edge on each side"""
    params['Lmin'], params['Lmax'], params['Lnom'] = value['min'] - 2 * back, value['max'] - 2 * back, middle(value) - 2 * back


def _set_back(params: dict, housing: dict) -> None:
    back = middle(housing.get('pullBack'))
    for k in ('Lmin', 'Lmax', 'Lnom'):
        params[k] -= 2 * back


def _aim(pattern: dict, params: dict, family: str, size: float | None = None, density: str | None = None) -> dict:
    """the goals of a lead form, put where the formula wants them"""
    goal = goals.look(family, density or pattern['settings']['densityLevel'], size, 'nominal' if nominal(pattern) else 'minmax')
    toe, heel = pattern.get('toe', goal.toe), pattern.get('heel', goal.heel)
    params['Jt'], params['Jh'] = (heel, toe) if goal.inward else (toe, heel)
    params['Js'], params['courtyard'] = pattern.get('side', goal.side), goal.courtyard
    if not nominal(pattern):
        pattern['sizeRoundoff'] = 0.05
    return params


def _limits(ipc: dict, pattern: dict, housing: dict, body: float | None = None, tab: float = 0.0) -> dict:
    """What a pad has to stay clear of: its neighbours, and under the part the other row, the plastic and the thermal pad."""
    ipc['clearance'] = pattern['settings']['clearance']['padToPad']
    if housing.get('pitch'):
        ipc['pitch'] = housing['pitch']
    if nominal(pattern):
        # under a body that lies almost on the board the solder of the heel would be pressed out; every other lead keeps its whole heel
        if body is not None and middle(housing.get('standoff'), STANDOFF) < STANDOFF_LEAST:
            ipc['body'] = body
        if tab:
            ipc['tab'] = tab + 2 * PAD_TO_TAB
    elif body is not None:
        ipc['body'] = body - 0.1
    return ipc


STANDOFF, STANDOFF_LEAST, PAD_TO_TAB = 0.1, 0.03, 0.2


def _ipc7351(params: dict) -> dict:
    if params.get('method') == 'nominal':
        L, T, W = params.get('Lnom', (params['Lmin'] + params['Lmax']) / 2), params['Tnom'], params['Wnom']
        Z, G, X = L + 2 * params['Jt'], L - 2 * T - 2 * params['Jh'], W + 2 * params['Js']
        # how far a lead at the end of the maker's tolerance reaches past its pad: outside, inside, sideways
        swing = sqrt((params['Lmax'] - params['Lmin']) ** 2 + 2 * (params['Tmax'] - params['Tmin']) ** 2)
        middle_gap = (params['Lmin'] + params['Lmax']) / 2 - params['Tmin'] - params['Tmax']
        return {'Zmax': Z, 'Gmin': G, 'Xmax': X, 'nominal': True,
                'loose': (max(0.0, (params['Lmax'] - Z) / 2), max(0.0, (G - (middle_gap - swing / 2)) / 2), max(0.0, (params['Wmax'] - X) / 2))}
    Lmin = params['Lmin']
    Lmax = params['Lmax']
    Ltol = Lmax - Lmin
    Tmin = params['Tmin']
    Tmax = params['Tmax']
    Ttol = Tmax - Tmin
    Wmin = params['Wmin']
    Wmax = params['Wmax']
    Wtol = Wmax - Wmin

    F = params['F']
    P = params['P']
    Jt = params['Jt']
    Jh = params['Jh']
    Js = params['Js']

    Smin = Lmin - 2 * Tmax
    Smax = Lmax - 2 * Tmin
    Stol = Ltol + 2 * Ttol
    StolRms = sqrt(Ltol * Ltol + 2 * Ttol * Ttol)
    SmaxRms = Smax - (Stol - StolRms) / 2

    Cl = Ltol
    Cs = StolRms
    Cw = Wtol

    print(f"Lmin: {Lmin}, Lmax: {Lmax}, Ltol: {Ltol}, Tmin: {Tmin}, Tmax: {Tmax}, Ttol: {Ttol}, Wmin: {Wmin}, Wmax: {Wmax}, Wtol: {Wtol}, F: {F}, P: {P}, Jt: {Jt}, Jh: {Jh}, Js: {Js}, Smin: {Smin}, Smax: {Smax}, Stol: {Stol}, StolRms: {StolRms}, SmaxRms: {SmaxRms}, Cl: {Cl}, Cs: {Cs}, Cw: {Cw}")

    return {
        'Zmax': Lmin + 2 * Jt + sqrt(Cl * Cl + F * F + P * P),
        'Gmin': SmaxRms - 2 * Jh - sqrt(Cs * Cs + F * F + P * P),
        'Xmax': Wmin + 2 * Js + sqrt(Cw * Cw + F * F + P * P),
    }


def _pad(ipc: dict, pattern: dict) -> dict:
    pad_width = (ipc['Zmax'] - ipc['Gmin']) / 2
    pad_height = ipc['Xmax']
    pad_distance = (ipc['Zmax'] + ipc['Gmin']) / 2
    
    print(f"DEBUG _pad: Zmax={ipc['Zmax']:.3f}, Gmin={ipc['Gmin']:.3f}, Xmax={ipc['Xmax']:.3f}")
    print(f"DEBUG _pad: pad_width={pad_width:.3f}, pad_height={pad_height:.3f}, pad_distance={pad_distance:.3f}")

    size_roundoff = pattern.get('sizeRoundoff', 0.05)
    place_roundoff = pattern.get('placeRoundoff', 0.1)
    if ipc.get('nominal'):
        size_roundoff = place_roundoff = 0.01
        pattern['loose'] = tuple(max(a, b) for a, b in zip(pattern.get('loose') or (0, 0, 0), ipc['loose']))
    pad_width_rounded = _round(pad_width, size_roundoff)
    pad_height_rounded = _round(pad_height, size_roundoff)
    pad_distance_rounded = _round(pad_distance, place_roundoff)
    
    print(f"DEBUG _pad: After rounding (size:{size_roundoff}, place:{place_roundoff})")
    print(f"DEBUG _pad: pad_width {pad_width:.3f} -> {pad_width_rounded:.3f}")
    print(f"DEBUG _pad: pad_height {pad_height:.3f} -> {pad_height_rounded:.3f}")
    print(f"DEBUG _pad: pad_distance {pad_distance:.3f} -> {pad_distance_rounded:.3f}")
    
    pad_width = pad_width_rounded
    pad_height = pad_height_rounded
    pad_distance = pad_distance_rounded

    gap = pad_distance - pad_width
    span = pad_distance + pad_width
    trimmed = False

    if 'clearance' in ipc and gap < ipc['clearance']:
        gap = ipc['clearance']
        trimmed = True

    for wall in ('body', 'tab'):
        if wall in ipc and gap < ipc[wall]:
            gap = ipc[wall]
            trimmed = True

    if trimmed:
        pad_width = (span - gap) / 2
        pad_distance = (span + gap) / 2
        pad_distance = _ceil_to(pad_distance, place_roundoff)

    if 'pitch' in ipc and pad_height > (ipc['pitch'] - ipc['clearance']):
        pad_height = ipc['pitch'] - ipc['clearance']
        trimmed = True

    if trimmed and ipc.get('nominal'):
        pattern['trimmed'] = True
    return {
        'width': pad_width,
        'height': pad_height,
        'distance': pad_distance,
        'trimmed': trimmed,
    }


def _params(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    return {
        'Tmin': housing['leadLength']['min'],
        'Tmax': housing['leadLength']['max'],
        'Wmin': housing['leadWidth']['min'],
        'Wmax': housing['leadWidth']['max'],
        'Tnom': middle(housing['leadLength']),
        'Wnom': middle(housing['leadWidth']),
        'method': 'nominal' if nominal(pattern) else 'minmax',
        'F': settings['tolerance']['fabrication'],
        'P': settings['tolerance']['placement'],
        'courtyard': pattern.get('courtyard', {'M': 0.5, 'N': 0.25, 'L': 0.12}[settings['densityLevel']]),
    }


def _choose_preferred(pad: dict, pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    if settings.get('preferManufacturer'):
        if 'padWidth' in housing:
            pad['width'] = housing['padWidth']
            if 'padSpace' in housing:
                pad['distance'] = housing['padSpace'] + housing['padWidth']
            if 'padSpan' in housing:
                pad['distance'] = housing['padSpan'] - housing['padWidth']
        if 'padWidth1' in housing:
            pad['width1'] = housing['padWidth1']
            if 'padSpace' in housing:
                pad['distance1'] = housing['padSpace'] + housing['padWidth1']
            if 'padSpace1' in housing:
                pad['distance1'] = housing['padSpace1'] + housing['padWidth1']
            if 'padSpan' in housing:
                pad['distance1'] = housing['padSpan'] - housing['padWidth1']
            if 'padSpan1' in housing:
                pad['distance1'] = housing['padSpan1'] - housing['padWidth1']
        if 'padWidth2' in housing:
            pad['width2'] = housing['padWidth2']
            if 'padSpace' in housing:
                pad['distance2'] = housing['padSpace'] + housing['padWidth2']
            if 'padSpace2' in housing:
                pad['distance2'] = housing['padSpace2'] + housing['padWidth2']
            if 'padSpan' in housing:
                pad['distance2'] = housing['padSpan'] - housing['padWidth2']
            if 'padSpan2' in housing:
                pad['distance2'] = housing['padSpan2'] - housing['padWidth2']

        if 'padHeight' in housing:
            pad['height'] = housing['padHeight']
        if 'padHeight1' in housing:
            pad['height1'] = housing['padHeight1']
        if 'padHeight2' in housing:
            pad['height2'] = housing['padHeight2']

        if 'padDistance' in housing:
            pad['distance'] = housing['padDistance']
        if 'padDistance1' in housing:
            pad['distance1'] = housing['padDistance1']
        if 'padDistance2' in housing:
            pad['distance2'] = housing['padDistance2']

        if 'holeDiameter' in housing:
            pad['hole'] = housing['holeDiameter']
    return pad


def _gullwing(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    pitch = housing['pitch']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), 'sop', pitch)
    
    # IPC-7351 Gullwing packages: pitch-based toe/heel/side/courtyard per user table
    if pitch > 1.00:
        # Pitch > 1.00 mm
        toes = {'L': 0.30, 'N': 0.35, 'M': 0.40}
        heels = {'L': 0.40, 'N': 0.45, 'M': 0.50}
        sides = {'L': 0.05, 'N': 0.06, 'M': 0.07}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.80:
        # Pitch > 0.80 and <= 1.00 mm
        toes = {'L': 0.25, 'N': 0.30, 'M': 0.35}
        heels = {'L': 0.35, 'N': 0.40, 'M': 0.45}
        sides = {'L': 0.04, 'N': 0.05, 'M': 0.06}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.65:
        # Pitch > 0.65 and <= 0.80 mm
        toes = {'L': 0.20, 'N': 0.25, 'M': 0.30}
        heels = {'L': 0.30, 'N': 0.35, 'M': 0.40}
        sides = {'L': 0.03, 'N': 0.04, 'M': 0.05}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.50:
        # Pitch > 0.50 and <= 0.65 mm
        toes = {'L': 0.15, 'N': 0.20, 'M': 0.25}
        heels = {'L': 0.25, 'N': 0.30, 'M': 0.35}
        sides = {'L': 0.01, 'N': 0.02, 'M': 0.03}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.40:
        # Pitch > 0.40 and <= 0.50 mm
        toes = {'L': 0.10, 'N': 0.15, 'M': 0.20}
        heels = {'L': 0.20, 'N': 0.25, 'M': 0.30}
        sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    else:
        # Pitch <= 0.40 mm
        toes = {'L': 0.10, 'N': 0.15, 'M': 0.20}
        heels = {'L': 0.20, 'N': 0.25, 'M': 0.30}
        sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Jh'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    params['courtyard'] = courtyard
    # Round to 0.05 mm grid for pad sizes per table note
    pattern['sizeRoundoff'] = 0.05
    return params


def _flatlead(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), 'flat')
    toes = {'M': 0.3, 'N': 0.2, 'L': 0.1}
    heels = {'M': 0.0, 'N': 0.0, 'L': 0.0}
    sides = {'M': 0.05, 'N': 0.0, 'L': -0.05}
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Jh'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    # IPC-7351 Table 3-22: smaller courtyard for SODFL/SOTFL; round-off 0.05
    params['courtyard'] = {'M': 0.20, 'N': 0.15, 'L': 0.10}[settings['densityLevel']]
    pattern['sizeRoundoff'] = 0.05
    return params


def _sotfl_flatlead(pattern: dict, housing: dict) -> dict:
    """SOTFL-specific flatlead parameters with custom density values"""
    settings = pattern['settings']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), 'flat')
    # Custom density parameters for SOTFL as specified by user
    toes = {'M': 0.3, 'N': 0.2, 'L': 0.1}
    heels = {'M': 0.0, 'N': 0.0, 'L': 0.0}
    sides = {'M': 0.05, 'N': 0.0, 'L': 0.0}
    courtyard_values = {'M': 0.4, 'N': 0.2, 'L': 0.1}
    
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Jh'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    params['courtyard'] = courtyard_values[settings['densityLevel']]
    pattern['sizeRoundoff'] = 0.05
    return params


def _jlead(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), 'jlead')
    toes = {'M': 0.1, 'N': 0.0, 'L': -0.1}
    heels = {'M': 0.55, 'N': 0.35, 'L': 0.15}
    sides = {'M': 0.05, 'N': 0.03, 'L': 0.01}
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Jh'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    params['courtyard'] = {'M': 0.50, 'N': 0.25, 'L': 0.10}[settings['densityLevel']]
    pattern['sizeRoundoff'] = 0.05
    return params


def _soj_jlead(pattern: dict, housing: dict) -> dict:
    """SOJ-specific J-lead parameters with custom density values"""
    settings = pattern['settings']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), 'jlead')
    # Custom density parameters for SOJ as specified by user
    toes = {'M': 0.1, 'N': 0.0, 'L': 0.0}
    heels = {'M': 0.55, 'N': 0.35, 'L': 0.15}
    sides = {'M': 0.05, 'N': 0.03, 'L': 0.01}
    courtyard_values = {'M': 0.4, 'N': 0.2, 'L': 0.1}
    
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Jh'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    params['courtyard'] = courtyard_values[settings['densityLevel']]
    pattern['sizeRoundoff'] = 0.05
    return params


def _llead(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), 'inward_l', housing['pitch'])
    toes = {'M': 0.1, 'N': 0.0, 'L': -0.1}
    heels = {'M': 0.55, 'N': 0.35, 'L': 0.15}
    sides = {'M': 0.01, 'N': -0.02, 'L': -0.04}
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Jh'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    return params


def _nolead(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    if nominal(pattern):
        if housing.get('bottom') or middle(housing.get('pullBack')):        # no metal at the side of the body, so there is no fillet to aim for
            return _aim(pattern, _params(pattern, housing), 'bottom', middle(housing.get('bodyLength')))
        return _aim(pattern, _params(pattern, housing), 'nolead')
    # Check if pullBack exists AND is non-zero
    pullback_value = 0
    if 'pullBack' in housing:
        if isinstance(housing['pullBack'], dict):
            pullback_value = housing['pullBack'].get('nom', 0)
        else:
            pullback_value = housing['pullBack']
    
    if pullback_value != 0:
        # Table 3-18 for pullback no-lead (PSON, QPFN, DFN with pullback)
        periphery = {'M': 0.05, 'N': 0.0, 'L': -0.05}[settings['densityLevel']]
        toe = periphery
        heel = 0.0
        side = periphery
        # Round-off and courtyard per table
        pattern['sizeRoundoff'] = 0.05
    else:
        # DFN/SON/QFN without pullback use periphery per body length thresholds
        # Per user table: periphery A and courtyard depend on body length and density
        bl_nom = 0.0
        try:
            bl_nom = float(housing.get('bodyLength', {}).get('nom', 0.0))
        except Exception:
            bl_nom = 0.0

        dl = settings['densityLevel']
        # Periphery A
        if dl == 'M':
            periphery = 0.05 if bl_nom >= 1.60 else 0.00
        elif dl == 'N':
            periphery = 0.00
        else:  # 'L'
            periphery = 0.00

        toe = periphery
        heel = 0.0
        side = periphery
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('toe', toe)
    params['Jh'] = pattern.get('heel', heel)
    params['Js'] = pattern.get('side', side)
    # Courtyard per table depends on body length
    bl_nom = 0.0
    try:
        bl_nom = float(housing.get('bodyLength', {}).get('nom', 0.0))
    except Exception:
        bl_nom = 0.0
    dl = settings['densityLevel']
    if dl == 'M':
        courtyard = 0.40 if bl_nom >= 1.60 else 0.20
    elif dl == 'N':
        courtyard = 0.20 if bl_nom >= 1.60 else 0.15
    else:  # 'L'
        courtyard = 0.10
    params['courtyard'] = courtyard
    return params


def dual(pattern: dict, housing: dict, option: str) -> dict:
    settings = pattern['settings']
    if option == 'flatlead':
        params = _flatlead(pattern, housing)
    elif option == 'soj':
        params = _jlead(pattern, housing)
    elif option == 'sol':
        params = _llead(pattern, housing)
    elif option == 'sop':
        params = _gullwing(pattern, housing)
    else:
        raise ValueError('Unsupported dual option')

    _span(params, housing['leadSpan'])
    ipc = _limits(_ipc7351(params), pattern, housing, housing['bodyWidth']['nom'] if option == 'sop' else None, middle(housing.get('tabWidth')))
    pad = _pad(ipc, pattern)
    pad['courtyard'] = params['courtyard']
    pad = _choose_preferred(pad, pattern, housing)
    lead_to_pad = (pad['distance'] + pad['width'] - housing['leadSpan']['nom']) / 2
    if lead_to_pad < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad
        pad['width'] += d
        pad['distance'] += d
    return pad


def grid_array(pattern: dict, housing: dict, option: str) -> dict:
    settings = pattern['settings']
    pad_diameter = None  # ensure defined for all branches
    if option == 'bga':
        # IPC-7351 Table 3-17
        collapsible = settings.get('ball', {}).get('collapsible', False)
        dl = settings['densityLevel']
        ld = housing['leadDiameter']
        lead_nom = ld['nom'] if isinstance(ld, dict) else ld
        if collapsible:
            # Reduction below nominal diameter
            factors = {'M': 0.75, 'N': 0.80, 'L': 0.85}
        else:
            # Increase above nominal diameter
            factors = {'M': 1.15, 'N': 1.10, 'L': 1.05}
        pad_diameter = lead_nom * factors[dl]
        if nominal(pattern):
            pad_diameter, ball_courtyard = goals.ball(lead_nom, dl, collapsible)
        # Respect pitch clearance if provided
        pitch = housing.get('pitch')
        if pitch:
            clearance = housing.get('padSpace', settings['clearance']['padToPad'])
            if pad_diameter > pitch - clearance:
                pad_diameter = pitch - clearance
        # Round to 0.05 mm per table note
        pattern['sizeRoundoff'] = 0.01 if nominal(pattern) else 0.05
        pad_diameter = _round(pad_diameter, pattern['sizeRoundoff'])
        courtyard = ball_courtyard if nominal(pattern) else {'M': 2.00, 'N': 1.00, 'L': 0.50}[dl]
    elif option == 'cga':
        # IPC-7351 Table 3-21: Periphery 0.00, round-off 0.05, courtyard 1.00
        pad_diameter = housing['leadDiameter']['nom'] * (1 + goals.COLUMN_SHARE)          # both ways: a pad as wide as the column leaves no room for solder
        pitch = housing.get('pitch', min(housing['horizontalPitch'], housing['verticalPitch']))
        clearance = housing.get('padSpace', settings['clearance']['padToPad'])
        if pad_diameter > pitch - clearance:
            pad_diameter = pitch - clearance
        pattern['sizeRoundoff'] = 0.01 if nominal(pattern) else 0.05
        pad_diameter = _round(pad_diameter, pattern['sizeRoundoff'])
        courtyard = goals.GRID_COURTYARD
    elif option == 'lga':
        # IPC-7351 Table 3-21: Periphery 0.00, round-off 0.05, courtyard 1.00
        clearance = housing.get('padSpace', settings['clearance']['padToPad'])
        rim = 2 * goals.look('bottom', settings['densityLevel'], housing['bodyLength']['nom'], 'nominal' if nominal(pattern) else 'minmax').side
        pad_width = housing['leadLength']['nom'] + rim
        horizontal_pitch = housing.get('horizontalPitch', housing.get('pitch'))
        if pad_width > horizontal_pitch - clearance:
            pad_width = horizontal_pitch - clearance
        lw = housing.get('leadWidth')
        if isinstance(lw, dict):
            lw_nom = lw.get('nom', lw.get('max', lw.get('min', 0)))
        else:
            lw_nom = float(lw or 0)
        pad_height = lw_nom + rim
        vertical_pitch = housing.get('verticalPitch', housing.get('pitch'))
        if pad_height > vertical_pitch - clearance:
            pad_height = vertical_pitch - clearance
        pattern['sizeRoundoff'] = 0.01 if nominal(pattern) else 0.05
        pad_width = _round(pad_width, pattern['sizeRoundoff'])
        pad_height = _round(pad_height, pattern['sizeRoundoff'])
        courtyard = 1.00
    else:
        raise ValueError('Unsupported grid array option')

    pad_width = locals().get('pad_width') or pad_diameter
    pad_height = locals().get('pad_height') or pad_diameter
    pad = {'width': pad_width, 'height': pad_height, 'courtyard': courtyard}
    return _choose_preferred(pad, pattern, housing)


def corner_concave(pattern: dict, housing: dict, span_x: float, span_y: float) -> dict:
    """metal in the four corners: leadLength along x, leadWidth along y; the spans are between the middles of two contacts"""
    level = pattern['settings']['densityLevel']
    params = _params(pattern, housing)
    pattern['sizeRoundoff'] = 0.01
    if nominal(pattern):
        goal = goals.look('corner', level)
        more, move, yard = goal.toe + goal.heel, goal.toe - goal.heel, goal.courtyard
        w, h = round(params['Tnom'] + more, 2), round(params['Wnom'] + more, 2)
        return _choose_preferred({'width': w, 'height': h, 'distance1': round(span_x + move, 2), 'distance2': round(span_y + move, 2), 'courtyard': yard}, pattern, housing)
    out = {'M': 0.20, 'N': 0.15, 'L': 0.10}[level]          # outer periphery; the inner one is 0
    return _choose_preferred({'width': params['Tmax'] + out, 'height': params['Wmax'] + out, 'distance1': span_x + out / 2, 'distance2': span_y + out / 2, 'courtyard': {'M': 0.40, 'N': 0.20, 'L': 0.10}[level]}, pattern, housing)


def son(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    params = _nolead(pattern, housing)
    # IPC-7351 SON (Table 3-16): courtyard and 0.05 mm round-off
    if not nominal(pattern):
        params['courtyard'] = {'M': 0.40, 'N': 0.20, 'L': 0.10}[settings['densityLevel']]
    pattern['sizeRoundoff'] = 0.05
    _span(params, housing['bodyWidth'])
    _set_back(params, housing)
    
    print(f"DEBUG SON: Body Lmin={params['Lmin']:.3f}, Lmax={params['Lmax']:.3f}")
    print(f"DEBUG SON: Lead Tmin={params['Tmin']:.3f}, Tmax={params['Tmax']:.3f}")
    print(f"DEBUG SON: IPC params Jt={params['Jt']:.3f}, Jh={params['Jh']:.3f}, Js={params['Js']:.3f}")
    
    ipc = _ipc7351(params)
    print(f"DEBUG SON: IPC results Zmax={ipc['Zmax']:.3f}, Gmin={ipc['Gmin']:.3f}, Xmax={ipc['Xmax']:.3f}")
    
    # Calculate pad protrusion for verification
    pad_protrusion = (ipc['Zmax'] - params['Lmax']) / 2
    print(f"DEBUG SON: Pad protrusion from body edge = {pad_protrusion:.3f}mm (should be ~{params['Jt']:.3f}mm + tolerances)")
    
    pad = _pad(_limits(ipc, pattern, housing, tab=middle(housing.get('tabWidth'))), pattern)
    if 'leadLength1' in housing:
        dw = housing['leadLength1']['nom'] - housing['leadLength']['nom']
        space = pad['distance'] - pad['width']
        if (space - dw) < settings['clearance']['padToPad']:
            dw = space - settings['clearance']['padToPad']
        pad['width1'] = pad['width'] + dw
    pad['courtyard'] = params['courtyard']
    pad = _choose_preferred(pad, pattern, housing)
    lead_to_pad = (pad['distance'] + pad['width'] - housing['bodyWidth']['nom']) / 2
    if lead_to_pad < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad
        pad['width'] += d
        pad['distance'] += d
    return pad


def _corners(row: dict, column: dict, housing: dict, clearance: float, pattern: dict) -> None:
    """The last pad of a side and the first of the next one meet at the corner of the part: both lose of their heel until they are apart."""
    if not (housing.get('rowCount') and housing.get('columnCount')):
        return
    y = (housing['rowCount'] - 1) / 2 * housing['pitch'] + row['height'] / 2            # outer side of the last pad of a row
    x = (housing['columnCount'] - 1) / 2 * housing['pitch'] + column['height'] / 2
    ends = [(p, p['distance'] - p['width'], p['distance'] + p['width']) for p in (row, column)]
    for step in range(200):
        dx, dy = (ends[0][1] / 2 + step * 0.005) - x, (ends[1][1] / 2 + step * 0.005) - y
        if sqrt(max(dx, 0) ** 2 + max(dy, 0) ** 2) >= clearance - 1e-9:
            break
    if step:
        pattern['trimmed'] = True
        for p, gap, span in ends:
            gap += step * 0.01
            p['width'], p['distance'], p['trimmed'] = round((span - gap) / 2, 4), round((span + gap) / 2, 4), True


def quad(pattern: dict, housing: dict, option: str) -> dict:
    settings = pattern['settings']
    if option == 'qfn':
        params = _nolead(pattern, housing)
        # IPC-7351 QFN courtyard per user table - same as SON
        if not nominal(pattern):
            params['courtyard'] = {'M': 0.40, 'N': 0.20, 'L': 0.10}[settings['densityLevel']]
        pattern['sizeRoundoff'] = 0.05
        _span(params, housing['bodyWidth'])
        _set_back(params, housing)
        row_ipc = _ipc7351(params)
        _span(params, housing['bodyLength'])
        _set_back(params, housing)
        column_ipc = _ipc7351(params)
        row_span = housing['bodyWidth']['nom']
        column_span = housing['bodyLength']['nom']
    elif option == 'qfp':
        params = _gullwing(pattern, housing)
        _span(params, housing['rowSpan'])
        row_ipc = _ipc7351(params)
        _span(params, housing['columnSpan'])
        column_ipc = _ipc7351(params)
        row_span = housing['rowSpan']['nom']
        column_span = housing['columnSpan']['nom']
    else:
        raise ValueError('Unsupported quad option')

    plastic = (lambda key: housing[key]['nom']) if option == 'qfp' else (lambda key: None)
    row_pad = _pad(_limits(row_ipc, pattern, housing, plastic('bodyWidth'), middle(housing.get('tabWidth'))), pattern)
    column_pad = _pad(_limits(column_ipc, pattern, housing, plastic('bodyLength'), middle(housing.get('tabLength'))), pattern)
    if nominal(pattern):
        _corners(row_pad, column_pad, housing, settings['clearance']['padToPad'], pattern)

    pad = {
        'width1': row_pad['width'],
        'height1': row_pad['height'],
        'distance1': row_pad['distance'],
        'width2': column_pad['width'],
        'height2': column_pad['height'],
        'distance2': column_pad['distance'],
        'trimmed': row_pad['trimmed'] or column_pad['trimmed'],
        'courtyard': params['courtyard'],
    }
    pad = _choose_preferred(pad, pattern, housing)
    if pattern['settings'].get('preferManufacturer') and ('padWidth' in housing):
        if 'padSpace1' in housing:
            pad['distance1'] = housing['padSpace1'] + housing['padWidth']
        if 'padSpan1' in housing:
            pad['distance1'] = housing['padSpan1'] - housing['padWidth']
        if 'padSpace2' in housing:
            pad['distance2'] = housing['padSpace2'] + housing['padWidth']
        if 'padSpan2' in housing:
            pad['distance2'] = housing['padSpan2'] - housing['padWidth']

    lead_to_pad1 = (pad['distance1'] + pad['width1'] - row_span) / 2
    lead_to_pad2 = (pad['distance2'] + pad['width2'] - column_span) / 2
    if lead_to_pad1 < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad1
        pad['width1'] += d
        pad['distance1'] += d
        lead_to_pad1 = (pad['distance1'] + pad['width1'] - row_span) / 2
    if lead_to_pad2 < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad2
        pad['width2'] += d
        pad['distance2'] += d
    return pad

def pak(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    # Normalize lead width field for GUI (leadWidth used; map from leadWidth1 if provided)
    if 'leadWidth' not in housing and 'leadWidth1' in housing:
        housing['leadWidth'] = housing['leadWidth1']
    if nominal(pattern):            # with two leads the one in the middle is cut off: the table goes by the pitch of the frame
        params = _aim(pattern, _params(pattern, housing), 'dpak', housing['pitch'] / (2 if housing['leadCount'] == 2 else 1))
    else:
        params = _gullwing(pattern, housing)
    _span(params, housing['leadSpan'])
    lead_pad = _pad(_limits(_ipc7351(params), pattern, housing), pattern)
    if nominal(pattern):
        yard = params['courtyard']
        _aim(pattern, params, 'tab')
        params['courtyard'], params['Tnom'], params['Wnom'] = yard, middle(housing['tabLength']), middle(housing['tabWidth'])

    params['Tmin'] = housing.get('tabLength', housing['tabLength'])['min'] if isinstance(housing.get('tabLength'), dict) else housing.get('tabLength')
    params['Tmax'] = housing.get('tabLength', housing['tabLength'])['max'] if isinstance(housing.get('tabLength'), dict) else housing.get('tabLength')
    params['Wmin'] = housing.get('tabWidth', housing['tabWidth'])['min'] if isinstance(housing.get('tabWidth'), dict) else housing.get('tabWidth')
    params['Wmax'] = housing.get('tabWidth', housing['tabWidth'])['max'] if isinstance(housing.get('tabWidth'), dict) else housing.get('tabWidth')
    tab_ipc = _ipc7351(params)
    tab_pad = _pad(tab_ipc, pattern)

    pad = {
        'width1': lead_pad['width'],
        'height1': lead_pad['height'],
        'distance1': lead_pad['distance'],
        'width2': tab_pad['width'],
        'height2': tab_pad['height'],
        'distance2': tab_pad['distance'],
        'courtyard': params['courtyard'],
    }
    pad = _choose_preferred(pad, pattern, housing)
    lead_to_pad1 = (pad['distance1'] + pad['width1'] - housing['leadSpan']['nom']) / 2
    lead_to_pad2 = (pad['distance2'] + pad['width2'] - housing['leadSpan']['nom']) / 2
    if lead_to_pad1 < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad1
        pad['width1'] += d
        pad['distance1'] += d
    if lead_to_pad2 < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad2
        pad['width2'] += d
        pad['distance2'] += d
    return pad


def two_pin(pattern: dict, housing: dict, option: str = 'chip') -> dict:
    settings = pattern['settings']
    
    def _get_height(h: dict) -> float:
        hv = h.get('height')
        if isinstance(hv, dict):
            if 'max' in hv:
                return hv['max']
            if 'nom' in hv:
                return hv['nom']
            if 'min' in hv:
                return hv['min']
        if isinstance(hv, (int, float)):
            return hv
        return 0.0
    if option != 'radial':
        # For cylindrical parts (e.g., MELF), allow providing only bodyDiameter and bodyLength.nom
        # Do NOT prefill leadWidth/leadSpan here to avoid masking normalization below.
        if 'bodyWidth' not in housing and 'bodyDiameter' in housing:
            housing['bodyWidth'] = housing['bodyDiameter']

    if option == 'chip':
        # IPC-7351 Tables 3-5 and 3-6 for rectangular/square-end chips
        # Updated with length-based ranges per provided table
        bw = housing.get('bodyWidth')
        bl = housing.get('bodyLength')
        bw_nom = bw.get('nom', bw.get('max', bw.get('min', 0.0))) if isinstance(bw, dict) else float(bw or 0.0)
        bl_nom = bl.get('nom', bl.get('max', bl.get('min', 0.0))) if isinstance(bl, dict) else float(bl or 0.0)
        
        # Determine size category based on component length
        if bl_nom > 4.75:  # 2010 & Greater
            toes = {'L': 0.40, 'N': 0.50, 'M': 0.60}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.05
        elif bl_nom > 3.85:  # 1812 & 1825 (Length > 3.85 and <= 4.75 mm)
            toes = {'L': 0.30, 'N': 0.40, 'M': 0.50}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.05
        elif bl_nom > 2.85:  # 1206, 1210 & 0612 (Length > 2.85 and <= 3.85 mm)
            toes = {'L': 0.25, 'N': 0.35, 'M': 0.45}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.05
        elif bl_nom > 1.30:  # 0603, 0705 & 0805 (Length > 1.30 and <= 2.85 mm)
            toes = {'L': 0.20, 'N': 0.30, 'M': 0.40}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.05
        elif bl_nom > 0.75:  # 0402, 0306 & 0502 (Length > 0.75 and <= 1.30 mm)
            toes = {'L': 0.15, 'N': 0.20, 'M': 0.25}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            courtyard = {'L': 0.10, 'N': 0.15, 'M': 0.20}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.02
        elif bl_nom > 0.50:  # 0201 (Length > 0.50 and <= 0.75 mm)
            toes = {'L': 0.08, 'N': 0.10, 'M': 0.12}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            courtyard = {'L': 0.10, 'N': 0.15, 'M': 0.20}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.02
        else:  # 01005 & Less (Length <= 0.50 mm)
            toes = {'L': 0.04, 'N': 0.05, 'M': 0.06}
            heels = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
            courtyard = {'L': 0.10, 'N': 0.15, 'M': 0.20}[settings['densityLevel']]
            pattern['sizeRoundoff'] = 0.02
    elif option == 'concave':
        toes = {'M': 0.55, 'N': 0.45, 'L': 0.35}
        heels = {'M': -0.05, 'N': -0.07, 'L': -0.1}
        sides = {'M': -0.05, 'N': -0.07, 'L': -0.1}
        courtyard = None
    elif option == 'crystal':
        height = _get_height(housing)
        if height > 10:
            # Height > 10mm
            toes = {'M': 1.0, 'N': 0.7, 'L': 0.4}
            heels = {'M': 0.1, 'N': 0.0, 'L': 0.0}
            sides = {'M': 0.6, 'N': 0.5, 'L': 0.4}
            courtyard = {'M': 0.8, 'N': 0.4, 'L': 0.2}[settings['densityLevel']]
        else:
            # Height <= 10mm
            toes = {'M': 0.7, 'N': 0.5, 'L': 0.3}
            heels = {'M': 0.05, 'N': 0.0, 'L': 0.0}
            sides = {'M': 0.5, 'N': 0.4, 'L': 0.3}
            courtyard = {'M': 0.4, 'N': 0.2, 'L': 0.1}[settings['densityLevel']]
        # Round-off per IPC Table 3-20
        pattern['sizeRoundoff'] = 0.05
    elif option == 'dfn':
        toes = {'M': 0.6, 'N': 0.4, 'L': 0.2}
        heels = {'M': 0.2, 'N': 0.1, 'L': 0.02}
        sides = {'M': 0.1, 'N': 0.05, 'L': 0.01}
        courtyard = None
    elif option == 'melf':
        # IPC-7351 MELF (RESMELF/DIOMELF) per table
        toes = {'M': 0.60, 'N': 0.40, 'L': 0.20}
        heels = {'M': 0.20, 'N': 0.10, 'L': 0.02}
        sides = {'M': 0.10, 'N': 0.05, 'L': 0.01}
        courtyard = {'M': 0.50, 'N': 0.25, 'L': 0.10}[settings['densityLevel']]
        # Round to 0.05 mm per table note
        pattern['sizeRoundoff'] = 0.05
    elif option == 'molded':
        # IPC-7351 height-based values for molded components
        height = housing.get('height', {}).get('max', 0)
        dl = settings['densityLevel']
        
        # Height-based toe/heel/side/courtyard values
        if height > 4.20:
            toes = {'L': 0.15, 'N': 0.20, 'M': 0.25}
            heels = {'L': 0.50, 'N': 0.60, 'M': 0.70}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[dl]
        elif height > 3.20:
            toes = {'L': 0.10, 'N': 0.15, 'M': 0.20}
            heels = {'L': 0.45, 'N': 0.55, 'M': 0.65}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[dl]
        elif height > 2.20:
            toes = {'L': 0.05, 'N': 0.10, 'M': 0.15}
            heels = {'L': 0.40, 'N': 0.50, 'M': 0.60}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[dl]
        elif height > 1.20:
            toes = {'L': 0.00, 'N': 0.05, 'M': 0.10}
            heels = {'L': 0.35, 'N': 0.45, 'M': 0.55}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[dl]
        else:  # height <= 1.20
            toes = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            heels = {'L': 0.30, 'N': 0.40, 'M': 0.50}
            sides = {'L': 0.00, 'N': 0.00, 'M': 0.05}
            courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[dl]
        
        pattern['sizeRoundoff'] = 0.05
    elif option == 'radial':
        pad = through_hole(pattern, housing)
        pad['distance'] = housing['leadSpan']['nom']
        pad['courtyard'] = {'M': 0.5, 'N': 0.25, 'L': 0.12}[settings['densityLevel']]
        return pad
    elif option == 'sod':
        toes = {'M': 0.55, 'N': 0.35, 'L': 0.15}
        heels = {'M': 0.45, 'N': 0.35, 'L': 0.25}
        sides = {'M': 0.05, 'N': 0.03, 'L': 0.01}
        courtyard = None
    elif option == 'sodfl':
        toes = {'M': 0.3, 'N': 0.2, 'L': 0.1}
        heels = {'M': 0.0, 'N': 0.0, 'L': 0.0}
        sides = {'M': 0.05, 'N': 0.0, 'L': 0.0}
        courtyard = {'M': 0.4, 'N': 0.2, 'L': 0.1}[settings['densityLevel']]
    else:
        raise ValueError('Unsupported two-pin option')

    dl = settings['densityLevel']
    toe = _density_value(toes, dl)
    heel = _density_value(heels, dl)
    side = _density_value(sides, dl)
    if option == 'molded':          # the ribbon is bent under the body, so its heel is outside (IPC-7351B table 3-11: "Heel (to find Z dim)"). Until 2026-12 this was the wrong way round
        toe, heel = heel, toe

    # For two-pin families, CoffeeScript normalizes min/nom/max here
    # leadSpan defaults to bodyLength; leadWidth defaults to bodyWidth
    if 'leadSpan' not in housing:
        bl = housing.get('bodyLength')
        if isinstance(bl, dict) and 'nom' in bl:
            housing['leadSpan'] = {
                'min': bl.get('min', bl['nom']),
                'nom': bl['nom'],
                'max': bl.get('max', bl['nom']),
            }
        elif isinstance(bl, (int, float)):
            housing['leadSpan'] = {'min': bl, 'nom': bl, 'max': bl}
    if 'leadWidth' not in housing:
        bw = housing.get('bodyWidth')
        if isinstance(bw, dict):
            nom = bw.get('nom', bw.get('max', bw.get('min')))
            mn = bw.get('min', nom)
            mx = bw.get('max', nom)
            housing['leadWidth'] = {'min': mn, 'max': mx}
        elif isinstance(bw, (int, float)):
            housing['leadWidth'] = {'min': bw, 'max': bw}

    params = _params(pattern, housing)
    # Allow overrides on the pattern, else use density-driven defaults
    params['Jt'] = pattern.get('toe', toe)
    params['Jh'] = pattern.get('heel', heel)
    params['Js'] = pattern.get('side', side)
    if nominal(pattern):
        size = {'chip': 'bodyLength', 'melf': 'bodyDiameter', 'crystal': 'height', 'molded': 'height'}.get(option)
        size = None if size is None else _get_height(housing) if size == 'height' else middle(housing.get(size))
        _aim(pattern, params, {'crystal': 'under_l', 'molded': 'ribbon', 'sodfl': 'flat', 'concave': 'side_two', 'dfn': 'bottom'}.get(option, option), size)
        courtyard = params['courtyard']
    _span(params, housing['leadSpan'])
    
    # Debug output for CAE components
    if option == 'crystal':
        print(f"=== CAE DEBUG ===")
        print(f"leadSpan: {housing.get('leadSpan')}")
        print(f"leadLength: {housing.get('leadLength')}")
        print(f"leadWidth: {housing.get('leadWidth')}")
        print(f"height: {housing.get('height')}")
        print(f"densityLevel: {settings['densityLevel']}")
        print(f"toe/heel/side: {toe}/{heel}/{side}")
        print(f"params: {params}")
    
    ipc = _ipc7351(params)
    
    if option == 'crystal':
        print(f"ipc: {ipc}")
    ipc['clearance'] = settings['clearance']['padToPad']
    pad = _pad(ipc, pattern)
    pad['courtyard'] = courtyard if 'courtyard' in locals() and courtyard is not None else params['courtyard']
    pad = _choose_preferred(pad, pattern, housing)
    
    if option == 'crystal':
        print(f"final pad: {pad}")
    lead_to_pad = (pad['distance'] + pad['width'] - housing['leadSpan']['nom']) / 2
    if lead_to_pad < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad
        pad['width'] += d
        pad['distance'] += d
    return pad


def pad_diameter(pattern: dict, housing: dict, hole_diameter: float) -> float:
    settings = pattern['settings']
    pad_d = hole_diameter * settings['ratio']['padToHole']
    if pad_d < (hole_diameter + 2 * settings['minimum']['ringWidth']):
        pad_d = hole_diameter + 2 * settings['minimum']['ringWidth']
    if ('pitch' in housing) or ('horizontalPitch' in housing and 'verticalPitch' in housing):
        pitch = housing['pitch'] if 'pitch' in housing else min(abs(housing['horizontalPitch']), abs(housing['verticalPitch']))
        clearance = housing.get('padSpace', settings['clearance']['padToPad'])
        if pad_d > pitch - clearance:
            pad_d = pitch - clearance
    size_roundoff = pattern.get('sizeRoundoff', 0.05)
    return round(pad_d / size_roundoff) * size_roundoff


def through_hole(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    if 'leadDiameter' in housing:
        ld = housing['leadDiameter']
        diameter = ld.get('max', ld.get('nom', 0)) if isinstance(ld, dict) else ld
    else:
        lw = housing.get('leadWidth')
        lh = housing.get('leadHeight')
        w = lw['max'] if isinstance(lw, dict) else float(lw or 0)
        h = lh['max'] if isinstance(lh, dict) else float(lh or 0)
        diameter = (w * w + h * h) ** 0.5
    hole = diameter + 2 * settings['clearance']['leadToHole']
    if hole < settings['minimum']['holeDiameter']:
        hole = settings['minimum']['holeDiameter']
    size_roundoff = pattern.get('sizeRoundoff', 0.05)
    hole = _ceil_to(hole, size_roundoff)
    pad_d = pad_diameter(pattern, housing, hole)
    return {'hole': hole, 'width': pad_d, 'height': pad_d}


def _sot_form(pattern: dict, housing: dict) -> str:
    """Small leads that go straight down along the body have no room for a heel fillet: they count as outward L, not as gull wing (guideline, chapter 15.11).
    The older tables with the tolerance formula do not know this form."""
    if not nominal(pattern):
        return 'sot'
    foot, span = housing['leadLength'], housing['leadSpan']
    body = housing['bodyWidth'].get('max', housing['bodyWidth'].get('nom'))
    return 'outward_l' if span['min'] - 2 * foot['max'] <= body and foot['max'] - foot['min'] < 0.5 else 'sot'


def _sot_gullwing(pattern: dict, housing: dict) -> dict:
    """SOT-specific gullwing parameters based on pitch ranges"""
    settings = pattern['settings']
    pitch = housing['pitch']
    if nominal(pattern):
        return _aim(pattern, _params(pattern, housing), _sot_form(pattern, housing), pitch)
    
    # IPC-7351 SOT packages: pitch-based toe/heel/side/courtyard per user table
    if pitch > 1.92:
        # Pitch > 1.92 mm
        toes = {'L': 0.20, 'N': 0.25, 'M': 0.30}
        heels = {'L': 0.30, 'N': 0.35, 'M': 0.40}
        sides = {'L': 0.05, 'N': 0.06, 'M': 0.07}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.95:
        # Pitch > 0.95 and <= 1.92 mm
        toes = {'L': 0.15, 'N': 0.20, 'M': 0.25}
        heels = {'L': 0.20, 'N': 0.25, 'M': 0.30}
        sides = {'L': 0.04, 'N': 0.05, 'M': 0.06}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.65:
        # Pitch > 0.65 and <= 0.95 mm
        toes = {'L': 0.15, 'N': 0.20, 'M': 0.25}
        heels = {'L': 0.20, 'N': 0.25, 'M': 0.30}
        sides = {'L': 0.03, 'N': 0.04, 'M': 0.05}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.50:
        # Pitch > 0.50 and <= 0.65 mm
        toes = {'L': 0.10, 'N': 0.15, 'M': 0.20}
        heels = {'L': 0.15, 'N': 0.20, 'M': 0.25}
        sides = {'L': 0.01, 'N': 0.02, 'M': 0.03}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    elif pitch > 0.40:
        # Pitch > 0.40 and <= 0.50 mm
        toes = {'L': 0.10, 'N': 0.15, 'M': 0.20}
        heels = {'L': 0.15, 'N': 0.20, 'M': 0.25}
        sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    else:
        # Pitch <= 0.40 mm
        toes = {'L': 0.10, 'N': 0.15, 'M': 0.20}
        heels = {'L': 0.15, 'N': 0.20, 'M': 0.25}
        sides = {'L': 0.00, 'N': 0.00, 'M': 0.00}
        courtyard = {'L': 0.10, 'N': 0.20, 'M': 0.40}[settings['densityLevel']]
    
    params = _params(pattern, housing)
    params['Jt'] = pattern.get('toe', _density_value(toes, settings['densityLevel']))
    params['Jh'] = pattern.get('heel', _density_value(heels, settings['densityLevel']))
    params['Js'] = pattern.get('side', _density_value(sides, settings['densityLevel']))
    params['courtyard'] = courtyard
    # Round to 0.05 mm grid for pad sizes per table note
    pattern['sizeRoundoff'] = 0.05
    return params


def sot(pattern: dict, housing: dict) -> dict:
    settings = pattern['settings']
    # adapt leadWidth to leadWidth1 like CoffeeScript
    housing['leadWidth'] = housing['leadWidth1']
    params = _flatlead(pattern, housing) if housing.get('flatlead') else _sot_gullwing(pattern, housing)
    _span(params, housing['leadSpan'])
    params['body'] = housing['bodyWidth']
    pad1 = _pad(_limits(_ipc7351(params), pattern, housing, housing['bodyWidth']['nom']), pattern)

    params['Wmin'] = housing['leadWidth2']['min']
    params['Wmax'] = housing['leadWidth2']['max']
    params['Wnom'] = middle(housing['leadWidth2'])
    ipc2 = _ipc7351(params)
    if nominal(pattern):
        _limits(ipc2, pattern, {k: v for k, v in housing.items() if k != 'pitch'}, housing['bodyWidth']['nom'])
    pad2 = _pad(ipc2, pattern)

    pad = {
        'width1': pad1['width'],
        'height1': pad1['height'],
        'distance': pad1['distance'],
        'width2': pad2['width'],
        'height2': pad2['height'],
        'courtyard': params['courtyard'],
        'trimmed': pad1['trimmed'] or pad2['trimmed'],
    }
    pad = _choose_preferred(pad, pattern, housing)
    lead_to_pad = (pad['distance'] + pad['width1'] / 2 + pad['width2'] / 2 - housing['leadSpan']['nom']) / 2
    if lead_to_pad < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad
        pad['width1'] += d
        pad['width2'] += d
        pad['distance'] += d
    return pad


def sotfl(pattern: dict, housing: dict) -> dict:
    """SOTFL calculator using custom flatlead parameters without thermal pad"""
    settings = pattern['settings']
    # Ensure leadWidth1 and leadWidth2 are set for sot() function
    if 'leadWidth1' not in housing:
        housing['leadWidth1'] = housing['leadWidth']
    if 'leadWidth2' not in housing:
        housing['leadWidth2'] = housing['leadWidth']
    
    # Use custom SOTFL flatlead parameters
    params = _sotfl_flatlead(pattern, housing)
    _span(params, housing['leadSpan'])
    params['body'] = housing['bodyWidth']
    pad1 = _pad(_limits(_ipc7351(params), pattern, housing), pattern)

    params['Wmin'] = housing['leadWidth2']['min']
    params['Wmax'] = housing['leadWidth2']['max']
    params['Wnom'] = middle(housing['leadWidth2'])
    ipc2 = _ipc7351(params)
    if nominal(pattern):
        _limits(ipc2, pattern, {k: v for k, v in housing.items() if k != 'pitch'}, housing['bodyWidth']['nom'])
    pad2 = _pad(ipc2, pattern)

    pad = {
        'width1': pad1['width'],
        'height1': pad1['height'],
        'distance': pad1['distance'],
        'width2': pad2['width'],
        'height2': pad2['height'],
        'courtyard': params['courtyard'],
        'trimmed': pad1['trimmed'] or pad2['trimmed'],
    }
    pad = _choose_preferred(pad, pattern, housing)
    lead_to_pad = (pad['distance'] + pad['width1'] / 2 + pad['width2'] / 2 - housing['leadSpan']['nom']) / 2
    if lead_to_pad < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad
        pad['width1'] += d
        pad['width2'] += d
        pad['distance'] += d
    return pad


def soj(pattern: dict, housing: dict) -> dict:
    """SOJ calculator using custom J-lead parameters"""
    settings = pattern['settings']
    # Use custom SOJ J-lead parameters
    params = _soj_jlead(pattern, housing)
    _span(params, housing['leadSpan'])
    pad = _pad(_limits(_ipc7351(params), pattern, housing), pattern)
    pad['courtyard'] = params['courtyard']
    pad = _choose_preferred(pad, pattern, housing)
    lead_to_pad = (pad['distance'] + pad['width'] - housing['leadSpan']['nom']) / 2
    if lead_to_pad < settings['minimum']['spaceForIron']:
        d = settings['minimum']['spaceForIron'] - lead_to_pad
        pad['width'] += d
        pad['distance'] += d
    return pad
