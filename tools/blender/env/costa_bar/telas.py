"""Todo lo que es lona: puestos de mercadillo recogidos, lonas de andamio, acopio de obra vallado y sacas de la poda. Ejes de Blender, frente en −Y.

Una lona atada no ondula como una cortina: entre amarre y amarre va casi plana, se embolsa despacio, cuelga un par de dedos entre ollado y ollado y solo la orilla de abajo baila. Las
arrugas de cada amarre van en la lámina (`lona`, ollados cada 50 cm), y por eso los amarres de la malla caen en los mismos sitios.
"""
import numpy as np

from costa_veh.malla import Malla, mr, mt, unit

from . import plan as A
from .formas import Col, azar, caja, caja12, hojas, lamina, rejilla, torno, tubo

F, L = A.franja, A.liso
pi = np.pi


def _K(nivel):
    return lambda dim, c=(0, 0, 0), que=None, r=.006, et='', sin=(), mat='comun': caja(dim, c, que, mat, r, et, sin, nivel)


def uv_tela(region, s, v, u0=0.0):
    """s en metros a lo largo (la lámina repite cada 4 m) y v de 0 (abajo) a 1 (arriba) de la región."""
    L_, H = A.TAM['obra']
    x, y, w, h = A.OBRA[region]
    return np.stack([np.asarray(s) / 4 + u0, (y + 2 + (1 - np.clip(v, 0, 1)) * (h - 4)) / H], 1)


def uv_cuadro(region, a, b, c, d):
    """(u, v) de una malla de rejilla → el recuadro (a, b)–(c, d) de una región que no repite."""
    def f(u, v, P):
        L_, H = A.TAM['obra']
        x, y, w, h = A.OBRA[region]
        return np.stack([(x + 2 + (a + (c - a) * u) * (w - 4)) / L_, (y + 2 + (1 - (b + (d - b) * v)) * (h - 4)) / H], 1)
    return f


CARTEL = dict(roba=(0, .5, .5, 1), mel=(.5, .5, 1, 1), obres=(0, 0, .5, .5), poda=(.5, 0, 1, .5))


def cartel(cual, ancho, c, yaw=0.0, cabeceo=0.0, nivel=0):
    """plancha de ancho × ancho/2 que mira a −Y, centrada en c."""
    w, h = ancho / 2, ancho / 4
    M = rejilla(lambda u, v: np.stack([(2 * u - 1) * w, .006 * np.sin(u * pi), (2 * v - 1) * h], 1), 4 if nivel == 0 else 1, 1, uv_cuadro('rotulos', *CARTEL[cual]), mat='obra', fuera=(0, -1, 0), et='menudo', doble=nivel < 2, grueso=.005)
    return M.mueve(mt(*c) @ mr('z', yaw) @ mr('x', cabeceo))


def pano(p, q, z0, z1, nivel, u0=0, region='lona', hinche=.06, cinta=None, doble=False, semilla=0, suelta=None, v=(0., 1.), cuerda=True):
    """paño de lona colgado de p a q (planta), entre las cotas z0 y z1, atado arriba cada medio metro. Se embolsa hacia fuera (la derecha de p → q).
    u0: medios metros de lámina que se salta. cinta: cota de la cuerda que lo ciñe. suelta=(0 o 1, cuánto): esquina de arriba que se ha soltado y cuelga."""
    p, q = np.array(p, float), np.array(q, float)
    d = q - p
    l_ = np.hypot(*d)
    nn = np.array([d[1], -d[0]]) / l_
    fa = azar('pano', semilla).uniform(0, 6.28, 5)

    def f(u, w):
        s, z = u * l_, z0 + (z1 - z0) * w
        entre = np.sin(pi * (((s - .25) / .5) % 1)) ** 2
        lado = np.clip(np.minimum(s, l_ - s) / .30, 0, 1) ** .7
        if cinta:
            lob = np.where(z < cinta, np.sin(pi * np.clip((z - z0 + .18) / (cinta - z0 + .18), 0, 1)), .55 * np.sin(pi * np.clip((z - cinta) / (z1 - cinta), 0, 1)))
        else:
            lob = np.sin(pi * np.clip(w, 0, 1) ** .8)
        ab = hinche * np.abs(lob) * (.62 + .25 * np.sin(s * 2.3 + fa[0] + z * .6) + .13 * np.sin(s * 4.9 + fa[1] - z * 1.1)) * lado
        ab = ab + .010 * np.cos(2 * pi * (s - .25) / .5) * np.exp(-(z1 - z) / .16) * -1                       # junto a cada amarre se hunde
        baja = np.clip(1 - w, 0, 1) ** 4
        ab = ab + (.020 * np.sin(s * 7.3 + fa[2]) + .014 * np.sin(s * 12.1 + fa[3])) * baja
        zz = z - .020 * entre * np.exp(-(z1 - z) / .20) + .022 * np.sin(s * 2.7 + fa[4]) * baja
        o = s.copy() if hasattr(s, 'copy') else s
        if suelta:
            t = u if suelta[0] else 1 - u
            k = np.clip((t + w - 1.30) / .70, 0, 1) ** 1.25 * suelta[1]
            zz = zz - k * 1.15 * (z1 - z0) * .62
            ab = ab + np.sin(np.clip(k, 0, 1) * 2.4) * .10
            o = s + (-1 if suelta[0] else 1) * k * .34 * min(l_, 2.0)
        xy = p[None] + d[None] / l_ * o[:, None] + nn[None] * (ab + .010)[:, None]
        return np.stack([xy[:, 0], xy[:, 1], zz], 1)
    nu, nv = ((max(6, int(l_ * 10)), 13), (max(2, int(l_ * 4)), 5), (max(1, int(l_ / 1.5)), 2 if cinta or suelta else 1))[nivel]
    M = rejilla(f, nu, nv, lambda u, w, P: uv_tela(region, u * l_, v[0] + (v[1] - v[0]) * w, u0 * .125), mat='obra', fuera=(*nn, 0), et='lona', doble=doble, grueso=.003)
    if cinta and cuerda and nivel < 2:
        u = np.linspace(0, 1, 14 if nivel == 0 else 5)
        c = f(u, np.full(len(u), (cinta - z0) / (z1 - z0))) + np.array([*nn, 0]) * .010
        c[:, 2] += .010 * np.sin(u * 17 + fa[0])
        M.suma(tubo(c, .0050, 5 if nivel == 0 else 3, L('cuerda'), et='cuerda'))
    return M


def amarres(p, q, z, nivel, dentro=.03):
    """vueltas de cuerda por los ollados, a 25 cm de la punta y cada medio metro."""
    M = Malla()
    if nivel > 1:
        return M
    p, q = np.array(p, float), np.array(q, float)
    d = q - p
    l_ = np.hypot(*d)
    t, nn = d / l_, np.array([d[1], -d[0]]) / l_
    for i in range(int(round(l_ / .5))):
        o = p + t * (.25 + .5 * i)
        if (o - p) @ t > l_ - .05:
            break
        P = [np.array([*(o + nn * .014), z - .042]), np.array([*(o + nn * .020 + t * .006), z - .01]), np.array([*(o - nn * dentro + t * .002), z + .030]), np.array([*(o - nn * (dentro + .028)), z + .004]), np.array([*(o - nn * .010 - t * .004), z - .038])]
        M.suma(tubo(P, .0036, 4 if nivel == 0 else 3, L('cuerda'), et='cuerda', arriba=(*t, 0)))
    return M


# ------------------------------------------------------------------------------------------------ puesto plegado
def puesto(nivel, variante=0):
    """tramo de 3,0 × 2,2 × 2,6 m de mercadillo recogido: cuatro patas de tubo, techo a dos aguas de lona rayada y desteñida, paños echados y atados, tableros y garrafas.
    0: cerrado por los cuatro lados · 1: los tableros del mostrador a la vista · 2: el paño del frente enrollado a media altura, con el género guardado dentro
    3: cerrado, con el cartel de la miel colgado del frente."""
    K = _K(nivel)
    M, n0 = Malla(), nivel == 0
    r = azar('puesto', variante)
    lx, ly, hp, hc = 1.50, 1.06, 2.12, 2.58
    seg = (8, 5, 3)[nivel]
    tb = lambda p, rr=.0175: tubo(p, rr, seg, region='galva', et='tubo')                                                   # noqa: E731
    for sx in (-1, 1):
        for sy in (-1, 1):
            M.suma(tb([(sx * (lx - .04), sy * (ly - .04), 0), (sx * (lx - .04), sy * (ly - .04), hp)]))
            M.suma(K((.12, .12, .010), (sx * (lx - .04), sy * (ly - .04), .005), F('galva'), 0, 'pie'))
            M.suma(torno([(.033, hp - .05), (.033, hp + .05)], seg, L('plast_osc'), et='nudo').mueve(mt(sx * (lx - .04), sy * (ly - .04), 0)) if nivel < 2 else Malla())
        M.suma(tb([(sx * (lx - .04), -ly + .04, hp), (sx * (lx - .04), 0, hc), (sx * (lx - .04), ly - .04, hp)]))
        M.suma(tb([(sx * (lx - .04), -ly + .04, 1.0), (sx * (lx - .04), ly - .04, 1.0)], .014))
    for y, z in ((-ly + .04, hp), (ly - .04, hp), (0, hc)):
        M.suma(tb([(-lx + .04, y, z), (lx - .04, y, z)]))
    # techo: la lona apoya en los tubos y entre ellos se ha hecho balsa
    bolsa, u0 = r.uniform(.5, 1, 2), variante * 3
    hondo = lambda x, v, sy: .080 * np.sin((x / (lx + .03) + 1) / 2 * pi) ** .8 * np.sin(np.clip(v, 0, 1) ** 1.35 * pi) * bolsa[(sy + 1) // 2]        # noqa: E731
    for sy in (-1, 1):
        def f(u, v, sy=sy):
            x = (-1 + 2 * u) * (lx + .03)
            return np.stack([x, sy * (ly + .03) * v, hc + .020 + (hp - hc + .01) * v - hondo(x, v, sy)], 1)
        nu, nv = ((18, 9), (6, 4), (2, 2))[nivel]
        M.suma(rejilla(f, nu, nv, lambda u, v, P, sy=sy: uv_tela('toldo', P[:, 0] + 6, 1 - .97 * v, (u0 + 4 * (sy > 0)) * .125), mat='obra', fuera=(0, 0, 1), et='lona', doble=True, grueso=.004))

        def fal(u, v, sy=sy):                                                                                  # faldón: ondas cortadas, un poco levantado por el aire
            x = (-1 + 2 * u) * (lx + .03)
            return np.stack([x, sy * (ly + .034 + (.014 * np.sin(x * 5.1 + variante) + .008 * np.sin(x * 11.3)) * v), hp + .03 - (.205 - .030 * np.abs(np.sin((x + .03) * pi / .25)) ** .6) * v], 1)
        M.suma(rejilla(fal, (48, 12, 2)[nivel], 2 if nivel < 2 else 1, lambda u, v, P, sy=sy: uv_tela('toldo', P[:, 0] + 6, .20 * (1 - v) + .01, (u0 + 4 * (sy > 0)) * .125), mat='obra', fuera=(0, sy, 0), et='lona', doble=True, grueso=.003))
    for sx in (-1, 1):                                                                                          # piñones: el triángulo de lona de cada testero
        V = [(sx * (lx - .004), -ly + .02, hp - .03), (sx * (lx - .004), ly - .02, hp - .03), (sx * (lx - .004), 0, hc - .004)]
        for s in (1, -1) if nivel < 2 else (1,):
            M.suma(lamina([(x - sx * .003 * (s < 0), y, z) for x, y, z in V], lambda P, N: uv_tela('lona', P[:, 1] + 2, .50 + (P[:, 2] - hp) * .5, u0 * .125), (s * sx, 0, 0), mat='obra', et='lona'))

    esq = [(-lx, -ly), (lx, -ly), (lx, ly), (-lx, ly)]
    abierto = variante in (1, 2) and n0
    for i in range(4):
        if variante in (1, 2) and i == 0:
            continue
        p, q = esq[i], esq[(i + 1) % 4]
        raya = variante == 2 and i == 2
        M.suma(pano(p, q, .05, hp + .01, nivel, u0=i * 2 + variante, region='toldo' if raya else 'lona', hinche=.055, cinta=1.02, doble=abierto, semilla=10 * variante + i))
        M.suma(amarres(p, q, hp + .01, nivel))
    if variante == 1:
        for i in range(5):                                                                        # tableros de canto contra el hueco
            M.suma(K((1.36, .030, 1.66), (-.70 + .03 * i, -ly + .10 + .050 * i, .86), F('tablero', largo=0), .004, 'tablero').mueve(mr('x', -1.5 * (i + 1))))
        M.suma(pano((.02, -ly), (lx, -ly), .05, hp + .01, nivel, u0=5, hinche=.05, cinta=1.02, doble=n0, semilla=14)).suma(amarres((.02, -ly), (lx, -ly), hp + .01, nivel))
        M.suma(rejilla(lambda u, v: np.stack([-1.02 + .62 * u, np.full(len(u), -ly + .045 - .012 * v), .98 + .30 * v], 1), 1, 1, lambda u, v, P: A.uv('cartel', .01 + .98 * u, .01 + .44 * v), fuera=(0, -1, 0), et='menudo'))
        for z in (.55, 1.25):
            M.suma(tubo([(-lx + .02, -ly + .02, z), (-.70, -ly + .035, z - .05), (.06, -ly + .0, z + .02)], .0065, 5 if n0 else 3, L('cuerda'), et='cuerda'))
    elif variante == 2:
        # paño enrollado, colgado de cuatro cinchas; detrás, cajas y burros de ropa con su plástico
        R = lambda x: .075 + .010 * np.sin(x * 4.1) + .006 * np.sin(x * 9.7)                       # noqa: E731
        zr = lambda x: 1.47 - .035 * np.sin((x / lx + 1) / 2 * pi) + .02 * np.sin(x * 2.3)          # noqa: E731

        def rollo(u, v):
            x, a = (-1 + 2 * u) * (lx - .02), -v * 2 * pi
            g = R(x) * (1 + .06 * np.sin(a * 3 + x * 5))
            return np.stack([x, -ly - .03 + g * np.cos(a), zr(x) + g * np.sin(a) * 1.08], 1)
        M.suma(rejilla(rollo, (22, 8, 2)[nivel], (10, 6, 4)[nivel], lambda u, v, P: uv_tela('toldo', P[:, 0] + 6, .30 + .5 * v, .25), mat='obra', et='lona', fuera=None))
        M.suma(rejilla(lambda u, v: np.stack([(-1 + 2 * u) * (lx - .01), -ly - .012 - .05 * (1 - v), zr((-1 + 2 * u) * lx) + .05 + (hp + .01 - zr((-1 + 2 * u) * lx) - .05) * v], 1), (18, 6, 1)[nivel], (3, 2, 1)[nivel],
                       lambda u, v, P: uv_tela('toldo', P[:, 0] + 6, .55 + .42 * v, .25), mat='obra', et='lona', fuera=(0, -1, 0), doble=n0, grueso=.003))
        M.suma(amarres((-lx, -ly), (lx, -ly), hp + .01, nivel))
        if nivel < 2:
            for x in (-1.25, -.45, .42, 1.22):
                M.suma(tubo([(x, -ly - .012, hp), (x + .004, -ly - .045, (hp + zr(x)) / 2), (x + .008, -ly - .052 - R(x) * .6, zr(x) + .075), (x + .006, -ly - .036 - R(x), zr(x) + .01), (x, -ly - .030 - R(x), zr(x) - .03), (x, -ly - .02, zr(x) - R(x) - .012), (x, -ly + .02 + R(x), zr(x))], .0055, 4 if n0 else 3, L('cuerda'), et='cuerda', arriba=(1, 0, 0)))
        y = -ly + .16
        pila = [(-1.06, .62, .44, 3, 'carton'), (-.36, .60, .36, 4, 'plast_gris'), (.34, .62, .47, 3, 'carton'), (1.05, .64, .36, 4, 'celeste')]
        for x, w, h, n, c in pila:
            z = .05
            for i in range(n):
                g, hh = r.uniform(-4, 4), h * r.uniform(.94, 1.03)
                M.suma(K((w * r.uniform(.94, 1.03), .46, hh - .008), (0, 0, 0), L(c if r.random() < .75 else 'carton'), .010, 'caja').mueve(mt(x + r.uniform(-.02, .02), y + .20 + r.uniform(-.02, .03), z + hh / 2) @ mr('z', g)))
                if n0 and c == 'carton':                                                        # cinta de embalar
                    M.suma(K((w * .96, .002, .052), (x, y + .20 - .245, z + hh / 2 + .01), L('crema'), 0, 'menudo'))
                z += hh
        for i in range(3):
            M.suma(K((2.7, .028, .62), (0, y + .50 + .04 * i, 1.06 + .31 * (i % 1)), F('tablero', largo=0), .004, 'tablero'))
        M.suma(cartel('roba', .74, (.52, -ly - .145, 1.05), 2, -4, nivel))
        if nivel < 2:
            for x in (.22, .82):
                M.suma(tubo([(x, -ly - .145, 1.225), (x + .01, -ly - .13, 1.42)], .0035, 3, L('cuerda'), et='menudo', arriba=(1, 0, 0)))
    else:
        if variante == 3:
            M.suma(cartel('mel', .92, (-.35, -ly - .092, 1.48), 1, -2, nivel))
            if nivel < 2:
                for x in (-.72, .02):
                    M.suma(tubo([(x, -ly - .092, 1.69), (x + .01, -ly - .03, hp - .01)], .0035, 3, L('cuerda'), et='menudo', arriba=(1, 0, 0)))
        for i in range(4):                                                                        # tableros y caballetes atados por fuera del testero
            M.suma(K((.030, 1.50, .74), (lx + .085 + .034 * i, .05 * (i % 2), .40), F('tablero', largo=1), .004, 'tablero').mueve(mr('y', 2.0)))
        M.suma(tubo([(lx + .02, -.45, .95), (lx + .21, -.45, .80), (lx + .225, -.45, .05)], .0065, 5 if n0 else 3, L('cuerda'), et='cuerda'))
        M.suma(tubo([(lx + .02, .5, .97), (lx + .21, .5, .80), (lx + .225, .5, .05)], .0065, 5 if n0 else 3, L('cuerda'), et='cuerda'))
    for sx in (-1, 1):                                                                            # garrafas de agua como lastre, atadas a las patas
        for sy in (-1, 1):
            if variante in (1, 2) and sx * sy < 0:
                continue
            x, y = sx * (lx - .05), sy * (ly + .17)
            M.suma(torno([(.10, 0), (.115, .02), (.118, .22), (.10, .28), (.035, .33), None, (.035, .33), (.035, .36), (.001, .362)], (14, 8, 5)[nivel], L('plast_claro' if sx > 0 else 'celeste'), et='garrafa').mueve(mt(x, y, 0)))
            if nivel < 2:
                M.suma(tubo([(x, y - sy * .01, .345), (x - sx * .02, sy * (ly + .10), .62), (x - sx * .05, sy * (ly + .072), 1.01)], .005, 4 if n0 else 3, L('cuerda'), et='menudo', arriba=(1, 0, 0)))
    if nivel < 2:
        def sitio(q):                                                                             # la hojarasca se queda en la balsa y contra el alero
            v, sy = q.beta(3.2, 1.6), q.choice((-1, 1))
            x = q.uniform(-1.4, 1.4)
            return (x, sy * (ly + .03) * v, hc + .026 + (hp - hc + .01) * v - float(hondo(x, v, sy))), (0, sy * .4, 1)
        M.suma(hojas(40 if n0 else 12, sitio, f'puesto{variante}'))
    return M


def col_puesto(variante=0):
    C = Col().caja((-1.53, -1.09, 0), (1.53, 1.09, 2.14)).perfil([(-1.10, 2.10), (1.10, 2.10), (0, 2.60)], -1.53, 1.53)
    return C if variante in (1, 2) else C.caja((1.5, -.77, .02), (1.74, .82, .79))


# ------------------------------------------------------------------------------------------------ lona de andamio
def lona_obra(nivel, ancho=4.0):
    """lona de andamio de `ancho` (4,0 o 1,2: la de 4 sale 7 cm por cada lado, para doblar la esquina) × 4,4 m en dos alturas, cada una con su dobladillo atado a los tubos. Plano de atado en Y = 0; se embolsa hacia el frente."""
    M = Malla()
    X = ancho / 2 + (.045 if ancho > 2 else .005)
    for i, (z0, z1) in enumerate(((.13, 2.36), (2.30, 4.55))):
        y = -.030 - .012 * (1 - i)                                                                # la de arriba solapa por detrás de la de abajo
        M.suma(pano((-X, y), (X, y), z0, z1, nivel, u0=3 * i + int(ancho), hinche=.11 if ancho > 2 else .045, doble=True, semilla=f'andamio{i}{ancho}'))
        M.suma(amarres((-X, y), (X, y), z1, nivel))
    for z in (.15, 2.36, 4.55):
        M.suma(tubo([(-ancho / 2 - .03, .0, z), (ancho / 2 + .03, .0, z)], .024, (9, 6, 4)[nivel], region='galva', et='tubo', tapa=True))
    return M


def col_lona_obra(ancho=4.0):
    return Col().caja((-ancho / 2 + .04, -.12, .10), (ancho / 2 - .04, .03, 4.56))


# ------------------------------------------------------------------------------------------------ valla de obra con lona
def _ladrillos(dim, c, nivel, fase=0.0):
    """taco de ladrillo hueco apilado: la testa de los huecos por los cuatro lados."""
    L_, H = A.TAM['obra']
    x, y, w, h = A.OBRA['ladrillo']

    def que(P, N):
        e = np.argmax(np.abs(N), 1)
        s = np.where(e == 0, P[:, 1], P[:, 0]) / 2 + .5 + fase
        t = np.where(e == 2, P[:, 1] + .5, (P[:, 2] + dim[2] / 2))
        return np.stack([(x + 3 + np.clip(s, 0, 1) * (w - 6)) / L_, (y + 3 + (1 - np.clip(t, 0, 1)) * (h - 6)) / H], 1)
    return caja12(dim, que, 'obra', 'ladrillo').mueve(mt(*c))


def _pale(c, nivel, largo=1.55, fondo=.86):
    M, K = Malla(), _K(nivel if nivel == 0 else 1)
    x, y, z = c
    if nivel == 2:
        return caja12((largo, fondo, .12), F('tablero', largo=0), 'comun', 'pale').mueve(mt(x, y, z + .06))
    for i in range(5):
        M.suma(K((largo, .10, .018), (x, y - fondo / 2 + .05 + i * (fondo - .10) / 4, z + .111), F('tablero', largo=0), 0, 'pale'))
    for i in range(3):
        for j in range(3):
            M.suma(K((.10, .10, .08), (x - largo / 2 + .05 + i * (largo - .10) / 2, y - fondo / 2 + .05 + j * (fondo - .10) / 2, z + .060), F('madera'), 0, 'pale'))
    for j in range(3):
        M.suma(K((largo, .10, .018), (x, y - fondo / 2 + .05 + j * (fondo - .10) / 2, z + .010), F('tablero', largo=0), 0, 'pale'))
    return M


def _tapa(c, dim, cae, nivel, semilla):
    """lona echada por encima de una carga: techo casi plano con charco y las cuatro caídas, con pico en las esquinas. c: centro del techo."""
    a, b = dim[0] / 2 + .012, dim[1] / 2 + .012
    fa = azar('tapa', semilla).uniform(0, 6.28, 3)

    def f(u, v):
        s, t = (-1 + 2 * u) * (a + cae), (-1 + 2 * v) * (b + cae)
        x, y = np.clip(s, -a, a), np.clip(t, -b, b)
        ex, ey = np.abs(s) - a, np.abs(t) - b
        e = np.maximum(np.maximum(ex, ey), 0)
        z = -.018 * np.cos(x * 2.3 + fa[0]) * np.cos(y * 3.1) - e * (1 + .10 * np.sin(s * 7 + t * 6 + fa[1]))
        fu = np.minimum(e, .30) * .10 + .012 * np.sin((s + t) * 11 + fa[2]) * (e > 0)
        esq = np.clip(np.minimum(ex, ey), 0, 1)                                                   # en la esquina sobra tela: sale de punta
        return np.stack([x + np.sign(s) * ((ex > 0) * fu + esq * .30), y + np.sign(t) * ((ey > 0) * fu * .6 + esq * .10), z + .008], 1)
    nu, nv = ((26, 16), (10, 8), (4, 4))[nivel]
    return rejilla(f, nu, nv, lambda u, v, P: uv_tela('lona', u * (2 * a + 2 * cae), .22 + .62 * v, .3), mat='obra', et='lona', fuera=(0, 0, 1), doble=nivel == 0, grueso=.003).mueve(mt(*c))


def acopio(nivel):
    """zona de acopio de una obra: 6,0 × 1,2 × 2,3 m. Valla trasladable por los cuatro lados, con la lona atada por fuera (una esquina se soltó con el temporal), y dentro palés de ladrillo
    de dos en dos, sacos bajo otra lona y los tablones del encofrado por encima. Tapa la vista y las balas de arriba abajo."""
    M, K, n0 = Malla(), _K(nivel), nivel == 0
    yv, seg = .515, (8, 5, 3)[nivel]
    tb = lambda p, rr=.019: tubo(p, rr, seg, region='galva', et='tubo')                          # noqa: E731
    for sy in (-1, 1):
        for k in range(3):
            x0, x1 = -2.98 + 2 * k, -1.02 + 2 * k
            M.suma(tb([(x0, sy * yv, .05), (x0, sy * yv, 2.25)])).suma(tb([(x1, sy * yv, .05), (x1, sy * yv, 2.25)]))
            for z in (.17, 2.22) if nivel else (.17, 1.16, 2.22):
                M.suma(tb([(x0, sy * yv, z), (x1, sy * yv, z)], .016))
            p, q = ((x0, -yv - .024), (x1, -yv - .024)) if sy < 0 else ((x1, yv + .024), (x0, yv + .024))
            su = (1, .92) if (sy, k) == (-1, 2) else (0, .55) if (sy, k) == (1, 0) else None
            M.suma(pano(p, q, .13, 2.24, nivel, u0=k * 3 + (sy > 0) * 2, hinche=.042, doble=n0 or bool(su), semilla=f'aco{sy}{k}', suelta=su))
            M.suma(amarres(p, q, 2.24, nivel))
        for x in (-2.86, -1.0, 1.0, 2.86):                                                        # pies de hormigón, a lo largo: no salen de la huella
            M.suma(K((.58 if abs(x) < 2 else .30, .20, .13), (x + (0 if abs(x) < 2 else -.02 * np.sign(x)), sy * .49, .065), F('losa'), .012, 'pie'))
            if nivel < 2 and abs(x) < 2:
                M.suma(K((.10, .035, .05), (x, sy * yv, 1.95), F('galva'), .004, 'brida')).suma(K((.10, .035, .05), (x, sy * yv, .55), F('galva'), .004, 'brida'))
        M.suma(cartel('obres', .84, (-.02 + .9 * (sy > 0), sy * (yv + .085), 1.50), 0 if sy < 0 else 180, 0, nivel))
    for sx in (-1, 1):                                                                            # testeros: uno con su lona, el otro a la vista
        for z in (.17, 2.22):
            M.suma(tb([(sx * 2.98, -yv, z), (sx * 2.98, yv, z)], .016))
    M.suma(pano((3.0, -yv), (3.0, yv), .13, 2.24, nivel, u0=6, hinche=.03, doble=n0, semilla='testero')).suma(amarres((3.0, -yv), (3.0, yv), 2.24, nivel))
    for x in np.linspace(-yv, yv, 11)[1:-1] if n0 else ():                                          # malla electrosoldada del testero abierto
        M.suma(tubo([(-2.985, x, .17), (-2.985, x, 2.22)], .0024, 3, region='galva', et='menudo'))
    for z in np.arange(.37, 2.2, .20) if n0 else ():
        M.suma(tubo([(-2.985, -yv, z), (-2.985, yv, z)], .0024, 3, region='galva', et='menudo'))
    r = azar('acopio')
    for x, pisos in ((-2.02, 2), (-.05, 1), (1.95, 2)):
        z = .02
        for i in range(pisos):
            g = (r.uniform(-.02, .02), r.uniform(-.015, .015))
            M.suma(_pale((x + g[0], g[1], z), nivel))
            M.suma(_ladrillos((1.56, .84, .98), (x + g[0], g[1], z + .12 + .49), nivel, .02 * i))
            z += 1.10
        if pisos == 1:                                                                            # encima, sacos bajo lona
            for i in range(4 if nivel < 2 else 0):
                M.suma(K((.62, .78, .15), (x - .36 + .72 * (i % 2), 0, z + .09 + .16 * (i // 2)), L('papel'), .05, 'saco'))
            M.suma(caja12((1.5, .80, .64), L('papel'), 'comun', 'saco').mueve(mt(x, 0, z + .33 + .1)))
            M.suma(_tapa((x, 0, z + .78), (1.52, .82), .46, nivel, 'sacos'))
        else:
            M.suma(_tapa((x, 0, z - .005), (1.56, .84), .20, nivel, f'palé{x}'))
    for i in range(4):                                                                            # tablones de encofrar, atravesados de palé a palé
        M.suma(K((4.3 - .25 * (i % 2), .19, .042), (.10 * (i % 3) - .1, -.28 + .20 * i, 2.27 + .046 * (i == 2)), F('tablero', largo=0), .004, 'tablon').mueve(mr('z', (-1.0, .6, 2.2, -.4)[i])))
    if nivel < 2:
        M.suma(hojas(16 if n0 else 6, lambda q: ((q.uniform(-2.7, 2.7), q.choice((-1, 1)) * q.uniform(.50, .58), .135), (0, 0, 1)), 'acopio'))
    return M


def col_acopio():
    return Col().caja((-3.0, -.58, 0), (3.0, .58, 2.26))


# ------------------------------------------------------------------------------------------------ sacas de la poda
def saca(nivel, variante=0):
    """saca de rafia de un metro cúbico, llena hasta la boca: panzuda, con las cuatro asas de cincha y la falda doblada. Lo que asoma son las ramas de mp_poda_*. b: más vencida y con el cartel."""
    M = Malla()
    fa = azar('saca', variante).uniform(0, 6.28, 5)
    H, a0 = (.97, .445) if variante == 0 else (.91, .452)

    def forma(a, z):
        """radio de la planta: cuadrado de cantos redondos que se hace panza a media altura."""
        t = np.clip(z / H, 0, 1.1)
        k = a0 - .035 * np.exp(-t * 9) + .040 * np.sin(np.clip(t, 0, 1) * pi) + .012 * np.sin(a * 2 + fa[0] + t * 2) * np.sin(t * pi)
        n = 7 - 3.4 * np.sin(np.clip(t, 0, 1) * pi)
        c, s = np.cos(a), np.sin(a)
        q = k / (np.abs(c) ** n + np.abs(s) ** n) ** (1 / n)
        return q + .006 * np.sin(a * 8 + fa[1]) * np.exp(-((t - .93) / .10) ** 2) + .004 * np.sin(a * 13 + fa[2] + t * 9) * (t < .3)

    def f(u, v):
        a, z = u * 2 * pi, H * v
        z = z - .028 * np.sin(a * 2 + fa[3]) * v ** 3
        x, y = forma(a, z) * np.cos(a), forma(a, z) * np.sin(a)
        ve = (.055, .03) if variante else (.012, -.01)
        return np.stack([x + ve[0] * v ** 1.6, y + ve[1] * v ** 1.6, z], 1)
    nu, nv = ((44, 12), (18, 5), (8, 2))[nivel]
    M.suma(rejilla(f, nu, nv, lambda u, v, P: uv_tela('lona', u * 4, .06 + .44 * v, .07), mat='obra', et='saca', fuera=None))
    M.suma(rejilla(lambda u, v: f(1 - u, np.ones(len(u))) * (1 - .10 * np.sin(v * pi / 2))[:, None] ** np.array([[1, 1, 0]]) - np.stack([0 * v, 0 * v, .11 * v], 1), nu, 1, lambda u, v, P: uv_tela('lona', u * 4, .50 - .05 * v, .07), mat='obra', et='saca', fuera=None))
    M.suma(rejilla(lambda u, v: np.stack([(2 * u - 1) * .36, (2 * v - 1) * .36, H - .12 + .05 * np.cos(u * 5) * np.sin(v * 4)], 1), 3, 3, L('masa'), et='menudo', fuera=(0, 0, 1)))
    if nivel < 2:
        for i in range(4):                                                                        # asas: dos de pie, dos caídas
            a = pi / 4 + i * pi / 2
            o = np.array([np.cos(a), np.sin(a)]) * forma(np.array([a]), np.array([H * .95]))[0] * .97
            t_ = np.array([-np.sin(a), np.cos(a)])
            cae = (i + variante) % 2
            P = []
            for k in np.linspace(0, 1, 7 if nivel == 0 else 4):
                w, h = (k - .5) * .26, np.sin(k * pi) ** .7
                P.append([*(o + t_ * w * (1 - .3 * h) + o / np.linalg.norm(o) * (.01 + (.10 * h if cae else .03 * h))), H * .90 + (-.20 if cae else .21) * h])
            M.suma(tubo(P, .012, 5 if nivel == 0 else 3, L('crema'), et='asa', arriba=(*(o / np.linalg.norm(o)), 0)))
    if variante:
        M.suma(cartel('poda', .58, (.03, -a0 - .062, .56), 2, 3, nivel))
    return M


def col_saca(variante=0):
    return Col().caja((-.47, -.47, 0), (.49, .47, .92))
