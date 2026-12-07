---
sensitivity: public
version: 1.2.0
---

# Acceptance evidence for the support and file-size gate

The generator already emits print-oriented parts. Two distinct questions remain for a merge gate. Does the slicer judge an output to need support in that orientation? Does the delivered package exceed the size budget for that request? The owner approved these two rejection reasons in [issue #67](https://github.com/karyandrew/hutchfinity/issues/67). This investigation exercises both against generator 2.5.0 at `a1f6776`.

> **Outcome.** The owner chose not to run the slicer in the gate. The gate applies the slicer's own support-needed rule from its source, uses the controls and packages below as its known-good and known-bad cases, and lives in [the print gate](print-gate.md). Which settings it reads is stated there; the measurements below stay as the evidence.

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

## Two public receiver candidates

The product already names its printers. Large tubs and other large parts belong to the Sovol SV08 MAX lane; small bins and cups belong to the Bambu Lab X2D lane. Each needs its own physical validation receipt. The earlier 0.4 mm diagnostic receiver is neither machine's production contract. [Production validation](https://github.com/karyandrew/hutchfinity/issues/37) · [Artifact routing](https://github.com/karyandrew/hutchfinity/issues/38)

The following public presets give the project reproducible *comparison* receivers. All six names refer to the [OrcaSlicer 2.5.1 source revision](https://github.com/OrcaSlicer/OrcaSlicer/tree/eef7710cb102fdb51a9bcdbd9efd61047f44774a/resources/profiles). For this offline comparison, parent presets were resolved first, named includes next, and the leaf's explicit keys last. The three resolved dictionaries were loaded using machine and process `--load-settings` and material `--load-filaments`. The emitted G-code provided an independent readback of the effective numeric settings.

| Lane | Machine / process / material | Selected effective settings |
| --- | --- | --- |
| Large parts | `Sovol SV08 MAX 0.8 nozzle` / `0.40mm Standard @Sovol SV08 MAX 0.8 nozzle` / `Generic PETG @Sovol SV08 MAX` | 0.8 mm nozzle, 0.4 mm layers, 0.8 mm line width, flow 0.98, support off, threshold 20°. |
| Bins and cups | `Bambu Lab X2D 0.4 nozzle` / `0.20mm Standard @BBL X2D` / `Generic PETG @BBL X2D 0.4 nozzle` | Two 0.4 mm nozzles, 0.2 mm layers, 0.42 mm line width, flow 0.95, support off, threshold 30°. Explicit comparison surface: Textured PEI Plate, supported by the filament preset. |

The large-part lane's previously recorded **unprinted** candidate used 1.0 mm lines and 0.4 mm layers, with a separate flow comparison. The public stock process differs in line width alone, so matching printer, nozzle and layer height cannot establish equivalence. Per-object overrides are another source of differences. A receiver must include the effective overrides when a generated package carries them. The small-part routing names the X2D; the production issues do not establish the stock X2D 0.4 mm/PETG/Textured PEI combination as its acceptance authority. [Historical large-part conditions](https://github.com/karyandrew/hutchfinity/issues/37#issuecomment-5857407254) · [Separate validation criteria](https://github.com/karyandrew/hutchfinity/issues/40)

**Distribution.** A verifier can retrieve the official release and the presets at the pinned upstream revision. This keeps the original license and notices with the upstream materials and avoids redistributing personal machine settings, start/end G-code or a modified preset bundle. OrcaSlicer identifies AGPLv3 as its license, whose sections 4 and 5 cover conveying verbatim and modified source. Referencing the unmodified upstream distribution does not grant permission to publish someone else's tuned export or to relabel upstream preset files as Hutchfinity assets. This record distributes only preset identifiers, measured settings and results. [Pinned license](https://github.com/OrcaSlicer/OrcaSlicer/blob/eef7710cb102fdb51a9bcdbd9efd61047f44774a/LICENSE.txt) · [Official release](https://github.com/OrcaSlicer/OrcaSlicer/releases/tag/v2.5.1)

### Replayed controls

The Linux run used the official Ubuntu 24.04 x86-64 AppImage with SHA-256 `073b8105c928356141db0ddbce88b81d52c7a9e2442f9baae0a9089c89ff04eb`. Orca was absent from the host. The binary and missing runtime libraries were extracted into scratch space. The SV08 controls ran on Ubuntu 24.04; the corrected X2D controls ran on Ubuntu 26.04 using the same digest. The latter process was limited to 1.5 GiB, zero swap and one CPU of quota. The Linux host tests did not exercise the CI image, which was unavailable to the unprivileged verifier. The trials retained generated Z orientation, arranged objects on the plate, and enabled strict checking.

| Sample | SV08 stock, Linux | X2D stock with Textured PEI, Linux |
| --- | --- | --- |
| Upright pillar / inverted island / anchored bridge | All accepted | All accepted |
| Island / cantilever shelf | Both rejected. Orca identified floating regions and a floating cantilever respectively. | Both rejected with the same two diagnoses. |
| Before / after #68, small tub | Both accepted | Both accepted |
| Before / after #68, large tub | Both accepted | Outside the X2D cup comparison |
| Small cup | Accepted | Accepted |
| Stored-ZIP small tub, identical member contents | Accepted despite the 81,998-byte increase | Accepted despite the same byte increase |

On Linux the two support rejections returned shell status 156, `result.json` return code −100, and the generic class `slicing_warning_non_critical`. The diagnostic text identified the actual object and reason. The initial X2D/PETG Linux run inherited Cool Plate and returned −61 for incompatible filament and plate, with an empty warnings array. This is a **receiver setup failure**. With Textured PEI, the Linux X2D run completed all nine applicable controls. A separate macOS run agreed on all eight cases tested there. The large tub was outside the X2D comparison. The choice of build surface changes whether the receiver can run the test at all.

The same Ubuntu 26.04 run replayed every current package in the size table: all 16 module packages on the SV08 receiver and all three cup packages on the X2D receiver. All 19 returned code 0, strict mode true and an empty warnings array. This is a finite part/size matrix. It does not characterize untested dimensions, profiles or physical behavior.

**Disposition.** The stock tuples support a bounded, two-lane regression experiment. They do not establish that production parts require support under an operator's tuned receiver. Use the targeted #68 taper check for guide geometry; all completed stock comparisons agree with the earlier diagnostic receiver that the old guide does not trigger a support-needed warning. Before enabling any merge veto, qualify the pinned receiver in the actual CI image and decide whether the product promises support-free geometry under these published reference receivers. If the promise instead covers a specific tuned production setup, obtain a distributable, identified equivalent and compare its actual decisions. Physical acceptance stays with #37.
