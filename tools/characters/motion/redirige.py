# Redirección de cualquier captura al esqueleto del soldado.
#  1. Se orienta el origen (arriba = +Y, frente = +Z) y se escala por longitud de pierna: el mundo entero cambia de escala, así que un pie que
#     no resbala en la captura tampoco resbala aquí.
#  2. Pose de referencia (la idea de tools/characters/blender/retarget.py): los huesos del soldado, en orden jerárquico, se llevan por el arco
#     mínimo a la dirección que tienen los del origen en su reposo. Encima se aplica el giro de mundo de cada hueso respecto a ese reposo.
#  3. Columna: 3 huesos nuestros frente a n del origen → interpolación de los giros a lo largo de la cadena.
#  4. Pies: la planta en reposo es plana; el error de calibración (inclinación media con el pie quieto) se mide y se quita.
#  5. Piernas: IK de dos huesos para que el tobillo caiga donde estaba en la captura (el plano de la rodilla es el capturado).
import numpy as np
from mate import qmul, qinv, qrot, qnorm, qeje, qentre, qslerp, base_q, qlog, qexp, continuo, gauss
from esqueleto import ROLES, PADRE, mapa

UP = np.array([0, 1.0, 0])


def _dir(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def orienta(mov, M):
    """Rotación que pone el reposo del origen de pie y mirando a +Z."""
    P = mov.rep_p
    arriba = _dir(P[M['Head']] - 0.5 * (P[M['foot_l']] + P[M['foot_r']]))
    izq = P[M['thigh_l']] - P[M['thigh_r']]
    izq = _dir(izq - arriba * np.dot(izq, arriba))
    # ejes exactos si el reposo ya está casi alineado (lo normal): no se mete inclinación ajena
    arriba = _redondea(arriba); izq = _redondea(izq)
    fr = np.cross(izq, arriba)
    return qinv(base_q(izq, arriba, fr))


def _redondea(v):
    k = np.argmax(np.abs(v)); r = np.zeros(3); r[k] = np.sign(v[k])
    return r if np.dot(r, v) > 0.94 else v


def postura_neutra(mov, forzado=None):
    """Inclinación hacia delante (giro sobre el eje lateral) de pelvis, columna, cuello y cabeza cuando el actor está de pie y quieto.
    El reposo de una captura suele ser una columna recta de calibración, y el nuestro ya trae la curva natural: sin restar esto la
    curva cuenta dos veces y el soldado sale encorvado. → {articulación: ángulo en radianes}"""
    M = mapa(mov, forzado)
    class _R:  # noqa
        rep_p = mov.rep_p
    A_ = orienta(_R, M)
    D = qmul(qmul(A_, mov.G), qinv(qmul(A_, mov.rep_q)))
    r = {}
    for j in [M['pelvis']] + M['_columna'] + [M[k] for k in ('neck_01', 'Head') if k in M]:
        arr = qrot(D[:, j], UP); fr = qrot(D[:, j], np.array([0, 0, 1.0]))
        fr[:, 1] = 0; fr = _dir(fr)
        r[mov.nombres[j]] = float(np.median(np.arctan2(np.sum(arr * fr, -1), arr[:, 1])))
    return r


def mide_apoyo(D, an, hz, suelo_an=None):
    """Altura del tobillo apoyado y, por pie, normal de la planta en ejes del pie (mediana con el pie quieto). D: {rol: giros}, an [T,2,3]."""
    if suelo_an is None:
        suelo_an = np.percentile(np.minimum(an[:, 0, 1], an[:, 1, 1]), 8)
    vel = np.linalg.norm(np.gradient(an, axis=0), axis=-1) * hz
    nl = {}
    for i, s in enumerate('lr'):
        quieto = (vel[:, i] < 0.12) & (an[:, i, 1] < suelo_an + 0.03)
        if quieto.sum() < 5:
            quieto = (vel[:, i] < 0.35) & (an[:, i, 1] < suelo_an + 0.04)
        if quieto.sum() >= 3:
            for rol in (f'foot_{s}', f'ball_{s}'):
                nl[rol] = _dir(np.median(qrot(qinv(D[rol][quieto]), UP), 0))
    return suelo_an, nl


def redirige(mov, rig, forzado=None, ref_frame=None, hz=30.0, suelo=None, neutra=None, cal=None, calibra_pies=True):
    """Devuelve dict con poses de mundo del soldado: G[rol] [T,4], P[rol] [T,3], a la frecuencia pedida."""
    M = mapa(mov, forzado)
    J = len(mov.nombres)
    G, P, Rq, Rp = mov.G, mov.P, mov.rep_q, mov.rep_p
    dem = ref_frame is not None          # reposo dado por una persona de pie (fotograma propio o de otra toma del mismo actor)
    if dem:
        Rq, Rp = ref_frame if isinstance(ref_frame, tuple) else (G[ref_frame], P[ref_frame])
        izq = 0.5 * _dir((Rp[M['thigh_l']] - Rp[M['thigh_r']]) * [1, 0, 1]) + 0.5 * _dir((Rp[M['upperarm_l']] - Rp[M['upperarm_r']]) * [1, 0, 1])
        izq = _dir(izq)
        A_ = qinv(base_q(izq, UP, np.cross(izq, UP)))
    else:
        class _R:  # noqa
            pass
        r = _R(); r.rep_p = Rp
        A_ = orienta(r, M)               # la rotación del origen se calcula con el reposo
    Rp = qrot(A_, Rp); P = qrot(A_, P)
    D = qmul(qmul(A_, G), qinv(qmul(A_, Rq)))     # giro de mundo respecto al reposo
    if neutra:
        for n, a in neutra.items():
            if n in mov.nombres:
                j = mov.nombres.index(n)
                D[:, j] = qmul(D[:, j], qinv(qeje(np.array([1.0, 0, 0]), a)))
    # remuestreo a hz
    T0 = len(P); dur = (T0 - 1) / mov.hz
    T = max(2, int(np.floor(dur * hz + 1e-6)) + 1)
    if abs(mov.hz - hz) > 0.01:
        t = np.arange(T) / hz * mov.hz
        k = np.clip(np.floor(t).astype(int), 0, T0 - 2); f = t - k
        P = P[k] * (1 - f)[:, None, None] + P[k + 1] * f[:, None, None]
        D = qslerp(D[k], D[k + 1], np.broadcast_to(f[:, None], (T, J)))
    else:
        T = T0
    # ---- escala por la longitud de la pierna
    Lo = np.mean([np.linalg.norm(Rp[M[f'calf_{s}']] - Rp[M[f'thigh_{s}']]) + np.linalg.norm(Rp[M[f'foot_{s}']] - Rp[M[f'calf_{s}']]) for s in 'lr'])
    esc = (rig.muslo + rig.gemelo) / Lo
    P = P * esc; Rp = Rp * esc
    apoyo = None
    if cal is not None:                 # (G, P) de la toma entera: el suelo y la planta se miden ahí, no en el trozo
        Gc, Pc = cal
        roles = [r for r in ('foot_l', 'foot_r', 'ball_l', 'ball_r') if r in M]
        apoyo = mide_apoyo({r: qmul(qmul(A_, Gc[:, M[r]]), qinv(qmul(A_, Rq[M[r]]))) for r in roles},
                           np.stack([qrot(A_, Pc[:, M['foot_l']]), qrot(A_, Pc[:, M['foot_r']])], 1) * esc, mov.hz)
    # ---- pose de referencia del soldado
    ref = {}
    cor = {None: np.array([0, 0, 0, 1.0])}
    hijo = {'clavicle': 'upperarm', 'upperarm': 'lowerarm', 'lowerarm': 'hand', 'thigh': 'calf', 'calf': 'foot'}
    for rol in ROLES:
        pc = cor[PADRE[rol]]
        c = pc
        b, _, s = rol.partition('_')
        if b in hijo and s in 'lr' and rol in M and f'{hijo[b]}_{s}' in M:
            ds = Rp[M[f'{hijo[b]}_{s}']] - Rp[M[rol]]
            if np.linalg.norm(ds) > 1e-4:
                dt = rig.P[f'{hijo[b]}_{s}'] - rig.P[rol]
                c = qmul(qentre(qrot(pc, dt), ds), pc)
        elif b in ('pelvis', 'foot', 'ball', 'spine', 'neck', 'Head'):
            c = np.array([0, 0, 0, 1.0])            # tronco vertical y planta plana, mirando al frente
            if dem and b in ('foot', 'ball') and f'ball_{s}' in M:
                # de pie nadie tiene los pies paralelos: la punta mira adonde miraba
                d = Rp[M[f'ball_{s}']] - Rp[M[f'foot_{s}']]; e = rig.P[f'ball_{s}'] - rig.P[f'foot_{s}']
                c = qeje(UP, np.arctan2(d[0], d[2]) - np.arctan2(e[0], e[2]))
        elif b == 'hand':
            k = [i for i, p in enumerate(mov.padres) if p == M.get(rol, -9)]
            dedo = next((Rp[i] - Rp[M[rol]] for i in k if np.linalg.norm(Rp[i] - Rp[M[rol]]) > 0.01), None) if rol in M else None
            c = pc
            if dedo is not None and len(k) > 1:
                c = qmul(qentre(qrot(pc, rig.P[f'middle_01_{s}'] - rig.P[rol]), dedo), pc)
        cor[rol] = c
        ref[rol] = qmul(c, rig.G[rol])
    # ---- giros
    col = M['_columna']
    Gt = {}
    for rol in ROLES:
        if rol.startswith('spine_'):
            d = giro_columna(rol, D, M, col, Rp, rig)
        elif rol in M:
            d = D[:, M[rol]]
        else:
            d = Gt_delta[PADRE[rol]]
        if rol == 'pelvis':
            Gt_delta = {}
        Gt_delta[rol] = d
        Gt[rol] = qnorm(qmul(d, ref[rol]))
    # ---- suelo del origen: altura a la que apoyan los tobillos
    an = np.stack([P[:, M['foot_l']], P[:, M['foot_r']]], 1)
    if apoyo is not None and suelo is None:
        suelo_an = apoyo[0]
    elif suelo is None:
        hmin = np.minimum(an[:, 0, 1], an[:, 1, 1])
        suelo_an = np.percentile(hmin, 8)                       # tobillo apoyado
    else:
        suelo_an = suelo * esc + min(Rp[M['foot_l']][1], Rp[M['foot_r']][1]) - Rp[:, 1].min()
    dy = rig.tobillo - suelo_an
    # ---- pelvis: el punto medio de las caderas manda
    mt = 0.5 * (rig.P['thigh_l'] + rig.P['thigh_r']) - rig.P['pelvis']
    medio = 0.5 * (P[:, M['thigh_l']] + P[:, M['thigh_r']]) + np.array([0, dy, 0])
    loc = qrot(qinv(rig.G['pelvis']), mt)
    Pt = {'pelvis': medio - qrot(Gt['pelvis'], loc)}
    # ---- pies: calibrar la inclinación con el pie quieto y apoyado
    nls = apoyo[1] if apoyo is not None else mide_apoyo(Gt_delta, an, hz, suelo_an)[1]
    if not calibra_pies:                # la fuente ya trae la planta calibrada (giro cero = planta plana)
        nls = {}
    for rol, nl in nls.items():
        # normal de la planta en ejes del pie: corrección constante (tope 25°) → con el pie quieto, la planta queda plana
        v = qlog(qentre(nl, UP)); a = np.linalg.norm(v)
        if a > np.radians(25):
            v = v / a * np.radians(25)
        Gt[rol] = qnorm(qmul(qmul(Gt_delta[rol], qinv(qexp(v))), ref[rol]))
    # ---- posiciones del tronco y los brazos (cinemática directa con nuestras medidas)
    for rol in ROLES:
        if rol == 'pelvis':
            continue
        p = PADRE[rol]
        Pt[rol] = Pt[p] + qrot(Gt[p], rig.LT[rol])
    # ---- piernas: tobillo donde lo tenía la captura
    for i, s in enumerate('lr'):
        obj = an[:, i] + np.array([0, dy, 0])
        ik_pierna(Gt, Pt, rig, s, obj)
    return dict(G=Gt, P=Pt, T=T, hz=hz, esc=esc, mapa={k: (mov.nombres[v] if isinstance(v, int) else [mov.nombres[i] for i in v]) for k, v in M.items()})


def giro_columna(rol, D, M, col, Rp, rig):
    """Giro [T, 4] de una vértebra del soldado: media de las del origen que ocupan su misma altura entre cadera y cuello.
    Así la línea cadera-cuello queda como en la captura aunque las vértebras no estén a la misma altura."""
    n = int(rol[-1])
    y0, y1 = 0.5 * (Rp[M['thigh_l']][1] + Rp[M['thigh_r']][1]), Rp[M['neck_01']][1]
    o = [(Rp[c][1] - y0) / (y1 - y0) for c in col] + [1.0]             # dónde empieza cada vértebra del origen (0 cadera, 1 cuello)
    z0, z1 = 0.5 * (rig.P['thigh_l'][1] + rig.P['thigh_r'][1]), rig.P['neck_01'][1]
    a = (rig.P[rol][1] - z0) / (z1 - z0)
    b = 1.0 if n == 3 else (rig.P[f'spine_0{n + 1}'][1] - z0) / (z1 - z0)
    tr = [(M['pelvis'], -9.0, o[0])] + [(c, o[i], o[i + 1]) for i, c in enumerate(col)]
    w = [(c, max(0.0, min(b, f) - max(a, i))) for c, i, f in tr]
    ref = D[:, max(w, key=lambda e: e[1])[0]]
    q = np.zeros_like(ref)
    for c, p in w:
        if p > 0:
            e = D[:, c]
            q += p * e * np.where(np.sum(e * ref, -1, keepdims=True) < 0, -1.0, 1.0)
    return qnorm(q)


def ik_pierna(G, P, rig, s, obj):
    """Lleva el tobillo a obj girando muslo y gemelo (rodilla en el plano que ya tenía). La planta conserva su giro."""
    th, ca, fo, ba = f'thigh_{s}', f'calf_{s}', f'foot_{s}', f'ball_{s}'
    H = P[th]; K = H + qrot(G[th], rig.LT[ca]); F = K + qrot(G[ca], rig.LT[fo])
    l1, l2 = rig.muslo, rig.gemelo
    d = obj - H
    L = np.linalg.norm(d, axis=-1, keepdims=True)
    lim = (l1 + l2) * 0.9995
    u = d / np.maximum(L, 1e-9)
    Lc = np.clip(L, abs(l1 - l2) + 0.02, lim)
    # polo: dirección de la rodilla perpendicular a la línea cadera-tobillo actual, llevada a la línea nueva
    ua = _dir(F - H)
    pol = (K - H) - ua * np.sum((K - H) * ua, -1, keepdims=True)
    fr = qrot(G['pelvis'], qrot(qinv(rig.G['pelvis']), np.array([0, 0, 1.0])))
    fl = np.linalg.norm(pol, axis=-1, keepdims=True)
    w = np.clip((fl - 0.01) / 0.03, 0, 1)
    pol = _dir(pol) * w + _dir(fr - ua * np.sum(fr * ua, -1, keepdims=True)) * (1 - w)
    pol = qrot(qentre(ua, u), pol)
    pol = _dir(pol - u * np.sum(pol * u, -1, keepdims=True))
    ca_ = np.clip((l1 * l1 + Lc * Lc - l2 * l2) / (2 * l1 * Lc), -1, 1)
    K2 = H + u * (l1 * ca_) + pol * (l1 * np.sqrt(1 - ca_ * ca_))
    F2 = H + u * Lc
    G[th] = qnorm(qmul(qentre(K - H, K2 - H), G[th]))
    K1 = H + qrot(G[th], rig.LT[ca])
    F1 = K1 + qrot(G[ca], rig.LT[fo])
    # el gemelo gira primero con el muslo (conserva la torsión) y luego apunta al tobillo
    G[ca] = qnorm(qmul(qentre(F1 - K1, F2 - K1), G[ca]))
    P[ca] = K1
    P[fo] = K1 + qrot(G[ca], rig.LT[fo])
    P[ba] = P[fo] + qrot(G[fo], rig.LT[ba])


def locales(G, rig, raiz_q):
    """Cuaterniones locales de cada rol; el de la pelvis es relativo al hueso `root` en reposo, sin el giro de la raíz."""
    L = {}
    rr = rig.G[rig.PAD['pelvis']]
    for rol in ROLES:
        p = PADRE[rol]
        if p is None:
            L[rol] = continuo(qnorm(qmul(qinv(rr), qmul(qinv(raiz_q), G[rol]))))
        else:
            L[rol] = continuo(qnorm(qmul(qinv(G[p]), G[rol])))
    return L


def humaniza(r, rig, v, tronco=10.0, bote=0.45, tiempo=1.0, velocidad=None, altura=None, bucle=True):
    """Clips de reproducción estilizados (en el sitio) → medidas de persona: cadencia, zancada, bote y tronco.
    v: velocidad natural (pie apoyado) en m/s · tronco: inclinación media deseada (grados) · bote: escala de la subida y bajada
    tiempo: velocidad de reproducción · velocidad: avance deseado (la zancada se escala para cumplirlo) · altura: cadera media / de pie."""
    G, P, T, hz = r['G'], r['P'], r['T'], r['hz']
    if abs(tiempo - 1) > 1e-3:
        T2 = max(8, int(round((T - 1) / tiempo)) + 1)
        t = np.linspace(0, T - 1, T2); k = np.clip(np.floor(t).astype(int), 0, T - 2); f = t - k
        G = {n: qslerp(q[k], q[k + 1], f) for n, q in G.items()}
        P = {n: p[k] * (1 - f)[:, None] + p[k + 1] * f[:, None] for n, p in P.items()}
        v = v * (T - 1) / (T2 - 1); T = T2
    X = np.array([1.0, 0, 0])
    an = {s: P[f'foot_{s}'].copy() for s in 'lr'}
    med0 = 0.5 * (P['thigh_l'] + P['thigh_r'])
    # tronco: inclinación actual (línea pelvis-cuello frente a la del reposo)
    def incl(a):
        d = _dir(a); return np.arctan2(d[:, 2], d[:, 1])
    base = incl((rig.P['neck_01'] - rig.P['pelvis'])[None])[0]
    act = incl(P['neck_01'] - P['pelvis']) - base
    m = act.mean()
    d = (np.radians(tronco) + (act - m) * 0.6) - act
    for n, w in (('pelvis', 0.35), ('spine_01', 0.7), ('spine_02', 0.95), ('spine_03', 1.1), ('neck_01', 0.8), ('Head', 0.75),
                 ('clavicle_l', 1.1), ('clavicle_r', 1.1)):
        G[n] = qnorm(qmul(qeje(X, d * w), G[n]))
    for s in 'lr':
        for n in ('upperarm', 'lowerarm', 'hand'):
            G[f'{n}_{s}'] = qnorm(qmul(qeje(X, d * 1.1), G[f'{n}_{s}']))
    # cabeza: mira al frente
    fr = qrot(G['Head'], qrot(qinv(rig.G['Head']), np.array([0, 0, 1.0])))
    a = np.arctan2(fr[:, 1], np.hypot(fr[:, 0], fr[:, 2]))
    G['Head'] = qnorm(qmul(qeje(X, a * 0.8), G['Head']))
    # altura y bote de la cadera
    de_pie = 0.5 * (rig.P['thigh_l'][1] + rig.P['thigh_r'][1])
    y = med0[:, 1]
    ym = altura * de_pie if altura else y.mean()
    med = med0.copy(); med[:, 1] = ym + (y - y.mean()) * bote
    med[:, 2] = med0[:, 2].mean() + (med0[:, 2] - med0[:, 2].mean()) * 0.6
    k = 1.0 if not velocidad else velocidad / max(np.linalg.norm(v), 1e-6)
    u = _dir(v[None])[0]
    loc = qrot(qinv(rig.G['pelvis']), 0.5 * (rig.P['thigh_l'] + rig.P['thigh_r']) - rig.P['pelvis'])
    P['pelvis'] = med - qrot(G['pelvis'], loc)
    for rol in ROLES[1:]:
        P[rol] = P[PADRE[rol]] + qrot(G[PADRE[rol]], rig.LT[rol])
    for s in 'lr':
        o = an[s] - med0
        al = np.sum(o * u, -1, keepdims=True)
        o = o + u * al * (k - 1)
        obj = med0 + o
        # el pie en vuelo sube en proporción a la zancada
        base_y = np.percentile(an[s][:, 1], 5)
        obj[:, 1] = base_y + (an[s][:, 1] - base_y) * min(1.0, 0.45 + 0.55 * k)
        ik_pierna(G, P, rig, s, obj)
    r.update(G=G, P=P, T=T)
    return v * k
