"""Parte en trozos lo que se rompe del kit: tiestos de barro (con su cepellón y su planta) y cajas de fruta.

    blender -b --factory-startup --python-exit-code 1 -P parte.py -- <proyecto> <salida> [ids…]

Sale un .glb por modelo (`rotos/<id>.glb`) con un nodo por trozo y `rotos.json` con lo que necesita la física. Los trozos no llevan
texturas: van con el nombre del material del modelo entero y el juego les pone ese mismo material.

Tiesto: el barro del modelo entero es una cáscara sin interior. Se le hace el hueco (1,4 cm de pared) y se corta con superficies
quebradas, primero a lo ancho y luego de arriba abajo, el trozo mayor cada vez: así las grietas mueren unas en otras, como en el barro.
"""
import bmesh, bpy, json, math, os, random, sys
import numpy as np
from mathutils import Matrix, Vector, kdtree, noise

PRO, SALE, *IDS = sys.argv[sys.argv.index('--') + 1:]
KIT = PRO + '/public/assets/env/props/'
BARRO, TIERRA, MADERA, FRUTA = 1900.0, 1250.0, 520.0, 950.0    # kg/m³
FICHA = {}

# ficha de corte: alto de la grieta que separa el culo de las paredes (parte del alto), trozos de pared y de culo, semilla
TIESTOS = {
    'pot_basil_01': dict(h=0.2, k=0.13 / 0.152, corte=0.36, pared=5, culo=2, semilla=4),
    'pot_geraniums_01': dict(h=0.24, k=0.15 / 0.152, corte=0.40, pared=5, culo=2, semilla=11),
    'pot_gitanilla_01': dict(h=0.22, k=0.14 / 0.152, corte=0.33, pared=5, culo=2, semilla=23),
    'pot_geraniums_wall_01': dict(h=0.2, k=0.12 / 0.152, corte=0.38, pared=5, culo=2, semilla=31),
    'aspidistra_pot_01': dict(h=0.32, k=0.19 / 0.152, corte=0.36, pared=6, culo=2, semilla=42),
    'agave_pot_01': dict(h=0.34, k=0.2 / 0.152, corte=0.34, pared=6, culo=2, semilla=53),
    'palm_pot_01': dict(h=0.4, k=0.22 / 0.152, corte=0.33, pared=6, culo=3, semilla=64),
}
CAJAS = ('crate_fruit_01', 'crate_fruit_02')


# ------------------------------------------------------------------------------------------------ utilidades
def limpia():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def trae(pid, nivel='_LOD0'):
    bpy.ops.import_scene.gltf(filepath=KIT + pid + '.glb')
    return next(o for o in bpy.data.objects if o.name.endswith(nivel))


def partes(me, mi):
    """Componentes sueltas del material `mi`, soldadas, cada una en su bmesh (de más a menos caras)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != mi], context='FACES')
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.verts.index_update()
    de, n = {}, 0
    for v in bm.verts:
        if v in de:
            continue
        pila = [v]
        de[v] = n
        while pila:
            for e in pila.pop().link_edges:
                for w in e.verts:
                    if w not in de:
                        de[w] = n
                        pila.append(w)
        n += 1
    sale = []
    for i in range(n):
        b = bm.copy()
        ref = [de[v] for v in bm.verts]
        b.verts.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[v for v, r in zip(list(b.verts), ref) if r != i], context='VERTS')
        for f in b.faces:
            f.material_index = 0
        sale.append(b)
    bm.free()
    return sorted(sale, key=lambda b: -len(b.faces))


def caja(b):
    P = np.array([v.co[:] for v in b.verts])
    return P.min(0), P.max(0)


def objeto(nombre, bm, mats):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def booleana(o, cortador, op):
    """Copia de `o` cortada; las caras nuevas llevan el material del cortador (ranura 1)."""
    c = o.copy()
    c.data = o.data.copy()
    bpy.context.scene.collection.objects.link(c)
    m = c.modifiers.new('b', 'BOOLEAN')
    m.object, m.operation, m.solver = cortador, op, 'MANIFOLD'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(c.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    c.modifiers.clear()
    c.data = me
    return c


def islas(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    visto, n = set(), 0
    for f in bm.faces:
        if f in visto:
            continue
        n += 1
        pila = [f]
        visto.add(f)
        while pila:
            for e in pila.pop().edges:
                for g in e.link_faces:
                    if g not in visto:
                        visto.add(g)
                        pila.append(g)
    ab = sum(1 for e in bm.edges if not e.is_manifold)
    v = bm.calc_volume()
    bm.free()
    return n, ab, v


def tri(x):
    """Onda triangular 0-1-0: repite sin costura."""
    x = x % 2.0
    return x if x <= 1 else 2 - x


# ------------------------------------------------------------------------------------------------ textura: dónde hay qué
class Atlas:
    def __init__(self, mat):
        im = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and 'basecolor' in n.image.name)
        self.w, self.h = im.size
        self.a = np.array(im.pixels[:], np.float32).reshape(self.h, self.w, 4)[:, :, :3]    # v hacia arriba, como en Blender

    def liso(self, uvs, quiere, tam=(22, 14, 9, 6, 4)):
        """Cuadro liso del color `quiere` cerca de los puntos `uvs`: centro y medio lado, para el canto fresco del barro."""
        for t in tam:
            mejor = None
            for u, v in uvs:
                x, y = int(u * self.w), int(v * self.h)
                if not (t < x < self.w - t and t < y < self.h - t):
                    continue
                q = self.a[y - t:y + t, x - t:x + t].reshape(-1, 3)
                nota = float(np.abs(q.mean(0) - quiere).sum() + 2.2 * q.std(0).sum())
                if mejor is None or nota < mejor[0]:
                    mejor = (nota, (x / self.w, y / self.h), t / self.w * 0.8)
            if mejor and (mejor[0] < 0.2 or t == tam[-1]):
                return mejor[1], mejor[2], mejor[0]
        return uvs[0], 0.004, 9


# ------------------------------------------------------------------------------------------------ tiesto
def cascara(b, F, uv):
    """Del barro del modelo (cáscara abierta por dentro) a un cacharro cerrado con pared y fondo."""
    c = (caja(b)[0] + caja(b)[1]) / 2
    z0 = caja(b)[0][2]
    r = lambda v: math.hypot(v.co.x - c[0], v.co.y - c[1])  # noqa: E731
    k, h = F['k'], F['h']
    # fuera el chaflán del culo y el del labio: no se ven y son 96 triángulos
    bmesh.ops.join_triangles(b, faces=b.faces, cmp_uvs=True, angle_face_threshold=0.35, angle_shape_threshold=1.4)
    fila = [e for e in b.edges if all(abs(r(v) - 0.104 * k) < 2e-3 * k and abs(v.co.z - z0 - 0.01) < 2e-3 for v in e.verts)]
    if fila:
        bmesh.ops.dissolve_edges(b, edges=fila, use_verts=True)
    # el escalón de dentro del labio, que tapaba la tierra: el interior baja directo desde el labio
    borde = {v for e in b.edges if e.is_boundary for v in e.verts}
    bmesh.ops.delete(b, geom=[f for f in b.faces if any(v in borde for v in f.verts)], context='FACES')
    borde = [e for e in b.edges if e.is_boundary]
    fondo = [f for f in b.faces if all(abs(v.co.z - z0) < 1e-4 for v in f.verts)]
    U = np.array([l[uv].uv[:] for f in fondo for l in f.loops])
    disco = (U.min(0) + U.max(0)) / 2, float((U.max(0) - U.min(0)).min() / 2)
    pared = 0.014 * max(1.0, k)
    nuevos = bmesh.ops.extrude_edge_only(b, edges=borde)['geom']
    vs = [g for g in nuevos if isinstance(g, bmesh.types.BMVert)]
    rb, zb = 0.10 * k - pared, z0 + pared
    for v in vs:
        a = math.atan2(v.co.y - c[1], v.co.x - c[0])
        v.co = (c[0] + math.cos(a) * rb, c[1] + math.sin(a) * rb, zb)
    es = [g for g in nuevos if isinstance(g, bmesh.types.BMEdge)]
    tapa = bmesh.ops.contextual_create(b, geom=es)['faces']
    dentro = [g for g in nuevos if isinstance(g, bmesh.types.BMFace)] + tapa
    # por dentro el barro está manchado de tierra: el color del culo, girando alrededor de su centro (sin costuras)
    for f in dentro:
        for l in f.loops:
            p = l.vert.co
            a = math.atan2(p.y - c[1], p.x - c[0])
            q = disco[1] * (0.45 if abs(p.z - zb) < 1e-5 else 0.9)
            l[uv].uv = (disco[0][0] + math.cos(a) * q, disco[0][1] + math.sin(a) * q)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return Vector((c[0], c[1], z0)), disco


def corte_ancho(z, k, rnd, mat):
    """Cortador: todo lo que queda por debajo de una superficie quebrada casi horizontal."""
    N, R = 20, 0.3 * k
    sem = rnd.uniform(0, 99)
    ix, iy = rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12)
    b = bmesh.new()
    def alto(a, r):
        n = noise.noise(Vector((math.cos(a) * 1.7, math.sin(a) * 1.7, sem))) * 0.055 + noise.noise(Vector((math.cos(a) * 6, math.sin(a) * 6, sem + 7))) * 0.022
        return z + k * n + ix * math.cos(a) * r + iy * math.sin(a) * r + (r - 0.11 * k) * 0.35 * noise.noise(Vector((a * 2, 3, sem)))
    fil = [[b.verts.new((math.cos(i * math.tau / N) * r, math.sin(i * math.tau / N) * r, alto(i * math.tau / N, r))) for i in range(N)] for r in (0.02 * k, R)]
    baj = [b.verts.new((math.cos(i * math.tau / N) * R, math.sin(i * math.tau / N) * R, -1)) for i in range(N)]
    b.faces.new(fil[0])
    for i in range(N):
        j = (i + 1) % N
        b.faces.new((fil[0][i], fil[1][i], fil[1][j], fil[0][j]))
        b.faces.new((fil[1][i], baj[i], baj[j], fil[1][j]))
    b.faces.new(baj)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return objeto('corte', b, [mat, mat])


def corte_alto(ang, k, h, rnd, mat, centro=(0, 0), ladeo=0.35):
    """Cortador: un lado de una superficie quebrada que pasa por el eje y baja por la pared."""
    paso = 0.036 * max(0.9, k)
    Z = [-0.05 + i * paso for i in range(int((h + 0.12) / paso) + 2)]
    S = (-0.3 * k, -0.05 * k, 0.05 * k, 0.3 * k)
    sem, t = rnd.uniform(0, 99), rnd.uniform(-ladeo, ladeo)
    n, d = Vector((-math.sin(ang), math.cos(ang), 0)), Vector((math.cos(ang), math.sin(ang), 0))
    b = bmesh.new()
    def pt(s, z, fuera=0.0):
        q = noise.noise(Vector((z * 9 / k, sem, s * 2))) * 0.03 + noise.noise(Vector((z * 34 / k, sem + 5, s * 9))) * 0.014
        return Vector((centro[0], centro[1], z)) + d * s + n * (k * q + t * (z - h * 0.6) + fuera)
    A = [[b.verts.new(pt(s, z)) for z in Z] for s in S]
    B = [[b.verts.new(pt(s, z) + n) for z in (Z[0], Z[-1])] for s in S]
    for i in range(len(S) - 1):
        for j in range(len(Z) - 1):
            b.faces.new((A[i][j], A[i + 1][j], A[i + 1][j + 1], A[i][j + 1]))
        b.faces.new((B[i][0], B[i][1], B[i + 1][1], B[i + 1][0]))
        b.faces.new((A[i][0], B[i][0], B[i + 1][0], A[i + 1][0]))
        b.faces.new((A[i][-1], A[i + 1][-1], B[i + 1][1], B[i][1]))
    for i in (0, -1):
        b.faces.new(A[i] + [B[i][1], B[i][0]])
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return objeto('corte', b, [mat, mat])


def bueno(o, vmin):
    n, ab, v = islas(o)
    return n == 1 and ab == 0 and v > vmin


def parte_dos(o, cortador, vmin):
    a, b = booleana(o, cortador, 'INTERSECT'), booleana(o, cortador, 'DIFFERENCE')
    if bueno(a, vmin) and bueno(b, vmin):
        return a, b
    for q in (a, b):
        bpy.data.objects.remove(q)
    return None


def angulo_de(o):
    P = np.array([v.co[:2] for v in o.data.vertices])
    m = P.mean(0)
    return math.atan2(m[1], m[0])


def rompe_tiesto(barro, F, canto, semilla):
    rnd = random.Random(semilla)
    k, h = F['k'], F['h']
    V = islas(barro)[2]
    for _ in range(40):
        c = corte_ancho(h * (F['corte'] + rnd.uniform(-0.05, 0.05)), k, rnd, canto)
        r = parte_dos(barro, c, V * 0.15)
        bpy.data.objects.remove(c)
        if r:
            break
    culo, pared = r
    sale = []
    for q, cuantos in ((pared, F['pared']), (culo, F['culo'])):
        L = [q]
        for _ in range(300):
            if len(L) == cuantos:
                break
            L.sort(key=lambda o: -islas(o)[2])
            g = L[0]
            a = rnd.uniform(0, math.tau) if len(L) == 1 else angulo_de(g) + rnd.uniform(-0.45, 0.45)
            # el culo no se abre por el centro justo: la grieta pasa algo de lado
            cen = (rnd.uniform(-0.02, 0.02) * k, rnd.uniform(-0.02, 0.02) * k) if q is culo else (0, 0)
            c = corte_alto(a, k, h, rnd, canto, cen, 0.12 if q is culo else 0.4)
            r = parte_dos(g, c, V * (0.035 if q is pared else 0.05))
            bpy.data.objects.remove(c)
            if r:
                L = L[1:] + list(r)
                bpy.data.objects.remove(g)
        if len(L) != cuantos:
            return None                                             # se ha atascado: otra semilla
        sale += L
    return sorted(sale, key=lambda o: -islas(o)[2])


def pinta_canto(o, uv, sitio, medio):
    """UV del canto fresco: un cuadro liso de barro limpio, que es lo que se ve en una rotura."""
    me = o.data
    U = me.uv_layers[uv].data
    for p in me.polygons:
        if p.material_index != 1:
            continue
        for li in p.loop_indices:
            q = me.vertices[me.loops[li].vertex_index].co
            U[li].uv = (sitio[0] + (tri(q.x * 23 + q.y * 17) - 0.5) * 2 * medio, sitio[1] + (tri(q.z * 25 + q.y * 9) - 0.5) * 2 * medio)
        p.material_index = 0


def adelgaza(o, grados):
    """Une lo que sigue en el mismo plano (el corte deja muchos vértices en caras lisas)."""
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.dissolve_limit(b, angle_limit=math.radians(grados), verts=b.verts, edges=b.edges, delimit={'UV', 'MATERIAL', 'SHARP'})
    bmesh.ops.triangulate(b, faces=b.faces, quad_method='BEAUTY', ngon_method='BEAUTY')
    bmesh.ops.dissolve_degenerate(b, dist=2e-4, edges=b.edges)
    b.to_mesh(o.data)
    b.free()
    o.data.validate()


def aligera(o, parte):
    """Quita triángulos donde menos se nota; las costuras de la textura no se tocan."""
    m = o.modifiers.new('d', 'DECIMATE')
    m.ratio, m.use_collapse_triangulate = parte, True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear()
    o.data = me


# ------------------------------------------------------------------------------------------------ tierra
def isla_tierra(b, uv):
    """Centro y radio en la textura de la cara de arriba de la tierra."""
    U = np.array([l[uv].uv[:] for f in b.faces if f.normal.z > 0.9 for l in f.loops])
    return (U.min(0) + U.max(0)) / 2, float((U.max(0) - U.min(0)).min() / 2)


def uv_tierra(isla, a, b):
    return isla[0][0] + (tri(a) - 0.5) * 1.3 * isla[1], isla[0][1] + (tri(b) - 0.5) * 1.3 * isla[1]


def cepellon(F, isla, sem):
    """Tierra apelmazada con la forma del tiesto por dentro, comida por los lados."""
    k, h = F['k'], F['h']
    pared = 0.014 * max(1.0, k)
    b = bmesh.new()
    uv = b.loops.layers.uv.new('UVMap')
    N, filas = 14, ((0.0, 0.10 * k - pared - 0.004), (0.30, None), (0.68, None), (0.93, None), (1.0, 0.108 * k))
    z0, z1 = pared + 0.003, h * 0.862
    r0, r1 = filas[0][1], 0.123 * k
    anillos = []
    for t, r in filas:
        r = r if r is not None else r0 + (r1 - r0) * min(1, t / 0.93)
        an = []
        for i in range(N):
            a = i * math.tau / N
            q = r * (1 + 0.10 * noise.noise(Vector((math.cos(a) * 2.2, math.sin(a) * 2.2, t * 3 + sem))) - (0.05 if 0 < t < 1 else 0.02))
            an.append(b.verts.new((math.cos(a) * q, math.sin(a) * q, z0 + (z1 - z0) * t + (0.007 * k * noise.noise(Vector((a, t * 5, sem))) if t < 1 else 0))))
        anillos.append(an)
    plano = lambda p: (isla[0][0] + p.x / (0.13 * k) * isla[1], isla[0][1] + p.y / (0.13 * k) * isla[1])  # noqa: E731
    for f, A in ((0, anillos[0][::-1]), (1, anillos[-1])):
        c = b.faces.new(A)
        for l in c.loops:
            l[uv].uv = plano(l.vert.co)
    for j in range(len(anillos) - 1):
        for i in range(N):
            q = (i + 1) % N
            f = b.faces.new((anillos[j][i], anillos[j][q], anillos[j + 1][q], anillos[j + 1][i]))
            for l, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[uv].uv = uv_tierra(isla, ii * 10 / N, jj * 0.85)
    return b


def monton(F, isla, sem):
    """La tierra que se derrama: un montoncito bajo y terrones alrededor. Va posado en el suelo, no lo mueve la física."""
    k = F['k']
    b = bmesh.new()
    uv = b.loops.layers.uv.new('UVMap')
    N = 15
    R = [(1 + 0.55 * noise.noise(Vector((math.cos(i * math.tau / N) * 1.4, math.sin(i * math.tau / N) * 1.4, sem)))) for i in range(N)]
    an = []
    for t, z in ((1.0, -0.004), (0.72, 0.012), (0.34, 0.024)):
        an.append([b.verts.new((math.cos(i * math.tau / N) * R[i] * t * 0.145 * k, math.sin(i * math.tau / N) * R[i] * t * 0.145 * k,
                                (z if z < 0 else z * k * (1 + 0.7 * noise.noise(Vector((i * 1.7, t * 9, sem))))))) for i in range(N)])
    for j in range(2):
        for i in range(N):
            b.faces.new((an[j][i], an[j][(i + 1) % N], an[j + 1][(i + 1) % N], an[j + 1][i]))
    b.faces.new(an[2])
    rnd = random.Random(int(sem * 10))
    for i in range(9):
        a, d, r = rnd.uniform(0, math.tau), rnd.uniform(0.09, 0.24) * k, rnd.uniform(0.006, 0.017) * k
        g = bmesh.ops.create_cone(b, cap_ends=True, segments=5, radius1=r, radius2=r * 0.55, depth=r * 1.1)
        M = Matrix.Translation((math.cos(a) * d, math.sin(a) * d, r * 0.4)) @ Matrix.Rotation(rnd.uniform(0, 6), 4, 'Z') @ Matrix.Rotation(rnd.uniform(-0.5, 0.5), 4, 'X')
        for v in g['verts']:
            v.co = M @ (v.co * (1 + rnd.uniform(-0.25, 0.25)))
    for f in b.faces:
        for l in f.loops:
            p = l.vert.co
            l[uv].uv = uv_tierra(isla, p.x / (0.10 * k) + p.z * 9 + 0.5, p.y / (0.10 * k) + 0.5)
    return b


def tiende(b, F):
    """Los tallos que colgaban del tiesto se tienden alrededor del cepellón, que ya no está en alto."""
    z0 = F['h'] * 0.35
    for v in b.verts:
        if v.co.z < z0:
            r = math.hypot(v.co.x, v.co.y) or 1e-3
            cae = z0 - v.co.z
            q = (r + cae * 0.55) / r
            v.co.x *= q
            v.co.y *= q
            v.co.z = 0.012 + 0.03 * (0.5 + noise.noise(v.co * 14)) + max(0, z0 - cae) * 0.35


# ------------------------------------------------------------------------------------------------ física de cada trozo
def envolvente(P, tope):
    """Envolvente convexa con pocos puntos: los de fuera que más se separan de los ya puestos."""
    b = bmesh.new()
    for p in P:
        b.verts.new(p)
    r = bmesh.ops.convex_hull(b, input=b.verts)
    q = np.array([v.co[:] for v in {g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)}])
    b.free()
    if len(q) <= tope:
        return q
    sale = [int(np.argmax(np.linalg.norm(q - q.mean(0), axis=1)))]
    d = np.linalg.norm(q - q[sale[0]], axis=1)
    while len(sale) < tope:
        i = int(np.argmax(d))
        sale.append(i)
        d = np.minimum(d, np.linalg.norm(q - q[i], axis=1))
    return q[sale]


def fisica(tris, dens):
    """Masa, centro e inercia de una malla cerrada (tetraedros con el origen)."""
    T = np.asarray(tris, float)
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    v6 = np.einsum('ij,ij->i', a, np.cross(b, c))
    V = v6.sum() / 6
    cm = ((a + b + c) * v6[:, None]).sum(0) / 24 / V
    C = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            s = a[:, i] + b[:, i] + c[:, i], a[:, j] + b[:, j] + c[:, j]
            C[i, j] = (v6 * (s[0] * s[1] + a[:, i] * a[:, j] + b[:, i] * b[:, j] + c[:, i] * c[:, j])).sum() / 120
    C = C * dens - V * dens * np.outer(cm, cm)
    I = np.eye(3) * np.trace(C) - C
    return float(V * dens), cm, np.diag(I)


def a_gl(p):
    return [round(float(p[0]), 4), round(float(p[2]), 4), round(float(-p[1]), 4)]


def tris_de(o, solo=None):
    me = o.data
    me.calc_loop_triangles()
    P = [v.co[:] for v in me.vertices]
    return [[P[i] for i in t.vertices] for t in me.loop_triangles if solo is None or t.material_index == solo]


def remata(o, nombre, tipo, dens, centro=None, puntos=14, solo=None, masa=None):
    """Pone el origen del trozo en su centro de gravedad y apunta su ficha."""
    T = tris_de(o, solo)
    m, cm, I = fisica(T, dens)
    if centro is not None:
        cm = np.array(centro, float)
    H = envolvente([p for t in T for p in t], puntos) - cm
    o.data.transform(Matrix.Translation(-Vector(cm)))
    o.location = Vector(cm)
    o.name = nombre
    o.data.name = nombre
    return dict(n=nombre, t=tipo, masa=round(masa or m, 3), centro=a_gl(cm), inercia=[round(float(I[i]), 6) for i in (0, 2, 1)],
                puntos=[a_gl(p) for p in H], tris=sum(1 for _ in tris_de(o)))


def suaviza(o, grados=38):
    b = bmesh.new()
    b.from_mesh(o.data)
    for f in b.faces:
        f.smooth = True
    for e in b.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(3.2) < math.radians(grados)
    b.to_mesh(o.data)
    b.free()


def atributos(o, veg=(0.0, 0.6)):
    """_WIND a cero y _VEG con la sombra de contacto de la tierra del kit (0,6) en lo que no es hoja (los piden los sombreadores de las plantas)."""
    me = o.data
    n = len(me.vertices)
    if '_WIND' not in me.attributes:
        me.attributes.new('_WIND', 'FLOAT_VECTOR', 'POINT')
    if '_VEG' not in me.attributes:
        me.attributes.new('_VEG', 'FLOAT2', 'POINT').data.foreach_set('vector', list(veg) * n)


def hereda_ao(o, arbol, valores):
    """La sombra de contacto (_VEG.y) de cada vértice, la del vértice más cercano del tiesto entero: los que hace el corte nacen a cero."""
    a = o.data.attributes['_VEG'].data
    for i, v in enumerate(o.data.vertices):
        a[i].vector = (0.0, valores[arbol.find(v.co)[1]])


def exporta(pid, objs, extra):
    for o in list(bpy.data.objects):
        if o not in objs:
            bpy.data.objects.remove(o)
    raiz = bpy.data.objects.new(pid + '_roto', None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz['de'] = pid
    for o in objs:
        o.parent = raiz
    for m in bpy.data.materials:                                   # sin texturas: solo el nombre
        m.node_tree.nodes.clear()
    f = f'{SALE}/{pid}.glb'
    bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_attributes=True, export_extras=True, export_apply=False,
                              export_animations=False, export_skins=False, export_morph=False, export_yup=True, export_image_format='NONE', export_tangents=False)
    FICHA[pid] = extra | dict(kb=round(os.path.getsize(f) / 1024, 1), tris=sum(p['tris'] for p in extra['piezas']) + extra.get('tris_tierra', 0))


# ------------------------------------------------------------------------------------------------ un tiesto entero
def tiesto(pid):
    limpia()
    F = TIESTOS[pid]
    o = trae(pid)
    me = o.data
    mats = list(me.materials)
    im = next(i for i, m in enumerate(mats) if not m.name.endswith('_leaves'))
    hoja = next((i for i, m in enumerate(mats) if m.name.endswith('_leaves')), None)
    comp = partes(me, im)
    atlas = Atlas(mats[im])
    h, k = F['h'], F['k']
    es_barro = lambda b: abs(caja(b)[1][2] - caja(b)[0][2] - h) < 0.004 and sum(e.is_boundary for e in b.edges) in (22, 24)  # noqa: E731
    barro = next(b for b in comp if es_barro(b))
    centro = (caja(barro)[0] + caja(barro)[1]) / 2
    base = Vector((centro[0], centro[1], caja(barro)[0][2]))
    tierra = next(b for b in comp if b is not barro and abs(caja(b)[1][2] - caja(b)[0][2] - 0.01) < 0.002 and (caja(b)[1] - caja(b)[0])[0] > 0.12 * k and not any(e.is_boundary for e in b.edges) and len(b.faces) < 80)
    resto = [b for b in comp if b is not barro and b is not tierra]
    hierro = [b for b in resto if pid.endswith('_wall_01')]
    verde = [b for b in resto if b not in hierro]
    for b in comp:
        bmesh.ops.translate(b, verts=b.verts, vec=-base)
    uv = barro.loops.layers.uv.active
    A = me.attributes['_VEG'].data
    solidos = {i for p in me.polygons if p.material_index == im for i in p.vertices}
    arbol = kdtree.KDTree(len(solidos))
    valores = []
    for n, i in enumerate(solidos):
        arbol.insert(me.vertices[i].co - base, n)
        valores.append(A[i].vector[1])
    arbol.balance()
    cascara(barro, F, uv)
    isla = isla_tierra(tierra, tierra.loops.layers.uv.active)
    canto = bpy.data.materials.new('canto')
    cer = objeto('barro', barro, [mats[im], canto])
    # puntos donde buscar barro limpio: por las caras de la pared; en el azul, por el labio, que tiene el barro a la vista
    rnd = random.Random(1)
    puntos = [(rnd.uniform(0.02, 0.98), rnd.uniform(0.02, 0.98)) for _ in range(9000)]
    sitio, medio, nota = atlas.liso(puntos, np.array((0.77, 0.53, 0.40)) if not pid.endswith('_wall_01') else np.array((0.74, 0.50, 0.38)))
    vb = islas(cer)
    trozos = next(t for t in (rompe_tiesto(cer, F, canto, F['semilla'] + 100 * i) for i in range(12)) if t)
    objs, piezas = [], []
    for i, t in enumerate(trozos):
        pinta_canto(t, 'UVMap', sitio, medio)
        adelgaza(t, 4)
        aligera(t, 0.62)
        t.data.materials.clear()
        t.data.materials.append(mats[im])
        suaviza(t)
        atributos(t)
        hereda_ao(t, arbol, valores)
        piezas.append(remata(t, f'trozo_{i}', 'barro', BARRO, puntos=16))
        objs.append(t)
    bpy.data.objects.remove(cer)
    # cepellón, con lo que nace de él
    cep = cepellon(F, isla, F['semilla'] * 1.3)
    cp = objeto('cep', cep, [mats[im]])
    suaviza(cp, 50)
    atributos(cp, (0.0, 0.95))  # al romperse queda al aire: sin la penumbra que tenía dentro del tiesto
    m, cm, I = fisica(tris_de(cp), TIERRA)
    n_cep = len(cp.data.vertices)
    une = [cp]
    for b in verde:
        q = objeto('verde', b, [mats[im]])
        suaviza(q, 50)
        atributos(q)
        une.append(q)
    if hoja is not None:
        b = bmesh.new()
        b.from_mesh(me)
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index != hoja], context='FACES')
        bmesh.ops.translate(b, verts=b.verts, vec=-base)
        if 'gitanilla' in pid:
            tiende(b, F)
        for f in b.faces:
            f.material_index = 0
        q = objeto('hojas', b, [mats[hoja]])
        # las hojas llevan la normal doblada hacia fuera de la mata: se copian las del modelo
        une.append(q)
        q.data.normals_split_custom_set(normales(me, hoja))
    alto = max(v.co.z for q in une for v in q.data.vertices)
    ancho = max(math.hypot(v.co.x, v.co.y) for q in une for v in q.data.vertices)
    for q in bpy.context.view_layer.objects:
        q.select_set(False)
    H = envolvente([v.co[:] for v in cp.data.vertices[:n_cep]], 14) - cm
    for q in une:
        q.select_set(True)
    bpy.context.view_layer.objects.active = cp
    bpy.ops.object.join()
    cp.data.transform(Matrix.Translation(-Vector(cm)))
    cp.location = Vector(cm)
    cp.name = cp.data.name = 'cepellon'
    piezas.append(dict(n='cepellon', t='tierra', masa=round(m, 3), centro=a_gl(cm), inercia=[round(float(I[i]), 6) for i in (0, 2, 1)], puntos=[a_gl(p) for p in H], tris=len(tris_de(cp)),
                       planta=dict(alto=round(alto, 3), radio=round(ancho, 3))))
    objs.append(cp)
    mo = objeto('tierra', monton(F, isla, F['semilla'] * 0.7), [mats[im]])
    suaviza(mo, 55)
    atributos(mo, (0.0, 0.95))
    objs.append(mo)
    for b in hierro:                                                # el aro se queda en la pared
        q = objeto('aro', b, [mats[im]])
        suaviza(q)
        atributos(q)
        objs.append(q)
    fierro = [q for q in objs if q.name.startswith('aro')]
    if fierro:
        for q in bpy.context.view_layer.objects:
            q.select_set(q in fierro)
        bpy.context.view_layer.objects.active = fierro[0]
        bpy.ops.object.join()
        objs = [q for q in objs if q not in fierro[1:]]
        fierro[0].name = 'aro'
    exporta(pid, objs, dict(clase='tiesto', base=a_gl(base), radio=round(0.152 * k, 3), alto=h, piezas=piezas, quietas=['tierra'] + (['aro'] if hierro else []), tris_tierra=len(tris_de(mo))))
    print(f'[parte] {pid}: sombra de contacto del original de {min(valores):.2f} a {max(valores):.2f}; cáscara {vb}, {len(trozos)} trozos, canto liso en {sitio} ±{medio:.4f} (nota {nota:.2f}), {FICHA[pid]["tris"]} tris, {FICHA[pid]["kb"]} KB; masas', [p['masa'] for p in piezas], 'tris', [p['tris'] for p in piezas])


def normales(me, mi):
    """Normales por esquina de las caras del material `mi`, en el orden en que quedan al borrar las demás."""
    N = []
    for p in me.polygons:
        if p.material_index == mi:
            N += [me.corner_normals[i].vector[:] for i in p.loop_indices]
    return N


# ------------------------------------------------------------------------------------------------ caja de fruta
def tabla(b):
    """Caja de una tabla y, por cada una de sus seis caras, la correspondencia de sitio a textura."""
    mn, mx = caja(b)
    uv = b.loops.layers.uv.active
    caras = {}
    for eje in range(3):
        for s in (-1, 1):
            f = max((f for f in b.faces if f.normal[eje] * s > 0.98), key=lambda f: f.calc_area(), default=None)
            L = [l for g in b.faces if g.normal[eje] * s > 0.98 for l in g.loops]
            o = [i for i in range(3) if i != eje]
            A = np.array([[l.vert.co[o[0]], l.vert.co[o[1]], 1] for l in L])
            caras[(eje, s)] = np.linalg.lstsq(A, np.array([l[uv].uv[:] for l in L]), rcond=None)[0], o
    return mn, mx, caras


def pieza_tabla(bm, uv, T, a=None, z=None, canto=None):
    """Mete en `bm` la tabla T, entera o solo de un lado del corte. a = (eje largo, posición, lado, dientes)."""
    mn, mx, caras = T
    if a is None:
        esq = [(x, y, zz) for x in (0, 1) for y in (0, 1) for zz in (0, 1)]
        V = [bm.verts.new([(mn, mx)[e[i]][i] for i in range(3)]) for e in esq]
        G = {(0, -1): (0, 1, 3, 2), (0, 1): (4, 6, 7, 5), (1, -1): (0, 4, 5, 1), (1, 1): (2, 3, 7, 6), (2, -1): (0, 2, 6, 4), (2, 1): (1, 5, 7, 3)}
        for c, idx in G.items():
            pon(bm, uv, [V[i] for i in idx], caras[c])
        return
    eje, c, lado, dientes = a
    fino = min((i for i in range(3) if i != eje), key=lambda i: mx[i] - mn[i])
    ancho = 3 - eje - fino
    far = mx[eje] if lado > 0 else mn[eje]
    pl = [(far, mn[ancho]), (far, mx[ancho])] + [(c + d, mn[ancho] + (mx[ancho] - mn[ancho]) * t) for t, d in reversed(dientes)]
    cap = []
    for w in (mn[fino], mx[fino]):
        fila = []
        for i, (p, q) in enumerate(pl):
            co = [0, 0, 0]
            # la astilla no se corta a escuadra: por una cara llega más lejos que por la otra
            co[eje], co[ancho], co[fino] = p + (0 if i < 2 or w == mn[fino] else (0.006 if i % 2 else -0.004)), q, w
            fila.append(bm.verts.new(co))
        cap.append(fila)
    for s, fila in zip((-1, 1), cap):
        pon(bm, uv, fila, caras[(fino, s)])
    n = len(pl)
    for i in range(n):
        j = (i + 1) % n
        V = [cap[0][i], cap[0][j], cap[1][j], cap[1][i]]
        if i == 0:
            pon(bm, uv, V, caras[(eje, 1 if lado > 0 else -1)])
        elif i in (1, n - 1):
            pon(bm, uv, V, caras[(ancho, 1 if i == 1 else -1)])
        else:                                                       # madera fresca, clara
            f = bm.faces.new(V)
            for l in f.loops:
                p = l.vert.co
                l[uv].uv = (canto[0][0] + (tri(p[ancho] * 40) - 0.5) * 2 * canto[1], canto[0][1] + (tri(p[fino] * 90 + p[ancho] * 13) - 0.5) * 2 * canto[1])


def pon(bm, uv, V, cara):
    f = bm.faces.new(V)
    M, o = cara
    for l in f.loops:
        p = l.vert.co
        l[uv].uv = np.array([p[o[0]], p[o[1]], 1]) @ M


def caja_fruta(pid):
    limpia()
    o = trae(pid)
    me = o.data
    mats = list(me.materials)
    comp = partes(me, 0)
    bola = [b for b in comp if len(b.faces) == 80]
    tab = [tabla(b) for b in comp if len(b.faces) != 80]
    d = lambda T: T[1] - T[0]  # noqa: E731
    c = lambda T: (T[1] + T[0]) / 2  # noqa: E731
    postes = [T for T in tab if d(T)[2] > 0.25 and d(T)[0] < 0.03 and d(T)[1] < 0.03]
    cab = [T for T in tab if d(T)[0] < 0.02 and d(T)[1] > 0.2]
    lat = [T for T in tab if d(T)[0] > 0.4 and d(T)[1] < 0.02]
    fon = [T for T in tab if d(T)[0] > 0.4 and d(T)[2] < 0.02]
    assert (len(postes), len(cab), len(lat), len(fon)) == (4, 2, 6, 4), (len(postes), len(cab), len(lat), len(fon))
    P = {(int(c(T)[0] > 0), int(c(T)[1] > 0)): T for T in postes}
    CB = {int(c(T)[0] > 0): T for T in cab}
    L = {(s, i): T for s in (0, 1) for i, T in enumerate(sorted((T for T in lat if (c(T)[1] > 0) == bool(s)), key=lambda T: c(T)[2]))}
    B = sorted(fon, key=lambda T: c(T)[1])
    atlas = Atlas(mats[0])
    rnd = random.Random(5)
    pts = [(rnd.uniform(0.02, 0.98), rnd.uniform(0.02, 0.98)) for _ in range(9000)]
    sitio, medio, nota = atlas.liso(pts, np.array((0.68, 0.63, 0.55)), tam=(8, 5, 3))
    canto = (sitio, medio)

    def dientes(amp):
        n = rnd.choice((4, 5))
        return [(i / n, rnd.uniform(-amp, amp) * (1 if i % 2 else 0.4)) for i in range(n + 1)]
    cortes = {}

    def corte(cual, eje, x, amp):
        cortes[cual] = (eje, x, dientes(amp))
        return cual
    corte('L00', 0, 0.02, 0.03); corte('B0', 0, -0.05, 0.03); corte('R2', 0, 0.12, 0.028)  # noqa: E702
    corte('L2', 0, -0.10, 0.03); corte('L1', 0, -0.16, 0.03); corte('N', 1, 0.025, 0.012); corte('B3', 0, 0.0, 0.03)  # noqa: E702
    TT = dict(L00=L[(0, 0)], L1=L[(0, 1)], L2=L[(0, 2)], R0=L[(1, 0)], R1=L[(1, 1)], R2=L[(1, 2)], B0=B[0], B1=B[1], B2=B[2], B3=B[3], N=CB[0], S=CB[1])
    # cada trozo, lo que sigue clavado junto: (tabla, lado del corte o entera)
    grupos = [
        [('S', 0), (P[(1, 0)], 0), (P[(1, 1)], 0), ('L00', 1), ('B0', 1), ('R2', 1)],
        [('N', -1), (P[(0, 0)], 0), ('L2', -1), ('L1', -1), ('L00', -1), ('B0', -1)],
        [('N', 1), (P[(0, 1)], 0), ('R0', 0), ('B3', -1)],
        [('L2', 1)], [('L1', 1)], [('R1', 0)], [('R2', -1)], [('B1', 0)], [('B2', 0)], [('B3', 1)],
    ]
    objs, piezas = [], []
    for i, g in enumerate(grupos):
        b = bmesh.new()
        uv = b.loops.layers.uv.new('UVMap')
        cajas = []
        for cual, lado in g:
            T = TT[cual] if isinstance(cual, str) else cual
            mn, mx = T[0].copy(), T[1].copy()
            if lado == 0:
                pieza_tabla(b, uv, T)
            else:
                e, x, di = cortes[cual]
                pieza_tabla(b, uv, T, (e, x, lado, di), canto=canto)
                (mn if lado > 0 else mx)[e] = x
            cajas.append(((mn + mx) / 2, (mx - mn) / 2))
        # cada tabla, con sus caras hacia fuera
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        q = objeto('t', b, [mats[0]])
        suaviza(q, 20)
        piezas.append(remata(q, f'trozo_{i}', 'madera', MADERA, puntos=16 if i < 3 else 8))
        cm = q.location                                             # las tablas, para el choque: una caja [centro, medio lado] por tabla
        piezas[-1]['cajas'] = [a_gl(Vector(c) - cm) + [round(float(m[k]), 4) for k in (0, 2, 1)] for c, m in cajas]
        objs.append(q)
    extra = dict(clase='caja', base=[0, 0, 0], piezas=piezas, quietas=[])
    if bola:
        b = min(bola, key=lambda b: abs((caja(b)[1] - caja(b)[0])[0] / 2 - 0.038))
        cen = [(caja(q)[0] + caja(q)[1]) / 2 for q in bola]
        rad = [float((caja(q)[1] - caja(q)[0])[0] / 2) for q in bola]
        m0 = (caja(b)[0] + caja(b)[1]) / 2
        bmesh.ops.translate(b, verts=b.verts, vec=-Vector(m0))
        r0 = float((caja(b)[1] - caja(b)[0])[0] / 2)
        q = objeto('naranja', b, [mats[0]])
        suaviza(q, 80)
        objs.append(q)
        extra['fruta'] = dict(n='naranja', radio=round(r0, 4), masa=round(FRUTA * 4 / 3 * math.pi * r0 ** 3, 3), sitios=[a_gl(p) + [round(r / r0, 3)] for p, r in zip(cen, rad)], tris=80)
    exporta(pid, objs, extra)
    print(f'[parte] {pid}: {len(grupos)} trozos, {len(bola)} naranjas, madera fresca en {sitio} (nota {nota:.2f}), {FICHA[pid]["tris"]} tris, {FICHA[pid]["kb"]} KB; masas', [p['masa'] for p in piezas], 'tris', [p['tris'] for p in piezas])


os.makedirs(SALE, exist_ok=True)
for pid in IDS or [*TIESTOS, *CAJAS]:
    caja_fruta(pid) if pid in CAJAS else tiesto(pid)
f = SALE + '/rotos.json'
v = json.load(open(f)) if os.path.exists(f) and IDS else {}
v.update(FICHA)
json.dump(v, open(f, 'w'), ensure_ascii=False, separators=(',', ':'))
