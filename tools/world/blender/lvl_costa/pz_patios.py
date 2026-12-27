"""Lo que la gente deja contra las tapias de sus patios: tendederos, barbacoas de obra, leña, macetas, una mesa, neumáticos, una escalera de mano…

`construir` recorre las tapias de ZONAS por dentro y va poniendo un conjunto distinto cada pocos metros, siempre que quede paso de sobra y no estorbe
a una salida, a un portillo ni a una pieza de juego. Lo que abulta choca; nada de esto añade coberturas para los bots.
"""
import math

from . import base as b
from . import carpinteria as K
from . import pz_juego as J
from . import pz_tapias as T
from . import pz_viste as V

Frame = b.Frame
ZONAS = ((60.0, 58.0, 94.0, 112.0), (30.0, 97.0, 60.0, 113.0), (-57.0, 94.0, -36.0, 116.0), (-36.0, 88.0, 7.0, 114.0), (80.0, 46.0, 94.0, 60.0), (32.0, 58.0, 60.0, 80.0))
PASO, HOLGURA = 5.2, 2.7                                       # cada cuánto se pone algo y lo que tiene que quedar libre delante


def _choca(B, f, L, h, d, sup='plaster', w=None):
    a = math.atan2(-f.U[2], f.U[0])
    p = f.p(0, 0, d / 2 if w is None else w)
    B.collider_obox([round(q, 3) for q in p], [round(L, 3), round(h, 3), round(d, 3)], round(a, 5), sup)


def _yaw(f):
    return math.atan2(f.W[0], f.W[2])


def barbacoa(B, ctx, f, r):
    """Barbacoa de obra: dos machones, losa, hogar de ladrillo refractario y campana encalada."""
    lad, cal = (1.15, 1.0, .92, 1), K.enf('#e9e1d0')
    for s in (-1, 1):
        B.box_frame('mp_ladrillo', f, s * .50 - .09, s * .50 + .09, -.1, .78, .02, .62, lad, 'vc', 'frl')
    B.box_frame('mp_hormigon', f, -.66, .66, .78, .86, 0, .68, (1.1, 1.08, 1.0, 1), 'vc', 'frltb')
    B.box_frame('mp_ladrillo', f, -.60, -.48, .86, 1.36, .02, .58, lad, 'vc', 'frl')
    B.box_frame('mp_ladrillo', f, .48, .60, .86, 1.36, .02, .58, lad, 'vc', 'frl')
    B.box_frame('mp_ladrillo', f, -.48, .48, .86, 1.36, .01, .03, (.30, .24, .20, 1), 'vc', 'f')
    B.box_frame('mp_enfoscado', f, -.64, .64, 1.36, 1.50, 0, .62, cal, 'vc', 'frltb')
    q0 = [(-.60, 1.50, .02), (.60, 1.50, .02), (.60, 1.50, .58), (-.60, 1.50, .58)]
    q1 = [(-.17, 2.02, .04), (.17, 2.02, .04), (.17, 2.02, .36), (-.17, 2.02, .36)]
    for i, k in ((3, 2), (2, 1), (0, 3)):
        B.poly('mp_enfoscado', [f.p(*q0[i]), f.p(*q0[k]), f.p(*q1[k]), f.p(*q1[i])], cal, 'vc', frame=f)
    B.box_frame('mp_enfoscado', f, -.16, .16, 2.02, 2.52, .05, .35, cal, 'vc', 'frlk')
    B.box_frame('mp_ladrillo', f, -.21, .21, 2.52, 2.58, .0, .40, lad, 'vc', 'frlktb')
    for k in range(9):
        B.box_frame('iron', f, -.44 + .11 * k - .005, -.44 + .11 * k + .005, 1.02, 1.03, .06, .56, K.ACERO, 'vc', 'ft')
    B.box_frame('flat', f, -.46, .46, .861, .90, .10, .50, (.05, .045, .04, .95), 'vc', 'ft')
    _choca(B, f, 1.32, 1.5, .66)
    lena(B, ctx, f.sub(1.55, 0, 0), r, .9, 3, False)


def lena(B, ctx, f, r, L=1.7, filas=5, choca=True):
    """Leña cortada, apilada contra la pared: se ven las testas."""
    n = int(L / .15)
    for j in range(filas):
        for i in range(n - j % 2):
            u, q = -L / 2 + .075 + .15 * i + .075 * (j % 2), r.uniform(.055, .076)
            c = r.uniform(.75, 1.1)
            K.cil(B, f, u, .075 + .128 * j, .04, q, .38 + r.uniform(-.04, .06), (.20 * c, .135 * c, .085 * c, .9), 7, 'w', tapas=(False, False))
            z = .42 + r.uniform(-.02, .02)
            B.poly('flat', [f.p(u + q * math.cos(a), .075 + .128 * j + q * math.sin(a), z) for a in [2 * math.pi * k / 7 for k in range(7)]], (.52 * c, .38 * c, .22 * c, .85), 'vc', frame=f)
    if choca:
        _choca(B, f, L, .128 * filas + .05, .45, 'wood')


def tendedero(B, ctx, f, r):
    """Dos escuadras en la tapia, tres cuerdas y la colada; debajo, un barreño."""
    V.tendedero(B, f, -1.5, 1.5, 1.92, .62, 3, ('patio', round(f.O[0], 1), round(f.O[2], 1)), .82)
    K.cil(B, f, .9, .0, .42, .23, .24, K.liso(r.choice(('#3f6f9a', '#a8483e', '#4f8f7a')), .5), 14, 'v', rt=.28, tapas=(True, False))


def mesa(B, ctx, f, r):
    """Mesa y sillas de resina de las de siempre, apartadas contra la pared."""
    p, y = f.p(0, 0, .62), _yaw(f)
    ctx.prop('mp_mesa_terraza', p[0], p[2], y)
    for u, w, g in ((-.72, .60, -math.pi / 2), (.74, .66, math.pi / 2 + .3), (.1, 1.30, math.pi - .2)):
        q = f.p(u, 0, w)
        ctx.prop('mp_silla_terraza', q[0], q[2], y + g + math.pi)
    q = f.p(1.55, 0, .32)
    ctx.prop('aspidistra_pot_01', q[0], q[2], r.uniform(0, 6))


def macetas(B, ctx, f, r):
    """Jardinera de obra con flor y tiestos a los lados."""
    V.jardinera(SO(B, ctx), f, -1.1, 1.1, -.02, .02, .42, .40, r.choice(('#d8c9b0', '#b9b2a2', '#c98f70')), True, ('patio', round(f.O[0], 1)))
    for u, e in ((-1.45, .9), (1.42, 1.05), (1.80, .8)):
        q = f.p(u, 0, .28 + r.uniform(-.04, .04))
        ctx.prop('aspidistra_pot_01' if e > .85 else 'pot_basil_01', q[0], q[2], r.uniform(0, 6), escala=round(e * (1 if e > .85 else 1.5), 2))
    _choca(B, f, 2.2, .42, .42)


def buganvilla(B, ctx, f, r):
    q = f.p(0, 0, .02)
    ctx.prop('bougainvillea_wall_01', q[0], q[2], _yaw(f), escala=round(r.uniform(.82, .95), 2))
    q = f.p(1.5, 0, .30)
    ctx.prop('pot_basil_01', q[0], q[2], r.uniform(0, 6), escala=1.5)


def trastos(B, ctx, f, r):
    """Cajas, palés de pie y una bombona: lo que se guarda para otro día."""
    y = _yaw(f)
    q = f.p(-.55, 0, .45)
    ctx.prop('mp_palet_pila', q[0], q[2], y)
    for u, w, g in ((.65, .32, .1), (1.15, .30, -.15)):
        q = f.p(u, 0, w)
        ctx.prop('crate_fruit_02', q[0], q[2], y + g)
    q = f.p(1.65, 0, .24)
    ctx.prop('butane_bottle_01', q[0], q[2], r.uniform(0, 6))


def pila(B, ctx, f, r):
    """Pila de lavar de granito artificial, con su grifo, su azulejo y la manguera enrollada."""
    c = (1.25, 1.22, 1.16, 1)
    K.lamina(B, 'mp_azulejo', f, -.62, .62, .82, 1.42, .012, V.P.azulejo('#d9d6c8')[1], None, 'vc', .7)
    for s in (-1, 1):
        B.box_frame('mp_hormigon', f, s * .42 - .06, s * .42 + .06, -.1, .60, .06, .50, c, 'vc', 'frl')
    for u0, u1, w0, w1 in ((-.56, .56, .54, .60), (-.56, .56, 0, .05), (-.56, -.50, .05, .54), (.50, .56, .05, .54)):
        B.box_frame('mp_hormigon', f, u0, u1, .60, .86, w0, w1, c, 'vc', 'frlktb')
    B.box_frame('mp_hormigon', f, -.50, .50, .60, .66, .05, .54, c, 'vc', 'tb')
    K.tubo(B, f, [(0, 1.08, .0), (0, 1.08, .12), (0, 1.02, .16)], .012, K.ACERO, 6)
    B.box_frame('flat', f, -.03, .03, 1.09, 1.115, .05, .08, K.liso('#a8483e', .4), 'vc', 'frlt')
    v = (.10, .26, .12, .5)
    for k in range(3):
        q = [(1.02 + (.17 + .012 * k) * math.cos(a), 1.12 + (.19 + .012 * k) * math.sin(a), .05 + .024 * k) for a in [2 * math.pi * j / 12 for j in range(13)]]
        K.tubo(B, f, q, .011, v, 4)
    B.box_frame('iron', f, .96, 1.08, 1.27, 1.31, 0, .12, K.ACERO, 'vc', 'frltb')
    _choca(B, f, 1.12, .86, .60, 'stone')


def SO(B, ctx):
    from types import SimpleNamespace as NS
    return NS(B=B, ctx=ctx)


# lo que distingue un patio de otro, a la vista de quien llega: (desde dónde se mira, rumbo, qué). Solo piezas sueltas: no toca la malla ni su luz
SENAS = (
    ('cena', 81.4, 71.6, 2.35), ('comedor', 80.7, 82.4, 3.57), ('huerto', 66.7, 99.5, 1.86), ('trepa', 42.5, 105.6, 1.71), ('trepa', 88.5, 61.9, 3.12), ('banco', -50.4, 103.6, 4.0),
    ('trepa', -45.6, 107.8, 4.0), ('comedor', 86.0, 78.0, 0.0), ('trepa', 6.0, 104.0, 1.22), ('banco', 33.0, 108.0, -1.35), ('banco', 86.0, 70.0, -.4), ('cena', -12.0, 100.0, 2.6),
)
HUELLA = dict(comedor=(3.0, 2.6), huerto=(2.6, .8), trepa=(1.4, .5), cena=(2.6, 2.3), banco=(2.6, .9))


def _pon(ctx, f, que, r):
    y = _yaw(f)
    P = lambda pid, u, w, g=0.0, e=1.0, **k: ctx.prop(pid, *[f.p(u, 0, w)[j] for j in (0, 2)], y + g, escala=e, **k)  # noqa: E731
    if que == 'comedor':
        P('mp_mesa_terraza', 0, 1.35)
        for a in (.4, 1.9, 3.5, 5.1):
            u, w = .86 * math.sin(a), .86 * math.cos(a)
            P('mp_silla_terraza', u, 1.35 + w, a + math.pi + r.uniform(-.25, .25))
        P('mp_sombrilla', 1.35, .55, r.uniform(0, 6))
        P('aspidistra_pot_01', -1.35, .30, r.uniform(0, 6))
    elif que == 'huerto':
        for k, (u, pid, e) in enumerate(((-1.2, 'palm_pot_01', 1.0), (-.55, 'pot_basil_01', 1.5), (0.0, 'aspidistra_pot_01', 1.0), (.55, 'pot_basil_01', 1.3), (1.15, 'palm_pot_01', .85))):
            P(pid, u, .34 + .06 * (k % 2), r.uniform(0, 6), e)
    elif que == 'trepa':
        P('bougainvillea_wall_01', 0, .02, 0, round(r.uniform(.8, .95), 2))
        P('pot_basil_01', 1.15, .26, r.uniform(0, 6), 1.4)
    elif que == 'cena':
        P('mp_mesa_verbena', 0, 1.35)
        P('mp_banco_verbena', 0, .72)
        P('mp_banco_verbena', 0, 1.98)
        P('mp_caixo', 1.5, .40, .2)
    else:
        P('mp_banco_listones', 0, .42)
        P('aspidistra_pot_01', -1.25, .32, r.uniform(0, 6))
        P('palm_pot_01', 1.25, .36, r.uniform(0, 6), .9)


def senas(ctx, casas, libre, puestos):
    """Pone cada seña contra la primera pared que se ve desde su sitio, si cabe sin estorbar."""
    muros = [(t[0], t[1], t, None) for t in T.TRAMOS] + [(c[i], c[(i + 1) % len(c)], None, c) for c in casas for i in range(len(c))]
    out = []
    for que, x, z, g0 in SENAS:
        L, F = HUELLA[que]
        r = b.azar('sena', que, round(x), round(z))
        hecho = False
        for dg in (0, -.25, .25, -.5, .5, -.8, .8, -1.1, 1.1):
            dx, dz = -math.sin(g0 + dg), -math.cos(g0 + dg)
            mejor = None
            for a, e, t, c in muros:                          # rayo en planta contra todos los muros
                ex, ez = e[0] - a[0], e[1] - a[1]
                D = dx * ez - dz * ex
                if abs(D) < 1e-6:
                    continue
                s = ((a[0] - x) * ez - (a[1] - z) * ex) / D
                k = ((a[0] - x) * dz - (a[1] - z) * dx) / D
                if s > .3 and 0 <= k <= 1 and (mejor is None or s < mejor[0]):
                    mejor = (s, k, a, e, t, c)
            if not mejor or mejor[0] > 16:
                continue
            s, k, a, e, t, c = mejor
            W = math.dist(a, e)
            if W < L + .2:
                continue
            q = min(max(k * W, L / 2 + .1), W - L / 2 - .1)
            U = ((e[0] - a[0]) / W, (e[1] - a[1]) / W)
            N = (-U[1], U[0])
            if N[0] * dx + N[1] * dz > 0:
                N = (-N[0], -N[1])
            m = T.GROSOR / 2 + .01 if t else .04
            o = (a[0] + U[0] * q + N[0] * m, a[1] + U[1] * q + N[1] * m)
            ancho = 1.0 if que == 'trepa' else 1.3
            puntos = [(o[0] + U[0] * u + N[0] * w, o[1] + U[1] * u + N[1] * w) for u in (-L / 2, 0, L / 2) for w in (.55, F, F + ancho)]
            if not all(libre(p, t, 1.0, c) for p in puntos) or any(math.dist(o, p) < 3.4 for p in puestos):
                continue
            f = Frame((o[0], float(ctx.suelo(*o)), o[1]), (N[1], 0.0, -N[0]), (0.0, 1.0, 0.0), (N[0], 0.0, N[1]))
            _pon(ctx, f, que, r)
            puestos.append(o)
            out.append(f'{que} ({o[0]:.1f}, {o[1]:.1f})')
            hecho = True
            break
        if not hecho:
            out.append(f'{que} de ({x:.0f}, {z:.0f}): no cabe')
    return out


QUE = (barbacoa, tendedero, macetas, mesa, trastos, pila, buganvilla, lena)


def _dist(p, a, e):
    dx, dz = e[0] - a[0], e[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / max(1e-6, dx * dx + dz * dz)))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dz * t)


def construir(B, ctx):
    O = V.obra(B, ctx)
    casas = [c.ring for c in O.cuerpos]
    piezas = []
    for p in J.PIEZAS + J.CIERRES:
        L, _, f = J.CLASES.get(p[0], (4.0, 2.0, 1.0))
        L, a = p[4] if len(p) > 4 else L, math.radians(p[3])
        c, s = math.cos(a) * L / 2, math.sin(a) * L / 2
        piezas.append(((p[1] - c, p[2] + s), (p[1] + c, p[2] - s), f / 2))
    salidas = [q[:2] for v in J.SALIDAS.values() for q in v]
    portillos = [q[:2] for q in T.PASOS]
    arboles = [(p['pos'][0], p['pos'][2]) for p in ctx.props if str(p.get('id', '')).startswith(('mp_pino', 'mp_platano', 'mp_palmera', 'mp_farola', 'mp_adelfa', 'mp_chopo'))]
    puestos, k, t0 = [], 0, B.tri_count

    def libre(p, propia, m, casa=None):
        if not b.dentro(p, ctx.ficha.poligono):
            return False
        if any(math.dist(p, q) < m + 1.0 for q in salidas) or any(math.dist(p, q) < m + .9 for q in portillos) or any(math.dist(p, q) < m * .55 for q in arboles):
            return False
        if any(_dist(p, a, e) < m * .6 + d for a, e, d in piezas) or any(b.dentro(p, c) for c in casas if c is not casa):
            return False
        return all(t is propia or _dist(p, t[0], t[1]) > .5 for t in T.TRAMOS)
    for z in ZONAS:
        centro = ((z[0] + z[2]) / 2, (z[1] + z[3]) / 2)
        for t in list(T.TRAMOS):
            a, e = t[0], t[1]
            m = ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)
            if not (z[0] <= m[0] <= z[2] and z[1] <= m[1] <= z[3]) or t[2] < 1.3:
                continue
            fr, W = b.marco(a, e)
            if W < 3.8:
                continue
            for lado in ((-1,) if t[3] else (-1, 1)):
                g = fr if lado > 0 else Frame(fr.p(W, 0, 0), tuple(-q for q in fr.U), fr.V, tuple(-q for q in fr.W))
                n = max(1, int(W / PASO))
                for i in range(n):
                    u = W * (i + .5) / n
                    r = b.azar('patio', round(m[0], 1), round(m[1], 1), i, lado)
                    q = [g.p(u + du, 0, w) for du in (-1.4, 0, 1.4) for w in (.5, 1.3, 2.0, HOLGURA)]
                    if not all(libre((p[0], p[2]), t, 1.3) for p in q) or any(math.dist((q[4][0], q[4][2]), s) < 4.6 for s in puestos):
                        continue
                    o = g.p(u, 0, T.GROSOR / 2 + .012)
                    if t[2] < 1.9 and QUE[k % len(QUE)] in (barbacoa, buganvilla, tendedero):
                        k += 1
                    if t[2] < 1.9 and QUE[k % len(QUE)] in (barbacoa, buganvilla, tendedero):
                        k += 1
                    QUE[k % len(QUE)](B, ctx, Frame((o[0], float(ctx.suelo(o[0], o[2])), o[2]), g.U, g.V, g.W), r)
                    puestos.append((q[4][0], q[4][2]))
                    k += 1
    n = len(ctx.props)
    dichas = senas(ctx, casas, libre, puestos)
    print(f'[patios] señas: {len(ctx.props) - n} piezas: ' + ', '.join(dichas))
    print(f'[patios] {len(puestos)} conjuntos contra las tapias, {B.tri_count - t0} triángulos: ' + ', '.join(f'({x:.0f}, {z:.0f})' for x, z in puestos))
