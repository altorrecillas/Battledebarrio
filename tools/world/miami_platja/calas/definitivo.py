#!/usr/bin/env python3
"""definitivo.py: el trazado de mp_calas (la cala de les Sirenes en medio), con todas sus piezas. Está probado con 450 partidas de bots: mover una pieza
cambia quién gana. Las coberturas sueltas están en coberturas.json. Se rehace lo derivado (derived/mp_calas_trazado.npz y .json) con:
  python3 tools/world/miami_platja/calas/definitivo.py"""
import json

from trazo import *  # noqa: F403
LIM0 = [(-82, 146.5), (-82, 134.5), (-73.5, 132), (-73.5, 66), (-72, 60), (-72, 37.5), (-55, 37.5), (-55, 22), (-58, 19), (-58, 7), (-46, 7), (-46, 40), (-31, 40), (-13, 40), (-13, 51.5), (-23.5, 52), (-23.5, 69), (4, 69), (31, 66), (44, 70),
       (54, 64), (66, 57), (73, 49), (74.5, 38), (76.5, 24), (80, 10), (89.5, 8), (89, 18), (87, 28), (82, 45), (77.5, 60), (74, 72), (72.4, 80), (72.2, 90), (71.4, 104), (68.4, 114), (67, 122), (67, 134), (68, 146), (68, 161), (48, 161), (43, 154), (24, 147), (15, 147), (14, 160), (1, 160), (1, 146), (-4, 137), (-20, 137),
       (-37, 134), (-45, 130), (-50, 123), (-57, 124), (-58, 134), (-58, 146.5)]
# LIM0 es el de las 450 partidas: en la arena cortaba entre 1 y 20 m antes del agua. LIM es el mismo con la playa abierta al mar donde el agua está cerca: a los dos
# lados va por donde hay 0,9 m de hondo (MAR: ahí, las boyas), y por la punta de arena de en medio, que tiene el agua a más de 8 m, se queda donde estaba (ACOTADO:
# ahí, la cuerda de la regeneración, de un borde del agua al otro). Ningún quiebro hacia dentro pasa de 35°: se resbala por él sin engancharse.
MAR = [[(75.1, 68.4), (77.3, 71.2), (78.7, 75), (79.2, 84), (79.6, 90), (80.3, 94), (80, 97), (78.5, 99.6), (76.6, 101.5)], [(74.9, 142.5), (77.3, 144.2), (78.4, 146.6), (78, 149.5), (77.3, 153), (77, 156), (75.4, 159.4), (72.6, 161)]]
ACOTADO = [(76.6, 101.5), (74.2, 103.8), (71.2, 107.6), (68.4, 114), (67, 122), (67, 134), (68.3, 137.6), (71.2, 140.4), (74.9, 142.5)]
LIM = LIM0[:LIM0.index((77.5, 60)) + 1] + MAR[0] + ACOTADO[1:-1] + MAR[1] + LIM0[LIM0.index((48, 161)):]
SAL = dict(A=[(-77, 141.5), (7, 154.5), (58, 153)], B=[(-52, 14), (-21, 46.5), (84, 15)])
MIRADOR = (-51.8, 95.8) # el único puesto de arriba que ve la playa entera
POR = (5, 4, 4) # salidas por bolsa: interior, paseo y arena
CENTRO = (-5, 84)

def orilla(p, margen=5.):
    """Fondo inventado: hasta 5 m de agua que cubre como mucho 0,7 m (a medio muslo); ahí van las boyas y el límite."""
    d = XX - OR[:, None]; a = d > 0; p.S[a] = np.where(d[a] < 9, .4 - .16 * d[a], -2.2); p.vel[a & (d > 1.5)] = 80; p.vel[a & (d > 4)] = 60
    m = ~a & (p.S < 3.6) & (XX > 12) & (ZZ > 40); p.S = suaviza(p.S, m, 3)
def flanco(p, L, medio, lado, alto=2.2, ancho=.6, tipo='muro de contención', **k):
    """Muro pegado a un lado de una escalera o plataforma, con el remate a `alto` sobre lo que se pisa. L: [(x, z, cota)…]; lado +1 = a la derecha según se anda (vista desde arriba con +x a la derecha y +z hacia abajo)."""
    for a, b in zip(L, L[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dz); u, v = -dz / l * lado, dx / l * lado; m0 = medio + ancho / 2; c, d = (a[0] + u * m0, a[1] + v * m0), (b[0] + u * m0, b[1] + v * m0)
        q, t = dist_linea([c, d]); m = q <= medio_muro(c, d, ancho); y = a[2] + (b[2] - a[2]) * t + alto; p.S[m] = np.minimum(p.S[m], y[m] - .5); p.H[m] = np.maximum(p.H[m], (y - p.S)[m]); p._esc &= ~m
        p.nota(tipo, sega(c, d, ancho), cota=min(a[2], b[2]), altura=alto, cota0=round(a[2], 2), cota1=round(b[2], 2), **k)
def matorral(p, pol, nombre='matorral que no se pisa'):
    m = poli(pol) & ~getattr(p, '_esc', np.zeros(XX.shape, bool)); p.no |= m; p.nota('matorral', pol, nombre=nombre)
SIRENES0 = [(-49.2, 98.6, 18.3), (-49.2, 100.4, 18.3), (-49.2, 107.8, 14.0), (-49.2, 111.2, 14.0)]
SIRENES = [(-49.2, 109.6, 14.0), (-46.5, 109.8, 14.0), (-34, 112.2, 11.4), (-20, 115.5, 9.4), (-4, 112, 5.6), (7, 106.5, 3.3)]
def relieve(p):
    orilla(p); S = p.S
    # el barranco: matorral cerrado, dos bancales de piedra y el fondo, que ya es arena
    matorral(p, [(-46.5, 104), (-49.5, 96), (-47, 84), (-42, 78.5), (-31, 72), (-19, 68), (-14, 66), (4, 67), (16, 66), (44, 78), (32, 83.5), (12, 80), (-20, 80.5), (-20, 99.5), (4, 100.5), (-4, 109), (-20, 113), (-36, 108)], 'ladera de matorral')
    matorral(p, [(-6, 115), (10, 107), (24, 109), (38, 119), (48, 119), (54, 124), (54, 137), (47, 148.5), (37, 145), (25, 141.4), (21, 135), (3, 131), (-10, 120)], 'ladera sur de matorral')
    f = [(-20, 80.5), (12, 80), (32, 83.5), (44, 78), (62, 66), (66, 66), (66, 120), (50, 120), (24, 109), (10, 104), (4, 100.5), (-20, 99.5)]; m = poli(f); p.no &= ~m; p.S = suaviza(p.S, m, 8)
    b1, b2 = [(-42.4, 82.5), (-32.6, 82.5), (-32.6, 99), (-42.4, 99)], [(-28.9, 81), (-20.4, 81), (-20.4, 98.6), (-28.9, 98.6)]
    for q, c, n in ((b1, 12.6, 'bancal alto'), (b2, 7.8, 'bancal bajo')): m = poli(q); p.no &= ~m; p.llano(q, c, tipo='bancal', nombre=n)
    p.escalera([(-44, 78, 18.3), (-44, 79.8, 18.3), (-44, 88.6, 12.6), (-44, 91.5, 12.6)], 3.2, nombre='escalera de la tarima al bancal', real=False)
    p.escalera([(-34, 87.6, 12.6), (-31.8, 87.6, 12.6), (-24.8, 87.6, 7.8), (-23.4, 87.6, 7.8)], 3.4, nombre='escalera entre bancales', real=False)
    p.escalera([(-18.6, 85.6, 7.8), (-18.6, 88.8, 7.8), (-18.6, 94.2, 4.3), (-18.6, 96.4, 4.3)], 3.4, nombre='escalera del bancal a la arena', real=False)
    q = [(-17, 93.6), (-8, 86), (-8, 98), (-17, 98)]; m = poli(q) & ~p._esc; p.no &= ~m; p.S = suaviza(p.S, m, 10)
    p.escalera([(-18, 95.6, 4.3), (-12, 94.4, 4.2), (-3, 90.6, 3.3)], 4.4, tipo='senda', nombre='salida del bancal a la cala', real=False)
    flanco(p, [(-44, 78, 18.3), (-44, 79.8, 18.3), (-44, 88.6, 12.6)], 1.6, -1, 2.3); [flanco(p, [(-32, 87.6, 12.6), (-24.8, 87.6, 7.8)], 1.7, k, 2.2) for k in (1, -1)]; flanco(p, [(-18.6, 85.2, 7.8), (-18.6, 91.4, 7.8), (-18.6, 93.8, 5.6)], 1.7, -1, 2.3)
    q = [(-30.4, 84.8), (-24.6, 84.8), (-24.6, 90.6), (-30.4, 90.6)]; m = poli(q); p.te0[m] = np.maximum(p.S[m] + 2.5, 10.4); p.te1[m] = 15.2; p.nota('techo', q, cota=7.8, altura=7.4, techo=2.6, nombre='arco entre bancales')
    w = lambda a, b, y, h=2.2, t='muro de bancal': p.muro_a([a, b], y + h, t)
    matorral(p, [(-16.6, 97.6), (-12, 96.2), (-5, 95.4), (4, 100.6), (-20, 100.6), (-20, 98.8), (-16.6, 98.8)], 'ribazo de matorral')
    matorral(p, [(-20, 80), (6, 79.6), (2, 82), (-6, 83.4), (-16, 83.4)], 'ribazo norte de la cala')
    p.muro_a = lambda L, y, t: [(lambda m, q: (p.H.__setitem__(m, np.maximum(p.H[m], y - p.S[m])), p.nota(t, q, cota=y - 2.2, altura=2.2)))(dist_linea([a, b])[0] <= medio_muro(a, b, .6), sega(a, b, .6)) for a, b in zip(L, L[1:])]
    w((-32.3, 82.2), (-32.3, 85.6), 12.6); w((-32.3, 89.6), (-32.3, 99.3), 12.6)
    w((-20.1, 80.7), (-20.1, 85.4), 7.8); w((-20.1, 89), (-20.1, 98.8), 7.8); w((-20.1, 85.2), (-16.6, 85.2), 7.8)
    p.escalera(SIRENES0, 3.4, nombre='escalera de Sirenes', real=True); p.muro_a([(-47, 97.6), (-47, 107.6)], 19.9, 'muro de contención'); q = [(-47.6, 107.6), (-43.6, 107.6), (-43.6, 112.4), (-47.6, 112.4)]; m = poli(q); p.te0[m] = 16.6; p.te1[m] = 20.2; p.nota('techo', q, cota=14., altura=6.2, techo=2.6, nombre='arco de la escalera de Sirenes')
    p.escalera(SIRENES, 3.5, nombre='escalera de Sirenes', real=True)
    p.escalera([(24, 143.5), (36, 147, 8.6), (47, 152)], 3.0, nombre='escalera del segundo lóbulo', real=False); flanco(p, [(25, 143.7, 15.4), (36, 147, 8.6), (44, 150.6, 4.2)], 1.5, -1, 2.2)
    q = [(-6.6, 110.4), (2.2, 106.4), (4, 110.4), (-4.8, 114.4)]; m = poli(q); p.te0[m] = p.S[m] + 2.4; p.te1[m] = 12.2; p.nota('techo', q, cota=5., altura=7.2, techo=2.6, nombre='arco del pie de la escalera de Sirenes')
    p.escalera([(-40, 97, 12.6), (-40, 100, 12.6), (-40, 109.4, 12.6)], 3.6, tipo='senda', nombre='senda del barranco', real=False); flanco(p, [(-40, 99.5, 12.6), (-40, 108.6, 12.6)], 1.8, -1, 2.2)
    m = (dist_linea(SIRENES)[0] < 5.5) & ~p._esc & (XX < 3) & (XX > -45); p.no |= m; p.nota('matorral', sega((-36, 111.8), (2, 109.2), 11), nombre='ribazos de la escalera')
    p._esc_puro = p._esc.copy()
    # repisa: se ensancha a 7 m para que se juegue y para que quepan las salidas
    p.escalera([(64, 68), (71, 61, 1.5), (77, 50, 1.4), (79, 36, 1.3), (81, 24, 1.3), (85, 10, 1.4), (88, -4, 1.5)], 7.0, tipo='repisa', nombre='repisa de roca')
    # el paso del espolón entre los dos lóbulos de arena
    p.escalera([(60, 147), (60, 132, 2.9), (60, 117)], 7.0, tipo='paso', nombre='paso del espolón')
def fondo_cercano(p):
    """Relieve de fuera de los límites que se retoca para que no haya vistas de punta a punta: contrafuerte de roca del cabo e islotes de la orilla."""
    for q, c, n in (([(50, 65), (54, 63.6), (66, 56.6), (72.6, 48.6), (74, 38), (62, 38), (50, 50)], 11., 'contrafuerte de roca del cabo'), ([(75.8, 66), (80.5, 65), (85.5, 58), (87.5, 47), (84, 43.5), (81, 46), (77, 60)], 4.2, 'islote de la repisa'), ([(73.5, 128), (77, 126), (79, 117), (75, 115), (73, 120)], 4.4, 'punta del espolón')):
        m = poli(q) & ~p._esc & ~poli(LIM0); p.S[m] = np.maximum(p.S[m], c); p.nota('roca de fondo', q, cota=c, nombre=n)
def cierres(p):
    p.no |= poli([(62.6, 124.5), (69, 124.5), (69, 135.5), (64.6, 135.5), (62.6, 131.5)]) & ~p._esc; p.nota('roca de fondo', [(62.6, 124.5), (69, 124.5), (69, 135.5), (64.6, 135.5), (62.6, 131.5)], cota=4.4, nombre='lomo del espolón')
    m = p.muro
    # tapias reales, con sus huecos
    m([(-82, 134.5), (-73.5, 131.8), (-68, 137.5)], 2.4); m([(-82, 134.5), (-82, 146.5)], 2.4); m([(-80.5, 134), (-80.5, 86)], 6.0, tipo='edificio', cob=False)
    m([(-73.5, 131.5), (-73.5, 114)], 2.2); m([(-73.5, 110), (-73.5, 99)], 2.2); m([(-73.5, 96), (-73.2, 84), (-76, 82.5)], 2.2)
    m([(-45, 137), (-37, 134), (-20, 137), (-4, 136.5), (1, 145)], 2.2)
    m([(-48, 66), (-55, 71.5), (-60, 71.5), (-65.5, 68.2)], 2.2); m([(-70, 62.5), (-71.5, 60), (-71.5, 38)], 2.2); m([(-71.5, 38), (-54, 38)], 2.2); m([(-49.5, 38), (-47, 38), (-47, 42)], 2.2); p.bloque(sega((-47, 42), (-47, 46.5), .5), 1.0, 'murete', nombre='murete de obra que se salta'); m([(-47, 46.5), (-47.5, 66)], 2.2)
    m([(-46.5, 37.5), (-46, -8)], 2.2); m([(-47, 40.3), (-31, 40.3)], 2.2); m([(-80.5, 134.5), (-80.5, 141)], 2.6)
    m([(-23.5, 52), (-23.5, 57)], 2.2); m([(-57.4, 146.5), (-58, 134), (-57, 124), (-50, 123), (-45, 130)], 2.2)
    m([(14.2, 146.5), (14.2, 161)], 2.2); m([(15, 146.5), (24, 146.5)], 2.0, 1.0, tipo='seto'); m([(55.7, 128.5), (55.7, 139.8)], 2.4, .9, tipo='cresta de roca', nombre='cresta del paso del espolón'); m([(1, 146.8), (5.4, 146.8)], 2.2); m([(9, 146.8), (15, 146.8)], 2.2); m([(4, 149.6), (11, 149.6)], 2.2, tipo='tapia', nombre='pantalla de la salida del jardín')
    # torre en obras: planta baja abierta y primer nivel cerrado
    p.interior([(-66, 51), (-56, 51), (-56, 66), (-66, 66)], 18.1, tope=22, nombre='torre blanca en obras, planta baja'); m([(-66, 66), (-66, 60)], 2.7, tipo='muro'); m([(-66, 56.5), (-66, 51), (-61, 51)], 2.7, tipo='muro'); m([(-56, 66), (-56, 57)], 2.7, tipo='muro'); m([(-61, 59), (-61, 63)], 2.7, tipo='muro')
    p.bloque(caja(9.5, 143, 90, 4.4, 2.4), 2.6, 'caseta')
    # garaje de puertas granate: de Vaixell al aparcamiento de detrás
    p.interior([(-30.6, 40.6), (-13.5, 40.6), (-13.5, 51.4), (-30.6, 51.4)], 17.9, tope=13, nombre='garaje de puertas granate')
    for q in ([(-32, 41.4), (-30, 41.4), (-30, 44.6), (-32, 44.6)], [(-32, 48), (-30, 48), (-30, 51), (-32, 51)]): p.hueco(q, 17.9, tipo='puerta', nombre='puerta granate')
    m([(-31, 38), (-31, 41.2)], 13, tipo='edificio', cob=False); m([(-31, 44.8), (-31, 47.8)], 13, tipo='edificio'); m([(-31, 51.2), (-31, 51.8), (-13.5, 51.8), (-13.5, 40.4)], 13, tipo='edificio')
    m([(-26.4, 46), (-26.4, 51.4)], 2.7, tipo='muro'); m([(-23, 40.6), (-23, 43.4)], 2.7, tipo='muro')
def petos(p):
    """Parterre alto del borde: 1,4 m de alto y 2,4 de fondo, de mampostería y pitas. De pie se ven el mar y el horizonte por encima, pero no la arena ni la orilla:
    quien está arriba no domina la playa. La arena solo se ve desde el mirador de la tarima, que es un hueco de 3,5 m."""
    L = [[(-50.6, 94), (-49.8, 89), (-48, 84.5), (-47, 78.2)], [(-42, 77.6), (-41, 77.2), (-36, 74.4), (-31, 70.6), (-25, 68.3), (-23, 67.8)],
         [(-49.5, 113.6), (-45.5, 113.8), (-36, 115.4), (-27, 117.9), (-20, 119.6), (-10, 121.4), (-4, 124.8), (2, 128.6), (8, 131), (17.5, 134.6), (25.5, 139.6)]]
    for l in L:
        for a, b in zip(l, l[1:]): p.bloque(sega(a, b, 2.4), 1.4, 'parterre')
    # tramos del parterre con celosía de cañizo encima (2,4 m): tapan las diagonales de borde a borde
    for a, b in (((-42.4, 77.8), (-36, 74.4)), ((-36, 74.4), (-31, 70.6)), ((-31, 70.6), (-25, 68.3)), ((-25, 68.3), (-22.6, 67.5)), ((-45.5, 113.8), (-36, 115.4)), ((-36, 115.4), (-29, 117.3)), ((-15, 120.4), (-11, 121.2)), ((-11, 121.2), (-4, 124.8)), ((-4, 124.8), (2, 128.6)), ((2, 128.6), (8, 131)), ((8, 131), (17.5, 134.6)), ((17.5, 134.6), (27, 140.8))): p.bloque(sega(a, b, .95), 2.4, 'celosía', cob=False)
    # mirador de la tarima: murete de 1,1 m; hay que asomarse para ver la arena
    p.bloque(sega((-50.6, 97.8), (-50.6, 94.1), .6), 1.1, 'murete', nombre='mirador de la tarima'); p.bloque(sega((-51.4, 94.2), (-49.4, 94.2), .6), 2.3, 'panel', cob=False); p.bloque(sega((-51.4, 97.4), (-49.4, 97.4), .6), 2.3, 'panel', cob=False)
    # delante de cada bajada, una pieza que tapa la arena a quien pasa por la calzada
    p.bloque(sega((-51.6, 108.2), (-51.6, 113.2), .6), 2.4, 'celosía', cob=False); p.bloque(caja(-44.4, 74.4, 100, 4.6, 1.2), 1.4, 'jardinera', nombre='jardinera de los bancales'); p.bloque(sega((-23, 57), (-23, 68), 2.4), 1.4, 'parterre', nombre='mirador de la pérgola')
    # la mediana ajardinada de la pérgola parte la cabecera en dos: calzada y tarima
    for a, b in (((-57.4, 117), (-57.4, 108)), ((-57.4, 104), (-57.4, 94.5)), ((-57.4, 90.5), (-57, 80.5))): p.bloque(sega(a, b, 1.4), 2.1, 'seto', nombre='mediana de la pérgola')
MED = dict( # largo, ancho, alto
    furgoneta=(5.2, 2.0, 2.4), coche=(4.3, 1.8, 1.45), contenedor=(3.8, 1.5, 1.6), caseta=(4.0, 2.4, 2.6), roca=(3.6, 2.6, 2.6), roca_alta=(4.4, 2.8, 3.4), roca_baja=(2.6, 1.8, 1.2), barca=(4.4, 1.7, 1.15), quiosco=(4.6, 3.0, 2.8), vestuario=(3.6, 2.0, 2.5), parterre=(3.2, 1.6, 1.1), banco=(2.6, .9, .95),
    pales=(2.4, 1.2, 1.25), andamio=(4.0, 1.3, 2.4), seto=(3.6, 1.0, 1.9), jardinera=(2.6, .9, 1.05), panel=(3.0, .6, 2.3), panel_alto=(3.4, 1.4, 2.4), patin=(3.0, 1.7, 1.2), tronco=(3.4, .9, 1.0), tablas=(2.6, .8, 2.2), hormigonera=(5.5, 2.3, 2.8))
FIJAS = [ # rocas de la repisa y del paso, en quiebro: se pasa por los dos lados pero no se ve de punta a punta
    ['roca_alta', 72.5, 58.5, 60], ['roca_alta', 78.2, 47, 90], ['roca', 78.4, 36, 90], ['roca_alta', 80.6, 25, 90], ['roca_alta', 60, 139.5, 90], ['roca', 57.9, 126, 90], ['roca_alta', 65, 144, 90]]
def coloca(p, l):
    for c, x, z, r in l: a, b, h = MED[c]; p.bloque(caja(x, z, r, a, b), h, c, rumbo=r)
def monta():
    p = Plano('C'); relieve(p); fondo_cercano(p); cierres(p); petos(p); p.pinos_lidar(6.0, dentro=lambda x, z: x > -52 or z > 100)
    p.n_fijo = len(p.piezas); p.sueltas = FIJAS + json.load(open(AQUI + '/coberturas.json')); coloca(p, p.sueltas)
    comp = componente(p.monta(LIM0), p.S)                       # las salidas, las que se probaron: al abrir la playa no se mueven
    sal = {k: [s for f, q in zip(SAL[k], POR) for s in busca_salidas(comp, p.S, [f], q, 2.6)] for k in 'AB'}; sal['FFA'] = lejanas(comp, 16)
    p.comp = componente(p.monta(LIM, sal), p.S); p.sal = sal; return p


# ------------------------------------------------------------------------------------------------ lo que se guarda
def lecho(r):
    """Fondo del mar en toda la región, a 1 m: junto a la orilla, el del trazado; más allá de los 9 m de agua, una rampa suave de arena con sus barras.
    Devuelve (lecho, x0, z0): cotas; tierra adentro, nan."""
    S = r['suelo'] * .002; x0, z0 = float(r['x0']), float(r['z0']); nz, nx = S.shape; x = x0 + np.arange(nx) * .5; tierra = np.zeros(S.shape, bool)
    for j in range(nz): k = np.nonzero(S[j] > .45)[0]; tierra[j, :k[-1] + 1] = True
    borde = tierra & ~(np.roll(tierra, 1, 0) & np.roll(tierra, -1, 0) & np.roll(tierra, 1, 1) & np.roll(tierra, -1, 1)); borde[0] = borde[-1] = False; borde[:, 0] = False; J, I = np.nonzero(borde)
    bx, bz = x0 + I * .5, z0 + J * .5; X, Z = np.meshgrid(np.arange(x0, x0 + nx * .5, 1.), np.arange(z0, z0 + nz * .5, 1.)); d = np.full(X.shape, 1e9)
    for k in range(0, len(bx), 40): d = np.minimum(d, np.min(np.hypot(X[..., None] - bx[k:k + 40], Z[..., None] - bz[k:k + 40]), -1))
    y = -1.04 - 1.35 * (1 - np.exp(-np.maximum(d - 9, 0) / 22)) - .021 * np.maximum(d - 9, 0) + .16 * np.sin(d / 7.3 + 1.1 * np.sin(Z / 31)) * np.clip((d - 9) / 14, 0, 1)
    y = np.where(d < 9, .4 - .16 * d, y); y[tierra[::2, ::2]] = np.nan
    return y.astype(np.float32), x0, z0
def guarda(p):
    """derived/mp_calas_trazado.npz (rejillas de 0,5 m) y .json (límite, piezas, coberturas, salidas, pinos)."""
    import os
    r = np.load(os.path.join(DERIVADOS, 'mp_calas_relieve.npz')); L, lx, lz = lecho(r); ruta = os.path.join(DERIVADOS, 'mp_calas_trazado')
    # de quién es cada casilla: la última pieza de cota exacta (rampa o llano) cuya fórmula da justo la cota que ha quedado
    duenyo = np.full(XX.shape, -1, np.int16)
    for k, e in enumerate(p.exactas):
        if 'linea' in e:
            d = np.full(XX.shape, 1e9); y = np.zeros(XX.shape)
            for a, b in zip(e['linea'], e['linea'][1:]): q, t = dist_linea([a, b]); m = (q <= e['ancho'] / 2) & (q < d - 1e-6); d = np.minimum(d, q); y[m] = (a[2] + (b[2] - a[2]) * t)[m]
            m = d <= e['ancho'] / 2
        else: m = poli(e['poligono']); y = e['cota']
        duenyo[m & (np.abs(p.S - y) < 1e-6)] = k
    with open(ruta + '.tmp~', 'wb') as f:
        np.savez_compressed(f, suelo=p.S.astype(np.float32), tapa=p.T.astype(np.float32), techo0=np.where(p.te0 > 900, 999, p.te0).astype(np.float32), techo1=p.te1.astype(np.float32), anda=p.anda, unido=p.comp, no=p.no, vel=p.vel,
                            duenyo=duenyo, orilla=OR, lecho=L, lecho0=np.array([lx, lz]), x0=X0, z0=Z0, paso=P)
    os.replace(ruta + '.tmp~', ruta + '.npz')
    n2 = lambda q: [round(float(v), 2) for v in q]; dentro = lambda c: bool(poli(LIM0, np.array([c[0]]), np.array([c[1]]))[0])
    J = dict(limite=[n2(q) for q in LIM], limite0=[n2(q) for q in LIM0], mar=[[n2(q) for q in l] for l in MAR], acotado=[n2(q) for q in ACOTADO], centro=CENTRO, mirador=MIRADOR, piezas=p.piezas[:p.n_fijo], medidas=MED, coberturas=[[c, n2((x, z))[0], n2((x, z))[1], g] for c, x, z, g in p.sueltas],
             exactas=[{**{k: v for k, v in e.items() if k in ('tipo', 'nombre', 'ancho') and v is not None}, **(dict(linea=[[float(c) for c in q] for q in e['linea']]) if 'linea' in e else dict(poligono=[[float(c) for c in q] for q in e['poligono']], cota=float(e['cota'])))} for e in p.exactas],
             puntos=[c for c in p.cob if dentro(c)], salidas={k: [n2(q) for q in v] for k, v in p.sal.items()}, pinos=[n2(q) for q in p.pinos])
    with open(ruta + '.json.tmp~', 'w') as f: json.dump(J, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(ruta + '.json.tmp~', ruta + '.json')
    return [os.path.getsize(ruta + e) for e in ('.npz', '.json')]
if __name__ == '__main__':
    q = monta(); print('suelo unido', q.comp.sum() * .25, 'm2; puntos de cobertura', len(q.cob), '; bytes', guarda(q))
