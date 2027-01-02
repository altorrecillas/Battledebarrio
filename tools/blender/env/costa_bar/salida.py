"""Del .npz de cada objeto a su GLB (tres niveles y colisión) y su ficha en el manifiesto del borrador. Python del sistema, sin Blender.

Las láminas van fuera, al lado del GLB y compartidas. El material se llama según lo que el juego hace con él (src/world/props.js y vehicles.js):
  mp_barrio               extras.coche = 'comun': color, normal y ORM, con la oclusión de COLOR_0
  mp_barrio_chapa_paint   laca y color de instancia donde el alfa del color vale 1
  mp_barrio_obra_paint    lo mismo, mate
  mp_barrio_glass         extras.coche = 'luna': cristal con gotas
"""
import json
import os
import struct
import subprocess

import numpy as np

from costa_veh.salida import COMUNES, RAIZ, VPACK, Glb, ejes, funde

LAMINAS = [f'mp_barrio{h}_{k}.webp' for h in ('', '_chapa', '_obra') for k in ('color', 'normal', 'orm')] + ['mp_barrio_lunas.webp']
TINTES = dict(
    autobus=dict(crema=[.62, .60, .52], verde=[.10, .30, .22], granate=[.24, .030, .036]), obra=dict(ocre=[.46, .20, .035], azul=[.045, .13, .27], verde=[.045, .17, .10], teja=[.33, .075, .035], gris=[.32, .34, .34]),
    camion=dict(blanco=[.74, .74, .71], azul=[.05, .13, .26], gris=[.34, .35, .36]), grua=dict(amarillo=[.72, .40, .025], naranja=[.62, .17, .02]),
    barrera=dict(verde_palido=[.40, .58, .38], celeste=[.23, .50, .66], verde=[.055, .30, .13], blanco=[.74, .74, .71]),
    lona=dict(azul=[.036, .105, .215], verde=[.040, .140, .085], crema=[.47, .41, .29], granate=[.20, .032, .032], gris=[.20, .215, .225], ocre=[.37, .185, .042]), saca=dict(blanco=[.66, .65, .60], crudo=[.58, .55, .47]), flexible=dict(rojo=[.50, .03, .025], verde=[.05, .30, .12]),
    bici=dict(rosa=[.62, .11, .22], turquesa=[.04, .36, .38]), pelota=dict(amarillo=[.80, .55, .03], blanco=[.78, .78, .74]))


def materiales(usa, nombre):
    """(materiales, texturas, imágenes) de glTF para las claves usadas."""
    img, tex, mats, ix = [], [], [], {}

    def t(uri):
        if uri not in img:
            img.append(uri)
        return dict(index=img.index(uri))
    for u in usa:
        ix[u] = len(mats)
        if u in ('comun', 'coches'):
            p = 'mp_barrio' if u == 'comun' else 'mp_coches'
            mats.append(dict(name=p, pbrMetallicRoughness=dict(baseColorTexture=t(p + '_color.webp'), metallicRoughnessTexture=t(p + '_orm.webp'), metallicFactor=1., roughnessFactor=1.),
                             normalTexture=t(p + '_normal.webp'), occlusionTexture=t(p + '_orm.webp'), extras=dict(coche='comun')))
        elif u in ('chapa', 'obra'):
            p = 'mp_barrio_' + u
            mats.append(dict(name=p + '_paint', pbrMetallicRoughness=dict(baseColorTexture=t(p + '_color.webp'), metallicRoughnessTexture=t(p + '_orm.webp'), metallicFactor=1., roughnessFactor=1.),
                             normalTexture=t(p + '_normal.webp'), occlusionTexture=t(p + '_orm.webp'), extensions=dict(KHR_materials_clearcoat=dict(clearcoatFactor=1., clearcoatRoughnessFactor=.06))))
        elif u == 'cab_paint':
            mats.append(dict(name=nombre + '_paint', pbrMetallicRoughness=dict(baseColorTexture=t('mp_furgones_pintura.webp'), metallicFactor=0., roughnessFactor=.4),
                             extensions=dict(KHR_materials_clearcoat=dict(clearcoatFactor=1., clearcoatRoughnessFactor=.05, clearcoatTexture=t(COMUNES[3]))), extras=dict(coche='pintura', metros=METROS['p'])))
        else:
            a, m = ('mp_barrio_lunas.webp', 2.0) if u == 'glass' else ('mp_furgones_lunas.webp', METROS['l'])
            mats.append(dict(name='mp_barrio_glass' if u == 'glass' else nombre + '_glass', pbrMetallicRoughness=dict(baseColorTexture=t(a), metallicFactor=0., roughnessFactor=.05), alphaMode='BLEND',
                             extensions=dict(KHR_materials_clearcoat=dict(clearcoatFactor=1., clearcoatRoughnessFactor=.05, clearcoatTexture=t(COMUNES[3]))), extras=dict(coche='luna', metros=m)))
    tex = [dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(len(img))]
    return mats, tex, [dict(uri=u, mimeType='image/webp', name=u[:-5]) for u in img], ix


_h = os.path.join(os.environ.get('BDB_COCHES') or os.path.join(RAIZ, 'tools', '_work', 'miami', 'coches'), 'mp_furgon_01.hoja.json')
METROS = dict(p=4.4739, l=2.0016)                                                                        # los de la hoja publicada del furgón; si se regenera, mandan los suyos
if os.path.exists(_h):
    _j = json.load(open(_h))
    METROS = dict(p=round(1024 / _j['k_p'], 4), l=round(1024 / _j['k_l'], 4))
ORDEN = ('comun', 'chapa', 'obra', 'cab_paint', 'coches', 'glass', 'cab_glass')


def aligera(d, tra, ob):
    """niveles con menos triángulos sobre los mismos vértices (aligera.mjs de los furgones). ob: {nivel: (triángulos, metros)}."""
    lote, cual = [], []
    for n, (quiero, error) in ob.items():
        hay = {m: len(d[f'{n}|{m}|T']) for m in ORDEN if f'{n}|{m}|T' in d}
        if sum(hay.values()) <= quiero:
            continue
        for m, t in hay.items():
            cual.append((n, m))
            lote.append(dict({k: np.asarray(d[f'{n}|{m}|{k}'], float).round(5).tolist() for k in ('P', 'N', 'UV')}, T=d[f'{n}|{m}|T'].astype(int).tolist(), tris=max(2, int(t * quiero / sum(hay.values()))), error=error))
    if not lote:
        return d
    ent, sal = os.path.join(tra, f'al{os.getpid()}.ent.json'), os.path.join(tra, f'al{os.getpid()}.sal.json')
    json.dump(lote, open(ent, 'w'))
    subprocess.run(['node', os.path.join(RAIZ, 'tools/world/miami_platja/vehiculos/aligera.mjs'), ent, sal], check=True)
    for (n, m), q in zip(cual, json.load(open(sal))):
        T = np.array(q['T'], int).reshape(-1, 3)
        if not len(T):
            for k in ('P', 'N', 'UV', 'ao', 'T'):
                d.pop(f'{n}|{m}|{k}')
            continue
        usa, T2 = np.unique(T, return_inverse=True)
        for k in ('P', 'N', 'UV', 'ao'):
            d[f'{n}|{m}|{k}'] = d[f'{n}|{m}|{k}'][usa]
        d[f'{n}|{m}|T'] = T2.reshape(-1, 3).astype(np.uint32)
    os.remove(ent), os.remove(sal)
    return d


def escribe(cid, tra, sal, F):
    d = dict(np.load(os.path.join(tra, cid + '.npz')))
    d = aligera(d, tra, F.get('aligera', {}))
    usa = [m for m in ORDEN if any(f'{n}|{m}|P' in d for n in range(3))]
    mats, tex, img, ix = materiales(usa, cid)
    g, nodos, mallas, tris = Glb(), [], [], []
    for n in range(3):
        pr, tt = [], 0
        for m in usa:
            if f'{n}|{m}|P' in d:
                q = {k: d[f'{n}|{m}|{k}'] for k in ('P', 'N', 'UV', 'T', 'ao')}
                pr.append(g.prim(q['P'], q['N'], q['T'], ix[m], q['UV'], None if m in ('chapa', 'obra', 'glass') else q['ao']))
                tt += len(q['T'])
        if not pr:
            break
        tris.append(tt)
        mallas.append(dict(name=f'{cid}_LOD{n}', primitives=pr))
        nodos.append(dict(name=f'{cid}_LOD{n}', mesh=n, extras=dict(surface=F['surface'])))
    if 'COL|P' in d:
        V, T = d['COL|P'], d['COL|T']
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        fn = np.cross(b - a, c - a)
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
        mallas.append(dict(name='COL', primitives=[g.prim(V[T].reshape(-1, 3), np.repeat(fn, 3, 0), np.arange(len(T) * 3).reshape(-1, 3))]))
        nodos.append(dict(name='COL', mesh=len(mallas) - 1, extras=dict(surface=F['surface'], collider=True)))
    ex = dict(prop=cid, surface=F['surface'], category=F['category'], pivot='origin', texture_size=2048)
    if len(tris) > 1:
        ex.update(lod_dist=F['lejos'][0])
    if len(tris) > 2:
        ex.update(lod2_dist=F['lejos'][1])
    nodos.append(dict(name=cid, children=list(range(len(nodos))), extras=ex))
    while len(g.bin) % 4:
        g.bin.append(0)
    J = dict(asset=dict(version='2.0', generator='costa_barrio.py'), extensionsUsed=['KHR_materials_clearcoat', 'EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'], scene=0, scenes=[dict(nodes=[len(nodos) - 1])],
             nodes=nodos, meshes=mallas, materials=mats, textures=tex, images=img, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], accessors=g.acc, bufferViews=g.vistas, buffers=[dict(byteLength=len(g.bin))])
    j = json.dumps(J, separators=(',', ':'), ensure_ascii=False).encode()
    j += b' ' * (-len(j) % 4)
    crudo, fin = os.path.join(tra, cid + '.crudo.glb'), os.path.join(sal, cid + '.glb')
    with open(crudo, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 20 + len(j) + 8 + len(g.bin)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(g.bin), 0x004E4942) + g.bin)
    subprocess.run(['node', VPACK, crudo, fin + '.tmp~', '--quiet'], check=True, cwd=RAIZ)
    os.replace(fin + '.tmp~', fin)
    os.remove(crudo)
    P0 = np.vstack([ejes(d[f'0|{m}|P']) for m in usa if f'0|{m}|P' in d])
    nt = len(d['COL|T']) if 'COL|T' in d else 0
    e = dict(id=cid, file=cid + '.glb', node=cid, size=[round(float(q), 3) for q in np.ptp(P0, axis=0)], tris=tris[0], sizeKB=os.path.getsize(fin) // 1024, surface=F['surface'], category=F['category'],
             collider='mesh' if nt else None, colliderNode='COL' if nt else None, lod1=f'{cid}_LOD1' if len(tris) > 1 else None, lod1Tris=tris[1] if len(tris) > 1 else None, lod2Tris=tris[2] if len(tris) > 2 else None,
             materials=[m['name'] for m in mats], pivot='origin', notes=F['notas'], meshopt=True)
    if F.get('tinte'):
        t_ = TINTES[F['tinte']]
        e['tint'] = dict(default=next(iter(t_.values())), suggested=t_)
    print(f'{cid}: {" / ".join(map(str, tris))} triángulos, COL {nt}, {e["sizeKB"]} KB, {e["size"][0]:.2f} × {e["size"][1]:.2f} × {e["size"][2]:.2f} m, y de {P0[:, 1].min():.3f} a {P0[:, 1].max():.3f}', flush=True)
    return e
