---
sensitivity: public
version: 0.1.0
---

# Hutchfinity `#32` Hero Image Restage Pilot

## Summary and disposition

Disposition: **`CONDITIONAL`** (visual presentation candidate only).

This pilot restages the authoritative issue `#32` single-slot hero CAD render (`preview/issue-32/single-slot-hero.png`, frozen to commit `29273ab21605eba859088c18fd1bc50087d86709`, `PRODUCT_SCALE=1`) onto a warm light-oak desk using one image-conditioned generation call, paired with a deterministic geometry-preservation audit and a pixel-true native-resolution CAD composite.

It does **not** alter product geometry, does **not** modify any checked-in issue `#32` source packet files or hashes, and does **not** claim physical validation of provisional pre-1.0 interfaces. The project maintainer owns any public release decision.

## Route coordinates

| Field | Value |
|---|---|
| Model / route | `gemini-nano-banana-3` (subscriber quota, Google AI Ultra) |
| Call count / retries | 1 call, 0 retries |
| Marginal spend | `$0.00` (covered under subscriber quota) |
| Generation timestamp | `2026-12-29T16:29:01Z` |
| Input image reference | `preview/issue-32/single-slot-hero.png` |
| Requested aspect ratio | `1:1` |
| Output resolution | `1024 x 1024` (8-bit RGB JPEG) |

### Verbatim prompt

```text
Clean, realistic studio-quality product photograph restaging the exact 3D-printed modular desk organizer drawer from the reference CAD image, preserving the exact 3/4 high-angle isometric perspective, camera framing, silhouette, scale, and part geometry in a 1:1 square composition. Exact object geometry: ONE open-front, open-bottom rectangular outer casing with strictly flat exterior planes (sides, back, and top, with the exact small countersunk perimeter and center alignment pinholes on the top face, NO front face, NO bottom face, NO rails, NO sliders), rendered in flat matte warm charcoal-slate 3D-printed PLA with subtle fine FDM layer-line texture. Inside and pulled partway forward out of the open front, resting directly flat on the desk surface below, is ONE removable open-top lipped rectangular storage tub with slightly rounded front corners and a subtle bottom lip, rendered in light warm stone off-white matte 3D-printed PLA with subtle 3D-printed texture and realistic interior depth/shading inside the empty open bin. Centered on the front face of the tub is ONE small matte dark charcoal-black pull knob on its matching rounded-rectangular flange, identical in shape and placement to the reference image. No added rails, no extra drawers, no closed bottom on the casing, no ribs, logos, text, labels, or arrows. Placed naturally on a warm light-oak wooden desk surface in soft, diffused natural window daylight coming from the upper left, casting soft realistic contact shadows onto the oak grain beneath the casing walls and the pulled-out tub. Clean, uncluttered modern maker workbench background with shallow depth of field, showing only the softly blurred natural oak surface and a very faint, far out-of-focus edge of a simple notebook or pen in the distant background so the organizer remains the sharp, unmistakable hero matching the reference framing.
```

## Artifact ledger

| Artifact | Dimensions | SHA-256 | Role |
|---|---|---|---|
| `preview/issue-32/single-slot-hero.png` | `2048 x 2048` | `0adb88b18957c7b7669f38b0a2afa989ac765135cb2da50d7d25274cb384d183` | Authoritative pinned CAD source (unchanged) |
| `preview/issue-32-hero-polish/single-slot-hero-nanobanana.jpg` | `1024 x 1024` | `85f6c40d9c6b9955995bc5c7fad3d0480516c8e25e1963dab8c7b85c430b80c2` | Single-call `gemini-nano-banana-3` restage |
| `preview/issue-32-hero-polish/single-slot-hero-cad-composite.png` | `2048 x 2048` | `10a3b4f727930c6ee7678a301ac356e6d9bbe9c795ad70640da089cd38c982da` | Deterministic pixel-true CAD composite (`0` altered foreground pixels across `1,148,337` px) |
| `preview/issue-32-hero-polish/comparison-sheet.png` | `2400 x 980` | `e713bd095683ce0e1d479cdc30e3e64b975e710b9f1dde2d7e8a764ab5f6a8ce` | Aligned 3-panel audit sheet (`Source CAD \| Restage \| Edge Audit`) |
| `preview/issue-32-hero-polish/metrics.json` | — | recorded in verification run | Machine-readable edge, distance, shift, and composite evidence |

## Quantitative geometry-preservation audit

All restage comparisons are evaluated **unshifted** at `1024 x 1024` by downsampling the authoritative CAD render with Lanczos resampling and its manifest-defined foreground mask (`background_rgb=[248, 248, 248]`, `tolerance=8`) with nearest-neighbor resampling. Restage edges use normalized Sobel luma gradient magnitude; CAD structural edges use max-channel Sobel (`>= 8.0`) unioned with the exact CAD silhouette boundary (`2,033` silhouette pixels, `11,033` strictly interior structural pixels, `17,337` total CAD edge pixels).

### Primary results (`thr = 8.0`, restage edge density `4.69%`)

| Metric | Within 2 px | Within 4 px |
|---|---|---|
| CAD silhouette recall (`2,033` px) | **99.31%** | **100.00%** |
| CAD interior structural edge recall (`11,033` px) | **83.74%** | **86.60%** |
| All CAD edges recall (`17,337` px) | **89.29%** | **91.47%** |

Exact truncated Euclidean distance from every CAD silhouette pixel to the nearest restage edge (`thr = 8.0`, search cap `20` px; zero pixels hit the cap):

- Median: **`0.00 px`**
- Mean: **`0.32 px`**
- 90th percentile: **`1.00 px`**
- 95th percentile: **`1.41 px`**
- Maximum: **`3.61 px`**

Rigid translation search over `dx, dy in [-10, +10]` px peaks at **`dx = 0, dy = 2`** (`99.75%` silhouette recall within `2` px, vs. `99.31%` unshifted), indicating negligible framing shift.

### Sobel threshold sensitivity sweep (unshifted)

| Threshold | Restage edge density | Silhouette @2px | Silhouette @4px | Interior @2px | Interior @4px | All CAD edges @2px | All CAD edges @4px |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `5.0` | `11.41%` | `100.00%` | `100.00%` | `89.12%` | `92.02%` | `93.07%` | `94.92%` |
| `8.0` | `4.69%` | `99.31%` | `100.00%` | `83.74%` | `86.60%` | `89.29%` | `91.47%` |
| `10.0` | `2.91%` | `97.84%` | `99.66%` | `78.96%` | `82.17%` | `85.68%` | `88.51%` |
| `12.0` | `2.02%` | `93.85%` | `96.90%` | `75.42%` | `77.80%` | `81.52%` | `84.60%` |
| `15.0` | `1.37%` | `80.18%` | `84.46%` | `71.44%` | `75.12%` | `74.10%` | `78.07%` |
| `20.0` | `0.87%` | `70.34%` | `77.32%` | `64.02%` | `69.27%` | `65.55%` | `70.64%` |

### Why foreground mask IoU is omitted

Foreground mask IoU is intentionally omitted from automated gating because the restage sits on a textured warm-oak desk whose luminance and hue overlap the off-white tub and cast contact shadows. Reporting a naive color-threshold IoU on wood grain would conflate background segmentation noise with geometric error. Silhouette recall across thresholds, interior structural edge recall, and exact Euclidean edge distance provide unmanipulated alignment evidence.

### Comparison with earlier open-weights baseline

An earlier single-call public-demo restage using FLUX 3 Image Klein (`16.8 s`, `$0`) redrew the extended drawer geometry and measured `41%` edge match within `2` px and `70%` within `4` px at `1024` px. By contrast, this `gemini-nano-banana-3` restage preserves the CAD perspective, part count, peg/magnet holes, knob silhouette, and tub cavity alignment at **`99.31%` / `100.00%`** silhouette recall (`89.29%` / `91.47%` across all CAD edges, including interior features) at `thr = 8.0`.

## Pixel-true CAD composite check

`preview/issue-32-hero-polish/single-slot-hero-cad-composite.png` keeps the authoritative `2048 x 2048` CAD pixels bit-for-bit untouched while replacing only the exterior background with a neutral studio gradient and silhouette-derived contact shadow:

- CAD foreground pixels checked: `1,148,337`
- Mismatched foreground pixels: **`0`**
- Maximum absolute RGB difference inside CAD foreground mask: **`0`**

## Hard-reject visual inspection against `hutchfinity-32-source-packet.md`

Both `single-slot-hero-nanobanana.jpg` and `comparison-sheet.png` (plus zoomed crops of the top plate, tub cavity, and knob) were inspected directly.

| Check | Result | Visual finding |
|---|---|---|
| Top peg sockets (authoritative count: **7** — 3 left, 3 right, 1 back center, per `hutchfinity-32-manifest.json` `xy_positions`) | Pass | All 7 countersunk peg sockets appear at their exact CAD positions inside the cyan overlay rings. |
| Top magnet-well clusters (**3** clusters of 3 small wells = 9 wells total) | Pass | Front-center, mid-front, and back-center triplets are all present in their exact CAD positions. |
| Flat casing exterior planes (sides, back, top) | Pass | No added lands, pads, bosses, lugs, ribs, or decorative protrusions. |
| Open front and open bottom casing | Pass | No front bar and no bottom slab; the open slot reveals the sliding tub entering the enclosure cleanly. |
| Removable open-top lipped tub resting directly on desk | Pass (with minor visual note) | Single open-top tub rests flat on the oak desk with the stepped bottom foot intact and interior left-wall/floor crease aligned to the cyan CAD overlay. **Minor finish nuance:** the rendered top rim reads slightly thicker (~2–3 px flat-looking wall lip) than the CAD model's beveled `0.4 mm` knife-edge rim, consistent with matte photographic shading and FDM-texture interpretation. |
| Centered pull knob on rounded-rectangular flange | Pass | Single matte charcoal-black knob matches the CAD flange, flared neck, and grip-bulge shape and placement. |
| No rails, rollers, captured slides, pull-out stop, or monolithic multi-drawer body | Pass | None present. |
| No generated text, labels, dimensions, arrows, logos, or branding | Pass | Clean surfaces and clean background; the distant out-of-focus notebook and pencil carry no text or markings. |

## Product-truth and claim boundary

- Classification: **`CONDITIONAL`**.
- These assets are visual presentation candidates grounded in frozen pre-1.0 geometry (`29273ab21605eba859088c18fd1bc50087d86709`).
- They do **not** claim physical proof of magnet-well retention, peg/socket fit, full-scale drawer fit, glue durability, or future tub floor modes.
- Any public presentation or release use remains the project maintainer's decision.

## Reproduction

```sh
uv run --with pillow --with numpy python3 scripts/verify_hero_polish.py
```

The script fails closed if `preview/issue-32/single-slot-hero.png` deviates from the dimensions, SHA-256 hash, or foreground bounds recorded in `docs/presentation/hutchfinity-32-manifest.json`, and fails closed if any pixel inside the CAD foreground mask is altered in `single-slot-hero-cad-composite.png`.
