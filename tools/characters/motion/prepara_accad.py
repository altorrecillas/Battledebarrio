#!/usr/bin/env python3
# Tomas de ACCAD (Open Motion Project, The Ohio State University, CC BY 3.0) → BVH limpios a 60 Hz para construye_base.py
#   nice -n 10 python3 -I prepara_accad.py <raíz del repositorio> <seleccion_accad.json> <salida.zip>
# Lee los zip originales sin extraerlos (tools/characters/_cache/accad/zip/) y aplica el apartado «preparacion» de la selección: pose de referencia por
# actor, suelo nivelado, cortes, bucles, cambios de velocidad (esprint), curvas, pies clavados y espejo. Usa los .py del motor (leer, mate, esqueleto).
import sys, os, json, re, zipfile
sys.dont_write_bytecode = True
os.environ.setdefault('OMP_NUM_THREADS', '2')
sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
RAIZ = os.path.abspath(sys.argv[1]); sys.path.insert(0, RAIZ + '/tools/characters/motion')
import numpy as np
import leer
from esqueleto import Rig
from mate import *
ZIPS = RAIZ + '/tools/characters/_cache/accad/zip/'
SOLD = RAIZ + '/public/assets/characters/soldier_hr.glb'
ACT = {'Male1': 'Male1_bvh.zip', 'Male2': 'Male2_bvh.zip', 'Female1': 'Female1_bvh.zip', 'ericrun': 'sprint_BVH.ZIP', 'eric1': 'quickwalk_BVH.ZIP'}
def lee(n, escala=0.01):
    z = zipfile.ZipFile(ZIPS + ACT[n.split('_')[0]])
    return leer.lee_bvh(z.read(n + '.bvh').decode('latin1'), n, escala)
def lista(a):
    return sorted(i.filename[:-4] for i in zipfile.ZipFile(ZIPS + ACT[a]).infolist() if i.filename.lower().endswith('.bvh'))


# -------------------- nucleo
# Núcleo de la preparación de ACCAD: ejes anatómicos por actor, suelo, suavizado, espejo y escritura de BVH con reposo en T limpia.
# Ejes de todo lo que sale: Y arriba, +Z adelante, +X a la izquierda del actor; en el reposo todos los huesos tienen giro cero.



ART = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head', 'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightShoulder', 'RightArm',
       'RightForeArm', 'RightHand', 'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase', 'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
PAD = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 0, 14, 15, 16, 0, 18, 19, 20]
IX = {n: i for i, n in enumerate(ART)}
ESP = [IX[n.replace('Left', '#').replace('Right', 'Left').replace('#', 'Right')] for n in ART]
ERIC = {'Hips': 'root', 'Spine2': 'thorax', 'Neck': 'neck', 'Head': 'head'}
for _L, _l in (('Left', 'l'), ('Right', 'r')):
    ERIC.update({_L + 'Shoulder': _l + 'shoulderjoint', _L + 'Arm': _l + 'humerus', _L + 'ForeArm': _l + 'radius', _L + 'Hand': _l + 'hand',
                 _L + 'UpLeg': _l + 'femur', _L + 'Leg': _l + 'tibia', _L + 'Foot': _l + 'foot', _L + 'ToeBase': _l + 'toes'})


def fuente(m, art):
    """Índice en el archivo de una articulación nuestra (las dos bajas de la columna se tratan aparte)."""
    if 'root' in m.nombres:
        return m.nombres.index(ERIC[art])
    return m.nombres.index({'Spine2': 'Spine1'}.get(art, art))


def lumbar(m):
    """Vértebra lumbar del archivo: la que hay justo debajo del tórax."""
    return m.nombres.index('lowerback' if 'root' in m.nombres else 'Spine')


def giros(m):
    """Giros de mundo [T,22,4] en nuestro orden, todavía en los ejes del archivo; Spine y Spine1 = lumbar del archivo."""
    G = np.empty((len(m.P), len(ART), 4))
    for j, a in enumerate(ART):
        G[:, j] = m.G[:, lumbar(m)] if a in ('Spine', 'Spine1') else m.G[:, fuente(m, a)]
    return G


def _u(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def media_q(q):
    w, v = np.linalg.eigh(q.T @ q); return v[:, -1]


def eje_bisagra(m, a, b, umbral):
    """Eje de la bisagra a→b en los ejes locales de a (componente principal del giro relativo)."""
    r = qlog(qmul(qinv(m.G[:, fuente(m, a)]), m.G[:, fuente(m, b)]))
    return r[np.linalg.norm(r, axis=-1) > umbral]


def calibra(pie, codo_rod):
    """pie: lista de (Movimiento, a, b) con el actor de pie y quieto. codo_rod: Movimientos para hallar las bisagras.
    Devuelve B[22,4]: giro constante por hueso que lleva los ejes del archivo a los anatómicos (mundo limpio = G·B)."""
    UP = np.array([0, 1.0, 0]); B = np.zeros((22, 4)); B[:, 3] = 1
    m, a, b = pie
    P, G = m.P[a:b], giros(m)[a:b]
    p = lambda n: P[:, fuente(m, n)].mean(0)
    # rumbo de la cadera, de los hombros y el medio
    def rumbo(d):
        d = d * [1, 0, 1]; f = np.cross(_u(d), UP); return np.arctan2(f[0], f[2])
    yc = rumbo(p('LeftUpLeg') - p('RightUpLeg')); yh = rumbo(p('LeftArm') - p('RightArm')); ym = 0.5 * (yc + yh)
    Y = lambda y: qeje(UP, y)
    obj = {'Hips': yc, 'Spine': yc + (yh - yc) / 3, 'Spine1': yc + (yh - yc) * 2 / 3, 'Spine2': yh, 'Neck': ym, 'Head': ym, 'LeftShoulder': yh, 'RightShoulder': yh}
    for n, y in obj.items():
        B[IX[n]] = qmul(qinv(media_q(G[:, IX[n]])), Y(y))
    inf = {'cadera-hombros (grados)': round(float(np.degrees(yh - yc)), 1)}
    off = lambda h, q: (qrot(qinv(m.G[a:b, fuente(m, q)]), P[:, fuente(m, h)] - P[:, fuente(m, q)])).mean(0)
    for L, s in (('Left', 1), ('Right', -1)):
        # rodilla: bisagra común en ejes del muslo y del gemelo
        r = np.concatenate([eje_bisagra(x, L + 'UpLeg', L + 'Leg', 0.45) for x in codo_rod]); w, v = np.linalg.eigh(r.T @ r); e = v[:, -1] * np.sign((r @ v[:, -1]).mean())
        for n, h in ((L + 'UpLeg', L + 'Leg'), (L + 'Leg', L + 'Foot')):
            y = -_u(off(h, n)); x = _u(e - y * (e @ y)); B[IX[n]] = base_q(x, y, np.cross(x, y))
        inf[L + ' bisagra'] = [round(float(t), 2) for t in e]
        # brazo: a lo largo de ±X; la bisagra del codo es vertical con la palma hacia abajo
        r = np.concatenate([eje_bisagra(x, L + 'Arm', L + 'ForeArm', 0.35) for x in codo_rod])
        if len(r) > 20:
            w, v = np.linalg.eigh(r.T @ r); e = v[:, -1] * np.sign((r @ v[:, -1]).mean())
        else:
            e = np.array([0, -s, 0.0])
        for n, h in ((L + 'Arm', L + 'ForeArm'), (L + 'ForeArm', L + 'Hand')):
            x = _u(off(h, n)) * s; y = _u((-s * e) - x * ((-s * e) @ x)); B[IX[n]] = base_q(x, y, np.cross(x, y))
        B[IX[L + 'Hand']] = B[IX[L + 'ForeArm']]
        # pie: plano en el suelo; adelante = tobillo→punta en horizontal, y se conserva hacia dónde apunta de verdad
        d = p(L + 'ToeBase') - p(L + 'Foot'); yp = np.arctan2(d[0], d[2]); inf[L + ' pie abierto'] = round(float(np.degrees(yp - ym)) * s, 1)
        for n in (L + 'Foot', L + 'ToeBase'):
            B[IX[n]] = qmul(qinv(media_q(G[:, IX[n]])), Y(yp))
    return B, inf


def desplazamientos(m, B):
    """Reposo limpio: desplazamiento de cada articulación en los ejes limpios de su madre (metros)."""
    O = np.zeros((22, 3)); G = giros(m); F = qmul(G, B[None])
    fi = {n: fuente(m, n) for n in ART if n not in ('Spine', 'Spine1')}
    for j, n in enumerate(ART):
        if n in ('Hips', 'Spine', 'Spine1', 'Spine2'):
            continue
        q = PAD[j]
        O[j] = np.median(qrot(qinv(F[:, q]), m.P[:, fi[n]] - m.P[:, fi[ART[q]]]), 0)
    # columna: se reparte la distancia real cadera→tórax en tres tramos rectos
    d = np.median(np.linalg.norm(m.P[:, fi['Spine2']] - m.P[:, fi['Hips']], axis=-1))
    for n in ('Spine', 'Spine1', 'Spine2'):
        O[IX[n]] = [0, d / 3, 0]
    return O


class Toma:
    """Movimiento limpio: F [T,22,4] giros de mundo, C [T,3] punto medio de las caderas, O reposo, hz."""
    def __init__(s, nombre, F, C, O, hz): s.nombre, s.F, s.C, s.O, s.hz = nombre, F, C, O, hz
    def copia(s, nombre=None): return Toma(nombre or s.nombre, s.F.copy(), s.C.copy(), s.O.copy(), s.hz)
    @property
    def T(s): return len(s.F)
    def mundo(s):
        P = np.empty((s.T, 22, 3)); mh = 0.5 * (s.O[IX['LeftUpLeg']] + s.O[IX['RightUpLeg']])
        P[:, 0] = s.C - qrot(s.F[:, 0], mh)
        for j in range(1, 22): P[:, j] = P[:, PAD[j]] + qrot(s.F[:, PAD[j]], s.O[j])
        return P
    def corta(s, a, b): s.F = s.F[a:b]; s.C = s.C[a:b]; return s
    def espejo(s, nombre):
        F = s.F[:, ESP] * np.array([1, -1, -1, 1.0]); O = s.O[ESP] * [-1, 1, 1]
        return Toma(nombre, F, s.C * [-1, 1, 1], O, s.hz)


def limpia_toma(m, B, O, hz=30.0):
    F = qmul(giros(m), B[None])
    F[:, IX['Spine']] = qslerp(F[:, 0], F[:, IX['Spine1']], np.full(len(F), 0.5))
    C = 0.5 * (m.P[:, fuente(m, 'LeftUpLeg')] + m.P[:, fuente(m, 'RightUpLeg')])
    paso = int(round(m.hz / hz))
    if paso > 1:      # antes de saltar fotogramas, media corta
        F = np.stack([suaviza_q(F[:, j], paso * 0.45) for j in range(22)], 1); C = gauss(C, paso * 0.45); F = F[::paso]; C = C[::paso]
    F = np.stack([continuo(F[:, j]) for j in range(22)], 1)
    return Toma(m.nombre, F, C, O, m.hz / max(1, paso))


def suaviza_q(q, sigma):
    q = continuo(q); return qnorm(gauss(q, sigma))


def escribe_bvh(t, escala=100.0):
    """Texto BVH: reposo = O con giros cero, canales Zrotation Xrotation Yrotation, centímetros."""
    P = t.mundo(); L = [t.F[:, 0]] + [qmul(qinv(t.F[:, PAD[j]]), t.F[:, j]) for j in range(1, 22)]
    hij = {j: [k for k in range(22) if PAD[k] == j] for j in range(22)}; out = ['HIERARCHY']
    fin = {'Head': [0, .16, .02], 'LeftHand': [.15, 0, 0], 'RightHand': [-.15, 0, 0], 'LeftToeBase': [0, -.01, .06], 'RightToeBase': [0, -.01, .06]}; orden = []
    def n(j, s):
        t_ = '\t' * s; o = (np.array([0, 0, 0.0]) if j == 0 else t.O[j]) * escala
        out.append(f"{t_}{'ROOT' if j == 0 else 'JOINT'} {ART[j]}"); out.append(t_ + '{'); out.append(f'{t_}\tOFFSET {o[0]:.4f} {o[1]:.4f} {o[2]:.4f}')
        out.append(t_ + ('\tCHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation' if j == 0 else '\tCHANNELS 3 Zrotation Xrotation Yrotation')); orden.append(j)
        for k in hij[j]: n(k, s + 1)
        if not hij[j]:
            f = np.array(fin[ART[j]]) * escala; out.extend([t_ + '\tEnd Site', t_ + '\t{', f'{t_}\t\tOFFSET {f[0]:.3f} {f[1]:.3f} {f[2]:.3f}', t_ + '\t}'])
        out.append(t_ + '}')
    n(0, 0); out += ['MOTION', f'Frames: {t.T}', f'Frame Time: {1 / t.hz:.8f}']; cols = [P[:, 0] * escala]
    for j in orden:
        x, y, z, w = np.moveaxis(qnorm(L[j]), -1, 0)
        # R = Rz·Rx·Ry
        sx = np.clip(2 * (y * z + w * x), -1, 1); ex = np.arcsin(sx); ez = np.arctan2(-2 * (x * y - w * z), 1 - 2 * (x * x + z * z)); ey = np.arctan2(-2 * (x * z - w * y), 1 - 2 * (x * x + y * y))
        cols.append(np.degrees(np.stack([ez, ex, ey], -1)))
    D = np.concatenate(cols, 1); out += [' '.join(f'{v:.4f}' for v in f) for f in D]
    return '\n'.join(out) + '\n'


# -------------------- actores
# Calibración de los cuatro actores y carga de tomas limpias (con caché)


PIE = {'Male1': ('Male1_A1_Stand', 20, 120), 'Male2': ('Male2_A1_Stand', 10, 110), 'Female1': ('Female1_A01_Stand', 10, 80)}
INCL = (0.0065, -0.0040)      # el suelo de la captura sube 0,65 cm por metro en X y baja 0,40 en Z (medido igual en los tres actores)
PUNTA = 0.025                 # altura de la articulación de los dedos con el pie plano (m)
_CAL = {}

def clavicula(O):
    """Reposo de la clavícula: la dirección que tiene en el soldado. Las articulaciones del hombro salen de marcadores y no del hueso (22-30 grados caídas en
    Male1 y Male2, 53 levantadas en eric): si se dejan, el constructor hunde los hombros 6 cm o los sube hasta las orejas."""
    rg = Rig(SOLD)
    for L, s in (('Left', 'l'), ('Right', 'r')):
        d = rg.P[f'upperarm_{s}'] - rg.P[f'clavicle_{s}']; O[IX[L + 'Arm']] = d / np.linalg.norm(d) * np.linalg.norm(O[IX[L + 'Arm']])
    return O

def calibraciones():
    if _CAL: return _CAL
    r = _CAL
    for a, (n, i, j) in PIE.items():
        m = lee(n); cr = [lee(x) for x in lista(a) if re.search(r'_C0?[1-9]_|_C1[1-6]_|_B0?3|_C27', x) and lee(x).nombres == m.nombres]
        B, inf = calibra((m, i, j), cr); r[a] = (B, clavicula(desplazamientos(m, B)), inf)
    m = lee('ericrun'); z = lee('ericrun'); z.G = np.tile(np.array([0, 0, 0, 1.0]), (2, len(z.nombres), 1)); z.P = np.tile(z.rep_p, (2, 1, 1)); m.G = m.G[:218]; m.P = m.P[:218]
    B, inf = calibra((z, 0, 2), [m]); r['ericrun'] = (B, clavicula(desplazamientos(m, B)), inf)
    return r

def toma(n, CAL=[None]):
    if CAL[0] is None: CAL[0] = calibraciones()
    a = n.split('_')[0]; m = lee(n); B, O, _ = CAL[0][a]
    O = O if a != 'x' and m.nombres.__len__() == 22 else O
    if a == 'ericrun': m.G = m.G[:216]; m.P = m.P[:216]
    t = limpia_toma(m, B, O, hz=60.0 if a == 'ericrun' else 30.0)
    if a != 'ericrun':
        v = np.array([-INCL[0], 1, -INCL[1]]); q = qentre(v / np.linalg.norm(v), np.array([0, 1.0, 0])); t.F = qmul(q, t.F); t.C = qrot(q, t.C)
    # suelo: puntas quietas
    P = t.mundo(); h = []
    for L in ('LeftToeBase', 'RightToeBase'):
        p = P[:, IX[L]]; ve = np.linalg.norm(np.gradient(p, axis=0), axis=-1) * t.hz; ok = ve < 0.45
        d = np.diff(np.concatenate([[0], ok.astype(int), [0]]))
        for i, j in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            if j - i >= 2: h.append((np.median(p[i:j, 1]), j - i))
    h = np.array(h) if h else np.array([[P[:, [IX['LeftToeBase'], IX['RightToeBase']], 1].min() + .01, 1]])
    lo = np.percentile(h[:, 0], 25); k = h[:, 0] < lo + 0.05; t.suelo = float(np.average(h[k, 0], weights=np.minimum(h[k, 1], 15))); t.disp = float(np.ptp(h[k, 0]))
    t.C[:, 1] += PUNTA - t.suelo; return t

def apoyos(t, vmax=0.8, hmax=0.05):
    """Contacto por pie [T,2] con el punto de la punta o del talón."""
    P = t.mundo(); r = []
    for L in ('Left', 'Right'):
        a = P[:, IX[L + 'Foot']] + qrot(t.F[:, IX[L + 'Foot']], np.array([0, -.08, -.04])); b = P[:, IX[L + 'ToeBase']]
        va, vb = [np.linalg.norm(np.gradient(x, axis=0), axis=-1) * t.hz for x in (a, b)]
        r.append(((vb < vmax) & (b[:, 1] < PUNTA + hmax)) | ((va < vmax) & (a[:, 1] < hmax)))
    return np.stack(r, -1)
def rapidez(t, s=0.1):
    c = gauss(t.C, s * t.hz); return np.linalg.norm(np.gradient(c, axis=0)[:, [0, 2]], axis=-1) * t.hz


# -------------------- pies
# Apoyos y clavado de pies en el esqueleto limpio (60 Hz)

TALON = np.array([0, -.082, -.045])       # punto del talón a ras de suelo, desde el tobillo (ejes del pie)

def spline(x, y, xn):
    """Spline cúbica natural por columnas."""
    n = len(x); s = y.reshape(n, -1); h = np.diff(x); 
    if n < 3: return np.stack([np.interp(xn, x, s[:, c]) for c in range(s.shape[1])], -1).reshape((len(xn),) + y.shape[1:])
    A = np.zeros((n, n)); r = np.zeros_like(s); A[0, 0] = A[-1, -1] = 1
    i = np.arange(1, n - 1); A[i, i - 1] = h[:-1]; A[i, i] = 2 * (h[:-1] + h[1:]); A[i, i + 1] = h[1:]
    d = np.diff(s, axis=0) / h[:, None]; r[1:-1] = 6 * np.diff(d, axis=0); M = np.linalg.solve(A, r)
    k = np.clip(np.searchsorted(x, xn, 'right') - 1, 0, n - 2); a = (x[k + 1] - xn)[:, None]; b = (xn - x[k])[:, None]; H = h[k][:, None]
    o = (M[k] * a ** 3 + M[k + 1] * b ** 3) / (6 * H) + (s[k] / H - M[k] * H / 6) * a + (s[k + 1] / H - M[k + 1] * H / 6) * b
    return o.reshape((len(xn),) + y.shape[1:])

def remuestrea(t, hz=60.0, suave=0.0, tn=None):
    """Curva cúbica entre fotogramas; suave = sigma en segundos de un gaussiano previo."""
    F = np.stack([continuo(t.F[:, j]) for j in range(22)], 1); C = t.C
    if suave: F = np.stack([gauss(F[:, j], suave * t.hz) for j in range(22)], 1); C = gauss(C, suave * t.hz)
    x = np.arange(t.T) / t.hz
    if tn is None: tn = np.arange(int(np.floor(x[-1] * hz + 1e-6)) + 1) / hz
    r = t.copia(); r.F = qnorm(spline(x, F, tn)); r.C = spline(x, C, tn); r.hz = hz; return r

def tramos(m):
    d = np.diff(np.concatenate([[0], m.astype(int), [0]])); return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))

def detecta(t, holg=1.0, alto=0.05, entra=0.035):
    """Apoyos por pie: talón y punta [T,2,2]. Umbral de velocidad según lo rápido que va el cuerpo."""
    P = t.mundo(); hz = t.hz; vb = rapidez(t, 0.12); R = np.zeros((t.T, 2, 2), bool)
    for i, L in enumerate(('Left', 'Right')):
        ta = P[:, IX[L + 'Foot']] + qrot(t.F[:, IX[L + 'Foot']], TALON); bo = P[:, IX[L + 'ToeBase']]
        for k, (p, h0) in enumerate(((ta, 0.0), (bo, PUNTA))):
            v = np.linalg.norm(np.gradient(gauss(p, 0.8), axis=0), axis=-1) * hz; u = (0.32 + 0.20 * vb) * holg
            m = (v < u) & (p[:, 1] < h0 + (alto if k else min(alto, .055)))
            for a, b in tramos(~m):
                if b - a <= 0.05 * hz and a > 0 and b < t.T: m[a:b] = True
            for a, b in tramos(m):      # al pisar, el pie tiene que estar ya cerca del suelo (`entra`); al despegar se admite `alto`
                while a > 0 and a < b and p[a, 1] > h0 + entra: m[a] = False; a += 1
                if b - a < 0.05 * hz: m[a:b] = False
            R[:, i, k] = m
    return R

def ik(F, H, t_O, L, tobillo, frente):
    """Gira muslo y gemelo para que el tobillo caiga en su sitio; H = cadera [T,3]. Conserva el plano de la rodilla y la torsión."""
    im, ig, ip = IX[L + 'UpLeg'], IX[L + 'Leg'], IX[L + 'Foot']; om, og = t_O[ig], t_O[ip]; l1, l2 = np.linalg.norm(om), np.linalg.norm(og)
    K = H + qrot(F[:, im], om); A = K + qrot(F[:, ig], og); d = tobillo - H; D = np.linalg.norm(d, axis=-1, keepdims=True); falta = np.maximum(0, D[:, 0] - (l1 + l2) * .9985)
    u = d / D; Dc = np.clip(D, .25, (l1 + l2) * .9985); ua = _u(A - H); pol = (K - H) - ua * np.sum((K - H) * ua, -1, keepdims=True); w = np.clip((np.linalg.norm(pol, axis=-1, keepdims=True) - .01) / .03, 0, 1)
    pol = _u(_u(pol) * w + _u(frente - ua * np.sum(frente * ua, -1, keepdims=True)) * (1 - w)); pol = qrot(qentre(ua, u), pol); pol = _u(pol - u * np.sum(pol * u, -1, keepdims=True))
    c = np.clip((l1 * l1 + Dc ** 2 - l2 * l2) / (2 * l1 * Dc), -1, 1); K2 = H + u * l1 * c + pol * l1 * np.sqrt(1 - c * c); A2 = H + u * Dc
    F[:, im] = qnorm(qmul(qentre(K - H, K2 - H), F[:, im])); F[:, ig] = qnorm(qmul(qentre(A - K, A2 - K2), F[:, ig])); return falta

def _u(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

def caderas(t):
    m = 0.5 * (t.O[IX['LeftUpLeg']] + t.O[IX['RightUpLeg']]); return {L: t.C + qrot(t.F[:, 0], t.O[IX[L + 'UpLeg']] - m) for L in ('Left', 'Right')}

FLEX_MIN = 11.0      # grados: por debajo la rodilla se ve bloqueada y da un latigazo al volver a doblarse

def largo(O, L, flex):
    """Distancia cadera-tobillo con la rodilla doblada `flex` grados."""
    a, b = np.linalg.norm(O[IX[L + 'Leg']]), np.linalg.norm(O[IX[L + 'Foot']]); return np.sqrt(a * a + b * b + 2 * a * b * np.cos(np.radians(flex)))

def acompana(t, H, A, Lr, ap, rigidez=1.2e-3, tope=.10):
    """La cadera sube o baja con suavidad para que cada pierna conserve el largo que tenía en la captura (Lr) cuando se le ha movido el pie; así la rodilla
    no se estira de golpe. A: tobillos pedidos; ap: apoyos [T,2]. Devuelve los tobillos (los que van por el aire se recogen si la pierna no da)."""
    T = t.T; hz = t.hz; d = np.zeros(T); S = ('Left', 'Right'); w = {L: 0.12 + 0.88 * gauss(ap[:, i].astype(float), 0.025 * hz).clip(0, 1) for i, L in enumerate(S)}
    Lc = {L: largo(t.O, L, FLEX_MIN) for L in S}; D2 = np.zeros((T - 2, T)); i = np.arange(T - 2); D2[i, i] = 1; D2[i, i + 1] = -2; D2[i, i + 2] = 1; aire = gauss((~ap.any(1)).astype(float), 0.012 * hz).clip(0, 1)[1:-1]; Q = D2.T @ (D2 * ((1 + 5 * aire) ** 2)[:, None]) * (hz * hz * rigidez) ** 2      # en el vuelo manda la gravedad: ahí la corrección no puede curvarse
    for _ in range(6):
        M = Q + np.eye(T) * 1e-4; b = np.zeros(T)
        for L in S:
            v = H[L] + d[:, None] * UPV - A[L]; l = np.linalg.norm(v, axis=-1); g = v[:, 1] / l; meta = np.minimum(Lr[L], Lc[L]); p = w[L] * np.where(l > Lc[L], 25.0, 1.0)
            r = meta - l; M[np.arange(T), np.arange(T)] += p * g * g; b += p * g * (r + g * d)
        d = np.linalg.solve(M, b).clip(-tope, tope)
    t.C = t.C + d[:, None] * UPV; sal = {}
    for i, L in enumerate(S):
        h = H[L] + d[:, None] * UPV; v = A[L] - h; l = np.linalg.norm(v, axis=-1); m = Lc[L]; k0 = m - .02      # a menos de 2 cm del tope se frena
        lim = np.where(l > k0, k0 + (largo(t.O, L, FLEX_MIN - 5) - k0) * (1 - np.exp(-(l - k0) / (largo(t.O, L, FLEX_MIN - 5) - k0))), l); q = 1 - gauss(ap[:, i].astype(float), 0.012 * hz).clip(0, 1); q = np.where(ap[:, i], 0, q)
        sal[L] = h + v * (1 + (lim / l - 1) * q)[:, None]
    return sal, d

UPV = np.array([0, 1.0, 0])

def clava(t, R=None, cadera=True):
    """Durante cada apoyo, el punto que manda (la punta si toca; si no, el talón) queda fijo y a ras de suelo."""
    R = detecta(t) if R is None else R.copy(); P = t.mundo(); H = caderas(t); inf = []; pie = {}
    for i, L in enumerate(('Left', 'Right')):
        ip = IX[L + 'Foot']; to = P[:, ip]; ta = to + qrot(t.F[:, ip], TALON); bo = P[:, IX[L + 'ToeBase']]; off = np.full((t.T, 3), np.nan); ap = R[:, i].any(1)
        # extremos del apoyo: si el punto capturado ya se ha separado del ancla más de 2,5 cm, el pie va por el aire (clavarlo ahí estira la rodilla de un tirón)
        man = R[:, i, 1] | (bo[:, 1] - PUNTA < ta[:, 1])
        for a, b in tramos(ap):
            c = [x for x in range(a + 1, b) if man[x] != man[x - 1]]; ini, fin = (a, c[0] if c else b), (c[-1] if c else a, b); mi = max(2, int(0.05 * t.hz))
            q = (bo if man[ini[0]] else ta)[ini[0]:ini[1]][:, [0, 2]]; e = np.linalg.norm(q - np.median(q, 0), axis=-1); k = 0
            while k < len(e) and e[k] > .025 and b - a - k > mi: k += 1
            q = (bo if man[fin[0]] else ta)[fin[0]:fin[1]][:, [0, 2]]; e = np.linalg.norm(q - np.median(q, 0), axis=-1); l = 0
            while l < len(e) and e[-1 - l] > .025 and b - a - k - l > mi: l += 1
            ap[a:a + k] = False; ap[b - l:b] = False; R[a:a + k, i] = False; R[b - l:b, i] = False
        for a, b in tramos(ap):
            modo = None
            for f in range(a, b):
                m = 1 if R[f, i, 1] or bo[f, 1] - PUNTA < ta[f, 1] else 0; p = bo[f] if m else ta[f]      # manda la punta también si es lo más bajo
                if m != modo:
                    ant = off[f - 1, 1] if modo is not None else None
                    if modo is None:
                        e = f
                        while e < b and (R[e, i, 1] if m else (R[e, i, 0] and not R[e, i, 1])): e += 1
                        anc = np.median((bo if m else ta)[f:max(e, f + 1)], 0)
                    else: anc = p + off[f - 1]
                    anc = np.array([anc[0], PUNTA if m else 0.0, anc[2]]); modo = m; sal = 0.0 if ant is None else max(0.0, ant - (anc - p)[1]); f0 = f
                q = min(1.0, (f - f0 + 1) / (0.07 * t.hz)); off[f] = anc - p + np.array([0, sal * (1 - q * q * (3 - 2 * q)), 0])      # la punta baja en 70 ms, no de golpe
        v = ~np.isnan(off[:, 0])
        if v.any():
            ix = np.nonzero(v)[0]; full = np.stack([np.interp(np.arange(t.T), ix, off[ix, c]) for c in range(3)], -1)
            for a, b in tramos(~v):
                if a == 0 or b == t.T: continue
                n = b - a; x = (np.arange(n) + 1) / (n + 1); k = (x * x * (3 - 2 * x))[:, None]; full[a:b] = off[a - 1] * (1 - k) + off[b] * k
                # en vertical la corrección solo actúa cerca del suelo: el pie en vuelo conserva su altura
                q = min(0.13 * t.hz, n * 0.6); sal = np.clip(1 - (np.arange(n) + 1) / q, 0, 1); lle = np.clip(1 - (n - np.arange(n)) / q, 0, 1); f = lambda z: z * z * (3 - 2 * z)
                full[a:b, 1] = off[a - 1, 1] * f(sal) + off[b, 1] * f(lle)
            off = full
        else: off = np.zeros((t.T, 3))
        # en vuelo, el pie que avanza libra el suelo (hasta 2,5 cm según lo rápido que va); nunca por debajo de cero
        vh = np.linalg.norm(np.gradient(to, axis=0)[:, [0, 2]], axis=-1) * t.hz; libre = 0.024 * np.clip((vh - 0.3) / 0.8, 0, 1); libre[ap] = 0
        for _ in range(3):
            h = np.minimum(ta[:, 1], bo[:, 1] - PUNTA) + off[:, 1]; falta = np.maximum(0, libre - h); falta[ap] = 0
            if falta.max() < 1e-4: break
            falta = np.maximum(falta, gauss(falta, 0.03 * t.hz)); off[:, 1] += np.where(ap, 0, falta)
        inf.append(np.abs(off[v]).max() if v.any() else 0); pie[L] = to + off
    if cadera:
        Lr = {L: np.linalg.norm(H[L] - P[:, IX[L + 'Foot']], axis=-1) for L in pie}; pie, _ = acompana(t, H, pie, Lr, R.any(2)); H = caderas(t)
    for L in pie: ik(t.F, H[L], t.O, L, pie[L], qrot(t.F[:, 0], np.array([0, 0, 1.0])))
    return R, inf


# -------------------- ciclo
# Bucles de carrera limpios y cambio de velocidad con apoyos reales (sin patinar ni flotar)

Zf = np.array([0, 0, 1.0]); UP = np.array([0, 1.0, 0]); XL = np.array([1.0, 0, 0])

def endereza(t, a=None, b=None):
    """Pone el recorrido entre a y b mirando a +Z desde el origen."""
    a = a or 0; b = b if b is not None else t.T - 1; d = (t.C[b] - t.C[a]) * [1, 0, 1]; q = qeje(UP, -np.arctan2(d[0], d[2])); t = t.copia()
    t.F = qmul(q, t.F); t.C = qrot(q, t.C - t.C[a] * [1, 0, 1]); return t

def rasgos(t):
    P = t.mundo(); ix = [IX[L + x] for L in ('Left', 'Right') for x in ('Leg', 'Foot', 'ToeBase')] + [IX['Neck'], IX['LeftArm'], IX['RightArm']]
    p = P[:, ix] - t.C[:, None]; v = np.gradient(p, axis=0) * t.hz * 0.12; return np.concatenate([p, v], 1).reshape(t.T, -1)

def mejor_ciclo(t, a0, a1, L0, L1, w=0):
    """Principio y duración (fotogramas de t) con el empalme más limpio; w = fotogramas que tienen que sobrar para el fundido."""
    r = rasgos(t); m = (9e9, 0, 0)
    for a in range(a0, a1 + 1):
        for L in range(L0, L1 + 1):
            if a + L + w >= t.T: break
            e = np.sqrt(np.mean((r[a:a + w + 1] - r[a + L:a + L + w + 1]) ** 2)); 
            if e < m[0]: m = (e, a, L)
    return m

def hace_bucle(t, a, L, w, n):
    """n ciclos seguidos: el arranque de cada ciclo se funde con la continuación del anterior durante w fotogramas."""
    t = endereza(t, a, a + L); D = (t.C[a + L] - t.C[a]) * [0, 0, 1]; F = np.stack([continuo(t.F[:, j]) for j in range(22)], 1)
    x = (np.arange(L) / max(1, w)).clip(0, 1); k = x * x * (3 - 2 * x); F0, C0 = F[a:a + L].copy(), t.C[a:a + L].copy(); i = np.arange(w)
    for j in range(22): F0[:w, j] = qslerp(F[a + L + i, j], F[a + i, j], k[:w])
    C0[:w] = (t.C[a + L + i] - D) * (1 - k[:w])[:, None] + t.C[a + i] * k[:w][:, None]
    r = t.copia(); r.F = np.concatenate([F0] * n); r.C = np.concatenate([C0 + D * c for c in range(n)]); r.F = np.stack([continuo(r.F[:, j]) for j in range(22)], 1); return r, D[2]

def periodico(R, L):
    """Apoyos iguales en todos los ciclos (mayoría)."""
    n = len(R) // L; m = R[:n * L].reshape(n, L, 2, 2)[1:-1].mean(0) > 0.5; return np.concatenate([m] * n)

def pchip(x, y, xn):
    h = np.diff(x); d = np.diff(y) / h; m = np.zeros(len(x)); w1 = 2 * h[1:] + h[:-1]; w2 = h[1:] + 2 * h[:-1]; m[1:-1] = (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]); m[0], m[-1] = d[0], d[-1]
    k = np.clip(np.searchsorted(x, xn, 'right') - 1, 0, len(h) - 1); s = (xn - x[k]) / h[k]
    return (1 + 2 * s) * (1 - s) ** 2 * y[k] + s * (1 - s) ** 2 * h[k] * m[k] + s * s * (3 - 2 * s) * y[k + 1] + s * s * (s - 1) * h[k] * m[k + 1]

def inclina(t, grados, cabeza=0.35):
    """Más inclinación del tronco: la cadera un poco, el pecho entero y la cabeza casi nada para que siga mirando al frente."""
    r = t.copia(); fr = _dirh(t); lat = np.cross(UP, fr)
    for n, k in (('Hips', .45), ('Spine', .7), ('Spine1', .85), ('Spine2', 1), ('LeftShoulder', 1), ('RightShoulder', 1), ('Neck', .7), ('Head', cabeza), *[(L + x, 1) for L in ('Left', 'Right') for x in ('Arm', 'ForeArm', 'Hand')]):
        a = np.radians(np.broadcast_to(np.asarray(grados, float), (t.T,)) * k); r.F[:, IX[n]] = qmul(np.concatenate([lat * np.sin(a / 2)[:, None], np.cos(a / 2)[:, None]], -1), t.F[:, IX[n]])
    return r

def _dirh(t):
    f = gauss(qrot(t.F[:, 0], Zf), 0.12 * t.hz) * [1, 0, 1]; return f / np.linalg.norm(f, axis=-1, keepdims=True)

def cambia_velocidad(t, L, v, cad, apoyo=1.04, tronco=0.0, baja=0.0, rodilla=1.0, atras=0.0, ancho=0.0, bote=1.0, inf=None, det=dict(alto=.08)):
    """t: bucle recto a +Z con pies clavados (varios ciclos de L fotogramas). v: velocidad nueva (m/s del actor); cad: pasos por segundo; apoyo: cuánto se
    alarga el recorrido del cuerpo en cada apoyo (el resto de la zancada sale del vuelo). v, cad, tronco, atras y baja admiten [principio, fin]: rampa a lo largo de t."""
    hz = t.hz; R = periodico(detecta(t, **det), L); ap = R.any(2); T = t.T; v1 = (t.C[-1, 2] - t.C[0, 2]) / (T - 1) * hz
    def rampa(p, s):
        p = p if isinstance(p, (list, tuple)) else [p, p]; m0, m1 = 0.22, 0.78; x = np.clip((np.asarray(s) - m0) / (m1 - m0), 0, 1); return p[0] + (p[1] - p[0]) * x * x * (3 - 2 * x)
    ev = [(a, b - 1, i) for a, b, i in sorted([(a, b, i) for i in (0, 1) for a, b in tramos(ap[:, i])])]
    med = [e for e in ev if e[0] > 0 and e[1] < T - 1]; Ts = np.mean([b - a for a, b, _ in med]) / hz; Tp = L / hz / 2; Tf = Tp - Ts
    def tiempos(q):
        s = q / (T / hz); a = Ts * v1 * apoyo / rampa(v, s); return a, 1 / rampa(cad, s) - a
    x, y = [0.0], [0.0]
    for a, b, i in ev:
        for q, k in ((a, 1), (b, 0)):
            if q / hz > x[-1] + 1e-6: y.append(y[-1] + (q / hz - x[-1]) * tiempos(0.5 * (q / hz + x[-1]))[k] / (Ts, Tf)[k]); x.append(q / hz)
    if x[-1] < (T - 1) / hz: y.append(y[-1] + ((T - 1) / hz - x[-1]) * tiempos(x[-1])[1] / Tf); x.append((T - 1) / hz)
    fino = np.linspace(0, x[-1], T * 8); nuevo = pchip(np.array(x), np.array(y), fino); tn2 = np.arange(int(nuevo[-1] * hz)) / hz; tn = np.interp(tn2, nuevo, fino)
    r = remuestrea(t, hz, tn=tn); s = tn / (T / hz); ap2 = np.stack([np.interp(tn * hz, np.arange(T), ap[:, i].astype(float)) > 0.5 for i in (0, 1)], 1)
    vv = rampa(v, s); z2 = np.concatenate([[0], np.cumsum(0.5 * (vv[1:] + vv[:-1])) / hz]); z1 = r.C[:, 2] - v1 * tn; ym = t.C[:, 1].mean()
    amp = bote * np.minimum(1.25, np.array([(tiempos(q)[1] / Tf) ** 2 for q in tn])); Pr = r.mundo(); H0 = r.C.copy(); at = rampa(atras, s)
    r.C = np.stack([r.C[:, 0], ym + (r.C[:, 1] - ym) * amp - rampa(baja, s), z2 + z1], -1); falta = []
    if np.any(tronco): r = inclina(r, rampa(tronco, s))
    H = caderas(r); pies = {}
    for i, S in enumerate(('Left', 'Right')):
        an, bo = Pr[:, IX[S + 'Foot']], Pr[:, IX[S + 'ToeBase']]; e = np.full(len(tn), np.nan); rel = an - H0
        for a, b in tramos(ap2[:, i]):
            m = (a + b - 1) // 2; anc = r.C[m, 2] + (bo[m, 2] - H0[m, 2]) - at[m]; e[a:b] = (anc - (bo[a:b, 2] - an[a:b, 2])) - r.C[a:b, 2] - rel[a:b, 2]
        ok = ~np.isnan(e); ix = np.nonzero(ok)[0]; f = np.interp(np.arange(len(e)), ix, e[ix])
        for a, b in tramos(~ok):
            if a > 0 and b < len(e): q = (np.arange(b - a) + 1) / (b - a + 1); k = q * q * (3 - 2 * q); f[a:b] = e[a - 1] * (1 - k) + e[b] * k
        al = an[:, 1].copy(); base = np.percentile(al, 10); al = base + (al - base) * (1 + (rodilla - 1) * np.clip((al - base) / .25, 0, 1))
        obj = np.stack([an[:, 0] + ancho * (1 if S == 'Left' else -1), al, r.C[:, 2] + rel[:, 2] + f], -1); pies[S] = obj
    Lr = {S: np.linalg.norm(Pr[:, IX[S + 'UpLeg']] - Pr[:, IX[S + 'Foot']], axis=-1) for S in pies}; pies, _ = acompana(r, H, pies, Lr, ap2); H = caderas(r)
    for S in ('Left', 'Right'): falta.append(ik(r.F, H[S], r.O, S, pies[S], qrot(r.F[:, 0], Zf)))
    if inf is not None:
        a, b = tiempos(T / hz / 2); inf.update(v_origen=v1, cad_origen=1 / Tp, apoyo_s=Ts, vuelo_s=Tf, apoyo2_s=a, vuelo2_s=b, falta_cm=np.max(falta) * 100, falta_apoyo_cm=max(f[ap2[:, i]].max() for i, f in enumerate(falta)) * 100)
    return r, 2 / (cad if not isinstance(cad, (list, tuple)) else np.mean(cad)) * hz

def curva(t, omega, v_real, reparto=0.85):
    """Dobla un bucle recto (+Z) sobre un arco: omega en rad/s (+ = izquierda), v_real en m/s del soldado para la inclinación de equilibrio."""
    v = (t.C[-1, 2] - t.C[0, 2]) / (t.T - 1) * t.hz; ka = omega / v; fi = np.arctan2(v_real * omega, 9.81) * reparto; r = t.copia(); P = t.mundo(); N = t.T
    an = {S: P[:, IX[S + 'Foot']] for S in ('Left', 'Right')}; piv = 0.5 * (t.C[:, 0].mean() + 0)
    x = t.C[:, 0] - piv; r.C = np.stack([piv + x * np.cos(fi) + t.C[:, 1] * np.sin(fi), t.C[:, 1] * np.cos(fi) - x * np.sin(fi), t.C[:, 2]], -1)
    for n, k in [('Hips', .7), ('Spine', .85), ('Spine1', .95), ('Spine2', 1), ('LeftShoulder', 1), ('RightShoulder', 1), ('Neck', .7), ('Head', .35)] + [(S + q, 1) for S in ('Left', 'Right') for q in ('Arm', 'ForeArm', 'Hand')] + [(S + q, .9) for S in ('Left', 'Right') for q in ('UpLeg', 'Leg')]:
        r.F[:, IX[n]] = qmul(qeje(Zf, np.full(N, -fi * k)), t.F[:, IX[n]])
    def dobla(p):
        th = ka * p[:, 2]; return qeje(UP, th), np.stack([(1 - np.cos(th)) / ka + p[:, 0] * np.cos(th), p[:, 1], np.sin(th) / ka - p[:, 0] * np.sin(th)], -1)
    qb, C = dobla(r.C); r.F = qmul(qb[:, None], r.F); r.C = C; H = caderas(r)
    for S in ('Left', 'Right'):
        qf, o = dobla(an[S])
        for n in ('Foot', 'ToeBase'): r.F[:, IX[S + n]] = qmul(qf, t.F[:, IX[S + n]])
        ik(r.F, H[S], r.O, S, o, qrot(r.F[:, 0], Zf))
    return r

def tope_tronco(t, tope):
    """Un tirador con fusil no se dobla como un velocista en los tacos: por encima de `tope` grados la inclinación del pecho se comprime a la tercera parte."""
    f = _dirh(t); y = qrot(t.F[:, IX['Spine2']], UP); a = np.degrees(np.arctan2(np.sum(y * f, -1), y[:, 1])); s = np.maximum(0, a - tope); s = gauss(s, 0.06 * t.hz)
    return inclina(t, -s * 0.67, cabeza=0.4) if s.max() > 0.5 else t

def hombros(t, k):
    """Clavículas: solo la parte k del movimiento respecto al pecho (los brazos de verdad los pone la capa de arma)."""
    r = t.copia(); q0 = np.array([0, 0, 0, 1.0])
    for S in ('Left', 'Right'):
        i = IX[S + 'Shoulder']; l = qmul(qinv(t.F[:, 3]), t.F[:, i]); r.F[:, i] = qmul(t.F[:, 3], qexp(qlog(l) * k))
    return r

def puntera(t, R):
    """Con la punta apoyada y el talón levantado, los dedos se quedan planos en el suelo (tope de 55 grados)."""
    for i, S in enumerate(('Left', 'Right')):
        f, d = IX[S + 'Foot'], IX[S + 'ToeBase']; z = qrot(t.F[:, f], Zf); yaw = np.arctan2(z[:, 0], z[:, 2]); plano = qeje(UP, yaw); rel = qlog(qmul(qinv(t.F[:, f]), plano))
        a = np.linalg.norm(rel, axis=-1, keepdims=True); rel = rel * np.minimum(1, np.radians(55) / np.maximum(a, 1e-6)); w = gauss(R[:, i, 1].astype(float), 0.018 * t.hz).clip(0, 1)
        w = np.where(np.degrees(np.arcsin(np.clip(z[:, 1], -1, 1))) > 25, 0, w); t.F[:, d] = qslerp(t.F[:, d], qmul(t.F[:, f], qexp(rel)), w)
    return t

def rodilla_suelo(t, alto=0.072, cabeceo=66, tope=.10):
    """Rodilla en tierra y tumbado: el pie de atrás se pone de puntera en el plano de la espinilla (la captura lo trae ladeado y casi vertical) y la cadera
    baja o sube hasta que la articulación de la rodilla que apoya queda a la altura de su grosor (7 cm). alto y alturas en metros del actor."""
    P = t.mundo(); H0 = caderas(t); des = np.zeros(t.T); obj = {}; w = {}
    for L in ('Left', 'Right'):
        r, p, d = (P[:, IX[L + n]] for n in ('Leg', 'Foot', 'ToeBase')); f = qrot(t.F[:, IX[L + 'Foot']], Zf); inc = np.degrees(np.arcsin(np.clip(-f[:, 1], -1, 1)))
        x = np.clip((0.30 - r[:, 1]) / 0.14, 0, 1) * np.clip((inc - 25) / 20, 0, 1) * np.clip((0.09 - d[:, 1]) / 0.04, 0, 1); x = gauss(x * x * (3 - 2 * x), 0.05 * t.hz); w[L] = x
        e = _u((r - p) * [1, 0, 1]); e = np.where(np.linalg.norm((r - p) * [1, 0, 1], axis=-1, keepdims=True) > .05, e, qrot(t.F[:, 0], Zf) * [1, 0, 1]); e = _u(gauss(e, 0.06 * t.hz)); yaw = np.arctan2(e[:, 0], e[:, 2])
        meta = qmul(qeje(UP, yaw), np.broadcast_to(qeje(np.array([1.0, 0, 0]), np.radians(cabeceo)), (t.T, 4))); i, j = IX[L + 'Foot'], IX[L + 'ToeBase']
        t.F[:, i] = qslerp(t.F[:, i], meta, x); plano = qeje(UP, yaw); rel = qlog(qmul(qinv(t.F[:, i]), plano)); a = np.linalg.norm(rel, axis=-1, keepdims=True); rel = rel * np.minimum(1, np.radians(62) / np.maximum(a, 1e-6))
        t.F[:, j] = qslerp(t.F[:, j], qmul(t.F[:, i], qexp(rel)), x); d2 = d.copy(); d2[:, 1] = d[:, 1] * (1 - x) + PUNTA * x; obj[L] = d2 - qrot(t.F[:, i], t.O[j])
    base = {n: t.F[:, IX[n]].copy() for n in ('LeftUpLeg', 'LeftLeg', 'RightUpLeg', 'RightLeg')}; C0 = t.C.copy(); fr = qrot(t.F[:, 0], Zf)
    def pon():
        for n, q in base.items(): t.F[:, IX[n]] = q.copy()
        t.C = C0 + des[:, None] * UP; H = caderas(t); return max(ik(t.F, H[L], t.O, L, obj[L], fr).max() for L in obj)
    # altura que debe tener la rodilla que apoya: la capturada menos lo que le sobra al actor de rodillas (tumbado, nunca menos que su grosor)
    K = {L: P[:, IX[L + 'Leg'], 1].copy() for L in obj}; sobra = max(0.0, min([np.percentile(K[L][w[L] > .5], 20) for L in obj if (w[L] > .5).any()] or [alto]) - alto); meta = {L: np.maximum(K[L] - sobra * w[L], alto * w[L]) for L in obj}
    for _ in range(25):
        pon(); Y = t.mundo(); e = np.stack([np.where(w[L] > .02, meta[L] - Y[:, IX[L + 'Leg'], 1], 0) for L in obj]); W = np.stack([w[L] for L in obj])
        # manda la rodilla más baja respecto a su meta; si las dos sobran, la que menos
        d = np.where(e.max(0) > 0.002, e.max(0), np.where((W > .02).any(0), np.where(W > .02, e, -9).max(0), 0)); des = np.clip(des + 0.6 * gauss(d, 0.05 * t.hz), -tope, tope)
    f = pon(); P = t.mundo(); print(f"  rodilla_suelo {t.nombre}: cadera {des.min() * 100:.1f}..{des.max() * 100:.1f} cm · rodilla mín izq {P[:, IX['LeftLeg'], 1].min() * 100:.1f} der {P[:, IX['RightLeg'], 1].min() * 100:.1f} · pierna corta {f * 100:.1f} cm", flush=True); return t


# -------------------- prepara
RIG = Rig(SOLD)
def esc(t): return (RIG.muslo + RIG.gemelo) / (np.linalg.norm(t.O[IX['LeftLeg']]) + np.linalg.norm(t.O[IX['LeftFoot']]))
def hazlo(e, pordef):
    e = dict(pordef.get(e['clip'].split('_')[0], {}), **e); det = dict(alto=e.get('alto', .075), holg=e.get('holgura', 1.15), entra=e.get('entra', .035)); t = toma(e['clip']); base = t.hz
    fin = lambda r: puntera(r, clava(r, detecta(r, **det), cadera=not e.get('tumbado'))[0])
    if 'bucle' not in e:
        a, b = e.get('corte', [0, None]); k = base / 30.0; m = 6; a = int(a * k); b = int(b * k) if b else t.T; a0, b0 = max(0, a - m), min(t.T, b + m); t.corta(a0, b0); r = remuestrea(t, 60.0, e.get('suave', 0.012))
        fin(r); r.corta(int(round((a - a0) / base * 60)), int(round((a - a0) / base * 60)) + int(round((b - a) / base * 60)))
    else:
        c = e['bucle']; r = remuestrea(t, 120.0, e.get('suave', 0.012)); clava(r, detecta(r, **det)); w = c.get('fundido', 30)
        er, a, L = mejor_ciclo(r, *c['inicio'], *c['largo'], w); n = c.get('vueltas', 5); r, D = hace_bucle(r, a, L, w, n + 3); clava(r, periodico(detecta(r, **det), L)); L2 = L; k = esc(r)
        e['_ciclo'] = dict(error_cm=round(er * 100, 1), v=round(D / L * 120 * k, 2), cadencia=round(240 / L, 2))
        if 'v' in e:
            q = lambda x: [y / k for y in x] if isinstance(x, list) else x / k
            i = {}; r, L2 = cambia_velocidad(r, L, q(e['v']), e['cadencia'], e.get('apoyo', 1.04), e.get('tronco', 0), e.get('baja', 0), e.get('rodilla', 1), e.get('atras', 0), e.get('ancho', 0), e.get('bote', 1.0), i, det); e['_ciclo'].update({x: round(float(y), 3) for x, y in i.items()})
        if e.get('curva'): r = curva(r, e['curva'], e['v'] if 'v' in e else D / L * 120 * k)
        a = int(L2 * 1.5); r.corta(a, r.T - a if isinstance(e.get('v'), list) else a + int(round(L2 * n))); r = remuestrea(r, 60.0); fin(r)
    if e.get('tope_tronco'): r = tope_tronco(r, e['tope_tronco'])
    r = hombros(r, e.get('claviculas', 0.4)); r.nombre = e['nombre']
    if e.get('rodilla_suelo'): r = rodilla_suelo(r, e['rodilla_suelo'] / esc(r), tope=e.get('tope_cadera', .10))
    r.C -= r.C[0] * [1, 0, 1]
    if e.get('espejo'): r = r.espejo(e['nombre'])
    return r, e
if __name__ == '__main__':
    j = json.load(open(sys.argv[2])); P = j['preparacion']; from concurrent.futures import ProcessPoolExecutor; import functools
    calibraciones()
    with ProcessPoolExecutor(3) as ex: res = list(ex.map(functools.partial(hazlo, pordef=P['por_actor']), P['tramos']))
    z = zipfile.ZipFile(sys.argv[3] + '.tmp~', 'w', zipfile.ZIP_DEFLATED, compresslevel=9); s = 0
    for r, e in res: z.writestr(zipfile.ZipInfo(r.nombre + '.bvh', (2026, 12, 23, 0, 0, 0)), escribe_bvh(r), zipfile.ZIP_DEFLATED); s += r.T / 60; print(f"{r.nombre:34s} {r.T / 60:5.2f} s", e.get('_ciclo', ''))
    z.close(); os.replace(sys.argv[3] + '.tmp~', sys.argv[3]); print(len(res), 'tramos', round(s, 1), 's', round(os.path.getsize(sys.argv[3]) / 1e6, 2), 'MB')
