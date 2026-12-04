---
sensitivity: public
version: 1.0.0
---

# Fine candidate mesh comparison

The Mini, Regular, and Mega meshes each pass a **0.05 mm symmetric full-surface distance bound**. The thinnest exterior rim loses 0.001194 mm, while the thinnest pocket-to-pocket land gains 0.003972 mm. Both changes fit the previously declared 0.01 mm functional-datum budget. These results apply to the six SHA-256 values in the [baseline and candidate tables](issue-42-evidence.md). All six regenerated files matched those values byte for byte, using the official OpenSCAD 2026.09.23 x86_64 snapshot, Manifold backend, and the pinned vendor file and matrix settings.

| Class | Pockets checked | Full-surface upper bound (mm) | Material removed (mm³) | Material added (mm³) |
|---|---:|---:|---:|---:|
| Mini | 96 | 0.05 | 15.624796 | 43.371870 |
| Regular | 192 | 0.05 | 19.093848 | 86.704900 |
| Mega | 288 | 0.05 | 22.562900 | 130.037929 |

| Minimum 3D separation, all classes (mm) | Baseline | Fine |
|---|---:|---:|
| Pocket wall to exterior wall | 0.740000 | 0.738806 |
| Distinct pocket walls | 1.480000 | 1.483972 |

**Surface.** CGAL 5.6 constructs a conservative polyhedral envelope of all reference triangles at the declared tolerance. It tests every entire candidate triangle against that union, then repeats with the roles reversed. Passing both directions bounds the symmetric Hausdorff distance, including the planar caps, long triangulation diagonals and corner pockets. The result is an upper bound. It does not estimate the exact maximum or imply that a particular point on one mesh corresponds to a particular feature on the other. The existing pocket-specific and percentile diagnostics provide that additional sampled evidence. See [CGAL's polyhedral envelope construction](https://doc.cgal.org/5.6/Polygon_mesh_processing/index.html#PMPEnvelope).

**Wall thickness.** Remove only faces exactly on the upper and lower cap planes; reject horizontal faces at intermediate heights. Shared edges partition the remaining faces into one exterior and one through-height wall per pocket. For each distinct wall pair, compute the minimum Euclidean distance between its closed triangles. Bounding-box lower bounds discard pairs that cannot improve the current minimum. The two reported minima include full-height sloped walls and corner geometry, with no slice spacing parameter. They describe material between distinct pockets and between a pocket and the exterior, not a general medial-axis thickness definition for arbitrary solids. The meshes were already audited for manifoldness, consistent orientation and genus.

**Volume.** Manifold 3.5.5 computes both oriented solid differences with double-precision coordinates. The measurements distinguish local material addition from removal that a net volume could cancel. The difference between added and removed volume agrees with the direct solid volume change within 0.000001 mm³ in each class. No separate acceptance threshold was declared for total displaced volume. The numerical Boolean results measure change, while the surface, wall and datum budgets constrain its geometric consequences.

**Physical gate.** Physical engagement remains open. Use the pinned fine candidate and representative feet for center, edge and corner pockets through issue #37 before adopting production flags or approving a batch.

## Reproduction

From this experiment directory, with a C++17 compiler, CGAL 5.6 development headers, GMP and MPFR installed:

```sh
c++ -std=c++17 -O2 surface_envelope.cpp -lgmp -lmpfr -o /tmp/hutch-surface-envelope
c++ -std=c++17 -O2 wall_distance.cpp -lgmp -lmpfr -o /tmp/hutch-wall-distance
python3 -m venv /tmp/hutch-solid-env
/tmp/hutch-solid-env/bin/pip install manifold3d==3.5.5 numpy==2.5.5
SURFACE_ENVELOPE=/tmp/hutch-surface-envelope WALL_DISTANCE=/tmp/hutch-wall-distance \
  /tmp/hutch-solid-env/bin/python check_solid_oracles.py
```

For each hash-verified baseline/candidate pair from the runner, use:

```sh
/tmp/hutch-surface-envelope "$baseline" "$candidate"
/tmp/hutch-wall-distance "$baseline"
/tmp/hutch-wall-distance "$candidate"
/tmp/hutch-solid-env/bin/python volume_difference.py "$baseline" "$candidate"
```

The fixture uses a plate with two holes, a known 1 mm rim and 2 mm land. A 0.01 mm translation passes mutual containment, a 0.125 mm translation fails, and the latter removes and adds 0.625 mm³ each while preserving the plate's 16 mm³ volume. A failed containment produces a zero result in the corresponding output field; it supplies no bound for that pair.
