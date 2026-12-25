# Battle de Barrio - borde del pelo: las tarjetas que caen en el límite de la barba, la ceja o la línea del pelo pasan a los dibujos «ralos» de la hoja
# de mechones (tex_caras.py, RALOS) y se acortan y tumban; las de dentro, a los tupidos. El borde deja de ser una fila de dientes. Va después de
# build_cabezas.py y antes de montar geo3.blend:
#
#   blender -b --factory-startup -P tools/characters/blender/pelo_borde.py -- entrada.blend CARPETA_CAB salida.blend
#     CARPETA_CAB: la de cab_comun.npz y cab_f1..f6.npz
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils.kdtree import KDTree
import hs_cabeza as HC

RALOS = dict(barba=2, corta=2, pelo=2, ceja=3)
ent, cab, sal = sys.argv[sys.argv.index('--') + 1:][:3]
bpy.ops.wm.open_mainfile(filepath=ent)
g = np.load(os.path.join(cab, 'cab_comun.npz'))
P0 = g['P0'].astype(float)
for fid in ('f1', 'f2', 'f3', 'f4', 'f5', 'f6'):
    o = next((x for x in bpy.data.objects if x.type == 'MESH' and x.name == f'Hair_{fid}'), None)
    if o is None:
        print('sin pelo', fid)
        continue
    cfg = HC.PELO[fid]
    fP = np.load(os.path.join(cab, f'cab_{fid}.npz'))['fP'].astype(float)
    me = o.data
    n = len(me.vertices)
    P = np.empty(n * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
    lv = np.empty(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', lv)
    uvl = me.uv_layers.active.data
    uv = np.empty(len(me.loops) * 2); uvl.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    # px de la casilla
    i = int(fid[1:]) - 1
    x = ((uv[:, 0] % 1.0) * 3 - i % 3) * HC.CASILLA[0]
    y = (1 - (uv[:, 1] * 2 - (1 - i // 3))) * HC.CASILLA[1]
    vx, vy = np.zeros(n), np.zeros(n)
    vx[lv], vy[lv] = x, y
    # tarjetas: componentes conexas
    pad = np.arange(n)
    ed = np.empty(len(me.edges) * 2, np.int64); me.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2)
    while True:
        m = np.minimum(pad[ed[:, 0]], pad[ed[:, 1]])
        q = pad.copy()
        np.minimum.at(q, ed[:, 0], m); np.minimum.at(q, ed[:, 1], m)
        if (q == pad).all():
            break
        pad = q
    kd = KDTree(len(fP))
    for k, p in enumerate(fP):
        kd.insert(p, k)
    kd.balance()
    z = dict(barba=HC.zona_barba(P0, cfg['barba'] or 'rala'), pelo=HC.zona_pelo(P0), ceja=HC.zona_ceja(P0, cfg['ceja'], cfg['mella']))
    z['corta'] = z['barba']
    rg = np.random.default_rng(700 + i)
    x0, y0, x1, _ = HC.RECT['pelo']
    dx = np.zeros(n)
    cuenta = {}
    for c in np.unique(pad):
        v = np.flatnonzero(pad == c)
        ym = vy[v].mean() - y0
        tipo = next((t for t, (a, h, _) in HC.MECHONES.items() if a <= ym < a + h), None)
        if tipo not in RALOS:
            continue
        nd = HC.MECHONES[tipo][2]
        w = (x1 - x0) / nd
        dib = int(np.clip((vx[v].mean() - x0) // w, 0, nd - 1))
        raiz = v[vy[v] > vy[v].max() - 3]
        r = P[raiz].mean(0)
        # densidad media alrededor de la raíz: en el borde baja aunque la raíz esté dentro
        k = np.array([j for _, j, _ in kd.find_n(r, 24)])
        d = float(z[tipo][k].mean())
        borde = d < (0.55 if tipo == 'ceja' else 0.80)
        nuevo = int(rg.integers(RALOS[tipo], nd)) if borde and rg.random() < 0.92 else int(rg.integers(0, RALOS[tipo]))
        dx[v] += (nuevo - dib) * w
        if borde:
            f = 0.62 + 0.38 * np.clip(d / 0.8, 0, 1)
            q = P[v] - r
            P[v] = r + q * f
        a = cuenta.setdefault(tipo, [0, 0]); a[0] += 1; a[1] += borde
    uv[:, 0] += dx[lv] / HC.CASILLA[0] / 3
    uvl.foreach_set('uv', uv.ravel())
    me.vertices.foreach_set('co', P.ravel())
    me.update()
    print('pelo', fid, {k: tuple(int(q) for q in v) for k, v in cuenta.items()})
bpy.ops.wm.save_as_mainfile(filepath=sal, compress=True)
print('PELO OK')
