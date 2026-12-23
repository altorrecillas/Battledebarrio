"""Conversión lat/lon (ETRS89, elipsoide GRS80) <-> UTM huso 30N (EPSG:25830).

Python puro, sin dependencias. Series de Krüger hasta n^4: error por debajo del milímetro
dentro del huso. ETRS89 y WGS84 difieren menos de 1 m en España (deriva de la placa
euroasiática); para un mapa de juego se tratan como iguales.

Uso como script:
    python3 -I geo.py LAT LON          -> E N
    python3 -I geo.py --inv E N        -> LAT LON
"""
import math
import sys

A_GRS80 = 6378137.0
F_GRS80 = 1 / 298.257222101
K0 = 0.9996
E0 = 500000.0
N0 = 0.0


def _consts():
    n = F_GRS80 / (2 - F_GRS80)
    A = A_GRS80 / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    alpha = (
        n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16 + 41 * n**4 / 180,
        13 * n**2 / 48 - 3 * n**3 / 5 + 557 * n**4 / 1440,
        61 * n**3 / 240 - 103 * n**4 / 140,
        49561 * n**4 / 161280,
    )
    beta = (
        n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96 - n**4 / 360,
        n**2 / 48 + n**3 / 15 - 437 * n**4 / 1440,
        17 * n**3 / 480 - 37 * n**4 / 840,
        4397 * n**4 / 161280,
    )
    delta = (
        2 * n - 2 * n**2 / 3 - 2 * n**3 + 116 * n**4 / 45,
        7 * n**2 / 3 - 8 * n**3 / 5 - 227 * n**4 / 45,
        56 * n**3 / 15 - 136 * n**4 / 35,
        4279 * n**4 / 630,
    )
    return n, A, alpha, beta, delta


_N, _A, _ALPHA, _BETA, _DELTA = _consts()


def lon0(zone=30):
    return math.radians(zone * 6 - 183)


def ll2utm(lat, lon, zone=30):
    """Grados decimales -> (E, N) en metros, UTM huso `zone` norte."""
    phi = math.radians(lat)
    lam = math.radians(lon) - lon0(zone)
    c = 2 * math.sqrt(_N) / (1 + _N)
    t = math.sinh(math.atanh(math.sin(phi)) - c * math.atanh(c * math.sin(phi)))
    xi_p = math.atan2(t, math.cos(lam))
    eta_p = math.atanh(math.sin(lam) / math.sqrt(1 + t * t))
    e = eta_p
    nn = xi_p
    for j, a in enumerate(_ALPHA, start=1):
        e += a * math.cos(2 * j * xi_p) * math.sinh(2 * j * eta_p)
        nn += a * math.sin(2 * j * xi_p) * math.cosh(2 * j * eta_p)
    return E0 + K0 * _A * e, N0 + K0 * _A * nn


def utm2ll(E, N, zone=30):
    """(E, N) UTM huso `zone` norte -> (lat, lon) en grados decimales."""
    xi = (N - N0) / (K0 * _A)
    eta = (E - E0) / (K0 * _A)
    xi_p, eta_p = xi, eta
    for j, b in enumerate(_BETA, start=1):
        xi_p -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
        eta_p -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    phi = chi
    for j, d in enumerate(_DELTA, start=1):
        phi += d * math.sin(2 * j * chi)
    lam = lon0(zone) + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(phi), math.degrees(lam)


def bbox_utm(cx, cy, w, h=None):
    """Caja (xmin, ymin, xmax, ymax) de w x h metros centrada en (cx, cy)."""
    h = w if h is None else h
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def bbox_ll(b, zone=30):
    """Caja UTM -> caja lat/lon envolvente (s, w, n, e) de sus cuatro esquinas."""
    pts = [utm2ll(x, y, zone) for x in (b[0], b[2]) for y in (b[1], b[3])]
    lats = [p[0] for p in pts]
    lons = [p[1] for p in pts]
    return (min(lats), min(lons), max(lats), max(lons))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--inv":
        la, lo = utm2ll(float(sys.argv[2]), float(sys.argv[3]))
        print(f"{la:.7f} {lo:.7f}")
    elif len(sys.argv) == 3:
        x, y = ll2utm(float(sys.argv[1]), float(sys.argv[2]))
        print(f"{x:.2f} {y:.2f}")
    else:
        print(__doc__)
        sys.exit(1)
