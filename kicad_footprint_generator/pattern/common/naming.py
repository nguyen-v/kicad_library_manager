"""Names and descriptions of all footprints, after the footprint naming convention of the Footprint Expert (IPC-7351 family), chapter 11:
"FREE Footprint Calculator and Guideline", PCB Libraries, edition 1.8. One table, so that a length is a length everywhere.

What the letters mean, on the part as it lies in the footprint (pin 1 at the top left):
  D bodyLength   along the rows of leads; on parts with two ends from end to end
  E bodyWidth    across, without the leads
  S leadSpan     from tip to tip.  Four sides: S1 = columnSpan along bodyLength, S2 = rowSpan along bodyWidth
  L leadLength   of the foot on the board, b leadWidth, H greatest height, P pitch
Nominal sizes in hundredths of a millimetre, always three digits, only the height is the greatest one; the last letter is the density.

Ours differs in three places: the thermal pad is not counted as a pin (T says that there is one), SOT23, SOT223 and SOT89 have a dash before the number of leads
so that 223 and 4 do not run together, and parts with grooves in the wall always have the body width, which the table leaves out for some of them."""
from __future__ import annotations

from .calculator import middle as nom

DENSITY = {'L': 'Least', 'N': 'Nominal', 'M': 'Most'}
ROW, BOX = '{D}X{S}X{H}L{L}X{b}', '{D}X{E}X{H}L{L}X{b}'
NAMES = {
    'soic': 'SOIC{n}P{P}_' + ROW, 'sop': 'SOP{n}P{P}_' + ROW + '{T}', 'soj': 'SOJ{n}P{P}_' + ROW, 'sol': 'SOL{n}P{P}_' + ROW, 'cfp': 'CFP{n}P{P}_' + ROW,
    'oscj': 'OSCJ{n}P{P}_{D}X{S}X{H}L{b}', 'oscl': 'OSCL{n}P{P}_' + ROW, 'sopfl': 'SOPFL{n}P{P}_{S}X{H}L{L}X{b}', 'sotfl': '{type}{n}P{P}_{S}X{H}L{L}X{b}',
    'sot23': 'SOT23-{n}P{P}_' + ROW, 'sot143': 'SOT143{R}P{P}_' + ROW, 'sot223': 'SOT223-{n}P{P}_' + ROW, 'sot89': 'SOT89-{n}P{P}_' + ROW, 'pak': 'DPAK{n}P{P}_{S}X{H}L{L}X{b}{T}',
    'son': 'SON{n}P{P}_' + BOX + '{T}', 'pson': 'PSON{n}P{P}_' + BOX + '{T}', 'qfn': 'QFN{n}P{P}_' + BOX + '{T}', 'pqfn': 'PQFN{n}P{P}_' + BOX + '{T}',
    'qfp': 'QFP{n}P{P}_{S1}X{S2}X{H}L{L}X{b}{T}', 'cqfp': 'CQFP{n}P{P}_{S1}X{S2}X{H}L{L}X{b}', 'plcc': 'PLCC{n}P{P}_{S1}X{S2}X{H}L{b}', 'lcc': 'LCC{side}{n}P{P}_' + BOX,
    'bga': 'BGA{n}{balls}P{P}_{cols}X{rows}_{D}X{E}X{H}B{ball}', 'lga': 'LGA{n}{form}P{P}_{cols}X{rows}_{D}X{E}X{H}L{L}', 'cga': 'CGA{n}P{P}_{cols}X{rows}_{D}X{E}X{H}L{ball}',
    'chip': '{type}{D}X{E}X{H}L{L}', 'chip_array': '{type}{n}P{P}_' + BOX, 'side_concave': '{type}' + BOX, 'oscillator': 'OSCCC' + BOX, 'oscillator_side': '{type}{n}P{P}_' + BOX,
    'crystal': 'XTAL' + BOX, 'cae': 'CAPAE{E}X{H}L{L}X{b}', 'melf': '{type}{D}X{dia}L{L}', 'molded': '{type}{S}X{E}X{H}L{L}X{b}', 'dfn': '{type}' + BOX,
    'sod': 'SOD{S}X{E}X{H}L{L}X{b}', 'sodfl': 'SODFL{S}X{E}X{H}L{L}X{b}', 'dip': 'DIP{S}W{ball}P{P}L{D}H{H}Q{n}', 'radial': 'CAPRD{S}W{ball}D{dia}H{H}'}
WORDS = {
    'soic': ('Small Outline Integrated Circuit (SOIC)', 'soic ic'), 'sop': ('Small Outline Package (SOP)', 'sop ic'), 'soj': ('Small Outline J-Lead (SOJ)', 'soj ic'), 'sol': ('Small Outline L-Lead (SOL)', 'sol ic'),
    'cfp': ('Ceramic Flat Package (CFP)', 'cfp ceramic ic'), 'oscj': ('Oscillator, J-Lead (OSCJ)', 'oscillator'), 'oscl': ('Oscillator, L-Lead (OSCL)', 'oscillator'), 'sopfl': ('Small Outline Package, Flat Lead (SOPFL)', 'sopfl ic'),
    'sotfl': ('Small Outline Transistor Flat Lead (SOTFL)', 'sotfl'), 'sot23': ('Small Outline Transistor (SOT-23)', 'sot23'), 'sot143': ('Small Outline Transistor (SOT143)', 'sot143 transistor'), 'sot223': ('Small Outline Transistor (SOT223)', 'sot223 transistor'),
    'sot89': ('Small Outline Transistor (SOT89)', 'sot89 transistor'), 'pak': ('DPAK with tab', 'dpak to'), 'son': ('Small Outline No-Lead (SON)', 'son ic'), 'pson': ('Pull-back Small Outline No-Lead (PSON)', 'pson ic'),
    'qfn': ('Quad Flat No-Lead (QFN)', 'qfn ic'), 'pqfn': ('Pullback Quad Flat No-Lead (PQFN)', 'pqfn ic'), 'qfp': ('Quad Flat Package (QFP)', 'qfp ic'), 'cqfp': ('Ceramic Quad Flat Package (CQFP)', 'cqfp ic'), 'plcc': ('Plastic Leaded Chip Carrier (PLCC)', 'plcc ic'),
    'lcc': ('Leadless Chip Carrier (LCC)', 'lcc ic'), 'bga': ('Ball Grid Array (BGA)', 'bga ic'), 'lga': ('Land Grid Array (LGA)', 'lga ic'), 'cga': ('Column Grid Array (CGA)', 'cga ic'), 'oscillator': ('Crystal or Oscillator, Corner Concave', 'oscillator crystal'),
    'crystal': ('Crystal, 2 leads', 'crystal'), 'cae': ('Aluminium Electrolytic Capacitor', 'capacitor electrolytic'), 'sod': ('Small Outline Diode (SOD)', 'diode'), 'sodfl': ('Small Outline Diode, Flat Lead (SODFL)', 'diode'),
    'dip': ('Dual In-line Package (DIP)', 'dip ic'), 'radial': ('Capacitor, Radial', 'capacitor')}
PARTS = {'CAP': ('Capacitor', 'capacitor'), 'CAPP': ('Capacitor, Polarized', 'capacitor polarized'), 'DIO': ('Diode', 'diode'), 'DION': ('Diode, Non-polarized', 'diode non-polarized'), 'FUS': ('Fuse', 'fuse'), 'IND': ('Inductor', 'inductor'),
         'INDP': ('Inductor, Precision', 'inductor precision'), 'LED': ('LED', 'led'), 'RES': ('Resistor', 'resistor'), 'TRX': ('Transistor', 'transistor'), 'XTAL': ('Crystal', 'crystal'), 'OSC': ('Oscillator', 'oscillator'),
         'BEAD': ('Ferrite Bead', 'ferrite_bead'), 'THRM': ('Thermistor', 'thermistor'), 'VAR': ('Varistor', 'varistor')}
CODES = {'capacitor': 'CAP', 'capacitor_polarized': 'CAPP', 'crystal': 'XTAL', 'diode': 'DIO', 'diode_non_polarized': 'DION', 'fuse': 'FUS', 'inductor': 'IND', 'inductor_precision': 'INDP', 'led': 'LED', 'resistor': 'RES', 'transistor': 'TRX'}
FORMS = {'CAV': 'Array, Concave', 'CAF': 'Array, Flat', 'CAXE': 'Array, Convex, even pins', 'CAXS': 'Array, Convex, wider pins at the ends', 'SC': 'Side Concave', 'SF': 'Side Flat', 'MELF': 'MELF', 'DFN': 'DFN', 'M': 'Molded', 'C': 'Chip'}
COUNTED = ('DIO', 'DION', 'RES', 'TRX')         # flat no-lead parts whose name says how many leads they have
SIZES = {(.4, .2): '01005', (.6, .3): '0201', (1.0, .5): '0402', (1.6, .8): '0603', (2.0, 1.25): '0805', (3.2, 1.6): '1206', (3.2, 2.5): '1210', (4.5, 3.2): '1812', (5.0, 2.5): '2010', (6.4, 3.2): '2512'}


def digits(size: float) -> str:
    """1.27 -> 127, 0.5 -> 050"""
    return f'{int(round(size * 100)):03d}'


def number(v) -> float:
    return float(nom(v) or 0) if isinstance(v, dict) else float(v or 0)


def _height(h: dict) -> float:
    v = h.get('height')
    return float(v.get('max') or nom(v) or 0) if isinstance(v, dict) else float(v or 0)


def _pins(kind: str, h: dict) -> int:
    if kind in ('bga', 'lga', 'cga'):
        return int(h['rowCount']) * int(h['columnCount'])
    if h.get('rowCount') and h.get('columnCount'):
        return 2 * (int(h['rowCount']) + int(h['columnCount']))
    return int(h.get('leadCount') or (4 if kind in ('sot143', 'oscillator') else 2))


def _type(kind: str, h: dict) -> tuple[str, str]:
    """what the part is and the letters of its form: ('DIO', 'SC')"""
    given = str(h.get('componentType') or '')
    if kind in ('molded', 'dfn'):
        return CODES.get(given, 'DIO'), {'molded': 'M', 'dfn': 'DFN'}[kind]
    if kind == 'oscillator_side':
        return 'OSC', 'SF' if h.get('variant') == 'side-flat' or h.get('side-flat') else 'SC'
    given = given or {'chip': 'CAPC', 'chip_array': 'RESCAV', 'side_concave': 'DIOSC', 'melf': 'DIOMELF'}.get(kind, '')
    form = next((f for f in FORMS if given.endswith(f)), '')
    return given.removesuffix(form), form


def _lead(kind: str, h: dict) -> tuple[float, float]:
    """length and width of a lead; corner contacts are what the gaps between them leave of the body"""
    if kind == 'oscillator':
        return tuple((number(h[body]) - number(h[gap])) / 2 for body, gap in (('bodyLength', 'padSeparationLength'), ('bodyWidth', 'padSeparationWidth')))
    return number(h.get('leadLength')), number(h.get('leadWidth'))


def name(kind: str, h: dict, density: str) -> str:
    """the name of a standard package, '' for a kind that has none"""
    if kind not in NAMES:
        return ''
    n, what, form = _pins(kind, h), *_type(kind, h)
    if kind in ('dfn', 'side_concave') and (n > 2 or kind == 'dfn' and what in COUNTED):
        form += f'{n}_' if kind == 'dfn' or not h.get('pitch') else f'{n}P{digits(number(h["pitch"]))}_'
    length, width = _lead(kind, h)
    d = lambda key: digits(number(h.get(key)))
    long, across = number(h.get('horizontalPitch') or h.get('pitch')), number(h.get('verticalPitch') or h.get('pitch'))
    if kind == 'sotfl':
        form, what = '', str(h.get('componentType') or 'ICSOFL')
    text = NAMES[kind]
    if kind == 'sotfl' and what.startswith('TRX'):
        text = text.replace('{S}X{H}', '{S}X{D}X{H}')
    if kind == 'lga' and abs(length - width) > 1e-9:
        text += 'X{b}'
    ball = h.get('leadDiameter') or {}
    return text.format(
        n=n, type=what + form, P=digits(long) if abs(long - across) < 1e-9 else f'{digits(long)}X{digits(across)}', D=d('bodyLength'), E=d('bodyWidth'), S=d('leadSpan'), S1=d('columnSpan'), S2=d('rowSpan'), H=digits(_height(h)), L=digits(length), b=digits(width),
        T=f'T{d("tabLength")}X{d("tabWidth")}' if number(h.get('tabWidth')) > 0 and number(h.get('tabLength')) > 0 else '', R='R' if h.get('variant') == 'reversed' else '', side='S' if h.get('pinOne') == 'corner' else '',
        cols=h.get('columnCount'), rows=h.get('rowCount'), balls='N' if str(h.get('ballType', '')).startswith('non') else 'C', form='C' if h.get('shape') == 'round' else 'S', ball=d('leadDiameter') if kind != 'dip' else digits(number(ball)), dia=d('bodyDiameter')) + ('' if kind == 'dip' else density)


def describe(kind: str, h: dict, density: str) -> tuple[str, str]:
    """description and keywords. Length comes before width, as in the name."""
    if kind not in NAMES:
        return '', ''
    n, (what, form), (length, width) = _pins(kind, h), _type(kind, h), _lead(kind, h)
    mm = lambda v: f'{number(v):.2f}mm'
    level, D, E, H = f'{DENSITY[density]} Density', h.get('bodyLength'), h.get('bodyWidth'), f'{_height(h):.2f}mm'
    if kind == 'chip':
        words, tags = PARTS.get(what, ('Component', 'component'))
        size = min(SIZES, key=lambda s: abs(s[0] - number(D)) + abs(s[1] - number(E)))
        return f'{words} {SIZES[size]} ({int(round(number(D) * 10)):02d}{int(round(number(E) * 10)):02d} Metric), Length {mm(D)}, Width {mm(E)}, Height {H}, Lead Length {length:.2f}mm, {level}', tags
    if kind in WORDS:
        words, tags = WORDS[kind]
        words += {'reversed': ', reversed', 'corner': ', pin 1 at the corner'}.get(str(h.get('variant') if kind == 'sot143' else h.get('pinOne') if kind == 'lcc' else ''), '')
    else:
        words, tags = PARTS.get(what, ('Component', 'component'))
        words, tags = f'{words}, {FORMS[form]}', tags + {'MELF': ' melf', 'CAV': ' array', 'CAF': ' array', 'CAXE': ' array', 'CAXS': ' array'}.get(form, '')
    out = [words]
    if n > 2 or kind == 'pak':
        steps = dict.fromkeys(mm(h[k]) for k in ('horizontalPitch', 'verticalPitch') if number(h.get(k))) or ([mm(h['pitch'])] if number(h.get('pitch')) else [])
        out.append(f'{n} Pin' + (f' ({" x ".join(steps)} pitch)' if steps else ''))
    if kind == 'melf':
        out.append(f'Body {mm(D)}, Diameter {mm(h["bodyDiameter"])}')
    elif kind == 'radial':
        out.append(f'Diameter {mm(h["bodyDiameter"])}, Height {H}')
    else:
        out.append(f'Body {mm(D)} x {mm(E)} x {H}')
    if h.get('leadSpan'):
        out.append(f'Lead Span {mm(h["leadSpan"])}')
    elif h.get('rowSpan') and h.get('columnSpan'):
        out.append(f'Lead Span {mm(h["columnSpan"])} x {mm(h["rowSpan"])}')
    if kind in ('bga', 'cga', 'dip', 'radial'):
        out.append({'bga': 'Ball Diameter ', 'cga': 'Column Diameter '}.get(kind, 'Lead Diameter ') + mm(h['leadDiameter']))
    elif length:
        out.append(f'Lead {length:.2f}mm' + (f' x {width:.2f}mm' if width else ''))
    if number(h.get('leadWidth2')) and kind in ('sot143', 'sot223'):
        out.append(f'{"Wide Lead" if kind == "sot143" else "Tab"} {mm(h["leadWidth2"])}')
    if number(h.get('tabWidth')) > 0 and number(h.get('tabLength')) > 0:
        out.append(f'{"Tab" if kind in ("pak", "sot89") else "Thermal Pad"} {mm(h["tabLength"])} x {mm(h["tabWidth"])}')
    return ', '.join([*out, level]), tags
