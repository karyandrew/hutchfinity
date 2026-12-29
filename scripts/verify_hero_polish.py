#!/usr/bin/env python3
"""Verify geometry preservation and build comparison assets for the #32 hero restage.

Runnable with:
    uv run --with pillow --with numpy python3 scripts/verify_hero_polish.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCENE_ID = "single-slot-hero"
PRIMARY_EDGE_THRESHOLD = 8.0
SWEEP_THRESHOLDS = (5.0, 8.0, 10.0, 12.0, 15.0, 20.0)
CAD_EDGE_THRESHOLD = 8.0
SHIFT_SEARCH_RADIUS = 10
MAX_EXACT_DISTANCE = 20
FONT_CANDIDATES_BOLD = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)
FONT_CANDIDATES_REG = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)
FONT_CANDIDATES_MONO = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_font(candidates: tuple[str, ...], size: int) -> ImageFont.ImageFont:
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def sobel_gray(gray: np.ndarray) -> np.ndarray:
    padded = np.pad(gray, 1, mode="edge")
    gx = (
        -padded[:-2, :-2]
        + padded[:-2, 2:]
        - 2.0 * padded[1:-1, :-2]
        + 2.0 * padded[1:-1, 2:]
        - padded[2:, :-2]
        + padded[2:, 2:]
    ) / 8.0
    gy = (
        -padded[:-2, :-2]
        - 2.0 * padded[:-2, 1:-1]
        - padded[:-2, 2:]
        + padded[2:, :-2]
        + 2.0 * padded[2:, 1:-1]
        + padded[2:, 2:]
    ) / 8.0
    return np.hypot(gx, gy)


def sobel_luma(rgb: np.ndarray) -> np.ndarray:
    gray = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    return sobel_gray(gray)


def sobel_max_channel(rgb: np.ndarray) -> np.ndarray:
    return np.maximum.reduce(
        [sobel_gray(rgb[..., 0]), sobel_gray(rgb[..., 1]), sobel_gray(rgb[..., 2])]
    )


def boundary_mask(mask: np.ndarray) -> np.ndarray:
    padded = np.pad(mask, 1, mode="constant", constant_values=False)
    eroded = padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:]
    return mask & ~eroded


def dilate_disk(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask.copy()
    out = np.zeros_like(mask, dtype=bool)
    height, width = mask.shape
    r2 = radius * radius
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= r2:
                y0_s = max(0, -dy)
                y1_s = min(height, height - dy)
                x0_s = max(0, -dx)
                x1_s = min(width, width - dx)
                y0_d = max(0, dy)
                y1_d = min(height, height + dy)
                x0_d = max(0, dx)
                x1_d = min(width, width + dx)
                out[y0_d:y1_d, x0_d:x1_d] |= mask[y0_s:y1_s, x0_s:x1_s]
    return out


def shift_bool(mask: np.ndarray, dx: int, dy: int) -> np.ndarray:
    height, width = mask.shape
    out = np.zeros_like(mask, dtype=bool)
    y0_s = max(0, -dy)
    y1_s = min(height, height - dy)
    x0_s = max(0, -dx)
    x1_s = min(width, width - dx)
    y0_d = max(0, dy)
    y1_d = min(height, height + dy)
    x0_d = max(0, dx)
    x1_d = min(width, width + dx)
    out[y0_d:y1_d, x0_d:x1_d] = mask[y0_s:y1_s, x0_s:x1_s]
    return out


def box_blur_2d(image: np.ndarray, radius: int, passes: int = 3) -> np.ndarray:
    arr = image.astype(np.float32, copy=True)
    kernel = 2 * radius + 1
    for _ in range(passes):
        padded = np.pad(arr, ((0, 0), (radius, radius)), mode="edge")
        csum = np.cumsum(padded, axis=1)
        csum = np.concatenate([np.zeros((arr.shape[0], 1), dtype=np.float32), csum], axis=1)
        arr = (csum[:, kernel:] - csum[:, :-kernel]) / float(kernel)

        padded = np.pad(arr, ((radius, radius), (0, 0)), mode="edge")
        csum = np.cumsum(padded, axis=0)
        csum = np.concatenate([np.zeros((1, arr.shape[1]), dtype=np.float32), csum], axis=0)
        arr = (csum[kernel:, :] - csum[:-kernel, :]) / float(kernel)
    return arr


def euclidean_distances_to_edges(source_mask: np.ndarray, target_edges: np.ndarray) -> np.ndarray:
    """Exact truncated Euclidean distance (in px) from source pixels to nearest target edge."""
    height, width = target_edges.shape
    dist = np.full(source_mask.shape, float(MAX_EXACT_DISTANCE + 1), dtype=np.float32)
    remaining = source_mask.copy()
    offsets = []
    for dy in range(-MAX_EXACT_DISTANCE, MAX_EXACT_DISTANCE + 1):
        for dx in range(-MAX_EXACT_DISTANCE, MAX_EXACT_DISTANCE + 1):
            d2 = dx * dx + dy * dy
            if d2 <= MAX_EXACT_DISTANCE * MAX_EXACT_DISTANCE:
                offsets.append((d2, dx, dy))
    offsets.sort()
    ys, xs = np.where(remaining)
    for y, x in zip(ys.tolist(), xs.tolist()):
        if target_edges[y, x]:
            dist[y, x] = 0.0
            continue
        for d2, dx, dy in offsets[1:]:
            ny = y + dy
            nx = x + dx
            if 0 <= ny < height and 0 <= nx < width and target_edges[ny, nx]:
                dist[y, x] = float(np.sqrt(d2))
                break
    return dist[source_mask]


def recall(query: np.ndarray, target_dilated: np.ndarray) -> float:
    denom = int(query.sum())
    if denom == 0:
        return 0.0
    return float((query & target_dilated).sum()) / float(denom)


def mask_bbox_inclusive(mask: np.ndarray) -> list[int]:
    ys, xs = np.where(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]


def build_pixel_true_composite(cad_rgb: np.ndarray, cad_mask: np.ndarray) -> tuple[np.ndarray, dict]:
    """Composite authoritative CAD pixels bit-for-bit onto a deterministic studio backdrop."""
    height, width, _ = cad_rgb.shape
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    yn = yy / float(height - 1)
    xn = xx / float(width - 1)

    # Subtle architectural neutral studio sweep with a soft lower desk horizon.
    horizon = 0.43
    bg = np.empty((height, width, 3), dtype=np.float32)
    upper_t = np.clip(yn / horizon, 0.0, 1.0)
    lower_t = np.clip((yn - horizon) / (1.0 - horizon), 0.0, 1.0)

    upper_color = np.array([228.0, 224.0, 217.0], dtype=np.float32)
    horizon_color = np.array([214.0, 208.0, 198.0], dtype=np.float32)
    desk_near_color = np.array([193.0, 185.0, 173.0], dtype=np.float32)

    above = yn <= horizon
    for c in range(3):
        upper_val = upper_color[c] * (1.0 - upper_t) + horizon_color[c] * upper_t
        lower_val = horizon_color[c] * (1.0 - lower_t) + desk_near_color[c] * lower_t
        bg[..., c] = np.where(above, upper_val, lower_val)

    # Gentle studio vignette biased toward soft upper-left illumination.
    illum = 1.0 + 0.05 * np.exp(-((xn - 0.24) ** 2 + (yn - 0.18) ** 2) / 0.28)
    vignette = 1.0 - 0.07 * np.clip(((xn - 0.5) ** 2 + (yn - 0.52) ** 2) / 0.55, 0.0, 1.0)
    bg *= (illum * vignette)[..., None]

    # Soft directional contact shadow strictly derived from the CAD silhouette.
    shadow_far = shift_bool(cad_mask, dx=22, dy=26)
    shadow_close = shift_bool(cad_mask, dx=6, dy=12)
    far_blur = box_blur_2d(shadow_far.astype(np.float32), radius=34, passes=3)
    close_blur = box_blur_2d(shadow_close.astype(np.float32), radius=10, passes=3)
    shadow_alpha = np.clip(0.16 * far_blur + 0.20 * close_blur, 0.0, 0.34)
    # Keep shadow grounded beneath the lower-right horizon area.
    ground_weight = np.clip((yn - 0.30) / 0.18, 0.0, 1.0)
    shadow_alpha *= ground_weight
    bg *= (1.0 - shadow_alpha[..., None])

    composite = np.clip(np.rint(bg), 0, 255).astype(np.uint8)
    # Hard pixel-true preservation: copy authoritative CAD foreground pixels untouched.
    composite[cad_mask] = cad_rgb[cad_mask]

    diff = np.abs(composite[cad_mask].astype(np.int16) - cad_rgb[cad_mask].astype(np.int16))
    mismatched = int(np.any(diff != 0, axis=1).sum())
    max_abs = int(diff.max()) if diff.size else 0
    if mismatched != 0 or max_abs != 0:
        raise RuntimeError(f"composite altered CAD foreground: mismatched={mismatched}, max_abs={max_abs}")

    return composite, {
        "dimensions": [width, height],
        "cad_foreground_pixels": int(cad_mask.sum()),
        "cad_foreground_mismatched_pixels": mismatched,
        "cad_foreground_max_abs_rgb_diff": max_abs,
    }


def build_audit_panel(
    restage_rgb: np.ndarray,
    cad_sil: np.ndarray,
    cad_interior: np.ndarray,
    restage_edges_d2: np.ndarray,
    restage_edges_d4: np.ndarray,
) -> np.ndarray:
    """Render silhouette tolerance hits (green/amber/red) + CAD interior edges (cyan)."""
    canvas = (restage_rgb.astype(np.float32) * 0.58 + 18.0).clip(0, 255).astype(np.uint8)

    sil_ok2 = cad_sil & restage_edges_d2
    sil_ok4 = cad_sil & ~restage_edges_d2 & restage_edges_d4
    sil_miss = cad_sil & ~restage_edges_d4

    # Slight dilation purely for visibility in the rendered 3-panel audit visual.
    canvas[dilate_disk(cad_interior, 0)] = np.array([56, 212, 255], dtype=np.uint8)
    canvas[dilate_disk(sil_ok2, 1)] = np.array([46, 232, 114], dtype=np.uint8)
    canvas[dilate_disk(sil_ok4, 1)] = np.array([255, 198, 48], dtype=np.uint8)
    canvas[dilate_disk(sil_miss, 1)] = np.array([255, 68, 68], dtype=np.uint8)
    return canvas


def build_comparison_sheet(
    cad_1024: np.ndarray,
    restage_rgb: np.ndarray,
    audit_rgb: np.ndarray,
    metrics: dict,
) -> Image.Image:
    panel_size = 768
    pad = 28
    gap = 20
    header_h = 86
    panel_label_h = 34
    footer_h = 92

    width = pad * 2 + panel_size * 3 + gap * 2
    height = header_h + panel_label_h + panel_size + footer_h

    sheet = Image.new("RGB", (width, height), (20, 23, 28))
    draw = ImageDraw.Draw(sheet)

    font_title = load_font(FONT_CANDIDATES_BOLD, 28)
    font_sub = load_font(FONT_CANDIDATES_REG, 16)
    font_label = load_font(FONT_CANDIDATES_BOLD, 16)
    font_mono = load_font(FONT_CANDIDATES_MONO, 15)

    draw.text(
        (pad, 20),
        "HUTCHFINITY #32  |  SINGLE-SLOT HERO RESTAGE GEOMETRY AUDIT",
        fill=(238, 241, 245),
        font=font_title,
    )
    draw.text(
        (pad, 56),
        "Pinned source commit 29273ab2 (PRODUCT_SCALE=1) vs. gemini-nano-banana-3 restage  |  Evaluated unshifted at 1024x1024",
        fill=(162, 171, 184),
        font=font_sub,
    )

    panels = [
        ("1. SOURCE CAD  (issue #32, 2048x2048)", cad_1024),
        ("2. NANO BANANA RESTAGE  (1024x1024)", restage_rgb),
        ("3. SILHOUETTE & INTERIOR EDGE AUDIT", audit_rgb),
    ]
    top_y = header_h + panel_label_h
    for idx, (label, arr) in enumerate(panels):
        x = pad + idx * (panel_size + gap)
        draw.text((x, header_h + 6), label, fill=(214, 222, 232), font=font_label)
        img = Image.fromarray(arr).resize((panel_size, panel_size), Image.Resampling.LANCZOS)
        sheet.paste(img, (x, top_y))
        draw.rectangle([x - 1, top_y - 1, x + panel_size, top_y + panel_size], outline=(58, 66, 78), width=1)

    primary = metrics["edge_alignment"]["primary"]
    sil_dist = metrics["edge_alignment"]["silhouette_distance_px"]
    best_shift = metrics["edge_alignment"]["best_shift_search"]

    footer_y = top_y + panel_size + 18
    # Color legend swatches
    legend_items = [
        ((46, 232, 114), "CAD silhouette <= 2 px"),
        ((255, 198, 48), "CAD silhouette 2-4 px"),
        ((255, 68, 68), "CAD silhouette > 4 px"),
        ((56, 212, 255), "CAD interior edges"),
    ]
    lx = pad
    for color, text in legend_items:
        draw.rectangle([lx, footer_y + 3, lx + 16, footer_y + 19], fill=color)
        draw.text((lx + 24, footer_y + 1), text, fill=(216, 222, 230), font=font_sub)
        bbox = draw.textbbox((lx + 24, footer_y + 1), text, font=font_sub)
        lx = bbox[2] + 28

    summary_line = (
        f"thr={primary['sobel_threshold']:.0f} (restage edge density {primary['restage_edge_density_pct']:.2f}%)  |  "
        f"Silhouette recall: {primary['silhouette_recall_2px_pct']:.1f}% @2px, {primary['silhouette_recall_4px_pct']:.1f}% @4px  |  "
        f"All CAD edges: {primary['all_cad_edges_recall_2px_pct']:.1f}% @2px, {primary['all_cad_edges_recall_4px_pct']:.1f}% @4px  |  "
        f"Sil dist med/p95/max: {sil_dist['median']:.2f}/{sil_dist['p95']:.2f}/{sil_dist['max']:.2f} px  |  "
        f"Best shift dx={best_shift['dx']}, dy={best_shift['dy']} ({best_shift['silhouette_recall_2px_pct']:.1f}% @2px)"
    )
    draw.text((pad, footer_y + 36), summary_line, fill=(192, 204, 218), font=font_mono)

    return sheet


def verify_and_build(args: argparse.Namespace) -> dict:
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    scene = next((s for s in manifest.get("scenes", []) if s.get("id") == SCENE_ID), None)
    if scene is None:
        raise ValueError(f"scene {SCENE_ID!r} not found in {args.manifest}")

    expected_sha = scene["output"]["sha256"]
    expected_dims = tuple(scene["output"]["dimensions"])
    bg_rgb = np.array(scene["image_margin"]["background_rgb"], dtype=np.int16)
    bg_tol = int(scene["image_margin"]["background_tolerance"])

    cad_sha = sha256_file(args.cad)
    if cad_sha != expected_sha:
        raise ValueError(f"CAD sha256 mismatch: expected {expected_sha}, got {cad_sha}")

    cad_img = Image.open(args.cad).convert("RGB")
    if cad_img.size != expected_dims:
        raise ValueError(f"CAD dimensions mismatch: expected {expected_dims}, got {cad_img.size}")

    restage_img = Image.open(args.restage).convert("RGB")
    eval_size = restage_img.size
    restage_sha = sha256_file(args.restage)

    cad_full_arr = np.asarray(cad_img, dtype=np.uint8)
    cad_mask_full = np.max(np.abs(cad_full_arr.astype(np.int16) - bg_rgb), axis=2) > bg_tol
    expected_bounds = scene["image_margin"]["foreground_bounds_inclusive"]
    actual_bounds = mask_bbox_inclusive(cad_mask_full)
    if actual_bounds != expected_bounds:
        raise ValueError(f"CAD bounds mismatch: expected {expected_bounds}, got {actual_bounds}")

    cad_eval_img = cad_img.resize(eval_size, Image.Resampling.LANCZOS)
    cad_eval_arr = np.asarray(cad_eval_img, dtype=np.uint8)
    restage_arr = np.asarray(restage_img, dtype=np.uint8)

    # Nearest-neighbor mask resize keeps binary membership crisp at evaluation scale.
    cad_mask_eval = (
        np.asarray(
            Image.fromarray((cad_mask_full * 255).astype(np.uint8)).resize(
                eval_size, Image.Resampling.NEAREST
            )
        )
        > 127
    )
    cad_sil = boundary_mask(cad_mask_eval)
    cad_grad = sobel_max_channel(cad_eval_arr.astype(np.float32))
    cad_all_edges = (cad_grad >= CAD_EDGE_THRESHOLD) | cad_sil
    # Restrict interior edges strictly inside the CAD mask (outside silhouette ring).
    cad_interior_edges = cad_all_edges & cad_mask_eval & ~dilate_disk(cad_sil, 1)

    restage_grad = sobel_luma(restage_arr.astype(np.float32))

    sweep = []
    primary_entry = None
    primary_d2 = None
    primary_d4 = None
    primary_edges = None
    for threshold in SWEEP_THRESHOLDS:
        r_edges = restage_grad >= threshold
        r_d2 = dilate_disk(r_edges, 2)
        r_d4 = dilate_disk(r_edges, 4)
        entry = {
            "sobel_threshold": threshold,
            "restage_edge_pixels": int(r_edges.sum()),
            "restage_edge_density_pct": round(100.0 * float(r_edges.mean()), 2),
            "silhouette_recall_2px_pct": round(100.0 * recall(cad_sil, r_d2), 2),
            "silhouette_recall_4px_pct": round(100.0 * recall(cad_sil, r_d4), 2),
            "interior_recall_2px_pct": round(100.0 * recall(cad_interior_edges, r_d2), 2),
            "interior_recall_4px_pct": round(100.0 * recall(cad_interior_edges, r_d4), 2),
            "all_cad_edges_recall_2px_pct": round(100.0 * recall(cad_all_edges, r_d2), 2),
            "all_cad_edges_recall_4px_pct": round(100.0 * recall(cad_all_edges, r_d4), 2),
        }
        sweep.append(entry)
        if threshold == PRIMARY_EDGE_THRESHOLD:
            primary_entry = entry
            primary_d2 = r_d2
            primary_d4 = r_d4
            primary_edges = r_edges

    assert primary_entry is not None and primary_d2 is not None and primary_d4 is not None and primary_edges is not None

    sil_distances = euclidean_distances_to_edges(cad_sil, primary_edges)
    sil_dist_stats = {
        "threshold": PRIMARY_EDGE_THRESHOLD,
        "truncated_max_search_px": MAX_EXACT_DISTANCE,
        "median": round(float(np.median(sil_distances)), 2),
        "mean": round(float(np.mean(sil_distances)), 2),
        "p90": round(float(np.quantile(sil_distances, 0.90)), 2),
        "p95": round(float(np.quantile(sil_distances, 0.95)), 2),
        "max": round(float(np.max(sil_distances)), 2),
    }

    best = {"dx": 0, "dy": 0, "silhouette_recall_2px_pct": primary_entry["silhouette_recall_2px_pct"]}
    for dy in range(-SHIFT_SEARCH_RADIUS, SHIFT_SEARCH_RADIUS + 1):
        for dx in range(-SHIFT_SEARCH_RADIUS, SHIFT_SEARCH_RADIUS + 1):
            score = round(100.0 * recall(shift_bool(cad_sil, dx, dy), primary_d2), 2)
            if score > best["silhouette_recall_2px_pct"]:
                best = {"dx": dx, "dy": dy, "silhouette_recall_2px_pct": score}

    args.out_dir.mkdir(parents=True, exist_ok=True)
    composite_arr, composite_stats = build_pixel_true_composite(cad_full_arr, cad_mask_full)
    composite_path = args.out_dir / "single-slot-hero-cad-composite.png"
    Image.fromarray(composite_arr).save(composite_path, format="PNG")
    composite_stats["path"] = composite_path.as_posix()
    composite_stats["sha256"] = sha256_file(composite_path)

    metrics = {
        "schema_version": 1,
        "scene_id": SCENE_ID,
        "source_commit": manifest["source_commit"],
        "cad_source": {
            "path": args.cad.as_posix(),
            "dimensions": list(cad_img.size),
            "sha256": cad_sha,
            "foreground_bounds_inclusive": actual_bounds,
            "foreground_area_px": int(cad_mask_full.sum()),
        },
        "restage": {
            "path": args.restage.as_posix(),
            "dimensions": list(restage_img.size),
            "sha256": restage_sha,
        },
        "evaluation": {
            "dimensions": list(eval_size),
            "cad_resize": "LANCZOS",
            "mask_resize": "NEAREST",
            "cad_silhouette_pixels": int(cad_sil.sum()),
            "cad_interior_edge_pixels": int(cad_interior_edges.sum()),
            "cad_all_edge_pixels": int(cad_all_edges.sum()),
            "cad_edge_threshold": CAD_EDGE_THRESHOLD,
            "iou_note": (
                "Foreground mask IoU is omitted from automated gating because the restage sits on a "
                "textured warm-oak desk whose brightness and hue overlap the off-white tub and cast "
                "shadow; silhouette edge recall, interior structural edge recall, and exact Euclidean "
                "edge distance provide unmanipulated alignment evidence."
            ),
        },
        "edge_alignment": {
            "primary": primary_entry,
            "threshold_sweep": sweep,
            "silhouette_distance_px": sil_dist_stats,
            "best_shift_search": best,
        },
        "pixel_true_composite": composite_stats,
    }

    audit_arr = build_audit_panel(restage_arr, cad_sil, cad_interior_edges, primary_d2, primary_d4)
    sheet = build_comparison_sheet(cad_eval_arr, restage_arr, audit_arr, metrics)
    sheet_path = args.out_dir / "comparison-sheet.png"
    sheet.save(sheet_path, format="PNG")
    metrics["comparison_sheet"] = {
        "path": sheet_path.as_posix(),
        "dimensions": list(sheet.size),
        "sha256": sha256_file(sheet_path),
    }

    metrics_path = args.out_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cad", type=Path, default=Path("preview/issue-32/single-slot-hero.png"))
    parser.add_argument(
        "--restage",
        type=Path,
        default=Path("preview/issue-32-hero-polish/single-slot-hero-nanobanana.jpg"),
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("docs/presentation/hutchfinity-32-manifest.json"),
    )
    parser.add_argument("--out-dir", type=Path, default=Path("preview/issue-32-hero-polish"))
    args = parser.parse_args()
    metrics = verify_and_build(args)
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
