"""El paseo que baja al mar al otro lado de la vía, que es lo que se ve desde la pasarela, y el detalle de las dos aceras de la avenida del Mar.

  paseo       pavimento a franjas, farolas, bombillas de lado a lado, palmeras, bancos y las dos parcelas cerradas con murete, seto y cancela
  bloques     los dos edificios de apartamentos del paseo: balcones con vida, toldos, ventanas con habitación y bajos encendidos
  mirador     la terraza del final: baranda blanca, quiosco encendido, pérgola con mesas
  barcas      luces de pesca en el horizonte, con su reflejo
  carretera   farolas y coches de la calle de la costa

Todo cae fuera de la zona de juego (z > 148,5): nada choca ni añade coberturas. Medidas en metros, arriba.
"""
import math

import numpy as np

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import datos as D
from . import juego as J
from . import pz_edif_comun as C
from . import pz_paleta as P
from . import pz_viste as V
from .pz_tapias import farolito

# ------------------------------------------------------------------ medidas
REF = '7019201CF2471N_part'
RESERVA = {REF + k for k in '1234'}
XO, XE = 7.75, 26.95                                          # las dos lindes del paseo
FO, FE = 11.0, 23.7                                           # filas de farolas
Z0, PASO, VANOS = 164.0, 5.25, 8                              # primera franja, cada cuánto y cuántos vanos
ZF = Z0 + PASO * VANOS                                        # donde empieza el mirador
MIRADOR = (-3.0, ZF, 37.0, 214.0)
BLANCO = '#e6e3da'
OESTE = [(-20.7, 171.9), (-28.1, 160.0), (-26.2, 157.1), (3.7, 158.9), (7.3, 162.6), (7.7, 164.0), (7.5, 203.3), (6.6, 204.9), (5.5, 205.4), (1.3, 202.3), (-12.7, 183.5)]
ESTE = [(26.9, 200.2), (27.7, 164.7), (31.6, 161.2), (41.3, 161.8), (45.3, 166.5), (44.8, 170.1), (43.8, 184.6), (43.3, 190.8), (40.9, 196.5), (38.0, 203.4), (34.4, 206.1), (29.7, 206.0), (27.5, 203.9)]
# el suelo de todo esto lo pone este módulo: el terreno se recorta (si no, asoma por debajo en manchas negras)
HUECO = [(-28.1, 160.0), (-26.2, 156.95), (3.7, 158.8), (31.6, 161.2), (41.3, 161.8), (45.3, 166.5), (44.8, 170.1), (43.8, 184.6), (43.3, 190.8), (41.6, 195.3), (-3.9, 195.3), (-12.7, 183.5), (-20.7, 171.9)]
ZONAS_SUELO = [dict(id='paseo del mar', anillo=HUECO)]
CANCELAS = [('o', 176.0, 2.6), ('e', 178.2, 2.6)]             # (lado, z, ancho)
LUZ_CASA = 2700


def _corona(x, z):
    """La cota de la malla gruesa de alrededor (entorno._alrededor: nudos cada 25 m), que pasada la z 196 sube por encima del relieve fino."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    i = np.floor(x / 25.0)
    a, t = i * 25.0, x / 25.0 - i
    return D.terreno(a, z) * (1 - t) + D.terreno(a + 25.0, z) * t


def piso(x, z):
    """Cota del pavimento del paseo; escalar o vector."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    cerca = D.altura(x, np.minimum(z, 195.2)) + .004
    lejos = np.maximum(D.terreno(x, np.maximum(z, 196.0)), _corona(x, np.maximum(z, 196.0))) + .10
    t = np.clip((z - 184.0) / 9.0, 0, 1)
    y = cerca * (1 - t) + np.maximum(lejos, cerca) * t
    return float(y) if y.ndim == 0 else y


def _cota_mirador():
    x = np.linspace(MIRADOR[0], MIRADOR[2], 30)
    z = np.linspace(ZF, MIRADOR[3], 8)
    X, Z = np.meshgrid(x, z)
    return round(float(max(np.max(np.maximum(D.terreno(X, Z), _corona(X, Z))) + .06, piso(17.0, ZF) + .30)), 2)


# ------------------------------------------------------------------------------------------------ suelo
def _onda(z):
    """El dibujo del paseo: una ola de losa oscura ribeteada de claro que baja serpenteando hasta el mirador. Bordes de las cinco tiras a la altura z."""
    x = 17.35 + 2.7 * math.sin((z - Z0) * 2 * math.pi / (PASO * 4)) * min(1.0, (z - Z0) / 4 + .25)
    a = .75 + .30 * math.sin((z - Z0) * 2 * math.pi / (PASO * 4) + 1.2)
    return (x - a - .26, x - a, x + a, x + a + .26)


def _bordes(z):
    return (XO, FO - .75, FO - .45, *_onda(z), FE + .45, FE + .75, XE)


def _pavimento(B):
    """Franjas a lo largo (losa clara en medio con la ola, adoquín a los lados) cortadas cada cinco metros por una cinta blanca: marcan la perspectiva hacia el mar."""
    clara, rosa, cinta, raya, ola, rib = (.80, .75, .67, 1), (.80, .72, .67, 1), (1.75, 1.70, 1.58, 1), (1.35, 1.28, 1.18, 1), (.20, .27, .33, 1), (1.45, 1.40, 1.30, 1)
    TIRAS = (('mp_rosada', rosa), ('mp_hormigon', raya), ('mp_losa', clara), ('mp_losa', rib), ('mp_losa', ola), ('mp_losa', rib), ('mp_losa', clara), ('mp_hormigon', raya), ('mp_rosada', rosa))
    filas = []
    for k in range(VANOS):
        z = Z0 + PASO * k
        filas += [(z, z + .5, True)] + [(z + .5 + (PASO - .5) * i / 5, z + .5 + (PASO - .5) * (i + 1) / 5, False) for i in range(5)]
    for z0, z1, blanca in filas:
        X, Y = _bordes(z0), _bordes(z1)
        for k in range(len(X) - 1):
            mat, col = TIRAS[k]
            if blanca and k not in (3, 4, 5):
                mat, col = 'mp_hormigon', cinta
            P_ = [(X[k], z0), (Y[k], z1), (Y[k + 1], z1), (X[k + 1], z0)]
            B.quad_uv(mat, [(x, piso(x, z), z) for x, z in P_], [(x, -z) for x, z in P_], col, 'lm')
    frente = [q for q in _corta_z(HUECO, 157.0, Z0) if XO - 4.2 < q[0] < 31.7]
    frente = _parte(sorted(frente), cierra=False)
    fuera = [(x, z - .10) for x, z in frente]
    X = _bordes(Z0)
    r = fuera + [(x, Z0) for x in (XE, X[7], X[6], X[3], X[2], XO)]
    b.tapa(B, 'mp_losa', [r if b.area(r) > 0 else r[::-1]], piso, clara, 'lm', paso=3.0)
    for p, q in zip(fuera, fuera[1:]):                         # canto del borde, para que no se vea el hueco de debajo
        y0, y1 = piso(*p), piso(*q)
        B.quad_uv('mp_losa', [(q[0], y1 - .08, q[1]), (p[0], y0 - .08, p[1]), (p[0], y0, p[1]), (q[0], y1, q[1])], [(q[0], 0), (p[0], 0), (p[0], .08), (q[0], .08)], clara, 'vc')


def _corta_z(ring, z0, z1):
    return [q for q in ring if z0 <= q[1] <= z1]


def _parte(ring, paso=2.0, cierra=True):
    """El contorno con puntos cada dos metros, para que siga el relieve igual que el terreno de al lado."""
    out = []
    for p, q in zip(ring, ring[1:] + ring[:1] if cierra else ring[1:]):
        n = max(1, int(math.dist(p, q) / paso + .5))
        out += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n)]
    return out if cierra else out + [ring[-1]]


def _suelo_a_trozos(B, mat, ring, col, paso=3.0):
    r = _parte(ring)
    b.tapa(B, mat, [r if b.area(r) > 0 else r[::-1]], piso, col, 'lm', paso=paso)


def _cesped(B, ring, lado):
    """La parcela entera: césped, con una acera de losa pegada a la casa."""
    r = [q for q in ring]
    mat, col = P.cesped(.70, .90)
    _suelo_a_trozos(B, mat, r, (*(v * .85 for v in col[:3]), col[3]), 5.0)
    del lado


# ------------------------------------------------------------------------------------------------ cierre de las parcelas
def _murete(B, eje, alto=.62, col='#e9e3d4'):
    b.murete(B, eje, lambda x, z: piso(x, z), alto, .30, 'mp_enfoscado', vuelo=.03, canto=.06, tinte=K.enf(col), tinte_tapa=(1.75, 1.70, 1.60, 1), colision=None, paso=5.0)


def _seto(ctx, eje, dentro, clave):
    """Adelfas y seto por detrás del murete."""
    r = b.azar('paseo seto', clave)
    for p, q in zip(eje, eje[1:]):
        L = math.dist(p, q)
        n = int(L / 1.9)
        for i in range(n):
            t = (i + .5) / n
            x, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            e = (dentro[0] - x, dentro[1] - z)
            d = math.hypot(*e)
            x, z = x + e[0] / d * .95, z + e[1] / d * .95
            if r.random() < .42:
                ctx.prop('mp_adelfa', x, z, r.uniform(0, 6.28), y=piso(x, z) - .05, escala=r.uniform(.55, .85))
            else:
                ctx.prop('mp_seto_1m', x, z, r.uniform(0, 6.28), y=piso(x, z) - .05, escala=r.uniform(.85, 1.1))


def _cancela(B, ctx, lado, zc, an):
    x = XO - .05 if lado == 'o' else XE + .30
    s = 1 if lado == 'o' else -1
    y = piso(x, zc)
    for z in (zc - an / 2 - .20, zc + an / 2 + .20):
        B.obox('mp_enfoscado', (x, y - .1, z), (.42, 2.0, .42), 0, K.enf('#efe8d8'), 'lm', 'frlk')
        B.obox('mp_hormigon', (x, y + 1.9, z), (.52, .08, .52), 0, (1.75, 1.7, 1.6, 1), 'vc', 'frlktb')
        farolito(B, ctx, (x, y + 1.98, z))
    C.baranda(B, [(x, y + .05, zc - an / 2), (x, y + .05, zc + an / 2)], 1.65, '#8fb0a8', .13, choca=False)
    B.quad_uv('mp_losa', [(x - 1.6 * s, piso(x - 1.6 * s, zc - 1.2) + .03, zc - 1.2), (x - 1.6 * s, piso(x - 1.6 * s, zc + 1.2) + .03, zc + 1.2), (x - .2 * s, y + .02, zc + 1.2), (x - .2 * s, y + .02, zc - 1.2)][::s],
              [(0, 0), (0, 2.4), (1.4, 2.4), (1.4, 0)][::s], (.85, .80, .72, 1), 'vc')


def parcelas(B, ctx):
    for nombre, ring, centro in (('o', OESTE, (-8, 176)), ('e', ESTE, (36, 184))):
        _cesped(B, ring, nombre)
        lados = [OESTE[0:1] + OESTE[1:6], OESTE[5:9]] if nombre == 'o' else [ESTE[12:] + ESTE[0:2], ESTE[1:6]]
        for k, eje in enumerate(lados):
            trozos = [eje]
            for lado, zc, an in CANCELAS:
                if lado != nombre or not (min(p[1] for p in eje) < zc < max(p[1] for p in eje)) or abs(eje[-1][1] - eje[0][1]) < 20 and k != (1 if nombre == 'o' else 0):
                    continue
                if (nombre == 'o') != (k == 1):
                    continue
                out, t = [], []
                for p, q in zip(eje, eje[1:]):
                    t.append(p)
                    a, e = sorted((p[1], q[1]))
                    if a < zc < e and abs(p[0] - q[0]) < 1.5:
                        en = lambda z: (p[0] + (q[0] - p[0]) * (z - p[1]) / (q[1] - p[1]), z)  # noqa: E731, B023
                        g = an / 2 + .40
                        z0, z1 = (zc - g, zc + g) if q[1] > p[1] else (zc + g, zc - g)
                        out.append(t + [en(z0)])
                        t = [en(z1)]
                trozos = out + [t + [eje[-1]]] if out else [eje]
            for i, t in enumerate(trozos):
                _murete(B, t)
                _seto(ctx, t, centro, (nombre, k, i))
    for q in CANCELAS:
        _cancela(B, ctx, *q)


# ------------------------------------------------------------------------------------------------ lo que hay en el paseo
def _bombillas(B, ctx, p, q, n, comba=.5, luz=0.0):
    m = 7
    en = lambda t: tuple(p[k] + (q[k] - p[k]) * t - (4 * comba * t * (1 - t) if k == 1 else 0) for k in range(3))  # noqa: E731
    B.tube('plastic', [en(k / m) for k in range(m + 1)], .009, seg=3, color=(.02, .02, .02, .7), mode='vc')
    for j in range(n):
        o = en((j + .5) / n)
        B.cylinder('emit' if ctx.noche else 'flat', (o[0], o[1] - .15, o[2]), .035, .13, 5, (1.0, .72, .36, .62) if ctx.noche else (.9, .85, .7, .4), 'nb' if ctx.noche else 'vc', (True, False), radius_top=.055)
    if ctx.noche and luz:
        o = en(.5)
        F.bombilla(ctx, (o[0], o[1] - .25, o[2]), luz, 2300, brillo=False)


def _palmera(B, ctx, x, z, escala, clave):
    r = b.azar('palmera paseo', clave)
    y = piso(x, z)
    ctx.prop('mp_palmera_canaria', x, z, r.uniform(0, 6.28), y=y - .03, escala=escala)
    a = 1.0
    for x0, x1, z0, z1 in ((-a, a, -a, -a + .16), (-a, a, a - .16, a), (-a, -a + .16, -a + .16, a - .16), (a - .16, a, -a + .16, a - .16)):
        B.box('mp_hormigon', (x + x0, y - .05, z + z0), (x + x1, y + .16, z + z1), (1.6, 1.55, 1.45, 1), 'vc')
    B.quad_uv('mp_tierra', [(x - a + .16, y + .07, z - a + .16), (x - a + .16, y + .07, z + a - .16), (x + a - .16, y + .07, z + a - .16), (x + a - .16, y + .07, z - a + .16)], [(0, 0), (0, 1.7), (1.7, 1.7), (1.7, 0)], (.7, .62, .52, 1), 'vc')
    for k in range(4):
        t = k * math.pi / 2 + r.uniform(-.3, .3)
        ctx.prop('mp_planta_baja_flor' if k % 2 else 'mp_planta_baja', x + .58 * math.cos(t), z + .58 * math.sin(t), r.uniform(0, 6), y=y + .05, escala=r.uniform(.55, .8))


def paseo(B, ctx):
    _pavimento(B)
    cimas = {}
    for k in range(5):                                        # farolas, una fila a cada lado, y las bombillas en zigzag de una a otra
        z = Z0 + .25 + 2 * PASO * k
        for lado, x in (('o', FO), ('e', FE)):
            y = piso(x, z)
            J._pon(ctx, 'mp_farola_disco', x, z, math.pi / 2 if lado == 'o' else -math.pi / 2, y=y)
            cimas[lado, k] = (x, y + 3.72, z)
    for k in range(4):
        p, q = cimas['oe'[k % 2], k], cimas['eo'[k % 2], k + 1]
        _bombillas(B, ctx, p, q, 12, .55, 170)
        _bombillas(B, ctx, cimas['eo'[k % 2], k], cimas['oe'[k % 2], k + 1], 12, .55, 170)
    for k, (x, z, e) in enumerate(((9.1, 169.5, .62), (25.5, 169.5, .60), (9.0, 180.0, .66), (25.5, 180.0, .64), (9.0, 190.5, .70), (25.4, 190.5, .66), (8.8, 201.0, .78), (25.6, 201.0, .74))):
        _palmera(B, ctx, x, z, e, k)
    for k in range(4):
        z = Z0 + .25 + PASO * (2 * k + 1)
        for x, g in ((FO - .95, math.pi / 2), (FE + .95, -math.pi / 2)):
            for d in (-2.35, 2.35):
                if (k + (d > 0) + (g > 0)) % 3:
                    ctx.prop('mp_banco_listones', x, z + d, g, y=piso(x, z + d))
        if k % 2 == 0:
            ctx.prop('mp_papelera', FO - .9, z + 4.2, 0, y=piso(FO - .9, z + 4.2))
            ctx.prop('mp_papelera', FE + .9, z - 4.2, 0, y=piso(FE + .9, z - 4.2))
    for x in np.arange(9.0, 26.5, 2.45):                      # bolardos en la boca
        ctx.prop('mp_bolardo_cupula', float(x), 160.6, 0, y=float(D.altura(x, 160.6)) + .03)


# ------------------------------------------------------------------------------------------------ los dos bloques
def _bajo(O, c, punto, an, que, rot=None, toldo=None, luz=120.0, K_=3000):
    """Local encendido de los bajos: cristalera con su fondo del atlas de habitaciones, rótulo, toldo y la luz que echa fuera."""
    B, ctx = O.B, O.ctx
    i, u = O.cerca(c, punto)
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    a, e = max(.25, u - an / 2), min(W - .25, u + an / 2)
    v0, v1 = c.y + .12, c.y + 2.62
    m = max(1, int((e - a) / 1.45 + .5))
    B.box_frame('flat', fr, a - .08, e + .08, v0 - .08, v1 + .08, .0, .05, K.liso('#d8d4c8', .45), 'vc', 'frltb')
    P.ventana(B, fr, a, v0, e, v1, .055, que, .17, (c.id, round(u, 1)), hojas=[(a + (e - a) * j / m + .04, a + (e - a) * (j + 1) / m - .04) for j in range(m)])
    if rot:
        C.cartel(B, fr, rot, (a + e) / 2, v1 + .42, min(3.2, e - a + .2), .6)
    if toldo:
        _toldo(B, fr, a - .1, e + .1, v1 + .12, toldo, 1.25, .10, .45)
    if ctx.noche:
        F.escaparate(ctx, fr.p((a + e) / 2, (v0 + v1) / 2, .10), fr.W, e - a, v1 - v0, K_, luz)


def _toldo(B, fr, u0, u1, v, colores, salida, luz=0.0, franja=.55):
    """El toldo de V.toldo para verlo de lejos: franjas anchas y sin brazos (30 triángulos)."""
    ca = salida * .6 + .05
    n = 1 if colores[0] == colores[1] else 2 * int((u1 - u0) / franja / 2) + 1
    for i in range(n):
        x0, x1 = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        col = P.tinte('mp_lona', colores[i % 2], 1, luz)
        B.quad_uv('mp_lona', [fr.p(x0, v - ca, salida), fr.p(x1, v - ca, salida), fr.p(x1, v, .04), fr.p(x0, v, .04)], [(x0, 0), (x1, 0), (x1, 1), (x0, 1)], col, 'vc')
        B.quad_uv('mp_lona', [fr.p(x0, v - ca - .2, salida), fr.p(x1, v - ca - .2, salida), fr.p(x1, v - ca, salida), fr.p(x0, v - ca, salida)], [(x0, 0), (x1, 0), (x1, .2), (x0, .2)], C.gris(col, .92), 'vc')
    B.quad_uv('mp_lona', [fr.p(u1, v - ca, salida - .01), fr.p(u0, v - ca, salida - .01), fr.p(u0, v, .03), fr.p(u1, v, .03)], [(0, 0), (1, 0), (1, 1), (0, 1)], P.tinte('mp_lona', '#b9b2a2', 1, luz), 'vc')


def _balcones(O, c, punto, pisos, vuelo, pared, lonas, clave, corta=.12, tipo='macizo'):
    """Losas con antepecho y, en cada una, lo que tenga su vecino: toldo echado o recogido, ropa en la baranda, luz dentro."""
    B = O.B
    i, _ = O.cerca(c, punto)
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    C.balcones(O, c, punto, [(corta, W - corta)], pisos, vuelo, pared, None, tipo)
    for pl in pisos:
        y = c.y + c.pb + (pl - 1) * c.piso
        r = b.azar('paseo balcon', clave, pl)
        a, e = corta + .12, W - corta - .12
        t = r.random()
        if t < .55:
            L = e - a
            m = max(1, int(L / 2.6 + .5))
            for k in range(m):
                if r.random() < .8:
                    _toldo(B, fr, a + L * k / m + .04, a + L * (k + 1) / m - .04, y + c.piso - .30, r.choice(lonas), r.choice((.12, .12, .7, 1.0, vuelo)), .0)
        x = a + .2
        while x < e - .8:                                     # toallas y ropa en el antepecho
            if r.random() < .24:
                an, al, k = r.uniform(.70, .95), r.uniform(.65, .90), r.uniform(.50, .68)
                K.genero(B, f'tovallola_{r.randrange(6)}', fr, x + an / 2, y + 1.012 - al / 2, vuelo + .006, an, al, .9, (k, k, k), (0, 0, 1, .55))
                x += an + .2
            x += r.uniform(.5, 1.3)


def bloques(B, ctx):
    O = C.Obra(B, ctx)
    com = dict(choca=False, pb=3.35, piso=2.84, persiana='#cdc7b8', n=6, sucio=.3)
    W = dict(com, color='#efe8d8', zoc='#86a5a0', carp='#e8e6df', paso=2.6)
    E = dict(com, color='#ecdcc0', zoc='#a98a70', carp='#d9d3c6', paso=2.6)
    azul, crema = '#b4cbc7', '#f1ead9'
    o = O.parte(REF + '1', 17.6, peto=.75, luces=.40, caras='nseo', balcon='ne', tinte_cub=C.BLANCA, **W)
    t = O.parte(REF + '2', 20.4, peto=.35, luces=.50, caras='nseo', an=1.0, extra=[((0.0, 171.8), 'p', 1.7, None, 2.35, dict(vidrio=True, color='#3b4a50'))], **{**W, 'n': 7, 'color': '#bccfca', 'paso': 2.2})
    e = O.parte(REF + '3', 17.7, peto=.75, luces=.40, caras='nseo', balcon='no', tinte_cub=C.RASILLA, **E)
    s = O.parte(REF + '4', 20.6, peto=.35, luces=.50, caras='nseo', an=1.0, extra=[((31.95, 183.0), 'p', 1.7, None, 2.35, dict(vidrio=True, color='#5a4030'))], **{**E, 'n': 7, 'color': '#dfbfa8', 'paso': 2.2})
    O.levanta()
    P5 = (1, 2, 3, 4, 5)
    A, D_ = (('#5f8387', '#5f8387'), ('#ddd6c4', '#6f9092'), ('#d6cfbd', '#d6cfbd')), (('#8a5546', '#ddd6c4'), ('#a98a60', '#a98a60'), ('#7a8266', '#ddd6c4'))
    for k, q in enumerate(((-6.2, 169.0), (1.0, 179.3), (-13.8, 167.4), (3.1, 183.4))):
        _balcones(O, o, q, P5, 1.30, K.enf(azul if k != 1 else crema), A, ('o', k))
    for k, q in enumerate(((32.6, 175.4), (36.3, 173.2), (31.5, 187.6), (39.9, 182.0))):
        _balcones(O, e, q, P5, 1.30, K.enf(crema), D_, ('e', k))
    for c, col in ((o, crema), (t, crema), (e, crema), (s, crema)):                      # cornisa e impostas
        for w in V.panos(O, c):
            if w.W < .5 or not w.tr:
                continue
            for u0, u1, base in w.tr:
                V.moldura(B, w.fr, u0, u1, c.cima - .03, V.CORNISA[2], K.enf(col), k0=w.k0 if u0 < .06 else None, k1=w.k1 if u1 > w.W - .06 else None, paso=9)
    for c in (o, e):
        for w in V.panos(O, c):
            if w.W > 1.5 and w.tr:
                V.corre(B, w, c.y + c.pb - .02, V.IMPOSTA, K.enf(crema), paso=9)
    for h, w, c in [(h, w, c) for c in (t, s) for w in V.panos(O, c) for h in w.H if h.tipo == 'v' and w.W > 2]:
        V.recerco(B, w.fr, h, K.enf(crema), .10)
    _bajo(O, o, (-6.2, 169.0), 4.2, 4, 'f_salobre', ('#5f8387', '#ddd6c4'))
    _bajo(O, o, (1.0, 179.3), 4.0, 8, None, ('#5f8387', '#5f8387'))
    _bajo(O, e, (36.3, 173.2), 5.4, 4, 'f_ones', ('#8a5546', '#ddd6c4'))
    _bajo(O, e, (32.6, 175.4), 3.8, 8, 'f_sindria', ('#a98a60', '#ddd6c4'))
    for c, q in ((t, (0.0, 171.8)), (s, (31.95, 183.0))):                                # portales
        i, u = O.cerca(c, q)
        fr, _ = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        B.box_frame('mp_hormigon', fr, u - 1.3, u + 1.3, c.y + 2.55, c.y + 2.72, 0, 1.3, (1.8, 1.75, 1.65, 1), 'vc', 'frltb')
        if ctx.noche:
            h = min((h for h in V.pano(O, c, q).H if h.tipo == 'p'), key=lambda h: abs((h.u0 + h.u1) / 2 - u))
            P.ventana(B, fr, h.u0 + .09, h.v0 + .12, h.u1 - .09, h.v1 - .09, -.145, 14, .13, c.id, hojas=[(h.u0 + .09, u - .03), (u + .03, h.u1 - .09)])
            B.box_frame('emit', fr, u - .25, u + .25, c.y + 2.52, c.y + 2.55, .5, .8, (1.0, .82, .55, .30), 'nb', 'frlb')
            F.interior(ctx, fr.p(u, c.y + 2.4, .7), 'portal', 1300, 2800)
    for c, n in ((t, 2), (s, 2)):
        for m in range(n):
            x, z = sum(p[0] for p in c.ring) / len(c.ring), sum(p[1] for p in c.ring) / len(c.ring)
            V.antena(B, x + m * 1.1 - .5, c.alero, z + m * .8, 2.6 + m * .5, ('paseo', c.id, m))
    return O


# ------------------------------------------------------------------------------------------------ mirador
def _quiosco(B, ctx, x, y, z, L=4.4, F_=2.6):
    """Quiosco de madera pintada: mostrador hacia el paseo, estantería al fondo y el alero con bombillas."""
    fr = Frame.facade(0, -1, (x, y, z))                       # u de izquierda a derecha visto desde el paseo; el fondo, w < 0
    mt, tur = P.tabla('turquesa')
    _, cre = P.tabla('crema_feria')
    q = lambda u0, u1, v0, v1, w0, w1, col, caras, modo='vc': B.box_frame(mt, fr, u0, u1, v0, v1, w0, w1, col, modo, caras)  # noqa: E731
    q(0, L, 0, 1.02, -.10, 0, tur, 'frlk', 'lm')
    q(-.10, L + .10, 1.02, 1.08, -.35, .28, cre, 'frltb')
    q(0, .12, 1.02, 2.55, -F_, 0, tur, 'frlk', 'lm')
    q(L - .12, L, 1.02, 2.55, -F_, 0, tur, 'frlk', 'lm')
    q(0, .12, 0, 1.02, -F_, -.10, tur, 'l'), q(L - .12, L, 0, 1.02, -F_, -.10, tur, 'r')
    q(0, L, 0, 2.55, -F_, -F_ + .08, cre, 'fk', 'lm')
    q(-.45, L + .45, 2.55, 2.68, -F_ - .3, .75, cre, 'frltbk')
    q(0, L, 2.68, 3.12, -.06, 0, tur, 'frltk')
    K.rotulo(B, 'gelats', fr, L + .02 - .55, 1.78, -F_ + .10, .52, .75, .35, dorso=False)
    C.cartel(B, fr, 'f_ones', L / 2, 2.90, 2.9, .75)
    for v, nom in ((1.35, 'ampolles'), (1.75, 'llaunes'), (2.12, 'bosses')):
        q(.3, L - 1.2, v - .14, v - .11, -F_ + .08, -F_ + .36, cre, 'ft')
        for k in range(3):
            K.genero(B, nom, fr, .85 + k * 1.02, v, -F_ + .30, .98, .24, .5)
    n = 11
    for k in range(n):
        u = -.40 + (L + .8) * k / (n - 1)
        o = fr.p(u, 2.42, .70)
        B.cylinder('emit' if ctx.noche else 'flat', o, .035, .13, 5, (1.0, .72, .36, .62) if ctx.noche else (.9, .85, .7, .4), 'nb' if ctx.noche else 'vc', (True, False), radius_top=.055)
    if ctx.noche:
        B.box_frame('emit', fr, .6, L - .6, 2.50, 2.54, -1.3, -1.15, (1.0, .86, .62, .55), 'nb', 'frlkb')
        F.interior(ctx, fr.p(L / 2, 2.35, -1.1), 'bar', 3200, 2900)
        F.bombilla(ctx, fr.p(L / 2, 2.35, .9), 700, 2400, brillo=False)


def mirador(B, ctx):
    x0, z0, x1, z1 = MIRADOR
    y = _cota_mirador()
    mat, col = 'mp_losa', (1.05, .98, .88, 1)
    for x_, xx in ((x0, 8.0), (8.0, 26.7), (26.7, x1)):
        z_ = z0 if x_ == 8.0 else 207.0
        B.quad_uv(mat, [(x_, y, z_), (x_, y, z1), (xx, y, z1), (xx, y, z_)], [(x_, -z_), (x_, -z1), (xx, -z1), (xx, -z_)], col, 'lm')
    n = 2
    for k in range(n):                                        # dos peldaños de lado a lado del paseo
        h = (y - piso(17, z0)) / n
        g = Frame.facade(0, -1, (26.7, piso(17, z0) - .3, z0 - .34 * (n - 1 - k)))
        B.box_frame('mp_hormigon', g, 0, 18.7, 0, .3 + h * (k + 1), -.40, 0, (1.7, 1.65, 1.55, 1), 'vc', 'ft')
    for a, c in (((x0, 207.0), (8.0, 207.0)), ((26.7, 207.0), (x1, 207.0)), ((x0, z1), (x0, 207.0)), ((x1, 207.0), (x1, z1)), ((8.0, 207.0), (8.0, z0)), ((26.7, z0), (26.7, 207.0))):
        L = math.dist(a, c)
        P_ = [(a[0], y - 1.6, a[1]), (c[0], y - 1.6, c[1]), (c[0], y, c[1]), (a[0], y, a[1])]
        nx, nz = (c[1] - a[1]) / L, -(c[0] - a[0]) / L
        out = nz < 0 if abs(nz) > .5 else (nx < 0) == (a[0] < 18)
        T = [(0, 0), (L, 0), (L, 1.6), (0, 1.6)]
        del out
        for s in (1, -1):
            B.quad_uv('mp_enfoscado', P_[::s], T[::s], K.enf(BLANCO), 'vc')
    C.baranda(B, [(8.0, y, 207.0), (x0, y, 207.0), (x0, y, z1), (x1, y, z1), (x1, y, 207.0), (26.7, y, 207.0)], 1.02, '#ecebe4', .30, choca=False)
    for k in range(9):                                        # pilastras blancas de la baranda con farolito en una de cada dos
        x = x0 + (x1 - x0) * k / 8
        B.obox('mp_enfoscado', (x, y, z1), (.34, 1.12, .34), 0, K.enf(BLANCO), 'vc', 'frlkt')
        if k % 2 == 0:
            farolito(B, ctx, (x, y + 1.12, z1), 420.0, .14)
    _quiosco(B, ctx, 24.5, y, 209.2, 4.8)
    for k, (x, z) in enumerate(((18.4, 209.6), (26.6, 209.4), (28.9, 211.4))):
        _mesa(ctx, x, z, y, k, sombrilla=True)
    # pérgola blanca con mesas al otro lado
    xa, xb, za, zb = 5.6, 13.0, 208.6, 212.6
    c = K.enf('#efece2')
    for i in range(4):
        x = xa + (xb - xa) * i / 3
        for z in (za, zb):
            B.obox('mp_enfoscado', (x, y, z), (.24, 2.75, .24), 0, c, 'vc', 'frlk')
        B.obox(P.tabla()[0], (x, y + 2.87, (za + zb) / 2), (.12, .18, zb - za + 1.0), 0, P.tabla('crema_feria')[1], 'vc', 'all')
    for z in (za, zb):
        B.obox(P.tabla()[0], ((xa + xb) / 2, y + 2.72, z), (xb - xa + .9, .16, .14), 0, P.tabla('crema_feria')[1], 'vc', 'all')
    for i in range(13):
        x = xa - .2 + (xb - xa + .4) * i / 12
        B.obox(P.tabla()[0], (x, y + 3.05, (za + zb) / 2), (.07, .07, zb - za + 1.2), 0, P.tabla('crema_feria')[1], 'vc', 'frlktb')
    for i in range(3):
        a = xa + (xb - xa) * i / 3
        _bombillas(B, ctx, (a, y + 2.72, za if i % 2 else zb), (a + (xb - xa) / 3, y + 2.72, zb if i % 2 else za), 8, .28, 320)
    for k, (x, z) in enumerate(((7.0, 210.0), (9.4, 211.2), (11.8, 209.8))):
        _mesa(ctx, x, z, y, 5 + k)
    for x, z, e in ((3.4, 209.4, .8), (31.6, 210.4, .85)):
        if e:
            ctx.prop('mp_palmera_canaria', x, z, x, y=y - .03, escala=e)
    for x in (14.9, 17.6):
        ctx.prop('mp_banco_hormigon', x, 212.2, 0, y=y)
    B.probes += [(17.3, y + 2.0, 209.0), (17.3, piso(17.3, 175) + 2.0, 175.0), (17.3, piso(17.3, 191) + 2.0, 191.0), (27.0, y + 1.8, 210.5), (9.3, y + 1.8, 210.5)]


def _mesa(ctx, x, z, y, k, sombrilla=False):
    r = b.azar('mesa mirador', k)
    ctx.prop('mp_mesa_terraza', x, z, r.uniform(0, 1.5), y=y)
    a = r.uniform(0, 6.28)
    for i in range(3):
        t = a + i * 2.1
        ctx.prop('mp_silla_terraza', x + .72 * math.cos(t), z + .72 * math.sin(t), math.atan2(-math.cos(t), -math.sin(t)) + r.uniform(-.3, .3), y=y)
    if sombrilla:
        ctx.prop('mp_sombrilla', x + .55, z + .25, a, y=y)


# ------------------------------------------------------------------------------------------------ la mar y la carretera
BARCAS = [(8, 432, 1), (-36, 505, 0), (31, 548, 2), (56, 452, 1), (-96, 470, 1), (128, 520, 0), (-190, 540, 2), (215, 480, 1)]


def barcas(B, ctx):
    """Barcas pescando a la luz: el casco a oscuras, el foco sobre el agua y la estela de brillo hacia quien mira."""
    ojo = (18.7, 146.0)
    for x, z, k in BARCAS:
        d = (x - ojo[0], z - ojo[1])
        L = math.hypot(*d)
        d = (d[0] / L, d[1] / L)
        fr = Frame((x, 0, z), (d[1], 0, -d[0]), (0, 1, 0), (-d[0], 0, -d[1]))
        B.quad_uv('flat', [fr.p(*q) for q in ((-3.6, -.2), (3.2, -.2), (4.4, 1.7), (-4.2, 1.3))], [(0, 0), (1, 0), (1, 1), (0, 1)], (.030, .034, .042, .7), 'nb')
        B.quad_uv('flat', [fr.p(*q) for q in ((-1.4, 1.2), (1.0, 1.2), (.8, 3.4), (-1.3, 3.4))], [(0, 0), (1, 0), (1, 1), (0, 1)], (.055, .060, .070, .7), 'nb')
        if not ctx.noche:
            continue
        col = ((1.0, .80, .50), (1.0, .88, .66), (.88, .96, 1.0))[k]
        s = L / 420.0
        B.quad_uv('emit', [fr.p(u, v, .1) for u, v in ((-.55 * s, 3.5), (.55 * s, 3.5), (.55 * s, 3.5 + 1.1 * s), (-.55 * s, 3.5 + 1.1 * s))], [(0, 0), (1, 0), (1, 1), (0, 1)], (*col, .85), 'nb')
        F.halo(ctx, fr.p(0, 4.0, .3), col, 5200 * s * s, .5)
        for w0, w1, an, luz in ((3, 26, 1.5, .16), (32, 62, 1.9, .075), (72, 118, 2.3, .035), (132, 190, 2.6, .016)):
            B.quad_uv('emit', [(fr.p(-an * s, .30, w1)), (fr.p(an * s, .30, w1)), (fr.p(an * s * .8, .30, w0)), (fr.p(-an * s * .8, .30, w0))], [(0, 0), (1, 0), (1, 1), (0, 1)], (*col, luz), 'nb')


def carretera(B, ctx):
    for x, z, g in ((-62.0, 153.9, 0.0), (-40.0, 155.6, 0.0), (-17.0, 157.9, 0.0), (5.6, 159.3, 0.0), (30.2, 160.0, 0.0), (52.0, 161.4, 0.0), (74.0, 163.2, 0.0)):
        J._pon(ctx, 'mp_farola_isla', x, z, math.pi + g, y=float(D.altura(x, z)))
    for i, (x, z, g) in enumerate(((-34.0, 154.6, 3.5), (-9.5, 156.4, 3.5), (36.5, 159.0, 184.5), (43.0, 159.5, 184.5), (60.0, 160.6, 4.5))):
        J._pon(ctx, ('mp_coche_01', 'mp_coche_02', 'mp_coche_03')[i % 3], x, z, math.radians(g) + math.pi / 2, apoyo=J.BATALLA, color=J.CHAPA[(i * 3 + 1) % len(J.CHAPA)])


# ------------------------------------------------------------------------------------------------
def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    cuenta, t = [], B.tri_count
    for fn in (paseo, parcelas, bloques, mirador, barcas, carretera):
        fn(B, ctx)
        cuenta.append(f'{fn.__name__} {B.tri_count - t}')
        t = B.tri_count
    print('[avenida] ' + ', '.join(cuenta))
    from . import pz_v_casas
    pz_v_casas.construir(V.obra(B, ctx))
