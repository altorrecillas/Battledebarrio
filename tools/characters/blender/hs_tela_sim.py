# Battle de Barrio - simulación de la ropa: maniquí (cuerpo + bota) que se mueve hasta cada pose y prenda que lo sigue. La tela la resuelve un
# solucionador propio en C (hs_tela_sim.c: posiciones con estiramiento, flexión con memoria de arruga, roce y autocolisión); el de Blender se
# probó y se descartó (6,5 min por pose y el cuerpo atravesaba el asiento). Blender solo pone la geometría. Todo junto: tools/characters/uniforme.sh
# Uso (siempre por el turno: bash gpu.sh blender -P hs_tela_sim.py -- ...):
#   --paso base                     membranas + forma de reposo  → DIR/base.npz
#   --paso sim --prenda pantalon|camisa --pose NOMBRE [--k 2]    → DIR/sim_<prenda>_<pose>_k<k>.npz
#   --dir DIR (por defecto tools/characters/_cache/tela) · las poses salen de DIR/poses.json (matrices de piel del juego)
import bpy, sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, Quaternion, Matrix
from mathutils.bvhtree import BVHTree
import hs_body as HB
import hs_fields as HF
import hs_tela as T
import char_lib as CL

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))


def arg(n, d=None):
    return ARGS[ARGS.index(n) + 1] if n in ARGS else d


# ------------------------------------------------------------------ esqueleto: poses y piel
class Pose:
    """Rotación global (delta respecto al reposo) por hueso + desplazamiento de la pelvis."""

    def __init__(self, D, R=None, tp=None):
        self.D = D
        self.R = R if R is not None else {b: np.eye(3) for b in D.bones}
        self.tp = np.zeros(3) if tp is None else np.asarray(tp, float)

    def locales(self):
        D = self.D
        return {b: (self.R[D.parents[b]].T @ self.R[b]) if D.parents[b] else self.R[b] for b in D.bones}


def a_quat(R):
    return Matrix(R.tolist()).to_quaternion()


def mezcla(D, L, tp, t):
    """Matrices de piel (delta 4x4) con las rotaciones locales L a fracción t del camino."""
    G, pos = {}, {}
    ident = Quaternion()
    out = np.zeros((len(D.bones), 4, 4))
    for i, b in enumerate(D.bones):
        q = ident.slerp(a_quat(L[b]), t)
        Rl = np.array(q.to_matrix())
        p = D.parents[b]
        h = np.asarray(D.J[b][0])
        if p is None:
            G[b], pos[b] = Rl, h + 0 * h
        else:
            G[b] = G[p] @ Rl
            pos[b] = pos[p] + G[p] @ (h - np.asarray(D.J[p][0]))
            if b == 'pelvis':
                pos[b] = pos[b] + tp * t
        out[i, :3, :3] = G[b]
        out[i, :3, 3] = pos[b] - G[b] @ h
        out[i, 3, 3] = 1
    return out


def piel(P, W, S):
    """LBS: P (n,3), W (n,nb), S (nb,4,4)."""
    M = np.tensordot(W, S[:, :3, :], axes=(1, 0))
    return np.einsum('nij,nj->ni', M[:, :, :3], P) + M[:, :, 3]


def cargar_pose(D, ruta, nombre):
    """Del volcado del juego (delta en espacio glTF, columnas) a rotaciones en espacio Blender."""
    J = json.load(open(ruta))
    C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)        # v_gltf = C v_blender
    P = J[nombre]
    R, H = {}, {}
    for b in D.bones:
        m = np.array(P[b]).reshape(4, 4).T
        r = C.T @ m[:3, :3] @ C
        u, _, vt = np.linalg.svd(r)
        R[b] = u @ vt
        h = np.asarray(D.J[b][0])
        H[b] = C.T @ (m[:3, :3] @ (C @ h) + m[:3, 3])
    return Pose(D, R, H['pelvis'] - np.asarray(D.J['pelvis'][0]))


def rot(eje, grados):
    return np.array(Matrix.Rotation(math.radians(grados), 3, Vector(eje)))


def arco(u, v):
    """Rotación mínima que lleva la dirección u a v."""
    return np.array(Vector(u).rotation_difference(Vector(v)).to_matrix())


def dirhueso(D, a, b):
    d = np.asarray(D.J[b][0]) - np.asarray(D.J[a][0])
    return d / np.linalg.norm(d)


def con_hijos(p, hueso, R, prefijos):
    """Pone la rotación global R en un hueso y en los que lo siguen rígidos."""
    p.R[hueso] = R
    for b in p.D.bones:
        if any(b.startswith(q) for q in prefijos) and b.endswith(hueso[-2:]):
            p.R[b] = R


DEDOS = ('hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_')


def pose_pie(D):
    """De pie y relajado: piernas casi rectas (un poco de contraposto), brazos colgando con el codo a unos 25°."""
    p = Pose(D)
    for s, sg in (('l', 1), ('r', -1)):
        lado = 1.0 if s == 'l' else 0.4
        con_hijos(p, 'thigh_' + s, arco(dirhueso(D, 'thigh_' + s, 'calf_' + s), (sg * 0.055, -0.10 * lado, -1)), ())
        con_hijos(p, 'calf_' + s, arco(dirhueso(D, 'calf_' + s, 'foot_' + s), (sg * 0.035, 0.10 * lado + 0.02, -1)), ())
        con_hijos(p, 'foot_' + s, rot((0, 0, 1), sg * 3), ('ball_',))
        p.R['clavicle_' + s] = rot((0, 1, 0), sg * 3)
        con_hijos(p, 'upperarm_' + s, arco(dirhueso(D, 'upperarm_' + s, 'lowerarm_' + s), (sg * 0.24, 0.06, -1)), ())
        con_hijos(p, 'lowerarm_' + s, arco(dirhueso(D, 'lowerarm_' + s, 'hand_' + s), (sg * 0.10, -0.42, -0.9)), DEDOS)
    return p


def pose_sentada(D):
    """Piernas dobladas: muslos 72° adelante y rodillas 88° (de ahí salen los pliegues «flexionados» del pantalón)."""
    p = pose_pie(D)
    for s, sg in (('l', 1), ('r', -1)):
        a, k = (76, 14) if s == 'l' else (68, 20)
        con_hijos(p, 'thigh_' + s, rot((1, 0, 0), -a) @ rot((0, 0, 1), sg * 6), ())
        con_hijos(p, 'calf_' + s, rot((1, 0, 0), k) @ rot((0, 0, 1), sg * 4), ())
        con_hijos(p, 'foot_' + s, rot((0, 0, 1), sg * 4), ('ball_',))
    return p


def pose_honda(D):
    """Lo más doblado que llega a estar un soldado: en cuclillas (rodillas a 130°) y con los codos recogidos (125°), como al recargar. De aquí sale
    el segundo juego de arrugas."""
    p = pose_pie(D)
    for s, sg in (('l', 1), ('r', -1)):
        a, k = (100, 34) if s == 'l' else (95, 34)
        con_hijos(p, 'thigh_' + s, rot((1, 0, 0), -a) @ rot((0, 0, 1), sg * 9), ())
        con_hijos(p, 'calf_' + s, rot((1, 0, 0), k) @ rot((0, 0, 1), sg * 6), ())
        con_hijos(p, 'foot_' + s, rot((0, 0, 1), sg * 5), ('ball_',))
        con_hijos(p, 'upperarm_' + s, arco(dirhueso(D, 'upperarm_' + s, 'lowerarm_' + s), (sg * 0.35, -0.75, -0.55)), ())
        con_hijos(p, 'lowerarm_' + s, arco(dirhueso(D, 'lowerarm_' + s, 'hand_' + s), (sg * -0.30, -0.05, 0.95)), DEDOS)
    return p


def pose_atras(D):
    """Muslos y brazos echados atrás, como la pierna que empuja y el brazo que vuelve en la carrera: tercer juego de arrugas."""
    p = pose_pie(D)
    for s, sg in (('l', 1), ('r', -1)):
        con_hijos(p, 'thigh_' + s, rot((1, 0, 0), 25) @ rot((0, 0, 1), sg * 3), ())
        con_hijos(p, 'calf_' + s, rot((1, 0, 0), 55) @ rot((0, 0, 1), sg * 3), ())
        con_hijos(p, 'foot_' + s, rot((1, 0, 0), 40) @ rot((0, 0, 1), sg * 3), ('ball_',))
        con_hijos(p, 'upperarm_' + s, arco(dirhueso(D, 'upperarm_' + s, 'lowerarm_' + s), (sg * 0.24, 0.58, -0.80)), ())
        con_hijos(p, 'lowerarm_' + s, arco(dirhueso(D, 'lowerarm_' + s, 'hand_' + s), (sg * 0.06, -0.80, -0.55)), DEDOS)
    return p


def limitar(p, topes):
    """Reduce el giro local de algunos huesos a un máximo (grados)."""
    L = p.locales()
    for b, t in topes.items():
        q = a_quat(L[b])
        ang = math.degrees(q.angle if q.angle <= math.pi else 2 * math.pi - q.angle)
        if ang > t:
            L[b] = np.array(Quaternion().slerp(q, t / ang).to_matrix())
    R = {}
    for b in p.D.bones:
        pa = p.D.parents[b]
        R[b] = R[pa] @ L[b] if pa else L[b]
    return Pose(p.D, R, p.tp)


def pose_fusil(D, dst):
    """Fusil al hombro: la del juego, con el codo derecho a unos 110° y las piernas de pie."""
    p = limitar(cargar_pose(D, os.path.join(dst, 'poses.json'), 'aim'), {'lowerarm_r': 72, 'lowerarm_l': 55, 'hand_r': 12, 'hand_l': 12})
    # codo derecho un poco más fuera: el antebrazo no debe aplastar la manga contra el pecho (ahí va el chaleco y el arma)
    G = rot((0, 1, 0), 16)
    for b in D.bones:
        if b.endswith('_r') and (b.startswith(('upperarm', 'lowerarm')) or b.startswith(DEDOS)):
            p.R[b] = G @ p.R[b]
    return p


# ------------------------------------------------------------------ maniquí (colisión)
def v_menton(co, v, D):
    """Caras de debajo de la barbilla: el cuello de la camisa no debe chocar con ellas."""
    q = co[v]
    n = np.cross(q[2] - q[0], q[-1] - q[1])
    n /= max(np.linalg.norm(n), 1e-12)
    return q[:, 2].min() > D.neck_z + 0.015 and n[2] < -0.45


class Maniqui:
    """Cuerpo sin cabeza ni pies, liso en el tiro, con botas; se deforma con LBS + «delta mush» para que codos, hombros
    y corvas no se hundan (la tela no debe pellizcarse contra una piel que se cruza consigo misma)."""

    def __init__(self, D, sk, prenda=None):
        co = D.co
        fv = D.B.fv
        caras = []
        brazo = D.bone_sum(('upperarm_', 'lowerarm_') + DEDOS)
        for fi in D.body_faces:
            v = fv[fi]
            if D.zz[v].min() > D.neck_z + 0.075 or co[v, 2].max() < 0.13:
                continue
            if v_menton(co, v, D):
                continue
            if prenda == 'pantalon' and (brazo[v].min() > 0.5 or co[v, 2].min() > 1.25):
                continue                                       # las manos no deben empujar el pantalón
            caras.append(fi)
        P, F, _, _, vm = CL.submesh(co, fv, D.B.ft, D.B.vt, np.array(caras))
        E = set()
        for f in F:
            for i in range(len(f)):
                E.add(tuple(sorted((f[i], f[(i + 1) % len(f)]))))
        E = np.array(sorted(E))
        crz = float(sk.leg['l'][0][2]) - 0.075
        pel = np.array([0.0, sk.pelvis[1] - 0.06, crz + 0.03])
        w = np.clip(1.0 - np.linalg.norm(P - pel, axis=1) / 0.12, 0, 1)
        P = CL.taubin(P, E, w, iters=40)
        # pies y botas: la bota del juego (corte y canto de la suela) como volumen de colisión
        import hs_botas as BO
        b = BO.construir(D, sk)
        sel = np.isin(b['pz'], (0, 1, 4, 5))
        u, inv = np.unique(b['F'][sel], return_inverse=True)
        q = inv.reshape(-1, 4)
        bP = np.concatenate([b['P'][u], b['P'][u] * (-1, 1, 1)])
        bF = [list(map(int, f)) for f in q] + [[int(i) + len(u) for i in f[::-1]] for f in q]
        bW = np.zeros((len(bP), D.W.shape[1]))
        for k, h in enumerate(('calf_', 'foot_', 'ball_')):
            bW[:len(u), D.bidx[h + 'l']] = b['W'][u, k]
            bW[len(u):, D.bidx[h + 'r']] = b['W'][u, k]
        # la caña de la bota va rígida con la pantorrilla/pie
        n0 = len(P)
        self.P = np.concatenate([P, bP])
        self.F = [list(map(int, f)) for f in F] + [[i + n0 for i in f] for f in bF]
        self.W = np.concatenate([D.W[vm], bW]).astype(np.float64)
        self.W /= self.W.sum(1, keepdims=True)
        self.E = np.concatenate([E, np.array(sorted({tuple(sorted((f[i] + n0, f[(i + 1) % len(f)] + n0))) for f in bF for i in range(len(f))}))])
        self.D = D
        self.n0 = n0
        self._mush()

    def _mush(self, it=10):
        self.it = it
        self.gr = np.bincount(self.E.ravel(), minlength=len(self.P))
        S = self._lap(self.P)
        N, Tt, B = self._marco(S)
        d = self.P - S
        self.dl = np.stack([(d * N).sum(1), (d * Tt).sum(1), (d * B).sum(1)], 1)

    def _lap(self, P):
        for _ in range(self.it):
            P = P + 0.6 * (T.laplaciano(P, self.E, self.gr) - P)
        return P

    def _tri(self):
        if not hasattr(self, '_T'):
            self._T = np.array([(f[0], f[i], f[i + 1]) for f in self.F for i in range(1, len(f) - 1)])
            nb = np.full(len(self.P), -1, dtype=np.int64)
            for a, b in self.E:
                if nb[a] < 0:
                    nb[a] = b
                if nb[b] < 0:
                    nb[b] = a
            self._nb = np.where(nb < 0, 0, nb)
        return self._T, self._nb

    def _marco(self, S):
        Tr, nb = self._tri()
        n = np.cross(S[Tr[:, 1]] - S[Tr[:, 0]], S[Tr[:, 2]] - S[Tr[:, 0]])
        N = np.zeros_like(S)
        for k in range(3):
            np.add.at(N, Tr[:, k], n)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        t = S[nb] - S
        t -= N * (t * N).sum(1, keepdims=True)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
        return N, t, np.cross(N, t)

    def deforma(self, S):
        P = piel(self.P, self.W, S)
        Q = self._lap(P)
        N, t, b = self._marco(Q)
        M = Q + N * self.dl[:, :1] + t * self.dl[:, 1:2] + b * self.dl[:, 2:]
        # manos y botas, rígidas: sin suavizar
        k = self.rigidez()[:, None]
        return M * (1 - k) + P * k

    def rigidez(self):
        if not hasattr(self, '_rg'):
            w = self.D.bone_sum(('hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_', 'foot_', 'ball_'), self.W)
            w[self.n0:] = 1
            self._rg = np.clip(w * 1.5, 0, 1)
        return self._rg

    def bvh(self, P=None):
        P = self.P if P is None else P
        return BVHTree.FromPolygons([tuple(map(float, c)) for c in P], self.F)


# ------------------------------------------------------------------ membrana y forma de reposo
def empuja(P, bvh, off, lim=None):
    Q = P.copy()
    for i in range(len(P)):
        loc, n, _, d = bvh.find_nearest(Vector(P[i]))
        if loc is None:
            continue
        s = (Vector(P[i]) - loc).dot(n)
        if s < off[i]:
            Q[i] = np.array(loc + n * float(off[i]))
    return Q


def membrana(M, bvh, off, fijos, pasos=260, espejo=True):
    """Tensa la malla alrededor del cuerpo: suavizado + expulsión. Los bordes se ajustan al cuerpo (deslizan en su plano)."""
    P = M.P.copy()
    E = T.aristas(M.F)
    gr = np.bincount(E.ravel(), minlength=len(P))
    borde = np.zeros(len(P), dtype=bool)
    for k, v in M.bordes.items():
        borde[v] = True
    off = np.full(len(P), off) if np.isscalar(off) else off
    z0 = P[:, 2].copy()
    for it in range(pasos):
        L = T.laplaciano(P, E, gr) - P
        L[borde] = 0
        for v in M.bordes.values():                        # los bordes se suavizan entre sí
            A = P[v]
            L[v] = 0.5 * (np.roll(A, 1, 0) + np.roll(A, -1, 0)) - A
        P = P + 0.55 * L
        if it > pasos * 0.6:                               # al final, menos encogimiento
            L2 = T.laplaciano(P, E, gr) - P
            L2[borde] = 0
            P = P - 0.3 * L2
        if it % 2 == 1 or it > pasos - 6:
            P = empuja(P, bvh, off)
        if fijos is not None:
            P = fijos(P, it / pasos)
    return P


def paso_base(D, sk, man, dst):
    t0 = time.time()
    bvh = man.bvh()
    pan = T.pantalon(sk)
    ca = T.camisa(sk, D.neck_z)
    # pantalón
    tagl = np.char.startswith(pan.tag, 'pierna_l')
    tagr = np.char.startswith(pan.tag, 'pierna_r')
    O = T.N_PIERNA - T.Q_TIRO
    cad = pan.g['cadera']
    cen = np.concatenate([cad[:, 0], cad[:, O], pan.g['tiro']])

    def fijo_p(P, t):
        P = P.copy()
        P[tagl, 0] = np.maximum(P[tagl, 0], 0.0015)
        P[tagr, 0] = np.minimum(P[tagr, 0], -0.0015)
        P[cen, 0] = 0
        P[cad[0], 2] = T.CINTURA_Z
        for s in 'lr':
            P[pan.bordes['bajo_' + s], 2] = T.HEM_Z
        return P
    # la pretina va por fuera de la camisa (metida por dentro del pantalón)
    P1 = membrana(pan, bvh, np.where(pan.P[:, 2] > T.CINTURA_Z - 0.09, 0.0085, 0.0045), fijo_p)
    print('pantalón membrana', round(time.time() - t0, 1))
    g = ca.g
    ejes = {s: [np.array(p) for p in sk.arm[s]] for s in 'lr'}

    def fijo_c(P, t):
        P = P.copy()
        P[ca.bordes['bajo'], 2] = T.CAMISA_Z
        for s in 'lr':
            Up, El, H, _ = ejes[s]
            ax = (H - El) / np.linalg.norm(H - El)
            c = El + (H - El) * T.PUNO_T
            v = ca.bordes['puno_' + s]
            P[v] -= ((P[v] - c) @ ax)[:, None] * ax
        T_ = T.T_TRONCO
        th = 2 * math.pi * np.arange(T_) / T_
        v = g['tronco'][0]
        P[v, 2] = 0.8 * P[v, 2] + 0.2 * (D.neck_z + 0.008 - 0.018 * np.cos(th))
        n = len(g['cuello']) - 1
        z1 = D.neck_z + 0.060 - 0.013 * np.cos(th)           # borde del cuello: algo más bajo delante
        for r in range(1, n + 1):
            v = g['cuello'][r]
            P[v, 2] = P[g['cuello'][0], 2] * (1 - r / n) + z1 * r / n
        return P
    off = np.where(ca.P[:, 2] < T.CINTURA_Z + 0.02, 0.0022, 0.0035)
    for r in range(1, len(g['cuello'])):
        off[g['cuello'][r]] = 0.0055 + 0.0012 * r            # el cuello se abre un poco hacia arriba
    P2 = membrana(ca, bvh, off, fijo_c)
    v = g['cuello']
    for _ in range(6):                                       # y no copia cada tendón
        P2[v[1:]] = 0.5 * P2[v[1:]] + 0.25 * (np.roll(P2[v[1:]], 1, 1) + np.roll(P2[v[1:]], -1, 1))
    # por debajo de la cintura la camisa va metida: sus filas de abajo caben dentro de la pretina
    cd = pan.g['cadera']
    cx, cyy = 0.0, float(P1[cd[0], 1].mean())
    for r in range(len(g['tronco'])):
        v = g['tronco'][r]
        if P2[v, 2].mean() > T.CINTURA_Z + 0.012:
            continue
        f = min(max((T.CINTURA_Z - P2[v, 2].mean()) / (T.CINTURA_Z - P1[cd[8], 2].mean()) * 8, 0), 7.99)
        i = int(f)
        A = P1[cd[i]] * (1 - f + i) + P1[cd[i + 1]] * (f - i)
        tp_, rp = np.arctan2(A[:, 0] - cx, -(A[:, 1] - cyy)), np.hypot(A[:, 0] - cx, A[:, 1] - cyy)
        o = np.argsort(tp_)
        tv, rv = np.arctan2(P2[v, 0] - cx, -(P2[v, 1] - cyy)), np.hypot(P2[v, 0] - cx, P2[v, 1] - cyy)
        rmax = np.interp(tv, tp_[o], rp[o], period=2 * math.pi) - 0.005
        k = np.minimum(1, rmax / rv)
        P2[v, 0], P2[v, 1] = cx + (P2[v, 0] - cx) * k, cyy + (P2[v, 1] - cyy) * k
    print('camisa membrana', round(time.time() - t0, 1))
    R1 = alisa_reposo(pan, reposo_pantalon(pan, P1, sk), 22)
    R2 = alisa_reposo(ca, reposo_camisa(ca, P2, sk), 10)
    os.makedirs(dst, exist_ok=True)
    np.savez_compressed(os.path.join(dst, 'base.npz'), pan_P=P1, pan_R=R1, pan_F=pan.F, pan_pz=pan.pieza,
                        cam_P=P2, cam_R=R2, cam_F=ca.F, cam_pz=ca.pieza,
                        **{'pan_g_' + k: v for k, v in pan.g.items()}, **{'cam_g_' + k: v for k, v in ca.g.items()},
                        man_P=man.P, man_F=np.array([(f + [-1])[:4] if len(f) == 3 else f[:4] for f in man.F]))
    print('BASE OK', round(time.time() - t0, 1))


def alisa_reposo(M, R, pasos):
    """Funde los saltos de holgura entre cadera, tiro y perneras (los bordes no se mueven)."""
    E = T.aristas(M.F)
    gr = np.bincount(E.ravel(), minlength=len(R))
    fijo = np.zeros(len(R), dtype=bool)
    for v in M.bordes.values():
        fijo[v] = True
    for _ in range(pasos):
        for f in (0.6, -0.62):
            d = f * (T.laplaciano(R, E, gr) - R)
            d[fijo] = 0
            R = R + d
    return R


def perimetro(P):
    return np.linalg.norm(np.roll(P, -1, 0) - P, axis=1).sum()


def anillos(P, g, objetivo, alarga, r0=0):
    """Escala cada anillo (fila de g) hasta el perímetro objetivo y estira el eje. objetivo/alarga: funciones de t 0..1."""
    n = len(g) - 1
    R = P.copy()
    c = np.array([P[g[j]].mean(0) for j in range(n + 1)])
    acum = c[0].copy()
    for j in range(1, n + 1):
        t = j / n
        acum = acum + (c[j] - c[j - 1]) * (1 + alarga(t))
        A = P[g[j]] - c[j]
        k = max(1.0, objetivo(t) / perimetro(A)) if objetivo(t) else 1.0
        e = float(T.suave(r0, r0 + 0.12, t))
        R[g[j]] = acum + A * (1 + (k - 1) * e)
    return R


def reposo_pantalon(pan, P, sk):
    R = P.copy()
    cad = pan.g['cadera']
    n = len(cad) - 1
    cy = sk.pelvis[1]
    # la culera es más larga que el delantero (al sentarse, la espalda del pantalón necesita unos centímetros más)
    alto = lambda y: 1.065 + 0.075 * T.suave(cy - 0.05, cy + 0.07, y)
    for r in range(n + 1):                                    # cadera: holgura creciente desde la pretina
        t = r / n
        k = 1 + 0.080 * float(T.suave(0.12, 0.7, t))
        A = P[cad[r]]
        R[cad[r]] = np.stack([A[:, 0] * k, cy + (A[:, 1] - cy) * k, T.CINTURA_Z + (A[:, 2] - T.CINTURA_Z) * alto(A[:, 1])], 1)
    ti = pan.g['tiro']
    R[ti, 1] = cy + (P[ti, 1] - cy) * 1.05
    R[ti, 2] = T.CINTURA_Z + (P[ti, 2] - T.CINTURA_Z) * alto(P[ti, 1])
    # pernera con holgura de pantalón de campaña: 8-10 cm más que la pierna en la rodilla y en la pantorrilla, y largo de sobra para que se apile en la bota
    objetivo = lambda t: float(np.interp(t, [0, 0.12, 0.3, 0.47, 0.6, 0.82, 0.93, 1.0], [0.70, 0.655, 0.600, 0.535, 0.520, 0.515, 0.47, 0.36]))
    alarga = lambda t: float(np.interp(t, [0, 0.3, 0.42, 0.6, 0.8, 1.0], [0.07, 0.09, 0.15, 0.16, 0.27, 0.30]))
    for s in 'lr':
        g = pan.g['pierna_' + s]
        d0 = R[g[0]].mean(0) - P[g[0]].mean(0)
        Q = anillos(P, g, objetivo, alarga)
        R[g[1:]] = Q[g[1:]] + d0
    return R


def reposo_camisa(ca, P, sk):
    R = P.copy()
    g = ca.g['tronco']
    cy = sk.spine3[1]
    n = len(g) - 1
    zt = P[g[T.FILA_SISA], 2].mean()
    v = np.unique(g[g >= 0])
    z = P[v, 2]
    k = 1 + 0.055 * T.suave(zt + 0.02, zt - 0.12, z)
    R[v] = np.stack([P[v, 0] * k, cy + (P[v, 1] - cy) * k, zt + (z - zt) * np.where(z < zt, 1.07, 1.0)], 1)
    objetivo = lambda t: float(np.interp(t, [0, 0.12, 0.3, 0.5, 0.62, 0.75, 0.85, 0.93, 1.0], [0.525, 0.455, 0.402, 0.392, 0.352, 0.312, 0.276, 0.238, 0.186]))
    alarga = lambda t: 0.10 + 0.08 * float(T.suave(0.25, 0.5, t)) + 0.05 * float(T.suave(0.6, 0.9, t))
    for s in 'lr':
        m = ca.g['manga_' + s]
        d0 = R[m[0]].mean(0) - P[m[0]].mean(0)
        Q = anillos(P, m, objetivo, alarga)
        R[m[1:]] = Q[m[1:]] + d0
    return R


# ------------------------------------------------------------------ simulación
def pesos_cercanos(P, man, k=8):
    """Pesos de piel para la tela: media de los vértices del cuerpo más cercanos."""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(man.P))
    for i, c in enumerate(man.P):
        kd.insert(Vector(c), i)
    kd.balance()
    W = np.zeros((len(P), man.W.shape[1]))
    for i, c in enumerate(P):
        r = kd.find_n(Vector(c), k)
        w = np.array([1.0 / max(d, 0.004) ** 2 for _, _, d in r])
        W[i] = (man.W[[j for _, j, _ in r]] * w[:, None]).sum(0) / w.sum()
    return W


# ---- simulador propio (hs_tela_sim.c): la de Blender tarda 4-7 s por fotograma con 20.000 vértices y en la pose sentada el
# cuerpo atraviesa el pantalón; esta usa unidades físicas y mueve 77.000 vértices en décimas de segundo.
_lib = None


def lib(dst):
    global _lib
    if _lib is None:
        import ctypes, subprocess
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hs_tela_sim.c')
        so = os.path.join(dst, 'tela.so')
        if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
            tmp = so + f'.{os.getpid()}.tmp~'
            subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', src, '-o', tmp, '-lm'])
            os.replace(tmp, so)
        L = ctypes.CDLL(so)
        d = np.ctypeslib.ndpointer(np.float64, flags='C')
        n = np.ctypeslib.ndpointer(np.int32, flags='C')
        c, f = ctypes.c_int, ctypes.c_double
        L.tela_crea.restype = ctypes.c_void_p
        L.tela_crea.argtypes = [c, d, d, d, c, n, d, d, c, n, d, d, d, c, n, d, c, c, n]
        L.tela_paso.argtypes = [ctypes.c_void_p, d, d, d, d, d, f, c, c, f, f, f, f, f, c]
        L.tela_lee.argtypes = [ctypes.c_void_p, d]
        L.tela_libera.argtypes = [ctypes.c_void_p]
        L.tela_memoria.argtypes = [ctypes.c_void_p, c, n, d]
        L.tela_plastico.argtypes = [ctypes.c_void_p, f, f, f]
        L.tela_curvatura.argtypes = [ctypes.c_void_p, d]
        _lib = L
    return _lib


# física: peso (kg/m²), rigidez a tracción y a cizalla (N/m), flexión (N·m), curvatura a la que se quiebra (1/m)
FISICA = {
    'pantalon': dict(peso=0.24, trac=1800.0, ciz=260.0, flex=4.5e-5, tope=190.0),
    'camisa': dict(peso=0.22, trac=1600.0, ciz=220.0, flex=3.5e-5, tope=200.0),
}


def ternas(F, nv):
    """Vecinos opuestos (a, b, c) en cada vértice b: a y c no comparten cuadro → filas y columnas de la tela."""
    vec = [dict() for _ in range(nv)]
    for q in F:
        for k in range(4):
            a, b, c = q[k - 1], q[k], q[(k + 1) % 4]
            vec[b].setdefault(a, set()).add(c)
            vec[b].setdefault(c, set()).add(a)
    out = []
    for b, d in enumerate(vec):
        ks = list(d)
        usados = set()
        for i, a in enumerate(ks):
            if a in usados:
                continue
            for c in ks[i + 1:]:
                if c in usados or c in d[a]:
                    continue
                out.append((a, b, c))
                usados.update((a, c))
                break
    return np.array(out, dtype=np.int32)


def simular(D, sk, man, base, prenda, pose, k=2, n_quieto=10, n_mov=45, n_fin=45, sub=24, hilos=4, extra=None, ini=None, verboso=True, via=None, roz=0.35):
    """Lleva la prenda desde el reposo hasta la pose. Devuelve posiciones, caras, cuerpo final, matrices de piel."""
    pre = 'pan_' if prenda == 'pantalon' else 'cam_'
    P0, R0, F0 = base[pre + 'P'], base[pre + 'R'], base[pre + 'F']
    F, niv = T.densa(F0, len(P0), k)
    sube = lambda V: T.subir_niveles(V, niv, False)
    P, R = T.subir_niveles(P0, niv), T.subir_niveles(R0, niv)
    pin_ = sube(sujeciones(prenda, {q[6:]: base[q] for q in base.files if q.startswith(pre + 'g_')}, len(P0))[0])
    P = np.where((pin_ > 0.98)[:, None], P, empuja(P, man.bvh(), np.full(len(P), 0.003)))
    Wt = sube(pesos_cercanos(P0, man))
    g = {q[6:]: base[q] for q in base.files if q.startswith(pre + 'g_')}
    pin0, flex0, enc = sujeciones(prenda, g, len(P0))
    pin, fx = sube(pin0), sube(flex0)
    pin = np.where(pin > 0.98, pin0.max(), 0.35 * np.clip(pin, 0, 1) ** 3)
    ph = dict(FISICA[prenda], **(extra or {}))
    # áreas y masas
    q = R[F]
    ar = 0.5 * np.linalg.norm(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]), axis=1)
    A = np.zeros(len(P))
    for c in range(4):
        np.add.at(A, F[:, c], ar / 4)
    masa = A * ph['peso'] * (1 + 0.6 * (fx - 1).clip(0, 2))
    masa[pin >= 1] = 0                                         # sujetos del todo: cinemáticos
    # tela usada: el tejido no queda plano (crece un 0-5 % a rodales de 3-9 cm), más en rodillas, tiro, codos y bajos
    cre = uso(prenda, R, sk) * ph.get('uso', 1.2)
    cre[pin >= 1] = 0
    e = T.aristas(F)
    crece = lambda a, b: 1 + 0.5 * (cre[a] + cre[b])
    Le = np.linalg.norm(R[e[:, 0]] - R[e[:, 1]], axis=1) * crece(e[:, 0], e[:, 1])
    s_enc = sube(enc)                                 # las costuras fruncen un poco
    Le = Le * (1 - np.minimum(s_enc[e[:, 0]], s_enc[e[:, 1]]))
    di = np.concatenate([F[:, [0, 2]], F[:, [1, 3]]])
    Ld = np.linalg.norm(R[di[:, 0]] - R[di[:, 1]], axis=1) * crece(di[:, 0], di[:, 1])
    ei = np.concatenate([e, di]).astype(np.int32)
    eL = np.concatenate([Le, Ld])
    ek = np.concatenate([np.full(len(e), ph['trac']), np.full(len(di), ph['ciz'])])
    te = ternas(F, len(P))
    la = np.linalg.norm(R[te[:, 0]] - R[te[:, 1]], axis=1)
    lc = np.linalg.norm(R[te[:, 2]] - R[te[:, 1]], axis=1)
    fw = np.stack([2 / (la * (la + lc)), 2 / (lc * (la + lc))], 1)
    fk = ph['flex'] * A[te[:, 1]] * fx[te[:, 1]]
    ft = np.full(len(te), ph['tope'])
    TB = np.array([(f[0], f[i], f[i + 1]) for f in man.F for i in range(1, len(f) - 1)], dtype=np.int32)
    # ligas: el largo entre puntos separados 2, 4, 8 y 16 pasos de rejilla no puede pasar del patrón (la tela no es goma)
    li, lL = [], []
    for nom, gg in g.items():
        if gg.ndim < 2:
            continue
        gg = np.where(gg < 0, -1, gg)
        for ln, cer in T.lineas(gg, nom != 'nada'):
            q = R[ln]
            d = np.linalg.norm(q[1:] - q[:-1], axis=1) * crece(ln[1:], ln[:-1])
            ac = np.concatenate([[0], np.cumsum(d)])
            for paso in (1, 2, 4, 8):
                for i in range(0, len(ln) - paso, max(1, paso // 2)):
                    t = ln[i:i + paso + 1]
                    if (t < 0).any():
                        continue
                    li.append((t[0], t[-1]))
                    lL.append((ac[i + paso] - ac[i]) * 1.012)
    li, lL = np.array(li, dtype=np.int32), np.array(lL)
    lb = lib(DIR)
    ctx = lb.tela_crea(len(P), np.ascontiguousarray(P if ini is None else ini), np.ascontiguousarray(R), masa, len(ei), np.ascontiguousarray(ei), eL, ek,
                       len(te), np.ascontiguousarray(te), np.ascontiguousarray(fw), fk, ft, len(li), li, lL, len(man.P), len(TB), np.ascontiguousarray(TB))
    # memoria de arrugas: la tela usada ya trae pliegues marcados; al refinar, se queda con los de la malla anterior
    k0 = memoria(prenda, R, te, sk) * ph.get('mem', 1.35)
    k0[pin[te[:, 1]] >= 1] = 0
    FQ = np.ascontiguousarray(F.astype(np.int32))
    if ini is not None:
        lb.tela_memoria(ctx, len(F), FQ, np.zeros(len(te)))
        ka = np.zeros(len(te))
        lb.tela_curvatura(ctx, ka)
        k0 = 0.92 * np.clip(ka, -230, 230) + 0.25 * k0
    lb.tela_memoria(ctx, len(F), FQ, np.ascontiguousarray(k0))
    L, tp = pose.locales(), pose.tp
    fin = n_quieto + n_mov + n_fin
    t0 = time.time()

    Lv = via.locales() if via is not None else None
    n1 = int(n_mov * 0.55)                                     # con «via»: ida a la otra pose y vuelta (deja arrugas de uso)
    if via is not None:
        n_mov = n1 * 2
        fin = n_quieto + n_mov + n_fin

    def en(f):
        t = np.clip((f - n_quieto) / max(n_mov, 1), 0, 1)
        if Lv is not None:
            if t < 0.5:
                u = t * 2
                S = mezcla(D, Lv, via.tp, float(u * u * (3 - 2 * u)))
            else:
                u = t * 2 - 1
                u = u * u * (3 - 2 * u)
                LL = {b: np.array(a_quat(Lv[b]).slerp(a_quat(L[b]), u).to_matrix()) for b in L}
                S = mezcla(D, LL, via.tp * (1 - u) + tp * u, 1.0)
        else:
            t = t * t * (3 - 2 * t)
            S = mezcla(D, L, tp, float(t))
        return np.ascontiguousarray(man.deforma(S)), np.ascontiguousarray(piel(P, Wt, S)), S
    if ini is not None:                                        # refinar: el cuerpo ya está en la pose
        n_quieto, n_mov = 0, 0
        fin = n_fin
        S = mezcla(D, L, tp, 1.0)
        B0 = np.ascontiguousarray(man.deforma(S))
        S0, SM, B1 = np.ascontiguousarray(piel(P, Wt, S)), S, B0
        S1 = S0
    else:
        B0, S0, _ = en(0)
    X = P.copy()
    esp = 0.0045 if k <= 2 else 0.0032
    for f in range(1, fin + 1):
        if ini is None and f <= n_quieto + n_mov + 1:
            B1, S1, SM = en(f)
        amort = 1.5 if f < n_quieto + n_mov + n_fin * 0.4 else 6.0      # al final se asienta
        lb.tela_paso(ctx, B0, B1, S0, S1, pin, 1 / 30, sub, 1, 0.0028, roz, amort, esp, ph.get('grav', 9.81), hilos)
        B0, S0 = B1, S1
        if ini is None and f > n_quieto:
            lb.tela_plastico(ctx, ph.get('fluye', 45.0), ph.get('ritmo', 0.10), 220.0)
        if verboso and (f in (1, 10) or f % 25 == 0):
            lb.tela_lee(ctx, X)
            est = np.linalg.norm(X[e[:, 0]] - X[e[:, 1]], axis=1) / Le
            print(f'fot {f} {time.time() - t0:.1f} s  estirado p50 {np.median(est):.3f} p99 {np.quantile(est, .99):.3f} máx {est.max():.2f}', flush=True)
    lb.tela_lee(ctx, X)
    lb.tela_libera(ctx)
    return X, F, B1, SM, S1


def memoria(prenda, R, te, sk):
    """Curvatura de reposo de cada terna: arrugas de uso cruzadas al miembro (3-5 cm entre sí, algo en diagonal) y pliegues
    largos más suaves. Fuertes en codo, corva, tiro, bajos y antebrazo; casi nada en la espalda."""
    b = te[:, 1]
    n = len(R)
    ax = np.tile([0, 0, -1.0], (n, 1))
    z = np.zeros(n)
    if prenda == 'pantalon':
        for s, sg in (('l', 1), ('r', -1)):
            Hp, K, A, _ = sk.leg[s]
            m = R[:, 0] * sg > 0
            z[m] = np.maximum(z[m], np.exp(-((R[m, 2] - K[2]) / 0.10) ** 2))
            z[m] = np.maximum(z[m], 1.0 * np.exp(-((R[m, 2] - 0.25) / 0.13) ** 2))
            G = np.array([Hp[0] * 0.55, Hp[1] - 0.05, Hp[2] - 0.07])
            z = np.maximum(z, 0.9 * np.exp(-((R - G) ** 2).sum(1) / 0.12 ** 2))
        base = 0.30
    else:
        for s, sg in (('l', 1), ('r', -1)):
            A, E, H, _ = sk.arm[s]
            m = R[:, 0] * sg > 0.17
            u, v = (E - A) / np.linalg.norm(E - A), (H - E) / np.linalg.norm(H - E)
            w = T.suave(-0.05, 0.05, (R[m] - E) @ u)[:, None]
            a_ = u * (1 - w) + v * w
            ax[m] = a_ / np.linalg.norm(a_, axis=1, keepdims=True)
            z = np.maximum(z, np.exp(-((R - E) ** 2).sum(1) / 0.11 ** 2))
            z = np.maximum(z, 0.95 * np.exp(-((R - (E * 0.4 + H * 0.6)) ** 2).sum(1) / 0.10 ** 2))
            z = np.maximum(z, 0.7 * np.exp(-((R - (A + (E - A) * 0.2 + np.array([-0.03 * sg, 0, -0.05]))) ** 2).sum(1) / 0.10 ** 2))
        base = np.where(np.abs(R[:, 0]) > 0.19, 0.35, 0.12)
    amp = base + (1 - base) * np.clip(z, 0, 1)
    # ruido estirado alrededor del miembro: se comprime la coordenada a lo largo del eje
    al = (R * ax).sum(1)
    per = R - ax * al[:, None]
    tw = 0.25 * HF.fbm3(R, 5.0, 2, 71)                                       # diagonales suaves
    Q = per * 1.0 + ax * ((al + tw * 0.12) * 2.9)[:, None]
    f1 = HF.vnoise3(Q, 11.0, 31) + 0.7 * HF.vnoise3(Q, 19.0, 37)
    f1 = np.sign(f1) * np.abs(f1) ** 0.8
    Q2 = per * 2.2 + ax * al[:, None]
    f2 = HF.vnoise3(Q2, 9.0, 41) + 0.5 * HF.vnoise3(Q2, 17.0, 43)
    d = R[te[:, 2]] - R[te[:, 0]]
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    c2 = np.clip((d * ax[b]).sum(1) ** 2, 0, 1)
    k = amp[b] * (115.0 * f1[b] * c2 + 55.0 * f2[b] * (1 - c2))
    # pliegues grandes: ondas de 4 a 8 cm donde la prenda se dobla siempre (ingle, corva, axila, sangría del codo, bajos)
    for w, fase, eje in pliegues(prenda, R, sk):
        j = np.nonzero(w[b] > 0.02)[0]
        c = (d[j] * eje[b[j]]).sum(1) ** 2
        k[j] += w[b[j]] * np.cos(fase[b[j]]) * c
    return k


def pliegues(prenda, R, sk):
    """Lista de (curvatura 1/m, fase rad, dirección en que ondula) por vértice."""
    n = len(R)
    n1, n2 = HF.fbm3(R, 9.0, 2, 101), HF.fbm3(R, 14.0, 2, 103)
    vivo = lambda sem: np.clip(0.80 + 1.1 * HF.fbm3(R, 11.0, 2, sem), 0.15, 1.5)       # unos marcan más que otros
    out = []

    def abanico(C, rad, r0, r1, veces, amp, sem, plano):
        # rayos que salen de C dentro del plano dado (dos vectores): la onda va alrededor del punto
        a, c = plano
        q = R - C
        u, v = q @ a, q @ c
        rr = np.hypot(u, v)
        th = np.arctan2(v, u)
        w = T.suave(r0 * 0.4, r0, rr) * T.suave(r1, r1 * 0.45, rr) * T.suave(0.008, 0.055, np.abs(R[:, 0])) * np.exp(-((q @ np.cross(a, c)) / rad) ** 2)
        lam = np.maximum(2 * math.pi * rr / veces, 0.02)
        eje = (-np.sin(th))[:, None] * a + np.cos(th)[:, None] * c
        out.append((amp * w * vivo(sem) * np.clip(0.055 / lam, 0.4, 1.3), th * veces + 2.2 * n1, eje))

    def aros(C, ax, lam, amp, w, sem, sesgo=0.0, lado=None):
        # ondas cruzadas al miembro, algo en V o en diagonal
        ax = ax / np.linalg.norm(ax)
        q = R - C
        s_ = q @ ax
        if lado is not None:
            s_ = s_ + sesgo * (q @ lado)
        out.append((amp * w * vivo(sem), 2 * math.pi * s_ / lam + 2.6 * n2 + 1.7 * n1, np.tile(ax, (n, 1))))
    X, Y, Z_ = np.eye(3)
    if prenda == 'pantalon':
        for s, sg in (('l', 1), ('r', -1)):
            Hp, K, A, _ = sk.leg[s]
            m = (R[:, 0] * sg > 0).astype(float)
            det = T.suave(-0.02, 0.05, R[:, 1] - K[1])                                     # detrás de la rodilla
            dz = R[:, 2] - K[2]
            aros(K, Z_, 0.050, 150.0, m * np.exp(-(dz / 0.095) ** 2) * (0.25 + 0.75 * det), 111 + sg, 0.35 * sg, X)
            aros(K, Z_, 0.085, 60.0, m * np.exp(-((dz - 0.16) / 0.10) ** 2), 115 + sg, 0.9 * sg, X)       # diagonales del muslo
            aros(K, Z_, 0.058, 135.0, m * np.exp(-((R[:, 2] - 0.285) / 0.085) ** 2), 119 + sg, 0.25 * sg, X + 0 * Y)
            G = np.array([0.035 * sg, Hp[1] - 0.07, Hp[2] - 0.075])                          # ingle, delante
            abanico(G, 0.11, 0.035, 0.18, 11.0, 125.0, 123 + sg, (X * sg, Z_))
            G = np.array([0.045 * sg, Hp[1] + 0.09, Hp[2] - 0.12])                            # y bajo la nalga
            abanico(G, 0.09, 0.035, 0.17, 9.0, 85.0, 127 + sg, (X * sg, Z_))
    else:
        for s, sg in (('l', 1), ('r', -1)):
            A, E, H, _ = sk.arm[s]
            u, v = (E - A) / np.linalg.norm(E - A), (H - E) / np.linalg.norm(H - E)
            m = T.suave(0.16, 0.20, R[:, 0] * sg)
            de = np.linalg.norm(R - E, axis=1)
            den = T.suave(0.03, -0.03, R[:, 1] - E[1])                                          # sangría: la cara de delante
            aros(E, u * 0.5 + v * 0.5, 0.043, 165.0, m * np.exp(-(de / 0.085) ** 2) * (0.35 + 0.65 * den), 131 + sg, 0.45, Y)
            M = E * 0.35 + H * 0.65
            aros(M, v, 0.050, 130.0, m * np.exp(-(np.linalg.norm(R - M, axis=1) / 0.085) ** 2), 135 + sg, 0.5, Y)
            M = A * 0.45 + E * 0.55
            aros(M, u, 0.085, 60.0, m * np.exp(-(np.linalg.norm(R - M, axis=1) / 0.10) ** 2), 139 + sg, 1.0, Y)
            for y, ap in ((-0.055, 1.0), (0.075, 0.85)):                                           # axila, por el pecho y por la espalda
                G = A + (E - A) * 0.10 + np.array([-0.045 * sg, y, -0.075])
                abanico(G, 0.085, 0.030, 0.17, 11.0, 125.0 * ap, 143 + sg + int(y * 100), (X * sg, Z_))
    return out


def uso(prenda, R, sk):
    n1 = HF.fbm3(R, 13.0, 2, 5)
    n2 = HF.fbm3(R, 27.0, 2, 9)
    base = np.clip(0.35 + 0.9 * n1 + 0.7 * n2, 0, 1.3)
    z = np.zeros(len(R))
    if prenda == 'pantalon':
        for s in 'lr':
            Hp, K, A, _ = sk.leg[s]
            z = np.maximum(z, np.exp(-((R[:, 2] - K[2]) / 0.10) ** 2))
            z = np.maximum(z, 0.9 * np.exp(-((R[:, 2] - 0.27) / 0.08) ** 2))
            G = np.array([Hp[0] * 0.6, Hp[1] - 0.05, Hp[2] - 0.08])
            z = np.maximum(z, np.exp(-((R - G) ** 2).sum(1) / 0.11 ** 2))
        return base * (0.022 + 0.032 * z)
    for s in 'lr':
        A, E, H, _ = sk.arm[s]
        z = np.maximum(z, np.exp(-((R - E) ** 2).sum(1) / 0.10 ** 2))
        z = np.maximum(z, 0.7 * np.exp(-((R - (E + H) / 2) ** 2).sum(1) / 0.08 ** 2))
    manga = np.abs(R[:, 0]) > 0.2
    return base * np.where(manga, 0.020 + 0.030 * z, 0.008)


def sujeciones(prenda, g, n):
    """Por vértice bajo: sujeción (0..1), rigidez a flexión relativa (capas y refuerzos) y encogido de las costuras."""
    pin, fx, enc = np.zeros(n), np.ones(n), np.zeros(n)
    if prenda == 'pantalon':
        c = g['cadera']
        O = c.shape[1] // 2
        pin[c[:3].ravel()] = 1
        fx[c[:4].ravel()] = 6
        for col in (0, O // 2, O, O + O // 2):                 # bragueta, costados y tiro trasero
            enc[c[:, col]] = 0.02
            fx[c[:, col]] = np.maximum(fx[c[:, col]], 3)
        fx[g['tiro']] = 3
        for s in 'lr':
            m = g['pierna_' + s]
            pin[m[-1]] = 1
            fx[m[-2:].ravel()] = 3
            for col in (O // 2, O + (m.shape[1] - O) // 2):    # costura de fuera y de la entrepierna
                enc[m[:, col]] = 0.025
                fx[m[:, col]] = 3
            # refuerzo de rodilla (doble capa) delante
            f0, f1 = int(len(m) * 0.33), int(len(m) * 0.62)
            for r in range(f0, f1 + 1):
                fx[m[r, 2:O // 2 - 2]] = np.maximum(fx[m[r, 2:O // 2 - 2]], 2.2)
    else:
        t = g['tronco']
        pin[t[-5:].ravel()] = 1                                # metida en el pantalón
        pin[g['cuello'][1:].ravel()] = 1
        fx[g['cuello'].ravel()] = 5
        for s in 'lr':
            m = g['manga_' + s]
            pin[m[-1]] = 1
            fx[m[-4:].ravel()] = 4                             # puño
            fx[m[0]] = 3
            enc[m[0]] = 0.02
            N = m.shape[1]
            for col in (T.COL_MANGA, N - T.COL_MANGA):
                enc[m[:, col]] = 0.02
                fx[m[:, col]] = 2.5
    return pin, fx, enc


def pose_de(D, dst, nombre):
    if nombre == 'reposo':
        return Pose(D)
    if nombre == 'sentada':
        return pose_sentada(D)
    if nombre == 'pie':
        return pose_pie(D)
    if nombre == 'honda':
        return pose_honda(D)
    if nombre == 'atras':
        return pose_atras(D)
    if nombre == 'fusil':
        return pose_fusil(D, dst)
    return cargar_pose(D, os.path.join(dst, 'poses.json'), nombre)


if __name__ == '__main__':
    dst = arg('--dir', os.path.join(RAIZ, 'tools', 'characters', '_cache', 'tela'))
    DIR = dst
    bpy.ops.wm.read_factory_settings(use_empty=True)
    D = HB.Data(faces={'f1': HB.FACES['f1']})
    sk = HF.Skel(D.J)
    paso = arg('--paso', 'base')
    man = Maniqui(D, sk, arg('--prenda', 'pantalon') if paso == 'sim' else None)
    if paso == 'base':
        paso_base(D, sk, man, dst)
    elif paso == 'sim':
        base = np.load(os.path.join(dst, 'base.npz'))
        prenda, pose, k = arg('--prenda', 'pantalon'), arg('--pose', 'sentada'), int(arg('--k', 2))
        ex = {q.split('=')[0]: float(q.split('=')[1]) for q in arg('--fisica', '').split(',') if q}
        ini = None
        if k == 4:                                             # parte del resultado a mitad de resolución
            ki = np.load(os.path.join(dst, f"sim_{prenda}_{pose}_k2{arg('--sufijo', '')}.npz"))
            _, niv = T.densa(base[('pan_' if prenda == 'pantalon' else 'cam_') + 'F'], len(base[('pan_' if prenda == 'pantalon' else 'cam_') + 'P']), 4)
            ini = np.ascontiguousarray(T.subir_niveles(ki['P'], niv[1:]))
        X, F, cu, S, X0 = simular(D, sk, man, base, prenda, pose_de(D, dst, pose), k=k, extra=ex, ini=ini, hilos=int(arg('--hilos', 1)),
                                  n_mov=int(arg('--mov', 45)), n_fin=int(arg('--fin', 45)), sub=int(arg('--sub', 40)),
                                  via=pose_de(D, dst, arg('--via')) if arg('--via') else None, roz=float(arg('--roz', 0.35)))
        np.savez_compressed(os.path.join(dst, f"sim_{prenda}_{pose}_k{k}{arg('--sufijo', '')}.npz"), P=X, F=F, cuerpo=cu,
                            cuerpo_F=np.array([(list(f) + [-1])[:4] if len(f) == 3 else list(f)[:4] for f in man.F]), S=S, P0=X0)
        print('SIM OK')
