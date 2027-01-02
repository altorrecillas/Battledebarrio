"""Lo vivo de las calas, y lo que el mar y la ladera dejan por el suelo: todo son objetos del kit repetidos, sin una sola malla propia.

  pinos       los de cl_plano.PINOS dentro de la malla del mapa; en la ladera, echados hacia el mar. Nunca en una escalera, una senda ni el paso
  matorral    lentisco, romero y jara, palmito, esparto y zarza seca, cerrado en las piezas «matorral» (se ve por qué no se pisa) y más claro fuera
  pitas       en la tierra de los parterres (a 1,32 m del suelo de la pieza), con esparto y mata baja entre medias
  suelo       pinocha bajo las copas, raíces en los cortes, bloques caídos al pie de la roca, cantos y posidonia en la orilla, matas que cuelgan de las viseras
Las coberturas (rocas grandes y troncos) las pone cl_juego; los setos y las trepadoras, cl_tapias. Los objetos: tools/blender/env/costa_calas.py y costa_rocas.py.
"""
import math
from collections import Counter
from types import SimpleNamespace

import numpy as np

from . import base as b
from . import cl_plano as P
from . import datos as D

PASO = .5
SOL = math.radians(33.5), math.radians(83.9)               # alto y rumbo (desde −z hacia +x), 15 de septiembre a las 10:45
ALTO = {'mp_pino_01': 11.7, 'mp_pino_02': 12.4, 'mp_pino_03': 10.1, 'mp_pino_04': 11.0, 'mp_pino_05': 6.9}
TRONCO_03 = ((1.0, .75), (1.7, 1.25), (2.6, 2.0), (3.3, 2.6), (4.0, 4.0))     # (hacia +X, cota) del tronco echado
TIERRA = 1.32


def _distancia(m):
    """Metros hasta la casilla marcada más próxima, en la rejilla de este módulo."""
    from .cl_roca import G, cercano
    return cercano(m, None, None)[0] / G * PASO if m.any() else np.full(m.shape, 99.0)


def campo():
    """Lo que hay en cada medio metro: cota y normal de arriba del todo, si es roca o suelo, qué capa lo cubre, si se anda y a qué distancia."""
    from . import cl_terreno as T
    from mathutils import Vector
    T.cima(0, 0)
    h = T.hoja()
    x0, z0, x1, z1 = T.K.CAJA
    nx, nz = int((x1 - x0) / PASO), int((z1 - z0) / PASO)
    X, Z = np.meshgrid(x0 + (np.arange(nx) + .5) * PASO, z0 + (np.arange(nz) + .5) * PASO)
    Y, NY, NXx, NZz = np.full(X.shape, -9.0), np.zeros(X.shape), np.zeros(X.shape), np.zeros(X.shape)
    roca, capa, grupo = np.zeros(X.shape, bool), np.full(X.shape, -1), np.full(X.shape, -1)
    ab = Vector((0, -1, 0))
    for j in range(nz):
        for i in range(nx):
            o = Vector((X[j, i], 60, Z[j, i]))
            for k in ('suelo', 'roca'):
                p, n, t, _ = T._cima[k].ray_cast(o, ab, 80)
                if p is None:
                    continue
                if k == 'suelo':
                    capa[j, i], grupo[j, i] = h.capa[t], h.g[t]
                if p.y > Y[j, i] + (.02 if k == 'roca' else 0):
                    s = 1 if n.y >= 0 else -1
                    Y[j, i], NXx[j, i], NY[j, i], NZz[j, i], roca[j, i] = p.y, n.x * s, n.y * s, n.z * s, k == 'roca'
    f, c = P.casilla(X, Z)
    dentro = (X > P.X0) & (X < P.AMBITO[2]) & (Z > P.Z0) & (Z < P.AMBITO[3])
    anda = (P.rejilla('anda')[f, c] > 0) & dentro
    for e in P.EXACTAS:                                    # rampas y llanos, enteros
        for k in ([P._exacta(e, X.ravel(), Z.ravel())[0].reshape(X.shape)] if e['tipo'] != 'interior' else []):
            anda |= k
    obra = np.zeros(X.shape, bool)
    for p in P.PIEZAS:
        if p['tipo'] not in ('matorral', 'escalera', 'senda', 'bancal', 'repisa', 'paso', 'roca de fondo', 'cresta de roca'):
            obra |= P.dentro(p['poligono'], X, Z)
    casa = np.zeros(X.shape, bool)
    for p in D.catastro()['partes']:
        q = [tuple(v[:2]) for v in p['anillos'][0]]
        xs, zs = [v[0] for v in q], [v[1] for v in q]
        if min(xs) < x1 and max(xs) > x0 and min(zs) < z1 and max(zs) > z0:
            casa |= P.dentro(q, X, Z)
    mato = np.zeros(X.shape, bool)
    for p in P.de_tipo('matorral'):
        mato |= P.dentro(p['poligono'], X, Z)
    pavimento = (capa >= 0) & ~roca
    gy, gx = np.gradient(Y, PASO)
    salto = np.hypot(gx, gy)                               # una visera o un corte: la mata no se planta a caballo
    c = SimpleNamespace(x0=x0, z0=z0, X=X, Z=Z, Y=Y, N=np.stack([NXx, NY, NZz], -1), roca=roca, capa=capa, anda=anda, obra=obra, casa=casa, mato=mato & ~anda & ~obra, pavimento=pavimento, salto=salto)
    c.d_anda, c.d_obra, c.d_casa, c.d_pav = _distancia(anda), _distancia(obra), _distancia(casa), _distancia(pavimento & ~roca)
    c.capas = T.planta().capas
    return c


def en(c, A, x, z):
    return A[min(A.shape[0] - 1, max(0, int((z - c.z0) / PASO))), min(A.shape[1] - 1, max(0, int((x - c.x0) / PASO)))]


def _inclina(n, k=.55, tope=.55):
    """Normal a medio camino entre la cuesta y la vertical."""
    v = [n[0] * k, max(n[1], .2), n[2] * k]
    h = math.hypot(v[0], v[2]) / v[1]
    if h > tope:
        v[0], v[2] = v[0] * tope / h, v[2] * tope / h
    m = math.sqrt(sum(q * q for q in v))
    return [round(q / m, 4) for q in v]


# ------------------------------------------------------------------------------------------------ pinos
def estorbos(ctx):
    """(x, z, radio) de lo que no puede llevar un tronco dentro: salidas, coberturas (las pone cl_juego), vallas y pérgolas (cl_paseo, que va después) y vallas de obra."""
    def tira(x, z, ux, uz, largo, r):                      # un objeto alargado, en círculos seguidos
        n = max(1, math.ceil(largo / .8))
        return [(x + ux * s, z + uz * s, r) for s in (((k + .5) / n - .5) * largo for k in range(n))]
    L = [(a, s, 1.8) for v in P.SALIDAS.values() for a, s in v]
    for q, x, z, g in P.COBERTURAS:
        l, w, _ = P.MEDIDAS.get(q, (1.6, 1.2, 1))
        L += tira(x, z, math.sin(math.radians(g)), math.cos(math.radians(g)), l, w / 2 + .45)
    L += [q for p in ctx.props if p['id'] == 'mp_valla_obra' for q in tira(p['pos'][0], p['pos'][2], math.cos(p['yaw']), -math.sin(p['yaw']), 3.4, .6)]
    try:
        from . import cl_paseo
        pone_ = []
        anota = SimpleNamespace(suelo=ctx.suelo, prop=lambda pid, x, z, yaw=0.0, **k: pone_.append((pid, x, z, yaw)) or True)
        S = SimpleNamespace(y=lambda x, z: float(ctx.suelo(x, z)))
        cl_paseo.vallas(anota, S), cl_paseo.pergolas(anota, S)
        for pid, x, z, g in pone_:
            L += tira(x, z, math.cos(g), -math.sin(g), 2.0, .62) if 'valla' in pid else [(x, z, 2.1)]
    except Exception as e:
        print('[cl_natura] sin las vallas ni las pérgolas del paseo:', e)
    return L


def pinos(ctx, c, suma):
    puestos = []
    evita = estorbos(ctx)
    calle = ('calzada', 'passeig', 'parking_norte', 'aparcamiento', 'fondo_saco')
    sin = []                                               # los que no van: (motivo, x, z)

    def pega(u, w):
        """Por qué no cabe un pino aquí, o None."""
        y = en(c, c.Y, u, w)
        if y < 2.6:
            return 'arena o agua'
        if en(c, c.d_casa, u, w) < 2.0:
            return 'casa'
        if en(c, c.d_obra, u, w) < .6:
            return 'muro u obra'
        if en(c, c.d_anda, u, w) < .75:
            return 'paso'
        q = en(c, c.capa, u, w)
        if not en(c, c.roca, u, w) and q >= 0 and c.capas[q].n in calle:
            return 'calle o acera'
        if en(c, c.salto, u, w) > 1.9:
            return 'corte de roca'
        if any(math.hypot(u - a, w - s) < k for a, s, k in evita):
            return 'salida o cobertura'
        if any(math.hypot(u - a[0], w - a[1]) < 1.7 for a in puestos):
            return 'otro pino'
        return None

    for i, (x, z, alto) in enumerate(P.PINOS):
        if not (c.x0 + 1 < x < c.X[0, -1] - 1 and c.z0 + 1 < z < c.Z[-1, 0] - 1):
            continue
        r = b.azar('calas pino', i)
        # si cae en un sitio de paso, en obra o en una casa, al hueco libre más próximo; si no hay, no va
        sitio = None
        for k in range(90):
            d, g = (0, 0) if not k else (.35 * math.sqrt(k), k * 2.399963)
            u, w = x + d * math.cos(g), z + d * math.sin(g)
            if pega(u, w) is None:
                sitio = (u, w, en(c, c.Y, u, w))
                break
        if sitio is None:
            suma['pinos sin sitio'] += 1
            sin.append((pega(x, z), round(x, 1), round(z, 1)))
            continue
        u, w, y = sitio
        lejos = en(c, c.d_anda, u, w)
        # cuesta a escala del árbol
        gx = (en(c, c.Y, u + 3, w) - en(c, c.Y, u - 3, w)) / 6
        gz = (en(c, c.Y, u, w + 3) - en(c, c.Y, u, w - 3)) / 6
        cuesta = math.hypot(gx, gz)
        h = min(13.0, max(5.2, alto))
        pid, yaw = None, r.uniform(0, 2 * math.pi)
        if cuesta > .28 and h > 6.5:
            e = min(1.15, max(.78, h / ALTO['mp_pino_03']))
            vx, vz = -gx / cuesta + .55, -gz / cuesta      # cuesta abajo y tirando al mar
            for giro in (0, .35, -.35, .7, -.7, 1.1, -1.1, 1.6, -1.6):
                a = math.atan2(vz, vx) + giro
                ca, sa = math.cos(a), math.sin(a)
                if en(c, c.d_casa, u + 5.4 * e * ca, w + 5.4 * e * sa) < 3.4 * e:
                    continue
                if any(en(c, c.d_obra, u + s * e * ca, w + s * e * sa) < .3 for s, t in TRONCO_03 if t < 3):    # que no salga por la cara de un muro
                    continue
                if all(en(c, c.d_anda, u + s * e * ca, w + s * e * sa) > .7 or y + t * e - en(c, c.Y, u + s * e * ca, w + s * e * sa) > 2.5 for s, t in TRONCO_03):
                    pid, yaw = 'mp_pino_03', -a
                    break
        if pid is None:
            if h < 7.2:
                pid = 'mp_pino_05'
            else:
                pid = 'mp_pino_04' if r.random() < .8 or lejos < 30 else 'mp_pino_01'
            e = min(1.2, max(.72, h / ALTO[pid]))
            dc = en(c, c.d_casa, u, w)
            if dc < 3.3 * e:                               # al lado de una casa, el que cabe
                pid, e = 'mp_pino_05', min(.9, max(.6, dc / 2.6))
        ctx.prop(pid, u, w, yaw, y=y - min(.30, .16 * cuesta), escala=round(e * r.uniform(.94, 1.06), 3), **({} if lejos < 16 else dict(nocol=True) if pid != 'mp_pino_01' else {}))
        puestos.append((u, w, y, pid, e, yaw, cuesta, lejos))
        suma[pid] += 1
    print('[cl_natura] pinos del trazado que no van (ni a 3,3 m de su sitio): ' + '; '.join(f'{k} {sum(q[0] == k for q in sin)}: ' + ' '.join(f'({x}, {z})' for m, x, z in sin if m == k) for k in sorted({q[0] for q in sin})))
    linde(ctx, c, puestos, suma)
    return puestos


COPA = {'mp_pino_01': (0, 8.0, 3.5, 2.2), 'mp_pino_03': (5.0, 8.0, 3.8, 2.1), 'mp_pino_04': (0, 8.9, 4.0, 2.1), 'mp_pino_05': (0, 5.3, 3.1, 1.5)}   # centro (hacia +X, cota), radio y media altura


def _sombra(sol, X, Y, Z, pid, x, y, z, e, yaw):
    """Casillas (X, Y, Z) a las que la copa quita el sol."""
    o, h, r, v = COPA.get(pid, COPA['mp_pino_01'])
    q = np.array((r, v, r)) * e
    s = (np.stack([X, Y, Z], -1) - (x + o * e * math.cos(yaw), y + h * e, z - o * e * math.sin(yaw))) / q
    d = np.array(sol) / q
    k = s @ d
    return k * k > (d @ d) * ((s * s).sum(-1) - 1)


def _parterres():
    from . import cl_tapias as T
    Z_ = [T.Pieza(i, p) for i, p in enumerate(P.PIEZAS) if p['tipo'] in T.GRUPO or p['tipo'] == 'seto']
    T._ingletes(Z_)
    return [z for z in Z_ if z.tipo == 'parterre'], [p['poligono'] for p in P.de_tipo('celosía')]


def _tierra(z, v):
    return z.cima(v) - 1.40 + TIERRA + .01


def linde(ctx, c, puestos, suma):
    """Los de la linde del paseo por el lado del mar: su copa queda por encima de quien pasea y, con el sol de la mañana de frente, tiende sobre la losa la sombra moteada.
    Se elige cada vez el sitio libre que más losa al sol cubre; ninguno en el paso, en obra ni a menos de 3 m de una casa."""
    sol = np.array((math.cos(SOL[0]) * math.sin(SOL[1]), math.sin(SOL[0]), -math.cos(SOL[0]) * math.cos(SOL[1])))
    m = (c.anda | c.pavimento) & (c.Y > 17.2) & (c.Y < 21) & (c.X > -74) & (c.X < -24) & (c.Z > 8) & (c.Z < 148)
    m[1::2] = m[:, 1::2] = False                           # una de cada cuatro casillas: 1 m²
    X, Y, Z = c.X[m], c.Y[m], c.Z[m]
    al_sol = np.ones(len(X), bool)
    for p in puestos:
        al_sol &= ~_sombra(sol, X, Y, Z, p[3], p[0], p[2], p[1], p[4], p[5])
    antes = 1 - al_sol.mean()
    libre = (c.d_anda > .8) & (c.d_obra > .55) & (c.d_casa > 3.0) & (c.salto < 1.7) & ~(c.pavimento & c.anda) & (c.Y > 12.5) & (c.Y < 21) & (c.X > -72) & (c.X < -18) & (c.Z > 6) & (c.Z < 152)
    for i, n in enumerate(c.capas):
        if n.n in ('calzada', 'passeig', 'parking_norte', 'aparcamiento', 'fondo_saco'):
            libre &= (c.capa != i) | c.roca
    q = np.argwhere(libre)
    sitios = [(float(c.X[j, i]), float(c.Z[j, i]), float(c.Y[j, i])) for j, i in q[((q * (1, 7)).sum(1) % 3) == 0]]
    # y en la tierra de los parterres, al lado de la celosía: la franja de copas más próxima a la losa
    par, cel = _parterres()
    for p in par:
        for v in np.arange(1.0, p.L - .9, .7):
            for o in (-.62, 0, .62):
                x, z = p.pt(float(v), o)
                if x < -18 and not any(P.dentro([(a + k * .28, w + h * .28) for a, w in e], x, z) for e in cel for k, h in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    sitios.append((x, z, _tierra(p, float(v))))
    evita = estorbos(ctx)
    n = 0
    while n < 38 and sitios and al_sol.mean() > .665:      # por elipsoides sale un cuarto más de sombra que con las copas de verdad: esto es un 27–28 % medido con rayos
        mejor = (15.0, None)                               # menos de 15 m² no paga otro árbol
        vivos = []
        for x, z, y in sitios:
            if any(math.hypot(x - a[0], z - a[1]) < 3.6 for a in puestos) or any(math.hypot(x - a, z - s) < k for a, s, k in evita):
                continue
            e = min(1.25, max(.85, (21.6 - y + 2.0) / 6.8))    # que la copa no tape la vista a quien está de pie
            g = int((_sombra(sol, X, Y, Z, 'mp_pino_04', x, y, z, e, 0) & al_sol).sum())
            if g > 5:
                vivos.append((x, z, y))
            if g > mejor[0]:
                mejor = (g, (x, z, y, e))
        if mejor[1] is None:
            break
        x, z, y, e = mejor[1]
        yaw = b.azar('calas linde', n).uniform(0, 6.283)
        ctx.prop('mp_pino_04', x, z, yaw, y=y - .08, escala=round(e, 3))
        puestos.append((x, z, y, 'mp_pino_04', e, yaw, .1, en(c, c.d_anda, x, z)))
        al_sol &= ~_sombra(sol, X, Y, Z, 'mp_pino_04', x, y, z, e, yaw)
        suma['mp_pino_04'] += 1
        n += 1
        sitios = vivos
    print(f'[cl_natura] sombra de pino sobre el paseo: {antes:.0%} -> {1 - al_sol.mean():.0%} de {len(X)} m², con {n} pinos más')


# ------------------------------------------------------------------------------------------------ matorral
#          id                radio  al paso  pendiente  (escala)      peso en matorral, fuera
MATAS = (('mp_matorral_01', 1.16, 1.20, 1.25, (.80, 1.18), .78, .20),
         ('mp_matorral_02', 1.02, 1.05, 1.35, (.80, 1.20), .80, .30),
         ('mp_palmito_01', .78, .85, 1.25, (.75, 1.15), .45, .15),
         ('mp_matorral_01', 1.16, 1.20, 1.35, (.46, .66), .40, .12),
         ('mp_esparto', .58, .60, 1.60, (.65, 1.05), .24, .17),
         ('mp_mata_seca', .52, .55, 1.60, (.60, 1.05), .40, .22),
         ('mp_pasto_seco', .46, .40, 1.50, (.80, 1.30), .35, .30))
ALTO_MATA = {'mp_matorral_01': 2.05, 'mp_matorral_02': 1.25, 'mp_palmito_01': 1.30, 'mp_esparto': .95, 'mp_mata_seca': .85, 'mp_pasto_seco': .60}   # lo que tapan de verdad, a escala 1
CERCA = {'mp_esparto': 7, 'mp_mata_seca': 24, 'mp_pasto_seco': 16}     # sin tercer nivel de detalle: solo donde se llegan a ver de cerca


def vista_mirador(x, z):
    """Cota que no puede pasar una mata delante de la tarima del paseo, el único puesto de arriba desde el que se ve la playa (lo pide A). None = sin límite."""
    return 19.3 - (x + 50) * 1.1 / 6 if -50.4 < x < -42.6 and 92.2 < z < 99.3 else None


def matorral(ctx, c, arboles, suma):
    """De la mata grande a la pequeña, cada una donde cabe entre las anteriores."""
    nz, nx = c.X.shape
    libre = ~c.anda & ~c.obra & ~c.casa & ~c.pavimento & (c.Y > 3.1) & (c.N[..., 1] > .42)
    libre &= (c.capa != -2) | c.roca | c.mato              # en la arena no crece
    for a, s, k in estorbos(ctx):                          # ni dentro de una barca, un tronco o una jardinera
        libre &= np.hypot(c.X - a, c.Z - s) > k - .1
    mancha = D.ruido(c.X, c.Z, 9.0, 77) if hasattr(D, 'ruido') else np.zeros(c.X.shape)
    celda, T = 1.6, {}
    for x, z, _, _, e, *_ in arboles:
        T.setdefault((int(x / celda), int(z / celda)), []).append((x, z, .30))
    for n, (pid, rad, paso, cae, esc, pm, pf) in enumerate(MATAS):
        r = b.azar('calas mata', pid, n)
        L = [(j, i) for j, i in np.argwhere(libre & (c.d_anda > paso * esc[0]) & (c.salto < cae) & (c.d_obra > paso * .6) & (c.d_casa > paso * .8)).tolist()]
        r.shuffle(L)
        for j, i in L:
            d = c.d_anda[j, i]
            dentro = c.mato[j, i]
            p = pm if dentro else pf * (1 if d < 14 else .6 if d < 26 else .28) * (.55 if c.roca[j, i] else 1)
            m = mancha[j, i]
            p *= 1 + .7 * m * (1 if n % 2 else -1)          # corros de una cosa y de otra
            if dentro and d < 3.2 and n < 2:
                p = 1                                       # el borde, cerrado: que se vea que por ahí no se pasa
            if d > CERCA.get(pid, 99) or r.random() > p:
                continue
            e = r.uniform(*esc)
            if d < paso * e:
                e = max(esc[0], d / paso)
            tope = vista_mirador(c.X[j, i], c.Z[j, i])
            if tope is not None:
                e = min(e, (tope - c.Y[j, i]) / ALTO_MATA[pid])
                if e < min(.45, esc[0]):
                    continue
            x, z = c.X[j, i] + r.uniform(-.24, .24), c.Z[j, i] + r.uniform(-.24, .24)
            a, s = int(x / celda), int(z / celda)
            if any(math.hypot(x - q[0], z - q[1]) < .74 * (rad * e + q[2]) for u in (-1, 0, 1) for v in (-1, 0, 1) for q in T.get((a + u, s + v), ())):
                continue
            T.setdefault((a, s), []).append((x, z, rad * e))
            N = c.N[j, i]
            t = math.hypot(N[0], N[2]) / N[1]
            ctx.prop(pid, x, z, r.uniform(0, 6.283), y=float(c.Y[j, i]) - min(.30, .30 * t * rad * e) - .02, escala=round(e, 3), **({'up': _inclina(N)} if t > .12 else {}))
            suma[pid] += 1


# ------------------------------------------------------------------------------------------------ parterres
def parterres(ctx, arboles, suma):
    Z_, cel = _parterres()
    for z in Z_:
        r = b.azar('calas parterre', z.i)
        y = lambda v: _tierra(z, v)  # noqa: E731
        libre = z.w / 2 - .30                               # de la tierra al murete
        v, k = r.uniform(.5, .9), 0
        while v < z.L - .45:
            o = r.uniform(-.25, .25) * libre
            x, w = z.pt(v, o)
            if any(math.hypot(x - q[0], w - q[1]) < .75 for q in arboles):
                v += .5
                continue
            caña = any(P.dentro([(q[0] + (q[0] - x) * .0, q[1]) for q in a], x, w) for a in cel)
            if k % 3 != 2:
                e = r.uniform(.62, .86)
                ctx.prop('mp_pita_01', x, w, r.uniform(0, 6.283), y=y(v) - .05, escala=round(e * (.85 if caña else 1), 3), nocol=True)
                suma['mp_pita_01'] += 1
                v += r.uniform(1.25, 1.75)
            else:
                pid = r.choice(('mp_palmito_01', 'mp_esparto', 'mp_matorral_02', 'mp_esparto'))
                ctx.prop(pid, x, w, r.uniform(0, 6.283), y=y(v) - .03, escala=round({'mp_palmito_01': .74, 'mp_esparto': .72, 'mp_matorral_02': .58}[pid] * r.uniform(.9, 1.1), 3), nocol=True)
                suma[pid] += 1
                v += r.uniform(1.0, 1.4)
            k += 1
        for _ in range(int(z.L * 1.1)):                     # lo que nace solo
            v, o = r.uniform(.35, z.L - .35), r.choice((-1, 1)) * r.uniform(.5, 1.0) * libre
            x, w = z.pt(v, o)
            pid = r.choice(('mp_pasto_seco', 'mp_hierba_01', 'mp_pinaza_01', 'mp_pinaza_01'))
            ctx.prop(pid, x, w, r.uniform(0, 6.283), y=y(v) + .02, escala=round(r.uniform(.55, .85), 3), nocol=True)
            suma[pid] += 1


# ------------------------------------------------------------------------------------------------ lo que hay por el suelo
def pinocha(ctx, c, arboles, suma):
    """Agujas bajo las copas: cordones que el viento arrima al pie de muros, bordillos y parterres, y corros pequeños sueltos en la losa, la tarima y la tierra. En los peldaños, no."""
    esc = P.de_tipo('escalera')
    gz, gx = np.gradient(c.d_obra)

    def una(u, w, e):
        if en(c, c.d_anda, u, w) > 1.2 or en(c, c.obra, u, w) or en(c, c.casa, u, w) or en(c, c.capa, u, w) == -2:
            return
        if any(P.dentro(p['poligono'], u, w) for p in esc) or en(c, c.salto, u, w) > .5:
            return
        s = float(ctx.suelo(u, w))
        if abs(s - en(c, c.Y, u, w)) > .25:
            return
        n = (float(ctx.suelo(u - .5, w)) - float(ctx.suelo(u + .5, w)), 1.0, float(ctx.suelo(u, w - .5)) - float(ctx.suelo(u, w + .5)))
        ctx.prop('mp_pinaza_01', u, w, r.uniform(0, 6.283), y=s + .010 + r.uniform(0, .006), escala=round(e, 3), up=_inclina(n, 1.0, .6), nocol=True)
        suma['mp_pinaza_01'] += 1

    for k, (x, z, y, pid, e, yaw, cuesta, lejos) in enumerate(arboles):
        if lejos > 6:
            continue
        r = b.azar('calas pinocha', k)
        cx, cz = (x + 5.0 * e * math.cos(-yaw), z + 5.0 * e * math.sin(-yaw)) if pid == 'mp_pino_03' else (x, z)
        puestas = 0
        for _ in range(40):
            g, d = r.uniform(0, 6.283), 4.6 * e * math.sqrt(r.random())
            u, w = cx + d * math.cos(g), cz + d * math.sin(g)
            if puestas > 2 or not .5 <= en(c, c.d_obra, u, w) <= 1.0 or en(c, c.d_anda, u, w) > .1:
                continue
            a = math.atan2(en(c, gx, u, w), -en(c, gz, u, w))                  # a lo largo del pie del muro
            for m in range(r.choice((3, 4, 5, 6))):
                una(u + m * .42 * math.cos(a) + r.uniform(-.08, .08), w + m * .42 * math.sin(a) + r.uniform(-.08, .08), r.uniform(.38, .78))
            puestas += 1
        for _ in range(7):
            g, d = r.uniform(0, 6.283), 4.0 * e * math.sqrt(r.random())
            una(cx + d * math.cos(g), cz + d * math.sin(g), r.uniform(.28, .62))


def raices(ctx, c, arboles, suma):
    """El pino del borde enseña las raíces por el corte."""
    n = 0
    for k, (x, z, y, pid, e, yaw, cuesta, lejos) in enumerate(arboles):
        if not (.22 < cuesta < 1.1) or lejos > 9 or n >= 26:
            continue
        r = b.azar('calas raiz', k)
        N = c.N[int((z - c.z0) / PASO), int((x - c.x0) / PASO)]
        if N[1] < .55:
            continue
        ctx.prop('mp_raices_ladera', x, z, r.uniform(0, 6.283), y=y - .03, escala=round(.62 * e, 3), up=_inclina(N, 1.0, 1.1), nocol=True)
        suma['mp_raices_ladera'] += 1
        n += 1


def bloques(ctx, c, arboles, suma):
    """Pedazos caídos al pie de la pared, sobre todo del lado de la arena."""
    r = b.azar('calas bloques')
    alto = np.zeros(c.Y.shape)                              # cuánta pared hay a menos de 2,5 m
    for dj in range(-5, 6, 2):
        for di in range(-5, 6, 2):
            alto = np.maximum(alto, np.roll(np.roll(c.Y, dj, 0), di, 1) - c.Y)
    pie = ~c.roca & ~c.obra & ~c.casa & (alto > 1.8) & (c.salto < .8) & (c.Y > .25) & (c.d_pav > 1.5)
    L = np.argwhere(pie).tolist()
    r.shuffle(L)
    hecho = []
    for j, i in L:
        x, z = c.X[j, i] + r.uniform(-.2, .2), c.Z[j, i] + r.uniform(-.2, .2)
        if any(math.hypot(x - q[0], z - q[1]) < q[2] for q in hecho) or any(P.dentro(p['poligono'], x, z) for p in P.de_tipo('escalera', 'senda', 'bancal', 'paso', 'repisa')):
            continue
        if any(math.hypot(x - q[0], z - q[1]) < 1.3 for q in arboles):
            continue
        d = c.d_anda[j, i]
        arena = c.capa[j, i] == -2
        grande = d > .9 and r.random() < .5
        pid = 'mp_bloque_01' if grande else 'mp_bloque_02'
        e = r.uniform(.8, 1.35) if grande else r.uniform(.35, .75)
        y = float(c.Y[j, i])
        ctx.prop(pid, x, z, r.uniform(0, 6.283), y=y - .05, escala=round(e, 3), up=_inclina((r.uniform(-.3, .3), 1, r.uniform(-.3, .3)), 1.0), **({'nocol': True} if not grande else {}))
        suma[pid] += 1
        for _ in range(r.randrange(1, 4) if d < 6 else 0):  # y sus esquirlas
            g, s = r.uniform(0, 6.283), r.uniform(.5, 1.3)
            u, w = x + s * math.cos(g), z + s * math.sin(g)
            if not en(c, c.roca, u, w) and not en(c, c.obra, u, w) and en(c, c.salto, u, w) < .8:
                ctx.prop('mp_bloque_02', u, w, r.uniform(0, 6.283), y=float(en(c, c.Y, u, w)) - .03, escala=round(r.uniform(.16, .34), 3), up=_inclina((r.uniform(-.4, .4), 1, r.uniform(-.4, .4)), 1.0), nocol=True)
                suma['mp_bloque_02'] += 1
        hecho.append((x, z, 2.1 if arena else 3.2))
        if len(hecho) > 130:
            break


def raya(z):
    """Dónde moja el mar en calma a esta z: el primer metro con el lecho por debajo de 0 a partir de la orilla de la arena."""
    x = float(P.orilla(z)) - 3.0
    while x < 109 and float(P.fondo(x, z)) > .02:
        x += .2
    return x


def orilla(ctx, c, suma):
    """Lo que el mar deja en la arena: cantos en la rompiente, y también dentro del agua donde se entra en ella; el cordón de conchas y trocitos en la línea de la última ola;
    y la posidonia un poco más arriba, donde la dejó el temporal. Todo cuelga de la línea del agua (`raya`), que es la de cl_plano."""
    r = b.azar('calas orilla')
    zs = np.arange(64.0, 166.0, .5)
    agua = np.array([raya(z) for z in zs])
    X = lambda z: float(np.interp(z, zs, agua))  # noqa: E731
    rumbo = lambda z: -math.atan2(1, (X(z + 1.5) - X(z - 1.5)) / 3)  # noqa: E731      (el largo del objeto, X, a lo largo de la orilla)
    bano = lambda z: 68 < z < 101.5 or 142.5 < z < 161  # noqa: E731                     donde el límite entra en el mar
    rocas = [(x, z) for q, x, z, _ in P.COBERTURAS if q.startswith('roca')]
    playa = lambda x, z, lo, hi: x < c.X[0, -1] and not en(c, c.roca, x, z) and en(c, c.capa, x, z) == -2 and lo < en(c, c.Y, x, z) < hi  # noqa: E731

    def canto(x, z, e, dy=-.012):
        pone(ctx, c, 'mp_cantos_01', x, z, r.uniform(0, 6.283), e, dy)
        suma['mp_cantos_01'] += 1

    for z in np.arange(66.0, 165.0, 1.15):
        m = math.sin(z * .31) + math.sin(z * .83 + 1)       # a corros, no en fila
        if m < -.3 and r.random() < .7:
            continue
        x = X(z) + r.uniform(-2.5, .9)
        if playa(x, z, -.35, 1.3):
            canto(x, z, r.uniform(.8, 1.35))
    for z in np.arange(66.5, 164.0, .95):                   # el escalón de la rompiente: los gordos, ya bajo el agua, y más donde se baña uno
        if r.random() > (.80 if bano(z) else .30) * (1 if math.sin(z * .31 + .8) > -.5 else .35):
            continue
        x = X(z) + r.triangular(.3, 5.5, 1.3)
        if playa(x, z, -1.0, .12):
            canto(x, z, r.uniform(1.0, 1.75), -.02)
    for x, z in rocas:                                     # y al pie de las rocas sueltas
        for _ in range(2):
            g = r.uniform(0, 6.283)
            u, w = x + 2.3 * math.cos(g), z + 2.3 * math.sin(g)
            if not en(c, c.roca, u, w) and en(c, c.capa, u, w) == -2:
                canto(u, w, r.uniform(.6, 1.0), -.02)
    z = 66.0                                                # conchas: la línea de la última ola y, a trozos, la de antes
    while z < 164:
        z += r.uniform(1.1, 2.7) if bano(z) else r.uniform(2.2, 5.0)
        for d, p in ((1.25 + .35 * math.sin(z * .7), 1.0), (2.9 + .5 * math.sin(z * .43 + 1), .42)):
            x = X(z) - d + r.uniform(-.18, .18)
            if r.random() < p and playa(x, z, .05, 1.5):
                pone(ctx, c, 'mp_conchas_01', x, z, rumbo(z) + (math.pi if r.random() < .5 else 0) + r.uniform(-.12, .12), r.uniform(.82, 1.25), .004)
                suma['mp_conchas_01'] += 1
    for fila, (aire, paso, tope) in enumerate(((3.9, 1.5, 1.15), (6.0, 2.6, .8))):       # el último temporal y, más arriba, lo que queda del anterior
        z = 66.0
        while z < 162:
            z += r.uniform(.6, 1.4) * paso
            if math.sin(z * .19 + 2 + fila * 2.1) < -.30 + .4 * fila:                    # a tramos
                continue
            x = X(z) - aire + .8 * math.sin(z * .55 + fila) + r.uniform(-.5, .5)
            if playa(x, z, .16, 1.9):
                pone(ctx, c, 'mp_posidonia_01', x, z, rumbo(z) + r.uniform(-.45, .45), r.uniform(.42, 1.0) * tope, -.025)
                suma['mp_posidonia_01'] += 1
    for z in np.arange(67.0, 163.0, 3.4):                   # jirones sueltos que va y vuelve la ola
        x = X(z) + r.uniform(-1.4, 1.0)
        if r.random() < .5 and playa(x, z, -.3, .5):
            pone(ctx, c, 'mp_posidonia_01', x, z, rumbo(z) + r.uniform(-.8, .8), r.uniform(.20, .40), -.022)
            suma['mp_posidonia_01'] += 1


def pone(ctx, c, pid, x, z, yaw, e, dy):
    """Pegado a la arena y con su inclinación."""
    s = lambda u, w: float(ctx.suelo(u, w))  # noqa: E731
    n = (s(x - .6, z) - s(x + .6, z), 1.2, s(x, z - .6) - s(x, z + .6))
    ctx.prop(pid, x, z, yaw, y=float(en(c, c.Y, x, z)) + dy, escala=round(e, 3), up=_inclina(n, 1.0, .6), nocol=True)


def colgantes(ctx, c, suma):
    """Donde la roca acaba en el aire: la mata nace arriba y cuelga por delante de la visera."""
    from . import cl_terreno as T
    r = b.azar('calas colgantes')
    L = np.argwhere((c.salto > 1.6) & (c.Y > 4.0) & (c.d_obra > .7) & (c.d_casa > 1.2)).tolist()
    r.shuffle(L)
    hecho = []
    for j, i in L:
        x, z = float(c.X[j, i]), float(c.Z[j, i])
        if any(math.hypot(x - q[0], z - q[1]) < q[2] for q in hecho):
            continue
        dx, dz = [-float(np.gradient(c.Y[j - 2:j + 3, i - 2:i + 3], PASO)[k][2, 2]) if 2 <= j < c.Y.shape[0] - 3 and 2 <= i < c.Y.shape[1] - 3 else 0 for k in (1, 0)]
        m = math.hypot(dx, dz)
        if m < 1.2:
            continue
        dx, dz = dx / m, dz / m
        a = T.cima(x - dx * .9, z - dz * .9)
        f = T.cima(x + dx * 1.1, z + dz * 1.1)
        if not a or not f or a[0] - f[0] < 1.9 or a[1][1] < .75:
            continue
        s0, s1 = -.9, 1.1                                  # el borde, a 2 cm
        for _ in range(7):
            s = (s0 + s1) / 2
            q = T.cima(x + dx * s, z + dz * s)
            if q and a[0] - q[0] < .45:
                s0, a = s, q
            else:
                s1 = s
        u, w = x + dx * s0, z + dz * s0
        if en(c, c.d_anda, u, w) < .5 and a[0] - float(ctx.suelo(u, w)) < .6:
            continue                                       # sería en medio de un paso
        alto = a[0] - f[0]
        pid = 'mp_colgante_01' if alto > 2.6 and r.random() < .65 else 'mp_colgante_02'
        ctx.prop(pid, u - dx * .04, w - dz * .04, math.atan2(dx, dz) + r.uniform(-.2, .2), y=a[0] + .01, escala=round(r.uniform(.8, 1.3), 3), nocol=True)
        suma[pid] += 1
        hecho.append((x, z, r.uniform(2.0, 4.6)))
        if len(hecho) >= 150:
            break


def asienta(ctx, n0, arboles):
    """La cota sale de una casilla de medio metro: en el canto de un corte la planta quedaba en el aire. Aquí cada una baja al suelo que tiene de verdad debajo."""
    from . import cl_terreno as T
    n = 0
    for p in ctx.props[n0:]:
        x, y, z = p['pos']
        pino = 'pino' in p['id']
        d = (.16 if pino else .10) * p['scale']
        S = [q[0] for q in (T.cima(x + a, z + s) for a, s in ((0, 0), (d, 0), (-d, 0), (0, d), (0, -d))) if q]
        if not S or y - min(S) < (.30 if pino else .12):
            continue
        q = round(min(S) - (.10 if pino else .05), 3)
        p['pos'] = [x, q, z]
        n += 1
        if pino:
            for k, a in enumerate(arboles):
                if abs(a[0] - x) < .01 and abs(a[1] - z) < .01:
                    arboles[k] = (a[0], a[1], q + .05) + tuple(a[3:])
    print(f'[cl_natura] {n} plantas del canto de un corte, bajadas a su suelo')


def construir(B, ctx):
    if getattr(ctx, 'solo_desgaste', False):
        return
    suma = Counter()
    c = campo()
    n0 = len(ctx.props)
    A = pinos(ctx, c, suma)
    matorral(ctx, c, A, suma)
    asienta(ctx, n0, A)
    parterres(ctx, A, suma)
    pinocha(ctx, c, A, suma)
    raices(ctx, c, A, suma)
    bloques(ctx, c, A, suma)
    orilla(ctx, c, suma)
    colgantes(ctx, c, suma)
    # nada dentro de un edificio, ni a menos de 60 cm de sus muros, ni con la copa atravesándolos (había esparto, un palmito y ramas de matorral en el garaje)
    COPA = {'mp_matorral_01': 1.3, 'mp_matorral_02': 1.15, 'mp_palmito_01': 1.15}
    CASAS = [(min(a for a, _ in q), min(c for _, c in q), max(a for a, _ in q), max(c for _, c in q)) for q in (p['poligono'] for p in P.de_tipo('interior'))]
    for p in ctx.props[n0:]:
        m = max(.6, COPA.get(p['id'], 0) * p.get('scale', 1))
        if 'pino' not in p['id'] and any(a - m < p['pos'][0] < e + m and z - m < p['pos'][2] < w + m for a, z, e, w in CASAS):
            ctx.props.remove(p)
            suma['quitadas de un edificio'] += 1
    print(f'[cl_natura] {len(ctx.props) - n0} objetos: ' + ', '.join(f'{k} {v}' for k, v in suma.most_common()))
