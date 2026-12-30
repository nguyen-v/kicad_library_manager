"""Exercise the same defaults as Create footprint, without a GUI or KiCad."""
import base64
from importlib.util import find_spec
import json
import math
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from kicad_footprint_generator import step_model
from kicad_footprint_generator.form_model import KINDS, element_from_fields, schema_for_kind
from kicad_footprint_generator.generate import build_pattern, generate_footprint


def example(kind, density="N", method="minmax", **overrides):
    fields = {key: value for _, key, value, _ in schema_for_kind(kind)}
    fields.update(overrides)
    return element_from_fields(kind=kind, density=density, name="", fields=fields, calculation=method)


class GeneratorTests(unittest.TestCase):
    def test_all_forms_and_densities(self):
        for kind in KINDS:
            for method in ("nominal", "minmax"):
                for density in "LNM":
                    with self.subTest(kind=kind, method=method, density=density):
                        pattern = build_pattern(kind, example(kind, density, method))
                        self.assertTrue(pattern.name)
                        self.assertTrue(pattern.pads)
                        for pad in pattern.pads.values():
                            self.assertGreater(min(pad.width, pad.height), 0)
                            self.assertTrue(all(map(math.isfinite, (pad.x, pad.y, pad.width, pad.height))))

    def test_nominal_and_tolerance_goals(self):
        for method, width, height in (("nominal", 1, 0.26), ("minmax", 1.2, 0.30)):
            p = build_pattern("sop", example("sop", method=method))
            self.assertEqual(p.name, "SOP20P050_510X490X110L055X022N")
            self.assertAlmostEqual(p.pads["1"].width, width)
            self.assertAlmostEqual(p.pads["1"].height, height)
            self.assertLess(p.pads["1"].y, p.pads["2"].y)

    def test_grid_labels_and_contacts_survive_json(self):
        for kind in ("bga", "cga", "lga"):
            element = json.loads(json.dumps(example(kind, rowCount=10, columnCount=7)))
            pattern = build_pattern(kind, element)
            self.assertIn("J7", pattern.pads)
            self.assertNotIn("I1", pattern.pads)
            self.assertEqual(sum(s.property == "fiducial" for s in pattern.shapes), 4)
            sizes = step_model.parameters(kind, element["housing"], pattern.shapes)
            self.assertEqual(len(sizes["places"]), 70)
            self.assertEqual(sizes["first"], sizes["places"][0][:2])
            self.assertGreater(sizes["first"][1], 0)

    def test_exposed_pad_windows_and_vias(self):
        p = build_pattern("son", example("son", thermalPaste="windows", viaColumns=1, viaRows=2))
        tab = p.pads["15"]
        self.assertNotIn("topPaste", tab.layer)
        paste = [s for s in p.shapes if s.layer == ["topPaste"]]
        self.assertAlmostEqual(sum(s.width * s.height for s in paste), tab.width * tab.height * 0.6)
        vias = [s for s in p.shapes if s.hole]
        self.assertEqual([(v.pad_name, v.hole) for v in vias], [("15", .25)] * 2)
        with self.assertRaisesRegex(ValueError, "does not fit"):
            build_pattern("son", example("son", viaColumns=4, viaRows=4))

    def test_step_is_optional_and_failure_preserves_footprint(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(generate_footprint("chip", example("chip"), folder))
            before = path.read_bytes()
            self.assertNotIn(b"embedded_files", before)
            with patch.dict("os.environ", KICAD_LIBRARY_MANAGER_MODEL_PYTHON=str(path.parent / "missing")):
                with self.assertRaisesRegex(RuntimeError, "STEP generator"):
                    generate_footprint("chip", example("chip"), folder, with_model=True)
            self.assertEqual(path.read_bytes(), before)

    def test_name_override(self):
        element = example("sot89", leadCount=5)
        element["name"] = "SOT-89 test"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(generate_footprint("sot89", element, folder))
            self.assertEqual(path.stem, "SOT-89 test")
            self.assertIn('(module "SOT-89 test"', path.read_text(encoding="utf-8"))
            element["name"] = "../other"
            with self.assertRaises(ValueError):
                generate_footprint("sot89", element, folder)


@unittest.skipUnless(find_spec("build123d"), "optional STEP dependencies")
class StepTests(unittest.TestCase):
    def test_soic_bevel_intersects_drafted_wall_without_a_lip(self):
        from kicad_footprint_generator.bodies import molded
        body = molded(3.9, 4.725, .1, 2.9, bevel=.38)
        self.assertTrue(body.is_valid)
        self.assertEqual(len(body.solids()), 1)
        # Just below the upper edge the draft puts the wall outside the top face.
        left = -1.95 + 1.4 * math.sin(math.radians(8)) + .012
        self.assertFalse(body.is_inside((left - .03, 0, 2.52)))
        self.assertTrue(body.is_inside((left + .08, 0, 2.52)))

    def test_export_every_default_as_coloured_step(self):
        from kicad_footprint_generator.bodies import MAKERS
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader
        self.assertEqual(set(MAKERS), set(KINDS) - {"dip", "radial", "bridge", "mounting_hole"})
        with tempfile.TemporaryDirectory() as folder:
            for kind in MAKERS:
                with self.subTest(kind=kind):
                    element = example(kind)
                    pattern = build_pattern(kind, element)
                    sizes = step_model.parameters(kind, element["housing"], pattern.shapes)
                    path = Path(folder) / (kind + ".step")
                    data = step_model.build_step(kind, sizes, pattern.name, path)
                    self.assertEqual(data["checksum"], step_model.checksum(path.read_bytes()))
                    self.assertIn(b"COLOUR_RGB", path.read_bytes())
                    reader = STEPControl_Reader()
                    self.assertEqual(reader.ReadFile(str(path)), IFSelect_RetDone)
                    self.assertGreater(reader.TransferRoots(), 0)
                    self.assertFalse(reader.OneShape().IsNull())

    def test_embedded_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(generate_footprint("soic", example("soic"), folder, with_model=True))
            text = path.read_text(encoding="utf-8")
            self.assertIn(f'kicad-embed://{path.stem}.step', text)
            payload = base64.b64decode(re.search(r"\(data \|([^|]+)\|", text)[1])
            try:
                from compression import zstd
                data = zstd.decompress(payload)
            except ImportError:
                import zstandard
                data = zstandard.ZstdDecompressor().decompress(payload)
            self.assertTrue(data.startswith(b"ISO-10303-21;"))
            self.assertIn(step_model.checksum(data), text)
