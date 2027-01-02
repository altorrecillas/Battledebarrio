"""La roca de las calas: conglomerado en capas casi horizontales, costras claras que vuelan, surcos de agua y grietas.

Dos partes. `relieve()` prepara en una rejilla de 25 cm la cota de la roca y la del suelo suelto que la tapa (arena, tierra), a partir de cl_plano: donde se
pisa no se aparta de él. `pared()` llena con esa cota un volumen, lo desplaza en horizontal capa a capa (así salen viseras y huecos de verdad, no un relieve
estirado), saca su superficie y la simplifica. La roca se mete bajo el suelo suelto y el suelo bajo la roca: no hay costura que casar ni hueco por el que se
vea el vacío. El resultado se guarda en ~/.cache/battledebarrio/costa y solo se rehace si cambia este archivo o el trazado (un minuto y medio).
"""
import hashlib
import math
import os
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from . import cl_plano as P
from . import datos as D

CAJA = (-105.0, -12.0, 110.0, 172.0)                       # x0, z0, x1, z1: la zona que dibuja cl_terreno
G = .25
M = 3.0                                                    # margen de la rejilla por fuera de la caja
ruido = D.ruido
sm = D._sm


def gauss(A, s):
    """Media gaussiana (s en metros) con el borde repetido."""
    n = max(1, int(3 * s / G + .5))
    k = np.exp(-.5 * (np.arange(-n, n + 1) * G / s) ** 2)
    k /= k.sum()
    for e in (0, 1):
        q = [(0, 0), (0, 0)]
        q[e] = (n, n)
        B = np.pad(A, q, 'edge')
        out = np.zeros_like(A)
        for i, w in enumerate(k):
            out += w * (B[i:i + A.shape[0]] if e == 0 else B[:, i:i + A.shape[1]])
        A = out
    return A


def cercano(m, X, Z):
    """Distancia a la casilla marcada más próxima y su índice plano (inundación por saltos)."""
    nz, nx = m.shape
    J, I = np.indices(m.shape)
    bj, bi = np.where(m, J, -9999), np.where(m, I, -9999)
    d = np.where(m, 0.0, 1e12)
    s = 2 ** int(math.ceil(math.log2(max(nz, nx))) - 1)
    while s >= 1:
        for dj in (-s, 0, s):
            for di in (-s, 0, s):
                if not dj and not di:
                    continue
                a = (slice(max(0, dj), nz + min(0, dj)), slice(max(0, di), nx + min(0, di)))
                c = (slice(max(0, -dj), nz + min(0, -dj)), slice(max(0, -di), nx + min(0, -di)))
                j, i = bj[a], bi[a]
                e = (J[c] - j) ** 2.0 + (I[c] - i) ** 2.0
                k = (j >= 0) & (e < d[c])
                d[c] = np.where(k, e, d[c])
                bj[c], bi[c] = np.where(k, j, bj[c]), np.where(k, i, bi[c])
        s //= 2
    return np.sqrt(d) * G, np.clip(bj, 0, nz - 1) * nx + np.clip(bi, 0, nx - 1)


def a_poligono(anillo, x, z):
    """Distancia con signo al contorno (negativa dentro)."""
    d = P.a_linea(x, z, list(anillo) + [anillo[0]])[0]
    return np.where(P.dentro(anillo, x, z), -d, d)


def bil(A, x, z, R):
    """Lee una o varias capas [(c,) nz, nx] de la rejilla."""
    i, j = np.clip((x - R.x0) / G, 0, A.shape[-1] - 1.001), np.clip((z - R.z0) / G, 0, A.shape[-2] - 1.001)
    i0, j0 = i.astype(np.int64), j.astype(np.int64)
    f, g = i - i0, j - j0
    k = j0 * A.shape[-1] + i0
    B = A.reshape(*A.shape[:-2], -1)
    return (B[..., k] * (1 - f) + B[..., k + 1] * f) * (1 - g) + (B[..., k + A.shape[-1]] * (1 - f) + B[..., k + A.shape[-1] + 1] * f) * g


# ------------------------------------------------------------------------------------------------ relieve
TRINCHERAS = ('escalera', 'senda')                         # cajas talladas en la ladera: pared de mampostería abajo y roca encima
MAMPOSTERIA = 2.3


def cajas_talladas():
    """Escaleras, sendas y bancales con pared: (rampa o llano de cl_plano, alto de la mampostería, cuánto se echa atrás la roca encima)."""
    out = []
    for e in P.EXACTAS:
        if e['tipo'] in TRINCHERAS and e.get('nombre') != 'salida del bancal a la cala':
            out.append((e, MAMPOSTERIA, .25))
        elif e['tipo'] == 'bancal':
            out.append((e, .0, .0))
    return out


def _linde(e, X, Z):
    """Distancia fuera de la pieza (negativa dentro) y cota de su punto más cercano."""
    if 'linea' in e:
        d, n, t = P.a_linea(X, Z, e['linea'])
        c = np.array([q[2] for q in e['linea']])
        return d - e['ancho'] / 2, c[n] + (c[n + 1] - c[n]) * t
    return a_poligono(e['poligono'], X, Z), np.full(X.shape, e['cota'])


@lru_cache(None)
def relieve():
    """Rejillas de 25 cm: S suelo del juego, H cota de la roca, Y cota del suelo suelto, W cuánto hay de roca (0…1), Ux, Uz cuesta arriba, cot horizontal por
    metro de subida, dm lo que puede volar sin estorbar, da distancia a lo que se pisa, g surcos de agua."""
    x0, z0 = CAJA[0] - M, CAJA[1] - M
    X, Z = np.meshgrid(x0 + np.arange(int((CAJA[2] - CAJA[0] + 2 * M) / G) + 1) * G, z0 + np.arange(int((CAJA[3] - CAJA[1] + 2 * M) / G) + 1) * G)
    R = SimpleNamespace(x0=x0, z0=z0, X=X, Z=Z)
    S = D.altura(X, Z)
    lid = D.terreno(X, Z)
    lid = np.where(lid < .5, np.minimum(P._mar(X, Z), lid), lid)
    j, i = P.casilla(X, Z)
    suelta_ = P.rejilla('duenyo')[j, i] < 0                 # casillas que no son de una rampa ni de un llano
    pisa = P.rejilla('unido').astype(bool)[j, i] & P.dentro(P.LIMITE, X, Z)
    # --- el relieve sin lo tallado: LiDAR donde el trazado puso escalones de verdad
    fuera = np.full(X.shape, 99.0)
    for e in P.EXACTAS:
        if e['tipo'] in ('escalera', 'senda', 'bancal', 'repisa', 'paso'):
            fuera = np.minimum(fuera, _linde(e, X, Z)[0])
    roca = {p['nombre']: p for p in P.de_tipo('roca de fondo', 'cresta de roca')}
    for p in roca.values():
        fuera = np.minimum(fuera, a_poligono(p['poligono'], X, Z))
    N = np.where(fuera < .8, lid, S)
    da, cual = cercano(pisa, X, Z)
    liso = gauss(N, .45)
    N = np.where(da > 1.2, liso, N)
    # la arena se arrima a la repisa por el lado de tierra y al paso donde casi llega a su altura: un talud corto en vez de un canto a regla
    for t_ in ('repisa', 'paso'):
        L_ = [_linde(e, X, Z) for e in P.EXACTAS if e['tipo'] == t_]
        d = np.minimum.reduce([q[0] for q in L_])
        h = L_[0][1] if len(L_) == 1 else np.where(L_[0][0] <= d, L_[0][1], L_[1][1])
        q = sm(.35, .60, S) * (d > 0) * (S < h)
        if t_ == 'paso':
            q = q * (1 - sm(.40, .55, h - S))
        arr = np.maximum(S, h - .9 * (np.hypot(np.maximum(d, 0), .25) - .25))       # con el borde redondeado
        S = np.where(d < 1.6, S + (arr - S) * q, S)
        N = np.where(d < 1.6, N + (np.maximum(N, S) - N) * q, N)
    # --- paredes de lo tallado
    parterre = np.full(X.shape, 99.0)
    jardinera = np.minimum.reduce([a_poligono(p['poligono'], X, Z) for p in P.de_tipo('parterre', 'celosía')])
    for p in P.de_tipo('parterre', 'celosía'):
        parterre = np.minimum(parterre, a_poligono(p['poligono'], X, Z) - (.45 if p['tipo'] == 'celosía' else 0))      # entre una celosía y el corte, el suelo sigue a nivel: si no, el muro se coronaba en V bajo sus postes
    for p in P.de_tipo('celosía'):                          # al pie de la que va suelta, el terreno a la cota de sus postes hasta el canto del corte: el vuelo láser traía ahí una vaguada
        q = p['poligono']
        if min(math.dist(q[0], q[1]), math.dist(q[1], q[2])) < .8 and not (parterre[P.dentro(q, X, Z)] < -1).any():
            d = a_poligono(q, X, Z)
            N = np.maximum(N, np.where(d < 1.6, p['cota'] - .04 - .25 * np.maximum(d - .6, 0), -99))
    H = N.copy()
    d_tal, tope, a_plomo = np.full(X.shape, 99.0), np.zeros(X.shape), np.zeros(X.shape, bool)
    for e, muro, atras in cajas_talladas():
        d, h = _linde(e, X, Z)
        arriba = (pisa & (S > h + 1.2)) | (parterre < .05)  # encima se anda o hay un parterre: la pared sube a plomo
        firme = gauss(arriba.astype(float), .35) > .12
        pegado = (np.abs(d) < .20) & (jardinera < .35)       # solo donde el parterre arranca del mismo muro; con un palmo más de por medio, el rellano de tierra de siempre
        if pegado.any():
            a_plomo |= firme & (d < 1.5) & (cercano(pegado, X, Z)[0] < 1.5)
        sobra = gauss(np.clip(N - h - muro, -1, 6), .5)        # poca tierra por encima del muro: talud; mucha: corte de roca
        H = np.where(firme, H, np.minimum(H, h + muro + np.interp(sobra, [.9, 2.2], [.85, 11]) * np.maximum(0, d - atras)))
        tope = np.where(d < d_tal, h + muro, tope)           # la coronación del muro más próximo
        d_tal = np.minimum(d_tal, d)
    for e in P.EXACTAS:                                     # la salida del bancal a la cala va por la arena: taludes, no muros
        if e.get('nombre') == 'salida del bancal a la cala':
            d, h = _linde(e, X, Z)
            H = np.where(d < 6, np.clip(H, h - .62 * np.maximum(d, 0), h + .62 * np.maximum(d, 0)), H)
    Y = H.copy()
    # --- repisa y paso: roca que se pisa; por fuera, labio roto hacia el mar y pared hacia tierra
    banco = np.full(X.shape, 99.0)
    hb = np.zeros(X.shape)
    d_isl = np.minimum.reduce([a_poligono(p['poligono'], X, Z) for p in roca.values() if p['tipo'] == 'roca de fondo' and p['cota'] < 8] + [np.full(X.shape, 99.0)])
    for e in P.EXACTAS:
        if e['tipo'] in ('repisa', 'paso'):
            d, h = _linde(e, X, Z)
            k = d < banco
            banco, hb = np.where(k, d, banco), np.where(k, h, hb)
            w = .20 + .55 * (.5 + .5 * ruido(X, Z, 1.9, 301)) + .5 * np.clip(ruido(X, Z, 6.5, 302), 0, 1)
            w = np.where(d_isl < 2.5, np.minimum(w, .35), w)     # frente al islote, el canal no se estrecha
            labio = h - .04 - np.where(d_isl < 2.5, 6.0, 2.7) * np.maximum(0, d - w)        # más empinado de lo que se puede subir a pie
            pie = .32 if e['tipo'] == 'repisa' else .1          # la pared de tierra arranca un palmo por fuera: nada invade lo que se pisa
            H = np.minimum(np.maximum(H, labio), h + (9.0 if e['tipo'] == 'repisa' else 2.6) * np.maximum(0, d - pie))
            Y = np.minimum(Y, h + (9.0 if e['tipo'] == 'repisa' else 2.6) * np.maximum(0, d - pie))
    # --- rocas de fondo: contrafuerte del cabo, islotes, lomo y cresta del espolón
    suelta = np.full(X.shape, 99.0)
    for n, p in roca.items():
        d = a_poligono(p['poligono'], X, Z)
        cresta = p['tipo'] == 'cresta de roca'
        alto = P.suelo(X, Z) + p['altura'] if cresta else p['cota']
        grande = p['cota'] > 8
        w = (.10 if cresta else .45) * ruido(X, Z, 1.6, 311) + (0 if cresta else .5) * ruido(X, Z, 4.5, 312)
        t = alto + (.9 if grande else .15) * ruido(X, Z, 5.0, 313) + (.5 if grande else .12) * ruido(X, Z, 1.7, 314)
        f = t - (.25 if cresta else .6) * np.exp(np.minimum(d + w, 0) / (.25 if cresta else .8)) - (7.0 if cresta else 3.6 if grande else 2.4) * np.maximum(0, d + w)
        f = np.maximum(f, np.where(d + w > 0, (.9 if not grande and not cresta else -99) - .9 * (d + w), -99)) if not grande and not cresta else f      # zócalo bajo el agua
        if not grande and not cresta:                       # entre la repisa y el islote, una grieta y una pared a plomo: por ahí no se sube
            f = np.where(banco > .02, np.minimum(f, np.minimum(hb - .7 + 9 * np.maximum(0, banco - .70), hb + .75 + 9 * np.maximum(0, banco - 2.0))), f)      # y un escalón bajo antes de la pared
        H = np.maximum(H, np.where(d < 9, f, -99))
        suelta = np.minimum(suelta, d)
    S = np.where((suelta < .9) & (suelta > 0), np.minimum(S, N), S)     # al pie de una roca de fondo la rejilla del trazado viene difuminada
    # lo que se pisa manda
    en_banco = banco < .02
    repisa = np.minimum.reduce([_linde(e, X, Z)[0] for e in P.EXACTAS if e['tipo'] == 'repisa'])
    libre = pisa & ~en_banco & ~(fuera < .02) & suelta_ & ~((repisa < 3) & (S > hb + .35))      # la ladera que arranca de la repisa es pared, no suelo
    libre &= ~((banco < 1.1) & (S < hb - .45))      # donde el paso o la repisa caen a la arena, el canto es roca rota y no un corte
    tendida = pisa | ((np.hypot(*np.gradient(gauss(S, .4), G)) < .5) & (suelta > 1.5))      # bajo un trasto no se anda, pero la arena sigue
    libre |= tendida & (banco > 0) & (banco < np.where(pisa, 1.6, 3.0)) & (S < hb + .18) & (S > np.where(repisa < 1.6, .55, hb - .45)) & (fuera > -.02)      # la arena arrimada llega hasta el canto
    q = S                                                    # al pie de un corte, la casilla que ya trepa por él es roca: si no, quedaba una lasca de tierra en punta
    for eje in (0, 1):
        q = np.max([np.roll(q, k_, eje) for k_ in (-2, -1, 0, 1, 2)], 0)
    libre &= ~((np.hypot(*np.gradient(gauss(S, .3), G)) > 1.35) & (q - S > .5) & (d_tal > 2.6))
    dl, cl = cercano(libre, X, Z)
    techo = S.ravel()[cl].reshape(S.shape) - .30 + 8.0 * np.maximum(0, dl - .45)
    k = (suelta < 3) | (banco < 6)
    H = np.where(k, np.minimum(H, techo), H)
    dal = cercano(libre & (np.abs(S - hb) < .5), X, Z)[0]     # la arena entra en la roca por donde está a su altura, no por un canto
    invade = np.where(en_banco, 1 - sm(.4, 1.0, dal / (1.5 + 1.3 * ruido(X, Z, 2.1, 323) + .5 * ruido(X, Z, .7, 324))), 0)
    canto = (banco > .02) & (banco < .30) & (S < hb - .25)     # un canto vivo: la arena se queda a dos palmos y el filo es de roca
    if canto.any():
        invade = invade * sm(.25, 1.1, cercano(canto, X, Z)[0] + .25 * ruido(X, Z, .8, 325))
    ras = cercano(libre & (np.abs(S - hb) < .2), X, Z)[0]      # donde la arena de fuera está a ras, sigue hacia dentro sin dejar una raja en la junta
    invade = np.where(en_banco, np.maximum(invade, 1 - sm(.35, .9, ras + .2 * ruido(X, Z, .8, 326))), 0)
    H = np.where(en_banco, hb - .07 * invade + .022 * ruido(X, Z, .9, 321) + .018 * ruido(X, Z, .42, 322) - .006, H)
    # --- cuánta roca asoma
    Hs = gauss(H, .5)
    gz, gx = np.gradient(Hs, G)
    pend = np.hypot(gx, gz)
    W = sm(.76, 1.24, pend + .30 * ruido(X, Z, 6.0, 331) + .15 * ruido(X, Z, 1.6, 332))
    W = np.clip(gauss(W, .55) * 1.7 - .12, 0, 1)
    W = np.maximum(W, 1 - sm(.6, 2.2, np.minimum(suelta, banco) + .4 * ruido(X, Z, 1.3, 333)))
    W = np.maximum(W, (1 - sm(2.6, 4.2, repisa + .5 * ruido(X, Z, 1.3, 333))) * sm(.3, .7, S - hb))      # los rellanos altos de la pared, de roca también
    W = np.where(libre, 0, W) * sm(.05, .40, dl)
    Wr = W
    cae = sm(.1, .7, gauss(tope - N, .35))                  # donde el terreno baja por debajo del muro, la roca se queda más atrás: una laja suelta contra los peldaños no es nada
    W = W * np.where(d_tal < 90, sm(0, 1, (d_tal - (.10 + .45 * cae)) / (.45 + .15 * cae)), 1)     # junto a una escalera, primero el muro y luego la roca
    W = np.where(en_banco, 1, W)
    borde = np.minimum.reduce([X - CAJA[0], CAJA[2] - X, Z - CAJA[1], CAJA[3] - Z])
    W = W * sm(.5, 3.0, borde)
    for e, *_ in cajas_talladas():
        W = np.where(_linde(e, X, Z)[0] < -.05, 0, W)
    # cuesta arriba, en grande
    Hm = gauss(H, 1.1)
    gz, gx = np.gradient(Hm, G)
    q = np.hypot(gx, gz)
    R.Ux, R.Uz = gx / np.maximum(q, .05), gz / np.maximum(q, .05)
    R.cot = np.minimum(1 / np.maximum(gauss(pend, .8), .3), 1.1)
    R.dm = np.clip(np.minimum(np.minimum(dl, np.where(banco < 90, np.maximum(banco, 0) + 99 * (banco > 3), 99)), np.maximum(d_tal, 0) + .12) * .85 - .12, .0, 1.4)
    R.dm = np.where(en_banco, 0, R.dm)
    a = .5 + .5 * ruido(X, Z, 3.4, 341)
    b_ = np.abs(ruido(X + .7 * ruido(X, Z, 1.5, 343), Z, 2.3, 342))
    R.g = gauss(.75 * np.exp(-(b_ / .16) ** 2) * sm(.35, .75, a) + .25 * np.exp(-(np.abs(ruido(X, Z, 1.1, 344)) / .12) ** 2) * sm(.4, .8, 1 - a), .3)
    # --- el suelo suelto: se mete por debajo de la roca corriéndose cuesta arriba; donde se acaba la roca, los dos a ras
    honda = sm(.1, 2.4, cercano((W < .03) & ~libre & (d_tal > .7), X, Z)[0])      # solo donde se acaba en ladera: ante un muro o la arena, la pared conserva su relieve
    mete = 2.1 * sm(.25, .95, W) * honda
    Y = np.where((W > .02) & ~en_banco, bil(Y, X - R.Ux * mete, Z - R.Uz * mete, R) - .10 * W, Y)
    Y = np.where(en_banco, hb - .018, np.where((banco < 1.6) & (W > .5), np.minimum(Y, hb - .42), Y))
    W = np.where(a_plomo & (d_tal < 1.0) & (W < .5), 0, W)
    k = sm(.35, .75, gauss(Wr, .4)) * (d_tal < 2.6) * (1 - sm(1.8, 2.6, d_tal)) * ~a_plomo      # entre el muro y la roca, un rellano de tierra, no una cinta a plomo
    Y = Y + (np.minimum(Y, tope + .22 * np.maximum(d_tal, 0)) - Y) * k
    for e in P.EXACTAS:                                   # bajo la repisa no asoma la cota del trazado por fuera del labio
        if e['tipo'] == 'repisa':
            d, h = _linde(e, X, Z)
            Y = np.where((d > -.3) & (d < 1.6) & (N < h - .3), np.minimum(Y, N), Y)
    en_caja = np.full(X.shape, 99.0)
    for e in P.EXACTAS:
        if e['tipo'] not in ('repisa', 'paso'):
            en_caja = np.minimum(en_caja, _linde(e, X, Z)[0])
    Y = np.where(libre | ((en_caja < .02) & ~en_banco), S, Y)
    k = (banco > .02) & (banco < 2.4) & (S > .5) & (en_caja > .1) & (d_isl > 3) & ((S < hb + .5) | (W > .5))        # al pie de la pared, la arena tendida: ni zanjas ni picos
    Ys = np.where(k & ~libre, np.maximum(Y, np.minimum(S, hb) - .03 - .27 * sm(.5, 1.2, banco)), Y)
    Ys = gauss(np.where(k, np.minimum(Ys, hb + .03 + .05 * np.maximum(banco, 0)), Ys), .40)
    Y = np.where(k, Y + (Ys - Y) * sm(.02, .3, banco) * (1 - sm(1.8, 2.4, banco)), Y)
    W = np.where((en_caja < -.05) & ~en_banco, 0, W)
    H = np.where((d_tal < .13) & ~en_banco, np.minimum(H, S - 1.2), H)
    R.S, R.N, R.H, R.Y, R.W, R.da, R.dl, R.banco, R.hb, R.tal, R.pend, R.pisa, R.borde = S, N, H - .5 * (1 - sm(0, .55, W)), Y, W, da, dl, banco, hb, d_tal, pend, pisa, borde
    R.invade = np.where(banco < 1.5, invade.ravel()[cercano(en_banco, X, Z)[1]].reshape(invade.shape), 0) if en_banco.any() else invade      # por fuera, lo del canto: al interpolar en la junta no se parte por la mitad
    R.fondo = np.where(banco < 2.2, np.minimum(1.7, .9 * np.maximum(banco - .06, 0)), 1.7)      # el labio de la repisa no retrocede hasta enseñar el canto recto de la hoja
    R.campos = np.stack([R.Ux, R.Uz, R.W * honda, R.cot, R.dm, R.g, np.clip(1.15 - da / 45, .45, 1), R.fondo, hb])
    return R


# ------------------------------------------------------------------------------------------------ capas
@lru_cache(None)
def estratos():
    """Tabla por centímetros de altura corregida (de −6 a 30 m): clase (1 costra), vuelo, distancia al medio de la capa y número de capa."""
    az = np.random.default_rng(41)
    n = 3600
    clase, vuelo, medio, num = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n, int)
    y, k, dura = 0, 0, False
    while y < n:
        if dura:
            e = int(az.choice([18, 24, 32, 44, 56], p=[.2, .28, .26, .16, .1]))
            v = az.uniform(.22, .62) + .22 * (e > 40)
        else:
            e = int(az.choice([45, 70, 100, 140, 185], p=[.22, .3, .24, .15, .09]))
            v = -az.uniform(.06, .26)
        t = np.clip((np.arange(y, min(n, y + e)) - y) / e, 0, 1)
        a = slice(y, min(n, y + e))
        clase[a], num[a] = dura, k
        vuelo[a] = v + (-.10 * (2 * t - 1) ** 2 + .05 * t if dura else -.30 * t ** 2.2 * min(1, e / 90) + .05 * (1 - t))
        medio[a] = (t - .5) * e / 100
        y, k, dura = y + e, k + 1, not dura
    f = np.hanning(9)
    return clase, np.convolve(np.pad(vuelo, 4, 'edge'), f / f.sum(), 'valid'), medio, num


def altura_de_capa(x, y, z):
    """Las capas no van a regla: ondulan y buzan un poco hacia el mar y hacia Sirenes."""
    return y + .008 * x - .010 * z + .34 * ruido(x, z, 17.0, 401) + .13 * ruido(x, z, 5.0, 402) + .05 * ruido(x, z, 1.7, 403)


def lenteja(x, z, num):
    """Las costras no son continuas: cuánto hay de cada una en cada sitio (0…1)."""
    return sm(-.42, .22, ruido(x + 31.7 * num, z - 17.3 * num, 4.6, 411) + .45 * ruido(x - 11.3 * num, z + 23.1 * num, 1.7, 419))


def _bloques(u, v, tam, semilla):
    """Diaclasas: (distancia a la grieta más próxima, azar del bloque) de un mosaico de bloques de `tam` metros."""
    u, v = u / tam, v / tam
    i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    d1, d2, q = np.full(u.shape, 9.0), np.full(u.shape, 9.0), np.zeros(u.shape)
    for a in (-1, 0, 1):
        for c in (-1, 0, 1):
            n = ((i + a) * 374761393 + (j + c) * 668265263 + semilla * 1274126177) & 0xffffffff
            n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
            n = n ^ (n >> 16)
            e = np.hypot(i + a + .5 + .8 * ((n & 255) / 255 - .5) - u, j + c + .5 + .8 * (((n >> 8) & 255) / 255 - .5) - v)
            m = e < d1
            d2 = np.where(m, d1, np.minimum(d2, e))
            d1, q = np.where(m, e, d1), np.where(m, ((n >> 16) & 255) / 255, q)
    return (d2 - d1) * tam * .5, q


def _vuelo(x, y, z, C, tosco=False):
    """Cuánto sale (+) o entra (−) la pared en cada punto respecto al relieve. C: campos de la rejilla en (x, z)."""
    W, cot, dm, g, lejos = C[2], C[3], C[4], C[5], C[6]
    hondo = np.where(y < C[8] + .12, C[7], 1.7) if len(C) > 7 else 1.7
    yc = altura_de_capa(x, y, z)
    k = np.clip(((yc + 6) * 100).astype(int), 0, 3599)
    clase, vuelo, medio, num = (t[k] for t in estratos())
    recto = medio * cot * .8                                # cada capa cae a plomo: la cuesta se reparte en escalones
    a = lenteja(x, z, num)
    if tosco:
        d = recto + np.maximum(vuelo, -.05) * np.where(clase > 0, a, 1) + .50 * ruido(x, z, 6.5, 417) + .28 * ruido(x + .2 * y, z, 2.9, 418)
        return np.clip(d, -np.minimum(.9, hondo), dm) * sm(.12, .90, W)
    gr, q = _bloques(x + 13.1 * num + .25 * ruido(x, z, .9, 412), z - 7.7 * num + .25 * ruido(x, z, .9, 413), np.where(clase > 0, 1.55, 1.05), 414)
    roto = np.where(clase > 0, np.where(q > .86, -.45, .24 * (q - .5)), .16 * (q - .5))      # bloques salidos, metidos y, en la costra, caídos
    d = recto + vuelo * np.where(clase > 0, a, .75 + .5 * (1 - a)) + roto * np.minimum(1, lejos * 1.2)
    d = d - np.where(clase > 0, .30, .13) * np.exp(-(gr / .085) ** 2) * lejos
    d = d - g * np.where(clase > 0, .55, .95)
    d = d + .50 * ruido(x, z, 6.5, 417) + .28 * ruido(x + .2 * y, z, 2.9, 418)              # entrantes y espolones de arriba abajo
    d = d + lejos * (.11 * ruido(x + 2.3 * y, z - 1.9 * y, .95, 415) + .07 * ruido(x - 2.9 * y, z + 2.6 * y, .42, 416))
    return np.clip(d, -np.minimum(1.7, hondo), dm) * sm(.12, .90, W)


# ------------------------------------------------------------------------------------------------ superficie
def _limpia(F):
    """Quita del volumen lo que una malla no sabe cerrar: láminas más finas que una casilla y bloques que solo se tocan por una arista."""
    for e in (0, 1, 2):
        q = np.moveaxis(F, e, 0)
        G_ = q.copy()
        k = .07 if e == 2 else .12
        G_[1:-1] = k * q[:-2] + (1 - 2 * k) * q[1:-1] + k * q[2:]
        F = np.moveaxis(G_, 0, e)
    F = np.ascontiguousarray(F)
    for _ in range(3):
        for e, f in ((0, 1), (0, 2), (1, 2)):
            q = np.moveaxis(F, (e, f), (0, 1))
            a, b_, c, d = q[:-1, :-1], q[1:, :-1], q[:-1, 1:], q[1:, 1:]
            for (u, v), (w, x), iw, ix in (((a, d), (b_, c), (1, 0), (0, 1)), ((b_, c), (a, d), (0, 0), (1, 1))):
                m = (u > 0) & (v > 0) & (w <= 0) & (x <= 0)
                if m.any():
                    i, j, k = np.nonzero(m)
                    g = w[i, j, k] >= x[i, j, k]
                    q[np.where(g, i + iw[0], i + ix[0]), np.where(g, j + iw[1], j + ix[1]), k] = .02
    return F


def _red(R, h=(.2, .12, .2), tosco=False, trozo=48, orla=5):
    """Superficie del volumen y < H(punto corrido hacia dentro), con un vértice por casilla cortada. Devuelve vértices y triángulos."""
    hx, hy, hz = h
    nx, nz = int((R.H.shape[1] - 1) * G / hx), int((R.H.shape[0] - 1) * G / hz)
    y0 = math.floor((R.H.min() - 1) / hy) * hy
    NY = int((R.H.max() + 2.5 - y0) / hy) + 2
    vale = R.W > .004
    n_ = int(1.95 / G) + 1                                  # lo más alto y lo más bajo que puede traer el corrimiento a cada sitio
    alto, bajo = R.H, R.H
    for e in (0, 1):
        q = [(0, 0), (0, 0)]
        q[e] = (n_, n_)
        A, B = np.pad(alto, q, 'edge'), np.pad(bajo, q, 'edge')
        corte = (lambda M, i: M[i:i + R.H.shape[0]]) if e == 0 else (lambda M, i: M[:, i:i + R.H.shape[1]])
        alto, bajo = corte(A, 0).copy(), corte(B, 0).copy()
        for i in range(1, 2 * n_ + 1):
            np.maximum(alto, corte(A, i), out=alto)
            np.minimum(bajo, corte(B, i), out=bajo)
    V, K, Q = [], [], []
    for bi in range(0, nx, trozo):
        for bk in range(0, nz, trozo):
            I, L = np.arange(bi - 1 - orla, min(nx, bi + trozo) + 1 + orla), np.arange(bk - 1 - orla, min(nz, bk + trozo) + 1 + orla)
            a0, a1 = int(max(0, (I[0] * hx) / G - 8)), int((I[-1] * hx) / G + 9)
            c0, c1 = int(max(0, (L[0] * hz) / G - 8)), int((L[-1] * hz) / G + 9)
            if not vale[c0:c1, a0:a1].any():
                continue
            sub = R.H[c0:c1, a0:a1]
            j0, j1 = max(0, int((sub[vale[c0:c1, a0:a1]].min() - .8 - y0) / hy) - 2), min(NY, int((sub.max() + .2 - y0) / hy) + 3)
            X, Z = np.meshgrid(R.x0 + I * hx, R.z0 + L * hz, indexing='ij')
            C = bil(R.campos, X, Z, R)
            H0 = bil(R.H, X, Z, R)
            ys = y0 + np.arange(j0, j1) * hy
            F = np.broadcast_to((H0[:, :, None] - ys), (len(I), len(L), len(ys))).copy()
            # solo se calcula donde el corrimiento puede cambiar algo
            m = (C[2] > .01)[:, :, None] & (ys < bil(alto, X, Z, R)[:, :, None] + .1) & (ys > bil(bajo, X, Z, R)[:, :, None] - .1)
            ii, kk, jj = np.nonzero(m)
            if len(ii):
                for s in range(0, len(ii), 400000):
                    a, b_, c = ii[s:s + 400000], kk[s:s + 400000], jj[s:s + 400000]
                    x, z, y = X[a, b_], Z[a, b_], ys[c]
                    q = C[:, a, b_]
                    d = _vuelo(x, y, z, q, tosco)
                    F[a, b_, c] = bil(R.H, x + q[0] * d, z + q[1] * d, R) - y
            F = _limpia(F)[orla:-orla, orla:-orla]
            I, L = I[orla:-orla], L[orla:-orla]
            S = F > 0
            act = sum(S[a:S.shape[0] - 1 + a, b_:S.shape[1] - 1 + b_, c:S.shape[2] - 1 + c].astype(np.int8) for a in (0, 1) for b_ in (0, 1) for c in (0, 1))
            i, k, j = np.nonzero((act > 0) & (act < 8))
            if not len(i):
                continue
            E = np.stack([F[i + a, k + b_, j + c] for a in (0, 1) for b_ in (0, 1) for c in (0, 1)], 1)
            off = np.array([(a, c, b_) for a in (0, 1) for b_ in (0, 1) for c in (0, 1)], float)       # (x, y, z)
            suma, cu = np.zeros((len(i), 3)), np.zeros(len(i))
            for p, q in ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)):
                fa, fb = E[:, p], E[:, q]
                c = (fa > 0) != (fb > 0)
                t = np.where(c, fa / np.where(c, fa - fb, 1), 0)[:, None]
                suma += np.where(c[:, None], off[p] + (off[q] - off[p]) * t, 0)
                cu += c
            suma /= cu[:, None]
            pid = ((I[i] + 1) * (nz + 4) + L[k] + 1) * (NY + 4) + j + j0
            V.append(np.stack([R.x0 + (I[i] + suma[:, 0]) * hx, y0 + (j + j0 + suma[:, 1]) * hy, R.z0 + (L[k] + suma[:, 2]) * hz], 1))
            K.append(pid)
            gid = lambda a, b_, c: ((I[a] + 1) * (nz + 4) + L[b_] + 1) * (NY + 4) + c + j0          # noqa: E731
            n0, n1, n2 = S.shape
            core = S[1:n0 - 1, 1:n1 - 1, 1:n2 - 1]                                                          # nodos propios de este trozo
            for eje in (0, 1, 2):
                sig = S[2:n0, 1:n1 - 1, 1:n2 - 1] if eje == 0 else S[1:n0 - 1, 2:n1, 1:n2 - 1] if eje == 1 else S[1:n0 - 1, 1:n1 - 1, 2:n2]
                a, b_, c = np.nonzero(core != sig)
                if not len(a):
                    continue
                s = core[a, b_, c]
                a, b_, c = a + 1, b_ + 1, c + 1
                if eje == 0:
                    q = [gid(a, b_ - 1, c - 1), gid(a, b_ - 1, c), gid(a, b_, c), gid(a, b_, c - 1)]        # arista en x
                elif eje == 1:
                    q = [gid(a - 1, b_, c - 1), gid(a, b_, c - 1), gid(a, b_, c), gid(a - 1, b_, c)]        # arista en z
                else:
                    q = [gid(a - 1, b_ - 1, c), gid(a - 1, b_, c), gid(a, b_, c), gid(a, b_ - 1, c)]        # arista en y
                q = np.stack(q, 1)
                q[~s] = q[~s][:, ::-1]
                Q.append(q)
    K, V = np.concatenate(K), np.concatenate(V)
    K, u = np.unique(K, return_index=True)
    V = V[u]
    Q = np.concatenate(Q)
    q = np.searchsorted(K, Q)
    ok = (K[np.minimum(q, len(K) - 1)] == Q).all(1)
    q = q[ok]
    # lo que queda tapado por el suelo suelto, fuera
    alto = V[:, 1] - bil(R.Y, V[:, 0], V[:, 2], R)
    w = bil(R.W, V[:, 0], V[:, 2], R)
    hunde = np.where(bil(R.da, V[:, 0], V[:, 2], R) < 4, -.38, -.16)        # cerca se hunde más en la arena: la hoja, al ser más basta, puede quedar por debajo de la cota
    q = q[((alto - hunde)[q].max(1) > 0) & (w[q].max(1) > .01)]
    a, b_, c, d = V[q[:, 0]], V[q[:, 1]], V[q[:, 2]], V[q[:, 3]]
    corta = (((a - c) ** 2).sum(1) <= ((b_ - d) ** 2).sum(1))[:, None]
    T = np.concatenate([np.where(corta, q[:, [0, 1, 2]], q[:, [0, 1, 3]]), np.where(corta, q[:, [0, 2, 3]], q[:, [1, 2, 3]])])
    return _compacta(V, T)


def _compacta(V, T):
    u, r = np.unique(T, return_inverse=True)
    return V[u], r.reshape(-1, 3)


def _sin_islas(V, T, minimo=60):
    """Quita las esquirlas sueltas de menos de `minimo` triángulos."""
    et = np.arange(len(V))
    while True:
        m = et[T].min(1)
        n = et.copy()
        for c in range(3):
            np.minimum.at(n, T[:, c], m)
        n = n[n]
        if (n == et).all():
            break
        et = n
    c = np.bincount(et[T[:, 0]], minlength=len(V))
    return _compacta(V, T[c[et[T[:, 0]]] >= minimo])


def _a_distancia(V, T, R):
    """Desde cuán cerca se ve cada trozo de roca estando en lo que se pisa: función (puntos) → metros (99: no se ve nunca). Por dados de 80 cm."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    c, t = _red(R, (.5, .4, .5), True)
    s = R.Y[::4, ::4]
    nz, nx = s.shape
    i = np.arange(nz * nx).reshape(nz, nx)
    a, b_, d, e = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    suelo = np.stack([R.X[::4, ::4].ravel(), s.ravel() - .25, R.Z[::4, ::4].ravel()], 1)
    arbol = BVHTree.FromPolygons(np.concatenate([c, suelo]).tolist(), np.concatenate([t, np.stack([a, e, d], 1) + len(c), np.stack([a, d, b_], 1) + len(c)]).tolist())
    ojos = R.pisa.copy()
    m = np.zeros_like(ojos)
    m[::10, ::10] = True
    ojos &= m
    O = np.stack([R.X[ojos], R.S[ojos] + 1.65, R.Z[ojos]], 1)
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    k = np.floor(V[T].mean(1) / .8).astype(int) + 400
    k = k[:, 0] * 1000000 + k[:, 1] * 1000 + k[:, 2]
    u, r = np.unique(k, return_inverse=True)
    r = r.ravel()
    cen, nor, cu = np.zeros((len(u), 3)), np.zeros((len(u), 3)), np.bincount(r)
    np.add.at(cen, r, V[T].mean(1))
    np.add.at(nor, r, n)
    cen /= cu[:, None]
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    val = np.full(len(u), 99.0)
    for j in range(len(u)):
        d = O - cen[j]
        L = np.linalg.norm(d, axis=1)
        o = np.argsort(L)
        o = o[(L[o] < 60) & ((d[o] @ nor[j]) > -.15 * L[o])]
        p = Vector((cen[j] + nor[j] * .45 + np.array([0, .1, 0])).tolist())
        for q in np.concatenate([o[:14], o[14:60:3], o[60::9]])[:60]:
            v = Vector(O[q].tolist()) - p
            if arbol.ray_cast(p, v.normalized(), v.length)[0] is None:
                val[j] = L[q]
                break

    def mira(W):
        w = np.floor(W / .8).astype(int) + 400
        out = np.full(len(W), 99.0)
        for dx, dy, dz in ((0, 0, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            q = (w[:, 0] + dx) * 1000000 + (w[:, 1] + dy) * 1000 + w[:, 2] + dz
            f = np.minimum(np.searchsorted(u, q), len(u) - 1)
            out = np.where(u[f] == q, np.minimum(out, val[f]), out)
        return out
    return mira


def _aligera(V, T, cuantos, toca=None):
    """Simplifica con el modificador de Blender hasta `cuantos` triángulos en total. toca: qué vértices se pueden quitar."""
    import bpy
    me = bpy.data.meshes.new('cl_roca')
    me.from_pydata(V.tolist(), [], T.tolist())
    ob = bpy.data.objects.new('cl_roca', me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('d', 'DECIMATE')
    md.ratio = min(1.0, cuantos / len(T))
    md.use_collapse_triangulate = True
    if toca is not None:
        ob.vertex_groups.new(name='p').add(np.nonzero(toca)[0].tolist(), 1.0, 'REPLACE')
        md.vertex_group, md.vertex_group_factor = 'p', 1e-4
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m2 = ev.to_mesh()
    m2.calc_loop_triangles()
    v = np.empty(len(m2.vertices) * 3)
    m2.vertices.foreach_get('co', v)
    t = np.empty(len(m2.loop_triangles) * 3, int)
    m2.loop_triangles.foreach_get('vertices', t)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return v.reshape(-1, 3), t.reshape(-1, 3)


def _sin_dobles(T):
    """Fuera los triángulos sin área y las parejas que usan los mismos tres vértices: la malla de Blender no los admite."""
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    _, r, n = np.unique(np.sort(T, 1), axis=0, return_inverse=True, return_counts=True)
    return T[n[r.ravel()] == 1]


def _sin_pliegues(V, T, tope=-.15, vueltas=90):
    """Alisa solo donde la malla se dobla sobre sí misma (picos y esquirlas negras): esos vértices se van a la media de sus vecinos hasta que deja de haber pliegue."""
    V = V.copy()
    E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    cara = np.tile(np.arange(len(T)), 3)
    o = np.lexsort((E[:, 1], E[:, 0]))
    E, cara = E[o], cara[o]
    k = np.nonzero((E[1:] == E[:-1]).all(1))[0]
    a, c, ar = cara[k], cara[k + 1], E[k]
    e = np.unique(E, axis=0)
    gr = np.bincount(e.ravel(), minlength=len(V))[:, None]
    borde = np.zeros(len(V), bool)
    cu = np.unique(E, axis=0, return_counts=True)[1]
    borde[e[cu == 1].ravel()] = True                        # el contorno abierto no se mueve
    for v in range(vueltas):
        n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        u = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        m = (u[a] * u[c]).sum(1) < tope
        if not m.any():
            break
        mal = np.zeros(len(V), bool)
        mal[T[a[m]].ravel()] = mal[T[c[m]].ravel()] = True
        if v > 15:                                              # lo que se resiste, con sus vecinos
            mal[e[mal[e].any(1)].ravel()] = True
        mal &= ~borde
        s = np.zeros_like(V)
        np.add.at(s, e[:, 0], V[e[:, 1]])
        np.add.at(s, e[:, 1], V[e[:, 0]])
        V[mal] += (s / np.maximum(gr, 1) - V)[mal] * .55
    return V


def _corta(V, T, f, clave=None):
    """Corta los triángulos por la línea f = 0 (f: valor por esquina, (n, 3)). clave: los que no la comparten no comparten vértice. Devuelve V, T y de qué triángulo sale cada uno."""
    f = np.where(np.abs(f) < 1e-3, 1e-3, f)
    arr = f > 0
    m = (arr.sum(1) % 3) != 0
    if not m.any():
        return V, T, np.arange(len(T))
    i = np.nonzero(m)[0]
    t, g, q = T[i], f[i], arr[i]
    solo = np.where(q.sum(1) == 1, q.argmax(1), (~q).argmax(1))
    r = np.arange(len(t))
    a, b_, c = t[r, solo], t[r, (solo + 1) % 3], t[r, (solo + 2) % 3]
    fa, fb, fc = g[r, solo], g[r, (solo + 1) % 3], g[r, (solo + 2) % 3]
    par = np.concatenate([np.stack([a, b_], 1), np.stack([a, c], 1)])
    tt = np.concatenate([fa / (fa - fb), fa / (fa - fc)])
    gira = par[:, 0] > par[:, 1]
    par[gira], tt[gira] = par[gira][:, ::-1], 1 - tt[gira]
    k = np.zeros(2 * len(t), int) if clave is None else np.tile(clave[i], 2)
    _, pri, inv = np.unique(np.column_stack([par, k]), axis=0, return_index=True, return_inverse=True)
    w = np.clip(tt[pri], .04, .96)[:, None]
    inv = inv.ravel() + len(V)
    V = np.concatenate([V, V[par[pri, 0]] * (1 - w) + V[par[pri, 1]] * w])
    ab, ac = inv[:len(t)], inv[len(t):]
    return V, np.concatenate([T[~m], np.stack([a, ab, ac], 1), np.stack([ab, b_, c], 1), np.stack([ab, c, ac], 1)]), np.concatenate([np.nonzero(~m)[0], i, i, i])


def _afina(V, T, arista):
    """Parte por la mitad las aristas que pide `arista(a, b)` (índices de sus extremos), en los dos triángulos que la comparten."""
    E = np.sort(np.stack([T, np.roll(T, -1, 1)], 2).reshape(-1, 2), 1)
    u, inv = np.unique(E, axis=0, return_inverse=True)
    si = arista(u[:, 0], u[:, 1])
    nuevo = np.where(si, len(V) + np.cumsum(si) - 1, -1)
    M = nuevo[inv.ravel()].reshape(-1, 3)                     # punto medio de las aristas 01, 12 y 20
    V = np.concatenate([V, (V[u[si, 0]] + V[u[si, 1]]) / 2])
    n = (M >= 0).sum(1)
    out = [T[n == 0]]
    for k in (1, 2, 3):
        t, m = T[n == k], M[n == k]
        if not len(t):
            continue
        r = np.arange(len(t))
        g = (m >= 0).argmax(1) if k == 1 else ((m < 0).argmax(1) + 1) % 3 if k == 2 else np.zeros(len(t), int)
        a, b_, c = t[r, g], t[r, (g + 1) % 3], t[r, (g + 2) % 3]
        x, y, z = m[r, g], m[r, (g + 1) % 3], m[r, (g + 2) % 3]
        if k == 1:
            out += [np.stack([a, x, c], 1), np.stack([x, b_, c], 1)]
        elif k == 2:                                          # partidas ab y bc
            out += [np.stack([x, b_, y], 1), np.stack([a, x, y], 1), np.stack([a, y, c], 1)]
        else:
            out += [np.stack([a, x, z], 1), np.stack([x, b_, y], 1), np.stack([z, y, c], 1), np.stack([x, y, z], 1)]
    return V, np.concatenate(out)


def _sobre_el_agua(R):
    """Función (x, y, z) → metros por encima de donde acaba la franja de algas (negativo: dentro). Ondula con ruido y muere en punta donde se acaba el mar."""
    if not hasattr(R, 'mar'):
        R.mar = gauss(((P.fondo(R.X, R.Z) < .12) | (R.Y < .12)).astype(float), .45)

    def f(x, y, z):
        lim = .58 + .34 * ruido(x, z, 1.3, 421) + .17 * ruido(x, z, .5, 422) + .06 * ruido(x + y, z - y, .22, 423)
        return y - (lim + (-.9 - lim) * (1 - sm(.06, .42, bil(R.mar, x, z, R))))
    return f


def _costra(x, y, z):
    """> 0 donde la cara es costra. Cada costra es una lenteja: se afila hasta acabar en punta. Devuelve también el número de capa."""
    k = np.clip(((altura_de_capa(x, y, z) + 6) * 100).astype(int), 0, 3599)
    clase, _, medio, num = (t[k] for t in estratos())
    return np.where(clase > 0, lenteja(x, z, num) - .16 - .42 * (medio / _medias()[num]) ** 2, -1.0), num


@lru_cache(None)
def _medias():
    """Media altura de cada capa."""
    num = estratos()[3]
    return np.maximum(np.bincount(num, minlength=400) / 200, .02)


def _parte_por_capas(V, T, cuales):
    """Corta los triángulos marcados por el límite entre costra y capa blanda: la raya entre los dos materiales sale recta y no en dientes."""
    clase = estratos()[0]
    lim = np.nonzero(np.diff(clase))[0] / 100 - 6 + .01
    for _ in range(6):
        y = altura_de_capa(V[:, 0], V[:, 1], V[:, 2])
        e = y[T]
        lo, hi = e.min(1), e.max(1)
        k = np.searchsorted(lim, lo + .025)
        L = np.where(k < len(lim), lim[np.minimum(k, len(lim) - 1)], 1e9)
        m = cuales & (L < hi - .025)
        if not m.any():
            break
        t, l, e = T[m], L[m], e[m]
        arr = e > l[:, None]
        solo = np.where(arr.sum(1) == 1, arr.argmax(1), (~arr).argmax(1))                # el vértice que se queda solo a un lado
        r = np.arange(len(t))
        a, b_, c = t[r, solo], t[r, (solo + 1) % 3], t[r, (solo + 2) % 3]
        ea, eb, ec = y[a], y[b_], y[c]
        par = np.concatenate([np.sort(np.stack([a, b_], 1), 1), np.sort(np.stack([a, c], 1), 1)])
        tt = np.concatenate([np.where(a < b_, (l - ea) / (eb - ea), (l - eb) / (ea - eb)), np.where(a < c, (l - ea) / (ec - ea), (l - ec) / (ea - ec))])
        cl = np.column_stack([par, np.round(np.concatenate([l, l]) * 100).astype(int)])
        _, pri, inv = np.unique(cl, axis=0, return_index=True, return_inverse=True)
        inv = inv.ravel() + len(V)
        q = np.clip(tt[pri], .02, .98)[:, None]
        V = np.concatenate([V, V[par[pri, 0]] * (1 - q) + V[par[pri, 1]] * q])
        ab, ac = inv[:len(t)], inv[len(t):]
        T = np.concatenate([T[~m], np.stack([a, ab, ac], 1), np.stack([ab, b_, c], 1), np.stack([ab, c, ac], 1)])
        cuales = np.concatenate([cuales[~m], np.ones(3 * len(t), bool)])
    return V, T


def _en_capa(q, num):
    """Altura de cada esquina respecto al medio de la capa `num` de su triángulo."""
    n = estratos()[3]
    medio = (np.searchsorted(n, num, 'left') + np.searchsorted(n, num, 'right')) / 200 - 6
    return altura_de_capa(q[..., 0], q[..., 1], q[..., 2]) - medio[:, None]


def _huella(*extra):
    h = hashlib.sha1()
    for f in (__file__, P.__file__):
        h.update(open(os.path.abspath(f).replace('.pyc', '.py'), 'rb').read())
    for f in ('mp_calas_trazado.npz', 'mp_calas_trazado.json', 'mp_calas_relieve.npz'):
        h.update(open(os.path.join(P._DER, f), 'rb').read())
    h.update(repr(extra).encode())
    return h.hexdigest()[:12]


def guardado(nombre, construye, *extra):
    d = os.path.join(os.path.expanduser('~'), '.cache', 'battledebarrio', 'costa')
    ruta = os.path.join(d, f'mp_calas_{nombre}_{_huella(*extra)}.npz')
    if os.path.exists(ruta):
        with np.load(ruta) as z:
            return {k: z[k] for k in z.files}
    v = construye()
    os.makedirs(d, exist_ok=True)
    tmp = f'{ruta}.{os.getpid()}.tmp.npz'
    np.savez(tmp, **v)
    os.replace(tmp, ruta)
    for f in os.listdir(d):
        p = os.path.join(d, f)
        if f.startswith(f'mp_calas_{nombre}_') and p != ruta and os.path.getmtime(p) < os.path.getmtime(ruta) - 3600:
            os.remove(p)
    return v


def _fuera_de_cajas(V):
    """Nada de roca dentro de una escalera, una senda o un bancal: lo que se mete se recorta contra un plano, por detrás de la albardilla donde hay muro."""
    V = np.array(V, float)
    for e, muro, _ in cajas_talladas():
        hueco = .27 if muro else .02
        x, y, z = V.T
        d, h = _linde(e, x, z)
        i = np.nonzero((d < hueco) & (d > -1.5) & (y > h - .6) & (y < h + 9))[0]
        for _ in range(3):
            if not len(i):
                break
            d0 = _linde(e, V[i, 0], V[i, 2])[0]
            gx = _linde(e, V[i, 0] + .01, V[i, 2])[0] - _linde(e, V[i, 0] - .01, V[i, 2])[0]
            gz = _linde(e, V[i, 0], V[i, 2] + .01)[0] - _linde(e, V[i, 0], V[i, 2] - .01)[0]
            q = np.maximum(np.hypot(gx, gz), 1e-6)
            k = np.maximum(hueco - d0, 0)
            V[i, 0] += gx / q * k
            V[i, 2] += gz / q * k
    return V


def pared(R=None, triangulos=(61000, 15000, 3000), choque=9000, nombre='roca', h=(.2, .12, .2)):
    """La roca de un relieve: dict V, T (visible, mirando hacia fuera) y CV, CT (colisión, más basta y sin recovecos). Se guarda: la segunda vez es inmediato.
    triangulos: reparto entre lo que se ve a menos de 11 m de donde se pisa, lo que se ve de más lejos y lo que no se ve."""
    propio = R is None
    R = R or relieve()

    def hace():
        V, T = _sin_islas(*_red(R, h))
        lejos = _a_distancia(V, T, R) if R.pisa.any() else lambda W: np.full(len(W), 30.0)
        clase = lambda W: np.digitize(lejos(W), (11, 62))                       # noqa: E731
        for c in (2, 1, 0):                                                     # primero lo que no se ve
            k = clase(V)
            n = (k[T].max(1) == c).sum()
            if n > triangulos[c]:
                V, T = _aligera(V, T, len(T) - n + triangulos[c], k == c)
        V, T = _sin_islas(_sin_pliegues(V, T), _sin_dobles(T), 14)
        cerca = lejos(V) < 16
        agua = _sobre_el_agua(R)
        for _ in range(2):                                                      # la franja de algas, con malla fina: sigue la cota del agua y no el triángulo
            f = agua(*V.T)
            V, T = _afina(V, T, lambda a, b_: (np.minimum(f[a], f[b_]) < .12) & (np.maximum(f[a], f[b_]) > -.12) & (np.linalg.norm(V[a] - V[b_], axis=1) > .22) & (cerca[a] | cerca[b_]))
            cerca = lejos(V) < 16
        V, T, _ = _corta(V, T, agua(*V.T)[T])
        cerca = lejos(V) < 16
        V, T = _parte_por_capas(V, T, cerca[T].any(1))
        C = V[T].mean(1)                                                        # las puntas de las costras
        _, num = _costra(*C.T)
        k = estratos()[0][np.clip(((altura_de_capa(*C.T) + 6) * 100).astype(int), 0, 3599)] > 0
        q = V[T]
        g = lenteja(q[..., 0], q[..., 2], np.repeat(num[:, None], 3, 1)) - .16 - .42 * np.minimum(1, np.abs(_en_capa(q, num) / _medias()[num][:, None])) ** 2
        V, T, _ = _corta(V, T, np.where((k & (lejos(C) < 16))[:, None], g, 1.0), num)
        V, T = _compacta(V, _sin_dobles(T))
        if propio:
            V = _fuera_de_cajas(V)
        out = dict(V=V.astype('f4'), T=T.astype('i4'))
        if choque:
            c, t = _sin_islas(*_red(R, (.4, .3, .4), True), 20)
            da = bil(R.da, c[:, 0], c[:, 2], R)
            dentro = (da < 4.5) | (a_poligono(P.LIMITE, c[:, 0], c[:, 2]) < 2.5) if propio else da < 4.5        # choca todo lo que queda dentro del límite, se llegue andando o trepando
            c, t = _compacta(c, t[dentro[t].any(1)])
            c, t = _aligera(c, t, choque) if len(t) > choque else (c, t)
            out.update(CV=(_fuera_de_cajas(c) if propio else c).astype('f4'), CT=t.astype('i4'))
        return out
    return guardado(nombre, hace, triangulos, choque, h, None if propio else hashlib.sha1(R.H.tobytes() + R.W.tobytes()).hexdigest())


def relieve_de(x0, z0, H, W, Y=None, juego=None):
    """Para usar `pared` fuera de la zona de juego: H cota en una rejilla de 25 cm desde (x0, z0), W cuánto hay de roca (0…1) y Y el suelo suelto que la tapa (None: el mismo relieve)."""
    X, Z = np.meshgrid(x0 + np.arange(H.shape[1]) * G, z0 + np.arange(H.shape[0]) * G)
    gz, gx = np.gradient(gauss(H, 1.1), G)
    q = np.hypot(gx, gz)
    U, V_ = gx / np.maximum(q, .05), gz / np.maximum(q, .05)
    a, b_ = .5 + .5 * ruido(X, Z, 3.4, 341), np.abs(ruido(X + .7 * ruido(X, Z, 1.5, 343), Z, 2.3, 342))
    R = SimpleNamespace(x0=x0, z0=z0, X=X, Z=Z, W=W, H=H - .5 * (1 - sm(0, .55, W)), da=np.full(H.shape, 60.0) if juego is None else juego, S=H, pisa=np.zeros(H.shape, bool))
    mete = 2.1 * sm(.25, .95, W)
    Y = H if Y is None else Y
    R.Y = np.where(W > .02, bil(Y, X - U * mete, Z - V_ * mete, R) - .10 * W, Y)
    R.campos = np.stack([U, V_, W, np.minimum(1 / np.maximum(gauss(q, .8), .3), 1.1), np.full(H.shape, 1.2), gauss(.75 * np.exp(-(b_ / .16) ** 2) * sm(.35, .75, a), .3), np.clip(1.15 - R.da / 45, .45, 1)])
    return R


# ------------------------------------------------------------------------------------------------ vestido
def normales_partidas(V, T, grados=52):
    """Normal por esquina: promedia solo las caras que forman menos de `grados` con la propia (los cantos se quedan vivos)."""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    u = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    v = T.ravel()
    o = np.argsort(v, kind='stable')
    cara = np.repeat(np.arange(len(T)), 3)[o]
    ini = np.searchsorted(v[o], np.arange(len(V) + 1))
    gr = np.diff(ini)
    N = np.zeros((len(v), 3))
    for s in range(int(gr.max())):                          # cara número s alrededor de cada vértice
        h = gr[v] > s
        f = cara[ini[v[h]] + s]
        mia = np.repeat(np.arange(len(T)), 3)[h]
        N[h] += n[f] * ((u[f] * u[mia]).sum(1) > math.cos(math.radians(grados)))[:, None]
    return (N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)).reshape(-1, 3, 3), u


def viste(V, T, R):
    """[(material, puntos, triángulos, uv, color RGBA, normales)…] de la roca, con U a lo largo de la pared y V = −altura."""
    V = V.astype(float)
    N, u = normales_partidas(V, T)
    C = V[T].mean(1)
    k = np.clip(((altura_de_capa(C[:, 0], C[:, 1], C[:, 2]) + 6) * 100).astype(int), 0, 3599)
    costra = _costra(*C.T)[0] > 0
    nc = estratos()[3][k]
    costra &= ~((bil(R.banco, C[:, 0], C[:, 2], R) < .9) & (np.abs(C[:, 1] - bil(R.hb, C[:, 0], C[:, 2], R)) < .5)) if hasattr(R, 'invade') else True      # en lo llano de la repisa y del paso, una sola roca: a ras de suelo la costra se cortaba en rectas
    orilla = _sobre_el_agua(R)(*C.T) < 0
    mat = np.where(orilla, 2, np.where(costra, 1, 0))
    # despliegue: el rumbo general de la pared por octavos; si la cara mira a otro lado, el suyo
    cp = bil(R.campos[:2], C[:, 0], C[:, 2], R)
    az = np.arctan2(-cp[1], -cp[0])
    propio = np.arctan2(u[:, 2], u[:, 0])
    dif = np.abs((propio - az + math.pi) % (2 * math.pi) - math.pi)
    plano = np.where(np.abs(u[:, 1]) > .74, 8, np.round(np.where((dif > 1.0) | (np.hypot(*cp) < .5), propio, az) / (math.pi / 4)).astype(int) % 8)
    out = []
    Y = bil(R.Y, V[:, 0], V[:, 2], R)
    for m, nombre in enumerate(('mp_conglomerado', 'mp_costra', 'mp_roca_orilla')):
        q = np.nonzero(mat == m)[0]
        if not len(q):
            continue
        t, nn, pl = T[q], N[q].reshape(-1, 3), np.repeat(plano[q], 3)
        clave = np.column_stack([t.ravel(), pl, np.round(nn * 40).astype(int)])
        _, pri, inv = np.unique(clave, axis=0, return_index=True, return_inverse=True)
        v = t.ravel()[pri]
        p, n, a = V[v], nn[pri], pl[pri]
        c, s = np.cos(a * math.pi / 4), np.sin(a * math.pi / 4)
        uv = np.where((a == 8)[:, None], np.stack([p[:, 0], p[:, 2]], 1), np.stack([-s * p[:, 0] + c * p[:, 2], -p[:, 1]], 1))
        x, y, z = p.T
        gran = ruido(x, z + y, 7.0, 431)
        fino = ruido(x + y, z - y, 1.4, 432)
        g = bil(R.campos[5], x, z, R)
        if m < 2:
            az = np.random.default_rng(77).random((400, 2))[estratos()[3][np.repeat(k[q], 3)[pri]] % 400]          # cada capa, su tono
        if m == 0:
            t_, c_ = .80 + .18 * az[:, 0] + .07 * gran + .05 * fino, az[:, 1:2]
            col = t_[:, None] * (np.array([1.0, .86, .78]) * c_ + np.array([.93, .97, .98]) * (1 - c_))
        elif m == 1:
            t_ = np.clip(.62 + .22 * az[:, 0] + .16 * gran + .10 * fino, .42, 1)[:, None]                          # unas claras, otras manchadas de la tierra de encima
            c_ = np.clip(.5 + .5 * az[:, 1:2] + .35 * ruido(x, z + 2 * y, 2.2, 434)[:, None], 0, 1)
            col = t_ * (np.array([1.0, .96, .90]) * (1 - c_) + np.array([1.0, .80, .62]) * c_)
            nv = np.repeat(nc[q], 3)[pri]                                                                          # en las puntas se tiñe de la roca de al lado: se pierde, no se corta
            f = lenteja(x, z, nv) - .16 - .42 * np.minimum(1, np.abs(_en_capa(p[:, None, :], nv)[:, 0]) / _medias()[nv]) ** 2
            f = sm(0, .26, f + .10 * ruido(x, z + 2 * y, .6, 435))[:, None]
            col = col * f + np.array([.66, .46, .31]) * (.9 + .1 * fino[:, None]) * (1 - f)
        else:
            col = np.stack([.95 + .05 * fino] * 3, 1)
        if m < 2:
            col *= (1 - .28 * np.clip(g, 0, 1))[:, None]                                   # el chorreo del agua
            hum = np.clip(1 - (y - .9) / .9, 0, 1) * (bil(R.Y, x, z, R) < .7)
            col *= 1 - hum[:, None] * np.array([.42, .44, .46])
        enc = y - Y[v]
        pol = sm(.55, .9, n[:, 1]) * (.16 + .42 * sm(-.1, .5, ruido(x, z, 1.3, 433) + .3 * fino))                 # polvo y tierra en las repisas
        pol = np.maximum(pol, (1 - sm(.02, .62, enc + .30 * fino + .16 * ruido(x, z, .7, 436))) * .85 * (bil(R.banco, x, z, R) > .1))                     # la falda, enterrada en arena o tierra
        if hasattr(R, 'invade'):                                                        # la arena que se mete en la repisa empieza en polvo
            pol = np.maximum(pol, sm(.02, .30, bil(R.invade, x, z, R) + .10 * ruido(x, z, .6, 437)) * .85 * (np.abs(y - bil(R.hb, x, z, R)) < .4))
        al = 1 - np.clip(pol, 0, .85) if m < 2 else np.ones(len(x))
        out.append((nombre, p, inv.reshape(-1, 3), uv, np.column_stack([np.clip(col, 0, 1), al]), n))
    return out
