"""Casas que se ven y no se pisan: los barrios y cortijos de más allá de AMBITO, el cementerio, las naves y la casa amarilla de la carretera.

Todo va en `flat` y `alb_teja` sin horneado y agrupado por celdas grandes: no añade materiales ni mallas. Como el jugador nunca sale de la
zona, cada cara se comprueba contra la caja desde la que se puede mirar y las que dan la espalda no se emiten: con lo que ahorran se pagan
el alero, la sombra bajo la teja, los huecos por planta, las chimeneas y los porches de arcos.
  planta y número de pisos   derived/catastro_partes.geojson
  teja, terraza o chapa      derived/tejados_lejanos.json (tono del tejado en la ortofoto; scripts/tejados_lejanos.py)
  formas y colores           a ojo, sobre las fotos 017, 018, 022 y 053
"""
import json
import math
import os

import numpy as np

from . import base as b
from . import casas_piezas as z
from . import casas_tejados as ct

OJOS = np.array([(x, y, w) for x in (-103., 103.) for y in (-24., 50.) for w in (-133., 133.)])        # caja desde la que se mira
TEJA = np.array((0.2118, 0.1532, 0.1074))
CEMENTERIO = '04004A00790003_part1'
INGLESES = '2774101WG7227S_part2'
CRISTAL = (0.045, 0.05, 0.058, 0.35)


def se_ve(P, N):
    """¿alguna mirada desde la zona da en el lado bueno de estas caras? P (n, 3), N (n, 3)."""
    return ((OJOS[None] - np.asarray(P)[:, None]) @ np.asarray(N)[..., None])[..., 0].max(1) > 0


class Malla:
    """Junta cuadriláteros y triángulos por (material, celda) y los emite de una vez."""

    def __init__(self, B, celda, modo='nb'):
        self.B, self.celda, self.modo, self.q, self.n = B, celda, modo, {}, 0

    def quad(self, mat, P, c, hacia, poda=True, uv=None):
        """P: 4 puntos; c: RGBA o 4 RGBA; hacia: por dónde se mira."""
        P = np.asarray(P, float)
        g = np.cross(P[2] - P[0], P[3] - P[1])
        if g @ np.asarray(hacia, float) < 0:
            g = -g
        if poda and not se_ve(P.mean(0)[None], g[None])[0]:
            return
        c = np.asarray(c, float)
        c = np.broadcast_to(c if c.ndim == 2 else c[None], (4, 4))
        m = P.mean(0)
        self.q.setdefault((mat, self.celda(m[0], m[2])), []).append((P, c, hacia, uv))
        self.n += 2

    def poli(self, mat, pts, tris, c, uv=None, poda=True):
        """pts 3D, tris con la cara vista en sentido antihorario."""
        T = []
        A = np.asarray(pts, float)
        for t in tris:
            g = np.cross(A[t[1]] - A[t[0]], A[t[2]] - A[t[0]])
            if np.linalg.norm(g) > 1e-6 and (not poda or se_ve(A[t[0]][None], g[None])[0]):
                T.append(tuple(t))
        if T:
            m = A.mean(0)
            b.malla(self.B, mat, [tuple(p) for p in A], T, uv or [(p[0], p[2]) for p in A], tuple(c), self.modo, celda=self.celda(m[0], m[2]))
            self.n += len(T)

    def cierra(self):
        for (mat, ce), L in self.q.items():
            U = None if any(q[3] is None for q in L) else [q[3] for q in L]
            z.quads(self.B, mat, [q[0] for q in L], U, [q[2] for q in L], np.array([q[1] for q in L]), self.modo, celda=ce)
        self.q = {}


def ensancha(r, d):
    """contorno (área positiva) desplazado d hacia fuera, con la esquina a inglete sin pasarse."""
    q = np.array(r, float)
    e = np.roll(q, -1, 0) - q
    e /= np.maximum(1e-9, np.linalg.norm(e, axis=1, keepdims=True))
    n = np.stack([e[:, 1], -e[:, 0]], 1)
    m = n + np.roll(n, 1, 0)
    m /= np.maximum(.35, (m * m).sum(1, keepdims=True) / 2)
    return q + m * d


def ejes(r):
    """(u, v, largo, ancho): u, la dirección larga del rectángulo que abraza el contorno por su lado mayor."""
    q = np.array(r, float)
    e = np.roll(q, -1, 0) - q
    u = e[np.argmax(np.linalg.norm(e, axis=1))]
    u /= np.linalg.norm(u)
    v = np.array((u[1], -u[0]))
    A, C = np.ptp(q @ u), np.ptp(q @ v)
    return (u, v, A, C) if A >= C else (v, -u, C, A)


def planos_de(r, forma, y1, pend):
    """[(kx, kz, k0, caída)] de la cubierta: el tejado es el menor de todos."""
    q = np.array(r, float)
    u, v, A, C = ejes(r)
    out = []
    for d in {'una': (v,), 'dos': (v, -v), 'cuatro': (v, -v, u, -u)}.get(forma, ()):
        out.append((-pend * d[0], -pend * d[1], y1 + pend * float((q @ d).max()), tuple(d)))
    return out or [(0.0, 0.0, y1, (0.0, 1.0))]


def reparte(r, planos):
    """[(plano, [polígonos])] de un contorno."""
    pts, tris = b.triangula([[tuple(p) for p in r]])
    for i, k in enumerate(planos):
        ps = []
        for t in tris:
            q = [pts[j] for j in t]
            for j, o in enumerate(planos):
                if j != i and len(q) >= 3:
                    s = 1e-7 if j < i else -1e-7
                    q = ct._corta(q, lambda p: (k[0] - o[0]) * p[0] + (k[1] - o[1]) * p[1] + k[2] - o[2] + s)  # noqa: B023
            if len(q) >= 3 and abs(b.area(q)) > 1e-3:
                ps.append(q)
        if ps:
            yield k, ps


def cubierta(M, r, planos, vuelo, tinte, mat='alb_teja', canto=.15, col_canto=(.50, .42, .33, .9)):
    """Faldones con su vuelo y el canto del alero."""
    R = ensancha(r, vuelo) if vuelo else np.array(r, float)
    h = lambda p: min(k[0] * p[0] + k[1] * p[1] + k[2] for k in planos)  # noqa: E731
    for k, ps in reparte(R, planos):
        d = k[3]
        for q in ps:
            q = q if b.area(q) > 0 else q[::-1]
            pts = [(p[0], k[0] * p[0] + k[1] * p[1] + k[2], p[1]) for p in q]
            uv = [(p[0] * d[1] - p[1] * d[0], -(p[0] * d[0] + p[1] * d[1])) for p in q]
            M.poli(mat, pts, [(0, i + 1, i) for i in range(1, len(q) - 1)], tinte, uv)
    if canto:
        for a, c in zip(R, np.roll(R, -1, 0)):
            n = (c[1] - a[1], 0, a[0] - c[0])
            ya, yc = h(a), h(c)
            M.quad('flat', [(c[0], yc - canto, c[1]), (a[0], ya - canto, a[1]), (a[0], ya + .01, a[1]), (c[0], yc + .01, c[1])], col_canto, n)
    return h


def _trozos(a, c, planos):
    """parte un lado por donde cambia de faldón: la pared llega justa a la teja en los hastiales."""
    s = {0.0, 1.0}
    for i in range(len(planos)):
        for j in range(i):
            f = [(planos[i][0] - planos[j][0]) * p[0] + (planos[i][1] - planos[j][1]) * p[1] + planos[i][2] - planos[j][2] for p in (a, c)]
            if f[0] * f[1] < 0:
                s.add(f[0] / (f[0] - f[1]))
    s = sorted(s)
    a, c = np.asarray(a, float), np.asarray(c, float)
    return [(a + (c - a) * s0, a + (c - a) * s1) for s0, s1 in zip(s, s[1:])]


def paredes(M, r, y0, h, planos, col, sombra=.55, banda=.6, pie=.80):
    """Muros con el pie sucio y una franja en sombra bajo el alero."""
    c = np.array(col, float)
    osc, suc = c * (sombra, sombra, sombra * 1.04, 1), c * (pie, pie * .97, pie * .93, 1)
    for a, q in zip(r, r[1:] + r[:1]):
        for p0, p1 in _trozos(a, q, planos):
            n = (p1[1] - p0[1], 0, p0[0] - p1[0])
            ha, hc = h(p0), h(p1)
            if banda and sombra < 1:
                M.quad('flat', [(p1[0], hc - banda, p1[1]), (p0[0], ha - banda, p0[1]), (p0[0], ha, p0[1]), (p1[0], hc, p1[1])], [c, c, osc, osc], n)
            else:
                banda = 0
            M.quad('flat', [(p1[0], y0, p1[1]), (p0[0], y0, p0[1]), (p0[0], ha - banda, p0[1]), (p1[0], hc - banda, p1[1])], [suc, suc, c, c], n)


def huecos(M, r, y1, plantas, rnd, det, arcos=False, hp=2.85, hueco=1.0):
    """Ventanas por planta, con dintel en sombra y persiana a medio bajar; en la baja, puertas o arcos de porche."""
    P = rnd.choice([(.42, .40, .36, .7), (.10, .055, .03, .7), (.30, .30, .29, .7), (.045, .075, .05, .7), (.16, .045, .035, .7)])
    paso = rnd.uniform(2.7, 3.6)
    for a, q in zip(r, r[1:] + r[:1]):
        L = math.dist(a, q)
        n = (q[1] - a[1], 0, a[0] - q[0])
        m = ((a[0] + q[0]) / 2, y1 - 1, (a[1] + q[1]) / 2)
        if L < 2.6 or not se_ve(np.array([m]), np.array([n]))[0]:
            continue
        fr, _ = b.marco(a, q, 0.0)
        k = max(1, int(L / paso))
        for f in range(plantas):
            v0 = y1 - (f + 1) * hp + 1.05
            baja = f == plantas - 1
            for i in range(k):
                u = L * (i + .5) / k
                if baja and arcos:
                    w = min(1.05, .40 * L / k)
                    t0, t1 = v0 - 1.05, v0 + .55
                    pts = [fr.p(u + w * x_, t0 if y_ < 0 else t1 + .8 * w * y_, .05) for x_, y_ in ((-1, -1), (1, -1), (1, 0), (.6, .75), (0, 1), (-.6, .75), (-1, 0))]
                    M.poli('flat', pts, [(0, 1, 2), (0, 2, 6), (6, 2, 3), (6, 3, 5), (5, 3, 4)], (.05, .047, .045, .8))
                    continue
                if rnd.random() < .16:
                    continue
                w, h = rnd.uniform(.42, .62) * hueco, rnd.uniform(1.0, 1.3)
                lo = v0 - (1.05 if baja and rnd.random() < .3 or not baja and rnd.random() < .22 else 0)
                q4 = lambda u0, u1, w0, w1, s: [fr.p(u0, w0, s), fr.p(u1, w0, s), fr.p(u1, w1, s), fr.p(u0, w1, s)]  # noqa: E731
                M.quad('flat', q4(u - w, u + w, lo, v0 + h, .03), CRISTAL if lo == v0 else (*(v * .5 for v in P[:3]), .7), n)
                if det and lo == v0 and rnd.random() < .6:
                    M.quad('flat', q4(u - w, u + w, v0 + h * rnd.uniform(.25, .7), v0 + h - .16, .05), P, n)


def chimenea(M, x, w, y, rnd):
    s, h = rnd.uniform(.28, .42), rnd.uniform(1.0, 1.7)
    c = (.66, .65, .62, .9)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        A, C = (x + s * (dx - dz), w + s * (dz + dx)), (x + s * (dx + dz), w + s * (dz - dx))
        M.quad('flat', [(A[0], y - .8, A[1]), (C[0], y - .8, C[1]), (C[0], y + h, C[1]), (A[0], y + h, A[1])], c, (dx, 0, dz))
    M.quad('flat', [(x - s, y + h, w - s), (x + s, y + h, w - s), (x + s, y + h, w + s), (x - s, y + h, w + s)], (.24, .19, .15, .9), (0, 1, 0))


def cipres(M, x, w, y, alto, rnd):
    """Huso de seis lados con el borde comido."""
    m, t = 6, [(0.0, .30), (.10, .85), (.42, 1.0), (.78, .55)]
    R = alto * rnd.uniform(.085, .115)
    g = rnd.uniform(0, 1)
    A = []
    for k, (f, s) in enumerate(t):
        A.append([(x + math.sin((j + g + .5 * (k % 2)) * 2 * math.pi / m) * R * s * rnd.uniform(.8, 1.2), y + alto * f * rnd.uniform(.94, 1.06), w - math.cos((j + g + .5 * (k % 2)) * 2 * math.pi / m) * R * s * rnd.uniform(.8, 1.2))
                  for j in range(m)])
    c = lambda f: (*(v * f for v in (.030, .046, .021)), .95)  # noqa: E731
    for k in range(len(t) - 1):
        for j in range(m):
            q = [A[k][j], A[k][(j + 1) % m], A[k + 1][(j + 1) % m], A[k + 1][j]]
            n = np.mean(q, 0) - (x, np.mean(q, 0)[1], w)
            M.quad('flat', q, [c(.6 + .5 * t[k][0] + rnd.uniform(-.12, .12))] * 2 + [c(.8 + .5 * t[k + 1][0] + rnd.uniform(-.12, .16))] * 2, n)
    p = (x, y + alto, w)
    for j in range(m):
        q = [A[-1][j], A[-1][(j + 1) % m], p]
        g = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))
        o = np.mean(q, 0)
        s = 1 if g[0] * (o[0] - x) + g[2] * (o[2] - w) > 0 else -1
        M.poli('flat', q, [(0, 1, 2)[::s]], c(1.25))


# ------------------------------------------------------------------------------------------------ de AMBITO para fuera
def casa(M, r, i, pl, suelo, y0, t, rnd, det):
    """Casa suelta. r: planta; pl: pisos; suelo: cota media; y0: hasta dónde bajan los muros; t: tono del tejado en la ortofoto; det: con detalle."""
    ar, c = b.area(r), np.array(r).mean(0)
    t = np.array(t or (190, 165, 145), float)
    rb, luz = t[0] / t[2], t.mean()
    _, _, largo, ancho = ejes(r)
    nave = rb < 1.13 and ar > 90 and pl < 3
    teja = not nave and rb > 1.13 and luz < 226 and rnd.random() < (.92 if ar < 320 else .5)
    blanco = rnd.random()
    col = (.74, .73, .70) if blanco < .72 else (.66, .55, .37) if blanco < .84 else (.58, .40, .19) if blanco < .92 else (.50, .42, .34)
    if nave:
        col = (.60, .61, .59) if rnd.random() < .6 else (.70, .69, .66)
    col = (*(v * rnd.uniform(.88, 1.0) for v in col), .92)
    y1 = suelo + (5.4 if nave else 2.85 * pl + .35)
    if nave:
        k = np.clip((t / 255) ** 2.2 * .62, .05, .5)
        P = planos_de(r, 'dos' if ancho > 7 else 'una', y1, .13)
        h = cubierta(M, r, P, .15, (*k, .55), 'flat', .25, (.42, .43, .42, .7))
        paredes(M, r, y0, h, P, col, 1.0, 0)
        huecos(M, r, y1 - .4, 1, rnd, False, hueco=1.5)
        return
    if teja:
        forma = 'una' if ancho < 4.6 else rnd.choices(('dos', 'cuatro', 'una'), (62, 28, 10))[0]
        k = (t / 255) ** 2.2 / TEJA
        k = k / k.max() * rnd.uniform(.82, 1.0)
        P = planos_de(r, forma, y1, min(.36, 2.6 / max(1, ancho / (1 if forma == 'una' else 2))) if forma != 'cuatro' else .33)
        h = cubierta(M, r, P, rnd.choice((.30, .40, .55)), (*k, 1.0))
        paredes(M, r, y0, h, P, col, .52, .55 if det else 0)
    else:
        P, pre = [(0.0, 0.0, y1 + .8, (0., 1.))], y1 + .8
        h = lambda p: pre  # noqa: E731, B023
        paredes(M, r, y0, h, P, col, 1.0, 0)
        pts, tris = b.triangula([r])
        k = np.clip((t / 255) ** 2.2 * .55, .05, .55)
        M.poli('flat', [(p[0], y1, p[1]) for p in pts], [q[::-1] for q in tris], (*k, .85))
        rojo = i == '2676303WG7227N_part4'                            # el edificio blanco con el remate de teja roja
        if det or rojo:
            R = ensancha(r, .25 if rojo else .06)
            for a, q in zip(R, np.roll(R, -1, 0)):
                e = (q[1] - a[1], 0, a[0] - q[0])
                M.quad('flat', [(q[0], pre - (.5 if rojo else .12), q[1]), (a[0], pre - (.5 if rojo else .12), a[1]), (a[0], pre + .04, a[1]), (q[0], pre + .04, q[1])],
                       (.26, .07, .045, .9) if rojo else (*(v * .72 for v in col[:3]), .9), e)
    huecos(M, r, y1, pl, rnd, det, arcos=ar > 70 and rnd.random() < .3)
    if teja and ar > 55 and det and rnd.random() < .6:
        q = c + (np.array(r[0]) - c) * rnd.uniform(.2, .5)
        chimenea(M, float(q[0]), float(q[1]), h(q), rnd)


def villa(M, p, t):
    """una parte del Catastro de dentro de AMBITO, con el mismo dibujo que las de más allá."""
    r = [tuple(q[:2]) for q in p.anillos[0]]
    casa(M, r if b.area(r) > 0 else r[::-1], p.id, p.plantas, (p.suelo_min + p.suelo_max) / 2, p.suelo_min - .8, t, b.azar('villa', p.id), True)


def lejanas(B, ctx, altura, celda, simple):
    """Cortijos y barrios. altura(x, z): cota de la malla de monte que se dibuja allí."""
    D = ctx.datos
    A = D.AMBITO
    F = json.load(open(os.path.join(b.DERIVADOS, 'catastro_partes.geojson'), encoding='utf-8'))['features']
    T = json.load(open(os.path.join(b.DERIVADOS, 'tejados_lejanos.json')))
    M = Malla(B, celda)
    fuera = lambda x, w: max(A[0] - x, x - A[2], A[1] - w, w - A[3])  # noqa: E731
    n = 0
    for f in F:
        i, g = f['properties']['id'], f['geometry']
        for pol in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            r = [tuple(map(float, D.a_juego(*c[:2]))) for c in pol[0]]
            r = simple(r[:-1] if r[0] == r[-1] else r, .4)
            if len(r) < 3:
                continue
            r = r if b.area(r) > 0 else r[::-1]
            ar, c = b.area(r), np.array(r).mean(0)
            d = fuera(*c)
            if ar < 14 or d > 700 or any(fuera(*q) < 0 for q in r):
                continue
            rnd = b.azar('lejana', i)
            X = np.array(r)
            y = np.concatenate([altura(X[:, 0], X[:, 1]), D.altura_horizonte(X[:, 0], X[:, 1])])
            y0, suelo = float(y.min()) - 1.5, float(np.mean(y))
            n += 1
            if i == CEMENTERIO:
                cementerio(M, r, altura, rnd)
                continue
            casa(M, r, i, max(1, int(f['properties'].get('plantas') or 1)), suelo, y0, T.get(i), rnd, d < 330)
    M.cierra()
    return n, M.n


def cementerio(M, r, altura, rnd):
    """Tapia encalada, dos cuerpos de nichos con teja roja, la capilla de la entrada y los cipreses que se ven desde todo el valle (017)."""
    q = np.array(r)
    y = altura(q[:, 0], q[:, 1])
    cal, rojo = (.76, .75, .72, .92), (1.0, .52, .42, 1.0)
    for i in range(len(r)):
        a, c = q[i], q[(i + 1) % len(r)]
        L = math.dist(a, c)
        e = (c - a) / max(L, 1e-6)
        n = np.array((e[1], -e[0]))
        ya, yc = float(y[i]), float(y[(i + 1) % len(r)])
        if L > 14:                                                           # nichos contra la tapia
            y1 = max(ya, yc) + 3.1
            R = [tuple(p) for p in (a + e * .8, c - e * .8, c - e * .8 - n * 3.0, a + e * .8 - n * 3.0)]
            R = R if b.area(R) > 0 else R[::-1]
            P = [(-.30 * n[0], -.30 * n[1], y1 + .30 * float(np.dot(a, n)), tuple(n))]
            h = cubierta(M, R, P, .25, rojo)
            paredes(M, R, min(ya, yc) - 2, h, P, cal, .6, .5)
        else:
            for s in (1, -1):
                M.quad('flat', [(a[0], ya - 2, a[1]), (c[0], yc - 2, c[1]), (c[0], yc + 2.3, c[1]), (a[0], ya + 2.3, a[1])], cal, (n[0] * s, 0, n[1] * s))
    m = q.mean(0)
    u, v, L, W = ejes(r)
    p = m - v * W * .38
    y1 = float(altura(p[:1], p[1:])[0])
    R = [tuple(p + u * s * 3.2 + v * t * 2.6) for s, t in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
    R = R if b.area(R) > 0 else R[::-1]
    P = planos_de(R, 'cuatro', y1 + 4.4, .45)
    h = cubierta(M, R, P, .3, rojo)
    paredes(M, R, y1 - 2, h, P, cal, .55, .5)
    puestos = []
    for _ in range(400):
        if len(puestos) > 33:
            break
        x, w = m + u * rnd.uniform(-.42, .42) * L + v * rnd.choice((-.28, -.05, .16, .34)) * W + (rnd.uniform(-1, 1), rnd.uniform(-1, 1))
        if not b.dentro_anillos([r], x, w) or any(math.hypot(x - a, w - c) < 2.3 for a, c in puestos) or math.hypot(x - p[0], w - p[1]) < 5:
            continue
        puestos.append((x, w))
        cipres(M, x, w, float(altura(np.array([x]), np.array([w]))[0]) - .3, rnd.uniform(8.5, 14.5), rnd)


# ------------------------------------------------------------------------------------------------ campo de fútbol y pistas de la rambla
CAMPO = [(-181.3, 61.3), (-210.0, 109.4), (-183.1, 125.6), (-154.4, 77.5)]
PISTAS = [CAMPO, [(-160.0, 37.0), (-172.0, 47.0), (-173.0, 58.0), (-168.7, 65.6), (-153.0, 74.5), (-150.0, 73.0), (-140.0, 45.0)],
          [(-124.4, 10.6), (-136.0, 26.5), (-130.0, 30.0), (-120.2, 13.1)]]


def deportes(B, ctx, celda):
    """El campo de hierba artificial, la pista polideportiva y la de tenis junto a la rambla: se ven desde el mirador y la calle Huerta."""
    D = ctx.datos
    M = Malla(B, celda)
    alt = lambda q: D.altura(np.array([p[0] for p in q]), np.array([p[1] for p in q]))  # noqa: E731

    def paño(r, c, m):
        """r: cuatro esquinas; m: lado de la casilla. Devuelve la función (s, t, alza) -> punto."""
        r = np.array(r, float)
        n, k = (max(1, round(math.dist(r[i], r[i + 1]) / m)) for i in (0, 1))
        f = lambda s, t: (r[0] * (1 - s) + r[1] * s) * (1 - t) + (r[3] * (1 - s) + r[2] * s) * t  # noqa: E731
        Y = np.array([[alt([f(i / n, j / k)])[0] for j in range(k + 1)] for i in range(n + 1)])
        y0 = float(np.median(Y))
        Y = np.clip(Y, y0 - .1, y0 + .1)

        def p(s, t, h=.10):
            i, j = min(n - 1, int(s * n)), min(k - 1, int(t * k))
            a, b_ = s * n - i, t * k - j
            q = f(s, t)
            return (q[0], (Y[i, j] * (1 - a) + Y[i + 1, j] * a) * (1 - b_) + (Y[i, j + 1] * (1 - a) + Y[i + 1, j + 1] * a) * b_ + h, q[1])
        for i in range(n):
            for j in range(k):
                q = .92 + .08 * ((i // 2) % 2)
                M.quad('flat', [p(i / n, j / k), p((i + 1) / n, j / k), p((i + 1) / n, (j + 1) / k), p(i / n, (j + 1) / k)], (*(v * q for v in c), .9), (0, 1, 0))
        return p
    p = paño(CAMPO, (.030, .056, .034), 7.0)
    L, W, bl = 56.0, 31.2, (.62, .63, .60, .9)

    def raya(s0, t0, s1, t1, w=.16):
        a, c = np.array(p(s0, t0, .13)), np.array(p(s1, t1, .13))
        e = (c - a) / np.linalg.norm(c - a)
        n = np.array((e[2], 0, -e[0])) * w / 2
        M.quad('flat', [a - n, c - n, c + n, a + n], bl, (0, 1, 0))
    a, c = 1.0 / L, 1.0 / W
    for q in ((a, c, 1 - a, c), (a, 1 - c, 1 - a, 1 - c), (a, c, a, 1 - c), (1 - a, c, 1 - a, 1 - c), (.5, c, .5, 1 - c)):
        raya(*q)
    for s in (0, 1):
        x0, x1 = (a, a + 9 / L) if s == 0 else (1 - a, 1 - a - 9 / L)
        raya(x0, .22, x1, .22), raya(x0, .78, x1, .78), raya(x1, .22, x1, .78)
        g = [np.array(p(x0, .5 + t * 3.6 / W, 0)) for t in (-1, 1)]          # portería
        for q in g:
            z.tubo(B, 'flat', [tuple(q), tuple(q + (0, 2.45, 0))], .07, 4, (.75, .75, .73, .6), 'nb', celda(*q[[0, 2]]))
        z.tubo(B, 'flat', [tuple(q + (0, 2.45, 0)) for q in g], .07, 4, (.75, .75, .73, .6), 'nb', celda(*g[0][[0, 2]]))
    for i, c_ in ((1, (.15, .115, .088)), (2, (.06, .14, .075))):
        r = PISTAS[i]
        r = r if b.area(r) > 0 else r[::-1]
        pts, tris = b.triangula([r])
        y = float(np.median(alt(r))) + .12
        M.poli('flat', [(q[0], y, q[1]) for q in pts], [t[::-1] for t in tris], (*c_, .9))
    M.cierra()


# ------------------------------------------------------------------------------------------------ la casa amarilla de la carretera
def ingleses(B, casa, celda):
    """Casa de los Ingleses (022, 053 y 017): tres plantas, ocre con recercados, esquinas e impostas blancas; arriba, balconcillos de dos huecos;
    en la principal, balcones de rejería y puertas granates. El costado del pueblo está blanqueado encima del ocre."""
    p = casa.parte
    r = [tuple(q[:2]) for q in p.anillos[0]]
    M = Malla(B, lambda x, w: celda, 'vc')
    y1 = p.alero
    hp = (y1 - p.cota_pb) / 3
    OCRE, BLANCO, GRANA = (.62, .36, .085, .95), (.74, .72, .67, .92), (.15, .025, .022, .6)
    h = casa.techo.en
    for k, a in enumerate(p.aristas):
        L = a.largo
        if L < .6 or a.anillo:
            continue
        n = (a.normal[0], 0, a.normal[1])
        fr, _ = b.marco(a.a, a.b, 0.0)
        y0 = min(q[1] for q in a.suelo) - .8
        sur = a.normal[1] > .7                                               # el que mira al pueblo
        q4 = lambda u0, u1, v0, v1, s: [fr.p(u0, v0, s), fr.p(u1, v0, s), fr.p(u1, v1, s), fr.p(u0, v1, s)]  # noqa: E731
        N = max(1, round(L / 3.0))
        # el paño por celdas: cada una con su punto de humedad, para que el ocre no salga liso
        R = b.azar('ingleses', k)
        nu, nv = max(2, int(L / (.75 if sur else 1.8))), 15 if sur else 7
        U, V = [L * i / nu for i in range(nu + 1)], [y0 + (y1 - .5 - y0) * j / nv for j in range(nv + 1)] + [y1 - .5, y1]
        V = sorted(set(V))
        C = {}
        for i, u in enumerate(U):
            for j, v in enumerate(V):
                f = R.uniform(.84, 1.06) * (.72 if v < p.cota_pb + .4 else 1) * (.55 if j == len(V) - 1 else 1)
                c = OCRE
                if sur:                                                      # blanqueo que tapa el ocre: entero arriba; abajo, a corros
                    w = (v - p.cota_pb) / (y1 - p.cota_pb)
                    m = math.sin(u * .9 + 1.7) * .5 + math.sin(u * 2.3 + v * 1.1) * .3 + math.sin(v * 1.9 + u * .4) * .3
                    c = BLANCO if w > .70 or m + 1.6 * w > .42 else (.60, .44, .24)
                    f = f * .3 + .7 if j < len(V) - 1 else f
                c = tuple(min(1, x * f) for x in c[:3])
                C[i, j] = (*c, .95)
        for i in range(nu):
            for j in range(len(V) - 1):
                tv = lambda u, v: v if v < y1 else h(a.punto(u))  # noqa: E731
                P = [fr.p(U[i], V[j], 0), fr.p(U[i + 1], V[j], 0), fr.p(U[i + 1], tv(U[i + 1], V[j + 1]), 0), fr.p(U[i], tv(U[i], V[j + 1]), 0)]
                M.quad('alb_cal', P, [C[i, j], C[i + 1, j], C[i + 1, j + 1], C[i, j + 1]], n, uv=[(U[i], V[j]), (U[i + 1], V[j]), (U[i + 1], V[j + 1]), (U[i], V[j + 1])])
        for v in (y1 - hp, y1 - 2 * hp):                                     # impostas
            M.quad('flat', q4(-.03, L + .03, v - .12, v + .12, .05), BLANCO, n)
            M.quad('flat', [fr.p(-.03, v + .12, .05), fr.p(L + .03, v + .12, .05), fr.p(L + .03, v + .12, 0), fr.p(-.03, v + .12, 0)], BLANCO, (0, 1, 0))
        for u in (0.0, L - .34):                                             # esquinas
            M.quad('flat', q4(u, u + .34, y0, y1 - .02, .03), BLANCO, n)
        N = 2 if sur and L > 8 else 4 if L < 20 else N
        for i in range(N):
            u = L * (i + .5) / N
            for f in range(3):
                v0 = y1 - (f + 1) * hp
                if f == 0:
                    w, lo, hi, dob = .95, v0 + .75, v0 + 2.15, not sur
                elif f == 1:
                    w, lo, hi, dob = .58, v0 + .12, v0 + 2.42, False
                else:
                    w, lo, hi, dob = .55, v0 + .75, v0 + 2.1, False
                if sur:
                    w = .5
                som = .12
                if not sur or f:
                    M.quad('flat', q4(u - w - .17, u + w + .17, lo - (.02 if f == 1 else .15), hi + .18, .035), BLANCO, n)
                tapiada = R.random() < (.3 if f == 1 else .22)
                for s0, s1 in (((-w, -.09), (.09, w)) if dob else ((-w, w),)):
                    M.quad('flat', q4(u + s0, u + s1, lo, hi, .045), (.10, .085, .07, .9) if tapiada else (.03, .032, .035, .4), n)
                    if tapiada:                                              # hueco cegado, encalado, con la sombra del dintel
                        M.quad('flat', q4(u + s0 + .06, u + s1, lo, hi - som, .05), (.62, .58, .52, .9), n)
                    elif R.random() < .75:
                        m = (s0 + s1) / 2
                        for t0, t1 in ((s0 + .05, m - .02), (m + .02, s1 - .03)):
                            M.quad('flat', q4(u + t0, u + t1, lo + .03, hi - som, .05), GRANA, n)
                if f < 2 and not sur:                                        # barandillas
                    W, sal = w + (.05 if f == 0 else .28), .06 if f == 0 else .42
                    if f == 1:
                        z.caja(B, 'flat', fr, u - W, u + W, lo - .14, lo - .02, 0, sal, BLANCO, 'frltb', celda=celda)
                    for t in np.linspace(-W, W, 9 if f == 0 else 11):
                        M.quad('flat', q4(u + t - .012, u + t + .012, lo, lo + .92, sal), (.03, .03, .032, .6), n)
                    M.quad('flat', q4(u - W, u + W, lo + .90, lo + .95, sal), (.03, .03, .032, .6), n)
    # vuelo de teja con canecillos en sombra
    cubierta(M, r, casa.techo.planos, .55, (1.0, .93, .82, 1.0), canto=.13, col_canto=(.52, .42, .30, .9))
    M.cierra()
    return M.n
