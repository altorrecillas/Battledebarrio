"""Barri de Jaén: malla del suelo. El trazado y las cotas son de ja_calles.py; aquí se convierten en triángulos, agua y hojarasca.

Una sola triangulación con todos los bordes dentro; encima, en malla propia: bordillos por piezas, rigola, flejes de acero de los parterres,
juntas de betún, marcas viales, círculos de urbanismo táctico, tapas, arquetas, sumideros y marcos de alcorque con sus tutores.

Para los demás módulos:
  moja(B, x, z, …)      un charco o un rodal húmedo en B.wear, con la cota del suelo
  bajante(B, x, z, nx, nz)   el reguero que sale del pie de un bajante hacia la calle (nx, nz: hacia fuera de la fachada)

El agua sigue una lógica: rigolas aguas arriba de un sumidero atascado de hojas, rodadas de Conca, parches hundidos, baches, hoyos del
relieve. Seco bajo los pinos densos (ja_calles.SECOS) y, al hornear, bajo techo.
"""
import json
import math
import os
import time
from functools import lru_cache

import numpy as np

from . import base as b
from . import datos as D
from . import ja_calles as C
from . import suciedad
from . import terreno as TR

HUECOS = ('ja_plaza', 'ja_edif_norte', 'ja_edif_sur', 'ja_tapias', 'ja_objetos')       # quien declara ZONAS_SUELO pone ahí su suelo
b.SUELOS |= {'mp_granate', 'mp_losa_trabada', 'mp_grava_volcanica', 'mp_podotactil', 'mp_tierra_mojada'}      # se pisan: lightmap entero
GRUPO = {'acera': 0, 'parcela': 0, 'calzada': 1, 'arriate_acera': 2, 'alcorque': 3}
CORTEN = (.245, .098, .046, 1.0)
CERCA = 7.0                                                # metros fuera de la zona jugable con todo el despiece
FUERA_LM = 16.0


def _malla(B, mat, P, T, uv, col, modo='vc', suave=True, normales=None, celda=None):
    TR._pinta(B, mat, np.asarray(P, float), T, uv, col, modo, suave, normales, celda)


def _cerca1(x, z):
    return _cerca2(round(float(x), 1), round(float(z), 1))


@lru_cache(None)
def _cerca2(x, z):
    return float(C.cerca(x, z)[0])


# ------------------------------------------------------------------------------------------------ agua
def _seco(x, z):
    return any(math.hypot(x - a, z - c) < r for a, c, r in C.SECOS)


def moja(B, x, z, rx=.6, rz=.4, k=.9, yaw=0.0, s=None):
    """Mancha de agua: k > .7 deja charco en el centro; .3–.5, solo húmedo. rx, rz: semiejes (m); yaw como en B.wear."""
    if _seco(x, z):
        return
    B.wear.append(dict(t='wet', p=(float(x), float(z)), y=float(C.altura(x, z)), r=(rx, rz), yaw=float(yaw), k=float(min(1.0, k)), s=int(s if s is not None else abs(hash((round(x, 2), round(z, 2)))) % (1 << 20))))


def bajante(B, x, z, nx, nz, k=1.0):
    """Pie de bajante: rodal empapado, charquito a dos palmos y reguero hacia la calle."""
    g = math.atan2(-nz, nx)
    moja(B, x + nx * .25, z + nz * .25, .42, .30, .62 * k, g)
    moja(B, x + nx * .55, z + nz * .55, .34, .22, .95 * k, g)
    for i in range(1, 4):
        moja(B, x + nx * (.7 + .55 * i), z + nz * (.7 + .55 * i), .42, .13, .50 * k * (1 - .12 * i), g)


def _agua(B, T, kerbs):
    r = b.azar('jaen', 'agua')
    s = lambda: r.randrange(1 << 20)  # noqa: E731
    F = B.wear.append

    def banda(P, w, k, ch='R', salta=0.0):
        """Cinta a tramos de metro y medio; salta: fracción de tramos que faltan."""
        ini = P[0]
        for i, p in enumerate(P[1:], 1):
            if math.dist(ini, p) < 1.5 and i < len(P) - 1:
                continue
            m = ((ini[0] + p[0]) / 2, (ini[1] + p[1]) / 2)
            if math.dist(ini, p) > .05 and r.random() >= salta and _cerca1(*m) < 9 and not (ch == 'A' and _seco(*m)):
                F(dict(t='band', a=tuple(map(float, ini)), b=tuple(map(float, p)), y=float(C.altura(*m)), w=w * r.uniform(.75, 1.25), ch=ch, k=k * r.uniform(.75, 1.15), s=s()))
            ini = p
    sumi = T['sumi']
    for q in kerbs:
        rig = b.desplaza(q['P'], .17, True)
        L = [p for p in rig + rig[:1]]
        banda(L, .55, .62)                                 # la mugre de la cuneta
        banda(L, .34, .46, 'A', .22)                       # y el agua que corre pegada al bordillo
        for i, (p, c) in enumerate(zip(L, L[1:])):
            if _cerca1(*p) > 8:
                continue
            d = min((math.dist(p, h[:2]) for h in sumi), default=99.0)
            if r.random() < (.42 if 1.0 < d < 7 else .10):
                moja(B, *p, r.uniform(.7, 1.9), r.uniform(.16, .34), r.uniform(.80, 1.0), math.atan2(-(c[1] - p[1]), c[0] - p[0]), s())
    for x, z, dx, dz in sumi:                              # el sumidero, con su abanico de hojas y el charco aguas arriba
        g = math.atan2(-dz, dx)
        F(dict(t='dirt', p=(x, z), y=float(C.altura(x, z)), r=(1.1, .5), yaw=g, k=.85, s=s()))
        moja(B, x + dx * .9, z + dz * .9, 1.15, .34, 1.0, g, s())
    for n, P in enumerate(C.CARRILES):                     # rodadas: en Conca, el asfalto viejo está hundido y guarda agua; en la avenida solo brilla
        viejo = n in (2, 3, 6)
        for d in (-.74, .74):
            L = C.al_lado(P, d)
            banda(L, .30, .44 if viejo else .30, 'A', .30 if viejo else .55)
            banda(L, .34, .28)
            if viejo:
                for p, c in zip(L, L[1:]):
                    if _cerca1(*p) < 8 and r.random() < .30:
                        moja(B, p[0] + r.uniform(-.08, .08), p[1], r.uniform(.6, 1.5), r.uniform(.11, .19), r.uniform(.72, .98), math.atan2(-(c[1] - p[1]), c[0] - p[0]), s())
    for Q in T['zanjas']:                                  # parches: hundidos un dedo; el agua se queda en la orilla baja
        a = np.array(Q)
        c, d = a.mean(0), a[1:] - a[:-1]
        e = d[np.argmax(np.hypot(*d.T))]
        g, L, W = math.atan2(-e[1], e[0]), float(np.hypot(*e)), C.area(Q) / max(.1, float(np.hypot(*e)))
        banda(Q + Q[:1], .16, .55)
        for _ in range(max(1, int(L / 2.2))):
            t = r.uniform(-.42, .42)
            moja(B, c[0] + e[0] * t, c[1] + e[1] * t, r.uniform(.5, 1.2), min(.42, abs(W) * .36), r.uniform(.70, .98), g, s())
    for x, z, R, h in T['baches']:
        moja(B, x, z, R * 1.05, R * .92, 1.0, r.uniform(0, 3), s())
        F(dict(t='dirt', p=(x, z), y=float(C.altura(x, z)), r=(R * 1.7, R * 1.5), yaw=0.0, k=.7, s=s()))
    # hoyos del relieve en aceras, losa y granate: donde el suelo queda por debajo de lo que tiene alrededor
    X, Z = np.meshgrid(np.arange(-58, 70, .8), np.arange(-70, 50, .8))
    M, _, x0, z0 = D._relieve('mp_jaen')
    lee = lambda A, x, z: D._bilineal(A, (x - x0) / D.PASO, (z - z0) / D.PASO)  # noqa: E731
    m = np.ones(M.shape, bool)
    hoyo = lee(D._suaviza(M, m, 2.6), X, Z) - lee(D._suaviza(M, m, .8), X, Z)
    k = C.capa_en(X.ravel(), Z.ravel()).reshape(X.shape)
    tip = np.array([c['tipo'] in ('acera', 'calzada') for c in T['capas']] + [False])[k]
    lib = tip & (C.borde(X, Z) > .9) & (C.cerca(X.ravel(), Z.ravel()).reshape(X.shape) < 6) & ~D._dentro(C.PLAZA, X, Z)
    cand = sorted(((float(hoyo[i, j]), float(X[i, j]), float(Z[i, j])) for i, j in zip(*np.nonzero(lib & (hoyo > .0045)))), reverse=True)
    puestos = []
    for v, x, z in cand:
        if len(puestos) > 95 or any(math.hypot(x - q[0], z - q[1]) < 2.6 + q[2] for q in puestos):
            continue
        R = min(1.7, .45 + 46 * v) * r.uniform(.75, 1.15)
        puestos.append((x, z, R))
        g = r.uniform(0, math.pi)
        moja(B, x, z, R * 1.25, R * .85, min(1.0, .66 + 22 * v), g, s())
        moja(B, x + r.uniform(-.5, .5), z + r.uniform(-.5, .5), R * 1.9, R * 1.3, .40, g, s())
    for a in T['alcorques']:
        x, z = a['p']
        F(dict(t='dirt', p=(x, z), y=float(C.altura_tipo('acera', x, z)), r=(a['lado'] * 1.2, a['lado'] * 1.1), yaw=0.0, k=.55, s=s()))
    for x, z, R, k_ in T['manchas']:
        F(dict(t='dirt', p=(x, z), y=float(C.altura(x, z)), r=(R * .9, R * .7), yaw=r.uniform(0, 3), k=.85, s=s()))
    for Q in T['parterres']:                               # la grava que se escapa y la tierra que lava la lluvia, al pie del fleje
        if Q['mat'] != 'mp_tierra':
            banda(b.desplaza(Q['anillo'], .16, True), .30, .50, 'R', .25)
    # solares: la tierra, empapada casi entera; barro con agua en lo más hondo y al pie de las lindes de poniente
    for nom, (mat, P) in C.SOLARES.items():
        if mat != 'mp_tierra_mojada':
            continue
        en = D._dentro(P, X, Z) & (C.cerca(X.ravel(), Z.ravel()).reshape(X.shape) < 4)
        c_ = [(float(hoyo[i, j]), float(X[i, j]), float(Z[i, j])) for i, j in zip(*np.nonzero(en))]
        r.shuffle(c_)
        rodal = []
        for v, x, z in c_:
            if all(math.hypot(x - q[0], z - q[1]) > 1.9 for q in rodal):
                rodal.append((x, z))
                moja(B, x, z, r.uniform(1.5, 2.7), r.uniform(1.1, 2.0), r.uniform(.36, .56), r.uniform(0, 3), s())
        agua, mx = [], max(3, int(abs(C.area(P)) / 42))
        for v, x, z in sorted(c_, reverse=True):
            if len(agua) < mx and all(math.hypot(x - q[0], z - q[1]) > 3.4 for q in agua) and D.a_linea([x], [z], P, True)[0][0] > .8:
                agua.append((x, z))
                R, g = r.uniform(.45, 1.25), r.uniform(0, 3)
                moja(B, x, z, R * 1.3, R * .8, r.uniform(.86, 1.0), g, s())
                moja(B, x + r.uniform(-.6, .6), z + r.uniform(-.6, .6), R * .7, R * .45, r.uniform(.74, .95), g + .8, s())
    # a la sombra de las casas (el sol viene de +x) la acera no se ha secado; el resto, a rodales
    for p in D.catastro('mp_jaen')['partes']:
        Q = b.limpia([tuple(q) for q in p['anillos'][0]], .05)
        if len(Q) < 3 or not p['alto'] or p['alto'][1] < 2.5 or _cerca1(*np.mean(Q, 0)) > 25:
            continue
        Q = Q if b.area(Q) > 0 else Q[::-1]
        for a, c in zip(Q, Q[1:] + Q[:1]):
            L = math.dist(a, c)
            n = ((c[1] - a[1]) / max(L, 1e-6), (a[0] - c[0]) / max(L, 1e-6))      # normal hacia fuera
            if D._dentro(Q, np.array([(a[0] + c[0]) / 2 + n[0] * .2]), np.array([(a[1] + c[1]) / 2 + n[1] * .2]))[0]:
                n = (-n[0], -n[1])
            if L > 1.2 and n[0] < -.55:
                banda([(a[0] + (c[0] - a[0]) * t + n[0] * 1.1, a[1] + (c[1] - a[1]) * t + n[1] * 1.1) for t in np.linspace(0, 1, max(2, int(L / 1.6) + 1))], 2.3, .42, 'A', .18)
    sitio = lib.copy()
    hum = [(float(X[i, j]), float(Z[i, j])) for i, j in zip(*np.nonzero(sitio))]
    r.shuffle(hum)
    grandes = []
    for x, z in hum:
        if len(grandes) < 110 and all(math.hypot(x - q[0], z - q[1]) > 5.2 for q in grandes):
            grandes.append((x, z))
            moja(B, x, z, r.uniform(1.4, 3.6), r.uniform(.8, 1.9), r.uniform(.33, .47), r.uniform(0, 3), s())
    return len(puestos)


# ------------------------------------------------------------------------------------------------ malla
def _tono(c, x, z):
    """Variación de tono de cada vértice (multiplica al color de la capa)."""
    v = 1 + .050 * D.ruido(x, z, 6.5, 61) + .040 * D.ruido(x, z, 2.1, 62)
    if c['mat'] == 'mp_granate':                           # cada paño se echó un día: cambia de tono en la junta
        s = (x * C.R_AV[0] + z * C.R_AV[1]) / 7.4
        v = v * (1 + .060 * np.sin(np.floor(s) * 12.9898 + 4.1))
    if c['mat'].startswith('mp_tierra'):
        v = v * (1 + .07 * D.ruido(x, z, 3.4, 64))
    if c['mat'] == 'mp_tierra_mojada':                     # verdín entre las matas de cada corro, sin borde
        g = np.zeros(len(x))
        for _, cx, cz, R in C.corros():
            d = np.hypot(x - cx, z - cz) / R * (1 + .35 * D.ruido(x, z, 1.1, 67))
            g = np.maximum(g, 1 - D._sm(.25, 1.25, d))
        return v[:, None] * (1 + g[:, None] * (np.array((.70, .86, .50)) - 1))
    return v


def _arena(c, x, z, T):
    """COLOR_0.a: 1 limpio; menos, tierra fina encima. La que el agua dejó contra los bordillos, al pie de los solares y en los alcorques."""
    n1, n2 = .5 + .5 * D.ruido(x, z, 1.4, 51), .5 + .5 * D.ruido(x, z, .42, 52)
    if c['mat'].startswith('mp_tierra'):
        return np.ones(len(x))
    a = np.zeros(len(x))
    if c['tipo'] == 'calzada':
        a = .45 * np.exp(-C.borde(x, z) / (.10 + .30 * n1)) * (.3 + .7 * n2)
    else:
        for q in T['alcorques']:
            d = np.maximum(np.maximum(np.abs(x - q['p'][0]), np.abs(z - q['p'][1])) - q['lado'] * .5, 0)
            a = np.maximum(a, .62 * np.exp(-d / (.12 + .35 * n1)))
        for P in C.SOLARES.values():
            if P[0] == 'mp_tierra_mojada':
                i = np.nonzero(D._cerca(x, z, P[1], True, 2.0))[0]
                if len(i):
                    a[i] = np.maximum(a[i], .70 * np.exp(-D.a_linea(x[i], z[i], P[1], True)[0] / (.20 + .60 * n1[i])))
        a = np.maximum(a, .22 * np.clip(n1 * 1.5 - .80, 0, 1))
    return 1 - np.clip(a, 0, 1)


def _prepara(T):
    out = []
    for q in T['bordillos']:
        P = TR._remuestrea(q['linea'], 1.0, True)
        lejos = C.cerca(*np.array(P).T)
        fuera = [v > CERCA for v in lejos]
        n, sel = len(P), [0]
        for i in range(1, n):                              # lejos, piezas largas: los quiebros y una cada cuatro metros (diez en el fondo)
            a, c, d = P[sel[-1]], P[i], P[(i + 1) % n]
            g = abs((math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(c[1] - a[1], c[0] - a[0]) + math.pi) % (2 * math.pi) - math.pi)
            if not fuera[i] or not fuera[(i + 1) % n] or g > math.radians(7 if lejos[i] < 40 else 16) or math.dist(c, a) + math.dist(d, c) > (4.5 if lejos[i] < 40 else 12):
                sel.append(i)
        P = [P[i] for i in sel]
        tras, rig = b.desplaza(P, -.15, True), b.desplaza(P, q['rigola'] or .01, True)
        k = dict(q, P=P, tras=tras, rig=rig if q['rigola'] else None, cerca=C.cerca(*np.array(P).T))
        k['franja'] = lambda x, z, P=P, R=tras: D._dentro(P, x, z) & ~D._dentro(R, x, z)
        out.append(k)
    return out


def _casas(B, ctx, zonas):
    """Plantas de los edificios: sin suelo debajo (las salas que se pisan las pone quien hace el edificio). Donde el módulo del edificio lo ha
    declarado, su contorno de verdad; en los demás, la huella del Catastro. Con la huella a secas quedaban agujeros alrededor de lo que se hizo más
    pequeño: la caseta, la oficina, el chaflán del bar."""
    out, hechos = [], set()
    for n in ('ja_edif_norte', 'ja_edif_sur'):
        m = ctx.modulos.get(n)
        if m is None or not hasattr(m, 'obra'):
            continue
        for c in m.obra(B, ctx).cuerpos:                   # obra() solo declara y se guarda: construir() encontrará la misma
            hechos.add(c.id)
            r = b.limpia([tuple(map(float, q)) for q in c.ring], .02)
            if len(r) < 3 or abs(b.area(r)) < 2 or _cerca1(*np.mean(r, 0)) > 70:
                continue
            if c.y > float(np.median(C.altura(*np.array(r).T))) + 1.2:      # no llega al suelo: un cuerpo que sale de una cubierta
                continue
            out.append(r)
    for p in D.catastro('mp_jaen')['partes']:
        r = b.limpia([tuple(q) for q in p['anillos'][0]], .05)
        if p['id'] in hechos or len(r) < 3 or abs(b.area(r)) < 6 or not p['alto'] or p['alto'][1] < 1.8:
            continue
        c = np.mean(r, 0)
        if any(D._dentro(z, c[:1], c[1:])[0] for z in zonas) or _cerca1(*c) > 70:
            continue
        if hechos and _cerca1(*c) < 12 and ctx.modulos.get('ja_edif_norte') and ctx.modulos.get('ja_edif_sur'):
            continue                                       # los dos módulos están y ninguno la levanta: se pisa
        out.append(r)
    return out


def _astillas(P2, F, casas):
    """Triángulos finísimos atrapados entre dos plantas pegadas (las medianeras no casan al milímetro): saldrían como un hilo dentro de la sala."""
    T = P2[F]
    lado = np.max([np.hypot(*(T[:, i] - T[:, i - 1]).T) for i in range(3)], 0)
    u, v = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    fino = np.nonzero(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) / np.maximum(lado, 1e-9) < .04)[0]
    c, n = T[fino].mean(1), np.zeros(len(fino), int)
    for r in casas:
        k = D._cerca(c[:, 0], c[:, 1], r, True)
        if k.any():
            n[k] += D.a_linea(c[k, 0], c[k, 1], r, True)[0] < .04
    mal = np.zeros(len(F), bool)
    mal[fino[n > 1]] = True
    return mal


def _puntos(T, lineas):
    """Vértices sueltos, cada vez más ralos al alejarse de la zona jugable y nunca pegados a una línea."""
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    M = np.concatenate([np.linspace(a, c, int(math.dist(a, c) / .30) + 2) for a, c in lineas])
    arbol = KDTree(len(M))
    for i, (x, z) in enumerate(M.tolist()):
        arbol.insert(Vector((x, z, 0)), i)
    arbol.balance()
    capas = []
    x0, z0, x1, z1 = C.AMBITO
    for paso, a, c in ((1.55, -1, 3), (3.4, 3, 22), (9.0, 22, 400)):
        X, Z = np.meshgrid(np.arange(x0 + .3, x1, paso), np.arange(z0 + .3, z1, paso))
        X[1::2] += paso / 2
        X, Z = X.ravel(), Z.ravel()
        d = C.cerca(X, Z)
        k = (d > a) & (d <= c) & (X < x1 - .2)
        capas.append((X[k], Z[k], paso * .36))
    for bx, bz, r, _ in T['baches']:
        q = np.arange(-r * 1.4, r * 1.4, .105)
        X, Z = np.meshgrid(bx + q, bz + q)
        X[1::2] += .05
        k = np.hypot(X - bx, Z - bz) < r * 1.35
        capas.append((X[k], Z[k], .03))
    for _, cx, cz, R in C.corros():
        X, Z = (v.ravel() for v in np.meshgrid(cx + np.arange(-R * 1.3, R * 1.3, .62), cz + np.arange(-R * 1.3, R * 1.3, .62)))
        k = np.hypot(X - cx, Z - cz) < R * 1.3
        capas.append((X[k], Z[k], .2))
    return [(x, z) for X, Z, aire in capas for x, z in zip(X.tolist(), Z.tolist()) if arbol.find(Vector((x, z, 0)))[2] > aire]


def _afina(P2, F, capas, huecos):
    """Centros de los triángulos (y de sus lados) que quedan a más de 3 cm del relieve que dice ja_calles, solo en la zona jugable y su borde."""
    T = P2[F]
    c = T.mean(1)
    u, v = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    k = C.capa_en(c[:, 0], c[:, 1])
    ok = (k >= 0) & (np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) > .03) & (C.cerca(c[:, 0], c[:, 1]) < 6)
    for h in huecos:
        ok &= ~D._dentro(h, c[:, 0], c[:, 1])
    T, k = T[ok], k[ok]
    tipos = np.array([q['tipo'] for q in capas])
    out = []
    for t in ('parcela', 'acera', 'calzada', 'arriate_acera'):
        m = tipos[k] == t
        if not m.any():
            continue
        Y = C.altura_tipo(t, T[m][..., 0].ravel(), T[m][..., 1].ravel()).reshape(-1, 3)
        for w in ((1 / 3, 1 / 3, 1 / 3), (.5, .4, .1), (.1, .5, .4), (.4, .1, .5)):
            w = np.array(w)
            p = np.einsum('i,nij->nj', w, T[m])
            e = np.abs(C.altura_tipo(t, p[:, 0], p[:, 1]) - Y @ w)
            out += p[e > .03].tolist()
    hechos, sueltos = set(), []
    for x, z in out:
        q = (int(x / .22), int(z / .22))
        if q not in hechos:
            hechos.add(q)
            sueltos.append((x, z))
    return sueltos


def _suelo(B, ctx, T, kerbs, zonas):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    casas = _casas(B, ctx, zonas)
    huecos = zonas + casas + T['huecos']
    pts, ed, lineas, trozos = [], [], [], []

    def arista(a, c):
        ed.append((len(pts), len(pts) + 1))
        pts.extend([a, c])
        lineas.append((a, c))
    de_bordillo = {tuple(np.round(p, 3)) for q in T['bordillos'] for p in q['linea']}
    for c in T['capas']:                                   # solo los bordes que se ven, y lejos a trozos que siguen el relieve
        P = c['anillo']
        for a, e in zip(P, P[1:] + P[:1]):
            if c['tipo'] == 'acera' and tuple(np.round(a, 3)) in de_bordillo and tuple(np.round(e, 3)) in de_bordillo:
                continue
            L = math.dist(a, e)
            if L < 1e-4:
                continue
            n = max(1, int(L / (1.4 if _cerca1((a[0] + e[0]) / 2, (a[1] + e[1]) / 2) < 8 + L / 2 else 5.0) + .5))
            q = np.linspace(a, e, n + 1)
            u = np.array([e[1] - a[1], a[0] - e[0]]) / L * .02
            trozos += [(*q[i], *q[i + 1], *u) for i in range(n)]
    q = np.array(trozos)
    m = (q[:, :2] + q[:, 2:4]) / 2
    k1, k2 = C.capa_en(*(m + q[:, 4:]).T), C.capa_en(*(m - q[:, 4:]).T)
    mats = np.array([(c['mat'], c['tipo'], c['id']) for c in T['capas']] + [('', '', '')])
    dif = (k1 != k2) & ~((C.cerca(*m.T) > 25) & (mats[k1][:, 0] == mats[k2][:, 0]))
    for a0, a1, c0, c1 in q[dif][:, :4].tolist():
        arista((a0, a1), (c0, c1))
    for h in huecos:
        for a, c in zip(h, h[1:] + h[:1]):
            n = max(1, int(math.dist(a, c) / (1.5 if _cerca1(*a) < 8 else 6.0) + .5)) if h not in zonas else 1
            s = np.linspace(a, c, n + 1).tolist()
            for u, v in zip(s, s[1:]):
                if math.dist(u, v) > 1e-4:
                    arista(tuple(u), tuple(v))
    for k in kerbs:
        for P in [k['P'], k['tras']] + ([k['rig']] if k['rig'] else []):
            for a, c in zip(P, P[1:] + P[:1]):
                arista(tuple(a), tuple(c))
    pts += _puntos(T, lineas)
    for vuelta in range(3):                                # y se afina donde la malla se aparta del relieve: rampas al jardín, lomos de grava
        V, _, F, _, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], ed, [], 0, 2e-4, False)
        P2 = np.array([(v.x, v.y) for v in V])
        F = np.array([tuple(f) for f in F], int)
        mas = _afina(P2, F, T['capas'], huecos) if vuelta < 2 else []
        if not mas:
            break
        pts += mas
    c = P2[F].mean(1)
    e1, e2 = P2[F[:, 1]] - P2[F[:, 0]], P2[F[:, 2]] - P2[F[:, 0]]
    ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    k = C.capa_en(c[:, 0], c[:, 1])
    ok = (k >= 0) & (np.abs(ar) > 2e-7)
    for h in huecos:
        ok &= ~D._dentro(h, c[:, 0], c[:, 1])
    for q in kerbs:
        ok &= ~q['franja'](c[:, 0], c[:, 1])
    ok &= ~_astillas(P2, F, casas + zonas)
    F, k, ar = F[ok], k[ok], ar[ok]
    F[ar > 0] = F[ar > 0][:, ::-1]                          # cara hacia arriba
    capas = T['capas']
    tipos = np.array([q['tipo'] for q in capas])
    grupo = np.array([GRUPO[t] for t in tipos])[k]
    vid, inv = np.unique(np.stack([F.ravel(), np.repeat(grupo, 3)], 1), axis=0, return_inverse=True)
    inv = inv.ravel()
    x, z = P2[vid[:, 0]].T
    y = np.full(len(vid), np.nan)
    ktri = np.repeat(k, 3)
    for t in ('parcela', 'acera', 'calzada', 'arriate_acera', 'alcorque'):      # en un borde compartido manda el pavimento
        m = np.zeros(len(vid), bool)
        m[inv[tipos[ktri] == t]] = True
        if m.any():
            y[m] = C.altura_tipo(t, x[m], z[m])
    cal = vid[:, 1] == GRUPO['calzada']                     # bajo la rigola el asfalto se esconde
    for q in kerbs:
        if q['rig']:
            i = np.where(cal & D._cerca(x, z, q['P'], True, 1.0))[0]
            i = i[D.a_linea(x[i], z[i], q['P'], True)[0] < q['rigola'] - .008]
            y[i] -= .014
    P3, Fv = np.stack([x, y, z], 1), inv.reshape(-1, 3)
    N = TR._normales(P3, Fv)
    cen = P3[Fv].mean(1)
    lejos = C.cerca(cen[:, 0], cen[:, 2]) > FUERA_LM
    for i, q in enumerate(capas):
        for f in (False, True):
            m = (k == i) & (lejos == f)
            if not m.any():
                continue
            us, r = np.unique(Fv[m], return_inverse=True)
            X, Z = P3[us, 0], P3[us, 2]
            tono = _tono(q, X, Z)
            tin = np.array(q.get('tinte', (1, 1, 1)), float) * (tono if tono.ndim == 2 else tono[:, None])
            o = q.get('origen', (0.0, 0.0))
            _malla(B, q['mat'], P3[us], r.reshape(-1, 3), TR._uv(X - o[0], Z - o[1], q.get('rumbo', (1.0, 0.0))), np.column_stack([tin, _arena(q, X, Z, T) if not f else np.ones(len(us))]), 'vc' if f else 'lm', True, N[us])
    TR._escalones(B, P3, Fv, vid, k, capas)
    ctx.cota = TR.Cota(P3, Fv)
    return len(Fv)


# ------------------------------------------------------------------------------------------------ bordillo, rigola, flejes
def _bordillos(B, kerbs):
    """Piezas de un metro con cara algo tendida, canto romo, junta hundida, asientos desiguales y desportillados."""
    for q in kerbs:
        P, n = q['P'], len(q['P'])
        A = np.array(P)
        dentro = np.array(b.desplaza(P, -1.0, True)) - A
        y0, atras = C.calzada(A[:, 0], A[:, 1], False), A + dentro * .15
        alto = np.maximum(C.altura_tipo('acera', *atras.T) - y0, .012)      # enrasa con la baldosa de detrás: si no, se ve el hueco
        u, grupos = 0.0, {}
        for i in range(n):
            j = (i + 1) % n
            a, c = A[i], A[j]
            L = math.dist(a, c)
            dist = min(q['cerca'][i], q['cerca'][j])
            if dist > 95 or max(abs(a[0]), abs(c[0])) > C.AMBITO[2] - 1.5 or max(abs(a[1]), abs(c[1])) > C.AMBITO[3] - 1.5:
                u += L
                continue
            r = b.azar('jaen', 'bordillo', q['id'], i)
            fina = dist < CERCA
            asiento, sale = (r.gauss(0, .0022), r.gauss(0, .0016)) if fina else (0.0, 0.0)
            romo = .018 + r.random() * .010
            cortes = [(0.0, 0.0), (1.0, 0.0)]
            if fina:
                g = .0035 / L
                cortes = [(0.0, 1.0), (g, 0.0), (1 - g, 0.0), (1.0, 1.0)]
                if r.random() < .22 and L > .5:
                    s0, w, h = r.uniform(.12, .85), r.uniform(.025, .09) / L, r.uniform(.35, 1.0)
                    cortes += [(s0 - w, 0.0), (s0, -h), (s0 + w * 1.1, 0.0)]
                cortes = sorted((s, f) for s, f in cortes if 0 <= s <= 1)
            pts, tris, uv, col = grupos.setdefault('fina' if fina else 'lejos', ([], [], [], []))
            banda, tono, e0 = r.randrange(6) / 3.0 if fina else 0.0, r.gauss(1.0, .06), len(pts)
            for s, f in cortes:
                p, nn = a + (c - a) * s, dentro[i] + (dentro[j] - dentro[i]) * s
                yb, h = y0[i] + (y0[j] - y0[i]) * s, alto[i] + (alto[j] - alto[i]) * s + asiento * (f <= 0)
                junta, roto = max(0.0, f), max(0.0, -f)
                e, ro, hd = sale + .004 * junta, min(romo, h * .6) + .022 * roto, h - .004 * junta
                sec = [(e, -.07, -.042), (e + .010, hd - ro, .15 - min(.145, ro)), (e + .010 + ro, hd - .004 * roto, .15 + ro * .4), (.154, h - asiento - .001, .32)] if fina else [(e, -.03, 0.0), (e + .012, hd - .004, .14), (.153, h, .32)]
                for m, (w, v, tv) in enumerate(sec):
                    pts.append((p[0] + nn[0] * w, yb + v, p[1] + nn[1] * w))
                    uv.append((u + L * s, banda + tv))
                    o = (.62 if junta else 1.0) * tono * (.78 if m == 0 else 1.0) * (1.10 if roto and m in (1, 2) else 1.0)
                    col.append((o, o * .985, o * .95, 0.0))
            pf = 4 if fina else 3
            for s in range(len(cortes) - 1):
                for m in range(pf - 1):
                    v0 = e0 + s * pf + m
                    tris += [(v0, v0 + pf + 1, v0 + pf), (v0, v0 + 1, v0 + pf + 1)]
            u += L
        for pts, tris, uv, col in grupos.values():
            X, t0 = np.array(pts), np.array(tris)
            if np.cross(X[t0[:, 1]] - X[t0[:, 0]], X[t0[:, 2]] - X[t0[:, 0]])[:, 1].sum() < 0:
                tris = [t[::-1] for t in tris]
            _malla(B, 'mp_bordillo', pts, tris, uv, col)
        if q['rig']:
            _rigola(B, q, A, dentro)


def _rigola(B, q, A, dentro):
    pts, tris, uv, col = [], [], [], []
    W, u, n = q['rigola'], 0.0, len(A)
    for i in range(n):
        j = (i + 1) % n
        a, c = A[i], A[j]
        L = math.dist(a, c)
        d = min(q['cerca'][i], q['cerca'][j])
        if d > 45:
            u += L
            continue
        r = b.azar('jaen', 'rigola', q['id'], i)
        g = .0025 / L if d < CERCA else 0.0
        s0, s1 = g, 1 - g
        for h in q.get('sumi', ()):                        # la pieza se corta contra la reja
            if h[0] == i:
                a0, a1 = (h[1] - .305) / L, (h[1] + .305) / L
                s0, s1 = (s0, a0) if a0 - s0 > s1 - a1 else (a1, s1)
        if (s1 - s0) * L > .03:
            banda, tono, e = r.randrange(6) / 3.0, r.gauss(.90, .06), len(pts)
            for s in (s0, s1):
                p, nn = a + (c - a) * s, dentro[i] + (dentro[j] - dentro[i]) * s
                for w, tv in ((-.004, .02), (-W + .003, .30)):
                    x, z = p + nn * w
                    pts.append((x, 0.0, z))
                    uv.append((u + L * s, banda + tv))
                    o = tono * (.80 if tv < .1 else 1.0)
                    col.append((o, o * .98, o * .94, 0.0))
            tris += [(e, e + 2, e + 3), (e, e + 3, e + 1)]
        u += L
    if pts:
        P = np.array(pts)
        P[:, 1] += C.calzada(P[:, 0], P[:, 2], False) + .001
        _malla(B, 'mp_bordillo', P, TR._orienta(P, tris), uv, col, 'lm', False)


def _flejes(B, ctx, T):
    """Borde de acero corten de los parterres: chapa de 8 mm que asoma cuatro dedos, con sus tramos y algún tramo vencido."""
    for n, Q in enumerate(T['parterres']):
        P = Q['anillo']
        A = np.array(P)
        if C.cerca(*A.T).min() > 25 or Q['mat'] == 'mp_tierra':
            continue
        y = C.altura_tipo('acera', A[:, 0], A[:, 1])
        nn = np.array(b.desplaza(P, 1.0, True)) - A
        s = np.concatenate(([0], np.cumsum(np.hypot(*(np.roll(A, -1, 0) - A).T))))
        alto = .052 + .010 * D.ruido(A[:, 0], A[:, 1], 2.6, 97)
        pts, uv, col, tris = [], [], [], []
        m = len(P)
        for i in range(m + 1):
            j = i % m
            t = 1 + .22 * math.sin(s[i] * 2.3 + n) * math.sin(s[i] * .9)
            for k, (w, v) in enumerate(((.006, -.05), (.006, alto[j]), (-.004, alto[j]), (-.004, -.03))):
                pts.append((A[j, 0] + nn[j, 0] * w, y[j] + v, A[j, 1] + nn[j, 1] * w))
                uv.append((s[i], [0, .06, .07, .13][k]))
                f = t * (.62 if k in (0, 3) else 1.0)
                col.append((CORTEN[0] * f, CORTEN[1] * f, CORTEN[2] * f, 1.0))
            if i < m:
                tris += [q for k in range(3) for v0 in (i * 4 + k,) for q in ((v0, v0 + 4, v0 + 5), (v0, v0 + 5, v0 + 1))]
        X, t0 = np.array(pts), np.array(tris)
        arriba = t0[2::6]
        if np.cross(X[arriba[:, 1]] - X[arriba[:, 0]], X[arriba[:, 2]] - X[arriba[:, 0]])[:, 1].sum() < 0:
            t0 = t0[:, ::-1]
        _malla(B, 'mp_metal_pintado', X, t0, uv, col, 'vc', False)


# ------------------------------------------------------------------------------------------------ juntas y marcas
def _cordon(B, ctx, P, ancho, tinte, semilla, calvas=.37, paso=.34):
    """Cordón de betún: irregular, a ratos levantado."""
    g = np.random.default_rng(semilla)
    S = sum(math.dist(p, q) for p, q in zip(P, P[1:]))
    m = max(3, int(round(S / paso)) + 2)
    an = ancho + ancho * .45 * np.convolve(g.normal(0, 1, m + 6), np.ones(4) / 2, 'same')[:m]
    an = np.where(np.convolve(g.random(m + 6), np.ones(6) / 6, 'same')[:m] < calvas, .004, np.clip(an, .010, ancho * 2))
    pts, tris, s, w = TR._tira(ctx, P, lambda k: an[min(k, m - 1)], .0016, paso)
    pts[:, 1] += .0010
    tris = _libres(pts, tris)
    if not len(tris):
        return
    _malla(B, 'mp_asfalto_parche', pts, tris, TR._uv(pts[:, 0], pts[:, 2]), np.tile(tinte, (len(pts), 1)))


def _libres(pts, tris):
    """Fuera los triángulos que pisan un bordillo, su rigola o una tapa (las tapas se cambiaron después de pintar)."""
    m = np.asarray(pts)[np.asarray(tris)].mean(1)
    ok = ~((C.borde(m[:, 0], m[:, 2]) < .30) & C.en_calzada(m[:, 0], m[:, 2])) & (C.borde(m[:, 0], m[:, 2]) > .17)
    for q in T_REDONDOS:
        ok &= ~D._dentro(q, m[:, 0], m[:, 2])
    return np.asarray(tris)[ok]


def _juntas(B, ctx, T):
    for i, Q in enumerate(T['zanjas']):
        if _cerca1(*np.mean(Q, 0)) < CERCA:
            _cordon(B, ctx, Q + Q[:1], .028, (.30, .30, .31, 1.0), 900 + i)
    # juntas de trabajo del granate: de lado a lado, cada 7,4 m, justo donde cambia el tono del paño
    d, e = np.array(C.R_AV), np.array((-C.R_AV[1], C.R_AV[0]))
    orden = [i for i, c in enumerate(T['capas']) if c['mat'] == 'mp_granate']
    for n in range(-16, 17):
        w = np.arange(-20, 62, .25)
        Q = d * (n * 7.4) + e * w[:, None]
        dentro = np.isin(C.capa_en(*Q.T), orden) & (C.cerca(*Q.T) < 12) & ~D._dentro(C.PLAZA, *Q.T)
        tramo = []
        for q, ok in zip(Q.tolist() + [None], dentro.tolist() + [False]):
            if ok:
                tramo.append(tuple(q))
            elif tramo:
                if len(tramo) > 4:
                    _cordon(B, ctx, tramo[::4] + [tramo[-1]], .013, (.42, .30, .27, 1.0), 950 + n, .12, .6)
                tramo = []
    # la costura de los dos asfaltos de la avenida
    _cordon(B, ctx, [(21.0, 26.3), (24.2, 27.9), (28.9, 29.0), (31.0, 27.9)], .05, (.34, .34, .35, 1.0), 990)


def _cintas(B, ctx, T):
    """Donde el granate toca la losa: encintado de hormigón de un palmo, a ras, que tapa el corte de los dos."""
    losa = [i for i, c in enumerate(T['capas']) if c['mat'] == 'mp_losa_trabada' and not c['id'].startswith('paso')]
    for n, c in enumerate(T['capas']):
        if c['mat'] != 'mp_granate':
            continue
        P = c['anillo']
        Q = [tuple(q) for a, e in zip(P, P[1:] + P[:1]) for q in np.linspace(a, e, max(1, int(round(math.dist(a, e) / .8))) + 1)[:-1].tolist()]
        fuera = np.array(b.desplaza(Q, .22, True))
        ok = np.isin(C.capa_en(*fuera.T), losa) & (C.borde(*np.array(Q).T) > .45) & (C.cerca(*np.array(Q).T) < 30)
        if ok.all():
            tramos = [Q + Q[:1]]
        else:
            k = int(np.argmin(ok))
            Q, ok, tramos = Q[k:] + Q[:k], np.roll(ok, -k), [[]]
            for q, v in zip(Q, ok):
                if v:
                    tramos[-1].append(q)
                elif tramos[-1]:
                    tramos.append([])
        for S in tramos:
            if len(S) < 3:
                continue
            pts, tris, s, w = TR._tira(ctx, S, .10, .0035, .7)
            g = b.azar('jaen', 'cinta', n, len(S))
            tono = np.array([g.gauss(.92, .05) for _ in range(len(pts))])[:, None]
            _malla(B, 'mp_bordillo', pts, tris, np.stack([s, .18 + w], 1), np.column_stack([np.tile((1.0, .985, .95), (len(pts), 1)) * tono, np.zeros(len(pts))]), 'lm', False)


def _gasto(x, z, queda, k=.26):
    """Fracción de pintura que queda en cada punto: se va sobre todo por donde pasan las ruedas."""
    return np.clip(queda + .14 + .15 * D.ruido(x, z, 1.3, 71) + .08 * D.ruido(x, z, .4, 72) - k * C.rodada(x, z), .06, 1)


def _raya(B, ctx, P, ancho, queda, color, semilla):
    n = 2 if ancho > .3 else 1
    lejos = _cerca1(*P[len(P) // 2])
    if lejos > 60:
        return
    pts, tris, s, w = TR._tira(ctx, P, ancho, .0036, .95 if lejos < CERCA else 3.0, [i / n for i in range(n + 1)] if lejos < CERCA else (0.0, 1.0))
    tris = _libres(pts, tris)
    if len(tris):
        _malla(B, 'mp_pintura', pts, tris, np.stack([s + semilla * .61, w + (semilla * .37) % 2.0], 1), np.column_stack([np.tile(color, (len(pts), 1)), _gasto(pts[:, 0], pts[:, 2], queda)]))


def _poligono(B, ctx, Q, queda, color=C.BLANCA):
    if any(D._dentro(q, *np.array(Q).T).any() or D._dentro(Q, *np.array(q).T).any() for q in T_REDONDOS):
        return
    pts, tris = b.triangula([Q if b.area(Q) > 0 else Q[::-1]])
    P = np.array(pts)
    _malla(B, 'mp_pintura', np.stack([P[:, 0], ctx.cota(P[:, 0], P[:, 1]) + .0042, P[:, 1]], 1), TR._orienta(P, tris), TR._uv(P[:, 0], P[:, 1]), np.column_stack([np.tile(color, (len(P), 1)), _gasto(P[:, 0], P[:, 1], queda, .2)]))


T_REDONDOS = []


def _marcas(B, ctx, T):
    en = lambda c, d, s, w: (c[0] + d[0] * s - d[1] * w, c[1] + d[1] * s + d[0] * w)  # noqa: E731
    k = 0
    for c, d, n, per, an, L, q in T['cebras']:
        for i in range(n):
            o = (c[0] + d[0] * per * i, c[1] + d[1] * per * i)
            _raya(B, ctx, [en(o, d, an / 2, 0), en(o, d, an / 2, L)], an, q, C.BLANCA, k)
            k += 1
    for P, an, q, color in T['rayas']:
        _raya(B, ctx, P, an, q, color, k)
        k += 1
    for c, d, L, q in T['flechas']:
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        _poligono(B, ctx, [en(c, d, s * L, w) for s, w in ((0, -.075), (.60, -.075), (.60, -.30), (1.0, 0), (.60, .30), (.60, .075), (0, .075))], q)
    for c, d in T['flechas_bici']:                         # dos galones y una flecha corta: el sentido del carril, sin dibujos copiados
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        for s0 in (0.0, .34):
            _poligono(B, ctx, [en(c, d, s0 + s, w) for s, w in ((0, -.34), (.16, -.34), (.40, 0), (.16, .34), (0, .34), (.24, 0))], .58)
        _poligono(B, ctx, [en(c, d, s, w) for s, w in ((-1.0, -.045), (-.14, -.045), (-.14, .045), (-1.0, .045))], .55)
    pts, tris, uv, col = [], [], [], []
    for i, (x, z, l, g) in enumerate(T['cuadros']):        # dameros y paso de bicis
        ca, sa, h, e = math.cos(g), math.sin(g), l / 2, len(pts)
        q = [(x + u * ca - v * sa, z + u * sa + v * ca) for u, v in ((-h, -h), (h, -h), (h, h), (-h, h))]
        y = ctx.cota(np.array([p[0] for p in q]), np.array([p[1] for p in q])) + .0040
        a = _gasto(np.array([p[0] for p in q]), np.array([p[1] for p in q]), .62, .3)
        pts += [(p[0], float(v), p[1]) for p, v in zip(q, y)]
        uv += [(u + i * .53, v + i * .29) for u, v in ((0, 0), (l, 0), (l, l), (0, l))]
        col += [(1.0, 1.0, .97, float(v)) for v in a]
        tris += [(e, e + 1, e + 2), (e, e + 2, e + 3)]
    P = np.array(pts)
    _malla(B, 'mp_pintura', P, TR._orienta(P, tris), uv, col)


def _circulos(B, ctx, T):
    """Urbanismo táctico: discos y anillos pintados a rodillo sobre el asfalto viejo, comidos por donde han pasado ruedas. Van con mapa de
    luz (modo lm): así se mojan con el suelo y el charco que los cruza también los tapa."""
    for i, (x, z, R, r0, color) in enumerate(T['circulos']):
        d = _cerca1(x, z)
        if d > 90:
            continue
        g = np.random.default_rng(700 + i)
        cerca = d < CERCA + 6
        n = max(12, int(2 * math.pi * R / (.17 if cerca else .55)))
        m = max(1, int((R - r0) / (.30 if cerca else 9)))
        ond = 1 + .010 * np.convolve(np.tile(g.normal(0, 1, n), 3), np.ones(3) / 3, 'same')[n:2 * n]      # a pulso: el borde no es de compás
        pts, tris = [], []
        radios = [r0 + (R - r0) * k / m for k in range(1 if r0 == 0 else 0, m + 1)]
        for ra in radios:
            for j in range(n):
                t = 2 * math.pi * j / n
                e = ra * (ond[j] if ra in (radios[-1],) or r0 and ra == radios[0] else 1)
                pts.append((x + e * math.cos(t), z + e * math.sin(t)))
        for k in range(len(radios) - 1):
            for j in range(n):
                l_ = (j + 1) % n
                a, c = k * n, (k + 1) * n
                tris += [(a + j, c + j, c + l_), (a + j, c + l_, a + l_)]
        if r0 == 0:
            pts.append((x, z))
            tris += [(len(pts) - 1, j, (j + 1) % n) for j in range(n)]
        P = np.array(pts)
        y = ctx.cota(P[:, 0], P[:, 1]) + .0032
        q = _gasto(P[:, 0], P[:, 1], float(g.uniform(.56, .74)), .50)
        v = float(g.uniform(.90, 1.06))
        uv = TR._uv(P[:, 0], P[:, 1], (math.cos(i * 1.7), math.sin(i * 1.7))) + i * .71
        cel = ('circulo', i)
        from lvl import geo
        cel = geo.cell_of(x, z)
        cub = B.bucket('mp_pintura_tactica', 'lm' if cerca else 'vc', cel)
        antes = cub.npoly
        _malla(B, 'mp_pintura_tactica', np.stack([P[:, 0], y, P[:, 1]], 1), TR._orienta(P, tris), uv, np.column_stack([np.tile(np.array(color) * v, (len(P), 1)), q]), 'lm' if cerca else 'vc', True, None, cel)
        if cerca:                                          # una isla de luz por círculo, extendida por su UV0
            isla = B.new_island()
            cub.isl = ((cub.isl or [0] * antes)[:antes] + [isla] * (cub.npoly - antes))


# ------------------------------------------------------------------------------------------------ fundición, alcorques, matas
def _sumidero(B, x, z, d):
    """Reja de fundición en la rigola, sobre su foso. (x, z): centro; d: a lo largo del bordillo."""
    e = (d[1], -d[0])
    y0 = float(C.calzada(np.array([x]), np.array([z]), False)[0])
    p = lambda s, w, h: (x + d[0] * s + e[0] * w, y0 + h, z + d[1] * s + e[1] * w)  # noqa: E731
    pts, tris, col = [], [], []

    def barra(s0, w0, s1, w1, h0, h1):
        i = len(pts)
        pts.extend([p(s0, w0, h0), p(s1, w0, h0), p(s1, w1, h0), p(s0, w1, h0), p(s0, w0, h1), p(s1, w0, h1), p(s1, w1, h1), p(s0, w1, h1)])
        col.extend([(.05, .045, .04, 1)] * 4 + [(.095, .086, .077, 1)] * 4)
        t = [q for j in range(4) for l_ in ((j + 1) % 4,) for q in ((i + j, i + l_, i + 4 + l_), (i + j, i + 4 + l_, i + 4 + j))] + [(i + 4, i + 5, i + 6), (i + 4, i + 6, i + 7)]
        tris.extend(map(tuple, TR._hacia_fuera(np.array(pts), t, np.mean(pts[i:], 0))))
    for q in ((-.30, -.115, .30, -.088), (-.30, .088, .30, .132), (-.30, -.088, -.27, .088), (.27, -.088, .30, .088)):
        barra(*q, -.05, -.004)
    for i in range(9):
        s = -.27 + .54 * (i + .5) / 9
        barra(s - .012, -.088, s + .012, .088, -.045, -.007)
    P = np.array(pts)
    _malla(B, 'mp_metal_pintado', P, np.array(tris), TR._uv(P[:, 0], P[:, 2]), col, 'vc', False)
    foso = np.array([p(s, w, h) for h in (-.012, -.32) for s, w in ((-.30, -.115), (.30, -.115), (.30, .130), (-.30, .130))])
    F = [t for j in range(4) for t in ((j, (j + 1) % 4, 4 + (j + 1) % 4), (j, 4 + (j + 1) % 4, 4 + j))] + [(4, 5, 6), (4, 6, 7)]
    _malla(B, 'mp_hormigon', foso, TR._hacia_fuera(foso, F, foso.mean(0))[:, ::-1], [(q[0] + q[1], q[2] + q[1]) for q in foso], [(.30, .28, .26, 1)] * 4 + [(.07, .065, .06, 1)] * 4, 'vc', False)


def _pon_sumideros(T, kerbs):
    """Lleva cada sumidero a la rigola de su bordillo y abre su hueco. Deja en T['sumi'] (x, z, dx, dz)."""
    T['sumi'] = []
    for x, z in T['sumideros']:
        q = min((k for k in kerbs if k['rig']), key=lambda k: D.a_linea([x], [z], k['P'], True)[0][0])
        u = float(D.a_linea([x], [z], q['P'], True)[1][0])
        A = np.array(q['P'] + q['P'][:1])
        S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(A, axis=0).T))))
        i = min(len(S) - 2, int(np.searchsorted(S, u, 'right') - 1))
        L = S[i + 1] - S[i]
        t = min(max(u - S[i], .32), max(.32, L - .32))         # la reja, entera dentro de una pieza
        d = (A[i + 1] - A[i]) / L
        o = np.array((d[1], -d[0]))                            # hacia la calzada
        c = A[i] + d * t + o * .125
        q.setdefault('sumi', []).append((i, t))
        T['sumi'].append((float(c[0]), float(c[1]), float(d[0]), float(d[1])))
        T['huecos'].append([tuple((c + d * s + o * w).tolist()) for s, w in ((-.30, -.113), (.30, -.113), (.30, .122), (-.30, .122))])


def _palo(B, p, q, r, lados, color, tapa=True):
    """Palo o listón de madera entre p y q con la veta a lo largo (en mp_madera corre por u)."""
    p, q = np.array(p, float), np.array(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    e = np.cross(d, (0.0, 1.0, 0.0) if abs(d[1]) < .9 else (1.0, 0.0, 0.0))
    e /= np.linalg.norm(e)
    f = np.cross(d, e)
    pts, uv, tris = [], [], []
    for c, u in ((p, 0.0), (q, float(np.linalg.norm(q - p)))):
        for k in range(lados + 1):
            a = 2 * math.pi * (k + .5) / lados
            pts.append(c + (e * math.cos(a) + f * math.sin(a)) * r)
            uv.append((u + p[0], r * a + p[2]))
    for k in range(lados):
        tris += [(k, k + 1, lados + 2 + k), (k, lados + 2 + k, lados + 1 + k)]
    _malla(B, 'mp_madera', pts, TR._hacia_fuera(np.array(pts), tris, (p + q) / 2), uv, np.tile((*color, 1.0), (len(pts), 1)), 'vc', lados > 4)
    if tapa:
        C_ = pts[lados + 1:2 * lados + 1]
        _malla(B, 'mp_madera', C_, TR._hacia_fuera(np.array(C_), [(0, k, k + 1) for k in range(1, lados - 1)], p), [(v[0], v[2]) for v in C_], np.tile((*color, 1.0), (lados, 1)), 'vc', False)


def _alcorques(B, ctx, T):
    """Marco de cuatro piezas de bordillo a ras y, en los árboles jóvenes, tres tutores de madera atados."""
    for i, q in enumerate(T['alcorques']):
        _marco(B, ctx, q, i)
        if not q['tutores'] or _cerca1(*q['p']) > 12:
            continue
        g = b.azar('jaen', 'tutor', i)
        x, z = q['p']
        R, a0 = q['lado'] * .40, g.uniform(0, 2)
        cab = []
        for k in range(3):
            a = a0 + k * 2 * math.pi / 3
            px, pz = x + R * math.cos(a), z + R * math.sin(a)
            y = float(ctx.cota(px, pz))
            inc = (g.gauss(0, .025) - .05 * math.cos(a), 1.0, g.gauss(0, .025) - .05 * math.sin(a))
            h = g.uniform(1.95, 2.15)
            t = g.uniform(.80, 1.05)
            m = math.sqrt(inc[0] ** 2 + 1 + inc[2] ** 2)
            _palo(B, (px, y - .05, pz), (px + inc[0] * h / m, y - .05 + h / m, pz + inc[2] * h / m), .034, 7, (t * .92, t * .93, t * .90))
            cab.append([(px + inc[0] * s / m, y - .05 + s / m, pz + inc[2] * s / m) for s in (h - .16, h - .62)])
        for s in (0, 1):                                   # travesaños de listón
            for k in range(3):
                _palo(B, cab[k][s], cab[(k + 1) % 3][s], .020, 4, (.86, .87, .84), False)
        for k in range(3):                                 # goma negra hacia el tronco
            p = cab[k][0]
            B.tube('plastic', [p, (x, p[1] + .02, z)], .009, 3, (.03, .03, .03, .8), 'vc')
        B.collider_obox([x, float(ctx.cota(x, z)) - .05, z], [R * 1.5, 2.1, R * 1.5], a0, 'wood')


def _marco(B, ctx, q, i):
    """Cuatro bordillos a ras cortados a inglete, con el canto romo y alguno levantado por las raíces."""
    g = b.azar('jaen', 'marco', i)
    (x, z), h, lejos = q['p'], q['lado'] / 2, _cerca1(*q['p']) > CERCA
    for j in range(4):
        a = q['giro'] + j * math.pi / 2
        u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        ya, yc = g.uniform(.002, .007), g.uniform(.002, .012)
        sec = [(h - .035, -.10, .0), (h - .031, -.006, .13), (h - .025, .0, .15), (h + .050, .0, .28), (h + .055, -.006, .30), (h + .057, -.05, .32)]
        sec = [sec[0], sec[2], sec[3], sec[5]] if lejos else sec
        pts, uv, col, ban, to = [], [], [], g.randrange(6) / 3, g.uniform(.85, 1.05)
        pasos = (-1.0, 1.0) if lejos else (-1.0, 0.0, 1.0)
        D_ = h + .10
        yy = np.asarray(ctx.cota(np.array([x + u[0] * f * h + w[0] * D_ for f in pasos]), np.array([z + u[1] * f * h + w[1] * D_ for f in pasos])), float)
        for f, y in zip(pasos, yy):
            for d, v, tv in sec:
                s = f * (d - .0025)                        # a inglete: cada canto, tan largo como su distancia al centro
                pts.append((x + u[0] * s + w[0] * d, float(y) + ya + (yc - ya) * (f + 1) / 2 + v, z + u[1] * s + w[1] * d))
                uv.append((s + i * 1.7, ban + tv))
                col.append((to, to * .98, to * .95, 0.0))
        n = len(sec)
        tris = [t for e in range(len(pasos) - 1) for k in range(e * n, e * n + n - 1) for t in ((k, k + n, k + n + 1), (k, k + n + 1, k + 1))]
        P = np.array(pts)
        _malla(B, 'mp_bordillo', P, TR._hacia_fuera(P, tris, P.mean(0) - np.array([0, .3, 0])), uv, col, 'vc', False)


def _verde(B, ctx, T):
    """Solares: hierba de invierno a corros, pasto seco contra las lindes y piedras. Objetos del kit, no malla."""
    g = b.azar('jaen', 'verde')
    n = {}

    def pon(pid, x, z, e, **k):
        if ctx.prop(pid, x, z, g.uniform(0, 6.28), y=float(ctx.cota(x, z)), dy=-.012 * e, escala=e, **k):
            n[pid] = n.get(pid, 0) + 1
    for nom, (mat, P) in C.SOLARES.items():
        if mat != 'mp_tierra_mojada':
            continue
        a = np.array(P)
        m = int(abs(C.area(P)) / 1.5)
        X = np.array([(g.uniform(a[:, 0].min(), a[:, 0].max()), g.uniform(a[:, 1].min(), a[:, 1].max())) for _ in range(m * 3)])
        X = X[D._dentro(P, *X.T)]
        d = D.a_linea(*X.T, P, True)[0]
        corro = np.min([np.hypot(X[:, 0] - q[1], X[:, 1] - q[2]) / q[3] for q in C.corros()], 0)
        pino = np.array([min(math.hypot(x - q[0], z - q[1]) for q in C.SECOS) for x, z in X])
        for (x, z), dd, c, p in zip(X.tolist(), d, corro, pino):
            if dd < .25:
                continue
            if c < .95 and p > 3.0 and g.random() < 1.05 - .5 * c:
                pon(g.choice(('mp_hierba_01', 'mp_hierba_02')), x, z, g.uniform(.6, 1.15))
            elif dd < 1.3 and g.random() < .15:
                pon('mp_pasto_seco', x, z, g.uniform(.45, .85))
            elif g.random() < .015:
                pon('mp_piedras_01', x, z, g.uniform(.25, .5))
    return n


def _parterres(B, ctx, T):
    """Lavanda y santolina en los parterres de la avenida: matas juntas por manchas, calvas de grava entre medias y alguna seca."""
    g = b.azar('jaen', 'parterres')
    f = os.path.join(b.DERIVADOS, 'mp_jaen_trazado.json')
    estorbos = []
    if os.path.exists(f):
        with open(f) as h:
            estorbos = [p['poli'] for p in json.load(h)['piezas'] if p['tipo'] in ('pieza', 'muro')]
    n, puestos = {}, []
    for q in T['parterres']:
        if q['mat'] != 'mp_grava_volcanica':
            continue
        P = q['anillo']
        a = np.array(P)
        m = int(abs(C.area(P)) * 9)
        X = np.array([(g.uniform(a[:, 0].min(), a[:, 0].max()), g.uniform(a[:, 1].min(), a[:, 1].max())) for _ in range(m)])
        X = X[D._dentro(P, *X.T)]
        ok = (D.a_linea(*X.T, P, True)[0] > .48) & (C.cerca(*X.T) < 2.0)
        for e in estorbos:
            ok &= ~D._dentro(e, *X.T) & (D.a_linea(*X.T, e, True)[0] > .7)
        mancha, clase = D.ruido(*X.T, 3.4, 613), D.ruido(*X.T, 5.5, 617)
        for (x, z), v, mm, cl in zip(X.tolist(), ok, mancha, clase):
            d = .74 if mm > .22 else 2.4                   # dentro de la mancha casi se tocan; fuera, una perdida
            if not v or any(math.hypot(x - p[0], z - p[1]) < d for p in puestos):
                continue
            seca = g.random() < .16
            pid = 'mp_mata_seca' if seca else 'mp_lavanda' if cl > 0 else 'mp_santolina'
            e = g.uniform(.34, .5) if seca else g.uniform(.72, 1.12)
            if ctx.prop(pid, x, z, g.uniform(0, 6.28), y=float(ctx.cota(x, z)), dy=-.015, escala=e):
                puestos.append((x, z))
                n[pid] = n.get(pid, 0) + 1
    return n


def _hojarasca(B, ctx, T, kerbs):
    """Lo que trajo el temporal: hojas y pinaza en tiras contra los bordillos, tapando sumideros y bajo cada árbol."""
    r = b.azar('jaen', 'hojas')
    n = {}
    giro = lambda: r.uniform(0, 2 * math.pi)  # noqa: E731
    pinos = [(x, z) for x, z, _ in C.SECOS] + [(-22.7, -16.2)]
    arboles = [q['p'] for q in T['alcorques']]

    def echa(nombre, *a, **k):
        ok = suciedad.pega(B, ctx, nombre, *a, **k)
        n[nombre] = n.get(nombre, 0) + bool(ok)
        return ok

    def rincon(x, z, g, pino, e):
        pid = 'mp_pinaza_rincon' if pino else 'mp_hojas_caidas_rincon'
        if ctx.prop(pid, x, z, g, y=float(ctx.cota(x, z)) + .002, escala=e):
            n[pid] = n.get(pid, 0) + 1
    for q in kerbs:
        L = b.desplaza(q['P'], .20, True)
        for i, (p, c) in enumerate(zip(L, L[1:] + L[:1])):
            if _cerca1(*p) > 5 or math.dist(p, c) < .4:
                continue
            dp, da = min(math.dist(p, t) for t in pinos), min(math.dist(p, t) for t in arboles)
            k = max(0.0, 1 - min(dp, da) / 11)
            if r.random() > .20 + .55 * k:
                continue
            g = math.atan2(-(c[1] - p[1]), c[0] - p[0])
            y0 = r.choice((.25, .40, .52))
            echa('agulles' if dp < da else 'fulles', *p, g + r.choice((0, math.pi)), r.uniform(.75, 1.05), r.uniform(.6, 1.0), parte=(.04, y0, .96, y0 + .26), tipos=('calzada',))
            if r.random() < .10 + .25 * k:
                rincon(*p, g + math.pi, dp < da, r.uniform(.55, .85))
    for x, z, dx, dz in T['sumi']:
        if _cerca1(x, z) < 8:
            rincon(x + dx * .45, z + dz * .45, math.atan2(-dz, dx) + math.pi, min(math.dist((x, z), t) for t in pinos) < 14, r.uniform(.6, .9))
    for a in arboles:
        if _cerca1(*a) < 6:
            for _ in range(5):
                q, R = giro(), .7 + 2.6 * r.random() ** 1.2
                echa('fulles', a[0] + R * math.cos(q), a[1] + R * math.sin(q), giro(), r.uniform(.7, 1.1), r.uniform(.5, .95), espejo=r.random() < .5)
    for a in pinos:
        if a[0] < -20 and a[1] > 25:                       # los cuatro del pinar: su pinaza la pone ja_edif_sur
            continue
        for _ in range(12):
            q, R = giro(), 1.0 + 5.2 * r.random()
            echa('agulles', a[0] + R * math.cos(q), a[1] + R * math.sin(q), giro(), r.uniform(.8, 1.2), r.uniform(.55, 1.0) * (1 - .05 * R), espejo=r.random() < .5)
    for _ in range(90):                                    # sueltas, por toda la calle: el levante las llevó hacia el noroeste
        x, z = r.uniform(-56, 66), r.uniform(-66, 46)
        if _cerca1(x, z) < .5:
            echa(r.choice(('fulles', 'agulles', 'fulles')), x, z, giro(), r.uniform(.75, 1.1), r.uniform(.35, .8), parte=r.choice(((0, 0, .5, .5), (.5, 0, 1, .5), (0, .5, .5, 1), (.5, .5, 1, 1))))
    for x, z, R, k in T['manchas']:                        # aceite donde se para
        for _ in range(3):
            echa(r.choice(('greix_a', 'greix_b', 'taca')), x + r.uniform(-.6, .6), z + r.uniform(-.8, .8), giro(), r.uniform(.9, 1.7), r.uniform(.5, .9), tipos=('calzada',))
    return n


# ------------------------------------------------------------------------------------------------
def _calcas_sin_sombra():
    """La pintura y las calcas van unos milímetros por encima del suelo: al hornear no pueden taparle la luz (bake.py solo lo tiene en cuenta
    con las de los otros mapas). Se añade aquí, en memoria, mientras no lo lleve bake.hide_from_rays. Las que llevan mapa de luz se hornean
    unidas al suelo, y ahí ocultar el objeto no sirve: su material se vuelve transparente para todo rayo que no sea el que se está midiendo."""
    try:
        import bake
    except ImportError:
        return
    previo = bake.hide_from_rays
    if getattr(previo, 'jaen', False):
        return

    def oculta(objs):
        objs = list(objs)
        previo(objs)
        for ob in objs:
            if ob.get('mat') not in ('mp_pintura', 'mp_pintura_tactica', 'mp_calcas'):
                continue
            if ob.get('mode') != 'lm':
                for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow', 'visible_volume_scatter'):
                    setattr(ob, k, False)
                continue
            for m in ob.data.materials:
                nt = m.node_tree if m else None
                sale = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) if nt else None
                if sale is None or nt.nodes.get('jaen_calca') or not sale.inputs['Surface'].is_linked:
                    continue
                mx, tr, lp = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeLightPath')
                mx.name = 'jaen_calca'
                nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
                nt.links.new(tr.outputs[0], mx.inputs[1])
                nt.links.new(sale.inputs['Surface'].links[0].from_socket, mx.inputs[2])
                nt.links.new(mx.outputs[0], sale.inputs['Surface'])
    oculta.jaen = True
    bake.hide_from_rays = oculta


def _zonas(ctx):
    """Anillos en los que pone suelo otro módulo cargado."""
    out = [z['anillo'] for z in ctx.zonas_suelo]
    for n in HUECOS:
        m = ctx.modulos.get(n)
        if m is not None:
            out += [z['anillo'] for z in getattr(m, 'ZONAS_SUELO', ()) if z['anillo'] not in out]
    out = [[(float(p[0]), float(p[1])) for p in P] for P in out]
    return [P if b.area(P) > 0 else P[::-1] for P in out]


def construir(B, ctx):
    T = dict(C.trazado())
    T['huecos'] = []
    zonas = _zonas(ctx)
    if zonas and not ctx.zonas_suelo:                      # quien mire ctx.zonas_suelo (las calcas) tiene que verlas también
        ctx.zonas_suelo += [dict(id=f'jaen{i}', anillo=P) for i, P in enumerate(zonas)]
    t0 = time.time()
    kerbs = _prepara(T)
    _pon_sumideros(T, kerbs)
    charcos = _agua(B, T, kerbs)
    if ctx.solo_desgaste:
        ctx.cota = C.altura
        return
    _calcas_sin_sombra()
    t1 = time.time() - t0
    cuenta = lambda: B.tri_count  # noqa: E731
    marca, tabla = [cuenta(), time.time()], []

    def apunta(nombre):
        tabla.append(f'{nombre} {cuenta() - marca[0]} ({time.time() - marca[1]:.0f} s)')
        marca[:] = cuenta(), time.time()
    T['redondos'] = [[(x + (r + .050) * math.cos(i * math.pi / 8), z + (r + .050) * math.sin(i * math.pi / 8)) for i in range(16)] for x, z, r in T['tapas']]
    T['huecos'] += T['redondos']
    T_REDONDOS[:] = T['redondos']
    _suelo(B, ctx, T, kerbs, zonas)
    apunta('suelo')
    _bordillos(B, kerbs)
    apunta('bordillos y rigolas')
    _flejes(B, ctx, T)
    apunta('flejes')
    _juntas(B, ctx, T)
    _cintas(B, ctx, T)
    _marcas(B, ctx, T)
    apunta('juntas y marcas')
    _circulos(B, ctx, T)
    apunta('círculos')
    for i, (x, z, r) in enumerate(T['tapas']):
        _tapa(B, ctx, x, z, r, i * .7, _cerca1(x, z) < 7)
    for q in T['tapas_acera']:
        _arqueta(B, ctx, *q)
    for s in T['sumi']:
        _sumidero(B, s[0], s[1], s[2:])
    apunta('fundición')
    _alcorques(B, ctx, T)
    apunta('alcorques')
    v = {**_verde(B, ctx, T), **_parterres(B, ctx, T)}
    h = _hojarasca(B, ctx, T, kerbs)
    apunta('hojas')
    print(f'[ja_suelo] agua {t1:.0f} s; triángulos: {", ".join(tabla)}')
    print(f'[ja_suelo] {len(B.wear)} rasgos de desgaste, {charcos} hoyos con agua, {len(zonas)} zonas de otros; matas {v}; hojas {h}')


def _seguidas(P, tris):
    """Coronas cosidas con el mismo giro: mirando arriba en conjunto, y las paredes de la holgura hacia dentro."""
    T = np.array(tris, int)
    return T if np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])[:, 1].sum() > 0 else T[:, ::-1]


def _tapa(B, ctx, x, z, r, giro, cerca=True):
    """Registro redondo de fundición: cerco, holgura y taqueado en damero, sin letras ni escudos."""
    N, pts, tris, col = 20, [], [], []
    e = r + .08                                            # se inclina con la calzada
    c4 = np.asarray(ctx.cota(np.array([x + e, x - e, x, x]), np.array([z, z, z + e, z - e])), float)
    y0, gx, gz = float(c4.mean()), (c4[0] - c4[1]) / (2 * e), (c4[2] - c4[3]) / (2 * e)
    H, S = (.085, .076, .068, 1), (.02, .018, .017, 1)
    anillos = ((r + .060, -.02, S), (r + .052, .003, H), (r + .008, .003, H), (r + .003, -.010, S), (r - .006, .001, H))
    for R, h, c in anillos:
        pts += [[x + R * math.cos(2 * math.pi * i / N + giro), h, z + R * math.sin(2 * math.pi * i / N + giro)] for i in range(N)]
        col += [c] * N
    for k in range(len(anillos) - 1):
        for i in range(N):
            j = (i + 1) % N
            tris += [(k * N + i, (k + 1) * N + i, (k + 1) * N + j), (k * N + i, (k + 1) * N + j, k * N + j)]
    k = (len(anillos) - 1) * N
    pts.append([x, .001, z])
    col.append(H)
    tris += [(k + i, len(pts) - 1, k + (i + 1) % N) for i in range(N)]
    tris = _seguidas(np.array(pts, float), tris).tolist()
    ca, sa, m, claro = math.cos(giro), math.sin(giro), int(r / .078) + 1 if cerca else -1, (.14, .127, .112, 1)
    for a in range(-m, m + 1):
        for c in range(-m, m + 1):
            u, v = a * .078, c * .078
            if math.hypot(u, v) > r - .05 or (a + c) % 2:
                continue
            i0, (lu, lv) = len(pts), (.027, .011) if (a - c) % 4 else (.011, .027)
            for h, f, t in ((.001, 1.0, S), (.0048, .80, claro)):
                for du, dv in ((-lu, -lv), (lu, -lv), (lu, lv), (-lu, lv)):
                    p, q = u + du * f, v + dv * f
                    pts.append([x + p * ca - q * sa, h, z + p * sa + q * ca])
                    col.append(t)
            t = [w for j in range(4) for l_ in ((j + 1) % 4,) for w in ((i0 + j, i0 + l_, i0 + 4 + l_), (i0 + j, i0 + 4 + l_, i0 + 4 + j))]
            Q = np.array(pts, float)
            tris += TR._hacia_fuera(Q, t + [(i0 + 4, i0 + 5, i0 + 6), (i0 + 4, i0 + 6, i0 + 7)], Q[i0:].mean(0) - np.array([0, .004, 0])).tolist()
    P = np.array(pts, float)
    P[:, 1] += y0 + gx * (P[:, 0] - x) + gz * (P[:, 2] - z)
    _malla(B, 'mp_metal_pintado', P, tris, TR._uv(P[:, 0], P[:, 2]), col, 'vc', False)
    R = r + .10                                            # y se pisa
    b.col_tris(B, [(x + R * math.cos(k * math.pi / 5), y0 + gx * R * math.cos(k * math.pi / 5) + gz * R * math.sin(k * math.pi / 5) - .004, z + R * math.sin(k * math.pi / 5)) for k in range(10)], [(0, k + 1, k) for k in range(1, 9)], 'metal')


def _arqueta(B, ctx, x, z, lx, lz, giro):
    """Tapa de acera rellenable: marco de hierro y, dentro, la misma baldosa un pelo hundida, con dos tiradores."""
    ca, sa = math.cos(giro), math.sin(giro)
    a, c, pts, tris, col = lx / 2, lz / 2, [], [], []
    k = C.capa_en(np.array([x]), np.array([z]))[0]
    mat = C.trazado()['capas'][k]['mat']
    if _cerca1(x, z) > 10 or C.trazado()['capas'][k]['tipo'] != 'acera':
        return
    q = [(x + u * ca - v * sa, z + u * sa + v * ca) for u, v in ((-a, -c), (a, -c), (a, c), (-a, c))]
    y = np.asarray(ctx.cota(np.array([p[0] for p in q]), np.array([p[1] for p in q])), float)
    f = lambda u, v, h: (x + u * ca - v * sa, float((y[0] * (a - u) * (c - v) + y[1] * (a + u) * (c - v) + y[2] * (a + u) * (c + v) + y[3] * (a - u) * (c + v)) / (4 * a * c)) + h, z + u * sa + v * ca)  # noqa: E731
    H, S = (.14, .125, .11, 1), (.03, .027, .025, 1)
    for i, (d, h, t) in enumerate(((0, .0005, H), (0, .005, H), (.022, .005, H), (.026, .0035, S), (.031, .0035, S))):
        pts += [f(u * (a - d), v * (c - d), h) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        col += [t] * 4
        if i:
            e = (i - 1) * 4
            tris += [w for j in range(4) for l_ in ((j + 1) % 4,) for w in ((e + j, e + l_, e + 4 + l_), (e + j, e + 4 + l_, e + 4 + j))]
    P = np.array(pts)
    _malla(B, 'mp_metal_pintado', P, _seguidas(P, tris), TR._uv(P[:, 0], P[:, 2]), col, 'vc', False)
    i = [f(u * (a - .030), v * (c - .030), .0042) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    I = np.array(i)
    _malla(B, mat, I, TR._orienta(I, [(0, 1, 2), (0, 2, 3)]), TR._uv(I[:, 0], I[:, 2], (ca, sa)) + .37, np.tile((.90, .87, .80, .92), (4, 1)), 'vc', False)
    for s in (-1, 1):
        t = [f(s * (a - .085) + u, v, .0062) for u, v in ((-.014, -.035), (.014, -.035), (.014, .035), (-.014, .035))]
        _malla(B, 'mp_metal_pintado', np.array(t), TR._orienta(np.array(t), [(0, 1, 2), (0, 2, 3)]), [(0, 0), (.03, 0), (.03, .07), (0, .07)], np.tile(S, (4, 1)), 'vc', False)


# ------------------------------------------------------------------------------------------------ repasos con todo puesto (los llama level.py)
def hunde_juntas(B):
    """El cordón de betún de las juntas levanta dos milímetros: donde hay charco queda debajo del agua. Sin quitarlo, lo cortaba en seco con una raya recta."""
    Q = [k for k in B.buckets if k[0] == 'mp_asfalto_parche' and k[1] == 'vc']
    W = [(*w['p'], *w['r'], float(w.get('yaw', 0.0)), w['y']) for w in B.wear if w['t'] == 'wet' and w['k'] >= .5 and w.get('y') is not None]
    fuera = 0
    for k in Q:
        q = B.buckets[k]
        V, n = np.array(q.verts, float).reshape(-1, 3), np.array([len(p) for p in q.polys])
        if not W or not len(n):
            continue
        c = np.array([V[list(p)].mean(0) for p in q.polys])
        chico = np.array([np.ptp(V[list(p)], 0).max() for p in q.polys]) < 1.3
        cae = np.zeros(len(n), bool)
        for x, z, rx, rz, g, y in W:
            dx, dz = c[:, 0] - x, c[:, 2] - z
            u, v = dx * math.cos(g) - dz * math.sin(g), dx * math.sin(g) + dz * math.cos(g)
            cae |= (np.hypot(u / rx, v / rz) < 1.1) & (np.abs(c[:, 1] - y) < .20)
        cae &= chico
        if not cae.any():
            continue
        e = np.repeat(~cae, n)
        q.uv, q.col = np.array(q.uv).reshape(-1, 2)[e].ravel().tolist(), np.array(q.col).reshape(-1, 4)[e].ravel().tolist()
        if q.nrm is not None:
            q.nrm = np.array(q.nrm).reshape(-1, 3)[e].ravel().tolist()
        if q.isl is not None:
            q.isl = [s for s, f in zip(q.isl, cae) if not f]
        q.smooth, q.polys = [s for s, f in zip(q.smooth, cae) if not f], [p for p, f in zip(q.polys, cae) if not f]
        q.npoly = len(q.polys)
        B.tri_count -= int((n[cae] - 2).sum())
        fuera += int(cae.sum())
    print(f'[ja_suelo] betún debajo de los charcos: {fuera} caras fuera')


def iguala_juntas(B, lejos=46.0):
    """La suciedad de cada paño sale de su propio dado: donde dos paños del mismo muro se tocan en una vertical, uno acababa claro y el otro oscuro, con un corte
    seco de arriba abajo. Aquí los dos lados de cada junta vertical toman el color medio de los dos a esa altura; un cambio de pintura (otro tono, o más del doble de claro) se respeta."""
    G = {}
    for (mat, modo, _), q in B.buckets.items():
        if modo not in ('lm', 'vc') or mat in b.SUELOS or mat in ('flat', 'glass', 'shopglass', 'emit', 'mp_calcas', 'mp_pintadas', 'mp_rotulos', 'foliage') or not q.polys:
            continue
        V, n = np.array(q.verts, float).reshape(-1, 3), np.array([len(p) for p in q.polys])
        lo = np.array([i for p in q.polys for i in p])
        ini = np.r_[0, np.cumsum(n)[:-1]]
        P = V[lo]
        cen = np.add.reduceat(P, ini) / n[:, None]
        # normal por Newell
        sig = np.arange(len(lo)) + 1
        sig[ini + n - 1] = ini
        nn = np.add.reduceat(np.cross(P, P[sig]), ini)
        L = np.linalg.norm(nn, axis=1)
        ok = (L > 1e-5) & (np.abs(nn[:, 1]) < .05 * L) & (C.cerca(cen[:, 0], cen[:, 2]) < lejos)
        pol = np.repeat(np.arange(len(n)), n)
        s = np.nonzero(ok[pol])[0]
        if not len(s):
            continue
        u = nn / np.maximum(L, 1e-9)[:, None]
        t = np.stack([-u[:, 2], u[:, 0]], 1)[pol[s]]                          # hacia un lado de la cara, en planta
        lado = ((cen[pol[s]][:, [0, 2]] - P[s][:, [0, 2]]) * t).sum(1)
        q.col = np.array(q.col, float)
        G.setdefault(mat, []).append((q, s, P[s], u[pol[s]], lado))
    metros = hechas = 0
    for mat, L in G.items():
        quien = np.concatenate([np.full(len(g[1]), i) for i, g in enumerate(L)])
        s, P, u, lado = (np.concatenate([g[j] for g in L]) for j in (1, 2, 3, 4))
        col = np.concatenate([g[0].col.reshape(-1, 4)[g[1]] for g in L])
        nuevo = col.copy()
        mm = np.round(P[:, [0, 2]] * 100).astype(int)
        D = {}
        for i, k in enumerate(zip(mm[:, 0].tolist(), mm[:, 1].tolist(), np.round(u[:, 0] * 12).astype(int).tolist(), np.round(u[:, 2] * 12).astype(int).tolist())):
            D.setdefault(k, []).append(i)
        for I in D.values():
            I = np.array(I)
            a, c = I[lado[I] > .02], I[lado[I] < -.02]
            if len(a) < 2 or len(c) < 2:
                continue
            f = []
            for J in (a, c):
                y, j = np.unique(np.round(P[J, 1], 2), return_inverse=True)
                v = np.stack([np.bincount(j.ravel(), nuevo_[J]) for nuevo_ in col[:, :3].T], 1) / np.bincount(j.ravel())[:, None]
                f.append((y, v))
            y0, y1 = max(f[0][0][0], f[1][0][0]), min(f[0][0][-1], f[1][0][-1])
            if y1 - y0 < .25:
                continue
            h = np.linspace(y0, y1, 9)
            e = [np.stack([np.interp(h, y, v[:, w]) for w in range(3)], 1) for y, v in f]
            l_ = [x @ (.2126, .7152, .0722) + 1e-4 for x in e]
            r = np.maximum(l_[0] / l_[1], l_[1] / l_[0])
            if r.max() < 1.02 or np.median(r) > 2.2 or np.abs(e[0] / l_[0][:, None] - e[1] / l_[1][:, None]).max(1).mean() > .16:
                continue
            for J in (a, c):
                J = J[(P[J, 1] >= y0 - .006) & (P[J, 1] <= y1 + .006)]
                y = np.round(P[J, 1], 2)
                nuevo[J, :3] = np.stack([(np.interp(y, f[0][0], f[0][1][:, w]) + np.interp(y, f[1][0], f[1][1][:, w])) / 2 for w in range(3)], 1)
            metros += (y1 - y0) * (r.max() > 1.3)
            hechas += 1
        for i, g in enumerate(L):
            m = quien == i
            K_ = g[0].col.reshape(-1, 4)
            K_[s[m]] = nuevo[m]
            g[0].col = K_.ravel()
    for L in G.values():
        for g in L:
            g[0].col = g[0].col.tolist()
    print(f'[ja_suelo] juntas de paño igualadas: {hechas} ({metros:.0f} m con un salto de más de 1,3)')
