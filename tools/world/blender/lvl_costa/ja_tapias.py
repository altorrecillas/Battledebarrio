"""Tapias, muros y lindes del barrio de la plaza: todo lo que en el trazado es `parcela` o `muro`, a su altura exacta, porque decide las líneas de tiro.

  tramos()   de dónde salen: las lindes del trazado, cortadas por huecos, puertas, patios y fachadas, sin repetir la que comparten dos fincas
  FINCAS     acabado de cada finca, señalada con un punto suyo      LINDES   acabado de un tramo suelto (dos puntos)
  CIERRES    muros que no están en el Catastro y hacen falta para que los pasos no tengan fuga (pasillos de las puertas y arriates de los patios)

La coronación, remate incluido, queda a 2,25 m del suelo en las lindes y a 2,6 en los muros del trazado (error menor de 1 cm, salvo la cumbrera de
teja, que es la que llega a la medida). De 1,6 m para arriba no se anda por encima: cierre invisible que solo para al jugador.
"""
import json
import math
import os

import numpy as np

import matlib_mp_barrio_sur as SUR

from . import base as b
from . import carpinteria as K
from . import ja_calles  # noqa: F401  (al importarlo, ctx.suelo da la cota terminada de calles y aceras)
from . import ja_edif_comun as J
from . import pz_paleta as P
from .pz_edif_comun import gris

GROSOR, LINDE = .18, 2.25
LEJOS = 46.0                                                  # a más distancia del límite no se levanta nada
FUERA = ((-15, -3), (150, 0))                                 # fincas sin cierre: la propia plaza y la vía


# ------------------------------------------------------------------------------------------------ el trazado
def piezas():
    """Las piezas del trazado: del proyecto si ya están; mientras tanto, del borrador de los datos."""
    global _PIEZAS
    if _PIEZAS is None:
        d = os.path.join(os.environ.get('BDB_BORRADOR', ''), '..', 'datos')
        for f in (os.path.join(b.DERIVADOS, 'mp_jaen_trazado.json'), os.path.join(d, 't8_piezas.json'), os.path.join(d, 't7_piezas.json')):
            if os.path.exists(f):
                with open(f) as h:
                    j = json.load(h)
                if 'piezas' in j and 'limite' in j:
                    _PIEZAS = j
                    break
        else:
            raise FileNotFoundError('no encuentro el trazado del barrio (derived/mp_jaen_trazado.json o BDB_BORRADOR)')
    return _PIEZAS


_PIEZAS = None


def de(tipo):
    return [p for p in piezas()['piezas'] if p['tipo'] == tipo]


def _dentro(q, x, z):
    c = False
    for (x1, z1), (x2, z2) in zip(q, q[1:] + q[:1]):
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            c = not c
    return c


def _dist(a, e, x, z):
    dx, dz = e[0] - a[0], e[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz + 1e-12)))
    return math.hypot(x - a[0] - t * dx, z - a[1] - t * dz)


def _pegado(a, e, x, z, m=.45):
    """¿Va el punto pegado a un costado del segmento? Las puntas no cuentan: dos lindes seguidas se tocan y no se comen el extremo."""
    dx, dz = e[0] - a[0], e[1] - a[1]
    L2 = dx * dx + dz * dz
    t = ((x - a[0]) * dx + (z - a[1]) * dz) / L2
    return 0 <= t <= 1 and abs((x - a[0]) * dz - (z - a[1]) * dx) / math.sqrt(L2) < m


def _borde(q, x, z):
    return min(_dist(a, e, x, z) for a, e in zip(q, q[1:] + q[:1]))


def _caja(q, m=0.0):
    xs, zs = [p[0] for p in q], [p[1] for p in q]
    return min(xs) - m, min(zs) - m, max(xs) + m, max(zs) + m


class _Zonas:
    """Polígonos con su caja, para preguntar deprisa si un punto cae dentro (o a menos de m metros)."""

    def __init__(self, qs, m=0.0):
        self.m = m
        self.q = [([tuple(p[:2]) for p in q], _caja(q, m)) for q in qs]

    def __call__(self, x, z):
        return any(c[0] <= x <= c[2] and c[1] <= z <= c[3] and (_dentro(q, x, z) or self.m and _borde(q, x, z) < self.m) for q, c in self.q)


def lejos(x, z):
    """Metros hasta la zona jugable (0 dentro)."""
    q = [tuple(p[:2]) for p in piezas()['limite']]
    return 0.0 if _dentro(q, x, z) else _borde(q, x, z)


def tramos(paso=.05):
    """[(a, e, centro, d, finca)]: los trozos de linde que hay que levantar. d: metros hasta la zona jugable; finca: el contorno de la parcela."""
    global _TRAMOS
    if _TRAMOS is not None:
        return _TRAMOS
    abre = _Zonas([p['poli'] for p in de('hueco') + de('puerta')])
    patio = _Zonas([p['poli'] for p in de('patio')])
    casa = _Zonas([p['poli'] for p in de('edificio') + de('macizo') if p['alto'] >= LINDE], .30)
    hechos, out = [], []
    for p in de('parcela'):
        q = [tuple(map(float, v[:2])) for v in p['poli']]
        if b.area(q) < 0:
            q = q[::-1]
        if any(_dentro(q, *f) for f in FUERA):
            continue
        c = (sum(v[0] for v in q) / len(q), sum(v[1] for v in q) / len(q))
        for a, e in zip(q, q[1:] + q[:1]):
            L = math.dist(a, e)
            if L < .2 or min(lejos(a[0] + (e[0] - a[0]) * t, a[1] + (e[1] - a[1]) * t) for t in (0, .25, .5, .75, 1)) > LEJOS:
                continue
            d = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
            veci = [(g, h) for g, h in hechos if abs((h[0] - g[0]) * d[1] - (h[1] - g[1]) * d[0]) < .30 * math.dist(g, h) and min(_dist(a, e, *g), _dist(a, e, *h), _dist(g, h, *a), _dist(g, h, *e)) < .5]
            n = max(2, int(L / paso + .5))
            ok = []
            for i in range(n + 1):
                x, z = a[0] + d[0] * L * i / n, a[1] + d[1] * L * i / n
                ok.append(not (abre(x, z) or patio(x, z) or casa(x, z) or any(_pegado(g, h, x, z) for g, h in veci)))
            i = 0
            while i <= n:
                if not ok[i]:
                    i += 1
                    continue
                j = i
                while j < n and ok[j + 1]:
                    j += 1
                if (j - i) * L / n > .30:
                    p0, p1 = ((a[0] + d[0] * L * k / n, a[1] + d[1] * L * k / n) for k in (i, j))
                    m = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
                    out.append((p0, p1, c, min(lejos(*p0), lejos(*p1), lejos(*m)), q))
                i = j + 1
            hechos.append((a, e))
    _TRAMOS = out
    return out


_TRAMOS = None


# ------------------------------------------------------------------------------------------------ acabados
# e: estilo · c: color · zoc: zócalo de ja_edif_comun.ZOCALOS · rem: remate · pil: cada cuántos metros, pilastra (0, ninguna)
#   bloque    bloque de hormigón sin enlucir      enf    enfoscada y pintada, con zócalo        desc   la encalada vieja, desconchada hasta el ladrillo
#   reja      murete con reja negra y cañizo por detrás     canizo    murete de bloque y cañizo entre postes     celosia   murete y celosía de mortero
#   jardinera murete con tierra y seto recortado encima     marfil    la del centro de salud: murete claro y lamas blancas
FINCAS = {
    (-25, -62): dict(e='enf', c='#dca78a', mat='mp_raspado', zoc='tirolesa', rem='teja', pil=0), (-30, -41): dict(e='bloque', rem='liso'), (-20, -42): dict(e='enf', c='#ecdcc2', zoc='pintado', rem='losa', pil=0),
    (-2, -62): dict(e='bloque', rem='liso'), (3, -50): dict(e='enf', c='#cfa777', mat='mp_raspado', zoc='tirolesa', rem='losa', pil=3.2), (7, -39): dict(e='enf', c='#f0e9da', zoc='azulejo', zoc_c='#8aa39b', rem='teja', pil=0),
    (-23, -75): dict(e='bloque', rem='losa'), (-12, -76): dict(e='enf', c='#dfbf90', mat='mp_repinte', zoc=None, rem='ladrillo', pil=0), (6, -72): dict(e='enf', c='#ede8dc', zoc=None, rem='losa', pil=0),
    (-31, -73): dict(e='enf', c='#e2c592', mat='mp_raspado', zoc='piedra', rem='teja', pil=3.6), (-59, -75): dict(e='reja', c='#ede8dc', zoc='piedra', rem='losa'),
    (-65, -55): dict(e='enf', c='#e6bd98', mat='mp_raspado', zoc='piedra', rem='teja', pil=4.0), (-62, -32): dict(e='reja', c='#ead9bd', zoc='ladrillo', rem='ladrillo'),
    (-69, 16): dict(e='celosia', c='#efdfc6', zoc='lavado', rem='losa'), (-70, 32): dict(e='enf', c='#eadcc0', zoc='piedra', rem='losa', pil=4.4), (-70, 49): dict(e='reja', c='#ead0a8', zoc='gres', zoc_c='#8f6250', rem='losa'),
    (-70, 56): dict(e='enf', c='#d8a47e', mat='mp_repinte', zoc=None, rem='teja', pil=0), (-32, 39): dict(e='desc', c='#ecdcc0', rem='ladrillo'), (-6, 36): dict(e='reja', c='#eddcc0', desc=True, rem='losa'),
    (-19, 48): dict(e='bloque', rem='losa'), (-28, 54): dict(e='enf', c='#e9d3ac', mat='mp_repinte', zoc='pintado', rem='losa', pil=0), (-36, 68): dict(e='enf', c='#e7c6a2', mat='mp_raspado', zoc='piedra', rem='teja', pil=0),
    (76, -60): dict(e='enf', c='#dcab8e', mat='mp_raspado', zoc='aplacado', rem='losa', pil=3.0), (69, 59): dict(e='jardinera', c='#d2cdc2', alto_m=.95), (65, -3): dict(e='marfil', c='#e6e3db'),
}
# tramos sueltos, señalados con un punto de la linde: mandan sobre la finca
LINDES = [
    ((-42.0, 32.0), dict(e='canizo', c='#8f8b82')), ((-43.6, 43.0), dict(e='canizo', c='#8f8b82')), ((-20.0, 39.5), dict(e='bloque', rem='liso')), ((-15.0, 44.3), dict(e='bloque', rem='liso')),
    ((6.9, 28.9), dict(e='jardinera', c='#eddcc0', alto_m=1.15, desc=True)), ((5.6, 26.6), dict(e='jardinera', c='#eddcc0', alto_m=1.15, desc=True)),
    ((-28.0, 42.4), dict(e='bloque', rem='liso')), ((-33.9, 45.0), dict(e='bloque', rem='liso')), ((75.0, 24.6), dict(e='enf', c='#e6e3db', zoc='tirolesa', rem='losa', pil=3.0)),
    ((-37.0, -42.0), dict(e='bloque', rem='liso')), ((-32.0, -53.5), dict(e='bloque', rem='liso')), ((-11.0, 36.0), dict(e='bloque', rem='liso')),
]
# puertas que se ven en las tapias de las casas de enfrente: (punto, ancho, alto, tipo, color)
PORTONES = [
    ((-51.2, -56.0), 2.9, 2.05, 'hojas', '#5d4a3a'), ((-51.4, -62.3), 1.0, 2.05, 'hojas', '#5d4a3a'), ((-50.35, -35.0), 1.05, 2.05, 'hojas', '#2f3a38'), ((-50.2, -27.5), 2.9, 2.05, 'basculante', '#8d9193'),
    ((-54.2, 31.5), 2.8, 2.05, 'hojas', '#3f6a55'), ((-55.3, 40.0), 1.0, 2.05, 'hojas', '#3f6a55'), ((-39.05, -56.8), 1.1, 2.02, 'hojas', '#3f6a68'), ((-45.0, 53.0), 2.6, 2.05, 'basculante', '#b9b6ad'),
]
CONTADORES = [((-50.9, -50.2), 2), ((-50.25, -24.6), 1), ((-39.15, -58.9), 2), ((-54.9, 37.2), 2), ((-26.5, 21.4), 1), ((-6.0, 23.2), 2), ((16.6, -48.0), 1), ((-44.6, 50.3), 2), ((62.0, 21.9), 2)]
# pintadas: (punto del muro, cara [1 fuera de la finca, −1 dentro; en las vallas de obra, 1 la chapa lisa], altura del centro, [capas de abajo arriba]).
# Cada capa: (nombre, ancho, color o None, giro en grados, espejo, corrimiento a lo largo, corrimiento a lo alto). Cada dibujo, dos veces como mucho y a
# más de 40 m; con el color en blanco roto en la lámina (SUR.DE_COLOR son las que ya lo traen). Lo que no está aquí se queda sin pintar, y es lo más.
NEGRO, AZUL, ROJO, VERDE, PLATA, BLANCO, GRANATE = '#1b1c20', '#24457e', '#a62f2a', '#2c6844', '#a9aeb0', '#e9e7e0', '#6a2734'
PINTADAS = [
    # calle del solar y su tapia
    ((-38.95, -49.4), 1, 1.17, [('ola', 3.6, None, 0, False, 0, 0)]), ((-38.84, -45.4), 1, 1.02, [('firma_b', 1.15, NEGRO, 4, False, 0, 0)]),
    ((-38.0, -33.2), 1, 1.32, [('escombros', 1.9, ROJO, -1.5, False, 0, 0)]), ((-28.4, -30.5), 1, 1.22, [('rodillo', 3.1, AZUL, 1, False, 0, 0)]),
    ((-32.4, -53.55), -1, 1.14, [('pez', 2.15, None, -3, False, 0, 0)]), ((-38.9, -50.3), -1, 1.18, [('firma_e', 1.5, NEGRO, 2, False, 0, 0), ('zigzag', 1.9, '#b7b3a8', -2, True, .05, -.02)]),
    ((-38.72, -38.0), -1, 1.05, [('caracol', 1.35, VERDE, -4, False, 0, 0)]),
    ((-43.1, -46.8), -1, 1.35, [('firma_a', 1.55, PLATA, -5, False, 0, 0), ('tachon', 1.5, NEGRO, 3, False, .08, .02)]), ((-44.0, -60.2), 1, 1.25, [('firma_f', 1.25, BLANCO, 6, False, 0, 0)]),
    # las casas de la avenida
    ((-51.1, -53.0), 1, 1.38, [('prohibido', 2.0, GRANATE, 0, False, 0, 0)]), ((-50.75, -47.6), 1, 1.28, [('firma_d', 1.3, AZUL, -6, False, 0, 0)]),
    # detrás del taller, el callejón y el norte
    ((-20.2, -66.9), 1, 1.12, [('sal', 2.3, None, 2, False, 0, 0)]), ((-11.62, -65.9), 1, 1.28, [('firma_c', 1.35, ROJO, -3, False, 0, 0)]), ((-10.88, -48.9), 1, 1.30, [('corazon', .95, ROJO, 7, False, 0, 0)]),
    ((16.72, -46.0), 1, 1.05, [('marca', .72, '#c8622a', 0, False, 0, 0)]), ((52.75, -37.6), 1, 1.24, [('firma_g', 1.5, NEGRO, 3, False, 0, 0)]), ((52.3, -30.3), -1, 1.42, [('firma_c', 1.5, BLANCO, 8, False, 0, 0)]),
    # el pinar y la oficina
    ((-38.72, -36.6), 1, 1.0, [('tizas', 1.35, None, 0, False, 0, 0)]), ((-28.3, 21.2), 1, 1.20, [('firma_h', 1.5, NEGRO, -2, False, .42, .06), ('parche', 1.9, '#cfc9b8', 0, False, 0, 0)]),
    ((-30.4, 41.95), -1, 1.15, [('brisa', 3.3, None, 1.5, False, 0, 0)]), ((-20.3, 40.9), -1, 1.10, [('pulpo', 1.7, None, -4, True, 0, 0)]), ((-20.0, 39.3), 1, 1.18, [('firma_a', 1.35, NEGRO, 9, False, 0, 0)]),
    ((-15.2, 44.27), -1, 1.10, [('caracol', 1.0, '#2b7a86', 5, True, 0, 0)]), ((1.6, 49.8), 1, 1.20, [('firma_d', 1.45, VERDE, 4, False, 0, 0)]),
    ((-45.6, 39.8), -1, 1.30, [('peces', 1.25, AZUL, 0, False, 0, 0)]), ((-45.9, 39.8), 1, 1.25, [('firma_b', 1.35, PLATA, -7, False, 0, 0)]),
    # la avenida del sur
    ((-53.7, 28.3), 1, 1.42, [('prohibido', 1.75, NEGRO, 1, False, 0, 0)]), ((-55.75, 43.4), 1, 1.22, [('firma_e', 1.25, GRANATE, -5, False, 0, 0)]), ((-44.75, 51.6), 1, 1.12, [('marca', .8, '#3a6fb0', 2, False, 0, 0)]),
    # la obra de la avenida del este
    ((43.6, 18.6), -1, 1.30, [('firma_h', 1.3, ROJO, 5, True, 0, 0)]), ((51.0, 23.0), 1, 1.18, [('gato', .85, BLANCO, -3, True, 0, 0)]), ((46.4, 25.6), -1, 1.42, [('gaviota', 1.1, NEGRO, 0, False, 0, 0)]),
    ((53.6, 33.6), 1, 1.28, [('firma_f', 1.35, AZUL, -8, False, 0, 0)]), ((67.0, 23.0), 1, 1.20, [('pez', 1.95, None, 4, True, 0, 0)]),
]
# muros que hacen falta y no están en el Catastro: (x0, z0, x1, z1, alto, acabado)
BL, TABIQUE = dict(e='bloque', rem='liso'), dict(e='enf', c='#e3d8c2', zoc=None, rem='liso', pil=0)
CIERRES = [
    (-36.3, 21.05, -31.0, 21.05, LINDE, dict(e='desc', c='#ecdcc0', rem='ladrillo')),                                                  # la punta norte del pinar
    (-10.9, -52.8, -10.95, -54.1, LINDE, BL), (-10.85, -47.3, -10.9, -50.4, LINDE, BL),      # costado este del callejón
    (-36.4, -59.9, -39.25, -59.9, LINDE, TABIQUE), (-39.3, -62.08, -38.0, -62.08, LINDE, TABIQUE),                                      # pasillo de la puerta de Conca
    (-11.45, -61.72, -8.5, -61.12, LINDE, BL),                                                   # pasillo de la puerta de atrás del taller
]
# arriates: muretes bajos que cierran el paso a un jardín sin cortar la vista: (x0, z0, x1, z1, alto)
ARRIATES = [(-14.55, -29.9, -14.55, -38.7, .55), (-14.55, -46.4, -14.55, -50.9, .55), (-14.55, -50.95, -16.9, -50.95, .55), (-18.39, 24.50, -19.55, 32.5, .62)]
# machones sueltos: (x, z, lado, alto, acabado, rumbo). Los dos del paso abierto entre el arriate y la tapia de la oficina: 2 m libres, z 22,18 … 24,20
# el último cierra la rendija de 65 cm que quedaba entre las dos tapias del chaflán del pinar: se entraba de lado y no se volvía a salir
MACHONES = [(-18.36, 24.37, .34, 1.12, dict(e='enf', c='#e9dcc6'), 0.0), (-18.36, 22.01, .34, LINDE + .06, dict(e='desc', c='#ecdcc0'), 0.0), (-40.32, 23.20, .60, LINDE + .06, dict(e='desc', c='#ecdcc0'), .41)]
QUITA = [(10.4, -27.9), (-14.8, -29.5)]                       # retales de linde donde la terraza y la torre ya cierran


def piel(ac, k=1.0):
    """(material, tinte) de un muro enlucido: la cal de las casas viejas, salvo lo que diga `mat`. Con mp_enfoscado los claros no pasaban del gris."""
    m = ac.get('mat', 'mp_cal')
    return m, gris(J.pared(m, ac.get('c', '#e3d8c2')), k)


def acabado(a, e, finca, c):
    for p, ac in LINDES:
        if _dist(a, e, *p) < .7:
            return ac
    for p, ac in FINCAS.items():
        if _dentro(finca, *p):
            return ac
    r = b.azar('finca', round(c[0]), round(c[1]))
    return dict(e=r.choice(('enf', 'enf', 'enf', 'bloque', 'reja')), c=r.choice(('#ede8dc', '#e3d8c2', '#dcc49a', '#e3b48f', '#d9a98c', '#c99a55')), zoc=r.choice(('piedra', 'tirolesa', None, 'ladrillo')),
                rem=r.choice(('teja', 'losa', 'ladrillo')), pil=r.choice((0, 0, 3.6)))


# ------------------------------------------------------------------------------------------------ el muro y sus caras
class Muro:
    """Un tramo recto de a hasta e. t: metros desde a; w: hacia la calle (la izquierda del recorrido); h: metros sobre el suelo, que se sigue."""

    def __init__(s, ctx, a, e, alto=LINDE, cerca=True):
        s.ctx, s.a, s.e, s.alto, s.cerca = ctx, a, e, alto, cerca
        s.L = math.dist(a, e)
        s.d = ((e[0] - a[0]) / s.L, (e[1] - a[1]) / s.L)
        s.n = (s.d[1], -s.d[0])
        k = max(1, int(s.L / (2.6 if cerca else 8.0) + .5))
        s.t = [s.L * i / k for i in range(k + 1)]
        s.y = [float(ctx.suelo(*s.p(t))) for t in s.t]
        s.clave = (round(a[0], 1), round(a[1], 1), round(e[0], 1))
        s.macho = {1: [], -1: []}                             # dónde caen los machones y las puertas de cada cara: (t0, t1)
        s.fin = ['', '']                                      # qué hay en cada punta: 'hueco', 'casa' o nada
        s.ve = {1: True, -1: _alguien(s)}                     # si alguien puede estar a cada lado: la cara que nadie ve va lisa

    def p(s, t, w=0.0):
        return (s.a[0] + s.d[0] * t + s.n[0] * w, s.a[1] + s.d[1] * t + s.n[1] * w)

    def suelo(s, t):
        return float(np.interp(t, s.t, s.y))

    def en(s, t, w, h):
        x, z = s.p(t, w)
        return (x, s.suelo(t) + h, z)

    def cara(s, lado, w, t0=0.0, t1=None):
        """(marco, ancho, U, T) de una cara: U pasa de t a u y T de u a t. lado: 1 la calle, −1 dentro."""
        t1 = s.L if t1 is None else t1
        if lado > 0:
            fr, W = b.marco(s.p(t0, w), s.p(t1, w))
            return fr, W, lambda t: t1 - t, lambda u: t1 - u
        fr, W = b.marco(s.p(t1, -w), s.p(t0, -w))
        return fr, W, lambda t: t - t0, lambda u: t0 + u

    def nudos(s, t0, t1, paso):
        n = max(1, int((t1 - t0) / paso + .5))
        return sorted({round(v, 4) for v in [t0 + (t1 - t0) * i / n for i in range(n + 1)] + [t for t in s.t if t0 + .2 < t < t1 - .2]})


def _alguien(M):
    """¿Hay un patio o una calle por la que se anda detrás del muro?"""
    global _PATIOS
    if _PATIOS is None:
        _PATIOS = [[tuple(v[:2]) for v in p['poli']] for p in de('patio')]
    return any(_dentro(q, *M.p(M.L * t, -w)) for q in _PATIOS for t in (.1, .3, .5, .7, .9) for w in (.9, 2.0))


_PATIOS = None


def mira(B, mat, P_, uv, col, hacia, modo='vc'):
    """Un cuadrilátero vuelto hacia donde se diga."""
    n = np.cross(np.subtract(P_[1], P_[0]), np.subtract(P_[2], P_[0]))
    if np.dot(n, hacia) < 0:
        P_, uv = P_[::-1], uv[::-1]
    B.quad_uv(mat, P_, uv, col, modo)


def lienzo(B, M, lado, t0, t1, h0, h1, mat, tin, w=GROSOR / 2, huecos=(), alto=.8, fuerza=.85, churre=.42, mojado=.30, clave=0, modo='lm', mella=(None, None), paso=1.35, tapado=0.0):
    """Una cara entre dos alturas, con la salpicadura del pie, la humedad de la tormenta y el churrete del remate en el color de vértice. huecos: polígonos (t, h).
    mella: por cada punta, lo que le falta al muro en cada hilada de 20 cm (las brechas)."""
    fr, W, U, T = M.cara(lado, w, t0, t1)
    r = b.azar('lienzo', M.clave, clave, lado, round(h0, 2))
    fino = M.cerca and M.ve[1 if lado > 0 else -1]
    d = lejos(*M.p(M.L / 2))
    if fino and d > 3:                                        # a más de tres metros del límite, la mitad de columnas
        paso *= 2 if d > 7 else 1.6
    n = max(1, int(W / (paso if fino else 5.0 if M.cerca else 12.0) + .5))
    X = [W * i / n for i in range(n + 1)]
    A, K_, C_ = [(alto + tapado) * r.uniform(.5, 1.35) for _ in X], [fuerza * r.uniform(.5, 1.1) for _ in X], [churre * r.uniform(0, 1.3) for _ in X]
    m0, m1 = mella if lado < 0 else mella[::-1]               # en u = 0 y en u = W

    def costado(m, u, sg):
        if not m:
            return [(u, h) for h in (.10, .45) if fino and h0 + .05 < h < h1 - .2]
        out, v = [], h0
        for k, q in enumerate(m):
            top = min(h1, .2 * (k + 1))
            out += [(u + sg * q, v), (u + sg * q, top)]
            v = top
            if top >= h1:
                break
        return out
    q0, q1 = costado(m0, 0.0, 1), costado(m1, W, -1)
    x0, x1 = (max(m0) if m0 else 0), W - (max(m1) if m1 else 0)
    medio = [x for x in X if x0 + .15 < x < x1 - .15]
    izq = q0 if m0 else [(0.0, h0)] + q0 + [(0.0, h1)]
    der = q1 if m1 else [(W, h0)] + q1 + [(W, h1)]
    borde = [(x, h0) for x in medio] + der + [(x, h1) for x in medio[::-1]] + izq[::-1]
    H = [[(U(t), h) for t, h in q] for q in huecos]
    libre = lambda x, h: h0 + .05 < h < h1 - .05 and not any(min(v[0] for v in q) - .05 < x < max(v[0] for v in q) + .05 and min(v[1] for v in q) - .05 < h < max(v[1] for v in q) + .05 for q in H)  # noqa: E731
    pts = [(round(x, 6), round(h, 6)) for i, x in enumerate(X) if x in medio for h in (((.04, A[i] * .35, A[i], h1 - .30) if d < 3 else (A[i] * .35, A[i], h1 - .30)) if fino else ()) if libre(x, h)]
    p2, tris = b.triangula([borde] + H, pts)
    if not tris:
        return
    en = lambda x, V_: float(np.interp(x, X, V_))  # noqa: E731

    mota = {q: r.uniform(0, .13) for q in pts}

    def tono(x, h):
        k = mota.get((round(x, 6), round(h, 6)), .05) + en(x, K_) * float(np.interp(h / en(x, A), (0, .35, 1.0), (1.0, .5, 0))) + en(x, C_) * float(np.interp(h1 - h, (0, .30), (1, 0)))
        return gris(P.suciedad(tin, min(.95, k)), 1 - mojado * float(np.interp(h, (0, .22, .5), (1, .6, 0))))
    P3 = [fr.p(x, M.suelo(T(x)) + h, 0) for x, h in p2]
    celda = b.geo.cell_of(sum(q[0] for q in P3) / len(P3), sum(q[2] for q in P3) / len(P3))
    b.malla(B, mat, P3, tris, [(fr.u0 + x, h) for x, h in p2], tin, modo, celda=celda)
    col = [tono(*q) for q in p2]
    B.bucket(mat, modo, celda).col[-12 * len(tris):] = [float(v) for t in tris for i in t for v in col[i]]


def testa(B, M, t, hacia, h0, h1, mat, tin, w0=-GROSOR / 2, w1=GROSOR / 2, modo='vc'):
    """El canto del muro en una punta. hacia: −1 mira hacia atrás, 1 hacia delante."""
    Q = [M.en(t, w0, h0), M.en(t, w1, h0), M.en(t, w1, h1), M.en(t, w0, h1)]
    mira(B, mat, Q, [(w0, h0), (w1, h0), (w1, h1), (w0, h1)], tin, (M.d[0] * hacia, 0, M.d[1] * hacia), modo)


REMATE = dict(losa=.05, ladrillo=.06, teja=.13, liso=.03)     # lo que baja cada remate desde la coronación


def remate(B, M, t0, t1, h, tipo, tin, g=GROSOR / 2, vuelo=None):
    """La coronación de t0 a t1, con lo más alto a h justos."""
    c_, V_ = gris, REMATE[tipo]
    o = g + (dict(losa=.04, ladrillo=.025, teja=.10, liso=.004)[tipo] if vuelo is None else vuelo)
    if tipo == 'teja':
        a = (1.05, 1.0, .93, 1)
        caras = [((o, -.135), (0, -.05), 'mp_teja', J.TEJA), ((0, -.05), (-o, -.135), 'mp_teja', J.TEJA), ((g, -.15), (o, -.15), 'mp_hormigon', a), ((-o, -.15), (-g, -.15), 'mp_hormigon', a),
                 ((o, -.15), (o, -.135), 'mp_hormigon', a), ((-o, -.135), (-o, -.15), 'mp_hormigon', a)]
        tapa = [(o, -.15), (o, -.135), (0, -.05), (-o, -.135), (-o, -.15)]
    else:
        mat, col = dict(losa=('mp_hormigon', (1.62, 1.56, 1.44, 1)), ladrillo=('mp_ladrillo', (1.30, 1.10, .98, 1)), liso=('mp_hormigon', (1.32, 1.28, 1.2, 1)))[tipo]
        ch = .008 if tipo == 'losa' and M.cerca else 0
        caras = [((o, -V_), (o, -ch), mat, col)] + ([((o, -ch), (o - ch, 0), mat, c_(col, 1.1))] if ch else []) + [((o - ch, 0), (-o + ch, 0), mat, c_(col, .92))] + ([((-o + ch, 0), (-o, -ch), mat, c_(col, 1.1))] if ch else []) + [((-o, -ch), (-o, -V_), mat, col)]
        if o > g + .01 and M.cerca:
            caras += [((g, -V_), (o, -V_), mat, c_(col, .8)), ((-o, -V_), (-g, -V_), mat, c_(col, .8))]
        tapa = [(o, -V_), (o, 0), (-o, 0), (-o, -V_)]
    N = M.nudos(t0, t1, (3.6 if lejos(*M.p(M.L / 2)) < 3 else 5.5) if M.cerca else 12.0)
    if not M.ve[-1]:                                          # por detrás no se ve nadie: solo la cara de delante y la de arriba
        caras = [q for q in caras if q[0][0] > 0 or abs(q[0][0] - q[1][0]) > .12 and q[2] == 'mp_teja' or M.cerca and q[0][0] == q[1][0]]      # el canto de atrás de la losa asoma por encima aunque la tapia no se vea
    r = b.azar('remate', M.clave, round(t0, 1))
    for a_, e_ in zip(N, N[1:]):
        s, k = 0.0, r.uniform(.93, 1.05)
        for (w0, v0), (w1, v1), mt, c in caras:
            l = math.hypot(w1 - w0, v1 - v0)
            q = [M.en(a_, w0, h + v0), M.en(a_, w1, h + v1), M.en(e_, w1, h + v1), M.en(e_, w0, h + v0)]
            e1 = J.E_TEJA if mt == 'mp_teja' else 1.0
            uv = [(a_ * e1, s), (a_ * e1, s + l), (e_ * e1, s + l), (e_ * e1, s)]
            if mt == 'mp_ladrillo':                           # sardinel: el ladrillo de canto, a través
                uv = [(y, x) for x, y in uv]
            B.quad_uv(mt, q, uv, c_(c, k), 'lm' if abs(w1 - w0) > .12 and mt != 'mp_teja' else 'vc')
            s += l
        if tipo == 'losa' and M.cerca:                        # la junta entre losas
            pass
    for t, sg in ((t0, -1), (t1, 1)):
        Q = [M.en(t, w, h + v) for w, v in tapa]
        n_ = np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0]))
        B.poly('mp_hormigon' if tipo == 'teja' else caras[0][2], Q if np.dot(n_, (M.d[0] * sg, 0, M.d[1] * sg)) > 0 else Q[::-1], c_(caras[-1][3], .95), 'vc')
    if tipo == 'teja' and M.cerca and lejos(*M.p((t0 + t1) / 2)) < 2.6:
        for a_, e_ in zip(N, N[1:]):
            J.bocateja(B, M.en(e_, o, h - .135), M.en(a_, o, h - .135), .085 / o, clave=M.clave, dentro=.12, asoma=.03, r=.072)
            if M.ve[-1]:
                J.bocateja(B, M.en(a_, -o, h - .135), M.en(e_, -o, h - .135), .085 / o, clave=(M.clave, 1), dentro=.12, asoma=.03, r=.072)
            J.caballete(B, M.en(a_, 0, h - .105), M.en(e_, 0, h - .105), clave=M.clave, r=.105)


def choca(B, M, t0, t1, h, g=GROSOR / 2, sup='concrete', cierre=True):
    """Colisión del muro y, si pasa de 1,6 m o se pide, el cierre invisible de encima (solo para al jugador)."""
    N = M.nudos(t0, t1, 4.0)
    for a_, e_ in zip(N, N[1:]):
        P_ = [M.en(a_, g, -.3), M.en(e_, g, -.3), M.en(e_, g, h), M.en(a_, g, h), M.en(a_, -g, -.3), M.en(e_, -g, -.3), M.en(e_, -g, h), M.en(a_, -g, h)]
        T_ = [(1, 0, 3), (1, 3, 2), (4, 5, 6), (4, 6, 7), (2, 3, 7), (2, 7, 6)] + ([(0, 4, 7), (0, 7, 3)] if a_ == N[0] else []) + ([(5, 1, 2), (5, 2, 6)] if e_ == N[-1] else [])
        b.col_tris(B, P_, T_, sup)
        if cierre:
            Q = [M.en(a_, 0, h - .1), M.en(e_, 0, h - .1), M.en(e_, 0, h + 1.9), M.en(a_, 0, h + 1.9)]
            b.col_tris(B, Q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'concrete')


def _en_linea(M, p, m=.75):
    """t del punto p sobre el muro, o None si no pasa por él."""
    t = (p[0] - M.a[0]) * M.d[0] + (p[1] - M.a[1]) * M.d[1]
    return t if -.05 < t < M.L + .05 and abs((p[0] - M.a[0]) * M.n[0] + (p[1] - M.a[1]) * M.n[1]) < m else None


def _vistas(M):
    """Huecos de ventana del trazado que cruzan este muro: [(t0, t1, alféizar, dintel)]."""
    out = []
    for p in de('ventana'):
        q = [tuple(v[:2]) for v in p['poli']]
        T_ = [t for t in np.arange(0, M.L + .01, .05) if _dentro(q, *M.p(t))]
        if T_:
            out.append((float(T_[0]), float(T_[-1]), p.get('alfeizar', 1.0), p['alto']))
    return out


def _tinta(c):
    """Color de COLOR_0 para que una pintada en blanco roto salga del color pedido."""
    if not c:
        return (1.0, 1.0, 1.0)
    f = lambda t: [(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in (int(t[i:i + 2], 16) / 255 for i in (1, 3, 5))]  # noqa: E731
    return tuple(min(1.0, a / q) for a, q in zip(f(c), f('#eceae3')))


def _pieza(B, M, lado, t, h, capas, w=GROSOR / 2):
    """Una pintada centrada en (t, h), con sus capas: lo de debajo primero."""
    fr, W, U, T = M.cara(lado, w)
    y = M.suelo(t)
    for k, (nombre, an, color, giro, espejo, du, dv) in enumerate(capas):
        x0, y0, x1, y1, an0 = SUR.PINTADAS[nombre]
        an = an or an0
        al, n = an * (y1 - y0) / (x1 - x0), max(1, int(an / 1.2 + .5))
        g = math.radians(giro) + math.atan2(M.suelo(T(U(t) + .5)) - M.suelo(T(U(t) - .5)), 1.0)      # a ojo de quien pinta: sigue la calle
        c, s_ = math.cos(g), math.sin(g)
        for i in range(n):
            q, uv = [], []
            for a, v in ((i / n, -al / 2), ((i + 1) / n, -al / 2), ((i + 1) / n, al / 2), (i / n, al / 2)):
                x = an * (a - .5)
                q.append(fr.p(U(t) + du + x * c - v * s_, y + h + dv + x * s_ + v * c, .0055 + .0025 * k))
                uv.append((x0 + (x1 - x0) * (1 - a if espejo else a), 1 - (y1 if v < 0 else y0)))
            B.quad_uv('mp_pintadas', q, uv, (*_tinta(color), 1.0), 'vc')


def pinta(B, M, ac=None, w=None):
    """Las pintadas que caen en este muro, sin montarse en machones ni puertas."""
    valla = w is not None
    if w is None:
        w = GROSOR / 2
    for p, lado, h, capas in PINTADAS:
        t = _en_linea(M, p, .45)
        if t is None:
            continue
        m = max(q[1] for q in capas) / 2 + .1
        T_ = [v for v in np.arange(m, max(m, M.L - m) + .01, .05) if all(v + m < a_ or v - m > e_ for a_, e_ in M.macho[lado])]
        t = min(T_, key=lambda v: abs(v - t)) if T_ else min(max(t, m), M.L - m)
        _pieza(B, M, lado, t, .94 if valla and lado < 0 else h, capas, w)                   # por detrás de la valla, entre larguero y larguero
        HECHAS.append((M.p(t), [q[0] for q in capas]))


HECHAS = []


# ------------------------------------------------------------------------------------------------ estilos
def _desconchones(M, lado, h0, h1, cada=2.3):
    """Manchones donde se ha caído el enlucido: polígonos (t, h) irregulares, más al pie que arriba."""
    r, out, x = b.azar('desconchon', M.clave, lado), [], .0
    while True:
        x += r.uniform(.45, 1.5) * cada
        R = r.choice((r.uniform(.10, .20), r.uniform(.18, .34), r.uniform(.35, .75)))
        if x + 1.3 * R > M.L - .25:
            return out
        if x - 1.3 * R < .25:
            continue
        alto = min(R * r.uniform(.45, .9), (h1 - h0) * .36)
        y = min(max(h0 + .10 + alto * 1.1 + r.random() ** 2 * (h1 - h0) * .55, h0 + alto * 1.15 + .06), h1 - alto * 1.15 - .08)
        q, n = [], 9 if R < .2 else 15
        f = [r.uniform(0, 6.28) for _ in range(3)]
        z = [r.uniform(-.13, .13) for _ in range(n)]
        m, n = n, 26 if R < .2 else 46                        # con quince puntos el borde salía a tramos rectos de un palmo
        r2 = b.azar('mella', round(x, 2), M.clave, lado)
        for i in range(n):
            g, t = 2 * math.pi * i / n, i * m / n
            s = (1 - math.cos(math.pi * (t % 1))) / 2
            k = 1 + .16 * math.sin(2 * g + f[0]) + .13 * math.sin(3 * g + f[1]) + .10 * math.sin(5 * g + f[2]) + .06 * math.sin(7 * g + f[0]) + z[int(t)] * (1 - s) + z[(int(t) + 1) % m] * s + r2.uniform(-.030, .030)
            q.append((x + R * k * math.cos(g), min(max(y + alto * k * math.sin(g), h0 + .05), h1 - .06)))
        out.append(q)
        x += R


def _orla(M, lado, q):
    """Cuánto asoma el mortero alrededor de cada punto de un desconchón: a lenguas anchas, no a picos."""
    r = b.azar('orla', M.clave, lado, round(q[0][0], 2))
    f = [r.uniform(0, 6.28) for _ in range(3)]
    return [1.15 + .065 * math.sin(2 * g + f[0]) + .05 * math.sin(5 * g + f[1]) + .03 * math.sin(9 * g + f[2]) + r.uniform(-.012, .012) for g in (2 * math.pi * i / len(q) for i in range(len(q)))]


def _paredes(B, ctx, M, ac, t0, t1, h1, g=GROSOR / 2, clave=0, mella=(None, None), lados=(1, -1), h0=-.30):
    """Las dos caras, los cantos y el zócalo de un muro de obra hasta la altura h1 (sin remate)."""
    e = 'desc' if ac.get('desc') else ac['e']
    bl = e in ('bloque', 'canizo')
    r = b.azar('pared', M.clave)
    if bl:
        k = r.uniform(.90, 1.08)
        mat, tin = 'mp_bloque', (k, k * r.uniform(.985, 1.0), k * r.uniform(.94, 1.0), 1)
    else:
        mat, tin = piel(ac, r.uniform(.96, 1.02))
    vis = _vistas(M) if h1 > 1.9 else []
    for lado in lados:
        H = [[(a_, s0), (e_, s0), (e_, s1), (a_, s1)] for a_, e_, s0, s1 in vis]
        puertas = []
        if lado > 0 and h1 > 2.05:
            for p, an, al, tipo, col in PORTONES:
                t = _en_linea(M, p)
                if t is not None and t0 + an / 2 + .15 < t < t1 - an / 2 - .15:
                    puertas.append((t - an / 2, t + an / 2, al, tipo, col))
                    H.append([(t - an / 2, .02), (t + an / 2, .02), (t + an / 2, al), (t - an / 2, al)])
        rotos = []
        if e == 'desc' and M.cerca and M.ve[lado]:
            reserva = [(t - a_, t + a_) for p, l, _, capas in PINTADAS if l == lado for t, a_ in ((_en_linea(M, p, .45), max(q[1] for q in capas) / 2 + .15),) if t is not None]
            reserva += [(t + .15 - n_ * .55, t + .40) for p, n_ in CONTADORES if lado > 0 for t in (_en_linea(M, p, .45),) if t is not None]
            rotos = [q for q in _desconchones(M, lado, .0, h1) if not any(min(v[0] for v in q) < e_ and max(v[0] for v in q) > a_ for a_, e_ in reserva) and t0 + .1 < min(v[0] for v in q) and max(v[0] for v in q) < t1 - .1]
            H += rotos
        lienzo(B, M, lado, t0, t1, h0, h1, mat, tin, g, H, clave=clave, mella=mella, tapado=.75 if ac.get('zoc') and not bl and e != 'desc' else 0, fuerza=.80 if bl else .90, churre=.50)
        fr, W, U, T = M.cara(lado, g, t0, t1)
        pt = lambda t, h, w: fr.p(U(t), M.suelo(t) + h, w)  # noqa: E731,B023
        for q in rotos:                                       # el ladrillo de debajo y el canto del enlucido
            a_, e_, s0, s1 = min(v[0] for v in q) - .02, max(v[0] for v in q) + .02, min(v[1] for v in q) - .02, max(v[1] for v in q) + .02
            k = r.uniform(.95, 1.25)
            P_ = [pt(a_, s0, -.014), pt(e_, s0, -.014), pt(e_, s1, -.014), pt(a_, s1, -.014)]
            mira(B, 'mp_ladrillo', P_, [(a_, s0), (e_, s0), (e_, s1), (a_, s1)], (k * 1.15, k, k * .92, 1), fr.W, 'lm')
            c_ = (sum(v[0] for v in q) / len(q), sum(v[1] for v in q) / len(q))
            orla = [(c_[0] + (x - c_[0]) * f, min(max(c_[1] + (y - c_[1]) * f, .03), h1 - .03)) for (x, y), f in zip(q, _orla(M, lado, q))]
            for i in range(len(q)):
                j = (i + 1) % len(q)
                mira(B, 'mp_hormigon', [pt(*q[i], .0034), pt(*q[j], .0034), pt(*orla[j], .0034), pt(*orla[i], .0034)], [q[i], q[j], orla[j], orla[i]], (1.42, 1.34, 1.20, 1), fr.W)
            for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
                P_ = [pt(x0, y0, 0), pt(x1, y1, 0), pt(x1, y1, -.014), pt(x0, y0, -.014)]
                hacia = np.subtract(pt(*c_, 0), pt((x0 + x1) / 2, (y0 + y1) / 2, 0))
                mira(B, 'mp_hormigon', P_, [(x0, 0), (x1, 0), (x1, .014), (x0, .014)], (1.5, 1.42, 1.28, 1), hacia)
        for a_, e_, al, tipo, col in puertas:
            y = M.suelo((a_ + e_) / 2)
            f = fr.sub(0, y, 0)
            f.u0 = fr.u0
            J.porton(B, f, _Op(*sorted((U(a_), U(e_))), .02, al), tipo, col, p=.10, clave=(M.clave, round(a_, 1)))
            B.box_frame('mp_hormigon', f, U(e_ if lado > 0 else a_) - .05, U(a_ if lado > 0 else e_) + .05, -.25, .035, -.10, .03, (1.35, 1.3, 1.2, 1), 'vc', 'ft')
        zoc = ac.get('zoc')
        if zoc and not bl and e != 'desc' and M.ve[lado]:
            zm, zt, zw, zr = J.ZOCALOS[zoc]
            zh = ac.get('zoc_h', .55 if h1 > 1.5 else .34)
            cortes = sorted((min(a_, e_), max(a_, e_)) for a_, e_, *_ in puertas) + [(t1, t1)]
            x = t0
            for a_, e_ in cortes:
                if a_ - x > .1:
                    zc = gris(zt(ac.get('zoc_c')), r.uniform(.94, 1.04))
                    lienzo(B, M, lado, x, a_, h0, zh, zm, zc, g + zw * .6, alto=.5, fuerza=.55, churre=.12, clave=(clave, 'z', round(x, 1)))
                    N = M.nudos(x, a_, 2.6 if M.cerca else 9.0)
                    for p_, q_ in zip(N, N[1:]):              # el rebaje de arriba
                        f2, W2, U2, T2 = M.cara(lado, g, p_, q_)
                        P_ = [f2.p(U2(p_), M.suelo(p_) + zh, zw * .6), f2.p(U2(q_), M.suelo(q_) + zh, zw * .6), f2.p(U2(q_), M.suelo(q_) + zh + .008, 0), f2.p(U2(p_), M.suelo(p_) + zh + .008, 0)]
                        mira(B, zm, P_, [(p_, 0), (q_, 0), (q_, .02), (p_, .02)], gris(zc, .96), (0, 1, 0))
                    for t_, sg in ((x, -1), (a_, 1)):
                        mira(B, zm, [pt(t_, h0, 0), pt(t_, h0, zw * .6), pt(t_, zh, zw * .6), pt(t_, zh, 0)], [(0, h0), (.03, h0), (.03, zh), (0, zh)], gris(zc, .9), (M.d[0] * sg, 0, M.d[1] * sg))
                x = max(x, e_)
        M.macho[lado] += [(a_, e_) for a_, e_, *_ in puertas]
        if ac.get('pil') and not bl and M.ve[lado] and t1 - t0 > ac['pil'] * 1.4:
            m = max(2, int((t1 - t0) / ac['pil'] + .5))
            for i in range(1, m):
                t = t0 + (t1 - t0) * i / m
                if any(a_ - .25 < t < e_ + .25 for a_, e_, *_ in puertas + vis):
                    continue
                M.macho[lado].append((t - .16, t + .16))
                f = fr.sub(0, M.suelo(t), 0)
                f.u0 = fr.u0
                B.box_frame(mat, f, U(t) - .16, U(t) + .16, h0, h1, 0, .042, gris(tin, 1.03), 'lm', 'f')
                B.box_frame(mat, f, U(t) - .16, U(t) + .16, h0, h1, 0, .042, gris(tin, .97), 'vc', 'rl')
        for p, n in CONTADORES if lado > 0 else ():
            t = _en_linea(M, p)
            if t is not None and t0 + .7 < t < t1 - .7:
                J.contadores_tapia(B, fr.sub(0, M.suelo(t), 0), U(t) - .35, .06, n, (M.clave, round(t, 1)))
                M.macho[lado].append((t + .35 - n * .55 - .16, t + .35))
    for a_, e_, s0, s1 in vis:                                # jambas, alféizar y dintel de los huecos que cruzan el muro
        for P_, hacia in (([M.en(a_, -g, s0), M.en(a_, g, s0), M.en(a_, g, s1), M.en(a_, -g, s1)], (*M.d, 1)), ([M.en(e_, -g, s0), M.en(e_, g, s0), M.en(e_, g, s1), M.en(e_, -g, s1)], (*M.d, -1))):
            mira(B, mat, P_, [(0, s0), (2 * g, s0), (2 * g, s1), (0, s1)], gris(tin, .95), (hacia[0] * hacia[2], 0, hacia[1] * hacia[2]))
        mira(B, mat, [M.en(a_, -g, s1), M.en(e_, -g, s1), M.en(e_, g, s1), M.en(a_, g, s1)], [(0, 0), (e_ - a_, 0), (e_ - a_, 2 * g), (0, 2 * g)], gris(tin, .8), (0, -1, 0))
        fr, W, U, T = M.cara(1, 0)
        f = fr.sub(0, M.suelo((a_ + e_) / 2), 0)
        B.box_frame('mp_rasilla', f, U(e_) - .04, U(a_) + .04, s0 - .03, s0 + .004, -g - .04, g + .04, (1.1, 1.0, .95, 1), 'vc', 'fkrltb')
    for t, sg, m in ((t0, -1, mella[0]), (t1, 1, mella[1])):
        if not m:
            if M.fin[sg > 0] != 'hueco' or g > .2 or not M.cerca:      # dentro del pilar no se ve; la que muere en una casa sí: a veces pasa rozando la esquina
                testa(B, M, t, sg, h0, h1, mat, gris(tin, .92), -g, g)
            continue
        v = h0
        for k, q in enumerate(m):                             # la brecha: cada hilada con su canto y su cara de arriba
            top = min(h1, .2 * (k + 1))
            x = t - sg * q
            testa(B, M, x, sg, v, top, mat, gris(tin, .80), -g, g)
            sig = m[k + 1] if k + 1 < len(m) and top < h1 else None
            if sig is not None and abs(sig - q) > .01:
                y_ = t - sg * sig
                mira(B, mat, [M.en(x, -g, top), M.en(y_, -g, top), M.en(y_, g, top), M.en(x, g, top)], [(x, 0), (y_, 0), (y_, 2 * g), (x, 2 * g)], gris(tin, .70), (0, 1 if sig > q else -1, 0))
            v = top
            if top >= h1:
                break


class _Op:
    def __init__(s, u0, u1, v0, v1):
        s.u0, s.u1, s.v0, s.v1 = u0, u1, v0, v1


def _mella(r, h):
    """Lo que le falta a cada hilada en el borde de una brecha: a medios bloques, más arriba que abajo."""
    q, out = r.choice((0, .2)), []
    for k in range(int(h / .2 + .999)):
        q = min(.4, max(0, q + r.choice((-.2, 0, .2, .2) if k < 7 else (0, .2, .2))))
        out.append(q if k else 0.0)
    return out


def hoja_canizo(B, M, t0, t1, h0, h1, w, clave=0, flojo=.03, modo='lm'):
    """Cañizo de pie entre t0 y t1, por las dos caras. El borde de arriba sube y baja 3 cm, nunca por encima de h1."""
    r = b.azar('canizo', M.clave, clave)
    n = max(1, int((t1 - t0) / (.62 if M.cerca else 3.0) + .5))
    T_ = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    w_ = [w + r.uniform(-flojo, flojo) * (0 < i < n) for i in range(n + 1)]
    top = [h1 - r.uniform(0, .03) for _ in T_]
    k, salto = r.uniform(.86, 1.10), []
    while len(salto) < n:                                     # a cada dos o tres metros empieza otro rollo
        salto += [r.uniform(0, 2)] * r.choice((2, 3, 4))
    for s, g in ((1, .006), (-1, -.006)):
        for i in range(n):
            P_ = [M.en(T_[i], w_[i] + g, h0), M.en(T_[i + 1], w_[i + 1] + g, h0), M.en(T_[i + 1], w_[i + 1] + g, top[i + 1]), M.en(T_[i], w_[i] + g, top[i])]
            uv = [(T_[i] + salto[i], h0), (T_[i + 1] + salto[i], h0), (T_[i + 1] + salto[i], top[i + 1]), (T_[i] + salto[i], top[i])]
            c = r.uniform(.92, 1.06) * k
            mira(B, 'mp_canizo', P_, uv, (c, c * .99, c * .97, 1), (M.n[0] * s, 0, M.n[1] * s), modo)
    for i in range(n):
        B.quad_uv('mp_canizo', [M.en(T_[i], w_[i] + .006, top[i]), M.en(T_[i + 1], w_[i + 1] + .006, top[i + 1]), M.en(T_[i + 1], w_[i + 1] - .006, top[i + 1]), M.en(T_[i], w_[i] - .006, top[i])],
                  [(T_[i], 0), (T_[i + 1], 0), (T_[i + 1], .01), (T_[i], .01)], (k * .8, k * .8, k * .78, 1), 'vc')


def barrotes(B, M, t0, t1, h0, h1, w, color='#17181a', sep=.125, postes=2.4, pletinas=(.06, .94), lado=.007, detras=False):
    """Reja de cuadradillo a lo largo del muro: postes, pletinas y barrotes."""
    c = K.liso(color, .48)
    P0 = max(1, int((t1 - t0) / postes + .5))
    for i in range(P0 + 1):
        t = t0 + .03 + (t1 - t0 - .06) * i / P0
        x, z = M.p(t, w)
        B.obox('flat', (x, M.suelo(t) + h0 - .02, z), (.045, h1 - h0 + .02, .045), math.atan2(-M.d[1], M.d[0]), c, 'vc', 'frlkt')
    N = M.nudos(t0, t1, 2.6)
    for k in pletinas:
        v = h0 + (h1 - h0) * k
        for a_, e_ in zip(N, N[1:]):
            B.tube('flat', [M.en(a_, w, v), M.en(e_, w, v)], .013, seg=4, color=c, smooth=False)
    n = max(1, int((t1 - t0) / sep))
    l2 = lado * 1.35
    for i in range(1, n):
        t = t0 + (t1 - t0) * i / n
        for s in (1, -1) if detras else (1,):
            for a_, e_ in ((-l2, 0), (0, l2)):
                P_ = [M.en(t + a_, w + s * (l2 - abs(a_)), h0), M.en(t + e_, w + s * (l2 - abs(e_)), h0), M.en(t + e_, w + s * (l2 - abs(e_)), h1), M.en(t + a_, w + s * (l2 - abs(a_)), h1)]
                mira(B, 'flat', P_, [(0, 0), (.01, 0), (.01, 1), (0, 1)], c, (M.n[0] * s, 0, M.n[1] * s))


def e_obra(B, ctx, M, ac):
    """Bloque, enfoscada o desconchada: a toda la altura."""
    t = ac.get('rem', 'losa')
    h1 = M.alto - REMATE[t]
    r = b.azar('mella', M.clave)
    br = [f == 'brecha' for f in M.fin]
    mel = [_mella(r, h1) if q else None for q in br]
    _paredes(B, ctx, M, ac, 0, M.L, h1 if t != 'teja' else M.alto - .11, mella=mel)
    x0, x1 = (mel[0][-1] if br[0] else 0), M.L - (mel[1][-1] if br[1] else 0)
    remate(B, M, x0, x1, M.alto, t, None)
    choca(B, M, max(mel[0]) if br[0] else 0, M.L - (max(mel[1]) if br[1] else 0), M.alto)
    for m, lado in zip(mel, (0, 1)):                          # el borde roto frena al jugador solo hasta donde queda bloque
        for k in range(int(max(m or [0]) / .2 + .5)):
            h = next((.2 * i for i, q in enumerate(m) if q > .2 * k + .01), M.alto)
            if h > .05:
                a_, e_ = .2 * k, .2 * (k + 1)
                choca(B, M, *((a_, e_) if lado == 0 else (M.L - e_, M.L - a_)), h, cierre=h > M.alto - .1)


def e_reja(B, ctx, M, ac):
    hm = ac.get('alto_m', 1.05)
    _paredes(B, ctx, M, ac, 0, M.L, hm - REMATE[ac.get('rem', 'losa')])
    remate(B, M, 0, M.L, hm, ac.get('rem', 'losa') if ac.get('rem') != 'teja' else 'losa', None)
    barrotes(B, M, 0, M.L, hm, M.alto, .03, sep=.15 if M.cerca else .5)
    hoja_canizo(B, M, .02, M.L - .02, hm + .01, M.alto, -.035, flojo=.010)
    choca(B, M, 0, M.L, M.alto)


def e_canizo(B, ctx, M, ac):
    hm = ac.get('alto_m', .80)
    _paredes(B, ctx, M, ac, 0, M.L, hm - .03)
    remate(B, M, 0, M.L, hm, 'liso', None)
    r = b.azar('postes', M.clave)
    n = max(1, int(M.L / 2.1 + .5))
    for i in range(n + 1):
        t = min(max(M.L * i / n, .05), M.L - .05)
        x, z = M.p(t, -.045)
        B.cylinder('mp_madera', (x, M.suelo(t) + hm - .05, z), .038, M.alto - hm + .02 - r.uniform(0, .05), 7, (1.05, 1.0, .95, 1), 'vc', (False, True), axis=(r.uniform(-.02, .02), 1, r.uniform(-.02, .02)))
    hoja_canizo(B, M, .0, M.L, hm + .005, M.alto, .012, flojo=.022)
    N = M.nudos(0, M.L, 2.6)
    for v in (hm + .12, M.alto - .14):
        for a_, e_ in zip(N, N[1:]):
            B.tube('mp_madera', [M.en(a_, -.02, v), M.en(e_, -.02, v)], .016, seg=4, color=(1.0, .95, .9, 1))
    choca(B, M, 0, M.L, M.alto)


def e_celosia(B, ctx, M, ac):
    hm = ac.get('alto_m', 1.0)
    _paredes(B, ctx, M, ac, 0, M.L, hm - .05)
    remate(B, M, 0, M.L, hm, 'losa', None)
    n = max(1, int(M.L / 2.6 + .5))
    mat, tin = piel(ac)
    yaw = math.atan2(-M.d[1], M.d[0])
    for i in range(n + 1):
        t = min(max(M.L * i / n, .13), M.L - .13)
        x, z = M.p(t)
        B.obox(mat, (x, M.suelo(t) + hm - .01, z), (.24, M.alto - hm - .03, .24), yaw, tin, 'vc', 'frlk')
    for i in range(n):
        a_, e_ = max(M.L * i / n, .0) + .12 + (.01 if i else .13), M.L * (i + 1) / n - .12 - (.01 if i < n - 1 else .13)
        if e_ - a_ < .3:
            continue
        fr, W, U, T = M.cara(1, .045, a_, e_)
        f = fr.sub(0, M.suelo((a_ + e_) / 2) + hm, 0)
        H_ = M.alto - .05 - hm
        if M.cerca:                                           # el paño baja con la calle, como la albardilla: a nivel quedaba una rendija de luz entre los dos
            y0, y1 = M.suelo(T(0)), M.suelo(T(W))
            _calado(B, _Sesgado(fr.sub(0, y0 + hm - .004, 0), (y1 - y0) / W), W, H_ + .012, H_ / 3, M.ve[-1])
        else:
            B.box_frame('mp_hormigon', f, 0, W, 0, H_, -.09, 0, (1.3, 1.25, 1.18, 1), 'vc', 'fk')
    remate(B, M, 0, M.L, M.alto, 'losa', None, .04, GROSOR / 2)      # la losa vuela sobre un paño fino: su cara de abajo llega hasta él
    choca(B, M, 0, M.L, M.alto)


class _Sesgado:
    """Un marco cuyo suelo sube `s` metros por metro."""

    def __init__(self, fr, s):
        self.fr, self.s = fr, s

    def p(self, u, v, w=0.0):
        return self.fr.p(u, v + self.s * u, w)


def _calado(B, fr, W, H, pieza, detras, fondo=.09):
    """Celosía de rombos: la cara de delante (y la de detrás si alguien la ve) y el grueso de cada rombo."""
    nu, nv = max(1, int(W / pieza + .5)), max(1, int(H / pieza + .5))
    a, h = W / nu, H / nv
    c, r = (1.5, 1.46, 1.38, 1), .40
    for i in range(nu):
        for j in range(nv):
            x, y = a * (i + .5), h * (j + .5)
            ext = [(x - a / 2, y - h / 2), (x + a / 2, y - h / 2), (x + a / 2, y + h / 2), (x - a / 2, y + h / 2)]
            ro = [(x, y - h * r), (x + a * r, y), (x, y + h * r), (x - a * r, y)]
            for w, sg in ((0.0, 1), (-fondo, -1)) if detras else ((0.0, 1),):
                T = [(ext[0], ro[0], ro[3]), (ext[0], ext[1], ro[0]), (ext[1], ro[1], ro[0]), (ext[1], ext[2], ro[1]), (ext[2], ro[2], ro[1]), (ext[2], ext[3], ro[2]), (ext[3], ro[3], ro[2]), (ext[3], ext[0], ro[3])]
                p2 = ext + ro
                b.malla(B, 'mp_hormigon', [fr.p(*q, w) for q in p2], [tuple(p2.index(q) for q in (t if sg > 0 else t[::-1])) for t in T], p2, (1, 1, 1, 1), 'vc')
                q_ = B.bucket('mp_hormigon', 'vc', b.geo.cell_of(*(sum(fr.p(*q, w)[k] for q in p2) / 8 for k in (0, 2)))).col
                q_[-4 * 24:] = list(c) * 24
            for k in range(4):
                u, v = ro[k], ro[(k + 1) % 4]
                B.quad_uv('mp_hormigon', [fr.p(*u, 0), fr.p(*v, 0), fr.p(*v, -fondo), fr.p(*u, -fondo)], [(0, 0), (.15, 0), (.15, fondo), (0, fondo)], gris(c, .86 if k in (1, 2) else .97), 'vc')      # miran al hueco


def e_jardinera(B, ctx, M, ac):
    """Jardinera corrida de obra con seto recortado: la copa queda a la altura de la linde y por dentro lleva un alma oscura, para que no se vea al trasluz."""
    hm, g = ac.get('alto_m', 1.15), .30
    _paredes(B, ctx, M, ac, 0, M.L, hm, g=g)
    for s in (1, -1):
        for w0, w1, v0, v1, hacia in ((g, g - .09, hm, hm, (0, 1, 0)), (g - .09, g - .09, hm, hm - .08, (-M.n[0] * s, 0, -M.n[1] * s))):
            N = M.nudos(0, M.L, 2.6 if M.cerca else 9.0)
            for a_, e_ in zip(N, N[1:]):
                mira(B, 'mp_hormigon', [M.en(a_, w0 * s, v0), M.en(e_, w0 * s, v0), M.en(e_, w1 * s, v1), M.en(a_, w1 * s, v1)], [(a_, 0), (e_, 0), (e_, .09), (a_, .09)], (1.5, 1.45, 1.34, 1), hacia)
    N = M.nudos(0, M.L, 2.6 if M.cerca else 9.0)
    for a_, e_ in zip(N, N[1:]):
        B.quad_uv('mp_hormigon', [M.en(e_, -g + .09, hm - .07), M.en(a_, -g + .09, hm - .07), M.en(a_, g - .09, hm - .07), M.en(e_, g - .09, hm - .07)][::-1], [(e_, 0), (a_, 0), (a_, .4), (e_, .4)][::-1], (.42, .30, .20, 1), 'vc')
        o, c = .15, (.022, .030, .012, .95)
        if lejos(*M.p((a_ + e_) / 2)) > 32:                   # sin matas a esa distancia: el alma hace de copa
            o, c = .27, (.062, .088, .030, .95)
        h1 = M.alto - (.13 if o > .2 else .34)
        for s in (1, -1):
            mira(B, 'flat', [M.en(a_, o * s, hm - .08), M.en(e_, o * s, hm - .08), M.en(e_, o * s * .8, h1), M.en(a_, o * s * .8, h1)], [(0, 0), (1, 0), (1, 1), (0, 1)], c, (M.n[0] * s, 0, M.n[1] * s))
        mira(B, 'flat', [M.en(a_, o * .8, h1), M.en(e_, o * .8, h1), M.en(e_, -o * .8, h1), M.en(a_, -o * .8, h1)], [(0, 0), (1, 0), (1, 1), (0, 1)], gris(c, 1.5), (0, 1, 0))
    # el seto nace dentro de la tierra, sin llegar al borde, y rebosa la jardinera a un palmo de altura; cada hilera empieza y acaba en una mata cerrada
    r, antes = b.azar('seto', M.clave), None
    esc = (M.alto - hm + .07) / 1.13
    n = max(1, int(M.L / (.97 * esc) + .5))
    yaw = math.atan2(-M.d[1], M.d[0])
    for i in range(n):
        t = M.L * (i + .5) / n
        if lejos(*M.p(t)) > 32:
            continue
        x, z = M.p(t, r.uniform(-.015, .015))
        antes = 'mp_seto_bajo_fin' if i in (0, n - 1) else r.choice([q for q in ('mp_seto_bajo', 'mp_seto_bajo_b', 'mp_seto_bajo_c') if q != antes])
        ctx.prop(antes, x, z, yaw + (math.pi if r.random() < .5 else 0) + r.uniform(-.03, .03), y=M.suelo(t) + hm - .07, escala=esc * r.uniform(.97, 1.04))
    choca(B, M, 0, M.L, M.alto, g=g)


def e_marfil(B, ctx, M, ac):
    hm = .55
    _paredes(B, ctx, M, dict(ac, zoc=None), 0, M.L, hm - .05)
    remate(B, M, 0, M.L, hm, 'losa', None)
    if lejos(*M.p(M.L / 2)) < 16:
        barrotes(B, M, 0, M.L, hm, M.alto, 0, '#dfe0dc', sep=.19, postes=2.0, pletinas=(.05, .95), lado=.015)
    choca(B, M, 0, M.L, M.alto)


ESTILO = dict(bloque=e_obra, enf=e_obra, desc=e_obra, reja=e_reja, canizo=e_canizo, celosia=e_celosia, jardinera=e_jardinera, marfil=e_marfil)


def valla_obra(B, ctx, M, clave):
    """Cerramiento de obra: chapa ondulada entre perfiles, con puntales y dados de hormigón por dentro. Es el `muro` del trazado en mitad de la calle."""
    r = b.azar('valla', clave)
    n = max(1, int(M.L / 1.06 + .5))
    yaw = math.atan2(-M.d[1], M.d[0])
    base_ = r.choice((('#70403c', '#6a3a38', '#7a4a44', '#8d9193'), ('#8d9193', '#9aa0a2', '#a7abac', '#6a3a38')))
    for i in range(n):
        a_, e_ = M.L * i / n - (.03 if i else .014), M.L * (i + 1) / n + .03 * (i < n - 1)                     # la primera monta sobre el tramo de al lado: a hueso quedaba una raya de luz
        w, c, k = (.006 if i % 2 else -.006 if i else -.012) + r.uniform(-.0015, .0015) * (i > 0), r.choice(base_), r.uniform(.88, 1.05)      # una por delante y otra por detrás: en el solape no parpadean
        y0, y1 = (-.02 if r.random() < .7 else .03), M.alto
        col = P.tinte('mp_ondulada', c, k)
        gal = (*[min(1.0, v) for v in P.tinte('mp_ondulada', '#8f9597', k)[:3]], 1)
        for s, cc in ((1, col), (-1, gal)):
            lienzo(B, M, s, a_, e_, y0, y1, 'mp_ondulada', cc, (w + .004) * s if s > 0 else -(w - .004), alto=.7, fuerza=.55, churre=.20, clave=(clave, i), paso=.6)
        mira(B, 'flat', [M.en(a_, w + .004, y1), M.en(e_, w + .004, y1), M.en(e_, w - .004, y1), M.en(a_, w - .004, y1)], [(0, 0), (1, 0), (1, 1), (0, 1)], (.20, .20, .20, .6), (0, 1, 0))
        for t, sg in ((a_, -1), (e_, 1)):                     # los cantos: sin ellos, de refilón, por el filo de cada chapa se veía la calle de detrás
            mira(B, 'flat', [M.en(t, w - .004, y0), M.en(t, w + .004, y0), M.en(t, w + .004, y1), M.en(t, w - .004, y1)], [(0, 0), (1, 0), (1, 1), (0, 1)], (*[v * .30 for v in col[:3]], .6), (M.d[0] * sg, 0, M.d[1] * sg))
    g = K.liso('#70767a', .5)
    for v in (.42, 1.45, M.alto - .18):
        B.tube('flat', [M.en(0, -.045, v), M.en(M.L, -.045, v)], .024, seg=4, color=g, smooth=False)
    m = max(2, int(M.L / 2.2 + .5) + 1)
    for i in range(m):
        t = .05 + (M.L - .1) * i / (m - 1)
        x, z = M.p(t, -.085)
        y = M.suelo(t)
        B.obox('flat', (x, y - .1, z), (.07, M.alto + .06, .05), yaw, g, 'vc', 'frlkt')
        M.macho[-1].append((t - .05, t + .05))
        q = M.en(t, -.95, .30)
        B.tube('flat', [M.en(t, -.10, 1.75), q], .022, seg=5, color=g)
        X, Z = M.p(t, -.98)
        B.obox('mp_hormigon', (X, float(ctx.suelo(X, Z)) - .05, Z), (.50, .42, .50), yaw + r.uniform(-.15, .15), (1.15, 1.12, 1.05, 1), 'vc', 'frlkt')
        B.collider_obox([X, float(ctx.suelo(X, Z)) - .05, Z], [.50, .42, .50], yaw, 'concrete')
    fr, W, U, T = M.cara(1, .014)
    u, k = W * r.uniform(.25, .4), 0
    firma = any(l > 0 and _en_linea(M, p, .45) is not None for p, l, *_ in PINTADAS)      # donde hay pintada, un papel y apartado
    for nom, an in r.sample((('full_a', .30), ('full_b', .30), ('restes', .8), ('adhesius', .5), ('full_a', .28)), 1 if firma else 3):
        u = .6 if firma else u
        K.calca(B, nom, fr, u, M.suelo(T(u)) + 1.45 + r.uniform(-.1, .1), .002, an, giro=r.uniform(-.06, .06), fuerza=.95)
        u += an * .6 + r.uniform(.5, 1.0)
        k += 1
        if u > W - .6:
            break
    pinta(B, M, w=.016)
    choca(B, M, 0, M.L, M.alto, g=.05, sup='metal')


def vejez(B, M, ac):
    """Humedades, regueros y fisuras sueltos: dos o tres calcas por paño, distintas en cada cara."""
    h = M.alto if ac['e'] in ('enf', 'desc', 'bloque') else ac.get('alto_m', .8 if ac['e'] == 'canizo' else 1.05)
    w = GROSOR / 2 + (.020 if ac.get('zoc') and ac['e'] != 'desc' else .002)
    for lado in (1, -1):
        if not M.ve[lado]:
            continue
        r = b.azar('vejez', M.clave, lado)
        fr, W, U, T = M.cara(lado, GROSOR / 2)
        x = r.uniform(.6, 2.0)
        while x < W - 1.1:
            y = M.suelo(T(x))
            q = r.random()
            if q < .40 and not ac.get('zoc'):
                an = min(r.uniform(1.4, 2.4), 2 * (W - x), 2 * x)
                K.calca(B, 'humitat', fr, x, y + an * .135, .004, an, fuerza=r.uniform(.55, .95), espejo=r.random() < .5, trozo=0)
            elif q < .75:
                an = min(r.uniform(1.6, 3.2), 2 * (W - x), 2 * x)
                al = min(h * .55, an * .30)
                K.calca(B, r.choice(('xorro_a', 'xorro_b', 'xorro_ampit')), fr, x, y + h - .07 - al / 2, .004, an, al, r.uniform(.55, .95), espejo=r.random() < .5, trozo=0)
            elif q < .88 and h > 1.5:
                K.calca(B, 'esquerda_a', fr, x, y + r.uniform(.8, h - .4), .004, r.uniform(.9, 1.6), fuerza=.8, giro=r.uniform(-.5, 1.4), trozo=0)
            elif h > 1.5:
                K.calca(B, 'humitat', fr, x, y + .30, .004, r.uniform(1.1, 1.7), .66, r.uniform(.45, .75), trozo=0)
            x += r.uniform(1.3, 3.4)
        if ac.get('zoc'):
            for x in (W * r.uniform(.1, .5), W * r.uniform(.5, .9)):
                K.calca(B, 'esquitx', fr, x, M.suelo(T(x)) + .13, w + .004, min(1.9, W * .2), .26, r.uniform(.5, .9), trozo=0)


# ------------------------------------------------------------------------------------------------ esquinas, pasos y lo demás
# qué hay en cada hueco: (centro, tipo). 'hojas': cancela de dos hojas abierta; 'brecha': muro caído; 'caida': una hoja en el suelo; 'pilares': nada más
PASOS = [
    ((16.0, -51.4), 'hojas', '#6b3a36'), ((-38.6, -43.0), 'brecha', None), ((-32.0, -31.0), 'caida', '#4a4f4c'), ((-26.4, -51.6), 'brecha', None), ((-10.0, -51.6), 'pilares', None), ((-11.8, -60.4), 'pilares', None),
    ((-43.0, 37.0), 'hojas', '#3c4a44'), ((-22.0, 22.0), 'caida', '#1d1f20'), ((3.4, 25.4), 'hojas', '#4a7377'), ((-19.6, 34.0), 'pilares', None), ((5.4, 35.5), 'hojas', '#4a7377'), ((56.0, -30.3), 'hojas', '#5b6a6d'),
]


def _paso(p):
    return min(PASOS, key=lambda q: math.dist(q[0], p))


def _esquina_jardinera(B, ctx, p, u, v, ac, g=.30):
    """Donde una jardinera dobla, las dos caras de fuera no se tocan: una esquina redonda entre ellas y su tapa, sin la raja negra que quedaba."""
    if abs(u[0] * v[1] - u[1] * v[0]) < .03:
        return
    f = (-(u[0] + v[0]), -(u[1] + v[1]))                       # hacia fuera del codo
    lado = lambda q: max(((-q[1], q[0]), (q[1], -q[0])), key=lambda n: n[0] * f[0] + n[1] * f[1])  # noqa: E731
    a0, a1 = (math.atan2(n[1], n[0]) for n in (lado(u), lado(v)))
    a1 = a0 + (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    m, hm = max(2, int(abs(a1 - a0) / .16 + .5)), ac.get('alto_m', 1.15)
    mat, tin = piel(ac)
    P_ = [(p[0] + g * math.cos(a0 + (a1 - a0) * i / m), p[1] + g * math.sin(a0 + (a1 - a0) * i / m)) for i in range(m + 1)]
    Y = [float(ctx.suelo(*q)) for q in P_]
    for i in range(m):
        (x0, z0), (x1, z1) = P_[i], P_[i + 1]
        n = (x0 + x1 - 2 * p[0], 0, z0 + z1 - 2 * p[1])
        for v0, v1, k0, k1 in ((-.01, .40, .62, .20), (.40, hm, .20, .10)):
            Q, uv, C_ = [(x0, Y[i] + v0, z0), (x1, Y[i + 1] + v0, z1), (x1, Y[i + 1] + v1, z1), (x0, Y[i] + v1, z0)], [(.1 * i, v0), (.1 * i + .1, v0), (.1 * i + .1, v1), (.1 * i, v1)], [P.suciedad(tin, k) for k in (k0, k0, k1, k1)]
            if np.dot(np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0])), n) < 0:
                Q, uv, C_ = Q[::-1], uv[::-1], C_[::-1]
            P.degradado(B, mat, Q, uv, C_, 'vc')
        y = float(ctx.suelo(*p)) + hm
        mira(B, 'mp_hormigon', [(p[0], y, p[1]), (x0, Y[i] + hm, z0), (x1, Y[i + 1] + hm, z1)], [(0, 0), (.1, .3), (.2, .3)], (1.5, 1.45, 1.34, 1), (0, 1, 0))


def pilar(B, ctx, x, z, yaw, alto, ac, lado=.34, tapa=True):
    y = float(ctx.suelo(x, z))
    e = 'desc' if ac.get('desc') else ac['e']
    bl = e in ('bloque', 'canizo')
    mat, tin = ('mp_bloque', (.98, .97, .95, 1)) if bl else piel(ac)
    h = alto - (.06 if tapa else 0)
    c, s_, o = math.cos(yaw), math.sin(yaw), lado / 2
    r = b.azar('pilar', round(x, 1), round(z, 1))
    for n, t in (((c, -s_), (s_, c)), ((-c, s_), (-s_, -c)), ((s_, c), (-c, s_)), ((-s_, -c), (c, -s_))):
        f = lambda u, v: (x + n[0] * o + t[0] * u, y + v, z + n[1] * o + t[1] * u)  # noqa: E731,B023
        for v0, v1, k0, k1 in ((-.3, .55, r.uniform(.45, .75), .12), (.55, h, .12, r.uniform(.05, .25))):
            Q, uv = [f(-o, v0), f(o, v0), f(o, v1), f(-o, v1)], [(0, v0), (lado, v0), (lado, v1), (0, v1)]
            C_ = [P.suciedad(tin, k) for k in (k0, k0, k1, k1)]
            if np.dot(np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0])), (n[0], 0, n[1])) < 0:
                Q, uv, C_ = Q[::-1], uv[::-1], C_[::-1]
            P.degradado(B, mat, Q, uv, C_, 'vc')
    if tapa:
        B.obox('mp_hormigon', (x, y + h, z), (lado + .08, .06, lado + .08), yaw, (1.6, 1.54, 1.42, 1), 'vc', 'frlktb')
    B.collider_obox([x, y - .3, z], [lado, alto + .3, lado], yaw, 'concrete')


def _hoja(B, ctx, p, d, an, alto, col, tumbada=False):
    """Hoja de cancela de hierro. p: gozne; d: hacia dónde se tiende. Tumbada: en el suelo, desde p."""
    L = math.hypot(*d)
    d = (d[0] / L, d[1] / L)
    c = K.liso(col, .5)
    if tumbada:
        y = [float(ctx.suelo(p[0] + d[0] * an * s + d[1] * alto * t, p[1] + d[1] * an * s - d[0] * alto * t)) for s, t in ((0, 0), (1, 0), (0, 1))]
        fr = b.Frame((p[0], y[0] + .035, p[1]), b.geo.v_norm((d[0], (y[1] - y[0]) / an, d[1])), b.geo.v_norm((d[1], (y[2] - y[0]) / alto, -d[0])), (0, 1, 0))
    else:
        fr = b.Frame((p[0], float(ctx.suelo(p[0] + d[0] * an / 2, p[1] + d[1] * an / 2)) + .06, p[1]), (d[0], 0, d[1]), (0, 1, 0), (-d[1], 0, d[0]))
    for u0, u1, v0, v1 in ((0, .045, 0, alto), (an - .045, an, 0, alto), (.045, an - .045, 0, .045), (.045, an - .045, alto - .045, alto), (.045, an - .045, alto * .40, alto * .40 + .035)):
        B.box_frame('flat', fr, u0, u1, v0, v1, -.02, .02, c, 'vc', 'fkltrb')
    B.box_frame('mp_metal_pintado', fr, .045, an - .045, .045, alto * .40, -.006, .006, K.pint(col, .9), 'vc', 'fk')      # chapa en el tercio de abajo
    n = max(2, int(an / .125))
    for i in range(1, n):
        u = an * i / n
        B.box_frame('flat', fr, u - .007, u + .007, alto * .40 + .035, alto - .045, -.007, .007, c, 'vc', 'fkrl')
    if not tumbada:
        B.collider_obox([p[0] + d[0] * an / 2, fr.O[1], p[1] + d[1] * an / 2], [an, alto, .05], math.atan2(-d[1], d[0]), 'metal')


def _escombro(B, ctx, p, r, n, radio=.9):
    """Bloques sueltos al pie de una brecha: sin pisarse, y de hormigón liso (con la textura del muro, la junta de mortero cruzaba cada bloque por la mitad)."""
    hechos = []
    for _ in range(n):
        L, h, g = r.choice(((.39, .18, .19), (.19, .18, .19), (.28, .12, .17), (.16, .10, .12)))
        for _ in range(12):
            a, q = r.uniform(0, 6.28), radio * math.sqrt(r.random())
            x, z = p[0] + q * math.cos(a), p[1] + q * math.sin(a)
            if all(math.hypot(x - o[0], z - o[1]) > math.hypot(L, g) / 2 + o[2] for o in hechos):
                break
        else:
            continue
        hechos.append((x, z, math.hypot(L, g) / 2))
        k = r.uniform(.72, 1.02)
        B.obox('mp_hormigon', (x, float(ctx.suelo(x, z)) - r.uniform(.01, .05), z), (L, h, g), r.uniform(0, 6.28), (k * 1.08, k * 1.06, k * 1.01, 1), 'vc', 'frlkt')


def construir(B, ctx):
    if getattr(ctx, 'solo_desgaste', False):
        return
    n0 = B.tri_count
    abre = [[tuple(v[:2]) for v in p['poli']] for p in de('hueco') + de('puerta')]
    casas = [[tuple(v[:2]) for v in p['poli']] for p in de('edificio') + de('macizo') if p['alto'] >= LINDE]
    salas = [[tuple(v[:2]) for v in p['poli']] for p in de('sala')]

    def que(p):
        if min(_borde(q, *p) for q in abre) < .30:
            k = _paso(p)
            return 'brecha' if math.dist(k[0], p) < 2.6 and k[1] == 'brecha' else 'hueco'
        return 'casa' if min(_borde(q, *p) for q in casas) < .48 else ''
    puntas, medida, lista = [], [0.0, 0.0], []
    del HECHAS[:]
    for a, e, c, d, q in tramos() + [((x0, z0), (x1, z1), None, 0.0, ac) for x0, z0, x1, z1, _, ac in CIERRES]:
        if not any(_dist(a, e, *p) < .5 for p in QUITA):
            L = math.dist(a, e)
            lista.append((a, e, d, acabado(a, e, q, c) if c else q, [que(a), que(e)], ((e[0] - a[0]) / L, (e[1] - a[1]) / L)))
    todas = [(p, v) for a, e, _, _, _, u in lista for p, v in ((a, u), (e, (-u[0], -u[1])))]

    def alarga(p, v, f, ac, d):
        """Cuánto se pasa el muro de su punta. Dentro del pilar de un paso se queda 3 cm corto, y dos tapias que siguen rectas se tocan sin pisarse: si no, sus caras parpadean."""
        if f in ('casa', 'brecha'):
            return .34 if f == 'casa' else 0
        if f:
            return -.03 if d <= 24 else 0
        for q, o in todas:
            if q is not p and math.dist(q, p) < .5 and v[0] * o[0] + v[1] * o[1] < -.9 and abs(v[0] * o[1] - v[1] * o[0]) <= .22:
                if ac['e'] == 'jardinera' and abs(v[0] * o[1] - v[1] * o[0]) > .03:      # dobla un poco: se encuentran a medio camino y la esquina tapa la raja
                    return ((q[0] - p[0]) * -v[0] + (q[1] - p[1]) * -v[1]) / 2 + .002
                return max(-.2, ((q[0] - p[0]) * -v[0] + (q[1] - p[1]) * -v[1]) / 2) + .045 * abs(v[0] * o[1] - v[1] * o[0]) + .001
        if ac['e'] == 'jardinera' and any(q is not p and math.dist(q, p) < .02 for q, _ in todas):
            return 0                                          # dobla: la esquina la redondea _esquina_jardinera
        return .15 if ac['e'] == 'jardinera' else .075      # algo menos que el medio grueso: la punta no asoma a ras de la otra cara del muro en el que muere
    for a, e, d, ac, f, u in lista:
        s0, s1 = alarga(a, u, f[0], ac, d), alarga(e, (-u[0], -u[1]), f[1], ac, d)
        A_, E_ = (a[0] - u[0] * s0, a[1] - u[1] * s0), (e[0] + u[0] * s1, e[1] + u[1] * s1)
        M = Muro(ctx, A_, E_, LINDE, d < 15)
        M.fin = f
        if not M.cerca:
            ac = dict(ac, pil=0)
        if ac['e'] == 'marfil' and d < 5:                    # la esquina que tapa la base B tiene que cortar la vista de verdad
            ac = dict(ac, e='enf', zoc='tirolesa', rem='losa', pil=0)
        if d > 30 and ac['e'] not in ('enf', 'bloque') or ac['e'] == 'celosia' and d > 3:
            ac = dict(ac, e='enf', zoc=None, rem='losa', pil=0)
        ESTILO[ac['e']](B, ctx, M, ac)
        medida[0 if d < 15 else 1] += M.L
        puntas += [(a, f[0], u, ac, d), (e, f[1], (-u[0], -u[1]), ac, d)]
        if ac['e'] in ('bloque', 'enf', 'desc', 'canizo', 'reja'):
            pinta(B, M, w=GROSOR / 2 + (.016 if ac.get('zoc') else 0))
        if M.cerca and ac['e'] in ('enf', 'desc', 'bloque', 'canizo', 'reja'):
            vejez(B, M, ac)
    n1 = B.tri_count
    # pilares: a los lados de los pasos y donde se encuentran dos tapias que no siguen rectas
    hechos = []
    for i, (p, f, u, ac, d) in enumerate(puntas):
        if d > 24 or any(math.dist(p, q) < .6 for q in hechos):
            continue
        yaw = math.atan2(-u[1], u[0])
        if f == 'hueco':
            pilar(B, ctx, p[0] + u[0] * .17, p[1] + u[1] * .17, yaw, LINDE + .06, ac)
            hechos.append(p)
            continue
        if f:
            continue
        otros = [q for j, q in enumerate(puntas) if j != i and math.dist(q[0], p) < .5]
        if otros and all(q[3]['e'] in ('marfil', 'jardinera') for q in otros + [puntas[i]]):
            if ac['e'] == otros[0][3]['e'] == 'jardinera' and d < 15 and math.dist(otros[0][0], p) < .1:
                _esquina_jardinera(B, ctx, ((p[0] + otros[0][0][0]) / 2, (p[1] + otros[0][0][1]) / 2), u, otros[0][2], ac)
                hechos.append(p)
            continue
        if any(abs(u[0] * q[2][1] - u[1] * q[2][0]) > .22 or q[3] is not ac for q in otros):
            pilar(B, ctx, *p, yaw, LINDE + .04, ac, .60 if ac['e'] == 'jardinera' else .30)
            hechos.append(p)
    # cancelas
    for p, tipo, col in PASOS:
        h = min(de('hueco'), key=lambda q: math.dist(np.mean([v[:2] for v in q['poli']], 0), p))
        c = np.mean([v[:2] for v in h['poli']], 0)
        if math.dist(c, p) > 2.5:
            continue
        r = b.azar('paso', p)
        q = sorted([x for x in puntas if x[1] in ('hueco', 'brecha') and math.dist(x[0], c) < 3.4], key=lambda x: math.dist(x[0], c))[:2]
        if len(q) < 2:
            continue
        (a, _, ua, *_), (e, _, ue, *_) = q
        an = math.dist(a, e)
        n = (-(e[1] - a[1]) / an, (e[0] - a[0]) / an)
        pat = [[tuple(v[:2]) for v in z['poli']] for z in de('patio')]
        m = ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)
        dentro = [s for s in (1, -1) if any(_dentro(z, m[0] + n[0] * s * 2.2, m[1] + n[1] * s * 2.2) for z in pat)]
        s = dentro[0] if dentro else 1
        n = (n[0] * s, n[1] * s)
        if tipo == 'hojas':                                   # abiertas hacia dentro, algo pasadas de la escuadra
            for (g, ug) in ((a, ua), (e, ue)):
                k = r.uniform(.10, .30)
                _hoja(B, ctx, (g[0] + n[0] * .12, g[1] + n[1] * .12), (n[0] + ug[0] * k, n[1] + ug[1] * k), an / 2 - .04, 2.0, col)
        elif tipo == 'caida':
            _hoja(B, ctx, (a[0] + ua[0] * 1.3 + n[0] * .35, a[1] + ua[1] * 1.3 + n[1] * .35), (-ua[0] * .2 + n[0], -ua[1] * .2 + n[1]), an / 2, 1.9, col, True)
        elif tipo == 'brecha':
            for g, ug in ((a, ua), (e, ue)):
                _escombro(B, ctx, (g[0] + ug[0] * .25 + n[0] * .6, g[1] + ug[1] * .25 + n[1] * .6), r, 7)
                _escombro(B, ctx, (g[0] + ug[0] * .3 - n[0] * .45, g[1] + ug[1] * .3 - n[1] * .45), r, 3, .35)
    # puertas que atraviesan una linde: dintel por encima de 2,2
    for p in de('puerta'):
        z = [tuple(v[:2]) for v in p['poli']]
        q = [x for x in puntas if x[1] == 'hueco' and _borde(z, *x[0]) < .35]
        for i, x in enumerate(q):
            for y in q[i + 1:]:
                an = math.dist(x[0], y[0])
                if 1.2 < an < 3.6 and x[2][0] * y[2][0] + x[2][1] * y[2][1] < -.9 and (y[0][0] - x[0][0]) * x[2][0] + (y[0][1] - x[0][1]) * x[2][1] < 0 and abs(x[2][0] * (y[0][1] - x[0][1]) - x[2][1] * (y[0][0] - x[0][0])) < .2 * an:
                    M = Muro(ctx, x[0], y[0], LINDE)
                    for lado in (1, -1):
                        lienzo(B, M, lado, -.05, an + .05, p['alto'], p['alto'] + .26, *(piel(x[3]) if x[3].get('e') != 'bloque' else ('mp_enfoscado', K.enf('#e3d8c2'))), alto=.01, fuerza=0, clave='dintel')
                    mira(B, 'mp_enfoscado', [M.en(0, -.09, p['alto']), M.en(an, -.09, p['alto']), M.en(an, .09, p['alto']), M.en(0, .09, p['alto'])], [(0, 0), (an, 0), (an, .18), (0, .18)], K.enf('#b9b2a4'), (0, -1, 0))
                    remate(B, M, -.06, an + .06, p['alto'] + .31, 'losa', None)
    # muros del trazado en la calle: cerramientos de obra
    for i, p in enumerate(de('muro')):
        q = [tuple(v[:2]) for v in p['poli']]
        c = tuple(np.mean(q, 0))
        if any(_dentro(s, *c) for s in salas):
            continue
        l = [math.dist(q[k], q[(k + 1) % 4]) for k in range(4)]
        k = 0 if l[0] < l[1] else 1                           # los dos lados cortos dan el eje
        m0, m1 = (tuple((q[j][t] + q[(j + 1) % 4][t]) / 2 for t in (0, 1)) for j in (k, k + 2))
        if lejos(m0[0] - 1, m0[1]) > lejos(m0[0] + 1, m0[1]):
            m0, m1 = m1, m0
        M = Muro(ctx, m0, m1, p['alto'])
        if abs(p['alto'] - LINDE) < .06:                      # los de la altura de una linde son tapias de obra, no chapa
            ac = dict(e='desc', c='#ecdcc0', rem='ladrillo') if c[0] < 0 else dict(e='enf', c='#d9bfa6', zoc='tirolesa', rem='losa', pil=3.4)
            ESTILO[ac['e']](B, ctx, M, ac)
            pinta(B, M, w=GROSOR / 2 + (.016 if ac.get('zoc') else 0))
            vejez(B, M, ac)
            continue
        valla_obra(B, ctx, M, i)
    # arriates: bajos, con su cierre para que no se salten
    for x0, z0, x1, z1, alto in ARRIATES:
        M = Muro(ctx, (x0, z0), (x1, z1), alto)
        ac = dict(e='enf', c='#e9dcc6', zoc=None, rem='ladrillo', pil=0)
        _paredes(B, ctx, M, ac, 0, M.L, alto - .06)
        remate(B, M, 0, M.L, alto, 'ladrillo', None)
        choca(B, M, 0, M.L, alto)
        r = b.azar('arriate', x0, z0)
        t = .5
        while t < M.L - .3:
            x, z = M.p(t, r.uniform(.45, .75) * (1 if lejos(*M.p(t, .8)) >= 0 and not any(_dentro(w, *M.p(t, .6)) for w in [[tuple(v[:2]) for v in k['poli']] for k in de('patio')]) else -1))
            ctx.prop(r.choice(('mp_lentisco', 'mp_mata_seca', 'mp_lentisco', 'mp_planta_baja')), x, z, r.uniform(0, 6.28), escala=r.uniform(.55, .85))
            t += r.uniform(1.0, 1.9)
    for x, z, lado, alto, ac, yaw in MACHONES:
        pilar(B, ctx, x, z, yaw, alto, ac, lado)
    canizo_caido(B, ctx)
    print(f'[tapias] {medida[0]:.0f} m cerca y {medida[1]:.0f} m lejos · {n1 - n0} triángulos en lindes, {B.tri_count - n0} en total')


def canizo_caido(B, ctx):
    """Lo que se llevó el levante: dos paños de cañizo tirados, uno en el pinar y otro en el solar, ondulados y a ras de suelo."""
    for clave, x, z, a, L, H in (('pinar', -39.2, 33.0, 1.35, 4.2, 1.5), ('solar', -33.6, -40.5, .5, 3.4, 1.5)):
        r = b.azar('caido', clave)
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        n, m = 9, 4
        f = [r.uniform(0, 6.28) for _ in range(3)]

        def en(i, j):
            s, t = L * i / n, H * j / m
            q = (x + u[0] * s + v[0] * t + .05 * math.sin(s * 1.7 + f[0]), z + u[1] * s + v[1] * t + .06 * math.sin(t * 2 + f[1]))
            h = .02 + .07 * (1 + math.sin(s * 2.1 + f[2] + t * .8)) + (.34 * max(0, s / L - .72) / .28 * (1 if clave == 'pinar' else .6)) * (.4 + .6 * t / H)
            return (q[0], float(ctx.suelo(*q)) + h, q[1]), (s, t)
        for i in range(n):
            k = r.uniform(.80, 1.0)
            for j in range(m):
                Q = [en(i, j), en(i + 1, j), en(i + 1, j + 1), en(i, j + 1)]
                P_, uv = [q[0] for q in Q], [q[1] for q in Q]
                mira(B, 'mp_canizo', P_, uv, (k, k * .98, k * .95, 1), (0, 1, 0))
                mira(B, 'mp_canizo', [(p[0], p[1] - .012, p[2]) for p in P_], uv, (k * .6, k * .6, k * .6, 1), (0, -1, 0))
