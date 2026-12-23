#!/usr/bin/env python3
"""Ortofoto del ICGC (CC BY 4.0) por WMS en teselas de 4096 px a 25 cm. Uso: python3 -I orto_wms.py <carpeta> <capa> <xmin> <ymin> <xmax> <ymax>"""
import sys, os, json, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
D, capa = sys.argv[1:3]; X0, Y0, X1, Y1 = map(float, sys.argv[3:7]); m = 1024.0; os.makedirs(D, exist_ok=True)
def baja(q):
    x, y = q; n = f'{D}/{capa}_{int(x)}_{int(y)}.jpg'
    u = 'https://geoserveis.icgc.cat/servei/catalunya/orto-territorial/wms?' + urllib.parse.urlencode(dict(SERVICE='WMS', VERSION='1.3.0', REQUEST='GetMap', LAYERS=capa, STYLES='', CRS='EPSG:25831', BBOX=f'{x},{y},{x+m},{y+m}', WIDTH=4096, HEIGHT=4096, FORMAT='image/jpeg'))
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-pipeline/1.0'}), timeout=100); b = r.read()
    if b[:2] != b'\xff\xd8': return n, 'NO es imagen: ' + b[:200].decode('utf8', 'replace')
    open(n + '.tmp~', 'wb').write(b); os.replace(n + '.tmp~', n); return n, len(b)
Q = [(X0 + i * m, Y0 + j * m) for i in range(int(-(-(X1 - X0) // m))) for j in range(int(-(-(Y1 - Y0) // m)))]
with ThreadPoolExecutor(4) as ex: R = list(ex.map(baja, Q))
for n, s in R: print(os.path.basename(n), s)
json.dump(dict(capa=capa, metros_por_tesela=m, px=4096, epsg=25831, esquina='suroeste en el nombre'), open(f'{D}/{capa}.json', 'w'))
