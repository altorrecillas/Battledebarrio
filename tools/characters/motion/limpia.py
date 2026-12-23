# Trayectoria de la raíz, contactos de los pies y limpieza (pies clavados mientras apoyan).
import numpy as np
from mate import qrot, qinv, qmul, qnorm, qeje, gauss, envuelve, qentre
from redirige import ik_pierna, UP

TALON_ATRAS = 0.07      # m del tobillo al talón de la bota


def puntos_pie(G, P, rig, s):
    """Punto del talón y de la bola del pie (a ras de suela con el pie plano) en mundo."""
    f = f'foot_{s}'
    t0 = np.array([rig.P[f][0], 0.0, rig.P[f][2] - TALON_ATRAS]) - rig.P[f]
    b0 = np.array([rig.P[f'ball_{s}'][0], 0.0, rig.P[f'ball_{s}'][2]]) - rig.P[f]
    qi = qinv(rig.G[f])
    return P[f] + qrot(G[f], qrot(qi, t0)), P[f] + qrot(G[f], qrot(qi, b0))


def _tramos(m):
    d = np.diff(np.concatenate([[0], m.astype(int), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def _filtra(m, minimo, hueco):
    m = m.copy()
    for a, b in _tramos(~m):
        if b - a <= hueco and a > 0 and b < len(m):
            m[a:b] = True
    for a, b in _tramos(m):
        if b - a < minimo:
            m[a:b] = False
    return m


def contactos(G, P, rig, hz, v_raiz=None, vmax=0.45, hmax=0.05):
    """Contactos [T,4]: talón izq., bola izq., talón der., bola der. v_raiz: velocidad de la raíz [T,3] si la captura va en el sitio."""
    out = []
    for s in 'lr':
        for p in puntos_pie(G, P, rig, s):
            v = np.gradient(p, axis=0) * hz
            if v_raiz is not None:
                v = v + v_raiz
            v = np.linalg.norm(gauss(v, 0.6), axis=-1)
            h = p[:, 1]
            m = (h < hmax) & (v < vmax)
            # histéresis: el contacto ya empezado aguanta un poco más
            for i in range(1, len(m)):
                if not m[i] and m[i - 1] and h[i] < hmax * 1.3 and v[i] < vmax * 1.35:
                    m[i] = True
            minimo = max(2, int(round(0.07 * hz)))
            m = _filtra(m, minimo, 1)
            # un apoyo de verdad no se mueve de sitio: si el punto se aleja, se parte con un umbral más estricto
            for k in (0.5, 0.25):
                for a, b in _tramos(m):
                    q = p[a:b][:, [0, 2]]
                    if np.linalg.norm(q - np.median(q, 0), axis=-1).max() > 0.055:
                        m[a:b] &= v[a:b] < vmax * k
                m = _filtra(m, minimo, 1)
            out.append(m)
    return np.stack(out, -1)


def raiz(G, P, rig, hz, sigma=0.16, bucle=False, frente=None):
    """Raíz de la simulación: proyección suave de la pelvis en el suelo y orientación del cuerpo. → pos [T,3], yaw [T]."""
    medio = 0.5 * (P['thigh_l'] + P['thigh_r'])
    pos = gauss(np.stack([medio[:, 0], np.zeros(len(medio)), medio[:, 2]], -1), sigma * hz, bucle)
    # frente: perpendicular a la línea de caderas y de hombros
    lat = 0.55 * _u(P['thigh_l'] - P['thigh_r']) + 0.45 * _u(P['upperarm_l'] - P['upperarm_r'])
    fr = np.cross(lat, UP)
    fr[:, 1] = 0
    if frente == 'mirada':
        # tirador perfilado: el frente es adonde mira, no el del pecho (así andar recto da rumbo 0 y no 18-20 grados)
        fr = qrot(G['Head'], qrot(qinv(rig.G['Head']), np.array([0, 0, 1.0]))) * [1, 0, 1]
    fr = gauss(_u(fr), sigma * 1.5 * hz, bucle)
    yaw = np.unwrap(np.arctan2(fr[:, 0], fr[:, 2]))       # 0 = +Z
    return pos, yaw


def _u(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def velocidad_en_el_sitio(G, P, rig, hz):
    """Clips en el sitio: la raíz avanza al revés que el pie apoyado. Devuelve (vx, vz) mediana y la confianza."""
    v, w = [], []
    for s in 'lr':
        for p in puntos_pie(G, P, rig, s):
            d = np.gradient(p, axis=0) * hz
            h = p[:, 1] - np.percentile(p[:, 1], 3)
            k = np.exp(-(h / 0.018) ** 2) * np.exp(-(d[:, 1] / 0.5) ** 2)
            v.append(-d[:, [0, 2]]); w.append(k)
    v = np.concatenate(v); w = np.concatenate(w)
    o = [_mediana(v[:, i], w) for i in range(2)]
    return np.array([o[0], 0, o[1]]), float(w.sum())


def _mediana(x, w):
    i = np.argsort(x); c = np.cumsum(w[i])
    return x[i][np.searchsorted(c, c[-1] * 0.5)]


def clava_pies(G, P, rig, C, hz, mezcla=0.13):
    """Durante cada contacto el punto que apoya (talón o bola) se queda quieto y a ras de suelo; entre contactos el error se reparte."""
    T = len(C)
    n = max(2, int(round(mezcla * hz)))
    res = {}
    objs = {}
    for i, s in enumerate('lr'):
        f = f'foot_{s}'
        ta, bo = puntos_pie(G, P, rig, s)
        ct, cb = C[:, 2 * i], C[:, 2 * i + 1]
        apoyo = ct | cb
        off = np.full((T, 3), np.nan)
        for a, b in _tramos(apoyo):
            # ancla: el punto activo; al pasar de talón a bola el ancla nueva es donde está en ese momento (con el desplazamiento ya aplicado)
            modo = None; anc = None
            for t in range(a, b):
                m = 'b' if cb[t] else 't'
                p = bo[t] if m == 'b' else ta[t]
                if m != modo:
                    o = off[t - 1] if modo is not None else None
                    if o is None:
                        # primer apoyo: la posición media del tramo, para repartir el error
                        c = cb if m == 'b' else ct
                        e = t
                        while e < b and c[e]:
                            e += 1
                        q = (bo if m == 'b' else ta)[t:max(e, t + 1)]
                        anc = np.median(q, 0)
                    else:
                        anc = p + o
                    anc = np.array([anc[0], 0.0, anc[2]])
                    modo = m
                off[t] = anc - p
        val = ~np.isnan(off[:, 0])
        if val.any():
            # entre contactos: interpolación suave; vertical y horizontal igual
            idx = np.nonzero(val)[0]
            full = np.zeros((T, 3))
            for c in range(3):
                full[:, c] = np.interp(np.arange(T), idx, off[idx, c])
            for a, b in _tramos(~val):
                L = b - a
                if a == 0 or b == T:
                    continue
                x = (np.arange(L) + 1) / (L + 1)
                k = x * x * (3 - 2 * x)
                full[a:b] = off[a - 1] * (1 - k)[:, None] + off[b] * k[:, None]
            off = full
        else:
            off = np.zeros((T, 3))
        # nada por debajo del suelo
        h = np.minimum(ta[:, 1], bo[:, 1]) + off[:, 1]
        off[:, 1] += np.maximum(0, -h)
        res[s] = np.abs(off).max()
        objs[s] = P[f] + off
    # la pelvis baja lo justo antes de la IK: si no, la pierna llega al tope, la rodilla se queda recta y luego salta
    b = altura_pelvis(G, P, rig, objs, hz)
    for k in P:
        P[k] = P[k] - b[:, None] * UP
    for s in 'lr':
        ik_pierna(G, P, rig, s, objs[s])
        puntera(G, P, rig, s, hz)
    res['pelvis'] = float(b.max())
    del n
    return res


def altura_pelvis(G, P, rig, objs, hz, tope=14.0, maximo=0.06, ventana=0.10):
    """Lo que tiene que bajar la pelvis [T] (m, suave) para que ninguna rodilla se estire más que en la captura (o que `tope` grados)."""
    l1, l2 = rig.muslo, rig.gemelo
    baja = np.zeros(len(P['pelvis']))
    for s in 'lr':
        H, K, F = P[f'thigh_{s}'], P[f'calf_{s}'], P[f'foot_{s}']
        fl = np.arccos(np.clip(np.sum(_u(K - H) * _u(F - K), -1), -1, 1))         # flexión de la rodilla en la captura
        fl = np.minimum(fl, np.radians(tope))
        L2 = l1 * l1 + l2 * l2 + 2 * l1 * l2 * np.cos(fl)                          # distancia cadera-tobillo permitida, al cuadrado
        d = objs[s] - H
        baja = np.maximum(baja, -d[:, 1] - np.sqrt(np.maximum(L2 - d[:, 0] ** 2 - d[:, 2] ** 2, 1e-4)))
    return envuelve(np.clip(baja, 0, maximo), int(round(ventana * hz)))


def envuelve(x, r):
    """Curva suave que casi nunca queda por debajo de x: máximo en ±r fotogramas y gauss."""
    r = max(1, r)
    v = np.lib.stride_tricks.sliding_window_view(np.pad(x, r, mode='edge'), 2 * r + 1).max(-1)
    return np.maximum(gauss(v, r * 0.6), 0)


PUNTERA = 0.080         # m de la articulación de los dedos a la punta de la bota


def puntera(G, P, rig, s, hz, ventana=0.07):
    """La punta de la bota no se hunde: al despegar, los dedos se doblan hacia arriba (solo en su eje, tope 50°) lo que haga falta."""
    b = f'ball_{s}'
    v = qrot(G[b], qrot(qinv(rig.G[b]), np.array([0.0, -rig.P[b][1], PUNTERA])))
    lado = qrot(G[b], qrot(qinv(rig.G[b]), np.array([1.0, 0, 0])))      # eje de los dedos: el giro negativo sube la punta
    ade = _u(np.cross(lado, UP))
    r = np.linalg.norm(v, axis=-1)
    e = np.arctan2(v[:, 1], np.sum(v * ade, -1))                        # puede pasar de -90° con el pie vertical
    q = np.arcsin(np.clip(-P[b][:, 1] / r, -1, 1))
    a = envuelve(np.clip(q - e, 0, np.radians(50)), int(round(ventana * hz)))
    G[b] = qnorm(qmul(qeje(lado, -a), G[b]))


def patinaje(G, P, rig, C, hz):
    """cm/s medios y percentil 95 del punto que apoya."""
    v = []
    for i, s in enumerate('lr'):
        ta, bo = puntos_pie(G, P, rig, s)
        for k, p in ((2 * i, ta), (2 * i + 1, bo)):
            d = np.linalg.norm(np.diff(p[:, [0, 2]], axis=0), axis=-1) * hz * 100
            m = C[1:, k] & C[:-1, k]
            if k % 2 == 0:
                m = m & ~C[1:, k + 1]
            v.append(d[m])
    v = np.concatenate(v) if v else np.zeros(1)
    return (float(v.mean()), float(np.percentile(v, 95))) if len(v) else (0.0, 0.0)
