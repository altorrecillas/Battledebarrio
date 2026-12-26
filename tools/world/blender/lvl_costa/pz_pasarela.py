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


def _pie(B, ctx, x, z, y, r=.11):
    """Pilar de tubo con su zapata."""
    g = float(ctx.suelo(x, z))
    B.cylinder('mp_metal_pintado', (x, g - .1, z), r, y - g + .1, 10, K.pint(BLANCO), 'vc')
    B.obox('mp_hormigon', (x, g - .3, z), (.62, .48, .62), 0, (1.1, 1.06, .98, 1), 'vc', 'frlkt')
    B.collider_obox([x, g - .2, z], [.30, y - g + .2, .30], 0, 'metal')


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
    return zc + s * an / 2, za + s * ra / 2


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    blanco = K.pint(BLANCO)
    losa(B, [[(X0, Z0), (X1, Z0), (X1, Z1), (X0, Z1)]], COTA, .16, col=SUELO)
    for x in (X0 + .07, X1 - .07):                            # vigas de borde
        B.obox('mp_metal_pintado', (x, COTA - .16 - .42, (Z0 + Z1) / 2), (.14, .42, Z1 - Z0), 0, blanco, 'lm', 'frlkb')
    for k in range(6):                                        # viguetas
        B.obox('mp_metal_pintado', ((X0 + X1) / 2, COTA - .36, Z0 + .6 + k * (Z1 - Z0 - 1.2) / 5), (X1 - X0 - .28, .20, .12), 0, gris(blanco, .8), 'vc', 'fkb')
    for z in (Z0 + .8, Z1 - .8):                              # dos pórticos
        for x in (X0 + .25, X1 - .25):
            _pie(B, ctx, x, z, COTA - .58, .15)
    e0, r0 = _orilla(B, ctx, Z0, 1)
    e1, r1 = _orilla(B, ctx, Z1, -1)
    baranda(B, [(X0 + .04, COTA, e0), (X0 + .04, COTA, e1)], 1.08, BLANCO, .17)
    baranda(B, [(X1 - .04, COTA, r0), (X1 - .04, COTA, r1)], 1.08, BLANCO, .17)
    baranda(B, [(X0, COTA, Z1 - .04), (X1, COTA, Z1 - .04)], 1.08, BLANCO, .17)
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
    fn = marco_xz((0, zm - .03), (-1, 0), 0)
    for nom, x, y in (('pintada_a', 18.8, COTA + .75), ('pintada_b', 14.2, COTA + .5), ('pintada_b', 22.4, COTA + .6)):
        K.calca(B, nom, fn, -x, y, .012, trozo=0)
    # dónde cubrirse arriba: un armario de la obra y un palé de losas, que dejan paso
    y = COTA
    caja(B, 'mp_metal_pintado', marco_xz((X0 + .40, 139.2), (0, 1), y), -.6, .6, 0, 1.15, -.30, .30, K.pint('#7d8a84'), 'frltk', ctx=ctx, cubre='lr', sup='metal')
    caja(B, 'mp_hormigon', marco_xz((X1 - .42, 143.4), (0, 1), y), -.6, .6, 0, 1.00, -.32, .32, (1.2, 1.15, 1.05, 1), 'frltk', ctx=ctx, cubre='lr', sup='concrete')
    if ctx.noche:
        import fotometria as F
        for z in (Z0 + 1.2, Z1 - 1.2):
            x = X0 + .06
            B.obox('mp_metal_pintado', (x, COTA, z + 1.4), (.08, 2.7, .08), 0, blanco, 'vc', 'frlk')
            B.obox('emit', (x + .14, COTA + 2.62, z + 1.4), (.22, .06, .34), 0, (1.0, .80, .52, .30), 'nb', 'frlkb')
            F.interior(ctx, (x + .3, COTA + 2.5, z + 1.4), 'portal', 1500, 2700)
    B.probes += [(18.7, COTA + 1.5, 137.0), (18.7, COTA + 1.5, 145.0), (12.0, 19.8, 141.0)]

