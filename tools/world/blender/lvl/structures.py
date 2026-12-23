"""Large / enterable structures of calle_del_sol:
  - zaguanes W1c / W1e (patio passages), vaulted arch passage E2b
  - the bar (WPb) ground floor, walk-through plaza <-> Calle del Sol
  - sniper house (E2d): two flights of stairs, first floor, roof with stair head (rooftop 1)
  - patio stair to the W1d roof terrace (rooftop 2)
  - covered market hall, metro entrance, scaffolding on the building under renovation, bell tower
Colliders: solid proxies (boxes / ramps). Render meshes are added as shootable by the runtime.
"""
import math

from . import palette as PAL
from . import props as PR
from .geo import Frame, rect_decompose
from .building import REVEAL, reveal, railing
import signs as SG

WALL = (0.95, 0.91, 0.84)
T = 0.4          # exterior wall thickness of enterable buildings
EXT_W = 0.1
OCC_DY = 0.15     # hidden shadow blockers reach this far into the floor / ceiling slabs (sniper house slab 0.25)      # overlap of closing bands into the neighbouring geometry (shadow-map tightness)


def wbox(B, mat, x0, y0, z0, x1, y1, z1, color=(1, 1, 1, 1), mode='lm', faces='fkrltb'):
    """World AABB box with selected faces: f=+Z k=-Z r=+X l=-X t=+Y b=-Y."""
    fr = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    B.box_frame(mat, fr, x0, x1, y0, y1, z0, z1, color, mode, faces=faces)


def cbox(B, x0, y0, z0, x1, y1, z1, surface='concrete', solid=True, shoot=False):
    B.collider_box((x0, y0, z0), (x1, y1, z1), surface=surface, solid=solid, shoot=shoot)


def ramp(B, x0, x1, y0, y1, z0, z1, axis='x', solid_below=True, surface='concrete'):
    """Walkable ramp collider (stairs). axis 'x': rises from (x0, y0) to (x1, y1) across z0..z1."""
    if axis == 'x':
        a, b_, c, d = (x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)
    else:
        a, b_, c, d = (x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)
    # la cara de pisar, mirando arriba: con la normal hacia abajo el cuerpo la nota igual, pero la malla de los bots (recast) la descarta
    abajo = (b_[2] - a[2]) * (c[0] - a[0]) - (b_[0] - a[0]) * (c[2] - a[2]) < 0
    tris = [[a, c, b_], [a, d, c]] if abajo else [[a, b_, c], [a, c, d]]
    if solid_below:
        lo = min(y0, y1)
        if axis == 'x':
            hx = x1 if y1 > y0 else x0
            tris += [[(x0, lo, z0), (x1, lo, z0), b_], [(x0, lo, z0), b_, a],
                     [(x0, lo, z1), (x1, lo, z1), c], [(x0, lo, z1), c, d],
                     [(hx, lo, z0), (hx, lo, z1), (hx, max(y0, y1), z1)], [(hx, lo, z0), (hx, max(y0, y1), z1), (hx, max(y0, y1), z0)]]
    B.collider_tris([[list(p) for p in t] for t in tris], surface=surface, solid=True, shoot=True)


def steps(B, mat, x0, x1, y0, y1, z0, z1, axis='x', color=(1, 1, 1, 1), solid=True, nosing=True, side=None,
          side_mat='plaster', side_color=(1, 1, 1, 1)):
    """Visual flight of steps: treads + risers only (the side faces of the flight are emitted by the caller as
    continuous polygons, so nothing z-fights). axis 'x': from x0 (at y0) to x1 (at y1), width z0..z1;
    axis 'z': from z0 (at y0) to z1 (at y1), width x0..x1. solid=False adds the underside of each step."""
    rise = abs(y1 - y0)
    n = max(1, int(round(rise / 0.19)))
    h = (y1 - y0) / n
    up = h > 0
    nc = PAL.rgba((0.92, 0.9, 0.85))
    if axis == 'x':
        run = (x1 - x0) / n
        riser = ('l' if run > 0 else 'r') if up else ('r' if run > 0 else 'l')
        for i in range(n):
            xa, xb = x0 + run * i, x0 + run * (i + 1)
            ya = y0 + h * (i + 1) if up else y0 + h * i
            lo = ya - abs(h) - (0.0 if solid else 0.12)
            faces = 't' + riser + ('' if solid else 'b')
            wbox(B, mat, min(xa, xb), lo, z0, max(xa, xb), ya, z1, color, 'vc', faces=faces)
            if nosing:
                e = min(xa, xb) if riser == 'l' else max(xa, xb)
                wbox(B, 'stone_smooth', e - 0.025, ya - 0.035, z0, e + 0.025, ya + 0.004, z1, nc, 'vc', faces='tlr')
            for sd in ((side,) if isinstance(side, str) else (side or ())):
                # step profile above the flight's sloped side face ("tooth"), so the side is closed
                zz = z0 if sd == '-z' else z1
                yb0 = y0 + h * i
                tri = [(xa, yb0, zz), (xa, y0 + h * (i + 1), zz), (xb, y0 + h * (i + 1), zz)]
                from .geo import poly_normal
                nz = poly_normal(tri)[2]
                if (nz > 0) != (sd == '+z'):
                    tri = tri[::-1]
                B.poly(side_mat, tri, side_color, 'vc')
    else:
        run = (z1 - z0) / n
        riser = ('k' if run > 0 else 'f') if up else ('f' if run > 0 else 'k')
        for i in range(n):
            za, zb = z0 + run * i, z0 + run * (i + 1)
            ya = y0 + h * (i + 1) if up else y0 + h * i
            lo = ya - abs(h) - (0.0 if solid else 0.12)
            faces = 't' + riser + ('' if solid else 'b')
            wbox(B, mat, x0, lo, min(za, zb), x1, ya, max(za, zb), color, 'vc', faces=faces)
            if nosing:
                e = min(za, zb) if riser == 'k' else max(za, zb)
                wbox(B, 'stone_smooth', x0, ya - 0.035, e - 0.025, x1, ya + 0.004, e + 0.025, nc, 'vc', faces='tfk')


def flight_side(B, mat, xa, xb, ya, yb, z, face, color, base=None, thick=0.25):
    """Side face of a flight running along x at plane z. face '+z'/'-z'. base=None: solid down to min(ya,yb)
    (triangle+rect); otherwise a sloped band of the given thickness (slab stair)."""
    lo = min(ya, yb)
    if base is None:
        pts = [(xa, lo, z), (xb, lo, z), (xb, yb, z), (xa, ya, z)]
    else:
        pts = [(xa, ya - thick, z), (xb, yb - thick, z), (xb, yb, z), (xa, ya, z)]
    from .geo import poly_normal
    nz = poly_normal(pts)[2]
    if (nz > 0) != (face == '+z'):
        pts = pts[::-1]
    pts = [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]
    if len(pts) >= 3:
        B.poly(mat, pts, color, 'lm')


def inner_shell(B, ctx, lot, y0, y1, mat='plaster', tint=WALL, tile_h=0.0, floor_ops=None, tile_mat='tile_floor',
                tile_col=(1.25, 1.25, 1.2, 1), tile_band=None):
    """Inner faces of the exterior walls of an enterable lot (offset T inwards), with the facade openings
    that intersect [y0, y1]; inner reveals of windows; party/blank sides are plain walls."""
    x0, z0, x1, z1 = lot.x0 + T, lot.z0 + T, lot.x1 - T, lot.z1 - T
    sides = {
        # inner frame: origin at the left end seen from inside, W pointing into the room
        'N': (Frame((x0, 0.0, z0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), x1 - x0),
        'S': (Frame((x1, 0.0, z1), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)), x1 - x0),
        'E': (Frame((x1, 0.0, z0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)), z1 - z0),
        'W': (Frame((x0, 0.0, z1), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)), z1 - z0),
    }
    facades = {f['side']: f for f in ctx.facades if f['lot'] == lot.id}
    col = PAL.rgba(tint)
    side_holes = {}
    for side, (fi, Wi) in sides.items():
        holes = side_holes.setdefault(side, [])
        f = facades.get(side)
        if f:
            fr, Wf = f['frame'], f['W']
            for o in f['ops']:
                if o.v1 <= y0 or o.v0 >= y1:
                    continue
                if o.kind == 'shop' and o.p.get('shutter', 0.0) >= 0.99:
                    continue
                # facade u -> inner u: facade origin is at the outside-left; inner origin at inside-left (mirrored)
                a = (Wf - o.u1) - T
                b_ = (Wf - o.u0) - T
                holes.append((a, max(o.v0, y0) - y0, b_, min(o.v1, y1) - y0))
                if o.kind in ('window', 'balcony', 'gwindow'):
                    reveal(B, fr, o, T, mat, tint, bottom=(o.kind != 'balcony'), w_out=-REVEAL)
                    if o.kind != 'balcony':   # inner sill board: 12 mm por encima del telar (en su mismo plano parpadeaban) y con vuelo
                        B.box_frame('wood', fr, o.u0, o.u1, o.v0, o.v0 + 0.012, -T, -REVEAL, (1.5, 1.35, 1.2, 1), 'vc', faces='tf')
                        B.box_frame('wood', fr, o.u0 - 0.04, o.u1 + 0.04, o.v0 - 0.024, o.v0 + 0.012, -T - 0.035, -T, (1.7, 1.5, 1.3, 1), 'vc',
                                    faces='ktbrl')
                elif o.kind in ('shop',):
                    reveal(B, fr, o, T, mat, tint, bottom=False, w_out=-0.34)
    # each wall continues EXT into the neighbouring wall's cavity (vertex-lit, never seen): the sun's shadow
    # map only sees the back faces of these single-sided shells, and walls that merely touch at a corner let a
    # line of sun through. Skipped where the neighbour has an opening close to the corner.
    EXT = 0.25
    ring = ['N', 'E', 'S', 'W']          # the right end of each side is the left end of the next one
    for side, (fi, Wi) in sides.items():
        holes = side_holes[side]
        prv = ring[(ring.index(side) - 1) % 4]
        nxt = ring[(ring.index(side) + 1) % 4]
        Wp = sides[prv][1]
        ends = []
        if not any(hb > Wp - EXT - 0.1 for (_, _, hb, _) in side_holes[prv]):
            ends.append((-EXT, 0.0))
        if not any(ha < EXT + 0.1 for (ha, _, _, _) in side_holes[nxt]):
            ends.append((Wi, Wi + EXT))
        for (ua, ub) in ends:
            B.poly(mat, [fi.p(ua, y0), fi.p(ub, y0), fi.p(ub, y1), fi.p(ua, y1)], col, 'vc', frame=fi)
        # shadow blocker shell: a copy of the whole wall, with the same openings, pushed 0.2 m into its own cavity,
        # EXT past both corners and OCC_DY into the slabs above and below. Receivers that touch the occluding
        # wall (room corners, the foot of the wall) are within the shadow bias of it, and the low sun drew 2-4 cm
        # lines there; this occluder sits 0.2 m further towards the sun. Hidden in the wall (openings cut out too).
        hs = [(ha + EXT, hv0 + OCC_DY, hb + EXT, hv1 + OCC_DY) for (ha, hv0, hb, hv1) in holes]
        for (a, b_, c, d) in rect_decompose(Wi + 2 * EXT, y1 - y0 + 2 * OCC_DY, hs):
            a, c, b_, d = a - EXT, c - EXT, y0 + b_ - OCC_DY, y0 + d - OCC_DY
            B.poly(mat, [fi.p(a, b_, -0.2), fi.p(c, b_, -0.2), fi.p(c, d, -0.2), fi.p(a, d, -0.2)], col, 'vc', frame=fi)
        for (a, b_, c, d) in rect_decompose(Wi, y1 - y0, holes):
            if tile_h > 0 and b_ < tile_h < d:
                parts = [(b_, tile_h, True), (tile_h, d, False)]
            else:
                parts = [(b_, d, d <= tile_h)]
            for (pb, pd, tiled) in parts:
                pts = [fi.p(a, y0 + pb), fi.p(c, y0 + pb), fi.p(c, y0 + pd), fi.p(a, y0 + pd)]
                if tiled and tile_band is not None and pd > tile_h - 0.15 + 1e-3:
                    # cenefa: la última hilada del alicatado, de azulejo con dibujo (material 'glazed', alfa < 0,75)
                    vb = max(pb, tile_h - 0.15)
                    if vb > pb + 1e-3:
                        B.poly(tile_mat, [fi.p(a, y0 + pb), fi.p(c, y0 + pb), fi.p(c, y0 + vb), fi.p(a, y0 + vb)], tile_col, 'lm', frame=fi)
                    B.poly(tile_mat, [fi.p(a, y0 + vb), fi.p(c, y0 + vb), fi.p(c, y0 + pd), fi.p(a, y0 + pd)], tile_band, 'lm', frame=fi)
                elif tiled:
                    B.poly(tile_mat, pts, tile_col, 'lm', frame=fi)
                else:
                    B.poly(mat, pts, col, 'lm', frame=fi)


def wall_colliders(B, lot, openings, top, surface='plaster'):
    """Exterior wall proxies of an enterable lot: 4 walls (thickness T) with walkable gaps.
    openings: [(side, t0, t1, h[, y0])] world intervals along the side (x for N/S, z for E/W), from y0 (0) up to h."""
    x0, z0, x1, z1 = lot.x0, lot.z0, lot.x1, lot.z1
    for side in 'NSEW':
        if side in 'NS':
            lo_, hi_ = x0, x1
            zz = (z0, z0 + T) if side == 'N' else (z1 - T, z1)
        else:
            lo_, hi_ = z0, z1
            xx = (x0, x0 + T) if side == 'W' else (x1 - T, x1)
        gaps = sorted([(a, b_, h, (y0 or [0.0])[0]) for (s_, a, b_, h, *y0) in openings if s_ == side])
        segs = []
        cortes = sorted({lo_, hi_, *(g[0] for g in gaps), *(g[1] for g in gaps)})
        for a, b_ in zip(cortes, cortes[1:]):       # en cada tramo, la pared entre hueco y hueco (puede haber uno por piso)
            y = 0.0
            for (_, _, h, y0) in sorted((g for g in gaps if g[0] < b_ - 1e-6 and g[1] > a + 1e-6), key=lambda g: g[3]):
                if y0 > y:
                    segs.append((a, b_, y, y0))
                y = h
            segs.append((a, b_, y, top))
        for (a, b_, ybot, ytop) in segs:
            if side in 'NS':
                cbox(B, a, ybot, zz[0], b_, ytop, zz[1], surface)
            else:
                cbox(B, xx[0], ybot, a, xx[1], ytop, b_, surface)


def viga(B, eje, q, a0, a1, y, ancho=0.18, alto=0.2):
    """Viga vista a lo largo de `eje` (de a0 a a1, centrada en q, con la cara de arriba en y): veta a lo largo, aristas de abajo matadas
    y en trozos de metro y medio, que la luz va por vértice."""
    rng = PAL.rng_for('viga', eje, round(q, 2), round(a0, 2), round(y, 2))
    h, b = ancho / 2, 0.011
    k = rng.uniform(0.85, 1.12)
    c = PAL.rgba((0.85 * k, 0.70 * k, 0.55 * k * rng.uniform(0.93, 1.05)))
    perfil = [(-h, 0.0), (-h, b - alto), (b - h, -alto), (h - b, -alto), (h, b - alto), (h, 0.0)]
    n = max(1, round((a1 - a0) / 1.5))
    du, dv, s = rng.uniform(0, 2), rng.uniform(0, 2), 0.0
    P = (lambda a, o, v: (a, y + v, q + o)) if eje == 'x' else (lambda a, o, v: (q + o, y + v, a))
    for (o0, v0), (o1, v1) in zip(perfil, perfil[1:]):
        L = math.hypot(o1 - o0, v1 - v0)
        for i in range(n):
            a, e = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            pts = [P(a, o0, v0), P(e, o0, v0), P(e, o1, v1), P(a, o1, v1)]
            uvs = [(du + s, dv + a), (du + s, dv + e), (du + s + L, dv + e), (du + s + L, dv + a)]
            if eje == 'z':
                pts, uvs = pts[::-1], uvs[::-1]
            B.quad_uv('wood', pts, uvs, c, 'vc')
        s += L


def ceiling(B, x0, z0, x1, z1, y, beams=True, color=WALL, beam_axis='x', holes=(), ext=0.0):
    hs = [(hx0 - x0, hz0 - z0, hx1 - x0, hz1 - z0) for (hx0, hz0, hx1, hz1) in holes]
    for (a, b_, c, d) in rect_decompose(x1 - x0, z1 - z0, hs):
        B.poly('plaster', [(x0 + a, y, z0 + b_), (x0 + c, y, z0 + b_), (x0 + c, y, z0 + d), (x0 + a, y, z0 + d)],
               PAL.rgba(color), 'lm')
    if ext > 0:   # hidden rim inside the wall cavities (vertex-lit): no sun line along the wall tops
        for (a, b_, c, d) in ((x0 - ext, z0 - ext, x1 + ext, z0), (x0 - ext, z1, x1 + ext, z1 + ext),
                              (x0 - ext, z0, x0, z1), (x1, z0, x1 + ext, z1)):
            B.poly('plaster', [(a, y, b_), (c, y, b_), (c, y, d), (a, y, d)], PAL.rgba(color), 'vc')
        # hidden shadow blocker inside the slab, OCC_DY above the ceiling (same openings, out to the rim): the top
        # few cm of the walls and of the beams touch the ceiling, which is within the shadow bias of them
        hs2 = [(hx0 - x0 + ext, hz0 - z0 + ext, hx1 - x0 + ext, hz1 - z0 + ext) for (hx0, hz0, hx1, hz1) in holes]
        yb = y + OCC_DY
        for (a, b_, c, d) in rect_decompose(x1 - x0 + 2 * ext, z1 - z0 + 2 * ext, hs2):
            a, b_, c, d = x0 - ext + a, z0 - ext + b_, x0 - ext + c, z0 - ext + d
            B.poly('plaster', [(a, yb, b_), (c, yb, b_), (c, yb, d), (a, yb, d)], PAL.rgba(color), 'vc')
    if beams:
        if beam_axis == 'x':
            z = z0 + 0.6
            while z < z1 - 0.3:
                if not any(hz0 - 0.1 < z < hz1 + 0.1 for (_, hz0, _, hz1) in holes):
                    viga(B, 'x', z, x0, x1, y)
                z += 1.1
        else:
            x = x0 + 0.6
            while x < x1 - 0.3:
                viga(B, 'z', x, z0, z1, y)
                x += 1.1


# ------------------------------------------------------------------------------------------ passages
def zaguan(B, ctx, lot, z0p, z1p, h=3.0):
    """Covered passage along x through lot (zaguan) at z0p..z1p."""
    x0, x1 = lot.x0, lot.x1
    wc = PAL.rgba((0.93, 0.88, 0.8))
    # paredes: zócalo de azulejo o pintura y revoco arriba; en la del norte, el hueco de la puerta de la escalera (la hoja, los
    # buzones, el farol y lo demás, en int_mercado.py)
    from .int_mercado import HOJA, PORTAL
    por = PORTAL[lot.id]
    (zm, zc, zh), (pu, pa), L = por['zocalo'], por['puerta'], x1 - x0
    m = 0.24                          # las jambas de la fachada (building.py) ya cubren esos 24 cm en cada boca, en el mismo plano
    for (fr, hueco) in ((Frame((x0, 0.0, z0p), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), True),
                        (Frame((x1, 0.0, z1p), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)), False)):
        for (y0, y1, mat, col) in ((0.0, zh, zm, zc), (zh, h, 'plaster', wc)):
            huecos = [(pu - pa / 2 - m, 0.0, pu + pa / 2 - m, min(HOJA, y1) - y0)] if hueco else []
            for (a, b, c, d) in rect_decompose(L - 2 * m, y1 - y0, huecos):
                B.poly(mat, [fr.p(m + a, y0 + b, 0), fr.p(m + c, y0 + b, 0), fr.p(m + c, y0 + d, 0), fr.p(m + a, y0 + d, 0)], col, 'lm', frame=fr)
        if hueco:
            a, b, e = pu - pa / 2, pu + pa / 2, -0.22
            for q in ([(a, 0, 0), (a, 0, e), (a, HOJA, e), (a, HOJA, 0)], [(b, 0, 0), (b, 0, e), (b, HOJA, e), (b, HOJA, 0)][::-1], [(a, HOJA, 0), (b, HOJA, 0), (b, HOJA, e), (a, HOJA, e)][::-1]):
                B.poly('plaster', [fr.p(*p) for p in q], wc, 'vc', frame=fr)
    ceiling(B, x0, z0p, x1, z1p, h, beams=True, color=(0.9, 0.86, 0.78), beam_axis='z')
    # colliders: lot volume minus the tunnel
    top = ctx.tops[lot.id]
    cbox(B, x0, 0.0, lot.z0, x1, top, z0p)
    cbox(B, x0, 0.0, z1p, x1, top, lot.z1)
    cbox(B, x0, h, z0p, x1, top, z1p)
    ctx.lights.append(dict(p=[x0 + por['luz'][0], por['luz'][1], z0p + por['luz'][2]], color=[1.0, 0.72, 0.42], intensity=por['luz'][3], distance=7.0))


def _face(B, q, want, col, mat='stone_smooth', mode='vc'):
    """Quad oriented so that its normal points along `want`."""
    from .geo import poly_normal
    nn = poly_normal(q)
    if nn[0] * want[0] + nn[1] * want[1] + nn[2] * want[2] < 0:
        q = q[::-1]
    B.poly(mat, q, col, mode)


def arch_passage(B, ctx, lot, z0p, z1p, h=3.8):
    """Vaulted passage along x (E2b): barrel vault of radius (z1p - z0p)/2 springing at h - r."""
    x0, x1 = lot.x0, lot.x1
    r = (z1p - z0p) / 2
    zc = (z0p + z1p) / 2
    spring = h - r
    stone = PAL.rgba((0.95, 0.92, 0.85))
    wc = PAL.rgba((0.9, 0.85, 0.76))
    # side walls (stone base + plaster) up to the springing line
    for (z, faces) in ((z0p, 'f'), (z1p, 'k')):
        wbox(B, 'stone', x0, 0.0, z - 0.001 if faces == 'f' else z, x1, 1.0, z if faces == 'f' else z + 0.001, stone, 'lm', faces=faces)
        wbox(B, 'plaster', x0, 1.0, z - 0.001 if faces == 'f' else z, x1, spring, z if faces == 'f' else z + 0.001, wc, 'lm', faces=faces)
    # vault: smooth barrel (NV facets, per-corner cylinder normals) in ONE lightmap island unrolled by its UV0
    # (u = x along the passage, v = arc length, metres), so neither shading nor baked light breaks at the facets
    NV_STONES, SUB = 13, 4                  # voussoirs on each facade (odd: keystone at the crown) x facets per stone
    n = NV_STONES * SUB
    isl = B.new_island()
    cpt = ((x0 + x1) / 2, 0.0, zc)          # whole vault in one bucket cell = one object = one island

    def arc(a, rr=r):
        return (zc - math.cos(a) * rr, spring + math.sin(a) * rr)

    def inward(a):
        return (0.0, -math.sin(a), math.cos(a))
    for i in range(n):
        a0 = math.pi * i / n
        a1 = math.pi * (i + 1) / n
        p0, p1 = arc(a0), arc(a1)
        # intrados: counter-clockwise seen from the passage axis (faces down / inwards)
        B.quad_uv('plaster', [(x1, p1[1], p1[0]), (x0, p1[1], p1[0]), (x0, p0[1], p0[0]), (x1, p0[1], p0[0])],
                  [(x1, a1 * r), (x0, a1 * r), (x0, a0 * r), (x1, a0 * r)], wc, 'lm', cellpt=cpt, smooth=True,
                  normals=[inward(a1), inward(a1), inward(a0), inward(a0)], island=isl)
    for (x, sgn) in ((x0, -1), (x1, 1)):
        # arch ring on the facade: NV_STONES wedge stones (each SUB facets on its curved edges), keystone a bit
        # longer and prouder; tones vary a little per stone (no strong alternation)
        drng = PAL.rng_for('arch_ring', lot.id, str(sgn))
        for k in range(NV_STONES):
            key = k == NV_STONES // 2
            ro = r + (0.56 if key else 0.45)
            out = sgn * (0.055 if key else 0.04)
            t = drng.uniform(0.9, 0.96)
            col = PAL.rgba((t, t * 0.97, t * 0.9))
            for j in range(SUB):
                a0 = math.pi * (k * SUB + j) / n
                a1 = math.pi * (k * SUB + j + 1) / n
                q = []
                for (a, rr) in ((a0, r), (a1, r), (a1, ro), (a0, ro)):
                    q.append((x + out, spring + math.sin(a) * rr, zc - math.cos(a) * rr))
                if sgn > 0:   # ring faces outwards (−X on the west facade, +X on the east one)
                    q = q[::-1]
                B.poly('stone_smooth', q, col, 'vc')
                # edges of the proud ring: soffit strip at r (seen from below) and extrados strip at ro
                for (rr, sg) in ((r, 1.0), (ro, -1.0)):
                    pa, pb = arc(a0, rr), arc(a1, rr)
                    am = (a0 + a1) / 2
                    _face(B, [(x, pa[1], pa[0]), (x + out, pa[1], pa[0]), (x + out, pb[1], pb[0]), (x, pb[1], pb[0])],
                          tuple(sg * c for c in inward(am)), col)
            # radial sides: the keystone stands out from its neighbours; the first / last stones close at the springing
            for (a, sg) in ((math.pi * k / NV_STONES, -1.0), (math.pi * (k + 1) / NV_STONES, 1.0)):
                if not (key or (k == 0 and sg < 0) or (k == NV_STONES - 1 and sg > 0)):
                    continue
                pa, pb = arc(a, r), arc(a, ro)
                _face(B, [(x, pa[1], pa[0]), (x + out, pa[1], pa[0]), (x + out, pb[1], pb[0]), (x, pb[1], pb[0])],
                      (0.0, sg * math.cos(a), sg * math.sin(a)), col)
        # facade infill between the rectangular hole (u0..u1, 0..h) and the arch: spandrels
        for (zs, zcorner) in ((z0p, z0p), (z1p, z1p)):
            pts = []
            m = n // 2                      # same angles as the vault facets: no slivers where they meet
            for k in range(m + 1):
                a = (math.pi / 2) * k / m
                if zs == z0p:
                    pts.append((zc - math.cos(a) * r, spring + math.sin(a) * r))
                else:
                    pts.append((zc + math.cos(a) * r, spring + math.sin(a) * r))
            poly = [(zcorner, h)] + pts[::-1] if zs == z0p else [(zcorner, h)] + pts
            q = [(x, y, z) for (z, y) in poly]
            from .geo import poly_normal
            nrm = poly_normal(q)
            if (nrm[0] > 0) != (sgn > 0):
                q = q[::-1]
            B.poly(ctx.lot_mat.get(lot.id, 'plaster'), q, PAL.rgba(lot.st['tint']), 'lm')
    ctx.lights.append(dict(p=[(x0 + x1) / 2, 3.0, zc], color=[1.0, 0.72, 0.42], intensity=8.0, distance=9.0))
    PR.wall_lamp(B, ((x0 + x1) / 2, 2.9, z0p), 0.0, PAL.rng_for('al', lot.id), lit=True)
    top = ctx.tops[lot.id]
    cbox(B, x0, 0.0, lot.z0, x1, top, z0p)
    cbox(B, x0, 0.0, z1p, x1, top, lot.z1)
    cbox(B, x0, spring + r * 0.7, z0p, x1, top, z1p)


# ------------------------------------------------------------------------------------------ the bar
def bottle(B, p, h, color, rng):
    """Wine / liquor bottle: body, shoulder, neck and a capsule (lathe pieces)."""
    x, y, z = p
    kind = rng.random()
    r = 0.036 if kind < 0.6 else 0.042
    hb = h * (0.62 if kind < 0.6 else 0.55)
    # vidrio brillante ('flat': COLOR_0.rgb = color, COLOR_0.a = rugosidad 0,15); etiqueta y cápsula, mates
    B.cylinder('flat', (x, y, z), r, hb, seg=8, color=color, mode='vc', caps=(False, False))
    hs = h * (0.12 if kind < 0.6 else 0.2)
    B.cylinder('flat', (x, y + hb, z), r, hs, seg=8, color=color, mode='vc', caps=(False, False), radius_top=0.013)
    hn = h - hb - hs
    cap = PAL.rgba(rng.choice([(0.6, 0.1, 0.08), (0.75, 0.62, 0.3), (0.08, 0.08, 0.08), (0.85, 0.85, 0.8)]), 0.3)
    B.cylinder('flat', (x, y + hb + hs, z), 0.013, hn * 0.6, seg=6, color=color, mode='vc', caps=(False, False))
    B.cylinder('paint', (x, y + hb + hs + hn * 0.6, z), 0.0145, hn * 0.4, seg=6, color=cap, mode='vc', caps=(False, True))
    # label
    lc = PAL.rgba(rng.choice([(0.92, 0.88, 0.75), (0.95, 0.95, 0.92), (0.8, 0.7, 0.45), (0.2, 0.2, 0.25)]), 0.8)
    B.cylinder('paint', (x, y + hb * 0.25, z), r + 0.002, hb * 0.45, seg=8, color=lc, mode='vc', caps=(False, False))


# botellero: marcas inventadas (tipo de botella, vidrio, etiqueta, cápsula); perfiles de torno (radio, altura) en m
BOTTLE_PROFILES = {
    'bord': (8, [(0.037, 0.0), (0.037, 0.19), (0.032, 0.208), (0.0175, 0.225), (0.0145, 0.24), (0.0145, 0.285)]),
    'borg': (8, [(0.040, 0.0), (0.040, 0.14), (0.036, 0.18), (0.024, 0.212), (0.0155, 0.238), (0.0155, 0.285)]),
    'tall': (8, [(0.036, 0.0), (0.036, 0.24), (0.023, 0.262), (0.014, 0.274), (0.014, 0.305)]),
    'flask': (8, [(0.045, 0.0), (0.047, 0.03), (0.047, 0.14), (0.04, 0.17), (0.02, 0.19), (0.016, 0.232)]),
    'squat': (8, [(0.042, 0.0), (0.042, 0.13), (0.031, 0.158), (0.017, 0.174), (0.017, 0.205)]),
    'square': (4, [(0.059, 0.0), (0.059, 0.17), (0.028, 0.2), (0.0, 0.2)]),
    'hex': (6, [(0.046, 0.0), (0.046, 0.2), (0.03, 0.222), (0.0, 0.222)]),
}
GLASS = {
    # color del licor visto a través del vidrio (oscuro: detrás está la madera del botellero); el vidrio vacío, en bar_bottle
    'wine_green': (0.025, 0.065, 0.022), 'wine_dark': (0.022, 0.022, 0.016), 'amber': (0.12, 0.045, 0.012),
    'whisky': (0.26, 0.11, 0.02), 'gin': (0.19, 0.24, 0.23), 'red': (0.20, 0.018, 0.024), 'blue': (0.03, 0.07, 0.20),
    'anis': (0.22, 0.26, 0.25), 'herbs': (0.08, 0.16, 0.025), 'cream': (0.50, 0.42, 0.28), 'brandy': (0.17, 0.06, 0.013),
}
LABEL_C = [(0.93, 0.89, 0.76), (0.95, 0.95, 0.92), (0.11, 0.11, 0.13), (0.55, 0.1, 0.08), (0.85, 0.7, 0.32),
           (0.14, 0.24, 0.45), (0.2, 0.32, 0.18), (0.78, 0.76, 0.7)]
CAP_C = [(0.6, 0.1, 0.08), (0.75, 0.62, 0.3), (0.06, 0.06, 0.06), (0.85, 0.85, 0.8), (0.12, 0.2, 0.4), (0.45, 0.07, 0.15)]
BRAND_KINDS = [('bord', ('wine_green', 'wine_dark', 'wine_dark')), ('borg', ('wine_green', 'amber')),
               ('tall', ('gin', 'whisky', 'blue', 'herbs', 'cream')), ('flask', ('brandy', 'whisky', 'amber')),
               ('squat', ('red', 'herbs', 'amber', 'cream')), ('square', ('whisky', 'whisky', 'gin')),
               ('hex', ('anis', 'gin'))]


def lathe(B, mat, c, prof, seg, yaw, color, smooth=True, mode='vc'):
    """Pieza de torno: anillos (radio, altura) desde c, girada `yaw`; tapa arriba si el último radio no es 0."""
    x, y, z = c
    rings = []
    for (r, h) in prof:
        ring = []
        for i in range(seg):
            a = yaw + 2 * math.pi * i / seg
            ring.append((x - r * math.sin(a), y + h, z - r * math.cos(a)))
        rings.append(ring)
    pts = [p for ring in rings for p in ring]
    polys, uvs = [], []
    for k in range(len(prof) - 1):
        for i in range(seg):
            j = (i + 1) % seg
            polys.append((k * seg + i, k * seg + j, (k + 1) * seg + j, (k + 1) * seg + i))
            uvs.append([(i * 0.03, prof[k][1]), (j * 0.03, prof[k][1]), (j * 0.03, prof[k + 1][1]), (i * 0.03, prof[k + 1][1])])
    b = B._bucket_for(mat, mode, [c, (x, y + prof[-1][1], z)])
    b.add_shared(pts, polys, uvs, color, smooth)
    B.tri_count += len(polys) * 2
    if prof[-1][0] > 0:
        B.poly(mat, rings[-1], color, mode, cellpt=c)


def label_band(B, c, r, seg, body_yaw, ac, hw, y0, y1, color, n=3):
    """Etiqueta: banda de 'paint' centrada en el ángulo absoluto `ac` (π = hacia +z), semiancho `hw` en radianes.
    Si la botella es de caras (seg ≤ 6, girada `body_yaw`), la etiqueta va plana sobre la cara más cercana."""
    x, y, z = c

    def at(a, rr):
        return (x - rr * math.sin(a), z - rr * math.cos(a))
    if seg <= 6:
        fa = 2 * math.pi / seg
        k = round((ac - body_yaw) / fa - 0.5)
        va, vb = body_yaw + k * fa, body_yaw + (k + 1) * fa
        pa, pb = at(va, r), at(vb, r)
        nm = (-math.sin((va + vb) / 2) * 0.002, -math.cos((va + vb) / 2) * 0.002)
        t0, t1 = 0.5 - 0.4 * min(1.0, hw), 0.5 + 0.4 * min(1.0, hw)
        qa = (pa[0] + (pb[0] - pa[0]) * t0 + nm[0], pa[1] + (pb[1] - pa[1]) * t0 + nm[1])
        qb = (pa[0] + (pb[0] - pa[0]) * t1 + nm[0], pa[1] + (pb[1] - pa[1]) * t1 + nm[1])
        B.quad_uv('paint', [(qa[0], y + y0, qa[1]), (qb[0], y + y0, qb[1]), (qb[0], y + y1, qb[1]), (qa[0], y + y1, qa[1])],
                  [(0, y0), (0.05, y0), (0.05, y1), (0, y1)], color, 'vc')
        return
    a0, a1 = ac - hw, ac + hw
    for i in range(n):
        aa = a0 + (a1 - a0) * i / n
        ab = a0 + (a1 - a0) * (i + 1) / n
        pa, pb = at(aa, r), at(ab, r)
        na, nb = (-math.sin(aa), 0.0, -math.cos(aa)), (-math.sin(ab), 0.0, -math.cos(ab))
        B.quad_uv('paint', [(pa[0], y + y0, pa[1]), (pb[0], y + y0, pb[1]), (pb[0], y + y1, pb[1]), (pa[0], y + y1, pa[1])],
                  [(i * 0.02, y0), ((i + 1) * 0.02, y0), ((i + 1) * 0.02, y1), (i * 0.02, y1)], color, 'vc',
                  smooth=True, normals=[na, nb, nb, na])


# vidrio vacío (por encima del licor) y dibujos de etiqueta: trozos del atlas «estancias» o portadas de revista (número)
VIDRIO_VACIO = (0.17, 0.21, 0.19)
ETIQUETAS = [('garrafa', 0.02, 0.05, 0.98, 0.95), ('saco_harina', 0.06, 0.38, 0.94, 0.9), ('cartel_flamenco', 0.0, 0.77, 1.0, 1.0), ('cartel_verbena', 0.0, 0.83, 1.0, 1.0),
             ('cuadro_toros', 0.05, 0.77, 0.95, 0.99), ('cuadro_toros', 0.05, 0.08, 0.95, 0.33), ('loteria', 0.02, 0.52, 0.49, 0.97), ('loteria', 0.51, 0.52, 0.98, 0.97),
             ('loteria', 0.02, 0.04, 0.49, 0.49), ('loteria', 0.51, 0.04, 0.98, 0.49), ('revista', 3), ('revista', 9), ('revista', 10), ('revista', 11), ('revista', 12), ('revista', 16)]


def etiqueta(B, c, r, seg, yaw0, ac, ancho, y0, y1, cel, tinte=(1, 1, 1), rug=0.6):
    """Etiqueta impresa pegada al cuerpo: una sola tira con los mismos lados que la botella (sin rendijas), centrada cerca de `ac`."""
    from . import int_comun as IC
    x, y, z = c
    fa = 2 * math.pi / seg
    n = max(1, round(ancho / (r * fa)))
    k0 = round((ac - yaw0) / fa - n / 2)
    if cel[0] == 'revista':
        u0, v0, u1, v1 = IC.AI.uv_portada(cel[1])
        v0 += (v1 - v0) * 0.22
    else:
        u0, v0, u1, v1 = IC.AI.uv(*cel)
    plana = seg <= 6                                                       # de caras: la etiqueta no llega a las aristas
    P = [[(x - r * math.sin(a), y + h, z - r * math.cos(a)) for h in (y0, y1)] for a in (yaw0 + (k0 + i) * fa for i in range(n + 1))]
    if plana:
        A, D = P[0], P[-1]
        P = [[tuple(A[j][q] + (D[j][q] - A[j][q]) * t for q in range(3)) for j in (0, 1)] for t in (0.14, 0.86)]
        n = 1
    b = B._bucket_for('estancias', 'vc', [c])
    b.add_shared([p for f in P for p in f], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)],
                 [[(u0 + (u1 - u0) * i / n, v0), (u0 + (u1 - u0) * (i + 1) / n, v0), (u0 + (u1 - u0) * (i + 1) / n, v1), (u0 + (u1 - u0) * i / n, v1)] for i in range(n)],
                 (*tinte, rug), not plana)
    B.tri_count += 2 * n


def make_brand(rng):
    kind, glasses = rng.choice(BRAND_KINDS)
    lc = rng.choice(LABEL_C)
    dark = sum(lc) < 1.2
    sc = rng.choice([(0.85, 0.7, 0.32), (0.93, 0.9, 0.8)]) if dark else rng.choice([(0.12, 0.1, 0.1), (0.55, 0.1, 0.08), (0.14, 0.24, 0.45), (0.7, 0.55, 0.2)])
    d = dict(kind=kind, glass=GLASS[rng.choice(glasses)], label=lc, stripe=sc, cap=rng.choice(CAP_C),
             hs=rng.uniform(0.93, 1.07), lw=rng.uniform(0.7, 1.15), ly=rng.uniform(0.2, 0.32), lh=rng.uniform(0.3, 0.45),
             collar=rng.random() < 0.35, stripe_y=rng.uniform(0.3, 0.7))
    r = PAL.rng_for('marca', kind, d['hs'])                                # lo nuevo, con su semilla: no mueve lo demás
    d['cel'] = r.choice(ETIQUETAS)
    d['tinte'] = r.choice([(1.0, 0.98, 0.92), (1.0, 0.93, 0.78), (0.92, 0.98, 1.0), (1.0, 0.9, 0.86)])
    return d


def bar_bottle(B, c, brand, yaw, rng, seg=10):
    """Botella del botellero según su marca. El material es opaco, así que el vidrio se finge con el color de cada vértice: licor oscuro hasta
    su nivel, vidrio vacío más claro encima y los costados más oscuros que el centro. Etiqueta con letra, cápsula y, a veces, collarín."""
    s0, prof = BOTTLE_PROFILES[brand['kind']]
    seg = s0 if s0 <= 6 else seg
    hs = brand['hs'] * rng.uniform(0.985, 1.015)
    prof = [(r, h * hs) for (r, h) in prof]
    r2 = PAL.rng_for('licor', round(c[0], 3), round(c[1], 3), round(c[2], 3))
    vino = brand['kind'] in ('bord', 'borg')
    by = yaw + {4: math.pi / 4, 6: math.pi / 6}.get(s0, 0.0)               # una cara de frente si es de caras
    rb = max(r for (r, _h) in prof)
    hb = max(h for (r, h) in prof if r >= rb * 0.98)
    x, y, z = c
    top = prof[-1][1]
    if s0 <= 6:                                                           # cuadrada o de caras: cuello redondo aparte
        prof = [p for p in prof if p[0] > 0]
    nivel = top * 0.86 if vino else hb * r2.choice([0.95, 0.9, 0.8, 0.62, 0.45, 0.35])
    lic, vac = brand['glass'], tuple(0.45 * a + 0.55 * b for a, b in zip(brand['glass'], VIDRIO_VACIO))
    if vino:
        vac = tuple(min(0.3, v * 1.9) for v in lic)
    anillos = []                                                         # (radio, altura, color): el nivel parte el perfil en dos
    for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
        anillos.append((r0, h0, lic if h0 <= nivel else vac))
        if h0 < nivel < h1:
            rn = r0 + (r1 - r0) * (nivel - h0) / (h1 - h0)
            anillos += [(rn, nivel, tuple(v * 0.7 for v in lic)), (rn, nivel + 0.0006, tuple(v * 1.25 for v in vac))]
    anillos.append((*prof[-1], lic if prof[-1][1] <= nivel else vac))
    anillos[0] = (*anillos[0][:2], tuple(v * 0.45 for v in lic))
    P, col, desv = [], [], r2.uniform(-0.5, 0.5)
    for (r, h, k) in anillos:
        for i in range(seg):
            a = by + 2 * math.pi * i / seg
            luz = 0.62 + 0.62 * max(0.0, math.cos(a - yaw - math.pi - desv)) ** 2 + 0.25 * max(0.0, math.cos(a - yaw - math.pi + 1.1)) ** 6
            P.append((x - r * math.sin(a), y + h, z - r * math.cos(a)))
            col.append((*(min(1.0, v * luz) for v in k), 0.07))
    pol = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for j in range(len(anillos) - 1) for i in range(seg)]
    b = B._bucket_for('flat', 'vc', [c])
    n0 = len(b.col)
    b.add_shared(P, pol, [[(0, 0)] * 4] * len(pol), (1, 1, 1, 1), seg > 6)
    b.col[n0:] = [v for p in pol for i in p for v in col[i]]
    B.tri_count += 2 * len(pol)
    if s0 <= 6:
        gl = PAL.rgba(vac, 0.07)
        B.cylinder('flat', (x, y + top - 0.004, z), 0.017, 0.054 * hs, seg=8, color=gl, mode='vc', caps=(False, False))
        top += 0.05 * hs
    capc = PAL.rgba(brand['cap'], 0.35)
    ch = 0.045 * hs if vino else 0.022
    rn = prof[-1][0] if s0 > 6 else 0.017
    B.cylinder('paint', (x, y + top - (ch if vino else 0.0), z), rn + 0.0012, ch, seg=8, color=capc, mode='vc', caps=(False, True))
    # etiqueta impresa, con el papel de la marca; ancho y altura propios
    l0 = hb * brand['ly']
    l1 = l0 + hb * brand['lh'] * 1.12
    rc = rb + (0.0009 if s0 > 6 else 0.002)
    etiqueta(B, c, rc, seg, by, yaw + math.pi, 0.078 * brand['lw'], l0, l1, brand['cel'], brand['tinte'])
    if brand['collar'] and s0 > 6:
        k = max(i for i, (r, h) in enumerate(prof) if r >= rb * 0.98)
        y0 = prof[min(k + 2, len(prof) - 1)][1] + 0.004
        rn2 = prof[min(k + 2, len(prof) - 1)][0]
        label_band(B, c, rn2 + 0.0015, 8, by, yaw + math.pi, 1.3, y0, y0 + 0.022, PAL.rgba(brand['label'], 0.85), n=3)


def back_bar_bottles(B, xa, xb, y, zw, rng):
    """Una balda del botellero: grupos de una a cuatro botellas de la misma marca, marcas variadas, huecos,
    alguna botella detrás, cada una girada un poco (las etiquetas no miran todas al frente) y con su altura."""
    brands = [make_brand(rng) for _ in range(9)]
    x = xa
    while True:
        br = rng.choice(brands)
        n = rng.choice([1, 1, 2, 2, 3, 4]) if br['kind'] in ('bord', 'borg') else rng.choice([1, 1, 1, 2, 2, 3])
        r = BOTTLE_PROFILES[br['kind']][1][1][0]
        r = r * {'square': 0.72, 'hex': 0.88}.get(br['kind'], 1.0)
        if x + 2 * r * n > xb:
            break
        for i in range(n):
            x += r
            yaw = rng.gauss(0.0, 0.22) + (rng.choice([-1.0, 1.0]) * rng.uniform(0.6, 1.4) if rng.random() < 0.1 else 0.0)
            bar_bottle(B, (x, y, zw + 0.15 + rng.uniform(-0.015, 0.015)), br, yaw, rng)
            if rng.random() < 0.18:                                       # otra detrás, de otra marca
                bb = rng.choice(brands)
                bar_bottle(B, (x + rng.uniform(-0.03, 0.03), y, zw + 0.065), bb, rng.uniform(-0.6, 0.6), rng, seg=7)
            x += r + rng.uniform(0.004, 0.02)
        x += rng.uniform(0.015, 0.05)
        if rng.random() < 0.12:
            x += rng.uniform(0.1, 0.32)                                   # hueco


def bar(B, ctx, lot):
    """Cervecería La Parra: paredes, techo, tabique de la trastienda, rótulo, luces y colisores. El mobiliario, en int_bar.py."""
    from . import int_bar as IB
    x0, z0, x1, z1 = lot.x0 + T, lot.z0 + T, lot.x1 - T, lot.z1 - T
    hc = 3.9
    marca = IB.marcar(B)
    # alicatado de bar: azulejo esmaltado blanco roto de 15 cm hasta 1,2 m, con la última hilada en verde botella (el dibujo, solo en la barra)
    azulejo, cenefa = (0.86, 0.85, 0.8, 1.0), (0.045, 0.17, 0.115, 1.0)
    inner_shell(B, ctx, lot, 0.0, hc, tile_h=1.2, tint=(0.98, 0.93, 0.82), tile_mat='glazed', tile_col=azulejo, tile_band=cenefa)
    ceiling(B, x0, z0, x1, z1, hc, beams=True, color=(0.95, 0.9, 0.8), beam_axis='x', ext=0.25)
    # tabique de la trastienda en x = -31,5 con el paso en z 0,6..2,8; alicatado por las dos caras
    px = -31.5
    yeso = PAL.rgba((0.95, 0.9, 0.8))
    for (za, zb) in ((z0, 0.6), (2.8, z1)):
        wbox(B, 'plaster', px - 0.12, 1.2, za, px + 0.12, hc, zb, yeso, 'lm', faces='rl')
        wbox(B, 'plaster', px - 0.12, 0.0, za, px + 0.12, hc, zb, yeso, 'lm', faces='fk')
        wbox(B, 'glazed', px - 0.12, 0.0, za, px + 0.12, 1.05, zb, azulejo, 'lm', faces='rl')
        wbox(B, 'glazed', px - 0.12, 1.05, za, px + 0.12, 1.2, zb, cenefa, 'lm', faces='rl')
        cbox(B, px - 0.12, 0.0, za, px + 0.12, hc, zb, 'plaster', shoot=False)
    wbox(B, 'plaster', px - 0.12, 2.4, 0.6, px + 0.12, hc, 2.8, yeso, 'lm', faces='rlb')
    IB.envejecer(B, marca)
    # rótulo sobre los huecos de la plaza
    uvr = SG.rect_uv(SG.fascia_rect(3))
    P = lambda z, y: (lot.x1 + 0.09, y, z)
    B.quad_uv('signs', [P(6.6, 3.28), P(-2.6, 3.28), P(-2.6, 3.84), P(6.6, 3.84)],
              [(uvr[0], uvr[1]), (uvr[2], uvr[1]), (uvr[2], uvr[3]), (uvr[0], uvr[3])], (1, 1, 1, 1), 'vc')
    # luces: tulipas de la barra, lámpara del comedor (los aparatos están en int_bar.py) y fluorescente de la trastienda
    for (p, c, i) in (((-25.4, 2.42, -1.15), (1.0, 0.8, 0.56), 7.5), ((-24.9, 2.58, 4.15), (1.0, 0.8, 0.56), 9.0), ((-34.0, 3.35, 1.9), (0.82, 0.92, 1.0), 8.0)):
        ctx.lights.append(dict(p=list(p), color=list(c), intensity=i, distance=11.0))
    # colisores: muros con sus huecos (E, puertas de la plaza; W, la de atrás) y forjado
    eops = [('E', 8.0 - 10.8, 8.0 - 7.9, 3.2), ('E', 8.0 - 7.45, 8.0 - 4.55, 3.2), ('E', 8.0 - 4.1, 8.0 - 1.2, 3.2), ('W', 1.0, 2.4, 2.75)]
    wall_colliders(B, lot, eops, hc)
    cbox(B, lot.x0, hc, lot.z0, lot.x1, ctx.tops[lot.id], lot.z1, 'plaster')


# ------------------------------------------------------------------------------------------ sniper house
def sniper_house(B, ctx, lot):
    """E2d: x 14..28, z 2..15. Ground floor 4.2, first floor 3.15, flat roof at 7.35 + parapet 1.1."""
    x0, z0, x1, z1 = lot.x0 + T, lot.z0 + T, lot.x1 - T, lot.z1 - T
    H1, H2 = lot.h_ground, lot.h_ground + lot.h_floor          # 4.2, 7.35
    slab = 0.25
    rng = PAL.rng_for('sniper')
    wall = (0.97, 0.94, 0.86)
    # strips: flight 1 z 13.0..14.6 (x 16.5 -> 23.5 up to 4.2), flight 2 z 11.3..12.9 (x 23.5 -> 17.7 up to 7.35)
    f1 = (16.5, 23.5, 13.0, z1)
    f2 = (17.7, 23.5, 11.3, 12.9)
    well1 = (17.7, 12.9, 23.5, z1)      # first floor opening over flight 1 (flight 2 sits on the slab)
    from . import int_casa as CASA        # acabados por cuarto, tabiques, suelos, techo de rollizos y peldaños
    CASA.envolvente(B, ctx, lot)
    CASA.suelos_techos(B)
    CASA.tabiques(B)
    # ground floor ceiling (= underside of the first floor slab), first floor floor
    ceiling(B, x0, z0, x1, z1, H1 - slab, beams=True, color=(0.93, 0.9, 0.82), holes=[well1], ext=0.25)
    hs = [(well1[0] - x0, well1[1] - z0, well1[2] - x0, well1[3] - z0)]
    for (a, b_, c, d) in rect_decompose(x1 - x0, z1 - z0, hs):
        cbox(B, x0 + a, H1 - slab, z0 + b_, x0 + c, H1, z0 + d, 'tile', shoot=True)
    # first floor ceiling (underside of the roof slab) with the roof stair opening
    rh = lot.extra['roof_holes'][0]
    ceiling(B, x0, z0, x1, z1, H2 - slab, beams=False, color=(0.95, 0.93, 0.88), holes=[rh], ext=0.25)
    # well edge faces
    wbox(B, 'plaster', well1[0] - 0.001, H1 - slab, well1[1], well1[0], H1, well1[3], PAL.rgba(wall), 'vc', faces='r')
    wbox(B, 'plaster', well1[0], H1 - slab, well1[1] - 0.001, well1[2], H1, well1[1], PAL.rgba(wall), 'vc', faces='f')
    # south side of the well: the band of outer wall between the two inner shells (slab thickness); without
    # it the stair saw the street through the gap and the low sun drew a stripe across the ground floor
    # (5 mm behind the wall plane so its overlap with the shells above and below cannot z-fight)
    wbox(B, 'plaster', well1[0] - EXT_W, H1 - slab - 0.03, well1[3] + 0.005, well1[2] + EXT_W, H1 + 0.03, well1[3] + 0.006,
         PAL.rgba(wall), 'lm', faces='k')
    # flight 1 (solid masonry, tiled treads) + ramp collider
    CASA.peldanos(B, f1[0], f1[1], 0.0, H1, f1[2], f1[3], [('-z', wall)], zocalo=True)
    ramp(B, f1[0] - 0.25, f1[1], 0.0, H1, f1[2], f1[3])
    # landing between flights at H1 (part of the first floor, x 23.5..x1, z 11.3..z1) already in the slab
    # flight 2: slab stair (open below), iron railing on the well side
    CASA.peldanos(B, f2[1], f2[0], H1, H2, f2[2], f2[3], [('-z', wall), ('+z', wall)])
    ramp(B, f2[1] + 0.25, f2[0], H1, H2, f2[2], f2[3], solid_below=True)
    # room side of flight 2 (sloped band) + its soffit (faces down)
    flight_side(B, 'plaster', f2[1], f2[0], H1, H2, f2[2], '-z', PAL.rgba(wall), base='slab', thick=0.22)
    from .geo import poly_normal
    q = [(f2[1], H1 - 0.22, f2[2]), (f2[1], H1 - 0.22, f2[3]), (f2[0], H2 - 0.22, f2[3]), (f2[0], H2 - 0.22, f2[2])]
    if poly_normal(q)[1] > 0:
        q = q[::-1]
    B.poly('plaster', q, PAL.rgba(wall), 'lm')
    # side of the flight-2 masonry facing the well (z = 12.9, sloped) + its soffit over the ground floor
    B.poly('plaster', [(f2[1], H1 - slab, f2[3]), (f2[0], H1 - slab, f2[3]), (f2[0], H2, f2[3]), (f2[1], H1, f2[3])][::-1],
           PAL.rgba(wall), 'lm')
    # roof opening edge faces
    rh0 = lot.extra['roof_holes'][0]
    wbox(B, 'plaster', rh0[0] - 0.001, H2 - slab, rh0[1], rh0[0], H2, rh0[3], PAL.rgba(wall), 'vc', faces='r')
    wbox(B, 'plaster', rh0[2], H2 - slab, rh0[1], rh0[2] + 0.001, H2, rh0[3], PAL.rgba(wall), 'vc', faces='l')
    wbox(B, 'plaster', rh0[0], H2 - slab, rh0[1] - 0.001, rh0[2], H2, rh0[1], PAL.rgba(wall), 'vc', faces='f')
    wbox(B, 'plaster', rh0[0], H2 - slab, rh0[3], rh0[2], H2, rh0[3] + 0.001, PAL.rgba(wall), 'vc', faces='k')
    fr = Frame((f2[1], H1, f2[2]), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0))
    # railing following the slope of flight 2 (simple: posts + top rail)
    L = f2[1] - f2[0]
    for i in range(9):
        t = i / 8
        x = f2[1] - L * t
        y = H1 + (H2 - H1) * t
        PR.ltube(B, 'iron', Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)), [(x, y, f2[3] - 0.05), (x, y + 0.95, f2[3] - 0.05)], 0.012)
    PR.ltube(B, 'iron', Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)), [(f2[1], H1 + 0.95, f2[3] - 0.05), (f2[0], H2 + 0.95, f2[3] - 0.05)], 0.02)
    B.collider_tris([[[f2[1], H1, f2[3] - 0.1], [f2[0], H2, f2[3] - 0.1], [f2[0], H2 + 1.0, f2[3] - 0.1]],
                     [[f2[1], H1, f2[3] - 0.1], [f2[0], H2 + 1.0, f2[3] - 0.1], [f2[1], H1 + 1.0, f2[3] - 0.1]]],
                    surface='metal', solid=True, shoot=False)
    # first floor railing along the well (north edge z = 11.3 for x 17.7..23.5 is flight 2 itself); west edge x = 17.7
    fr2 = Frame((17.62, H1, z1), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    railing(B, fr2, 0.0, z1 - 12.9, 0.0, 0.02, 0.0, h=1.0, sides=False, both=True)
    cbox(B, 17.55, H1, 12.9, 17.7, H1 + 1.05, z1, 'metal')
    # roof: stair head (castillete) over the roof opening with a door on its west side
    cx0, cz0, cx1, cz1 = rh[0] - 0.25, rh[1] - 0.25, rh[2] + 0.25, rh[3] + 0.25
    ch = 2.4
    yt = H2 + ch
    stc = PAL.rgba(lot.st['tint'])
    # walls (outer faces + inner faces), door gap on the west wall z 11.35..12.85
    for (c_, caras) in ((stc, ('kt', 'ft', 'rt', 'lbt')), (PAL.rgba((0.90, 0.87, 0.80)), 'fklr')):      # por dentro, blanco como la escalera
        wbox(B, 'plaster', cx0, H2, cz0, cx1, yt, cz0 + 0.2, c_, 'lm', faces=caras[0])
        wbox(B, 'plaster', cx0, H2, cz1 - 0.2, cx1, yt, cz1, c_, 'lm', faces=caras[1])
        wbox(B, 'plaster', cx1 - 0.2, H2, cz0, cx1, yt, cz1, c_, 'lm', faces=caras[2])
        wbox(B, 'plaster', cx0, H2 + 2.2, cz0, cx0 + 0.2, yt, cz1, c_, 'lm', faces=caras[3])
    wbox(B, 'plaster', cx0 - 0.1, yt, cz0 - 0.1, cx1 + 0.1, yt + 0.15, cz1 + 0.1, PAL.rgba((0.9, 0.87, 0.8)), 'lm')
    cbox(B, cx0, H2, cz0, cx1, yt + 0.15, cz0 + 0.2)
    cbox(B, cx0, H2, cz1 - 0.2, cx1, yt + 0.15, cz1)
    cbox(B, cx1 - 0.2, H2, cz0, cx1, yt + 0.15, cz1)
    cbox(B, cx0 - 0.1, yt, cz0 - 0.1, cx1 + 0.1, yt + 0.15, cz1 + 0.1)
    # door leaf (open, against the outside wall)
    wbox(B, 'wood_door', cx0 - 0.9, H2, cz0 - 0.05, cx0, H2 + 2.1, cz0, PAL.rgba((0.55, 0.62, 0.45)), 'vc', faces='fkrlt')
    # roof slab colliders (with the opening) and the roof parapet
    hs = [(rh[0] - lot.x0, rh[1] - lot.z0, rh[2] - lot.x0, rh[3] - lot.z0)]
    for (a, b_, c, d) in rect_decompose(lot.x1 - lot.x0, lot.z1 - lot.z0, hs):
        cbox(B, lot.x0 + a, H2 - slab, lot.z0 + b_, lot.x0 + c, H2, lot.z0 + d, 'tile', shoot=True)
    ph = lot.st['parapet']
    pt = 0.28
    for (ax0, az0, ax1, az1) in ((lot.x0, lot.z0, lot.x1, lot.z0 + pt), (lot.x0, lot.z1 - pt, lot.x1, lot.z1),
                                 (lot.x0, lot.z0, lot.x0 + pt, lot.z1), (lot.x1 - pt, lot.z0, lot.x1, lot.z1)):
        cbox(B, ax0, H2, az0, ax1, H2 + ph, az1, 'plaster')
    # roof furniture: water tank + antenna + a few crates (cover)
    if PR.kit_has(B, 'water_tank_roof_01'):     # el del kit; el bloque de cobertura de abajo se queda igual
        B.kitprop('water_tank_roof_01', (25.9, H2, 4.1), 0.4)
    else:
        B.box('concrete', (25.2, H2, 3.4), (26.6, H2 + 0.25, 4.8), (0.9, 0.9, 0.9, 1), 'vc')
        B.cylinder('plastic', (25.9, H2 + 0.25, 4.1), 0.6, 1.1, seg=12, color=(0.12, 0.12, 0.13, 0.4), mode='vc')
    cbox(B, 25.2, H2, 3.4, 26.6, H2 + 1.35, 4.8, 'plastic', shoot=True)
    PR.aircon(B, (16.2, H2, 4.0), math.pi / 2, rng, roof=True)
    cbox(B, 15.7, H2, 3.55, 16.7, H2 + 0.75, 4.45, 'metal', shoot=True)
    CASA.luces(ctx)                       # los muebles los pone int_casa.construir (ver vestir)
    # exterior wall colliders (doors W/E at z 9.4..10.8), upper floors walls
    ops = [('W', 9.4, 10.8, 2.75), ('E', 9.4, 10.8, 2.75)]
    for f in ctx.facades:                 # ventanas abiertas de verdad (layout: 'abiertas'): hueco en el muro y balcón que se pisa
        for o in (f['ops'] if f['lot'] == lot.id else ()):
            if not o.p.get('abierta'):
                continue
            fr = f['frame']
            a, b_ = sorted((fr.p(o.u0, 0)[2], fr.p(o.u1, 0)[2]))
            ops.append((f['side'], a, b_, o.v1, o.v0 if o.kind == 'window' else o.v0 - 0.04))
            if 'slab' in o.p:
                ca, cb, bd, vs = o.p['slab']
                za, zb = sorted((fr.p(ca, 0)[2], fr.p(cb, 0)[2]))
                x, s = (lot.x1, 1) if f['side'] == 'E' else (lot.x0, -1)
                xa, xb = sorted((x, x + s * bd))
                cbox(B, xa, vs - 0.14, za, xb, vs, zb, 'concrete')
                xr = sorted((x + s * (bd - 0.06), x + s * bd))
                cbox(B, xr[0], vs, za, xr[1], vs + 1.0, zb, 'metal')
                for z in (za, zb - 0.04):
                    cbox(B, xa, vs, z, xb, vs + 1.0, z + 0.04, 'metal')
    wall_colliders(B, lot, ops, H2 + ph)
    ctx.markers.append(dict(type='rooftop', id='sniper', p=[21.0, H2, 8.0]))


# ------------------------------------------------------------------------------------------ patio stair -> rooftop 2
def patio_stair(B, ctx, lot):
    """External masonry stair along the patio side of W1d (z -23.4..-22) up to its roof at 7.35."""
    H = lot.wall_h                        # 7.35
    za, zb = -23.4, -22.0
    mid = H / 2
    c = PAL.rgba((0.97, 0.95, 0.9))
    fa = (-19.3, -23.5)                   # flight A: x -19.3 -> -23.5, y 0 -> mid (patio floor in front of it)
    lm = (-23.5, -24.7)                   # landing
    fb = (-24.7, -29.8)                   # flight B: y mid -> H
    tl = (-29.8, -31.0)                   # top landing
    steps(B, 'terrace', fa[0], fa[1], 0.0, mid, za, zb, color=(1.5, 1.45, 1.4, 1), side='-z', side_color=c)
    steps(B, 'terrace', fb[0], fb[1], mid, H, za, zb, color=(1.5, 1.45, 1.4, 1), solid=True, side='-z', side_color=c)
    # landing block + support wall under flight B + top landing on a pier
    wbox(B, 'plaster', lm[1], 0.0, za, lm[0], mid, zb, c, 'lm', faces='k')
    wbox(B, 'terrace', lm[1], mid - 0.001, za, lm[0], mid, zb, (1.5, 1.45, 1.4, 1), 'lm', faces='t')
    wbox(B, 'plaster', tl[1], H - 0.3, za, tl[0], H, zb, c, 'lm', faces='kblr')
    wbox(B, 'terrace', tl[1], H - 0.001, za, tl[0], H, zb, (1.5, 1.45, 1.4, 1), 'lm', faces='t')
    wbox(B, 'plaster', -30.95, 0.0, za + 0.05, -30.45, H - 0.3, za + 0.55, c, 'lm', faces='kfrl')     # pier
    # side face of the masonry under flight A (sloped triangle) and under flight B (sloped soffit)
    flight_side(B, 'plaster', fa[0], fa[1], 0.0, mid, za, '-z', c)
    flight_side(B, 'plaster', fb[0], fb[1], mid, H, za, '-z', c, base='slab', thick=0.3)
    # soffit of flight B (faces down)
    q = [(fb[0], mid - 0.3, za), (fb[0], mid - 0.3, zb), (fb[1], H - 0.3, zb), (fb[1], H - 0.3, za)]
    from .geo import poly_normal
    if poly_normal(q)[1] > 0:
        q = q[::-1]
    B.poly('plaster', q, c, 'lm')
    # iron railing on the open side
    W = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    for (x0, x1, y0, y1) in ((fa[0], fa[1], 0.0, mid), (lm[0], lm[1], mid, mid), (fb[0], fb[1], mid, H), (tl[0], tl[1], H, H)):
        n = max(2, int(abs(x1 - x0) / 0.6))
        for i in range(n + 1):
            t = i / n
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            PR.ltube(B, 'iron', W, [(x, y, za + 0.04), (x, y + 0.95, za + 0.04)], 0.012)
        PR.ltube(B, 'iron', W, [(x0, y0 + 0.95, za + 0.04), (x1, y1 + 0.95, za + 0.04)], 0.02)
    # geranium pots on the steps (Andalusian patio)
    rng = PAL.rng_for('patio_pots')
    for i in range(7):
        t = (i + 0.5) / 7
        x = fa[0] + (fa[1] - fa[0]) * t
        y = mid * t
        from . import building as BLD
        fr = Frame((x, y + 0.02, zb - 0.2), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        BLD.flower_pots(B, fr, -0.1, 0.1, 0.0, 0.0, rng, n=1)
    # colliders: ramps + landing blocks + railing (solid, not shootable)
    ramp(B, fa[0] + 0.25, fa[1], 0.0, mid, za, zb)
    cbox(B, lm[1], 0.0, za, lm[0], mid, zb)
    ramp(B, fb[0] + 0.25, fb[1], mid, H, za, zb, solid_below=True)
    cbox(B, tl[1], 0.0, za, tl[0], H, zb)
    cbox(B, fa[1] - 0.05, 0.0, za - 0.12, fa[0], mid + 1.0, za, 'metal')
    cbox(B, -31.0, mid, za - 0.12, lm[0], H + 1.0, za, 'metal')
    # W1d volume: roof floor at H (walkable) instead of the default full-height box
    cbox(B, lot.x0, 0.0, lot.z0, lot.x1, H, lot.z1)
    pt = 0.28
    ph = lot.st['parapet']
    cbox(B, lot.x0, H, lot.z0 + pt, lot.x0 + pt, H + ph, lot.z1)          # west parapet
    cbox(B, lot.x1 - pt, H, lot.z0, lot.x1, H + ph, lot.z1)               # east parapet
    cbox(B, -18.0, H, lot.z1 - pt, lot.x1, H + ph, lot.z1)                # south-east parapet (plaza)
    ctx.markers.append(dict(type='rooftop', id='terrace', p=[-24.0, H, -18.5]))
    # roof furniture: laundry lines + a few pots + a chair (low cover)
    for z in (-20.5, -17.5):
        PR.laundry_line(B, (-35.5, H + 1.7, z), (-26.0, H + 1.8, z + 0.3), rng)
    for (x0_, x1_) in ((-35.5, -35.5), (-26.0, -26.0)):
        for z in (-20.5, -17.5):
            PR.ltube(B, 'iron', W, [(x0_, H, z), (x0_, H + 1.8, z)], 0.025, color=(0.5, 0.5, 0.5, 0.5))
    B.box('concrete', (-16.0, H, -20.8), (-14.6, H + 0.25, -19.4), (0.9, 0.9, 0.9, 1), 'vc')
    B.cylinder('plastic', (-15.3, H + 0.25, -20.1), 0.6, 1.1, seg=12, color=(0.75, 0.75, 0.72, 0.4), mode='vc')
    cbox(B, -16.0, H, -20.8, -14.6, H + 1.35, -19.4, 'plastic', shoot=True)


# ------------------------------------------------------------------------------------------ market hall
def market(B, ctx):
    x0, z0, x1, z1 = -28.0, -70.0, 8.0, -56.0
    eave = 6.6
    ridge = 10.2
    iron = (0.12, 0.2, 0.17, 0.45)       # painted cast iron (dark green)
    brick = (1, 1, 1, 1)
    # back wall (brick) with high windows
    holes = []
    x = x0 + 3.0
    while x < x1 - 2.0:
        holes.append((x - x0 - 1.0, 3.6, x - x0 + 1.0, 5.6))
        x += 6.0
    # la cara va a 0,82 m de la medianera: los balcones y macetas de las casas de detrás (BK1, BK2) sobresalen hasta z −69,25 y
    # atravesaban el ladrillo. Sube 25 cm por encima del alero, hasta el entablado
    zw = z0 + 0.82
    fr = Frame((x0, 0.0, zw), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    for (a, b_, c, d) in rect_decompose(x1 - x0, eave + 0.25, holes):
        B.poly('brick', [fr.p(a, b_), fr.p(c, b_), fr.p(c, d), fr.p(a, d)], brick, 'lm', frame=fr)
    for (a, b_, c, d) in holes:
        B.quad_uv('glass', [fr.p(a, b_, -0.25), fr.p(c, b_, -0.25), fr.p(c, d, -0.25), fr.p(a, d, -0.25)],
                  [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.4), 'nb')
        o = type('O', (), dict(u0=a, u1=c, v0=b_, v1=d, kind='window', p={}))()
        reveal(B, fr, o, 0.25, 'brick', (1, 1, 1))
    # el alicatado corrido del pie, en int_mercado.py
    cbox(B, x0, 0.0, z0, x1, ridge, zw, 'brick')
    # columns: front row + middle row (cast iron with base and capital)
    cols = []
    for x in (-22.0, -16.0, -10.0, -4.0, 2.0):
        cols.append((x, -56.4))
    for x in (-25.0, -19.0, -13.0, -7.0, -1.0, 5.0):
        cols.append((x, -63.2))
    for (x, z) in cols:
        lathe(B, 'paint', (x, 0.0, z), [(0.245, 0.0), (0.245, 0.10), (0.215, 0.13), (0.215, 0.38), (0.235, 0.41), (0.235, 0.45), (0.165, 0.52), (0.150, 0.60)], 20, 0.0, iron)
        B.cylinder('paint', (x, 0.6, z), 0.15, eave - 1.1, seg=14, color=iron, mode='vc', radius_top=0.12)
        B.cylinder('paint', (x, eave - 0.5, z), 0.12, 0.5, seg=10, color=iron, mode='vc', radius_top=0.3)
        cbox(B, x - 0.2, 0.0, z - 0.2, x + 0.2, eave, z + 0.2, 'metal', shoot=True)
    # longitudinal beams + trusses
    W = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    for z in (-56.4, -63.2, -69.06):
        wbox(B, 'paint', x0, eave - 0.35, z - 0.12, x1, eave, z + 0.12, iron, 'vc')
    zm = (z0 + z1) / 2
    x = x0 + 3.0
    while x < x1:
        PR.ltube(B, 'paint', W, [(x, eave, z1 - 0.3), (x, ridge - 0.2, zm), (x, eave, z0 + 0.4)], 0.07, color=iron)
        PR.ltube(B, 'paint', W, [(x, eave - 0.1, z1 - 0.3), (x, eave - 0.1, z0 + 0.4)], 0.05, color=iron)
        for k in range(1, 6):
            t = k / 6
            zz = z1 - 0.3 + (z0 + 0.4 - (z1 - 0.3)) * t
            yy = eave + (ridge - 0.2 - eave) * (1 - abs(2 * t - 1))
            PR.ltube(B, 'paint', W, [(x, eave - 0.1, zz), (x, yy, zz)], 0.03, color=iron)
        x += 6.0
    # roof: two tiled slopes with overhang, wooden boarded soffit inside
    ov = 0.8
    Z1, Z0 = z1 + ov, z0
    sl = math.hypot(ridge - eave, zm - Z1)
    B.quad_uv('roof_tiles', [(x1 + 0.3, eave - 0.1, Z1), (x0, eave - 0.1, Z1), (x0, ridge, zm), (x1 + 0.3, ridge, zm)][::-1],
              [(x1, 0), (x0, 0), (x0, sl), (x1, sl)][::-1], (1, 0.95, 0.9, 1), 'lm')
    B.quad_uv('roof_tiles', [(x0, eave, Z0), (x1 + 0.3, eave, Z0), (x1 + 0.3, ridge, zm), (x0, ridge, zm)][::-1],
              [(x0, 0), (x1, 0), (x1, sl), (x0, sl)][::-1], (1, 0.95, 0.9, 1), 'lm')
    B.quad_uv('wood', [(x1, eave - 0.15, Z1), (x0, eave - 0.15, Z1), (x0, ridge - 0.12, zm), (x1, ridge - 0.12, zm)],
              [(x1, 0), (x0, 0), (x0, sl), (x1, sl)], (1.2, 1.1, 1.0, 1), 'lm')
    B.quad_uv('wood', [(x0, eave - 0.05, Z0 + 0.4), (x1, eave - 0.05, Z0 + 0.4), (x1, ridge - 0.12, zm), (x0, ridge - 0.12, zm)],
              [(x0, 0), (x1, 0), (x1, sl), (x0, sl)], (1.2, 1.1, 1.0, 1), 'lm')
    B.tube('roof_tiles', [(x0, ridge + 0.05, zm), (x1 + 0.3, ridge + 0.05, zm)], 0.13, seg=6, color=(0.8, 0.75, 0.7, 1), mode='vc')
    # front fascia with the market sign and a decorative iron frieze
    wbox(B, 'paint', x0, eave - 0.9, z1 + 0.6, x1, eave - 0.35, z1 + 0.75, iron, 'vc')
    uvr = SG.rect_uv(SG.fascia_rect(17))
    sx0, sx1 = -17.5, -2.5
    B.quad_uv('signs', [(sx0, eave - 0.88, z1 + 0.768), (sx1, eave - 0.88, z1 + 0.768), (sx1, eave + 0.5, z1 + 0.768), (sx0, eave + 0.5, z1 + 0.768)],
              [(uvr[0], uvr[1]), (uvr[2], uvr[1]), (uvr[2], uvr[3]), (uvr[0], uvr[3])], (1, 1, 1, 1), 'vc')
    # dorso del rótulo por encima del friso: chapa pintada con dos pletinas (la gráfica solo por delante)
    wbox(B, 'paint', sx0, eave - 0.35, z1 + 0.7, sx1, eave + 0.5, z1 + 0.75, iron, 'vc', faces='kltr')
    for xx in (sx0 + 1.0, (sx0 + sx1) / 2, sx1 - 1.0):
        wbox(B, 'paint', xx - 0.03, eave - 0.35, z1 + 0.6, xx + 0.03, eave + 0.45, z1 + 0.7, iron, 'vc', faces='kltr')
    for k in range(int((x1 - x0) / 0.5)):
        xx = x0 + 0.25 + k * 0.5
        PR.ltube(B, 'paint', W, [(xx, eave - 0.9, z1 + 0.68), (xx, eave - 1.3, z1 + 0.68)], 0.012, color=iron)
    # puestos, género, suelo y techo: int_mercado.py. Aquí, las tres luces: campanas de fundición delante de los puestos fijos
    for x in (-21.0, -9.0, 3.0):
        zl, yl = -64.9, 4.55
        ctx.lights.append(dict(p=[x, yl, zl], color=[1.0, 0.82, 0.60], intensity=11.0, distance=14.0))
        PR.ltube(B, 'iron', W, [(x, eave - 0.1, zl), (x, yl + 0.36, zl)], 0.008)
        B.cylinder('paint', (x, yl + 0.02, zl), 0.30, 0.22, seg=16, color=(0.12, 0.2, 0.17, 0.4), mode='vc', caps=(False, False),
                   radius_top=0.09, inner=True)
        B.cylinder('paint', (x, yl + 0.24, zl), 0.09, 0.12, seg=10, color=(0.12, 0.2, 0.17, 0.4), mode='vc', caps=(False, True), radius_top=0.045)
        B.cylinder('emit', (x, yl + 0.03, zl), 0.055, 0.12, seg=10, color=(1.0, 0.84, 0.62, 0.35), mode='nb', caps=(True, False), radius_top=0.03)
    cbox(B, x0, eave - 0.5, z0, x1, ridge + 0.4, z1 + 0.8, 'tile', shoot=True)


# ------------------------------------------------------------------------------------------ metro entrance
def metro(B, ctx, pit):
    x0, z0, x1, z1 = pit          # x 16.2..18.8, z -55.4..-48.0
    depth = 3.0
    zs = -54.0                    # bottom of the stair
    c = PAL.rgba((1.3, 1.3, 1.28))
    # pit walls (tiled), floor, stairs
    for (xa, za, xb, zb, faces) in ((x0, z0, x0 + 0.001, z1, 'r'), (x1 - 0.001, z0, x1, z1, 'l'), (x0, z0, x1, z0 + 0.001, 'f')):
        wbox(B, 'tile_floor', xa, -depth, za, xb, 0.0, zb, c, 'lm', faces=faces)
    wbox(B, 'concrete_floor', x0, -depth - 0.001, z0, x1, -depth, zs, (1, 1, 1, 1), 'lm', faces='t')
    steps(B, 'stone_smooth', x0, x1, 0.0, -depth, z1, zs, axis='z', color=(0.9, 0.88, 0.85, 1))
    # closed gate at the bottom
    B.quad_uv('shutter_metal', [(x0, -depth, z0 + 0.05), (x1, -depth, z0 + 0.05), (x1, -depth + 2.6, z0 + 0.05), (x0, -depth + 2.6, z0 + 0.05)],
              [(0, 0), (x1 - x0, 0), (x1 - x0, 2.6), (0, 2.6)], (0.6, 0.6, 0.62, 1), 'lm')
    # colliders: stair ramp + bottom floor + walls around the pit (outside)
    tris = [[(x0, 0.0, z1), (x1, 0.0, z1), (x1, -depth, zs)], [(x0, 0.0, z1), (x1, -depth, zs), (x0, -depth, zs)]]
    B.collider_tris([[list(p) for p in t] for t in tris], surface='concrete', solid=True, shoot=True)
    cbox(B, x0, -depth - 0.3, z0, x1, -depth, zs, 'concrete', shoot=True)
    cbox(B, x0 - 0.3, -depth - 0.3, z0 - 0.3, x0, 0.0, z1, 'concrete', shoot=True)
    cbox(B, x1, -depth - 0.3, z0 - 0.3, x1 + 0.3, 0.0, z1, 'concrete', shoot=True)
    cbox(B, x0, -depth - 0.3, z0 - 0.3, x1, 0.0, z0, 'concrete', shoot=True)
    # parapet walls (granite) + railings on W, E, N
    g = (0.85, 0.85, 0.85, 1)
    for (xa, za, xb, zb) in ((x0 - 0.25, z0 - 0.25, x0, z1), (x1, z0 - 0.25, x1 + 0.25, z1), (x0, z0 - 0.25, x1, z0)):
        wbox(B, 'curb', xa, 0.0, za, xb, 0.45, zb, g, 'vc')
        cbox(B, xa, 0.0, za, xb, 1.15, zb, 'concrete', shoot=False)
    W = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    for (pa, pb) in (((x0 - 0.12, z1), (x0 - 0.12, z0 - 0.12)), ((x1 + 0.12, z1), (x1 + 0.12, z0 - 0.12)),
                     ((x0 - 0.12, z0 - 0.12), (x1 + 0.12, z0 - 0.12))):
        L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        n = int(L / 0.12)
        for i in range(n + 1):
            t = i / n
            PR.ltube(B, 'iron', W, [(pa[0] + (pb[0] - pa[0]) * t, 0.45, pa[1] + (pb[1] - pa[1]) * t),
                                    (pa[0] + (pb[0] - pa[0]) * t, 1.1, pa[1] + (pb[1] - pa[1]) * t)], 0.01, seg=4)
        PR.ltube(B, 'iron', W, [(pa[0], 1.1, pa[1]), (pb[0], 1.1, pb[1])], 0.025)
    # sign post with the M diamond
    PR.ltube(B, 'paint', W, [(x1 + 0.6, 0.0, z1 - 0.2), (x1 + 0.6, 3.2, z1 - 0.2)], 0.05, color=(0.6, 0.6, 0.62, 0.3))
    uvr = SG.rect_uv(SG.misc_rect(0))
    for (zz, flip) in ((z1 - 0.26, False), (z1 - 0.14, True)):
        q = [(x1 + 0.2, 3.0, zz), (x1 + 1.0, 3.0, zz), (x1 + 1.0, 3.8, zz), (x1 + 0.2, 3.8, zz)]
        uv = [(uvr[0], uvr[1]), (uvr[2], uvr[1]), (uvr[2], uvr[3]), (uvr[0], uvr[3])]
        if not flip:
            q = q[::-1]
            uv = [(uvr[2], uvr[1]), (uvr[0], uvr[1]), (uvr[0], uvr[3]), (uvr[2], uvr[3])][::-1]
        B.quad_uv('signs', q, uv, (1, 1, 1, 1), 'vc')
    cbox(B, x1 + 0.5, 0.0, z1 - 0.3, x1 + 0.7, 3.2, z1 - 0.1, 'metal')
    ctx.lights.append(dict(p=[(x0 + x1) / 2, -1.2, (z0 + zs) / 2], color=[0.85, 0.95, 1.0], intensity=5.0, distance=6.0))
    PR.tube_light(B, (x0 + 0.06, -0.75, (z0 + zs) / 2 - 0.6), (x0 + 0.06, -0.75, (z0 + zs) / 2 + 0.6), PR.COOL, 0.85)


# ------------------------------------------------------------------------------------------ scaffolding
def scaffolding(B, ctx, x0, x1, z_wall, levels=5, lift=2.0, depth=1.05):
    """Tube-and-plank scaffold in front of a north-facing facade at z = z_wall (scaffold on z < z_wall)."""
    W = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    zi = z_wall - 0.25
    zo = zi - depth
    top = levels * lift + 1.0
    # huella del andamio (x0, x1, z0, z1): lo que se cuelga de la fachada después (facade_dressing) la evita
    ctx.scaffolds = getattr(ctx, 'scaffolds', []) + [(x0 - 0.3, x1 + 0.3, zo - 0.3, z_wall + 0.3)]
    c = (0.55, 0.57, 0.58, 0.35)
    bay = 2.5
    n = int((x1 - x0) / bay)
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    for x in xs:
        for z in (zi, zo):
            PR.ltube(B, 'paint', W, [(x, 0.0, z), (x, top, z)], 0.024, seg=6, color=c)
            B.box('wood', (x - 0.12, 0.0, z - 0.12), (x + 0.12, 0.04, z + 0.12), (1, 1, 1, 1), 'vc')
        cbox(B, x - 0.04, 0.0, zo - 0.04, x + 0.04, top, zo + 0.04, 'metal')
    for k in range(1, levels + 1):
        y = k * lift
        for z in (zi, zo):
            PR.ltube(B, 'paint', W, [(x0, y, z), (x1, y, z)], 0.024, seg=6, color=c)
            PR.ltube(B, 'paint', W, [(x0, y + 1.0, z), (x1, y + 1.0, z)], 0.02, seg=6, color=c)
        for x in xs:
            PR.ltube(B, 'paint', W, [(x, y, zi), (x, y, zo)], 0.02, seg=5, color=c)
        # planks (4 boards) + toe board
        for j in range(4):
            za = zo + 0.05 + j * 0.24
            B.box('wood', (x0, y + 0.02, za), (x1, y + 0.07, za + 0.22), (1.3, 1.15, 0.95, 1), 'vc')
        B.box('wood', (x0, y + 0.07, zo + 0.0), (x1, y + 0.22, zo + 0.03), (1.2, 1.1, 0.9, 1), 'vc')
    # grapas (abrazaderas galvanizadas) en cada cruce de montante con larguero y barandilla, y husillos de base
    kc = (0.32, 0.33, 0.34, 0.4)
    for x in xs:
        for z in (zi, zo):
            B.box('paint', (x - 0.045, 0.04, z - 0.045), (x + 0.045, 0.16, z + 0.045), kc, 'vc', faces='fkrlt')
            for k in range(1, levels + 1):
                for y in (k * lift, k * lift + 1.0):
                    B.box('paint', (x - 0.04, y - 0.035, z - 0.04), (x + 0.04, y + 0.035, z + 0.04), kc, 'vc',
                          faces='fkrltb')
    # diagonal braces on the outer face
    for i in range(0, n, 2):
        PR.ltube(B, 'paint', W, [(xs[i], 0.2, zo - 0.03), (xs[min(i + 2, n)], top - 1.0, zo - 0.03)], 0.02, seg=5, color=c)
    # malla de obra verde (material 'netting') sobre los andamiadas altas, por encima del cartel de la empresa
    ties = sorted({k * lift for k in range(1, levels + 1)} | {k * lift + 1.0 for k in range(1, levels + 1)})
    scaffold_netting(B, xs, lift + 1.6, top, zo - 0.06, ties, PAL.rng_for('scaffold_net', x0, z_wall),
                     side_z=(zo - 0.06, z_wall - 0.02))
    uvr = SG.rect_uv(SG.fascia_rect(18))
    bx0, bx1 = (x0 + x1) / 2 - 4.5, (x0 + x1) / 2 + 4.5
    q = [(bx0, lift + 0.15, zo - 0.08), (bx1, lift + 0.15, zo - 0.08), (bx1, lift + 1.55, zo - 0.08), (bx0, lift + 1.55, zo - 0.08)]
    B.quad_uv('signs', q[::-1], [(uvr[2], uvr[1]), (uvr[0], uvr[1]), (uvr[0], uvr[3]), (uvr[2], uvr[3])][::-1], (1, 1, 1, 1), 'vc')
    # dorso del cartel (se ve desde debajo del andamio): tablero galvanizado con su bastidor de rastreles, atado a
    # los montantes; la gráfica solo por delante
    B.box('paint', (bx0, lift + 0.15, zo - 0.079), (bx1, lift + 1.55, zo - 0.06), (0.6, 0.61, 0.6, 0.55), 'vc', faces='frltb')
    for bx in [bx0 + 0.02 + k * (bx1 - bx0 - 0.04) / 6 for k in range(7)]:
        B.box('paint', (bx - 0.025, lift + 0.12, zo - 0.06), (bx + 0.025, lift + 1.58, zo - 0.03), (0.42, 0.43, 0.42, 0.5), 'vc',
              faces='frltb')
    for yy in (lift + 0.3, lift + 1.4):
        B.box('paint', (bx0, yy - 0.02, zo - 0.03), (bx1, yy + 0.02, zo - 0.005), (0.42, 0.43, 0.42, 0.5), 'vc', faces='frltb')
    # first lift planks are a ceiling for players walking underneath
    cbox(B, x0, lift + 0.02, zo, x1, lift + 0.22, zi, 'wood', shoot=False)


NET_GREEN = (0.05, 0.2, 0.085)     # HDPE verde de obra (lineal), algo desigual por rollo


def scaffold_netting(B, xs, y_bot, y_top, z_face, ties, rng, side_z=None, hem=0.03, color=NET_GREEN):
    """Malla de andamio colgada por paños verticales (uno por vano entre montantes xs[i]..xs[i+1]), con 5 cm de
    solape sobre cada montante, atada a los montantes cada 0,5 m (bridas) y apoyada en las barandillas `ties`
    (alturas). Entre ataduras se abomba con el viento (hasta 7 cm hacia fuera) y forma pliegues verticales; el
    borde inferior cuelga entre bridas. Fachada en el plano z = z_face mirando a -Z (la calle).
    Material 'netting' (materials.js): UV0 en metros; COLOR_0.a < 0,5 = punto de malla, >= 0,5 = dobladillo
    (opaco, con ojales cada 0,5 m pintados en el sombreador). side_z = (z0, z1): paños de los costados."""
    ties = [t for t in ties if y_bot + 0.05 < t < y_top - 0.05]
    lines = [y_bot] + ties + [y_top]

    def cell_t(y):
        for a, b in zip(lines[:-1], lines[1:]):
            if a <= y <= b:
                return (y - a) / max(b - a, 1e-6), lines.index(a)
        return 0.0, 0

    def panel(P, L, H, seed_rng, pinned_bottom=False):
        """P(u, v, d) -> mundo (u a lo ancho 0..L, v desde y_bot, d hacia fuera). Malla con su dobladillo."""
        amp = [seed_rng.uniform(-0.02, 0.1) for _ in lines]
        slack = seed_rng.uniform(0.5, 1.4)
        fold = [(seed_rng.uniform(0.27, 0.36), seed_rng.uniform(0, 6.28), 0.011),
                (seed_rng.uniform(0.48, 0.62), seed_rng.uniform(0, 6.28), 0.017),
                (seed_rng.uniform(0.85, 1.1), seed_rng.uniform(0, 6.28), 0.022)]
        sag = seed_rng.uniform(0.02, 0.05)

        def disp(u, v):
            s = min(max(u / L, 0.0), 1.0)
            es = math.sin(math.pi * s)
            t, ci = cell_t(y_bot + v)
            d = amp[ci] * es * math.sin(math.pi * t) ** 0.8
            d += sum(a * slack * math.sin(2 * math.pi * u / lam + ph + 0.35 * math.sin(v * 1.3 + ph))
                     for lam, ph, a in fold) * es ** 0.5
            dv = 0.0
            if not pinned_bottom:
                dv = -sag * es * math.exp(-v / 0.25)                 # el borde de abajo cuelga entre bridas
            return d, dv

        nu = max(4, int(round(L / 0.19)))
        rows = [0.0]
        while rows[-1] < H - 1e-6:
            rows.append(min(H, rows[-1] + 0.2))
        pts, polys, uvs = [], [], []
        for j, v in enumerate(rows):
            for i in range(nu + 1):
                u = L * i / nu
                d, dv = disp(u, v)
                pts.append(P(u, v + dv, d))
        for j in range(len(rows) - 1):
            for i in range(nu):
                a = j * (nu + 1) + i
                polys.append((a, a + 1, a + nu + 2, a + nu + 1))
                ua, ub = L * i / nu, L * (i + 1) / nu
                uvs.append([(ua, rows[j]), (ub, rows[j]), (ub, rows[j + 1]), (ua, rows[j + 1])])
        bk = B._bucket_for('netting', 'vc', [pts[0], pts[-1]])
        bk.add_shared(pts, polys, uvs, (color[0], color[1], color[2], 0.0), smooth=True)
        B.tri_count += len(polys) * 2
        # dobladillos: tiras opacas de 3 cm siguiendo la superficie, 2 mm por fuera
        hc = (color[0], color[1], color[2], 1.0)
        for (v0, v1) in ((0.0, hem), (H - hem, H)):
            hp, hpol, huv = [], [], []
            for i in range(nu + 1):
                u = L * i / nu
                for v in (v0, v1):
                    d, dv = disp(u, v)
                    hp.append(P(u, v + dv, d + 0.002))
            for i in range(nu):
                a = i * 2
                hpol.append((a, a + 2, a + 3, a + 1))
                ua, ub = L * i / nu, L * (i + 1) / nu
                huv.append([(ua, 0.0), (ub, 0.0), (ub, hem), (ua, hem)])
            B._bucket_for('netting', 'vc', [hp[0], hp[-1]]).add_shared(hp, hpol, huv, hc, smooth=True)
            B.tri_count += len(hpol) * 2
        for u0 in (0.0, L - hem * 0.7):        # verticales, más estrechas (en los bordes el paño no se separa: plano)
            hv = hem * 0.7
            q = [P(u0, 0.0, 0.002), P(u0 + hv, 0.0, 0.002), P(u0 + hv, H, 0.002), P(u0, H, 0.002)]
            B.quad_uv('netting', q, [(0.0, 0.0), (0.0, hv), (H, hv), (H, 0.0)], hc, 'vc')

    over = 0.05
    for i in range(len(xs) - 1):
        xa, xb = xs[i] - over, xs[i + 1] + over
        zf = z_face - 0.006 * (i % 2)
        L = xb - xa
        prng = PAL.rng_for('net_panel', i, round(xa, 2))
        # la cara buena mira a -Z: u crece hacia -X para que la normal (u x v) salga hacia la calle
        panel(lambda u, v, d, xb=xb, zf=zf: (xb - u, y_bot + v, zf - d), L, y_top - y_bot, prng)
    # bridas: cada 0,5 m en los montantes, de la malla al tubo
    for x in xs:
        y = y_bot + 0.25
        while y < y_top - 0.1:
            B.tube('flat', [(x, y, z_face - 0.003), (x, y + 0.01, z_face + 0.035)], 0.004, seg=4,
                   color=(0.015, 0.015, 0.015, 0.5), mode='vc')
            y += 0.5
    if side_z:
        za, zb = side_z
        for xe, sgn in ((xs[0] - 0.06, -1.0), (xs[-1] + 0.06, 1.0)):
            prng = PAL.rng_for('net_side', round(xe, 2))
            if sgn < 0:     # costado oeste: mira a -X
                panel(lambda u, v, d, xe=xe: (xe - d, y_bot + v, za + u), zb - za, y_top - y_bot, prng)
            else:           # costado este: mira a +X
                panel(lambda u, v, d, xe=xe: (xe + d, y_bot + v, zb - u), zb - za, y_top - y_bot, prng)


# ------------------------------------------------------------------------------------------ bell tower (skyline landmark)
def bell_tower(B, x, z, h=27.0, s=5.0):
    stone = (0.95, 0.9, 0.82, 1)
    brick = (1, 1, 1, 1)
    hb = h - 7.0
    B.box('brick', (x - s / 2, 0.0, z - s / 2), (x + s / 2, hb, z + s / 2), brick, 'lm')
    for k in range(1, int(hb / 4.0)):
        y = k * 4.0
        B.box('stone_smooth', (x - s / 2 - 0.08, y, z - s / 2 - 0.08), (x + s / 2 + 0.08, y + 0.25, z + s / 2 + 0.08), stone, 'vc')
    # belfry with arched openings (approximated with 4 corner piers) + bells
    p = 0.9
    for (cx, cz) in ((x - s / 2 + p / 2, z - s / 2 + p / 2), (x + s / 2 - p / 2, z - s / 2 + p / 2),
                     (x - s / 2 + p / 2, z + s / 2 - p / 2), (x + s / 2 - p / 2, z + s / 2 - p / 2)):
        B.box('stone', (cx - p / 2, hb, cz - p / 2), (cx + p / 2, hb + 4.5, cz + p / 2), stone, 'lm')
    B.box('stone_smooth', (x - s / 2 - 0.15, hb + 4.5, z - s / 2 - 0.15), (x + s / 2 + 0.15, hb + 5.2, z + s / 2 + 0.15), stone, 'lm')
    B.cylinder('paint', (x, hb + 2.0, z), 0.5, 1.2, seg=12, color=(0.25, 0.18, 0.08, 0.3), mode='vc', caps=(True, True), radius_top=0.3)
    # pyramid roof
    a, b_ = hb + 5.2, h + 1.5
    c = (x, b_, z)
    corners = [(x - s / 2 - 0.3, a, z - s / 2 - 0.3), (x + s / 2 + 0.3, a, z - s / 2 - 0.3), (x + s / 2 + 0.3, a, z + s / 2 + 0.3),
               (x - s / 2 - 0.3, a, z + s / 2 + 0.3)]
    for i in range(4):
        q = [corners[(i + 1) % 4], corners[i], c]
        B.quad_uv('roof_tiles', q, [(0, 0), (s, 0), (s / 2, 4)], (1, 1, 1, 1), 'lm')
    W = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    PR.ltube(B, 'iron', W, [(x, b_, z), (x, b_ + 1.6, z)], 0.04)
    PR.ltube(B, 'iron', W, [(x - 0.5, b_ + 1.2, z), (x + 0.5, b_ + 1.2, z)], 0.03)


# ------------------------------------------------------------------------------------------ entry point
def vestir(modulo, B, ctx, lot=None):
    """Interiores (int_bar.py, int_casa.py, int_mercado.py): cada módulo pone sus muebles con construir(B, ctx, lot)."""
    import importlib
    importlib.import_module('.' + modulo, __package__).construir(B, ctx, lot)


def rebotes(ctx):
    """Luces que solo cuentan para el horno: el motor enciende las 12 primeras de ctx.lights y esas ya van todas puestas, así que estas,
    al final de la lista, dejan su claridad de rebote en el mapa de luz y en la malla de sondas sin costar nada en tiempo real."""
    from . import int_casa, int_mercado
    if len(ctx.lights) < 12:                                             # construcción parcial (--only): no ocupar sitio de las de verdad
        return
    for (p, c, i) in int_casa.REBOTES + int_mercado.REBOTES:
        ctx.lights.append(dict(p=list(p), color=list(c), intensity=i, distance=0.01, rebote=True))


def build_all(B, ctx, lots):
    byid = {l.id: l for l in lots}
    from . import layout as LY
    ctx.lot_mat = {l.id: (l.st['plaster'] if l.st['plaster'] != 'brick' else 'brick') for l in lots if hasattr(l, 'st')}
    if 'W1c' in byid:
        zaguan(B, ctx, byid['W1c'], -29.0, -26.0)
    if 'W1e' in byid:
        zaguan(B, ctx, byid['W1e'], -29.0, -26.0)
    if 'E2b' in byid:
        arch_passage(B, ctx, byid['E2b'], -12.5, -8.5)
    if 'WPb' in byid:
        bar(B, ctx, byid['WPb'])
        vestir('int_bar', B, ctx, byid['WPb'])
    if 'E2d' in byid:
        sniper_house(B, ctx, byid['E2d'])
        vestir('int_casa', B, ctx, byid['E2d'])
    if 'W1d' in byid:
        patio_stair(B, ctx, byid['W1d'])
    market(B, ctx)
    vestir('int_mercado', B, ctx)
    metro(B, ctx, LY.METRO_PIT)
    if 'CB' in byid:
        scaffolding(B, ctx, 14.6, 41.4, 60.0, levels=5)
    bell_tower(B, -50.0, -96.0)
    rebotes(ctx)
