"""Solder joint goals of every lead form, for the two ways to calculate a land pattern.

nominal   Z = L + 2 toe, G = S - 2 heel, X = W + 2 side, from the nominal sizes of the part. The goals hold the whole fillet.
minmax    the same with the square root of all tolerances added (IPC-7351B, chapter 3.1). Those goals are smaller, because the tolerances give the rest.
The two sets belong to their own formula: nominal goals in the min/max formula count the tolerances twice.

Source: PCB Libraries, "Footprint Expert guideline" 1.8 (2026-11), chapters 6 and 7, the same tables as in
https://www.pcblibraries.com/forum/solder-joint-goal-tables-for-nominal-calculation_topic3677.html ; the min/max set is that of IPC-7351B, tables 3-2 to 3-22.

"outer" and "inner" say which goal lies away from the part. A lead that bends INWARDS (J, inward L, the ribbon of SMA diodes and tantalums) has its heel outside:
IPC-7351B, tables 3-4 and 3-11, "Heel (to find Z dim)"."""
from __future__ import annotations

from dataclasses import dataclass

LEVELS = 'LNM'
NONE = float('-inf')        # the last row of a table: everything else

# family -> [(size is more than this, (toe, heel, side) for L, N, M)]
NOMINAL = {
    'sop': [(1.00, (.30, .40, .08), (.35, .50, .10), (.40, .60, .12)), (.80, (.25, .35, .06), (.30, .45, .08), (.35, .55, .10)), (.65, (.20, .30, .04), (.25, .40, .06), (.30, .50, .08)),
            (.50, (.15, .25, .02), (.20, .35, .04), (.25, .45, .06)), (NONE, (.10, .20, .00), (.15, .30, .02), (.20, .40, .04))],
    'sot': [(1.92, (.20, .30, .08), (.25, .35, .10), (.30, .40, .12)), (.95, (.15, .20, .06), (.20, .25, .08), (.25, .30, .10)), (.65, (.15, .20, .03), (.20, .25, .05), (.25, .30, .07)),
            (.50, (.10, .15, .01), (.15, .20, .03), (.20, .25, .05)), (NONE, (.10, .15, .00), (.15, .20, .02), (.20, .25, .04))],
    'dpak': [(2.54, (.35, .50, .20), (.45, .60, .25), (.55, .70, .30)), (2.28, (.35, .50, .15), (.45, .60, .20), (.55, .70, .25)), (1.70, (.25, .50, .10), (.35, .60, .15), (.45, .70, .20)),
             (1.27, (.20, .45, .05), (.30, .55, .10), (.40, .65, .15)), (NONE, (.15, .40, .05), (.25, .50, .10), (.35, .60, .15))],
    'tab': [(NONE, (.25, .02, .02), (.40, .05, .05), (.55, .08, .08))],
    'sod': [(NONE, (.15, .20, .05), (.20, .30, .10), (.25, .40, .15))],
    'chip': [(4.75, (.50, .05, .05), (.60, .10, .10), (.70, .15, .15)), (3.85, (.40, .05, .05), (.50, .10, .10), (.60, .15, .15)), (2.85, (.30, .05, .05), (.40, .10, .10), (.50, .15, .15)),
             (1.30, (.20, .05, .025), (.30, .10, .05), (.40, .15, .10)), (.75, (.15, .025, .01), (.25, .05, .025), (.30, .10, .05)), (.50, (.10, .025, .01), (.15, .05, .025), (.20, .10, .05)),
             (NONE, (.04, .01, .00), (.05, .02, .01), (.06, .03, .02))],
    'inward_l': [(1.00, (.05, .40, .06), (.10, .50, .08), (.15, .60, .10)), (.80, (.05, .40, .05), (.10, .50, .07), (.15, .60, .09)), (.65, (.05, .35, .04), (.10, .45, .06), (.15, .55, .08)),
                 (.50, (.05, .30, .03), (.10, .40, .05), (.15, .50, .07)), (.40, (.05, .25, .02), (.10, .35, .04), (.15, .45, .06)), (NONE, (.05, .20, .01), (.10, .30, .03), (.15, .40, .05))],
    'outward_l': [(1.92, (.15, .10, .08), (.20, .15, .10), (.25, .20, .12)), (.95, (.15, .10, .06), (.20, .15, .08), (.25, .20, .10)), (.65, (.15, .10, .03), (.20, .15, .05), (.25, .20, .07)),
                  (.50, (.15, .10, .01), (.20, .15, .03), (.25, .20, .05)), (NONE, (.15, .10, .00), (.20, .15, .02), (.25, .20, .04))],
    'melf': [(3.00, (.30, .05, .10), (.50, .10, .20), (.70, .15, .30)), (2.00, (.25, .05, .10), (.45, .10, .20), (.65, .15, .30)), (1.00, (.20, .05, .10), (.40, .10, .20), (.60, .15, .30)), (NONE, (.15, .05, .10), (.35, .10, .20), (.55, .15, .30))],
    'nolead': [(NONE, (.15, .00, .00), (.25, .05, .025), (.35, .10, .05))],
    'flat': [(NONE, (.15, .00, .00), (.25, .05, .025), (.35, .10, .05))],
    'bottom': [(1.5999, (.025,) * 3, (.05,) * 3, (.10,) * 3), (NONE, (.0,) * 3, (.025,) * 3, (.05,) * 3)],
    'under_l': [(10.0, (.60, .10, .50), (.80, .15, .60), (1.00, .20, .70)), (NONE, (.40, .05, .40), (.60, .10, .50), (.80, .15, .60))],
    'ribbon': [(3.20, (.20, .55, .00), (.25, .65, .05), (.30, .75, .10)), (2.20, (.15, .50, .00), (.20, .60, .05), (.25, .70, .10)), (1.20, (.10, .45, .00), (.15, .55, .05), (.20, .65, .10)), (NONE, (.05, .40, .00), (.10, .50, .05), (.15, .60, .10))],
    'side': [(2.54, (.45, .10, .08), (.55, .12, .10), (.65, .14, .12)), (1.27, (.40, .08, .05), (.50, .10, .07), (.60, .12, .09)), (.80, (.35, .06, .03), (.45, .08, .05), (.55, .10, .07)), (.65, (.25, .04, .01), (.35, .06, .03), (.45, .08, .05)),
             (.50, (.20, .02, .00), (.30, .04, .01), (.40, .06, .03)), (.40, (.15, .00, .00), (.25, .02, .00), (.35, .04, .01)), (NONE, (.10, .00, .00), (.20, .02, .00), (.30, .04, .01))],
    'side_two': [(NONE, (.25, .00, .00), (.35, .05, .05), (.45, .10, .10))],
    'jlead': [(NONE, (.05, .20, .04), (.10, .40, .07), (.15, .60, .10))],
    'corner': [(NONE, (.10, .00, .00), (.20, .05, .05), (.30, .10, .10))],
}
# Two rows of the printed nominal tables contradict their neighbours. Above are the values that fit the row; this is what is printed:
#   SOP/QFP, pitch > 0.80, Most, heel 0.65 (the row above it, for a larger pitch, has 0.60; every other row steps by 0.10 from Nominal)
#   Outward L, Most, side .04 .02 .00 .00 for the pitches from 0.95 down (less than the same table asks for Nominal; they are the numbers of the min/max table)
AS_PRINTED = {('sop', .80, 'M'): (.35, .65, .10), ('outward_l', .65, 'M'): (.25, .20, .04), ('outward_l', .50, 'M'): (.25, .20, .02), ('outward_l', NONE, 'M'): (.25, .20, .00)}

# The families that the generator could not draw before. The others keep their own min/max numbers in calculator.py, which the existing library was made with.
MINMAX = {
    'sop': [(1.00, (.30, .40, .05), (.35, .45, .06), (.40, .50, .07)), (.80, (.25, .35, .04), (.30, .40, .05), (.35, .45, .06)), (.65, (.20, .30, .03), (.25, .35, .04), (.30, .40, .05)),
            (.50, (.15, .25, .01), (.20, .30, .02), (.25, .35, .03)), (NONE, (.10, .20, .00), (.15, .25, .00), (.20, .30, .00))],
    'sot': [(1.92, (.20, .30, .05), (.25, .35, .06), (.30, .40, .07)), (.95, (.15, .20, .04), (.20, .25, .05), (.25, .30, .06)), (.65, (.15, .20, .03), (.20, .25, .04), (.25, .30, .05)),
            (.50, (.10, .15, .01), (.15, .20, .02), (.20, .25, .03)), (NONE, (.10, .15, .00), (.15, .20, .00), (.20, .25, .00))],
    'tab': [(NONE, (.20, .00, .00), (.35, .03, .03), (.50, .06, .06))],
    'sod': [(NONE, (.20, .30, .05), (.25, .35, .06), (.30, .40, .07))],
    'inward_l': [(1.00, (.00, .40, .05), (.00, .50, .06), (.10, .60, .06)), (.80, (.00, .35, .04), (.00, .45, .05), (.10, .55, .05)), (.65, (.00, .30, .03), (.00, .40, .04), (.10, .50, .04)),
                 (.50, (.00, .25, .01), (.00, .35, .02), (.10, .45, .03)), (.40, (.00, .20, .00), (.00, .30, .00), (.10, .40, .02)), (NONE, (.00, .15, .00), (.00, .25, .00), (.10, .35, .01))],
    'melf': [(4.00, (.30, .00, .05), (.50, .05, .15), (.70, .10, .25)), (3.00, (.25, .00, .05), (.45, .05, .15), (.65, .10, .25)), (2.00, (.20, .00, .05), (.40, .05, .15), (.60, .10, .25)),
             (1.00, (.15, .00, .05), (.35, .05, .15), (.55, .10, .25)), (NONE, (.10, .00, .05), (.30, .05, .15), (.50, .10, .25))],
    'flat': [(NONE, (.10, .00, .00), (.20, .00, .00), (.30, .00, .05))],
    'bottom': [(1.5999, (.0,) * 3, (.0,) * 3, (.05,) * 3), (NONE, (.0,) * 3, (.0,) * 3, (.0,) * 3)],
    'under_l': [(10.0, (.40, .00, .40), (.70, .00, .50), (1.00, .10, .60)), (NONE, (.30, .00, .30), (.50, .00, .40), (.70, .05, .50))],
    'side': [(2.54, (.45, .02, .00), (.55, .04, .00), (.65, .06, .01)), (1.27, (.40, .00, .00), (.50, .02, .00), (.60, .04, .00)), (.80, (.35, .00, .00), (.45, .00, .00), (.55, .02, .00)), (.65, (.25, .00, .00), (.35, .00, .00), (.45, .00, .00)),
             (.50, (.20, .00, .00), (.30, .00, .00), (.40, .00, .00)), (.40, (.15, .00, .00), (.25, .00, .00), (.35, .00, .00)), (NONE, (.10, .00, .00), (.20, .00, .00), (.30, .00, .00))],
    'side_two': [(NONE, (.25, .00, .00), (.35, .00, .00), (.45, .00, .00))],
    'jlead': [(NONE, (.00, .15, .01), (.00, .35, .03), (.10, .55, .05))],
}
INWARD = ('jlead', 'inward_l', 'ribbon')        # bent under the body: the heel is outside
WIDE, SMALL = {'L': .10, 'N': .20, 'M': .40}, {'L': .10, 'N': .15, 'M': .20}            # courtyard

# ball: (more than this diameter, share, pad variation, courtyard)
BALL = {True: [(.501, .25, .05, 1.0), (.301, .20, .05, .5), (.201, .20, .0, .5), (.169, .15, .03, .25), (NONE, .15, .02, .25)], False: [(.501, .15, .05, 1.0), (.201, .10, .05, .5), (NONE, .05, .03, .25)]}
COLUMN_SHARE, GRID_COURTYARD = .20, 1.0


@dataclass(frozen=True)
class Goal:
    toe: float
    heel: float
    side: float
    courtyard: float
    inward: bool = False

    @property
    def outer(self) -> float:
        return self.heel if self.inward else self.toe

    @property
    def inner(self) -> float:
        return self.toe if self.inward else self.heel


def _row(rows, size):
    return next(r for r in rows if (size or 0) - r[0] > 1e-9)


def look(family: str, density: str, size: float | None = None, method: str = 'nominal') -> Goal:
    """size: what the table of this family is sorted by. Pitch for leads in rows, length for chips and pads under the body, diameter for MELF, height for molded bodies and cans."""
    toe, heel, side = _row((NOMINAL if method == 'nominal' else MINMAX)[family], size)[1 + LEVELS.index(density)]
    small = family == 'flat' or family == 'chip' and size <= 1.30 or family == 'bottom' and size < 1.5999
    yard = (SMALL if small else WIDE)[density] * (2 if family == 'under_l' and size > 10 else 1)
    return Goal(toe, heel, side, yard, family in INWARD)


def ball(diameter: float, density: str, collapsing: bool) -> tuple[float, float]:
    """(pad diameter, courtyard). A ball that melts gets a smaller pad than its own size, one that does not a larger one."""
    _, share, step, yard = _row(BALL[collapsing], diameter)
    return diameter * (1 - share if collapsing else 1 + share) + {'L': -step, 'N': 0, 'M': step}[density], yard
