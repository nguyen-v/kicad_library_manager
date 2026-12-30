"""Render the actual embedded model on a temporary board with KiCad CLI."""
from pathlib import Path
import re
import subprocess
import tempfile

from .generate import generate_footprint
from .pattern.common.calculator import middle


def render(kind, element, cli):
    with tempfile.TemporaryDirectory() as folder:
        path = generate_footprint(kind, element, folder, with_model=True)
        footprint = Path(path).read_text(encoding="utf-8")
        footprint = footprint.replace("(layer F.Cu)", "(layer F.Cu) (at 100 100)", 1)
        # Hide the placeholder only on the preview board. It can be larger
        # than the package and gets clipped at the edge of small boards.
        footprint = re.sub(r'(\(fp_text reference "REF\*\*" \(at [^)]*\)) \(layer ', r'\1 hide (layer ', footprint, count=1)
        h = element["housing"]
        span = max(middle(h.get(key)) for key in
                   ("leadSpan", "bodyWidth", "bodyLength", "columnSpan", "rowSpan", "bodyDiameter"))
        radius = span / 2 + 1.5
        board = Path(folder) / "preview.kicad_pcb"
        board.write_text(f'''(kicad_pcb (version 20241229) (generator "pcbnew")
  (general (thickness 1.6))
  (layers (0 "F.Cu" signal) (2 "B.Cu" signal)
    (13 "F.Paste" user) (5 "F.SilkS" user) (1 "F.Mask" user)
    (25 "Edge.Cuts" user) (31 "F.CrtYd" user) (35 "F.Fab" user))
  (setup (pad_to_mask_clearance 0)) (net 0 "")
  {footprint}
  (gr_rect (start {100-radius} {100-radius}) (end {100+radius} {100+radius})
    (stroke (width 0.05) (type solid)) (fill no) (layer "Edge.Cuts")))
''', encoding="utf-8")
        image = Path(folder) / "preview.png"
        height = middle(h.get("height")) or middle(h.get("bodyDiameter"))
        zoom = min(.9, radius / (height + 1.0))
        proc = subprocess.run(
            [cli, "pcb", "render", "--width", "800", "--height", "600",
             "--rotate", "-40,0,30", "--zoom", str(zoom), "--background", "opaque",
             "-o", str(image), str(board)],
            capture_output=True, timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode or not image.is_file():
            raise RuntimeError(proc.stderr.decode(errors="replace") or "KiCad could not render the board.")
        return image.read_bytes()
