"""Lo que convierte el barrio en un escenario: salidas, coberturas, sitios de paso, cierres, salas de reflejos, sondas, cámaras y minimapa.

Va el último de la lista: lee lo que han montado los demás. Todo sale del trazado probado (ja_plano.py); aquí no se decide dónde va nada.

  cierre del límite   lo levanta el motor alrededor de `play.poly` (gameplay.js, muroPoligono): para a la gente, no a las balas, y entra en la malla de navegación
  CORTES              barreras de obra por fuera del límite donde la pared invisible no tenía nada a la vista que la explicara (las demás, en ja_objetos.CORTES)
  tapas()             hilos invisibles encima de tapias, setos, puestos y tejados bajos: un cuerpo no cabe entre ellos; una bala o una granada, sí. Setos y puestos
                      llevan además una pared «cierre» por su canto: entre los hilos hay puntos en los que se equilibran, y quien se encaramaba justo ahí no salía
"""
import math
import os
import subprocess
import sys

import numpy as np

from . import base as b
from . import ja_plano as P

CAJA = (-56.0, -68.0, 69.0, 48.4)                          # lo jugable
MINIMAPA = (-69.0, -85.0, 82.0, 66.0)                      # cuadrado, con 13 m de margen como poco a cada lado
# por fuera del límite, a 70 cm: final de la avenida norte, chaflán de la avenida, paso de detrás de la oficina, un hueco en la línea del sur, sur del pinar, las dos bocas de Conca
CORTES = [[(18.5, -67.9), (20.6, -64.2), (23.3, -57.3)], [(49.25, 11.3), (51.3, 14.0), (51.3, 18.7)], [(6.5, 39.2), (4.75, 39.55)], [(3.0, 44.75), (1.0, 44.7)], [(26.7, 31.95), (28.0, 31.98)], [(-34.9, 46.6), (-41.1, 47.8)],
          [(-46.0, 48.75), (-44.7, 48.7)], [(-51.4, 12.3), (-44.7, 12.3)], [(-49.9, -28.75), (-44.6, -28.75)], [(-44.25, -28.9), (-44.25, -26.5)]]


# ------------------------------------------------------------------------------------------------ razones a la vista
def cortes(ctx):
    """Barreras de plástico en línea, por remesas de color, como las de ja_objetos."""
    from . import ja_objetos as O
    n = 0
    estorba = [(q['pos'][0], q['pos'][2]) for q in ctx.props if q.get('id') != 'mp_barrera_plastico' and not q.get('nocol')]
    for L in CORTES:
        for p, q in zip(L, L[1:]):
            d = math.dist(p, q)
            m = max(1, round(d / 1.27))
            r = b.azar('juego', p)
            c = r.randrange(4)
            for k in range(m):
                if r.random() < .42:
                    c = (c + r.choice((1, 2, 3))) % 4
                x, z = (p[i] + (q[i] - p[i]) * (k + .5) / m for i in (0, 1))
                if any(math.dist((x, z), e) < .5 for e in estorba):
                    continue
                g = -math.atan2(q[1] - p[1], q[0] - p[0]) + r.gauss(0, .035) + (math.pi if r.random() < .5 else 0)
                n += bool(ctx.prop('mp_barrera_plastico', x, z, g, y=float(ctx.suelo(x, z)), apoyo=(.44, 1.1), color=O.BARRERA[c], noshoot=True))
    return n


# ------------------------------------------------------------------------------------------------ lo que cubre, que pare las balas
def paran(B):
    """Un mueble hecho con «flat» solo para el cuerpo: las balas y la vista de los bots lo atraviesan (NO_SHOOT, World.js). Donde el trazado cuenta con él para cubrirse
    (el mostrador, la estantería, el tabique de los bajos), su caja de colisión para también las balas."""
    n = 0
    salas = [p['poli'] for p in P.de_tipo('sala')]
    for p in P.de_tipo('pieza', 'muro', base=False):
        q = np.array(p['poli'], float)
        m = q.mean(0)
        if p['alto'] < .9 or not any(P.dentro(s, *m) for s in salas):
            continue
        u = q[1] - q[0]
        L = math.hypot(*u)
        u /= L
        w, F = np.array((-u[1], u[0])), math.dist(q[1], q[2])
        for c in B.colliders:
            if c['shoot'] or not c['solid']:
                continue
            V = _planta(c)
            d = V[:, :2] - m
            if (np.abs(d @ u) < L / 2 + .25).all() and (np.abs(d @ w) < F / 2 + .25).all() and np.ptp(V[:, 2]) > .6:
                c['shoot'] = True
                n += 1
    return n


def _planta(c):
    """Los puntos de una colisión como (x, z, y)."""
    if c['kind'] == 'tris':
        V = np.array(c['tris'], float).reshape(-1, 3)
        return V[:, [0, 2, 1]]
    if c['kind'] == 'box':
        a, e = np.array(c['min'], float), np.array(c['max'], float)
    else:
        (x, y, z), (sx, sy, sz), g = c['center'], c['size'], c['yaw']
        co, se = math.cos(g), math.sin(g)
        return np.array([(x + i * co + k * se, z - i * se + k * co, y + h) for i in (-sx / 2, sx / 2) for k in (-sz / 2, sz / 2) for h in (0, sy)])
    return np.array([(x, z, y) for x in (a[0], e[0]) for z in (a[2], e[2]) for y in (a[1], e[1])])


# ------------------------------------------------------------------------------------------------ tapas: encima de qué no se anda
CADA, VUELO = .50, .08                                     # encima de un muro, dos filas a 8 cm por fuera de sus caras: el cuerpo (68 cm) ni pasa ni se apoya en la albardilla
MALLA = .52                                                # entre hilos de una superficie, al tresbolillo: no cabe un cuerpo en ningún hueco


class Hilos:
    """Triángulos de pie, de 1 cm de ancho: sin nada que pisar ni a lo que encaramarse."""

    def __init__(s):
        s.V, s.T = [], []

    def pon(s, x, z, y0, y1, g=(.01, 0.0)):
        k = len(s.V)
        s.V += [(x, y0, z), (x, y1, z), (x + g[0], y1, z + g[1])]
        s.T.append((k, k + 1, k + 2))

    def muro(s, a, e, y, medio):
        """Por encima de un muro de a hasta e, al tresbolillo a sus dos lados; y(t) → (de, a) con t de 0 a 1; medio: la mitad de su grueso."""
        L = math.dist(a, e)
        m = max(1, math.ceil(L / CADA - 1e-6))
        u = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
        g = (.01, 0.0) if abs(u[0]) >= abs(u[1]) else (0.0, .01)
        for w in (medio + VUELO, -medio - VUELO):
            for i in range(m + 1 + (w < 0)):
                t = min(1.0, max(0.0, (i - .5 * (w < 0)) / m))
                s.pon(a[0] + (e[0] - a[0]) * t - u[1] * w, a[1] + (e[1] - a[1]) * t + u[0] * w, *y(t), g)

    def manto(s, poli, y, banda=None, margen=.06, fuera=None):
        """Sobre un polígono, al tresbolillo; con `banda`, solo lo que queda a menos de esos metros del borde; con `fuera`, solo lo que cae fuera de ese otro. y(x, z) → (de, a)."""
        Q = np.array(poli, float)
        u = Q[1] - Q[0]
        u /= math.hypot(*u)
        w = np.array((-u[1], u[0]))
        S, W = (Q - Q[0]) @ u, (Q - Q[0]) @ w
        h = MALLA * .866
        nw, nu = max(1, math.ceil((W.max() - W.min() - 2 * margen) / h)), max(1, math.ceil((S.max() - S.min() - 2 * margen) / MALLA))
        for j in range(nw + 1):
            t = W.min() + margen + (W.max() - W.min() - 2 * margen) * j / nw
            for i in range(nu + 1 + j % 2):
                v = S.min() + margen + (S.max() - S.min() - 2 * margen) * min(1.0, max(0.0, (i - .5 * (j % 2)) / nu))
                x, z = Q[0] + u * v + w * t
                if len(poli) != 4 and not P.dentro(poli, x, z):
                    continue
                if fuera is not None and P.dentro(fuera, x, z):
                    continue
                if banda and min(_al_lado(x, z, Q[k - 1], Q[k]) for k in range(len(Q))) > banda:
                    continue
                s.pon(float(x), float(z), *y(float(x), float(z)))

    def cierra(s, B):
        b.col_tris(B, s.V, s.T, 'concrete')
        return len(s.T)


def _canto(B, L, y0, y1):
    """Pared «cierre» (CollisionWorld: solo para quien anda o trepa; balas, granadas y armas que caen la atraviesan) por la línea L [(x, z)…], de y0 a y1."""
    V, T = [], []
    for (x0, z0), (x1, z1) in zip(L, L[1:]):
        m = max(1, math.ceil(math.dist((x0, z0), (x1, z1)) / 3.0))
        for i in range(m):
            p, q = [(x0 + (x1 - x0) * t / m, z0 + (z1 - z0) * t / m) for t in (i, i + 1)]
            n = len(V)
            V += [(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])]
            T += [(n, n + 1, n + 2), (n, n + 2, n + 3)]
    b.col_tris(B, V, T, 'cierre')


def _crece(poli, d):
    """Un cuadrilátero con sus lados d metros más afuera."""
    Q = np.array(poli, float)
    out = []
    for i in range(len(Q)):
        r = np.zeros(2)
        for q in (Q[i - 1], Q[(i + 1) % len(Q)]):
            r += (Q[i] - q) / math.hypot(*(Q[i] - q))
        out.append(tuple(Q[i] + r * d))
    return out


def _al_lado(x, z, a, e):
    d = e - a
    t = min(1.0, max(0.0, ((x - a[0]) * d[0] + (z - a[1]) * d[1]) / max(1e-9, d @ d)))
    return math.hypot(x - a[0] - d[0] * t, z - a[1] - d[1] * t)


def _cierres_de_tapia(B):
    """Los paños invisibles que ja_tapias.choca pone encima de cada tapia, justo después de la tapia: [(a, e, y de a, y de e, medio grueso del muro)], por su canto de arriba."""
    out = []
    for i, c in enumerate(B.colliders):
        if c['kind'] != 'tris' or len(c['tris']) != 4 or c['shoot'] or not c['solid']:
            continue
        V = {tuple(p) for t in c['tris'] for p in t}
        X = {}
        for p in V:
            X.setdefault((p[0], p[2]), []).append(p[1])
        if len(V) == 4 and len(X) == 2 and all(len(y) == 2 and abs(max(y) - min(y) - 2.0) < .03 for y in X.values()):
            (a, ya), (e, ye) = X.items()
            n, L = (a[1] - e[1], e[0] - a[0]), math.dist(a, e)
            w = np.abs((_planta(B.colliders[i - 1])[:, :2] - a) @ n).max() / L if i else .09
            out.append((a, e, max(ya), max(ye), float(w) if w < .6 else .09))
    return out


TAPAS = ('setoalto', 'puesto', 'marquesina', 'andamio')    # a los vehículos y contenedores sí se sube


# encimeras y estanterías de los locales en las que se cabía agachado y ya no se podía uno poner de pie: (línea del canto de delante, de qué cota a qué cota)
BALDAS = [([(7.50, -47.62), (7.50, -47.02), (13.14, -47.25), (13.14, -47.85)], 27.14, 28.95), ([(11.90, -64.40), (11.90, -63.15), (15.72, -63.15), (15.72, -64.60)], 29.05, 30.40)]
TEJADOS = [((-15.0, 23.1), 3.4, 6.9)]                      # casetas a las que se sube desde un vehículo: un punto de dentro y de qué alto a qué alto


def tapas(B, ctx):
    """El cierre de las tapias acaba en un canto a 4 m, y desde un contenedor se llegaba a él y de ahí a los tejados. Y en lo alto de un seto o de un puesto no se está de pie."""
    H = Hilos()
    for a, e, ya, ye, w in _cierres_de_tapia(B):
        H.muro(a, e, lambda t: (ya + (ye - ya) * t - 1.9, ya + (ye - ya) * t + 2.6), w)
    for p in P.SUELTAS:
        if p['clase'] in TAPAS:
            y = float(np.mean([float(ctx.suelo(*q)) for q in p['poli']]))
            de, mas = (1.5, .35) if p['clase'] == 'andamio' else (.45, 0)                       # al andamio tampoco se sube a la plataforma de arriba
            H.manto(_crece(p['poli'], mas), lambda x, z: (y + p['alto'] - de, y + p['alto'] + 4.0))         # cuatro metros: que no se llegue a las puntas desde la torre
            q = [tuple(v[:2]) for v in _crece(p['poli'], mas)]
            _canto(B, q + q[:1], y + p['alto'] - de, y + p['alto'] + 4.0)
    for L, y0, y1 in BALDAS:
        _canto(B, L, y0, y1)
    from . import ja_tapias as TA
    for x, z, lado, alto, _, yaw in TA.MACHONES:                   # encima de un machón alto, entre los hilos de sus dos tapias, se quedaba uno encajado
        if alto > 2:
            y, c, s, o = float(ctx.suelo(x, z)) + alto, math.cos(yaw), math.sin(yaw), lado / 2 + .005
            q = [(x + u * c + w * s, z - u * s + w * c) for u, w in ((-o, -o), (o, -o), (o, o), (-o, o))]
            _canto(B, q + q[:1], y - .6, y + 2.6)
    for (x, z), de, a in TEJADOS:
        q = next(p['poli'] for p in P.de_tipo('edificio') if P.dentro(p['poli'], x, z))
        y = float(ctx.suelo(x, z))
        H.manto(q, lambda x, z: (y + de, y + a), margen=.0)
    # la oficina: por el antepecho de una ventana se llegaba al tejado, y por los archivadores, al hueco de encima del falso techo
    from . import ja_edif_sur as S
    q = next(p['poli'] for p in P.de_tipo('sala') if p['nombre'] == INTERIORES['oficina'])
    y = S.piso_oficina(ctx) + 2.93
    H.manto(_crece(q, 1.6), lambda x, z: (y, y + 4.2), banda=3.8)
    # los muros de los demás locales son huecos, y desde una mesa apilada se llegaba a lo alto del forro y a la cámara
    for id_, n in INTERIORES.items():
        if id_ != 'oficina':
            q = P.de_tipo('sala', nombre=n)[0]
            y = _piso(ctx, id_) + q['alto']
            H.manto(_crece(q['poli'], .95), lambda x, z: (y - .4, y + 2.2), fuera=q['poli'])
    # la viga del columpio
    from . import ja_plaza as Z
    x, z, g = Z.COLUMPIO
    L, y = ctx.kit['mp_columpio_arco']['size'][0] / 2, Z.altura(x, z)
    H.muro((x - L * math.cos(g), z + L * math.sin(g)), (x + L * math.cos(g), z - L * math.sin(g)), lambda t: (y + 2.7, y + 6.5), .08)
    return H.cierra(B)


# ------------------------------------------------------------------------------------------------ salidas, coberturas y sitios de paso
def _libre(x, z, g, hasta=14.0):
    """Metros que se ven de pie desde (x, z) mirando a g, sobre la rejilla."""
    T = P.rejilla('tapa')
    for d in np.arange(.5, hasta, .25):
        q = (x - math.sin(g) * d, z - math.cos(g) * d)
        if T[P.casilla(*q)] > 1.5 or not P.dentro(P.LIMITE, *q):
            return float(d)
    return hasta


def _mira(bando, x, z):
    """Hacia el cráter; si hay una pared delante, hacia la boca de la bolsa que se vea mejor."""
    g = P.yaw(x, z)
    if _libre(x, z, g) >= 6:
        return g
    L = [g] + [P.yaw(x, z, q) for n, v in P.BOCAS.items() if n.startswith(bando) for q in v if math.dist(q, (x, z)) < 30]
    if max(_libre(x, z, a) for a in L) < 4:                 # ni por ahí: adonde haya más sitio, lo menos girado posible
        L += [g + s * k * math.pi / 8 for k in range(1, 9) for s in (1, -1)]
    a = max(L, key=lambda a: _libre(x, z, a) - .05 * L.index(a))
    return math.atan2(math.sin(a), math.cos(a))


INTERIORES = {'bar': 'bar turquesa', 'taller': 'taller', 'oficina': 'oficina municipal', 'bajos': 'bajos', 'casa_baja': 'casa baja'}      # sala → su nombre en el trazado


def _piso(ctx, id_):
    """Piso terminado de cada local: lo dicen los módulos que los hacen."""
    from . import ja_edif_norte as N, ja_edif_sur as S
    return dict(bar=N.Y_BAR, taller=N.Y_TALLER, casa_baja=N.Y_CASA, bajos=N.Y_ESTE)[id_] if id_ != 'oficina' else float(S.piso_oficina(ctx))


def _cota(ctx, x, z):
    """La cota que se pisa: dentro de un local, la de su piso."""
    for id_, n in INTERIORES.items():
        if P.dentro(P.de_tipo('sala', nombre=n)[0]['poli'], x, z):
            return _piso(ctx, id_)
    return float(ctx.suelo(x, z))


def salidas(ctx):
    def sp(k, x, z):
        return dict(p=[round(x, 2), round(_cota(ctx, x, z), 3), round(z, 2)], yaw=round(_mira(k, x, z), 3))
    return {k: [sp(k, *q) for q in v] for k, v in P.SALIDAS.items()}


def _torre(x, z, y):
    return P.TORRE[0] <= x <= P.TORRE[2] and P.TORRE[1] <= z <= P.TORRE[3] and y > P.TORRE[4] - 1


def coberturas(ctx):
    """Las del trazado y ninguna más: con ellas se igualaron los bandos, y los bots eligen adónde ir sobre todo por dónde pueden cubrirse."""
    ctx.cover[:] = []
    for x, y, z, nx, nz, alto in P.PUNTOS:
        ctx.cobertura(x, z, nx, nz, alto)
        ctx.cover[-1]['p'][1] = round(_plataforma() if _torre(x, z, y) else _cota(ctx, x, z), 2)
    return len(ctx.cover)


def _plataforma():
    """La cota de la plataforma tal como la monta ja_torre."""
    from . import ja_plaza, ja_torre
    return float(ja_plaza.altura((ja_torre.X0 + ja_torre.X1) / 2, (ja_torre.Z0 + ja_torre.Z1) / 2)) + ja_torre.H


def sitios(ctx):
    return [dict(p=[x, round(_plataforma() if _torre(x, z, y) else _cota(ctx, x, z), 2), z], w=w) for x, y, z, w in P.SITIOS]


# ------------------------------------------------------------------------------------------------ salas de reflejos, sondas y cámaras
# id, tipo, x0, z0, x1, z1, captura: sin solaparse, con los bordes en fachadas y tapias
EXTERIORES = [
    ('conca_norte', 'street', -52.0, -68.0, -39.0, -30.0, (-45.5, -58.0)), ('solar_pino', 'plaza', -39.0, -53.5, -27.0, -31.0, (-32.0, -38.5)), ('patio_trasero', 'plaza', -24.4, -68.0, -12.0, -58.5, (-18.0, -62.5)),
    ('callejon', 'street', -15.0, -58.5, -11.0, -32.5, (-12.8, -45.0)), ('porton', 'street', -11.0, -54.3, 16.3, -48.4, (10.0, -51.4)), ('conca', 'street', -44.0, -30.0, -35.0, 21.0, (-39.5, -4.0)),
    ('plaza', 'plaza', -35.0, -32.5, 8.5, 21.0, (-10.0, -14.5)), ('pinar', 'plaza', -43.5, 21.0, -19.6, 48.4, (-30.0, 30.0)), ('patio_oficina', 'plaza', -19.6, 22.5, -9.6, 44.0, (-14.5, 33.0)),
    ('conca_sur', 'street', -56.0, 21.0, -43.5, 48.4, (-48.5, 37.0)), ('avenida_norte', 'plaza', 16.3, -68.0, 53.4, -30.0, (37.5, -41.5)), ('avenida', 'plaza', 8.5, -30.0, 49.0, 5.0, (29.5, -11.0)),
    ('avenida_sur', 'plaza', 8.5, 5.0, 46.0, 33.0, (22.5, 24.0)), ('patio_lateral', 'street', 53.4, -41.0, 64.6, -27.0, (59.0, -35.0)), ('bolsa_sur', 'street', 46.0, 18.5, 60.5, 36.0, (55.5, 27.0))]


def _bocas(caja):
    """Por dónde comunica una sala con lo de al lado (puertas y ventanas abiertas del trazado), a 1,2 m del suelo: lo usa el sonido."""
    x0, z0, x1, z1 = caja
    out = []
    for p in P.de_tipo('puerta', 'ventana', 'hueco'):
        x, z = (float(np.mean([q[i] for q in p['poli']])) for i in (0, 1))
        borde = max(x0 - x, x - x1, z0 - z, z - z1)
        x, z = min(max(x, x0 - .15), x1 + .15), min(max(z, z0 - .15), z1 + .15)                     # al plano del muro: en el trazado, la puerta llega hasta la acera
        if abs(borde) < 2.0 and not any(math.dist((x, z), (q[0], q[2])) < 1.2 for q in out):
            out.append([round(x, 2), round(float(P.suelo(x, z)) + 1.2, 2), round(z, 2)])
    return out


def salas(ctx):
    out = []
    for id_, nombre in INTERIORES.items():
        s, y = P.de_tipo('sala', nombre=nombre)[0], _piso(ctx, id_)
        (x0, z0), (x1, z1) = np.min(s['poli'], 0).tolist(), np.max(s['poli'], 0).tolist()
        px, pz = CAPTURA.get(id_, ((x0 + x1) / 2, (z0 + z1) / 2))
        out.append(dict(id=id_, kind='interior', min=[x0, round(y - .2, 2), z0], max=[x1, round(y + s['alto'], 2), z1], probe=[round(px, 2), round(y + 1.6, 2), round(pz, 2)], openings=_bocas((x0, z0, x1, z1))))
    for id_, tipo, x0, z0, x1, z1, (px, pz) in EXTERIORES:
        y = float(ctx.suelo(px, pz))
        out.append(dict(id=id_, kind=tipo, min=[x0, round(y - 2.0, 2), z0], max=[x1, round(y + 10.0, 2), z1], probe=[px, round(y + 1.7, 2), pz]))
    return out


CAPTURA = {}                                               # dónde se saca el reflejo de una sala si el centro cae en un mueble
# las de dentro las ponen ja_int_*; estas, las de fuera: cada 20–25 m y en cada patio
SONDAS = [(-45.5, -58), (-46, -36), (-39.5, -22), (-39.5, 0), (-39, 17), (-48.5, 24), (-50, 42), (-30, 30), (-38, 42), (-14.5, 33), (-15, 24.5), (-32, -38.5), (-32, -50.5), (-18, -62.5), (-12.8, -54), (-12.8, -38), (10, -51.4), (-5, -51.4),
          (-25, -12), (-25, 14), (-6, -16), (-6, 12), (-8.3, -2.1), (8, -29.8), (14, -4), (11, 11), (19.5, -62), (22, -44), (38, -50), (37.5, -34.5), (49, -38), (26, -20), (41, -21.5), (29.5, -9), (23, 4), (41, 2), (22.5, 24), (40, 21), (33, 24),
          (3.5, 31), (59, -35), (55.5, 27)]


def _ojo(x, y, z, yaw, pitch, paso=(0.0, 0.0), lejos=24.0):
    """Cámara del menú desde la postura del juego: un paseo corto de (x, y, z) a (x, z) + paso, mirando siempre al mismo sitio."""
    c = math.cos(pitch) * lejos
    return dict(frm=[x, y, z], to=[round(x + paso[0], 2), y, round(z + paso[1], 2)], target=[round(x - math.sin(yaw) * c, 2), round(y + math.sin(pitch) * lejos, 2), round(z - math.cos(yaw) * c, 2)])


def camaras(ctx):
    """La postal, delante: es la que se ve al abrir el menú. Paseos cortos y lentos, mirados con el campo del juego (80°). La foto de la tarjeta del mapa: FOTO."""
    y = lambda x, z, h: [x, round(float(ctx.suelo(x, z)) + h, 2), z]  # noqa: E731
    return [
        _ojo(-1.0, 27.50, -15.2, 3.105, .054, (-.9, .8)),                                           # la plaza entera: el cráter, la torre y la red
        _ojo(-13.6, 29.29, 5.4, -1.177, -.146, (1.2, -.9)),                                         # desde encima del cráter, hacia la avenida
        _ojo(-10.5, 27.50, -20.2, -2.904, -.003, (.9, .9)),                                         # la esquina del bar, hacia el pinar
        dict(frm=y(44.5, -50.5, 1.9), to=y(42.6, -49.0, 1.9), target=y(20.0, -26.0, 2.2)),          # la avenida en obras
        dict(frm=y(-41.0, 18.0, 1.9), to=y(-39.9, 16.4, 1.9), target=y(-30.0, -16.0, 3.0))]         # Conca, hacia la plaza


FOTO = dict(ojo=(-1.0, 27.50, -15.2), mira=(-1.88, 28.79, 8.75), campo=47, ancho=1680, alto=720)    # la postal; 47° a lo alto en este formato son los 60 de la captura de referencia a lo ancho


def _minimapa(ctx, caja):
    """Se dibuja con el Python del sistema: el de Blender no trae PIL."""
    if '--out' not in sys.argv:
        return
    ruta = os.path.join(sys.argv[sys.argv.index('--out') + 1], f'{ctx.ficha.id}_minimap.png')
    try:
        r = subprocess.run(['python3', '-P', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ja_minimapa.py'), ruta, *map(str, caja)], capture_output=True, text=True, timeout=240)
        print(r.stdout.strip() or '[juego del barrio] minimapa: ' + r.stderr.strip()[-400:])
    except Exception as e:
        print('[juego del barrio] sin minimapa:', e)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    n1, n2, n3 = cortes(ctx), tapas(B, ctx), paran(B)
    ctx.salidas = salidas(ctx)
    c = coberturas(ctx)
    ctx.extra = {**(getattr(ctx, 'extra', None) or {}), 'hotspots': sitios(ctx)}
    caja = MINIMAPA
    if getattr(ctx.ficha, 'poligono', None):
        caja = ctx.ficha.minimapa
    else:                                                  # mientras la ficha no traiga el contorno, lo pone el módulo: así cierra igual
        ctx.extra['play'] = dict(x0=CAJA[0], z0=CAJA[1], x1=CAJA[2], z1=CAJA[3], poly=[list(p) for p in P.LIMITE])
        ctx.extra['minimap'] = dict(file=f'{ctx.ficha.id}_minimap.png', bounds=list(MINIMAPA))
    ctx.rooms += salas(ctx)
    ctx.camaras_menu = camaras(ctx)
    B.probes += [(float(x), float(ctx.suelo(x, z)) + 1.6, float(z)) for x, z in SONDAS]
    _minimapa(ctx, caja)
    print(f'[juego del barrio] {n1} barreras de cierre, {n2} hilos, {n3} muebles que ahora paran balas, {c} coberturas, {len(ctx.extra["hotspots"])} sitios de paso, {len(ctx.rooms)} salas y {len(B.probes)} sondas')
