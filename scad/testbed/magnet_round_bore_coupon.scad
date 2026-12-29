// magnet_round_bore_coupon.scad
// version: 0.1.0
// Dual-face plain-round-bore press-fit coupon for 6x1.5 mm disc magnets,
// plus an unchanged 8B crush-rib control (issue #30).
//
// Layout (2 rows x 5 columns on each face, 94 x 54 x 8 mm solid plate):
//   Row 0 (front): 5.90, 5.95, 6.00, 6.05, 6.10 mm plain round bores
//   Row 1 (back):  6.15, 6.20, 6.25, 6.30 mm plain round bores + 8B control
//
// Shared well depth and lead-in:
//   depth = 2.30 mm, 45-degree lead-in chamfer = 0.30 mm.
//   8B control = 6.10 mm bore, 5.60 mm rib-tip diameter (0.25 mm radial
//   protrusion), 8 ribs at 45-degree spacing, 0.80 mm rib width, cut with
//   hutchfinity_magnet_well_cut() from ../magnet_well.scad.
//
// Faces and reading orientation:
//   - z = 0 is the bed-facing side ("BED 6x1.5"), matching how tub feet and
//     riding-slab-down casings print. Flipping the coupon 180 degrees around
//     the Y axis (like turning a page) presents the BED face in the same
//     left-to-right reading order as the TOP face, with forward upright text.
//   - z = PLATE_Z is the face-up comparison side ("TOP 6x1.5").
//   - All labels are recessed into flat faces so both sides print without
//     support and allow flush/shy magnet seating inspection.
//
// Export STL on demand (generated meshes are never committed as source):
//   openscad --backend=Manifold --export-format=binstl \
//     -o preview/magnet-round-bore-coupon.stl \
//     scad/testbed/magnet_round_bore_coupon.scad

use <../magnet_well.scad>;

$fn = 64;

EPS = 0.01;
WELL_FN = 64;
TEXT_FN = 24;

// Plain round-bore diameter sweep (mm) and formatted two-decimal markings.
ROUND_BORE_DIAMETERS = [5.90, 5.95, 6.00, 6.05, 6.10, 6.15, 6.20, 6.25, 6.30];
ROUND_BORE_LABELS = ["5.90", "5.95", "6.00", "6.05", "6.10", "6.15", "6.20", "6.25", "6.30"];

// Unchanged 8B seven-field control (6x1.5 mm magnet recipe candidate).
CONTROL_8B_BORE_DIAMETER = 6.10;
CONTROL_8B_RIB_TIP_DIAMETER = 5.60;
CONTROL_8B_RIB_COUNT = 8;
CONTROL_8B_RIB_WIDTH = 0.80;
CONTROL_8B_LABEL = "8B";

// Shared well depth and lead-in chamfer retained across all wells on both faces.
WELL_DEPTH = 2.30;
WELL_CHAMFER = 0.30;

// Compact dual-face plate dimensions (mm) with generous perimeter and web land.
COLS = 5;
ROWS = 2;
WELL_PITCH_X = 18.0;
MARGIN_X = 11.0;
ROW0_Y = 15.0;
ROW1_Y = 39.0;
PLATE_X = 2 * MARGIN_X + (COLS - 1) * WELL_PITCH_X; // 94.0 mm
PLATE_Y = ROW0_Y + ROW1_Y;                          // 54.0 mm
PLATE_Z = 8.0;                                      // 3.40 mm solid web between opposing 2.30 mm wells

// Recessed face markings. At 6.0 mm the bold strokes are about one 0.8 mm
// nozzle wide, so the marks stay open on the coarse profile.
LABEL_MARGIN_Y = 6.5;
LABEL_SIZE = 6.0;
FACE_LABEL_SIZE = 6.0;
LABEL_DEPTH = 0.8;
LABEL_FONT = "Liberation Sans:style=Bold";
TOP_FACE_LABEL = "TOP 6x1.5";
BED_FACE_LABEL = "BED 6x1.5";

// [row, col, bore_diameter, rib_tip_diameter, rib_count, rib_width, label]
function round_bore_coupon_specs() = concat(
    [for (i = [0 : len(ROUND_BORE_DIAMETERS) - 1])
        [
            floor(i / COLS),
            i % COLS,
            ROUND_BORE_DIAMETERS[i],
            ROUND_BORE_DIAMETERS[i],
            CONTROL_8B_RIB_COUNT,
            CONTROL_8B_RIB_WIDTH,
            ROUND_BORE_LABELS[i]
        ]
    ],
    [[
        1,
        COLS - 1,
        CONTROL_8B_BORE_DIAMETER,
        CONTROL_8B_RIB_TIP_DIAMETER,
        CONTROL_8B_RIB_COUNT,
        CONTROL_8B_RIB_WIDTH,
        CONTROL_8B_LABEL
    ]]
);

function round_bore_coupon_plate_size() = [PLATE_X, PLATE_Y, PLATE_Z];

function _col_x(col) = MARGIN_X + col * WELL_PITCH_X;
function _row_y(row) = row == 0 ? ROW0_Y : ROW1_Y;
function _row_label_y(row) = row == 0 ? LABEL_MARGIN_Y : PLATE_Y - LABEL_MARGIN_Y;

function round_bore_coupon_well_center(row, col, face = "top") =
    face == "top"
        ? [_col_x(col), _row_y(row)]
        : [PLATE_X - _col_x(col), _row_y(row)];

function round_bore_coupon_label_center(row, col, face = "top") =
    face == "top"
        ? [_col_x(col), _row_label_y(row)]
        : [PLATE_X - _col_x(col), _row_label_y(row)];

module _recessed_label(pos, text_str, size, face) {
    if (face == "top") {
        translate([pos[0], pos[1], PLATE_Z - LABEL_DEPTH])
        linear_extrude(height = LABEL_DEPTH + EPS, convexity = 10)
        text(
            text_str,
            size = size,
            font = LABEL_FONT,
            halign = "center",
            valign = "center",
            $fn = TEXT_FN
        );
    } else {
        translate([pos[0], pos[1], LABEL_DEPTH])
        rotate([0, 180, 0])
        linear_extrude(height = LABEL_DEPTH + EPS, convexity = 10)
        text(
            text_str,
            size = size,
            font = LABEL_FONT,
            halign = "center",
            valign = "center",
            $fn = TEXT_FN
        );
    }
}

module _face_well_cut(spec, face) {
    center = round_bore_coupon_well_center(spec[0], spec[1], face);
    if (face == "bed") {
        hutchfinity_magnet_well_cut(
            center,
            bore_diameter = spec[2],
            rib_tip_diameter = spec[3],
            well_depth = WELL_DEPTH,
            well_chamfer = WELL_CHAMFER,
            rib_count = spec[4],
            rib_width = spec[5],
            $fn = WELL_FN
        );
    } else {
        translate([center[0], center[1], PLATE_Z])
        rotate([180, 0, 0])
        hutchfinity_magnet_well_cut(
            [0, 0],
            bore_diameter = spec[2],
            rib_tip_diameter = spec[3],
            well_depth = WELL_DEPTH,
            well_chamfer = WELL_CHAMFER,
            rib_count = spec[4],
            rib_width = spec[5],
            $fn = WELL_FN
        );
    }
}

module magnet_round_bore_coupon() {
    specs = round_bore_coupon_specs();
    max_mouth_d = max([for (s = specs) s[2]]) + 2 * WELL_CHAMFER;

    assert(len(ROUND_BORE_DIAMETERS) == 9 && len(ROUND_BORE_LABELS) == 9,
        "plain round-bore sweep must define nine diameters and labels");
    assert(len(specs) == ROWS * COLS,
        "coupon layout must fill the 2x5 well grid");
    assert(WELL_DEPTH > 0 && WELL_CHAMFER >= 0 && WELL_CHAMFER < WELL_DEPTH / 2,
        "well depth must be positive and lead-in chamfer must stay under half depth");
    assert(PLATE_Z > 2 * WELL_DEPTH + 1.0,
        "plate thickness must leave a solid separator between opposing wells");
    assert(PLATE_Z > 2 * LABEL_DEPTH + 1.0,
        "plate thickness must leave solid material between opposing labels");
    assert(WELL_PITCH_X > max_mouth_d + 4.0,
        "adjacent wells must retain solid wall clearance");
    assert(MARGIN_X > max_mouth_d / 2 + 4.0,
        "outer wells must retain solid perimeter wall clearance");
    assert(ROW0_Y - max_mouth_d / 2 > LABEL_MARGIN_Y + LABEL_SIZE / 2 + 1.0,
        "row labels must stay clear of well chamfer openings");
    assert(ROW1_Y - ROW0_Y > max_mouth_d + FACE_LABEL_SIZE + 4.0,
        "center face label must stay clear of both well rows");

    difference() {
        cube([PLATE_X, PLATE_Y, PLATE_Z]);

        for (face = ["bed", "top"]) {
            for (s = specs) {
                _face_well_cut(s, face);
                _recessed_label(
                    round_bore_coupon_label_center(s[0], s[1], face),
                    s[6],
                    LABEL_SIZE,
                    face
                );
            }
            _recessed_label(
                [PLATE_X / 2, PLATE_Y / 2],
                face == "top" ? TOP_FACE_LABEL : BED_FACE_LABEL,
                FACE_LABEL_SIZE,
                face
            );
        }
    }
}

magnet_round_bore_coupon();
