# Battle de Barrio - equipo táctico: caja de herramientas para modelar en alta y sacar la malla del juego.
#
# Todo se apoya en una idea: una «superficie» (Sup) es una función (a, b) en METROS DE TELA → punto y normal.
#   · la malla ALTA (Alta) se hace muestreando la superficie muy fina y poniendo encima capas con relieve (cinchas,
#     velcro, ribetes), puntadas de verdad, hebillas, cordones… cada cara lleva material y coordenadas de tejido en metros;
#   · la malla del JUEGO (Baja) muestrea la MISMA superficie en unas pocas líneas: el volumen coincide y cada trozo sale
#     con su UV rectangular en metros (el tejido queda alineado con los téxeles y los tres LOD comparten textura).
# Coordenadas de Blender: Z arriba, el soldado mira a -Y, izquierda del soldado = +X, metros.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# ------------------------------------------------------------------ materiales (el índice se hornea en el atlas)
MATS = ['cordura', 'cincha', 'hilo', 'polimero', 'goma', 'metal', 'acero', 'velcro', 'gancho', 'malla3d', 'funda',
        'acento', 'punto', 'braga', 'lente', 'pintura', 'espuma', 'elastico', 'cuero', 'kydex', 'cargador', 'cordon',
        'gorra', 'parche', 'hilo_claro', 'laminado', 'tirador', 'luz', 'forro', 'pistola']
MI = {m: i for i, m in enumerate(MATS)}


# ------------------------------------------------------------------ números
def unit(v, axis=-1):
    v = np.asarray(v, dtype=np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=axis, keepdims=True), 1e-12)


def sstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 974634777) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / float(0xFFFFFF)


def ruido(x, y=0.0, z=0.0, seed=0):
    """Ruido de valor suave en [-1, 1] (vectorizado)."""
    x, y, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float))
    ix, iy, iz = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fy, fz = x - ix, y - iy, z - iz
    q = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    ux, uy, uz = q(fx), q(fy), q(fz)
    out = 0.0
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                w = (ux if dx else 1 - ux) * (uy if dy else 1 - uy) * (uz if dz else 1 - uz)
                out = out + w * _hash(ix + dx, iy + dy, iz + dz, seed)
    return out * 2 - 1


def fbm(x, y=0.0, z=0.0, seed=0, oct=3, gain=0.5):
    a, f, s, t = 1.0, 1.0, 0.0, 0.0
    for o in range(oct):
        s = s + a * ruido(np.asarray(x) * f, np.asarray(y) * f, np.asarray(z) * f, seed + 17 * o)
        t += a
        a *= gain
        f *= 2.03
    return s / t


def suaviza(G, it=1, cu=False, cv=False):
    """Suavizado 1-2-1 de una rejilla (nu, nv, …)."""
    G = np.asarray(G, dtype=np.float64).copy()
    for _ in range(it):
        for ax, c in ((0, cu), (1, cv)):
            a = np.roll(G, 1, axis=ax)
            b = np.roll(G, -1, axis=ax)
            if not c:
                s0 = [slice(None)] * G.ndim
                s1 = [slice(None)] * G.ndim
                s0[ax], s1[ax] = 0, -1
                a[tuple(s0)] = G[tuple(s0)]
                b[tuple(s1)] = G[tuple(s1)]
            G = 0.25 * a + 0.5 * G + 0.25 * b
    return G


def lineas(a0, a1, paso, borde=None, nb=4):
    """Muestras de a0 a a1 cada `paso`, con `nb` líneas extra apretadas en cada extremo (borde redondeado de radio `borde`)."""
    L = a1 - a0
    n = max(2, int(round(L / paso)) + 1)
    s = np.linspace(a0, a1, n)
    if borde:
        borde = min(borde, L * 0.45)
        e = borde * (1 - np.cos(np.linspace(0, math.pi / 2, nb + 1)))
        s = np.concatenate([a0 + e, s[(s > a0 + borde * 1.05) & (s < a1 - borde * 1.05)], a1 - e[::-1]])
    return s


def perfil_borde(d, r, p=2.0):
    """Altura relativa 0..1 de un canto redondeado de radio r a distancia d del borde (cuarto de superelipse)."""
    t = np.clip(1 - np.asarray(d) / max(r, 1e-9), 0, 1)
    return np.maximum(1 - t ** p, 0) ** (1 / p)


# ------------------------------------------------------------------ superficies
class Sup:
    """Superficie paramétrica en metros. fn(a, b) → P (…,3). La normal sale de du × dv (hacia fuera)."""

    def __init__(self, fn, eps=0.0008, rango=None):
        self.fn = fn
        self.eps = eps
        self.rango = rango

    def p(self, a, b):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        return self.fn(a, b)

    def ev(self, a, b):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        P = self.fn(a, b)
        e = self.eps
        du = self.fn(a + e, b) - self.fn(a - e, b)
        dv = self.fn(a, b + e) - self.fn(a, b - e)
        return P, unit(np.cross(du, dv))

    def marco(self, a, b):
        """(P, T, B, N) en puntos."""
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        e = self.eps
        P = self.fn(a, b)
        du = unit(self.fn(a + e, b) - self.fn(a - e, b))
        dv = self.fn(a, b + e) - self.fn(a, b - e)
        N = unit(np.cross(du, dv))
        return P, du, np.cross(N, du), N


class SupRej(Sup):
    """Superficie a partir de una rejilla P (nu, nv, 3) con sus abscisas en metros su (nu), sv (nv)."""

    def __init__(self, P, su=None, sv=None, cu=False):
        P = np.asarray(P, dtype=np.float64)
        self.P = P
        if su is None:
            L = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(axis=1)
            su = np.concatenate([[0], np.cumsum(L)])
        if sv is None:
            L = np.linalg.norm(np.diff(P, axis=1), axis=2).mean(axis=0)
            sv = np.concatenate([[0], np.cumsum(L)])
        self.su, self.sv = np.asarray(su, float), np.asarray(sv, float)
        self.cu = cu
        super().__init__(self._ev, eps=0.0012, rango=(self.su[0], self.su[-1], self.sv[0], self.sv[-1]))

    def liso(self, it=6):
        """Copia suavizada (para coser encima cremalleras y cintas sin que copien cada arruga)."""
        return SupRej(suaviza(self.P, it), self.su, self.sv, self.cu)

    def _idx(self, x, s, n):
        """índice fraccionario con extrapolación lineal en los extremos."""
        i = np.interp(x, s, np.arange(n))
        lo = x < s[0]
        hi = x > s[-1]
        i = np.where(lo, (x - s[0]) / (s[1] - s[0]), i)
        return np.where(hi, n - 1 + (x - s[-1]) / (s[-1] - s[-2]), i)

    def _ev(self, a, b):
        nu, nv = self.P.shape[:2]
        if self.cu:
            a = self.su[0] + np.mod(a - self.su[0], self.su[-1] - self.su[0])
        i, j = self._idx(a, self.su, nu), self._idx(b, self.sv, nv)
        i0 = np.clip(np.floor(i).astype(np.int64), 0, nu - 2)
        j0 = np.clip(np.floor(j).astype(np.int64), 0, nv - 2)
        fi, fj = (i - i0)[..., None], (j - j0)[..., None]
        P = self.P
        return ((P[i0, j0] * (1 - fi) + P[i0 + 1, j0] * fi) * (1 - fj) + (P[i0, j0 + 1] * (1 - fi) + P[i0 + 1, j0 + 1] * fi) * fj)


def plano(o, x, y, curva_x=0.0, curva_y=0.0):
    """Superficie plana (o ligeramente curva) con origen o y ejes x, y (metros); curva_*: curvatura 1/m hacia atrás."""
    o, x, y = np.asarray(o, float), unit(x), unit(y)
    n = unit(np.cross(x, y))

    def fn(a, b):
        z = -0.5 * curva_x * a * a - 0.5 * curva_y * b * b
        return o + a[..., None] * x + b[..., None] * y + z[..., None] * n
    return Sup(fn)


def desplaza(S, h):
    """Superficie S levantada h(a, b) metros a lo largo de su normal."""
    def fn(a, b):
        P, N = S.ev(a, b)
        return P + N * (h(a, b) if callable(h) else h)[..., None] if callable(h) else P + N * h
    return Sup(fn, eps=S.eps, rango=S.rango)


# ------------------------------------------------------------------ malla alta
class Alta:
    """Acumulador de geometría densa: vértices, cuadros, triángulos, material por cara y UV de tejido (m) por esquina."""

    def __init__(self):
        self.V, self.Q, self.QM, self.QU, self.T, self.TM, self.TU = [], [], [], [], [], [], []
        self.n = 0

    def mete(self, V, Q=None, T=None, mat='cordura', uq=None, ut=None):
        V = np.asarray(V, dtype=np.float64).reshape(-1, 3)
        m = MI[mat] if isinstance(mat, str) else int(mat)
        if Q is not None and len(Q):
            Q = np.asarray(Q, dtype=np.int64)
            self.Q.append(Q + self.n)
            self.QM.append(np.full(len(Q), m))
            self.QU.append(np.zeros((len(Q), 4, 2)) if uq is None else np.asarray(uq, float))
        if T is not None and len(T):
            T = np.asarray(T, dtype=np.int64)
            self.T.append(T + self.n)
            self.TM.append(np.full(len(T), m))
            self.TU.append(np.zeros((len(T), 3, 2)) if ut is None else np.asarray(ut, float))
        self.V.append(V)
        self.n += len(V)

    def rejilla(self, P, mat, ua=None, ub=None, cu=False, cv=False, gira=False):
        """Rejilla (nu, nv, 3); ua, ub: abscisas de tejido. Normal = du × dv (gira = al revés)."""
        P = np.asarray(P, dtype=np.float64)
        nu, nv = P.shape[:2]
        if ua is None:
            ua = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(axis=1))])
        if ub is None:
            ub = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(axis=0))])
        ua, ub = np.asarray(ua, float), np.asarray(ub, float)
        if cu:
            ua = np.append(ua, ua[-1] + np.linalg.norm(P[0] - P[-1], axis=1).mean()) if len(ua) == nu else ua
        if cv:
            ub = np.append(ub, ub[-1] + np.linalg.norm(P[:, 0] - P[:, -1], axis=1).mean()) if len(ub) == nv else ub
        I, J = np.meshgrid(np.arange(nu if cu else nu - 1), np.arange(nv if cv else nv - 1), indexing='ij')
        I, J = I.ravel(), J.ravel()
        idx = lambda i, j: (i % nu) * nv + (j % nv)
        Q = np.stack([idx(I, J), idx(I + 1, J), idx(I + 1, J + 1), idx(I, J + 1)], 1)
        uv = lambda i, j: np.stack([ua[i], ub[j]], 1)
        U = np.stack([uv(I, J), uv(I + 1, J), uv(I + 1, J + 1), uv(I, J + 1)], 1)
        if gira:
            Q, U = Q[:, ::-1], U[:, ::-1]
        self.mete(P.reshape(-1, 3), Q=Q, mat=mat, uq=U)

    def une(self, o, M=None):
        """Añade otra malla alta (con transformación 4x4 opcional; si refleja, da la vuelta a las caras)."""
        V = np.concatenate(o.V) if o.V else np.zeros((0, 3))
        flip = False
        if M is not None:
            M = np.asarray(M, dtype=np.float64)
            V = V @ M[:3, :3].T + M[:3, 3]
            flip = np.linalg.det(M[:3, :3]) < 0
        r = (lambda x: x[:, ::-1]) if flip else (lambda x: x)
        for a, b in ((o.Q, self.Q), (o.T, self.T)):
            for x in a:
                b.append(r(x) + self.n)
        for a, b in ((o.QU, self.QU), (o.TU, self.TU)):
            for x in a:
                b.append(r(x))
        self.QM += list(o.QM)
        self.TM += list(o.TM)
        self.V.append(V)
        self.n += len(V)

    def bm(self, bm, mat, M=None, uv_escala=1.0):
        """Añade un bmesh (se triangula lo que no sea cuadro) con UV de tejido por proyección de caja."""
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bm.normal_update()
        bm.verts.index_update()
        V = np.array([v.co[:] for v in bm.verts], dtype=np.float64).reshape(-1, 3)
        Q, T, uq, ut = [], [], [], []
        for f in bm.faces:
            i = [v.index for v in f.verts]
            k = int(np.argmax(np.abs(f.normal)))
            e = [(1, 2), (0, 2), (0, 1)][k]
            u = [[V[j][e[0]] * uv_escala, V[j][e[1]] * uv_escala] for j in i]
            (Q if len(i) == 4 else T).append(i)
            (uq if len(i) == 4 else ut).append(u)
        flip = False
        if M is not None:
            M = np.asarray(M, dtype=np.float64)
            V = V @ M[:3, :3].T + M[:3, 3]
            flip = np.linalg.det(M[:3, :3]) < 0
        r = (lambda x: [y[::-1] for y in x]) if flip else (lambda x: x)
        self.mete(V, Q=r(Q) or None, T=r(T) or None, mat=mat, uq=np.array(r(uq)) if uq else None, ut=np.array(r(ut)) if ut else None)
        bm.free()

    def ncaras(self):
        return sum(len(q) * 2 for q in self.Q) + sum(len(t) for t in self.T)

    def objeto(self, name):
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        Q = np.concatenate(self.Q) if self.Q else np.zeros((0, 4), np.int64)
        T = np.concatenate(self.T) if self.T else np.zeros((0, 3), np.int64)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V))
        me.vertices.foreach_set('co', V.astype(np.float32).ravel())
        nl = len(Q) * 4 + len(T) * 3
        me.loops.add(nl)
        me.loops.foreach_set('vertex_index', np.concatenate([Q.ravel(), T.ravel()]).astype(np.int32))
        me.polygons.add(len(Q) + len(T))
        start = np.concatenate([np.arange(len(Q)) * 4, len(Q) * 4 + np.arange(len(T)) * 3]).astype(np.int32)
        me.polygons.foreach_set('loop_start', start)
        me.polygons.foreach_set('material_index', np.concatenate(self.QM + self.TM).astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(len(Q) + len(T), dtype=bool))
        uv = me.uv_layers.new(name='tela')
        U = np.concatenate([np.concatenate(self.QU).reshape(-1, 2) if self.QU else np.zeros((0, 2)),
                            np.concatenate(self.TU).reshape(-1, 2) if self.TU else np.zeros((0, 2))])
        uv.data.foreach_set('uv', U.astype(np.float32).ravel())
        me.update(calc_edges=True)
        me.validate()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        for m in MATS:
            me.materials.append(material_vista(m))
        return ob


_vista = {}
VISTA = {  # color lineal aproximado, rugosidad, metal (solo para renders de control)
    'cordura': ((.050, .054, .058), .85, 0), 'cincha': ((.043, .047, .052), .6, 0), 'hilo': ((.075, .08, .085), .6, 0),
    'polimero': ((.022, .022, .023), .42, 0), 'goma': ((.02, .02, .02), .75, 0), 'metal': ((.06, .06, .062), .4, .7),
    'acero': ((.45, .45, .46), .3, 1), 'velcro': ((.045, .049, .053), .97, 0), 'gancho': ((.03, .03, .032), .7, 0),
    'malla3d': ((.03, .032, .034), .9, 0), 'funda': ((.10, .105, .11), .85, 0), 'acento': ((.03, .13, .75), .8, 0),
    'punto': ((.018, .018, .02), .95, 0), 'braga': ((.09, .085, .075), .92, 0), 'lente': ((.01, .011, .013), .06, 0),
    'pintura': ((.085, .092, .1), .55, 0), 'espuma': ((.02, .02, .021), .9, 0), 'elastico': ((.03, .031, .033), .75, 0),
    'cuero': ((.04, .038, .036), .6, 0), 'kydex': ((.03, .031, .033), .5, 0), 'cargador': ((.025, .026, .027), .5, 0),
    'cordon': ((.03, .03, .032), .7, 0), 'gorra': ((.075, .08, .087), .88, 0), 'parche': ((.06, .064, .07), .8, 0),
    'hilo_claro': ((.22, .22, .2), .6, 0), 'laminado': ((.055, .06, .065), .7, 0), 'tirador': ((.35, .06, .02), .6, 0),
    'luz': ((.6, .62, .65), .1, 0), 'forro': ((.04, .042, .045), .9, 0), 'pistola': ((.02, .02, .021), .4, .3)}


def material_vista(m):
    if m not in _vista:
        c, r, k = VISTA[m]
        mt = bpy.data.materials.new('H_' + m)
        mt.use_nodes = True
        p = mt.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (*c, 1)
        p.inputs['Roughness'].default_value = r
        p.inputs['Metallic'].default_value = k
        _vista[m] = mt
    return _vista[m]


# ------------------------------------------------------------------ capas sobre una superficie
def capa(A, S, a, b, h, mat, r=None, uv0=(0, 0), base=0.0, gira=False):
    """Lámina con relieve sobre S: a, b = abscisas (1D) y h = grosor (número o función(a, b)); r = radio del canto."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    AA, BB = np.meshgrid(a, b, indexing='ij')
    H = h(AA, BB) if callable(h) else np.full(AA.shape, float(h))
    if r:
        d = np.minimum(np.minimum(AA - a[0], a[-1] - AA), np.minimum(BB - b[0], b[-1] - BB))
        H = H * perfil_borde(d, r)
    P, N = S.ev(AA, BB)
    A.rejilla(P + N * (H + base)[..., None], mat, ua=a - uv0[0], ub=b - uv0[1], gira=gira)


# puntada: cápsula de 5 lados y 4 anillos a lo largo de x, longitud 1 y radio 1 (se escala por separado)
def _proto_puntada(seg=6):
    xs = [(-0.5, 0.25), (-0.36, 0.85), (0.36, 0.85), (0.5, 0.25)]
    V = [[x, math.cos(2 * math.pi * k / seg) * r, math.sin(2 * math.pi * k / seg) * r] for x, r in xs for k in range(seg)]
    Q = [[i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k] for i in range(3) for k in range(seg)]
    return np.array(V), np.array(Q)


_PV, _PQ = _proto_puntada()


def puntadas(A, P, T, N, largo=0.0026, r=0.00042, mat='hilo'):
    """Una puntada por fila: centro P, dirección T, normal N."""
    P, T, N = (np.asarray(x, float).reshape(-1, 3) for x in (P, T, N))
    if len(P) == 0:
        return
    T = unit(T)
    B = unit(np.cross(N, T))
    N = np.cross(T, B)
    n = len(P)
    V = (P[:, None] + _PV[None, :, 0:1] * largo * T[:, None] + _PV[None, :, 1:2] * r * B[:, None] + _PV[None, :, 2:3] * r * N[:, None])
    Q = _PQ[None] + (np.arange(n) * len(_PV))[:, None, None]
    A.mete(V.reshape(-1, 3), Q=Q.reshape(-1, 4), mat=mat)


def costura(A, S, camino, paso=0.0034, largo=0.0025, alto=0.0002, r=0.00042, mat='hilo', cerrado=False):
    """Pespunte a lo largo de un camino [(a, b), …] en metros sobre S."""
    C = np.asarray(camino, float)
    if cerrado:
        C = np.vstack([C, C[:1]])
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    n = max(1, int(L[-1] / paso))
    s = (np.arange(n) + 0.5) * L[-1] / n
    a, b = np.interp(s, L, C[:, 0]), np.interp(s, L, C[:, 1])
    a2, b2 = np.interp(s + 0.0005, L, C[:, 0]), np.interp(s + 0.0005, L, C[:, 1])
    P, N = S.ev(a, b)
    P2 = S.p(a2, b2)
    T = P2 - P
    bad = np.linalg.norm(T, axis=1) < 1e-7
    T[bad] = [1, 0, 0]
    puntadas(A, P + N * alto, T, N, largo=largo, r=r, mat=mat)


def presilla(A, S, a, b, alto, vertical=True, ancho=0.0022, mat='hilo', base=0.0012):
    """Presilla de remate (bartack): zigzag tupido de hilo de `alto` metros centrado en (a, b)."""
    a, b = np.atleast_1d(np.asarray(a, float)), np.atleast_1d(np.asarray(b, float))
    k = max(4, int(alto / 0.0011))
    t = (np.arange(k) + 0.5) / k * alto - alto / 2
    aa = (a[:, None] + (0 if vertical else t[None])).ravel() if not vertical else np.repeat(a, k)
    bb = (b[:, None] + t[None]).ravel() if vertical else np.repeat(b, k)
    P, T, B, N = S.marco(aa, bb)
    sg = np.where(np.arange(len(P)) % 2 == 0, 1.0, -1.0)[:, None]
    D = (T * ancho + B * sg * 0.0006) if vertical else (B * ancho + T * sg * 0.0006)
    puntadas(A, P + N * base, D, N, largo=ancho * 1.15, r=0.00045, mat=mat)


def molle(A, S, a0, a1, b, w=0.0252, paso=0.0381, fase=0.0, mat='cincha', res=0.0022, tira=0.0014, base=0.0009, extremos=True):
    """Fila MOLLE: cincha tensa cosida cada 38,1 mm; entre remates se despega y proyecta su propia sombra."""
    n = max(1, int(round((a1 - a0) / paso)))
    pit = (a1 - a0) / n
    a = np.unique(np.concatenate([np.linspace(a0 + k * pit, a0 + (k + 1) * pit, max(6, int(pit / res)) + 1) for k in range(n)]))
    bb = b - w / 2 + w * np.array([0, .012, .035, .075, .15, .3, .5, .7, .85, .925, .965, .988, 1.0])

    def h(aa, bv):
        s = np.abs(np.sin(math.pi * (aa - a0) / pit + fase))
        lomo = tira * np.minimum(1, s * 2.3) ** 0.7
        x = np.abs(bv - b) / (w / 2)
        canto = 0.00035 * np.exp(-((x - 0.93) / 0.05) ** 2)            # orillo: el canto de la cincha es más grueso
        comba = 0.0003 * np.sin(math.pi * (aa - a0) / pit * 2 + bv * 90) * s
        return (base + lomo * (0.82 + 0.18 * x) + canto + comba) * perfil_borde((1 - x) * w / 2, 0.0007)
    capa(A, S, a, bb, h, mat, uv0=(a0, b - w / 2))
    # labios inferior/superior: la cincha tiene grosor y deja hueco por detrás (sombra)
    ks = np.arange(0 if extremos else 1, n + (1 if extremos else 0))
    presilla(A, S, a0 + ks * pit + np.where(ks == 0, 0.0016, np.where(ks == n, -0.0016, 0)), np.full(len(ks), b), w * 0.86, base=base + 0.0005)


def lazos(A, S, a0, a1, b0, b1, mat='velcro', h=0.0016, borde=True):
    """Panel de velcro (rizo) cosido, con pespunte doble."""
    capa(A, S, lineas(a0, a1, 0.004, 0.0015), lineas(b0, b1, 0.004, 0.0015),
         lambda a, b: h * (1 + 0.10 * ruido(a * 900, b * 900, seed=4) + 0.12 * ruido(a * 60, b * 60, seed=9)), mat, r=0.0013, uv0=(a0, b0))
    if borde:
        m = 0.0035
        costura(A, S, [(a0 + m, b0 + m), (a1 - m, b0 + m), (a1 - m, b1 - m), (a0 + m, b1 - m)], cerrado=True, alto=h + 0.0001)


# ------------------------------------------------------------------ barridos (cintas, tubos, ribetes)
def camino(P, paso=0.003, cerrado=False, suav=0):
    """Remuestrea una poligonal 3D a paso constante (interpolación Catmull-Rom centrípeta suave)."""
    P = np.asarray(P, float)
    if cerrado:
        P = np.vstack([P[-1:], P, P[:2]])
    else:
        P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / paso) * 2)
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    C = np.vstack(out + ([] if cerrado else [P[-2:-1]]))
    if cerrado:
        C = np.vstack([C, C[:1]])
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    n = max(3, int(round(L[-1] / paso)) + 1)
    s = np.linspace(0, L[-1], n)
    R = np.stack([np.interp(s, L, C[:, k]) for k in range(3)], 1)
    for _ in range(suav):
        if cerrado:
            Q = R[:-1]
            Q = 0.25 * np.roll(Q, 1, 0) + 0.5 * Q + 0.25 * np.roll(Q, -1, 0)
            R = np.vstack([Q, Q[:1]])
        else:
            R[1:-1] = 0.25 * R[:-2] + 0.5 * R[1:-1] + 0.25 * R[2:]
    return R


def marcos(C, N=None, cerrado=False):
    """Tangente, normal y binormal a lo largo de un camino; N: pista de normal (n,3) o (3,), o transporte paralelo."""
    C = np.asarray(C, float)
    if cerrado:
        T = np.roll(C[:-1], -1, 0) - np.roll(C[:-1], 1, 0)
        T = np.vstack([T, T[:1]])
    else:
        T = np.gradient(C, axis=0)
    T = unit(T)
    if N is None:
        n = np.cross(T[0], [0, 0, 1.0])
        if np.linalg.norm(n) < 0.1:
            n = np.cross(T[0], [1.0, 0, 0])
        n = unit(n)
        out = [n]
        for i in range(1, len(C)):
            n = n - (n @ T[i]) * T[i]
            n = unit(n)
            out.append(n)
        N = np.array(out)
    else:
        N = np.broadcast_to(np.asarray(N, float), C.shape)
        N = unit(N - (N * T).sum(1, keepdims=True) * T)
    return T, N, np.cross(T, N)


def seccion_cinta(w, th, nw=7, orillo=0.0003):
    """Sección cerrada de una cincha (rectángulo de cantos redondos), de -w/2 a w/2 en B y 0..th en N."""
    x = w / 2 * np.array([-1, -.985, -.95, -.86, -.6, -.2, .2, .6, .86, .95, .985, 1])
    e = np.abs(x) / (w / 2)
    top = th * (0.5 + 0.5 * perfil_borde((1 - e) * w / 2, th * 0.55)) + orillo * np.exp(-((e - 0.93) / 0.05) ** 2)
    bot = th * (0.5 - 0.5 * perfil_borde((1 - e) * w / 2, th * 0.55))
    return np.concatenate([np.stack([x, top], 1), np.stack([x[::-1], bot[::-1]], 1)[1:-1]])


def barrido(A, C, N, sec, mat, cerrado=False, escala=None, tapas=True, gira=0.0):
    """Barre una sección cerrada [(b, n), …] a lo largo de C con normal N."""
    T, NN, B = marcos(C, N, cerrado)
    if gira:
        c, s = np.cos(gira), np.sin(gira)
        NN, B = NN * c + B * s, B * c - NN * s
    sec = np.asarray(sec, float)
    e = np.ones(len(C)) if escala is None else np.asarray(escala, float)
    P = C[:, None] + B[:, None] * (sec[None, :, 0] * e[:, None])[..., None] + NN[:, None] * (sec[None, :, 1] * e[:, None])[..., None]
    if cerrado:
        P = P[:-1]
    # orientación: B × N = −T, así que una sección antihoraria en (B, N) da las caras hacia dentro si no se gira al revés
    area = 0.5 * np.sum(sec[:, 0] * np.roll(sec[:, 1], -1) - np.roll(sec[:, 0], -1) * sec[:, 1])
    A.rejilla(P, mat, cu=cerrado, cv=True, gira=area < 0)
    if tapas and not cerrado:
        for k, rev in ((0, area > 0), (-1, area < 0)):
            q = P[k]
            c = q.mean(axis=0)
            m = len(q)
            T_ = np.array([[i, (i + 1) % m, m] for i in range(m)])
            A.mete(np.vstack([q, c]), T=T_[:, ::-1] if not rev else T_, mat=mat)
    return P


def cinta(A, C, N, w, th=0.0016, mat='cincha', cerrado=False, borde=None):
    P = barrido(A, C, N, seccion_cinta(w, th), mat, cerrado=cerrado)
    if borde:  # pespunte a cada lado
        T, NN, B = marcos(C, N, cerrado)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        n = int(s[-1] / 0.0034)
        q = (np.arange(n) + 0.5) * s[-1] / n
        f = lambda X: np.stack([np.interp(q, s, X[:, k]) for k in range(3)], 1)
        for sg in (-1, 1):
            puntadas(A, f(C + B * sg * (w / 2 - borde) + NN * (th + 0.0001)), f(T), f(NN))
    return P


def circulo(r, seg=12, ry=None):
    t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    return np.stack([np.cos(t) * r, np.sin(t) * (ry or r)], 1)


def tubo(A, C, r, mat, seg=12, cerrado=False, N=None, trenza=0.0, escala=None):
    """Tubo (cordón, cable, antena). trenza: relieve de funda trenzada (m)."""
    if trenza:
        C = np.asarray(C, float)
        T, NN, B = marcos(C, N, cerrado)
        seg = max(seg, 16)
        t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        k = 2 * math.pi / (r * 2.4)
        R = r + trenza * (np.sin(s[:, None] * k + t[None] * 4) * np.sin(s[:, None] * k - t[None] * 4))
        P = C[:, None] + (B[:, None] * np.cos(t)[None, :, None] + NN[:, None] * np.sin(t)[None, :, None]) * R[..., None]
        if cerrado:
            P = P[:-1]
        A.rejilla(P, mat, cu=cerrado, cv=True)
        return
    barrido(A, C, N, circulo(r, seg), mat, cerrado=cerrado, escala=escala)


def ribete(A, C, D, w=0.009, th=0.0012, mat='cincha', cerrado=True, hilo=True, bulto=0.0022):
    """Cinta de ribete doblada sobre un canto: C = canto (n,3), D = dirección hacia fuera de la pieza (en el plano de la tela)."""
    T, DD, B = marcos(C, D, cerrado)
    t = np.linspace(-1, 1, 17)
    # U: abraza el canto; x = profundidad hacia dentro, z = grosor a cada lado
    ang = t * math.pi / 2
    x = np.where(np.abs(t) < 0.35, np.cos(np.abs(t) / 0.35 * math.pi / 2) * bulto, -(np.abs(t) - 0.35) / 0.65 * w)
    z = np.sign(t) * np.where(np.abs(t) < 0.35, np.sin(np.abs(t) / 0.35 * math.pi / 2), 1.0) * (th + bulto * 0.55)
    z = z * (1 - 0.35 * sstep(0.9, 1.0, np.abs(t)))
    P = C[:, None] + DD[:, None] * x[None, :, None] + B[:, None] * z[None, :, None]
    if cerrado:
        P = P[:-1]
    A.rejilla(P, mat, cu=cerrado, gira=True)
    if hilo:
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        n = int(s[-1] / 0.0034)
        q = (np.arange(n) + 0.5) * s[-1] / n
        f = lambda X: np.stack([np.interp(q, s, X[:, k]) for k in range(3)], 1)
        for sg in (-1, 1):
            puntadas(A, f(C - DD * (w * 0.72) + B * sg * (th + bulto * 0.55 + 0.0001)), f(T), f(B) * sg)


def contorno(S, ab, cerrado=True, paso=0.0025):
    """Contorno de una pieza de tela: camino 3D del borde, dirección hacia fuera y normal. ab: polígono (a, b) antihorario."""
    ab = np.asarray(ab, float)
    if cerrado:
        ab = np.vstack([ab, ab[:1]])
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ab, axis=0), axis=1))])
    n = max(8, int(L[-1] / paso))
    s = np.linspace(0, L[-1], n + 1)
    a, b = np.interp(s, L, ab[:, 0]), np.interp(s, L, ab[:, 1])
    P, N = S.ev(a, b)
    T = unit(np.roll(P[:-1], -1, 0) - np.roll(P[:-1], 1, 0)) if cerrado else unit(np.gradient(P, axis=0))
    if cerrado:
        T = np.vstack([T, T[:1]])
    return P, np.cross(T, N), N


# ------------------------------------------------------------------ superficie dura con bmesh
def bm_caja(sx, sy, sz, bisel=0.002, seg=3, afila=None):
    """Caja biselada centrada (x, y, z). afila = (kx, ky): escala de la cara +z."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = (1.0, 1.0) if afila is None or v.co.z < 0 else afila
        v.co = Vector((v.co.x * sx * k[0], v.co.y * sy * k[1], v.co.z * sz))
    if bisel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bisel, min(sx, sy, sz) * 0.45), segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


def bm_extruye(contorno2d, grosor, bisel=0.0008, seg=2, agujeros=(), bisel_abajo=True):
    """Extruye un contorno (x, y) en z de 0 a grosor, con bisel en los cantos de arriba (y de abajo)."""
    bm = bmesh.new()
    lazos_ = []
    for k, c in enumerate([contorno2d, *agujeros]):
        vs = [bm.verts.new((float(x), float(y), 0.0)) for x, y in c]
        es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
        lazos_.append(es)
    r = bmesh.ops.triangle_fill(bm, edges=[e for l in lazos_ for e in l], use_beauty=True, use_dissolve=False, normal=(0, 0, 1))
    caras = [f for f in bm.faces]
    for f in caras:
        if f.normal.z < 0:
            f.normal_flip()
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts, edges=bm.edges)
    caras = list(bm.faces)
    ex = bmesh.ops.extrude_face_region(bm, geom=caras)
    vs = [g for g in ex['geom'] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=vs, vec=(0, 0, grosor))
    bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if all(abs(v.co.z) < 1e-9 for v in f.verts) and f.normal.z > 0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bisel:
        es = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-7 and e.is_manifold and e.calc_face_angle(0) > 0.6
              and (bisel_abajo or e.verts[0].co.z > grosor * 0.5)]
        bmesh.ops.bevel(bm, geom=es, offset=bisel, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


def redondea(poli, r, n=5):
    """Redondea las esquinas de un polígono 2D (r = número o lista por vértice)."""
    P = np.asarray(poli, float)
    m = len(P)
    rs = np.broadcast_to(np.asarray(r, float), (m,))
    out = []
    for i in range(m):
        p, a, b = P[i], P[i - 1], P[(i + 1) % m]
        u, v = unit(a - p), unit(b - p)
        ang = math.acos(np.clip(u @ v, -1, 1))
        if rs[i] < 1e-6 or ang > 3.05:
            out.append(p)
            continue
        t = min(rs[i] / math.tan(ang / 2), 0.48 * np.linalg.norm(a - p), 0.48 * np.linalg.norm(b - p))
        rr = t * math.tan(ang / 2)
        c = p + unit(u + v) * (rr / math.sin(ang / 2))
        q0, q1 = p + u * t, p + v * t
        a0 = math.atan2(*(q0 - c)[::-1])
        a1 = math.atan2(*(q1 - c)[::-1])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            an = a0 + d * k / n
            out.append(c + rr * np.array([math.cos(an), math.sin(an)]))
    return np.array(out)


def bm_torno(perfil, seg=32):
    """Revolución de un perfil [(r, z), …] alrededor de z."""
    bm = bmesh.new()
    filas = []
    for r, z in perfil:
        if r < 1e-6:
            filas.append([bm.verts.new((0, 0, z))])
        else:
            filas.append([bm.verts.new((math.cos(2 * math.pi * k / seg) * r, math.sin(2 * math.pi * k / seg) * r, z)) for k in range(seg)])
    for f0, f1 in zip(filas[:-1], filas[1:]):
        for k in range(seg):
            k2 = (k + 1) % seg
            if len(f0) == 1 and len(f1) == 1:
                continue
            if len(f0) == 1:
                bm.faces.new((f0[0], f1[k2], f1[k]))
            elif len(f1) == 1:
                bm.faces.new((f0[k], f0[k2], f1[0]))
            else:
                bm.faces.new((f0[k], f0[k2], f1[k2], f1[k]))
    return bm


def mat4(o, x, y, z):
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = unit(x), unit(y), unit(z), o
    return M


def en_sup(S, a, b, h=0.0, giro=0.0):
    """Matriz 4x4 con x = a, y = b, z = normal de la superficie en (a, b), levantada h y girada `giro` rad."""
    P, T, B, N = (np.asarray(q).reshape(-1) for q in S.marco(np.float64(a), np.float64(b)))
    c, s = math.cos(giro), math.sin(giro)
    return mat4(P + N * h, T * c + B * s, B * c - T * s, N)


def tras(x=0, y=0, z=0):
    M = np.eye(4)
    M[:3, 3] = (x, y, z)
    return M


def rot(eje, grados):
    return np.array(Matrix.Rotation(math.radians(grados), 4, eje))


# ------------------------------------------------------------------ piezas pequeñas repetidas (en su propio marco: z = fuera)
def hebilla_rapida(w=0.025, mat='polimero'):
    """Hebilla de cierre rápido cerrada para cincha de ancho w. Eje de la cincha = y; mira a +z; apoyo en z = 0."""
    A = Alta()
    W = w + 0.010
    # hembra (arriba) y macho (abajo)
    hembra = redondea([(-W / 2, 0.0), (W / 2, 0.0), (W / 2 - .001, .021), (W / 2 - .004, .026), (-W / 2 + .004, .026), (-W / 2 + .001, .021)], .0025)
    ven = [redondea([(s * (W / 2 - .0005), .004), (s * (W / 2 - .0055), .0055), (s * (W / 2 - .0055), .0145), (s * (W / 2 - .0005), .016)][::s], .0012) for s in (1, -1)]
    bm = bm_extruye(hembra, 0.0072, 0.0012, 3)
    A.bm(bm, mat)
    for v in ven:   # ventanas laterales por donde asoman las pestañas (hundidas en oscuro)
        A.bm(bm_extruye(v * [1, 1], 0.0076, 0.0006, 1), 'goma')
    A.bm(bm_extruye(redondea([(-w / 2 + .003, .006), (w / 2 - .003, .006), (w / 2 - .005, .019), (-w / 2 + .005, .019)], .002), 0.0081, 0.0007, 2), mat)
    for y in (0.0215, 0.0235):
        A.bm(bm_caja(W * .7, .0009, .0009, .0003, 1), mat, tras(0, y, .0074))
    macho = redondea([(-W / 2 + .001, -.017), (W / 2 - .001, -.017), (W / 2 - .0005, -.0012), (-W / 2 + .0005, -.0012)], .002)
    hueco = [redondea([(-w / 2, -.0135), (w / 2, -.0135), (w / 2, -.0105), (-w / 2, -.0105)][::-1], .0008)]
    A.bm(bm_extruye(macho, 0.0062, 0.0011, 3, agujeros=hueco), mat)
    A.bm(bm_caja(w, .0022, .0022, .0009, 2), mat, tras(0, -.0088, .0066))
    return A


def pasador(w=0.025, mat='polimero'):
    """Pasador de tres barras (tri-glide)."""
    A = Alta()
    W = w + .007
    ext = redondea([(-W / 2, -.0095), (W / 2, -.0095), (W / 2, .0095), (-W / 2, .0095)], .003)
    hs = [redondea([(-w / 2, y0), (w / 2, y0), (w / 2, y1), (-w / 2, y1)][::-1], .001) for y0, y1 in ((-.0068, -.002), (.002, .0068))]
    A.bm(bm_extruye(ext, .0034, .0009, 2, agujeros=hs), mat)
    return A


def anilla_d(w=0.025, r=0.0019, mat='metal'):
    A = Alta()
    P = [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, -.006, 0), (w * .32, -.0155, 0), (0, -.0185, 0), (-w * .32, -.0155, 0), (-w / 2, -.006, 0)]
    tubo(A, camino(P, .0012, cerrado=True, suav=3), r, mat, seg=12, cerrado=True, N=(0, 0, 1))
    return A


def broche(r=0.0062, mat='metal'):
    A = Alta()
    A.bm(bm_torno([(0, .0030), (r * .45, .0030), (r * .62, .0024), (r * .74, .0024), (r * .9, .0018), (r, .0009), (r, 0)][::-1], 28), mat)
    return A


def remache(r=0.0035, mat='metal'):
    A = Alta()
    A.bm(bm_torno([(0, .0016), (r * .5, .0015), (r * .85, .0010), (r, .0002), (r, -.0005)][::-1], 20), mat)
    return A


def tornillo(r=0.0036, mat='metal'):
    A = Alta()
    A.bm(bm_torno([(r, -.0005), (r, .0011), (r * .86, .0017), (r * .5, .0017), (r * .48, .0006), (0, .0005)], 24), mat)
    return A


def bloqueador(mat='polimero'):
    """Tanca de cordón (barrilete), eje y."""
    A = Alta()
    A.bm(bm_torno([(0, -.009), (.0045, -.009), (.0056, -.0078), (.0056, .0045), (.0045, .0056), (.0036, .0056), (.0036, .0095), (.003, .0102), (0, .0102)], 20), mat, rot('X', -90))
    return A


def cremallera(A, S, a0, a1, b, mat_cinta='cincha', w=0.026, tirador=True, lado=1, base=0.0004, vertical=False):
    """Cremallera de bobina a lo largo de a (o de b si vertical), con cinta, dientes, cursor y tirador de cordón."""
    if vertical:
        S0 = S
        S = Sup(lambda a, c: S0.fn(-c, a), eps=S0.eps)      # gira los ejes: (a', b') → (−b', a')
        b = -b
    capa(A, S, lineas(a0, a1, .006, .001, 2), b + np.array([-w / 2, -w / 2 + .0006, -.006, -.0045, .0045, .006, w / 2 - .0006, w / 2]), .0011, mat_cinta, r=.0008, base=base)
    n = int((a1 - a0) / .0021)
    t = a0 + (np.arange(n) + .5) * (a1 - a0) / n
    P, T, B, N = S.marco(t, np.full(n, b))
    sg = np.where(np.arange(n) % 2 == 0, 1, -1)[:, None]
    puntadas(A, P + N * (base + .0013) + B * sg * .0011, B, N, largo=.0042, r=.00085, mat='polimero')
    for s in (-1, 1):
        costura(A, S, [(a0 + .002, b + s * .0075), (a1 - .002, b + s * .0075)], alto=base + .0011)
    if tirador:
        at = a1 - .02 if lado > 0 else a0 + .02
        M = en_sup(S, at, b, base + .0012)
        A.bm(bm_extruye(redondea([(-.0065, -.0042), (.0065, -.0030), (.0065, .0030), (-.0065, .0042)], .0015), .0042, .001, 2), 'metal', M)
        P0 = (M @ np.array([.006, 0, .0042, 1]))[:3]
        x, y, z = M[:3, 0], M[:3, 1], M[:3, 2]
        g = -y if not vertical else -x
        C = camino([P0, P0 + x * .006 + z * .001 + g * .004, P0 + x * .007 + g * .016 + z * -.001, P0 + x * .006 + g * .030 - z * .0015], .0012)
        tubo(A, C, .0014, 'cordon', seg=16, trenza=.00018)
        A.bm(bm_caja(.0055, .016, .0045, .0018, 3), 'goma', mat4(C[-1] + g * .006, np.cross(g, z), g, z))


# ------------------------------------------------------------------ simulación de tela
def sim_tela(V, Q, fijo=None, encoge=None, k_enc=0.06, presion=0.0, frames=30, gravedad=0.0, masa=0.25, tens=18, cort=10, flex=0.6,
             amort=6, colision=(), autocol=False, calidad=5, dist=0.0015, mueve=None, reposo_enc=0.0):
    """Tela de Blender sobre una malla de cuadros. fijo/encoge: pesos 0..1 por vértice. mueve(f) → (idx, posiciones) para
    llevar los vértices fijos fotograma a fotograma. Devuelve los vértices simulados."""
    sc = bpy.context.scene
    V = np.asarray(V, float)
    me = bpy.data.meshes.new('_tela')
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in q) for q in Q])
    ob = bpy.data.objects.new('_tela', me)
    sc.collection.objects.link(ob)
    for nom, w in (('fijo', fijo), ('enc', encoge)):
        if w is None:
            continue
        g = ob.vertex_groups.new(name=nom)
        w = np.clip(np.asarray(w, float), 0, 1)
        qz = np.round(w * 64).astype(int)
        for val in np.unique(qz):
            if val > 0:
                g.add(np.nonzero(qz == val)[0].tolist(), val / 64.0, 'REPLACE')
    if mueve is not None:
        ob.shape_key_add(name='base')
        k1 = ob.shape_key_add(name='fin')
        d = V.copy()
        idx, pos = mueve
        d[idx] = pos
        k1.data.foreach_set('co', d.astype(np.float32).ravel())
        k1.value = 0
        k1.keyframe_insert('value', frame=1)
        k1.value = 1
        k1.keyframe_insert('value', frame=int(frames * 0.75))
    m = ob.modifiers.new('tela', 'CLOTH')
    s = m.settings
    s.quality = calidad
    s.mass = masa
    s.air_damping = 2.0
    s.tension_stiffness = s.compression_stiffness = tens
    s.shear_stiffness = cort
    s.bending_model = 'ANGULAR'
    s.bending_stiffness = flex
    s.tension_damping = s.compression_damping = s.shear_damping = amort
    s.bending_damping = 0.6
    s.effector_weights.gravity = gravedad
    if fijo is not None:
        s.vertex_group_mass = 'fijo'
        s.pin_stiffness = 1.0
    if encoge is not None:
        s.vertex_group_shrink = 'enc'
        s.shrink_min = reposo_enc
        s.shrink_max = k_enc
    elif reposo_enc:
        s.shrink_min = s.shrink_max = reposo_enc
    if presion:
        s.use_pressure = True
        s.uniform_pressure_force = presion
    c = m.collision_settings
    c.collision_quality = 3
    c.distance_min = dist
    c.use_collision = bool(colision)
    c.use_self_collision = autocol
    c.self_distance_min = dist
    for o in colision:
        if 'col' not in o.modifiers:
            o.modifiers.new('col', 'COLLISION')
        o.collision.thickness_outer = dist
        o.collision.cloth_friction = 8
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m2 = ev.to_mesh()
    R = np.empty(len(V) * 3)
    m2.vertices.foreach_get('co', R)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    sc.frame_set(1)
    R = R.reshape(-1, 3)
    if not np.isfinite(R).all():
        print('AVISO: simulación de tela inestable; se usa la forma de reposo')
        return V
    return R


class CajaTela:
    """Caja de tela (bolsa): rejillas de cuadros para delante, lados, arriba, abajo y espalda, soldadas, que se puede inflar.
    Marco local: x = ancho (centrado), y = alto (0 abajo), z = fondo (0 = espalda, contra el chaleco)."""

    def __init__(self, w, h, d, paso=0.003, rc=0.010, panza=0.0, estrecha=0.0):
        self.w, self.h, self.d, self.rc = w, h, d, rc
        # contorno en U de la sección horizontal: espalda izq → lado → delante → lado → espalda der (con esquinas redondas)
        poli = redondea([(-w / 2, 0), (-w / 2, d), (w / 2, d), (w / 2, 0)], [0, rc, rc, 0], n=8)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(poli, axis=0), axis=1))])
        sl = (d - rc) + math.pi / 4 * rc                    # medio arco: ahí acaba el lado y empieza el frente
        nl, nf = max(5, int(sl / paso) + 1), max(9, int((L[-1] - 2 * sl) / paso) // 2 * 2 + 1)
        s = np.concatenate([np.linspace(0, sl, nl)[:-1], np.linspace(sl, L[-1] - sl, nf), np.linspace(L[-1] - sl, L[-1], nl)[1:]])
        nu = len(s)
        U = np.stack([np.interp(s, L, poli[:, 0]), np.interp(s, L, poli[:, 1])], 1)
        nv = int(h / paso) + 1
        y = np.linspace(0, h, nv)
        self.s, self.y, self.L = s, y, L[-1]
        ky = 1 - estrecha * (1 - y / h)
        cara = np.zeros((nu, nv, 3))
        cara[..., 0] = U[:, 0:1] * ky[None]
        cara[..., 1] = y[None]
        cara[..., 2] = U[:, 1:2] * (1 - 0.6 * estrecha * (1 - y / h))[None]
        V = [cara.reshape(-1, 3)]
        self.idx = np.arange(nu * nv).reshape(nu, nv)
        n = nu * nv
        Q = []
        I, J = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing='ij')
        # el recorrido va de -w/2 a +w/2 pasando por delante: du × dv apunta hacia fuera (la presión empuja hacia fuera)
        q = np.stack([self.idx[I, J], self.idx[I + 1, J], self.idx[I + 1, J + 1], self.idx[I, J + 1]], -1).reshape(-1, 4)
        Q.append(q)
        # tapas: parche de Coons (ancho nf × fondo nl) entre los lados, el frente y la línea de la espalda
        self.tapas = {}
        for nom, j, up in (('abajo', 0, False), ('arriba', nv - 1, True)):
            G = np.zeros((nf, nl), dtype=np.int64)
            G[0] = self.idx[:nl, j]
            G[-1] = self.idx[::-1, j][:nl]
            G[:, -1] = self.idx[nl - 1:nl - 1 + nf, j]
            c = cara[:, j]
            izq, der, fre = c[:nl], c[::-1][:nl], c[nl - 1:nl - 1 + nf]
            u, v = np.linspace(0, 1, nf)[:, None, None], np.linspace(0, 1, nl)[None, :, None]
            esp = izq[0] * (1 - u[:, 0]) + der[0] * u[:, 0]
            P = (izq[None] * (1 - u) + der[None] * u + esp[:, None] * (1 - v) + fre[:, None] * v
                 - (izq[0] * (1 - u) * (1 - v) + der[0] * u * (1 - v) + izq[-1] * (1 - u) * v + der[-1] * u * v))
            nn = (nf - 2) * (nl - 1)
            G[1:-1, :-1] = n + np.arange(nn).reshape(nf - 2, nl - 1)
            V.append(P[1:-1, :-1].reshape(-1, 3))
            n += nn
            self.tapas[nom] = G
            I, K = np.meshgrid(np.arange(nf - 1), np.arange(nl - 1), indexing='ij')
            q = np.stack([G[I, K], G[I + 1, K], G[I + 1, K + 1], G[I, K + 1]], -1).reshape(-1, 4)   # x × z = −y: hacia abajo
            Q.append(q if not up else q[:, ::-1])
        self.V = np.concatenate(V)
        self.Q = np.concatenate(Q)
        self.Qsim = self.Q
        self.n = n

    def infla(self, presion=4.0, encoge=0.07, frames=26, flex=1.2, tens=25, semilla=0, arrugas=0.0, rigidez=0.35):
        """Presión + costuras encogidas en los cantos: panza y fruncido como una bolsa llena y cosida."""
        w, h, d = self.w, self.h, self.d
        x, y, z = self.V.T
        dc = np.minimum.reduce([np.hypot(np.minimum(np.abs(np.abs(x) - w / 2), 1), np.abs(z - d)), np.abs(y) + np.minimum(np.abs(z - d), np.abs(np.abs(x) - w / 2)),
                                np.abs(y - h) + np.minimum(np.abs(z - d), np.abs(np.abs(x) - w / 2))])
        enc = np.exp(-(dc / 0.007) ** 2)
        # la espalda va clavada; cantos y paños tiran flojo hacia su forma (forro de espuma): panza sin perder la caja
        fijo = np.where(z < 0.0012, 1.0, np.maximum(rigidez * np.exp(-(dc / 0.010) ** 2), rigidez * 0.12))
        V0 = self.V.copy()
        if arrugas:
            V0[:, 2] += arrugas * fbm(x * 45, y * 45, 0, seed=semilla) * (z > d * .5)
        self.R = sim_tela(V0, self.Qsim, fijo=fijo, encoge=enc, k_enc=encoge, presion=presion, frames=frames, flex=flex, tens=tens)
        return self.R

    def frente(self):
        """Superficie del recorrido lateral-frente-lateral: a = 0 en el centro del frente (hacia +x), b = altura."""
        P = self.R[self.idx]
        return SupRej(P, su=self.s - self.L / 2, sv=self.y)

    def tapa(self, nom='arriba'):
        """Superficie de la tapa, normal hacia fuera: a = ancho (arriba: x = −a; abajo: x = a), b = 0 (espalda) … d (frente)."""
        P = self.R[self.tapas[nom]]                     # (ancho, fondo)
        if nom == 'arriba':
            P = P[::-1]
        m = P.shape[0]
        return SupRej(P, su=np.linspace(-self.w / 2, self.w / 2, m),
                      sv=np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[m // 2], axis=0), axis=1))]))


# ------------------------------------------------------------------ malla del juego
class Baja:
    """Malla del juego: trozos con UV en metros. Cada trozo es una carta (isla) o malla suelta que se despliega sola."""

    def __init__(self):
        self.t = []          # dict(V, F, U|None, dens)

    def rejilla(self, P, ua, ub, gira=False, cu=False, dens=1.0, cv=False):
        P = np.asarray(P, float)
        nu, nv = P.shape[:2]
        F, U = [], []
        ua, ub = np.asarray(ua, float), np.asarray(ub, float)
        for i in range(nu if cu else nu - 1):
            for j in range(nv if cv else nv - 1):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                f = [(a % nu) * nv + (b % nv) for a, b in q]
                u = [(ua[a], ub[b]) for a, b in q]
                if gira:
                    f, u = f[::-1], u[::-1]
                F.append(f)
                U.append(u)
        self.t.append(dict(V=P.reshape(-1, 3), F=F, U=U, dens=dens))

    def sup(self, S, a, b, h=0.0, dens=1.0, gira=False, falda=0.0):
        """Muestrea S en las líneas a × b a altura h (número o función). falda > 0: añade un borde que baja hasta S."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        AA, BB = np.meshgrid(a, b, indexing='ij')
        P, N = S.ev(AA, BB)
        H = h(AA, BB) if callable(h) else np.full(AA.shape, float(h))
        G = P + N * H[..., None]
        if falda:
            G0 = P + N * (np.zeros_like(H) - 0.0005)[..., None]
            G = np.pad(G, ((1, 1), (1, 1), (0, 0)), mode='edge')
            Gb = np.pad(G0, ((1, 1), (1, 1), (0, 0)), mode='edge')
            G[0], G[-1], G[:, 0], G[:, -1] = Gb[0], Gb[-1], Gb[:, 0], Gb[:, -1]
            a = np.concatenate([[a[0] - falda], a, [a[-1] + falda]])
            b = np.concatenate([[b[0] - falda], b, [b[-1] + falda]])
        self.rejilla(G, a, b, gira=gira, dens=dens)

    def tapa_caja(self, S, a, b, h, dens=1.0):
        """Tapa de una CajaTela: rejilla levantada h con el borde (lados y frente) sacado h y un faldón que baja 3h: sin rendijas."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        AA, BB = np.meshgrid(a, b, indexing='ij')
        P, T, B, N = S.marco(AA, BB)
        G = P + N * h
        G[0] -= T[0] * h
        G[-1] += T[-1] * h
        G[:, -1] += B[:, -1] * h
        E = np.pad(G, ((1, 1), (0, 1), (0, 0)), mode='edge')
        NN = np.pad(N, ((1, 1), (0, 1), (0, 0)), mode='edge')
        for sl in ((0,), (-1,), (slice(None), -1)):
            E[sl] = E[sl] - NN[sl] * 3 * h
        self.rejilla(E, np.concatenate([[a[0] - 3 * h], a, [a[-1] + 3 * h]]), np.concatenate([b, [b[-1] + 3 * h]]), dens=dens)

    def malla(self, V, F, dens=1.0):
        """Malla suelta (se despliega sola con smart project)."""
        self.t.append(dict(V=np.asarray(V, float), F=[list(map(int, f)) for f in F], U=None, dens=dens))

    def bm(self, bm, M=None, dens=1.0, quita=None):
        bm.verts.index_update()
        V = np.array([v.co[:] for v in bm.verts], float).reshape(-1, 3)
        F = [[v.index for v in f.verts] for f in bm.faces if not (quita and quita(f))]
        if M is not None:
            M = np.asarray(M, float)
            V = V @ M[:3, :3].T + M[:3, 3]
            if np.linalg.det(M[:3, :3]) < 0:
                F = [f[::-1] for f in F]
        bm.free()
        used = sorted({i for f in F for i in f})
        mp = {i: k for k, i in enumerate(used)}
        self.malla(V[used], [[mp[i] for i in f] for f in F], dens)

    def tubo(self, C, r, seg=6, N=None, dens=1.0, cerrado=False, tapas=False, ry=None, escala=None):
        """Tubo de baja con UV (largo × perímetro)."""
        T, NN, B = marcos(C, N, cerrado)
        sec = circulo(r, seg, ry)
        e = np.ones(len(C)) if escala is None else np.asarray(escala, float)
        P = C[:, None] + B[:, None] * (sec[None, :, 0] * e[:, None])[..., None] + NN[:, None] * (sec[None, :, 1] * e[:, None])[..., None]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        per = np.linspace(0, 2 * math.pi * r, seg + 1)
        if cerrado:
            P = P[:-1]
        self.rejilla(P, s, per, cu=cerrado, cv=True, dens=dens)
        if tapas and not cerrado:
            for k, rev in ((0, True), (-1, False)):
                q = P[k]
                f = list(range(seg))
                self.t.append(dict(V=q, F=[f if rev else f[::-1]], U=[[tuple(sec[i]) for i in (f if rev else f[::-1])]], dens=dens * .7))

    def cinta(self, C, N, w, th, dens=1.0, cerrado=False, dorso=False, abre=0.0):
        """Cinta de baja: cara de fuera con los dos cantos (una sola carta); dorso opcional."""
        T, NN, B = marcos(C, N, cerrado)
        sec = np.array([(-w / 2, 0), (-w / 2, th), (w / 2, th), (w / 2, 0)])
        P = C[:, None] + B[:, None] * sec[None, :, 0:1] + NN[:, None] * sec[None, :, 1:2]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        ub = np.array([-w / 2 - th, -w / 2, w / 2, w / 2 + th])
        if cerrado:
            P = P[:-1]
        self.rejilla(P, s, ub, gira=True, cu=cerrado, dens=dens)
        if dorso:
            self.rejilla(P[:, [3, 0]], s, np.array([-w / 2, w / 2]), gira=True, cu=cerrado, dens=dens * .5)

    def une(self, o, M=None, dens=None):
        for t in o.t:
            V = t['V']
            F, U = t['F'], t['U']
            if M is not None:
                M = np.asarray(M, float)
                V = V @ M[:3, :3].T + M[:3, 3]
                if np.linalg.det(M[:3, :3]) < 0:
                    F = [f[::-1] for f in F]
                    U = [u[::-1] for u in U] if U is not None else None
            self.t.append(dict(V=V, F=F, U=U, dens=t['dens'] * (dens or 1.0)))

    def ntri(self):
        return sum(len(f) - 2 for t in self.t for f in t['F'])


class Comp:
    """Componente: su malla alta, su malla baja (LOD0/1/2) y dónde se coloca. inst = [(pieza, matriz 4x4, pesos)].
    pesos: ('hueso', {hueso: w}) rígido · ('piel', rigidez) copiados del uniforme · función(co) → {hueso: array}."""

    def __init__(self, nombre, alta, baja, inst, lod1=0.35, lod2=0.12, jaula=0.004, dens=1.0):
        self.nombre, self.alta, self.inst = nombre, alta, inst
        self.baja = baja if isinstance(baja, dict) else {0: baja}
        self.lod = {1: lod1, 2: lod2}
        self.jaula = jaula
        self.dens = dens


# ------------------------------------------------------------------ cuerpo: contorno liso del tronco
def despeja(mallas, eje, puntos, margen=.0022, radio=.013, pasadas=4, tope=.022):
    """Aparta la tela de lo que hay debajo: donde un punto del cuerpo queda a menos de `margen` de la tela (o fuera), la empuja hacia
    fuera con una campana de `radio`. mallas = [(V, caras)], se corrigen todas con el mismo campo; eje(puntos) → centros (n,3)."""
    Q = np.asarray(puntos, float)
    Q = Q[np.unique(np.round(Q / .0025).astype(np.int64), axis=0, return_index=True)[1]]
    D = unit(Q - eje(Q))
    out = [np.array(V, float) for V, _ in mallas]
    total = 0
    for _ in range(pasadas):
        emp = []
        for V, (_, F) in zip(out, mallas):
            t = BVHTree.FromPolygons(V.tolist(), [tuple(map(int, f)) for f in F])
            for q, d in zip(Q, D):
                h = t.ray_cast(Vector(q - d * .030), Vector(d), .030 + margen)
                if h[0] is not None and margen + .030 - h[3] > 2e-4:
                    emp.append((*h[0], *d, min(margen + .030 - h[3], tope)))
        if not emp:
            break
        total += len(emp)
        print('     despeja', len(emp), 'máx mm', round(max(x[6] for x in emp) * 1000, 1), flush=True)
        E = np.array(emp)
        E = E[np.argsort(-E[:, 6])]
        E = E[np.sort(np.unique(np.round(E[:, :3] / .004).astype(np.int64), axis=0, return_index=True)[1])]      # el mayor de cada 4 mm
        for V in out:
            cerca = np.nonzero(((V > E[:, :3].min(0) - 2 * radio) & (V < E[:, :3].max(0) + 2 * radio)).all(1))[0]
            for k in range(0, len(cerca), 4000):
                i = cerca[k:k + 4000]
                w = E[None, :, 6] * sstep(radio * 2, radio * .8, np.linalg.norm(V[i][:, None] - E[None, :, :3], axis=2))
                m = w.argmax(1)
                V[i] += E[m, 3:6] * w[np.arange(len(i)), m][:, None]
    return out, total


def ajusta(A, B, eje, puntos, **k):
    """despeja() sobre una pieza entera: su malla alta (Alta) y su malla de juego (Baja) a la vez."""
    nA, nB = [len(v) for v in A.V], [len(t['V']) for t in B.t]
    oB = np.cumsum([0] + nB)
    FB = [[i + o for i in f] for t, o in zip(B.t, oB) for f in t['F']]
    (VA, VB), n = despeja([(np.concatenate(A.V), [f for q in A.Q + A.T for f in q]), (np.concatenate([np.asarray(t['V'], float) for t in B.t]), FB)], eje, puntos, **k)
    A.V = np.split(VA, np.cumsum(nA)[:-1])
    for t, v in zip(B.t, np.split(VB, np.cumsum(nB)[:-1])):
        t['V'] = v
    return n


def eje_recto(p0, ax):
    p0, ax = np.asarray(p0, float), unit(ax)
    return lambda Q: p0 + ((Q - p0) @ ax)[:, None] * ax


class Tronco:
    """Funciones del cuerpo para apoyar el equipo: contorno convexo del tronco por alturas (sin brazos)."""

    def __init__(self, V, z0=0.93, z1=1.50, dz=0.01, nth=144, cy=lambda z: -0.02):
        self.z = np.arange(z0, z1 + 1e-6, dz)
        self.th = np.linspace(-math.pi, math.pi, nth, endpoint=False)       # 0 = delante (−Y), + hacia +X
        self.cy = cy
        R = np.zeros((nth, len(self.z)))
        D = np.stack([np.sin(self.th), -np.cos(self.th)], 1)
        for j, z in enumerate(self.z):
            q = V[np.abs(V[:, 2] - z) < 0.013]
            p = q[:, :2] - np.array([0, cy(z)])
            if len(p) < 6:
                R[:, j] = R[:, j - 1]
                continue
            sop = (p @ D.T).max(axis=0)                 # función soporte
            # radio de la envolvente convexa: r(θ) = min_φ h(φ)/cos(θ−φ)
            d = self.th[:, None] - self.th[None]
            c = np.cos(d)
            r = np.where(c > 0.05, sop[None] / np.maximum(c, 0.05), 9.0).min(axis=1)
            R[:, j] = r
        self.R = suaviza(R, 3, cu=True)

    def punto(self, th, z, h=0.0):
        th, z = np.broadcast_arrays(np.asarray(th, float), np.asarray(z, float))
        n = len(self.th)
        i = (th + math.pi) / (2 * math.pi) * n
        i0 = np.floor(i).astype(int)
        fi = i - i0
        j = np.clip((z - self.z[0]) / (self.z[1] - self.z[0]), 0, len(self.z) - 1.001)
        j0 = np.floor(j).astype(int)
        fj = j - j0
        g = lambda a, b: self.R[a % n, b]
        r = (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj + h
        return np.stack([np.sin(th) * r, self.cy(z) - np.cos(th) * r, z], -1)

    def anillo(self, z, h=0.0, n=360):
        """Polilínea cerrada (n, 3) del contorno a la altura z (número o función de θ)."""
        th = np.linspace(-math.pi, math.pi, n, endpoint=False)
        return self.punto(th, z(th) if callable(z) else z, h)


def goma2d(puntos):
    """Envolvente convexa 2D (antihoraria)."""
    P = np.unique(np.round(np.asarray(puntos, float), 6), axis=0)
    P = P[np.lexsort((P[:, 1], P[:, 0]))]

    def media(Q):
        h = []
        for p in Q:
            while len(h) >= 2 and ((h[-1] - h[-2])[0] * (p - h[-2])[1] - (h[-1] - h[-2])[1] * (p - h[-2])[0]) <= 0:
                h.pop()
            h.append(p)
        return h
    a, b = media(P), media(P[::-1])
    return np.array(a[:-1] + b[:-1])


# ------------------------------------------------------------------ vista de control
def escena_vista(muestras=32, res=(1100, 1100), cpu=None):
    import char_lib as CL
    CL.setup_render(muestras, res)
    CL.studio(sun_energy=3.0, sun_rot=(50, 0, 32), sky=(0.55, 0.6, 0.68), sky_strength=0.9, floor=False)
    return bpy.context.scene


def foto(ruta, loc, tgt, lens=60):
    import char_lib as CL
    c = bpy.context.scene.camera
    if c is None:
        c = CL.camera(loc, tgt, lens)
    CL.aim(c, loc, tgt, lens)
    CL.render(ruta)
