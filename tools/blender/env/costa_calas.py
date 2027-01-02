#!/usr/bin/env python3
"""Naturaleza de las calas: pinos carrascos torcidos, matorral, palmito, pita, matas colgantes, cantos, posidonia y madera de deriva.

    python3 tools/blender/env/costa_calas.py hoja              pinta la hoja de texturas propia (mp_calas_objetos_*.webp, 1024²)
    python3 tools/blender/env/costa_calas.py modelos [ids…]    GLB y fichas (sin Blender)
    python3 tools/blender/env/costa_calas.py corteza           corteza de los pinos de las calas, más suave que la de la costa, y se la pone a los GLB que ya estén

Las cortezas son las del atlas de costa (costa_pinos.py). El follaje de los pinos, el palmito y el romero sale de la hoja de las calas (costa_calas_hojas.py); el lentisco y
las matas colgantes, de la de la costa. La madera de deriva, la pita, la posidonia, los cantos y las conchas llevan la hoja de objetos de aquí.
Árboles y matas tienen TRES niveles (LOD2 = unas pocas tarjetas grandes), así a lo lejos cuestan menos de 300 triángulos sin gastar otro atlas de impostores
(el juego carga una sola página de impostores por mapa: la de los pinos mp_pino_01/02).
Entorno: MP_SALIDA (carpeta de props), MP_OBRA (intermedios de costa_pinos.py).  Todo es de creación propia.
"""
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.abspath(os.path.join(AQUI, '..', '..', 'world', 'miami_platja', 'plantas')))
import costa_pinos as P  # noqa: E402
import costa_calas_hojas as H  # noqa: E402
import costa_plantas as Q  # noqa: E402
import costa_rocas as R  # noqa: E402
import monte as M  # noqa: E402

u_ = P.unit
HOJA = 'mp_calas_objetos'
LADO = 1024
CELDA = {'madera': (0, 0, 1024, 256), 'pita': (0, 256, 1024, 192), 'cinta': (0, 448, 1024, 64), 'maraña': (0, 512, 512, 512), 'canto': (512, 512, 512, 512)}


# ------------------------------------------------------------------------------------------------------------------- la hoja propia
def _madera(w, h):
    """Madera lavada por el mar: plateada, abierta en rajas a lo largo y con algún nudo."""
    X, Y = P._malla_px(h, w)
    fib = P.ruido(h, w, 26, 1, (6.0, .22), 3)
    fib2 = P.ruido(h, w, 8, 2, (9.0, .30), 2)
    man = P.ruido(h, w, 190, 3, (1.4, .6), 3)
    nud = np.zeros((h, w))
    for cx, cy, r in ((210, 70, 20), (690, 180, 26), (905, 60, 15)):
        d = np.hypot((X - cx) / 1.7, Y - cy) / r
        nud = np.maximum(nud, np.exp(-d ** 2 * .9))
        fib = fib + 1.6 * np.sin(d * 7) * np.exp(-d * .8)
    raja = P.suave(1.15, 1.9, P.ruido(h, w, 17, 5, (14.0, .20), 2))
    c = P.mezcla((.255, .215, .170), (.455, .415, .355), P.suave(-1.5, 1.3, man + .5 * fib))
    c = P.mezcla(c, (.30, .185, .105), P.suave(.7, 2.0, P.ruido(h, w, 120, 6, (2, .6), 2)) * .45)
    c = c * (1 + .11 * fib + .05 * fib2)[..., None]
    c = P.mezcla(c, (.070, .050, .036), np.clip(raja * .95 + nud * .6, 0, 1))
    alt = .0011 * fib + .0005 * fib2 - .0055 * raja + .002 * nud
    N, oc = P.relieve(alt, 1.7 / w)
    return c, N, oc * (1 - .6 * raja), np.full((h, w), .86)


def _pita(w, h):
    """Hoja de pita de la base (izquierda) a la púa: azulada y cerosa, con la huella de las hojas vecinas."""
    X, Y = P._malla_px(h, w)
    x, y = X / w, Y / h
    man = P.ruido(h, w, 160, 11, (2.5, .7), 3)
    c = P.mezcla((.165, .205, .122), (.270, .315, .205), P.suave(-1.4, 1.4, man))
    c = P.mezcla(c, (.345, .385, .245), P.suave(.20, .0, x))
    c = P.mezcla(c, (.300, .300, .130), P.suave(.55, 1.0, x + .06 * man) * .35)
    veta = P.ruido(h, w, 9, 12, (18, .4), 2)
    c = c * (1 + .02 * veta)[..., None]
    alt = .00007 * veta
    for k, (a, b) in enumerate(((.05, .36), (.16, .30), (.28, .22))):        # la hoja que tuvo encima le dejó marcado su borde con dientes
        for s in (-1, 1):
            e = .5 + s * b * np.clip(1 - ((x - a) / .62) ** 2, 0, 1) ** .5 * np.clip(x / .08, 0, 1)
            d = np.abs(y - e - .012 * np.maximum(0, np.sin(x * 105 + k)) ** 6 * s)
            m = np.exp(-(d / .010) ** 2) * (x > a) * (x < a + .58)
            c = P.mezcla(c, (.285, .330, .240), m * .6)
            alt = alt + .0006 * m
    borde = P.suave(.030, .008, np.minimum(y, 1 - y))
    c = P.mezcla(c, (.150, .075, .035), borde * .9)
    c = P.mezcla(c, (.060, .034, .022), P.suave(.955, .985, x))
    seco = P.suave(1.5, 2.3, P.ruido(h, w, 45, 15, (1.4, 1), 3))
    c = P.mezcla(c, (.33, .25, .145), seco * .8)
    N, oc = P.relieve(alt, 1.3 / w)
    return c, N, oc, .58 + .25 * seco


def _cinta(w, h):
    """Cuatro hojas de posidonia seca, de 16 px: de pardo casi negro a paja."""
    X, Y = P._malla_px(h, w)
    k = np.minimum(Y // (h / 4), 3)
    y = (Y / (h / 4)) % 1
    n = P.ruido(h, w, 70, 21, (1.5, .08), 3)
    tonos = np.array(((.085, .058, .038), (.160, .108, .062), (.270, .195, .115), (.400, .315, .195)))
    c = tonos[k.astype(int)] * (1 + .28 * n + .18 * np.cos(y * math.pi * 5))[..., None]
    N = np.zeros((h, w, 3))
    N[..., 2], N[..., 1] = 1, .35 * np.cos(y * math.pi)
    return c, u_(N), .55 + .45 * np.sin(y * math.pi), np.full((h, w), .72)


def _marana(w, h):
    """Hojas de posidonia enredadas, vistas desde arriba (0,7 m de lado); casa consigo misma."""
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(31)
    k = 2
    W = w * k
    col, alt = Image.new('RGB', (W, W), (70, 55, 41)), Image.new('L', (W, W), 0)
    dc, da = ImageDraw.Draw(col), ImageDraw.Draw(alt)
    n = 2600
    tonos = np.array(((.085, .058, .038), (.135, .090, .054), (.190, .130, .078), (.270, .195, .118), (.380, .300, .190), (.48, .40, .27)))
    for i in range(n):
        x, y, a, L, g = rng.uniform(0, W), rng.uniform(0, W), rng.normal(.4, .42), rng.uniform(.16, .55) * W, rng.normal(0, 1.5)
        t = np.linspace(0, 1, 9)
        an = a + g * t
        px = np.stack([x + np.cumsum(np.cos(an)) * L / 9, y + np.cumsum(np.sin(an)) * L / 9], 1)
        c = tonos[rng.choice(6, p=(.08, .22, .30, .24, .12, .04))] * rng.uniform(.75, 1.25) * (.72 + .36 * i / n)
        s = tuple(int(v) for v in (np.clip(c, 0, 1) ** (1 / 2.2) * 255))
        an_ = int(rng.uniform(5.5, 11))
        for ox in (-W, 0, W):
            for oy in (-W, 0, W):
                q = [(float(u + ox), float(v + oy)) for u, v in px]
                if max(u for u, _ in q) < 0 or min(u for u, _ in q) > W or max(v for _, v in q) < 0 or min(v for _, v in q) > W:
                    continue
                dc.line(q, fill=s, width=an_, joint='curve')
                da.line(q, fill=int(40 + 215 * i / n), width=an_, joint='curve')
    c = (np.asarray(col.resize((w, h), Image.LANCZOS), np.float32) / 255) ** 2.2
    H = np.asarray(alt.resize((w, h), Image.LANCZOS), np.float32) / 255
    N, oc = P.relieve(H * .009, .7 / w)
    return c, N, oc * (.60 + .40 * P.suave(.1, .8, H)), np.full((h, w), .80)


def _canto(w, h):
    """Cuatro piedras de playa: caliza gris, rosada, oscura moteada y crema con vetas."""
    n = w // 2
    C, N, O, G = np.zeros((h, w, 3)), np.zeros((h, w, 3)), np.ones((h, w)), np.zeros((h, w))
    for k, (a, b) in enumerate((((.290, .262, .222), (.40, .365, .315)), ((.345, .205, .145), (.46, .315, .235)), ((.140, .122, .105), (.235, .208, .178)), ((.47, .405, .315), (.60, .535, .435)))):
        j, i = divmod(k, 2)
        m = P.ruido(n, n, 90, 41 + k, octavas=4)
        f = P.ruido(n, n, 6, 45 + k, octavas=2)
        c = P.mezcla(a, b, P.suave(-1.4, 1.4, m)) * (1 + .07 * f)[..., None]
        v = np.exp(-(P.ruido(n, n, 130, 49 + k, (1.6, .7), 2) / .035) ** 2)
        c = P.mezcla(c, (.60, .57, .50), v * (.75, .35, .55, .5)[k])
        p = P.suave(1.6, 2.2, P.ruido(n, n, 9, 53 + k))
        c = P.mezcla(c, np.array(a) * .45, p * (.35, .25, .1, .2)[k])
        nn, oc = P.relieve(-.0006 * p + .00008 * f, .2 / n)
        s = (slice(j * n, (j + 1) * n), slice(i * n, (i + 1) * n))
        C[s], N[s], O[s], G[s] = c, nn, oc, .62 + .08 * f.clip(-1, 1)
    return C, N, O, G


def hoja():
    from PIL import Image
    C, N, A = (np.zeros((LADO, LADO, 3), np.float32) for _ in range(3))
    for k, f in dict(madera=_madera, pita=_pita, cinta=_cinta, maraña=_marana, canto=_canto).items():
        x, y, w, h = CELDA[k]
        c, n, o, r = f(w, h)
        s = (slice(y, y + h), slice(x, x + w))
        C[s], N[s] = c, u_(n) * .5 + .5
        A[s] = np.stack([np.broadcast_to(o, (h, w)), np.broadcast_to(r, (h, w)), np.zeros((h, w))], -1)
    C = np.clip(C, 0, 1)
    C = np.where(C <= .0031308, C * 12.92, 1.055 * np.maximum(C, 1e-6) ** (1 / 2.4) - .055)
    os.makedirs(P.SALIDA, exist_ok=True)
    for k, a, q in (('color', C, 84), ('normal', N, 86), ('orm', A, 78)):
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
        if k == 'orm':
            im = im.resize((512, 512), Image.LANCZOS)
        f = os.path.join(P.SALIDA, f'{HOJA}_{k}.webp')
        im.save(f + '.tmp~', 'WEBP', quality=q, method=6)
        os.replace(f + '.tmp~', f)
        print(f'{HOJA}_{k}.webp: {os.path.getsize(f) / 1024:.0f} KB')


def uv(celda, s, t, sub=None, margen=2):
    """(0…1, 0…1) dentro de la celda → UV de la hoja. sub: cuál de los cuatro cantos o de las cuatro cintas."""
    x, y, w, h = CELDA[celda]
    if sub is not None and celda == 'canto':
        x, y, w, h = x + (sub % 2) * 256, y + (sub // 2) * 256, 256, 256
    if sub is not None and celda == 'cinta':
        y, h, margen = y + sub * 16, 16, 1
    return np.stack([(x + margen + s * (w - 2 * margen)) / LADO, (y + margen + t * (h - 2 * margen)) / LADO], -1)


# ------------------------------------------------------------------------------------------------------------------- tres niveles para lo verde
def con_lejos(hace, pid, cuantas, esc, lod, lejos):
    """Llama a un generador de costa_pinos/costa_plantas y le añade el LOD2: una tarjeta de cada tantas del LOD1, más grande y plana, y el tronco en los huesos."""
    suyo, ramas, visto = P.escribe, P.ramas, {}

    def mira(E, nudo, r_min, *a, **k):                      # de paso, el esqueleto: para las ramitas
        visto.setdefault('E', (E, nudo, r_min))
        return ramas(E, nudo, r_min, *a, **k)

    def aligera(c, tris, error):
        if c is None or len(c['I']) <= tris:
            return c
        t, = R.simplifica([(c['P'], np.concatenate([c['N'], c['T']], 1), c['I'], tris, error)])
        i, inv = np.unique(t, return_inverse=True)
        return {**{k: c[k][i] for k in 'PNTWV'}, 'I': inv.reshape(-1, 3)} if len(t) else None

    def con(pid_, lods, col, extras, follaje, **kw):
        n = len(lods[0]['corteza']['I'])
        lods = [dict(lods[0], corteza=aligera(lods[0]['corteza'], int(n * .55), .010)), dict(lods[1], corteza=aligera(lods[1]['corteza'], int(n * .09), .05))]
        for q in lods:
            q['corteza'] = codos(q['corteza'])
        lods[0]['corteza'] = P.junta([lods[0]['corteza'], ramitas(*visto['E'])])
        h = lods[1]['hojas']
        # cada tarjeta es un grupo de vértices seguidos unidos por sus triángulos
        g = np.zeros(len(h['P']), int)
        g[:] = np.arange(len(g))
        for _ in range(12):
            m = g[h['I']].min(1)
            for k in range(3):
                np.minimum.at(g, h['I'][:, k], m)
        ids, ini, n = np.unique(g, return_index=True, return_counts=True)
        ids, ini, n = ids[n >= 4], ini[n >= 4], n[n >= 4]
        rng = np.random.default_rng(8)
        el = np.sort(rng.permutation(len(ids))[:cuantas])
        X, N, T, W, V, I = [], [], [], [], [], []
        for a, c in zip(ini[el], n[el]):
            q = [a, a + 1, a + c - 1, a + c - 2]
            p = h['P'][q]
            X.append((p - p.mean(0)) * esc + p.mean(0))
            for d, k in ((N, 'N'), (T, 'T'), (W, 'W'), (V, 'V')):
                d.append(h[k][q])
            b = 4 * len(I)
            I.append([(b, b + 1, b + 2), (b, b + 2, b + 3)])
        h2 = P.parte(np.concatenate(X), np.concatenate(N), np.concatenate(T), np.concatenate(W), np.concatenate(V), np.concatenate(I))
        c = aligera(lods[1]['corteza'], 70, .25)
        extras = dict(extras, lod_dist=lod, lod2_dist=lejos)
        if P.HOJAS == H.NOMBRE:                            # hoja propia: otra especie para el motor, con sus texturas
            follaje, extras, kw = dict(follaje, atlas=H.NOMBRE), dict(extras, foliage=H.NOMBRE), dict(kw, especie=H.NOMBRE)
        return suyo(pid_, [lods[0], lods[1], dict(hojas=h2, corteza=c)], col, extras, follaje, **kw)
    P.escribe, P.ramas = con, mira
    try:
        e = hace(pid)
    finally:
        P.escribe, P.ramas = suyo, ramas
    return e


def codos(c, r_min=.045, largo=.75, cierra=.80):
    """Donde el tronco se abre, el tubo de la rama empieza torcido respecto al de su madre y por la parte de fuera del codo queda una cuña por la que se ve el hueco.
    Cada boca abierta se prolonga un poco hacia fuera, algo más estrecha: los dos tubos se meten uno en otro y el codo cierra."""
    X, I = c['P'], c['I']
    k, inv = np.unique(np.round(X, 4), axis=0, return_inverse=True)
    inv = inv.ravel()
    L = np.concatenate([I[:, (0, 1)], I[:, (1, 2)], I[:, (2, 0)]])
    op = np.tile(np.arange(len(I)), 3)
    w = np.sort(inv[L], 1)
    ok = w[:, 0] != w[:, 1]
    L, op, w = L[ok], op[ok], w[ok]
    _, a, n = np.unique(w, axis=0, return_inverse=True, return_counts=True)
    borde = n[a.ravel()] == 1
    L, op, w = L[borde], op[borde], w[borde]
    g = np.arange(len(k))                                  # cada boca, un grupo de aristas seguidas
    while True:
        h = g.copy()
        m = np.minimum(h[w[:, 0]], h[w[:, 1]])
        np.minimum.at(h, w[:, 0], m), np.minimum.at(h, w[:, 1], m)
        if (h == g).all():
            break
        g = h
    partes = [c]
    for b in np.unique(g[w[:, 0]]):
        q = g[w[:, 0]] == b
        e, t = L[q], I[op[q]]
        an = k[np.unique(w[q])]
        o = an.mean(0)
        R_ = np.linalg.norm(an - o, axis=1).mean()
        if len(an) < 4 or R_ < r_min or o[1] < .1:         # las puntas finas y el pie, que va enterrado
            continue
        d = np.linalg.svd(an - o)[2][2]
        d = d * -np.sign((X[t].mean((0, 1)) - o) @ d)      # hacia fuera del tubo
        v = np.unique(e)
        nu = {i: j for j, i in enumerate(v)}
        sube = -np.sign(c['T'][t][..., 1].mean() - c['T'][v, 1].mean())
        n_ = len(v)
        P2 = np.concatenate([X[v], o + (X[v] - o) * cierra + d * R_ * largo])
        N2 = np.concatenate([c['N'][v], u_(c['N'][v] + .25 * d)])
        T2 = np.concatenate([c['T'][v], c['T'][v] + (0, sube * R_ * largo * .55)])
        I2 = [x for i, j in e for x in ((nu[j], nu[i], nu[i] + n_), (nu[j], nu[i] + n_, nu[j] + n_))]
        partes.append(P.parte(P2, N2, T2, np.tile(c['W'][v], (2, 1)), np.tile(c['V'][v], (2, 1)), np.array(I2)))
    return P.junta(partes)


def ramitas(E, nudo, tope, r_min=.0040):
    """Las ramitas más finas que `tope`, las que llevan cada ramillete a su rama: una cinta de dos triángulos por tramo. Sin ellas la copa, vista desde debajo, flota a trozos."""
    prin = [max(h, key=lambda k: E.r[k]) if h else -1 for h in E.hijos]
    fina = lambda i: r_min <= E.r[i] < tope  # noqa: E731
    X, N, T, W, V, I, n = [], [], [], [], [], [], 0
    x0, w, _ = P.COLUMNA['ramita_pino']
    for i in range(len(E.P)):
        p = E.pa[i]
        if p < 0 or not fina(i) or (fina(p) and prin[p] == i):
            continue
        ch = [p, i]
        while prin[ch[-1]] >= 0 and fina(prin[ch[-1]]):
            ch.append(prin[ch[-1]])
        ch = np.array(ch)[P.simplifica(E.P[ch], E.r[ch], lambda r: .045)]
        q, r = E.P[ch], np.minimum(E.r[ch], tope) * 1.15
        t = u_(np.gradient(q, axis=0))
        a = u_(np.cross(t, u_(np.array((math.sin(i * 1.7), .25, math.cos(i * 2.3))))))
        k = len(ch)
        X.append(np.stack([q - a * r[:, None], q + a * r[:, None]], 1).reshape(-1, 3))
        N.append(np.repeat(u_(np.cross(a, t) + (0, .35, 0)), 2, 0))
        v = np.repeat((i * .37) % 1 - np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]) * 1.6, 2)
        T.append(np.stack([(x0 + np.tile((.28, .72), k) * w) / P.LADO, v], 1))
        wi, ve = nudo(ch)
        W.append(np.repeat(wi, 2, 0)), V.append(np.repeat(ve, 2, 0))
        b = n + 2 * np.arange(k - 1)
        I.append(np.concatenate([np.stack([b, b + 1, b + 3], 1), np.stack([b, b + 3, b + 2], 1)]))
        n += 2 * k
    return P.parte(np.concatenate(X), np.concatenate(N), np.concatenate(T), np.concatenate(W), np.concatenate(V), np.concatenate(I))


P.PINOS.update({
    # el de la ladera: nace de lado, se tuerce buscando el sol y echa la copa hacia +X (el mar)
    'mp_pino_03': dict(semilla=57, tronco=[(0, 0, 0), (1.7, 1.25, .15), (3.3, 2.5, -.45), (4.5, 5.6, .30)], r=.27, copa=((5.4, 7.0, .1), (3.5, 2.2, 3.1)), masas=18, ramas=4, sprays=1260, rosetas=210, h=9.6),
    # el del paseo: tronco en ese, copa ancha y alta que deja pasar el sol a ratos
    'mp_pino_04': dict(semilla=83, tronco=[(0, 0, 0), (.85, 2.0, .25), (-.35, 4.0, -.30), (.95, 6.2, .20)], r=.25, copa=((1.1, 8.3, .1), (3.3, 2.1, 3.1)), masas=17, ramas=4, sprays=1220, rosetas=200, h=10.6),
    # el joven: bajo y cerrado, para rellenar la ladera
    'mp_pino_05': dict(semilla=101, tronco=[(0, 0, 0), (.35, .9, .1), (.15, 2.0, -.15), (.55, 3.3, .05)], r=.15, copa=((.6, 4.0, 0), (2.1, 1.7, 2.0)), masas=13, ramas=4, sprays=740, rosetas=130, h=5.9),
})


def pino(pid):
    with H.puesta():
        e = con_lejos(P.hace_pino, pid, dict(mp_pino_03=140, mp_pino_04=130, mp_pino_05=76)[pid], 2.1, 25 if pid != 'mp_pino_05' else 20, 54 if pid != 'mp_pino_05' else 42)
    e['notes'] = {'mp_pino_03': 'Pino carrasco de ladera, torcido y muy echado hacia +X. Pivote: pie del tronco a cota de suelo.', 'mp_pino_04': 'Pino carrasco del paseo, tronco en ese y copa clara.',
                  'mp_pino_05': 'Pino carrasco joven, bajo y cerrado.'}[pid] + ' COL = tronco.'
    return e


def matorral(pid):
    if pid == 'mp_matorral_02':
        with H.puesta():
            return _matorral(pid)
    return _matorral(pid)


def _matorral(pid):
    """Macizo cerrado: ramitas en la piel de una cúpula abollada que llega al suelo, y otras dentro, en sombra. No se ve a través."""
    op = {
        'mp_matorral_01': dict(semilla=121, R=1.50, H=1.72, n=480, alto=.47, celdas=('mata_1', 'adelfa_1', 'seca'), reparto=(.86, .08, .06), bultos=13, albedo=.84, tone=.9, trans=[1.08, 1.12, .42], k=.8,
                               notas='Macizo de lentisco y coscoja, 3,4 m de ancho y 1,9 m de alto: tapa. Sin colisión.'),
        'mp_matorral_02': dict(semilla=133, R=1.25, H=.92, n=340, alto=.43, celdas=('romero_1', 'seca'), reparto=(.86, .14), bultos=10, albedo=1.0, tone=.6, trans=[1.06, 1.06, .62], k=.45,
                               notas='Romero, jara y ramas secas, 2,8 m de ancho y 1,1 m de alto. Sin colisión.'),
    }[pid]
    rng = np.random.default_rng(op['semilla'])
    R_, alta, n = op['R'], op['H'], op['n']
    nb = op['bultos']
    a = np.arange(nb) * 2.399963 + rng.normal(0, .3, nb)
    e = np.arcsin(np.clip((np.arange(nb) + .3) / nb, 0, .98))
    bul = np.stack([np.cos(a) * np.cos(e), np.sin(e), np.sin(a) * np.cos(e)], 1)
    alza = rng.uniform(.10, .30, nb)

    def radio(d):                                          # cada bulto es una mata de las que forman el macizo
        g = np.maximum(0, (d @ bul.T - .80) / .20)
        return .80 + (g ** 1.3 * alza).max(1)

    def dirs(m, r):
        q = np.arange(m) + .5
        y = 1.04 * (1 - q / m) - .04                 # más ramas abajo, que es por donde se mira
        g = q * 2.399963 + r.normal(0, .12, m)
        c = np.sqrt(np.clip(1 - y * y, 0, 1))
        return np.stack([np.cos(g) * c, y, np.sin(g) * c], 1)
    dens = np.array((R_, alta, R_))

    def capa(m, esc, nv, sem, dentro=0):
        r = np.random.default_rng(sem)
        d = dirs(m, r)
        fondo = np.where(r.random(m) < .74, r.uniform(.84, .99, m), r.uniform(.50, .80, m))
        al = op['alto'] * r.uniform(.82, 1.15, m) * esc
        X = d * dens * (radio(d) * fondo)[:, None]
        nn = u_(d / dens)
        Y = u_(nn * .62 + np.array((0, .72, 0)) + r.normal(0, .24, (m, 3)))
        Z = u_(nn * .9 + r.normal(0, .42, (m, 3)))
        B = X - Y * (al * .62)[:, None]
        B[:, 1] = np.maximum(B[:, 1], -.12)
        f = r.random(m)
        c = r.choice(len(op['celdas']), m, p=op['reparto'])

        def at(i):
            def fn(p, t):
                W, V = np.zeros(p.shape), np.zeros(p.shape[:2] + (2,))
                W[..., 0] = .25 * np.clip(p[..., 1] / alta, 0, 1) ** 1.7
                W[..., 1], W[..., 2] = .30 * t, .55 * t
                hondo = np.linalg.norm(p / dens, axis=-1) / radio(d[i])[:, None]
                V[..., 0] = f[i][:, None]
                V[..., 1] = np.clip(.16 + 1.0 * np.clip(hondo - .42, 0, 1) ** 1.2 + .22 * p[..., 1] / alta, .20, 1) * np.clip(.55 + p[..., 1] / .6, .5, 1)
                return W, V
            return fn
        nor = lambda i: (lambda p, z, t: u_(np.broadcast_to(nn[i][:, None] * .75 + (0, .22, 0) + .30 * z[:, None], p.shape) + .25 * p / dens))  # noqa: E731
        doble = (fondo > .88) & (nv > 1)                    # solo se doblan las de fuera, que son las que se ven de canto
        return P.junta([P.tarjetas(q, B[i], Y[i], Z[i], al[i], nu=1, nv=1 + v, cae=.20 * v, comba=0.0, atrib=at(i), normales=nor(i)) for k, q in enumerate(op['celdas']) for v in (0, 1) for i in [np.where((c == k) & (doble == v))[0]] if len(i)])
    hoja_ = H.NOMBRE if P.HOJAS == H.NOMBRE else 'mp_costa'
    fo = dict(atlas=hoja_, wrap=.36, trans=op['trans'], transK=op['k'], rough=.97, normalScale=.5, albedo=op['albedo'], tone=op['tone'], cob=P.cob_media([op['celdas'][0]]))
    e_ = P.escribe(pid, [dict(hojas=capa(n, 1, 2, 5)), dict(hojas=capa(int(n * .25), 1.9, 1, 6)), dict(hojas=capa(22 if alta > 1.3 else 16, 3.3, 1, 7))], None,
                   dict(surface='grass', wind=1, lod_dist=15, lod2_dist=34, foliage=hoja_), fo, especie=hoja_)
    e_['notes'] = op['notas']
    return e_


# ------------------------------------------------------------------------------------------------------------------- palmito y matas colgantes
def _at_planta(f, H, k=.35):
    def fn(X, t):
        W, V = np.zeros(X.shape), np.zeros(X.shape[:-1] + (2,))
        W[..., 1] = k * np.clip(X[..., 1] / H, 0, 1)
        W[..., 2] = .35 * t.reshape((1, -1) + (1,) * (X.ndim - 3))
        V[..., 0] = f.reshape((-1,) + (1,) * (X.ndim - 2))
        V[..., 1] = np.clip(.34 + .62 * X[..., 1] / H + .18 * np.hypot(X[..., 0], X[..., 2]), .30, 1)
        return W, V
    return fn


def palmito(pid='mp_palmito_01'):
    """Palmito: corro de abanicos rígidos sobre pecíolos finos; debajo, los del año pasado, secos y caídos. Cada abanico, una lámina combada con la hoja partida de costa_calas_hojas.py."""
    alta = 1.15

    def planta(n, nu, nv, secas, grande=1.0, pecio=True):
        out = []
        for seca in (False, True):
            m = secas if seca else n
            if not m:
                continue
            r2 = np.random.default_rng(153 + seca)
            a = np.arange(m) * 2.399963 + r2.normal(0, .25, m)
            u = (np.arange(m) + .5) / m
            el = np.where(seca, r2.uniform(-.25, .20, m), 1.36 - 1.10 * u + r2.normal(0, .10, m))
            d = np.stack([np.cos(a) * np.cos(el), np.sin(el), np.sin(a) * np.cos(el)], 1)
            pie = np.stack([np.cos(a), 0 * a, np.sin(a)], 1) * (.06 + .26 * np.sqrt(u) * (r2.random(m) ** .5))[:, None]
            pie[:, 1] = .03 + .14 * (1 - u) * r2.random(m)
            e = r2.uniform(.84, 1.16, m) * grande * (.86 if seca else 1)                    # tamaño del abanico: 34-47 cm de radio
            L = r2.uniform(.04, .30, m) * (1.0 if not seca else .2)                        # lo que le falta al pecíolo de la lámina para llegar al suelo
            B = pie + d * L[:, None]
            lat = u_(np.cross(d, (0, 1, 0)))
            Y = u_(d + np.array((0, .22 if not seca else -.1, 0)) + r2.normal(0, .06, (m, 3)))
            Z = u_(np.cross(lat, d) + lat * r2.normal(0, .35, m)[:, None] + d * r2.uniform(-.5, -.1, m)[:, None])                # la cara, hacia el cogollo y hacia arriba
            f = r2.random(m)
            at = _at_planta(f, alta)
            out.append(P.tarjetas('abanico_seco' if seca else 'abanico_1', B, Y, Z, .84 * e, nu=nu, nv=nv, cae=r2.uniform(.10, .26, m) * (1 if not seca else 1.5), comba=r2.uniform(-.22, .10, m), atrib=at,
                                  normales=lambda p, z, t: u_(z[:, None] * .75 + .45 * u_(p * (1, .5, 1) + (0, .25, 0)))))
            if pecio:                                                                       # el resto del pecíolo, con la tira de abajo de la misma lámina
                w = .010 * e
                X = np.stack([pie - lat * w[:, None], pie + lat * w[:, None], B + lat * w[:, None] + Y * .02, B - lat * w[:, None] + Y * .02], 1)
                T = np.tile(P.uv_celda('abanico_seco' if seca else 'abanico_1', np.array((.478, .522, .522, .478)), np.array((0, 0, .18, .18)))[None], (m, 1, 1))
                W, V = at(X, np.zeros(4))
                i = 4 * np.arange(m)[:, None]
                out.append(P.parte(X, np.repeat(u_(np.cross(lat, d))[:, None], 4, 1), T, W, V, np.concatenate([i + (0, 1, 2), i + (0, 2, 3)])))
        return P.junta(out)
    with H.puesta():
        fo = dict(atlas=H.NOMBRE, wrap=.30, trans=[1.08, 1.10, .46], transK=.6, rough=.85, normalScale=.8, albedo=1.0, tone=.5, cob=P.cob_media(['abanico_1']))
        e = P.escribe(pid, [dict(hojas=planta(34, 4, 4, 7)), dict(hojas=planta(26, 2, 2, 3, pecio=False)), dict(hojas=planta(11, 1, 1, 0, 1.25, False))], None,
                      dict(surface='grass', wind=1, lod_dist=12, lod2_dist=30, foliage=H.NOMBRE), fo, especie=H.NOMBRE)
    e['notes'] = 'Palmito: corro de abanicos, 1,9 m de ancho y 1,2 m de alto. Sin colisión.'
    return e


def colgante(pid):
    """Mata que nace en el borde de una visera o de un muro y cuelga por delante. Frente +Z; el borde pasa por el pivote."""
    rng = np.random.default_rng(171 if pid.endswith('1') else 177)
    larga = pid.endswith('1')
    n = 74 if larga else 60
    x = rng.uniform(-.75, .75, n)
    cae = (1.35 if larga else .55) * (1 - (np.abs(x) / .80) ** 2 * .6) * rng.random(n) ** .8
    sale = .10 + .26 * np.sin(np.clip(cae / 1.2, 0, 1) * math.pi * .7) + rng.uniform(-.05, .09, n)
    B = np.stack([x, .16 - cae, sale], 1)
    arriba = rng.random(n) < .30
    B[arriba] = np.stack([x[arriba], rng.uniform(-.03, .05, arriba.sum()), rng.uniform(-.38, .08, arriba.sum())], 1)
    Y = np.where(arriba[:, None], np.array((0, .9, .45)), np.array((0, -.75, .42))) + rng.normal(0, .28, (n, 3)) + np.stack([x * .5, 0 * x, 0 * x], 1)
    Z = np.array((0, .45, 1.0)) + rng.normal(0, .45, (n, 3))
    al = rng.uniform(.30, .44, n)
    f = rng.random(n)

    def at(i):
        def fn(p, t):
            W, V = np.zeros(p.shape), np.zeros(p.shape[:2] + (2,))
            W[..., 1], W[..., 2] = .25 + .35 * np.clip(-p[..., 1], 0, 1), .5 * t
            V[..., 0], V[..., 1] = f[i][:, None], np.clip(.42 + 1.1 * (p[..., 2] - .05) + .25 * (p[..., 1] > 0), .38, 1)
            return W, V
        return fn
    nor = lambda p, z, t: u_(np.array((0, .42, .85)) + .35 * p * (1, 0, 0) + .25 * z[:, None])  # noqa: E731
    c = np.where(rng.random(n) < (.8 if larga else .62), 'mata_1', 'seca')
    pon = lambda ids, e, nv: P.junta([P.tarjetas(q, B[i], Y[i], Z[i], al[i] * e, nu=1, nv=nv, cae=.2, comba=0.0, atrib=at(i), normales=nor) for q in np.unique(c) for i in [ids[c[ids] == q]] if len(i)])  # noqa: E731
    fo = dict(atlas='mp_costa', wrap=.36, trans=[1.08, 1.12, .42], transK=.8, rough=.95, normalScale=.5, albedo=.85, tone=.7, cob=P.cob_media(['mata_1']))
    e = P.escribe(pid, [dict(hojas=pon(np.arange(n), 1, 2)), dict(hojas=pon(np.arange(0, n, 3), 1.6, 1)), dict(hojas=pon(np.arange(0, n, 9), 2.6, 1))], None, dict(surface='grass', wind=1, lod_dist=16, lod2_dist=40, foliage='mp_costa'), fo)
    e['notes'] = 'Mata colgante de visera o de muro, 1,6 m de ancho. Pivote en el borde, frente +Z. Sin colisión.'
    return e


# ------------------------------------------------------------------------------------------------------------------- objetos con hoja propia
def _glb(pid, partes, col=None, lod=24, **extras):
    """partes: por nivel, [(P, N, UV, color, T)…]"""
    g = R.Glb(pid, category='prop', pivot='bottom', lod_dist=lod, **extras)
    m = g.material(HOJA, *(f'{HOJA}_{k}.webp' for k in ('color', 'normal', 'orm')), extras=dict(tinte=True))
    tris = []
    for k, ps in enumerate(partes):
        o = np.cumsum([0] + [len(p[0]) for p in ps])
        q = [np.concatenate([np.asarray(p[j], float) for p in ps]) for j in range(4)]
        T = np.concatenate([p[4] + a for p, a in zip(ps, o)])
        g.malla(f'LOD{k}', [(m, *q, T)])
        tris.append(len(T))
        if not k:
            caja = q[0]
    if col is not None:
        g.malla('COL', [(None, col[0], None, None, None, col[1])], collider=True)
    f = g.guarda()
    a = caja[caja[:, 1] > .02]
    t = a.max(0) - a.min(0)
    print(f'{pid}: {" / ".join(map(str, tris))} triángulos{f", COL {len(col[1])}" if col is not None else ""}; {t[0]:.2f} × {a[:, 1].max():.2f} × {t[2]:.2f} m, {os.path.getsize(f) / 1024:.0f} KB', flush=True)
    return dict(id=pid, file=pid + '.glb', node=pid, size=[round(float(t[0]), 3), round(float(a[:, 1].max()), 3), round(float(t[2]), 3)], tris=tris[0], sizeKB=round(os.path.getsize(f) / 1024), surface=extras.get('surface', 'stone'), category='prop',
                collider='mesh' if col is not None else None, colliderNode='COL' if col is not None else None, lod1=pid + '_LOD1', lod1Tris=tris[1], materials=[HOJA], pivot='bottom')


def _domo(az, r, e, giro, seg, cotas, bulto=.10):
    """Piedra rodada vista desde arriba: anillos a las cotas pedidas (grados sobre la cintura; las negativas son el faldón que se entierra) y un polo. Devuelve (X, N, dirección, caras)."""
    el, a = np.radians(cotas), np.arange(seg) * 2 * np.pi / seg + az.uniform(0, 1)
    n = np.concatenate([np.stack([np.cos(k) * np.cos(a), np.full(seg, np.sin(k)), np.cos(k) * np.sin(a)], 1) for k in el] + [np.array([[0, 1.0, 0]])])
    k1, k2, f1, f2 = az.normal(0, 1.9, 3), az.normal(0, 3.0, 3), az.uniform(0, 6), az.uniform(0, 6)
    bu = 1 + bulto * np.sin(n @ k1 + f1) + bulto * .5 * np.sin(n @ k2 + f2)
    G = np.array(((math.cos(giro), 0, math.sin(giro)), (0, 1, 0), (-math.sin(giro), 0, math.cos(giro))))
    m, c = len(cotas), len(n) - 1
    I = [q for i in range(m - 1) for j in range(seg) for q in ((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg), (i * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg))]
    I += [((m - 1) * seg + j, c, (m - 1) * seg + (j + 1) % seg) for j in range(seg)]
    return (n * bu[:, None] * e * r) @ G, u_(n / e) @ G, n, np.array(I)


def cantos(pid='mp_cantos_01'):
    """Corro de cantos rodados medio enterrados, de 3 a 20 cm. El contorno lleva doce lados en los grandes, y el faldón baja por debajo de la arena: no flotan ni donde el suelo ondula."""
    rng = np.random.default_rng(191)
    lista = []
    for _ in range(4000):
        if len(lista) >= 84:
            break
        r = float(np.clip(rng.lognormal(math.log(.042), .52), .016, .105))
        a, q = rng.uniform(0, 2 * math.pi), rng.random() ** .62
        x, z = 1.12 * q * math.cos(a), .74 * q * math.sin(a)
        if all(math.hypot(x - o[0], z - o[1]) > (r + o[2]) * .93 for o in lista):
            lista.append((x, z, r))
    lista.sort(key=lambda o: -o[2])

    def nivel(sel, fino):
        out = []
        for k, (x, z, r) in enumerate(sel):
            az = np.random.default_rng(1000 + k)
            e = np.array((1.0, az.uniform(.48, .74), az.uniform(.62, .92)))
            seg, cotas = ((12, (-34, 4, 38, 66)) if r > .052 else (9, (-30, 14, 52)) if r > .030 else (7, (-25, 28))) if fino else ((7, (-25, 30)) if r > .05 else (5, (0,)))
            X, N, n, T = _domo(az, r, e, az.uniform(0, 6.283), seg, cotas)
            X[:, 1] += r * e[1] * az.uniform(-.22, .30)
            s = az.integers(4)
            w = uv('canto', .5 + n[:, 0] * .46 * min(1, r / .07), .5 + n[:, 2] * .46 * min(1, r / .07), int(s))
            X[:, [0, 2]] += (x, z)
            C = np.repeat(np.clip(.50 + .5 * (X[:, 1:2] / (r * .55)), .42, 1), 3, 1) * az.uniform(.8, 1.0)
            out.append((X, N, w, C, T))
        return out
    return dict(_glb(pid, [nivel(lista, 1), nivel(lista[:40], 0)], lod=10, surface='stone'), notes='Corro de cantos rodados de 2,6 × 1,8 m, medio enterrados. Sin colisión.')


def conchas(pid='mp_conchas_01'):
    """Lo que la ola deja en su línea: valvas sueltas, lapas, caracolillos, trozos rotos, algún vidrio rodado y las bolas pardas de posidonia."""
    rng = np.random.default_rng(271)
    L, A = 1.15, .42
    tonos = np.array(((1.0, .97, .90), (1.0, .88, .74), (1.0, .76, .62), (.78, .56, .42), (.62, .55, .58), (.95, .93, .92)))

    def piezas():
        for k in range(58):
            x = rng.uniform(-L, L)
            z = A * .5 * math.sin(x * 2.1 + .6) + rng.normal(0, .13)
            yield k, x, z, rng.choice(5, p=(.50, .12, .12, .20, .06))

    def valva(az, r, fino):                                # abanico abombado, con costillas en la normal y el borde festoneado
        seg, an = (11, 3) if fino else (6, 2)
        a = np.linspace(-1.95, 1.95, seg)
        t = np.linspace(.14, 1, an)
        b = 1 - .16 * (np.abs(a) / 1.95) ** 2
        cos = np.where(np.arange(seg) % 2, 1.0, .955)
        X = np.stack([np.stack([np.sin(a) * b * v * (1 if v < 1 else cos), .40 * np.sin(np.pi * np.clip(v * .62 + .02, 0, 1)) * (1 - .25 * (np.abs(a) / 1.95) ** 2) - .20 * v ** 3, np.cos(a) * b * v * (1 if v < 1 else cos)], 1) for v in t])
        X[..., 2] -= .42
        i = np.arange(an * seg).reshape(an, seg)
        I = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
        X = np.concatenate([X.reshape(-1, 3), [(0, .03, -.46)]])
        I = np.concatenate([I, [(an * seg, j, j + 1) for j in range(seg - 1)]])
        N = R.normales(X, I)
        cost = (np.arange(seg) % 2 - .5) * .7
        N[:-1] = u_(N[:-1] + np.stack([np.tile(np.cos(a) * cost, an), 0 * np.tile(a, an), np.tile(-np.sin(a) * cost, an)], 1))
        C = .80 + .20 * np.concatenate([np.tile(np.arange(seg) % 2, an), [1]]) - .18 * np.concatenate([np.repeat((np.arange(an) % 2), seg), [0]])
        return X * r, N, C, I

    def nivel(fino):
        nonlocal rng
        rng = np.random.default_rng(271)
        out = []
        for k, x, z, que in piezas():
            az = np.random.default_rng(3000 + k)
            g = az.uniform(0, 6.283)
            if not fino and k % 3:
                continue
            cel, sub, tono = 'canto', 3, tonos[az.integers(len(tonos))]
            if que == 0:
                r = az.uniform(.010, .026)
                X, N, C, I = valva(az, r, fino)
                if az.random() < .28:                      # boca arriba
                    X, N, I = X * (1, -1, 1) + (0, r * .32, 0), N * (1, -1, 1), I[:, ::-1]
            elif que == 1:                                 # lapa
                r = az.uniform(.010, .019)
                X, N, n, I = _domo(az, r, np.array((1, .62, .82)), 0, 11 if fino else 6, (-8, 34), .03)
                X[:, [0, 2]] *= np.where(np.arange(len(X)) % 2, 1.0, .93)[:, None]
                C = .72 + .28 * (np.arange(len(X)) % 2)
            elif que == 2:                                 # caracolillo tumbado: un huso con sus vueltas
                r = az.uniform(.006, .011)
                t = np.linspace(0, 1, 7 if fino else 3)
                q = np.sin(np.pi * np.clip(t * .80 + .10, 0, 1)) ** .8 * (1 + .16 * np.cos(t * 30)) * (1 - .55 * t)
                sg = 7 if fino else 4
                an = np.arange(sg + 1) * 2 * np.pi / sg
                X = np.stack([np.stack([q * np.cos(w), q * np.sin(w) + .8, t * 3.6 - 1.8], 1) for w in an], 1).reshape(-1, 3) * r
                i = np.arange(len(t) * (sg + 1)).reshape(len(t), -1)
                I = np.concatenate([np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3)])
                N = np.tile(np.stack([np.cos(an), np.sin(an), 0 * an], 1), (len(t), 1))
                I = np.where(((np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]]) * N[I[:, 0]]).sum(1) < 0)[:, None], I[:, ::-1], I)
                C = .70 + .30 * np.repeat(np.arange(len(t)) % 2, sg + 1)
            elif que == 3:                                 # trozo roto
                r = az.uniform(.006, .014)
                p = az.uniform(.5, 1.1, 5)
                w = np.arange(5) * 2 * np.pi / 5
                X = np.concatenate([np.stack([p * np.cos(w), az.uniform(.0, .15, 5), p * np.sin(w)], 1), [(0, .28, 0)]]) * r
                I = np.array([(j, 5, (j + 1) % 5) for j in range(5)])
                N, C = R.normales(X, I), np.full(6, .95)
            elif k % 2:                                    # bola de posidonia
                r = az.uniform(.016, .030)
                X, N, n, I = _domo(az, r, np.array((1, .86, .9)), 0, 10 if fino else 6, (-25, 12, 48), .05)
                X[:, 1] += r * .45
                cel, sub, tono, C = 'maraña', None, np.array((.95, .80, .66)), np.ones(len(X))
            else:                                          # vidrio rodado
                r = az.uniform(.008, .014)
                X, N, n, I = _domo(az, r, np.array((1, .42, .7)), 0, 8 if fino else 5, (0, 45), .12)
                tono, C = np.array(((.30, .62, .44), (.45, .72, .74), (.50, .34, .12))[az.integers(3)]), np.ones(len(X))
            w = np.clip(.5 + X[:, [0, 2]] / r * (.16 if cel == 'canto' else .05) + az.uniform(-.25, .25, 2), .02, .98)
            G = np.array(((math.cos(g), 0, math.sin(g)), (0, 1, 0), (-math.sin(g), 0, math.cos(g))))
            i_ = np.array(((1, 0, 0), (0, math.cos(az.normal(0, .18)), 0), (0, 0, 1.0)))
            X, N = (X * (1.25 if not fino else 1)) @ i_ @ G, N @ G
            X = X + (x, -.0015 - (.25 * r if que == 0 and az.random() < .4 else 0), z)
            C_ = np.clip(np.asarray(C)[:, None] * tono, 0, 1)
            out.append((X, N, uv(cel, w[:, 0], w[:, 1], sub), C_, I))
        return out
    return dict(_glb(pid, [nivel(1), nivel(0)], lod=7, surface='dirt'), size=[2.3, .05, .9], notes='Cordón de conchas, lapas, caracolillos y bolas de posidonia de 2,3 × 0,9 m, a lo largo de X. Sin colisión.')


def corta(X, I, eje, v, eps=1e-4):
    """Parte los triángulos que cruzan el plano eje = v. Los vértices nuevos se comparten."""
    d = X[:, eje] - v
    d = np.where(np.abs(d) < eps, 0, d)
    X, d, sal, nuevo = list(X), d, [], {}

    def medio(a, b):
        k = (min(a, b), max(a, b))
        if k not in nuevo:
            t = d[a] / (d[a] - d[b])
            nuevo[k] = len(X)
            X.append(X[a] + (X[b] - X[a]) * t)
        return nuevo[k]
    for t in I.tolist():
        q = d[t]
        if not (q.min() < 0 < q.max()):
            sal.append(t)
            continue
        caras = {1: [], -1: []}
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            for l in ((1, -1) if d[a] == 0 else (int(np.sign(d[a])),)):
                caras[l].append(a)
            if d[a] * d[b] < 0:
                m = medio(a, b)
                caras[1].append(m), caras[-1].append(m)
        for c in caras.values():
            sal += [[c[0], c[i], c[i + 1]] for i in range(1, len(c) - 1)]
    return np.array(X), np.array(sal)


def posidonia(pid='mp_posidonia_01'):
    """Arribazón: montón bajo de hojas pardas, con cintas sueltas por encima y por el borde."""
    rng = np.random.default_rng(211)
    A, B, H = 1.45, .72, .10
    f = rng.uniform(0, 6.28, 4)
    borde = lambda a: 1 + .15 * np.sin(a * 2 + f[0]) + .13 * np.sin(a * 3 + f[1]) + .10 * np.sin(a * 5 + f[2]) + .07 * np.sin(a * 9 + f[3]) + .05 * np.sin(a * 16 + f[1])  # noqa: E731
    pardo = np.array((.70, .62, .55))                      # al sol de la mañana, la paja clara no parece posidonia
    cota = lambda q, a: H * (1 - q ** 2.2) * (1 + .30 * np.sin(a * 3 + f[3]) * q + .22 * np.sin(q * 9 + a * 2)) - .022 * (q > .97)  # noqa: E731

    def monton(na, nr):
        a = np.arange(na) * 2 * np.pi / na
        q = np.linspace(0, 1, nr + 1)[1:] ** .8
        X = [np.array([[0, cota(0, 0), 0]])]
        for v in q:
            X.append(np.stack([A * v * borde(a) * np.cos(a), cota(np.full(na, v), a), B * v * borde(a) * np.sin(a)], 1))
        X = np.concatenate(X)
        I = [(0, 1 + (j + 1) % na, 1 + j) for j in range(na)]
        for i in range(nr - 1):
            for j in range(na):
                k = (j + 1) % na
                p, r, s, t = 1 + i * na + j, 1 + i * na + k, 1 + (i + 1) * na + k, 1 + (i + 1) * na + j
                I += [(p, r, s), (p, s, t)]
        I = np.array(I)
        # la maraña mide 0,7 m: se repite reflejada para no salirse de su celda. La malla se corta por esos dobleces: un triángulo a caballo estiraría la textura
        for eje in (0, 2):
            for v in np.arange(-3, 4):
                X, I = corta(X, I, eje, .7 * (v - .3))
        N = R.normales(X, I)
        w = np.abs(np.mod(X[:, [0, 2]] / .7 + .3, 2) - 1)
        return X, N, uv('maraña', w[:, 0], w[:, 1]), np.clip(.62 + 2.4 * X[:, 1:2], .5, 1) * pardo, I

    def sueltas(n, k):
        r2 = np.random.default_rng(217)
        a, q = r2.uniform(0, 2 * np.pi, n), np.where(r2.random(n) < .58, r2.normal(1.0, .09, n), r2.random(n) ** .5 * .95)      # más de la mitad, deshilachando el borde
        L, g, cu = r2.uniform(.18, .55, n), r2.uniform(0, 6.28, n), r2.normal(0, 1.6, n)
        x0, z0 = A * q * borde(a) * np.cos(a), B * q * borde(a) * np.sin(a)
        t = np.linspace(0, 1, k)
        an = g[:, None] + cu[:, None] * t[None]
        x = x0[:, None] + np.cumsum(np.cos(an), 1) * (L / k)[:, None]
        z = z0[:, None] + np.cumsum(np.sin(an), 1) * (L / k)[:, None]
        aa = np.arctan2(z / B, x / A)
        qq = np.hypot(x / A, z / B) / borde(aa)
        y = np.maximum(cota(np.minimum(qq, 1), aa), 0) + .005 + r2.uniform(.0, .014, n)[:, None] * np.sin(t * np.pi)[None]
        C = np.stack([x, y, z], -1)
        lat = np.stack([-np.sin(an), .25 * np.sin(an * 3), np.cos(an)], -1) * (r2.uniform(.0035, .0062, n)[:, None, None])
        X = np.stack([C - lat, C + lat], 2)
        N = np.broadcast_to(np.array((0., 1, 0)), X.shape) + r2.normal(0, .25, (n, 1, 1, 3))
        cual = r2.choice(4, n, p=(.25, .35, .25, .15))
        w = np.stack([np.stack([uv('cinta', t * .5 + .5 * r, np.full(k, v), int(c)) for v in (.05, .95)], 1) for c, r in zip(cual, r2.random(n))])
        i = np.arange(n * k * 2).reshape(n, k, 2)
        I = np.concatenate([np.stack([i[:, :-1, 0], i[:, :-1, 1], i[:, 1:, 1]], -1).reshape(-1, 3), np.stack([i[:, :-1, 0], i[:, 1:, 1], i[:, 1:, 0]], -1).reshape(-1, 3)])
        X, N = X.reshape(-1, 3), u_(N.reshape(-1, 3))
        m = (np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]])[:, 1] < 0)
        I[m] = I[m][:, ::-1]
        # en el montón, de todo; sueltas en la arena y al sol, secas: oscuras parecían tiras de cartulina
        return X, N, w.reshape(-1, 2), np.repeat(r2.uniform(.55, 1.25, n) + 1.0 * np.clip((q - .9) / .1, 0, 1), 2 * k)[:, None] * pardo, I
    return dict(_glb(pid, [[monton(44, 6), sueltas(250, 4)], [monton(18, 3), sueltas(34, 2)]], lod=14, surface='grass'), notes='Arribazón de posidonia, 2,9 × 1,5 m y 17 cm de alto: el largo va en X, paralelo a la orilla. Sin colisión.')


def pita(pid='mp_pita_01'):
    """Pita: roseta de hojas gruesas acanaladas con dientes en el canto y púa. Las de abajo, vencidas y secas."""
    rng = np.random.default_rng(231)
    n = 27
    a = np.arange(n) * 2.399963 + rng.normal(0, .10, n)
    u = (np.arange(n) + .5) / n                            # 0 = las del cogollo
    el = 1.46 - 1.22 * u ** .85 + rng.normal(0, .04, n)
    L = (.78 + .48 * np.sin(np.clip(u * 1.25, 0, 1) * math.pi * .62)) * rng.uniform(.92, 1.08, n)
    an = .085 + .045 * np.sin(np.clip(u + .1, 0, 1) * math.pi * .6)
    cu = rng.uniform(-.05, .55, n) * u                     # cuánto se arquea hacia fuera

    def nivel(k, lado, dientes, cada=1):
        out = []
        for j in range(0, n, cada):
            d = np.array((math.cos(a[j]), 0, math.sin(a[j])))
            lat = np.array((-d[2], 0, d[0]))
            t = np.linspace(0, 1, k) ** .92
            e = el[j] - cu[j] * 1.5 * t + .22 * t * (u[j] < .6)
            dl = np.diff(t, prepend=0) * L[j]
            C = d * (.05 + .05 * u[j]) + np.stack([d[0] * np.cumsum(np.cos(e) * dl), .04 + .10 * (1 - u[j]) + np.cumsum(np.sin(e) * dl), d[2] * np.cumsum(np.cos(e) * dl)], 1)
            N = np.stack([-np.sin(e) * d[0], np.cos(e), -np.sin(e) * d[2]], 1)            # la cara de arriba mira al cogollo
            w = an[j] * (1.25 if cada > 1 else 1) * np.interp(t, (0, .08, .22, .5, .8, .96, 1), (.95, .80, .78, 1.0, .68, .13, .012))
            gr = .030 * np.interp(t, (0, .2, .7, 1), (1.5, 1, .5, .15))
            s = np.linspace(-1, 1, lado + 1)
            cara = C[:, None] + lat * (w[:, None] * s)[..., None] + N[:, None] * ((w[:, None] * .34 * s ** 2) * np.interp(t, (0, .7, 1), (1.1, 1, .2))[:, None])[..., None]
            rev = C[:, None] + lat * (w[:, None] * s)[..., None] + N[:, None] * ((w[:, None] * .34 * s ** 2) * np.interp(t, (0, .7, 1), (1.1, 1, .2))[:, None] - gr[:, None] * (1 - s ** 2))[..., None]
            seca = u[j] > .93
            oc = np.clip(.30 + .75 * t[:, None] * np.ones(lado + 1) + .15 * (1 - u[j]), .28, 1)
            tono = np.array((1.9, 1.15, .75)) * .48 if seca else np.array((1, 1, 1)) * rng.uniform(.82, 1.0)
            T = uv('pita', np.repeat(t[:, None], lado + 1, 1), np.tile(s * .5 + .5, (k, 1)))
            i = np.arange(k * (lado + 1)).reshape(k, -1)
            I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
            for X, sg in ((cara, 1), (rev, -1)):
                nn = N[:, None] - lat * (.62 * s)[None, :, None] * sg
                nn = u_(nn * sg)
                X_ = X.reshape(-1, 3)
                fn = np.cross(X_[I[:, 1]] - X_[I[:, 0]], X_[I[:, 2]] - X_[I[:, 0]])
                I_ = np.where(((fn * nn.reshape(-1, 3)[I[:, 0]]).sum(1) < 0)[:, None], I[:, ::-1], I)
                out.append((X_, nn.reshape(-1, 3), T.reshape(-1, 2), (oc[..., None] * tono * (1 if sg > 0 else .8)).reshape(-1, 3), I_))
            if dientes and not seca:                       # dientes ganchudos en los dos cantos
                q = np.linspace(.10, .88, dientes)
                for sd in (-1, 1):
                    p = np.stack([np.interp(q, t, cara[:, 0 if sd < 0 else -1, m]) for m in range(3)], 1)
                    tg = u_(np.stack([np.interp(q, t, np.gradient(C[:, m], t)) for m in range(3)], 1))
                    X = np.stack([p - tg * .007, p + tg * .007, p + lat * sd * .011 + tg * .004], 1).reshape(-1, 3)
                    I2 = np.arange(len(X)).reshape(-1, 3)
                    nn = np.repeat(np.stack([np.interp(q, t, N[:, m]) for m in range(3)], 1), 3, 0)
                    out.append((np.concatenate([X, X]), np.concatenate([nn, -nn]), np.tile(uv('pita', np.array([.99]), np.array([.5])), (2 * len(X), 1)), np.ones((2 * len(X), 3)) * 1.0, np.concatenate([I2, I2[:, ::-1] + len(X)])))
        return out
    return dict(_glb(pid, [nivel(7, 2, 8), nivel(4, 2, 0)], lod=14, surface='grass'), notes='Pita de 2,2 m de ancho y 1,25 m de alto. Sin colisión: va en parterres y laderas.')


def tronco(pid='mp_tronco_playa'):
    """Madera de deriva: dos troncos a ras de arena y otro cruzado encima, con muñones. Es cobertura: 3,4 × 0,9 × 1,0 m exactos."""
    rng = np.random.default_rng(251)
    L, A, H = 3.4, .9, 1.02

    def tubo(C, r, sem, na, v0):
        az = np.random.default_rng(sem)
        C, r = np.asarray(C, float), np.asarray(r, float)
        t = u_(np.gradient(C, axis=0))
        x = u_(np.cross(t, (0, 1, 0)))
        y = np.cross(x, t)
        an = np.arange(na + 1) * 2 * np.pi / na
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        f = az.uniform(0, 6.28, 6)
        tor = an[None] + .35 * s[:, None]                  # el grano retorcido del pino
        rr = r[:, None] * (1 + .07 * np.sin(tor * 2 + f[0]) + .06 * np.sin(tor * 3 + f[1] + s[:, None]) + .035 * np.sin(tor * 7 + f[2]) + .05 * np.sin(s[:, None] * 2.3 + f[3]))
        D = np.cos(an)[None, :, None] * x[:, None] + np.sin(an)[None, :, None] * y[:, None]
        X = C[:, None] + D * rr[..., None]
        ida = np.abs(np.mod(an / np.pi * 2 + v0, 2) - 1)     # la veta va y vuelve: no hay costura
        i = np.arange(len(C) * (na + 1)).reshape(len(C), -1)
        I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
        # a lo largo también va y vuelve, dentro de la celda
        uu = np.abs(np.mod(s / 1.7 + v0 * .37, 2) - 1)
        T = uv('madera', np.repeat(uu[:, None], na + 1, 1), np.tile(ida, (len(C), 1)))
        X_, N_ = X.reshape(-1, 3), D.reshape(-1, 3)
        I = np.where(((np.cross(X_[I[:, 1]] - X_[I[:, 0]], X_[I[:, 2]] - X_[I[:, 0]]) * N_[I[:, 0]]).sum(1) < 0)[:, None], I[:, ::-1], I)
        out = [(X_, N_, T.reshape(-1, 2), I)]
        for e, sg in ((0, -1), (-1, 1)):                   # testas: partidas hace mucho y rodadas por el mar, casi romas
            c = C[e] + t[e] * sg * r[e] * .16
            m = C[e] + (X[e, :-1] - C[e]) * .62 + t[e] * sg * (az.uniform(.04, .17, na) * r[e])[:, None]
            V = np.concatenate([X[e, :-1], m, c[None]])
            J = []
            for j in range(na):
                k = (j + 1) % na
                J += [(j, k, na + k), (j, na + k, na + j), (na + j, na + k, 2 * na)]
            J = np.array(J)
            J = np.where(((np.cross(V[J[:, 1]] - V[J[:, 0]], V[J[:, 2]] - V[J[:, 0]]) @ (t[e] * sg)) < 0)[:, None], J[:, ::-1], J)
            N = u_(R.normales(V, J) + .35 * t[e] * sg)
            q = (V - C[e]) / (r[e] * 2.4)                  # la testa no tiene veta a lo largo: un trozo pequeño de la celda, a la misma escala en los dos sentidos
            out.append((V, N, uv('madera', np.clip(.5 + .16 * (q @ x[e]), 0, 1), np.clip(.5 + .22 * (q @ y[e]), 0, 1)), J))
        return out

    def monton(k, na):
        z = np.linspace(-1, 1, k)
        h = L / 2 - .05
        ps = []
        ps += tubo(np.stack([.20 + .035 * np.sin(z * 2.1), .205 + .02 * np.cos(z * 3), z * h], 1), np.interp(z, (-1, -.7, .6, 1), (.29, .255, .215, .20)), 1, na, .1)
        ps += tubo(np.stack([-.235 + .03 * np.sin(z * 1.7 + 1), .165 + .02 * np.sin(z * 2), z * h * .93 + .08], 1), np.interp(z, (-1, .5, 1), (.185, .215, .24)), 2, na, .5)
        ps += tubo(np.stack([-.02 + .06 * z, .685 + .012 * np.cos(z * 2.6) - .012 * z, z * h * .985 - .02], 1), np.interp(z, (-1, 0, .8, 1), (.262, .258, .272, .285)), 3, na, .8)
        for (x, y, zz), d, l, r in (((.30, .30, -.55), (.55, .5, -.3), .24, .05), ((-.15, .74, .42), (-.7, .25, .35), .26, .05), ((.10, .78, -.75), (.7, .30, -.3), .22, .042), ((-.34, .25, .9), (-.7, .35, .2), .18, .045)):
            d = u_(np.array(d, float))
            s = np.linspace(-.05, l, max(3, k // 4))
            ps += tubo(np.array((x, y, zz)) + d * s[:, None], np.linspace(r, r * .62, len(s)), int(zz * 100) + 200, max(5, na // 2), .3)
        return ps
    LT = [monton(17, 14), monton(7, 7)]
    # medida exacta sobre el suelo, la misma transformación en los dos niveles
    X = np.concatenate([p[0] for p in LT[0]])
    a = X[X[:, 1] > .02]
    lo, hi = a.min(0), a.max(0)
    k = np.array((A / (hi[0] - lo[0]), H / hi[1], L / (hi[2] - lo[2])))
    c = np.array(((lo[0] + hi[0]) / 2, 0, (lo[2] + hi[2]) / 2))
    niv = []
    for ps in LT:
        out = []
        for V, N, T, I in ps:
            W = (V - c) * k
            oc = np.clip(.42 + .75 * W[:, 1:2] + .55 * np.abs(W[:, :1]), .35, 1) * np.where((np.abs(W[:, :1]) < .22) & (W[:, 1:2] < .5), .55, 1)
            out.append((W, N, T, np.repeat(oc, 3, 1), I))
        niv.append(out)
    o = np.cumsum([0] + [len(p[0]) for p in niv[1]])
    V, I = np.concatenate([p[0] for p in niv[1]]) * (1.02, 1.015, 1.0), np.concatenate([p[4] + b for p, b in zip(niv[1], o)])
    e = _glb(pid, niv, col=(V, I), lod=24, surface='wood')
    d = R.a_triangulos(np.concatenate([p[0] for p in niv[0]])[::5], V, I)
    print(f'    COL–visible: media {d.mean() * 100:.1f} cm, máx. {d.max() * 100:.1f} cm')
    return dict(e, notes='Tres troncos de deriva apilados. Medida exacta: 3,4 m (Z) × 0,9 × 1,0. COL = lo que se ve.')


MODELOS = {**{f'mp_pino_0{k}': pino for k in (3, 4, 5)}, 'mp_matorral_01': matorral, 'mp_matorral_02': matorral, 'mp_palmito_01': palmito, 'mp_colgante_01': colgante, 'mp_colgante_02': colgante,
           'mp_cantos_01': cantos, 'mp_conchas_01': conchas, 'mp_posidonia_01': posidonia, 'mp_pita_01': pita, 'mp_tronco_playa': tronco}

def corteza_suave():
    """La corteza de la costa tiene las placas casi blancas y las grietas casi negras: al sol de la mañana parecía piel de jirafa. Aquí, el mismo dibujo con la mitad de contraste y más pardo.
    Solo cambia el color (1536²); el relieve y la rugosidad siguen siendo los de la costa. En los GLB se cambia el nombre de la imagen, sin tocar la malla."""
    import json
    import struct
    from PIL import Image
    origen = next(d for d in (P.SALIDA, R.RAIZ + '/public/assets/env/props') if os.path.exists(f'{d}/mp_costa_corteza_color.webp'))
    c = np.asarray(Image.open(f'{origen}/mp_costa_corteza_color.webp').convert('RGB').resize((1536, 1536), Image.LANCZOS)).astype(np.float32)
    l = c @ np.array((.3, .59, .11), np.float32)
    n = 112 + (l - 120) * .56
    c = (c * .7 + l[..., None] * .3) * (n / np.maximum(l, 24))[..., None] * np.array((1.05, 1.0, .93))
    f = os.path.join(P.SALIDA, 'mp_calas_corteza_color.webp')
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(f + '.tmp~', 'WEBP', quality=80, method=6)
    os.replace(f + '.tmp~', f)
    print(f'mp_calas_corteza_color.webp: {os.path.getsize(f) / 1024:.0f} KB')
    for i in (3, 4, 5):
        g = os.path.join(P.SALIDA, f'mp_pino_0{i}.glb')
        if not os.path.exists(g):
            continue
        b = open(g, 'rb').read()
        n, = struct.unpack('<I', b[12:16])
        j = json.loads(b[20:20 + n])
        for q in j['images']:
            if q['uri'] == 'mp_costa_corteza_color.webp':
                q['uri'], q['name'] = 'mp_calas_corteza_color.webp', 'mp_calas_corteza_color'
        for q in j['materials']:
            if q['name'] == 'mp_costa_corteza':
                q['name'] = 'mp_calas_corteza'
        t = json.dumps(j, ensure_ascii=False, separators=(',', ':')).encode()
        t += b' ' * (-len(t) % 4)
        resto = b[20 + n:]
        with open(g + '.tmp~', 'wb') as s:
            s.write(struct.pack('<4sIIII', b'glTF', 2, 20 + len(t) + len(resto), len(t), 0x4E4F534A) + t + resto)
        os.replace(g + '.tmp~', g)


if __name__ == '__main__':
    que, *ids = sys.argv[1:] or ['modelos']
    if que == 'hoja':
        hoja()
    elif que == 'corteza':
        corteza_suave()
    else:
        R.ficha([MODELOS[i](i) for i in (ids or MODELOS)])
        corteza_suave()
