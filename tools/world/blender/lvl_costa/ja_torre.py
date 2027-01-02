"""Torre submarina de la plaza del barrio (mp_jaen): plataforma a 2,6 m con escalera al norte y tobogán doble al este, en el sitio exacto del trazado.

Postes de acero gris oscuro y tableros de polietileno azul recortados en capas (submarino naranja, peces, pulpo, algas y burbujas: dibujo propio). Cerrada por
debajo. La cabina de arriba y los dos tejadillos (8,1 m) no se alcanzan: la plataforma tiene 2,2 m libres.
  construir(B, ctx, altura)
"""
import math

from . import base as b
from .base import Frame

X0, X1, Z0, Z1, H = 4.5, 9.5, 3.0, 8.0, 2.6
ESC = (6.9, -2.6, 3.1, 1.6)                       # x, z de abajo, z de arriba, ancho
TOB = (6.7, 14.6, 9.45, 1.6)                      # z, x de abajo, x de arriba, ancho
_P = (.82, .82, .81)
T = lambda c: b.hexa(c, _P)  # noqa: E731
AZUL, MAR, NOCHE, CELESTE, NARANJA, TEJA, AMA, VERDE, BLANCO, ROJO = (T(c) for c in ('#4379ac', '#2f5c8c', '#26446b', '#9cc6dd', '#df7a31', '#b75526', '#e6b73c', '#5b9663', '#e2e4df', '#b8403a'))
GRIS, GRIS2, INOX = (.042, .045, .049, .46), (.085, .088, .093, .42), (.46, .47, .48, .24)
PL = 'mp_polietileno'
ACERO = (.53, .54, .55, .36)                     # material «steel»: reflejo de frente y rugosidad
HILO, BORDE = (.060, .105, .175, .88), (.30, .065, .045, .85)       # cuerda de las redes


# ------------------------------------------------------------------------------------------------ formas (metros, centradas)
def circulo(x, y, r, n=16, a0=0.0):
    return [(x + r * math.cos(a0 + 2 * math.pi * i / n), y + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def pon(f, x=0.0, y=0.0, e=1.0, g=0.0, espejo=False):
    c, s = math.cos(g), math.sin(g)
    out = []
    for u, v in f:
        u, v = (-u if espejo else u) * e, v * e
        out.append((x + u * c - v * s, y + u * s + v * c))
    return out


def blando(p, paso=.07):
    from .ja_plaza import curva
    return curva(p, paso)


CASCO = blando([(-1.62, .02), (-1.30, .40), (-.70, .60), (.10, .66), (.90, .58), (1.42, .34), (1.62, .0), (1.42, -.34), (.90, -.56), (.10, -.63), (-.70, -.57), (-1.30, -.36)], .09)
TORRETA = [(-.46, .55), (-.36, 1.02), (-.28, 1.10), (.30, 1.10), (.38, 1.02), (.52, .55)]
PERIS = [(-.02, 1.08), (-.02, 1.62), (.02, 1.70), (.10, 1.74), (.40, 1.74), (.44, 1.70), (.44, 1.58), (.40, 1.55), (.14, 1.55), (.13, 1.08)]
TIMON = [(-1.40, .28), (-1.95, .62), (-2.02, .58), (-1.90, .06), (-2.02, -.50), (-1.95, -.56), (-1.40, -.24)]
ALETA = blando([(-.55, -.42), (.35, -.42), (.05, -.86), (-.35, -.90)], .08)
PEZ = blando([(.50, .0), (.30, .19), (-.02, .24), (-.28, .10), (-.58, .27), (-.52, .0), (-.58, -.27), (-.28, -.10), (-.02, -.24), (.30, -.19)], .05)
PEZ_ALTO = blando([(.34, -.02), (.22, .20), (.02, .36), (-.12, .22), (-.26, .07), (-.48, .22), (-.44, .0), (-.48, -.24), (-.26, -.07), (-.10, -.24), (.06, -.34), (.24, -.20)], .05)
RAYAS = [[(-.06, .20), (.05, .22), (.02, 0), (.05, -.22), (-.06, -.20), (-.10, 0)], [(.16, .20), (.22, .17), (.19, 0), (.22, -.17), (.16, -.20), (.13, 0)]]


def alga(h, a=.11, n=5):
    iz, de = [], []
    for i in range(n * 2 + 1):
        t = i / (n * 2)
        c = .09 * math.sin(t * 6.0) * (0.3 + t)
        w = a * (1 - t) ** .6 * (1 if i % 2 else .62) + .008
        iz.append((c - w, t * h))
        de.append((c + w, t * h + .03))
    return de + iz[::-1]


def ola(L, y, a, paso, n=None, fase=0.0):
    """Borde superior ondulado de un tablero de largo L."""
    n = n or max(8, int(L / .065))
    return [(L * i / n, y + a * math.sin(2 * math.pi * L * i / n / paso + fase)) for i in range(n + 1)]


PULPO = blando([(0, .52), (.26, .44), (.36, .20), (.27, -.02), (.40, -.22), (.62, -.24), (.60, -.34), (.36, -.36), (.20, -.20), (.18, -.48), (.28, -.62), (.14, -.64), (.06, -.44), (0, -.24),
                (-.06, -.44), (-.14, -.64), (-.28, -.62), (-.18, -.48), (-.20, -.20), (-.36, -.36), (-.60, -.34), (-.62, -.24), (-.40, -.22), (-.27, -.02), (-.36, .20), (-.26, .44)], .065)
ESTRELLA = blando([(r * math.sin(i * math.pi / 5), r * math.cos(i * math.pi / 5)) for i, r in enumerate((.26, .11) * 5)], .06)


# ------------------------------------------------------------------------------------------------ piezas
def chapa(B, fr, forma, w, g, tinte, huecos=(), detras=False, modo='vc', canto=1.14, mat=PL):
    """Tablero recortado: contorno en (u, v) del marco, cara de fuera en w y grueso g hacia dentro. mat='flat' deja pasar las balas."""
    if b.area(forma) < 0:
        forma = forma[::-1]
    huecos = [q if b.area(q) < 0 else q[::-1] for q in huecos]
    P, tr = b.triangula([forma, *huecos])
    uv = [(p[0] + fr.O[0] * .37, p[1]) for p in P]
    b.malla(B, mat, [fr.p(*p, w) for p in P], tr, uv, tinte, modo)
    if detras:
        b.malla(B, mat, [fr.p(*p, w - g) for p in P], [t[::-1] for t in tr], uv, tinte, 'vc')
    c = tuple(min(1, v * canto) for v in tinte[:3]) + (1,)
    for q in [forma, *huecos]:
        n = len(q)
        pts = [fr.p(*p, k) for p in q for k in (w, w - g)]
        b.malla(B, mat, pts, [(2 * i, 2 * i + 1, 2 * ((i + 1) % n) + 1, 2 * ((i + 1) % n)) for i in range(n)], [(i * .05, k * g) for i in range(n) for k in (0, 1)], c, 'vc')


def rect(u0, v0, u1, v1, r=.05, n=3):
    out = []
    for cx, cy, a in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 1), (u0 + r, v0 + r, 2), (u1 - r, v0 + r, 3)):
        out += [(cx + r * math.cos((a + i / n) * math.pi / 2), cy + r * math.sin((a + i / n) * math.pi / 2)) for i in range(n + 1)]
    return out


def ojo(B, fr, u, v, w, e=1.0, lado=1, mat=PL):
    chapa(B, fr, circulo(u, v, .062 * e, 12), w, .008, BLANCO, mat=mat)
    chapa(B, fr, circulo(u + .018 * e * lado, v, .030 * e, 8), w + .006, .006, T('#15171a'), mat=mat)


def pez(B, fr, u, v, w, e=1.0, g=0.0, col=AMA, raya=NARANJA, alto=False, espejo=False, mat=PL):
    f = PEZ_ALTO if alto else PEZ
    if mat != PL:                                               # las veletas, siempre a más de tres metros: la mitad de puntos
        f = f[::2]
    chapa(B, fr, pon(f, u, v, e, g, espejo), w, .012, col, mat=mat)
    for r in RAYAS if alto else RAYAS[:1]:
        chapa(B, fr, pon(r, u, v, e * .96, g, espejo), w + .009, .009, raya, mat=mat)
    o = pon([(.30 if not alto else .24, .05)], u, v, e, g, espejo)[0]
    ojo(B, fr, *o, w + .010, e * .9, -1 if espejo else 1, mat)


def burbujas(B, fr, puntos, w):
    for u, v, r in puntos:
        chapa(B, fr, circulo(u, v, r, 20 if r > .07 else 14), w, .010, CELESTE, [circulo(u, v, r * .72, 20 if r > .07 else 14)] if r > .05 else ())
        if r > .05:
            chapa(B, fr, circulo(u - r * .28, v + r * .3, r * .20, 6), w, .008, BLANCO)


def ojobuey(B, fr, u, v, w, r):
    """Aro amarillo atornillado con ventana ahumada abombada."""
    chapa(B, fr, circulo(u, v, r * 1.34, 20), w + .016, .020, AMA, [circulo(u, v, r, 20)])
    B.quad_uv('flat', [fr.p(*p, w + .004) for p in circulo(u, v, r, 20)], [(0, 0)] * 20, (.022, .045, .066, .10), 'vc')
    for p in circulo(u, v, r * 1.17, 6, .3):
        B.cylinder('flat', fr.p(*p, w + .016), .012, .006, 6, INOX, 'vc', axis=fr.W)


def poste(B, x, z, y0, y1, r=.057, tapa=True):
    B.cylinder('flat', (x, y0, z), r, y1 - y0, 12, GRIS, 'vc', (False, False))
    if tapa:
        B.cylinder('flat', (x, y1, z), r * 1.12, .03, 12, GRIS2, 'vc', (True, False))
        B.cylinder('flat', (x, y1 + .03, z), r * 1.12, .04, 12, GRIS2, 'vc', (False, True), r * .5)


def abrazadera(B, x, z, y, fuera):
    """Abrazadera de dos mitades con su tornillo hacia el tablero."""
    B.cylinder('flat', (x, y - .03, z), .068, .06, 12, GRIS2, 'vc', (True, True))
    B.cylinder('flat', (x + fuera[0] * .06, y, z + fuera[1] * .06), .013, .045, 6, INOX, 'vc', axis=(fuera[0], 0, fuera[1]))


def cuerda(B, p, q, r=.011, col=(.035, .075, .16, .85), cae=0.0, n=1):
    B.tube('flat', [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n - cae * math.sin(math.pi * i / n), p[2] + (q[2] - p[2]) * i / n) for i in range(n + 1)], r, 4, col)


def malla_cuerda(B, fr, u0, u1, v0, v1, paso=.17, cae=.0):
    """Red de cuerda anudada en el plano del marco, con su maroma de borde."""
    w, h = u1 - u0, v1 - v0
    n = max(3, round((w + h) / (paso * 1.4142)))
    for i in range(1, n):                                       # al rombo, como las redes de verdad
        c = (w + h) * i / n
        p, q = (max(0, c - h), min(h, c)), (min(w, c), max(0, c - w))
        for s in (0, 1):
            f = lambda k: fr.p(u0 + (w - k[0] if s else k[0]), v0 + k[1])  # noqa: E731, B023
            l = math.dist(p, q)
            cuerda(B, f(p), f(q), .0075, HILO, cae=cae * min(1, l / 1.5) + .012 * l, n=4 if cae else 2)
    for p, q in (((u0, v0), (u1, v0)), ((u0, v1), (u1, v1)), ((u0, v0), (u0, v1)), ((u1, v0), (u1, v1))):
        cuerda(B, fr.p(*p), fr.p(*q), .015, BORDE)


# ------------------------------------------------------------------------------------------------ la torre
def _caras(g):
    return Frame.facade(-1, 0, (X0, g, Z0)), Frame.facade(1, 0, (X1, g, Z1)), Frame.facade(0, 1, (X0, g, Z1)), Frame.facade(0, -1, (X1, g, Z0))


def desgaste(B, altura):
    """Churretes y salpicadura de las cuatro caras (mapa de desgaste)."""
    W, E, S, N = _caras(float(altura((X0 + X1) / 2, (Z0 + Z1) / 2)))
    for fr, l, k in ((W, Z1 - Z0, 'o'), (S, X1 - X0, 's'), (E, Z1 - Z0, 'e'), (N, X1 - X0, 'n')):       # churretes y salpicadura
        r = b.azar('torre', k)
        p = lambda u, v: fr.p(u, v, .02)  # noqa: E731, B023
        uw = dict(U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]))
        B.wear.append(dict(t='splash', p0=p(0, 0), len=l, h=(.12, .50), k=.8, s=r.randrange(1 << 20), **uw))
        for _ in range(9):
            B.wear.append(dict(t='drip', p=p(r.uniform(.2, l - .2), r.choice((3.66, 3.66, 2.5, 1.6))), w=r.uniform(.05, .30), L=r.uniform(.5, 1.9), k=r.uniform(.35, .75), s=r.randrange(1 << 20), **uw))


def construir(B, ctx, altura):
    g = float(altura((X0 + X1) / 2, (Z0 + Z1) / 2))
    Y = g + H                                                   # cota de la plataforma
    bajo = min(float(altura(x, z)) for x in (X0, X1) for z in (Z0, Z1)) - .12
    # postes: cuatro esquinas, tres intermedios y los dos de la cabina; los de la cabina suben hasta los tejadillos
    xa, xb, za, zb, zc = X0 + .06, X1 - .06, Z0 + .07, Z1 - .07, 5.62
    altos = {(xa, zc): 6.35, (xa, zb): 6.35, (xb, zc): 6.0, (xb, zb): 6.0, (7.0, zb): 6.35, (xa, za): 5.15, (xb, za): 5.15, (5.98, za): 3.72, (7.82, za): 3.72}
    for (x, z), h in altos.items():
        poste(B, x, z, bajo, g + h, tapa=h < 5.9)
    # plataforma: chapa perforada con goma, canto de viga
    B.obox('flat', (7, Y - .05, 5.5), (X1 - X0 - .1, .05, Z1 - Z0 - .1), 0, (.060, .064, .070, .78), 'lm', 't')
    for x in (X0 + .05, X1 - .05):
        B.obox('flat', (x, Y - .17, 5.5), (.05, .168, Z1 - Z0 - .1), 0, GRIS2, 'vc')
    for z in (Z0 + .05, Z1 - .05):
        B.obox('flat', (7, Y - .17, z), (X1 - X0 - .1, .168, .05), 0, GRIS2, 'vc')
    for i in range(9):                                          # juntas de los paneles de chapa
        B.obox('flat', (X0 + .55 + i * .49, Y - .0005, 5.5), (.010, .0045, 4.84), 0, (.02, .021, .023, .8), 'vc', 't')
    for z in (4.63, 6.27):
        B.obox('flat', (7, Y - .0005, z), (4.84, .0045, .010), 0, (.02, .021, .023, .8), 'vc', 't')
    B.collider_box((X0, bajo, Z0), (X1, Y, Z1), 'metal', shoot=True)
    B.collider_box((7.72, bajo, -2.6), (8.02, g + 2.3, -.9), 'metal')      # rendija de 30 cm entre la escalera y el seto de (8,6, −3,4): nadie cabe, y saltando no se cuela
    W, E, S, N = _caras(g)                                      # u: z − Z0, Z1 − z, x − X0, X1 − x
    _oeste(B, W, bajo - g)
    _sur(B, S, bajo - g)
    _este(B, E, bajo - g)
    _norte(B, N, bajo - g)
    for (x, z), h in altos.items():                             # abrazaderas
        f = (-1, 0) if x < X0 + .1 else (1, 0) if x > X1 - .1 else (0, 1) if z > 7 else (0, -1)
        for v in (.35, 1.5, 2.35) + ((3.05, 3.55) if f != (0, -1) else ()) + ((5.0, 5.9) if h > 5.9 else ()):
            abrazadera(B, x, z, g + v, f)
    # petos del trazado: paran a las personas y a las balas
    for c, s in (((X0 + .05, Y + .55, 5.5), (.14, 1.1, 4.9)), ((X1 - .05, Y + .55, 4.3), (.14, 1.1, 2.6)), ((7, Y + .55, Z1 - .05), (4.9, 1.1, .14))):
        B.collider_obox(c, s, 0, 'plastic', shoot=True)
    _escalera(B, g, Y, altura)
    _tobogan(B, g, Y, altura)
    _cabina(B, g, W, S, E, xa, xb, zc, zb)
    _mallas(B, g, xa, xb, za, zc)


def _fondo(B, fr, u0, u1, v0, v1, olas, grueso=.016, tinte=AZUL, modo='lm'):
    """Tablero de fondo y, delante, los tableros de olas (v, amplitud, paso, fase, tinte)."""
    L = u1 - u0
    chapa(B, fr, rect(u0, v0, u1, v1, .06), .0, grueso, tinte, modo=modo, detras=True)
    for i, (v, a, p, f, c) in enumerate(olas):
        borde = [(u0 + u, h) for u, h in ola(L - .02, v, a, p, fase=f)]
        chapa(B, fr, [(u0 + .0, v0 + .02), (u1 - .02, v0 + .02)] + borde[::-1], .016 * (i + 1), .014, c)


def _oeste(B, fr, v0):
    """Cara del cráter: el submarino."""
    L = Z1 - Z0
    _fondo(B, fr, .02, L - .02, v0, H + 1.10, [(.62, .07, 1.25, .4, MAR), (.34, .06, .95, 2.0, NOCHE)])
    w = .030
    u, v, e = 2.42, 2.02, .98
    P = lambda f: pon(f, u, v, e, .05)  # noqa: E731
    chapa(B, fr, P(TIMON), w, .018, TEJA)
    chapa(B, fr, P(PERIS), w, .018, AMA)
    chapa(B, fr, P(TORRETA), w + .004, .020, TEJA)
    chapa(B, fr, P(CASCO), w + .016, .022, NARANJA, modo='lm')
    chapa(B, fr, P([(-1.15, .02), (.84, .02), (.90, -.05), (.84, -.12), (-1.15, -.12)]), w + .022, .008, TEJA)
    chapa(B, fr, P(ALETA), w + .026, .014, TEJA)
    for x, r in ((-.78, .17), (-.14, .17), (.50, .17)):
        c = P([(x, .24)])[0]
        ojobuey(B, fr, c[0], c[1], w + .016, r * e * .86)
    c = P([(1.10, .10)])[0]
    ojobuey(B, fr, c[0], c[1], w + .016, .20)
    for i in range(9):                                          # remaches
        c = P([(-1.1 + i * .27, -.40 + .06 * math.cos(i * .8))])[0]
        B.cylinder('flat', fr.p(*c, w + .016), .013, .007, 6, (.30, .10, .03, .4), 'vc', axis=fr.W)
    c = P([(-1.98, .03)])[0]                                    # hélice
    for k in range(3):
        chapa(B, fr, pon(blando([(0, .02), (.07, .14), (.05, .30), (-.05, .30), (-.06, .14)], .1), c[0], c[1], 1, k * 2.094 + .4), w + .020, .010, AMA)
    chapa(B, fr, circulo(*c, .055, 10), w + .030, .014, TEJA)
    burbujas(B, fr, [(.34, 2.60, .10), (.56, 2.98, .06), (.26, 3.16, .13), (.66, 3.36, .085), (.95, 3.02, .05), (1.20, 3.38, .11), (4.14, 1.16, .07), (3.98, 1.42, .05)], w)
    pez(B, fr, 4.22, 3.24, w, .78, .12, AMA, NARANJA, True)
    pez(B, fr, 1.02, .98, w + .01, .62, -.08, VERDE, AMA, False)
    for x, h, k, c in ((.22, 1.05, 1.0, VERDE), (.46, .74, -1.0, T('#3f8350')), (4.66, 1.32, 1.0, VERDE), (4.42, .86, -1.0, T('#3f8350'))):
        chapa(B, fr, [(x + p[0] * k, .02 + p[1]) for p in alga(h)], w + .020, .012, c)
    chapa(B, fr, pon(ESTRELLA, 3.35, .42, 1.0, .3), w + .018, .012, ROJO)


def _sur(B, fr, v0):
    L = X1 - X0
    _fondo(B, fr, .02, L - .02, v0, H + 1.10, [(.80, .09, 1.6, 1.0, MAR), (.40, .06, 1.1, .3, NOCHE)])
    w = .030
    chapa(B, fr, pon(PULPO, 1.35, 1.92, 1.28, .06), w, .018, NARANJA, modo='lm')
    for s in (-1, 1):
        ojo(B, fr, 1.35 + s * .15, 2.22, w + .010, 1.25, s * .5)
    chapa(B, fr, pon(blando([(-.14, 0), (0, -.07), (.14, 0), (0, -.035)], .06), 1.34, 1.97, 1.1), w + .009, .008, TEJA)
    for x, y in ((-.50, -.35), (-.38, -.40), (.52, -.35), (.40, -.40), (.16, -.66), (-.16, -.66)):
        chapa(B, fr, circulo(1.35 + x * 1.2, 1.92 + y * 1.2, .030, 7), w + .008, .007, AMA)
    for a in ((3.35, 2.75, 1.0, .10, AMA, NARANJA, False, True), (4.15, 2.05, .72, -.10, ROJO, BLANCO, True, True), (2.95, 1.55, .78, .05, CELESTE, AZUL, False, True), (4.05, 3.25, .55, 0, NARANJA, AMA, False, True)):
        pez(B, fr, a[0], a[1], w, a[2], a[3], a[4], a[5], a[6], a[7])
    burbujas(B, fr, [(2.55, 2.50, .09), (2.38, 2.86, .055), (2.62, 3.14, .12), (.38, 2.85, .08), (.56, 3.25, .12), (.30, 3.48, .05), (4.68, 2.72, .07)], w)
    for x, h, k, c in ((.20, 1.25, 1, VERDE), (2.35, .92, -1, T('#3f8350')), (4.70, 1.10, -1, VERDE), (3.62, .70, 1, T('#3f8350'))):
        chapa(B, fr, [(x + p[0] * k, .02 + p[1]) for p in alga(h)], w + .020, .012, c)


def _este(B, fr, v0):
    """u = 8 − z: el tobogán ocupa de 0,5 a 2,1; el peto, de 2,35 a 5."""
    L = Z1 - Z0
    _fondo(B, fr, .02, L - .02, v0, H - .03, [(.70, .08, 1.3, 0, MAR), (.36, .06, 1.0, 1.6, NOCHE)])
    chapa(B, fr, rect(2.36, H - .03, L - .02, H + 1.10, .06), .0, .016, AZUL, detras=True, modo='lm')
    w = .030
    for a in ((3.15, 1.62, .95, .15, NARANJA, AMA, True, False), (4.20, 2.10, .70, -.05, AMA, NARANJA, False, False), (4.05, 1.10, .60, .05, CELESTE, AZUL, False, True)):
        pez(B, fr, a[0], a[1], w, a[2], a[3], a[4], a[5], a[6], a[7])
    ojobuey(B, fr, 3.68, 3.16, .0, .26)
    burbujas(B, fr, [(2.72, 2.35, .09), (2.62, 2.72, .06), (2.86, 3.02, .11), (4.56, 2.82, .08), (4.62, 3.30, .11), (4.42, 3.52, .05)], w)
    for x, h, k, c in ((2.48, 1.25, 1, VERDE), (4.72, 1.0, -1, VERDE), (3.62, .62, 1, T('#3f8350'))):
        chapa(B, fr, [(x + p[0] * k, .02 + p[1]) for p in alga(h)], w + .020, .012, c)


def _norte(B, fr, v0):
    """u = 9,5 − x: la escalera ocupa de 1,8 a 3,4."""
    for u0, u1 in ((.02, 1.76), (3.44, 4.98)):
        _fondo(B, fr, u0, u1, v0, H - .03, [(.66, .07, 1.0, u0, MAR), (.34, .05, .8, u1, NOCHE)])
    w = .030
    pez(B, fr, .92, 1.70, w, .95, .10, AMA, NARANJA, True, True)
    pez(B, fr, 4.20, 1.85, w, .85, -.08, NARANJA, AMA, False, False)
    burbujas(B, fr, [(.36, 2.05, .09), (.52, 2.34, .055), (1.42, 2.28, .07), (3.72, 2.28, .09), (4.66, 1.32, .07), (3.66, 1.30, .05)], w)
    for x, h, k, c in ((.22, .95, 1, VERDE), (1.55, 1.15, -1, T('#3f8350')), (3.62, 1.0, 1, VERDE), (4.78, .80, -1, T('#3f8350'))):
        chapa(B, fr, [(x + p[0] * k, .02 + p[1]) for p in alga(h)], w + .020, .012, c)


def _escalera(B, g, Y, altura):
    x, z0, z1, a = ESC
    y0 = float(altura(x, z0))
    n = 13
    c, q = (Y - y0) / n, (z1 - z0) / n
    for i in range(n):
        y, z = y0 + c * (i + 1), z0 + q * i
        if i == n - 1:
            y = Y
        B.obox('flat', (x, y - .035, z + q / 2 + .01), (a - .06, .035, q + .02), 0, (.105, .110, .118, .55), 'vc')
        B.obox('flat', (x, y - .0006, z + .030), (a - .08, .0048, .045), 0, (.62, .42, .05, .6), 'vc', 't')
        for k in range(1, 4):                                   # estriado
            B.obox('flat', (x, y - .0006, z + .09 + k * .075), (a - .12, .0048, .012), 0, (.045, .047, .05, .6), 'vc', 't')
        B.obox('flat', (x, y - c, z + .012), (a - .08, c - .03, .010), 0, (.055, .058, .063, .6), 'vc', 'k')
    # zancas cerradas de tablero, con olas
    for s, nx in ((-1, -1), (1, 1)):
        fr = Frame.facade(nx, 0, (x + s * a / 2, y0, z0 if nx < 0 else z1))
        L = z1 - z0
        sube = lambda u: (u if nx < 0 else L - u) / L * (Y - y0)  # noqa: E731, B023
        f = [(0, -.12), (L, -.12), (L, sube(L) + .10), (0, sube(0) + .10)]
        chapa(B, fr, f, .0, .016, MAR, detras=True, modo='lm')
        m = 40
        borde = [(L * i / m, max(-.1, min(sube(L * i / m) - .10, .55 + .10 * math.sin(i * .62) + .16 * sube(L * i / m)))) for i in range(m + 1)]
        chapa(B, fr, [(0, -.12), (L, -.12)] + borde[::-1], .016, .014, NOCHE)
        d = 1 if nx < 0 else -1
        k0 = L * (.72 if nx < 0 else .28)
        pez(B, fr, k0, 1.28, .028, .72, .25 * d, NARANJA, AMA, False, nx > 0)
        burbujas(B, fr, [(k0 + d * .62, 1.72, .08), (k0 + d * .85, 1.45, .05), (k0 - d * .75, .88, .06)], .028)
        # pasamanos doble
        xs = x + s * (a / 2 - .03)
        for h in (.92, .60):
            B.tube('flat', [(xs, y0 + h * .96, z0 - .16), (xs, y0 + h, z0), (xs, Y + h, z1 - .02), (xs, Y + h, z1 + .03)], .019, 8, INOX if h > .8 else GRIS2)
        for t in (0.0, .34, .67):
            z, y = z0 + L * t, y0 + (Y - y0) * t
            B.cylinder('flat', (xs, y - .05, z), .021, .97, 8, GRIS, 'vc', (False, False))
        v = [(xs, y0, z0), (xs, Y, z1), (xs, Y + 1.0, z1), (xs, y0 + 1.0, z0)]
        b.col_tris(B, v, [(0, 1, 2), (0, 2, 3)], 'metal')
    V = [(x - a / 2, y0, z0 - .22), (x + a / 2, y0, z0 - .22), (x + a / 2, Y, z1 - q), (x - a / 2, Y, z1 - q), (x - a / 2, Y, z1), (x + a / 2, Y, z1)]
    b.col_tris(B, V, [(0, 2, 1), (0, 3, 2), (3, 5, 2), (3, 4, 5)], 'metal', True, True)
    for s in (-1, 1):
        q0, q1, q2 = (x + s * a / 2, y0 - .1, z0), (x + s * a / 2, y0 - .1, z1), (x + s * a / 2, Y, z1)
        b.col_tris(B, [q0, q1, q2], [(0, 1, 2)], 'plastic', True, True)


def _tobogan(B, g, Y, altura):
    """Dos calles de acero inoxidable con labios, faldón de olas y arco de entrada."""
    z, xb, xa, a = TOB
    yb = float(altura(xb, z))
    eje = [(xa - .35, Y + .012), (xa + .25, Y - .05)]
    n = 7
    p0, p1 = (xa + .55, Y - .17), (xb - 1.05, yb + .30)
    eje += [(p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n) for i in range(n + 1)]
    eje += [(xb - .72, yb + .17), (xb - .36, yb + .10), (xb - .02, yb + .07)]
    for cz in (z - .40, z + .40):
        sec = [(-.385, .17), (-.36, .195), (-.335, .17), (-.315, .05), (-.27, .012), (0, 0), (.27, .012), (.315, .05), (.335, .17), (.36, .195), (.385, .17)]
        P, uv, L = [], [], 0
        for i, (x, y) in enumerate(eje):
            L += math.dist(eje[i - 1], eje[i]) if i else 0
            w = 0
            for j, (s, v) in enumerate(sec):
                w += math.dist(sec[j - 1], sec[j]) if j else 0
                P.append((x, y + v, cz + s))
                uv.append((L, w))                               # el cepillado de «steel» corre a lo largo de U
        m = len(sec)
        tr = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(len(eje) - 1) for j in range(m - 1)]
        if b.geo.poly_normal([P[i] for i in tr[4]])[1] < 0:
            tr = [t[::-1] for t in tr]
        b.malla(B, 'steel', P, tr, uv, ACERO, 'vc', True)
        f = [P[(len(eje) - 1) * m + j] for j in range(m)]
        f += [(xb - .02, yb - .05, cz + .385), (xb - .02, yb - .05, cz - .385)]
        k = b.geo.poly_normal(f)[0] > 0
        B.quad_uv('flat', f if k else f[::-1], [(0, 0)] * len(f), GRIS2, 'vc')
        for i in range(2, len(eje) - 2, 3):                     # soldadura entre tramos
            x, y = eje[i]
            B.obox('flat', (x, y + .0005, cz), (.012, .0038, .54), 0, (.24, .245, .25, .5), 'vc', 't')
    lis = [(x, y + .183, z) for x, y in eje]
    B.tube('steel', lis, .045, 8, ACERO)
    V = [(x, y, z + s * a / 2) for x, y in eje for s in (-1, 1)]
    V[0], V[1] = (xa - .35, Y, z - a / 2), (xa - .35, Y, z + a / 2)
    b.col_tris(B, V, [t for i in range(len(eje) - 1) for t in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))], 'metal', True, True)
    for s in (-1, 1):                                           # faldones
        zz = z + s * (a / 2 - .005)
        B.obox(PL, (xa - .18, Y - .03, zz - s * .008), (.36, .222, .016), 0, AZUL, 'vc', 'frlkt')      # el costado del arranque
        fr = Frame.facade(0, s, ((xa - .0) if s > 0 else xb - .04, yb, zz))
        L = xb - .04 - xa
        cota = lambda u: [y for y in [_en(eje, (xa + u) if s > 0 else (xb - .04 - u))]][0] - yb  # noqa: E731, B023
        m = 30
        arr = [(L * i / m, max(.02, cota(L * i / m) + .182)) for i in range(m + 1)]      # hasta el labio: por encima se veía el revés del acero
        chapa(B, fr, [(0, -.12), (L, -.12)] + arr[::-1], .0, .016, AZUL, modo='lm', detras=True)
        borde = [(u, max(-.1, min(v - .15, .46 + .08 * math.sin(u * 5.2)))) for u, v in arr]
        chapa(B, fr, [(0, -.12), (L, -.12)] + borde[::-1], .016, .014, NOCHE)
        d = -1 if s > 0 else 1
        k0 = 1.15 if s > 0 else L - 1.15
        pez(B, fr, k0, 1.30, .028, .85, .10 * d, AMA, ROJO, True, s > 0)
        burbujas(B, fr, [(k0 - d * .75, 1.75, .09), (k0 - d * .95, 1.42, .05), (k0 + d * .85, .98, .07), (k0 + d * 1.15, 1.08, .045)], .028)
        pts = [(x, y, z + s * a / 2) for x, y in eje]
        bj = [(x, yb - .1, z + s * a / 2) for x, y in eje]
        al = [(x, y + .16, zc) for x, y, zc in pts]
        k = len(eje)
        b.col_tris(B, bj + al, [t for i in range(k - 1) for t in ((i, i + 1, k + i + 1), (i, k + i + 1, k + i))], 'plastic', True, True)
    # arco de entrada con barra de impulso
    arco = [(xa + .05, Y + 1.72 * min(1, math.sin(t * math.pi) * 1.6) ** .5 + .0, z - .84 * math.cos(t * math.pi)) for t in [i / 16 for i in range(17)]]
    B.tube('flat', arco, .030, 8, (*b.hexa('#e8791f')[:3], .38))


def _en(eje, x):
    for (x0, y0), (x1, y1) in zip(eje, eje[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return eje[-1][1] if x > eje[-1][0] else eje[0][1]


def _tejado(B, fr4, y0, y1, vuelo, tinte, tinte2, lamas=0):
    """Tejadillo a cuatro aguas de tablero, con goterón; fr4 = (x0, z0, x1, z1)."""
    x0, z0, x1, z1 = fr4[0] - vuelo, fr4[1] - vuelo, fr4[2] + vuelo, fr4[3] + vuelo
    c = ((x0 + x1) / 2, y1, (z0 + z1) / 2)
    q = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]
    for i in range(4):
        p, r = q[i], q[(i + 1) % 4]
        col = tinte if i % 2 else tuple(v * .93 for v in tinte[:3]) + (1,)
        f = [r, p, c] if b.geo.poly_normal([r, p, c])[1] > 0 else [p, r, c]
        L = math.dist(p, r)
        B.quad_uv(PL, f, [(0, 0), (L, 0), (L / 2, math.dist(b.geo.v_lerp(p, r, .5), c))], col, 'lm')
        d = lambda v, k: (v[0], v[1] - k, v[2])  # noqa: E731
        g = [d(p, .0), d(r, .0), d(r, .09), d(p, .09)]
        n = b.geo.poly_normal(g)
        m = ((p[0] + r[0]) / 2 - c[0], 0, (p[2] + r[2]) / 2 - c[2])
        B.quad_uv(PL, g if n[0] * m[0] + n[2] * m[2] > 0 else g[::-1], [(0, 0), (L, 0), (L, .09), (0, .09)], tinte2, 'vc')
        B.tube('flat', [b.geo.v_lerp(p, c, .0), b.geo.v_lerp(p, c, .985)], .028, 6, GRIS2)
    B.quad_uv('flat', [(v[0], v[1] - .085, v[2]) for v in q], [(0, 0)] * 4, (.040, .075, .13, .93), 'vc')
    return c


def _cabina(B, g, W, S, E, xa, xb, zc, zb):
    """Lo que no se alcanza: suelo a 4,86 m, tableros con ojos de buey, tejadillo azul alto con periscopio y tejadillo naranja."""
    v0, v1 = 4.86, 6.0
    # el techo de la plataforma, visto desde abajo: tablas de polietileno gris claro sobre cinco viguetas galvanizadas, con sus tornillos. Mate: satinado, el reflejo de pantalla salía a cuadros
    r, y0 = b.azar('techo torre'), g + v0 - .045
    B.obox('flat', ((xa + xb) / 2, y0 + .012, (zc + zb) / 2), (xb - xa, .033, zb - zc), 0, (.20, .21, .22, .93), 'vc', 'frlktb')
    nx, nz = 5, max(4, int((zb - zc) / .24 + .5))
    for j in range(nz):
        z0, z1 = zc + (zb - zc) * j / nz + .004, zc + (zb - zc) * (j + 1) / nz - .004
        k = r.uniform(.90, 1.06)
        for i in range(nx):                                     # a vanos, para que la luz cambie de un extremo a otro
            x0, x1 = xa + (xb - xa) * i / nx, xa + (xb - xa) * (i + 1) / nx
            B.quad_uv('flat', [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [(0, 0)] * 4, (.46 * k, .52 * k, .55 * k, .93), 'vc')
    for i in range(nx + 1):
        x = min(max(xa + (xb - xa) * i / nx, xa + .035), xb - .035)
        for a_, e_ in ((zc + .01, (zc + zb) / 2), ((zc + zb) / 2, zb - .01)):
            B.obox('flat', (x, y0 - .085, (a_ + e_) / 2), (.045, .085, e_ - a_), 0, (.40, .42, .43, .85), 'vc', 'frlkb')
    frN = Frame.facade(0, -1, (xb + .06, g, zc - .06))          # al norte, sobre la plataforma
    for fr, L, ojos, pinta in ((Frame.facade(-1, 0, (xa - .06, g, zc - .06)), zb - zc + .12, (1.21,), 0), (Frame.facade(1, 0, (xb + .06, g, zb + .06)), zb - zc + .12, (1.21,), 1),
                               (Frame.facade(0, 1, (xa - .06, g, zb + .06)), xb - xa + .12, (1.24, 3.76), 2), (frN, xb - xa + .12, (1.24, 3.76), 3)):
        borde = [(u, h) for u, h in ola(L, v1, .07, L / 2, fase=pinta)]
        chapa(B, fr, [(0, v0 - .20), (L, v0 - .20)] + borde[::-1], .0, .016, AZUL if pinta != 3 else MAR, [circulo(o, 5.42, .27, 20) for o in ojos], detras=True, modo='lm')
        for o in ojos:
            ojobuey(B, fr, o, 5.42, -.004, .27)
        baja = [(u, v0 + .12 + .05 * math.sin(u * 6.5 + pinta)) for u, _ in borde]
        chapa(B, fr, [(0, v0 - .20), (L, v0 - .20)] + baja[::-1], .016, .014, NARANJA)
        if L > 3:
            pez(B, fr, 2.48, 5.52, .016, .80, .06, AMA, NARANJA, pinta == 2, pinta == 3)
            burbujas(B, fr, [(2.0, 5.78, .06), (3.10, 5.72, .07), (.42, 5.66, .09), (4.56, 5.62, .09)], .016)
        else:
            burbujas(B, fr, [(.36, 5.28, .08), (.30, 5.62, .11), (2.10, 5.34, .10), (2.16, 5.72, .07)], .016)
    xm = (xa + xb) / 2
    c = _tejado(B, (xa, zc, xm - .02, zb), g + 6.36, g + 7.72, .22, AZUL, NARANJA)
    c2 = _tejado(B, (xm + .02, zc, xb, zb), g + 6.02, g + 6.98, .20, NARANJA, AMA)
    for x, z, h in ((xa, zc, 6.35), (xm, zc, 6.35), (xm, zb, 6.35)):
        if x == xm:
            B.cylinder('flat', (x, g + v0 - .1, z), .045, h - v0 + .1, 10, GRIS, 'vc', (False, False))
    # veleta con un pez en el tejadillo naranja: se ve desde la avenida por encima de los setos
    B.cylinder('flat', (c2[0], c2[1] - .10, c2[2]), .060, .12, 12, GRIS2, 'vc', (False, True))
    B.cylinder('flat', (c2[0], c2[1], c2[2]), .026, 1.02, 10, GRIS, 'vc', (False, True))
    for cara in (1, -1):
        a = math.pi - .29                                       # de tres cuartos desde el cruce y desde la foto de la plaza
        fr = Frame((c2[0], c2[1] + .66, c2[2]), (math.cos(a) * cara, 0, -math.sin(a) * cara), (0, 1, 0), (math.sin(a) * cara, 0, math.cos(a) * cara))
        pez(B, fr, .10 * cara, 0, .034, 1.55, 0, NARANJA, BLANCO, True, cara < 0)
    # periscopio en la punta: 8,1 m
    x, y, z = c
    B.cylinder('flat', (x, y - .14, z), .085, .12, 12, GRIS2, 'vc', (False, True))
    B.cylinder('flat', (x, y - .04, z), .050, .30, 12, (*b.hexa('#f0b323')[:3], .4), 'vc', (False, False))
    B.cylinder('flat', (x + .03, y + .30, z), .062, .22, 12, (*b.hexa('#f0b323')[:3], .4), 'vc', (True, False), axis=(-1, .0, 0))
    B.cylinder('flat', (x + .03, g + 8.02, z), .05, .06, 10, (*b.hexa('#f0b323')[:3], .4), 'vc', (False, True), .02)
    B.quad_uv('flat', [(x - .192, y + .30 + .05 * math.sin(t), z + .05 * math.cos(t)) for t in [i * math.pi / 5 for i in range(10)]][::-1], [(0, 0)] * 10, (.02, .04, .06, .08), 'vc')


def _mallas(B, g, xa, xb, za, zc):
    """Redes de cuerda sobre los petos del norte y techo de malla entre los postes y la cabina."""
    for x, n in ((xa, -1), (xb, 1)):
        fr = Frame.facade(n, 0, (x, g, za if n < 0 else zc))
        malla_cuerda(B, fr, .08, zc - za - .08, H + 1.16, 4.72)
    fr = Frame((xa, g + 4.98, zc), (1, 0, 0), (0, -.02, -1), (0, 1, 0))
    malla_cuerda(B, fr, .06, xb - xa - .06, .10, zc - za - .02, .24, .06)
    for x0, x1 in ((xa, 5.98), (7.82, xb)):                     # quitamiedos del norte, a los lados de la escalera
        fr = Frame.facade(0, -1, (x1, g, za))
        L = x1 - x0
        B.tube('flat', [fr.p(.0, H + 1.02), fr.p(L, H + 1.02)], .021, 8, GRIS2)
        malla_cuerda(B, fr, .07, L - .07, H + .10, H + .94, .15)
        v = [fr.p(0, H), fr.p(L, H), fr.p(L, H + 1.05), fr.p(0, H + 1.05)]
        b.col_tris(B, v, [(0, 1, 2), (0, 2, 3)], 'metal')
