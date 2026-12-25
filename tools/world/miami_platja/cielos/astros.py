"""Posición del sol, giro de las estrellas y catálogo de las más brillantes (coordenadas J2000 y magnitudes de dominio público)."""
import math

import numpy as np

LAT, LON = 41.00928, 0.94019                     # centro del mapa
CONVERGENCIA = 1.35                              # rumbo de cuadrícula = verdadero + 1,35°
GIRO_X = 33.7                                    # rumbo de cuadrícula al que mira +x


def az_juego(az_verdadero):
    """Azimut verdadero → de juego (0 = −z, 90 = +x)."""
    return (az_verdadero + CONVERGENCIA - GIRO_X + 90.0) % 360.0


def dia_juliano(a, m, d, h):
    if m <= 2:
        a, m = a - 1, m + 12
    b = 2 - a // 100 + a // 100 // 4
    return int(365.25 * (a + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5 + h / 24.0


def _horizontales(jd, ra, dec):
    """(altura, azimut verdadero) en grados de unas coordenadas ecuatoriales en grados."""
    t = (jd - 2451545.0) / 36525.0
    gmst = 280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * t * t
    H = np.radians((gmst + LON - ra) % 360.0)
    f, d = math.radians(LAT), np.radians(dec)
    al = np.arcsin(math.sin(f) * np.sin(d) + math.cos(f) * np.cos(d) * np.cos(H))
    az = np.arctan2(-np.sin(H) * np.cos(d), np.sin(d) * math.cos(f) - np.cos(d) * np.cos(H) * math.sin(f))
    return np.degrees(al), np.degrees(az) % 360.0


def sol(jd):
    """Altura y azimut verdadero del sol, sin refracción (0,01°)."""
    n = jd - 2451545.0
    L, g = (280.460 + 0.9856474 * n) % 360, math.radians((357.528 + 0.9856003 * n) % 360)
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    e = math.radians(23.439 - 0.0000004 * n)
    ra = math.degrees(math.atan2(math.cos(e) * math.sin(lam), math.cos(lam)))
    dec = math.degrees(math.asin(math.sin(e) * math.sin(lam)))
    al, az = _horizontales(jd, np.array(ra), np.array(dec))
    return float(al), float(az)


# ascensión recta (h), declinación (°), magnitud, índice de color B−V
ESTRELLAS = np.array([
    (14.261, 19.18, -0.05, 1.23), (18.616, 38.78, 0.03, 0.00), (5.278, 45.998, 0.08, 0.80), (19.846, 8.87, 0.76, 0.22), (13.420, -11.16, 0.97, -0.23),
    (16.490, -26.43, 1.06, 1.83), (7.755, 28.03, 1.14, 1.00), (20.690, 45.28, 1.25, 0.09), (10.139, 11.97, 1.40, -0.11), (7.577, 31.89, 1.58, 0.03),
    (12.900, 55.96, 1.77, -0.02), (11.062, 61.75, 1.79, 1.07), (13.792, 49.31, 1.86, -0.19), (17.560, -37.10, 1.62, -0.22), (18.403, -34.38, 1.85, -0.03),
    (2.530, 89.26, 1.98, 0.60), (13.399, 54.93, 2.04, 0.02), (14.845, 74.16, 2.08, 1.47), (11.818, 14.57, 2.13, 0.09), (10.333, 19.84, 2.08, 1.14),
    (15.578, 26.71, 2.23, -0.02), (17.943, 51.49, 2.23, 1.52), (20.370, 40.26, 2.20, 0.68), (11.031, 56.38, 2.37, -0.02), (11.897, 53.69, 2.44, 0.00),
    (14.750, 27.07, 2.37, 0.97), (17.582, 12.56, 2.08, 0.15), (16.006, -22.62, 2.32, -0.12), (14.848, -16.04, 2.75, 0.15), (15.283, -9.38, 2.61, -0.11),
    (15.738, 6.43, 2.65, 1.17), (16.503, 21.49, 2.77, 0.94), (12.263, -17.54, 2.59, -0.11), (12.573, -23.40, 2.65, 0.89), (13.036, 10.96, 2.83, 0.94),
    (12.694, -1.45, 2.74, 0.36), (12.934, 38.32, 2.90, -0.12), (11.235, 20.52, 2.56, 0.12), (12.257, 57.03, 3.31, 0.08), (13.911, 18.40, 2.68, 0.58),
    (17.173, -15.72, 2.43, 0.06), (16.619, -10.57, 2.56, 0.02), (18.921, -26.30, 2.02, -0.22), (19.163, 13.86, 2.99, 0.01), (20.187, -0.82, 3.23, -0.07),
    (19.771, 10.61, 2.72, 1.52), (19.749, 45.13, 2.87, -0.03), (20.770, 33.97, 2.46, 1.03), (21.310, 62.59, 2.44, 0.22), (22.0, 58.2, 3.35, 1.57),
    (0.153, 59.15, 2.27, 0.34), (0.675, 56.54, 2.23, 1.17), (0.945, 60.72, 2.47, -0.15), (17.507, 52.30, 2.79, 0.98), (15.415, 58.97, 3.29, 1.17),
    (9.764, 23.77, 2.98, 0.81), (10.122, 16.76, 3.52, -0.03), (9.460, -8.66, 1.98, 1.44), (18.350, -29.83, 2.70, 1.38), (18.466, -25.42, 2.81, 1.04),
    (16.352, -25.59, 2.89, 0.13), (15.981, -26.11, 2.89, -0.19), (16.091, -19.81, 2.62, -0.07), (17.708, -39.03, 2.41, -0.17), (14.111, -36.37, 2.06, 1.01),
])
# planetas a la vista el 23-6-2025 al anochecer (posición aproximada): Marte en Leo y Mercurio bajo el resplandor
PLANETAS_2025_06_23 = np.array([(10.23, 11.9, 1.4, 1.36), (7.55, 23.2, 0.2, 0.9)])


def color_estrella(bv):
    """Índice de color → RGB lineal de luminancia 1 (temperatura de Ballesteros)."""
    t = 4600.0 * (1 / (0.92 * bv + 1.7) + 1 / (0.92 * bv + 0.62))
    return cuerpo_negro(t)


def cuerpo_negro(T):
    """RGB lineal (blanco D65) de luminancia 1 de un cuerpo negro a T kelvin."""
    import atmosfera as A
    l = A.LAM * 1e-9
    b = l ** -5.0 / (np.exp(0.014388 / (l * T)) - 1)
    c = b @ A.A_RGB
    return np.maximum(c / (c @ A.LUMA), 0.0)


def estrellas(jd, extra=None):
    """Lista de (altura, azimut de juego, magnitud, RGB) de lo que está sobre el horizonte."""
    q = ESTRELLAS if extra is None else np.concatenate([ESTRELLAS, extra])
    al, az = _horizontales(jd, q[:, 0] * 15.0, q[:, 1])
    k = al > 1.0
    return al[k], az_juego(az[k]), q[k, 2], np.array([color_estrella(b) for b in q[k, 3]])


if __name__ == '__main__':
    for n, f in (('23-6-2025 21:45', (2025, 6, 23, 19.75)), ('15-9-2025 10:15', (2025, 9, 15, 8.25))):
        jd = dia_juliano(*f)
        al, az = sol(jd)
        print(f'{n}: altura {al:.2f}°, azimut verdadero {az:.2f}°, de juego {az_juego(az):.2f}°')
