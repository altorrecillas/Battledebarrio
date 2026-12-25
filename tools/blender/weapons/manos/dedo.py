"""dedo.py <arma>… [--ver etiqueta] : gesto «dedo» de la mano derecha: el índice fuera del guardamonte, tendido a lo largo del armazón.
Solo cambian los 4 giros del índice (nudillo, separación, media, punta) sobre la pose guardada de Arm_R; búsqueda por rejilla en dos pasadas."""
import sys, json, itertools, numpy as np, lab, poses as PP
B, H, m = lab.B, lab.H, lab.MANOS['R']
GAT = {'toro_ar': (.066, .055), 'halcon_sr': (.060, .037), 'trueno_sg': (.114, .002), 'chispa_smg': (.049, .046), 'bravo_pistol': (.060, .036)}   # gatillo: y, z
SUBE = {'trueno_sg': (.012, 0.), 'bravo_pistol': (.006, .10)}   # altura de la yema sobre el gatillo y pendiente


def busca(w, log=print):
    p = json.load(open(H.POSES))[w + '/Arm_R']; Ms = [np.array(p[n]) for n in H.HUESOS]; M = np.array([Ms[i] @ m.rest[i] for i in range(17)]); g, _ = lab.rejillas(w, {'lado': 'R', 'caja': (0, 0, .015)})
    yg, zg = GAT[w]; dz, pe = SUBE.get(w, (.008, .0)); obj = np.array([.016, yg + .028, zg + dz]); v = np.flatnonzero(np.isin(m.hueso, (2, 3, 4))); yema = m.yema[0][v]

    def prueba(Q):
        n = len(Q); MM = np.repeat(M[None], n, 0); q = np.zeros((n, B.NP)); q[:, 8:12] = Q; r = np.radians(q); L = m.lado
        for b, R in ((2, B.Rz(L * r[:, 11]) @ B.Rx(-r[:, 8])), (3, B.Rx(-r[:, 9])), (4, B.Rx(-r[:, 10]))):
            A = MM[:, B.PADRE[b]] @ m.rel[b]; A[:, :3, :3] = A[:, :3, :3] @ R; MM[:, b] = A
        A = MM[:, m.bi[v]]; P = np.einsum('vk,bvkij,vkj->bvi', m.bw[v], A[..., :3, :], m.bp[v], optimize=True); d = B.muestra(g, P)[0] * 1e3
        pen = np.maximum(-.6 - d, 0); y = d[:, yema].min(1); k0, k1, k2 = MM[:, 2, :3, 3], MM[:, 3, :3, 3], m.eje(MM, 4, 1.); u = k2 - k0; u /= np.linalg.norm(u, axis=1, keepdims=True); f = B.unit((0, 1., pe)); tip = m.eje(MM, 4, .55, z=-.0085)
        c = .8 * (pen ** 2).sum(1) + .25 * np.minimum(abs(y), 25) ** 2 + (B.angulo(u, f) / 9) ** 2 + (((tip - obj) * 1e3 / (9., 14., 7.)) ** 2).sum(1) + ((Q[:, 0] - 14) / 22) ** 2 + ((Q[:, 1] - 16) / 12) ** 2 + ((Q[:, 2] - 9) / 9) ** 2 + (Q[:, 3] / 7) ** 2 + 6 * np.maximum(.0085 - tip[:, 0], 0) * 1e3
        return c, MM, d, y, tip, u
    E = [np.linspace(-14, 60, 13), np.linspace(2, 50, 9), np.linspace(2, 34, 6), np.linspace(-12, 12, 9)]
    for paso in range(4):
        Q = np.array(list(itertools.product(*E))); C = [prueba(q)[0] for q in np.array_split(Q, max(1, len(Q) // 1500))]; b = Q[np.concatenate(C).argmin()]; h = [(e[1] - e[0]) for e in E]; E = [np.clip(np.linspace(x - k * .8, x + k * .8, 7), lo, hi) for x, k, lo, hi in zip(b, h, (-15, 0, 0, -13), (70, 90, 50, 13))]
    c, MM, d, y, tip, u = prueba(b[None]); N = [MM[0, i] @ m.inv[i] if i in (2, 3, 4) else Ms[i] for i in range(17)]
    log('%-13s coste %.1f  índice %s  yema a %.1f mm, lo más hondo %.1f mm, punta (%.3f %.3f %.3f), dirección (%.2f %.2f %.2f)' % (w, c[0], ' '.join('%.0f' % x for x in b), y[0], -d.min(), *tip[0], *u[0])); H.poses_guardar(w + '/Arm_R.dedo', N); return N, g


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; I = []
    for w in a:
        N, g = busca(w)
        if '--ver' in sys.argv:
            X = H.pose_mesh(lab.R, 'R', N); f = lab.SAL + '/%s.dedo.jpg' % w; lab.dibuja(w, {'lado': 'R', 'X': X, 'base': [N[0] @ m.rest[0]]}, ['der', 'izq', 'del', 'deb'], f, 330); I.append(f)
    if I:
        import os
        from PIL import Image
        J = [Image.open(f) for f in I]; o = Image.new('RGB', (max(i.width for i in J), sum(i.height for i in J))); y = 0
        for i in J: o.paste(i, (0, y)); y += i.height
        o.save(lab.SAL + '/dedos.jpg', quality=88)
