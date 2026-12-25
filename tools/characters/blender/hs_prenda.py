# Battle de Barrio - de la tela simulada a la prenda del juego: huesos auxiliares, pesos ajustados contra las poses
# simuladas, geometría baja con los pliegues, forma «flexionada» por vértice, patrón plano (UV) y atlas.
#
# Solo numpy (vale dentro de Blender y con python3 -I). Entrada: DIR/base.npz y DIR/sim_*.npz (hs_tela_sim.py).
# Salida: DIR/prenda.npz (ver guardar()), que leen hs_uniforme.py (mallas para el GLB) y tex_uniforme.py (texturas).
import os, sys, math, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hs_tela as T
import hs_fields as HF

# ------------------------------------------------------------------ huesos auxiliares (nombres del motor de movimiento)
# tipo 'medio': gira la mitad del giro local de `sigue` (corrector de la articulación); hijo de `padre`.
# tipo 'giro':  acompaña a `padre` pero con una fracción de la torsión sobre su eje (de la suya: f - 1; de la mano: f).
AUX = []
for _s in ('l', 'r'):
    AUX += [('corr_shoulder_' + _s, 'clavicle_' + _s, 'upperarm_' + _s, 'medio', 0.5),
            ('corr_elbow_' + _s, 'upperarm_' + _s, 'lowerarm_' + _s, 'medio', 0.5),
            ('corr_hip_' + _s, 'pelvis', 'thigh_' + _s, 'medio', 0.5),
            ('corr_knee_' + _s, 'thigh_' + _s, 'calf_' + _s, 'medio', 0.5),
            ('upperarm_twist_01_' + _s, 'upperarm_' + _s, 'upperarm_' + _s, 'giro_propio', -0.6),
            ('thigh_twist_01_' + _s, 'thigh_' + _s, 'thigh_' + _s, 'giro_propio', -0.6),
            ('lowerarm_twist_01_' + _s, 'lowerarm_' + _s, 'hand_' + _s, 'giro_hijo', 0.34),
            ('lowerarm_twist_02_' + _s, 'lowerarm_' + _s, 'hand_' + _s, 'giro_hijo', 0.67)]


def q_de(R):
    m = np.asarray(R)
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2
        q = [0, 0, 0, 0]
        q[0] = (m[k, j] - m[j, k]) / s
        q[1 + i] = 0.25 * s
        q[1 + j] = (m[j, i] + m[i, j]) / s
        q[1 + k] = (m[k, i] + m[i, k]) / s
    q = np.array(q)
    q /= np.linalg.norm(q)
    return q if q[0] >= 0 else -q


def r_de(eje, ang):
    x, y, z = eje
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s], [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def fraccion(R, f):
    q = q_de(R)
    s = np.linalg.norm(q[1:])
    if s < 1e-9:
        return np.eye(3)
    return r_de(q[1:] / s, 2 * math.atan2(s, q[0]) * f)


def torsion(R, eje, f):
    """Rotación sobre `eje` igual a la fracción f de la torsión de R."""
    q = q_de(R)
    a = 2 * math.atan2(float(q[1:] @ eje), q[0])
    a = (a + math.pi) % (2 * math.pi) - math.pi
    return r_de(eje, a * f)


def con_auxiliares(D, S):
    """Añade a las matrices de piel (nb,4,4) las de los huesos auxiliares."""
    out = [S]
    G = lambda b: S[D.bidx[b]][:3, :3]
    for nom, padre, sigue, tipo, f in AUX:
        h = np.asarray(D.J[sigue if tipo == 'medio' else padre][0])
        Gp, Gs = G(padre), G(sigue)
        if tipo == 'medio':
            R = Gp @ fraccion(Gp.T @ Gs, f)
        else:
            base = padre if tipo == 'giro_propio' else padre
            eje = np.asarray(D.J[hijo_de(padre)][0]) - np.asarray(D.J[padre][0])
            eje /= np.linalg.norm(eje)
            if tipo == 'giro_propio':
                abuelo = G(D.parents[padre])
                R = Gp @ torsion(abuelo.T @ Gp, eje, f)
            else:
                R = Gp @ torsion(Gp.T @ Gs, eje, f)
        M = np.eye(4)
        M[:3, :3] = R
        Sp = S[D.bidx[padre]]
        M[:3, 3] = Sp[:3, :3] @ h + Sp[:3, 3] - R @ h
        out.append(M[None])
    return np.concatenate(out)


def hijo_de(b):
    s = b[-2:]
    return {'upperarm': 'lowerarm', 'lowerarm': 'hand', 'thigh': 'calf', 'calf': 'foot'}[b[:-2]] + s


# ------------------------------------------------------------------ piel
def matrices(W, S):
    return np.tensordot(W, S[:, :3, :], axes=(1, 0))


def posar(P, W, S):
    M = matrices(W, S)
    return np.einsum('nij,nj->ni', M[:, :, :3], P) + M[:, :, 3]


def desposar(X, W, S):
    M = matrices(W, S)
    return np.linalg.solve(M[:, :, :3], (X - M[:, :, 3])[..., None])[..., 0]


def girar(N, W, S):
    M = matrices(W, S)[:, :, :3]
    n = np.einsum('nij,nj->ni', M, N)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def desgirar(N, W, S):
    """Normal de reposo que, girada con la matriz de piel (como hace three), da exactamente N."""
    M = matrices(W, S)[:, :, :3]
    n = np.linalg.solve(M, N[..., None])[..., 0]
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


# ------------------------------------------------------------------ mínimos cuadrados
def grad_conj(A, b, x, it=40):
    r = b - A(x)
    p = r.copy()
    rs = (r * r).sum(0)
    for _ in range(it):
        Ap = A(p)
        al = rs / np.maximum((p * Ap).sum(0), 1e-30)
        x = x + p * al
        r = r - Ap * al
        rn = (r * r).sum(0)
        p = r + p * (rn / np.maximum(rs, 1e-30))
        rs = rn
    return x


def ajustar_baja(X, F0, n0, idx, w, reg=0.02):
    """Vértices bajos cuya interpolación bilineal aproxima la densa X (la silueta conserva los pliegues sin escalones)."""
    E = T.aristas(F0)
    gr = np.bincount(E.ravel(), minlength=n0)

    def B(x):
        return (x[idx] * w[..., None]).sum(1)

    def Bt(y):
        o = np.zeros((n0, y.shape[1]))
        for k in range(4):
            np.add.at(o, idx[:, k], y * w[:, k:k + 1])
        return o
    esc = Bt(np.ones((len(X), 1))).mean()

    def A(x):
        L = x - T.laplaciano(x, E, gr)
        L = L - T.laplaciano(L, E, gr)
        return Bt(B(x)) + reg * esc * L
    return grad_conj(A, Bt(X), X[:n0].copy())


def simplex(V):
    """Proyección de cada fila al simplex (>= 0, suma 1)."""
    U = -np.sort(-V, axis=1)
    c = np.cumsum(U, axis=1) - 1
    k = np.arange(1, V.shape[1] + 1)
    ok = U - c / k > 0
    r = ok.shape[1] - 1 - np.argmax(ok[:, ::-1], axis=1)
    t = c[np.arange(len(V)), r] / (r + 1)
    return np.maximum(V - t[:, None], 0)


def ajustar_pesos(V, Xs, Ss, Ns, W0, cand, lam=0.02, it=250, tang=0.08):
    """Pesos (n, nb) que llevan V a cada pose Xs[p] con las matrices Ss[p]; W0 es la referencia (regularización) y cand
    (n, nb) los huesos permitidos. Lo que cuenta es la distancia a la superficie: el deslizamiento de la tela a lo largo de sí
    misma pesa solo `tang`. Gradiente proyectado acelerado, vértice a vértice."""
    n, nb = W0.shape
    usados = np.nonzero(cand.any(0))[0]
    K = len(usados)
    H = np.zeros((n, K, K))
    b = np.zeros((n, K))
    Vh = np.c_[V, np.ones(n)]
    for X, S, N in zip(Xs, Ss, Ns):
        A = np.einsum('kij,nj->nik', S[usados][:, :3, :], Vh)          # (n, 3, K)
        An, r2 = np.einsum('ni,nik->nk', N, A), tang
        H += (1 - r2) * An[:, :, None] * An[:, None, :] + r2 * np.einsum('nik,nil->nkl', A, A)
        b += (1 - r2) * An * (N * X).sum(1, keepdims=True) + r2 * np.einsum('nik,ni->nk', A, X)
        # invariancia a traslación: el simplex la da
    esc = 0.01 * len(Xs)                                       # m²: separación típica entre huesos
    H += lam * esc * np.eye(K)
    b += lam * esc * W0[:, usados]
    c = cand[:, usados]
    L = np.linalg.norm(H, axis=(1, 2)) + 1e-9
    x = np.where(c, W0[:, usados], 0)
    x = simplex(np.where(c, x, -1e3))
    y, t = x.copy(), 1.0
    for _ in range(it):
        g = np.einsum('nkl,nl->nk', H, y) - b
        z = simplex(np.where(c, y - g / L[:, None], -1e3))
        tn = 0.5 * (1 + math.sqrt(1 + 4 * t * t))
        y = z + (t - 1) / tn * (z - x)
        x, t = z, tn
    W = np.zeros((n, nb))
    W[:, usados] = x
    return W


def podar(W, m=4):
    i = np.argsort(-W, axis=1)[:, m:]
    W = W.copy()
    np.put_along_axis(W, i, 0, axis=1)
    W[W < 0.004] = 0
    return W / W.sum(1, keepdims=True)


def suavizar_pesos(W, E, it, k=0.5):
    gr = np.bincount(E.ravel(), minlength=len(W))
    for _ in range(it):
        W = W + k * (T.laplaciano(W, E, gr) - W)
    return W


# ------------------------------------------------------------------ conductores: qué articulación mezcla cada vértice
# k = mix de dos conductores de su miembro. flex = (hombro/cadera izq, codo/rodilla izq, idem der); signo + brazos, - piernas.
def conductores(P, tag, sk):
    n = len(P)
    f = np.zeros((n, 4))
    for i in range(n):
        t = tag[i]
        x = P[i]
        if t.startswith('manga') or t in ('tronco', 'cuello'):
            for j, s in enumerate('lr'):
                A, E, H, _ = sk.arm[s]
                if t.startswith('manga') and not t.endswith(s):
                    continue
                Lu = np.linalg.norm(E - A)
                a = (x - A) @ (E - A) / Lu
                u = float(T.suave(Lu * 0.35, Lu * 0.80, a))       # del hombro al codo
                if t.startswith('manga'):
                    f[i, 2 * j], f[i, 2 * j + 1] = 1 - u, u
                else:
                    lado = x[0] * (1 if s == 'l' else -1)
                    f[i, 2 * j] = float(T.suave(0.02, 0.17, lado)) * float(T.suave(1.10, 1.24, x[2]))
                    if t == 'cuello':
                        f[i, 2 * j] = 0
        else:
            for j, s in enumerate('lr'):
                H, K, A, _ = sk.leg[s]
                if t.startswith('pierna') and not t.endswith(s):
                    continue
                u = float(T.suave(K[2] + 0.22, K[2] + 0.06, x[2]))
                if t.startswith('pierna'):
                    f[i, 2 * j], f[i, 2 * j + 1] = -(1 - u), -u
                else:
                    lado = x[0] * (1 if s == 'l' else -1)
                    f[i, 2 * j] = -float(np.clip(0.5 + lado / 0.10, 0, 1)) * float(T.suave(T.CINTURA_Z - 0.025, T.CINTURA_Z - 0.08, x[2]))
    return f


# ------------------------------------------------------------------ montaje
class Prendas:
    """Pantalón y camisa unidos en una sola malla baja, con sus densas simuladas en cada pose."""

    def __init__(self, dst, D, sk):
        self.dst, self.D, self.sk = dst, D, sk
        b = np.load(os.path.join(dst, 'base.npz'))
        self.b = b
        np_, nc = len(b['pan_P']), len(b['cam_P'])
        self.n0, self.npan = np_ + nc, np_
        self.F = np.concatenate([b['pan_F'], b['cam_F'] + np_])
        self.pieza = np.concatenate([b['pan_pz'], b['cam_pz']])
        self.P0 = np.concatenate([b['pan_P'], b['cam_P']])
        self.R0 = np.concatenate([b['pan_R'], b['cam_R']])
        self.g = {}
        for pre, off in (('pan', 0), ('cam', np_)):
            for q in b.files:
                if q.startswith(pre + '_g_'):
                    v = b[q]
                    self.g[q[6:]] = np.where(v < 0, -1, v + off)
        tag = np.empty(self.n0, dtype=object)
        for k in ('cadera', 'tiro', 'pierna_l', 'pierna_r', 'cuello', 'tronco', 'manga_l', 'manga_r'):
            v = self.g[k][1:] if k.startswith(('pierna', 'manga')) else self.g[k]
            tag[v[v >= 0].ravel()] = k
        tag[self.g['tiro']] = 'tiro'
        self.tag = tag.astype(str)
        # densa anidada (k = 4) con sus pesos bilineales respecto a la baja
        FD, niv = T.densa(self.F, self.n0, 4)
        idx, w = np.arange(self.n0)[:, None].repeat(4, 1), np.tile([1.0, 0, 0, 0], (self.n0, 1))
        M = np.eye(1)
        self.FD, self.niv = FD, niv
        self.nD = niv[-1][1]
        # (cuadro bajo, s, t) de cada vértice denso → índices y pesos
        self.idx, self.w = self._param()
        self.E = T.aristas(self.F)
        self.nombres = list(D.bones) + [a[0] for a in AUX]

    def _param(self):
        """Los cuadros densos salen ordenados: cuadro bajo · 4 · 4. Coordenadas (s, t) de cada esquina densa."""
        nq = len(self.F)
        st = np.zeros((16, 4, 2))
        for a in range(4):
            i1, j1 = a // 2, a % 2
            for c in range(4):
                i2, j2 = c // 2, c % 2
                s0, t0 = i1 / 2 + i2 / 4, j1 / 2 + j2 / 4
                st[a * 4 + c] = [[s0, t0], [s0 + .25, t0], [s0 + .25, t0 + .25], [s0, t0 + .25]]
        self.q_de = np.repeat(np.arange(nq), 16)
        self.st = np.tile(st, (nq, 1, 1))
        q = np.zeros(self.nD, dtype=np.int64)
        s = np.zeros((self.nD, 2))
        for k in range(4):
            q[self.FD[:, k]] = self.q_de
            s[self.FD[:, k]] = self.st[:, k]
        a, b = s[:, 0], s[:, 1]
        return self.F[q], np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], 1)

    def sim(self, pan, cam, k=4):
        """Densa (o a media resolución) de las dos prendas en una pose cada una, ordenada como self.FD."""
        a = np.load(os.path.join(self.dst, f'sim_pantalon_{pan}_k{k}.npz'))
        c = np.load(os.path.join(self.dst, f'sim_camisa_{cam}_k{k}.npz'))
        return self.unir(a['P'], c['P'], k), con_auxiliares(self.D, a['S']), con_auxiliares(self.D, c['S'])

    def unir(self, a, c, k):
        """Reordena: la densa de la malla unida intercala vértices de las dos prendas en otro orden que cada una por separado."""
        if not hasattr(self, '_ord'):
            self._ord = {}
        if k not in self._ord:
            b = self.b
            res = []
            for F0, n in ((b['pan_F'], self.npan), (b['cam_F'], self.n0 - self.npan)):
                res.append(T.densa(F0, n, k)[0])
            FU = T.densa(self.F, self.n0, k)[0]
            nu = FU.max() + 1
            o = np.zeros(nu, dtype=np.int64)
            m = len(res[0])
            na = res[0].max() + 1
            o[FU[:m]] = res[0]
            o[FU[m:]] = res[1] + na
            self._ord[k] = o
        return np.concatenate([a, c])[self._ord[k]]


def pesos_de_partida(pr):
    D, sk = pr.D, pr.sk
    bv = D.body_vi
    P, W = D.co[bv], D.W[bv].astype(np.float64)
    ojo = [D.bidx[b[0]] for b in D.FACE_BONES]
    W[:, D.bidx['Head']] += W[:, ojo].sum(1)
    W[:, ojo] = 0
    out = np.zeros((pr.n0, W.shape[1]))
    X = pr.P0
    for a in range(0, len(X), 512):
        d = np.linalg.norm(X[a:a + 512, None] - P[None], axis=2)
        i = np.argpartition(d, 10, axis=1)[:, :10]
        dd = np.take_along_axis(d, i, 1)
        w = 1 / np.maximum(dd, 0.006) ** 2
        out[a:a + 512] = (W[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
    # las mangas no llevan peso de dedos; los bajos no llevan pie
    for s in 'lr':
        dedos = [D.bidx[b] for b in D.bones if b.endswith('_' + s) and b.split('_')[0] in ('thumb', 'index', 'middle', 'ring', 'pinky')]
        out[:, D.bidx['hand_' + s]] += out[:, dedos].sum(1)
        out[:, dedos] = 0
        out[:, D.bidx['foot_' + s]] += out[:, D.bidx['ball_' + s]]
        out[:, D.bidx['ball_' + s]] = 0
        pie = D.bidx['foot_' + s]
        out[:, D.bidx['calf_' + s]] += out[:, pie]             # la goma del bajo va con la caña, no con el pie
        out[:, pie] = 0
    out = suavizar_pesos(out, pr.E, 6)
    W = np.concatenate([out, np.zeros((pr.n0, len(AUX)))], 1)
    ix = {n: i for i, n in enumerate(pr.nombres)}

    def pasar(de, a, f):
        q = np.minimum(W[:, ix[de]], f * W[:, ix[de]])
        W[:, ix[de]] -= q
        W[:, ix[a]] += q
    for s in 'lr':
        A, E, H, _ = sk.arm[s]
        Hp, K, An, _ = sk.leg[s]
        su = (X - A) @ (E - A) / np.linalg.norm(E - A)
        Lu = np.linalg.norm(E - A)
        sl = (X - E) @ (H - E) / np.linalg.norm(H - E)
        Ll = np.linalg.norm(H - E)
        ce = np.exp(-(np.where(sl > 0, sl, su - Lu) / 0.045) ** 2) * 0.65
        pasar('upperarm_' + s, 'corr_elbow_' + s, ce)
        pasar('lowerarm_' + s, 'corr_elbow_' + s, ce)
        cs = np.exp(-(su / 0.07) ** 2) * 0.55
        for b in ('clavicle_' + s, 'upperarm_' + s, 'spine_03'):
            pasar(b, 'corr_shoulder_' + s, cs * (1 if b != 'spine_03' else 0.4) * (X[:, 0] * (1 if s == 'l' else -1) > 0.08))
        pasar('upperarm_' + s, 'upperarm_twist_01_' + s, np.clip(1.15 - su / Lu * 1.6, 0, 0.9))
        t = np.clip(sl / Ll, 0, 1)
        pasar('lowerarm_' + s, 'lowerarm_twist_01_' + s, np.clip(1 - np.abs(t - 0.42) / 0.33, 0, 1))
        pasar('lowerarm_' + s, 'lowerarm_twist_02_' + s, np.clip((t - 0.45) / 0.3, 0, 1))
        zk = X[:, 2] - K[2]
        ck = np.exp(-(zk / 0.055) ** 2) * 0.65
        pasar('thigh_' + s, 'corr_knee_' + s, ck)
        pasar('calf_' + s, 'corr_knee_' + s, ck)
        zh = X[:, 2] - Hp[2]
        m = (X[:, 0] * (1 if s == 'l' else -1) > -0.01) & (np.abs(X[:, 0]) < 0.3)
        ch = np.exp(-(zh / 0.10) ** 2) * 0.55 * m
        pasar('thigh_' + s, 'corr_hip_' + s, ch)
        pasar('pelvis', 'corr_hip_' + s, ch * 0.5)
        pasar('thigh_' + s, 'thigh_twist_01_' + s, np.clip(0.9 + zh / 0.28, 0, 0.8))
    return W / W.sum(1, keepdims=True)


def candidatos(pr, W):
    ix = {n: i for i, n in enumerate(pr.nombres)}
    c = np.zeros_like(W, dtype=bool)
    for s in 'lr':
        m = np.array([t.startswith('manga_' + s) for t in pr.tag])
        for b in ('spine_03', 'clavicle_', 'upperarm_', 'lowerarm_', 'hand_', 'corr_shoulder_', 'corr_elbow_', 'upperarm_twist_01_',
                  'lowerarm_twist_01_', 'lowerarm_twist_02_'):
            c[m, ix[b if b[-1] != '_' else b + s]] = True
        m = np.array([t.startswith('pierna_' + s) for t in pr.tag])
        for b in ('pelvis', 'thigh_', 'calf_', 'corr_hip_', 'corr_knee_', 'thigh_twist_01_'):
            c[m, ix[b if b[-1] != '_' else b + s]] = True
        m = np.isin(pr.tag, ('cadera', 'tiro'))
        for b in ('pelvis', 'spine_01', 'thigh_', 'corr_hip_', 'thigh_twist_01_'):
            c[m, ix[b if b[-1] != '_' else b + s]] = True
        m = np.isin(pr.tag, ('tronco',))
        for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'clavicle_', 'upperarm_', 'corr_shoulder_', 'upperarm_twist_01_'):
            c[m, ix[b if b[-1] != '_' else b + s]] = True
    m = pr.tag == 'cuello'
    for b in ('spine_03', 'neck_01', 'Head'):
        c[m, ix[b]] = True
    # nada de huesos lejanos: solo donde el peso de partida, muy difundido, los alcanza
    dif = suavizar_pesos(W, pr.E, 30, 0.6)
    return c & (dif > 1e-3)


# ------------------------------------------------------------------ patrón plano (UV en metros)
def aplanar(pr):
    """Cada pieza, extendida en el plano como en el patrón: se despliega cuadro a cuadro y se relaja hasta respetar los
    largos de la tela. Las piezas del lado derecho son el espejo de las del izquierdo. Devuelve (UV por esquina de cuadro
    en metros (nq, 4, 2), informe {pieza: (estirado p2, p98, cuadros vueltos)}); v hacia arriba, hilo vertical."""
    R = pr.R0
    UV = np.zeros((len(pr.F), 4, 2))
    inf = {}
    esp = espejo(pr)
    for pz, nom in enumerate(T.PIEZAS):
        iq = np.nonzero(pr.pieza == pz)[0]
        q = pr.F[iq]
        if nom in ('cuello', 'pretina'):                       # bandas cerradas: filas extendidas, corte delante
            g = pr.g['cuello'] if nom == 'cuello' else pr.g['cadera'][:5]
            N = g.shape[1]
            X = R[g]
            lu = np.linalg.norm(np.roll(X, -1, 1) - X, axis=2).mean(0)
            U = np.concatenate([[0], np.cumsum(lu)])
            lv = np.linalg.norm(X[1:] - X[:-1], axis=2).mean(1)
            V = np.concatenate([[0], np.cumsum(lv)]) * (1 if nom == 'cuello' else -1)
            pos = {int(g[r, c]): (r, c) for r in range(len(g)) for c in range(N)}
            for i, f in zip(iq, q):
                rc = [pos[int(v)] for v in f]
                c0 = min(c for _, c in rc)
                vuelta = c0 == 0 and max(c for _, c in rc) == N - 1
                for k, (r, c) in enumerate(rc):
                    UV[i, k] = (U[N if (vuelta and c == 0) else c], V[r])
            inf[nom] = (1, 1, 0)
            continue
        if nom.endswith('_r'):
            continue
        vs = np.unique(q)
        loc = {int(v): i for i, v in enumerate(vs)}
        qq = np.array([[loc[int(v)] for v in f] for f in q])
        uv, inf[nom] = T.desplegar(R[vs], qq, 5000 if nom.startswith('manga') else 2000, gira=False)
        UV[iq] = uv[qq]
        if nom.endswith('_l'):
            pr_ = T.PIEZAS.index(nom[:-1] + 'r')
            jq = np.nonzero(pr.pieza == pr_)[0]
            tab = {int(esp[v]): uv[loc[int(v)]] * (-1, 1) for v in vs}
            for i in jq:
                UV[i] = [tab[int(v)] for v in pr.F[i]]
            inf[nom[:-1] + 'r'] = inf[nom]
    return UV, inf


def espejo(pr):
    """Vértice simétrico (izquierda ↔ derecha) de cada vértice de la malla baja."""
    m = np.arange(pr.n0)
    c = pr.g['cadera']
    n = c.shape[1]
    for k in range(n):
        m[c[:, k]] = c[:, (n - k) % n]
    for a in ('pierna_', 'manga_'):
        l, r = pr.g[a + 'l'], pr.g[a + 'r']
        m[l[1:]], m[r[1:]] = r[1:], l[1:]
    for q in ('tronco', 'cuello'):
        g = pr.g[q]
        n = g.shape[1]
        for k in range(n):
            a, b = g[:, k], g[:, (n - k) % n]
            ok = (a >= 0) & (b >= 0)
            m[a[ok]] = b[ok]
    return m


# ------------------------------------------------------------------ empaquetado de islas
def empaquetar(islas, W, H, celda=8, margen=5, giros=False):
    """islas: lista de (triángulos UV en metros (n,3,2), densidad relativa). Busca la mayor escala con la que caben en W x H
    píxeles (rejilla de `celda`), sin girarlas. Devuelve escala (px/m) y desplazamiento (px) por isla."""
    gw, gh = W // celda, H // celda

    def mascara(tri, esc):
        t = tri * esc / celda
        mn = t.reshape(-1, 2).min(0)
        t = t - mn
        w, h = np.ceil(t.reshape(-1, 2).max(0)).astype(int) + 1
        m = np.zeros((h, w), bool)
        for a, b, c in t:
            x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
            x1, y1 = np.floor(np.maximum(np.maximum(a, b), c)).astype(int)
            if (x1 - x0) * (y1 - y0) <= 2:
                m[y0:y1 + 1, x0:x1 + 1] = True
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            l0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
            l1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
            e = -0.7
            m[y0:y1 + 1, x0:x1 + 1] |= (l0 > e) & (l1 > e) & (1 - l0 - l1 > e)
        mg = int(math.ceil(margen / celda))
        g = np.zeros((h + 2 * mg, w + 2 * mg), bool)
        for dy in range(2 * mg + 1):
            for dx in range(2 * mg + 1):
                g[dy:dy + h, dx:dx + w] |= m
        return g, mn, mg

    def prueba(esc):
        ocup = np.zeros((gh, gw), bool)
        pos = {}
        ms = [mascara(t, esc * d) for t, d in islas]
        for i in sorted(range(len(islas)), key=lambda i: -ms[i][0].shape[0] * ms[i][0].shape[1]):
            m, mn, mg = ms[i]
            h, w = m.shape
            if h > gh or w > gw:
                return None
            # correlación por FFT de la ocupación con la isla: hueco donde da 0
            fo = np.fft.rfft2(ocup, (gh + h, gw + w))
            fm = np.fft.rfft2(m[::-1, ::-1], (gh + h, gw + w))
            cr = np.fft.irfft2(fo * fm, (gh + h, gw + w))[h - 1:gh, w - 1:gw]
            ok = cr < 0.5
            if not ok.any():
                return None
            ys, xs = np.nonzero(ok)
            k = np.argmin(ys * 1.0 + xs * 0.02)                    # abajo y a la izquierda
            y, x = ys[k], xs[k]
            ocup[y:y + h, x:x + w] |= m
            pos[i] = ((x + mg) * celda - mn[0] * celda, (y + mg) * celda - mn[1] * celda)
        return pos, ocup.mean()
    lo, hi, mejor = 400.0, 4000.0, None
    for _ in range(9):
        mid = 0.5 * (lo + hi)
        r = prueba(mid)
        if r is None:
            hi = mid
        else:
            lo, mejor = mid, (mid, r)
    esc, (pos, oc) = mejor
    return esc, [pos[i] for i in range(len(islas))], oc


# ------------------------------------------------------------------ niveles de detalle por la propia rejilla
def celdas(pr, paso):
    """Cuadros de la malla baja agrupados de paso x paso: devuelve (F, índice y esquina del cuadro fino de donde sale cada UV,
    pieza). Todas las rejillas y los cortes de pieza son divisibles entre 4."""
    tabla = {tuple(sorted(map(int, f))): i for i, f in enumerate(pr.F)}
    F, uvq, uvk, pz = [], [], [], []

    def una(g, r, c, pr_, pc_):
        R, C = g.shape
        esq = [(r, c), (r + pr_, c), (r + pr_, c + pc_), (r, c + pc_)]
        fin = [(r, c), (r + pr_ - 1, c), (r + pr_ - 1, c + pc_ - 1), (r, c + pc_ - 1)]     # cuadro fino pegado a cada esquina
        vs, qs, ks = [], [], []
        for (er, ec), (fr, fc) in zip(esq, fin):
            q = [int(g[fr, fc % C]), int(g[fr + 1, fc % C]), int(g[fr + 1, (fc + 1) % C]), int(g[fr, (fc + 1) % C])]
            i = tabla.get(tuple(sorted(q)))
            v = int(g[er, ec % C])
            if i is None or v < 0:
                return                                             # hueco de la sisa
            vs.append(v)
            qs.append(i)
            ks.append(int(np.nonzero(pr.F[i] == v)[0][0]))
        if len({int(pr.pieza[i]) for i in qs}) > 1:                # a caballo de una costura: se parte
            if pc_ > 1:
                una(g, r, c, pr_, pc_ // 2)
                una(g, r, c + pc_ // 2, pr_, pc_ // 2)
            else:
                una(g, r, c, pr_ // 2, pc_)
                una(g, r + pr_ // 2, c, pr_ // 2, pc_)
            return
        f0 = list(map(int, pr.F[qs[0]]))                           # orientación del cuadro fino
        k0 = f0.index(vs[0])
        if f0[(k0 + 1) % 4] == int(g[r, (c + 1) % C]):
            vs, qs, ks = [vs[0], vs[3], vs[2], vs[1]], [qs[0], qs[3], qs[2], qs[1]], [ks[0], ks[3], ks[2], ks[1]]
        F.append(vs)
        uvq.append(qs)
        uvk.append(ks)
        pz.append(int(pr.pieza[qs[0]]))
    pega, aros = {}, set(map(int, np.r_[pr.g['manga_l'][0], pr.g['manga_r'][0]]))
    for nom, g in pr.g.items():
        if g.ndim < 2:
            continue
        for r in range(0, g.shape[0] - 1, paso):
            for c in range(0, g.shape[1], paso):
                toca = nom == 'tronco' and paso == 4 and any(int(g[a, b % g.shape[1]]) in aros for a in range(r, r + 5) for b in range(c, c + 5))
                if not toca:
                    una(g, r, c, paso, paso)
                else:                                                  # celda que toca la sisa: se hace a medio paso…
                    for a, b in ((0, 0), (0, 2), (2, 0), (2, 2)):
                        una(g, r + a, c + b, 2, 2)
                    for a in range(r, r + 5):                          # …y lo que no esté en la rejilla gruesa se pega a ella
                        for b in range(c, c + 5):
                            v = int(g[a, b % g.shape[1]]) if a < g.shape[0] else -1
                            if v >= 0 and v not in aros and (a % 4 or b % 4):
                                c4 = [(abs(a - x) + abs(b - y), int(g[x, y % g.shape[1]])) for x in (r, r + 4) for y in (c, c + 4) if x < g.shape[0] and g[x, y % g.shape[1]] >= 0]
                                if c4:
                                    pega.setdefault(v, min(c4)[1])
    F = np.array(F)
    if paso == 4:
        for m in ('manga_l', 'manga_r'):                               # el borde de la sisa manda: 8 puntos, los mismos para manga y tronco
            an = pr.g[m][0]
            for i, v in enumerate(an):
                pega[int(v)] = int(an[int(np.floor(i / 4 + 0.5)) * 4 % len(an)])
        for v in list(pega):                                           # cadenas: lo que se pega a un punto de la sisa sigue hasta el suyo
            while pega[v] in pega and pega[pega[v]] != pega[v]:
                pega[v] = pega[pega[v]]
        F = np.vectorize(lambda v: pega.get(int(v), int(v)))(F)
    return F, np.array(uvq), np.array(uvk), np.array(pz)


def triangular(F, X, centro=None):
    """Parte cada cuadro por la diagonal que mejor respeta el centro (o la más corta). Devuelve los índices de esquina."""
    q = X[F]
    d02, d13 = 0.5 * (q[:, 0] + q[:, 2]), 0.5 * (q[:, 1] + q[:, 3])
    if centro is not None:
        e02, e13 = np.linalg.norm(d02 - centro, axis=1), np.linalg.norm(d13 - centro, axis=1)
    else:
        e02, e13 = np.linalg.norm(q[:, 0] - q[:, 2], axis=1), np.linalg.norm(q[:, 1] - q[:, 3], axis=1)
    a = e02 <= e13
    esq = np.where(a[:, None, None], np.array([[0, 1, 2], [0, 2, 3]]), np.array([[0, 1, 3], [1, 2, 3]]))
    return esq                                                       # (nq, 2, 3)


# ------------------------------------------------------------------ bolsillos y trabillas (apoyados en la tela simulada)
class Rejilla:
    """Superficie de una rejilla de la prenda consultable en (fila, columna) continuas, en cualquier pose."""

    def __init__(self, g, cicl=True):
        self.g, self.C = g, g.shape[1]

    def pesos(self, r, c):
        r = np.clip(np.asarray(r, float), 0, len(self.g) - 1.0001)
        c = np.asarray(c, float) % self.C
        i, j = r.astype(int), c.astype(int)
        a, b = r - i, c - j
        j1 = (j + 1) % self.C
        idx = np.stack([self.g[i, j], self.g[i + 1, j], self.g[i + 1, j1], self.g[i, j1]], -1)
        w = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], -1)
        return idx, w

    def lee(self, X, r, c):
        idx, w = self.pesos(r, c)
        return (X[idx] * w[..., None]).sum(-2)


def caja(nu, nv, ancho, largo, altura, borde=0.0015, vuelo=0.0, a0=0.0, a1=1.0, b0=0.0, b1=1.0):
    """Plantilla de bolsillo: rejilla (nv+1, nu+1) + aro exterior apoyado en la tela. Devuelve (a, b, h) por vértice, cuadros,
    UV por esquina (m) y rejilla para los niveles de detalle. `altura(a, b)` en metros (a, b en 0..1 de esta pieza)."""
    a = np.linspace(0, 1, nu + 1)
    b = np.linspace(0, 1, nv + 1)
    A, B = np.meshgrid(a, b)
    # esquinas redondeadas
    ex = 0.06
    A2 = A + ex * 0.35 * ((1 - 2 * A) * (np.abs(2 * A - 1) ** 6)) * (np.abs(2 * B - 1) ** 6)
    B2 = B + ex * 0.35 * ((1 - 2 * B) * (np.abs(2 * B - 1) ** 6)) * (np.abs(2 * A - 1) ** 6)
    H = altura(A, B)
    n = (nu + 1) * (nv + 1)
    g = np.arange(n).reshape(nv + 1, nu + 1)
    ring = [(0, j) for j in range(nu)] + [(i, nu) for i in range(nv)] + [(nv, j) for j in range(nu, 0, -1)] + [(i, 0) for i in range(nv, 0, -1)]
    V = [np.stack([A2, B2, H], -1).reshape(-1, 3)]
    da, db = borde / ancho, borde / largo
    ext, uve = [], []
    for i, j in ring:
        sa, sb = (j == nu) * 1 - (j == 0) * 1, (i == nv) * 1 - (i == 0) * 1
        ext.append((A2[i, j] + sa * da, B2[i, j] + sb * db, vuelo))
        L = float(H[i, j]) - vuelo + borde
        uve.append((A2[i, j] * ancho + sa * L, -(B2[i, j] * largo + sb * L)))
    V.append(np.array(ext))
    V = np.concatenate(V)
    uv = np.concatenate([np.stack([A2 * ancho, -B2 * largo], -1).reshape(-1, 2), np.array(uve)])
    F = [(g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]) for i in range(nv) for j in range(nu)]
    m = len(ring)
    for k in range(m):
        k1 = (k + 1) % m
        F.append((n + k, int(g[ring[k]]), int(g[ring[k1]]), n + k1))
    F = np.array(F)
    V[:, 0] = a0 + (a1 - a0) * V[:, 0]
    V[:, 1] = b0 + (b1 - b0) * V[:, 1]
    # niveles: cuadros de paso 2 y 4 (también el aro)
    niv = {1: F}
    for p in (2, 4):
        if nu % p or nv % p:
            continue
        Q = [(g[i, j], g[i + p, j], g[i + p, j + p], g[i, j + p]) for i in range(0, nv, p) for j in range(0, nu, p)]
        for k in range(0, m, p):
            k1 = (k + p) % m
            Q.append((n + k, int(g[ring[k]]), int(g[ring[k1]]), n + k1))
        niv[p] = np.array(Q)
    return V, niv, uv


def bolsillos(pr):
    """Lista de añadidos: dict(nombre, rejilla, fila0/fila1/col0/col1 -> posición, V (a, b, h), niveles, uv, lado)."""
    s1 = T.suave
    out = []

    def fuelle(a, b):                                              # bolsillo cargo lleno a medias: más panza abajo
        e = s1(0, 0.16, a) * s1(1, 0.84, a)
        p = np.sin(np.pi * np.clip(a * 0.94 + 0.05, 0, 1)) ** 0.8 * (0.45 + 0.55 * s1(0.15, 0.72, b)) * s1(1.03, 0.80, b)
        return 0.0085 + 0.0045 * e * s1(1, 0.9, b) + 0.0165 * p

    def solapa(a, b):
        h = fuelle(a, b * 0.33)
        return h + 0.0042 + 0.0030 * s1(0.55, 1.0, b) * (0.5 + 0.5 * np.cos(6.0 * (a - 0.35)))

    def plano(a, b):
        return 0.0052 + 0.0022 * np.sin(np.pi * a) * np.sin(np.pi * b)
    for s in 'lr':
        # cargo: costura de fuera (columna 16), algo hacia atrás; 17 x 20 cm
        P_ = dict(rej='pierna_' + s, r0=8.6, r1=22.4, c0=10.4, c1=21.6, ancho=0.165, largo=0.200, lado=s)
        out.append(dict(P_, nombre='cargo', **dict(zip(('V', 'niv', 'uv'), caja(8, 12, .165, .200, fuelle)))))
        out.append(dict(P_, nombre='cargo_solapa', **dict(zip(('V', 'niv', 'uv'), caja(8, 4, .175, .070, solapa, vuelo=0.0045, a0=-.03, a1=1.03, b0=-.045, b1=.30)))))
        # manga: bolsillo inclinado del brazo, por fuera (columna 16 = arriba); 11 x 13 cm
        M_ = dict(rej='manga_' + s, r0=6.2, r1=15.6, c0=11.6, c1=20.4, ancho=0.105, largo=0.128, lado=s)
        out.append(dict(M_, nombre='brazo', **dict(zip(('V', 'niv', 'uv'), caja(8, 8, .105, .128, plano)))))
    for k, c in enumerate((6.0, 16.0, 27.0, 37.0, 48.0, 58.0)):      # trabillas de la pretina
        out.append(dict(nombre='trabilla', rej='cadera', r0=-0.0, r1=3.4, c0=c - 0.75, c1=c + 0.75, ancho=0.013, largo=0.058, lado='l',
                        **dict(zip(('V', 'niv', 'uv'), caja(1, 4, .013, .058, lambda a, b: 0.0035 + 0.0035 * np.sin(np.pi * b) ** 0.5, borde=0.0008)))))
    return out


def _rigido(A, B):
    """Giro y traslado que lleva A sobre B."""
    ca, cb = A.mean(0), B.mean(0)
    u, _, vt = np.linalg.svd((A - ca).T @ (B - cb))
    d = np.sign(np.linalg.det(vt.T @ u.T))
    R = vt.T @ np.diag([1, 1, d]) @ u.T
    return R, cb - R @ ca


def _coef(a, b, p):
    return np.linalg.lstsq(np.stack([a * 0 + 1, a, b, a * b, a * a, b * b], 1), p, rcond=None)[0]


def _evalua(C, a, b):
    n = np.cross(C[1] + b[:, None] * C[3] + 2 * a[:, None] * C[4], C[2] + a[:, None] * C[3] + 2 * b[:, None] * C[5])
    return np.stack([a * 0 + 1, a, b, a * b, a * a, b * b], 1) @ C, n / np.linalg.norm(n, axis=1, keepdims=True)


def asiento(pr, z, X0, N0, X1, N1, tieso=0.6):
    """Asiento del bolsillo de pie y flexionado: un paño doble y cosido no se arruga como la tela de debajo."""
    R = Rejilla(pr.g[z['rej']])
    # el ajuste se hace siempre sobre el mismo rectángulo, así la solapa y el bolsillo se mueven juntos
    g, h = (q.ravel() for q in np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 9)))
    r, c = z['r0'] + (z['r1'] - z['r0']) * h, z['c0'] + (z['c1'] - z['c0']) * g
    a, b, _ = z['V'].T
    out = []
    for X, N in ((X0, N0), (X1, N1)):
        C = _coef(g, h, R.lee(X, r, c))
        s_ = np.sign((_evalua(C, g, h)[1] * R.lee(N, r, c)).sum(1).mean())
        q, n = _evalua(C, a, b)
        out.append((q, n * s_, _evalua(C, g, h)[0]))
    (p0, n0, m0), (p1, n1, m1) = out
    G, t = _rigido(m0, m1)
    p1 = tieso * (p0 @ G.T + t) + (1 - tieso) * p1
    n1 = tieso * (n0 @ G.T) + (1 - tieso) * n1
    return p0, n0, p1, n1 / np.linalg.norm(n1, axis=1, keepdims=True)


def poner(pr, z, X, N, L):
    """Vértices del añadido z: X, N = asiento de cada vértice y su normal; L = la tela con pliegues (el añadido
    se levanta lo que haga falta para que ningún pliegue lo atraviese)."""
    R = Rejilla(pr.g[z['rej']])
    a, b, h = z['V'].T
    r = z['r0'] + (z['r1'] - z['r0']) * b
    c = z['c0'] + (z['c1'] - z['c0']) * a
    p, n = X, N
    al = ((R.lee(L, r, c) - p) * n).sum(1)
    n0 = len(z['V'])
    # máximo local de lo que sobresale la tela, suavizado entre vecinos en (a, b)
    d2 = ((a[:, None] - a[None]) / 0.22) ** 2 + ((b[:, None] - b[None]) / 0.22) ** 2
    mx = np.where(d2 < 1, al[None], -1).max(1)
    w = np.exp(-d2 * 1.5)
    mx = (w * mx).sum(1) / w.sum(1)
    dentro = h > 0.003
    lift = np.clip(mx, 0, 0.03)
    return p + n * np.where(dentro, h + lift, h * 0.5 + np.minimum(al, 0) * 0.0 + np.clip(al, -0.02, 0.03) - 0.0005)[:, None]


def suavizar(X, E, it, gr=None):
    gr = np.bincount(E.ravel(), minlength=len(X)) if gr is None else gr
    for _ in range(it):
        for f in (0.5, -0.52):
            X = X + f * (T.laplaciano(X, E, gr) - X)
    return X


# ------------------------------------------------------------------ todo junto
ATLAS_W, ATLAS_H = 4096, 3072                                      # zona del uniforme (px); la textura de color es solo esto
DENS = {'camisa_del': .60, 'camisa_tra': .60, 'pretina': .8, 'bota_planta': .55, 'bota_canto': .8, 'cargo': 1.0, 'cuello': 1.0,
        'bota_pala': 1.0, 'bota_cana': .8, 'bota_talon': 1.0, 'bota_cordon': 1.0, 'manga_inf_l': .92, 'manga_inf_r': .92}


def construir(dst, D=None, extra=(), log=print):
    import hs_body as HB
    import hs_botas as BO
    t0 = time.time()
    if D is None:
        D = HB.Data(faces={'f1': HB.FACES['f1']})
    sk = HF.Skel(D.J)
    pr = Prendas(dst, D, sk)
    nb = len(pr.nombres)
    esp_pan = np.arange(pr.n0) < pr.npan
    # ---- densas y bajas en las tres poses
    X_pie, S_pie, S_pie2 = pr.sim('pie', 'pie')
    assert np.abs(S_pie - S_pie2).max() < 1e-6, 'pantalón y camisa de pie en poses distintas'
    a = np.load(os.path.join(dst, 'sim_pantalon_sentada_k4.npz'))
    c = np.load(os.path.join(dst, 'sim_camisa_fusil_k4.npz'))
    X_flex = pr.unir(a['P'], c['P'], 4)
    S_sen, S_fus = con_auxiliares(D, a['S']), con_auxiliares(D, c['S'])
    L_pie = ajustar_baja(X_pie, pr.F, pr.n0, pr.idx, pr.w)
    L_flex = ajustar_baja(X_flex, pr.F, pr.n0, pr.idx, pr.w)
    log('bajas', round(time.time() - t0, 1), 'error p95 mm', *[round(float(np.quantile(np.linalg.norm((L[pr.idx] * pr.w[..., None]).sum(1) - X, axis=1), .95) * 1e3, ), 2)
                                                                for L, X in ((L_pie, X_pie), (L_flex, X_flex))])
    # ---- pesos: partida desde el cuerpo y ajuste contra las poses simuladas (alisadas)
    W0 = pesos_de_partida(pr)
    cand = candidatos(pr, W0)
    poses = []                                                     # (máscara de prenda, posiciones alisadas, matrices)
    al = lambda L: suavizar(L, pr.E, 14)
    A_pie = al(L_pie)
    A_flex = al(L_flex)
    poses.append(('pie', esp_pan | ~esp_pan, A_pie, S_pie))
    poses.append(('sentada', esp_pan, A_flex, S_sen))
    poses.append(('fusil', ~esp_pan, A_flex, S_fus))
    for f in extra:                                                # más poses a media resolución: 'pantalon:run1', 'camisa:reload1'…
        prenda, pose = f.split(':')
        q = np.load(os.path.join(dst, f'sim_{prenda}_{pose}_k2.npz'))
        L = np.zeros((pr.n0, 3))
        m = esp_pan if prenda == 'pantalon' else ~esp_pan
        L[m] = q['P'][:m.sum()]                                    # los vértices bajos son los primeros de la densa
        E_ = pr.E[m[pr.E].all(1)]
        g_ = np.bincount(E_.ravel(), minlength=pr.n0)
        g_[g_ == 0] = 1
        poses.append((pose, m, suavizar(L, E_, 14, g_), con_auxiliares(D, q['S'])))
    W = W0.copy()
    lam = 0.12
    for vuelta in range(4):
        V = desposar(A_pie, W, S_pie)
        Wn = W.copy()
        for m in (esp_pan, ~esp_pan):
            i = np.nonzero(m)[0]
            ps = [(X[i], S, T.normales(X, pr.F)[i]) for _, mm, X, S in poses if mm[i[0]] and mm[i[-1]]]
            Wn[i] = ajustar_pesos(V[i], [p[0] for p in ps], [p[1] for p in ps], [p[2] for p in ps], W[i], cand[i], lam=lam)
        Wn = suavizar_pesos(Wn, pr.E, 3 if vuelta < 3 else 1, 0.5)
        W = Wn / Wn.sum(1, keepdims=True)
        lam = 0.05
    casos = posturas(D, dst, S_pie, S_sen, S_fus)
    W = regularizar(pr, W, A_pie, S_pie, casos, log)
    # la cola de la camisa va metida en el pantalón: del ombligo para abajo se mueve con la pretina y se hunde un poco más
    gt, gc = pr.g['tronco'], pr.g['cadera']
    cin = np.unique(gc[:4])
    for r in range(18, gt.shape[0]):
        v, t = np.unique(gt[r]), T.suave(18, 24, r)
        w = 1.0 / (((L_pie[v][:, None] - L_pie[cin][None]) ** 2).sum(2) + 1e-5) ** 2
        W[v] = (1 - t) * W[v] + t * (w @ W[cin]) / w.sum(1, keepdims=True)
        if r >= 25:
            c0 = np.array([0, L_pie[v][:, 1].mean(), 0])
            d = (L_pie[v] - c0) * (1, 1, 0)
            L_pie[v] -= 0.004 * d / np.linalg.norm(d, axis=1, keepdims=True)
    W4 = podar(W)
    log('estirón', json.dumps(estiron(pr, W4, desposar(A_pie, W4, S_pie), A_pie, casos)))
    med = {}
    for nom, m, X, S in poses:
        for q, WW in (('antes', podar(np.concatenate([_sin_aux(pr, W0, D), np.zeros((pr.n0, len(AUX)))], 1))), ('ahora', W4)):
            e = _a_superficie(posar(desposar(A_pie, WW, S_pie), WW, S)[m], X, pr.F[m[pr.F].all(1)]) * 1e3
            med[f'{nom}:{"pantalon" if m[0] and not m[-1] else "camisa" if m[-1] and not m[0] else "todo"}:{q}'] = [round(float(np.mean(e)), 1), round(float(np.quantile(e, .95)), 1), round(float(e.max()), 1)]
    log('pesos', round(time.time() - t0, 1), json.dumps(med))
    # ---- prenda
    dono = lambda pan, cam: np.where(esp_pan[:, None], pan, cam)
    V = desposar(L_pie, W4, S_pie)
    Vf = dono(desposar(L_flex, W4, S_sen), desposar(L_flex, W4, S_fus))
    N_pie = T.normales(L_pie, pr.F)
    N = desgirar(N_pie, W4, S_pie)
    flex = conductores(pr.P0, pr.tag, sk)
    flex = suavizar_pesos(flex, pr.E, 6)
    for r in range(18, gt.shape[0]):                               # cintura: camisa y pantalón, fijos entre sí
        flex[np.unique(gt[r])] *= 1 - T.suave(18, 23, r)
    for r in range(0, 11):
        flex[np.unique(gc[r])] *= T.suave(2, 11, r)
    # ---- botas (izquierda modelada; la derecha es su espejo) y pulido de la tela en todas las posturas del juego
    bo = BO.construir(D, sk)
    comp = np.zeros(pr.n0)
    if len(casos) > 3:
        ob = np.unique(bo['F'][bo['pz'] != 3])
        E3 = np.array([-1.0, 1, 1])
        PB, NB = bo['P'][ob], BO.normales_bota(bo)[ob]
        WB = np.zeros((2 * len(ob), len(pr.nombres)))
        for j_, b in enumerate(('calf_', 'foot_', 'ball_')):
            WB[:len(ob), pr.nombres.index(b + 'l')] = WB[len(ob):, pr.nombres.index(b + 'r')] = bo['W'][ob, j_]
        V, Dv, comp = pulir(pr, V, Vf - V, W4, flex, casos, (np.concatenate([PB, PB * E3]), np.concatenate([NB, NB * E3]), WB), log)
        Vf = V + Dv
        L_pie = posar(V, W4, S_pie)
        L_flex = dono(posar(Vf, W4, S_sen), posar(Vf, W4, S_fus))
        N_pie = T.normales(L_pie, pr.F)
        N = desgirar(N_pie, W4, S_pie)
        log('pulido', round(time.time() - t0, 1))
    # ---- segundo y tercer juego de arrugas (los pinta tex_uniforme.py): muy doblado y echado atrás. Solo dan pendientes: la malla no cambia
    ref = np.array(angulos(D, S_pie, S_sen, S_fus))
    grado = lambda k: np.maximum(flex, 0) @ k[:4] + np.maximum(-flex, 0) @ k[4:]
    mas = {}
    for nom in JUEGOS:
        a = np.load(os.path.join(dst, f'sim_pantalon_{nom}_k4.npz'))
        c = np.load(os.path.join(dst, f'sim_camisa_{nom}_k4.npz'))
        Sp, Sc = con_auxiliares(D, a['S']), con_auxiliares(D, c['S'])
        kp, kc = flexion(D, Sp, ref), flexion(D, Sc, ref)
        k = np.r_[kc[:4], kp[4:]]
        ap, ac = np.array(angulos(D, Sp, Sp, Sp))[:, 0], np.array(angulos(D, Sc, Sc, Sc))[:, 0]
        Vk = V + (Vf - V) * grado(k)[:, None]
        mas.update({f'X_{nom}': pr.unir(a['P'], c['P'], 4).astype(np.float32), f'L_{nom}': dono(posar(Vk, W4, Sp), posar(Vk, W4, Sc)),
                    f'Sp_{nom}': Sp, f'Sc_{nom}': Sc, f'k_{nom}': k, f'ang_{nom}': np.r_[ac[:4], ap[4:]]})
        log('juego', nom, 'k', np.round(k, 2).tolist(), 'ángulos', np.round(mas[f'ang_{nom}'], 2).tolist())
    # tela que no se ve nunca: bajo los bolsillos y la cola de la camisa por dentro del pantalón
    rc = _filas_columnas(pr)
    rm, cm, gi = rc[:, :, 1].min(1), rc[:, :, 2].min(1), rc[:, 0, 0]
    bajo_bolsillo = (np.isin(gi, (1, 2)) & (rm >= 10) & (rm < 21) & (cm >= 12) & (cm < 20)) | (np.isin(gi, (4, 5)) & (rm >= 8) & (rm < 14) & (cm >= 13) & (cm < 19))
    oculto = bajo_bolsillo | ((gi == 3) & (rm >= 26))
    UV, inf = aplanar(pr)
    np.savez(os.path.join(dst, 'patron.npz'), UV=UV, pieza=pr.pieza)
    log('patrón', round(time.time() - t0, 1), {k: (round(v[0], 2), round(v[1], 2), v[2]) for k, v in inf.items() if v[2] or v[0] < .9 or v[1] > 1.12})
    # ---- añadidos
    A_flexs = al(L_flex)
    NA_pie, NA_flex = T.normales(A_pie, pr.F), T.normales(A_flexs, pr.F)
    ana = []
    t1, t2 = suavizar(L_pie, pr.E, 45), suavizar(L_flex, pr.E, 45)     # el bolsillo es más tieso que la tela: sigue la forma general
    tiesa = t1, T.normales(t1, pr.F), t2, T.normales(t2, pr.F)
    for z in bolsillos(pr):
        if z['nombre'] == 'trabilla':
            R = Rejilla(pr.g[z['rej']])
            rr, cc = z['r0'] + (z['r1'] - z['r0']) * z['V'][:, 1], z['c0'] + (z['c1'] - z['c0']) * z['V'][:, 0]
            as_ = [R.lee(q, rr, cc) for q in tiesa]
            as_[1], as_[3] = (q / np.linalg.norm(q, axis=1, keepdims=True) for q in (as_[1], as_[3]))
        else:
            as_ = asiento(pr, z, *tiesa)
        p, f = poner(pr, z, as_[0], as_[1], L_pie), poner(pr, z, as_[2], as_[3], L_flex)
        R = Rejilla(pr.g[z['rej']])
        r = z['r0'] + (z['r1'] - z['r0']) * z['V'][:, 1]
        cc = z['c0'] + (z['c1'] - z['c0']) * z['V'][:, 0]
        # pesos algo más tiesos que la tela: promedio en el centro del bolsillo
        w = R.lee(W, r, cc)
        fl = R.lee(flex, r, cc)
        if z['nombre'] != 'trabilla':
            # el borde va cosido a la tela (mismos pesos y mismo sitio); la cara de fuera se mueve casi en bloque
            cos_ = ((z['V'][:, 2] < 0.003) | ((z['nombre'] == 'cargo_solapa') & (z['V'][:, 1] < -0.04) & (z['V'][:, 2] < 0.005)))[:, None]
            # la rigidez entra poco a poco desde el borde: si saltara en el canto, ahí se abriría al doblar la rodilla
            e_ = np.clip(np.minimum(np.minimum(z['V'][:, 0], 1 - z['V'][:, 0]), np.minimum(z['V'][:, 1], 1 - z['V'][:, 1])), 0, 1)
            ri = np.where(cos_, 0, 0.7 * T.suave(0.0, 0.42, e_)[:, None])
            w = w + ri * (w.mean(0) - w)
            fl = fl + ri * (fl.mean(0) - fl)
            for q, L, N_ in ((p, L_pie, NA_pie), (f, L_flex, NA_flex)):
                t = R.lee(L, r, cc) - R.lee(N_, r, cc) * 0.0012
                q[cos_[:, 0]] = t[cos_[:, 0]]
        w = podar(w / w.sum(1, keepdims=True))
        S = S_sen if z['rej'] in ('cadera', 'pierna_l', 'pierna_r') else S_fus
        F = {k: v.copy() for k, v in z['niv'].items()}
        # orientación hacia fuera: en las rejillas del lado derecho la columna gira al revés
        nf = T.normales(p, F[1])
        ncen = R.lee(NA_pie, r, cc)
        vuelta = (nf * ncen).sum(1).mean() < 0
        ana.append(dict(z, P=p, Pf=f, W=w, flex=fl, S=S, F=F, vuelta=vuelta))
    # ---- islas: patrón, añadidos (una por tipo) y bota
    nombres = list(T.PIEZAS) + ['cargo', 'cargo_solapa', 'brazo', 'trabilla'] + bo['piezas']
    isl = []
    tri = lambda q: np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    for pz, n in enumerate(T.PIEZAS):
        isl.append((tri(UV[pr.pieza == pz]), DENS.get(n, 1)))
    tipos = {}
    for z in ana:
        if z['nombre'] not in tipos:
            tipos[z['nombre']] = z
            isl.append((tri(z['uv'][z['F'][1]]), DENS.get(z['nombre'], 1)))
    for k, n in enumerate(bo['piezas']):
        isl.append((tri(bo['UV'][bo['pz'] == k]), DENS.get(n, 1)))
    cache = os.path.join(dst, 'islas.npz')
    firma = np.array([len(isl), ATLAS_W, ATLAS_H] + [round(float(t.reshape(-1, 2).ptp(0).sum() if hasattr(np.ndarray, 'ptp') else np.ptp(t.reshape(-1, 2), axis=0).sum()) * d, 4) for t, d in isl])
    q = np.load(cache) if os.path.exists(cache) else None
    if q is not None and len(q['firma']) == len(firma) and np.abs(q['firma'] - firma).max() < 2e-3:
        esc, pos, oc = float(q['esc']), q['pos'], float(q['oc'])
    else:
        esc, pos, oc = empaquetar(isl, ATLAS_W, ATLAS_H, margen=10)
        np.savez(cache, firma=firma, esc=esc, pos=np.array(pos), oc=oc)
    log('islas', len(isl), 'escala px/m', round(esc), 'ocupado', round(oc, 3), round(time.time() - t0, 1))

    def al_atlas(uv, k):
        """UV en metros -> UV del uniforme en 0..1 (v hacia arriba, como Blender) en la zona de 4096 x 3072."""
        p = uv * esc * DENS.get(nombres[k], 1) + np.array(pos[k])
        return p / (ATLAS_W, ATLAS_H)
    # ---- mallas de salida por nivel
    sal = dict(nombres=np.array(nombres), huesos=np.array(pr.nombres), esc=esc, dens=np.array([DENS.get(n, 1.0) for n in nombres]), pos=np.array(pos))
    S_de = {id(S_sen): 0, id(S_fus): 1}
    for lod, paso in enumerate((1, 2, 4)):
        P_, Pf_, N_, W_, fl_, uv_, F_, pz_, cu_, es_ = [], [], [], [], [], [], [], [], [], []
        base = 0
        if paso == 1:
            F, uq, uk, pz = pr.F, None, None, pr.pieza
            uvc = np.zeros((len(F), 4, 2))
            for k in range(len(T.PIEZAS)):
                m = pz == k
                uvc[m] = al_atlas(UV[m], k)
            Lp, Lf, Nr = V, Vf, N
            cen = X_pie[_centro(pr)]
            esq = triangular(F, L_pie, cen)
        else:
            F, uq, uk, pz = celdas(pr, paso)
            uvc = np.zeros((len(F), 4, 2))
            for k in range(len(T.PIEZAS)):
                m = pz == k
                uvc[m] = al_atlas(UV[uq[m], uk[m]], k)
            sL = suavizar(L_pie, pr.E, 3 * paso)
            Lp = desposar(sL, W4, S_pie)
            sF = suavizar(L_flex, pr.E, 3 * paso)
            Lf = dono(desposar(sF, W4, S_sen), desposar(sF, W4, S_fus))
            Nr = desgirar(T.normales(sL, pr.F), W4, S_pie)
            esq = triangular(F, sL)
        # se quitan los cuadros ocultos (en el nivel lejano las celdas son demasiado grandes: se queda todo)
        ve = ~oculto if paso == 1 else ~oculto[uq].all(1) if paso == 2 else np.ones(len(F), bool)
        iq = np.flatnonzero(ve)
        F, esq, uvc, pz = F[ve], esq[ve], uvc[ve], pz[ve]
        P_.append(Lp); Pf_.append(Lf); N_.append(Nr); W_.append(W4); fl_.append(flex)
        k = np.arange(len(F))[:, None, None]
        F_.append(F[k, esq].reshape(-1, 3)); uv_.append(uvc[k, esq].reshape(-1, 3, 2)); pz_.append(np.repeat(pz, 2))
        cu_.append(np.repeat(iq, 2)); es_.append(esq.reshape(-1, 3))
        base = pr.n0
        for z in ana:
            if z['nombre'] == 'trabilla' and paso == 4:
                continue
            q = z['F'][paso] if paso in z['F'] else z['F'][1]
            if z['nombre'] == 'trabilla':
                if paso > 1:
                    continue
            if z['vuelta']:
                q = q[:, ::-1]
            np0 = T.normales(z['P'], z['F'][1][:, ::-1] if z['vuelta'] else z['F'][1])
            P_.append(desposar(z['P'], z['W'], S_pie)); Pf_.append(desposar(z['Pf'], z['W'], z['S'])); N_.append(desgirar(np0, z['W'], S_pie))
            W_.append(z['W']); fl_.append(z['flex'])
            kz = nombres.index(z['nombre'])
            esq = triangular(q, z['P'])
            k = np.arange(len(q))[:, None, None]
            u = al_atlas(z['uv'], kz)
            F_.append(q[k, esq].reshape(-1, 3) + base)
            uv_.append(u[q][k, esq].reshape(-1, 3, 2))
            pz_.append(np.full(len(q) * 2, kz)); cu_.append(np.full(len(q) * 2, -1)); es_.append(np.zeros((len(q) * 2, 3), int))
            base += len(z['P'])
        P_, Pf_, N_, W_, fl_ = map(np.concatenate, (P_, Pf_, N_, W_, fl_))
        F_, uv_, pz_, cu_, es_ = map(np.concatenate, (F_, uv_, pz_, cu_, es_))
        # triángulos degenerados fuera
        q = P_[F_]
        ar = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
        ok = ar > 1e-10
        F_, uv_, pz_, cu_, es_ = F_[ok], uv_[ok], pz_[ok], cu_[ok], es_[ok]
        u, inv = np.unique(F_, return_inverse=True)
        pre = f'u{lod}_'
        sal.update({pre + 'P': P_[u], pre + 'D': (Pf_ - P_)[u], pre + 'N': N_[u], pre + 'W': W_[u], pre + 'flex': fl_[u], pre + 'F': inv.reshape(F_.shape), pre + 'uv': uv_, pre + 'pz': pz_})
        if lod == 0:
            sal['u0_quad'], sal['u0_esq'] = cu_, es_                 # cuadro bajo y esquinas de cada triángulo (-1: añadidos)
            sal['u0_viejo'] = u                                     # de vértice exportado a vértice bajo (para el horno)
    _botas_lod(sal, bo, nombres, al_atlas, pr.nombres)
    # ---- datos para el horno: densas, bajas posadas y densidad de la rejilla
    ao = oclusion(pr, X_pie, dst)
    np.savez(os.path.join(dst, 'horno.npz'), F=pr.F, FD=pr.FD, X_pie=X_pie.astype(np.float32), X_flex=X_flex.astype(np.float32), L_pie=L_pie, L_flex=L_flex, W=W4,
             S_pie=S_pie, S_sen=S_sen, S_fus=S_fus, N_pie=N_pie, pan=esp_pan, pieza=pr.pieza, ao=ao, tag=pr.tag,
             comp=comp, ojales=bo['ojales'], centro=bo['centro'], bP=bo['P'], bF=bo['F'], bpz=bo['pz'],
             rc=rc, **mas, **{'g_' + k: v for k, v in pr.g.items()})
    sal['juntas'] = np.array([*[np.concatenate([sk.arm[s][i] for i in range(3)]) for s in 'lr'], *[np.concatenate([sk.leg[s][i] for i in range(3)]) for s in 'lr']])
    sal['ang'] = np.array(angulos(D, S_pie, S_sen, S_fus))
    np.savez(os.path.join(dst, 'prenda.npz'), **sal)
    for l in range(3):
        log(f'LOD{l}: prenda {len(sal[f"u{l}_F"])} tris / {len(sal[f"u{l}_P"])} v · botas {len(sal[f"b{l}_F"])} tris')
    log('PRENDA OK', round(time.time() - t0, 1))
    return sal


def _a_superficie(P, X, F):
    """Distancia de cada punto de P a la superficie de X (plano del vértice más cercano)."""
    vs = np.unique(F)
    N = T.normales(X, F)[vs]
    Y = X[vs]
    out = np.zeros(len(P))
    for a in range(0, len(P), 1024):
        d = ((P[a:a + 1024, None] - Y[None]) ** 2).sum(2)
        j = d.argmin(1)
        out[a:a + 1024] = np.abs(((P[a:a + 1024] - Y[j]) * N[j]).sum(1))
    return out


def _voladizo(X, F, Xs, umbral=0.30):
    """Por vértice, 0..1: cuadros que se dan la vuelta o hacen voladizo respecto a la superficie alisada, y pliegues cerrados."""
    Ns = T.normales(Xs, F)
    v = np.zeros(len(X))
    q = X[F]
    nq = Ns[F].sum(1)
    nq /= np.maximum(np.linalg.norm(nq, axis=1, keepdims=True), 1e-12)
    peor = np.ones(len(F))
    for k in range(4):
        n = np.cross(q[:, (k + 1) % 4] - q[:, k], q[:, (k - 1) % 4] - q[:, k])
        peor = np.minimum(peor, (n * nq).sum(1) / np.maximum(np.linalg.norm(n, axis=1), 1e-12))
    m = np.clip((umbral - peor) / 0.25, 0, 1)
    for k in range(4):
        np.maximum.at(v, F[:, k], m)
    return v, int((peor < 0).sum())


def _fuera_de(X, B, NB, hueco=0.0025, cerca=0.022):
    """Empujón que saca los puntos X de la bota B (vértices y normales)."""
    q = ((X[:, None].astype(np.float32) - B[None].astype(np.float32)) ** 2).sum(2)
    j = q.argmin(1)
    s = ((X - B[j]) * NB[j]).sum(1)
    e = np.where(q.min(1) < cerca ** 2, np.clip(hueco - s, 0, 0.004), 0)
    return NB[j] * e[:, None]


class _Media:
    """Media de los vecinos por aristas, rápida (reduceat en vez de add.at)."""
    def __init__(self, E, n):
        a = np.concatenate([E[:, 0], E[:, 1]])
        b = np.concatenate([E[:, 1], E[:, 0]])
        o = np.argsort(a, kind='stable')
        self.b, a = b[o], a[o]
        self.v, self.ini, g = np.unique(a, return_index=True, return_counts=True)
        self.g = g[:, None]

    def __call__(self, X):
        Y = X.copy()
        Y[self.v] = np.add.reduceat(X[self.b], self.ini, axis=0) / self.g
        return Y

    def alisa(self, X, it):
        for _ in range(it):
            for f in (0.5, -0.52):
                X = X + f * (self(X) - X)
        return X


def _areas(X, F):
    n = np.linalg.norm(np.cross(X[F[:, 2]] - X[F[:, 0]], X[F[:, 3]] - X[F[:, 1]]), axis=1)
    v, g = np.zeros(len(X)), np.zeros(len(X))
    for k in range(4):
        np.add.at(v, F[:, k], n)
    return v


def _tirante(X, E, L0, a=1.45, b=0.8):
    """Por vértice, 0..1: aristas estiradas más de `a` veces su largo de reposo (sin contar las muy cortas)."""
    L = np.maximum(L0, 0.006)
    h = np.clip((np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1) / L - a) / b, 0, 1)
    v = np.zeros(len(X))
    np.maximum.at(v, E[:, 0], h)
    np.maximum.at(v, E[:, 1], h)
    return v


def estiron(pr, W, V, A_pie, casos):
    L0 = np.maximum(np.linalg.norm(A_pie[pr.E[:, 0]] - A_pie[pr.E[:, 1]], axis=1), 0.006)
    q = []
    for _, S, _ in casos:
        X = posar(V, W, S)
        q.append(np.linalg.norm(X[pr.E[:, 0]] - X[pr.E[:, 1]], axis=1) / L0)
    q = np.array(q)
    return {'aristas>1,8': int((q > 1.8).sum()), '>3': int((q > 3).sum()), 'peor': round(float(q.max()), 1)}


def regularizar(pr, W, A_pie, S_pie, casos, log, vueltas=10):
    """El ajuste a pocas posturas deja pesos que en otras tiran de un punto suelto. Aquí: cada hueso solo donde le toca, la horquilla con tres
    huesos (pelvis y muslos) y, donde una arista se estira de más en alguna postura del juego, pesos repartidos entre vecinos."""
    ix = {n: i for i, n in enumerate(pr.nombres)}
    P, sk, med = pr.P0, pr.sk, _Media(pr.E, pr.n0)
    lim = np.ones_like(W)
    pan = np.arange(pr.n0) < pr.npan
    for s in 'lr':
        A, E, H, _ = sk.arm[s]
        u = (P - A) @ (E - A) / ((E - A) @ (E - A))
        man = np.char.startswith(pr.tag, 'manga_' + s)
        for b in ('lowerarm_', 'corr_elbow_', 'hand_', 'lowerarm_twist_01_', 'lowerarm_twist_02_'):
            lim[man, ix[b + s]] = T.suave(0.30, 0.62, u[man])
        tr = np.isin(pr.tag, ('tronco', 'cuello'))
        d = np.linalg.norm(P - A, axis=1)
        for b in ('upperarm_', 'upperarm_twist_01_', 'corr_shoulder_'):
            lim[tr, ix[b + s]] = 1 - T.suave(0.17, 0.27, d[tr])
        Hp, K, An, _ = sk.leg[s]
        for b in ('calf_', 'corr_knee_'):
            lim[pan, ix[b + s]] = 1 - T.suave(K[2] + 0.10, K[2] + 0.20, P[pan, 2])
    hor = P[np.isin(pr.tag, ('tiro',))].mean(0)
    t = np.where(pan, 1 - T.suave(0.07, 0.15, np.linalg.norm(P - hor, axis=1)), 0.0)

    def limpia(W):
        W = W * lim
        for s in 'lr':
            w = t * W[:, ix['thigh_twist_01_' + s]]
            W[:, ix['thigh_twist_01_' + s]] -= w
            W[:, ix['thigh_' + s]] += w
            w = t * W[:, ix['corr_hip_' + s]]
            W[:, ix['corr_hip_' + s]] -= w
            W[:, ix['thigh_' + s]] += 0.5 * w
            W[:, ix['pelvis']] += 0.5 * w
        return W / W.sum(1, keepdims=True)
    L0 = np.linalg.norm(A_pie[pr.E[:, 0]] - A_pie[pr.E[:, 1]], axis=1)
    antes = estiron(pr, W, desposar(A_pie, W, S_pie), A_pie, casos)
    W = limpia(W)
    for vu in range(vueltas):
        V = desposar(A_pie, W, S_pie)
        h = np.zeros(pr.n0)
        for _, S, _ in casos:
            h = np.maximum(h, _tirante(posar(V, W, S), pr.E, L0))
        for _ in range(4):
            h = np.maximum(h, 0.85 * med(h[:, None])[:, 0])
        h = np.clip(h * 1.2, 0, 1)[:, None]
        for _ in range(6):
            W = W + 0.7 * h * (med(W) - W)
        W = podar(limpia(W))
    log('pesos repartidos: aristas estiradas antes -> después', antes, estiron(pr, W, desposar(A_pie, W, S_pie), A_pie, casos))
    return W


def pulir(pr, V, D_, W, flex, casos, bota, log, vueltas=15):
    """La tela simulada en una postura, llevada a otra, se cruza consigo misma donde estaba muy comprimida (corva, ingle, bajo). Aquí:
      1. donde la piel se comprime al doblar, el desplazamiento D se queda con su forma general y se planchan los pliegues finos (los pone la
         textura); en el bajo, atado a la caña, D se apaga;
      2. se recorren las posturas del juego y, donde un cuadro queda en voladizo, se alisa la tela YA POSADA y el cambio se devuelve a D
         (o a la malla de reposo si la postura casi no lo usa).
    casos: [(nombre, S con auxiliares, k de las 8 articulaciones)]."""
    med = _Media(pr.E, pr.n0)
    baja = np.flatnonzero((pr.P0[:, 2] < 0.32) & (np.arange(pr.n0) < pr.npan))
    PB, NB, WB = bota
    quieto = np.ones(pr.n0)
    quieto[np.unique(pr.g['tronco'][20:])] = 0                         # la cola de la camisa ya está colocada
    grado = lambda kk: np.maximum(flex, 0) @ kk[:4] + np.maximum(-flex, 0) @ kk[4:]
    # 1. compresión: área de la forma general posada entre la de reposo
    Vs = med.alisa(V, 30)
    Ds = med.alisa(D_, 45)
    a0 = _areas(Vs, pr.F)
    comp = np.zeros(pr.n0)
    for nom, S, kk in casos:
        comp = np.maximum(comp, np.clip((0.90 - _areas(posar(Vs, W, S), pr.F) / a0) / 0.25, 0, 1))
    comp = np.clip(comp * 1.6, 0, 1)
    for _ in range(8):                                                 # y su alrededor: si no, los pliegues vecinos asoman en dientes por el cruce
        comp = np.maximum(comp, 0.93 * med(comp[:, None])[:, 0])
    comp = med.alisa(comp[:, None], 4).clip(0, 1)
    D_ = Ds + (1 - comp) * (D_ - Ds) - 0.95 * comp * (V - Vs)
    pan = np.arange(pr.n0) < pr.npan
    D_ = D_ * np.where(pan, T.suave(0.24, 0.40, pr.P0[:, 2]), 1.0)[:, None]
    L0 = np.linalg.norm(V[pr.E[:, 0]] - V[pr.E[:, 1]], axis=1)
    cuenta = []
    for vu in range(vueltas + 1):
        tot = {}
        paso = 1.0 if vu < vueltas - 2 else 0.6
        for nom, S, kk in casos:
            K = grado(kk)
            M = matrices(W, S)
            X = np.einsum('nij,nj->ni', M[:, :, :3], V + D_ * K[:, None]) + M[:, :, 3]
            m, n = _voladizo(X, pr.F, med.alisa(X, 24))
            m = np.maximum(m, _tirante(X, pr.E, L0, 1.6, 0.8))
            tot[nom] = n
            if vu == vueltas:
                continue
            for _ in range(2):                                         # con margen, para que el borde de lo alisado no se note
                m = np.maximum(m, 0.7 * med(m[:, None])[:, 0])
            m = np.clip(m * 1.3, 0, 1) * quieto
            Y = X
            for _ in range(5):
                Y = Y + (0.6 * m)[:, None] * (med(Y) - Y)
            Mb = matrices(WB, S)
            B, Nb = np.einsum('nij,nj->ni', Mb[:, :, :3], PB) + Mb[:, :, 3], np.einsum('nij,nj->ni', Mb[:, :, :3], NB)
            Y[baja] += _fuera_de(Y[baja], B, Nb)
            i = np.flatnonzero(np.abs(Y - X).sum(1) > 1e-7)
            d = np.einsum('nji,nj->ni', M[i, :, :3], (Y - X)[i])       # traspuesta: como la inversa si es un giro, y no se dispara si la piel se aplasta
            d *= paso * np.minimum(1, 0.004 / np.maximum(np.linalg.norm(d, axis=1), 1e-9))[:, None]
            c = np.clip((K[i] - 0.15) / 0.35, 0, 1)[:, None]           # de pie manda la malla de reposo; flexionada, el desplazamiento
            D_[i] += d * c / np.maximum(K[i], 0.5)[:, None]
            V[i] += d * (1 - c) * 0.5
        cuenta.append(tot)
    log('pulido: cuadros vueltos antes -> después', {k: (cuenta[0][k], cuenta[-1][k]) for k in cuenta[0]})
    return V, D_, comp[:, 0]


def _sin_aux(pr, W0, D):
    """Los mismos pesos de partida devolviendo a cada hueso real lo que se llevó su auxiliar (para comparar)."""
    n = len(D.bones)
    W = W0[:, :n].copy()
    for i, (nom, padre, sigue, tipo, f) in enumerate(AUX):
        w = W0[:, n + i]
        if tipo == 'medio':
            W[:, D.bidx[padre]] += 0.5 * w
            W[:, D.bidx[sigue]] += 0.5 * w
        else:
            W[:, D.bidx[padre]] += w
    return W


def _centro(pr):
    """Vértice denso del centro de cada cuadro bajo (s = t = 0,5)."""
    nq = len(pr.F)
    c = np.zeros(nq, dtype=np.int64)
    m = np.all(np.abs(pr.st - 0.5) < 1e-9, axis=2)                 # (nq*16, 4)
    q, k = np.nonzero(m)
    c[pr.q_de[q]] = pr.FD[q, k]
    return c


def _filas_columnas(pr):
    """(rejilla, fila, columna) de la esquina 0 y sentido de cada cuadro bajo, para dibujar costuras en coordenadas de patrón."""
    ids = {k: i for i, k in enumerate(('cadera', 'pierna_l', 'pierna_r', 'tronco', 'manga_l', 'manga_r', 'cuello'))}
    out = np.full((len(pr.F), 4, 3), -1.0)
    tabla = {tuple(sorted(map(int, f))): i for i, f in enumerate(pr.F)}
    for nom, gi in ids.items():
        g = pr.g[nom]
        R, C = g.shape
        for r in range(R - 1):
            for c in range(C):
                c1 = (c + 1) % C
                q = {int(g[r, c]): (r, c), int(g[r + 1, c]): (r + 1, c), int(g[r + 1, c1]): (r + 1, c + 1), int(g[r, c1]): (r, c + 1)}
                i = tabla.get(tuple(sorted(q)))
                if i is None or len(q) < 4:
                    continue
                for k in range(4):
                    out[i, k] = (gi, *q[int(pr.F[i, k])])
    return out


def _botas_lod(sal, bo, nombres, al_atlas, huesos):
    ix = {n: i for i, n in enumerate(huesos)}
    n0 = nombres.index('bota_pala')
    P, F, UV, pz, W3 = bo['P'], bo['F'], bo['UV'], bo['pz'], bo['W']
    uvc = np.zeros_like(UV)
    for k in range(len(bo['piezas'])):
        m = pz == k
        uvc[m] = al_atlas(UV[m], n0 + k)
    import hs_botas as BO
    N = BO.normales_bota(bo)
    for lod in range(3):
        if lod == 0:
            esq = triangular(F, P)
            k = np.arange(len(F))[:, None, None]
            Ft, ut, pt = F[k, esq].reshape(-1, 3), uvc[k, esq].reshape(-1, 3, 2), np.repeat(pz, 2) + n0
        else:
            Ft, ut, pt = BO.reducida(bo, uvc, (0, 340, 74)[lod])
            pt = pt + n0
        q = P[Ft]
        ok = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 1e-10
        Ft, ut, pt = Ft[ok], ut[ok], pt[ok]
        u, inv = np.unique(Ft, return_inverse=True)
        inv = inv.reshape(Ft.shape)
        n = len(u)
        W = np.zeros((2 * n, len(huesos)))
        for j, b in enumerate(('calf_', 'foot_', 'ball_')):
            W[:n, ix[b + 'l']] = W3[u, j]
            W[n:, ix[b + 'r']] = W3[u, j]
        E = np.array([-1.0, 1, 1])
        pre = f'b{lod}_'
        sal.update({pre + 'P': np.concatenate([P[u], P[u] * E]), pre + 'N': np.concatenate([N[u], N[u] * E]), pre + 'W': W,
                    pre + 'F': np.concatenate([inv, inv[:, ::-1] + n]), pre + 'uv': np.concatenate([ut, ut[:, ::-1]]), pre + 'pz': np.concatenate([pt, pt]),
                    pre + 'D': np.zeros((2 * n, 3)), pre + 'flex': np.zeros((2 * n, 4))})


def oclusion(pr, X, dst):
    """Oclusión propia de la prenda de pie (la calcula tex_uniforme.py en C si puede; aquí solo se reserva)."""
    return np.ones(len(X), dtype=np.float32)


def angulos(D, S_pie, S_sen, S_fus):
    """Ángulos (rad) de cada conductor de pie y flexionado: [hombro_l, codo_l, hombro_r, codo_r, cadera_l, rodilla_l, cadera_r,
    rodilla_r] x (de pie, flexionado). La misma cuenta la hace flexion() en telaMaterial.js con los huesos del juego."""
    def pos(S, b):
        h = np.asarray(D.J[b][0])
        M = S[D.bidx[b]]
        return M[:3, :3] @ h + M[:3, 3]

    def ang(u, v):
        return math.acos(float(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1)))
    out = []
    for grupo, S1 in (('arm', S_fus), ('leg', S_sen)):
        for s in 'lr':
            f = []
            for S in (S_pie, S1):
                if grupo == 'arm':
                    a, b, c = pos(S, 'upperarm_' + s), pos(S, 'lowerarm_' + s), pos(S, 'hand_' + s)
                    tr = pos(S, 'pelvis') - pos(S, 'spine_03')
                else:
                    a, b, c = pos(S, 'thigh_' + s), pos(S, 'calf_' + s), pos(S, 'foot_' + s)
                    tr = pos(S, 'pelvis') - pos(S, 'spine_01')
                f.append((ang(tr, b - a), ang(b - a, c - b)))
            out += [(f[0][0], f[1][0]), (f[0][1], f[1][1])]
    return out


def flexion(D, S, ref):
    """Grado 0..1,15 de las 8 articulaciones, como flexionDe() de telaMaterial.js. Hombro y cadera solo cuentan hacia delante, que es hacia donde
    se simuló la tela: la pierna que se queda atrás en la zancada o el brazo echado atrás no llevan pliegues de estar sentado ni de apuntar."""
    def pos(b):
        h = np.asarray(D.J[b][0])
        M = S[D.bidx[b]]
        return M[:3, :3] @ h + M[:3, 3]

    def delante(alto, ancho, a, b, g0, g1):
        f = np.cross(pos(ancho + 'l') - pos(ancho + 'r'), pos(alto) - pos('pelvis'))
        v = pos(b) - pos(a)
        return float(T.suave(g0, g1, float(f @ v / np.linalg.norm(f) / np.linalg.norm(v))))
    k = np.clip((np.array(angulos(D, S, S, S))[:, 0] - ref[:, 0]) / (ref[:, 1] - ref[:, 0]), 0, 1.15)
    for j, s in enumerate('lr'):
        k[2 * j] *= delante('spine_03', 'upperarm_', 'upperarm_' + s, 'lowerarm_' + s, *DELANTE[0])
        k[4 + 2 * j] *= delante('spine_01', 'thigh_', 'thigh_' + s, 'calf_' + s, *DELANTE[1])
    return k


JUEGOS = ('honda', 'atras')                                       # posturas de hs_tela_sim.py de las que salen los otros dos juegos de arrugas
DELANTE = ((0.0, 0.40), (-0.05, 0.40))                             # de cuánto a cuánto hacia delante entra el pliegue (brazo, pierna)


def posturas(D, dst, S_pie, S_sen, S_fus):
    """[(nombre, S con auxiliares, k)]: las tres maestras y las de poses.json (clips y motor de movimiento)."""
    casos = [('pie', S_pie), ('sentada', S_sen), ('fusil', S_fus)]
    f = os.path.join(dst, 'poses.json')
    if os.path.exists(f):
        C = np.eye(4)
        C[:3, :3] = [[1, 0, 0], [0, 0, 1], [0, -1, 0]]
        casos += [(n, con_auxiliares(D, np.array([C.T @ np.array(q[b]).reshape(4, 4).T @ C for b in D.bones]))) for n, q in json.load(open(f)).items() if n[0] != '_']
    ref = np.array(angulos(D, S_pie, S_sen, S_fus))
    return [(n, S, flexion(D, S, ref)) for n, S in casos]


if __name__ == '__main__':
    A = sys.argv[1:]
    arg = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    construir(arg('--dir', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_cache', 'tela')),
              extra=[q for q in arg('--extra', '').split(',') if q], log=lambda *a: print(*a, flush=True))
