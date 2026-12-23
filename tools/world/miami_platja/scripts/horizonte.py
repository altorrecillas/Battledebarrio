#!/usr/bin/env python3
"""Datos del horizonte de Miami Platja. Uso: python3 -I horizonte.py <carpeta_nueva>
- Relieve MDT25 del IGN por WCS (CC BY 4.0 scne.es), en ETRS89 geográficas (EPSG:4258): GeoTIFF.
- Ortofoto territorial del ICGC por WMS (CC BY 4.0) a 2,5 m/px, EPSG:25831: 4 teselas de 8 km.
Se para si en total pasa de 35 MB."""
import sys, os, json, math, urllib.request, urllib.parse
D = sys.argv[1]; os.makedirs(D); TOPE = 35_000_000; usado = 0
E0, N0, E1, N1 = 305000, 4525000, 350000, 4572000      # relieve
OX, OY, LADO, PX = 319000, 4534000, 8000, 3200          # ortofoto: 2 x 2 teselas

def geo(E, N, zona=31):
    """UTM ETRS89 a latitud y longitud en grados."""
    a, f = 6378137.0, 1 / 298.257222101; e2 = f * (2 - f); ep = e2 / (1 - e2); k0 = .9996
    mu = N / k0 / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256)); q = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p = mu + (1.5 * q - 27 * q ** 3 / 32) * math.sin(2 * mu) + (21 * q * q / 16 - 55 * q ** 4 / 32) * math.sin(4 * mu) + 151 * q ** 3 / 96 * math.sin(6 * mu)
    s, c, t = math.sin(p), math.cos(p), math.tan(p) ** 2; C = ep * c * c; n = a / math.sqrt(1 - e2 * s * s); r = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; d = (E - 500000) / (n * k0)
    la = p - n * math.tan(p) / r * (d * d / 2 - (5 + 3 * t + 10 * C - 4 * C * C - 9 * ep) * d ** 4 / 24)
    lo = (d - (1 + 2 * t + C) * d ** 3 / 6 + (5 - 2 * C + 28 * t) * d ** 5 / 120) / c
    return math.degrees(la), math.degrees(lo) + zona * 6 - 183

def baja(u, n, firma):
    global usado
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-pipeline/1.0'}), timeout=100); b = bytearray()
    while t := r.read(1 << 18):
        b += t
        if usado + len(b) > TOPE: raise SystemExit(f'Se pasa de {TOPE/1e6:.0f} MB: paro en {n}')
    usado += len(b)
    if not any(bytes(b[:len(f)]) == f for f in firma): raise SystemExit(f'{n}: respuesta inesperada: {bytes(b[:300])!r}')
    open(f'{D}/{n}.tmp~', 'wb').write(b); os.replace(f'{D}/{n}.tmp~', f'{D}/{n}'); print(n, f'{len(b)/1e6:.1f} MB', flush=True)

esq = [geo(E, N) for E in (E0, E1) for N in (N0, N1)]; la0, la1 = min(p[0] for p in esq), max(p[0] for p in esq); lo0, lo1 = min(p[1] for p in esq), max(p[1] for p in esq)
print(f'lat {la0:.5f}..{la1:.5f} lon {lo0:.5f}..{lo1:.5f}')
modo = sys.argv[2] if len(sys.argv) > 2 else 'lat,long'; ejes = modo.split(',')
base = 'https://servicios.idee.es/wcs-inspire/mdt?service=WCS&version=2.0.1&request='
u = base + f'GetCoverage&CoverageId=Elevacion4258_25&subset={ejes[0]}({la0:.6f},{la1:.6f})&subset={ejes[1]}({lo0:.6f},{lo1:.6f})&format=image/tiff'
baja(u, 'mdt25_ign_epsg4258.tif', [b'II*\0', b'MM\0*', b'II+\0'])
for i in range(2):
    for j in range(2):
        x, y = OX + i * LADO, OY + j * LADO
        baja('https://geoserveis.icgc.cat/servei/catalunya/orto-territorial/wms?' + urllib.parse.urlencode(dict(SERVICE='WMS', VERSION='1.3.0', REQUEST='GetMap', LAYERS='ortofoto_25cm_color_2025', STYLES='', CRS='EPSG:25831', BBOX=f'{x},{y},{x+LADO},{y+LADO}', WIDTH=PX, HEIGHT=PX, FORMAT='image/jpeg')), f'orto_2m5_{x}_{y}.jpg', [b'\xff\xd8'])
json.dump(dict(relieve=dict(url=u, epsg=4258, lat=[la0, la1], lon=[lo0, lo1], licencia='CC BY 4.0 scne.es'), ortofoto=dict(epsg=25831, m_por_px=LADO / PX, lado_m=LADO, esquina='suroeste en el nombre', licencia='CC BY 4.0 ICGC'), bytes=usado), open(f'{D}/horizonte.json', 'w'), indent=1)
print(f'total {usado/1e6:.1f} MB')
