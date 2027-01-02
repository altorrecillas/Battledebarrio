"""Los bloques del lado de tierra, los que dan de cara a donde se juega: el blanco larguísimo de los toldos verdes (7424201), el de terrazas macizas (7525204), la torre crema (7423306),
el de vigas de hormigón (7423303), la casa blanca (7423304), la villa de adobe (7423305) y las dos casas bajas con teja (7423301 y 7423302)."""
import math

from . import base as b
from . import carpinteria as K
from . import pz_viste as V
from . import cl_edif_comun as E
from .cl_edif_comun import t, flat, caja, quad, quad_h

REFS = ('7424201CF2472S', '7525204CF2472N', '7423301CF2472S', '7423302CF2472S', '7423303CF2472S', '7423304CF2472S', '7423305CF2472S', '7423306CF2472S')
VERDE, TEJA = '#4f7a5c', (1, .95, .9, 1)


def declara(O):
    _blanco(O)
    _terrazas(O)
    _crema(O)
    _vigas(O)
    _blanca(O)
    _adobe(O)
    _bajas(O)


# ------------------------------------------------------------------------------------------------ bloque blanco larguísimo
def _blanco(O):
    bl = '#f2efe7'
    c = O.cuerpo('7424201_largo', [(-87.3, 126.9), (-86.6, 89.2), (-81.0, 89.2), (-81.4, 126.9)], det=1, y=18.55, alto=20.9, n=7, pb=3.1, piso=2.95, peto=.35, color=bl, caras='', sucio=0, zoc=None, choca=True, topa=0, carp='#dfe1df', persiana='#efece2')
    E.viviendas(O, c, 'e', 5.35, (1, 2, 3, 4, 5, 6), 2.5, 1.2)
    O.hueco(c, 'e', lambda W: [W * (i + .5) / 7 for i in (0, 2, 4, 6)], 'h', 3.4, 2.3, (0,), 0, fondo=1.6, dentro='#a59f92')
    O.hueco(c, 'e', lambda W: [W * 3.5 / 7, W * 1.5 / 7], 'p', 2.0, 2.35, portal=True, fondo=.5, color='#3d4143')
    O.hueco(c, 'e', lambda W: [W * 5.5 / 7], 'v', 1.8, 1.2, (0,))
    for cara, us in (('s', (1.5, 4.2)), ('n', (1.5, 4.0))):
        O.hueco(c, cara, list(us), 'v', 1.1, pisos=(0, 1, 2, 3, 4, 5, 6))
    O.cuerpo('7424201_torre', [(-88.6, 114.2), (-91.2, 114.2), (-91.0, 103.0), (-87.1, 103.0), (-87.1, 114.2)], det=2, y=18.9, alto=22.6, n=7, piso=2.95, peto=.4, color=bl, caras='', choca=False)
    O.cuerpo('7424201_bajo', [(-95.2, 123.5), (-88.6, 123.7), (-87.3, 126.9), (-81.4, 126.9), (-81.4, 129.2), (-88.7, 129.1), (-95.2, 128.0)], det=1, y=18.8, alto=2.9, peto=.5, color='#e6dfcf', caras='s', paso=3.4, choca=False)
    O.cuerpo('7424201_anexo', [(-79.9, 104.5), (-76.4, 104.5), (-76.4, 111.0), (-79.9, 111.0)], det=1, y=18.7, alto=2.7, peto=.35, color='#e9e4d8', caras='', choca=False)
    O.luego(_blanco_v, c, _ref='7424201')


def _blanco_v(O, c):
    B = O.B
    bl = '#f2efe7'
    E.galeria(O, c, 'e', [(0, 0)], (1, 2, 3, 4, 5, 6), 1.55, 'barrotes', 1.02, '#2b2d30', canto=bl, losa=.24, separa=5.35, sep_col=bl, toldos=.42, toldo_col=VERDE, vida=.7, det=1, cubre=False)
    # alero en cuña: la losa de cubierta vuela y sube hacia el mar
    E.alero(O, c, 'e', 2.0, .26, bl, c.alero - .05, .42)
    E.alero(O, c, 'ns', .7, .2, bl, c.alero, 0)
    fr, W = O.pano(c, 'e')
    # machones entre viviendas: las pantallas suben enteras por detrás de las barandillas
    for i in range(0, 8):
        u = W * i / 7
        caja(B, 'mp_enfoscado', fr, max(0, u - .09), min(W, u + .09), c.y - .5, c.alero, 0, 1.38 if i in (0, 7) else .55, t('mp_enfoscado', bl), 'frl')
    for cara in 'ns':
        f, L = O.pano(c, cara)
        for pl in range(1, 7):                                                     # las losas se marcan en los testeros
            caja(B, 'mp_enfoscado', f, 0, L, O.piso(c, pl) - .24, O.piso(c, pl), 0, .04, t('mp_enfoscado', '#e3dfd4'), 'ftb', 'vc')
        E.manchas(O, c, cara, 2, fuerza=.5)
    # escalera de la torre trasera, chimeneas de ventilación y antenas
    for z in (93.0, 101.5, 112.0, 120.5):
        B.obox('mp_enfoscado', (-84.3, c.alero, z), (1.3, 1.7, .8), 0, t('mp_enfoscado', '#e3dfd4'), 'vc', 'frlkt')
    E.trastos(O, c, 6, antenas=3)
    # planta baja: zócalo de piedra, buzones y macetones al pie, detrás de la tapia
    for a, e in ((.1, W - .1),):
        caja(B, 'mp_hormigon', fr, a, e, c.y - .5, c.y + .22, 0, .05, t('mp_hormigon', '#b5ab99'), 'ft')


# ------------------------------------------------------------------------------------------------ terrazas macizas
def _terrazas(O):
    """La cara del este es la del Catastro (x −53,1 y −51,1, con el cuerpo de la escalera adelantado): la planta baja va cerrada de punta a punta, que es como se probó el trazado."""
    oc = '#d9ab74'
    R = [(-79.1, 9.4), (-60.5, 9.5), (-60.5, 10.7), (-53.1, 10.7), (-53.1, 17.0), (-51.1, 17.0), (-51.1, 23.5), (-53.2, 23.5), (-53.2, 29.8), (-60.7, 29.8), (-60.7, 30.8), (-79.1, 30.6)]
    c = O.cuerpo('7525204_este', R, det=0, y=18.95, alto=11.7, n=4, pb=3.05, piso=2.88, peto=1.0, color='#efdfbd', caras='', sucio=.5, zoc='#b9a27c', zoc_h=.7, choca=True, topa=0, carp='#e9e4d8', persiana='#e6d9bd')
    d = O.cuerpo('7525204_oeste', [(-91.5, 9.4), (-79.1, 9.4), (-79.1, 30.6), (-91.5, 30.6)], det=1, y=19.15, alto=8.8, n=3, pb=3.05, piso=2.88, peto=1.0, color='#efdfbd', caras='', sucio=0, choca=False, persiana='#e6d9bd')
    a, e, ch, su, no = (O.cerca(c, p)[0] for p in ((-53.1, 14), (-53.2, 26.6), (-51.1, 20.2), (-56.8, 10.7), (-57.0, 29.8)))
    for f in (a, e):
        O.hueco(c, f, [2.0], 'b', 2.4, pisos=(1, 2, 3))
        O.hueco(c, f, [4.9], 'v', 1.2, pisos=(1, 2, 3))
    O.hueco(c, a, [2.0], 'h', 2.7, 2.85, (0,), -.50, fondo=.17, dentro='#3a3733')                          # un local con la persiana echada hasta la acera
    O.hueco(c, a, [5.0], 'v', 1.4, 1.2, (0,), persiana='#d8cdb5')
    O.hueco(c, e, [1.7], 'v', 1.5, 1.2, (0,))
    O.hueco(c, ch, [3.25], 'p', 2.0, 2.3, portal=True, fondo=.5, color='#7b8a92', buzones=True)
    O.hueco(c, ch, [1.5, 5.0], 'v', 1.2, 1.3, (1, 2, 3))
    O.hueco(c, su, [2.0, 5.4], 'v', 1.3, 1.2, (0, 1, 2, 3))
    O.hueco(c, no, [2.0, 5.4], 'v', 1.3, 1.2, (0, 1, 2, 3))
    for q, n in ((c, 4), (d, 3)):
        E.viviendas(O, q, 's', 5.2, tuple(range(1, n)), 2.3, 1.1)
        O.hueco(q, 's', lambda W: [1.6 + 2.9 * i for i in range(int((W - 1.5) / 2.9))], 'v', 1.3, 1.2, (0,))
    O.luego(_terrazas_v, c, d, (a, e, ch, su, no), oc, _ref='7525204')


def _terrazas_v(O, c, d, ar, oc):
    B = O.B
    k = dict(tipo='macizo', alto=1.02, col=oc, canto='#e9d3a6', remate='#ead9b6', toldos=.4, toldo_col='#c98a4a', rayas='#efe3c9', vida=.7)
    E.galeria(O, c, ar[0], [(.0, .0)], (1, 2, 3), 1.35, **k)
    E.galeria(O, c, ar[1], [(.0, .0)], (1, 2, 3), 1.35, **k)
    E.galeria(O, c, 's', [(0, 0)], (1, 2, 3), 1.5, separa=5.2, det=1, **k)
    E.galeria(O, d, 's', [(0, 0)], (1, 2), 1.5, separa=5.2, det=1, **k)
    az = '#8396a3'
    fr, W = O.pano(c, ar[0])
    K.persiana_enrollable(B, fr.sub(.65, c.y - .50, -.085), 2.7, 2.85, 1.0, 'lamas', '#97a3a8', clave=('ter', 'local'), paso=.12)
    for u0, u1 in ((.65, 3.35),):                                                  # umbral, guardapolvo de la persiana y su aplique
        caja(B, 'mp_hormigon', fr, u0 - .05, u1 + .05, c.y - 1.1, c.y - .47, -.16, .05, t('mp_hormigon', '#b9ae98'), 'ftlr', 'vc')
        caja(B, 'mp_enfoscado', fr, u0 - .12, u1 + .12, c.y + 2.35, c.y + 2.62, 0, .07, t('mp_enfoscado', oc), 'flrtb', 'vc')
    V.aplique(O, fr, 2.0, c.y + 2.74)
    fr, W = O.pano(c, ar[1])                                                       # celosía de chapa azul grisácea delante del lavadero de la planta baja
    for i in range(10):
        B.box_frame('mp_chapa', fr, 3.1 + .16 * i, 3.21 + .16 * i, c.y + 1.0, c.y + 2.4, .03, .06, t('mp_chapa', az), 'vc', 'frlt')
    for v in (1.05, 2.3):
        B.box_frame('flat', fr, 3.07, 4.70, c.y + v, c.y + v + .05, .0, .03, flat(az, .5, .7), 'vc', 'ft')
    V.contadores(B, fr, W - 1.2, c.y + .6, 2, ('ter', 1), .5)
    for f, u, n, v, an in ((ar[1], 1.6, 'humitat', .3, 2.2), (ar[0], 4.9, 'esquitx', .2, 1.8), (ar[2], 5.4, 'humitat', .3, 1.8), (ar[3], 3.7, 'humitat', .3, 2.4), (ar[4], 3.7, 'esquitx', .2, 2.2)):
        fr, W = O.pano(c, f)
        K.calca(B, n, fr, u, O.suelo(*[fr.p(u, 0, .3)[q] for q in (0, 2)]) + v, .012, an, .55, .7, trozo=0)
        E.manchas(O, c, f, 2, fuerza=.45)
    fr, W = O.pano(c, ar[2])
    caja(B, 'mp_enfoscado', fr, 1.9, 4.6, c.y + 2.62, c.y + 2.78, 0, .95, t('mp_enfoscado', oc), 'flrtb')     # marquesina del portal
    for f in (ar[3], ar[4]):
        fr, W = O.pano(c, f)
        V.bajante(B, fr, W - .25, c.y - .3, c.alero, '#d5b98c', .07, .05, clave=('ter', f))
    E.caseton(O, c, -68.0, 20.0, 5.0, 4.0, 2.6)
    E.trastos(O, c, 5, antenas=2)


# ------------------------------------------------------------------------------------------------ torre crema junto al paseo
def _crema(O):
    col = '#ead8b2'
    R = [(-36.6, 138.1), (-32.2, 138.1), (-32.1, 137.4), (-29.3, 137.4), (-29.2, 138.1), (-25.1, 138.1), (-25.3, 146.2), (-36.4, 146.3)]
    c = O.cuerpo('7423306_torre', R, det=0, y=18.0, alto=14.2, n=5, pb=2.9, piso=2.8, peto=.9, color=col, caras='', sucio=.5, choca=True, topa=0, carp='#6a4b36', persiana='#8a6a4c')
    for p in ((-34.4, 138.1), (-27.2, 138.1)):
        i = O.cerca(c, p)[0]
        O.hueco(c, i, [2.2], 'b', 2.2, pisos=(1, 2, 3, 4))
        O.hueco(c, i, [2.2], 'v', 1.6, 1.2, (0,))
    i = O.cerca(c, (-30.7, 137.4))[0]
    O.hueco(c, i, [1.4], 'v', .8, 1.0, (1, 2, 3, 4), hojas=1)
    O.hueco(c, i, [1.4], 'p', 1.5, 2.3, portal=True, fondo=.3, color='#5b3a26', buzones=False)
    for q in 'eo':
        O.hueco(c, q, [2.0, 6.0], 'b' if q == 'e' else 'v', 1.9 if q == 'e' else 1.2, pisos=(1, 2, 3, 4))
        O.hueco(c, q, [2.0, 4.1, 6.2], 'v', 1.2, pisos=(0,))
    O.luego(_crema_v, c, _ref='7423306')


def _crema_v(O, c):
    k = dict(tipo='mixto', alto=1.0, col='#f1e6cb', canto='#f1e6cb', remate='#d9c39a', toldos=.45, toldo_col='#b9793f', rayas='#efe3c9', vida=.8)
    for p in ((-34.4, 138.1), (-27.2, 138.1)):
        E.galeria(O, c, p, [(.1, -.1)], (1, 2, 3, 4), 1.1, **k)
    E.galeria(O, c, 'e', [(.3, -.3)], (1, 2, 3, 4), 1.2, **{**k, 'separa': 4.0})
    for cara in 'neo':
        E.manchas(O, c, cara, 2, fuerza=.6)
    E.alero(O, c, 'neo', .35, .14, '#d9c39a', c.cima - .02)
    E.caseton(O, c, -30.5, 142.5, 4.4, 3.2, 2.4)
    E.trastos(O, c, 3, antenas=2)


# ------------------------------------------------------------------------------------------------ ladrillo y crema con vigas de hormigón
def _vigas(O):
    c = O.cuerpo('7423303_vigas', [(-59.3, 149.4), (-44.8, 149.1), (-44.7, 171.6), (-59.3, 171.7)], det=1, y=18.6, alto=12.4, n=4, pb=3.1, piso=3.0, peto=.9, color='#b06a47', mat='mp_ladrillo', caras='', sucio=0, choca=False, carp='#e8e3d6', persiana='#ded5c0')
    E.viviendas(O, c, 'n', 4.8, (1, 2, 3), 2.4, 1.2)
    E.viviendas(O, c, 'e', 5.5, (1, 2, 3), 2.3, 1.2)
    O.hueco(c, 'n', [3.0, 11.6], 'h', 3.2, 2.3, (0,), 0, fondo=1.3, dentro='#8d877b')
    O.hueco(c, 'n', [7.3], 'p', 2.0, 2.35, portal=True, fondo=.5, color='#2b2d30')
    O.hueco(c, 'e', lambda W: [W * (i + .5) / 6 for i in range(6)], 'v', 1.6, 1.2, (0,))
    O.hueco(c, 'o', lambda W: [W * (i + .5) / 6 for i in range(6)], 'v', 1.2, pisos=(1, 2, 3))
    O.luego(_vigas_v, c, _ref='7423303')


def _vigas_v(O, c):
    B = O.B
    cr, ho = '#ecdfc4', t('mp_hormigon', '#b9b0a0')
    for cara, v in (('n', 1.35), ('e', 1.4)):
        E.galeria(O, c, cara, [(.2, -.2)], (1, 2, 3), v, 'barrotes', 1.0, '#232527', canto=cr, losa=.30, separa=4.8 if cara == 'n' else 5.5, sep_col=cr, toldos=.3, toldo_col='#8f8a5c', vida=.7, lados='lr')
        fr, W = O.pano(c, cara)
        n = 3 if cara == 'n' else 4
        for i in range(n + 1):                                                     # vigas vistas que asoman y pilares por delante
            u = .2 + (W - .4) * i / n
            for pl in range(1, 5):
                y = O.piso(c, pl) if pl < 4 else c.alero + .06
                caja(B, 'mp_hormigon', fr, u - .14, u + .14, y - .52, y - .28, 0, v + .35, ho, 'frlb', 'vc')
            caja(B, 'mp_hormigon', fr, u - .14, u + .14, 18.0, c.alero, v - .28, v - .02, ho, 'frlk')
        caja(B, 'mp_enfoscado', fr, 0, W, c.alero - .1, c.cima + .02, 0, .05, t('mp_enfoscado', cr), 'ftb')
    E.caseton(O, c, -52.0, 160.0, 5.0, 4.0, 2.6, col='#ecdfc4')
    E.trastos(O, c, 5, antenas=2)


# ------------------------------------------------------------------------------------------------ casa blanca y villa de adobe
def _blanca(O):
    bl = '#efece4'
    c = O.cuerpo('7423304_blanca', [(-73.5, 153.5), (-65.2, 153.3), (-65.2, 163.0), (-73.5, 163.2)], det=0, y=18.7, alto=10.3, n=3, pb=3.2, piso=3.3, peto=.95, color=bl, caras='', sucio=.5, choca=True, topa=0, carp='#35383b', persiana=None)
    O.hueco(c, 'n', [2.3], 'b', 2.9, 2.3, (1, 2), hojas=3)
    O.hueco(c, 'n', [6.2], 'v', 1.5, 1.5, (0, 1, 2), v0=.8)
    O.hueco(c, 'n', [2.3], 'g', 3.0, 2.4, (0,), 0, color='#8f979a', mat='mp_ondulada')
    O.hueco(c, 'n', [4.5], 'p', 1.05, 2.2)
    O.hueco(c, 'e', [2.0, 5.2, 8.0], 'v', 1.3, 1.4, (0, 1, 2), v0=.9)
    O.hueco(c, 'o', [2.5, 6.5], 'v', 1.3, 1.4, (1, 2), v0=.9)
    O.cuerpo('7423304_cola', [(-72.4, 163.1), (-66.0, 163.0), (-65.8, 173.7), (-72.4, 173.9)], det=2, y=18.6, alto=9.6, n=3, pb=3.0, piso=3.0, peto=.7, color=bl, caras='oe', carp='#35383b', persiana=None, choca=False)

    def viste(O):
        E.galeria(O, c, 'n', [(.3, 4.3)], (1, 2), 1.25, 'vidrio', 1.0, '#a9cdd0', canto=bl, losa=.26, toldos=0, vida=.9, lados='lr', remate='#3a3d40')
        fr, W = O.pano(c, 'n')
        for i, h in enumerate(c.extra):
            if h[2] == 'p':
                V.aplique(O, fr, h[1] + .95, c.y + 1.9)
        E.manchas(O, c, 'n', 2, fuerza=.5)
        E.trastos(O, c, 2, antenas=1)
    O.luego(viste, _ref='7423304')


def _adobe(O):
    col = '#cdae80'
    c = O.cuerpo('7423305_villa', [(-90.9, 153.5), (-81.2, 153.5), (-81.4, 161.0), (-81.3, 176.3), (-91.4, 176.2)], det=0, y=19.1, alto=6.5, n=2, pb=3.2, piso=3.1, peto=.55, color=col, caras='', sucio=.5, choca=True, topa=0, carp='#5b3a26', persiana='#6a4a33')
    O.hueco(c, 'n', [2.2, 7.4], 'v', 1.3, 1.3, (0, 1))
    O.hueco(c, 'n', [4.8], 'p', 1.2, 2.25, color='#5b3a26')
    O.hueco(c, 'n', [4.8], 'b', 1.6, pisos=(1,))
    O.hueco(c, 'e', [2.0, 5.5, 9.0, 13.0, 18.0], 'v', 1.2, 1.3, (0, 1))
    d = O.cuerpo('7423305_torreon', [(-92.3, 156.0), (-87.9, 156.0), (-87.9, 161.5), (-92.3, 161.5)], det=1, y=19.3, alto=9.4, n=3, pb=3.1, piso=3.1, teja='cuatro', vuelo=.45, color=col, caras='ne', paso=3.0, carp='#5b3a26', persiana='#6a4a33', choca=False)

    def viste(O):
        B = O.B
        fr, W = O.pano(c, 'n')
        E.galeria(O, c, 'n', [(3.5, 6.1)], (1,), .9, 'balaustre', .95, '#e2c99c', canto='#e2c99c', losa=.2, vida=1, toldos=0, det=0, cubre=False)
        for i in range(9):                                                         # cabezas de viga
            u = .5 + (W - 1.0) * i / 8
            B.cylinder('mp_madera', fr.p(u, c.alero - .18, 0), .075, .34, 7, t('mp_madera', '#6a4a33'), 'vc', (False, True), axis=fr.W)
        caja(B, 'mp_teja', fr, -.05, W + .05, c.cima, c.cima + .06, -.3, .12, t('mp_teja', '#b06a4b'), 'ftk')
        V.aplique(O, fr, 3.9, c.y + 2.0, tipo='farol')
    O.luego(viste, _ref='7423305')
    del d


# ------------------------------------------------------------------------------------------------ casas bajas con teja
def _bajas(O):
    bl, am = '#efe7d6', '#e6d2a6'
    a = O.cuerpo('7423301_norte', [(-16.7, 138.5), (-13.6, 138.5), (-13.5, 143.2), (-9.0, 143.3), (-9.0, 151.8), (-16.7, 151.8)], det=0, y=17.7, alto=3.3, teja='cuatro', vuelo=.4, color=bl, caras='', sucio=.5, zoc='#b98f6b', zoc_h=.6, choca=True, topa=0, carp='#5d4030', persiana='#6d4f3a')
    O.hueco(a, (-15.2, 138.5), [1.5], 'v', 1.3)
    O.hueco(a, (-11.2, 143.3), [2.2], 'b', 1.8)
    O.hueco(a, 'e', [1.6, 5.2], 'v', 1.3)
    O.hueco(a, 'o', [2.5, 7.0, 10.5], 'v', 1.1)
    d = O.cuerpo('7423301_sur', [(-14.6, 151.8), (-.9, 151.8), (-.7, 158.1), (-5.6, 158.3), (-5.6, 162.2), (-14.6, 162.3)], det=1, y=17.5, alto=3.1, teja='cuatro', vuelo=.45, color=bl, caras='nseo', paso=3.2, carp='#5d4030', persiana='#6d4f3a', choca=True, topa=0)
    e = O.cuerpo('7423302_casa', [(-38.8, 165.8), (-28.3, 156.3), (-23.6, 161.5), (-34.0, 171.1)], det=1, y=18.1, alto=3.3, teja='cuatro', vuelo=.45, color=am, caras='nseo', paso=3.0, carp='#3b2a22', persiana='#4b3528', choca=False)

    def viste(O):
        B = O.B
        E.chimenea(B, -12.2, 147.0, 20.6, 23.3)
        E.chimenea(B, -4.0, 155.5, 20.2, 22.8)
        E.chimenea(B, -32.0, 163.8, 21.0, 23.8, giro=.73)
        fr, W = O.pano(a, 'e')
        for i in range(4):                                                         # porche de madera hacia el jardín, al otro lado de la tapia
            p = fr.p(W * i / 3 * .96 + .15, 0, 2.3)
            B.obox('mp_madera', (p[0], 17.2, p[2]), (.14, 2.7, .14), 0, t('mp_madera', '#7a5a3c'), 'vc', 'frlk')
        for i in range(9):
            u = .15 + W * .96 * i / 8
            B.box_frame('mp_madera', fr, u - .05, u + .05, 20.0, 20.16, 0, 2.6, t('mp_madera', '#7a5a3c'), 'vc', 'frlb')
        B.box_frame('mp_madera', fr, 0, W * .99, 19.84, 20.0, 2.23, 2.37, t('mp_madera', '#7a5a3c'), 'vc', 'frlkb')
    O.luego(viste, _ref='7423301')
    del d, e
