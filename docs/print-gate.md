---
sensitivity: public
version: 1.0.0
---

# The print gate

`./ci` rejects a version of the generator for two reasons and no others: a generated part needs support, or a generated 3MF has grown past its size budget. Both checks live in [`print_gate.py`](../print_gate.py) and are exercised by [`tests/test_print_gate.py`](../tests/test_print_gate.py). Neither runs a slicer: the CI image holds Python and OpenSCAD only.

## Support: the rule

The check applies the rule OrcaSlicer 2.5.1 uses to decide that an object needs support when support is off. It was read from the slicer's source at tag `v2.5.1`, not measured by booting the slicer: `PrintObject::is_support_necessary` calls `TreeSupport::detect_overhangs` and reads two flags. Nothing else produces the "floating regions" or "floating cantilever" warning. (A third message, "large overhangs", exists in the file but is never returned.)

Orca slices the object at the middle of each layer. For every layer above the first, with *E* the extrudable part of a slice (the slice minus anything narrower than a line width: `offset2(slice, -w/2, +w)` intersected with the slice):

| Verdict | Condition |
| --- | --- |
| **Floating region** | An island of *E* on layer *k* whose outline, grown by 0.1 line width, touches no part of *E* on layer *k−1*. It does not matter that later layers join it to the rest of the part. |
| **Cantilever** | The overhang of layer *k*, which is *E(k)* minus *E(k−1)* grown by `layer height / tan(angle + 1°)`, has a contour vertex more than 6 mm from the nearest vertex of its supported edge, the part of the overhang within reach of the grown layer below. (Orca records a cantilever from 3 mm but acts only above 6 mm.) |

The angle is the support threshold angle (30°; Orca adds 1° to make the limit inclusive, and 0 falls back to 30°). Only the overhang's contour vertices are measured, to the supported edge's vertices, as Orca does. That is why a closed roof between walls and a bridge anchored at both ends need no support under this rule, while a free shelf longer than 6 mm and a post that starts in midair do. A face's angle alone is never the test: a shallow facet whose overhang stays within reach of the layer below passes, as the earlier tub guide did in the slicer.

Bridges are not judged. The casing's no-bridge requirement stays a design requirement; this gate does not enforce it.

## Which settings

Which settings the conditions come from, the stock public presets or the tuned production profile, was left open, so the gate takes them from the strictest documented values: **0.2 mm layers, 0.4 mm lines, 30° threshold** (`print_gate.REFERENCE`). A thicker layer allows a larger step past the layer below, and a wider line widens the supported edge and the touching margin, so the stock large-part preset (0.4 mm layers) and the tuned receiver (0.4 mm layers, 1.0 mm lines) are looser in those two ways. They are not looser in every way: a wider line also drops thin supporting detail, which could make a layer above it float. So the claim rests on measurement, not on that argument: every generated part passes under the reference, under 0.4 mm layers with 0.8 mm lines (the stock large-part preset), and under 0.4 mm layers with 1.0 mm lines (the tuned receiver), and the tests run the controls and the smaller requests under the last of these. A different receiver is one `Receiver(...)` argument.

This is a statement about the geometry rule, not a claim about any physical print: material, printer, cooling and process still decide whether a part prints. Physical qualification stays with issue #37.

## Agreement with OrcaSlicer

The slicer is not part of the gate, but its recorded verdicts are the known-good and known-bad cases ([investigation](support-and-size-gate-investigation.md)). The check returns the same verdict on all of them:

| Solid | OrcaSlicer 2.5.1 | This check |
| --- | --- | --- |
| 8 × 8 × 24 upright pillar | accepted | accepted |
| Two 4 × 8 posts, bridged by a cap at 20 mm | accepted | accepted |
| Post starting at 8 mm, joined to the first post by a cap at 20 mm | rejected: floating regions | rejected: floating region at z = 8.1 mm |
| The same solid turned over, cap on the bed | accepted | accepted |
| 8 × 8 × 18 post with a 32 × 8 × 2 shelf at 16 mm | rejected: floating cantilever | rejected: cantilever, 23.5 mm from support |
| All 19 current generated packages (tub, casing, pegs, pull, grid, cups; 1 × 1 × 5h to 10 × 10 × 10h) | accepted | accepted |
| Rectangular tub guide before #68, small and large tub | accepted | accepted |

The last-but-one row is the tests' coverage of every part the generator makes. The rectangular guide row was run once against the old source; the test suite does not repeat it because a shallow or exported checkout lacks that history.

## Deliberate differences from Orca

The check follows Orca's rule, not its code. It slices with a Python slicer and does the 2D offset and boolean steps in OpenSCAD, so vertex positions differ by micrometres. Specifically, it does not reproduce: Orca's abort of the sharp-tail and cantilever checks on a layer with more than 100 overhang pieces or after 30 seconds (the gate keeps checking, which can only be stricter); its erosion test that drops an island thinner than a fifth of a line (the extrudable filter has already removed it); its square-join offsets, for which OpenSCAD's chamfered offset stands in; and raft, belt, tilt and enforcer/blocker handling, none of which the generated parts use. A face lying exactly on a slice plane is read as part of the solid above it.

A closed, consistently oriented positive-volume solid is required, as the generator already requires. `check_mesh` validates indexed edge pairing and volume directly; a mesh that is not closed is a `GateError`, not a pass. For component-based 3MF objects carrying `Metadata/model_settings.config`, `package_objects` selects the `normal_part` component (failing closed if missing) and deduplicates copies against full mesh geometry rather than a prefix sample.

## Size

Each generated 3MF is held to a baseline recorded from the current version plus 10% headroom ([`tests/fixtures/print-gate-sizes.json`](../tests/fixtures/print-gate-sizes.json)); a file with no baseline is rejected. Baselines cover every part type across a spread of sizes. A package rewritten with identical members stored uncompressed is rejected (the 15,722-byte small tub becomes about 98,000 bytes against a 17,295-byte limit), which a single ceiling set from the largest tub would miss. After a deliberate change in size, record new baselines with `python3 tests/test_print_gate.py --record-baselines` and review the diff.

## What it does not establish

It does not slice, print, or check fit, magnets, registration or the exterior plane; those keep their own tests and #37. It does not prove a part prints well, only that a slicer applying this rule would not ask for support in the generated orientation.
