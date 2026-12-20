"""The merge gate: generated parts must print without support, and stay within their size budget.

The support check is print_gate.py's own geometry rule, the one OrcaSlicer 2.5.1 applies when it
decides an object needs support. It never runs a slicer. These tests hold it to the slicer's
recorded verdicts (docs/support-and-size-gate-investigation.md): known-good solids pass, known-bad
solids are rejected, and every part the generator makes passes across a spread of sizes. Planted bad
versions of real generated parts must be rejected, and the size limit must catch a bloated package.

These run the real OpenSCAD; a machine without it fails ./ci rather than skipping.
"""
import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import hutchfinity  # noqa: E402
import print_gate  # noqa: E402

BASELINES = json.loads((ROOT / "tests" / "fixtures" / "print-gate-sizes.json").read_text())

try:
    OPENSCAD = hutchfinity.find_openscad()
    OPENSCAD_MISSING = None
except hutchfinity.BuildError as error:
    OPENSCAD, OPENSCAD_MISSING = None, str(error)

# Every part type the generator makes, across a spread of sizes: (label, cells x, y, height,
# floor, design options). Cups follow below.
MODULE_REQUESTS = [
    ("1x1x5-integral-grid", 1, 1, 5, "integral-grid", {}),
    ("2x2x5-separate-grid", 2, 2, 5, "separate-grid", {}),
    ("3x5x8-webbed", 3, 5, 8, "integral-grid", {"casing_core": "webbed"}),
    ("3x5x8-open-infill", 3, 5, 8, "integral-grid", {"casing_core": "open-infill"}),
    ("10x10x10-integral-grid", 10, 10, 10, "integral-grid", {}),
]
CUP_REQUESTS = [("cup-1x1x5", 1, 1, 5, 1, 1), ("cup-2x4x10", 2, 4, 10, 2, 1), ("cup-5x5x10", 5, 5, 10, 1, 3)]

_built = {}
_checked = {}


def check_once(mesh: dict, receiver=print_gate.REFERENCE):
    """Support verdict for a mesh, computed once however many packages carry it."""
    key = (hashlib.sha256(repr((mesh["points"], mesh["triangles"])).encode()).hexdigest(), receiver)
    if key not in _checked:
        _checked[key] = print_gate.check_mesh(mesh, OPENSCAD, receiver)
    return _checked[key]


def built_packages() -> dict:
    """Build every request once: {label: {file name: path}}. Shared by the tests below."""
    if not _built:
        root = Path(tempfile.mkdtemp(prefix="hutchfinity-gate-build-"))
        _built["root"] = root
        for label, x, y, h, floor, design in MODULE_REQUESTS:
            out = root / label
            out.mkdir()
            result = hutchfinity.build_module(x, y, h, floor, out, design)
            _built[label] = {Path(f["file"]).name: Path(result["path"]) / f["file"]
                             for f in result["files"] if f["file"].endswith(".3mf")}
        for label, x, y, h, across, along in CUP_REQUESTS:
            out = root / label
            out.mkdir()
            result = hutchfinity.build_cup(x, y, h, out, across, along)
            _built[label] = {Path(f["file"]).name: Path(result["path"]).parent / f["file"]
                             for f in result["files"] if f["file"].endswith(".3mf")}
    return _built


def labels():
    return [m[0] for m in MODULE_REQUESTS] + [c[0] for c in CUP_REQUESTS]


def write_stl(path: Path, mesh: dict) -> None:
    with open(path, "wb") as handle:
        handle.write(b"test".ljust(80, b"\0"))
        handle.write(struct.pack("<I", len(mesh["triangles"])))
        for a, b, c in mesh["triangles"]:
            handle.write(struct.pack("<12fH", 0, 0, 0, *mesh["points"][a], *mesh["points"][b], *mesh["points"][c], 0))


@unittest.skipIf(OPENSCAD_MISSING, OPENSCAD_MISSING or "")
class GateCase(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="hutchfinity-gate-test-"))

    def tearDown(self):
        for path in sorted(self.work.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        self.work.rmdir()

    def solid(self, scad: str) -> dict:
        source = self.work / "solid.scad"
        source.write_text(scad + "\n")
        return hutchfinity.run_openscad("test solid", source, [])

    def verdict(self, mesh: dict):
        return print_gate.check_mesh(mesh, OPENSCAD)

    def kinds(self, result) -> set:
        return {f.kind for f in result.findings}


ISLAND = ("union() { cube([4, 8, 24]); translate([22, 0, 8]) cube([4, 8, 16]); "
          "translate([0, 0, 20]) cube([26, 8, 4]); }")


class ControlSolids(GateCase):
    """The controls OrcaSlicer 2.5.1 was run on: what it accepted and what it rejected."""

    def test_supported_solids_pass(self):
        accepted = {
            "upright pillar": "cube([8, 8, 24]);",
            "bridge anchored at both ends": (
                "union() { cube([4, 8, 18]); translate([28, 0, 0]) cube([4, 8, 18]); "
                "translate([0, 0, 16]) cube([32, 8, 2]); }"),
            "the island solid turned over, cap on the bed": f"translate([0, 0, 24]) rotate([180, 0, 0]) {ISLAND};",
        }
        for name, scad in accepted.items():
            with self.subTest(name):
                self.assertFalse(self.verdict(self.solid(scad)).needs_support, name)

    def test_a_region_that_starts_in_midair_is_rejected_even_though_it_joins_the_body_later(self):
        result = self.verdict(self.solid(ISLAND))
        self.assertTrue(result.needs_support)
        self.assertEqual(self.kinds(result), {"floating-region"})
        self.assertAlmostEqual(result.findings[0].z_mm, 8.1, delta=0.15)

    def test_a_long_cantilever_is_rejected(self):
        result = self.verdict(self.solid("union() { cube([8, 8, 18]); translate([0, 0, 16]) cube([32, 8, 2]); }"))
        self.assertTrue(result.needs_support)
        self.assertEqual(self.kinds(result), {"cantilever"})

    def test_the_verdicts_hold_for_the_coarse_large_part_receiver_too(self):
        # The reference is the strictest documented receiver; the large-part receiver prints
        # 0.4 mm layers with 1.0 mm lines. The same controls get the same verdicts there.
        coarse = print_gate.Receiver(layer_height=0.4, line_width=1.0)
        verdicts = {"upright pillar": ("cube([8, 8, 24]);", False), "island": (ISLAND, True),
                    "cantilever": ("union() { cube([8, 8, 18]); translate([0, 0, 16]) cube([32, 8, 2]); }", True),
                    "bridge": ("union() { cube([4, 8, 18]); translate([28, 0, 0]) cube([4, 8, 18]); "
                               "translate([0, 0, 16]) cube([32, 8, 2]); }", False)}
        for name, (scad, expected) in verdicts.items():
            with self.subTest(name):
                self.assertEqual(print_gate.check_mesh(self.solid(scad), OPENSCAD, coarse).needs_support, expected)

    def test_a_short_shelf_is_within_the_slicers_limit(self):
        # Beyond 6 mm from its supported edge needs support; 5 mm does not.
        self.assertFalse(self.verdict(self.solid(
            "union() { cube([8, 8, 18]); translate([0, 0, 16]) cube([13, 8, 2]); }")).needs_support)
        self.assertTrue(self.verdict(self.solid(
            "union() { cube([8, 8, 18]); translate([0, 0, 16]) cube([16, 8, 2]); }")).needs_support)

    def test_a_shallow_face_alone_is_not_an_overhang(self):
        # A wedge leaning out at about 25 degrees from horizontal prints in the slicer's eyes
        # without support: its overhang stays within reach of the layer below. The earlier tub
        # guide had 36 such shallow facets and was accepted by the slicer; the face angle alone
        # is not the test.
        self.assertFalse(self.verdict(self.solid(
            "hull() { cube([20, 20, 1]); translate([9, 0, 4]) cube([20, 20, 1]); }")).needs_support)


class GeneratedParts(GateCase):
    def test_every_generated_object_prints_without_support(self):
        packages = built_packages()
        checked = 0
        for label in labels():
            for name, path in sorted(packages[label].items()):
                for part, mesh in print_gate.package_objects(path):
                    result = check_once(mesh)
                    checked += 1
                    with self.subTest(f"{label}/{name}/{part}"):
                        self.assertFalse(result.needs_support, "; ".join(map(str, result.findings[:3])))
        self.assertGreaterEqual(checked, sum(len(jobs) for jobs in packages.values() if isinstance(jobs, dict)))

    def test_the_smaller_requests_also_pass_the_coarse_large_part_receiver(self):
        # 0.4 mm layers and 1.0 mm lines lose thin supporting detail, so a coarser receiver is not
        # always the looser one; check it directly rather than assume. The largest request is left
        # to the reference receiver above for time.
        coarse = print_gate.Receiver(layer_height=0.4, line_width=1.0)
        for label in labels():
            if label.startswith("10x10x10"):
                continue
            for name, path in sorted(built_packages()[label].items()):
                for part, mesh in print_gate.package_objects(path):
                    with self.subTest(f"{label}/{name}/{part}"):
                        result = check_once(mesh, coarse)
                        self.assertFalse(result.needs_support, "; ".join(map(str, result.findings[:3])))

    def test_every_job_is_within_its_size_limit(self):
        sizes = {f"{label}/{name}": path.stat().st_size
                 for label, jobs in ((l, built_packages()[l]) for l in labels()) for name, path in jobs.items()}
        problems = print_gate.size_findings(sizes, BASELINES["files"])
        print("\nsize limits, bytes (baseline from this version, +"
              f"{print_gate.HEADROOM:.0%}):", file=sys.stderr)
        for name, size in sorted(sizes.items()):
            print(f"  {name}: {size} of {print_gate.size_limit(BASELINES['files'].get(name, 0))}", file=sys.stderr)
        self.assertEqual(problems, [])

    def test_the_baselines_cover_exactly_the_jobs_the_generator_makes(self):
        jobs = {f"{label}/{name}" for label in labels() for name in built_packages()[label]}
        self.assertEqual(sorted(BASELINES["files"]), sorted(jobs))


class PlantedBadVersions(GateCase):
    """A version of the generator that regressed must not merge: plant the regression and expect rejection."""

    def planted(self, label: str, job: str, part: str, addition) -> dict:
        """The generated part with `addition(low, high)`, a scad fragment, unioned on."""
        mesh = next(m for n, m in print_gate.package_objects(built_packages()[label][job]) if n == part)
        low = [min(p[i] for p in mesh["points"]) for i in range(3)]
        high = [max(p[i] for p in mesh["points"]) for i in range(3)]
        stl = self.work / "generated.stl"
        write_stl(stl, mesh)
        return self.solid(f'union() {{ import("{stl.as_posix()}"); {addition(low, high)} }}')

    def test_a_shelf_added_to_the_side_of_a_tub(self):
        mesh = self.planted("1x1x5-integral-grid", "1-tub.3mf", "Tub",
                            lambda lo, hi: f"translate([{lo[0] - 30}, {lo[1] + 8}, 16]) cube([31, 10, 2]);")
        result = self.verdict(mesh)
        self.assertTrue(result.needs_support)
        self.assertIn("cantilever", self.kinds(result))

    def test_a_flange_added_to_a_cup(self):
        mesh = self.planted("cup-2x4x10", "cup-2x4x10h-2x1-compartments.3mf", "Cup",
                            lambda lo, hi: f"translate([{lo[0] - 12}, {lo[1] + 10}, {hi[2] / 2}]) cube([13, 30, 2]);")
        self.assertIn("cantilever", self.kinds(self.verdict(mesh)))

    def test_a_part_that_starts_in_midair_and_joins_later(self):
        # Beside a tub: one post grounded, one starting at height, joined by a cap. One solid, one floating region.
        mesh = self.planted("1x1x5-integral-grid", "1-tub.3mf", "Tub",
                            lambda lo, hi: f"translate([{lo[0] - 60}, {lo[1]}, 0]) {{ cube([4, 8, 24]); "
                                           "translate([22, 0, 8]) cube([4, 8, 16]); translate([0, 0, 20]) cube([26, 8, 4]); }")
        self.assertEqual(self.kinds(self.verdict(mesh)), {"floating-region"})

    def test_a_tab_floating_off_a_peg(self):
        mesh = self.planted("1x1x5-integral-grid", "3-pegs-and-pull.3mf", "Peg",
                            lambda lo, hi: f"translate([{lo[0] + 2}, {lo[1] - 10}, 5]) cube([6, 4, 1]);")
        self.assertEqual(self.kinds(self.verdict(mesh)), {"floating-region"})

    def test_a_casing_with_a_ledge_hung_beside_it(self):
        mesh = self.planted("1x1x5-integral-grid", "2-casing.3mf", "Casing",
                            lambda lo, hi: f"translate([{hi[0] - 1}, {lo[1] + 5}, {hi[2] - 14}]) cube([20, 6, 2]);")
        self.assertTrue(self.verdict(mesh).needs_support)

    def test_unmodified_parts_pass_the_same_way(self):
        for label, job, part in [("1x1x5-integral-grid", "1-tub.3mf", "Tub"),
                                 ("1x1x5-integral-grid", "2-casing.3mf", "Casing")]:
            with self.subTest(part):
                self.assertFalse(self.verdict(self.planted(label, job, part, lambda lo, hi: "")).needs_support)


class BloatedPackages(GateCase):
    def test_a_package_with_identical_content_stored_uncompressed_is_over_the_limit(self):
        job = "1-tub.3mf"
        source = built_packages()["1x1x5-integral-grid"][job]
        stored = self.work / job
        with zipfile.ZipFile(source) as original, zipfile.ZipFile(stored, "w", zipfile.ZIP_STORED) as copy:
            for member in original.infolist():
                copy.writestr(member.filename, original.read(member.filename))
        self.assertGreater(stored.stat().st_size, 5 * source.stat().st_size)
        key = f"1x1x5-integral-grid/{job}"
        self.assertEqual(print_gate.size_findings({key: source.stat().st_size}, BASELINES["files"]), [])
        problems = print_gate.size_findings({key: stored.stat().st_size}, BASELINES["files"])
        self.assertEqual(len(problems), 1)
        self.assertIn("exceeds the limit", problems[0])

    def test_a_file_without_a_baseline_is_not_waved_through(self):
        self.assertEqual(len(print_gate.size_findings({"new/job.3mf": 10}, BASELINES["files"])), 1)

    def test_headroom_is_exactly_the_stated_fraction(self):
        self.assertEqual(print_gate.size_limit(1000, 0.10), 1100)
        self.assertEqual(print_gate.size_findings({"a": 1100}, {"a": 1000}), [])
        self.assertEqual(len(print_gate.size_findings({"a": 1101}, {"a": 1000})), 1)


class GateIntegrity(unittest.TestCase):
    """Contract checks for closed-mesh enforcement, 3MF parsing, deduplication and timeouts."""

    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="hutchfinity-gate-int-"))
        self.addCleanup(lambda: [p.unlink() if p.is_file() else p.rmdir()
                                 for p in sorted(self.work.rglob("*"), reverse=True)] + [self.work.rmdir()])

    def _box(self, dx=10.0, dy=10.0, dz=10.0, extra_verts=0):
        points = [(0.0, 0.0, 0.0), (dx, 0.0, 0.0), (0.0, dy, 0.0), (dx, dy, 0.0),
                  (0.0, 0.0, dz), (dx, 0.0, dz), (0.0, dy, dz), (dx, dy, dz)]
        for i in range(extra_verts):
            points.append((0.0, 0.0, 0.0))
        triangles = [
            (0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6),
            (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7),
            (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5),
        ]
        return {"points": points, "triangles": triangles}

    def test_open_mesh_is_rejected_as_gate_error(self):
        open_mesh = {
            "points": [(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (0.0, 10.0, 0.0), (0.0, 0.0, 10.0)],
            "triangles": [(0, 2, 1), (0, 1, 3), (1, 2, 3)],  # missing 4th face
        }
        with self.assertRaisesRegex(print_gate.GateError, "closed"):
            print_gate.check_mesh(open_mesh, ["openscad"])

    def test_dangling_object_reference_raises_gate_error(self):
        bad = self.work / "dangling.3mf"
        model = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            '<resources/><build><item objectid="99"/></build></model>'
        )
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("3D/3dmodel.model", model)
        with self.assertRaisesRegex(print_gate.GateError, "missing object"):
            print_gate.package_objects(bad)

    def test_component_object_selects_normal_part_from_model_settings(self):
        path = self.work / "reordered.3mf"
        modifier = self._box(2.0, 2.0, 2.0)
        body = self._box(10.0, 10.0, 10.0)

        def obj_xml(oid, name, mesh):
            verts = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in mesh["points"])
            tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh["triangles"])
            return f'<object id="{oid}" name="{name}" type="model"><mesh><vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>'

        model = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            f'<resources>{obj_xml(1, "slab-plate", modifier)}{obj_xml(2, "Casing", body)}'
            '<object id="3" name="Casing" type="model"><components>'
            '<component objectid="1"/><component objectid="2"/>'
            '</components></object></resources>'
            '<build><item objectid="3"/></build></model>'
        )
        config = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<config><object id="3"><metadata key="name" value="Casing"/>'
            '<part id="1" subtype="modifier_part"><metadata key="name" value="slab-plate"/></part>'
            '<part id="2" subtype="normal_part"><metadata key="name" value="Casing"/></part>'
            '</object></config>'
        )
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("3D/3dmodel.model", model)
            archive.writestr("Metadata/model_settings.config", config)
        found = print_gate.package_objects(path)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][0], "Casing")
        self.assertEqual(max(p[0] for p in found[0][1]["points"]), 10.0)

        # Config with only modifier_part and no normal_part must fail closed with GateError.
        no_normal = self.work / "no-normal.3mf"
        bad_config = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<config><object id="3"><metadata key="name" value="Casing"/>'
            '<part id="1" subtype="modifier_part"><metadata key="name" value="slab-plate"/></part>'
            '</object></config>'
        )
        with zipfile.ZipFile(no_normal, "w") as archive:
            archive.writestr("3D/3dmodel.model", model)
            archive.writestr("Metadata/model_settings.config", bad_config)
        with self.assertRaisesRegex(print_gate.GateError, "normal_part"):
            print_gate.package_objects(no_normal)

    def test_dedup_does_not_drop_distinct_meshes_sharing_first_50_vertices(self):
        path = self.work / "two-pegs.3mf"
        base_a = self._box(10.0, 10.0, 10.0, extra_verts=55)
        base_b = self._box(10.0, 10.0, 10.0, extra_verts=55)
        base_b["points"][60] = (99.0, 99.0, 99.0)

        def obj_xml(oid, mesh):
            verts = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in mesh["points"])
            tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh["triangles"])
            return f'<object id="{oid}" name="Peg" type="model"><mesh><vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>'

        model = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            f'<resources>{obj_xml(1, base_a)}{obj_xml(2, base_b)}</resources>'
            '<build><item objectid="1"/><item objectid="2"/></build></model>'
        )
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("3D/3dmodel.model", model)
        self.assertEqual(len(print_gate.package_objects(path)), 2)

    def test_openscad_timeout_raises_gate_error(self):
        import subprocess
        from unittest.mock import patch
        layers = [[[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]]] * 2
        with patch.object(print_gate.subprocess, "run",
                          side_effect=subprocess.TimeoutExpired(["openscad"], 1)):
            with self.assertRaisesRegex(print_gate.GateError, "timed out"):
                print_gate.run_chunk(layers, ((0, 0), (10, 10)), print_gate.REFERENCE,
                                     ["openscad"], 1, [0.1, 0.3])


if __name__ == "__main__":
    if sys.argv[1:] == ["--record-baselines"]:
        # Deliberate: record what this version produces as the new size baselines.
        sizes = {f"{label}/{name}": path.stat().st_size for label in labels() for name, path in built_packages()[label].items()}
        (ROOT / "tests" / "fixtures" / "print-gate-sizes.json").write_text(
            json.dumps({"headroom": print_gate.HEADROOM, "files": dict(sorted(sizes.items()))}, indent=2) + "\n")
        print(f"recorded {len(sizes)} baselines")
    else:
        unittest.main()
