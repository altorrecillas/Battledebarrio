# Battle de Barrio - equipo táctico: bolsas y piezas de tela rellena (portacargadores, utilidad, botiquín, radio…).
# Cada función devuelve (Alta, Baja) en su marco local: x = ancho (centrado), y = arriba (0 = fondo), z = hacia fuera
# (0 = espalda, contra el chaleco o el cinturón).
import bmesh
import math
import numpy as np
from hs_equipo_lib import *


def _cuerpo(A, C, mat='cordura', tapa=True, semilla=0, arruga=0.0006, tira_filas=()):
    """Pasa la caja simulada a la malla alta con un relieve fino de arruga de cordura."""
    F = C.frente()
    a = F.su
    # rejilla más fina que la simulación: el relieve fino se suma encima
    aa = np.linspace(a[0], a[-1], len(a) * 2 - 1)
    bb = np.linspace(0, C.h, len(C.y) * 2 - 1)
    borde = lambda d: sstep(0, .005, d)
    capa(A, F, aa, bb, lambda x, y: borde(np.minimum(y, C.h - y)) * arruga * (fbm(x * 70, y * 55, 1.7, seed=semilla) + 0.5 * fbm(x * 190, y * 170, 4, seed=semilla + 3)), mat)
    for nom in (('abajo', 'arriba') if tapa else ('abajo',)):
        T = C.tapa(nom)
        capa(A, T, np.linspace(T.su[0], T.su[-1], len(T.su) * 2 - 1), np.linspace(T.sv[0], T.sv[-1], len(T.sv) * 2 - 1),
             lambda x, y: borde(np.minimum(C.w / 2 - np.abs(x), T.sv[-1] - y)) * arruga * fbm(x * 70, y * 70, 7.7, seed=semilla + 5), mat)
    return F


def _ribete_boca(A, C, y=None, mat='cincha', w=0.008):
    """Ribete en la boca (borde de arriba) del recorrido lateral-frente-lateral."""
    F = C.frente()
    y = C.h if y is None else y
    a = np.linspace(F.su[0], F.su[-1], 160)
    P, N = F.ev(a, np.full(160, y - 0.0004))
    up = unit(F.p(a, np.full(160, y)) - F.p(a, np.full(160, y - 0.004)))
    ribete(A, P, up, w=w, cerrado=False, mat=mat)


def _baja_caja(C, a_lin, b_lin, h=0.0008, tapa=True, fondo=True, dens=1.0):
    B = Baja()
    F = C.frente()
    B.sup(F, a_lin, b_lin, h=h, dens=dens)
    for nom, si in (('arriba', tapa), ('abajo', fondo)):
        if si:
            T = C.tapa(nom)
            n = 5
            B.tapa_caja(T, np.linspace(T.su[0], T.su[-1], n), np.linspace(T.sv[0], T.sv[-1], 3), .0008 if callable(h) else h, dens=dens * (1.0 if nom == 'arriba' else 0.5))
    return B


def espalda(A, B, C, mat='cordura', M=None):
    """Cierra la bolsa por detrás: sobre un chaleco curvo se ve su dorso al mirarla de perfil (abierta, dejaba ver el cielo a través)."""
    E = plano([0, 0, .0004], [-1, 0, 0], [0, 1, 0])
    a, h, b = Alta(), C.h, Baja()
    capa(a, E, np.linspace(-C.w / 2 - .0006, C.w / 2 + .0006, 30), np.linspace(0, h, 30), 0.0, mat)
    b.sup(E, np.array([-C.w / 2 - .0009, 0, C.w / 2 + .0009]), np.array([0, h]), h=.0004, dens=.22)
    A.une(a, *(() if M is None else (M,)))
    B.une(b, *(() if M is None else (M,)))


def lin_caja(C, extra=0):
    """Líneas de la malla baja a lo largo del recorrido (cantos redondos con 2 cortes) y en altura."""
    w, d, rc, L = C.w, C.d, C.rc, C.L
    q = w / 2 - rc                      # fin de la parte recta del frente (a)
    e = L / 2
    arc = math.pi / 2 * rc
    a = [0, q * .5, q, q + arc * .5, q + arc, e - (e - q - arc) * .45, e]
    a = np.array(sorted({-x for x in a} | set(a)))
    h = C.h
    b = np.array([0, .004, h * .2, h * .5, h * .8, h - .004, h])
    return a, b


# ------------------------------------------------------------------ cargador de fusil (polímero, propio)
def cargador(visto=0.066, ancho=0.0625, grueso=0.0235, curva=True):
    """Parte de cargador que asoma (boca abajo dentro de la bolsa): culote arriba con talón y nervios en las caras."""
    A = Alta()
    w, t = ancho, grueso
    y0 = -0.03
    # cuerpo: sección de rectángulo redondeado con canal central y nervios horizontales
    sec = redondea([(-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2)], [.004, .008, .008, .004], n=6)
    per = np.vstack([sec, sec[:1]])
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(per, axis=0), axis=1))])
    s = np.linspace(0, L[-1], 181)[:-1]
    X, Z = np.interp(s, L, per[:, 0]), np.interp(s, L, per[:, 1])
    y = np.linspace(y0, visto - .0085, 90)
    P = np.zeros((len(s), len(y), 3))
    nx = np.stack([np.roll(Z, -1) - np.roll(Z, 1), -(np.roll(X, -1) - np.roll(X, 1))], 1)
    nx = unit(nx)
    cara = sstep(w * .40, w * .34, np.abs(X)) * (np.abs(Z) > t * .3)            # solo en las caras anchas
    for j, yy in enumerate(y):
        # nervios diagonales suaves + ventana hundida central
        r = 0.0010 * np.where(np.abs(((yy + 0.35 * np.abs(X)) / .0105) % 1 - .5) < .26, 1.0, 0.0)
        ven = -0.0008 * (np.abs(X) < w * .10)
        dd = cara * (r + ven)
        P[:, j, 0] = X + nx[:, 0] * dd
        P[:, j, 1] = yy
        P[:, j, 2] = Z + nx[:, 1] * dd
    P = suaviza(P, 1, cu=True)
    A.rejilla(P, 'cargador', cu=True, gira=True)
    # culote
    base = redondea([(-w / 2 - .0022, -t / 2 - .0012), (w / 2 + .0045, -t / 2 - .0012), (w / 2 + .0045, t / 2 + .0012), (-w / 2 - .0022, t / 2 + .0012)], [.004, .007, .007, .004], n=5)
    bm = bm_extruye(base, .0095, .0016, 3)
    M = mat4([0, visto - .0095, 0], [1, 0, 0], [0, 0, -1], [0, 1, 0])
    A.bm(bm, 'cargador', M)
    for k in (-1, 0, 1):
        A.bm(bm_caja(.0022, t * .72, .0012, .0005, 1), 'cargador', M @ tras(k * .011, 0, .0095))
    # tirador de lazo elástico en el culote (el que se agarra)
    B = Baja()
    y2 = [y0 + .02, visto - .0095]
    sec2 = redondea([(-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2)], [.003, .005, .005, .003], n=1)
    m = len(sec2)
    per2 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([sec2, sec2[:1]]), axis=0), axis=1))])
    G = np.zeros((m, 2, 3))
    G[..., 0], G[..., 2] = sec2[:, 0:1], sec2[:, 1:2]
    G[..., 1] = np.array(y2)[None]
    G[..., 0] *= 1.02
    G[..., 2] *= 1.04
    B.rejilla(G, per2, np.array(y2), cu=True, gira=True)
    base2 = redondea([(-w / 2 - .0022, -t / 2 - .0012), (w / 2 + .0045, -t / 2 - .0012), (w / 2 + .0045, t / 2 + .0012), (-w / 2 - .0022, t / 2 + .0012)], [.003, .005, .005, .003], n=1)
    B.bm(bm_extruye(base2, .0098, .0012, 1, bisel_abajo=False), M)
    return A, B


# ------------------------------------------------------------------ portacargador abierto (Lobos)
def portacargador_abierto(semilla=1, con_cargador=True, w=0.078, h=0.112, d=0.031):
    A = Alta()
    C = CajaTela(w, h, d, paso=.0028, rc=.009)
    C.infla(presion=5, encoge=.09, frames=24, flex=1.0, semilla=semilla, arrugas=.0004)
    F = _cuerpo(A, C, semilla=semilla)
    _ribete_boca(A, C)
    q = w / 2
    for y in (.026, .064):
        molle(A, F, -q - .012, q + .012, y, paso=.034)
    # banda elástica en la boca, con dos remates
    capa(A, F, lineas(-q - d * .9, q + d * .9, .002, .001), h - .0125 + .0085 * np.linspace(-1, 1, 9),
         lambda a, b: .0011 + .00025 * np.sin(a * 2 * math.pi / .0022) * (np.abs(b - h + .0125) < .0075), 'elastico', r=.0006, base=.0004)
    presilla(A, F, [-q + .006, q - .006], [h - .0125] * 2, .016, base=.0016)
    # costura vertical en los cantos
    for s in (-1, 1):
        costura(A, F, [(s * (q + d * .55), .006), (s * (q + d * .55), h - .02)])
    # goma de retención por encima del cargador, con tirador
    if con_cargador:
        ca, cb = cargador()
        Mc = tras(0, h - .004, d * .5 + .0015)
        A.une(ca, Mc)
        top = h + .066 + .0012
        zc = d * .5 + .0015
        fz = F.p(np.float64(0), np.float64(h - .012))[2]
        pts = [(0, h - .03, .0015), (0, h + .03, zc - .017), (0, top - .003, zc - .0145), (0, top + .0012, zc - .006), (0, top + .0014, zc + .006),
               (0, top - .003, zc + .0148), (0, h + .032, zc + .0168), (0, h + .004, fz + .002), (0, h - .018, fz + .0022), (0, h - .034, fz + .0018)]
        c = camino(np.array(pts), .0015, suav=2)
        T = unit(np.gradient(c, axis=0))
        N = np.cross(np.tile([1.0, 0, 0], (len(c), 1)), T)
        N = N if N[len(c) // 2][1] > 0 else -N
        cinta(A, c, N, .0125, .0016, 'elastico', borde=.002)
        # tirador de lazo rígido en lo alto
        c2 = camino(np.array([(0, top + .002, zc + .004), (0, top + .016, zc + .010), (0, top + .022, zc + .0135), (0, top + .016, zc + .0155), (0, top + .0045, zc + .0085)]), .001, suav=1)
        N2 = np.cross(np.tile([1.0, 0, 0], (len(c2), 1)), unit(np.gradient(c2, axis=0)))
        cinta(A, c2, -N2, .0115, .0013, 'tirador')
    a, b = lin_caja(C)
    B = _baja_caja(C, a, np.array([0, .004, h * .3, h * .7, h]), h=.0016, tapa=not con_cargador)
    if con_cargador:
        B.une(cb, Mc)
        k = np.unique(np.linspace(0, len(c) - 1, 11).astype(int))[1:-1]
        B.cinta(c[k], N[k], .0127, .0018)
        k = np.unique(np.linspace(0, len(c2) - 1, 5).astype(int))
        B.cinta(c2[k], -N2[k], .0117, .0014, dorso=True)
    espalda(A, B, C)
    return A, B, C


# ------------------------------------------------------------------ ayudas comunes
def h_filas(filas, w=.0252, alto=.0024, base=.0008, a_max=None):
    """Altura de la malla baja con los escalones de las cinchas MOLLE (silueta y sombra de verdad)."""
    def h(a, b):
        H = np.full(np.shape(a), base)
        for y in filas:
            m = np.abs(b - y) < w / 2 + 1e-6
            if a_max is not None:
                m = m & (np.abs(a) <= a_max + 1e-6)
            H = np.where(m, alto, H)
        return H
    return h


def lin_filas(bordes, filas, w=.0252):
    b = list(bordes)
    for y in filas:
        b = [x for x in b if not (y - w / 2 - .003 < x < y + w / 2 + .003)] + [y - w / 2 - .0009, y - w / 2, y + w / 2, y + w / 2 + .0009]
    return np.array(sorted(b))


def solapa(A, B, C, cae=0.42, ancho=1.02, alza=.0026, mat='cordura', semilla=0, forma=.3, dens=1.0, ribeteada=True, separa=.0035):
    """Tapa que sale de la espalda, dobla sobre el canto y cae por delante cubriendo `cae` de la altura.
    Devuelve su superficie: a = ancho (centrado), b = 0 en el pico de abajo … L en la espalda."""
    w, h, d = C.w * ancho, C.h, C.d
    F, T = C.frente(), C.tapa('arriba')
    n = 41
    x = np.linspace(-C.w / 2, C.w / 2, n)
    # perfil central de la caja: arriba (de la espalda al frente) y bajando por el frente
    arr = np.stack([T.p(-x, np.full(n, t)) for t in np.linspace(0, T.sv[-1], 12)], 1)          # (n, 12, 3)
    q = C.w / 2 - C.rc
    af = x / (C.w / 2) * (q + .2 * C.rc)
    fre = np.stack([F.p(af, np.full(n, y)) for y in np.linspace(h - .002, h * (1 - cae), 26)], 1)
    G = np.concatenate([arr, fre], 1)
    G[:, :, 0] = (x / (C.w / 2) * w / 2)[:, None]
    # envolvente: la tapa no copia los hoyos de debajo
    for _ in range(3):
        G = suaviza(G, 4)
        G[:, :12, 1] = np.maximum(G[:, :12, 1], arr[:, :, 1] + separa)
        G[:, 12:, 2] = np.maximum(G[:, 12:, 2], fre[:, :, 2] + separa)
    G = suaviza(G, 2)
    G[:, 0] = arr[:, 0] + [0, separa * .6, 0]
    G = G[:, ::-1]                                   # b = 0 abajo, crece hacia la espalda; du × dv = +z
    S = SupRej(G, su=x / (C.w / 2) * w / 2)
    Lb = S.sv[-1]
    rr = min(w, Lb) * forma * .5
    # contorno con las esquinas de abajo redondeadas: se recorta moviendo los bordes laterales
    def med(b):
        t = np.clip(b / rr, 0, 1)
        return w / 2 - rr * .55 * (1 - np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)))
    S2 = Sup(lambda a, b: S.fn(a / (w / 2) * med(b), b), eps=.0012, rango=(-w / 2, w / 2, 0, Lb))
    fr = lambda a, b: .0007 * fbm(a * 60, b * 45, 3, seed=semilla) + .0011 * np.exp(-((np.abs(a) - w / 2 + .008) / .006) ** 2) * np.sin(b * 420 + 2 * fbm(b * 60, seed=semilla + 2))
    capa(A, S2, np.linspace(-w / 2, w / 2, 130), np.linspace(0, Lb, 110), lambda a, b: .0012 + fr(a, b), mat)
    if ribeteada:
        m = 90
        t = np.linspace(0, 1, m)
        izq = [(-w / 2, y) for y in Lb * (1 - t[:-1] * .98)]
        aba = [(-w / 2 + w * u, 0.0002) for u in t]
        der = [(w / 2, y) for y in Lb * (.02 + .98 * t[1:])]
        cam = np.array(izq + aba + der)
        P, D, N = contorno(S2, cam, cerrado=False)
        ribete(A, P + N * .0012, D, w=.0075, cerrado=False)
    costura(A, S2, [(-w / 2 + .013, Lb * .97), (-w / 2 + .013, .013), (w / 2 - .013, .013), (w / 2 - .013, Lb * .97)], alto=.0016)
    a = np.array([-w / 2, -w * .25, 0, w * .25, w / 2])
    b = np.array([0, rr * .35, rr, Lb * .36, Lb * .52, Lb * .62, Lb * .72, Lb * .84, Lb])
    b = np.unique(np.round(b, 5))
    B.sup(S2, a, b, h=.0032, dens=dens, falda=.003)
    return S2


# ------------------------------------------------------------------ portacargador doble con tapa y hebilla (Cuervos)
def portacargador_tapa(semilla=3, w=.080, h=.142, d=.040):
    A = Alta()
    C = CajaTela(w, h, d, paso=.003, rc=.011)
    C.infla(presion=4.5, encoge=.055, frames=24, flex=.8, semilla=semilla, arrugas=.0013, rigidez=.26)
    F = _cuerpo(A, C, semilla=semilla, arruga=.0008)
    q = w / 2
    filas = (.024, .062)
    for y in filas:
        molle(A, F, -q - d * .55, q + d * .55, y, paso=.0385)
    for s in (-1, 1):
        costura(A, F, [(s * (q + d * .72), .006), (s * (q + d * .72), h - .01)])
        costura(A, F, [(s * (q - .002), .004), (s * (q - .002), h - .01)])
    # agujero de desagüe con ojete
    a, b = lin_caja(C)
    B = Baja()
    B.sup(F, a, lin_filas([0, .004, h * .72, h * .9, h], filas), h=h_filas(filas))
    T = C.tapa('abajo')
    B.tapa_caja(T, np.linspace(-w / 2, w / 2, 4), np.linspace(0, T.sv[-1], 3), .0008, dens=.4)
    S = solapa(A, B, C, cae=.40, semilla=semilla)
    # cincha central con hebilla: de la tapa al cuerpo
    Lb = S.sv[-1] if hasattr(S, 'sv') else S.rango[3]
    n = 40
    yt = np.linspace(Lb * .80, .004, n)
    P1, N1 = S.ev(np.zeros(n), yt)
    y0 = h * .60 - .03
    ya = np.linspace(h * .56, .030, 24)
    P2, N2 = F.ev(np.zeros(24), ya)
    c = np.vstack([P1 + N1 * .0042, P2 + N2 * .0052])
    nn = np.vstack([N1, N2])
    c2 = camino(c[::4], .002, suav=6)
    k = np.linspace(0, len(nn) - 1, len(c2))
    N = np.stack([np.interp(k, np.arange(len(nn)), suaviza(nn[:, None], 6)[:, 0, i]) for i in range(3)], 1)
    cinta(A, c2, N, .025, .0016, 'cincha')
    B.cinta(c2[np.linspace(0, len(c2) - 1, 9).astype(int)], N[np.linspace(0, len(c2) - 1, 9).astype(int)], .0255, .0018)
    H = hebilla_rapida(.025)
    P, N_ = S.ev(np.float64(0), np.float64(.004))
    M = mat4(P + N_ * .0052, [1, 0, 0], np.cross(N_, [1, 0, 0]), N_)
    A.une(H, M @ tras(0, -.006, 0))
    B.bm(bm_caja(.034, .042, .0082, .0022, 1), M @ tras(0, -.0015, .0035))
    # cabo suelto de la cincha con goma recogedora
    presilla(A, S, [0], [Lb * .55], .021, vertical=False, base=.0062)
    espalda(A, B, C)
    return A, B, C


# ------------------------------------------------------------------ bolsa de utilidad con cremallera en U
def bolsa_utilidad(semilla=5, w=.148, h=.142, d=.058, filas=(.030, .080)):
    A = Alta()
    C = CajaTela(w, h, d, paso=.0034, rc=.018)
    C.infla(presion=5, encoge=.055, frames=24, flex=.5, semilla=semilla, arrugas=.0026, rigidez=.20)
    F = _cuerpo(A, C, semilla=semilla, arruga=.0011)
    q = w / 2
    for y in filas:
        molle(A, F, -q + .003, q - .003, y)
    # cremallera: lado → arriba → lado, a media profundidad
    zs = q + C.rc * .1 + d * .5
    FL = F.liso(8)
    cremallera(A, FL, .012, h - .004, -zs, vertical=True, tirador=False, base=.0014, w=.020)
    cremallera(A, FL, .012, h - .004, zs, vertical=True, tirador=True, base=.0014, w=.020)
    T = C.tapa('arriba')
    cremallera(A, T.liso(8), -w / 2 + .004, w / 2 - .004, d * .52, tirador=False, base=.0014, w=.020)
    # ribetes en los cantos del frente
    for s in (-1, 1):
        e = s * (q - .001)
        a = np.full(120, e)
        b = np.linspace(.002, h - .002, 120)
        P, N = F.ev(a, b)
        T_, B_ = unit(np.gradient(P, axis=0)), None
        ribete(A, P, N, w=.007, cerrado=False)
    P, N = F.ev(np.linspace(-q, q, 140), np.full(140, h - .0015))
    ribete(A, P, unit(N + [0, 1.0, 0]), w=.007, cerrado=False)
    # asa de cincha arriba
    TP = lambda t: T.p(np.float64(t), np.float64(d * .16))
    c = camino(np.array([TP(-.032) + [0, .001, 0], TP(-.028) + [0, .004, 0], TP(-.012) + [0, .012, 0], TP(.012) + [0, .012, 0], TP(.028) + [0, .004, 0], TP(.032) + [0, .001, 0]]), .0015, suav=3)
    cinta(A, c, np.tile([0, 1.0, 0], (len(c), 1)) + np.stack([c[:, 0] * 14, c[:, 0] * 0, c[:, 0] * 0], 1), .019, .0016, borde=.003)
    a, b = lin_caja(C)
    B = Baja()
    B.sup(F, a, lin_filas([0, .004, h * .4, h - .012, h - .003, h], filas), h=h_filas(filas, a_max=q - .002))
    B.tapa_caja(T, np.linspace(-w / 2, w / 2, 5), np.linspace(0, T.sv[-1], 4), .0012)
    T2 = C.tapa('abajo')
    B.tapa_caja(T2, np.linspace(-w / 2, w / 2, 4), np.linspace(0, T2.sv[-1], 3), .0008, dens=.45)
    k = np.linspace(0, len(c) - 1, 7).astype(int)
    B.cinta(c[k], np.stack([c[k, 0] * 14, np.ones(7), np.zeros(7)], 1), .0194, .0018, dorso=True)
    espalda(A, B, C)
    return A, B, C


# ------------------------------------------------------------------ botiquín de cinturón (con tirador rojizo y cinchas cruzadas)
def botiquin(semilla=8, w=.158, h=.118, d=.066):
    A = Alta()
    C = CajaTela(w, h, d, paso=.0034, rc=.020)
    C.infla(presion=5, encoge=.055, frames=24, flex=.5, semilla=semilla, arrugas=.0026, rigidez=.20)
    F = _cuerpo(A, C, semilla=semilla, arruga=.0010)
    q = w / 2
    # panel de velcro liso para el parche y parche liso cosido (sin insignias)
    P0 = .030
    lazos(A, F, -.042, .042, h * .52 - .026, h * .52 + .026)
    capa(A, F, lineas(-.030, .030, .003, .001), lineas(h * .52 - .017, h * .52 + .017, .003, .001),
         lambda a, b: .0022 + .0003 * np.sin(a * 2400) * np.sin(b * 2400), 'parche', r=.0008, base=.0012)
    costura(A, F, [(-.0285, h * .52 - .0155), (.0285, h * .52 - .0155), (.0285, h * .52 + .0155), (-.0285, h * .52 + .0155)], cerrado=True, alto=.0034, paso=.0016, largo=.0022, r=.0005, mat='parche')
    # dos cinchas verticales que abrazan la bolsa
    for s in (-1, 1):
        n = 60
        b = np.linspace(.0, h, n)
        P, N = F.ev(np.full(n, s * .056), b)
        cinta(A, P + N * .0008, suaviza(N[:, None], 4)[:, 0], .0195, .0016, borde=.0025)
        presilla(A, F, [s * .056] * 2, [h * .22, h * .80], .017, vertical=False, base=.0028)
    for y in (.012, h - .012):
        costura(A, F, [(-q - d * .8, y), (q + d * .8, y)])
    # tirador
    T = C.tapa('arriba')
    p0 = T.p(np.float64(0), np.float64(d * .62))
    c = camino(np.array([p0 + [0, -.001, -.004], p0 + [0, .012, .004], p0 + [0, .012, .022], p0 + [0, -.002, .030], p0 + [0, -.012, .026]]), .0015, suav=2)
    Nn = np.cross(np.tile([1.0, 0, 0], (len(c), 1)), unit(np.gradient(c, axis=0)))
    cinta(A, c, -Nn, .024, .0018, 'tirador', borde=.003)
    a, b = lin_caja(C)
    B = Baja()
    B.sup(F, a, np.array([0, .004, h * .25, h * .5, h * .75, h - .004, h]), h=.0016)
    B.tapa_caja(T, np.linspace(-w / 2, w / 2, 5), np.linspace(0, T.sv[-1], 4), .001)
    T2 = C.tapa('abajo')
    B.tapa_caja(T2, np.linspace(-w / 2, w / 2, 4), np.linspace(0, T2.sv[-1], 3), .0008, dens=.45)
    k = np.linspace(0, len(c) - 1, 7).astype(int)
    B.cinta(c[k], -Nn[k], .0244, .002, dorso=True)
    espalda(A, B, C)
    return A, B, C


# ------------------------------------------------------------------ bolsillo administrativo del pecho
def bolsa_admin(semilla=11, w=.176, h=.118, d=.024):
    A = Alta()
    C = CajaTela(w, h, d, paso=.0032, rc=.008)
    C.infla(presion=2.0, encoge=.035, frames=22, flex=.9, semilla=semilla, arrugas=.0012)
    F = _cuerpo(A, C, semilla=semilla, arruga=.0008)
    q = w / 2
    lazos(A, F, -q + .012, q - .012, h * .50, h - .020)
    capa(A, F, lineas(-.036, .030, .003, .001), lineas(h * .55, h * .55 + .034, .003, .001), lambda a, b: .0021 + .0002 * np.sin(a * 2600) * np.sin(b * 2600), 'parche', r=.0008, base=.0013)
    costura(A, F, [(-.0345, h * .55 + .0015), (.0285, h * .55 + .0015), (.0285, h * .55 + .0325), (-.0345, h * .55 + .0325)], cerrado=True, alto=.0034, paso=.0016, largo=.0022, r=.0005, mat='parche')
    molle(A, F, -q + .004, q - .004, h * .27)
    cremallera(A, F.liso(6), -q + .003, q - .003, h - .0115, lado=1, w=.016, base=.0009)
    T = C.tapa('arriba')
    P, N = F.ev(np.linspace(-q - d * .8, q + d * .8, 150), np.full(150, h - .0008))
    ribete(A, P, unit(N * .3 + [0, 1.0, 0]), w=.006, cerrado=False)
    a, b = lin_caja(C)
    B = Baja()
    B.sup(F, a, lin_filas([0, .004, h * .5, h * .8, h - .003, h], (h * .27,)), h=h_filas((h * .27,), a_max=q - .003))
    B.tapa_caja(T, np.linspace(-w / 2, w / 2, 4), np.linspace(0, T.sv[-1], 2), .001)
    T2 = C.tapa('abajo')
    B.tapa_caja(T2, np.linspace(-w / 2, w / 2, 4), np.linspace(0, T2.sv[-1], 2), .0008, dens=.45)
    espalda(A, B, C)
    return A, B, C


# ------------------------------------------------------------------ radio en su bolsa
def bolsa_radio(semilla=13, w=.070, h=.112, d=.040):
    A = Alta()
    C = CajaTela(w, h, d, paso=.0028, rc=.010)
    C.infla(presion=5, encoge=.09, frames=24, flex=.9, semilla=semilla, arrugas=.0006)
    F = _cuerpo(A, C, semilla=semilla)
    _ribete_boca(A, C)
    q = w / 2
    molle(A, F, -q - .010, q + .010, .030, paso=.034)
    capa(A, F, lineas(-q - d * .9, q + d * .9, .002, .001), .070 + .0095 * np.linspace(-1, 1, 9), lambda a, b: .0011 + .00025 * np.sin(a * 2 * math.pi / .0022), 'elastico', r=.0006, base=.0004)
    presilla(A, F, [-q + .004, q - .004], [.070] * 2, .018, base=.0016)
    # radio: cuerpo, rejilla, mando, tecla, collar de antena
    ry = h - .030
    zc = d * .5
    A.bm(bm_caja(.058, .092, .030, .0042, 4), 'polimero', tras(0, ry + .046, zc))
    A.bm(bm_caja(.050, .040, .0022, .0009, 2), 'goma', tras(0, ry + .058, zc + .0152))
    for k in range(7):
        A.bm(bm_caja(.034, .0016, .0016, .0005, 1), 'polimero', tras(-.004, ry + .046 + k * .0040, zc + .0166))
    A.bm(bm_caja(.0065, .030, .010, .0018, 2), 'goma', tras(-.0300, ry + .060, zc))
    top = ry + .092
    knurl = [(0, .0155), (.0058, .0155), (.0070, .0140), (.0074, .0030), (.0070, .0008), (.0070, 0)][::-1]
    Mk = lambda x, z: mat4([x, top - .0004, z], [1, 0, 0], [0, 0, -1], [0, 1, 0])
    A.bm(bm_torno(knurl, 30), 'polimero', Mk(-.017, zc))
    for k in range(18):
        an = k / 18 * 2 * math.pi
        A.bm(bm_caja(.0011, .0011, .0100, .0004, 1), 'polimero', Mk(-.017 + .0074 * math.cos(an), zc + .0074 * math.sin(an)) @ tras(0, 0, .0080))
    A.bm(bm_torno([(0, .0100), (.0040, .0100), (.0052, .0088), (.0052, 0)][::-1], 24), 'polimero', Mk(.001, zc + .003))
    A.bm(bm_torno([(0, .0220), (.0046, .0220), (.0060, .0200), (.0078, .0060), (.0078, 0)][::-1], 28), 'goma', Mk(.0185, zc))
    # goma cruzada que sujeta la radio
    f0 = F.p(np.float64(0), np.float64(h - .014))[2]
    c = camino(np.array([(-.010, h - .024, .001), (-.010, top - .016, zc - .0185), (-.010, top + .0008, zc - .0150), (-.010, top + .0012, zc + .0150), (-.010, top - .008, zc + .0178), (-.010, h + .008, zc + .0186), (-.010, h - .022, f0 + .002)]), .0015, suav=2)
    N = -np.cross(np.tile([1.0, 0, 0], (len(c), 1)), unit(np.gradient(c, axis=0)))
    cinta(A, c, N, .011, .0014, 'elastico')
    a, b = lin_caja(C)
    B = _baja_caja(C, a, lin_filas([0, .004, h - .003, h], (.030,)), h=h_filas((.030,), a_max=q + .010), tapa=False)
    B.bm(bm_caja(.0585, .078, .0325, .004, 1), tras(0, ry + .053, zc + .0006))
    B.bm(bm_torno([(0, .0157), (.0062, .0157), (.0076, .0135), (.0076, 0)][::-1], 14), Mk(-.017, zc))
    B.bm(bm_torno([(0, .0221), (.005, .0221), (.0079, .0060), (.0079, 0)][::-1], 10), Mk(.0185, zc))
    k = np.linspace(0, len(c) - 1, 8).astype(int)[1:]
    B.cinta(c[k], N[k], .0113, .0016)
    espalda(A, B, C)
    return A, B, C, np.array([.0185, top + .021, zc])


def antena(largo=.30, r=.0033):
    """Antena flexible forrada (látigo) hacia +y desde el origen."""
    A = Alta()
    n = 60
    t = np.linspace(0, 1, n)
    C = np.stack([.012 * t ** 2, largo * t, -.006 * t ** 2], 1)
    e = np.where(t < .10, 1.55 - 3 * t, 1.25 - .45 * t) * np.where(t > .985, .75, 1)
    # muelle en la base
    P = []
    tubo(A, C, r, 'goma', seg=14, escala=e)
    s = np.linspace(0, 2 * math.pi * 7, 220)
    H = np.stack([np.cos(s) * r * 1.62, .004 + s / s[-1] * .024, np.sin(s) * r * 1.62], 1)
    tubo(A, H, .0009, 'goma', seg=8)
    B = Baja()
    k = [0, 5, 7, 24, 42, 59]
    B.tubo(C[k], r * 1.03, seg=6, escala=np.where(np.array(k) < 6, 1.75, e[k]), tapas=True)
    return A, B


# ------------------------------------------------------------------ portacargador de pistola doble
def porta_pistola(semilla=17, w=.074, h=.082, d=.028):
    A = Alta()
    C = CajaTela(w, h, d, paso=.0026, rc=.008)
    C.infla(presion=2.5, encoge=.04, frames=20, flex=1.0, semilla=semilla, arrugas=.0006)
    F = _cuerpo(A, C, semilla=semilla)
    _ribete_boca(A, C)
    q = w / 2
    costura(A, F, [(-.0014, .004), (-.0014, h - .004)])
    costura(A, F, [(.0014, .004), (.0014, h - .004)])
    B = _baja_caja(C, *lin_caja(C), h=.0012, tapa=False)
    for s in (-1, 1):
        A.bm(bm_caja(.027, .060, .0165, .0035, 3), 'cargador', tras(s * .0178, h - .012, d * .5))
        A.bm(bm_caja(.0295, .0085, .0195, .0025, 3), 'cargador', tras(s * .0178, h + .0215, d * .5))
        B.bm(bm_caja(.0300, .0090, .0200, .0022, 1), tras(s * .0178, h + .0215, d * .5))
        B.bm(bm_caja(.0275, .045, .0170, .003, 1), tras(s * .0178, h - .004, d * .5), quita=lambda f: abs(f.normal.y) > .9)
        capa(A, F, lineas(s * q * .5 - .012, s * q * .5 + .012, .002, .001), h * .5 + .0095 * np.linspace(-1, 1, 7), lambda a, b: .0012, 'elastico', r=.0006, base=.0004)
    espalda(A, B, C)
    return A, B, C


# ------------------------------------------------------------------ bolsa de descarga enrollada
def bolsa_descarga(semilla=19, w=.118, r=.030):
    """Rollo de cordura sujeto con cincha: bolsa plegada para cargadores vacíos."""
    A = Alta()
    # espiral aplastada
    n, m = 260, 70
    t = np.linspace(0, 2 * math.pi * 2.3, n)
    x = np.linspace(-w / 2, w / 2, m)
    R = r * (.60 + .40 * t / t[-1])
    X, T = np.meshgrid(x, t, indexing='ij')
    RR = R[None] * (1 + .05 * fbm(X * 40, T * .8, 2, seed=semilla) - .10 * np.exp(-((np.abs(X) - .036) / .008) ** 2))
    P = np.stack([X + .002 * fbm(X * 10, T, seed=3), .034 + RR * np.sin(T) * 1.05, .024 + RR * np.cos(T) * .80], -1)
    P[..., 0] *= (1 - .02 * T / t[-1])
    A.rejilla(P, 'cordura', gira=False)
    Pi = P.copy()
    Pi[..., 1] = .034 + (P[..., 1] - .034) * (1 - .0012 / R[None])
    Pi[..., 2] = .024 + (P[..., 2] - .024) * (1 - .0012 / R[None])
    A.rejilla(Pi, 'forro', gira=True)
    for s in (-1, 1):
        th = np.linspace(-.3, 2 * math.pi - .3, 90)
        c = np.stack([np.full(90, s * .036), .034 + (r * .93) * np.sin(th) * 1.05, .024 + (r * .93) * np.cos(th) * .80], 1)
        nn = np.stack([0 * th, np.sin(th), np.cos(th)], 1)
        cinta(A, c, nn, .0195, .0016, borde=.003)
    # solapa que la une al cinturón
    S = plano([0, .064, .000], [1, 0, 0], [0, 1, 0])
    for s in (-1, 1):
        cincha_corta = np.array([[s * .036, y, z] for y, z in ((.040, .034), (.060, .018), (.072, .006), (.086, .0035), (.100, .003))])
        c = camino(cincha_corta, .002, suav=3)
        cinta(A, c, np.tile([0, .5, 1.0], (len(c), 1)), .0252, .0018, borde=.003)
    H = hebilla_rapida(.0195)
    B = Baja()
    k = 12
    th = np.linspace(0, 2 * math.pi, k + 1)
    xs = np.array([-w / 2, -.047, -.026, .026, .047, w / 2])
    ap = np.array([1.02, 1.03, .99, .99, 1.03, 1.02])
    G = np.stack([np.repeat(xs[:, None], k, 1), .034 + r * 1.02 * ap[:, None] * np.sin(th[:-1])[None] * 1.05, .024 + r * 1.02 * ap[:, None] * np.cos(th[:-1])[None] * .80], -1)
    B.rejilla(G, xs, th * r, cv=True)
    for q, rev in ((0, True), (-1, False)):
        f = list(range(k))
        B.t.append(dict(V=G[q], F=[f if rev else f[::-1]], U=[[tuple(G[q][i][1:]) for i in (f if rev else f[::-1])]], dens=.6))
    for s in (-1, 1):
        c = np.array([[s * .036, y, z] for y, z in ((.044, .031), (.060, .018), (.072, .006), (.100, .003))])
        B.cinta(c, np.tile([0, .5, 1.0], (4, 1)), .0256, .002, dorso=True, dens=.8)
    return A, B


# ------------------------------------------------------------------ torniquete plegado con sus gomas
def torniquete(largo=.150):
    """Torniquete doblado (x = largo): cinta en tres vueltas, varilla, hebilla y dos gomas."""
    A = Alta()
    n = 100
    x = np.linspace(-largo / 2, largo / 2, n)
    for k, (z, w) in enumerate(((.002, .038), (.0052, .038), (.0084, .037))):
        c = np.stack([x, 0 * x + .001 * math.sin(k * 2.1), z + .0010 * np.sin(x * 60 + k)], 1)
        cinta(A, c, [0, 0, 1.0], w, .0026, 'cincha', borde=.004)
    A.bm(bm_caja(.052, .042, .0045, .0015, 2), 'polimero', tras(-.018, 0, .0128))
    # varilla
    A.bm(bm_torno([(0, -.052), (.0036, -.052), (.0048, -.049), (.0048, .049), (.0036, .052), (0, .052)], 20), 'polimero', mat4([-.018, 0, .0205], [0, 0, 1], [0, 1, 0], [1, 0, 0]))
    for k in range(9):
        A.bm(bm_torno([(.0044, -.0012), (.0054, 0), (.0044, .0012)], 20), 'polimero', mat4([-.050 + k * .008, 0, .0205], [0, 0, 1], [0, 1, 0], [1, 0, 0]))
    # clip en C y hebilla
    A.bm(bm_extruye(redondea([(-.012, -.013), (.012, -.013), (.012, .013), (-.012, .013)], .003), .010, .0014, 2), 'polimero', tras(.026, 0, .0125))
    A.bm(bm_caja(.004, .046, .012, .0016, 2), 'polimero', tras(.058, 0, .007))
    for xx in (-.058, .044):
        t = np.linspace(0, 2 * math.pi, 60)
        sec = np.stack([np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .55 * .0218, .0082 + np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .55 * (.0112 if xx < 0 else .0095)], 1)
        c = np.stack([np.full(60, xx), sec[:, 0], sec[:, 1]], 1)
        nn = np.stack([0 * t, np.cos(t) * .6, np.sin(t)], 1)
        cinta(A, c, nn, .0100, .0014, 'goma')
    B = Baja()
    cj = bm_caja(largo, .040, .0118, .003, 1)
    for x_ in (-.25 * largo, 0, .25 * largo):                 # cortes para poder curvarlo sobre el cinturón
        bmesh.ops.bisect_plane(cj, geom=list(cj.verts) + list(cj.edges) + list(cj.faces), plane_co=(x_, 0, 0), plane_no=(1, 0, 0))
    B.bm(cj, tras(0, 0, .0058))
    B.bm(bm_caja(.054, .043, .006, .0015, 1), tras(-.018, 0, .0132), quita=lambda f: f.normal.z < -.9)
    c = np.array([[-.0705, 0, .0205], [.0345, 0, .0205]])
    B.tubo(c, .0056, seg=7, N=(0, 0, 1), tapas=True)
    B.bm(bm_caja(.025, .027, .012, .002, 1), tras(.026, 0, .0165), quita=lambda f: f.normal.z < -.9)
    return A, B


def curva(R=.158, kx=.80):
    """v → v del torniquete doblado sobre un cilindro de radio R (el cinturón) y acortado; la varilla sigue recta."""
    def fn(v):
        v = np.array(v, float)
        v[:, 0] *= kx
        recta = (v[:, 2] > .0145) & (np.abs(v[:, 1]) < .0065)
        a = v[:, 0] / R
        w = np.stack([(R + v[:, 2]) * np.sin(a), v[:, 1], (R + v[:, 2]) * np.cos(a) - R], 1)
        w[recta] = v[recta]
        return w
    fn.renormal = True
    return fn


def bridas(largo=.24):
    """Manojo de bridas de detención dobladas en bucle (cuelgan de −y)."""
    A = Alta()
    B = Baja()
    for k in range(4):
        s = np.linspace(0, 1, 90)
        an = s * 2 * math.pi
        e = .020 + .0035 * k
        L = largo * (.46 + .02 * k)
        c = np.stack([np.sin(an) * e * (1 + .4 * np.sin(s * math.pi)), -L * (.5 - .5 * np.cos(an)), .003 + .0026 * k + .002 * np.sin(an * 2 + k)], 1)
        T = unit(np.gradient(c, axis=0))
        N = np.cross(T, [0, 0, 1.0])
        barrido(A, c, N, seccion_cinta(.0072, .0014, orillo=.0004), 'polimero')
        if k in (0, 3):
            i = np.linspace(0, 89, 11).astype(int)
            B.cinta(c[i], N[i], .0105, .0022, dorso=True, dens=.7)
    A.bm(bm_caja(.015, .013, .012, .0018, 2), 'polimero', tras(0, -.004, .007))
    B.bm(bm_caja(.0152, .0132, .0122, .0018, 1), tras(0, -.004, .007))
    return A, B


def mosqueton(largo=.062, w=.031, r=.0032):
    """Mosquetón en D con gatillo, eje mayor en y (cuelga hacia −y)."""
    A = Alta()
    pol = redondea([(-w / 2, 0), (w / 2, 0), (w / 2 * .92, -largo), (-w / 2 * .62, -largo)], [.012, .012, .011, .011], n=7)
    c = camino(np.c_[pol, np.zeros(len(pol))], .001, cerrado=True, suav=2)
    tubo(A, c, r, 'metal', seg=14, cerrado=True, N=(0, 0, 1))
    A.bm(bm_torno([(0, -.017), (.0040, -.017), (.0044, -.0155), (.0044, .012), (.0038, .014), (0, .014)], 18), 'metal', mat4([w / 2 * .97, -largo * .5, 0], [1, 0, 0], [0, 0, 1], [0, 1, 0]))
    B = Baja()
    k = np.linspace(0, len(c) - 1, 23).astype(int)
    B.tubo(c[k], r * 1.05, seg=6, cerrado=True, N=(0, 0, 1), dens=.8)
    return A, B
