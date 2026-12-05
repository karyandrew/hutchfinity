---
sensitivity: public
version: 1.0.0
---

# Acceptance evidence for the support and file-size gate

The generator already emits print-oriented parts. Two distinct questions remain for a merge gate. Does the slicer judge an output to need support in that orientation? Does the delivered package exceed the size budget for that request? The owner approved these two rejection reasons in [issue #67](https://github.com/karyandrew/hutchfinity/issues/67). This investigation exercises both against generator 2.5.0 at `a1f6776`.

**OrcaSlicer 2.5.1 distinguished a floating island and a cantilever from supported controls, but its strict support warning did not distinguish the original #68 tub guide from the repaired guide.** The shipped generator also deliberately inherits the receiving printer and process settings. A support gate claiming agreement with an unspecified receiver, or claiming that Orca rejected the original guide, would exceed the evidence.

## Existing contracts

| Source | What it already establishes | Boundary for this gate |
| --- | --- | --- |
| [Chest PRD](chest-prd.md), especially HR-4; [system specification](hutchfinity-spec.md) | Casing prints with the riding slab on the bed and walls up. Its shell must avoid supports and bridges. Tub and cup open upward, peg lies on a flat face, pull has its glue face down, separate grid lies flat. | Preserve the generated build orientation. A documented casing-shell bridge remains a design defect even if Orca permits bridging. |
| Generator, generator safety and casing tests; [existing validation](generator-validation.md) | Dimensions, fit calculations, core variants, mesh integrity, packaging and controlled inputs have existing checks. A one-piece final solid can contain geometry that began in midair. | Retain those independent checks. The new job need not duplicate PRD fit, magnet, registration, exterior-plane, or physical-use checks. Physical production evidence belongs to [#37](https://github.com/karyandrew/hutchfinity/issues/37). |
| Generated PRINTING and process settings | A default 3MF may have no object process overrides. An imported process supplies only supported keys. Printer, filament and other inherited settings come from the receiver. | Before enforcement, pin the accepted reference receiver, slicer build and object settings for the gate. Avoid treating any face angle as a universal support limit. |

## Actual generated packages

Every current job below sliced with strict mode and no support-needed warning under the diagnostic receiver described below. Cells are **on-disk compressed 3MF bytes**. Use the row and artifact as the initial reference for a matching pinned build. For the first small tub the observed candidate limit is **15,722 bytes** if the owner chooses zero headroom. Rebuild on the intended CI toolchain before adopting the limits. A different tessellator, compression choice or exporter can change byte counts with identical external dimensions.

| Request | Tub | Casing | Pegs and pull | Separate grid |
| --- | ---: | ---: | ---: | ---: |
| 1 × 1 × 5h integral, solid | 15,722 | 10,328 | 4,403 | — |
| 2 × 2 × 5h separate, solid | 9,522 | 19,507 | 4,511 | 9,298 |
| 3 × 5 × 8h integral, webbed | 52,210 | 21,235 | 4,558 | — |
| 3 × 5 × 8h integral, open-infill | 52,210 | 19,298 | 4,558 | — |
| 10 × 10 × 10h integral, solid | 250,220 | 34,479 | 4,482 | — |

The cup entry point produced 25,465 bytes for 1 × 1 × 5h, 62,702 for 2 × 4 × 10h with two compartments across, and 138,396 for 5 × 5 × 10h with three along. All three sliced. The divided 2 × 4 cup produced external bridge and overhang-wall toolpaths with no support-needed warning. Pegs and pulls share a build plate and size budget. An acceptance test planting a bad version of either should identify the offending object, then repeat the slice with the other object intact.

For a size-only negative control, the 15,722-byte tub ZIP was rewritten with all members stored without compression. Each uncompressed member remained byte-identical. The result was **97,720 bytes** and still sliced successfully. An exact-reference size check for this cell rejects the larger package by 81,998 bytes. A single ceiling set from the largest tub in the table would miss it.

## Support controls and the #68 counterexample

All control solids below use millimetres. Each is one connected object in its finished state. Slice without auto-orienting.

| Geometry | What was observed |
| --- | --- |
| An 8 × 8 × 24 upright pillar on the bed | Strict exit 0. It contains an `Internal Bridge` toolpath classification. Rejecting every bridge annotation would reject this supported control. |
| A 4 × 8 × 24 post, a second 4 × 8 post starting at (22, 0, 8) and ending at z=24, united by a 26 × 8 × 4 cap starting at z=20 | Exit 156 with a **floating regions** warning. The second post starts in air, despite joining the first post in the final solid. Rotate the same geometry 180° about X and ground the cap: exit 0. |
| An 8 × 8 × 18 post with a 32 × 8 × 2 shelf starting at z=16 | Exit 156 with a **floating cantilever** warning. There is no detached post or disconnected final mesh. |
| Two 4 × 8 × 18 bed-supported posts at x=0 and x=28 with a 32 × 8 × 2 top starting at z=16 | Exit 0 with an external `Bridge` path across the 24 mm gap. This is a negative control for the casing's no-external-bridge requirement even though it passed the support warning check. The sampled actual casings emitted only internal bridge markers. |

For the real regression, compare the rectangular guide at `39d64b1` with the current guide incorporating [#68](https://github.com/karyandrew/hutchfinity/pull/68). On both 1 × 1 × 5h and 10 × 10 × 10h tubs, the original guide had 36 of 68 exposed downward-facing triangles below 44.999° from horizontal, including horizontal undersides. The repaired guide had zero of 68 below that comparison angle. These counts use triangle normals on the frontmost 0.6 mm projection of the actual tub mesh. Orca tagged four small-tub and ten large-tub `Overhang wall` groups before the fix, and zero on each tub after it. **All four strict slices returned 0.** The geometric and toolpath change is observable. The support-needed verdict stayed the same.

## Receiver and qualification

The local replay used OpenSCAD 2026.06.12 with the generator's Manifold backend and OrcaSlicer 2.5.1 on macOS, in a disposable slicer data directory. All outputs stayed offline. The minimal diagnostic machine JSON was:

```json
{"from":"User","type":"machine","name":"Diagnostic machine","version":"2.0.0.0","layer_change_gcode":"G92 E0","printable_area":["0x0","300x0","300x300","0x300"],"printable_height":"300"}
```

The bare CLI otherwise refused slicing because relative extrusion required an E reset. The larger diagnostic bed accommodated the large casing. Emitted G-code confirmed a 0.4 mm nozzle, 0.2 mm layers, disabled support and a 30° support-threshold setting. The receiver also logged an acceleration warning on otherwise successful controls; searching for the word “warning” would conflate unrelated outcomes.

```sh
OrcaSlicer --datadir "$scratch/data" --debug 3 --logfile "$scratch/slice.log" \
  --load-settings "$scratch/machine.json" --orient 0 --arrange 1 \
  --strict --slice 1 --outputdir "$scratch/out" "$job"
```

The CLI arranged the objects on the bed with 3D auto-orientation disabled. On macOS the diagnostic class came from the logfile. The CLI documents the structured `result.json` warnings array for Linux only. An exit code alone cannot distinguish support from setup, placement, or other slicer failures.

Before adding a merge gate, qualify the chosen Linux receiver on the actual product matrix, the planted island in both orientations, the shelf, bridge and byte-identical-content size controls. Require object-specific evidence for the two intended rejection reasons, and make a missing slicer, failed slice or missing warning evidence an incomplete check. Preserve the casing bridge requirement in its existing product-contract lane. Translate it into a separate merge rejection only if the owner expands the two-reason scope. A proxy must reproduce the reference decisions on held-out parts as well as these examples.

**Remaining decision:** name the receiver profiles to govern CI and resolve the #68 acceptance conflict. If the contract follows the slicer's support-needed verdict, this receiver accepts both guides; keep the trapezoidal-guide geometry as a targeted regression. If the owner expects the old guide to fail the new gate, supply an intended receiver that actually rejects it, or authorize a separate explicit guide-geometry rule. The evidence does not justify a generic ban on bridge or overhang-wall labels. No physical result or production-ready gate is established.
