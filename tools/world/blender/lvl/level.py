"""Level orchestration: builds all geometry of calle_del_sol into a geo.Builder (pure Python)."""
import math

from . import building as BLD
from . import ground as GR
from . import layout as LY
from . import specials as SP
from . import structures as ST
from .geo import Builder
import json
import os

SURFACE = {
    'plaster': 'plaster', 'plaster_old': 'plaster', 'stone': 'concrete', 'stone_smooth': 'concrete',
    'brick': 'brick', 'roof_tiles': 'tile', 'terrace': 'tile', 'cobble': 'cobble', 'paving': 'cobble',
    'sidewalk': 'tile', 'asphalt': 'asphalt', 'curb': 'concrete', 'gravel': 'gravel', 'dirt': 'dirt',
    'concrete': 'concrete', 'concrete_floor': 'concrete', 'tile_floor': 'tile', 'tile_checker': 'tile',
    'shutter_metal': 'metal', 'metal_paint': 'metal', 'rust': 'metal', 'corrugated': 'metal', 'wood': 'wood',
    'wood_door': 'wood', 'louver': 'wood', 'fabric': 'fabric', 'glass': 'glass', 'shopglass': 'glass', 'iron': 'metal', 'paint': 'metal',
    'plastic': 'plastic', 'water': 'water', 'signs': 'metal', 'decals': 'concrete', 'foliage': 'grass',
    'bark': 'wood', 'interior': 'plaster', 'scrim': 'fabric', 'steel': 'metal', 'netting': 'fabric', 'ads': 'glass', 'estancias': 'wood',
}


class Ctx:
    def __init__(self, lots):
        self.lots = lots
        self.tops = {l.id: BLD.lot_top(l) for l in lots}
        self.props = []            # dict(kind, pos, yaw, scale)
        self.facades = []
        self.closed_shutters = []
        self.showcase = [(42.3, 12.97)]   # escaparates destacados: persiana subida y luz (avenida, junto a la marquesina)
        self.lights = []
        self.markers = []
        self.h_ground_of_current = BLD.H_GROUND
        self._sign_i = 0
        self.sign_pool = [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 16, 2, 5, 7, 9, 11, 13, 1]

    def next_sign(self, rng):
        s = self.sign_pool[self._sign_i % len(self.sign_pool)]
        self._sign_i += 1
        return s if rng.random() < 0.8 else -1

    def add_prop(self, kind, pos, yaw=0.0, scale=1.0, **kw):
        d = dict(kind=kind, pos=[round(pos[0], 3), round(pos[1], 3), round(pos[2], 3)], yaw=round(yaw, 4),
                 scale=scale)
        d.update(kw)
        self.props.append(d)

    def surface_of(self, mat):
        return SURFACE.get(mat, 'concrete')

    def neighbor_height(self, lot, side, t0, t1):
        """Lowest top of the lots touching `lot` along side over the world interval [t0, t1]."""
        eps = 0.05
        best = None
        for o in self.lots:
            if o is lot:
                continue
            if side == 'N':
                hit = abs(o.z1 - lot.z0) < eps and o.x1 > t0 + eps and o.x0 < t1 - eps
            elif side == 'S':
                hit = abs(o.z0 - lot.z1) < eps and o.x1 > t0 + eps and o.x0 < t1 - eps
            elif side == 'E':
                hit = abs(o.x0 - lot.x1) < eps and o.z1 > t0 + eps and o.z0 < t1 - eps
            else:
                hit = abs(o.x1 - lot.x0) < eps and o.z1 > t0 + eps and o.z0 < t1 - eps
            if hit:
                h = self.tops[o.id]
                best = h if best is None else min(best, h)
        return 0.0 if best is None else best


def load_kit(root=None):
    root = root or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
    p = os.path.join(root, 'public', 'assets', 'env', 'props', 'props_manifest.json')
    try:
        with open(p) as f:
            return json.load(f).get('props', {})
    except Exception:
        return {}


def build(only=None, kit=None):
    from . import props as PR
    PR.OBSTACLES.clear()
    PR.AUDIO.clear()
    B = Builder()
    kit = load_kit() if kit is None else kit
    B.kit = kit
    lots = LY.lots()
    if only:
        lots = [l for l in lots if l.id in only]
    ctx = Ctx(lots)
    for lot in lots:
        BLD.build_lot(B, lot, ctx)
    # no ground under closed buildings (saves triangles and lightmap space)
    zones = LY.ground_zones() + [dict(rect=(l.x0, l.z0, l.x1, l.z1), mat=None, prio=90) for l in lots if not l.enter]
    GR.build_ground(B, zones, LY.ground_bounds())
    ST.build_all(B, ctx, lots)
    P = SP.place_all(B, ctx, kit)
    for kp in B.kitprops:     # vegetation / pots from the builders → env-kit instances
        extra = {k: v for k, v in kp.items() if k not in ('id', 'pos', 'yaw', 'scale')}
        ctx.add_prop('kit', kp['pos'], kp['yaw'], round(kp['scale'], 3), id=kp['id'], **extra)
    ctx.cover = P.cover
    from . import decal_place as DP
    ctx.n_decals = DP.place(B, ctx, zones)
    ctx.audio = audio_setup(ctx, lots)
    from . import zones as ZN
    ctx.rooms = ZN.build(B)
    from . import wear as WR
    WR.collect(B, ctx)
    return B, ctx, lots


def audio_setup(ctx, lots):
    """Positional ambience emitters + indoor volumes for the audio system (docs/requests/audio.md)."""
    from . import props as PR
    from . import palette as PAL
    em = [dict(sound=s_, p=[round(v, 2) for v in p], volume=vol, radius=r) for (s_, p, vol, r) in PR.AUDIO]
    # TVs / radios behind a few open upper-floor windows facing the streets (one per lot at most)
    rng = PAL.rng_for('tv')
    used = set()
    for f in ctx.facades:
        if f['lot'] in used or f['kind'] != 'street':
            continue
        cands = [o for o in f['ops'] if o.kind in ('window', 'balcony') and 4.0 < o.v0 < 8.0]
        if not cands or rng.random() > 0.12 or len(used) >= 8:
            continue
        o = rng.choice(cands)
        fr = f['frame']
        p = fr.p((o.u0 + o.u1) / 2, (o.v0 + o.v1) / 2, -0.8)
        em.append(dict(sound='amb.tv', p=[round(v, 2) for v in p], volume=0.7, radius=16.0))
        used.add(f['lot'])
    em.append(dict(sound='amb.tv', p=[-19.0, 2.9, -3.0], volume=0.9, radius=18.0))     # TV in the bar
    # pigeons on cornices / ridges around the plaza, the market and the bell tower
    tops = ctx.tops
    px0, pz0, px1, pz1 = LY.PLAZA
    perch = []
    for l in lots:
        if l.id.startswith('BK') or l.id == 'CB':
            continue
        if abs(l.x1 - px0) < 0.1 and l.z0 < pz1 and l.z1 > pz0:
            perch.append((l.x1 - 0.3, tops[l.id] + 0.3, (l.z0 + l.z1) / 2))
        elif abs(l.x0 - px1) < 0.1 and l.z0 < pz1 and l.z1 > pz0:
            perch.append((l.x0 + 0.3, tops[l.id] + 0.3, (l.z0 + l.z1) / 2))
        elif abs(l.z1 - pz0) < 0.1 and l.x0 < px1 and l.x1 > px0:
            perch.append(((l.x0 + l.x1) / 2, tops[l.id] + 0.3, l.z1 - 0.3))
        elif abs(l.z0 - pz1) < 0.1 and l.x0 < px1 and l.x1 > px0:
            perch.append(((l.x0 + l.x1) / 2, tops[l.id] + 0.3, l.z0 + 0.3))
    for p in perch[::2][:5]:
        em.append(dict(sound='amb.pigeons', p=[round(v, 2) for v in p], volume=0.8, radius=28.0))
    em.append(dict(sound='amb.pigeons', p=[-10.0, 10.0, -63.0], volume=0.9, radius=30.0))
    em.append(dict(sound='amb.pigeons', p=[-50.0, 22.0, -96.0], volume=1.0, radius=45.0))
    indoor = [
        [-36.6, 0.0, -3.6, -18.4, 3.9, 7.6],        # bar
        [14.4, 0.0, 2.4, 27.6, 7.1, 14.6],          # sniper house (both floors)
        [-37.0, 0.0, -29.0, -31.0, 3.0, -26.0],     # zaguan W1c
        [-18.0, 0.0, -29.0, -12.0, 3.0, -26.0],     # zaguan W1e
        [14.0, 0.0, -12.5, 28.0, 3.8, -8.5],        # arch passage E2b
        [-28.0, 0.0, -70.0, 8.0, 6.6, -56.5],       # market hall
        [16.2, -3.2, -55.4, 18.8, 0.0, -50.0],      # metro stairs (lower part)
    ]
    return dict(emitters=em, indoor=indoor)


if __name__ == '__main__':
    import sys
    import time
    t = time.time()
    B, ctx, lots = build()
    nb = len(B.buckets)
    nv = sum(b.nverts() for b in B.buckets.values())
    print(f'built in {time.time() - t:.2f}s buckets={nb} verts={nv} tris~{B.tri_count} props={len(ctx.props)} '
          f'colliders={len(B.colliders)}')
    from . import cameras as CAM
    CAM.check(B, ctx, LY.MENU_CAMERAS, load_kit())
    by = {}
    for (mat, mode, cell), b in B.buckets.items():
        k = (mat, mode)
        by.setdefault(k, [0, 0])
        by[k][0] += 1
        by[k][1] += b.npoly
    for k in sorted(by, key=lambda k: -by[k][1]):
        print(f'  {k[0]:14s} {k[1]}  buckets={by[k][0]:3d} polys={by[k][1]}')
