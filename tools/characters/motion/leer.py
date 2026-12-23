# Lectores de captura de movimiento: BVH (canales en cualquier orden) y GLB (nodos + pistas). Los dos devuelven un
# `Movimiento`: esqueleto (nombres, padres, reposo) y pose por fotograma en rotaciones y posiciones de MUNDO del archivo.
# Los datos llegan como texto o bytes: se pueden leer dentro de un .zip sin extraer nada.
import fnmatch
import json
import os
import struct
import subprocess
import zipfile
import numpy as np
from mate import qmul, qrot, qeje, qnorm, qslerp


class Movimiento:
    def __init__(self, nombre, nombres, padres, rep_q, rep_p, G, P, hz, fines=None):
        self.nombre = nombre          # nombre del clip
        self.nombres = nombres        # articulaciones
        self.padres = padres
        self.rep_q = rep_q            # reposo: rotaciones de mundo [J,4]
        self.rep_p = rep_p            # reposo: posiciones de mundo [J,3]
        self.G = G                    # [T,J,4]
        self.P = P                    # [T,J,3]
        self.hz = hz
        self.fines = fines or {}      # articulación → desplazamiento local de su punta (End Site)

    def indice(self, n):
        return self.nombres.index(n)


def _fk(padres, lq, lt):
    """lq [T,J,4], lt [T,J,3] → rotaciones y posiciones de mundo."""
    T, J = lq.shape[:2]
    G = np.empty((T, J, 4)); P = np.empty((T, J, 3))
    for j in range(J):
        p = padres[j]
        if p < 0:
            G[:, j] = lq[:, j]; P[:, j] = lt[:, j]
        else:
            G[:, j] = qmul(G[:, p], lq[:, j]); P[:, j] = P[:, p] + qrot(G[:, p], lt[:, j])
    return qnorm(G), P


def lee_bvh(texto, nombre='', escala=1.0):
    cab, mov = texto.split('MOTION', 1)
    nombres, padres, offs, canales, fines, pila = [], [], [], [], {}, []
    fin = False
    act = -1
    for linea in cab.splitlines():
        t = linea.split()
        if not t:
            continue
        k = t[0].upper()
        if k in ('ROOT', 'JOINT'):
            nombres.append(' '.join(t[1:])); padres.append(pila[-1] if pila else -1); offs.append([0, 0, 0]); canales.append([])
            act = len(nombres) - 1
        elif k == 'END':
            fin = True
        elif k == '{':
            pila.append(-2 if fin else act)
        elif k == '}':
            if pila.pop() == -2:
                fin = False
        elif k == 'OFFSET':
            v = [float(x) for x in t[1:4]]
            if fin:
                fines[nombres[pila[-2]]] = np.array(v) * escala
            else:
                offs[act] = v
        elif k == 'CHANNELS':
            canales[act] = [c.lower() for c in t[2:]]
    lin = mov.strip().split('\n', 2)
    dt = float(lin[1].split(':')[1])
    d = np.array(lin[2].split(), dtype=np.float64)
    nc = sum(len(c) for c in canales)
    d = d[:len(d) // nc * nc].reshape(-1, nc)
    T, J = len(d), len(nombres)
    lq = np.zeros((T, J, 4)); lq[..., 3] = 1
    lt = np.tile(np.array(offs, float) * escala, (T, 1, 1))
    ejes = {'x': np.array([1.0, 0, 0]), 'y': np.array([0, 1.0, 0]), 'z': np.array([0, 0, 1.0])}
    col = 0
    for j, cs in enumerate(canales):
        for c in cs:
            v = d[:, col]; col += 1
            if c.endswith('position'):
                # la raíz trae la posición absoluta; en el resto (raro) sustituye al desplazamiento
                lt[:, j, 'xyz'.index(c[0])] = v * escala
            else:
                lq[:, j] = qmul(lq[:, j], qeje(ejes[c[0]], np.radians(v)))
    G, P = _fk(padres, lq, lt)
    rq = np.zeros((1, J, 4)); rq[..., 3] = 1
    _, rp = _fk(padres, rq, np.array(offs, float)[None] * escala)
    return Movimiento(nombre, nombres, padres, rq[0], rp[0], G, P, 1.0 / dt, fines)


_COMP = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
_NUM = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Glb:
    def __init__(self, datos):
        if b'EXT_meshopt_compression' in datos[:20 + struct.unpack('<I', datos[12:16])[0]]:
            aqui = os.path.dirname(os.path.abspath(__file__))
            datos = subprocess.run(['node', os.path.join(aqui, 'descomprime_glb.mjs')], input=datos, capture_output=True, check=True).stdout
        n = struct.unpack('<I', datos[12:16])[0]
        self.j = json.loads(datos[20:20 + n])
        self.b = datos[20 + n + 8:]

    def acc(self, i):
        a = self.j['accessors'][i]
        bv = self.j['bufferViews'][a['bufferView']]
        o = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        dt = np.dtype(_COMP[a['componentType']]); nc = _NUM[a['type']]
        st = bv.get('byteStride') or dt.itemsize * nc
        if st == dt.itemsize * nc:
            v = np.frombuffer(self.b, dt, a['count'] * nc, o).reshape(a['count'], nc)
        else:
            raw = np.frombuffer(self.b, 'u1', st * (a['count'] - 1) + dt.itemsize * nc, o)
            idx = np.arange(a['count'])[:, None] * st + np.arange(dt.itemsize * nc)
            v = raw[idx].copy().view(dt).reshape(a['count'], nc)
        v = v.astype(np.float64)
        if a.get('normalized'):
            v = np.maximum(v / float(np.iinfo(dt).max), -1.0)
        return v

    def jerarquia(self):
        """Nodos sin malla en orden padre → hijo: nombres, padres, reposo local q/t/s."""
        N = self.j['nodes']
        nombres, padres, q, t, s, idx = [], [], [], [], [], {}

        def visita(i, p):
            n = N[i]
            if 'mesh' in n and not n.get('children'):
                return
            idx[i] = len(nombres)
            nombres.append(n.get('name', f'n{i}')); padres.append(p)
            q.append(n.get('rotation', [0, 0, 0, 1])); t.append(n.get('translation', [0, 0, 0])); s.append(n.get('scale', [1, 1, 1]))
            for c in n.get('children', []):
                visita(c, idx[i])
        for r in self.j['scenes'][self.j.get('scene', 0)]['nodes']:
            visita(r, -1)
        return nombres, padres, np.array(q, float), np.array(t, float), np.array(s, float), idx


def lee_glb(datos, hz=30.0, patrones=None):
    """Un Movimiento por animación (remuestreada a hz)."""
    g = Glb(datos)
    nombres, padres, q0, t0, s0, idx = g.jerarquia()
    J = len(nombres)
    _, rp = _fk(padres, q0[None], t0[None])
    rq, rp = _fk(padres, qnorm(q0)[None], t0[None])
    out = []
    for a in g.j.get('animations', []):
        nom = a.get('name', '')
        if patrones and not any(fnmatch.fnmatch(nom, p) for p in patrones):
            continue
        dur = max(g.j['accessors'][s['input']]['max'][0] for s in a['samplers'])
        T = max(2, int(round(dur * hz)) + 1)
        tt = np.linspace(0, dur, T)
        lq = np.tile(qnorm(q0), (T, 1, 1)); lt = np.tile(t0, (T, 1, 1))
        for c in a['channels']:
            nodo = c['target'].get('node')
            if nodo not in idx or c['target']['path'] == 'scale':
                continue
            s = a['samplers'][c['sampler']]
            ti = g.acc(s['input'])[:, 0]; v = g.acc(s['output'])
            if s.get('interpolation') == 'CUBICSPLINE':
                v = v.reshape(len(ti), 3, -1)[:, 1]
            k = np.clip(np.searchsorted(ti, tt, 'right') - 1, 0, max(0, len(ti) - 2))
            k1 = np.minimum(k + 1, len(ti) - 1)
            den = np.maximum(ti[k1] - ti[k], 1e-9)
            f = np.clip((tt - ti[k]) / den, 0, 1)
            if s.get('interpolation') == 'STEP':
                f = np.zeros_like(f)
            if c['target']['path'] == 'rotation':
                lq[:, idx[nodo]] = qslerp(qnorm(v[k]), qnorm(v[k1]), f)
            else:
                lt[:, idx[nodo]] = v[k] * (1 - f)[:, None] + v[k1] * f[:, None]
        G, P = _fk(padres, lq, lt)
        out.append(Movimiento(nom, nombres, padres, rq[0], rp[0], G, P, (T - 1) / dur if dur > 0 else hz))
    return out


def archivos(ruta, patron='*'):
    """Lista (nombre, función que devuelve los bytes) de una carpeta, un archivo o un .zip (sin extraer).
    patron admite varias alternativas separadas por «|»."""
    pats = patron.split('|')

    def casa(n):
        return any(fnmatch.fnmatch(os.path.basename(n), p) for p in pats)
    if ruta.lower().endswith('.zip'):
        with zipfile.ZipFile(ruta) as z:
            ns = [i.filename for i in z.infolist() if not i.is_dir()]
        ns = [n for n in ns if casa(n) and '__MACOSX' not in n]

        def abre(n):
            with zipfile.ZipFile(ruta) as z:
                return z.read(n)
        return [(n, (lambda n=n: abre(n))) for n in sorted(ns)]
    if os.path.isdir(ruta):
        r = []
        for d, _, fs in os.walk(ruta):
            r += [os.path.join(d, f) for f in fs if casa(f)]
    else:
        r = [ruta]
    return [(f, (lambda f=f: open(f, 'rb').read())) for f in sorted(r)]
