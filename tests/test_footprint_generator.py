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
from kicad_footprint_generator.form_model import KINDS, element_from_fields, lead_example_changes, schema_for_kind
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

    def test_switch_lead_count(self):
        for kind, counts in (("sot223", (5, 6, 4)), ("dfn", (3, 4, 2)), ("side_concave", (4, 2))):
            fields = {key: value for _, key, value, _ in schema_for_kind(kind)}
            for count in counts:
                fields["leadCount"] = count
                fields.update(lead_example_changes(kind, fields))
                for density in "LNM":
                    for method in ("nominal", "minmax"):
                        with self.subTest(kind=kind, count=count, density=density, method=method):
                            p = build_pattern(kind, example(kind, density, method, **fields))
                            self.assertEqual(len(p.pads), count)
            fields["pitch"] = 1.13
            self.assertFalse(lead_example_changes(kind, fields))

    def test_reject_detached_or_overlapping_leads(self):
        for kind, count in (("sot223", 6), ("side_concave", 4), ("dfn", 3), ("dfn", 4)):
            with self.subTest(kind=kind, count=count), self.assertRaisesRegex(ValueError, "pitch"):
                build_pattern(kind, example(kind, leadCount=count))

    def test_dfn_offset_and_copper_clearance(self):
        fields = {"leadCount": 3, "pitch": .8, "leadWidth.min": .35, "leadWidth.max": .45,
                  "largePadLength.nom": .6, "largePadLength.min": .5, "largePadLength.max": .7}
        p = build_pattern("dfn", example("dfn", pitch2=.5, **fields))
        self.assertAlmostEqual(p.pads["3"].x, .5)
        self.assertLess(p.pads["1"].y, p.pads["2"].y)
        with self.assertRaisesRegex(ValueError, "overlap"):
            build_pattern("dfn", example("dfn", pitch2=.01, **fields))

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

    def test_stripes_fit_flat_top(self):
        from build123d import Solid
        from kicad_footprint_generator.bodies import MAKERS, on
        for kind in ("sod", "sodfl", "molded"):
            with self.subTest(kind=kind):
                element = example(kind, componentType="diode")
                pattern = build_pattern(kind, element)
                sizes = step_model.parameters(kind, element["housing"], pattern.shapes)
                body, _, stripe = MAKERS[kind](sizes)
                x0, y0, x1, y1 = on(Solid(body.shape), sizes["height"])
                box = Solid(stripe.shape).bounding_box()
                self.assertTrue(x0 < box.min.X < box.max.X < 0)
                self.assertTrue(y0 < box.min.Y < box.max.Y < y1)

    def test_dfn_terminals_and_markings(self):
        from build123d import Solid
        from kicad_footprint_generator import bodies, solid

        for what, count, mark in (("capacitor", 2, None), ("diode", 2, "band"),
                                  ("transistor", 3, "pin 1"), ("diode", 4, "pin 1")):
            with self.subTest(component=what, count=count):
                fields = {key: value for _, key, value, _ in schema_for_kind("dfn")}
                fields.update(componentType=what, leadCount=count)
                fields.update(lead_example_changes("dfn", fields))
                element = example("dfn", **fields)
                pattern = build_pattern("dfn", element)
                sizes = step_model.parameters("dfn", element["housing"], pattern.shapes)
                case, *parts = bodies.dfn(sizes)
                shell = Solid(case.shape)
                marks = [p for p in parts if p.name in ("band", "pin 1")]
                self.assertEqual([p.name for p in marks], [mark] if mark else [])
                if mark == "pin 1":
                    center = Solid(marks[0].shape).center()
                    self.assertGreater(center.X * sizes["first"][0], 0)
                    self.assertGreater(center.Y * sizes["first"][1], 0)
                if what == "capacitor":
                    self.assertEqual(case.colour, solid.rgb("ceramic"))
                    self.assertGreater(shell.bounding_box().min.Z, .04)
                for piece in parts:
                    if "contact" not in piece.name:
                        continue
                    for loc in piece.places:
                        foot = Solid(piece.shape.Moved(solid.place(*loc)))
                        self.assertAlmostEqual(foot.bounding_box().min.Z, 0, delta=1e-6)
                        self.assertLess(foot.distance_to(shell), 1e-6)
                        self.assertIsNone(shell & foot, "Metal occupies the same volume as the case")

    def check_assembly(self, shape, pattern, sizes):
        from build123d import Compound, Face, Pos, Wire

        model = Compound(shape)
        self.assertTrue(model.is_valid)
        bounds = model.bounding_box()
        self.assertAlmostEqual(bounds.min.Z, 0, delta=.0001)
        self.assertAlmostEqual(bounds.max.Z, sizes.get("height", sizes.get("bodyDiameter")), delta=.005)

        # Walk touching solids starting at the case. A lead can sit on copper
        # even when its other end stops short of the plastic.
        parts = sorted(model.solids(), key=lambda part: part.volume, reverse=True)
        connected = [parts.pop(0)]
        for part in connected:
            if not parts:
                break
            for other in parts[:]:
                if part.distance_to(other) < 1e-6:
                    connected.append(other)
                    parts.remove(other)
        self.assertFalse(parts, "Detached solids in the exported assembly")

        # Check the actual board plane after reimport. A tab may land on two
        # overlapping pads with the same number, as on SOT-89.
        feet = []
        for part in connected:
            box = part.bounding_box()
            if box.min.Z < .0001:
                feet.append((part, box))
        pads = [p for p in pattern.shapes if p.kind == "pad" and p.pad_name and "topCopper" in p.layer]
        self.assertEqual(len(feet), len({p.pad_name for p in pads}))
        landed = {}
        for p in pads:
            face = (Face(Wire.make_circle(p.width / 2)) if p.shape == "circle"
                    else Face.make_rect(p.width, p.height))
            face = Pos(p.x, -p.y) * face
            hits = [i for i, (foot, box) in enumerate(feet)
                    if box.min.X - p.width / 2 <= p.x <= box.max.X + p.width / 2
                    and box.min.Y - p.height / 2 <= -p.y <= box.max.Y + p.height / 2
                    and foot.distance_to(face) < 1e-6]
            self.assertEqual(len(hits), 1, p.pad_name)
            self.assertEqual(landed.setdefault(hits[0], p.pad_name), p.pad_name)
        self.assertEqual(len(landed), len(feet))

    def test_export_every_default_as_coloured_step(self):
        from kicad_footprint_generator.bodies import MAKERS
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader
        self.assertEqual(set(MAKERS), set(KINDS) - {"dip", "radial", "bridge", "mounting_hole"})
        with tempfile.TemporaryDirectory() as folder:
            variants = [("sot223", 5), ("sot223", 6), ("dfn", 3), ("dfn", 4),
                        ("side_concave", 4), ("sot89", 5)]
            for kind, count in [(k, None) for k in MAKERS] + variants:
                with self.subTest(kind=kind, count=count):
                    fields = {key: value for _, key, value, _ in schema_for_kind(kind)}
                    if count:
                        fields["leadCount"] = count
                        fields.update(lead_example_changes(kind, fields))
                    element = example(kind, **fields)
                    pattern = build_pattern(kind, element)
                    sizes = step_model.parameters(kind, element["housing"], pattern.shapes)
                    path = Path(folder) / (kind + ".step")
                    data = step_model.build_step(kind, sizes, pattern.name, path)
                    self.assertEqual(data["checksum"], step_model.checksum(path.read_bytes()))
                    self.assertIn(b"COLOUR_RGB", path.read_bytes())
                    reader = STEPControl_Reader()
                    self.assertEqual(reader.ReadFile(str(path)), IFSelect_RetDone)
                    self.assertGreater(reader.TransferRoots(), 0)
                    self.check_assembly(reader.OneShape(), pattern, sizes)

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
