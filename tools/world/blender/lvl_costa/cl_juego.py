"""Lo que convierte las calas en un escenario: piezas sueltas, coberturas, salidas, cierres invisibles, salas de reflejos, cámaras de menú y minimapa.

Todo sale del trazado probado (cl_plano.py): aquí no se decide dónde va nada, solo qué objeto lleva cada sitio.

  CLASES    clase del trazado → (ids del kit que se alternan, material del volumen de respeto, superficie al andar y al disparar, apoyo)
  TAPAS     piezas por encima de las que no se anda: paredes invisibles que paran a un cuerpo y dejan pasar balas y granadas
  cierres() lo mismo, de pie, alrededor de las laderas de matorral: por ahí no se baja a la playa

Donde el kit todavía no tiene un objeto sale un volumen liso de la misma medida; si falta un módulo entero, lo suple cl_maqueta.py.
"""
import math
import os
import subprocess
import sys

import numpy as np

from . import base as b
from . import cl_plano as P

# pintura de los coches (lineal): la misma proporción que en la plaza, con más claros, que aquí son de veraneo
CHAPA = [(.60, .60, .585), (.030, .055, .13), (.42, .43, .44), (.30, .27, .22)]
# y la de lo que se varó en la arena: barcas de traca azul, verde, blanca, teja y almagre; patines blancos, amarillos y de azul claro
PINTURA = {
    'coche': CHAPA, 'barca': [(.030, .115, .29), (.045, .20, .13), (.58, .56, .50), (.36, .085, .035), (.045, .22, .27)],
    'patin': [(.62, .60, .55), (.62, .38, .045), (.12, .33, .44)],
}

# clase: (ids, material del volumen de respeto, superficie, apoyo = (largo, ancho) entre los cuatro puntos que tocan el suelo; None: a plomo, hundido lo que pida la cuesta)
CLASES = {
    'roca_alta': (('mp_roca_alta_01', 'mp_roca_alta_02'), 'mp_roca', 'concrete', None),
    'roca': (('mp_roca_01', 'mp_roca_02'), 'mp_roca', 'concrete', None),
    'roca_baja': (('mp_roca_baja_01', 'mp_roca_baja_02', 'mp_roca_baja_03'), 'mp_roca', 'concrete', None),
    'tronco': (('mp_tronco_playa',), 'mp_madera', 'wood', (2.4, .6)),
    'barca': (('mp_barca_01', 'mp_barca_02'), 'mp_madera', 'wood', (2.6, 1.1)),
    'patin': (('mp_patin_01',), 'mp_metal_pintado', 'plastic', (2.0, 1.2)),
    'quiosco': (('mp_quiosco_playa',), 'mp_tabla', 'wood', None),
    'vestuario': (('mp_vestuario',), 'mp_tabla', 'wood', None),
    'tablas': (('mp_tablas_surf',), 'mp_metal_pintado', 'plastic', None),
    'pales': (('mp_pales_obra',), 'mp_ladrillo', 'brick', None),
    'andamio': (('mp_andamio_4m',), 'mp_metal_pintado', 'metal', None),
    'hormigonera': (('mp_hormigonera_camion',), 'mp_metal_pintado', 'metal', (3.6, 1.8)),
    'caseta': (('mp_caseta_obra',), 'mp_metal_pintado', 'metal', None),
    'jardinera': (('mp_jardinera',), 'mp_hormigon', 'concrete', None),
    'banco': (('mp_banco_bloque',), 'mp_hormigon', 'concrete', None),
    'panel': (('mp_panel_info',), 'mp_tabla', 'wood', None),
    'panel_alto': (('mp_panel_canizo', 'mp_panel_canizo_02'), 'mp_tabla', 'wood', None),
    'coche': (('mp_coche_02', 'mp_coche_01', 'mp_coche_03'), 'mp_metal_pintado', 'metal', (2.5, 1.45)),
    'furgoneta': (('mp_furgon_01',), 'mp_metal_pintado', 'metal', (3.3, 1.7)),
    'contenedor': ((), 'mp_metal_pintado', 'metal', None),                        # dos del kit, uno al lado del otro: _contenedores
    'parterre': ((), 'mp_piedra', 'concrete', None),                              # de obra, con su tierra y su mata: _parterre
    'seto': ((), 'mp_tabla', 'grass', None),
}
# las de mampostería, cañizo y verde que hacen otros módulos, sin lo que se salta a propósito
TAPAS = ('tapia', 'muro de contención', 'muro de bancal', 'parterre', 'celosía', 'panel', 'seto', 'jardinera', 'cresta de roca', 'caseta')
MEDIO = (-5.0, 84.0)                                      # adonde se mira al salir


def _eje(rumbo):
    """Largo y ancho de una pieza en planta: vectores (x, z). Rumbo 0 = el largo a lo largo de z."""
    r = math.radians(rumbo)
    return (math.sin(r), math.cos(r)), (math.cos(r), -math.sin(r))


def _baja(ctx, x, z, rumbo, largo, ancho):
    """Cotas del suelo bajo la huella de una pieza: la más baja y la más alta."""
    u, w = _eje(rumbo)
    Y = [float(ctx.suelo(x + u[0] * i * largo + w[0] * j * ancho, z + u[1] * i * largo + w[1] * j * ancho)) for i in (-.45, 0, .45) for j in (-.42, 0, .42)]
    return min(Y), max(Y)


# ------------------------------------------------------------------------------------------------ piezas sueltas
def _del_kit(ctx, clase, x, z, rumbo, i, **k):
    """Pone el objeto que toca; False si el kit todavía no tiene ninguno de los suyos."""
    largo, ancho, alto = P.MEDIDAS[clase]
    ids, _, _, apoyo = CLASES[clase]
    hay = [q for q in ids if q in ctx.kit]
    if not hay:
        for q in ids[:1]:
            ctx.prop(q, x, z)                              # solo para que lo apunte como pendiente
        return False
    pid = hay[i % len(hay)]
    sx, _, sz = ctx.kit[pid].get('size') or (ancho, alto, largo)
    yaw = math.radians(rumbo) - (math.pi / 2 if sx > sz else 0.0)          # unos traen el largo en x y otros en z
    r = b.azar('calas', clase, i)
    if r.random() < .5:                                    # la otra mitad, vuelta: dos iguales no enseñan el mismo lado
        yaw += math.pi
    abajo, arriba = _baja(ctx, x, z, rumbo, largo, ancho)
    if apoyo:
        # (largo, ancho) del contrato van con el frente a +Z; si el objeto trae el largo en x, se cambian
        a = apoyo if sz >= sx else apoyo[::-1]
        return ctx.prop(pid, x, z, yaw, apoyo=a, **k)
    hunde = .10 if clase.startswith('roca') else 0.0       # la roca asoma de la arena, no está posada en ella
    return ctx.prop(pid, x, z, yaw, y=abajo + min(.12, (arriba - abajo) * .3) - hunde, **k)


def _liso(B, ctx, clase, x, z, rumbo):
    """Volumen de respeto de la misma medida, mientras no llega el objeto."""
    largo, ancho, alto = P.MEDIDAS[clase]
    _, mat, sup, _ = CLASES[clase]
    abajo, _ = _baja(ctx, x, z, rumbo, largo, ancho)
    y = float(ctx.suelo(x, z))
    B.obox(mat, (x, abajo - .15, z), (ancho, y + alto - abajo + .15, largo), math.radians(rumbo), (1, 1, 1, 1), 'vc')
    B.collider_obox((x, round(abajo - .15, 3), z), (ancho, round(y + alto - abajo + .15, 3), largo), round(math.radians(rumbo), 5), sup)


def _contenedores(B, ctx, x, z, rumbo, i):
    """Dos contenedores juntos, cada uno a su aire, con el sitio del tercero vacío: 3,8 m de hueco y uno retirado."""
    if 'mp_contenedor' not in ctx.kit:
        return False
    u, w = _eje(rumbo)
    r = b.azar('calas', 'contenedor', i)
    for s, g in ((-.80, .05), (.80, -.11)):
        ctx.prop('mp_contenedor', x + u[0] * s, z + u[1] * s, math.radians(rumbo) - math.pi / 2 + g + r.uniform(-.03, .03))
    return True


def _parterre(B, ctx, x, z, rumbo, i):
    """Jardinera de obra: cuatro muretes de piedra, tierra y matas."""
    largo, ancho, alto = P.MEDIDAS['parterre']
    u, w = _eje(rumbo)
    en = lambda s, t: (x + u[0] * s + w[0] * t, z + u[1] * s + w[1] * t)  # noqa: E731
    abajo, _ = _baja(ctx, x, z, rumbo, largo, ancho)
    y, g, a = float(ctx.suelo(x, z)) + alto, .24, math.radians(rumbo)
    mat = 'mp_piedra'
    for s, t, L, A in ((0, ancho / 2 - g / 2, largo, g), (0, -ancho / 2 + g / 2, largo, g), (largo / 2 - g / 2, 0, g, ancho - 2 * g), (-largo / 2 + g / 2, 0, g, ancho - 2 * g)):
        q = en(s, t)
        B.obox(mat, (q[0], abajo - .3, q[1]), (A, y - .06 - abajo + .3, L), a, (1, 1, 1, 1), 'lm')
        B.obox('mp_hormigon', (q[0], y - .06, q[1]), (A + (.04 if L > A else 0), .06, L + (.04 if L > A else 0)), a, (1.25, 1.2, 1.1, 1), 'vc')
    Q = [en(s, t) for s, t in ((-largo / 2 + g, -ancho / 2 + g), (largo / 2 - g, -ancho / 2 + g), (largo / 2 - g, ancho / 2 - g), (-largo / 2 + g, ancho / 2 - g))]
    if b.area(Q) < 0:
        Q = Q[::-1]
    b.tapa(B, 'mp_tierra', [Q], y - .14, modo='vc')
    B.collider_obox((x, round(abajo - .3, 3), z), (ancho, round(y - abajo + .3, 3), largo), round(a, 5), 'concrete')
    r = b.azar('calas', 'parterre', i)
    for k, pid in enumerate(('mp_lentisco', 'mp_esparto', 'mp_adelfa')):
        q = en(-.95 + .95 * k, r.uniform(-.1, .1))
        ctx.prop(pid, q[0], q[1], r.uniform(0, 6.28), y=y - .16, escala=(.62, .8, .5)[k])
    return True


# de, a (a lo largo, con el morro hacia el +), bajo, alto, ancho: el perfil que para las balas en lo que no es un cajón
PERFIL = {'furgoneta': ((-2.6, .98, .30, 2.4, 1.98), (.98, 1.45, .30, 1.75, 1.84), (1.45, 2.6, .30, 1.18, 1.90))}


def _choque(B, ctx, clase, x, z, rumbo):
    """Para un objeto del kit que viene sin colisión (los furgones): la pone el mapa. Una caja para andar y otras para las balas, porque la malla es del kit y el mapa no la ve al disparar."""
    largo, ancho, alto = P.MEDIDAS[clase]
    sup, y = CLASES[clase][2], round(_baja(ctx, x, z, rumbo, largo, ancho)[0] - .1, 3)
    if clase not in PERFIL:
        B.collider_obox((x, y, z), (ancho, alto, largo), round(math.radians(rumbo), 5), sup, shoot=True)
        return
    B.collider_obox((x, y, z), (ancho, alto, largo), round(math.radians(rumbo), 5), sup)
    q = ctx.props[-1]
    u, pie = (math.sin(q['yaw']), math.cos(q['yaw'])), q['pos'][1]
    for de, a, v0, v1, w in PERFIL[clase]:
        m = (de + a) / 2
        B.collider_obox((round(x + u[0] * m, 3), round(pie + v0, 3), round(z + u[1] * m, 3)), (w, round(v1 - v0, 3), round(a - de, 3)), q['yaw'], sup, solid=False, shoot=True)


def piezas(B, ctx):
    """Las 88 piezas sueltas del trazado. Devuelve cuántas han salido del kit y cuántas lisas."""
    n, hechas, lisas = {}, 0, {}
    for clase, x, z, rumbo in P.COBERTURAS + [('caseta', 9.5, 143.0, 90)]:
        i = n[clase] = n.get(clase, -1) + 1
        propio = dict(contenedor=_contenedores, parterre=_parterre).get(clase)
        if propio:
            ok = propio(B, ctx, x, z, rumbo, i)
        else:
            ok = _del_kit(ctx, clase, x, z, rumbo, i, **(dict(color=PINTURA[clase][i % len(PINTURA[clase])]) if clase in PINTURA else {}))
        if ok:
            hechas += 1
            pid = ctx.props[-1]['id'] if ctx.props else ''
            if not propio and ctx.kit[pid].get('collider') is None:
                _choque(B, ctx, clase, x, z, rumbo)
        else:
            _liso(B, ctx, clase, x, z, rumbo)
            lisas[clase] = lisas.get(clase, 0) + 1
    return hechas, lisas


# ------------------------------------------------------------------------------------------------ cierres
ALTO_CIERRE, ALTO_TAPA = 8.0, 5.0      # tan altas que a su filo no llega nadie: con 2 m se andaba por encima de ellas, de muro en muro
CADA = 1.0                                                # cada cuánto se vuelve a mirar la cota a lo largo del cierre


def _lamina(B, L, cotas, cada=CADA):
    """Pared invisible y seguida a lo largo de la polilínea L [(x, z)…]; cotas(x, z) → (de, a). Para a un cuerpo; balas, granadas y armas que caen la atraviesan (la
    superficie «cierre» solo cuenta para quien anda o trepa: CollisionWorld.raycast). Tiene que ser seguida: entre hilos sueltos pasaba quien se encaramaba, y ya no salía."""
    V, T = [], []
    for (x0, z0), (x1, z1) in zip(L, L[1:]):
        m = max(1, math.ceil(math.dist((x0, z0), (x1, z1)) / cada - 1e-6))
        for i in range(m + 1):
            x, z = x0 + (x1 - x0) * i / m, z0 + (z1 - z0) * i / m
            y0, y1 = cotas(x, z)
            V += [(x, y0, z), (x, y1, z)]
            if i:
                n = len(V)
                T += [(n - 4, n - 2, n - 1), (n - 4, n - 1, n - 3)]
    b.col_tris(B, V, T, 'cierre')
    return len(T)


def _simplifica(L, tol):
    """Douglas-Peucker sobre índices: deja los vértices que se apartan más de `tol` de la recta."""
    L = np.asarray(L, float)
    queda, pila = {0, len(L) - 1}, [(0, len(L) - 1)]
    while pila:
        i, j = pila.pop()
        if j - i < 2:
            continue
        a, e = L[i], L[j] - L[i]
        q = L[i + 1:j] - a
        n = math.hypot(*e)
        d = np.hypot(*q.T) if n < 1e-9 else np.abs(q[:, 0] * e[1] - q[:, 1] * e[0]) / n
        k = int(d.argmax())
        if d[k] > tol:
            queda.add(i + 1 + k)
            pila += [(i, i + 1 + k), (i + 1 + k, j)]
    return sorted(queda)


def contornos(M):
    """Bordes de una máscara de casillas como polilíneas cerradas de (x, z), y la casilla de fuera de cada lado."""
    sal = {}
    nz, nx = M.shape
    J, I = np.nonzero(M)
    for j, i in zip(J.tolist(), I.tolist()):
        for dj, di, a, c in ((-1, 0, (j, i), (j, i + 1)), (0, 1, (j, i + 1), (j + 1, i + 1)), (1, 0, (j + 1, i + 1), (j + 1, i)), (0, -1, (j + 1, i), (j, i))):
            q = (j + dj, i + di)
            if 0 <= q[0] < nz and 0 <= q[1] < nx and not M[q]:
                sal.setdefault(a, []).append((c, q))
    out = []
    while sal:
        a = next(iter(sal))
        L, F, p = [a], [], a
        while p in sal:
            c, q = sal[p].pop()
            if not sal[p]:
                del sal[p]
            L.append(c)
            F.append(q)
            p = c
            if p == a:
                break
        out.append(([(P.X0 + i * P.PASO, P.Z0 + j * P.PASO) for j, i in L], F))
    return out


def cierres(B, ctx):
    """Alrededor de todo el matorral que no se pisa y de lo que lo rodea hasta un muro, también detrás de los parterres: quien se encarame a uno no sigue ladera abajo.
    Y alrededor del rellano que queda colgado junto a la escalera del segundo lóbulo: los bots no llegan, y desde él se apunta a 150 m, hasta la repisa."""
    S = P.rejilla('suelo')
    Z, X = np.meshgrid(P.Z0 + (np.arange(P.NZ) + .5) * P.PASO, P.X0 + (np.arange(P.NX) + .5) * P.PASO, indexing='ij')
    dentro = P.dentro(P.LIMITE, X, Z)
    M = P.rejilla('no') | (P.rejilla('anda') & ~P.rejilla('unido') & (S > 6) & dentro)
    for p in P.de_tipo('interior'):                        # la planta baja de la torre tampoco está unida (hay un escalón de 70 cm), pero ahí sí se entra
        M &= ~P.dentro(p['poligono'], X, Z) | P.rejilla('no')
    for _ in range(3):
        dentro[1:-1, 1:-1] |= dentro[:-2, 1:-1] | dentro[2:, 1:-1] | dentro[1:-1, :-2] | dentro[1:-1, 2:]

    def cotas(x, z):
        j, i = (int(q) for q in P.casilla(x, z))
        v = S[j - 2:j + 3, i - 2:i + 3]
        return float(v.min()) - .6, float(v.max()) + ALTO_CIERRE

    total = 0
    for L, F in contornos(M):
        ok = np.array([dentro[q] for q in F])
        if len(F) < 8 or not ok.any():
            continue
        if ok.all():
            tramos = [L]
        else:                                              # empieza en uno de fuera, para no partir por la mitad el que cruza el principio
            s = int(np.argmin(ok))
            L, ok = L[s:-1] + L[:s + 1], np.roll(ok, -s)
            c = np.flatnonzero(np.diff(np.concatenate([[0], ok.astype(int), [0]])))
            tramos = [L[i:j + 1] for i, j in zip(c[::2], c[1::2])]
        for q in tramos:
            total += _lamina(B, [q[k] for k in _simplifica(q, .36)], cotas)
    return total


# eje del tronco de cada pino a partir de donde se puede subir uno: (altura, x, z, radio), sin girar ni escalar
TRONCOS = {
    'mp_pino_03': ((.5, .61, .0, .29), (1.0, 1.43, -.04, .26), (1.75, 2.29, -.08, .26), (2.75, 3.12, -.05, .22), (5.5, 4.54, .28, .11)),
    'mp_pino_04': ((.75, .23, .05, .27), (1.5, .22, .14, .24), (2.75, .29, .03, .24), (3.75, .29, -.06, .19), (6.25, .86, .26, .09)),
    'mp_pino_05': ((.25, .12, .03, .16), (.75, .24, .10, .15), (1.25, .24, .0, .14), (2.0, .28, -.05, .12), (3.25, .59, .09, .08)),
}


def _lomos(B, ctx):
    """Por el lomo de un tronco echado se subía andando hasta la copa, y de la copa a cualquier sitio: una hoja de pie a lo largo del lomo, y una cruz en lo alto."""
    total = 0
    for p in ctx.props:
        ejes = TRONCOS.get(p.get('id'))
        if not ejes:
            continue
        x, y, z = p['pos']
        if not P.dentro([(-92, -2), (92, -2), (92, 168), (-92, 168)], x, z):
            continue
        k, c, s = p.get('scale', 1) if isinstance(p.get('scale', 1), (int, float)) else p['scale'][1], math.cos(p['yaw']), math.sin(p['yaw'])
        Q = [(x + (a * c + d * s) * k, z + (-a * s + d * c) * k, y + h * k, r_ * k) for h, a, d, r_ in ejes]
        V, T = [], []
        for (x0, z0, y0, r0), (x1, z1, y1, r1) in zip(Q, Q[1:]):
            n = len(V)
            V += [(x0, y0, z0), (x0, y0 + 2.3, z0), (x1, y1, z1), (x1, y1 + 2.3, z1)]
            T += [(n, n + 2, n + 3), (n, n + 3, n + 1)]
        for xx, zz, yy, r_ in Q[:-1]:                      # y de través, para que tampoco se quede uno de pie a un lado
            n = len(V)
            u = (Q[-1][0] - Q[0][0], Q[-1][1] - Q[0][1])
            l = max(math.hypot(*u), 1e-6)
            w = (-u[1] / l * (r_ + .06), u[0] / l * (r_ + .06))
            V += [(xx - w[0], yy, zz - w[1]), (xx - w[0], yy + 2.0, zz - w[1]), (xx + w[0], yy, zz + w[1]), (xx + w[0], yy + 2.0, zz + w[1])]
            T += [(n, n + 2, n + 3), (n, n + 3, n + 1)]
        b.col_tris(B, V, T, 'cierre')
        total += len(T)
    return total


def tapas(B, ctx):
    """Encima de muros, parterres, celosías y rocas altas no se anda: sin esto, quien se encarama al parterre ve la playa entera, que es justo lo que el parterre evita.
    Por todo el contorno de la pieza, a ras de sus caras y desde 40 cm por debajo de SU coronación (no de la celosía que lleve encima: entre una y otra cabía una persona).
    Saltando y encaramándose se llega a 2,6 m: se cierra lo que se levante más de 90 cm y menos de 2,8 sobre lo que se pisa a su lado; y lo más alto, si hay algo a lo que subirse antes."""
    S, T = P.rejilla('suelo'), P.rejilla('tapa')
    PISA = np.where(P.rejilla('unido').astype(bool), S, np.nan)
    H, ALTO = T - S, np.nan_to_num(P.rejilla('techo1'), nan=-99.0)

    def cotas_de(p):
        def cotas(x, z):
            j, i = (int(q) for q in P.casilla(x, z))
            c = np.ix_(np.arange(j - 1, j + 2), np.arange(i - 1, i + 2))
            v, w = T[c].max(), ALTO[j - 2:j + 3, i - 2:i + 3].max()
            de = min(float(v), float(P.suelo(x, z)) + p['altura']) if p['altura'] <= 1.65 else float(v)
            suyas = P.dentro(p['poligono'], P.X0 + (c[1] + .5) * P.PASO, P.Z0 + (c[0] + .5) * P.PASO) & (T[c] - S[c] > .3)
            if suyas.any():                                # al lado puede haber otra pieza más alta: la coronación es la suya
                de = min(de, float(T[c][suyas].min()))
            return de - .4, float(max(v, w)) + ALTO_TAPA           # si hay un arco al lado, hasta donde tampoco se pase saltando desde él
        return cotas

    total = 0
    for p in P.PIEZAS:
        if p['tipo'] not in TAPAS or not 1.0 <= p['altura'] <= 4.2:
            continue
        a, e, c, d = p['poligono'][:4]                     # sega() y caja(): a→e es el largo
        if math.dist(a, e) < math.dist(e, c):
            a, e, c, d = e, c, d, a
        largo, ancho, cotas = math.dist(a, e), math.dist(e, c), cotas_de(p)

        def punto(s, t):
            return tuple(a[q] + (e[q] - a[q]) * s + (d[q] - a[q]) * t for q in (0, 1))
        s, t = min(.3, .03 / largo), min(.3, .03 / ancho)  # a ras: con reborde cabía un pie
        R = [punto(s, t), punto(1 - s, t), punto(1 - s, 1 - t), punto(s, 1 - t)]
        for f, g in [[R[k], R[(k + 1) % 4]] for k in range(4)]:
            m = max(1, int(math.dist(f, g) / 3 + .5))
            L = [(f[0] + (g[0] - f[0]) * k / m, f[1] + (g[1] - f[1]) * k / m) for k in range(m + 1)]
            j, i = P.casilla([q[0] for q in L], [q[1] for q in L])
            for k in range(m):
                if p['altura'] > 1.65:
                    v = (slice(max(0, min(j[k:k + 2]) - 5), max(j[k:k + 2]) + 6), slice(max(0, min(i[k:k + 2]) - 5), max(i[k:k + 2]) + 6))
                    w, de = (PISA[v], cotas(*L[k])[0] + .4) if k < m else (None, 0)
                    al_lado = np.isfinite(w).any() and .9 < de - np.nanmax(w) and de - np.nanmin(w) < 2.8
                    if not al_lado and not ((H[v] > .5) & (H[v] < 1.7) & (T[v] > cotas(*L[k])[0] - 1.3)).any():
                        continue
                total += _lamina(B, L[k:k + 2], cotas)
    for c, x, z, r in P.COBERTURAS:                        # las rocas altas se trepan de estrato en estrato: por encima del primer resalte, no
        if c in ('roca', 'roca_alta'):
            (u, w), (largo, ancho, alto) = _eje(r), P.MEDIDAS[c]
            q = [(x + u[0] * i * (largo / 2 - .12) + w[0] * j * (ancho / 2 - .12), z + u[1] * i * (largo / 2 - .12) + w[1] * j * (ancho / 2 - .12)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            y = [float(S[P.casilla(*v)]) for v in q]
            total += _lamina(B, q + q[:1], lambda *_: (min(y) + .85, max(y) + alto + ALTO_TAPA))   # a 1,3 m cabía uno agachado entre la hoja y la roca, y al levantarse no salía
    for p in P.de_tipo('cresta de roca'):                  # y la cresta del paso tiene hombros a los dos lados, a 1,3 m: desde ellos se ve por encima. Por fuera de su planta y siguiendo la cuesta
        a, e, c, d = p['poligono'][:4]
        l, n = math.dist(a, e), math.dist(e, c)
        u, w = ((e[0] - a[0]) / l, (e[1] - a[1]) / l), ((c[0] - e[0]) / n, (c[1] - e[1]) / n)
        q = [(v[0] + .30 * (u[0] * i + w[0] * j), v[1] + .30 * (u[1] * i + w[1] * j)) for v, i, j in ((a, -1, -1), (e, 1, -1), (c, 1, 1), (d, -1, 1))]
        total += _lamina(B, q + q[:1], lambda x, z: (float(S[P.casilla(x, z)]) + 1.0, float(S[P.casilla(x, z)]) + p['altura'] + ALTO_TAPA))
    total += _lomos(B, ctx)
    for p in P.de_tipo('techo'):                           # y sobre los tres arcos, por su contorno
        Q = p['poligono']
        c = (sum(q[0] for q in Q) / len(Q), sum(q[1] for q in Q) / len(Q))
        y = float(P.rejilla('techo1')[P.casilla(*c)])
        total += _lamina(B, [(q[0] + (c[0] - q[0]) * .12, q[1] + (c[1] - q[1]) * .12) for q in Q + Q[:1]], lambda x, z: (y - .4, y + ALTO_TAPA))
    return total


def trampas():
    """(vértices, triángulos) de las aspas que ocupan los huecos de los que no se sale (lista medida: cl_trampas.py), para que tampoco se entre.
    Cada una llega hasta donde no estorba a quien pasa por debajo o al lado."""
    from .cl_trampas import HUECOS
    S, U = P.rejilla('suelo'), P.rejilla('unido').astype(bool)
    V, L = [], []
    for x, y, z in HUECOS:
        for u, w in ((1, 0), (0, 1)):
            e = []
            for s in (-1, 1):
                d = 0.0
                for q in np.arange(.05, .36, .05):
                    c = P.casilla(x + s * u * (q + .36), z + s * w * (q + .36))
                    if U[c] and -.3 < y - float(S[c]) < 2.0 + .3:
                        break
                    d = float(q)
                e.append((x + s * u * d, z + s * w * d))
            if math.dist(*e) < .08:
                continue
            n = len(V)
            V += [(e[0][0], y + .12, e[0][1]), (e[0][0], y + ALTO_TAPA, e[0][1]), (e[1][0], y + .12, e[1][1]), (e[1][0], y + ALTO_TAPA, e[1][1])]
            L += [(n, n + 2, n + 3), (n, n + 3, n + 1)]
    return V, L


# ------------------------------------------------------------------------------------------------ salidas y coberturas
def _cabe(x, z, r=.42):
    """¿Cabe de pie una persona, sin rozar el límite, el matorral ni nada que levante más de un escalón?"""
    k = [(x + r * math.cos(a), z + r * math.sin(a)) for a in np.arange(8) * math.pi / 4]
    X, Z = np.array([x] + [q[0] for q in k]), np.array([z] + [q[1] for q in k])
    c = P.casilla(X, Z)
    S = P.rejilla('suelo')[c]
    b = np.arange(16) * math.pi / 8                                                    # y un cuarto de metro más ante un desnivel: la pared baja en talud hasta el centro de la casilla llana
    F = P.rejilla('suelo')[P.casilla(x + (r + .25) * np.cos(b), z + (r + .25) * np.sin(b))]
    return bool(P.dentro(P.LIMITE, X, Z).all() and (P.rejilla('tapa')[c] - S < .42).all() and not P.rejilla('no')[c].any()
                and np.abs(S - S[0]).max() < .36 and np.abs(F - S[0]).max() < .5)


def _sitio(x, z):
    """La salida, o el hueco más cercano donde se cabe (a menos de un metro): las hay pegadas al borde de su casilla y del límite."""
    for d in np.arange(0, 1.01, .05):
        for a in np.arange(24) * math.pi / 12 if d else [0.0]:
            q = (x + d * math.cos(a), z + d * math.sin(a))
            if _cabe(*q):
                return q, d
    return (x, z), -1.0


def salidas(ctx):
    def sp(x, z):
        return dict(p=[round(x, 2), round(float(ctx.suelo(x, z)), 3), round(z, 2)], yaw=round(math.atan2(-(MEDIO[0] - x), -(MEDIO[1] - z)), 3))
    out, corre = {}, []
    for k, v in P.SALIDAS.items():
        L = []
        for i, q in enumerate(v):
            q, d = _sitio(*q)
            if d:
                corre.append(f'{k}{i} {d:.2f} m' if d > 0 else f'OJO {k}{i} no cabe')
            L.append(q)
        d = min(math.dist(p, q) for i, p in enumerate(L) for q in L[:i])
        if d < 1.5:
            print(f'[juego de las calas] OJO: dos salidas de {k} a {d:.2f} m')
        out[k] = [sp(*q) for q in L]
    if corre:
        print('[juego de las calas] salidas corridas para que quepan: ' + ', '.join(corre))
    return out


# puntos del trazado a los que, ya construido, no les queda nada a menos de dos metros que pare una bala
EN_FALSO = {(-46.2, 113.7), (63.8, 157.2), (70.0, 75.2), (-13.0, 89.6), (-10.4, 89.2), (36.4, 115.6), (69.0, 86.2), (-2.6, 93.8), (-1.6, 96.2), (15.2, 106.4)}


def coberturas(ctx):
    """Las del trazado y ninguna más: con ellas se igualaron los bandos en 450 partidas, y los bots eligen adónde ir sobre todo por dónde pueden cubrirse."""
    ctx.cover[:] = []
    for x, z, nx, nz, alto in P.PUNTOS:
        if (round(x, 1), round(z, 1)) in EN_FALSO:
            continue
        ctx.cobertura(x, z, nx, nz, alto)
    return len(ctx.cover)


# ------------------------------------------------------------------------------------------------ salas de reflejos, sondas y cámaras
def salas(ctx):
    """Cajas de ReflectionProbes.js, ajustadas a fachadas y taludes. Abajo manda el mar; arriba, las fachadas blancas."""
    def R(id_, tipo, x0, z0, x1, z1, abajo=1.5, alto=10.0, p=None, y=None):
        px, pz = p or ((x0 + x1) / 2, (z0 + z1) / 2)
        y = float(ctx.suelo(px, pz)) if y is None else y
        return dict(id=id_, kind=tipo, min=[x0, round(y - abajo, 2), z0], max=[x1, round(y + alto, 2), z1], probe=[round(px, 2), round(y + 1.7, 2), round(pz, 2)])
    return [
        R('aparcamiento', 'plaza', -82.0, 124.0, -57.5, 147.0, p=(-69.0, 139.0)), R('carretera', 'street', -73.5, 76.0, -57.4, 124.0, p=(-65.0, 99.0)), R('cabecera', 'street', -57.4, 76.0, -46.5, 124.0, p=(-54.0, 101.5)),
        R('solar', 'plaza', -73.0, 37.5, -47.0, 76.0, p=(-52.0, 55.0)), R('torre', 'interior', -66.0, 51.0, -56.0, 66.0, .2, 2.7, p=(-59.0, 54.5), y=18.1), R('patio', 'street', -58.0, 7.0, -46.0, 37.5, p=(-52.0, 27.0)),
        R('garaje', 'interior', -30.6, 40.6, -13.5, 51.4, .2, 2.7, p=(-20.0, 47.0), y=17.9), R('pergola', 'plaza', -47.0, 40.3, -23.5, 78.0, p=(-36.0, 58.0)), R('borde_sur', 'street', -47.0, 117.0, 24.0, 137.0, p=(-26.0, 124.0)),
        R('jardin', 'plaza', 1.0, 137.0, 24.0, 160.0, p=(8.0, 150.0)), R('bancales', 'plaza', -46.5, 78.0, -19.0, 104.0, 6.0, 9.0, p=(-36.5, 90.5)), R('escalera', 'street', -49.0, 104.0, 7.0, 118.0, 9.0, 9.0, p=(-27.0, 113.5)),
        R('cala', 'plaza', -19.0, 66.0, 72.0, 118.0, 3.0, 19.0, p=(30.0, 96.0)), R('lobulo_sur', 'plaza', 40.0, 118.0, 72.0, 161.0, 3.0, 17.0, p=(57.0, 150.5)), R('repisa', 'plaza', 62.0, 7.0, 92.0, 66.0, 3.0, 16.0, p=(77.5, 41.0))]


SONDAS = [(-69, 139), (-65, 110), (-65, 84), (-54, 101.5), (-52, 88), (-45, 76), (-52, 55), (-60, 60), (-52, 27), (-22, 47), (-38, 60), (-30, 66), (-37, 91), (-24, 84), (-27, 113.5), (-8, 113), (-30, 121), (-8, 128), (8, 138), (8, 154),
          (-6, 92), (14, 91), (30, 96), (30, 76), (48, 100), (60, 92), (60, 110), (60, 126), (57, 150.5), (70, 62), (77, 41), (82, 18)]


def camaras(ctx):
    """Las postales del sitio, la mejor delante: es la que se ve al abrir el menú. Paseos cortos y lentos: del primer punto al segundo mirando siempre al tercero.
    Van miradas con el campo del juego (80°). La foto de la tarjeta del mapa (1680 × 720, campo de 40°): FOTO."""
    y = lambda x, z, h: [x, round(float(ctx.suelo(x, z)) + h, 2), z]  # noqa: E731
    return [
        dict(frm=y(62.2, 93.3, 1.60), to=y(63.5, 92.0, 1.60), target=[88.0, 2.6, 42.0]),            # por encima de la barca, las hamacas y el acantilado hasta el islote
        dict(frm=y(22.0, 143.3, 1.75), to=y(24.4, 144.0, 1.75), target=[52.0, 4.5, 153.0]),         # la escalera del segundo lóbulo, contra el mar
        dict(frm=[76.9, 1.70, 83.6], to=[76.5, 1.65, 79.6], target=[76.5, 2.4, 40.0]),              # con el agua por la cintura, hacia la repisa del cabo
        dict(frm=y(-37.0, 122.6, 1.75), to=y(-33.5, 123.4, 1.75), target=[8.0, 19.0, 131.0]),       # el paseo del borde, entre los pinos y con el mar a la izquierda
        dict(frm=y(86.0, 13.0, 2.30), to=y(85.2, 15.8, 2.20), target=[74.0, 4.0, 50.0]),            # la repisa, con el agua a la izquierda y el acantilado encima
        dict(frm=y(1.4, 108.9, 1.75), to=y(3.5, 107.8, 1.75), target=[46.0, 1.6, 84.5]),            # el pie de la escalera de Sirenes: se abre la cala
        dict(frm=[-42.6, 22.9, 91.4], to=[-40.8, 22.3, 90.3], target=[50.0, -2.0, 92.0]),           # por encima del mirador: los bancales, la cala entre los pinos y el mar
        dict(frm=y(46.0, 99.8, 1.70), to=y(43.8, 99.0, 1.70), target=[-42.0, 20.0, 71.0])]          # desde la arena, el acantilado y los bloques de arriba


FOTO = dict(ojo=(63.0, 4.0, 100.8), mira=(73.6, -0.8, 60.0), campo=40, ancho=1680, alto=720)          # el acantilado, la barca, el islote y el mar, en el centro: la tarjeta recorta los lados y el nombre tapa el tercio de abajo


def _minimapa(ctx):
    """Se dibuja con el Python del sistema: el de Blender no trae PIL."""
    if '--out' not in sys.argv:
        return
    ruta = os.path.join(sys.argv[sys.argv.index('--out') + 1], f'{ctx.ficha.id}_minimap.png')
    try:
        r = subprocess.run(['python3', '-P', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cl_minimapa.py'), ruta, *map(str, ctx.ficha.minimapa)], capture_output=True, text=True, timeout=240)
        print(r.stdout.strip() or '[juego de las calas] minimapa: ' + r.stderr.strip()[-400:])
    except Exception as e:
        print('[juego de las calas] sin minimapa:', e)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    from . import cl_maqueta                               # lo que aún no ha hecho nadie, en volúmenes lisos
    cl_maqueta.construir(B, ctx)
    hechas, lisas = piezas(B, ctx)
    n1, n2, (V, L) = cierres(B, ctx), tapas(B, ctx), trampas()
    if L:
        b.col_tris(B, V, L, 'cierre')
        n2 += len(L)
    ctx.salidas = salidas(ctx)
    c = coberturas(ctx)
    ctx.rooms += salas(ctx)
    ctx.camaras_menu = camaras(ctx)
    B.probes += [(float(x), float(ctx.suelo(x, z)) + 1.6, float(z)) for x, z in SONDAS]
    _minimapa(ctx)
    print(f'[juego de las calas] {hechas} piezas del kit y {sum(lisas.values())} lisas {lisas or ""}; {c} coberturas; cierres {n1} + {n2} triángulos de colisión')
