"""La manzana de la oficina y lo que se ve al sur, al oeste y al sureste del Barri de Jaén: volúmenes y fachadas (ZONA_3 §4.2, §4.3 y §4.4).

Dibuja las partes del Catastro con z ≥ −14 y, al este de la avenida, con z ≥ −28: justo lo que no está en ja_edif_norte.RESERVA. La oficina, los
comercios de detrás, las casas de enfrente de Conca, los dos bloques grises, el centro de salud (la pérgola de su explanada es de ja_plaza) y la nave del súper van a mano; lo demás, con
ventanas y tejas planas (`lejos`). El interior de la oficina está en ja_int_sur.py, que usa OFI y HUECOS de aquí. Las tapias son de ja_tapias.py; los suelos,
de ja_suelo.py. Los rótulos son inventados.
"""
import math

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import datos as D
from . import ja_calles  # noqa: F401  (al importarlo, ctx.suelo da la cota terminada)
from . import pz_edif_comun as C
from . import pz_viste as V
from . import ja_edif_comun as J

TODAS = tuple(range(24))                                                         # en `caras`, un índice da alero de teja sin poner ventanas
T = lambda ref, n: f'{ref}CF2461S_part{n}'  # noqa: E731

# ------------------------------------------------------------------------------------------------ la oficina: medidas que comparten fachada e interior
OFI = dict(sala=[(-8.7, 30.8), (1.2, 32.4), (-.5, 44.2), (-9.2, 43.2)], techo=2.9)
MACIZO = [(-9.6, 29.6), (2.2, 31.4), (.2, 45.4), (-10.2, 44.2)]                  # contorno del trazado: la línea de tiro es esta
OFI_O, OFI_E = [(-9.6, 29.6), (-3.6, 30.515), (-4.7, 37.15), (1.22, 38.13), (.2, 45.4), (-10.2, 44.2)], [(-3.6, 30.515), (2.2, 31.4), (1.22, 38.13), (-4.7, 37.15)]
CASETA = [(-16.45, 22.35), (-12.6, 22.6), (-12.75, 24.0), (-16.6, 23.95)]
# huecos de paso: (punto en la cara de fuera, ancho, alto, cuerpo, rumbo en grados)
HUECOS = [((-5.0, 30.3), 2.0, 2.2, 'ofi_o', 8), ((1.6, 35.5), 2.0, 2.2, 'ofi_e', 98), ((-9.95, 41.0), 2.0, 2.2, 'ofi_o', 278)]
# ventanas abiertas de verdad: por ellas se ve, se dispara y no se pasa. (punto en la cara de fuera, ancho fuera, ancho dentro, alféizar, dintel, cuerpo, hojas que le quedan)
VENTANAS = [((-1.6, 30.8), 1.6, 2.3, 1.05, 2.25, 'ofi_e', 'id'), ((-9.85, 35.9), 1.5, 2.1, 1.05, 2.25, 'ofi_o', 'd')]
AZUL, VERDE = '#3a5a76', '#4a7377'                                               # franja del rótulo y carpintería


def piso_oficina(ctx):
    """El piso de la sala: cinco centímetros por encima del patio en la puerta más alta."""
    return round(max(float(ctx.suelo(x, z)) for x, z in ((-5.1, 29.4), (2.6, 35.6), (-10.6, 40.9))) + .05, 3)


def _centro(p):
    r = p['anillos'][0]
    return (min(q[0] for q in r) + max(q[0] for q in r)) / 2, (min(q[1] for q in r) + max(q[1] for q in r)) / 2


def _reserva():
    out = []
    for p in D.catastro('mp_jaen')['partes']:
        x, z = _centro(p)
        if not (z < -14 and not (x > 35 and z > -28)) and -126 < x < 155 and z < 185:
            out.append(p['id'])
    return out


RESERVA = _reserva()
_O = None


def obra(B, ctx):
    """Los edificios declarados, una vez por montaje."""
    global _O
    if _O is None or _O.B is not B:
        _O = _declara(J.Obra(B, ctx))
    return _O


# ------------------------------------------------------------------------------------------------ declarar
def _declara(O):
    c = O.cuerpos_ja = {}
    P = lambda k, pid, alto, **a: c.__setitem__(k, O.parte(pid, alto, **a))  # noqa: E731
    Q = lambda k, ring, y, alto, **a: c.__setitem__(k, O.cuerpo(k, ring, y=y, alto=alto, **a))  # noqa: E731
    _oficina_(O, c, Q)
    _comercios_(O, c, P, Q)
    _conca_(O, c, P, Q)
    _este_(O, c, P, Q)
    _lejos_(O, c)
    O.luego(_detalles)
    return O


def _oficina_(O, c, Q):
    y = piso_oficina(O.ctx)
    paso = lambda k: [(p, 'x', an, 0.0, al, dict(cerco=False)) for p, an, al, cu, _ in HUECOS if cu == k] + [(p, 'x', an, v0, v1 - v0, dict(cerco=False)) for p, an, _, v0, v1, cu, _ in VENTANAS if cu == k]  # noqa: E731
    com = dict(color='#e3c49c', mat='mp_raspado', edad=dict(base='lluvia', corona=.55, corona_k=.42), carp=VERDE, persiana='#c9c5b8', caras='', pb=3.35, piso=3.0, zocalo='aplacado', zocalo_h=.75, zocalo_col='#a89c88', reja_col='#2a2b2d', cerradas=.5, tinte_cub=(1.15, .74, .55, 1))
    v, a1 = lambda p, an, v0=1.0, al=1.25, **o: (p, 'v', an, v0, al, o), 4.35  # noqa: E731
    Q('ofi_o', OFI_O, y, 6.35, n=2, peto=.45, **com, extra=paso('ofi_o') + [
        v((-7.95, 29.85), 1.1, baja=1.0), v((-8.1, 29.85), 1.5, a1, 1.3, baja=.55), v((-5.3, 30.25), 1.5, a1, 1.3, baja=1.0),
        v((-9.75, 32.4), 1.5, baja=1.0), v((-9.7, 31.6), 1.3, a1, 1.3, baja=.3), v((-9.8, 35.0), 1.3, a1, 1.3, baja=1.0), v((-9.9, 38.4), 1.3, a1, 1.3, baja=1.0), v((-10.05, 41.8), 1.3, a1, 1.3, baja=.8),
        v((-8.0, 44.45), .7, 1.55, .6, baja=0.0), v((-6.6, 44.6), .7, 1.55, .6, baja=0.0), v((-2.4, 45.1), 1.5, a1, 1.3, baja=1.0), v((-7.0, 44.55), 1.5, a1, 1.3, baja=.2),
        v((.6, 42.6), 1.6, baja=1.0), v((.5, 43.2), 1.5, a1, 1.3, baja=.6), v((.95, 40.0), 1.5, a1, 1.3, baja=1.0),
        ((-2.6, 37.5), 'b', 2.4, 3.42, 2.15, dict(baja=.15)), v((-4.15, 33.8), 1.3, a1, 1.3, baja=1.0)])
    Q('ofi_e', OFI_E, y, 3.35, n=1, peto=.34, azotea=True, **com, extra=paso('ofi_e') + [v((.75, 31.2), 1.3, baja=1.0), v((2.0, 32.9), 1.5, baja=1.0)])
    Q('caseta', CASETA, O.suelo(-14.5, 24.3), 2.55, n=1, peto=.0, caras='', color='#e9ddc6', mat='mp_cal', edad='salitre', zocalo=None, sucio=1.0, vuelo=.18, cubierta=True, tinte_cub=(1.5, 1.42, 1.3, 1),
      extra=[((-13.8, 24.0), 'p', .9, .04, 2.0, dict(color='#6f7f83')), ((-15.5, 24.0), 'p', .9, .04, 2.0, dict(color='#6f7f83'))])


def _comercios_(O, c, P, Q):
    r8 = '6011402'
    # dos plantas con dos comercios en la avenida; por detrás, galería de tender, aparatos y bajantes
    P('com', T(r8, 1), 6.6, color='#e9bd9e', mat='mp_raspado', edad=dict(base='lluvia', remiendos=1, rozas=1), n=2, pb=3.55, piso=2.95, peto=.45, caras='', carp='#d8d5cc', persiana='#dcd7ca', zocalo='aplacado', zocalo_h=.55, zocalo_col='#7e7a74', tinte_cub=(1.15, .74, .55, 1),
      extra=[((-.55, 57.9), 'g', 3.0, None, 2.5, dict(tipo='enrollable', color='#dddcd6')), ((-1.75, 62.2), 'g', 3.0, None, 2.5, dict(tipo='enrollable', color='#dddcd6')), ((-1.15, 60.1), 'p', .9, None, 2.1, dict(color='#4a4d50'))]
      + [((-.5 - .275 * (z - 57.5), z), 'v', 1.3, 4.55, 1.3, dict(baja=q)) for z, q in ((57.2, 1.0), (60.2, .45), (63.1, 1.0))]
      + [((x, 51.6 + (x + 20.1) * .2063), 'v', an, v0, al, dict(baja=q)) for x, an, v0, al, q in ((-18.3, 1.2, 4.5, 1.25, 1.0), (-15.0, .7, 4.95, .7, 0.0), (-8.6, 1.2, 4.5, 1.25, .4), (-5.6, .7, 4.95, .7, 0.0), (-2.8, 1.2, 4.5, 1.25, 1.0))]
      + [((-11.8, 53.3), 'b', 2.6, 3.62, 2.15, dict(baja=.3)), ((-16.6, 52.3), 'v', 1.0, 1.3, 1.0, dict(baja=1.0)), ((-6.9, 54.3), 'p', .9, None, 2.05, dict(color='#70757a'))])
    # almacén con azotea al final de Conca: puerta gris y portón de chapa oxidada
    P('alm', T(r8, 3), 3.35, color='#eddcb8', mat='mp_cal', edad=dict(base='salitre', corona=1.0, corona_k=.5, remiendos=2), peto=.32, caras='', zocalo=None, sucio=1.0, tinte_cub=(1.12, .72, .55, 1),
      extra=[((-41.5, 51.2), 'g', 2.7, None, 2.45, dict(tipo='hojas', color='#7c5540')), ((-41.8, 54.3), 'p', .95, None, 2.05, dict(color='#8a8f92')), ((-37.5, 48.9), 'v', .9, 1.7, .6, dict(baja=0.0)), ((-32.0, 49.5), 'v', 1.1, 1.2, 1.0, dict(baja=1.0)), ((-25.5, 50.4), 'v', 1.1, 1.2, 1.0, dict(baja=1.0))])
    P('alm2', T(r8, 2), 3.5, color='#d3b48f', mat='mp_cal', peto=.2, caras='', zocalo=None, lejos=True)

    # el restaurante cerrado: una planta con letras rojas, zócalo de pizarra y lucernarios; detrás, el cuerpo alto
    r9 = '6011403'
    z_ = lambda z: -2.4 - (z - 64.5) * .2658  # noqa: E731
    P('resto', T(r9, 5), 4.05, color='#eee4cf', mat='mp_cal', edad=dict(base='lluvia', tapados=1), peto=.38, caras='', carp='#3b3532', zocalo='piedra', zocalo_h=1.15, zocalo_col='#4b4f55', tinte_cub=(1.5, 1.45, 1.38, 1),
      extra=[((z_(67.0), 67.0), 'e', 3.0, .55, 2.0, dict(color='#3b3532', puerta=-1)), ((z_(71.0), 71.0), 'e', 3.0, .55, 2.0, dict(color='#3b3532', puerta=-1)), ((z_(74.6), 74.6), 'p', 1.6, None, 2.35, dict(color='#4a2f24')), ((z_(78.0), 78.0), 'e', 2.4, .55, 2.0, dict(color='#3b3532', puerta=-1))])
    bl = dict(color='#e0b28e', mat='mp_cal', n=2, pb=3.6, piso=3.1, peto=.4, caras='nseo', paso=3.4, lejos=True, cerradas=.8, tinte_cub=(1.12, .74, .56, 1))
    P('resto_b', T(r9, 2), 6.95, **bl)
    P('resto_c', T(r9, 1), 7.3, **{**bl, 'color': '#d9c184'})
    P('resto_d', T(r9, 7), 10.3, **{**bl, 'n': 3, 'color': '#f1e8d2', 'balcon': 'n'})
    P('resto_e', T(r9, 8), 10.6, **{**bl, 'n': 1, 'caras': '', 'color': '#c59c7c'})
    for n, a in ((3, 7.0), (4, 6.9), (6, 10.6)):
        P(f'resto_{n}', T(r9, n), a, **{**bl, 'n': 1, 'caras': '', 'peto': .15})

    # las casas de detrás, vistas desde el final de Conca: terracota con portón y galería
    ra = '6011404'
    P('terra', T(ra, 1), 6.3, color='#c98a6c', mat='mp_raspado', edad='sol', n=2, pb=3.1, piso=2.9, peto=.35, teja='alero', vuelo=.45, caras=TODAS, carp='#efece4', persiana='#e9e4d6', zocalo='piedra', zocalo_h=.95, cerradas=.8, tinte_cub=(1.12, .74, .56, 1),
      extra=[((-42.0, 60.5), 'g', 2.6, None, 2.3, dict(tipo='basculante', color='#8a5a42')), ((-42.5, 63.8), 'p', 1.0, None, 2.1, dict(color='#6b3a2a')), ((-43.0, 67.5), 'v', 1.3, 1.1, 1.15, {}), ((-42.1, 60.8), 'b', 1.5, 3.15, 2.1, {}), ((-42.5, 64.0), 'b', 1.5, 3.15, 2.1, dict(baja=.5)), ((-43.0, 67.6), 'v', 1.3, 4.1, 1.2, {}),
             ((-38.0, 59.0), 'v', 1.2, 4.1, 1.2, {}), ((-33.5, 59.7), 'v', 1.2, 4.1, 1.2, {})])
    P('terra_b', T(ra, 4), 4.3, color='#e2c29c', mat='mp_repinte', edad=dict(base='obra', remiendos=1), peto=.3, caras='', zocalo=None, extra=[((-41.6, 57.1), 'v', 1.0, 1.3, 1.0, dict(baja=1.0))], tinte_cub=(1.12, .74, .56, 1))
    for n, a in ((2, 8.5), (3, 8.8)):
        P(f'terra_{n}', T(ra, n), a, color='#eee0c4' if n == 2 else '#e2bd95', mat='mp_cal', n=1, lejos=True, caras='no', hv=(6.9, 1.0), teja='cuatro', pend=.26, vuelo=.3)

    # la esquina de Còrdova: crema, puerta marrón alta, balcón y barandas blancas, muro de piedra ocre y la buganvilla
    rb = '6011408'
    P('esq', T(rb, 3), 6.0, color='#efd4a0', mat='mp_cal', edad='cuidada', n=2, pb=3.1, piso=2.9, peto=.38, teja='alero', vuelo=.4, caras=('s', *TODAS), paso=3.3, carp='#e9e6de', persiana='#7a4a3c', zocalo='piedra', zocalo_h=1.0, cerradas=.8, tinte_cub=(1.12, .74, .56, 1),
      extra=[((-34.9, 80.4), 'v', 1.3, 4.1, 1.2, {}), ((-34.9, 80.4), 'g', 2.5, None, 2.3, dict(tipo='enrollable', color='#d8d2c2'))])
    P('esq_b', T(rb, 1), 5.9, color='#efd4a0', mat='mp_cal', edad='sol', n=2, pb=3.1, piso=2.9, peto=.38, teja='alero', vuelo=.4, caras=TODAS, carp='#e9e6de', persiana='#7a4a3c', zocalo='piedra', zocalo_h=1.0,
      extra=[((-11.75, 82.5), 'p', 1.2, None, 2.7, dict(color='#5b3a26')), ((-11.75, 82.5), 'b', 1.6, 3.15, 2.1, dict(baja=.4)), ((-13.6, 85.6), 'b', 1.5, 3.15, 2.1, {}), ((-13.6, 85.6), 'v', 1.2, 1.1, 1.2, {})])
    P('esq_c', T(rb, 2), 8.1, color='#dcb18e', mat='mp_cal', n=1, caras='', lejos=True, teja='cuatro', pend=.3, vuelo=.3)


# casas de enfrente de Conca, de la calle de Málaga hacia Còrdova
CON = dict(a=[(-72.55, 4.7), (-55.2, 6.9), (-56.35, 15.45), (-73.65, 13.3)], esc=[(-73.65, 13.3), (-56.95, 15.38), (-57.3, 18.75), (-74.0, 16.6)], b=[(-74.0, 16.6), (-56.8, 18.8), (-57.5, 24.6), (-74.6, 22.7)], h=[(-76.3, 50.9), (-61.5, 52.5), (-59.9, 52.8), (-61.1, 60.3), (-77.1, 58.4)])


def _conca_(O, c, P, Q):
    yc = O.cat[T('6012103', 1)]['suelo']
    # bloque bajo de la esquina: paños beis entre fajas azules (las granates son de la casa larga del norte de la avenida) y alero de teja
    fx = lambda z: -55.2 - (z - 6.9) * .1345  # noqa: E731
    Q('con_a', CON['a'], yc, 7.1, color='#ecd3b2', mat='mp_raspado', edad=dict(base='lluvia', corona=.6), n=2, pb=3.5, piso=3.0, peto=.4, teja='alero', vuelo=.5, caras=('o', *TODAS), carp='#efece4', persiana='#56788f', cerradas=.75, zocalo='aplacado', zocalo_h=1.0, zocalo_col='#8d7a6a', tinte_cub=(1.12, .74, .56, 1),
      extra=[((fx(9.0), 9.0), 'b', 1.6, 3.55, 2.15, {}), ((fx(12.9), 12.9), 'b', 1.6, 3.55, 2.15, dict(baja=.45)), ((fx(9.0), 9.0), 'v', 1.6, 1.05, 1.25, {}), ((fx(12.9), 12.9), 'g', 2.7, None, 2.4, dict(tipo='hojas', color='#46647a'))]
      + [((x, 6.9 + (x + 55.2) * .1268), t, an, v0, al, dict(baja=q)) for x, t, an, v0, al, q in ((-58.0, 'v', 1.3, 4.55, 1.25, 1), (-62.0, 'b', 1.6, 3.55, 2.15, .5), (-66.0, 'b', 1.6, 3.55, 2.15, 1), (-70.3, 'v', 1.3, 4.55, 1.25, 1), (-58.0, 'v', 1.3, 1.05, 1.25, 1), (-62.0, 'v', 1.3, 1.05, 1.25, 1), (-66.0, 'v', 1.3, 1.05, 1.25, .8), (-70.3, 'v', .8, 1.5, .7, 0))])
    Q('con_esc', CON['esc'], yc, 7.6, color='#f0e6d4', mat='mp_cal', edad='salitre', n=1, peto=.25, caras='', zocalo=None, extra=[((-57.1, 17.0), 'p', 1.05, None, 2.2, dict(color='#6b3a2f'))], tinte_cub=(1.12, .74, .56, 1))
    gx = lambda z: -56.8 - (z - 18.8) * .1207  # noqa: E731
    Q('con_b', CON['b'], yc, 6.7, color='#dd9f84', mat='mp_repinte', edad='repintada', n=2, pb=3.15, piso=2.95, peto=.4, caras='o', carp='#5d3b2a', persiana='#7b5a42', cerradas=.9, zocalo='ladrillo', zocalo_h=.9, tinte_cub=(1.12, .74, .56, 1),
      extra=[((gx(21.7), 21.7), 'b', 2.2, 3.2, 2.1, dict(baja=.6)), ((gx(20.4), 20.4), 'p', 1.0, None, 2.15, dict(color='#5d3b2a')), ((gx(23.0), 23.0), 'v', 1.2, 1.05, 1.2, {}), ((-61.0, 24.2), 'v', 1.2, 4.15, 1.2, {}), ((-66.5, 23.6), 'v', 1.2, 4.15, 1.2, {}), ((-61.0, 24.2), 'v', 1.2, 1.05, 1.2, {}), ((-66.5, 23.6), 'v', .8, 1.5, .7, dict(baja=0))])
    # casa baja con porche de arcos y su torreón
    rc = '6012104'
    hx = lambda z: -56.7 - (z - 32.6) * .1228  # noqa: E731
    P('con_c', T(rc, 1), 3.3, color='#f2ecdd', mat='mp_cal', edad=dict(base='salitre', remiendos=0), n=1, peto=.3, teja='alero', vuelo=.4, caras=TODAS, carp='#3f6a55', persiana='#4f7a62', zocalo='lavado', zocalo_h=.8, tinte_cub=(1.12, .74, .56, 1),
      extra=[((hx(34.2), 34.2), 'v', 1.3, 1.0, 1.25, {}), ((hx(36.8), 36.8), 'p', 1.0, None, 2.15, dict(color='#3f6a55')), ((-60.0, 32.15), 'v', 1.3, 1.0, 1.25, {}), ((-64.5, 31.5), 'p', .9, None, 2.1, dict(color='#3f6a55')), ((-68.0, 31.05), 'v', 1.1, 1.05, 1.15, {}), ((-65.0, 37.5), 'v', 1.1, 1.05, 1.15, {})])
    P('con_c2', T(rc, 3), 6.75, color='#f2ecdd', mat='mp_cal', edad='lluvia', n=2, pb=3.3, piso=2.9, teja='cuatro', pend=.27, vuelo=.45, caras='', carp='#3f6a55', persiana='#4f7a62', zocalo='lavado', zocalo_h=.8,
      extra=[((-57.7, 40.7), 'v', 1.4, 1.0, 1.25, {}), ((-57.7, 40.7), 'b', 1.5, 3.35, 2.1, dict(baja=.5)), ((-60.0, 42.85), 'v', 1.0, 4.35, 1.1, {}), ((-59.3, 38.05), 'v', .8, 4.9, .7, dict(baja=0))])
    for n, a in ((2, 7.3), (4, 5.9), (5, 6.5)):
        P(f'con_c_{n}', T(rc, n), a, color={2: '#d9b47c', 4: '#e8d9b8', 5: '#cda083'}[n], mat='mp_cal', n=2 if n == 2 else 1, lejos=True, caras='ns' if n == 2 else '', teja='dos' if n == 2 else None, peto=.25, pend=.24)
    # garaje viejo: blanco desconchado, dos hojas negras y chapa ondulada
    P('con_g', T('6012105', 1), 3.55, color='#b9ccd0', mat='mp_repinte', edad=dict(base='obra', pie=.9, corona=.8, corona_k=.5), peto=.12, caras='', zocalo=None, sucio=1.2, tinte_cub=(1.5, 1.45, 1.38, 1), cubierta=False,
      extra=[((-61.1, 49.3), 'g', 3.1, None, 2.7, dict(tipo='hojas', color='#33363a')), ((-60.9, 47.0), 'v', .8, 1.9, .6, dict(baja=0.0))])
    # casa chapada en piedra con esquinas de ladrillo
    rd = '6012106'
    P('con_h', T(rd, 2), 6.0, anillo=CON['h'], mat='mp_piedra', color=(1.45, 1.42, 1.32, 1), n=2, pb=3.1, piso=2.9, peto=.1, teja='alero', vuelo=.45, caras=TODAS, carp='#6b3a2a', persiana='#8a5a42', zocalo=None, cerradas=.8, tinte_cub=(1.12, .74, .56, 1),
      extra=[((-60.15, 54.4), 'v', 1.3, 1.05, 1.2, {}), ((-60.6, 57.3), 'p', 1.0, None, 2.15, dict(color='#6b3a2a')), ((-60.15, 54.4), 'b', 1.5, 3.15, 2.1, {}), ((-60.6, 57.3), 'v', 1.2, 4.1, 1.2, dict(baja=.4)), ((-61.0, 59.3), 'v', .8, 1.5, .7, dict(baja=0))])
    for n, a in ((3, 5.0), (5, 3.0)):
        P(f'con_h{n}', T(rd, n), a, color='#dcb98e', mat='mp_cal', n=1, lejos=True, caras='', peto=.25)
    re = '6012107'
    P('con_i', T(re, 1), 3.05, color='#e6c074', mat='mp_raspado', edad='sol', peto=.3, caras=('e', *TODAS), paso=3.2, teja='alero', vuelo=.35, persiana='#d9d3c4', zocalo='pintado', zocalo_h=.8, zocalo_col='#8f6a4c', cerradas=.9, tinte_cub=(1.12, .74, .56, 1))
    P('con_i2', T(re, 2), 5.8, color='#efe0bc', mat='mp_cal', n=2, lejos=True, caras='ne', paso=3.0, peto=.3)
    P('con_j', T('6012108', 1), 3.1, color='#cf9580', mat='mp_cal', edad='salitre', teja='dos', pend=.26, vuelo=.4, caras='e', paso=3.4, persiana='#6b3a36', zocalo='pintado', zocalo_h=.7, zocalo_col='#f0ece0', cerradas=.9)


GRIS = '#c6b79f'


def _este_(O, c, P, Q):
    # los dos bloques grises: cuatro plantas en zigzag, caja de escalera oscura entre medias
    rg = '6111906'
    bl = dict(color=GRIS, n=4, pb=3.05, piso=2.85, caras='nseo', paso=2.5, an=1.15, hv=(1.0, 1.2), prob=.94, cerradas=.72, persiana='#d5d0c5', carp='#a9adaf', peto=.15, lejos=True, sucio=.9)
    for n, a in ((7, 11.7), (8, 12.0), (5, 12.0), (6, 12.2)):
        R = O.anillo(T(rg, n), .12)
        ce, d, a_, h_, _ = J.E._obb(R)
        nn = (-d[1], d[0])
        k = lambda s, t: (float(ce[0] + d[0] * a_ * s + nn[0] * h_ * t), float(ce[1] + d[1] * a_ * s + nn[1] * h_ * t))  # noqa: E731,B023
        P(f'gris_{n}', T(rg, n), a, **{**bl, 'color': GRIS if n in (7, 8) else '#c2ab95'}, teja='cuatro', pend=.27, vuelo=.34, sofito='#a59d91', teja_ring=[k(-1, -1), k(1, -1), k(1, 1), k(-1, 1)])
    for n in (1, 2):
        P(f'gris_{n}', T(rg, n), 14.9, **{**bl, 'color': '#6f6a63', 'caras': 'nsoe', 'paso': 9.0, 'an': .9, 'hv': (1.6, .8), 'n': 5, 'cerradas': 0.0, 'persiana': None})
    for n in (16, 17, 14, 10, 3):
        P(f'gris_{n}', T(rg, n), 11.6, **{**bl, 'n': 1, 'caras': '', 'color': '#a79f93'})
    for n in (11, 15):
        P(f'gris_{n}', T(rg, n), 4.5, **{**bl, 'n': 1, 'caras': '', 'color': '#a79f93'})

    # centro de salud: cubierta plana única a la cota 30,0
    rs = '6111907'
    P('cap', T(rs, 1), 5.15, y=24.55, color='#e6e3db', peto=.30, caras='', carp='#54585b', persiana=None, zocalo=None, lejos=True, sucio=.5, tinte_cub=(1.9, 1.88, 1.82, 1))
    P('cap_b', T(rs, 2), 4.6, color='#d6d2c8', peto=.2, caras='', lejos=True)
    P('cap_c', T(rs, 3), 6.9, color='#d6d2c8', peto=.2, caras='', lejos=True)
    P('cap_d', T(rs, 4), 3.6, color='#d6d2c8', peto=.2, caras='', lejos=True)

    # nave del súper
    rn = '6111914'
    nv = dict(mat='mp_chapa', color='#44484b', peto=.35, caras='', zocalo=None, sucio=0, lejos=True, tinte_cub=(1.7, 1.7, 1.68, 1), n=1)
    P('nave_f', T(rn, 2), 5.6, **nv)
    P('nave', T(rn, 1), 5.6, **nv)
    P('nave_t', T(rn, 3), 9.4, **nv)
    for n, a in ((4, 5.5), (5, 5.3)):
        P(f'nave_{n}', T(rn, n), a, **nv)


def _lejos_(O, c):
    """Lo que queda a más de 40 m del límite: volumen del Catastro, ventanas planas y cubierta."""
    hechas = {q.id for q in O.cuerpos} | {T('6012103', n) for n in (1, 2, 3, 4)} | {T('6012106', 1)} | {T('6011401', n) for n in (1, 2, 3)}
    col = ('#f0e6d2', '#e6cba8', '#dcb98c', '#e6d09c', '#e2b699', '#c9a07a', '#f3eee0', '#cf9a82', '#ead9bc', '#b9cbc8')
    ciegas = {'5911601': 's', '5911603': 'n'}                                     # los dos testeros del pasaje
    for pid in RESERVA:
        p = O.cat[pid]
        if pid in hechas or p['m2'] < 9 or not p.get('alto'):
            continue
        ref = pid.split('CF')[0]
        r = b.azar('lejos', ref)
        a, n = p['alto'][1], max(1, p['plantas'])
        if a < 1.9 or a > 16:
            continue
        R = O.anillo(pid, .3)
        if len(R) < 3:
            continue
        ob = J.E._obb(R)
        teja = r.random() < .6 and p['m2'] > 30 and n <= 2 and b.area(R) / ob[4] > .8
        pend = .24
        alero = a - (pend * (ob[3] + .4) * .42 if teja else .35)
        cr, ca = r.choice(col), 'nseo'
        if ref in ciegas:
            cr, ca = '#e3d8c2', 'nseo'.replace(ciegas[ref], '')
        c[pid] = O.parte(pid, max(2.3, alero), anillo=R, n=n, pb=3.0, piso=2.85, color=cr, mat='mp_cal', lejos=True, teja=r.choice(('dos', 'cuatro')) if teja else None, pend=pend, caras=ca, paso=r.uniform(3.2, 4.4), an=1.2, hv=(1.0, 1.15), prob=.8, cerradas=.8,
                         persiana=r.choice(('#d9d3c4', '#8a6a4f', '#6b3a36', '#b9b4a6')), tinte_cub=r.choice(((1.1, .74, .58, 1), (1.6, 1.55, 1.45, 1), (1.05, .78, .62, 1))), zocalo=None, sucio=0, peto=.35,
                         **(dict(balcon=r.choice('nsoe')) if n > 1 and r.random() < .5 else {}))


# ------------------------------------------------------------------------------------------------ detalles
def _detalles(O):
    c = O.cuerpos_ja
    for f in (_d_oficina, _d_caseta, _d_comercios, _d_almacen, _d_restaurante, _d_terracota, _d_esquina, _d_conca, _d_bloques, _d_cap, _d_nave, _d_arcos, _d_pinar):
        t = O.B.tri_count
        f(O, c)
        O.cuenta[f.__name__] = O.B.tri_count - t
    for k, q in c.items():
        if q.lejos and q.n > 1 and q.zocalo is None and not k.startswith(('gris', 'cap', 'nave')):
            V.fachada(O, q, clave=k, cornisa=0 if q.teja else 3, cable=False, bajantes=0, aires=.04, toldos=.04, macetas=0, tendederos=0, contador=False, manchas=0, puertas=False)


def _en(O, cu, p):
    return J.pano(O, cu, p)


def _puerta_acristalada(B, fr, u, y, W, H, col, lados='id', chapa=False):
    """Cerco y dos hojas de aluminio abatidas contra la fachada. El cerco va por fuera del vano: el paso mide lo que dice el trazado."""
    c, h = K.pint(col), W / 2
    for a, e, v0, v1 in ((u - h - .05, u - h, y, y + H + .05), (u + h, u + h + .05, y, y + H + .05), (u - h, u + h, y + H, y + H + .05)):
        B.box_frame('mp_metal_pintado', fr, a, e, v0, v1, 0, .034, c, 'vc', 'frltb')
    for s in (-1, 1):
        if 'id'[s > 0] not in lados:
            continue
        a, e = sorted((u + s * (h + .03), u + s * (2 * h - .01)))
        f, L, A = fr.sub(a, y + .03, .03), e - a, H - .09
        for x0, x1, v0, v1 in ((0, .07, 0, A), (L - .07, L, 0, A), (.07, L - .07, 0, .20), (.07, L - .07, A - .08, A), (.07, L - .07, .98, 1.05)):
            B.box_frame('mp_metal_pintado', f, x0, x1, v0, v1, 0, .042, c, 'vc', 'frltb')
        for v0, v1 in ((.20, .98), (1.05, A - .08)):
            if chapa:
                B.box_frame('mp_metal_pintado', f, .07, L - .07, v0, v1, .006, .018, C.gris(c, .94), 'vc', 'f')
            else:
                K.vidrio(B, f, .07, L - .07, v0, v1, .02, .35, False, 9)
        x = .12 if s > 0 else L - .12
        B.tube('flat', [f.p(x, .85, .04), f.p(x, .85, .085), f.p(x, 1.35, .085), f.p(x, 1.35, .04)], .011, seg=5, color=K.ACERO)


def _ventana_abierta(B, fr, u, v, W, H, col, hojas='id'):
    """Hueco sin cristal: cerco por fuera del vano, vierteaguas de rasilla, el cajón de la persiana recogida y las hojas que quedan, abatidas contra la fachada y vacías."""
    c, h = K.pint(col), W / 2
    for a, e, v0, v1 in ((u - h - .05, u - h, v, v + H + .05), (u + h, u + h + .05, v, v + H + .05), (u - h, u + h, v + H, v + H + .05)):
        B.box_frame('mp_metal_pintado', fr, a, e, v0, v1, 0, .034, c, 'vc', 'frltb')
    B.box_frame('mp_rasilla', fr, u - h - .09, u + h + .09, v - .045, v + .006, 0, .07, (1.08, .98, .92, 1), 'vc', 'frltb')
    for s in (-1, 1):
        if 'id'[s > 0] not in hojas:
            continue
        a, e = sorted((u + s * (h + .06), u + s * (2 * h - .02)))
        f, L, A = fr.sub(a, v + .02, .036), e - a, H - .04
        for x0, x1, v0, v1 in ((0, .06, 0, A), (L - .06, L, 0, A), (.06, L - .06, 0, .06), (.06, L - .06, A - .06, A)):
            B.box_frame('mp_metal_pintado', f, x0, x1, v0, v1, 0, .038, c, 'vc', 'frltb')
        r = b.azar('cristal', round(u, 1), s)                                    # lo que aguantó en el junquillo: esquirlas opacas de canto verdoso, fuera del hueco
        for x0, y0, sx, sy in ((.06, .06, 1, 1), (L - .06, .06, -1, 1), (L - .06, A - .06, -1, -1), (.06, A - .06, 1, -1)):
            P_ = [(x0, y0), (x0 + sx * r.uniform(.06, .24), y0), (x0 + sx * r.uniform(.03, .08), y0 + sy * r.uniform(.06, .12)), (x0, y0 + sy * r.uniform(.08, .30))]
            P_ = P_ if sx * sy > 0 else P_[::-1]
            B.poly('flat', [f.p(x, y_, .018) for x, y_ in P_], (.30, .36, .35, .10), 'vc')


def _cajon(B, fr, u0, u1, v0, v1, g, col, texto=None, tcol='#f1efe8', al=None, fuente='gotica', w=0.0):
    """Franja de rótulo: caja de chapa con canto y el texto centrado."""
    B.box_frame('mp_metal_pintado', fr, u0, u1, v0, v1, w, w + g, K.pint(col), 'vc', 'frltb')
    for v in (v0, v1 - .025):
        B.box_frame('flat', fr, u0, u1, v, v + .025, w + g, w + g + .012, K.liso('#b9bcbc', .4), 'vc', 'ftb')
    if texto:
        al = al or (v1 - v0) * .52
        an = _ancho(texto, al, fuente)
        V.letras(B, texto, fr.sub((u0 + u1 - an) / 2, (v0 + v1) / 2 - al * .36, 0), al, color=tcol, fuente=fuente, w=w + g + .004, res=6)


def _ancho(t, al, fuente='gotica'):
    try:
        return K._trazos(t, fuente, 2, 0.0)[2] * al
    except ImportError:
        return al * .6 * len(t)


def _d_oficina(O, c):
    B, ctx, o, e = O.B, O.ctx, c['ofi_o'], c['ofi_e']
    y = o.y
    J.viste(O, o, 'ofi_o', contador=False, cornisa=3, cornisa_col='#cbb994', bajantes=[(-10.15, 43.8), (-9.65, 30.1), (.35, 44.9)], bajante_col='#b9ad97', aires=.25, macetas=0, toldos=0, tendederos=0, manchas=1.7)
    J.viste(O, e, 'ofi_e', cornisa=3, cornisa_col='#cbb994', bajantes=(), aires=0, macetas=0, toldos=0, tendederos=0, manchas=1.7)
    n, ne, es, oe = _en(O, o, (-5.0, 30.3)), _en(O, e, (-.5, 31.0)), _en(O, e, (1.6, 35.5)), _en(O, o, (-9.95, 41.0))
    for q, k in ((n, 0), (es, 1), (oe, 2)):
        _puerta_acristalada(B, q.fr, q.u, y, 2.0, 2.2, VERDE, lados=('i', 'id', 'id')[k], chapa=k == 2)
        C.umbral(B, ctx, q.fr, q.u - 1.0, q.u + 1.0, y, (1.35, 1.3, 1.2, 1))
    for p, an, _, a0, a1, cu, hojas in VENTANAS:
        q = _en(O, c[cu], p)
        _ventana_abierta(B, q.fr, q.u, y + a0, an, a1 - a0, VERDE, hojas)
    # franja azul con el letrero, a todo lo largo de la esquina que mira a la plaza y a la avenida
    v0, v1 = y + 2.72, y + 3.28
    _cajon(B, n.fr, .05, n.W - .25, v0, v1, .09, AZUL, 'ATENCIÓ CIUTADANA', al=.26)
    _cajon(B, ne.fr, 0, ne.W, v0, v1, .09, AZUL, 'OFICINA MUNICIPAL', al=.30)
    _cajon(B, es.fr, 0, es.W, v0, v1, .09, AZUL, 'OFICINA MUNICIPAL', al=.30)
    # marquesina de hormigón sobre la puerta del norte
    f = n.fr.sub(n.u, y + 2.46, 0)
    B.box_frame('mp_hormigon', f, -1.5, 1.5, 0, .16, 0, 1.25, (1.55, 1.48, 1.36, 1), 'vc', 'frltb')
    B.box_frame('flat', f, -1.5, 1.5, -.02, .0, 1.20, 1.25, K.liso('#77797b', .5), 'vc', 'fkb')
    # terraza: pérgola de hormigón sobre la esquina, baranda de hierro y cuatro trastos
    en, ya = e.ring, e.alero
    fr = Frame((en[3][0], ya, en[3][1]), *_ejes(en[3], en[2]))                    # u: hacia el este por el fondo; w: hacia el norte
    L, F_ = math.dist(en[3], en[2]), math.dist(en[2], en[1])
    fd = Frame((en[2][0], ya, en[2][1]), tuple(-q for q in fr.U), (0, 1, 0), fr.W)   # el mismo desde la otra punta: con fr (ejes a izquierdas) las cajas salen del revés
    h = (1.62, 1.54, 1.42, 1)
    for u in (.35, L / 2, L - .35):
        for w in (.95, F_ - .45):
            B.box_frame('mp_hormigon', fd, u - .11, u + .11, 0, 2.45, w - .11, w + .11, h, 'vc', 'frlk')
        B.box_frame('mp_hormigon', fd, u - .10, u + .10, 2.45, 2.72, .2, F_ + .05, h, 'vc', 'frltb')
    k = int((F_ - .2) / .55)
    for i in range(k + 1):
        w = .3 + (F_ - .5) * i / k
        B.box_frame('mp_hormigon', fd, -.25, L + .15, 2.72, 2.86, w - .04, w + .04, C.gris(h, .97), 'vc', 'frltbk')
    den = b.desplaza(en, -.10, True)
    C.baranda(B, [(den[0][0], e.cima, den[0][1]), (den[1][0], e.cima, den[1][1]), (den[2][0], e.cima, den[2][1])], .70, '#2a2b2d', .13, False)
    for u, w, a in ((1.2, 2.2, .4), (1.75, 2.5, 2.2), (4.4, 4.9, 1.1)):
        p = fr.p(u, 0, w)
        ctx.prop('mp_silla_terraza', p[0], p[2], a, y=ya)
    for u, w in ((.5, .5), (L - .6, .6), (L - .6, F_ - 1.0)):
        p = fr.p(u, 0, w)
        V.maceta(O, p[0], ya, p[2], ('ofi', u, w), .5)
    J.azotea(O, o, 'ofi', ropa=False, deposito=True, solar=False, caseta=(-7.6, 41.0, 2.6, 3.0, 2.3))
    for x, z, a in ((-7.4, 33.5, .15), (-5.6, 33.9, .15), (-3.0, 42.5, 1.7)):
        ctx.prop('ac_unit_01', x, z, a, y=o.alero)
    # lo que tiene una oficina en la pared: cámara, timbre, horario, buzón, tablón y contadores
    K.camara(B, n.fr.sub(n.u - 1.75, y + 2.45, .02))
    K.rotulo(B, 'orari', n.fr, n.u - 1.28, y + 1.62, .012, .28, .38, dorso=False)
    K.rotulo(B, 'interfon', n.fr, n.u - 1.28, y + 1.22, .012, dorso=False)
    u = _en(O, e, (1.95, 33.9)).u
    _tablon(B, es.fr.sub(_en(O, e, (1.25, 37.45)).u, y + 1.5, 0), 1.0, 1.1)
    K.rotulo(B, 'bustia', es.fr, u, y + 1.25, .02, .45, .33, dorso=False)
    J.contadores(B, oe.fr, _en(O, o, (-9.9, 38.6)).u - .5, y + .85, 2, 'ofi')
    V.aire(O, oe.fr, _en(O, o, (-9.8, 34.2)).u, y + 2.6, 'ofi_w')
    s = _en(O, o, (-4.5, 44.9))
    V.aire(O, s.fr, s.u, y + 2.5, 'ofi_s')
    V.aplique(O, n.fr, n.u + 1.35, y + 2.2, tipo='tortuga')
    V.aplique(O, oe.fr, oe.u + 1.45, y + 2.3, tipo='tortuga')


def _ejes(p, q):
    L = math.dist(p, q)
    U = ((q[0] - p[0]) / L, 0.0, (q[1] - p[1]) / L)
    return U, (0, 1, 0), (U[2], 0.0, -U[0])


def _tablon(B, f, W, H):
    """Tablón de anuncios con marco de aluminio y papeles."""
    B.box_frame('flat', f, -W / 2, W / 2, -H / 2, H / 2, 0, .03, K.liso('#6f7376', .5), 'vc', 'frltb')
    B.box_frame('flat', f, -W / 2 + .04, W / 2 - .04, -H / 2 + .04, H / 2 - .04, .03, .037, K.liso('#8a6f4e', .9), 'vc', 'f')
    for n, u, v, a, h, g in (('full_a', -.28, .22, .21, .30, .04), ('full_b', .02, .20, .21, .30, -.03), ('full_b', .30, .25, .21, .30, .06), ('full_a', -.22, -.20, .21, .30, -.05), ('full_a', .20, -.24, .30, .21, .02)):
        K.calca(B, n, f, u * W, v * H / 1.0, .0405, a, h, giro=g, trozo=0)


def _d_caseta(O, c):
    B, q = O.B, c['caseta']
    J.viste(O, q, 'caseta', cornisa=3, bajantes=(), aires=0, toldos=0, macetas=0, tendederos=0, contador=False, manchas=1.4, alero_cable=False)
    o = _en(O, q, (-14.65, 24.0))
    K.rotulo(B, 'risc', o.fr, o.u, q.y + 1.55, .008, .22, .20, dorso=False)
    for x in (-13.8, -15.5):
        u = _en(O, q, (x, 24.0)).u
        for v in (.35, 1.75):
            for i in range(5):
                B.box_frame('flat', o.fr, u - .3, u + .3, q.y + v + .045 * i, q.y + v + .045 * i + .018, -.155, -.13, K.liso('#4d5a5e', .5), 'vc', 'ftb')
    b.tapa(B, 'mp_hormigon', [b.desplaza(CASETA, .10, True)], q.cima + .11, (1.5, 1.42, 1.3, 1), 'vc')
    R = b.desplaza(CASETA if b.area(CASETA) > 0 else CASETA[::-1], .10, True)
    for a, e in zip(R, R[1:] + R[:1]):
        fr, W = b.marco(a, e)
        C.quad(B, 'mp_hormigon', fr, 0, q.cima - .02, W, q.cima + .11, 0, (1.45, 1.38, 1.26, 1))
    b.tapa(B, 'mp_hormigon', [R], q.cima - .02, (1.1, 1.05, .96, 1), 'vc', abajo=True)      # el vientre del vuelo: sin él se veía el cielo entre la losa y la pared


def _d_comercios(O, c):
    B, q = O.B, c['com']
    J.viste(O, q, 'com', cornisa=2, imposta=None, bajantes=[(-22.6, 51.05), (-.25, 55.75), (-2.3, 64.2)], aires=.45, macetas=.1, toldos=0, tendederos=.3, manchas=1.3)
    e = _en(O, q, (-1.15, 60.1))
    fr, y = e.fr, q.y
    for z, col, t in ((57.9, '#2f6b4a', 'FERRETERIA'), (62.2, '#26282a', 'CÒPIES I CLAUS')):
        u = _en(O, q, (-.5 - .275 * (z - 57.5), z)).u
        _cajon(B, fr, u - 1.75, u + 1.75, y + 2.75, y + 3.35, .10, col, t, al=.27)
        for i in range(5):                                                       # cierre de tubo blanco por delante de la persiana
            B.box_frame('flat', fr, u - 1.5, u + 1.5, y + .35 + i * .45, y + .375 + i * .45, -.03, -.005, K.liso('#e9e8e2', .4), 'vc', 'ftb')
        for i in range(13):
            B.box_frame('flat', fr, u - 1.5 + .25 * i - .011, u - 1.5 + .25 * i + .011, y + .1, y + 2.5, -.045, -.022, K.liso('#e9e8e2', .4), 'vc', 'frl')
    # galería corrida del primero con baranda blanca
    yb = y + 3.55
    B.box_frame('mp_hormigon', fr, .25, e.W - .25, yb - .16, yb, 0, 1.05, (1.6, 1.55, 1.46, 1), 'lm', 'ftblr')
    C.baranda(B, [fr.p(.3, yb, 0), fr.p(.3, yb, 1.0), fr.p(e.W - .3, yb, 1.0), fr.p(e.W - .3, yb, 0)], 1.0, '#f1efe8', .14, False)
    V.balcon(O, fr, .4, e.W - .4, yb, 1.05, clave='com', cara=1.0, divide=False, toldos=0, vida=.8)
    n = _en(O, q, (-11.8, 53.3))                                                 # galería de tender de atrás
    B.box_frame('mp_hormigon', n.fr, n.u - 3.0, n.u + 3.0, yb - .14, yb, 0, 1.1, (1.5, 1.45, 1.36, 1), 'lm', 'ftblr')
    C.baranda(B, [n.fr.p(n.u - 2.95, yb, 0), n.fr.p(n.u - 2.95, yb, 1.05), n.fr.p(n.u + 2.95, yb, 1.05), n.fr.p(n.u + 2.95, yb, 0)], 1.0, '#e4e1d8', .15, False)
    V.tendedero(B, n.fr.sub(0, 0, .25), n.u - 2.6, n.u + .2, yb + 1.75, .5, 2, 'com', .8)
    for dx in (-2.9, 2.9):
        B.box_frame(q.mat, n.fr, n.u + dx - .1, n.u + dx + .1, yb, q.alero - .35, .9, 1.1, q.tinte, 'vc', 'frlk')
    B.box_frame('mp_hormigon', n.fr, n.u - 3.05, n.u + 3.05, q.alero - .35, q.alero - .23, 0, 1.15, (1.5, 1.45, 1.36, 1), 'vc', 'ftblr')
    J.azotea(O, q, 'com', caseta=(-13.5, 57.5, 3.0, 3.2, 2.4), solar=True)
    for x, z in ((-5.0, 59.5), (-19.5, 55.0)):
        V.antena(B, x, q.alero, z, 2.6, ('com', x))


def _d_almacen(O, c):
    B, q = O.B, c['alm']
    J.viste(O, q, 'alm', cornisa=3, bajantes=[(-41.95, 55.2), (-41.1, 48.8)], reja='#57524a', aires=.2, macetas=0, toldos=0, manchas=1.9)
    o = _en(O, q, (-41.5, 51.2))
    for dv, an in ((1.2, 2.5), (.5, 2.2)):
        K.calca(B, 'regalim', o.fr, o.u + (.5 if an > 2.3 else -.7), q.y + dv + .3, -.12, .7, 1.4, .9, tinte=(1, .6, .4), trozo=0)
    J.contadores_tapia(B, o.fr, _en(O, q, (-41.35, 49.4)).u - .6, o.suelo(.8) + .2, 2, 'alm')
    J.azotea(O, q, 'alm', deposito=True, ropa=True, antena=True)
    O.ctx.prop('ac_unit_01', -36.0, 52.0, .3, y=q.alero)


def _d_restaurante(O, c):
    B, q = O.B, c['resto']
    J.viste(O, q, 'resto', cornisa=3, cornisa_col='#8a8075', bajantes=[(-2.5, 64.9)], aires=0, macetas=0, toldos=0, tendederos=0, contador=False, manchas=1.5)
    o = _en(O, q, (-4.5, 72.4))
    al, t = .62, 'EL TEULAT'
    an = _ancho(t, al)
    K.letras(B, t, o.fr.sub(o.W * .5 - an / 2, q.y + 3.0, 0), al, .05, '#a5342c', w=.03, res=5)
    V.letras(B, 'RESTAURANT', o.fr.sub(o.W * .5 - an / 2, q.y + 3.72, .01), .20, color='#6d5f52', res=6)
    # cubierta en diente de sierra: vidrio sucio al norte y teja al sur
    d = (o.fr.U[0], o.fr.U[2])
    for i in range(5):
        s = 1.6 + i * 2.9
        p = o.fr.p(s, 0, -4.6)
        f = Frame((p[0], q.alero, p[2]), (-o.fr.W[0], 0, -o.fr.W[2]), (0, 1, 0), (o.fr.U[0], 0, o.fr.U[2]))
        W, H, F_ = 3.6, 1.15, 2.3
        B.quad_uv(q.mat, [f.p(-W, 0, 0), f.p(W, 0, 0), f.p(W, .3, 0), f.p(-W, .3, 0)], [(0, 0), (2 * W, 0), (2 * W, .3), (0, .3)], q.tinte, 'vc')
        for j in range(6):
            a, e = -W + 2 * W * j / 6, -W + 2 * W * (j + 1) / 6
            B.quad_uv('glass', [f.p(a + .03, .3, 0), f.p(e - .03, .3, 0), f.p(e - .03, H, 0), f.p(a + .03, H, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .5), 'nb')
            B.box_frame('flat', f, a - .03, a + .03, .3, H, -.02, .03, K.liso('#55585a', .5), 'vc', 'frl')
        P_ = [f.p(W, H, .05), f.p(-W, H, .05), f.p(-W, 0, -F_), f.p(W, 0, -F_)]
        nrm = (P_[1][2] - P_[0][2]) * (P_[2][0] - P_[1][0]) - (P_[1][0] - P_[0][0]) * (P_[2][2] - P_[1][2])
        B.quad_uv('mp_ondulada', P_ if nrm > 0 else P_[::-1], [(0, 0), (2 * W, 0), (2 * W, 2.5), (0, 2.5)], J.tinta('mp_ondulada', '#a39e94'), 'lm')
        for s_ in (W, -W):
            T_ = [f.p(s_, 0, 0), f.p(s_, 0, -F_), f.p(s_, H, 0)]
            B.poly(q.mat, T_ if s_ > 0 else T_[::-1], q.tinte, 'vc')
    del d
    K.extractor(B, -8.5, q.alero, 78.0, clave='resto')


def _d_terracota(O, c):
    B, q, t = O.B, c['terra'], c['terra_b']
    J.viste(O, q, 'terra', recerco='#f0ece0', recerco_g=.12, imposta='#f0ece0', bajantes=[(-41.95, 59.0)], reja='#efece4', aires=0, toldos=0)
    J.viste(O, t, 'terra_b', bajantes=(), aires=0)
    o = _en(O, q, (-42.3, 62.4))
    y = q.y + 3.1
    a, e = _en(O, q, (-42.0, 59.6)).u, _en(O, q, (-42.6, 65.2)).u
    a, e = min(a, e), max(a, e)
    B.box_frame('mp_hormigon', o.fr, a, e, y - .15, y, 0, .95, (1.6, 1.5, 1.35, 1), 'lm', 'ftblr')
    J.balaustrada(B, [o.fr.p(a + .05, y, 0), o.fr.p(a + .05, y, .88), o.fr.p(e - .05, y, .88), o.fr.p(e - .05, y, 0)], .92, paso=.24, machon=2.6, seg=4, basta=True, choca=False)
    J.chimenea(B, -36.0, 62.0, q.alero + .2, 1.3, 'capucha', col='#c99a80')


def _d_esquina(O, c):
    B, a, e = O.B, c['esq'], c['esq_b']
    J.viste(O, a, 'esq', bajantes=(), imposta='#d9c9a0', aires=0)
    J.viste(O, e, 'esq_b', bajantes=(), imposta='#d9c9a0', aires=0)
    for pt in ((-11.75, 82.5), (-13.6, 85.6)):
        o = _en(O, e, pt)
        y = e.y + 3.1
        B.box_frame('mp_hormigon', o.fr, .15, o.W - .1, y - .15, y, 0, .9, (1.6, 1.5, 1.35, 1), 'lm', 'ftblr')
        C.baranda(B, [o.fr.p(.2, y, 0), o.fr.p(.2, y, .85), o.fr.p(o.W - .15, y, .85), o.fr.p(o.W - .15, y, 0)], 1.0, '#f4f2ea', .14, False)
    # la buganvilla del chaflán: trepa por el muro de piedra y rebosa a la calle
    y = O.suelo(-9.5, 86.5)
    for x, z, yaw, k, h in ((-10.6, 85.2, .75, 1.5, 0), (-9.0, 84.0, 1.2, 1.35, .2), (-12.3, 86.9, .35, 1.4, 0), (-10.9, 84.6, .8, 1.3, 1.7), (-9.4, 82.9, 1.35, 1.2, 1.3), (-12.6, 86.2, .3, 1.2, 1.6), (-8.4, 82.0, 1.4, 1.2, 0), (-14.3, 87.6, .1, 1.3, .2)):
        O.ctx.prop('bougainvillea_wall_02', x, z, yaw, y=y + h, escala=k)


def _d_conca(O, c):
    B, a, s, q = O.B, c['con_a'], c['con_esc'], c['con_b']
    # esquina: fajas azules entre ventanas, balcones con baranda blanca
    J.viste(O, a, 'con_a', bajantes=[(-56.3, 15.1)], reja='#efece4', aires=.2, toldos=.2, imposta=None, recerco=None)
    gr, yb = K.enf('#4d6c83'), a.y + 3.5
    for pt, us in (((-55.6, 11.0), None), ((-63.0, 5.9), None)):
        o = _en(O, a, pt)
        for h in o.H:
            if h.v0 > yb - .1 and h.tipo in 'vb':
                for x in (h.u0 - .30, h.u1 + .10):
                    B.box_frame('mp_enfoscado', o.fr, x, x + .20, yb, a.cima - .50, 0, .05, gr, 'vc', 'frl')
        for u0, u1 in V.tramos_en(o, yb - .2):
            B.box_frame('mp_enfoscado', o.fr, u0, u1, yb - .26, yb - .006, 0, .05, gr, 'vc', 'ftb')
        bs = [h for h in o.H if h.tipo == 'b']
        for h in bs:
            u0, u1 = h.u0 - .45, h.u1 + .45
            B.box_frame('mp_hormigon', o.fr, u0, u1, yb - .14, yb, 0, .85, (1.6, 1.5, 1.35, 1), 'vc', 'ftblr')
            C.baranda(B, [o.fr.p(u0 + .04, yb, 0), o.fr.p(u0 + .04, yb, .8), o.fr.p(u1 - .04, yb, .8), o.fr.p(u1 - .04, yb, 0)], 1.0, '#f1efe8', .12, False)
            V.balcon(O, o.fr, u0, u1, yb, .85, clave=('con_a', pt, round(h.u0)), cara=.83, divide=False, toldos=0, vida=.5)
        del us
    J.azotea(O, a, 'con_a', caseta=(-66.0, 10.0, 3.2, 3.0, 2.3))
    # caja de escalera: celosía de mortero de arriba abajo
    J.viste(O, s, 'con_esc', bajantes=(), aires=0, toldos=0, contador=False, cornisa=3)
    o = _en(O, s, (-57.1, 17.0))
    f = o.fr.sub(o.W / 2 - .75, s.y + 2.75, .012)
    K.celosia(B, f, 1.5, 4.0, 'ojo', '#dcd6c8', .25)
    for u0, u1, v0, v1 in ((-.08, 0, -.08, 4.08), (1.5, 1.58, -.08, 4.08), (0, 1.5, -.08, 0), (0, 1.5, 4.0, 4.08)):
        B.box_frame('mp_hormigon', f, u0, u1, v0, v1, -.01, .06, (1.55, 1.5, 1.42, 1), 'vc', 'frltb')
    J.contadores(B, o.fr, .25, s.y + .9, 1, 'con_esc')
    # la del peto de ladrillo: galería retranqueada arriba
    J.viste(O, q, 'con_b', bajantes=[(-57.45, 24.3)], reja='#3a2f2b', aires=.3, toldos=0, imposta='#e2d6bd', recerco='#b9774f', recerco_g=.10)
    o = _en(O, q, (-57.1, 21.5))
    y = q.y + 3.15
    u = _en(O, q, (-57.15, 21.7)).u
    B.box_frame('mp_hormigon', o.fr, .25, o.W - .25, y - .15, y, 0, 1.0, (1.6, 1.5, 1.35, 1), 'vc', 'ftblr')
    for a_, e_, w0, w1 in ((.3, o.W - .3, .88, .98), (.3, .40, 0, .88), (o.W - .40, o.W - .3, 0, .88)):
        B.box_frame('mp_ladrillo', o.fr, a_, e_, y, y + .92, w0, w1, (1.25, 1.02, .92, 1), 'vc', 'frlk')
        B.box_frame('mp_hormigon', o.fr, a_ - .03, e_ + .03, y + .92, y + .98, w0 - .03, w1 + .03, (1.55, 1.5, 1.42, 1), 'vc', 'frlktb')
    V.toldo(B, o.fr, u - 1.5, u + 1.5, y + 2.45, 'con_b', ('#a98a55', '#a98a55'), .12)
    V.antena(B, -64.0, q.alero, 21.0, 2.8, 'con_b')
    # casa baja con porche
    q, t = c['con_c'], c['con_c2']
    J.viste(O, q, 'con_c', bajantes=[(-56.9, 32.9)], reja='#f1efe8', aires=0, toldos=0, recerco='#c9a26a', recerco_g=.10)
    J.viste(O, t, 'con_c2', bajantes=[(-58.05, 42.8)], reja='#f1efe8', aires=0, toldos=0, recerco='#c9a26a', recerco_g=.10)
    o = _en(O, q, (-57.1, 35.5))
    yp = o.suelo(o.W / 2, .9) + .16
    J.porche(O, o.fr, .1, o.W - .05, 1.55, yp, 2.55, arcos=2, tinte=J.pared('mp_enfoscado', q.color), clave='con_c', rosca='#b0683f', detalle=True, teja=False)
    J.tejadillo(B, o.fr, -.04, o.W + .09, yp + 2.55 + 1.80 * .28 + .13, 1.80, .28, clave='con_c')      # 3 cm por encima del techo: a ras parpadeaban
    J.chimenea(B, -66.0, 34.2, q.alero + .1, 1.5, 'capucha')
    o = _en(O, t, (-57.7, 40.7))
    yb = t.y + 3.3
    B.box_frame('mp_hormigon', o.fr, o.u - 1.3, o.u + 1.3, yb - .14, yb, 0, .85, (1.6, 1.5, 1.35, 1), 'vc', 'ftblr')
    C.baranda(B, [o.fr.p(o.u - 1.26, yb, 0), o.fr.p(o.u - 1.26, yb, .8), o.fr.p(o.u + 1.26, yb, .8), o.fr.p(o.u + 1.26, yb, 0)], 1.0, '#3f6a55', .12, False)
    V.antena(B, -60.0, t.alero + .8, 40.4, 2.4, 'con_c2')
    # garaje viejo: chapa a dos aguas que vuela sobre el frente
    q = c['con_g']
    J.viste(O, q, 'con_g', cornisa=0, bajantes=(), aires=0, toldos=0, macetas=0, manchas=2.0, contador=False, alero_cable=False)
    o = _en(O, q, (-61.1, 49.2))
    r = b.azar('con_g')
    m, W = o.W / 2, o.W
    for lado in (-1, 1):
        n = 19
        for i in range(n):
            w0, w1 = .30 - 21.0 * i / n, .30 - 21.0 * (i + 1) / n - .05
            u0, u1, d = m, m + lado * (m + .22), .006 * (i % 2)
            P_ = [o.fr.p(u0, q.cima + 1.0 + d, w0), o.fr.p(u1, q.cima - .08 + d, w0), o.fr.p(u1, q.cima - .08 + d, w1), o.fr.p(u0, q.cima + 1.0 + d, w1)]
            B.quad_uv('mp_ondulada', P_ if lado > 0 else P_[::-1], [(0, 0), (0, 3.6), (1.1, 3.6), (1.1, 0)][::1 if lado > 0 else -1], J.tinta('mp_ondulada', r.choice(('#8f7a66', '#9c8f82', '#8a5f45', '#a39e94')), r.uniform(.9, 1.05)), 'lm')
    B.poly(q.mat, [o.fr.p(0, q.cima, 0), o.fr.p(W, q.cima, 0), o.fr.p(m, q.cima + .97, 0)], q.tinte, 'lm')
    for lado in (-1, 1):                                                         # tapajuntas del testero
        P_ = [o.fr.p(m, q.cima + 1.03, .32), o.fr.p(m + lado * (m + .24), q.cima - .07, .32), o.fr.p(m + lado * (m + .24), q.cima - .21, .32), o.fr.p(m, q.cima + .86, .32)]
        B.quad_uv('flat', P_ if lado < 0 else P_[::-1], [(0, 0), (1, 0), (1, .1), (0, .1)], K.liso('#6f5a49', .8), 'vc')
    K.calca(B, 'escrostonat', o.fr, o.u + 2.2, q.y + 1.5, .004, 1.1, 1.0, 1.0)
    K.calca(B, 'escrostonat', o.fr, o.u - 2.3, q.y + .7, .004, .9, .8, 1.0, giro=1.3)
    K.calca(B, 'pintada_a', o.fr, o.u - .2, q.y + 1.35, -.11, 1.7, .8, .8)
    # casa chapada: cadenas y fajas de ladrillo
    q = c['con_h']
    J.viste(O, q, 'con_h', bajantes=[(-61.05, 60.0)], reja='#3a2f2b', aires=0, toldos=0, manchas=0, recerco=None)
    o = _en(O, q, (-60.5, 56.5))
    br = (1.35, 1.02, .90, 1)
    for i in range(int(q.alto / .30)):
        an = .42 if i % 2 else .28
        for a_, e_ in ((0, an), (o.W - an, o.W)):
            B.box_frame('mp_ladrillo', o.fr, a_, e_, q.y + .30 * i, q.y + .30 * (i + 1), 0, .03, br, 'vc', 'frltb')
    for h in o.H:
        if h.tipo in 'vbp':
            V.recerco(B, o.fr, h, br, .14, .03, 'mp_ladrillo')
    yb = q.y + 3.1
    for u0, u1 in V.tramos_en(o, yb - .15):
        B.box_frame('mp_ladrillo', o.fr, u0, u1, yb - .24, yb, 0, .035, br, 'vc', 'ftb')
    for h in o.H:
        if h.tipo == 'b':
            B.box_frame('mp_hormigon', o.fr, h.u0 - .35, h.u1 + .35, yb - .12, yb, 0, .8, (1.6, 1.5, 1.35, 1), 'vc', 'ftblr')
            C.baranda(B, [o.fr.p(h.u0 - .3, yb, 0), o.fr.p(h.u0 - .3, yb, .75), o.fr.p(h.u1 + .3, yb, .75), o.fr.p(h.u1 + .3, yb, 0)], 1.0, '#33302c', .12, False)
    for k in ('con_i', 'con_j'):
        J.viste(O, c[k], k, bajantes=(), aires=0, toldos=0)


def _d_bloques(O, c):
    """Bloques grises: fajas de forjado, banda oscura entre ventanas, churretes, tendederos y casetón de teja."""
    B = O.B
    for k in ('gris_7', 'gris_8', 'gris_5', 'gris_6'):
        q = c[k]
        V.fachada(O, q, clave=k, cornisa=0, cable=False, bajantes=.5, bajante_col='#a39b8e', aires=.10, toldos=.05, macetas=.04, tendederos=.10, contador=False, manchas=.9, puertas=False)
        for o in V.panos(O, q):
            if o.W < 1.6 or not o.tr:
                continue
            for pl in range(1, 4):
                yb = q.y + q.pb + (pl - 1) * q.piso
                for u0, u1 in V.tramos_en(o, yb - .1):
                    B.box_frame('mp_hormigon', o.fr, u0, u1, yb - .22, yb, 0, .035, (1.15, 1.1, 1.02, 1), 'vc', 'ftb')
            hs = sorted((h for h in o.H if h.tipo == 'v'), key=lambda h: (round(h.v0, 1), h.u0))
            for h, g in zip(hs, hs[1:]):                                          # de dos en dos, con el paño oscuro entre medias
                if abs(h.v0 - g.v0) < .1 and .4 < g.u0 - h.u1 < 2.2 and int(h.u0 / 2.5) % 2 == 0:
                    C.quad(B, 'mp_enfoscado', o.fr, h.u1 + .02, h.v0, g.u0 - .02, h.v1, .006, K.enf('#77716a'))
    for k in ('gris_1', 'gris_2'):
        q = c[k]
        b_ = J.E._obb(q.ring)
        V.antena(B, float(b_[0][0]), q.alero, float(b_[0][1]), 3.4, k)
        V.antena(B, float(b_[0][0]) + 1.2, q.alero, float(b_[0][1]) - .8, 2.6, (k, 2))


def _d_cap(O, c):
    """Centro de salud: aplacado de paneles marfil, ventanas corridas, losa volada, entrada acristalada y placas solares."""
    B, ctx, q = O.B, O.ctx, c['cap']
    top = q.cima
    marfil, junta, perfil = J.tinta('mp_enfoscado', '#e6e3db'), K.liso('#8b8a84', .6), K.liso('#4c5053', .4)
    for o in V.panos(O, q):
        m = o.fr.p(o.W / 2, 0, 0)
        if o.W < 4 or not o.tr or m[0] > 96 and m[2] > -5:
            continue
        g = o.suelo(o.W / 2)
        puerta_ = abs(o.fr.W[0] + .97) < .12 and m[2] < 2                         # la cara norte del oeste: la entrada
        n = max(2, int(o.W / 1.8 + .5))
        p = o.W / n
        for i in range(n):
            u0, u1 = i * p, (i + 1) * p
            en = puerta_ and i in (1, 2)
            s = o.suelo((u0 + u1) / 2)
            if en:
                B.quad_uv('glass', [o.fr.p(u0 + .03, s, .03), o.fr.p(u1 - .03, s, .03), o.fr.p(u1 - .03, s + 2.9, .03), o.fr.p(u0 + .03, s + 2.9, .03)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .34), 'nb')
                for a, e, v0, v1 in ((u0, u0 + .06, s, s + 2.9), (u1 - .06, u1, s, s + 2.9), (u0, u1, s + 2.1, s + 2.16), (u0, u1, s + 2.86, s + 2.94), ((u0 + u1) / 2 - .03, (u0 + u1) / 2 + .03, s, s + 2.1)):
                    B.box_frame('flat', o.fr, a, e, v0, v1, 0, .07, perfil, 'vc', 'frltb')
                continue
            v0, v1 = max(g, s) + 1.25, max(g, s) + 2.55
            B.quad_uv('glass', [o.fr.p(u0 + .02, v0, .015), o.fr.p(u1 - .02, v0, .015), o.fr.p(u1 - .02, v1, .015), o.fr.p(u0 + .02, v1, .015)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, b.azar('cap', o.i, i).choice((.2, .3, .45))), 'nb')
            if b.azar('cap_v', o.i, i).random() < .55:                            # lamas blancas a media altura por dentro
                C.quad(B, 'mp_persiana', o.fr, u0 + .05, v1 - (v1 - v0) * b.azar('cap_h', o.i, i).choice((.4, .7, 1.0)), u1 - .05, v1 - .03, .004, J.tinta('mp_persiana', '#e3e1d9'))
            B.box_frame('flat', o.fr, u0 - .025, u0 + .025, v0, v1, .0, .06, perfil, 'vc', 'frl')
            for a, e in ((s - .3, v0), (v1, top - .34)):                          # paneles, con su junta a la sombra
                B.box_frame('mp_enfoscado', o.fr, u0 + .012, u1 - .012, a + .012, e - .012, 0, .045, C.gris(marfil, b.azar('cap_p', o.i, i, round(a)).uniform(.93, 1.02)), 'lm', 'frltb')
        for v in (1.25, 2.55):
            B.box_frame('flat', o.fr, 0, o.W, g + v - .03, g + v + .03, .0, .07, perfil, 'vc', 'ftb')
        B.box_frame('mp_hormigon', o.fr, -.7 if o.k0 else 0, o.W + (.7 if o.k1 else 0), top - .34, top + .04, 0, .75, (1.9, 1.86, 1.76, 1), 'lm', 'frltb')
        if m[0] < 66 and m[2] < 2:
            V.letras(B, 'CENTRE DE SALUT', o.fr.sub(o.W * .32, top - 1.05, .05), .42, color='#2c6f93', res=6)
    del junta
    # rejilla de placas en la cubierta (65)
    hecho = 0
    for i in range(13):
        for j in range(5):
            x, z = 66.5 + i * 2.55, -11.5 + j * 2.3 + i * .15
            f = Frame((x, q.alero + .12, z), (1, 0, .06), (0, .94, -.34), (0, .34, .94))
            B.box_frame('flat', f, 0, 2.0, 0, 1.05, 0, .04, K.liso('#1d2b45', .2), 'vc', 'ft')
            hecho += 1
    for x, z, a in ((64.5, 9.0, .2), (67.0, 12.5, .2), (72.0, 15.5, .2)):
        ctx.prop('ac_unit_01', x, z, a, y=q.alero)


MOSAICO = ('#7a5a42', '#8d6c50', '#a08a72', '#8f9290', '#6d6f70', '#c9bea8', '#d9d2c2', '#efece4', '#b0a088')


def _d_nave(O, c):
    """Nave del súper, cierre del sur: hormigón blanco, mosaico de piezas rectangulares y chapa oscura encima."""
    B = O.B
    f, n = c['nave_f'], c['nave']
    blanco = J.tinta('mp_hormigon', '#dcdad2')
    caras_ = [(f, (20.0, 101.0)), (f, (28.5, 82.2)), (n, (11.5, 140.0)), (n, (45.0, 89.0)), (n, (58.0, 119.0))]
    for cu, pt in caras_:
        o = _en(O, cu, pt)
        fr, W = o.fr, o.W
        r = b.azar('mosaico', round(pt[0]))
        y0 = min(o.suelo(0), o.suelo(W))
        v1, v2 = cu.y + 2.2, cu.y + 4.15
        m = max(1, int(W / 2.4))
        for i in range(m):                                                       # paneles de hormigón blanco
            B.box_frame('mp_hormigon', fr, W * i / m + .012, W * (i + 1) / m - .012, y0 - .4, v1 - .01, 0, .07, C.gris(blanco, r.uniform(.92, 1.02)), 'lm', 'frlt')
        filas, det = 6, pt[1] < 125
        for j in range(filas):                                                   # mosaico a rompejunta, cada pieza con su tono
            a0, a1 = v1 + (v2 - v1) * j / filas, v1 + (v2 - v1) * (j + 1) / filas
            u = 0.0
            while u < W - .05:
                L = min(W - u, r.choice((.6, .9, 1.2, 1.2, 1.8)) * (1 if det else 2.0))
                if W - u - L < .3:
                    L = W - u
                B.quad_uv('mp_azulejo', [fr.p(u + .008, a0 + .006, .05), fr.p(u + L - .008, a0 + .006, .05), fr.p(u + L - .008, a1 - .006, .05), fr.p(u + .008, a1 - .006, .05)], [(u, a0), (u + L, a0), (u + L, a1), (u, a1)], J.tinta('mp_azulejo', r.choice(MOSAICO), r.uniform(.9, 1.06)), 'vc')
                u += L
        C.quad(B, 'mp_enfoscado', fr, 0, v1 - .02, W, v2, .042, K.enf('#5a5854'), 'lm')
        B.box_frame('flat', fr, 0, W, v2, v2 + .07, 0, .09, K.liso('#2e3133', .5), 'vc', 'ftb')
        x = .3
        while x < W - .2:                                                        # nervios de la chapa
            B.box_frame('mp_chapa', fr, x, x + .07, v2 + .07, cu.cima - .04, 0, .035, K.pint('#3c3f42'), 'vc', 'frl')
            x += .6 if det else 1.2
        B.box_frame('flat', fr, 0, W, cu.cima - .06, cu.cima + .05, 0, .08, K.liso('#2e3133', .5), 'vc', 'ftb')
    o = _en(O, f, (28.5, 82.2))                                                  # la cara que mira a la plaza: letrero, panel mostaza y puerta de servicio
    W = o.W
    o = _en(O, f, (23.0, 90.0))
    a = o.W - 9.5 if o.fr.p(o.W, 0, 0)[2] < o.fr.p(0, 0, 0)[2] else 1.0
    y = f.y
    B.box_frame('mp_chapa', o.fr, a, a + 8.5, y + 2.25, y + 5.85, .06, .20, K.pint('#35383a'), 'vc', 'frltb')
    _logo(B, o.fr.sub(a + 1.45, y + 4.05, .21), 1.05)
    V.letras(B, 'GARBÍ', o.fr.sub(a + 2.85, y + 3.62, .21), 1.05, color='#e8792a', res=8)
    V.letras(B, 'supermercat', o.fr.sub(a + 2.9, y + 2.95, .21), .42, color='#efece4', res=6)
    u = a + (11.5 if a < 5 else -5.0)
    B.box_frame('mp_metal_pintado', o.fr, u, u + 2.2, y - .1, y + 2.9, .07, .14, K.pint('#c79a2e'), 'vc', 'frlt')
    B.box_frame('mp_metal_pintado', o.fr, u + 3.2, u + 4.2, y, y + 2.1, .07, .11, K.pint('#6d7276'), 'vc', 'frlt')
    # volumen alto de la esquina del fondo, con el logotipo
    R = [(15.3, 149.5), (23.0, 152.8), (20.0, 160.0), (8.0, 157.9), (9.8, 148.8)]
    R = R if b.area(R) > 0 else R[::-1]
    for i in range(len(R)):
        fr, W = b.marco(R[i], R[(i + 1) % len(R)])
        C.quad(B, 'mp_chapa', fr, 0, n.y - .3, W, n.y + 8.6, .12, K.pint('#2f3235'), 'lm')
        if W > 6:
            _logo(B, fr.sub(W / 2, n.y + 6.7, .14), 1.5)
    b.tapa(B, 'mp_chapa', [b.desplaza(R, .12, True)], n.y + 8.6, K.pint('#2f3235'), 'lm')


def _logo(B, fr, r):
    """Aspa de viento en un disco: marca inventada del súper."""
    nar, cla = K.liso('#e8792a', .5), K.liso('#f3efe4', .5)
    B.poly('flat', [fr.p(r * math.cos(2 * math.pi * i / 24), r * math.sin(2 * math.pi * i / 24), 0) for i in range(24)], nar, 'vc')
    for k in range(3):
        a = 2 * math.pi * k / 3 + .5
        P_ = [(0.10, 0), (.45, -.20), (.80, -.05), (.62, .16), (.30, .17)]
        B.poly('flat', [fr.p(r * (u * math.cos(a) - v * math.sin(a)), r * (u * math.sin(a) + v * math.cos(a)), .006) for u, v in P_], cla, 'vc')


def _d_arcos(O, c):
    """La casa blanca de los arcos, al fondo de la avenida, con balaustradas rosa y blanca en dos niveles."""
    B = O.B
    q = next((v for k, v in c.items() if k == T('5911601', 1)), None) or next((v for k, v in c.items() if k.startswith('5911601')), None)
    if q is None:
        return
    y = O.suelo(-22, 104.0)
    fr = C.marco_xz((-22.0, 105.0), (-20.0, -2.5), 0)                              # a lo largo de la fachada que mira al norte
    fr = Frame(fr.O, fr.U, fr.V, fr.W if fr.W[2] < 0 else tuple(-k for k in fr.W))
    if np_det(fr) < 0:
        p = fr.p(20.15, 0, 0)
        fr = Frame((p[0], 0, p[2]), tuple(-k for k in fr.U), fr.V, fr.W)
    W, t = K.enf('#f3f1ea'), 20.0 / 5
    for pl in (0, 1):
        v = y + 3.15 * pl
        A = [(t * i + .35, t * (i + 1) - .35) for i in range(5)]
        J.arcada(B, fr, v - (.4 if pl == 0 else 0), v + 3.15, 0, 20.0, A, v + 1.75, .3, W, flecha=1.0, n=8)
        if pl:
            J.balaustrada(B, [fr.p(.1, v, .05), fr.p(19.9, v, .05)], .95, paso=.34, col='#d9a7a0', machon=4.0, seg=4, basta=True, choca=False)
    B.box_frame('mp_hormigon', fr, 0, 20.0, y + 6.3, y + 6.45, -2.2, .1, (1.7, 1.62, 1.5, 1), 'vc', 'ftb')


def np_det(fr):
    U, V_, W = fr.U, fr.V, fr.W
    return U[0] * (V_[1] * W[2] - V_[2] * W[1]) - U[1] * (V_[0] * W[2] - V_[2] * W[0]) + U[2] * (V_[0] * W[1] - V_[1] * W[0])


PINOS = [(-35.0, 28.5, 'mp_pino_01', .78, .4), (-26.0, 31.0, 'mp_pino_02', .76, 2.1), (-31.0, 38.5, 'mp_pino_02', .80, 4.0), (-38.0, 42.0, 'mp_pino_01', .70, 5.3)]


def _d_pinar(O, c):
    """Los cuatro pinos del trazado y la pinaza que tumbó el temporal, mojada y amontonada contra las tapias."""
    ctx, B, r = O.ctx, O.B, b.azar('pinar')
    for x, z, q, k, a in PINOS:
        ctx.prop(q, x, z, a, escala=k)
        for i in range(7):
            d, g = r.uniform(.7, 4.6), r.uniform(0, 6.28)
            px, pz = x + d * math.cos(g), z + d * math.sin(g)
            if b.dentro_anillos([PINAR], [px], [pz])[0]:
                ctx.prop('mp_pinaza_01', px, pz, r.uniform(0, 6.28), escala=r.uniform(1.0, 1.9))
        for i in range(17):
            d, g = 4.9 * math.sqrt(r.uniform(.01, 1)), r.uniform(0, 6.28)
            px, pz = x + d * math.cos(g), z + d * math.sin(g)
            if b.dentro_anillos([PINAR], [px], [pz])[0]:
                _agujas(O, px, pz, r.uniform(0, 6.28), r.uniform(1.5, 2.6), r.uniform(.65, 1.0) * (1 - .08 * d), r)
        B.wear.append(dict(t='dirt', p=(x, z), y=O.suelo(x, z), r=(3.6, 3.1), yaw=r.uniform(0, 3), k=.75, s=r.randrange(1 << 20)))
    for x, z, a in ((-39.2, 25.5, 1.47), (-39.9, 33.0, 1.47), (-41.0, 44.0, 1.47), (-23.0, 41.5, 3.3), (-30.0, 41.0, 3.3), (-20.9, 30.0, -1.4), (-35.5, 24.0, 0.05)):
        ctx.prop('mp_pinaza_rincon', x, z, a, escala=r.uniform(1.0, 1.5))
    for x, z, rx, rz in ((-29.5, 34.6, 1.5, .8), (-37.0, 35.5, 1.1, .7), (-24.0, 37.5, 1.2, .6)):
        J.charco(B, x, z, O.suelo(x, z), rx, rz, r.uniform(0, 3))


def _agujas(O, x, z, a, L, k, r):
    """Calca de agujas mojadas echada sobre el suelo, con su cuesta."""
    h, s = .5, O.suelo
    gx, gz = (s(x + h, z) - s(x - h, z)) / (2 * h), (s(x, z + h) - s(x, z - h)) / (2 * h)
    c, e = math.cos(a), math.sin(a)
    U, V_ = (c, gx * c + gz * e, e), (e, gx * e - gz * c, -c)
    N_ = (-gx, 1.0, -gz)
    K.calca(O.B, r.choice(('agulles', 'agulles', 'fulles')), Frame((x, s(x, z), z), U, V_, N_), 0, 0, .006 + r.uniform(0, .006), L, L * .75, k, tinte=(.62, .47, .36), trozo=0, espejo=r.random() < .5)


PINAR = [(-40.0, 23.6), (-19.6, 24.4), (-22.4, 42.0), (-34.4, 40.8), (-35.0, 47.2), (-42.2, 46.4)]


# ------------------------------------------------------------------------------------------------ levantar
def construir(B, ctx):
    O = obra(B, ctx)
    O.levanta()
    if not getattr(ctx, 'solo_desgaste', False):
        print('[sur] ' + ', '.join(f'{k} {v}' for k, v in sorted(O.cuenta.items(), key=lambda t: -t[1]) if v > 400))
