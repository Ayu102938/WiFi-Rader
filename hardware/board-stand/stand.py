#!/usr/bin/env python3
"""Parametric desk stands for the CSI boards: ESP32-S3 ("s3") and ESP32-WROOM ("wroom").

Both stands hold the board upright with the USB connector free, but the boards
differ enough that they are separate builders:

* ``s3``    - 1.6 mm PCB. Two posts grip the side edges, a mast at the back
              carries the SMA bulkhead of the external whip.
* ``wroom`` - pin headers make it ~21 mm thick, and the headers run along both
              long edges, so nothing can grip the edges. A socket takes the
              lower end of the board and the whole socket leans back 10 degrees,
              which keeps it stable without touching the pins.

Run with CadQuery installed:

    uv run --with cadquery --with cairosvg --with pillow python stand.py s3
    uv run --with cadquery --with cairosvg --with pillow python stand.py wroom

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


def antenna_wall(p):
    """Vertical wall with a horizontal SMA bulkhead hole, plus a reinforcing web.

    The whip has a right-angle base, so the hole must be horizontal for the
    elbow to turn it upright.  ``ant_gusset_dir`` says which side of the wall
    faces the board; the web goes there.
    """
    y0 = p["ant_wall_y"] - p["ant_wall_t"] / 2
    y1 = p["ant_wall_y"] + p["ant_wall_t"] / 2
    wall = box(p["ant_wall_x"] - p["ant_wall_w"] / 2, p["ant_wall_x"] + p["ant_wall_w"] / 2,
               y0, y1, 0, p["ant_wall_h"])

    face = y1 if p["ant_gusset_dir"] > 0 else y0
    web = (cq.Workplane("YZ")
           .polyline([(face, 0),
                      (face + p["ant_gusset_dir"] * p["ant_gusset_d"], 0),
                      (face, p["ant_gusset_h"])])
           .close().extrude(p["ant_wall_w"])
           .translate((p["ant_wall_x"] - p["ant_wall_w"] / 2, 0, 0)))

    hole = cq.Workplane(obj=cq.Solid.makeCylinder(
        p["ant_hole_d"] / 2, p["ant_wall_t"] + 2,
        cq.Vector(p["ant_wall_x"], y0 - 1, p["ant_hole_z"]),
        cq.Vector(0, 1, 0)))

    return wall.union(web).cut(hole)


def shelf_mast(p):
    """Shelf that seats the SMA bulkhead, carried by a back and two side walls.

    A shelf hanging off the back wall alone leaves a 13 mm ceiling with nothing
    under it, and filament laid across a gap that wide is still soft enough to
    sag.  The two side walls run to the front edge, so the underside is a 10 mm
    bridge between them instead of a free span; the front stays open so the
    bulkhead nut can still be slipped in from there.
    """
    half = p["mast_shelf"] / 2
    x0, x1 = p["mast_x"] - half, p["mast_x"] + half
    y_back = p["mast_y"] - half
    y_front = p["mast_y"] + half
    shelf_bottom = p["mast_top"] - p["mast_shelf_t"]

    body = box(x0, x1, y_back, y_back + p["mast_wall_t"], 0, shelf_bottom)
    body = body.union(box(x0, x0 + p["mast_side_w"], y_back, y_front, 0, shelf_bottom))
    body = body.union(box(x1 - p["mast_side_w"], x1, y_back, y_front, 0, shelf_bottom))
    body = body.union(box(x0, x1, y_back, y_front, shelf_bottom, p["mast_top"]))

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
    base_front=42.0,      # behind the socket, carries the antenna wall
    # external antenna: horizontal bulkhead hole in a wall behind the socket
    antenna=True,
    ant_wall_x=13.95,
    ant_wall_w=20.0,
    ant_wall_t=5.0,
    ant_wall_y=32.5,      # clear of the leaning socket
    ant_wall_h=45.0,
    ant_hole_z=40.0,
    ant_hole_d=6.4,
    ant_gusset_d=10.0,
    ant_gusset_h=14.0,
    ant_gusset_dir=-1,    # web on the board side (-Y)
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

    if p["antenna"]:
        body = body.union(antenna_wall(p))

    return body.clean()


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
    print("antenna hole     %.1f mm at x=%.1f, y=%.1f, z=%.1f"
          % (p["ant_hole_d"], p["ant_wall_x"], p["ant_wall_y"], p["ant_hole_z"]))
    print("envelope         %.1f x %.1f x %.1f mm" % (bb.xlen, bb.ylen, bb.zlen))
    print("valid            %s" % body.val().isValid())


def render_preview(shape, out_path):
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
        "projectionDir": (1.3, -1.6, 0.9),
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
    "s3": (S3, build_s3, describe_s3),
    "wroom": (WROOM, build_wroom, describe_wroom),
}


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "s3"
    if name not in PROFILES:
        raise SystemExit("usage: stand.py [%s]" % "|".join(PROFILES))

    params, builder, describe = PROFILES[name]
    here = pathlib.Path(__file__).resolve().parent
    body = builder(params)
    describe(params, body)
    stl = here / ("%s.stl" % name)
    cq.exporters.export(body, str(stl), tolerance=0.02, angularTolerance=0.2)
    write_3mf(stl, here / ("%s.3mf" % name), "%s stand for the CSI boards" % name)
    render_preview(body, here / ("%s-preview.png" % name))
    print("wrote %s.stl, %s.3mf and %s-preview.png" % (name, name, name))
