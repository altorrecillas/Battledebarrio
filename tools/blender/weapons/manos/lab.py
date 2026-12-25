"""lab.py: banco de pruebas sin Blender (la malla de distancias tiene que estar ya en cache/, la hace prueba.py).
   python3 lab.py <arma> <etiqueta> [vistas] [--px 600] [--glb]      usa poses.POSES[arma]; <arma>.<gesto> (mag, ch…) resuelve un gesto; dibujo en out/<arma>_<etiqueta>.jpg"""
import os, sys, time, json
TALLER = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('OMP_NUM_THREADS', '4')
sys.path.insert(0, TALLER + '/..'); sys.path.insert(0, TALLER)
import numpy as np, arms_hi as H, bdb_manos as B
SAL = os.path.normpath(TALLER + '/../_build/manos'); os.makedirs(SAL, exist_ok=True)   # dibujos y pruebas (fuera de git)
PUB = os.path.normpath(TALLER + '/../../../../public/assets/weapons')
G = np.load(TALLER + '/rig.npz'); R = np.load(H.hp('rest.npz')); MANOS = {'L': B.Mano(G['L_rest'], G['L_len'], -1, R), 'R': B.Mano(G['R_rest'], G['R_len'], 1, R)}; MANO = MANOS['L']


def arma(wid, solo=None, T=None, sin=()):
    g = H.Glb(PUB + '/%s.glb' % wid); no = ['Lens', 'Reticle', *sin]
    if solo: no += [n.get('name') for n in g.j['nodes'] if 'mesh' in n and n.get('name') not in solo]
    A = H.solido(g, no=no); return A if T is None else A @ np.array(T)[:3, :3].T + np.array(T)[:3, 3]   # T: la pieza ya colocada en otro sitio


def otra(wid, nodo):
    """triángulos de la otra mano ya posada (poses.json): para la segunda mano es parte de lo que se agarra"""
    p = json.load(open(H.POSES))[wid + '/' + nodo]; k = nodo[4]; X = H.pose_mesh(R, k, [np.array(p[n]) for n in H.HUESOS]); T = R[k + '_lv'].reshape(-1, 3); T = T[R[k + '_pz'][T[:, 0]] == 0]
    if 'malla' in p: z = np.load(H.hp(p['malla'])); B.saca(dict(lo=z['lo'], h=float(z['h']), D=z['mm'].astype(np.float32) / 1e3), X, T, int((R[k + '_pz'] == 0).sum()))
    return X[T]


def rejillas(wid, spec):
    """(lo que se agarra, lo que estorba): spec['pieza'] = nodos que coge la mano; sin ella, el arma entera"""
    k = dict(cache=H.hp('')); c = caja(spec); todo = np.concatenate([arma(wid, sin=spec.get('sin', ()))] + [otra(wid, n) for n in spec.get('con', ())])
    return (B.malla_dist(arma(wid, spec['pieza'], spec.get('pieza_T')), *c, **k), B.malla_dist(todo, *c, **k)) if 'pieza' in spec else (B.malla_dist(todo, *c, **k), None)


def caja(spec):
    c = np.array(spec['caja'] if 'caja' in spec else spec['palma']); return c - (.16, .20, .16), c + (.13, .20, .13)


def resuelve(wid, spec, log=print, **k):
    lado = spec.get('lado', 'L'); mano = MANOS[lado]; grid, est = rejillas(wid, spec); inf = B.resuelve(mano, grid, spec, estorbo=est, **k); inf['grid'] = grid; inf['lado'] = lado
    if 'pieza_T' in spec: inf['pieza'] = arma(wid, spec['pieza'], spec['pieza_T'])
    if log: B.imprime(inf, log)
    Ms = list(inf['M'][0] @ mano.inv); z = B.hundido(grid, R, lado, Ms); inf['Ms'] = Ms
    if log: log('  malla: %.2f cm2 a más de 1,5 mm, %.2f a más de 3 mm, máximo %.1f mm' % z[:3])
    X = z[3]; pz = R[lado + '_pz']; T = R[lado + '_lv'].reshape(-1, 3); T = T[pz[T[:, 0]] == 0]; m = B.saca(grid, X, T, int((pz == 0).sum()))
    if log: log('  %d vértices sacados (hasta %.1f mm)' % m)
    inf['X'] = X; return inf


def libre(inf):
    """la mano que sujeta, con los dedos abiertos y sueltos: gesto de paso entre un agarre y otro (el juego solo usa los dedos)"""
    q = inf['q'][:1].copy() if np.ndim(inf['q']) == 2 else np.array(inf['q'])[None]
    q[:, :6] = 0
    q[0, 8:24] = np.ravel([(a, b, .5 * b, c) for a, b, c in ((8, 24, 4), (13, 27, 1), (18, 30, -2), (23, 32, -5))])
    q[0, 24:29] = q[0, 24:29] * (.6, 1, .6, .6, .6) + (0, 12, 0, 4, 6)
    return list(MANO.huesos(q, inf['base'][:1])[1][0] @ MANO.inv)


def dibuja(wid, inf, vistas, out, px=600, clave=None, base=None):
    """base: carpeta del GLB del que salen el arma y la otra mano"""
    import vistas as Vi
    lado = inf.get('lado', 'L'); src = (base or PUB) + '/%s.glb' % wid
    T, N, C, lh = Vi.carga(src)
    # fuera el brazo izquierdo publicado
    g = H.Glb(src); n0 = 0
    for nd in g.j['nodes']:
        n = nd.get('name', '')
        if 'mesh' not in nd or n in ('Lens', 'Reticle', 'Arm_R_Bolt'): continue
        k = sum(g.j['accessors'][p['indices']]['count'] // 3 for p in g.j['meshes'][nd['mesh']]['primitives'])
        if n == 'Arm_' + lado: m = np.ones(len(T), bool); m[n0:n0 + k] = False; T, N, C = T[m], N[m], C[m]; break
        n0 += k
    X = inf['X']; lv = R[lado + '_lv']; tri = np.arange(len(lv)).reshape(-1, 3); nn = H.corner_normals(X, lv, tri, R[lado + '_sid']).reshape(-1, 3, 3)
    T = np.concatenate([T, X[lv].reshape(-1, 3, 3)]); N = np.concatenate([N, nn]); col = np.array([(.78, .56, .42), (.55, .50, .48), (.9, .5, .3), (.45, .52, .42), 0 * np.ones(3), (.3, .3, .3), (.62, .48, .40)])
    C = np.concatenate([C, col[R[lado + '_pz'][lv[::3]]]]); lh = inf['base'][0] @ np.array([0, .05, -.0175, 1])
    if 'pieza' in inf:
        Q = inf['pieza']; n = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        T = np.concatenate([T, Q]); N = np.concatenate([N, np.repeat(n[:, None], 3, 1)]); C = np.concatenate([C, np.tile((.75, .2, .15), (len(Q), 1))])
    A = ([n for n in g.j['nodes'] if n.get('name') == 'ADS'] or [dict(translation=(0, 0, 0))])[0]['translation']; Vi.hoja((T, N, C, lh[:3]), wid, vistas, out, px, (-A[0], A[2] + .05, -A[1]))


if __name__ == '__main__':
    a = sys.argv[1:]; opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    import poses as PP
    wid, et = a[:2]; wid, _, gesto = wid.partition('.'); wid, _, lado = wid.partition(':'); lado = lado or 'L'; base = opt('--base', None); vi = a[2] if len(a) > 2 and not a[2].startswith('--') else 'fpz,izq,derdel,del,deb,izqdel'
    spec = PP.POSES[wid + (':R' if lado == 'R' else '')]; clave = wid + '/Arm_' + lado + ('.' + gesto if gesto else '')
    if gesto: spec = dict(spec['gestos'][gesto])
    inf = resuelve(wid, spec); H.poses_guardar(clave, inf['Ms'], os.path.basename(inf['grid']['f'])); np.save(SAL + '/%s_q.npy' % a[0], inf['q'])
    if not gesto and lado == 'L' and spec.get('libre', True): H.poses_guardar(clave + '.libre', libre(inf))
    if '--glb' in a: H.swap([wid], PUB, SAL)
    if vi != 'no': dibuja(wid, inf, vi.split(','), SAL + '/%s_%s.jpg' % (a[0], et), int(opt('--px', 600)), base=base)
