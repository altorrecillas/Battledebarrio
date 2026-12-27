"""Pasarela peatonal sobre la vía desmantelada: tablero a unos seis metros del suelo y, en cada orilla, escalera de dos tramos hacia el oeste y rampa
plegada hacia el este. Acero blanco comido por el óxido. La mampara de la orilla de tierra corta la vista por encima de la avenida (y desde la azotea
del edificio del oeste): es parte del equilibrio del mapa, no un adorno.
"""
import math

from . import base as b
from . import carpinteria as K
from .pz_edif_comun import baranda, caja, col_quad, escalera, gris, losa, marco_xz

# ------------------------------------------------------------------ medidas
X0, X1 = 17.50, 19.90                                         # tablero: ancho libre 2,3 m
Z0, Z1 = 133.50, 148.20                                       # orilla de tierra y orilla del mar
COTA = 24.13
CANTO = .30
ESC = dict(ancho=2.0, huella=.30, meseta=1.45)                # escaleras hacia el oeste
RAMPA = dict(ancho=1.60, largo=12.2, meseta=1.65)             # rampas hacia el este, plegadas
MAMPARA = (11.6, 35.4, COTA + 2.90)                           # de x a x y altura de la mampara de la orilla de tierra
BLANCO, OXIDO, SUELO = '#e4e5df', '#8a5a3c', (1.02, .99, .93, 1)
RESERVA = set()


def _rampa(B, p, d, ancho, y0, y1, L, canto=.18):
    """Tablero inclinado de p (centro del pie) hacia d."""
    f = marco_xz(p, d, y0)
    a, h = ancho / 2, y1 - y0
    P = [f.p(0, 0, a), f.p(L, h, a), f.p(L, h, -a), f.p(0, 0, -a)]
    S = math.hypot(L, h)
    B.quad_uv('mp_hormigon', P, [(0, 0), (S, 0), (S, ancho), (0, ancho)], SUELO, 'lm')
    col_quad(B, P)
    Q = [f.p(0, -canto, -a), f.p(L, h - canto, -a), f.p(L, h - canto, a), f.p(0, -canto, a)]
    B.quad_uv('mp_metal_pintado', Q, [(0, 0), (S, 0), (S, ancho), (0, ancho)], gris(K.pint(BLANCO), .7), 'vc')
    col_quad(B, Q, 'metal')
    for s in (a, -a):
        R = [f.p(0, -canto, s), f.p(L, h - canto, s), f.p(L, h, s), f.p(0, 0, s)]
        B.quad_uv('mp_metal_pintado', R if s > 0 else R[::-1], [(0, 0), (S, 0), (S, canto), (0, canto)][:: 1 if s > 0 else -1], K.pint(BLANCO), 'vc')


def _bajos(B, ctx, p, d, ancho, y0, y1, L, canto):
    """Murete que cierra el hueco de debajo de un tramo hasta donde se cabe de pie. Sin él, quien se mete ahí queda acuñado entre el suelo y el techo
    inclinado, y el propio choque puede empujarlo a través del terreno."""
    f, a, m = marco_xz(p, d, y0), ancho / 2 - .02, (y1 - y0) / L
    bajo = lambda u: float(ctx.suelo(*f.p(u, 0, 0)[::2])) - y0  # noqa: E731
    techo = lambda u: m * u - canto  # noqa: E731
    fin = next((u / 20 for u in range(1, int(L * 20)) if techo(u / 20) - bajo(u / 20) >= 2.0), L)
    n = max(2, int(fin / 1.6 + .5))
    U = [canto / m + (fin - canto / m) * i / n for i in range(n + 1)]
    col = gris(SUELO, .92)
    for p_, q in zip(U, U[1:]):
        for s in (a, -a):
            uv = [(p_, bajo(p_) - .25), (q, bajo(q) - .25), (q, techo(q) + .01), (p_, techo(p_) + .01)]
            P = [f.p(u, v, s) for u, v in uv]
            B.quad_uv('mp_hormigon', P if s > 0 else P[::-1], uv if s > 0 else uv[::-1], col, 'lm')
            col_quad(B, P)
    v0, v1 = bajo(fin) - .25, techo(fin) + .01
    P = [f.p(fin, v0, a), f.p(fin, v0, -a), f.p(fin, v1, -a), f.p(fin, v1, a)]
    B.quad_uv('mp_hormigon', P, [(0, v0), (2 * a, v0), (2 * a, v1), (0, v1)], col, 'lm')
    col_quad(B, P)


def _pie(B, ctx, x, z, y, r=.11):
    """Pilar de tubo con su zapata: placa de anclaje, cartelas, pernos y el pie comido por el óxido; arriba, placa de cabeza."""
    g = float(ctx.suelo(x, z))
    blanco, roya = K.pint(BLANCO), K.pint('#7d4a30')
    h0 = g + .18
    B.cylinder('mp_metal_pintado', (x, h0, z), r, .16, 12, roya, 'vc', (False, False))
    B.cylinder('mp_metal_pintado', (x, h0 + .16, z), r, .34, 12, gris(K.pint('#b79a7c'), 1), 'vc', (False, False))
    B.cylinder('mp_metal_pintado', (x, h0 + .50, z), r, y - h0 - .50, 12, blanco, 'vc', (False, False))
    B.obox('mp_hormigon', (x, g - .3, z), (.62, .48, .62), 0, (1.02, .98, .90, 1), 'vc', 'frlkt')
    a = r + .13
    B.obox('mp_metal_pintado', (x, h0, z), (2 * a, .018, 2 * a), 0, roya, 'vc', 'frlkt')
    for k in range(4):
        u, w = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
        T = [(x + u * r * .96, h0 + .018, z + w * r * .96), (x + u * (a - .02), h0 + .018, z + w * (a - .02)), (x + u * r * .96, h0 + .17, z + w * r * .96)]
        for q in (T, T[::-1]):
            B.quad_uv('mp_metal_pintado', q, [(0, 0), (.12, 0), (0, .16)], roya, 'vc')
        u, w = ((1, 1), (-1, 1), (-1, -1), (1, -1))[k]
        B.cylinder('iron', (x + u * (a - .045), h0 + .018, z + w * (a - .045)), .015, .03, 6, (.22, .13, .09, .7), 'vc')
    B.obox('mp_metal_pintado', (x, y - .016, z), (2 * r + .10, .016, 2 * r + .10), 0, blanco, 'vc', 'frlkb')
    fr = marco_xz((x, z + r + .006), (1, 0), h0 + .5)
    K.calca(B, 'ovell_a', fr, 0, .05, 0, ancho=r * .95, alto=.34, fuerza=.9)
    B.collider_obox([x, g - .2, z], [.30, y - g + .2, .30], 0, 'metal')


def _pasamanos(B, linea, dentro, alto=1.0, bajo=.70):
    """Pasamanos redondo a dos alturas por el lado de dentro de la barandilla (dentro: ±1, a la izquierda o a la derecha de la línea) y placa atornillada
    al pie de cada montante. Solo se ve: el choque es el de la barandilla."""
    inox, blanco = (.56, .57, .57, .42), K.pint(BLANCO, .92)
    for p, q in zip(linea, linea[1:]):
        L = math.hypot(q[0] - p[0], q[2] - p[2])
        if L < .5:
            continue
        inc = (q[1] - p[1]) / L
        fr = marco_xz((p[0], p[2]), (q[0] - p[0], q[2] - p[2]), p[1])
        P = lambda u, v, w: fr.p(u, v + inc * u, w * dentro)  # noqa: E731, B023
        for v, r in ((alto - .06, .024), (bajo, .019)):
            B.tube('iron', [P(.05, v - .06, .035), P(.05, v, .085), P(L - .05, v, .085), P(L - .05, v - .06, .035)], r, seg=5, color=inox)
        n = max(1, int(L / 1.7 + .5))
        for i in range(n + 1):
            u = min(L - .09, max(.09, L * i / n))
            a, c = sorted((-.055 * dentro, .055 * dentro))
            B.box_frame('mp_metal_pintado', b.Frame(P(u, 0, 0), fr.U, fr.V, fr.W), -.065, .065, -.002, .012, a, c, blanco, 'vc', 'frlkt')
            if 0 < i < n:
                for v in (alto - .06, bajo):
                    B.tube('iron', [P(u, v - .05, .015), P(u, v - .045, .075), P(u, v - .015, .085)], .007, seg=4, color=inox)


def _cantoneras(B, p, d, ancho, y0, y1, n, huella):
    """Tira antideslizante en el borde de cada peldaño, más gastada por el centro."""
    f = marco_xz(p, d, y0)
    a, t = ancho / 2 - .06, (y1 - y0) / n
    for i in range(n):
        u, v = i * huella, (i + 1) * t + .003
        for w0, w1, k in ((-a, -.42, 1.0), (-.42, .42, 1.9), (.42, a, 1.0)):
            c = (.070 * k, .068 * k, .062 * k, .9)
            B.quad_uv('flat', [f.p(u + .015, v, w1), f.p(u + .065, v, w1), f.p(u + .065, v, w0), f.p(u + .015, v, w0)], [(0, 0), (.05, 0), (.05, 1), (0, 1)], c, 'vc')


def _tablero(B, ctx):
    """El piso: losas de hormigón prefabricado de 1,2 m con la junta abierta, canaleta a los lados, dos bandas de botones a los extremos y suciedad."""
    r = b.azar('tablero')
    nz = 12
    ez, x0, x1 = (Z1 - Z0) / nz, X0 + .13, X1 - .13
    for k in range(nz):
        for j in range(2):
            z0, z1 = Z0 + ez * k + .007, Z0 + ez * (k + 1) - .007
            u0, u1 = x0 + (x1 - x0) * j / 2 + .007, x0 + (x1 - x0) * (j + 1) / 2 - .007
            c, y = r.uniform(.84, 1.04), COTA - r.uniform(0, .004)
            tono = (SUELO[0] * c, SUELO[1] * c * r.uniform(.98, 1.0), SUELO[2] * c * r.uniform(.94, 1.0), 1)
            tac = k in (0, nz - 1)
            o = (r.uniform(0, 2), r.uniform(0, 2)) if not tac else (0, 0)
            B.quad_uv('mp_panot' if tac else 'mp_hormigon', [(u0, y, z1), (u1, y, z1), (u1, y, z0), (u0, y, z0)], [(u0 + o[0], -z1 + o[1]), (u1 + o[0], -z1 + o[1]), (u1 + o[0], -z0 + o[1]), (u0 + o[0], -z0 + o[1])],
                      (.80 * c, .72 * c, .46 * c, 1) if tac else tono, 'lm')
            for A in ([(u0, z1), (u1, z1)], [(u1, z0), (u0, z0)], [(u1, z1), (u1, z0)], [(u0, z0), (u0, z1)]):
                (a, e), (g, h) = A
                L = math.dist(*A)
                B.quad_uv('mp_hormigon', [(a, y - .05, e), (g, y - .05, h), (g, y, h), (a, y, e)], [(0, 0), (L, 0), (L, .05), (0, .05)], gris(tono, .55), 'vc')
    for x, s in ((X0 + .06, 1), (X1 - .06, -1)):               # canaleta y chapa de remate
        B.box('mp_metal_pintado', (x - .06, COTA - .05, Z0), (x + .06, COTA - .012, Z1), K.pint('#8f8b80'), 'vc', 't')
    for nom, n, f0 in (('burilles', 7, .8), ('xiclets', 12, .7), ('papers', 5, .9), ('taca', 5, .55), ('fulles', 5, .8), ('confeti', 5, .9), ('greix_b', 4, .5)):
        W, H = K.SG.CALCAS.medida(nom)
        for _ in range(n):
            e, g = r.uniform(.7, 1.0), r.uniform(0, 6.28)
            R = math.hypot(W, H) * e / 2
            x, z = r.uniform(X0 + min(1.0, R + .1), X1 - min(1.0, R + .1)), r.uniform(Z0 + R + .1, Z1 - R - .1)
            u0, v0, u1, v1 = K.SG.CALCAS.uv(nom)
            c, d = math.cos(g), math.sin(g)
            Q = [(x + a * c - h * d, COTA + .004, z - a * d - h * c) for a, h in ((-W * e / 2, -H * e / 2), (W * e / 2, -H * e / 2), (W * e / 2, H * e / 2), (-W * e / 2, H * e / 2))]
            if all(X0 + .08 < q[0] < X1 - .08 for q in Q):
                B.quad_uv('mp_calcas', Q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (1, 1, 1, f0), 'vc')


def _acero(B, ctx, blanco):
    """Lo que aguanta el tablero, que es lo que se ve desde abajo: dos vigas en I con rigidizadores, viguetas, arriostrado en cruz, bajante y canaleta de cables."""
    r = b.azar('acero')
    alto, y1 = .42, COTA - .16
    for x, s in ((X0 + .07, -1), (X1 - .07, 1)):
        B.obox('mp_metal_pintado', (x, y1 - alto, (Z0 + Z1) / 2), (.03, alto, Z1 - Z0), 0, blanco, 'lm', 'frlk')
        for v, g in ((y1 - alto - .022, .022), (y1 - .022, .022)):
            B.obox('mp_metal_pintado', (x, v, (Z0 + Z1) / 2), (.20, g, Z1 - Z0), 0, gris(blanco, .95), 'vc', 'frlkbt')
        for k in range(7):
            z = Z0 + .10 + k * (Z1 - Z0 - .2) / 6
            for l_ in (s, -s):
                B.obox('mp_metal_pintado', (x + l_ * .052, y1 - alto, z), (.075, alto - .022, .014), 0, blanco, 'vc', 'frlk')
            fr = marco_xz((x + s * .018, z + s * .16), (0, -s), y1 - alto)
            if r.random() < .8:
                K.calca(B, r.choice(('ovell_a', 'ovell_b')), fr, r.uniform(-.1, .1), .20, 0, fuerza=r.uniform(.7, 1.0))
            if r.random() < .6:
                K.calca(B, 'xorro_ampit', fr, .9, .26, 0, alto=.30, fuerza=r.uniform(.5, .9), espejo=r.random() < .5)
    for k in range(6):                                        # viguetas
        z = Z0 + .6 + k * (Z1 - Z0 - 1.2) / 5
        B.obox('mp_metal_pintado', ((X0 + X1) / 2, COTA - .36, z), (X1 - X0 - .28, .20, .08), 0, gris(blanco, .8), 'vc', 'fkb')
    y = COTA - .40                                            # cruces por debajo
    for k in range(5):
        z0, z1 = Z0 + .6 + k * (Z1 - Z0 - 1.2) / 5 + .05, Z0 + .6 + (k + 1) * (Z1 - Z0 - 1.2) / 5 - .05
        for a, c in (((X0 + .1, z0), (X1 - .1, z1)), ((X1 - .1, z0), (X0 + .1, z1))):
            B.tube('iron', [(a[0], y, a[1]), (c[0], y - .02, c[1])], .014, seg=4, color=(.40, .36, .32, .7))
    for z in (Z0 + .8, Z1 - .8):                              # travesaño y cruz de cada pórtico, por encima de las cabezas
        B.obox('mp_metal_pintado', ((X0 + X1) / 2, COTA - .80, z), (X1 - X0 - .3, .16, .12), 0, gris(blanco, .9), 'vc', 'frlkbt')
        for s in (1, -1):
            B.tube('iron', [(X0 + .34, COTA - (2.55 if s > 0 else .86), z + .02 * s), (X1 - .34, COTA - (.86 if s > 0 else 2.55), z + .02 * s)], .017, seg=5, color=(.62, .60, .55, .6))
    x, z = X0 + .25 - .21, Z0 + .8                            # bajante de pvc y tubo de la luz, por el pilar
    g = float(ctx.suelo(x, z))
    B.tube('plastic', [(X0 + .12, COTA - .18, z), (X0 + .12, COTA - .62, z), (x, COTA - .80, z), (x, g + .16, z), (x - .10, g + .05, z)], .040, seg=8, color=(.60, .60, .57, .5))
    x = X1 - .25 + .19
    B.tube('iron', [(x, COTA - .3, z), (x, g + 1.35, z)], .013, seg=5, color=(.45, .46, .46, .5))
    B.obox('plastic', (x + .02, g + 1.0, z), (.12, .36, .24), 0, (.52, .53, .52, .5), 'vc', 'frlktb')
    K.calca(B, 'adhesius', marco_xz((x + .083, z + .12), (0, -1), g + 1.0), .12, .20, 0, ancho=.20, alto=.14)


def _festivo(B, ctx, blanco):
    """La luz de la pasarela: dos farolas de brazo, y a cada lado un hilo de bombillas de la verbena sujeto a unos mástiles finos."""
    if not ctx.noche:
        return
    import fotometria as F
    Zs = [Z0 + .25, Z0 + 5.0, Z1 - 5.0, Z1 - .12]
    for x, s in ((X0 + .06, 1), (X1 - .06, -1)):
        for z in Zs:
            B.tube('iron', [(x, COTA - .05, z), (x, COTA + 2.62, z)], .019, seg=6, color=(.60, .60, .58, .5))
            B.obox('iron', (x, COTA + .9, z), (.07, .05, .07), 0, (.40, .40, .39, .6), 'vc', 'frlktb')
        for z0, z1 in zip(Zs, Zs[1:]):
            n = max(6, int((z1 - z0) / .55))
            P = [(x, COTA + 2.58 - .30 * 4 * t * (1 - t), z0 + (z1 - z0) * t) for t in (k / n for k in range(n + 1))]
            B.tube('flat', P, .006, seg=3, color=(.03, .03, .03, .9))
            for k in range(n):
                q = [(P[k][c] + P[k + 1][c]) / 2 for c in range(3)]
                B.cylinder('flat', (q[0], q[1] - .05, q[2]), .014, .05, 4, (.03, .03, .03, .8), 'vc', (False, False))
                B.cylinder('emit', (q[0], q[1] - .115, q[2]), .020, .07, 6, (1.0, .72, .34, .55), 'nb', (True, False), radius_top=.013)
                if k % 2 == 0:
                    F.bombilla(ctx, (q[0] + s * .02, q[1] - .09, q[2]), 190 if k % 4 == 0 else 150, 2300, brillo=k % 4 == 0)
    for z in (Z0 + 2.6, Z1 - 2.6):
        x = X0 + .06
        B.cylinder('mp_metal_pintado', (x, COTA, z), .045, 3.25, 10, blanco, 'vc', (False, True), radius_top=.032)
        B.obox('mp_metal_pintado', (x, COTA - .002, z), (.15, .016, .15), 0, blanco, 'vc', 'frlkt')
        B.tube('mp_metal_pintado', [(x, COTA + 3.18, z), (x + .30, COTA + 3.34, z), (x + .62, COTA + 3.36, z)], .022, seg=6, color=blanco)
        B.obox('mp_metal_pintado', (x + .86, COTA + 3.315, z), (.50, .07, .19), 0, K.pint('#6d7376'), 'vc', 'frlkt')
        B.obox('emit', (x + .86, COTA + 3.300, z), (.42, .014, .14), 0, (1.0, .80, .52, .40), 'nb', 'frlkb')
        F.farola(ctx, 'led_corta', (x + .86, COTA + 3.27, z), (1.0, 0.0), flujo=.45)


def _trastos(B, ctx):
    """Los dos bultos que dan cobertura arriba (mismo sitio, mismo tamaño y mismo choque): el armario de los cuadros de la obra y un palé de losas."""
    y = COTA
    r = b.azar('trastos')
    fr = marco_xz((X0 + .40, 139.2), (0, 1), y)
    c0, junta = K.pint('#77847d'), K.pint('#4b544f')
    caja(B, 'mp_metal_pintado', fr, -.6, .6, 0, 1.15, -.30, .30, c0, 'frltk', ctx=ctx, cubre='lr', sup='metal')
    B.box_frame('mp_metal_pintado', fr, -.63, .63, 1.15, 1.18, -.33, .33, K.pint('#8b968f'), 'vc', 'frltkb')
    for w, s in ((.30, 1), (-.30, -1)):                       # puertas por las dos caras largas
        f = fr.sub(0, 0, w) if s > 0 else b.Frame(fr.p(0, 0, w), tuple(-v for v in fr.U), fr.V, tuple(-v for v in fr.W))
        for u0, u1 in ((-.57, -.008), (.008, .57)):
            B.box_frame('mp_metal_pintado', f, u0, u1, .10, 1.10, .0, .014, c0, 'vc', 'frltb')
            for k in range(4):
                B.box_frame('flat', f, u0 + .12, u1 - .12, .86 + .05 * k, .875 + .05 * k, .0, .016, (.02, .022, .02, .9), 'vc', 'f')
        B.box_frame('iron', f, -.045, -.025, .52, .66, .014, .045, (.30, .30, .30, .5), 'vc', 'frltb')
        K.calca(B, 'adhesius', f, .30, .50, .0165, ancho=.26, alto=.17, giro=.05)
        K.calca(B, 'xorro_ampit', f, -.25, .40, .0165, alto=.55, ancho=.5, fuerza=.7)
        B.box_frame('flat', f, -.60, .60, .0, .07, .0, .010, (.05, .05, .05, .9), 'vc', 'f')
    fr = marco_xz((X1 - .42, 143.4), (0, 1), y)                # el palé
    B.collider_obox([round(q, 3) for q in fr.p(0, 0, 0)], [1.2, 1.0, .64], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'concrete')
    for k in 'lr':
        n = fr.U if k == 'r' else tuple(-v for v in fr.U)
        q = fr.p(.6 if k == 'r' else -.6, 0, 0)
        ctx.cover.append(dict(p=[round(q[0] + n[0] * .45, 2), round(q[1], 2), round(q[2] + n[2] * .45, 2)], n=[round(n[0], 3), 0.0, round(n[2], 3)], h=1.0))
    pino = (.80, .66, .48, 1)
    for w in (-.27, 0, .27):
        B.box_frame('mp_madera', fr, -.60, .60, .0, .022, w - .045, w + .045, pino, 'vc', 'frlkt')
        for u in (-.53, 0, .53):
            B.box_frame('mp_madera', fr, u - .06, u + .06, .022, .10, w - .045, w + .045, gris(pino, .85), 'vc', 'frlk')
    for k in range(6):
        u = -.545 + .218 * k
        B.box_frame('mp_madera', fr, u - .05, u + .05, .10, .122, -.32, .32, pino, 'vc', 'frlktb')
    for k in range(6):                                          # seis tongadas de losas, la última a medias
        for j, (u0, u1) in enumerate(((-.59, -.005), (.005, .59))):
            if k == 5 and j == 1:
                continue
            e, g, c = r.uniform(-.012, .012), r.uniform(-.012, .012), r.uniform(.86, 1.08)
            B.box_frame('mp_hormigon', fr, u0 + e, u1 + e, .124 + .145 * k, .124 + .145 * (k + 1) - .006, -.305 + g, .305 + g, (SUELO[0] * c, SUELO[1] * c, SUELO[2] * c, 1), 'vc', 'frlkt')
    for u in (-.30, .30):                                      # flejes
        h = .124 + .145 * (6 if u < 0 else 5)
        B.box_frame('plastic', fr, u - .008, u + .008, .10, h, -.322, .322, (.05, .09, .20, .5), 'vc', 'frlkt')


def _orilla(B, ctx, z, s):
    """Los accesos de una orilla. z: borde del tablero; s: hacia dónde crece la banda (+1: hacia el mar)."""
    an, hu, me = ESC['ancho'], ESC['huella'], ESC['meseta']
    zc = z + s * (an / 2 + .04)
    # escalera: baja hacia el oeste en dos tramos
    x_ = X0
    g = float(ctx.suelo(6.0, zc))
    n = int(math.ceil((COTA - g) / 2 / .172))
    L = hu * (n - 1)
    ym = (COTA + g) / 2
    xa, xm = x_ - L, x_ - L - me
    escalera(B, (xa, zc), (1, 0), an, ym, COTA, hu, 'mp_hormigon', SUELO, n=n)
    losa(B, [[(xm, zc - an / 2), (xa, zc - an / 2), (xa, zc + an / 2), (xm, zc + an / 2)]], ym, .18, col=SUELO)
    escalera(B, (xm - L, zc), (1, 0), an, g, ym, hu, 'mp_hormigon', SUELO, n=n)
    _bajos(B, ctx, (xm - L, zc), (1, 0), an, g, ym, L, .16)
    for w in (-an / 2, an / 2):
        baranda(B, [(xm - L, g, zc + w), (xm, ym, zc + w), (xa, ym, zc + w), (x_, COTA, zc + w)], 1.0, BLANCO, .17)
    for w in (-an / 2 + .2, an / 2 - .2):
        _pie(B, ctx, xa - .3, zc + w, ym - .18, .08), _pie(B, ctx, xa - me + .3, zc + w, ym - .18, .08)
    # rampa: sale del suelo junto al tablero, vuelve en la meseta del este y llega al tablero
    ra, LR, mr = RAMPA['ancho'], RAMPA['largo'], RAMPA['meseta']
    za, zb = z + s * (ra / 2 + .04), z + s * (1.5 * ra + .16)
    xp = X1 + .45
    gr = float(ctx.suelo(xp, zb))
    yr = gr + (COTA - gr) * .5
    _rampa(B, (xp, zb), (1, 0), ra, gr, yr, LR)
    _bajos(B, ctx, (xp, zb), (1, 0), ra, gr, yr, LR, .18)
    _rampa(B, (xp + LR, za), (-1, 0), ra, yr, COTA, LR + xp - X1)
    xe = xp + LR
    zz = sorted((za - s * ra / 2, zb + s * ra / 2))
    losa(B, [[(xe, zz[0]), (xe + mr, zz[0]), (xe + mr, zz[1]), (xe, zz[1])]], yr, .18, col=SUELO)
    fuera, entre, dentro = zb + s * ra / 2, (za + zb) / 2, za - s * ra / 2
    baranda(B, [(xp, gr, fuera), (xe, yr, fuera), (xe + mr, yr, fuera), (xe + mr, yr, dentro), (xe, yr, dentro), (X1, COTA, dentro)], 1.0, BLANCO, .17)
    baranda(B, [(xe, yr, entre - s * .05), (X1 + .02, COTA, entre - s * .05)], 1.0, BLANCO, .17)
    baranda(B, [(xp, gr, entre + s * .05), (xe, yr, entre + s * .05)], .95, BLANCO, .17)
    for x in (xe + .3, xe + mr - .3):
        for w in zz:
            _pie(B, ctx, x, w + (.25 if w == zz[0] else -.25), yr - .18, .08)
    _pie(B, ctx, xp + LR * .45, (za + zb) / 2, yr + .9, .08)
    # lo que se agarra y lo que se pisa
    for w in (-an / 2, an / 2):
        _pasamanos(B, [(xm - L, g, zc + w), (xm, ym, zc + w), (xa, ym, zc + w), (x_, COTA, zc + w)], -1 if w > 0 else 1)
    _cantoneras(B, (xa, zc), (1, 0), an, ym, COTA, n, hu)
    _cantoneras(B, (xm - L, zc), (1, 0), an, g, ym, n, hu)
    _pasamanos(B, [(xp, gr, fuera), (xe, yr, fuera), (xe + mr, yr, fuera), (xe + mr, yr, dentro), (xe, yr, dentro), (X1, COTA, dentro)], -1 if s > 0 else 1)
    return zc + s * an / 2, za + s * ra / 2


def _mural(B, ctx, f, piso, cima, xa, xe, blanco):
    """El mural de la cara de la avenida, que era un paño gris de veinticuatro metros: olas a bandas que bajan con la escalera y con la rampa, cuatro
    peces y un sol a medio borrar, pintados a rodillo sobre la chapa y ya comidos por el tiempo. De noche lo bañan dos proyectores."""
    r = b.azar('mural')
    n = int((xe - xa) / .80)
    X = [xa + (xe - xa) * i / n for i in range(n + 1)]
    base = lambda x: piso(x) - .25  # noqa: E731
    alto = lambda x: cima(x) - base(x)  # noqa: E731
    onda = lambda x, k: .10 * math.sin(x * .62 + k * 1.9) + .055 * math.sin(x * 1.35 + k * 2.7)  # noqa: E731
    capas = [(0.0, '#1f4e63'), (.17, '#2f7486'), (.33, '#57a19b'), (.47, '#e6dfc8'), (.52, '#c98a55'), (.63, None)]
    H = lambda x, j: base(x) + (0 if j == 0 else min(alto(x) - .10, max(.05 * j, alto(x) * capas[j][0] + onda(x, j) * min(1.0, alto(x) / 3))))  # noqa: E731
    w = -.034
    for j, (_, col) in enumerate(capas[:-1]):
        for x0, x1 in zip(X, X[1:]):
            c = K.pint(col, r.uniform(.88, 1.06) * (1 - .12 * (r.random() < .12)))
            P = [f.p(x0, H(x0, j), w), f.p(x1, H(x1, j), w), f.p(x1, H(x1, j + 1), w), f.p(x0, H(x0, j + 1), w)]
            B.quad_uv('louver', P[::-1], [(x0, H(x0, j)), (x1, H(x1, j)), (x1, H(x1, j + 1)), (x0, H(x0, j + 1))][::-1], c, 'vc')
    disco = lambda x, y, a, h, m=16: [(x + a * math.cos(2 * math.pi * k / m), y + h * math.sin(2 * math.pi * k / m)) for k in range(m)]  # noqa: E731

    def pinta(P, col, w_):
        for k in range(1, len(P) - 1):
            T = [P[0], P[k], P[k + 1]]
            if (T[1][0] - T[0][0]) * (T[2][1] - T[0][1]) - (T[1][1] - T[0][1]) * (T[2][0] - T[0][0]) > 0:
                T = T[::-1]
            B.quad_uv('louver', [f.p(x, y, w_) for x, y in T], T, col, 'vc')
    pinta(disco(22.4, COTA + 2.0, .55, .55, 20), K.pint('#d9a441', .95), w - .002)
    for x, y, e, s in ((14.4, COTA + .28, 1.0, 1), (17.6, COTA + .72, .72, 1), (20.6, COTA + .16, .86, -1), (12.6, None, .7, 1)):
        y = y if y else base(x) + alto(x) * .28
        crema = K.pint('#efe6cf', r.uniform(.86, .98))
        pinta(disco(x, y, .62 * e, .21 * e, 14), crema, w - .003)
        pinta([(x - s * .50 * e, y), (x - s * .92 * e, y + .24 * e), (x - s * .82 * e, y), (x - s * .92 * e, y - .24 * e)], crema, w - .003)
        pinta(disco(x + s * .40 * e, y + .05 * e, .035 * e, .035 * e, 8), K.pint('#22343c'), w - .005)
    for k in range(13):                                       # tapajuntas de la chapa, por fuera
        x = xa + .02 + (xe - xa - .04) * k / 12
        B.box_frame('mp_metal_pintado', f, x - .035, x + .035, base(x), cima(x), -.052, -.03, K.pint('#8d9996', r.uniform(.8, 1.0)), 'vc', 'blr')
    fn = b.Frame(f.p(0, 0, -.036), tuple(-v for v in f.U), f.V, tuple(-v for v in f.W))
    for k in range(9):
        x = xa + (xe - xa) * (k + r.uniform(.2, .8)) / 9
        K.calca(B, r.choice(('xorro_ampit', 'xorro_a', 'xorro_b')), fn, -x, cima(x) - .62, .004, alto=r.uniform(.6, 1.1), ancho=r.uniform(.5, .9), fuerza=r.uniform(.6, .95), espejo=r.random() < .5)
    if ctx.noche:
        import fotometria as F
        for x in (15.2, 21.0):
            y = cima(x)
            B.tube('mp_metal_pintado', [f.p(x, y - .30, -.05), f.p(x, y + .34, -.50), f.p(x, y + .42, -2.05)], .024, seg=6, color=blanco)
            B.tube('mp_metal_pintado', [f.p(x, y - .55, -.05), f.p(x, y + .36, -.95)], .014, seg=5, color=blanco)
            B.obox('mp_metal_pintado', f.p(x, y + .31, -2.14), (.40, .10, .24), 0, K.pint('#3c4244'), 'vc', 'frlktb')
            B.obox('emit', f.p(x, y + .30, -2.14), (.34, .012, .18), 0, (1.0, .84, .60, .55), 'nb', 'frlkb')
            F.foco(ctx, f.p(x, y + .26, -2.14), (f.W[0] * .85, -1.0, f.W[2] * .85), 2500, 3000, 118)
        # y dos bajo el tablero, hacia la explanada de la vía a un lado y a otro
        for x, z, s in ((X0 + .06, Z1 - .8, -1), (X1 - .06, Z0 + .8, 1)):
            y = COTA - .95
            B.obox('iron', (x + s * .10, y, z), (.20, .035, .05), 0, (.35, .35, .34, .6), 'vc', 'frlktb')
            B.obox('mp_metal_pintado', (x + s * .22, y - .10, z), (.12, .20, .30), 0, K.pint('#3c4244'), 'vc', 'frlktb')
            B.obox('emit', (x + s * .283, y - .085, z), (.012, .15, .25), 0, (1.0, .80, .52, .55), 'nb', 'frlk')
            F.foco(ctx, (x + s * .32, y, z), (s * 1.0, -.42, .18 * s), 6400, 2700, 96)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    blanco = K.pint(BLANCO)
    losa(B, [[(X0, Z0), (X1, Z0), (X1, Z1), (X0, Z1)]], COTA - .05, .11, col=gris(SUELO, .5))
    col_quad(B, [(X0, COTA, Z1), (X1, COTA, Z1), (X1, COTA, Z0), (X0, COTA, Z0)])
    _tablero(B, ctx)
    _acero(B, ctx, blanco)
    for z in (Z0 + .8, Z1 - .8):                              # dos pórticos
        for x in (X0 + .25, X1 - .25):
            _pie(B, ctx, x, z, COTA - .58, .15)
    e0, r0 = _orilla(B, ctx, Z0, 1)
    e1, r1 = _orilla(B, ctx, Z1, -1)
    baranda(B, [(X0 + .04, COTA, e0), (X0 + .04, COTA, e1)], 1.08, BLANCO, .17)
    baranda(B, [(X1 - .04, COTA, r0), (X1 - .04, COTA, r1)], 1.08, BLANCO, .17)
    baranda(B, [(X0, COTA, Z1 - .04), (X1, COTA, Z1 - .04)], 1.08, BLANCO, .17)
    _pasamanos(B, [(X0 + .04, COTA, e0), (X0 + .04, COTA, e1)], -1, 1.08)
    _pasamanos(B, [(X1 - .04, COTA, r0), (X1 - .04, COTA, r1)], 1, 1.08)
    _pasamanos(B, [(X0, COTA, Z1 - .04), (X1, COTA, Z1 - .04)], -1, 1.08)
    # mampara de la orilla de tierra: cierra la vista sobre la avenida desde lo alto (y al revés)
    xa, xe, top = MAMPARA
    n = int(math.ceil((COTA - float(ctx.suelo(6.0, Z0 + 1.04))) / 2 / .172))
    L = ESC['huella'] * (n - 1)
    ym = (COTA + float(ctx.suelo(6.0, Z0 + 1.04))) / 2
    LR = RAMPA['largo'] + .45
    yr = float(ctx.suelo(X1 + .45, Z0 + .16 + 1.5 * RAMPA['ancho'])) * .5 + COTA * .5
    piso = lambda x: yr if x > X1 + LR else ym if x < X0 - L else ym + (COTA - ym) * (x - X0 + L) / L if x < X0 else COTA if x < X1 else COTA + (yr - COTA) * (x - X1) / LR  # noqa: E731
    zm = Z0 - .06
    cima = lambda x: top if x < 25 else min(top, piso(min(x, X1 + LR)) + 2.35)  # noqa: E731  sobre la rampa baja con ella
    cortes = [xa, X0 - L, (X0 - L + X0) / 2, X0, X1, 22.5, 25.0, 28.8, X1 + LR, xe]
    f = marco_xz((0, zm), (1, 0), 0)
    for p, q in zip(cortes, cortes[1:]):
        for w, s in ((.03, 1), (-.03, -1)):
            P = [f.p(p, piso(p) - .25, w), f.p(q, piso(q) - .25, w), f.p(q, cima(q), w), f.p(p, cima(p), w)]
            uv = [(p, piso(p) - .25), (q, piso(q) - .25), (q, cima(q)), (p, cima(p))]
            B.quad_uv('louver', P[::s], uv[::s], K.pint('#9fb3b4'), 'lm')        # la chapa ondulada es metal puro y de noche sale negra
        col_quad(B, [f.p(p, piso(p) - .25, 0), f.p(q, piso(q) - .25, 0), f.p(q, cima(q), 0), f.p(p, cima(p), 0)], 'metal')
    B.box_frame('mp_metal_pintado', f, xa - .04, 25.04, top, top + .06, -.06, .06, blanco, 'vc', 'fktlr')
    for k in range(12):
        x = xa + (xe - xa) * k / 11
        B.box_frame('mp_metal_pintado', f, x - .04, x + .04, piso(x) - .3, cima(x), .03, .10, blanco, 'vc', 'frl')
    _mural(B, ctx, f, piso, cima, xa, xe, blanco)
    # dónde cubrirse arriba: un armario de la obra y un palé de losas, que dejan paso
    _trastos(B, ctx)
    _festivo(B, ctx, blanco)
    B.probes += [(18.7, COTA + 1.5, 137.0), (18.7, COTA + 1.5, 145.0), (12.0, 19.8, 141.0)]

