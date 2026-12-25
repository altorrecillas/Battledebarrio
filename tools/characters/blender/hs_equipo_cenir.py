# Battle de Barrio - equipo táctico: ceñir en movimiento. El brazalete y las rodilleras (cazoleta y cintas) van sobre una tela que cambia de forma al
# flexionar; aquí se calcula, con posturas reales del motor de movimiento, cuánto tiene que moverse cada vértice (_DELTA) y con qué articulación (_FLEX,
# misma convención que src/ai/character/telaMaterial.js) para que sigan apoyados en la manga y en la pernera. No cambia la forma de reposo, ni las UV:
# no obliga a rehacer el horneado.
#
#   blender -b --factory-startup -P tools/characters/blender/hs_equipo_cenir.py -- --trabajo DIR/obra --cuerpo geo3.blend [--posturas posturas.json]
#   (hs_equipo.py --etapa geo lo llama solo al final si encuentra las posturas)
#
# posturas.json: {postura: {hueso: matriz 4x4 por columnas, global·reposo⁻¹, ejes glTF}} (lab/posturas.mjs, 172 posturas de base8.bdm).
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

AQUI = os.path.dirname(os.path.abspath(__file__))
POSTURAS = os.path.join(AQUI, '..', '_cache', 'equipo', 'posturas.json')
K = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]])          # Blender (z arriba) → glTF (y arriba)
sstep = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _attr(me, n):
    if n not in me.attributes:
        return None
    a = me.attributes[n]
    c = {'FLOAT_COLOR': 'color', 'FLOAT_VECTOR': 'vector', 'FLOAT': 'value', 'QUATERNION': 'value'}[a.data_type]
    q = np.zeros(len(me.vertices) * 4)
    a.data.foreach_get(c, q)
    return q.reshape(-1, 4)


class Muneco:
    """Esqueleto y tela en ejes glTF, con la misma cuenta que el motor: huesos auxiliares, grado de flexión y piel lineal."""

    def __init__(self, arm, outfit, angulos):
        self.h = [b.name for b in arm.data.bones]
        self.i = {n: k for k, n in enumerate(self.h)}
        self.rep = {b.name: K @ np.array(b.matrix_local) for b in arm.data.bones}
        self.pa = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
        self.ang = angulos
        self.tela = self.malla(outfit)

    def malla(self, o):
        me = o.data
        P = np.zeros(len(me.vertices) * 3)
        me.vertices.foreach_get('co', P)
        P = P.reshape(-1, 3) @ K[:3, :3].T
        W = np.zeros((len(P), len(self.h)))
        g = {x.index: self.i[x.name] for x in o.vertex_groups if x.name in self.i}
        for v in me.vertices:
            for x in v.groups:
                if x.group in g:
                    W[v.index, g[x.group]] += x.weight
        corte = np.sort(W, axis=1)[:, -4][:, None]
        W = np.where(W < corte, 0, W)
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        F = []
        for p in me.polygons:
            f = list(p.vertices)
            F += [[f[0], f[k], f[k + 1]] for k in range(1, len(f) - 1)]
        d, f = _attr(me, '_DELTA'), _attr(me, '_FLEX')
        z = np.zeros((len(P), 4))
        return dict(P=P, W=W, F=np.array(F), d=(z if d is None else d)[:, :3], f=z if f is None else f)

    def huesos(self, D0):
        """delta global por hueso: los de la postura, los auxiliares (huesosAux.js) y los que faltan, con su padre."""
        T = lambda p: np.block([[np.eye(3), np.asarray(p)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]])

        def R4(q):
            m = np.eye(4)
            m[:3, :3] = np.array(q.to_matrix())
            return m
        D = {k: np.array(v).reshape(4, 4).T for k, v in D0.items()}

        def rel(b):
            p = self.pa[b]
            while p not in D:
                p = self.pa[p]
            R = np.linalg.inv(D[p]) @ D[b]
            return D[p], Matrix(R[:3, :3].tolist()).to_quaternion(), self.rep[b][:3, 3]
        for l in 'lr':
            for n, s in (('shoulder', 'upperarm'), ('elbow', 'lowerarm'), ('hip', 'thigh'), ('knee', 'calf')):
                P, q, h = rel(f'{s}_{l}')
                D[f'corr_{n}_{l}'] = P @ T(h) @ R4(Quaternion().slerp(q, .5)) @ T(-h)
            for n, s, k in (('upperarm_twist_01', 'upperarm', -.5), ('thigh_twist_01', 'thigh', -.5), ('lowerarm_twist_01', 'hand', 1 / 3), ('lowerarm_twist_02', 'hand', 2 / 3)):
                P, q, h = rel(f'{s}_{l}')
                b = self.rep[n.rsplit('_twist', 1)[0] + '_' + l]
                ax = unit(b[:3, 1])
                w = 2 * math.atan2(float(np.dot(ax, [q.x, q.y, q.z])), q.w)
                w = math.atan2(math.sin(w), math.cos(w)) * k
                D[f'{n}_{l}'] = D[n.rsplit('_twist', 1)[0] + '_' + l] @ T(b[:3, 3]) @ R4(Quaternion(Vector(ax), w)) @ T(-b[:3, 3])
        M = []
        for h in self.h:
            q = h
            while q is not None and q not in D:
                q = self.pa[q]
            M.append(D[q] if q is not None else np.eye(4))
        return D, np.array(M)

    def flexion(self, D):
        """8 grados de flexión: [hombro_i, codo_i, hombro_d, codo_d, cadera_i, rodilla_i, cadera_d, rodilla_d]."""
        g = lambda n: (D[n] @ self.rep[n])[:3, 3]

        def an(a, b, c, d):
            x, y = g(b) - g(a), g(d) - g(c)
            return math.acos(np.clip(x @ y / np.linalg.norm(x) / np.linalg.norm(y), -1, 1))
        a = []
        for s in 'lr':
            a += [an('spine_03', 'pelvis', 'upperarm_' + s, 'lowerarm_' + s), an('upperarm_' + s, 'lowerarm_' + s, 'lowerarm_' + s, 'hand_' + s)]
        for s in 'lr':
            a += [an('spine_01', 'pelvis', 'thigh_' + s, 'calf_' + s), an('thigh_' + s, 'calf_' + s, 'calf_' + s, 'foot_' + s)]
        k = np.array([min(max((x - q[0]) / (q[1] - q[0]), 0), 1.15) for x, q in zip(a, self.ang)])

        def delante(alto, ancho, b, c, g0, g1):
            f = np.cross(g(ancho + 'l') - g(ancho + 'r'), g(alto) - g('pelvis'))
            v = g(c) - g(b)
            t = np.clip((f @ v / np.linalg.norm(f) / np.linalg.norm(v) - g0) / (g1 - g0), 0, 1)
            return t * t * (3 - 2 * t)
        for j, s in enumerate('lr'):
            k[2 * j] *= delante('spine_03', 'upperarm_', 'upperarm_' + s, 'lowerarm_' + s, 0, .4)
            k[4 + 2 * j] *= delante('spine_01', 'thigh_', 'thigh_' + s, 'calf_' + s, -.05, .4)
        return k

    @staticmethod
    def grado(f, k):
        return np.maximum(f, 0) @ k[:4] + np.maximum(-f, 0) @ k[4:]

    @staticmethod
    def mezcla(W, M):
        return np.einsum('ni,ijk->njk', W, M)

    def posa(self, m, M, k):
        P = m['P'] + m['d'] * self.grado(m['f'], k)[:, None]
        X = self.mezcla(m['W'], M)
        return np.einsum('njk,nk->nj', X[:, :3, :3], P) + X[:, :3, 3]


def _fuera(t, p0, ax, Q, ancho, desde=.012, hasta=.16):
    """Radio de la capa más de fuera de la tela, visto desde el eje (p0, ax) hacia cada punto Q y un poco alrededor (ancho = a lo largo del eje).
    nan = no hay tela."""
    s = (Q - p0) @ ax
    c = p0 + s[:, None] * ax
    d = Q - c
    r = np.linalg.norm(d, axis=1)
    d = d / np.maximum(r, 1e-9)[:, None]
    lat = np.cross(ax, d)
    R = np.full(len(Q), np.nan)
    for i in range(len(Q)):
        for da, ds in [(0, x) for x in ancho] + [(.045, 0), (-.045, 0), (.09, 0), (-.09, 0)]:
            v = d[i] + lat[i] * da
            v = v / np.linalg.norm(v)
            h = t.ray_cast(Vector(c[i] + ax * ds + v * hasta), Vector(-v), hasta - desde)      # de fuera hacia dentro: la primera es la de fuera
            if h[0] is not None:
                R[i] = np.nanmax([R[i], hasta - h[3]])
    return c, d, r, R


def _tenso(R, k):
    """Una banda tirante no baja a los huecos: el anillo se acerca a su envolvente convexa (k = 0..1)."""
    n = len(R)
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    X = np.stack([np.cos(th) * R, np.sin(th) * R], 1)
    env = R.copy()
    for i in range(n):                                                              # cuerda más alta que pasa por encima de i
        u = X[i] / max(R[i], 1e-9)
        for p in range(1, n // 3):
            for q in range(1, n // 3):
                A, e = X[(i - p) % n], X[(i + q) % n] - X[(i - p) % n]
                det = u[0] * -e[1] + u[1] * e[0]
                if abs(det) > 1e-9:
                    env[i] = max(env[i], (A[0] * -e[1] + A[1] * e[0]) / det)
    return R + (np.minimum(env, R + .012) - R) * k


def ajusta(mu, P, W, caras, eje, posturas, motor, anillos, ancho, aire, tenso=.45, k_blando=None, base=None, suave=.016, celo=8.0):
    """Desplazamiento d (n,3) y mandos f (n,4) de los puntos P (con pesos W) para que sigan ceñidos a la tela en todas las posturas.
    eje(D) → (p0, ax) del miembro; motor = articulaciones que mandan (índices de 0 a 7); anillos = listas de índices que dan la vuelta;
    celo = cuánto peor es que asome la tela que dejar aire."""
    n = len(P)
    E, X, U = [], [], []
    for D0 in posturas:
        D, M = mu.huesos(D0)
        k = mu.flexion(D)
        t = BVHTree.FromPolygons(mu.posa(mu.tela, M, k).tolist(), mu.tela['F'][caras].tolist())
        X4 = mu.mezcla(W, M)
        Q = np.einsum('njk,nk->nj', X4[:, :3, :3], P) + X4[:, :3, 3]
        p0, ax = eje(D)
        c, d, r, R = _fuera(t, p0, ax, Q, ancho)
        R = np.where(np.isnan(R), r - aire, R)
        for a in anillos:
            R[a] = _tenso(R[a], tenso)
        Ri = np.linalg.inv(X4[:, :3, :3])
        E.append(np.einsum('njk,nk->nj', Ri, c + d * (R + aire)[:, None] - X4[:, :3, 3]) - P)
        U.append(np.einsum('njk,nk->nj', Ri, d))
        X.append(k[motor])
    E, X, U = np.array(E), np.array(X), np.array(U)
    if k_blando is not None:                                                        # cerca de la pieza rígida manda ella
        rig = X[:, -1][:, None] * base[None]
        E = E * k_blando[None, :, None] + rig[:, None] * (1 - k_blando)[None, :, None]
    D2 = np.linalg.norm(P[:, None] - P[None], axis=2)
    liso = np.exp(-(D2 / suave) ** 2)
    liso /= liso.sum(1, keepdims=True)

    def resuelve(g):
        """mínimos cuadrados asimétricos: que asome la tela es peor que un poco de aire. g (posturas, n)."""
        w = np.ones(E.shape[:2])
        for _ in range(12):
            d = (E * (w * g)[..., None]).sum(0) / np.maximum((w * g * g).sum(0), 1e-9)[:, None]
            res = ((d[None] * g[..., None] - E) * U).sum(2)                         # > 0 = aire
            w = np.where(res < -.0010, celo, 1.0)
        return d, (w * ((d[None] * g[..., None] - E) ** 2).sum(2)).mean(0)
    aa = np.linspace(0, 1, 11) if len(motor) == 2 else [1.0]
    prueba = [resuelve(np.repeat((X @ np.array([a, 1 - a][:len(motor)]))[:, None], n, 1)) for a in aa]
    m = np.argmin([liso @ p[1] for p in prueba], axis=0)
    a = liso @ (liso @ np.asarray(aa)[m])
    f = np.stack([a, 1 - a][:len(motor)], 1)
    d, _ = resuelve(X @ f.T)
    d = liso @ d
    res = ((d[None] * (X @ f.T)[..., None] - E) * U).sum(2) * 1000
    F = np.zeros((n, 4))
    for i, j in enumerate(motor):
        F[:, j % 4] = f[:, i] * (1 if j < 4 else -1)
    print(f'     ceñir: {len(posturas)} posturas, recorrido med {np.median(np.linalg.norm(d, axis=1)) * 1000:.0f} máx {np.linalg.norm(d, axis=1).max() * 1000:.0f} mm; error med {np.median(np.abs(res)):.1f} p95 {np.percentile(np.abs(res), 95):.1f}, se mete p95 {-np.percentile(res, 5):.1f} mm')
    return d, F


def _escribe(o, sel, d, f):
    me = o.data
    for nom, q in (('_DELTA', np.c_[d, np.zeros(len(d))]), ('_FLEX', f)):
        a = me.attributes[nom]
        c = {'FLOAT_COLOR': 'color', 'QUATERNION': 'value'}[a.data_type]
        v = np.zeros(len(me.vertices) * 4)
        a.data.foreach_get(c, v)
        v = v.reshape(-1, 4)
        v[sel] = q
        a.data.foreach_set(c, v.astype(np.float32).ravel())
    me.update()


def _pesos(mu, o, sel, W):
    """Cambia los pesos de los vértices sel de o por W (n, huesos); quedan los 4 mayores."""
    corte = np.sort(W, axis=1)[:, -4][:, None]
    W = np.where((W < corte) | (W < .02), 0, W)
    W = W / W.sum(1, keepdims=True)
    for g in o.vertex_groups:
        g.remove([int(i) for i in sel])
    for j in np.nonzero(W.max(0) > 0)[0]:
        g = o.vertex_groups.get(mu.h[j]) or o.vertex_groups.new(name=mu.h[j])
        for i in np.nonzero(W[:, j] > 0)[0]:
            g.add([int(sel[i])], float(W[i, j]), 'REPLACE')
    return W


def _hereda(P0, d, f, W, P):
    out, of, ow = np.zeros((len(P), 3)), np.zeros((len(P), 4)), np.zeros((len(P), W.shape[1]))
    for i, p in enumerate(P):
        r = np.linalg.norm(P0 - p, axis=1)
        j = np.argsort(r)[:4]
        w = 1 / (r[j] + 1e-4) ** 2
        w /= w.sum()
        out[i], of[i], ow[i] = w @ d[j], w @ f[j], w @ W[j]
    return out, of, ow


def _posturas(ruta):
    p = json.load(open(ruta))
    uno = next(iter(p.values()))
    rep = {k: np.eye(4).ravel().tolist() for k in uno}
    return {'reposo': rep, **p}


def cine(ob, arm, outfit, angulos, ruta=POSTURAS):
    """ob(nombre) → objeto o None. Cambia _DELTA/_FLEX de G_Armband y G_KneePads y de sus LOD."""
    mu = Muneco(arm, outfit, angulos)
    todas = _posturas(ruta)
    dom = mu.tela['W'].argmax(1)
    nom = np.array(mu.h)[dom]
    J = {n: mu.rep[n][:3, 3] for n in mu.h}
    pos = lambda D, n: (D[n] @ mu.rep[n])[:3, 3]

    def cerca(a, b, s0, s1, tag, sg):
        """caras de la tela cuyo tramo de reposo a lo largo de a→b está entre s0 y s1 (m desde a), del lado sg."""
        ax = unit(J[b] - J[a])
        P = mu.tela['P']
        s = (P - J[a]) @ ax
        ok = (s > s0) & (s < s1) & np.array([any(t in x for t in tag) for x in nom]) & (P[:, 0] * sg > 0)
        return np.nonzero(ok[mu.tela['F']].all(1))[0]

    def lejos(nombre, sg, P0, d, f, W):
        """Los LOD heredan de la malla cercana desplazamiento, mandos y pesos."""
        for q in ('_LOD1', '_LOD2'):
            o = ob(nombre + q)
            if o:
                P = mu.malla(o)['P']
                s = np.nonzero(P[:, 0] * sg > 0)[0]
                d2, f2, w2 = _hereda(P0, d, f, W, P[s])
                _escribe(o, s, d2, f2)
                _pesos(mu, o, s, w2)

    def reparte(n, **k):
        W = np.zeros((n, len(mu.h)))
        for h, w in k.items():
            W[:, mu.i[h]] = w
        return W
    # ---- brazalete: banda rígida del brazo (medio giro) que se ajusta a la manga
    o = ob('G_Armband')
    for l, sg in (('l', 1), ('r', -1)):
        P = mu.malla(o)['P']
        sel = np.nonzero(P[:, 0] * sg > 0)[0]
        P = P[sel]
        n = len(sel)
        assert n % 6 == 0, 'el brazalete ya no son anillos de 6'
        W = _pesos(mu, o, sel, reparte(n, **{'upperarm_' + l: .5, 'upperarm_twist_01_' + l: .5}))
        s = (P - J['upperarm_' + l]) @ unit(J['lowerarm_' + l] - J['upperarm_' + l])
        cs = cerca('upperarm_' + l, 'lowerarm_' + l, s.min() - .025, s.max() + .035, ('arm', 'elbow', 'shoulder'), sg)
        eje = lambda D: (pos(D, 'upperarm_' + l), unit(pos(D, 'lowerarm_' + l) - pos(D, 'upperarm_' + l)))
        j = 0 if l == 'l' else 2
        d, f = ajusta(mu, P, W, cs, eje, list(todas.values())[::2], [j, j + 1], [np.arange(q, n, 6) for q in range(6)], (0, .005, -.005, .010, -.010), .0046, celo=14.0)
        _escribe(o, sel, d, f)
        lejos('G_Armband', sg, P, d, f, W)
    # ---- rodilleras. La cazoleta va sobre la rodilla y, al doblarla, se queda con la tibia (como la rótula): apoya en el suelo de rodillas y no se
    # sube al muslo. Las dos cintas son anillos tirantes, uno en el muslo y otro en la pantorrilla.
    o = ob('G_KneePads')
    for l, sg in (('l', 1), ('r', -1)):
        P = mu.malla(o)['P']
        sel = np.nonzero(P[:, 0] * sg > 0)[0]
        W, d, f = rodillera(mu, P[sel], l, sg, todas, pos, J)
        W = _pesos(mu, o, sel, W)
        _escribe(o, sel, d, f)
        lejos('G_KneePads', sg, P[sel], d, f, W)


BAJA, GIRO = .026, 2.27                                         # m que resbala la cazoleta hacia la espinilla con la rodilla a 130° (GIRO, rad)


def rodillera(mu, P, l, sg, todas, pos, J):
    """Pesos, desplazamiento y mando de los vértices de una rodillera: 288 de las cintas (dos anillos de 24 tramos x 6) y el resto, la cazoleta.
    Objetivo de cada postura: el sitio que ocuparía sobre la tela de esa postura. Luego se busca la piel lineal que más se le acerca."""
    T, n = mu.tela, len(P)
    a, ax = J['calf_' + l], unit(J['foot_' + l] - J['calf_' + l])                   # ax = hacia el pie
    ct = np.nonzero((T['P'][:, 0] * sg > 0) & (np.abs((T['P'] - a) @ ax) < .22))[0]
    X0, WT = T['P'][ct], T['W'][ct]
    todo = list(todas.values())
    pasos = [mu.huesos(D0) for D0 in todo]
    k = np.array([mu.flexion(D) for D, _ in pasos])
    jr = 5 if l == 'l' else 7
    ang = np.array([np.arccos(np.clip(unit(pos(D, 'thigh_' + l) - pos(D, 'calf_' + l)) @ unit(pos(D, 'calf_' + l) - pos(D, 'foot_' + l)), -1, 1)) for D, _ in pasos])
    tela = [mu.posa(T, M, q)[ct] for (_, M), q in zip(pasos, k)]

    def sigue(ref, radio, baja=0.0):
        """Sitio de P en cada postura si va pegado a la tela que tiene debajo de ref, bajando `baja` con la flexión (ajuste rígido local)."""
        out = np.zeros((len(pasos), len(ref), 3))
        for q, (X, an) in enumerate(zip(tela, ang)):
            r = ref + ax * (baja * np.clip(an / GIRO, 0, 1.1))
            D2 = np.linalg.norm(X0[None] - r[:, None], axis=2)
            w = np.exp(-((D2 - D2.min(1, keepdims=True)) / radio) ** 2)
            w[w < 1e-3] = 0
            w /= w.sum(1, keepdims=True)
            c0, c1 = w @ X0, w @ X
            H = np.einsum('ni,ia,ib->nab', w, X0, X) - np.einsum('na,nb->nab', c0, c1)
            U_, _, Vt = np.linalg.svd(H)
            s_ = np.sign(np.linalg.det(np.einsum('nji,nkj->nik', Vt, U_)))
            Vt[:, 2] *= s_[:, None]
            R = np.einsum('nji,nkj->nik', Vt, U_)
            out[q] = c1 + np.einsum('nij,nj->ni', R, r - c0)
        return out

    def pesos(ref, u, radio):
        D2 = np.linalg.norm(X0[None] - (ref + ax * u)[:, None], axis=2)
        w = np.exp(-((D2 - D2.min(1, keepdims=True)) / radio) ** 2)
        w[w < 1e-3] = 0
        return (w / w.sum(1, keepdims=True)) @ WT

    def encaja(obj, P, W, peso):
        """d que mejor lleva P con pesos W a obj (posturas, n, 3), entrando con la rodilla."""
        X4 = np.einsum('ni,qijk->qnjk', W, np.array([M for _, M in pasos]))
        Ri = np.linalg.inv(X4[:, :, :3, :3])
        E = np.einsum('qnjk,qnk->qnj', Ri, obj - X4[:, :, :3, 3]) - P
        g = k[:, jr]
        d = np.einsum('q,qnj->nj', g * peso, E) / (g * g * peso).sum()
        r = np.linalg.norm(np.einsum('qnjk,qnk->qnj', X4[:, :, :3, :3], P + d * g[:, None, None]) + X4[:, :, :3, 3] - obj, axis=2)
        return d, r
    peso = .15 + (ang / GIRO) ** 2                                # las posturas dobladas son las que se ven mal
    W, d, res = np.zeros((n, len(mu.h))), np.zeros((n, 3)), np.zeros((len(pasos), n))
    # -- cazoleta
    pad = np.arange(288, n)
    q = P[pad]
    dist = np.linalg.norm(q[:, None] - q[None], axis=2)
    liso = np.exp(-(dist / .022) ** 2)
    liso /= liso.sum(1, keepdims=True)
    obj = sigue(q, .040, BAJA)
    us = np.linspace(-.05, .08, 14)
    prueba = [encaja(obj, q, pesos(q, u, .038), peso)[1] for u in us]
    coste = np.array([liso @ (peso @ r ** 2) for r in prueba])
    u = us[coste.argmin(0)]
    for _ in range(4):
        u = liso @ u
    Wp = np.array([pesos(q[i:i + 1], u[i], .038)[0] for i in range(len(q))])
    dp, rp = encaja(obj, q, Wp, peso)
    W[pad], d[pad], res[:, pad] = Wp, liso @ dp, rp
    # -- cintas: cosidas a la pernera. Cada tramo toma los pesos y el movimiento de la tela que tiene debajo; los dos bordes y las dos caras leen el
    # mismo sitio, y así la cinta no se retuerce ni cambia de ancho. (Como anillos rígidos con el hueso, ajustados a todas las posturas, las de rodilla
    # en tierra tiraban de las demás: apuntando de pie, el 39 % de la cinta de arriba quedaba bajo el bolsillo.)
    f = np.zeros((n, 4))
    f[:, jr % 4] = -1.0
    q0 = P[:288] - a
    kb = sstep(.55, .05, unit(q0 - (q0 @ ax)[:, None] * ax)[:, 2])                  # 0 = la cinta que pasa bajo la cazoleta, 1 = lados y detrás
    for b0 in (0, 144):
        for t in range(24):
            z = np.r_[b0 + 4 * t:b0 + 4 * t + 4, b0 + 96 + 2 * t:b0 + 98 + 2 * t]
            r = np.linalg.norm(X0 - P[z].mean(0), axis=1)
            w = np.exp(-((r - r.min()) / (.045 - .023 * kb[z].mean())) ** 2)
            w[w < 1e-4] = 0
            w /= w.sum()
            W[z], d[z], f[z] = w @ WT, w @ T['d'][ct], w @ T['f'][ct]
    ag = ang > 1.9
    print(f'     rodillera {l}: cazoleta, error med {np.median(res[:, pad]) * 1000:.1f} p95 {np.percentile(res[:, pad], 95) * 1000:.1f} mm; dobladas ({ag.sum()}) p95 {np.percentile(res[ag][:, pad], 95) * 1000:.1f} mm; recorrido máx {np.linalg.norm(d, axis=1).max() * 1000:.0f} mm')
    return W, d, f


def angulos(ruta=None):
    r = ruta or os.path.join(AQUI, '..', '_cache', 'uniforme', 'uniforme.json')
    return json.load(open(r))['angulos']


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    arg = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    tr = arg('--trabajo')
    bpy.ops.wm.open_mainfile(filepath=os.path.join(tr, 'equipo.blend'))
    cine(bpy.data.objects.get, bpy.data.objects['Armature'], bpy.data.objects['Outfit'], angulos(), arg('--posturas', POSTURAS))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(tr, 'equipo.blend'))
    print('CEÑIR OK')
