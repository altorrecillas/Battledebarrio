#!/usr/bin/env python3
"""Geometría limpia de Albanchez a partir de los datos abiertos: Catastro, OSM, suelo LiDAR de 1 m, MDT05 y MDT25.

Python puro + numpy: se importa igual con el Python del sistema y con el de Blender. Todo se calcula la primera vez que
se pide (unos segundos) y el resultado queda guardado en tools/world/_cache/build/albanchez (se rehace solo si cambian
este archivo o los datos).

    python3 tools/world/blender/lvl_albanchez/datos.py --comprobar      # pruebas + láminas de control (necesita PIL)
    PYTHONPATH=tools/world/blender python3 -c "from lvl_albanchez import datos as D; print(D.altura(0, 0))"

CONVENIOS
  * Coordenadas del juego en metros: x = E - 572622.96 (este), z = -(N - 4127113.45) (sur), y = cota - 470.54.
    Blender: (x, -z, y). Yaw 0 mira al norte (-z), +90 grados al oeste.
  * Anillos sin repetir el primer punto. Contorno con sum(x0*z1 - x1*z0)/2 > 0; huecos al revés. En una arista a -> b la
    normal hacia fuera es (dz, -dx)/L y, visto desde fuera, el extremo izquierdo es b (vale para Frame.facade y para
    base.marco). Las distancias `s` se miden desde a.
  * Vértices en milímetros enteros: dos polígonos vecinos comparten exactamente los mismos puntos.

QUÉ EXPONE (detalle en cada función o clase)
  Relieve    altura(x, z), altura_zona(id, x, z), altura_fuera(x, z), altura_horizonte(x, z), normal_suelo(x, z),
             terreno_lidar(x, z), donde(x, z)
  Edificios  partes(), edificios(), aristas(), portales(), parte(id), edificio(ref)
  Calles     calles(), tramos(), zonas_suelo(), zona(id), escaleras(), pasos(), muros(), marcas_viales(), salidas()
  Entorno    contorno(), hitos(), arboles()
"""
import argparse
import functools
import hashlib
import json
import math
import os
import pickle
import re
import sys
import time
import zlib
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[4]
FUENTES = RAIZ / 'tools' / 'world' / 'albanchez'
DERIVADOS = FUENTES / 'derived'
CACHE = RAIZ / 'tools' / 'world' / '_cache' / 'build' / 'albanchez'

ORIGEN_E, ORIGEN_N, COTA = 572622.96, 4127113.45, 470.54
ORIGEN_COTA = COTA
ZONA = (-100.0, -130.0, 100.0, 130.0)            # caja jugable: x0, z0, x1, z1
AMBITO = (-260.0, -270.0, 260.0, 270.0)          # lo que entra en la partición del plano
REJILLA = (-200.0, -215.0, 140.0, 190.0)         # donde altura() lleva calles, patios y bancales; fuera, altura_fuera()


def a_juego(e, n, cota=None):
    """UTM 30N (EPSG:25830) -> (x, z), o (x, y, z) si se da la cota sobre el mar."""
    x, z = e - ORIGEN_E, -(n - ORIGEN_N)
    return (x, z) if cota is None else (x, cota - COTA, z)


def a_utm(x, z):
    """(x, z) del juego -> (E, N) en EPSG:25830."""
    return x + ORIGEN_E, ORIGEN_N - z


def _mm(p):
    return round((p[0] - ORIGEN_E) * 1000), round(-(p[1] - ORIGEN_N) * 1000)


@functools.lru_cache(None)
def _capa(nombre):
    with open(DERIVADOS / f'{nombre}.geojson', encoding='utf-8') as f:
        return json.load(f)['features']


# Retoques de planta: vértices del Catastro (mm del juego) que se corren unos palmos. La fachada de 2773903WG7227S al callejón sin salida deja
# 1,2 m de paso en (21, -17) y en diagonal los soldados necesitan 1,7: se retranquea 0,6 m.
RETRANQUEOS = {(23680, -14460): (432, -416), (18870, -19460): (432, -416),
               (82840, 90470): (110, -207), (82700, 91130): (1400, -1265)}     # el pico del patio 2873102 doblaba su tapia como una puerta abierta en el aparcamiento


def _corre(p):
    for (x, z), (dx, dz) in RETRANQUEOS.items():
        if abs(p[0] - x) <= 30 and abs(p[1] - z) <= 30:
            return (p[0] + dx, p[1] + dz)
    return p


def _anillos_mm(geom):
    """anillos (sin repetir el primero) de un Polygon/MultiPolygon, en mm del juego."""
    polis = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    return [[[_corre(_mm(p)) for p in r[:-1]] for r in poly] for poly in polis]


def area_anillo(pts):
    """área con signo: sum(x0*z1 - x1*z0)/2; positiva en los contornos y negativa en los huecos."""
    s, (ax, az) = 0.0, pts[-1]
    for bx, bz in pts:
        s += ax * bz - bx * az
        ax, az = bx, bz
    return s / 2


def dentro(pts, x, z):
    """punto en polígono (regla par-impar). `pts` anillo; x, z escalares."""
    c, (ax, az) = False, pts[-1]
    for bx, bz in pts:
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            c = not c
        ax, az = bx, bz
    return c


def dentro_poligono(anillos, x, z):
    """punto en polígono con huecos (anillos[0] exterior, el resto huecos)."""
    return dentro(anillos[0], x, z) and not any(dentro(h, x, z) for h in anillos[1:])


def _dentro_np(anillos, x, z):
    """versión vectorizada (par-impar sobre todos los anillos)."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    c = np.zeros(np.broadcast(x, z).shape, bool)
    for pts in anillos:
        ax, az = pts[-1]
        for bx, bz in pts:
            if az != bz:
                c ^= ((az > z) != (bz > z)) & (x < (bx - ax) * (z - az) / (bz - az) + ax)
            ax, az = bx, bz
    return c


def _dist_seg(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    l2 = dx * dx + dz * dz
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
    return math.hypot(ax + dx * t - px, az + dz * t - pz), t

# ---------------------------------------------------------------------------------------------
# Datos digitalizados a mano (ortofoto PNOA 25 cm, fotos libres y vértices del Catastro)
# ---------------------------------------------------------------------------------------------
# calle -> (nombre para el juego, nombre en el Catastro, nombre en OSM, prioridad)
CALLES = {
    'cuesta': ('Cuesta de los Caños', 'CL CUESTA DE LOS CAÑOS', 'Calle de la Caños', 1),
    'plaza': ('Plaza de España', 'PZ ESPAÑA', 'Plaza de España', 1),
    'garcia': ('Calle García López', 'CL GARCIA LOPEZ', 'Calle García López', 1),
    'era': ('Calle Punta de la Era', 'CL PUNTA DE LA ERA', 'Calle Punta de la Era', 1),
    'san_gil': ('Calle San Gil', 'CL SAN GIL', 'Calle San Gil', 1),
    'san_fernando': ('Calle San Fernando', 'CL SAN FERNANDO', 'Calle San Fernando', 1),
    'parba': ('Calle la Parba', 'CL PARRA', 'Calle la Parba', 1),
    'virgen': ('Calle de la Virgen', 'CL VIRGEN', 'Calle de la Virgen', 1),
    'norte': ('Calle Norte', 'CL NORTE', 'Calle Norte', 2),
    'sin_salida': ('Calle Sin Salida', 'CJ SIN SALIDA', 'Calle Sin Salida', 2),
    'naranjo': ('Calle Naranjo', 'CL NARANJO', 'Calle Naranjo', 2),
    'san_juan': ('Calle San Juan', 'CL SAN JUAN', 'Calle San Juan', 2),
    'iglesia': ('Calle Iglesia', 'CL IGLESIA', 'Calle Iglesia', 2),
    'andalucia': ('Avenida de Andalucía', 'AV ANDALUCIA', 'Avenida de Andalucía', 2),
    'juan_franco': ('Calle Alcalde Juan Franco', 'CL ALCALDE JUAN FRANCO', None, 2),
    'piedra': ('Calle Piedra', 'CL PIEDRA', 'Calle Piedra', 2),
    'puerta_vera': ('Calle Puerta de Vera', 'CL PUERTA DE VERA', 'Calle Puerta Vera', 2),
    'molina': ('Calle Canónigo Molina Alonso', 'CL CANONIGO MOLINA ALONSO', 'Calle Molina Alonso', 3),
    'centro': ('Calle Centro', 'CL CENTRO', 'Calle Centro', 3),
    'central': ('Calle Central', 'CL CENTRAL', 'Calle Central', 3),
    'real': ('Calle Real', 'CL REAL', 'Calle Real', 3),
    'rambla': ('Calle La Rambla', 'CL RAMBLA', None, 2),
    'huerta': ('Calle Huerta', 'CL HUERTA', 'Calle Huerta', 2),
    'carretera': ('Carretera de Albánchez a Cantoria', 'CR ALBANCHEZ CANTORIA',
                  'Carretera de Albánchez a Cantoria', 2),
    'fuente': ('Fuente de los Caños', None, None, 1),
}

# tramo -> (calle, eje aproximado (se recentra en el hueco real), eje donde nace, eje donde muere, opciones)
#   rec=False: no recentrar (espacios abiertos); bombeo: pendiente transversal (+ = bordes altos, aguas al
#   centro, como el adoquinado del pueblo; - = calzada convexa); lc: longitud de suavizado de la rasante (m)
TRAMOS = {
    'cuesta': ('cuesta', [(-36, -75.5), (-31, -71), (-22, -60.5), (-12, -48.5), (-3, -36), (1.5, -28), (2, -20),
                          (1.7, -8), (0, 3), (-1.5, 10), (-3.5, 15), (-6.5, 25), (-9, 38), (-11.5, 52), (-12.3, 62),
                          (-12.9, 72), (-13.8, 82), (-14.7, 92), (-14.7, 100), (-13.6, 107), (-11, 111)],
               'carretera', 'puerta_vera', {'lc': 26}),
    'garcia': ('garcia', [(-66, 66), (-61.3, 61.7), (-50.5, 44.3), (-35.7, 19.8), (-27.5, 5), (-26.3, 0.2), (-25, -7)],
               'plaza_n', 'era_plaza', {}),
    'juan_franco': ('juan_franco', [(-52.6, 47.5), (-46, 52.5), (-38, 57.2), (-30, 63.5), (-22, 67.3), (-17.2, 67.8)],
                    'garcia', None, {}),
    # las tres calles que bajan del oeste no caen de frente a la Cuesta: acaban en un muro y giran cuesta arriba por una rampa
    'juan_franco_rampa': ('juan_franco', [(-18, 67.8), (-16.2, 68.8), (-15.5, 70.5), (-15.4, 73), (-15.1, 76), (-14.2, 79)],
                          'juan_franco', 'cuesta', {'rec': False, 'lc': 8}),
    'paso': ('plaza', [(-39.5, 79.5), (-37.4, 75.15), (-33.7, 68.25), (-31.5, 63)], 'plaza_e', 'juan_franco',
             {'rec': False}),
    'era_plaza': ('era', [(-34, -5.2), (-25, -7), (-22.3, -7.6)], None, None, {'rec': False}),
    'era_norte': ('era', [(-25, -7), (-27.6, -11), (-29, -15), (-29.8, -19.6)], 'era_plaza', None, {'rec': False}),
    'era_norte_baja': ('era', [(-25.6, -9.5), (-24.6, -13), (-24.6, -16.5), (-25.6, -20.4)], None, None, {'rec': False}),
    'era': ('era', [(-23, -7.5), (-20, -6.2), (-16.3, -3.5), (-12.9, -0.8), (-10.4, 1.3), (-8.4, 3.9), (-6.6, 5.7)], 'era_plaza',
            None, {'rec': False}),
    'era_rampa': ('era', [(-7.4, 4.9), (-5.7, 6.9), (-5.0, 9), (-5.1, 12), (-5.0, 15), (-4.0, 18)], 'era', 'cuesta',
                  {'rec': False, 'lc': 8}),
    'era_baja': ('era', [(-11.6, 0.3), (-11.9, -2.4), (-14.2, -5), (-16.1, -7), (-17.9, -9), (-18.9, -10.8)], 'era', None,
                 {'rec': False, 'lc': 8}),
    'escalinata': ('era', [(-17.9, -9), (-18.4, -10.6), (-9.5, -16.6), (1.8, -23.4)], 'era_baja', 'cuesta',
                   {'escalera': True}),
    'norte': ('norte', [(-31, -42.5), (-24.6, -38.4), (-16.5, -28), (-9.1, -18.4), (-9, -16.9)], 'mirador',
              'escalinata', {}),
    'mirador': ('norte', [(-36.5, -41.6), (-31, -42.5), (-26.5, -43)], None, None, {'rec': False}),
    # Naranjo y Sin Salida salen de una plataforma más baja que la Cuesta, separada de ella por un muro
    'cuesta_baja': ('sin_salida', [(-5.2, -37.8), (-1.6, -36.2), (1.8, -33.2), (4.6, -30.5)], 'cuesta', None,
                    {'rec': False, 'lc': 8}),
    'naranjo': ('naranjo', [(2.6, -32.4), (5.2, -32.8), (13, -39.4), (21, -46.5)], 'cuesta_baja', None, {}),
    'sin_salida': ('sin_salida', [(3.6, -31.4), (5.8, -29.3), (11.5, -25.2), (18, -18.5), (27, -9.5), (31, -8.5)],
                   'cuesta_baja', 'explanada', {}),
    'explanada': ('sin_salida', [(24.5, -1.5), (28, -5), (31, -8.5), (36.5, -11.5), (42, -6), (47, 0), (50.5, 4)],
                  None, None, {'rec': False}),
    'san_gil': ('san_gil', [(-3, 13.8), (0, 14.6), (6, 15.2), (13.5, 15.3), (30, 11.1), (45, 6.9), (49.5, 3.2)],
                'cuesta', 'explanada', {}),
    'san_juan': ('san_juan', [(12.9, 15.5), (13, 18), (16.8, 33), (20.3, 44), (20.8, 46.2)], 'san_gil',
                 'san_fernando', {}),
    'san_fernando': ('san_fernando', [(8.8, 64.8), (8.5, 58), (7.8, 52), (9.5, 48.7), (20.5, 46), (45, 39), (69, 31.5),
                                      (73, 30.8)], 'parba', None, {}),
    'parba': ('parba', [(-12.8, 67.3), (-10.5, 67), (9, 64.3), (42, 59.9), (74.5, 55.8), (77, 55.4)], 'cuesta',
              'rambla', {}),
    'virgen': ('virgen', [(-14.6, 92.2), (-13.2, 92.2), (12, 92.2), (55, 92.6), (59, 93.6)], 'cuesta', None, {}),
    'virgen_rampa': ('virgen', [(58, 93.3), (64, 96), (68, 99.8), (70.7, 104), (72.7, 108.5), (76.3, 114)], 'virgen',
                     'aparcamiento', {'rec': False}),
    'piedra': ('piedra', [(10, 92.2), (10.2, 98), (9.8, 109)], 'virgen', None, {}),
    'piedra_s': ('piedra', [(9.8, 107.5), (9.7, 112), (10.0, 115.5), (10.2, 119.2)], 'piedra', 'puerta_vera', {'rec': False}),
    'puerta_vera': ('puerta_vera', [(-12.4, 109.6), (-9.5, 111.5), (-3, 113.6), (5, 116.4), (9.5, 118.6), (28.6, 124.9),
                                    (52, 128.1), (66.5, 133.8), (74, 137)], None, 'aparcamiento', {}),
    'callejon_vera': ('puerta_vera', [(10.6, 119.5), (10.4, 122), (8.9, 128), (7.2, 135)], 'puerta_vera', None, {}),
    'pista_sur': ('puerta_vera', [(7.6, 134.6), (6.4, 138.5), (0, 145), (-10, 154.3), (-20, 163.5), (-36, 178)],
                  'callejon_vera', None, {'rec': False, 'bombeo': 0.0}),
    'callejon_iglesia': ('real', [(-15, 112), (-14.4, 115.5), (-18, 118.2), (-27.6, 114.6)], 'puerta_vera', 'real', {}),
    'iglesia': ('iglesia', [(-14.6, 102.4), (-17.7, 101.3), (-28, 96.4), (-39.9, 92.1), (-43, 90.5)], 'cuesta',
                'plaza_e', {}),
    'andalucia': ('andalucia', [(-45, 88), (-45.4, 93), (-47.5, 98.5), (-55, 109.2), (-64.5, 120.5), (-73, 126.4),
                                (-87.5, 135.5), (-102, 147.4), (-110.8, 155.8), (-116.2, 160.9)], 'plaza_s', None, {}),
    'centro': ('centro', [(-57.5, 112.3), (-62, 113.4), (-71, 105), (-73.7, 104.3), (-80, 111.2), (-99.3, 101.3),
                          (-103, 99.8)], 'andalucia', 'huerta_alta', {}),
    'molina': ('molina', [(-56.6, 111.5), (-46, 119), (-35.6, 127.5), (-34, 129)], 'andalucia', 'real', {}),
    'central': ('central', [(-67.5, 121.5), (-64, 131), (-73, 143), (-81.4, 152)], 'andalucia', None, {}),
    'beneficiado': ('central', [(-81.4, 152), (-82, 158), (-73.5, 169.5)], 'central', 'real', {'rec': False}),
    'real': ('real', [(-28, 114), (-30.5, 120), (-36, 131.5), (-44.5, 145), (-50.5, 156), (-61, 166), (-74, 172.4)],
             None, None, {}),
    'plaza_n': ('plaza', [(-78, 63), (-66, 66), (-55, 69.6), (-43, 76), (-39.5, 79.5)], 'huerta_alta', None,
                {'rec': False}),
    'plaza_s': ('plaza', [(-79, 70.5), (-66, 78.8), (-55, 85), (-45, 88)], 'huerta_alta', None, {'rec': False}),
    'plaza_e': ('plaza', [(-39.5, 79.5), (-41.2, 84), (-45, 88)], 'plaza_n', 'plaza_s', {'rec': False}),
    'huerta_alta': ('huerta', [(-73.5, 57), (-78, 63), (-79, 70.5), (-86, 77.5), (-95, 91), (-106, 108), (-118, 126.5)],
                    None, None, {'rec': False, 'bombeo': -0.015}),
    'rambla': ('rambla', [(71.5, 31), (71.8, 35), (73, 44), (75.8, 52), (77, 55.4), (78.4, 66), (79.4, 75), (80, 84),
                          (79, 93), (78, 101)], 'san_fernando', None, {}),
    'aparcamiento': ('rambla', [(80, 84), (78, 101), (76.5, 113), (77, 124), (74, 137), (70, 150)], None, None,
                     {'rec': False, 'bombeo': 0.0, 'lc': 40}),
    'rampa_este': ('rambla', [(79, 93), (86, 90), (91.5, 84.5), (96.5, 77.5), (100.3, 70), (100.8, 66)], 'rambla', None,
                   {'rec': False, 'bombeo': 0.0}),
    'huerta': ('huerta', [(-61, -39.5), (-65.8, -31), (-69.6, -18), (-72.5, 0), (-75.7, 15), (-79.6, 30), (-85, 45),
                          (-91, 58), (-98, 72), (-104, 86), (-110, 100), (-118, 113), (-128, 126)], 'carretera', None,
               {'rec': False, 'bombeo': -0.02, 'lc': 45}),
    'carretera': ('carretera', [(5, -200), (10.3, -180), (15.6, -164), (17.9, -152), (17, -139), (15.5, -130),
                                (12, -119.5), (3.5, -110.5), (-5.8, -101), (-14.8, -92.8), (-22.4, -85.7),
                                (-33.4, -74.6), (-42, -66), (-52, -57.5), (-60, -48)],
                  None, None, {'rec': False, 'bombeo': -0.02, 'lc': 45}),
    'glorieta': ('carretera', [(-60, -48), (-66.3, -53.4), (-74.5, -45), (-73.5, -39.5), (-66.3, -36.7), (-59, -41.3),
                               (-60, -48)], None, 'carretera', {'rec': False, 'bombeo': 0.0, 'lc': 60}),
    'carretera_so': ('carretera', [(-73.5, -39.5), (-77.5, -30), (-84, -18), (-91.4, -6), (-103, 14), (-122, 51),
                                   (-142, 84), (-170, 134)], 'glorieta', None,
                     {'rec': False, 'bombeo': -0.02, 'lc': 45}),
    'fuente': ('fuente', [(-39.5, -70.5), (-37.6, -77), (-32, -83), (-28.2, -88.5), (-26.6, -96), (-28.5, -106),
                          (-33.5, -118)], 'carretera', None, {'rec': False, 'bombeo': 0.0, 'lc': 30}),
}

# líneas que separan tramos: extremos aproximados que se pegan al vértice de fachada más próximo
CORTES = [
    ((-33.1, -68.2), (-30.5, -75.4)),                # Cuesta / carretera
    ((-0.4, -19.3), (4.8, -19.5)),                   # Cuesta 1 / 2
    ((-6.0, 14.3), (-1.87, 16.2)),                   # Cuesta 2 / 3
    ((-16.8, 70.0), (-11.2, 69.8)),                  # Cuesta 3 / 4
    ((-0.85, -23.1), (-0.4, -19.3)),                 # escalinata
    ((-4.7, 4.2), (-6.4, 8.6)),                      # Punta de la Era
    ((-14.8, 65.3), (-16.8, 70.0)),                  # Juan Franco
    ((-15.25, 100.1), (-13.81, 104.93)),             # Iglesia
    ((4.1, -33.6), (6.2, -31.8)),                    # Naranjo
    ((6.2, -31.8), (4.7, -27.5)),                    # Sin Salida
    ((1.66, 12.8), (-1.87, 16.2)),                   # San Gil
    ((-10.0, 64.5), (-11.2, 69.8)),                  # Parba
    ((-13.79, 90.85), (-12.79, 93.59)),              # Virgen
    ((-12.33, 107.08), (-14.37, 109.31)),            # fin de la Cuesta
    ((-59.9, 62.5), (-62.62, 61.04)),                # García López / plaza
    ((-52.46, 49.81), (-51.18, 47.88)),              # Juan Franco / García López
    ((-28.1, 0.3), (-24.5, 0.7)),                    # García López / Punta de la Era
    ((-20.0, -11.7), (-17.2, -9.1)),                 # escalinata / Punta de la Era
    ((-21.7, -4.6), (-17.2, -9.1)),                  # Punta de la Era: placeta / cuesta abajo
    ((-10.1, -17.7), (-8.1, -19.4)),                 # Norte / escalinata
    ((-25.8, -38.0), (-23.6, -39.2)),                # Norte / mirador
    ((27.3, -11.1), (27.4, -7.5)),                   # Sin Salida / explanada
    ((45.4, 4.6), (48.3, 8.4)),                      # San Gil / explanada
    ((11.4, 17.6), (14.1, 17.4)),                    # San Juan / San Gil
    ((18.5, 44.7), (22.0, 43.7)),                    # San Juan / San Fernando
    ((5.6, 63.3), (10.1, 62.6)),                     # San Fernando / Parba
    ((6.0, 48.5), (9.0, 50.6)),                      # San Fernando 1 / 2
    ((71.3, 29.1), (68.5, 34.0)),                    # San Fernando / Rambla
    ((10.1, 62.6), (11.0, 66.0)),                    # Parba 1 / 2
    ((73.8, 54.1), (74.9, 57.6)),                    # Parba / Rambla
    ((11.34, 90.79), (12.41, 93.62)),                # Virgen 1 / 2
    ((7.64, 93.77), (12.41, 93.62)),                 # Piedra / Virgen
    ((7.6, 109.8), (10.9, 116.4)),                   # Piedra / Puerta de Vera
    ((10.9, 116.4), (9.28, 121.4)),                  # Puerta de Vera 1 / 2
    ((9.28, 121.4), (11.97, 121.33)),                # callejón de Puerta de Vera
    ((-15.7, 114.45), (-13.13, 116.52)),             # callejón de la iglesia / Puerta de Vera
    ((-28.2, 112.8), (-26.6, 116.5)),                # callejón de la iglesia / Real
    ((-39.3, 90.7), (-40.8, 93.38)),                 # Iglesia / plaza
    ((-48.3, 91.8), (-40.8, 93.38)),                 # Andalucía / plaza
    ((-61.0, 111.9), (-63.3, 114.7)),                # Centro / Andalucía
    ((-98.4, 100.2), (-100.2, 102.4)),               # Centro / Huerta alta
    ((-54.6, 109.8), (-57.1, 112.2)),                # Molina / Andalucía
    ((-34.7, 125.0), (-36.6, 129.9)),                # Molina / Real
    ((-67.5, 125.0), (-72.3, 126.6)),                # Central / Andalucía
    ((72.82, 95.09), (67.2, 100.8)),                 # Virgen / aparcamiento
    ((68.4, 130.6), (66.0, 136.5)),                  # Puerta de Vera / aparcamiento
    ((-118.5, 160.9), (-114.2, 161.2)),              # Andalucía / Calle Cruz
    ((-79.6, 152.5), (-83.3, 152.0)),                # Central / placeta del Beneficiado
    ((-67.5, 165.5), (-77.0, 171.2)),                # placeta del Beneficiado / Real
    ((-77.0, 171.2), (-72.7, 174.8)),                # Real, fin
    ((71.4, 29.1), (75.7, 26.7)),                    # Rambla / borde este
]

# suelos pintados encima de lo público y lo rústico (gana el último).
#   nombre: (tipo, calle o None, polígono (x, z), opciones)   opciones: cota=(a, b, c) plano y = a + b x + c z;
#   alto = lo que sobresale de la rasante de la calle; urbana = también pinta sobre parcelas urbanas
SUELOS = {
    'barranco': ('barranco', None, [
        (-75, -118), (-60, -136), (-40, -127), (-28.7, -124), (-24, -119), (-16, -115.3), (-5.3, -110), (3, -105.5),
        (12, -101.7), (24.8, -95.4), (30.9, -92.7), (39.2, -89.9), (47.6, -87.7), (56, -81.6), (66, -75.5), (78, -63),
        (90, -50), (101, -34), (109, -14), (114, 6), (116, 30), (104, 30), (104, 8), (99, -11), (92, -28), (82, -44),
        (71, -57), (60, -70), (50, -77), (39.5, -80.3), (30.9, -84.9), (25.3, -88.8), (17.6, -91), (11.3, -95.3),
        (6, -96.6), (-2, -101), (-9.3, -105), (-17.3, -109), (-25.3, -113.7), (-31, -114.5), (-46, -107), (-60, -96)], {}),
    'rambla_molinos': ('barranco', None, [
        (-95, -262), (-55, -262), (-47, -205), (-39, -160), (-45, -130), (-46, -107), (-58, -97), (-70, -80), (-84, -66),
        (-104, -45), (-120, -28), (-140, -4), (-165, 25), (-190, 55), (-215, 90), (-240, 130), (-262, 165), (-262, 95),
        (-235, 50), (-205, 15), (-170, -22), (-140, -55), (-118, -82), (-101, -110), (-90, -140), (-80, -180),
        (-90, -225)], {}),
    'carretera': ('asfalto', 'carretera', [
        (1.8, -202.5), (8.2, -180.1), (12.4, -163.6), (14.4, -151.9), (13.5, -140.1), (11.8, -133), (7.6, -121.3),
        (-5.3, -108.7), (-9.3, -103.7), (-18.3, -95.3), (-24.7, -88.7), (-35.7, -78), (-42.2, -71.7), (-45.6, -68),
        (-53.5, -63.6), (-61.8, -58.9), (-66.5, -57), (-71.8, -55), (-76, -51), (-79, -46.5), (-80.2, -42),
        (-79.6, -38.9), (-78.6, -34), (-80.1, -27.2), (-84, -21.7), (-91.9, -10.2), (-102.5, 5), (-111.7, 24.2),
        (-124, 47), (-145, 84.2), (-172, 128), (-166.5, 131.5), (-139.2, 84.2), (-119, 49), (-105, 23.3), (-93.8, 3.4),
        (-85, -10.4), (-74.6, -24.1), (-67.3, -33.9), (-65.4, -31.6), (-62.6, -36.8), (-58.6, -38.8), (-55.7, -41.1),
        (-54.3, -44.4), (-51.2, -48.9), (-45.1, -54.4), (-41.6, -59.8), (-41.43, -60.43), (-33.1, -68.15), (-31.3, -70.7),
        (-25.3, -78.3), (-20, -82.7), (-11.3, -90.3), (-2.7, -97.7), (6.7, -107.7), (12.3, -113), (15.5, -120.2),
        (18.8, -128.4), (20.6, -137.8), (21.2, -151.9), (18.8, -164.8), (12.4, -184.8), (11.4, -199)], {}),
    'apartadero': ('asfalto', 'carretera', [
        (-42.2, -71.7), (-45.6, -68), (-53.5, -63.6), (-61.8, -58.9), (-66.5, -57), (-68.5, -60), (-57, -67.6),
        (-48, -72.6), (-44, -74.2)], {}),
    'glorieta_anillo': ('adoquin_gris', 'carretera', ('circulo', -66.3, -45.0, 5.15, 28), {}),
    'glorieta_isla': ('jardin', 'carretera', ('circulo', -66.3, -45.0, 2.8, 20), {'alto': 0.35}),
    'acera_roja': ('acera', 'carretera', [
        (11.4, -199), (12.4, -184.8), (18.8, -164.8), (21.2, -151.9), (20.6, -137.8), (18.8, -128.4), (15.5, -120.2),
        (12.3, -113), (6.7, -107.7), (-2.7, -97.7), (-11.3, -90.3), (-20, -82.7), (-25.3, -78.3), (-31.3, -70.7),
        (-28.9, -69.9), (-20, -79), (-12, -86.3), (-2.7, -94.3), (6.7, -103.3), (14.7, -110.3), (15.2, -112.5),
        (18.9, -119), (22.4, -129.5), (24.1, -140.1), (23.5, -155.4), (21.2, -165.5), (15.3, -181), (14.1, -199)],
        {'alto': 0.14}),
    'fuente': ('canto', 'fuente', [
        (-42.8, -75.4), (-42.2, -71.7), (-35.7, -78), (-30.3, -83.2), (-24.9, -89.2), (-25.6, -92.8), (-30.2, -93.4),
        (-33.8, -89.6), (-36.6, -83.6), (-40.2, -78.8)], {}),
    'rampa_fuente': ('tierra', 'fuente', [
        (-25.6, -92.8), (-30.2, -93.4), (-29.6, -98), (-31.5, -106), (-36, -114), (-31, -114.5), (-28, -108.5),
        (-24.6, -101), (-24, -95.5)], {}),
    'pie_muro': ('cemento', None, [
        (-41.6, -59.8), (-45.1, -54.4), (-51.2, -48.9), (-54.3, -44.4), (-55.7, -41.1), (-57.3, -36.1), (-58.7, -31.1),
        (-60.1, -25.6), (-62.1, -20), (-61.3, -19.6), (-59.4, -25.3), (-57.9, -30.9), (-56.5, -35.9), (-54.9, -40.8),
        (-53.5, -44), (-50.5, -48.3), (-44.4, -53.7), (-41.0, -58.8)], {}),
    'muro_carretera': ('muro', None, [
        (-41.0, -58.8), (-44.4, -53.7), (-50.5, -48.3), (-53.5, -44), (-54.9, -40.8), (-56.5, -35.9), (-57.9, -30.9),
        (-59.4, -25.3), (-56.8, -25.6), (-55.1, -31.1), (-52.9, -38.9), (-50.7, -45.6), (-48.9, -48.9), (-46.5, -50.9),
        (-43.2, -52.6), (-40.3, -57)], {}),
    'graderio_1': ('bancal', 'norte', [
        (-56.8, -25.6), (-55.1, -31.1), (-52.9, -38.9), (-50.7, -45.6), (-48.9, -48.9), (-46.5, -50.9), (-43.2, -52.6),
        (-41.3, -55.3), (-38, -52.6), (-35, -51.6), (-31, -52.4), (-29.6, -53.6), (-26.2, -50.2), (-28.2, -47.3),
        (-40, -50.3), (-44, -49), (-46.7, -47.4), (-48.5, -43.9), (-50.4, -37.8), (-52.5, -30.3), (-54.2, -24.4)],
        {'cota': (-2.1, 0, 0)}),
    'graderio_2': ('bancal', 'norte', [
        (-54.2, -24.4), (-52.5, -30.3), (-50.4, -37.8), (-48.5, -43.9), (-46.7, -47.4), (-44, -49), (-40, -50.3),
        (-28.2, -47.3), (-30.3, -45.9), (-40, -48.2), (-44.3, -46), (-46, -43), (-48, -36.6), (-50, -29.4),
        (-51.7, -23.4)], {'cota': (-0.85, 0, 0)}),
    'graderio_3': ('bancal', 'norte', [
        (-51.7, -23.4), (-50, -29.4), (-48, -36.6), (-46, -43), (-44.3, -46), (-40, -48.2), (-30.3, -45.9), (-34.2, -44.6),
        (-41, -45.7), (-43.6, -42.5), (-45.6, -35.6), (-47.6, -28.5), (-49.2, -22.5)], {'cota': (0.5, 0, 0)}),
    'graderio_4': ('bancal', 'norte', [
        (-49.2, -22.5), (-47.6, -28.5), (-45.6, -35.6), (-43.6, -42.5), (-41, -45.7), (-34.2, -44.6), (-37.4, -43.2),
        (-37.7, -39.6), (-42.2, -40.6), (-43.6, -34), (-45.3, -27.5), (-47, -21.4)], {'cota': (1.75, 0, 0)}),
    'mirador': ('hormigon', 'norte', [
        (-37.4, -43.2), (-34.2, -44.6), (-30.3, -45.9), (-28.2, -47.3), (-26.9, -46.5), (-23.0, -39.6), (-23.6, -39.2),
        (-25.8, -38.0), (-27.6, -38.6), (-30.5, -37.1), (-32.4, -40.2), (-35.7, -39.0), (-37.7, -39.6)], {}),
    'huerta': ('asfalto', 'huerta', [
        (-62.6, -36.8), (-65.4, -31.6), (-67.3, -33.9), (-68.4, -29.5), (-70.6, -25), (-75.0, -16), (-76.9, -7.3),
        (-79.4, 4), (-81.3, 16.5), (-83.4, 27.8), (-84.6, 35), (-88.4, 46), (-94.4, 59.5), (-101.3, 73.5), (-107.3, 87.5),
        (-113.3, 101.5), (-121, 114.5), (-131, 127.5), (-125, 124.5), (-115, 111.5), (-106.7, 98.5), (-100.7, 84.5),
        (-94.7, 70.5), (-87.6, 56.5), (-81.6, 43.5), (-76.9, 35.3), (-75.6, 29), (-72.5, 20.3), (-70.6, 11.5),
        (-68.8, 0.3), (-66.3, -13.5), (-63.3, -22), (-60.9, -28.5), (-58.6, -38.8)], {}),
    'acera_huerta': ('acera', 'huerta', [
        (-60.9, -28.5), (-63.3, -22), (-66.3, -13.5), (-68.8, 0.3), (-70.6, 11.5), (-72.5, 20.3), (-75.6, 29),
        (-76.9, 35.3), (-75.6, 35.3), (-75.3, 31.5), (-73.8, 24), (-70.6, 17.8), (-68.1, 7.1), (-65.3, -1), (-62.6, -9.8),
        (-61.3, -19.6), (-59.4, -25.3), (-58.7, -31.1)], {}),
    'talud': ('talud', None, [
        (-59.4, -25.3), (-61.3, -19.6), (-62.6, -9.8), (-65.3, -1), (-68.1, 7.1), (-70.6, 17.8), (-73.8, 24),
        (-75.3, 31.5), (-75.6, 35.3), (-76.9, 35.3), (-81.6, 43.5), (-79.5, 53.5), (-74.6, 53.4), (-74.36, 55.55),
        (-72.5, 55), (-69.5, 47.8), (-65.6, 42.5), (-61.3, 34), (-57.8, 26.6), (-55.5, 21), (-52.8, 14.6), (-49.5, 7.5),
        (-47, 0), (-46, -3), (-48.5, -9), (-48.5, -20.5), (-49.2, -22.5), (-51.7, -23.4), (-54.2, -24.4),
        (-56.8, -25.6)], {}),
    'plaza': ('adoquin_rojo', 'plaza', [
        (-74.4, 53.4), (-78.6, 60.9), (-84.9, 70.3), (-81.0, 74.3), (-78.9, 73.8), (-70, 85), (-48.3, 91.8),
        (-40.8, 93.38), (-39.3, 90.7), (-30, 80), (-32.6, 77.8), (-45, 60), (-59.9, 62.5), (-62.62, 61.04)], {}),
    'plaza_plataforma': ('losa', 'plaza', [
        (-61.8, 68.5), (-64.1, 68.5), (-65.2, 68.7), (-66.8, 69.3), (-68, 70.7), (-68.6, 72.8), (-68.5, 74.6),
        (-67.9, 76.3), (-66.6, 77.4), (-49.2, 87.2), (-47.2, 87.7), (-45.5, 87.5), (-43.6, 86.6), (-42.3, 85.1),
        (-41.6, 83.2), (-41.8, 81), (-42.8, 79.4), (-44.2, 78.5)], {'alto': 0.3}),
    'huerta_alta': ('asfalto', 'huerta', [
        (-84.9, 70.3), (-90.5, 80.9), (-96.8, 89), (-104.3, 100.3), (-109.9, 108.4), (-115.5, 115.9), (-124, 126),
        (-116, 131), (-108.6, 118), (-100.2, 102.4), (-98.4, 100.2), (-81.0, 74.3)], {}),
    'explanada': ('hormigon', 'sin_salida', [
        (27.3, -11.1), (32.2, -16.3), (34.1, -18.2), (36.7, -15.3), (43, -8.6), (50, -2.6), (55.3, 3.9), (54.2, 4.7),
        (48.3, 8.4), (45.4, 4.6), (38.7, -7.2), (35, -6.3), (27.4, -0.8), (22.9, 1), (22, 0.6), (27.4, -7.5)], {}),
    'aparcamiento': ('hormigon', 'rambla', [
        (72.82, 95.09), (75.5, 88.5), (77.5, 86), (80.6, 87.5), (81.4, 90.8), (88, 88.5), (92.3, 88.3), (92, 92), (91.2, 97.5),
        (90, 102.5), (88.4, 106.5), (87, 111), (85.6, 116), (84.4, 119.6), (83.1, 121.4), (86, 123), (85, 132), (82, 150), (62, 150), (66, 136.5), (68.4, 130.6), (72, 121.5), (73, 117), (69.6, 112.5),
        (67.2, 100.8)], {}),
    'rampa_este': ('hormigon', 'rambla', [
        (88, 88.5), (88.6, 85.0), (92, 78.2), (95.6, 70), (97, 66), (104, 66), (104.5, 70), (101.5, 77), (97, 82),
        (92.3, 88.3)], {}),
    'pista_sur': ('hormigon', 'puerta_vera', [
        (4.9, 135.0), (0, 141), (-4, 146), (-10, 152), (-16, 158), (-20, 161.5), (-30, 170), (-38, 177), (-35, 180),
        (-30, 173.5), (-20, 165.5), (-13, 160.5), (-6, 154), (0, 148.5), (6, 142.5), (11.8, 137.2)], {'urbana': True}),
    # -- desniveles dentro de la calle (muros y rampas vistos en el LiDAR y en la ortofoto) --
    'ribazo_cuesta': ('tierra', None, [
        (-28.9, -69.9), (-26.6, -69.4), (-25.0, -67), (-23.2, -64), (-21.3, -61.8), (-19.9, -60.3), (-18.0, -58.3),
        (-14.6, -54.6), (-11.9, -50.8), (-9.2, -47.1), (-8.0, -46.4), (-6, -50), (-17, -62), (-27, -73)], {}),
    'foso_cuesta': ('cemento', None, [(3.7, -28.5), (3.85, -20.6), (5.2, -20.6), (5.2, -27.6)], {'cota': (-0.018, 0, 0.2564)}),
    'cuesta_baja': ('adoquin_rojo', 'sin_salida', [
        (0.6, -39.6), (-2.6, -36.4), (-1.1, -34.2), (-0.3, -33), (0.3, -32), (1.2, -31), (2.1, -30), (2.8, -29.1), (3.7, -28.5),
        (4.75, -27.5), (6.2, -31.8), (4.1, -33.6)], {}),
    'era_rampa': ('adoquin_rojo', 'era', [
        (-4.7, 4.2), (-3.9, 3.8), (-3.5, 5.6), (-3.6, 9.5), (-4.1, 13.4), (-4.3, 16.2), (-6.6, 16.4), (-6.05, 14.3), (-6.4, 8.6)], {}),
    'juan_franco_rampa': ('adoquin_rojo', 'juan_franco', [
        (-14.8, 65.3), (-14.5, 68.5), (-14.25, 71), (-14.15, 74.2), (-14.4, 76.8), (-16.9, 77), (-16.8, 70)], {}),
    'era_baja': ('adoquin_rojo', 'era', [
        (-20.8, -15.4), (-21.9, -14.9), (-21.9, -13.2), (-21.2, -11.6), (-20.1, -10.1), (-19.1, -9), (-18.2, -7.9), (-17.1, -6.9),
        (-16.2, -5.9), (-15.2, -5), (-14.2, -3.9), (-13.2, -2.9), (-12.4, -1.9), (-9.2, -0.7), (-17.2, -9.1), (-20.0, -11.7)], {}),
    'era_norte_baja': ('adoquin_rojo', 'era', [
        (-28.3, -22), (-27.5, -19), (-27, -17), (-26.6, -15.2), (-26.2, -13.6), (-22.4, -12.6), (-21.9, -13.2), (-21.9, -14.9),
        (-20.8, -15.4), (-24, -22)], {}),
    'ladera_rambla': ('tierra', None, [
        (76.9, 44.3), (76.5, 47), (76.8, 50), (77.6, 54.4), (92, 54.4), (92, 42)], {}),
    'ladera_norte': ('tierra', None, [(72.3, 26.4), (72.9, 28.6), (74.2, 30.3), (76.5, 30.6), (80, 26), (73, 24)], {}),
    'rambla_baja': ('tierra', None, [
        (81.3, 75.5), (81.1, 79), (81.4, 83), (80.6, 87.5), (81.4, 90.8), (88, 88.5), (92, 74)], {}),
    'virgen_rampa': ('adoquin_rojo', 'virgen', [
        (60.5, 98.2), (59.6, 92.8), (65.2, 95), (67.8, 97.1), (70.5, 100.8), (73, 105), (74.6, 108.8), (71.5, 111.4), (69.5, 112),
        (67.2, 100.8)], {}),
    'ladera_virgen': ('tierra', None, [
        (65.2, 95), (67.8, 97.1), (70.5, 100.8), (73, 105), (74.6, 108.8), (75.2, 103), (75.6, 96), (72.8, 95.1), (66, 92)], {}),
    'aparcamiento_alto': ('hormigon', 'rambla', [
        (78.5, 109), (79.2, 112.5), (80.4, 116), (83.1, 121.4), (84.4, 119.6), (85.6, 116), (87, 111), (87.6, 109)], {}),
}

# muros dentro del suelo público: (zona, zona, línea, lo que sobresale el muro por arriba). A través de ellos la altura no es
# continua
BARRERAS = [
    ('era_rampa', 'cuesta', [(-3.9, 3.8), (-3.5, 5.6), (-3.6, 9.5), (-4.1, 13.4)], 0.7),
    ('juan_franco_rampa', 'cuesta', [(-14.8, 65.3), (-14.5, 68.5), (-14.25, 71), (-14.15, 74.2)], 0.8),
    ('juan_franco', 'cuesta', [(-15.6, 65), (-14.8, 65.3), (-14.5, 68.5)], 0.8),
    ('cuesta_baja', 'cuesta', [(-1.9, -35.4), (-1.1, -34.2), (-0.3, -33), (0.3, -32), (1.2, -31), (2.1, -30), (2.8, -29.1),
                               (3.7, -28.5)], 0.15),
    ('foso_cuesta', 'cuesta', [(3.7, -28.5), (3.85, -20.6), (5.2, -20.6)], 0.85),
    ('era_baja', 'era', [(-18.2, -7.9), (-17.1, -6.9), (-16.2, -5.9), (-15.2, -5), (-14.2, -3.9), (-13.2, -2.9)], 0.85),
    ('era_baja', 'era_norte', [(-21.9, -13.2), (-21.2, -11.6), (-20.1, -10.1), (-19.1, -9), (-18.2, -7.9)], 0.85),
    ('era_baja', 'era_norte_baja', [(-20.8, -15.4), (-21.9, -14.9), (-21.9, -13.2)], 0.85),
    ('era_norte_baja', 'era_norte', [(-28.3, -22), (-27.5, -19), (-27, -17), (-26.6, -15.2)], 0.15),
    ('aparcamiento_alto', 'aparcamiento', [(78.5, 109), (79.2, 112.5), (80.4, 116), (83.1, 121.4)], 0.5),
    ('fuente', 'carretera', [(-36.6, -77.2), (-30.3, -83.2), (-24.9, -89.2)], 0.0),
    ('huerta', 'carretera', [(-65.4, -31.6), (-67.3, -33.9), (-68.4, -29.5)], 0.0),
]
# ---------------------------------------------------------------------------------------------
# Arreglo planar en milímetros enteros
# ---------------------------------------------------------------------------------------------
class Plano:
    """Arreglo planar en milímetros enteros con ajuste de vértices y aristas próximos.

    Se le dan anillos cerrados (con etiqueta) y líneas abiertas; `resolver()` parte las aristas en
    cruces y vértices cercanos hasta que no queda ninguno, de modo que dos polígonos vecinos
    comparten exactamente los mismos vértices."""

    CV = 1000      # celda del índice de vértices (mm)
    CA = 3000      # celda del índice de aristas (mm)

    def __init__(self, tol_v=100, tol_a=80):
        self.X, self.Z = [], []
        self.tol_v, self.tol_a = tol_v, tol_a
        self.gv = defaultdict(list)
        self.anillos = []      # [etiqueta, [vértices]] cerrados (sin repetir el primero)
        self.lineas = []       # [etiqueta, [vértices]] abiertos

    def _cerca(self, x, z, tol):
        C = self.CV
        mejor, bd = -1, tol * tol + 0.5
        n = int(tol // C) + 1
        cx, cz = x // C, z // C
        for i in range(cx - n, cx + n + 1):
            for j in range(cz - n, cz + n + 1):
                for v in self.gv.get((i, j), ()):
                    d = (self.X[v] - x) ** 2 + (self.Z[v] - z) ** 2
                    if d < bd or (d == bd and v < mejor):
                        mejor, bd = v, d
        return mejor

    def vertice(self, x, z, tol=None):
        x, z = int(round(x)), int(round(z))
        v = self._cerca(x, z, self.tol_v if tol is None else tol)
        if v >= 0:
            return v
        v = len(self.X)
        self.X.append(x)
        self.Z.append(z)
        self.gv[(x // self.CV, z // self.CV)].append(v)
        return v

    @staticmethod
    def _limpia(vs, cerrado):
        """quita repetidos consecutivos y púas a-b-a."""
        out = []
        for v in vs:
            if out and out[-1] == v:
                continue
            out.append(v)
            while len(out) >= 3 and out[-1] == out[-3]:
                out.pop()
                out.pop()
        if cerrado:
            cambio = True
            while cambio and len(out) > 2:
                cambio = False
                if out[0] == out[-1]:
                    out.pop()
                    cambio = True
                elif out[-2] == out[0]:
                    out.pop()
                    out.pop()
                    cambio = True
                elif out[-1] == out[1]:
                    out.pop(0)
                    out.pop(0)
                    cambio = True
        return out

    def anillo(self, etiqueta, pts, tol=None):
        vs = self._limpia([self.vertice(x, z, tol) for x, z in pts], True)
        if len(vs) >= 3:
            self.anillos.append([etiqueta, vs])

    def linea(self, etiqueta, pts, tol=None):
        vs = self._limpia([self.vertice(x, z, tol) for x, z in pts], False)
        if len(vs) >= 2:
            self.lineas.append([etiqueta, vs])

    def _aristas(self):
        s = set()
        for _, vs in self.anillos:
            a = vs[-1]
            for b in vs:
                s.add((a, b) if a < b else (b, a))
                a = b
        for _, vs in self.lineas:
            for a, b in zip(vs, vs[1:]):
                s.add((a, b) if a < b else (b, a))
        return s

    def _celdas(self, a, b, C, margen):
        X, Z = self.X, self.Z
        x0, z0, x1, z1 = X[a], Z[a], X[b], Z[b]
        cx0, cx1 = (min(x0, x1) - margen) // C, (max(x0, x1) + margen) // C
        cz0, cz1 = (min(z0, z1) - margen) // C, (max(z0, z1) + margen) // C
        if (cx1 - cx0 + 1) * (cz1 - cz0 + 1) <= 9:
            for i in range(cx0, cx1 + 1):
                for j in range(cz0, cz1 + 1):
                    yield i, j
            return
        dx, dz = x1 - x0, z1 - z0
        L = math.hypot(dx, dz)
        r = C * 0.7072 + margen
        for i in range(cx0, cx1 + 1):
            for j in range(cz0, cz1 + 1):
                px, pz = (i + 0.5) * C - x0, (j + 0.5) * C - z0
                if abs(px * dz - pz * dx) <= r * L:
                    yield i, j

    def _iterar(self, aristas):
        """{arista: [vértices intermedios ordenados]}: vértices ajenos a < tol_a y cruces propios."""
        X, Z, gv, tol = self.X, self.Z, self.gv, self.tol_a
        cortes = defaultdict(set)
        for e in aristas:
            a, b = e
            x0, z0 = X[a], Z[a]
            dx, dz = X[b] - x0, Z[b] - z0
            l2 = dx * dx + dz * dz
            L = math.sqrt(l2)
            for c in self._celdas(a, b, self.CV, tol):
                for v in gv.get(c, ()):
                    if v == a or v == b:
                        continue
                    px, pz = X[v] - x0, Z[v] - z0
                    t = px * dx + pz * dz
                    if 0 < t < l2 and abs(px * dz - pz * dx) <= tol * L:
                        cortes[e].add(v)
        ga = defaultdict(list)
        for e in aristas:
            for c in self._celdas(e[0], e[1], self.CA, 0):
                ga[c].append(e)
        vistos = set()
        for lst in ga.values():
            n = len(lst)
            for i in range(n):
                a, b = lst[i]
                ax, az, bx, bz = X[a], Z[a], X[b], Z[b]
                for j in range(i + 1, n):
                    c, d = lst[j]
                    if a == c or a == d or b == c or b == d:
                        continue
                    k = (lst[i], lst[j])
                    if k in vistos:
                        continue
                    vistos.add(k)
                    cx, cz, dx, dz = X[c], Z[c], X[d], Z[d]
                    if max(ax, bx) < min(cx, dx) or max(cx, dx) < min(ax, bx) or \
                       max(az, bz) < min(cz, dz) or max(cz, dz) < min(az, bz):
                        continue
                    o1 = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
                    o2 = (bx - ax) * (dz - az) - (bz - az) * (dx - ax)
                    o3 = (dx - cx) * (az - cz) - (dz - cz) * (ax - cx)
                    o4 = (dx - cx) * (bz - cz) - (dz - cz) * (bx - cx)
                    if o1 and o2 and o3 and o4 and (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
                        t = o1 / (o1 - o2)
                        v = self.vertice(cx + (dx - cx) * t, cz + (dz - cz) * t, self.tol_a)
                        if v != a and v != b:
                            cortes[lst[i]].add(v)
                        if v != c and v != d:
                            cortes[lst[j]].add(v)
        out = {}
        for e, vs in cortes.items():
            a, b = e
            dx, dz = X[b] - X[a], Z[b] - Z[a]
            out[e] = [v for _, v in sorted(((X[v] - X[a]) * dx + (Z[v] - Z[a]) * dz, v) for v in vs)]
        return out

    def _sustituir(self, cortes):
        for grupo, cerrado in ((self.anillos, True), (self.lineas, False)):
            for it in grupo:
                vs, out = it[1], []
                n = len(vs)
                for i in range(n if cerrado else n - 1):
                    a, b = vs[i], vs[(i + 1) % n]
                    out.append(a)
                    out.extend(cortes.get((a, b), ()) if a < b else cortes.get((b, a), ())[::-1])
                if not cerrado:
                    out.append(vs[-1])
                it[1] = self._limpia(out, cerrado)
            grupo[:] = [it for it in grupo if len(it[1]) >= (3 if cerrado else 2)]

    def resolver(self, maxit=40):
        for k in range(maxit):
            c = self._iterar(self._aristas())
            if not c:
                return k
            self._sustituir(c)
        raise RuntimeError('el arreglo planar no converge')


class Subdivision:
    """Caras de un conjunto de aristas ya sin cruces. Semiarista (a, b): su cara queda siempre al
    mismo lado; los ciclos con área > 0 en (x, z) son caras y los demás, bordes de islas."""

    def __init__(self, X, Z, aristas):
        self.X, self.Z = X, Z
        grado = defaultdict(set)
        for a, b in aristas:
            grado[a].add(b)
            grado[b].add(a)
        aristas = set(aristas)
        cola = [v for v, s in grado.items() if len(s) == 1]      # poda de cabos sueltos
        while cola:
            v = cola.pop()
            if len(grado[v]) != 1:
                continue
            u = grado[v].pop()
            grado[u].discard(v)
            aristas.discard((v, u) if v < u else (u, v))
            if len(grado[u]) == 1:
                cola.append(u)
        self.aristas = aristas
        self.grado = {v: s for v, s in grado.items() if s}
        orden = {v: sorted(s, key=lambda u: math.atan2(Z[u] - Z[v], X[u] - X[v])) for v, s in self.grado.items()}
        pos = {(v, u): i for v, l in orden.items() for i, u in enumerate(l)}
        ciclo_de, ciclos = {}, []
        for a, b in sorted(aristas):
            for h in ((a, b), (b, a)):
                if h in ciclo_de:
                    continue
                k, cyc, x = len(ciclos), [], h
                while x not in ciclo_de:
                    ciclo_de[x] = k
                    cyc.append(x[0])
                    p, q = x
                    l = orden[q]
                    x = (q, l[pos[(q, p)] - 1])
                ciclos.append(cyc)
        self.ciclos = ciclos
        self.ar2 = [self._ar2(c) for c in ciclos]
        self._anidar(ciclo_de)

    def _ar2(self, cyc):
        X, Z, s, a = self.X, self.Z, 0, cyc[-1]
        for b in cyc:
            s += X[a] * Z[b] - X[b] * Z[a]
            a = b
        return s

    def _anidar(self, ciclo_de):
        """asigna cada ciclo no positivo (borde de una isla) a la cara que lo contiene; cara 0 = exterior."""
        X, Z = self.X, self.Z
        lista = sorted(self.aristas)
        padre = {}
        A = np.array(lista, dtype=np.int64)
        XA, ZA = np.array(X, dtype=np.int64), np.array(Z, dtype=np.int64)
        ax, az, bx, bz = XA[A[:, 0]], ZA[A[:, 0]], XA[A[:, 1]], ZA[A[:, 1]]
        # componente de cada vértice
        comp = {}
        for v in self.grado:
            if v in comp:
                continue
            comp[v] = v
            pila = [v]
            while pila:
                u = pila.pop()
                for w in self.grado[u]:
                    if w not in comp:
                        comp[w] = v
                        pila.append(w)
        ca = np.array([comp[a] for a, _ in lista], dtype=np.int64)
        for k, cyc in enumerate(self.ciclos):
            if self.ar2[k] > 0:
                continue
            v = min(cyc, key=lambda i: (X[i], Z[i]))
            # rayo hacia -x desde v (con la regla semiabierta en z)
            z = Z[v]
            m = ((az > z) != (bz > z)) & (ca != comp[v])
            idx = np.nonzero(m)[0]
            if len(idx) == 0:
                padre[k] = None
                continue
            xc = ax[idx] + (z - az[idx]) * (bx[idx] - ax[idx]) / (bz[idx] - az[idx])
            iz = xc < X[v]
            if not iz.any():
                padre[k] = None
                continue
            idx, xc = idx[iz], xc[iz]
            j = int(idx[int(np.argmax(xc))])
            a, b = lista[j]
            # la semiarista cuya cara queda hacia +x: en ciclos de área>0 en (x,z) el interior está a la
            # izquierda de (a,b) en ejes (x,z), es decir hacia +x cuando z decrece
            h = (a, b) if Z[a] > Z[b] else (b, a)
            padre[k] = ciclo_de[h]
        # resolver cadenas: hasta llegar a un ciclo positivo
        cara_de_ciclo, caras = {}, [[]]          # caras[0] = exterior: lista de ciclos
        for k in range(len(self.ciclos)):
            if self.ar2[k] > 0:
                cara_de_ciclo[k] = len(caras)
                caras.append([k])
        def busca(k):
            vis = set()
            while k is not None and self.ar2[k] <= 0:
                if k in vis:
                    return 0
                vis.add(k)
                k = padre[k]
            return 0 if k is None else cara_de_ciclo[k]
        for k in range(len(self.ciclos)):
            if self.ar2[k] <= 0:
                f = busca(k)
                cara_de_ciclo[k] = f
                caras[f].append(k)
        self.caras = caras
        self.cara = {h: cara_de_ciclo[k] for h, k in ciclo_de.items()}

    def area(self, f):
        return sum(self.ar2[k] for k in self.caras[f]) / 2e6

# ---------------------------------------------------------------------------------------------
# Partición del plano: partes, patios, tramos de calle, suelos y campo, sin solapes ni huecos
# ---------------------------------------------------------------------------------------------
def _es_rustica(ref):
    return ref.startswith('04004A')


def _anillo_suelo(g):
    if g and g[0] == 'circulo':
        _, cx, cz, r, n = g
        return [(cx + r * math.cos(2 * math.pi * k / n), cz + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return g


class Particion:
    """Caras etiquetadas del plano. `etq[f]` es una de:
      ('parte', id)      volumen construido del Catastro
      ('patio', ref)     parcela urbana sin construir en ese punto (patio, corral o solar)
      ('tramo', id)      calle: hueco público entre edificios, repartido por TRAMOS
      ('suelo', nombre)  zona digitalizada (SUELOS) sobre público o rústico
      ('rustica', ref)   parcela rústica;  ('libre', '')  público sin calle
      ('fuera', '')      más allá de AMBITO"""

    def __init__(self):
        A = Plano()
        self.info_parte, self.info_parcela = {}, {}
        x0, z0, x1, z1 = [round(v * 1000) for v in AMBITO]

        def toca(r):
            xs, zs = [p[0] for p in r], [p[1] for p in r]
            return min(xs) < x1 and max(xs) > x0 and min(zs) < z1 and max(zs) > z0

        for capa, clase, clave, info in (('catastro_partes', 'parte', 'id', self.info_parte),
                                         ('catastro_parcelas', 'parcela', 'ref', self.info_parcela)):
            for f in _capa(capa):
                p = f['properties']
                for poly in _anillos_mm(f['geometry']):
                    if toca(poly[0]):
                        info[p[clave]] = p
                        for r in poly:
                            A.anillo((clase, p[clave]), r)
        A.anillo(('ambito', ''), [(x0, z0), (x0, z1), (x1, z1), (x1, z0)], 0)
        # los vértices digitalizados a menos de 0,6 m de uno del Catastro se pegan a él
        for nombre, (_, _, g, _) in SUELOS.items():
            A.anillo(('suelo', nombre), [(x * 1000, z * 1000) for x, z in _anillo_suelo(g)], 600)
        for a, b in CORTES:
            A.linea('corte', [(a[0] * 1000, a[1] * 1000), (b[0] * 1000, b[1] * 1000)], 1600)
        self.iteraciones = A.resolver()

        mem = defaultdict(set)
        for et, vs in A.anillos:
            a = vs[-1]
            for b in vs:
                mem[(a, b) if a < b else (b, a)] ^= {et}
                a = b
        ar = {e for e, s in mem.items() if s}
        for _, vs in A.lineas:
            for a, b in zip(vs, vs[1:]):
                ar.add((a, b) if a < b else (b, a))
        S = Subdivision(A.X, A.Z, ar)
        crudo, self.incoherencias = self._paridad(S, mem)
        self.solapes = [(S.area(f), sorted(t[1] for t in s if t[0] == 'parte')) for f, s in crudo.items()
                        if sum(t[0] == 'parte' for t in s) > 1]
        orden = {n: i for i, n in enumerate(SUELOS)}
        etq = {}
        for f, s in crudo.items():
            partes = [t for t in s if t[0] == 'parte']
            parcelas = sorted(t[1] for t in s if t[0] == 'parcela')
            suelos = sorted((t[1] for t in s if t[0] == 'suelo'), key=orden.get)
            if ('ambito', '') not in s and not partes:
                etq[f] = ('fuera', '')
            elif partes:
                etq[f] = min(partes)
            elif parcelas and not _es_rustica(parcelas[0]) and not (suelos and SUELOS[suelos[-1]][3].get('urbana')):
                etq[f] = ('patio', parcelas[0])
            elif suelos:
                etq[f] = ('suelo', suelos[-1])
            elif parcelas:
                etq[f] = ('rustica', parcelas[0])
            else:
                etq[f] = ('publico', f)
        self.S, self.etq = S, etq
        self._asigna_tramos()
        self._funde_astillas()
        self._reconstruye()

    @staticmethod
    def _paridad(S, mem):
        ady = defaultdict(list)
        for e in S.aristas:
            f, g = S.cara[e], S.cara[(e[1], e[0])]
            ady[f].append((g, e))
            ady[g].append((f, e))
        etq, malas, cola = {0: frozenset()}, 0, deque([0])
        while cola:
            f = cola.popleft()
            for g, e in ady[f]:
                t = etq[f] ^ mem.get(e, set())
                if g not in etq:
                    etq[g] = frozenset(t)
                    cola.append(g)
                elif etq[g] != t:
                    malas += 1
        return etq, malas

    # -- localización -------------------------------------------------------------------------
    def _filas(self):
        S = self.S
        filas = defaultdict(list)
        for a, b in S.aristas:
            za, zb = S.Z[a], S.Z[b]
            if za == zb:
                continue
            if za < zb:
                a, b, za, zb = b, a, zb, za
            it = (S.X[a], za, S.X[b], zb, S.cara[(a, b)])       # recorrida hacia -z: la cara queda a +x
            for k in range(zb // 2000, za // 2000 + 1):
                filas[k].append(it)
        self.filas = {k: (np.array([t[:4] for t in v], float), [t[4] for t in v]) for k, v in filas.items()}

    def cara_en(self, x, z):
        """cara que contiene el punto (metros)."""
        x, z = x * 1000, z * 1000 + 0.137
        t = self.filas.get(int(z // 2000))
        if t is None:
            return 0
        A, caras = t
        m = (A[:, 1] > z) & (A[:, 3] <= z)
        i = np.nonzero(m)[0]
        if len(i) == 0:
            return 0
        xc = A[i, 0] + (z - A[i, 1]) * (A[i, 2] - A[i, 0]) / (A[i, 3] - A[i, 1])
        k = np.nonzero(xc < x)[0]
        return caras[i[k[np.argmax(xc[k])]]] if len(k) else 0

    # -- etiquetas ----------------------------------------------------------------------------
    def _asigna_tramos(self):
        """cada cara pública es del tramo cuyo eje recorre más metros dentro de ella."""
        self._filas()
        largo = defaultdict(Counter)
        for t, (_, eje, *_r) in TRAMOS.items():
            for (ax, az), (bx, bz) in zip(eje, eje[1:]):
                n = max(1, int(math.hypot(bx - ax, bz - az) / 0.25))
                for k in range(n):
                    u = (k + 0.5) / n
                    f = self.cara_en(ax + (bx - ax) * u, az + (bz - az) * u)
                    if self.etq[f][0] == 'publico':
                        largo[f][t] += 1
        for f, e in self.etq.items():
            if e[0] == 'publico':
                self.etq[f] = ('tramo', largo[f].most_common(1)[0][0]) if f in largo else ('libre', '')

    def _perimetro(self, S, f):
        return sum(math.hypot(S.X[c[i]] - S.X[c[i - 1]], S.Z[c[i]] - S.Z[c[i - 1]])
                   for k in S.caras[f] for c in (S.ciclos[k],) for i in range(len(c))) / 1000

    def _funde_astillas(self):
        """lo que deja una línea digitalizada junto a una fachada (más estrecho que 0,45 m) pasa al vecino."""
        S = self.S
        self.fundidas = []
        ABIERTO = ('tramo', 'suelo', 'rustica', 'libre')
        for vuelta in range(4):
            lados = defaultdict(Counter)
            for a, b in S.aristas:
                f, g = S.cara[(a, b)], S.cara[(b, a)]
                L = math.hypot(S.X[a] - S.X[b], S.Z[a] - S.Z[b]) / 1000
                if f != g:
                    lados[f][g] += L
                    lados[g][f] += L
            n = 0
            for f in range(1, len(S.caras)):
                e = self.etq[f]
                if e[0] not in ABIERTO:
                    continue
                a, p = S.area(f), self._perimetro(S, f)
                libre = e[0] == 'libre' and a < 60
                if not libre and (2 * a / p > 0.45 and a > 1.0):
                    continue
                cand = Counter()
                for g, L in lados[f].items():
                    if self.etq[g][0] in ABIERTO and self.etq[g] != e and self.etq[g][0] != 'libre':
                        cand[self.etq[g]] += L
                if any(self.etq[g] == e and g != f and S.area(g) > a for g in lados[f]):
                    continue
                if cand:
                    nueva = cand.most_common(1)[0][0]
                    self.fundidas.append((round(a, 2), round(2 * a / p, 2), e, nueva))
                    self.etq[f] = nueva
                    n += 1
            if not n:
                break

    def _reconstruye(self):
        """quita aristas entre caras de igual etiqueta y vértices alineados que ya no separan nada."""
        S, etq = self.S, self.etq
        grado = defaultdict(set)
        for a, b in S.aristas:
            if etq[S.cara[(a, b)]] != etq[S.cara[(b, a)]]:
                grado[a].add(b)
                grado[b].add(a)
        lado = {}
        for a, vs in grado.items():
            for b in vs:
                lado[(a, b)] = etq[S.cara[(a, b)]]
        X, Z = S.X, S.Z
        for v in sorted(grado):
            if len(grado[v]) != 2:
                continue
            a, b = grado[v]
            if b in grado[a]:
                continue
            dx, dz = X[b] - X[a], Z[b] - Z[a]
            L = math.hypot(dx, dz)
            if L == 0 or abs((X[v] - X[a]) * dz - (Z[v] - Z[a]) * dx) > 6 * L:
                continue
            grado[a].discard(v)
            grado[b].discard(v)
            grado[a].add(b)
            grado[b].add(a)
            lado[(a, b)], lado[(b, a)] = lado[(a, v)], lado[(b, v)]
            grado[v] = set()
        ar = {(a, b) for a, vs in grado.items() for b in vs if a < b}
        self.S = S = Subdivision(X, Z, ar)
        self.etq = {f: None for f in range(len(S.caras))}
        self.etq[0] = ('fuera', '')
        for a, b in S.aristas:
            for h in ((a, b), (b, a)):
                self.etq[S.cara[h]] = lado[h]
        self.caras_de = defaultdict(list)
        for f, e in self.etq.items():
            if f:
                self.caras_de[e].append(f)
        self._filas()

    # -- salida -------------------------------------------------------------------------------
    def ciclos_m(self, f):
        """[contorno, hueco...] de la cara f en índices de vértice; el contorno, con sum(x0*z1 - x1*z0) > 0."""
        S = self.S
        return [S.ciclos[k] for k in sorted(S.caras[f], key=lambda k: S.ar2[k] <= 0)]

    def anillos(self, f):
        S = self.S
        return [[(S.X[v] / 1000, S.Z[v] / 1000) for v in c] for c in self.ciclos_m(f)]

    def area_etq(self, e):
        return sum(self.S.area(f) for f in self.caras_de.get(e, ()))


@functools.lru_cache(None)
def particion():
    return Particion()


def _particion_nueva():
    return Particion()


@functools.lru_cache(None)
def particion():
    return _guardado('particion', _particion_nueva)


def donde(x, z):
    """Qué hay en un punto: ('parte', id), ('patio', ref), ('tramo', id), ('suelo', nombre), ('rustica', ref)..."""
    P = particion()
    return P.etq[P.cara_en(x, z)]


# ---------------------------------------------------------------------------------------------
# Resultado guardado en disco (se rehace al cambiar este archivo o los datos)
# ---------------------------------------------------------------------------------------------
_ENTRADAS = ('catastro_partes.geojson', 'catastro_edificios.geojson', 'catastro_parcelas.geojson',
             'catastro_direcciones.geojson', 'mdt01_600m.asc', 'mdt05_1205m.asc', 'mdt25_20km.asc', 'cubiertas.json')


@functools.lru_cache(None)
def _huella():
    h = hashlib.sha1(Path(__file__).read_bytes())
    for n in _ENTRADAS:
        r = DERIVADOS / n
        h.update(f'{n}:{r.stat().st_size if r.exists() else 0}'.encode())
    r = DERIVADOS / 'cubiertas.json'
    if r.exists():
        h.update(r.read_bytes())
    return h.hexdigest()[:12]


def _guardado(nombre, construye):
    """lee `nombre` de la caché o lo construye y lo guarda. Sin caché (ALB_SIN_CACHE=1 o disco de solo lectura) se calcula."""
    if os.environ.get('ALB_SIN_CACHE') == '1':
        return construye()
    ruta = CACHE / f'datos_{nombre}.pkl'
    try:
        with open(ruta, 'rb') as f:
            if f.read(12).decode('ascii', 'replace') == _huella():
                return pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ImportError, ValueError):
        pass
    v = construye()
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = CACHE / f'.datos_{nombre}_{os.getpid()}.tmp'
        with open(tmp, 'wb') as f:
            f.write(_huella().encode('ascii'))
            pickle.dump(v, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, ruta)
    except OSError:
        pass
    return v


# ---------------------------------------------------------------------------------------------
# Modelos de terreno: LiDAR de 1 m (REDIAM) en los 600 m centrales, MDT05 en 1,2 km y MDT25 en 20 km
# ---------------------------------------------------------------------------------------------
class _Malla:
    """MDT en ArcInfo ASCII, consultable en coordenadas del juego."""

    def __init__(self, nombre):
        with open(DERIVADOS / f'{nombre}.asc', encoding='ascii') as f:
            cab = [f.readline().split() for _ in range(6)]
            datos = np.array(f.read().split(), float)
        h = {k.lower(): float(v) for k, v in cab}
        self.nc, self.nf, self.paso = int(h['ncols']), int(h['nrows']), h['cellsize']
        medio = 0.0 if 'xllcenter' in h else self.paso / 2
        self.x0 = h.get('xllcorner', h.get('xllcenter')) + medio - ORIGEN_E                     # nodo (0, 0): NO
        self.z0 = -(h.get('yllcorner', h.get('yllcenter')) + medio + (self.nf - 1) * self.paso - ORIGEN_N)
        self.V = datos.reshape(self.nf, self.nc) - COTA

    def _ij(self, x, z):
        return (np.asarray(x, float) - self.x0) / self.paso, (np.asarray(z, float) - self.z0) / self.paso

    def bilineal(self, x, z):
        u, v = self._ij(x, z)
        i = np.clip(np.floor(u).astype(int), 0, self.nc - 2)
        j = np.clip(np.floor(v).astype(int), 0, self.nf - 2)
        a, b, V = np.clip(u - i, 0, 1), np.clip(v - j, 0, 1), self.V
        return (V[j, i] * (1 - a) + V[j, i + 1] * a) * (1 - b) + (V[j + 1, i] * (1 - a) + V[j + 1, i + 1] * a) * b

    def suave(self, x, z):
        """B-spline cúbico (C2, sin sobreoscilar; redondea algo las aristas del MDT)."""
        u, v = self._ij(x, z)
        u, v = np.clip(u, 0, self.nc - 1), np.clip(v, 0, self.nf - 1)
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        a, b = u - i, v - j

        def peso(t):
            return ((1 - t) ** 3 / 6, (3 * t ** 3 - 6 * t ** 2 + 4) / 6, (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6,
                    t ** 3 / 6)
        pa, pb, out = peso(a), peso(b), 0.0
        for k in range(4):
            fila = np.clip(j + k - 1, 0, self.nf - 1)
            out = out + pb[k] * sum(pa[m] * self.V[fila, np.clip(i + m - 1, 0, self.nc - 1)] for m in range(4))
        return out

    def borde(self, x, z):
        """metros que faltan hasta el borde de la malla (negativo: fuera)."""
        x, z = np.asarray(x, float), np.asarray(z, float)
        x1, z1 = self.x0 + (self.nc - 1) * self.paso, self.z0 + (self.nf - 1) * self.paso
        return np.minimum(np.minimum(x - self.x0, x1 - x), np.minimum(z - self.z0, z1 - z))


@functools.lru_cache(None)
def _lidar():
    return _sin_bultos(_Malla('mdt01_600m'))


# coches, sombrajos y restos de edificio que el LiDAR da por suelo junto a dos naves (centro y radio): tapaban las fachadas hasta 4 m
BULTOS = [(68.0, -106.0, 10.0), (98.0, 29.0, 13.0)]


def _sin_bultos(M):
    """el suelo no pasa del plano que ajusta la corona de alrededor."""
    j, i = np.mgrid[0:M.nf, 0:M.nc]
    X, Z = M.x0 + i * M.paso, M.z0 + j * M.paso
    for cx, cz, r in BULTOS:
        d = np.hypot(X - cx, Z - cz)
        m, c = d < r, (d >= r) & (d < r + 2.5)
        A, Y = np.stack([X[c] - cx, Z[c] - cz, np.ones(c.sum())], 1), M.V[c]
        for _ in range(6):                                          # sin los puntos que se salen (taludes, más coches)
            k = np.linalg.lstsq(A, Y, rcond=None)[0]
            e = np.abs(A @ k - Y)
            q = e < max(.2, 2 * e.mean())
            A, Y = A[q], Y[q]
        M.V[m] = np.minimum(M.V[m], k[0] * (X[m] - cx) + k[1] * (Z[m] - cz) + k[2] + .15)
    return M


@functools.lru_cache(None)
def _mdt05():
    return _Malla('mdt05_1205m')


@functools.lru_cache(None)
def _mdt25():
    return _Malla('mdt25_20km')


def _sm(a, b, t):
    """escalón suave (0 en a, 1 en b)."""
    t = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _escalar(f):
    """admite escalares o arrays; con escalares devuelve float."""
    @functools.wraps(f)
    def g(x, z):
        r = f(np.asarray(x, float), np.asarray(z, float))
        return float(r) if np.ndim(r) == 0 else r
    return g


@_escalar
def terreno_lidar(x, z):
    """Suelo LiDAR de 1 m tal cual, sin rasantes ni correcciones. Bajo las casas y en patios está interpolado."""
    return _lidar().bilineal(x, z)


def _mezcla(cerca, lejos, malla, x, z, a, b):
    """`cerca` lejos del borde de `malla` y `lejos` fuera, con transición entre a y b metros antes del borde."""
    w = _sm(a, b, malla.borde(x, z))
    if np.all(w >= 1):
        return cerca(x, z)
    if np.all(w <= 0):
        return lejos(x, z)
    return cerca(x, z) * w + lejos(x, z) * (1 - w)


@_escalar
def altura_fuera(x, z):
    """Relieve del entorno sin calles ni bancales: LiDAR de 1 m hasta ±295 m, MDT05 hasta ±600 m y MDT25 más allá,
    con transiciones suaves (sin escalón)."""
    fino, medio = _lidar(), _mdt05()
    return _mezcla(fino.suave, lambda a, b: _mezcla(medio.suave, _mdt25().suave, medio, a, b, 5.0, 120.0), fino, x, z, 2.0, 30.0)


@_escalar
def altura_horizonte(x, z):
    """Relieve para el fondo: coincide con altura_fuera() cerca y pasa al MDT25 (20 x 20 km) entre 480 y 595 m."""
    medio = _mdt05()
    return _mezcla(altura_fuera, _mdt25().suave, medio, x, z, 5.0, 120.0)


# ---------------------------------------------------------------------------------------------
# Ejes de calle centrados en el hueco real
# ---------------------------------------------------------------------------------------------
PUBLICO = ('tramo', 'suelo')


@functools.lru_cache(None)
def _paredes():
    """aristas que cierran el espacio público: (ax, az, bx, bz) en metros y tipo (1 edificio, 2 tapia o campo)."""
    P = particion()
    S, out, tipo = P.S, [], []
    for a, b in S.aristas:
        e, g = P.etq[S.cara[(a, b)]][0], P.etq[S.cara[(b, a)]][0]
        if (e in PUBLICO) != (g in PUBLICO):
            out.append((S.X[a] / 1000, S.Z[a] / 1000, S.X[b] / 1000, S.Z[b] / 1000))
            tipo.append(1 if 'parte' in (e, g) else 2)
    return np.array(out), np.array(tipo)


def _rayos(x, z, dx, dz, tope=14.0):
    """distancia de cada punto a la primera pared en la dirección (dx, dz); tope si no hay."""
    W, tipo = _paredes()
    x, z, dx, dz = (np.asarray(v, float) for v in (x, z, dx, dz))
    m = (np.maximum(W[:, 0], W[:, 2]) > x.min() - tope) & (np.minimum(W[:, 0], W[:, 2]) < x.max() + tope) & \
        (np.maximum(W[:, 1], W[:, 3]) > z.min() - tope) & (np.minimum(W[:, 1], W[:, 3]) < z.max() + tope)
    W, tipo = W[m], tipo[m]
    out, cual = np.full(len(x), tope), np.zeros(len(x), int)
    ex, ez = W[:, 2] - W[:, 0], W[:, 3] - W[:, 1]
    for k in range(0, len(x), 128):
        q = slice(k, k + 128)
        ax, az = W[None, :, 0] - x[q, None], W[None, :, 1] - z[q, None]
        den = dx[q, None] * ez - dz[q, None] * ex
        with np.errstate(divide='ignore', invalid='ignore'):
            t = (ax * ez - az * ex) / den
            u = (ax * dz[q, None] - az * dx[q, None]) / den
        t[(np.abs(den) < 1e-9) | (t <= 1e-6) | (u < -1e-9) | (u > 1 + 1e-9)] = np.inf
        i = np.argmin(t, 1)
        d = t[np.arange(len(i)), i]
        ok = d < tope
        out[q] = np.where(ok, d, tope)
        cual[q] = np.where(ok, tipo[i], 0)
    return out, cual


def _remuestrea(p, paso):
    """polilínea -> puntos equidistantes (~paso) con sus distancias acumuladas."""
    p = np.asarray(p, float)
    d = np.concatenate(([0], np.cumsum(np.hypot(*(p[1:] - p[:-1]).T))))
    ok = np.concatenate(([True], np.diff(d) > 1e-9))
    p, d = p[ok], d[ok]
    n = max(2, int(round(d[-1] / paso)) + 1)
    s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])], 1), s


def _tangente(p):
    t = np.gradient(p, axis=0)
    return t / np.hypot(t[:, 0], t[:, 1])[:, None]


def _alisa(p, sigma, paso):
    """gaussiana a lo largo de la polilínea con los extremos fijos."""
    r = max(1, int(3 * sigma / paso))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) * paso / sigma) ** 2)
    k /= k.sum()
    q = np.concatenate([2 * p[0] - p[r:0:-1], p, 2 * p[-1] - p[-2:-r - 2:-1]]) if len(p) > r else p
    if len(p) <= r:
        return p
    return np.stack([np.convolve(q[:, i], k, 'valid') for i in (0, 1)], 1)


def _penaliza(obs, peso, mu):
    """argmin sum w (f - o)^2 + sum mu (segunda diferencia de f)^2. Pentadiagonal en Python puro: evita LAPACK,
    que se atasca cuando otros procesos ocupan todos los núcleos. mu: escalar o uno por estación interior."""
    n = len(obs)
    w, o = [float(v) + 1e-9 for v in peso], [float(v) for v in obs]
    m = [float(mu)] * (n - 2) if np.isscalar(mu) else [float(v) for v in mu]
    d, e, f = w[:], [0.0] * n, [0.0] * n
    b = [x * y for x, y in zip(w, o)]
    for k in range(n - 2):
        q = m[k]
        d[k] += q
        d[k + 1] += 4 * q
        d[k + 2] += q
        e[k] -= 2 * q
        e[k + 1] -= 2 * q
        f[k] += q
    # LDL^T de semiancho 2: L con subdiagonales l1, l2
    l1, l2 = [0.0] * n, [0.0] * n
    for k in range(n):
        dk = d[k]
        if k + 1 < n:
            a, c = e[k] / dk, (f[k] / dk if k + 2 < n else 0.0)
            l1[k], l2[k] = a, c
            d[k + 1] -= a * e[k]
            b[k + 1] -= a * b[k]
            if k + 2 < n:
                e[k + 1] -= a * f[k]
                d[k + 2] -= c * f[k]
                b[k + 2] -= c * b[k]
    x = [0.0] * n
    for k in range(n - 1, -1, -1):
        v = b[k] / d[k]
        if k + 1 < n:
            v -= l1[k] * x[k + 1]
        if k + 2 < n:
            v -= l2[k] * x[k + 2]
        x[k] = v
    return np.array(x)


def _proyecta(p, x, z):
    """(distancia, s, punto) de (x, z) sobre la polilínea p (Nx2)."""
    a, b = p[:-1], p[1:]
    d = b - a
    l2 = np.maximum((d ** 2).sum(1), 1e-12)
    t = np.clip(((x - a[:, 0]) * d[:, 0] + (z - a[:, 1]) * d[:, 1]) / l2, 0, 1)
    q = a + d * t[:, None]
    e = np.hypot(q[:, 0] - x, q[:, 1] - z)
    k = int(np.argmin(e))
    L = np.concatenate(([0], np.cumsum(np.sqrt(l2))))
    return float(e[k]), float(L[k] + t[k] * math.sqrt(l2[k])), q[k]


def _cruce(p, q):
    """primer cruce de la polilínea p con q: (índice de tramo de p, punto) o None."""
    a, r = p[:-1, None], (p[1:] - p[:-1])[:, None]
    c, d = q[None, :-1], (q[1:] - q[:-1])[None]
    den = r[..., 0] * d[..., 1] - r[..., 1] * d[..., 0]
    with np.errstate(divide='ignore', invalid='ignore'):
        t = ((c[..., 0] - a[..., 0]) * d[..., 1] - (c[..., 1] - a[..., 1]) * d[..., 0]) / den
        u = ((c[..., 0] - a[..., 0]) * r[..., 1] - (c[..., 1] - a[..., 1]) * r[..., 0]) / den
    ok = (np.abs(den) > 1e-12) & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1)
    if not ok.any():
        return None
    i = int(np.nonzero(ok.any(1))[0][0])
    k = np.nonzero(ok[i])[0]
    tt = float(t[i, k].min())
    return i, p[i] + (p[i + 1] - p[i]) * tt


def _empalma(p, q, final):
    """lleva un extremo de p a la polilínea q: recorta si la cruza en los últimos 8 m o la alcanza por lo más corto."""
    if final:
        return _empalma(p[::-1], q, False)[::-1]
    n = int(np.searchsorted(np.cumsum(np.hypot(*(p[1:] - p[:-1]).T)), 8.0)) + 2
    c = _cruce(p[:n], q)
    if c:
        i, x = c
        resto = p[i + 1:]
        return np.concatenate([[x], resto]) if np.hypot(*(resto[0] - x)) > 1e-3 else resto
    return np.concatenate([[_proyecta(q, *p[0])[2]], p])


@functools.lru_cache(None)
def _ejes():
    """tramo -> puntos (Nx2) del eje cada ~1 m, ya centrado y empalmado con sus vecinos."""
    crudo = {}
    for t, (_, eje, _na, _mu, op) in TRAMOS.items():
        p, _ = _remuestrea(eje, 0.5)
        p = _alisa(p, 1.2, 0.5)
        if op.get('rec', True):
            for vuelta in range(3):
                n = _tangente(p)
                nx, nz = n[:, 1], -n[:, 0]                              # izquierda de la marcha
                di, _ = _rayos(p[:, 0], p[:, 1], nx, nz)
                dd, _ = _rayos(p[:, 0], p[:, 1], -nx, -nz)
                w = di + dd
                wm = np.median(w)
                peso = np.where(w < 1.5 * wm, 1.0, 0.02)
                f = _penaliza((di - dd) / 2, peso, 60.0)
                p = p + np.stack([nx, nz], 1) * f[:, None]
                p, _ = _remuestrea(p, 0.5)
        crudo[t] = _alisa(p, 1.0, 0.5)
    out = {}
    for t, (_, _e, nace, muere, op) in TRAMOS.items():
        p = crudo[t]
        if nace:
            p = _empalma(p, crudo[nace], False)
        if muere:
            p = _empalma(p, crudo[muere], True)
        out[t] = _remuestrea(p, 1.0)[0]
    return out

# ---------------------------------------------------------------------------------------------
# Rasantes: cota de cada eje, coherente en los cruces
# ---------------------------------------------------------------------------------------------
# Cotas de control: tramo -> [(x, z, cota, peso)]. Sustituyen al LiDAR donde este no ve el suelo.
CONTROLES = {
    'norte': [(-22, -35.5, 0.0, 1.0), (-25, -38.6, 0.45, 1.5), (-29, -42, 0.9, 1.5)],
    # callejón entre el muro de la placeta y las casas: el LiDAR mezcla la calle de arriba y la de abajo
    'era_baja': [(-12.4, -2.9, 4.15, 1.0), (-14.2, -5.0, 3.85, 1.0), (-16.1, -7.0, 3.6, 1.0), (-17.9, -9.0, 3.35, 1.0),
                 (-18.7, -10.4, 3.2, 1.0)],
    'era_rampa': [(-6.0, 6.8, 3.05, 1.0), (-5.2, 9.0, 2.45, 1.0), (-5.05, 11.0, 2.15, 1.0), (-5.0, 13.0, 2.0, 1.0)],
    # foto 047 (cámara de derived/vistas.json, pies de fachada a 3-9 m); coincide con el LiDAR del lado norte de la calle
    'virgen': [(-6.5, 92.2, 9.15, 1.0), (-5.5, 92.2, 8.85, 1.0), (-3.0, 92.2, 8.15, 1.0), (-0.45, 92.2, 7.42, 1.0), (2.0, 92.2, 6.62, 1.0)],
    'mirador': [(-27, -43, 0.8, 1.5), (-31, -42.5, 1.1, 1.5), (-36, -41.6, 1.5, 1.5)],
}
# polígonos donde el LiDAR no tiene puntos de suelo (interpola triángulos enormes) o ve otra cosa que la calle
LIDAR_CIEGO = [
    [(-58, -56), (-41, -58), (-21, -47), (-20.5, -33.5), (-27, -36), (-37.5, -38), (-49, -21), (-58, -24)],   # terrazas
    [(-6.5, -108.5), (4.5, -98.5), (11.5, -105.5), (0.5, -116.5)],                              # puente sobre el barranco
    [(-8.5, 91.7), (2.2, 91.7), (2.2, 94), (-8.5, 94)],                 # Virgen: mezcla el suelo con la casa del lado sur
]
_SIN_LIDAR = {'era_baja', 'era_rampa'}             # tramos en los que mandan los controles


# patios sin un solo punto de LiDAR (están detrás del graderío): cota por las terrazas y el mirador que tocan (foto 055)
COTA_PATIO = {'2673501WG7227S': 3.3, '2673506WG7227S': 2.0, '2673505WG7227S': 1.2}


def _ciego(x, z):
    m = np.zeros(np.shape(x), bool)
    for p in LIDAR_CIEGO:
        m |= _dentro_np([p], x, z)
    return m


def _dist_paredes(x, z, solo_edificio=True):
    """distancia de cada punto a la pared de edificio más próxima (m)."""
    W, tipo = _paredes()
    if solo_edificio:
        W = W[tipo == 1]
    x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
    d = W[:, 2:] - W[:, :2]
    l2 = np.maximum((d ** 2).sum(1), 1e-12)
    out = np.empty(len(x))
    for k in range(0, len(x), 256):
        q = slice(k, k + 256)
        ax, az = x[q, None] - W[:, 0], z[q, None] - W[:, 1]
        t = np.clip((ax * d[:, 0] + az * d[:, 1]) / l2, 0, 1)
        out[q] = np.sqrt(((ax - d[:, 0] * t) ** 2 + (az - d[:, 1] * t) ** 2).min(1))
    return out


class _Celdas:
    """Rejilla regular con la cara del plano que hay en el centro de cada celda."""

    def __init__(self, caja, h):
        self.x0, self.z0, x1, z1 = caja
        self.h, self.nx, self.nz = h, int(round((x1 - self.x0) / h)), int(round((z1 - self.z0) / h))
        S = particion().S
        A = np.array(sorted(S.aristas))
        X, Z = np.array(S.X) / 1000.0, np.array(S.Z) / 1000.0
        A = A[Z[A[:, 0]] != Z[A[:, 1]]]
        gira = Z[A[:, 0]] < Z[A[:, 1]]
        A[gira] = A[gira][:, ::-1]                              # recorrida hacia -z: su cara queda a +x
        cara = np.array([S.cara[(a, b)] for a, b in A.tolist()])
        xa, za, xb, zb = X[A[:, 0]], Z[A[:, 0]], X[A[:, 1]], Z[A[:, 1]]
        f0 = np.clip(np.ceil((zb - self.z0) / h - 0.5).astype(int), 0, self.nz)
        f1 = np.clip(np.ceil((za - self.z0) / h - 0.5).astype(int), 0, self.nz)
        n = np.maximum(f1 - f0, 0)
        k = np.repeat(np.arange(len(A)), n)
        f = f0[k] + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        z = self.z0 + (f + 0.5) * h
        x = xa[k] + (z - za[k]) * (xb[k] - xa[k]) / (zb[k] - za[k])
        c = np.maximum(np.ceil((x - self.x0) / h - 0.5).astype(int), 0)
        ok = c < self.nx
        k, f, x, c = k[ok], f[ok], x[ok], c[ok]
        o = np.lexsort((x, f))
        k, f, c = k[o], f[o], c[o]
        m = np.zeros(self.nx * self.nz, int)
        np.maximum.at(m, f * self.nx + c, np.arange(len(k)))
        self.cara = cara[k][np.maximum.accumulate(m)].reshape(self.nz, self.nx).astype(np.int16)

    def centros(self, i=None):
        """(x, z) del centro de las celdas de índice plano i (o de todas, en rejilla)."""
        if i is None:
            return np.meshgrid(self.x0 + (np.arange(self.nx) + 0.5) * self.h, self.z0 + (np.arange(self.nz) + 0.5) * self.h)
        return self.x0 + (i % self.nx + 0.5) * self.h, self.z0 + (i // self.nx + 0.5) * self.h

    def en(self, x, z):
        """cara en puntos sueltos (celda más próxima; fuera de la rejilla, 0)."""
        i, j = np.floor((x - self.x0) / self.h).astype(int), np.floor((z - self.z0) / self.h).astype(int)
        d = (i >= 0) & (i < self.nx) & (j >= 0) & (j < self.nz)
        return np.where(d, self.cara[np.where(d, j, 0), np.where(d, i, 0)], 0)


@functools.lru_cache(None)
def _celdas(h):
    return _Celdas(REJILLA, h)


def _calle_de(e):
    """calle a la que pertenece una etiqueta de cara, o None."""
    return TRAMOS[e[1]][0] if e[0] == 'tramo' else SUELOS[e[1]][1] if e[0] == 'suelo' else None


# suelos que no siguen la rasante de ninguna calle
_LADERA = {'barranco', 'rambla_molinos', 'talud', 'ribazo_cuesta', 'ladera_rambla', 'ladera_norte', 'ladera_virgen', 'rambla_baja'}
_NO_CALLE = _LADERA | {'muro_carretera', 'graderio_1', 'graderio_2', 'graderio_3', 'graderio_4', 'foso_cuesta'}


def _es_calle(e):
    return e[0] == 'tramo' or (e[0] == 'suelo' and e[1] not in _NO_CALLE)


@functools.lru_cache(None)
def _observaciones():
    """tramo -> (s, cota, peso): media del LiDAR a lo ancho del hueco de la calle, en cada punto del eje."""
    P, E, M, G = particion(), _ejes(), _lidar(), _celdas(0.25)
    es = np.array([f > 0 and _es_calle(P.etq[f]) for f in range(len(P.S.caras))])
    calle = np.array([_calle_de(P.etq[f]) or '' if f else '' for f in range(len(P.S.caras))])
    of = np.array([-2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0])
    out = {}
    for t, p in E.items():
        n = _tangente(p)
        X, Z = p[:, :1] + n[:, 1:] * of, p[:, 1:] - n[:, :1] * of
        f = G.en(X, Z)
        ok = es[f] & ((calle[f] == TRAMOS[t][0]) | (np.abs(of) < 0.1)) & ~_ciego(X, Z)
        d = _dist_paredes(X.ravel(), Z.ravel()).reshape(X.shape)
        w = ok * _sm(0.2, 1.3, d) / (1 + (of / 1.4) ** 2)
        L = M.bilineal(X, Z)
        W = np.maximum(w.sum(1), 1e-9)
        y = (w * L).sum(1) / W
        dis = np.sqrt((w * (L - y[:, None]) ** 2).sum(1) / W)
        s = np.concatenate(([0], np.cumsum(np.hypot(*(p[1:] - p[:-1]).T))))
        peso = np.minimum(1, W / 1.5) / (1 + (dis / 0.4) ** 2) * (W > 0.02)
        out[t] = s, y, peso * (0.0 if t in _SIN_LIDAR else 1.0)
    return out


@functools.lru_cache(None)
def _rasantes():
    """tramo -> {'p': Nx2, 's': N, 'y': N, 'pend': N}. Spline penalizada por tramo; los cruces, a la misma cota."""
    E, OB, M = _ejes(), _observaciones(), _lidar()
    M5 = _mdt05()
    R, nudos = {}, []
    for t, p in E.items():
        s, yo, wo = OB[t]
        ctl = [(_proyecta(p, x, z)[1], y, w) for x, z, y, w in CONTROLES.get(t, ())]
        y0 = np.where(_ciego(p[:, 0], p[:, 1]), M5.bilineal(p[:, 0], p[:, 1]), M.bilineal(p[:, 0], p[:, 1]))
        lc = TRAMOS[t][4].get('lc', 11.0)
        R[t] = {'p': p, 's': s, 'y': y0.copy(), 'base': y0, 'blando': np.full(len(s), 1e-4), 'yo': yo, 'wo': wo, 'ctl': ctl,
                'mu': (lc / (2 * math.pi)) ** 4, 'n': len(s)}
    for t, (_, _e, nace, muere, _o) in TRAMOS.items():
        for q, i in ((nace, 0), (muere, -1)):
            if q:
                x, z = E[t][i]
                nudos.append((t, i, q, _proyecta(E[q], x, z)[1]))
    boca = {}
    for t, i, q, sq in nudos:                       # metros del ramal que pisan la calle principal
        p, ancho = E[t] if i == 0 else E[t][::-1], 0
        for k in range(1, min(8, len(p) - 1)):
            if donde(*p[k]) == ('tramo', t):
                break
            ancho = k
        boca[(t, i)] = min(ancho, 4)

    def ajusta(t, dureza):
        r = R[t]
        n, s = r['n'], r['s']
        paso = s[1] - s[0]
        res = (r['y'] - r['yo']) / 0.5
        w = r['blando'] + r['wo'] / (1 + res * res)
        o = r['blando'] * r['base'] + (w - r['blando']) * np.where(r['wo'] > 0, r['yo'], 0)

        def pon(si, y, peso):
            u = min(max(si / paso, 0), n - 1 - 1e-9)
            k = int(u)
            for j, c in ((k, 1 - (u - k)), (k + 1, u - k)):
                if c > 0.02:
                    w[j] += peso * c
                    o[j] += peso * c * y
        for si, y, peso in r['ctl']:
            pon(si, y, peso)
        for a, i, q, sq in nudos:
            if a == t:
                y = float(np.interp(sq, R[q]['s'], R[q]['y']))
                pon(0 if i == 0 else s[-1], y, dureza)
                b = boca[(a, i)]
                for k in range(1, b + 1):            # dentro de la principal el ramal sigue la superficie de la principal
                    x, z = r['p'][k if i == 0 else -1 - k]
                    e = _proyecta(R[q]['p'], x, z)
                    pon(k * paso if i == 0 else s[-1] - k * paso, float(np.interp(e[1], R[q]['s'], R[q]['y'])), 1.0)
            elif q == t:
                pon(sq, float(R[a]['y'][i]), 0.3)
        r['y'] = _penaliza(o / np.maximum(w, 1e-12), w, r['mu'])

    for vuelta in range(10):
        for t in R:
            ajusta(t, 4.0)
    orden, hechos = [], set()
    while len(orden) < len(R):                       # al final: principales primero y ramales clavados a ellas
        antes = len(orden)
        for t, (_, _e, na, mu, _o) in TRAMOS.items():
            if t not in hechos and all(q is None or q in hechos for q in (na, mu)):
                orden.append(t)
                hechos.add(t)
        if len(orden) == antes:
            t = next(t for t in TRAMOS if t not in hechos)
            orden.append(t)
            hechos.add(t)
    for vuelta in range(3):
        for t in orden:
            ajusta(t, 1e6)
    for r in R.values():
        r['pend'] = np.gradient(r['y'], r['s'])
    R['_nudos'] = nudos
    return R


# ---------------------------------------------------------------------------------------------
# Superficie del suelo
# ---------------------------------------------------------------------------------------------
def _vecinos(num, nx, idx):
    """índices (en la lista de incógnitas) de los 4 vecinos de cada celda idx; -1 si no son del dominio."""
    n = num.size
    out = []
    for d, ok in ((1, idx % nx < nx - 1), (-1, idx % nx > 0), (nx, idx < n - nx), (-nx, idx >= nx)):
        v = np.full(len(idx), -1)
        v[ok] = num[idx[ok] + d]
        out.append(v)
    return np.array(out)


def _relaja(y, vec, libre, color, w=0.0, yd=0.0, fuente=0.0, vueltas=200, om=1.6):
    """Gauss-Seidel sobrerrelajado rojo-negro de laplaciano(y) = fuente con dato blando (peso w hacia yd). Los bordes sin
    vecino no dejan pasar pendiente. y se modifica en el sitio."""
    m = vec >= 0
    grupos = []
    for c in (0, 1):
        k = np.flatnonzero(libre & (color == c))
        mk, vk = m[:, k].astype(float), np.where(m[:, k], vec[:, k], k)
        wk = w[k] if np.ndim(w) else np.full(len(k), w)
        dk = wk * (yd[k] if np.ndim(yd) else yd) - (fuente[k] if np.ndim(fuente) else fuente)
        grupos.append((k, mk, vk, dk, 1.0 / np.maximum(mk.sum(0) + wk, 1e-9), mk.sum(0) + wk > 0))
    for v in range(vueltas):
        for k, mk, vk, dk, inv, ok in grupos:
            q = (mk[0] * y[vk[0]] + mk[1] * y[vk[1]] + mk[2] * y[vk[2]] + mk[3] * y[vk[3]] + dk) * inv
            y[k] += om * (np.where(ok, q, y[k]) - y[k])
    return y


def _extiende(V, m, vueltas, dentro_de=None):
    """prolonga los valores V[m] hacia las celdas vecinas, `vueltas` celdas más allá (media de los 8 vecinos conocidos).
    Devuelve el número de vuelta en que se rellenó cada celda (0 = conocida, -1 = no alcanzada)."""
    nz, nx = m.shape
    v = np.pad(np.where(m, V, 0.0), 1)
    k = np.pad(m, 1).copy()
    pasos = np.where(m, 0, -1)
    d8 = [1, -1, nx + 2, -nx - 2, nx + 3, nx + 1, -nx - 1, -nx - 3]
    vf, kf = v.ravel(), k.ravel()
    perm = np.pad(np.ones_like(m) if dentro_de is None else dentro_de, 1).ravel()
    frente = np.flatnonzero(kf)
    for t in range(1, vueltas + 1):
        c = np.unique(np.concatenate([frente + d for d in d8]))
        c = c[perm[c] & ~kf[c]]
        if not len(c):
            break
        kk = np.array([kf[c + d] for d in d8], float)
        vv = np.array([vf[c + d] for d in d8])
        vf[c] = (kk * vv).sum(0) / np.maximum(kk.sum(0), 1)
        kf[c] = True
        pasos[c // (nx + 2) - 1, c % (nx + 2) - 1] = t
        frente = c
    V[...] = v[1:-1, 1:-1]
    return pasos


def _corta_barreras(G, vec, idx):
    """quita el vínculo entre celdas vecinas de zonas distintas separadas por una línea de BARRERAS. Devuelve las celdas
    que tocan una barrera."""
    P = particion()
    X, Z = G.centros(idx)
    cara = G.cara.ravel()[idx]
    toca = np.zeros(len(idx), bool)
    nombre = np.array([P.etq[f][1] if f else '' for f in range(len(P.S.caras))])
    paso = ((G.h, 0), (-G.h, 0), (0, G.h), (0, -G.h))
    for za, zb, linea, _ in BARRERAS:
        fa, fb = np.isin(cara, np.flatnonzero(nombre == za)), np.isin(cara, np.flatnonzero(nombre == zb))
        for d, (dx, dz) in enumerate(paso):
            v = vec[d]
            c = np.flatnonzero((v >= 0) & ((fa & fb[v]) | (fb & fa[v])))
            if not len(c):
                continue
            px, pz = X[c] + dx / 2, Z[c] + dz / 2
            dis = np.full(len(c), 9.0)
            for (ax, az), (bx, bz) in zip(linea, linea[1:]):
                ux, uz = bx - ax, bz - az
                t = np.clip(((px - ax) * ux + (pz - az) * uz) / (ux * ux + uz * uz), 0, 1)
                dis = np.minimum(dis, np.hypot(ax + ux * t - px, az + uz * t - pz))
            c = c[dis < 0.55]
            toca[c] = True
            vec[d, c] = -1
    return toca


class _Relieve:
    """Alturas del suelo terminado. Capa C: calles y plazas (continua, prolongada bajo las casas); capa T: terreno natural
    cosido a las calles; y un plano por patio o bancal. Cada cara del plano dice cuál usa."""
    CALLE, TERRENO, PLANO, PROPIA, CASA = 0, 1, 2, 3, 4

    def __init__(self):
        P = particion()
        n = len(P.S.caras)
        self.fina = _celdas(0.25)
        G = self.G = _celdas(0.5)
        self.sup = np.zeros(n, np.int8)
        self.coef = np.zeros((n, 4))                     # a, b, c del plano y alto añadido
        etq = [P.etq[f] for f in range(n)]
        self.calle = np.array([f > 0 and _es_calle(etq[f]) for f in range(n)])
        for f in range(n):
            e = etq[f]
            if e[0] == 'suelo':
                op = SUELOS[e[1]][3]
                if 'cota' in op:
                    self.sup[f], self.coef[f, :3] = self.PLANO, op['cota']
                self.coef[f, 3] = op.get('alto', 0.0)
            if e[0] in ('rustica', 'libre', 'fuera') or (e[0] == 'suelo' and e[1] in _LADERA):
                self.sup[f] = self.TERRENO
        self._capa_calles(P, etq)
        self._capa_terreno(P, etq)
        self._muro(P, etq)
        self._patios(P, etq)
        self._casas(P, etq)
        del self.dom

    # -- calles ---------------------------------------------------------------------------------
    def _capa_calles(self, P, etq):
        G, R = self.G, _rasantes()
        nx = G.nx
        paso = [f for f in range(len(etq)) if etq[f] in PASOS_CARA]
        dom = self.calle[G.cara] | np.isin(G.cara, paso)
        idx = np.flatnonzero(dom)
        num = np.full(dom.size, -1)
        num[idx] = np.arange(len(idx))
        cara = G.cara.ravel()[idx]
        X, Z = G.centros(idx)
        # celdas pegadas a los ejes: su cota es la rasante en su proyección exacta
        calle = [_calle_de(e) for e in etq]
        tr = [t for t in R if t[0] != '_']
        deja = np.zeros((len(tr), len(etq)), bool)
        for i, t in enumerate(tr):
            for f in range(1, len(etq)):
                deja[i, f] = calle[f] == TRAMOS[t][0] or (etq[f] in PASOS_CARA and PASOS_CARA[etq[f]] == t)
        ax, az, bx, bz, ya, yb, it = [], [], [], [], [], [], []
        for i, t in enumerate(tr):
            p, y = R[t]['p'], R[t]['y']
            ax += [p[:-1, 0]]
            az += [p[:-1, 1]]
            bx += [p[1:, 0]]
            bz += [p[1:, 1]]
            ya += [y[:-1]]
            yb += [y[1:]]
            it += [np.full(len(p) - 1, i)]
        ax, az, bx, bz, ya, yb, it = (np.concatenate(v) for v in (ax, az, bx, bz, ya, yb, it))
        q = np.arange(-3, 4)
        ci, cj = np.floor(((ax + bx) / 2 - G.x0) / G.h).astype(int), np.floor(((az + bz) / 2 - G.z0) / G.h).astype(int)
        I = (ci[:, None, None] + q[None, None, :]) * np.ones((1, 7, 1), int)
        J = (cj[:, None, None] + q[None, :, None]) * np.ones((1, 1, 7), int)
        S = np.repeat(np.arange(len(ax)), 49)
        I, J = I.ravel(), J.ravel()
        ok = (I >= 0) & (I < nx) & (J >= 0) & (J < G.nz)
        S, I, J = S[ok], I[ok], J[ok]
        c = num[J * nx + I]
        ok = c >= 0
        S, c = S[ok], c[ok]
        ok = deja[it[S], cara[c]]
        S, c = S[ok], c[ok]
        dx, dz = bx[S] - ax[S], bz[S] - az[S]
        u = ((X[c] - ax[S]) * dx + (Z[c] - az[S]) * dz) / np.maximum(dx * dx + dz * dz, 1e-12)
        ini, fin = np.r_[True, it[1:] != it[:-1]][S], np.r_[it[1:] != it[:-1], True][S]
        ok = (~ini | (u > -0.02)) & (~fin | (u < 1.02))           # más allá de los extremos del eje, nada
        u = np.clip(u, 0, 1)
        d = np.hypot(ax[S] + dx * u - X[c], az[S] + dz * u - Z[c])
        ok &= d < 0.62
        S, c, u, d = S[ok], c[ok], u[ok], d[ok]
        o = np.lexsort((d, c))
        S, c, u, d = S[o], c[o], u[o], d[o]
        w = 1.0 / (d + 0.02) ** 2                                   # si hay dos ejes a mano, manda el más cercano
        N = len(idx)
        sw = np.bincount(c, w, N)
        y = np.bincount(c, w * (ya[S] + (yb[S] - ya[S]) * u), N) / np.maximum(sw, 1e-12)
        fijo = sw > 0
        # primera aproximación: valor del eje más cercano
        V = np.zeros(dom.size)
        V[idx] = y
        V = V.reshape(dom.shape)
        mf = np.zeros(dom.size, bool)
        mf[idx[fijo]] = True
        lej = _extiende(V, mf.reshape(dom.shape), 400, dom).ravel()[idx]
        sin = lej < 0                                               # trozos de calle sin eje: LiDAR
        y = V.ravel()[idx]
        yl = _lidar().suave(X, Z)
        y[sin] = yl[sin]
        vec = _vecinos(num, nx, idx)
        barrera = _corta_barreras(G, vec, idx)
        color = (idx % nx + idx // nx) % 2
        y = _relaja(y, vec, ~fijo, color, vueltas=160, om=1.75)
        # bombeo: la calzada sube un poco del eje a las casas (aguas al centro) o al revés en carretera
        medio = np.zeros(N)
        for i, t in enumerate(tr):
            b = TRAMOS[t][4].get('bombeo', 0.022)
            m = np.array([calle[f] == TRAMOS[t][0] and etq[f][0] == 'tramo' for f in range(len(etq))])
            if b and TRAMOS[t][4].get('rec', True):
                medio[m[cara]] = b
        # a más de un metro de paredes y desniveles manda el LiDAR (peraltes, placetas, rampas); pegado a ellas está falseado
        # porque el modelo se interpola por debajo de las casas
        borde = ~dom
        borde.ravel()[idx[barrera]] = True
        lejos = _extiende(np.zeros(dom.shape), borde, 14).ravel()[idx].astype(float)
        ab = np.where(lejos < 0, 15, lejos) * G.h
        cie = _ciego(X, Z) | np.isin(cara, [f for f in range(len(etq)) if etq[f][1] in ('pie_muro', 'acera_huerta', 'mirador', 'era_baja', 'era_rampa')])
        w = 0.10 * _sm(0.7, 1.9, ab) * ~cie / (1 + ((yl - y) / 0.9) ** 2)
        w[sin & ~cie] = 0.3
        anch = np.clip(ab, 0.5, 2.5)
        fuente = 2 * medio / anch * (G.h ** 2) * 0.5
        y = _relaja(y, vec, ~fijo, color, w, yl, fuente, vueltas=160, om=1.75)
        C = np.zeros(dom.size)
        C[idx] = y
        C = C.reshape(dom.shape)
        base = C.copy()
        _extiende(C, dom, 70)
        self.C = C.astype(np.float32)
        self.dom, self.B = dom, self.C
        self._propias(base, idx, vec, cara, np.unique(cara[barrera]))

    def _propias(self, base, idx, vec, cara, caras):
        """las zonas que tocan un muro interior llevan su propia copia de alturas, para que al muestrear junto al muro no se
        mezclen los dos lados: sus celdas, las vecinas a las que se llega sin cruzarlo y, detrás del muro, su prolongación."""
        G = self.G
        self.propia = {}
        for f in caras.tolist():
            v = cara == f
            for _ in range(5):                                      # celdas alcanzables sin cruzar muros
                q = np.unique(vec[:, v])
                w = v.copy()
                w[q[q >= 0]] = True
                v = w
            m = np.zeros(G.nx * G.nz, bool)
            m[idx[v]] = True
            m = m.reshape(G.nz, G.nx)
            jj, ii = np.nonzero(m)
            j0, j1, i0, i1 = max(0, jj.min() - 6), jj.max() + 7, max(0, ii.min() - 6), ii.max() + 7
            V, k = base[j0:j1, i0:i1].copy(), m[j0:j1, i0:i1]
            _extiende(V, k, 6)
            self.propia[f] = i0, j0, V.astype(np.float32)
            self.sup[f] = self.PROPIA

    # -- terreno --------------------------------------------------------------------------------
    def _capa_terreno(self, P, etq):
        G = self.G
        X, Z = G.centros()
        T = altura_fuera(X, Z)
        # cosido: donde la calle y el terreno casi coinciden, el terreno se acerca a la calle en los últimos 3,5 m
        ter = np.isin(G.cara, np.flatnonzero(self.sup == self.TERRENO))
        dif = self.C - T
        cal = self.dom & (np.abs(dif) < 1.0)
        D = np.where(cal, dif, 0.0)
        p = _extiende(D, cal, 8, ter)
        T = T + np.where(ter & (p > 0), D * _sm(9, 0, p), 0.0)
        # el MDT funde el escalón de la plaza con el talud: en la esquina con la casa subía un pico de tierra de 6 m. Allí manda el plano de la ladera
        L = 5.8 + 0.75 * (X + 79.0) + 0.45 * (Z - 52.0)
        w = _sm(3.0, 0.0, np.hypot(np.maximum(0, np.abs(X + 74.7) - 3.8), np.maximum(0, np.abs(Z - 51.6) - 4.6)))
        T = T - w * np.maximum(0.0, T - L)
        self.T = T.astype(np.float32)

    # -- franja del muro de la carretera -----------------------------------------------------------
    def _muro(self, P, etq):
        """dentro del espesor del muro el suelo pasa del pie a la coronación (lo tapa el muro)."""
        fs = [f for f in range(len(etq)) if etq[f] == ('suelo', 'muro_carretera')]
        for f in fs:
            self.sup[f] = self.TERRENO
        G = self.G
        m = np.isin(G.cara, fs)
        if not m.any():
            return
        Y = np.where(self.dom, self.C, self.T).astype(float)
        for f in range(len(etq)):
            if self.sup[f] == self.PLANO:
                k = G.cara == f
                X, Z = G.centros(np.flatnonzero(k.ravel()))
                Y[k] = self.coef[f, 0] + self.coef[f, 1] * X + self.coef[f, 2] * Z
        for _ in range(60):
            Y[m] = (np.roll(Y, 1, 0) + np.roll(Y, -1, 0) + np.roll(Y, 1, 1) + np.roll(Y, -1, 1))[m] / 4
        self.T[m] = Y[m]

    # -- patios ---------------------------------------------------------------------------------
    def _patios(self, P, etq):
        """cada patio es un bancal: casi llano, a la cota mediana del LiDAR dentro de él; los solares grandes siguen el terreno."""
        G = self.G
        M = _lidar()
        toca = defaultdict(list)                                 # patio -> puntos de su linde con la calle
        S = P.S
        for a, b in S.aristas:
            for h in ((a, b), (b, a)):
                f, g = S.cara[h], S.cara[h[::-1]]
                if etq[f][0] == 'patio' and self.calle[g]:
                    x0, z0, x1, z1 = S.X[a] / 1000, S.Z[a] / 1000, S.X[b] / 1000, S.Z[b] / 1000
                    k = max(1, int(math.hypot(x1 - x0, z1 - z0) / 0.8))
                    toca[f] += [(x0 + (x1 - x0) * (i + 0.5) / k, z0 + (z1 - z0) * (i + 0.5) / k) for i in range(k)]
        orden = np.argsort(G.cara.ravel(), kind='stable')
        ord_c = G.cara.ravel()[orden]
        self.info_patio = {}
        for f in range(1, len(etq)):
            if etq[f][0] != 'patio':
                continue
            i0, i1 = np.searchsorted(ord_c, [f, f + 1])
            i = orden[i0:i1]
            if len(i):
                x, z = G.centros(i)
            else:
                r = np.array(P.anillos(f)[0])
                x, z = np.array([r[:, 0].mean()]), np.array([r[:, 1].mean()])
            y = M.bilineal(x, z)
            if etq[f][1] in COTA_PATIO:
                y = np.full(len(x), COTA_PATIO[etq[f][1]])
            area = S.area(f)
            rango = float(np.percentile(y, 90) - np.percentile(y, 10))
            borde = None
            if toca[f]:
                q = np.array(toca[f])
                borde = self._bil(self.C, q[:, 0], q[:, 1])
            if area > 110 and rango > 1.0:
                self.sup[f] = self.TERRENO
                self.info_patio[f] = ('solar', float(np.median(y)))
                continue
            y0 = float(np.median(y))
            if borde is not None and abs(np.median(borde) - y0) < 0.6:
                y0 = float(np.median(borde))
            b = c = 0.0
            if len(i) > 30:                                      # inclinación real, sin pasar del 5 %
                A = np.stack([x - x.mean(), z - z.mean()], 1)
                g = np.linalg.solve(A.T @ A + np.eye(2) * 1e-3, A.T @ (y - y.mean()))
                k = min(1.0, 0.05 / max(1e-9, float(np.hypot(*g))))
                b, c = float(g[0] * k), float(g[1] * k)
            self.sup[f] = self.PLANO
            self.coef[f, :3] = y0 - b * float(x.mean()) - c * float(z.mean()), b, c
            self.info_patio[f] = ('patio', y0)

    def _casas(self, P, etq):
        """bajo las casas: el primer metro prolonga el suelo de al lado y más adentro baja hasta la cota más baja del entorno,
        para que nada asome por encima de la calle de abajo."""
        G = self.G
        parte = np.array([e[0] == 'parte' and e not in PASOS_CARA for e in etq])
        self.sup[parte] = self.CASA
        casa = parte[G.cara]
        X, Z = G.centros(np.arange(G.nx * G.nz))
        f = G.cara.ravel().astype(int)
        Y = np.zeros(X.shape)
        fuera = ~casa.ravel()
        Y[fuera] = self.en_cara(f[fuera], X[fuera], Z[fuera])
        Y = Y.reshape(G.cara.shape)
        cerca = Y.copy()
        d = _extiende(cerca, ~casa, 40, casa)
        bajo = np.where(casa, np.where(d >= 0, cerca, 0), Y)
        for _ in range(40):
            v = np.pad(bajo, 1, mode='edge')
            m = np.minimum(np.minimum(v[:-2, 1:-1], v[2:, 1:-1]), np.minimum(v[1:-1, :-2], v[1:-1, 2:])) + 0.04
            bajo = np.where(casa, np.minimum(bajo, m), bajo)
        self.B = np.where(casa, cerca + (bajo - cerca) * _sm(2.4, 5.0, d), Y).astype(np.float32)

    # -- consulta -------------------------------------------------------------------------------
    def _bil(self, V, x, z, i0=0, j0=0):
        G = self.G
        nz, nx = V.shape
        u, v = (x - G.x0) / G.h - 0.5 - i0, (z - G.z0) / G.h - 0.5 - j0
        i, j = np.clip(u.astype(int), 0, nx - 2), np.clip(v.astype(int), 0, nz - 2)
        a, b = u - i, v - j
        k = j * nx + i
        V = V.ravel()
        return (V[k] * (1 - a) + V[k + 1] * a) * (1 - b) + (V[k + nx] * (1 - a) + V[k + nx + 1] * a) * b

    def en_cara(self, f, x, z):
        """cota de la superficie de la cara f (escalar o array) en (x, z), aunque el punto caiga algo fuera de ella."""
        s = self.sup[f]
        y = np.empty(x.shape)
        for k in (0, 1, 2, 3, 4):
            m = np.broadcast_to(s == k, x.shape)
            if not m.any():
                continue
            t = slice(None) if m.all() else m
            ff = np.broadcast_to(f, x.shape)[t]
            if k == 2:
                c = self.coef[ff]
                y[t] = c[:, 0] + c[:, 1] * x[t] + c[:, 2] * z[t] + c[:, 3]
            elif k == 3:
                xt, zt = np.broadcast_to(x, x.shape)[t], np.broadcast_to(z, x.shape)[t]
                yt = np.empty(xt.shape)
                for g in np.unique(ff):
                    i0, j0, V = self.propia[int(g)]
                    q = ff == g
                    yt[q] = self._bil(V, xt[q], zt[q], i0, j0) + self.coef[g, 3]
                y[t] = yt
            else:
                y[t] = self._bil((self.C, self.T, None, None, self.B)[k], x[t], z[t]) + self.coef[ff, 3]
        return y

    def dentro(self, x, z):
        G = self.G
        m = 0.6
        return (x > G.x0 + m) & (x < G.x0 + G.nx * G.h - m) & (z > G.z0 + m) & (z < G.z0 + G.nz * G.h - m)


@functools.lru_cache(None)
def _relieve():
    return _guardado('relieve', _Relieve)


def _nivela_muro(y, x, z, cara):
    """El relieve de 1 m mezcla la calzada con el hoyo de la fuente, y al pie de la punta norte de su muro el asfalto se hundía 70 cm en una
    canal. Ahí manda la calzada: casi plana hasta el muro (foto 013). cara: la de cada punto, o None si todos son de la carretera."""
    m = (x > -33.0) & (x < -19.0) & (z > -94.0) & (z < -82.0)
    if not m.any():
        return y
    if cara is not None:
        m &= np.asarray(cara) == zona('carretera').cara
    dx, dz = x[m] + 24.70, z[m] + 88.70                       # marco del muro (fuente.F0): u a lo largo, w hacia la fuente
    u, w = -.71683 * dx + .69725 * dz, -.69725 * dx - .71683 * dz
    ref = -12.885 - .015 * (4.0 + w)
    k = np.where(u < 0, np.clip(-w / 1.2, 0, 1), 1.0) * np.clip((u + 5.5) / 1.5, 0, 1) * (w > -4.2)
    y = np.array(y, float)
    y[m] += k * np.maximum(0, ref - y[m])
    return y


@_escalar
def altura(x, z):
    """Cota (m) del suelo terminado del juego: rasante de calle con bombeo, patios, bancales, tablero de la carretera y, fuera
    de todo eso, el terreno. Escalar o arrays. En el borde entre dos suelos a distinta cota gana el que tiene el centro de
    la celda de 25 cm; para dibujar una zona concreta hasta su borde exacto, usar altura_zona(). Bajo las casas devuelve
    la calle prolongada. En la escalinata es la rampa que pasa por el canto de los peldaños."""
    R = _relieve()
    x, z = np.broadcast_arrays(x, z)
    forma, x, z = x.shape, x.ravel(), z.ravel()
    d = R.dentro(x, z)
    if d.all():
        f = R.fina.en(x, z)
        return _nivela_muro(R.en_cara(f, x, z), x, z, f).reshape(forma)
    y = np.empty(x.shape)
    f = R.fina.en(x[d], z[d])
    y[d] = _nivela_muro(R.en_cara(f, x[d], z[d]), x[d], z[d], f)
    y[~d] = altura_fuera(x[~d], z[~d])
    return y.reshape(forma)


def altura_zona(zid, x, z):
    """Cota de la superficie de una zona de zonas_suelo() (por su id) en (x, z), prolongada un poco más allá de su borde:
    es lo que hay que usar para mallar cada zona por separado, porque en los bordes con escalón altura() es ambigua."""
    R = _relieve()
    f = zona(zid).cara
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    y = R.en_cara(np.int64(f), x.ravel(), z.ravel())
    if zid == 'carretera':
        y = _nivela_muro(y, x.ravel(), z.ravel(), None)
    y = y.reshape(x.shape)
    return float(y) if y.ndim == 0 else y


def normal_suelo(x, z, d=0.3):
    """Normal unitaria (nx, ny, nz) del suelo terminado; arrays -> (..., 3)."""
    R = _relieve()
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    X, Z = x.ravel(), z.ravel()
    ok = R.dentro(X, Z)
    f = R.fina.en(X, Z)
    g = []
    for dx, dz in ((d, 0), (-d, 0), (0, d), (0, -d)):
        y = np.empty(X.shape)
        if ok.any():
            y[ok] = R.en_cara(f[ok], X[ok] + dx, Z[ok] + dz)
        if not ok.all():
            y[~ok] = altura_fuera(X[~ok] + dx, Z[~ok] + dz)
        g.append(y)
    n = np.stack([-(g[0] - g[1]) / (2 * d), np.ones(len(X)), -(g[2] - g[3]) / (2 * d)], -1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    return n.reshape(x.shape + (3,))


# ---------------------------------------------------------------------------------------------
# Edificios
# ---------------------------------------------------------------------------------------------
# paso cubierto bajo un edificio: cara del plano -> tramo cuya rasante sigue el suelo de debajo
PASO_AYTO = '2672407WG7227S_part1'
PASOS_CARA = {('parte', PASO_AYTO): 'paso'}

ALTO_PLANTA = 2.75
# altura de alero (m sobre el umbral) medida en las fotos con las cámaras de derived/vistas.json (±0,4 m): referencia o parte
ALEROS = {
    '2672501WG7227S_part2': 10.7,      # iglesia: nave (la teja, a 11,2; la torre aparte)
    '2672501WG7227S_part1': 6.9,       # iglesia: sacristía (estimada: 2 plantas)
    '2672407WG7227S_part1': 10.1, '2672407WG7227S_part2': 9.9, '2672407WG7227S_part3': 11.4,      # ayuntamiento
    '2672604WG7227S': 9.5, '2672610WG7227S': 9.6, '2672405WG7227S': 9.8, '2672408WG7227S': 9.7, '2672409WG7227S': 9.1,
    '2672503WG7227S': 9.3, '2672603WG7227S_part6': 7.1,
    '2773801WG7227S_part1': 5.2, '2773801WG7227S_part2': 3.6,                                     # bar de la cuesta (azotea)
    '2773510WG7227S': 5.65, '2772914WG7227S': 4.3,
    '2673515WG7227S': 8.2, '2673516WG7227S': 9.0, '2673517WG7227S': 8.5, '2673518WG7227S': 7.8,     # García López
    '2772101WG7227S_part1': 5.0, '2772118WG7227S_part1': 7.6,                                     # Punta de la Era
    '2673510WG7227S_part2': 4.7, '2673508WG7227S_part2': 3.5, '2672605WG7227S_part2': 7.6,
    '2773802WG7227S_part2': 5.25, '2773803WG7227S_part1': 6.8, '2773804WG7227S_part2': 4.6,       # Cuesta de los Caños, abajo
    '2772901WG7227S_part1': 5.6, '2772928WG7227S_part2': 6.0, '2772302WG7227S_part1': 6.2, '2772302WG7227S_part2': 5.5,  # Parba
    '2772301WG7227S_part1': 4.6,                                                                  # San Fernando
}


def _azar(*clave):
    """número repetible en [0, 1) para una clave."""
    return zlib.crc32(repr(clave).encode()) / 4294967296.0


@dataclass(eq=False)
class Parte:
    """Volumen del Catastro. anillos = [contorno, *huecos] en (x, z). cota_pb: umbral de la puerta principal; alero: cota
    de coronación del muro (sin pretil); pretil: lo que sube el antepecho si es azotea; suelo_min/suelo_max: cotas del
    suelo que toca (por fuera y por patios); volada: planta baja abierta (el paso del ayuntamiento). techo: lo que diga
    derived/cubiertas.json de esa parte (aguas, cumbrera, caidas, linea_cumbrera, color, confianza), o {}; si techo['cubierta'] es
    'patio', en la ortofoto se ve a cielo abierto."""
    id: str
    ref: str
    plantas: int
    sotanos: int
    anillos: list
    area: float
    centro: tuple
    en_zona: bool
    cota_pb: float = 0.0
    alero: float = 0.0
    pretil: float = 0.0
    cubierta: str = 'teja'
    suelo_min: float = 0.0
    suelo_max: float = 0.0
    calle: str = None
    volada: bool = False
    aristas: list = field(default_factory=list, repr=False)
    techo: dict = field(default_factory=dict, repr=False)

    @property
    def altura(self):
        return self.alero - self.cota_pb


@dataclass(eq=False)
class Edificio:
    """Inmueble del Catastro (una referencia, una o varias partes)."""
    ref: str
    uso: str
    anio: int
    estado: str
    plantas: int
    viviendas: int
    partes: list = field(repr=False)
    calle: str
    numero: str
    centro: tuple
    en_zona: bool
    portales: list = field(default_factory=list, repr=False)


@dataclass(eq=False)
class Arista:
    """Lado de una parte, con los tramos alineados ya unidos. a, b en el sentido del contorno (visto desde fuera, a es el
    extremo derecho y b el izquierdo); s se mide desde a.
      tipo      'calle' | 'patio' | 'medianera' | 'exterior'
      suelo     [(s, y), ...] cota del suelo al pie, de s = 0 a s = largo
      vecino    id de la parte pegada (solo medianeras); interna: es del mismo edificio
      y_vecino  cota de coronación del vecino: por encima el muro queda a la vista (-inf si no hay vecino)
      zona      id de la zona de suelo que hay delante (la de más longitud)
      vertices  puntos exactos del contorno entre a y b, incluidos los extremos (se apartan de la recta menos de 3 cm)"""
    parte: str
    a: tuple
    b: tuple
    largo: float
    normal: tuple
    tipo: str
    calle: str = None
    suelo: list = field(default_factory=list, repr=False)
    vecino: str = None
    y_vecino: float = -math.inf
    interna: bool = False
    zona: str = None
    indice: int = 0
    anillo: int = 0
    vertices: list = field(default_factory=list, repr=False)

    def suelo_en(self, s):
        """cota del suelo al pie a s metros de a."""
        return float(np.interp(s, [q[0] for q in self.suelo], [q[1] for q in self.suelo]))

    def punto(self, s, fuera=0.0):
        """(x, z) a s metros de a, separado `fuera` metros del muro."""
        t = s / self.largo
        return (self.a[0] + (self.b[0] - self.a[0]) * t + self.normal[0] * fuera,
                self.a[1] + (self.b[1] - self.a[1]) * t + self.normal[1] * fuera)


@dataclass(eq=False)
class Portal:
    """Puerta con número. (x, z) es el punto de la fachada; a, b y s, la arista y la distancia desde a."""
    x: float
    z: float
    y: float
    numero: str
    calle: str
    via: str
    ref: str
    parte: str
    a: tuple
    b: tuple
    s: float
    normal: tuple
    arista: Arista = field(default=None, repr=False)


def _simplifica(q, tol):
    """Douglas-Peucker sobre [(s, y), ...]."""
    if len(q) < 3:
        return q
    (s0, y0), (s1, y1) = q[0], q[-1]
    k, m = 0, tol
    for i in range(1, len(q) - 1):
        e = abs(q[i][1] - (y0 + (y1 - y0) * (q[i][0] - s0) / max(s1 - s0, 1e-9)))
        if e > m:
            k, m = i, e
    return [q[0], q[-1]] if not k else _simplifica(q[:k + 1], tol)[:-1] + _simplifica(q[k:], tol)


def _aristas_de(P, f, anillos_v, pid):
    """aristas unidas de una cara: [(vértices, tipo, calle, vecino, caras de enfrente con su longitud, n.º de anillo)]."""
    S, etq = P.S, P.etq
    X, Z = S.X, S.Z
    out = []
    for na, cyc in enumerate(anillos_v):
        n = len(cyc)
        sub = []
        for i in range(n):
            a, b = cyc[i], cyc[(i + 1) % n]
            g = S.cara[(b, a)]
            e = etq[g]
            if e[0] == 'parte':
                t = ('medianera', None, e[1])
            elif _es_calle(e):
                t = ('calle', _calle_de(e), None)
            elif e[0] == 'patio':
                t = ('patio', None, None)
            else:
                t = ('exterior', None, None)
            sub.append((a, b, t, g))

        def sigue(vs, w):
            """¿el vértice w prolonga la recta de vs?"""
            x0, z0 = X[vs[0]], Z[vs[0]]
            dx, dz = X[w] - x0, Z[w] - z0
            L = math.hypot(dx, dz)
            return L > 0 and all(abs((X[v] - x0) * dz - (Z[v] - z0) * dx) <= 30 * L and
                                 0 < (X[v] - x0) * dx + (Z[v] - z0) * dz < L * L for v in vs[1:])

        def misma(t, u):
            return t[0] == u[0] and (t[0] != 'medianera' or t[2] == u[2])
        ini = 0
        for i in range(n):                                       # empieza en una esquina de verdad
            if not misma(sub[i - 1][2], sub[i][2]) or not sigue([sub[i - 1][0], sub[i][0]], sub[i][1]):
                ini = i
                break
        grupo = None
        for i in range(n):
            a, b, t, g = sub[(ini + i) % n]
            L = math.hypot(X[b] - X[a], Z[b] - Z[a]) / 1000
            if grupo and misma(grupo[1], t) and sigue(grupo[0], b):
                grupo[0].append(b)
            else:
                grupo = [[a, b], t, Counter(), Counter()]
                out.append((grupo, na))
            grupo[2][g] += L
            if t[1]:
                grupo[3][t[1]] += L
    return [(g[0], g[1][0], g[3].most_common(1)[0][0] if g[3] else None, g[1][2], g[2], na) for g, na in out]


class _Edificios:
    def __init__(self):
        P, R = particion(), _relieve()
        S = P.S
        nombre = _nombres_zona()
        info_e = {f['properties']['id']: f['properties'] for f in _capa('catastro_edificios')}
        cub = _cubiertas()
        self.partes, self.aristas, self.cara_parte = {}, [], {}
        muestras, dueno, baja = [], [], {}
        for f in range(1, len(S.caras)):
            e = P.etq[f]
            if e[0] != 'parte':
                continue
            pid = e[1]
            if pid in self.partes and self.partes[pid].area > S.area(f):
                continue                                         # restos sueltos de la misma parte: se queda la cara mayor
            pr = P.info_parte[pid]
            cyc = P.ciclos_m(f)
            an = [[(S.X[v] / 1000, S.Z[v] / 1000) for v in c] for c in cyc]
            cx, cz = _centroide(an[0])
            p = Parte(pid, pr['edificio'], max(1, int(pr['plantas'] or 1)), int(pr['sotanos'] or 0), an, S.area(f), (cx, cz),
                      any(ZONA[0] <= x <= ZONA[2] and ZONA[1] <= z <= ZONA[3] for x, z in an[0]), volada=pid == PASO_AYTO)
            self.partes[pid] = p
            self.cara_parte[pid] = f
        for pid, f in self.cara_parte.items():
            p = self.partes[pid]
            for vs, tipo, calle, vec, enfrente, na in _aristas_de(P, f, P.ciclos_m(f), pid):
                q = [(S.X[v] / 1000, S.Z[v] / 1000) for v in vs]
                L = math.dist(q[0], q[-1])
                n = ((q[-1][1] - q[0][1]) / L, -(q[-1][0] - q[0][0]) / L)
                g = enfrente.most_common(1)[0][0]
                a = Arista(pid, q[0], q[-1], L, n, tipo, calle, vecino=vec, interna=bool(vec) and vec.split('_')[0] == p.ref,
                           zona=nombre.get(g), indice=len(p.aristas), anillo=na, vertices=q)
                p.aristas.append(a)
                self.aristas.append(a)
                k = max(1, int(math.ceil(L / 0.7)))
                for i in range(k + 1):
                    s = L * i / k
                    x, z = a.punto(min(max(s, 0.02), L - 0.02), 0.06)
                    muestras.append((x, z, g if tipo != 'medianera' else f, s))
                    if tipo != 'medianera' and len(enfrente) > 1:          # delante hay dos suelos a distinta cota: cada tramo baja hasta el suyo
                        otra = P.cara_en(*a.punto(min(max(s, 0.12), L - 0.12), 0.12))
                        if otra != g and otra in enfrente:
                            baja[len(muestras) - 1] = otra
                    dueno.append(a)
        m = np.array(muestras)
        fc = m[:, 2].astype(int)
        y = R.en_cara(fc, m[:, 0], m[:, 1])
        lejos = ~R.dentro(m[:, 0], m[:, 1])                      # más allá de la rejilla, el terreno del entorno
        y[lejos] = altura(m[lejos, 0], m[lejos, 1])
        k = np.array([i for i in baja if not lejos[i]], int)
        if len(k):
            y2 = R.en_cara(np.array([baja[i] for i in k]), m[k, 0], m[k, 1])
            y[k] = np.where((y2 < y[k] - 0.28) & (y2 > y[k] - 5), y2, y[k])
        for a, s, v in zip(dueno, m[:, 3], y):
            a.suelo.append((round(float(s), 3), round(float(v), 3)))
        for a in self.aristas:
            a.suelo = _simplifica(a.suelo, 0.012)
        # edificios y portales
        grupos = defaultdict(list)
        for p in self.partes.values():
            grupos[p.ref].append(p)
        self.portales = []
        self._portales(P, grupos)
        por_ref = defaultdict(list)
        for q in self.portales:
            por_ref[q.ref].append(q)
        self.edificios = {}
        for ref, ps in grupos.items():
            ps.sort(key=lambda p: -p.area)
            ie = info_e.get(ref, {})
            pt = por_ref.get(ref, [])
            self._cotas(ref, ps, pt, cub)
            A = sum(p.area for p in ps)
            c = (sum(p.centro[0] * p.area for p in ps) / A, sum(p.centro[1] * p.area for p in ps) / A)
            calle = pt[0].calle if pt else next((p.calle for p in ps if p.calle), None)
            self.edificios[ref] = Edificio(ref, (ie.get('uso') or '').split('_', 1)[-1] or 'residential', int(ie.get('anio') or 1950),
                                           ie.get('estado') or 'functional', max(p.plantas for p in ps), int(ie.get('viviendas') or 0),
                                           ps, calle, pt[0].numero if pt else None, c, any(p.en_zona for p in ps), pt)
        for a in self.aristas:
            if a.vecino:
                v = self.partes[a.vecino]
                a.y_vecino = v.alero + v.pretil

    # -- portales -------------------------------------------------------------------------------
    def _portales(self, P, grupos):
        cat = {v[1]: k for k, v in CALLES.items() if v[1]}
        fach = [a for a in self.aristas if a.tipo == 'calle' and a.largo > 0.7]
        A = np.array([(*a.a, *a.b) for a in fach])
        refs = [self.partes[a.parte].ref for a in fach]
        ex = {'x': (AMBITO[0], AMBITO[2]), 'z': (AMBITO[1], AMBITO[3])}
        vistos = set()
        for d in _capa('catastro_direcciones'):
            x, z = a_juego(*d['geometry']['coordinates'][:2])
            if not (ex['x'][0] < x < ex['x'][1] and ex['z'][0] < z < ex['z'][1]):
                continue
            via, num = d['properties']['via'], str(d['properties']['num'])
            calle = cat.get(via)
            e = P.etq[P.cara_en(x, z)]
            ref = e[1].split('_')[0] if e[0] in ('parte', 'patio') else None
            dx, dz = A[:, 2] - A[:, 0], A[:, 3] - A[:, 1]
            t = np.clip(((x - A[:, 0]) * dx + (z - A[:, 1]) * dz) / (dx * dx + dz * dz), 0, 1)
            dis = np.hypot(A[:, 0] + dx * t - x, A[:, 1] + dz * t - z)
            coste = dis + np.array([(0 if r == ref else 6) + (0 if calle is None or a.calle == calle else 2.5)
                                    for r, a in zip(refs, fach)])
            k = int(np.argmin(coste))
            if dis[k] > 14:
                continue
            a = fach[k]
            s = float(t[k]) * a.largo
            m = 0.75 if a.largo > 1.9 else a.largo / 2
            s = min(max(s, m), a.largo - m)
            clave = (via, num, refs[k])
            if clave in vistos:
                continue
            vistos.add(clave)
            for q in self.portales:                              # dos números en la misma fachada: separados
                if q.arista is a and abs(q.s - s) < 1.3:
                    s = q.s + 1.4 if q.s + 1.4 < a.largo - 0.5 else max(0.5, q.s - 1.4)
            px, pz = a.punto(s)
            self.portales.append(Portal(px, pz, a.suelo_en(s), num, a.calle, via, refs[k], a.parte, a.a, a.b, s, a.normal, a))

    # -- cotas ----------------------------------------------------------------------------------
    def _cotas(self, ref, ps, pt, cub):
        """umbral y alero de cada parte. El umbral sale de la calle en la puerta; las partes sin calle siguen a la principal."""
        principal = None
        for p in ps:
            su = [y for a in p.aristas if a.tipo != 'medianera' for _, y in a.suelo] or \
                 [y for a in p.aristas for _, y in a.suelo]
            p.suelo_min, p.suelo_max = min(su), max(su)
            fs = sorted((a for a in p.aristas if a.tipo == 'calle'), key=lambda a: -a.largo)
            mios = [q for q in pt if q.parte == p.id]
            if mios:
                p.calle, p.cota_pb = mios[0].calle, mios[0].y + 0.12
            elif fs:
                p.calle, p.cota_pb = fs[0].calle, fs[0].suelo_en(fs[0].largo * (0.35 + 0.3 * _azar(p.id, 'puerta'))) + 0.12
            else:
                p.cota_pb = None
            if p.cota_pb is not None and (principal is None or (mios and not principal[1])):
                principal = p, bool(mios)
        for p in ps:
            if p.cota_pb is None:
                p.cota_pb = principal[0].cota_pb if principal else p.suelo_min + 0.12
        tope = max(p.plantas for p in ps)
        fachada = lambda p: any(a.tipo == 'calle' and a.largo > 1.0 and a.calle not in ('huerta', 'rambla', 'carretera') for a in p.aristas)  # noqa: E731
        dh = 0.6 * _azar(ref, 'alto') - 0.45                      # cada casa, su altura (en las fotos, 4,6-5,6 m con dos plantas)
        for p in ps:
            h = ALEROS.get(p.id, ALEROS.get(ref))
            # la altura medida es la de la fachada: los cuerpos traseros con menos plantas en el Catastro se quedan más bajos (si no, la casa
            # entera subía a plomo y el frente de la Huerta era un bloque de cinco pisos)
            if h is not None and p.id not in ALEROS and p.plantas < tope and not fachada(p):
                h = max(2.7, h * p.plantas / tope)
            if h is None:
                n = p.plantas
                # casa de tres plantas entre dos calles: el Catastro cuenta desde la de abajo y la puerta está en la de arriba
                bajas = [a.suelo_en(a.largo / 2) for a in p.aristas if a.tipo == 'calle' and a.largo > 1.5 and a.calle != p.calle]
                if n >= 3 and not p.sotanos and bajas and p.cota_pb - min(bajas) > 2.0:
                    n -= 1
                h = n * ALTO_PLANTA + dh + (0.45 if n == 1 else 0.0)
            p.techo = cub.get(p.id, {})
            c = p.techo.get('cubierta')
            p.cubierta = c if c in ('teja', 'azotea', 'chapa') else 'azotea' if c == 'patio' else _cubierta_probable(p)
            p.pretil = round(0.85 + 0.25 * _azar(p.id, 'pretil'), 2) if p.cubierta == 'azotea' else 0.0
            p.alero = p.cota_pb + h
            # no puede quedar por debajo de la calle ni del patio propio a los que da; de un bancal o un patio ajeno más altos, sí
            alto = [y for a in p.aristas for _, y in a.suelo if (a.tipo == 'calle' and _da_a_calle(a.zona)) or
                    (a.tipo == 'patio' and a.zona and a.zona.startswith('patio_' + ref))]
            if alto and p.alero < max(alto) + 2.3 and p.id not in ALEROS:
                p.alero = max(alto) + 2.3
            p.cota_pb, p.alero = round(p.cota_pb, 3), round(p.alero, 3)


def _da_a_calle(zid):
    s = SUELOS.get(zid)
    return s is None or s[0] not in ('bancal', 'talud', 'muro', 'barranco', 'tierra')


def _centroide(r):
    s = cx = cz = 0.0
    x0, z0 = r[-1]
    for x1, z1 in r:
        c = x0 * z1 - x1 * z0
        s += c
        cx += (x0 + x1) * c
        cz += (z0 + z1) * c
        x0, z0 = x1, z1
    return cx / (3 * s), cz / (3 * s)


def _cubiertas():
    """derived/cubiertas.json, si existe: {id de parte: {'cubierta': 'teja' | 'azotea' | 'chapa' | 'patio', ...}}."""
    r = DERIVADOS / 'cubiertas.json'
    if not r.exists():
        return {}
    d = json.loads(r.read_text(encoding='utf-8'))
    d = d.get('partes', d) if isinstance(d, dict) else {q.get('id'): q for q in d}
    if isinstance(d, list):
        d = {q.get('id'): q for q in d}
    out = {}
    for k, v in d.items():
        out[k] = v if isinstance(v, dict) else {'cubierta': v}
    return out


def _cubierta_probable(p):
    """suposición mientras no haya cubiertas.json: cuerpos bajos y anexos con azotea; casas de 2 y 3 plantas con teja."""
    r = _azar(p.id, 'cubierta')
    if p.area < 14:
        return 'azotea' if r < 0.7 else 'teja'
    return 'azotea' if r < (0.5 if p.plantas == 1 else 0.3) else 'teja'


@functools.lru_cache(None)
def _edificacion():
    return _guardado('edificios', _Edificios)


def partes():
    """[Parte]: volúmenes del Catastro dentro de AMBITO, con contornos limpios y medianeras de vértices compartidos."""
    return list(_edificacion().partes.values())


def parte(pid):
    return _edificacion().partes[pid]


def edificios():
    """[Edificio] dentro de AMBITO."""
    return list(_edificacion().edificios.values())


def edificio(ref):
    return _edificacion().edificios[ref]


def aristas(pid=None):
    """[Arista] de todas las partes, o de una."""
    return list(_edificacion().aristas) if pid is None else list(parte(pid).aristas)


def portales():
    """[Portal]: puertas con número del Catastro, pegadas a su fachada."""
    return list(_edificacion().portales)


# ---------------------------------------------------------------------------------------------
# Zonas de suelo
# ---------------------------------------------------------------------------------------------
TIPO_TRAMO = {'escalinata': 'escalera'}          # el resto del casco, adoquín rojo
MATERIAL = {'adoquin_rojo': 'alb_adoquin_rojo', 'adoquin_gris': 'alb_adoquin_gris', 'losa': 'alb_losa', 'canto': 'alb_canto',
            'hormigon': 'alb_hormigon', 'cemento': 'alb_cemento', 'asfalto': 'asphalt', 'acera': 'alb_adoquin_rojo',
            'tierra': 'alb_tierra', 'patio': 'alb_cemento', 'bancal': 'alb_tierra', 'escalera': 'alb_cemento',
            'barranco': 'alb_tierra', 'talud': 'alb_bancal', 'jardin': 'alb_tierra', 'campo': 'alb_tierra', 'muro': None}


@dataclass(eq=False)
class Zona:
    """Trozo de suelo. Las zonas no se solapan ni dejan huecos entre sí ni con los edificios, y comparten vértices.
      tipo       'adoquin_rojo' | 'adoquin_gris' | 'losa' | 'canto' | 'hormigon' | 'cemento' | 'asfalto' | 'acera' | 'tierra' |
                 'patio' | 'bancal' | 'escalera' | 'barranco' | 'talud' (gunita) | 'jardin' | 'campo' (terreno natural) |
                 'muro' (planta del muro de la carretera: no lleva suelo)
      ref        parcela del Catastro (patios y campo)
      solar      patio grande que sigue la pendiente del terreno, en vez de un bancal llano
      bajo_edificio  suelo del paso cubierto del ayuntamiento (se solapa con esa parte, que tiene la planta baja abierta)
      cota       cota media; pendiente media en tanto por uno"""
    id: str
    tipo: str
    anillos: list
    calle: str
    area: float
    ref: str = None
    material: str = None
    solar: bool = False
    bajo_edificio: bool = False
    en_zona: bool = True
    cara: int = field(default=0, repr=False)


@functools.lru_cache(None)
def _nombres_zona():
    """cara del plano -> id de zona, para todo lo que no es edificio."""
    P = particion()
    cta, out = Counter(), {}
    for f in sorted(range(1, len(P.S.caras)), key=lambda f: -P.S.area(f)):
        c, n = P.etq[f]
        if c == 'fuera' or (c == 'parte' and (c, n) not in PASOS_CARA):
            continue
        n = {'patio': f'patio_{n}', 'rustica': f'campo_{n}', 'libre': 'libre', 'parte': 'paso_ayuntamiento'}.get(c, n)
        cta[n] += 1
        out[f] = n if cta[n] == 1 else f'{n}.{cta[n]}'
    return out


@functools.lru_cache(None)
def _zonas():
    P, R = particion(), _relieve()
    out = {}
    for f, zid in _nombres_zona().items():
        c, n = P.etq[f]
        an = P.anillos(f)
        if c == 'tramo':
            tipo, calle, ref = TIPO_TRAMO.get(n, 'adoquin_rojo'), TRAMOS[n][0], None
        elif c == 'suelo':
            tipo, calle, ref = SUELOS[n][0], SUELOS[n][1], None
        elif c == 'patio':
            tipo, calle, ref = 'patio', None, n
        elif c == 'parte':
            tipo, calle, ref = 'adoquin_rojo', 'plaza', None
        else:
            tipo, calle, ref = 'campo', None, n or None
        r = an[0]
        z = Zona(zid, tipo, an, calle, P.S.area(f), ref, MATERIAL.get(tipo), bajo_edificio=c == 'parte', cara=f,
                 en_zona=min(p[0] for p in r) < ZONA[2] and max(p[0] for p in r) > ZONA[0] and
                 min(p[1] for p in r) < ZONA[3] and max(p[1] for p in r) > ZONA[1])
        z.solar = R.info_patio.get(f, ('', 0))[0] == 'solar'
        out[zid] = z
    return out


def zonas_suelo(campo=False):
    """[Zona]: partición exacta de lo que no es edificio. Por defecto, solo lo construido o urbanizado (calles, plazas, patios,
    bancales, muro, barranco); con campo=True se añade el terreno natural que lo rodea hasta AMBITO."""
    return [z for z in _zonas().values() if campo or z.tipo != 'campo']


def zona(zid):
    return _zonas()[zid]


# ---------------------------------------------------------------------------------------------
# Calles
# ---------------------------------------------------------------------------------------------
@dataclass(eq=False)
class Tramo:
    """Trozo de calle con un solo eje. eje = [(x, z, y), ...] cada ~1 m; ancho = metros libres entre fachadas en cada punto;
    izq / der = lo mismo a cada lado del eje (izquierda de la marcha: (dz, -dx)); pendiente en tanto por uno (con signo)."""
    id: str
    calle: str
    eje: list = field(repr=False)
    s: list = field(repr=False)
    ancho: list = field(repr=False)
    izq: list = field(repr=False)
    der: list = field(repr=False)
    pendiente: list = field(repr=False)
    bombeo: float = 0.0
    escalera: bool = False
    nace: str = None
    muere: str = None

    @property
    def largo(self):
        return self.s[-1]


@dataclass(eq=False)
class Calle:
    """Calle completa. eje, ancho: los de su tramo principal (el más largo); tramos: todos (ramales, placetas)."""
    id: str
    nombre: str
    nombre_catastro: str
    nombre_osm: str
    prioridad: int
    tramos: list = field(repr=False)
    eje: list = field(repr=False)
    ancho: list = field(repr=False)
    ancho_min: float = 0.0
    ancho_medio: float = 0.0
    largo: float = 0.0
    pendiente_media: float = 0.0
    pendiente_max: float = 0.0


@functools.lru_cache(None)
def _tramos():
    R = _rasantes()
    out = {}
    for t, (calle, _e, na, mu, op) in TRAMOS.items():
        r = R[t]
        p, y = r['p'], r['y']
        n = _tangente(p)
        izq = _rayos(p[:, 0], p[:, 1], n[:, 1], -n[:, 0])[0]
        der = _rayos(p[:, 0], p[:, 1], -n[:, 1], n[:, 0])[0]
        out[t] = Tramo(t, calle, [(round(float(a), 3), round(float(b), 3), round(float(c), 3)) for (a, b), c in zip(p, y)],
                       [round(float(v), 3) for v in r['s']], [round(float(v), 2) for v in izq + der],
                       [round(float(v), 2) for v in izq], [round(float(v), 2) for v in der],
                       [round(float(v), 4) for v in r['pend']], op.get('bombeo', 0.022), bool(op.get('escalera')), na, mu)
    return out


def tramos():
    """{id: Tramo}: todos los ejes con su rasante."""
    return dict(_tramos())


@functools.lru_cache(None)
def _calles():
    T = defaultdict(list)
    for t in _tramos().values():
        T[t.calle].append(t)
    out = {}
    for c, (nombre, cat, osm, pri) in CALLES.items():
        ts = sorted(T[c], key=lambda t: (t.escalera, -t.largo))
        if not ts:
            continue
        m = ts[0]
        an = [w for w in m.ancho if w > 0.3]
        out[c] = Calle(c, nombre, cat, osm, pri, ts, m.eje, m.ancho, min(an), float(np.median(an)), m.largo,
                       abs(m.eje[-1][2] - m.eje[0][2]) / m.largo, max(abs(v) for v in m.pendiente))
    return out


def calles():
    """{id: Calle}."""
    return dict(_calles())


@dataclass(eq=False)
class Escalera:
    """Escalinata. eje = [(x, z, y), ...] de arriba abajo por el centro; ancho en cada punto del eje; peldanos =
    [Peldano], de arriba abajo. altura() da la rampa que pasa por el canto (borde de abajo) de cada huella: es la buena para
    la colisión; las huellas quedan hasta una contrahuella por debajo de ella."""
    id: str
    calle: str
    eje: list = field(repr=False)
    ancho: list = field(repr=False)
    contrahuella: float
    peldanos: list = field(repr=False)


@dataclass(eq=False)
class Peldano:
    """Huella horizontal a cota y, entre s0 (contra el peldaño de arriba) y s1 (canto). izq0/der0 e izq1/der1: sus esquinas
    (x, z) en s0 y s1, hasta las paredes."""
    s0: float
    s1: float
    y: float
    izq0: tuple
    der0: tuple
    izq1: tuple
    der1: tuple


@functools.lru_cache(None)
def _escaleras():
    out = []
    for t in _tramos().values():
        if not t.escalera:
            continue
        e = np.array(t.eje)
        if e[-1, 2] > e[0, 2]:
            e = e[::-1]
        # solo lo que cae dentro de su zona de suelo: las puntas del eje son de las calles a las que da
        ani = zona(t.id).anillos
        fino = np.linspace(0, 1, 20 * len(e))
        u = np.linspace(0, 1, len(e))
        e = np.stack([np.interp(fino, u, e[:, k]) for k in range(3)], 1)
        e = e[_dentro_np(ani, e[:, 0], e[:, 1])]
        s = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(e[:, :2], axis=0).T))))
        cada = np.linspace(0, s[-1], int(s[-1] / 0.25) + 2)
        e = np.stack([np.interp(cada, s, e[:, k]) for k in range(3)], 1)
        s, y = cada, np.minimum.accumulate(e[:, 2])
        n = _tangente(e[:, :2])
        # ancho de lado a lado de la zona; en las bocas, que son oblicuas, el del tramo recto
        bor = [(p, q) for p, q in zip(ani[0], ani[0][1:] + ani[0][:1])]
        izq, der = np.zeros(len(s)), np.zeros(len(s))
        for i in range(len(s)):
            for lado_, sg in ((izq, 1.0), (der, -1.0)):
                vx, vz = sg * n[i, 1], -sg * n[i, 0]
                d = 99.0
                for (ax, az), (bx, bz) in bor:
                    de = vx * (az - bz) - vz * (ax - bx)
                    if abs(de) < 1e-9:
                        continue
                    k_ = ((ax - e[i, 0]) * (az - bz) - (az - e[i, 1]) * (ax - bx)) / de
                    w = (vx * (az - e[i, 1]) - vz * (ax - e[i, 0])) / de
                    if k_ > 0 and -1e-6 <= w <= 1 + 1e-6:
                        d = min(d, k_)
                lado_[i] = d
        izq, der = np.minimum(izq, np.median(izq) * 1.25), np.minimum(der, np.median(der) * 1.25)
        k = max(1, int(round((y[0] - y[-1]) / 0.17)))
        ch = (y[0] - y[-1]) / k
        q = y[0] - ch * np.arange(k + 1)
        ss = np.interp(-q, -(y + np.linspace(1e-6, 0, len(y))), s)
        ss[0], ss[-1] = s[0], s[-1]

        def lado(v):
            x, z = np.interp(v, s, e[:, 0]), np.interp(v, s, e[:, 1])
            nx, nz = np.interp(v, s, n[:, 1]), np.interp(v, s, -n[:, 0])
            a, b = float(np.interp(v, s, izq)), float(np.interp(v, s, der))
            return (round(float(x + nx * a), 3), round(float(z + nz * a), 3)), (round(float(x - nx * b), 3), round(float(z - nz * b), 3))
        pel = []
        for i in range(k):
            (i0, d0), (i1, d1) = lado(ss[i]), lado(ss[i + 1])
            pel.append(Peldano(round(float(ss[i]), 3), round(float(ss[i + 1]), 3), round(float(q[i + 1]), 3), i0, d0, i1, d1))
        out.append(Escalera(t.id, t.calle, [tuple(map(float, v)) for v in e], [float(a + b) for a, b in zip(izq, der)], ch, pel))
    return out


def escaleras():
    """[Escalera]. En el pueblo solo hay una de verdad, la escalinata de Punta de la Era; el resto son rampas."""
    return list(_escaleras())


@dataclass(eq=False)
class Paso:
    """Paso cubierto. parte: volumen del Catastro cuya planta baja está abierta; anillo: su planta; boca_a / boca_b: segmentos
    (p, q) de las dos bocas, vistos desde fuera de izquierda a derecha; eje = [(x, z, y)] del suelo; arranque y clave: altura
    libre del arco sobre el suelo de la boca A (medida en foto); ancho y largo del pasadizo."""
    id: str
    parte: str
    anillo: list
    boca_a: tuple
    boca_b: tuple
    eje: list
    arranque: float
    clave: float
    ancho: float
    largo: float


def pasos():
    """[Paso]: el arco del ayuntamiento, de la Plaza de España a la Calle Alcalde Juan Franco."""
    p = parte(PASO_AYTO)
    t = _tramos()['paso']
    ar = sorted((a for a in p.aristas if a.tipo == 'calle'), key=lambda a: -a.largo)[:2]
    ar.sort(key=lambda a: -(a.a[1] + a.b[1]))                    # la boca A es la de la plaza (al sur)
    x, z = np.array([q[0] for q in t.eje]), np.array([q[1] for q in t.eje])
    d = _dentro_np(p.anillos, x, z)
    eje = [t.eje[i] for i in np.flatnonzero(d)]
    ma, mb = ar[0].punto(ar[0].largo / 2), ar[1].punto(ar[1].largo / 2)
    return [Paso('ayuntamiento', p.id, p.anillos[0], (ar[0].b, ar[0].a), (ar[1].b, ar[1].a), eje, 2.6, 3.2,
                 round(min(a.largo for a in ar), 2), round(math.dist(ma, mb), 2))]


# ---------------------------------------------------------------------------------------------
# Muros, tapias y pretiles
# ---------------------------------------------------------------------------------------------
@dataclass(eq=False)
class Muro:
    """pie y coronacion = [(x, z, y), ...] punto a punto (mismo número de puntos; en el muro de la carretera las dos líneas no
    coinciden en planta porque está ataluzado). tipo: 'contencion' | 'carretera' | 'tapia' | 'pretil'. abajo / arriba: zonas a
    cada lado (la baja y la alta). Recorrido de a a b, la normal (dz, -dx) mira al lado bajo. pretil: lo que sobresale del
    suelo de arriba; remate: 'murete' (el propio muro, encalado), 'barandilla' (hierro sobre el muro) o None."""
    id: str
    tipo: str
    pie: list = field(repr=False)
    coronacion: list = field(repr=False)
    grosor: float
    abajo: str = None
    arriba: str = None
    pretil: float = 0.0
    calle: str = None
    remate: str = None

    @property
    def largo(self):
        return sum(math.dist(a[:2], b[:2]) for a, b in zip(self.pie, self.pie[1:]))


def _cadenas(aris):
    """une aristas (a, b) orientadas en polilíneas."""
    sig = defaultdict(list)
    ent = Counter()
    for a, b in aris:
        sig[a].append(b)
        ent[b] += 1
    out = []
    ini = [a for a in sig if ent[a] != 1 or len(sig[a]) != 1] + list(sig)
    for a in ini:
        while sig.get(a):
            c, v = [a], a
            while sig.get(v):
                v = sig[v].pop()
                c.append(v)
                if ent[v] != 1 or v == a:
                    break
            out.append(c)
    return out


@functools.lru_cache(None)
def _muros():
    P, R = particion(), _relieve()
    S, etq, nom = P.S, P.etq, _nombres_zona()
    pares = defaultdict(list)
    for a, b in S.aristas:
        f, g = S.cara[(a, b)], S.cara[(b, a)]
        if 'parte' in (etq[f][0], etq[g][0]) or 'fuera' in (etq[f][0], etq[g][0]):
            continue
        x, z = (S.X[a] + S.X[b]) / 2000, (S.Z[a] + S.Z[b]) / 2000
        if not R.dentro(np.array([x]), np.array([z]))[0]:
            continue
        if f < g:
            pares[(f, g)].append((a, b))
        else:
            pares[(g, f)].append((b, a))
    interior = {frozenset((a, b)): h for a, b, _, h in BARRERAS}
    out = []

    def clase(f):
        c = etq[f][0]
        return 'patio' if c == 'patio' else 'calle' if R.calle[f] else 'campo'

    def tramos_de(m):
        """[(i, j)] trozos seguidos de m, con el punto anterior y el siguiente."""
        q = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]))
        return [(max(0, a - 1), min(len(m) - 1, b)) for a, b in zip(q[::2], q[1::2])]
    for (f, g), aris in sorted(pares.items()):
        cf, cg = clase(f), clase(g)
        nf, ng = etq[f][1], etq[g][1]
        if 'muro_carretera' in (nf, ng) or (cf == cg == 'campo' and 'bancal' not in (_tipo_suelo(etq[f]), _tipo_suelo(etq[g]))):
            continue
        dentro_calle = interior.get(frozenset((nf, ng)))
        for cad in _cadenas(aris):
            pts = [(S.X[v] / 1000, S.Z[v] / 1000) for v in cad]
            q = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                k = max(1, int(math.dist(a, b) / 1.0 + 0.5))
                q += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
            x, z = np.array([p[0] for p in q]), np.array([p[1] for p in q])
            yf, yg = R.en_cara(np.int64(f), x, z), R.en_cara(np.int64(g), x, z)
            d = yf - yg
            if cf == cg == 'calle' or 'patio' not in (cf, cg):
                # caída hacia el campo: se mide metro y medio más allá, porque el terreno está cosido al borde de la calle
                if {cf, cg} == {'calle', 'campo'}:
                    c0 = f if cf == 'calle' else g
                    tx, tz = np.gradient(x), np.gradient(z)
                    n = np.hypot(tx, tz) + 1e-9
                    s0 = 1.0 if c0 == f else -1.0                    # normal hacia el campo
                    xo, zo = x + s0 * tz / n * 1.6, z - s0 * tx / n * 1.6
                    d = s0 * ((yf if c0 == f else yg) - np.minimum(yg if c0 == f else yf, R._bil(R.T, xo, zo)))
                umbral = 0.12 if dentro_calle is not None else 0.55
                trozos = [(i, j, sg) for sg in (1, -1) for i, j in tramos_de(d * sg > umbral)]
            else:
                trozos = [(0, len(q) - 1, 1 if np.median(d) >= 0 else -1)]
            for i, j, sg in trozos:
                X, Z, A, B = x[i:j + 1], z[i:j + 1], yf[i:j + 1], yg[i:j + 1]
                L = float(np.hypot(np.diff(X), np.diff(Z)).sum())
                if L < 0.9:
                    continue
                arriba, abajo = (f, g) if sg > 0 else (g, f)
                bajo, alto_ = np.minimum(A, B), np.maximum(A, B)
                h = float(np.median(np.abs(d[i:j + 1])))
                if 'patio' in (cf, cg):
                    otro = cg if cf == 'patio' else cf
                    pre = {'calle': 2.0, 'patio': 1.75}.get(otro, 1.5) + 0.5 * (_azar(nf, ng, len(out)) - 0.5)
                    tipo, gr, rem = 'tapia', 0.25, 'murete'
                elif dentro_calle is not None:
                    tipo, gr, pre, rem = 'contencion', 0.35, dentro_calle, 'murete'
                elif clase(arriba) == 'calle' and h > 0.7:
                    baranda = _calle_de(etq[arriba]) in ('huerta', 'plaza')
                    gr, pre, rem = 0.4, 0.0 if baranda else 0.85, 'barandilla' if baranda else 'murete'
                    tipo = 'contencion' if float(np.median(alto_ - bajo)) > 0.5 else 'pretil'
                else:
                    if float(np.median(alto_ - bajo)) < 0.4:
                        continue
                    tipo, gr, pre, rem = 'contencion', 0.4 if h < 2 else 0.6, 0.05, None
                pie = [(round(float(a), 3), round(float(b), 3), round(float(c), 3)) for a, b, c in zip(X, Z, bajo)]
                cor = [(p[0], p[1], round(float(c) + pre, 3)) for p, c in zip(pie, alto_)]
                if arriba != f:                                      # la normal (dz, -dx) mira al lado bajo
                    pie, cor = pie[::-1], cor[::-1]
                out.append(Muro(f'{tipo}_{nom[abajo]}_{nom[arriba]}_{len(out)}', tipo, pie, cor, gr, nom[abajo], nom[arriba],
                                round(pre, 2), _calle_de(etq[abajo]) or _calle_de(etq[arriba]), rem))
    out += _muro_carretera(R)
    return out


def _tipo_suelo(e):
    return SUELOS[e[1]][0] if e[0] == 'suelo' else ''


def _muro_carretera(R):
    """el muro de 8-9 m de la entrada: pie y coronación a la misma altura del recorrido."""
    pie = [(-41.0, -58.8), (-44.4, -53.7), (-50.5, -48.3), (-53.5, -44), (-54.9, -40.8), (-56.5, -35.9), (-57.9, -30.9), (-59.4, -25.3)]
    cor = [(-40.3, -57), (-43.2, -52.6), (-48.9, -48.9), (-50.7, -45.6), (-52.0, -42.0), (-53.6, -36.5), (-55.1, -31.1), (-56.8, -25.6)]

    def reparte(p, n):
        return _remuestrea(p, 1e9)[0] if n < 2 else np.stack([np.interp(np.linspace(0, 1, n), _abscisa(p), [q[i] for q in p]) for i in (0, 1)], 1)
    a, b = reparte(pie, 34), reparte(cor, 34)
    ya = R._bil(R.C, a[:, 0], a[:, 1])
    y1 = SUELOS['graderio_1'][3]['cota'][0]
    return [Muro('muro_carretera', 'carretera', [(round(x, 3), round(z, 3), round(float(y), 3)) for (x, z), y in zip(a.tolist(), ya)],
                 [(round(x, 3), round(z, 3), round(y1 + 0.12, 3)) for x, z in b.tolist()], 0.6, 'pie_muro', 'graderio_1', 0.12, 'carretera',
                 'barandilla')]


def _abscisa(p):
    p = np.asarray(p, float)
    d = np.concatenate(([0], np.cumsum(np.hypot(*(p[1:] - p[:-1]).T))))
    return d / d[-1]


def muros(tipo=None):
    """[Muro]: tapias de patios, contenciones entre suelos a distinta cota y el muro de la carretera."""
    return [m for m in _muros() if tipo is None or m.tipo == tipo]


# ---------------------------------------------------------------------------------------------
# Hitos, salidas, árboles y entorno
# ---------------------------------------------------------------------------------------------
@functools.lru_cache(None)
def _area_json():
    return json.loads((FUENTES / 'area.json').read_text(encoding='utf-8'))


@dataclass(eq=False)
class Hito:
    id: str
    nombre: str
    x: float
    z: float
    y: float
    datos: dict = field(default_factory=dict, repr=False)


def hitos():
    """[Hito]: H01...H12 de area.json con la cota del suelo del juego y las medidas tomadas en fotos y ortofoto (datos)."""
    out = []
    for h in _area_json()['hitos']:
        x, z = h['local_m'][0], -h['local_m'][1]
        d = dict(HITOS.get(h['id'], {}))
        if 'xz' in d:
            x, z = d.pop('xz')
        out.append(Hito(h['id'], d.pop('nombre', h['nombre']), x, z, float(altura(x, z)), d))
    return out


# lo que se sabe de cada hito además de su posición (alturas sobre el suelo de al lado)
HITOS = {
    'H02': dict(partes=['2672501WG7227S_part2', '2672501WG7227S_part1'],
                fachada=((-40.80, 93.38), (-43.93, 100.49)), torre=((-43.93, 100.49), (-45.53, 103.98)), torre_fondo=3.0,
                linterna=(-24.3, 105.4), alero=10.7, cornisa=11.2, cumbrera=13.35, torre_impostas=(11.9, 15.0, 15.75),
                torre_alero=18.75, torre_vertice=20.95, veleta=24.0, reloj_h=13.64, reloj_diametro=1.3),
    'H03': dict(partes=['2672407WG7227S_part1', '2672407WG7227S_part2', '2672407WG7227S_part3'],
                fachada=((-42.24, 72.49), (-32.59, 77.82)), alero=9.8, arco=dict(s0=4.07, s1=7.05, arranque=2.6, clave=3.2)),
    'H05': dict(xz=(-35.3, -84.7), frente=5.0, alto=2.75),
    'H06': dict(parte='04004A00100435_part1', planta=[(-44.0, -93.0), (-39.7, -90.5), (-35.3, -97.7), (-38.3, -103.7)],
                pilon=dict(centro=(-45.0, -90.0), diametro=4.0)),
    'H08': dict(centro=(-66.3, -45.0), isla=2.8, anillo=5.15),
    'H10': dict(nombre='Depósito circular con pasarela (parece un decantador)', centro=(37.4, -60.4), radio=5.83,
                centro_interior=(37.1, -60.7), radio_interior=2.6, plataforma=(35.1, -59.9, 38.9, -54.6), hondo=3.0),
    'H11': dict(nombre='Estructura de hormigón inacabada', xz=(17.5, -75.0),
                losa=[(0.33, -69.9), (20.1, -87.9), (22.3, -87.7), (32.1, -78.2), (27.6, -67.1), (21.7, -61.6), (19.2, -64.6),
                      (13.4, -59.6), (10.3, -62.7), (7.8, -64.9), (3.9, -67.1)], losa_h=3.0, pilar_h=2.4,
                pilares=[(5.9, -76), (8.8, -78.7), (11.3, -81.4), (13.9, -84.1), (16.3, -86.6), (18.7, -88), (3.8, -68.3),
                         (6.3, -70.3), (8.9, -73.2), (16.3, -81), (19.1, -83.1), (8.3, -65.6), (11.1, -68.4), (13.7, -71),
                         (16.3, -73.7), (18.9, -76.3), (21.4, -78.9), (24.1, -81.4), (10.6, -62.9), (13.5, -65.6),
                         (16.1, -68.4), (18.7, -71), (13.4, -59.9), (18.7, -65.7), (21.2, -68.3), (21.6, -62)],
                jacenas=[((5.9, -76), (18.7, -88)), ((3.8, -68.3), (8.9, -73.2)), ((16.3, -81), (19.1, -83.1)),
                         ((8.3, -65.6), (24.1, -81.4))]),
    'H12': dict(xz=(-31.3, 67.8), nota='adosada a la trasera del ayuntamiento, a la izquierda del arco visto desde Juan Franco'),
}


def salidas():
    """{'A': [(x, z, y)], 'B': [...], 'FFA': [...]}: salidas de area.json llevadas a ≥ 0,9 m de cualquier pared."""
    out = defaultdict(list)
    for s in _area_json()['salidas']:
        x, z = s['local_m'][0], -s['local_m'][1]
        g = np.arange(-4, 4.01, 0.25)
        X, Z = np.meshgrid(x + g, z + g)
        X, Z = X.ravel(), Z.ravel()
        f = _celdas(0.25).en(X, Z)
        d = _dist_paredes(X, Z)
        ok = _relieve().calle[f] & (d >= min(0.9, float(d.max())))
        c = np.hypot(X - x, Z - z) + 100 * ~ok
        k = int(np.argmin(c))
        out[s['equipo']].append((round(float(X[k]), 2), round(float(Z[k]), 2), round(float(altura(X[k], Z[k])), 3)))
    return dict(out)


@functools.lru_cache(None)
def _arboles():
    d = json.loads((DERIVADOS / 'arboles_lidar.json').read_text(encoding='utf-8'))['copas']
    x = np.array([c['E'] for c in d]) - ORIGEN_E
    z = -(np.array([c['N'] for c in d]) - ORIGEN_N)
    y = altura(x, z)
    return [dict(x=round(float(a), 2), z=round(float(b), 2), y=round(float(c), 2), alto=q['alto'], radio=q['radio'])
            for a, b, c, q in zip(x, z, y, d)]


def arboles():
    """[{x, z, y, alto, radio}]: copas de más de 2 m del LiDAR, apoyadas en el suelo del juego."""
    return list(_arboles())


def contorno():
    """Lo que se ve fuera de la zona jugable:
      casas       [Parte] con en_zona = False
      carretera   ejes [(x, z, y)] de la carretera, la glorieta y el ramal suroeste
      rambla      anillos de los cauces (barranco y Rambla de los Molinos)
      bancales    zonas de suelo tipo 'bancal' y 'talud'
      campo       zonas de terreno natural (parcelas rústicas), con sus lindes
      calles      ids de calles que salen de la zona
      caminos     ejes de OSM de más allá de AMBITO: [{nombre, tipo, eje}]"""
    T = _tramos()
    cam = []
    for f in _capa('osm_800m'):
        p, g = f['properties'], f['geometry']
        if p.get('highway') and 'Line' in g['type']:
            for ln in (g['coordinates'] if g['type'].startswith('Multi') else [g['coordinates']]):
                q = np.array([a_juego(*c[:2]) for c in ln])
                fuera = (np.abs(q[:, 0]) > 120) | (np.abs(q[:, 1]) > 140)
                if fuera.any():
                    y = altura(q[:, 0], q[:, 1])
                    cam.append(dict(nombre=p.get('name'), tipo=p['highway'], osm=p.get('osm'),
                                    eje=[(round(float(a), 2), round(float(b), 2), round(float(c), 2)) for (a, b), c in zip(q, y)]))
    zs = _zonas().values()
    return dict(casas=[p for p in partes() if not p.en_zona], carretera=[T[t].eje for t in ('carretera', 'glorieta', 'carretera_so')],
                rambla=[z for z in zs if z.tipo == 'barranco'], bancales=[z for z in zs if z.tipo in ('bancal', 'talud')],
                campo=[z for z in zs if z.tipo == 'campo'],
                calles=sorted({t.calle for t in T.values() if any(not (ZONA[0] < q[0] < ZONA[2] and ZONA[1] < q[1] < ZONA[3]) for q in t.eje)}),
                caminos=cam)


def marcas_viales():
    """Pintura de la carretera vista en la ortofoto (aproximada ±0,3 m): [{tipo, puntos | anillo, color, ancho}]."""
    b = '#d8d6cf'
    return [
        dict(tipo='cebreado', color=b, anillo=[(-43.2, -64.7), (-63.2, -53.9), (-57.4, -47.8)]),
        dict(tipo='cebreado', color=b, anillo=[(-73.2, -38.1), (-69, -36.4), (-74.8, -30)]),
        dict(tipo='cebreado', color=b, anillo=[(-62.6, -37.2), (-60.7, -34.4), (-64.5, -32.8)]),
        dict(tipo='cebreado', color=b, anillo=[(-79.6, -38.9), (-80.1, -27.2), (-91.9, -10.4), (-94.0, -11.8), (-83.0, -29.0)]),
        dict(tipo='paso_cebra', color=b, anillo=[(-44.6, -70.6), (-41.6, -72.6), (-36.0, -64.6), (-38.8, -62.2)], ancho=0.5),
    ]


# ---------------------------------------------------------------------------------------------
# Comprobaciones
# ---------------------------------------------------------------------------------------------
# FUENTES.md §11: calle -> (ancho mediano, pendiente media %, pendiente máxima %) medidos sobre el MDT05
DOSIER = {'cuesta': (5.2, 13.6, 20.7), 'garcia': (3.3, 10.9, 22.2), 'era': (8.4, 14.7, 19.7), 'san_gil': (3.3, 16.8, 24.4),
          'san_fernando': (3.8, 14.2, 27.2), 'parba': (3.6, 17.5, 34.6), 'virgen': (3.3, 23.0, 49.2), 'norte': (7.3, 11.2, 17.2),
          'sin_salida': (2.6, 8.7, 30.5), 'naranjo': (2.5, 16.7, 20.9), 'san_juan': (2.9, 3.0, 4.1), 'iglesia': (2.4, 9.1, 11.3),
          'andalucia': (5.3, 2.6, 5.4), 'juan_franco': (5.2, 4.2, 27.6), 'piedra': (8.4, 6.6, 11.2), 'puerta_vera': (8.6, 33.1, 41.7),
          'molina': (3.1, 0.2, 0.9), 'centro': (2.8, 0.9, 6.2), 'real': (10.0, 4.8, 4.9), 'huerta': (None, 13.2, 19.3)}
# pies de fachada a menos de 12 m de la cámara, leídos en fotos con las cámaras de derived/vistas.json: (x, z, cota). El margen es
# lo que se mueven esas cámaras. García sale 0,2-0,4 m baja entera (la cámara de la 033, no el suelo)
FOTOS = {
    'virgen (047)': [(-6.5, 90.9, 9.22), (-5.5, 90.9, 8.82), (-2.45, 90.9, 7.60), (-0.56, 90.9, 7.31), (1.93, 90.9, 6.51), (6.26, 91, 5.48),
                     (-6.04, 93.3, 8.93), (-5.55, 93.3, 8.86), (-3.55, 93.3, 8.36), (-2.98, 93.3, 8.16), (-0.38, 93.3, 7.46),
                     (12.41, 93.3, 4.11)],
    'parba (048)': [(69.4, 58.2, -4.84), (68.2, 58.4, -4.50), (67.3, 58.5, -4.25), (66.1, 58.6, -3.93), (63.4, 58.9, -3.36),
                    (69.8, 55.3, -5.53), (68.8, 55.4, -5.25), (67.4, 55.7, -4.83), (63.7, 56.2, -4.13)],
    'san_fernando (039)': [(59.9, 36.4, -5.20), (60.8, 36.1, -5.51), (62.0, 35.8, -5.76), (63.1, 35.4, -5.98), (65.4, 34.7, -5.90)],
    'garcia (033)': [(-44.4, 30.1, 12.84), (-45.1, 31.2, 12.69), (-45.7, 32.3, 12.72), (-46.5, 33.7, 12.82), (-48.1, 36.6, 13.03)],
    'carretera (040)': [(-44.2, -54.5, -12.2), (-45.4, -53.2, -12.08), (-47.2, -51.6, -12.03), (-49.6, -49.5, -11.9)],
}


def _comprobar(salida):
    t0 = time.time()
    P = particion()
    S, etq = P.S, P.etq
    fallos = []

    def mira(ok, texto):
        print(('  bien   ' if ok else '  FALLO  ') + texto)
        if not ok:
            fallos.append(texto)
    print('PLANO')
    cl = defaultdict(lambda: [0, 0.0])
    for f in range(1, len(S.caras)):
        cl[etq[f][0]][0] += 1
        cl[etq[f][0]][1] += S.area(f)
    print('  ' + '; '.join(f'{k} {n} ({a:.0f} m²)' for k, (n, a) in cl.items()))
    ambito = (AMBITO[2] - AMBITO[0]) * (AMBITO[3] - AMBITO[1])
    suma = sum(a for k, (_, a) in cl.items() if k != 'fuera')
    # la cara exterior tiene que quedar entera fuera del rectángulo: así las demás lo cubren sin huecos (y sin solapes, por ser
    # caras de un mismo plano)
    lx, lz = (AMBITO[0], AMBITO[2]), (AMBITO[1], AMBITO[3])
    den = 0
    for (a, b), f in S.cara.items():
        if f == 0:
            mx, mz = (S.X[a] + S.X[b]) / 2000, (S.Z[a] + S.Z[b]) / 2000
            den += lx[0] + 0.1 < mx < lx[1] - 0.1 and lz[0] + 0.1 < mz < lz[1] - 0.1
    mira(den == 0 and suma >= ambito - 2, f'las caras cubren el ámbito sin huecos: {suma:.0f} m² para un ámbito de {ambito:.0f} '
         f'(lo que pasa son parcelas que salen por el borde)')
    mira(not P.solapes and not P.incoherencias, f'{len(P.solapes)} solapes entre partes, {P.incoherencias} incoherencias')
    ps, es, ars, zs = partes(), edificios(), aristas(), zonas_suelo(True)
    cat = {f['properties']['id'] for f in _capa('catastro_partes')}
    mira(set(p.id for p in ps) <= cat and len(ps) == len(P.info_parte), f'{len(ps)} partes ({sum(p.en_zona for p in ps)} en zona) de {len(es)} edificios')
    mira(all(area_anillo(p.anillos[0]) > 0 and all(area_anillo(h) < 0 for h in p.anillos[1:]) for p in ps + zs), 'orientación de contornos y huecos')
    dif = [abs(p.area - P.info_parte[p.id]['huella_m2']) for p in ps]
    print(f'  área de partes frente al Catastro: diferencia media {np.mean(dif):.2f} m², máxima {max(dif):.2f} m²')
    tipos = defaultdict(lambda: [0, 0.0])
    for z in zonas_suelo():
        tipos[z.tipo][0] += 1
        tipos[z.tipo][1] += z.area
    print('  zonas de suelo: ' + '; '.join(f'{k} {n} ({a:.0f} m²)' for k, (n, a) in sorted(tipos.items(), key=lambda t: -t[1][1])))

    print('ARISTAS')
    t = defaultdict(lambda: [0, 0.0])
    for a in ars:
        k = a.tipo + (' interna' if a.interna else '')
        t[k][0] += 1
        t[k][1] += a.largo
    print('  ' + '; '.join(f'{k} {n} ({L:.0f} m)' for k, (n, L) in t.items()))
    per = sum(math.dist(r[i - 1], r[i]) for p in ps for r in p.anillos for i in range(len(r)))
    mira(abs(per - sum(a.largo for a in ars)) < 0.002 * per, f'suma de aristas {sum(a.largo for a in ars):.0f} m, perímetro {per:.0f} m')
    pares = defaultdict(float)
    for a in ars:
        if a.vecino:
            pares[(a.parte, a.vecino)] += a.largo
    mal = [k for k in pares if abs(pares[k] - pares.get(k[::-1], 0)) > 0.1]
    mira(not mal, f'medianeras recíprocas ({len(pares) // 2} parejas, {len(mal)} descuadradas)')
    fuera = 0
    for a in ars:
        x, z = a.punto(a.largo / 2, 0.05)
        e = donde(x, z)
        fuera += e == ('parte', a.parte)
    mira(fuera <= len(ars) * 0.01, f'normales hacia fuera ({fuera} dudosas de {len(ars)}, aristas de centímetros)')
    po = portales()
    d = [math.dist((q.x, q.z), q.arista.punto(q.s)) for q in po]
    ref_ok = sum(donde(*q.arista.punto(q.s, -0.1))[1] == q.parte for q in po)
    mira(max(d) < 0.01 and ref_ok > 0.98 * len(po), f'{len(po)} portales sobre su fachada; {sum(1 for e in es if e.portales)} edificios con número')

    print('ALTURAS')
    n = 400000
    r = np.random.default_rng(1)
    x, z = r.uniform(ZONA[0], ZONA[2], n), r.uniform(ZONA[1], ZONA[3], n)
    t1 = time.time()
    y = altura(x, z)
    dt = time.time() - t1
    mira(np.isfinite(y).all() and n / dt > 5e5, f'altura(): {n / dt / 1e6:.1f} millones de puntos/s, de {y.min():.2f} a {y.max():.2f} m')
    al = np.array([p.altura for p in ps if p.en_zona])
    print(f'  alero sobre umbral en zona: {al.min():.2f} a {al.max():.2f} m, mediana {np.median(al):.2f}')
    bajos = [a.parte for a in ars if a.tipo == 'calle' and a.largo > 1 and _da_a_calle(a.zona) and
             parte(a.parte).alero < max(y for _, y in a.suelo) + 1.9]
    mira(not bajos, f'ningún alero a menos de 1,9 m de la calle a la que da {sorted(set(bajos))}')
    # continuidad dentro de cada calle y saltos entre zonas vecinas
    R = _relieve()
    nom = _nombres_zona()
    salto = defaultdict(list)
    con_muro = {tuple(sorted(k[:2])) for k in BARRERAS}
    for a, b in S.aristas:
        f, g = S.cara[(a, b)], S.cara[(b, a)]
        if not (R.calle[f] and R.calle[g]):
            continue
        u = np.linspace(0.05, 0.95, 5)
        px = (S.X[a] + (S.X[b] - S.X[a]) * u) / 1000
        pz = (S.Z[a] + (S.Z[b] - S.Z[a]) * u) / 1000
        if not R.dentro(px, pz).all():
            continue
        # en los extremos de un muro el escalón se cierra en menos de medio metro
        cerca = np.array([min(_dist_seg(float(u), float(w), *p, *q)[0] for _, _, lin, _ in BARRERAS for p, q in zip(lin, lin[1:]))
                          for u, w in zip(px, pz)]) < 0.45
        if tuple(sorted((nom[f], nom[g]))) not in con_muro:
            px, pz = px[~cerca], pz[~cerca]
            if not len(px):
                continue
        salto[tuple(sorted((nom[f], nom[g])))] += np.abs(R.en_cara(np.int64(f), px, pz) - R.en_cara(np.int64(g), px, pz)).tolist()
    print('  saltos entre suelos de calle vecinos (> 5 cm; los de muros y bordillos son buscados):')
    for k, v in sorted(salto.items(), key=lambda t: -max(t[1])):
        if max(v) > 0.05:
            print(f'    {k[0]} / {k[1]}: hasta {max(v):.2f} m' + ('  (muro)' if k in con_muro else ''))
    libre = [k for k, v in salto.items() if max(v) > 0.4 and k not in con_muro]
    mira(not libre, f'saltos sin explicar en calles: {libre}')
    ej = _rasantes()
    cr = []
    for t_, i, q, sq in ej['_nudos']:
        cr.append((abs(ej[t_]['y'][i] - float(np.interp(sq, ej[q]['s'], ej[q]['y']))), t_, q))
    mira(max(cr)[0] < 0.02, f'{len(cr)} cruces: diferencia máxima de cota {max(cr)[0] * 100:.1f} cm ({max(cr)[1]} / {max(cr)[2]})')
    h = altura(np.array([400.0, 600, 700]), np.array([0.0, 0, 0])) - altura_horizonte(np.array([400.0, 600, 700]), np.array([0.0, 0, 0]))
    ang = np.linspace(0, 2 * np.pi, 721)
    esc = max(float(np.abs(np.diff(altura_horizonte(np.cos(ang[k]) * np.linspace(250, 720, 471) * 1.41, np.sin(ang[k]) * np.linspace(250, 720, 471) * 1.41))).max()) for k in range(0, 720, 24))
    mira(np.abs(h).max() < 0.05, f'altura() y altura_horizonte() coinciden fuera; mayor cambio por metro en la transición {esc:.2f} m')

    print('CALLES (pendientes en %, entre paréntesis las del dosier, medidas sobre el MDT05)')
    for c in calles().values():
        k = DOSIER.get(c.id, (None,) * 3)
        p = np.concatenate([np.abs(t.pendiente) for t in c.tramos if not t.escalera])
        g = f'  {c.id:12s} {sum(t.largo for t in c.tramos):6.1f} m  ancho {c.ancho_medio:5.2f} ({k[0]})  mín {c.ancho_min:4.2f}  media {100 * p.mean():5.1f} ({k[1]})  máx {100 * p.max():5.1f} ({k[2]})'
        yo = np.concatenate([(_rasantes()[t.id]['y'] - _observaciones()[t.id][1])[_observaciones()[t.id][2] > 0.5] for t in c.tramos] or [[0]])
        print(g + (f'  dif. con LiDAR {np.abs(yo).mean():.2f} media, {np.abs(yo).max():.2f} máx' if len(yo) else ''))
    for c, v in FOTOS.items():
        d = np.array([altura(x, z) - y for x, z, y in v])
        mira(np.abs(d).max() < 0.55, f'foto {c}: {len(v)} pies de fachada, diferencia media {d.mean():+.2f}, máxima {np.abs(d).max():.2f} m')
    s = [(k, i, p) for k, v in salidas().items() for i, p in enumerate(v)]
    dp = _dist_paredes(np.array([p[0] for *_, p in s]), np.array([p[2 - 1] for *_, p in s]))
    mira(dp.min() > 0.6, f'{len(s)} salidas, a {dp.min():.2f} m o más de una pared')
    m = Counter(q.tipo for q in muros())
    print(f'  muros: {dict(m)}; escaleras: {[(e.id, len(e.peldanos), round(e.contrahuella, 3)) for e in escaleras()]}')
    try:
        salida.mkdir(parents=True, exist_ok=True)
        for r in _laminas(salida):
            print('  lámina', r)
    except ImportError:
        print('  sin PIL: no se dibujan láminas')
    print(f'{"TODO BIEN" if not fallos else str(len(fallos)) + " FALLOS"} en {time.time() - t0:.1f} s')
    return len(fallos)


COLOR = {'adoquin_rojo': (214, 120, 96), 'adoquin_gris': (150, 150, 160), 'losa': (232, 208, 160), 'canto': (120, 140, 150),
         'hormigon': (190, 190, 180), 'cemento': (165, 160, 150), 'asfalto': (90, 90, 100), 'acera': (240, 150, 130), 'tierra': (170, 140, 90),
         'patio': (225, 240, 190), 'bancal': (240, 220, 90), 'escalera': (200, 60, 200), 'barranco': (90, 150, 110), 'talud': (200, 190, 150),
         'jardin': (90, 190, 80), 'campo': (150, 180, 120), 'muro': (60, 60, 60)}


def _laminas(salida, k=10):
    """cuatro cuadrantes de la zona: tipos de suelo, casas, muros, ejes con su cota y portales, sobre la ortofoto si está."""
    from PIL import Image, ImageDraw, ImageFont
    fu = ImageFont.load_default(size=11)
    orto = sorted((FUENTES / 'raw' / 'pnoa' / 'pnoa_025m_500m').glob('pnoa_*.png'))
    out = []
    for nombre, (x0, z0, x1, z1) in {'no': (-105, -132, 5, 5), 'ne': (-5, -132, 105, 5), 'so': (-105, -5, 5, 132), 'se': (-5, -5, 105, 132)}.items():
        W, H = int((x1 - x0) * k), int((z1 - z0) * k)

        def q(p):
            return (p[0] - x0) * k, (p[1] - z0) * k
        im = Image.new('RGB', (W, H), (255, 255, 255))
        d = ImageDraw.Draw(im)
        for z in sorted(zonas_suelo(True), key=lambda z: -z.area):
            d.polygon([q(p) for p in z.anillos[0]], fill=COLOR.get(z.tipo, (255, 0, 255)), outline=(0, 90, 200))
        for p in partes():
            d.polygon([q(v) for v in p.anillos[0]], fill={'teja': (222, 190, 170), 'azotea': (236, 236, 240), 'chapa': (170, 190, 210)}[p.cubierta], outline=(60, 30, 20))
        if orto:
            c = Image.new('RGB', (W, H), (255, 255, 255))
            for f in orto:
                g = [float(v) for v in f.with_suffix('.pgw').read_text().split()]
                o = Image.open(f).convert('RGB')
                ox, oz = g[4] - g[0] / 2 - ORIGEN_E, -(g[5] - g[3] / 2 - ORIGEN_N)
                px, pz = round((ox - x0) * k), round((oz - z0) * k)
                w, h = round(o.width * g[0] * k), round(-o.height * g[3] * k)
                if px < W and pz < H and px + w > 0 and pz + h > 0:
                    a, b = max(0, px), max(0, pz)
                    a1, b1 = min(W, px + w), min(H, pz + h)
                    e = o.width / w
                    c.paste(o.transform((a1 - a, b1 - b), Image.EXTENT, ((a - px) * e, (b - pz) * e, (a1 - px) * e, (b1 - pz) * e),
                                        Image.BICUBIC), (a, b))
            im = Image.blend(im, c, 0.5)
            d = ImageDraw.Draw(im)
        for a in aristas():
            if a.tipo != 'medianera':
                d.line([q(a.a), q(a.b)], fill={'calle': (200, 0, 0), 'patio': (0, 120, 0), 'exterior': (0, 0, 200)}[a.tipo], width=2)
        for m in muros():
            d.line([q(v) for v in m.pie], fill={'tapia': (120, 90, 0), 'contencion': (255, 0, 255), 'carretera': (255, 0, 0), 'pretil': (0, 200, 255)}[m.tipo], width=3)
        for t in tramos().values():
            d.line([q(v) for v in t.eje], fill=(20, 20, 20))
            for i in range(0, len(t.eje), 8):
                d.text(q(t.eje[i]), f'{t.eje[i][2]:.1f}', fill=(0, 0, 0), font=fu)
        for e in escaleras():
            for p in e.peldanos:
                d.line([q(p.izq1), q(p.der1)], fill=(255, 255, 255))
        for o in portales():
            if x0 < o.x < x1 and z0 < o.z < z1:
                X, Y = q((o.x, o.z))
                d.ellipse([X - 3, Y - 3, X + 3, Y + 3], fill=(0, 0, 0))
                d.text((X + 4, Y - 6), o.numero, fill=(0, 0, 160), font=fu)
        for h in hitos():
            X, Y = q((h.x, h.z))
            d.text((X, Y), h.id, fill=(200, 0, 0), font=fu)
        ruta = salida / f'control_{nombre}.png'
        im.save(ruta)
        out.append(ruta)
    return out


def _principal():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--comprobar', action='store_true', help='pruebas y láminas de control')
    ap.add_argument('--salida', default=str(CACHE / 'control'), help='carpeta de las láminas')
    a = ap.parse_args()
    if a.comprobar:
        return _comprobar(Path(a.salida))
    ap.print_help()
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from lvl_albanchez import datos as _yo                        # así la caché guarda las clases con su nombre de módulo
    sys.exit(1 if _yo._principal() else 0)
