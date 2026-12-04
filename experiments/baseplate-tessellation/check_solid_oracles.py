"""Run with SURFACE_ENVELOPE and WALL_DISTANCE pointing to the compiled programs."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from volume_difference import differences, solid


def fixture(path, offset):
    # A 6 x 3 x 1 plate with two unit-square, through-height holes.
    cells = {(x, y) for x in range(6) for y in range(3)} - {(1, 1), (4, 1)}
    polygons = []
    for x, y in sorted(cells):
        rim = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
        top = [(a + offset, b, 1) for a, b in rim]
        bottom = [(a + offset, b, 0) for a, b in rim]
        polygons.extend([top, bottom[::-1]])
        for i, (dx, dy) in enumerate([(0, -1), (1, 0), (0, 1), (-1, 0)]):
            if (x + dx, y + dy) not in cells:
                j = (i + 1) % 4
                polygons.append([bottom[i], bottom[j], top[j], top[i]])
    with path.open("w") as out:
        print("solid plate", file=out)
        for a, b, c, d in polygons:
            for face in [(a, b, c), (a, c, d)]:
                print("facet normal 0 0 0\nouter loop", file=out)
                for p in face:
                    print("vertex", *p, file=out)
                print("endloop\nendfacet", file=out)
        print("endsolid plate", file=out)


def run(tool, *paths):
    stdout = subprocess.check_output([os.environ[tool], *paths], text=True)
    return {line.split()[0]: float(line.split()[1]) for line in stdout.splitlines()}


class SolidOracles(unittest.TestCase):
    def test_known_translation(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / name for name in ("a.stl", "b.stl"))
            fixture(a, 0)
            fixture(b, 0.125)
            walls = run("WALL_DISTANCE", a)
            self.assertEqual(walls["pockets"], 2)
            self.assertAlmostEqual(walls["min_pocket_to_exterior_mm"], 1)
            self.assertAlmostEqual(walls["min_pocket_to_pocket_mm"], 2)
            self.assertEqual(run("SURFACE_ENVELOPE", a, b)["mutual_envelope_pass"], 0)
            close = Path(tmp) / "close.stl"
            fixture(close, 0.01)
            self.assertEqual(
                run("SURFACE_ENVELOPE", a, close)["mutual_envelope_pass"], 1
            )
            volumes = differences(solid(a), solid(b))
            self.assertAlmostEqual(volumes["reference_mm3"], 16)
            for name in ("added_mm3", "removed_mm3"):
                self.assertAlmostEqual(volumes[name], 0.625)


if __name__ == "__main__":
    unittest.main()
