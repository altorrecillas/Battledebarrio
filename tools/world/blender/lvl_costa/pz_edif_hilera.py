"""Hilera norte de la plaza: el arco de locales con su alero de teja, la pizzería en la que se entra (extremo este), el local trasero y el vivero.
Medidas del Catastro y del LiDAR; nombres, colores y distribución, inventados."""
import math

from . import base as b
from . import carpinteria as K
from .pz_edif_comun import T_CHAPA, caja, luminarias, marco_xz, toldo, umbral

REF = '6721501CF2462S'
# ------------------------------------------------------------------ medidas
PISO, CUBIERTA = 24.30, 28.88                                 # piso de los locales; cubierta del arco (LiDAR)
CREMA, PIEDRA = '#efe4cb', '#9b8563'
# contorno del arco partido en dos: nave y locales | pizzería. El corte va de (46,99, −113,97) a (50,29, −121,72)
ARCO = [(34.14, -135.52), (34.24, -154.32), (44.84, -154.20), (44.60, -140.54), (46.42, -140.53), (46.39, -134.93), (44.39, -134.95), (44.25, -129.44), (43.84, -128.60), (51.40, -124.96), (49.88, -122.00), (50.29, -121.72),
        (46.99, -113.97), (44.96, -115.00), (41.90, -116.75), (37.16, -118.63), (33.85, -119.62), (33.93, -129.60), (35.31, -129.56), (35.51, -135.54)]
PIZZERIA = [(53.97, -121.15), (60.10, -116.73), (53.25, -110.00), (48.53, -113.14), (46.99, -113.97), (50.29, -121.72), (51.66, -123.51)]
TECHO = 3.05
PUERTAS = [((50.9, -111.56), 1.80, 2.20), ((57.0, -113.68), 1.80, 2.20)]             # a la plaza y al lateral de la calle
LUNAS = [((52.5, -110.50), 1.0), ((49.35, -112.60), 1.0), ((55.0, -111.72), 1.7), ((58.95, -115.60), 1.5)]


def hilera(O):
    toldo_azul, toldo_rojo = ('#2f5f93', '#e9e4d6'), ('#8f3b2e', '#e9dcc0')
    O.cuerpo(REF + '_part1', ARCO, y=PISO, alto=CUBIERTA - PISO, peto=.35, color=CREMA, zoc=PIEDRA, zoc_h=.6, teja='alero', vuelo=.85, pend=.42, caras='oe', paso=3.4, an=1.3, hv=(1.05, 1.2), tinte_cub=(1.05, .78, .62, 1),
             extra=[((46.0, -114.5), 'p', 1.0, .02, 2.1, dict(vidrio=True, color='#5b3a26')), ((43.4, -115.9), 'e', 2.7, .02, 2.45, dict(puerta=0, rotulo='f_ones', luz=True)),
                    ((40.6, -117.25), 'e', 2.1, .02, 2.45, dict(rotulo='f_sindria', toldo=toldo_rojo, luz=False)), ((38.2, -118.2), 'g', 1.6, .02, 2.35, dict(pintada='pintada_a')),
                    ((35.5, -119.12), 'e', 2.6, .02, 2.45, dict(puerta=1, rotulo='f_roda', toldo=toldo_azul, luz=True)), ((33.86, -122.4), 'e', 2.4, .02, 2.4, dict(luz=True, toldo=toldo_azul)),
                    ((34.2, -139.5), 'g', 2.6, .02, 2.6, dict(color='#6f8a86')), ((44.3, -132.0), 'p', 1.0, .02, 2.1, dict(color='#6d7377'))])
    p = O.cuerpo(REF + '_part1p', PIZZERIA, y=PISO, alto=CUBIERTA - PISO, peto=.35, color='#ead2a6', zoc=PIEDRA, zoc_h=.6, teja='alero', vuelo=.85, pend=.42, caras='', tinte_cub=(1.05, .78, .62, 1),
                 extra=[(q, 'x', w, 0.0, h, dict(color='#4a2c1c')) for q, w, h in PUERTAS] + [(q, 'y', w, .85, 1.55, dict(color='#4a2c1c', lum=60.0)) for q, w in LUNAS],
                 interior=dict(muro=.26, techo=TECHO, pared=(.93, .84, .68, 1), tinte_suelo=(.88, .72, .60, 1)))
    # el alero de la pizzería mira a la plaza y al lateral
    p.caras = (1, 2, 3)
    O.cuerpos[-2].caras = (12, 13, 14, 15, 16, 'o', 'e')
    O.parte(REF + '_part6', 8.32, peto=.10, color='#d9c7a3', caras='', tinte_cub=(.95, .60, .46, 1))                     # torreta de la chimenea
    O.parte(REF + '_part2', 4.24, peto=.35, color='#e9d8bb', caras='no', paso=3.2, zoc=PIEDRA,
            extra=[((62.0, -118.6), 'e', 2.6, .02, 2.5, dict(rotulo='f_salobre', puerta=0, luz=True)), ((65.0, -121.6), 'g', 2.4, .02, 2.4, dict(color='#8a8f7c', pintada='pintada_b'))])
    # vivero: invernadero de malla, nave de chapa blanca y bancales bajos
    O.parte(REF + '_part3', 4.70, peto=.05, mat='mp_lona', color=(.16, .22, .20, 0.0), zoc=None, caras='', tinte_cub=(.35, .40, .38, 1), extra=[((57.0, -149.0), 'g', 3.0, .02, 2.8, dict(color='#33403b'))])
    O.parte(REF + '_part4', 4.76, peto=.10, mat=T_CHAPA, color='#d5d9d8', zoc=None, caras='', tinte_cub=(1.6, 1.6, 1.58, 1),
            extra=[((63.0, -138.0), 'g', 3.4, .02, 3.0, dict(color='#7f8a80')), ((72.0, -137.7), 'e', 3.0, .3, 2.2, dict(luz=False)), ((59.0, -141.5), 'p', 1.0, None, None)])
    O.parte(REF + '_part5', 1.09, peto=0.0, color='#a89a80', zoc=None, caras='', topa=0.0)
    O.luego(_pizzeria, p)


def _pizzeria(O, c):
    B, ctx, y = O.B, O.ctx, PISO
    for q, w, _ in PUERTAS:
        i, u = O.cerca(c, q)
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        umbral(B, ctx, fr, u - w / 2, u + w / 2, y)
        if i == O.cerca(c, PUERTAS[0][0])[0]:
            K.letras(B, 'FORN DE SAL', fr.sub(W * .5 - 1.75, y + 2.72, .02), .34, .04, '#7a2f1c', 'romana', .02, ancho=3.5)
            toldo(B, fr, .35, W - .35, y + 2.62, b.azar('pizza'), 1.1, ('#8f2f26', '#efe2c6'))
    # cocina abierta detrás del mostrador: horno de leña en la esquina
    m = marco_xz((52.7, -117.3), (.919, .393), y)                                   # mostrador, con paso de más de dos metros por los dos lados
    caja(B, 'mp_ladrillo', m, -1.7, 1.7, 0, 1.08, -.30, .30, (1.3, 1.2, 1.1, 1), 'frltk', ctx=ctx, cubre='fk', sup='brick')
    B.box_frame('mp_madera', m, -1.75, 1.75, 1.08, 1.13, -.36, .36, (1.5, 1.2, 1.0, 1), 'vc', 'frltkb')
    e = marco_xz((57.55, -118.25), (.811, .585), y)                                 # estantería contra el muro del fondo
    caja(B, 'mp_madera', e, -1.3, 1.3, 0, 2.0, -.02, .36, (1.6, 1.3, 1.05, 1), 'frltk', sup='wood')
    h = marco_xz((52.15, -121.55), (.81, .586), y)                                  # horno
    caja(B, 'mp_ladrillo', h, -.9, .9, 0, 1.9, -.7, .7, (1.1, .95, .85, 1), 'frltk', sup='brick')
    B.box_frame('emit', h, -.35, .35, 1.0, 1.35, .70, .71, (1.0, .42, .10, .10 if ctx.noche else .03), 'nb', 'f')
    for i, (x, z, g) in enumerate(((53.6, -112.9, .3), (57.7, -116.4, .6), (48.9, -116.6, .5), (48.7, -114.7, .1))):       # mesas; dos volcadas dan cobertura
        f = marco_xz((x, z), (math.cos(g), math.sin(g)), y)
        if i in (1, 3):
            caja(B, 'mp_madera', f, -.6, .6, 0, .86, -.05, .05, (1.4, 1.1, .9, 1), 'frltk', 'vc', ctx=ctx, cubre='fk')
        else:
            K.mesa(B, f, .80, '#8a5a38')
            B.collider_obox([x, y, z], [.8, .75, .8], -g, 'wood')
    luminarias(B, ctx, [(51.5, -113.4), (55.3, -113.8), (53.6, -116.4), (54.4, -119.3)], y + TECHO, 2600, 1500, 'bar', .7, (.84, .55), .22)
    B.probes += [(52.5, y + 1.5, -114.5), (54.5, y + 1.5, -119.0)]


EDIFICIOS = {REF: hilera}

