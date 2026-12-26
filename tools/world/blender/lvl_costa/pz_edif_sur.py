"""Lado sur de la plaza: apartamentos blancos, bar de la esquina (se entra), edificio de servicios con su galería, y las casas que dan a la calle de
Tortosa. Volúmenes del Catastro y del LiDAR; huecos, colores y distribución, inventados."""
import math

from . import base as b
from . import carpinteria as K
from .pz_edif_comun import BLANCA, GRAVA, RASILLA, balcones, baranda, caja, celosia, escalera, losa, luminarias, marco_xz, no_se_sube, pantalla, tabique, umbral

# ================================================================== apartamentos blancos (PB+2 y ático)
APARTAMENTOS = '6820707CF2462S'
AP_PB, AP_PISO, BLANCO, TURQ = 3.45, 3.15, '#f2f2ee', '#4fa3ad'


def apartamentos(O):
    com = dict(pb=AP_PB, piso=AP_PISO, color=BLANCO, zoc='#c9c6bc', zoc_h=.5, carp='#5f6a70', an=1.8, hv=(.35, 2.0), paso=3.6, luces=.40)
    a = O.parte(APARTAMENTOS + '_part1', 10.04, n=3, peto=.55, tinte_cub=(1.15, .98, .84, 1), puerta=[(-34.5, -8.2)], puerta_col='#3b4a50', **com)
    c = O.parte(APARTAMENTOS + '_part5', 11.14, n=3, peto=.40, tinte_cub=BLANCA, **com)
    # terrazas redondeadas de la esquina: una bandeja por planta (las pone la parte 3; la 4 es el vuelo de la baja)
    O.parte(APARTAMENTOS + '_part3', 9.6, clase='terrazas', n=2, pb=AP_PB, piso=AP_PISO, color=TURQ, y=O.cat[APARTAMENTOS + '_part1']['suelo'])
    O.parte(APARTAMENTOS + '_part4', .02, clase='terrazas', n=0, peto=.95, color=BLANCO, y=22.45)
    O.luego(balcones, c, (-20.0, -9.0), [(.4, 6.2), (6.7, -.4)], (1, 2), 1.4, K.enf(TURQ))
    O.luego(balcones, a, (-28.0, -5.6), [(.3, -.3)], (1, 2), 1.3, K.enf(TURQ))
    O.luego(balcones, a, (-25.0, -19.5), [(3.0, 9.0), (15.5, 21.5)], (1, 2), .9, K.enf(BLANCO))


# ================================================================== bar de la esquina
BAR = '6820708CF2462S'
PISO_B, CUB_B, TECHO_B = 21.78, 28.78, 3.10
PUERTAS_B = [((5.75, -11.6), 1.80, 2.25), ((-1.2, -17.1), 1.80, 2.25), ((-3.95, -11.2), 1.80, 2.15)]        # avenida, plaza y patio
LUNAS_B = [((5.70, -13.9), 1.9), ((5.80, -8.6), 2.0), ((-2.95, -17.05), 1.1), ((3.2, -15.83), 2.6)]


def bar(O):
    c = O.parte(BAR + '_part3', CUB_B - PISO_B, y=PISO_B, n=2, pb=3.55, piso=2.9, peto=.40, color='#d8a878', zoc='#8a5a3a', zoc_h=.8, caras='nseo', paso=2.7, an=1.15, hv=(9, 0), balcon='', carp='#5b3a26', tinte_cub=RASILLA,
                extra=[(q, 'x', w, 0.0, h, dict(color='#4a2c1c')) for q, w, h in PUERTAS_B] + [(q, 'y', w, .75, 1.65, dict(color='#4a2c1c', lum=60.0)) for q, w in LUNAS_B] + _altas(),
                interior=dict(muro=.26, techo=TECHO_B, mat='mp_revoco', pared=K.enf('#e6d9bd'), cielo=K.enf('#e4dccb'), tinte_suelo=(.86, .66, .52, 1)))
    O.parte(BAR + '_part4', 4.60, peto=.30, color='#e3cfa6', zoc='#8a5a3a', caras='so', paso=3.0, puerta=[(-6.8, 1.9)])
    O.parte(BAR + '_part2', 4.66, peto=.30, color='#e3cfa6', zoc='#8a5a3a', caras='e', paso=2.4, extra=[((2.2, 2.05), 'g', 2.3, None, 2.3, dict(color='#6d7f76'))])
    O.parte(BAR + '_part5', 6.58, peto=.30, color='#d8a878', zoc='#8a5a3a', caras='e', paso=2.4, n=2, pb=3.55)
    O.parte(BAR + '_part1', 2.50, peto=.12, color='#d9d0bd', caras='', extra=[((-11.2, 1.83), 'g', 2.4, None, 2.0, dict(color='#7a8078'))])
    O.luego(_bar, c)


def _altas():
    """Ventanas del piso de arriba, a mano: la planta baja lleva puertas y lunas."""
    out = []
    for p in ((5.70, -14.0), (5.78, -10.2), (5.85, -7.6), (-2.4, -17.1), (3.1, -15.83), (-3.94, -15.0), (-3.93, -11.4)):
        out.append((p, 'b' if p[0] > 5 else 'v', 1.25, 3.65 if p[0] > 5 else 4.45, 2.1 if p[0] > 5 else 1.25))
    return out


def _bar(O, c):
    B, ctx, y = O.B, O.ctx, PISO_B
    for q, w, _ in PUERTAS_B:
        i, u = O.cerca(c, q)
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        umbral(B, ctx, fr, u - w / 2, u + w / 2, y)
    i, u = O.cerca(c, (5.7, -11.6))
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])                          # (el rótulo encendido lo pone pz_v_sur.py)
    B.box_frame('mp_hormigon', fr, .3, W - .3, y + 3.38, y + 3.54, 0, .95, (1.45, 1.4, 1.3, 1), 'lm', 'ftblr')          # balcón corrido
    q = lambda k: fr.p(k, y + 3.54, .90)  # noqa: E731
    baranda(B, [q(.32), q(W - .32)], 1.0, '#2a2a2c', choca=False)
    # dentro: barra al oeste, mesas junto a las lunas, almacén y aseos al fondo con dos pasos
    tabique(B, (-3.62, -5.2), (3.72, -5.2), y - .02, y + TECHO_B, .14, [(.40, 2.25, 2.2), (4.9, 6.75, 2.2)], K.enf('#e6d9bd'), 'mp_revoco')
    m = marco_xz((-.90, -9.3), (0, 1), y)
    caja(B, 'mp_madera', m, 0, 3.6, 0, 1.08, -.28, .28, (1.0, .72, .52, 1), 'frltk', ctx=ctx, cubre='fk', sup='wood')
    B.box_frame('mp_terrazo', m, -.05, 3.65, 1.08, 1.13, -.34, .34, (.9, .88, .84, 1), 'vc', 'frltkb')
    e = marco_xz((-3.50, -9.4), (0, 1), y)                                         # botellero
    caja(B, 'mp_madera', e, 0, 3.6, 0, 2.2, -.16, .16, (.9, .65, .48, 1), 'frltk', sup='wood')
    for v in (1.15, 1.50, 1.85):
        B.box_frame('emit' if ctx.noche else 'flat', e, .1, 3.5, v, v + .22, -.17, -.165, (1.0, .72, .36, .018) if ctx.noche else K.liso('#7a5a3a', .4), 'nb' if ctx.noche else 'vc', 'k')
    for k, (x, z) in enumerate(((1.9, -13.7), (4.2, -8.7), (1.5, -8.2), (4.3, -13.9))):
        if k == 2:                                                                  # mesa volcada
            caja(B, 'mp_madera', marco_xz((x, z), (.94, .34), y), -.6, .6, 0, .86, -.05, .05, (1.2, .9, .7, 1), 'frltk', 'vc', ctx=ctx, cubre='fk')
        else:
            K.mesa(B, marco_xz((x, z), (1, 0), y), .72, '#7a5a3a')
            B.collider_obox([x, y, z], [.72, .75, .72], 0, 'wood')
    caja(B, 'mp_metal_pintado', marco_xz((.95, -15.4), (0, 1), y), -.35, .55, 0, 1.45, -.4, .4, K.pint('#8a2f2a'), 'frltk', ctx=ctx, cubre='fk', sup='metal')      # máquina de discos
    for x, z, sx, h, sz in ((-2.6, -2.4, 1.6, 1.1, .8), (1.2, -2.2, 1.4, 1.25, .9)):
        caja(B, 'mp_madera', marco_xz((x, z), (1, 0), y), -sx / 2, sx / 2, 0, h, -sz / 2, sz / 2, (1.6, 1.35, 1.1, 1), 'frltk', ctx=ctx, cubre='frlk')
    luminarias(B, ctx, [(1.6, -14.4), (3.4, -11.0), (.4, -9.6), (2.6, -7.2), (-2.4, -9.6), (.2, -3.2)], y + TECHO_B, 2850, 1100, 'bar', .6, (1, 0), .20)
    B.probes += [(2.4, y + 1.5, -11.0), (.2, y + 1.5, -3.4)]


# ================================================================== edificio de servicios
SERVICIOS = '6820705CF2461N'
S_SUELO, S_ALTO, S_GAL = 21.20, 8.32, 25.20                   # suelo, altura, cota de la galería (+4)
GALERIA = dict(vuelo=2.30, canto=.16, u=(.0, 30.0))
ESCALERAS_S = dict(ancho=1.68, huella=.28, meseta=1.80)


def servicios(O):
    c = O.parte(SERVICIOS + '_part1', S_ALTO, y=S_SUELO, n=2, pb=S_GAL - S_SUELO, piso=3.6, peto=.35, color='#d5d3c9', zoc='#8d8b83', zoc_h=.9, carp='#3f6b4a', paso=3.4, an=1.7, hv=(1.0, 1.35), tinte_cub=GRAVA, caras='nes',
                extra=[((x, z), 'g', 2.9, .05, 3.0, dict(color=k, pintada=p)) for (x, z), k, p in (((-43.3, -.2), '#8d9193', None), ((-47.5, 3.3), '#8d9193', 'pintada_a'), ((-51.7, 6.8), '#7d8a84', None), ((-55.9, 10.3), '#8d9193', None), ((-60.1, 13.8), '#8d9193', 'pintada_b'))]
                + [((x, z), 'p', 1.0, S_GAL - S_SUELO + .02, 2.1, dict(color='#3f6b4a')) for x, z in ((-45.2, 1.4), (-52.0, 7.1), (-58.8, 12.8))]
                + [((x, z), 'v', 2.0, S_GAL - S_SUELO + 1.0, 1.3) for x, z in ((-48.6, 4.2), (-55.4, 9.9), (-61.8, 15.3), (-42.6, -.8))])
    O.luego(_galeria, c)


def _galeria(O, c):
    """Galería corrida sobre la calle: escalera de dos tramos en el extremo sur y otra recta en el norte."""
    B, ctx, y = O.B, O.ctx, S_GAL
    i, _ = O.cerca(c, (-52.0, 7.3))
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])                       # u = 0 al norte (hacia la plaza)
    v, ca = GALERIA['vuelo'], GALERIA['canto']
    en = lambda u, w: (fr.p(u, 0, w)[0], fr.p(u, 0, w)[2])  # noqa: E731
    q = lambda u, w, h: (en(u, w)[0], h, en(u, w)[1])  # noqa: E731
    losa(B, [[en(0, 0), en(W, 0), en(W, v), en(0, v)]], y, ca, col=(1.3, 1.27, 1.2, 1))
    for u in [.15 + (W - .3) * k / 6 for k in range(7)]:                            # pilares
        x, z = en(u, v - .15)
        s = O.suelo(x, z)
        B.obox('mp_enfoscado', (x, s - .3, z), (.25, y - ca - s + .3, .25), math.atan2(-fr.U[2], fr.U[0]), K.enf('#d5d3c9'), 'lm', 'frlk')
        B.collider_obox([x, s - .3, z], [.25, y - ca - s + .3, .25], math.atan2(-fr.U[2], fr.U[0]), 'plaster')
    an, hu, col, verde = ESCALERAS_S['ancho'], ESCALERAS_S['huella'], (1.2, 1.17, 1.1, 1), '#3f6b4a'
    U = (fr.U[0], fr.U[2])
    # extremo sur: dos tramos que vuelven, por fuera de la galería
    ps = O.suelo(*en(W - 3.0, v + 2.2 * an))
    n = int(math.ceil((y - ps) / 2 / .172))
    L, ym = hu * (n - 1), (y + ps) / 2
    u1 = W - 1.9                                                                    # la llegada: hueco en la barandilla entre u1 y W − 0,1
    um = u1 - L
    escalera(B, en(um, v + an / 2 + .02), U, an, ym, y, hu, col=col, n=n)
    losa(B, [[en(um, v + .02), en(um, v + .12 + 2 * an), en(um - ESCALERAS_S['meseta'], v + .12 + 2 * an), en(um - ESCALERAS_S['meseta'], v + .02)]], ym, .16, col=col)
    escalera(B, en(um + L, v + .12 + 1.5 * an), (-U[0], -U[1]), an, ps, ym, hu, col=col, n=n)
    losa(B, [[en(u1, v), en(W, v), en(W, v + .02 + an), en(u1, v + .02 + an)]], y, ca, col=(1.3, 1.27, 1.2, 1))
    mz = um - ESCALERAS_S['meseta']
    baranda(B, [q(um + L, v + .14 + 2 * an, ps), q(um, v + .14 + 2 * an, ym), q(mz, v + .14 + 2 * an, ym), q(mz, v + .06, ym), q(um, v + .06, ym)], 1.0, verde)
    baranda(B, [q(um, v + .07 + an, ym), q(u1, v + .07 + an, y), q(W, v + .04 + an, y), q(W - .02, .05, y)], 1.0, verde)
    # extremo norte: rellano en la esquina y un tramo recto pegado al testero que mira a la plaza
    ln = an + .05
    losa(B, [[en(-ln, 0), en(0, 0), en(0, v), en(-ln, v)]], y, ca, col=(1.3, 1.27, 1.2, 1))
    pn = O.suelo(*en(-ln / 2, -6.6))
    n2 = int(math.ceil((y - pn) / .172))
    escalera(B, en(-ln / 2, -hu * (n2 - 1)), (fr.W[0], fr.W[2]), an, pn, y, hu, col=col, n=n2)
    baranda(B, [q(-ln, -hu * (n2 - 1), pn), q(-ln, 0, y), q(-ln, v - .04, y), q(u1, v - .04, y)], 1.05, verde)
    # celosía de lado a lado con dos ventanas sobre los armarios: la galería dominaba media plaza
    celosia(B, en(-ln, v - .10), en(u1, v - .10), y, huecos=[(ln + 11.4, ln + 12.6, 1.05), (ln + 23.4, ln + 24.6, 1.05)])
    celosia(B, en(-ln + .06, .1), en(-ln + .06, v - .10), y)
    pantalla(B, [q(-ln, -hu * (n2 - 1) * .7, pn + (y - pn) * .3), q(-ln, .05, y)])       # y por fuera del tramo recto, que mira a la plaza
    celosia(B, en(u1, v + .11 + an), en(W, v + .11 + an), y)
    celosia(B, en(W - .06, v + an), en(W - .06, .05), y)
    # coberturas arriba: armarios de instalaciones y jardineras de obra
    for u, h, L_ in ((5.2, 1.15, 1.2), (12.0, 1.15, 1.2), (18.6, 1.15, 1.2), (24.0, 1.15, 1.2)):
        caja(B, 'mp_enfoscado', fr, u - L_ / 2, u + L_ / 2, y, y + h, v - .52, v - .15, K.enf('#c3c0b4'), 'frltk', 'lm', ctx=ctx, cubre='k', sup='plaster')
        no_se_sube(B, fr, u - L_ / 2, u + L_ / 2, y + h, v - .52, v - .15)
    for u in (8.0, 22.0):
        p = fr.p(u, y + 2.7, .02)
        B.box_frame('emit' if ctx.noche else 'flat', fr, u - .15, u + .15, y + 2.6, y + 2.75, 0, .08, (1.0, .86, .62, .16) if ctx.noche else K.liso('#dedbd0', .4), 'nb' if ctx.noche else 'vc', 'frltb')
        if ctx.noche:
            import fotometria as F
            F.interior(ctx, (p[0] + fr.W[0] * .5, p[1], p[2] + fr.W[2] * .5), 'portal', 900, 3000)
    B.probes.append((*en(15, v / 2)[:1], y + 1.5, en(15, v / 2)[1]))


# ================================================================== casas de la calle de Tortosa, lado norte
def casa_702(O):
    """Casa de tres alturas en la esquina con la avenida."""
    R = '6820702CF2462S'
    com = dict(color='#e6cdb4', zoc='#a5826a', carp='#5b3a26', luces=.35)
    O.parte(R + '_part1', 2.57, peto=.12, caras='', **com)
    a = O.parte(R + '_part2', 6.42, n=2, peto=.45, paso=2.8, puerta=[(-.9, 29.72)], balcon='s', **com)
    O.parte(R + '_part3', 8.40, n=3, teja='cuatro', vuelo=.45, paso=2.5, **com)
    O.parte(R + '_part4', 5.60, n=2, peto=.40, paso=2.6, **com)
    O.luego(balcones, a, (-5.1, 30.55), [(.3, -.3)], (1,), 1.0)


def casas_703(O):
    """Dos casitas iguales en fila."""
    R = '6820703CF2461N'
    O.parte(R + '_part1', 4.20, color='#efe9da', zoc='#9c8f78', teja='alero', peto=.25, vuelo=.45, paso=2.9, caras='nse', puerta=[(-26.4, 25.45)])
    O.parte(R + '_part2', 4.09, color='#e3cfa6', zoc='#9c8f78', teja='alero', peto=.25, vuelo=.45, paso=2.9, caras='nse', puerta=[(-20.0, 25.65)])


def casa_704(O):
    R = '6820704CF2461N'
    a = O.parte(R + '_part1', 6.08, n=2, color='#e9dfd0', zoc='#8f8578', peto=.45, paso=2.8, balcon='s', puerta=[(-38.5, 30.2)])
    O.parte(R + '_part2', 4.92, color='#e9dfd0', zoc='#8f8578', peto=.35, caras='es', paso=2.6, an=1.5)
    O.luego(balcones, a, (-38.5, 30.2), [(.3, -.3)], (1,), 1.1)


EDIFICIOS = {APARTAMENTOS: apartamentos, BAR: bar, SERVICIOS: servicios, '6820702CF2462S': casa_702, '6820703CF2461N': casas_703, '6820704CF2461N': casa_704}

