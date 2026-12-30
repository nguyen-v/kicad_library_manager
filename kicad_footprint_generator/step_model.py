"""Optional STEP export and embedding for KiCad 9 and later."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from .pattern.common.calculator import middle


def checksum(data: bytes) -> str:
    """MurmurHash3 with KiCad's own way of counting the length."""
    m = (1 << 64) - 1
    turn = lambda x, r: (x << r | x >> 64 - r) & m

    def mix(k):
        k = (k ^ k >> 33) * 0xff51afd7ed558ccd & m
        k = (k ^ k >> 33) * 0xc4ceb9fe1a85ec53 & m
        return k ^ k >> 33
    a = b = 0xABBA2345
    c, d = 0x87c37b91114253d5, 0x4cf5ad432745937f
    whole = len(data) // 16 * 16
    for k, l in struct.iter_unpack('<QQ', data[:whole]):
        a = ((turn(a ^ turn(k * c & m, 31) * d & m, 27) + b) * 5 + 0x52dce729) & m
        b = ((turn(b ^ turn(l * d & m, 33) * c & m, 31) + a) * 5 + 0x38495ab5) & m
    size, rest = len(data) if len(data) % 16 == 0 else len(data) // 4 * 4 + 4, data[whole:]
    if rest and size % 16:
        k, l = struct.unpack('<QQ', rest.ljust(16, b'\0'))
        if len(rest) > 8:
            b ^= turn(l * d & m, 33) * c & m
        a ^= turn(k * c & m, 31) * d & m
    a, b = a ^ size, b ^ size
    a = (a + b) & m
    b = (b + a) & m
    a, b = mix(a), mix(b)
    a = (a + b) & m
    return f'{a:016X}{(b + a) & m:016X}'


def parameters(kind, housing, shapes):
    """Derive geometry from the same housing and numbered copper pads as the footprint."""
    sizes = {}
    for key, value in housing.items():
        if isinstance(value, dict):
            if key in ("height", "bodyDiameter") and "max" in value:
                value = value["max"]
            else:
                value = middle(value)
        sizes[key] = value
    pads = [p for p in shapes if p.kind == "pad" and p.pad_name and "topCopper" in p.layer]
    if not pads:
        raise ValueError("The model needs at least one numbered copper pad.")
    first = next((p for p in pads if str(p.pad_name) in ("1", "A1")), pads[0])
    sizes["first"] = (first.x, -first.y)
    if kind in ("bga", "lga", "cga") or (kind == "dfn" and len(pads) > 2):
        sizes["places"] = [(p.x, -p.y, 0) for p in pads]
    if kind == "pak":
        tab = max(pads, key=lambda p: p.width * p.height)
        sizes["rows"] = [-p.y for p in pads if p is not tab]
    return sizes


def build_step(kind, sizes, name, output):
    """Run in the optional CAD interpreter. KiCad itself need not load OpenCascade."""
    from .bodies import MAKERS
    from .solid import save

    if kind not in MAKERS:
        raise ValueError(f"No STEP generator for {kind}")
    save(MAKERS[kind](sizes), name, output)
    data = output.read_bytes()
    if not data.startswith(b"ISO-10303-21;") or not data.rstrip().endswith(b"END-ISO-10303-21;"):
        raise ValueError("Incomplete STEP file")
    try:
        from compression import zstd
        compressed = zstd.compress(data, level=15)
    except ImportError:
        import zstandard
        compressed = zstandard.ZstdCompressor(level=15).compress(data)
    return {"checksum": checksum(data), "data": base64.b64encode(compressed).decode("ascii")}


def worker():
    request = json.load(sys.stdin)
    output = Path("model.step")
    result = build_step(request["kind"], request["sizes"], request["name"], output)
    Path("result.json").write_text(json.dumps(result), encoding="ascii")


def generate_model(kind, housing, pattern):
    """Keep CAD libraries and native failures out of the plugin process."""
    kind = kind.lower()
    if kind == "sot89_5":
        kind = "sot89"
    if kind == "oscillator" and (housing.get("side-concave") or housing.get("side-flat")):
        kind = "oscillator_side"
    sizes = parameters(kind, housing, pattern.shapes)
    request = {"kind": kind, "sizes": sizes, "name": pattern.name}
    venv = Path.home() / ".kicad-library-manager" / "step"
    executable = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = os.environ.get("KICAD_LIBRARY_MANAGER_MODEL_PYTHON") or (
        str(executable) if executable.is_file() else sys.executable
    )
    root = Path(__file__).resolve().parent.parent
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "from kicad_footprint_generator.step_model import worker; worker()")
    with tempfile.TemporaryDirectory() as folder:
        try:
            proc = subprocess.run(
                [python, "-I", "-c", code, str(root)], cwd=folder,
                input=json.dumps(request, allow_nan=False).encode("ascii"),
                capture_output=True, timeout=120,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"Cannot run the STEP generator with {python}: {exc}") from exc
        if proc.returncode:
            error = proc.stderr.decode(errors="replace").strip().splitlines()
            detail = error[-1] if error else f"process exited with code {proc.returncode}"
            if "ModuleNotFoundError" in detail:
                detail += ("\nInstall the optional STEP dependencies or set "
                           "KICAD_LIBRARY_MANAGER_MODEL_PYTHON (see README).")
            raise RuntimeError(f"STEP generation failed for {kind}: {detail}")
        result = json.loads((Path(folder) / "result.json").read_text(encoding="ascii"))
    return dict(result, path=f"kicad-embed://{pattern.name}.step")
