"""Barri de Jaén: el tendido de Conca y Còrdova. Postes de madera creosotada vencidos hacia la calle, uno en A en la esquina, uno de
hormigón calado, y haces de cable negro con sus cocas, sus cajas y sus acometidas a las casas.

Para los módulos de edificios:
  POSTES                      id, sitio, tipo y cuánto se ha vencido cada poste
  cabeza(id, baja=0)          punto (x, y, z) del que cuelga el haz en ese poste; baja: metros por debajo del gancho de arriba
  haz(B, P, n, …)             haz grapado que sigue la línea P (puntos a 3–4 cm de la pared): cae un dedo entre grapas, con cocas y cajas
  vano(B, p, q, …)            haz colgado de p a q, con su comba y el ramal que lo abraza; remata con anilla en los dos extremos
  coca(B, p, n, …)            rollo de cable sobrante atado, pegado a una pared o a un poste de normal n = (nx, nz)
  caja(B, p, n, …)            caja de derivación gris con sus prensas
Todo en modo vc y sin colisión, salvo el pie de los postes.
"""
import math
from functools import lru_cache

import numpy as np

from . import base as b
from . import ja_calles as C

NEGRO, GASTADO = (.022, .021, .021, .7), (.040, .038, .036, .7)
ZINC, GRIS = (.34, .35, .36, 1.0), (.30, .31, .31, 1.0)
MATERIAL = 'plastic'

# dx, dz: lo que se ha ido la cabeza respecto al pie (m). giro: hacia dónde mira la línea (rad, 0 = +x)
POSTES = [
    dict(id='c0', x=-51.9, z=-86.9, alto=8.3, tipo='a', dx=.10, dz=.25, giro=math.pi / 2),                       # en A, en la esquina: aguanta el tiro de las dos calles
    dict(id='c1', x=-49.9, z=-69.8, alto=8.1, tipo='madera', dx=.52, dz=-.10, giro=math.pi / 2),
    dict(id='c2', x=-49.65, z=-54.2, alto=7.7, tipo='madera', dx=-.16, dz=.12, giro=math.pi / 2),
    dict(id='c3', x=-49.35, z=-38.6, alto=8.2, tipo='madera', dx=.62, dz=.20, giro=math.pi / 2),
    dict(id='c4', x=-48.75, z=-17.6, alto=8.4, tipo='hormigon', dx=.03, dz=-.02, giro=math.pi / 2),
    dict(id='c5', x=-50.1, z=6.6, alto=8.0, tipo='madera', dx=.36, dz=-.28, giro=math.pi / 2),
    dict(id='c6', x=-51.35, z=24.3, alto=7.8, tipo='madera', dx=-.22, dz=.10, giro=math.pi / 2),
    dict(id='c7', x=-54.85, z=45.2, alto=8.2, tipo='madera', dx=.55, dz=.10, giro=math.pi / 2),
    dict(id='c8', x=-57.9, z=68.0, alto=8.0, tipo='madera', dx=.10, dz=.05, giro=math.pi / 2),
    dict(id='o1', x=-33.0, z=-91.2, alto=8.0, tipo='madera', dx=.05, dz=-.48, giro=0.0),
    dict(id='o2', x=-12.0, z=-91.95, alto=7.8, tipo='madera', dx=-.20, dz=.10, giro=0.0),
    dict(id='o3', x=9.5, z=-92.7, alto=8.2, tipo='madera', dx=.25, dz=-.40, giro=0.0),
]
LINEAS = [('c0', 'c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7', 'c8'), ('c0', 'o1', 'o2', 'o3')]
# acometidas: poste, punto de la fachada (x, z), altura sobre la calle, hacia fuera de la fachada (nx, nz)
ACOMETIDAS = [('c2', (-54.674, -50.97), 5.55, (1.0, -.02)), ('c2', (-36.416, -59.09), 2.70, (-1.0, .07)), ('c3', (-54.402, -41.47), 6.4, (1.0, -.02)), ('c4', (-53.934, -25.57), 6.35, (1.0, -.02)),
              ('c1', (-55.035, -63.57), 5.9, (1.0, -.02)), ('c5', (-55.70, 10.62), 6.3, (.99, .13)), ('c6', (-57.239, 18.17), 6.2, (.99, .13))]      # medidas con rayos: en paño liso, a más de 85 cm de cualquier ventana


@lru_cache(None)
def _pie(pid):
    p = _por(pid)
    return float(C.altura(p['x'], p['z']))


def _por(pid):
    return next(p for p in POSTES if p['id'] == pid)


def _eje(p, h):
    """Punto del eje del poste a la altura h (m sobre el suelo): vencido y un poco torcido, como cualquier tronco."""
    t, r = h / p['alto'], b.azar('poste', p['id'])
    a, k = r.uniform(0, 6.28), r.uniform(.02, .06) * (p['tipo'] != 'hormigon')
    s = k * math.sin(math.pi * min(1.0, max(0.0, t)))
    return (p['x'] + p['dx'] * t + math.cos(a) * s, _pie(p['id']) + h, p['z'] + p['dz'] * t + math.sin(a) * s)


def cabeza(pid, baja=0.0):
    p = _por(pid)
    return _eje(p, p['alto'] - .38 - baja)


# ------------------------------------------------------------------------------------------------ cable
def _catenaria(p, q, comba, n):
    return [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n - 4 * comba * (k / n) * (1 - k / n), p[2] + (q[2] - p[2]) * k / n) for k in range(n + 1)]


def _ramal(P, r, vuelta, fase, flojo=0.0, semilla=0):
    """Cable fino que da vueltas alrededor de la línea P, a r m; flojo: lo que se descuelga a ratos."""
    A = np.array(P, float)
    L = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))))
    s = np.linspace(0, L[-1], max(4, int(L[-1] / (vuelta / 3)) + 1))
    c = np.stack([np.interp(s, L, A[:, i]) for i in range(3)], 1)
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    e = np.cross(t, (0, 1, 0))
    e /= np.maximum(np.linalg.norm(e, axis=1), 1e-6)[:, None]
    f = np.cross(e, t)
    a = 2 * np.pi * s / vuelta + fase
    c = c + (e * np.cos(a)[:, None] + f * np.sin(a)[:, None]) * r
    if flojo:
        c[:, 1] -= flojo * np.clip(np.sin(s * 1.1 + semilla) + .25 * np.sin(s * 2.7 + semilla * 2), 0, 1) ** 2
    return [tuple(v) for v in c.tolist()]


def vano(B, p, q, comba=None, r=.017, ramales=1, anillas=True, clave=0, lejos=False):
    """Haz trenzado de p a q. comba: flecha en m (por defecto, 2,4 % de la luz). Devuelve los puntos del haz."""
    g = b.azar('vano', clave, round(p[0], 1), round(q[2], 1))
    L = math.dist(p, q)
    comba = L * .024 * g.uniform(.85, 1.25) if comba is None else comba
    P = _catenaria(p, q, comba, max(5, int(L / (3.0 if lejos else 2.0))))
    B.tube(MATERIAL, P, r, 3 if lejos or r < .015 else 4, NEGRO, 'vc')
    for i in range(0 if lejos else ramales):
        B.tube(MATERIAL, _ramal(P, r + .004, g.uniform(2.0, 2.9), g.uniform(0, 6), g.uniform(.02, .07), i + clave if isinstance(clave, int) else i), .0055, 3, GASTADO if i else NEGRO, 'vc')
    if anillas and not lejos:
        for a, c in ((P[0], P[1]), (P[-1], P[-2])):        # la pinza de amarre, a un palmo del extremo
            k = .34 / max(.01, math.dist(a, c))
            m, e = tuple(a[i] + (c[i] - a[i]) * k * .55 for i in range(3)), tuple(a[i] + (c[i] - a[i]) * k for i in range(3))
            B.tube('mp_metal_pintado', [m, e], r + .010, 6, ZINC, 'vc')
            B.tube('mp_metal_pintado', [a, m], .005, 3, ZINC, 'vc')
    return P


def coca(B, p, n, r=.17, vueltas=3, clave=0):
    """Rollo de cable sobrante atado con bridas; p: centro; n: normal de la pared (nx, nz)."""
    g = b.azar('coca', clave, round(p[0], 1), round(p[1], 1), round(p[2], 1))
    u = (-n[1], n[0])
    P = []
    for i in range(vueltas * 8 + 1):
        a = 2 * math.pi * i / 8 + .6
        v = i // 8
        R = r * (1 + .10 * math.sin(v * 2.1 + 1) + g.uniform(-.03, .03))
        s, h, w = R * .82 * math.cos(a), R * 1.12 * math.sin(a), .018 + .012 * v + .006 * math.sin(a * 2)
        P.append((p[0] + u[0] * s + n[0] * w, p[1] + h, p[2] + u[1] * s + n[1] * w))
    B.tube(MATERIAL, P, .0065, 3, NEGRO, 'vc')
    for h in (1, -1):
        c = (p[0] + n[0] * .034, p[1] + h * r * 1.12, p[2] + n[1] * .034)
        B.tube(MATERIAL, [(c[0] - u[0] * .016, c[1], c[2] - u[1] * .016), (c[0] + u[0] * .016, c[1], c[2] + u[1] * .016)], .030, 4, GASTADO, 'vc', False)


def caja(B, p, n, w=.17, h=.22, f=.085, color=GRIS, prensas=3):
    """Caja de derivación; p: centro del fondo, sobre la pared."""
    fr = b.Frame(p, (n[1], 0.0, -n[0]))
    B.box_frame('mp_metal_pintado', fr, -w / 2, w / 2, -h / 2, h / 2, 0, f * .62, color, 'vc', 'frlktb')
    B.box_frame('mp_metal_pintado', fr, -w / 2 - .006, w / 2 + .006, -h / 2 - .006, h / 2 + .006, f * .62, f, tuple(c * 1.12 for c in color[:3]) + (1,), 'vc', 'frltb')
    for i in range(prensas):
        u = (i - (prensas - 1) / 2) * w / (prensas + .4)
        B.tube(MATERIAL, [fr.p(u, -h / 2, f * .35), fr.p(u, -h / 2 - .045, f * .35)], .013, 5, NEGRO, 'vc')
    return [fr.p((i - (prensas - 1) / 2) * w / (prensas + .4), -h / 2 - .045, f * .35) for i in range(prensas)]


def haz(B, P, n=2, normal=None, grapa=.85, cocas=(), cajas=(), r=.013, clave=0):
    """Haz grapado a la pared por la línea P. cocas, cajas: distancias (m) desde el principio. normal: (nx, nz) hacia fuera; si falta, a la
    izquierda de la marcha."""
    g = b.azar('haz', clave, round(P[0][0], 1), round(P[0][2], 1))
    A = np.array(P, float)
    L = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))))
    m = max(1, int(round(L[-1] / grapa)))
    en = lambda s: np.array([np.interp(s, L, A[:, i]) for i in range(3)])  # noqa: E731
    d = A[-1] - A[0]
    k = math.hypot(d[0], d[2]) or 1.0
    nn = normal or (d[2] / k, -d[0] / k)
    S = sorted({*np.linspace(0, L[-1], m + 1).tolist(), *L.tolist()})
    for i in range(n):
        Q = []
        for s0, s1 in zip(S, S[1:]):
            a, c, cae = en(s0), en(s1), (s1 - s0) * g.uniform(.010, .05) * (1 + .7 * i)
            v = np.array([nn[0] * .012 * i, -.017 * i, nn[1] * .012 * i])
            Q += [tuple(a + v), tuple((a + c) / 2 + v - (0, cae, 0))]
        Q.append(tuple(en(S[-1]) + v))
        B.tube(MATERIAL, Q, r if i == 0 else r * .55, 4 if i == 0 else 3, NEGRO if i % 2 == 0 else GASTADO, 'vc')
    for s in S[1:-1]:
        p = en(s)
        B.tube('mp_metal_pintado', [tuple(p + (0, r + .004, 0)), tuple(p + (nn[0] * (r + .006), 0, nn[1] * (r + .006))), tuple(p - (0, r + .012 * n, 0))], .004, 3, ZINC, 'vc', False)
    for i, s in enumerate(cocas):
        p = en(s)
        coca(B, (p[0], p[1] - .22, p[2]), nn, g.uniform(.13, .19), g.choice((2, 3, 3)), (clave, i))
    for i, s in enumerate(cajas):
        p = en(s)
        caja(B, (p[0] - nn[0] * .03, p[1] - .16, p[2] - nn[1] * .03), nn)


# ------------------------------------------------------------------------------------------------ postes
def _fuste(B, p, f=lambda h: (0.0, 0.0), r0=.125, r1=.082, lados=9, tronzado=.05):
    """Tronco: más gordo abajo, torcido, con el pie negro de creosota y humedad y la cabeza gris del sol, cortada al bies."""
    g = b.azar('fuste', p['id'], f(1.0)[0])
    H = [-.25, 0.0, .28, .7, 1.5, 2.8, 4.3, 5.9, p['alto'] - .25, p['alto']]
    pts, uv, col, tris, per = [], [], [], [], 2 * math.pi * r0
    for i, h in enumerate(H):
        c, t = _eje(p, h), max(0.0, h / p['alto'])
        ox, oz = f(t)
        R = (r0 + (r1 - r0) * t) * (1.10 if h <= 0 else 1.0)
        for k in range(lados + 1):
            a = 2 * math.pi * k / lados
            o = R * (1 + .035 * math.sin(k % lados * 2.3 + i * .7))
            pts.append((c[0] + ox + o * math.cos(a), c[1] + (tronzado * math.cos(a) if i == len(H) - 1 else 0.0), c[2] + oz + o * math.sin(a)))
            uv.append((h, per * k / lados))                 # la veta de mp_madera corre a lo largo de u
            s = b.azar('veta', p['id'], k % lados).uniform(.84, 1.16)
            base_ = (.30, .36, .44) if h <= .28 else (.42, .52, .62) if h < 1.6 else (.54, .69, .84) if h < 5 else (.64, .84, 1.0)
            col.append((*(v * s for v in base_), 1.0))
        if i:
            for k in range(lados):
                e, q = (i - 1) * (lados + 1) + k, i * (lados + 1) + k
                tris += [(e, q, q + 1), (e, q + 1, e + 1)]
    _malla(B, 'mp_madera', pts, tris, uv, col)
    e = (len(H) - 1) * (lados + 1)
    cima = [pts[e + k] for k in range(lados)]
    c = tuple(np.mean(cima, 0))
    _malla(B, 'mp_madera', cima + [c], [(len(cima), (k + 1) % lados, k) for k in range(lados)], [(q[0], q[2]) for q in cima + [c]], [(.66, .86, 1.0, 1)] * (lados + 1), False)
    return g


def _malla(B, mat, pts, tris, uv, col, suave=True):
    from . import terreno as TR
    TR._pinta(B, mat, np.asarray(pts, float), np.asarray(tris), uv, col, 'vc', suave)


def _abrazadera(B, p, h, r, f=lambda t: (0.0, 0.0)):
    c = _eje(p, h)
    o = f(h / p['alto'])
    B.cylinder('mp_metal_pintado', (c[0] + o[0], c[1], c[2] + o[1]), r + .006, .045, 10, ZINC, 'vc', (True, True))


def _poste(B, p):
    giro = p['giro']
    u = (math.cos(giro), math.sin(giro))                   # a lo largo de la línea
    n = (-u[1], u[0])
    y = float(C.altura(p['x'], p['z']))
    radio = lambda h: .125 + (.082 - .125) * h / p['alto']  # noqa: E731
    if p['tipo'] == 'hormigon':
        _calado(B, p, u, n)
        B.collider_obox([p['x'], y - .2, p['z']], [.34, p['alto'], .24], -giro, 'concrete')
    elif p['tipo'] == 'a':                                 # dos troncos que se juntan arriba, con un travesaño de perfil
        for s in (-1, 1):
            f = lambda t, s=s: (n[0] * s * (.86 * (1 - t) + .085), n[1] * s * (.86 * (1 - t) + .085))  # noqa: E731
            _fuste(B, p, f, .118, .080)
            a = f(0)
            B.collider_obox([p['x'] + a[0] * .86, y - .2, p['z'] + a[1] * .86], [.26, 3.2, .26], 0, 'wood')
        for h in (1.9, 4.6):
            c, w = _eje(p, h), .86 * (1 - h / p['alto']) + .22
            B.tube('mp_metal_pintado', [(c[0] - n[0] * w, c[1], c[2] - n[1] * w), (c[0] + n[0] * w, c[1], c[2] + n[1] * w)], .028, 5, (.20, .15, .12, 1), 'vc', False)
    else:
        _fuste(B, p)
        B.collider_obox([p['x'] + p['dx'] * .15, y - .2, p['z'] + p['dz'] * .15], [.27, 3.2, .27], 0, 'wood')
        for h in (p['alto'] - .38, p['alto'] - .95):
            _abrazadera(B, p, h, radio(h))
    for h in (p['alto'] - .38, p['alto'] - .95):           # el gancho de cola de cerdo del que cuelga el haz
        c = _eje(p, h)
        B.tube('mp_metal_pintado', [(c[0] - n[0] * .17, c[1], c[2] - n[1] * .17), (c[0] + n[0] * .17, c[1], c[2] + n[1] * .17)], .010, 5, ZINC, 'vc')


def _calado(B, p, u, n):
    """Poste de hormigón armado: dos montantes que se cierran hacia arriba y sus peldaños."""
    col = (.66, .64, .60, .9)
    w = lambda h: .16 - .075 * h / p['alto']  # noqa: E731
    H = np.linspace(-.2, p['alto'], 7)
    for s in (-1, 1):
        for h0, h1 in zip(H, H[1:]):
            a, c = _eje(p, h0), _eje(p, h1)
            q = []
            for e, h in ((a, h0), (c, h1)):
                o = w(h) * s
                q += [(e[0] + u[0] * (o + du) + n[0] * dn, e[1], e[2] + u[1] * (o + du) + n[1] * dn) for du, dn in ((-.03, -.075), (.03, -.075), (.03, .075), (-.03, .075))]
            t = [f for k in range(4) for l_ in ((k + 1) % 4,) for f in ((k, 4 + l_, l_), (k, 4 + k, 4 + l_))] + ([(4, 6, 5), (4, 7, 6)] if h1 == H[-1] else [])
            from . import terreno as TR
            P = np.array(q)
            _malla(B, 'mp_hormigon', P, TR._hacia_fuera(P, t, P.mean(0)), [(k % 4 * .12, v[1]) for k, v in enumerate(q)], [col] * 8, False)
    h = .55
    while h < p['alto']:
        c = _eje(p, h)
        fr = b.Frame(c, (u[0], 0.0, u[1]))
        B.box_frame('mp_hormigon', fr, -w(h), w(h), -.055, .055, -.05, .05, col, 'vc', 'fktb')
        h += .82


def _viste(B, p, lejos):
    """Lo que lleva encima: caja, coca y la bajante de cable entubada."""
    if lejos:
        return
    g = b.azar('viste', p['id'])
    u = (math.cos(p['giro']), math.sin(p['giro']))
    n = (-u[1], u[0])
    cal = float(C.borde(p['x'] + n[0], p['z'] + n[1])) > float(C.borde(p['x'] - n[0], p['z'] - n[1]))
    n = n if cal else (-n[0], -n[1])                       # hacia la acera
    pata = (0.0, 0.0)
    if p['tipo'] == 'a':                                   # en una de las patas, por el lado de la calle que cruza
        pata, n = n, u
    R = .11 if p['tipo'] == 'a' else .11 if p['tipo'] == 'madera' else .085
    def sobre(h, d=0.0):
        c, a = _eje(p, h), .86 * (1 - h / p['alto']) + .085
        return (c[0] + n[0] * (R + d) + pata[0] * a, c[1], c[2] + n[1] * (R + d) + pata[1] * a)
    h = g.uniform(4.3, 5.1)
    coca(B, sobre(h + .95), n, g.uniform(.17, .23), 4, p['id'])
    bocas = caja(B, sobre(h - .05, -.01), n, .22, .30, .11)
    B.tube(MATERIAL, [sobre(p['alto'] - .45, .01), sobre(p['alto'] - 1.1, .03), sobre(h + 1.4, .015), sobre(h + .35, .04), sobre(h + .11, .05)], .010, 4, NEGRO, 'vc')
    if g.random() < .75:                                   # baja hasta el suelo por un tubo de acero
        tubo = 2.45
        B.tube(MATERIAL, [bocas[1], sobre(h - .5, .03), sobre(tubo + .6, .02), sobre(tubo, .025)], .011, 4, NEGRO, 'vc')
        B.tube('mp_metal_pintado', [sobre(tubo, .025), sobre(1.2, .025), sobre(-.06, .028)], .024, 6, (.40, .41, .41, 1), 'vc')
        for k in (.45, 1.3, 2.2):
            a, c = sobre(k, .025), (-n[1], n[0])
            B.tube('mp_metal_pintado', [(a[0] - c[0] * .05, a[1], a[2] - c[1] * .05), (a[0] + n[0] * .03, a[1], a[2] + n[1] * .03), (a[0] + c[0] * .05, a[1], a[2] + c[1] * .05)], .006, 3, ZINC, 'vc', False)


def _lejos(p):
    return float(C.cerca(p['x'], p['z'])[0]) > 34


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    t0 = B.tri_count
    for p in POSTES:
        _poste(B, p)
        _viste(B, p, _lejos(p))
    t1 = B.tri_count
    for L in LINEAS:
        for i, (a, c) in enumerate(zip(L, L[1:])):
            lejos = _lejos(_por(a)) and _lejos(_por(c))
            vano(B, cabeza(a), cabeza(c), None, .020, 1 + (i % 3 == 1), True, f'{a}{c}', lejos)
            P, Q = cabeza(a, .57), cabeza(c, .57)          # por debajo, el haz de teléfono, más flojo
            T = vano(B, P, Q, math.dist(P, Q) * .034, .012, int(i % 2 == 0), True, f'{a}{c}t', lejos)
            if not lejos and i % 2 == 0:                   # y a veces un empalme colgado del propio cable
                m = T[max(1, len(T) // 5)]
                B.tube(MATERIAL, [(m[0], m[1] - .035, m[2]), tuple(np.array(m) + (np.array(T[len(T) // 5 + 1]) - m) / max(.01, math.dist(m, T[len(T) // 5 + 1])) * .42 - (0, .035, 0))], .034, 6, NEGRO, 'vc')
    for i, (pid, (x, z), h, n) in enumerate(ACOMETIDAS):
        y = _pie(pid) + h
        q = (x + n[0] * .05, y, z + n[1] * .05)
        vano(B, cabeza(pid, .22 + .2 * (i % 3)), q, None, .011, int(i % 2 == 0), True, i)
        caja(B, (x, y - .20, z), n, .13, .17, .07)
        B.tube(MATERIAL, [q, (x + n[0] * .03, y - .06, z + n[1] * .03), (x + n[0] * .04, y - .13, z + n[1] * .04)], .010, 4, NEGRO, 'vc')
    print(f'[ja_postes] {len(POSTES)} postes: {t1 - t0} triángulos; cables: {B.tri_count - t1}')
