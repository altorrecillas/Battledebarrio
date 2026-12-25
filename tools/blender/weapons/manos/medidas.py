"""medidas.py <arma>[:R][.gesto] [poses.json] : ángulos de muñeca y dedos (grados), codo y penetración de una pose ya guardada (la del taller o la de otro poses.json)"""
import sys, json, numpy as np, lab, poses as PP
B, H, m = lab.B, lab.H, lab.MANO
def mide(w, f=None, log=print):
    base, _, g = w.partition('.'); base, _, lado = base.partition(':'); lado = lado or 'L'; m = lab.MANOS[lado]; P = json.load(open(f or H.POSES)); p = P[base + '/Arm_' + lado + ('.' + g if g else '')]; spec = PP.POSES.get(base + (':R' if lado == 'R' else ''), {'lado': lado, 'caja': (0, 0, .015)}); spec = spec['gestos'][g] if g else spec
    M = np.array([np.array(p[n]) @ m.rest[i] for i, n in enumerate(H.HUESOS)]); Ms = [np.array(p[n]) for n in H.HUESOS]
    r0 = m.rest[0][:3, :3]; u = r0.T @ Ms[0][:3, :3].T @ Ms[1][:3, :3] @ r0 @ np.array([0, 1., 0])   # codo -> muñeca en el marco de la mano
    fl, de = np.degrees(np.arctan2(u[2], u[1])), np.degrees(np.arcsin(np.clip(-m.lado * u[0], -1, 1)))
    log('%s muñeca: %s %.0f, desviación %.0f, ángulo total %.0f' % (w, 'flexión' if fl > 0 else 'extensión', abs(fl), de, np.degrees(np.arccos(np.clip(u[1], -1, 1)))))
    cod = M[0][:3, 3] - .27 * (M[0][:3, :3] @ u); log('  codo (%.3f %.3f %.3f)  palma (%.3f %.3f %.3f)' % (*cod, *(np.array(p['hand']) @ np.array([0, .05, -.0175, 1]))[:3]))
    for i, d in enumerate(('índice', 'corazón', 'anular', 'meñique', 'pulgar')):
        t = []
        for k in range(3):
            b = 2 + 3 * i + k; R = np.linalg.inv(M[B.PADRE[b]] @ m.rel[b])[:3, :3] @ M[b][:3, :3]; t.append(np.degrees(np.arctan2(-R[2, 1], R[1, 1]) ))
        log('  %-8s %s' % (d, ' '.join('%5.0f' % x for x in t)))
    gr, est = lab.rejillas(base, spec); z = B.hundido(est or gr, lab.R, lado, Ms); log('  piel dentro del arma: %.2f cm2 a más de 1,5 mm, %.2f a más de 3 mm, máximo %.1f mm' % z[:3])
    X = z[3]; pz = lab.R[lado + '_pz']; T = lab.R[lado + '_lv'].reshape(-1, 3); T = T[pz[T[:, 0]] == 0]; k = B.saca(gr, X, T, int((pz == 0).sum())); d = B.muestra(est or gr, X[T].mean(1))[0] * 1e3
    log('  tras ajustar la piel (%d vértices, hasta %.1f mm): lo más hondo %.1f mm' % (*k, -d.min()))
if __name__ == '__main__': mide(*sys.argv[1:3])
