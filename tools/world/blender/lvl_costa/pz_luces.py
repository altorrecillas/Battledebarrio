"""El encendido de la plaza (equipo F): va detrás de todo lo que lleva lámpara y remata la noche de San Juan.

  1. Las farolas de `pz_juego` y `juego` se quedan donde están, con su lámpara de verdad: las de las calles, cálidas y con más flujo, para que
     hagan charco sobre el violeta del cielo; las del aparcamiento del súper y la vía, blancas.
  2. BRAZOS_POSTE: luminaria con brazo en los postes de hormigón del tendido, donde faltaba luz. No añade choques.
  3. APLIQUES: luces de pared en patios, jardines, traseras y solar. Los sitios salen de buscar, con rayos sobre la malla del mapa, paredes lisas a
     la vista del suelo pisable más oscuro (nada que choque; ninguno tapa una ventana).
  4. La hoguera, que es el centro del mapa, con más foco.
Todo va horneado: en el juego solo quedan los halos.
"""
import math
from types import SimpleNamespace

from lvl.geo import Frame

from . import carpinteria as K

HIERRO = (.16, .165, .17, .5)
# caja (x0, z0, x1, z1) → (kelvin, por cuánto se multiplica el flujo); manda la primera
ZONAS = [
    ((-100, -72, -62, 30), 4000, 1.25),                  # explanada y muelle del súper: led blanco
    ((-64, 116, 93, 150), 3600, 1.35),                   # la vía
    ((-100, -150, 100, 150), 2900, 1.75),                # todo lo demás, cálido
]
DISCO = (2700, 1.6)                                      # las peatonales de los jardines y patios
# postes del tendido con luminaria: (x, z, hacia dónde sale el brazo, tipo)
BRAZOS_POSTE = [
    (-4.6, -31.6, (-1.0, .15), 'led'), (-15.8, -34.0, (.9, -.5), 'led'), (27.4, 81.6, (-1.0, 0.0), 'led'), (27.9, 28.6, (-1.0, 0.0), 'led'), (27.6, 106.6, (-1.0, 0.0), 'led'), (-72.0, 13.4, (-.3, 1.0), 'led'),
]
# apliques: (x, y, z, normal x, normal z, baja: en una tapia)
APLIQUES = [
    (-42.36, 23.48, 66.86, 1.000, -0.000, 0), (43.17, 20.65, 107.16, 0.055, -0.999, 1), (58.75, 20.58, 111.22, -1.000, 0.004, 1), (42.23, 21.90, 78.94, 0.011, 1.000, 0),
    (-5.21, 22.50, 69.73, 0.018, -1.000, 0), (-11.37, 22.29, 82.36, -1.000, 0.004, 0), (56.42, 21.95, 91.23, 1.000, -0.004, 0), (-48.57, 22.06, 89.92, 0.134, -0.991, 0),
    (-22.42, 24.48, -10.39, 0.647, 0.763, 1), (89.52, 20.35, 113.80, -0.999, -0.045, 1), (-5.20, 21.29, 93.25, -0.998, -0.061, 1), (-56.41, 25.37, -128.91, 0.979, 0.203, 1),
    (-38.15, 21.07, 103.20, 0.997, 0.075, 1), (56.68, 23.22, 9.64, 0.005, 1.000, 1), (58.58, 22.76, 58.29, 1.000, 0.030, 0), (58.33, 21.80, 65.92, -1.000, -0.002, 1),
    (-32.09, 22.94, 2.15, 0.768, -0.641, 0), (-45.23, 23.49, 54.27, 1.000, 0.032, 0), (90.21, 21.34, 74.73, -1.000, -0.022, 1), (-17.99, 22.28, 72.43, -1.000, 0.032, 0),
    (80.47, 23.15, 7.39, 1.000, 0.020, 1), (74.19, 20.52, 113.70, 1.000, 0.008, 1), (-46.45, 25.84, -110.72, -0.957, -0.292, 0), (-42.58, 22.61, 25.26, -1.000, -0.010, 1),
    (58.69, 21.35, 99.40, 1.000, -0.004, 0), (66.97, 21.41, 84.29, -0.003, -1.000, 1), (-20.06, 20.87, 109.95, -0.998, -0.061, 1), (-11.75, 23.69, -4.76, -0.920, -0.391, 1),
    (-14.62, 26.62, -129.17, -0.553, -0.833, 0), (-29.40, 23.15, 66.94, 0.999, 0.041, 0), (-11.08, 21.38, 111.06, 0.996, 0.085, 0), (90.38, 20.78, 94.84, -0.999, -0.045, 1),
    (-47.73, 23.04, 72.82, -1.000, 0.003, 0), (-2.77, 22.80, 58.40, -0.018, 1.000, 1), (44.73, 22.34, 65.12, 1.000, -0.019, 0), (3.86, 22.04, 73.68, 0.999, -0.037, 0),
    (36.68, 21.42, 98.97, -0.000, -1.000, 0), (-35.27, 22.10, 80.55, 0.069, -0.998, 1), (-42.54, 25.79, -130.92, 0.956, 0.293, 1), (-31.88, 22.99, 17.42, -0.021, -1.000, 1),
    (-59.59, 23.04, 22.45, -0.765, 0.644, 1), (63.36, 21.04, 118.22, -0.085, 0.996, 0), (-34.49, 23.49, 59.24, -0.999, -0.040, 0), (-45.97, 20.29, 115.01, -0.044, 0.999, 1),
    (-23.08, 21.72, 95.98, 0.996, 0.088, 0), (71.78, 24.56, -14.65, 0.247, -0.969, 0), (-47.77, 21.41, 99.31, -0.135, 0.991, 0), (73.28, 22.78, 20.32, 0.028, -1.000, 1),
    (71.68, 24.00, -6.82, 0.969, 0.247, 0), (-7.02, 22.55, 33.82, 0.025, -1.000, 1), (-37.25, 21.34, 88.78, -0.997, -0.075, 1), (9.40, 22.67, 13.24, -1.000, 0.009, 1),
    (4.02, 21.21, 87.71, -0.020, 1.000, 1), (-43.14, 26.21, -118.13, 0.299, -0.954, 0), (81.80, 23.44, -2.52, 0.972, 0.234, 1), (77.92, 22.47, 58.33, -1.000, -0.002, 0),
    (35.03, 21.24, 107.65, 0.055, -0.999, 0), (74.48, 21.86, 88.13, 1.000, 0.010, 0), (-23.49, 21.82, 86.33, -0.999, -0.038, 0), (70.31, 22.35, 47.45, -0.004, 1.000, 1),
]


def _farolas(ctx, F):
    """Cambia flujo y color de las farolas ya puestas y de sus halos."""
    halos = {tuple(m['p']): m for m in ctx.markers if m.get('t') == 'halo'}
    n = 0
    for L in ctx.lights:
        t = str(L.get('n', ''))
        if not t.startswith('farola_') or t.endswith('_corta'):
            continue
        x, z = L['p'][0], L['p'][2]
        k, f = DISCO if t == 'farola_disco' else next(((k, f) for (x0, z0, x1, z1), k, f in ZONAS if x0 <= x <= x1 and z0 <= z <= z1), (0, 0))
        if not k:
            continue                                     # fuera del mapa: el paseo del mar y lo lejano, como estaban
        L['color'], L['intensity'] = F.color(k), round(L['intensity'] * f, 4)
        h = halos.get(tuple(L['p']))
        if h:
            h['c'], h['i'] = [round(v, 3) for v in F.color(k)], round(h['i'] * min(f, 1.4), 3)
        n += 1
    return n


def _hoguera(ctx):
    n = 0
    for L in ctx.lights:
        if L.get('n') == 'foco' and math.hypot(L['p'][0] - 18.7, L['p'][2] - 39.2) < 7.5:
            L['intensity'] = round(L['intensity'] * 1.8, 4)
            n += 1
    return n


def _brazo(B, ctx, F, x, z, d, tipo):
    m = math.hypot(*d)
    w = (d[0] / m, 0.0, d[1] / m)
    fr = Frame((x, float(ctx.suelo(x, z)), z), (w[2], 0.0, -w[0]), (0.0, 1.0, 0.0), w)
    v, c = 6.6, HIERRO
    B.box_frame('flat', fr, -.07, .07, v - .42, v - .02, .09, .15, c, 'vc', 'frltb')                          # abrazadera
    B.tube('flat', [fr.p(0, v - .30, .13), fr.p(0, v + .05, .60), fr.p(0, v + .18, 1.45)], .028, seg=6, color=c)
    B.box_frame('flat', fr, -.13, .13, v + .16, v + .26, 1.32, 1.94, K.liso('#8f9698', .5), 'vc', 'frlkt')
    B.box_frame('emit', fr, -.10, .10, v + .145, v + .16, 1.40, 1.88, (1.0, .86, .66, .9), 'nb', 'b')
    lm = F.farola(ctx, tipo, tuple(fr.p(0, v + .10, 1.66)), (w[0], w[2]), 1.0)
    return lm


def construir(B, ctx):
    if ctx.solo_desgaste or not ctx.noche:
        return
    import fotometria as F
    from . import pz_viste as V
    t0 = B.tri_count
    for x, z, d, tipo in BRAZOS_POSTE:
        _brazo(B, ctx, F, x, z, d, tipo)
    n, h = _farolas(ctx, F), _hoguera(ctx)
    O = SimpleNamespace(B=B, ctx=ctx)
    for x, y, z, nx, nz, baja in APLIQUES:
        fr = Frame((x, y, z), (nz, 0.0, -nx), (0.0, 1.0, 0.0), (nx, 0.0, nz))
        V.aplique(O, fr, 0.0, 0.0, 0.0, 1150.0 if baja else 1450.0, 2700, 'tortuga' if baja else 'farol', .55)
    print(f'[luces] {n} farolas encendidas, {len(BRAZOS_POSTE)} brazos en postes, {len(APLIQUES)} apliques, {h} focos de la hoguera; {B.tri_count - t0} triángulos')
