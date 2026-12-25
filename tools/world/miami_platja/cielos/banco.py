"""Banco de pruebas de la luz: 44 × 44 m de cajas con farolas, locales, guirnalda y coches, para afinar las dos luces sin esperar a la geometría.

    bash gpu.sh blender -P tools/world/miami_platja/cielos/hornea.py -- --map mp_corte_noche --banco [--bake fast]
"""
import math
import os
import sys

from lvl.geo import Builder
from lvl import level as _CDS

NOCHE = 'noche' in (sys.argv[sys.argv.index('--map') + 1] if '--map' in sys.argv[:-1] else 'noche')
SIN_LUCES = os.environ.get('BANCO_SIN_LUCES') == '1'          # para comparar bake.py con y sin la opción
SURFACE = {'asphalt': 'asphalt', 'sidewalk': 'concrete'}
BLANCO, CREMA, GRIS = (1, 1, 1, 1), (.92, .84, .72, 1), (.7, .7, .7, 1)


class LY:
    NAME, PLAY, MINIMAP_BOUNDS, GROUND_HOLES = 'Banco de luz', dict(x0=-22, z0=-22, x1=22, z1=22), (-24, -24, 24, 24), []
    MENU_CAMERAS = [dict(frm=[14, 2, 16], to=[8, 2, 14], target=[-6, 3, -10])]

    @staticmethod
    def spawns():
        s = lambda x, z, y: dict(p=[x, 0, z], yaw=y)         # noqa: E731
        return dict(A=[s(x, -4, math.pi) for x in (-16, -8, 0, 8)], B=[s(x, 18, 0) for x in (-16, -8, 0, 8)], FFA=[s(x, z, 0) for x in (-16, 0, 12) for z in (-4, 8, 18)])

    @staticmethod
    def ground_zones():
        return []


class Ctx:
    add_prop = _CDS.Ctx.add_prop

    def __init__(self, kit):
        self.kit, self.props, self.cover, self.lights, self.rooms, self.markers = kit, [], [], [], [], []
        self.audio = dict(emitters=[], indoor=[])

    def prop(self, pid, x, z, yaw=0.0, y=0.0):
        if pid in self.kit:
            self.props.append(dict(kind='kit', id=pid, pos=[x, y, z], yaw=yaw, scale=1.0))
        else:
            print(f'[banco] no hay «{pid}» en el kit')


def build(only=None):
    B = Builder()
    B.kit = _CDS.load_kit(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..'] * 4)))
    ctx = Ctx(B.kit)
    caja = lambda m, a, b, c=BLANCO, modo='lm', col=True, **k: (B.box(m, a, b, c, modo, **k), col and B.collider_box(a, b))      # noqa: E731
    # suelo: calzada, acera a 15 cm y calzada otra vez al otro lado
    for x in range(-40, 40, 8):
        for z in range(-8, 40, 8):
            B.poly('asphalt', [(x, 0, z + 8), (x + 8, 0, z + 8), (x + 8, 0, z), (x, 0, z)])
        caja('sidewalk', (x, -.3, -24), (x + 8, .15, -8), faces='all')
    B.collider_box((-40, -.5, -24), (40, 0, 40))
    # edificio con soportal: fachada en z = −12, locales en z = −15,5
    caja('plaster', (-21, 4.2, -24), (15, 15, -12), CREMA)
    for i in range(6):
        x = -21 + i * 7.08
        caja('stone', (x, .15, -12.6), (x + .6, 4.2, -12), CREMA)
    caja('plaster', (-21, .15, -24), (15, 4.2, -15.7), CREMA)
    E = __import__('fotometria')
    luz = NOCHE and not SIN_LUCES
    q = lambda m, x0, x1, y0, y1, z, c, modo='vc': B.quad_uv(m, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 0), (1, 0), (1, 1), (0, 1)], c, modo)   # noqa: E731
    locales = [(-20, 'farmacia', 5500, (.05, .9, .3)), (-13, 'bar', 2700, (1, .35, .08)), (-6, 'bazar', 6000, (1, .72, .05)), (1, None, 0, None), (8, 'óptica', 4000, (.1, .4, 1))]
    a = 1.0 if NOCHE else 0.0
    for x, n, K, c in locales:
        if n is None:                                             # local cerrado: persiana
            q('shutter_metal', x, x + 5.4, .2, 3.2, -15.66, GRIS, 'lm')
            continue
        lum = .30 if NOCHE else .02
        tono = [v * lum for v in E.color(K)]
        q('emit', x, x + 5.4, .6, 3.0, -15.66, (*[min(1, v * .25) for v in tono], a))
        q('emit', x + .2, x + 5.2, 3.35, 3.95, -11.9, (*[v * .30 for v in c], a))
        for u in (0, 1.8, 3.6, 5.4):
            caja('metal_paint', (x + u - .04, .2, -15.7), (x + u + .04, 3.1, -15.58), (.2, .2, .22, 1), 'vc', False)
        caja('metal_paint', (x + .1, 3.3, -12.0), (x + 5.3, 4.0, -11.92), (.12, .12, .13, 1), 'vc', False)
        if luz:
            E.escaparate(ctx, (x + 2.7, 1.8, -15.66), (0, 0, 1), 5.4, 2.4, K, 190 if n != 'bar' else 80)
            E.rotulo(ctx, (x + 2.7, 3.65, -11.9), (0, 0, 1), 5.0, .6, c)
    if luz:
        E.cruz(ctx, (-20.4, 3.6, -11.3), (1, 0, 0))
    B.box('emit', (-20.45, 3.2, -11.7), (-20.35, 4.0, -10.9), (.01, .30, .07, a), 'vc')
    for k in range(5):                                            # ventanas de vivienda, tres con luz
        for h in (6, 9, 12):
            x, on = -18 + k * 7.0, (k * 3 + h) % 4 == 0
            q('emit' if on else 'glass', x, x + 1.3, h, h + 1.5, -11.97, (*[v * .02 for v in E.color(2900)], a) if on else (.05, .06, .07, 1))
            caja('metal_paint', (x - .06, h - .06, -11.99), (x + 1.36, h, -11.9), (.8, .8, .8, 1), 'vc', False)
            if on and luz:
                E.ventana(ctx, (x + .65, h + .75, -11.97), (0, 0, 1), 1.3, 1.5)
    # farolas: poste, brazo y lámpara
    def farola(tipo, x, z, alto, rumbo, corto=None):
        B.tube('metal_paint', [(x, 0, z), (x, alto, z)], .07, 8, (.45, .52, .58, 1))
        px, pz = x + rumbo[0] * 1.5, z + rumbo[1] * 1.5
        if tipo == 'disco':
            px, pz = x, z
            B.cylinder('metal_paint', (x, alto, z), .35, .10, 20, (.45, .52, .58, 1), 'vc', (True, True))
        else:
            B.tube('metal_paint', [(x, alto - .5, z), (px, alto + .12, pz)], .04, 6, (.45, .52, .58, 1))
            B.obox('metal_paint', (px, alto + .12, pz), (.3, .12, .6), 0, (.45, .52, .58, 1), 'vc')
        B.cylinder('emit', (px, alto - .04, pz), .16, .04, 12, (*[min(1, v * .35) for v in E.color(E.FAROLAS[tipo][1])], a), 'vc', (True, False))
        if luz:
            E.farola(ctx, tipo, (px, alto - .10, pz), rumbo)
        if corto:
            cx, cz, y = x - rumbo[0] * .9, z - rumbo[1] * .9, alto * .62
            B.tube('metal_paint', [(x, y, z), (cx, y + .2, cz)], .03, 6, (.45, .52, .58, 1))
            B.cylinder('emit', (cx, y + .08, cz), .12, .04, 12, (*[min(1, v * .35) for v in E.color(E.FAROLAS[corto][1])], a), 'vc', (True, False))
            if luz:
                E.farola(ctx, corto, (cx, y + .02, cz), (-rumbo[0], -rumbo[1]))
        B.collider_box((x - .1, 0, z - .1), (x + .1, alto, z + .1))
    farola('sodio', -9, -6.5, 8.5, (0, 1), 'sodio_corta')
    farola('led', 13, -6.5, 8.5, (0, 1), 'led_corta')
    farola('sodio', 4, 20, 8.5, (0, -1))
    farola('disco', 2, -9.2, 4.0, (0, 1))
    # guirnalda entre la farola de disco y un poste
    B.tube('metal_paint', [(16, 0, 6), (16, 4.4, 6)], .05, 6, GRIS)
    pts = []
    for k in range(31):
        t = k / 30
        pts.append((2 + 14 * t, 4.0 + .4 * t - 1.1 * 4 * t * (1 - t) * .6, -9.2 + 15.2 * t))
    B.tube('plastic', pts, .008, 4, (.05, .05, .05, 1))
    for k, p in enumerate(pts[1:-1:1]):
        q0 = (p[0], p[1] - .09, p[2])
        B.cylinder('emit', (q0[0], q0[1] - .03, q0[2]), .026, .055, 6, (*[min(1, v * .4) for v in E.color(2200)], a), 'vc', (True, True))
        if luz:
            E.bombilla(ctx, q0)
    # obstáculos: murete, cajas y dos coches; muros lisos para ver el color de la luz
    caja('concrete', (-4, 0, 6), (2, 1.0, 6.4))
    caja('concrete', (6, 0, 10), (7.6, 1.6, 11.6))
    caja('brick', (-18, 0, 4), (-17.7, 3, 14))
    caja('plaster', (-21, 0, 22), (21, 7, 26), CREMA)
    for pid, x, z, y in (('car_sedan_01', -14, 1, 1.57), ('van_delivery_01', 8, 2, 1.45), ('plaza_tree_01', 12, 14, 0), ('orange_tree_01', -6, 13, 0)):
        ctx.prop(pid, x, z, y)
    if os.environ.get('BANCO_VIVAS') == '1':                      # luces de las de siempre (rebote horneado, directa en tiempo real)
        ctx.lights += [dict(p=[-10, 3, -14], color=[1, .7, .4], intensity=6.0, distance=9), dict(p=[4, 3, -14], color=[.8, .9, 1], intensity=9.0, distance=9, rebote=True)]
    B.probes = [(0, 1.7, 4), (-8, 1.7, -13.5)]
    print(f'[banco] {"noche" if NOCHE else "día"}: {B.tri_count} triángulos, {len(ctx.lights)} luces horneadas')
    return B, ctx, []
