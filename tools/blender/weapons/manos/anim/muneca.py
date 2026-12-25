"""muneca.py <arma> <accion> <json> : giro de cada mano sobre el arma y ángulo de la muñeca (flexión, desviación, total) en un instante de anim.mjs"""
import sys, json, numpy as np; sys.path.insert(0, __import__('os').path.join(sys.path[0], '..'))
import lab
H = lab.H; PO = json.load(open(H.POSES)); C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])
z = json.load(open(sys.argv[3])); mat = lambda a: np.array(a).reshape(4, 4).T
for F in z['fr']:
    A = {e['n']: e for e in F['N']}; b = A.get('Body') or next(e for e in F['N'] if 'Arm' not in e['n']); r = []
    for l in 'LR':
        e = A.get('Arm_' + l); p = PO.get(sys.argv[1] + '/Arm_' + l)
        if not e or 'b' not in e: continue
        g = np.degrees(np.arccos(np.clip((np.trace(mat(b['m'])[:3, :3].T @ mat(e['m'])[:3, :3]) - 1) / 2, -1, 1))); m = lab.MANOS[l]; r0 = m.rest[0][:3, :3]
        Q = C.T @ (mat(e['b'][0])[:3, :3].T @ mat(e['b'][1])[:3, :3]) @ C; u = r0.T @ np.array(p['hand'])[:3, :3].T @ Q @ np.array(p['forearm'])[:3, :3] @ r0 @ np.array([0, 1., 0])
        fl, de = np.degrees(np.arctan2(u[2], u[1])), np.degrees(np.arcsin(np.clip(-m.lado * u[0], -1, 1))); r.append('%s: gira %4.1f, flex %4.0f desv %4.0f total %3.0f' % (l, g, fl, de, np.degrees(np.arccos(np.clip(u[1], -1, 1)))))
    print('%-13s %-8s %.2f  %s' % (sys.argv[1], sys.argv[2], F['t'], ' | '.join(r)))
