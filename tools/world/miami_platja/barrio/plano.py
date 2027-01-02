"""plano.py: un trazado es una lista de elementos (polígonos en metros, con alto y tipo) que se pinta en orden sobre el relieve y el Catastro.
`rejilla()` lo pasa a casillas de 0,5 m (suelo, tapa, techos, por dónde se anda) y `coberturas()` saca los sitios donde cubrirse."""
import math

import numpy as np

from base import CRATER, PARCELAS, PARTES, RADIO, terreno

P, NADA = .5, 1e9
# clase: largo, fondo y alto
CLASES = dict(
    coche=(4.4, 1.8, 1.45), furgoneta=(5.4, 2.1, 2.4), camion=(8.0, 2.5, 3.2), autobus=(12.0, 2.55, 3.1), grua=(7.5, 2.5, 3.2), contenedor=(6.0, 2.4, 2.6),
    maceton=(1.5, 1.5, 1.3), jardinera=(3.0, 1.0, .95), murete=(4.0, .5, 1.1), setoalto=(4.0, 1.2, 2.3), banco=(3.0, .7, .9), pila=(2.4, 1.2, 1.2), basura=(1.9, 1.3, 1.5),
    puesto=(3.0, 2.2, 2.6), marquesina=(4.5, 1.6, 2.6), andamio=(3.0, 1.2, 4.6), mostrador=(3.0, .8, 1.1), estante=(3.0, .8, 2.2), mesa=(1.6, 1.0, .8), torno=(2.0, 2.0, 1.1),
    columna=(.6, .6, 3.0), tronco=(.6, .6, 6.0))


def rect(x, z, a, f, r=0):
    """Rectángulo de largo a y fondo f, con el largo girado r grados desde +x hacia +z."""
    c, s = math.cos(math.radians(r)), math.sin(math.radians(r))
    return [(round(x + u * c - w * s, 2), round(z + u * s + w * c, 2)) for u, w in ((-a / 2, -f / 2), (a / 2, -f / 2), (a / 2, f / 2), (-a / 2, f / 2))]


def caja(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


class Plano:
    X0, Z0, NX, NZ = -125.0, -145.0, 500, 580

    def __init__(s, id, limite):
        s.id, s.limite, s.E, s.S = id, limite, [], dict(A=[], B=[], F=[])
        s.bases, s.bocas, s.sitios, s.separa, s.carriles = {}, {}, [], [], []
        s.xs, s.zs = s.X0 + (np.arange(s.NX) + .5) * P, s.Z0 + (np.arange(s.NZ) + .5) * P
        s.X, s.Z = np.meshgrid(s.xs, s.zs)
        for q in PARTES:
            a = q['anillos'][0]
            if s._lejos(a):
                continue
            if (q['plantas'] or 0) < 1:
                s.pon('patio_catastro', a, 0, base=True, huecos=q['anillos'][1:])
            else:
                s.pon('edificio', a, max(3.0, (q['alto'] or [0, 3.2 * q['plantas']])[1]), base=True, huecos=q['anillos'][1:], plantas=q['plantas'])
        for q in PARCELAS:
            if not s._lejos(q[0]):
                s.pon('parcela', q[0], 2.25, base=True)

    def _lejos(s, anillo):
        a = np.array(anillo)
        return a[:, 0].max() < s.X0 or a[:, 0].min() > -s.X0 or a[:, 1].max() < s.Z0 or a[:, 1].min() > -s.Z0

    # ------------------------------------------------------------------------------------------------ elementos
    def pon(s, tipo, poli, alto=0, **k):
        s.E.append(dict(tipo=tipo, poli=[(round(float(x), 2), round(float(z), 2)) for x, z in poli], alto=alto, **k))
        return s.E[-1]

    def _tira(s, tipo, pts, alto, g, **k):
        for (x, z), (X, Z) in zip(pts, pts[1:]):
            s.pon(tipo, rect((x + X) / 2, (z + Z) / 2, math.hypot(X - x, Z - z) + g, g, math.degrees(math.atan2(Z - z, X - x))), alto, **k)

    def pieza(s, clase, x, z, r=0, largo=None, alto=None, cob=True, **k):
        """Objeto suelto. cob: si sirve para cubrirse."""
        a, f, h = CLASES[clase]
        return s.pon('pieza', rect(x, z, largo or a, f, r), alto or h, clase=clase, x=x, z=z, rumbo=r, largo=largo or a, fondo=f, cob=cob, **k)

    def muro(s, pts, alto=2.4, g=.5, **k):
        s._tira('muro', pts, alto, g, **k)

    def reja(s, pts, g=.5, **k):
        """No se pasa, pero se ve y se dispara a través."""
        s._tira('reja', pts, 0, g, **k)

    def peto(s, pts, alto=1.1, g=.5, **k):
        s._tira('peto', pts, alto, g, **k)

    def sala(s, poli, techo=2.9, nombre='', **k):
        return s.pon('sala', poli, techo, nombre=nombre, **k)

    def patio(s, poli, nombre='', **k):
        return s.pon('patio', poli, 0, nombre=nombre, **k)

    def macizo(s, poli, alto=6, **k):
        return s.pon('macizo', poli, alto, **k)

    def azotea(s, poli, sobre, nombre='', **k):
        return s.pon('azotea', poli, sobre, nombre=nombre, **k)

    def puerta(s, x, z, r=0, ancho=2.0, fondo=2.8, alto=2.2, **k):
        return s.pon('puerta', rect(x, z, max(ancho, 2.0), fondo, r), alto, **k)

    def hueco(s, x, z, r=0, ancho=2.4, fondo=2.6, **k):
        return s.pon('hueco', rect(x, z, ancho, fondo, r), 0, **k)

    def ventana(s, x, z, r=0, ancho=1.6, fondo=2.0, alfeizar=1.0, alto=2.1, **k):
        return s.pon('ventana', rect(x, z, ancho, fondo, r), alto, alfeizar=alfeizar, **k)

    def escalera(s, x0, z0, x1, z1, ancho, sube, **k):
        r = rect((x0 + x1) / 2, (z0 + z1) / 2, math.hypot(x1 - x0, z1 - z0), ancho, math.degrees(math.atan2(z1 - z0, x1 - x0)))
        return s.pon('escalera', r, sube, de=(x0, z0), a=(x1, z1), **k)

    def pino(s, x, z, r=4.5):
        s.pon('copa', [(round(x + r * math.cos(i * math.pi / 6), 1), round(z + r * math.sin(i * math.pi / 6), 1)) for i in range(12)], 9, bajo=3.6)
        s.pieza('tronco', x, z, cob=False)

    def crater(s, alto=2.2):
        s.pon('crater', [(CRATER[0] + RADIO * math.cos(i * math.pi / 12), CRATER[1] + RADIO * math.sin(i * math.pi / 12)) for i in range(24)], alto, c=CRATER)

    # ------------------------------------------------------------------------------------------------ rejilla
    def masc(s, poli):
        """Casillas cuyo centro cae dentro del polígono: (trozo de la rejilla, máscara)."""
        a = np.array(poli, float)
        i0, i1 = max(0, int((a[:, 0].min() - s.X0) / P) - 1), min(s.NX, int((a[:, 0].max() - s.X0) / P) + 2)
        j0, j1 = max(0, int((a[:, 1].min() - s.Z0) / P) - 1), min(s.NZ, int((a[:, 1].max() - s.Z0) / P) + 2)
        if i0 >= i1 or j0 >= j1:
            return (slice(0, 0), slice(0, 0)), np.zeros((0, 0), bool)
        X, Z = s.X[j0:j1, i0:i1], s.Z[j0:j1, i0:i1]
        m = np.zeros(X.shape, bool)
        for (x1, z1), (x2, z2) in zip(a, np.roll(a, -1, 0)):
            if z1 != z2:
                m ^= ((z1 > Z) != (z2 > Z)) & (X < (x2 - x1) * (Z - z1) / (z2 - z1) + x1)
        return (slice(j0, j1), slice(i0, i1)), m

    def rejilla(s):
        """dict de capas: F0 suelo, T0 remate de lo que estorba, LO y HI bajo y cima del techo, F1 suelo de arriba (la torre), W0 y W1 por dónde se anda
        abajo y arriba quitando lo que ocupa el cuerpo, L0 y L1 sin quitarlo, ZO base (1 = A, 2 = B), dentro = zona jugable."""
        G = terreno(s.X, s.Z).astype(np.float32)
        F0, T0, F1 = G.copy(), G.copy(), np.zeros_like(G)
        LO, HI = np.full(G.shape, NADA, np.float32), np.full(G.shape, -NADA, np.float32)
        W0, W1, dentro = (np.zeros(G.shape, bool) for _ in range(3))
        v, m = s.masc(s.limite)
        dentro[v] = m
        W0 |= dentro
        for e in s.E:                                         # las parcelas primero: dentro no se pisa salvo que se abra; en la linde, tapia
            if e['tipo'] != 'parcela':
                continue
            v, m = s.masc(e['poli'])
            W0[v] &= ~m
            r = np.pad(m, 1)
            b = m & ~(r[:-2, 1:-1] & r[2:, 1:-1] & r[1:-1, :-2] & r[1:-1, 2:])
            T0[v] = np.where(b, np.maximum(T0[v], G[v] + e['alto']), T0[v])
        for e in s.E:
            t, h = e['tipo'], e['alto']
            if t in ('parcela', 'patio_catastro'):
                continue
            v, m = s.masc(e['poli'])
            if not m.any():
                continue
            g, f0, t0, lo, hi, f1, w0, w1 = (a[v] for a in (G, F0, T0, LO, HI, F1, W0, W1))
            if t in ('edificio', 'macizo'):
                for q in e.get('huecos', []):
                    vv, mm = s.masc(q)
                    k = np.zeros(G.shape, bool)
                    k[vv] = mm
                    m = m & ~k[v]
                t0[m] = np.maximum(t0[m], g[m] + h) if t == 'edificio' else f0[m] + h
                lo[m], hi[m], w0[m], w1[m] = NADA, -NADA, 0, 0
            elif t == 'muro':
                m &= t0 < f0 + h
                t0[m], w0[m] = f0[m] + h, 0
            elif t == 'pieza':
                k = m & (t0 < f0 + h)
                t0[k], w0[k] = f0[k] + h, 0
            elif t == 'sala':
                top = np.maximum(t0, np.where(hi > 0, hi, 0))
                f0[m] = g[m]
                lo[m] = f0[m] + h
                hi[m] = np.maximum(top, f0 + h + .3)[m]
                t0[m], w0[m], w1[m] = f0[m], 1, 0
            elif t == 'patio':
                f0[m] = g[m]
                t0[m], lo[m], hi[m], w0[m], w1[m] = f0[m], NADA, -NADA, 1, 0
            elif t == 'puerta':
                k = m & (t0 > f0 + .3)
                hi[k] = np.maximum(hi[k], t0[k])
                lo[k] = np.minimum(lo[k], f0[k] + h)
                t0[k], w0[m] = f0[k], 1
            elif t == 'hueco':
                k = m & (t0 > f0 + .3)
                t0[k], lo[k], hi[k], w0[m] = f0[k], NADA, -NADA, 1
            elif t == 'ventana':
                k = m & (t0 > f0 + .3)
                hi[k] = np.maximum(hi[k], t0[k])
                lo[k] = np.minimum(lo[k], f0[k] + h)
                t0[k], w0[k] = f0[k] + e['alfeizar'], 0
            elif t == 'reja':
                w0[m] = 0
            elif t == 'azotea':
                c = float(np.median(g[m])) + h
                f1[m], w1[m] = c, 1
                bajo = w0 & m
                lo[bajo], hi[bajo] = np.minimum(lo[bajo], c - .35), c
                k = m & ~w0
                t0[k], lo[k], hi[k] = c, NADA, -NADA
                e['cota'] = round(c, 2)
            elif t == 'peto':
                k = m & (f1 > 0)
                w1[k], hi[k], lo[k] = 0, np.maximum(hi[k], f1[k] + h), np.minimum(lo[k], f1[k] - .3)
            elif t == 'escalera':
                (x, z), (X, Z) = e['de'], e['a']
                u = ((s.X[v] - x) * (X - x) + (s.Z[v] - z) * (Z - z)) / ((X - x) ** 2 + (Z - z) ** 2)
                f0[m] = (float(terreno(x, z)) + np.clip(u, 0, 1) * h)[m]
                t0[m], lo[m], hi[m], w0[m], w1[m] = f0[m], NADA, -NADA, 1, 0
            elif t == 'copa':
                k = m & (lo > 1e8) & (t0 < g + e['bajo']) & ~w1
                lo[k], hi[k] = g[k] + e['bajo'], g[k] + h
            elif t == 'crater':                               # anillo de hormigón: alto por el suroeste, casi a ras por el nordeste
                x, z = s.X[v] - e['c'][0], s.Z[v] - e['c'][1]
                c = np.cos(np.arctan2(z, x) - math.atan2(.72, -.45))
                f0[m] = (g + np.interp(c, [-1, -.35, .2, .75, 1], [.35, .6, 1.5, h, h]) * np.interp(np.hypot(x, z), [0, 3.6, 7.4, 8.4, 12.4], [0, 0, 1, 1, 0]))[m]
                t0[m] = np.maximum(t0, f0)[m]
        W0 &= dentro
        W1 &= dentro

        def sin_cuerpo(W, F, otro):
            """El soldado ocupa 35 cm: fuera lo que toca de lado con un estorbo o con un escalón de más de medio metro."""
            r = W.copy()
            for d, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
                n, o = np.roll(~W, d, ax), otro(d, ax)
                r &= ~(n & ~o) & (~(np.abs(np.roll(F, d, ax) - F) > .5) | n | o)
            return r
        R0 = sin_cuerpo(W0, F0, lambda d, ax: np.roll(W1, d, ax) & (np.abs(np.roll(F1, d, ax) - F0) < .5))
        R1 = sin_cuerpo(W1, F1, lambda d, ax: np.roll(W0, d, ax) & (np.abs(np.roll(F0, d, ax) - F1) < .5))
        ZO = np.zeros(G.shape, np.uint8)
        for k, b in (('A', 1), ('B', 2)):
            v, m = s.masc(s.bases[k])
            ZO[v] |= (m * b).astype(np.uint8)
        s.R = dict(F0=F0, T0=T0, LO=LO, HI=HI, F1=F1, W0=R0, W1=R1, L0=W0, L1=W1, ZO=ZO, dentro=dentro)
        return s.R

    # ------------------------------------------------------------------------------------------------ coberturas
    def coberturas(s):
        """[(x, y, z, nx, nz, alto)]: los lados de las piezas y las esquinas de lo alto, aclarados con la separación de `separa`. La normal va hacia quien se cubre."""
        R, C = s.R, []

        def casilla(x, z):
            return int((z - s.Z0) / P), int((x - s.X0) / P)

        def pisa(x, z):
            j, i = casilla(x, z)
            if not (0 <= j < s.NZ and 0 <= i < s.NX):
                return None
            return float(R['F0'][j, i]) if R['W0'][j, i] else float(R['F1'][j, i]) if R['W1'][j, i] else None
        for e in s.E:
            if e['tipo'] != 'pieza' or not e.get('cob', True) or e['alto'] < .9:
                continue
            a, f, r = e['largo'], e['fondo'], math.radians(e['rumbo'])
            c, q = math.cos(r), math.sin(r)
            n = max(1, round(a / 3.5))
            L = [((k + .5) / n * a - a / 2, g * (f / 2 + .55), 0, g) for k in range(n) for g in (1, -1)]
            if e['alto'] > 1.6 and a > 3:
                L = [(u * (a / 2 - .35), g * (f / 2 + .55), 0, g) for u in (1, -1) for g in (1, -1)]
            if f > 1.4:
                L += [(g * (a / 2 + .55), 0, g, 0) for g in (1, -1)]
            for u, w, nu, nw in L:
                x, z = e['x'] + u * c - w * q, e['z'] + u * q + w * c
                y = pisa(x, z)
                if y is not None:
                    C.append((round(x, 2), round(y, 2), round(z, 2), round(nu * c - nw * q, 3), round(nu * q + nw * c, 3), e['alto']))
        # jambas y esquinas: casillas pisables con pared alta al lado que se acaba
        W, T, F, E = R['W0'], R['T0'] > R['F0'] + 1.5, R['F0'], []
        for dz, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            pared = np.roll(T, (-2 * dz, -2 * dx), (0, 1))
            for lz, lx in ((dx, dz), (-dx, -dz)):
                b = (-2 * dz - 3 * lz, -2 * dx - 3 * lx)
                abierto = ~np.roll(T, b, (0, 1)) & np.roll(W, b, (0, 1)) & np.roll(W, (-2 * lz, -2 * lx), (0, 1))
                E += [(s.xs[i], float(F[j, i]), s.zs[j], -dx, -dz, 2.4) for j, i in zip(*np.nonzero(W & pared & abierto))]
        E.sort(key=lambda c: (round(c[0] * 7919) ^ round(c[2] * 104729)) % 9973)
        C += [(round(a, 2), round(b, 2), round(c, 2), d, f, h) for a, b, c, d, f, h in E]
        sep = np.full(R['W0'].shape, 2.6)
        for poli, d in s.separa:
            v, m = s.masc(poli)
            sep[v] = np.where(m, d, sep[v])
        out = []
        for c in C:
            d = sep[casilla(c[0], c[2])] * (1.0 if c[5] < 1.6 else 1.35)
            if all((c[0] - o[0]) ** 2 + (c[2] - o[2]) ** 2 > d * d or abs(c[1] - o[1]) > 1.5 for o in out):
                out.append(c)
        s.cob = [tuple(float(v) for v in c) for c in out]
        return s.cob
