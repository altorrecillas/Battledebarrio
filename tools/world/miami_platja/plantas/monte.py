#!/usr/bin/env python3
"""Plantas de barranco y de cuneta de la plaza: cañaveral, esparto, hierba, pasto seco, lentisco y mata seca; y raíces de ladera, tronco caído y
corro de piedras, que van con la misma corteza que los pinos.

    python3 tools/world/miami_platja/plantas/monte.py atlas             pinta las tiras de caña y de brizna y rehace el atlas de hojas
    python3 tools/world/miami_platja/plantas/monte.py modelos [ids…]    GLB y manifiesto

Usan el atlas y las herramientas de las demás plantas de costa (tools/blender/env/costa_pinos.py y costa_plantas.py): no añaden ninguna textura.
Las hojas de caña y las briznas son tiras de malla con su forma, sin recorte por alfa: aguantan de cerca y a lo lejos no parpadean.
Todo es de creación propia.
"""
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(AQUI, '..', '..', '..', 'blender', 'env')))
import costa_pinos as P  # noqa: E402
import costa_plantas as Q  # noqa: E402

# el hueco libre del atlas: 1024 × 128 px abajo a la izquierda. Cuatro tiras de 32 px: a lo largo, U
TIRAS = {
    'cana_tallo': (0, 1920, 1024, 32, 1.6), 'cana_hoja': (0, 1952, 512, 32, .55), 'cana_hoja_seca': (512, 1952, 512, 32, .55),
    'brizna': (0, 1984, 512, 32, .5), 'brizna_seca': (512, 1984, 512, 32, .5), 'cana_tallo_seco': (0, 2016, 1024, 32, 1.6),
}
P.CELDA.update(TIRAS)
u_ = P.unit


# ------------------------------------------------------------------------------------------------------------------- las tiras
def _tallo(seco, h=32, w=1024, m=1.6):
    """Caña de lado: ocho entrenudos con su anillo, la vaina clara encima de cada nudo y vetas a lo largo."""
    rng = np.random.default_rng(9 + seco)
    X, Y = P._malla_px(h, w)
    x, y = X / w, Y / h
    veta = P.ruido(h, w, 26, 70 + seco, (.10, 1.6), 3)
    man = P.ruido(h, w, 150, 72 + seco, (1, .3), 3)
    c = P.mezcla((.165, .195, .070), (.285, .290, .115), P.suave(-1.2, 1.2, man)) if not seco else P.mezcla((.30, .225, .125), (.46, .37, .225), P.suave(-1.2, 1.2, man))
    c = c * (1 + .10 * veta)[..., None]
    alt = .0002 * veta
    n = 8
    corte = (np.arange(n) + .5 + rng.uniform(-.16, .16, n)) / n
    for k, q in enumerate(corte):
        d = (x - q) * m
        vaina = np.exp(-np.clip(d, 0, None) / .055) * (d > 0)                     # restos de la vaina, por encima del nudo
        c = P.mezcla(c, (.47, .40, .24) if not seco else (.55, .46, .30), vaina * (.62 + .1 * veta))
        anillo = np.exp(-(d / .0042) ** 2)
        c = P.mezcla(c, (.085, .062, .034), anillo * .85)
        c = P.mezcla(c, (.16, .13, .06), np.exp(-(np.clip(-d, 0, None) / .02) ** 2) * (d <= 0) * .45)
        alt = alt + .0016 * np.exp(-(d / .006) ** 2)
    moho = P.suave(.9, 1.7, P.ruido(h, w, 34, 75 + seco, octavas=3))
    c = P.mezcla(c, (.115, .10, .075), moho * .55)
    N, oc = P.relieve(alt, m / w)
    N[..., 1] += .55 * (y - .5) * -2                                                # redondo a lo ancho
    return c, u_(N), oc, np.full((h, w), .55, np.float32)


def _lamina(seca, brizna=False, h=32, w=512):
    """Hoja larga de gramínea: nervio claro, venas paralelas, punta pasada y manchas de la edad."""
    X, Y = P._malla_px(h, w)
    s = 80 + 2 * seca + brizna
    x, y = X / w, Y / h
    vena = np.sin(y * math.pi * (13 if not brizna else 7)) * .5 + .7 * P.ruido(h, w, 14, s, (.06, 1.8), 2)
    man = P.ruido(h, w, 90, s + 10, (1, .25), 3)
    if brizna:
        verde = P.mezcla((.105, .135, .042), (.175, .195, .066), P.suave(-1.2, 1.2, man))
        base, punta = (.40, .345, .20), (.44, .355, .19)
    else:
        verde = P.mezcla((.082, .128, .050), (.140, .190, .075), P.suave(-1.2, 1.2, man))
        base, punta = (.255, .270, .120), (.43, .33, .165)
    paja = P.mezcla((.33, .245, .125), (.50, .40, .235), P.suave(-1.2, 1.2, man))
    c = paja if seca else verde
    if not seca:
        c = P.mezcla(c, base, P.suave(.16, .0, x) * .7)
        c = P.mezcla(c, punta, P.suave(.72, 1.0, x + .05 * man + .10 * np.abs(y - .5)) * .92)
        c = P.mezcla(c, punta, P.suave(1.0, 1.9, P.ruido(h, w, 30, s + 20, (.5, 1), 3)) * .5)
    c = c * (1 + .09 * vena)[..., None]
    nervio = np.exp(-((y - .5) / (.055 if not brizna else .09)) ** 2)
    c = P.mezcla(c, np.asarray((.30, .33, .17)) if not seca else np.asarray((.58, .49, .32)), nervio * .55)
    N = np.zeros((h, w, 3), np.float32)
    N[..., 2], N[..., 1] = 1, np.where(y < .5, .32, -.32) + .10 * np.cos(y * math.pi * 13)
    return c, u_(N), np.ones((h, w), np.float32), np.full((h, w), .50 if not seca else .75, np.float32)


def atlas():
    os.makedirs(os.path.join(P.OBRA, 'celdas'), exist_ok=True)
    claro = 1.24                                                                    # foliage.js apaga las hojas: igual que CLARO en costa_pinos.py
    for nom, (c, n, oc, r) in {'cana_tallo': _tallo(0), 'cana_tallo_seco': _tallo(1), 'cana_hoja': _lamina(0), 'cana_hoja_seca': _lamina(1), 'brizna': _lamina(0, True), 'brizna_seca': _lamina(1, True)}.items():
        h, w = c.shape[:2]
        a = np.ones((h, w, 1), np.float32)
        np.savez_compressed(os.path.join(P.OBRA, 'celdas', nom + '.npz'), color=np.concatenate([np.clip(c * claro, 0, .92), a], -1).astype(np.float16),
                            normal=np.concatenate([n * .5 + .5, a], -1).astype(np.float16), aux=np.stack([oc, r, 0 * r, 0 * r + 1], -1).astype(np.float16))
    P.atlas_hojas()


# ------------------------------------------------------------------------------------------------------------------- geometría
def cinta(celda, C, L, W, ancho, atrib, normal, punta=.0, pie=.55, frunce=1.0, lados=1):
    """Tiras de hoja. C (n, k, 3): nervio de cada hoja; L (n, 3): hacia dónde va su ancho; W (n,): ancho mayor. La última pareja se cierra en punta.
    atrib(P) → (viento, fase y oclusión)."""
    n, k = C.shape[:2]
    t = np.linspace(0, 1, k)
    perf = np.interp(t, (0, .22, .55, .85, 1), (pie, 1, .86, .45, punta)) * frunce
    X = np.zeros((n, k, 2, 3))
    for j, s in enumerate((-.5, .5)):
        X[:, :, j] = C + (L[:, None] * (W[:, None] * perf[None])[..., None]) * s
    x, y, w, h, _ = P.CELDA[celda]
    m = 3
    T = np.zeros((n, k, 2, 2))
    T[..., 0] = (x + m + t[None, :, None] * (w - 2 * m)) / P.LADO
    T[..., 1] = (y + m + np.array((0, 1.0))[None, None] * (h - 2 * m)) / P.LADO
    if punta == 0:                                                                  # punta en un solo vértice
        T[:, -1, :, 1] = (y + h / 2) / P.LADO
    N = normal(X)
    A, V = atrib(X, t)
    q = np.arange(n * k * 2).reshape(n, k, 2)
    I = [np.stack([q[:, :-1, 0], q[:, :-1, 1], q[:, 1:, 0]], -1).reshape(-1, 3)]
    r = np.stack([q[:, :-1, 1], q[:, 1:, 1], q[:, 1:, 0]], -1)
    I.append((r[:, :-1] if punta == 0 else r).reshape(-1, 3))
    return P.parte(X, N, T, A, V, np.concatenate(I))


def tallos(celda, C, R, atrib, caras=3, tramo=(0.0, 1.0)):
    """Cañas: tubo de `caras` lados por cada eje C (n, k, 3) con radios R (n, k). La tira del atlas da la media vuelta que se ve; a lo largo va y vuelve."""
    n, k = C.shape[:2]
    t = u_(np.gradient(C, axis=1))
    a = u_(np.cross(t, (.31, .1, .93)))
    c = np.cross(t, a)
    an = np.arange(caras + 1) * 2 * np.pi / caras
    D = np.cos(an)[None, None, :, None] * a[:, :, None] + np.sin(an)[None, None, :, None] * c[:, :, None]
    X = C[:, :, None] + D * R[:, :, None, None]
    x, y, w, h, m = P.CELDA[celda]
    largo = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(C, axis=1), axis=2), 1)], 1) / m
    s = largo + (np.arange(n) * .37 % 1)[:, None]
    s = np.abs((s % 2) - 1)                                                          # ida y vuelta: la tira no repite
    T = np.zeros(X.shape[:3] + (2,))
    T[..., 0] = (x + 4 + s[:, :, None] * (w - 8)) / P.LADO
    T[..., 1] = (y + 4 + (np.arange(caras + 1) % 2)[None, None] * (h - 8)) / P.LADO
    A, V = atrib(X, None)
    q = np.arange(n * k * (caras + 1)).reshape(n, k, caras + 1)
    e, f, g, i = q[:, :-1, :-1], q[:, :-1, 1:], q[:, 1:, 1:], q[:, 1:, :-1]
    return P._gira_caras(P.parte(X, D, T, A, V, np.concatenate([np.stack([e, f, g], -1).reshape(-1, 3), np.stack([e, g, i], -1).reshape(-1, 3)])))


def _codo(C):
    """parte los ejes donde la tira va y vuelve, para que ningún tramo cruce el doblez: los nudos del eje caen cada 0,8 m."""
    return C


FOLLAJE = dict(atlas='mp_costa', wrap=.34, trans=[1.10, 1.08, .46], transK=.9, rough=.95, normalScale=.6, albedo=1.0, tone=.45, cob=[0.0, 0.0])


def canaveral(pid):
    """Mata de caña común: tallos de 2,4 a 3,6 m algo vencidos, hojas largas en dos filas que cuelgan, cañas secas y rotas y hojarasca en el pie."""
    var = {'mp_cana_01': 0, 'mp_cana_02': 1, 'mp_cana_03': 2}[pid]
    rng = np.random.default_rng(700 + var)
    n, ax, az, h0, h1 = ((40, 1.25, .62, 2.6, 3.7), (34, 1.05, .70, 2.3, 3.4), (16, .75, .55, 1.3, 2.5))[var]
    a, r = rng.uniform(0, 2 * np.pi, n), np.sqrt((np.arange(n) + .5) / n)
    B = np.stack([np.cos(a) * r * ax, np.full(n, -.12), np.sin(a) * r * az], 1)
    H = rng.uniform(h0, h1, n) * (1.06 - .30 * r ** 2)
    seca = rng.random(n) < (.24, .32, .45)[var]
    rota = seca & (rng.random(n) < .45)
    H[rota] *= rng.uniform(.35, .7, rota.sum())
    fuera = u_(np.stack([B[:, 0] / ax, 0 * r, B[:, 2] / az], 1) + rng.normal(0, .35, (n, 3)) * (1, 0, 1))
    vence = rng.uniform(.03, .13, n) + .13 * r + .22 * (rng.random(n) < .08)
    k = 6
    t = np.linspace(0, 1, k)
    ladeo = u_(rng.normal(size=(n, 3)) * (1, 0, 1))
    C = B[:, None] + (H[:, None] * t)[..., None] * (0, 1.0, 0) + ((H * vence)[:, None] * t ** 1.9)[..., None] * fuera[:, None] + (.03 * np.sin(t * 5 + a[:, None]))[..., None] * ladeo[:, None]
    R = np.linspace(1, .42, k)[None] * rng.uniform(.0105, .0150, n)[:, None]
    fase = rng.random(n)
    Hm = H.max()

    def ocl(X):                                                                      # a oscuras por dentro y por abajo; el sol y las farolas entran por fuera
        d = np.sqrt((X[..., 0] / (ax * 1.15)) ** 2 + (X[..., 2] / (az * 1.3)) ** 2)
        return np.clip(.20 + .62 * np.clip(X[..., 1] / Hm, 0, 1) ** 1.1 + .34 * np.clip(d - .25, 0, 1), .18, 1)

    def at(ids, hoja):
        def fn(X, t_):
            W, V = np.zeros(X.shape), np.zeros(X.shape[:-1] + (2,))
            y = np.clip(X[..., 1] / Hm, 0, 1)
            W[..., 0], W[..., 1] = .55 * y ** 2, .75 * y ** 1.6
            if hoja:
                W[..., 2] = .8 * t_[None, :, None] * (.4 + .6 * y)
            V[..., 0] = fase[ids].reshape((-1,) + (1,) * (X.ndim - 2))
            V[..., 1] = ocl(X)
            return W, V
        return fn

    def hojas(ids, por, esc, tramos, seg):
        """por: hojas por caña; nacen alternas a los dos lados, en un plano propio de cada caña."""
        out = {}
        for que in ('verde', 'seca'):
            I, S = [], []
            for i in ids:
                m = int(round(por * (1 if not seca[i] else .55) * min(1, H[i] / 2.4)))
                if rota[i]:
                    m = min(m, 2)
                for j in range(m):
                    s = .20 + .78 * (j + rng.uniform(.1, .9)) / max(m, 1)
                    marchita = seca[i] or s < .40 or rng.random() < .10
                    if marchita == (que == 'seca'):
                        I.append(i), S.append((s, j))
            if not I:
                continue
            I, s, j = np.array(I), np.array([q[0] for q in S]), np.array([q[1] for q in S])
            f = s * (k - 1)
            b = np.minimum(f.astype(int), k - 2)
            p = C[I, b] + (C[I, b + 1] - C[I, b]) * (f - b)[:, None]
            m = len(I)
            g = fase[I] * 6.283 + np.pi * (j % 2) + rng.normal(0, .42, m)
            d = np.stack([np.cos(g), 0 * g, np.sin(g)], 1)
            caida = que == 'seca'
            L = rng.uniform(.42, .66, m) * esc ** .5 * (1.12 - .45 * np.abs(s - .6)) * (.85 if caida else 1)
            sube = rng.uniform(.35, .95, m) if not caida else rng.uniform(-.5, .35, m)
            cae = rng.uniform(.75, 1.35, m) if not caida else rng.uniform(.55, 1.0, m)
            q = np.linspace(0, 1, seg + 1)
            N_ = p[:, None] + (L[:, None] * (q - .14 * cae[:, None] * q ** 2.4))[..., None] * d[:, None] + (L[:, None] * (sube[:, None] * q - cae[:, None] * q ** 2.1))[..., None] * (0, 1.0, 0)
            lad = u_(np.cross(d, (0, 1.0, 0)) + rng.normal(0, .30, (m, 3)))
            anc = rng.uniform(.034, .056, m) * esc * (.7 if caida else 1)
            nor = lambda X, d=d: u_(np.broadcast_to((d * .25)[:, None, None] + (0, .75, 0), X.shape) + u_(X * (1, 0, 1) / (ax, 1, az)) * .55)  # noqa: E731
            out[que] = cinta('cana_hoja' if que == 'verde' else 'cana_hoja_seca', N_, lad, anc, None, at(I, True), nor)
        return [v for v in out.values()]
    todos = np.arange(n)
    l0 = [tallos('cana_tallo_seco' if e else 'cana_tallo', C[seca == e], R[seca == e], at(todos[seca == e], False)) for e in (False, True)] + hojas(todos, (16, 15, 11)[var], 1.0, None, 4)
    pie = np.stack([rng.normal(0, .5, 26) * ax, np.full(26, .012), rng.normal(0, .55, 26) * az], 1)          # hojas caídas en el pie
    g = rng.uniform(0, 6.283, 26)
    q = np.linspace(-.5, .5, 3)
    N_ = pie[:, None] + (.5 * q[None])[..., None] * np.stack([np.cos(g), 0 * g, np.sin(g)], 1)[:, None] + (.05 * (1 - (2 * q) ** 2))[None, :, None] * np.array((0, 1.0, 0))
    l0.append(cinta('cana_hoja_seca', N_, np.stack([-np.sin(g), 0 * g, np.cos(g)], 1), np.full(26, .036), None,
                    lambda X, t_: (np.zeros(X.shape), np.stack([np.full(X.shape[:-1], .5), np.full(X.shape[:-1], .5)], -1)), lambda X: np.broadcast_to((0, 1.0, 0), X.shape)))
    sel = todos[np.argsort(-H)][::2]
    Rl = R * 1.45
    ki = [0, 2, 5]
    l1 = [tallos('cana_tallo_seco' if e else 'cana_tallo', C[s_][:, ki], Rl[s_][:, ki], at(s_, False), caras=2) for e in (False, True) for s_ in [sel[seca[sel] == e]] if len(s_)] + hojas(sel, (9, 8, 6)[var], 1.75, None, 2)
    e = P.escribe(pid, [dict(hojas=P.junta(l0)), dict(hojas=P.junta(l1))], None, dict(surface='grass', wind=1, lod_dist=20, foliage='mp_costa'), FOLLAJE)
    e['notes'] = 'Mata de caña común, sin colisión: el choque lo pone el mapa. Para un cañaveral, tres o cuatro solapadas, con giro y escala al azar.'
    return e


def macolla(pid):
    """Gramíneas en mata: esparto (hojas de junco que caen en fuente), hierba verde de césped sin segar y pasto seco de cuneta con espigas."""
    c = dict(mp_esparto=dict(s=1, n=150, r=.13, L=(.55, .95), w=.0085, seca=.35, abre=(.10, 1.05), cae=(.35, .95), n1=46, k1=2.6, seg=4, lod=20),
             mp_hierba_01=dict(s=2, n=290, r=.42, L=(.06, .17), w=.0070, seca=.06, abre=(.05, .75), cae=(.1, .6), n1=34, k1=3.7, seg=2, lod=11),
             mp_hierba_02=dict(s=3, n=250, r=.40, L=(.05, .13), w=.0070, seca=.38, abre=(.05, .95), cae=(.1, .6), n1=34, k1=3.6, seg=2, lod=11),
             mp_pasto_seco=dict(s=4, n=105, r=.24, L=(.22, .54), w=.0070, seca=.86, abre=(.05, .46), cae=(.1, .42), n1=30, k1=2.6, seg=3, lod=16))[pid]
    rng = np.random.default_rng(800 + c['s'])
    n = c['n']
    a, r = np.arange(n) * 2.399963 + rng.normal(0, .3, n), c['r'] * np.sqrt((np.arange(n) + .5) / n) * rng.uniform(.6, 1.1, n)
    if pid.startswith('mp_hierba'):                                                    # a corros: el césped de verdad no crece parejo
        m = rng.uniform(-.31, .31, (13, 2))
        q = m[rng.integers(0, 13, n)] + rng.normal(0, .06, (n, 2))
        B = np.stack([q[:, 0], np.full(n, -.01), q[:, 1]], 1)
        a = rng.uniform(0, 6.283, n)
    else:
        B = np.stack([np.cos(a) * r, np.full(n, -.03), np.sin(a) * r], 1)
    L = rng.uniform(*c['L'], n)
    ab = rng.uniform(*c['abre'], n) * (.45 + .75 * (r / c['r'] if not pid.startswith('mp_hierba') else rng.random(n)))
    d = np.stack([np.cos(a), 0 * a, np.sin(a)], 1)
    seca, fase = rng.random(n) < c['seca'], rng.random(n)
    cae = rng.uniform(*c['cae'], n)
    alto = c['L'][1]

    def at(ids):
        def fn(X, t_):
            W, V = np.zeros(X.shape), np.zeros(X.shape[:-1] + (2,))
            W[..., 1], W[..., 2] = .55 * t_[None, :, None] ** 1.5 * min(1, alto / .5), .5 * t_[None, :, None]
            V[..., 0], V[..., 1] = fase[ids][:, None, None], np.clip(.34 + .75 * X[..., 1] / (alto * .55), .3, 1)
            return W, V
        return fn

    def pon(ids, esc, seg):
        out = []
        for e in (False, True):
            i = ids[seca[ids] == e]
            if not len(i):
                continue
            q = np.linspace(0, 1, seg + 1)
            C = B[i][:, None] + (L[i][:, None] * (np.sin(ab[i])[:, None] * q + .55 * cae[i][:, None] * q ** 2))[..., None] * d[i][:, None] + (L[i][:, None] * (np.cos(ab[i])[:, None] * q - .55 * cae[i][:, None] * q ** 2.2))[..., None] * (0, 1.0, 0)
            C[..., 1] = np.maximum(C[..., 1], .004)
            C[:, 0, 1] = B[i][:, 1]
            lad = u_(np.cross(d[i], (0, 1.0, 0)) + rng.normal(0, .35, (len(i), 3)))
            nor = lambda X, i=i: u_(np.broadcast_to((d[i] * .35)[:, None, None] + (0, 1.0, 0), X.shape) + 0.0)  # noqa: E731
            out.append(cinta('brizna_seca' if e else 'brizna', C, lad, np.full(len(i), c['w'] * esc) * rng.uniform(.75, 1.25, len(i)), None, at(i), nor, pie=.9))
        return out
    todos = np.arange(n)
    l0, l1 = pon(todos, 1.0, c['seg']), pon(todos[::max(1, n // c['n1'])], c['k1'], max(1, c['seg'] - 1))
    if pid in ('mp_pasto_seco', 'mp_esparto'):                                        # espigas: caña fina y penacho
        m = 14 if pid == 'mp_pasto_seco' else 9
        g, h = rng.uniform(0, 6.283, m), rng.uniform(.75, 1.15, m) * (.80 if pid == 'mp_pasto_seco' else 1.15)
        e = np.stack([np.cos(g), 0 * g, np.sin(g)], 1)
        b0 = e * (c['r'] * rng.uniform(.1, .9, m))[:, None]
        q = np.linspace(0, 1, 4)
        C = b0[:, None] + (h[:, None] * q)[..., None] * (0, 1.0, 0) + ((h * rng.uniform(.10, .34, m))[:, None] * q ** 2)[..., None] * e[:, None]
        lad = u_(np.cross(e, (0, 1.0, 0)))
        W0 = lambda X, t_: (np.stack([0 * X[..., 0], .7 * np.clip(X[..., 1] / h.max(), 0, 1) ** 1.5, 0 * X[..., 0]], -1), np.stack([np.broadcast_to((g / 6.283)[:, None, None], X.shape[:-1]), np.full(X.shape[:-1], .85)], -1))  # noqa: E731
        nor = lambda X: u_(np.broadcast_to((0, 1.0, 0), X.shape) + e[:, None, None] * .6)  # noqa: E731
        l0.append(cinta('brizna_seca', C, lad, np.full(m, .0042), None, W0, nor, pie=1, punta=.6))
        pun, t_ = C[:, -1], u_(C[:, -1] - C[:, -2])
        # penacho suelto: espiguillas de dos o tres centímetros colgadas a los lados de la caña, no una hoja gorda en la punta
        k = 7 if pid == 'mp_pasto_seco' else 9
        largo = .15 if pid == 'mp_pasto_seco' else .22
        for j in range(k):
            f_ = 1 - j / k
            pie_ = pun - t_ * (largo * j / k)
            a_ = g + j * 2.4 + rng.uniform(-.5, .5, m)
            sal = np.stack([np.cos(a_), 0 * a_, np.sin(a_)], 1)
            L_ = rng.uniform(.026, .042, m) * (1.25 - .4 * f_)
            q_ = np.linspace(0, 1, 3)
            sep = rng.uniform(.006, .020, m) * (1.3 - f_)
            E_ = pie_[:, None] + sal[:, None] * (sep[:, None] * (.4 + q_))[..., None] + t_[:, None] * (L_[:, None] * q_)[..., None] * .8 + np.array((0, -1.0, 0)) * (L_[:, None] * q_ ** 2)[..., None] * .35
            l0.append(cinta('brizna_seca', E_, u_(np.cross(t_, sal) + rng.normal(0, .4, (m, 3))), rng.uniform(.0070, .0105, m), None, W0, nor, pie=.25))
    e = P.escribe(pid, [dict(hojas=P.junta(l0)), dict(hojas=P.junta(l1))], None, dict(surface='grass', wind=1, lod_dist=c['lod'], foliage='mp_costa'), dict(FOLLAJE, tone=.6))
    e['notes'] = dict(mp_esparto='Mata de esparto de 0,7 m con espigas.', mp_hierba_01='Corro de hierba verde de 0,9 m, de 7 a 19 cm de alto: para romper el césped liso.',
                      mp_hierba_02='Corro de hierba baja medio seca, para césped pisado.', mp_pasto_seco='Pasto seco de cuneta con espigas, 0,6 a 0,9 m.')[pid] + ' Sin colisión.'
    return e


def lentisco(pid):
    return Q.mata_domo(pid, 21, .80, 1.15, 2, ['mata_1'], [1.0], .30, 330, flores=0, r=.013, lod=20, por=90, n1=.30,
                       follaje=dict(wrap=.36, trans=[1.08, 1.12, .42], transK=.8, rough=.95, normalScale=.5, albedo=.82, tone=.8), notas='Lentisco: mata redonda y espesa de 1,2 m. Sin colisión.')


def mata_seca(pid):
    """Zarza muerta: ramitas grises enredadas con hierba seca dentro."""
    rng = np.random.default_rng(33)
    n = 30
    a, u = np.arange(n) * 2.399963, (np.arange(n) + .5) / n
    B = np.stack([np.cos(a) * .34 * np.sqrt(u), np.full(n, -.06), np.sin(a) * .34 * np.sqrt(u)], 1)
    rad = np.stack([np.cos(a), 0 * a, np.sin(a)], 1)
    Y = u_(rad * (.2 + 1.2 * u)[:, None] + (0, 1.0, 0) + rng.normal(0, .22, (n, 3)))
    Z = u_(rad + rng.normal(0, .7, (n, 3)))
    al = rng.uniform(.48, .82, n) * (1.1 - .35 * u)
    f = rng.random(n)

    def at(i):
        def fn(p, t):
            W, V = np.zeros(p.shape), np.zeros(p.shape[:2] + (2,))
            W[..., 1] = .25 * t
            V[..., 0], V[..., 1] = f[i][:, None], np.clip(.45 + p[..., 1] * .9, .4, 1)
            return W, V
        return fn
    nor = lambda p, z, t: u_(u_(p + (0, .1, 0)) * .8 + (0, .3, 0) + .25 * z[:, None])  # noqa: E731
    pon = lambda i, e: P.tarjetas('seca', B[i], Y[i], Z[i], al[i] * e, nu=1, nv=2, cae=.12, comba=0.0, atrib=at(i), normales=nor)  # noqa: E731
    fo = dict(atlas='mp_costa', wrap=.3, trans=[1, 1, 1], transK=.2, rough=1.0, normalScale=.6, albedo=1.0, tone=.4, cob=P.cob_media(['seca']))
    e = P.escribe(pid, [dict(hojas=pon(np.arange(n), 1.0)), dict(hojas=pon(np.arange(0, n, 3), 1.5))], None, dict(surface='grass', wind=1, lod_dist=16, foliage='mp_costa'), fo)
    e['notes'] = 'Mata seca enredada, 0,7 m. Sin colisión.'
    return e


# ------------------------------------------------------------------------------------------------------------------- lo que hay por el suelo
def _quieto(o0=.55, k=2.2):
    return lambda p, r_: (0 * p, np.stack([0 * r_ + .5, np.clip(o0 + (p[:, 1] + r_) * k, .35, 1.0)], 1))


def raices(pid):
    """Raíces descarnadas de un pino de ladera: salen del tronco, corren por encima de la tierra, se bifurcan y se vuelven a enterrar. En el plano
    de la pieza el suelo es y = 0; en el mapa se inclina con la cuesta."""
    rng = np.random.default_rng(91)
    L0, L1 = [], []
    for k in range(8):
        a, largo, r0 = k * .785 + rng.uniform(-.25, .25), rng.uniform(1.3, 2.9), rng.uniform(.055, .115)
        n = 15
        t = np.linspace(0, 1, n)
        g = a + np.cumsum(rng.normal(0, .10, n)) * .9
        P_ = np.cumsum(np.stack([np.cos(g), 0 * g, np.sin(g)], 1) * largo / n, 0) + np.array((math.cos(a), 0, math.sin(a))) * .14
        r = r0 * (1 - .80 * t ** 1.1)
        P_[:, 1] = .30 * np.exp(-t * largo / .22) + .030 * np.sin(t * rng.uniform(9, 15) + k) * (1 - t) - r * (.25 + .9 * t ** 2.2)
        q = P.tubo(P_, r, 'pino' if r0 > .08 else 'ramita_pino', 8, _quieto(), vueltas_u=1, relieve_=.35 if r0 > .08 else 0, v0=k * .137)
        L0.append(q)
        if k % 2 == 0:
            L1.append(P.tubo(P_[::3], r[::3] * 1.05, 'pino', 5, _quieto(), vueltas_u=1, v0=k * .137))
        for j in range(rng.integers(1, 3)):                                           # rama de la raíz
            i = int(rng.integers(3, 9))
            b, l_ = g[i] + rng.choice((-1, 1)) * rng.uniform(.4, .8), rng.uniform(.5, 1.1)
            m = 8
            u = np.linspace(0, 1, m)
            h = b + np.cumsum(rng.normal(0, .12, m))
            R_ = P_[i] + np.cumsum(np.stack([np.cos(h), 0 * h, np.sin(h)], 1) * l_ / m, 0) * (u > 0)[:, None]
            r2 = r[i] * .62 * (1 - .75 * u)
            R_[:, 1] = P_[i, 1] * (1 - u) - r2 * (.2 + 1.0 * u ** 2)
            L0.append(P.tubo(R_, r2, 'ramita_pino', 6, _quieto(), vueltas_u=1, v0=j * .3))
    for q in L0 + L1:                                                                 # lo enterrado no se guarda
        q['I'] = q['I'][(q['P'][:, 1][q['I']] > -.03).any(1)]
    e = P.escribe(pid, [dict(corteza=P.junta(L0)), dict(corteza=P.junta(L1))], None, dict(surface='wood', lod_dist=22), None)
    e['notes'] = 'Raíces de pino al aire para laderas: mismo sitio que el tronco, inclinada con la cuesta. Sin colisión.'
    return e


def tronco(pid):
    """Pino caído de 5,6 m a lo largo de X, sin copa: corteza, muñones de rama y las dos testas de madera. El eje, a y = 0."""
    rng = np.random.default_rng(57)
    n = 15
    t = np.linspace(-1, 1, n)
    C = np.stack([t * 2.8, .05 * np.sin(t * 2.1) + .03 * np.sin(t * 5), .06 * np.sin(t * 2.6 + 1)], 1)
    r = .32 - .045 * (t + 1) + .05 * np.exp(-((t + 1) / .16) ** 2)
    luz = lambda p, r_: (0 * p, np.stack([0 * r_ + .5, 0 * r_ + .80], 1))              # noqa: E731
    forma = lambda an, i: 1 + .05 * np.sin(an * 2 + i * .3) + .03 * np.sin(an * 5 + i)   # noqa: E731
    l0 = [P.tubo(C, r, 'pino', 16, luz, vueltas_u=2, relieve_=.8, forma=forma)]
    l1 = [P.tubo(C[::3], r[::3], 'pino', 8, luz, vueltas_u=2)]
    for k, (i, g, l_, r1) in enumerate(((4, .7, .42, .06), (6, 2.6, .30, .05), (8, 1.4, .85, .055), (9, -.35, .36, .045), (11, 2.2, .62, .04), (12, .9, .28, .035))):
        d = u_(np.array((.45, math.sin(g), math.cos(g))))
        b = C[i] + d * r[i] * .7
        l0.append(P.tubo(np.stack([b, b + d * l_ * .55 + (0, .02, 0), b + d * (l_ + .1)]), np.array((r1, r1 * .8, r1 * .55)), 'ramita_pino', 7, luz, vueltas_u=1, tapa=True, v0=k * .2))
    hojas = []
    for s in (0, -1):                                                                 # testas: la tira de caña seca enrollada hace de anillos
        c, e = C[s], u_(C[s] - C[1 if s == 0 else -2])
        a = u_(np.cross(e, (0, 1.0, 0)))
        o = np.cross(e, a)
        m = 14
        an = np.arange(m + 1) * 2 * np.pi / m
        x, y, w, h, _ = P.CELDA['cana_tallo_seco']
        X, T = [], []
        for q, v in ((0.0, .02), (.55, .5), (1.02, .98)):
            X.append(c + (np.cos(an)[:, None] * a + np.sin(an)[:, None] * o) * r[s] * q + e * .012 * (1 - q))
            T.append(np.stack([(x + 30 + 80 * np.abs(np.linspace(-1, 1, m + 1))) / P.LADO, np.full(m + 1, (y + 4 + v * (h - 8)) / P.LADO)], 1))
        X, T = np.array(X), np.array(T)
        q = np.arange(3 * (m + 1)).reshape(3, m + 1)
        I = np.concatenate([np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:]], -1).reshape(-1, 3), np.stack([q[:-1, :-1], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 3)])
        hojas.append(P._gira_caras(P.parte(X, np.broadcast_to(e, X.shape), T, 0 * X, np.broadcast_to((.5, .62), X.shape[:2] + (2,)), I)))
    e = P.escribe(pid, [dict(corteza=P.junta(l0), hojas=P.junta(hojas)), dict(corteza=P.junta(l1), hojas=P.junta(hojas))], None, dict(surface='wood', wind=0, lod_dist=30, foliage='mp_costa'), dict(FOLLAJE, tone=0, transK=0))
    e['notes'] = 'Tronco de pino caído, 5,6 m por 0,6 a 0,7 de grueso, con el eje a cota 0. La colisión la pone el mapa.'
    return e


def _ico(n):
    t = (1 + 5 ** .5) / 2
    V = u_(np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float))
    F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
                  (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    for _ in range(n):
        V, F, c = V.tolist(), F.tolist(), {}

        def m(i, j):
            k = (min(i, j), max(i, j))
            if k not in c:
                c[k] = len(V)
                V.append(u_(np.array(V[i]) + V[j]).tolist())
            return c[k]
        F = np.array([q for a, b, d in F for x, y, z in ((m(a, b), m(b, d), m(d, a)),) for q in ((a, x, z), (x, b, y), (z, y, d), (x, y, z))])
        V = np.array(V)
    return V, F


def piedras(pid):
    """Corro de catorce cantos de 5 a 24 cm medio enterrados, para el cauce y el pie de la ladera."""
    rng = np.random.default_rng(12)
    x0, w, metros = P.COLUMNA['chopo']
    out = ([], [])
    for i in range(14):
        s = rng.uniform(.05, .24) * (1 if i > 3 else 1.1)
        g, d = rng.uniform(0, 6.283), .75 * math.sqrt((i + .5) / 14)
        c = np.array((math.cos(i * 2.4) * d, 0, math.sin(i * 2.4) * d))
        cortes = u_(rng.normal(size=(9, 3)))
        alto = rng.uniform(.62, 1.0, 9)
        esc = np.array((rng.uniform(.95, 1.4), rng.uniform(.55, .8), 1.0)) * s
        for nivel, n in ((0, 2 if s > .13 else 1), (1, 0)):
            if nivel and s < .10:
                continue
            V, F = _ico(n)
            k = V @ cortes.T
            r_ = np.minimum(1.0, np.where(k > .05, alto / np.maximum(k, .05), 9).min(1))
            X = V * r_[:, None]
            N = np.zeros(X.shape)
            f = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
            for j in range(3):
                np.add.at(N, F[:, j], f)
            N = u_(N * np.sign((N * V).sum(1))[:, None])
            X = X * esc
            cg, sg = math.cos(g), math.sin(g)
            R = np.array(((cg, 0, sg), (0, 1, 0), (-sg, 0, cg)))
            X, N = X @ R.T + c + (0, s * esc[1] / s * .28, 0), u_((N / esc * s) @ R.T)
            F = F[(X[:, 1][F] > -.02).any(1)]
            eje = np.abs(N[F].sum(1)).argmax(1)                                      # proyección por la cara que más mira: la piedra no se estira
            for j in range(3):
                q = F[eje == j]
                if not len(q):
                    continue
                v_, I = np.unique(q, return_inverse=True)
                p, o = X[v_], [k_ for k_ in range(3) if k_ != j]
                T = np.stack([(x0 + 4 + (np.abs((p[:, o[0]] / metros * 1.6 + i * .37) % 2 - 1)) * (w - 8)) / P.LADO, .03 + .5 * np.abs((p[:, o[1]] * 1.6 / .8 * w / P.LADO * 2 + i * .137) % 2 - 1)], 1)
                out[nivel].append(P._gira_caras(P.parte(p, N[v_], T, 0 * p, np.stack([np.full(len(p), .5), np.clip(.40 + p[:, 1] * 4, .35, .85)], 1), I.reshape(-1, 3))))
    e = P.escribe(pid, [dict(corteza=P.junta(out[0])), dict(corteza=P.junta(out[1]))], None, dict(surface='stone', lod_dist=14), None)
    e['notes'] = 'Corro de cantos sueltos de 1,5 m, sin colisión.'
    return e


MODELOS = {**{f'mp_cana_0{i}': canaveral for i in (1, 2, 3)}, 'mp_esparto': macolla, 'mp_hierba_01': macolla, 'mp_hierba_02': macolla, 'mp_pasto_seco': macolla, 'mp_lentisco': lentisco, 'mp_mata_seca': mata_seca,
           'mp_raices_ladera': raices, 'mp_tronco_caido': tronco, 'mp_piedras_01': piedras}

if __name__ == '__main__':
    orden, resto = P.args()
    if orden == 'atlas':
        atlas()
    elif orden == 'modelos':
        P.ficha([MODELOS[i](i) for i in (resto or MODELOS)])
    else:
        sys.exit(__doc__)
