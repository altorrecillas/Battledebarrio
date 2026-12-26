"""Furgón de techo alto (mp_furgon_01) y camión de caja (mp_camion_01) de la feria y del reparto, sacados de la furgoneta mp_coche_03.

    blender -b --factory-startup -t 3 -P tools/world/miami_platja/vehiculos/furgones.py -- <trabajo> [mp_furgon_01,mp_camion_01] [--rapido]
    python3 tools/world/miami_platja/vehiculos/furgones.py glb <trabajo> <salida> [ids]

La carrocería de la furgoneta (tools/blender/env/costa_veh) se estira: más larga entre la puerta y la rueda de atrás y con el techo levantado sobre la caja.
Del camión es la cabina, cortada detrás de la puerta; el bastidor y la caja se construyen aquí. Los dos usan el atlas común de los coches y las mismas dos hojas
de suciedad y lunas (archivos sueltos mp_furgones_*.webp), así que un vehículo más solo cuesta su malla. Sin nodo COL: la colisión es la caja que ya pone el mapa.
Ejes de Blender: frente en -Y, Z arriba. Formas inventadas, sin marca.
"""
import json
import os
import shutil
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(RAIZ, 'tools', 'blender', 'env'))

LARGO, ANCHO, ALTO = 5.20, 1.12, 2.58                  # furgón: largo, escala de la furgoneta y altura del techo
CAB, CORTE = 1.21, 0.165                                # camión: escala de la cabina y por dónde se corta (metros de la furgoneta)
TECHO = 1.822


def liso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * t * (t * (t * 6 - 15) + 10)


# ------------------------------------------------------------------------------------------------ mallas
def parte_aristas(t, dentro, largo):
    """Parte por la mitad las aristas de más de `largo` metros que caen en la zona (la decisión es de la arista: no abre grietas)."""
    for _ in range(6):
        P, T = t['P'], t['T']
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
        u, inv = np.unique(e, axis=0, return_inverse=True)
        inv = inv.reshape(3, -1)
        m = (P[u[:, 0]] + P[u[:, 1]]) / 2
        corta = (np.linalg.norm(P[u[:, 0]] - P[u[:, 1]], axis=1) > largo) & dentro(m)
        if not corta.any():
            break
        nuevo = np.full(len(u), -1)
        nuevo[corta] = len(P) + np.arange(corta.sum())
        a, c = u[corta, 0], u[corta, 1]
        for k in ('P', 'N', 'UV', 'ao'):
            t[k] = np.concatenate([t[k], (t[k][a] + t[k][c]) / 2])
        t['N'] /= np.maximum(np.linalg.norm(t['N'], axis=1, keepdims=True), 1e-9)
        out = []
        for i, (p, q, r) in enumerate(T):
            x, y, z = nuevo[inv[0, i]], nuevo[inv[1, i]], nuevo[inv[2, i]]      # medios de pq, qr, rp
            n = (x >= 0) + (y >= 0) + (z >= 0)
            if n == 0:
                out.append((p, q, r))
            elif n == 3:
                out += [(p, x, z), (x, q, y), (z, y, r), (x, y, z)]
            else:
                while (n == 1 and x < 0) or (n == 2 and z >= 0):               # gira hasta dejar el caso en su postura
                    p, q, r, x, y, z = q, r, p, y, z, x
                out += [(p, x, r), (x, q, r)] if n == 1 else [(x, q, y), (p, x, y), (p, y, r)]
        t['T'] = np.array(out, int)


def deforma(M, f, h=1e-4):
    """Lleva la malla por f(P) → P; las normales, con la inversa traspuesta del jacobiano."""
    for t in M.tr:
        P, N = t['P'], t['N']
        J = np.stack([(f(P + np.eye(3)[i] * h) - f(P - np.eye(3)[i] * h)) / (2 * h) for i in range(3)], 2)      # dF_a / dx_i
        n = np.linalg.solve(np.transpose(J, (0, 2, 1)), N[:, :, None])[:, :, 0]
        t['P'], t['N'] = f(P), n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return M


def recorta(M, y, fuera=()):
    """Deja solo lo que queda por delante del plano Y = y."""
    from costa_veh.malla import Malla
    R = Malla()
    for t in M.tr:
        P, T = t['P'], t['T']
        if t['et'] in fuera:
            continue
        s = P[:, 1] - y
        den = (s[T] <= 0).sum(1)
        q = T[den == 3]
        cam = {k: [t[k]] for k in ('P', 'N', 'UV', 'ao')}
        n, tri = len(P), list(map(tuple, q))
        for a, b, c in T[(den == 1) | (den == 2)]:
            while not (s[a] <= 0 and (s[b] > 0) == (s[c] > 0)) and not (s[a] > 0 and s[b] <= 0 and s[c] <= 0):
                a, b, c = b, c, a
            i = []
            for p in (b, c):
                w = s[a] / (s[a] - s[p])
                for k in cam:
                    cam[k].append((t[k][a] * (1 - w) + t[k][p] * w)[None])
                i.append(n)
                n += 1
            tri += [(a, i[0], i[1])] if s[a] <= 0 else [(b, c, i[1]), (b, i[1], i[0])]
        if tri:
            r = {k: np.concatenate(v) for k, v in cam.items()}
            R.tr.append(dict(r, T=np.array(tri, int), mat=t['mat'], et=t['et']))
    return R


def furgoneta(nivel):
    from costa_veh import modelos, monta
    s = modelos.COCHES['mp_coche_03']()
    s.antena = None
    if not hasattr(furgoneta, 'hoja'):
        furgoneta.hoja = None
    M, sitios = monta.monta(s, nivel)
    return s, M, sitios


def cuenta(M):
    d = {}
    for t in M.tr:
        d[t['et']] = d.get(t['et'], 0) + len(t['T'])
    return dict(sorted(d.items(), key=lambda q: -q[1]))


DE_LEJOS = {   # nivel: {nivel del que se toma: piezas}. De cerca basta el nivel siguiente para lo de dentro y las ruedas; a 13 m, el último para casi todo lo menudo
    0: {1: ('forro', 'asiento', 'volante', 'salpicadero', 'puerta_int', 'palanca', 'cinturon', 'escape', 'rueda', 'faro_int', 'paso', 'lama')},
    1: {2: ('forro', 'asiento', 'volante', 'salpicadero', 'puerta_int', 'palanca', 'cinturon', 'escape', 'faro_int', 'espejo', 'piloto_int', 'negro', 'tirador', 'paso', 'hueco', 'tunel', 'pantalla', 'lama', 'limpia')},
    2: {}}
FUERA = {1: ('bisagra', 'retro', 'visera', 'pantalla'), 2: ('hueco', 'paso', 'piloto_int', 'forro', 'junta', 'retro', 'guia', 'vierteaguas')}
MONTADAS = {}


def mezcla(nivel):
    """La furgoneta de un nivel, con lo que apenas se ve tomado de uno más basto y sin el forro de la caja ciega."""
    import copy
    for n in (nivel, *DE_LEJOS[nivel]):
        if n not in MONTADAS:
            MONTADAS[n] = furgoneta(n)
    s, M, sit = MONTADAS[nivel]
    M = M.copia()
    for n, que in DE_LEJOS[nivel].items():
        M.tr = [t for t in M.tr if t['et'] not in que] + [t for t in MONTADAS[n][1].copia().tr if t['et'] in que]
    for t in M.tr:
        if t['et'] == 'forro':
            t['T'] = t['T'][t['P'][t['T']][:, :, 1].min(1) < .55]
    M.tr = [t for t in M.tr if len(t['T']) and t['et'] not in FUERA.get(nivel, ())]
    return s, M, copy.deepcopy(sit)


# ------------------------------------------------------------------------------------------------ furgón
def f_furgon(P):
    x, y, z = P.T
    k = ANCHO
    mas = LARGO - 4.325 * k
    sube = (ALTO - TECHO * k)
    a = liso(0.10, 0.42, y)                                             # delante solo sube el casquete del techo; detrás, todo lo que pasa de la cintura
    z0, z1 = 1.665 * (1 - a) + 1.24 * a, 1.80 * (1 - a) + 1.66 * a
    dz = sube * liso(-0.34, 0.30, y) * np.clip((z - z0) / (z1 - z0), 0, 1) ** 1.0
    x2 = x * (1 + 0.035 * liso(1.2, 1.9, z) * a)                        # costados algo más a plomo arriba
    y2 = y * k + mas * liso(0.18, 0.92, y)
    return np.stack([x2 * k, y2 - mas / 2 - 0.02, z * k + dz], 1)


def furgon(nivel, S, A, mt):
    s, M, sit = mezcla(nivel)
    zona = lambda P: (P[:, 1] > -0.50) & (P[:, 1] < .52) & (P[:, 2] > 1.12)                       # noqa: E731
    for t in M.tr:
        if t['mat'] in ('paint', 'glass'):
            parte_aristas(t, zona, (0.13, 0.20, 0.34)[nivel])
    deforma(M, f_furgon)
    for q in sit:                                                       # matrículas, en ejes de glTF
        p = f_furgon(np.array([[q['p'][0], -q['p'][2], q['p'][1]]]))[0]
        q['p'] = [round(float(v), 4) for v in (p[0], p[2], -p[1])]
    k = ANCHO
    if nivel < 2:                                                       # moldura negra de los costados, guía de la corredera ya la trae la furgoneta; canto del techo con sus nervios
        for y in np.linspace(0.05, 2.15, 5 if nivel == 0 else 3):
            c = np.array([[u, y - 0.0, ALTO + 0.004 - 0.055 * (u / 0.9) ** 2] for u in np.linspace(-0.72, 0.72, 5)])
            M.suma(S.tubo(c, 1.0, 4, lambda P, N: np.full((len(P), 2), 0.62), mat='paint', et='nervio', perfil=[(-0.035, -0.012), (0.035, -0.012), (0.018, 0.012), (-0.018, 0.012)], arriba=(0, 0, 1)))
    return M, sit


# ------------------------------------------------------------------------------------------------ camión
def u_pintura(P, N, caja):
    """UV de un paño grande de la caja en la hoja de pintura: abajo salpicado, con chorretones; el techo, polvo en manchas."""
    a, b = caja
    f = (P - a) / np.maximum(b - a, 1e-6)
    n = np.abs(N)
    U = np.empty((len(P), 2))
    lado, techo = n[:, 0] > .7, n[:, 2] > .7
    frente = ~(lado | techo)
    U[lado] = np.stack([(290 + 480 * f[lado, 1]) / 1024, (382 - 330 * f[lado, 2]) / 1024], 1)
    U[frente] = np.stack([(520 + 250 * f[frente, 0]) / 1024, (376 - 330 * f[frente, 2]) / 1024], 1)
    U[techo] = np.stack([(120 + 700 * f[techo, 1]) / 1024, (410 + 360 * f[techo, 0]) / 1024], 1)
    return U


def caja12(S, dim, r, que, mat='comun', et='', sin=()):
    """La caja de solidos.py sin chaflán: 12 triángulos, para lo que se ve de lejos."""
    h = np.asarray(dim, float) / 2
    P, N, T = [], [], []
    for e in range(3):
        for sg in (-1, 1):
            if '-+'[(sg + 1) // 2] + 'xyz'[e] in sin:
                continue
            a, b = (e + 1) % 3, (e + 2) % 3
            n = len(P)
            for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3)
                p[e], p[a], p[b] = sg * h[e], sa * h[a], sb * h[b]
                P.append(p)
                N.append(np.eye(3)[e] * sg)
            T += [(n, n + 1, n + 2), (n, n + 2, n + 3)] if sg > 0 else [(n, n + 2, n + 1), (n, n + 3, n + 2)]
    return S.pieza(np.array(P), np.array(N), T, que, mat=mat, et=et)


def camion(nivel, S, A, mt):
    from costa_veh import piezas as Z
    from costa_veh.malla import Malla, mr
    s, M, sit = mezcla(nivel)
    M = recorta(M, CORTE, fuera=('escape', 'bisagra', 'piloto_int'))
    M.tr = [t for t in M.tr if not (t['et'] == 'placa' and t['P'][:, 1].mean() > 0)]
    CJ = S.caja if nivel == 0 else lambda *q, **w: caja12(S, *q, **w)
    k, dy = CAB, -3.80 + 2.12 * CAB
    M.mueve(np.diag([k, k, k, 1.0]))
    M.mueve(mt(0, dy, 0))
    y0 = CORTE * k + dy                                                  # trasera de la cabina
    # pared de atrás de la cabina, siguiendo su contorno
    an = np.radians(np.linspace(-62, 242, (40, 22, 14)[nivel]))
    O = np.stack([np.cos(an) * 2.2, np.full(len(an), CORTE), 0.95 + np.sin(an) * 2.2], 1)
    D = np.stack([-np.cos(an), np.zeros(len(an)), -np.sin(an)], 1)
    Q, ok = s.rayo(O, D)
    Q = Q[ok] * k + [0, dy, 0]
    M.suma(S.lamina(Q, lambda P, N: np.full((len(P), 2), .66), normal=(0, 1, 0), mat='paint', et='trasera'))
    M.suma(S.lamina(Q - [0, .03, 0], 'negro', normal=(0, -1, 0), et='forro'))
    if nivel < 2:
        M.suma(CJ((1.05, .02, .42), .008, 'vidrio_neg', et='luneta').mueve(mt(0, y0 + .002, 1.72)))
    # ---- caja
    a, b = np.array([-1.235, y0 + .10, 1.00]), np.array([1.235, 3.70, 3.37])
    pin = lambda P, N: u_pintura(P, N, (-(b - a) / 2, (b - a) / 2))                                                      # noqa: E731
    c, d = (a + b) / 2, b - a
    M.suma(CJ(d - [.03, .03, .03], .02, pin, mat='paint', et='caja').mueve(mt(*c)))
    per = 'plast_claro'
    g = .055
    for sx in (-1, 1):                                                                              # marcos: largueros de arriba y de abajo y esquinas
        M.suma(CJ((g, d[1], .13), .010, per, et='marco').mueve(mt(sx * (b[0] - g / 2 + .004), c[1], a[2] + .065)))
        M.suma(CJ((g, d[1], .085), .022, per, et='marco').mueve(mt(sx * (b[0] - g / 2 + .004), c[1], b[2] - .040)))
        for y in (a[1] + g / 2 - .004, b[1] - g / 2 + .004):
            M.suma(CJ((g, g, d[2]), .018, per, et='marco').mueve(mt(sx * (b[0] - g / 2 + .004), y, c[2])))
    for y in (a[1] + g / 2 - .004, b[1] - g / 2 + .004):
        for z in (a[2] + .065, b[2] - .040):
            M.suma(CJ((d[0] - .1, g, .11), .010, per, et='marco').mueve(mt(0, y, z)))
    if nivel < 2:
        n = 4
        for sx in (-1, 1):                                                                          # juntas de los paneles con su tira remachada, y luces de gálibo
            for i in range(1, n):
                y = a[1] + d[1] * i / n
                M.suma(CJ((.010, .042, d[2] - .2), .003, per, et='junta', sin=('-x' if sx > 0 else '+x', '-z', '+z')).mueve(mt(sx * (b[0] - .012), y, c[2])))
            for y in np.linspace(a[1] + .3, b[1] - .25, 4) if nivel == 0 else ():
                M.suma(CJ((.012, .10, .038), .005, 'ambar', et='luz').mueve(mt(sx * (b[0] + .006), y, a[2] + .065)))
            for y, q in ((a[1] - .004, 'blanco'), (b[1] + .006, 'rojo')):
                M.suma(CJ((.09, .016, .035), .004, q, et='luz').mueve(mt(sx * (b[0] - .16), y, b[2] - .045)))
    # puertas de atrás
    y = b[1] + .004
    for z0_, z1_, x0, x1 in ((a[2] + .13, b[2] - .09, -.008, .008), (a[2] + .125, a[2] + .137, -1.17, 1.17), (b[2] - .097, b[2] - .085, -1.17, 1.17), (a[2] + .13, b[2] - .09, -1.175, -1.160), (a[2] + .13, b[2] - .09, 1.160, 1.175)):
        P = np.array([(x0, y - .010, z0_), (x1, y - .010, z0_), (x1, y - .010, z1_), (x0, y - .010, z1_)])
        M.suma(S.lamina(P, 'goma_n', normal=(0, 1, 0), et='junta'))
    if nivel < 2:
        for x in (-.82, -.20, .20, .82):                                                            # barras de cierre con sus levas y sus empuñaduras
            M.suma(S.tubo([(x, y + .024, a[2] + .07), (x, y + .024, b[2] - .05)], .0125, (6, 4)[nivel], 'acero', et='barra', arriba=(1, 0, 0)))
            if nivel == 0:
                for z in (a[2] + .16, 1.75, 2.55, b[2] - .14):
                    M.suma(CJ((.075, .034, .045), .006, 'acero', et='barra').mueve(mt(x, y + .014, z)))
            M.suma(CJ((.30, .020, .030), .006, 'acero', et='barra').mueve(mt(x + (.15 if x < 0 and x > -.5 or x > .5 else -.15), y + .040, 1.62)))
        for sx in (-1, 1):
            for z in np.linspace(a[2] + .30, b[2] - .28, 4):                                        # bisagras
                M.suma(CJ((.16, .022, .060), .005, 'plast_gris', et='bisagra').mueve(mt(sx * 1.155, y + .008, z)))
    # ---- bastidor
    for sx in (-1, 1):
        M.suma(CJ((.08, 3.70 - y0 + .55, .19), .008, 'plast_osc', et='bastidor').mueve(mt(sx * .42, (3.70 + y0 - .55) / 2, .74)))
        M.suma(CJ((.07, d[1] - .1, .12), .008, 'tapiz_claro' if nivel else 'plast_gris', et='bastidor').mueve(mt(sx * .42, c[1], .90)))
    for y in np.linspace(a[1] + .12, b[1] - .12, 6 if nivel < 2 else 2):
        M.suma(CJ((d[0] - .1, .07, .075), .006, 'plast_osc', et='bastidor').mueve(mt(0, y, .958)))
    ye, R = 1.78, .385                                                                              # eje de atrás, de ruedas gemelas
    for sg in (1, -1):
        for x, nv in ((1.055, min(2, nivel + 1)), (.775, 2)):
            q = Z.rueda(R, .225, .235, s.llanta, nv)
            q.mueve(mr('x', 35 + 60 * sg))
            for t in q.tr:
                t['P'][:, 2] = np.maximum(t['P'][:, 2], -R + .004)
            if sg < 0:
                q.mueve(mr('z', 180))
            M.suma(q.mueve(mt(sg * x, ye, R - .004)))
        t_ = np.radians(np.linspace(12, 168, (11, 7, 4)[nivel]))                                    # guardabarros y faldilla
        r = R + .085
        X = lambda x, r_=r: np.stack([np.full(len(t_), x), ye + r_ * np.cos(t_), R + r_ * np.sin(t_)], 1)   # noqa: E731
        M.suma(S.cinta(X(sg * .62), X(sg * 1.215), 'plast_osc', normal=lambda P: P - [0, ye, R], et='paso'))
        M.suma(S.cinta(X(sg * .62, r - .012), X(sg * 1.215, r - .012), 'negro', normal=lambda P: [0, ye, R] - P, et='paso'))
        M.suma(S.cinta(X(sg * 1.215, r), X(sg * 1.215, r - .045), 'plast_osc', normal=(sg, 0, 0), et='paso'))
        yf = ye + r * np.cos(t_[0]) + .01
        M.suma(CJ((.56, .012, .40), .004, 'goma_n', et='faldilla').mueve(mt(sg * .92, yf, .46)))
        for z in (.50, .78):                                                                        # defensas laterales
            M.suma(CJ((.035, 1.55, .095), .010, per, et='defensa').mueve(mt(sg * 1.16, .33, z)))
        for y in (-.30, .95):
            M.suma(CJ((.05, .05, .50), .008, 'plast_osc', et='defensa').mueve(mt(sg * 1.12, y, .73)))
    M.suma(S.tubo([(-.7, ye, R), (.7, ye, R)], .07, (8, 6, 4)[nivel], 'plast_osc', et='bastidor', arriba=(0, 0, 1)))
    M.suma(S.bulto((.30, .34, .32), .7, .8, (12, 8, 5)[nivel], (6, 4, 3)[nivel], 'plast_osc', et='bastidor').mueve(mt(0, ye, R)))
    M.suma(CJ((.42, .82, .40), .05, 'plast_osc', et='deposito').mueve(mt(.80, .25, .66)))                      # depósito y cajón de herramientas
    M.suma(CJ((.42, .62, .40), .012, 'plast_gris', et='deposito').mueve(mt(-.80, .20, .66)))
    if nivel == 0:
        for y in (.02, .48):
            M.suma(CJ((.445, .045, .42), .05, 'acero', et='deposito').mueve(mt(.80, y, .66)))
        M.suma(CJ((.012, .10, .04), .004, 'acero', et='deposito').mueve(mt(-1.014, .20, .76)))
        M.suma(S.tubo([(-.50, y0 + .2, .55), (-.52, .9, .50), (-.75, 1.1, .50), (-1.05, 1.18, .48)], .032, 8, 'escape', et='escape', tapa=True))
    # parachoques de atrás con las luces y la matrícula
    M.suma(CJ((2.36, .10, .13), .015, 'plast_osc', et='defensa').mueve(mt(0, 3.72, .52)))
    for sx in (-1, 1):
        M.suma(CJ((.06, .06, .34), .006, 'plast_osc', et='defensa').mueve(mt(sx * .5, 3.68, .70)))
        M.suma(CJ((.40, .05, .15), .010, 'negro', et='luz').mueve(mt(sx * .98, 3.735, .76)))
        for x, q, w in ((1.105, 'rojo', .11), (.985, 'ambar', .10), (.868, 'blanco', .09)):
            M.suma(CJ((w, .02, .105), .008, q, et='luz').mueve(mt(sx * x, 3.763, .76)))
        if nivel < 2:
            M.suma(CJ((.17, .008, .045), .003, 'rojo', et='luz').mueve(mt(sx * .92, 3.774, .52)))
    an_, al = .52, .112
    q = np.array([(an_ / 2, 3.775, .52 - al / 2), (-an_ / 2, 3.775, .52 - al / 2), (-an_ / 2, 3.775, .52 + al / 2), (an_ / 2, 3.775, .52 + al / 2)])
    M.suma(S.pieza(q, np.broadcast_to([0, 1.0, 0], (4, 3)), [(0, 1, 2), (0, 2, 3)], lambda P_, N_: A.uv('placa', .5 - P_[:, 0] / an_, (P_[:, 2] - .52) / al + .5), et='placa'))
    # deflector sobre la cabina
    nu, nv = ((10, 7), (6, 4), (3, 3))[nivel]

    def defl(u, v):
        x = (u * 2 - 1)
        w = .74 + .22 * v
        y = (y0 - .56) + .53 * v + .16 * np.abs(x) ** 3 * (1 - v)
        z = 2.17 - .16 * x * x * (1 - v) + (3.20 - 2.17) * v ** 1.35 - .10 * np.abs(x) ** 4 * v
        return np.stack([x * w, y, z], 1)
    M.suma(S.rejilla(defl, nu, nv, lambda u, v: np.stack([.2 + .6 * u, .5 + .1 * v], 1), mat='paint', et='deflector', fuera=np.array([0, -1.0, 0])))
    v = np.linspace(0, 1, nv + 1)
    for u in (0.0, 1.0):
        E = defl(np.full(nv + 1, u), v)
        F = np.stack([E[:, 0], np.full(nv + 1, y0 - .02), E[:, 2]], 1)
        M.suma(S.cinta(E, F, lambda P, N: np.full((len(P), 2), .60), normal=(1 if u else -1, 0, 0), mat='paint', et='deflector'))
    p = sit[0]['p']
    sit = [dict(sit[0], p=[0.0, round(p[1] * k, 4), round(p[2] * k - dy, 4)]), dict(p=[0.0, .52, -3.7755], n=[0.0, 0.0, -1.0])]
    return M, sit


HACE = dict(mp_furgon_01=furgon, mp_camion_01=camion)
FICHAS = dict(mp_furgon_01=dict(notas='Furgón de techo alto inventado (2016), 5,20 x 2,02 x 2,58 m', tinte='blanco', lejos=(13, 38)),
              mp_camion_01=dict(notas='Camión de caja inventado (2016), 7,60 x 2,50 x 3,38 m, con defensas, puertas de atrás y deflector', tinte='blanco', lejos=(15, 42)))


def en_blender(a):
    from costa_veh import atlas_plan as A
    from costa_veh import monta
    from costa_veh import solidos as S
    from costa_veh.malla import mt
    rapido = '--rapido' in a
    a = [q for q in a if not q.startswith('--')]
    sal, ids = a[0], (a[1].split(',') if len(a) > 1 else list(HACE))
    os.makedirs(sal, exist_ok=True)
    for cid in ids:
        niv, lug = {}, None
        for n in range(3):
            M, sit = HACE[cid](n, S, A, mt)
            lug = lug or sit
            monta.oclusion(M, rayos=8 if rapido else (26, 18, 12)[n])
            for t in M.tr:
                if t['et'] == 'caja':                                   # sus vértices quedan debajo de los marcos: la sombra calculada ahí no vale para el paño
                    t['ao'][:] = np.where(t['N'][:, 1] < -.5, .45, np.where(t['N'][:, 2] < -.5, .30, .95)).reshape(t['ao'].shape)
            print(f'{cid} LOD{n}: {M.tris()} triángulos', {m: M.tris(m) for m in M.mats()}, cuenta(M), flush=True)
            for m in M.mats():
                for k, v in M.junta(m).items():
                    niv[f'{n}|{m}|{k}'] = v
        np.savez_compressed(os.path.join(sal, cid + '.npz'), **niv)
        json.dump(lug, open(os.path.join(sal, cid + '.placas.json'), 'w'))


# ------------------------------------------------------------------------------------------------ fuera de Blender: el GLB
LIGERO = {2: (1080, .07)}                                                       # nivel: (triángulos que se buscan, lo que como mucho se aparta en metros). Hay más de ochenta furgones y camiones en la plaza y los de lejos se dibujan todos


def aligera(d, tra):
    """El nivel de lejos con menos triángulos, sobre los mismos vértices (aligera.mjs). Devuelve las mismas tablas, ya sin los vértices sueltos."""
    import subprocess
    ent, sal = os.path.join(tra, 'aligera.ent.json'), os.path.join(tra, 'aligera.sal.json')
    lote, cual = [], []
    for n, (quiero, error) in LIGERO.items():
        hay = {m: len(d[f'{n}|{m}|T']) for m in ('paint', 'comun', 'glass') if f'{n}|{m}|T' in d}
        for m, t in hay.items():
            cual.append((n, m))
            lote.append(dict({k: np.asarray(d[f'{n}|{m}|{k}'], float).round(5).tolist() for k in ('P', 'N', 'UV')}, T=d[f'{n}|{m}|T'].astype(int).tolist(), tris=int(t * quiero / sum(hay.values())), error=error))
    json.dump(lote, open(ent, 'w'))
    subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aligera.mjs'), ent, sal], check=True)
    for (n, m), q in zip(cual, json.load(open(sal))):
        T = np.array(q['T'], int).reshape(-1, 3)
        usa, T2 = np.unique(T, return_inverse=True)
        for k in ('P', 'N', 'UV', 'ao'):
            d[f'{n}|{m}|{k}'] = d[f'{n}|{m}|{k}'][usa]
        d[f'{n}|{m}|T'] = T2.reshape(-1, 3).astype(np.uint32)
        print(f'  nivel {n} {m}: {len(T)} triángulos, se aparta {q["error"] * 100:.1f} cm')
    os.remove(ent), os.remove(sal)
    return d


def glb(tra, sal, ids):
    from costa_veh import salida as X
    corte = os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte/coches/')
    h = json.load(open(corte + 'mp_coche_03.hoja.json'))
    os.makedirs(sal, exist_ok=True)
    HOJAS = ['mp_furgones_pintura.webp', 'mp_furgones_lunas.webp']
    for u, o in zip(HOJAS, ('mp_coche_03_pintura.webp', 'mp_coche_03_lunas.webp')):
        shutil.copyfile(corte + 'tex/' + o, os.path.join(sal, u + '.tmp~'))
        os.replace(os.path.join(sal, u + '.tmp~'), os.path.join(sal, u))
    img = [dict(uri=u, mimeType='image/webp', name=u[:-5]) for u in HOJAS + X.COMUNES]
    M, P = {}, {}
    for cid in ids:
        d, g, fi = aligera(dict(np.load(os.path.join(tra, cid + '.npz'))), tra), X.Glb(), FICHAS[cid]
        capa = dict(clearcoatFactor=1.0, clearcoatRoughnessFactor=.05, clearcoatTexture=dict(index=5))
        mats = [dict(name=f'{cid}_paint', pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0.0, roughnessFactor=.4), extensions=dict(KHR_materials_clearcoat=capa), extras=dict(coche='pintura', metros=round(1024 / h['k_p'], 4))),
                dict(name='mp_coches', pbrMetallicRoughness=dict(baseColorTexture=dict(index=2), metallicRoughnessTexture=dict(index=4), metallicFactor=1.0, roughnessFactor=1.0), normalTexture=dict(index=3), occlusionTexture=dict(index=4), extras=dict(coche='comun')),
                dict(name=f'{cid}_glass', pbrMetallicRoughness=dict(baseColorTexture=dict(index=1), metallicFactor=0.0, roughnessFactor=.05), alphaMode='BLEND', extensions=dict(KHR_materials_clearcoat=capa), extras=dict(coche='luna', metros=round(1024 / h['k_l'], 4)))]
        nodos, mallas, tris = [], [], []
        for n in range(3):
            pr, tt = [], 0
            for i, m in enumerate(('paint', 'comun', 'glass')):
                if f'{n}|{m}|P' in d:
                    q = {k: d[f'{n}|{m}|{k}'] for k in ('P', 'N', 'UV', 'T', 'ao')}
                    pr.append(g.prim(q['P'], q['N'], q['T'], i, q['UV'], q['ao']))
                    tt += len(q['T'])
            tris.append(tt)
            mallas.append(dict(name=f'{cid}_LOD{n}', primitives=pr))
            nodos.append(dict(name=f'{cid}_LOD{n}', mesh=n, extras=dict(surface='metal')))
        nodos.append(dict(name=cid, children=[0, 1, 2], extras=dict(prop=cid, surface='metal', category='vehicle', pivot='bottom', texture_size=2048, lod_dist=fi['lejos'][0], lod2_dist=fi['lejos'][1])))
        while len(g.bin) % 4:
            g.bin.append(0)
        J = dict(asset=dict(version='2.0', generator='furgones.py'), extensionsUsed=['KHR_materials_clearcoat', 'EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'], scene=0, scenes=[dict(nodes=[3])], nodes=nodos, meshes=mallas,
                 materials=mats, textures=[dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(len(img))], images=img, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)],
                 accessors=g.acc, bufferViews=g.vistas, buffers=[dict(byteLength=len(g.bin))])
        import struct
        import subprocess
        j = json.dumps(J, separators=(',', ':'), ensure_ascii=False).encode()
        j += b' ' * (-len(j) % 4)
        crudo, fin = os.path.join(tra, cid + '.crudo.glb'), os.path.join(sal, cid + '.glb')
        with open(crudo, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 20 + len(j) + 8 + len(g.bin)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(g.bin), 0x004E4942) + g.bin)
        subprocess.run(['node', X.VPACK, crudo, fin + '.tmp~', '--quiet'], check=True, cwd=RAIZ)
        os.replace(fin + '.tmp~', fin)
        os.remove(crudo)
        P0 = np.vstack([X.ejes(d[f'0|{m}|P']) for m in ('paint', 'comun', 'glass')])
        M[cid] = dict(id=cid, file=cid + '.glb', node=cid, size=[round(float(q), 3) for q in np.ptp(P0, axis=0)], tris=tris[0], sizeKB=os.path.getsize(fin) // 1024, surface='metal', category='vehicle', collider=None, colliderNode=None,
                      lod1=f'{cid}_LOD1', lod1Tris=tris[1], lod2Tris=tris[2], materials=[m['name'] for m in mats], pivot='bottom',
                      notes=fi['notas'] + '. Frente a +Z. Sin colisión propia: la pone el mapa. Pintura con color de instancia; hojas compartidas mp_furgones_*.webp y atlas mp_coches_*.webp.', tint=dict(default=X.TINTES[fi['tinte']], suggested=X.TINTES), meshopt=True)
        P[cid] = json.load(open(os.path.join(tra, cid + '.placas.json')))
        print(cid, 'LOD', tris, 'peso', M[cid]['sizeKB'], 'KB, tamaño', M[cid]['size'], 'y', P0.min(0).round(3), P0.max(0).round(3))
    X.funde(os.path.join(sal, 'props_manifest.mas.furgones.json'), 'props', M)
    X.funde(os.path.join(sal, 'plates.mas.furgones.json'), 'plates', P)


if __name__ == '__main__':
    if 'glb' in sys.argv[1:2]:
        glb(sys.argv[2], sys.argv[3], sys.argv[4].split(',') if len(sys.argv) > 4 else list(HACE))
    else:
        en_blender(sys.argv[sys.argv.index('--') + 1:])
