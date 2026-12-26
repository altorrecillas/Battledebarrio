"""El juego de la plaza entera: salidas, coberturas, cortes de las líneas de tiro largas, cierres del contorno, salas con nombre y cámaras.

  PIEZAS    lo que corta la vista y da cobertura: (clase, x, z, rumbo en grados[, largo[, estilo]]). Rumbo 0 = el frente mira al mar (+z).
            estilo: número que fija colores y si está abierta; cada calle de la feria lleva el suyo (calle norte azul, calle sur roja…)
  COCHES    coches aparcados de más, como cobertura de media altura
  SALIDAS   12 de cada equipo y 16 de todos contra todos
  REPARTO   cada cuánto hay una cobertura en cada zona: los bots eligen adónde ir sobre todo por ellas, así que esto reparte la partida por el mapa
  BALANZA   (x0, z0, x1, z1, factor si el obstáculo queda al norte, factor si queda al sur). El lado de tierra ganaba el 60 % de 400 partidas aunque hubiera
            tantas coberturas para un lado como para el otro; dando más puntos a resguardo del norte entre la feria y la avenida se iguala. No mueve
            ninguna pieza: solo orienta a los bots, así que no dice nada del equilibrio entre personas
  poda()    aplica ese reparto

La feria va en orden: dos calles de puestos paralelas a la carretera vieja, un corro de mesas ante el escenario, la noria en el césped del nordeste y
los furgones de los feriantes en las plazas en batería del aparcamiento central.
La noche de la verbena lo justifica casi todo: calles cortadas, casetas de feria alrededor de la plaza, furgones de los feriantes y vallas con lona.
El solar y la antigua vía están en obras: vallas de chapa y contenedores. Cada pieza es original y va sin marcas.
"""
import json
import math
import os
import subprocess
import sys

from . import base as b
from . import carpinteria as K
from . import datos as D

MM = 'mp_metal_pintado'
# clase: (ancho, alto, fondo)
CLASES = dict(caseta=(4.0, 2.9, 2.4), doble=(7.6, 2.9, 2.4), remolque=(5.8, 3.0, 2.3), bus=(11.6, 3.15, 2.55), camion=(7.6, 3.4, 2.5), furgon=(5.2, 2.6, 2.05),
              contenedor=(6.06, 2.6, 2.44), contenedor_corto=(3.0, 2.6, 2.44), obra=(6.0, 2.75, 2.4), telon=(15.0, 6.0, .9), noria=(9.0, 1.6, 4.2), panel=(4.2, 3.2, .35), wc=(4.6, 2.35, 1.15), portada=(6.0, 5.6, .6), marquesina=(4.0, 2.3, 1.6), canas=(6.0, 3.0, 1.5), torre=(2.2, 4.8, 1.6), traviesas=(2.6, 2.2, 2.2),
              cobertizo=(3.6, 2.45, 2.4), chapa=(None, 2.5, .12), lona=(None, 2.5, .12), malla=(None, 2.1, .1), hoguera=(4.6, 4.0, 4.6), barra=(3.2, 1.12, .8), pales=(1.3, 1.15, 1.1), generador=(2.3, 1.45, 1.15),
              brezo=(4.0, 2.6, .95), gaviones=(5.0, 3.0, 1.1), barca=(6.2, 2.5, 2.3), jardinera=(2.6, 1.05, .9), mesas=(2.4, .76, 1.9))


def linea(clase, x0, z0, x1, z1):
    """Valla recta entre dos puntos."""
    return (clase, round((x0 + x1) / 2, 2), round((z0 + z1) / 2, 2), round(math.degrees(math.atan2(-(z1 - z0), x1 - x0)), 2), round(math.hypot(x1 - x0, z1 - z0), 2))


PIEZAS = [
    ('telon', 19.5, -28.5, 180.0), ('torre', 9.6, -31.0, 180.0), ('torre', 29.4, -31.0, 180.0), ('hoguera', 18.7, 39.2, 0.0), ('bus', -23.8, -28.2, -50.9),
    ('camion', -60.6, -100.4, 75.4), ('camion', 47.51, -99.99, -40.0), ('camion', -39.8, -98.2, 75.4), ('camion', -79.0, -97.4, 75.4), ('camion', -82.0, -87.6, 75.4),
    ('camion', -39.6, -83.6, 75.4), ('camion', 61.28, -80.61, -72.0), ('camion', -17.29, -76.84, 77.0), ('camion', -11.0, -76.2, 167.0), ('camion', -24.01, -70.38, 77.0),
    ('camion', 72.6, -63.4, 77.0), ('camion', 58.42, -62.02, 77.0), ('camion', -16.71, -55.27, -176.0), ('camion', 83.4, -50.6, 77.0), ('camion', -79.6, -38.4, 0.0),
    ('camion', 46.68, -34.25, -141.0), ('camion', 1.15, -28.55, -206.0), ('camion', -66.6, -24.4, 90.0), ('camion', -75.4, -9.6, 0.0), ('camion', 25.0, 4.2, 0.0),
    ('camion', -52.0, 37.4, 90.0), ('camion', -28.0, 37.4, 90.0), ('camion', 7.6, 38.2, 90.0), ('camion', 44.6, 39.7, 90.0), ('camion', -58.4, 42.0, 90.0),
    ('camion', 54.6, 43.4, 90.0), ('camion', 74.2, 43.4, 90.0), ('camion', 13.2, 53.4, 0.0), ('camion', 24.4, 63.6, 0.0), ('camion', 13.8, 91.2, 0.0),
    ('camion', 24.4, 102.0, 0.0), ('contenedor', 78.4, -105.5, 34.0), ('contenedor', -78.0, -105.4, -14.6), ('contenedor', 73.3, -99.4, -82.0), ('contenedor', 71.7, -91.9, 79.0),
    ('contenedor', 84.7, -86.8, -18.0), ('contenedor', -67, -69.0, -13.0), ('contenedor', -86.0, -21.2, 0.0), ('contenedor', 31.0, 39.6, 90.0), ('contenedor', 25.2, 50.6, 0.0),
    ('contenedor', -40.9, 120.3, 26.0), ('contenedor', 34.6, 128.2, -57.0), ('contenedor', -27.0, 133.7, 83.0), ('contenedor', -37.3, 138.9, -51.0), ('contenedor', 53.4, 138.9, 48.0),
    ('contenedor', 41.5, 142.6, -63.0), ('obra', 88.6, -97.0, -60.0), ('obra', -26, 120.5, 90.0), ('obra', 40, 125, 90.0), ('furgon', -36.5, -94.5, 75.4),
    ('furgon', -23.11, -92.96, 77.0), ('furgon', -91.0, -92.4, 75.4), ('furgon', 56.4, -90.84, -57.0), ('furgon', -25.0, -87.4, 165.4), ('furgon', -61.6, -86.2, 75.4),
    ('furgon', -69.7, -84.6, -14.6), ('furgon', -57.4, -81.8, -14.6), ('furgon', -34.5, -79.5, 165.4), ('furgon', -47.8, -79.4, -14.6), ('furgon', 57.5, -78.5, 77.0),
    ('furgon', 5.58, -75.1, -67.6), ('furgon', 17.07, -72.44, -67.6), ('furgon', -81.8, -69.8, -13.0), ('furgon', 1.06, -68.65, 41.6), ('furgon', 34.32, -68.46, -67.6),
    ('furgon', 65.41, -67.39, 77.0), ('furgon', 42.94, -66.47, -67.6), ('furgon', 15.43, -65.33, 41.6), ('furgon', 84.8, -64.2, 77.0), ('furgon', -74.7, -62.5, -4.0),
    ('furgon', 29.8, -62.01, 41.6), ('furgon', 41.3, -59.36, 41.6), ('furgon', 57.5, -47.5, 77.0), ('furgon', 69.6, -45.2, 77.0), ('furgon', -16.3, -44.52, -238.0),
    ('furgon', 54.95, -41.81, -126.0), ('furgon', 90.6, -39.6, -13.0), ('furgon', 34.57, -27.17, -160.0), ('furgon', -77.6, 15.6, 0.0), ('furgon', 12.2, 16.6, 0.0),
    ('furgon', 26.4, 24.6, 0.0), ('furgon', -80.8, 24.6, 10.0), ('furgon', -9.4, 36.4, 90.0), ('furgon', 66.0, 38.5, 90.0), ('furgon', 91.4, 39.5, 90.0),
    ('furgon', -42.6, 43.9, 90.0), ('furgon', -18.4, 44.2, 90.0), ('furgon', 13.2, 78.8, 0.0), ('furgon', 25.6, 87.4, 0.0), ('furgon', 25.4, 111.8, 0.0),
    ('furgon', -12.1, 119.4, 3.0), ('furgon', -43.6, 126.6, 82.0), ('furgon', -1.6, 129.1, -80.0), ('furgon', 74.4, 140.6, 19.0), ('furgon', -16.3, 145.1, 73.0),
    ('remolque', -57.6, -92.4, 75.4), ('remolque', 47.74, -78.86, -13.0, 5.8, 15), ('remolque', 9.67, -62.45, -13.0, 5.8, 14), ('remolque', 21.65, -52.14, 167.0, 5.8, 70), ('remolque', -1.5, -41.5, 62.0, 5.8, 3),
    ('remolque', 41.5, -41.5, -62.0, 5.8, 10), ('doble', 35.62, -102.28, 156.0), ('doble', -49.6, -102.2, -14.6, 7.6, 51), ('doble', -32.8, -91.2, 75.4, 7.6, 44), ('doble', -19.92, -85.45, -103.0, 7.6, 9),
    ('doble', 31.76, -82.55, -13.0, 7.6, 1), ('doble', 59.56, -71.41, 77.0, 7.6, 30), ('doble', 0.41, -64.59, -13.0, 7.6, 7), ('doble', 18.92, -60.32, -13.0, 7.6, 21), ('doble', -5.24, -58.35, 167.0, 7.6, 49),
    ('doble', 35.98, -56.38, -13.0, 7.6, 35), ('doble', 76.4, -54.4, 77.0, 7.6, 23), ('doble', 12.3, -54.3, 167.0, 7.6, 63), ('doble', 61.69, -53.06, -103.0, 7.6, 16), ('doble', 31.01, -49.98, 167.0, 7.6, 84),
    ('doble', 13.4, 66.4, 180.0, 7.6, 37), ('doble', 12.8, 104.4, 180.0, 7.6, 58), ('caseta', 40.33, -80.57, -13.0, 4.0, 8), ('caseta', -29.4, -75.2, 75.4, 4.0, 72), ('caseta', -7.87, -66.5, -13.0, 4.0, 0),
    ('caseta', 28.18, -58.18, -13.0, 4.0, 28), ('caseta', 3.53, -56.33, 167.0, 4.0, 56), ('caseta', 44.36, -54.44, -13.0, 4.0, 42), ('caseta', 89.6, -54.2, 77.0, 4.0, 37), ('caseta', 39.58, -48.0, 167.0, 4.0, 91),
    ('caseta', -70.0, -36.0, 180.0, 4.0, 9), ('caseta', 24.6, -11.4, -90.0, 4.0, 2), ('caseta', 14.6, -4.0, 90.0, 4.0, 9), ('caseta', 14.4, 11.6, 90.0, 4.0, 16), ('caseta', 24.2, 14.6, -90.0, 4.0, 23),
    ('caseta', 22.6, 75.6, 0.0, 4.0, 44), ('caseta', 12.0, 117.0, 95.0, 4.0, 65), ('caseta', -69.0, 127.5, 339.0), ('barca', 5.1, 120.8, 26.0), ('barca', -21.7, 127.9, -72.0),
    ('barca', 15.5, 128.3, -81.0), ('barca', 81.4, 128.5, 29.0), ('barca', 71.9, 132.3, -88.0), ('barca', 42.0, 132.9, 89.0), ('barca', 60.1, 134.3, 31.0),
    ('barca', -15.8, 135.6, -39.0), ('barca', 17.6, 139.1, -55.0), ('traviesas', 78.6, -80.4, 20.0), ('traviesas', -32, 142.4, 90.0), ('traviesas', 52, 146.5, 90.0),
    ('gaviones', -63.2, 111.8, 50.0, 5.0), ('gaviones', -57.2, 117.3, -18.0, 8.0), ('noria', 38.82, -93.13, -13.0), ('portada', -15.08, -64.63, 77.0), ('portada', 48.26, -50.0, 77.0),
    ('marquesina', -85.4, -31.2, 0.0), ('marquesina', -73.8, -30.6, 0.0), ('marquesina', -84.6, -6.4, 0.0), ('canas', -67.0, 60.0, -13.0), ('canas', -70.5, 66.5, -8.0),
    ('canas', -78.0, 68.0, 20.0), ('canas', -71.0, 72.5, -15.0), ('canas', -86.0, 74.0, 0.0), ('canas', -64.4, 76.0, 12.0), ('canas', -76.5, 83.5, -9.0),
    ('canas', -80.0, 88.6, 5.0), ('canas', -84.0, 101.0, 10.0), ('canas', -69.0, 102.4, 16.0), ('canas', -92.0, 104.4, 0.0), ('canas', -76.5, 106.0, -20.0),
    ('panel', 37.5, -109.4, 85.0), ('panel', -30.5, -38.5, 145.0), ('panel', 35.0, -22.6, 83.0), ('panel', 14.6, -17.4, 90.0), ('wc', 46.5, -95.5, 77.0),
    ('wc', -1.5, -53.0, 77.0), ('cobertizo', 55.6, -2.1, 52.0), ('cobertizo', 62.5, 103.3, -73.0), ('brezo', 81.5, -20.9, 1.0), ('brezo', -49.1, -5.4, 7.0),
    ('brezo', -54.2, -4.9, -59.0), ('brezo', 32.4, -1.6, -81.0), ('brezo', 85.1, -1.5, -18.0), ('brezo', -68.1, 6.6, -59.0), ('brezo', 67.3, 6.9, -73.0),
    ('brezo', -31.7, 8.1, -54.0), ('brezo', -15.1, 8.8, 61.0), ('brezo', -7.2, 15.9, -58.0), ('brezo', 39.6, 19.7, 4.0), ('brezo', 32.0, 23.0, 80.0),
    ('brezo', 39.3, 29.0, -57.0), ('brezo', -80.9, 34.2, 0.0), ('brezo', 86.2, 78.1, 66.0), ('brezo', 4.0, 78.7, -75.0), ('brezo', -27.7, 85.5, 87.0),
    ('brezo', 80.5, 87.6, -5.0), ('brezo', -12.4, 95.2, -47.0), ('brezo', 88.2, 101.5, 0.0), ('brezo', 75.0, 104.7, 81.0), ('brezo', -43.6, 105.1, 31.0),
    ('brezo', 52.2, 124.3, -19.0), ('chapa', 81, -113, 40.0, 20), ('chapa', -30.7, -101.9, -100.5, 5.5), ('chapa', 66, -100, 40.0, 14), ('chapa', 61.2, -94.8, -25.0, 1.5),
    ('chapa', 65.6, -87, -72.0, 9.5), ('chapa', -73.2, -78.5, -12.2, 6.6), ('chapa', 68.4, -75.5, -85.0, 5.5), ('chapa', 74, -71.4, -14.0, 8.6), ('chapa', -29.8, -68.3, -69.1, 4.5),
    ('chapa', 88, -68, -14.0, 12.5), ('chapa', -37, -67.6, -90.0, 1.6), ('chapa', 62.3, -43.2, -76.5, 2.6), ('chapa', -89.8, -36, 0.0, 4.5), ('chapa', -63.8, -36, 0.0, 3.1),
    ('chapa', -85.1, 45.9, -5.4, 10.65), ('chapa', -72.05, 46.4, 0.0, 15.5), ('chapa', -56.0, 46.4, 0.0, 8.0), ('chapa', -62.0, 49.4, 0.0, 7.2), ('chapa', -54.9, 56.3, -104.5, 20.03),
    ('chapa', -57.9, 80.95, -91.9, 29.92), ('chapa', -57.5, 106.65, -81.8, 15.46), ('chapa', -57.25, 126.55, 87.1, 13.92), ('chapa', -80.45, 132.5, -2.4, 37.73), ('chapa', 6.5, 132.7, 0.0, 8.0),
    ('chapa', 19.0, 132.7, 0.0, 10.8), ('chapa', 32.0, 132.7, 0.0, 9.2), ('lona', 12.0, 30.4, 0.0, 5.0), ('lona', 34.0, 31.7, -72.0, 3.0),
    # coberturas bajas
    ('jardinera', 40.0, -14.0, 0), ('jardinera', 47.0, -12.0, 80), ('jardinera', 59.1, -0.6, 10), ('jardinera', 37.0, -1.0, 85), ('jardinera', 44.0, 12.0, 90), ('jardinera', 44.0, 24.0, 0),
    ('jardinera', 62.0, 8.0, 90), ('jardinera', 70.0, 10.0, 0), ('jardinera', 76.0, 14.0, 90), ('jardinera', 84.4, -23.9, 80), ('jardinera', 80.0, -4.0, 10), ('jardinera', 61.8, 18.5, 0),
    ('jardinera', 81.8, 24.2, 90), ('jardinera', 86.0, -12.0, 70), ('jardinera', 37.2, 31.3, 0), ('jardinera', -20.0, 14.0, 0), ('jardinera', -2.0, 16.0, 0), ('jardinera', -27.1, 10.6, 20),
    ('jardinera', -39.6, 13.3, 40), ('jardinera', -45.0, 17.7, 45), ('pales', 22.2, -23.6, 0), ('barra', 17.0, -22.4, 0), ('pales', 18.6, -9.6, 0), ('pales', 14.2, 33.6, 0),
    ('pales', 22.0, 59.0, 0), ('barra', 17.6, 74.3, 0), ('pales', 17.6, 82.6, 0), ('barra', 17.5, 101.3, 0), ('pales', -20.0, 38.0, 0), ('pales', -34.0, 40.0, 0),
    ('pales', -7.6, 40.5, 90), ('pales', 48.0, 41.0, 0), ('pales', 68.8, 40.5, 90), ('pales', 88.6, 38.4, 0), ('pales', -70.0, 20.0, 30), ('pales', -78.0, 0.0, 60),
    ('mesas', 13.2, -39.6, 24), ('mesas', 19.5, -41.0, 0), ('mesas', 25.8, -39.6, -24), ('mesas', 9.4, -44.4, 22), ('mesas', 16.2, -46.0, 6), ('mesas', 22.8, -46.0, -6),
    ('mesas', 29.6, -44.4, -22), ('generador', 6.1, -31.5, 0), ('generador', 44.8, -86.8, -13), ('generador', -40.0, 128.0, 30), ('generador', 30.5, -94.0, 77),
]
COCHES = [
    (-88.9, -65.5, 90), (-88.9, -62.7, 90), (-88.9, -57.1, 90), (-88.9, -54.3, 90), (-88.9, -48.7, 90), (-88.9, -45.9, 90), (-77.4, -56.2, -90), (-77.4, -53.4, -90),
    (-77.4, -45.0, -90), (-77.4, -42.2, -90), (-88.9, -14.6, 90), (-88.9, -11.8, 90), (-79.0, -20.4, -90), (-79.0, -17.6, -90), (24.6, -1.6, 0), (24.0, 29.6, 0),
    (13.6, 61.6, 180), (-27.0, 44.2, 90),
]
SALIDAS = dict(
    A=[(-36.1, -130.1), (-17.0, -109.6), (19.9, -118.1), (49.9, -106.1), (70.9, -96.4), (83.9, -80.1), (-46.1, -91.1), (-62.4, -103.1), (-85.1, -60.1), (-75.9, -98.1), (83.9, -104.1), (77.9, -68.1)],
    B=[(-50.6, 63.9), (-40.1, 55.9), (-24.1, 61.9), (-6.1, 63.9), (51.9, 69.9), (65.9, 69.9), (83.9, 71.9), (80.9, 13.9), (-44.1, 27.9), (43.9, 25.9), (-75.9, 85.9), (5.9, 123.9)],
    FFA=[(-76.1, 85.6), (-51.0, -98.0), (-74.0, -16.0), (-48.6, -61.4), (-74.1, 35.9), (-45.1, 107.9), (-22.1, -5.1), (-20.1, 59.9), (19.9, -105.1), (19.4, 5.9), (18.4, 115.4), (49.9, -8.1), (52.9, 103.9), (79.9, -88.4), (84.1, 43.4), (77.9, 74.9)]
)
CIERRES = [
    ('lona', 11.9, -127.3, 0.0, 5.0), ('lona', 25.55, -127.3, 0.0, 16.9), ('camion', 23.5, -130.6, 4.0), ('lona', 60.4, -104.7, -84.4, 16.28), ('camion', 65.5, -104.5, 80.0),
    ('chapa', 97.0, -95.85, -90.0, 59.3), ('chapa', 72.6, -105.05, 39.4, 3.62), ('chapa', 90.25, -120.15, 40.4, 3.55), ('lona', 94.2, -49.8, -90.0, 31.0), ('camion', 98.2, -57, 90.0),
    ('furgon', 97.8, -45, 88.0), ('lona', 94.7, 41.9, -90.0, 10.8), ('camion', 98.4, 41.6, 90.0), ('chapa', 93.2, 136.45, -90.0, 23.9), ('malla', 14.5, 148.7, 0.0, 157.0),
    ('chapa', -64.2, 140.95, -90.0, 14.9), ('lona', -100.2, -95.7, -90.0, 35.0), ('lona', -96.3, -75.0, -37.1, 9.28), ('camion', -103.8, -98, 90.0), ('furgon', -103.4, -86, 92.0),
    ('chapa', -56.0, -121.95, 90.0, 8.1), ('chapa', -56.0, -137.3, 90.0, 9.0), ('chapa', -20.8, -142.0, 0.0, 25.6),
]
# alumbrado provisional: charcos de luz en calles y patios para poder jugar y juzgar la noche; el barranco se queda en penumbra. (tipo, x, z, rumbo del brazo)
FAROLAS = [('isla', 11.6, -11.0, 1.57), ('isla', 26.8, 2.0, -1.57), ('isla', 11.6, 15.0, 1.57), ('isla', 26.6, 27.0, -1.57), ('isla', 11.4, 57.0, 1.57),
           ('isla', 26.0, 68.0, -1.57), ('isla', 11.0, 86.0, 1.57), ('isla', 25.1, 100.0, -1.57), ('isla', 11.0, 111.0, 1.57), ('isla', -68.0, 45.5, 3.14),
           ('isla', -46.0, 34.8, 0.0), ('isla', -14.0, 45.5, 3.14), ('isla', 40.0, 34.6, 0.0), ('isla', 60.0, 46.6, 3.14), ('isla', 78.0, 34.8, 0.0),
           ('isla', -27.0, -23.0, -2.45), ('isla', -44.0, -9.0, -2.47), ('isla', -60.0, 5.0, -2.47), ('isla', -82.0, -99.0, 0.0), ('isla', -54.0, -80.0, 3.14),
           ('isla', -34.0, -104.0, 0.46), ('isla', -89.0, -60.0, 1.57), ('isla', -89.0, -34.0, 1.57), ('isla', -66.0, -8.0, -1.77), ('isla', 71.5, -44.0, 3.08),
           ('isla', 86.0, -62.0, -0.24), ('isla', 80.0, -104.0, 0.0), ('isla', 50.0, -104.0, -0.79), ('disco', -14.0, 8.0, 0), ('disco', -30.5, 24.0, 0),
           ('disco', 46.0, -10.0, 0), ('disco', 42.0, 20.0, 0), ('disco', 72.0, 8.0, 0), ('disco', -20.0, 56.0, 0), ('disco', -32.0, 84.0, 0),
           ('disco', -15.5, 103.0, 0), ('disco', 70.0, 66.0, 0), ('disco', 74.0, 96.5, 0), ('disco', 36.0, 116.0, 0), ('isla', -30.0, 126.0, 0.0),
           ('isla', 4.0, 126.0, 0.0), ('isla', 44.0, 125.0, 0.0), ('isla', 78.0, 126.0, 0.0), ('isla', -72.6, 45.4, 0.0), ('disco', 90.3, 57.6, 0), ('disco', 84.6, -14.0, 0), ('disco', 82.4, 26.6, 0), ('disco', -78.0, -22.6, 0), ('disco', -80.4, -60.0, 0)]
MEDIO = -10.0                                                   # z donde se encuentran los equipos: hacia ahí miran al salir
# separación entre coberturas por cajas (x0, z0, x1, z1, metros); manda la primera que contiene el punto
REPARTO = [
    (29.2, -62, 100, 37, 2.7), (29.2, 37, 100, 150, 4.2), (29.2, -142, 100, -62, 5.2), (-100, -62, -20, 34, 7.0), (-20, -24, 9.6, 34, 5.0),
    (9.6, -20, 29.2, 34, 6.5), (-20, -110, 29.2, -24, 6.5), (-100, -142, 29.2, -62, 7.0), (-100, 34, 29.2, 50, 7.0), (-100, 50, 29.2, 150, 7.0),
]
BALANZA = [
    (-30, -62, 62, 34, 0.5, 2.0),
]

FERIA = ('#a8483e', '#3a6476', '#cfa25a', '#4a7a62', '#b9714f', '#75506b', '#e0d6c0')
CAJAS = ('#3f627f', '#96503f', '#4d7259', '#8d8f8c', '#b08a4a')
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
    for m0, m1, cara in ((-u + .66, -u + .70, 'r'), (u - .70, u - .66, 'l')):                               # paredes y techo por dentro: sin ellos se veía hueco
        B.box_frame(MM, fr, m0, m1, y + .72, h + d - .45, w - .62, w - .04, K.pint('#c9cdce'), 'lm', cara)
    B.box_frame(MM, fr, -u + .7, u - .7, h + d - .45, h + d - .43, w - .62, w - .04, K.pint('#d9dcdb'), 'lm', 'b')
    for k in range(5):                                                                                      # baldas del fondo con género
        x = -u + 1.1 + (L - 2.2) * k / 4
        B.box_frame('flat', fr, x - .2, x + .2, y + 1.12, y + 1.34 + .06 * ((k + i) % 3), w - .59, w - .44, K.liso(FERIA[(k + i) % 6], .55), 'vc', 'frlt')
    B.box_frame(MM, fr, -u + .75, u - .75, y + 1.08, y + 1.12, w - .6, w - .4, K.pint('#9a9d9e'), 'vc', 'ftb')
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
        P = [(A[0], ya - .25, A[1]), (E[0], ye - .25, E[1]), (E[0], ye + h, E[1]), (A[0], ya + h, A[1])]
        if clase == 'chapa':
            col, mat = K.pint('#a9aeab' if (k + i) % 5 else '#8fa3a8'), 'louver'
        else:
            col, mat = K.tela(('#1f5f7a', '#e6dcc6', '#b5392f', '#e6dcc6')[(k + i) % 4]), 'mp_lona'
        e = (s * .012, c * .012)
        B.quad_uv(mat, [(p[0] + e[0], p[1], p[2] + e[1]) for p in P], U, col, 'lm')
        B.quad_uv(mat, [(p[0] - e[0], p[1], p[2] - e[1]) for p in P[::-1]], U[::-1], col, 'lm')
        b.col_tris(B, [(p[0], p[1] + (-.1 if j < 2 else 0), p[2]) for j, p in enumerate(P)], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'metal', True, clase == 'lona')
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
    B.box_frame('mp_lona', fr, -u + .2, u - .2, .1, d + h - .3, -.03, .03, negro, 'lm', 'f')
    m = 11                                                                                                # por detrás, que es lo que se ve subiendo del mar: lona a franjas con el letrero
    for k in range(m):
        x0 = -u + .2 + (L - .4) * k / m
        B.box_frame('mp_lona', fr, x0, x0 + (L - .4) / m, .1, d + h - .3, -.03, .03, K.tela('#8f3b2f' if k % 2 else '#d9cdb0', .9), 'lm', 'k')
    tras = b.Frame(tuple(fr.p(0, 0, -.45)), tuple(-q for q in fr.U), fr.V, tuple(-q for q in fr.W))
    B.box_frame(MM, tras, -4.6, 4.6, d + 3.55, d + 5.0, .0, .06, K.pint('#22364a'), 'lm', 'frlktb')
    K.letras(B, 'REVETLLA', K.sub(tras, -3.75, d + 3.86, .06), .84, .05, '#f0e3bf', 'gotica', .01, ancho=7.5)
    _bombillas(B, ctx, tras, -4.6, 4.6, d + 5.06, .03, 18, .6)
    _bombillas(B, ctx, tras, -4.6, 4.6, d + 3.49, .03, 18, .6)
    for k, (x, a1, h1, e1) in enumerate(((-5.9, 1.2, 1.15, .9), (-4.55, 1.2, .75, .9), (5.2, 1.6, 1.15, .9))):  # baúles del equipo, y cables hasta el generador
        B.box_frame('plastic', tras, x - a1 / 2, x + a1 / 2, .12, d + h1, .35, .35 + e1, (.05, .05, .055, .6), 'lm', 'frlkt')
        for v in (.14, d + h1 - .05):
            B.box_frame('iron', tras, x - a1 / 2 - .01, x + a1 / 2 + .01, v, v + .05, .34, .36 + e1, (.5, .51, .52, .4), 'vc', 'frlkt')
        _choca(B, tras, a1, d + h1, e1, a + math.pi, 'metal', True, u=x, w=.35 + e1 / 2)
        q = tras.p(x, 0, .35 + e1 + .5)
        ctx.cobertura(q[0], q[2], tras.W[0], tras.W[2], h1)
    for x0, x1, w1 in ((-4.0, 4.4, .75), (-2.4, 5.0, 1.0)):
        K.tubo(B, tras, [(x0, d + .3, .2), (x0 + .1, .16, .4), ((x0 + x1) / 2, .15, w1), (x1, .16, .5)], .022, (.03, .03, .03, .6), 5, 'plastic')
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
        F.foco(ctx, tuple(tras.p(0, d + 6.2, 2.6)), (-tras.W[0] * .55, -1, -tras.W[2] * .55), 3600, 2900, 120)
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


def _muneco(B, ctx, fr, v, i):
    """Muñeco de trapo en lo alto de la hoguera, con su palo y su banderola; dos focos cálidos lo señalan de lejos."""
    palo, tela, saco = (.55, .42, .30, 1), K.tela('#b5392f'), K.tela('#cbb68a')
    K.tubo(B, fr, [(0, v - .8, -.12), (0, v + 2.5, -.12)], .045, palo, 6, 'mp_madera')
    B.box_frame('mp_lona', fr, -.24, .24, v + .55, v + 1.2, -.13, .15, tela, 'vc', 'frlktb')                 # cuerpo
    for s in (1, -1):
        B.box_frame('mp_lona', fr, s * .13 - .10, s * .13 + .10, v - .15, v + .56, -.09, .11, K.tela('#2f4a63'), 'vc', 'frlkb')
        K.tubo(B, fr, [(s * .22, v + 1.1, 0), (s * .62, v + 1.0, .04), (s * .95, v + 1.22, .08)], .075, tela, 7, 'mp_lona')
    K.cil(B, fr, 0, v + 1.2, .0, .17, .34, saco, 9, 'v', 'mp_lona', tapas=(True, True))
    K.cil(B, fr, 0, v + 1.52, .0, .30, .03, (.75, .6, .38, 1), 10, 'v', 'mp_madera', tapas=(True, True))
    K.cil(B, fr, 0, v + 1.55, .0, .16, .17, (.75, .6, .38, 1), 9, 'v', 'mp_madera', tapas=(False, True))
    P = [(.02, v + 2.45, -.12), (.02, v + 1.95, -.12), (1.05, v + 2.1, -.02), (.75, v + 2.22, -.05), (1.1, v + 2.36, -.02)]
    Q = [fr.p(*p) for p in P]
    for o in ((0, 1, 2, 3), (0, 3, 4)):
        for g in (o, o[::-1]):
            B.poly('mp_lona', [Q[k] for k in g], K.tela('#d9a441'), 'vc', frame=fr)
    if ctx.noche:
        import fotometria as F
        for t in (.9, 3.6):
            q = fr.p(6.2 * math.cos(t), 5.4, 6.2 * math.sin(t))
            F.foco(ctx, tuple(q), (-math.cos(t) * fr.U[0] - math.sin(t) * fr.W[0], -.42, -math.cos(t) * fr.U[2] - math.sin(t) * fr.W[2]), 5200, 2300, 74)
            K.tubo(B, fr, [(6.35 * math.cos(t), -.1, 6.35 * math.sin(t)), (6.35 * math.cos(t), 5.45, 6.35 * math.sin(t))], .05, (.4, .41, .42, .5), 6, 'iron')
            B.obox('emit', tuple(q), (.26, .20, .26), t, (1.0, .66, .30, .9), 'nb', 'frlkb')


def _hoguera(B, ctx, fr, d, L, h, f, a, i):
    """La hoguera de San Juan sin encender, en mitad del cruce: muebles viejos, palés y ramas en pila, con su muñeco arriba. Es el objetivo central del mapa."""
    r = b.azar('hoguera', i)
    R = L / 2
    for k, (q, v0, v1) in enumerate(((1.0, 0, d + 1.0), (.88, d + 1.0, d + 1.95), (.70, d + 1.95, d + 2.85), (.46, d + 2.85, d + h))):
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
    q = fr.p(0, d + 1.0, 0)                                                                              # no se escala: desde lo alto se dominaba el cruce
    B.collider_obox([q[0], q[1], q[2]], [R * 1.45, 5.0, R * 1.45], a, 'wood')
    _muneco(B, ctx, fr, d + h, i)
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


# ------------------------------------------------------------------------------------------------ noria, portadas de luces, marquesina y cañas
def _noria(B, ctx, fr, d, L, h, f, a, i):
    """Noria pequeña de feria, de trece metros: el hito que se ve desde media plaza. Quieta, con las luces puestas."""
    blanco, hierro, eje, R = K.pint('#e9e4d6'), (.46, .47, .48, .45), d + 7.6, 5.7
    u, w = L / 2, f / 2
    for k in range(9):                                                                                   # friso de la plataforma, a paños de color
        x0 = -u + L * k / 9
        for g in 'fk':
            B.box_frame(MM, fr, x0, x0 + L / 9, 0, d + h, -w, w, K.pint(FERIA[k % 6] if k % 2 else '#e6dcc6'), 'lm', g)
    B.box_frame(MM, fr, -u, u, 0, d + h, -w, w, blanco, 'lm', 'rl')
    B.box_frame('mp_madera', fr, -u, u, d + h - .3, d + h - .24, -w + .05, w - .05, (.55, .47, .38, 1), 'lm', 't')
    _bombillas(B, ctx, fr, -u + .2, u - .2, d + h + .06, w - .04, 16, .6)
    _bombillas(B, ctx, fr, -u + .2, u - .2, d + h + .06, -w + .04, 16, .6)
    n = 20
    for s in (.72, -.72):
        for r in (R, R * .62):
            P = [(r * math.cos(math.tau * k / n), eje + r * math.sin(math.tau * k / n), s) for k in range(n + 1)]
            K.tubo(B, fr, P, .05 if r == R else .035, blanco, 5, MM)
        for k in range(10):
            t = math.tau * (k + .5) / 10
            K.tubo(B, fr, [(.2 * math.cos(t), eje + .2 * math.sin(t), s), (R * math.cos(t), eje + R * math.sin(t), s)], .035, blanco, 4, MM)
            for m in range(1, 7):                                                                        # bombillas de los radios y de la llanta
                q = fr.p(R * m / 6.4 * math.cos(t), eje + R * m / 6.4 * math.sin(t), s * 1.09)
                B.obox('emit' if ctx.noche else 'flat', q, (.11, .11, .11), a, ((1.0, .30, .16, .8) if k % 2 else (1.0, .78, .38, .8)) if ctx.noche else (.9, .85, .7, .4), 'nb' if ctx.noche else 'vc', 'frlktb')
        for k in range(n * 2):
            t = math.tau * k / n / 2
            q = fr.p((R + .06) * math.cos(t), eje + (R + .06) * math.sin(t), s * 1.09)
            B.obox('emit' if ctx.noche else 'flat', q, (.11, .11, .11), a, (1.0, .80, .42, .9) if ctx.noche else (.9, .85, .7, .4), 'nb' if ctx.noche else 'vc', 'frlktb')
        for g in (-1, 1):                                                                                # patas en A
            K.tubo(B, fr, [(g * 3.3, d + .2, s * 2.2), (0, eje, s * 1.5)], .11, K.pint('#3a6476'), 7, MM)
        K.tubo(B, fr, [(-1.75, d + 3.6, s * 1.86), (1.75, d + 3.6, s * 1.86)], .06, K.pint('#3a6476'), 5, MM)
    K.cil(B, fr, 0, eje, -1.6, .22, 3.2, K.pint('#a8483e'), 10, 'w', MM, tapas=(True, True))
    for k in range(10):                                                                                  # cestas
        t = math.tau * (k + .5) / 10
        x, y = R * math.cos(t), eje + R * math.sin(t)
        col = K.pint(FERIA[k % 6])
        B.box_frame(MM, fr, x - .52, x + .52, y - 1.45, y - .85, -.5, .5, col, 'vc', 'frlkb')
        B.box_frame(MM, fr, x - .46, x + .46, y - 1.3, y - .85, -.44, .44, K.oscuro(col, .5), 'vc', 't')
        B.box_frame('mp_lona', fr, x - .62, x + .62, y - .08, y + .04, -.6, .6, K.tela('#efe6d2' if k % 2 else '#b5392f'), 'vc', 'frlktb')
        for g in (-.46, .46):
            K.tubo(B, fr, [(x + g, y - .9, 0), (x + g, y - .02, 0)], .025, hierro, 4, 'iron')
        K.tubo(B, fr, [(x, y, -.75), (x, y, .75)], .03, hierro, 4, 'iron')
    _choca(B, fr, L, d + h, f, a, 'metal', True)
    _choca(B, fr, L, 5.5, f, a, 'metal', v=d + h)                                                         # no se sube
    _cubre(ctx, fr, L, f, 1.6)
    if ctx.noche:
        for s in (1, -1):
            q = fr.p(0, eje, s * 2.4)
            ctx.luz(*q, color=(1.0, .70, .38), intensidad=95, radio=20)
        q = fr.p(0, d + 2.4, w + 1.2)
        ctx.luz(*q, color=(1.0, .62, .32), intensidad=40, radio=11)


def _portada(B, ctx, fr, d, L, h, f, a, i):
    """Portada de bombillas a la entrada de una calle de la feria: dos torres de celosía y el arco. Se pasa por debajo."""
    hierro = (.46, .47, .48, .45)
    for s in (-1, 1):
        x = s * 2.75
        for p in ((-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2)):
            K.tubo(B, fr, [(x + p[0], -.1, p[1]), (x + p[0], 4.4 + d, p[1])], .03, hierro, 4, 'iron')
        for k in range(6):
            v0, v1 = d + .2 + .7 * k, d + .9 + .7 * k
            K.tubo(B, fr, [(x - .2, v0, .2), (x + .2, v1, .2)], .018, hierro, 3, 'iron')
            K.tubo(B, fr, [(x + .2, v0, -.2), (x - .2, v1, -.2)], .018, hierro, 3, 'iron')
        B.box_frame('mp_lona', fr, x - .24, x + .24, d + .1, d + 2.2, -.24, .24, K.tela('#b5392f' if s > 0 else '#d9cdb0'), 'vc', 'frlk')
        _choca(B, fr, .5, d + 4.4, .5, a, 'metal', True, u=x)
    n = 12
    arco = lambda r0: [(2.75 * -math.cos(math.pi * k / n) * r0, d + 4.4 + 1.25 * math.sin(math.pi * k / n) * r0, 0) for k in range(n + 1)]  # noqa: E731
    A, C = arco(1.0), arco(.80)
    for s in (.14, -.14):
        K.tubo(B, fr, [(x, y, s) for x, y, _ in A], .035, hierro, 4, 'iron')
        K.tubo(B, fr, [(x, y, s) for x, y, _ in C], .03, hierro, 4, 'iron')
    for p, q in zip(A, C):
        K.tubo(B, fr, [(p[0], p[1], .14), (q[0], q[1], -.14)], .018, hierro, 3, 'iron')
    for P, cols in ((A, ((1.0, .80, .42, .9), (1.0, .30, .16, .8))), (C, ((1.0, .30, .16, .8), (1.0, .80, .42, .9)))):
        for k in range(n * 2 + 1):
            p, q = P[min(n - 1, k // 2)], P[min(n, k // 2 + 1)]
            t = (k % 2) * .5 if k < n * 2 else 1.0
            o = [p[j] + (q[j] - p[j]) * t for j in range(3)]
            for s in (.2, -.2):
                B.obox('emit' if ctx.noche else 'flat', fr.p(o[0], o[1], s), (.10, .10, .10), a, cols[k % 2] if ctx.noche else (.9, .85, .7, .4), 'nb' if ctx.noche else 'vc', 'frlktb')
    if ctx.noche:
        ctx.luz(*fr.p(0, d + 4.4, 0), color=(1.0, .68, .36), intensidad=42, radio=12)


def _panel(B, ctx, fr, d, L, h, f, a, i):
    """Cartelera de la fiesta sobre dos postes, ciega hasta el suelo: programa por delante y carteles sueltos por detrás."""
    u, col = L / 2, K.pint('#6d7377')
    for s in (-1, 1):
        B.box_frame(MM, fr, s * (u - .08) - .06, s * (u - .08) + .06, 0, d + h, -.06, .06, col, 'vc', 'frlkt')
        B.box_frame('mp_hormigon', fr, s * (u - .08) - .28, s * (u - .08) + .28, 0, d + .18, -.45, .45, (1.25, 1.2, 1.1, 1), 'vc', 'frlkt')
        _choca(B, fr, .56, d + .18, .9, a, 'concrete', u=s * (u - .08))
    B.box_frame('mp_madera', fr, -u + .02, u - .02, d + .10, d + h - .08, -.04, .04, (1.5, 1.35, 1.1, 1), 'lm', 'frlkt')
    t = b.Frame(fr.O, tuple(-v for v in fr.U), fr.V, tuple(-v for v in fr.W))
    B.box_frame(MM, fr, -u + .14, u - .14, d + 2.45, d + h - .16, .04, .055, K.pint('#24476b'), 'vc', 'f')
    K.letras(B, 'NIT DE SANT JOAN', fr.sub(-1.60, d + 2.62, .055), .30, .02, '#f4e6c4', 'gotica', .004, ancho=3.2)
    for q, us in ((fr, (-1.35, 0.0, 1.35)), (t, (-.9, .75))):
        for k, x in enumerate(us):
            K.calca(B, 'revetlla' if (k + i) % 3 else 'revetlla_rota', q, x, d + 1.55, .045, 1.05, 1.42, giro=.02 * ((k * 7 + i) % 5 - 2))
    _choca(B, fr, L, d + h, .12, a, 'wood')
    if ctx.noche:
        for x in (-1.1, 1.1):
            K.tubo(B, fr, [(x, d + h - .1, 0), (x, d + h + .18, .28), (x, d + h + .12, .52)], .018, col, 5, 'iron')
            B.box_frame('emit', fr, x - .14, x + .14, d + h + .08, d + h + .10, .44, .60, (1.0, .78, .48, .8), 'nb', 'fb')
        q = fr.p(0, d + h + .02, .75)
        ctx.luz(q[0], q[1], q[2], color=(1.0, .74, .42), intensidad=16, radio=6)
    _cubre(ctx, fr, L, f, 2.2, 'fk')


def _wc(B, ctx, fr, d, L, h, f, a, i):
    """Fila de cuatro cabinas de obra: cuerpo de plástico, puerta con cerradura y rejilla, y el techo blanco traslúcido."""
    n = 4
    for k in range(n):
        x, c = -L / 2 + L * (k + .5) / n, ('#2f6fa3', '#2f6fa3', '#3f8f6a')[(k + i) % 3]
        g = fr.sub(x, 0, .05 * ((k * 3 + i) % 3 - 1))
        r, s = L / n / 2 - .03, f / 2 - .04
        B.box_frame('plastic', g, -r, r, d + .08, d + h - .22, -s, s, K.liso(c, .5), 'vc', 'frlk')
        B.box_frame('plastic', g, -r - .02, r + .02, d + h - .22, d + h - .10, -s - .02, s + .02, K.liso('#dfe6e8', .5), 'vc', 'frlktb')
        B.box_frame('plastic', g, -r + .1, r - .1, d + h - .10, d + h, -s + .1, s - .1, K.liso('#eef2f2', .5), 'vc', 'frlkt')
        B.box_frame('plastic', g, -r + .09, r - .09, d + .14, d + h - .32, s, s + .025, K.liso('#e4e9ea', .5), 'vc', 'frlkt')
        B.box_frame('flat', g, r - .24, r - .16, d + 1.0, d + 1.14, s + .025, s + .04, K.liso('#b5392f' if (k + i) % 3 else '#3f8f4a', .4), 'vc', 'flr')
        for v in (.30, 1.86):
            B.box_frame('flat', g, -r + .2, r - .2, d + v, d + v + .10, s + .025, s + .03, K.liso('#59626a', .6), 'vc', 'f')
        B.box_frame('plastic', g, -r, r, 0, d + .08, -s, s, K.liso('#3a4046', .7), 'vc', 'frlk')
    _choca(B, fr, L, d + h, f, a, 'metal')
    _cubre(ctx, fr, L, f, 2.2, 'fk')


def _marquesina(B, ctx, fr, d, L, h, f, a, i):
    """Marquesina de los carros de la compra: trasera y costados de chapa, techo curvo y dos filas de carros encajados."""
    u, w, gris = L / 2, f / 2, K.pint('#7d8286')
    B.box_frame('louver', fr, -u, u, .1, d + h - .25, -w, -w + .04, K.pint('#c8643b'), 'lm', 'fk')
    for s in (-1, 1):
        B.box_frame('louver', fr, s * (u - .02) - .02, s * (u - .02) + .02, .1, d + h - .25, -w, -w + .9, K.pint('#e6dcc6'), 'lm', 'rl')
        for g in (-w + .03, w - .06):
            B.box_frame(MM, fr, s * u - .04, s * u + .04, 0, d + h - .1, g - .04, g + .04, gris, 'vc', 'frlk')
    n = 5
    for k in range(n):                                                                                   # techo curvo
        P = lambda t: (-w - .15 + (f + .5) * t, d + h - .22 + .24 * math.sin(math.pi * (.15 + .75 * t)))  # noqa: E731
        (z0, y0), (z1, y1) = P(k / n), P((k + 1) / n)
        q = [fr.p(-u - .1, y0, z0), fr.p(-u - .1, y1, z1), fr.p(u + .1, y1, z1), fr.p(u + .1, y0, z0)]
        U = [(0, z0), (0, z1), (L, z1), (L, z0)]
        B.quad_uv(MM, q, U, K.pint('#dfe3e2'), 'lm')
        B.quad_uv(MM, [(p[0], p[1] - .03, p[2]) for p in q[::-1]], U[::-1], gris, 'vc')
    hilo = (.55, .56, .57, .35)
    for fila in (-.95, .95):
        for k in range(6):
            x = fila - .75 + .27 * k
            for v0, v1, x0, x1 in ((.42, .95, x - .05, x + .62), ):
                B.box_frame('louver', fr, x0, x1, d + v0, d + v1, -.27, .27, (.42, .43, .44, .5), 'vc', 'frl')
            K.tubo(B, fr, [(x + .68, d + 1.02, -.27), (x + .68, d + 1.02, .27)], .022, K.pint('#a8483e'), 5, 'plastic')
            for g in (-.24, .24):
                K.tubo(B, fr, [(x + .62, d + .95, g), (x + .02, d + .12, g)], .014, hilo, 3, 'iron')
    _choca(B, fr, L, d + h - .25, .12, a, 'metal', True, w=-w + .02)
    for s in (-1, 1):
        _choca(B, fr, .08, d + h - .25, .9, a, 'metal', True, u=s * (u - .02), w=-w + .45)
    _choca(B, fr, 3.5, d + 1.05, .6, a, 'metal', True)
    _choca(B, fr, L + .2, .22, f + .4, a, 'metal', v=d + h - .2)
    _cubre(ctx, fr, L, f, 2.1, 'k')
    _cubre(ctx, fr, 3.5, .6, 1.05, 'f')


def _canas(B, ctx, fr, d, L, h, f, a, i):
    """Cañaveral: el cañizo que crece en los recodos del barranco. Tapa la vista y se rodea."""
    r = b.azar('canas', i)
    u, w = L / 2, f / 2
    for k in range(int(L * 26)):
        x, z = r.uniform(-u, u), r.gauss(0, .30) * w * 1.4
        alto = d + h * r.uniform(.72, 1.12) * (1 - .25 * abs(x / u) ** 3)
        g, t, e = r.uniform(.035, .075), r.uniform(-.9, .9), r.uniform(-.35, .35)
        c1, c2 = math.cos(t) * g, math.sin(t) * g
        v = r.uniform(.7, 1.15)
        col = (.17 * v, .19 * v, .075 * v, .9) if r.random() < .72 else (.36 * v, .30 * v, .16 * v, .9)
        P = [fr.p(x - c1, -.1, z - c2), fr.p(x + c1, -.1, z + c2), fr.p(x + e + c1 * .6, alto, z + e * .4 + c2 * .6), fr.p(x + e - c1 * .6, alto, z + e * .4 - c2 * .6)]
        B.quad_uv('flat', P, [(0, 0), (1, 0), (1, 1), (0, 1)], col, 'vc')
        B.quad_uv('flat', P[::-1], [(0, 1), (1, 1), (1, 0), (0, 0)], col, 'vc')
        for m in range(3):                                                                               # hojas largas que cuelgan
            y0 = alto * r.uniform(.35, .95)
            q, s = r.uniform(0, 6.28), r.uniform(.35, .7)
            x1, z1 = x + e * y0 / alto, z + e * .4 * y0 / alto
            A, C, E = fr.p(x1, y0, z1), fr.p(x1 + math.cos(q) * s * .55, y0 + .14, z1 + math.sin(q) * s * .55), fr.p(x1 + math.cos(q) * s, y0 - .22, z1 + math.sin(q) * s)
            o = (math.sin(q) * .035, -math.cos(q) * .035)
            C1, C2 = tuple(C[j] + (o[0] * fr.U[j] + o[1] * fr.W[j]) for j in range(3)), tuple(C[j] - (o[0] * fr.U[j] + o[1] * fr.W[j]) for j in range(3))
            for T in ((A, C1, E, C2), (C2, E, C1, A)):
                B.quad_uv('flat', T, [(0, 0), (1, 0), (1, 1), (0, 1)], col, 'vc')
    _choca(B, fr, L - .4, d + h * .92, .5, a, 'foliage', True)
    _cubre(ctx, fr, L, 1.2, 2.4, 'fk')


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


HACE = dict(panel=_panel, wc=_wc, noria=_noria, portada=_portada, marquesina=_marquesina, canas=_canas, brezo=_brezo, gaviones=_gaviones, barca=_barca, jardinera=_jardinera, mesas=_mesas, caseta=_caseta, doble=_caseta, remolque=_remolque, bus=_bus, camion=_camion, furgon=_furgon, contenedor=_contenedor, contenedor_corto=_contenedor, obra=_obra, telon=_telon,
            torre=_torre, traviesas=_traviesas, cobertizo=_cobertizo, hoguera=_hoguera, barra=_barra, pales=_pales, generador=_generador)


QUIETAS = ('telon', 'bus', 'chapa', 'malla', 'obra', 'traviesas', 'hoguera')


def coloca(B, ctx, piezas):
    if os.environ.get('PZ_JUEGO') == 'quietas':               # para medir: el mapa sin lo que se puede mover de sitio
        piezas = [p for p in piezas if p[0] in QUIETAS or p in CIERRES]
    for i, p in enumerate(piezas):
        clase, x, z, a = p[0], p[1], p[2], math.radians(p[3])
        L, h, f = CLASES[clase]
        L, i = p[4] if len(p) > 4 else L, p[5] if len(p) > 5 else i
        if clase == 'malla':
            _malla(B, ctx, x, z, a, L, i)
        elif clase in ('chapa', 'lona'):
            _valla(B, ctx, x, z, a, L, i, clase)
        else:
            fr, d = marco(ctx, x, z, a, L, f)
            if clase in ('furgon', 'camion', 'remolque', 'bus', 'barca'):      # sobre ruedas: a media altura del desnivel, que si no flotan
                d = .12 + (d - .12) * .45
            HACE[clase](B, ctx, fr, d, L, h, f, a, i)
            if h >= 2.3 and clase not in ('telon', 'torre', 'noria', 'portada', 'hoguera', 'canas', 'panel'):
                _choca(B, fr, L, 2.6, f, a, 'metal', v=d + h - .35)                 # a los techos no se sube: desde un camión se dominaba media avenida


def farolas(ctx):
    from . import juego as J
    for k, x, z, g in FAROLAS:
        J._pon(ctx, 'mp_farola_' + k, x, z, g)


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
    def paso(c):
        x, z, nz = c['p'][0], c['p'][2], c['n'][2]
        r = next((r for x0, z0, x1, z1, r in REPARTO if x0 <= x <= x1 and z0 <= z <= z1), 16.0)
        for x0, z0, x1, z1, norte, sur in BALANZA:
            if x0 <= x <= x1 and z0 <= z <= z1:
                return r * (norte if nz > .5 else sur if nz < -.5 else 1.0)
        return r
    q, casillas = [], {}
    for c in sorted(L, key=lambda c: (paso(c), c['p'][0], c['p'][1])):
        x, y, z = c['p']
        if c.get('h', 1.2) < .9 or not b.dentro((x, z), poly):
            continue
        r = paso(c)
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
    """Cajas de ReflectionProbes.js del resto de la plaza (las del trozo acabado las pone juego.py; «norte» sustituye a su calle_norte)."""
    def R(id_, tipo, x0, z0, x1, z1, alto=9.0, p=None):
        px, pz = p or ((x0 + x1) / 2, (z0 + z1) / 2)
        y = float(ctx.suelo(px, pz))
        return dict(id=id_, kind=tipo, min=[x0, round(y - (2.0 if tipo != 'interior' else .3), 2), z0], max=[x1, round(y + alto, 2), z1], probe=[round(px, 2), round(y + 1.7, 2), round(pz, 2)])
    return [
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
    return [R('supermercado', -61.0, -66.0, -35.0, -37.0, 22.50, 4.2), R('farmacia', 68.5, -37.0, 83.0, -28.5, 22.62, 3.1), R('bar', -3.0, -15.5, 4.6, -2.0, float(ctx.suelo(1.0, -16.5)), 3.0),
            R('pizzeria', 49.5, -121.0, 57.0, -112.0, float(ctx.suelo(48.5, -110.0)), 3.0), R('oficinas', -24.0, -128.0, -10.0, -115.0, 27.62, 2.9), R('horno', 84.3, 26.0, 87.8, 36.2, 20.76, 3.0), R('rellano_turquesa', 85.0, 16.0, 89.5, 20.5, 24.50, 2.8)]


#SALAS#


def camaras(ctx):
    y = lambda x, z, h: [x, round(float(ctx.suelo(x, z)) + h, 2), z]  # noqa: E731
    from . import juego as J
    return J.camaras(ctx)[:2] + [
        dict(frm=y(16.6, 28.0, 2.0), to=y(18.4, 20.0, 2.0), target=y(19.5, -26.0, 4.0)),            # la avenida, hacia el escenario
        dict(frm=y(33.0, -36.5, 2.4), to=y(29.0, -38.5, 2.4), target=y(2.0, -56.0, 2.4)),           # entre las casetas
        dict(frm=y(-62.0, 38.5, 2.2), to=y(-58.0, 37.6, 2.2), target=y(-20.0, 41.0, 2.0)),          # Tortosa desde el barranco
        dict(frm=y(8.0, 134.0, 2.2), to=y(4.0, 132.0, 2.2), target=y(-24.0, 126.0, 2.4))]           # la vía, entre contenedores


PINTA = """
import json, sys
from PIL import Image, ImageDraw
ruta, piezas, (x0, z0, x1, z1) = json.load(sys.stdin)
im = Image.open(ruta).convert('RGB')
e, g = im.width / (x1 - x0), 3
capa = Image.new('RGBA', (im.width, im.height), (0, 0, 0, 0))
d = ImageDraw.Draw(capa)
for q, valla in piezas:
    p = [((x - x0) * e, (z - z0) * e) for x, z in q]
    d.polygon([(x + 4, z + 5) for x, z in p], fill=(0, 0, 0, 90))
for q, valla in piezas:
    p = [((x - x0) * e, (z - z0) * e) for x, z in q]
    d.polygon(p, fill=((214, 178, 104, 255), (150, 154, 156, 255), (240, 240, 232, 255), (206, 206, 198, 255))[int(valla)], outline=(40, 36, 30, 255))
im.paste(capa, (0, 0), capa)
im.save(ruta)
"""


def _en_planta(p):
    """Lo que se dibuja de una pieza en el minimapa: de la portada, sus dos torres."""
    if p[0] != 'portada':
        return [p]
    a = math.radians(p[3])
    return [('chapa', p[1] + k * math.cos(a), p[2] - k * math.sin(a), p[3], .7) for k in (-2.75, 2.75)]


def minimapa(ctx):
    """Las piezas del juego encima del minimapa que ya ha dibujado juego.py: son lo que más orienta. Con el Python del sistema: el de Blender no trae PIL."""
    if '--out' not in sys.argv:
        return
    ruta = os.path.join(sys.argv[sys.argv.index('--out') + 1], ctx.ficha.id + '_minimap.png')
    if not os.path.exists(ruta):
        return
    piezas = []
    for p in [q for p in PIEZAS for q in _en_planta(p)] + CIERRES + [('coche', x, z, g) for x, z, g in COCHES]:
        L, _, f = CLASES.get(p[0], (4.2, 1.5, 1.8))
        L, a, valla = p[4] if len(p) > 4 else L, math.radians(p[3]), p[0] in ('chapa', 'lona', 'malla')
        c, s, u, w = math.cos(a), math.sin(a), L / 2, (.45 if valla else f) / 2
        piezas.append(([(p[1] + c * i + s * j, p[2] - s * i + c * j) for i, j in ((-u, -w), (u, -w), (u, w), (-u, w))], valla))
    caja = lambda x0, z0, x1, z1, t: piezas.append(([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], t))  # noqa: E731
    from . import pz_pasarela as P                            # la pasarela, que cruza por encima de todo: rampas y escaleras más oscuras que el tablero
    for z0, z1 in ((P.Z0, P.Z0 + 2.08), (P.Z1 - 2.08, P.Z1)):
        caja(4.6, z0, P.X0, z1, 3)
    for z0, z1 in ((P.Z0, P.Z0 + 3.4), (P.Z1 - 3.4, P.Z1)):
        caja(P.X1, z0, 34.2, z1, 3)
    caja(P.X0, P.Z0, P.X1, P.Z1, 2)
    q = subprocess.run(['python3', '-c', PINTA], input=json.dumps([ruta, piezas, list(ctx.ficha.minimapa)]), capture_output=True, text=True)
    if q.returncode:
        print('[juego de la plaza] minimapa sin piezas:', q.stderr.strip()[-300:])


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    t0 = B.tri_count
    coloca(B, ctx, PIEZAS + CIERRES)
    if os.environ.get('PZ_JUEGO') != 'quietas':
        coches(ctx)
        farolas(ctx)
    from . import pz_barranco                                 # el hoyo entre bolos del que no se salía
    pz_barranco._piedra(B, b, -62.5, float(ctx.suelo(-62.5, 123.0)), 123.0, 1.05, 77)
    ctx.salidas = salidas(ctx)
    n = len(ctx.cover)
    if os.environ.get('PZ_COBERTURAS'):                       # para ensayar repartos sin volver a compilar: la lista entera, antes de podar
        with open(os.environ['PZ_COBERTURAS'], 'w') as g:
            json.dump(ctx.cover, g)
    ctx.cover[:] = poda(ctx.cover, ctx.ficha.poligono)
    ctx.rooms[:] = [q for q in ctx.rooms if q['id'] != 'calle_norte'] + salas(ctx)
    ctx.camaras_menu = camaras(ctx)
    for x, z in ((20.0, 4.0), (20.0, 41.0), (18.0, 72.0), (18.0, 118.0), (-10.0, 40.0), (55.0, 41.5), (-76.0, -20.0), (-55.0, -4.0), (50.0, -8.0), (82.0, -52.0), (80.0, -84.0), (-60.0, -92.0), (-75.0, 84.0), (-45.0, 128.0), (62.0, 130.0), (20.0, -58.0)):
        B.probes.append((x, float(ctx.suelo(x, z)) + 1.6, z))
    minimapa(ctx)
    print(f'[juego de la plaza] {len(PIEZAS)} piezas, {len(CIERRES)} cierres, {len(COCHES)} coches, {B.tri_count - t0} triángulos; coberturas {n} → {len(ctx.cover)}')
