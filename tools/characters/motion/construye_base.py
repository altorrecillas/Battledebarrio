#!/usr/bin/env python3
# Constructor de la base de movimiento del juego (docs/assets/MOVIMIENTO.md).
#   python3 -I tools/characters/motion/construye_base.py --fuentes fuentes.json --salida base.bdm [--trabajo dir] [--mb 6] [--hilos 4] [--ver dir]
# Lee BVH o GLB de cualquier esqueleto, redirige al soldado, detecta contactos, clava los pies, etiqueta, criba y escribe el .bdm.
import argparse
import fnmatch
import gzip
import hashlib
import json
import os
import sys
import time

sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import leer  # noqa: E402
import limpia  # noqa: E402
from esqueleto import Rig, ROLES, PADRE  # noqa: E402
from mate import qmul, qinv, qnorm, qeje, qrot, gauss, envuelve  # noqa: E402
from redirige import redirige, locales, postura_neutra, humaniza  # noqa: E402

RAIZ = os.path.abspath(os.environ.get('BDB_RAIZ') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
VERSION = 1
HZ = 30
# etiquetas (bits 4-15 de «marcas»; los bits 0-3 son los contactos talón izq., bola izq., talón der., bola der.)
ET = {'agachado': 1 << 4, 'quieto': 1 << 5, 'arranque': 1 << 6, 'frenada': 1 << 7, 'giro': 1 << 8, 'lateral': 1 << 9, 'atras': 1 << 10,
      'carrera': 1 << 11, 'cojo_l': 1 << 12, 'cojo_r': 1 << 13, 'solo_seguir': 1 << 14, 'aire': 1 << 15}
SIN_BRAZOS = ['upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r']


# ------------------------------------------------------------------------------------------------ un clip
def procesa(mov, rig, fu):
    """Movimiento → dict con la pose local, la raíz, contactos y etiquetas a 30 Hz (o None si no sirve)."""
    ini, fin = fu.get('recorte', [0, None])
    cal = None
    if fu.get('calibra'):                   # ventana [ini_s, fin_s] de la toma donde se miden el suelo y la planta del pie
        a, b = (int(x * mov.hz) for x in fu['calibra'])
        cal = (mov.G[a:b], mov.P[a:b])
    if fu.get('_corte'):                    # corte en fotogramas del archivo original
        a, b = fu['_corte']
        mov.G = mov.G[a:b]; mov.P = mov.P[a:b]
    if ini or fin:
        a = int((ini or 0) * mov.hz); b = int(fin * mov.hz) if fin else None
        mov.G = mov.G[a:b]; mov.P = mov.P[a:b]
    if len(mov.P) < 6:
        return None
    hz = 60.0 if mov.hz > 45 else 30.0
    r = redirige(mov, rig, fu.get('mapa'), fu.get('_ref', fu.get('referencia')), hz=hz, suelo=fu.get('suelo'), neutra=fu.get('_neutra'), cal=cal,
                 calibra_pies=fu.get('calibra_pies', True))
    vh = None
    if fu.get('humaniza'):
        v0, _ = limpia.velocidad_en_el_sitio(r['G'], r['P'], rig, hz)
        vh = humaniza(r, rig, v0, **fu['humaniza'])
    G, P, T = r['G'], r['P'], r['T']
    bucle = bool(fu.get('bucle'))
    vraiz = None
    if fu.get('en_sitio'):
        # clip de reproducción en el sitio: se le devuelve el avance y se repite el bucle
        n = int(fu.get('vueltas', 3)) if bucle else 1
        v = np.zeros(3)
        if not fu.get('parado'):
            v, _ = limpia.velocidad_en_el_sitio(G, P, rig, hz)
            if vh is not None:
                v = vh
            if fu.get('velocidad'):
                v = v / max(np.linalg.norm(v), 1e-6) * fu['velocidad']
        L = T - 1 if bucle else T
        G = {k: np.concatenate([x[:L]] * n) for k, x in G.items()}
        P = {k: np.concatenate([x[:L]] * n) for k, x in P.items()}
        T = L * n
        av = v * (np.arange(T) / hz)[:, None]
        P = {k: x + av for k, x in P.items()}
        vraiz = v
    # desplazamiento al origen
    o = np.array([P['pelvis'][0, 0], 0, P['pelvis'][0, 2]])
    P = {k: x - o for k, x in P.items()}
    C = limpia.contactos(G, P, rig, hz, vmax=fu.get('contacto_v', 0.55), hmax=fu.get('contacto_h', 0.055))
    ajuste = limpia.clava_pies(G, P, rig, C, hz)
    pos, yaw = limpia.raiz(G, P, rig, hz, sigma=fu.get('suavizado', 0.14), frente=fu.get('frente'))
    # a 30 Hz
    if hz == 60.0:
        # el contacto a 30 Hz vale si lo es en el fotograma par
        s = slice(0, None, 2)
        G = {k: x[s] for k, x in G.items()}; P = {k: x[s] for k, x in P.items()}
        C, pos, yaw = C[s], pos[s], yaw[s]
        T = len(C)
    if T < 8:
        return None
    rq = qeje(np.array([0, 1.0, 0]), yaw)
    L = locales(G, rig, rq)
    pel = qrot(qinv(rq), P['pelvis'] - pos)
    dp = np.diff(pos, axis=0); dp = np.concatenate([dp, dp[-1:]])
    vel = qrot(qinv(rq), dp) * HZ
    dw = np.diff(yaw); w = np.concatenate([dw, dw[-1:]]) * HZ
    M = etiqueta(G, P, rig, C, vel, w, fu)
    pat = limpia.patinaje(G, P, rig, C, HZ)
    return dict(nombre=mov.nombre + fu.get('sufijo', ''), T=T, L=np.stack([L[k] for k in ROLES], 1).astype(np.float32), pelvis=pel.astype(np.float32),
                vel=vel[:, [0, 2]].astype(np.float32), w=w.astype(np.float32), marcas=M, bucle=bucle, patinaje=pat, ajuste=ajuste, esc=r['esc'],
                fuente=fu['id'], licencia=fu.get('licencia', ''), peso=float(fu.get('peso', 1.0)), v_media=float(np.linalg.norm(vel[:, [0, 2]], axis=-1).mean()),
                obligado=bool(fu.get('obligado')), solo_lado=bool(fu.get('solo_lado')), arma=fu.get('arma'))


def etiqueta(G, P, rig, C, vel, w, fu):
    T = len(C)
    m = np.zeros(T, np.uint16)
    for i in range(4):
        m |= (C[:, i].astype(np.uint16) << i)
    sp = np.linalg.norm(vel, axis=-1)
    sp = gauss(sp, 2)
    cad = 0.5 * (P['thigh_l'][:, 1] + P['thigh_r'][:, 1])
    pie = 0.5 * (rig.P['thigh_l'][1] + rig.P['thigh_r'][1])
    alt = gauss(cad, 6) / pie
    ag = alt < 0.80
    if 'agachado' in fu.get('etiquetas', []):
        ag[:] = True
    if 'de_pie' in fu.get('etiquetas', []):
        ag[:] = False
    m[ag] |= ET['agachado']
    quieto = (sp < 0.18) & (np.abs(gauss(w, 3)) < 0.35)
    m[quieto] |= ET['quieto']
    ac = gauss(np.gradient(sp) * HZ, 3)
    m[(ac > 1.1) & (sp < 3)] |= ET['arranque']
    m[(ac < -1.1)] |= ET['frenada']
    m[np.abs(gauss(w, 3)) > 0.9] |= ET['giro']
    ang = np.degrees(np.arctan2(vel[:, 0], vel[:, 2]))
    mov = sp > 0.35
    m[mov & (np.abs(ang) > 50) & (np.abs(ang) < 130)] |= ET['lateral']
    m[mov & (np.abs(ang) >= 130)] |= ET['atras']
    m[sp > 2.4] |= ET['carrera']
    m[~C.any(1)] |= ET['aire']
    for e in fu.get('etiquetas', []):
        if e in ET and e not in ('agachado',):
            m |= ET[e]
    # el último trozo solo se puede reproducir, no se salta a él: no se sabe qué venía después
    if T > 20:
        m[-10:] |= ET['solo_seguir']
    return m


# ------------------------------------------------------------------------------------------------ criba
def criba(clips, max_f, tramo=45):
    """Elige tramos hasta max_f fotogramas repartiendo por velocidad, dirección, giro, cambio de velocidad y postura."""
    total = sum(c['T'] for c in clips)
    if total <= max_f:
        for c in clips:
            c['usa'] = np.ones(c['T'], bool)
        return total
    piezas = []
    cub_n = {}
    for ci, c in enumerate(clips):
        sp = np.linalg.norm(c['vel'], axis=-1)
        fut = np.concatenate([sp[15:], np.repeat(sp[-1:], min(15, len(sp)))])[:len(sp)]
        k = np.stack([np.round(c['vel'][:, 0] / 0.6), np.round(c['vel'][:, 1] / 0.6), np.round(np.clip(gauss(c['w'], 4), -4, 4) / 0.8),
                      np.round(np.clip(fut - sp, -3, 3) / 1.0), (c['marcas'] & ET['agachado']) > 0], -1).astype(int)
        c['usa'] = np.zeros(c['T'], bool)
        for a in range(0, c['T'], tramo):
            b = min(c['T'], a + tramo)
            u, n = np.unique(k[a:b], axis=0, return_counts=True)
            piezas.append([ci, a, b, [(tuple(x), int(y)) for x, y in zip(u, n)], c['peso']])
    usados = 0
    import heapq

    def util(p):
        g = sum(y / (1 + cub_n.get(x, 0) / 30.0) for x, y in p[3])
        ci, a, b = p[:3]
        c = clips[ci]
        # premio por continuar un tramo ya elegido: las tiras largas dan futuro conocido
        v = (a > 0 and c['usa'][a - 1]) + (b < c['T'] and c['usa'][min(b, c['T'] - 1)])
        return p[4] * (g / max(1, b - a)) * (1 + 0.35 * v) * (3 if c['obligado'] else 1)
    h = [(-util(p), i) for i, p in enumerate(piezas)]
    heapq.heapify(h)
    while h and usados < max_f:
        u, i = heapq.heappop(h)
        p = piezas[i]
        n = util(p)
        if h and n < -h[0][0] - 1e-9:
            heapq.heappush(h, (-n, i)); continue
        ci, a, b, ks, _ = p
        clips[ci]['usa'][a:b] = True
        usados += b - a
        for x, y in ks:
            cub_n[x] = cub_n.get(x, 0) + y
    return usados


# ------------------------------------------------------------------------------------------------ escritura
def escribe(clips, rig, salida, huesos, creditos, extra):
    idx = [ROLES.index(h) for h in huesos]
    Q, PE, R, MA, lista = [], [], [], [], []
    ini = 0
    for c in clips:
        u = c['usa']
        d = np.diff(np.concatenate([[0], u.astype(int), [0]]))
        for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            if b - a < 15:
                continue
            m = c['marcas'][a:b].copy()
            if b < c['T']:
                m[-10:] |= ET['solo_seguir']
            Q.append(c['L'][a:b][:, idx]); PE.append(c['pelvis'][a:b]); MA.append(m)
            R.append(np.concatenate([c['vel'][a:b], c['w'][a:b, None]], -1))
            lista.append(dict(n=c['nombre'], f=c['fuente'], i=int(ini), t=int(b - a), b=int(c['bucle'] and a == 0 and b == c['T'])))
            if c.get('solo_lado'):
                lista[-1]['l'] = 1            # no se busca su reflejo
            if c.get('arma') is not None:
                lista[-1]['a'] = int(c['arma'])  # capturado (o no) sujetando un fusil
            ini += b - a
    Q = np.concatenate(Q).astype(np.float64); PE = np.concatenate(PE); R = np.concatenate(R); MA = np.concatenate(MA)
    N, B = Q.shape[:2]
    # rotación media por hueso: guardada aparte, deja w grande y permite no escribirla
    med = np.zeros((B, 4))
    for j in range(B):
        w, v = np.linalg.eigh(Q[:, j].T @ Q[:, j])
        med[j] = v[:, -1] * (1 if v[3, -1] >= 0 else -1)
    q = qmul(qinv(med)[None], Q)
    q = np.where(q[..., 3:4] < 0, -q, q)
    iq = np.round(np.clip(q[..., :3], -1, 1) * 32767).astype('<i2')
    ip = np.round(np.clip(PE, -4, 4) * 8191).astype('<i2')
    ir = np.round(np.clip(R, -15.9, 15.9) * 2048).astype('<i2')
    crudo = N * (B * 6 + 6 + 6 + 2)

    def delta(a):
        """Por canal, diferencia entre fotogramas (módulo 2^16): gzip lo deja a menos de la mitad."""
        a = a.reshape(N, -1).astype(np.int32)
        d = a.copy(); d[1:] -= a[:-1]
        d = d.astype(np.int16).T.copy()            # un canal detrás de otro
        by = d.astype('<i2').tobytes()
        x = np.frombuffer(by, 'u1').reshape(-1, 2)  # bytes bajos y altos por separado
        return x.T.tobytes()
    cuerpo = delta(iq) + delta(ip) + delta(ir) + delta(MA.astype('<u2').view('<i2'))
    cab = dict(v=VERSION, hz=HZ, n=int(N), huesos=huesos, padres=[(huesos.index(PADRE[h]) if PADRE[h] in huesos else -1) for h in huesos],
               medias=[[round(float(x), 7) for x in m] for m in med],
               reposo={h: dict(q=[round(float(x), 7) for x in rig.LQ[h]], t=[round(float(x), 6) for x in rig.LT[h]]) for h in ROLES},
               raiz=dict(q=[round(float(x), 7) for x in rig.G[rig.PAD['pelvis']]], t=[round(float(x), 6) for x in rig.P[rig.PAD['pelvis']]]),
               escalas=dict(cuat=32767, pelvis=8191, raiz=2048), etiquetas=ET, clips=lista, creditos=creditos, **extra)
    js = json.dumps(cab, ensure_ascii=False, separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    z = gzip.compress(cuerpo, 9, mtime=0)
    out = b'BDM1' + np.array([len(js), len(z), len(cuerpo)], '<u4').tobytes() + js + z
    tmp = salida + '.tmp~'
    with open(tmp, 'wb') as f:
        f.write(out)
    os.replace(tmp, salida)
    # error de cuantización
    err = np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(q * _descuant(iq), -1)), 0, 1))).max()
    return dict(fotogramas=int(N), segundos=round(N / HZ, 1), mb=round(len(out) / 1e6, 3), mb_sin_gzip=round(crudo / 1e6, 2), error_grados=round(float(err), 4), clips=len(lista))


def _descuant(iq):
    v = iq / 32767.0
    return np.concatenate([v, np.sqrt(np.maximum(0, 1 - np.sum(v * v, -1, keepdims=True)))], -1)


# ------------------------------------------------------------------------------------------------ principal
def cortes(fu):
    """Tabla de cortes tipo Frame_Cuts.csv de 100STYLE: ESTILO, XX_START, XX_STOP… → {ESTILO_XX: (ini, fin)}."""
    if not fu.get('cortes'):
        return {}
    ab = leer.archivos(ruta(fu), fu['cortes'])[0][1]()
    fil = [x.split(',') for x in ab.decode('utf-8', 'replace').splitlines() if x.strip()]
    cab = [x.strip() for x in fil[0]]
    r = {}
    for f in fil[1:]:
        for i, c in enumerate(cab):
            if c.endswith('_START') and f[i].strip().isdigit() and f[i + 1].strip().isdigit():
                r[f'{f[0].strip()}_{c[:-6]}'] = (int(f[i]), int(f[i + 1]))
    return r


def _tarea(a):
    fu, nombre, rig_ruta, cache = a
    clave = hashlib.sha1(json.dumps([fu, nombre, _huella(), os.path.getsize(ruta(fu)), int(os.path.getmtime(ruta(fu)))], sort_keys=True, default=lambda x: x.tolist()).encode()).hexdigest()[:16]
    f = os.path.join(cache, clave + '.npz') if cache else None
    if f and os.path.exists(f):
        d = np.load(f, allow_pickle=True)
        return list(d['r'])
    rig = Rig(rig_ruta)
    ab = dict(leer.archivos(ruta(fu), fu.get('patron', '*')))[nombre]()
    if nombre.lower().endswith('.bvh'):
        mv = [leer.lee_bvh(ab.decode('utf-8', 'replace'), os.path.basename(nombre)[:-4], fu.get('escala', 1.0))]
    else:
        mv = leer.lee_glb(ab, 60.0, fu.get('clips'))
        if fu.get('clips') is None and len(mv) == 1:
            mv[0].nombre = os.path.basename(nombre)[:-4]
    r = []
    for m in mv:
        try:
            c = procesa(m, rig, fu)
        except Exception as e:                       # un archivo roto no tira la construcción
            print('  ERROR', nombre, m.nombre, repr(e)[:200]); continue
        if c:
            r.append(c)
    if f:
        tmp = f[:-4] + '.tmp~.npz'
        np.savez(tmp, r=np.array(r, dtype=object)); os.replace(tmp, f)
    return r


_H = None


def _huella():
    """Cambia si cambia el código o el esqueleto: invalida la caché."""
    global _H
    if _H is None:
        h = hashlib.sha1()
        for n in ('mate.py', 'leer.py', 'esqueleto.py', 'redirige.py', 'limpia.py', 'construye_base.py'):
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), n), 'rb') as f:
                h.update(f.read())
        _H = h.hexdigest()
    return _H


def ruta(fu):
    r = os.path.expanduser(fu['ruta'])
    return r if os.path.isabs(r) else os.path.join(RAIZ, r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fuentes', action='append', help='lista de fuentes; se puede repetir')
    ap.add_argument('--salida', required=True)
    ap.add_argument('--trabajo', default=None, help='carpeta de caché')
    ap.add_argument('--esqueleto', default=os.path.join(RAIZ, 'public/assets/characters/soldier_hr.glb'))
    ap.add_argument('--mb', type=float, default=6.0, help='tamaño máximo del archivo')
    ap.add_argument('--minutos', type=float, default=None, help='tope de movimiento guardado')
    ap.add_argument('--hilos', type=int, default=4)
    ap.add_argument('--brazos', action='store_true', help='guarda también brazos y manos (el juego los pone con la capa de arma)')
    ap.add_argument('--ver', default=None, help='carpeta para tiras de figuras de alambre')
    a = ap.parse_args()
    t0 = time.time()
    conf = dict(fuentes=[])
    for n in a.fuentes or [os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fuentes.json')]:
        with open(n) as f:
            conf['fuentes'] += json.load(f)['fuentes']
    if a.trabajo:
        os.makedirs(a.trabajo, exist_ok=True)
    tareas = []
    for fu in conf['fuentes']:
        if not os.path.exists(ruta(fu)):
            print('FALTA', fu['id'], ruta(fu)); continue
        fs = [n for n, _ in leer.archivos(ruta(fu), fu.get('patron', '*')) if n.lower().endswith(('.bvh', '.glb'))]
        ex = fu.get('excluye', [])
        fs = [n for n in fs if not any(fnmatch.fnmatch(os.path.basename(n), e) for e in ex)]
        print(f"{fu['id']}: {len(fs)} archivos")
        ct = cortes(fu)
        if fu.get('neutra'):                 # toma del mismo actor de pie y quieto: calibra la curva de la columna
            n, abre = leer.archivos(ruta(fu), fu['neutra'])[0]
            mv = leer.lee_bvh(abre().decode('utf-8', 'replace'), 'neutra', fu.get('escala', 1.0)) if n.lower().endswith('.bvh') else leer.lee_glb(abre())[0]
            k = ct.get(os.path.splitext(os.path.basename(n))[0], (0, None))
            mv.G = mv.G[k[0]:k[1]]; mv.P = mv.P[k[0]:k[1]]
            fu = dict(fu, _neutra=postura_neutra(mv, fu.get('mapa')))
            print('  postura neutra (grados):', {a: round(float(np.degrees(b)), 1) for a, b in fu['_neutra'].items()})
        if isinstance(fu.get('referencia'), str):   # el actor de pie en otra toma: su fotograma más quieto hace de reposo
            n, abre = leer.archivos(ruta(fu), fu['referencia'])[0]
            m = leer.lee_bvh(abre().decode('utf-8', 'replace'), 'ref', fu.get('escala', 1.0))
            v = np.linalg.norm(np.gradient(m.P, axis=0), axis=-1).max(-1) if len(m.P) > 2 else np.zeros(1)
            k = int(np.argmin(gauss(v, 3)))
            fu = dict(fu, _ref=(m.G[k], m.P[k]))
        for n in fs:
            k = ct.get(os.path.splitext(os.path.basename(n))[0])
            tareas.append((dict(fu, _corte=k) if k else fu, n, a.esqueleto, a.trabajo))
    if a.hilos > 1 and len(tareas) > 2:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(min(4, a.hilos)) as ex:
            res = list(ex.map(_tarea, tareas, chunksize=1))
    else:
        res = [_tarea(t) for t in tareas]
    clips = [c for r in res for c in r]
    if not clips:
        raise SystemExit('no hay clips')
    huesos = [r for r in ROLES if a.brazos or r not in SIN_BRAZOS]
    rig = Rig(a.esqueleto)
    cred = {}
    for c in clips:
        cred[c['fuente']] = c['licencia']
    por_f = len(huesos) * 6 + 14
    max_f = int(a.mb * 1e6 / (por_f * 0.62))
    if a.minutos:
        max_f = min(max_f, int(a.minutos * 60 * HZ))
    for _ in range(6):
        criba(clips, max_f)
        inf = escribe(clips, rig, a.salida, huesos, cred, {})
        if inf['mb'] <= a.mb:
            break
        max_f = int(max_f * a.mb / inf['mb'] * 0.985)
    inf['total_leido_s'] = round(sum(c['T'] for c in clips) / HZ, 1)
    pa = np.array([c['patinaje'] for c in clips])
    inf['patinaje_cm_s'] = dict(media=round(float(pa[:, 0].mean()), 3), p95=round(float(pa[:, 1].mean()), 3))
    sp = np.concatenate([np.linalg.norm(c['vel'], axis=-1)[c['usa']] for c in clips])
    mk = np.concatenate([c['marcas'][c['usa']] for c in clips])
    inf['velocidad_percentiles'] = [round(float(x), 2) for x in np.percentile(sp, [5, 25, 50, 75, 95, 100])]
    inf['etiquetas_s'] = {k: round(float(((mk & v) > 0).sum() / HZ), 1) for k, v in ET.items()}
    inf['tiempo_s'] = round(time.time() - t0, 1)
    print(json.dumps(inf, ensure_ascii=False, indent=1))
    for c in clips:
        print(f"  {c['fuente']}:{c['nombre']:32s} {c['T'] / HZ:6.1f}s usa {c['usa'].mean() * 100:4.0f}%  v {c['v_media']:.2f}  patina {c['patinaje'][0]:.2f}/{c['patinaje'][1]:.2f} cm/s  ajuste {max(c['ajuste'].values()) * 100:.1f} cm")
    if a.ver:
        os.makedirs(a.ver, exist_ok=True)
        import ver
        for c in clips:
            G, P = mundo(c, rig)
            C = np.stack([(c['marcas'] >> i) & 1 for i in range(4)], -1)
            paso = max(1, min(c['T'], 45) // 9)
            ver.tira(G, P, rig, list(range(0, min(c['T'], 45), paso))[:9], os.path.join(a.ver, f"{c['fuente']}_{c['nombre']}.jpg", ), C, titulo=c['nombre'])


def mundo(c, rig):
    """Reconstruye la pose de mundo (raíz integrada) de un clip procesado: sirve para comprobar lo que se guardó."""
    T = c['T']
    yaw = np.concatenate([[0], np.cumsum(c['w'][:-1] / HZ)])
    rq = qeje(np.array([0, 1.0, 0]), yaw)
    v = qrot(rq, np.stack([c['vel'][:, 0], np.zeros(T), c['vel'][:, 1]], -1)) / HZ
    pos = np.concatenate([np.zeros((1, 3)), np.cumsum(v[:-1], 0)])
    G, P = {}, {}
    for j, r in enumerate(ROLES):
        q = c['L'][:, j].astype(float)
        if PADRE[r] is None:
            G[r] = qmul(rq, qmul(rig.G[rig.PAD['pelvis']], q)); P[r] = pos + qrot(rq, c['pelvis'].astype(float))
        else:
            G[r] = qmul(G[PADRE[r]], q); P[r] = P[PADRE[r]] + qrot(G[PADRE[r]], rig.LT[r])
    return G, P


if __name__ == '__main__':
    main()
