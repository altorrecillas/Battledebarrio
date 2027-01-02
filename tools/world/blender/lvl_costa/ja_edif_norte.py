"""La manzana del bar y lo que se ve al norte y al este del Barri de Jaén: volúmenes y fachadas (ZONA_3 §4.1, §4.3 y §4.4).

Dibuja las partes del Catastro con z < −14 y, al este de la avenida, con z < −28 (RESERVA). Las casas de la manzana del bar, las de enfrente de Conca
y los bajos del este van con todo; lo que queda a más de 40 m, con ventanas y tejas planas (`lejos`). Los interiores a los que se entra están en
ja_int_norte.py, que usa SALAS y HUECOS de aquí: cada hueco está en un solo sitio. Las tapias y lindes son de ja_tapias.py; la acera y la calle, de ja_calles.py.
"""
import math

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import datos as D
from . import pz_edif_comun as C
from . import pz_viste as V
from . import ja_edif_comun as J

T = lambda ref, n: f'{ref}CF2461S_part{n}'  # noqa: E731

# ------------------------------------------------------------------------------------------------ las medidas que comparten fachada e interior
Y_BAR, Y_TALLER, Y_CASA, Y_ESTE = 26.12, 26.50, 27.10, 26.12                     # piso terminado de cada local
MURO = .30
# huecos de paso y ventanas abiertas: (x, z) en la cara de fuera, ancho, alto, alféizar. Centros y anchos, los del trazado
# (donde la acera queda más alta que el piso, el dintel sube lo mismo: siempre 2,2 m libres sobre lo que se pisa)
VENTANA, ALFEIZAR = 1.50, .86                                                    # las dos ventanas abiertas del bar. Agachado se miden 1,15 m, y por dentro hay una barra de un metro: con 1,10 de hueco no se pasaba
HUECOS = dict(
    bar=[((-3.5, -33.05), 2.0, 2.3, 0), ((6.5, -33.05), 2.0, 2.2, 0), ((1.6, -33.05), 2.4, VENTANA, ALFEIZAR), ((14.28, -42.4), 2.0, 2.2, 0), ((14.08, -38.2), 1.6, VENTANA, ALFEIZAR), ((5.5, -48.08), 2.0, 2.48, 0)],
    taller=[((16.13, -59.6), 3.0, 2.8, 0), ((5.8, -54.75), 2.0, 2.2, 0), ((-8.3, -60.28), 2.5, 2.8, 0)],
    casa=[((-22.77, -61.5), 2.0, 2.2, 0), ((-38.26, -61.0), 2.0, 2.2, 0)],
    este=[((53.26, -47.0), 2.0, 2.42, 0), ((57.2, -41.26), 2.0, 2.48, 0)])
# lunas de un local en el que se entra (se ve, no se pasa): (x, z), ancho, alto, alféizar
LUCES = dict(este=[((53.41, -50.14), 2.6, 2.15, .40), ((53.69, -55.0), 3.4, 2.15, .40)])
# ventanas altas del taller: se ve a través pero no se pasa
ALTAS = [((x, -54.6), 1.6, .85, 2.75) for x in (-4.4, .2, 10.2, 13.4)] + [((16.2, -56.6), 1.5, 1.15, 1.35), ((16.0, -63.4), 1.7, 1.15, 1.35)]
SALAS = dict(
    bar=[(-9.45, -46.95), (13.95, -47.9), (13.72, -36.6), (10.65, -33.37), (-9.4, -33.37)],
    taller=[(-7.9, -63.6), (15.6, -64.7), (15.85, -55.55), (-7.6, -54.55)],
    casa=[(-36.1, -64.75), (-24.45, -64.75), (-24.45, -57.95), (-36.1, -57.45)],
    este=[(53.62, -44.6), (54.17, -58.6), (63.6, -58.6), (63.6, -44.6)])

BAR = [(-.8, -33.05), (-9.7, -33.05), (-10.4, -47.2), (-1.2, -47.66)]
BAR_S = [(-.8, -33.05), (-1.1, -40.6), (14.2, -40.6), (14.0, -36.5), (10.8, -33.05)]
BAR_N = [(4.2, -40.6), (4.2, -48.0), (14.6, -48.7), (14.2, -40.6)]
BAR_C = [(-1.1, -40.6), (-1.2, -47.66), (4.2, -48.0), (4.2, -40.6)]
TALLER = [(-8.0, -54.2), (-8.5, -64.2), (15.9, -65.7), (16.3, -55.2)]
CASA = [(-22.4, -57.6), (-36.3, -57.0), (-36.45, -59.7), (-38.2, -59.7), (-38.5, -66.1), (-27.7, -66.5), (-23.0, -66.7)]
GARAJE = [(-14.45, -54.0), (-21.3, -54.0), (-21.5, -58.0), (-14.45, -58.2)]
PASO_COB = (-61.72, -58.88)                                                      # paso entre el patio trasero y el taller (z)
COB_N, COB_S = [(-8.38, PASO_COB[0]), (-11.55, PASO_COB[0]), (-11.65, -67.1), (-8.65, -67.1), (-8.5, -64.2)], [(-8.02, -54.2), (-11.1, -54.1), (-11.35, PASO_COB[1]), (-8.25, PASO_COB[1])]
TRASTERO = [(-9.70, -34.3), (-11.0, -34.3), (-11.0, -46.9), (-10.42, -46.9)]
RESTO_209 = [(-25.5, -34.4), (-25.7, -41.5), (-22.7, -41.5), (-22.8, -43.8), (-25.8, -43.8), (-26.0, -50.7), (-17.1, -50.9), (-16.4, -34.9)]


def _reserva():
    out = []
    for p in D.catastro('mp_jaen')['partes']:
        r = p['anillos'][0]
        x, z = (min(q[0] for q in r) + max(q[0] for q in r)) / 2, (min(q[1] for q in r) + max(q[1] for q in r)) / 2
        if z < -14 and not (x > 35 and z > -28) and -112 < x < 130 and z > -170:
            out.append(p['id'])
    return out


RESERVA = _reserva()


def _por_metros(anillo, paso=.8):
    """El mismo contorno con vértices en múltiplos de `paso`, para que el borde siga el relieve. Van en una rejilla del mundo:
    así dos suelos que comparten un lado parten por los mismos puntos."""
    sale = []
    for a, b in zip(anillo, anillo[1:] + anillo[:1]):
        e = 0 if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else 1
        lo, hi = sorted((a[e], b[e]))
        t = [(k * paso - a[e]) / (b[e] - a[e]) for k in range(math.ceil((lo + .12) / paso), math.floor((hi - .12) / paso) + 1)]
        sale += [a] + [(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q) for q in sorted(t)]
    return sale


def _pisos():
    """Suelos que pongo yo (el resto, ja_calles.py): patio trasero, franja del cobertizo, patio del portón, callejón y paso."""
    P = _por_metros
    return [dict(id='ja_trasero', anillo=P([(-11.75, -66.6), (-23.0, -66.6), (-22.45, -58.3), (-14.45, -58.3), (-11.45, -58.3)])),
            dict(id='ja_cobertizo', anillo=P([(-8.1, -58.3), (-11.45, -58.3), (-11.75, -62.2), (-8.3, -62.2)])),
            dict(id='ja_callejon', anillo=P([(-10.95, -29.0), (-14.45, -29.0), (-14.45, -58.3), (-11.3, -58.3), (-10.95, -54.1)])),
            dict(id='ja_paso', anillo=P([(-14.45, -50.95), (-26.2, -50.75), (-26.3, -53.95), (-14.45, -53.95)])),
            dict(id='ja_porton', anillo=P([(16.3, -48.75), (14.6, -48.7), (4.2, -48.0), (-1.2, -47.7), (-10.95, -47.2), (-10.95, -54.1), (-8.0, -54.15), (16.3, -55.15)]))]


ZONAS_SUELO = _pisos()
_O = None


def obra(B, ctx):
    """Los edificios declarados (una vez por montaje): ja_int_norte la usa para no repetir medidas."""
    global _O
    if _O is None or _O.B is not B:
        _O = _declara(J.Obra(B, ctx))
    return _O


# ------------------------------------------------------------------------------------------------ declarar
def _abre(c, local, cuales, cy, y, **o):
    """Los huecos del trazado que caen en este cuerpo, para `extra`. v0 va respecto al cuerpo; el piso es el del local."""
    return [(p, 'x', an, y - cy + alf, alto, dict(cerco=False, **o)) for p, an, alto, alf in (HUECOS[local][i] for i in cuales)]


def _apaga(h, k=None):
    """El color de una fachada, llevado hacia su gris: el revelado del juego aviva lo que ya es vivo. Sin k, lo pálido casi no se toca."""
    v = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    k = .05 + .32 * (max(v) - min(v)) / max(v) if k is None else k
    g = .3 * v[0] + .59 * v[1] + .11 * v[2]
    return '#' + ''.join(f'{int(round(c + (g - c) * k)):02x}' for c in v)


def _declara(O):
    c = O.cuerpos_ja = {}
    P = lambda k, pid, alto, **a: c.__setitem__(k, O.parte(pid, alto, **{**a, 'color': _apaga(a['color'], None if a.get('mat') in J.PINTADAS else .18)}))  # noqa: E731
    Q = lambda k, ring, y, alto, **a: c.__setitem__(k, O.cuerpo(k, ring, y=y, alto=alto, **{**a, 'color': _apaga(a['color'], None if a.get('mat') in J.PINTADAS else .18)}))  # noqa: E731
    casa = dict(carp='#e7e4dc', persiana='#d9d3c4', hv=(1.0, 1.2))

    # ---------------- el bar turquesa: tres plantas del Catastro, dos tejados y la azotea de en medio
    bar = dict(color='#f1ecdf', mat='mp_cal', edad=dict(base='lluvia', pie=.25, corona=.8, corona_k=.40, tapados=1), persiana='#6a9f97', carp='#e9e6de', pb=3.25, piso=2.85, n=2, caras='', vuelo=.48, cerradas=.8, zocalo='azulejo', zocalo_h=1.05, zocalo_col=J.TURQUESA, pend=.28, puerta_col='#2f6f6b')
    v1 = 3.25 + .95
    P('bar_o', T('6112208', 1), 5.95, anillo=BAR, teja='cuatro', **bar, extra=_abre(c, 'bar', [0], 26.21, Y_BAR) + [
        ((-7.3, -33.05), 'v', 1.3, 1.15, 1.1, dict(baja=1.0)), ((-7.1, -33.05), 'b', 1.5, 3.32, 2.1, {}), ((-3.5, -33.05), 'b', 1.5, 3.32, 2.1, dict(baja=.55)),
        ((-9.95, -38.0), 'v', 1.2, v1, 1.15, {}), ((-10.2, -43.6), 'v', 1.2, v1, 1.15, {}), ((-7.6, -47.3), 'v', 1.2, v1, 1.15, {}), ((-3.6, -47.5), 'v', 1.0, v1, 1.15, {}), ((-6.2, -47.4), 'v', .7, 1.5, .6, dict(baja=.0))])
    P('bar_s', T('6112207', 2), 6.35, anillo=BAR_S, teja='cuatro', **{**bar, 'edad': 'cuidada'}, extra=_abre(c, 'bar', [1, 2, 4], 26.18, Y_BAR) + [
        ((1.4, -33.05), 'v', 1.3, v1, 1.15, {}), ((5.0, -33.05), 'v', 1.3, v1, 1.15, dict(baja=.35)), ((8.6, -33.05), 'v', 1.3, v1, 1.15, {}), ((12.4, -34.8), 'b', 1.5, 3.32, 2.1, {}),
        ((14.1, -38.4), 'v', 1.2, v1, 1.15, {}), ((12.4, -34.8), 'g', 2.3, -.12, 2.35, dict(tipo='enrollable', color='#6a9f97'))])
    P('bar_n', T('6112207', 3), 6.35, y=26.18, anillo=BAR_N, teja='cuatro', **{**bar, 'edad': dict(base='obra', pie=.3, rozas=1)}, extra=_abre(c, 'bar', [3, 5], 26.18, Y_BAR) + [
        ((14.3, -42.6), 'v', 1.2, v1, 1.15, dict(baja=.7)), ((14.5, -46.3), 'v', 1.2, v1, 1.15, {}), ((14.5, -46.4), 'v', .9, 1.6, .6, dict(baja=0.0)), ((7.0, -48.2), 'v', 1.2, v1, 1.15, {}), ((11.6, -48.5), 'v', 1.2, v1, 1.15, {}), ((11.6, -48.5), 'v', 1.0, 1.55, .6, dict(baja=.5))])
    P('bar_c', T('6112207', 1), 5.6, anillo=BAR_C, **{**bar, 'n': 1}, extra=[((1.4, -47.8), 'v', 1.1, 3.9, 1.15, {}), ((1.2, -47.8), 'v', .8, 1.6, .6, dict(baja=0.0))], azotea=False)
    Q('trastero', TRASTERO, 26.2, 2.42, color='#93aabb', mat='mp_repinte', edad='salitre', peto=0.0, cubierta=False, caras='', cerradas=1, extra=[((-11, -37.0), 'p', .9, -.02, 2.0, dict(color='#4f7f7a')), ((-11, -41.6), 'p', .9, .02, 2.0, dict(color='#8a8d8c')), ((-11, -44.6), 'v', .6, 1.45, .45, dict(baja=0.0))])

    # ---------------- taller, cobertizo y garaje del callejón
    alto = [(p, 'y', an, Y_TALLER - 26.55 + alf, h, dict(color='#e4e4e0', luz=False, sucio=.75)) for p, an, h, alf in ALTAS]
    P('taller', T('6112205', 2), 4.7, anillo=TALLER, color='#d8b070', mat='mp_raspado', edad=dict(base='lluvia', remiendos=2, tapados=1, rozas=1), peto=.45, caras='', zocalo='pintado', zocalo_col='#8f6051', zocalo_h=1.1, tinte_cub=(2.1, 2.1, 2.1, 1), extra=_abre(c, 'taller', [0, 1, 2], 26.55, Y_TALLER) + alto)
    chapa = dict(color='#b9b3a6', mat='mp_bloque', peto=.05, caras='', cubierta=False, zocalo=None, sucio=.9)
    Q('cob_n', COB_N, 26.95, 2.75, **chapa, extra=[((-10.0, PASO_COB[0]), 'p', .9, -.05, 2.0, dict(color='#7b6a55'))])
    Q('cob_s', COB_S, 26.9, 2.75, **{**chapa, 'color': '#dfd8c6', 'mat': 'mp_cal', 'edad': dict(base='obra', pie=.8, corona=.7, corona_k=.5, tapados=1, rozas=1)}, extra=[((-9.8, PASO_COB[1]), 'g', 1.9, -.08, 2.05, dict(tipo='hojas', color='#8b9196'))])
    P('garaje', T('6112211', 4), 2.85, anillo=GARAJE, color='#b4c3aa', mat='mp_repinte', edad='repintada', peto=.32, caras='', zocalo='tirolesa', zocalo_h=.7, tinte_cub=(1.1, .72, .55, 1),
      extra=[((-18.6, -58.1), 'g', 2.5, .15, 2.15, dict(tipo='basculante', color='#8a6a4f')), ((-20.2, -54.0), 'v', 1.0, 1.2, 1.0, dict(baja=1.0)), ((-16.2, -54.0), 'v', .7, 1.55, .55, dict(baja=0.0)), ((-14.45, -56.0), 'p', .9, None, 2.0, dict(color='#6d5a48'))])

    # ---------------- casa baja cerrada por vacaciones y la caja de escalera que sale al terrado
    P('casa', T('6112211', 2), 3.1, anillo=CASA, color='#f0d79c', mat='mp_cal', edad='sol', persiana='#6b3a36', carp='#6b3a36', teja='cuatro', teja_ring=[(-22.4, -57.6), (-37.6, -56.95), (-38.5, -66.1), (-23.0, -66.7)], teja_fina=True, pend=.27, vuelo=.5,
      caras='', cerradas=1, zocalo='piedra', zocalo_h=.85, puerta_col='#5d2f2b',
      extra=_abre(c, 'casa', [0, 1], 27.08, Y_CASA) + [((-33.3, -57.2), 'v', 1.5, 1.0, 1.2, {}), ((-28.3, -57.4), 'v', 1.5, 1.0, 1.2, {}), ((-24.6, -57.5), 'v', .7, 1.35, .7, {}), ((-22.95, -64.9), 'v', 1.2, 1.0, 1.2, {}), ((-38.4, -64.3), 'v', 1.2, 1.0, 1.2, {}),
             ((-36.4, -58.4), 'v', .7, 1.3, .8, {}), ((-34.5, -66.25), 'v', 1.0, 1.1, 1.1, {}), ((-30.0, -66.4), 'v', .6, 1.5, .6, {})])

    # ---------------- la casa de dos plantas del solar del pino, con su galería
    P('solar', T('6112209', 1), 6.35, anillo=RESTO_209, color='#d8a47c', mat='mp_cal', edad=dict(base='salitre', remiendos=0), n=2, pb=3.05, piso=2.85, teja='dos', teja_ring=[(-25.55, -32.95), (-26.0, -50.7), (-17.1, -50.9), (-16.35, -33.3)], pend=.27, vuelo=.45, caras='', cerradas=.85, persiana='#7a4a3c', carp='#e9e5da',
      zocalo='lavado', zocalo_h=.8, extra=[((-24.0, -34.5), 'v', 1.3, 1.0, 1.2, {}), ((-20.6, -34.7), 'p', 1.0, None, 2.15, dict(color='#6b3f2a')), ((-18.2, -34.8), 'v', 1.3, 1.0, 1.2, {}), ((-23.3, -34.5), 'b', 1.5, 3.1, 2.1, {}), ((-18.6, -34.8), 'b', 1.5, 3.1, 2.1, dict(baja=.5)),
             ((-25.6, -37.8), 'v', 1.2, 1.0, 1.2, {}), ((-25.6, -38.3), 'v', 1.2, 4.0, 1.2, {}), ((-25.9, -46.0), 'v', 1.2, 1.05, 1.15, {}), ((-25.9, -46.2), 'v', 1.2, 4.0, 1.2, dict(baja=.4)), ((-25.95, -49.4), 'v', .6, 1.5, .6, dict(baja=0.0)),
             ((-23.6, -50.75), 'v', 1.1, 4.0, 1.15, {}), ((-19.4, -50.85), 'v', 1.1, 4.0, 1.15, {}), ((-21.4, -50.8), 'p', .9, None, 2.05, dict(color='#7b4a38')), ((-18.6, -50.9), 'v', 1.0, 1.1, 1.0, {}), ((-16.6, -37.0), 'v', 1.0, 4.0, 1.15, {}), ((-17.0, -48.6), 'v', 1.0, 4.0, 1.15, {}), ((-17.0, -48.5), 'v', .8, 1.4, .7, {})])
    P('solar_e', T('6112209', 3), 6.55, color='#d9b07e', mat='mp_repinte', edad=dict(base='obra', pie=.9, corona=1.1, corona_k=.5), n=2, pb=3.05, piso=2.85, peto=.4, caras='', cerradas=.8, persiana='#7a4a3c', zocalo='pintado', zocalo_col='#7f8a86', zocalo_h=.5,
      extra=[((-14.75, -40.8), 'v', .9, 4.0, 1.1, {}), ((-14.85, -44.3), 'v', .9, 4.0, 1.1, {}), ((-14.8, -42.6), 'p', .9, None, 2.05, dict(color='#59666b'))])

    # ---------------- al norte: casa de azotea, pizzería y la neoandaluza
    P('norte', T('6112212', 1), 5.9, color='#f2eee2', mat='mp_cal', edad=dict(base='lluvia', corona_k=.42), persiana='#8aa0ad', n=2, pb=3.05, piso=2.85, peto=.42, caras='nseo', paso=3.1, an=1.2, hv=(1.0, 1.2), cerradas=.85, balcon='s', zocalo='pintado', zocalo_col='#8499a6', zocalo_h=.9, puerta=(-36.3, -70.0), tinte_cub=(1.5, 1.45, 1.38, 1))
    P('pizza', T('6112204', 1), 4.0, color='#a8654f', mat='mp_raspado', edad=dict(base='sol', tapados=1), peto=.5, caras='', zocalo='ladrillo', zocalo_h=.75, tinte_cub=(2.2, 2.2, 2.2, 1), cerradas=1,
      extra=[((15.55, -74.2), 'e', 2.0, .3, 2.3, dict(color='#4a2f24')), ((15.65, -71.2), 'p', 1.5, None, 2.3, dict(color='#4a2f24')), ((-4.8, -71.5), 'v', 1.2, 1.1, 1.1, {})])
    P('andaluza', T('6112203', 1), 6.9, color='#efebe0', mat='mp_cal', edad='cuidada', n=2, pb=3.4, piso=3.2, peto=.95, caras='no', paso=3.4, cerradas=.8, persiana='#8a6a4f', carp='#5a4031', zocalo='ladrillo', zocalo_h=.8,
      extra=[((13.35, -79.3), 'b', 1.6, 3.45, 2.2, {}), ((12.1, -83.1), 'b', 1.5, 3.45, 2.2, {}), ((13.35, -79.3), 'p', 1.6, None, 2.4, dict(color='#4a3022')), ((12.1, -83.1), 'v', 1.4, 1.0, 1.35, {}),
             ((2.0, -84.0), 'b', 1.6, 3.45, 2.2, {}), ((7.5, -84.2), 'b', 1.6, 3.45, 2.2, {})])

    # ---------------- Conca, acera de enfrente
    P('con_a', T('6013704', 2), 6.5, color='#ecd49a', mat='mp_raspado', edad=dict(base='lluvia', corona=.6), n=2, pb=3.1, piso=2.9, teja='dos', pend=.26, vuelo=.5, caras='', persiana='#6b3a36', carp='#6b3a36', cerradas=.75, zocalo='aplacado', zocalo_h=.95, zocalo_col='#8a776b',
      teja_ring=[(-55.1, -65.8), (-54.5, -44.6), (-72.8, -44.0), (-73.3, -65.1)],
      extra=[((-55.0, -63.2), 'v', 1.4, 1.0, 1.25, {}), ((-54.95, -60.2), 'p', 1.0, None, 2.15, dict(color='#6b3a36')), ((-54.9, -56.6), 'g', 2.7, None, 2.35, dict(tipo='basculante', color='#7a4a42')), ((-54.75, -52.6), 'v', 1.4, 1.0, 1.25, {}), ((-54.65, -48.9), 'p', 1.0, None, 2.15, dict(color='#6b3a36')), ((-54.6, -46.4), 'v', 1.2, 1.0, 1.25, {})]
            + [((-55.07 + .6 * (z + 65) / 20, z), 'v', 1.25, 4.05, 1.3, dict(baja=ba)) for z, ba in ((-63.2, 1), (-59.9, .4), (-56.6, 1), (-52.6, 1), (-49.3, .8), (-46.3, 1))] + [((-60, -65.5), 'v', 1.2, 4.05, 1.2, {}), ((-66, -65.3), 'v', 1.2, 4.05, 1.2, {}), ((-60, -65.5), 'v', 1.2, 1.0, 1.2, {})])
    P('con_b', T('6013705', 3), 6.6, color='#b9ccb3', mat='mp_cal', edad='sol', n=2, pb=3.1, piso=2.9, peto=.4, teja='alero', vuelo=.45, caras='', persiana='#ece8dc', carp='#4d7358', cerradas=.7, zocalo='piedra', zocalo_h=.9,
      extra=[((-54.45, -42.6), 'g', 2.6, None, 2.35, dict(tipo='enrollable', color='#9aa09c')), ((-54.35, -39.7), 'p', 1.0, None, 2.15, dict(color='#4d7358')), ((-54.47, -42.8), 'b', 1.6, 3.15, 2.15, {}), ((-54.36, -39.9), 'b', 1.4, 3.15, 2.15, dict(baja=.45))])
    P('con_d', T('6013705', 2), 6.5, color='#dcaa80', mat='mp_raspado', edad=dict(base='repintada', tapados=2), n=2, pb=3.05, piso=2.85, peto=.4, teja='alero', vuelo=.45, caras='', cerradas=.8, persiana='#cfc8b8', zocalo='piedra', zocalo_h=1.15, tinte_cub=(1.1, .72, .55, 1),
      extra=[((-54.25, -36.9), 'v', 1.3, 1.25, 1.1, {}), ((-54.12, -34.0), 'p', 1.0, None, 2.15, dict(color='#54392b')), ((-54.08, -31.6), 'v', 1.3, 1.25, 1.1, {}), ((-54.02, -29.4), 'p', .9, None, 2.1, dict(color='#54392b')), ((-54.25, -36.7), 'b', 1.5, 3.1, 2.15, {}), ((-54.1, -33.0), 'b', 1.5, 3.1, 2.15, dict(baja=.6)), ((-54.03, -29.8), 'v', 1.2, 4.0, 1.2, {})])
    P('con_d2', T('6013705', 4), 7.9, color='#ece6d8', mat='mp_raspado', edad='lluvia', n=1, caras='', zoc=None, peto=.2)
    P('con_e', T('6013705', 1), 6.9, color='#e6c77c', mat='mp_cal', edad=dict(base='lluvia', corona=.8, remiendos=1), n=2, pb=3.2, piso=2.95, peto=.55, caras='', cerradas=.85, persiana='#b98d4e', zocalo='ladrillo', zocalo_h=1.0,
      extra=[((-54.0, -26.6), 'g', 2.3, None, 2.3, dict(tipo='hojas', color='#54392b')), ((-53.95, -24.1), 'p', 1.0, None, 2.15, dict(color='#54392b')), ((-54.0, -26.5), 'v', 1.3, 4.15, 1.25, {}), ((-53.95, -24.2), 'v', 1.1, 4.15, 1.25, dict(baja=.5)), ((-58, -22.7), 'v', 1.2, 4.15, 1.2, {}), ((-62, -22.6), 'v', 1.2, 4.15, 1.2, {}), ((-58, -22.7), 'v', 1.2, 1.1, 1.2, {})])
    for n, a, k in ((1, 2.9, '#d9cdb6'), (2, 5.8, '#e6dcc6'), (3, 2.2, '#cfc3ab'), (4, 5.8, '#e9dcc0'), (5, 5.2, '#dfd0b2')):
        P(f'con_t{n}', T('6013706', n), a, color=k, n=2 if a > 5 else 1, lejos=True, caras='nsoe', peto=.35, teja='dos' if n in (2, 4) else None, pend=.24)

    # ---------------- bajos del este y los dos bloques salmón
    _este(O, c, P, Q)

    # ---------------- lo lejano
    hechas = {q.id for q in O.cuerpos} | {T('6112208', 2), T('6112209', 2), T('6112205', 1), T('6112211', 1), T('6112211', 3), T('6013703', 1), T('6013704', 1), T('6112207', 3)}
    col = [J.MUROS[k] for k in ('trigo', 'vainilla', 'melocoton', 'ocre', 'salmon', 'cal', 'arena')] + ['#9fb9c4', '#a9c4b0', '#c98468']
    for pid in RESERVA:
        p = O.cat[pid]
        if pid in hechas or p['m2'] < 9 or not p.get('alto'):
            continue
        r = b.azar('lejos', pid.split('_')[0])
        a, n = p['alto'][1], max(1, p['plantas'])
        if a < 1.9 or a > 16:
            continue
        R = O.anillo(pid, .3)
        caja_ = J.E._obb(R) if len(R) > 2 and max(math.dist(p, q) for p, q in zip(R, R[1:] + R[:1])) > 1 else None
        if caja_ is None:
            continue
        teja = r.random() < .62 and p['m2'] > 30 and n <= 2 and b.area(R) / caja_[4] > .8
        pend = .24
        alero = a - (pend * (caja_[3] + .4) * .42 if teja else .35)
        c[pid] = O.parte(pid, max(2.3, alero), anillo=R, n=n, pb=3.0, piso=2.85, color=_apaga(r.choice(col), .22), lejos=True, teja=r.choice(('dos', 'cuatro')) if teja else None, pend=pend, caras='nseo', paso=r.uniform(3.0, 4.2), an=1.2, hv=(1.0, 1.15), prob=.8,
                         cerradas=.8, persiana=r.choice(('#d9d3c4', '#8a6a4f', '#6b3a36', '#b9b4a6')), tinte_cub=r.choice(((1.1, .74, .58, 1), (1.6, 1.55, 1.45, 1), (1.05, .78, .62, 1))), zocalo=None, sucio=0, **(dict(balcon=r.choice('nsoe')) if n > 1 and r.random() < .5 else {}))
    O.luego(_detalles)
    del casa
    return O


SALMON, LOSA = '#d8946f', '#e7ddcb'


def _este(O, c, P, Q):
    """Hilera de bajos comerciales con terraza encima y los bloques de cuatro plantas de detrás."""
    bl = dict(color=SALMON, n=4, pb=3.0, piso=2.8, peto=.55, caras='nseo', paso=3.3, an=1.25, hv=(1.0, 1.2), cerradas=.7, persiana='#e4ddcd', carp='#e7e4dc', lejos=True, tinte_cub=(1.1, .74, .58, 1))
    for n, a in ((1, 11.2), (6, 11.2), (12, 11.2), (15, 11.2)):
        P(f'sal_{n}', T('6111905', n), a, **{**bl, 'balcon': {1: 'os', 6: 'sn', 12: 'on', 15: 'ns'}[n]})
    for n, a in ((2, 11.9), (13, 11.4)):
        P(f'sal_{n}', T('6111905', n), a, **{**bl, 'caras': 'os', 'paso': 2.6, 'an': .8})
    for n, a in ((3, 13.3), (4, 13.8), (5, 14.2), (8, 14.2), (9, 13.2), (14, 13.0)):
        P(f'sal_{n}', T('6111905', n), a, **{**bl, 'n': 1, 'caras': '', 'color': '#e2c3a2'})
    # los bajos: seis huecos a la calle. La sala a la que se entra es la tercera desde la plaza (puerta del trazado: z −47)
    P('bajos', T('6111905', 11), 3.55, anillo=LOCALES, color='#ece5d4', mat='mp_cal', edad=dict(base='lluvia', corona=.5, pie=.8, pie_k=.6, tapados=1, remiendos=1), peto=.25, caras='', zocalo='aplacado', zocalo_h=.55, zocalo_col='#8d8478', tinte_cub=(1.15, .72, .52, 1),
      franjas=[(_x_bajos(z), z, k) for z, k in _TIENDAS],
      extra=BAJOS + [((61.5, -41.05), 'v', 1.2, 1.75, .6, dict(baja=.4)), ((54.9, -41.37), 'v', .7, 1.95, .45, dict(baja=0.0))] + _abre(c, 'este', [0, 1], 26.22, Y_ESTE) + [(p, 'y', an, Y_ESTE - 26.22 + alf, h, dict(color='#7c7f82', luz=False, sucio=.9)) for p, an, h, alf in LUCES['este']])


# cada tienda pintó su trozo de fachada, de pilar a pilar; el de la sala a la que se entra es el que más llama
_TIENDAS = ((-41.5, '#a3b6c2'), (-45.3, '#ece5d4'), (-48.5, '#dfae52'), (-52.1, '#adc4b4'), (-57.3, '#cf9a7e'), (-62.0, '#e6e0d0'), (-66.8, '#b08078'), (-71.7, '#e2cf9f'))
LOCALES = [(53.04, -41.46), (53.54, -51.99), (54.82, -78.26), (65.81, -77.73), (66.33, -77.18), (65.06, -76.02), (69.4, -72.02), (69.74, -72.0), (68.68, -50.32), (65.8, -50.46), (65.55, -45.33), (67.32, -45.25), (63.29, -42.14), (64.22, -41.08), (64.03, -40.92)]


# huecos de los bajos a la acera de la avenida: escaparates de locales en traspaso y cierres echados
def _x_bajos(z):
    return 53.0 + (-41.5 - z) * .5 / 10.5 if z > -52 else 53.5 + (-52 - z) * 1.3 / 26.3


BAJOS = [((_x_bajos(-43.6), -43.6), 'g', 2.9, None, 2.55, dict(tipo='enrollable', color='#8f9698')),          ((_x_bajos(-59.6), -59.6), 'g', 3.4, None, 2.55, dict(tipo='enrollable', color='#a7a59c')), ((_x_bajos(-64.4), -64.4), 'e', 3.4, None, 2.55, dict(color='#7c7f82', puerta=1)),
         ((_x_bajos(-69.2), -69.2), 'g', 3.4, None, 2.55, dict(tipo='enrollable', color='#8a5a4c')), ((_x_bajos(-74.2), -74.2), 'e', 3.4, None, 2.55, dict(color='#7c7f82', puerta=0))]


# ------------------------------------------------------------------------------------------------ detalles
def _marco_en(fr, u, v, w=0.0):
    return fr.sub(u, v, w)


def _detalles(O):
    c = O.cuerpos_ja
    for f in (_bar, _trastero, _taller, _cobertizo, _garaje, _casa, _solar, _norte, _conca, _bajos, _terraza):
        t = O.B.tri_count
        f(O, c)
        O.cuenta[f.__name__] = O.B.tri_count - t
    for k, q in c.items():
        if q.lejos and q.n > 1 and q.zocalo is None and not k.startswith('sal_'):
            V.fachada(O, q, clave=k, cornisa=0 if q.teja else 3, cable=False, bajantes=0, aires=.05, toldos=.05, macetas=0, tendederos=0, contador=False, manchas=0, puertas=False)


def _bar(O, c):
    B, ctx = O.B, O.ctx
    a, s, n, m = c['bar_o'], c['bar_s'], c['bar_n'], c['bar_c']
    k = dict(reja='#4f8a83', recerco='#94b5ae', recerco_g=.09, macetas=0, toldos=0, tendederos=0, imposta='#94b5ae')
    J.viste(O, a, 'bar_o', bajantes=[(-9.55, -33.05), (-10.3, -46.8)], **k)
    J.viste(O, s, 'bar_s', bajantes=[(10.5, -33.05)], **k)
    J.viste(O, n, 'bar_n', bajantes=[(14.55, -48.4)], **k)
    J.viste(O, m, 'bar_c', bajantes=[(-.5, -47.7)], **{**k, 'cornisa': 3})
    V.corre(B, J.pano(O, m, (1.4, -47.8)), n.y + n.pb - .02, V.IMPOSTA, K.enf(k['imposta']))         # la cinta sigue por detrás a la altura de la de al lado
    # hojas de las puertas: abiertas contra la pared, de aluminio lacado y vidrio; encima, el cajón de la persiana
    o = J.pano(O, a, (-3.5, -33.05))
    p = J.pano(O, s, (6.5, -33.05))
    for q, x in ((o, -3.5), (p, 6.5)):
        u = J.pano(O, a if x < 0 else s, (x, -33.05)).u
        _puerta_abierta(B, q.fr, u, Y_BAR, 2.0, 2.3 if x < 0 else 2.2, '#5a918a')
    e = J.pano(O, n, (14.28, -42.4))
    _puerta_abierta(B, e.fr, e.u, Y_BAR, 2.0, 2.2, '#5a918a', lados='d')
    e = J.pano(O, n, (5.5, -48.08))
    _puerta_abierta(B, e.fr, e.u, Y_BAR, 2.0, 2.48, '#8d9193', chapa=True, lados='d')
    # ventanas que se abren: repisa de mármol hacia la terraza, contraventanas plegadas y persiana arriba
    for cu, pt, W in ((s, (1.6, -33.05), 2.4), (s, (14.08, -38.2), 1.6)):
        q = J.pano(O, cu, pt)
        _ventana_abierta(B, q.fr, q.u, Y_BAR + ALFEIZAR, W, VENTANA, '#5a918a')
    for cu, ps in ((a, [(-3.5, -33.05)]), (s, [(6.5, -33.05)]), (n, [(14.28, -42.4), (5.5, -48.08)])):
        for pt in ps:
            q = J.pano(O, cu, pt)
            J.escalon(B, ctx, q.fr, q.u - 1.0, q.u + 1.0, Y_BAR)
    # balcón corrido del primero, con baranda de hierro turquesa
    fr = o.fr
    u0, u1, y = .9, 8.0, a.y + 3.25
    B.box_frame('mp_hormigon', fr, u0, u1, y - .16, y, 0, 1.0, (1.55, 1.5, 1.42, 1), 'lm', 'ftblr')
    V.moldura(B, fr.sub(0, 0, 0), u0, u1, y - .02, [(-.14, 1.0), (-.10, 1.05), (-.02, 1.06), (0, 1.0)], K.enf('#efe6d2'), k0=None, k1=None)
    C.baranda(B, [fr.p(u0 + .04, y, 0), fr.p(u0 + .04, y, .95), fr.p(u1 - .04, y, .95), fr.p(u1 - .04, y, 0)], 1.02, '#4f8a83', .12, True)
    J.balcon_invierno(O, fr, u0 + .2, u1 - .2, y, 1.0, 'bar')
    ch = J.pano(O, s, (12.4, -34.8))
    B.box_frame('mp_hormigon', ch.fr, ch.W / 2 - 1.1, ch.W / 2 + 1.1, s.y + 3.10, s.y + 3.25, 0, .55, (1.55, 1.5, 1.42, 1), 'vc', 'ftblr')
    C.baranda(B, [ch.fr.p(ch.W / 2 + d, s.y + 3.25, w) for d, w in ((-1.06, 0), (-1.06, .5), (1.06, .5), (1.06, 0))], 1.02, '#4f8a83', .12, False)
    # toldo recogido a lo largo de la terraza y rótulo pintado
    for x0, x1, q in ((-9.0, -1.1, o), (-.5, 10.3, p)):
        u = [(x - q.fr.O[0]) / q.fr.U[0] for x in (x0, x1)]
        _toldo_recogido(B, q.fr, min(u), max(u), 29.02)
    for q, t, al, v in ((p, 'BAR', .50, 29.42), (ch, 'BAR', .42, 28.72)):
        u = q.W / 2 - al * 1.2
        V.letras(B, t, q.fr.sub(u, v, .008), al, color='#3f7d76', w=.004, res=7)
    for q, du, v in ((p, 5.0, 29.78), (ch, 0, 29.05)):
        del du, v
        V.aplique(O, q.fr, q.W / 2 + 1.5, 29.15, tipo='farol')
    K.rotulo(B, 'pissarra', p.fr, J.pano(O, s, (9.45, -33.05)).u, 27.55, .02, .55, .77, dorso=False)
    K.rotulo(B, 'gelats', ch.fr, .55, 27.5, .02, .5, .72, dorso=False)
    K.calca(B, 'vinil_horari', p.fr, J.pano(O, s, (4.9, -33.05)).u, 27.6, .006, .34, .46, .9)
    # el cuarto de instalaciones del norte: salida de humos, aire y contadores
    q = J.pano(O, n, (10.0, -48.4))
    u = q.u
    for v0, v1, r in ((28.2, 33.6, .17),):
        B.tube('flat', [q.fr.p(u, v0, .0), q.fr.p(u, v0, .26), q.fr.p(u, v1, .26)], r, seg=8, color=K.liso('#a4a8aa', .35))
        for v in (29.4, 31.0, 32.4):
            B.box_frame('flat', q.fr, u - r - .02, u + r + .02, v, v + .035, 0, .26 + r + .015, K.liso('#77797b', .5), 'vc', 'frltb')
    K.cil(B, q.fr, u, 33.6, .26, .25, .14, K.liso('#a4a8aa', .35), 10, rt=.06, tapas=(True, True))
    V.aire(O, q.fr, u - 2.3, 28.75, 'bar_n')
    J.contadores(B, J.pano(O, m, (2.9, -47.9)).fr, J.pano(O, m, (2.9, -47.9)).u - .4, 27.35, 2, 'bar')
    for x, z, y0, al, t in ((-5.4, -43.5, 33.0, 1.2, 'capucha'), (9.0, -46.0, 32.7, 1.5, 'ladrillo')):
        J.chimenea(B, x, z, y0, al, t, yaw=.02)
    V.antena(B, 2.2, 31.95, -43.4, 2.9, 'bar')
    ctx.prop('water_tank_roof_01', .4, -45.9, 0.0, y=31.95)
    B.wear.append(dict(t='dirt', p=(-3.5, -32.0), y=25.95, r=(1.6, 1.1), yaw=0.0, k=.6, s=311))


def _puerta_abierta(B, fr, u, y, W, H, col, chapa=False, lados='id'):
    """Cerco y dos hojas abatidas hacia fuera, planas contra la pared a los lados del hueco (no quitan paso). Solo la parte fija choca: nada."""
    c, h = K.pint(col), W / 2
    for a, e, v0, v1 in ((u - h, u - h + .05, y, y + H), (u + h - .05, u + h, y, y + H), (u - h + .05, u + h - .05, y + H - .05, y + H)):
        B.box_frame('mp_metal_pintado', fr, a, e, v0, v1, -.20, -.10, c, 'vc', 'frlkb')
    B.box_frame('flat', fr, u - h + .05, u + h - .05, y + H - .24, y + H - .05, -.22, -.08, K.liso('#d9d5c9', .5), 'vc', 'fkb')
    for s in (-1, 1):
        if (s < 0 and 'i' not in lados) or (s > 0 and 'd' not in lados):
            continue
        a, e = sorted((u + s * (h + .03), u + s * (2 * h - .01)))
        q = fr.p((a + e) / 2, 0, .10)
        alza = max(0.0, _O.suelo(q[0], q[2]) - y)                                 # fuera el suelo puede quedar más alto que el piso: la hoja no se hunde en él
        f = fr.sub(a, y + .03 + alza, .03)
        L, A = e - a, H - .09 - alza
        for x0, x1, v0, v1 in ((0, .07, 0, A), (L - .07, L, 0, A), (.07, L - .07, 0, .22), (.07, L - .07, A - .08, A), (.07, L - .07, .98, 1.05)):
            B.box_frame('mp_metal_pintado', f, x0, x1, v0, v1, 0, .042, c, 'vc', 'frltb')
        if chapa:
            B.box_frame('mp_metal_pintado', f, .07, L - .07, .22, A - .08, .006, .016, C.gris(c, .95), 'vc', 'f')
        else:
            for v0, v1 in ((.22, .98), (1.05, A - .08)):
                B.quad_uv('shopglass', [f.p(.07, v0, .02), f.p(L - .07, v0, .02), f.p(L - .07, v1, .02), f.p(.07, v1, .02)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .5), 'nb')
        x = .12 if s > 0 else L - .12
        B.tube('flat', [f.p(x, .85, .04), f.p(x, .85, .085), f.p(x, 1.35, .085), f.p(x, 1.35, .04)], .011, seg=5, color=K.ACERO)


def _ventana_abierta(B, fr, u, y, W, H, col):
    """Ventana de paso: hueco libre, repisa de piedra, cerco, persiana recogida en su cajón y hojas plegadas contra la pared de fuera."""
    c, h = K.pint(col), W / 2
    for a, e, v0, v1 in ((u - h, u - h + .05, y, y + H), (u + h - .05, u + h, y, y + H), (u - h + .05, u + h - .05, y + H - .05, y + H)):
        B.box_frame('mp_metal_pintado', fr, a, e, v0, v1, -.19, -.11, c, 'vc', 'frlkb')
    B.box_frame('mp_terrazo', fr, u - h - .06, u + h + .06, y - .045, y, -.34, .22, (1.5, 1.5, 1.5, 1), 'vc', 'frltbk')
    for x in (u - h + .2, u + h - .2):
        B.box_frame('flat', fr, x - .015, x + .015, y - .20, y - .045, 0, .18, K.liso('#3a3c3e', .5), 'vc', 'frlb')
    B.box_frame('flat', fr, u - h + .05, u + h - .05, y + H - .20, y + H - .05, -.21, -.09, K.liso('#d9d5c9', .5), 'vc', 'fkb')
    B.box_frame('flat', fr, u - h + .06, u + h - .06, y + H - .235, y + H - .20, -.16, -.145, K.liso('#6a9f97', .5), 'vc', 'fkb')
    for s in (-1, 1):
        L = min(.62, W / 3.4)
        for i in range(2):                                                       # dos hojas de lamas en acordeón
            a = u + s * (h + .04) + (0 if s > 0 else -L) + s * i * .03
            f = fr.sub(a, y + .01, .012 + .034 * i)
            B.box_frame('mp_metal_pintado', f, 0, L, 0, H - .02, 0, .026, c, 'vc', 'frltb')
            if i:
                v = .09
                while v < H - .12:
                    B.box_frame('mp_metal_pintado', f, .06, L - .06, v, v + .018, .026, .034, C.gris(c, .82), 'vc', 'ft')
                    v += .05


def _toldo_recogido(B, fr, u0, u1, v):
    """Cofre de toldo cerrado: tubo enrollado, brazos plegados y el faldón asomando."""
    al, lona = K.liso('#cfccc2', .4), K.liso('#5a918a', .85)
    B.box_frame('flat', fr, u0, u1, v + .05, v + .17, 0, .19, al, 'vc', 'frltb')
    B.tube('flat', [fr.p(u0 + .03, v, .10), fr.p(u1 - .03, v, .10)], .058, seg=8, color=lona)
    n = max(4, int((u1 - u0) / .22))
    for i in range(n):                                                           # faldón ondulado
        a, e = u0 + .03 + (u1 - u0 - .06) * i / n, u0 + .03 + (u1 - u0 - .06) * (i + 1) / n
        col = '#5a918a' if i % 2 else '#e9e4d6'
        B.quad_uv('mp_lona', [fr.p(a, v - .19 - .02 * (i % 2), .165), fr.p(e, v - .19 - .02 * ((i + 1) % 2), .165), fr.p(e, v, .16), fr.p(a, v, .16)], [(a, 0), (e, 0), (e, .2), (a, .2)], J.tinta('mp_lona', col, 1, 0.0), 'vc')
    B.tube('flat', [fr.p(u0 + .03, v - .02, .165), fr.p(u1 - .03, v - .02, .165)], .016, seg=5, color=al)
    m = max(1, int((u1 - u0) / 4))
    for i in range(m + 1):
        u = u0 + .25 + (u1 - u0 - .5) * i / m
        B.tube('flat', [fr.p(u, v - .03, .03), fr.p(u + (.5 if i < m else -.5), v - .045, .11), fr.p(u + (.1 if i < m else -.1), v - .03, .15)], .014, seg=5, color=al)


def _trastero(O, c):
    """Cuartito de bombonas y trastos pegado al bar en el callejón: cubierta de fibrocemento a un agua y puertas de chapa."""
    B, q = O.B, c['trastero']
    J.viste(O, q, 'trastero', cornisa=0, bajantes=[(-11.0, -46.5)], aires=0, macetas=0, toldos=0, contador=False, alero_cable=False)
    y0, y1 = q.alero, q.alero + .42
    for i in range(11):                                                          # planchas de 1,1 m montadas
        z0, z1 = -34.15 - i * 1.17, -34.15 - (i + 1) * 1.17 - .06
        k = 1 - .10 * (i * 7 % 3)
        B.quad_uv('mp_ondulada', [(-11.18, y0 - .02 + .006 * (i % 2), z1), (-11.18, y0 - .02 + .006 * (i % 2), z0), (-9.8 - .05 * i, y1 + .006 * (i % 2), z0), (-9.8 - .05 * i, y1 + .006 * (i % 2), z1)], [(0, 0), (1.2, 0), (1.2, 1.3), (0, 1.3)], J.tinta('mp_ondulada', '#9b9a92', k), 'vc')
        h = y0 - .026 + .006 * (i % 2)                                            # el vuelo, por debajo: sin esa cara se veía el cielo a través
        B.quad_uv('mp_ondulada', [(-11.18, h, z0), (-11.18, h, z1), (-10.68, h + .152, z1), (-10.68, h + .152, z0)], [(1.2, 0), (0, 0), (0, .45), (1.2, .45)], J.tinta('mp_ondulada', '#9b9a92', k * .9), 'vc')
    B.box_frame('flat', C.marco_xz((-11.19, -46.95), (0, 1), y0 - .05), 0, 12.8, 0, .035, -.01, .01, K.liso('#75746c', .9), 'vc', 'fkrltb')
    b.col_tris(B, [(-11.18, y0, -47), (-11.18, y0, -34.15), (-9.7, y1, -34.15), (-9.7, y1, -47)], [(0, 1, 2), (0, 2, 3)], 'metal')
    B.poly(q.mat, [(-11.0, y0 - .05, -34.3), (-9.70, y0 - .05, -34.3), (-9.70, y1 - .03, -34.3)], q.tinte, 'vc')
    for xa, xb, za, zb in ((-9.86, -9.72, -34.42, -34.290), (-10.47, -10.34, -46.910, -46.78)):       # remate de las esquinas contra la pared del bar, que no va a escuadra
        g = O.suelo((xa + xb) / 2, (za + zb) / 2)
        B.box_frame(q.mat, Frame((xa, g - .25, zb), (1, 0, 0), (0, 1, 0), (0, 0, 1)), 0, xb - xa, 0, y1 - g + .2, za - zb, 0, q.tinte, 'lm', 'fkrl')
    o = J.pano(O, q, (-11, -39.5))
    J.contadores(B, o.fr, J.pano(O, q, (-11, -39.3)).u - .4, 27.2, 2, 'callejon', 0)
    fr = o.fr
    for z, t in ((-35.3, 0), (-45.9, 1)):
        u = J.pano(O, q, (-11, z)).u
        B.tube('flat', [fr.p(u, 26.3, .03), fr.p(u, 28.5, .03)], .016, seg=5, color=K.liso('#b3713f' if t else '#c9c6bc', .4))


def _taller(O, c):
    B, ctx, q = O.B, O.ctx, c['taller']
    J.viste(O, q, 'taller', cornisa=3, cornisa_col='#efe3c6', bajantes=[(16.15, -65.3), (-7.8, -54.2), (15.9, -55.18)], bajante_col='#8f9294', aires=0, macetas=0, toldos=0, tendederos=0, reja=None, manchas=1.4)
    e = J.pano(O, q, (16.13, -59.6))
    fr, W = e.fr, e.W
    # frontón escalonado con su hilera de teja, portón corredero abierto sobre su carril y rejas blancas
    for u0, u1, h in ((W * .5 - 3.4, W * .5 + 3.4, .45), (W * .5 - 2.0, W * .5 + 2.0, .90)):
        B.box_frame(q.mat, fr, u0, u1, q.cima - .004, q.cima + h, -.20, 0, q.tinte, 'lm', 'fklrt')
        B.box_frame('mp_hormigon', fr, u0 - .04, u1 + .04, q.cima + h, q.cima + h + .06, -.25, .05, (1.6, 1.55, 1.46, 1), 'vc', 'fklrtb')
    for u0, u1, v in ((.0, W * .5 - 3.4, 0), (W * .5 + 3.4, W, 0), (W * .5 - 2.0, W * .5 + 2.0, .90)):
        J.tejadillo(B, fr, u0, u1, q.cima + v + .22, .30, .45, clave=('taller', u0))
    _letrero(B, fr, W * .5, 29.72, 'TALLER', .52, '#3b4a57')
    for p, an, h, alf in ALTAS:
        o = J.pano(O, q, p)
        v = Y_TALLER + alf
        from types import SimpleNamespace as NS
        V.reja(B, o.fr, NS(u0=o.u - an / 2, u1=o.u + an / 2, v0=v, v1=v + h), '#e3e2dc', .14, .04)
        K.calca(B, 'xorro_ampit', o.fr, o.u, v - .36, .004, an * 1.1, .6, .9, trozo=0)
    _corredera(B, fr, e.u, Y_TALLER, 3.0, 2.8, '#7f8a92', lado=-1)
    s = J.pano(O, q, (5.8, -54.75))
    _puerta_abierta(B, s.fr, s.u, Y_TALLER, 2.0, 2.2, '#7f8a92', chapa=True)
    o = J.pano(O, q, (-8.3, -60.28))
    _puerta_abierta(B, o.fr, o.u, Y_TALLER, 2.5, 2.8, '#7f8a92', chapa=True, lados='')
    for p, an in ((e, 3.0), (s, 2.0), (o, 2.5)):
        if O.suelo(*[p.fr.p(p.u, 0, .45)[k] for k in (0, 2)]) > Y_TALLER + .05:       # por el oeste la acera queda más alta: rampa por dentro
            J.rampa_dentro(B, ctx, p.fr, p.u - an / 2, p.u + an / 2, Y_TALLER)
        else:
            C.umbral(B, ctx, p.fr, p.u - an / 2, p.u + an / 2, Y_TALLER, (.95, .92, .86, 1))
    J.contadores(B, fr, e.u + 2.0, 27.35, 2, 'taller')
    K.rotulo(B, 'camera', fr, e.u + 1.85, 28.6, .01, .17, .17, dorso=False)
    for x, z in ((-3.0, -60.0), (5.5, -61.5), (11.8, -58.5)):                     # claraboyas y extractores en la cubierta
        f = Frame((x, q.alero, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        B.box_frame('mp_metal_pintado', f, -.9, .9, 0, .28, -.6, .6, K.pint('#c9cac8'), 'vc', 'frlk')
        B.box_frame('mp_lona', f, -.95, .95, .28, .34, -.65, .65, J.tinta('mp_lona', '#dfe3df', 1, 0.0), 'vc', 'frlkt')
    K.extractor(B, 1.5, q.alero, -57.2, clave='taller')
    b_ = J.pano(O, q, (2.0, -54.5))
    V.aire(O, b_.fr, b_.u + .2, 28.9, 'taller')


def _letrero(B, fr, u, v, t, al, col):
    an = V.letras(B, t, fr.sub(u - al * len(t) * .36, v, .006), al, color=col, w=.004, rug=.8, res=6)
    return an


def _corredera(B, fr, u, y, W, H, col, lado=1):
    """Portón corredero de chapa nervada, abierto del todo: la hoja queda delante de la pared, colgada de su carril."""
    c = K.pint(col)
    a = u + lado * (W / 2 + .06) if lado > 0 else u - W / 2 - .06 - (W + .1)
    f = fr.sub(a, y + .03, .05)
    L = W + .1
    B.box_frame('mp_metal_pintado', f, 0, L, 0, H, 0, .05, c, 'lm', 'frltb')
    x = .10
    while x < L - .1:
        B.box_frame('mp_metal_pintado', f, x, x + .05, .05, H - .05, .05, .072, C.gris(c, .96), 'vc', 'frl')
        x += .18
    for v in (.05, H * .5, H - .11):
        B.box_frame('mp_metal_pintado', f, .02, L - .02, v, v + .06, .05, .085, C.gris(c, .78), 'vc', 'ftb')
    u0, u1 = min(u - W / 2, a) - .1, max(u + W / 2, a + L) + .1
    B.box_frame('flat', fr, u0, u1, y + H + .05, y + H + .13, .02, .12, K.liso('#4b4e50', .5), 'vc', 'frltb')
    for x in (a + .4, a + L - .4):
        B.box_frame('flat', fr, x - .04, x + .04, y + H - .02, y + H + .07, .06, .10, K.liso('#2e3032', .5), 'vc', 'frl')
    K.calca(B, 'regalim', f, L * .7, .7, .09, .6, 1.3, .7, trozo=0)
    for p, q_ in ((u - W / 2, u - W / 2 + .07), (u + W / 2 - .07, u + W / 2)):
        B.box_frame('flat', fr, p, q_, y, y + H, -.30, .02, K.liso('#4b4e50', .5), 'vc', 'frl')
    B.box_frame('flat', fr, u - W / 2, u + W / 2, y + H - .07, y + H, -.30, .02, K.liso('#4b4e50', .5), 'vc', 'fkb')
    c0 = f.p(L / 2, 0, .04)
    B.collider_obox([round(k, 3) for k in c0], [round(L, 3), H, .10], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'metal')


def _cobertizo(O, c):
    """Entre el patio trasero y el taller: dos cuartos de chapa y el paso cubierto de en medio, con su estructura a la vista."""
    B, r = O.B, b.azar('cobertizo')
    for k in ('cob_n', 'cob_s'):
        J.viste(O, c[k], k, cornisa=0, bajantes=(), aires=0, macetas=0, toldos=0, contador=False, alero_cable=False, zocalo_=False)
    y0, y1 = 29.55, 30.15                                                        # alero al patio y encuentro con el taller
    z = -54.3
    i = 0
    while z > -66.9:                                                             # cubierta de chapa a un agua: una pieza por plancha
        z1 = z - 1.02
        paso_ = i in (6, 9)
        col = J.tinta('mp_lona', '#cfd6cf', 1, 0.0) if paso_ else J.tinta('mp_ondulada', r.choice(('#8f8f88', '#a09c92', '#7f827e', '#a3866c')), 1)
        mat = 'mp_lona' if paso_ else 'mp_ondulada'
        xa, xb, d = -11.95, -8.2 - .03 * i, .006 * (i % 2)
        P_ = [(xa, y0 + d, z1 - .05), (xa, y0 + d, z), (xb, y1 + d, z), (xb, y1 + d, z1 - .05)]
        B.quad_uv(mat, P_, [(0, 0), (1.07, 0), (1.07, 3.6), (0, 3.6)], col, 'lm')
        B.quad_uv(mat, [(p[0], p[1] - .012, p[2]) for p in P_[::-1]], [(0, 3.6), (1.07, 3.6), (1.07, 0), (0, 0)], C.gris(col, .7), 'lm')
        z, i = z1, i + 1
    b.col_tris(B, [(-11.95, y0, -67), (-11.95, y0, -54.2), (-8.1, y1, -54.2), (-8.4, y1, -67)], [(0, 1, 2), (0, 2, 3)], 'metal')
    hierro = K.liso('#5d4a3e', .7)
    for zz in (-58.95, -60.3, -61.65):                                            # correas y pies derechos del paso
        B.tube('flat', [(-11.85, y0 - .10, zz), (-8.3, y1 - .11, zz)], .04, seg=4, color=hierro)
    for xx in (-11.7, -10.0, -8.45):
        y = y0 + (xx + 11.95) / 3.75 * (y1 - y0) - .05
        B.box_frame('mp_madera', C.marco_xz((xx, -58.9), (0, -1), 0), 0, 2.8, y - .07, y, -.04, .04, (.85, .8, .75, 1), 'vc', 'fkb')
    for k, s in (('cob_n', 1), ('cob_s', -1)):                                    # peto de madera entre el muro y la chapa
        R = c[k]
        zc = PASO_COB[0] + .01 if s > 0 else PASO_COB[1] - .01
        for i in range(12):
            x = -11.55 + i * .27
            y = y0 + (x + 11.95) / 3.75 * (y1 - y0) - .03
            fr = Frame((x if s > 0 else x + .26, 0, zc), (s, 0, 0), (0, 1, 0), (0, 0, s))
            B.box_frame('mp_tabla', fr, 0, .255, R.cima - .06, y, -.02, .012, J.tinta('mp_tabla', r.choice(('#8a7a62', '#776a57', '#98876d')), 1), 'vc', 'f')
    J.contadores(B, J.pano(O, c['cob_n'], (-9.0, PASO_COB[0])).fr, .55, 27.9, 1, 'cob', 0)


def _garaje(O, c):
    B, q = O.B, c['garaje']
    J.viste(O, q, 'garaje', cornisa=3, cornisa_col='#ece8dc', recerco='#ece8dc', recerco_g=.08, reja='#57524a', bajantes=[(-21.1, -54.0), (-14.45, -57.8)], aires=0, macetas=0, toldos=0, manchas=1.6)
    o = J.pano(O, q, (-18.2, -54.0))
    J.contadores_tapia(B, o.fr, o.u - .6, o.suelo(o.u) + .25, 2, 'garaje')
    o = J.pano(O, q, (-14.45, -57.3))
    K.calca(B, 'pintada_b', J.pano(O, q, (-14.45, -55)).fr, 1.0, 27.9, .005, 1.2, .8, .55)
    O.ctx.prop('tv_antenna_01', -20.2, -55.2, .4, y=q.alero)


def _casa(O, c):
    """La casa baja de vacaciones: zaguán, porche de la esquina, chimenea y todo cerrado."""
    B, ctx, q = O.B, O.ctx, c['casa']
    J.viste(O, q, 'casa', recerco='#f4efe2', recerco_g=.10, reja='#3a2f2b', bajantes=[(-22.6, -58.0), (-38.45, -65.7)], bajante_col='#8a5a4c', aires=0, macetas=0, toldos=0, tendederos=0)
    for p in HUECOS['casa']:
        o = J.pano(O, q, p[0])
        J.escalon(B, ctx, o.fr, o.u - 1.0, o.u + 1.0, Y_CASA, (1.3, 1.05, .88, 1))
        # jambas y dintel de piedra artificial, y la hoja abierta hacia dentro la pone el interior
        for a, e, v0, v1 in ((o.u - 1.16, o.u - 1.0, Y_CASA - .2, Y_CASA + 2.2), (o.u + 1.0, o.u + 1.16, Y_CASA - .2, Y_CASA + 2.2), (o.u - 1.16, o.u + 1.16, Y_CASA + 2.2, Y_CASA + 2.38)):
            B.box_frame('mp_hormigon', o.fr, a, e, v0, v1, 0, .04, (1.7, 1.62, 1.5, 1), 'vc', 'frltb')
        V.aplique(O, o.fr, o.u + 1.45, Y_CASA + 1.95, tipo='farol')
    # poste y murete del porche de la esquina suroeste
    y = O.suelo(-37.6, -57.6)
    f = Frame((-37.75, y - .3, -57.3), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    B.box_frame(q.mat, f, -.15, .15, 0, q.alero - y + .2, -.15, .15, q.tinte, 'lm', 'frlk')
    B.box_frame('mp_hormigon', f, -.20, .20, q.alero - y + .02, q.alero - y + .18, -.20, .20, (1.6, 1.52, 1.4, 1), 'vc', 'frlkb')
    B.collider_obox([-37.75, y - .1, -57.3], [.3, 3.2, .3], 0.0, 'plaster')
    J.chimenea(B, -32.6, -59.3, q.alero + .75, 1.45, 'capucha', .56, col='#e6d5bf')
    J.chimenea(B, -35.6, -64.0, q.alero + .5, .9, 'tubo')
    V.antena(B, -26.0, q.alero + .6, -63.0, 2.4, 'casa')
    o = J.pano(O, q, (-31.0, -57.25))
    J.contadores_tapia(B, o.fr, o.u - .6, o.suelo(o.u) + .15, 2, 'casa')
    o = J.pano(O, q, (-22.7, -59.6))
    for a, e, v0, v1, w0, w1, k in ((-.15, .15, 0, .36, .005, .10, '#3f4a46'), (-.17, .17, .36, .38, .005, .12, '#343d3a'), (-.10, .10, .27, .30, .10, .104, '#14171a')):
        B.box_frame('flat', o.fr, o.u + a, o.u + e, Y_CASA + 1.2 + v0, Y_CASA + 1.2 + v1, w0, w1, K.liso(k, .45), 'vc', 'frltb')


def _solar(O, c):
    """La casa del solar del pino: galería de arcos delante, balaustrada arriba y tejado que la cubre."""
    B, q, e = O.B, c['solar'], c['solar_e']
    J.viste(O, q, 'solar', recerco='#f0e6cf', recerco_g=.10, reja='#3a2f2b', imposta='#f0e6cf', bajantes=[(-25.95, -50.4), (-25.55, -35.0)], aires=.3)
    J.viste(O, e, 'solar_e', bajantes=[(-14.72, -39.3)], aires=.9, cornisa=3, cornisa_col='#8f8d84', manchas=1.3)
    o = J.pano(O, q, (-20.5, -34.65))
    y = O.suelo(-20.3, -33.6) + .16
    J.porche(O, o.fr, .15, o.W - .15, 1.62, y, 2.72, arcos=3, tinte=q.tinte, mat=q.mat, teja=False, rosca='#b0683f', machon=.36, clave='solar')
    y2 = y + 2.74
    L = [o.fr.p(.25, y2, 0), o.fr.p(.25, y2, 1.50), o.fr.p(o.W - .25, y2, 1.50), o.fr.p(o.W - .25, y2, 0)]
    J.balaustrada(B, L, .92, paso=.20, col='#f0ebdf', machon=2.4)
    for u in (.3, o.W / 2, o.W - .3):                                            # pilares que llegan al alero
        B.box_frame(q.mat, o.fr, u - .14, u + .14, y2, q.alero - .1, 1.36, 1.64, q.tinte, 'vc', 'frlk')
    B.box_frame(q.mat, o.fr, .1, o.W - .1, q.alero - .42, q.alero - .12, 1.38, 1.62, q.tinte, 'vc', 'fkb')
    g = Frame((-16.585, O.suelo(-16.3, -38.7) - .3, -38.915), (1, 0, 0), (0, 1, 0), (0, 0, 1))                 # tapa la rendija entre la casa y su cuerpo del este
    H = q.alero - g.p(0, 0, 0)[1] - .05                                           # solo lo que asoma, y a trozos: con la cara entera, dos de sus esquinas quedaban dentro del muro y salía negra
    for i in range(5):
        B.box_frame(q.mat, g, -.05, .05, H * i / 5, H * (i + 1) / 5, -.018, .055, q.tinte, 'vc', 'fr')
    J.chimenea(B, -22.6, -44.5, q.alero + .9, 1.2, 'capucha')
    V.antena(B, -19.6, q.alero + .7, -47.5, 2.6, 'solar')
    p = J.pano(O, q, (-25.9, -48.0))
    J.contadores_tapia(B, p.fr, p.u - .5, p.suelo(p.u) + .2, 2, 'solar')
    # patinillo cegado del oeste: celosía de mortero de arriba abajo
    f = Frame((-25.76, O.suelo(-25.9, -42.6), -43.75), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    J.celosia_hormigon(B, f, 2.25, 2.5, 'ojo', pieza=.25)
    B.box_frame('mp_hormigon', f, -.02, 2.27, 2.5, 2.6, -.14, .04, (1.5, 1.45, 1.36, 1), 'vc', 'ftbk')


def _norte(O, c):
    B, n, p, a = O.B, c['norte'], c['pizza'], c['andaluza']
    J.viste(O, n, 'norte', cornisa=2, imposta='#8499a6', recerco='#8499a6', recerco_g=.07, reja='#4a423b', aires=.2, bajantes=[(-27.8, -66.6), (-37.0, -80.0)])
    C.balcones(O, n, (-32, -66.35), [(.6, 7.9)], [1], 1.05, canto=(1.6, 1.52, 1.4, 1))
    J.azotea(O, n, 'norte', caseta=(-31.0, -76.0, 3.0, 3.4, 2.5), solar=True, ropa=False)
    # pizzería: arcos ciegos de ladrillo, cornisa y cartel oscuro
    J.viste(O, p, 'pizza', cornisa=2, cornisa_col='#e9ddc4', bajantes=(), aires=0, contador=False, puertas=False, alero_cable=False)
    e = J.pano(O, p, (15.6, -72.5))
    for z, L in ((-74.2, 2.5), (-71.2, 2.1)):
        u, y = J.pano(O, p, (15.6, z)).u, O.suelo(16.2, z)
        _rosca_ciega(B, e.fr, u, y + 1.95, L, '#a8603c')
    B.box_frame('mp_tabla', e.fr, 2.2, 7.0, p.cima - .95, p.cima - .30, .0, .07, J.tinta('mp_tabla', '#33261f'), 'vc', 'frltb')
    V.letras(B, 'PIZZERIA', e.fr.sub(2.75, p.cima - .80, .074), .36, color='#d9c9a0', res=6)
    s = J.pano(O, p, (5.5, -67.9))
    for k in range(5):
        u = s.W * (k + .5) / 5
        _rosca_ciega(B, s.fr, u, O.suelo(5, -67.2) + 1.9, 2.6, '#a8603c', True)
    K.cil(B, Frame((9.0, p.alero, -74.0), (1, 0, 0), (0, 1, 0), (0, 0, 1)), 0, 0, 0, .18, 2.2, K.liso('#8b8f91', .35), 10)
    # neoandaluza: arcos lobulados de ladrillo, balcón con balaustrada blanca, cornisa de barro y casetones de teja en la azotea
    J.viste(O, a, 'andaluza', cornisa=2, cornisa_col='#b06c48', imposta='#b06c48', reja='#b08a3c', bajantes=(), aires=0, recerco='#b06c48', alero_cable=False)
    y1 = a.y + 3.4
    for pt, g in (((13.35, -79.3), 2), ((12.1, -83.1), 1), ((3.0, -84.05), 6)):
        o = J.pano(O, a, pt)
        W = o.W
        f = Frame(o.fr.p(0, 0, 1.25), o.fr.U, o.fr.V, o.fr.W)
        m, t = .42, W / g
        y0 = o.suelo(W / 2)
        A = [(t * i + m / 2 + .05, t * (i + 1) - m / 2 - .05) for i in range(g)]
        J.arcada(B, f, y0 - .4, y1, 0, W, A, y0 + 1.95, .3, a.tinte, flecha=min(.95, (A[0][1] - A[0][0]) / 2), lobulos=5, rosca='#a8603c', rosca_g=.20, n=20, mat=a.mat)
        B.box_frame('mp_hormigon', o.fr, 0, W, y1 - .14, y1, 0, 1.28, (1.3, .95, .75, 1), 'lm', 'ftb')
        J.balaustrada(B, [o.fr.p(.05, y1, 1.16), o.fr.p(W - .05, y1, 1.16)], .95, paso=.24, machon=2.8, seg=4, basta=True, choca=False)
    for x, z in ((-5.5, -79.5), (8.5, -79.8)):
        R = [(x + 1.7, z + 1.5), (x - 1.7, z + 1.5), (x - 1.7, z - 1.5), (x + 1.7, z - 1.5)]
        for i in range(4):
            fr, W = b.marco(R[i], R[(i + 1) % 4])
            C.quad(B, a.mat, fr, 0, a.alero, W, a.alero + 2.3, 0, a.tinte, 'lm')
            B.box_frame('mp_persiana', fr, W / 2 - .5, W / 2 + .5, a.alero + .8, a.alero + 1.9, 0, .02, J.tinta('mp_persiana', '#8a6a4f'), 'vc', 'f')
        J.tejado(B, R, a.alero + 2.3, .35, .42, 'cuatro', lejos=False, clave=(x, 'cas'), choca=False)


def _rosca_ciega(B, fr, u, v, L, col, relleno=False):
    """Arco de ladrillo resaltado sobre la pared, con sus jambas."""
    g, w, c = .26, .068, J.tinta('mp_ladrillo', col)                              # por delante del zócalo de ladrillo (5 cm): iban en el mismo plano
    r0, n = L / 2, 12
    P_ = [(u + r * math.cos(math.pi * i / n), v + r * .62 * math.sin(math.pi * i / n)) for r in (r0, r0 + g) for i in range(n + 1)]
    s = 0.0
    for i in range(n):
        a, e, f, h = P_[i], P_[i + 1], P_[n + 2 + i], P_[n + 1 + i]
        d = math.dist(a, e)
        B.quad_uv('mp_ladrillo', [fr.p(*q, w) for q in (a, h, f, e)], [(0, s), (g, s), (g, s + d), (0, s + d)], c, 'vc')
        B.quad_uv('mp_ladrillo', [fr.p(*h, w), fr.p(*h, 0), fr.p(*f, 0), fr.p(*f, w)], [(0, s), (w, s), (w, s + d), (0, s + d)], c, 'vc')
        s += d
    for a in (u - r0 - g, u + r0):
        B.box_frame('mp_ladrillo', fr, a, a + g, v - 2.3, v, 0, w, c, 'vc', 'frl')
    if relleno:
        B.poly('mp_enfoscado', [fr.p(u - r0, v - 2.2, .004), fr.p(u + r0, v - 2.2, .004)] + [fr.p(*P_[i], .004) for i in range(n + 1)], K.enf('#cdb58e'), 'lm')


def _conca(O, c):
    """La acera de enfrente de Conca: cuatro casas pegadas, cada una de un tipo."""
    B = O.B
    q = c['con_a']                                                               # A: beis con recuadros granates de arriba abajo
    J.viste(O, q, 'con_a', reja='#5a322e', bajantes=[(-55.05, -65.5), (-54.55, -44.9)], imposta='#6b3a36', aires=.15)
    o = J.pano(O, q, (-54.8, -55.0))
    y0 = q.y + 3.10
    for z in (-63.2, -59.9, -56.6, -52.6, -49.3, -46.3):
        u = J.pano(O, q, (-54.8, z)).u
        for a, e in ((u - .86, u - .70), (u + .70, u + .86)):
            B.box_frame('mp_enfoscado', o.fr, a, e, y0, q.alero - .18, 0, .05, K.enf('#6b3a36'), 'vc', 'frl')
        B.box_frame('mp_enfoscado', o.fr, u - .70, u + .70, y0 + .02, q.y + 4.0, 0, .022, K.enf('#efe8d8'), 'vc', 'ft')
    for u0, u1 in V.tramos_en(o, q.y + 2.75):
        B.box_frame('mp_enfoscado', o.fr, u0, u1, q.y + 2.55, q.y + 3.08, 0, .012, K.enf('#f1ede2'), 'vc', 'fb')
    J.chimenea(B, -64.0, -52.0, q.alero + 2.4, 1.1, 'ladrillo')
    V.antena(B, -60.5, q.alero + 1.2, -60.0, 2.6, 'con_a')
    q = c['con_b']                                                               # B: crema con cercos ocres y balcón de hierro blanco y verde
    J.viste(O, q, 'con_b', recerco='#f3efe4', recerco_g=.14, bajantes=[(-54.33, -38.6)], imposta='#f3efe4', aires=0)
    o = J.pano(O, q, (-54.4, -41.5))
    y = q.y + 3.1
    B.box_frame('mp_hormigon', o.fr, .35, o.W - .35, y - .15, y, 0, .95, (1.6, 1.5, 1.35, 1), 'lm', 'ftblr')
    fr = o.fr
    C.baranda(B, [fr.p(.4, y, 0), fr.p(.4, y, .9), fr.p(o.W - .4, y, .9), fr.p(o.W - .4, y, 0)], 1.0, '#eceae2', .12, False)
    B.box_frame('flat', fr, .38, o.W - .38, y + .98, y + 1.02, .86, .94, K.liso('#4d7358', .4), 'vc', 'frltb')
    J.balcon_invierno(O, fr, .6, o.W - .6, y, .95, 'con_b')
    q = c['con_d']                                                               # D: gemelas de piedra y ladrillo visto
    J.viste(O, q, 'con_d', bajantes=[(-54.05, -28.4)], imposta='#efe6d2', reja='#33302c', aires=.2)
    o = J.pano(O, q, (-54.1, -33.0))
    zs = [J.pano(O, q, (-54.1, z)).u for z in (-38.15, -35.35, -30.4, -28.25)]
    for u in zs:
        u = min(max(u, .17), 10)
        B.box_frame('mp_ladrillo', o.fr, u - .17, u + .17, q.y - .3, q.alero - .1, 0, .07, (1.35, 1.1, .92, 1), 'vc', 'frl')
    p0 = J.pano(O, q, (-54.1, -32.75))
    del p0
    for z in (-36.7, -33.0):
        t = J.pano(O, q, (-54.1, z))
        y = q.y + 3.05
        B.box_frame('mp_hormigon', t.fr, t.u - 1.2, t.u + 1.2, y - .14, y, 0, .75, (1.5, 1.42, 1.3, 1), 'vc', 'ftblr')
        C.baranda(B, [t.fr.p(t.u + d, y, w) for d, w in ((-1.15, 0), (-1.15, .7), (1.15, .7), (1.15, 0))], 1.0, '#33302c', .12, False)
    t = J.pano(O, q, (-54.1, -35.3))
    J.contadores_tapia(B, t.fr, t.u + .3, t.suelo(t.u) + .2, 1, 'con_d')
    q = c['con_e']                                                               # E: amarilla con esquinas de ladrillo
    J.viste(O, q, 'con_e', cornisa=2, cornisa_col='#b06c48', recerco='#c9986a', bajantes=[(-53.97, -23.1)], imposta='#c9986a', aires=.3)
    o = J.pano(O, q, (-54.0, -25.5))
    for u in (.0, o.W - .34):
        for i in range(int((q.alto - .3) / .42)):
            a = .34 if i % 2 else .24
            B.box_frame('mp_ladrillo', o.fr, u if u < 1 else o.W - a, a if u < 1 else o.W, q.y + .1 + .42 * i, q.y + .1 + .42 * (i + 1), 0, .035, (1.35, 1.1, .92, 1), 'vc', 'frlt')
    K.rotulo(B, 'lloguer', o.fr, o.W * .45, q.y + 3.55, .03, .9, .63, dorso=False)
    for k in ('con_b', 'con_d', 'con_e'):
        J.azotea(O, c[k], k, deposito=k == 'con_e', ropa=False)


_IDAS = (('REGALS', '#7f9aa8'), ('MOBLES', '#a88f78'), ('MERCERIA', '#a67f86'), ('ESPORTS', '#8a9a82'), ('TAPISSOS', '#a3917a'), ('JOGUINES', '#9a8f6a'), ('LLIBRES', '#7d93a0'), ('SABATES', '#a07f74'))     # lo que se lee todavía en las cajas de rótulo


def _pilastra(B, o, u, h, w, zoc, viga, cima, col):
    """Pilar que asoma w del muro. Los costados van partidos a ras de suelo, sobre el zócalo y bajo la viga: la luz se hornea en
    las esquinas de cada cara, y con las cuatro enterradas el costado entero salía negro."""
    g = o.suelo(u)
    B.box_frame('mp_hormigon', o.fr, u - h, u + h, g - .3, cima, 0, w, col, 'lm', 'f')
    for v0, v1, w0 in ((g - .3, g + .08, 0), (g + .08, zoc + .03, .034), (zoc + .03, viga - .05, .004), (viga - .05, viga + .02, 0)):
        B.box_frame('mp_hormigon', o.fr, u - h, u + h, v0, v1, w0, w, col, 'vc', 'rl')


def _bajos(O, c):
    """Los bajos comerciales: pilares de hormigón, franja de rótulos vacía, carteles de traspaso y la baranda de la terraza de encima."""
    B, ctx, q = O.B, O.ctx, c['bajos']
    J.viste(O, q, 'bajos', cornisa=0, bajantes=[(53.05, -41.9), (53.55, -52.6), (54.7, -76.8), (63.6, -40.94)], aires=0, macetas=0, toldos=0, tendederos=0, manchas=1.1, corona=.05, contador=False, puertas=False, alero_cable=False)
    horm, idas = (1.35, 1.32, 1.24, 1), 0
    for p0, zs in (((53.3, -46.7), (-41.7, -45.3, -48.5, -51.9)), ((54.1, -65.0), (-52.3, -57.3, -62.0, -66.8, -71.7, -77.9))):
        o = J.pano(O, q, p0)
        for z in zs:                                                             # pilares a la vista entre locales
            u = min(o.W - .2, max(.2, J.pano(O, q, (_x_bajos(z), z)).u))
            _pilastra(B, o, u, .2, .10, q.y + q.zocalo_h, q.y + 2.95, q.cima, horm)
        y = q.y + 2.95
        B.box_frame('mp_hormigon', o.fr, 0, o.W, y, q.alero - .02, 0, .14, horm, 'lm', 'ftb')
        B.box_frame('mp_hormigon', o.fr, 0, o.W, q.alero - .02, q.alero + .16, 0, .70, (1.5, 1.45, 1.36, 1), 'lm', 'ftb')
        L = [o.fr.p(.05, q.alero + .16, .62), o.fr.p(o.W - .05, q.alero + .16, .62)]
        C.baranda(B, L, 1.0, '#8a4a3a', .13, True)
        for u0, u1 in ((.3, o.W - .3),):
            n = int((u1 - u0) / 4.6)
            for i in range(n):                                                   # cajas de rótulo apagadas, cada una de su tienda ida
                a = u0 + (u1 - u0) * i / n + .5
                if b.azar('rotul', i, p0).random() < .6:
                    t = _IDAS[idas % len(_IDAS)]
                    idas += 1
                    V.letras(B, t[0], o.fr.sub(a + .32, y + .165, .2515), .22, color=K.liso(t[1], .55), w=.004, res=6)
                    B.box_frame('flat', o.fr, a, a + 3.0, y + .06, y + .50, .14, .25, K.liso(b.azar('rotul2', i, p0).choice(('#d8d4c8', '#b9c2c4', '#c9b89a')), .5), 'vc', 'frltb')
    for z, cel in ((-64.4, 'traspas'), (-74.2, 'lloguer')):
        o = J.pano(O, q, (_x_bajos(z), z))
        K.rotulo(B, cel, o.fr, o.u + .5, q.y + 1.75, -.16, .8, .56, dorso=False)
        K.calca(B, 'vidre_brut', o.fr, o.u - .6, q.y + 1.5, -.165, 1.4, 1.5, .8, trozo=0)
        K.calca(B, 'papers', o.fr, o.u - .4, q.y + .7, -.16, 1.2, .7, .6, trozo=0)
    for p, an, _, alf in LUCES['este']:                                            # alféizar de los dos escaparates, hasta la cara de fuera
        o = J.pano(O, q, p)
        B.box_frame('mp_terrazo', o.fr, o.u - an / 2, o.u + an / 2, Y_ESTE + alf - .05, Y_ESTE + alf + .004, -.27, .03, (1.35, 1.3, 1.22, 1), 'vc', 'ftb')
    o = J.pano(O, q, LUCES['este'][0][0])                                          # el vinilo de las últimas rebajas, medio ido
    K.calca(B, 'vinil_rebaixes', o.fr, o.u + .52, Y_ESTE + 1.95, -.155, 1.5, .42, .6, trozo=0)
    for z, cel in ((-43.6, 'pintada_a'), (-59.6, 'pintada_b'), (-69.2, 'pintada_a')):
        o = J.pano(O, q, (_x_bajos(z), z))
        K.calca(B, cel, o.fr, o.u, q.y + 1.15, -.10, 2.4, 1.3, .75)
        g = [o.suelo(o.u + k * .35) for k in range(-5, 6)]                       # umbral: la acera cae y dejaba ver luz por debajo del cierre
        B.box_frame('mp_hormigon', o.fr, o.u - 1.75, o.u + 1.75, min(g) - .15, max(g) + .03, -.22, .05, (1.05, 1.02, .96, 1), 'vc', 'frlt')
    # escalera que sube del paseo a la terraza de los bloques, al final de la hilera
    p, d, an = (51.6, -87.6), (.735, .678), 2.6
    y0 = O.suelo(*p)
    C.escalera(B, p, d, an, y0, q.alero + .1, .42, lados='id', macizo=True, n=23)
    N = (-d[1], d[0])
    for s in (-1, 1):
        a = (p[0] + N[0] * s * an / 2, p[1] + N[1] * s * an / 2)
        e = (a[0] + d[0] * 9.2, a[1] + d[1] * 9.2)
        C.baranda(B, [(a[0], y0 + .15, a[1]), (e[0], q.alero + .1, e[1])], .95, '#8a4a3a', .16, True)
    # el local al que se entra: puerta de la avenida plegada contra la pared, umbrales y la de servicio, de chapa
    for (pt, _, h, _), x, t in zip(HUECOS['este'], ('#7c7f82', '#8b8f8c'), (False, True)):
        o = J.pano(O, q, pt)
        J.escalon(B, ctx, o.fr, o.u - 1.0, o.u + 1.0, Y_ESTE)
        _puerta_abierta(B, o.fr, o.u, Y_ESTE, 2.0, h, x, chapa=t, lados='id' if t else '')
    o = J.pano(O, q, HUECOS['este'][1][0])
    V.aplique(O, o.fr, o.u, Y_ESTE + 2.72, tipo='farol')
    J.contadores(B, o.fr, o.u + 2.0, Y_ESTE + 1.2, 2, 'bajos')
    J.cable_alero(B, o, q.alero - .34, 3, 'bajos')
    K.calca(B, 'pintada_b', o.fr, o.u + 3.2, Y_ESTE + 1.1, .005, 1.6, .9, .5)
    for x, v, an, al in ((60.2, 2.55, .5, .35), (55.9, .55, .35, .25)):                  # rejillas de ventilación
        w = J.pano(O, q, (x, -41.1))
        for k in range(6):
            B.box_frame('flat', w.fr, w.u - an / 2, w.u + an / 2, Y_ESTE + v + al * k / 6, Y_ESTE + v + al * (k + .6) / 6, 0, .03, K.liso('#8f9492', .5), 'vc', 'frltb')


def _terraza(O, c):
    """La terraza del bar a medio recoger: cadena, dos mesas puestas y lo demás apilado contra la pared."""
    ctx, r = O.ctx, b.azar('terraza_bar')
    y = lambda x, z: O.suelo(x, z)  # noqa: E731
    M = [(-8.9, -30.9, .2, 2), (2.0, -30.2, -.15, 1), (10.6, -30.6, .5, 2)]       # mesas que quedan fuera: lejos de las puertas
    for x, z, a, n in M:
        ctx.prop('mp_mesa_terraza', x, z, a, y=y(x, z))
        for i in range(n):
            g = a + math.pi * i + r.uniform(-.5, .5)
            ctx.prop('mp_silla_terraza', x + .78 * math.sin(g), z + .78 * math.cos(g), g + math.pi + r.uniform(-.3, .3), y=y(x, z))
    for x, z, n in ((-8.9, -32.35, 5), (-8.2, -32.4, 3), (-6.4, -32.35, 4), (4.3, -32.4, 4), (9.3, -32.35, 4)):
        for i in range(n):                                                       # sillas encajadas
            ctx.prop('mp_silla_terraza', x + .004 * i, z + .035 * i, math.pi + r.uniform(-.02, .02), y=y(x, z), dy=.085 * i)
    for x, z in ((-1.1, -32.5), (-.35, -32.45)):
        ctx.prop('mp_mesa_terraza', x, z, 0.0, y=y(x, z))
    for x, z in ((-10.9, -31.9), (-5.35, -32.35), (4.95 + 3.4, -32.3), (11.9, -32.2)):                # sombrillas cerradas y atadas
        J.sombrilla_cerrada(O, x, z, y(x, z), '#e4dcc8' if x < 9 else '#5a918a')
    J.hojarasca(O, [(-5.6, -32.6, 'pared', 0.0), (8.4, -32.5, 'pared', 0.0), (-9.3, -29.3, 'suelta', 1.0), (5.2, -28.8, 'suelta', 2.0)], 'terraza')


# ------------------------------------------------------------------------------------------------ suelos de la manzana
def _suelos(B, ctx):
    """Patios de hormigón viejo, callejón y paso. El borde va a la cota de ctx.suelo."""
    b.tapa(B, 'mp_hormigon', [[(-7.9, -58.85), (-8.35, -58.85), (-8.35, -54.4), (-7.9, -54.4)]], lambda x, w: ctx.suelo(x, w) - .012, (.92, .9, .86, 1), 'lm', paso=.8, colision='concrete')      # rendija entre el cobertizo y el taller
    for z in ZONAS_SUELO:
        col = {'ja_cobertizo': (.82, .79, .74, 1), 'ja_trasero': (.92, .87, .79, 1), 'ja_callejon': (.78, .76, .71, 1)}.get(z['id'], (.86, .82, .75, 1))
        b.tapa(B, 'mp_hormigon', [z['anillo']], lambda x, w: ctx.suelo(x, w), col, 'lm', paso=1.2, colision='concrete')
    for x, z, a, e, g in ((-12.6, -35.5, 1.1, .5, 1.5), (-12.2, -44.0, 1.5, .55, 1.6), (-12.9, -50.2, .9, .6, .3), (-17.5, -62.5, 1.8, .9, .2), (-20.6, -60.2, 1.0, .6, 1.0), (-4.5, -51.4, 1.7, .8, .1), (5.6, -50.3, 1.2, .5, .0), (12.2, -52.3, 1.4, .8, .4), (-20.0, -52.3, 1.4, .5, .0), (-10.2, -60.3, 1.0, .5, .2), (60.7, -33.4, 1.6, .8, .5), (58.0, -37.3, 1.1, .5, 1.2)):
        J.charco(B, x, z, float(ctx.suelo(x, z)), a, e, g)
    r = b.azar('verdin')
    for x, z in ((-11.2, -48.5), (-14.1, -56.5), (-14.0, -39.0), (-22.5, -65.5), (-9.0, -53.6), (15.0, -54.6)):
        B.wear.append(dict(t='dirt', p=(x, z), y=float(ctx.suelo(x, z)), r=(1.1, .7), yaw=r.uniform(0, 3), k=.7, s=r.randrange(1 << 20)))


def _patios(B, ctx, O):
    """Lo suelto de los patios, pegado a las paredes: no estrecha ningún paso por debajo de 1,8 m."""
    S = lambda x, z: float(ctx.suelo(x, z))  # noqa: E731
    P_ = [('butane_bottle_01', -11.45, -47.5, .2), ('butane_bottle_01', -11.2, -47.9, 1.3), ('tire_stack_01', -12.3, -65.9, .4), ('tire_stack_01', -13.1, -66.0, 1.0), ('barrel_oil_02', -12.25, -64.6, .0), ('mp_palet', -19.6, -65.9, .05),
          ('cable_reel_01', -15.3, -58.9, .3), ('ladder_wood_01', -14.25, -45.35, 1.57), ('hand_truck_01', 2.9, -48.45, .1), ('aspidistra_pot_01', -22.2, -60.0, .0), ('aspidistra_pot_01', -22.2, -63.1, 1.0),
          ('mp_hierba_01', -14.25, -53.2, 0), ('mp_hierba_02', -11.15, -49.4, 1), ('mp_hierba_01', -22.6, -66.2, 2), ('mp_hierba_02', 15.9, -54.9, 2),
          ('mp_contenedor', 62.95, -35.6, -1.53), ('mp_palet_pila', 62.95, -38.2, 1.60), ('mp_palet', 62.9, -33.2, 1.45), ('aspidistra_pot_01', 60.6, -40.45, .4),       # patio lateral de los bajos: todo contra la tapia del este
          ('mp_hierba_01', 63.5, -30.4, 1.6), ('mp_hierba_02', 53.05, -35.2, 1.5), ('mp_hierba_01', 63.6, -40.3, .2)]
    for pid, x, z, a in P_:
        ctx.prop(pid, x, z, a, y=S(x, z))
        if pid == 'tire_stack_01':
            J.alma_neumaticos(B, x, S(x, z), z, a)
    J.hojarasca(O, [(-14.15, -36.5, 'pared', 1.57), (-11.3, -33.2, 'rincon', 0), (-22.4, -65.6, 'rincon', 1.57), (-15.5, -66.1, 'pared', 0), (-8.9, -53.8, 'rincon', 0), (11.0, -54.7, 'pared', 3.14), (-25.0, -53.6, 'pared', 0), (-18.0, -51.2, 'pared', 3.14), (-10.9, -58.95, 'pared', 0), (63.3, -29.9, 'rincon', 3.1), (53.9, -40.35, 'rincon', 0), (62.2, -36.9, 'suelta', 1)], 'patios')


def construir(B, ctx):
    O = obra(B, ctx)
    _suelos(B, ctx)
    if getattr(ctx, 'solo_desgaste', False):
        O.levanta()
        return
    O.levanta()
    _patios(B, ctx, O)
    print('[norte] ' + ', '.join(f'{k} {v}' for k, v in sorted(O.cuenta.items(), key=lambda t: -t[1]) if v > 250))
