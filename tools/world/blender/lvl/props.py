"""Procedural props (built into the level mesh) + their colliders.

Every builder takes (B, pos, yaw, rng, **kw); pos = (x, y, z) of the base centre, yaw about +Y
(local +Z = front = (sin yaw, 0, cos yaw)). Local frame axes: u = right, v = up, w = front.
"""
import math

from . import palette as PAL
from .geo import Frame, v_add, v_norm, v_sub

IRON = (0.03, 0.03, 0.032, 1.0)


def pframe(pos, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return Frame(tuple(pos), (c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c))


def col_local(B, F, yaw, x0, x1, y0, y1, z0, z1, surface='concrete', shoot=True, solid=True, tag=None):
    c = F.p((x0 + x1) / 2, y0, (z0 + z1) / 2)
    B.collider_obox(c, (x1 - x0, y1 - y0, z1 - z0), yaw, surface=surface, solid=solid, shoot=shoot, tag=tag)


def lbox(B, mat, F, x0, x1, y0, y1, z0, z1, color=(1, 1, 1, 1), mode='vc', faces='fkrltb'):
    B.box_frame(mat, F, x0, x1, y0, y1, z0, z1, color, mode, faces=faces)


def ltube(B, mat, F, pts, r, color=IRON, seg=6, mode='vc'):
    B.tube(mat, [F.p(*p) for p in pts], r, seg=seg, color=color, mode=mode)


def lcyl(B, mat, F, x, y, z, r, h, color=(1, 1, 1, 1), seg=10, mode='vc', caps=(False, True), rtop=None, inner=False):
    B.cylinder(mat, F.p(x, y, z), r, h, seg=seg, color=color, mode=mode, caps=caps, radius_top=rtop, inner=inner)


# ---------------------------------------------------------------------------- facade-mounted
# ------------------------------------------------------------------------------------------ env-kit swaps
# Mobiliario urbano del kit (public/assets/env/props, con textura propia y su colisión COL) en lugar de las cajas de
# aquí. Cada constructor prueba primero el kit; si el modelo no está, sale el procedural de siempre. Para que no se mueva
# nada más, el procedural se ejecuta igualmente sobre un Builder de usar y tirar: gasta el azar igual que antes, pero ni
# su geometría ni su colisor llegan al mapa (el prop del kit trae la suya).
KIT_SWAP = True
DUMPSTER_KIT = {'green': 'bin_container_green', 'yellow': 'bin_container_yellow', 'blue': 'bin_container_blue',
                'grey': 'bin_container_green', 'brown': 'bin_container_green'}


def kit_has(B, *ids):
    kit = getattr(B, 'kit', None)
    return bool(KIT_SWAP and kit) and all(i in kit for i in ids)


def _scratch(fn, pos, yaw, rng, keep_wear=None, **kw):
    """Runs the procedural builder on a throwaway Builder (no kit): same RNG draws, nothing emitted."""
    from .geo import Builder
    S = Builder()
    fn(S, pos, yaw, rng, **kw)
    if keep_wear is not None:
        keep_wear.wear.extend(S.wear)       # condensate drips under AC units etc. (lvl/wear.py) stay
    return S


def kit_size(B, pid):
    return B.kit[pid]['size']


def kit_cover(B, what, kw):
    """Cover box (sx, sz, h) in the builder's frame for a swapped prop, or None (keep the caller's)."""
    if what == 'dumpster':
        pid, rot = DUMPSTER_KIT.get(kw.get('kind', 'green'), 'bin_container_green'), False
    else:
        pid, rot = {'igloo': ('igloo_glass_01', False), 'skip': ('skip_rubble_01', True),
                    'jersey': ('jersey_barrier_01', False)}.get(what, (None, False))
    if not pid or not kit_has(B, pid):
        return None
    sx, sy, sz = kit_size(B, pid)
    return (round(sz, 2), round(sx, 2), round(sy, 2)) if rot else (round(sx, 2), round(sz, 2), round(sy, 2))


_KIT_MESH = {}


def kit_mesh(pid, material=None, node_suffix='_LOD0'):
    """Triangles of one primitive of a kit GLB (local glTF coords = our prop frame): [(p0, p1, p2, n0, n1, n2)]."""
    import json, os, struct
    key = (pid, material, node_suffix)
    if key in _KIT_MESH:
        return _KIT_MESH[key]
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
    d = open(os.path.join(root, 'public', 'assets', 'env', 'props', pid + '.glb'), 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    binoff = 20 + n + 8

    def acc(i):
        a = j['accessors'][i]
        bv = j['bufferViews'][a['bufferView']]
        off = binoff + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        fmt, nc = {5126: ('f', 4), 5125: ('I', 4), 5123: ('H', 2), 5121: ('B', 1)}[a['componentType']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        st = bv.get('byteStride', nc * k)
        return [struct.unpack_from('<' + fmt * k, d, off + i_ * st) for i_ in range(a['count'])]
    out = []
    mesh = next(m for m in j['meshes'] if m['name'].endswith(node_suffix))
    for pr in mesh['primitives']:
        if pr.get('material') != material:
            continue
        P = acc(pr['attributes']['POSITION'])
        N = acc(pr['attributes']['NORMAL'])
        I = [t[0] for t in acc(pr['indices'])] if 'indices' in pr else list(range(len(P)))
        for t in range(0, len(I), 3):
            a, b, c = I[t], I[t + 1], I[t + 2]
            out.append((P[a], P[b], P[c], N[a], N[b], N[c]))
    _KIT_MESH[key] = out
    return out


def kit_emit_overlay(B, pid, F, off=(0.0, 0.0, 0.0), color=(1.0, 0.74, 0.44, 0.05), inflate=0.003, material=1):
    """The kit lamp's glass (its '_emit' primitive) copied as the map's emissive material, a few mm proud, so a lit
    lantern keeps the glow the procedural one had (the kit material itself does not emit)."""
    for (p0, p1, p2, n0, n1, n2) in kit_mesh(pid, material):
        pts = [F.p(p[0] + n[0] * inflate + off[0], p[1] + n[1] * inflate + off[1], p[2] + n[2] * inflate + off[2])
               for p, n in ((p0, n0), (p1, n1), (p2, n2))]
        B.quad_uv('emit', pts, [(0, 0), (1, 0), (1, 1)], color, 'nb')


def aircon(B, pos, yaw, rng, roof=False, **kw):
    F = pframe(pos, yaw)
    if kit_has(B, 'ac_unit_01'):
        _scratch(aircon, pos, yaw, rng, keep_wear=B, roof=roof, **kw)
        if roof:   # condensadora del kit sobre su bancada de hormigón
            lbox(B, 'concrete', F, -0.5, 0.5, 0.0, 0.12, -0.25, 0.45, (0.8, 0.8, 0.8, 1))
            B.kitprop('ac_unit_01', F.p(0.0, 0.12, -0.02), yaw)
        else:      # pivote 'wall': dorso en el muro, pie de las ménsulas a y = 0 (el cuerpo empieza 4 cm más arriba)
            B.kitprop('ac_unit_01', F.p(0.0, -0.04, 0.0), yaw)
        return
    if not roof:
        B.wear.append(dict(t='ac', p=tuple(pos), yaw=yaw))     # goteo del condensado (lvl/wear.py)
    if not roof and rng.random() < 0.2:
        AUDIO.append(('amb.ac_unit', F.p(0.0, 0.3, 0.25), 0.55, 18.0))
    body = PAL.rgba(PAL.jitter((0.82, 0.82, 0.78), rng, 0.05))
    w0 = 0.0 if roof else 0.06
    y0 = 0.12 if roof else 0.0
    lbox(B, 'paint', F, -0.42, 0.42, y0, y0 + 0.58, w0, w0 + 0.3, body)
    # fan grille + fan hub
    B.cylinder('iron', F.p(0.12, y0 + 0.29, w0 + 0.3), 0.2, 0.012, seg=12, color=(0.08, 0.08, 0.08, 1), mode='vc',
               caps=(False, True), axis=F.W)
    lbox(B, 'paint', F, -0.36, -0.12, y0 + 0.08, y0 + 0.5, w0 + 0.3, w0 + 0.305, PAL.rgba((0.6, 0.6, 0.58)), faces='f')
    if roof:
        lbox(B, 'concrete', F, -0.5, 0.5, 0.0, 0.12, -0.25, 0.45, (0.8, 0.8, 0.8, 1))
    else:
        for x in (-0.3, 0.3):   # wall brackets
            lbox(B, 'iron', F, x - 0.02, x + 0.02, -0.04, 0.0, 0.0, 0.42, IRON, faces='ftbrl')
            ltube(B, 'iron', F, [(x, -0.04, 0.42), (x, -0.4, 0.0)], 0.012)
        # copper pipes into the wall
        ltube(B, 'iron', F, [(-0.42, y0 + 0.15, w0 + 0.15), (-0.55, y0 + 0.15, w0 + 0.15), (-0.55, y0 + 0.15, 0.0)], 0.018,
              color=(0.55, 0.55, 0.52, 1))


# ------------------------------------------------------------------------------------------ luces prácticas
# Material 'emit' (materials.js): emisivo = COLOR_0.rgb * COLOR_0.a * EMIT_MAX; invisible para el horneado (la luz
# la ponen las PointLights de data.lights, horneadas como luz indirecta: bake.py add_practical_lights).
WARM = (1.0, 0.78, 0.52)
COOL = (0.86, 0.95, 1.0)


def emit_disc(B, center, r, color=WARM, k=0.8, down=True, seg=12):
    """Difusor / bombilla vista desde abajo: disco emisivo horizontal."""
    x, y, z = center
    pts = [(x + math.cos(2 * math.pi * i / seg) * r, y, z + math.sin(2 * math.pi * i / seg) * r) for i in range(seg)]
    if not down:   # en este orden (x hacia z) la cara mira hacia abajo
        pts = pts[::-1]
    B.poly('emit', pts, (color[0], color[1], color[2], k), 'nb')


def bulb(B, pos, ceil_y, color=WARM, k=1.0):
    """Bombilla desnuda colgando de un cable desde el techo (la PointLight va 5 cm por debajo)."""
    x, y, z = pos
    B.tube('iron', [(x, ceil_y, z), (x, y + 0.09, z)], 0.004, seg=4, color=(0.05, 0.05, 0.05, 1), mode='nb')
    B.cylinder('paint', (x, y + 0.06, z), 0.018, 0.035, seg=8, color=(0.1, 0.1, 0.1, 0.4), mode='vc', caps=(False, True))
    B.cylinder('emit', (x, y - 0.035, z), 0.03, 0.095, seg=8, color=(color[0], color[1], color[2], k), mode='nb',
               caps=(True, False), radius_top=0.018)


def tube_light(B, a, b, color=COOL, k=0.9, r=0.022):
    """Tubo fluorescente con su regleta."""
    B.tube('emit', [a, b], r, seg=6, color=(color[0], color[1], color[2], k), mode='nb')


def wall_lamp(B, pos, yaw, rng, lit=False, **kw):
    """Fernandino-style wall lantern on a curled iron bracket (lit=True: encendido, bombilla emisiva dentro)."""
    F = pframe(pos, yaw)
    if kit_has(B, 'wall_lantern_01'):
        _scratch(wall_lamp, pos, yaw, rng, lit=lit, **kw)
        B.kitprop('wall_lantern_01', F.p(0.0, -0.05, 0.0), yaw)
        if lit:
            kit_emit_overlay(B, 'wall_lantern_01', F, off=(0.0, -0.05, 0.0))
        return
    ltube(B, 'iron', F, [(0, -0.25, 0.0), (0, -0.05, 0.25), (0, 0.05, 0.5), (0, 0.0, 0.62)], 0.018)
    ltube(B, 'iron', F, [(0, 0.12, 0.0), (0, 0.14, 0.3), (0, 0.06, 0.55)], 0.012)
    lbox(B, 'iron', F, -0.03, 0.03, -0.32, 0.18, -0.02, 0.0, IRON)
    # lantern: base, glass, cap
    y = -0.02
    lbox(B, 'iron', F, -0.11, 0.11, y - 0.05, y, 0.51, 0.73, IRON)
    B.quad_uv('glass', [F.p(-0.1, y - 0.42, 0.72), F.p(0.1, y - 0.42, 0.72), F.p(0.12, y - 0.05, 0.73), F.p(-0.12, y - 0.05, 0.73)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.9), 'nb')
    if lit:
        lbox(B, 'emit', F, -0.09, 0.09, y - 0.46, y - 0.05, 0.53, 0.71, (1.0, 0.8, 0.55, 0.55), faces='flrk')
    else:
        lbox(B, 'flat', F, -0.09, 0.09, y - 0.46, y - 0.05, 0.53, 0.71, (1.0, 0.85, 0.55, 0.3), faces='flrk')
    lbox(B, 'iron', F, -0.1, 0.1, y - 0.5, y - 0.42, 0.52, 0.72, IRON)
    lcyl(B, 'iron', F, 0, y - 0.62, 0.62, 0.02, 0.12, color=IRON, seg=6)


def street_lamp(B, pos, yaw, rng, height=4.2, **kw):
    F = pframe(pos, yaw)
    if kit_has(B, 'street_lamp_01'):
        _scratch(street_lamp, pos, yaw, rng, height=height, **kw)
        B.kitprop('street_lamp_01', pos, yaw, round(max(1.0, min(1.15, height / kit_size(B, 'street_lamp_01')[1])), 3))
        return
    c = (0.04, 0.045, 0.045, 1)
    lcyl(B, 'iron', F, 0, 0, 0, 0.2, 0.18, color=c, seg=10)
    lcyl(B, 'iron', F, 0, 0.18, 0, 0.16, 0.55, color=c, seg=10, rtop=0.1)
    lcyl(B, 'iron', F, 0, 0.73, 0, 0.075, height - 1.25, color=c, seg=8, rtop=0.055)
    lcyl(B, 'iron', F, 0, 0.9, 0, 0.11, 0.06, color=c, seg=8)
    top = height - 0.52
    lcyl(B, 'iron', F, 0, top, 0, 0.09, 0.08, color=c, seg=8)
    # lantern
    lcyl(B, 'iron', F, 0, top + 0.08, 0, 0.12, 0.06, color=c, seg=6)
    B.cylinder('glass', F.p(0, top + 0.14, 0), 0.13, 0.36, seg=6, color=(1, 1, 1, 0.9), mode='nb', caps=(False, False),
               radius_top=0.19)
    lcyl(B, 'flat', F, 0, top + 0.16, 0, 0.07, 0.3, color=(1.0, 0.85, 0.55, 0.3), seg=6)
    lcyl(B, 'iron', F, 0, top + 0.5, 0, 0.22, 0.14, color=c, seg=6, rtop=0.05, caps=(True, True))
    lcyl(B, 'iron', F, 0, top + 0.64, 0, 0.025, 0.12, color=c, seg=5)
    col_local(B, F, yaw, -0.12, 0.12, 0, height, -0.12, 0.12, 'metal', shoot=True)


def bench(B, pos, yaw, rng, **kw):
    F = pframe(pos, yaw)
    if kit_has(B, 'bench_park_01'):
        _scratch(bench, pos, yaw, rng, **kw)
        B.kitprop('bench_park_01', F.p(0.0, 0.0, -0.04), yaw)
        return
    wood = PAL.rgba(PAL.jitter((1.0, 0.85, 0.7), rng, 0.08))
    for x in (-0.75, 0.75):   # cast iron legs
        lbox(B, 'iron', F, x - 0.04, x + 0.04, 0.0, 0.43, -0.22, -0.16, IRON)
        lbox(B, 'iron', F, x - 0.04, x + 0.04, 0.0, 0.43, 0.16, 0.22, IRON)
        lbox(B, 'iron', F, x - 0.03, x + 0.03, 0.38, 0.43, -0.25, 0.25, IRON)
        ltube(B, 'iron', F, [(x, 0.43, -0.22), (x, 0.65, -0.3), (x, 0.85, -0.33)], 0.025)
    for i in range(4):   # seat slats
        z = -0.22 + i * 0.12
        lbox(B, 'wood', F, -0.9, 0.9, 0.43, 0.47, z, z + 0.095, wood)
    for i in range(3):   # back slats
        y = 0.55 + i * 0.11
        lbox(B, 'wood', F, -0.9, 0.9, y, y + 0.08, -0.31 - i * 0.012, -0.28 - i * 0.012, wood)
    col_local(B, F, yaw, -0.9, 0.9, 0, 0.5, -0.3, 0.25, 'wood', shoot=False)


def bollard(B, pos, yaw, rng, **kw):
    F = pframe(pos, yaw)
    if kit_has(B, 'bollard_iron_01'):
        _scratch(bollard, pos, yaw, rng, **kw)
        B.kitprop('bollard_iron_01', pos, yaw + (pos[0] * 1.7 + pos[2] * 0.9) % 6.28)   # la cinta y las abolladuras, giradas
        return
    c = (0.035, 0.035, 0.035, 1)
    lcyl(B, 'iron', F, 0, 0, 0, 0.09, 0.82, color=c, seg=8, rtop=0.075)
    lcyl(B, 'iron', F, 0, 0.6, 0, 0.095, 0.05, color=c, seg=8)
    lcyl(B, 'iron', F, 0, 0.82, 0, 0.085, 0.08, color=c, seg=8, rtop=0.04)
    col_local(B, F, yaw, -0.1, 0.1, 0, 0.9, -0.1, 0.1, 'metal', shoot=False)


# planter footprint (w, d) → env-kit shrub (vegetation agent, docs/requests/world.md §5): id, extra yaw
KIT_SHRUBS = {
    (1.6, 1.6): ('shrub_planter_16x16', 0.0), (2.2, 1.2): ('shrub_planter_22x12', 0.0),
    (2.4, 1.2): ('shrub_planter_24x12', 0.0), (1.2, 2.4): ('shrub_planter_24x12', math.pi / 2),
    (1.0, 1.0): ('shrub_planter_10x10', 0.0), (0.8, 0.8): ('shrub_planter_08x08', 0.0),
    (0.5, 1.5): ('shrub_planter_05x15', 0.0), (0.45, 0.45): ('shrub_pot_045', 0.0),
}


def planter(B, pos, yaw, rng, w=1.3, d=1.3, h=0.8, **kw):
    F = pframe(pos, yaw)
    c = PAL.rgba(PAL.jitter((0.95, 0.9, 0.82), rng, 0.04))
    lbox(B, 'stone_smooth', F, -w / 2, w / 2, 0.0, h, -d / 2, d / 2, c, faces='fkrl')
    t = 0.08
    lbox(B, 'stone_smooth', F, -w / 2 - 0.03, w / 2 + 0.03, h - 0.06, h + 0.02, -d / 2 - 0.03, d / 2 + 0.03, c,
         faces='fkrltb')
    lbox(B, 'dirt', F, -w / 2 + t, w / 2 - t, h - 0.12, h - 0.11, -d / 2 + t, d / 2 - t, (0.6, 0.5, 0.45, 1), faces='t')
    ks = KIT_SHRUBS.get((round(w, 2), round(d, 2)))
    # kit shrub: centre of the footprint, at the soil surface, same yaw (+90° for the rotated 1.2×2.4)
    if not (ks and B.kitprop(ks[0], F.p(0, h - 0.11, 0), yaw + ks[1] + rng.choice([0.0, math.pi]))):
        shrub(B, F.p(0, h - 0.1, 0), min(w, d) * 0.55, rng, height=rng.uniform(0.5, 0.9))
    col_local(B, F, yaw, -w / 2, w / 2, 0, h, -d / 2, d / 2, 'concrete', shoot=True)


def shrub(B, center, r, rng, height=0.7, kind=1, n=None):
    """Bush: cluster of crossed alpha cards with outward normals."""
    n = n or max(5, int(r * 14))
    col0 = kind * 0.25
    uvs = [(col0 + 0.004, 0.254), (col0 + 0.246, 0.254), (col0 + 0.246, 0.496), (col0 + 0.004, 0.496)]
    cx, cy, cz = center
    for i in range(n):
        a = rng.uniform(0, 2 * math.pi)
        rr = r * math.sqrt(rng.random()) * 0.8
        px, pz = cx + math.cos(a) * rr, cz + math.sin(a) * rr
        py = cy + rng.uniform(0.0, height * 0.6)
        s = rng.uniform(0.45, 0.8) * r
        b = rng.uniform(0, math.pi)
        dx, dz = math.cos(b) * s, math.sin(b) * s
        p = [(px - dx, py - s * 0.3, pz - dz), (px + dx, py - s * 0.3, pz + dz), (px + dx, py + s * 1.2, pz + dz),
             (px - dx, py + s * 1.2, pz - dz)]
        nrm = [v_norm(v_sub(q, (cx, cy - height * 0.4, cz))) for q in p]
        B.quad_uv('foliage', p, uvs, PAL.rgba(PAL.jitter((1, 1, 1), rng, 0.12)), 'nb', normals=nrm)


def dumpster(B, pos, yaw, rng, kind='green', **kw):
    """Spanish 1100 L street container (front loading), local front +Z."""
    F = pframe(pos, yaw)
    pid = DUMPSTER_KIT.get(kind, 'bin_container_green')
    if kit_has(B, pid):
        _scratch(dumpster, pos, yaw, rng, kind=kind, **kw)
        B.kitprop(pid, pos, yaw)
        return
    colors = {'green': (0.12, 0.3, 0.13), 'yellow': (0.75, 0.58, 0.06), 'blue': (0.08, 0.22, 0.5),
              'grey': (0.35, 0.36, 0.36), 'brown': (0.3, 0.2, 0.12)}
    c = PAL.rgba(PAL.jitter(colors.get(kind, colors['green']), rng, 0.06), 0.55)
    W, D = 1.37, 1.1
    lbox(B, 'plastic', F, -W / 2, W / 2, 0.22, 1.1, -D / 2, D / 2, c)
    # flared rim + lid (slightly open sometimes)
    lbox(B, 'plastic', F, -W / 2 - 0.04, W / 2 + 0.04, 1.06, 1.14, -D / 2 - 0.04, D / 2 + 0.04, c)
    lift = rng.choice([0.0, 0.0, 0.0, 0.12])
    lbox(B, 'plastic', F, -W / 2 - 0.02, W / 2 + 0.02, 1.14, 1.2 + lift, -D / 2 - 0.02, D / 2 + 0.02, c)
    # side ribs, pedal, wheels
    for x in (-W / 2 - 0.02, W / 2 - 0.02):
        lbox(B, 'plastic', F, x, x + 0.04, 0.3, 1.0, -0.2, 0.2, c)
    lbox(B, 'iron', F, -0.2, 0.2, 0.12, 0.17, D / 2, D / 2 + 0.18, IRON)
    for x in (-W / 2 + 0.15, W / 2 - 0.15):
        for z in (-D / 2 + 0.15, D / 2 - 0.15):
            fr = Frame(F.p(x - 0.03, 0.1, z), F.U, F.V, F.W)
            B.cylinder('plastic', fr.p(0, 0, 0), 0.1, 0.06, seg=8, color=(0.05, 0.05, 0.05, 0.6), mode='vc',
                       caps=(True, True), axis=F.U)
            lbox(B, 'iron', F, x - 0.04, x + 0.04, 0.12, 0.24, z - 0.04, z + 0.04, IRON)
    col_local(B, F, yaw, -W / 2 - 0.05, W / 2 + 0.05, 0, 1.2, -D / 2 - 0.05, D / 2 + 0.05, 'plastic', shoot=True)


def igloo(B, pos, yaw, rng, **kw):
    """Glass recycling igloo (green)."""
    F = pframe(pos, yaw)
    if kit_has(B, 'igloo_glass_01'):
        _scratch(igloo, pos, yaw, rng, **kw)
        B.kitprop('igloo_glass_01', pos, yaw)
        return
    c = PAL.rgba((0.1, 0.32, 0.12), 0.5)
    rings = [(0.0, 0.72), (0.5, 0.78), (1.0, 0.72), (1.35, 0.5), (1.55, 0.2)]
    for (y0, r0), (y1, r1) in zip(rings[:-1], rings[1:]):
        lcyl(B, 'plastic', F, 0, y0, 0, r0, y1 - y0, color=c, seg=12, rtop=r1, caps=(False, False))
    lcyl(B, 'plastic', F, 0, 1.55, 0, 0.2, 0.05, color=c, seg=12)
    col_local(B, F, yaw, -0.72, 0.72, 0, 1.5, -0.72, 0.72, 'plastic', shoot=True)


def trash_bin(B, pos, yaw, rng, **kw):
    F = pframe(pos, yaw)
    if kit_has(B, 'litter_bin_01'):
        _scratch(trash_bin, pos, yaw, rng, **kw)
        B.kitprop('litter_bin_01', F.p(0.0, 0.0, -0.25), yaw)        # pivote = pie del poste; la papelera cuelga a +Z
        return
    c = (0.12, 0.2, 0.14, 0.5)
    lcyl(B, 'iron', F, 0, 0, -0.25, 0.03, 0.95, color=IRON, seg=6)
    lcyl(B, 'plastic', F, 0, 0.45, -0.02, 0.2, 0.5, color=c, seg=10, caps=(True, False), rtop=0.21, inner=True)


def table_set(B, pos, yaw, rng, chairs=4, **kw):
    """Bar terrace table + chairs (aluminium bistro set)."""
    F = pframe(pos, yaw)
    if kit_has(B, 'terrace_table_01', 'terrace_chair_01'):
        # mismas tiradas que el juego procedural: color del tablero; giro; por silla ángulo, distancia, giro y colores
        rng.choice(range(3))
        a0 = rng.uniform(0, 0.4)
        B.kitprop('terrace_table_01', pos, yaw)
        for i in range(chairs):
            a = a0 + i * 2 * math.pi / chairs + rng.uniform(-0.25, 0.25)
            r = rng.uniform(0.58, 0.75)
            cp = F.p(math.sin(a) * r, 0, math.cos(a) * r)
            cy = yaw + a + math.pi + rng.uniform(-0.3, 0.3)
            rng.random()
            rng.choice(range(3))
            # las sillas de terraza nunca tuvieron colisión: siguen sin ella (los pasos entre mesas no cambian)
            B.kitprop('terrace_chair_01', cp, cy, nocol=True)
        return
    alu = (0.55, 0.56, 0.57, 0.35)
    top = PAL.rgba(rng.choice([(0.85, 0.82, 0.75), (0.25, 0.25, 0.26), (0.6, 0.3, 0.18)]), 0.3)
    lcyl(B, 'paint', F, 0, 0.72, 0, 0.36, 0.03, color=top, seg=16, caps=(True, True))
    lcyl(B, 'paint', F, 0, 0.7, 0, 0.37, 0.02, color=alu, seg=16, caps=(True, False))      # aluminium edge band
    lcyl(B, 'paint', F, 0, 0.04, 0, 0.035, 0.66, color=alu, seg=8)
    for a in (0.0, math.pi / 2):     # cross base
        c_, s_ = math.cos(a), math.sin(a)
        ltube(B, 'paint', F, [(-0.26 * c_, 0.025, -0.26 * s_), (0.26 * c_, 0.025, 0.26 * s_)], 0.018, color=alu, seg=5)
    a0 = rng.uniform(0, 0.4)
    for i in range(chairs):
        a = a0 + i * 2 * math.pi / chairs + rng.uniform(-0.25, 0.25)
        r = rng.uniform(0.58, 0.75)
        cp = F.p(math.sin(a) * r, 0, math.cos(a) * r)
        chair(B, cp, yaw + a + math.pi + rng.uniform(-0.3, 0.3), rng)
    col_local(B, F, yaw, -0.36, 0.36, 0, 0.75, -0.36, 0.36, 'metal', shoot=False)


WOOD_TONES = [(0.3, 0.17, 0.09), (0.42, 0.26, 0.14), (0.2, 0.11, 0.06)]       # nogal, roble envejecido, wengué
ENAMEL_C = [(0.05, 0.05, 0.055), (0.07, 0.16, 0.1), (0.3, 0.07, 0.05)]


def bar_table_set(B, pos, yaw, rng, chairs=4, **kw):
    """Mesa de bar con sus sillas (dentro del bar): tablero redondo de madera barnizada con canto y cercos
    ('varnish'), pie de fundición pintado con roces ('enamel': columna, plato y cuatro patas con tacos) y sillas de
    madera con patas de tubo pintado. Consume el azar igual que table_set (no mueve el resto del bar)."""
    F = pframe(pos, yaw)
    tone = rng.choice(range(3))
    dr = PAL.rng_for('bar_table', round(pos[0], 2), round(pos[2], 2))
    top = PAL.rgba(PAL.jitter(WOOD_TONES[tone], dr, 0.08), 1.0)
    blk = (0.05, 0.05, 0.055, 0.75)
    lcyl(B, 'varnish', F, 0, 0.715, 0, 0.36, 0.035, color=top, seg=24, caps=(True, True))
    lcyl(B, 'varnish', F, 0, 0.7, 0, 0.33, 0.015, color=(top[0] * 0.8, top[1] * 0.8, top[2] * 0.8, 1.0), seg=16, caps=(True, False))
    lcyl(B, 'enamel', F, 0, 0.68, 0, 0.13, 0.02, color=blk, seg=12, caps=(True, True))                  # plato
    lcyl(B, 'enamel', F, 0, 0.06, 0, 0.032, 0.62, color=blk, seg=10)                                     # columna
    lcyl(B, 'enamel', F, 0, 0.02, 0, 0.06, 0.06, color=blk, seg=10, caps=(False, True), rtop=0.035)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        c_, s_ = math.cos(a), math.sin(a)
        ltube(B, 'enamel', F, [(0.04 * c_, 0.06, 0.04 * s_), (0.18 * c_, 0.035, 0.18 * s_), (0.29 * c_, 0.025, 0.29 * s_)],
              0.017, color=blk, seg=6)
        lcyl(B, 'plastic', F, 0.29 * c_, 0.0, 0.29 * s_, 0.022, 0.012, color=(0.05, 0.05, 0.05, 0.6), seg=8)     # taco
    a0 = rng.uniform(0, 0.4)
    for i in range(chairs):
        a = a0 + i * 2 * math.pi / chairs + rng.uniform(-0.25, 0.25)
        r = rng.uniform(0.58, 0.75)
        cp = F.p(math.sin(a) * r, 0, math.cos(a) * r)
        bar_chair(B, cp, yaw + a + math.pi + rng.uniform(-0.3, 0.3), rng, dr)
    col_local(B, F, yaw, -0.36, 0.36, 0, 0.75, -0.36, 0.36, 'wood', shoot=False)


def bar_chair(B, pos, yaw, rng, dr):
    """Silla de bar: asiento y respaldo de madera barnizada, patas y bastidor de tubo pintado con roces.
    Frente = +Z. Consume el azar como chair()."""
    F = pframe(pos, yaw)
    v = rng.random()
    tone = rng.choice(range(3))
    fc = ENAMEL_C[0] if v < 0.6 else ENAMEL_C[1 + int(v * 10) % 2]
    frame_c = (fc[0], fc[1], fc[2], dr.uniform(0.45, 0.95))
    wc = PAL.rgba(PAL.jitter(WOOD_TONES[tone], dr, 0.08), 1.0)
    r = 0.012
    ys = 0.45
    for x in (-0.19, 0.19):
        ltube(B, 'enamel', F, [(x * 1.03, 0.0, 0.2), (x, ys - 0.02, 0.18)], r, color=frame_c, seg=6)
        ltube(B, 'enamel', F, [(x * 1.03, 0.0, -0.22), (x, ys - 0.02, -0.18), (x * 0.97, 0.9, -0.25)], r, color=frame_c, seg=6)
        lcyl(B, 'plastic', F, x * 1.03, 0.0, 0.2, 0.013, 0.01, color=(0.04, 0.04, 0.04, 0.6), seg=6)
        lcyl(B, 'plastic', F, x * 1.03, 0.0, -0.22, 0.013, 0.01, color=(0.04, 0.04, 0.04, 0.6), seg=6)
        ltube(B, 'enamel', F, [(x, 0.17, 0.19), (x, 0.17, -0.2)], r * 0.8, color=frame_c, seg=5)          # travesaño
    ltube(B, 'enamel', F, [(-0.19, ys - 0.02, 0.18), (0.19, ys - 0.02, 0.18)], r, color=frame_c, seg=6)
    ltube(B, 'enamel', F, [(-0.19, ys - 0.02, -0.18), (0.19, ys - 0.02, -0.18)], r, color=frame_c, seg=6)
    ltube(B, 'enamel', F, [(-0.195, 0.24, -0.2), (0.195, 0.24, -0.2)], r * 0.8, color=frame_c, seg=5)
    # asiento: tablero de 2,2 cm con el canto delantero redondeado (dos piezas) y respaldo de dos tablas curvas
    lbox(B, 'varnish', F, -0.205, 0.205, ys - 0.008, ys + 0.014, -0.2, 0.17, wc, faces='fkrltb')
    B.cylinder('varnish', F.p(-0.205, ys + 0.003, 0.17), 0.011, 0.41, seg=8, color=wc, mode='vc', caps=(True, True), axis=F.U)
    for k, (y, hh) in enumerate(((0.66, 0.06), (0.8, 0.09))):
        z = -0.19 - (y - ys) * 0.2
        for j in range(4):                                                # tabla curva: 4 tramos
            xa, xb = -0.2 + j * 0.1, -0.2 + (j + 1) * 0.1
            za = z + 0.02 * (1 - ((xa + xb) / 2 / 0.2) ** 2)
            lbox(B, 'varnish', F, xa, xb, y - hh / 2, y + hh / 2, za - 0.009, za + 0.009, wc,
                 faces='fktb' + ('l' if j == 0 else '') + ('r' if j == 3 else ''))


def chair(B, pos, yaw, rng):
    """Aluminium terrace chair (silla de terraza): tubular frame, slatted seat and back. Front = +Z."""
    F = pframe(pos, yaw)
    v = rng.random()
    frame_c = PAL.rgba((0.6, 0.61, 0.63) if v < 0.6 else (0.16, 0.16, 0.17), 0.32)
    slat_c = PAL.rgba(rng.choice([(0.62, 0.63, 0.65), (0.45, 0.3, 0.18), (0.2, 0.2, 0.21)]), 0.4)
    r = 0.011
    ys = 0.45
    # front legs, back legs rising into the backrest posts (slight recline)
    for x in (-0.2, 0.2):
        ltube(B, 'paint', F, [(x * 1.04, 0.0, 0.21), (x, ys, 0.19)], r, color=frame_c, seg=5)
        ltube(B, 'paint', F, [(x * 1.04, 0.0, -0.23), (x, ys, -0.19), (x * 0.95, 0.88, -0.27)], r, color=frame_c, seg=5)
        # armrest loop
        ltube(B, 'paint', F, [(x, ys, 0.17), (x * 1.05, 0.66, 0.12), (x * 1.02, 0.67, -0.2)], r * 0.9, color=frame_c, seg=5)
    # seat frame
    ltube(B, 'paint', F, [(-0.2, ys, 0.19), (0.2, ys, 0.19)], r, color=frame_c, seg=5)
    ltube(B, 'paint', F, [(-0.2, ys, -0.19), (0.2, ys, -0.19)], r, color=frame_c, seg=5)
    # seat slats
    for k in range(5):
        z = -0.16 + k * 0.08
        lbox(B, 'paint', F, -0.2, 0.2, ys + 0.004, ys + 0.016, z - 0.03, z + 0.03, slat_c, faces='fktbrl')
    # back slats (follow the recline)
    for k, y in enumerate((0.6, 0.71, 0.82)):
        z = -0.19 - (y - ys) * 0.19
        lbox(B, 'paint', F, -0.19, 0.19, y - 0.035, y + 0.035, z - 0.008, z + 0.006, slat_c, faces='fktbrl')
    # stretcher
    ltube(B, 'paint', F, [(-0.205, 0.16, 0.2), (-0.205, 0.16, -0.21)], r * 0.8, color=frame_c, seg=4)
    ltube(B, 'paint', F, [(0.205, 0.16, 0.2), (0.205, 0.16, -0.21)], r * 0.8, color=frame_c, seg=4)


def parasol(B, pos, yaw, rng, r=1.5, h=2.45, row=None, **kw):
    F = pframe(pos, yaw)
    OBSTACLES.append(('parasol', (pos[0], pos[1] + h - 0.25, pos[2]), r))
    ltube(B, 'paint', F, [(0, 0, 0), (0, h + 0.1, 0)], 0.025, color=(0.85, 0.85, 0.82, 0.4))
    lcyl(B, 'concrete', F, 0, 0, 0, 0.25, 0.08, color=(0.4, 0.4, 0.4, 1), seg=8)
    row = row if row is not None else 2
    n = 8
    v0 = row / PAL.AWNING_ROWS
    v1 = (row + 0.86) / PAL.AWNING_ROWS
    apex = (0.0, h + 0.05, 0.0)
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        p0 = (math.cos(a0) * r, h - 0.42, math.sin(a0) * r)
        p1 = (math.cos(a1) * r, h - 0.42, math.sin(a1) * r)
        L = 2 * r * math.sin(math.pi / n)
        B.quad_uv('fabric', [F.p(*p1), F.p(*p0), F.p(*apex)], [(0, v0), (L, v0), (L / 2, v1)], (1, 1, 1, 1), 'vc')
        # valance
        vv0, vv1 = (row + 0.88) / PAL.AWNING_ROWS, (row + 0.995) / PAL.AWNING_ROWS
        B.quad_uv('fabric', [F.p(p1[0], p1[1] - 0.2, p1[2]), F.p(p0[0], p0[1] - 0.2, p0[2]), F.p(*p0), F.p(*p1)],
                  [(0, vv0), (L, vv0), (L, vv1), (0, vv1)], (1, 1, 1, 1), 'vc')
    col_local(B, F, yaw, -0.05, 0.05, 0, h, -0.05, 0.05, 'metal', shoot=False)


OBSTACLES = []      # (kind, centre, radius): foliage canopies / parasols, for camera checks
AUDIO = []          # (sound, position, volume, radius): positional ambience emitters (world.audioEmitters)


def kit_tree(B, pos, yaw, rng, height=None):
    """Orange tree from the env kit (with its granite pit; COL = trunk only). Returns False if missing."""
    ids = [i for i in ('orange_tree_01', 'orange_tree_02', 'orange_tree_03') if i in B.kit]
    if not ids:
        return False
    if height:   # the closest model to the wanted height, then a ±10 % scale
        pid = min(ids, key=lambda i: abs(B.kit[i]['size'][1] - height) + rng.uniform(0, 0.4))
    else:
        pid = rng.choice([i for i in ids if i != 'orange_tree_03'] or ids)
    size = B.kit[pid]['size']
    sc = max(0.9, min(1.1, (height / size[1]) if height else rng.uniform(0.92, 1.08)))
    B.kitprop(pid, pos, yaw, sc)
    cy = size[1] * sc * 0.62
    cr = max(size[0], size[2]) * sc * 0.45
    cc = (pos[0], pos[1] + cy, pos[2])
    B.probes.append(cc)
    OBSTACLES.append(('tree', cc, cr * 1.05))
    return True


def tree(B, pos, yaw, rng, kind='orange', height=None, pit=True, **kw):
    """Mediterranean street tree (orange tree / generic): bark trunk + alpha-card canopy."""
    if kind == 'orange' and kit_tree(B, pos, yaw, rng, height):
        return
    F = pframe(pos, yaw)
    h = height or rng.uniform(3.6, 4.4)
    trunk_h = h * rng.uniform(0.36, 0.44)
    bark = PAL.rgba(PAL.jitter((1.0, 1.0, 1.0), rng, 0.1))
    lean = (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15))
    pts = [(0, 0, 0), (lean[0] * 0.3, trunk_h * 0.5, lean[1] * 0.3), (lean[0], trunk_h, lean[1])]
    B.tube('bark', [F.p(*p) for p in pts], 0.11, seg=7, color=bark, mode='vc')
    # main branches
    top = F.p(lean[0], trunk_h, lean[1])
    cr = h * rng.uniform(0.38, 0.44)       # canopy radius
    cy = trunk_h + cr * 0.75
    cc = v_add(F.O, (lean[0], cy, lean[1]))
    for i in range(4):
        a = rng.uniform(0, 2 * math.pi)
        e = (top[0] + math.cos(a) * cr * 0.55, top[1] + cr * rng.uniform(0.5, 0.9), top[2] + math.sin(a) * cr * 0.55)
        B.tube('bark', [top, e], 0.05, seg=5, color=bark, mode='vc')
    # canopy cards (column 3 = dense leaves with oranges, rows: 0 top half / 1 bottom half)
    n = int(cr * cr * 16)
    col0 = 0.0 if kind == 'orange' else 0.5
    for i in range(n):
        # point inside a flattened ellipsoid (cards: column pair 0-1 orange tree, 2-3 olive; rows 2-3)
        while True:
            x, y, z = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)
            if x * x + y * y + z * z <= 1:
                break
        p = (cc[0] + x * cr, cc[1] + y * cr * 0.78, cc[2] + z * cr)
        s = rng.uniform(0.75, 1.1) * cr * 0.85
        b = rng.uniform(0, math.pi)
        tilt = rng.uniform(-0.6, 0.6)
        dx, dz = math.cos(b) * s * 0.5, math.sin(b) * s * 0.5
        up = (math.sin(tilt) * math.cos(b + 1.57) * s, s * math.cos(tilt), math.sin(tilt) * math.sin(b + 1.57) * s)
        q = [(p[0] - dx - up[0] * 0.5, p[1] - up[1] * 0.5, p[2] - dz - up[2] * 0.5),
             (p[0] + dx - up[0] * 0.5, p[1] - up[1] * 0.5, p[2] + dz - up[2] * 0.5),
             (p[0] + dx + up[0] * 0.5, p[1] + up[1] * 0.5, p[2] + dz + up[2] * 0.5),
             (p[0] - dx + up[0] * 0.5, p[1] + up[1] * 0.5, p[2] - dz + up[2] * 0.5)]
        cu = col0 + 0.25 * rng.randrange(2)
        cv = 0.5 + 0.25 * rng.randrange(2)
        uvs = [(cu + 0.004, cv + 0.004), (cu + 0.246, cv + 0.004), (cu + 0.246, cv + 0.246), (cu + 0.004, cv + 0.246)]
        nrm = [v_norm(v_sub(qq, (cc[0], cc[1] - cr * 0.5, cc[2]))) for qq in q]
        B.quad_uv('foliage', q, uvs, PAL.rgba(PAL.jitter((1, 1, 1), rng, 0.1)), 'nb', normals=nrm)
    if pit:
        tree_pit(B, pos, yaw, rng)
    col_local(B, F, yaw, -0.13, 0.13, 0, trunk_h + 0.3, -0.13, 0.13, 'wood', shoot=True)
    B.probes.append((cc[0], cc[1], cc[2]))
    OBSTACLES.append(('tree', (cc[0], cc[1], cc[2]), cr * 1.05))


def tree_pit(B, pos, yaw, rng, s=1.2):
    F = pframe(pos, yaw)
    lbox(B, 'curb', F, -s / 2 - 0.08, s / 2 + 0.08, -0.02, 0.025, -s / 2 - 0.08, s / 2 + 0.08, (0.9, 0.9, 0.9, 1),
         faces='frltk')
    lbox(B, 'dirt', F, -s / 2, s / 2, 0.0, 0.03, -s / 2, s / 2, (0.55, 0.45, 0.35, 1), faces='t')


# ---------------------------------------------------------------------------- bar counter dressing
STEEL = (0.62, 0.62, 0.64, 0.16)      # acero inoxidable pulido (COLOR_0 del material 'steel': F0 + rugosidad)
CHROME = (0.9, 0.9, 0.92, 0.06)
BLACK = (0.02, 0.02, 0.022, 0.35)     # baquelita / plástico negro ('flat': color + rugosidad)
CERAMIC = (0.84, 0.83, 0.79, 0.12)


def espresso_machine(B, pos, yaw, rng, color=(0.42, 0.035, 0.03, 0.22), **kw):
    """Cafetera de dos grupos sobre la barra: cuerpo de acero, laterales esmaltados, grupos y portafiltros
    (frente = +Z local, hacia el camarero), bandeja de goteo con rejilla, lanzas de vapor, manómetro,
    calientatazas arriba con barandilla y tazas boca abajo. pos = centro de la base sobre la encimera."""
    F = pframe(pos, yaw)
    W2, Z0, Z1, H = 0.39, -0.25, 0.18, 0.42
    for x in (-W2 + 0.04, W2 - 0.04):
        for z in (Z0 + 0.04, Z1 - 0.02):
            lcyl(B, 'steel', F, x, 0.0, z, 0.018, 0.03, color=STEEL, seg=8, caps=(False, True))
    lbox(B, 'steel', F, -W2, W2, 0.03, H, Z0, Z1, STEEL)                                 # cuerpo
    lbox(B, 'flat', F, -W2 - 0.006, -W2, 0.07, H - 0.04, Z0 + 0.03, Z1 - 0.03, color, faces='lfktb')   # laterales
    lbox(B, 'flat', F, W2, W2 + 0.006, 0.07, H - 0.04, Z0 + 0.03, Z1 - 0.03, color, faces='rfktb')
    lbox(B, 'steel', F, -W2 + 0.01, W2 - 0.01, H - 0.09, H - 0.075, Z1, Z1 + 0.006, CHROME, faces='ftb')   # moldura
    lbox(B, 'steel', F, -W2 + 0.01, W2 - 0.01, H - 0.09, H - 0.075, Z0 - 0.006, Z0, CHROME, faces='ktb')
    # bandeja de goteo con rejilla (listones)
    lbox(B, 'steel', F, -W2 + 0.05, W2 - 0.05, 0.03, 0.07, Z1, Z1 + 0.13, STEEL, faces='frlt')
    for i in range(9):
        x = -W2 + 0.08 + i * (2 * W2 - 0.16) / 8
        lbox(B, 'flat', F, x - 0.006, x + 0.006, 0.07, 0.071, Z1 + 0.01, Z1 + 0.12, (0.05, 0.05, 0.05, 0.5), faces='t')
    # grupos + portafiltros (mango negro hacia el camarero)
    for gx in (-0.17, 0.17):
        lcyl(B, 'steel', F, gx, 0.215, Z1 + 0.05, 0.05, 0.085, color=CHROME, seg=12, caps=(True, False))
        lbox(B, 'steel', F, gx - 0.04, gx + 0.04, 0.27, 0.3, Z1, Z1 + 0.06, CHROME, faces='frlb')
        lcyl(B, 'steel', F, gx, 0.17, Z1 + 0.05, 0.047, 0.045, color=STEEL, seg=12, caps=(True, False))
        ltube(B, 'flat', F, [(gx, 0.19, Z1 + 0.09), (gx + 0.015, 0.175, Z1 + 0.27)], 0.016, color=BLACK, seg=8)
        lcyl(B, 'flat', F, gx, 0.07, Z1 + 0.05, 0.034, 0.055, color=CERAMIC, seg=10, caps=(False, False), rtop=0.04)
    # manómetro y botonera en el frente
    gp = F.p(0.0, 0.335, Z1)
    B.cylinder('steel', gp, 0.04, 0.012, seg=14, color=CHROME, mode='vc', axis=F.W, caps=(False, True))
    B.cylinder('flat', F.p(0.0, 0.335, Z1 + 0.012), 0.032, 0.002, seg=14, color=(0.8, 0.79, 0.74, 0.1), mode='vc',
               axis=F.W, caps=(False, True))
    for gx in (-0.17, 0.17):
        for i in range(4):
            bx = gx - 0.045 + i * 0.03
            lbox(B, 'flat', F, bx - 0.01, bx + 0.01, 0.34, 0.355, Z1, Z1 + 0.008, BLACK, faces='frlt')
    # lanzas de vapor y agua caliente
    for sx in (-1, 1):
        x = sx * (W2 - 0.05)
        ltube(B, 'steel', F, [(x, 0.3, Z1), (x, 0.3, Z1 + 0.05), (x + sx * 0.03, 0.1, Z1 + 0.09)], 0.006, color=CHROME, seg=6)
        lcyl(B, 'flat', F, x, 0.3, Z1 + 0.01, 0.018, 0.05, color=BLACK, seg=8, caps=(True, True))
    # calientatazas: bandeja, barandilla y tazas boca abajo
    lbox(B, 'steel', F, -W2 + 0.02, W2 - 0.02, H, H + 0.012, Z0 + 0.02, Z1 - 0.02, STEEL, faces='frltk')
    rail = [(-W2 + 0.03, H + 0.06, Z0 + 0.03), (W2 - 0.03, H + 0.06, Z0 + 0.03), (W2 - 0.03, H + 0.06, Z1 - 0.03),
            (-W2 + 0.03, H + 0.06, Z1 - 0.03), (-W2 + 0.03, H + 0.06, Z0 + 0.03)]
    ltube(B, 'steel', F, rail, 0.006, color=CHROME, seg=6)
    for (x, z) in ((-W2 + 0.03, Z0 + 0.03), (W2 - 0.03, Z0 + 0.03), (W2 - 0.03, Z1 - 0.03), (-W2 + 0.03, Z1 - 0.03)):
        ltube(B, 'steel', F, [(x, H, z), (x, H + 0.06, z)], 0.005, color=CHROME, seg=5)
    n = 0
    for row in (-0.12, -0.02, 0.08):
        for i in range(4 if row != 0.08 else 3):
            x = -0.27 + i * 0.16 + rng.uniform(-0.015, 0.015) + (0.08 if row == -0.02 else 0.0)
            lcyl(B, 'flat', F, x, H + 0.012, row + rng.uniform(-0.01, 0.01), 0.038, 0.055, color=CERAMIC, seg=10,
                 caps=(False, True), rtop=0.03)
            n += 1


def coffee_grinder(B, pos, yaw, rng, **kw):
    """Molinillo de café: base negra, cuerpo de aluminio y tolva con grano."""
    F = pframe(pos, yaw)
    lbox(B, 'flat', F, -0.09, 0.09, 0.0, 0.06, -0.11, 0.11, BLACK)
    lbox(B, 'steel', F, -0.07, 0.07, 0.06, 0.3, -0.08, 0.07, (0.7, 0.7, 0.72, 0.3))
    lbox(B, 'flat', F, -0.05, 0.05, 0.11, 0.13, 0.07, 0.13, BLACK, faces='frltb')               # boca de salida
    lcyl(B, 'flat', F, 0.0, 0.3, 0.0, 0.05, 0.1, color=(0.045, 0.026, 0.016, 0.45), seg=12, caps=(False, False), rtop=0.066)  # grano
    lcyl(B, 'flat', F, 0.0, 0.4, 0.0, 0.066, 0.06, color=(0.09, 0.09, 0.095, 0.06), seg=12, caps=(False, False), rtop=0.074)  # tolva
    lcyl(B, 'flat', F, 0.0, 0.46, 0.0, 0.078, 0.02, color=BLACK, seg=12, caps=(False, True))


def cup_on_saucer(B, pos, rng, coffee=True):
    x, y, z = pos
    B.cylinder('flat', (x, y, z), 0.068, 0.008, seg=12, color=CERAMIC, mode='vc', caps=(False, True), radius_top=0.072)
    B.cylinder('flat', (x, y + 0.008, z), 0.028, 0.052, seg=10, color=CERAMIC, mode='vc', caps=(True, False), radius_top=0.04)
    if coffee:
        B.cylinder('flat', (x, y + 0.052, z), 0.037, 0.0, seg=10, color=(0.11, 0.055, 0.025, 0.12), mode='vc', caps=(False, True))
    B.tube('flat', [(x + 0.04, y + 0.048, z), (x + 0.058, y + 0.04, z), (x + 0.042, y + 0.022, z)], 0.005, seg=4,
           color=CERAMIC, mode='vc')


def beer_tower(B, pos, yaw, rng, taps=3, **kw):
    """Columna de grifos de cerveza (cromo) con mandos negros y bandeja de goteo."""
    F = pframe(pos, yaw)
    w = 0.14 * taps
    lbox(B, 'steel', F, -w / 2 - 0.04, w / 2 + 0.04, 0.0, 0.025, 0.02, 0.2, STEEL)                # bandeja
    lbox(B, 'steel', F, -w / 2, w / 2, 0.0, 0.36, -0.06, 0.02, CHROME)                            # columna
    lbox(B, 'flat', F, -w / 2 + 0.02, w / 2 - 0.02, 0.23, 0.31, 0.02, 0.024, (0.55, 0.38, 0.06, 0.3), faces='f')  # placa
    for i in range(taps):
        x = -w / 2 + 0.07 + i * 0.14
        ltube(B, 'steel', F, [(x, 0.3, 0.0), (x, 0.3, 0.09), (x, 0.24, 0.11)], 0.012, color=CHROME, seg=8)
        ltube(B, 'flat', F, [(x, 0.31, 0.085), (x, 0.43, 0.075)], 0.011, color=BLACK, seg=6)
        lcyl(B, 'flat', F, x, 0.43, 0.075, 0.016, 0.03, color=BLACK, seg=8, caps=(False, True))



def cash_register(B, pos, yaw, rng, **kw):
    """Caja registradora (frente = +Z local, hacia el camarero): cajón de monedas con su junta y cerradura, teclado
    inclinado 14° con 6 x 5 teclas, visor del camarero, visor del cliente en su mástil (hacia -Z) e impresora con
    el tique asomando. pos = centro de la base sobre la encimera. Ocupa 0,42 x 0,38 x 0,4 m."""
    F = pframe(pos, yaw)
    body = (0.74, 0.73, 0.68, 0.38)          # plástico beis
    dark = (0.05, 0.05, 0.055, 0.42)
    vfd = (0.25, 1.0, 0.72, 0.012)           # visor fluorescente (emisivo tenue)
    lbox(B, 'flat', F, -0.21, 0.21, 0.0, 0.1, -0.2, 0.2, dark)                                       # cajón
    lbox(B, 'flat', F, -0.19, 0.19, 0.047, 0.053, 0.2, 0.203, (0.01, 0.01, 0.01, 0.6), faces='f')    # junta
    B.cylinder('steel', F.p(0.15, 0.075, 0.2), 0.008, 0.005, seg=8, color=CHROME, mode='vc', axis=F.W,
               caps=(False, True))                                                                 # cerradura
    lbox(B, 'flat', F, -0.2, 0.2, 0.1, 0.19, -0.2, -0.02, body)                                      # cuerpo trasero
    # teclado inclinado: marco K con V' = normal del teclado (sube hacia atrás)
    a = math.radians(14.0)
    ca, sa = math.cos(a), math.sin(a)
    Vt = tuple(F.V[i] * ca + F.W[i] * sa for i in range(3))
    Wt = tuple(F.W[i] * ca - F.V[i] * sa for i in range(3))
    K = Frame(F.p(0.0, 0.1, 0.2), F.U, Vt, Wt)
    lbox(B, 'flat', K, -0.19, 0.19, 0.0, 0.025, -0.235, 0.0, body, faces='fkrlt')
    for sx, order in ((-0.19, (0, 2, 1)), (0.19, (0, 1, 2))):          # costados del hueco bajo el teclado
        tri = [F.p(sx, 0.1, 0.2), F.p(sx, 0.1, -0.02), K.p(sx, 0.0, -0.235)]
        B.poly('flat', [tri[i] for i in order], body, 'vc')
    for i in range(6):
        for j in range(5):
            x, z = -0.1375 + i * 0.055, -0.19 + j * 0.04
            c = (0.84, 0.83, 0.79, 0.35) if i < 4 else (0.34, 0.35, 0.37, 0.4)
            if i == 5 and j == 4:
                c = (0.55, 0.07, 0.05, 0.35)                                   # TOTAL
            elif i == 4 and j == 4:
                c = (0.12, 0.22, 0.42, 0.35)
            lbox(B, 'flat', K, x - 0.017, x + 0.017, 0.025, 0.036, z - 0.016, z + 0.016, c, faces='fkrlt')
    # visor del camarero y del cliente, impresora con el tique
    lbox(B, 'flat', F, -0.07, 0.07, 0.19, 0.235, -0.13, -0.07, dark)
    lbox(B, 'emit', F, -0.06, 0.06, 0.197, 0.228, -0.07, -0.068, vfd, mode='nb', faces='f')
    ltube(B, 'flat', F, [(-0.15, 0.19, -0.16), (-0.15, 0.33, -0.16)], 0.012, color=dark, seg=6)
    lbox(B, 'flat', F, -0.23, -0.07, 0.33, 0.385, -0.18, -0.145, dark)
    lbox(B, 'emit', F, -0.22, -0.08, 0.338, 0.377, -0.182, -0.18, vfd, mode='nb', faces='k')
    lbox(B, 'flat', F, 0.08, 0.195, 0.19, 0.215, -0.19, -0.035, (0.2, 0.2, 0.21, 0.45), faces='fkrlt')
    lbox(B, 'flat', F, 0.11, 0.165, 0.215, 0.262, -0.113, -0.111, (0.9, 0.89, 0.85, 0.6), faces='fkt')


# ---------------------------------------------------------------------------- larger structures
def fountain(B, pos, yaw, rng, r=3.1, **kw):
    """Octagonal stone fountain with a two-tier central column."""
    F = pframe(pos, yaw)
    AUDIO.append(('amb.fountain', (pos[0], pos[1] + 0.9, pos[2]), 1.0, None))
    stone = PAL.rgba((0.98, 0.94, 0.86))
    n = 8
    rim_h, rim_t = 0.58, 0.38
    ro = r / math.cos(math.pi / n)
    ri = (r - rim_t) / math.cos(math.pi / n)
    pts_o = [(math.cos(2 * math.pi * (i + 0.5) / n) * ro, math.sin(2 * math.pi * (i + 0.5) / n) * ro) for i in range(n)]
    pts_i = [(math.cos(2 * math.pi * (i + 0.5) / n) * ri, math.sin(2 * math.pi * (i + 0.5) / n) * ri) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        (ax, az), (bx, bz) = pts_o[i], pts_o[j]
        (cx, cz), (dx, dz) = pts_i[i], pts_i[j]
        # outer wall (faces outward), inner wall (faces inward), top
        B.poly('stone_smooth', [F.p(bx, 0, bz), F.p(ax, 0, az), F.p(ax, rim_h, az), F.p(bx, rim_h, bz)], stone, 'lm')
        # pared interior: mojada y verdosa bajo el agua (se ve a través de ella), seca por encima
        wl = rim_h - 0.12
        B.poly('stone_smooth', [F.p(cx, 0.1, cz), F.p(dx, 0.1, dz), F.p(dx, wl, dz), F.p(cx, wl, cz)], (0.4, 0.45, 0.34, 1), 'vc')
        B.poly('stone_smooth', [F.p(cx, wl, cz), F.p(dx, wl, dz), F.p(dx, rim_h, dz), F.p(cx, rim_h, cz)], stone, 'vc')
        B.poly('stone_smooth', [F.p(ax, rim_h, az), F.p(cx, rim_h, cz), F.p(dx, rim_h, dz), F.p(bx, rim_h, bz)], stone, 'vc')
        # moulded lip
        lo = 1.06
        B.poly('stone_smooth', [F.p(bx * lo, rim_h - 0.08, bz * lo), F.p(ax * lo, rim_h - 0.08, az * lo), F.p(ax * lo, rim_h, az * lo),
                                F.p(bx * lo, rim_h, bz * lo)], stone, 'vc')
        B.poly('stone_smooth', [F.p(ax * lo, rim_h, az * lo), F.p(ax, rim_h, az), F.p(bx, rim_h, bz), F.p(bx * lo, rim_h, bz * lo)], stone, 'vc')
        B.poly('stone_smooth', [F.p(ax, rim_h - 0.08, az), F.p(ax * lo, rim_h - 0.08, az * lo), F.p(bx * lo, rim_h - 0.08, bz * lo),
                                F.p(bx, rim_h - 0.08, bz)], stone, 'vc')
    # basin floor + water
    B.poly('stone_smooth', [F.p(x, 0.1, z) for (x, z) in reversed(pts_i)], (0.34, 0.4, 0.29, 1), 'vc')   # fondo mojado con verdín
    B.poly('water', [F.p(x, rim_h - 0.12, z) for (x, z) in reversed(pts_i)], (1, 1, 1, rim_h - 0.22), 'nb')   # COLOR_0.a = profundidad (src/world/water.js)
    # central column + bowls
    lcyl(B, 'stone_smooth', F, 0, 0.1, 0, 0.55, 0.35, color=(0.4, 0.45, 0.34, 1), seg=8, mode='vc')   # pie, bajo el agua
    lcyl(B, 'stone_smooth', F, 0, 0.45, 0, 0.3, 0.95, color=stone, seg=8, mode='vc', rtop=0.22)
    lcyl(B, 'stone_smooth', F, 0, 1.4, 0, 0.25, 0.22, color=stone, seg=12, mode='vc', rtop=1.05, caps=(True, False))
    lcyl(B, 'stone_smooth', F, 0, 1.62, 0, 1.05, 0.1, color=stone, seg=12, mode='vc', rtop=1.05, caps=(False, False), inner=True)
    ring = [(math.cos(2 * math.pi * i / 12) * 1.04, math.sin(2 * math.pi * i / 12) * 1.04) for i in range(12)]
    B.poly('stone_smooth', [F.p(x, 1.62, z) for (x, z) in reversed(ring)], (0.4, 0.45, 0.34, 1), 'vc')    # fondo de la taza
    B.cylinder('water', F.p(0, 1.66, 0), 0.98, 0.0, seg=12, color=(1, 1, 1, 0.06), mode='nb', caps=(False, True))
    lcyl(B, 'stone_smooth', F, 0, 1.6, 0, 0.16, 0.75, color=stone, seg=8, mode='vc', rtop=0.12)
    lcyl(B, 'stone_smooth', F, 0, 2.35, 0, 0.12, 0.12, color=stone, seg=10, mode='vc', rtop=0.45, caps=(True, False), inner=True)
    B.cylinder('water', F.p(0, 2.43, 0), 0.4, 0.0, seg=10, color=(1, 1, 1, 0.06), mode='nb', caps=(False, True))
    lcyl(B, 'stone_smooth', F, 0, 2.47, 0, 0.45, 0.06, color=stone, seg=10, mode='vc')
    lcyl(B, 'stone_smooth', F, 0, 2.53, 0, 0.1, 0.35, color=stone, seg=8, mode='vc', rtop=0.02)
    # hilos de agua: rebosan de cada taza y rompen en la de abajo
    for (k, r0, y0, y1, vel, gr, a0) in ((8, 1.055, 1.72, rim_h - 0.12, 0.42, 0.0105, 0.2), (6, 0.452, 2.53, 1.66, 0.36, 0.0075, 0.45)):
        for i in range(k):
            a = a0 + 2 * math.pi * i / k + 0.09 * math.sin(i * 2.7)
            hilo_agua(B, F, (math.cos(a), math.sin(a)), r0, y0, y1, vel, gr * (0.85 + 0.3 * abs(math.sin(i * 1.9))), i * 0.37 + r0)
    # colliders: rim as 8 boxes + column
    for i in range(n):
        j = (i + 1) % n
        (ax, az), (bx, bz) = pts_o[i], pts_o[j]
        mx, mz = (ax + bx) / 2, (az + bz) / 2
        L = math.hypot(bx - ax, bz - az)
        nx, nz = mx / math.hypot(mx, mz), mz / math.hypot(mx, mz)
        cxp, czp = mx - nx * rim_t / 2, mz - nz * rim_t / 2
        segyaw = math.atan2(nx, nz)
        c = F.p(cxp, 0, czp)
        B.collider_obox(c, (L + 0.05, rim_h, rim_t), segyaw + yaw, surface='concrete', solid=True, shoot=True)
    col_local(B, F, yaw, -0.4, 0.4, 0, 2.9, -0.4, 0.4, 'concrete', shoot=True)
    col_local(B, F, yaw, -1.05, 1.05, 1.4, 1.72, -1.05, 1.05, 'concrete', shoot=True, solid=False)
    # water floor walkable inside the basin? no: block the inside so players stand on the rim/outside
    col_local(B, F, yaw, -(r - rim_t) * 0.95, (r - rim_t) * 0.95, 0, rim_h - 0.12, -(r - rim_t) * 0.95, (r - rim_t) * 0.95,
              'water', shoot=False)


def hilo_agua(B, F, d, r0, y0, y1, vel, gr, fase, seg=6, n=12):
    """Hilo de agua que rebosa de un borde (radio r0, altura y0) hacia fuera (dirección d) y rompe en la lámina y1, con su disco de
    salpicadura. Datos para src/world/water.js: COLOR_0.r = 0,25 (chorro; UV0.y = caída 0-1, UV0.x = fase) y 0,5 (disco; UV0.x = radio)."""
    T = math.sqrt(2 * (y0 - y1) / 9.81)
    rin = r0 - 0.045
    eje = [(rin, y0 + 0.004), (r0 - 0.01, y0 + 0.007)]                          # sobre el labio
    eje += [(r0 + vel * T * t, y0 + 0.004 - (y0 - y1 + 0.004) * t * t) for t in [(i / n) for i in range(1, n + 1)]]
    L = len(eje)
    anillos = []
    for i, (r, y) in enumerate(eje):
        (ra, ya), (rb, yb) = eje[max(0, i - 1)], eje[min(L - 1, i + 1)]
        q = math.hypot(rb - ra, yb - ya) or 1.0
        nr, ny = -(yb - ya) / q, (rb - ra) / q                                  # normal del hilo en su plano
        t = max(0.0, (i - 1) / (L - 2))
        g = gr * (1.5 if i == 0 else 1.15 if i == 1 else 1.0 - 0.45 * t)        # se estrecha al acelerar
        an = []
        for j in range(seg):
            b = 2 * math.pi * j / seg
            off, lat = math.cos(b) * g, math.sin(b) * g * (1.7 if i < 2 else 1.0)
            rr = r + nr * off
            an.append(F.p(d[0] * rr - d[1] * lat, y + ny * off, d[1] * rr + d[0] * lat))
        anillos.append((an, t))
    for (a, ta), (c, tc) in zip(anillos, anillos[1:]):
        for j in range(seg):
            k = (j + 1) % seg
            B.quad_uv('water', [a[k], a[j], c[j], c[k]], [(fase, ta), (fase, ta), (fase, tc), (fase, tc)], (0.25, 1, 1, 1), 'nb', smooth=True)
    x, z = d[0] * eje[-1][0], d[1] * eje[-1][0]
    R = 0.13 + gr * 9
    m = 14
    for j in range(m):
        b0, b1 = 2 * math.pi * j / m, 2 * math.pi * (j + 1) / m
        B.quad_uv('water', [F.p(x, y1 + 0.004, z), F.p(x + math.cos(b1) * R, y1 + 0.0015, z + math.sin(b1) * R),
                            F.p(x + math.cos(b0) * R, y1 + 0.0015, z + math.sin(b0) * R)],
                  [(0.0, fase % 1), (1.0, fase % 1), (1.0, fase % 1)], (0.5, 1, 1, 0.36 if y1 < 1 else 0.06), 'nb')


def _quiosco_prensa(B, F, W, D, H, g):
    """Género del quiosco: portadas del atlas «estancias» en expositores inclinados, fondo con baldas, pilas de periódicos."""
    import signs as SG
    from . import int_comun as IC
    AI = IC.AI
    r = PAL.rng_for('quiosco_prensa')
    pw, ph = AI.PORTADA_M
    papel, negro = (0.72, 0.70, 0.65, 0.9), (0.05, 0.05, 0.055, 0.5)

    def revista(M, u, v, grueso, incl=0.0):
        """Ejemplar(es) apoyados: portada, canto de papel e inclinación (rad) hacia atrás, con el pie en (u, v)."""
        c, s = math.cos(incl), math.sin(incl)
        q = lambda x, y, z: M.p(u + x, v + y * c + z * s, y * -s + z * c + ph * s)
        a, b = -pw / 2, pw / 2
        u0, v0, u1, v1 = AI.uv_portada(r.randrange(AI.PORTADAS))
        k = r.uniform(0.70, 0.84)
        B.quad_uv('estancias', [q(a, 0, grueso), q(b, 0, grueso), q(b, ph, grueso), q(a, ph, grueso)],
                  [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (k, k, k, 0.32), 'vc')
        for e in ([(b, 0, grueso), (b, 0, 0), (b, ph, 0), (b, ph, grueso)], [(a, 0, 0), (a, 0, grueso), (a, ph, grueso), (a, ph, 0)],
                  [(a, ph, grueso), (b, ph, grueso), (b, ph, 0), (a, ph, 0)]):
            B.poly('flat', [q(*p) for p in e], papel, 'vc')

    # expositores de los dos costados: cuatro filas de chapa con labio, revistas echadas hacia atrás
    for lado in (-1, 1):
        M = Frame(F.p(lado * W / 2, 0, 0), tuple(-lado * c for c in F.W), F.V, tuple(lado * c for c in F.U))
        L = D / 2 - 0.08
        for x in (-L, L - 0.02):
            B.box_frame('enamel', M, x, x + 0.02, 0.30, 1.98, 0.0, 0.15, negro, 'vc', faces='frlt')
        for k in range(4):
            y = 0.34 + k * 0.41
            B.box_frame('enamel', M, -L, L, y - 0.012, y, 0.0, 0.15, negro, 'vc', faces='ftb')
            B.box_frame('enamel', M, -L, L, y, y + 0.045, 0.142, 0.15, negro, 'vc', faces='fkt')
            n = int((2 * L - 0.08) / (pw + 0.022))
            for m in range(n):
                if r.random() < 0.10:                                   # hueco: se la han llevado
                    continue
                revista(M, -L + 0.06 + pw / 2 + m * (2 * L - 0.12 - pw) / (n - 1) + r.uniform(-.006, .006), y, r.uniform(0.006, 0.05), 0.27 + r.uniform(-.03, .03))
    # hueco del mostrador: fondo con dos baldas de revistas de frente y paredes claras
    M = Frame(F.p(0, 0, -D / 2 + 0.2), F.U, F.V, F.W)
    a = W / 2 - 0.25
    B.box_frame('paint', M, -a, a, 1.02, 1.95, -0.01, 0.0, (0.42, 0.40, 0.35, 0.8), 'vc', faces='f')
    B.box_frame('varnish', M, -a - 0.02, a + 0.02, 1.02, 1.05, 0.0, D - 0.28, (0.26, 0.17, 0.10, 1), 'vc', faces='t')   # tablero interior
    ur = SG.rect_uv(SG.fascia_rect(14))                                                             # rótulo bajo el alero
    M = Frame(F.p(0, 0, D / 2 + 0.012), F.U, F.V, F.W)
    B.quad_uv('signs', [M.p(-0.98, 2.045), M.p(0.98, 2.045), M.p(0.98, 2.345), M.p(-0.98, 2.345)],
              [(ur[0], ur[1]), (ur[2], ur[1]), (ur[2], ur[3]), (ur[0], ur[3])], (1, 1, 1, 1), 'vc')
    M = Frame(F.p(0, 0, -D / 2 + 0.2), F.U, F.V, F.W)
    for y in (1.13, 1.53):
        B.box_frame('varnish', M, -a, a, y - 0.02, y, 0.0, 0.16, (0.30, 0.19, 0.11, 1), 'vc', faces='ftb')
        for m in range(8):
            revista(M, -a + 0.14 + m * (2 * a - 0.28) / 7, y, r.uniform(0.01, 0.06), 0.18)
    # pinzadas en el canto del cierre levantado
    M = Frame(F.p(0, 0, D / 2 + 0.70), F.U, F.V, F.W)
    for m in range(8):
        if m in (2, 6):
            continue
        x, t = -0.94 + m * 0.268, r.uniform(-.03, .03)
        u0, v0, u1, v1 = AI.uv_portada((m * 5 + 3) % AI.PORTADAS)
        q = [M.p(x - pw / 2, 2.0 - ph, t), M.p(x + pw / 2, 2.0 - ph, t), M.p(x + pw / 2, 2.0, 0), M.p(x - pw / 2, 2.0, 0)]
        B.quad_uv('estancias', q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (0.8, 0.8, 0.8, 0.32), 'vc')
        for dx in (-0.07, 0.07):
            B.box_frame('plastic', M, x + dx - 0.006, x + dx + 0.006, 1.965, 2.015, -0.008, 0.01, (0.75, 0.12, 0.1, 0.4), 'vc', faces='fkrlb')
    # pilas de periódicos sobre el mostrador, con el de arriba torcido
    pu0, pv0, pu1, pv1 = AI.uv('periodico')
    for k, x in enumerate((-0.78, -0.40, 0.02, 0.72)):
        h, y = r.uniform(0.05, 0.16), 1.06
        for n in range(2):
            aa, gi = 0.145, r.uniform(-.06, .06) + (r.uniform(-.25, .25) if n else 0)
            y1 = y + (h if n == 0 else 0.012)
            c, s = math.cos(gi), math.sin(gi)
            P = [(x + u * c - w * s, w * c + u * s + D / 2 + 0.08) for u, w in ((-aa, .15), (aa, .15), (aa, -.15), (-aa, -.15))]
            B.quad_uv('estancias', [F.p(px, y1, pz) for px, pz in P], [(pu0, pv0), (pu1, pv0), (pu1, pv1), (pu0, pv1)], (0.95, 0.95, 0.93, 0.85), 'vc')
            for i in range(4):
                (ax, az), (bx, bz) = P[i], P[(i + 1) % 4]
                B.poly('flat', [F.p(ax, y, az), F.p(bx, y, bz), F.p(bx, y1, bz), F.p(ax, y1, az)], papel, 'vc')
            y = y1


def kiosk(B, pos, yaw, rng, **kw):
    """Newspaper kiosk (quiosco de prensa), green painted steel. Front = +Z."""
    F = pframe(pos, yaw)
    W, D, H = 2.6, 1.9, 2.35
    g = PAL.rgba((0.55, 0.85, 0.6))
    lbox(B, 'metal_paint', F, -W / 2, W / 2, 0.15, H, -D / 2, D / 2, g, mode='vc', faces='krl')
    lbox(B, 'concrete', F, -W / 2 - 0.05, W / 2 + 0.05, 0, 0.15, -D / 2 - 0.05, D / 2 + 0.05, (0.8, 0.8, 0.8, 1))
    # front: counter + open hatch + magazine racks
    lbox(B, 'metal_paint', F, -W / 2, W / 2, 0.15, 1.0, D / 2 - 0.02, D / 2, g, mode='vc', faces='f')
    lbox(B, 'metal_paint', F, -W / 2, W / 2, 1.0, 1.06, D / 2 - 0.1, D / 2 + 0.25, g, mode='vc')
    lbox(B, 'metal_paint', F, -W / 2, -W / 2 + 0.25, 1.06, H, D / 2 - 0.02, D / 2, g, mode='vc', faces='fr')
    lbox(B, 'metal_paint', F, W / 2 - 0.25, W / 2, 1.06, H, D / 2 - 0.02, D / 2, g, mode='vc', faces='fl')
    lbox(B, 'metal_paint', F, -W / 2, W / 2, 1.95, H, D / 2 - 0.02, D / 2, g, mode='vc', faces='fb')
    # hatch raised as an awning
    lbox(B, 'metal_paint', F, -W / 2 + 0.2, W / 2 - 0.2, 2.0, 2.04, D / 2, D / 2 + 0.75, g, mode='vc')
    # inside of the hatch opening: side cheeks + ceiling (the body box has no inner faces)
    ic = PAL.rgba((0.3, 0.45, 0.32))
    lbox(B, 'metal_paint', F, -W / 2 + 0.23, -W / 2 + 0.25, 1.06, 1.95, -D / 2 + 0.2, D / 2 - 0.02, ic, mode='vc', faces='r')
    lbox(B, 'metal_paint', F, W / 2 - 0.25, W / 2 - 0.23, 1.06, 1.95, -D / 2 + 0.2, D / 2 - 0.02, ic, mode='vc', faces='l')
    lbox(B, 'metal_paint', F, -W / 2 + 0.25, W / 2 - 0.25, 1.95, 1.97, -D / 2 + 0.2, D / 2 - 0.02, ic, mode='vc', faces='b')
    # el azar de las cajas de colores de antes se sigue gastando: lo que viene detrás no se mueve
    for _ in range(24):
        rng.choice(range(5))
    _quiosco_prensa(B, F, W, D, H, g)
    # roof with overhang + sign
    lbox(B, 'metal_paint', F, -W / 2 - 0.35, W / 2 + 0.35, H, H + 0.12, -D / 2 - 0.35, D / 2 + 0.35, g, mode='vc')
    lbox(B, 'metal_paint', F, -W / 2 - 0.2, W / 2 + 0.2, H + 0.12, H + 0.2, -D / 2 - 0.2, D / 2 + 0.2, g, mode='vc')
    col_local(B, F, yaw, -W / 2, W / 2, 0, H + 0.2, -D / 2, D / 2, 'metal', shoot=True)


def stall(B, pos, yaw, rng, w=2.6, **kw):
    """Puesto de fruta en la acera: ver puesto_calle.py."""
    from . import puesto_calle
    for _ in range(int(w / 0.55)):       # el azar del puesto de antes se sigue gastando: lo que viene detrás no se mueve
        rng.choice(range(6))
    rng.randrange(PAL.AWNING_ROWS - 1)
    puesto_calle.construir(B, pos, yaw, w)


def pallet_bricks(B, pos, yaw, rng, **kw):
    F = pframe(pos, yaw)
    lbox(B, 'wood', F, -0.6, 0.6, 0.0, 0.14, -0.5, 0.5, PAL.rgba((1.3, 1.15, 0.95)))
    h = rng.choice([0.6, 0.8, 0.95])
    lbox(B, 'brick', F, -0.55, 0.55, 0.14, 0.14 + h, -0.45, 0.45, (1, 1, 1, 1))
    # plastic wrap straps
    for x in (-0.3, 0.3):
        lbox(B, 'plastic', F, x - 0.02, x + 0.02, 0.14, 0.15 + h, -0.46, 0.46, (0.85, 0.85, 0.85, 0.3), faces='ftb')
    col_local(B, F, yaw, -0.6, 0.6, 0, 0.15 + h, -0.5, 0.5, 'brick', shoot=True)


def pallet_stack(B, pos, yaw, rng, n=None, **kw):
    F = pframe(pos, yaw)
    n = n or rng.randint(3, 7)
    if kit_has(B, 'pallet_wood_01'):
        ph = kit_size(B, 'pallet_wood_01')[1]
        for i in range(n):      # mismas tiradas que los palés procedurales; cada palé, un pelo descolocado
            dx = rng.uniform(-0.04, 0.04)
            PAL.jitter((1.3, 1.15, 0.95), rng, 0.1)
            B.kitprop('pallet_wood_01', F.p(dx, i * ph, dx * 0.5), yaw + dx * 0.6 + (math.pi if i % 3 == 1 else 0.0))
        return
    for i in range(n):
        y = i * 0.145
        dx = rng.uniform(-0.04, 0.04)
        euro_pallet(B, F, dx, y, PAL.rgba(PAL.jitter((1.3, 1.15, 0.95), rng, 0.1)))
    col_local(B, F, yaw, -0.6, 0.6, 0, n * 0.145, -0.4, 0.4, 'wood', shoot=True)


def euro_pallet(B, F, dx, y, c):
    """Palé europeo 120 × 80 × 14,4 cm con la base a la altura y: tablas de abajo, tacos, travesaños y las cinco
    tablas de arriba con sus juntas (se ve el hueco de las horquillas)."""
    dk = (c[0] * 0.8, c[1] * 0.8, c[2] * 0.8, c[3])
    for zc in (-0.35, 0.0, 0.35):                                         # tablas de abajo
        lbox(B, 'wood', F, -0.6 + dx, 0.6 + dx, y, y + 0.022, zc - 0.05, zc + 0.05, dk, faces='fkrlt')
    for xc in (-0.55, 0.0, 0.55):
        for zc in (-0.35, 0.0, 0.35):                                     # tacos
            lbox(B, 'wood', F, xc - 0.05 + dx, xc + 0.05 + dx, y + 0.022, y + 0.1, zc - 0.05, zc + 0.05, dk, faces='fkrl')
        lbox(B, 'wood', F, xc - 0.05 + dx, xc + 0.05 + dx, y + 0.1, y + 0.122, -0.4, 0.4, c, faces='fkrlb')   # travesaños
    for zc, wz in ((-0.3275, 0.0725), (-0.165, 0.05), (0.0, 0.0725), (0.165, 0.05), (0.3275, 0.0725)):
        lbox(B, 'wood', F, -0.6 + dx, 0.6 + dx, y + 0.122, y + 0.144, zc - wz, zc + wz - 0.004, c, faces='fkrltb')


def sand_pile(B, pos, yaw, rng, r=1.6, h=0.95, **kw):
    F = pframe(pos, yaw)
    n = 12
    ring = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = r * rng.uniform(0.85, 1.1)
        ring.append((math.cos(a) * rr, math.sin(a) * rr * 0.8))
    mid = [(x * 0.5, z * 0.5) for (x, z) in ring]
    top = (rng.uniform(-0.1, 0.1), h, rng.uniform(-0.1, 0.1))
    c = PAL.rgba((1.5, 1.35, 1.1))
    tris = []
    for i in range(n):
        j = (i + 1) % n
        a, b_ = ring[i], ring[j]
        c0, c1 = mid[i], mid[j]
        q = [F.p(b_[0], 0, b_[1]), F.p(a[0], 0, a[1]), F.p(c0[0], h * 0.62, c0[1]), F.p(c1[0], h * 0.62, c1[1])]
        B.poly('gravel', q, c, 'vc')
        t = [F.p(c1[0], h * 0.62, c1[1]), F.p(c0[0], h * 0.62, c0[1]), F.p(*top)]
        B.poly('gravel', t, c, 'vc')
        tris += [[q[0], q[1], q[2]], [q[0], q[2], q[3]], t]
    B.collider_tris([[list(p) for p in t] for t in tris], surface='dirt', solid=True, shoot=True)


def skip(B, pos, yaw, rng, **kw):
    """Builder's skip (contenedor de escombros), 3.6 x 1.7, rubble inside."""
    F = pframe(pos, yaw)
    if kit_has(B, 'skip_rubble_01'):
        _scratch(skip, pos, yaw, rng, **kw)
        B.kitprop('skip_rubble_01', pos, yaw + math.pi / 2)       # el del kit tiene el lado largo en Z
        return
    c = PAL.rgba(rng.choice([(0.8, 0.45, 0.05), (0.75, 0.6, 0.08), (0.2, 0.35, 0.6)]), 0.6)
    L, Wd, H = 3.6, 1.75, 1.25
    bot = 2.6
    # trapezoid sides
    pts = lambda s: [(-bot / 2, 0.05), (bot / 2, 0.05), (L / 2, H), (-L / 2, H)]
    for side in (-1, 1):
        z = side * Wd / 2
        q = [F.p(x, y, z) for (x, y) in pts(side)]
        if side < 0:
            q = list(reversed(q))
        B.poly('rust', q, c, 'vc')
    # ends (sloped) + bottom
    B.poly('rust', [F.p(-bot / 2, 0.05, Wd / 2), F.p(-L / 2, H, Wd / 2), F.p(-L / 2, H, -Wd / 2), F.p(-bot / 2, 0.05, -Wd / 2)], c, 'vc')
    B.poly('rust', [F.p(bot / 2, 0.05, -Wd / 2), F.p(L / 2, H, -Wd / 2), F.p(L / 2, H, Wd / 2), F.p(bot / 2, 0.05, Wd / 2)], c, 'vc')
    # rim
    for z in (-Wd / 2, Wd / 2):
        lbox(B, 'rust', F, -L / 2, L / 2, H - 0.08, H + 0.02, z - 0.04, z + 0.04, c)
    # rubble top
    B.poly('gravel', [F.p(-L / 2 + 0.2, H - 0.25, Wd / 2 - 0.05), F.p(L / 2 - 0.2, H - 0.25, Wd / 2 - 0.05),
                      F.p(L / 2 - 0.2, H - 0.25, -Wd / 2 + 0.05), F.p(-L / 2 + 0.2, H - 0.25, -Wd / 2 + 0.05)], (0.9, 0.85, 0.8, 1), 'vc')
    for _ in range(6):
        x, z = rng.uniform(-1.4, 1.4), rng.uniform(-0.6, 0.6)
        s = rng.uniform(0.15, 0.4)
        B.obox('brick' if rng.random() < 0.5 else 'concrete', F.p(x, H - 0.3, z), (s, s * 0.6, s * 0.8), rng.uniform(0, 3), (1, 1, 1, 1), 'vc')
    col_local(B, F, yaw, -L / 2, L / 2, 0, H, -Wd / 2, Wd / 2, 'metal', shoot=True)


def site_hut(B, pos, yaw, rng, **kw):
    """Site office container 6.0 x 2.45 x 2.6, corrugated walls, door + windows. Front = +Z."""
    F = pframe(pos, yaw)
    L, D, H = 6.0, 2.45, 2.6
    c = PAL.rgba(rng.choice([(0.85, 0.85, 0.82), (0.75, 0.6, 0.35), (0.45, 0.55, 0.65)]), 0.5)
    from .geo import rect_decompose
    win = [(1.0, 1.0, 2.2, 1.9), (4.6, 0.0, 5.5, 2.1)]   # window, door (u from left end)
    # front wall with openings
    for (a, b_, c2, d) in rect_decompose(L, H - 0.3, win):
        B.quad_uv('corrugated', [F.p(-L / 2 + a, 0.3 + b_, D / 2), F.p(-L / 2 + c2, 0.3 + b_, D / 2), F.p(-L / 2 + c2, 0.3 + d, D / 2),
                                 F.p(-L / 2 + a, 0.3 + d, D / 2)], [(a, b_), (c2, b_), (c2, d), (a, d)], c, 'vc')
    lbox(B, 'corrugated', F, -L / 2, L / 2, 0.3, H, -D / 2, D / 2, c, faces='krl')
    lbox(B, 'paint', F, -L / 2 - 0.05, L / 2 + 0.05, H, H + 0.15, -D / 2 - 0.05, D / 2 + 0.05, c)
    lbox(B, 'paint', F, -L / 2, L / 2, 0.0, 0.3, -D / 2, D / 2, (0.3, 0.3, 0.3, 0.6), faces='fkrl')
    for (x, z) in ((-L / 2, -D / 2), (L / 2, -D / 2), (-L / 2, D / 2), (L / 2, D / 2)):
        lbox(B, 'paint', F, x - 0.08 if x > 0 else x, x if x > 0 else x + 0.08, 0.0, H + 0.15, z - 0.08 if z > 0 else z,
             z if z > 0 else z + 0.08, (0.3, 0.3, 0.3, 0.6))
    # window glass + door leaf
    B.quad_uv('glass', [F.p(-L / 2 + 1.0, 1.3, D / 2 - 0.05), F.p(-L / 2 + 2.2, 1.3, D / 2 - 0.05), F.p(-L / 2 + 2.2, 2.2, D / 2 - 0.05),
                        F.p(-L / 2 + 1.0, 2.2, D / 2 - 0.05)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.8), 'nb')
    lbox(B, 'paint', F, -L / 2 + 4.6, -L / 2 + 5.5, 0.3, 2.4, D / 2 - 0.06, D / 2 - 0.02, (0.6, 0.6, 0.6, 0.5), faces='f')
    # steps
    lbox(B, 'wood', F, -L / 2 + 4.4, -L / 2 + 5.7, 0.0, 0.25, D / 2, D / 2 + 0.6, PAL.rgba((1.2, 1.1, 0.9)))
    col_local(B, F, yaw, -L / 2, L / 2, 0, H + 0.15, -D / 2, D / 2, 'metal', shoot=True)


def fence(B, a, b, rng, h=2.0, screen=True, feet=True):
    """Temporary site fence (valla) from a to b (x, z) on the ground; optional green privacy screen."""
    ax, az = a
    bx, bz = b
    L = math.hypot(bx - ax, bz - az)
    if not screen and kit_has(B, 'fence_panel_01'):
        # paneles de malla del kit (3,45 m) a lo largo del tramo; si no caben justos se solapan, alternando un poco
        # delante y detrás como en una valla de verdad (y sin caras coplanarias)
        yaw = math.atan2(-(bz - az), bx - ax)
        pw = 3.45
        n = max(1, int(math.ceil((L - 0.05) / pw)))
        ux, uz = (bx - ax) / L, (bz - az) / L
        wx, wz = math.sin(yaw), math.cos(yaw)
        for i in range(n):
            t = (i + 0.5) / n
            off = (0.05 if i % 2 else -0.05) if n * pw > L + 0.05 else 0.0
            p = (ax + (bx - ax) * t + wx * off, 0.0, az + (bz - az) * t + wz * off)
            # la malla deja pasar las balas como la valla de antes (solo para el paso)
            B.kitprop('fence_panel_01', p, yaw, noshoot=True)
        return
    n = max(1, int(round(L / 3.5)))
    yaw = math.atan2(-(bz - az), bx - ax)   # local +X along the fence
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        p0 = (ax + (bx - ax) * t0, 0.0, az + (bz - az) * t0)
        p1 = (ax + (bx - ax) * t1, 0.0, az + (bz - az) * t1)
        mid = ((p0[0] + p1[0]) / 2, 0.0, (p0[2] + p1[2]) / 2)
        F = pframe(mid, yaw)
        w = L / n
        c = (0.6, 0.62, 0.6, 0.4)
        for x in (-w / 2 + 0.03, w / 2 - 0.03):
            ltube(B, 'paint', F, [(x, 0.1, 0), (x, h, 0)], 0.02, color=c)
            if feet:
                lbox(B, 'concrete', F, x - 0.3, x + 0.3, 0.0, 0.14, -0.1, 0.1, (0.75, 0.75, 0.75, 1))
        ltube(B, 'paint', F, [(-w / 2 + 0.03, h, 0), (w / 2 - 0.03, h, 0)], 0.02, color=c)
        ltube(B, 'paint', F, [(-w / 2 + 0.03, 0.15, 0), (w / 2 - 0.03, 0.15, 0)], 0.02, color=c)
        # blocks movement, bullets go through the net / mesh
        col_local(B, F, yaw, -w / 2, w / 2, 0.0, h, -0.08, 0.08, 'metal', shoot=False, solid=True)
        if screen:
            # printed shade net (tools/world/make_scrim.py): one print per panel, double-sided material
            q = [F.p(-w / 2 + 0.05, 0.2, 0.025), F.p(w / 2 - 0.05, 0.2, 0.025), F.p(w / 2 - 0.05, h - 0.05, 0.025),
                 F.p(-w / 2 + 0.05, h - 0.05, 0.025)]
            B.quad_uv('scrim', q, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)], (1, 1, 1, 1), 'vc')
            # dorso del panel rígido (hacia -W, dentro de la obra): chapa grecada galvanizada, bastidor de tubo
            # cuadrado, puntal inclinado y pie de hormigón; la gráfica solo se ve desde fuera
            gal = (0.62, 0.63, 0.62, 0.55)
            qb = [F.p(w / 2 - 0.05, 0.2, 0.0), F.p(-w / 2 + 0.05, 0.2, 0.0), F.p(-w / 2 + 0.05, h - 0.05, 0.0),
                  F.p(w / 2 - 0.05, h - 0.05, 0.0)]
            B.quad_uv('corrugated', qb, [(w - 0.1, 0.2), (0.0, 0.2), (0.0, h - 0.05), (w - 0.1, h - 0.05)], gal, 'vc')
            fc = (0.5, 0.52, 0.5, 0.45)
            for yv in (0.2, h * 0.55, h - 0.08):
                lbox(B, 'paint', F, -w / 2 + 0.05, w / 2 - 0.05, yv, yv + 0.04, -0.045, -0.005, fc, faces='kbt')
            lbox(B, 'paint', F, -0.02, 0.02, 0.2, h - 0.05, -0.045, -0.005, fc, faces='krl')
            xs_ = -w / 2 + 0.03
            ltube(B, 'paint', F, [(xs_, h * 0.72, -0.03), (xs_, 0.12, -1.15)], 0.022, color=fc)
            lbox(B, 'concrete', F, xs_ - 0.2, xs_ + 0.2, 0.0, 0.16, -1.35, -1.0, (0.72, 0.72, 0.7, 1))
            # tie wraps along the top/bottom tubes
            for k in range(int(w / 0.45) + 1):
                x = -w / 2 + 0.12 + k * 0.45
                if x > w / 2 - 0.1:
                    break
                for yv in (0.2, h - 0.06):
                    lbox(B, 'plastic', F, x - 0.006, x + 0.006, yv - 0.02, yv + 0.02, -0.025, 0.035, (0.08, 0.08, 0.08, 0.5))
        else:
            for k in range(int(w / 0.2)):
                x = -w / 2 + 0.1 + k * 0.2
                ltube(B, 'paint', F, [(x, 0.15, 0), (x, h, 0)], 0.004, color=c, seg=3)
        B.collider_obox((mid[0], 0.0, mid[2]), (w, h, 0.12), yaw, surface='metal', solid=True, shoot=screen)


def jersey(B, pos, yaw, rng, L=2.0, color=None, **kw):
    """Concrete/plastic jersey barrier (New Jersey profile)."""
    F = pframe(pos, yaw)
    if kit_has(B, 'jersey_barrier_01'):
        _scratch(jersey, pos, yaw, rng, L=L, color=color, **kw)
        B.kitprop('jersey_barrier_01', pos, yaw)
        return
    prof = [(0.3, 0.0), (0.3, 0.08), (0.2, 0.3), (0.08, 0.8), (-0.08, 0.8), (-0.2, 0.3), (-0.3, 0.08), (-0.3, 0.0)]
    c = color or PAL.rgba((0.95, 0.95, 0.92))
    mat = 'concrete'
    for i in range(len(prof) - 1):
        (z0, y0), (z1, y1) = prof[i], prof[i + 1]
        B.poly(mat, [F.p(-L / 2, y0, z0), F.p(-L / 2, y1, z1), F.p(L / 2, y1, z1), F.p(L / 2, y0, z0)][::-1], c, 'vc')
    for x, rev in ((-L / 2, False), (L / 2, True)):
        q = [F.p(x, y, z) for (z, y) in prof]
        B.poly(mat, q if not rev else q[::-1], c, 'vc')
    col_local(B, F, yaw, -L / 2, L / 2, 0, 0.8, -0.3, 0.3, 'concrete', shoot=True)


def crate_stack(B, pos, yaw, rng, **kw):
    """Pila de cajas de plástico de botellines (60 × 32 × 40 cm): dos abajo, una al lado de la otra, y las demás
    encima de esas, con un giro y un desplazamiento pequeños. El azar se consume igual que antes (mismos colores
    y colisor); cada caja es una caja de verdad (ver beer_crate)."""
    F = pframe(pos, yaw)
    n = rng.randint(2, 4)
    dr = PAL.rng_for('crate_detail', round(pos[0], 2), round(pos[2], 2))
    for i in range(n):
        jx = rng.uniform(-0.3, 0.3)
        rng.random()                                                      # (antes: y fija)
        jz = rng.uniform(-0.2, 0.2)
        c = PAL.rgba(rng.choice([(0.2, 0.35, 0.6), (0.7, 0.2, 0.1), (0.15, 0.4, 0.2), (0.75, 0.6, 0.1)]), 0.5)
        x = (-0.305 if i % 2 == 0 else 0.305) + jx * 0.03
        z = jz * 0.12 if i < 2 else jz * 0.05
        y = 0.0 if i < 2 else 0.322
        Fc = pframe(F.p(x, y, z), yaw + dr.uniform(-0.05, 0.05))
        beer_crate(B, Fc, c, dr, top=(i + 2 >= n))
    col_local(B, F, yaw, -0.62, 0.62, 0, 0.75, -0.4, 0.4, 'plastic', shoot=False)


def beer_crate(B, F, c, rng, top=True):
    """Caja de plástico de botellines 60 × 32 × 40 cm con la base en el origen de F: fondo, pilares de esquina,
    bandas de refuerzo abajo y arriba, laterales de rejilla (listones verticales), testas con asa calada,
    separadores interiores y, si queda a la vista, botellines con chapa (algunos faltan). Desgaste: pilares
    rozados más claros, banda baja más oscura (polvo)."""
    X0, X1, Y0, Y1, Z0, Z1 = -0.3, 0.3, 0.0, 0.32, -0.2, 0.2
    t = 0.012
    k = rng.uniform(0.85, 1.08)
    cc = (c[0] * k, c[1] * k, c[2] * k, c[3])
    dark = (c[0] * 0.62, c[1] * 0.62, c[2] * 0.62, 0.6)
    scuff = (min(1, c[0] * 1.35 + 0.08), min(1, c[1] * 1.35 + 0.08), min(1, c[2] * 1.35 + 0.08), 0.6)
    lbox(B, 'plastic', F, X0 + t, X1 - t, Y0, Y0 + 0.012, Z0 + t, Z1 - t, dark, faces='t')            # fondo
    for (xa, xb) in ((X0, X0 + 0.035), (X1 - 0.035, X1)):                                        # pilares
        for (za, zb) in ((Z0, Z0 + 0.035), (Z1 - 0.035, Z1)):
            lbox(B, 'plastic', F, xa, xb, Y0, Y1, za, zb, scuff if rng.random() < 0.3 else cc, faces='fkrlt')
    # bandas: abajo (oscura) y arriba (borde de 3,5 cm), en las cuatro caras
    for (ya, yb, col) in ((Y0, Y0 + 0.045, dark), (Y1 - 0.035, Y1, cc)):
        lbox(B, 'plastic', F, X0 + 0.035, X1 - 0.035, ya, yb, Z1 - t, Z1, col, faces='fkt')
        lbox(B, 'plastic', F, X0 + 0.035, X1 - 0.035, ya, yb, Z0, Z0 + t, col, faces='fkt')
        lbox(B, 'plastic', F, X0, X0 + t, ya, yb, Z0 + 0.035, Z1 - 0.035, col, faces='lrt')
        lbox(B, 'plastic', F, X1 - t, X1, ya, yb, Z0 + 0.035, Z1 - 0.035, col, faces='lrt')
    # laterales largos: rejilla de listones verticales de 2 cm
    nx = 10
    for j in range(nx):
        xa = X0 + 0.05 + j * (X1 - X0 - 0.1) / nx
        for (za, zb) in ((Z1 - t, Z1), (Z0, Z0 + t)):
            lbox(B, 'plastic', F, xa, xa + 0.02, Y0 + 0.045, Y1 - 0.035, za, zb, cc, faces='fkrl')
    # testas: panel con asa calada (hueco de 12 × 5,5 cm bajo el borde)
    for (xa, xb) in ((X0, X0 + t), (X1 - t, X1)):
        lbox(B, 'plastic', F, xa, xb, Y0 + 0.045, Y1 - 0.09, Z0 + 0.035, Z1 - 0.035, cc, faces='lrt')
        lbox(B, 'plastic', F, xa, xb, Y1 - 0.09, Y1 - 0.035, Z0 + 0.035, -0.06, cc, faces='lrf')
        lbox(B, 'plastic', F, xa, xb, Y1 - 0.09, Y1 - 0.035, 0.06, Z1 - 0.035, cc, faces='lrk')
    if not top:
        return
    # separadores (4 × 6 celdas) y botellines con chapa
    for j in range(1, 6):
        xa = X0 + j * (X1 - X0) / 6
        lbox(B, 'plastic', F, xa - 0.004, xa + 0.004, Y0 + 0.012, Y1 - 0.06, Z0 + t, Z1 - t, dark, faces='rlt')
    for j in range(1, 4):
        za = Z0 + j * (Z1 - Z0) / 4
        lbox(B, 'plastic', F, X0 + t, X1 - t, Y0 + 0.012, Y1 - 0.06, za - 0.004, za + 0.004, dark, faces='fkt')
    full = rng.random() < 0.6
    if not full:
        return
    amber = (0.2, 0.09, 0.02, 0.12)
    capc = rng.choice([(0.75, 0.62, 0.25, 0.3), (0.7, 0.1, 0.08, 0.3), (0.85, 0.85, 0.82, 0.3)])
    for a in range(6):
        for b_ in range(4):
            if rng.random() < 0.12:
                continue                                                  # hueco: botellín que falta
            px = X0 + (a + 0.5) * (X1 - X0) / 6
            pz = Z0 + (b_ + 0.5) * (Z1 - Z0) / 4
            lcyl(B, 'flat', F, px, Y1 - 0.11, pz, 0.014, 0.1, color=amber, seg=6, caps=(False, False))
            lcyl(B, 'flat', F, px, Y1 - 0.01, pz, 0.016, 0.008, color=capc, seg=6, caps=(False, True))


def trash_bags(B, pos, yaw, rng, n=None, **kw):
    F = pframe(pos, yaw)
    n = n or rng.randint(2, 5)
    for i in range(n):
        x, z = rng.uniform(-0.5, 0.5), rng.uniform(-0.4, 0.4)
        r = rng.uniform(0.2, 0.3)
        c = PAL.rgba(rng.choice([(0.03, 0.03, 0.03), (0.1, 0.1, 0.12), (0.5, 0.5, 0.15), (0.12, 0.2, 0.35)]), 0.25)
        lcyl(B, 'plastic', F, x, 0, z, r * 0.9, r * 1.2, color=c, seg=7, rtop=r * 0.6, caps=(False, True))
        lcyl(B, 'plastic', F, x, r * 1.2, z, r * 0.6, r * 0.35, color=c, seg=7, rtop=0.04)


def bus_shelter(B, pos, yaw, rng, **kw):
    """Marquesina de autobús: estructura de acero pintado, techo con frontal (franja de la parada) y tira de LED,
    trasera y costado de vidrio templado transparente ('shopglass') con banda esmerilada, mupi retroiluminado
    con un anuncio por cada cara (material 'ads', make_ads.py), plano de líneas y banco de listones.
    Frente abierto = +Z local (la calzada)."""
    F = pframe(pos, yaw)
    L, D, H = 3.6, 1.4, 2.5
    c = (0.25, 0.27, 0.28, 0.35)
    zb = -D / 2
    for x in (-L / 2, L / 2):
        lbox(B, 'paint', F, x - 0.05, x + 0.05, 0, H, zb - 0.05, zb + 0.05, c)
        lbox(B, 'paint', F, x - 0.04, x + 0.04, 0, H, D / 2 - 0.05, D / 2 + 0.03, c)
        for zz in (zb, D / 2 - 0.01):
            lbox(B, 'paint', F, x - 0.09, x + 0.09, 0, 0.012, zz - 0.09, zz + 0.09, c, faces='frltk')   # placas de anclaje
    # techo: losa clara, frontales oscuros con la franja de la parada y tira de LED encendida debajo
    lbox(B, 'paint', F, -L / 2 - 0.1, L / 2 + 0.1, H + 0.1, H + 0.14, zb - 0.1, D / 2 + 0.25, (0.55, 0.57, 0.58, 0.45))
    lbox(B, 'paint', F, -L / 2 - 0.1, L / 2 + 0.1, H - 0.04, H + 0.1, zb - 0.1, D / 2 + 0.25, c, faces='frltb')
    lbox(B, 'paint', F, -L / 2 - 0.1, L / 2 + 0.1, H - 0.035, H - 0.03, zb - 0.08, D / 2 + 0.23, (0.62, 0.63, 0.64, 0.5), faces='b')
    tube_light(B, F.p(-L / 2 + 0.3, H - 0.05, 0.25), F.p(L / 2 - 0.3, H - 0.05, 0.25), COOL, 0.55, r=0.012)
    su = (0.0, 0.125, 1.0, 0.25)            # franja de la parada en el atlas de carteles (uv)
    for (zf, flip) in ((D / 2 + 0.265, False), (zb - 0.115, True)):
        u0, u1 = (L / 2 - 1.0, L / 2 - 0.1) if not flip else (-L / 2 + 0.1, -L / 2 + 1.0)     # 0,9 x 0,11 m (8:1)
        # placa de 1,5 cm de grueso (antes la franja estaba a 1 mm del canto del techo)
        za, zz = (D / 2 + 0.25, zf) if not flip else (zf, zb - 0.1)
        lbox(B, 'paint', F, u0, u1, H - 0.02, H + 0.09, za, zz, (0.85, 0.85, 0.83, 0.4), faces='rltb')
        q = [F.p(u0, H - 0.02, zf), F.p(u1, H - 0.02, zf), F.p(u1, H + 0.09, zf), F.p(u0, H + 0.09, zf)]
        if flip:
            q = [q[1], q[0], q[3], q[2]]
        B.quad_uv('ads', q, [(su[0], su[1]), (su[2], su[1]), (su[2], su[3]), (su[0], su[3])], (1, 1, 1, 0.0), 'vc')
    # trasera de vidrio (marco, banda esmerilada a 1,45 m) y costado izquierdo
    gx0, gx1 = -L / 2 + 0.05, L / 2 - 1.35
    B.quad_uv('shopglass', [F.p(gx0, 0.15, zb), F.p(gx1, 0.15, zb), F.p(gx1, H - 0.06, zb), F.p(gx0, H - 0.06, zb)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.25), 'nb')
    B.quad_uv('shopglass', [F.p(gx1, 0.15, zb), F.p(gx0, 0.15, zb), F.p(gx0, H - 0.06, zb), F.p(gx1, H - 0.06, zb)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.25), 'nb')
    lbox(B, 'paint', F, gx0, gx1, 0.1, 0.15, zb - 0.025, zb + 0.025, c)
    lbox(B, 'paint', F, -L / 2 - 0.02, -L / 2 + 0.03, 0.1, 0.15, zb, zb + 1.0, c)                  # perfil inferior
    lbox(B, 'paint', F, -L / 2 - 0.02, -L / 2 + 0.03, 0.1, H, zb + 0.98, zb + 1.03, c)                # canto del costado
    sx = -L / 2 + 0.005
    B.quad_uv('shopglass', [F.p(sx, 0.15, zb + 0.05), F.p(sx, 0.15, zb + 1.0), F.p(sx, H - 0.06, zb + 1.0), F.p(sx, H - 0.06, zb + 0.05)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.25), 'nb')
    B.quad_uv('shopglass', [F.p(sx, 0.15, zb + 1.0), F.p(sx, 0.15, zb + 0.05), F.p(sx, H - 0.06, zb + 0.05), F.p(sx, H - 0.06, zb + 1.0)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.25), 'nb')
    frost = (0.7, 0.72, 0.72, 0.55)
    for w in (0.004, -0.004):
        lbox(B, 'flat', F, gx0, gx1, 1.42, 1.5, zb + w - 0.0005, zb + w + 0.0005, frost, faces='fk')
        lbox(B, 'flat', F, sx + w - 0.0005, sx + w + 0.0005, 1.42, 1.5, zb + 0.05, zb + 1.0, frost, faces='rl')
    # plano de líneas en la cara interior de la trasera (franja D del atlas)
    lu0, lu1 = gx0 + 0.3, gx0 + 1.5
    B.quad_uv('ads', [F.p(lu0, 1.56, zb + 0.016), F.p(lu1, 1.56, zb + 0.016), F.p(lu1, 1.71, zb + 0.016), F.p(lu0, 1.71, zb + 0.016)],
              [(0.0, 0.0), (1.0, 0.0), (1.0, 0.125), (0.0, 0.125)], (1, 1, 1, 0.0), 'vc')
    # mupi: caja de acero con un anuncio retroiluminado por cara (A hacia la calzada, B hacia la acera)
    mx0, mx1 = L / 2 - 1.3, L / 2 - 0.02
    lbox(B, 'paint', F, mx0, mx1, 0.08, H - 0.08, zb - 0.09, zb + 0.09, c)
    lbox(B, 'steel', F, mx0 + 0.02, mx1 - 0.02, 0.06, 0.08, zb - 0.07, zb + 0.07, (0.6, 0.6, 0.62, 0.35), faces='frlk')
    px0, px1, py0, py1 = mx0 + 0.06, mx1 - 0.06, 0.45, 0.45 + (mx1 - mx0 - 0.12) * 1.5
    # cartel 1,8 cm por delante de la caja (antes 1 mm: se peleaba con ella en profundidad y salía a rayas) y un
    # marco de acero de 2,8 cm de fondo alrededor, como el bastidor con cristal de un mupi de verdad
    pz = 0.108
    B.quad_uv('ads', [F.p(px0, py0, zb + pz), F.p(px1, py0, zb + pz), F.p(px1, py1, zb + pz), F.p(px0, py1, zb + pz)],
              [(0.0, 0.25), (0.5, 0.25), (0.5, 1.0), (0.0, 1.0)], (1, 1, 1, 0.6), 'vc')
    B.quad_uv('ads', [F.p(px1, py0, zb - pz), F.p(px0, py0, zb - pz), F.p(px0, py1, zb - pz), F.p(px1, py1, zb - pz)],
              [(0.5, 0.25), (1.0, 0.25), (1.0, 1.0), (0.5, 1.0)], (1, 1, 1, 0.6), 'vc')
    fr_c = (0.5, 0.5, 0.52, 0.35)
    for (za, zb_, fz) in ((zb + 0.09, zb + 0.118, 'f'), (zb - 0.118, zb - 0.09, 'k')):
        lbox(B, 'steel', F, px0 - 0.04, px1 + 0.04, py0 - 0.04, py0, za, zb_, fr_c, faces=fz + 'tb')
        lbox(B, 'steel', F, px0 - 0.04, px1 + 0.04, py1, py1 + 0.04, za, zb_, fr_c, faces=fz + 'tb')
        lbox(B, 'steel', F, px0 - 0.04, px0, py0, py1, za, zb_, fr_c, faces=fz + 'rl')
        lbox(B, 'steel', F, px1, px1 + 0.04, py0, py1, za, zb_, fr_c, faces=fz + 'rl')
    # banco de listones sobre dos patas de acero
    for i in range(4):
        z0 = zb + 0.08 + i * 0.1
        lbox(B, 'wood', F, -L / 2 + 0.25, L / 2 - 1.5, 0.46, 0.5, z0, z0 + 0.085, (1, 1, 1, 1))
    for x in (-L / 2 + 0.45, L / 2 - 1.7):
        lbox(B, 'steel', F, x - 0.03, x + 0.03, 0.0, 0.46, zb + 0.1, zb + 0.42, (0.55, 0.55, 0.57, 0.4))
    col_local(B, F, yaw, -L / 2, L / 2, 0, H, zb - 0.1, zb + 0.1, 'glass', shoot=True)
    col_local(B, F, yaw, -L / 2 - 0.05, -L / 2 + 0.05, 0, H, zb, zb + 1.0, 'glass', shoot=True)


def cable_span(B, a, b, sag=0.6, r=0.012, n=10, color=(0.02, 0.02, 0.02, 1)):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = a[0] + (b[0] - a[0]) * t
        y = a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t)
        z = a[2] + (b[2] - a[2]) * t
        pts.append((x, y, z))
    B.tube('iron', pts, r, seg=4, color=color, mode='nb')
    return pts


# banderines de verbena (tela de algodón en colores de fiesta, repetidos en secuencia)
BUNTING_COLS = [(0.78, 0.1, 0.08), (0.96, 0.74, 0.1), (0.1, 0.42, 0.2), (0.1, 0.27, 0.62), (0.92, 0.9, 0.84),
                (0.85, 0.36, 0.1)]


def bunting(B, a, b, rng, sag=0.45, spacing=0.36, w=0.25, h=0.31, phase=0.0):
    """Guirnalda de banderines triangulares: cuerda con flecha (parábola) y banderines de tela a doble cara,
    un poco abombados. Material 'bunting' (modo vc): el sombreador (materials.js) los mece con el viento.
    UV0: u = metros a lo largo de la cuerda (fase de la onda), v = peso del balanceo (0 en los anclajes,
    sin(pi t) * 0,45 en la cuerda, + hasta 1 en la punta del banderín)."""
    n = 32
    P = []
    for i in range(n + 1):
        t = i / n
        P.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t))
    S = [0.0]
    for i in range(n):
        S.append(S[-1] + math.dist(P[i], P[i + 1]))
    total = S[-1]
    L2 = math.hypot(b[0] - a[0], b[2] - a[2])
    dx, dz = (b[0] - a[0]) / L2, (b[2] - a[2]) / L2
    nx, nz = -dz, dx                     # normal horizontal de la guirnalda

    def at(s):
        """punto de la cuerda, parámetro t y arco s"""
        s = min(max(s, 0.0), total)
        i = max(0, min(n - 1, next((k for k in range(n) if S[k + 1] >= s), n - 1)))
        f = (s - S[i]) / max(S[i + 1] - S[i], 1e-9)
        p = tuple(P[i][j] + (P[i + 1][j] - P[i][j]) * f for j in range(3))
        return p, (i + f) / n

    def wr(t):
        return math.sin(math.pi * t) * 0.45
    rope = (0.86, 0.84, 0.78, 1.0)
    # cuerda: tubo de 4 caras (r 6 mm) en el mismo material, para que se mezca con los banderines
    r = 0.006
    ring = [(0.0, r), (r, 0.0), (0.0, -r), (-r, 0.0)]
    for i in range(n):
        for k in range(4):
            (ya, ha), (yb, hb) = ring[k], ring[(k + 1) % 4]
            q = [(P[i][0] + nx * ha, P[i][1] + ya, P[i][2] + nz * ha), (P[i + 1][0] + nx * ha, P[i + 1][1] + ya, P[i + 1][2] + nz * ha),
                 (P[i + 1][0] + nx * hb, P[i + 1][1] + yb, P[i + 1][2] + nz * hb), (P[i][0] + nx * hb, P[i][1] + yb, P[i][2] + nz * hb)]
            uvq = [(S[i], wr(i / n)), (S[i + 1], wr((i + 1) / n)), (S[i + 1], wr((i + 1) / n)), (S[i], wr(i / n))]
            B.quad_uv('bunting', q, uvq, rope, 'vc')
    # banderines
    k = int(phase * len(BUNTING_COLS)) % len(BUNTING_COLS)
    s = spacing * 0.5
    while s + w < total - 0.15:
        (p0, t0), (p1, t1) = at(s), at(s + w)
        hh = h * rng.uniform(0.95, 1.05)
        mid = tuple((p0[j] + p1[j]) * 0.5 for j in range(3))
        tip = (mid[0] + nx * rng.uniform(-0.02, 0.02), mid[1] - hh, mid[2] + nz * rng.uniform(-0.02, 0.02))
        cup = rng.uniform(0.008, 0.02) * (1 if rng.random() < 0.5 else -1)
        col = PAL.rgba(PAL.jitter(BUNTING_COLS[k % len(BUNTING_COLS)], rng, 0.04))
        rows = 3
        Lp, Mp, Rp, Wt, Su = [], [], [], [], []
        for ri in range(rows + 1):
            f = ri / rows
            Lr = tuple(p0[j] + (tip[j] - p0[j]) * f for j in range(3))
            Rr = tuple(p1[j] + (tip[j] - p1[j]) * f for j in range(3))
            Mr = tuple((Lr[j] + Rr[j]) * 0.5 for j in range(3))
            c = cup * (1 - f) * math.sin(math.pi * 0.5 * (1 - f) + 0.6)
            Mr = (Mr[0] + nx * c, Mr[1] - 0.01, Mr[2] + nz * c)
            Lr = (Lr[0], Lr[1] - 0.01, Lr[2])
            Rr = (Rr[0], Rr[1] - 0.01, Rr[2])
            Lp.append(Lr); Mp.append(Mr); Rp.append(Rr)
            Wt.append(wr(t0 * 0.5 + t1 * 0.5) + f)
        sL, sM, sR = s, s + w * 0.5, s + w
        for ri in range(rows):
            u0, u1 = Wt[ri], Wt[ri + 1]
            B.quad_uv('bunting', [Lp[ri], Mp[ri], Mp[ri + 1], Lp[ri + 1]], [(sL, u0), (sM, u0), (sM, u1), (sL, u1)], col, 'vc')
            B.quad_uv('bunting', [Mp[ri], Rp[ri], Rp[ri + 1], Mp[ri + 1]], [(sM, u0), (sR, u0), (sR, u1), (sM, u1)], col, 'vc')
        k += 1
        s += spacing
    return P


def laundry_line(B, a, b, rng, sag=0.35):
    pts = cable_span(B, a, b, sag=sag, r=0.006, n=12, color=(0.8, 0.8, 0.78, 1))
    L = math.hypot(b[0] - a[0], b[2] - a[2])
    nclothes = int(L / 0.7)
    dx, dz = (b[0] - a[0]) / max(L, 1e-6), (b[2] - a[2]) / max(L, 1e-6)
    row = PAL.AWNING_ROWS - 1
    v0, v1 = (row + 0.1) / PAL.AWNING_ROWS, (row + 0.8) / PAL.AWNING_ROWS
    for k in range(nclothes):
        if rng.random() < 0.3:
            continue
        t = (k + 0.5) / nclothes
        i = min(len(pts) - 2, int(t * (len(pts) - 1)))
        f = t * (len(pts) - 1) - i
        p = tuple(pts[i][j] + (pts[i + 1][j] - pts[i][j]) * f for j in range(3))
        w = rng.uniform(0.3, 0.6)
        h = rng.uniform(0.35, 0.8)
        col = PAL.rgba(rng.choice([(1, 1, 1), (0.9, 0.3, 0.3), (0.3, 0.5, 0.9), (0.95, 0.85, 0.4), (0.4, 0.7, 0.5),
                                   (0.95, 0.6, 0.7), (0.25, 0.25, 0.3)]))
        q = [(p[0] - dx * w / 2, p[1] - h, p[2] - dz * w / 2), (p[0] + dx * w / 2, p[1] - h, p[2] + dz * w / 2),
             (p[0] + dx * w / 2, p[1], p[2] + dz * w / 2), (p[0] - dx * w / 2, p[1], p[2] - dz * w / 2)]
        B.quad_uv('fabric', q, [(0, v0), (w, v0), (w, v1), (0, v1)], col, 'nb')


BUILDERS = {
    'aircon': aircon, 'aircon_roof': lambda B, p, y, r, **k: aircon(B, p, y, r, roof=True), 'wall_lamp': wall_lamp,
    'street_lamp': street_lamp, 'bench': bench, 'bollard': bollard, 'planter': planter, 'dumpster': dumpster,
    'igloo': igloo, 'trash_bin': trash_bin, 'table_set': table_set, 'bar_table_set': bar_table_set, 'parasol': parasol, 'tree': tree,
    'fountain': fountain, 'kiosk': kiosk, 'stall': stall, 'pallet_bricks': pallet_bricks, 'pallet_stack': pallet_stack,
    'sand_pile': sand_pile, 'skip': skip, 'site_hut': site_hut, 'jersey': jersey, 'crate_stack': crate_stack,
    'trash_bags': trash_bags, 'bus_shelter': bus_shelter,
}
