---
sensitivity: public
version: 1.0.0
---

# Hutchfinity Product Requirements Document (Living PRD)

Canonical living PRD for **Hutchfinity**: a public, general-purpose, parametric modular drawer chest system built around Gridfinity Extended at half pitch (**21 mm XY × 3.5 mm Z**).

This document reconciles the current product intent across the legacy split PRDs ([`chest-prd.md`](chest-prd.md) and [`gridfinity-system-prd.md`](gridfinity-system-prd.md), both superseded here), the active technical specification ([`hutchfinity-spec.md`](hutchfinity-spec.md)), the offline print gate ([`print-gate.md`](print-gate.md)), [`README.md`](../README.md), and the live generator and SCAD source.

---

## 1. System Overview & Current Contract

Hutchfinity produces single-slot modular drawer units and matching half-pitch cups from one shared parametric source (`scad/hutchfinity.scad`) and a Python generator/local web app (`hutchfinity.py`):

| Part | Source | Current Contract |
|---|---|---|
| **Tub** | `scad/tub.scad` | Drawer pan sized by `cells_x × cells_y × bin_h` (1–40 cells XY, 5–40h bins at 21 mm / 3.5 mm pitch). Intact 1.30 mm authored floor, 2.2 mm structural walls, 0.4 mm rim wall, stacking lip, integral or separate 5.0 mm grid (separate grid requires ≥ 2 × 2 cells), optional trapezoidal front pull guide. No magnet wells by default. |
| **Casing** | `scad/casing.scad`, `scad/casing_core.scad` | Tub-agnostic single-slot enclosure (back + two sides + top riding slab; no front, no bottom). Prints inverted with the 3.0 mm riding slab on the bed. Flat exterior side and back planes with zero external stack pads or lugs. Continuous hourglass through-bores with central insertion stop. Exclusive wall-core modes: `solid` (default), `webbed`, and `open-infill`. No magnet wells by default. |
| **Pegs** | `scad/peg.scad` | Laid-down hex press-fit dowels linking vertically stacked casings of matching footprint, wall thickness, and peg spacing. Default 8.45 mm across corners, 19.6 mm length, 2.5 mm end chamfer (shortened automatically on shallow casings), leaving 0.4 mm axial allowance across two flush faces. |
| **Pull** | `scad/knob.scad` | Separate glue-on drawer pull with a broad 1.2 mm flat bonding flange (90 × 32.9 mm full size, scaled uniformly on smaller tubs so tubs remain backward-compatible outside chests). |
| **Cups** | `scad/gridfinity/vendor/extended/` | Half-pitch Gridfinity cups (1–40 cells XY, 2–40h Z, optional compartments and wall thickness, no magnets/screws/label holders/scoops). |
| **Optional magnet variant** | `scad/magnet_well.scad`, `wiki/magnet-press-fit.md` | Reserved optional retention/detent variant (disabled in default generated parts pending physical press-fit and blind-well printability validation; tracked in `#30`). |

### Out of Scope for v1

- Monolithic multi-drawer casing models (`drawer_count` parameter is rejected by architecture).
- Multi-column lateral casing linking (deferred to v2).
- Drawer rails, slides, bearings, pull-out tilt stops, or bottom plates in `casing.scad`.
- Domain-specific layouts, storage categories, color systems, labels, or private workflow dependencies (this repository is a general-purpose public organizer project).
- Versioned STL/3MF meshes (meshes are generated on demand, never committed as source).

---

## 2. Values → Goals → Objectives → Requirements → Evals Traceability Chain

Every requirement below links upward through Objectives and Goals to Core Values, and downward to either automated verification (`EVAL-*` with concrete repo `surface:` and falsifiable `oracle:`) or an explicit `gap:` naming the missing physical or external proof.

### Core Values (`VAL-*`)

- **VAL-TRUTH** — Truthful geometry, manifests, print settings, and validation boundaries; never present unverified physical fit, dropped settings, or skipped checks as passing proof.
- **VAL-PRIVACY** — Clean public-repository boundary and fail-closed local HTTP security; zero private infrastructure pointers, personal details, or cross-origin localhost abuse.
- **VAL-TIME** — Fast, reproducible single-command generation and deterministic offline verification without manual slicer babysitting on the default path.
- **VAL-RELIABILITY** — Atomic staged output publication with rollback, concurrent-writer locking, bounded subprocess execution, and strict input validation.
- **VAL-REVERSIBILITY** — Additive, non-destructive output updates that preserve user files and prior verified builds on error, plus backward-compatible tubs and explicit option overrides.
- **VAL-CRAFT** — Single-source parametric CAD, closed manifold meshes, flat supportless shells, and high-signal negative-control tests.

### Goals (`GOAL-*`)

- **GOAL-MODULAR-CHEST** (serves: `VAL-CRAFT`, `VAL-REVERSIBILITY`) — Compose vertical modular drawer chests from single-slot parametric casings, stackable half-pitch tubs, press-fit pegs, and optional glue-on pulls without monolithic models or drawer hardware.
- **GOAL-PRINTABILITY** (serves: `VAL-TIME`, `VAL-CRAFT`, `VAL-TRUTH`) — Generate pre-oriented, closed, support-free 3MF print jobs and bounded file sizes with honest per-part OrcaSlicer setting overrides and clear wall-core options.
- **GOAL-SAFE-TOOLING** (serves: `VAL-RELIABILITY`, `VAL-PRIVACY`, `VAL-TRUTH`) — Provide a safe CLI, local web app, and offline CI gate that preserve existing outputs, reject malformed or untrusted requests, and keep public documentation strictly general-purpose.
- **GOAL-PHYSICAL-FIT** (serves: `VAL-TRUTH`, `VAL-CRAFT`) — Validate physical print fit, retention, stacking, and slicer import on real hardware before claiming production readiness.

### Objectives (`OBJ-*`)

- **OBJ-PARAMETRIC-PARTS** (serves: `GOAL-MODULAR-CHEST`) — Derive tub, casing, peg, pull, and cup geometry from shared half-pitch parameters with flat exterior casing planes, continuous peg-stop bores, and tub-agnostic casing math.
- **OBJ-CASING-CORES** (serves: `GOAL-PRINTABILITY`, `GOAL-MODULAR-CHEST`) — Support exclusive `solid`, `webbed`, and `open-infill` casing wall cores that preserve exterior dimensions, slab integrity, and peg-bore reinforcement.
- **OBJ-3MF-PACKAGING** (serves: `GOAL-PRINTABILITY`, `GOAL-SAFE-TOOLING`) — Export complete, closed, indexed 3MF print jobs with explicit optional Orca process overrides, accurate manifests, and truthful printing guides.
- **OBJ-OFFLINE-GATE** (serves: `GOAL-PRINTABILITY`, `GOAL-SAFE-TOOLING`) — Enforce zero-skip offline verification covering CAD geometry, support-free printability, closed-mesh integrity, and 3MF size budgets.
- **OBJ-SAFE-RUNTIME** (serves: `GOAL-SAFE-TOOLING`) — Protect local outputs and localhost HTTP endpoints with staged atomic replacement, file locking, rollback, DNS-rebinding guards, timeouts, and strict input checks.
- **OBJ-PHYSICAL-TRIALS** (serves: `GOAL-PHYSICAL-FIT`) — Establish physical print evidence for drawer sliding, through-bore peg retention, pull bonding, slab stiffness, optional magnet wells, and external slicer GUIs.

### Requirements (`FR-*` / `NFR-*`)

- **FR-01** (serves: `OBJ-PARAMETRIC-PARTS`) — Every module build generates one tub, one matching casing, its complete peg set, and one uniformly scaled glue-on pull (plus a separate grid insert when `--floor separate-grid` is selected for ≥ 2 × 2 cells), with tub heights derived from `bin_h` (5–40h) and identical across both floor modes.
- **FR-02** (serves: `OBJ-PARAMETRIC-PARTS`) — The casing shell has back, two sides, and a 3.0 mm default riding slab (independent of the 1.30 mm tub floor), no front, no bottom, flat exterior side/back planes, and no default magnet wells.
- **FR-03** (serves: `OBJ-PARAMETRIC-PARTS`) — Casing peg sockets are continuous through-bores with 8.45 mm receiving zones at both faces and a narrower central stop throat that arrests a chamfered or blunt peg at nominal insertion depth while preserving 0.4 mm axial allowance across two flush faces; socket centers maintain edge land and mutual separation across all valid size/wall/spacing boundaries.
- **FR-04** (serves: `OBJ-PARAMETRIC-PARTS`) — Half-pitch cups (1–40 cells XY, 2–40h Z, configurable compartments and wall thickness) render as single closed solids matching the 21 mm / 3.5 mm cell formulas and fit inside matching tubs without magnets, screws, label holders, or scoops.
- **FR-05** (serves: `OBJ-CASING-CORES`) — The exclusive `casing_core` control supports `solid` (default, unchanged from baseline), `webbed` (two-road flat skins, cross webs, and bore pillars open at the feet, independent of casing height), and `open-infill` (identical solid body plus slab-plate and bore-block modifier setting regions, with zero top shells scoped strictly to the chosen open-infill casing when print settings are embedded).
- **FR-06** (serves: `OBJ-3MF-PACKAGING`) — Optional Orca process JSON import accepts only supported explicit per-object keys (without resolving preset `inherits` or accepting printer/filament bundles), scopes part overrides cleanly (solid pegs/pulls, floor/slab coverage, optional TPMS-D casing infill), defaults to geometry-only plain 3MF with recommendations in `PRINTING.md` / `print-settings.json`, and records complete provenance, file hashes, sizes, and facet counts (including separate grids) in `manifest.json`.
- **FR-07** (serves: `OBJ-OFFLINE-GATE`) — All generated module and cup 3MF parts pass the offline support-free print gate (no floating regions or cantilevers exceeding 6 mm under the reference and tested coarse receivers) and remain within +10% of recorded plain-job 3MF size baselines.
- **FR-08** (serves: `OBJ-OFFLINE-GATE`) — The print gate rejects unclosed/non-manifold meshes, dangling 3MF references, missing `normal_part` definitions in settings-bearing component objects, distinct meshes sharing prefix vertices, and OpenSCAD timeouts with explicit `GateError` failures rather than silent passes or raw crashes.
- **FR-09** (serves: `OBJ-SAFE-RUNTIME`) — Builds stage into isolated temporary directories under an exclusive output lock, preserve prior verified outputs and user-added files on success or failure (with rollback and recovery preservation for both modules and cups), reject invalid CLI/form/option inputs (including oversized webbed process roads), enforce OpenSCAD timeouts, and properly escape macOS shortcut paths.
- **FR-10** (serves: `OBJ-SAFE-RUNTIME`) — The local HTTP app rejects untrusted `Host` headers (DNS rebinding guard) and missing `X-Hutchfinity` headers with HTTP 403, returns structured JSON error responses (400/500) on malformed/deeply-nested JSON or unexpected errors, and prevents idle-exit shutdown from terminating in-flight POST build requests.
- **NFR-01** (serves: `OBJ-OFFLINE-GATE`) — The `./ci` offline merge gate verifies Manifold-capable OpenSCAD preflight, runs all required suites (`tests/` and `experiments/baseplate-tessellation/`), treats any skipped test as a failure, writes structured roster/report JSON outside the checkout, and never modifies a read-only checkout.
- **NFR-02** (serves: `OBJ-OFFLINE-GATE`) — Generated 3MF meshes preserve native OpenSCAD indexed Manifold topology without collapsed triangles or disconnected pieces, and baseplate tessellation experiment audits verify manifold orientation and bounded diagnostics truthfully.
- **NFR-03** (serves: `OBJ-PHYSICAL-TRIALS`; gap: `Requires physical print trials on target hardware for whole peg-stop coupon, mating casing pair, 44.84 mm tub sliding/stacking, pull glue bond, and 3.0 mm riding-slab stiffness — tracked in #20, #29, #37, #38`) — Printed single-slot modules slide smoothly without binding, retain stacked casings squarely with press-fit pegs, bond pulls reliably, and sustain ordinary drawer loads.
- **NFR-04** (serves: `OBJ-PHYSICAL-TRIALS`; gap: `Requires physical crush-rib trial-02 and bed-side blind-well printability validation before enabling optional magnet wells in default parts — tracked in #30`) — Optional magnetic closed-retention and ~75% extended-warning detent variants seat magnets shy of mating surfaces and print cleanly without unsupported bridging.
- **NFR-05** (serves: `OBJ-PHYSICAL-TRIALS`; gap: `Requires live graphical slicer import tests in OrcaSlicer GUI and Bambu Studio plus physical test prints for webbed and open-infill casing cores — tracked in #37, #62`) — Settings-bearing 3MF packages (including open-infill modifier regions) import faithfully in graphical OrcaSlicer and documented third-party slicer targets.
- **NFR-06** (serves: `OBJ-OFFLINE-GATE`; gap: `Settings-bearing 3MF size baselines are not yet recorded alongside plain-job baselines in tests/fixtures/print-gate-sizes.json`) — Settings-bearing 3MF packages (which duplicate mesh resources per physical copy for per-object overrides) remain within explicit recorded size budgets.

### Evals & Automated Verification (`EVAL-*`)

- **EVAL-GENERATOR-LIVE** (verifies: `FR-01`, `FR-04`, `NFR-02`; surface: `tests/test_generator.py`; oracle: `fails if tub/cup formulas drift, floor modes diverge in height, option endpoints fail to build closed single-piece solids, pull scaling breaks, written 3MF contains collapsed triangles, or invalid size/option requests are accepted`) — Live OpenSCAD end-to-end generator and cup suite.
- **EVAL-CASING-GEOMETRY** (verifies: `FR-02`, `FR-03`; surface: `tests/test_casing_geometry.py`; oracle: `fails if riding slab and tub floor defaults couple, continuous peg-stop passage is blocked or mis-sized, real chamfered/blunt pegs pass the stop or lose 0.4 mm axial allowance, boundary socket positions violate edge land/spacing, standalone slab regains legacy blind magnet wells, or thick-floor/tall-grid pockets fold or cap`) — Direct OpenSCAD geometric regressions for casing shell, through-bore stop, and tub/grid boundary geometry.
- **EVAL-CASING-WEBBED** (verifies: `FR-05`; surface: `tests/test_casing_core.py`; oracle: `fails if solid default changes volume/facets, webbed pockets cut the slab or bore collars or exterior/slot faces, members drop below two roads, layout varies with casing height, or invalid casing_core values are accepted`) — Layout, morphological-opening, boolean-difference, and negative-control suite for webbed casing walls.
- **EVAL-CASING-OPEN-INFILL** (verifies: `FR-05`; surface: `tests/test_casing_open_infill.py`; oracle: `fails if open-infill body differs from solid mesh, slab/bore regions miss coverage or enter the slot, modifier_part/normal_part 3MF structure breaks, zero top shells leak to non-open-infill parts or geometry-only files, or negative-control region shifts go uncaught`) — Region geometry, 3MF modifier-part structure, and isolation suite for open-infill casing cores.
- **EVAL-PRINT-GATE-SUPPORT-SIZE** (verifies: `FR-07`; surface: `tests/test_print_gate.py`; oracle: `fails if any generated package needs support under reference or coarse receiver, planted floating islands or >6 mm cantilevers pass, any 3MF exceeds baseline +10% headroom, uncompressed ZIP bloat passes, or baseline inventory diverges from generated jobs`) — Offline support-needed and file-size regression gate with planted bad-version controls.
- **EVAL-PRINT-GATE-INTEGRITY** (verifies: `FR-08`; surface: `tests/test_print_gate.py`; oracle: `fails if an unclosed mesh passes check_mesh instead of raising GateError, dangling 3MF object references raise raw KeyError, reordered modifier_part components are judged instead of normal_part, distinct meshes sharing first 50 vertices are deduplicated away, or OpenSCAD timeouts escape unhandled`) — Fail-closed integrity and error-handling suite for `print_gate.py`.
- **EVAL-GENERATOR-SAFETY** (verifies: `FR-06`, `FR-09`, `FR-10`, `NFR-02`; surface: `tests/test_generator_safety.py`, `tests/test_http_safety_regressions.py`; oracle: `fails if process JSON import accepts bundles/invalid scalars, default output embeds settings, failed renders/writes/promotions corrupt previous module or cup outputs, concurrent writers bypass the lock, separate-grid manifests omit grid metrics, oversized webbed road bypasses validation, untrusted Host or missing X-Hutchfinity headers bypass 403, deep JSON/internal errors drop HTTP connections, idle exit kills an active POST build, OpenSCAD timeouts escape unhandled, or apostrophe shortcut paths emit invalid AppleScript`) — Print settings, atomic publication, rollback, HTTP security, timeout, and provenance regression suite.
- **EVAL-CI-CONTRACT** (verifies: `NFR-01`; surface: `tests/test_ci_runner.py`; oracle: `fails if ./ci passes when any test fails/errors/skips/goes missing, runs tests after a Manifold preflight or directory setup failure, writes into a read-only checkout, or omits roster/report JSON evidence`) — Offline CI runner contract suite against synthetic fixture trees.
- **EVAL-TESSELLATION-AUDIT** (verifies: `NFR-02`; surface: `experiments/baseplate-tessellation/test_mesh_audit.py`; oracle: `fails if manifold/orientation/genus checks miss flipped faces, contact-section sampling loses bounds, or manifest assembly misreports negative wall-clock timings`) — Mesh topology and tessellation audit unit suite.

---

## 3. Superseded Legacy PRDs

- [`docs/chest-prd.md`](chest-prd.md) — Historical chest-only PRD (v1.6.0). Retained temporarily as a reference archive candidate; all active requirements and chain links live in this document (`docs/PRD.md`).
- [`docs/gridfinity-system-prd.md`](gridfinity-system-prd.md) — Legacy tub/baseplate/bin PRD (v5.1.6) containing historical domain-specific context that does not reflect Hutchfinity's public general-purpose organizer scope. Superseded by `docs/PRD.md` and [`docs/hutchfinity-spec.md`](hutchfinity-spec.md); scheduled for separate cleanup review.
