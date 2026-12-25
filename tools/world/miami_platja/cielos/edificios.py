"""Plantas de los edificios de alrededor (Catastro, INSPIRE BU), para las siluetas del panorama. Solo biblioteca estándar: se lanza con -I.

    python3 -I edificios.py <zip del Catastro> <salida.json> E0 N0 E1 N1        → [[plantas, [anillo exterior], [huecos]…], …] en EPSG:25831
"""
import json
import os
import re
import sys
import zipfile

zf, sal = sys.argv[1:3]
e0, n0, e1, n1 = map(float, sys.argv[3:7])
assert os.path.getsize(zf) < 200e6
z = zipfile.ZipFile(zf)
i = next(q for q in z.infolist() if q.filename.endswith('.buildingpart.gml'))
assert i.file_size < 400e6, 'archivo mayor de lo esperado'
pos, plantas = re.compile(r'<gml:(exterior|interior)>.*?<gml:posList[^>]*>([-\d. \n]+)</gml:posList>', re.S), re.compile(r'numberOfFloorsAboveGround>(\d+)<')
out, resto = [], ''
with z.open(i) as f:
    while True:
        b = f.read(4 << 20)
        resto += b.decode('utf-8', 'replace')
        trozos = resto.split('</bu-ext2d:BuildingPart>')
        resto = trozos.pop() if b else ''
        for t in trozos:
            a = []
            for tipo, s in pos.findall(t):
                v = [round(float(q), 2) for q in s.split()]
                a.append([tipo == 'exterior', list(zip(v[::2], v[1::2]))])
            if not a or not a[0][1] or not (e0 < a[0][1][0][0] < e1 and n0 < a[0][1][0][1] < n1):
                continue
            p = plantas.search(t)
            out.append([int(p.group(1)) if p else 1] + a)
        if not b:
            break
json.dump(out, open(sal + '.tmp', 'w'))
os.replace(sal + '.tmp', sal)
print(f'edificios: {len(out)} partes')
