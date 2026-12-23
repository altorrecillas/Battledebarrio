"""Procedural Mediterranean buildings: facades with real depth (reveals, frames, sills, shutters,
blinds, balconies with railings, cornices, bands, stone bases, quoins, drainpipes, cables, shop fronts
with roller shutters, fascia signs, awnings, portals) + parapets / tiled roofs.

Game coordinates (X east, Y up, Z south). See geo.py for the Builder API.
"""
import math

from . import palette as PAL
from .geo import Frame, rect_decompose, v_add
import signs as SG

H_GROUND = 4.2
H_FLOOR = 3.15
REVEAL = 0.24          # window reveal depth (thick old walls)
BASE_OUT = 0.045       # stone base (zocalo) protrusion


class Lot:
    """A building on an axis-aligned rectangle (x0, z0, x1, z1)."""

    def __init__(self, lid, rect, floors, sides, style=None, roof='auto', ground=None, uppers=None,
                 enter=False, h_ground=H_GROUND, h_floor=H_FLOOR, collider=True, extra=None):
        self.id = lid
        self.x0, self.z0, self.x1, self.z1 = rect
        assert self.x1 > self.x0 and self.z1 > self.z0, lid
        self.floors = floors
        self.sides = sides
        self.style = dict(style or {})
        self.roof = roof
        self.ground = ground or {}
        self.uppers = uppers or {}
        self.enter = enter
        self.h_ground = h_ground
        self.h_floor = h_floor
        self.collider = collider
        self.extra = extra or {}
        self.neighbor_h = {}   # side -> neighbour wall height (for party walls)

    @property
    def wall_h(self):
        return self.h_ground + (self.floors - 1) * self.h_floor if self.floors > 0 else self.h_ground

    def side_frame(self, side):
        """(frame, width) for side N/E/S/W; frame origin = left end seen from outside."""
        x0, z0, x1, z1 = self.x0, self.z0, self.x1, self.z1
        if side == 'N':
            fr = Frame.facade(0.0, -1.0, (x1, 0.0, z0)); W = x1 - x0
        elif side == 'S':
            fr = Frame.facade(0.0, 1.0, (x0, 0.0, z1)); W = x1 - x0
        elif side == 'E':
            fr = Frame.facade(1.0, 0.0, (x1, 0.0, z1)); W = z1 - z0
        else:
            fr = Frame.facade(-1.0, 0.0, (x0, 0.0, z0)); W = z1 - z0
        fr.u0 = fr.O[0] * fr.U[0] + fr.O[2] * fr.U[2]
        return fr, W


# ---------------------------------------------------------------------------- style
def resolve_style(lot, rng):
    s = lot.style
    out = {}
    out['color'] = s.get('color') or rng.choice(['ocre', 'terracota', 'rosa', 'salmon', 'azul', 'blanco',
                                                 'crema', 'amarillo', 'ocre', 'blanco', 'beige', 'verde'])
    out['tint'] = PAL.jitter(PAL.FACADE[out['color']], rng, 0.04)
    out['plaster'] = s.get('plaster') or rng.choice(['plaster', 'plaster', 'plaster', 'plaster_old'])
    out['trim'] = PAL.TRIM[s.get('trim') or rng.choice(['blanco', 'crema', 'piedra', 'blanco'])]
    out['base'] = s.get('base') or rng.choice(['stone', 'stone', 'paint', 'stone'])
    out['base_h'] = s.get('base_h', rng.choice([0.7, 0.9, 1.1]))
    out['windows'] = s.get('windows') or rng.choice(['shutters', 'blinds', 'blinds', 'mixed'])
    out['shutter'] = PAL.SHUTTER[s.get('shutter') or rng.choice(['verde', 'marron', 'azul', 'verde', 'blanco', 'beige', 'burdeos', 'verde_claro'])]
    out['blind'] = PAL.SHUTTER[s.get('blind') or rng.choice(['blanco', 'beige', 'gris', 'beige', 'marron'])]
    out['frame'] = PAL.FRAME[s.get('frame') or rng.choice(['blanco', 'marron', 'aluminio', 'blanco', 'verde'])]
    out['balcony_p'] = s.get('balcony_p', rng.choice([0.35, 0.55, 0.75, 1.0]))
    out['corrido'] = s.get('corrido', rng.random() < 0.3)
    out['cornice'] = s.get('cornice') or rng.choice(['classic', 'simple', 'classic', 'eave'])
    out['quoins'] = s.get('quoins', rng.random() < 0.35)
    out['bands'] = s.get('bands', rng.random() < 0.7)
    out['surround'] = s.get('surround', rng.random() < 0.75)
    out['bay'] = s.get('bay', rng.uniform(3.1, 3.7))
    out['win_w'] = s.get('win_w', rng.uniform(1.05, 1.3))
    out['shops'] = s.get('shops', 0.65)
    out['pipe_color'] = rng.choice([(0.35, 0.36, 0.36), (0.18, 0.18, 0.18), (0.55, 0.5, 0.42)])
    out['roof'] = lot.roof if lot.roof != 'auto' else rng.choice(['flat', 'flat', 'gable', 'hip'])
    out['parapet'] = s.get('parapet', 1.0)
    return out


# ---------------------------------------------------------------------------- openings
class Op:
    __slots__ = ('kind', 'u0', 'v0', 'u1', 'v1', 'p')

    def __init__(self, kind, u0, v0, u1, v1, **p):
        self.kind, self.u0, self.v0, self.u1, self.v1, self.p = kind, u0, v0, u1, v1, p

    @property
    def w(self):
        return self.u1 - self.u0

    @property
    def h(self):
        return self.v1 - self.v0

    @property
    def uc(self):
        return (self.u0 + self.u1) * 0.5


def bay_centers(W, bay, margin=0.95):
    if W < 2.6:
        return []
    n = max(1, int((W - 2 * margin) / bay + 0.5))
    span = W - 2 * margin
    return [margin + (i + 0.5) * span / n for i in range(n)]


def plan_upper(lot, side, kind, W, st, rng):
    ops = []
    centers = bay_centers(W, st['bay'])
    ww = st['win_w']
    spec = lot.uppers.get(side, {})
    for f in range(1, lot.floors):
        y = lot.h_ground + (f - 1) * lot.h_floor
        corrido = st['corrido'] and f == 1 and kind == 'street' and W > 6
        for i, c in enumerate(centers):
            if kind == 'side' and rng.random() < 0.35:
                continue
            if spec.get('skip') and (f, i) in spec['skip']:
                continue
            bal = kind == 'street' and (corrido or rng.random() < st['balcony_p'] * (1.0 if f == 1 else 0.75))
            if spec.get('no_balcony'):
                bal = False
            if spec.get('huecos'):          # fijados a mano: 'b' balcón, 'v' ventana (casas amuebladas por dentro)
                bal = spec['huecos'][i] == 'b'
            if bal:
                ops.append(Op('balcony', c - ww / 2, y + 0.04, c + ww / 2, y + 2.35, floor=f, bay=i,
                              corrido=corrido))
            else:
                ops.append(Op('window', c - ww / 2, y + 0.95, c + ww / 2, y + 2.3, floor=f, bay=i))
    return ops


def plan_ground(lot, side, kind, W, st, rng, ctx):
    """Ground floor openings. lot.ground[side] may be a list of dicts {type, u0, u1, ...} or 'auto'."""
    g = lot.ground.get(side, 'auto')
    hg = lot.h_ground
    ops = []
    if isinstance(g, list):
        for d in g:
            t = d['type']
            u0, u1 = d['u0'], d['u1']
            if t == 'shop':
                ops.append(Op('shop', u0, 0.0, u1, d.get('h', 3.1), sign=d.get('sign'), shutter=d.get('shutter'),
                              awning=d.get('awning'), interior=d.get('interior', True)))
            elif t == 'door':
                ops.append(Op('door', u0, 0.0, u1, d.get('h', 2.75), open=d.get('open', False)))
            elif t == 'opening':   # walkable doorway (no door leaves)
                ops.append(Op('opening', u0, 0.0, u1, d.get('h', 2.6), depth=d.get('depth', REVEAL)))
            elif t == 'arch':
                ops.append(Op('arch', u0, 0.0, u1, d.get('h', 3.6), depth=d.get('depth', REVEAL)))
            elif t == 'window':
                ops.append(Op('gwindow', u0, d.get('v0', 1.0), u1, d.get('v1', 2.5), grille=d.get('grille', True)))
            elif t == 'garage':
                ops.append(Op('garage', u0, 0.0, u1, d.get('h', 2.6)))
            elif t == 'bar':
                ops.append(Op('barfront', u0, 0.0, u1, d.get('h', 3.1)))
        return ops
    if g == 'none' or kind == 'blank':
        return ops
    centers = bay_centers(W, st['bay'])
    if not centers:
        return ops
    door_i = rng.randrange(len(centers)) if kind == 'street' else -1
    i = 0
    while i < len(centers):
        c = centers[i]
        if i == door_i:
            ops.append(Op('door', c - 0.72, 0.0, c + 0.72, 2.8, open=False))
            i += 1
            continue
        r = rng.random()
        if kind == 'street' and r < st['shops']:
            # maybe merge with next bay
            if i + 1 < len(centers) and i + 1 != door_i and rng.random() < 0.35:
                u0 = c - 1.25
                u1 = centers[i + 1] + 1.25
                i += 2
            else:
                u0, u1 = c - 1.3, c + 1.3
                i += 1
            ops.append(Op('shop', u0, 0.0, u1, 3.1, sign=ctx.next_sign(rng), shutter=None, awning=None,
                          interior=True))
            continue
        if r < 0.85:
            ops.append(Op('gwindow', c - 0.6, 1.05, c + 0.6, 2.55, grille=True))
        else:
            ops.append(Op('garage', c - 1.3, 0.0, c + 1.3, 2.6))
        i += 1
    return ops


# ---------------------------------------------------------------------------- facade parts
def wall_cells(B, fr, W, v0, v1, holes, st, mat, tint, base_h, mode='lm'):
    """Wall surface of [0,W]x[v0,v1] minus holes; the band below base_h becomes a stone/painted base."""
    if base_h > 0:
        # clamp the base under the lowest raised opening (ground windows)
        raised = [o.v0 for o in holes if o.v0 > 0.05]
        if raised:
            base_h = min(base_h, min(raised) - 0.12)
        base_h = max(base_h, 0.0)
    if base_h > 0.05:
        base_mat = 'stone' if st['base'] == 'stone' else mat
        base_tint = (0.95, 0.92, 0.88) if st['base'] == 'stone' else tuple(c * 0.72 for c in tint)
        cuts = sorted((max(0.0, o.u0), min(W, o.u1)) for o in holes if o.v0 < base_h)
        u = 0.0
        segs = []
        for (a, b) in cuts:
            if a > u + 0.02:
                segs.append((u, a))
            u = max(u, b)
        if W > u + 0.02:
            segs.append((u, W))
        for (a, b) in segs:
            B.box_frame(base_mat, fr, a, b, 0.0, base_h, 0.0, BASE_OUT, PAL.rgba(base_tint), mode, faces='f')
            B.box_frame(base_mat, fr, a, b, 0.0, base_h, 0.0, BASE_OUT, PAL.rgba(base_tint), 'vc', faces='tlr')
    else:
        base_h = 0.0
    lo = max(v0, base_h)
    hs = [(o.u0, max(o.v0, lo) - lo, o.u1, o.v1 - lo) for o in holes if o.v1 > lo]
    for (a, b, c, d) in rect_decompose(W, v1 - lo, hs):
        pts = [fr.p(a, b + lo), fr.p(c, b + lo), fr.p(c, d + lo), fr.p(a, d + lo)]
        B.poly(mat, pts, PAL.rgba(tint), mode, frame=fr)
    return base_h


def reveal(B, fr, op, depth, mat, tint, bottom=True, top=True, w_out=0.0, mode='vc'):
    u0, u1, v0, v1 = op.u0, op.u1, op.v0, op.v1
    d = -depth
    c = PAL.rgba(tint)
    # (front = counter-clockwise / right-hand rule; d < w_out)
    # left jamb (faces +U)
    B.poly(mat, [fr.p(u0, v0, w_out), fr.p(u0, v0, d), fr.p(u0, v1, d), fr.p(u0, v1, w_out)], c, mode, frame=fr)
    # right jamb (faces -U)
    B.poly(mat, [fr.p(u1, v0, d), fr.p(u1, v0, w_out), fr.p(u1, v1, w_out), fr.p(u1, v1, d)], c, mode, frame=fr)
    if top:   # soffit (faces -V)
        B.poly(mat, [fr.p(u0, v1, d), fr.p(u1, v1, d), fr.p(u1, v1, w_out), fr.p(u0, v1, w_out)], c, mode, frame=fr)
    if bottom:  # sill reveal (faces +V)
        B.poly(mat, [fr.p(u0, v0, w_out), fr.p(u1, v0, w_out), fr.p(u1, v0, d), fr.p(u0, v0, d)], c, mode, frame=fr)


def surround(B, fr, op, st, width=0.14, out=0.028, sill=True, lintel=True):
    t = PAL.rgba(st['trim'])
    u0, u1, v0, v1 = op.u0, op.u1, op.v0, op.v1
    vb = v0 - (0.06 if sill else 0.0)
    B.box_frame('plaster', fr, u0 - width, u0, vb, v1 + width, 0.0, out, t, 'vc', faces='frlt')
    B.box_frame('plaster', fr, u1, u1 + width, vb, v1 + width, 0.0, out, t, 'vc', faces='frlt')
    B.box_frame('plaster', fr, u0, u1, v1, v1 + width, 0.0, out, t, 'vc', faces='ftb')
    if lintel:
        # small cornice over the window (guardapolvo)
        B.box_frame('plaster', fr, u0 - width - 0.06, u1 + width + 0.06, v1 + width, v1 + width + 0.07,
                    0.0, out + 0.05, t, 'vc', faces='frltb')


def sill(B, fr, op, st, ext=0.09, out=0.07):
    c = PAL.rgba((0.95, 0.92, 0.86))
    B.box_frame('stone_smooth', fr, op.u0 - ext, op.u1 + ext, op.v0 - 0.06, op.v0, -0.03, out, c, 'vc',
                faces='frltb')


class _Nada:
    """Constructor mudo: se llama a una pieza solo para gastar el mismo azar y que el resto del mapa no cambie."""
    def __getattr__(self, _):
        return lambda *a, **k: None


def ventana_abierta(B, fr, op, depth, st):
    """Hueco de verdad (Lot.extra['abiertas']): cerco y dos hojas acristaladas abiertas hacia dentro. Se ve, se dispara y se pasa."""
    u0, u1, v0, v1, d, fw = op.u0, op.u1, op.v0, op.v1, -depth, 0.055
    fc = PAL.rgba(st['frame'])
    B.box_frame('paint', fr, u0, u0 + fw, v0, v1, d - 0.02, d + 0.07, fc, 'vc', faces='frlk')
    B.box_frame('paint', fr, u1 - fw, u1, v0, v1, d - 0.02, d + 0.07, fc, 'vc', faces='frlk')
    B.box_frame('paint', fr, u0 + fw, u1 - fw, v1 - fw, v1, d - 0.02, d + 0.07, fc, 'vc', faces='fbk')
    B.box_frame('paint', fr, u0 + fw, u1 - fw, v0, v0 + 0.03, d - 0.02, d + 0.07, fc, 'vc', faces='ftk')
    hw = (op.w - 2 * fw) / 2
    p0, p1 = v0 + 0.04, v1 - fw - 0.01
    for s, ang in ((0, math.radians(97)), (1, math.radians(84))):       # abiertas de par en par, una algo menos que la otra
        c, k = math.cos(ang), -math.sin(ang)                             # la hoja va del gozne hacia dentro (w negativo)
        eje = 1 if s == 0 else -1
        O = fr.p(u0 + fw if s == 0 else u1 - fw, 0.0, d - 0.02)
        U = tuple(fr.U[i] * c * eje + fr.W[i] * k for i in range(3))
        W = (U[2], 0.0, -U[0])
        H = Frame(O, U, (0, 1, 0), W)
        m = 0.06
        zoc = 0.5 if op.h > 2.0 else m                                   # balconera: zócalo macizo abajo
        for (a, b_, q0, q1) in ((0, m, p0, p1), (hw - m, hw, p0, p1), (m, hw - m, p1 - m, p1), (m, hw - m, p0, p0 + zoc)):
            B.box_frame('paint', H, a, b_, q0, q1, -0.02, 0.02, fc, 'vc')
        if op.h > 2.0:
            B.box_frame('paint', H, m, hw - m, p1 - 0.5, p1 - 0.45, -0.018, 0.018, fc, 'vc', faces='fktb')
        for cara in (1, -1):                                             # el cristal, por las dos caras
            q = [H.p(m, p0 + zoc, 0.0), H.p(hw - m, p0 + zoc, 0.0), H.p(hw - m, p1 - m, 0.0), H.p(m, p1 - m, 0.0)]
            B.quad_uv('shopglass', q[::cara], [(0, 0), (1, 0), (1, 1), (0, 1)][::cara], (1, 1, 1, 0.5), 'nb')


def window_unit(B, fr, op, depth, st, rng, kind='window'):
    """Frame + glass + mullion + blind/shutters inside the reveal."""
    if op.p.get('abierta'):
        ventana_abierta(B, fr, op, depth, st)
        B = _Nada()
    u0, u1, v0, v1 = op.u0, op.u1, op.v0, op.v1
    d = -depth
    fw = 0.055
    fc = PAL.rgba(st['frame'])
    # outer frame
    B.box_frame('paint', fr, u0, u0 + fw, v0, v1, d, d + 0.07, fc, 'vc', faces='frl')
    B.box_frame('paint', fr, u1 - fw, u1, v0, v1, d, d + 0.07, fc, 'vc', faces='frl')
    B.box_frame('paint', fr, u0 + fw, u1 - fw, v1 - fw, v1, d, d + 0.07, fc, 'vc', faces='fb')
    B.box_frame('paint', fr, u0 + fw, u1 - fw, v0, v0 + fw, d, d + 0.07, fc, 'vc', faces='ft')
    # mullion (2 leaves) + transom on tall windows
    um = (u0 + u1) * 0.5
    B.box_frame('paint', fr, um - 0.03, um + 0.03, v0 + fw, v1 - fw, d + 0.01, d + 0.065, fc, 'vc', faces='frl')
    if op.h > 2.0:
        vt = v1 - 0.5
        B.box_frame('paint', fr, u0 + fw, u1 - fw, vt - 0.025, vt + 0.025, d + 0.01, d + 0.065, fc, 'vc', faces='ftb')
    # glass (one quad, runtime reflective; alpha channel = window id for variation)
    gid = rng.random()
    B.quad_uv('glass', [fr.p(u0 + fw, v0 + fw, d + 0.03), fr.p(u1 - fw, v0 + fw, d + 0.03),
                        fr.p(u1 - fw, v1 - fw, d + 0.03), fr.p(u0 + fw, v1 - fw, d + 0.03)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, gid), 'nb')
    # shutters / blinds
    mode = st['windows']
    if mode == 'mixed':
        mode = 'shutters' if rng.random() < 0.5 else 'blinds'
    if mode == 'blinds' or kind == 'gwindow':
        frac = rng.choice([0.0, 0.25, 0.4, 0.6, 0.75, 1.0, 0.5, 0.33])
        if frac > 0.02:
            vb = v1 - (op.h - 0.02) * frac
            bc = PAL.rgba(st['blind'])
            # roller blind slats (louver texture), in front of the glass
            B.quad_uv('louver', [fr.p(u0 + 0.01, vb, d + 0.11), fr.p(u1 - 0.01, vb, d + 0.11),
                                 fr.p(u1 - 0.01, v1, d + 0.11), fr.p(u0 + 0.01, v1, d + 0.11)],
                      [(0, 0), (op.w, 0), (op.w, v1 - vb), (0, v1 - vb)], bc, 'vc')
            B.box_frame('paint', fr, u0 + 0.01, u1 - 0.01, vb - 0.035, vb, d + 0.08, d + 0.12, bc, 'vc', faces='ftb')
            # blind guides
            B.box_frame('paint', fr, u0, u0 + 0.025, v0, v1, d + 0.07, d + 0.13, fc, 'vc', faces='fr')
            B.box_frame('paint', fr, u1 - 0.025, u1, v0, v1, d + 0.07, d + 0.13, fc, 'vc', faces='fl')
    else:
        # hinged louvered shutters, open flat against the wall (or one closed)
        sc = PAL.rgba(PAL.jitter(st['shutter'], rng, 0.08))
        hw = op.w / 2
        state = rng.random()
        for side in (0, 1):
            closed = state < 0.15 or (state < 0.3 and side == 1)
            if closed:
                a = u0 + 0.01 if side == 0 else um
                b_ = um if side == 0 else u1 - 0.01
                B.box_frame('louver', fr, a, b_, v0 + 0.01, v1 - 0.01, d + 0.1, d + 0.14, sc, 'vc', faces='frlt')
            else:
                if side == 0:
                    a, b_ = u0 - hw - 0.02, u0 - 0.02
                else:
                    a, b_ = u1 + 0.02, u1 + hw + 0.02
                B.box_frame('louver', fr, a, b_, v0 + 0.02, v1 - 0.02, 0.03, 0.065, sc, 'vc', faces='frlt')
                # hinges / holdback
                hx = b_ if side == 0 else a
                B.box_frame('iron', fr, hx - 0.03, hx + 0.03, v0 + 0.3, v0 + 0.34, 0.0, 0.05, (0.05, 0.05, 0.05, 1), 'vc', faces='ft')


def railing(B, fr, u0, u1, w0, w1, vbase, h=1.0, spacing=0.115, sides=True, color=(0.035, 0.035, 0.035, 1.0), both=False):
    """Iron balcony railing in the facade frame: front along u at w1, sides along w at u0/u1.
    both=True also emits the back faces (railings seen from both sides, e.g. roof terraces)."""
    c = color
    t = 0.022
    top = vbase + h
    k = 'k' if both else ''
    # top rails (flat bar) and bottom rails
    B.box_frame('iron', fr, u0, u1, top - 0.03, top, w1 - 0.025, w1 + 0.01, c, 'vc', faces='frltb' + k)
    B.box_frame('iron', fr, u0, u1, vbase + 0.09, vbase + 0.115, w1 - 0.02, w1, c, 'vc', faces='frtb' + k)
    if sides:
        for uu in (u0, u1):
            B.box_frame('iron', fr, uu - 0.012, uu + 0.012, top - 0.03, top, w0, w1, c, 'vc', faces='lrtb')
            B.box_frame('iron', fr, uu - 0.01, uu + 0.01, vbase + 0.09, vbase + 0.115, w0, w1, c, 'vc', faces='lrtb')
    # balusters
    n = max(2, int((u1 - u0) / spacing))
    for i in range(n + 1):
        uu = u0 + (u1 - u0) * i / n
        B.box_frame('iron', fr, uu - t / 2, uu + t / 2, vbase, top - 0.03, w1 - 0.02, w1, c, 'vc', faces='frl' + k)
    if sides:
        m = max(1, int((w1 - w0) / spacing))
        for uu in (u0, u1):
            for i in range(1, m):
                ww = w0 + (w1 - w0) * i / m
                B.box_frame('iron', fr, uu - t / 2, uu + t / 2, vbase, top - 0.03, ww - t / 2, ww + t / 2, c, 'vc',
                            faces='frlk')


def flower_pots(B, fr, u0, u1, w, v, rng, n=None, sill=False):
    n = n if n is not None else rng.randint(1, 4)
    # env-kit pots (vegetation agent): geraniums sit on the balcony floor; on narrow sills a smaller pot,
    # gitanillas hang towards the street (their local +Z = outwards = fr.W)
    if 'pot_geraniums_01' in B.kit:
        yaw_out = math.atan2(fr.W[0], fr.W[2])
        for i in range(n):
            uu = u0 + (u1 - u0) * (i + 0.5 + rng.uniform(-0.15, 0.15)) / n
            hang = 'pot_gitanilla_01' in B.kit and rng.random() < (0.45 if not sill else 0.3)
            pid = 'pot_gitanilla_01' if hang else 'pot_geraniums_01'
            sc = rng.uniform(0.62, 0.72) if sill else rng.uniform(0.85, 1.0)
            depth = B.kit[pid]['size'][2] * sc
            ww = (w + depth * 0.5 + 0.01) if sill else max(w, depth * 0.5 + 0.06)
            B.kitprop(pid, fr.p(uu, v, ww), yaw_out + rng.uniform(-0.35, 0.35), sc)
        return
    for i in range(n):
        uu = u0 + (u1 - u0) * (i + 0.5 + rng.uniform(-0.2, 0.2)) / n
        r = rng.uniform(0.11, 0.17)
        base = fr.p(uu, v, w)
        tc = PAL.rgba(PAL.jitter((0.55, 0.22, 0.12), rng, 0.15))
        B.cylinder('stone_smooth', base, r * 0.75, r * 1.6, seg=8, color=tc, mode='vc', radius_top=r,
                   caps=(False, True))
        # plant: crossed cards with the foliage atlas (geranium / ivy)
        kind = rng.choice([0, 0, 1, 2])
        plant(B, v_add(base, (0.0, r * 1.5, 0.0)), r * 2.6, kind, rng)


def plant(B, base, size, kind, rng, mode='nb'):
    """Two crossed alpha cards. foliage atlas row 0: 0 geranium, 1 ivy, 2 gitanilla (pink), 3 white geranium."""
    col0 = kind * 0.25
    uvs = [(col0 + 0.004, 0.004), (col0 + 0.246, 0.004), (col0 + 0.246, 0.246), (col0 + 0.004, 0.246)]
    a0 = rng.uniform(0, math.pi)
    for k in range(2):
        a = a0 + k * math.pi / 2
        dx, dz = math.cos(a) * size / 2, math.sin(a) * size / 2
        p0 = (base[0] - dx, base[1] - size * 0.15, base[2] - dz)
        p1 = (base[0] + dx, base[1] - size * 0.15, base[2] + dz)
        p2 = (base[0] + dx, base[1] + size * 0.8, base[2] + dz)
        p3 = (base[0] - dx, base[1] + size * 0.8, base[2] - dz)
        B.quad_uv('foliage', [p0, p1, p2, p3], uvs, (1, 1, 1, 1), mode)


def balcony(B, fr, op, st, rng, depth_bal=None):
    u0, u1, v0 = op.u0, op.u1, op.v0
    ext = 0.32
    bd = depth_bal or rng.uniform(0.45, 0.7)
    slab_c = PAL.rgba((0.92, 0.88, 0.8))
    a, b_ = u0 - ext, u1 + ext
    if op.p.get('corrido'):
        a, b_ = op.p['ca'], op.p['cb']
    vs = v0 - 0.04
    B.box_frame('stone_smooth', fr, a, b_, vs - 0.14, vs, 0.0, bd, slab_c, 'vc', faces='frltb')
    # moulded edge
    B.box_frame('stone_smooth', fr, a - 0.03, b_ + 0.03, vs - 0.06, vs - 0.0, bd, bd + 0.03, slab_c, 'vc', faces='fltrb')
    # corbels (mensulas)
    for uu in (a + 0.18, b_ - 0.18):
        pts_side = []
        for k in range(2):
            ww = 0.0 if k == 0 else bd * 0.8
            pts_side.append(ww)
        cc = PAL.rgba(st['trim'])
        # tapered corbel = 2 stacked boxes
        B.box_frame('plaster', fr, uu - 0.07, uu + 0.07, vs - 0.34, vs - 0.14, 0.0, bd * 0.35, cc, 'vc', faces='frlb')
        B.box_frame('plaster', fr, uu - 0.07, uu + 0.07, vs - 0.22, vs - 0.14, bd * 0.35, bd * 0.75, cc, 'vc', faces='frlb')
    railing(B, fr, a + 0.03, b_ - 0.03, 0.0, bd - 0.03, vs, h=1.0, both=bool(op.p.get('abierta')))
    op.p['slab'] = (a, b_, bd, vs)          # for the set dressing placed later (specials.facade_dressing)
    if rng.random() < 0.55:
        flower_pots(B, fr, a + 0.1, b_ - 0.1, bd - 0.2, vs, rng)
        op.p['pots'] = True
    return (a, b_, bd)


def shopfront(B, fr, op, st, rng, ctx):
    u0, u1, v0, v1 = op.u0, op.u1, op.v0, op.v1
    depth = 0.34
    # aluminium / painted frame + glass + door
    fc = PAL.rgba(rng.choice([PAL.FRAME['aluminio'], PAL.FRAME['negro'], PAL.FRAME['marron'], PAL.FRAME['verde']]))
    d = -depth
    B.box_frame('paint', fr, u0, u0 + 0.07, v0, v1, d, d + 0.08, fc, 'vc', faces='frl')
    B.box_frame('paint', fr, u1 - 0.07, u1, v0, v1, d, d + 0.08, fc, 'vc', faces='frl')
    B.box_frame('paint', fr, u0, u1, v1 - 0.08, v1, d, d + 0.08, fc, 'vc', faces='fb')
    B.box_frame('paint', fr, u0, u1, v0, v0 + 0.35, d, d + 0.08, fc, 'vc', faces='ft')
    du = u0 + op.w * rng.choice([0.25, 0.5, 0.7])
    B.box_frame('paint', fr, du - 0.04, du + 0.04, v0, v1, d, d + 0.09, fc, 'vc', faces='frl')
    B.box_frame('paint', fr, u0, u1, v1 - 0.65, v1 - 0.6, d, d + 0.09, fc, 'vc', faces='ftb')
    gid = rng.random()
    # roller shutter
    sh = op.p.get('shutter')
    if sh is None:
        sh = rng.choice([0.0, 0.0, 0.15, 0.3, 1.0, 1.0, 0.6])
    # escaparates destacados (ctx.showcase: puntos (x, z) del frente): persiana subida y luz dada. El azar se
    # consume igual que sin destacar (sh original), para no cambiar el resto de la fachada
    cx_, _, cz_ = fr.p((u0 + u1) / 2, 0.0)
    show = any(abs(cx_ - sx) < 1.2 and abs(cz_ - sz) < 1.6 for (sx, sz) in getattr(ctx, 'showcase', ()))
    she = 0.06 if show else sh
    # escaparate: vidrio transparente con Fresnel ('shopglass') si detrás hay tienda y la persiana no lo tapa
    gm = 'shopglass' if op.p.get('interior', True) and she < 0.95 else 'glass'
    B.quad_uv(gm, [fr.p(u0 + 0.07, v0 + 0.35, d + 0.04), fr.p(u1 - 0.07, v0 + 0.35, d + 0.04),
                   fr.p(u1 - 0.07, v1 - 0.08, d + 0.04), fr.p(u0 + 0.07, v1 - 0.08, d + 0.04)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.5 + gid * 0.5), 'nb')
    if op.p.get('interior', True):
        # tiendas abiertas: más de la mitad con la luz dada (son las ocho de la tarde)
        lit = sh < 0.5 and rng.random() < 0.65
        interior_box(B, fr, op, depth, 2.6, rng, lit=lit or show, kind=SHOP_KIND.get(op.p.get('sign'), 0))
    if sh > 0.02:
        vb = v1 - (v1 - v0) * she
        stint = PAL.rgba(rng.choice([(0.85, 0.85, 0.82), (0.55, 0.62, 0.55), (0.6, 0.65, 0.75), (0.8, 0.75, 0.6),
                                     (0.72, 0.72, 0.72)]))
        B.quad_uv('shutter_metal', [fr.p(u0, vb, -0.09), fr.p(u1, vb, -0.09), fr.p(u1, v1, -0.09), fr.p(u0, v1, -0.09)],
                  [(fr.u0 + u0, vb), (fr.u0 + u1, vb), (fr.u0 + u1, v1), (fr.u0 + u0, v1)], stint, 'lm')
        B.box_frame('paint', fr, u0, u1, vb - 0.05, vb, -0.12, -0.06, PAL.rgba((0.2, 0.2, 0.2)), 'vc', faces='ftb')
        if she > 0.9:
            ctx.closed_shutters.append((fr, u0, u1, v0, v1))
    # shutter guides
    for uu in (u0 + 0.02, u1 - 0.02):
        B.box_frame('paint', fr, uu - 0.025, uu + 0.025, v0, v1, -0.12, -0.06, PAL.rgba((0.3, 0.3, 0.3)), 'vc', faces='frl')
    # fascia sign
    sign = op.p.get('sign')
    if sign is not None and sign >= 0:
        sv0 = v1 + 0.16
        sv1 = min(v1 + 0.78, ctx.h_ground_of_current - 0.1)
        su0, su1 = u0 - 0.05, u1 + 0.05
        uvr = SG.rect_uv(SG.fascia_rect(sign))
        P = fr.p
        B.quad_uv('signs', [P(su0, sv0, 0.09), P(su1, sv0, 0.09), P(su1, sv1, 0.09), P(su0, sv1, 0.09)],
                  [(uvr[0], uvr[1]), (uvr[2], uvr[1]), (uvr[2], uvr[3]), (uvr[0], uvr[3])], (1, 1, 1, 1), 'vc')
        edge = (uvr[0], uvr[1])
        for pts in ([P(su0, sv0, 0.0), P(su0, sv0, 0.09), P(su0, sv1, 0.09), P(su0, sv1, 0.0)],
                    [P(su1, sv0, 0.09), P(su1, sv0, 0.0), P(su1, sv1, 0.0), P(su1, sv1, 0.09)],
                    [P(su0, sv1, 0.09), P(su1, sv1, 0.09), P(su1, sv1, 0.0), P(su0, sv1, 0.0)],
                    [P(su0, sv0, 0.0), P(su1, sv0, 0.0), P(su1, sv0, 0.09), P(su0, sv0, 0.09)]):
            B.quad_uv('signs', pts, [edge] * 4, (1, 1, 1, 1), 'vc')
    # awning
    aw = op.p.get('awning')
    if aw is None:
        aw = rng.random() < 0.45
    if aw:
        awning(B, fr, u0 - 0.15, u1 + 0.15, v1 + 0.05 if sign is None else v1 + 0.12, rng)


def awning(B, fr, u0, u1, v_top, rng, proj=None, drop=None, row=None):
    proj = proj or rng.uniform(1.0, 1.5)
    drop = drop or proj * rng.uniform(0.45, 0.65)
    row = row if row is not None else rng.randrange(PAL.AWNING_ROWS)
    rv0 = row / PAL.AWNING_ROWS
    rv1 = (row + 0.86) / PAL.AWNING_ROWS
    W = u1 - u0
    P = fr.p
    v_low = v_top - drop
    # sloped canvas (stripes run down the slope: u across)
    B.quad_uv('fabric', [P(u0, v_low, proj), P(u1, v_low, proj), P(u1, v_top, 0.02), P(u0, v_top, 0.02)],
              [(0, rv0), (W, rv0), (W, rv1), (0, rv1)], (1, 1, 1, 1), 'vc')
    # valance (front flap)
    vv0 = (row + 0.88) / PAL.AWNING_ROWS
    vv1 = (row + 0.995) / PAL.AWNING_ROWS
    B.quad_uv('fabric', [P(u0, v_low - 0.24, proj + 0.01), P(u1, v_low - 0.24, proj + 0.01),
                         P(u1, v_low, proj + 0.01), P(u0, v_low, proj + 0.01)],
              [(0, vv0), (W, vv0), (W, vv1), (0, vv1)], (1, 1, 1, 1), 'vc')
    # side cheeks (triangles)
    for uu, flip in ((u0, False), (u1, True)):
        tri = [P(uu, v_low, proj), P(uu, v_top, 0.02), P(uu, v_low, 0.02)]
        if flip:
            tri = list(reversed(tri))
        B.quad_uv('fabric', tri, [(0, rv0), (proj, rv1), (0, rv1)] if not flip else [(0, rv1), (proj, rv1), (0, rv0)],
                  (0.9, 0.9, 0.9, 1), 'vc')
    # arms
    for uu in (u0 + 0.05, u1 - 0.05):
        B.tube('iron', [P(uu, v_top - drop * 1.6, 0.02), P(uu, v_low, proj - 0.05)], 0.012, seg=4,
               color=(0.1, 0.1, 0.1, 1))
    B.tube('iron', [P(u0, v_low + 0.01, proj - 0.03), P(u1, v_low + 0.01, proj - 0.03)], 0.015, seg=4,
           color=(0.1, 0.1, 0.1, 1))


# género de cada tienda según su rótulo (tools/world/signs.py FASCIA): lo pinta materials.js ('interior').
# 0 surtido, 1 cajas apiladas, 2 tarros y botellas, 3 textil doblado, 4 libros, 5 cajas de fruta, 6 vacío,
# 7 zapatería (zapatos a la vista en las baldas centrales, cajas de zapatos arriba y abajo)
SHOP_KIND = {0: 2, 1: 5, 2: 1, 3: 2, 4: 2, 5: 2, 6: 2, 7: 2, 9: 7, 10: 3, 11: 2, 13: 2, 14: 4, 15: 1, 16: 6, 19: 2}


def interior_box(B, fr, op, front_depth, deep, rng, lit=False, kind=0):
    """Interior de tienda tras el escaparate (material 'interior' de materials.js: estanterías con género, suelo
    de baldosa y, si está encendida, plafón en el techo, todo por procedimiento en el sombreador).
    UV0 en metros de cada cara (u a lo ancho, v hacia arriba / hacia dentro). COLOR_0: rgb = tono de la tienda
    (semilla del surtido), a = (cara * 2 + encendida + 0,5) / 16 con cara 0 fondo, 1 izquierda, 2 derecha,
    3 suelo, 4 techo. El tipo de género (`kind`, ver SHOP_KIND) va sumado a UV0.u como 100 · kind."""
    u0, u1, v0, v1 = op.u0 + 0.05, op.u1 - 0.05, op.v0, op.v1
    d0 = -front_depth - 0.05
    d1 = d0 - deep
    base = PAL.jitter((0.5, 0.42, 0.33), rng, 0.2)
    W, H, D = u1 - u0, v1 + 0.3 - v0, deep

    def col(face, k=1.0):
        return (base[0] * k, base[1] * k, base[2] * k, (face * 2 + (1 if lit else 0) + 0.5) / 16.0)
    P = fr.p
    ku = 100.0 * kind

    def iq(pts, uvs, c):
        B.quad_uv('interior', pts, [(u + ku, v) for (u, v) in uvs], c, 'nb')
    iq([P(u0, v0, d1), P(u1, v0, d1), P(u1, v1 + 0.3, d1), P(u0, v1 + 0.3, d1)],
       [(0, 0), (W, 0), (W, H), (0, H)], col(0))
    iq([P(u0, v0, d0), P(u0, v0, d1), P(u0, v1 + 0.3, d1), P(u0, v1 + 0.3, d0)],
       [(0, 0), (D, 0), (D, H), (0, H)], col(1))
    iq([P(u1, v0, d1), P(u1, v0, d0), P(u1, v1 + 0.3, d0), P(u1, v1 + 0.3, d1)],
       [(0, 0), (D, 0), (D, H), (0, H)], col(2))
    iq([P(u0, v0, d0), P(u1, v0, d0), P(u1, v0, d1), P(u0, v0, d1)],
       [(0, 0), (W, 0), (W, D), (0, D)], col(3, 0.7))
    iq([P(u0, v1 + 0.3, d1), P(u1, v1 + 0.3, d1), P(u1, v1 + 0.3, d0), P(u0, v1 + 0.3, d0)],
       [(0, 0), (W, 0), (W, D), (0, D)], col(4, 0.6))
    # baldas de verdad en la pared del fondo, a las mismas alturas que las pinta el sombreador (cada 0,42 m, tablero
    # de 2,8 cm): el género pintado queda apoyado en ellas y el canto y la sombra dan relieve al mirar de lado
    shelf_boards(iq, P, u0, u1, v0, min(v0 + 2.3, v1 + 0.2), d1, 0.27, col(6, 1.2), col(6, 0.5))
    # mobiliario de verdad (da profundidad y paralaje tras el cristal): góndola de género exenta (cara 5, con el
    # surtido del sombreador) y mostrador (cara 6) en el lado contrario, al fondo
    fr_rng = PAL.rng_for('shop_furn', round(fr.O[0], 2), round(fr.O[2], 2), round(u0, 2))
    if W >= 1.9:
        left = fr_rng.random() < 0.5
        gw = min(1.5, W * 0.48)
        gu0 = u0 + 0.3 if left else u1 - 0.3 - gw
        gd0 = d0 - fr_rng.uniform(0.75, 1.0)
        gh = fr_rng.uniform(1.25, 1.5)
        furniture_box(B, P, gu0, gu0 + gw, v0, v0 + gh, gd0 - 0.45, gd0, col(5), col(6, 0.55), ku)
        shelf_boards(iq, P, gu0, gu0 + gw, v0, v0 + gh - 0.1, gd0, 0.2, col(6, 1.2), col(6, 0.5))
        cw = min(1.3, W * 0.4)
        cu0 = u1 - 0.25 - cw if left else u0 + 0.25
        cd1 = d1 + fr_rng.uniform(0.45, 0.7)
        furniture_box(B, P, cu0, cu0 + cw, v0, v0 + 0.95, cd1, cd1 + 0.55, col(6, 0.8), col(6, 0.45), ku)


def shelf_boards(iq, P, u0, u1, v0, vmax, dw, depth, ctop, cunder, bay=0.42, t=0.028):
    """Tableros de balda (material 'interior', cara de mueble) que salen `depth` m de la pared en dw: cara de arriba,
    canto y cara de abajo. UV v = 0,5 (tono claro del mueble, sin zócalo)."""
    k = 1
    while v0 + bay * k + t <= vmax:
        vb = v0 + bay * k
        da, db = dw, dw + depth
        W = u1 - u0
        iq([P(u0, vb + t, db), P(u1, vb + t, db), P(u1, vb + t, da), P(u0, vb + t, da)],
           [(0, 0.5), (W, 0.5), (W, 0.5 + depth), (0, 0.5 + depth)], ctop)
        iq([P(u0, vb, db), P(u1, vb, db), P(u1, vb + t, db), P(u0, vb + t, db)],
           [(0, 0.5), (W, 0.5), (W, 0.5 + t), (0, 0.5 + t)], ctop)
        iq([P(u0, vb, da), P(u1, vb, da), P(u1, vb, db), P(u0, vb, db)],
           [(0, 0.5), (W, 0.5), (W, 0.5 + depth), (0, 0.5 + depth)], cunder)
        k += 1


def furniture_box(B, P, u0, u1, v0, v1, d0, d1, cfront, cside, ku=0.0):
    """Caja de mueble dentro de una tienda (material 'interior'): frente hacia el escaparate (+w), costados y
    tapa. UV0 en metros (u a lo ancho, v hacia arriba)."""
    W, H, D = u1 - u0, v1 - v0, d1 - d0
    B.quad_uv('interior', [P(u0, v0, d1), P(u1, v0, d1), P(u1, v1, d1), P(u0, v1, d1)],
              [(0 + ku, 0), (W + ku, 0), (W + ku, H), (0 + ku, H)], cfront, 'nb')
    B.quad_uv('interior', [P(u0, v0, d0), P(u0, v0, d1), P(u0, v1, d1), P(u0, v1, d0)],
              [(0 + ku, 0), (D + ku, 0), (D + ku, H), (0 + ku, H)], cside, 'nb')
    B.quad_uv('interior', [P(u1, v0, d1), P(u1, v0, d0), P(u1, v1, d0), P(u1, v1, d1)],
              [(0 + ku, 0), (D + ku, 0), (D + ku, H), (0 + ku, H)], cside, 'nb')
    B.quad_uv('interior', [P(u0, v1, d1), P(u1, v1, d1), P(u1, v1, d0), P(u0, v1, d0)],
              [(0 + ku, 0), (W + ku, 0), (W + ku, D), (0 + ku, D)], cside, 'nb')


def door_unit(B, fr, op, st, rng):
    u0, u1, v0, v1 = op.u0, op.u1, op.v0, op.v1
    depth = 0.3
    d = -depth
    # stone portal (jambs + lintel)
    sc = PAL.rgba((0.93, 0.9, 0.84))
    B.box_frame('stone_smooth', fr, u0 - 0.26, u0, v0, v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='frlt')
    B.box_frame('stone_smooth', fr, u1, u1 + 0.26, v0, v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='frlt')
    B.box_frame('stone_smooth', fr, u0, u1, v1, v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='fb')
    # step
    B.box_frame('stone_smooth', fr, u0 - 0.1, u1 + 0.1, 0.0, 0.12, -depth, 0.22, sc, 'vc', faces='ftlr')
    # door leaves
    wc = PAL.rgba(rng.choice([(0.9, 0.75, 0.6), (0.55, 0.62, 0.45), (0.5, 0.55, 0.7), (1.0, 1.0, 1.0), (0.7, 0.4, 0.3)]))
    vd = v1 - 0.55 if op.h > 2.6 else v1
    um = (u0 + u1) * 0.5
    for a, b_ in ((u0, um - 0.005), (um + 0.005, u1)):
        B.box_frame('wood_door', fr, a, b_, 0.12, vd, d, d + 0.06, wc, 'lm', faces='f')
        # raised panels
        B.box_frame('wood_door', fr, a + 0.1, b_ - 0.1, 0.4, vd * 0.45, d + 0.06, d + 0.085, wc, 'vc', faces='frltb')
        B.box_frame('wood_door', fr, a + 0.1, b_ - 0.1, vd * 0.52, vd - 0.15, d + 0.06, d + 0.085, wc, 'vc', faces='frltb')
    # handle / knocker
    B.box_frame('iron', fr, um + 0.05, um + 0.08, 1.0, 1.12, d + 0.06, d + 0.12, (0.25, 0.2, 0.1, 1), 'vc', faces='frlt')
    if vd < v1:
        # transom with iron grille
        B.box_frame('paint', fr, u0, u1, vd, vd + 0.06, d, d + 0.08, PAL.rgba(st['frame']), 'vc', faces='ftb')
        B.quad_uv('glass', [fr.p(u0, vd + 0.06, d + 0.02), fr.p(u1, vd + 0.06, d + 0.02),
                            fr.p(u1, v1, d + 0.02), fr.p(u0, v1, d + 0.02)], [(0, 0), (1, 0), (1, 1), (0, 1)],
                  (1, 1, 1, 0.2), 'nb')
        n = int(op.w / 0.12)
        for i in range(1, n):
            uu = u0 + op.w * i / n
            B.box_frame('iron', fr, uu - 0.01, uu + 0.01, vd + 0.06, v1, d + 0.06, d + 0.08, (0.04, 0.04, 0.04, 1), 'vc', faces='frl')
    reveal(B, fr, op, depth, 'stone_smooth', (0.9, 0.86, 0.8), bottom=False)


def open_door(B, fr, op, st, rng, T, mat, tint):
    """Walkable doorway: stone portal + reveal through the whole wall + door leaves folded inside."""
    u0, u1, v1 = op.u0, op.u1, op.v1
    sc = PAL.rgba((0.93, 0.9, 0.84))
    B.box_frame('stone_smooth', fr, u0 - 0.26, u0, 0.0, v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='frlt')
    B.box_frame('stone_smooth', fr, u1, u1 + 0.26, 0.0, v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='frlt')
    B.box_frame('stone_smooth', fr, u0, u1, v1, v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='fb')
    reveal(B, fr, op, T, 'stone_smooth', (0.9, 0.86, 0.8), bottom=False)
    wc = PAL.rgba(rng.choice([(0.9, 0.75, 0.6), (0.55, 0.62, 0.45), (0.7, 0.4, 0.3)]))
    lw = (u1 - u0) / 2
    for (hx, sgn) in ((u0, 1), (u1, -1)):
        # leaf rotated 90 degrees inwards, flat against the inner jamb
        a = hx + sgn * 0.02
        B.box_frame('wood_door', fr, min(a, a + sgn * 0.05), max(a, a + sgn * 0.05), 0.02, v1 - 0.05, -T - lw, -T, wc, 'vc',
                    faces='lrtb')


def barfront(B, fr, op, st, rng):
    """Open bar front: folding glazed doors pushed to the sides + transom."""
    u0, u1, v1 = op.u0, op.u1, op.v1
    fc = PAL.rgba((0.08, 0.08, 0.08))
    d = -0.12
    B.box_frame('paint', fr, u0, u1, v1 - 0.08, v1, d - 0.08, d, fc, 'vc', faces='fb')
    for (a, sgn) in ((u0, 1), (u1, -1)):
        for k in range(3):
            x = a + sgn * (0.06 + k * 0.07)
            B.box_frame('paint', fr, min(x, x + sgn * 0.05), max(x, x + sgn * 0.05), 0.0, v1 - 0.1, d - 0.5 + k * 0.02, d, fc,
                        'vc', faces='frlk')


def grille(B, fr, op, out=0.13):
    """Window grille (reja) protruding from the wall."""
    u0, u1, v0, v1 = op.u0 - 0.06, op.u1 + 0.06, op.v0 - 0.08, op.v1 + 0.06
    c = (0.035, 0.035, 0.035, 1)
    n = max(3, int((u1 - u0) / 0.12))
    for i in range(n + 1):
        uu = u0 + (u1 - u0) * i / n
        B.box_frame('iron', fr, uu - 0.009, uu + 0.009, v0, v1, out - 0.018, out, c, 'vc', faces='frl')
    for vv in (v0, v0 + 0.12, (v0 + v1) / 2, v1 - 0.04):
        B.box_frame('iron', fr, u0, u1, vv, vv + 0.04, out - 0.02, out + 0.004, c, 'vc', faces='ftb')
    # side returns to the wall
    for uu in (u0, u1):
        for vv in (v0, v1 - 0.04):
            B.box_frame('iron', fr, uu - 0.01, uu + 0.01, vv, vv + 0.04, 0.0, out, c, 'vc', faces='lrt')


def garage_unit(B, fr, op, st, rng):
    d = -0.2
    c = PAL.rgba(rng.choice([(0.6, 0.6, 0.6), (0.45, 0.55, 0.5), (0.7, 0.6, 0.45)]))
    B.quad_uv('shutter_metal', [fr.p(op.u0, op.v0, d), fr.p(op.u1, op.v0, d), fr.p(op.u1, op.v1, d), fr.p(op.u0, op.v1, d)],
              [(fr.u0 + op.u0, 0), (fr.u0 + op.u1, 0), (fr.u0 + op.u1, op.v1), (fr.u0 + op.u0, op.v1)], c, 'lm')


def quoins(B, fr, W, H, st, rng):
    c = PAL.rgba((0.95, 0.92, 0.86))
    for u_edge, sgn in ((0.0, 1), (W, -1)):
        v = st['base_h'] if st['base'] == 'stone' else 0.0
        k = 0
        while v + 0.3 < H - 0.4:
            wq = 0.55 if k % 2 == 0 else 0.35
            a, b_ = (u_edge, u_edge + wq) if sgn > 0 else (u_edge - wq, u_edge)
            B.box_frame('stone', fr, a, b_, v + 0.01, v + 0.3, 0.0, 0.022, c, 'vc', faces='ftbl' if sgn < 0 else 'ftbr')
            v += 0.32
            k += 1


def drainpipe(B, fr, u, v_top, st, w=0.12):
    B.wear.append(dict(t='pipe', p=fr.p(u, 0.0, 0.0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), top=v_top))
    c = PAL.rgba(st['pipe_color'])
    top = fr.p(u, v_top, w)
    bot = fr.p(u, 0.35, w)
    B.tube('paint', [top, bot], 0.05, seg=8, color=c)
    B.tube('paint', [bot, fr.p(u, 0.12, w + 0.12)], 0.05, seg=8, color=c)
    v = 0.9
    while v < v_top:
        B.box_frame('iron', fr, u - 0.06, u + 0.06, v, v + 0.04, 0.0, w + 0.05, (0.1, 0.1, 0.1, 1), 'vc', faces='ftblr')
        v += 2.0
    # gutter outlet at top
    B.tube('paint', [fr.p(u, v_top, w), fr.p(u, v_top + 0.25, 0.02)], 0.06, seg=8, color=c)


def facade_cables(B, fr, W, v, rng, n=None):
    n = n if n is not None else rng.randint(1, 3)
    for k in range(n):
        vv = v + k * 0.07 + rng.uniform(-0.02, 0.02)
        pts = []
        segs = max(2, int(W / 1.5))
        for i in range(segs + 1):
            u = W * i / segs
            sag = 0.03 * math.sin(math.pi * ((u % 1.5) / 1.5))
            pts.append(fr.p(u, vv - sag, 0.035 + 0.01 * k))
        B.tube('iron', pts, 0.008, seg=4, color=(0.02, 0.02, 0.02, 1), mode='nb')
        # clips
        for i in range(segs + 1):
            u = W * i / segs
            B.box_frame('iron', fr, u - 0.015, u + 0.015, vv - 0.015, vv + 0.015, 0.0, 0.04, (0.2, 0.2, 0.2, 1), 'nb', faces='ft')


def cornice(B, path, st, kind):
    """Sweep along the street-facing perimeter at the wall top (path at y=H)."""
    t = PAL.rgba(st['trim'])
    if kind == 'classic':
        prof = [(0.0, -0.42), (0.05, -0.42), (0.05, -0.3), (0.09, -0.26), (0.09, -0.16), (0.2, -0.1),
                (0.3, -0.04), (0.34, 0.0), (0.34, 0.12), (0.0, 0.12)]
    elif kind == 'simple':
        prof = [(0.0, -0.22), (0.06, -0.22), (0.06, -0.08), (0.18, -0.02), (0.2, 0.1), (0.0, 0.1)]
    else:  # eave: thin band only (the roof overhang does the rest)
        prof = [(0.0, -0.25), (0.05, -0.25), (0.05, 0.0), (0.0, 0.0)]
    B.sweep('plaster', path, prof, t, 'lm')


def band(B, path, st, v, h=0.2, out=0.04):
    t = PAL.rgba(st['trim'])
    prof = [(0.0, v - h / 2), (out, v - h / 2), (out, v + h / 2), (0.0, v + h / 2)]
    B.sweep('plaster', path, prof, t, 'lm')


# ---------------------------------------------------------------------------- roofs
def flat_roof(B, lot, st, H, rng, parapet=True):
    x0, z0, x1, z1 = lot.x0, lot.z0, lot.x1, lot.z1
    ph = st['parapet'] if parapet else 0.0
    t = 0.28   # parapet thickness
    tint = st['tint']
    # roof floor (terrace tiles), with optional holes (stairwells)
    rc = PAL.rgba(PAL.jitter((1.6, 1.6, 1.6), rng, 0.1))
    holes = lot.extra.get('roof_holes', [])
    W, D = x1 - x0, z1 - z0
    hs = [(hx0 - x0, hz0 - z0, hx1 - x0, hz1 - z0) for (hx0, hz0, hx1, hz1) in holes]
    for (a, b_, c, d) in rect_decompose(W, D, hs):
        B.poly('terrace', [(x0 + a, H, z0 + d), (x0 + c, H, z0 + d), (x0 + c, H, z0 + b_), (x0 + a, H, z0 + b_)], rc, 'lm')
    if ph <= 0:
        return
    top = H + ph
    c = PAL.rgba(tint)
    cc = PAL.rgba((0.9, 0.87, 0.8))
    pieces = perimeter_pieces(lot)
    # inner faces of the parapet + coping, per run of non-rail pieces
    runs, cur = [], []
    n = len(pieces)
    start = next((k for k in range(n) if pieces[k][2].endswith('+rail')), None)
    order = list(range(n)) if start is None else [(start + 1 + k) % n for k in range(n)]
    for k in order:
        p0, p1, kind = pieces[k]
        if kind.endswith('+rail'):
            if cur:
                runs.append(cur)
                cur = []
            rail_piece(B, lot, p0, p1, H, t, rng)
            continue
        if not cur:
            cur = [p0, p1]
        else:
            cur.append(p1)
    if cur:
        runs.append(cur)
    closed = start is None
    for run in runs:
        pts = dedupe_collinear(run)
        if closed and len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        # inner faces: offset inward by t along the inward normal of each segment
        segs = len(pts) if closed else len(pts) - 1
        for i2 in range(segs):
            a = pts[i2]
            b_ = pts[(i2 + 1) % len(pts)]
            dx, dz = b_[0] - a[0], b_[1] - a[1]
            L = math.hypot(dx, dz)
            nx, nz = -dz / L, dx / L        # inward normal (perimeter is clockwise on the map)
            ia = (a[0] + nx * t, a[1] + nz * t)
            ib = (b_[0] + nx * t, b_[1] + nz * t)
            B.poly(lot_mat(st), [(ib[0], H, ib[1]), (ia[0], H, ia[1]), (ia[0], top, ia[1]), (ib[0], top, ib[1])], c, 'lm')
        path = [(x, top, z) for (x, z) in pts]
        B.sweep('stone_smooth', path, [(0.04, -0.06), (0.04, 0.0), (-t - 0.02, 0.0), (-t - 0.02, -0.06)], cc, 'lm',
                closed=closed)


def rail_piece(B, lot, p0, p1, H, t, rng):
    """Roof edge with a stone coping + iron railing instead of a parapet (accessible roof edges).
    lot.extra['rail_gaps'] = [(x0, z0, x1, z1)] leaves openings (stair arrivals)."""
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dz)
    ux, uz = dx / L, dz / L
    nx, nz = -dz / L, dx / L                # inward
    gaps = lot.extra.get('rail_gaps', [])
    # split [0, L] by gaps
    cuts = []
    for (gx0, gz0, gx1, gz1) in gaps:
        ts = []
        for (gx, gz) in ((gx0, gz0), (gx1, gz1)):
            ts.append((gx - p0[0]) * ux + (gz - p0[1]) * uz)
        a, b_ = max(0.0, min(ts)), min(L, max(ts))
        mx, mz = p0[0] + ux * (a + b_) / 2, p0[1] + uz * (a + b_) / 2
        if b_ > a and gx0 - 0.5 <= mx <= gx1 + 0.5 and gz0 - 0.5 <= mz <= gz1 + 0.5:
            cuts.append((a, b_))
    cuts.sort()
    segs, u = [], 0.0
    for (a, b_) in cuts:
        if a > u + 0.05:
            segs.append((u, a))
        u = max(u, b_)
    if L > u + 0.05:
        segs.append((u, L))
    cc = PAL.rgba((0.9, 0.87, 0.8))
    # coping slab along the whole edge (walkable lip)
    for (a, b_) in [(0.0, L)]:
        q = [(p0[0] + ux * a, H + 0.05, p0[1] + uz * a), (p0[0] + ux * b_, H + 0.05, p0[1] + uz * b_),
             (p0[0] + ux * b_ + nx * t, H + 0.05, p0[1] + uz * b_ + nz * t), (p0[0] + ux * a + nx * t, H + 0.05, p0[1] + uz * a + nz * t)]
        B.poly('stone_smooth', q[::-1], cc, 'lm')
    for (a, b_) in segs:
        # railing in a local frame: u along the edge, w inward
        O = (p0[0] + ux * a + nx * 0.1, H + 0.05, p0[1] + uz * a + nz * 0.1)
        fr = Frame(O, (ux, 0.0, uz), (0.0, 1.0, 0.0), (nx, 0.0, nz))   # right-handed: W = U x V (inward)
        railing(B, fr, 0.0, b_ - a, 0.0, 0.02, 0.0, h=1.0, sides=False, both=True)
        cx, cz = p0[0] + ux * (a + b_) / 2 + nx * 0.1, p0[1] + uz * (a + b_) / 2 + nz * 0.1
        B.collider_obox((cx, H, cz), (b_ - a, 1.1, 0.12), math.atan2(-uz, ux), surface='metal', solid=True, shoot=False)


def lot_mat(st):
    return st['plaster'] if st['plaster'] != 'plaster_old' else 'plaster'


def pitched_roof(B, lot, st, H, rng, kind='gable', axis=None):
    x0, z0, x1, z1 = lot.x0, lot.z0, lot.x1, lot.z1
    ov = 0.38
    pitch = math.radians(rng.uniform(22, 28))
    rc = PAL.rgba(PAL.jitter((1.0, 0.95, 0.9), rng, 0.1))
    X0, X1, Z0, Z1 = x0 - ov, x1 + ov, z0 - ov, z1 + ov
    y_e = H + 0.1 - ov * math.tan(pitch)
    if axis is None:
        axis = 'x' if (x1 - x0) >= (z1 - z0) else 'z'
    tint = st['tint']
    rakes = []
    if kind == 'gable':
        # Mediterranean gables: only a small tile overhang at the rakes, closed by the verge (no open void)
        ovg = 0.12
        if axis == 'x':
            X0, X1 = x0 - ovg, x1 + ovg
        else:
            Z0, Z1 = z0 - ovg, z1 + ovg
        if axis == 'x':   # ridge along x, slopes face N and S
            half = (Z1 - Z0) / 2
            rh = y_e + half * math.tan(pitch)
            zm = (Z0 + Z1) / 2
            slope_len = half / math.cos(pitch)
            # north slope (faces -Z/up)
            B.quad_uv('roof_tiles', [(X1, y_e, Z0), (X0, y_e, Z0), (X0, rh, zm), (X1, rh, zm)],
                      [(-X1, 0), (-X0, 0), (-X0, slope_len), (-X1, slope_len)], rc, 'lm')
            B.quad_uv('roof_tiles', [(X0, y_e, Z1), (X1, y_e, Z1), (X1, rh, zm), (X0, rh, zm)],
                      [(X0, 0), (X1, 0), (X1, slope_len), (X0, slope_len)], rc, 'lm')
            # gable walls (triangles on E/W)
            for xx, sgn in ((x0, -1), (x1, 1)):
                tri = [(xx, H, z0), (xx, H, z1), (xx, rh - 0.12, zm)] if sgn < 0 else [(xx, H, z1), (xx, H, z0), (xx, rh - 0.12, zm)]
                B.poly(lot_mat(st), tri, PAL.rgba(tint), 'lm')
            ridge = [(X0, rh + 0.02, zm), (X1, rh + 0.02, zm)]
            B.tube('roof_tiles', ridge, 0.11, seg=6, color=PAL.rgba((0.8, 0.75, 0.7)), mode='lm')
            eaves = [((X0, y_e, Z0), (X1, y_e, Z0)), ((X0, y_e, Z1), (X1, y_e, Z1))]
            rakes = [((X0, y_e - 0.04, Z0), (X0, y_e - 0.04, Z1), (X0, rh, zm), (-1, 0, 0)),
                     ((X1, y_e - 0.04, Z0), (X1, y_e - 0.04, Z1), (X1, rh, zm), (1, 0, 0))]
        else:
            half = (X1 - X0) / 2
            rh = y_e + half * math.tan(pitch)
            xm = (X0 + X1) / 2
            slope_len = half / math.cos(pitch)
            B.quad_uv('roof_tiles', [(X0, y_e, Z0), (X0, y_e, Z1), (xm, rh, Z1), (xm, rh, Z0)],
                      [(Z0, 0), (Z1, 0), (Z1, slope_len), (Z0, slope_len)], rc, 'lm')
            B.quad_uv('roof_tiles', [(X1, y_e, Z1), (X1, y_e, Z0), (xm, rh, Z0), (xm, rh, Z1)],
                      [(-Z1, 0), (-Z0, 0), (-Z0, slope_len), (-Z1, slope_len)], rc, 'lm')
            for zz, sgn in ((z0, -1), (z1, 1)):
                tri = [(x1, H, zz), (x0, H, zz), (xm, rh - 0.12, zz)] if sgn < 0 else [(x0, H, zz), (x1, H, zz), (xm, rh - 0.12, zz)]
                B.poly(lot_mat(st), tri, PAL.rgba(tint), 'lm')
            ridge = [(xm, rh + 0.02, Z0), (xm, rh + 0.02, Z1)]
            B.tube('roof_tiles', ridge, 0.11, seg=6, color=PAL.rgba((0.8, 0.75, 0.7)), mode='lm')
            eaves = [((X0, y_e, Z0), (X0, y_e, Z1)), ((X1, y_e, Z0), (X1, y_e, Z1))]
            rakes = [((X0, y_e - 0.04, Z0), (X1, y_e - 0.04, Z0), (xm, rh, Z0), (0, 0, -1)),
                     ((X0, y_e - 0.04, Z1), (X1, y_e - 0.04, Z1), (xm, rh, Z1), (0, 0, 1))]
    else:  # hip
        cx, cz = (X0 + X1) / 2, (Z0 + Z1) / 2
        hx, hz = (X1 - X0) / 2, (Z1 - Z0) / 2
        m = min(hx, hz)
        rh = y_e + m * math.tan(pitch)
        if hx >= hz:
            r0, r1 = (X0 + m, rh, cz), (X1 - m, rh, cz)
        else:
            r0, r1 = (cx, rh, Z0 + m), (cx, rh, Z1 - m)
        sl = m / math.cos(pitch)
        c00, c10, c11, c01 = (X0, y_e, Z0), (X1, y_e, Z0), (X1, y_e, Z1), (X0, y_e, Z1)
        if hx >= hz:
            B.quad_uv('roof_tiles', [c10, c00, r0, r1], [(-X1, 0), (-X0, 0), (-r0[0], sl), (-r1[0], sl)], rc, 'lm')
            B.quad_uv('roof_tiles', [c01, c11, r1, r0], [(X0, 0), (X1, 0), (r1[0], sl), (r0[0], sl)], rc, 'lm')
            B.quad_uv('roof_tiles', [c00, c01, r0], [(Z0, 0), (Z1, 0), (cz, sl)], rc, 'lm')
            B.quad_uv('roof_tiles', [c11, c10, r1], [(-Z1, 0), (-Z0, 0), (-cz, sl)], rc, 'lm')
        else:
            B.quad_uv('roof_tiles', [c00, c01, r1, r0], [(Z0, 0), (Z1, 0), (r1[2], sl), (r0[2], sl)], rc, 'lm')
            B.quad_uv('roof_tiles', [c11, c10, r0, r1], [(-Z1, 0), (-Z0, 0), (-r0[2], sl), (-r1[2], sl)], rc, 'lm')
            B.quad_uv('roof_tiles', [c10, c00, r0], [(-X1, 0), (-X0, 0), (-cx, sl)], rc, 'lm')
            B.quad_uv('roof_tiles', [c01, c11, r1], [(X0, 0), (X1, 0), (cx, sl)], rc, 'lm')
        rcap = PAL.rgba((0.8, 0.75, 0.7))
        B.tube('roof_tiles', [r0, r1], 0.11, seg=6, color=rcap, mode='lm')
        for c_, r_ in ((c00, r0), (c01, r0 if hx >= hz else r1), (c10, r1 if hx >= hz else r0), (c11, r1)):
            B.tube('roof_tiles', [c_, r_], 0.09, seg=5, color=rcap, mode='vc')
        eaves = [(c00, c10), (c10, c11), (c11, c01), (c01, c00)]
    # verges: close the gable overhang (wall plaster, slightly proud of the gable wall)
    from .geo import poly_normal
    for (a, b_, c_, out) in rakes:
        tri = [a, b_, c_]
        nrm = poly_normal(tri)
        if nrm[0] * out[0] + nrm[2] * out[2] < 0:
            tri = tri[::-1]
        B.poly(lot_mat(st), tri, PAL.rgba(tint), 'lm')
    # eave edge thickness + soffit
    for a, b_ in eaves:
        B.tube('roof_tiles', [(a[0], a[1] - 0.02, a[2]), (b_[0], b_[1] - 0.02, b_[2])], 0.06, seg=5,
               color=PAL.rgba((0.85, 0.8, 0.75)), mode='vc')
    # soffit under the overhang
    sc = PAL.rgba(PAL.jitter((0.9, 0.85, 0.78), rng, 0.05))
    B.poly('wood', [(X0, y_e - 0.04, Z1), (X1, y_e - 0.04, Z1), (X1, y_e - 0.04, Z0), (X0, y_e - 0.04, Z0)][::-1], sc, 'vc')
    return rh


def roof_clutter(B, lot, st, H, rng, ctx):
    """Water tanks, antennas, AC units, chimneys, solar heaters on flat roofs (env-kit models when available)."""
    from . import props as PR
    x0, z0, x1, z1 = lot.x0 + 0.8, lot.z0 + 0.8, lot.x1 - 0.8, lot.z1 - 0.8
    if x1 - x0 < 2 or z1 - z0 < 2:
        return
    kit_tank, kit_ant = PR.kit_has(B, 'water_tank_roof_01'), PR.kit_has(B, 'tv_antenna_01')
    # the dice are thrown in the same order as always; the kit pieces are placed at the end, the chimney and the AC
    # first, and nothing goes inside anything else (a piece that would is left out)
    tanks, ants, chim, ac = [], [], None, None
    for _ in range(rng.randint(0, 2)):   # water tank
        x, z = rng.uniform(x0 + 0.6, x1 - 0.6), rng.uniform(z0 + 0.6, z1 - 0.6)
        tanks.append((x, z, PAL.rgba(rng.choice([(0.12, 0.12, 0.13), (0.75, 0.75, 0.72)]))))
    for _ in range(rng.randint(1, 3)):   # TV antenna
        x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        hgt = rng.uniform(1.8, 3.2)
        ants.append((x, z, hgt, [rng.uniform(0, math.pi) for k in range(3)]))
    if rng.random() < 0.5:   # chimney
        chim = (rng.uniform(x0, x1), rng.uniform(z0, z1))
    if rng.random() < 0.6:   # AC condenser
        ac = (rng.uniform(x0, x1), rng.uniform(z0, z1), rng.uniform(0, 6.28))
    taken = []

    def free(x, z, r):
        return all(math.hypot(x - a, z - c) > r + q for (a, c, q) in taken)
    if chim:
        x, z = chim
        B.box('brick', (x - 0.3, H, z - 0.3), (x + 0.3, H + 1.3, z + 0.3), (1, 1, 1, 1), 'vc')
        B.box('stone_smooth', (x - 0.38, H + 1.3, z - 0.38), (x + 0.38, H + 1.38, z + 0.38), (0.9, 0.9, 0.9, 1), 'vc')
        taken.append((x, z, 0.55))
    if ac and free(ac[0], ac[1], 0.62):
        ctx.add_prop('aircon_roof', (ac[0], H, ac[1]), ac[2], 1.0)
        taken.append((ac[0], ac[1], 0.62))
    for (x, z, col) in tanks:
        if not kit_tank:
            B.box('concrete', (x - 0.5, H, z - 0.5), (x + 0.5, H + 0.25, z + 0.5), (0.9, 0.9, 0.9, 1), 'vc')
            B.cylinder('plastic', (x, H + 0.25, z), 0.45, 1.0, seg=12, color=col, mode='vc')
        elif free(x, z, 0.75):
            B.kitprop('water_tank_roof_01', (x, H, z), (x * 3.7 + z * 1.3) % 6.283)
            taken.append((x, z, 0.75))
    for (x, z, hgt, angs) in ants:
        if not kit_ant:
            B.tube('paint', [(x, H, z), (x, H + hgt, z)], 0.02, seg=5, color=(0.5, 0.5, 0.5, 1))
            for k, a in enumerate(angs):
                yy = H + hgt - 0.25 * k
                dx, dz = math.cos(a) * 0.5, math.sin(a) * 0.5
                B.tube('paint', [(x - dx, yy, z - dz), (x + dx, yy, z + dz)], 0.008, seg=4, color=(0.55, 0.55, 0.55, 1))
            continue
        x, z = min(max(x, x0 + 0.5), x1 - 0.5), min(max(z, z0 + 0.5), z1 - 0.5)
        if free(x, z, 0.65):
            B.kitprop('tv_antenna_01', (x, H, z), angs[0], round(max(0.85, min(1.15, hgt / 2.44)), 3))
            taken.append((x, z, 0.65))
    # solar water heater facing south (its own dice: nothing above moves)
    sr = PAL.rng_for('solar', lot.id)
    if PR.kit_has(B, 'solar_heater_01') and sr.random() < 0.45 and x1 - x0 > 2.6 and z1 - z0 > 3.4:
        for _ in range(6):
            x, z = sr.uniform(x0 + 0.8, x1 - 0.8), sr.uniform(z0 + 1.4, z1 - 1.4)
            if free(x, z, 1.45):
                B.kitprop('solar_heater_01', (x, H, z), sr.uniform(-0.12, 0.12))
                taken.append((x, z, 1.45))
                break


# ---------------------------------------------------------------------------- the lot
def side_segments(lot, side):
    """[(kind, t0, t1)] along the side axis (x for N/S, z for E/W) in world units."""
    spec = lot.sides.get(side, 'none')
    if isinstance(spec, str):
        if side in 'NS':
            return [(spec, lot.x0, lot.x1)]
        return [(spec, lot.z0, lot.z1)]
    return list(spec)


def seg_u(lot, side, t0, t1):
    """world segment along a side -> facade-local u range [ua, ub]."""
    if side == 'N':
        return lot.x1 - t1, lot.x1 - t0
    if side == 'S':
        return t0 - lot.x0, t1 - lot.x0
    if side == 'E':
        return lot.z1 - t1, lot.z1 - t0
    return t0 - lot.z0, t1 - lot.z0


def perimeter_pieces(lot):
    """Clockwise (on the map) pieces [(p0, p1, kind)] with p = (x, z)."""
    out = []
    for side in ('N', 'E', 'S', 'W'):
        segs = side_segments(lot, side)
        if side == 'N':
            for (k, t0, t1) in sorted(segs, key=lambda s: s[1]):
                out.append(((t0, lot.z0), (t1, lot.z0), k))
        elif side == 'E':
            for (k, t0, t1) in sorted(segs, key=lambda s: s[1]):
                out.append(((lot.x1, t0), (lot.x1, t1), k))
        elif side == 'S':
            for (k, t0, t1) in sorted(segs, key=lambda s: -s[1]):
                out.append(((t1, lot.z1), (t0, lot.z1), k))
        else:
            for (k, t0, t1) in sorted(segs, key=lambda s: -s[1]):
                out.append(((lot.x0, t1), (lot.x0, t0), k))
    return out


def street_runs(lot, H):
    pieces = perimeter_pieces(lot)
    good = [p[2].replace('+rail', '') in ('street', 'side') for p in pieces]
    n = len(pieces)
    if not any(good):
        return []
    if all(good):
        pts = [p[0] for p in pieces] + [pieces[0][0]]
        return [[(x, H, z) for (x, z) in dedupe_collinear(pts)]]
    start = next(i for i in range(n) if not good[i])
    runs, cur = [], []
    for k in range(1, n + 1):
        i = (start + k) % n
        if good[i]:
            a, b_ = pieces[i][0], pieces[i][1]
            if not cur:
                cur = [a, b_]
            else:
                cur.append(b_)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return [[(x, H, z) for (x, z) in dedupe_collinear(r)] for r in runs]


def dedupe_collinear(pts):
    out = []
    for p in pts:
        if out and abs(out[-1][0] - p[0]) < 1e-6 and abs(out[-1][1] - p[1]) < 1e-6:
            continue
        out.append(p)
    i = 1
    while i < len(out) - 1:
        a, b_, c = out[i - 1], out[i], out[i + 1]
        cross = (b_[0] - a[0]) * (c[1] - b_[1]) - (b_[1] - a[1]) * (c[0] - b_[0])
        if abs(cross) < 1e-6:
            out.pop(i)
        else:
            i += 1
    return out


def lot_top(lot):
    rng = PAL.rng_for('lot', lot.id)
    st = resolve_style(lot, rng)
    return lot.wall_h + (st['parapet'] if st['roof'] == 'flat' else 1.4)


def build_lot(B, lot, ctx):
    rng = PAL.rng_for('lot', lot.id)
    st = resolve_style(lot, rng)
    lot.st = st
    H = lot.wall_h
    mat = st['plaster']
    tint = st['tint'] if mat != 'brick' else (1.0, 1.0, 1.0)
    ctx.h_ground_of_current = lot.h_ground
    roof = st['roof']
    parapet_h = st['parapet'] if roof == 'flat' else 0.0
    top = H + parapet_h
    for side in ('N', 'E', 'S', 'W'):
        fr, Wfull = lot.side_frame(side)
        for (kind, t0, t1) in side_segments(lot, side):
            if kind == 'none':
                continue
            ua, ub = seg_u(lot, side, t0, t1)
            sfr = fr.sub(ua) if ua > 1e-6 else fr
            W = ub - ua
            rail = kind.endswith('+rail')
            k2 = kind[:-5] if rail else kind
            ktop = H if rail else top
            if k2 in ('street', 'side'):
                build_facade(B, lot, side, k2, sfr, W, H, ktop, st, mat, tint, rng, ctx, full=(W >= Wfull - 1e-6))
            elif k2 == 'blank':
                blank_wall(B, sfr, W, 0.0, ktop, st, mat, tint, rng)
                ctx.facades.append(dict(lot=lot.id, side=side, frame=sfr, W=W, H=ktop, kind='blank', ops=[], base_h=0.0,
                                        old=st['plaster'] == 'plaster_old', enter=lot.enter))
            elif kind == 'party':
                nh = ctx.neighbor_height(lot, side, t0, t1)
                if nh < top - 0.05:
                    pm = 'brick' if rng.random() < 0.3 else mat
                    blank_wall(B, sfr, W, nh, top, st, pm, tint if pm != 'brick' else (1, 1, 1), rng, party=True)
    for path in street_runs(lot, H):
        if st['cornice']:
            cornice(B, path, st, st['cornice'] if roof == 'flat' else 'eave')
        if st['bands'] and lot.floors > 1:
            for f in range(1, lot.floors):
                vb = lot.h_ground + (f - 1) * lot.h_floor - 0.02
                band(B, [(p[0], 0.0, p[2]) for p in path], st, vb)
    if roof == 'flat':
        flat_roof(B, lot, st, H, rng)
        if not lot.extra.get('no_clutter'):
            roof_clutter(B, lot, st, H, rng, ctx)
    elif roof in ('gable', 'hip'):
        pitched_roof(B, lot, st, H, rng, roof, lot.extra.get('ridge'))
    if lot.collider and not lot.enter and not lot.extra.get('roof_access'):
        B.collider_box((lot.x0, 0.0, lot.z0), (lot.x1, top, lot.z1), surface=ctx.surface_of(mat), solid=True)


def blank_wall(B, fr, W, v0, v1, st, mat, tint, rng, party=False):
    if v1 - v0 < 0.05:
        return
    pts = [fr.p(0.0, v0), fr.p(W, v0), fr.p(W, v1), fr.p(0.0, v1)]
    B.poly(mat, pts, PAL.rgba(tint), 'lm', frame=fr)


def build_facade(B, lot, side, kind, fr, W, H, top, st, mat, tint, rng, ctx, full=True):
    upper = plan_upper(lot, side, kind, W, st, rng)
    for o in upper:
        if (side, o.p['floor'], o.p['bay']) in lot.extra.get('abiertas', ()):
            o.p['abierta'] = True
    ground = plan_ground(lot, side, kind, W, st, rng, ctx)
    ops = ground + upper
    base_h = st['base_h'] if st['base'] in ('stone', 'paint') else 0.0
    # corrido balconies: one long slab per floor
    if any(o.p.get('corrido') for o in upper):
        cs = [o for o in upper if o.p.get('corrido')]
        ca = min(o.u0 for o in cs) - 0.3
        cb = max(o.u1 for o in cs) + 0.3
        for o in cs:
            o.p['ca'], o.p['cb'] = ca, cb
    # wall surface (with holes); wall goes to `top` (includes parapet outer face)
    holes = [o for o in ops if o.kind not in ('none',)]
    base_h = wall_cells(B, fr, W, 0.0, top, holes, st, mat, tint, base_h)
    corrido_done = set()
    for o in ops:
        k = o.kind
        if k in ('window', 'balcony'):
            reveal(B, fr, o, REVEAL, mat, tint, bottom=(k == 'window'))
            window_unit(B, fr, o, REVEAL, st, rng, kind=k)
            if st['surround']:
                surround(B, fr, o, st, sill=(k == 'window'), lintel=rng.random() < 0.5)
            if k == 'window':
                sill(B, fr, o, st)
                if rng.random() < 0.18:
                    uc = o.uc + rng.uniform(-0.2, 0.2)
                    ctx.add_prop('aircon', fr.p(uc, o.v0 - 0.75, 0.0), fr_yaw(fr), 1.0)
                    o.p['ac'] = (uc - 0.47, uc + 0.47, o.v0 - 0.8, o.v0)       # lo ve facade_dressing
                if rng.random() < 0.12:
                    flower_pots(B, fr, o.u0, o.u1, 0.09, o.v0, rng, n=2, sill=True)
            else:
                # threshold
                B.box_frame('stone_smooth', fr, o.u0, o.u1, o.v0 - 0.03, o.v0, -REVEAL, 0.0, (0.9, 0.88, 0.82, 1), 'vc', faces='t')
                if o.p.get('corrido'):
                    key = (o.p['floor'],)
                    if key not in corrido_done:
                        corrido_done.add(key)
                        oc = Op('balcony', o.p['ca'] + 0.3, o.v0, o.p['cb'] - 0.3, o.v1, corrido=True, ca=o.p['ca'], cb=o.p['cb'])
                        balcony(B, fr, oc, st, rng, depth_bal=0.75)
                else:
                    balcony(B, fr, o, st, rng)
                    if rng.random() < 0.15:
                        # on the wall beside the balcony (it used to hang 25 cm off the wall, past the slab), if the
                        # wall there is free of other openings
                        # pasada también la hoja abierta de la contraventana (media luz, plana contra el muro); a la
                        # derecha del balcón o, si no cabe, a la izquierda
                        va = o.v0 + 0.3

                        def reach(q):
                            return 0.1 + (q.w / 2 + 0.05 if q.kind in ('window', 'balcony') else 0.0)
                        for ua in (max(o.p['slab'][1] + 0.5, o.u1 + o.w / 2 + 0.55),
                                   min(o.p['slab'][0] - 0.5, o.u0 - o.w / 2 - 0.55)):
                            if 0.3 < ua - 0.5 and ua + 0.5 < W - 0.3 and not any(
                                    q is not o and q.u0 - reach(q) < ua + 0.5 and q.u1 + reach(q) > ua - 0.5
                                    and q.v0 - 0.1 < va + 0.75 and q.v1 + 0.1 > va for q in ops):
                                ctx.add_prop('aircon', fr.p(ua, va, 0.0), fr_yaw(fr), 1.0)
                                o.p['ac'] = (ua - 0.47, ua + 0.47, va - 0.05, va + 0.75)
                                break
        elif k == 'gwindow':
            reveal(B, fr, o, REVEAL, mat, tint)
            window_unit(B, fr, o, REVEAL, st, rng, kind='gwindow')
            sill(B, fr, o, st)
            if o.p.get('grille', True):
                grille(B, fr, o)
        elif k == 'shop':
            reveal(B, fr, o, 0.34, mat, tint, bottom=False)
            shopfront(B, fr, o, st, rng, ctx)
        elif k == 'barfront':
            reveal(B, fr, o, lot.extra.get('wall_t', 0.4), mat, tint, bottom=False)
            barfront(B, fr, o, st, rng)
        elif k == 'door':
            if o.p.get('open'):
                open_door(B, fr, o, st, rng, lot.extra.get('wall_t', 0.4), mat, tint)
            else:
                door_unit(B, fr, o, st, rng)
        elif k == 'garage':
            reveal(B, fr, o, 0.2, mat, tint, bottom=False)
            garage_unit(B, fr, o, st, rng)
        elif k == 'opening':
            reveal(B, fr, o, o.p.get('depth', 0.4), mat, tint, bottom=False, mode='lm')
            # stone frame around the zaguan entrance
            sc = PAL.rgba((0.93, 0.9, 0.84))
            B.box_frame('stone_smooth', fr, o.u0 - 0.3, o.u0, 0.0, o.v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='frlt')
            B.box_frame('stone_smooth', fr, o.u1, o.u1 + 0.3, 0.0, o.v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='frlt')
            B.box_frame('stone_smooth', fr, o.u0, o.u1, o.v1, o.v1 + 0.3, 0.0, 0.05, sc, 'vc', faces='fb')
        elif k == 'arch':
            pass  # vaulted passages: structures.py
    # details
    if st['quoins'] and kind == 'street':
        quoins(B, fr, W, H, st, rng)
    if W > 5 and rng.random() < 0.75:
        u = 0.18 if rng.random() < 0.5 else W - 0.18
        drainpipe(B, fr, u, H - 0.05, st)
    if lot.floors >= 2 and rng.random() < 0.85:
        facade_cables(B, fr, W, lot.h_ground + 0.35, rng)
    if kind == 'street' and rng.random() < 0.3:
        ctx.add_prop('wall_lamp', fr.p(rng.uniform(0.6, W - 0.6), lot.h_ground - 0.2, 0.0), fr_yaw(fr), 1.0)
    ctx.facades.append(dict(lot=lot.id, side=side, frame=fr, W=W, H=H, kind=kind, ops=ops, base_h=base_h,
                            old=st['plaster'] == 'plaster_old', enter=lot.enter))


def fr_yaw(fr):
    """Yaw (about +Y) that rotates local +Z onto the facade outward normal W."""
    return math.atan2(fr.W[0], fr.W[2])
