"""Setos altos de pitósporo y montones de poda, con la hoja `mp_barrio_hojas` (hojas_bar.py) y el motor de costa_pinos.py. Python del sistema, sin Blender.

    python3 -m costa_bar.seto <salida> [ids]

Un seto de dos metros que nadie recorta desde hace años no es una caja: crece a matas, cada una con su panza, su sombra debajo y su copete. Cada tramo es una piel (`Tramo`,
`Mata`) abombada por dieciséis matas; encima van las ramitas (tarjetas que siguen la piel abombada, no la caja), por dentro un núcleo cerrado forrado con la hoja opaca —hojas a
la sombra, nunca un agujero negro— y, donde hay calva, el núcleo se hunde un palmo y enseña las ramas. Abajo asoman los pies leñosos.
Lo que para balas y vista es el bloque macizo de 1,1 m de fondo y 2,24 de alto (COL); todo lo irregular va por encima y por fuera.
"""
import json
import math
import os
import sys

import numpy as np

import costa_pinos as P
from costa_veh.salida import funde

from . import hojas_bar as H
from .verde import suelda

u_, pi = P.unit, math.pi
HOJA = dict(atlas='mp_barrio_hojas', wrap=.34, trans=[1.08, 1.12, .40], transK=.70, rough=1.15, normalScale=.6, albedo=1.0, tone=1.15)
LEJOS = (13, 34)
MADERA = 'chopo'


# ------------------------------------------------------------------------------------------------ pieles
class Piel:
    """superficie (u, v) → punto, abombada por matas. calvas: [(punto, radio)…]. copete(x, z): cuánto sube la coronación ahí."""

    def __init__(s, semilla, n=16, sale=(.05, .125), radio=(.20, .36), calvas=(), copete=None, lado=(0.0, 0.0), periodo=True):
        r = s.rng = np.random.default_rng(semilla)
        s.calvas, s.copete, s.lado, s.periodo = calvas, copete, lado, periodo
        k = np.arange(n) + .5
        s.c = s.base((k * .7548776662 + semilla * .137) % 1.0, np.clip((k * .5698402910) % 1.0 + r.normal(0, .02, n), .03, .97))
        s.amp, s.rad = r.uniform(*sale, n), r.uniform(*radio, n)
        s.fa = r.uniform(0, 6.28, 6)

    def bulto(s, p):
        d = p[:, None] - s.c[None]
        if s.periodo:
            d[..., 0] -= np.round(d[..., 0])
        g = s.amp * np.exp(-(d ** 2).sum(-1) / s.rad ** 2)
        return g.max(1) + .25 * (g.sum(1) - g.max(1)) - .045

    def calva(s, p):
        m = np.zeros(len(p))
        for c, R in s.calvas:
            d = np.linalg.norm((p - np.asarray(c)) * (1, .8, 1), axis=1) / R
            m = np.maximum(m, np.clip(1.25 - d ** 3, 0, 1))
        return m

    def en(s, u, v, hundido=0.0, calvas=True):
        """punto de la piel. hundido: cuánto más adentro (el núcleo)."""
        u, v = np.asarray(u, float), np.asarray(v, float)
        p, n = s.base(u, v), s.normal0(u, v)
        d = s.bulto(p) - hundido
        if calvas:
            d = d - .15 * s.calva(p)
        arriba = np.clip(n[:, 1], 0, 1)
        d = d + np.where(n[:, 2] > 0, s.lado[0], s.lado[1]) * np.abs(n[:, 2]) * P.suave(.4, 1.5, p[:, 1])
        q = p + n * d[:, None]
        if s.copete:
            c = s.copete(p[:, 0], p[:, 2])
            if s.periodo:
                c = .11 + (c - .11) * (1 - np.clip(np.abs(p[:, 0]) / .5, 0, 1) ** 3.0)                  # en las juntas, todos a la misma altura
            q[:, 1] += c * np.maximum(arriba, .0) ** .6
        return q

    def normal(s, u, v, h=.012):
        """normal de la piel abombada, por diferencias."""
        a = s.en(u + h, v) - s.en(u - h, v)
        b = s.en(u, np.clip(v + h, 0, 1)) - s.en(u, np.clip(v - h, 0, 1))
        n = np.cross(a, b)
        n0 = s.normal0(u, v)
        n = np.where((n * n0).sum(1, keepdims=True) < 0, -n, n)
        return u_(u_(n) + .35 * n0)


class Tramo(Piel):
    """un metro de seto a lo largo de X: u es x + 0,5; v recorre el perfil, de un pie al otro pasando por arriba."""
    A, ALTO, Y0, RC = .50, 2.20, .10, .24

    def _perfil(s, v):
        A, H_, y0, rc = s.A, s.ALTO, s.Y0, s.RC
        L1, La, Lt = H_ - rc - y0, rc * pi / 2, 2 * (A - rc)
        T = 2 * L1 + 2 * La + Lt
        d = np.asarray(v, float) * T
        m = np.where(d <= T / 2, 1.0, -1.0)
        w = np.where(d <= T / 2, d, T - d)
        a = np.clip((w - L1) / rc, 0, pi / 2)
        z = np.where(w < L1, A, np.where(w < L1 + La, A - rc + rc * np.cos(a), A - rc - (w - L1 - La)))
        y = np.where(w < L1, y0 + w, np.where(w < L1 + La, H_ - rc + rc * np.sin(a), H_))
        nz = np.where(w < L1, 1.0, np.where(w < L1 + La, np.cos(a), 0.0))
        return z * m, y, nz * m, np.where(w < L1, 0.0, np.where(w < L1 + La, np.sin(a), 1.0))

    def base(s, u, v):
        z, y, _, _ = s._perfil(v)
        return np.stack([np.asarray(u, float) - .5, y, z * (1 - .10 * np.clip(1 - y / .5, 0, 1))], 1)

    def normal0(s, u, v):
        _, _, nz, ny = s._perfil(v)
        return np.stack([0 * nz, ny, nz], 1)

    def reparte(s, n, k0=0.0):
        k = np.arange(n) + .5 + k0
        return (k * .7548776662) % 1.0, (k * .5698402910) % 1.0


class Mata(Piel):
    """masa cerrada de planta casi rectangular (a × c de medio lado) y alto h: u da la vuelta, v sube de abajo al centro de arriba. estrecha: cuánto mengua hacia arriba."""

    def __init__(s, a, c, h, semilla, estrecha=0.0, n_=4.5, hombro=.24, y0=.10, **k):
        s.a, s.cc, s.h, s.es, s.n_, s.ho, s.y0 = a, c, h, estrecha, n_, hombro, y0
        v = np.linspace(0, 1, 400)
        t = s._tv(v, sin=True)
        s._v, s._t = v, t
        super().__init__(semilla, periodo=False, **k)

    def _tv(s, v, sin=False):
        """v repartida por superficie: pared y techo con la misma densidad."""
        per, L1 = 4 * (s.a + s.cc), s.h - s.y0
        techo = s.a * s.cc * 4
        k = per * L1 / (per * L1 + techo)
        return np.where(v < k, v / k, 1 + np.sqrt(np.clip(1 - (v - k) / (1 - k), 0, 1)) * -1 + 1)

    def base(s, u, v):
        t = s._tv(np.asarray(v, float))                                                            # 0…1 pared, 1…2 del borde al centro del techo
        w = np.asarray(u, float) * 2 * pi
        cs, sn = np.cos(w), np.sin(w)
        q = 1 / (np.abs(cs) ** s.n_ + np.abs(sn) ** s.n_) ** (1 / s.n_)
        ho = s.ho / (s.h - s.y0)
        pared = np.clip(t, 0, 1)
        red = np.where(t <= 1, 1 - .5 * s.ho / s.a * np.clip((pared - 1 + ho) / ho, 0, 1) ** 2, (1 - .5 * s.ho / s.a) * (2 - t)) * (1 - s.es * np.clip(pared, 0, 1) ** 1.4)
        y = s.y0 + (s.h - s.y0) * np.where(t <= 1, pared, 1) - .35 * s.ho * np.clip((red * 0 + np.where(t <= 1, 1, (2 - t))), 0, 1) ** 2 * np.where(t <= 1, np.clip((pared - 1 + ho) / ho, 0, 1), 1)
        return np.stack([s.a * q * cs * red, y, s.cc * q * sn * red], 1)

    def normal0(s, u, v):
        t = s._tv(np.asarray(v, float))
        w = np.asarray(u, float) * 2 * pi
        m = s.n_ - 1
        hx, hz = np.sign(np.cos(w)) * np.abs(np.cos(w)) ** m / s.a, np.sign(np.sin(w)) * np.abs(np.sin(w)) ** m / s.cc
        k = np.hypot(hx, hz)
        ho = s.ho / (s.h - s.y0)
        e = np.clip((np.clip(t, 0, 1) - 1 + ho) / ho, 0, 1) * .75 + np.clip(t - 1, 0, .25)
        return u_(np.stack([hx / k * np.cos(e * pi / 2), np.sin(e * pi / 2), hz / k * np.cos(e * pi / 2)], 1))

    def reparte(s, n, k0=0.0):
        k = np.arange(n) + .5 + k0
        return (k * .7548776662) % 1.0, (k * .5698402910) % 1.0


# ------------------------------------------------------------------------------------------------ lo que se cuelga de la piel
def _viento(p, t, menea=.45):
    W = np.zeros(p.shape)
    W[..., 0], W[..., 1], W[..., 2] = (np.maximum(p[..., 1], 0) / 9) ** 1.5, .14 * t, menea * t
    return W


def manto(S, n, esc=1.0, alto=.36, celdas=('pito_1', 'pito_2', 'pito_3'), k0=0.0, pega=(.30, 1.0), claro=1.0, secas=0.0, ralea=1.0, sube=.86, fuera=0.0):
    """n ramitas siguiendo la piel abombada. pega: cuánto se despega de la cara (0, tumbada). ralea: densidad en las calvas."""
    r = np.random.default_rng(int(n * 7 + k0 * 31 + 5))
    u, v = S.reparte(n, k0)
    p0 = S.base(u, v)
    viva = r.random(n) > np.clip(S.calva(p0) * 1.1, 0, .94) * ralea
    viva &= r.random(n) < .42 + .58 * P.suave(.12, .50, p0[:, 1])                                 # al pie, más claro: se ven los troncos
    u, v, p0 = u[viva], v[viva], p0[viva]
    n = len(u)
    N, B0 = S.normal(u, v), S.en(u, v) + S.normal0(u, v) * (r.normal(0, .016, n) + fuera)[:, None]
    tan = u_(np.cross(N, r.normal(size=(n, 3))))
    tan[:, 1] = np.abs(tan[:, 1]) * np.where(r.random(n) < sube, 1, -1)
    Y = u_(N * r.uniform(*pega, n)[:, None] + tan)
    Z = u_(N + r.normal(0, .25, (n, 3)))
    al = alto * r.uniform(.80, 1.18, n) * esc
    B = B0 - Y * (al * .60)[:, None] - N * .02
    b = S.bulto(p0)
    valle = np.clip((b - np.percentile(b, 4)) / max(1e-3, np.percentile(b, 85) - np.percentile(b, 4)), 0, 1)        # entre mata y mata no llega la luz
    luz = (.62 + .38 * P.suave(0.0, .9, p0[:, 1])) * (.70 + .30 * valle) * claro
    jit = np.clip(r.random(n) * .55 + .45 * (np.sin(p0 @ np.array((5.1, 3.3, 4.7)) + S.fa[0]) * .5 + .5), 0, 1)     # el tono va por matas, no hoja a hoja
    cel = np.array(celdas)[r.integers(0, len(celdas), n)]
    cel = np.where(r.random(n) < secas, 'seca', cel)
    out = []
    for c in sorted(set(cel)):
        i = np.where(cel == c)[0]

        def at(p, t, i=i):
            hondo = np.einsum('ijk,ik->ij', p - B0[i][:, None], N[i])
            return _viento(p, t), np.stack([np.broadcast_to(jit[i][:, None], p.shape[:2]), np.clip(.96 + hondo * 3.6, .38, 1) * luz[i][:, None]], -1)
        out.append(P.tarjetas(c, B[i], Y[i], Z[i], al[i], nu=1, nv=1, cae=0, comba=0, atrib=at,
                              normales=lambda p, z, t, i=i: u_(np.repeat(N[i][:, None], p.shape[1], 1) * .85 + z[:, None] * .16 + Y[i][:, None] * .14 + np.sin(p * 9.0) * .10)))
    return P.junta(out)


def brotes(sitios, rng, celda='vara', cruz=2, luz=1.0, menea=.9):
    """varas que se escapan: [(base, dirección, largo)…], dos tarjetas en cruz cada una."""
    out = []
    for p, d, L in sitios:
        d = u_(np.asarray(d, float))
        a0 = rng.uniform(0, pi)
        lado = u_(np.cross(d, (0.3, .1, 1.0)))
        for k in range(cruz):
            w = a0 + k * pi / 2
            z = lado * math.cos(w) + np.cross(d, lado) * math.sin(w)
            j = rng.random()
            out.append(P.tarjetas(celda, [p], [d], [z], L, nu=1, nv=3, cae=rng.uniform(.02, .16), comba=0, atrib=lambda q, t, j=j: (_viento(q, t, menea), np.stack([np.full(q.shape[:2], j), np.clip(.55 + .6 * t, 0, 1) * luz + 0 * q[..., 0]], -1)),
                                  normales=lambda q, z_, t, d=d: u_(np.array((0, .75, 0)) + .5 * z_[:, None] + 0 * q)))
    return P.junta(out) if out else None


def nucleo(S, nu, nv, hundido, luz, cerrado=False, tapas=True, pie=.42, osc_calva=.9):
    """cuerpo cerrado, un palmo por dentro de la piel, forrado con las celdas opacas; cada cuadro lleva su trozo de hoja, girado a suertes."""
    r = np.random.default_rng(nu * 31 + nv)
    U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
    q = S.en(U.ravel(), V.ravel(), hundido).reshape(nu + 1, nv + 1, 3)
    if not cerrado:
        q[..., 0] = q[..., 0] * 1.10                                                             # los tramos se meten uno en otro 5 cm
    N0 = S.normal(U.ravel(), V.ravel()).reshape(q.shape)
    cal = S.calva(S.base(U.ravel(), V.ravel())).reshape(U.shape)
    out = []

    def cuadro(Q, Nq, celda, ao):
        w, h = np.linalg.norm(Q[1] - Q[0]), np.linalg.norm(Q[3] - Q[0])
        m = H.CELDA[celda][4]
        a, c = min(.96, w / m), min(.96, h / m)
        s0, t0 = r.uniform(.02, .98 - a) if a < .96 else .02, r.uniform(.02, .98 - c) if c < .96 else .02
        s, t = np.array((s0, s0 + a, s0 + a, s0)), np.array((t0, t0, t0 + c, t0 + c))
        if r.random() < .5:
            s = s[::-1]
        W_ = np.zeros((4, 3))
        W_[:, 0] = (np.maximum(Q[:, 1], 0) / 9) ** 1.5
        out.append(P.parte(Q, Nq, P.uv_celda(celda, s, t), W_, np.stack([np.full(4, .35 + .3 * r.random()), ao], 1), [(0, 1, 2), (0, 2, 3)]))
    for i in range(nu):
        for j in range(nv):
            k = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            Q, Nq = np.array([q[a] for a in k]), np.array([N0[a] for a in k])
            ca, y = np.array([cal[a] for a in k]), Q[:, 1]
            if np.linalg.norm(np.cross(Q[2] - Q[0], Q[3] - Q[1])) < 1e-4:
                continue
            ao = luz * (.60 + .40 * P.suave(0, 1.0, y)) * (1 - (1 - osc_calva) * ca)
            cuadro(Q, Nq, 'enredo' if y.mean() < pie or ca.mean() > .35 else 'espeso', ao)
    if tapas and not cerrado:
        for lado, i in ((-1, 0), (1, nu)):
            m = nv // 2
            for j in range(0, m, 2):
                a, b_ = j, min(j + 2, m)
                Q = np.array([q[i, a], q[i, nv - a], q[i, nv - b_], q[i, b_]]) * (.97, .985, .96)
                for e in range(3):                                                            # en tres piezas, para que la hoja no salga estirada
                    R = np.array([Q[0] + (Q[1] - Q[0]) * e / 3, Q[0] + (Q[1] - Q[0]) * (e + 1) / 3, Q[3] + (Q[2] - Q[3]) * (e + 1) / 3, Q[3] + (Q[2] - Q[3]) * e / 3])
                    if np.linalg.norm(np.cross(R[2] - R[0], R[3] - R[1])) > 1e-4:
                        cuadro(R, np.tile((lado * 1.0, .1, 0), (4, 1)), 'espeso', np.full(4, luz * .8))
    return P.junta(out)


def _quieta(luz=.6):
    return lambda p, r_: (np.stack([(np.maximum(p[:, 1], 0) / 9) ** 1.5, 0 * p[:, 0], 0 * p[:, 0]], 1), np.broadcast_to((.5, luz), (len(p), 2)))


def pies(rng, n, a, c, lados=5, alto=.55):
    """los troncos del seto: varios por mata, torcidos, a la vista en los dos palmos de abajo."""
    out = []
    for k in range(n):
        x, z = -a + 2 * a * (k + .5) / n + rng.normal(0, .04), rng.uniform(-c, c)
        g = rng.uniform(.013, .030)
        out.append(P.tubo([(x, -.08, z), (x + rng.normal(0, .025), .15, z * 1.05), (x + rng.normal(0, .06), .34, z * 1.12), (x + rng.normal(0, .10), alto, z * 1.2)], [g * 1.25, g, g * .85, g * .6], MADERA, lados, _quieta(.62), v0=rng.random()))
    return out


def ramas_calva(S, rng, n=7):
    """el esqueleto que asoma en cada calva: varas en abanico pegadas al fondo, con sus tocones."""
    out, hojas = [], []
    for c, R in S.calvas:
        c = np.asarray(c, float)
        nor = np.array((0, 0, np.sign(c[2]))) if abs(c[2]) > .2 else np.array((0, 1.0, 0))
        ba = c - nor * .15 + (0, -R * 1.0, 0)
        for k in range(n):
            g = (k + .5) / n * 2 - 1 + rng.normal(0, .1)
            f = ba + np.array((g * R * 1.25, R * rng.uniform(1.5, 2.3), 0)) + nor * rng.uniform(-.02, .07)
            m = (ba + f) / 2 + np.array((g * .04, 0, 0)) + nor * rng.uniform(.0, .05)
            e = rng.uniform(.006, .013)
            out.append(P.tubo(P.bezier([ba + (g * .07, 0, 0), m, f], 6), np.linspace(e, e * .45, 6), MADERA, 4, _quieta(.8), v0=rng.random()))
            if k % 2:
                d = u_(np.array((rng.normal(0, .8), rng.uniform(.2, 1), 0)) + nor * .5)
                hojas.append((m, d, .30))
    return out, hojas


# ------------------------------------------------------------------------------------------------ piezas
TRAMOS = dict(
    # recrecido: copete a un lado, varas que se escapan y una calva baja
    mp_seto_alto=dict(semilla=71, lado=(.02, .05), copete=lambda x, z: .10 + .11 * np.sin(x * 5.2 + 1) + .05 * np.sin(x * 11 + z * 6), calvas=[((.16, .62, .50), .17)], varas=5),
    # parejo, con el lado de la calle más crecido
    mp_seto_alto_b=dict(semilla=82, lado=(.10, -.01), copete=lambda x, z: .07 + .07 * np.sin(x * 4.4 - 1.2) + .10 * np.clip(z, 0, 1), calvas=[], varas=3),
    # calva grande a media altura: el viento se llevó dos ramas y se ve la madera; arriba, el hueco que dejaron
    mp_seto_alto_c=dict(semilla=93, lado=(.0, .07), copete=lambda x, z: .12 - .17 * np.exp(-((x + .10) / .20) ** 2) + .05 * np.sin(x * 9), calvas=[((-.08, 1.30, .50), .27), ((.22, .50, -.50), .20)], varas=4),
    # el más alto, vencido hacia un lado, con una rama tronchada que cuelga por fuera
    mp_seto_alto_d=dict(semilla=104, lado=(.13, .0), copete=lambda x, z: .26 + .12 * np.sin(x * 4.0 + .6) + .16 * z, calvas=[((.24, 1.02, -.50), .20)], varas=6, rota=True),
)


def _salen(S, rng, n):
    """de dónde salen las varas: de la coronación y de los hombros, hacia arriba y un poco hacia fuera."""
    o = []
    for k in range(n):
        u, v = np.array([(k + rng.uniform(.15, .85)) / n]), np.array([.5 + rng.uniform(-.16, .16)])
        p, m = S.en(u, v)[0], S.normal(u, v)[0]
        L = rng.choice((.34, .42, .50, .62))
        o.append((p - (0, .10, 0), (rng.normal(0, .22) + m[0] * .3, 1.0, rng.normal(0, .18) + m[2] * .45), L))
    for k in range(max(1, n // 2)):                                                               # y alguna por la cara
        u, v = np.array([rng.random()]), np.array([rng.choice((.22, .30, .70, .78)) + rng.uniform(-.04, .04)])
        p, m = S.en(u, v)[0], S.normal(u, v)[0]
        o.append((p - m * .10, m * .8 + (rng.normal(0, .25), .75, 0), rng.uniform(.30, .42)))
    return o


def _sin_atravesar(m, a=.205, b_=.295, alto=.07):
    """Quita las hojas que pasan de la tierra a la calle a través del murete de la jardinera (a < |z| < b_, por debajo del borde): fuera salían como una tira verde pegada a la pared."""
    V, I = np.asarray(m['P'], float), np.asarray(m['I']).reshape(-1, 3)
    pa = np.arange(len(V))
    while True:                                                 # cada tarjeta, por la menor etiqueta de sus vértices
        q = pa.copy()
        for k in range(3):
            np.minimum.at(q, I[:, k], pa[I].min(1))
        if (q == pa).all():
            break
        pa = q
    w = np.random.default_rng(1).dirichlet((1, 1, 1), 80)
    S = np.einsum('kj,tjd->tkd', w, V[I])
    z, y = abs(S[..., 2]), S[..., 1]
    malas = np.intersect1d(pa[I[((z > a) & (z < b_) & (y < alto - .02)).any(1), 0]], pa[I[((z > b_ + .005) & (y < alto)).any(1), 0]])
    queda = ~np.isin(pa, malas)
    nuevo = np.cumsum(queda) - 1
    J = nuevo[I[queda[I[:, 0]]]].astype(np.asarray(m['I']).dtype)
    return {k: J.reshape((-1,) + np.asarray(v).shape[1:]) if k == 'I' else v[queda] if isinstance(v, np.ndarray) and len(v) == len(V) else v for k, v in m.items()}


def _escribe(pid, L, col, notas, lejos=LEJOS, **ex):
    if pid.startswith('mp_seto_bajo'):
        L = [dict(q, hojas=_sin_atravesar(q['hojas'])) for q in L]
    with H.puesta():
        e = P.escribe(pid, L, col, dict(dict(surface='grass', wind=1, lod_dist=lejos[0], foliage='mp_barrio_hojas'), **(dict(lod2_dist=lejos[1]) if len(L) > 2 else {}), **ex),
                      dict(HOJA, cob=P.cob_media(['pito_1', 'pito_2', 'pito_3'])), 'mp_barrio_hojas', SAL)
    e['notes'] = notas
    return e


def _bloque(a, c, h):
    return suelda([np.array([(sx * a, y, sz * c) for y in (0.0, h) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))])])


def tramo(pid):
    o = TRAMOS[pid]
    S, rng = Tramo(o['semilla'], calvas=o['calvas'], copete=o['copete'], lado=o['lado']), np.random.default_rng(o['semilla'] + 5)
    with H.puesta():
        made, hoj = ramas_calva(S, rng)
        var = _salen(S, rng, o['varas'])
        madera0 = pies(rng, 7, .44, .34) + made
        extra = [brotes(var, rng), brotes(hoj, rng, 'seca', 1, .8)] if hoj else [brotes(var, rng)]
        if o.get('rota'):                                                                         # la rama tronchada
            q = P.bezier([(-.18, 1.86, .30), (-.10, 2.20, .56), (.0, 1.98, .74), (.05, 1.66, .80)], 9)
            madera0.append(P.tubo(q, np.linspace(.019, .008, 9), MADERA, 5, _quieta(.9)))
            extra += [brotes([(q[5], (.5, -.6, .5), .36), (q[6], (-.5, -.8, .35), .36), (q[8], (.1, -1, .15), .40)], rng, 'pito_3', 2, .95), brotes([(q[4], (.3, -.2, .9), .34), (q[7], (-.2, -1, .6), .36)], rng, 'seca', 1, .9)]
        L0 = dict(hojas=P.junta([nucleo(S, 4, 16, .130, .74), manto(S, 330, pega=(.25, .95)), manto(S, 150, alto=.175, celdas=('roseta_1', 'roseta_2'), k0=77, pega=(.0, .25), fuera=.035, claro=1.05)] + extra), corteza=P.junta(madera0))
        L1 = dict(hojas=P.junta([nucleo(S, 3, 12, .10, .82, tapas=False), manto(S, 120, 1.45, k0=3), brotes(var[:3], rng, cruz=1)]), corteza=P.junta(pies(rng, 3, .40, .30, 3)))
        L2 = dict(hojas=P.junta([nucleo(S, 1, 8, .05, .92, tapas=False), manto(S, 38, 2.1, k0=9, pega=(.1, .5), claro=1.04)]))
    return _escribe(pid, [L0, L1, L2], _bloque(.53, .55, 2.24), 'Seto de pitósporo, tramo de 1,0 m en X × 1,2 × 2,3 m (las varas llegan a 2,8). Cualquier variante empalma con cualquier otra, también girada 180°; los extremos se tapan con mp_seto_alto_fin o mp_seto_alto_esq. COL: bloque macizo de 1,1 × 2,24 m.')


def esquina(pid):
    """mata cerrada por los cuatro lados: dobla la esquina entre dos hileras, o cierra un hueco entre un seto y lo de al lado."""
    S = Mata(.50, .50, 2.24, 61, calvas=[((.20, .66, .50), .17)], copete=lambda x, z: .16 + .10 * np.sin(x * 5 + 1) + .08 * np.sin(z * 6), n=22, n_=3.8, hombro=.17)
    return _mata(pid, S, 61, 400, (.50, .50, 2.24), 'Mata de pitósporo cerrada por los cuatro lados, 1,1 × 1,1 × 2,4 m: dobla la esquina entre dos hileras de mp_seto_alto y cierra huecos. COL: bloque de 1,0 × 2,24 m.')


def _mata(pid, S, sem, n, bloque, notas, secas=0.0, palos=(), celdas=('pito_1', 'pito_2', 'pito_3'), pega=(.25, .95), nv_=(14, 9), pies_=True, varas=5, tone=None, luz=.74, sube=.86, extra_=(), rosetas=.42):
    rng = np.random.default_rng(sem + 3)
    with H.puesta():
        made, hoj = ramas_calva(S, rng, 6) if S.calvas and pies_ else ([], [])
        var = []
        for k in range(varas):
            u, v = np.array([(k + rng.random()) / varas]), np.array([rng.uniform(.72, .97)])
            p, m = S.en(u, v)[0], S.normal(u, v)[0]
            var.append((p - (0, .10, 0), (rng.normal(0, .25) + m[0] * .5, 1.0, rng.normal(0, .25) + m[2] * .5), rng.choice((.34, .44, .56))))
        m0 = (pies(rng, 6, S.a * .8, S.cc * .7) if pies_ else []) + made + list(palos)
        L0 = dict(hojas=P.junta([nucleo(S, nv_[0], nv_[1], .115, luz, True), manto(S, n, secas=secas, celdas=celdas, pega=pega, sube=sube)] + ([manto(S, int(n * rosetas), alto=.175, celdas=('roseta_1', 'roseta_2'), k0=77, pega=(0, .25), fuera=.035, claro=1.05)] if rosetas else []) + [q for q in (brotes(var, rng), brotes(hoj, rng, 'seca', 1, .8), *extra_) if q is not None]), corteza=P.junta(m0) if m0 else None)
        L1 = dict(hojas=P.junta([nucleo(S, 8, 5, .09, luz + .08, True), manto(S, int(n * .36), 1.45, k0=3, secas=secas, celdas=celdas, pega=pega, sube=sube)]), corteza=P.junta(list(palos)[::3]) if palos else None)
        L2 = dict(hojas=P.junta([nucleo(S, 6, 3, .04, luz + .17, True), manto(S, int(n * .11), 2.1, k0=9, pega=(.1, .5), claro=1.04, secas=secas, celdas=celdas, sube=sube)]))
    return _escribe(pid, [L0, L1, L2], _bloque(*bloque), notas)


def remate(pid):
    """extremo de una hilera: media mata que sale 15 cm del plano X = 0 hacia +X, para que el seto acabe redondo y no cortado a cuchillo."""
    S = Mata(.20, .50, 2.20, 77, copete=lambda x, z: .10 + .09 * np.sin(z * 5 + 1), n=18, n_=2.6, hombro=.18)
    rng = np.random.default_rng(78)

    def media(p):
        """quita lo que queda dentro del seto."""
        t = p['P'][p['I']].mean(1)
        I = p['I'][t[:, 0] > -.10]
        q, inv = np.unique(I, return_inverse=True)
        return P.parte(p['P'][q], p['N'][q], p['T'][q], p['W'][q], p['V'][q], inv.reshape(-1, 3))
    with H.puesta():
        L0 = dict(hojas=P.junta([media(nucleo(S, 12, 9, .115, .74, True)), media(manto(S, 300)), media(manto(S, 120, alto=.175, celdas=('roseta_1', 'roseta_2'), k0=77, pega=(0, .25), fuera=.035, claro=1.05)), brotes([((.10, 2.0, .18), (.3, 1, .2), .44), ((.16, 1.3, -.30), (1, .6, -.3), .34)], rng)]), corteza=P.junta(pies(rng, 2, .10, .34)))
        L1 = dict(hojas=P.junta([media(nucleo(S, 8, 5, .08, .82, True)), media(manto(S, 110, 1.45, k0=3))]))
        L2 = dict(hojas=P.junta([media(nucleo(S, 6, 3, .04, .92, True)), media(manto(S, 34, 2.1, k0=9, pega=(.1, .5), claro=1.04))]))
    return _escribe(pid, [L0, L1, L2], None, 'Extremo redondeado de una hilera de mp_seto_alto: mira a +X y sale 25 cm del plano X = 0. Sin colisión.')


class Bajo(Tramo):
    """un metro del seto recortado que crece en una jardinera de obra de 60 cm: el pie sale de la tierra, por dentro del borde, y a un palmo de altura la mata ya lo rebosa."""
    A, ALTO, Y0, RC = .335, 1.02, .0, .15

    def base(s, u, v):
        z, y, _, _ = s._perfil(v)
        return np.stack([np.asarray(u, float) - .5, y, z * (1 - .44 * P.suave(.34, .02, y))], 1)


BAJOS = dict(
    mp_seto_bajo=dict(semilla=311, lado=(.03, .0), copete=lambda x, z: .10 + .05 * np.sin(x * 5.0 + 1) + .03 * np.sin(x * 12 + z * 7), calvas=[((.14, .42, .335), .12)], varas=2),
    mp_seto_bajo_b=dict(semilla=322, lado=(.0, .045), copete=lambda x, z: .12 + .05 * np.sin(x * 6.1 - 1) + .06 * z, calvas=[], varas=3),
    mp_seto_bajo_c=dict(semilla=333, lado=(.02, .02), copete=lambda x, z: .10 - .07 * np.exp(-((x - .08) / .18) ** 2) + .04 * np.sin(x * 9), calvas=[((-.18, .52, -.335), .15)], varas=2),
)


def bajo(pid):
    o = BAJOS[pid]
    S, rng = Bajo(o['semilla'], n=13, sale=(.030, .085), radio=(.15, .27), calvas=o['calvas'], copete=o['copete'], lado=o['lado']), np.random.default_rng(o['semilla'] + 5)
    with H.puesta():
        made, hoj = ramas_calva(S, rng, 5)
        var = _salen(S, rng, o['varas'])
        ros = dict(alto=.155, celdas=('roseta_1', 'roseta_2'), k0=77, pega=(.0, .25), fuera=.03, claro=1.05)
        extra = [q for q in (brotes(var, rng), brotes(hoj, rng, 'seca', 1, .8) if hoj else None) if q is not None]
        L0 = dict(hojas=P.junta([nucleo(S, 4, 12, .095, .74, pie=.12), manto(S, 210, alto=.28, pega=(.20, .85)), manto(S, 110, **ros)] + extra), corteza=P.junta(pies(rng, 6, .44, .15, alto=.30) + made))
        L1 = dict(hojas=P.junta([nucleo(S, 3, 8, .07, .82, tapas=False, pie=.12), manto(S, 80, 1.45, alto=.28, k0=3)]))
        L2 = dict(hojas=P.junta([nucleo(S, 1, 6, .035, .92, tapas=False, pie=.0), manto(S, 24, 2.1, alto=.28, k0=9, pega=(.1, .5), claro=1.04)]))
    return _escribe(pid, [L0, L1, L2], _bloque(.52, .335, 1.02), 'Seto de pitósporo recortado, tramo de 1,0 m en X × 0,75 × 1,12 m, para jardineras de obra de 60 cm: el pivote es la tierra y el pie no llega al borde. Empalma girado 180°; los extremos, mp_seto_bajo_fin.', lejos=(11, 28))


def bajo_fin(pid):
    S = Mata(.47, .31, 1.10, 344, n=14, sale=(.03, .08), radio=(.16, .28), copete=lambda x, z: .05 + .04 * np.sin(x * 5 + 1), n_=3.6, hombro=.15, y0=.0, estrecha=-.10)
    return _mata(pid, S, 344, 250, (.47, .33, 1.02), 'Mata de pitósporo cerrada por los cuatro lados, 1,0 × 0,75 × 1,15 m: principio y fin de una hilera de mp_seto_bajo.', nv_=(12, 6), varas=2, celdas=('pito_1', 'pito_2', 'pito_3'), rosetas=.45)


def al_pie(pid):
    """hojas y palitos caídos al pie: una sola tarjeta tumbada, con la orilla deshilachada. Sin colisión y sin viento."""
    def capa(nu, k):
        at = lambda p, t: (0 * p, np.broadcast_to((.5, .95), p.shape[:2] + (2,)))                                                     # noqa: E731
        return dict(hojas=P.junta([P.tarjetas('suelo', [(x - .0, .010 + .006 * i, z + .42)], [(g, 0, -1)], [(0, 1, 0)], .84, nu=nu, nv=nu, cae=0, comba=0, atrib=at, normales=lambda p, z_, t: np.broadcast_to((0, 1.0, 0), p.shape).copy()) for i, (x, z, g) in enumerate(((-.28, .02, .15), (.30, -.03, -.5))[:k])]))
    with H.puesta():
        L = [capa(2, 2), capa(1, 2)]
    return _escribe(pid, L, None, 'Hojas de pitósporo, verdes, amarillas y pardas, con palitos: corro de 1,4 × 0,9 m pegado al suelo. Sin colisión.', lejos=(12, 30))


def _palo(rng, a, d, L, g, lados=7, curva=.03):
    """rama cortada a sierra."""
    a, d = np.asarray(a, float), u_(np.asarray(d, float))
    q = P.tuerce(P.bezier([a, a + d * L * .5 + rng.normal(0, curva, 3), a + d * L], 5), rng, .012, 2.0)
    return P.tubo(q, np.linspace(g, g * .62, 5), MADERA, lados, _quieta(.95), v0=rng.random(), tapa=True)


def poda(pid):
    """montones de ramas de poda, con más madera que hoja: la brigada las deja de pie, con el corte hacia abajo y apoyadas unas en otras.
    a: lo que asoma de una saca llena (el pivote, en la boca de la saca). b: el montón del suelo, 1,9 × 1,2 × 2,3 m."""
    with H.puesta():
        rng = np.random.default_rng(dict(mp_poda_a=211, mp_poda_b=223)[pid])
        pito = ('pito_1', 'pito_2', 'pito_3', 'seca')
        if pid[-1] == 'a':
            S = Mata(.46, .46, 1.18, 211, estrecha=-.10, n=12, sale=(.05, .19), radio=(.16, .30), copete=lambda x, z: .16 * np.sin(x * 8) + .12 * np.sin(z * 9 + 1), n_=2.4, hombro=.30, y0=-.06)
            palos = []
            for k in range(16):
                w, e = k * 2.4, .16 + .20 * rng.random()
                palos.append(_palo(rng, (e * math.cos(w), .02, e * math.sin(w)), (math.cos(w) * rng.uniform(.15, .75), 1.0, math.sin(w) * rng.uniform(.15, .75)), rng.uniform(.85, 1.55), rng.uniform(.008, .020), 5))
            pal = brotes([(rng.uniform(-.34, .34, 3) * (1, 0, 1) + (0, rng.uniform(.25, .95), 0), (rng.normal(0, .8), rng.uniform(.3, 1), rng.normal(0, .8)), rng.uniform(.36, .46)) for _ in range(22)], rng, 'seca', 2, .95)
            return _mata(pid, S, 211, 150, (.46, .46, 1.30), 'Ramas que asoman de una saca de poda: se pone encima de mp_saca_poda, con el pivote en la boca (0,93 m).', .30, palos, celdas=pito, pies_=False, varas=0, pega=(.6, 1.9), nv_=(10, 5), luz=.90, sube=.80, extra_=(pal,), rosetas=0)
        S = Mata(.88, .54, 2.16, 223, estrecha=-.02, n=30, sale=(.04, .21), radio=(.18, .36), copete=lambda x, z: .20 * np.sin(x * 5 + .6) + .09 * np.sin(x * 11) + .08 * np.sin(z * 9), n_=3.0, hombro=.30, y0=.02,
                 calvas=[((x, .34, s * .54), .34) for s in (1, -1) for x in (-.62, 0, .62)] + [((s * .88, .34, 0), .36) for s in (1, -1)])                      # los dos palmos de abajo son palos, no hoja
        palos = []
        for s in (1, -1):
            for k in range(17):                                                                       # de pie: el corte abajo y por fuera, la punta hacia dentro
                x = -.84 + 1.68 * (k + rng.uniform(.1, .9)) / 17
                g = rng.choice((.011, .014, .018, .024, .033))
                palos.append(_palo(rng, (x, .01, s * rng.uniform(.44, .58)), (rng.normal(0, .22), 1.0, -s * rng.uniform(.02, .16)), rng.uniform(1.0, 1.7), g, 6 if g > .02 else 5))
            for k in range(4):
                palos.append(_palo(rng, (s * rng.uniform(.84, .94), .01, -.42 + .28 * k), (-s * rng.uniform(.02, .18), 1.0, rng.normal(0, .15)), rng.uniform(.9, 1.5), rng.uniform(.012, .028), 5))
        for _ in range(9):                                                                            # y las que se han ido al suelo
            palos.append(_palo(rng, (rng.uniform(-.8, .6), rng.uniform(.03, .08), rng.choice((-1, 1)) * rng.uniform(.58, .70)), (1, rng.uniform(-.01, .06), rng.normal(0, .25)), rng.uniform(.5, 1.0), rng.uniform(.010, .026), 5))
        for _ in range(10):
            palos.append(_palo(rng, (rng.uniform(-.7, .7), 1.6, rng.uniform(-.3, .3)), (rng.normal(0, .5), 1.0, rng.normal(0, .4)), rng.uniform(.75, 1.2), rng.uniform(.006, .013), 4))
        pal = brotes([((x, y, s * .50), (rng.normal(0, .7), rng.uniform(.1, 1), s * .7), rng.uniform(.36, .46)) for s in (1, -1) for x, y in zip(rng.uniform(-.85, .85, 20), rng.uniform(.6, 2.1, 20))], rng, 'seca', 2, .95)
        return _mata(pid, S, 223, 380, (.88, .54, 2.22), 'Montón de ramas de poda de pie, con los cortes abajo y a la vista; 1,9 × 1,2 × 2,3 m. COL: bloque macizo de 2,22 m.', .28, palos, celdas=pito, pies_=False, varas=0, pega=(.5, 1.7), nv_=(14, 8), luz=.95, sube=.78, extra_=(pal,), rosetas=0)


HACE = {**{k: tramo for k in TRAMOS}, **{k: bajo for k in BAJOS}, 'mp_seto_bajo_fin': bajo_fin, 'mp_seto_alto_esq': esquina, 'mp_seto_alto_fin': remate, 'mp_seto_pie': al_pie, 'mp_poda_a': poda, 'mp_poda_b': poda}
SAL = ''
if __name__ == '__main__':
    SAL = sys.argv[1]
    os.makedirs(SAL, exist_ok=True)
    out = {}
    for pid in (sys.argv[2].split(',') if len(sys.argv) > 2 else HACE):
        out[pid] = HACE[pid](pid)
    funde(os.path.join(SAL, 'props_manifest.mas.5.json'), 'props', json.loads(json.dumps(out, default=float)))
