"""El juego de la plaza entera: salidas, coberturas, cortes de las líneas de tiro largas, cierres del contorno, salas con nombre y cámaras.

  PIEZAS    lo que corta la vista y da cobertura: (clase, x, z, rumbo en grados, largo opcional). Rumbo 0 = el frente mira al mar (+z)
  COCHES    coches aparcados de más, como cobertura de media altura
  SALIDAS   12 de cada equipo y 16 de todos contra todos
  poda()    deja las coberturas juntas en la franja donde chocan los equipos y sueltas cerca de las salidas: los bots se reparten por ellas

La noche de la verbena lo justifica casi todo: calles cortadas, casetas de feria alrededor de la plaza, furgones de los feriantes y vallas con lona.
El solar y la antigua vía están en obras: vallas de chapa y contenedores. Cada pieza es original y va sin marcas.
"""
import math
import os

from . import base as b
from . import carpinteria as K
from . import datos as D

MM = 'mp_metal_pintado'
# clase: (ancho, alto, fondo)
CLASES = dict(caseta=(4.0, 2.9, 2.4), doble=(7.6, 2.9, 2.4), remolque=(5.8, 3.0, 2.3), bus=(11.6, 3.15, 2.55), camion=(7.6, 3.4, 2.5), furgon=(5.2, 2.6, 2.05),
              contenedor=(6.06, 2.6, 2.44), contenedor_corto=(3.0, 2.6, 2.44), obra=(6.0, 2.75, 2.4), telon=(15.0, 6.0, .9), torre=(2.2, 4.8, 1.6), traviesas=(2.6, 2.2, 2.2),
              cobertizo=(3.6, 2.45, 2.4), chapa=(None, 2.5, .12), lona=(None, 2.5, .12), malla=(None, 2.1, .1), hoguera=(4.6, 2.7, 4.6), barra=(3.2, 1.12, .8), pales=(1.3, 1.15, 1.1), generador=(2.3, 1.45, 1.15),
              brezo=(4.0, 2.6, .95), gaviones=(5.0, 3.0, 1.1), barca=(6.2, 2.5, 2.3), jardinera=(2.6, 1.05, .9), mesas=(2.4, .76, 1.9))


def linea(clase, x0, z0, x1, z1):
    """Valla recta entre dos puntos."""
    return (clase, round((x0 + x1) / 2, 2), round((z0 + z1) / 2, 2), round(math.degrees(math.atan2(-(z1 - z0), x1 - x0)), 2), round(math.hypot(x1 - x0, z1 - z0), 2))


PIEZAS = [
    ('telon', 19.5, -28.5, 180.0), ('hoguera', 18.7, 39.2, 0.0), ('bus', -22.55, -26.71, -50.9), ('camion', -67.5, -94.8, 10.0), ('camion', -31.8, -74.3, -26.0),
    ('camion', -19.4, -34.1, 58.0), ('camion', -75.4, -32.7, -21.0), ('camion', -38.3, 40.2, 81.0), ('camion', 11.2, 41.7, 36.0), ('camion', -60.7, 41.8, -5.0),
    ('camion', -50.2, 43.4, -3.0), ('camion', 20.2, 49.9, -16.0), ('contenedor', 79.2, -105.4, 3.0), ('contenedor', 70.7, -94.3, 49.0), ('contenedor', 84.0, -86.7, -32.0),
    ('contenedor', 74.0, -86.3, -63.0), ('contenedor', -68.4, -69.3, -3.0), ('contenedor', -81.9, -41.5, -36.0), ('contenedor', -85.4, -38.2, -30.0), ('contenedor', 33.7, 39.0, -15.0),
    ('contenedor', 45.7, 44.1, 35.0), ('contenedor', 26.6, 44.8, -19.0), ('contenedor', -42.7, 123.4, 60.0), ('contenedor', 42.4, 131.1, 56.0), ('contenedor', -24.9, 133.6, 75.0),
    ('contenedor', 50.1, 138.0, -54.0), ('contenedor', -34.7, 138.5, 58.0), ('contenedor', 42.6, 142.8, -78.0), ('obra', -26, 120.5, 90.0), ('obra', 40, 125, 90.0),
    ('furgon', -77.0, -91.8, 44.0), ('furgon', -55.6, -81.5, 79.0), ('furgon', -40.6, -72.3, 31.0), ('furgon', -75.8, -66.2, 19.0), ('furgon', 7.4, -62.2, -4.0),
    ('furgon', -69.1, -53.8, 43.0), ('furgon', 89.3, -39.8, -12.0), ('furgon', -66.5, -26.4, -16.0), ('furgon', -71.9, -25.4, -52.0), ('furgon', -21.2, 36.6, -36.0),
    ('furgon', 61.8, 37.0, 76.0), ('furgon', 53.2, 40.3, 54.0), ('furgon', -14.7, 41.7, -60.0), ('furgon', 77.9, 42.1, -1.0), ('furgon', 19.7, 70.8, 16.0),
    ('furgon', 18.6, 84.1, 15.0), ('furgon', 23.1, 86.5, 34.0), ('furgon', 25.7, 128.0, -90.0), ('furgon', -40.3, 129.1, 40.0), ('furgon', -11.7, 131.3, -58.0),
    ('furgon', 1.9, 132.6, 81.0), ('furgon', 56.3, 133.7, -78.0), ('furgon', -13.8, 143.1, -58.0), ('remolque', 43.5, -111.1, 295.0), ('remolque', 43.4, -88.2, 80.0),
    ('remolque', -47.8, -76.6, 146.0), ('remolque', 39.6, -67.0, 195.0), ('remolque', -20.9, -56.1, 36.0), ('remolque', 68.0, -51.8, 110.0), ('remolque', 12.5, -41.2, 113.0),
    ('remolque', 39.3, -28.2, 265.0), ('doble', 31.9, -107.9, 86.0), ('doble', -47.4, -99.2, 68.0), ('doble', 33.5, -95.5, 137.0), ('doble', -38.1, -93.8, 122.0),
    ('doble', -30.5, -89.7, 94.0), ('doble', 31.7, -87.7, 84.0), ('doble', -25.1, -84.6, 97.0), ('doble', 38.7, -77.9, 257.0), ('doble', -8.5, -76.2, 317.0),
    ('doble', 3.7, -68.5, 71.0), ('doble', 17.0, -68.4, 60.0), ('doble', 56.8, -68.0, 97.0), ('doble', 65.6, -66.8, 189.0), ('doble', -13.9, -63.7, 174.0),
    ('doble', 16.4, -57.6, 319.0), ('doble', 33.6, -52.2, 342.0), ('doble', 79.5, -50.6, 178.0), ('doble', 43.1, -50.6, 193.0), ('doble', 8.4, -48.4, 353.0),
    ('doble', -20.1, -47.3, 109.0), ('caseta', 26.2, -101.6, 308.0), ('caseta', 36.2, -101.1, 209.0), ('caseta', 50.8, -95.4, 264.0), ('caseta', 26.1, -82.9, 327.0),
    ('caseta', 58.7, -80.9, 247.0), ('caseta', -23.9, -74.9, 312.0), ('caseta', 9.1, -73.0, 72.0), ('caseta', -12.4, -69.3, 160.0), ('caseta', -25.2, -68.8, 280.0),
    ('caseta', -20.2, -68.0, 8.0), ('caseta', -2.4, -67.0, 346.0), ('caseta', 32.5, -66.7, 268.0), ('caseta', 87.6, -64.2, 207.0), ('caseta', 52.0, -64.2, 206.0),
    ('caseta', 80.5, -63.6, 3.0), ('caseta', -6.1, -63.3, 299.0), ('caseta', -24.7, -62.1, 86.0), ('caseta', -0.1, -60.5, 139.0), ('caseta', 47.4, -60.2, 316.0),
    ('caseta', -4.5, -57.2, 120.0), ('caseta', 42.5, -56.8, 348.0), ('caseta', 24.9, -56.8, 159.0), ('caseta', 53.9, -53.5, 346.0), ('caseta', -13.8, -53.5, 351.0),
    ('caseta', 17.9, -49.8, 207.0), ('caseta', -5.0, -49.7, 150.0), ('caseta', 28.1, -48.3, 96.0), ('caseta', 48.2, -47.1, 303.0), ('caseta', 23.1, -46.9, 164.0),
    ('caseta', 58.6, -46.0, 269.0), ('caseta', 74.1, -43.2, 132.0), ('caseta', -0.3, -43.0, 206.0), ('caseta', -16.8, -41.6, 208.0), ('caseta', 40.3, -41.5, 325.0),
    ('caseta', 32.0, -37.3, 248.0), ('caseta', 42.4, -35.0, 130.0), ('caseta', 32.8, -30.8, 110.0), ('caseta', -81.4, -27.5, 24.0), ('caseta', 9.3, -27.1, 274.0),
    ('caseta', 19.7, -18.1, 352.0), ('caseta', 23.9, -13.2, 173.0), ('caseta', 12.8, 81.0, 224.0), ('caseta', 15.0, 94.8, 141.0), ('caseta', 26.1, 98.9, 257.0),
    ('caseta', 8.1, 120.2, 308.0), ('caseta', -69.4, 127.0, 161.0), ('barca', -21.3, 127.0, -57.0), ('barca', 21.3, 129.9, -74.0), ('barca', 85.1, 132.8, 41.0),
    ('barca', 68.2, 133.8, 52.0), ('barca', 17.0, 136.1, -47.0), ('traviesas', -32, 142.4, 90.0), ('traviesas', 52, 146.5, 90.0), ('gaviones', -62.5, 111.3, 62.0, 5.0),
    ('cobertizo', 55.2, -1.8, 60.0), ('cobertizo', 65.6, 100.4, -32.0), ('brezo', 76.6, -11.4, 22.0), ('brezo', -43.1, -11.3, -15.0), ('brezo', 54.0, -6.7, 68.0),
    ('brezo', 37.3, -6.3, -57.0), ('brezo', -76.2, 3.7, 28.0), ('brezo', -10.5, 6.0, 40.0), ('brezo', -31.9, 7.1, -69.0), ('brezo', 4.9, 12.0, -81.0),
    ('brezo', -75.9, 16.6, -18.0), ('brezo', 32.4, 23.0, 81.0), ('brezo', 33.0, 33.4, -66.0), ('brezo', -85.7, 43.6, -5.0), ('brezo', 79.1, 72.1, -6.0),
    ('brezo', 5.6, 77.1, 58.0), ('brezo', -26.7, 77.5, 52.0), ('brezo', -10.1, 99.6, -29.0), ('brezo', -45.8, 104.4, 56.0), ('brezo', 84.9, 105.6, -19.0),
    ('brezo', 78.1, 108.3, 34.0), ('brezo', 44.5, 118.3, 26.0), ('chapa', 81, -113, 40.0, 20), ('chapa', -30.7, -101.9, -100.5, 5.49), ('chapa', 66, -100, 40.0, 14),
    ('chapa', 61.2, -94.8, -25.0, 1.5), ('chapa', 65.6, -87.0, -72.0, 9.5), ('chapa', 68.4, -75.5, -85.0, 5.5), ('chapa', 74.0, -71.4, -14.0, 8.6), ('chapa', -29.8, -68.3, -69.1, 4.49),
    ('chapa', 88.0, -68.0, -14.0, 12.5), ('chapa', -37.0, -67.6, -90.0, 1.6), ('chapa', 62.3, -43.25, -76.5, 2.57), ('chapa', -89.75, -36.0, 0.0, 4.5), ('chapa', -63.75, -36.0, 0.0, 3.1),
    ('chapa', -85.1, 45.9, -5.4, 10.65), ('chapa', -72.05, 46.4, 0.0, 15.5), ('chapa', -56.0, 46.4, 0.0, 8.0), ('chapa', -54.9, 56.3, -104.5, 20.03), ('chapa', -57.9, 80.95, -91.9, 29.92),
    ('chapa', -57.5, 106.65, -81.8, 15.46), ('chapa', -57.25, 126.55, 87.1, 13.92), ('chapa', -80.45, 132.5, -2.4, 37.73), ('lona', -37.0, -85.7, -53.0, 3.0), ('lona', 40.0, 29.6, 88.0, 3.0),
    ('lona', 10.6, 47.4, -50.0, 3.0),
    # coberturas bajas
    ('jardinera', 40.0, -14.0, 0), ('jardinera', 47.0, -12.0, 80), ('jardinera', 58.4, -0.5, 10), ('jardinera', 37.0, -1.0, 85), ('jardinera', 44.0, 12.0, 90), ('jardinera', 44.0, 24.0, 0),
    ('jardinera', 62.0, 8.0, 90), ('jardinera', 70.0, 10.0, 0), ('jardinera', 76.0, 14.0, 90), ('jardinera', 84.0, -22.0, 80), ('jardinera', 79.2, -4.1, 10), ('jardinera', 61.8, 18.5, 0),
    ('jardinera', 81.8, 24.2, 90), ('jardinera', 86.0, -12.0, 70), ('jardinera', 40.0, 33.0, 0), ('jardinera', -20.0, 14.0, 0), ('jardinera', -2.0, 16.0, 0), ('jardinera', -27.1, 10.6, 20),
    ('jardinera', -39.6, 13.3, 40), ('jardinera', -45.0, 17.7, 45), ('barra', 19.0, -24.5, 0), ('pales', 14.0, -9.0, 0), ('barra', 25.0, -7.0, 90), ('barra', 15.0, 22.0, 0),
    ('pales', 25.7, 15.9, 90), ('barra', 17.0, 35.4, 0), ('barra', 27.0, 38.0, 0), ('pales', 20.0, 46.0, 0), ('pales', -20.5, 40.5, 0), ('pales', -34.0, 40.0, 0),
    ('pales', -8.0, 40.0, 90), ('pales', 48.5, 39.9, 0), ('pales', 68.0, 41.0, 90), ('pales', 85.7, 38.3, 0), ('pales', -70.0, 20.0, 30), ('pales', -78.0, 0.0, 60),
    ('mesas', 15.0, -36.3, 5), ('mesas', 18.8, -38.5, -4), ('mesas', 22.8, -38.5, 3), ('mesas', 26.4, -36.5, 0), ('mesas', 16.8, -42.0, 0), ('mesas', 24.0, -42.6, 8),
    ('mesas', -10.0, -46.0, 60), ('mesas', 34.4, -58.3, 30), ('mesas', 1.0, -56.3, 20), ('mesas', 43.8, -73.5, 70), ('mesas', -34.9, -87.6, 10), ('mesas', 22.3, -21.4, 0),
    ('generador', 8.5, -31.5, 0), ('generador', -31.0, -78.0, 20), ('generador', 53.2, -99.2, 90), ('generador', -39.6, 125.0, 30),
]
COCHES = [
    (14.9, -13.0, 180), (14.6, 7.7, 180), (14.3, 26.4, 180), (13.7, 63.1, 180), (13.6, 69.9, 180), (13.4, 87.9, 180), (13.1, 107.5, 180), (24.7, 0.6, 0),
    (24.5, 12.5, 0), (24.3, 24.2, 0), (24.2, 30.3, 0), (23.7, 62.5, 0), (23.3, 93.7, 0), (-27.0, 44.2, 90), (58.5, 44.4, 90), (71.7, 44.4, 90),
    (-84, -14, 90), (-72, -12, 88), (-76, -58, 20), (-70, -98.5, 72),
]
SALIDAS = dict(
    A=[(20.6, -77.9), (34.9, -74.6), (6.1, -67.4), (-65.6, -44.1), (-74.1, -46.1), (-80.1, -44.1), (-86.4, -41.9), (73.9, -67.1), (84.1, -63.4), (89.9, -62.1), (81.9, -77.1), (77.9, -86.1)],
    B=[(-47.4, 78.6), (-41.1, 78.4), (-34.1, 78.9), (-25.1, 79.6), (14.4, 72.9), (23.9, 73.9), (18.9, 87.9), (62.4, 76.9), (65.9, 81.9), (78.6, 77.6), (84.6, 81.1), (69.9, 91.9)],
    FFA=[(-75.6, 83.9), (-58.1, -96.1), (-80.1, -20.1), (-48.6, -61.4), (-74.1, 35.9), (-45.1, 107.9), (-22.1, -5.1), (-20.1, 59.9), (19.9, -105.1), (19.9, 4.9), (17.9, 114.9), (49.9, -8.1), (52.9, 103.9), (79.9, -88.4), (84.9, 41.9), (77.9, 74.9)]
)
CIERRES = [
    ('lona', 11.9, -127.3, 0.0, 5.0), ('lona', 25.55, -127.3, 0.0, 16.9), ('camion', 23.5, -130.6, 4.0), ('lona', 60.4, -104.7, -84.4, 16.28), ('camion', 65.5, -104.5, 80.0),
    ('chapa', 97.0, -95.85, -90.0, 59.3), ('chapa', 72.6, -105.05, 39.4, 3.62), ('chapa', 90.25, -120.15, 40.4, 3.55), ('lona', 94.2, -49.8, -90.0, 31.0), ('camion', 98.2, -57, 90.0),
    ('furgon', 97.8, -45, 88.0), ('lona', 94.7, 41.9, -90.0, 10.8), ('camion', 98.4, 41.6, 90.0), ('chapa', 93.2, 136.45, -90.0, 23.9), ('malla', 14.5, 148.7, 0.0, 157.0),
    ('chapa', -64.2, 140.95, -90.0, 14.9), ('lona', -100.2, -95.7, -90.0, 35.0), ('lona', -96.3, -75.0, -37.1, 9.28), ('camion', -103.8, -98, 90.0), ('furgon', -103.4, -86, 92.0),
    ('chapa', -56.0, -121.95, 90.0, 8.1), ('chapa', -56.0, -137.3, 90.0, 9.0), ('chapa', -20.8, -142.0, 0.0, 25.6),
]
MEDIO = 6.0                                                   # z donde se encuentran los equipos

FERIA = ('#b5392f', '#1f5f7a', '#d9a441', '#2f7d5b', '#c8643b', '#7a3f6b', '#e6dcc6')
CAJAS = ('#2f5f8a', '#a8432f', '#3f7a55', '#8d8f8c', '#c08a35')
FURGON = ('#e9e8e2', '#d8d9d6', '#e9e8e2', '#3f5f7f', '#8f9496', '#b34a32')


def marco(ctx, x, z, a, L, f, hunde=.12):
    """Marco de una pieza a plomo: apoya en la cota más baja de su huella. Devuelve (marco, desnivel)."""
    c, s = math.cos(a), math.sin(a)
    Y = [float(ctx.suelo(x + u * c + w * s, z - u * s + w * c)) for u in (-L / 2, 0, L / 2) for w in (-f / 2, f / 2)]
    return b.Frame((x, min(Y) - hunde, z), (c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c)), max(Y) - min(Y) + hunde


def _choca(B, fr, L, h, f, a, sup='metal', tiro=False, u=0.0, v=0.0, w=0.0):
    p = fr.p(u, v, w)
    B.collider_obox([round(q, 3) for q in p], [round(L, 3), round(h, 3), round(f, 3)], round(a, 5), sup, shoot=tiro)


def _cubre(ctx, fr, L, f, alto, lados='fklr', paso=2.4):
    for k in lados:
        n = dict(f=fr.W, k=tuple(-q for q in fr.W), r=fr.U, l=tuple(-q for q in fr.U))[k]
        largo, fondo = (L, f) if k in 'fk' else (f, L)
        m = max(1, int(round(largo / paso)))
        for i in range(m):
            t = ((i + .5) / m - .5) * largo
            e = (fondo / 2 + .45) * (1 if k in 'fr' else -1)
            q = fr.p(t, 0, e) if k in 'fk' else fr.p(e, 0, t)
            ctx.cobertura(q[0], q[2], n[0], n[2], alto)


def _rueda(B, fr, u, w, r=.42, g=.24):
    q = fr.p(u, r + .1, w)
    n = fr.W if w > 0 else tuple(-t for t in fr.W)
    B.cylinder('plastic', [q[i] - n[i] * g for i in range(3)], r, g + .02, 12, (.03, .03, .032, .8), 'vc', (False, True), axis=n)
    B.cylinder(MM, [q[i] + n[i] * .02 for i in range(3)], r * .55, .015, 8, K.pint('#9a9d9e'), 'vc', (False, True), axis=n)


def _bombillas(B, ctx, fr, u0, u1, v, w, n, luz=.5):
    for i in range(n):
        q = fr.p(u0 + (u1 - u0) * (i + .5) / n, v, w)
        B.obox('emit' if ctx.noche else 'flat', q, (.09, .09, .09), 0, (1.0, .74, .36, luz) if ctx.noche else (.9, .85, .7, .4), 'nb' if ctx.noche else 'vc', 'frlkb')


# ------------------------------------------------------------------------------------------------ casetas de feria
def _caseta(B, ctx, fr, d, L, h, f, a, i):
    """Caseta de chapa: mostrador con género, toldo a franjas, letrero con bombillas. Una de cada tres está cerrada."""
    c1, c2 = FERIA[i % len(FERIA)], FERIA[(i * 3 + 2) % len(FERIA)]
    col, claro, gris = K.pint(c1), K.pint('#e9e2d0'), K.pint('#7d8286')
    abierta, u, w, y = i % 3 != 2, L / 2, f / 2, d + .10
    B.box_frame(MM, fr, -u + .1, u - .1, 0, y + .05, -w + .1, w - .1, gris, 'lm', 'frlk')                   # faldón hasta el suelo
    B.box_frame(MM, fr, -u, u, y, y + h - d - .35, -w, w - .5, col, 'lm', 'rlk')
    B.box_frame(MM, fr, -u - .06, u + .06, y + h - d - .35, y + h - d - .22, -w - .06, w + .06, claro, 'lm', 'frlktb')
    B.box_frame(MM, fr, -u, u, y, y + .98, w - .5, w, col, 'lm', 'frl')                                     # peto
    B.box_frame('mp_madera', fr, -u - .03, u + .03, y + .98, y + 1.04, w - .56, w + .10, (.9, .8, .68, 1), 'lm', 'frlktb')
    for s in (-u, u - .08):
        B.box_frame(MM, fr, s, s + .08, y + 1.04, y + h - d - .35, w - .5, w, claro, 'vc', 'frlk')
    top = y + h - d - .35
    if abierta:
        fondo = K.oscuro(K.pint(c2), .75)
        B.box_frame(MM, fr, -u + .08, u - .08, y + 1.04, top, w - .52, w - .5, fondo, 'lm', 'f')
        for j, v in enumerate((1.22, 1.62)):                                                              # baldas con género
            B.box_frame('mp_madera', fr, -u + .15, u - .15, y + v - .03, y + v, w - .5, w - .24, (.8, .7, .6, 1), 'vc', 'ft')
            n = max(4, int(L / .55))
            for k in range(n):
                g = -u + .35 + (L - .7) * k / (n - 1)
                q = .10 + .05 * ((k * 7 + j * 3 + i) % 4) / 3
                B.box_frame('flat', fr, g - q, g + q, y + v, y + v + .16 + .12 * ((k * 5 + i + j) % 3) / 2, w - .46, w - .28, K.liso(FERIA[(k + j * 2 + i) % len(FERIA)], .6), 'vc', 'frlt')
        if ctx.noche:
            import fotometria as F
            B.box_frame('emit', fr, -u + .3, u - .3, top - .07, top - .03, w - .40, w - .34, (1.0, .82, .55, .20), 'nb', 'fkb')
            q = fr.p(0, top - .35, w + .35)
            F.interior(ctx, tuple(q), 'bar', 900 + 260 * L, 2700)
    else:
        B.box_frame('louver', fr, -u + .08, u - .08, y + 1.04, top, w - .12, w - .08, K.pint('#a8aba8'), 'lm', 'f')
        K.calca(B, 'revetlla', K.sub(fr, 0, 0, w - .078), -u + .8, y + 1.55)
    n = max(4, int(L / .5))                                                                              # toldo a franjas
    for k in range(n):
        u0, u1 = -u + L * k / n, -u + L * (k + 1) / n
        t = K.tela(c1 if k % 2 else '#efe6d2')
        P = [fr.p(u0, top - .05, w + .02), fr.p(u1, top - .05, w + .02), fr.p(u1, top - .42, w + .95), fr.p(u0, top - .42, w + .95)]
        uv = [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]
        B.quad_uv('mp_lona', P[::-1], uv[::-1], t, 'vc')
        B.quad_uv('mp_lona', P, uv, K.oscuro(t, .6), 'vc')
        P = [fr.p(u0, top - .60, w + .95), fr.p(u1, top - .60, w + .95), fr.p(u1, top - .42, w + .95), fr.p(u0, top - .42, w + .95)]
        B.quad_uv('mp_lona', P, uv, t, 'vc')
        B.quad_uv('mp_lona', P[::-1], uv[::-1], t, 'vc')
    B.box_frame(MM, fr, -u * .72, u * .72, y + h - d - .24, y + h - d + .22, w - .30, w - .18, K.pint(c2), 'lm', 'frlkt')         # letrero
    _bombillas(B, ctx, fr, -u * .70, u * .70, y + h - d + .22, w - .24, max(5, int(L * 1.6)))
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, 2.3)


def _remolque(B, ctx, fr, d, L, h, f, a, i):
    """Remolque de comida: carrocería sobre ruedas, trampilla abierta y barra."""
    c1 = ('#e6dcc6', '#2f7d5b', '#c8643b', '#1f5f7a')[i % 4]
    col, u, w, y = K.pint(c1), L / 2, f / 2, d + .38
    B.box_frame(MM, fr, -u, u, y, h + d - .1, -w, w - .02, col, 'lm', 'rlkb')
    B.box_frame(MM, fr, -u, u, y, y + .72, w - .04, w, col, 'lm', 'f')
    B.box_frame(MM, fr, -u, -u + .7, y + .72, h + d - .1, w - .04, w, col, 'lm', 'fr')
    B.box_frame(MM, fr, u - .7, u, y + .72, h + d - .1, w - .04, w, col, 'lm', 'fl')
    B.box_frame(MM, fr, -u + .7, u - .7, h + d - .45, h + d - .1, w - .04, w, col, 'lm', 'fb')
    B.box_frame(MM, fr, -u + .7, u - .7, y + .72, h + d - .45, w - .62, w - .6, K.pint('#c9cdce'), 'lm', 'f')
    B.box_frame(MM, fr, -u + .6, u - .6, y + .68, y + .74, w - .6, w + .34, K.pint('#c9cdce'), 'lm', 'frltb')
    B.box_frame(MM, fr, -u - .05, u + .05, h + d - .1, h + d, -w - .05, w + .05, K.pint('#e9e8e2'), 'lm', 'frlkt')
    P = [fr.p(-u + .7, h + d - .46, w), fr.p(u - .7, h + d - .46, w), fr.p(u - .7, h + d - .05, w + 1.05), fr.p(-u + .7, h + d - .05, w + 1.05)]
    B.quad_uv(MM, P, [(0, 0), (L, 0), (L, 1.1), (0, 1.1)], K.pint('#e9e8e2'), 'lm')
    B.quad_uv(MM, P[::-1], [(0, 1.1), (L, 1.1), (L, 0), (0, 0)], col, 'lm')
    B.box_frame('plastic', fr, -u + .1, u - .1, 0, y, -w + .12, w - .2, (.04, .04, .045, .8), 'vc', 'frlk')
    for s in (-.55, .55):
        for k in (-w + .02, w - .02):
            _rueda(B, K.sub(fr, 0, d - .1, 0), s, k, .33, .2)
    B.box_frame('iron', fr, u, u + .9, y - .05, y + .03, -.05, .05, (.2, .2, .21, .6), 'vc', 'frlktb')
    if ctx.noche:
        import fotometria as F
        B.box_frame('emit', fr, -u + .9, u - .9, h + d - .52, h + d - .47, w - .5, w - .42, (1.0, .84, .60, .24), 'nb', 'fkb')
        F.interior(ctx, tuple(fr.p(0, h + d - .8, w + .3)), 'bar', 2400, 2900)
    K.rotulo(B, 'menu', K.sub(fr, 0, 0, w + .002), -u + .35, y + 1.35)
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, 2.3)


# ------------------------------------------------------------------------------------------------ vehículos
def _ventana(B, fr, u0, u1, v0, v1, w, cara='f'):
    B.box_frame('plastic', fr, u0, u1, v0, v1, w - .02 if cara == 'f' else w, w if cara == 'f' else w + .02, (.025, .030, .036, .12), 'vc', cara)


def _camion(B, ctx, fr, d, L, h, f, a, i):
    u, w, y = L / 2, f / 2, d
    col = K.pint(('#e9e8e2', '#dfe3e2', '#c9a24a')[i % 3])
    cab = K.pint(('#e9e8e2', '#2f5f8a', '#e9e8e2')[i % 3])
    B.box_frame(MM, fr, -u, u - 2.0, y + 1.0, y + h, -w, w, col, 'lm', 'frlktb')                            # caja
    B.box_frame(MM, fr, -u, u - 2.0, y + 1.62, y + 1.86, -w - .006, w + .006, K.pint(CAJAS[i % 5]), 'lm', 'fk')
    P = [(u - 1.92, .45), (u, .45), (u, 1.35), (u - .35, 2.35), (u - 1.92, 2.45)]                           # cabina de perfil
    for s in (1, -1):
        q = [fr.p(x, y + v, s * (w - .1)) for x, v in (P if s > 0 else P[::-1])]
        B.poly(MM, q, cab, 'lm', frame=fr)
    for (x0, v0), (x1, v1) in zip(P, P[1:] + P[:1]):
        B.poly(MM, [fr.p(x0, y + v0, -w + .1), fr.p(x0, y + v0, w - .1), fr.p(x1, y + v1, w - .1), fr.p(x1, y + v1, -w + .1)][::-1], cab, 'lm', frame=fr)
    lun = [fr.p(u - .03 + .012, y + 1.44, -w + .22), fr.p(u - .03 + .012, y + 1.44, w - .22), fr.p(u - .32 + .012, y + 2.27, w - .28), fr.p(u - .32 + .012, y + 2.27, -w + .28)]
    B.quad_uv('plastic', lun[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], (.025, .03, .036, .12), 'vc')
    for s in (1, -1):
        q = [fr.p(x, y + v, s * (w - .09)) for x, v in ((u - 1.5, 1.45), (u - .35, 1.45), (u - .52, 2.12), (u - 1.5, 2.2))]
        B.quad_uv('plastic', q if s > 0 else q[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], (.025, .03, .036, .12), 'vc')
    B.box_frame('plastic', fr, -u + .2, u - .2, y + .42, y + 1.0, -w + .35, w - .35, (.05, .05, .055, .8), 'vc', 'frlkb')
    for s in (-u + 1.3, u - 1.05):
        for k in (-w + .05, w - .05):
            _rueda(B, K.sub(fr, 0, d - .1, 0), s, k, .46)
    for s in (1, -1):                                                                                    # faldones laterales
        B.box_frame(MM, fr, -u + 1.95, u - 1.75, y + .35, y + .98, s * (w - .12) - .02, s * (w - .12) + .02, K.pint('#8f9496'), 'vc', 'frlkb')
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, 2.3)


def _furgon(B, ctx, fr, d, L, h, f, a, i):
    """Furgón de reparto sin marca: perfil de una pieza, lunas oscuras y ruedas."""
    u, w, y = L / 2, f / 2, d
    col = K.pint(FURGON[i % len(FURGON)])
    P = [(-u, .35), (u - .05, .35), (u, .85), (u - .15, 1.12), (u - .95, 1.34), (u - 1.62, 2.30), (u - 2.0, h), (-u + .1, h), (-u, h - .15)]
    for s in (1, -1):
        B.poly(MM, [fr.p(x, y + v, s * w) for x, v in (P if s > 0 else P[::-1])], col, 'lm', frame=fr)
        q = [fr.p(x, y + v, s * (w + .006)) for x, v in ((u - 2.25, 1.34), (u - 1.10, 1.34), (u - 1.70, 2.16), (u - 2.25, 2.2))]
        B.quad_uv('plastic', q if s > 0 else q[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], (.025, .03, .036, .12), 'vc')
        B.box_frame('plastic', fr, -u + .1, u - .3, y + .42, y + .56, s * (w + .008) - .008, s * (w + .008) + .008, (.05, .05, .055, .8), 'vc', 'fk')
    for (x0, v0), (x1, v1) in zip(P, P[1:] + P[:1]):
        B.poly(MM, [fr.p(x0, y + v0, -w), fr.p(x0, y + v0, w), fr.p(x1, y + v1, w), fr.p(x1, y + v1, -w)][::-1], col, 'lm', frame=fr)
    n = (.82, .57)
    q = [fr.p(x + n[0] * .008, y + v + n[1] * .008, k) for x, v, k in ((u - 1.0, 1.415, -w + .14), (u - 1.0, 1.415, w - .14), (u - 1.57, 2.228, w - .2), (u - 1.57, 2.228, -w + .2))]
    B.quad_uv('plastic', q[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], (.025, .03, .036, .12), 'vc')
    for s in (-1, 1):
        B.box_frame('plastic', fr, u - .10, u + .008, y + .80, y + .98, s * (w - .28) - .16, s * (w - .28) + .16, (.75, .75, .72, .15), 'vc', 'fkrt')
        B.box_frame('plastic', fr, -u - .008, -u + .02, y + .9, y + 1.3, s * (w - .10) - .06, s * (w - .10) + .06, (.28, .02, .015, .2), 'vc', 'fklt')
    for s in (-u + .95, u - .85):
        for k in (-w + .02, w - .02):
            _rueda(B, K.sub(fr, 0, d - .1, 0), s, k, .34, .2)
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, 2.1)


def _bus(B, ctx, fr, d, L, h, f, a, i):
    u, w, y = L / 2, f / 2, d
    col, fr2 = K.pint('#e9e4d6'), K.pint('#7a2230')
    B.box_frame(MM, fr, -u, u, y + .35, y + h, -w, w, col, 'lm', 'frlktb')
    B.box_frame(MM, fr, -u - .005, u + .005, y + .55, y + .95, -w - .005, w + .005, fr2, 'lm', 'frlk')
    for s in (1, -1):
        for k in range(6):
            x0 = -u + .35 + (L - .7) * k / 6
            _ventana(B, fr, x0 + .05, x0 + (L - .7) / 6 - .05, y + 1.25, y + 2.45, s * w + (.012 if s > 0 else -.012), 'f' if s > 0 else 'k')
    for s in (-u, u):
        B.box_frame('plastic', fr, s - .012, s + .012, y + 1.15, y + 2.6, -w + .15, w - .15, (.025, .03, .036, .12), 'vc', 'rl')
    B.box_frame('plastic', fr, -u + .1, u - .1, y, y + .36, -w + .3, w - .3, (.05, .05, .055, .8), 'vc', 'frlk')
    for s in (-u + 2.6, u - 2.4):
        for k in (-w + .03, w - .03):
            _rueda(B, K.sub(fr, 0, d - .1, 0), s, k, .5)
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, 2.3)


# ------------------------------------------------------------------------------------------------ obras, vía y patios
def _contenedor(B, ctx, fr, d, L, h, f, a, i):
    """Contenedor de carga con la chapa plegada y las barras de las puertas."""
    u, w, col = L / 2, f / 2, K.pint(CAJAS[i % len(CAJAS)], .95)
    top = d + h
    n = int(L / .56)
    for s in (1, -1):                                                                                    # chapa grecada de los costados
        q = []
        for k in range(n):
            x0, e = -u + .1 + (L - .2) * k / n, (L - .2) / n
            q += [(x0, .0), (x0 + e * .38, .0), (x0 + e * .5, -.035), (x0 + e * .88, -.035)]
        q.append((u - .1, 0.0))
        for (x0, z0), (x1, z1) in zip(q, q[1:]):
            P = [fr.p(x0, .12, s * (w - .02 + z0)), fr.p(x1, .12, s * (w - .02 + z1)), fr.p(x1, top - .1, s * (w - .02 + z1)), fr.p(x0, top - .1, s * (w - .02 + z0))]
            U = [(x0, .12), (x1, .12), (x1, top - .1), (x0, top - .1)]
            B.quad_uv(MM, P if s > 0 else P[::-1], U if s > 0 else U[::-1], col, 'vc')
        B.box_frame(MM, fr, -u, u, 0, .14, s * (w - .05) - .05, s * (w - .05) + .05, K.oscuro(col, .8), 'vc', 'frlk')
        B.box_frame(MM, fr, -u, u, top - .12, top, s * (w - .05) - .05, s * (w - .05) + .05, K.oscuro(col, .9), 'vc', 'frlktb')
    B.box_frame(MM, fr, -u + .02, u - .02, .1, top - .03, -w + .1, w - .1, col, 'lm', 'rlt')
    for s in (-u, u - .1):
        for k in (-w, w - .1):
            B.box_frame(MM, fr, s, s + .1, 0, top, k, k + .1, K.oscuro(col, .9), 'vc', 'frlkt')
    for k in (-.75, -.25, .25, .75):
        B.box_frame('iron', fr, u - .01, u + .03, .2, top - .15, k * w - .02, k * w + .02, (.42, .43, .43, .5), 'vc', 'frk')
    _choca(B, fr, L, top, f, a)
    _cubre(ctx, fr, L, f, 2.3)


def _obra(B, ctx, fr, d, L, h, f, a, i):
    """Caseta de obra: paneles blancos, puerta y ventana con reja."""
    u, w, y, col = L / 2, f / 2, d, K.pint('#e4e6e3')
    B.box_frame(MM, fr, -u, u, y + .12, y + h - .1, -w, w, col, 'lm', 'frlk')
    B.box_frame(MM, fr, -u - .05, u + .05, y + h - .16, y + h, -w - .05, w + .05, K.pint('#2f5f8a'), 'lm', 'frlktb')
    B.box_frame(MM, fr, -u - .02, u + .02, 0, y + .16, -w - .02, w + .02, K.pint('#2f5f8a'), 'lm', 'frlkt')
    B.box_frame(MM, fr, -u + .6, -u + 1.5, y + .2, y + 2.2, w, w + .03, K.pint('#9fa6a8'), 'lm', 'frlt')
    _ventana(B, fr, u - 2.2, u - .9, y + 1.1, y + 2.0, w + .02)
    for k in range(7):
        B.box_frame('iron', fr, u - 2.2 + .2 * k, u - 2.18 + .2 * k, y + 1.05, y + 2.05, w + .03, w + .05, (.35, .36, .36, .5), 'vc', 'frl')
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, 2.3)


def _traviesas(B, ctx, fr, d, L, h, f, a, i):
    n = 9
    r = b.azar('traviesas', i)
    for k in range(n):
        e, v0 = r.uniform(-.08, .08), d + (h) * k / n if k else 0
        c = r.uniform(.42, .62)
        g = K.sub(fr, e, 0, r.uniform(-.05, .05), yaw=0)
        B.box_frame('mp_madera', g, -L / 2, L / 2, v0, d + h * (k + 1) / n - .035, -f / 2, f / 2, (c, c * .86, c * .74, 1), 'lm', 'frlkt')
        B.box_frame('mp_madera', g, -L / 2 + .2, L / 2 - .2, d + h * (k + 1) / n - .035, d + h * (k + 1) / n, -f / 2 + .1, f / 2 - .1, (.12, .10, .09, 1), 'vc', 'frlk')
    _choca(B, fr, L, d + h, f, a, 'wood')
    _cubre(ctx, fr, L, f, 2.2)


def _cobertizo(B, ctx, fr, d, L, h, f, a, i):
    """Trastero de jardín: obra enfoscada, cubierta de chapa a un agua y puerta de tablas."""
    u, w, y = L / 2, f / 2, d
    col = K.enf(('#e6dcc6', '#e9d3b0', '#dfe0d6', '#e8b99a')[i % 4])
    B.box_frame('mp_enfoscado', fr, -u, u, 0, y + h - .35, -w, w, col, 'lm', 'frlk')
    for s in (1, -1):
        P = [fr.p(s * u, y + h - .35, -w), fr.p(s * u, y + h - .35, w), fr.p(s * u, y + h - .05, w)]
        B.poly('mp_enfoscado', P if s < 0 else P[::-1], col, 'vc', frame=fr)
    B.box_frame('mp_enfoscado', fr, -u, u, y + h - .35, y + h - .05, w - .02, w, col, 'vc', 'fk')
    P = [fr.p(-u - .15, y + h + .02, w + .22), fr.p(u + .15, y + h + .02, w + .22), fr.p(u + .15, y + h - .42, -w - .2), fr.p(-u - .15, y + h - .42, -w - .2)]
    B.quad_uv('louver', P, [(0, 0), (L, 0), (L, f), (0, f)], K.pint('#8c5a44'), 'lm')
    B.quad_uv('louver', P[::-1], [(0, f), (L, f), (L, 0), (0, 0)], K.pint('#5c4a40'), 'lm')
    B.box_frame('mp_madera', fr, -.45, .45, y, y + 1.95, w, w + .04, (.62, .5, .38, 1), 'lm', 'frlt')
    _choca(B, fr, L, d + h - .1, f, a, 'plaster')
    _cubre(ctx, fr, L, f, 2.2)


def _valla(B, ctx, x, z, a, L, i, clase):
    """Valla de obra de chapa o valla de verbena con lona, en paños de 2,4 m que siguen el suelo."""
    c, s = math.cos(a), math.sin(a)
    n = max(1, int(round(L / 2.4)))
    h = CLASES[clase][1]
    q = [(x + c * L * (k / n - .5), z - s * L * (k / n - .5)) for k in range(n + 1)]
    Y = [float(ctx.suelo(*p)) for p in q]
    for k in range(n):
        A, E, ya, ye = q[k], q[k + 1], Y[k], Y[k + 1]
        U = [(L * k / n, 0), (L * (k + 1) / n, 0), (L * (k + 1) / n, h), (L * k / n, h)]
        P = [(A[0], ya + .04, A[1]), (E[0], ye + .04, E[1]), (E[0], ye + h, E[1]), (A[0], ya + h, A[1])]
        if clase == 'chapa':
            col, mat = K.pint('#a9aeab' if (k + i) % 5 else '#8fa3a8'), 'louver'
        else:
            col, mat = K.tela(('#1f5f7a', '#e6dcc6', '#b5392f', '#e6dcc6')[(k + i) % 4]), 'mp_lona'
        e = (s * .012, c * .012)
        B.quad_uv(mat, [(p[0] + e[0], p[1], p[2] + e[1]) for p in P], U, col, 'lm')
        B.quad_uv(mat, [(p[0] - e[0], p[1], p[2] - e[1]) for p in P[::-1]], U[::-1], col, 'lm')
        b.col_tris(B, [(p[0], p[1] + (-.3 if j < 2 else 0), p[2]) for j, p in enumerate(P)], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'metal', True, clase == 'lona')
        if clase == 'chapa' and (k * 7 + i) % 6 == 2:
            fr = b.Frame((A[0], ya, A[1]), (c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c))
            K.calca(B, ('pintada_a', 'revetlla', 'correfoc')[(k + i) % 3], K.sub(fr, 0, 0, .02), 1.2, 1.35)
    for k in range(n + 1):
        B.obox('iron', (q[k][0], Y[k], q[k][1]), (.05, h + .03, .05), a, (.45, .46, .46, .5), 'vc', 'frlkt')
        B.obox('mp_hormigon', (q[k][0], Y[k] - .04, q[k][1]), (.22, .16, .62), a, (1.2, 1.18, 1.12, 1), 'vc', 'frlkt')
    m = max(1, int(L / 4.5))
    for k in range(m):
        t = ((k + .5) / m - .5) * L
        for g in (1, -1):
            ctx.cobertura(x + c * t + s * .6 * g, z - s * t + c * .6 * g, s * g, c * g, h)


# ------------------------------------------------------------------------------------------------ escenario y hoguera
def _telon(B, ctx, fr, d, L, h, f, a, i):
    """Escenario de la verbena: telón de fondo de seis metros que tapa la bajada al mar y tarima de 1,1 m con escaleras a los lados."""
    u = L / 2
    negro, metal = K.tela('#23252b'), (.40, .41, .42, .4)
    for s, cara in ((1, 'f'), (-1, 'k')):
        B.box_frame('mp_lona', fr, -u + .2, u - .2, .1, d + h - .3, -.03, .03, negro if s > 0 else K.tela('#1f5f7a'), 'lm', cara)
    for k in range(7):                                                                                   # franjas de color por delante
        x0 = -u * .8 + 1.6 * u * k / 7
        B.box_frame('mp_lona', fr, x0 + .08, x0 + 1.6 * u / 7 - .08, d + 2.2 + .5 * math.sin(k * 1.3), d + h - .6, .035, .05, K.tela(FERIA[k % 6]), 'vc', 'f')
    n = 6
    for k in range(n + 1):
        x = -u + L * k / n
        B.box_frame('iron', fr, x - .05, x + .05, 0, d + h, -.42, -.32, metal, 'vc', 'frlkt')
        B.box_frame('iron', fr, x - .04, x + .04, 0, d + h, -.06, .0, metal, 'vc', 'frlkt')
        if k < n:
            K.tubo(B, fr, [(x, d + .2, -.37), (x + L / n, d + h - .2, -.37)], .03, metal, 5, 'iron')
    B.box_frame('iron', fr, -u, u, d + h - .06, d + h + .04, -.42, .04, metal, 'vc', 'frlktb')
    _choca(B, fr, L, d + h, .9, a, 'metal', True)
    # tarima
    y, p0, p1, U = d + 1.10, .45, 5.2, 5.2
    B.box_frame('mp_madera', fr, -U, U, y - .06, y, p0, p1, (.55, .47, .38, 1), 'lm', 'frlkt')
    B.box_frame('mp_lona', fr, -U + .02, U - .02, .05, y - .06, p1 - .04, p1 - .02, K.tela('#b5392f'), 'lm', 'f')
    for s in (1, -1):
        B.box_frame('mp_lona', fr, s * (U - .03) - .01, s * (U - .03) + .01, .05, y - .06, p0, p1, K.tela('#b5392f'), 'lm', 'rl')
    q = [fr.p(x, y, w) for x, w in ((-U, p0), (U, p0), (U, p1), (-U, p1))]
    b.col_tris(B, q, [(0, 2, 1), (0, 3, 2)], 'wood')
    _choca(B, fr, 2 * U, y - .08, p1 - p0 - .02, a, 'wood', True, w=(p0 + p1) / 2)
    for s in (1, -1):                                                                                    # rampas de carga, una a cada lado
        R = 2.2
        g = float(ctx.suelo(*[fr.p(s * (U + R), 0, 2.6)[j] for j in (0, 2)])) - fr.p(0, 0, 0)[1]
        P = [fr.p(s * U, y, 1.6), fr.p(s * (U + R), g + .01, 1.6), fr.p(s * (U + R), g + .01, 3.6), fr.p(s * U, y, 3.6)]
        P = P if s < 0 else P[::-1]
        B.quad_uv('mp_madera', P, [(0, 0), (R, 0), (R, 2), (0, 2)], (.5, .43, .35, 1), 'lm')
        b.col_tris(B, P, [(0, 1, 2), (0, 2, 3)], 'wood')
        for w in (1.6, 3.6):
            T = [fr.p(s * U, 0, w), fr.p(s * (U + R), g - .1, w), fr.p(s * U, y, w)]
            for o in (T, T[::-1]):
                B.poly('mp_madera', o, (.4, .34, .28, 1), 'vc', frame=fr)
            b.col_tris(B, T, [(0, 1, 2), (2, 1, 0)], 'wood')
    for x in (-3.4, 3.4):                                                                                # monitores: cobertura arriba
        B.box_frame('plastic', fr, x - .8, x + .8, y, y + 1.0, 2.0, 2.7, (.035, .035, .04, .7), 'vc', 'frlkt')
        _choca(B, fr, 1.6, 1.0, .7, a, 'metal', False, u=x, v=y, w=2.35)
        for g in (1, -1):
            q = fr.p(x, y, 2.35 + g * .8)
            ctx.cover.append(dict(p=[round(t, 2) for t in q], n=[round(fr.W[0] * g, 3), 0.0, round(fr.W[2] * g, 3)], h=1.0))
    for x in (-3.0, 0.0, 3.0):
        q = fr.p(x, 0, p1 + .5)
        ctx.cobertura(q[0], q[2], fr.W[0], fr.W[2], 1.1)
    for x in (-5.0, 0.0, 5.0):
        q = fr.p(x, 0, -.95)
        ctx.cobertura(q[0], q[2], -fr.W[0], -fr.W[2], 2.4)
    if ctx.noche:
        import fotometria as F
        for k, c in enumerate(((1.0, .45, .30), (1.0, .80, .50), (.45, .65, 1.0), (1.0, .80, .50), (1.0, .45, .30))):
            x = -5 + 2.5 * k
            B.box_frame('emit', fr, x - .12, x + .12, d + h - .55, d + h - .35, .10, .30, (*c, .8), 'nb', 'frlb')
            q = fr.p(x, d + h - .7, .6)
            ctx.luz(*q, color=c, intensidad=70, radio=13)
        F.foco(ctx, tuple(fr.p(0, d + h - .2, 1.0)), (fr.W[0] * .5, -1, fr.W[2] * .5), 4200, 3200, 110)
    B.probes.append(tuple(fr.p(0, y + 1.6, 2.6)))


def _torre(B, ctx, fr, d, L, h, f, a, i):
    """Torre de sonido: cajas apiladas sobre un andamio corto."""
    u, w = L / 2, f / 2
    B.box_frame('iron', fr, -u, u, 0, d + .5, -w, w, (.25, .26, .27, .6), 'lm', 'frlkt')
    for k in range(4):
        v0 = d + .5 + (h - .5) * k / 4
        B.box_frame('plastic', fr, -u + .1, u - .1, v0 + .03, v0 + (h - .5) / 4, -w + .1, w - .1, (.035, .035, .04, .75), 'lm', 'frlkt')
        for x in (-.5, .5):
            q = fr.p(x, v0 + (h - .5) / 8, w - .1)
            B.cylinder('plastic', q, .36, .02, 12, (.09, .09, .10, .5), 'vc', (False, True), axis=fr.W)
    _choca(B, fr, L, d + h, f, a, 'metal', True)
    _cubre(ctx, fr, L, f, 2.3)


def _hoguera(B, ctx, fr, d, L, h, f, a, i):
    """La hoguera de San Juan sin encender, en mitad del cruce: muebles viejos, palés y ramas en pila. Es el objetivo central del mapa."""
    r = b.azar('hoguera', i)
    R = L / 2
    for k, (q, v0, v1) in enumerate(((1.0, 0, d + .8), (.86, d + .8, d + 1.45), (.66, d + 1.45, d + 2.05), (.42, d + 2.05, d + h))):
        n = (7, 6, 5, 3)[k]
        for j in range(n):                                                                               # corona de tablones y palés de canto
            t = math.tau * (j + .5 * k) / n + r.uniform(-.1, .1)
            e = R * q * .72
            g = K.sub(fr, e * math.cos(t), 0, e * math.sin(t), yaw=-t + math.pi / 2, lad=r.uniform(-.12, .12))
            m = R * q * .55 * r.uniform(.85, 1.1)
            c = r.uniform(.45, .85)
            B.box_frame('mp_madera', g, -m, m, v0, v1 + r.uniform(-.1, .12), -.28, .28, (c, c * .84, c * .66, 1), 'lm', 'frlkt')
        rr = R * q
        B.collider_obox([fr.p(0, v0, 0)[0], fr.p(0, v0, 0)[1], fr.p(0, v0, 0)[2]], [rr * 1.55, v1 - v0, rr * 1.55], a, 'wood', shoot=True)
        B.collider_obox([fr.p(0, v0, 0)[0], fr.p(0, v0, 0)[1], fr.p(0, v0, 0)[2]], [rr * 1.55, v1 - v0, rr * 1.55], a + math.pi / 4, 'wood', shoot=True)
    for j in range(16):                                                                                  # palos apoyados
        t = math.tau * j / 16 + r.uniform(-.15, .15)
        e0, e1 = R * r.uniform(.92, 1.02), R * r.uniform(.10, .30)
        K.tubo(B, fr, [(e0 * math.cos(t), d * .5, e0 * math.sin(t)), (e1 * math.cos(t + .2), d + h * r.uniform(.75, 1.05), e1 * math.sin(t + .2))], r.uniform(.03, .055), (.62, .50, .38, 1), 5, 'mp_madera')
    for j in range(8):
        t = math.tau * j / 8
        q = fr.p((R + .35) * math.cos(t), 0, (R + .35) * math.sin(t))
        n = (q[0] - fr.p(0, 0, 0)[0], q[2] - fr.p(0, 0, 0)[2])
        m = math.hypot(*n)
        ctx.cobertura(q[0], q[2], n[0] / m, n[1] / m, 2.2)


# ------------------------------------------------------------------------------------------------ coberturas bajas
def _barra(B, ctx, fr, d, L, h, f, a, i):
    u, w = L / 2, f / 2
    B.box_frame(MM, fr, -u, u, 0, d + h - .08, -w + .1, w - .1, K.pint(FERIA[i % 6]), 'lm', 'frlk')
    B.box_frame('mp_madera', fr, -u - .05, u + .05, d + h - .08, d + h, -w, w, (.95, .85, .7, 1), 'lm', 'frlktb')
    _choca(B, fr, L, d + h, f - .1, a, 'wood')
    _cubre(ctx, fr, L, f, 1.12)


def _pales(B, ctx, fr, d, L, h, f, a, i):
    for k in range(8):
        v = d + h * k / 8 if k else 0
        B.box_frame('mp_madera', K.sub(fr, .02 * math.sin(k * 2.1 + i), 0, .02 * math.cos(k * 1.7)), -L / 2, L / 2, v, d + h * (k + 1) / 8 - .045, -f / 2, f / 2, (.95, .82, .64, 1), 'lm', 'frlkt')
        B.box_frame('mp_madera', fr, -L / 2 + .12, L / 2 - .12, d + h * (k + 1) / 8 - .045, d + h * (k + 1) / 8, -f / 2 + .08, f / 2 - .08, (.2, .17, .13, 1), 'vc', 'frlk')
    _choca(B, fr, L, d + h, f, a, 'wood')
    _cubre(ctx, fr, L, f, h)


def _generador(B, ctx, fr, d, L, h, f, a, i):
    u, w = L / 2, f / 2
    B.box_frame(MM, fr, -u, u, d + .12, d + h, -w, w, K.pint('#c9a02c'), 'lm', 'frlktb')
    B.box_frame('louver', fr, -u + .15, u - 1.1, d + .35, d + h - .2, -w - .01, w + .01, K.pint('#3a3d3f'), 'lm', 'fk')
    B.box_frame('iron', fr, -u + .05, u - .05, 0, d + .14, -w + .1, w - .1, (.12, .12, .13, .7), 'vc', 'frlk')
    _choca(B, fr, L, d + h, f, a)
    _cubre(ctx, fr, L, f, h)


def _brezo(B, ctx, fr, d, L, h, f, a, i):
    """Pantalla de brezo entre postes, con seto bajo a los dos lados: la separación de jardín más corriente de la costa."""
    u = L / 2
    r = b.azar('brezo', i)
    c = r.uniform(.42, .55)
    for s, cara in ((1, 'f'), (-1, 'k')):
        for k in range(4):                                                                               # haces atados: cada paño con su tono
            x0, q = -u + L * k / 4, c * r.uniform(.86, 1.12)
            B.box_frame('mp_madera', fr, x0, x0 + L / 4, .05, d + h - r.uniform(.0, .05), -.05, .05, (q, q * .74, q * .52, 1), 'lm', cara)
    B.box_frame('mp_madera', fr, -u, u, d + h - .06, d + h, -.055, .055, (c * .8, c * .6, c * .42, 1), 'vc', 'frlkt')
    for k in range(3):
        x = -u + L * k / 2
        B.box_frame('mp_madera', fr, x - .045, x + .045, 0, d + h + .05, -.09, .09, (.42, .34, .26, 1), 'vc', 'frlkt')
    for v in (.55, 1.35, 2.15):
        B.box_frame('iron', fr, -u, u, d + v, d + v + .012, -.056, .056, (.3, .3, .3, .5), 'vc', 'fk')
    for s in (1, -1):
        for k in range(3):
            x = -u + .7 + 1.3 * k
            q = fr.p(x, 0, s * .34)
            ctx.prop('mp_seto_1m', q[0], q[2], a + (0 if s > 0 else math.pi), escala=.78 + .1 * r.random())
    _choca(B, fr, L, d + h, .2, a, 'wood', True)
    _choca(B, fr, L - .1, d + .8, f, a, 'foliage')
    _cubre(ctx, fr, L, f, 2.4, 'fk')


def _gaviones(B, ctx, fr, d, L, h, f, a, i):
    """Dique de gaviones en el cauce: tres hiladas de cajas de piedra."""
    r = b.azar('gaviones', i)
    n = 3
    for k in range(n):
        v0, v1 = (0 if k == 0 else d + h * k / n), d + h * (k + 1) / n
        e = .0 if k % 2 == 0 else .5
        m = int(L)
        for j in range(m):
            x0 = -L / 2 + L * j / m
            c = r.uniform(.85, 1.1)
            B.box_frame('mp_piedra', fr, x0 + .01, x0 + L / m - .01, v0 + .01, v1 - .01, -f / 2 + .05 * k, f / 2 - .05 * k, (c, c * .97, c * .92, 1), 'lm', 'frlkt')
            for v in (v0 + .02, (v0 + v1) / 2, v1 - .02):
                B.box_frame('iron', fr, x0, x0 + L / m, v - .006, v + .006, -f / 2 + .05 * k - .01, f / 2 - .05 * k + .01, (.42, .44, .45, .5), 'vc', 'fk')
            B.box_frame('iron', fr, x0 - .006, x0 + .006, v0, v1, -f / 2 + .05 * k - .01, f / 2 - .05 * k + .01, (.42, .44, .45, .5), 'vc', 'fk')
    _choca(B, fr, L, d + h, f, a, 'stone', True)
    _cubre(ctx, fr, L, f, 2.4)


def _barca(B, ctx, fr, d, L, h, f, a, i):
    """Barca pequeña en su remolque, con la lona de invierno puesta. Sin nombre ni matrícula."""
    n, col = 10, K.pint(('#e9e8e2', '#1f5f7a', '#e9e8e2', '#2f7d5b')[i % 4])
    lona = K.tela(('#2f5f8a', '#8d8f8c', '#3f7a55')[i % 3])
    est = []
    for k in range(n + 1):
        t = k / n
        u = -L / 2 + .3 + (L - .6) * t
        w = f / 2 * (1 if t < .5 else math.sqrt(max(0.0, 1 - ((t - .5) / .5) ** 2.4)))
        q = .52 + .42 * max(0, t - .6) ** 1.3 * 2
        est.append((u, max(w, .03), d + q, d + .82 + .22 * t * t, d + 1.42 + .20 * t * t, d + h * (.99 - .10 * abs(t - .45) * 2)))
    for (u0, w0, q0, m0, g0, c0), (u1, w1, q1, m1, g1, c1) in zip(est, est[1:]):
        for s in (1, -1):
            for A, mat, tin in (([(u0, q0, 0), (u1, q1, 0), (u1, m1, w1 * .82), (u0, m0, w0 * .82)], MM, K.pint('#a8432f')), ([(u0, m0, w0 * .82), (u1, m1, w1 * .82), (u1, g1, w1), (u0, g0, w0)], MM, col),
                                ([(u0, g0, w0 + .02), (u1, g1, w1 + .02), (u1, c1, w1 * .10), (u0, c0, w0 * .10)], 'mp_lona', lona)):
                P = [fr.p(x, y, s * w) for x, y, w in A]
                U = [(x, w + y) for x, y, w in A]
                B.quad_uv(mat, P if s > 0 else P[::-1], U if s > 0 else U[::-1], tin, 'vc')
    u, w, q, m, g, c = est[0]                                                                              # espejo de popa
    B.poly(MM, [fr.p(u, q, 0), fr.p(u, m, w * .82), fr.p(u, g, w), fr.p(u, c, w * .1), fr.p(u, c, -w * .1), fr.p(u, g, -w), fr.p(u, m, -w * .82)][::1], col, 'vc', frame=fr)
    galva = (.45, .46, .46, .45)
    for s in (1, -1):
        B.box_frame('iron', fr, -L / 2 + .4, L / 2 - .9, d + .42, d + .52, s * .55 - .04, s * .55 + .04, galva, 'vc', 'frlktb')
        _rueda(B, K.sub(fr, 0, d - .1, 0), -.5, s * .95, .3, .18)
        for x in (-1.6, 1.0):
            B.box_frame('iron', fr, x - .03, x + .03, d + .5, d + .95, s * .7 - .03, s * .7 + .03, galva, 'vc', 'frlk')
    B.box_frame('iron', fr, -.55, -.45, d + .36, d + .44, -.95, .95, galva, 'vc', 'frlktb')
    B.box_frame('iron', fr, L / 2 - 1.0, L / 2 + .2, d + .40, d + .48, -.04, .04, galva, 'vc', 'frlktb')
    B.box_frame('iron', fr, L / 2 - .1, L / 2 - .02, 0, d + .45, -.04, .04, galva, 'vc', 'frlk')
    _choca(B, fr, L - .5, d + h * .93, f * .82, a, 'metal', True, u=-.15)
    _cubre(ctx, fr, L, f, 2.2)


def _jardinera(B, ctx, fr, d, L, h, f, a, i):
    u, w = L / 2, f / 2
    col = K.enf(('#e6dcc6', '#e9d3b0', '#efe9da')[i % 3])
    B.box_frame('mp_enfoscado', fr, -u, u, 0, d + .52, -w, w, col, 'lm', 'frlk')
    B.box_frame('mp_hormigon', fr, -u - .03, u + .03, d + .50, d + .56, -w - .03, w + .03, (1.4, 1.36, 1.28, 1), 'vc', 'frlk')
    B.box_frame('mp_hormigon', fr, -u, u, d + .50, d + .555, -w, w, (.6, .5, .4, 1), 'vc', 't')
    y = fr.p(0, d + .50, 0)[1]
    for k in (-.65, .65):
        q = fr.p(k, 0, 0)
        ctx.prop('mp_seto_1m', q[0], q[2], a, y=y, escala=.62)
    _choca(B, fr, L, d + h, f, a, 'concrete')
    _cubre(ctx, fr, L, f, h)


def _mesas(B, ctx, fr, d, L, h, f, a, i):
    """Mesa larga de verbena con sus dos bancos y el mantel de papel."""
    u = L / 2
    B.box_frame('mp_madera', fr, -u, u, d + h - .04, d + h, -.36, .36, (.9, .76, .6, 1), 'lm', 'frlktb')
    B.box_frame('mp_lona', fr, -u + .06, u - .06, d + h + .001, d + h + .004, -.37, .37, (.93, .91, .86, 0.0), 'vc', 't')
    for s in (1, -1):
        B.box_frame('mp_lona', fr, -u + .06, u - .06, d + h - .22, d + h + .004, s * .37 - .003, s * .37 + .003, (.93, .91, .86, 0.0), 'vc', 'fk')
        B.box_frame('mp_madera', fr, -u, u, d + .41, d + .45, s * .76 - .13, s * .76 + .13, (.9, .76, .6, 1), 'vc', 'frlktb')
        for x in (-u + .3, u - .3):
            B.box_frame('iron', fr, x - .02, x + .02, 0, d + h - .04, s * .28 - .02, s * .28 + .02, (.3, .3, .31, .5), 'vc', 'frlk')
            B.box_frame('iron', fr, x - .02, x + .02, 0, d + .41, s * .76 - .02, s * .76 + .02, (.3, .3, .31, .5), 'vc', 'frlk')
    r = b.azar('mesas', i)
    for _ in range(5):
        x, z = r.uniform(-u + .2, u - .2), r.uniform(-.25, .25)
        c = r.choice(((.05, .11, .05), (.16, .07, .02), (.86, .86, .84), (.27, .03, .018)))
        K.cil(B, fr, x, d + h, z, .034, r.uniform(.10, .24), (*c, .4), 7, 'v', tapas=(False, True))
    _choca(B, fr, L, d + h, .74, a, 'wood')
    for s in (1, -1):
        _choca(B, fr, L, d + .45, .26, a, 'wood', w=s * .76)


def _malla(B, ctx, x, z, a, L, i):
    """Vallas trasladables de obra (las del kit) en fila: se ve lo que hay detrás y no se pasa."""
    c, s = math.cos(a), math.sin(a)
    n = max(1, int(L / 3.55 + .5))
    for k in range(n):
        t = L * ((k + .5) / n - .5)
        ctx.prop('fence_panel_01', x + c * t, z - s * t, a, escala=round(L / n / 3.55, 3))


HACE = dict(brezo=_brezo, gaviones=_gaviones, barca=_barca, jardinera=_jardinera, mesas=_mesas, caseta=_caseta, doble=_caseta, remolque=_remolque, bus=_bus, camion=_camion, furgon=_furgon, contenedor=_contenedor, contenedor_corto=_contenedor, obra=_obra, telon=_telon,
            torre=_torre, traviesas=_traviesas, cobertizo=_cobertizo, hoguera=_hoguera, barra=_barra, pales=_pales, generador=_generador)


QUIETAS = ('telon', 'bus', 'chapa', 'malla', 'obra', 'traviesas', 'hoguera')


def coloca(B, ctx, piezas):
    if os.environ.get('PZ_JUEGO') == 'quietas':               # para medir: el mapa sin lo que se puede mover de sitio
        piezas = [p for p in piezas if p[0] in QUIETAS or p in CIERRES]
    for i, p in enumerate(piezas):
        clase, x, z, a = p[0], p[1], p[2], math.radians(p[3])
        L, h, f = CLASES[clase]
        L = p[4] if len(p) > 4 else L
        if clase == 'malla':
            _malla(B, ctx, x, z, a, L, i)
        elif clase in ('chapa', 'lona'):
            _valla(B, ctx, x, z, a, L, i, clase)
        else:
            fr, d = marco(ctx, x, z, a, L, f)
            HACE[clase](B, ctx, fr, d, L, h, f, a, i)


def coches(ctx):
    from . import juego as J
    for i, (x, z, g) in enumerate(COCHES):
        a = math.radians(g)
        if J._pon(ctx, ('mp_coche_01', 'mp_coche_02', 'mp_coche_03')[i % 3], x, z, a, apoyo=J.BATALLA, color=J.CHAPA[(i * 5 + 2) % len(J.CHAPA)]):
            c, s = math.cos(a), math.sin(a)
            for k in (1, -1):
                for t in (-1.1, 1.1):
                    ctx.cobertura(x + c * 1.15 * k + s * t, z - s * 1.15 * k + c * t, c * k, -s * k, 1.35)


# ------------------------------------------------------------------------------------------------ salidas, coberturas, salas y cámaras
def salidas(ctx):
    def sp(p, equipo):
        x, z = p[0], p[1]
        t = p[2:4] if len(p) > 3 else (x * .5 + 10, MEDIO) if equipo != 'FFA' else (18, 8) if math.hypot(x - 18, z - 8) > 12 else (18, 60)
        y = p[4] if len(p) > 4 else float(ctx.suelo(x, z))
        return dict(p=[round(x, 2), round(y, 3), round(z, 2)], yaw=round(math.atan2(-(t[0] - x), -(t[1] - z)), 3))
    return {k: [sp(p, k) for p in v] for k, v in SALIDAS.items()}


def poda(L, poly):
    """Quita las coberturas de fuera del contorno, las de menos de 90 cm (los bots no las usan) y las que sobran: ver la cabecera."""
    q, casillas = [], {}
    for c in sorted(L, key=lambda c: (abs(c['p'][2] - MEDIO), c['p'][0], c['p'][1])):
        x, y, z = c['p']
        if c.get('h', 1.2) < .9 or not b.dentro((x, z), poly):
            continue
        d = abs(z - MEDIO)
        r = (1.5 if x > 29.2 else 3.0 if x < 9.6 else 3.5) if d < 45 else 16.0
        cerca = False
        m = int(r // 4) + 1
        for i in range(int(x // 4) - m, int(x // 4) + m + 1):
            for k in range(int(z // 4) - m, int(z // 4) + m + 1):
                for e in casillas.get((i, k), ()):
                    if abs(y - e['p'][1]) < 2 and math.hypot(x - e['p'][0], z - e['p'][2]) < (r if c['n'][0] * e['n'][0] + c['n'][2] * e['n'][2] > .3 else r * .5):
                        cerca = True
        if not cerca:
            q.append(c)
            casillas.setdefault((int(x // 4), int(z // 4)), []).append(c)
    return q


def salas(ctx):
    """Cajas de ReflectionProbes.js: las del trozo acabado y las del resto de la plaza."""
    def R(id_, tipo, x0, z0, x1, z1, alto=9.0, p=None):
        px, pz = p or ((x0 + x1) / 2, (z0 + z1) / 2)
        y = float(ctx.suelo(px, pz))
        return dict(id=id_, kind=tipo, min=[x0, round(y - (2.0 if tipo != 'interior' else .3), 2), z0], max=[x1, round(y + alto, 2), z1], probe=[round(px, 2), round(y + 1.7, 2), round(pz, 2)])
    from . import juego as J
    return [q for q in J.salas(ctx) if q['id'] != 'calle_norte'] + [
        R('norte', 'street', 3.0, -127.5, 30.5, -112.0, p=(20.0, -119.0)), R('feria_este', 'plaza', 24.0, -112.0, 62.0, -78.0, p=(40.0, -100.0)), R('feria_sur', 'plaza', -29.0, -62.0, 62.0, -34.0, p=(6.0, -48.0)),
        R('avenida_barcelona', 'street', -100.0, -113.0, -31.0, -76.0, p=(-58.0, -92.0)), R('aparcamiento_super', 'plaza', -92.0, -74.0, -26.0, -38.0, p=(-74.0, -52.0)), R('muelle', 'plaza', -92.0, -38.0, -62.0, 2.0, p=(-78.0, -18.0)),
        R('solar', 'plaza', 62.0, -124.0, 97.0, -68.0, p=(82.0, -92.0)), R('passeig', 'street', 60.0, -68.0, 94.0, -38.0, p=(76.0, -54.0)), R('espenyals', 'street', -70.0, -34.0, -14.0, 14.0, p=(-45.0, -9.0)),
        R('avenida_mar_norte', 'street', 9.5, -28.0, 29.5, 32.0, p=(19.5, 2.0)), R('jardines_oeste', 'plaza', -33.0, -30.0, 9.5, 33.0, p=(-14.0, 7.0)), R('jardines_este', 'plaza', 29.5, -38.0, 84.0, 34.0, p=(50.0, -8.0)),
        R('tortosa_oeste', 'street', -79.0, 33.5, 5.0, 47.0, p=(-24.0, 40.0)), R('cruce', 'plaza', 5.0, 32.0, 33.0, 58.0, p=(19.0, 40.0)), R('tortosa_este', 'street', 33.0, 35.5, 94.5, 47.5, p=(62.0, 41.0)),
        R('avenida_mar_sur', 'street', 8.0, 58.0, 28.5, 116.0, p=(18.0, 88.0)), R('patios_oeste', 'plaza', -57.0, 47.0, 8.0, 115.0, p=(-20.0, 86.0)), R('patios_este', 'plaza', 28.5, 47.5, 89.6, 121.0, p=(66.0, 82.0)),
        R('barranco', 'plaza', -99.0, 47.0, -57.0, 132.0, 14.0, p=(-76.0, 86.0)), R('via', 'plaza', -64.0, 116.0, 93.0, 148.5, p=(16.0, 130.0))] + _interiores(ctx)


def _interiores(ctx):
    """Los sitios cerrados en los que se entra. La caja va con los ejes: la que cabe dentro de cada edificio."""
    def R(id_, x0, z0, x1, z1, y, alto):
        return dict(id=id_, kind='interior', min=[x0, round(y - .2, 2), z0], max=[x1, round(y + alto, 2), z1], probe=[round((x0 + x1) / 2, 2), round(y + 1.6, 2), round((z0 + z1) / 2, 2)])
    return [R('supermercado', -61.0, -66.0, -35.0, -37.0, 22.50, 4.2), R('farmacia', 53.0, -30.0, 66.0, -17.0, 22.62, 3.1), R('bar', -3.0, -15.5, 4.6, -2.0, float(ctx.suelo(1.0, -16.5)), 3.0),
            R('pizzeria', 49.5, -121.0, 57.0, -112.0, float(ctx.suelo(48.5, -110.0)), 3.0), R('oficinas', -24.0, -128.0, -10.0, -115.0, 27.62, 2.9), R('rellano_turquesa', 84.5, 25.0, 95.0, 35.0, 24.90, 3.0)]


#SALAS#


def camaras(ctx):
    y = lambda x, z, h: [x, round(float(ctx.suelo(x, z)) + h, 2), z]  # noqa: E731
    from . import juego as J
    return J.camaras(ctx)[:2] + [
        dict(frm=y(16.6, 28.0, 2.0), to=y(18.4, 20.0, 2.0), target=y(19.5, -26.0, 4.0)),            # la avenida, hacia el escenario
        dict(frm=y(33.0, -36.5, 2.4), to=y(29.0, -38.5, 2.4), target=y(2.0, -56.0, 2.4)),           # entre las casetas
        dict(frm=y(-62.0, 38.5, 2.2), to=y(-58.0, 37.6, 2.2), target=y(-20.0, 41.0, 2.0)),          # Tortosa desde el barranco
        dict(frm=y(8.0, 134.0, 2.2), to=y(4.0, 132.0, 2.2), target=y(-24.0, 126.0, 2.4))]           # la vía, entre contenedores


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    t0 = B.tri_count
    coloca(B, ctx, PIEZAS + CIERRES)
    if os.environ.get('PZ_JUEGO') != 'quietas':
        coches(ctx)
    from . import pz_barranco                                 # el hoyo entre bolos del que no se salía
    pz_barranco._piedra(B, b, -62.5, float(ctx.suelo(-62.5, 123.0)), 123.0, 1.05, 77)
    ctx.salidas = salidas(ctx)
    n = len(ctx.cover)
    ctx.cover[:] = poda(ctx.cover, ctx.ficha.poligono)
    ctx.rooms += salas(ctx)
    ctx.camaras_menu = camaras(ctx)
    for x, z in ((20.0, 4.0), (20.0, 41.0), (18.0, 72.0), (18.0, 118.0), (-10.0, 40.0), (55.0, 41.5), (-76.0, -20.0), (-55.0, -4.0), (50.0, -8.0), (82.0, -52.0), (80.0, -84.0), (-60.0, -92.0), (-75.0, 84.0), (-45.0, 128.0), (62.0, 130.0), (20.0, -58.0)):
        B.probes.append((x, float(ctx.suelo(x, z)) + 1.6, z))
    print(f'[juego de la plaza] {len(PIEZAS)} piezas, {len(CIERRES)} cierres, {len(COCHES)} coches, {B.tri_count - t0} triángulos; coberturas {n} → {len(ctx.cover)}')
