"""Tests for the dual-face 6x1.5 mm plain-round-bore magnet coupon (issue #30).

Contract tests run everywhere without OpenSCAD. Geometry, STL export,
zero-warning/zero-error rendering, dual-face dimensional parity, 8B control
equivalence, engraved label verification, and print-gate checks run under
OpenSCAD (and with zero skips in ./ci).
"""
import ast
import itertools
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import hutchfinity  # noqa: E402
import print_gate  # noqa: E402

OPENSCAD = (os.environ.get("OPENSCAD_BIN") or shutil.which("openscad")
            or (hutchfinity.MAC_APP if Path(hutchfinity.MAC_APP).is_file() else None))
BACKEND = []
if OPENSCAD:
    help_result = subprocess.run([OPENSCAD, "--help"], text=True, capture_output=True)
    if "--backend" in help_result.stdout + help_result.stderr:
        BACKEND = ["--backend=Manifold"]

COUPON = ROOT / "scad" / "testbed" / "magnet_round_bore_coupon.scad"
MAGNET_WELL = ROOT / "scad" / "magnet_well.scad"

EXPECTED_PLAIN_BORES = [5.90, 5.95, 6.00, 6.05, 6.10, 6.15, 6.20, 6.25, 6.30]
EXPECTED_PLAIN_LABELS = [f"{diameter:.2f}" for diameter in EXPECTED_PLAIN_BORES]
CONTROL_8B = {
    "bore_diameter": 6.10,
    "rib_tip_diameter": 5.60,
    "rib_count": 8,
    "rib_width": 0.80,
    "label": "8B",
}
EXPECTED_WELL_DEPTH = 2.30
EXPECTED_WELL_CHAMFER = 0.30
EXPECTED_PLATE_SIZE = [94.0, 54.0, 8.0]
NOZZLE_DIAMETER = 0.8  # the production process this coupon is judged on (issue #30)


class CouponContract(unittest.TestCase):
    """Source-level contract checks that run even on hosts without OpenSCAD."""

    def test_coupon_source_exists_with_semver_and_shared_cutter(self):
        self.assertTrue(COUPON.is_file(), f"missing coupon source: {COUPON}")
        source = COUPON.read_text(encoding="utf-8")
        self.assertRegex(source, re.compile(r"^// version: \d+\.\d+\.\d+$", re.M),
                         msg="SCAD header must declare semver")
        self.assertIn("use <../magnet_well.scad>;", source)
        self.assertIn("hutchfinity_magnet_well_cut(", source)

    def test_sweep_control_depth_chamfer_and_dual_face_labels_are_declared(self):
        source = COUPON.read_text(encoding="utf-8")
        for label in EXPECTED_PLAIN_LABELS:
            with self.subTest(label=label):
                self.assertIn(f'"{label}"', source)
        self.assertIn('"8B"', source)
        self.assertRegex(source, r"\bCONTROL_8B_BORE_DIAMETER\s*=\s*6\.10\b")
        self.assertRegex(source, r"\bCONTROL_8B_RIB_TIP_DIAMETER\s*=\s*5\.60\b")
        self.assertRegex(source, r"\bCONTROL_8B_RIB_COUNT\s*=\s*8\b")
        self.assertRegex(source, r"\bCONTROL_8B_RIB_WIDTH\s*=\s*0\.80\b")
        self.assertRegex(source, r"\bWELL_DEPTH\s*=\s*2\.30\b")
        self.assertRegex(source, r"\bWELL_CHAMFER\s*=\s*0\.30\b")
        self.assertIn("TOP", source)
        self.assertIn("BED", source)

    def test_braces_brackets_and_parentheses_are_balanced(self):
        source = COUPON.read_text(encoding="utf-8")
        stripped = re.sub(r"//.*", "", source)
        stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.S)
        stripped = re.sub(r'"(?:\\.|[^"\\])*"', '""', stripped)
        stack = []
        pairs = {")": "(", "]": "[", "}": "{"}
        for ch in stripped:
            if ch in "([{":
                stack.append(ch)
            elif ch in pairs:
                self.assertTrue(stack and stack[-1] == pairs[ch], f"unmatched {ch}")
                stack.pop()
        self.assertEqual(stack, [], f"unclosed delimiters: {stack}")


@unittest.skipUnless(OPENSCAD, "OpenSCAD is required for geometric evidence")
class CouponGeometry(unittest.TestCase):
    """Real OpenSCAD STL export, geometry, labeling, and print-gate checks."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)

    def run_scad(self, scad_path: Path, output: Path):
        command = [OPENSCAD, *BACKEND, "--export-format=binstl", "-o", str(output), str(scad_path)]
        result = subprocess.run(command, text=True, capture_output=True, timeout=180)
        return result, result.stdout + result.stderr

    def render(self, text: str, *, empty: bool = False):
        source, output = self.work / "test.scad", self.work / "test.stl"
        source.write_text(text, encoding="utf-8")
        output.unlink(missing_ok=True)
        result, log = self.run_scad(source, output)
        self.assertNotIn("ERROR:", log)
        self.assertNotIn("WARNING:", log)
        if empty:
            self.assertIn("Current top level object is empty", log)
            self.assertFalse(output.exists(), log)
            return None
        self.assertEqual(result.returncode, 0, log)
        self.assertTrue(output.exists(), log)
        mesh = hutchfinity.read_stl(output)
        self.assertTrue(mesh["closed"], log)
        return mesh

    def render_or_none(self, text: str):
        source, output = self.work / "probe.scad", self.work / "probe.stl"
        source.write_text(text, encoding="utf-8")
        output.unlink(missing_ok=True)
        result, log = self.run_scad(source, output)
        self.assertNotIn("ERROR:", log)
        self.assertNotIn("WARNING:", log)
        if "Current top level object is empty" in log and not output.exists():
            return None
        self.assertEqual(result.returncode, 0, log)
        self.assertTrue(output.exists(), log)
        return hutchfinity.read_stl(output)

    def echoes(self, expressions):
        source, output = self.work / "echoes.scad", self.work / "echoes.csg"
        source.write_text(
            f"use <{COUPON}>;\n" + "\n".join(f"echo({expr});" for expr in expressions) + "\n",
            encoding="utf-8",
        )
        result = subprocess.run([OPENSCAD, "-o", str(output), str(source)],
                                text=True, capture_output=True, timeout=120)
        log = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, log)
        self.assertNotIn("WARNING:", log)
        self.assertNotIn("ERROR:", log)
        values = [ast.literal_eval(line.removeprefix("ECHO: "))
                  for line in result.stderr.splitlines() if line.startswith("ECHO: ")]
        self.assertEqual(len(values), len(expressions))
        return values

    def layout_metadata(self):
        specs, plate = self.echoes(["round_bore_coupon_specs()", "round_bore_coupon_plate_size()"])
        exprs = []
        for spec in specs:
            row, col = spec[0], spec[1]
            exprs.append(f'round_bore_coupon_well_center({row}, {col}, "top")')
            exprs.append(f'round_bore_coupon_well_center({row}, {col}, "bed")')
            exprs.append(f'round_bore_coupon_label_center({row}, {col}, "top")')
            exprs.append(f'round_bore_coupon_label_center({row}, {col}, "bed")')
        coords = self.echoes(exprs)
        entries = []
        for i, spec in enumerate(specs):
            top_well, bed_well, top_lbl, bed_lbl = coords[4 * i:4 * i + 4]
            entries.append({
                "row": spec[0],
                "col": spec[1],
                "bore": spec[2],
                "tip": spec[3],
                "rib_count": spec[4],
                "rib_width": spec[5],
                "label": spec[6],
                "top_well": top_well,
                "bed_well": bed_well,
                "top_label": top_lbl,
                "bed_label": bed_lbl,
            })
        return entries, plate

    def test_stl_export_renders_closed_single_solid_without_warnings_or_errors(self):
        stl = self.work / "magnet_round_bore_coupon.stl"
        result, log = self.run_scad(COUPON, stl)
        self.assertEqual(result.returncode, 0, log)
        self.assertNotIn("WARNING:", log)
        self.assertNotIn("ERROR:", log)
        self.assertTrue(stl.is_file(), log)
        self.assertGreater(stl.stat().st_size, 84)
        mesh = hutchfinity.read_stl(stl)
        self.assertTrue(mesh["closed"], log)
        self.assertEqual(mesh["pieces"], 1)
        self.assertEqual(mesh["size_mm"], EXPECTED_PLATE_SIZE)
        for coord in mesh["low"]:
            self.assertAlmostEqual(coord, 0.0, delta=0.001)

    def test_coupon_needs_no_support_on_reference_and_coarse_receivers(self):
        mesh = hutchfinity.run_openscad("magnet round-bore coupon", COUPON, [])
        self.assertEqual(mesh["pieces"], 1)
        openscad = hutchfinity.find_openscad()
        for label, receiver in (
            ("reference", print_gate.REFERENCE),
            ("coarse", print_gate.Receiver(layer_height=0.4, line_width=1.0)),
        ):
            with self.subTest(receiver=label):
                verdict = print_gate.check_mesh(mesh, openscad, receiver)
                self.assertFalse(verdict.needs_support, "; ".join(map(str, verdict.findings[:3])))

    def test_exported_specs_cover_sweep_and_8b_control_with_clearances(self):
        entries, plate = self.layout_metadata()
        self.assertEqual(plate, EXPECTED_PLATE_SIZE)
        self.assertEqual(len(entries), 10)

        plain = entries[:9]
        self.assertEqual([round(e["bore"], 2) for e in plain], EXPECTED_PLAIN_BORES)
        self.assertEqual([round(e["tip"], 2) for e in plain], EXPECTED_PLAIN_BORES)
        self.assertEqual([e["label"] for e in plain], EXPECTED_PLAIN_LABELS)

        ctrl = entries[9]
        self.assertAlmostEqual(ctrl["bore"], CONTROL_8B["bore_diameter"], delta=1e-6)
        self.assertAlmostEqual(ctrl["tip"], CONTROL_8B["rib_tip_diameter"], delta=1e-6)
        self.assertEqual(ctrl["rib_count"], CONTROL_8B["rib_count"])
        self.assertAlmostEqual(ctrl["rib_width"], CONTROL_8B["rib_width"], delta=1e-6)
        self.assertEqual(ctrl["label"], CONTROL_8B["label"])

        max_mouth_r = (max(EXPECTED_PLAIN_BORES) + 2 * EXPECTED_WELL_CHAMFER) / 2
        for face_key in ("top_well", "bed_well"):
            centers = [e[face_key] for e in entries]
            for cx, cy in centers:
                self.assertGreaterEqual(min(cx, plate[0] - cx, cy, plate[1] - cy) - max_mouth_r, 7.0)
            for a, b in itertools.combinations(centers, 2):
                self.assertGreaterEqual(math.dist(a, b), 18.0 - 1e-6)
        for e in entries:
            self.assertAlmostEqual(e["bed_well"][0], plate[0] - e["top_well"][0], delta=1e-6)
            self.assertAlmostEqual(e["bed_well"][1], e["top_well"][1], delta=1e-6)

    def test_all_plain_round_bores_match_diameter_depth_and_chamfer_on_both_faces(self):
        entries, plate = self.layout_metadata()
        plain = entries[:9]
        plate_z = plate[2]

        def face_cylinders(d_delta: float, z_lo: float, z_hi: float) -> str:
            parts = []
            for e in plain:
                bx, by = e["bed_well"]
                tx, ty = e["top_well"]
                d = e["bore"] + d_delta
                h = z_hi - z_lo
                parts.append(f"translate([{bx}, {by}, {z_lo}]) cylinder(d={d:.4f}, h={h:.4f}, $fn=64);")
                parts.append(f"translate([{tx}, {ty}, {plate_z - z_hi}]) cylinder(d={d:.4f}, h={h:.4f}, $fn=64);")
            return "union() {\n" + "\n".join(parts) + "\n}"

        # Every plain round bore clears d - 0.04 mm down to 2.25 mm on both faces.
        self.render(f"""
use <{COUPON}>;
intersection() {{
    magnet_round_bore_coupon();
    {face_cylinders(-0.04, 0.05, 2.25)}
}}
""", empty=True)

        # Every plain round bore engages solid wall at d + 0.04 mm below the 0.30 mm chamfer.
        contact = self.render(f"""
use <{COUPON}>;
intersection() {{
    magnet_round_bore_coupon();
    {face_cylinders(+0.04, 0.40, 2.20)}
}}
""")
        self.assertEqual(contact["pieces"], 18)

        # Every plain round bore has the 0.30 mm lead-in chamfer flaring the opening on both faces.
        self.render(f"""
use <{COUPON}>;
intersection() {{
    magnet_round_bore_coupon();
    {face_cylinders(+0.30, 0.01, 0.05)}
}}
""", empty=True)

        # Solid separator core remains completely intact past the 2.30 mm well depth.
        self.render(f"""
use <{COUPON}>;
difference() {{
    translate([0.01, 0.01, 2.35]) cube([{plate[0] - 0.02}, {plate[1] - 0.02}, {plate_z - 4.70}]);
    magnet_round_bore_coupon();
}}
""", empty=True)

        # Directly measure void depth and mid-depth circular diameter at sweep endpoints and middle.
        for label in ("5.90", "6.10", "6.30"):
            e = next(item for item in plain if item["label"] == label)
            for face_name, center, z_void, z_slice in (
                ("bed", e["bed_well"], 0.0, 1.20),
                ("top", e["top_well"], plate_z - 2.60, plate_z - 1.40),
            ):
                with self.subTest(bore=label, face=face_name):
                    void = self.render(f"""
use <{COUPON}>;
difference() {{
    translate([{center[0]}, {center[1]}, {z_void}]) cylinder(d={e['bore'] + 2.0}, h=2.60, $fn=64);
    magnet_round_bore_coupon();
}}
""")
                    self.assertEqual(void["pieces"], 1)
                    self.assertAlmostEqual(void["size_mm"][2], EXPECTED_WELL_DEPTH, delta=0.02)

                    mid = self.render(f"""
use <{COUPON}>;
difference() {{
    translate([{center[0]}, {center[1]}, {z_slice}]) cylinder(d={e['bore'] + 2.0}, h=0.20, $fn=64);
    magnet_round_bore_coupon();
}}
""")
                    self.assertEqual(mid["pieces"], 1)
                    self.assertAlmostEqual(mid["size_mm"][0], e["bore"], delta=0.01)
                    self.assertAlmostEqual(mid["size_mm"][1], e["bore"], delta=0.01)

    def test_8b_control_matches_shared_magnet_well_cutter_on_both_faces(self):
        entries, plate = self.layout_metadata()
        ctrl = entries[9]
        plate_z = plate[2]
        bx, by = ctrl["bed_well"]
        tx, ty = ctrl["top_well"]

        # Exact equivalence with hutchfinity_magnet_well_cut from scad/magnet_well.scad on both faces.
        for face_name, cx, cy, z_box, ref_call in (
            (
                "bed", bx, by, 0.0,
                f"hutchfinity_magnet_well_cut([{bx}, {by}], 6.10, 5.60, 2.30, 0.30, 8, 0.80, $fn=64);"
            ),
            (
                "top", tx, ty, plate_z - 2.60,
                f"translate([{tx}, {ty}, {plate_z}]) rotate([180, 0, 0]) "
                "hutchfinity_magnet_well_cut([0, 0], 6.10, 5.60, 2.30, 0.30, 8, 0.80, $fn=64);"
            ),
        ):
            with self.subTest(face=face_name):
                coupon_void = (
                    f"difference() {{ translate([{cx}, {cy}, {z_box}]) cylinder(d=8.0, h=2.60, $fn=64); "
                    "magnet_round_bore_coupon(); }"
                )
                ref_void = (
                    f"intersection() {{ translate([{cx}, {cy}, {z_box}]) cylinder(d=8.0, h=2.60, $fn=64); "
                    f"{ref_call} }}"
                )
                for expr in (
                    f"difference() {{ {coupon_void}; {ref_void}; }}",
                    f"difference() {{ {ref_void}; {coupon_void}; }}",
                ):
                    diff = self.render_or_none(f"use <{COUPON}>;\nuse <{MAGNET_WELL}>;\n{expr}")
                    if diff is not None:
                        self.assertLess(diff["volume_mm3"], 1e-3)

        # 5.55 mm clears the 5.60 mm rib-tip circle on both faces.
        self.render(f"""
use <{COUPON}>;
intersection() {{
    magnet_round_bore_coupon();
    union() {{
        translate([{bx}, {by}, 0.05]) cylinder(d=5.55, h=2.20, $fn=64);
        translate([{tx}, {ty}, {plate_z - 2.25}]) cylinder(d=5.55, h=2.20, $fn=64);
    }}
}}
""", empty=True)

        # 5.80 mm (0.20 mm over the 5.60 mm rib tip, 0.30 mm inside the 6.10 mm bore)
        # engages exactly 8 distinct inward ribs on each face (16 total).
        ribs = self.render(f"""
use <{COUPON}>;
intersection() {{
    magnet_round_bore_coupon();
    union() {{
        translate([{bx}, {by}, 0.40]) cylinder(d=5.80, h=1.80, $fn=64);
        translate([{tx}, {ty}, {plate_z - 2.20}]) cylinder(d=5.80, h=1.80, $fn=64);
    }}
}}
""")
        self.assertEqual(ribs["pieces"], 16)

        # 0.30 mm lead-in chamfer flares the 8B mouth to 6.70 mm (clears 6.40 mm probe).
        self.render(f"""
use <{COUPON}>;
intersection() {{
    magnet_round_bore_coupon();
    union() {{
        translate([{bx}, {by}, 0.01]) cylinder(d=6.40, h=0.04, $fn=64);
        translate([{tx}, {ty}, {plate_z - 0.05}]) cylinder(d=6.40, h=0.04, $fn=64);
    }}
}}
""", empty=True)

    def test_label_strokes_are_wide_enough_for_the_production_nozzle(self):
        """Marks narrower than the nozzle smear shut, so a printed size could not be read."""
        entries, plate = self.layout_metadata()
        zones = [(e["label"], e[f"{face}_label"], 8.5, face) for e in entries for face in ("top", "bed")]
        zones += [("face-id", [plate[0] / 2, plate[1] / 2], 22.0, face) for face in ("top", "bed")]
        for label, (x, y), half_width, face in zones:
            cut_z = plate[2] - 0.4 if face == "top" else 0.4
            marks = f"""
                difference() {{
                    translate([{x - half_width}, {y - 3.5}]) square([{2 * half_width}, 7]);
                    projection(cut=true) translate([0, 0, {-cut_z}]) magnet_round_bore_coupon();
                }}
            """
            nozzle_r = NOZZLE_DIAMETER / 2
            whole = self.render(f"use <{COUPON}>;\nlinear_extrude(1) {{ {marks} }}")
            traced = self.render_or_none(
                f"use <{COUPON}>;\n$fn=24; linear_extrude(1) "
                f"offset(r={nozzle_r}) offset(r=-{nozzle_r}) {{ {marks} }}")
            share = traced["volume_mm3"] / whole["volume_mm3"] if traced else 0.0
            with self.subTest(label=label, face=face):
                self.assertGreater(share, 0.90, f"only {share:.0%} of the mark is as wide as the nozzle")

    def test_readable_labels_engraved_and_properly_oriented_on_both_faces(self):
        entries, plate = self.layout_metadata()
        plate_x, plate_y, plate_z = plate

        boxes = []
        for e in entries:
            tx, ty = e["top_label"]
            bx, by = e["bed_label"]
            boxes.append((f"top:{e['label']}", tx - 8.5, tx + 8.5, ty - 3.0, ty + 3.0, plate_z - 0.79, plate_z - 0.01))
            boxes.append((f"bed:{e['label']}", bx - 8.5, bx + 8.5, by - 3.0, by + 3.0, 0.01, 0.79))
        boxes.append(("top:face-id", plate_x / 2 - 21.0, plate_x / 2 + 21.0,
                      plate_y / 2 - 3.0, plate_y / 2 + 3.0, plate_z - 0.79, plate_z - 0.01))
        boxes.append(("bed:face-id", plate_x / 2 - 21.0, plate_x / 2 + 21.0,
                      plate_y / 2 - 3.0, plate_y / 2 + 3.0, 0.01, 0.79))

        box_scad = "\n".join(
            f"translate([{x0}, {y0}, {z0}]) cube([{x1 - x0}, {y1 - y0}, {z1 - z0}]);"
            for _, x0, x1, y0, y1, z0, z1 in boxes
        )
        engraved = self.render(f"""
use <{COUPON}>;
difference() {{
    union() {{
        {box_scad}
    }}
    magnet_round_bore_coupon();
}}
""")
        self.assertGreater(engraved["volume_mm3"], 10.0)
        for name, x0, x1, y0, y1, z0, z1 in boxes:
            pts = [p for p in engraved["points"]
                   if x0 - 0.01 <= p[0] <= x1 + 0.01 and y0 - 0.01 <= p[1] <= y1 + 0.01
                   and z0 - 0.01 <= p[2] <= z1 + 0.01]
            with self.subTest(label=name):
                self.assertGreaterEqual(len(pts), 12, f"label {name} appears unengraved")

        # Flipping the coupon 180 deg around Y maps BED bore labels identically onto TOP bore labels.
        label_strips = (
            f"union() {{ translate([1, 1, {plate_z - 0.90}]) cube([{plate_x - 2}, 9.5, 1.0]); "
            f"translate([1, {plate_y - 10.5}, {plate_z - 0.90}]) cube([{plate_x - 2}, 9.5, 1.0]); }}"
        )
        top_part = f"intersection() {{ magnet_round_bore_coupon(); {label_strips} }}"
        flipped_bed_part = (
            f"intersection() {{ translate([{plate_x}, 0, {plate_z}]) rotate([0, 180, 0]) "
            f"magnet_round_bore_coupon(); {label_strips} }}"
        )
        for expr in (
            f"difference() {{ {top_part}; {flipped_bed_part}; }}",
            f"difference() {{ {flipped_bed_part}; {top_part}; }}",
        ):
            diff = self.render_or_none(f"use <{COUPON}>;\n{expr}")
            if diff is not None:
                self.assertLess(diff["volume_mm3"], 0.05)

        # Negative control: TOP vs BED face-ID labels in the center strip must differ.
        center_strip = f"translate([20, 23, {plate_z - 0.90}]) cube([{plate_x - 40}, 8.0, 1.0]);"
        center_diff = self.render_or_none(f"""
use <{COUPON}>;
difference() {{
    intersection() {{ magnet_round_bore_coupon(); {center_strip} }}
    intersection() {{
        translate([{plate_x}, 0, {plate_z}]) rotate([0, 180, 0]) magnet_round_bore_coupon();
        {center_strip}
    }}
}}
""")
        self.assertIsNotNone(center_diff)
        self.assertGreater(center_diff["volume_mm3"], 1.0)


if __name__ == "__main__":
    unittest.main()
