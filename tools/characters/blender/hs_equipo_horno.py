# Battle de Barrio - equipo táctico: horneado de la malla alta al atlas. Los componentes se separan en el espacio (horneado
# «desmontado»: nadie proyecta sobre su vecino) y salen mapas en bruto (.npy); el color lo compone hs_equipo_texturas.py.
#   normal.npy   uint8  (H, W, 3)  normal tangente (+Y = +v de Blender)
#   datos.npy    float32 (H, W, 4) u, v de tejido (m), material (índice; −1 = vacío)
#   pos.npy      float16 (H, W, 3) posición local (m)
#   ao.npy, canto.npy  uint8 (H, W)  oclusión cercana (6 cm) y canto vivo (convexidad a 1,6 mm)
#   comp.npy     int16  (H, W)     componente
#   aogrande.npy uint8  (h, w)     oclusión del conjunto montado (media de las variantes)
import bpy, os, sys, time, json, pickle, math
import numpy as np
from hs_equipo_lib import *


def _malla_alta(npz, noms, offs):
    """Toda la malla alta en UN objeto: el horno de Blender prueba cada téxel contra cada objeto alto, uno por uno."""
    A = Alta()
    for nom in noms:
        q, t = npz[nom + '|Q'], npz[nom + '|T']
        if len(q):
            A.Q.append(q + A.n)
            A.QM.append(npz[nom + '|QM'])
            A.QU.append(npz[nom + '|QU'])
        if len(t):
            A.T.append(t + A.n)
            A.TM.append(npz[nom + '|TM'])
            A.TU.append(npz[nom + '|TU'])
        A.V.append(npz[nom + '|V'].astype(np.float64) + offs[nom])
        A.n += len(A.V[-1])
    ob = A.objeto('alta')
    # material como atributo de cara (antes de vaciar las ranuras, que pone los índices a cero)
    mi = np.zeros(len(ob.data.polygons), dtype=np.int32)
    ob.data.polygons.foreach_get('material_index', mi)
    ob.data.materials.clear()
    ob.data.materials.append(bpy.data.materials['HORNO'])
    at = ob.data.attributes.new('matid', 'FLOAT', 'FACE')
    at.data.foreach_set('value', mi.astype(np.float32))
    ob.data.polygons.foreach_set('material_index', np.zeros(len(mi), dtype=np.int32))
    return ob


def _emite(que):
    """Material de la malla alta para cada pasada."""
    m = bpy.data.materials['HORNO']
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    N = lambda t, **k: _nodo(nt, t, **k)
    sal = N('ShaderNodeOutputMaterial')
    if que in ('normal', 'ao'):
        d = N('ShaderNodeBsdfDiffuse')
        nt.links.new(d.outputs[0], sal.inputs[0])
        return
    em = N('ShaderNodeEmission')
    nt.links.new(em.outputs[0], sal.inputs[0])
    if que == 'datos':
        uv = N('ShaderNodeUVMap', uv_map='tela')
        sep = N('ShaderNodeSeparateXYZ')
        nt.links.new(uv.outputs[0], sep.inputs[0])
        at = N('ShaderNodeAttribute', attribute_name='matid')
        com = N('ShaderNodeCombineXYZ')
        for i in (0, 1):
            s = N('ShaderNodeMath', operation='ADD')
            s.inputs[1].default_value = 16.0
            nt.links.new(sep.outputs[i], s.inputs[0])
            nt.links.new(s.outputs[0], com.inputs[i])
        s = N('ShaderNodeMath', operation='ADD')
        s.inputs[1].default_value = 1.0
        nt.links.new(at.outputs['Fac'], s.inputs[0])
        nt.links.new(s.outputs[0], com.inputs[2])
        nt.links.new(com.outputs[0], em.inputs[0])
    elif que == 'pos':
        g = N('ShaderNodeNewGeometry')
        s = N('ShaderNodeVectorMath', operation='ADD')
        s.inputs[1].default_value = (64, 64, 64)
        nt.links.new(g.outputs['Position'], s.inputs[0])
        nt.links.new(s.outputs[0], em.inputs[0])
    elif que == 'canto':
        a = N('ShaderNodeAmbientOcclusion', samples=8, inside=True, only_local=True)
        a.inputs['Distance'].default_value = .0016
        nt.links.new(a.outputs['AO'], em.inputs[0])


def _nodo(nt, t, **k):
    n = nt.nodes.new(t)
    for a, v in k.items():
        setattr(n, a, v)
    return n


def _imagen(nom, res, flotante):
    im = bpy.data.images.new(nom, res, res, alpha=True, float_buffer=flotante)
    im.colorspace_settings.name = 'Non-Color'
    return im


def _pixeles(im, res, c=4):
    a = np.empty(res * res * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(res, res, 4)[..., :c]


def _objeto_baja(nom, V, F, UV, N=None):
    from hs_equipo import objeto
    return objeto(nom, V, F, UV, N)


def _jaula(npz, nom, V, F, N, base, tope=.0075):
    """Distancia de jaula por vértice soldado: donde la jaula queda metida en un bulto de la alta (un parche, una hebilla), sale fuera."""
    from mathutils.bvhtree import BVHTree
    from hs_equipo import suelda
    Vh = npz[nom + '|V'].astype(np.float64)
    caras = npz[nom + '|Q'].tolist() + npz[nom + '|T'].tolist()
    t = BVHTree.FromPolygons(Vh.tolist(), caras)
    w = suelda(V)
    d = np.full(w.max() + 1, base)
    malos = tot = 0
    for f, r in zip(F, N):
        P, R = V[f], np.asarray(r, float)
        n = len(f)
        ms = [np.eye(n)[i] * .9 + .1 / n for i in range(n)] + [np.full(n, 1 / n)] + [(np.eye(n)[i] + np.eye(n)[(i + 1) % n]) * .5 for i in range(n)]
        L = P.max(0) - P.min(0)
        if L.max() > .012:
            rn = np.random.default_rng(len(f) + int(1e5 * abs(P.sum())) % 9999)
            ms += list(rn.dirichlet(np.ones(n), min(40, int(L.max() / .004) ** 2)))
        h = base
        for m in ms:
            p, q = m @ P, m @ R
            q = q / max(np.linalg.norm(q), 1e-9)
            g = base
            while g < tope:                                   # ¿la jaula está dentro? el primer choque hacia fuera es una cara vista por detrás
                k = t.ray_cast(Vector(p + q * g), Vector(q), tope + .002 - g)
                if k[0] is None or np.dot(k[1], q) <= .05:
                    break
                g = g + k[3] + .0006
            tot += 1
            malos += g > base
            h = max(h, min(g, tope))
        for i in f:
            d[w[i]] = max(d[w[i]], h)
    return d[w][:, None], malos / max(tot, 1)


def hornea(trabajo, res=4096):
    t0 = time.time()
    dst = os.path.join(trabajo, 'horno')
    os.makedirs(dst, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import char_lib as CL
    pk = pickle.load(open(os.path.join(trabajo, 'baja.pkl'), 'rb'))
    npz = np.load(os.path.join(trabajo, 'alta.npz'))
    noms = list(pk['datos'])
    m = bpy.data.materials.new('HORNO')
    m.use_nodes = True
    n = len(noms)
    offs = {nom: np.array([(k % 4) * 1.6 - 2.4, ((k // 4) % 4) * 1.6 - 2.4, (k // 16) * 2.6 - 3.0]) for k, nom in enumerate(noms)}
    altas = [_malla_alta(npz, noms, offs)]
    V, F, U, N, Vc, comp, off = [], [], [], [], [], [], 0
    from hs_equipo import suelda
    for k, nom in enumerate(noms):
        d = pk['datos'][nom]
        v = np.asarray(d['V'])
        w = suelda(v)
        # jaula: cada vértice sale por la normal media de su punto soldado
        nm = np.zeros((w.max() + 1, 3))
        for f, r in zip(d['F'], d['N']):
            for i, q in zip(f, r):
                nm[w[i]] += q
        nm = unit(nm)[w]
        V.append(v + offs[nom])
        dj, mal = _jaula(npz, nom, v, d['F'], d['N'], pk['jaula'][nom])
        print('   jaula', nom, 'corregida en', round(mal * 100, 1), '% de las muestras, máx', round(float(dj.max()) * 1000, 1), 'mm', flush=True)
        Vc.append(v + offs[nom] + nm * dj)
        F += [[i + off for i in f] for f in d['F']]
        U += d['UV']
        N += d['N']
        comp += [k] * len(d['F'])
        off += len(v)
    V, Vc = np.concatenate(V), np.concatenate(Vc)
    baja = _objeto_baja('baja', V, F, U, N)
    jaula = _objeto_baja('jaula', Vc, F, U)
    jaula.hide_render = True
    print('escena', sum(len(o.data.polygons) for o in altas), 'caras altas', len(F), 'bajas', round(time.time() - t0, 1), flush=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    if os.environ.get('BDB_CPU'):
        sc.cycles.device = 'CPU'
    else:
        CL.use_device(sc)
    sc.render.threads_mode, sc.render.threads = 'FIXED', 4
    sc.cycles.use_denoising = False
    sc.render.use_persistent_data = True
    sc.world = bpy.data.worlds.new('W')
    mb = bpy.data.materials.new('DESTINO')
    mb.use_nodes = True
    nd = mb.node_tree.nodes.new('ShaderNodeTexImage')
    mb.node_tree.nodes.active = nd
    baja.data.materials.append(mb)
    bk = sc.render.bake
    bk.use_selected_to_active, bk.use_cage, bk.cage_object = True, True, jaula
    bk.margin, bk.use_clear, bk.target = 0, True, 'IMAGE_TEXTURES'
    bk.max_ray_distance = .030
    bk.normal_space = 'TANGENT'
    CL.deselect_all()
    for o in altas:
        o.select_set(True)
    baja.select_set(True)
    bpy.context.view_layer.objects.active = baja

    def pasa(que, tipo, spp, flot, d_ao=None):
        _emite(que)
        im = _imagen(que, res, flot)
        nd.image = im
        sc.cycles.samples = spp
        sc.cycles.use_adaptive_sampling = False
        if d_ao:
            sc.world.light_settings.distance = d_ao
        bpy.ops.object.bake(type=tipo)
        a = _pixeles(im, res)
        bpy.data.images.remove(im)
        print('  pasada', que, round(time.time() - t0, 1), flush=True)
        return a
    a = pasa('normal', 'NORMAL', 6, False)
    np.save(os.path.join(dst, 'normal.npy'), (a[..., :3] * 255 + .5).astype(np.uint8))
    a = pasa('datos', 'EMIT', 1, True)
    vac = a[..., 2] < .5
    d = np.stack([a[..., 0] - 16, a[..., 1] - 16, np.where(vac, -1, np.round(a[..., 2] - 1))], -1).astype(np.float32)
    np.save(os.path.join(dst, 'datos.npy'), d)
    # componente y cobertura salen de la malla baja (rasterizada por el propio horno: alfa); el índice, por carta
    a = pasa('pos', 'EMIT', 1, True)
    pos = a[..., :3] - 64
    cel = np.full((res, res), -1, np.int16)
    ok = ~vac
    P = pos[ok]
    O = np.stack([offs[x] for x in noms])
    best = np.full(len(P), 9e9, np.float32)
    idx = np.zeros(len(P), np.int16)
    centro = np.stack([np.asarray(pk['datos'][x]['V']).mean(0) + offs[x] for x in noms])
    for k in range(n):
        q = ((P - centro[k]) ** 2).sum(1)
        s = q < best
        best[s] = q[s]
        idx[s] = k
    cel[ok] = idx
    np.save(os.path.join(dst, 'comp.npy'), cel)
    loc = np.zeros_like(pos)
    loc[ok] = P - O[idx]
    np.save(os.path.join(dst, 'pos.npy'), loc.astype(np.float16))
    a = pasa('ao', 'AO', 32, False, .06)
    np.save(os.path.join(dst, 'ao.npy'), (a[..., 0] * 255 + .5).astype(np.uint8))
    a = pasa('canto', 'EMIT', 6, False)
    np.save(os.path.join(dst, 'canto.npy'), (np.clip(a[..., 0], 0, 1) * 255 + .5).astype(np.uint8))
    json.dump(dict(res=res, dens=pk['dens'], comps=noms), open(os.path.join(dst, 'horno.json'), 'w'))
    print('HORNO OK', round(time.time() - t0, 1), flush=True)
    ao_conjunto(trabajo, dst)
    print('AO CONJUNTO OK', round(time.time() - t0, 1), flush=True)


def ao_conjunto(trabajo, dst, res=1024):
    """Oclusión del equipo montado, por variante, sobre la primera colocación de cada componente; se promedia."""
    import char_lib as CL
    bpy.ops.wm.open_mainfile(filepath=os.path.join(trabajo, 'equipo.blend'))
    man = json.load(open(os.path.join(trabajo, 'equipo.json')))
    ob = bpy.data.objects
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    if os.environ.get('BDB_CPU'):
        sc.cycles.device = 'CPU'
    else:
        CL.use_device(sc)
    sc.render.threads_mode, sc.render.threads = 'FIXED', 4
    sc.cycles.samples = 48
    sc.cycles.use_denoising = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new('W')
    sc.world.light_settings.distance = .22
    m = bpy.data.materials.new('AOC')
    m.use_nodes = True
    nd = m.node_tree.nodes.new('ShaderNodeTexImage')
    m.node_tree.nodes.active = nd
    bk = sc.render.bake
    bk.use_selected_to_active, bk.margin, bk.use_clear = False, 6, True
    suma, peso = np.zeros((res, res), np.float32), np.zeros((res, res), np.float32)
    caras = sorted(o.name for o in ob if o.name.startswith('Head_f'))
    for k, (v, ps) in enumerate(man['variantes'].items()):
        # destino: copia con solo la primera colocación de cada componente (las demás comparten téxeles)
        dst_, tapa = [], []
        for p in ps:
            if p not in ob:
                continue
            o = ob[p]
            c = np.zeros(len(o.data.polygons), np.int32)
            o.data.attributes['comp'].data.foreach_get('value', c)
            import bmesh
            c0 = o.copy()
            c0.data = o.data.copy()
            sc.collection.objects.link(c0)
            for md in list(c0.modifiers):
                c0.modifiers.remove(md)
            c0.parent = None
            if (c % 100 > 0).any():
                bm = bmesh.new()
                bm.from_mesh(c0.data)
                bm.faces.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(c % 100 > 0)[0]], context='FACES')
                bm.to_mesh(c0.data)
                bm.free()
                r0 = o
                r1 = o.copy()
                r1.data = o.data.copy()
                sc.collection.objects.link(r1)
                bm = bmesh.new()
                bm.from_mesh(r1.data)
                bm.faces.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(c % 100 == 0)[0]], context='FACES')
                bm.to_mesh(r1.data)
                bm.free()
                tapa.append(r1)
            c0.data.materials.clear()
            c0.data.materials.append(m)
            dst_.append(c0)
        cuerpo = [ob[x] for x in ('Outfit', 'Boots', caras[k % len(caras)]) if x in ob]
        ver = set(dst_) | set(tapa) | set(cuerpo)
        for o in ob:
            if o.type == 'MESH':
                o.hide_render = o not in ver
        CL.deselect_all()
        for o in dst_:
            o.select_set(True)
        bpy.context.view_layer.objects.active = dst_[0]
        im = _imagen('aoc', res, False)
        im.pixels.foreach_set(np.zeros(res * res * 4, np.float32))
        nd.image = im
        bpy.ops.object.bake(type='AO')
        a = _pixeles(im, res)
        w = (a[..., 3] > .5) & (a[..., 0] + 0 > .002)
        suma += np.where(w, a[..., 0], 0)
        peso += w
        bpy.data.images.remove(im)
        for o in dst_ + tapa:
            bpy.data.objects.remove(o)
    r = np.where(peso > 0, suma / np.maximum(peso, 1), 1.0)
    np.save(os.path.join(dst, 'aogrande.npy'), (r * 255 + .5).astype(np.uint8))
