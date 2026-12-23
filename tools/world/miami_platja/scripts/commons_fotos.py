#!/usr/bin/env python3
"""Fotos de Miami Platja de Wikimedia Commons con licencia abierta (solo referencia). Uso: python3 -I commons_fotos.py <listado_api.json> <carpeta>"""
import sys, os, json, re, time, urllib.request, urllib.parse, urllib.error
P = [p for p in json.load(open(sys.argv[1]))['query']['pages'].values() if 'Miami P' in p['title']]; D = sys.argv[2]; UA = {'User-Agent': 'asset-pipeline/1.0'}
q = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', format='json', prop='imageinfo', iiprop='url|size|sha1|extmetadata', titles='|'.join(p['title'] for p in P), iiextmetadatafilter='LicenseShortName|LicenseUrl|Artist|DateTimeOriginal'))
d = json.load(urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=40)); L = []
for p in d['query']['pages'].values():
    i = p['imageinfo'][0]; m = i['extmetadata']; n = re.sub(r'[^\w.-]+', '_', p['title'][5:])
    if os.path.exists(f'{D}/{n}') and os.path.getsize(f'{D}/{n}') == i['size']: b = open(f'{D}/{n}', 'rb').read()
    else:
        for k in range(5):   # Wikimedia limita el ritmo: se espera lo que pida
            try: b = urllib.request.urlopen(urllib.request.Request(i['url'], headers=UA), timeout=60).read(); break
            except urllib.error.HTTPError as x:
                if x.code != 429 or k == 4: raise
                time.sleep(max(30, int(x.headers.get('Retry-After') or 0)))
        open(f'{D}/{n}', 'wb').write(b); time.sleep(8)
    L.append(dict(archivo=n, pagina=i['descriptionurl'], licencia=m.get('LicenseShortName', {}).get('value'), licencia_url=m.get('LicenseUrl', {}).get('value'), autoria=re.sub('<[^>]+>', '', m.get('Artist', {}).get('value', '')).strip(), fecha=m.get('DateTimeOriginal', {}).get('value'))); print(n, len(b), L[-1]['licencia'])
json.dump(L, open(f'{D}/licencias.json', 'w'), ensure_ascii=False, indent=1)
