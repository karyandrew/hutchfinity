---
sensitivity: public
version: 1.0.0
---

# Hutchfinity Project Audit — 2026-12-20

- **Baseline commit:** `58b7a8f767c84deb6537dc169d19acf1d2081cd8`
- **Audit scope:** PM & PRD traceability reconciliation, two independent cold-eyes engineering/eval/hygiene review passes (Pass A and Pass B), live CLI & print-gate playtest, offline `./ci` verification, and bounded Tier A defect repairs.
- **Geometry boundary:** Zero `.scad` or `.stl` geometry files were modified; all repairs target Python tooling, tests, and documentation.

---

## 1. Repository & Branch Hygiene (Baseline)

- **Open issues:** 11 open issues (`#20`, `#26`, `#29`, `#30`, `#33`, `#37`, `#38`, `#42`, `#59`, `#62`, `#75`).
- **Remote branches:** 41 remote branches (`origin/main` + 40 non-main branches):
  - **34 merged** into `origin/main` (including the 11 `claude/*` branches tracked in `#75`, plus legacy `codex/*`, `chatgpt/*`, `docs/*`, `fix/*`, `ci/*`, and `issue-burn/*` branches).
  - **6 unmerged** branches (`origin/Codex/canonical-magnet-well-recipe`, `origin/chatgpt/wrap-2026-09-09-fit-and-floor-modes`, `origin/claude/crush-rib-iter2`, `origin/fix/501-remove-plan-check-stub`, `origin/issue-burn/hutchfinity/hutchfinity-42-supersede-existing`, `origin/repair-me`).
- **PRD consolidation:** Prior to this audit, product requirements were split across two drifting legacy documents (`docs/chest-prd.md` and `docs/gridfinity-system-prd.md`) with no machine-checked traceability chain. Both are now marked superseded by a single canonical living PRD at [`docs/PRD.md`](../PRD.md) paired with [`consistency.json`](../../consistency.json).

---

## 2. Automated Traceability Chain Scorecard

Checked with the automated consistency checker (`consistency.json`, schema v2, `require_eval_for_requirement: true`):

| Metric | Before Audit | After Audit |
|---|---:|---:|
| Living PRD & chain config | None | `docs/PRD.md` + `consistency.json` |
| Values (`VAL-*`) | 0 | 6 |
| Goals (`GOAL-*`) | 0 | 4 |
| Objectives (`OBJ-*`) | 0 | 6 |
| Requirements (`FR-*` / `NFR-*`) | 0 | 16 (10 FR + 6 NFR) |
| Evals (`EVAL-*`) | 0 | 9 |
| Total chain nodes | 0 | 41 |
| Broken upstream links | — | 0 |
| Missing eval surfaces | — | 0 |
| Uncovered requirements | — | 0 |
| Explicitly declared gaps | — | 4 (`NFR-03`, `NFR-04`, `NFR-05`, `NFR-06`) |

---

## 3. Consolidated Findings Register (Independent Review Passes A & B)

### Tier A — Clear Defects & Drift (Repaired with Failing-First Tests)

| ID | Source | Area | Defect | Resolution |
|---|---|---|---|---|
| **A1** | Pass A + Pass B + Playtest | `print_gate.py` | `docs/print-gate.md` states an unclosed mesh is a `GateError`, but `check_mesh()` never validated mesh closure; an open 3-face tetrahedron silently passed (`needs_support=False`). | Added `check_closed_mesh()` enforcing finite coordinates, valid triangle indices, paired opposite edges, and positive volume; raises `GateError`. Verified failing-first in `tests/test_print_gate.py`. |
| **A2** | Pass B | `print_gate.py` | `package_objects()` selected `components[0]` without consulting `Metadata/model_settings.config`, raised raw `KeyError` on dangling references, and deduplicated copies using only the first 50 vertices/triangles. | Select `subtype="normal_part"` from `Metadata/model_settings.config` when present (failing closed if missing), convert dangling refs to `GateError`, and deduplicate on full mesh geometry. |
| **A3** | Pass B | `hutchfinity.py`, `print_gate.py` | Subprocess OpenSCAD calls in `run_openscad()` and `print_gate.run_chunk()` had no timeout, allowing a hung render to block indefinitely under the output lock. | Added `OPENSCAD_TIMEOUT = 600` and `GATE_TIMEOUT = 300`, converting `TimeoutExpired` to `BuildError` / `GateError`. |
| **A4** | Pass B | `hutchfinity.py` | Local HTTP endpoints did not validate the `Host` header, permitting DNS-rebinding pages to pass `X-Hutchfinity: 1` same-origin and trigger builds or read `/health`. | Added `_host_allowed()` allowing only loopback hosts (`127.0.0.1`, `localhost`, `[::1]`) and returning HTTP 403 otherwise. |
| **A5** | Pass B | `hutchfinity.py` | `do_POST` did not catch `RecursionError` from deeply nested JSON, and `run_build()` did not catch unexpected exceptions, dropping HTTP connections without JSON responses. | Caught `RecursionError` as HTTP 400 JSON and added an `except Exception` HTTP 500 JSON fallback in `run_build()`. |
| **A6** | Pass B | `hutchfinity.py` | Idle-exit loop in `serve()` checked `App.last_used` / `App.active_builds` on the main thread while `ThreadingHTTPServer` dispatched POST handlers in daemon threads, creating a race where a late POST could be killed mid-publish. | Tracked active requests from `process_request` through `process_request_thread` completion under `App.activity_lock` and refreshed `last_used` on request entry. |
| **A7** | Pass B | `hutchfinity.py` | `install_shortcut()` embedded single-backslash `shlex_quote()` output inside an AppleScript double-quoted string (breaking paths with apostrophes) and let `osacompile` `CalledProcessError` escape uncaught. | Escaped `\` and `"` for AppleScript string literals and wrapped `osacompile` failures as `BuildError`. |
| **A8** | Pass B | `hutchfinity.py` | Oversized process line widths (`> 4.8 mm`) failed inside `casing.scad`'s webbed `web_pitch` assertion instead of upfront Python validation. | Validated `road <= 4.8` mm in `_build_module()` for `casing_core == "webbed"` (leaving `solid` unaffected). |
| **A9** | Pass A + Pass B | `hutchfinity.py` | Separate-grid builds wrote `4-grid.3mf` but omitted `"grid"` from `manifest["sizes_mm"]` and `manifest["facets"]`. | Added `"grid"` size and facet entries to `manifest.json` whenever `floor == "separate-grid"`. |
| **A10** | Pass A | `tests/test_casing_geometry.py`, `tests/test_casing_core.py` | Direct `unittest discover` runs on macOS skipped 40+ casing geometry tests when OpenSCAD lived only in `/Applications/OpenSCAD.app`, unlike `hutchfinity.py` and `./ci`. | Added `hutchfinity.MAC_APP` fallback parity to both test harnesses. |
| **A11** | Pass A + Pass B | `CLAUDE.md`, `README.md`, `print_gate.py`, `docs/print-gate.md`, legacy PRDs | `CLAUDE.md` named non-existent `handle.scad` (actual file: `knob.scad`); `print_gate.py` docstrings contradicted `docs/print-gate.md` on coarse receivers and `slice_loops` equality; README cited merge-time CI without an in-repo workflow; split PRDs had no unified living PRD. | Fixed all doc/docstring drift and established [`docs/PRD.md`](../PRD.md) as the single living PRD. |
| **A12** | Pass B | `tests/test_http_safety_regressions.py` | HTTP handler routes and `publish_cup_files()` rollback conflict paths had no automated test coverage. | Added `HttpAndSafetyRegressions` in `tests/test_http_safety_regressions.py` (keeping pinned `tests/test_generator_safety.py` unchanged) covering HTTP routes, security headers, error codes, idle-exit race, and cup rollback conflict preservation. |

### Tier B — Cleanup, Public-Repo Hygiene & Structural Refactors (Separate Draft PRs / Review)

Deletions and invasive cleanups were intentionally excluded from this ready PR:

1. **Legacy local-tooling hook scripts (`.claude/hooks/*` and `.claude/settings.json`):** Pre-existing hook scripts and settings committed on `main` contain non-public workflow references and attempt to fetch an external private repository at session start. Move personal workflow hooks to user-level configuration outside the public repository via a dedicated draft cleanup PR.
2. **Legacy split PRD cleanup (`docs/gridfinity-system-prd.md` and `docs/chest-prd.md`):** `docs/gridfinity-system-prd.md` contains non-public domain-specific deployment context, personal names, and obsolete STL-commit instructions; both legacy PRDs are now superseded by `docs/PRD.md` and should be archived or removed in a draft cleanup PR.
3. **Historical wrap logs and runtime records (`log/*.md`, `log/*.json`, `.issue-burn-validation.json`, `.gitignore`):** Several pre-existing session logs and JSON records contain personal names or private issue-tracker references; review and sanitize or prune in a draft cleanup PR.
4. **Remote branch pruning:** 34 remote branches are already merged into `origin/main` (extending `#75`'s 11 `claude/*` branches); prune merged branches and evaluate the 6 unmerged branches.
5. **Deterministic 3MF timestamps:** `write_3mf()` uses `ZipFile.writestr(name, ...)` with current timestamps, causing manifest SHA-256 hashes of identical builds to vary across runs; fixed `ZipInfo` timestamps would make 3MF hashes reproducible.
6. **SCAD helper de-duplication (deferred — geometry-touching):** Peg-depth calculation is duplicated between `scad/hutchfinity.scad` and `scad/casing.scad`, `sized_pull()` does not pass `base_corner_radius = PULL_FLANGE_RADIUS`, and legacy blind-socket helpers (`chamfered_peg_socket_cut*`, `peg_count`) remain in `scad/casing.scad`.
7. **Open-infill road parity & webbed `wall_loops=1` recommendation:** `open-infill` regions currently use the default 1.4 mm collar road regardless of process line width, and `webbed` guidance assumes 1 wall loop without explicitly recommending `wall_loops=1` in `part_record()`.

### Tier C — Genuine Owner Decisions

1. **Git history scrubbing after public-hygiene cleanup:** After removing/sanitizing `.claude/hooks/*`, `docs/gridfinity-system-prd.md`, and legacy `log/*` on `main`, decide whether tip-only removal suffices or whether git history and legacy remote branches should also be rewritten.
2. **Automatic `git pull` + `execv` in `self_update()`:** Decide whether launching the app on a clean `main` checkout should continue auto-updating silently, prompt first, or become opt-in.
3. **Output folder naming on option changes:** Module folders are named `hutchfinity-{x}x{y}x{h}h-{floor}`, so rebuilding with a different wall/slab/casing-core option overwrites the same folder (preserving extra user files). Decide whether to keep overwriting or include a design suffix.
4. **Standalone `scad/casing.scad` default clearances:** `casing.scad` defaults (`256.4 × 340.4 × 79.84` slot, 25 mm walls, 2.5 mm mouth chamfer) match the tub exterior with zero running clearance. Decide whether to align standalone defaults with generator clearances or retain them as historical prototype defaults.
5. **GET-triggered builds (`/build`, `/cup`):** Decide whether `GET /build` and `GET /cup` should be deprecated in favor of `POST` only (now protected by both `Host` and `X-Hutchfinity: 1`).

---

## 4. Verification & Playtest Evidence

### Baseline Verification (`58b7a8f7`)
- **`./ci`:** `PASS: 169 passed, 0 failed, 0 errors, 0 skipped, 0 missing of 169 expected` (160 in `tests/`, 9 in `experiments/baseplate-tessellation/`).
- **Live CLI playtest (isolated temp directory):**
  - `hutchfinity.py 2 2 5` (plain solid): exit 0, valid 3MF set + companions (`1-tub.3mf`, `2-casing.3mf`, `3-pegs-and-pull.3mf`, `print-settings.json`, `PRINTING.md`).
  - `hutchfinity.py 2 2 5 --floor separate-grid --casing-core open-infill --process-profile tests/fixtures/process-export.json --avoid-crossings`: exit 0, valid 4-job set including `4-grid.3mf` and embedded modifier regions.
  - `hutchfinity.py 2 2 5 --casing-core webbed --process-profile tests/fixtures/process-export.json`: exit 0, valid webbed 3MF set.
  - `hutchfinity.py cup 2 3 8 --across 2`: exit 0, `cup-2x3x8h-2x1-compartments.3mf` (`41.49 × 62.5 × 31.74 mm`, 5,396 facets).
  - Error paths (`1×1` separate-grid, `--plain-3mf --avoid-crossings`, invalid `--casing-core`, flags without dimensions): all rejected cleanly with non-zero exit codes and actionable stderr messages.
  - `print_gate.check_package()` on all generated packages: `needs_support=False` across every part.
  - Negative control on an open 3-face tetrahedron reproduced finding **A1** (`needs_support=False` instead of `GateError`).

### Post-Repair Verification
- Failing-first proof: 12 of 13 new regression tests failed/errored before the Tier A fixes and passed after.
- Automated consistency check (`--audit` and diff mode): `ok: true`, 0 errors, 0 broken links, 0 uncovered requirements, 0 missing eval surfaces, 4 explicitly declared gaps.
- Full `./ci` re-run after all edits: verified zero skips and zero failures across all 182 tests (169 baseline + 13 new regression tests).
