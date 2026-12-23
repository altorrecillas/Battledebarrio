"""Decals of calle_del_sol: road markings, manholes, drains, cracks, patches, oil, tyre wear, litter and leaves
on the ground; graffiti and posters on walls. Puddles, rising damp, drips and wall-foot grime are no longer decals:
they are features of the weathering mask (lvl/wear.py -> <map>_wear.webp, sampled by the materials).

All decals go to the 'decals' bucket (alpha-blended, polygon offset, per-vertex baked light; excluded from
collision and from the bake as occluders). Atlas layout: tools/world/decals.py.
"""
import math

from . import layout as LY
from . import palette as PAL
from .building import BASE_OUT
from .geo import poly_normal
import decals as DC

Y_OFF = 0.01
WHITE = (1.0, 1.0, 1.0, 1.0)
YELLOW = (1.0, 0.78, 0.18, 1.0)


class Decals:
    def __init__(self, B, ctx, zones):
        self.B = B
        self.ctx = ctx
        self.zones = sorted([z for z in zones], key=lambda z: z.get('prio', 0))
        self.rng = PAL.rng_for('decals')
        self.n = 0

    # -------------------------------------------------------------------------------- helpers
    def ground_y(self, x, z):
        best = None
        for zn in self.zones:
            a, b, c, d = zn['rect']
            if a <= x <= c and b <= z <= d:
                best = zn
        if best is None or best.get('mat') is None:
            return None
        return best.get('y', 0.0)

    def ground(self, name, x, z, w, l, yaw=0.0, color=WHITE, along=False, flip=False):
        """Quad on the ground centred at (x, z): w across, l along the local +Z (rotated by yaw).
        along=True maps the texture's u axis along l (long decals like paint lines, tyre wear)."""
        if name == 'puddle':
            # charcos: ya no son calcas transparentes (no reciben SSR) sino agua en el material del suelo
            # (canal A del mapa de desgaste, lvl/wear.py)
            gy = self.ground_y(x, z)
            if gy is not None:
                self.B.wear.append(dict(t='wet', p=(x, z), y=gy, r=(w * 0.5, l * 0.5), yaw=yaw, k=0.9,
                                        s=self.rng.randrange(1 << 20)))
            return True
        if name in ('drain', 'gully', 'manhole', 'manhole_sq'):
            self.B.wear.append(dict(t='fixture', kind=name, p=(x, z), y=self.ground_y(x, z) or 0.0, yaw=yaw,
                                    s=self.rng.randrange(1 << 20)))
        c, s = math.cos(yaw), math.sin(yaw)
        hw, hl = w / 2, l / 2
        loc = [(-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)]
        pts2 = [(x + a * c + b * s, z - a * s + b * c) for (a, b) in loc]
        ys = [self.ground_y(px, pz) for (px, pz) in pts2 + [(x, z)]]
        if any(y is None for y in ys) or max(ys) - min(ys) > 1e-3:
            return False
        y = ys[0] + Y_OFF
        u0, v0, u1, v1 = DC.rect_uv(name)
        if flip:
            u0, u1 = u1, u0
        if along:
            uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
        else:
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        pts = [(px, y, pz) for (px, pz) in pts2]
        if poly_normal(pts)[1] < 0:
            pts = pts[::-1]
            uvs = uvs[::-1]
        self._emit(pts, uvs, color, 1.5)
        return True

    def _emit(self, pts, uvs, color, step):
        """Quad split into a grid (cells <= step metres) so the per-vertex baked light follows the surface."""
        def lerp(a, b, t):
            return tuple(x + (y - x) * t for x, y in zip(a, b))
        la = math.dist(pts[0], pts[1])
        lb = math.dist(pts[1], pts[2])
        nx = max(1, int(math.ceil(la / step)))
        ny = max(1, int(math.ceil(lb / step)))

        def at(arr, s, t):
            return lerp(lerp(arr[0], arr[1], s), lerp(arr[3], arr[2], s), t)
        for j in range(ny):
            for i in range(nx):
                s0, s1, t0, t1 = i / nx, (i + 1) / nx, j / ny, (j + 1) / ny
                q = [at(pts, s0, t0), at(pts, s1, t0), at(pts, s1, t1), at(pts, s0, t1)]
                w = [at(uvs, s0, t0), at(uvs, s1, t0), at(uvs, s1, t1), at(uvs, s0, t1)]
                self.B.quad_uv('decals', q, w, color, 'vc')
        self.n += 1

    def wall(self, name, fr, uc, vc, w, h, wout=0.008, color=WHITE, base_h=0.0):
        if base_h > 0 and vc - h / 2 < base_h:
            wout += BASE_OUT
        u0, v0, u1, v1 = DC.rect_uv(name)
        pts = [fr.p(uc - w / 2, vc - h / 2, wout), fr.p(uc + w / 2, vc - h / 2, wout),
               fr.p(uc + w / 2, vc + h / 2, wout), fr.p(uc - w / 2, vc + h / 2, wout)]
        self._emit(pts, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], color, 1.0)

    def line(self, x0, z0, x1, z1, width=0.12, color=WHITE, dash=None, gap=None, skip=()):
        """Painted line from (x0, z0) to (x1, z1), optionally dashed; skip = [(t0, t1)] intervals in metres."""
        L = math.hypot(x1 - x0, z1 - z0)
        ux, uz = (x1 - x0) / L, (z1 - z0) / L
        yaw = math.atan2(ux, uz)
        segs = []
        if dash:
            t = 0.0
            while t < L:
                segs.append((t, min(L, t + dash)))
                t += dash + gap
        else:
            t = 0.0
            while t < L:                       # long lines in 6 m pieces (texture density + culling)
                segs.append((t, min(L, t + 6.0)))
                t += 6.0
        for (a, b) in segs:
            if any(not (b <= s0 or a >= s1) for (s0, s1) in skip):
                continue
            m = (a + b) / 2
            name = 'paint_a' if self.rng.random() < 0.6 else 'paint_b'
            self.ground(name, x0 + ux * m, z0 + uz * m, width, b - a, yaw, color, along=True,
                        flip=self.rng.random() < 0.5)

    def scatter(self, names, rect, n, size=(0.8, 2.0), aspect=(0.7, 1.4), color=WHITE):
        x0, z0, x1, z1 = rect
        for _ in range(n):
            nm = self.rng.choice(names)
            s = self.rng.uniform(*size)
            self.ground(nm, self.rng.uniform(x0, x1), self.rng.uniform(z0, z1), s, s * self.rng.uniform(*aspect),
                        self.rng.uniform(0, 2 * math.pi), color)

    # -------------------------------------------------------------------------------- areas
    def avenue(self):
        a, b, c, d = LY.AVENUE
        cx = 35.0
        crossings = [(-12.5, -8.5), (39.0, 43.0), (-43.5, -40.0)]
        skip = [(z0 - b - 0.6, z1 - b + 0.6) for (z0, z1) in crossings]
        self.line(cx, -43.5, cx, 43.5, 0.12, WHITE, dash=3.0, gap=4.5,
                  skip=[(z0 + 43.5 - 0.6, z1 + 43.5 + 0.6) for (z0, z1) in crossings])
        for x in (33.15, 36.85):
            self.line(x, -43.5, x, 43.5, 0.1, WHITE, skip=[(z0 + 43.5 - 0.4, z1 + 43.5 + 0.4) for (z0, z1) in crossings])
            side = -1 if x < cx else 1
            z = -38.0
            while z < 38.0:
                if not any(z0 - 1 < z < z1 + 1 for (z0, z1) in crossings):
                    xm = (x + (31.0 if side < 0 else 39.0)) / 2
                    self.ground('paint_b', xm, z, 0.1, abs(x - (31.0 if side < 0 else 39.0)), math.pi / 2, WHITE, along=True)
                z += 5.2
        for (z0, z1) in crossings:
            x = 31.5
            while x < 38.8:
                self.ground('zebra', x + 0.25, (z0 + z1) / 2, 0.5, z1 - z0, 0.0, WHITE, along=True)
                x += 1.0
        # tyre wear along the two lanes
        for lx in (33.75, 34.5, 35.5, 36.25):
            z = -43.0
            while z < 43.0:
                l = self.rng.uniform(8.0, 14.0)
                self.ground('tyre', lx + self.rng.uniform(-0.12, 0.12), z + l / 2, 0.55, l, self.rng.uniform(-0.01, 0.01),
                            WHITE, along=True)
                z += l + self.rng.uniform(0.5, 4.0)
        # manholes / drains / damage
        for (x, z, nm) in ((35.0, -30.0, 'manhole'), (34.1, 12.0, 'manhole'), (36.3, 30.5, 'manhole_sq'),
                           (35.6, -20.5, 'manhole_sq')):
            self.ground(nm, x, z, 0.8, 0.8, self.rng.uniform(0, 6.28))
        z = -40.0
        while z < 42.0:
            for x in (31.25, 38.75):
                self.ground('gully', x, z + self.rng.uniform(-1, 1), 0.36, 0.8, 0.0, along=True)
            z += 13.0
        road = (31.2, -43.0, 38.8, 43.0)
        self.scatter(['cracks_a'], road, 10, (1.6, 3.2))
        self.scatter(['cracks_b'], road, 6, (2.0, 4.0))
        self.scatter(['patch'], road, 5, (1.4, 3.0), (0.4, 0.7))
        self.scatter(['oil_a', 'oil_b'], (33.2, -43.0, 36.8, 43.0), 7, (0.4, 1.0))
        for z in range(-40, 42, 5):
            for x in (32.0, 38.0):
                if self.rng.random() < 0.45:
                    self.ground(self.rng.choice(['oil_a', 'oil_b']), x + self.rng.uniform(-0.3, 0.3), z + self.rng.uniform(-1.5, 1.5),
                                self.rng.uniform(0.5, 1.1), self.rng.uniform(0.5, 1.1), self.rng.uniform(0, 6.28))
        for (x, z) in ((31.7, 18.0), (38.3, -21.0), (31.8, -33.0)):
            self.ground('puddle', x, z, 1.3, 2.4, self.rng.uniform(-0.2, 0.2))
        # sidewalks: grime, leaves under the trees ('stains' retirado: los chicles los pinta materials.js)
        for x0, x1 in ((28.2, 30.9), (39.1, 41.8)):
            self.scatter(['sidewalk_mix', 'dirt_b'], (x0, -43, x1, 43), 12, (1.2, 2.4), (0.35, 0.6))

    def parking(self):
        x = -42.8
        while x < 0.0:
            self.line(x, 46.9, x, 51.9, 0.1, WHITE)
            x += 2.6
        x = -41.5
        while x < 1.0:
            self.line(x, 55.5, x, 60.5, 0.1, WHITE)
            x += 2.6
        self.line(-43.5, 53.7, 1.5, 53.7, 0.1, YELLOW, dash=2.0, gap=2.0)
        rect = (-43.5, 47.0, 1.5, 67.5)
        self.scatter(['oil_a', 'oil_b'], (-43.0, 47.5, 0.0, 51.5), 9, (0.6, 1.3))
        self.scatter(['oil_a', 'oil_b'], (-43.0, 56.0, 0.0, 60.0), 7, (0.6, 1.3))
        self.scatter(['cracks_a', 'cracks_b'], rect, 9, (1.6, 3.5))
        self.scatter(['patch'], rect, 4, (1.5, 3.0), (0.4, 0.8))
        self.scatter(['litter', 'dirt_a'], rect, 6, (1.0, 2.0), (0.5, 1.0))
        self.ground('manhole', -20.0, 53.5, 0.8, 0.8, 0.3)
        self.ground('puddle', -30.0, 64.5, 2.0, 3.4, 0.4)
        self.ground('puddle', -8.0, 53.0, 1.4, 2.2, 1.2)

    def streets(self):
        rng = self.rng
        # west street: gutter drains, manholes, puddles in the gutter, litter
        z = -50.0
        while z < 44.0:
            self.ground('drain', -40.5, z, 0.3, 0.7, 0.0, along=True)
            z += 11.0
        for (x, z) in ((-38.6, -12.0), (-42.0, 22.0)):
            self.ground('manhole', x, z, 0.75, 0.75, rng.uniform(0, 6.28))
        for z in (-30.5, 7.0, 31.0):
            self.ground('puddle', -40.5, z, 1.0, 2.6, rng.uniform(-0.1, 0.1))
        self.scatter(['litter', 'dirt_a', 'dirt_b', 'dirt_b'], (-43.6, -55, -37.4, 45), 22, (0.8, 2.0))
        self.ground('oil_a', -42.2, -5.0, 1.2, 1.4, 0.2)
        # alley
        a, b, c, d = LY.ALLEY
        self.scatter(['dirt_a', 'dirt_b', 'litter', 'oil_b'], (a + 0.5, b + 0.4, c - 0.5, d - 0.4), 12, (0.8, 2.0))
        for x in (-28.0, -14.0):
            self.ground('puddle', x, 27.75, 1.1, 2.2, math.pi / 2)
        # north / south streets, square, plaza
        for r in (LY.NORTH_ST, LY.SOUTH_ST):
            self.scatter(['sidewalk_mix', 'sidewalk_mix', 'litter', 'dirt_b'], (r[0] + 0.3, r[1], r[2] - 0.3, r[3]), 8, (0.8, 2.2))
            self.ground('manhole_sq', (r[0] + r[2]) / 2 + 1.2, (r[1] + r[3]) / 2, 0.7, 0.7, 0.0)
        a, b, c, d = LY.SQUARE
        self.scatter(['sidewalk_mix', 'sidewalk_mix', 'dirt_b', 'litter'], (a, b, c - 3, d), 26, (1.0, 2.6))
        for (x, z) in ((-20.0, -50.5), (8.0, -47.0), (26.0, -50.0)):
            self.ground('manhole', x, z, 0.75, 0.75, rng.uniform(0, 6.28))
        a, b, c, d = LY.PLAZA
        self.scatter(['sidewalk_mix', 'dirt_b', 'dirt_b'], (a + 0.5, b + 0.5, c - 0.5, d - 0.5), 18, (1.0, 2.6))
        self.ground('manhole', 4.5, -2.5, 0.75, 0.75, 0.4)
        self.ground('manhole_sq', -12.5, 3.0, 0.7, 0.7, 0.0)
        for (x, z) in ((-10.0, -10.0), (2.5, -10.5), (10.5, -8.5), (10.8, 1.5), (-0.5, 10.5), (-9.5, 10.8),
                       (-7.0, -25.0), (7.0, 25.0), (-32.0, -47.5), (22.0, -46.5), (-8.0, -47.0)):
            for _ in range(2):
                self.ground('leaves', x + rng.uniform(-1.2, 1.2), z + rng.uniform(-1.2, 1.2), rng.uniform(1.6, 2.6),
                            rng.uniform(1.2, 2.0), rng.uniform(0, 6.28))
        # terrace / kiosk / benches litter
        for (x, z) in ((-14.5, -1.0), (-14.0, 5.0), (8.0, 10.6), (-2.0, 6.4), (3.6, 0.0), (-2.0, -6.4)):
            self.ground('litter', x, z, rng.uniform(1.0, 1.6), rng.uniform(0.6, 1.0), rng.uniform(0, 6.28))
        # yard: dirt
        self.scatter(['dirt_a', 'dirt_b'], LY.YARD, 10, (1.5, 3.5))

    # -------------------------------------------------------------------------------- walls
    def walls(self):
        rng = self.rng
        grafs = ['graf_0', 'graf_1', 'graf_2', 'graf_3']
        plaza = LY.PLAZA
        for (fr, u0, u1, v0, v1) in self.ctx.closed_shutters:
            p = fr.p((u0 + u1) / 2, 1.0, 0.0)
            in_plaza = plaza[0] - 1 <= p[0] <= plaza[2] + 1 and plaza[1] - 1 <= p[2] <= plaza[3] + 1
            if rng.random() < (0.35 if in_plaza else 0.75):
                w = min(u1 - u0 - 0.3, 2.8)
                self.wall(rng.choice(grafs), fr, (u0 + u1) / 2 + rng.uniform(-0.2, 0.2), v0 + (v1 - v0) * 0.42,
                          w, w * 0.5, wout=-0.084)
        for f in self.ctx.facades:
            fr, W, ops = f['frame'], f['W'], f['ops']
            p = fr.p(W / 2, 1.0, 0.0)
            in_plaza = plaza[0] - 1 <= p[0] <= plaza[2] + 1 and plaza[1] - 1 <= p[2] <= plaza[3] + 1
            inside_play = LY.PLAY['x0'] - 2 <= p[0] <= LY.PLAY['x1'] + 2 and LY.PLAY['z0'] - 2 <= p[2] <= LY.PLAY['z1'] + 2
            if not inside_play:
                continue
            gy = self.ground_y(*fr.p(W / 2, 0.0, 0.6)[0::2])
            # free intervals at street level (v 0..2.6)
            occ = sorted((o.u0 - 0.25, o.u1 + 0.25) for o in ops if o.v0 < 2.6)
            free = []
            u = 0.3
            for (a, b) in occ:
                if a > u + 0.05:
                    free.append((u, a))
                u = max(u, b)
            if W - 0.3 > u + 0.05:
                free.append((u, W - 0.3))
            vb = (gy or 0.0)
            # the stone ring of a vaulted arch (0.45-0.56 m) and the zaguan frame (0.3 m) stick out further than the
            # 0.25 m margin above: nothing is pasted over them (filtered at the end, so the RNG sequence is unchanged)
            keep = [(o.u0 - EDGE[o.kind], o.u1 + EDGE[o.kind]) for o in ops if o.kind in EDGE]

            def put(name, fr, uc, vc, w, h, **kw):
                if any(uc + w / 2 > k0 and uc - w / 2 < k1 for (k0, k1) in keep):
                    return
                self.wall(name, fr, uc, vc, w, h, **kw)
            for (a, b) in free:
                L = b - a
                if L < 1.2:
                    continue
                r = rng.random()
                if L >= 4.5 and r < (0.1 if in_plaza else 0.28):
                    w = min(L - 0.4, rng.uniform(4.0, 5.5))
                    put('graf_wide', fr, (a + b) / 2, vb + 1.15, w, w * 0.25, base_h=f['base_h'])
                elif L >= 2.0 and r < (0.2 if in_plaza else 0.5):
                    w = min(L - 0.3, rng.uniform(1.6, 2.4))
                    put(rng.choice(grafs), fr, (a + b) / 2 + rng.uniform(-0.2, 0.2), vb + rng.uniform(1.0, 1.4), w,
                    w * 0.5, base_h=f['base_h'])
                elif r < 0.72:
                    k = rng.randint(1, 3)
                    x = a + rng.uniform(0.2, max(0.25, L - 0.7 * k - 0.2))
                    for i in range(k):
                        if x + 0.65 > b:
                            break
                        put('poster_%d' % rng.randrange(4), fr, x + 0.32, vb + rng.uniform(1.45, 1.75), 0.6, 0.9,
                            wout=0.011 + i * 0.003, base_h=f['base_h'])
                        x += rng.uniform(0.45, 0.7)
            # humedad de capilaridad, chorretones bajo alféizares / balcones y polvo al pie del muro: ya no son
            # calcas; salen del mapa de desgaste (lvl/wear.py, a partir de ctx.facades)


EDGE = {'arch': 0.68, 'opening': 0.42}   # keep-out beyond the opening (ring / frame + 0.12 m of clear wall)


def place(B, ctx, zones):
    D = Decals(B, ctx, zones)
    D.avenue()
    D.parking()
    D.streets()
    D.walls()
    return D.n
