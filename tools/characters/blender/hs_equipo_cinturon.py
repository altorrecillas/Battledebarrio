# Battle de Barrio - equipo táctico: cinturón de combate, funda de pistola de pernera, rodilleras, brazalete.
import math
import numpy as np
from hs_equipo_lib import *
from hs_equipo_cuerpo import Funda
from hs_equipo_chaleco import lin_filas_


class Cinturon:
    """Anillo del cinturón: cadera (envolvente del tronco) casi recto en vertical. a = arco en metros (0 = delante, + = izquierda
    del soldado), b = altura desde el centro."""

    def __init__(self, cu, zc=None):
        zc = (cu.cintura - .006) if zc is None else zc      # a la altura de la pretina
        n = 720
        th = np.linspace(-math.pi, math.pi, n + 1)
        self.z = lambda t: zc + .010 * (.5 - .5 * np.cos(t)) - .004 * np.cos(t)
        P = np.zeros((n + 1, 9, 3))
        bs = np.linspace(-.036, .036, 9)
        R = np.stack([np.linalg.norm(cu.tronco.punto(th, self.z(th) + b)[:, :2] - np.stack([0 * th, cu.tronco.cy(self.z(th) + b) + 0 * th], 1), axis=1) for b in bs], 1)
        m = R.max(axis=1, keepdims=True)
        R = .10 * m + .90 * R + .0022
        R = suaviza(R, 6, cu=False)
        for j, b in enumerate(bs):
            z = self.z(th) + b
            P[:, j] = np.stack([np.sin(th) * R[:, j], cu.tronco.cy(z) - np.cos(th) * R[:, j], z], 1)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, 4], axis=0), axis=1))])
        a = L - np.interp(0, th, L)
        self.S = SupRej(P, su=a, sv=bs)
        self.th, self.a, self.L = th, a, L[-1]

    def a_de(self, grados):
        return float(np.interp(math.radians(grados), self.th, self.a))

    def sitio(self, grados, b=0.0, h=.012):
        """Matriz para colgar algo en el cinturón: x = tangente, y = arriba, z = hacia fuera."""
        P, T, B, N = (np.asarray(q).reshape(-1) for q in self.S.marco(np.float64(self.a_de(grados)), np.float64(0)))
        n = unit([N[0], N[1], 0])
        return mat4(P + n * h + np.array([0, 0, b]), np.cross([0, 0, 1.0], n), [0, 0, 1.0], n)


def hebilla_cinturon():
    """Hebilla metálica de dos cuerpos con pulsadores laterales (diseño propio). z = fuera."""
    A = Alta()
    cuerpo = redondea([(-.031, -.0215), (.012, -.0215), (.017, -.013), (.017, .013), (.012, .0215), (-.031, .0215)], [.004, .003, .002, .002, .003, .004])
    hue = [redondea([(-.0275, -.0185), (-.0225, -.0185), (-.0225, .0185), (-.0275, .0185)][::-1], .0015)]
    A.bm(bm_extruye(cuerpo, .0085, .0014, 3, agujeros=hue), 'metal')
    macho = redondea([(.0165, -.0125), (.031, -.0205), (.036, -.0205), (.036, .0205), (.031, .0205), (.0165, .0125)], .002)
    hue2 = [redondea([(.0285, -.0175), (.0325, -.0175), (.0325, .0175), (.0285, .0175)][::-1], .0014)]
    A.bm(bm_extruye(macho, .0072, .0012, 3, agujeros=hue2), 'metal')
    A.bm(bm_extruye(redondea([(-.018, -.012), (.008, -.012), (.0115, 0), (.008, .012), (-.018, .012)], .002), .0098, .0009, 2), 'metal')
    for s in (-1, 1):
        A.bm(bm_caja(.013, .0042, .0052, .0011, 2), 'acero', tras(.002, s * .0222, .0044))
        for k in range(4):
            A.bm(bm_caja(.0009, .0050, .0054, .0003, 1), 'metal', tras(-.002 + k * .0028, s * .0223, .0044))
        A.une(remache(.0026, 'acero'), tras(-.0145, s * .0165, .0085))
    return A


def cinturon(cu):
    c = Cinturon(cu)
    S = c.S
    A, B = Alta(), Baja()
    # manga acolchada (abierta por delante)
    a0, a1 = c.a_de(-152 + 180 - 0) , 0
    ini, fin = c.a_de(24), c.a_de(24)
    L2 = c.L / 2
    # se recorre de +24° a +336° pasando por la espalda: superficie periódica
    Sp = Sup(lambda a, b: S.fn(np.mod(a + L2, 2 * L2) - L2, b), eps=.0012)
    la, lb = lineas(ini, 2 * L2 - fin, .0026, .006, 5), lineas(-.034, .034, .0022, .007, 6)
    AA, BB = np.meshgrid(la, lb, indexing='ij')
    db = np.minimum(BB + .034, .034 - BB)
    d = np.minimum(db, np.minimum(AA - la[0], la[-1] - AA))
    h = .0085 * perfil_borde(d, .009, 2) + .0009 * fbm(AA * 26, BB * 18, 1, seed=41) * sstep(0, .02, d) - .0008 * np.exp(-((d - .0095) / .0013) ** 2)
    P, N = Sp.ev(AA, BB)
    A.rejilla(P + N * h[..., None], 'cordura', ua=la, ub=lb)
    A.rejilla(P - N * .0006, 'malla3d', ua=la, ub=lb, gira=True)
    poli = [(la[0] + .001, y) for y in np.linspace(.034, -.034, 20)] + [(x, -.034) for x in np.linspace(la[0], la[-1], 300)][1:] + [(la[-1] - .001, y) for y in np.linspace(-.034, .034, 20)][1:] + [(x, .034) for x in np.linspace(la[-1], la[0], 300)][1:-1]
    P, D, N = contorno(Sp, poli)
    ribete(A, P + N * .0015, D, w=.009, bulto=.002)
    # cinturón de cincha rígida de 45 mm con capa MOLLE
    Se = Sup(lambda a, b: (lambda q: q[0] + q[1] * .0085)(Sp.ev(a, b)), eps=.0012)
    Sd = Sup(lambda a, b: (lambda q, k: q[0] + q[1] * k[..., None])(Sp.ev(a, b), .0045 + .0045 * sstep(ini - .004, ini + .012, np.where(a < 0, -a, a)) * (np.abs(a) < L2) + .0045 * (np.abs(a) >= L2)), eps=.0012)
    todo = np.linspace(-L2, L2, 521)
    AA, BB = np.meshgrid(todo[:-1], .0225 * np.array([-1, -.985, -.95, -.88, -.6, -.2, .2, .6, .88, .95, .985, 1]), indexing='ij')
    P, N = Sd.ev(AA, BB)
    e = np.abs(BB) / .0225
    h = .0034 * perfil_borde((1 - e) * .0225, .0012) + .0003 * np.exp(-((e - .93) / .05) ** 2)
    A.rejilla(P + N * h[..., None], 'cincha', ua=todo[:-1], ub=BB[0], cu=True)
    for y in (-.0185, .0185):
        costura(A, Sd, [(-L2 + .001, y), (L2 - .001, y)], alto=.0036)
    Sm = Sup(lambda a, b: (lambda q: q[0] + q[1] * .0030)(Sd.ev(a, b)), eps=.0012)
    molle(A, Sm, ini + .030, 2 * L2 - fin - .030, 0.0)
    # hebilla y cabo
    M = c.sitio(0, .0, .0075)
    A.une(hebilla_cinturon(), M)
    # baja: manga + cincha
    k = np.linspace(la[0], la[-1], 41)
    k = np.concatenate([[k[0]], [k[0] + .005], k[1:-1], [k[-1] - .005], [k[-1]]])
    b = np.array([-.036, -.030, .030, .036])
    B.sup(Sp, k, b, h=lambda x, y: np.where((np.abs(y) > .035) | (x <= k[0]) | (x >= k[-1]), .0008, .0088))
    k = np.linspace(-L2, L2, 57)[:-1]
    bb = np.array([-.0225, -.0222, .0222, .0225])
    AA, BB = np.meshgrid(k, bb, indexing='ij')
    P, N = Sd.ev(AA, BB)
    h = np.where(np.abs(BB) > .02235, 0, .0052)
    # la capa MOLLE sobresale en la parte de atrás
    B.rejilla(P + N * np.where(np.abs(BB) > .02235, -.001, np.where(np.abs(AA) < ini + .02, .0036, .0060))[..., None], np.append(k, L2), np.array([-.027, -.0225, .0225, .027]), cu=True)
    B.bm(bm_extruye(redondea([(-.031, -.0225), (.036, -.0215), (.036, .0215), (-.031, .0225)], .003, n=1), .0088, .0012, 1, bisel_abajo=False), M, quita=lambda f: f.normal.z < -.9)
    ajusta(A, B, lambda Q: np.stack([0 * Q[:, 2], cu.tronco.cy(Q[:, 2]) + 0 * Q[:, 2], Q[:, 2]], 1), cu.vt[np.abs(cu.vt[:, 2] - c.S.p(np.float64(0), np.float64(0))[2]) < .07], margen=.0008, radio=.018, pasadas=3)
    # labio acolchado de arriba: cierra el hueco entre la manga y la camisa
    def labio(a, m):
        P = Sp.p(a, np.full(len(a), .0315))
        e = np.stack([0 * a, cu.tronco.cy(P[:, 2]) + 0 * a, P[:, 2]], 1)
        r = np.linalg.norm(P - e, axis=1)
        t = np.arctan2(P[:, 0], -(P[:, 1] - e[:, 1]))
        ri = np.array([np.linalg.norm((cu.tronco.punto(np.array([x]), np.array([z - .002]))[0] - [0, y, 0])[:2]) for x, z, y in zip(t, P[:, 2], e[:, 1])]) - .0045
        ri = np.minimum(ri, r)
        v = np.linspace(0, 1, m)
        R = (r + .004)[:, None] * (1 - v) + ri[:, None] * v
        z = P[:, 2:3] + .0016 * np.sin(v * math.pi) - .004 * v ** 2
        return np.stack([np.sin(t)[:, None] * R, e[:, 1:2] - np.cos(t)[:, None] * R, z], -1)
    ka = np.linspace(la[0] + .004, la[-1] - .004, 260)
    G = labio(ka, 9)
    A.rejilla(G, 'malla3d', ua=ka, ub=np.linspace(0, .02, 9))
    ka = np.linspace(la[0] + .004, la[-1] - .004, 29)
    B.rejilla(labio(ka, 3)[:, [0, 2]], ka, np.array([0, .02]), dens=.6)
    return c, A, B


# ------------------------------------------------------------------ funda de pistola de pernera (pierna derecha)
def pistola_en_funda():
    """Pistola propia genérica enfundada, marco local: x = delante, y = arriba, z = fuera; boca del cañón hacia abajo."""
    A, B = Alta(), Baja()
    g = .0135
    corr = redondea([(-.0125, -.150), (.0155, -.150), (.0155, .034), (.0115, .038), (-.0125, .036)], .002)
    A.bm(bm_extruye(corr, .026, .0028, 3), 'pistola', tras(0, 0, -g))
    for k in range(7):                                                            # estrías de la corredera
        A.bm(bm_caja(.017, .0012, .0268, .0004, 1), 'pistola', tras(.0015, .010 + k * .0032, 0))
    A.bm(bm_caja(.0045, .006, .008, .0010, 2), 'pistola', tras(.0170, .030, 0))
    arm = redondea([(-.026, -.060), (-.0125, -.060), (-.0125, .026), (-.022, .032), (-.034, .010), (-.030, -.020)], .003)
    A.bm(bm_extruye(arm, .023, .0020, 3), 'pistola', tras(0, 0, -.0115))
    emp = redondea([(-.020, -.020), (-.020, .030), (-.034, .036), (-.062, .038), (-.118, .054), (-.124, .012), (-.075, -.006), (-.045, -.016)], [.004, .006, .010, .02, .005, .005, .02, .012])
    A.bm(bm_extruye(emp, .030, .0065, 5), 'pistola', tras(0, 0, -.015))
    for s in (-1, 1):                                                              # cachas punteadas
        for i in range(9):
            for j in range(6):
                A.bm(bm_caja(.0034, .0034, .0012, .0006, 1), 'pistola', tras(-.044 - i * .0070, .002 + j * .0052 + i * .0014, s * .0151) @ rot('Z', 45))
    base = redondea([(-.118, .056), (-.127, .055), (-.1325, .009), (-.123, .0095)][::-1], .0015)
    A.bm(bm_extruye(base, .031, .0018, 2), 'cargador', tras(0, 0, -.0155))
    B.bm(bm_extruye(redondea([(-.0128, -.010), (.0158, -.010), (.0158, .036), (-.0128, .037)], .002, n=1), .0268, .0022, 1), tras(0, 0, -.0134), quita=lambda f: f.normal.y < -.9)
    B.bm(bm_extruye(redondea([(-.013, -.022), (-.013, .034), (-.034, .038), (-.062, .039), (-.128, .056), (-.133, .009), (-.075, -.007), (-.040, -.022)], [0, .003, .004, 0, .004, .004, 0, .004], n=1), .031, .0065, 1), tras(0, 0, -.0155))
    return A, B


def funda_pistola():
    """Funda rígida termoformada sobre plataforma de pierna. Origen: centro de la plataforma, apoyo en z = 0."""
    A, B = Alta(), Baja()
    # plataforma: placa curvada con ranuras y remaches
    pol = redondea([(-.050, -.085), (.044, -.085), (.052, -.050), (.050, .060), (.030, .088), (-.036, .088), (-.056, .060), (-.058, -.050)], .012)
    sl = [redondea([(x - .0035, y - .017), (x + .0035, y - .017), (x + .0035, y + .017), (x - .0035, y + .017)][::-1], .003) for x in (-.047, .040) for y in (.040, -.052)]
    A.bm(bm_extruye(pol, .0060, .0014, 3, agujeros=sl), 'kydex', tras(0, 0, .002))
    B.bm(bm_extruye(redondea([(-.050, -.085), (.044, -.085), (.052, -.050), (.050, .060), (.030, .088), (-.036, .088), (-.056, .060), (-.058, -.050)], .010, n=1), .0062, .0012, 1, bisel_abajo=False), tras(0, 0, .002), quita=lambda f: f.normal.z < -.9)
    # acolchado detrás
    pol2 = pol * 1.04
    A.bm(bm_extruye(pol2, .006, .0025, 3), 'espuma', tras(0, 0, -.004))
    # concha: contorno de la pistola con holgura, abombada; giro 6° hacia atrás
    M = tras(.004, .030, .0245) @ rot('Z', -7)
    con = redondea([(-.0185, -.172), (.0195, -.172), (.0215, -.150), (.0215, .012), (.0190, .020), (-.0150, .010), (-.0400, .004), (-.0420, -.040), (-.0330, -.062), (-.0205, -.075), (-.0200, -.150)],
                   [.006, .006, .004, .004, .004, .006, .008, .012, .010, .010, .004], n=5)
    A.bm(bm_extruye(con, .034, .0075, 6), 'kydex', M @ tras(0, 0, -.017))
    B.bm(bm_extruye(redondea([(-.0185, -.172), (.0195, -.172), (.0215, -.150), (.0215, .020), (-.0150, .011), (-.0400, .005), (-.0420, -.040), (-.0205, -.075), (-.0200, -.150)],
                             [.005, .005, 0, .003, 0, .005, .008, .006, 0], n=1), .0345, .0075, 2), M @ tras(0, 0, -.01725), quita=lambda f: f.normal.z < -.95)
    # canal del cañón (nervio) y ranura del guardamonte en relieve
    A.bm(bm_extruye(redondea([(-.0095, -.160), (.0110, -.160), (.0125, -.020), (-.0110, -.020)], .005), .0362, .0030, 4), 'kydex', M @ tras(0, 0, -.017))
    A.bm(bm_extruye(redondea([(-.034, -.040), (-.016, -.052), (-.014, -.014), (-.032, -.008)], .006), .0352, .0020, 3), 'kydex', M @ tras(0, 0, -.017))
    for x, y in ((.0165, -.100), (.0165, -.050), (-.0165, -.130), (.0165, -.150), (-.0300, -.0150)):
        A.une(tornillo(.0036), M @ tras(x, y, .0168))
    # labio reforzado en la boca y capucha de retención
    A.bm(bm_extruye(redondea([(-.0215, .004), (.0225, .008), (.0225, .016), (-.0215, .012)], .003), .0365, .0030, 3), 'kydex', M @ tras(0, 0, -.01825))
    A.bm(bm_extruye(redondea([(-.0180, .0385), (.0190, .0405), (.0225, .010), (.0175, .010), (.0140, .0355), (-.0180, .0335)], .0020), .0290, .0016, 2), 'kydex', M @ tras(0, 0, -.0145))
    B.bm(bm_extruye(redondea([(-.0180, .0385), (.0190, .0405), (.0225, .010), (.0175, .010), (.0140, .0355), (-.0180, .0335)], 0, n=1), .0292, .0010, 1), M @ tras(0, 0, -.0146), dens=.8)
    pa, pb = pistola_en_funda()
    A.une(pa, M)
    B.une(pb, M)
    return A, B


def pernera(cu, cint, lado='r', s=.184, grados=96):
    """Coloca la funda en la cara exterior del muslo: devuelve matriz, cinta de muslo y tirante al cinturón (alta, baja)."""
    hip, rod = cu.J['thigh_' + lado][0], cu.J['calf_' + lado][0]
    sg = -1 if lado == 'r' else 1
    V = cu.vp[(cu.vp[:, 0] * sg > .005)]
    F = Funda(V, hip, rod, s0=.02, s1=.40, rmax=.16)
    g = lambda gr: -sg * math.radians(gr)                       # hacia fuera
    P = F.punto(np.float64(g(grados)), np.float64(s))
    up = -F.ax
    n = unit(np.cos(g(grados)) * F.f + np.sin(g(grados)) * F.l)
    # la plataforma apoya en tres puntos: se separa lo que haga falta para no hundirse
    M = mat4(P + n * .0065, np.cross(up, n), up, n)
    q = F.punto(np.radians(np.linspace(-180, 180, 73))[:, None], np.linspace(s - .09, s + .09, 13)[None]).reshape(-1, 3)
    loc = (q - M[:3, 3]) @ M[:3, :3]
    m = (np.abs(loc[:, 0]) < .055) & (np.abs(loc[:, 1]) < .085)
    M[:3, 3] += n * max(0.0, loc[m, 2].max() + .0045)
    A, B = Alta(), Baja()
    ds_ = -.052                                                # una sola cinta, por debajo de la ingle (más arriba cruzaba la entrepierna)
    for ds in (ds_,):
        th = np.linspace(-math.pi, math.pi, 200, endpoint=False)
        C = F.punto(th, np.full(200, s - ds), .0030)
        # la cinta pasa por las ranuras de la plataforma: tira hacia ella
        d = (C - M[:3, 3]) @ M[:3, :3]
        cerca = sstep(.075, .035, np.abs(d[:, 0])) * (d[:, 2] > -.06)
        C = C + n * (np.maximum(0, .0070 - d[:, 2]) * cerca)[:, None]
        C = np.vstack([C, C[:1]])
        ctr = F.p0 + F.ax * (s - ds)
        N = C - ctr
        cinta(A, C, N, .034, .0022, 'elastico', cerrado=True, borde=.004)
        k = np.linspace(0, 200, 19).astype(int)
        B.cinta(C[k], N[k], .0345, .0026, cerrado=True)
    # hebilla de la cinta, delante
    i = int((math.radians(-sg * 20) + math.pi) / (2 * math.pi) * 200) % 200
    C = F.punto(np.linspace(-math.pi, math.pi, 200, endpoint=False), np.full(200, s - ds_), .0052)
    T = unit(C[(i + 1) % 200] - C[i - 1])
    Nn = unit(C[i] - (F.p0 + F.ax * (s - ds_)))
    H = hebilla_rapida(.032)
    Mh = mat4(C[i], np.cross(T, Nn), T, Nn)
    A.une(H, Mh)
    B.bm(bm_caja(.041, .042, .0080, .002, 1), Mh @ tras(0, .0045, .0036))
    # tirante vertical hasta el cinturón
    Mc = cint.sitio(-88 if sg < 0 else 88, -.012, .0125)
    p0 = (M @ np.array([-.004, .082, .0095, 1]))[:3]
    p1 = Mc[:3, 3]
    nb = Mc[:3, 2]
    pts = [(M @ np.array([-.004, .050, .0090, 1]))[:3], p0, p0 * .62 + p1 * .38 + n * .010, p0 * .25 + p1 * .75 + nb * .006, p1, p1 + np.array([0, 0, .020]) + nb * .001]
    C = camino(np.array(pts), .003, suav=4)
    w = np.linspace(0, 1, len(C))[:, None]
    N = unit(n * (1 - w) + nb * w)
    cinta(A, C, N, .038, .0024, 'cincha', borde=.005)
    k = np.linspace(0, len(C) - 1, 8).astype(int)
    B.cinta(C[k], N[k], .0385, .0028, dorso=True)
    j = int(len(C) * .42)
    T = unit(C[j + 1] - C[j - 1])
    H = hebilla_rapida(.0375)
    Mh = mat4(C[j] + N[j] * .002, np.cross(T, N[j]), T, N[j])
    A.une(H, Mh)
    B.bm(bm_caja(.047, .044, .0088, .0022, 1), Mh @ tras(0, .0045, .0042))
    ajusta(A, B, eje_recto(F.p0, F.ax), V, margen=.0008, radio=.014, pasadas=3)
    return M, A, B, F


def cine(F, Fl, puntos, s0=None, ancho=.62, holgura=.0016, tope=.010):
    """v → v ceñido a otro miembro: F = funda con la que se hizo la pieza, Fl = la del lado de verdad (reflejada a este) y sus puntos.
    Con s0, lo de delante (cazoleta) se traslada rígido: nada de deformar una pieza dura."""
    if s0 is not None:
        t, s = np.meshgrid(np.linspace(-ancho, ancho, 21), np.linspace(s0 - .06, s0 + .06, 13), indexing='ij')
        base = float(np.max(Fl.r(t, s) * np.cos(t)) - np.max(F.r(t, s) * np.cos(t)))

    def cil(v):
        d = np.asarray(v, float) - F.p0
        X, Y = d @ F.f, d @ F.l
        return np.arctan2(Y, X), d @ F.ax, np.hypot(X, Y)
    # lo que sale de verdad la tela (la funda va suavizada y se queda 1-3 mm corta en las arrugas)
    nt, ds = 60, .006
    th, s, r = cil(puntos)
    env = np.zeros((nt, 90))
    m = (s > 0) & (s < 90 * ds) & (r < Fl.rmax)
    np.maximum.at(env, (((th[m] + math.pi) / (2 * math.pi) * nt).astype(int) % nt, (s[m] / ds).astype(int)), r[m])

    def fn(v):
        v = np.asarray(v, float)
        th, s, r0 = cil(v)
        dr = Fl.r(th, s) - F.r(th, s)
        k = np.ones(len(v)) if s0 is None else sstep(.42, -.10, np.cos(th))
        i, j = ((th + math.pi) / (2 * math.pi) * nt).astype(int), np.clip((s / ds).astype(int), 1, 88)
        e = np.max([env[(i + a) % nt, j + b] for a in (-1, 0, 1) for b in (-1, 0, 1)], axis=0)
        p = np.clip(e + holgura - (r0 + dr), 0, tope)
        d2 = np.linalg.norm(v[:, None] - v[None], axis=2)              # el empuje se reparte: sin picos
        p = (p[None] * sstep(.020, .006, d2)).max(1)
        dr = dr + p
        w = (np.cos(th) * dr)[:, None] * F.f + (np.sin(th) * dr)[:, None] * F.l
        if s0 is None:
            return v + w
        return v + w * k[:, None] + base * F.f * (1 - k)[:, None]
    return fn


# ------------------------------------------------------------------ rodilleras
def rodillera(cu, lado='l'):
    sg = 1 if lado == 'l' else -1
    hip, rod, tob = cu.J['thigh_' + lado][0], cu.J['calf_' + lado][0], cu.J['calf_' + lado][1]
    lados = [cu.vp[cu.vp[:, 0] * sg > .005], cu.vp[cu.vp[:, 0] * sg < -.005] * [-1, 1, 1]]      # las dos perneras, a este lado
    V = np.concatenate(lados)
    p0, p1 = rod + (hip - rod) * .26, rod + (tob - rod) * .26
    F = Funda(V, p0, p1, s0=-.02, s1=np.linalg.norm(p1 - p0) + .02, rmax=.15, suav=5)
    s0 = float((rod - p0) @ F.ax) + .004
    ce = [cine(F, Funda(q, p0, p1, s0=-.02, s1=np.linalg.norm(p1 - p0) + .02, rmax=.15, suav=5), q, s0) for q in lados]
    # superficie: a = arco (m) a la altura de la rodilla, b = hacia arriba
    r0 = float(F.r(np.float64(0), np.float64(s0)))
    # la cazoleta es un casquete propio, tangente a la pierna: radio suave, no copia la tela
    def fn(a, b):
        th = -a / r0                                       # +a = derecha del que mira (x hacia fuera de la vista)
        s = s0 - b
        rr = F.r(th * .75, s)
        esf = r0 * (1.0 + .10 * np.cos(np.clip(b / .16, -1, 1) * math.pi))
        r = np.maximum(rr, esf * .985)
        return F.p0 + s[..., None] * F.ax + (np.cos(th) * r)[..., None] * F.f + (np.sin(th) * r)[..., None] * F.l
    S = Sup(fn, eps=.002)
    P, N = S.ev(np.float64(0), np.float64(0))
    ori = 1 if N @ F.f > 0 else -1
    if ori < 0:
        S = Sup(lambda a, b: fn(-a, b), eps=.002)
    A, B = Alta(), Baja()
    # base acolchada
    W0, H0 = .064, .090
    med = lambda t, W, p=2.6: W * (1 - np.abs(t) ** p) ** (1 / p)
    t = np.sin(np.linspace(-math.pi / 2, math.pi / 2, 90))
    s = np.sin(np.linspace(-math.pi / 2, math.pi / 2, 80))
    SS, TT = np.meshgrid(s, t, indexing='ij')

    def capa_oval(W, H, h, mat, base=0.0, centro=0.0, p=2.6):
        a, b = SS * med(TT, W, p), TT * H + centro
        d = np.minimum(med(TT, W, p) - np.abs(a), (1 - np.abs(TT)) * H)
        P, N = S.ev(a, b)
        A.rejilla(P + N * (base + h(a, b, d))[..., None], mat, ua=s * W, ub=t * H + centro)
    capa_oval(W0, H0, lambda a, b, d: .010 * perfil_borde(d, .012, 2) + .0006 * fbm(a * 50, b * 50, seed=3) - .0009 * np.exp(-((d - .010) / .0014) ** 2), 'cordura')
    sig = lambda x, c, w: np.exp(-((x - c) / w) ** 2)
    # cazoleta: tres placas solapadas con nervios
    def hc(a, b, d):
        h = .0115 * perfil_borde(d, .007, 2.2)
        y = b - .006
        # tres placas: la de arriba y la de abajo se meten 2,6 mm bajo la central, con surco marcado en el solape
        cen = sstep(.0245, .0225, y) * sstep(-.0205, -.0185, y)
        h = h + .0030 * cen * sstep(0, .006, d)
        h = h - .0016 * (sig(y, .0252, .0012) + sig(y, -.0213, .0012)) * sstep(.003, .008, d)
        rej = sstep(.030, .028, np.abs(a)) * sstep(.0155, .0140, np.abs(y - .002))                 # tacos antideslizantes
        h = h + .0017 * rej * sstep(.0036, .0026, np.abs(((a + y * .6) / .0125 + .5) % 1 - .5) * .0125) * cen
        h = h + .0011 * sstep(.0030, .0020, np.abs(a)) * sstep(.030, .034, np.abs(y - .002)) * sstep(.004, .010, d)
        h = h - .0022 * sstep(.0060, .0048, np.hypot(np.abs(a) - .036, np.abs(y - .002) - .045))
        return h
    capa_oval(.053, .073, hc, 'polimero', base=.0065, centro=.003, p=3.0)
    for x, y in ((-.036, .047), (.036, .047), (-.034, -.043), (.034, -.043)):
        A.une(remache(.0042, 'metal'), en_sup(S, x, y, .0165))
    # tiras: dos por detrás de la pierna
    for ds in (-.052, .056):
        th = np.linspace(-math.pi, math.pi, 200, endpoint=False)
        C = F.punto(th, np.full(200, s0 + ds), .0032)
        N = C - (F.p0 + F.ax * (s0 + ds))
        # delante pasa por debajo de la base
        C = np.vstack([C, C[:1]])
        N = np.vstack([N, N[:1]])
        cinta(A, C, N, .034, .0022, 'elastico', cerrado=True, borde=.004)
        k = np.linspace(0, 200, 25).astype(int)
        B.cinta(C[k], N[k], .0345, .0026, cerrado=True, dorso=True)
    # baja
    t2 = np.array([-1, -.97, -.89, -.76, -.56, -.2, .2, .56, .76, .89, .97, 1.0])
    s2 = np.array([-1, -.90, -.66, -.3, .3, .66, .90, 1.0])
    AA, BB = np.meshgrid(s2, t2, indexing='ij')
    a, b = AA * med(BB * .985, W0 + .001), BB * (H0 + .001)
    P, N = S.ev(a, b)
    h = np.where((np.abs(AA) == 1) | (np.abs(BB) == 1), -.001, .0105)
    B.rejilla(P + N * h[..., None], s2 * W0, t2 * H0)
    t2 = np.array([-1, -.965, -.87, -.68, -.40, -.27, 0, .25, .40, .66, .87, .965, 1.0])
    s2 = np.array([-1, -.90, -.62, -.25, .25, .62, .90, 1.0])
    AA, BB = np.meshgrid(s2, t2, indexing='ij')
    a, b = AA * med(BB * .985, .0535, 3.0), BB * .0735 + .003
    d = np.minimum(med(BB * .985, .0535, 3.0) - np.abs(a), (1 - np.abs(BB)) * .073)
    P, N = S.ev(a, b)
    h = .0065 + hc(a, b, np.maximum(d, 0)) + .0006
    h = np.where((np.abs(AA) == 1) | (np.abs(BB) == 1), .0062, h)
    B.rejilla(P + N * h[..., None], s2 * .054, t2 * .073)
    ajusta(A, B, eje_recto(F.p0, F.ax), V, margen=.0008, radio=.016, pasadas=3)
    # almohadilla de dentro: 22 mm de espuma que llenan el hueco con el pantalón al doblar la pierna
    a, b = SS * med(TT, W0 - .003, 2.6), TT * (H0 - .003)
    d = np.minimum(med(TT, W0 - .003, 2.6) - np.abs(a), (1 - np.abs(TT)) * H0)
    P, N = S.ev(a, b)
    A.rejilla(P + N * (.003 - .025 * perfil_borde(d, .026, 2))[..., None], 'malla3d', ua=SS[:, 0] * W0, ub=TT[0] * H0, gira=True)
    s2, t2 = np.array([-1, -.72, 0, .72, 1]), np.array([-1, -.80, -.4, .4, .80, 1])
    AA, BB = np.meshgrid(s2, t2, indexing='ij')
    a, b = AA * med(BB * .985, W0 - .003), BB * (H0 - .003)
    P, N = S.ev(a, b)
    B.rejilla(P + N * np.where((np.abs(AA) == 1) | (np.abs(BB) == 1), .003, -.021)[..., None], s2 * W0, t2 * H0, gira=True, dens=.5)
    return A, B, ce


# ------------------------------------------------------------------ brazalete de tela
def brazalete(cu, lado='l', s=.142, alto=.060, cae=.022):
    """Banda de tela del color del bando, ceñida a la manga con velcro solapado; arrugas y costuras de verdad."""
    ho, co = cu.J['upperarm_' + lado]
    sg = 1 if lado == 'l' else -1
    lados = [cu.vm[cu.vm[:, 0] * sg > 0], cu.vm[cu.vm[:, 0] * sg < 0] * [-1, 1, 1]]              # y la otra manga, reflejada
    V = np.concatenate(lados)
    fuera = np.array([sg, 0, .8])
    F = Funda(V, ho, co, frente=fuera, s0=.03, s1=.24, rmax=.12, suav=6)
    cenir = [cine(F, Funda(q_, ho, co, frente=fuera, s0=.03, s1=.24, rmax=.12, suav=6), q_) for q_ in lados]
    n = 360
    th = np.linspace(-math.pi, math.pi, n + 1)
    b = np.linspace(-alto / 2, alto / 2, 70)
    TH, BB = np.meshgrid(th, b, indexing='ij')
    # radio: el máximo de su tramo con un poco de cono (no se hunde en la manga)
    SS = s + cae * (.5 - .5 * np.cos(TH)) - BB                                   # por la axila baja: arriba la manga se abre y la banda acabaría en pico
    R = F.r(TH, SS)
    R = .30 * R.max(axis=1, keepdims=True) + .70 * R
    R = np.maximum(R, F.r(TH, SS) + .0008)
    per = 2 * math.pi * R.mean()
    ce = lambda x: np.abs(BB / (alto / 2)) ** x
    arr = .0021 * fbm(TH * 2.2, BB * 34 + 2 * fbm(TH * 1.3, seed=5), 1, seed=61, oct=3) + .0011 * fbm(TH * 6, BB * 90, 1, seed=62)
    arr = arr * (1 - .6 * ce(6))
    d = alto / 2 - np.abs(BB)
    dob = .0009 * sstep(.0125, .0105, d) - .0007 * np.exp(-((d - .0108) / .0012) ** 2)         # dobladillo
    sol = .0016 * sstep(.02, .0, np.abs(TH - 2.2) - .34)                                             # solape del velcro
    h = .0024 + arr + dob + sol
    ctr = F.p0 + SS[..., None] * F.ax
    dr = np.cos(TH)[..., None] * F.f + np.sin(TH)[..., None] * F.l
    P = ctr + dr * (R + h)[..., None]
    su = th * R.mean()
    S = SupRej(P, su=su, sv=b)
    Pp, Nn = S.ev(np.float64(0), np.float64(0))
    ori = 1 if Nn @ dr[n // 2, 35] > 0 else -1
    A, B = Alta(), Baja()
    A.rejilla(P, 'acento', ua=su, ub=b, gira=ori < 0)
    A.rejilla(ctr + dr * (R + h - .0016)[..., None], 'acento', ua=su, ub=b, gira=ori > 0)
    # bordes cerrados
    for j in (0, -1):
        G = np.stack([P[:, j], (ctr + dr * (R + h - .0016)[..., None])[:, j]], 1)
        A.rejilla(G, 'acento', ua=su, gira=(j == 0) != (ori < 0))
    Sx = S if ori > 0 else Sup(lambda a, bb: S.fn(-a, bb), eps=.0012)
    for y in (-alto / 2 + .0095, alto / 2 - .0095):
        costura(A, Sx, [(su[2], y), (su[-3], y)], mat='hilo_claro')
    r0 = R.mean()
    x0 = (2.2 + .34) * r0 * (1 if ori > 0 else -1)
    for dx in (0, -.004):
        costura(A, Sx, [(x0 + dx * (1 if ori > 0 else -1), -alto / 2 + .004), (x0 + dx * (1 if ori > 0 else -1), alto / 2 - .004)], mat='hilo_claro')
    lazos(A, Sx, *sorted([(2.2 - .30) * r0 * (1 if ori > 0 else -1), (2.2 + .02) * r0 * (1 if ori > 0 else -1)]), -.016, .016)
    k = np.linspace(0, n, 37).astype(int)
    jb = [0, 6, 22, 47, 63, 69]
    G = P[np.ix_(k[:-1], jb)]
    dd = dr[np.ix_(k[:-1], jb)]
    G = G + dd * .0006
    G[:, 0] -= dd[:, 0] * .0022
    G[:, -1] -= dd[:, -1] * .0022
    B.rejilla(G, su[k], b[jb], cu=True, gira=ori < 0)
    ajusta(A, B, eje_recto(F.p0, F.ax), V, margen=.0010, radio=.012, pasadas=3)
    return A, B, cenir
