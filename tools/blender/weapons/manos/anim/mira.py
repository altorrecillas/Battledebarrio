"""mira.py <json>… : traza de anim.mjs. Paradas en el aire, velocidad y salto máximos, palma en pantalla, manos fuera del arma, hombro-palma y corte de la manga (centro)"""
import sys, json, math, numpy as np
for f in sys.argv[1:]:
    J = json.load(open(f)); T = J['tr']; fov = 49 if J['ads'] else 56; k = 1 / math.tan(math.radians(fov / 2)); t = np.array([s['t'] for s in T]); print('==', f, '%.2f s' % t[-1])
    ndc = lambda P: np.stack([np.where(P[:, 2] < -.01, P[:, 0] * k / (16 / 9) / -P[:, 2], 9), np.where(P[:, 2] < -.01, P[:, 1] * k / -P[:, 2], -9)], 1)
    seg = lambda b: ' '.join('%.2f-%.2f' % (t[i], t[j - 1]) for i, j in zip(np.flatnonzero(np.diff(np.r_[0, b.astype(int)]) == 1), np.flatnonzero(np.diff(np.r_[b.astype(int), 0]) == -1) + 1)) or 'nunca'
    for l in 'LR':
        if not T[0][l]: continue
        P = np.array([s[l][:3] for s in T]); h = np.array([s['h' + l] for s in T]); e = np.array([s['e' + l] for s in T]); dt = np.diff(t); v = np.linalg.norm(np.diff(h, axis=0), axis=1) / np.maximum(dt, 1e-4)
        par = [t[i] for i in range(2, len(v) - 2) if v[i] < .12 and v[i] <= v[i - 1] and v[i] < v[i + 1] and v[max(0, i - 25):i].max(initial=0) > .35 and v[i:i + 25].max(initial=0) > .35]
        n = ndc(P); dentro = (abs(n) < 1).all(1); c = ndc(e); ce = (abs(c) < 1).all(1); S = np.array([-.18 if l == 'L' else .18, -.22, .03]); d = np.linalg.norm(P - S, axis=1); q = np.array([s[l][3:] for s in T]); w = np.degrees(2 * np.arccos(np.clip(abs((q[1:] * q[:-1]).sum(1)), 0, 1))) / np.maximum(dt, 1e-4)
        print('  %s: vmáx %.1f m/s (t %.2f), giro máx %.0f°/s (t %.2f), paradas %d [%s] | palma en pantalla %.0f%% (%s) | fuera del arma: %s | hombro-palma %.2f | corte y máx %.2f, en pantalla: %s' % (l, v.max(), t[v.argmax()], w.max(), t[w.argmax()], len(par), ' '.join('%.2f' % x for x in par), 100 * dentro.mean(), seg(dentro), seg(np.linalg.norm(h, axis=1) > .004), d.max(), c[:, 1].max(), seg(ce)))
