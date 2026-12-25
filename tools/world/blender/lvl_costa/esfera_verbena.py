"""La verbena del paseo rosado: tarima con telón, dos puestos cerrados, guirnaldas de bombillas y banderines.

Coordenadas del paseo (datos.eje): s a lo largo, t de través; t = 10,85 … 15,25 es el pavimento rosado y crece hacia la Esfera. La tarima y
los puestos van al fondo (t > 13) y dejan libre un paso de 1,7 m por delante, más el canto de losa. Lo llama esfera.construir.
"""
import math
import os
import sys

from lvl import geo
from lvl.geo import Frame, v_add, v_cross, v_mul, v_norm, v_sub

from . import datos as D
from . import esfera_piezas as p
from .base import hexa

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')))
import papel_esfera  # noqa: E402

MM, LISO = 'mp_metal_pintado', 'plastic'
FRENTE = (-D.ROSADO[1], D.ROSADO[0])                      # hacia el aparcamiento central (−t)
GANCHO, VANO, FLECHA, NB = 3.50, 4.0, .34, 9              # de tools/blender/env/costa_mobiliario.py
COLORES = ('#c4473a', '#e3b04b', '#2f7f93', '#efe3c8', '#5c7a4d')


def tinte(c, mat):
    from .esfera import tinte as t
    return t(c, mat)


def marco(s, t, y):
    x, z = D.eje(s, t)
    return Frame.facade(FRENTE[0], FRENTE[1], (x, y, z))


def _lona(B, fr, puntos, col, uv0=(0, 0), modo='vc'):
    """Paño de lona: rejilla de puntos (u, v, w). COLOR_0.a = 0: no le da ninguna lámpara por detrás."""
    n, m = len(puntos), len(puntos[0])
    P, U = [], []
    lu = [0.0]
    for j in range(1, m):
        lu.append(lu[-1] + math.dist(puntos[0][j], puntos[0][j - 1]))
    lv = [0.0]
    for i in range(1, n):
        lv.append(lv[-1] + math.dist(puntos[i][0], puntos[i - 1][0]))
    for i in range(n):
        for j in range(m):
            P.append(fr.p(*puntos[i][j]))
            U.append((uv0[0] + lu[j], uv0[1] + lv[i]))
    F = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(m - 1)]
    color = [(*(c if hasattr(c, '__len__') else col)[:3], 0.0) for c in (col if hasattr(col[0], '__len__') else [col] * (n * m))]
    p.emite(B, 'mp_lona', P, F, U, color, modo, True)


# ------------------------------------------------------------------------------------------------ tarima
def tarima(B, ctx, cota, s0, t0):
    """4,00 × 2,60 m y 45 cm de alto: cuatro tableros sobre bastidor de aluminio, faldón plisado, tres peldaños, telón y dos altavoces."""
    A, F_, H = 4.0, 2.6, .45
    esquinas = [D.eje(s0 + a * A / 2, t0 + b * F_ / 2) for a in (-1, 1) for b in (-1, 1)]
    y0 = max(float(cota(*q)) for q in esquinas) + H
    f = marco(s0, t0, y0)                                  # u a la derecha mirando desde el público, w hacia el público, v = 0 en el tablero
    suelo = lambda u, w: float(cota(*[f.p(u, 0, w)[i] for i in (0, 2)])) - y0  # noqa: E731
    negro, alu = tinte('#4a3b2e', 'mp_madera'), tinte('#83888a', MM)
    for i in range(4):
        u0, u1 = -A / 2 + (i % 2) * 2.0 + .003, -A / 2 + (i % 2) * 2.0 + 1.997
        w0, w1 = (-F_ / 2 + .003, -.003) if i < 2 else (.003, F_ / 2 - .003)
        k = 1 + .07 * math.sin(i * 2.1)
        p.bloque(B, 'mp_madera', f, u0 + .032, u1 - .032, -.02, 0, w0 + .032, w1 - .032, .002, tuple(c * k for c in negro[:3]) + (1,), 'lm', 'blrkf', origen=(i * .83, i * .31))
        for a, b, c, d in ((u0, u1, w0, w0 + .030), (u0, u1, w1 - .030, w1), (u0, u0 + .030, w0 + .03, w1 - .03), (u1 - .030, u1, w0 + .03, w1 - .03)):
            p.bloque(B, MM, f, a, b, -.095, .001, c, d, .003, alu, sin='b')
        for a, c in ((u0 + .06, w0 + .06), (u1 - .06, w0 + .06), (u0 + .06, w1 - .06), (u1 - .06, w1 - .06)):
            g = suelo(a, c)
            p.tubo(B, MM, f.p(a, g + .01, c), f.p(a, -.09, c), .024, 6, alu, False)
            p.disco(B, 'iron', f.p(a, g, c), (0, 1, 0), [(.045, 0), (.045, .008), (.018, .014)], 8, (.05, .05, .05, 1), tapa=False)
    # faldón plisado por delante y por los lados
    from random import Random
    r = Random(6)
    tela = hexa('#7c2f2b')
    for a, b, eje_ in ((-A / 2 - .012, A / 2 + .012, 'f'), (-F_ / 2, F_ / 2 + .012, 'l'), (-F_ / 2, F_ / 2 + .012, 'r')):
        n = int((b - a) / .055)
        filas = []
        for v in (0, 1):
            fila = []
            for i in range(n + 1):
                x = a + (b - a) * i / n
                h = (.012 if v else .022) * (1 if i % 2 else -.2) + (0 if v else r.uniform(-.006, .010))
                q = {'f': (x, 0, F_ / 2 + .008 + h), 'l': (-A / 2 - .008 - h, 0, x), 'r': (A / 2 + .008 + h, 0, x)}[eje_]
                fila.append((q[0], -.012 if v else suelo(q[0], q[2]) + .022 + r.uniform(0, .008), q[2]))
            filas.append(fila)
        col = [tuple(c * (1.0 if i % 2 else .66) * (.80 if v == 0 else 1) for c in tela[:3]) + (0,) for v in (0, 1) for i in range(n + 1)]
        _lona(B, f, filas, col)
    # peldaños, a la izquierda del público
    for i in range(2):
        g = suelo(-A / 2 - .30 - .28 * (1 - i), .55)
        v1 = -H * (2 - i) / 3 + (g + H) * (2 - i) / 3
        u1 = -A / 2 - .035 - .29 * (1 - i)
        p.bloque(B, 'mp_madera', f, u1 - .29, u1, v1 - .028, v1, .10, 1.10, .005, negro, 'lm', 'b')
        for w in (.13, 1.07):
            p.bloque(B, 'mp_madera', f, u1 - .28, u1 - .005, suelo(u1 - .1, w) - .02, v1 - .028, w - .014, w + .014, .003, negro, sin='bt')
        B.collider_obox(f.p(u1 - .145, suelo(u1, .6) - .05, .60), (.29, v1 - suelo(u1, .6) + .05, 1.0), math.atan2(f.W[0], f.W[2]), 'wood')
    # bastidor del telón: dos pies, travesaño, y barandilla detrás
    w = -F_ / 2 + .06
    alto = 2.35
    for u in (-A / 2 + .06, A / 2 - .06):
        p.tubo(B, MM, f.p(u, 0, w), f.p(u, alto + .06, w), .024, 8, alu)
        p.tubo(B, MM, f.p(u, .02, w + .62), f.p(u, 1.0, w + .02), .016, 6, alu, False)
        p.disco(B, 'iron', f.p(u, 0, w), (0, 1, 0), [(.07, 0), (.07, .010), (.03, .016)], 8, (.06, .06, .06, 1), tapa=False)
    for v in (.50, 1.02, alto):
        p.tubo(B, MM, f.p(-A / 2 + .06, v, w), f.p(A / 2 - .06, v, w), .021 if v > 2 else .017, 8, alu)
    B.collider_obox(f.p(0, .05, w), (A - .1, 1.0, .05), math.atan2(f.W[0], f.W[2]), 'metal')
    # telón de franjas anchas, colgado con ojales: hace panza entre un ojal y otro
    crema, mar = hexa('#e9dcc0'), hexa('#2d6377')
    nf, sub = 10, 4
    n = nf * sub
    filas = []
    for i in range(7):
        t = i / 6
        fila = []
        for j in range(n + 1):
            x = -A / 2 + .10 + (A - .20) * j / n
            ojal = abs(math.sin(math.pi * j / sub))
            fila.append((x, .06 + (alto - .10) * t - .035 * ojal * t ** 6, w + .085 + (.030 * math.sin(j * .9 + 1.3 * math.sin(i * .7)) + .02 * math.sin(j * .31 + i)) * (1 - .75 * t)))
        filas.append(fila)
    for k in range(nf):
        _lona(B, f, [q[k * sub:(k + 1) * sub + 1] for q in filas], crema if k % 2 else mar, (k * .37, 0))
    for j in range(nf + 1):
        q = filas[-1][j * sub]
        B.tube('plastic', [f.p(q[0], q[1] - .02, q[2] + .004), f.p(q[0] + .008, alto + .022, w + .016), f.p(q[0], alto + .022, w - .015), f.p(q[0] - .008, q[1] - .02, q[2] - .006)], .0035, 4, (.75, .74, .70, .6))
    # altavoces en su trípode, micrófono de pie y rollo de cable
    for u, g in ((-A / 2 + .42, .35), (A / 2 - .42, -.35)):
        q = f.sub(u, 0, F_ / 2 - .42)
        c, s = math.cos(g), math.sin(g)
        q = Frame(q.O, v_add(v_mul(f.U, c), v_mul(f.W, -s)), f.V, v_add(v_mul(f.W, c), v_mul(f.U, s)))
        neg, reja = (.022, .023, .025, .55), (.035, .036, .038, .62)
        for k in range(3):
            a = k * 2 * math.pi / 3 + .5
            p.tubo(B, 'iron', q.p(.42 * math.cos(a), .008, .42 * math.sin(a)), q.p(.03 * math.cos(a), .52, .03 * math.sin(a)), .011, 6, (.04, .04, .04, 1))
        p.tubo(B, 'iron', q.p(0, .30, 0), q.p(0, 1.02, 0), .0175, 8, (.04, .04, .04, 1))
        p.bloque(B, LISO, q, -.18, .18, 1.0, 1.60, -.17, .15, .022, neg)
        p.bloque(B, LISO, q, -.160, .160, 1.03, 1.57, .148, .163, .006, reja, sin='k')
        for v, r_ in ((1.19, .125), (1.46, .062)):
            p.disco(B, LISO, q.p(0, v, .163), q.W, [(r_, 0), (r_ * .97, .002), (r_ * .90, -.006), (r_ * .42, -.020), (r_ * .30, -.012), (.001, -.006)], 14, (.016, .016, .017, .4), suave=True, tapa=False)
        B.collider_obox(q.p(0, 0, 0), (.36, 1.60, .34), math.atan2(q.W[0], q.W[2]), 'wood')
        B.tube('plastic', [q.p(.05, 1.06, -.165), q.p(.08, .8, -.20), q.p(.05, .35, -.12), q.p(.10, .02, -.18), q.p(.25 if g < 0 else -.25, .008, -.5)], .005, 5, (.02, .02, .02, .6))
    b = (.20, 0, .35)
    p.disco(B, 'iron', f.p(*b), (0, 1, 0), [(.125, 0), (.125, .008), (.10, .016), (.02, .022)], 14, (.04, .04, .04, 1), tapa=False)
    p.tubo(B, 'iron', f.p(b[0], .02, b[2]), f.p(b[0], 1.38, b[2]), .009, 6, (.10, .10, .10, 1))
    m0, m1 = f.p(b[0], 1.36, b[2]), f.p(b[0], 1.50, b[2] - .11)
    d = v_norm(v_sub(m1, m0))
    p.disco(B, LISO, m0, d, [(.010, 0), (.013, .02), (.017, .13), (.024, .135), (.026, .155), (.020, .175), (.008, .184)], 10, (.03, .03, .032, .4), suave=True)
    B.tube('plastic', [f.p(.85 + .13 * math.cos(a) * (1 - .01 * i), .007 + .0013 * i, .15 + .13 * math.sin(a) * (1 - .01 * i)) for i, a in ((i, i * .52) for i in range(38))], .005, 4, (.02, .02, .02, .6))
    ya = math.atan2(f.W[0], f.W[2])
    c = f.p(0, 0, 0)
    base = min(float(cota(*q)) for q in esquinas)
    B.collider_obox((c[0], base - .1, c[2]), (A, y0 - base + .1, F_), ya, 'wood')
    ctx.cobertura(f.p(0, 0, F_ / 2 + .4)[0], f.p(0, 0, F_ / 2 + .4)[2], f.W[0], f.W[2], .45)
    return f


# ------------------------------------------------------------------------------------------------ puestos
def puesto(B, ctx, cota, s0, t0, k, cuerpo, marcos, franja):
    """Caseta de chapa de 2,40 × 1,60 m con la persiana echada, el mostrador plegado, toldo recogido y rótulo inventado."""
    A, F_, V0, V1 = 2.40, 1.60, .14, 2.64
    esq = [D.eje(s0 + a * A / 2, t0 + b * F_ / 2) for a in (-1, 1) for b in (-1, 1)]
    y0 = sum(float(cota(*q)) for q in esq) / 4
    f = marco(s0, t0, y0)
    suelo = lambda u, w: float(cota(*[f.p(u, 0, w)[i] for i in (0, 2)])) - y0  # noqa: E731
    cu, ma, gris = tinte(cuerpo, MM), tinte(marcos, MM), tinte('#8b8f90', MM)
    a, w = A / 2, F_ / 2
    # gatos con su taco de madera
    for u in (-a + .16, a - .16):
        for x in (-w + .16, w - .16):
            g = suelo(u, x)
            p.bloque(B, 'mp_madera', f, u - .11, u + .11, g - .02, g + .035, x - .08, x + .08, .005, (.75, .72, .66, 1), sin='b')
            p.tubo(B, 'iron', f.p(u, g + .03, x), f.p(u, V0, x), .022, 6, (.10, .10, .10, 1), False)
            p.disco(B, 'iron', f.p(u, g + .035, x), (0, 1, 0), [(.055, 0), (.055, .008), (.03, .012)], 8, (.10, .10, .10, 1), tapa=False)
    p.bloque(B, MM, f, -a, a, V0, V0 + .10, -w, w, .006, gris, 'lm')                                          # bastidor
    # paredes: paneles con su junta remachada
    for i, (fr, largo) in enumerate(((Frame.facade(f.U[0], f.U[2], f.p(a - .03, 0, 0)), F_), (Frame.facade(-f.U[0], -f.U[2], f.p(-a + .03, 0, 0)), F_), (Frame.facade(-f.W[0], -f.W[2], f.p(0, 0, -w + .03)), A))):
        n = 2 if largo < 2 else 3
        for j in range(n):
            u0 = -largo / 2 + .06 + (largo - .12) * j / n
            u1 = u0 + (largo - .12) / n
            p.bloque(B, MM, fr, u0 + .003, u1 - .003, V0 + .10, V1 - .10, -.02, .0, .004, tuple(c * (1 + .04 * math.sin(i * 3 + j * 2)) for c in cu[:3]) + (1,), 'lm', 'bk', origen=(i * .7 + j * .2, 0))
        B.quad_uv(MM, [fr.p(-largo / 2 + .05, V0 + .10, -.014), fr.p(largo / 2 - .05, V0 + .10, -.014), fr.p(largo / 2 - .05, V1 - .10, -.014), fr.p(-largo / 2 + .05, V1 - .10, -.014)], [(0, 0), (largo, 0), (largo, 2), (0, 2)], tuple(c * .3 for c in cu[:3]) + (1,), 'vc')   # detrás de las juntas
        if i == 0:                                                                                                   # puerta de servicio, con bisagras y candado
            p.bloque(B, MM, fr, -.62, .08, V0 + .16, 2.05, 0, .022, .006, cu, 'lm', 'k', origen=(.4, .3))
            for v in (.55, 1.72):
                p.bloque(B, 'iron', fr, -.655, -.56, v, v + .05, .02, .032, .003, (.12, .12, .12, 1), sin='k')
            p.bloque(B, 'iron', fr, .02, .15, 1.16, 1.20, .02, .034, .003, (.30, .30, .30, 1), sin='k')
            p.bloque(B, 'iron', fr, .075, .125, 1.095, 1.155, .030, .052, .006, (.55, .42, .14, 1), sin='k')
            B.tube('iron', [fr.p(x, v, .042) for x, v in ((.085, 1.15), (.085, 1.185), (.10, 1.20), (.115, 1.185), (.115, 1.15))], .004, 5, (.5, .5, .5, 1))
        else:                                                                                                        # rejilla de ventilación
            u = 0 if i == 1 else .62
            p.bloque(B, MM, fr, u - .19, u + .19, 1.86, 2.12, 0, .012, .004, gris, sin='k')
            for j in range(6):
                v = 1.885 + .038 * j
                B.quad_uv(LISO, [fr.p(u - .165, v, .014), fr.p(u + .165, v, .014), fr.p(u + .165, v + .026, .028), fr.p(u - .165, v + .026, .028)], [(0, 0), (.3, 0), (.3, .03), (0, .03)], (.20, .21, .21, .6), 'vc')
                B.quad_uv(LISO, [fr.p(u - .165, v + .026, .028), fr.p(u + .165, v + .026, .028), fr.p(u + .165, v + .031, .013), fr.p(u - .165, v + .031, .013)], [(0, 0), (.3, 0), (.3, .02), (0, .02)], (.05, .05, .05, .8), 'vc')
    for u in (-a, a - .06):                                                                                          # pilares de las esquinas
        for x in (-w, w - .06):
            p.bloque(B, MM, f, u, u + .06, V0 + .10, V1 - .10, x, x + .06, .008, ma, sin='bt')
    # frente: peto, mostrador plegado y persiana
    p.bloque(B, MM, f, -a + .06, a - .06, V0 + .10, 1.02, w - .05, w - .02, .004, cu, 'lm', 'bk')
    p.bloque(B, 'mp_madera', f, -a + .16, a - .16, .60, 1.00, w - .016, w + .012, .006, tinte('#a7825a', 'mp_madera'), 'lm', 'k', origen=(k * .9, .4))           # tablero abatido
    for u in (-.80, 0, .80):
        p.bloque(B, 'iron', f, u - .045, u + .045, .985, 1.035, w - .01, w + .020, .003, (.25, .25, .25, 1), sin='k')
    p.bloque(B, MM, f, -a + .06, a - .06, 1.02, 1.07, w - .06, w + .0, .006, ma, sin='k')
    per = tinte('#a8aba8', MM)
    n = 12
    h = (2.02 - 1.07) / n
    for i in range(n):                                                                                               # lamas de 8 cm con su canto
        v = 1.07 + h * i
        o = i * .31
        x0, x1 = -a + .085, a - .085
        for (va, wa), (vb, wb), m in (((v, w - .052), (v + .010, w - .036), 'vc'), ((v + .010, w - .036), (v + h - .012, w - .040), 'lm'), ((v + h - .012, w - .040), (v + h, w - .052), 'vc')):
            B.quad_uv(MM, [f.p(x0, va, wa), f.p(x1, va, wa), f.p(x1, vb, wb), f.p(x0, vb, wb)], [(x0 + o, va), (x1 + o, va), (x1 + o, vb), (x0 + o, vb)], tuple(c * (1 + .05 * math.sin(i * 5.1 + k)) for c in per[:3]) + (1,), m)
    for u in (-a + .06, a - .085):
        p.bloque(B, MM, f, u, u + .025, 1.07, 2.02, w - .06, w - .015, .004, gris, sin='kbt')
    p.bloque(B, 'iron', f, -.06, .06, 1.075, 1.105, w - .04, w - .018, .004, (.35, .35, .35, 1), sin='k')
    # rótulo y tejadillo
    p.bloque(B, MM, f, -a + .06, a - .06, 2.02, V1 - .10, w - .06, w - .025, .004, ma, 'lm', 'k')
    x0, y0_, x1, y1 = papel_esfera.uv(f'puesto{k}', 4)
    al = .335
    B.quad_uv('mp_esfera_papel', [f.p(-1.12, 2.022, w - .0225), f.p(1.12, 2.022, w - .0225), f.p(1.12, 2.022 + al, w - .0225), f.p(-1.12, 2.022 + al, w - .0225)], [(x0, y0_), (x1, y0_), (x1, y1), (x0, y1)], (1, 1, 1, .62), 'lm')
    p.bloque(B, MM, f, -a - .06, a + .06, V1 - .10, V1 - .03, -w - .06, w + .12, .010, ma, 'lm')
    n = 12                                                                                                           # chapa ondulada con caída hacia atrás
    P, C, U, N = [], [], [], 48
    for i in range(N + 1):
        x = -a - .08 + (A + .16) * i / N
        d = .011 * math.cos(math.pi * i / 2)
        P += [f.p(x, V1 - .03 + d + .012, -w - .10), f.p(x, V1 + .055 + d, w + .16)]
        U += [(x, 0), (x, 1.86)]
        if i:
            C.append((2 * i - 2, 2 * i, 2 * i + 1, 2 * i - 1))
    if geo.poly_normal([P[q] for q in C[0]])[1] < 0:
        C = [c[::-1] for c in C]
    p.emite(B, MM, P, C, U, tinte('#b9bbb6', MM), 'lm', True)
    p.emite(B, MM, [v_add(q, (0, -.003, 0)) for q in P], [c[::-1] for c in C], U, gris, 'vc', True)
    for h in (0, 1):                                                                                                 # canto de la chapa, por detrás y por delante
        T = [P[2 * i + h] for i in range(N + 1)]
        T = T if h else T[::-1]
        p.emite(B, MM, T + [v_add(q, (0, -.003, 0)) for q in T], [(N + 1 + i, N + 2 + i, i + 1, i) for i in range(N)], [(.04 * i, 0) for i in range(N + 1)] + [(.04 * i, .003) for i in range(N + 1)], gris, 'vc', False)
    for i, g in ((0, 1), (N, -1)):
        q = [P[2 * i], P[2 * i + 1], v_add(P[2 * i + 1], (0, -.003, 0)), v_add(P[2 * i], (0, -.003, 0))]
        q = q if (geo.poly_normal(q)[0] * f.U[0] + geo.poly_normal(q)[2] * f.U[2] < 0) == (g > 0) else q[::-1]
        B.quad_uv(MM, q, [(0, 0), (1.8, 0), (1.8, .003), (0, .003)], gris, 'vc')
    # toldo recogido contra el alero: rollo de lona a franjas y su faldón de picos
    ca, cb = hexa(franja), hexa('#ece2cc')
    n = 12
    R = .052
    for i in range(n):
        u0, u1 = -a + .02 + (A - .04) * i / n, -a + .02 + (A - .04) * (i + 1) / n
        col = ca if i % 2 else cb
        filas = []
        for j in range(8):
            g = math.radians(100 - 40 * j)
            filas.append([(u0, 2.445 + R * math.sin(g), w + .072 + R * math.cos(g)), (u1, 2.445 + R * math.sin(g), w + .072 + R * math.cos(g))])
        _lona(B, f, filas, col, (i * .21, 0))
        v = 2.475
        um = (u0 + u1) / 2
        o = .010 * math.sin(i * 1.7 + k)
        q = [f.p(u0, v + .03, w + .122), f.p(u0, v - .09, w + .128 + o), f.p(um, v - .15, w + .132 + o), f.p(u1, v - .09, w + .128 + o), f.p(u1, v + .03, w + .122)]
        p.emite(B, 'mp_lona', q, [(0, 1, 2, 3, 4)] if geo.poly_normal(q)[0] * f.W[0] + geo.poly_normal(q)[2] * f.W[2] > 0 else [(4, 3, 2, 1, 0)], [(0, .2), (0, .06), (.1, 0), (.2, .06), (.2, .2)], (*col[:3], 0.0), 'vc', False)
    p.tubo(B, MM, f.p(-a - .02, 2.445, w + .072), f.p(a + .02, 2.445, w + .072), .016, 8, gris)
    for u in (-a + .035, a - .035):                                                                                  # brazos plegados
        p.tubo(B, 'iron', f.p(u, 2.43, w + .07), f.p(u, 1.72, w + .035), .010, 6, (.20, .20, .20, 1), False)
        p.bloque(B, 'iron', f, u - .02, u + .02, 1.67, 1.76, w - .002, w + .045, .004, (.15, .15, .15, 1), sin='k')
    # toma de luz: cable que baja por el pilar de atrás
    B.tube('plastic', [f.p(a + .012, 2.2, -w + .10), f.p(a + .012, .5, -w + .10), f.p(a + .03, .12, -w + .08), f.p(a + .10, suelo(a + .1, -w) + .008, -w - .02), f.p(a + .5, suelo(a + .5, -w - .2) + .008, -w - .25)], .007, 5, (.03, .03, .03, .6))
    ya = math.atan2(f.W[0], f.W[2])
    c = f.p(0, 0, 0)
    B.collider_obox((c[0], y0 - .1, c[2]), (A, V1 + .13, F_), ya, 'metal')
    B.collider_obox(f.p(0, V1 - .1, .03), (A + .12, .16, F_ + .2), ya, 'metal')
    for u in (-a - .45, a + .45):
        q = f.p(u, 0, 0)
        ctx.cobertura(q[0], q[2], f.U[0] * (1 if u > 0 else -1), f.U[2] * (1 if u > 0 else -1), 1.9)
    q = f.p(0, 0, w + .45)
    ctx.cobertura(q[0], q[2], f.W[0], f.W[2], 1.9)


# ------------------------------------------------------------------------------------------------ guirnaldas
def guirnalda(B, ctx, a, b, luz):
    """Tramo del kit entre dos ganchos (x, y, z): se escala a la distancia y se inclina con el desnivel."""
    dx, dy, dz = v_sub(b, a)
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    h = math.hypot(dx, dz)
    esc = L / VANO
    u = (dx / h, dz / h)
    yaw = math.atan2(-u[1], u[0])                                            # eje x de la pieza a lo largo del vano
    c = tuple((p_ + q) / 2 for p_, q in zip(a, b))
    up = v_norm((-u[0] * dy / h, 1.0, -u[1] * dy / h))
    if not ctx.prop('mp_guirnalda', c[0], c[2], yaw, y=c[1], escala=esc, up=[round(v, 4) for v in up]):
        B.tube('plastic', p.cuerda(a, b, FLECHA * esc, 14), .005, 4, (.02, .02, .02, .6))
    if luz:
        import fotometria as F
        d = v_norm((dx, dy, dz))
        for i in range(NB):
            x = -VANO / 2 + VANO * (i + .5) / NB
            y = -FLECHA * (1 - (2 * x / VANO) ** 2) - .092
            F.bombilla(ctx, tuple(c[k] + d[k] * x * esc + up[k] * y * esc for k in range(3)))


def banderines(B, a, b, flecha, semilla=0, luz=0.0):
    """Cuerda con triángulos de tela de cinco colores."""
    q = p.cuerda(a, b, flecha, 16)
    B.tube('plastic', q, .0025, 3, (.78, .75, .68, .7))
    L = math.dist(a, b)
    n = int(L / .27)
    lado = v_norm((b[0] - a[0], 0, b[2] - a[2]))
    nor = (lado[2], 0, -lado[0])
    for i in range(n):
        t = (i + .5) / n
        c = v_add(a, v_mul(v_sub(b, a), t))
        y = c[1] - 4 * flecha * t * (1 - t)
        g = 4 * flecha * (2 * t - 1) / L
        v = .10 * math.sin(i * 2.7 + semilla)
        P = [(c[0] - lado[0] * .10, y - .10 * g - .002, c[2] - lado[2] * .10), (c[0] + lado[0] * .10, y + .10 * g - .002, c[2] + lado[2] * .10), (c[0] + nor[0] * v, y - .245, c[2] + nor[2] * v)]
        p.emite(B, 'mp_lona', P, [(0, 2, 1)], [(0, .25), (.2, .25), (.1, 0)], (*hexa(COLORES[(i * 2 + semilla) % 5])[:3], luz), 'vc', False)


def construir(B, ctx):
    cota = getattr(ctx, 'cota', None) or ctx.suelo
    c_ = lambda x, z: float(cota(x, z))  # noqa: E731
    tarima(B, ctx, c_, -28.3, 13.95)
    puesto(B, ctx, c_, -23.45, 14.40, 0, '#d9cdb4', '#a83a30', '#b5392f')
    puesto(B, ctx, c_, -19.45, 14.40, 1, '#c9d2cf', '#1f4e6b', '#2b6a86')
    postes = {}
    for i, s in enumerate((-30.05, -25.35, -21.45, -17.75, -14.30, -7.45)):
        for fila, t in ((0, 11.08), (1, 15.42)):
            if i == 3 and fila:
                continue
            x, z = D.eje(s, t)
            y = c_(x, z)
            if not ctx.prop('mp_poste_guirnalda', x, z, i * 1.9 + fila, y=y - .004):
                p.tubo(B, 'mp_madera', (x, y, z), (x, y + 3.6, z), .042, 8, (1, 1, 1, 1))
            postes[i, fila] = (x, y + GANCHO, z)
    tramos = [((0, 0), (0, 1)), ((1, 0), (1, 1)), ((2, 0), (2, 1)), ((0, 0), (1, 0)), ((1, 0), (2, 0)), ((2, 0), (3, 0)), ((0, 1), (1, 1))]
    tramos += [((3, 0), (4, 0)), ((4, 0), (4, 1)), ((5, 0), (5, 1)), ((4, 0), (5, 1)), ((4, 1), (5, 0))]        # las dos de las mesas, en aspa
    for a, b in tramos:
        guirnalda(B, ctx, postes[a], postes[b], ctx.noche)
    baja = lambda q: (q[0], q[1] - .16, q[2])  # noqa: E731
    for k, (a, b) in enumerate((((0, 1), (1, 0)), ((1, 1), (0, 0)), ((1, 1), (2, 0)), ((2, 1), (3, 0)), ((4, 0), (5, 0)), ((4, 1), (5, 1)))):
        banderines(B, baja(postes[a]), baja(postes[b]), .42, k, .13 if ctx.noche else 0.0)      # de noche, las bombillas de al lado los traspasan
