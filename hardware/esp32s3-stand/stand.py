#!/usr/bin/env python3
"""Parametric desk stand for the ESP32-S3 boards used as CSI transmitters.

The board stands upright with the antenna up and the two USB-C ports on the
bottom edge free: nothing touches the top of the board, and the bottom edge is
seated 18 mm above the table with the base cut away underneath so cables can be
plugged in.

Run with CadQuery installed, e.g.

    uv run --with cadquery python hardware/esp32s3-stand/stand.py

It writes ``stand.stl`` (print this) and ``stand.svg`` (top-left isometric
preview) next to the script.
"""

import pathlib

import cadquery as cq

# --- board -----------------------------------------------------------------
BOARD_W = 27.94      # width, horizontal when the board stands
BOARD_H = 57.15      # height when the board stands
BOARD_T = 1.60       # PCB thickness (measure yours: 1.6 mm is the common value)
ANTENNA_W = 5.30     # antenna section width that has to stay clear

# --- fit -------------------------------------------------------------------
SLOT_CLEAR = 0.50    # total clearance across the board thickness
WIDTH_CLEAR = 0.40   # total clearance across the board width

# --- stand -----------------------------------------------------------------
GRIP_DEPTH = 4.0     # how far the fingers reach over each board face
WALL = 5.0           # post wall outside the board edge
POST_D = 24.0        # post size, front to back
SEAT_H = 18.0        # board bottom above the table: room for USB-C plugs
GRIP_TOP = 38.0      # posts stop here, the antenna area above stays free
BASE_T = 4.0
BASE_MARGIN = 9.0    # base extension beyond the posts, each side
BASE_BACK = 34.0     # base extension behind the board (the antenna mast lives here)
BASE_FRONT = 16.0    # base extension in front of the board
CABLE_X = (7.0, BOARD_W - 7.0)          # opening under the USB-C ports
CABLE_Y = (-9.0, BASE_FRONT + 2.0)
LEAD_IN = 2.5        # chamfered slot entry, helps when dropping the board in

# --- external antenna ------------------------------------------------------
# The boards feed a u.FL pigtail to an SMA bulkhead; the mast gives that
# connector a vertical seat behind the board so the whip stands straight up.
ANT_MAST = True
ANT_MAST_X = BOARD_W / 2      # left/right position of the mast
ANT_MAST_Y = -16.0            # hole centre, behind the board
ANT_HOLE_D = 6.5              # SMA / RP-SMA bulkhead thread is 6.35 mm
ANT_SHELF = 16.0              # shelf size, front to back and left to right
ANT_WALL_T = 3.0              # back wall under the shelf
ANT_SHELF_T = 4.0             # shelf thickness
ANT_SHELF_TOP = 22.0          # table to the top of the shelf (room for the nut)
ANT_COLUMN_D = 10.0


def box(x0, x1, y0, y1, z0, z1):
    """Axis-aligned box from two corners."""
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def antenna_mast():
    """Back wall plus a shelf with a vertical hole for the SMA bulkhead.

    The wall sits at the back edge of the shelf, so the space under the hole
    stays open and the bulkhead nut can be fitted from the side and below.
    """
    shelf_bottom = ANT_SHELF_TOP - ANT_SHELF_T
    y_back = ANT_MAST_Y - ANT_SHELF / 2
    wall = box(ANT_MAST_X - ANT_SHELF / 2, ANT_MAST_X + ANT_SHELF / 2,
               y_back, y_back + ANT_WALL_T, 0, shelf_bottom)
    shelf = box(ANT_MAST_X - ANT_SHELF / 2, ANT_MAST_X + ANT_SHELF / 2,
                y_back, y_back + ANT_SHELF, shelf_bottom, ANT_SHELF_TOP)
    hole = (cq.Workplane("XY").circle(ANT_HOLE_D / 2).extrude(ANT_SHELF_T + 2)
            .translate((ANT_MAST_X, ANT_MAST_Y, shelf_bottom - 1)))
    return wall.union(shelf).cut(hole)


def build():
    slot_w = BOARD_T + SLOT_CLEAR

    # base plate, rounded corners
    base_x0 = -WALL - BASE_MARGIN
    base_x1 = BOARD_W + WALL + BASE_MARGIN
    base = (cq.Workplane("XY")
            .box(base_x1 - base_x0, BASE_BACK + BASE_FRONT, BASE_T, centered=False)
            .translate((base_x0, -BASE_BACK, 0))
            .edges("|Z").fillet(3.0))

    # the two posts, each a wall plus a finger that reaches over a board face
    left = box(-WALL, GRIP_DEPTH, -POST_D / 2, POST_D / 2, 0, GRIP_TOP)
    right = box(BOARD_W - GRIP_DEPTH, BOARD_W + WALL, -POST_D / 2, POST_D / 2, 0, GRIP_TOP)

    body = base.union(left).union(right)

    # slot: everything the board occupies, so the fingers and the seat fall out
    body = body.cut(box(-WIDTH_CLEAR / 2, BOARD_W + WIDTH_CLEAR / 2,
                        -slot_w / 2, slot_w / 2, SEAT_H, GRIP_TOP + 1))

    # chamfered entry so the board drops in instead of catching on the fingers
    lead_in = (cq.Workplane("YZ")
               .polyline([(-slot_w / 2, GRIP_TOP - LEAD_IN),
                          (slot_w / 2, GRIP_TOP - LEAD_IN),
                          (slot_w / 2 + 1.0, GRIP_TOP + 1.0),
                          (-(slot_w / 2 + 1.0), GRIP_TOP + 1.0)])
               .close()
               .extrude(BOARD_W + 2)
               .translate((-1, 0, 0)))
    body = body.cut(lead_in)

    # keep the base clear under the USB-C ports so cables can be plugged in
    body = body.cut(box(CABLE_X[0], CABLE_X[1], CABLE_Y[0], CABLE_Y[1], -1, BASE_T + 1))

    if ANT_MAST:
        body = body.union(antenna_mast())

    return body.clean()


def describe(body):
    bb = body.val().BoundingBox()
    slot_w = BOARD_T + SLOT_CLEAR
    print("envelope          %.1f x %.1f x %.1f mm" % (bb.xlen, bb.ylen, bb.zlen))
    print("board             %.2f x %.2f x %.2f mm" % (BOARD_W, BOARD_H, BOARD_T))
    print("slot              %.2f mm wide (%.2f per side)" % (slot_w, SLOT_CLEAR / 2))
    print("board width play  %.2f mm total" % WIDTH_CLEAR)
    print("seat height       %.1f mm above the table" % SEAT_H)
    print("board top         %.1f mm above the table" % (SEAT_H + BOARD_H))
    print("free above grips  %.1f mm (antenna %.1f mm wide stays untouched)"
          % (SEAT_H + BOARD_H - GRIP_TOP, ANTENNA_W))
    if ANT_MAST:
        print("antenna mast      hole %.1f mm at (%.1f, %.1f), shelf top %.1f mm"
              % (ANT_HOLE_D, ANT_MAST_X, ANT_MAST_Y, ANT_SHELF_TOP))
    print("solid is valid    %s" % body.val().isValid())


def render_preview(shape, out_path):
    """Write an isometric line drawing next to the STL (needs cairosvg + pillow)."""
    try:
        import io
        import cairosvg
        from PIL import Image
    except ImportError:
        print("preview.png skipped: pip install cairosvg pillow")
        return
    svg = cq.exporters.getSVG(shape.val(), opts={
        "width": 900, "height": 700,
        "projectionDir": (1.3, -1.6, 0.9),
        "showAxes": False, "showHidden": False,
        "strokeWidth": 0.5, "strokeColor": (30, 30, 30),
        "marginLeft": 20, "marginTop": 20,
    })
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=900, output_height=700,
                           background_color="white")
    # CAD projections come out with the Z axis pointing down the page
    Image.open(io.BytesIO(png)).transpose(Image.FLIP_TOP_BOTTOM).save(str(out_path))


if __name__ == "__main__":
    here = pathlib.Path(__file__).resolve().parent
    stand = build()
    describe(stand)
    cq.exporters.export(stand, str(here / "stand.stl"),
                        tolerance=0.02, angularTolerance=0.2)
    render_preview(stand, here / "preview.png")
    print("wrote stand.stl and preview.png")
