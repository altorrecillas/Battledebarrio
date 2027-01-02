"""trazo.py: el trazado de mp_jaen pieza a pieza. Está probado con los bots del juego: mover una tapia, una puerta o un camión cambia quién gana y por dónde se pasa.
Lo suelto (vehículos, contenedores, puestos, setos…) está en sueltas.json."""
import json
import math
import os

from base import AQUI
from plano import Plano, caja, rect

LIMITE = [
    (-51.5, -66), (-39.5, -66), (-23, -67.5), (-6, -68), (17, -68), (20, -64), (23, -56), (54, -53), (54, -60), (69, -60), (69, -41),                     # norte
    (64.6, -41), (64.6, -28.2), (59.4, -27.4), (58.6, -22.4), (48.5, -20.6), (48.5, 11), (50.6, 14), (50.6, 19), (54, 19), (60.4, 20.6), (58.6, 37.6),     # este
    (38, 31.5), (24, 31), (11, 33.5), (6, 38.5), (4.75, 38.85), (3.25, 43.95), (-19, 43.4), (-36, 46), (-46, 48), (-51, 48.4), (-56, 48),                                       # sur
    (-55, 31), (-52, 24), (-52, 13), (-43.5, 13), (-43.5, -29.5), (-51.5, -29.5)]                                                                          # oeste


def plaza(p):
    p.patio(caja(-42, -28.5, 10, 21), 'plaza', suelo='calle')
    p.crater()
    p.pino(-39.1, -33.0, 5.5)
    p.pino(-19.4, 13.5, 4.5)
    # torre submarina: plataforma a 2,6 m con escalera al norte y tobogán al este; por debajo no se pasa
    p.macizo(caja(4.5, 3, 9.5, 8), 2.2, nombre='casco de la torre')
    p.azotea(caja(4.5, 3, 9.5, 8), 2.6, 'torre')
    p.peto([(4.6, 3.2), (4.6, 7.8)], 1.1)
    p.peto([(9.4, 3.2), (9.4, 5.4)], 1.1)
    p.peto([(4.6, 7.9), (9.4, 7.9)], 1.1)
    p.escalera(6.9, -2.6, 6.9, 3.1, 1.6, 2.6)
    p.escalera(14.6, 6.7, 9.3, 6.7, 1.6, 2.6, uso='tobogán')


def bar(p):
    p.sala([(-9, -46.8), (13, -47.2), (13, -39), (9, -34.6), (-9, -34.6)], 2.9, 'bar turquesa')
    p.muro([(2.5, -47), (2.5, -42.6)], 2.8)
    p.muro([(2.5, -39.6), (2.5, -34.6)], 2.8)
    p.pieza('mostrador', 8.5, -44.5, 0, 6)
    p.pieza('mesa', -4, -37.5, cob=False)
    p.pieza('pila', -5, -43, 90)
    p.patio(caja(-12, -33, 12.5, -28), 'terraza del bar', suelo='calle')
    p.puerta(-3.5, -33.4, 0, 2)
    p.puerta(6.5, -33.4, 0, 2)
    p.ventana(1.6, -33.4, 0, 2.4)
    p.puerta(14.8, -42.4, 90, 2, 3.4)
    p.ventana(14.8, -38.2, 90, 1.6, 3.4)
    p.puerta(5.5, -48, 0, 2)
    p.puerta(15.2, -42.4, 90, 2, 4.2)                         # la puerta y la ventana de la avenida atraviesan también la tapia de la linde
    p.ventana(15.2, -38.2, 90, 1.6, 4.2)


def porton(p):
    p.patio(caja(-9.6, -54, 15.6, -48.6), 'patio del portón')
    p.hueco(16, -51.4, 90, 3)
    p.pieza('pila', 1, -53, 0)
    p.pieza('basura', 9.5, -49.6, 0)


def taller(p):
    p.sala([(-6.8, -62.6), (14.8, -63.6), (14.8, -55.8), (-6.8, -55.4)], 4.2, 'taller')
    p.pieza('coche', 2, -59.5, 90)
    p.pieza('torno', 8.8, -61, 0)
    p.pieza('estante', -2.6, -62.2, 0)
    p.puerta(16, -59.6, 90, 3, 2.6, 2.8)
    p.puerta(5.8, -54.8, 0, 2)
    p.puerta(-8, -59.4, 90, 1.8, 2.6)


def oficina(p):
    p.patio([(-18.4, 24), (2, 25), (5.4, 30), (3, 45), (-19.6, 42.4)], 'patio de la oficina')
    p.macizo([(-9.6, 29.6), (2.2, 31.4), (0.2, 45.4), (-10.2, 44.2)], 6)
    p.sala([(-8.7, 30.8), (1.2, 32.4), (-0.5, 44.2), (-9.2, 43.2)], 2.9, 'oficina municipal')
    p.muro([(-8.8, 37.4), (-6.2, 37.7)], 2.8)
    p.muro([(-3.9, 38), (0.6, 38.6)], 2.8)
    p.pieza('mostrador', -4.6, 34.6, 8, 3)
    p.puerta(-5, 30, 8, 1.8)
    p.puerta(1.6, 35.5, 98, 1.8, 2.4)
    p.puerta(-9.6, 41, 98, 1.8, 2.4)
    p.ventana(-1.6, 31.3, 8, 1.6, 2.4, 1.05, 2.25)            # abiertas de verdad (ja_edif_sur.VENTANAS): la sala manda sobre el patio y el paso al pinar
    p.ventana(-9.4, 35.9, 98, 1.5, 2.2, 1.05, 2.25)


def pinar(p):
    p.patio([(-40.4, 23), (-19, 24), (-22, 42.4), (-34, 41.2), (-34.6, 47.6), (-42.6, 46.8)], 'pinar')
    for x, z, r in ((-35, 28.5, 4), (-26, 31, 4), (-31, 38.5, 4), (-38, 42, 3.5)):
        p.pino(x, z, r)


def pergola(p):
    for i in range(7):
        a = math.radians(-62 + i * 21)
        p.pieza('columna', 44.5 + 8.6 * math.cos(a), -6 + 8.6 * math.sin(a), alto=3.2, cob=False)


def solar(p):
    p.patio([(-37.8, -53), (-27, -53), (-27, -31.2), (-37.6, -32.2)], 'solar del pino')
    p.pino(-32.5, -47, 4)


def bases(p):
    """Vallas de obra en zigzag para que nadie vea las salidas desde fuera, y las dos bocas de cada bolsa."""
    # oeste: los dos cabos de la calle
    p.muro([(-39.6, -46.8), (-46.4, -46.8)], 2.6)
    p.muro([(-43.4, 39.8), (-48.4, 39.8)], 2.6)
    p.muro([(-50.6, 36), (-55.4, 36)], 2.6)
    p.muro([(-44, -62.8), (-44, -55.2)], 2.6)
    # este, norte: los bajos salen por la puerta de la avenida y, por detrás, por la de servicio a un patio lateral con portón a la otra calle
    p.sala(caja(55.4, -58.6, 63.6, -44.6), 3.2, 'bajos')
    p.puerta(54, -47, 90, 2, 3.4)
    p.muro([(56.8, -50.6), (60.2, -50.6)], 2.6)
    p.puerta(57.2, -43, 0, 2, 4.6, nombre='puerta de servicio')
    p.patio([(54.6, -41), (63.8, -41), (63.8, -28.9), (58.2, -28.4), (54.6, -33)], 'patio lateral')
    p.muro([(64.2, -41), (64.2, -28)], 2.25, nombre='tapia del patio lateral')
    p.hueco(56, -30.3, 51, 2.6, 2.8, nombre='portón del patio lateral')
    p.muro([(47.9, -26.5), (50, -27.2), (53.9, -32.4)], 2.4, nombre='valla de obra de la esquina')
    # este, sur: dos salidas, a la avenida por el norte y a la calle por el oeste. Los dados de hormigón de cada valla (ja_tapias) caen a la derecha
    # de quien la recorre de la primera punta a la última: el orden de los puntos está puesto para que ninguno estreche la boca ni el pasillo
    p.muro([(40.4, 18.2), (46.2, 19)], 2.6)   # pegada al camión: más al sur queda entre los dos una cuña sin salida donde se encajan los bots
    p.muro([(54.4, 20.4), (51, 19.6)], 2.6)
    p.muro([(51, 19.6), (51, 27.35)], 2.6)
    p.muro([(51, 30.4), (51, 27.85)], 2.6)
    p.muro([(53.6, 29.8), (53.6, 36.3)], 2.6)
    p.muro([(46.4, 29.9), (46.4, 22.2)], 2.6)
    # dos chapas en zigzag: sin ellas, un solo tirador a lo largo del pasillo tapa las dos salidas
    p.muro([(46.9, 23.9), (48.4, 23.9)], 2.6, nombre='chapa de obra')
    p.muro([(50.5, 27.2), (49, 27.2)], 2.6, nombre='chapa de obra')


def pasos(p):
    """Huecos en las lindes y patios por los que se cruzan las dos manzanas."""
    p.patio(caja(-23, -66, -12, -58.5), 'patio trasero')
    p.sala([(-36, -64.4), (-24.6, -64.4), (-24.6, -58.6), (-36, -58.6)], 2.8, 'casa baja')
    p.puerta(-23.4, -61.5, 90, 2, 3)
    p.puerta(-37.6, -61, 90, 2, 5)
    p.hueco(-11.8, -60.4, 90, 2.4, 3)
    p.puerta(-8.6, -60, 90, 2, 4)
    p.patio(caja(-14.4, -58.5, -11, -29), 'callejón del bar')
    p.hueco(-10, -51.6, 90, 2.4, 3)
    p.hueco(-38.6, -43, 90, 3)
    p.hueco(-32, -31, 0, 3, 2.4)
    p.hueco(-26.4, -51.6, 90, 2.4, 3)
    p.patio(caja(-26.4, -53.4, -14, -51))
    p.hueco(16, -51.4, 90, 3)
    p.muro([(-41.9, 24.4), (-41.2, 22.6), (-38.8, 21.8)], 2.25, nombre='tapia del chaflán del pinar')
    p.hueco(-43, 37, 97, 3)
    p.hueco(-22, 22, 0, 3, 5.4)
    p.hueco(3.4, 25.4, 30, 2.6, 5)
    p.hueco(-19.6, 34, 97, 2.4, 3)
    p.hueco(5.4, 35.5, 98, 2.4, 3)


def temporal(p):
    """Lo que tiró el viento y lo que ha venido a recogerlo; los juegos de la plaza que estorban."""
    p.pieza('setoalto', -5.4, -25.5, 0, 7)
    p.pieza('setoalto', 5.6, -25.5, 0, 7)
    p.macizo([(-24.6, -31), (-17, -31), (-17.4, -25.6), (-20, -23.6), (-23.6, -25)], 2.7, nombre='copa del pino caído')
    p.pieza('tronco', -22, -20.4, 84, 8, 1.05, cob=True)
    p.macizo(rect(-22.7, -15.6, 3.2, 1.4, 0), 2.2, nombre='cepellón')
    p.pieza('camion', -17, 18.1, 88, 8)
    p.pieza('camion', -47.0, -31.2, 0, 8)
    p.muro([(-42.6, -30.6), (-41.2, -30.6)], 2.4, nombre='chapa de obra')
    p.pieza('camion', -43.4, 19.8, 0, 8)
    p.reja([(-7.5, -18.5), (-.5, -18.5)], .5, nombre='red de trepa')
    for z in (-12.2, -6.6):
        p.pieza('columna', 9.6, z, alto=3, cob=False, nombre='columpio')


SALIDAS = dict(
    A=[(-49.6, -60.6), (-47.2, -59.4), (-49.2, -58.2), (-46.6, -57.2), (-46.4, -62.6), (-49, -63.4), (-46.6, 42.4), (-44.6, 43.4), (-47.6, 44.6), (-45.3, 45), (-47.4, 46.4), (-44.8, 47.2)],
    B=[(57.3, -52.3), (59, -52.4), (60.7, -52.6), (62.5, -53.4), (58.3, -54.2), (60.2, -54.4), (52.5, 28.9), (54.5, 28.7), (52.6, 30.6), (54.5, 31.2), (52.4, 33), (54.3, 33.8)],
    F=[(-47.2, -57.2), (37.8, -37.2), (-7.2, -37.2), (-2.2, -2.2), (-32.2, 2.8), (57.8, -56.2), (53.4, 28), (-47.2, 42.8), (60.2, -37.2), (20.2, -14.8), (-4.8, 40.2), (-29.2, -60.2),
       (-32.2, 27.8), (12.8, 22.8), (-29.8, -39.8), (5.6, -61.5)])
BASES = dict(
    A=[(-60, -68), (-39.6, -68), (-39.6, -30), (-60, -30), (-60, 22), (-40.6, 22), (-43.6, 49), (-64, 49), (-64, -68)],
    B=[(55.2, -62), (76, -62), (76, 42), (47, 42), (47, 19.4), (76, 19.4), (76, -41), (55.2, -41)])
# por dónde se sale a pie de cada bolsa
BOCAS = {'A norte': [(-36.4, -43), (-34, -61), (-39.6, -28.4)], 'A sur': [(-50.6, 17.4), (-41, 37)], 'B norte': [(51.6, -47), (54, -28.6)], 'B sur': [(44.8, 32.4), (48.2, 17.4)]}
CARRILES = [
    ('Manzana del bar', [(-56, -59), (-45, -58), (-30, -61), (-10, -60), (5, -60), (22, -52), (54, -47)]),
    ('Plaza', [(-32, -31), (-26, -12), (-8, -2), (14, -4), (34, -6), (47, -8)]),
    ('Manzana de la oficina', [(-56, 40), (-43, 37), (-30, 34), (-14, 34), (4, 36), (20, 36), (44, 34), (51, 25)])]


def hace():
    p = Plano('mp_jaen', LIMITE)
    for parte in (plaza, bar, porton, taller, oficina, pinar, pergola, solar, bases, pasos, temporal):
        parte(p)
    with open(os.path.join(AQUI, 'sueltas.json')) as f:
        S = json.load(f)
    for clase, x, z, rumbo, largo, cob, *nombre in S['piezas']:  # nombre: cómo se dibuja, si no es lo normal de su clase (misma huella y mismo alto)
        if clase == 'obra':                                   # contenedor de la obra que corta la avenida
            p.pieza('contenedor', x, z, rumbo, largo, 2.6, bool(cob), nombre='obra')
        else:
            p.pieza(clase, x, z, rumbo, largo, None, bool(cob), **(dict(nombre=nombre[0]) if nombre else {}))
    p.S, p.bases, p.bocas, p.carriles = SALIDAS, BASES, BOCAS, CARRILES
    p.sitios, p.separa = S['sitios'], S['separa']
    return p
