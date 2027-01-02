"""Contenedor de obra, marquesina roja, puesto de mercadillo recogido, macetón, barrera de plástico, gavión con losa y cepellón del pino."""
import numpy as np

from costa_veh.malla import Malla, mr, mt, unit

from . import plan as A
from .formas import Col, E, F, L, azar, caja, hojas, lamina, rejilla, torno, tubo

pi = np.pi


ALTO = A.TAM['obra'][1]                                                   # la lámina obra, en píxeles de alto


def _K(nivel):
    return lambda d, c, q, r=.008, et='', mat='comun', sin=(): caja(d, c, q, mat=mat, r=r, nivel=nivel if r > .004 else 1, et=et, sin=sin)


# ------------------------------------------------------------------------------------------------ contenedor
CL, CW, CH = 6.06, 2.44, 2.59


def _golpes(semilla, n=7):
    r = azar('golpe', semilla)
    G = [(r.uniform(-2.5, 2.5), r.uniform(.5, 2.2), r.uniform(.16, .42), r.uniform(.022, .060)) for _ in range(n)]

    def f(s, z):
        d = np.zeros_like(s)
        for a, b, q, h in G:
            d = np.maximum(d, h * np.exp(-((s - a) ** 2 + ((z - b) * 1.3) ** 2) / q ** 2))
        return d
    return f


def contenedor(nivel):
    K = _K(nivel)
    M = Malla()
    q = lambda e=1, a=0., b=1., alto=(0, CH): F('contenedor', largo=e, v0=a, v1=b, alto=alto)                          # noqa: E731
    w, l_ = CW / 2, CL / 2
    viga = lambda e: F('contenedor', largo=e, v0=.14, v1=.26)                                                             # noqa: E731
    alta = lambda e: F('contenedor', largo=e, v0=.80, v1=.92)                                                            # noqa: E731
    for sg in (-1, 1):                                                                            # largueros y pilares
        M.suma(K((.06, CL - .3, .16), (sg * (w - .03), 0, .15), viga(1), .010, 'viga', 'obra'))
        M.suma(K((.06, CL - .3, .06), (sg * (w - .03), 0, CH - .055), alta(1), .010, 'viga', 'obra'))
        for sy in (-1, 1):
            M.suma(K((.15, .15, CH - .22), (sg * (w - .075), sy * (l_ - .075), CH / 2), q(2), .012, 'pilar', 'obra'))
            for z in (.059, CH - .059):                                                          # esquineras con su ojal
                M.suma(K((.162, .178, .118), (sg * (w - .081), sy * (l_ - .089), z), viga(0), .012, 'esquina', 'obra'))
                if nivel < 2:
                    an = np.linspace(0, 2 * pi, 11 if nivel == 0 else 7)[:-1]
                    M.suma(lamina(np.stack([np.full(len(an), sg * (w + .0015)), sy * (l_ - .089) + .026 * np.cos(an), z + .046 * np.sin(an)], 1), L('vacio'), (sg, 0, 0), et='menudo'))
                    M.suma(lamina(np.stack([sg * (w - .081) + .026 * np.cos(an), np.full(len(an), sy * (l_ + .0015)), z + .046 * np.sin(an)], 1), L('vacio'), (0, sy, 0), et='menudo'))
    for sy in (-1, 1):
        M.suma(K((CW - .3, .10, .15), (0, sy * (l_ - .06), .14), viga(0), .010, 'viga', 'obra'))
        M.suma(K((CW - .3, .10, .11), (0, sy * (l_ - .06), CH - .06), alta(0), .010, 'viga', 'obra'))

    # paños de greca: cresta 70, flanco 68, valle 72, flanco 68 (278 mm); fondo 36 mm
    def greca(a, b, zs, donde, golpe):
        ss, hh, s = [a], [0.0], a + .03
        while s + .278 < b - .02 and nivel < 2:
            for d, h in ((0, 0), (.068, 1), (.140, 1), (.208, 0)):
                ss.append(s + d); hh.append(h)                                                      # noqa: E702
            s += .278
        ss.append(b); hh.append(0)                                                                # noqa: E702
        ss, hh = np.array(ss), np.array(hh)
        N = []
        P, U, T, o = [], [], [], 0
        for i in range(len(ss) - 1):                                                              # cada cara por su lado: canto vivo
            s0, s1, h0, h1 = ss[i], ss[i + 1], hh[i], hh[i + 1]
            S_, Z_ = np.meshgrid([s0, s1], zs, indexing='ij')
            H_ = np.broadcast_to(np.array([h0, h1])[:, None], S_.shape) * .036 + golpe(S_, Z_)
            e = .02
            dzs = (golpe(S_, Z_ + e) - golpe(S_, Z_ - e)) / (2 * e)
            dss = (golpe(S_ + e, Z_) - golpe(S_ - e, Z_)) / (2 * e) + (h1 - h0) * .036 / max(s1 - s0, 1e-6)
            if donde[0] == 'x':
                sg = donde[1]
                P.append(np.stack([sg * (w - .012 - H_), S_, Z_], -1).reshape(-1, 3))
                N.append(unit(np.stack([np.full(S_.shape, sg * 1.0), dss, dzs], -1)).reshape(-1, 3))
            else:
                sg = donde[1]
                P.append(np.stack([S_, sg * (l_ - .03 - H_), Z_], -1).reshape(-1, 3))
                N.append(unit(np.stack([dss, np.full(S_.shape, sg * 1.0), dzs], -1)).reshape(-1, 3))
            nz = len(zs)
            U.append(np.stack([S_ / 4 + .17 * sg + (.37 if donde[0] == 'y' else 0), (1.5 + (1 - Z_ / CH) * 1021) / ALTO], -1).reshape(-1, 2))
            k = np.arange(2 * nz).reshape(2, nz)
            a_, b_, c_, d_ = k[0, :-1], k[1, :-1], k[1, 1:], k[0, 1:]
            T.append(np.concatenate([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)]) + o)
            o += 2 * nz
        UU = np.concatenate(U)
        from costa_veh.solidos import pieza
        return pieza(np.concatenate(P), np.concatenate(N), np.concatenate(T), lambda P_, N_: UU, mat='obra', et='greca')
    zs = np.linspace(.20, CH - .07, (10, 5, 2)[nivel])
    for sg in (-1, 1):
        M.suma(greca(-l_ + .14, l_ - .14, zs, ('x', sg), _golpes(sg + 5)))
    M.suma(greca(-w + .14, w - .14, zs, ('y', 1), _golpes(9, 4)))                                     # el fondo; las puertas, en −Y
    # techo de greca suave
    nt = (21, 10, 1)[nivel]
    yy = np.linspace(-l_ + .12, l_ - .12, nt * 2 + 1)
    zz = CH - .035 + .010 * (np.arange(len(yy)) % 2)
    PP = np.concatenate([np.stack([np.full(len(yy), x), yy, zz], 1) for x in (-w + .03, w - .03)])
    n_ = len(yy)
    T = np.concatenate([[(i, i + n_, i + n_ + 1), (i, i + n_ + 1, i + 1)] for i in range(n_ - 1)])
    from costa_veh.solidos import pieza
    M.suma(pieza(PP, np.broadcast_to([0, 0, 1.], PP.shape), T, lambda P, N: np.stack([P[:, 1] / 4, (200 + (P[:, 0] / CW + .5) * 560) / ALTO], 1), mat='obra', et='techo'))
    M.suma(lamina([(-w + .05, -l_ + .1, .10), (w - .05, -l_ + .1, .10), (w - .05, l_ - .1, .10), (-w + .05, l_ - .1, .10)], L('negro'), (0, 0, -1), et='bajos'))
    # puertas
    for sg in (-1, 1):
        xc = sg * (w - .15 - .535)
        M.suma(K((1.06, .045, CH - .38), (xc, -l_ + .045, CH / 2 + .01), q(2), .010, 'puerta', 'obra'))
        for z in (.55, 1.30, 2.05) if nivel < 2 else ():                                           # resaltes de la hoja
            M.suma(K((.90, .018, .50), (xc, -l_ + .020, z), q(2), .008, 'puerta', 'obra'))
        for dx in (-.30, .26):                                                                    # dos barras por hoja, con levas, guías y manilla
            x = xc + dx
            M.suma(tubo([(x, -l_ - .012, .12), (x, -l_ - .012, CH - .11)], .0170, (9, 5, 3)[nivel], region='galva', k=1., et='barra'))
            if nivel < 2:
                for z in (.155, .62, 1.55, 2.02, CH - .155):
                    M.suma(K((.095, .030, .060), (x, -l_ - .008, z), F('galva'), .006, 'barra'))
                M.suma(K((.40 if dx > 0 else .36, .016, .034), (x - sg * .17, -l_ - .040, 1.06 + .03 * (dx > 0)), F('galva', largo=0), .006, 'barra').mueve(mt(0, 0, 0)))
                M.suma(K((.055, .03, .12), (x - sg * .30, -l_ - .018, 1.07), F('galva'), .006, 'barra'))
        if nivel < 2:
            for z in np.linspace(.42, CH - .42, 4):
                M.suma(K((.10, .05, .11), (sg * (w - .135), -l_ - .002, z), q(2), .008, 'bisagra', 'obra'))
        M.suma(lamina([(sg * (w - .152) + d, -l_ + .018, z) for d, z in ((-.008, .2), (.008, .2), (.008, CH - .2), (-.008, CH - .2))], L('goma'), (0, -1, 0), et='menudo'))
    M.suma(lamina([(-.014, -l_ + .016, .2), (.014, -l_ + .016, .2), (.014, -l_ + .016, CH - .2), (-.014, -l_ + .016, CH - .2)], L('goma'), (0, -1, 0), et='menudo'))
    if nivel < 2:
        M.suma(K((.11, .05, .09), (.02, -l_ - .045, 1.20), F('galva'), .012, 'candado'))
        M.suma(K((.055, .03, .06), (.02, -l_ - .055, 1.11), L('amarillo'), .010, 'candado'))
        r = azar('cont')

        def sitio(r):
            a = r.random()
            if a < .7:
                return (r.uniform(-1.1, 1.1), r.uniform(-2.9, 2.9), CH - .022), (0, 0, 1)
            sg = r.choice((-1, 1))
            return (sg * (w + .002), r.uniform(-2.9, 2.9), .232 if a < .9 else r.uniform(.08, .2)), (sg, 0, .3)
        M.suma(hojas(70 if nivel == 0 else 24, sitio, 'contenedor'))
        del r
    return M


def col_contenedor():
    return Col().caja((-CW / 2, -CL / 2 - .02, .02), (CW / 2, CL / 2, CH))


# ------------------------------------------------------------------------------------------------ marquesina
def marquesina(nivel, largo=6.0):
    """abierta hacia −Y; el banco contra el vidrio de atrás y el mapa en el testero de la derecha (−X)."""
    K = _K(nivel)
    M, n0 = Malla(), nivel == 0
    H, P_ = 2.48, 1.50
    x0, x1 = -largo / 2 + .10, largo / 2 - .10
    yb, yf = P_ / 2 - .10, -P_ / 2 + .22
    ro = lambda e: F('rojo', largo=e)                                                                                     # noqa: E731
    n = 3 if largo < 5 else 4
    xs = np.linspace(x0, x1, n)
    for x in xs:                                                                                  # postes de atrás y ménsulas curvas
        M.suma(K((.09, .09, H - .10), (x, yb, (H - .10) / 2), ro(2), .016, 'poste'))
        M.suma(K((.18, .18, .014), (x, yb, .007), F('galva'), .004, 'placa'))
        M.suma(tubo([(x, yb, H - .45), (x, yb - .05, H - .22), (x, yb - .25, H - .10), (x, yf + .1, H - .06), (x, yf - .15, H - .055)], .030, (10, 6, 4)[nivel], region='rojo', et='mensula', arriba=(1, 0, 0)))
        if n0:
            for dx, dy in ((-.065, -.065), (.065, -.065), (-.065, .065), (.065, .065)):
                M.suma(tubo([(x + dx, yb + dy, .012), (x + dx, yb + dy, .034)], .010, 6, L('acero'), tapa=True, et='menudo'))
    for x in (x0, x1):                                                                            # poste de delante de cada testero
        M.suma(K((.07, .07, H - .06), (x, yf, (H - .06) / 2), ro(2), .014, 'poste'))
        M.suma(K((.15, .15, .014), (x, yf, .007), F('galva'), .004, 'placa'))
    for y, z, d in ((yb, H - .11, .08), (yf, H - .09, .07)):
        M.suma(K((x1 - x0, d, d), (0, y, z), ro(0), .014, 'larguero'))
    for z in (.20, 2.14):
        M.suma(K((x1 - x0, .045, .045), (0, yb, z), ro(0), .010, 'larguero'))
        for x in (x0, x1):
            M.suma(K((.045, yb - yf, .045), (x, (yb + yf) / 2, z), ro(1), .010, 'larguero'))
    # cubierta: bóveda baja de chapa roja con su canto y agua acumulada
    nb = (12, 7, 3)[nivel]
    yc0, yc1 = -P_ / 2 - .02, P_ / 2 + .02
    cu = lambda u: (yc0 + (yc1 - yc0) * u, H - .02 + .13 * np.sin(np.clip(u, 0, 1) * pi) ** .8 + .0 * u)                     # noqa: E731
    for dz, fu in ((0.03, (0, 0, 1)), (0, (0, 0, -1))):
        M.suma(rejilla(lambda u, v, dz=dz: np.stack([x0 - .10 + (x1 - x0 + .20) * v, cu(u)[0], cu(u)[1] + dz], 1), nb, 1 if nivel == 2 else 4, (lambda u, v, P: np.stack([P[:, 0] / 4 + .1, (416 + 6 + 212 * u) / 3072], 1)) if dz else (lambda u, v, P: A.uv('panel', .1 + .8 * v, .3 + .6 * u)), fuera=fu, et='cubierta'))
    for y, s_ in ((yc0, -1), (yc1, 1)):
        M.suma(K((x1 - x0 + .24, .05, .11), (0, y, H + .005), ro(0), .014, 'canto'))
    for sg in (-1, 1):
        u = np.linspace(0, 1, nb + 1)
        yy, zz = cu(u)
        M.suma(rejilla(lambda a, b, sg=sg: np.stack([np.full(len(a), sg * (x1 + .10)), cu(a)[0], (H - .05) * (1 - b) + (cu(a)[1] + .03) * b], 1), nb, 1, L('rojo'), fuera=(sg, 0, 0), et='canto'))
    # rótulo sobre el canto
    M.suma(K((1.5, .02, .09), (0, yc0 - .028, H + .005), L('blanco'), .004, 'rotulo'))
    M.suma(rejilla(lambda u, v: np.stack([-.72 + 1.44 * u, np.full(len(u), yc0 - .0395), H - .035 + .08 * v], 1), 1, 1, lambda u, v, P: A.uv('mapa', .09 + .62 * u, .925 + .045 * v), fuera=(0, -1, 0), et='rotulo'))
    def aviso(p, n, largo_):
        """las dos bandas blancas que dicen «aquí hay un vidrio»: se ven por las dos caras y a cualquier distancia. p(t, w, z); n: la normal de w > 0."""
        for z0, z1, tacos in ((1.40, 1.50, True), (.92, .97, False)):
            k = max(2, int(largo_ / (.17 if n0 else .34) + .5)) if tacos and nivel < 2 else 1
            for s_ in (1, -1):
                for i in range(k):
                    t0, t1 = (i + .10) / k if k > 1 else 0, (i + .90) / k if k > 1 else 1
                    M.suma(lamina([p(t0, s_ * .0055, z0), p(t1, s_ * .0055, z0), p(t1, s_ * .0055, z1), p(t0, s_ * .0055, z1)], L('blanco'), tuple(s_ * q for q in n), et='menudo'))
    # vidrios: detrás por paños y el testero de +X; el de −X lleva el mapa
    vid = lambda P, N, e, o: np.stack([((P[:, e] - o) * 300 + 20) / 1024, (1022 - (P[:, 2] - .2) * 256) / 1024], 1)           # noqa: E731
    for a, b in zip(xs[:-1], xs[1:]):
        for s_ in (1, -1):
            M.suma(lamina([(a + .05, yb + s_ * .004, .225), (b - .05, yb + s_ * .004, .225), (b - .05, yb + s_ * .004, 2.115), (a + .05, yb + s_ * .004, 2.115)], lambda P, N, a=a: vid(P, N, 0, a), (0, s_, 0), mat='glass', et='vidrio'))
        aviso(lambda t, w, z, a=a, b=b: (a + .05 + (b - a - .10) * t, yb + w, z), (0, 1, 0), b - a - .10)
    for s_ in (1, -1):
        M.suma(lamina([(x1 + s_ * .004, yf + .04, .225), (x1 + s_ * .004, yb - .05, .225), (x1 + s_ * .004, yb - .05, 2.115), (x1 + s_ * .004, yf + .04, 2.115)], lambda P, N: vid(P, N, 1, yf), (s_, 0, 0), mat='glass', et='vidrio'))
    aviso(lambda t, w, z: (x1 + w, yf + .04 + (yb - yf - .09) * t, z), (1, 0, 0), yb - yf - .09)
    # cajón del mapa: por dentro, plano de la red; por fuera, cartel
    ym = (yb + yf) / 2
    M.suma(K((.10, yb - yf - .08, 1.72), (x0, ym, 1.20), F('rojo', largo=2), .018, 'cajon'))
    for s_ in (1, -1):
        h, a_ = 1.44, .60
        # el plano entero; y el anuncio, que es una tira de ocho por uno, en tres franjas: el título, los peces y la invitación
        for v0, v1, uv_ in ((0, 1, lambda u, v, P: A.uv('mapa', u, v)),) if s_ > 0 else tuple((i / 3, (i + 1) / 3, lambda u, v, P, q=q: A.uv('vinilo', q[0] + (q[1] - q[0]) * u, .10 + .84 * v)) for i, q in enumerate(((.672, .932), (.422, .668), (.042, .398)))):
            M.suma(rejilla(lambda u, v, s_=s_, v0=v0, v1=v1: np.stack([np.full(len(u), x0 + s_ * .0515), ym + s_ * (u - .5) * 2 * a_ * .80, 1.20 + (v0 + (v1 - v0) * v - .5) * h], 1), 1, 1, uv_, fuera=(s_, 0, 0), et='mapa'))
        for y, z, d in ((ym, 1.20 + h / 2 + .012, (.008, 1.0, .024)), (ym, 1.20 - h / 2 - .012, (.008, 1.0, .024)), (ym - .49, 1.20, (.008, .024, h + .04)), (ym + .49, 1.20, (.008, .024, h + .04))) if nivel < 2 else ():
            M.suma(K(d, (x0 + s_ * .053, y, z), L('aluminio'), 0, 'menudo'))               # «menudo»: no da sombra. El marco pisa las cuatro esquinas del panel, que salían negras, y con ellas el panel entero
    # banco de listones
    bl, bx = min(2.6, largo - 2.2), .25
    for i in range(4):
        M.suma(K((bl, .088, .034), (bx, yb - .16 - .104 * i, .455), F('tablero', largo=0, v0=.02 + .25 * (i % 4), v1=.23 + .25 * (i % 4)), .008, 'banco'))
    for i in range(2):
        M.suma(K((bl, .028, .088), (bx, yb - .085, .66 + .13 * i), F('tablero', largo=0, v0=.52, v1=.73), .008, 'banco'))
    for sg in (-1, 1):
        x = bx + sg * (bl / 2 - .22)
        M.suma(K((.05, .46, .05), (x, yb - .30, .412), ro(1), .008, 'banco'))
        M.suma(K((.05, .05, .40), (x, yb - .46, .20), ro(2), .008, 'banco'))
        M.suma(K((.05, .03, .42), (x, yb - .066, .62), ro(2), .008, 'banco'))
    M.suma(torno([(.14, .0), (.15, .62), None, (.15, .62), (.155, .66), (.12, .68), (.11, .64)], (18, 10, 6)[nivel], region='perforada', vueltas=.9, et='papelera').mueve(mt(x1 - .28, yb - .30, .10)) if 0 else Malla())
    if nivel < 2:
        def sitio(r):
            if r.random() < .6:
                u = r.uniform(.05, .95)
                return (r.uniform(x0, x1), cu(u)[0], cu(u)[1] + .031), (0, (u - .5) * .35, 1)
            return (r.uniform(x0 + .2, x1 - .2), yb - .008, r.uniform(.3, 1.9)), (0, -1, 0)
        M.suma(hojas(60 if n0 else 18, sitio, f'marq{largo}'))
        M.suma(rejilla(lambda u, v: np.stack([-1.4 + .30 * u + .04 * v, np.full(len(u), yb - .0065), 1.62 + .22 * v - .03 * u], 1), 2, 1, lambda u, v, P: A.uv('cartel', .01 + .98 * u, .01 + .44 * v), fuera=(0, -1, 0), et='menudo'))
    return M


def col_marquesina(largo=6.0):
    H, P_ = 2.48, 1.50
    x0, x1, yb, yf = -largo / 2 + .10, largo / 2 - .10, P_ / 2 - .10, -P_ / 2 + .22
    bl, bx = min(2.6, largo - 2.2), .25
    C = Col().caja((x0 - .045, yb - .03, 0), (x1 + .045, yb + .03, 2.45)).caja((x1 - .035, yf - .03, 0), (x1 + .035, yb, 2.45)).caja((x0 - .05, yf - .03, 0), (x0 + .05, yb, 2.45))
    C.perfil([(-P_ / 2 - .04, H - .05), (P_ / 2 + .04, H - .05), (P_ / 2 + .04, H + .05), (P_ / 4, H + .13), (-P_ / 4, H + .13), (-P_ / 2 - .04, H + .05)], x0 - .11, x1 + .11)
    return C.caja((bx - bl / 2, yb - .52, 0), (bx + bl / 2, yb - .03, .475)).caja((bx - bl / 2, yb - .11, .475), (bx + bl / 2, yb - .03, .84))


# ------------------------------------------------------------------------------------------------ macetón
def maceton(nivel):
    """tiesto troncocónico de 1,5 m de boca y 1,3 de alto, con tierra, gravilla y colillas de hoja."""
    seg = (40, 20, 11)[nivel]
    M = Malla()
    pf = [(.49, .0), (.50, .035), (.53, .05), None, (.53, .05), (.60, .42), (.68, .86), (.72, 1.12), None, (.72, 1.12), (.750, 1.135), (.752, 1.26), (.735, 1.295), (.70, 1.30), (.672, 1.285), None, (.672, 1.285), (.662, 1.16)]
    if nivel == 2:
        pf = [(.50, 0), (.72, 1.12), None, (.72, 1.12), (.752, 1.14), (.752, 1.27), (.70, 1.30), (.665, 1.18)]
    M.suma(torno(pf, seg, region='oscuro', v=(.02, .98), et='tiesto'))

    def t(u, v):
        a, q = u * 2 * pi, .667 * v
        return np.stack([q * np.cos(a), q * np.sin(a), 1.175 + .055 * np.cos(v * 1.5) + .022 * np.sin(a * 3 + 1) * v + .012 * np.sin(a * 7) * v], 1)
    M.suma(rejilla(t, seg // 2, 4 if nivel < 2 else 1, lambda u, v, P: A.uv('tierra', .5 + P[:, 0] / 1.5, .5 + P[:, 1] / 1.5), fuera=(0, 0, 1), et='tierra'))
    if nivel < 2:
        M.suma(hojas(40 if nivel == 0 else 12, lambda r: ((lambda a, q: ((q * np.cos(a), q * np.sin(a), 1.245 - .05 * q / .66), (0, 0, 1)))(r.uniform(0, 6.28), .6 * np.sqrt(r.random()))), 'maceton', tam=(.03, .06)))
        M.suma(hojas(8 if nivel == 0 else 3, lambda r: ((lambda a: ((.745 * np.cos(a), .745 * np.sin(a), 1.302), (0, 0, 1)))(r.uniform(0, 6.28))), 'maceton2'))
    return M


def col_maceton():
    return Col().cilindro((0, 0), .50, 0, 1.12, 12, .72).cilindro((0, 0), .752, 1.12, 1.30, 12)


# ------------------------------------------------------------------------------------------------ barrera de plástico
def barrera(nivel):
    """módulo de 1,20 × 0,48 × 0,90 m: perfil de barrera de carretera, tapones, asas, machihembrado y restos de agua. A lo largo de X."""
    M = Malla()
    ho = [(.24, 0), (.24, .17), (.215, .20), (.125, .42), (.095, .50), (.085, .80), (.070, .86), (.045, .895), (0, .90)]
    if nivel == 2:
        ho = [(.24, 0), (.24, .18), (.10, .48), (.085, .84), (0, .90)]
    ho = np.array(ho)
    med = np.concatenate([ho * [1, 1], ho[::-1][1:] * [-1, 1]])
    L_ = .58
    nx = (14, 6, 1)[nivel]
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(med, axis=0).T))])
    xs = np.linspace(-L_, L_, nx + 1)
    from costa_veh.solidos import pieza
    P, N, U, T, o = [], [], [], [], 0
    hinche = lambda x, z: .010 * np.cos(x / L_ * pi / 2) * np.sin(np.clip(z / .9, 0, 1) * pi)                                # noqa: E731
    for i in range(len(med) - 1):
        a, b = med[i], med[i + 1]
        d = unit(b - a)
        n = np.array([-d[1], d[0]])
        if n @ ((a + b) / 2 - [0, .4]) < 0:
            n = -n
        for k, x in enumerate(xs):
            for q, sq in ((a, s[i]), (b, s[i + 1])):
                e = hinche(x, q[1])
                P.append((x, -(q[0] + np.sign(q[0]) * e), q[1]))
                N.append((0, -n[0], n[1]))
                U.append((x / 4 + .15, (1024 + 3 + (1 - min(q[1] / .9, 1) * .98) * 500) / ALTO))
        for k in range(nx):
            q = o + k * 2
            T += [(q, q + 1, q + 3), (q, q + 3, q + 2)]
        o += 2 * (nx + 1)
    UU = np.array(U)
    M.suma(pieza(np.array(P), np.array(N), T, lambda p, n_: UU, mat='obra', et='cuerpo'))
    for sg in (-1, 1):                                                                            # testeros con el macho y la hembra
        M.suma(lamina(np.stack([np.full(len(med), sg * L_), -med[:, 0], med[:, 1]], 1), lambda p, n_: np.stack([p[:, 1] / 4 + .5, (1024 + 3 + (1 - p[:, 2] / .9 * .98) * 500) / ALTO], 1), (sg, 0, 0), mat='obra', et='cuerpo'))
    M.suma(caja((.05, .10, .62), (L_ + .018, 0, .42), F('plastico', largo=2, v0=.4, v1=.9), mat='obra', r=.012, nivel=nivel, et='macho'))
    if nivel < 2:
        M.suma(lamina([(-L_ - .0015, -.055, .10), (-L_ - .0015, .055, .10), (-L_ - .0015, .055, .74), (-L_ - .0015, -.055, .74)], L('plast_osc'), (-1, 0, 0), et='menudo'))
        for sy in (-1, 1):                                                                        # ojos para la carretilla y rebaje de la banda
            for x in (-.30, .30):
                M.suma(lamina([(x - .085, sy * .2485, .035), (x + .085, sy * .2485, .035), (x + .085, sy * .2485, .115), (x - .085, sy * .2485, .115)], L('negro'), (0, sy, 0), et='menudo'))
            M.suma(rejilla(lambda u, v, sy=sy: np.stack([-.42 + .84 * u, sy * (.1005 - .006 * v + .010 * np.cos((-.42 + .84 * u) / L_ * pi / 2) * .9 + .0025), .565 + .15 * v], 1), 4, 1, lambda u, v, P: A.uv('rojiblanco', np.abs((u * 4) % 2 - 1), v), fuera=(0, sy, 0), et='banda'))
        M.suma(torno([(.050, .895), (.050, .918), (.042, .925), (.001, .926)], (16, 8, 5)[nivel], L('plast_osc'), et='tapon').mueve(mt(.20, 0, 0)))
        M.suma(torno([(.030, 0), (.030, .02), (.001, .024)], (12, 6, 5)[nivel], L('plast_osc'), et='tapon').mueve(mt(-.46, -.247, .075) @ mr('x', 90)))
        M.suma(hojas(9 if nivel == 0 else 3, lambda r: ((r.uniform(-.5, .5), r.choice((-1, 1)) * r.uniform(.217, .236), .187), (0, 0, 1)), 'barrera', tam=(.03, .06)))
    return M


def col_barrera():
    return Col().caja((-.60, -.245, 0), (.62, .245, .20)).perfil([(-.215, .20), (.215, .20), (.10, .48), (-.10, .48)], -.60, .62).caja((-.60, -.095, .48), (.60, .095, .90))


# ------------------------------------------------------------------------------------------------ gavión con losa
def gavion(nivel):
    """jaula de 2,0 × 0,46 × 0,95 m a lo largo de X, con piedra, malla y losa blanca de 2,0 × 0,54 × 0,15."""
    M = Malla()
    lx, ly, h = .995, .23, .95
    r = azar('gavion')
    ph = r.uniform(0, 6.28, 6)
    bul = lambda a, z: .014 * (np.sin(a * 11 + ph[0]) * np.sin(z * 13 + ph[1]) + .8 * np.sin(a * 19 + ph[2] + z * 7) + .6 * np.sin(z * 23 + ph[3]))            # noqa: E731
    nu, nv = ((34, 16), (12, 6), (1, 1))[nivel]
    for sg in (-1, 1):
        M.suma(rejilla(lambda u, v, sg=sg: np.stack([(-1 + 2 * u) * lx, sg * (ly - .014 + (bul((-1 + 2 * u) * lx + sg * 3, v * h) if nivel < 2 else 0) * np.minimum(1, 14 * np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)))), v * h], 1), nu, nv,
                       lambda u, v, P, sg=sg: np.stack([P[:, 0] / 4 + (.25 if sg > 0 else .77), (1344 + 3 + (1 - v) * 378) / 3072], 1), fuera=(0, sg, 0), et='piedra'))
        M.suma(rejilla(lambda u, v, sg=sg: np.stack([np.full(len(u), sg * (lx - .012)), (-1 + 2 * u) * (ly - .014), v * h], 1), (6, 3, 1)[nivel], (10, 4, 1)[nivel], lambda u, v, P, sg=sg: np.stack([P[:, 1] / 4 + .5 + sg * .2, (1344 + 3 + (1 - v) * 378) / 3072], 1), fuera=(sg, 0, 0), et='piedra'))
    if nivel < 2:                                                                                # malla electrosoldada de 10 cm
        g = .0022 if nivel == 0 else .003
        q = F('galva')
        for sg in (-1, 1):
            for x in np.arange(-.95, .96, .10 if nivel == 0 else .20):
                M.suma(caja((g * 2, g * 2, h - .01), (x, sg * (ly + .006), h / 2), L('acero'), r=0, et='menudo', sin=('+z', '-z', '-y' if sg > 0 else '+y')))
            for z in np.arange(.05, .95, .10 if nivel == 0 else .20):
                M.suma(caja((2 * lx, g * 2, g * 2), (0, sg * (ly + .009), z), L('acero'), r=0, et='menudo', sin=('+x', '-x', '-y' if sg > 0 else '+y')))
            for y in (-.15, -.05, .05, .15):
                M.suma(caja((g * 2, g * 2, h - .01), (sg * (lx + .002), y, h / 2), L('acero'), r=0, et='menudo', sin=('+z', '-z')))
            for sx in (-1, 1):
                M.suma(tubo([(sx * lx, sg * (ly + .004), 0), (sx * lx, sg * (ly + .004), h)], .006, 5, q, et='menudo'))
    M.suma(caja((2.0, .54, .145), (0, 0, h + .0725 + .004), F('losa', largo=0), r=.014, nivel=nivel, et='losa'))
    if nivel < 2:
        M.suma(hojas(13 if nivel == 0 else 5, lambda r: ((r.uniform(-.95, .95), r.uniform(-.24, .24), h + .1505), (0, 0, 1)), 'gavion'))
    return M


def col_gavion():
    return Col().caja((-1, -.235, 0), (1, .235, .95)).caja((-1, -.27, .95), (1, .27, 1.10))


# ------------------------------------------------------------------------------------------------ cepellón
def cepellon(nivel, ancho=1.55, alto=2.2):
    """torta de raíces y tierra levantada de canto: la cara de abajo mira a +Y, el tronco sale hacia −Y por z = 0,62. Losas de caucho azul arrancadas alrededor."""
    M = Malla()
    r = azar('cepellon')
    ph = r.uniform(0, 6.28, 8)
    zc = .80
    nu, nv = ((56, 12), (26, 6), (12, 3))[nivel]

    def borde(a):
        k = 1 + .10 * np.sin(a * 3 + ph[0]) + .07 * np.sin(a * 5 + ph[1]) + .045 * np.sin(a * 9 + ph[2])
        x = ancho * np.cos(a) * k
        z = np.where(np.sin(a) > 0, (alto - zc) * np.sin(a) * (1 + .05 * np.sin(a * 7 + ph[3])), (zc + .12) * np.sin(a))
        return x, z

    def cara(s):
        def f(u, v):
            a = u * 2 * pi
            x, z = borde(a)
            q = v ** .8
            ru = .075 * np.sin(a * 6 + ph[4] + v * 5) * np.sin(v * 9 + ph[5]) + .05 * np.sin(a * 13 + ph[6]) * v + .04 * np.sin(v * 17 + a * 2)
            hondo = (.50 if s > 0 else .30) * (1 - v ** 2.6) + (ru * np.minimum(1, (1 - v) * 5) if nivel < 2 else 0)
            return np.stack([x * q, .36 + s * hondo + .14 * np.sin(a * 2 + ph[7]) * v, zc + z * q - .0], 1)
        return f
    uvt = lambda u, v, P: A.uv('tierra', .5 + P[:, 0] / 3.6, .5 + (P[:, 2] - 1.0) / 2.5)                                          # noqa: E731
    for s in (1, -1):
        M.suma(rejilla(cara(s), nu, nv, uvt, fuera=(0, s, 0), et='tierra'))
    # raíces gordas pegadas a la cara, del centro afuera, y sobresaliendo por el borde
    for i in range((15, 9, 4)[nivel]):
        a = -.25 + (pi + .5) * (i + r.uniform(.1, .9)) / (15, 9, 4)[nivel]
        g = r.uniform(.035, .075)
        C = []
        for q in np.linspace(.05, 1.18, (9, 5, 3)[nivel]):
            a2 = a + .22 * np.sin(q * 5 + i) * q
            p = cara(1)(np.array([a2 / 2 / pi % 1]), np.array([min(q, 1)]))[0]
            k = max(q - 1, 0) * ancho * 1.6
            C.append([p[0] + np.cos(a2) * k, p[1] + .02 - k * .3, max(p[2] + np.sin(a2) * k, .04)])
        M.suma(tubo(C, np.linspace(g, g * .30, len(C)), (8, 5, 3)[nivel], region='madera', et='raiz', v=(.2, .7)))
    # raíces: salen de la cara y cuelgan o apuntan al cielo, rotas
    nr = (52, 22, 7)[nivel]
    for i in range(nr):
        a = r.uniform(-.35, pi + .35)
        v0 = r.uniform(.25, .92)
        p = cara(1)(np.array([a / 2 / pi % 1]), np.array([v0]))[0] - [0, .04, 0]
        x, z = np.cos(a), np.sin(a)
        d = unit(np.array([x * r.uniform(.3, 1), r.uniform(.25, 1.0), z * r.uniform(.3, 1)]))
        l_, g = r.uniform(.35, 1.05) * (1.1 if i < nr * .4 else .7), r.uniform(.012, .042) if i < nr * .5 else r.uniform(.005, .012)
        C, n = [p], 6 if nivel == 0 else 4 if nivel == 1 else 2
        for k in range(n):
            d = unit(d + r.normal(0, .26, 3) + [0, 0, -.10 - .10 * k / n])
            q = C[-1] + d * l_ / n
            q[2] = max(q[2], .03)
            C.append(q)
        M.suma(tubo(C, np.linspace(g, g * .22, n + 1), (7, 4, 3)[nivel], region='madera', et='raiz', v=(.2, .7)))
    # terrones y losetas de caucho levantadas
    for i in range((34, 14, 0)[nivel]):
        a, q = r.uniform(0, 2 * pi), r.uniform(.5, 1.0) ** .6
        x, y = np.cos(a) * ancho * 1.25 * q, .45 + np.sin(a) * 1.15 * q
        s_ = r.uniform(.04, .15)
        B = caja((s_ * 2, s_ * 1.5, s_ * 1.2), (0, 0, 0), E('tierra', ((-.4, -.4), (.4, .4)), (0, 1)), r=s_ * .42, nivel=0 if s_ > .08 and nivel == 0 else 1, et='terron')
        M.suma(B.mueve(mt(x, y, s_ * .35) @ mr('z', r.uniform(0, 90)) @ mr('x', r.uniform(-30, 30))))
    for i in range((5, 4, 2)[nivel]):
        a = (.35, 1.05, 1.75, 2.45, 2.95)[i] + r.uniform(-.12, .12)
        w, d_ = r.uniform(.42, .80), r.uniform(.40, .62)
        x, y = np.cos(a) * (ancho + .05), .62 + np.sin(a) * .78
        pl = np.array([(-w / 2, 0), (w / 2, 0), (w / 2 * r.uniform(.6, 1), d_ * .7), (w * .1, d_), (-w / 2 * r.uniform(.6, 1), d_ * .8)])
        g = .045
        Q = Malla()
        top = np.c_[pl, np.full(5, g)]
        Q.suma(lamina(top, lambda P, N: A.uv('caucho', .5 + P[:, 0] / 1.0, .1 + P[:, 1] / 1.0), (0, 0, 1), et='caucho'))
        Q.suma(lamina(np.c_[pl, np.zeros(5)], L('negro'), (0, 0, -1), et='caucho'))
        for j in range(5):
            p, q = pl[j], pl[(j + 1) % 5]
            n_ = unit(np.array([(q - p)[1], -(q - p)[0], 0]))
            Q.suma(lamina([(*p, 0), (*q, 0), (*q, g), (*p, g)], L('plast_osc') if j else L('negro'), n_, et='caucho'))
        M.suma(Q.mueve(mt(x, y, .02) @ mr('z', np.degrees(a) - 90 + r.uniform(-12, 12)) @ mr('x', -r.uniform(8, 34) if np.sin(a) > .1 else r.uniform(4, 14))))
    return M


def col_cepellon(ancho=1.55, alto=2.2):
    C = Col()
    pl = lambda k: [(ancho * k, .0), (ancho * .98 * k, .55), (ancho * .5 * k, .80), (-ancho * .5 * k, .80), (-ancho * .98 * k, .55), (-ancho * k, .0), (-ancho * .5 * k, .06 - .06), (ancho * .5 * k, 0)]       # noqa: E731
    C.prisma(pl(.98)[:6], 0, 1.05).prisma([(x * .86, .10 + y * .82) for x, y in pl(1)[:6]], 1.05, 1.65).prisma([(x * .55, .14 + y * .7) for x, y in pl(1)[:6]], 1.65, alto)
    return C
