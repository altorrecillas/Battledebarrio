"""hoja_anim.py <arma> <salida.jpg> [--cols 4] [--alto 400] [--glb carpeta] [--rec x0,y0,x1,y1 (0..1)] : dibuja anim/<arma>.json (anim.mjs) por CPU"""
import os, sys, json, math; import numpy as np
AQ = os.path.dirname(os.path.abspath(__file__)); T0 = os.path.dirname(AQ); sys.path.insert(0, T0); sys.path.insert(0, T0 + '/..')
import arms_hi as H, vistas as Vi
from PIL import Image, ImageDraw
from concurrent.futures import ProcessPoolExecutor
PUB = os.path.normpath(T0 + '/../../../../public/assets/weapons')
COL = {'Arm_L': (.78, .56, .42), 'Arm_R': (.60, .62, .44), 'Mag': (.75, .25, .18), 'ChargingHandle': (.95, .5, .1), 'Bolt': (.6, .6, .65), 'Shell': (.8, .15, .1), 'Arm_R_Bolt': (.60, .62, .44)}


def glb(w, base):
    p = '%s/%s.glb' % (base, w); g = H.Glb(p if os.path.exists(p) else PUB + '/%s.glb' % w); D = {}
    for nd in g.j['nodes']:
        if 'mesh' not in nd or nd.get('name') in ('Lens', 'Reticle'): continue
        for k, pr in enumerate(g.j['meshes'][nd['mesh']]['primitives']):
            at = pr['attributes']; q = lambda n: H.acc(g.j, g.B, at[n]).astype(float); D[nd['name'], k] = (q('POSITION'), q('NORMAL'), H.acc(g.j, g.B, pr['indices']).reshape(-1, 3), (q('JOINTS_0').astype(int), q('WEIGHTS_0') / 255) if 'JOINTS_0' in at else None)
    return D


def cuadro(a):
    f, G, fov, alto, rec = a; TT, NN, CC = [], [], []
    for e in f['N']:
        d = G.get((e['n'], e['i']))
        if d is None: continue
        v, n, i, sk = d; M = np.array(e['m']).reshape(4, 4).T
        if sk and 'b' in e:
            B = np.array(e['b']).reshape(-1, 4, 4).transpose(0, 2, 1); w = sk[1] / sk[1].sum(1, keepdims=True); S = np.einsum('vk,vkij->vij', w, B[sk[0]]); v = np.einsum('vij,vj->vi', S[:, :3, :3], v) + S[:, :3, 3]; n = np.einsum('vij,vj->vi', S[:, :3, :3], n)
        else: v = v @ M[:3, :3].T + M[:3, 3]; n = n @ M[:3, :3].T
        TT.append(v[i]); NN.append(n[i]); CC.append(np.tile(COL.get(e['n'], (.30, .38, .50)), (len(i), 1)))
    W = round(alto * 16 / 9); x0, y0, x1, y1 = rec; esc = 1 / (y1 - y0); fo = alto * esc / 2 / math.tan(math.radians(fov / 2)); Wt, Ht = W * esc, alto * esc
    im = Vi.dibuja(np.concatenate(TT), np.concatenate(NN), np.concatenate(CC), np.zeros(3), np.eye(3), fo, round(Wt * (x1 - x0)), alto, Wt * (.5 - x0), Ht * (.5 - y0)); ImageDraw.Draw(im).text((5, 3), '%.3f' % f['t'], (255, 255, 0)); return im


if __name__ == '__main__':
    a = sys.argv[1:]; opt = lambda k, d: a[a.index(k) + 1] if k in a else d; J = json.load(open(opt('--json', AQ + '/%s.json' % a[0]))); base = opt('--glb', T0 + '/glb'); G = glb(a[0], base)
    if J['gear']: G.update(glb(J['gear'], base))
    rec = tuple(float(x) for x in opt('--rec', '0,0,1,1').split(',')); alto, C = int(opt('--alto', 360)), int(opt('--cols', 4)); fov = float(opt('--fov', 49 if J['ads'] else 56))
    with ProcessPoolExecutor(4) as ex: I = list(ex.map(cuadro, [(f, G, fov, alto, rec) for f in J['fr']]))
    w, h = I[0].size; o = Image.new('RGB', (C * (w + 3), (h + 3) * -(-len(I) // C)))
    for k, i in enumerate(I): o.paste(i, (k % C * (w + 3), k // C * (h + 3)))
    o.save(a[1], quality=88); print(a[1], o.size)
