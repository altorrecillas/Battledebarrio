"""Objetos sueltos del Barri de Jaén (mp_jaen): autobús averiado, grúa, camiones, contenedor de obra, marquesina, puestos, macetones, barreras, gavión, pino caído, farolas…

    python3 -m costa_bar.laminas <trabajo>/tex                              láminas (una vez)
    blender -b --factory-startup -P costa_barrio.py -- <trabajo> [ids] [--rapido]        mallas de tres niveles con su oclusión → <id>.npz (solo procesador)
    python3 costa_barrio.py glb <trabajo> <salida> [ids]                    GLB comprimidos y props_manifest.mas.5.json en <salida>
    python3 -m costa_bar.seto <salida> [ids] · python3 -m costa_bar.verde <salida> [ids]        plantas: setos altos y poda · olivo, morera, ramas

Todo dibujado y modelado aquí. Las ruedas y las cabinas de camión y grúa salen de costa_veh (los coches del pueblo). Formas en costa_bar/.
"""
import json
import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)


def en_blender(a):
    import numpy as np
    from costa_bar.formas import oclusion
    from costa_bar.piezas_bar import HACE
    rapido = '--rapido' in a
    a = [q for q in a if not q.startswith('--')]
    sal, ids = a[0], (a[1].split(',') if len(a) > 1 else list(HACE))
    os.makedirs(sal, exist_ok=True)
    for cid in ids:
        h, d = HACE[cid], {}
        for n in range(h.get('niveles', 3)):
            M = h['f'](n)
            oclusion(M, rayos=8 if rapido else (24, 14, 8)[n], alcance=h.get('alcance', 1.5))
            print(f'{cid} LOD{n}: {M.tris()} triángulos', {m: M.tris(m) for m in M.mats()}, flush=True)
            for m in M.mats():
                for k, v in M.junta(m).items():
                    d[f'{n}|{m}|{k}'] = v
        if h.get('col'):
            d['COL|P'], d['COL|T'] = h['col']().saca()
        f = os.path.join(sal, cid + '.npz')
        np.savez_compressed(f + '.tmp~.npz', **d)
        os.replace(f + '.tmp~.npz', f)


def glb(tra, sal, ids):
    from costa_bar import salida as X
    os.makedirs(sal, exist_ok=True)
    for q in X.LAMINAS:
        o, t = os.path.join(tra, 'tex', q), os.path.join(sal, q)
        if os.path.exists(o) and (not os.path.exists(t) or os.path.getmtime(t) < os.path.getmtime(o)):
            shutil.copy2(o, t + '.tmp~')
            os.replace(t + '.tmp~', t)
    fichas = json.load(open(os.path.join(tra, 'fichas.json')))
    sale = {}
    for cid in ids or list(fichas):
        if os.path.exists(os.path.join(tra, cid + '.npz')):
            sale[cid] = X.escribe(cid, tra, sal, fichas[cid])
    f = os.path.join(sal, 'props_manifest.mas.5.json')
    X.funde(f, 'props', sale)


if __name__ == '__main__':
    if 'bpy' in sys.modules or any('blender' in q.lower() for q in sys.argv[:1]):
        args = sys.argv[sys.argv.index('--') + 1:]
        from costa_bar.piezas_bar import HACE
        os.makedirs(args[0], exist_ok=True)
        f = os.path.join(args[0], 'fichas.json')
        json.dump({k: {q: v for q, v in h.items() if q not in ('f', 'col')} for k, h in HACE.items()}, open(f + f'.{os.getpid()}~', 'w'), ensure_ascii=False)
        os.replace(f + f'.{os.getpid()}~', f)
        en_blender(args)
    elif len(sys.argv) > 3 and sys.argv[1] == 'glb':
        glb(sys.argv[2], sys.argv[3], sys.argv[4].split(',') if len(sys.argv) > 4 else None)
