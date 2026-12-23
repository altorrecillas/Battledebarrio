"""Hand-placed level content for calle_del_sol: street furniture, cover, vehicles, set dressing.
(Enterable interiors and large structures live in structures.py.)

Coordinates: game metres (X east, Y up, Z south). yaw: local +Z (front) = (sin yaw, 0, cos yaw);
so yaw 0 faces south, pi faces north, +pi/2 faces east, -pi/2 faces west.
"""
import math

from . import palette as PAL
from . import props as PR

S, N, E, W = 0.0, math.pi, math.pi / 2, -math.pi / 2


class Placer:
    def __init__(self, B, ctx, kit):
        self.B = B
        self.ctx = ctx
        self.kit = kit or {}
        self.rng = PAL.rng_for('specials')
        self.cover = []

    def put(self, what, x, z, yaw=0.0, y=0.0, cover=None, **kw):
        fn = PR.BUILDERS[what]
        fn(self.B, (x, y, z), yaw, PAL.rng_for(what, round(x, 2), round(z, 2)), **kw)
        if cover:   # con el modelo del kit, la cobertura sale de sus medidas
            self.cover_box(x, z, yaw, PR.kit_cover(self.B, what, kw) or cover)

    def kitprop(self, ids, x, z, yaw=0.0, y=0.0, cover=None, fallback=None, **kw):
        """Instance a kit prop (first available id); otherwise build the procedural fallback."""
        for pid in ids if isinstance(ids, (list, tuple)) else [ids]:
            if pid in self.kit:
                self.ctx.add_prop('kit', (x, y, z), yaw, 1.0, id=pid, **kw)
                if cover:
                    self.cover_box(x, z, yaw, cover)
                return True
        if fallback:
            self.put(fallback, x, z, yaw, y=y, cover=cover)
        return False

    def cover_box(self, x, z, yaw, size):
        """Cover points around a box obstacle (size = (sx, sz, h)): 4 sides, normal points away."""
        sx, sz, h = size
        c, s = math.cos(yaw), math.sin(yaw)
        for (lx, lz) in ((0, sz / 2 + 0.6), (0, -sz / 2 - 0.6), (sx / 2 + 0.6, 0), (-sx / 2 - 0.6, 0)):
            wx = x + lx * c + lz * s
            wz = z - lx * s + lz * c
            n = (wx - x, 0.0, wz - z)
            ln = math.hypot(n[0], n[2]) or 1
            self.cover.append(dict(p=[round(wx, 2), 0.0, round(wz, 2)], n=[n[0] / ln, 0.0, n[2] / ln], h=h))


# coches de barrio de los 90-2000 (docs/requests/world.md §12)
CAR_PAINT = [[0.85, 0.85, 0.82], [0.75, 0.60, 0.35], [0.60, 0.05, 0.04], [0.30, 0.04, 0.05], [0.25, 0.35, 0.55],
             [0.06, 0.10, 0.22], [0.15, 0.30, 0.20], [0.55, 0.57, 0.58], [0.10, 0.12, 0.15]]
# parte de coches en su versión _02 (más castigada; §12 pide ≈ 0,4). A 0: cada _02 trae su juego de texturas de 4K/2K
# (5 materiales, ≈ 68 MB de GPU comprimidas cada modelo) y los dos juntos pasan del tope de +120 MB de la tanda
WORN_SHARE = 0.0


def car(P, x, z, yaw, color=None, kind='hatch'):
    # la tirada de P.rng se conserva tal cual (de ella cuelga el resto del mapa); color y variante salen de los dados
    # propios de cada coche (WORN_SHARE de ellos en la versión _02)
    pick = color or P.rng.choice([[0.6, 0.05, 0.04], [0.85, 0.85, 0.82], [0.1, 0.12, 0.15], [0.25, 0.35, 0.55],
                                  [0.55, 0.56, 0.58], [0.15, 0.3, 0.2], [0.75, 0.6, 0.35], [0.9, 0.9, 0.9]])
    cr = PAL.rng_for('car', round(x, 2), round(z, 2))
    col = color or cr.choice(CAR_PAINT)
    worn = cr.random() < WORN_SHARE
    ids = {'hatch': ['car_hatch_02', 'car_hatch_01'] if worn else ['car_hatch_01', 'car_hatch_02'],
           'sedan': ['car_sedan_02', 'car_sedan_01', 'car_hatch_01'] if worn else ['car_sedan_01', 'car_hatch_01'],
           'van': ['van_delivery_01', 'car_van_01', 'car_hatch_01'],
           'burned': ['car_wreck_burned_01', 'car_hatch_01']}[kind]
    size = {'hatch': (1.8, 3.9, 1.45), 'sedan': (1.85, 4.5, 1.45), 'van': (2.1, 5.0, 2.1), 'burned': (1.8, 3.9, 1.3)}[kind]
    if kind == 'burned' and 'car_wreck_burned_01' in P.kit:
        # el casco quemado ya viene quemado: sin tinte ni «burned» (que solo oscurece un coche sano)
        P.kitprop(ids, x, z, yaw, cover=(1.72, 4.53, 1.38), variant=kind)
        return
    del pick
    P.kitprop(ids, x, z, yaw, cover=size, color=col, burned=(kind == 'burned'), variant=kind)


def place_all(B, ctx, kit=None):
    P = Placer(B, ctx, kit)
    plaza(P)
    west_street(P)
    north_street(P)
    south_street(P)
    alley(P)
    patio(P)
    avenue(P)
    square(P)
    parking(P)
    yard(P)
    kit_dressing(P)
    facade_props(P)
    facade_dressing(P)
    kit_extras(P)
    return P


def _ground_y(x, z):
    from . import layout as LY
    best = None
    for zn in LY.ground_zones():
        x0, z0, x1, z1 = zn['rect']
        if x0 <= x <= x1 and z0 <= z <= z1 and (best is None or zn.get('prio', 0) >= best.get('prio', 0)):
            best = zn
    return best.get('y', 0.0) if best else 0.0


def kit_dressing(P):
    """Extra set dressing from the env-kit (instanced at runtime, baked as occluders)."""
    items = [
        ('scooter_01', -43.3, -16.0, 0.05, None, [0.05, 0.33, 0.36]),            # west street, against the shutters
        ('scooter_01', -37.8, 18.0, math.pi - 0.08, None, [0.55, 0.06, 0.05]),
        ('scooter_01', -12.0, 28.9, math.pi / 2, None, [0.80, 0.74, 0.58]),       # alley
        ('scooter_01', 40.6, -12.0, 0.0, None, [0.10, 0.20, 0.42]),               # avenue, east sidewalk
        ('phone_booth_01', -35.5, -45.3, 0.0, (1.0, 0.8, 2.2)),
        ('cardboard_boxes_01', -20.0, 26.6, 0.3, None),
        ('cardboard_boxes_01', -5.0, 29.0, 1.0, None),
        ('cardboard_boxes_01', -43.2, 26.0, 0.4, None),
    ]
    for (pid, x, z, yaw, cover, *col) in items:
        P.kitprop([pid], x, z, yaw, y=_ground_y(x, z), cover=cover, **({'color': col[0]} if col else {}))


# ------------------------------------------------------------------------------------------ plaza
def plaza(P):
    cx, cz = -2.0, 0.0
    P.put('fountain', cx, cz, 0.0, cover=(6.4, 6.4, 0.58))
    for (dx, dz, yaw) in ((5.6, 0, W), (-5.6, 0, E), (0, 5.6, N), (0, -5.6, S)):
        P.put('bench', cx + dx, cz + dz, yaw)
    # orange trees (in pits) around the fountain
    for (x, z) in ((-10.0, -10.0), (2.5, -10.5), (10.5, -8.5), (10.8, 1.5), (-0.5, 10.5), (-9.5, 10.8)):
        P.put('tree', x, z, P.rng.uniform(0, 6.28), kind='orange')
    # newspaper kiosk (SE) and large planters (cover)
    P.put('kiosk', 8.0, 8.5, W, cover=(2.6, 1.9, 2.4))
    for (x, z) in ((-7.5, -6.5), (4.0, 6.0), (6.5, -5.0)):
        P.put('planter', x, z, 0.0, w=1.6, d=1.6, h=0.85, cover=(1.6, 1.6, 0.85))
    # bar terrace in front of the bar (west side of the plaza, bar front x=-18, z -2.8..6.8)
    for (x, z) in ((-16.3, -1.2), (-13.4, -1.0), (-16.2, 2.2), (-13.2, 2.4), (-16.4, 5.6), (-13.5, 5.8)):
        P.put('table_set', x, z, P.rng.uniform(0, 6.28))
    for (x, z) in ((-14.8, 0.6), (-14.8, 4.2)):
        P.put('parasol', x, z, 0.3, r=1.7, row=2)
    for z in (-3.6, -0.3, 3.0, 6.6):
        P.put('planter', -11.2, z + 0.9, 0.0, w=0.5, d=1.5, h=0.6, cover=(0.5, 1.5, 0.6))
    # street lamps at the corners + bollards at the street mouths
    for (x, z) in ((-16.6, -13.6), (12.6, -13.6), (-16.6, 13.6), (12.6, 13.6)):
        P.put('street_lamp', x, z, 0.0, height=4.4)
    for x in (-11.2, -8.8, -6.4, -4.0, -2.6):
        P.put('bollard', x, -14.6, 0.0)
    for x in (2.8, 5.2, 7.6, 10.0, 11.4):
        P.put('bollard', x, 14.6, 0.0)
    P.put('trash_bin', -4.2, -13.8, S)
    P.put('trash_bin', 12.8, 6.0, W)
    # delivery van parked in the NE corner (breaks the arch <-> plaza sightline)
    car(P, 10.8, -11.8, 0.25, kind='van', color=[0.9, 0.9, 0.88])


# ------------------------------------------------------------------------------------------ west street
def west_street(P):
    # staggered blockers break the 100 m sightline of Calle del Sol
    car(P, -42.6, -6.0, 0.02, kind='van', color=[0.85, 0.85, 0.82])
    P.put('skip', -38.9, 13.5, 0.0, cover=(3.6, 1.75, 1.25))
    for (x, z, k) in ((-42.9, -40.5, 'green'), (-42.9, -38.9, 'yellow'), (-42.9, -37.3, 'blue')):
        P.put('dumpster', x, z, E, kind=k, cover=(1.37, 1.1, 1.2))
    for (x, z, k) in ((-38.2, 30.6, 'green'), (-38.2, 32.2, 'green')):
        P.put('dumpster', x, z, W, kind=k, cover=(1.37, 1.1, 1.2))
    P.put('igloo', -42.6, 34.5, 0.0, cover=(1.4, 1.4, 1.5))
    P.put('crate_stack', -38.3, -20.0, 0.3)
    P.put('trash_bags', -38.4, 28.8, 0.0)
    P.put('planter', -38.0, -12.5, 0.0, w=0.8, d=0.8, h=0.7, cover=(0.8, 0.8, 0.7))
    P.put('planter', -43.0, 3.0, 0.0, w=0.8, d=0.8, h=0.7, cover=(0.8, 0.8, 0.7))
    P.put('pallet_stack', -42.9, -26.0, 0.2, n=5, cover=(1.2, 0.8, 0.72))
    car(P, -42.8, 40.5, 0.0, kind='hatch')
    for z in (-48.0, -22.0, 4.0, 26.0):
        P.put('bollard', -37.4, z, 0.0)


# ------------------------------------------------------------------------------------------ north street
def north_street(P):
    P.put('planter', -7.0, -31.0, 0.0, w=2.2, d=1.2, h=0.85, cover=(2.2, 1.2, 0.85))
    P.put('tree', -7.0, -25.0, 1.0, kind='orange')
    P.put('bench', -10.9, -36.0, E)
    P.put('bench', -3.1, -21.0, W)
    P.put('crate_stack', -3.0, -38.5, 0.4)
    P.put('dumpster', -2.8, -27.5, W, kind='yellow', cover=(1.37, 1.1, 1.2))
    P.put('dumpster', -2.8, -25.9, W, kind='green', cover=(1.37, 1.1, 1.2))
    P.put('street_lamp', -11.3, -29.0, 0.0)
    P.put('street_lamp', -2.7, -40.0, 0.0)


# ------------------------------------------------------------------------------------------ south street
def south_street(P):
    P.put('stall', 3.4, 20.5, E, w=2.6, cover=(2.6, 1.0, 1.2))     # fruit stall in front of a shop
    P.put('planter', 7.0, 34.0, 0.0, w=2.2, d=1.2, h=0.85, cover=(2.2, 1.2, 0.85))
    P.put('tree', 7.0, 25.0, 2.0, kind='orange')
    P.put('dumpster', 2.9, 31.2, E, kind='green', cover=(1.37, 1.1, 1.2))
    P.put('trash_bags', 2.8, 33.0, 0.0)
    P.put('bench', 11.0, 29.0, W)
    car(P, 10.4, 40.0, 0.04, kind='hatch')
    P.put('street_lamp', 2.7, 37.5, 0.0)
    P.put('street_lamp', 11.3, 22.0, 0.0)


# ------------------------------------------------------------------------------------------ alley
def alley(P):
    P.put('dumpster', -30.0, 27.0, S, kind='green', cover=(1.37, 1.1, 1.2))
    P.put('dumpster', -28.5, 27.0, S, kind='green', cover=(1.37, 1.1, 1.2))
    P.put('dumpster', -14.0, 28.6, N, kind='grey', cover=(1.37, 1.1, 1.2))
    P.put('trash_bags', -26.5, 26.8, 0.0)
    P.put('trash_bags', -12.0, 28.8, 0.0)
    P.put('crate_stack', -21.0, 28.9, 0.2)
    P.put('pallet_stack', -6.0, 26.8, 0.1, n=4, cover=(1.2, 0.8, 0.6))
    P.put('crate_stack', -34.5, 26.8, 0.7)
    rng = P.rng
    # laundry lines + cables across the alley
    for x in (-33.0, -24.5, -17.0, -8.0, -2.0):
        y = rng.uniform(5.0, 9.5)
        PR.laundry_line(P.B, (x, y, 26.05), (x + rng.uniform(-1.5, 1.5), y + rng.uniform(-0.3, 0.3), 29.45), rng)
    for x in (-29.0, -20.0, -11.0, -4.0):
        y = rng.uniform(6.0, 8.5)
        PR.cable_span(P.B, (x, y, 26.05), (x + rng.uniform(-3, 3), y + rng.uniform(-0.5, 0.5), 29.45), sag=0.25)


# ------------------------------------------------------------------------------------------ patio
def patio(P):
    # small well (aljibe) + potted plants + chairs; external stair is in structures.py
    P.put('planter', -24.5, -30.5, 0.0, w=1.0, d=1.0, h=0.9, cover=(1.0, 1.0, 0.9))
    P.put('table_set', -21.0, -31.0, 0.5, chairs=2)
    P.put('crate_stack', -30.2, -32.2, 0.0)
    for (x, z) in ((-30.4, -24.0), (-18.6, -32.4), (-25.0, -32.5), (-18.6, -24.6)):
        P.put('planter', x, z, 0.0, w=0.45, d=0.45, h=0.45)
    rng = P.rng
    # guirnaldas de banderines de verbena de pared a pared (x -31 / -18), en zigzag a 4,6-5,2 m
    for i, (za, zb) in enumerate(((-31.6, -30.4), (-28.6, -27.2), (-25.4, -24.0), (-30.0, -23.2))):
        PR.bunting(P.B, (-31.0 + 0.02, 4.7 + rng.uniform(0, 0.5), za), (-18.0 - 0.02, 4.8 + rng.uniform(0, 0.45), zb), rng,
                   sag=rng.uniform(0.38, 0.6), phase=i * 0.37)


# ------------------------------------------------------------------------------------------ avenue
def avenue(P):
    rng = P.rng
    # trees in pits on both sidewalks
    for z in range(-38, 42, 9):
        P.put('tree', 29.6, z + rng.uniform(-0.5, 0.5), rng.uniform(0, 6.28), y=0.15, kind='orange', height=rng.uniform(3.8, 4.8))
        P.put('tree', 40.4, z + 4 + rng.uniform(-0.5, 0.5), rng.uniform(0, 6.28), y=0.15, kind='orange', height=rng.uniform(3.8, 4.8))
    # parallel-parked cars along both curbs (gaps let players cross)
    for z in (-34.0, -28.5, -14.0, 3.5, 9.0, 27.0, 36.5):
        car(P, 32.0, z, math.pi + rng.uniform(-0.02, 0.02), kind=rng.choice(['hatch', 'sedan', 'hatch']))
    for z in (-40.0, -22.0, -16.5, 14.0, 19.5, 33.0):
        car(P, 38.0, z, rng.uniform(-0.02, 0.02), kind=rng.choice(['hatch', 'sedan']))
    # burned car in the middle of the road + a double-parked delivery van
    car(P, 35.2, -4.5, 0.55, kind='burned')
    car(P, 34.2, 22.5, math.pi + 0.05, kind='van', color=[0.95, 0.95, 0.95])
    # road works narrowing the avenue (jersey barriers + fences): blocks the long N-S sightline
    for (x, z, yaw) in ((36.5, -24.0, 0.0), (36.5, -26.2, 0.0), (35.5, -27.6, 0.5)):
        P.put('jersey', x, z, yaw + math.pi / 2, color=PAL.rgba((0.95, 0.25, 0.12)), cover=(0.6, 2.0, 0.8))
    if PR.kit_has(P.B, 'fence_panel_01'):
        # panel del kit: sus pies (70 cm) no caben entre las barreras (cara E en x 36,8) y el coche aparcado en z -22
        # (cara O en x 37,08); va 22 cm hacia la acera y acaba antes del coche, que ya cierra ese tramo
        PR.fence(P.B, (37.22, -28.0), (37.22, -24.51), rng, h=1.9, screen=False)
    else:
        PR.fence(P.B, (37.0, -29.0), (37.0, -21.0), rng, h=1.9, screen=False)
    P.put('bus_shelter', 40.6, 6.0, W)
    for z in (-44.0, -20.0, 0.0, 20.0, 40.0):
        P.put('street_lamp', 28.6, z, 0.0, y=0.15, height=5.0)
    P.put('trash_bin', 40.8, -6.0, W, y=0.15)
    P.put('trash_bin', 29.2, 14.0, E, y=0.15)
    # cables across the avenue
    for z in (-30.0, -8.0, 16.0, 35.0):
        y = rng.uniform(6.5, 8.0)
        PR.cable_span(P.B, (28.05, y, z), (41.95, y + rng.uniform(-0.4, 0.4), z + rng.uniform(-2, 2)), sag=0.5)


# ------------------------------------------------------------------------------------------ market square
def square(P):
    rng = P.rng
    P.put('tree', -32.0, -47.5, 0.5, kind='orange')
    P.put('tree', 22.0, -46.5, 1.5, kind='orange')
    P.put('tree', -8.0, -47.0, 2.5, kind='orange')
    P.put('bench', -32.0, -50.0, S)
    P.put('bench', -12.0, -45.2, N)
    P.put('planter', 2.0, -50.0, 0.0, w=2.4, d=1.2, h=0.85, cover=(2.4, 1.2, 0.85))
    P.put('planter', -20.0, -49.0, 0.0, w=1.2, d=2.4, h=0.85, cover=(1.2, 2.4, 0.85))
    P.put('pallet_stack', -26.0, -55.0, 0.1, n=3, cover=(1.2, 0.8, 0.45))
    P.put('crate_stack', -24.5, -54.6, 0.3)
    P.put('crate_stack', 5.5, -54.8, 1.1)
    car(P, -40.0, -49.0, math.pi / 2 + 0.1, kind='van', color=[0.75, 0.15, 0.1])
    car(P, 30.5, -50.5, 0.3, kind='hatch')
    for (x, z) in ((-36.0, -45.0), (-4.0, -45.0), (12.0, -45.0), (26.0, -55.0)):
        P.put('street_lamp', x, z, 0.0, height=4.4)
    for x in (-2.0, 8.0):
        P.put('trash_bin', x, -44.8, N)


# ------------------------------------------------------------------------------------------ parking (spawn A)
def parking(P):
    rng = P.rng
    # perpendicular parking rows facing north/south; gaps leave lanes for spawning players
    for x in (-41.5, -38.9, -33.7, -28.5, -25.9, -18.1, -12.9, -7.7, -2.5):
        if rng.random() < 0.85:
            car(P, x, 49.4, math.pi + rng.uniform(-0.05, 0.05))
    for x in (-40.2, -35.0, -29.8, -22.0, -16.8, -9.0, -3.8):
        if rng.random() < 0.8:
            car(P, x, 58.0, rng.uniform(-0.05, 0.05), kind=rng.choice(['hatch', 'sedan']))
    for (x, z) in ((-44.0 + 3, 66.8), (-22.0, 66.5), (-6.0, 66.8)):
        P.put('street_lamp', x, z, 0.0, height=5.0)
    P.put('dumpster', -43.0, 67.2, 0.0, kind='green', cover=(1.37, 1.1, 1.2))
    P.put('dumpster', -41.5, 67.2, 0.0, kind='yellow', cover=(1.37, 1.1, 1.2))
    P.put('igloo', -0.5, 66.8, 0.0, cover=(1.4, 1.4, 1.5))


# ------------------------------------------------------------------------------------------ construction yard
def yard(P):
    rng = P.rng
    P.put('site_hut', 8.0, 62.5, S, cover=(6.0, 2.45, 2.7))
    P.put('skip', 21.0, 51.5, 0.2, cover=(3.6, 1.75, 1.25))
    P.put('sand_pile', 28.5, 55.0, 0.0)
    for (x, z, yaw) in ((14.5, 49.5, 0.1), (16.0, 49.4, 0.0), (15.2, 50.9, 0.3), (33.0, 50.0, 0.0), (34.4, 50.2, 0.1)):
        P.put('pallet_bricks', x, z, yaw, cover=(1.2, 1.0, 1.0))
    P.put('pallet_stack', 24.5, 49.0, 0.2, cover=(1.2, 0.8, 0.9))
    P.put('pallet_stack', 6.0, 50.5, 1.2, n=6, cover=(1.2, 0.8, 0.87))
    for (x, z, yaw) in ((39.5, 47.4, 0.0), (37.0, 47.4, 0.0)):
        P.put('jersey', x, z, yaw, color=PAL.rgba((0.95, 0.95, 0.92)), cover=(2.0, 0.6, 0.8))
    # fences: parking | yard (with gaps), yard edge along the dirt strip
    PR.fence(P.B, (2.0, 47.2), (2.0, 51.0), rng, h=2.0, screen=True)
    PR.fence(P.B, (2.0, 54.5), (2.0, 58.0), rng, h=2.0, screen=True)
    PR.fence(P.B, (2.0, 58.0), (12.0, 58.0), rng, h=2.0, screen=True)
    P.put('street_lamp', 3.0, 46.0, 0.0, y=0.15, height=5.0)


# ------------------------------------------------------------------------------------------ facade props
def facade_props(P):
    """Build the props requested by the facade generator (AC units, wall lanterns)."""
    rest = []
    for d in P.ctx.props:
        k = d['kind']
        if k in PR.BUILDERS:
            PR.BUILDERS[k](P.B, tuple(d['pos']), d['yaw'], PAL.rng_for(k, *d['pos']))
        else:
            rest.append(d)
    P.ctx.props[:] = rest


def facade_dressing(P):
    """Env-kit pieces on the facades, with their own dice (nothing else moves): butane bottles on balconies without
    pots and beside a few street doors, satellite dishes on the top-floor wall between openings."""
    B = P.B
    kb, kd = PR.kit_has(B, 'butane_bottle_01'), PR.kit_has(B, 'satellite_dish_01')
    if not (kb or kd):
        return
    from .building import fr_yaw
    scf = getattr(P.ctx, 'scaffolds', [])

    def clear(p):   # fuera del andamio de la obra (sus plataformas tapan los balcones)
        return not any(a <= p[0] <= b and c <= p[2] <= d for (a, b, c, d) in scf)
    for f in P.ctx.facades:
        fr, W, ops = f['frame'], f['W'], f['ops']
        rng = PAL.rng_for('facade_dressing', f['lot'], f['side'])
        yaw = fr_yaw(fr)

        def reach(q):   # las hojas de las contraventanas abiertas quedan planas en el muro, media luz a cada lado
            return 0.1 + (q.w / 2 + 0.05 if q.kind in ('window', 'balcony') else 0.0)

        acs = [q.p['ac'] for q in ops if 'ac' in q.p]     # máquinas de aire ya colgadas en este muro (building.py)

        def wall_free(u0, u1, v0, v1, skip=None):
            return 0.35 < u0 and u1 < W - 0.35 and not any(
                q is not skip and q.u0 - reach(q) < u1 and q.u1 + reach(q) > u0 and q.v0 - 0.15 < v1 and q.v1 + 0.15 > v0
                for q in ops) and not any(c[0] - 0.1 < u1 and c[1] + 0.1 > u0 and c[2] - 0.15 < v1 and c[3] + 0.15 > v0
                                          for c in acs)
        for o in ops:
            if kb and o.kind == 'balcony' and 'slab' in o.p and not o.p.get('pots') and rng.random() < 0.14:
                a, b_, bd, vs = o.p['slab']
                if bd >= 0.5:
                    u = a + 0.2 if rng.random() < 0.5 else b_ - 0.2
                    r = rng.uniform(0, 6.28)
                    if clear(fr.p(u, vs, 0.19)):
                        B.kitprop('butane_bottle_01', fr.p(u, vs, 0.19), yaw + r)
            elif kb and o.kind == 'door' and f['kind'] == 'street' and o.v0 < 0.5 and rng.random() < 0.1:
                u = o.u1 + 0.3
                if wall_free(u - 0.2, u + 0.2, 0.0, 0.7) and clear(fr.p(u, 0.0, 0.2)):
                    x, _, z = fr.p(u, 0.0, 0.2)
                    B.kitprop('butane_bottle_01', (x, _ground_y(x, z), z), yaw + rng.uniform(0, 6.28))
        if kd and f['kind'] == 'street' and f['H'] >= 6.0 and rng.random() < 0.5:
            top = [o for o in ops if o.kind in ('window', 'balcony') and o.v0 > f['H'] - 4.5]
            rng.shuffle(top)
            done = False
            for o in top:
                v = o.v0 + 1.15
                # a un lado del hueco, pasada la losa del balcón y la hoja abierta de la contraventana
                for sgn in (1, -1):
                    if sgn > 0:
                        u = max(o.p['slab'][1] + 0.6 if 'slab' in o.p else 0.0, o.u1 + o.w / 2 + 0.6)
                    else:
                        u = min(o.p['slab'][0] - 0.6 if 'slab' in o.p else W, o.u0 - o.w / 2 - 0.6)
                    if v + 0.8 < f['H'] - 0.4 and wall_free(u - 0.45, u + 0.45, v - 0.05, v + 0.8, skip=o) \
                            and clear(fr.p(u, v, 0.0)):
                        B.kitprop('satellite_dish_01', fr.p(u, v, 0.0), yaw + rng.uniform(-0.35, 0.35))
                        done = True
                        break
                if done:
                    break


def kit_extras(P):
    """New env-kit set dressing (no procedural counterpart): placed by hand where it fits, next to what was already
    there so no lane or cover changes. Each piece only if the kit has it."""
    B = P.B
    # un solo modelo de caja de fruta: cada tipo del kit son dos mallas más en cada pasada (vista y sombras)
    fruit = [i for i in ('crate_fruit_01',) if PR.kit_has(B, i)]

    def put(pid, x, z, yaw, y=None, cover=None, **kw):
        if not PR.kit_has(B, pid):
            return False
        B.kitprop(pid, (x, _ground_y(x, z) if y is None else y, z), yaw, **kw)
        if cover:
            P.cover_box(x, z, yaw, cover)
        return True
    # old sofa dumped beside the alley containers (soft cover: does not stop bullets)
    put('sofa_old_01', -32.45, 26.82, 0.06, noshoot=True)
    # STOP en las dos salidas de la avenida, en la acera de la derecha de quien llega (se circula por la derecha)
    put('sign_stop_01', 30.45, 37.2, math.pi)
    put('sign_stop_01', 39.55, -38.6, 0.0)
    # construction yard: concrete mixer by the sand pile, a pallet of cement sacks (cover) beside it
    put('concrete_mixer_01', 31.7, 56.3, math.pi / 2 + 0.25)
    if PR.kit_has(B, 'cement_sacks_01'):
        sx, sy, sz = PR.kit_size(B, 'cement_sacks_01')
        put('cement_sacks_01', 29.5, 58.3, 0.1, cover=(sx, sz, sy))
    # fruit crates: in front of the fruterias and at the ends of the market stalls (an empty one under a full one)
    if fruit:
        full, empty = fruit[0], fruit[-1]
        h2 = PR.kit_size(B, empty)[1]
        r = PAL.rng_for('fruit_crates')
        spots = [(-39.45, 67.72, 0.0), (-38.9, 67.74, 0.0), (25.0, -44.28, math.pi), (24.45, -44.3, math.pi),
                 (15.3, -44.28, math.pi), (14.76, -44.3, math.pi)]
        spots += [(x + 1.62, -68.75, 0.0) for x in (-24.5, -12.5, -0.5)]
        spots += [(x - 1.62, -60.05, math.pi) for x in (-19.0, 3.0)]
        for k, (x, z, yaw) in enumerate(spots):
            yw = yaw + r.uniform(-0.08, 0.08)
            if k % 3 == 2:          # stack: empty crate, full one on top
                put(empty, x, z, yw)
                gy = _ground_y(x, z)
                put(full, x + r.uniform(-0.02, 0.02), z, yw + r.uniform(-0.05, 0.05), y=gy + h2)
            else:
                put(full if r.random() < 0.7 else empty, x, z, yw)
