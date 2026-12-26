# Battle de Barrio - manos de los soldados (ronda 3): guante táctico con costuras, refuerzos, pliegues en los nudillos y puño, o
# guante de dedos cortados con uñas, sobre la mano del humano MakeHuman (CC0). numpy puro.
#
#   M = Manos(D)                      D: hs_body.Data
#   M.hechas['entero' | 'cortado']    malla fina esculpida (mano izquierda; la derecha es su espejo)
#   M.malla(tipo)                     malla del juego: la propia jaula de MakeHuman (sus bucles doblan bien) sobre la superficie esculpida
# Campos por vértice fino (C): u1, u2 distancia con signo (m) a los nudillos medio y de la punta, u0 al de la base; lat, dor
# (coseno hacia el costado y hacia el dorso), r radio (m), dedo 0..4 (4 = pulgar), k cuánto es dedo, puño, desnudo.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import hs_fields as HF
import hs_malla as HM
import hs_cabeza as HC

sst = HF.smoothstep
DEDOS = ('index', 'middle', 'ring', 'pinky', 'thumb')
# guante de cada cara: tipo, colores (dorso, refuerzo, palma, costura) y desgaste
# Lobos (f1, f2, f4): grafito azulado. Cuervos (f3, f5, f6): cuero y punto tabaco. Son los del uniforme de cada bando y los de primera persona.
GUANTES = {
    'f1': dict(tipo='entero', dorso='#424a57', refuerzo='#272a30', palma='#2f333a', hilo='#7f8fa6', uso=0.45),
    'f2': dict(tipo='cortado', dorso='#39414f', refuerzo='#212429', palma='#2a2d33', hilo='#6d7c93', uso=0.5),
    'f3': dict(tipo='entero', dorso='#7b5d47', refuerzo='#4d392b', palma='#5d4636', hilo='#bba084', uso=0.6),
    'f4': dict(tipo='cortado', dorso='#4a5464', refuerzo='#2b2f36', palma='#333840', hilo='#8a99af', uso=0.7),
    'f5': dict(tipo='entero', dorso='#836149', refuerzo='#533d2e', palma='#644a38', hilo='#c2a688', uso=0.7),
    'f6': dict(tipo='entero', dorso='#8c6a50', refuerzo='#594332', palma='#6c513d', hilo='#c9ad8e', uso=0.8),
}
CORTE = {0: 0.30, 1: 0.30, 2: 9.0, 3: 9.0, 4: 0.35}     # dedos cortados: fracción de la falange media donde acaba la tela


def mat_hueso(h, t, roll):
    """Ejes X, Y, Z (filas) de un hueso de Blender a partir de cabeza, punta y giro (vec_roll_to_mat3)."""
    n = (t - h) / np.linalg.norm(t - h)
    x, y, z = n
    th = 1 + y
    X = np.array([1 - x * x / th, -x, -x * z / th])
    Z = np.array([-x * z / th, -z, 1 - z * z / th])
    c, s = np.cos(roll), np.sin(roll)
    rot = lambda v: v * c + np.cross(n, v) * s + n * (n @ v) * (1 - c)
    return np.stack([rot(X), n, rot(Z)])


class Manos:
    def __init__(self, D, niveles=3, tipos=('entero', 'cortado')):
        self.D = D
        B = D.B
        body = np.array(B.groups['body'], dtype=np.int64)
        fv = np.array([list(B.fv[i]) for i in body], dtype=np.int64)
        ft = np.array([list(B.ft[i]) for i in body], dtype=np.int64)
        cols = [i for b, i in D.bidx.items() if b.endswith('_l') and b.split('_')[0] in ('hand',) + DEDOS]
        w = D.W[:, cols].sum(1)
        uv = B.vt[ft].mean(1)
        sel = (w[fv] > 0.02).all(1) & (uv[:, 0] > 0.55) & (uv[:, 1] < 0.25) & (D.co[fv].mean(1)[:, 0] > 0.3)
        vi, q = np.unique(fv[sel], return_inverse=True)
        vt, qt = np.unique(ft[sel], return_inverse=True)
        q, qt = q.reshape(-1, 4), qt.reshape(-1, 4)
        P, W = D.co[vi].astype(np.float64), D.W[vi].astype(np.float64)
        U = B.vt[vt].astype(np.float64)
        P, W, U, q, qt, pu = self.puno(P, W, U, q, qt)
        self.W0, self.P0, self.q, self.qt, self.U0 = W, P, q, qt, U
        self.puño0 = pu
        self.topo, self.lift = [HM.Topo(q, len(P))], []
        for _ in range(niveles):
            T, l = self.topo[-1].subdiv()
            self.topo.append(T)
            self.lift.append(l)
        self.tr, _ = self.topo[-1].tris()
        self.desplegar()
        self.Pf = self.sube(P)
        self.Nf = HM.vnormals(self.Pf, self.tr)
        self.C = self.campos()
        self.hechas = {t: self.esculpe(t) for t in tipos}

    def sube(self, X, liso=True):
        for l in self.lift:
            X = l(X, liso)
        return X

    # ------------------------------------------------------------------ puño: anillos nuevos hacia el antebrazo
    def puno(self, P, W, U, q, qt, anillos=(0.009, 0.020, 0.032)):
        J = self.D.J
        a = np.array(J['hand_l'][0]) - np.array(J['lowerarm_l'][0])
        a /= np.linalg.norm(a)
        T = HM.Topo(q, len(P))
        bl = max(HM.bordes(T), key=len)
        enb = np.zeros(len(P), bool)
        enb[bl] = True
        c = P[bl].mean(0)
        # aristas de borde con sus dos índices de uv y el sentido de la cara
        E, seen = [], {}
        for f in range(len(q)):
            for k in range(4):
                i, j = q[f, k], q[f, (k + 1) % 4]
                seen.setdefault((min(i, j), max(i, j)), []).append((i, j, qt[f, k], qt[f, (k + 1) % 4], f))
        E = [v[0] for v in seen.values() if len(v) == 1 and enb[v[0][0]] and enb[v[0][1]]]
        # uv: dirección hacia fuera en cada vértice de uv del borde
        esc = np.median([np.linalg.norm(U[ub] - U[ua]) / max(np.linalg.norm(P[j] - P[i]), 1e-9) for i, j, ua, ub, _ in E])
        out = {}
        for i, j, ua, ub, f in E:
            d = U[ub] - U[ua]
            n = np.array([d[1], -d[0]])
            if n @ (U[qt[f]].mean(0) - U[ua]) > 0:
                n = -n
            n /= max(np.linalg.norm(n), 1e-9)
            for u in (ua, ub):
                out[u] = out.get(u, 0) + n
        P, W, U, q, qt = list(P), list(W), list(U), q.tolist(), qt.tolist()
        lvl = np.zeros(len(P)).tolist()
        vmap, umap = {i: i for i in bl}, {u: u for u in out}
        hand, low = self.D.bidx['hand_l'], self.D.bidx['lowerarm_l']
        for r, L in enumerate(anillos):
            v2, u2 = {}, {}
            for i in bl:
                p0 = np.array(P[i])
                rad = p0 - c - a * ((p0 - c) @ a)
                # el borde de MakeHuman no es plano: los anillos se van poniendo en un plano perpendicular al antebrazo
                k = (r + 1) / len(anillos)
                ax = (p0 - c) @ a
                pn = c + rad * (1.0 + 0.035 * (r + 1)) + a * (ax * (1 - k) - L)
                P.append(pn)
                wn = np.array(W[i]) * 0
                wn[hand], wn[low] = max(0.0, 0.45 - 0.2 * r), 1 - max(0.0, 0.45 - 0.2 * r)
                W.append(wn)
                lvl.append(r + 1.0)
                v2[i] = len(P) - 1
            for u, n in out.items():
                U.append(np.array(U[u]) + n / max(np.linalg.norm(n), 1e-9) * L * esc)
                u2[u] = len(U) - 1
            for i, j, ua, ub, f in E:
                q.append([vmap[j], vmap[i], v2[i], v2[j]])
                qt.append([umap[ub], umap[ua], u2[ua], u2[ub]])
            vmap, umap = v2, u2
        return np.array(P), np.array(W), np.array(U), np.array(q), np.array(qt), np.array(lvl)

    # ------------------------------------------------------------------ UV
    def desplegar(self):
        """Dos islas (dorso y palma) cortadas por el canto del meñique; el resto de cortes son los de MakeHuman."""
        q, qt, P = self.q, self.qt, self.P0
        J = self.D.J
        m, i1, p1, c1 = (np.array(J[b][0]) for b in ('hand_l', 'index_01_l', 'pinky_01_l', 'middle_01_l'))
        z = np.cross(i1 - p1, c1 - m)
        z /= np.linalg.norm(z)
        nd = -mat_hueso(m * 0 + np.array(J['middle_01_l'][0]), np.array(J['middle_01_l'][1]), J['middle_01_l'][2])[2]
        z = z if z @ nd > 0 else -z
        v = P[q]
        n = np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 1])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        s = n @ z
        c = v.mean(1)
        # crecimiento desde las caras claramente de dorso y de palma por vecindad de uv
        ed = {}
        for f in range(len(qt)):
            for k in range(4):
                a, b = qt[f, k], qt[f, (k + 1) % 4]
                if a != b:
                    ed.setdefault((min(a, b), max(a, b)), []).append(f)
        vec = [[] for _ in range(len(q))]
        for l in ed.values():
            if len(l) == 2:
                vec[l[0]].append(l[1])
                vec[l[1]].append(l[0])
        import heapq
        dist = np.full(len(q), 1e9)
        lab = np.zeros(len(q), dtype=int)
        H = []
        for f in np.nonzero(np.abs(s) > 0.80)[0]:
            dist[f], lab[f] = 0, 1 if s[f] > 0 else 2
            H.append((0.0, int(f)))
        heapq.heapify(H)
        while H:
            d0, f = heapq.heappop(H)
            if d0 > dist[f]:
                continue
            for g in vec[f]:
                d1 = d0 + np.linalg.norm(c[f] - c[g])
                if d1 < dist[g]:
                    dist[g], lab[g] = d1, lab[f]
                    heapq.heappush(H, (d1, g))
        # islotes fuera: manda la mayor isla de cada etiqueta
        for l in (1, 2):
            comp = np.full(len(q), -1)
            k = 0
            for f0 in np.nonzero(lab == l)[0]:
                if comp[f0] >= 0:
                    continue
                pila = [f0]
                comp[f0] = k
                while pila:
                    f = pila.pop()
                    for g in vec[f]:
                        if lab[g] == l and comp[g] < 0:
                            comp[g] = k
                            pila.append(g)
                k += 1
            if k > 1:
                cnt = np.bincount(comp[comp >= 0])
                lab[(comp >= 0) & (comp != cnt.argmax())] = 3 - l
        X0, Y0, X1, Y1 = HC.RECT['guante']
        xm = (X0 + X1) / 2
        px, nq, off, esc = [], np.zeros_like(qt), 0, []
        islas = []
        for l in (1, 2):
            f = np.nonzero(lab == l)[0]
            vt, idx = np.unique(qt[f], return_inverse=True)
            idx = idx.reshape(-1, 4)
            pv = np.zeros(len(vt), dtype=np.int64)
            pv[idx.ravel()] = q[f].ravel()
            tr, _ = HM.Topo(idx, len(vt)).tris()
            U = HM.arap_uv(P[pv], tr, self.U0[vt] - self.U0[vt].mean(0), np.where(self.puño0[pv][tr].mean(1) > 0.1, 0.6, 1.0), iters=60)
            islas.append((f, idx, U, len(vt), int(HM.flips(U, tr).sum())))
        mej = []
        for (f, idx, U, nv, fl), r in zip(islas, ((X0, Y0, xm, Y1), (xm, Y0, X1, Y1))):
            mej.append(max((HC.encaja(U, r, g, 5) + (g,) for g in np.radians(np.arange(0, 360, 3))), key=lambda t: t[1]))
        k = min(t[1] for t in mej)
        for (f, idx, U, nv, fl), t, r in zip(islas, mej, ((X0, Y0, xm, Y1), (xm, Y0, X1, Y1))):
            V = (t[0] - t[0].mean(0)) * (k / t[1])
            V += np.array([(r[0] + r[2]) / 2, (r[1] + r[3]) / 2]) - (V.min(0) + V.max(0)) / 2
            px.append(V)
            nq[f] = idx + off
            off += nv
        self.px, self.esc, self.qt = np.concatenate(px), k, nq
        self.pv = np.zeros(off, dtype=np.int64)
        self.pv[nq.ravel()] = q.ravel()
        print('guante: caras', [len(i[0]) for i in islas], 'volteos', [i[4] for i in islas], 'px/mm', round(k / 1000, 2))
        T, u = HM.Topo(nq, off), self.px
        for i in range(len(self.lift)):
            T2, l = T.subdiv()
            u = l(u, False)
            T = T2
        self.uvf, self.qtf = HC.a_uv(u), T.f

    # ------------------------------------------------------------------ campos
    def campos(self):
        J, P = self.D.J, self.Pf
        Wf = np.clip(self.sube(self.W0), 0, 1)
        n = len(P)
        C = dict(u0=np.zeros(n), u1=np.zeros(n), u2=np.zeros(n), lat=np.zeros(n), dor=np.zeros(n), r=np.full(n, 0.01))
        K = np.stack([Wf[:, [self.D.bidx[f'{d}_0{k}_l'] for k in (1, 2, 3)]].sum(1) for d in DEDOS], 1)
        dedo = K.argmax(1)
        self.ejes = {}
        for i, d in enumerate(DEDOS):
            s = dedo == i
            H = [np.array(J[f'{d}_0{k}_l'][0]) for k in (1, 2, 3)] + [np.array(J[f'{d}_03_l'][1])]
            A = [mat_hueso(np.array(J[f'{d}_0{k}_l'][0]), np.array(J[f'{d}_0{k}_l'][1]), J[f'{d}_0{k}_l'][2]) for k in (1, 2, 3)]
            self.ejes[d] = (H, A)
            p = P[s]
            # falange de cada vértice: la del segmento más cercano
            best, U_, X_, Z_, R_ = np.full(len(p), 9.0), np.zeros((len(p), 3)), np.zeros(len(p)), np.zeros(len(p)), np.zeros(len(p))
            Ls = [np.linalg.norm(H[k + 1] - H[k]) for k in range(3)]
            for k in range(3):
                ax = (H[k + 1] - H[k]) / Ls[k]
                q = p - H[k]
                t = q @ ax
                tc = np.clip(t, 0, Ls[k])
                rad = q - tc[:, None] * ax
                dd = np.linalg.norm(rad, axis=1)
                m = dd < best
                rp = q - t[:, None] * ax
                best[m] = dd[m]
                tl = t if k in (0, 2) else tc
                along = tl + sum(Ls[:k])
                U_[m] = np.stack([along, along - Ls[0], along - Ls[0] - Ls[1]], 1)[m]
                X_[m], Z_[m], R_[m] = (rp @ A[k][0])[m], (-(rp @ A[k][2]))[m], np.linalg.norm(rp, axis=1)[m]
            C['u0'][s], C['u1'][s], C['u2'][s] = U_.T
            r = np.maximum(R_, 1e-4)
            C['lat'][s], C['dor'][s], C['r'][s] = X_ / r, Z_ / r, r
        C['dedo'] = dedo.astype(np.float64)
        C['L1'] = np.array([np.linalg.norm(self.ejes[d][0][1] - self.ejes[d][0][0]) for d in DEDOS])[dedo]
        C['L2'] = np.array([np.linalg.norm(self.ejes[d][0][2] - self.ejes[d][0][1]) for d in DEDOS])[dedo]
        C['L3'] = np.array([np.linalg.norm(self.ejes[d][0][3] - self.ejes[d][0][2]) for d in DEDOS])[dedo]
        C['k'] = sst(0.45, 0.85, K.max(1))
        C['puño'] = self.sube(self.puño0)
        # mano: ejes del dorso y coordenadas (x a lo ancho, y de muñeca a nudillos, en metros)
        m, i1, p1, c1 = (np.array(J[b][0]) for b in ('hand_l', 'index_01_l', 'pinky_01_l', 'middle_01_l'))
        y = (c1 - m) / np.linalg.norm(c1 - m)
        x = i1 - p1
        x = x - (x @ y) * y
        x /= np.linalg.norm(x)
        z = np.cross(x, y)
        nd = sum(-self.ejes[d][1][0][2] for d in DEDOS[:4])
        z = z if z @ nd > 0 else -z
        self.marco = np.stack([x, y, z])
        q = P - m
        C['hx'], C['hy'], C['hz'] = q @ x, q @ y, q @ z
        C['hd'] = self.Nf @ z                               # +1 dorso, -1 palma
        return C

    # ------------------------------------------------------------------ esculpido
    def esculpe(self, tipo):
        P, N, C = self.Pf, self.Nf, self.C
        # la uña y las arrugas de la mano desnuda no se ven a través de la tela: se alisa la malla donde hay guante
        cor0 = np.array([CORTE[int(d)] if tipo == 'cortado' else 9.0 for d in range(5)])[C['dedo'].astype(int)]
        w = np.where(C['k'] > 0.3, sst(-0.001, -0.003, C['u1'] - cor0 * C['L2']), 1.0) * 0.9
        E = self.topo[-1].edges
        P = HM.smooth_attr(P, E, 40, 0.5, w)
        N = HM.vnormals(P, self.tr)
        g = lambda v, s: np.exp(-(v / s) ** 2)
        pulgar = C['dedo'] == 4
        k = C['k']
        dor, pal, lad = sst(0.15, 0.6, C['dor']), sst(0.15, 0.6, -C['dor']), 1 - np.abs(C['dor'])
        # ---- hasta dónde llega la tela
        cor = np.array([CORTE[int(d)] if tipo == 'cortado' else 9.0 for d in range(5)])[C['dedo'].astype(int)]
        fin = C['u1'] - cor * C['L2']                       # < 0 tela, > 0 piel
        tela = np.where(k > 0.3, sst(0.0004, -0.0004, fin), 1.0)
        d = np.zeros(len(P))
        g_t = 0.0011 + 0.0004 * (1 - k)
        d += tela * g_t
        # vivo del borde cortado
        d += tela * g(fin + 0.0016, 0.0011) * 0.0007 * (k > 0.3)
        # ---- dedos: pliegues sobre los nudillos, surcos de flexión, almohadillas y costura lateral
        for u, L, am in ((C['u1'], C['L2'], 1.0), (C['u2'], C['L3'], 0.75)):
            amp = np.where(tela > 0.5, 1.0, 0.45) * am
            ond = 0.0005 * np.sin(C['lat'] * 5 + C['dedo'] * 2)
            for o, a in ((-0.0045, 0.7), (0.0, 1.0), (0.0042, 0.75)):
                d -= k * dor * amp * a * 0.00075 * g(u - o - ond, 0.0010)
                d += k * dor * amp * a * 0.00045 * g(u - o - ond - 0.0021, 0.0013)
            d -= k * pal * amp * 0.0010 * g(u, 0.0014)
            d += k * pal * amp * 0.0005 * (g(u - 0.0035, 0.002) + g(u + 0.0035, 0.002))
            d += k * dor * 0.0006 * g(u, 0.006)             # nudillo
        caja = lambda v, a, b, e: sst(a - e, a + e, v) * sst(b + e, b - e, v)
        # almohadillas del dorso (primera y segunda falange) y refuerzo de la yema
        alm = np.maximum(caja(C['u0'], 0.36 * C['L1'], C['L1'] - 0.0085, 0.0007) * ~pulgar, caja(C['u1'], 0.0085, C['L2'] - 0.0062, 0.0006))
        alm = alm * sst(0.40, 0.55, C['dor']) * k * tela
        d += alm * 0.0011
        yema = sst(0.0030, 0.0042, C['u2']) * sst(0.05, 0.25, -C['dor']) * k * tela
        d += yema * 0.00035
        # costura lateral del dedo, en relieve
        cos_ = g(C['dor'] - (-0.08), 0.085) * k * tela
        d += cos_ * 0.00042
        # ---- dorso de la mano: nudillos, tendones y pliegues de la tela
        m = 1 - k
        for i in range(4):
            H = self.ejes[DEDOS[i]][0][0]
            dist = np.linalg.norm(P - H - self.marco[2] * 0.009, axis=1)
            d += g(dist, 0.0085) * sst(0.0, 0.5, C['hd']) * 0.0017
        valle = np.cos((C['hx'] + 0.004) / 0.0205 * np.pi * 2)
        d += m * sst(0.3, 0.8, C['hd']) * sst(0.035, 0.07, C['hy']) * valle * 0.0004
        q = np.stack([C['hx'] * 0.35, C['hy'], C['hz'] * 0.35], 1)
        pl = 1 - np.abs(HF.fbm3(q, 95.0, 3, 5))
        d += m * (sst(0.55, 1.0, pl) - 0.4) * 0.0010 * (0.35 + 0.65 * sst(0.045, 0.01, C['hy'])) * tela
        # refuerzos de la palma: talón (dos piezas) y base de los dedos
        rx, ry = C['hx'], C['hy']
        sd = np.maximum.reduce([0.0165 - np.hypot(rx + 0.020, (ry - 0.032) * 0.62), 0.0150 - np.hypot(rx - 0.024, (ry - 0.030) * 0.70),
                                np.minimum(0.0085 - np.abs(ry - 0.078), 0.036 - np.abs(rx))])
        ref = sst(-0.0005, 0.0005, sd) * sst(0.1, 0.4, -C['hd']) * m * tela
        d += ref * 0.0008
        # talones carnosos y línea de la vida
        d += m * sst(0.2, 0.7, -C['hd']) * (0.0016 * g(np.hypot(rx - 0.024, ry - 0.030), 0.017) - 0.0012 * g(rx - 0.004 - 0.30 * (ry - 0.05), 0.0035) * caja(ry, 0.025, 0.075, 0.01))
        # ---- puño: canalé elástico y ribete
        pu = C['puño']
        ang = np.arctan2(C['hz'], C['hx'])
        d += sst(0.1, 0.6, pu) * (0.0008 + 0.00045 * np.sin(ang * 26))
        d += g(pu - 0.35, 0.10) * 0.0009 + g(C['hy'] - 0.004, 0.0035) * m * 0.0006
        # ---- uñas de los dedos desnudos
        une = np.zeros(len(P))
        if tipo == 'cortado':
            an, la = np.where(pulgar, 0.0074, 0.0058), np.where(pulgar, 0.0080, 0.0067)
            yy, xx = C['u2'] - (C['L3'] * 0.98 - la * 0.92), C['lat'] * C['r']
            e = np.power(np.abs(xx / an) ** 3 + np.abs(yy / la) ** 3, 1 / 3)
            une = sst(1.03, 0.94, e) * sst(0.1, 0.35, C['dor']) * (1 - tela) * k
            surco = g(e - 1.07, 0.075) * sst(0.1, 0.35, C['dor']) * (1 - tela) * k
            d += une * 0.00022 - surco * 0.00042 + g(e - 1.28, 0.13) * sst(0.1, 0.4, C['dor']) * (1 - tela) * k * 0.00035
        Pn = P + N * d[:, None]
        X = dict(tela=tela, alm=alm, yema=yema, ref=ref, sd=sd, fin=np.where(k > 0.3, fin, -0.05), une=une)
        return dict(P=Pn, N=HM.vnormals(Pn, self.tr), X=X, H=d - g_t * tela)

    # ------------------------------------------------------------------ malla del juego
    def malla(self, tipo):
        """Jaula de MakeHuman proyectada: P, N, triángulos, uv de casilla por esquina, pesos, clase de cada triángulo."""
        h = self.hechas[tipo]
        n0 = len(self.P0)
        T = HM.Topo(self.q, n0)
        tr, f = T.tris()
        a = np.where(np.arange(len(tr)) < len(tr), 0, 0)
        m = len(self.q)
        k = np.concatenate([np.tile([0, 1, 2], (m, 1)), np.tile([0, 2, 3], (m, 1))])
        q = np.concatenate([self.q[:, [0, 1, 2]], self.q[:, [0, 2, 3]]])
        qf = np.concatenate([np.arange(m)] * 2)
        ok = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])
        uv = HC.a_uv(self.px)[self.qt][qf[:, None], k][ok]
        tela = h['X']['tela'][:n0][q[ok]].mean(1)
        return dict(P=h['P'][:n0], N=h['N'][:n0], F=q[ok], uv=uv, W=self.W0, clase=np.where(tela > 0.5, HC.CLASE['guante'], HC.CLASE['piel']))


def espejo_pesos(D, W):
    """Pesos de la mano derecha a partir de los de la izquierda."""
    W2 = np.zeros_like(W)
    for b, i in D.bidx.items():
        if i < W.shape[1] and W[:, i].any():
            W2[:, D.bidx[b[:-2] + '_r' if b.endswith('_l') else b]] = W[:, i]
    return W2


def guarda(M, D, fid, ruta, ao):
    """Datos de la mano (izquierda) de una cara para tex_manos.py."""
    G = GUANTES[fid]
    h, m = M.hechas[G['tipo']], M.malla(G['tipo'])
    a = {k: np.asarray(v, dtype=np.float32) for k, v in M.C.items()}
    a.update({'x_' + k: np.asarray(v, dtype=np.float32) for k, v in h['X'].items()})
    tmp = ruta + '.tmp~.npz'
    np.savez(tmp, fP=h['P'].astype(np.float32), fN=h['N'].astype(np.float32), fP0=M.Pf.astype(np.float32), H=h['H'].astype(np.float32), qf=M.topo[-1].f,
             quv=M.uvf[M.qtf].astype(np.float32), P=m['P'], N=m['N'], F=m['F'], uv=m['uv'], ao=ao.astype(np.float32), **a)
    os.replace(tmp, ruta)
