"""Casas y bloques de las dos avenidas y de la calle de Tortosa: la avenida de Barcelona (suroeste), los chalets del lado este y los bloques de la bajada
al mar. Cada función es un edificio, con su planta del Catastro y sus alturas arriba; fachadas, colores y huecos son inventados."""
from . import carpinteria as K
from .pz_edif_comun import BLANCA, GRAVA, RASILLA, T_CHAPA, aires, balcones

LUNA = dict(luz=False, sucio=.2)                              # tiendas con fondo: lo de detrás del vidrio y el rótulo los pone pz_v_casas.py
TOLDOS = (('#8f3b2e', '#e9dcc0'), ('#4f6b4a', '#ece4cf'), ('#2f5f73', '#e9e2cf'))


# ================================================================== avenida de Barcelona, suroeste
def casa_banda_rosa(O):
    """Dos plantas con una banda rosa en la fachada; caseta al fondo del jardín."""
    R, ALTO = '6720205CF2462S', 6.89
    O.parte(R + '_part1', 3.16, color='#e6dcc6', caras='s', paso=3.2, puerta='s', tinte_cub=RASILLA)
    c = O.parte(R + '_part2', ALTO, n=2, pb=3.4, peto=.45, color='#efe6dc', zoc='#8f6f62', caras='neo', paso=2.7, balcon='', tinte_cub=RASILLA,
                extra=[((-66.6, -105.9), 'e', 3.2, None, 2.5, dict(luz=False, puerta=1, toldo=TOLDOS[0])), ((-71.8, -108.6), 'e', 2.6, None, 2.5, dict(luz=False, puerta=0)),
                       ((-66.6, -105.9), 'b', 1.8, 3.5, 2.1), ((-71.8, -108.6), 'b', 1.8, 3.5, 2.1)])
    O.luego(balcones, c, (-66.6, -105.9), [(.4, -.4)], (1,), 1.0, K.enf('#d98f8a'))
    O.luego(balcones, c, (-71.8, -108.6), [(.4, -.6)], (1,), .9, K.enf('#d98f8a'))


def casa_coral(O):
    """Cuerpo alargado de dos plantas con local delante, almacenes detrás y dos pasillos techados a los lados."""
    R = '6720207CF2462S'
    com = dict(color='#e8a58c', zoc='#a86a56', carp='#efeae0')
    O.parte(R + '_part1', 3.05, color='#e9dfd0', caras='n', puerta='n', tinte_cub=RASILLA)                 # la copa que le cae encima falseaba la altura
    O.parte(R + '_part2', 3.06, peto=.10, mat=T_CHAPA, color='#c9cdca', zoc=None, caras='', extra=[('s', 1.5, 'g', 2.4, None, 2.5)])
    O.parte(R + '_part3', 6.42, n=2, pb=3.2, peto=.40, paso=2.9, caras='eo', balcon='', tinte_cub=(1.0, .66, .52, 1), **com)
    O.parte(R + '_part4', 6.39, n=2, pb=3.2, peto=.40, caras='', tinte_cub=(1.0, .66, .52, 1), **com)
    O.parte(R + '_part5', 4.63, n=1, peto=.35, caras='e', tinte_cub=(1.0, .66, .52, 1), extra=[((-88.0, -111.1), 'e', 2.3, None, 2.5, dict(luz=False, puerta=0, toldo=TOLDOS[1])), ((-85.1, -110.4), 'e', 2.4, None, 2.5, dict(luz=False))], **com)
    O.parte(R + '_part6', 2.95, peto=.10, mat=T_CHAPA, color='#c9cdca', zoc=None, caras='', extra=[('s', 1.3, 'g', 2.0, None, 2.4, dict(color='#6f8a86'))])


def estanco(O):
    """Esquina con la calle de la Marina: patio con arcada, casa de dos plantas y estanco a la avenida."""
    R = '6720208CF2462S'
    com = dict(color='#efe9da', zoc='#9c8468')
    O.parte(R + '_part1', 3.24, peto=.30, paso=3.3, caras='neo', extra=[((-99.6, -114.0), 'e', 2.6, None, 2.4, dict(luz=False, puerta=0)), ((-104.0, -115.1), 'g', 2.4, None, 2.4, dict(pintada='pintada_b')), ((-108.2, -116.1), 'e', 2.4, None, 2.4, dict(luz=False, toldo=TOLDOS[2]))], **com)
    O.parte(R + '_part2', 6.28, n=2, peto=.20, caras='', **com)
    O.parte(R + '_part3', 7.10, n=2, pb=3.5, peto=.45, paso=2.9, balcon='s', caras='nseo', **com)


# ================================================================== lado este de la avenida del Mar, entre la plaza y Tortosa
def chalet_103(O):
    """Casa baja de la esquina, con caseta en el jardín."""
    R = '6921103CF2462S'
    O.parte(R + '_part1', 3.10, color='#ead9bd', zoc='#a5826a', teja='cuatro', vuelo=.45, pend=.30, paso=3.0, puerta='o')
    O.parte(R + '_part2', 1.98, peto=.10, color='#d9d0bd', caras='', extra=[('s', 1.5, 'p', .9, None, 1.8)])


def chalet_101(O):
    R = '6921101CF2462S'
    O.parte(R + '_part1', 2.40, peto=.10, color='#d9d0bd', caras='', puerta='o')                            # trastero bajo los pinos: 2,4 m
    O.parte(R + '_part2', 3.30, color='#efe6d0', zoc='#a08f78', teja='cuatro', vuelo=.45, pend=.30, paso=3.0, puerta='s')
    O.parte(R + '_part3', 3.23, peto=.20, color='#efe6d0', zoc='#a08f78', caras='n', paso=2.8)


def chalets_102(O):
    """Tres viviendas en hilera partidas en cuerpos: tres de dos plantas y sus porches y cocheras."""
    R = '6921102CF2462S'
    com = dict(zoc='#a5826a', tinte_cub=RASILLA)
    O.parte(R + '_part1', 3.20, clase='techado', mat='mp_madera', color=(1.2, .95, .75, 1))
    for k, h, col in ((2, 3.12, '#e6cdb4'), (3, 4.07, '#e6cdb4'), (4, 3.29, '#ece8df'), (5, 3.19, '#dcc9a4'), (6, 3.56, '#dcc9a4')):
        O.parte(f'{R}_part{k}', h, peto=.20, color=col, caras='no' if k != 6 else 's', paso=2.6, **com)
    O.parte(R + '_part7', 5.30, n=2, pb=2.8, piso=2.6, color='#e6cdb4', teja='cuatro', vuelo=.35, paso=2.6, puerta=[(59.4, 7.5)], **com)
    O.parte(R + '_part8', 5.64, n=2, pb=2.85, piso=2.6, peto=.30, color='#ece8df', paso=2.6, puerta=[(58.0, 18.0)], **com)
    O.parte(R + '_part9', 5.45, n=2, pb=2.8, piso=2.6, color='#dcc9a4', teja='dos', vuelo=.35, paso=2.6, balcon='s', puerta=[(59.6, 32.3)], **com)


# ================================================================== al sur de Tortosa, lado oeste
def chalet_505(O):
    R = '6818505CF2461N'
    com = dict(color='#e6b79a', zoc='#a5826a')
    O.parte(R + '_part1', 2.62, peto=.20, caras='es', paso=3.2, puerta=[(-89.0, 56.0)], tinte_cub=RASILLA, **com)
    if R + '_part2' in O.cat:
        O.parte(R + '_part2', 2.54, peto=.20, caras='', **com)
    O.parte(R + '_part3', 6.08, n=2, pb=2.9, peto=.35, paso=2.8, tinte_cub=GRAVA, **com)
    O.parte(R + '_part4', 6.77, n=2, pb=2.9, peto=.20, caras='nes', paso=2.2, **com)


def bloque_barranco(O):
    """Bloque en U de cuatro plantas con patio al norte."""
    R, ALTO = '6919207CF2461N', 12.80
    com = dict(n=4, pb=3.2, piso=2.95, color='#e6dcc0', zoc='#8a7a5a', carp='#d8d2c4', luces=.34, tinte_cub=(.80, .42, .32, 1))
    a = O.parte(R + '_part2', ALTO, peto=.50, paso=2.9, an=1.4, balcon='s', puerta=[(-39.4, 71.5)], puerta_col='#3b4a50', **com)
    O.parte(R + '_part1', 10.44, peto=.40, caras='', **com)
    O.luego(balcones, a, (-39.0, 76.3), [(.3, 7.8), (8.4, -.3)], (1, 2, 3), 1.25)
    for p in ((-50.55, 57.0), (-49.0, 64.0), (-47.75, 71.5), (-27.9, 57.5), (-29.3, 64.5), (-31.1, 72.0)):
        O.luego(balcones, a, p, [(1.0, -1.0)], (1, 2, 3), 1.05)


def bloque_tortosa(O):
    """Cuatro plantas en la esquina de Tortosa con la avenida; terrazas corridas al sur."""
    R = '6919208CF2461N'
    com = dict(pb=3.3, piso=2.80, color='#ece0ca', zoc='#a0604a', carp='#6b4a34', persiana='#b9a58a', luces=.34, tinte_cub=RASILLA)
    O.parte(R + '_part1', 11.14, n=3, peto=.40, paso=2.6, balcon='e', caras='nes', extra=[((3.8, 53.0), 'y', 2.2, None, 2.5, LUNA)], **com)
    O.parte(R + '_part3', 8.75, n=3, peto=.30, caras='', **com)
    O.parte(R + '_part4', 8.72, n=3, peto=.40, paso=2.7, caras='nso', **com)
    c = O.parte(R + '_part5', 11.82, n=4, peto=.50, paso=2.75, balcon='ns', caras='ns', puerta_col='#3b4a50',
                extra=[((-3.0, 50.1), 'y', 3.2, None, 2.5, LUNA), ((-7.0, 50.0), 'p', 1.3, None, 2.3, dict(vidrio=True, color='#3b4a50')), ((-10.8, 49.95), 'g', 3.0, None, 2.6, dict(pintada='pintada_a'))], **com)
    for k in (2, 6):                                          # bandejas de terrazas
        O.parte(f'{R}_part{k}', 11.70, clase='terrazas', n=3, **{**com, 'color': '#f1ece0'})
    O.luego(balcones, c, (-6.0, 50.04), [(.5, 6.6), (7.6, -.5)], (1, 2, 3), 1.0, K.enf('#efe4cc'))


def bloque_mar_o(O):
    """Cinco plantas escalonadas, con castillete; planta en T hacia el jardín."""
    R = '6919201CF2461N'
    com = dict(pb=3.0, piso=2.70, color='#efe5cd', zoc='#6f8f99', carp='#d8dcdc', luces=.34, tinte_cub=BLANCA)
    c = O.parte(R + '_part1', 13.86, n=5, peto=.45, paso=2.7, balcon='es', puerta=[(-14.0, 69.55)], puerta_col='#3b4a50', extra=[((-1.0, 69.8), 'g', 2.8, None, 2.4), ((2.4, 69.9), 'g', 2.2, None, 2.4)], **com)
    O.parte(R + '_part2', 16.34, n=6, peto=.30, caras='n', paso=2.4, an=.9, **com)
    O.parte(R + '_part3', 16.48, peto=.12, caras='', **com)
    for p in ((-7.4, 83.2), (-.8, 77.87), (-13.8, 77.55), (3.8, 72.0), (2.8, 74.25)):
        O.luego(balcones, c, p, [(.25, -.25)], (1, 2, 3, 4), 1.15, K.enf('#a9c6cb'))


def chalet_202(O):
    O.parte('6919202CF2461N_part1', 3.46, peto=.30, color='#e9d3b0', zoc='#a5826a', paso=2.9, teja='alero', vuelo=.45, puerta=[(4.3, 98.0)])


def chalet_203(O):
    R = '6919203CF2461N'
    O.parte(R + '_part1', 3.80, clase='techado', mat='mp_madera', color=(1.2, .95, .75, 1))
    O.parte(R + '_part2', 3.32, peto=.35, color='#e8b99a', zoc='#a86a56', paso=2.9, puerta=[(3.2, 109.5)], tinte_cub=RASILLA)


def chalet_204(O):
    R = '6919204CF2461N'
    O.parte(R + '_part1', 6.45, n=2, pb=3.0, color='#ece8df', zoc='#8f8578', teja='cuatro', vuelo=.45, paso=2.9, balcon='s', puerta='s')
    O.parte(R + '_part2', 6.40, n=2, pb=3.0, peto=.20, color='#ece8df', zoc='#8f8578', caras='s')


def chalet_205(O):
    R = '6919205CF2461N'
    O.parte(R + '_part1', 4.10, color='#efe0c4', zoc='#a5826a', teja='cuatro', vuelo=.45, pend=.28, paso=3.1, hv=(1.1, 1.35), puerta='s')
    O.parte(R + '_part2', 4.75, peto=.35, color='#efe0c4', zoc='#a5826a', caras='es', paso=2.9, hv=(1.1, 1.35))
    O.parte(R + '_part3', 2.80, peto=.15, color='#d9c4a0', caras='', extra=[((-23.4, 84.6), 'g', 2.4, None, 2.2, dict(color='#7a5a3a'))])


def chalet_206(O):
    R = '6919206CF2461N'
    O.parte(R + '_part1', 4.44, peto=.35, color='#d3dfe0', zoc='#5f7f8f', paso=3.1, hv=(1.1, 1.35), puerta='e', tinte_cub=GRAVA)
    O.parte(R + '_part2', 4.72, peto=.25, color='#d3dfe0', zoc='#5f7f8f', caras='s', paso=3.0, hv=(1.1, 1.35))
    O.parte(R + '_part3', 3.18, peto=.15, color='#d9d0bd', caras='', extra=[('s', 3.0, 'g', 2.4, None, 2.2)])


# ================================================================== al sur de Tortosa, lado este
def casa_607(O):
    """Casa grande de la esquina: planta baja saliente con soportal hacia la avenida, dos plantas y un cuerpo curvo al sur."""
    R = '6920607CF2462S'
    com = dict(color='#eee6d4', zoc='#a5604a', carp='#4b6a5e', persiana='#6f8a78', tinte_cub=RASILLA)
    O.parte(R + '_part1', 2.76, peto=.30, caras='', extra=[((31.4, 58.0), 'e', 2.8, None, 2.2, dict(luz=False)), ((31.35, 54.0), 'y', 2.8, None, 2.2, LUNA), ((31.3, 50.2), 'g', 2.4, None, 2.2), ((35.6, 46.95), 'y', 3.0, None, 2.2, LUNA)], **com)
    O.parte(R + '_part2', 2.34, peto=.10, caras='', **com)
    O.parte(R + '_part3', 6.14, n=2, pb=3.0, peto=.40, paso=2.8, balcon='o', puerta=[(43.4, 56.0)], **com)
    O.parte(R + '_part4', 7.94, peto=.15, caras='', **com)
    O.parte(R + '_part5', 5.98, n=2, pb=3.0, peto=.40, paso=2.2, an=1.3, **com)


def casa_608(O):
    R = '6920608CF2462S'
    O.parte(R + '_part1', 3.88, peto=.15, color='#dcc9a4', caras='')
    O.parte(R + '_part2', 6.10, n=2, pb=3.1, color='#e9cdb0', zoc='#8f5a44', carp='#efe9da', persiana='#e6dfcf', teja='cuatro', vuelo=.45, paso=2.8, balcon='n', puerta='n')


def chalet_609(O):
    """Las copas falseaban el cuerpo principal: 4,3 m."""
    R = '6920609CF2462S'
    O.parte(R + '_part1', 4.30, peto=.40, color='#e8c7a0', zoc='#a5826a', paso=3.0, hv=(1.1, 1.3), puerta='n', tinte_cub=RASILLA)
    O.parte(R + '_part2', 4.07, peto=.30, color='#e8c7a0', zoc='#a5826a', caras='es', paso=2.9, hv=(1.1, 1.3))
    O.parte(R + '_part3', 3.47, peto=.15, color='#d9d0bd', caras='', extra=[('n', 1.7, 'g', 2.4, None, 2.3)])


def chalet_610(O):
    R = '6920610CF2462S'
    O.parte(R + '_part1', 4.30, peto=.40, color='#e0d2bd', zoc='#8f8578', paso=3.0, hv=(1.1, 1.3), puerta=[(80.0, 51.7)], tinte_cub=RASILLA)
    O.parte(R + '_part2', 3.60, peto=.15, color='#d9d0bd', caras='', extra=[('n', 1.4, 'g', 2.2, None, 2.3)])
    O.parte(R + '_part3', 3.50, clase='techado', mat='mp_enfoscado', color='#e0d2bd')
    O.parte(R + '_part4', 4.28, peto=.25, color='#e0d2bd', zoc='#8f8578', caras='es', paso=2.6)


def casa_614(O):
    """Fila de cocheras entre dos calles de paso: 2,8 m."""
    O.parte('6920614CF2462S_part1', 2.80, peto=.20, color='#d6cbb6', zoc='#9c8f78', caras='', tinte_cub=(.80, .42, .32, 1),
                extra=[((34.2 + 4.0 * k, 73.3), 'g', 2.8, None, 2.2, dict(color=('#7a8a80', '#8d9193', '#6f5a48')[k % 3])) for k in range(5)] + [((31.8, 76.0), 'p', 1.0, None, 2.0)])


def bloque_mar_e(O):
    """Cinco plantas con castillete y local bajo de soportal hacia la avenida."""
    R = '6920606CF2462S'
    com = dict(pb=3.2, piso=2.75, color='#ecd9c8', zoc='#8a5a48', carp='#d8d2c4', luces=.34, tinte_cub=(1.15, .92, .76, 1))
    c = O.parte(R + '_part2', 14.14, n=5, peto=.50, paso=2.8, balcon='os', puerta=[(31.6, 93.6)], puerta_col='#3b4a50', extra=[((31.7, 90.0), 'y', 3.4, None, 2.6, LUNA)], **com)
    O.parte(R + '_part1', 13.96, n=5, peto=.40, caras='n', paso=2.6, an=.9, **com)
    O.parte(R + '_part3', 16.64, peto=.20, caras='', **com)
    O.parte(R + '_part4', 14.66, peto=.10, caras='', **com)
    O.parte(R + '_part6', 14.20, peto=.10, caras='', **com)
    O.parte(R + '_part7', 13.82, n=4, clase='terrazas', **{**com, 'color': '#e4d3b6'})
    O.parte(R + '_part5', .55, clase='terrazas', n=0, peto=.90, extra=[((28.35, 88.0), 'x', 1.6, 0, 1)], **{**com, 'pb': 9})      # terraza baja del local
    O.luego(balcones, c, (31.7, 91.9), [(.3, -.3)], (1, 2, 3, 4), 1.35, K.enf('#f1ead9'))
    O.luego(balcones, c, (48.2, 96.7), [(.4, 5.2), (5.8, 10.6), (11.2, -.4)], (1, 2, 3, 4), 1.30, K.enf('#f1ead9'))
    O.luego(balcones, c, (56.4, 89.0), [(1.0, 6.5), (8.4, -1.0)], (1, 2, 3, 4), 1.10, K.enf('#f1ead9'))


def casa_605(O):
    R = '6920605CF2472S'
    com = dict(color='#dfe2cd', zoc='#7d8f6a')
    O.parte(R + '_part1', 2.71, peto=.20, caras='', extra=[((31.5, 101.6), 'g', 2.6, None, 2.2)], **com)
    O.parte(R + '_part2', 6.68, n=2, pb=3.1, peto=.45, paso=2.8, balcon='s', caras='nseo', puerta='n', tinte_cub=RASILLA, **com)
    O.parte(R + '_part3', 2.60, peto=.15, caras='', **com)                                                  # trastero: la copa falseaba la altura
    O.parte(R + '_part4', 3.92, peto=.15, caras='', **com)
    for k in (5, 6):
        O.parte(f'{R}_part{k}', 6.4, clase='terrazas', n=1, pb=3.1, piso=3.0, **com)


def casa_604(O):
    R = '6920604CF2472S'
    O.parte(R + '_part1', 2.82, peto=.15, color='#d9c4a0', caras='', extra=[('s', 1.8, 'g', 2.2, None, 2.2)])
    c = O.parte(R + '_part2', 7.00, n=2, pb=3.2, peto=.45, color='#e9b7a0', zoc='#a86a56', paso=2.9, balcon='s', puerta='s', tinte_cub=(.85, .48, .40, 1))
    O.luego(balcones, c, 's', [(.5, -.5)], (1,), 1.2)
    O.luego(aires, [(63.0, 110.0, 0.0), (68.0, 115.0, 1.57)], c.alero + .02)


EDIFICIOS = {
    '6720205CF2462S': casa_banda_rosa, '6720207CF2462S': casa_coral, '6720208CF2462S': estanco, '6921103CF2462S': chalet_103, '6921101CF2462S': chalet_101, '6921102CF2462S': chalets_102,
    '6818505CF2461N': chalet_505, '6919207CF2461N': bloque_barranco, '6919208CF2461N': bloque_tortosa, '6919201CF2461N': bloque_mar_o, '6919202CF2461N': chalet_202, '6919203CF2461N': chalet_203,
    '6919204CF2461N': chalet_204, '6919205CF2461N': chalet_205, '6919206CF2461N': chalet_206, '6920607CF2462S': casa_607, '6920608CF2462S': casa_608, '6920609CF2462S': chalet_609, '6920610CF2462S': chalet_610,
    '6920614CF2462S': casa_614, '6920606CF2462S': bloque_mar_e, '6920605CF2472S': casa_605, '6920604CF2472S': casa_604,
}
