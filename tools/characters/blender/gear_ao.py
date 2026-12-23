# Oclusión ambiental del equipo por variante (canal R de gear_orm), con rayos propios (mathutils.bvhtree).
#
#   gpu.sh blender -b <work>/bake.blend -P tools/characters/blender/gear_ao.py -- <work> [--res 1024] [--rays 40]
#
# Escribe <work>/tex/gear_orm_r.png (LA, res×res): L = oclusión nueva, A = 255 donde se usa. `synth_textures.py --pack`
# la pone en el canal R de gear_orm.webp (verde y azul, rugosidad y metal, no cambian).
#
# Por qué existe: el horneado de stage_bake saca la oclusión del nodo AO de cada material (only_local, solo la propia
# pieza), sin el cuerpo ni las demás piezas. Además, hasta el 23-12 muchas partes cerradas del equipo salían con las
# caras hacia dentro (marco zurdo en place_bm, ya corregido y vigilado por check_orientation): sus rayos chocaban con la
# pared de enfrente → oclusión 0 → negras. El tratamiento de partes invertidas de abajo queda como red de seguridad.
#
# Aquí, por cada pieza y variante que la lleva:
#   - ocluyen solo el cuerpo (Outfit, Boots, la cabeza de esa variante) y las piezas de esa variante que están a menos
#     de la distancia de oclusión; si una pieza la llevan varias variantes, se queda el valor más claro;
#   - las partes con las caras hacia dentro no hacen de obstáculo para nada: en el juego (FrontSide) son cajas huecas
#     de las que solo se ve el interior de las paredes del fondo, con la normal mirando a la cámara, y a través de
#     ellas la placa que hay debajo. Así ni la placa bajo el portacargador ni las cajas anidadas (cargador dentro del
#     portacargador, tapa sobre el bolsillo) se oscurecen por algo que no se ve.
# La distancia de cada cara es la del nodo AO de su material (3–6 cm), como en el horneado original. Ojos, cejas y
# pestañas no se tocan.
import bpy, sys, os, time, math
import numpy as np
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
work = argv[0]
opt = {argv[i][2:]: argv[i + 1] for i in range(1, len(argv) - 1, 2) if argv[i].startswith('--')}
RES = int(opt.get('res', 1024))
NR = int(opt.get("rays", 64))
ONLY = opt.get('only')

CORE = ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_Armband', 'G_Collar']
VARIANTS = {      # = VARIANTS de build_human.py (cara y piezas)
    'lobos_asalto': ('f1', CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Radio', 'G_Helmet', 'G_HeadsetH', 'G_CargoL']),
    'lobos_operador': ('f4', CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Cap', 'G_Headset', 'G_CargoL']),
    'lobos_fusilero': ('f2', CORE + ['G_KneePads', 'G_CargoL', 'G_CargoR', 'G_Helmet', 'G_HeadsetH', 'G_GaiterDown', 'G_Pack']),
    'cuervos_asalto': ('f5', CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_CargoL', 'G_Helmet', 'G_Gaiter', 'G_Glasses',
                                     'G_Pack']),
    'cuervos_operador': ('f3', CORE + ['G_KneePads', 'G_CargoL', 'G_CargoR', 'G_Cap', 'G_Headset', 'G_GaiterDown', 'G_Radio']),
    'cuervos_fusilero': ('f6', CORE + ['G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Helmet', 'G_HeadsetH', 'G_Balaclava',
                                       'G_CargoL']),
}
PROXY = ('Eyes', 'Brows', 'Lashes')
t0 = time.time()
dg = bpy.context.evaluated_depsgraph_get()
OB = bpy.data.objects


def mesh_data(o, uv=False):
    """Triángulos en el mundo: vértices, índices, normales de esquina, uv (atlas), material y parte suelta."""
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    mw = np.array(o.matrix_world)
    co = np.array([v.co for v in me.vertices], dtype=np.float64)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    me.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64).reshape(-1, 3)
    out = dict(co=co, tris=tris)
    if uv:
        loops = np.array([t.loops[:] for t in me.loop_triangles], dtype=np.int64).reshape(-1, 3)
        nm = np.array([n.vector[:] for n in me.corner_normals], dtype=np.float64)
        nmat = np.linalg.inv(mw[:3, :3]).T
        nm = nm @ nmat.T
        nm /= np.linalg.norm(nm, axis=1, keepdims=True) + 1e-12
        uvd = np.array([l.uv[:] for l in me.uv_layers['atlas'].data], dtype=np.float64)
        out.update(loops=loops, nm=nm, uv=uvd, poly=np.array([t.polygon_index for t in me.loop_triangles]),
                   mat=np.array([me.polygons[t.polygon_index].material_index for t in me.loop_triangles]))
        # partes sueltas (por vértices compartidos) y volumen con signo de cada una
        par = np.arange(len(co))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b, c in tris:
            ra, rb, rc = find(a), find(b), find(c)
            par[rb] = ra
            par[find(rc)] = ra
        root = np.array([find(i) for i in range(len(co))])
        tpart = root[tris[:, 0]]
        _, tpart = np.unique(tpart, return_inverse=True)
        p0, p1, p2 = co[tris[:, 0]], co[tris[:, 1]], co[tris[:, 2]]
        tv = np.einsum('ij,ij->i', p0, np.cross(p1, p2)) / 6.0
        vol = np.bincount(tpart, tv)
        out.update(part=tpart, inverted=vol < 0)
    eo.to_mesh_clear()
    return out


# ---------------------------------------------------------------- geometría
gear = sorted([o for o in OB if o.type == 'MESH' and o.name.startswith('G_')], key=lambda o: o.name)
proxies = [o for o in OB if o.type == 'MESH' and o.name.split('_')[0] in PROXY]
body_names = ['Outfit', 'Boots'] + [f'Head_f{i}' for i in range(1, 7)]
G = {o.name: mesh_data(o, uv=True) for o in gear}
B = {n: mesh_data(OB[n]) for n in body_names}
P = {o.name: mesh_data(o, uv=True) for o in proxies}
GEO = {**{k: (v['co'], v['tris']) for k, v in G.items()}, **{k: (v['co'], v['tris']) for k, v in B.items()}}
bbox = {k: (c.min(0), c.max(0)) for k, (c, t) in GEO.items()}
print('geometría', round(time.time() - t0, 1), 's;', {k: int(v['inverted'].sum()) for k, v in G.items() if v['inverted'].any()},
      'partes con las caras hacia dentro')

# distancia de oclusión de cada material (nodo AO); None = el material no tiene oclusión (R no se toca)
def ao_dist(m):
    if m is None or not m.node_tree:
        return None
    ds = [n.inputs['Distance'].default_value for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeAmbientOcclusion']
    return max(ds) if ds else None


# ---------------------------------------------------------------- rasterizado en el atlas
def raster(uv3):
    """Centros de texel dentro del triángulo uv3 (3×2, en [0,1]): índices (y, x) y baricéntricas."""
    p = uv3 * RES - 0.5
    x0, y0 = np.floor(p.min(0)).astype(int)
    x1, y1 = np.ceil(p.max(0)).astype(int)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, RES - 1), min(y1, RES - 1)
    if x1 < x0 or y1 < y0:
        return None
    xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    q = np.stack([xs.ravel(), ys.ravel()], 1).astype(np.float64)
    a, b, c = p
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-14:
        return None
    w0 = ((b[1] - c[1]) * (q[:, 0] - c[0]) + (c[0] - b[0]) * (q[:, 1] - c[1])) / d
    w1 = ((c[1] - a[1]) * (q[:, 0] - c[0]) + (a[0] - c[0]) * (q[:, 1] - c[1])) / d
    w2 = 1 - w0 - w1
    ok = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
    if not ok.any():
        return None
    return q[ok, 1].astype(int), q[ok, 0].astype(int), np.stack([w0[ok], w1[ok], w2[ok]], 1)


covered = np.zeros((RES, RES), bool)          # cualquier cara (equipo o proxy): para no pisar el margen de otro
for d in P.values():
    for k in range(len(d['tris'])):
        r = raster(d['uv'][d['loops'][k]])
        if r is not None:
            covered[r[0], r[1]] = True

# texels de cada pieza: posición, normal, distancia, parte, si la parte está invertida
TX = {}
for o in gear:
    d = G[o.name]
    mats = [ao_dist(s.material) for s in o.material_slots]
    ys, xs, pos, nrm, dist, part = [], [], [], [], [], []
    for k in range(len(d['tris'])):
        r = raster(d['uv'][d['loops'][k]])
        if r is None:
            continue
        yy, xx, w = r
        covered[yy, xx] = True
        mi = d['mat'][k]
        dd = mats[mi] if mi < len(mats) else None
        if dd is None:
            continue
        v = d['co'][d['tris'][k]]
        n = d['nm'][d['loops'][k]]
        ys.append(yy); xs.append(xx); pos.append(w @ v); nrm.append(w @ n)
        dist.append(np.full(len(yy), dd)); part.append(np.full(len(yy), d['part'][k]))
    if not ys:
        continue
    nrm = np.concatenate(nrm)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    part = np.concatenate(part)
    TX[o.name] = dict(y=np.concatenate(ys), x=np.concatenate(xs), p=np.concatenate(pos), n=nrm,
                      d=np.concatenate(dist), part=part, inv=d['inverted'][part])
print('texels', {k: len(v['y']) for k, v in TX.items()}, round(time.time() - t0, 1), 's')

# ---------------------------------------------------------------- rayos
# direcciones con peso coseno, estratificadas (espiral de Fibonacci en el disco), giradas al azar en cada texel
gold = math.pi * (3 - math.sqrt(5))
ii = np.arange(NR) + 0.5
rr = np.sqrt(ii / NR)
ph = ii * gold
LOC = np.stack([rr * np.cos(ph), rr * np.sin(ph), np.sqrt(np.maximum(0.0, 1 - rr * rr))], 1)
rng = np.random.default_rng(7)

_bvh = {}


def bvh_for(names):
    """BVH de las piezas `names`, sin ninguna parte con las caras hacia dentro (ver la cabecera)."""
    key = tuple(sorted(names))
    if key in _bvh:
        return _bvh[key]
    vs, ts, off = [], [], 0
    for nme in sorted(names):
        c, t = GEO[nme]
        if nme in G and G[nme]['inverted'].any():
            t = t[~G[nme]['inverted'][G[nme]['part']]]
        vs.append(c); ts.append(t + off); off += len(c)
    tree = BVHTree.FromPolygons(np.concatenate(vs).tolist(), np.concatenate(ts).tolist(), epsilon=0.0)
    if len(_bvh) > 64:
        _bvh.clear()
    _bvh[key] = tree
    return tree


def trace(tree, p, n, dist, inv):
    """Fracción de rayos libres (oclusión ambiental con peso coseno) en cada texel."""
    m = len(p)
    a = np.where(np.abs(n[:, 0:1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]])
    t1 = np.cross(n, a); t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
    t2 = np.cross(n, t1)
    th = rng.uniform(0, 2 * math.pi, m)
    c, s = np.cos(th)[:, None], np.sin(th)[:, None]
    r1, r2 = c * t1 + s * t2, -s * t1 + c * t2
    dirs = (LOC[None, :, 0:1] * r1[:, None] + LOC[None, :, 1:2] * r2[:, None] + LOC[None, :, 2:3] * n[:, None])
    org = p + n * np.where(inv, 0.0, 2e-4)[:, None]
    org_l, dir_l, dist_l = org.tolist(), dirs.tolist(), dist.tolist()
    rc = tree.ray_cast
    free = np.empty(m)
    for i in range(m):
        o_, dd, D = org_l[i], dir_l[i], dist_l[i]
        f = 0
        for v in dd:
            if rc(o_, v, D)[0] is None:
                f += 1
        free[i] = f
    return free / NR


def near(piece, names):
    lo, hi = bbox[piece]
    dm = float(TX[piece]['d'].max()) + 0.01
    out = []
    for nme in names:
        a, b = bbox[nme]
        if np.all(a <= hi + dm) and np.all(b >= lo - dm):
            out.append(nme)
    return out


AO = np.full((RES, RES), np.nan)
for piece in sorted(TX):
    if ONLY and piece not in ONLY.split(','):
        continue
    T = TX[piece]
    sets = []
    for var, (face, pieces) in VARIANTS.items():
        if piece not in pieces:
            continue
        s = tuple(sorted(near(piece, [x for x in pieces if x in GEO] + ['Outfit', 'Boots', f'Head_{face}'])))
        if s not in sets:
            sets.append(s)
    best = np.zeros(len(T['y']))
    for s in sets:
        val = trace(bvh_for(s), T['p'], T['n'], T['d'], T['inv'])
        best = np.maximum(best, val)
    # filtro bilateral 5×5 dentro de la misma parte y con normales parecidas (quita el ruido de NR rayos, que además
    # la compresión WebP del ORM llevaría a los canales de rugosidad y metal)
    img = np.full((RES, RES), np.nan); pid = np.full((RES, RES), -1); nn = np.zeros((RES, RES, 3))
    img[T['y'], T['x']] = best; pid[T['y'], T['x']] = T['part']; nn[T['y'], T['x']] = T['n']
    acc = np.zeros(len(T['y'])); wsum = np.zeros(len(T['y']))
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            yy = np.clip(T['y'] + dy, 0, RES - 1); xx = np.clip(T['x'] + dx, 0, RES - 1)
            v = img[yy, xx]
            ok = (pid[yy, xx] == T['part']) & ~np.isnan(v) & (np.einsum('ij,ij->i', nn[yy, xx], T['n']) > 0.85)
            w = np.where(ok, math.exp(-(dx * dx + dy * dy) / 4.5), 0.0)
            acc += w * np.nan_to_num(v); wsum += w
    AO[T['y'], T['x']] = acc / np.maximum(wsum, 1e-9)
    print(f'{piece:14s} variantes-conjuntos {len(sets)}  texels {len(best):6d}  media {best.mean():.2f}  '
          f'<0.2 {np.mean(best < 0.2) * 100:4.1f} %  partes invertidas {len(np.unique(T["part"][T["inv"]]))}  '
          f'{round(time.time() - t0, 1)} s', flush=True)

# informe opcional (--old <gear_orm.png>): media antigua y nueva de cada parte invertida y de las caras que miran al frente
if opt.get('old'):
    oi = bpy.data.images.load(opt['old'])
    ow, oh = oi.size
    OP = np.array(oi.pixels[:], dtype=np.float32).reshape(oh, ow, 4)[..., 0]
    for piece in sorted(TX):
        if ONLY and piece not in ONLY.split(','):
            continue
        T = TX[piece]
        ov = OP[(T['y'] * oh) // RES, (T['x'] * ow) // RES]
        nv = AO[T['y'], T['x']]
        fr = T['n'][:, 1] < -0.5                  # normal hacia el frente (-Y)
        print(f'  {piece:14s} todo: antes {ov.mean():.2f} ahora {nv.mean():.2f} | normal al frente: antes {ov[fr].mean() if fr.any() else 0:.2f} '
              f'ahora {nv[fr].mean() if fr.any() else 0:.2f}')
        for pid in np.unique(T['part'][T['inv']]):
            sel = T['inv'] & (T['part'] == pid)
            print(f'      parte invertida {pid:2d}: texels {sel.sum():5d} antes {ov[sel].mean():.2f} ahora {nv[sel].mean():.2f}  '
                  f'(normal al frente: antes {ov[sel & fr].mean() if (sel & fr).any() else 0:.2f} ahora {nv[sel & fr].mean() if (sel & fr).any() else 0:.2f})')

# margen: extiende la oclusión nueva 4 texels a los huecos que no cubre ninguna cara
mask = ~np.isnan(AO)
val = np.nan_to_num(AO)
for _ in range(4):
    grow = np.zeros_like(val); cnt = np.zeros_like(val)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
        m = np.roll(np.roll(mask, dy, 0), dx, 1)
        grow += np.roll(np.roll(val, dy, 0), dx, 1) * m; cnt += m
    new = (~mask) & (~covered) & (cnt > 0)
    val[new] = grow[new] / cnt[new]
    mask = mask | new
L = (np.clip(val, 0, 1) * 255 + 0.5).astype(np.uint8)
A = (mask * 255).astype(np.uint8)
out = os.path.join(work, 'tex', 'gear_orm_r.png')
im = bpy.data.images.new('gear_orm_r', RES, RES, alpha=True)
im.colorspace_settings.name = 'Non-Color'
px = np.zeros((RES, RES, 4), np.float32)
px[..., 0] = px[..., 1] = px[..., 2] = L / 255.0
px[..., 3] = A / 255.0
im.pixels.foreach_set(px.ravel())
im.filepath_raw = out
im.file_format = 'PNG'
im.save()
print('GEAR AO OK', out, round(time.time() - t0, 1), 's')
