"""Merge-gate checks for generated parts: support-free geometry and file size.

The support check does not run a slicer. It applies the rule OrcaSlicer 2.5.1
uses to decide that an object "needs support" when support is off, read from
its source (PrintObject::is_support_necessary and TreeSupport::detect_overhangs,
tag v2.5.1). An object needs support when either:

  floating region  a layer island has no footprint on the layer below it, so
                   it starts in midair, even if later layers join it to the
                   rest of the part; or
  cantilever       the part of a layer beyond the offset footprint of the layer
                   below has a contour vertex more than 6 mm from the nearest
                   vertex of that overhang's supported edge.

An island joined to the part from below and a bridge anchored at both ends are
accepted, the way Orca accepts them. Nothing here looks at bridge toolpaths or
at the steepness of a single face.

The rule is parameterised by the receiver's layer height, line width and
support threshold angle. REFERENCE uses the strictest values among the
documented receivers (0.2 mm layers, 0.4 mm lines, 30 degree threshold).
Coarser, wider-line receivers loosen overhang steps and touch margins, though
a wider line can also drop thin supporting detail, so representative parts are
checked under coarse receivers directly rather than assumed. OpenSCAD supplies
the slicing and the 2D offset and boolean operations (the same Clipper library
family Orca uses); the layer-to-layer logic is here.

The size check compares each generated 3MF with a recorded baseline from the
current version plus a headroom, so a version that bloats is rejected.
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET


@dataclass(frozen=True)
class Receiver:
    layer_height: float = 0.2      # mm, every layer including the first
    line_width: float = 0.4        # mm
    threshold_deg: float = 30.0    # Orca support_threshold_angle; 0 means 30
    cantilever_mm: float = 6.0     # Orca: max_cantilever_dist > 6 mm needs support
    tail_margin: float = 0.1       # of a line width: footprint overlap tolerance

    @property
    def effective_angle_deg(self) -> float:
        # Orca adds 1 degree to make the threshold inclusive, and 0 falls back to 30.
        return min(self.threshold_deg + 1 if self.threshold_deg > 1e-6 else 30.0, 89.0)

    @property
    def overhang_step(self) -> float:
        """How far a layer may reach past the layer below: h / tan(angle)."""
        return self.layer_height / math.tan(math.radians(self.effective_angle_deg))


REFERENCE = Receiver()
SLICE_BIAS = 0.0005   # slice just above a plane so a face at a layer's midpoint belongs to the solid above it
EPS = 0.02            # mm, tolerance for matching vertices across separately computed 2D results
GATE_TIMEOUT = 300    # seconds per OpenSCAD 2D lane chunk


class GateError(Exception):
    pass


@dataclass
class Finding:
    kind: str            # "floating-region" or "cantilever"
    layer: int
    z_mm: float
    where: tuple         # (x, y) of the first offending point, in the part's own frame
    distance_mm: float | None = None

    def __str__(self) -> str:
        extra = f", {self.distance_mm:.1f} mm from its support" if self.distance_mm is not None else ""
        return (f"{self.kind} at layer {self.layer} (z={self.z_mm:.2f} mm, "
                f"x={self.where[0]:.1f} y={self.where[1]:.1f}){extra}")


@dataclass
class SupportResult:
    needs_support: bool
    findings: list = field(default_factory=list)
    layers: int = 0


# ---- mesh helpers -------------------------------------------------------------------------

def check_closed_mesh(points, triangles) -> None:
    """Require a non-empty, finite, closed, consistently oriented positive-volume indexed solid."""
    if not points or not triangles:
        raise GateError("mesh is empty; a closed solid is required")
    if not all(len(point) == 3 and all(math.isfinite(value) for value in point) for point in points):
        raise GateError("mesh contains non-finite coordinates; a closed solid is required")
    edges: dict[tuple[int, int], int] = {}
    volume = 0.0
    n_points = len(points)
    for corners in triangles:
        if (len(corners) != 3 or len(set(corners)) != 3
                or any(type(index) is not int or index < 0 or index >= n_points for index in corners)):
            raise GateError("mesh contains invalid triangle indices; a closed solid is required")
        a, b, c = points[corners[0]], points[corners[1]], points[corners[2]]
        abx, aby, abz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        acx, acy, acz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx = aby * acz - abz * acy
        ny = abz * acx - abx * acz
        nz = abx * acy - aby * acx
        volume += (a[0] * nx + a[1] * ny + a[2] * nz) / 6.0
        for u, v in ((corners[0], corners[1]), (corners[1], corners[2]), (corners[2], corners[0])):
            edges[(u, v)] = edges.get((u, v), 0) + 1
    if not (math.isfinite(volume) and volume > 0
            and all(n == 1 and edges.get((v, u)) == 1 for (u, v), n in edges.items())):
        raise GateError("mesh is not a closed, consistently oriented solid")


def slice_loops(points, triangles, buckets, z: float) -> list[list[tuple[float, float]]]:
    """Closed loops where the plane z cuts the mesh; solid on the left (outer loops run counter-clockwise).

    A vertex strictly above z counts as above the plane (combined with SLICE_BIAS, a face at a
    layer midpoint sits below z so the plane cuts the solid above it). The mesh must be a closed,
    indexed solid, so every cut edge is shared by exactly two triangles.
    """
    starts: dict[tuple, tuple] = {}
    for index in buckets:
        corners = triangles[index]
        above = [points[v][2] > z for v in corners]
        if all(above) or not any(above):
            continue
        ups, downs = [], []
        for i in range(3):
            u, v = corners[i], corners[(i + 1) % 3]
            if above[i] != above[(i + 1) % 3]:
                (_, _, zu), (_, _, zv) = points[u], points[v]
                t = (z - zu) / (zv - zu)
                point = (points[u][0] + t * (points[v][0] - points[u][0]),
                         points[u][1] + t * (points[v][1] - points[u][1]))
                (ups if above[(i + 1) % 3] else downs).append(((min(u, v), max(u, v)), point))
        # Around an outward-facing triangle the cut runs from the edge where the boundary
        # falls through the plane to the edge where it rises, which keeps the solid on the left.
        (ka, pa), (kb, pb) = downs[0], ups[0]
        starts[ka] = (kb, pa)
    loops = []
    while starts:
        key = next(iter(starts))
        loop = []
        while key in starts:
            end, point = starts.pop(key)
            loop.append(point)
            key = end
        if len(loop) >= 3:
            loops.append(loop)
    return loops


def layer_buckets(points, triangles, zs: list[float]) -> list[list[int]]:
    """For each slice plane, the triangles whose z range spans it."""
    import bisect
    buckets: list[list[int]] = [[] for _ in zs]
    for index, corners in enumerate(triangles):
        heights = [points[v][2] for v in corners]
        for layer in range(bisect.bisect_left(zs, min(heights)), bisect.bisect_right(zs, max(heights))):
            buckets[layer].append(index)
    return buckets


def slice_heights(height: float, receiver: Receiver) -> list[float]:
    """Mid-layer slice planes, one per layer, the last layer ending at the top of the part."""
    h, zs, k = receiver.layer_height, [], 0
    while k * h < height - 1e-6:
        zs.append(min((k + 0.5) * h, (k * h + height) / 2) + SLICE_BIAS)
        k += 1
    return zs


# ---- polygon helpers ----------------------------------------------------------------------

def signed_area(poly) -> float:
    return 0.5 * sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]))


def dist_to_segment(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inside(poly, p) -> bool:
    odd = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            odd = not odd
    return odd


def near_boundary(poly, p, tol=EPS) -> bool:
    return any(dist_to_segment(p, a, b) <= tol for a, b in zip(poly, poly[1:] + poly[:1]))


def within(region, p) -> bool:
    """p lies in or on a region (outer contour, holes) given as one outer polygon plus holes."""
    outer, holes = region
    if not (inside(outer, p) or near_boundary(outer, p)):
        return False
    return not any(inside(hole, p) and not near_boundary(hole, p) for hole in holes)


def nest(polys):
    """Group even-odd polygons into (outer, [holes]) regions by orientation and containment."""
    outers = [p for p in polys if signed_area(p) > 0]
    holes = [p for p in polys if signed_area(p) < 0]
    regions = [(o, []) for o in outers]
    for hole in holes:
        owners = [r for r in regions if inside(r[0], hole[0]) or near_boundary(r[0], hole[0])]
        if owners:
            min(owners, key=lambda r: abs(signed_area(r[0])))[1].append(hole)
    return regions


# ---- OpenSCAD pipeline --------------------------------------------------------------------

_PATH = re.compile(r'<path\s+d="([^"]*)"', re.S)
_NUM = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def parse_svg_polygons(text: str) -> list[list[tuple[float, float]]]:
    """Polygons of an OpenSCAD 2D SVG export, back in OpenSCAD's y-up frame."""
    polygons = []
    for path in _PATH.findall(text):
        for loop in re.split(r"[zZ]", path):
            numbers = [float(n) for n in _NUM.findall(loop)]
            if len(numbers) >= 6:
                polygons.append([(numbers[i], -numbers[i + 1]) for i in range(0, len(numbers) - 1, 2)])
    return polygons


def lane_script(layers, bounds, receiver: Receiver) -> tuple[str, dict]:
    """One 2D scene for consecutive layers: four lanes per layer, each layer in its own cell.

    layers[0] is only the layer below the first judged layer. Lanes, with E the extrudable
    region of a layer (Orca: the slice, minus anything narrower than a line width):
      0  E(k)                                   what is printed on layer k
      1  E(k) within a tail margin of E(k-1)    the part of layer k that rests on the layer below
      2  E(k) minus E(k-1) grown by one step    the overhang of layer k
      3  the overhang within reach of the grown layer below, its supported edge
    """
    (xmin, ymin), (xmax, ymax) = bounds
    margin = 50.0
    width, depth = xmax - xmin + 2 * margin, ymax - ymin + 2 * margin
    columns = 16
    count = len(layers) - 1
    rows = math.ceil(count / columns)
    w, step = receiver.line_width, receiver.overhang_step
    q = max(w - step, 0.0) + 0.1
    layout = {"px": width, "py": depth, "columns": columns, "rows": rows,
              "ox": margin - xmin, "oy": margin - ymin}

    def paths(loops):
        start, out = 0, []
        for loop in loops:
            out.append("[" + ",".join(str(start + i) for i in range(len(loop))) + "]")
            start += len(loop)
        return "[" + ",".join(out) + "]"

    points = ",".join("[" + ",".join(f"[{x:.4f},{y:.4f}]" for loop in loops for x, y in loop) + "]"
                      for loops in layers)
    lines = [
        f"w={w!r}; step={step!r}; q={q!r}; tail={receiver.tail_margin * w!r};",
        f"P=[{points}];",
        "Q=[" + ",".join(paths(loops) for loops in layers) + "];",
        "module S(k) if (len(Q[k])>0) polygon(P[k], Q[k]);",
        "module E(k) intersection() { S(k); offset(delta=w) offset(delta=-w/2) S(k); }",
        "module grown(k) offset(delta=step, chamfer=true) E(k-1);",
        "module over(k) difference() { E(k); grown(k); }",
        f"module cell(k, lane) translate([((k-1)%{columns})*{width!r}+{layout['ox']!r}, "
        f"(floor((k-1)/{columns})+lane*{rows})*{depth!r}+{layout['oy']!r}]) children();",
        "translate([-1000,-1000]) square(1);  // keeps the scene 2D when every layer comes out empty",
        f"for (k=[1:{count}]) {{",
        "  cell(k,0) E(k);",
        "  cell(k,1) intersection() { E(k); offset(delta=tail) E(k-1); }",
        "  cell(k,2) over(k);",
        "  cell(k,3) intersection() { over(k); offset(delta=q) grown(k); }",
        "}",
    ]
    return "\n".join(lines) + "\n", layout


def run_chunk(layers, bounds, receiver, openscad, first_layer, zs) -> list:
    script, layout = lane_script(layers, bounds, receiver)
    with tempfile.TemporaryDirectory(prefix="hutchfinity-gate-") as work:
        scad, svg = Path(work) / "gate.scad", Path(work) / "gate.svg"
        scad.write_text(script)
        try:
            run = subprocess.run(openscad + ["--backend=Manifold", "-o", str(svg), str(scad)],
                                 capture_output=True, text=True, timeout=GATE_TIMEOUT)
        except subprocess.TimeoutExpired:
            raise GateError(f"OpenSCAD support check timed out after {GATE_TIMEOUT}s") from None
        except OSError as error:
            raise GateError(f"OpenSCAD could not start for the support check: {error}") from None
        if run.returncode or not svg.exists():
            raise GateError("OpenSCAD could not run the support check: "
                            + (run.stderr.strip().splitlines() or ["no output"])[-1])
        polygons = parse_svg_polygons(svg.read_text())
    return interpret(polygons, layout, first_layer, zs, receiver)


def check_mesh(mesh: dict, openscad: list[str], receiver: Receiver = REFERENCE,
               jobs: int | None = None) -> SupportResult:
    """Does this oriented mesh need support under the receiver? The mesh is judged as it lies:
    its lowest point is the bed, +z is up. Layers are checked in parallel chunks."""
    points, triangles = mesh["points"], mesh["triangles"]
    check_closed_mesh(points, triangles)
    low = min(p[2] for p in points)
    height = max(p[2] for p in points) - low
    zs = slice_heights(height, receiver)
    if len(zs) < 2:
        return SupportResult(False, [], len(zs))
    shifted = [(x, y, z - low) for x, y, z in points]
    buckets = layer_buckets(shifted, triangles, zs)
    layers = [slice_loops(shifted, triangles, bucket, z) for bucket, z in zip(buckets, zs)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    bounds = ((min(xs), min(ys)), (max(xs), max(ys)))
    workers = max(1, min(jobs or os.cpu_count() or 1, 8))
    size = max(24, math.ceil((len(zs) - 1) / workers))
    starts = list(range(1, len(zs), size))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        parts = list(pool.map(
            lambda first: run_chunk(layers[first - 1:first + size], bounds, receiver, openscad, first, zs),
            starts))
    findings = [f for part in parts for f in part]
    findings.sort(key=lambda f: (f.kind != "floating-region", f.layer))
    return SupportResult(bool(findings), findings, len(zs))


def interpret(polygons, layout, first_layer, zs, receiver: Receiver) -> list:
    px, py, columns, rows = layout["px"], layout["py"], layout["columns"], layout["rows"]
    ox, oy = layout["ox"], layout["oy"]
    cells: dict[tuple[int, int], list] = {}
    for poly in polygons:
        cx, cy = poly[0]
        if cx < 0 or cy < 0:
            continue
        col, row = int(cx // px), int(cy // py)
        lane, rowk = divmod(row, rows)
        layer = first_layer + rowk * columns + col
        # Back to the part's frame so findings read in model coordinates.
        cells.setdefault((lane, layer), []).append([(x - col * px - ox, y - row * py - oy) for x, y in poly])
    findings = []
    for layer in sorted({layer for _, layer in cells}):
        extrudable = nest(cells.get((0, layer), []))
        touching = nest(cells.get((1, layer), []))
        for region in extrudable:
            if not any(within(region, piece[0][0]) for piece in touching):
                findings.append(Finding("floating-region", layer, zs[layer], region[0][0]))
        supported_edges = nest(cells.get((3, layer), []))
        for overhang in nest(cells.get((2, layer), [])):
            anchors = [v for (outer, holes) in supported_edges if within(overhang, outer[0])
                       for ring in [outer, *holes] for v in ring]
            if not anchors:
                continue
            far, where = 0.0, None
            for vertex in overhang[0]:
                nearest = min(math.hypot(vertex[0] - a[0], vertex[1] - a[1]) for a in anchors)
                if nearest > far:
                    far, where = nearest, vertex
            if far > receiver.cantilever_mm:
                findings.append(Finding("cantilever", layer, zs[layer], where, far))
    return findings


# ---- generated packages --------------------------------------------------------------------

def package_objects(path: Path) -> list[tuple[str, dict]]:
    """The printed bodies in one 3MF job, one per distinct object (copies are the same mesh).

    For an object made of components (a body plus setting regions), select the `normal_part`
    component from `Metadata/model_settings.config` when present; otherwise fall back to its
    first component. Modifier volumes are not printed material.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
            config = (ET.fromstring(archive.read("Metadata/model_settings.config"))
                      if "Metadata/model_settings.config" in archive.namelist() else None)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as error:
        raise GateError(f"{Path(path).name} is not a readable 3MF: {error}") from None
    objects = {o.attrib["id"]: o for o in model.findall("{*}resources/{*}object") if "id" in o.attrib}
    normal_parts: dict[str, list[str]] = {}
    if config is not None:
        for obj in config.findall("object"):
            oid = obj.attrib.get("id")
            if oid is None:
                continue
            parts = obj.findall("part")
            if parts:
                normal_parts[oid] = [
                    p.attrib["id"] for p in parts
                    if p.attrib.get("subtype") == "normal_part" and "id" in p.attrib
                ]

    def lookup_object(oid: str):
        if oid not in objects:
            raise GateError(f"{Path(path).name}: reference to missing object {oid}")
        return objects[oid]

    def mesh_of(element, seen_ids: set[str] | None = None) -> dict:
        oid = element.attrib.get("id", "?")
        seen_ids = set() if seen_ids is None else set(seen_ids)
        if oid in seen_ids:
            raise GateError(f"{Path(path).name}: cyclic component reference at object {oid}")
        seen_ids.add(oid)
        found = element.find("{*}mesh")
        if found is None:
            components = element.findall("{*}components/{*}component")
            if not components:
                raise GateError(f"{Path(path).name}: object {oid} has no mesh")
            if oid in normal_parts:
                selected_ids = normal_parts[oid]
                if len(selected_ids) != 1:
                    raise GateError(
                        f"{Path(path).name}: component object {oid} must have exactly one normal_part in model_settings.config"
                    )
                component_ids = {c.attrib.get("objectid") for c in components}
                if selected_ids[0] not in component_ids:
                    raise GateError(
                        f"{Path(path).name}: normal_part {selected_ids[0]} is not a component of object {oid}"
                    )
                return mesh_of(lookup_object(selected_ids[0]), seen_ids)
            comp_id = components[0].attrib.get("objectid")
            if comp_id is None:
                raise GateError(f"{Path(path).name}: object {oid} component has no objectid")
            return mesh_of(lookup_object(comp_id), seen_ids)
        try:
            points = [tuple(float(v.attrib[axis]) for axis in "xyz") for v in found.findall("{*}vertices/{*}vertex")]
            triangles = [tuple(int(t.attrib[k]) for k in ("v1", "v2", "v3")) for t in found.findall("{*}triangles/{*}triangle")]
        except (KeyError, ValueError) as error:
            raise GateError(f"{Path(path).name}: malformed mesh in object {oid}: {error}") from None
        return {"points": points, "triangles": triangles}

    seen, found = set(), []
    for item in model.findall("{*}build/{*}item"):
        oid = item.attrib.get("objectid")
        if oid is None:
            raise GateError(f"{Path(path).name}: build item has no objectid")
        element = lookup_object(oid)
        mesh = mesh_of(element)
        key = (element.attrib.get("name", ""), tuple(mesh["points"]), tuple(mesh["triangles"]))
        if key not in seen:
            seen.add(key)
            found.append((element.attrib.get("name", element.attrib["id"]), mesh))
    if not found:
        raise GateError(f"{Path(path).name} holds no printable object")
    return found


def check_package(path: Path, openscad: list[str], receiver: Receiver = REFERENCE) -> dict[str, SupportResult]:
    """Support verdict for each distinct object in a generated 3MF, keyed by object name."""
    return {name: check_mesh(mesh, openscad, receiver) for name, mesh in package_objects(path)}


# ---- file size ------------------------------------------------------------------------------

HEADROOM = 0.10   # a file may be this much larger than its baseline before it is rejected


def size_limit(baseline: int, headroom: float = HEADROOM) -> int:
    return math.ceil(baseline * (1 + headroom))


def size_findings(sizes: dict[str, int], baselines: dict[str, int], headroom: float = HEADROOM) -> list[str]:
    """One line for each file over its limit, or without a baseline to hold it to."""
    problems = []
    for name, size in sorted(sizes.items()):
        if name not in baselines:
            problems.append(f"{name}: {size} bytes has no recorded baseline")
        elif size > size_limit(baselines[name], headroom):
            problems.append(f"{name}: {size} bytes exceeds the limit {size_limit(baselines[name], headroom)} "
                            f"(baseline {baselines[name]} + {headroom:.0%})")
    return problems
