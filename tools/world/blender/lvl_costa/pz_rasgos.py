"""Rasgos que hacen reconocible la plaza y pequeños arreglos del terreno de juego.

  POSTES      tendido eléctrico de poste de hormigón sobre la avenida, la plaza y Espenyals
  GUIRNALDAS  hilos de bombillas entre los puestos y de acera a acera
  SEMAFOROS, BRAZOS (farolas inclinadas de doble brazo) en las bocas de la plaza, corazón de corten con su aparcabicis, pinos de la vía
  LUCES       las del barranco y la vía, cada una con su motivo: foco de obra, bombillas de la senda y claro de luna
  TOPES       cuerpos invisibles: sitios altos a los que se trepaba y desde los que se dominaba media plaza
  MAR         el agua desde la orilla hasta donde empieza la del fondo pintado, y las dos torres que enmarcan el eje desde la pasarela
  PARCHES     suelo de seguridad bajo las rendijas entre módulos
"""
import math

import numpy as np

from . import base as b
from . import carpinteria as K
from . import pz_feria

HORMIGON, HIERRO = (1.25, 1.2, 1.1, 1), (.40, .41, .42, .5)
# líneas de postes (x, z); el tendido va de uno al siguiente
POSTES = [
    [(58.6, -40.2), (28.2, -21.6), (27.9, -5.0), (27.9, 28.6), (27.1, 57.4), (27.4, 81.6), (27.6, 106.6)],
    [(28.2, -21.6), (-4.6, -31.6), (-15.8, -34.0), (-24.6, -44.6), (-27.4, -64.8)],
    [(-15.8, -34.0), (-36.4, -16.2), (-55.2, -.8), (-72.0, 13.4)],
]
ALTO = 8.0
# hilos de bombillas: (x0, z0, alto0, x1, z1, alto1, bombillas)
GUIRNALDAS = []
MASTILES = [(10.6, -6.6), (27.4, -7.4), (10.4, 9.6), (27.2, 10.2), (10.4, 27.6), (27.4, 27.0), (10.6, 47.4), (27.2, 47.6)]
SEMAFOROS = [(12.0, -21.4, math.pi), (28.4, -23.6, math.pi), (-21.6, -39.4, -2.2), (63.6, -46.0, 1.6), (11.2, 33.2, 0.0), (27.0, 48.4, math.pi)]
BRAZOS = [(9.0, -23.4, .35), (31.4, -24.6, -.35), (-23.9, -42.8, 1.1), (-28.6, -71.4, 1.6), (61.2, -47.2, -1.3)]                  # (x, z, rumbo hacia la calzada)
CORAZON = (-22.6, -50.4, 1.25)
PINOS = [(-46.4, 139.8, 1, .95), (-8.6, 142.4, 2, .9), (27.0, 142.6, 1, .85), (66.4, 141.8, 2, 1.0), (84.8, 142.6, 1, .9), (-55.8, 139.4, 2, 1.0)]
TOPES = [(14.0, 25.75, -90.0, 9.0, 5.0, 7.0, 0.0, 'cúpula de la Esfera')]
TORRES = []       # (x, z, plantas, giro, color): vacío, tapaban el mar justo al final del paseo
PARCHES = [(20.0, -126.5), (21.1, -126.0), (21.1, -124.0), (36.0, 60.4), (36.7, 69.6), (-12.7, -22.6)]


def _poste(B, ctx, x, z, giro):
    y = float(ctx.suelo(x, z))
    fr = b.Frame((x, y, z), (math.cos(giro), 0.0, -math.sin(giro)), (0.0, 1.0, 0.0), (math.sin(giro), 0.0, math.cos(giro)))
    B.cylinder('mp_hormigon', (x, y - .3, z), .15, ALTO + .3, 8, HORMIGON, 'lm', (False, True), radius_top=.10)
    B.box_frame('iron', fr, -.62, .62, ALTO - .55, ALTO - .47, -.05, .05, HIERRO, 'vc', 'frlktb')
    for u in (-.55, .55):
        B.cylinder('flat', fr.p(u, ALTO - .47, 0), .035, .13, 6, (.55, .60, .56, .25), 'vc', (False, True))
    B.collider_obox([x, y - .3, z], [.28, ALTO, .28], giro, 'concrete')
    return [fr.p(u, ALTO - .36, 0) for u in (-.55, .55)]


def _hilo(B, p, q, comba, r=.011, n=9, color=(.02, .02, .02, .7)):
    P = [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n - 4 * comba * (k / n) * (1 - k / n), p[2] + (q[2] - p[2]) * k / n) for k in range(n + 1)]
    B.tube('plastic', P, r, seg=3, color=color, mode='vc')
    return P


def tendido(B, ctx):
    hechos = {}
    for L in POSTES:
        for i, p in enumerate(L):
            if p not in hechos:
                a, c = L[max(0, i - 1)], L[min(len(L) - 1, i + 1)]
                hechos[p] = _poste(B, ctx, *p, math.atan2(-(c[1] - a[1]), c[0] - a[0]) + math.pi / 2)
        for p, q in zip(L, L[1:]):
            A, C = hechos[p], hechos[q]
            if math.dist(A[0], C[0]) + math.dist(A[1], C[1]) > math.dist(A[0], C[1]) + math.dist(A[1], C[0]):
                C = C[::-1]
            for a, c in zip(A, C):
                _hilo(B, a, c, math.dist(p, q) * .018)
    return len(hechos)


def guirnaldas(B, ctx, hilos):
    for k, (x0, z0, h0, x1, z1, h1, n) in enumerate(hilos):
        p, q = (x0, float(ctx.suelo(x0, z0)) + h0, z0), (x1, float(ctx.suelo(x1, z1)) + h1, z1)
        P = _hilo(B, p, q, math.dist(p, q) * .045, .008, 8)
        m = len(P) - 1
        for j in range(n):
            t = (j + .5) / n * m
            i, f = min(int(t), m - 1), t - min(int(t), m - 1)
            o = [P[i][c] + (P[i + 1][c] - P[i][c]) * f for c in range(3)]
            pz_feria.colgante(B, o, .05, (1.0, .74, .36, .55) if ctx.noche else None)
        if ctx.noche and k % 2 == 0:
            o = P[m // 2]
            ctx.luz(o[0], o[1] - .3, o[2], color=(1.0, .70, .38), intensidad=14 if n < 10 else 24, radio=9 if n < 10 else 13)


def _feria():
    """Hilos en zigzag sobre la calle sur y a lo largo de la calle norte; las medidas son las de datos.eje."""
    from . import datos as D
    out = []
    for k in range(9):
        s = -26.0 + 6.0 * k
        a, c = D.eje(s, -7.9), D.eje(s + 3.0, -13.0)
        out.append((*a, 3.05, *c, 3.05, 7))
        a = D.eje(s + 6.0, -7.9)
        out.append((*c, 3.05, *a, 3.05, 7))
    for s in (5.0, 13.0, 21.0):
        out.append((*D.eje(s, 16.2), 3.05, *D.eje(s + 7.0, 16.2), 3.05, 9))
    M = MASTILES
    return out + [(*M[i], 5.0, *M[i + 1], 5.0, 17) for i in range(0, len(M), 2)] + [(*M[i], 5.0, *M[i + 3], 5.0, 20) for i in range(0, len(M) - 2, 4)]


def semaforo(B, ctx, x, z, g):
    y = float(ctx.suelo(x, z))
    fr = b.Frame((x, y, z), (math.cos(g), 0.0, -math.sin(g)), (0.0, 1.0, 0.0), (math.sin(g), 0.0, math.cos(g)))
    verde = K.pint('#2f4a3c')
    B.cylinder('mp_metal_pintado', (x, y - .1, z), .055, 2.5, 8, verde, 'vc')
    B.box_frame('mp_metal_pintado', fr, -.15, .15, 2.35, 3.25, -.12, .12, verde, 'vc', 'frlktb')
    B.box_frame('mp_metal_pintado', fr, -.12, .12, 1.35, 1.85, -.20, -.02, verde, 'vc', 'frlktb')            # el de peatones, mira al otro lado
    for k, c in enumerate(((1.0, .08, .04), (1.0, .55, .08), (.10, .9, .45))):
        v = 3.08 - .29 * k
        luce = k == 1
        q = fr.p(0, v, .125)
        B.cylinder('emit' if luce and ctx.noche else 'flat', q, .085, .012, 10, (*c, .7) if luce and ctx.noche else (*(j * .12 for j in c), .3), 'nb' if luce and ctx.noche else 'vc', (False, True), axis=fr.W)
        B.box_frame('plastic', fr, -.10, .10, v + .085, v + .10, .12, .28, (.03, .03, .03, .8), 'vc', 'frlktb')
    B.collider_obox([x, y - .1, z], [.16, 3.3, .16], g, 'metal')


def brazo(B, ctx, x, z, g):
    """Farola alta de fuste inclinado con dos brazos, uno a la calzada y otro más corto a la acera."""
    y = float(ctx.suelo(x, z))
    fr = b.Frame((x, y, z), (math.cos(g), 0.0, -math.sin(g)), (0.0, 1.0, 0.0), (math.sin(g), 0.0, math.cos(g)))
    col = K.pint('#8f9698')
    K.tubo(B, fr, [(0, -.2, 0), (0, 4.4, .38), (0, 9.0, .78)], .075, col, 8, 'mp_metal_pintado')
    B.box_frame('mp_metal_pintado', fr, -.16, .16, -.1, .75, -.14, .18, col, 'vc', 'frlkt')
    for v, w, tipo, k in ((8.7, 2.5, 'led', .20), (6.2, -1.15, 'led_corta', .15)):
        w0 = v / 9.0 * .78
        K.tubo(B, fr, [(0, v - .25, w0 - .02), (0, v + .05, w0 + (w - w0) * .5), (0, v + .12, w)], .04, col, 6, 'mp_metal_pintado')
        s = 1 if w > 0 else -1
        B.box_frame('mp_metal_pintado', fr, -k * .7, k * .7, v + .04, v + .14, min(w, w + s * .62), max(w, w + s * .62), col, 'vc', 'frlkt')
        B.box_frame('emit' if ctx.noche else 'flat', fr, -k * .55, k * .55, v + .025, v + .045, min(w + s * .08, w + s * .56), max(w + s * .08, w + s * .56), (1.0, .93, .82, .9) if ctx.noche else (.8, .8, .78, .3), 'nb' if ctx.noche else 'vc', 'b')
        if ctx.noche:
            import fotometria as F
            F.farola(ctx, tipo, tuple(fr.p(0, v - .02, w + s * .3)), (fr.W[0] * s, fr.W[2] * s))
    B.collider_obox([x, y - .2, z], [.24, 2.6, .30], g, 'metal')


def corazon(B, ctx, x, z, g):
    """Corazón de acero cortén de dos metros, plantado en la acera, y el aparcabicis de al lado."""
    y = float(ctx.suelo(x, z))
    fr = b.Frame((x, y, z), (math.cos(g), 0.0, -math.sin(g)), (0.0, 1.0, 0.0), (math.sin(g), 0.0, math.cos(g)))
    ox = (.34, .115, .040, .85)
    n = 26
    P = []
    for k in range(n):
        t = math.tau * k / n
        P.append((.066 * 16 * math.sin(t) ** 3, 1.42 + .066 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
    c = (0.0, 1.40)
    for w, s in ((.09, 1), (-.09, -1)):
        for p, q in zip(P, P[1:] + P[:1]):
            T = [fr.p(*c, w), fr.p(*q, w), fr.p(*p, w)]
            B.poly('mp_metal_pintado', T if s > 0 else T[::-1], ox, 'vc', frame=fr)
    for p, q in zip(P, P[1:] + P[:1]):
        T = [fr.p(*p, .09), fr.p(*q, .09), fr.p(*q, -.09), fr.p(*p, -.09)]
        B.quad_uv('mp_metal_pintado', T, [(0, 0), (.2, 0), (.2, .18), (0, .18)], (.24, .085, .03, .85), 'vc')
    B.box_frame('mp_hormigon', fr, -.55, .55, -.2, .34, -.32, .32, HORMIGON, 'lm', 'frlkt')
    B.collider_obox([x, y - .2, z], [1.1, .54, .64], g, 'concrete', shoot=True)
    B.collider_obox([x, y + .3, z], [1.7, 1.9, .24], g, 'metal', shoot=True)
    for s in (1, -1):
        ctx.cobertura(x + fr.W[0] * .8 * s, z + fr.W[2] * .8 * s, fr.W[0] * s, fr.W[2] * s, 1.6)
    for k in range(5):                                        # aparcabicis: cinco arcos de tubo
        u = 1.9 + .62 * k
        g0 = float(ctx.suelo(*[fr.p(u, 0, 0)[j] for j in (0, 2)])) - y
        A = [(u, g0 - .1, -.36), (u, g0 + .62, -.36), (u, g0 + .76, -.24), (u, g0 + .76, .24), (u, g0 + .62, .36), (u, g0 - .1, .36)]
        K.tubo(B, fr, A, .024, (.52, .53, .54, .3), 6, 'iron')
    q = fr.p(1.9 + .62 * 2, 0, 0)
    B.collider_obox([q[0], y - .1, q[2]], [2.55, .86, .74], g, 'metal')
    if ctx.noche:
        import fotometria as F
        F.foco(ctx, tuple(fr.p(0, .12, 1.5)), (-fr.W[0] * .8, .9, -fr.W[2] * .8), 1500, 2700, 70)


def luces(B, ctx):
    if not ctx.noche:
        return
    import fotometria as F
    S = lambda x, z: float(ctx.suelo(x, z))  # noqa: E731
    # foco de obra sobre trípode en la boca de la vía: alumbra el dique de gaviones y la salida del barranco
    for x, z, dx, dz in ((-60.6, 121.4, -.75, -.55), (-61.6, 107.2, -.8, .1)):
        y = S(x, z)
        for t in (0.0, 2.09, 4.19):
            B.tube('iron', [(x + .55 * math.cos(t), y - .05, z + .55 * math.sin(t)), (x, y + 1.5, z)], .02, seg=4, color=HIERRO, mode='vc')
        B.tube('iron', [(x, y + 1.4, z), (x, y + 2.7, z)], .025, seg=5, color=HIERRO, mode='vc')
        g = math.atan2(dx, dz)
        B.obox('emit', (x + dx * .1, y + 2.55, z + dz * .1), (.42, .26, .06), g, (1.0, .93, .80, 1.0), 'nb', 'f')
        B.obox('mp_metal_pintado', (x, y + 2.52, z), (.48, .32, .12), g, K.pint('#c9a02c'), 'vc', 'rlktb')
        F.foco(ctx, (x + dx * .3, y + 2.7, z + dz * .3), (dx, -.30, dz), 9500, 3600, 105, True)
        B.collider_obox([x, y, z], [.5, 1.6, .5], g, 'metal')
    # bombillas colgadas de los pinos por la senda que baja del patio
    H = [(-60.6, 97.0, 3.2), (-66.6, 95.2, 3.4), (-72.8, 91.8, 3.6), (-77.6, 85.6, 3.6), (-79.0, 77.4, 3.4), (-76.0, 69.6, 3.4), (-72.4, 61.6, 3.2), (-69.4, 53.6, 3.2)]
    for (x0, z0, h0), (x1, z1, h1) in zip(H, H[1:]):
        P = _hilo(B, (x0, S(x0, z0) + h0, z0), (x1, S(x1, z1) + h1, z1), .5, .008, 6)
        for k in (1, 3, 5):
            pz_feria.colgante(B, P[k], .055, (1.0, .74, .36, .8))
        F.bombilla(ctx, (P[3][0], P[3][1] - .15, P[3][2]), 620.0, 2400)
    # relleno azul: el claro de luna que se cuela entre las copas; una luz ancha y alta en vez de subir la noche entera
    for x, z, k in ((-73.0, 62.0, 1.0), (-76.0, 84.0, 1.15), (-75.0, 106.0, 1.15), (-70.0, 124.0, 1.0)):
        ctx.luz(x, S(x, z) + 9.0, z, color=(.42, .58, 1.0), intensidad=150 * k, radio=34)


def topes(B, ctx):
    for x, y, z, L, h, f, g, que in TOPES:
        if que:
            B.collider_obox([x, y, z], [L, h, f], g, 'metal')


def mar(B, ctx):
    """Lámina de agua a cota cero, de la orilla a kilómetro y medio (el fondo pintado solo baja dos grados), y dos torres inventadas a pie de playa."""
    zs = [268.0, 300.0, 350.0, 430.0, 560.0, 780.0, 1080.0, 1500.0]
    for k, (z0, z1) in enumerate(zip(zs, zs[1:])):
        t = k / (len(zs) - 2)
        c = (.016 + .010 * t, .036 + .016 * t, .050 + .024 * t, .34 - .10 * t)
        for x0, x1 in ((-1300.0, -500.0), (-500.0, -120.0), (-120.0, 160.0), (160.0, 540.0), (540.0, 1300.0)):
            B.quad_uv('flat', [(x0, 0.0, z0), (x0, 0.0, z1), (x1, 0.0, z1), (x1, 0.0, z0)], [(0, 0), (0, 1), (1, 1), (1, 0)], c, 'nb')
    from . import entorno as E
    for x, z, n, a, color in TORRES:
        y = float(np.interp(z, [240.0, 262.0, 275.0], [5.0, 3.0, 1.2]))
        alto, L, F = 3.4 + 2.9 * n, 6.2, 5.0
        fr = b.Frame((x, y - 2.0, z), (math.cos(a), 0.0, -math.sin(a)), (0.0, 1.0, 0.0), (math.sin(a), 0.0, math.cos(a)))
        tin = K.enf(color)
        B.box_frame('mp_enfoscado', fr, -L, L, 0, alto + 2.9, -F, F, tin, 'nb', 'flrkt')
        B.box_frame('mp_enfoscado', fr, -1.8, 1.8, alto + 2.9, alto + 5.4, -2.0, 2.0, tin, 'nb', 'flrkt')
        r = b.azar('torre', round(x), round(z))
        # la cara que mira al mapa (−z): balcones corridos, y las dos de los lados con una fila de ventanas
        at = b.Frame(fr.O, tuple(-v for v in fr.U), fr.V, tuple(-v for v in fr.W))
        lados = [(b.Frame(fr.O, tuple(-v * s for v in fr.W), fr.V, tuple(v * s for v in fr.U)), L, (-2.4, 1.2)) for s in (1, -1)]
        for i in range(n):
            v = 5.4 + 2.9 * i
            B.box_frame('mp_enfoscado', at, -L + .3, L - .3, v - .35, v + .75, F, F + 1.2, tin, 'nb', 'flrtb')
            for g, w, us in ((at, F, (-5.0, -2.2, .9, 3.6)), *((q, w_, u_) for q, w_, u_ in lados)):
                for u in us:
                    on = ctx.noche and r.random() < .28
                    E._q(B, 'emit' if on else 'flat', g, u, v + .1, u + 1.4, v + 1.9, w + .04, E._luz_casa(r) if on else (.05, .055, .06, .3), 'nb')


def parches(B, ctx):
    for x, z in PARCHES:
        y = float(ctx.suelo(x, z)) - .035
        q = [(x - .7, y, z - .7), (x - .7, y, z + .7), (x + .7, y, z + .7), (x + .7, y, z - .7)]
        q = [(p[0], float(ctx.suelo(p[0], p[2])) - .035, p[2]) for p in q]
        B.quad_uv('mp_hormigon', q, [(0, 0), (0, 1.4), (1.4, 1.4), (1.4, 0)], (.55, .53, .5, 1), 'vc')
        b.col_tris(B, q, [(0, 1, 2), (0, 2, 3)], 'concrete')


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    t0 = B.tri_count
    n = tendido(B, ctx)
    for x, z in MASTILES:
        y = float(ctx.suelo(x, z))
        B.tube('iron', [(x, y - .1, z), (x, y + 5.05, z)], .045, seg=6, color=HIERRO, mode='vc')
        B.collider_obox([x, y - .1, z], [.12, 5.0, .12], 0, 'metal')
    H = GUIRNALDAS + _feria()
    guirnaldas(B, ctx, H)
    for q in SEMAFOROS:
        semaforo(B, ctx, *q)
    for q in BRAZOS:
        brazo(B, ctx, *q)
    corazon(B, ctx, *CORAZON)
    for x, z, k, e in PINOS:
        if ctx.prop(f'mp_pino_0{k}', x, z, x * .7, dy=-.05, escala=e):
            ctx.prop('mp_pino_peana', x, z, x * .7, escala=e)
            ctx.cobertura(x + .6, z + .2, 1, 0, 1.6)
    luces(B, ctx)
    topes(B, ctx)
    parches(B, ctx)
    mar(B, ctx)
    for p in ctx.props:                                        # dos pinos de fuera del trozo acabado que quedaban en el aire
        if any(abs(p['pos'][0] - x) < .1 and abs(p['pos'][2] - z) < .1 for x, z in ((53.0, -106.0), (-44.0, 114.0))) and str(p.get('id', '')).startswith('mp_pino_0'):
            p['pos'][1] = round(p['pos'][1] - .20, 3)
    ctx.props[:] = [p for p in ctx.props if not (p.get('id') == 'mp_adelfa' and math.hypot(p['pos'][0] - 30.08, p['pos'][2] - 111.71) < .3)]      # la que se metía por la reja, en mitad del paso
    print(f'[rasgos] {n} postes, {len(H)} hilos de bombillas, {len(SEMAFOROS)} semáforos, {len(BRAZOS)} farolas de doble brazo; {B.tri_count - t0} triángulos')
