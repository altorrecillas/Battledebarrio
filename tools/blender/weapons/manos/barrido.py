# barrido.py <arma[:R][.gesto]> <etiqueta> <vistas> : variantes PP.VAR[clave] en paralelo, con contacto de palma y falanges
import sys, os
os.environ['OMP_NUM_THREADS'] = '1'
from concurrent.futures import ProcessPoolExecutor
import numpy as np, lab, poses as PP
lab.R = {k: lab.R[k] for k in lab.R.files}
def contacto(inf, gr):
    k = inf['lado']; X, R = inf['X'], lab.R; pz = R[k + '_pz']; T = R[k + '_lv'].reshape(-1, 3); T = T[pz[T[:, 0]] == 0]; A = np.linalg.norm(np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]]), axis=1) * .5e4
    d = lab.B.muestra(gr, X[T].mean(1))[0] * 1e3; s = R[k + '_w'][T].mean(1).argmax(1); c = lambda *b: A[np.isin(s, b) & (d < 1.5)].sum()
    return '  contacto cm2: total %.1f palma %.1f | índice %.1f corazón %.1f anular %.1f meñique %.1f pulgar %.1f' % (c(*range(17)), c(0), c(2, 3, 4), c(5, 6, 7), c(8, 9, 10), c(11, 12, 13), c(14, 15, 16))
def uno(a):
    clave, et, i, v, vi = a; w, _, g = clave.partition('.'); s = dict(PP.POSES[w]['gestos'][g] if g else PP.POSES[w], **v); w = w.partition(':')[0]; t = []; inf = lab.resuelve(w, s, log=t.append); est = lab.rejillas(w, s)[1]
    if est: z = lab.B.hundido(est, lab.R, inf['lado'], inf['Ms']); t.append('  contra el arma: %.2f cm2 a más de 1,5 mm, %.2f a más de 3, máximo %.1f' % z[:3])
    t.append(contacto(inf, est or inf['grid'])); f = lab.SAL + '/%s_%s_%d.jpg' % (clave, et, i); lab.dibuja(w, inf, vi.split(','), f, int(os.environ.get('PX', 400)), base=os.environ.get('BASE', lab.PUB)); return i, v, '\n'.join(t), f
if __name__ == '__main__':
    c, et, vi = sys.argv[1:4]; os.environ['COLS'] = str(len(vi.split(',')))
    with ProcessPoolExecutor(4) as ex: r = list(ex.map(uno, [(c, et, i, v, vi) for i, v in enumerate(PP.VAR[c])]))
    from PIL import Image, ImageDraw
    I = [Image.open(x[3]) for x in r]; o = Image.new('RGB', (max(i.width for i in I), sum(i.height for i in I))); y = 0
    for (i, v, t, f), im in zip(r, I): o.paste(im, (0, y)); ImageDraw.Draw(o).text((5, y + 5), '%d' % i, (255, 255, 0)); y += im.height; print('#%d %s\n%s' % (i, v, t)); os.remove(f)
    o.save(lab.SAL + '/%s_%s.jpg' % (c, et), quality=88)
