"""Vehicle cabin: inner shell (door cards, pillars, headliner, floor) with the same window openings as the
body, dashboard, steering wheel, seats, gear lever, interior mirror and a few forgotten objects.
Low resolution on purpose (it is seen through glass) but real geometry.

Design keys (sp.cab, Blender space, front = -Y, driver at +X):
  rings / ids   inner shell ring stack (see _vshell.build) - ids must match the body ring ids above the belt
  floor_z, belt_z, dash_y (rear face of the dashboard), dash_z (top), seat_y (front seats H-point y),
  rear_y (rear bench, None = two-seater / van), shelf (y0, y1, z) parcel shelf or None, hwi inner half width
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from lib import core, geo
from props import _vcut as vc
from props import _vparts as vp
from props import _vshell as vs

RING = vc.RING


def shell(sp, M, cols, detail=True):
    cab = sp.cab
    names = ["int_door", "int_trim", "headliner", "carpet"]
    belt = cab.belt_id
    top = cab.ids[-1]

    def mat_fn(kind, k, p):
        if kind == "bottom":
            return 3
        if kind == "top":
            return 2
        rid = cab.ids[k]
        if rid < cab.ids[1]:
            return 3
        if rid < belt:
            return 0
        return 2 if rid >= top - 1 else 1
    ob = vs.build(sp.name + "_cabin", cols, cab.rings, cap_top={}, cap_bottom={}, levels=1, ring_ids=cab.ids,
                  flip=True, mat_fn=mat_fn, mats=[M[n] for n in names])
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    grow = cab.get("win_grow", 0.016)
    for w in sp.windows or []:
        f = (lambda g: (lambda X: g(X) - grow))(w["f"])
        fs = vc.cut_region(bm, f, w.get("m"))
        vc.delete_faces(bm, fs)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.shade_smooth()
    ob["uv_mode"] = "own"
    return ob


def seat(name, M, x, y, z, w=0.50, recline=22.0, bench=False, mat="seat", head=True, hx=(0.0,)):
    parts = []
    cush = vp.rbox(name + "_c", (w, 0.52, 0.15), 0.07, M[mat], loc=(x, y - 0.02, z + 0.075), levels=1, top_r=0.06, crown=0.012)
    back = vp.rbox(name + "_b", (w * 0.97, 0.13, 0.62), 0.06, M[mat], levels=1, top_r=0.07, taper=0.02)
    a = math.radians(recline)
    back.data.transform(Matrix.Translation((x, y + 0.24, z + 0.10)) @ Matrix.Rotation(-a, 4, "X") @ Matrix.Translation((0, 0, 0.31)))
    parts += [cush, back]
    if head:
        for dx in hx:
            hr = vp.rbox(name + "_h", (0.25, 0.10, 0.17), 0.05, M[mat], levels=1)
            hr.data.transform(Matrix.Translation((x + dx, y + 0.24, z + 0.10)) @ Matrix.Rotation(-a, 4, "X") @ Matrix.Translation((0, -0.01, 0.74)))
            parts.append(hr)
            if not bench:
                for sx in (-0.05, 0.05):
                    p0 = Matrix.Translation((x + dx, y + 0.24, z + 0.10)) @ Matrix.Rotation(-a, 4, "X") @ Vector((sx, 0, 0.60))
                    p1 = Matrix.Translation((x + dx, y + 0.24, z + 0.10)) @ Matrix.Rotation(-a, 4, "X") @ Vector((sx, 0, 0.68))
                    parts.append(vp.tube(name + "_post", [p0, p1], 0.005, 5, M["chrome_int"], caps=False))
    return parts


def steering(name, M, x, y, z, tilt=24.0, R=0.185):
    parts = []
    n = 28
    pts = [(R * math.cos(math.tau * i / n), 0.0, R * math.sin(math.tau * i / n)) for i in range(n)]
    rim = geo.tube(name + "_rim", pts, radius=0.0145, sides=7, mat=M["int_plastic"], closed=True, caps=False)
    hub = vp.rbox(name + "_hub", (0.16, 0.06, 0.11), 0.03, M["int_plastic"], loc=(0, 0.012, -0.01), levels=0)
    parts += [rim, hub]
    for ang in (200, 340, 270):
        a = math.radians(ang)
        parts.append(vp.tube(name + "_sp", [(0.05 * math.cos(a), 0.008, 0.035 * math.sin(a) - 0.01), (R * math.cos(a), 0.0, R * math.sin(a))],
                             0.013, 5, M["int_plastic"], caps=False))
    col = vp.tube(name + "_col", [(0, 0.02, -0.01), (0, -0.33, -0.01)], 0.035, 8, M["int_plastic"])
    stalk = vp.tube(name + "_stalk", [(0.03, -0.07, -0.01), (0.17, -0.06, 0.01)], 0.007, 5, M["int_plastic"])
    stalk2 = vp.tube(name + "_stalk2", [(-0.03, -0.07, -0.01), (-0.16, -0.06, 0.0)], 0.007, 5, M["int_plastic"])
    parts += [col, stalk, stalk2]
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(tilt), 4, "X")
    for p in parts:
        p.data.transform(m)
    return parts


def contents(sp, M, body=None, detail=True, seed=1):
    """Everything inside the cabin shell. Returns a list of parts."""
    cab = sp.cab
    rng = random.Random(seed)
    parts = []
    hwi = cab.hwi
    fz = cab.floor_z
    # ---- dashboard: main body + top roll + instrument hood + centre stack
    dy, dz = cab.dash_y, cab.dash_z
    depth = cab.get("dash_depth", 0.46)
    dash = vp.rbox(sp.name + "_dash", (hwi * 2 - 0.02, depth, 0.30), 0.09, M["int_plastic"], loc=(0, dy - depth / 2, dz - 0.15),
                   levels=1, top_r=0.07, crown=0.01)
    parts.append(dash)
    sx = cab.get("steer_x", 0.36)
    hood = vp.rbox(sp.name + "_binn", (0.36, 0.20, 0.10), 0.045, M["int_plastic"], loc=(sx, dy - 0.10, dz + 0.02), levels=0)
    parts.append(hood)
    gauges = geo.box(sp.name + "_gauges", (0.27, 0.006, 0.075), (sx, dy - 0.005, dz + 0.012), M["gauges"], bevel=0.0, seg=1)
    gauges.data.transform(Matrix.Translation((sx, dy - 0.005, dz + 0.012)) @ Matrix.Rotation(math.radians(-18), 4, "X") @ Matrix.Translation((-sx, -(dy - 0.005), -(dz + 0.012))))
    parts.append(gauges)
    stack = vp.rbox(sp.name + "_stack", (0.26, 0.10, 0.34), 0.03, M["int_plastic"], loc=(0, dy + 0.005, dz - 0.30), levels=0)
    radio = geo.box(sp.name + "_radio", (0.19, 0.006, 0.055), (0, dy + 0.056, dz - 0.21), M["gauges"], bevel=0.0, seg=1)
    parts += [stack, radio]
    for vx in (-hwi + 0.14, hwi - 0.14, -0.10, 0.10):
        parts.append(geo.box(sp.name + "_vent", (0.10, 0.006, 0.05), (vx, dy + 0.004, dz - 0.075), M["int_dark"], bevel=0.0, seg=1))
    # glovebox line / shelf on the passenger side
    parts.append(geo.box(sp.name + "_glove", (0.40, 0.006, 0.13), (-sx, dy + 0.004, dz - 0.22), M["int_door"], bevel=0.004, seg=1))
    # ---- steering wheel + column
    parts += steering(sp.name + "_steer", M, sx, dy + 0.20, dz - 0.03, cab.get("steer_tilt", 24.0))
    # ---- tunnel, gear lever, handbrake
    sy = cab.seat_y
    tunnel = vp.rbox(sp.name + "_tunnel", (0.20, (cab.get("rear_y") or sy + 0.5) - dy, 0.16), 0.04, M["int_plastic"],
                     loc=(0, (dy + (cab.get("rear_y") or sy + 0.5)) / 2, fz + 0.07), levels=1)
    parts.append(tunnel)
    gy = cab.get("gear_y", (dy + sy) / 2 + 0.10)
    boot = vp.rbox(sp.name + "_gboot", (0.10, 0.12, 0.07), 0.03, M["int_dark"], loc=(0, gy, fz + 0.18), levels=0, taper=0.02)
    lever = vp.tube(sp.name + "_lever", [(0, gy, fz + 0.19), (0.01, gy - 0.02, fz + 0.34)], 0.007, 6, M["chrome_int"])
    knob = geo.sphere(sp.name + "_knob", 0.024, 10, 7, (0.011, gy - 0.022, fz + 0.355), M["int_dark"])
    hb = vp.tube(sp.name + "_hbrake", [(0.05, sy + 0.06, fz + 0.16), (0.05, sy - 0.16, fz + 0.24)], 0.014, 6, M["int_dark"])
    parts += [boot, lever, knob, hb]
    # ---- seats
    sz = fz + cab.get("seat_h", 0.10)
    for s in (1, -1):
        parts += seat(f"{sp.name}_seat{'L' if s > 0 else 'R'}", M, s * sx, sy, sz, w=cab.get("seat_w", 0.50),
                      recline=22 if s > 0 else 26)
    ry = cab.get("rear_y")
    if ry is not None:
        parts += seat(sp.name + "_bench", M, 0.0, ry, sz + 0.02, w=hwi * 2 - 0.12, recline=24, bench=True, hx=(-0.36, 0.36))
    sh = cab.get("shelf")
    if sh:
        parts.append(geo.box(sp.name + "_shelf", (hwi * 2 - 0.06, sh[1] - sh[0], 0.018), (0, (sh[0] + sh[1]) / 2, sh[2]), M["carpet"], bevel=0.004, seg=1))
    # ---- door furniture: armrest + pull + window crank / speaker on each front door
    for s in (1, -1):
        parts.append(vp.rbox(sp.name + "_arm", (0.05, 0.42, 0.06), 0.02, M["int_plastic"], loc=(s * (hwi - 0.012), sy - 0.12, cab.belt_z - 0.22), levels=0))
        spk = geo.cylinder(sp.name + "_spk", 0.065, 0.012, 14, (0, 0, 0), M["int_dark"])
        spk.data.transform(Matrix.Translation((s * (hwi + 0.004), dy + 0.22, fz + 0.26)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
        parts.append(spk)
    # ---- interior mirror on the windscreen
    if body is not None and cab.get("mirror", True):
        loc, nrm = body.ray((0, dy + 0.25, 3.0), (0, 0, -1))
        if loc is not None:
            my = cab.get("mirror_y", dy + 0.36)
            loc, nrm = body.ray((0, my, 3.0), (0, 0, -1))
            mz = loc.z - 0.055
            parts.append(vp.rbox(sp.name + "_imirror", (0.22, 0.03, 0.062), 0.014, M["int_plastic"], loc=(0, my + 0.03, mz - 0.03), levels=0))
            parts.append(vp.tube(sp.name + "_imstalk", [(0, my, mz + 0.02), (0, my + 0.03, mz - 0.02)], 0.008, 5, M["int_plastic"]))
            g = geo.plane(sp.name + "_imglass", 0.20, 0.05, (0, my + 0.0465, mz - 0.03), M["mirror"], plane="XZ")
            if g.data.polygons[0].normal.y < 0:
                g.data.flip_normals()
            parts.append(g)
            if cab.get("freshener", True):
                fr = geo.box(sp.name + "_fresh", (0.055, 0.002, 0.085), (0.02, my + 0.03, mz - 0.17), M["freshener"], bevel=0.0, seg=1)
                parts.append(fr)
                parts.append(vp.tube(sp.name + "_string", [(0.01, my + 0.03, mz - 0.06), (0.02, my + 0.03, mz - 0.13)], 0.0012, 3, M["int_dark"], caps=False))
    # ---- forgotten things
    for item in cab.get("items", []):
        kind = item[0]
        if kind == "sunshade":            # folded reflective shade lying on the dash top
            o = geo.box(sp.name + "_shade", (0.62, 0.24, 0.022), (item[1], dy - depth * 0.55, dz + 0.014), M["shade"], bevel=0.006, seg=1)
            o.data.transform(Matrix.Translation((item[1], dy - depth * 0.55, dz + 0.014)) @ Matrix.Rotation(math.radians(7), 4, "Z") @ Matrix.Translation((-item[1], -(dy - depth * 0.55), -(dz + 0.014))))
            parts.append(o)
        elif kind == "jacket":            # crumpled jacket on a seat
            x, y = item[1], item[2]
            o = vp.rbox(sp.name + "_jacket", (0.40, 0.36, 0.11), 0.09, M["jacket"], loc=(x, y, sz + 0.19), levels=1, crown=0.02)
            geo.displace_noise(o, strength=0.022, scale=9.0, seed=rng.randint(0, 99))
            o.data.shade_smooth()
            parts.append(o)
        elif kind == "box":
            x, y = item[1], item[2]
            o = geo.box(sp.name + "_cbox", (0.30, 0.24, 0.17), (x, y, sz + 0.235), M["cardboard"], bevel=0.004, seg=1)
            o.data.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(14), 4, "Z") @ Matrix.Translation((-x, -y, 0)))
            parts.append(o)
        elif kind == "papers":
            x, y = item[1], item[2]
            for i in range(3):
                o = geo.box(sp.name + "_paper", (0.21, 0.297, 0.003), (x + 0.02 * i, y - 0.015 * i, sz + 0.156 + 0.004 * i), M["paper"], bevel=0.0, seg=1)
                o.data.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(-20 + 17 * i), 4, "Z") @ Matrix.Translation((-x, -y, 0)))
                parts.append(o)
        elif kind == "bulkhead":          # van partition behind the seats: (y, z_top)
            y, zt = item[1], item[2]
            o = geo.box(sp.name + "_bulk", (hwi * 2 - 0.02, 0.03, zt - fz), (0, y, (zt + fz) / 2), M["int_trim"], bevel=0.004, seg=1)
            parts.append(o)
        elif kind == "stack":             # parcels piled on the load floor: (x, y, n, (w, d, h))
            x, y, n, (bw, bd, bh) = item[1], item[2], item[3], item[4]
            for i in range(n):
                k = 1.0 - 0.12 * rng.random()
                o = geo.box(sp.name + "_parcel", (bw * k, bd * k, bh), (x, y, fz + 0.02 + bh * (i + 0.5)), M["cardboard"], bevel=0.004, seg=1)
                o.data.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(rng.uniform(-14, 14)), 4, "Z") @ Matrix.Translation((-x, -y, 0)))
                parts.append(o)
        elif kind == "bottle":
            x, y = item[1], item[2]
            o = vp.lathe_x(sp.name + "_bottle", [(0.0, 0.0), (0.0, 0.031), (0.15, 0.031), (0.19, 0.013), (0.22, 0.013), (0.22, 0.0)], 10, M["bottle"])
            o.data.transform(Matrix.Translation((x, y, sz + 0.185)) @ Matrix.Rotation(math.radians(25), 4, "Z"))
            parts.append(o)
    return parts
