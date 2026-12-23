# Battle de Barrio - cabezas (y manos) de la ronda 3: de los datos CC0 a objetos de Blender y datos para las texturas.
#
#   blender -b --factory-startup -P tools/characters/blender/build_cabezas.py -- --work DIR [--caras f1,f4]
#       → DIR/cabezas.blend  (Head_fN, Hair_fN, Hands_fN con _LOD1/_LOD2, grupos de vértices y UV «atlas» ya en el atlas de cabezas)
#         DIR/cab_fN.npz     (malla baja, malla fina, zonas y oclusión: entrada de tools/characters/tex_caras.py)
# Quien monta el soldado llama a anade(D, arm, colección…) desde su escena, o abre DIR/cabezas.blend y copia los objetos.
import bpy, sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, kdtree, bvhtree
import char_lib as CL
import hs_body as HB
import hs_cabeza as HC
import hs_malla as HM
import hs_manos as MA

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sst = HC.sst
TRIS = (10600, 2300, 640)                               # piel + boca por LOD


def arg(n, d=None):
    return ARGS[ARGS.index(n) + 1] if n in ARGS else d


def datos(caras=None):
    F = {k: dict(HB.FACES[k], race=v['race'], mods=v['mods']) for k, v in HC.CARAS.items() if not caras or k in caras}
    D = HB.Data(faces=F)
    HC.anade_huesos(D)
    return D


def objeto(nombre, P, F, uv_esq, N=None):
    """Malla de triángulos con UV por esquina en la capa «atlas»."""
    me = bpy.data.meshes.new(nombre)
    n = len(F)
    me.vertices.add(len(P))
    me.vertices.foreach_set('co', np.asarray(P, dtype=np.float32).ravel())
    me.loops.add(n * 3)
    me.loops.foreach_set('vertex_index', np.asarray(F, dtype=np.int32).ravel())
    me.polygons.add(n)
    me.polygons.foreach_set('loop_start', np.arange(n, dtype=np.int32) * 3)
    me.polygons.foreach_set('loop_total', np.full(n, 3, dtype=np.int32))
    uvl = me.uv_layers.new(name='atlas')
    uvl.data.foreach_set('uv', np.asarray(uv_esq, dtype=np.float32).ravel())
    me.update()
    me.shade_smooth()
    if N is not None:
        me.normals_split_custom_set_from_vertices(np.asarray(N, dtype=np.float32).tolist())
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def leer(ob):
    me = ob.data
    me.calc_loop_triangles()
    F = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', F)
    lp = np.empty(len(F), dtype=np.int64)
    me.loop_triangles.foreach_get('loops', lp)
    u = np.empty(len(me.loops) * 2, dtype=np.float64)
    me.uv_layers['atlas'].data.foreach_get('uv', u)
    P = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', P)
    return P.reshape(-1, 3), F.reshape(-1, 3), u.reshape(-1, 2)[lp].reshape(-1, 3, 2)


class Fina:
    """Consulta de la malla fina de una cara: normal y pesos del vértice compatible más cercano."""

    def __init__(self, C, cara, W3):
        self.c, self.W, self.N = cara, W3, cara['N']          # la normal de verdad, para buscar
        kd = kdtree.KDTree(len(cara['P']))
        for i, p in enumerate(cara['P']):
            kd.insert(p, i)
        kd.balance()
        self.kd = kd

    def busca(self, P, N):
        out = np.empty(len(P), dtype=np.int64)
        for i in range(len(P)):
            best = None
            for co, j, d in self.kd.find_n(P[i], 10):
                pen = d + (0.02 if (self.N[j] @ N[i]) < 0.2 else 0.0)
                if best is None or pen < best[0]:
                    best = (pen, j)
            out[i] = best[1]
        return out


def baja(C, fid, px, tris, L1):
    """Malla del juego: nivel 1 de la subdivisión con las posiciones de la fina, diezmada con más densidad en la cara."""
    cara = C.caras[fid]
    T1, uv1 = L1
    P = cara['P'][:T1.nv]                               # los vértices del nivel 1 son los primeros de la malla fina
    t, f = T1.tris()
    # esquinas de cada triángulo dentro del cuadrilátero
    m = len(T1.f)
    k = np.concatenate([np.tile([0, 1, 2], (m, 1)), np.tile([0, 2, 3], (m, 1))])
    q = np.concatenate([T1.f[:, [0, 1, 2]], T1.f[:, [0, 2, 3]]])
    ok = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])
    uv = uv1[np.concatenate([np.arange(m)] * 2)[:, None], k][ok]
    ob = objeto('tmp_' + fid, P, q[ok], uv)
    x, y, z = np.abs(C.P0[:T1.nv, 0]), C.P0[:T1.nv, 1], C.P0[:T1.nv, 2]
    fr = (y < -0.09)
    g = lambda cx, cz, sx, sz: np.exp(-((x - cx) / sx) ** 2 - ((z - cz) / sz) ** 2) * fr
    imp = 0.35 * sst(-0.06, -0.11, y) * sst(1.74, 1.71, z)
    imp = np.maximum(imp, g(0.032, 1.6765, 0.021, 0.0125))
    imp = np.maximum(imp, 0.95 * g(0.0, 1.605, 0.029, 0.016))
    imp = np.maximum(imp, 0.75 * g(0.0, 1.638, 0.021, 0.016))
    oreja = np.exp(-((x - 0.088) / 0.018) ** 2 - ((y + 0.045) / 0.026) ** 2 - ((z - 1.66) / 0.034) ** 2)
    imp = np.clip(np.maximum(imp, 0.6 * oreja), 0, 1)
    vg = ob.vertex_groups.new(name='diezma')
    for i, w in enumerate(1 - 0.92 * imp):
        vg.add([i], float(w), 'REPLACE')
    md = ob.modifiers.new('d', 'DECIMATE')
    md.ratio = tris / len(ob.data.polygons)
    md.vertex_group = 'diezma'
    md.vertex_group_factor = 1.0
    md.use_collapse_triangulate = True
    CL.activate(ob)
    bpy.ops.object.modifier_apply(modifier='d')
    out = leer(ob)
    bpy.data.objects.remove(ob)
    return out


def quita_sueltos(P, F, extra=()):
    u, inv = np.unique(F, return_inverse=True)
    return P[u], inv.reshape(F.shape), [e[u] for e in extra]


def rayos_ao(P, N, tr, n=48, dist=0.09, seed=1, otros=None):
    """Oclusión por rayos (mathutils) en cada vértice; otros: lista de (P, F) que también tapan (globos oculares)."""
    V, T = [tuple(p) for p in P], [tuple(int(i) for i in t) for t in tr]
    for Q, F in otros or []:
        b = len(V)
        V += [tuple(p) for p in Q]
        T += [tuple(int(i) + b for i in t) for t in F]
    bvh = bvhtree.BVHTree.FromPolygons(V, T)
    rg = np.random.default_rng(seed)
    u = rg.random((n, 2))
    u[:, 0] = (np.arange(n) + u[:, 0]) / n
    r, ph = np.sqrt(u[:, 0]), 2 * np.pi * ((np.arange(n) * 0.61803399) % 1.0)
    loc = np.stack([r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - u[:, 0])], 1)
    ao, gro = np.ones(len(P)), np.zeros(len(P))
    for i in range(len(P)):
        nn = N[i]
        a = np.array([1.0, 0, 0]) if abs(nn[0]) < 0.8 else np.array([0, 1.0, 0])
        t = np.cross(a, nn)
        t /= np.linalg.norm(t)
        b = np.cross(nn, t)
        D = loc[:, :1] * t + loc[:, 1:2] * b + loc[:, 2:] * nn
        o = Vector(P[i] + nn * 0.0004)
        s = 0.0
        for d in D:
            h = bvh.ray_cast(o, Vector(d), dist)
            if h[0] is not None:
                s += 1 - 0.55 * (h[3] / dist)
        ao[i] = 1 - s / n
        # grosor hacia dentro (transluminiscencia de orejas y nariz)
        o = Vector(P[i] - nn * 0.0004)
        g = 0.0
        for d in D[::6]:
            h = bvh.ray_cast(o, Vector(-d), 0.03)
            g += h[3] if h[0] is not None else 0.03
        gro[i] = g / len(D[::6])
    return ao, gro


def sanea(W, F):
    """Quita vértices con pesos de «la otra orilla» (labio de arriba pegado al de abajo): si no se parecen a sus vecinos, los de sus vecinos."""
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    W = W.copy()
    tot = 0
    for _ in range(3):
        S, n = np.zeros_like(W), np.zeros(len(W))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(S, E[:, a], W[E[:, b]])
            np.add.at(n, E[:, a], 1)
        S /= np.maximum(n, 1)[:, None]
        malo = (np.abs(W - S).sum(1) > 0.95) & (n > 0)
        if not malo.any():
            break
        W[malo] = S[malo]
        tot += int(malo.sum())
    return W, tot


def pesos_objeto(ob, W, bones):
    CL.set_weights(ob, bones, W)


def monta(C, D, fid, work, W3, L1, px, solo_datos=False):
    t0 = time.time()
    cara = C.caras[fid]
    ojos = [HC.esfera_ojo(D, fid, s) for s in (1.0, -1.0)]
    fina = Fina(C, cara, W3)
    # el párpado de arriba enrollado bajo su pliegue mira al suelo; al cerrarse quedaría negro. Se le da la normal del globo, que es la que tendrá cerrado
    for (c, _), lado in zip(ojos, ('l', 'r')):
        w = 0.85 * W3[:, D.bones.index('eyelid_up_' + lado)][:, None]
        rad = cara['P'] - c
        rad /= np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-9)
        cara['N'] = cara['N'] * (1 - w) + rad * w
        cara['N'] /= np.maximum(np.linalg.norm(cara['N'], axis=1, keepdims=True), 1e-9)
    # normales de la malla del juego: las de la superficie alisada unos 2 mm, para que un surco fino no tuerza un vértice (el surco va en el mapa)
    aristas = np.unique(np.sort(np.concatenate([C.tr[:, [0, 1]], C.tr[:, [1, 2]], C.tr[:, [2, 0]]]), axis=1), axis=0)
    Ns = HM.smooth_attr(cara['N'], aristas, 10, 0.6)
    Ns /= np.maximum(np.linalg.norm(Ns, axis=1, keepdims=True), 1e-9)
    pelo = HC.pelo_de(C, fid, ojos)
    glo = [HC.globo(*o) for o in ojos]
    men = [HC.menisco(cara, *o) for o in ojos]
    die = HC.dientes(D, fid)
    iH = {b: i for i, b in enumerate(D.bones)}
    nb = len(D.bones)
    objs = {}
    sal = {}
    lod_glo = [None, dict(seg=10, anillos=(0.0, 0.5, 1.0, 1.1, 2.2, 3.7)), dict(seg=6, anillos=(0.0, 1.0, 3.7))]
    for lod, nt in enumerate(TRIS):
        P, F, uv = baja(C, fid, px, nt, L1)
        n0 = HM.vnormals(P, F)
        v = fina.busca(P, n0)
        N = Ns[v]
        malo = (N * n0).sum(1) < 0.1
        N[malo] = n0[malo]
        for (c, _), lado in zip(ojos, ('l', 'r')):                # también en la malla del juego, donde la enrollada mira hacia abajo o hacia dentro
            w = 0.9 * W3[v][:, D.bones.index('eyelid_up_' + lado)][:, None]
            rad = P - c
            rad /= np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-9)
            N = N * (1 - w) + rad * w
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        if lod == 0:
            sal.update(P=P, F=F, uv=uv, N=N)
        Wv, nm = sanea(W3[v], F)
        if nm:
            print('  pesos saneados', fid, lod, nm)
        PP, NN, FF, UU, WW = [P], [N], [F], [HC.al_atlas(uv, fid, 1)], [Wv]
        base = len(P)
        for k, (c, R) in enumerate(ojos):
            Pg, Ng, Ug, Fg = glo[k] if lod == 0 else HC.globo(c, R, **lod_glo[lod])
            W = np.zeros((len(Pg), nb), dtype=np.float32)
            W[:, iH['eye_l' if c[0] > 0 else 'eye_r']] = 1
            PP.append(Pg); NN.append(Ng); FF.append(Fg + base); UU.append(HC.al_atlas(HC.a_uv(Ug)[Fg], fid, 2)); WW.append(W)
            base += len(Pg)
        if lod == 0:
            for Pm, Nm, Um, Fm, Vm in men:
                PP.append(Pm); NN.append(Nm); FF.append(Fm + base); UU.append(HC.al_atlas(HC.a_uv(Um)[Fm], fid, 2)); WW.append(W3[Vm])
                base += len(Pm)
            Pd, Nd, Ud, Fd, Hd = die
            W = np.zeros((len(Pd), nb), dtype=np.float32)
            for i, h in enumerate(Hd):
                W[i, iH[h]] = 1
            PP.append(Pd); NN.append(Nd); FF.append(Fd + base); UU.append(HC.al_atlas(HC.a_uv(Ud)[Fd], fid, 1)); WW.append(W)
        ob = objeto(f'Head_{fid}' + (f'_LOD{lod}' if lod else ''), np.concatenate(PP), np.concatenate(FF), np.concatenate(UU), np.concatenate(NN))
        pesos_objeto(ob, np.concatenate(WW), D.bones)
        objs[ob.name] = ob
    Ph, Nh, Uh, Fh, Rh = pelo
    ob = objeto(f'Hair_{fid}', Ph, Fh, HC.al_atlas(HC.a_uv(Uh)[Fh], fid, 3), Nh)
    pesos_objeto(ob, W3[Rh], D.bones)
    objs[ob.name] = ob
    # oclusión y grosor en la malla de nivel 2 (los primeros vértices de la fina)
    n2 = C.topo[-2].nv
    tr2, _ = C.topo[-2].tris()
    ao, gro = rayos_ao(cara['P'][:n2], cara['N'][:n2], tr2, n=40, otros=[(g[0], g[3]) for g in glo])
    ao, gro = C.lift[-1](ao, False), C.lift[-1](gro, False)
    np.savez(os.path.join(work, f'cab_{fid}.npz'), P=sal['P'], F=sal['F'], uv=sal['uv'], N=sal['N'], fP=cara['P'].astype(np.float32),
             fN=cara['N'].astype(np.float32), H=cara['H'].astype(np.float32), ao=ao.astype(np.float32), gro=gro.astype(np.float32),
             ojos=np.array([np.r_[c, R] for c, R in ojos]), grupos=json.dumps(cara['grupos_pelo']))
    print(fid, {k: len(o.data.polygons) for k, o in objs.items()}, 'pelo', cara['grupos_pelo'], round(time.time() - t0, 1), 's', flush=True)
    return objs


def monta_manos(D, M, fid, work, cache):
    """Hands_fN (las dos manos en una malla) con sus LOD."""
    tipo = MA.GUANTES[fid]['tipo']
    if tipo not in cache:
        h = M.hechas[tipo]
        n1 = M.topo[-2].nv
        t1, _ = M.topo[-2].tris()
        ao, _ = rayos_ao(h['P'][:n1], h['N'][:n1], t1, n=32, dist=0.03)
        cache[tipo] = M.lift[-1](ao, False)
    MA.guarda(M, D, fid, os.path.join(work, f'guante_{fid}.npz'), cache[tipo])
    m = M.malla(tipo)
    W2 = MA.espejo_pesos(D, m['W'])
    E = np.array([-1.0, 1.0, 1.0])
    objs = {}
    for lod, nt in enumerate((None, 640, 150)):
        P, F, N, uv, cl = m['P'], m['F'], m['N'], m['uv'], m['clase']
        W, Wr = m['W'], W2
        if nt:
            ob = objeto('tmp_m', P, F, uv)
            md = ob.modifiers.new('d', 'DECIMATE')
            md.ratio = nt / len(F)
            md.use_collapse_triangulate = True
            CL.activate(ob)
            bpy.ops.object.modifier_apply(modifier='d')
            P, F, uv = leer(ob)
            bpy.data.objects.remove(ob)
            i = np.array([np.argmin(((m['P'] - p) ** 2).sum(1)) for p in P])
            N, W, Wr = HM.vnormals(P, F), m['W'][i], W2[i]
            fc, f0 = P[F].mean(1), m['P'][m['F']].mean(1)
            cl = m['clase'][[np.argmin(((f0 - c) ** 2).sum(1)) for c in fc]]
        U = np.concatenate([HC.al_atlas(uv[cl == c], fid, c) for c in (1, 4) if (cl == c).any()])
        F = np.concatenate([F[cl == c] for c in (1, 4) if (cl == c).any()])
        n = len(P)
        ob = objeto(f'Hands_{fid}' + (f'_LOD{lod}' if lod else ''), np.concatenate([P, P * E]), np.concatenate([F, F[:, [0, 2, 1]] + n]),
                    np.concatenate([U, U[:, [0, 2, 1]]]), np.concatenate([N, N * E]))
        pesos_objeto(ob, np.concatenate([W, Wr]), D.bones)
        objs[ob.name] = ob
    return objs


def construye(work, caras=None):
    t0 = time.time()
    os.makedirs(work, exist_ok=True)
    D = datos(caras)
    C = HC.Cabezas(D, caras=caras)
    print('malla fina', len(C.P0), round(time.time() - t0, 1), flush=True)
    px, esc = HC.desplegar(C, os.path.join(work, 'uv.npz'))
    print('UV', round(time.time() - t0, 1), 'px por unidad', round(esc), flush=True)
    # UV por esquina en cada nivel (lineal): se sube como atributo de una malla cortada por las costuras
    q, u = C.q, HC.a_uv(px)
    f0, idx = np.unique(np.concatenate([q.reshape(-1, 1), np.round(u.reshape(-1, 2) * 1e7).astype(np.int64)], 1), axis=0, return_inverse=True)
    qv = idx.reshape(-1, 4)
    U0 = np.zeros((len(f0), 2))
    U0[qv.ravel()] = u.reshape(-1, 2)
    M0 = np.zeros((len(f0), 2))
    M0[qv.ravel()] = D.B.vt[C.ft].reshape(-1, 2)        # UV de MakeHuman: para leer sus pieles CC0
    T, lv, U = HM.Topo(qv, len(f0)), [], np.concatenate([U0, M0], 1)
    for i in range(3):
        T, l = T.subdiv()
        U = l(U, False)
        lv.append((T, U[T.f][:, :, :2], U[T.f][:, :, 2:]))
    L1 = (C.topo[1], lv[0][1])
    assert (len(C.topo[1].f) == len(lv[0][0].f))
    np.savez(os.path.join(work, 'cab_comun.npz'), tr=C.tr, quv=lv[2][1].astype(np.float32), qmh=lv[2][2].astype(np.float32), qf=C.topo[3].f, P0=C.P0.astype(np.float32),
             N0=C.N0.astype(np.float32), zona=zona_fina(C), nv2=C.topo[2].nv)
    W3 = C.sube(D.W[C.vi].astype(np.float32), False).astype(np.float32)
    objs = {}
    for fid in C.caras:
        objs.update(monta(C, D, fid, work, W3, L1, px))
    M, ca = MA.Manos(D), {}
    for fid in C.caras:
        objs.update(monta_manos(D, M, fid, work, ca))
    print('manos', {k: len(o.data.polygons) for k, o in objs.items() if k.startswith('Hands')}, round(time.time() - t0, 1), flush=True)
    return D, C, objs


def zona_fina(C):
    """Zona (0 piel, 1 boca) por cuadrilátero de la malla fina."""
    z = C.zona
    for T in C.topo[1:]:
        z = z[T.parent]
    return z.astype(np.int8)


def exporta(objs, arm, ruta):
    """GLB suelto con esqueleto, cabezas, pelo y manos (para el laboratorio y para comprobar la unión)."""
    for o in bpy.data.objects:
        o.select_set(o is arm or o in objs)
    bpy.context.view_layer.objects.active = arm
    tmp = ruta.replace('.glb', '_tmp.glb')
    bpy.ops.export_scene.gltf(filepath=tmp, export_format='GLB', use_selection=True, export_yup=True, export_apply=False, export_normals=True,
                              export_tangents=False, export_materials='NONE', export_skins=True, export_animations=False, export_morph=False,
                              export_texcoords=True, export_def_bones=False, export_rest_position_armature=True)
    os.replace(tmp, ruta)
    print('GLB', ruta, round(os.path.getsize(ruta) / 1e6, 2), 'MB')


if __name__ == '__main__':
    work = arg('--work', '/tmp/bdb_cabezas')
    caras = arg('--caras')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    D, C, objs = construye(work, caras.split(',') if caras else None)
    arm = HB.make_rig(D)
    for o in objs.values():
        CL.bind(o, arm)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, 'cabezas.blend'))
    exporta(list(objs.values()), arm, os.path.join(work, 'cabezas.glb'))
    print('CABEZAS OK')
