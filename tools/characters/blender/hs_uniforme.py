# Battle de Barrio - del patrón simulado a las mallas del juego (sin Blender).
#
#   python3 -I tools/characters/blender/hs_uniforme.py --dir DIR_TELA --base public/assets/characters/soldier_hr.glb --out uniforme.glb
#
# Escribe un GLB con el mismo esqueleto que `--base` (mismos nombres y mismo reposo) más los 16 huesos auxiliares, y las mallas
# Outfit, Boots, Outfit_LOD1/2, Boots_LOD1/2 con normales propias y los atributos _DELTA y _FLEX (ver src/ai/character/telaMaterial.js).
#
# Para quien monte el soldado entero:
#   mallas(dst)          -> {nombre: dict(P, N, uv, J, W, delta, flex, F, huesos)} en ejes de Blender (Z arriba), uv con v hacia arriba
#   objetos_blender(dst) -> los mismos como objetos de bpy (con normales a medida y atributos), listos para CL.bind() y exportar
#   arma_aux(arm, D.J)   -> añade los 16 huesos auxiliares al armazón de Blender
import json, os, struct, sys
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

TEJIDO = {'camisa_del': 3, 'camisa_tra': 3, 'cuello': 3, 'trabilla': 2, 'bota_pala': 4, 'bota_cana': 4, 'bota_talon': 4, 'bota_canto': 5, 'bota_planta': 5, 'bota_cordon': 2}


def _parte(g, pre, nombres, dens):
    """Separa los vértices por UV y normal, y empaqueta los atributos."""
    F, uv, pz = g[pre + 'F'], g[pre + 'uv'], g[pre + 'pz']
    P, N, W, D, X = (g[pre + k] for k in ('P', 'N', 'W', 'D', 'flex'))
    q = np.round(uv.reshape(-1, 2) * (4096 * 8, 3072 * 8)).astype(np.int64)
    k = np.c_[F.reshape(-1), q, np.repeat(pz, 3)]
    u, ini, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    v = u[:, 0]
    w = W[v].astype(np.float64)
    J = np.argsort(-w, axis=1)[:, :4]
    w4 = np.take_along_axis(w, J, 1)
    w4 /= w4.sum(1, keepdims=True)
    J[w4 <= 1e-6] = 0
    tej = np.array([TEJIDO.get(n, 1) for n in nombres])[u[:, 3]]
    f = np.clip(X[v], -1, 1)
    n = N[v] / np.linalg.norm(N[v], axis=1, keepdims=True)
    T = inv.reshape(-1, 3)
    T = T[orden_cache(T, len(v))]
    # los vértices, en el orden en que se usan
    usados, prim = np.unique(T.reshape(-1), return_index=True)
    nuevo = np.empty(len(v), np.int64)
    ordv = usados[np.argsort(prim)]
    nuevo[ordv] = np.arange(len(ordv))
    r = lambda a: a[ordv]
    return dict(P=r(P[v]), N=r(n), uv=r(uv.reshape(-1, 2)[ini]), J=r(J), W=r(w4), F=nuevo[T],
                delta=np.c_[r(D[v]), r(tej + dens[u[:, 3]] * 0.5)], flex=r(f), pieza=r(u[:, 3]))


def orden_cache(F, nv, cache=24):
    """Orden de triángulos que reaprovecha los vértices ya transformados (voraz, tipo Tipsify)."""
    vt = [[] for _ in range(nv)]
    for t, (a, b, c) in enumerate(F.tolist()):
        vt[a].append(t); vt[b].append(t); vt[c].append(t)
    viva = np.array([len(x) for x in vt]).tolist()
    hecho, out, tiempo, reloj, pila, cursor, f = [False] * len(F), [], [0] * nv, cache + 1, [], 0, 0
    L = F.tolist()
    while f >= 0:
        cerca = []
        for t in vt[f]:
            if not hecho[t]:
                hecho[t] = True
                out.append(t)
                for v in L[t]:
                    cerca.append(v); pila.append(v)
                    viva[v] -= 1
                    if reloj - tiempo[v] > cache:
                        tiempo[v] = reloj
                        reloj += 1
        mejor, f = -1, -1
        for v in cerca:
            if viva[v] > 0:
                p = reloj - tiempo[v] if reloj - tiempo[v] + 2 * viva[v] <= cache else 0
                if p > mejor:
                    mejor, f = p, v
        if f < 0:
            while pila:
                v = pila.pop()
                if viva[v] > 0:
                    f = v
                    break
            while f < 0 and cursor < nv:
                if viva[cursor] > 0:
                    f = cursor
                cursor += 1
    return np.array(out)


def mallas(dst):
    g = np.load(os.path.join(dst, 'prenda.npz'))
    nombres, dens, huesos = [str(x) for x in g['nombres']], g['dens'], [str(x) for x in g['huesos']]
    out = {}
    for l in range(3):
        suf = f'_LOD{l}' if l else ''
        out['Outfit' + suf] = _parte(g, f'u{l}_', nombres, dens)
        out['Boots' + suf] = _parte(g, f'b{l}_', nombres, dens)
    for m in out.values():
        m['huesos'] = huesos
    return out


SEGUIDO = {'shoulder': ('upperarm_', 'clavicle_'), 'elbow': ('lowerarm_', 'upperarm_'), 'hip': ('thigh_', 'pelvis'), 'knee': ('calf_', 'thigh_')}


def aux(nombre):
    """(hueso cuyo reposo copia, padre) de un hueso auxiliar; None si no lo es."""
    s = nombre[-1]
    if nombre.startswith('corr_'):
        de, pa = SEGUIDO[nombre[5:-2]]
        return de + s, pa if pa == 'pelvis' else pa + s
    if '_twist_' in nombre:
        b = nombre.split('_twist_')[0] + '_' + s
        return b, b
    return None


# ------------------------------------------------------------------ GLB
def _lee_glb(ruta):
    b = open(ruta, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    return json.loads(b[20:20 + n]), b[28 + n:]


def _local(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    x, y, z, w = n.get('rotation', (0, 0, 0, 1))
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3] = R * np.array(n.get('scale', (1, 1, 1)))
    M[:3, 3] = n.get('translation', (0, 0, 0))
    return M


def _quat(R):
    K = np.array([[R[0, 0] - R[1, 1] - R[2, 2], 0, 0, 0], [R[0, 1] + R[1, 0], R[1, 1] - R[0, 0] - R[2, 2], 0, 0],
                  [R[0, 2] + R[2, 0], R[1, 2] + R[2, 1], R[2, 2] - R[0, 0] - R[1, 1], 0], [R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1], R[0, 0] + R[1, 1] + R[2, 2]]]) / 3
    w, v = np.linalg.eigh(K + np.tril(K, -1).T)
    q = v[:, -1]
    return (q * np.sign(q[3] if abs(q[3]) > 1e-9 else 1)).tolist()


def escribe_glb(base, salida, M):
    """GLB con el esqueleto de `base` + auxiliares y las mallas M."""
    J, _ = _lee_glb(base)
    sk = J['skins'][0]
    nod = J['nodes']
    padre = {c: i for i, n in enumerate(nod) for c in n.get('children', [])}
    mund = {}

    def mundo(i):
        if i not in mund:
            mund[i] = (mundo(padre[i]) if i in padre else np.eye(4)) @ _local(nod[i])
        return mund[i]
    # solo los huesos y sus ancestros
    guarda = set()
    for j in sk['joints']:
        while j is not None and j not in guarda:
            guarda.add(j)
            j = padre.get(j)
    orden = sorted(guarda)
    a = {v: i for i, v in enumerate(orden)}
    N2 = [{**{k: v for k, v in nod[i].items() if k not in ('children', 'mesh', 'skin')}, 'children': [a[c] for c in nod[i].get('children', []) if c in a]} for i in orden]
    W2 = [mundo(i) for i in orden]
    joints = [a[j] for j in sk['joints']]
    idx = {N2[j]['name']: j for j in range(len(N2))}
    huesos = next(iter(M.values()))['huesos']
    for n in huesos:
        q = aux(n)
        if not q or n in idx:
            continue
        w, p = W2[idx[q[0]]], idx[q[1]]
        l = np.linalg.inv(W2[p]) @ w
        N2.append(dict(name=n, translation=l[:3, 3].tolist(), rotation=_quat(l[:3, :3]), children=[]))
        W2.append(w)
        N2[p]['children'].append(len(N2) - 1)
        idx[n] = len(N2) - 1
        joints.append(len(N2) - 1)
    pos = {N2[j]['name']: k for k, j in enumerate(joints)}
    falta = [h for h in huesos if h not in pos]
    if falta:
        raise SystemExit(f'huesos sin hueco en el esqueleto: {falta}')
    mapa = np.array([pos[h] for h in huesos])
    buf, vistas, acc = bytearray(), [], []

    def pon(x, tipo, destino=34962, mm=False, normal=False):
        x = np.ascontiguousarray(x)
        while len(buf) % 4:
            buf.append(0)
        vistas.append(dict(buffer=0, byteOffset=len(buf), byteLength=x.nbytes, **({'target': destino} if destino else {})))
        buf.extend(x.tobytes())
        d = dict(bufferView=len(vistas) - 1, componentType={np.float32: 5126, np.uint8: 5121, np.uint16: 5123, np.uint32: 5125}[x.dtype.type],
                 count=x.size if tipo == 'SCALAR' else len(x), type=tipo)
        if mm:
            d.update(min=x.min(0).tolist(), max=x.max(0).tolist())
        acc.append(d)
        return len(acc) - 1
    ibm = pon(np.stack([np.linalg.inv(W2[j]).T for j in joints]).astype(np.float32).reshape(-1, 16), 'MAT4', None)
    gira = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32)
    mesh, raiz = [], [i for i in range(len(N2)) if not any(i in n['children'] for n in N2)]
    for nom, m in M.items():
        at = dict(POSITION=pon(gira(m['P']), 'VEC3', mm=True), NORMAL=pon(gira(m['N']), 'VEC3'),
                  TEXCOORD_0=pon(np.stack([m['uv'][:, 0], 1 - m['uv'][:, 1]], 1).astype(np.float32), 'VEC2'),
                  JOINTS_0=pon(mapa[m['J']].astype(np.uint8), 'VEC4'), WEIGHTS_0=pon(m['W'].astype(np.float32), 'VEC4'),
                  _DELTA=pon(np.c_[gira(m['delta'][:, :3]), m['delta'][:, 3]].astype(np.float32), 'VEC4'), _FLEX=pon(m['flex'].astype(np.float32), 'VEC4'))
        i = m['F'].reshape(-1).astype(np.uint16 if len(m['P']) < 65536 else np.uint32)
        mesh.append(dict(name=nom, primitives=[dict(attributes=at, indices=pon(i, 'SCALAR', 34963))]))
        N2.append(dict(name=nom, mesh=len(mesh) - 1, skin=0))
        raiz.append(len(N2) - 1)
    for n in N2:
        if not n.get('children'):
            n.pop('children', None)
    while len(buf) % 4:
        buf.append(0)
    G = dict(asset=dict(version='2.0', generator='Battle de Barrio hs_uniforme.py'), scene=0, scenes=[dict(nodes=raiz)], nodes=N2, meshes=mesh, accessors=acc, bufferViews=vistas,
             buffers=[dict(byteLength=len(buf))], skins=[dict(joints=joints, inverseBindMatrices=ibm, **({'skeleton': a[sk['skeleton']]} if 'skeleton' in sk else {}))])
    js = json.dumps(G, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    tmp = salida + '.tmp~'
    with open(tmp, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(buf)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(buf), b'BIN\0') + bytes(buf))
    os.replace(tmp, salida)
    print('GLB', salida, round(os.path.getsize(salida) / 1e6, 2), 'MB ·', len(joints), 'huesos ·', ' '.join(f"{n}:{len(m['F'])}t/{len(m['P'])}v" for n, m in M.items()))


# ------------------------------------------------------------------ Blender (para el montaje general)
def objetos_blender(dst, col=None):
    """Objetos de bpy con la misma forma que daban hs_outfit.build_outfit / build_boots."""
    import bpy
    out = {}
    for nom, m in mallas(dst).items():
        me = bpy.data.meshes.new(nom)
        me.from_pydata(m['P'].tolist(), [], m['F'].tolist())
        l = me.uv_layers.new(name='mh')
        l.data.foreach_set('uv', m['uv'][m['F'].reshape(-1)].astype(np.float32).ravel())
        me.polygons.foreach_set('use_smooth', [True] * len(m['F']))
        me.normals_split_custom_set_from_vertices(m['N'].tolist())
        d_ = m['delta']                                                # el exportador no gira los atributos: _DELTA va ya en ejes de glTF
        for k, d in (('_DELTA', np.c_[d_[:, 0], d_[:, 2], -d_[:, 1], d_[:, 3]]), ('_FLEX', m['flex'])):
            a = me.attributes.new(k, 'FLOAT_COLOR', 'POINT')           # vec4 por vértice (exportar con export_attributes=True, export_vertex_color='NONE')
            a.data.foreach_set('color', d.astype(np.float32).ravel())
        ob = bpy.data.objects.new(nom, me)
        (col or bpy.context.scene.collection).objects.link(ob)
        for i, h in enumerate(m['huesos']):
            peso = np.where(m['J'] == i, m['W'], 0).sum(1)
            v = np.flatnonzero(peso > 1e-5)
            if len(v):
                vg = ob.vertex_groups.new(name=h)
                for q in v:
                    vg.add([int(q)], float(peso[q]), 'REPLACE')
        out[nom] = ob
    return out


def arma_aux(arm, J):
    """Añade al armazón los huesos auxiliares: mismo reposo (cabeza, cola y giro) que el hueso que siguen, hijos de quien toca."""
    import bpy
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    for s in 'lr':
        for n in [f'corr_{a}_{s}' for a in SEGUIDO] + [f'upperarm_twist_01_{s}', f'thigh_twist_01_{s}', f'lowerarm_twist_01_{s}', f'lowerarm_twist_02_{s}']:
            if n in eb:
                continue
            de, pa = aux(n)
            b = eb.new(n)
            b.head, b.tail, b.roll = eb[de].head, eb[de].tail, eb[de].roll
            b.parent, b.use_connect, b.use_deform = eb[pa], False, True
    bpy.ops.object.mode_set(mode='OBJECT')


if __name__ == '__main__':
    A = sys.argv[1:]
    arg = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    d = arg('--dir', os.path.join(AQUI, '..', '_cache', 'tela'))
    escribe_glb(arg('--base', os.path.join(AQUI, '..', '..', '..', 'public', 'assets', 'characters', 'soldier_hr.glb')), arg('--out', os.path.join(d, 'uniforme.glb')), mallas(d))
