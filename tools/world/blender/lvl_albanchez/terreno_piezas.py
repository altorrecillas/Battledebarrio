"""Piezas del suelo del pueblo: muros y tapias, escalinata, mesetas de las puertas, rejillas, tapas, mortero al pie de las casas y
lo que hay en los patios. Las usa terreno.py; S es su objeto Suelo."""
import dataclasses
import math

import numpy as np

from . import base as b

# tapas de registro que se ven en las fotos (posición a ojo desde la cámara de cada foto): x, z, radio, dibujo
TAPAS = [(-26.3, -3.6, .30, 'aros'), (-12.1, -41.1, .30, 'losange'), (-19.4, -65.0, .30, 'aros'), (4.6, 45.6, .30, 'losange'), (8.0, 49.2, .30, 'aros'),
         (14.5, 90.3, .30, 'aros'), (21.0, 91.0, .30, 'losange'), (52.6, 57.9, .30, 'aros'), (47.4, 58.8, .30, 'losange'), (-2.6, -20.3, .30, 'aros')]
ARQUETAS = [(-48.7, 99.2, .50, .70)]
# rejillas de desagüe de lado a lado: tramo, s, largo (None = casi todo el ancho)
REJILLAS = [('cuesta', 30.0, None), ('iglesia', 17.0, None), ('garcia', 60.0, None), ('juan_franco', 36.0, None), ('san_gil', 6.0, None),
            ('parba', 74.0, None), ('virgen', 40.0, None), ('andalucia', 12.0, None), ('puerta_vera', 60.0, None), ('san_fernando', 62.0, None)]

RECORTES = {'contencion_era_baja_era_84': 1.4}         # metros que se quitan del final
# muros como se ven en la foto 016 (estilo.json > muros_medidos) o como los de al lado: {id: (pretil, remate)}. None: ese muro no existe
MEDIDOS = {'tapia_patio_2572520WG7227S_patio_2772509WG7227S_19': (0.05, 'murete'),   # solo contiene el bancal: por arriba no asoma
           'tapia_virgen_rampa_patio_2572520WG7227S_23': (0.78, 'malla'), 'tapia_aparcamiento_patio_2572520WG7227S_22': (0.78, 'malla'),
           'tapia_virgen_rampa_patio_2772509WG7227S_21': (0.14, 'barandilla'), 'tapia_patio_2772509WG7227S_patio_2772508WG7227S_20': (0.14, 'barandilla'),
           'tapia_virgen_patio_2772508WG7227S_139': (0.14, 'barandilla'),
           'tapia_patio_2873102WG7227S_aparcamiento_25': (0.85, 'murete')}      # era una lápida de 2 m entre dos muretes
CAL = (1.0, 1.0, 1.0)
BAJAS = ('patio', 'campo', 'barranco', 'bancal', 'tierra', 'talud', 'jardin')


# ------------------------------------------------------------------------------------------------ geometría
def aligera(P, tol):
    """Douglas-Peucker en cualquier dimensión; tol por coordenada."""
    P = np.asarray(P, float) / np.asarray(tol)
    keep, pila = {0, len(P) - 1}, [(0, len(P) - 1)]
    while pila:
        i, j = pila.pop()
        if j - i < 2:
            continue
        d = P[j] - P[i]
        t = np.clip(((P[i + 1:j] - P[i]) @ d) / max(1e-12, d @ d), 0, 1)
        q = np.linalg.norm(P[i + 1:j] - P[i] - t[:, None] * d, axis=1)
        k = int(np.argmax(q))
        if q[k] > 1:
            keep.add(i + 1 + k)
            pila += [(i, i + 1 + k), (i + 1 + k, j)]
    return sorted(keep)


def barre(B, mat, eje, perfil, y, tinte, modo='vc'):
    """Moldura a lo largo de un eje en planta: perfil = [(d, h)] de la cara baja a la alta pasando por arriba (d hacia (dz, -dx))."""
    L = [0.0]
    for a, c in zip(eje, eje[1:]):
        L.append(L[-1] + math.dist(a, c))
    w = 0.0
    for (d0, h0), (d1, h1) in zip(perfil, perfil[1:]):
        k = math.hypot(d1 - d0, h1 - h0)
        p, q = b.desplaza(eje, d0), b.desplaza(eje, d1)
        pts = [(x, v + h0, z) for (x, z), v in zip(p, y)] + [(x, v + h1, z) for (x, z), v in zip(q, y)]
        uv = [(-s, w) for s in L] + [(-s, w + k) for s in L]
        n = len(eje)
        b.malla(B, mat, pts, [(i + 1, i, n + i, n + i + 1) for i in range(n - 1)], uv, tinte, modo)
        w += k


def disco(B, mat, c, n, r0, r1, seg, tinte, alza, uv0=(0, 0), r=None, ondas=0.0):
    """Corona plana (r0 < r1) o disco (r0 = 0) apoyado en un plano de normal n."""
    n = np.asarray(n) / np.linalg.norm(n)
    u = np.cross((0, 0, 1.0), n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    c = np.asarray(c, float) + n * alza
    g = [2 * math.pi * i / seg for i in range(seg)]
    f = [1 + (r.uniform(-ondas, ondas) if r else 0) for _ in g]
    ex = [c + (u * math.cos(t) + v * math.sin(t)) * r1 * k for t, k in zip(g, f)]
    ue = [(uv0[0] + r1 * math.cos(t), uv0[1] + r1 * math.sin(t)) for t in g]
    if r0 <= 0:
        pts, tr = [c, *ex], [(0, 1 + (i + 1) % seg, 1 + i) for i in range(seg)]
        uv = [uv0, *ue]
    else:
        ii = [c + (u * math.cos(t) + v * math.sin(t)) * r0 for t in g]
        pts = [*ii, *ex]
        uv = [(uv0[0] + r0 * math.cos(t), uv0[1] + r0 * math.sin(t)) for t in g] + ue
        tr = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    pts = [tuple(map(float, p)) for p in pts]
    # orientación: hacia n
    a, bb, cc = (np.array(pts[i]) for i in tr[0][:3])
    if np.dot(np.cross(bb - a, cc - a), n) < 0:
        tr = [t[::-1] for t in tr]
    b.malla(B, mat, pts, tr, uv, tinte, 'vc')


def cajon(B, mat, o, u, v, n, tam, tinte):
    """Caja apoyada en un plano: centro o de la base, ejes u, v, n (unitarios), tamaño (a, b, alto); sin cara de abajo."""
    o, u, v, n = (np.asarray(q, float) for q in (o, u, v, n))
    a, c, h = tam[0] / 2, tam[1] / 2, tam[2]
    P = [o + u * (sa * a) + v * (sb * c) + n * k for k in (0, h) for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    F = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if np.dot(np.cross(u, v), n) < 0:
        F = [f[::-1] for f in F]
    pts, tr, uv = [], [], []
    for f in F:
        k = len(pts)
        pts += [tuple(map(float, P[i])) for i in f]
        e = np.linalg.norm(P[f[1]] - P[f[0]]), np.linalg.norm(P[f[2]] - P[f[1]])
        uv += [(0, 0), (e[0], 0), (e[0], e[1]), (0, e[1])]
        tr.append((k, k + 1, k + 2, k + 3))
    b.malla(B, mat, pts, tr, uv, tinte, 'vc')


# ------------------------------------------------------------------------------------------------ muros
def _acabado(m, ta, tb, r):
    """(material, tinte, albardilla) según dónde está el muro."""
    aldea = m.tipo == 'tapia' or m.calle in ('cuesta', 'era', 'juan_franco', 'plaza', 'san_gil', 'san_fernando', 'parba', 'virgen', 'garcia', 'norte', 'naranjo',
                                             'sin_salida', 'puerta_vera', 'piedra', 'san_juan', 'real', 'centro', 'central', 'molina', 'andalucia', 'iglesia')
    k = r.random()
    if m.calle == 'carretera':                       # pretil blanco de carretera
        return 'alb_cal', (0.94, 0.92, 0.89), 'cal'
    if 'graderio' in (m.abajo or '') + (m.arriba or '') and m.pretil < .4:
        return 'alb_bancal', CAL, 'piedra'
    if m.calle in ('huerta', 'rambla', 'fuente') and m.tipo != 'tapia':
        if m.remate == 'barandilla':                 # muro blanco de la Huerta: cal amarillenta, baranda negra encima
            return 'alb_cal_vieja', (1.0, 0.96, 0.87), 'cal'
        if m.pretil > 0.4:
            return ('alb_cal', (0.97, 0.97, 0.95), 'cal') if k < .6 else ('alb_mamposteria_cal', CAL, 'cemento')
        return ('alb_esquisto', CAL, 'piedra') if k < .55 else ('alb_bancal', CAL, 'piedra')
    if ta in ('campo', 'barranco') and tb in ('campo', 'barranco'):
        return 'alb_esquisto', CAL, 'piedra'
    if aldea:
        mat = 'alb_cal' if k < .5 else 'alb_cal_vieja' if k < .8 else 'alb_mamposteria_cal'
        t = r.choice([(1, 1, 1), (1, 1, 1), (.98, .97, .94), (.95, .95, .94), (1, .97, .91)])
        cap = r.choices(['cal', 'cemento', 'rasilla'], (55, 27, 18))[0] if m.tipo == 'tapia' else 'cal' if r.random() < .6 else 'cemento'
        return mat, t, cap
    return 'alb_mamposteria_cal', (0.93, 0.9, 0.86), 'cemento'


def muros(S, caja, lejos):
    """Dibuja datos.muros() menos los que tocan una zona reservada por otro módulo. Deja en S.muros lo dibujado."""
    B, D = S.B, S.D
    S.muros, S.cara_muro = [], []
    ids = {z.id: z for z in D.zonas_suelo(campo=True)}
    for m in D.muros():
        if m.tipo == 'tapia' and any((q or '').startswith(('libre', 'campo')) for q in (m.abajo, m.arriba)) and any(q in ids and ids[q].area > 400 for q in (m.abajo, m.arriba) if q and q.startswith('patio')):
            continue                                 # lindes de campo: en la ortofoto no hay tapia
        if m.abajo in S.reservadas or m.arriba in S.reservadas or S.cedido(m):
            continue
        if m.id in MEDIDOS:
            if MEDIDOS[m.id] is None:
                continue
            q = MEDIDOS[m.id]
            m = dataclasses.replace(m, coronacion=[(*c[:2], c[2] - m.pretil + q[0]) for c in m.coronacion], pretil=q[0], remate=q[1])
        P = [(p[0], p[1], p[2], c[2]) for p, c in zip(m.pie, m.coronacion)]
        if m.calle == 'era':
            P = [(*S.aparta(p[0], p[1]), p[2], p[3]) for p in P]
        if m.id in RECORTES:                         # el final del muro, donde ya no hay desnivel, estrechaba el paso
            L, k = 0.0, len(P)
            while k > 2 and L < RECORTES[m.id]:
                k -= 1
                L += math.dist(P[k][:2], P[k - 1][:2])
            P = P[:k]
        run = []
        for p in P + [None]:
            if p is not None and lejos[0] < p[0] < lejos[2] and lejos[1] < p[1] < lejos[3]:
                run.append(p)
                continue
            if len(run) > 1:
                _tramo(S, m, run, ids, caja)
            run = []


def _tramo(S, m, P, ids, caja):
    B, D = S.B, S.D
    r = b.azar('muro', m.id)
    za, zb = ids.get(m.abajo), ids.get(m.arriba)
    ta, tb = za.tipo if za else None, zb.tipo if zb else None
    ca, cb = ta not in BAJAS and ta is not None, tb not in BAJAS and tb is not None
    k = aligera(P, (.03, .03, .05, .05))
    P = [P[i] for i in k]
    eje = [(p[0], p[1]) for p in P]
    g = m.grosor
    if ca == cb and not ca:
        d0, d1 = g / 2, -g / 2
    elif cb and not ca:
        d0, d1 = g, 0.0
    else:
        d0, d1 = 0.0, -g
    S.cara_muro.append((eje, d0, d1))
    zc = m.tipo == 'carretera'
    if zc:                                           # muro ataluzado: las dos líneas no coinciden en planta
        _muro_carretera(S, m)
        return
    baja, alta = b.desplaza(eje, d0), b.desplaza(eje, d1)
    A = np.array(alta)
    ya = np.array(D.altura_zona(m.arriba, A[:, 0], A[:, 1])) if zb is not None else np.array([p[3] for p in P])
    Q = np.array(baja)
    yb = np.minimum(np.array(D.altura_zona(m.abajo, Q[:, 0], Q[:, 1])) if za is not None and d0 > 0 else np.array([p[2] for p in P]), [p[2] for p in P])
    sobre = 0.12 if m.remate == 'barandilla' else 0.05
    top = np.maximum(np.array([p[3] for p in P]), ya + sobre if m.pretil < 0.1 else -99.0)
    if m.tipo == 'contencion' and m.pretil < 0.1:                  # ya puede ir muy por encima si la zona alta sube detrás
        top = np.minimum(top, np.array([p[3] for p in P]) + 0.35)
    asoma = top - np.minimum(ya, yb)                               # puntas donde el muro ya no levanta: solo quedaba la albardilla tirada en el suelo
    i0, i1 = 0, len(P) - 1
    while i0 < i1 and asoma[i0] < .16:
        i0 += 1
    while i1 > i0 and asoma[i1] < .16:
        i1 -= 1
    if i1 - i0 < 1:
        S.cara_muro.pop()
        return
    if i0 or i1 < len(P) - 1:
        S.cara_muro.pop()
        return _tramo(S, m, P[i0:i1 + 1], ids, caja)
    mat, t, cap = _acabado(m, ta, tb, r)
    dentro = b.dentro_anillos([[(caja[0], caja[1]), (caja[2], caja[1]), (caja[2], caja[3]), (caja[0], caja[3])]], *[np.array([v]) for v in eje[len(eje) // 2]])[0]
    fino = dentro
    canto = {'cal': 0.05, 'cemento': 0.06, 'rasilla': 0.035, 'piedra': 0.05}[cap]
    vuelo = {'cal': 0.0, 'cemento': 0.03, 'rasilla': 0.035, 'piedra': 0.0}[cap]
    top = top - canto
    ab = lambda p, h: [(x, float(v), z) for (x, z), v in zip(p, h)]  # noqa: E731
    modo = lambda calle: 'lm' if calle and dentro else 'vc'  # noqa: E731
    pared = 'dirt' if mat == 'alb_esquisto' else 'plaster'
    b.cinta(B, mat, ab(baja, yb - .35)[::-1], ab(baja, top)[::-1], t, modo(ca), colision=pared)
    if (top + canto - ya).max() > 0.02:
        b.cinta(B, mat, ab(alta, ya - .35), ab(alta, top), t, modo(cb), colision=pared)
    for i, s in ((0, 1), (-1, -1)):                  # testas
        p, q = (baja[i], alta[i]) if s > 0 else (alta[i], baja[i])
        y0 = float(min(yb[i], ya[i])) - .35
        b.cinta(B, mat, [(p[0], y0, p[1]), (q[0], y0, q[1])], [(p[0], float(top[i]), p[1]), (q[0], float(top[i]), q[1])], t, 'vc', colision=pared)
    # coronación
    if cap == 'cal':
        perf = [(d0, 0), (d0 - .012, canto * .7), (d0 - .045, canto), (d1 + .045, canto), (d1 + .012, canto * .7), (d1, 0)]
        mt, tt = mat, t
    elif cap == 'piedra':
        perf = [(d0, 0), (d0 - .03, canto), (d1 + .03, canto), (d1, 0)]
        mt, tt = mat, t
    else:
        a0, a1 = d0 + vuelo, d1 - vuelo
        perf = [(d0, 0), (a0, 0), (a0, canto), (a1, canto), (a1, 0), (d1, 0)]
        mt, tt = ('concrete', (.72, .78, 1.0)) if cap == 'cemento' else ('alb_ladrillo', (1, 1, 1))
        if not vuelo:
            perf = perf[1:-1]
    if not fino:
        perf = [(d0, 0), (d1, 0)]
    barre(B, mt, eje, perf, top.tolist(), tt)
    pts = ab(baja, top + canto) + ab(alta, top + canto)
    n = len(eje)
    b.col_tris(B, pts, [q for i in range(n - 1) for q in ((i + 1, i, n + i), (i + 1, n + i, n + i + 1))], 'concrete')
    if fino and vuelo and n > 1:                     # testas de la albardilla
        for i, s in ((0, 1), (-1, -1)):
            p, q = b.desplaza(eje, d0 + vuelo)[i], b.desplaza(eje, d1 - vuelo)[i]
            if s < 0:
                p, q = q, p
            b.cinta(B, mt, [(p[0], float(top[i]), p[1]), (q[0], float(top[i]), q[1])], [(p[0], float(top[i]) + canto, p[1]), (q[0], float(top[i]) + canto, q[1])], tt, 'vc')
    if m.remate == 'barandilla':
        c = b.desplaza(eje, (d0 + d1) / 2)
        cerca = m.calle in ('plaza', 'era', 'cuesta', 'norte') or (m.arriba or '').startswith('huerta_alta')
        b.baranda(B, [(x, float(v) + canto, z) for (x, z), v in zip(c, top)], alto=1.0, barrotes=bool(cerca and dentro), postes=1.6 if cerca else 2.2,
                  color=b.HIERRO)
        if not (cerca and dentro):
            B.tube('iron', [(x, float(v) + canto + .55, z) for (x, z), v in zip(c, top)], .018, seg=6, color=b.HIERRO)
    if m.remate == 'malla':                          # malla de gallinero con postes de tubo (016): se ve a través, no se pasa
        c = b.desplaza(eje, (d0 + d1) / 2)
        L = [(x, float(v) + canto, z) for (x, z), v in zip(c, top)]
        for h in (.02, .45, .88):
            B.tube('steel', [(x, y + h, z) for x, y, z in L], .004, seg=3, color=(.34, .34, .33, 1), smooth=False)
        for (p, q) in zip(L, L[1:]):
            n_ = max(1, int(math.dist(p, q) / .16 + .5))
            for k in range(n_):                      # rombos de alambre: dos diagonales por paso
                a_, c_ = ([p[j] + (q[j] - p[j]) * t for j in range(3)] for t in (k / n_, (k + 1) / n_))
                for u, w in ((0, .88), (.88, 0)):
                    B.tube('steel', [(a_[0], a_[1] + u, a_[2]), (c_[0], c_[1] + w, c_[2])], .0022, seg=3, color=(.36, .36, .35, 1), smooth=False)
            k = max(1, int(math.dist(p, q) / 2.5 + .5))
            for j in range(k + 1):
                a_ = [p[i] + (q[i] - p[i]) * j / k for i in range(3)]
                B.tube('steel', [(a_[0], a_[1] - .1, a_[2]), (a_[0], a_[1] + .95, a_[2])], .022, seg=5, color=(.30, .31, .32, 1), smooth=False)
            b.col_tris(B, [p, q, (q[0], q[1] + 1.5, q[2]), (p[0], p[1] + 1.5, p[2])], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'metal')
    S.muros.append(dict(id=m.id, eje=eje, d0=d0, d1=d1, top=(top + canto).tolist(), ya=ya.tolist(), yb=yb.tolist(), m=m, ta=ta, tb=tb))


def _muro_carretera(S, m):
    """El gran muro bajo el graderío (fotos 040, 013 y 055): mampostería con bandas de hormigón ancladas hasta la esquina y, desde ahí,
    mortero proyectado pardo; remate corrido de piedra y barandilla negra."""
    from .terreno import emite, ruido
    B = S.B
    if len(m.pie) != len(m.coronacion):
        return
    F, C = (np.array([(p[0], p[2], p[1]) for p in q], float) for q in (m.pie, m.coronacion))      # x, y, z
    fuera = (F - C).mean(0)
    a = C[-1] - C[0]
    if a[0] * fuera[2] - a[2] * fuera[0] < 0:         # de izquierda a derecha visto desde la carretera
        F, C = F[::-1], C[::-1]
    L = np.concatenate(([0], np.cumsum(np.hypot(*np.diff((F + C)[:, [0, 2]] / 2, axis=0).T))))
    esquina = None
    for i in range(1, len(L) - 1):                   # el quiebro más fuerte lejos de los extremos separa los dos paños
        d0, d1 = F[i] - F[max(0, i - 3)], F[min(len(F) - 1, i + 3)] - F[i]
        g = abs(math.atan2(d0[0] * d1[2] - d0[2] * d1[0], d0[0] * d1[0] + d0[2] * d1[2]))
        if 9 < L[i] < L[-1] - 9 and (esquina is None or g > esquina[0]):
            esquina = (g, L[i])
    esquina = esquina[1] if esquina else L[-1] * .4
    norte_izq = F[0, 2] < F[-1, 2]                    # la mampostería está en el lado del pueblo bajo (norte)
    n = int(L[-1] / .55) + 1
    s = np.linspace(0, L[-1], n)
    f, c = (np.stack([np.interp(s, L, q[:, k]) for k in range(3)], 1) for q in (F, C))
    f[:, 1] -= .3
    t = np.gradient(c + f, axis=0)
    t[:, 1] = 0
    t /= np.linalg.norm(t, axis=1)[:, None]
    nh = np.stack([-t[:, 2], np.zeros(n), t[:, 0]], 1)            # hacia la carretera
    if (nh * fuera).sum() < 0:
        nh = -nh
    alto = np.linalg.norm(c - f, axis=1)
    m_ = 1 + int(alto.max() / .5)
    v = np.linspace(0, 1, m_)
    piedra = (s < esquina) if norte_izq else (s > L[-1] - (L[-1] - esquina))
    P = (f[:, None] * (1 - v[None, :, None]) + c[:, None] * v[None, :, None])
    su, hv = np.repeat(s, m_), (alto[:, None] * v[None]).ravel()
    pied = np.repeat(piedra, m_)
    bulto = np.where(pied, .05 * (ruido(su, hv, 1.3, 31) - .5), .16 * (ruido(su, hv, 2.6, 32) - .5) + .05 * (ruido(su, hv, .8, 33) - .5))
    bulto *= np.clip(np.minimum(np.tile(v, n), 1 - np.tile(v, n)) * 8, 0, 1)
    P = P.reshape(-1, 3) + np.repeat(nh, m_, 0) * bulto[:, None]
    k = np.arange((n - 1) * m_).reshape(n - 1, m_)[:, :-1].ravel()
    T = np.concatenate([np.stack([k, k + m_, k + m_ + 1], 1), np.stack([k, k + m_ + 1, k + 1], 1)])
    e1, e2 = P[T[0, 1]] - P[T[0, 0]], P[T[0, 2]] - P[T[0, 0]]
    if np.cross(e1, e2) @ nh[0] < 0:
        T = T[:, ::-1]
    N = np.zeros_like(P)
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    for q in range(3):
        np.add.at(N, T[:, q], g)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    # la textura del mortero repite cada 3-4 m y en un paño de 40 se notaba: se agranda y se tuerce a manchas anchas
    UVm = np.stack([su * .58 + 1.6 * ruido(su, hv, 7.0, 41), hv * .58 + 1.1 * ruido(su, hv, 5.0, 42)], 1)
    UV = np.stack([su, hv], 1)
    cara = piedra[(T[:, 0] // m_).clip(0, n - 1)] & piedra[(T.max(1) // m_).clip(0, n - 1)]
    baja = np.clip(1 - hv / 1.6, 0, 1)
    for es, mat in ((True, 'alb_bancal'), (False, 'alb_cemento')):
        T2 = T[cara == es]
        if not len(T2):
            continue
        us, inv = np.unique(T2, return_inverse=True)
        if es:
            col = (.80 + .30 * ruido(su, hv, 2.2, 34) - .22 * baja)[:, None] * np.array([1.0, .93, .80])
        else:                                          # pardo, con fajas claras tendidas y chorreones
            faja = np.clip(ruido(su * .28, hv * 2.2, 1.0, 35) * 1.9 - .95, 0, 1)
            chorro = np.clip(ruido(su * 2.0, hv * .22, 1.0, 36) * 1.8 - .9, 0, 1)
            col = (.74 + .26 * ruido(su, hv, 3.0, 37) - .12 * baja)[:, None] * np.array([.86, .735, .56])
            col = col + (np.array([1.0, .93, .78]) - col) * (.55 * faja)[:, None]
            col = col * (1 - .28 * chorro)[:, None]
        emite(B, mat, 'lm', P[us], inv.reshape(T2.shape), (UV if es else UVm)[us], np.clip(col[us], 0, 1), N[us])
    # colisión: dos filas de paños
    r = list(range(0, n, 3)) + ([n - 1] if (n - 1) % 3 else [])
    pts = [tuple(q[i]) for i in r for q in (f, c)]
    b.col_tris(B, pts, [x for i in range(len(r) - 1) for x in ((2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1), (2 * i + 3, 2 * i + 2, 2 * i), (2 * i + 1, 2 * i + 3, 2 * i))], 'concrete')

    def en(x, h, w=0.0):                               # punto de la cara: metros a lo largo, fracción de altura, saliente
        q = np.array([np.interp(x, s, f[:, j]) * (1 - h) + np.interp(x, s, c[:, j]) * h for j in range(3)])
        return q + np.array([np.interp(x, s, nh[:, j]) for j in range(3)]) * w

    # bandas de hormigón con sus anclajes
    H = float(alto.mean())
    r = b.azar('bandas del muro')
    x0, x1 = (0.0, esquina) if norte_izq else (esquina, L[-1])
    k = int((x1 - x0 - 1.0) / 2.05)
    gris = b.hexa('#c4bfb6', (.33, .3088, .2701))
    herrumbre = b.hexa('#6d6a64', (.5, .5, .5))
    for i in range(k):
        x = x0 + (x1 - x0 - (k - 1) * 2.05) / 2 + i * 2.05
        tn = np.array([np.interp(x, s, t[:, j]) for j in range(3)])
        tope = 1 - .42 / H
        A = [en(x, h) + tn * u for h in (0, tope) for u in (-.18, .18)]
        w = en(x, .5, 1) - en(x, .5)
        q = [A[0] - w * .06, A[0] + tn * .02 + w * .13, A[1] - tn * .02 + w * .13, A[1] - w * .06, A[2] - w * .06, A[2] + tn * .02 + w * .13, A[3] - tn * .02 + w * .13, A[3] - w * .06]
        q = [tuple(map(float, p)) for p in q]
        h = H * tope
        caras = [((0, 1, 5, 4), .16), ((1, 2, 6, 5), .32), ((2, 3, 7, 6), .16), ((4, 5, 6, 7), 0)]
        o = 1 if np.cross(np.subtract(q[2], q[1]), np.subtract(q[6], q[1])) @ w > 0 else -1
        for (ii, an) in caras:
            uv = [(x + 7 * i, 0), (x + 7 * i + (an or .32), 0), (x + 7 * i + (an or .32), h if an else .16), (x + 7 * i, h if an else .16)]
            b.malla(B, 'alb_hormigon', [q[j] for j in ii], [(0, 1, 2, 3)[::o]], uv, gris, 'lm' if an == .32 else 'vc')
        yy = .55 + r.uniform(0, .5)
        while yy < h - .4:
            p = en(x, yy / H, .13)
            _placa(B, p, tn * o, w, herrumbre)
            yy += r.uniform(2.05, 2.4)
    for i in range(int((x1 - x0) * H / 7)):            # mechinales
        p, w = en(r.uniform(x0 + .4, x1 - .4), r.uniform(.12, .8), -.05), en(x0 + 1, .5, 1) - en(x0 + 1, .5)
        B.cylinder('plastic', tuple(p), .035, .13, seg=7, color=(.32, .31, .30, 1), mode='vc', axis=tuple(w), caps=(False, True))
    # cable tendido con flecha y dos faroles de brazo
    for x in range(2, int(L[-1]) - 6, 6):
        B.tube('plastic', [tuple(en(x + 6 * u, .46 - .10 * u * (1 - u), .17)) for u in (0, .2, .4, .6, .8, 1)], .014, seg=4, color=(.05, .05, .05, 1), smooth=False)
    for x in (esquina + (1.2 if norte_izq else -1.2), esquina + (13.5 if norte_izq else -13.5)):
        p, w = en(x, .47, .12), en(x, .5, 1) - en(x, .5)
        S.ctx.prop('wall_lantern_01', float(p[0]), float(p[2]), math.atan2(w[0], w[2]), y=float(p[1]))
    # remate corrido de piedra y barandilla
    cc = [(float(q[0]), float(q[2])) for q in c]
    nn = [(float(q[0]), float(q[2])) for q in nh]
    off = lambda d: [(x + a * d, z + e * d) for (x, z), (a, e) in zip(cc, nn)]  # noqa: E731
    perf, y = [(.0, -.42), (.05, -.42), (.05, .10), (.02, .13), (-m.grosor, .13), (-m.grosor, -.35)], [float(q[1]) for q in c]
    w, L2 = 0.0, s.tolist()
    for (d0, h0), (d1, h1) in zip(perf, perf[1:]):
        p, q = off(d0), off(d1)
        k = math.hypot(d1 - d0, h1 - h0)
        pts = [(x, v_ + h0, z) for (x, z), v_ in zip(p, y)] + [(x, v_ + h1, z) for (x, z), v_ in zip(q, y)]
        b.malla(B, 'alb_bancal', pts, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], [(x, w) for x in L2] + [(x, w + k) for x in L2], (1.0, .98, .94, 1), 'vc')
        w += k
    pts = [(x, v_ + .13, z) for (x, z), v_ in zip(off(.05), y)] + [(x, v_ + .13, z) for (x, z), v_ in zip(off(-m.grosor), y)]
    b.col_tris(B, pts, [q for i in range(0, n - 1) for q in ((i, i + 1, n + i + 1), (i, n + i + 1, n + i))], 'concrete')
    linea = [(x, v_ + .13, z) for (x, z), v_ in zip(off(-m.grosor / 2), y)]
    b.baranda(B, linea[::3] + ([linea[-1]] if (n - 1) % 3 else []), alto=1.0, barrotes=True, postes=2.0, color=b.HIERRO)


def _placa(B, p, t, w, color):
    """Anclaje: placa cuadrada de 25 cm con su bulón."""
    t, w = t / np.linalg.norm(t), w / np.linalg.norm(w)
    u = np.cross(w, t)
    u = u if u[1] > 0 else -u
    q = [p + t * a * .125 + u * e * .125 + w * h for h in (-.01, .025) for a, e in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    q = [tuple(map(float, x)) for x in q]
    o = 1 if np.cross(np.subtract(q[5], q[4]), np.subtract(q[6], q[4])) @ w > 0 else -1
    for f in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        b.malla(B, 'steel', [q[i] for i in f], [(0, 1, 2, 3)[::o]], [(0, 0), (.25, 0), (.25, .25), (0, .25)], color, 'vc')
    B.cylinder('steel', tuple(map(float, p + w * .02)), .03, .035, seg=6, color=color, mode='vc', axis=tuple(map(float, w)))
    B.cylinder('steel', tuple(map(float, p + w * .02)), .016, .13, seg=6, color=color, mode='vc', axis=tuple(map(float, w)))


# ------------------------------------------------------------------------------------------------ pintura de la carretera
def pintura(S):
    """Líneas de borde y eje, cebreados y paso de peatones de datos.marcas_viales(), a ras del asfalto y gastados."""
    B, D = S.B, S.D
    asf = [q for q in S.zonas if q.mat == 'asphalt' and q.tipo == 'asfalto']
    if not asf:
        return
    blanco = np.array(b.hexa('#d8d6cf', (.6, .6, .6))[:3])
    r = b.azar('pintura')

    hechas = []                                      # centros de lo ya pintado: dos rayas no se cruzan

    def tira(I, J, celda=None, sola=False):
        """banda entre dos polilíneas en planta del mismo número de puntos."""
        I, J = np.asarray(I, float), np.asarray(J, float)
        A = np.concatenate([I, J])
        y = D.altura(A[:, 0], A[:, 1]) + .012
        n = len(I)
        a, c = I[1] - I[0], J[0] - I[0]
        o = 1 if a[1] * c[0] - a[0] * c[1] > 0 else -1
        k = float(r.uniform(.72, 1.0))
        L = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(I, axis=0).T))))
        w = float(np.hypot(*c))
        # donde la raya cruza un escalón entre dos calzadas quedaba en el aire, de una cota a otra
        m = np.array([(A[i] + A[i + 1] + A[n + i] + A[n + i + 1]) / 4 for i in range(n - 1)])
        ok = np.abs(D.altura(m[:, 0], m[:, 1]) + .012 - np.array([(y[i] + y[i + 1] + y[n + i] + y[n + i + 1]) / 4 for i in range(n - 1)])) < .04
        ok &= np.array([np.ptp([y[i], y[i + 1], y[n + i], y[n + i + 1]]) for i in range(n - 1)]) < .30 * np.maximum(.3, np.hypot(*np.diff(I, axis=0).T))
        if sola:                                     # líneas de borde: solo sobre el asfalto y sin pisar otra
            q = np.zeros(len(m), bool)
            for z in asf:
                q |= b.dentro_anillos(z.z.anillos, m[:, 0], m[:, 1])
            ok &= q
            if hechas:
                h = np.concatenate(hechas)
                ok &= np.hypot(m[:, None, 0] - h[None, :, 0], m[:, None, 1] - h[None, :, 1]).min(1) > .75
            hechas.append(m[ok])
        if not ok.any():
            return
        b.malla(B, 'paint', [(float(p[0]), float(h), float(p[1])) for p, h in zip(A, y)], [(i, i + 1, n + i + 1, n + i)[::o] for i in range(n - 1) if ok[i]],
                [(float(v), 0) for v in L] + [(float(v), w) for v in L], (*(blanco * k), 1), 'vc')

    # bordes y eje: hasta dónde llega el asfalto a cada lado
    h = np.arange(0, 6.6, .1)
    for tid, centro in (('carretera', True), ('huerta', False)):
        t = S.tramos.get(tid)
        if t is None:
            continue
        E = np.array(t.eje)[:, :2]
        E = E[(E[:, 0] > -112) & (E[:, 0] < 112) & (E[:, 1] > -142) & (E[:, 1] < 142)]
        k = np.exp(-.5 * (np.arange(-6, 7) / 3.0) ** 2)
        E = np.stack([np.convolve(np.pad(E[:, i], 6, mode='reflect', reflect_type='odd'), k / k.sum(), 'valid') for i in (0, 1)], 1)
        d = np.gradient(E, axis=0)
        d /= np.hypot(d[:, 0], d[:, 1])[:, None]
        lado = np.stack([d[:, 1], -d[:, 0]], 1)
        W = []
        for sg in (1, -1):
            Q = (E[:, None] + lado[:, None] * (sg * h)[None, :, None]).reshape(-1, 2)
            m = np.zeros(len(Q), bool)
            for z in asf:
                m |= b.dentro_anillos(z.z.anillos, Q[:, 0], Q[:, 1])
            m = m.reshape(len(E), len(h))
            W.append(np.where(m.all(1), 99.0, h[np.argmin(m, 1)]))
        for sg, w in zip((1, -1), W):
            ok = (w > 1.6) & (w < 6.2)
            i = 0
            while i < len(E):
                j = i
                while j + 1 < len(E) and ok[j + 1] and ok[i] and abs(w[j + 1] - w[j]) < .16:
                    j += 1
                if j - i > 9:
                    v = np.convolve(np.pad(w[i:j + 1], 3, mode='edge'), np.ones(7) / 7, 'valid') - .32
                    P = E[i:j + 1] + lado[i:j + 1] * (sg * v)[:, None]
                    tira(P + lado[i:j + 1] * .06, P - lado[i:j + 1] * .06, sola=True)
                i = j + 1
        if centro:
            i = 0
            while i < len(E) - 3:
                j = min(i + 2, len(E) - 1)
                if all(W[k][i] < 6.2 and W[k][i] > 1.6 for k in (0, 1)):
                    c = E[i:j + 1] + lado[i:j + 1] * ((W[0][i:j + 1] - W[1][i:j + 1]) / 2)[:, None]
                    if np.abs(np.diff(W[0][i:j + 1] - W[1][i:j + 1])).max() < .4:
                        tira(c + lado[i:j + 1] * .05, c - lado[i:j + 1] * .05)
                i += 6
    for z in S.zonas:                                 # aro blanco alrededor de la glorieta
        if z.id == 'glorieta_anillo':
            R = np.array(z.z.anillos[0], float)
            c = R.mean(0)
            u = (R - c) / np.hypot(*(R - c).T)[:, None]
            u = np.concatenate([u, u[:1]])
            R = np.concatenate([R, R[:1]])
            tira(R + u * .34, R + u * .19)
    for q in D.marcas_viales():
        R = np.array(q['anillo'], float)
        a = R[1:] - R[:-1]
        i = int(np.argmax(np.hypot(*a.T)))
        g = math.atan2(a[i, 1], a[i, 0])
        ceb = q['tipo'] == 'cebreado'
        ancho, paso = (.45, 1.35) if ceb else (q.get('ancho', .5), 1.0)
        if ceb:
            g += math.radians(50)
        else:                                         # las bandas del paso van a lo largo de la calzada
            g += math.pi / 2 * 0
        d, e = np.array([math.cos(g), math.sin(g)]), np.array([-math.sin(g), math.cos(g)])
        if not ceb:
            d, e = e, d
        E = np.concatenate([R, R[:1]])
        pe, pd = E @ e, E @ d

        def corta(o):
            x = [pd[k] + (o - pe[k]) / (pe[k + 1] - pe[k]) * (pd[k + 1] - pd[k]) for k in range(len(R)) if (pe[k] - o) * (pe[k + 1] - o) < 0]
            return (min(x), max(x)) if len(x) > 1 else None
        o = pe.min() + .25
        while o < pe.max() - ancho - .1:
            u, v = corta(o), corta(o + ancho)
            if u and v and max(u[1] - u[0], v[1] - v[0]) > .5:
                n = max(2, int((u[1] - u[0]) / .7) + 1)
                f = np.linspace(.0, 1, n)[:, None]
                tira(e * o + d * (u[0] * (1 - f) + u[1] * f), e * (o + ancho) + d * (v[0] * (1 - f) + v[1] * f))
            o += paso
        if ceb:
            for k in range(len(R)):
                p, c = E[k], E[k + 1]
                L = float(np.hypot(*(c - p)))
                n = max(2, int(L / .7) + 1)
                f = np.linspace(0, 1, n)[:, None]
                u = (c - p) / L
                w = np.array([-u[1], u[0]])
                w = w if (R.mean(0) - p) @ w > 0 else -w
                X = p * (1 - f) + c * f
                tira(X, X + w * .14)


def b_eje(eje, cor, d):
    return [(x, z, c[2]) for (x, z), c in zip(b.desplaza(eje, d), cor)]


def tapado_por_muro(S, P):
    """¿qué puntos (n, 2) quedan dentro o en la cara de un muro dibujado?"""
    out = np.zeros(len(P), bool)
    for eje, d0, d1 in S.cara_muro:
        a = np.array(eje)
        m = (P[:, 0] > a[:, 0].min() - .5) & (P[:, 0] < a[:, 0].max() + .5) & (P[:, 1] > a[:, 1].min() - .5) & (P[:, 1] < a[:, 1].max() + .5) & ~out
        if not m.any():
            continue
        q = P[m]
        p, d = a[:-1], np.diff(a, axis=0)
        L2 = np.maximum((d ** 2).sum(1), 1e-12)
        t = ((q[:, None, 0] - p[:, 0]) * d[:, 0] + (q[:, None, 1] - p[:, 1]) * d[:, 1]) / L2
        s = ((q[:, None, 0] - p[:, 0]) * d[:, 1] - (q[:, None, 1] - p[:, 1]) * d[:, 0]) / np.sqrt(L2)     # + hacia el lado bajo
        ok = ((t > -.02) & (t < 1.02) & (s < d0 + .03) & (s > d1 - .03)).any(1)
        out[np.nonzero(m)[0][ok]] = True
    return out


# ------------------------------------------------------------------------------------------------ escalinata
def escalinata(S):
    """Peldaño a peldaño: huella de adoquín con mamperlán de cemento y tabica enfoscada; se sube por una rampa invisible."""
    B, D = S.B, S.D
    for e in D.escaleras():
        if e.id in S.reservadas:
            continue
        pel = e.peldanos
        rampa = []
        fuera = lambda p, q, m: (p[0] + (p[0] - q[0]) / math.dist(p, q) * m, p[1] + (p[1] - q[1]) / math.dist(p, q) * m)  # noqa: E731
        y_ant = None
        for i, p in enumerate(pel):
            i0, d0, i1, d1 = map(tuple, (p.izq0, p.der0, p.izq1, p.der1))
            m = 0.12
            i0, d0 = fuera(i0, d0, m), fuera(d0, i0, m)
            i1, d1 = fuera(i1, d1, m), fuera(d1, i1, m)
            y = p.y
            if y_ant is None:                        # primera tabica: hasta el suelo de arriba
                y_ant = max(float(D.altura(*i0)), float(D.altura(*d0)), y + float(e.contrahuella) * .6)
                rampa.append((i0, d0, y_ant))
            h = math.dist(p.izq0, p.izq1), math.dist(p.der0, p.der1)
            # tabica en el borde de arriba, mirando cuesta abajo
            r = b.azar('peldaño', i)
            g = r.uniform(.86, 1.0)
            cen = (.93 * g, .93 * g, .95 * g)
            _cara_hacia(B, 'alb_cemento', d0, i0, y - .03, y_ant, (i1[0] - i0[0], i1[1] - i0[1]), cen)
            # mamperlán de 7 cm y huella
            f0 = 0.075 / max(.12, h[0])
            f1 = 0.075 / max(.12, h[1])
            j0 = (i1[0] + (i0[0] - i1[0]) * f0, i1[1] + (i0[1] - i1[1]) * f0)
            j1 = (d1[0] + (d0[0] - d1[0]) * f1, d1[1] + (d0[1] - d1[1]) * f1)
            _llano(B, 'alb_adoquin_rojo', (i0, d0, j1, j0), y, i0, d0, (.80 * g, .74 * g, .72 * g), 'lm')
            _llano(B, 'alb_cemento', (j0, j1, d1, i1), y, i0, d0, (.97 * g, .99 * g, 1.0), 'lm')
            rampa.append((i1, d1, y))
            y_ant = y
        u = pel[-1]                                  # al pie quedaban dos astillas sin suelo entre el último peldaño y la calle
        R = [tuple(map(float, q)) for q in (u.izq1, u.der1, u.der0, (-.33, -19.2), (-.75, -23.05))]
        b.tapa(B, 'alb_adoquin_rojo', [R], lambda x, z: D.altura_zona('cuesta', x, z) - .012, (.80, .66, .58, 1), 'vc')
        i1, d1 = fuera(tuple(u.izq1), tuple(u.der1), .12), fuera(tuple(u.der1), tuple(u.izq1), .12)
        _cara_hacia(B, 'alb_cemento', d1, i1, min(float(D.altura_zona('cuesta', *q)) for q in (i1, d1)) - .06, u.y, (i1[0] - u.izq0[0], i1[1] - u.izq0[1]), (.90, .90, .92))
        pts, tr = [], []
        for a, c, y in rampa:
            k = len(pts)
            pts += [(a[0], y + .005, a[1]), (c[0], y + .005, c[1])]
            if k:
                tr += [(k - 2, k - 1, k + 1), (k - 2, k + 1, k)]
        a, bb, c = (np.array(pts[i]) for i in tr[0])
        if np.cross(bb - a, c - a)[1] < 0:
            tr = [t[::-1] for t in tr]
        b.col_tris(B, pts, tr, 'concrete')


def _cara_hacia(B, mat, a, c, y0, y1, d, t, modo='vc'):
    """Rectángulo vertical entre a y c mirando hacia d."""
    n = (c[1] - a[1], -(c[0] - a[0]))
    if n[0] * d[0] + n[1] * d[1] < 0:                # (dz, -dx) es la normal exterior de a→c con c a la izquierda
        a, c = c, a
    L = math.dist(a, c)
    b.malla(B, mat, [(c[0], y0, c[1]), (a[0], y0, a[1]), (a[0], y1, a[1]), (c[0], y1, c[1])], [(0, 1, 2, 3)], [(0, y0), (L, y0), (L, y1), (0, y1)], t, modo)


def _llano(B, mat, q, y, o, u, t, modo='vc', cotas=None):
    """Polígono en planta mirando arriba; U en la dirección o→u."""
    L = math.dist(o, u)
    ux, uz = (u[0] - o[0]) / L, (u[1] - o[1]) / L
    s = sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(q, q[1:] + q[:1]))
    ys = cotas or [y] * len(q)
    pts = [(p[0], v, p[1]) for p, v in zip(q, ys)]
    uv = [((p[0] - o[0]) * ux + (p[1] - o[1]) * uz, -(p[0] - o[0]) * uz + (p[1] - o[1]) * ux) for p in q]
    i = tuple(range(len(q)))
    b.malla(B, mat, pts, [i if s < 0 else i[::-1]], uv, t, modo)


# ------------------------------------------------------------------------------------------------ puertas: mesetas, peldaños y rampas
def puertas(ctx):
    """[dict(x, z, y, normal, ancho, tipo)] según casas.py; si no está, según los portales del Catastro."""
    try:
        from . import casas
        q = casas.puertas(ctx)
        if q:
            return q
    except Exception as e:                           # noqa: BLE001
        print('[terreno] sin puertas de casas.py:', e)
    return [dict(x=p.x, z=p.z, y=p.y + .1, normal=p.normal, ancho=.95, tipo='puerta', parte=p.parte) for p in ctx.datos.portales() if p.normal]


def mesetas(S):
    """Nivela las puertas de las calles empinadas: meseta en cuña con bordillo de cemento, o de hormigón entera, y su peldaño."""
    B, D, ctx = S.B, S.D, S.ctx
    S.mesetas = []
    hechas = []
    for p in puertas(ctx):
        x, z = p['x'], p['z']
        if p.get('parte') == '2772101WG7227S_part1' and math.dist((x, z), (-23.02, -2.02)) < 3.5:      # casa n.º 1: lleva su patio delantero (casas.py)
            continue
        nx, nz = p['normal']
        tx, tz = -nz, nx                             # a lo largo de la pared
        w = p['ancho'] / 2
        zona = S.zona_en(x + nx * .35, z + nz * .35)
        if not zona or zona in S.reservadas or zona not in S.por_id or S.por_id[zona].tipo in BAJAS:
            continue
        if any(math.dist((x, z), q) < 1.3 for q in hechas):
            continue
        g = lambda s, d=.05: float(D.altura(x + tx * s + nx * d, z + tz * s + nz * d))  # noqa: E731
        ga, gc = g(-w), g(w)
        u = p['y']
        lo, hi = min(ga, gc), max(ga, gc)
        if p['tipo'] == 'garaje':
            if u - lo > .05:
                _rampilla(S, p, w, g, u)
                hechas.append((x, z))
            continue
        if u - lo < .20 or u - lo > 1.3:
            continue
        r = b.azar('meseta', p.get('parte'), round(x, 1))
        baja = -1 if ga < gc else 1                  # hacia dónde cae la calle
        top = u - .02 if u - hi < .17 else u - .15
        libre = S.libre_delante(x, z, nx, nz)
        fondo = min(.95, max(.42, libre * .20, .42 if libre < 2.6 else .6))
        if libre - fondo < 1.75:
            fondo = max(.30, libre - 1.75)
        if fondo < .30:
            continue
        # se alarga cuesta arriba hasta que el suelo la alcanza
        s1, s0 = w + .18, w + .22
        larga = r.random() < .5 and libre > 3.2
        while s1 < w + (3.4 if larga else 1.7) and g(-baja * s1) < top - .015 and S.zona_en(x - tx * baja * (s1 + .1) + nx * .2, z - tz * baja * (s1 + .1) + nz * .2) == zona:
            s1 += .1
        if larga:
            s0 = min(w + 1.3, max(s0, w + .22 + (.45 - (top - g(baja * s0))) * 2.5))
        xy = lambda s, d: (x + tx * s + nx * d, z + tz * s + nz * d)  # noqa: E731
        lados = [-baja * s1, baja * s0]              # arriba, abajo
        h = top - min(g(lados[1], .05), g(lados[1], fondo))
        n_esc = 0 if h < .40 else int(math.ceil(h / .30)) - 1
        if not all(S.zona_en(*xy(s, d)) == zona for s in lados for d in (.12, fondo)):
            continue
        adoquin = larga or r.random() < .3
        g0 = r.uniform(.88, 1.0)
        cem = (.95 * g0, .96 * g0, .98 * g0)
        _bloque(S, xy, lados[0], lados[1], fondo, top, g, 'alb_adoquin_rojo' if adoquin else 'alb_cemento', cem)
        s = lados[1]
        for i in range(n_esc):                       # peldaños cuesta abajo
            y = top - h * (i + 1) / (n_esc + 1)
            _bloque(S, xy, s, s + baja * .32, fondo, y, g, 'alb_cemento', cem)
            s += baja * .32
        if h > .5 and fondo > .55:                   # baranda en el canto libre
            q0, q1 = xy(lados[1] - baja * .05, fondo - .05), xy(lados[1] - baja * min(1.9, abs(lados[1] - lados[0]) - .3), fondo - .05)
            b.baranda(B, [(q0[0], top, q0[1]), (q1[0], top, q1[1])], alto=.92)
        hechas.append((x, z))
        S.mesetas.append(dict(x=x, z=z, y=top, normal=(nx, nz), fondo=fondo, largo=abs(lados[1] - lados[0])))


def _bloque(S, xy, s0, s1, fondo, top, g, mat, cem):
    """Losa a nivel entre s0 y s1 (a lo largo de la pared) con canto de cemento; los costados bajan 8 cm bajo el suelo."""
    B = S.B
    a, c = min(s0, s1), max(s0, s1)
    q = [xy(a, 0), xy(c, 0), xy(c, fondo), xy(a, fondo)]
    o, u = xy(a, 0), xy(c, 0)
    k = .10
    if mat == 'alb_adoquin_rojo' and fondo > .45 and c - a > .6:
        _llano(B, mat, [xy(a + k, 0), xy(c - k, 0), xy(c - k, fondo - k), xy(a + k, fondo - k)], top - .004, o, u, (.86, .80, .79), 'lm')
        for r in ([xy(a, 0), xy(a + k, 0), xy(a + k, fondo), xy(a, fondo)], [xy(c - k, 0), xy(c, 0), xy(c, fondo), xy(c - k, fondo)],
                  [xy(a + k, fondo - k), xy(c - k, fondo - k), xy(c - k, fondo), xy(a + k, fondo)]):
            _llano(B, 'alb_cemento', r, top, o, u, cem, 'lm')
    else:
        _llano(B, 'alb_cemento', q, top, o, u, cem, 'lm')
    cen = xy((a + c) / 2, fondo / 2)
    for p0, p1, y0 in ((q[1], q[2], min(g(c, .05), g(c, fondo))), (q[2], q[3], min(g(a, fondo), g(c, fondo))), (q[3], q[0], min(g(a, .05), g(a, fondo)))):
        if y0 < top + .02:
            m = ((p0[0] + p1[0]) / 2 - cen[0], (p0[1] + p1[1]) / 2 - cen[1])
            _cara_hacia(B, 'alb_cemento', p0, p1, y0 - .08, top, m, cem, 'lm')


def _rampilla(S, p, w, g, u):
    """Cuña de cemento rayado delante de un garaje."""
    B, D = S.B, S.D
    x, z, (nx, nz) = p['x'], p['z'], p['normal']
    tx, tz = -nz, nx
    xy = lambda s, d: (x + tx * s + nx * d, z + tz * s + nz * d)  # noqa: E731
    w += .06
    f = min(.8, max(.35, (u - min(g(-w), g(w))) * 3))
    n = 4
    pts, uv = [], []
    for i in range(n + 1):
        s = -w + 2 * w * i / n
        pts += [(*xy(s, 0), max(u - .01, g(s))), (*xy(s, f), g(s, f) - .004)]
        uv += [(s, 0), (s, f)]
    P = [(a[0], a[2], a[1]) for a in pts]
    tr = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
    a, bb, c = (np.array(P[i]) for i in tr[0][:3])
    if np.cross(bb - a, c - a)[1] < 0:
        tr = [t[::-1] for t in tr]
    b.malla(B, 'alb_cemento', P, tr, uv, (.93, .94, .95), 'lm')
    for s in (-w, w):
        q = [(*xy(s, 0), g(s) - .05), (*xy(s, f), g(s, f) - .05), (*xy(s, 0), max(u - .01, g(s)))]
        T = [(k[0], k[2], k[1]) for k in q]
        b.malla(B, 'alb_cemento', T, [(0, 1, 2) if s > 0 else (2, 1, 0)], [(0, 0), (f, 0), (0, .2)], (.9, .92, .95), 'vc')


# ------------------------------------------------------------------------------------------------ rejillas, tapas y mortero
def _plano(D, x, z):
    n = np.asarray(D.normal_suelo(np.array([x]), np.array([z])), float).reshape(-1, 3)[0]
    return np.array([x, float(D.altura(x, z)), z]), n / np.linalg.norm(n)


def _entera(S, x, z, r):
    """¿el parche de radio r cae entero en una sola zona?"""
    q = S.zona_en(x, z)
    return q is not None and all(S.zona_en(x + r * math.cos(k * math.pi / 4), z + r * math.sin(k * math.pi / 4)) == q for k in range(8))


def _cabe(S, m, d, L):
    """Corre o acorta la rejilla para que no se salga de su calle: (centro, dirección, largo) o None."""
    q = S.zona_en(*m)
    if q is None:
        return None
    lib = []
    for s in (-1, 1):
        t = 0.0
        while t < 4 and S.zona_en(*(m + d * s * (t + .1))) == q:
            t += .1
        lib.append(t - .2)
    while L > .5 and L > lib[0] + lib[1]:
        L -= .98
    if L < .5:
        return None
    return m + d * min(max(0.0, L / 2 - lib[0]), lib[1] - L / 2), d, L


def registros(S, caja):
    """Decide dónde van tapas y rejillas antes de mallar, para rodearlas de su parche de cemento en el propio suelo."""
    D, T = S.D, S.D.tramos()
    S.lista_rejillas, S.lista_tapas = [], []
    for tid, s, largo in REJILLAS:
        if tid not in S.por_id or tid not in T:
            continue
        t = T[tid]
        i = int(np.argmin(np.abs(np.asarray(t.s) - s)))
        if not 0 < i < len(t.eje) - 1:
            continue
        d = np.array([t.eje[i + 1][0] - t.eje[i - 1][0], t.eje[i + 1][1] - t.eje[i - 1][1]])
        d /= np.hypot(*d)
        lado, e = np.array([d[1], -d[0]]), np.array(t.eje[i][:2])          # lado: hacia la izquierda del tramo
        L = float(t.izq[i] + t.der[i])
        if 1.4 < L < 9:
            q = _cabe(S, e + lado * float(t.izq[i] - t.der[i]) / 2, lado, largo or (2.94 if L > 3.4 else 1.96 if L > 2.3 else .98))
            if q:
                S.lista_rejillas.append(q)
    e = D.escaleras()[0].peldanos[-1]                # al pie de la escalinata (fotos 024 y 027)
    a, c = np.array(e.izq1), np.array(e.der1)
    L = float(np.hypot(*(c - a)))
    n = np.array([-(c - a)[1], (c - a)[0]]) / L
    n = n if n @ (a - np.array(e.izq0)) > 0 else -n
    S.lista_rejillas.append(((a + c) / 2 + n * .62 + (a - c) / L * .25, (c - a) / L, 1.96))
    for m, d, L in S.lista_rejillas:
        r, v = b.azar('parche', round(float(m[0]), 1)), np.array([-d[1], d[0]])
        h = r.uniform(.40, .52)
        q = [m + d * (sa * (L / 2 + r.uniform(.12, .3))) + v * (sb * h * r.uniform(.9, 1.1)) for sa, sb in ((-1, -1), (-.3, -1.04), (.4, -.97), (1, -1), (1, 1), (.3, 1.03), (-.4, .96), (-1, 1))]
        _parche(S, [tuple(map(float, p)) for p in q])
    puntos = [q for q in TAPAS]
    for tid, t in sorted(T.items()):
        if tid in ('carretera', 'carretera_so', 'glorieta', 'escalinata', 'pista_sur', 'fuente', 'plaza_n', 'plaza_s', 'plaza_e', 'paso', 'aparcamiento', 'mirador'):
            continue
        r = b.azar('tapas', tid)
        s = r.uniform(5, 11)
        while s < t.largo - 3:
            i = int(np.argmin(np.abs(np.asarray(t.s) - s)))
            e, w = t.eje[i], t.ancho[i]
            j = min(i + 1, len(t.eje) - 1)
            dx, dz = t.eje[j][0] - t.eje[j - 1][0], t.eje[j][1] - t.eje[j - 1][1]
            k = math.hypot(dx, dz) or 1
            d = r.gauss(0, .06) * w if r.random() < .75 else r.uniform(-.28, .28) * w
            x, z = e[0] + dz / k * d, e[1] - dx / k * d
            if caja[0] < x < caja[2] and caja[1] < z < caja[3] and _entera(S, x, z, .62) and all(math.dist((x, z), q[:2]) > 6 for q in puntos) and \
                    all(math.dist((x, z), q[0]) > 2.6 for q in S.lista_rejillas):
                puntos.append((x, z, .31, r.choice(['aros', 'aros', 'losange'])))
            s += r.uniform(12, 19)
    for x, z, rad, dib in puntos:
        q = S.zona_en(x, z)
        if q is None or S.por_id[q].mat not in ('alb_adoquin_rojo', 'alb_adoquin_gris', 'alb_hormigon', 'asphalt') or S.en_hueco(x, z):
            continue
        r = b.azar('tapa', round(x, 1), round(z, 1))
        parche = S.por_id[q].mat.startswith('alb_adoquin') and r.random() < .55
        if parche:                                   # mancha de hormigón claro de borde irregular
            g0, n = r.uniform(0, 6), 9
            k, f = r.uniform(.52, .85), r.uniform(.7, 1.0)
            c, si = math.cos(g0), math.sin(g0)
            an = []
            for i in range(n):
                g, h = 2 * math.pi * i / n, r.uniform(.86, 1.12)
                u, v = math.cos(g) * k * h, math.sin(g) * k * f * h
                an.append((x + u * c - v * si, z + u * si + v * c))
            _parche(S, an)
        S.lista_tapas.append((x, z, rad, dib, parche))


def _parche(S, r):
    """Apunta un parche de cemento en las zonas de adoquín que toca."""
    if any(S.en_hueco(*p) for p in r):
        return
    k = b.azar('tono', round(r[0][0], 1)).uniform(.86, 1.0)
    for zid in {S.zona_en(*p) for p in r} - {None}:
        q = S.por_id[zid]
        if q.mat.startswith('alb_adoquin'):
            q.parches.append((r, 'alb_cemento', (k, k * .99, k * .97)))


def _loma(D, o, n, radios):
    """lo que asoma el suelo por encima del plano (o, n) alrededor de o: en las lomas, una pieza plana hay que levantarla eso."""
    g = np.arange(8) * math.pi / 4
    x, z = (np.concatenate([o[k] + r * f(g) for r in radios]) for k, f in ((0, np.cos), (2, np.sin)))
    y = o[1] - (n[0] * (x - o[0]) + n[2] * (z - o[2])) / n[1]
    return float(np.clip((D.altura(x, z) - y).max(), 0, .035))


def rejillas(S):
    """Rejilla de desagüe: tramos de 0,98 m con marco de angular oxidado y pletinas de 6 cm."""
    B, D = S.B, S.D
    S.rejillas = []
    for m, d, L in S.lista_rejillas:
        if S.en_hueco(*m) or S.zona_en(*m) is None:
            continue
        o, nn = _plano(D, float(m[0]), float(m[1]))
        r = b.azar('rejilla', round(float(m[0]), 1))
        sigue = lambda s: np.array([m[0] + d[0] * s, float(D.altura(m[0] + d[0] * s, m[1] + d[1] * s)), m[1] + d[1] * s])  # noqa: E731
        k = max(1, int(L / .98 + .5))
        for i in range(k):
            p0, p1 = sigue(-L / 2 + L * i / k), sigue(-L / 2 + L * (i + 1) / k)
            c0 = (p0 + p1) / 2
            U = (p1 - p0) / np.linalg.norm(p1 - p0)
            v = np.cross(nn, U)
            v /= np.linalg.norm(v)
            N = np.cross(v, U)
            N = N if N[1] > 0 else -N
            c0 = c0 + N * _loma(D, c0, N, (.15, .3, .42))
            ll = float(np.linalg.norm(p1 - p0)) - .012
            ox = r.uniform(.8, 1.1)
            oxido, fe = (.30 * ox, .19 * ox, .13 * ox), (.125, .115, .10)
            cajon(B, 'iron', c0, U, v, N, (ll, .45, .010), (.35, .32, .30))
            for s in (-1, 1):
                cajon(B, 'steel', c0 + N * .008 + v * s * .21, U, v, N, (ll, .03, .012), oxido)
                cajon(B, 'steel', c0 + N * .008 + U * s * (ll / 2 - .015), U, v, N, (.03, .39, .012), oxido)
            for j in range(9):
                cajon(B, 'steel', c0 + N * .010 + U * ((ll - .06) * ((j + .5) / 9 - .5)), U, v, N, (.058, .39, .008), fe if r.random() < .8 else (.2, .14, .1))
        S.rejillas.append(dict(p=tuple(map(float, o)), d=tuple(map(float, d)), largo=L))


def tapas(S):
    """Tapas de registro; S.tapas queda para quien ponga las calcas (texto y dibujo): p, n, radio, tipo."""
    B, D = S.B, S.D
    S.tapas = []
    for x, z, rad, dib, parche in S.lista_tapas:
        r = b.azar('tapa fundida', round(x, 1), round(z, 1))
        o, n = _plano(D, x, z)
        o = o + n * _loma(D, o, n, (.12, .24, rad))
        g = r.uniform(.85, 1.0)
        if not parche:
            disco(B, 'alb_cemento', o, n, rad + .01, rad + r.uniform(.09, .15), 16, r.choice([(1.0 * g, .92 * g, .88 * g), (.97 * g, .97 * g, .96 * g)]), .009, (x, z), r, .10)
        h = r.uniform(.11, .15)
        fe = (h * 1.06, h * .99, h * .90)
        t = lambda k: tuple(min(1, v * k) for v in fe)  # noqa: E731
        disco(B, 'steel', o, n, rad - .005, rad + .03, 24, t(.8), .013)
        disco(B, 'steel', o, n, 0, rad - .005, 24, t(.8), .011)
        if dib == 'aros':
            for r0 in (.115, .16, .27):
                disco(B, 'steel', o, n, r0, r0 + .016, 18, t(1.5), .0145)
        else:
            disco(B, 'steel', o, n, .185, .20, 18, t(1.5), .0145)
            u = np.cross((0, 0, 1.0), n)
            u /= np.linalg.norm(u)
            v = np.cross(n, u)
            g = r.uniform(0, 1.5)
            U, V = u * math.cos(g) + v * math.sin(g), v * math.cos(g) - u * math.sin(g)
            for i in range(-3, 4):                   # nervios cruzados del centro
                w = math.sqrt(max(0, .185 ** 2 - (i * .045) ** 2)) * 2
                cajon(B, 'steel', o + n * .0115 + U * i * .045, U, V, n, (.010, w, .003), t(1.5))
                cajon(B, 'steel', o + n * .0115 + V * i * .045, V, U, n, (.010, w, .003), t(1.5))
        S.tapas.append(dict(p=tuple(map(float, o)), n=tuple(map(float, n)), radio=rad, tipo='redonda', dibujo=dib))
    for x, z, a, c in ARQUETAS:
        if S.zona_en(x, z) is None or S.en_hueco(x, z):
            continue
        o, n = _plano(D, x, z)
        u = np.cross((0, 0, 1.0), n)
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        cajon(B, 'alb_cemento', o, u, v, n, (a + .22, c + .22, .009), (.95, .95, .94))
        cajon(B, 'steel', o, u, v, n, (a, c, .013), (.13, .12, .11))
        S.tapas.append(dict(p=tuple(map(float, o)), n=tuple(map(float, n)), radio=max(a, c) / 2, tipo='rectangular', lados=(a, c)))


def mortero(S, caja):
    """Remate de mortero irregular entre el adoquín y el pie de las casas (fotos 032, 039 y 048)."""
    B, D = S.B, S.D
    for a in D.aristas():
        if a.tipo != 'calle' or a.largo < .6 or a.zona in S.reservadas or a.zona not in S.por_id:
            continue
        x, z = a.punto(a.largo / 2)
        if not (caja[0] < x < caja[2] and caja[1] < z < caja[3]) or S.por_id[a.zona].tipo in BAJAS:
            continue
        r = b.azar('mortero', a.parte, a.indice)
        k = r.random()
        if k < .22:
            continue
        n = max(1, int(a.largo / .55 + .5))
        ancho = r.uniform(.15, .25) if k > .66 else r.uniform(.045, .09)
        g = r.uniform(.82, 1.0)
        t = (g, g * r.uniform(.98, 1.02), min(1, g * r.uniform(1.0, 1.08)))
        pts, uv = [], []
        ss = [a.largo * i / n for i in range(n + 1)]
        w = [max(.02, ancho + r.uniform(-.035, .045)) for _ in ss]
        q0 = np.array([a.punto(s) for s in ss])
        q1 = np.array([a.punto(s, k) for s, k in zip(ss, w)])
        y0 = D.altura_zona(a.zona, q0[:, 0] + a.normal[0] * .02, q0[:, 1] + a.normal[1] * .02)
        y1 = D.altura_zona(a.zona, q1[:, 0], q1[:, 1])
        for i, s in enumerate(ss):
            pts += [(q0[i, 0], float(y0[i]) + .035, q0[i, 1]), (q1[i, 0], float(y1[i]) - .006, q1[i, 1])]
            uv += [(s, 0), (s, w[i])]
        tr = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
        p, q, c = (np.array(pts[i]) for i in tr[0][:3])
        if np.cross(q - p, c - p)[1] < 0:
            tr = [k[::-1] for k in tr]
        b.malla(B, 'alb_cemento', pts, tr, uv, t, 'vc', suave=True)


# ------------------------------------------------------------------------------------------------ patios, solares y ribazos
ENSERES = [('pot_geraniums_01', 5), ('pot_gitanilla_01', 3), ('pot_basil_01', 3), ('shrub_pot_045', 4), ('laundry_line_01', 2), ('butane_bottle_01', 2), ('terrace_chair_01', 2),
           ('crate_fruit_02', 1), ('pallet_wood_01', 1), ('cardboard_boxes_01', 1), ('barrel_oil_01', 1)]
SOLAR = [('dry_shrub_02', 5), ('esparto_01', 4), ('dry_shrub_01', 2), ('pallet_wood_01', 1), ('cement_sacks_01', 1), ('tire_stack_01', 1), ('cable_reel_01', .6), ('prickly_pear_02', 1.2)]
RIBAZO = [('esparto_01', 6), ('dry_shrub_02', 5), ('dry_shrub_01', 2), ('prickly_pear_02', 1), ('agave_01', .4)]


def patios(S, caja):
    """Enseres en patios y solares, y mata seca en ribazos y bancales."""
    ctx = S.ctx
    n = 0
    for q in S.zonas:
        z = q.z
        if not getattr(z, 'en_zona', True) or q.tipo not in ('patio', 'bancal', 'tierra', 'talud', 'campo'):
            continue
        r = b.azar('enseres', q.id)
        x0, z0, x1, z1 = q.caja
        x0, z0, x1, z1 = max(x0, caja[0]), max(z0, caja[1]), min(x1, caja[2]), min(z1, caja[3])
        if x1 - x0 < 1.6 or z1 - z0 < 1.6:
            continue
        solar = q.mat == 'alb_tierra' or q.tipo != 'patio'
        if q.tipo == 'patio' and not solar:
            lista, k, marg = ENSERES, min(6, max(1, int(z.area / 9 + r.random()))), (.35, 1.1)
        elif q.tipo == 'patio':
            lista, k, marg = SOLAR, min(14, max(2, int(z.area / 16))), (.5, 9)
        else:
            lista, k, marg = RIBAZO, min(16, int(min(z.area, (x1 - x0) * (z1 - z0)) / (30 if q.tipo != 'campo' else 420))), (.6, 99)
        seg = np.array([(*a[:2], *c[:2]) for an in z.anillos for a, c in zip(an, an[1:] + an[:1])], float)
        ya = []
        for _ in range(k * 14):
            if len(ya) >= k:
                break
            x, zz = r.uniform(x0, x1), r.uniform(z0, z1)
            if S.zona_en(x, zz) != q.id or S.en_hueco(x, zz):
                continue
            d = float(_dist(x, zz, seg))
            if not marg[0] < d < marg[1] or any(math.dist((x, zz), p) < 1.0 for p in ya) or math.dist((x, zz), (37.0, -61.2)) < 8:
                continue
            pid = r.choices([a for a, _ in lista], [c for _, c in lista])[0]
            if pid == 'laundry_line_01' and z.area < 12:
                continue
            ctx.prop(pid, x, zz, r.uniform(0, 6.28), y=float(S.cota(q.id, np.array([x]), np.array([zz]))[0]) - (.02 if solar else 0), escala=round(r.uniform(.75, 1.1) if solar else 1.0, 2))
            ya.append((x, zz))
            n += 1
        if q.tipo == 'patio' and solar and z.area > 60 and r.random() < .6:      # higuera o almendro en el corral
            x, zz = (x0 + x1) / 2, (z0 + z1) / 2
            if S.zona_en(x, zz) == q.id and float(_dist(x, zz, seg)) > 2.4 and not S.en_hueco(x, zz):
                ctx.prop(r.choice(['fig_tree_01', 'almond_tree_02', 'orange_tree_03']), x, zz, r.uniform(0, 6), y=float(S.cota(q.id, np.array([x]), np.array([zz]))[0]) - .05, escala=round(r.uniform(.65, .9), 2))
                n += 1
    print(f'[terreno] {n} enseres y matas')


def _dist(x, z, S):
    dx, dz = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
    t = np.clip(((x - S[:, 0]) * dx + (z - S[:, 1]) * dz) / np.maximum(dx * dx + dz * dz, 1e-12), 0, 1)
    return np.sqrt(((x - S[:, 0] - t * dx) ** 2 + (z - S[:, 1] - t * dz) ** 2).min())
