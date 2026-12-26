"""Map "calle_del_sol" — level layout (game coordinates: X east, Y up, Z south, north = -Z).

Playable area ~ x[-44, 42] x z[-56, 68] (+ building depth ~ 140 x 100 m footprint).

  z=-72 ┌───────────── north row (NB*) ─── MERCADO (covered market hall) ─── north row ──────────┐
  z=-56 │ WR │        PLAZA DEL MERCADO (spawn B, metro entrance)                          │ ER │
  z=-44 │    ├─ W1a ─ W1b ─ W1b2 ─┬ north st ┬─ E1a ─────── E1b ─┬──────── avenue ────────┤    │
        │ W  │ W1c  [ PATIO ] W1e  │ x[-12,-2]│ E1c  (courtyard)  │ E1d   x[28,42]         │    │
        │ s  │ W1d (2 fl, roof 2)  │          │      E1e          │                        │    │
  z=-15 │ t  ├ WPa ┐               ┴──────────┴───────┬──────────┤ E2b (arch passage)     │    │
        │ r  │ WPb │  PLAZA MAYOR x[-18,14] z[-15,15] │  E2c     │                        │    │
        │ e  │ bar │  fountain, orange trees, kiosk   │  E2d sniper house (roof 1)        │    │
  z=15  │ e  ├ WPc ┘ ─ W2a ─ W2b ─ W2c ──┬ south st ┬─┴─ E3a ────┤                        │    │
        │ t  │   alley (callejón) z[26,29.5]          │ x[2,12]  │  E3b                   │    │
  z=44  │    ├─ W2d ── W2e ── W2f ───────┴──────────┴── E3c ────┤                        │    │
        │    │  PARKING (spawn A)  x[-44,2]   │  CONSTRUCTION SITE x[2,42] (scaffolding)   │    │
  z=68  └────┴──────── south row (SB*) ───────┴───── building under renovation (CB) ──────┴────┘
"""
from .building import Lot

PLAY = dict(x0=-44.0, x1=42.0, z0=-56.0, z1=68.0)
NAME = 'Calle del Sol'
MINIMAP_BOUNDS = (-60.0, -76.0, 60.0, 84.0)     # x0, z0, x1, z1 del PNG del minimapa (make_minimap.py)

# west street, plaza etc. extents (used by ground + specials)
WEST_ST = (-44.0, -56.0, -37.0, 46.0)
NORTH_ST = (-12.0, -44.0, -2.0, -15.0)
SOUTH_ST = (2.0, 15.0, 12.0, 44.0)
PLAZA = (-18.0, -15.0, 14.0, 15.0)
SQUARE = (-44.0, -56.0, 42.0, -44.0)
AVENUE = (28.0, -56.0, 42.0, 46.0)
ALLEY = (-37.0, 26.0, 2.0, 29.5)
PATIO = (-31.0, -33.0, -18.0, -22.0)
SOUTH_AREA = (-44.0, 44.0, 42.0, 68.0)
PARKING = (-44.0, 46.5, 2.0, 68.0)
YARD = (2.0, 46.5, 42.0, 60.0)
MARKET = (-28.0, -70.0, 8.0, -56.0)
METRO_PIT = (16.2, -55.4, 18.8, -48.0)
GROUND_HOLES = [METRO_PIT]      # huecos en el plano oscuro bajo el suelo del horneado (bake.add_ground_occluder)


def lots():
    L = []
    S, Sd, P, N, B = 'street', 'side', 'party', 'none', 'blank'

    # ---------------- west boundary row (facades face east onto Calle del Sol)
    wr = [(-56, -46, 4), (-46, -35, 4), (-35, -26, 3), (-26, -14, 4), (-14, -5, 3), (-5, 6, 4), (6, 15, 3),
          (15, 27, 4), (27, 36, 3), (36, 46, 4), (46, 58, 3), (58, 70, 3)]
    for i, (z0, z1, fl) in enumerate(wr):
        L.append(Lot(f'WR{i + 1}', (-56.0, z0, -44.0, z1), fl, {'E': S, 'N': P, 'S': P, 'W': N},
                     style={'shops': 0.8 if -46 <= z0 < 46 else 0.3}))
    # ---------------- east boundary row (facades face west onto the avenue)
    er = [(-56, -45, 4), (-45, -34, 5), (-34, -24, 4), (-24, -12, 4), (-12, -2, 3), (-2, 10, 5), (10, 20, 4),
          (20, 32, 4), (32, 44, 3), (44, 56, 4), (56, 70, 3)]
    for i, (z0, z1, fl) in enumerate(er):
        L.append(Lot(f'ER{i + 1}', (42.0, z0, 54.0, z1), fl, {'W': S, 'N': P, 'S': P, 'E': N},
                     style={'shops': 0.6}))
    # ---------------- north row (facades face south onto the market square)
    L.append(Lot('NB2', (-44.0, -70.0, -36.0, -56.0), 4, {'S': S, 'W': P, 'E': P, 'N': N}))
    L.append(Lot('NB3', (-36.0, -70.0, -28.0, -56.0), 5, {'S': S, 'W': P, 'E': B, 'N': N}))
    L.append(Lot('NB4', (8.0, -70.0, 18.0, -56.0), 4, {'S': S, 'W': B, 'E': P, 'N': N}))
    L.append(Lot('NB5', (18.0, -70.0, 30.0, -56.0), 5, {'S': S, 'W': P, 'E': P, 'N': N}))
    L.append(Lot('NB6', (30.0, -70.0, 42.0, -56.0), 4, {'S': S, 'W': P, 'E': P, 'N': N}))
    # ---------------- south row (facades face north onto the parking)
    L.append(Lot('SB1', (-44.0, 68.0, -30.0, 80.0), 3, {'N': S, 'W': P, 'E': P, 'S': N}, style={'shops': 0.3}))
    L.append(Lot('SB2', (-30.0, 68.0, -17.0, 80.0), 4, {'N': S, 'W': P, 'E': P, 'S': N}, style={'shops': 0.4}))
    L.append(Lot('SB3', (-17.0, 68.0, -4.0, 80.0), 3, {'N': S, 'W': P, 'E': P, 'S': N}, style={'shops': 0.3}))
    L.append(Lot('SB4', (-4.0, 68.0, 14.0, 80.0), 4, {'N': S, 'W': P, 'E': B, 'S': N}, style={'shops': 0.2}))

    # ---------------- block W1 (patio block)
    L.append(Lot('W1a', (-37.0, -44.0, -31.0, -33.0), 4, {'N': S, 'W': S, 'S': P, 'E': P}))
    L.append(Lot('W1b', (-31.0, -44.0, -18.0, -33.0), 4, {'N': S, 'S': Sd, 'W': P, 'E': P},
                 ground={'S': 'none'}))
    L.append(Lot('W1b2', (-18.0, -44.0, -12.0, -33.0), 4, {'N': S, 'E': S, 'S': P, 'W': P}))
    L.append(Lot('W1c', (-37.0, -33.0, -31.0, -22.0), 3, {'W': S, 'E': Sd, 'N': P, 'S': P},
                 ground={'W': [dict(type='opening', u0=4.0, u1=7.0, h=3.0)],
                         'E': [dict(type='opening', u0=4.0, u1=7.0, h=3.0)]},
                 enter=True, extra={'passage': ('x', -37.0, -31.0, -29.0, -26.0)}))
    L.append(Lot('W1e', (-18.0, -33.0, -12.0, -22.0), 3, {'E': S, 'W': Sd, 'N': P, 'S': P},
                 ground={'E': [dict(type='opening', u0=4.0, u1=7.0, h=3.0)],
                         'W': [dict(type='opening', u0=4.0, u1=7.0, h=3.0)]},
                 enter=True, extra={'passage': ('x', -18.0, -12.0, -29.0, -26.0)}))
    # south wing of the patio block: 2 floors, accessible roof terrace (rooftop 2)
    L.append(Lot('W1d', (-37.0, -22.0, -12.0, -15.0), 2, {'W': S, 'E': S,
                 'N': [(P, -37.0, -31.0), ('blank+rail', -31.0, -18.0), (P, -18.0, -12.0)],
                 'S': [(P, -37.0, -18.0), (S, -18.0, -12.0)]},
                 roof='flat', style={'color': 'blanco', 'parapet': 1.05},
                 extra={'no_clutter': True, 'roof_access': True, 'rail_gaps': [(-31.0, -22.3, -29.7, -21.7)]}))

    # ---------------- block WP (west side of the plaza, the bar)
    L.append(Lot('WPa', (-37.0, -15.0, -18.0, -4.0), 3, {'W': S, 'E': S, 'N': P, 'S': P}))
    L.append(Lot('WPb', (-37.0, -4.0, -18.0, 8.0), 2, {'W': S, 'E': S, 'N': P, 'S': P},
                 ground={'E': [dict(type='bar', u0=1.2, u1=4.1, h=3.2), dict(type='bar', u0=4.55, u1=7.45, h=3.2),
                               dict(type='bar', u0=7.9, u1=10.8, h=3.2)],
                         'W': [dict(type='door', u0=5.0, u1=6.4, open=True), dict(type='window', u0=1.5, u1=2.7),
                               dict(type='window', u0=8.6, u1=9.8)]},
                 enter=True, style={'color': 'blanco', 'trim': 'piedra', 'balcony_p': 0.8}, extra={'wall_t': 0.4}))
    L.append(Lot('WPc', (-37.0, 8.0, -18.0, 15.0), 4, {'W': S, 'E': S, 'N': P, 'S': P}))

    # ---------------- block W2 (with the alley)
    L.append(Lot('W2a', (-37.0, 15.0, -24.0, 26.0), 4, {'W': S, 'S': Sd, 'N': P, 'E': P}))
    L.append(Lot('W2b', (-24.0, 15.0, -11.0, 26.0), 3, {'N': [(P, -24.0, -18.0), (S, -18.0, -11.0)], 'S': Sd, 'W': P, 'E': P}))
    L.append(Lot('W2c', (-11.0, 15.0, 2.0, 26.0), 3, {'N': S, 'E': S, 'S': Sd, 'W': P}))
    L.append(Lot('W2d', (-37.0, 29.5, -22.0, 44.0), 3, {'W': S, 'N': Sd, 'S': S, 'E': P}))
    L.append(Lot('W2e', (-22.0, 29.5, -9.0, 44.0), 4, {'N': Sd, 'S': S, 'W': P, 'E': P}))
    L.append(Lot('W2f', (-9.0, 29.5, 2.0, 44.0), 3, {'N': Sd, 'E': S, 'S': S, 'W': P}))

    # ---------------- block E1 (north-east, closed courtyard)
    L.append(Lot('E1a', (-2.0, -44.0, 10.0, -33.0), 4, {'N': S, 'W': S, 'S': N, 'E': P}))
    L.append(Lot('E1b', (10.0, -44.0, 28.0, -33.0), 5, {'N': S, 'E': S, 'S': N, 'W': P}))
    L.append(Lot('E1c', (-2.0, -33.0, 6.0, -15.0), 4, {'W': S, 'S': S, 'E': N, 'N': P}))
    L.append(Lot('E1e', (6.0, -24.0, 18.0, -15.0), 3, {'S': [(S, 6.0, 14.0), (P, 14.0, 18.0)], 'N': N, 'W': P, 'E': P}))
    L.append(Lot('E1d', (18.0, -33.0, 28.0, -15.0), 4, {'E': S, 'W': N, 'N': P, 'S': P}))
    L.append(Lot('E1f', (6.0, -33.0, 18.0, -24.0), 1, {'N': N, 'S': N, 'W': N, 'E': N}, roof='flat',
                 extra={'no_clutter': False}))

    # ---------------- block E2 (east side of the plaza)
    L.append(Lot('E2b', (14.0, -15.0, 28.0, -6.0), 4, {'W': S, 'E': S, 'N': P, 'S': P},
                 ground={'W': [dict(type='arch', u0=2.5, u1=6.5, h=3.8)], 'E': [dict(type='arch', u0=2.5, u1=6.5, h=3.8)]},
                 enter=True, extra={'passage': ('x', 14.0, 28.0, -12.5, -8.5), 'vault': True}))
    L.append(Lot('E2c', (14.0, -6.0, 28.0, 2.0), 3, {'W': S, 'E': S, 'N': P, 'S': P}))
    L.append(Lot('E2d', (14.0, 2.0, 28.0, 15.0), 2, {'W': S, 'E': S, 'N': P, 'S': P}, roof='flat',
                 ground={'W': [dict(type='door', u0=7.4, u1=8.8, open=True), dict(type='window', u0=2.0, u1=3.2),
                               dict(type='window', u0=10.0, u1=11.2)],
                         'E': [dict(type='door', u0=4.2, u1=5.6, open=True), dict(type='shop', u0=7.5, u1=10.5, sign=16, shutter=1.0, awning=False, interior=False)]},
                 # huecos fijos: la casa está amueblada por dentro (la cocina da a la ventana del este) y el azar cambia con los vecinos
                 uppers={'W': dict(huecos='bbb'), 'E': dict(huecos='bbv')},
                 enter=True, style={'color': 'amarillo', 'parapet': 1.1, 'balcony_p': 0.6},
                 # abiertas: (lado, piso, hueco) sin cristal ni persiana: el puesto del tirador a la plaza y un balcón a la avenida
                 extra={'no_clutter': True, 'roof_access': True, 'wall_t': 0.4, 'abiertas': {('W', 1, 1), ('E', 1, 1)},
                        'roof_holes': [(17.7, 11.3, 23.5, 12.9)]}))

    # ---------------- block E3 (south-east)
    L.append(Lot('E3a', (12.0, 15.0, 28.0, 26.0), 4, {'W': S, 'E': S, 'N': [(S, 12.0, 14.0), (P, 14.0, 28.0)], 'S': P}))
    L.append(Lot('E3b', (12.0, 26.0, 28.0, 35.0), 3, {'W': S, 'E': S, 'N': P, 'S': P}))
    L.append(Lot('E3c', (12.0, 35.0, 28.0, 44.0), 4, {'W': S, 'E': S, 'S': S, 'N': P}))
    # ---------------- building under renovation (construction site) + skyline backdrop (outside the play area)
    L.append(Lot('CB', (14.0, 60.0, 42.0, 72.0), 4, {'N': S, 'W': [(S, 60.0, 68.0), (P, 68.0, 72.0)], 'E': P, 'S': N},
                 style={'color': 'crema', 'plaster': 'plaster_old', 'shops': 0.0, 'balcony_p': 0.5},
                 ground={'N': 'auto'}))
    L.append(Lot('BK1', (-28.0, -90.0, -10.0, -70.0), 6, {'S': S, 'E': P, 'W': B, 'N': N}, style={'shops': 0.0}))
    L.append(Lot('BK2', (-10.0, -90.0, 8.0, -70.0), 5, {'S': S, 'W': P, 'E': B, 'N': N}, style={'shops': 0.0}))
    L.append(Lot('BK3', (-60.0, -90.0, -44.0, -70.0), 6, {'S': S, 'E': B, 'W': N, 'N': N}, style={'shops': 0.0}))
    L.append(Lot('BK4', (54.0, -30.0, 66.0, 20.0), 6, {'W': S, 'N': B, 'S': B, 'E': N}, style={'shops': 0.0}))
    L.append(Lot('BK5', (-70.0, -20.0, -56.0, 30.0), 6, {'E': S, 'N': B, 'S': B, 'W': N}, style={'shops': 0.0}))
    return L


def ground_zones():
    Z = []
    # base: cobbles everywhere (prio 0)
    Z.append(dict(rect=(-60.0, -76.0, 60.0, 84.0), mat='cobble', prio=0, tint=(1.0, 0.97, 0.92)))
    # --- west street: flush sidewalk bands + central gutter
    x0, z0, x1, z1 = WEST_ST
    Z.append(dict(rect=(x0, z0, x0 + 1.3, z1), mat='sidewalk', prio=10))
    Z.append(dict(rect=(x1 - 1.3, z0 + 12.0, x1, z1), mat='sidewalk', prio=10))
    Z.append(dict(rect=(-40.65, z0, -40.35, z1), mat='curb', prio=11))
    # --- alley: plain cobble + gutter
    Z.append(dict(rect=(ALLEY[0], 27.6, ALLEY[2], 27.9), mat='curb', prio=11))
    # --- north / south streets: paving + side bands
    for (a, b, c, d) in (NORTH_ST, SOUTH_ST):
        Z.append(dict(rect=(a, b, c, d), mat='paving', prio=5, tint=(1.05, 1.0, 0.95)))
        Z.append(dict(rect=(a, b, a + 1.4, d), mat='sidewalk', prio=10))
        Z.append(dict(rect=(c - 1.4, b, c, d), mat='sidewalk', prio=10))
        Z.append(dict(rect=((a + c) / 2 - 0.15, b, (a + c) / 2 + 0.15, d), mat='curb', prio=11))
    # --- plaza: paving with granite bands (6 m grid)
    a, b, c, d = PLAZA
    Z.append(dict(rect=PLAZA, mat='paving', prio=5, tint=(1.06, 1.0, 0.9)))
    x = a + 4.0
    while x < c - 1:
        Z.append(dict(rect=(x - 0.18, b, x + 0.18, d), mat='curb', prio=12))
        x += 6.0
    z = b + 3.0
    while z < d - 1:
        Z.append(dict(rect=(a, z - 0.18, c, z + 0.18), mat='curb', prio=12))
        z += 6.0
    # --- market square
    a, b, c, d = SQUARE
    Z.append(dict(rect=(a, b, c - 14.0, d), mat='paving', prio=5, tint=(1.0, 0.98, 0.95)))
    x = a + 6.0
    while x < c - 14.0:
        Z.append(dict(rect=(x - 0.15, b, x + 0.15, d), mat='curb', prio=12))
        x += 8.0
    # --- patio: hydraulic tiles
    Z.append(dict(rect=PATIO, mat='tile_checker', prio=20))
    # --- avenue: road + raised sidewalks + curbs
    a, b, c, d = AVENUE
    Z.append(dict(rect=(a, b, c, d), mat='asphalt', prio=5))
    Z.append(dict(rect=(a, -44.0, a + 3.0, 44.0), mat='sidewalk', y=0.15, prio=10))
    Z.append(dict(rect=(c - 3.0, b, c, 44.0), mat='sidewalk', y=0.15, prio=10))
    Z.append(dict(rect=(a + 2.75, -44.0, a + 3.0, 44.0), mat='curb', y=0.15, prio=11))
    Z.append(dict(rect=(c - 3.0, b, c - 2.75, 44.0), mat='curb', y=0.15, prio=11))
    # avenue north end joins the square (square paving continues across)
    Z.append(dict(rect=(a, b, c - 3.0, -44.0), mat='paving', prio=6, tint=(1.0, 0.98, 0.95)))
    # --- south area: sidewalk strip along the block fronts, parking, yard
    a, b, c, d = SOUTH_AREA
    Z.append(dict(rect=(a, 44.0, c, 46.5), mat='sidewalk', y=0.15, prio=10))
    Z.append(dict(rect=(a, 46.25, c, 46.5), mat='curb', y=0.15, prio=11))
    Z.append(dict(rect=PARKING, mat='asphalt', prio=6, tint=(1.1, 1.08, 1.05)))
    Z.append(dict(rect=YARD, mat='gravel', prio=6))
    Z.append(dict(rect=(2.0, 58.0, 14.0, 68.0), mat='dirt', prio=7))
    # interiors (enterable buildings), market hall floor, metro stair pit (hole)
    Z.append(dict(rect=(-36.6, -3.6, -18.4, 7.6), mat='tile_checker', prio=30, tint=(1.0, 0.95, 0.9)))
    Z.append(dict(rect=(-37.0, -29.0, -31.0, -26.0), mat='paving', prio=30, tint=(0.95, 0.9, 0.85)))   # zaguan W1c
    Z.append(dict(rect=(-18.0, -29.0, -12.0, -26.0), mat='paving', prio=30, tint=(0.95, 0.9, 0.85)))   # zaguan W1e
    Z.append(dict(rect=(14.4, 2.4, 27.6, 14.6), mat='tile_floor', prio=30))
    Z.append(dict(rect=MARKET, mat='concrete_floor', prio=25, tint=(1.6, 1.5, 1.4)))
    Z.append(dict(rect=METRO_PIT, mat=None, prio=100))
    return Z


def ground_bounds():
    return (-60.0, -76.0, 60.0, 84.0)


def spawns():
    """Team spawns (A south / B north) and FFA spawns. yaw: 0 looks north (-Z), pi looks south."""
    import math
    A = [(-38.5, 62.0), (-32.0, 64.5), (-25.5, 61.0), (-19.0, 64.0), (-12.5, 60.5), (-6.0, 64.0),
         (-36.0, 53.5), (-27.0, 52.0), (-15.5, 53.0), (-4.5, 52.5), (6.0, 53.5), (12.0, 51.5)]
    B = [(-22.0, -63.0), (-14.0, -65.0), (-6.0, -63.0), (2.0, -65.5), (-25.0, -59.0), (-2.0, -58.5),
         (-36.0, -50.5), (-28.0, -52.5), (13.0, -52.0), (24.0, -50.0), (33.0, -52.0), (10.0, -48.5)]
    F = [(-40.5, -30.0, 0.0), (-40.5, 20.0, math.pi), (-24.0, -27.5, math.pi / 2), (-7.0, -38.0, math.pi),
         (-12.0, 27.8, -math.pi / 2), (7.0, 38.0, 0.0), (35.0, -30.0, math.pi), (36.3, 27.5, 0.0),
         (-14.0, -10.0, math.pi * 0.75), (10.0, 11.0, -math.pi * 0.25), (21.0, -10.5, -math.pi / 2),
         (-27.0, 2.0, math.pi / 2), (21.0, 10.1, math.pi / 2), (-30.0, -47.0, math.pi / 2), (18.0, 55.5, 0.0),
         (-17.5, -48.0, math.pi)]
    out = dict(A=[dict(p=[x, 0.0, z], yaw=0.0) for (x, z) in A],
               B=[dict(p=[x, 0.0, z], yaw=math.pi) for (x, z) in B],
               FFA=[dict(p=[x, 0.0, z], yaw=y) for (x, z, y) in F])
    return out


MENU_CAMERAS = [
    # from, to, target (game coords)
    dict(frm=[-5.0, 2.4, 6.5], to=[1.0, 2.7, 5.5], target=[8.0, 3.0, -10.0]),
    dict(frm=[-40.5, 1.8, 30.0], to=[-40.5, 1.9, 18.0], target=[-40.0, 4.0, -20.0]),
    dict(frm=[35.0, 2.6, 36.0], to=[35.2, 2.8, 28.0], target=[33.5, 4.0, -20.0]),
    dict(frm=[-24.0, 1.7, -25.0], to=[-21.0, 2.0, -29.0], target=[-28.0, 6.0, -24.0]),
]
