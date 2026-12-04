#!/usr/bin/env python3
"""Parametric desk stands for the CSI boards: ESP32-S3 ("s3"), ESP32-WROOM ("wroom"), and XIAO ESP32-S3 ("xiao").

All stands leave the USB connector free and carry the SMA bulkhead mast for
the external whip, but the boards differ enough that they are separate builders:

* ``s3``    - 1.6 mm PCB. Two posts grip the side edges, a mast at the back
              carries the SMA bulkhead of the external whip.
* ``wroom`` - pin headers make it ~21 mm thick, and the headers run along both
              long edges, so nothing can grip the edges. A socket takes the
              lower end of the board and the whole socket leans back 10 degrees,
              which keeps it stable without touching the pins. A mast at the back
              carries the SMA bulkhead of the external whip, same as ``s3``.
* ``xiao``  - 17.8 x 21.0 x 5.0 mm flat-bottom RX board. A horizontal cradle
              seats the board with front corner stops, cutouts for USB-C and
              the u.FL coax, a matching snap-fit lid (printed on end next to
              the stand), and the same SMA mast behind it.

Run with CadQuery installed:

    uv run --with cadquery --with cairosvg --with pillow python stand.py s3
    uv run --with cadquery --with cairosvg --with pillow python stand.py wroom
    uv run --with cadquery --with cairosvg --with pillow python stand.py xiao
    uv run --with cadquery --with cairosvg --with pillow python stand.py xiao-lid

Each run writes ``<profile>.stl`` (print this) and ``<profile>-preview.png``
next to the script.
"""

import pathlib
import sys

import cadquery as cq

# --- shared -----------------------------------------------------------------
SEAT_H = 18.0        # board bottom above the table: room for the USB-C cable
BASE_T = 4.0


def box(x0, x1, y0, y1, z0, z1):
    """Axis-aligned box from two corners."""
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


# ===========================================================================
# ESP32-S3
# ===========================================================================
S3 = dict(
    board_w=27.94,        # width, horizontal when the board stands
    board_h=57.15,        # height when the board stands
    board_t=1.60,         # PCB thickness
    slot_clear=0.50,      # total clearance across the board thickness
    width_clear=0.40,     # total clearance across the board width
    grip_depth=4.0,       # how far the fingers reach over each board face
    wall=5.0,             # post wall outside the board edge
    post_d=24.0,          # post size, front to back
    grip_top=38.0,        # posts stop here; everything above stays free
    base_margin=9.0,      # base extension beyond the posts, each side
    base_back=34.0,
    base_front=16.0,
    cable_x=(7.0, 20.94),  # opening under the USB-C ports
    cable_y=(-9.0, 18.0),
    lead_in=2.5,
    # external antenna: SMA bulkhead standing upright on a shelf behind the
    # board.  The board sits upside down (antenna down, Type-C up), so the
    # plugs need no relief and nothing has to clear the top of the board.
    mast_x=13.97,          # hole axis, level with the board centre
    mast_y=-17.5,          # hole centre, behind the board and clear of the cable cut
    mast_hole_d=6.5,       # SMA / RP-SMA bulkhead thread is 6.35 mm
    mast_shelf=16.0,       # shelf size, front to back and left to right
    mast_wall_t=3.0,       # back wall under the shelf
    mast_side_w=3.0,       # side walls that carry the shelf edges
    mast_shelf_t=4.0,      # shelf thickness
    mast_top=22.0,         # table to the top of the shelf
)


def shelf_mast(p):
    """Shelf that seats the SMA bulkhead, carried by three walls.

    A shelf hanging off one wall alone leaves a 13 mm ceiling with nothing
    under it, and filament laid across a gap that wide is still soft enough to
    sag.  The two side walls run to the open edge, so the underside is a 10 mm
    bridge between them instead of a free span.  ``mast_open_dir`` chooses
    which Y face stays open toward the board/socket (+1 for +Y, -1 for -Y) so
    the bulkhead nut can still be slipped in from there.
    """
    half = p["mast_shelf"] / 2
    x0, x1 = p["mast_x"] - half, p["mast_x"] + half
    y0, y1 = p["mast_y"] - half, p["mast_y"] + half
    shelf_bottom = p["mast_top"] - p["mast_shelf_t"]

    if p.get("mast_open_dir", 1) > 0:
        wall = box(x0, x1, y0, y0 + p["mast_wall_t"], 0, shelf_bottom)
    else:
        wall = box(x0, x1, y1 - p["mast_wall_t"], y1, 0, shelf_bottom)

    body = wall
    body = body.union(box(x0, x0 + p["mast_side_w"], y0, y1, 0, shelf_bottom))
    body = body.union(box(x1 - p["mast_side_w"], x1, y0, y1, 0, shelf_bottom))
    body = body.union(box(x0, x1, y0, y1, shelf_bottom, p["mast_top"]))

    hole = (cq.Workplane("XY").circle(p["mast_hole_d"] / 2)
            .extrude(p["mast_shelf_t"] + 2)
            .translate((p["mast_x"], p["mast_y"], shelf_bottom - 1)))
    return body.cut(hole)


def build_s3(p):
    slot_w = p["board_t"] + p["slot_clear"]
    w = p["board_w"]

    base_x0 = -p["wall"] - p["base_margin"]
    base_x1 = w + p["wall"] + p["base_margin"]
    base = (cq.Workplane("XY")
            .box(base_x1 - base_x0, p["base_back"] + p["base_front"], BASE_T, centered=False)
            .translate((base_x0, -p["base_back"], 0))
            .edges("|Z").fillet(3.0))

    left = box(-p["wall"], p["grip_depth"], -p["post_d"] / 2, p["post_d"] / 2, 0, p["grip_top"])
    right = box(w - p["grip_depth"], w + p["wall"], -p["post_d"] / 2, p["post_d"] / 2, 0, p["grip_top"])
    body = base.union(left).union(right)

    body = body.cut(box(-p["width_clear"] / 2, w + p["width_clear"] / 2,
                        -slot_w / 2, slot_w / 2, SEAT_H, p["grip_top"] + 1))

    lead_in = (cq.Workplane("YZ")
               .polyline([(-slot_w / 2, p["grip_top"] - p["lead_in"]),
                          (slot_w / 2, p["grip_top"] - p["lead_in"]),
                          (slot_w / 2 + 1.0, p["grip_top"] + 1.0),
                          (-(slot_w / 2 + 1.0), p["grip_top"] + 1.0)])
               .close().extrude(w + 2).translate((-1, 0, 0)))
    body = body.cut(lead_in)

    body = body.cut(box(p["cable_x"][0], p["cable_x"][1],
                        p["cable_y"][0], p["cable_y"][1], -1, BASE_T + 1))

    body = body.union(shelf_mast(p))

    return body.clean()


# ===========================================================================
# ESP32-WROOM dev board with pin headers
# ===========================================================================
WROOM = dict(
    board_w=27.90,        # short side, horizontal when the board stands
    board_h=48.20,        # long side, vertical when the board stands
    pcb_t=1.60,
    pin_out=11.0,         # male pins below the PCB
    header_out=8.5,       # female header bodies above the PCB
    socket_clear=0.8,     # total clearance around the board
    wall_t=3.5,           # side walls of the socket
    back_t=3.5,           # back wall the board leans on
    lip_t=3.0,            # front lip that stops the board sliding forward
    lip_h=12.0,           # how far the lip rises above the seat
    socket_top=42.0,      # top of the side and back walls above the table
    lean=10.0,            # degrees, leans back so it cannot fall forward
    channel_x=(2.0, 25.9),  # opening through the seat, wide enough for plugs
    cable_x=(6.5, 18.9),    # narrower notch in the base, under the ports
    cable_cut_y=4.0,        # base is open under the power connector too
    base_margin=10.0,
    base_back=24.0,       # towards the pins
    base_front=42.0,      # behind the socket, carries the antenna mast
    # external antenna: same upright SMA bulkhead shelf as S3, placed behind
    # the leaning socket with its open face pointing toward the socket (-Y) so
    # the bulkhead nut can be slipped in and tightened from the board side.
    mast_x=13.95,          # hole axis, level with the board centre
    mast_y=32.0,           # hole centre, clear of the leaning socket and board
    mast_hole_d=6.5,       # SMA / RP-SMA bulkhead thread is 6.35 mm
    mast_shelf=16.0,       # shelf size, front to back and left to right
    mast_wall_t=3.0,       # outer back wall (+Y)
    mast_side_w=3.0,       # side walls that carry the shelf edges
    mast_shelf_t=4.0,      # shelf thickness
    mast_top=22.0,         # table to the top of the shelf
    mast_open_dir=-1,      # open face points toward the socket (-Y)
)


def build_wroom(p):
    w = p["board_w"]
    pin = p["pin_out"]
    hdr = p["header_out"]
    clr = p["socket_clear"]

    # board occupies X 0..W, Y -pin..+(pcb + header): pins to the front,
    # the female headers behind the PCB
    x0, x1 = -clr / 2, w + clr / 2
    y0, y1 = -pin - clr / 2, p["pcb_t"] + hdr + clr / 2

    outer_x0 = x0 - p["wall_t"]
    outer_x1 = x1 + p["wall_t"]
    front = y0 - p["lip_t"]
    back = y1 + p["back_t"]

    seat = box(outer_x0, outer_x1, front, back, 0, SEAT_H)
    sides = (box(outer_x0, x0, y0, y1, SEAT_H, p["socket_top"])
             .union(box(x1, outer_x1, y0, y1, SEAT_H, p["socket_top"])))
    back_wall = box(outer_x0, outer_x1, y1, back, 0, p["socket_top"])
    lip = box(outer_x0, outer_x1, front, y0, 0, SEAT_H + p["lip_h"])

    socket = seat.union(sides).union(back_wall).union(lip)
    # the seat and the lip are open across the middle: a USB-C plug needs
    # about 13 mm and the two ports together nearly span the board
    socket = socket.cut(box(p["channel_x"][0], p["channel_x"][1],
                            front - 1, back + 1, -1, SEAT_H + 1))

    # lean the whole socket back around the front edge of the seat
    socket = socket.rotate((0, front, SEAT_H), (1, front, SEAT_H), -p["lean"])

    base_x0 = outer_x0 - p["base_margin"]
    base_x1 = outer_x1 + p["base_margin"]
    base = (cq.Workplane("XY")
            .box(base_x1 - base_x0, p["base_back"] + p["base_front"], BASE_T, centered=False)
            .translate((base_x0, -p["base_back"], 0))
            .edges("|Z").fillet(3.0))

    body = base.union(socket)
    # open the base under the connector as well, as wide as the seat channel,
    # so a plug and its cable can drop straight down; the wings keep it solid
    body = body.cut(box(p["channel_x"][0], p["channel_x"][1],
                        -p["base_back"] - 1, p["cable_cut_y"], -1, BASE_T + 1))
    # nothing may hang below the table
    body = body.cut(box(base_x0 - 10, base_x1 + 10, -p["base_back"] - 10,
                        p["base_front"] + 10, -10, 0))

    body = body.union(shelf_mast(p))

    return body.clean()


# ===========================================================================
# Seeed Studio XIAO ESP32-S3 (RX board, flat bottom, no pin headers)
# ===========================================================================
XIAO = dict(
    board_w=17.8,          # width (per Seeed datasheet v1.0)
    board_l=21.0,          # length from USB-C edge to u.FL edge
    board_h=5.0,           # total height with components
    clear=0.40,            # total pocket clearance (0.20 mm per side)
    wall_t=3.0,            # side wall thickness
    front_t=2.0,           # front corner stops (USB-C side)
    back_t=3.0,            # rear cradle wall
    seat_z=6.5,            # board floor height above table (clears USB-C plug)
    cradle_top=12.5,       # top of cradle side walls (6.0 mm headroom above seat)
    back_lip_h=1.5,        # full-width rear stop height above seat_z
    usb_cut_w=13.4,        # front cutout width for USB-C plug overmold
    ufl_cut_w=14.0,        # rear upper cutout width for u.FL connector & coax
    eject_hole_d=8.0,      # bottom push-out hole diameter
    # snap-fit lid: printed upright on its flat Y=0 face next to the stand so
    # filament strands wrap continuously around the U-clip in the XY plane.
    lid_t=2.0,             # lid roof thickness (assembled top Z = 14.5 mm)
    lid_gap=0.20,          # clearance between cradle outer walls and lid arms
    lid_arm_t=1.20,        # spring arm thickness
    lid_hook=0.60,         # hook engagement overlap into cradle side groove
    lid_groove_d=0.80,     # depth of 45-deg side catch groove in cradle walls
    lid_groove_z=4.8,      # bottom Z of cradle catch groove
    lid_flare=0.60,        # outward thumbnail release flare at bottom of arms
    lid_bed_gap=8.0,       # spacing between stand and lid on the print plate
    base_margin=9.0,       # base extension beyond cradle side walls
    base_front=6.0,        # base extension ahead of Y=0
    base_back=62.0,        # base extension to +Y, carrying the antenna mast
    # external antenna: same upright SMA bulkhead shelf as S3/WROOM, placed
    # behind the cradle with its open face pointing toward the cradle (-Y).
    mast_x=8.9,            # hole axis, centred on the board width
    mast_y=50.0,           # hole centre, ~30 mm from u.FL so a 3 cm coax runs straight
    mast_hole_d=6.5,       # SMA / RP-SMA bulkhead thread is 6.35 mm
    mast_shelf=16.0,       # shelf size, front to back and left to right
    mast_wall_t=3.0,       # outer back wall (+Y)
    mast_side_w=3.0,       # side walls that carry the shelf edges
    mast_shelf_t=4.0,      # shelf thickness
    mast_top=22.0,         # table to the top of the shelf
    mast_open_dir=-1,      # open face points toward the XIAO cradle (-Y)
)


def _extrude_xz(pts, y_start, y_end):
    """Extrude a closed 2D (x, z) polyline across Y in [y_start, y_end]."""
    return (cq.Workplane("XZ", origin=(0, y_end, 0))
            .polyline(pts)
            .close()
            .extrude(y_end - y_start))


def build_xiao_stand(p):
    """Build the horizontal drop-in cradle and vertical antenna mast for XIAO."""
    cx = p["board_w"] / 2
    x0, x1 = -p["clear"] / 2, p["board_w"] + p["clear"] / 2
    y0, y1 = -p["clear"] / 2, p["board_l"] + p["clear"] / 2
    outer_x0, outer_x1 = x0 - p["wall_t"], x1 + p["wall_t"]
    outer_y0, outer_y1 = y0 - p["front_t"], y1 + p["back_t"]
    post_top = p["cradle_top"] + p["lid_t"]

    base_x0 = outer_x0 - p["base_margin"]
    base_x1 = outer_x1 + p["base_margin"]
    base = (cq.Workplane("XY")
            .box(base_x1 - base_x0, p["base_front"] + p["base_back"], BASE_T, centered=False)
            .translate((base_x0, -p["base_front"], 0))
            .edges("|Z").fillet(3.0))

    cradle = box(outer_x0, outer_x1, outer_y0, outer_y1, 0, post_top)
    # Cut the lid bay above the side walls between the front & back corner posts.
    cradle = cradle.cut(box(outer_x0 - 1, outer_x1 + 1, y0, y1, p["cradle_top"], post_top + 1))
    cradle = cradle.cut(box(x0, x1, y0, y1, p["seat_z"], post_top + 1))
    # Cut the USB-C opening down through -1 before unioning base to avoid a
    # coplanar boolean boundary at Z = BASE_T.
    cradle = cradle.cut(box(cx - p["usb_cut_w"] / 2, cx + p["usb_cut_w"] / 2,
                            outer_y0 - 1, y0, -1, post_top + 1))
    cradle = cradle.cut(box(cx - p["ufl_cut_w"] / 2, cx + p["ufl_cut_w"] / 2,
                            y1, outer_y1 + 1, p["seat_z"] + p["back_lip_h"], post_top + 1))

    # 45-deg side catch grooves and top-outer lead-in chamfers (support-free).
    gz0 = p["lid_groove_z"]
    gd = p["lid_groove_d"]
    gz1 = gz0 + gd
    gz2 = gz1 + gd
    ch = 0.60
    for wall_x, sign in ((outer_x0, -1), (outer_x1, 1)):
        groove = _extrude_xz([
            (wall_x + sign * 1.0, gz0),
            (wall_x - sign * gd, gz0),
            (wall_x - sign * gd, gz1),
            (wall_x, gz2),
            (wall_x + sign * 1.0, gz2),
        ], y0, y1)
        chamfer = _extrude_xz([
            (wall_x - sign * ch, p["cradle_top"]),
            (wall_x, p["cradle_top"] - ch),
            (wall_x + sign * 1.0, p["cradle_top"] - ch),
            (wall_x + sign * 1.0, p["cradle_top"] + 1.0),
            (wall_x - sign * ch, p["cradle_top"] + 1.0),
        ], y0, y1)
        cradle = cradle.cut(groove).cut(chamfer)

    body = base.union(cradle).union(shelf_mast(p))
    eject = (cq.Workplane("XY").circle(p["eject_hole_d"] / 2)
             .extrude(p["seat_z"] + 2)
             .translate((cx, p["board_l"] / 2, -1)))
    body = body.cut(eject)

    return body.clean()


def build_xiao_lid(p):
    """Build the snap-fit U-clip lid in assembled coordinates (Y in [0, board_l])."""
    cx = p["board_w"] / 2
    outer_x1 = p["board_w"] + p["clear"] / 2 + p["wall_t"]
    post_top = p["cradle_top"] + p["lid_t"]

    arm_in = outer_x1 + p["lid_gap"]
    arm_out = arm_in + p["lid_arm_t"]
    hook_tip = outer_x1 - p["lid_hook"]
    flare_out = arm_out + p["lid_flare"]

    gz0 = p["lid_groove_z"]
    gd = p["lid_groove_d"]
    gz1 = gz0 + gd
    gz2 = gz1 + gd
    z_tip_bot = gz1 - 0.40
    z_arm_bot = gz0 - 0.20
    ch = 0.60

    right_pts = [
        (cx, post_top),
        (arm_out - ch, post_top),
        (arm_out, post_top - ch),
        (arm_out, gz1),
        (flare_out, gz1 - p["lid_flare"]),
        (flare_out, z_arm_bot),
        (arm_in, z_arm_bot),
        (arm_in, gz0),
        (hook_tip, z_tip_bot),
        (hook_tip, gz1),
        (arm_in, gz2),
        (arm_in, p["cradle_top"] - ch),
        (arm_in - ch, p["cradle_top"]),
        (cx, p["cradle_top"]),
    ]
    pts = (right_pts
           + [(2 * cx - x, z) for x, z in reversed(right_pts[1:-1])])

    return _extrude_xz(pts, 0.0, p["board_l"]).clean()


def place_xiao_lid_for_print(lid, p, next_to_stand=True):
    """Lay the lid on its roof at Z=0, arms up.

    Standing it on the Y=0 end put a 21 mm tall shell on a 75 mm2 rim of 1.2 mm
    wall; that print came out wrecked.  On its roof the same part sits flat on
    ~590 mm2 and is only 9.9 mm tall, so it neither wobbles nor gets knocked.
    """
    placed = lid.rotate((0, 0, 0), (1, 0, 0), 180.0)
    bb = placed.val().BoundingBox()
    if next_to_stand:
        base_x1 = p["board_w"] + p["clear"] / 2 + p["wall_t"] + p["base_margin"]
        dx = (base_x1 + p["lid_bed_gap"]) - bb.xmin
        dy = (-p["base_front"] + p["base_back"]) / 2 - (bb.ymin + bb.ymax) / 2
    else:
        dx = -bb.xmin
        dy = -bb.ymin
    return placed.translate((dx, dy, -bb.zmin))


def build_xiao(p):
    """Build the XIAO stand and snap-fit lid side-by-side flat on Z=0."""
    stand_body = build_xiao_stand(p)
    lid_body = place_xiao_lid_for_print(build_xiao_lid(p), p, next_to_stand=True)
    return cq.Workplane(obj=cq.Compound.makeCompound([stand_body.val(), lid_body.val()]))


def build_xiao_lid_only(p):
    """Build only the XIAO snap-fit lid in print orientation on Z=0."""
    return place_xiao_lid_for_print(build_xiao_lid(p), p, next_to_stand=False)


# ===========================================================================
def describe_s3(p, body):
    bb = body.val().BoundingBox()
    print("board            %.2f x %.2f x %.2f mm" % (p["board_w"], p["board_h"], p["board_t"]))
    print("slot             %.2f mm (%.2f per side)"
          % (p["board_t"] + p["slot_clear"], p["slot_clear"] / 2))
    print("seat / board top %.1f / %.1f mm" % (SEAT_H, SEAT_H + p["board_h"]))
    print("antenna mast     hole %.1f mm at (%.1f, %.1f), shelf top %.1f mm"
          % (p["mast_hole_d"], p["mast_x"], p["mast_y"], p["mast_top"]))
    print("envelope         %.1f x %.1f x %.1f mm" % (bb.xlen, bb.ylen, bb.zlen))
    print("valid            %s" % body.val().isValid())


def describe_wroom(p, body):
    bb = body.val().BoundingBox()
    thick = p["pin_out"] + p["pcb_t"] + p["header_out"]
    print("board            %.2f x %.2f x %.2f mm (with headers)"
          % (p["board_w"], p["board_h"], thick))
    print("socket interior  %.2f x %.2f mm" % (p["board_w"] + p["socket_clear"],
                                               thick + p["socket_clear"]))
    print("seat / board top %.1f / %.1f mm" % (SEAT_H, SEAT_H + p["board_h"]))
    print("lean             %.0f deg back" % p["lean"])
    print("antenna mast     hole %.1f mm at (%.1f, %.1f), shelf top %.1f mm"
          % (p["mast_hole_d"], p["mast_x"], p["mast_y"], p["mast_top"]))
    print("envelope         %.1f x %.1f x %.1f mm" % (bb.xlen, bb.ylen, bb.zlen))
    print("valid            %s" % body.val().isValid())


def describe_xiao(p, body):
    """Print summary dimensions and validity for the XIAO stand + lid."""
    bb = body.val().BoundingBox()
    solids = body.solids().vals()
    lid_w = p["board_w"] + p["clear"] + 2 * (p["wall_t"] + p["lid_gap"] + p["lid_arm_t"] + p["lid_flare"])
    lid_h = p["cradle_top"] + p["lid_t"] - (p["lid_groove_z"] - 0.20)
    print("board            %.2f x %.2f x %.2f mm" % (p["board_w"], p["board_l"], p["board_h"]))
    print("pocket interior  %.2f x %.2f mm" % (p["board_w"] + p["clear"], p["board_l"] + p["clear"]))
    print("seat / cradle    %.1f / %.1f mm (lid top %.1f mm)"
          % (p["seat_z"], p["cradle_top"], p["cradle_top"] + p["lid_t"]))
    print("snap-fit lid     %.1f x %.1f x %.1f mm (assembled)" % (lid_w, p["board_l"], lid_h))
    print("antenna mast     hole %.1f mm at (%.1f, %.1f), shelf top %.1f mm"
          % (p["mast_hole_d"], p["mast_x"], p["mast_y"], p["mast_top"]))
    print("envelope         %.1f x %.1f x %.1f mm (%d solids)"
          % (bb.xlen, bb.ylen, bb.zlen, len(solids)))
    print("valid            %s" % all(s.isValid() for s in solids))


def describe_xiao_lid(p, body):
    """Print summary dimensions and validity for the standalone XIAO lid."""
    bb = body.val().BoundingBox()
    print("snap-fit lid     %.1f x %.1f x %.1f mm (print orientation)"
          % (bb.xlen, bb.ylen, bb.zlen))
    print("valid            %s" % body.val().isValid())


def render_preview(shape, out_path, projection_dir=(1.3, -1.6, 0.9)):
    """Isometric line drawing next to the STL (needs cairosvg + pillow)."""
    try:
        import io
        import cairosvg
        from PIL import Image
    except ImportError:
        print("preview skipped: pip install cairosvg pillow")
        return
    svg = cq.exporters.getSVG(shape.val(), opts={
        "width": 900, "height": 700,
        "projectionDir": projection_dir,
        "showAxes": False, "showHidden": False,
        "strokeWidth": 0.5, "strokeColor": (30, 30, 30),
        "marginLeft": 20, "marginTop": 20,
    })
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=900, output_height=700,
                           background_color="white")
    Image.open(io.BytesIO(png)).transpose(Image.FLIP_TOP_BOTTOM).save(str(out_path))


CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""


def write_3mf(stl_path, out_path, title):
    """Repackage a binary STL as a 3MF mesh, which slicers open directly."""
    import struct
    import zipfile
    from xml.sax.saxutils import escape

    data = pathlib.Path(stl_path).read_bytes()
    count = struct.unpack("<I", data[80:84])[0]

    vertices = []
    index = {}
    triangles = []
    for i in range(count):
        base = 84 + i * 50 + 12
        ids = []
        for v in range(3):
            x, y, z = struct.unpack("<3f", data[base + v * 12: base + v * 12 + 12])
            key = (round(x, 4), round(y, 4), round(z, 4))
            if key not in index:
                index[key] = len(vertices)
                vertices.append(key)
            ids.append(index[key])
        triangles.append(tuple(ids))

    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
             ' <metadata name="Title">%s</metadata>' % escape(title),
             ' <metadata name="Application">hardware/board-stand/stand.py</metadata>',
             ' <resources>',
             '  <object id="1" type="model">',
             '   <mesh>',
             '    <vertices>']
    parts += ['     <vertex x="%.4f" y="%.4f" z="%.4f"/>' % v for v in vertices]
    parts += ['    </vertices>', '    <triangles>']
    parts += ['     <triangle v1="%d" v2="%d" v3="%d"/>' % tri for tri in triangles]
    parts += ['    </triangles>', '   </mesh>', '  </object>', ' </resources>',
              ' <build><item objectid="1"/></build>', '</model>', '']

    # a fixed timestamp keeps the archive byte-identical between runs
    stamp = (1980, 1, 1, 0, 0, 0)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in (("[Content_Types].xml", CONTENT_TYPES),
                           ("_rels/.rels", RELS),
                           ("3D/3dmodel.model", "\n".join(parts))):
            info = zipfile.ZipInfo(name, stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, text)


PROFILES = {
    "s3": (S3, build_s3, describe_s3, (1.3, -1.6, 0.9)),
    "wroom": (WROOM, build_wroom, describe_wroom, (1.3, 1.6, 0.9)),
    "xiao": (XIAO, build_xiao, describe_xiao, (1.3, -1.6, 0.9)),
    "xiao-lid": (XIAO, build_xiao_lid_only, describe_xiao_lid, (1.3, -1.6, 0.9)),
}


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "s3"
    if name not in PROFILES:
        raise SystemExit("usage: stand.py [%s]" % "|".join(PROFILES))

    params, builder, describe, projection_dir = PROFILES[name]
    here = pathlib.Path(__file__).resolve().parent
    body = builder(params)
    describe(params, body)
    stl = here / ("%s.stl" % name)
    cq.exporters.export(body, str(stl), tolerance=0.02, angularTolerance=0.2)
    write_3mf(stl, here / ("%s.3mf" % name), "%s stand for the CSI boards" % name)
    render_preview(body, here / ("%s-preview.png" % name), projection_dir=projection_dir)
    print("wrote %s.stl, %s.3mf and %s-preview.png" % (name, name, name))
