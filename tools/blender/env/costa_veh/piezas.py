"""Todo lo que no es chapa: ruedas, luces, rejillas, retrovisores, limpiaparabrisas, tiradores, interior y bajos.

Las piezas de un lado van en la malla `izq` (se refleja después) y las que no son simétricas, en `todo`.
"""
import numpy as np

from . import atlas_plan as A
from . import solidos as S
from .malla import Malla, mr, mt, unit
from .plano import dist, suave

pi = np.pi


# --------------------------------------------------------------------------- ruedas
def rueda(R, w, rr, estilo, nivel):
    """Rueda con el eje en X, la cara vista hacia +x y el centro en el origen. R radio, w ancho, rr radio de llanta."""
    seg = (32, 16, 10)[nivel]
    hw = w / 2
    M = Malla()
    alto = R - rr

    def u_flanco(u, v, P):
        r = np.hypot(P[:, 1], P[:, 2])
        x, y, W, H = A.R["flanco"]
        return np.stack([u, (y + 3 + (1 - np.clip((r - rr) / (alto - 0.006), 0, 1)) * (H - 6)) / A.LADO], 1)

    def u_banda(u, v, P):
        x, y, W, H = A.R["rodadura"]
        return np.stack([u * 2, (y + 3 + v * (H - 6)) / A.LADO], 1)
    fl = [(hw * 0.80, rr - 0.004), (hw * 0.95, rr + 0.012), (hw * 1.05, rr + alto * 0.42), (hw * 1.03, rr + alto * 0.70), (hw * 0.92, R - 0.009)]
    ba = [(hw * 0.92, R - 0.009), (hw * 0.74, R - 0.001), (0, R), (-hw * 0.74, R - 0.001), (-hw * 0.92, R - 0.009)]
    if nivel == 1:
        fl, ba = [fl[0], fl[2], fl[4]], [ba[0], ba[1], ba[3], ba[4]]
    if nivel == 2:
        fl, ba = [fl[0], fl[2], fl[4]], [ba[0], ba[4]]
    # el torno recorre el perfil con la normal a la izquierda: de fuera hacia dentro
    M.suma(S.torno(fl[::-1], seg, None, et="rueda", uvf=u_flanco))
    M.suma(S.torno(ba, seg, None, et="rueda", uvf=u_banda, fuera=False))
    if nivel < 2:
        M.suma(S.torno([(-hw * 0.92, R - 0.009), (-hw * 1.02, rr + alto * 0.5), (-hw * 0.8, rr)], seg // 2, "goma_n", et="rueda", fuera=False))
    xo = hw * 0.86
    col = estilo["color"]
    if nivel == 2:
        def u_cara(u, v, P):
            return A.uv(estilo["cara2"], 0.5 + P[:, 1] / (2 * rr * 1.02), 0.5 + P[:, 2] / (2 * rr * 1.02))
        return M.suma(S.torno([(xo - 0.022, 0.0005), (xo - 0.014, rr * 0.99)], seg, None, et="rueda", uvf=u_cara, fuera=True)._mira(1))
    # garganta y labio de la llanta
    lab = [(xo + 0.002, rr + 0.010), (xo + 0.005, rr + 0.004), (xo - 0.002, rr - 0.007), (xo - 0.024, rr - 0.017), (xo - 0.105, rr - 0.026)]
    if nivel == 1:
        lab = [lab[0], lab[2], lab[4]]
    chapa = estilo["tipo"] == "chapa"
    if nivel == 0 and chapa:                                   # detrás del disco de chapa no se ve la garganta
        lab = [lab[0], lab[2], lab[3], (xo - 0.064, rr - 0.020)]
    M.suma(S.torno(lab, seg + (8 if nivel == 0 and not chapa else 0), estilo.get("labio", col), et="rueda", fuera=True)._dentro())
    M.suma(S.torno([(xo - 0.105, 0.03), (xo - 0.105, rr - 0.02)], seg // 2, "negro", et="rueda")._mira(1))
    # disco y pinza
    if nivel == 0 and not chapa:
        def u_disco(u, v, P):
            return A.uv("disco", 0.5 + P[:, 1] / 0.29, 0.5 + P[:, 2] / 0.29)
        rd = min(0.138, rr - 0.045)
        M.suma(S.torno([(xo - 0.078, 0.03), (xo - 0.078, rd)], 26, None, et="rueda", uvf=u_disco)._mira(1))
        M.suma(S.torno([(xo - 0.078, rd), (xo - 0.10, rd)], 26, "oxido", et="rueda", fuera=False))
        pz = S.caja((0.05, 0.075, 0.115), 0.012, "pinza", et="rueda", sin=("-x",))
        M.suma(pz.mueve(mt(xo - 0.071, 0.112, 0.0)))
    cara, buje = estilo.get("cara", 0.016), estilo.get("buje", 0.040)
    if estilo["tipo"] == "radios":
        n, dob = estilo["n"], estilo.get("doble", 0.0)
        r = np.linspace(0.040, rr - 0.012, 4 if nivel == 0 else 2)
        q = (r - r[0]) / (r[-1] - r[0])
        x = xo - buje + (buje - cara) * q ** 0.7 - 0.004 * np.sin(q * pi)
        an = (estilo["a0"] + (estilo["a1"] - estilo["a0"]) * q + 0.010 * np.clip(q - 0.85, 0, 1) / 0.15) / 2
        for i in range(n):
            for sg in ((-1, 1) if dob else (0,)):
                a = 2 * pi * i / n + pi / 2 + sg * (dob * (0.45 + 0.55 * q)) / np.maximum(r, 0.06)
                c = np.stack([x, r * np.cos(a), r * np.sin(a)], 1)
                pf = [(-1.0, -0.028), (-0.62, 0.0), (0.62, 0.0), (1.0, -0.028)] if nivel == 0 else [(-1.0, -0.02), (0.0, 0.0), (1.0, -0.02)]
                M.suma(_radio(c, an, pf, estilo.get("filo", col), col))
        M.suma(S.torno([(xo - buje + 0.006, 0.0005), (xo - buje + 0.005, 0.026), None, (xo - buje + 0.004, 0.027), (xo - buje + 0.001, 0.055), (xo - buje - 0.02, 0.072)],
                       20 if nivel == 0 else 10, col, et="rueda")._mira(1))
        nt, rt = n if n in (4, 5) else 5, 0.043
    else:                                                          # rueda de chapa negra con tapacubos corto
        M.suma(S.torno([(xo - 0.040, 0.0005), (xo - 0.034, 0.085), (xo - 0.052, 0.105), (xo - 0.036, rr - 0.045), (xo - 0.060, rr - 0.020)],
                       seg, None, et="rueda", uvf=lambda u, v, P: A.uv("llanta_c", 0.5 + P[:, 1] / (2 * rr), 0.5 + P[:, 2] / (2 * rr)))._mira(1))
        nt, rt = 5, 0.050
        M.suma(S.torno([(xo - 0.024, 0.0005), (xo - 0.026, 0.028), (xo - 0.040, 0.034)], 14, "plast_gris", et="rueda")._mira(1))
    if nivel == 0:
        for i in range(nt):
            a = 2 * pi * (i + 0.5) / nt + pi / 2
            M.suma(S.tubo([(xo - buje - 0.004, rt * np.cos(a), rt * np.sin(a)), (xo - buje + 0.012, rt * np.cos(a), rt * np.sin(a))], 0.0088, 6, "acero",
                          et="rueda", tapa=True, arriba=(0, 0.3, 1)))
    # aplastada en el suelo
    for t in M.tr:
        P = t["P"]
        h = P[:, 2] + R
        b = np.clip((0.016 - h) / 0.016, 0, 1)
        P[:, 0] += np.sign(P[:, 0]) * 0.004 * np.clip(1 - h / 0.08, 0, 1) * (np.hypot(P[:, 1], P[:, 2]) > rr + 0.01)
        P[:, 2] = np.where(h < 0.006, -R + 0.006 * (1 - b) * 0 + 0.0, P[:, 2])
        P[:, 2] = np.maximum(P[:, 2], -R + 0.0)
    return M.mueve(mt(0, 0, -0.0))


def _radio(c, an, pf, cara, lado):
    """Radio de llanta: tapa plana y flancos caídos, mirando a +x."""
    t = unit(np.gradient(c, axis=0))
    up = np.array([1.0, 0, 0])
    la = unit(np.cross(t, np.broadcast_to(up, t.shape)))
    M = Malla()
    L = [c + la * (a * an)[:, None] + up * b for a, b in pf]
    for i in range(len(pf) - 1):
        cen = i == (len(pf) - 1) // 2 and len(pf) % 2 == 0
        n = np.array([1.0, 0, 0]) if cen else None
        ref = up * 0.8 + la * (1 if pf[i][0] + pf[i + 1][0] > 0 else -1)
        M.suma(S.cinta(L[i], L[i + 1], cara if cen else lado, normal=ref, et="rueda"))
    return M


def _mira(self, sg):
    """Vuelve las normales hacia ±x."""
    for t in self.tr:
        if (t["N"][:, 0] * sg).sum() < 0:
            t["N"] = -t["N"]
            t["T"] = t["T"][:, ::-1].copy()
    return self


def _dentro(self):
    """Vuelve las normales hacia el eje."""
    for t in self.tr:
        r = np.stack([np.zeros(len(t["P"])), t["P"][:, 1], t["P"][:, 2]], 1)
        if np.einsum("ij,ij->i", t["N"], unit(r)).sum() > 0:
            t["N"] = -t["N"]
            t["T"] = t["T"][:, ::-1].copy()
    return self


Malla._mira, Malla._dentro = _mira, _dentro


def ruedas(s, nivel):
    M = Malla()
    x = s.via + 0.0
    for y, giro in ((s.eje_d, s.giro), (s.eje_t, 0.0)):
        for sg in (1, -1):
            q = rueda(s.rueda_r, s.rueda_w, s.llanta_r, s.llanta, nivel)
            q.mueve(mr("x", (y * 137 + sg * 41) % 360 if nivel < 2 else 0))
            for t in q.tr:                                     # el aplastado se rehace con la rueda ya girada
                t["P"][:, 2] = np.maximum(t["P"][:, 2], -s.rueda_r + 0.004)
            if sg < 0:
                q.mueve(mr("z", 180))
            M.suma(q.mueve(mt(sg * (x - s.rueda_w / 2 + 0.0), y, s.rueda_r - 0.004) @ mr("z", giro)))
    return M


# --------------------------------------------------------------------------- huecos, luces y rejillas
def cubeta(lazo, prof, dentro=0.10, pared="negro", fondo="negro", uvf=None, dir=None, et="cubeta"):
    """Caja hundida detrás de un hueco: paredes y fondo. lazo: puntos 3D con el interior a la izquierda (visto de fuera)."""
    P = np.asarray(lazo, float)
    n = len(P)
    t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    g = unit(np.sum(np.cross(P - P.mean(0), np.roll(P, -1, 0) - P.mean(0)), axis=0))
    d = g if dir is None else unit(np.asarray(dir, float))
    eje = np.abs(P[:, 0]) < 3e-4
    c = P.mean(0)
    if eje.any():
        c[0] = 0
    Q = P + (c - P) * dentro - d * prof
    Q[eje, 0] = 0
    M = Malla()
    j = (np.arange(n) + 1) % n
    usa = ~(eje & eje[j])
    i0 = int(np.nonzero(~usa & np.roll(usa, -1))[0][0] + 1) % n if (~usa).any() else 0
    orden = (np.arange(n + 1) + i0) % n if usa.all() else (np.arange(usa.sum() + 1) + i0) % n
    w = unit(np.cross(d, t))                                    # hacia dentro del hueco
    M.suma(S.cinta(P[orden], Q[orden], pared, normal=w[orden], et=et))
    que = fondo if uvf is None else (lambda P_, N_: uvf(P_))
    M.suma(S.lamina(Q, que, normal=d, et=et))
    return M, Q, d


def _uv_caja(region, P, ejes=(1, 2)):
    lo, hi = P.min(0), P.max(0)

    def f(Q):
        a = (Q - lo) / np.maximum(hi - lo, 1e-6)
        return A.uv(region, a[:, ejes[0]], a[:, ejes[1]])
    return f


def _lazo(b):
    return b["A"] if isinstance(b, dict) else b


def lamas(s, vista, poli, vs, alto, grueso, hunde, que, u0=0.0, paso=0.09):
    """Barras horizontales que siguen la chapa dentro de un hueco."""
    M = Malla()
    v = s.vistas[vista]
    for z in vs:
        u = np.linspace(u0, poli[:, 0].max(), 200)
        den = dist(np.stack([u, np.full(200, z)], 1), poli) < 0
        if den.sum() < 3:
            continue
        a, b = u[den][0], u[den][-1] + 0.006
        q = np.linspace(a, b, max(3, int((b - a) / paso) + 2))
        P = v.a3d(s, np.stack([q, np.full(len(q), z)], 1))
        N = s.normal(P)
        N[:, 2] = 0
        C = P - unit(N) * hunde
        if abs(a) < 1e-6:
            C[0, 0] = 0
        g, h = grueso / 2, alto / 2
        M.suma(S.tubo(C, 1.0, 4, que, et="lama", perfil=[(-g, -h), (g, -h * 0.6), (g, h * 0.6), (-g, h)], arriba=(0, 0, 1)))
    return M


def encoge2(U, e):
    """Contorno cerrado 2D (interior a la izquierda) metido e metros hacia dentro."""
    U = np.asarray(U, float)
    ar = np.sum(U[:, 0] * np.roll(U[:, 1], -1) - np.roll(U[:, 0], -1) * U[:, 1])
    t1 = unit(np.roll(U, -1, 0) - U)
    t0 = np.roll(t1, 1, 0)
    n0, n1 = np.stack([-t0[:, 1], t0[:, 0]], 1), np.stack([-t1[:, 1], t1[:, 0]], 1)
    b = unit(n0 + n1)
    k = 1 / np.clip(np.einsum("ij,ij->i", b, n1), 0.5, 1)
    return U + b * (e * k)[:, None] * (1 if ar > 0 else -1)


def parejo(U, n):
    """El mismo contorno con n puntos a la misma distancia."""
    q = np.concatenate([[0], np.cumsum(np.hypot(*(np.roll(U, -1, 0) - U).T))])
    t = np.linspace(0, q[-1], n + 1)[:-1]
    return np.stack([np.interp(t, q, np.r_[U[:, k], U[0, k]]) for k in (0, 1)], 1)


def faro(s, L, nivel):
    """Faro entero detrás de su lente: cerco, mascarilla con sus bocas, parábolas hondas con bombilla o lupa y tira de luz de día. Todo sigue la
    chapa: la mascarilla es la misma superficie de la lente, metida hacia dentro."""
    vis = s.vistas["frente"]
    M = Malla()
    uL = vis.uv(L)
    if np.sum(uL[:, 0] * np.roll(uL[:, 1], -1) - np.roll(uL[:, 0], -1) * uL[:, 1]) < 0:
        uL = uL[::-1]
    lo, hi = uL.min(0), uL.max(0)

    def pon(U, hun):
        _, D = vis.rayos(U)
        return vis.a3d(s, U) + D * np.broadcast_to(np.asarray(hun, float), (len(U),))[:, None], D
    caja = lambda reg: (lambda P_, N_: A.uv(reg, *((vis.uv(P_) - lo) / (hi - lo)).T))                  # noqa: E731
    if nivel == 2:                                             # de lejos, una lámina con el faro dibujado
        P, D = pon(parejo(uL, 12), 0.012)
        M.suma(S.pieza(P, -D, _triangula(vis.uv(P), []), caja("faro_lejos"), et="faro_int"))
        return M
    n0 = nivel == 0
    hp = 0.026                                                 # hondura de la mascarilla
    U0 = parejo(uL, 44 if n0 else 18)
    U1 = encoge2(U0, 0.007)
    A0, D0 = pon(U0, 0.003)
    A1, _ = pon(U1, hp)
    M.suma(S.cinta(A0, A1, "plast_osc", cierra=True, normal=lambda P: np.repeat([[*(P.mean(0) + [0, 0.25, 0])]], len(P), 0) - P, et="faro_int"))
    bocas = []
    for q in s.opticas[: 9 if n0 else 2]:
        fu, fv, ru, rv, tipo = q
        u = lo[0] + (hi[0] - lo[0]) * fu
        m = np.abs(uL[:, 0] - u) < 0.05
        z0, z1 = uL[m, 1].min(), uL[m, 1].max()
        rv = min(rv, (z1 - z0) * 0.5 - 0.016)
        ru = min(ru, rv * 1.35)
        k = (18 if n0 else 9) if tipo != "ambar" else (14 if n0 else 7)
        a = np.linspace(0, 2 * pi, k + 1)[:-1]
        pot = lambda c, e: np.sign(c) * np.abs(c) ** e         # noqa: E731
        e = 1.0 if tipo == "proyector" else 0.72
        if tipo == "proyector":
            ru = rv = min(ru, rv)
        c = np.array([u, z0 + (z1 - z0) * fv])
        bocas.append((c, np.stack([ru * pot(np.cos(a), e), rv * pot(np.sin(a), e)], 1), tipo))
    # mascarilla con los agujeros de las bocas
    V2 = np.concatenate([U1] + [c + b * 1.10 for c, b, _ in bocas])
    g = [np.stack(np.meshgrid(np.linspace(lo[0], hi[0], 9), [(lo[1] + hi[1]) / 2]), -1).reshape(-1, 2)] if n0 else []
    T, V2 = _triangula(U1, [c + b * 1.10 for c, b, _ in bocas], g, True)
    P, D = pon(V2, hp)
    N = -D * 0.35 + s.normal(vis.a3d(s, V2)) * 0.65
    M.suma(S.pieza(P, N, T, caja("faro_fondo"), et="faro_int"))
    for c, b, tipo in bocas:
        k = len(b)
        _, Dc = vis.rayos(c[None])
        ej = unit(Dc[0] * 0.55 + np.array([0, 0.45, 0]))       # mira más al frente que la lente
        B0, _ = pon(c + b * 1.10, hp)
        B1, _ = pon(c + b * 1.04, hp - 0.005)
        B2, _ = pon(c + b, hp - 0.001)
        C = B2.mean(0)
        if n0:                                                 # aro de la boca, en resalte
            M.suma(S.cinta(B0, B1, "aluminio" if tipo != "ambar" else "plast_osc", cierra=True, normal=lambda P, C=C: P - C - ej * 0.05, et="faro_int"))
            M.suma(S.cinta(B1, B2, "cromo", cierra=True, normal=lambda P, C=C: C - P - ej * 0.05, et="faro_int"))
        rad = np.hypot(*b.T).mean()
        prof = rad * (0.95 if tipo != "proyector" else 0.75)
        qs = (1.0, 0.72, 0.38) if n0 else (1.0, 0.45)
        an = [(C + (B2 - C) * q + ej * prof * (1 - q * q)) for q in qs]
        R0 = np.concatenate(an + [(C + ej * prof)[None]])
        # normal de la parábola: hacia el eje y hacia fuera
        Nn = np.concatenate([unit(-(B2 - C) * (2 * q * prof / rad ** 2) - ej) for q in qs] + [-ej[None]])
        TT = []
        for r in range(len(qs) - 1):
            i = np.arange(k); j_ = (i + 1) % k
            TT += list(np.stack([r * k + i, r * k + j_, (r + 1) * k + j_], 1)) + list(np.stack([r * k + i, (r + 1) * k + j_, (r + 1) * k + i], 1))
        r = len(qs) - 1
        TT += [(r * k + i, r * k + (i + 1) % k, (r + 1) * k) for i in range(k)]
        ang = np.concatenate([np.arange(k) / k] * len(qs) + [[0.5]])
        rr = np.concatenate([np.full(k, q) for q in qs] + [[0.0]])
        que = (lambda P_, N_: A.uv("reflector", 0.5 + rr * np.cos(ang * 2 * pi) * 0.5, 0.5 + rr * np.sin(ang * 2 * pi) * 0.5)) if tipo != "proyector" else "negro_brillo"
        M.suma(S.pieza(R0, Nn, TT, que, et="faro_int"))
        B = np.eye(4)                                          # ejes de la óptica: x hacia fuera
        x = -ej
        y = unit(np.cross([0, 0, 1.0], x))
        B[:3, 0], B[:3, 1], B[:3, 2], B[:3, 3] = x, y, np.cross(x, y), C + ej * prof
        if tipo == "proyector":                                # lupa de cristal con su collar
            rl = rad * 0.66
            sg = 16 if n0 else 7
            M.suma(S.torno([(prof * 0.30, rl * 1.20), (prof * 0.62, rl * 1.10), (prof * 0.62, rl)], sg, "cromo", et="faro_int").mueve(B))
            M.suma(S.torno([(prof * 0.60 + rl * 0.55 * np.cos(t), rl * np.sin(t) + 1e-4) for t in np.linspace(0, pi / 2, 5 if n0 else 3)], sg, "lupa", et="faro_int")._mira(1).mueve(B))
        elif n0:                                               # bombilla y su tapa
            M.suma(S.torno([(prof * 0.66, 1e-4), (prof * 0.64, 0.0055), (prof * 0.58, 0.0075), (0.0, 0.0085)], 8, "ambar" if tipo == "ambar" else "blanco", et="faro_int")._mira(1).mueve(B))
    # tira de luz de día, pegada al borde de abajo
    a, b = encoge2(U0, 0.0125), encoge2(U0, 0.0215)
    t = unit(np.roll(U0, -1, 0) - np.roll(U0, 1, 0))
    k = np.nonzero((t[:, 0] > 0.50) & (U0[:, 0] > lo[0] + 0.02))[0]      # lazo a izquierdas: por abajo se recorre hacia fuera
    if len(k) > 2:
        k = k[np.argsort(U0[k, 0])]
        P, D = pon(a[k], hp - 0.005)
        Q, _ = pon(b[k], hp - 0.005)
        M.suma(S.cinta(P, Q, "blanco_led", normal=-D, et="faro_int"))
        if n0:
            Q2, _ = pon(b[k], hp)
            M.suma(S.cinta(Q, Q2, "plast_gris", normal=(0, 0, 1.0), et="faro_int"))
    return M


def _triangula(borde, huecos, sueltos=(), con_v=False):
    """Triángulos del polígono con agujeros (todo en 2D). Con con_v, también los vértices (por si entran puntos sueltos)."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    vs, ed = [], []
    for l in [borde, *huecos]:
        i0, n = len(vs), len(l)
        vs += [Vector(q) for q in l]
        ed += [(i0 + i, i0 + (i + 1) % n) for i in range(n)]
    for g in sueltos:
        g = g[(dist(g, borde) < -0.01) & np.all([dist(g, h) > 0.008 for h in huecos] or [np.ones(len(g), bool)], 0)]
        vs += [Vector(q) for q in g]
    V, _, F, _, _, _ = delaunay_2d_cdt(vs, ed, [], 0, 1e-7, False)
    V = np.array([v[:] for v in V])
    F = np.array([f for f in F if len(f) == 3], int)
    c = V[F].mean(1)
    den = dist(c, borde) < 0
    for h in huecos:
        den &= dist(c, h) > 0
    return (F[den], V) if con_v else F[den]


def luces(s, bordes, nivel):
    M = Malla()
    M.suma(faro(s, _lazo(bordes["faro"][0]), nivel))
    # ---- piloto
    L = _lazo(bordes["piloto"][0])
    cub, Q, d = cubeta(L, 0.045, 0.10, "rojo_osc", dir=(0.55, 1, 0), uvf=_uv_caja("piloto_fondo", L, (1, 2)), et="piloto_int")
    M.suma(cub)
    if nivel < 2:
        vis = s.vistas["cola"]
        uL = vis.uv(L)
        q = np.concatenate([[0], np.cumsum(np.hypot(*(np.roll(uL, -1, 0) - uL).T))])
        q0 = np.linspace(0, q[-1], 23 if nivel == 0 else 10)[:-1]
        uL = np.stack([np.interp(q0, q, np.r_[uL[:, i], uL[0, i]]) for i in (0, 1)], 1)
        c2 = uL.mean(0)
        J = c2 + (uL - c2) * np.array([0.80, 0.66])
        P = vis.a3d(s, J)
        P = P - s.normal(P) * 0.016
        M.suma(S.tubo(P, 0.0055, 5 if nivel == 0 else 3, "rojo", et="piloto_int", cierra=True))
    # ---- antiniebla
    if "antiniebla" in bordes and nivel < 2:
        L = _lazo(bordes["antiniebla"][0])
        cub, Q, d = cubeta(L, 0.045, 0.12, "negro", "plast_osc", dir=(0.45, -1, 0), et="faro_int")
        M.suma(cub)
        if nivel == 0:
            c = L.mean(0) + np.array([-0.45, 1, 0]) * 0.022
            r = 0.034
            aro = S.torno([(-0.02, r * 1.1), (0.004, r * 1.15), (0.004, r)], 16, "plast_gris", et="faro_int")
            aro.suma(S.torno([(-0.012 + 0.014 * q * q, r * q + 1e-4) for q in np.linspace(0, 1, 4)], 16, None, et="faro_int", uvf=lambda u, v, P: A.uv("reflector", u, v))._mira(1))
            M.suma(aro.mueve(mt(*c) @ mr("z", -66)))
    return M


def marco(s, L, ancho, alto, que, nivel):
    """Cerco en resalte alrededor de un hueco de la chapa."""
    P = np.asarray(L, float)
    N = s.normal(P)
    t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    eje = np.abs(P[:, 0]) < 3e-4
    w = np.cross(t, N)                                         # hacia fuera del hueco (interior a la izquierda)
    w[eje, 0] = 0
    w = unit(w)
    n = len(P)
    j = (np.arange(n) + 1) % n
    usa = ~(eje & eje[j])
    i0 = int(np.nonzero(~usa & np.roll(usa, -1))[0][0] + 1) % n if (~usa).any() else 0
    o = (np.arange(n + 1) + i0) % n if usa.all() else (np.arange(usa.sum() + 1) + i0) % n
    P, N, w = P[o], N[o], w[o]
    a, b, c, d = P - N * 0.012, P + N * alto, P + w * ancho * 0.75 + N * alto, P + w * ancho - N * 0.001
    M = Malla()
    M.suma(S.cinta(b, c, que, normal=N.mean(0), N=N, et="marco"))
    M.suma(S.cinta(c, d, que, N=unit(w + N * 0.5), et="marco"))
    M.suma(S.cinta(a, b, que, N=unit(-w + N * 0.3), et="marco"))
    return M


def huecos(s, bordes, nivel):
    M = Malla()
    pol = {r["n"]: r["p"] for r in s.regiones if r["n"] in ("rejilla", "toma", "difusor")}
    for n, (prof, vs, alto, gr, hun) in s.rejas.items():
        if n not in bordes:
            continue
        for L in bordes[n]:
            v = -1 if n == "difusor" else 1
            cub, Q, d = cubeta(L, prof if nivel == 2 else prof * 0.7, 0.03, "plast_osc" if n == "difusor" else "negro", "negro" if n != "difusor" else "plast_osc", dir=(0, -v, 0), et="hueco",
                               uvf=_uv_caja("rejilla", np.asarray(L), (0, 2)) if n != "difusor" else None)
            M.suma(cub)
            if nivel < 2 and n in s.marcos:
                M.suma(marco(s, L, *s.marcos[n], nivel))
        if nivel < 2:
            M.suma(lamas(s, "cola" if n == "difusor" else "frente", pol[n], vs if nivel == 0 else vs[::2], alto * (1 if nivel == 0 else 1.5), gr, hun, "plast_osc" if n != "rejilla" else s.reja_color))
    return M


def matriculas(s, bordes, nivel):
    """Placas de delante y de detrás. Devuelve (Malla, [{p, n}]) con sus sitios en ejes de glTF."""
    M, sit = Malla(), []
    an, al = 0.52, 0.112
    P, n = np.array([0, *s.placa_d[0]]), unit(np.array([0, *s.placa_d[1]]))
    T, m = np.array([0, *s.placa_t[0]]), unit(np.array([0, *s.placa_t[1]]))
    for c, d in ((P, n), (T, m)):
        X = np.array([1.0 if d[1] < 0 else -1.0, 0, 0])
        Z = np.cross(d, X) * -1 if np.cross(d, X)[2] < 0 else np.cross(d, X)
        B = np.eye(4)
        B[:3, 0], B[:3, 1], B[:3, 2], B[:3, 3] = X, Z, d, c
        if nivel < 2:
            M.suma(S.caja((an + 0.022, al + 0.022, 0.044), 0.004, "plast_osc", et="placa", sin=("-z",)).mueve(B @ mt(0, 0, -0.0228)))
        q = np.array([(-an / 2, -al / 2, 0), (an / 2, -al / 2, 0), (an / 2, al / 2, 0), (-an / 2, al / 2, 0)])
        pl = S.pieza(q, np.broadcast_to([0, 0, 1.0], (4, 3)), [(0, 1, 2), (0, 2, 3)], lambda P_, N_: A.uv("placa", P_[:, 0] / an + 0.5, P_[:, 1] / al + 0.5), et="placa")
        M.suma(pl.mueve(B))
        sit.append(dict(p=[0.0, round(c[2], 4), round(-c[1], 4)], n=[0.0, round(d[2], 4), round(-d[1], 4)]))
    for t in M.tr:
        if t["et"] == "placa" and len(t["P"]) == 4:
            pass
    return M, sit


# --------------------------------------------------------------------------- retrovisores, tiradores, limpiaparabrisas...
def pintada(P, N):
    return np.full((len(P), 2), -5.0)                          # marca: zona de piezas sueltas de la hoja de pintura


def fuera_lado(s, nivel):
    """Piezas de un lado por fuera de la chapa."""
    M = Malla()
    lado = s.vistas["lado"]
    # ---- retrovisor
    y0, z0 = s.espejo_yz
    P0 = lado.a3d(s, np.array([[y0, z0 - 0.035]]))[0]
    dim = np.array(s.espejo_dim)
    cen = P0 + np.array([0.055 + dim[0] / 2, -0.015, 0.045])
    nu, nr, nc = ((28, 3, 8), (12, 1, 4), (8, 1, 3))[nivel]     # vueltas, filas del labio y del casco
    pot = lambda c, e: np.sign(c) * np.abs(c) ** e
    y_t, labio = dim[1] * 0.24, 0.006                          # plano de atrás y canto que abraza el espejo

    def deforma(P):
        P[:, 2] *= 1 - 0.18 * np.clip(P[:, 0] / (dim[0] / 2), -0.4, 1)
        P[:, 1] += 0.077 * np.maximum(P[:, 0], 0) ** 1.2
        return P

    def f(u, v):
        """Casco: medio elipsoide cuadrado con la boca hacia atrás, y un canto redondo que vuelve hacia el espejo."""
        a, k = u * 2 * pi, v * (nr + nc)
        t, b = np.clip(k / nr, 0, 1) * pi / 2, np.clip((k - nr) / nc, 0, 1) * pi / 2
        r = pot(np.cos(b), 0.55) - 0.07 * (1 - np.sin(t))
        y = y_t + labio * np.cos(t) - dim[1] * 0.74 * pot(np.sin(b), 0.80)
        return deforma(np.stack([dim[0] / 2 * r * pot(np.cos(a), 0.62), y, dim[2] / 2 * r * pot(np.sin(a), 0.62)], 1))
    gira = mt(*cen) @ mr("z", 8)
    B = S.rejilla(f, nu, nr + nc, "plast_osc", cu=True, et="espejo", fuera=np.array([0.001, 0.0, 0.0]))
    if s.espejo_pintado:                                       # el casco, del color del coche; el canto se queda negro
        t = B.tr[0]
        casco = t["fila"] >= nr
        B.tr = [dict(t, T=t["T"][~casco]), dict(t, T=t["T"][casco], mat="paint", UV=np.full((len(t["P"]), 2), -5.0))]
    # espejo
    if nivel < 2:
        a = np.linspace(0, 2 * pi, 25 if nivel == 0 else 13)[:-1]
        E = deforma(np.stack([dim[0] * 0.475 * pot(np.cos(a), 0.62), np.full(len(a), y_t + 0.001), dim[2] * 0.475 * pot(np.sin(a), 0.62)], 1))
        B.suma(S.lamina(E, "espejo", normal=(0, 1, 0), et="espejo"))
    M.suma(B.mueve(gira))
    pie = [P0 + [-0.012, 0.0, -0.012], P0 + [0.03, -0.004, 0.006], cen + [-dim[0] * 0.28, 0.0, -dim[2] * 0.20]]
    M.suma(S.tubo(pie, [0.034, 0.026, 0.022], (8, 5, 4)[nivel], "plast_osc", et="espejo", arriba=(0, 1, 0)))
    if nivel == 2:
        return M
    # ---- tiradores
    for y, z, largo in s.tiradores:
        q = np.linspace(-1, 1, 9 if nivel == 0 else 5)
        P = lado.a3d(s, np.stack([y + q * largo / 2, np.full(len(q), z) + 0.004 * q], 1))
        N = s.normal(P)
        h = 0.030 * (1 - np.abs(q) ** 6) + 0.002
        que = pintada if s.tirador_pintado else "plast_osc"
        pf = [(-0.0065, -0.012), (0.0065, -0.010), (0.0085, 0.0), (0.0065, 0.010), (-0.0065, 0.012)]
        t = S.tubo(P + N * h[:, None], 1.0, 4, que, mat="paint" if s.tirador_pintado else "comun", et="tirador", perfil=pf, arriba=(0, 0, 1), tapa=True)
        M.suma(t)
    # ---- moldura de la línea de cintura y guardabarros de goma
    ce = next(r["p"] for r in s.regiones if r["n"] == "cerco")
    ab = ce[(ce[:, 1] < np.interp(ce[:, 0], [ce[:, 0].min(), ce[:, 0].max()], [ce[:, 1].min() + 0.03, ce[:, 1].min() + 0.12]))]
    ab = ab[np.argsort(ab[:, 0])]
    y = np.linspace(ab[:, 0].min() + 0.03, ab[:, 0].max() - 0.03, 16 if nivel == 0 else 7)
    P = lado.a3d(s, np.stack([y, np.interp(y, ab[:, 0], ab[:, 1]) + 0.003], 1))
    N = s.normal(P)
    M.suma(S.tubo(P + N * 0.001, 1.0, 4, s.moldura, et="moldura", perfil=[(-0.004, -0.007), (0.004, -0.005), (0.004, 0.004), (-0.004, 0.007)], arriba=(0, 0, 1)))
    return M


def limpias(s, nivel):
    """Limpiaparabrisas, antena y luz de freno alta. No son simétricos."""
    M = Malla()
    if nivel == 2:
        return M
    v = s.vistas["luna"]

    def linea(pts, n, alza):
        P = suave(pts, n) if len(pts) > 2 else np.linspace(pts[0], pts[1], n)
        s2 = np.stack([np.abs(P[:, 0]), P[:, 1]], 1)
        Q = v.a3d(s, s2)
        N = s.normal(Q)
        sg = np.where(P[:, 0] < 0, -1.0, 1.0)
        Q[:, 0] *= sg
        N[:, 0] *= sg
        return Q + N * np.broadcast_to(np.asarray(alza, float), (n,))[:, None], N
    k = 7 if nivel == 0 else 3
    for piv, (a, b) in s.limpias:
        m = (np.array(a) * 0.55 + np.array(b) * 0.45)
        # escobilla: goma y puente
        G, N = linea([a, b], k + 4 if nivel == 0 else 4, 0.006)
        M.suma(S.tubo(G, 1.0, 4, "goma_n", et="limpia", perfil=[(-0.002, -0.006), (0.002, -0.006), (0.004, 0.005), (-0.004, 0.005)], arriba=N.mean(0)))
        G, N = linea([a, b], k + 4 if nivel == 0 else 4, 0.014)
        M.suma(S.tubo(G, 1.0, 4, "plast_osc", et="limpia", perfil=[(-0.008, -0.003), (0.008, -0.003), (0.002, 0.005)], arriba=N.mean(0), tapa=True))
        G, N = linea([piv, (piv[0] * 0.5 + m[0] * 0.5, piv[1] * 0.45 + m[1] * 0.55), tuple(m)], k, np.linspace(0.016, 0.026, k))
        M.suma(S.tubo(G, np.linspace(1.3, 0.8, k), 4, "plast_osc", et="limpia", perfil=[(-0.008, -0.003), (0.008, -0.003), (0.005, 0.004), (-0.005, 0.004)], arriba=N.mean(0), tapa=True))
        if nivel == 0:
            M.suma(S.torno([(0.012, 0.0005), (0.011, 0.011), (-0.012, 0.014)], 10, "plast_osc", et="limpia")._mira(1).mueve(mt(*(G[0] - N[0] * 0.008)) @ mr("y", -75)))
    if s.antena:
        P = s.vistas["planta"].a3d(s, np.array([[0, s.antena]]))[0]
        M.suma(S.bulto((0.045, 0.10, 0.03), 0.8, 0.8, 10 if nivel == 0 else 6, 4, "plast_osc", et="antena", medio=True).mueve(mt(*P)))
        M.suma(S.tubo([P + [0, 0.0, 0.022], P + [0, 0.13, 0.17]], [0.0042, 0.0026], 5, "goma_n", et="antena", arriba=(1, 0, 0)))
    if s.limpia_t:
        vt = s.vistas["luneta"]
        a, b = s.limpia_t
        q = np.linspace(0, 1, 7 if nivel == 0 else 3)
        uv = np.stack([a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q], 1)
        P = vt.a3d(s, np.stack([np.abs(uv[:, 0]), uv[:, 1]], 1))
        N = s.normal(P)
        sg = np.where(uv[:, 0] < 0, -1, 1)
        P[:, 0] *= sg; N[:, 0] *= sg
        M.suma(S.tubo(P + N * 0.014, np.linspace(1.4, 0.8, len(q)), 4, "plast_osc", et="limpia", perfil=[(-0.010, -0.010), (0.010, -0.010), (0.006, 0.006), (-0.006, 0.006)], arriba=N.mean(0), tapa=True))
    if s.freno_alto:
        y, z, an = s.freno_alto
        M.suma(S.caja((an, 0.02, 0.012), 0.003, "rojo", et="luz").mueve(mt(0, y, z)))
    return M


# --------------------------------------------------------------------------- bajos y pasos de rueda
def bajos(s, nivel):
    M = Malla()
    ra = s.paso_rueda
    seg = (14, 8, 5)[nivel]
    for y in (s.eje_d, s.eje_t):
        h = np.arcsin(np.clip((s.bajo_z - s.rueda_r) / (ra + 0.012), -1, 1))          # acaba donde empieza la chapa de los bajos
        a = np.linspace(h, pi - h, seg + 1)
        X = lambda x, r: np.stack([np.full(len(a), x), y + r * np.cos(a), s.rueda_r + r * np.sin(a)], 1)
        xf = s.costado_x(y) - 0.012
        P, Q = X(xf, ra + 0.004), X(0.42, ra + 0.012)
        M.suma(S.cinta(P, Q, "negro" if nivel else "plast_osc", normal=lambda R, y=y: np.stack([R[:, 0] * 0, y - R[:, 1], s.rueda_r - R[:, 2]], 1), et="paso"))
        M.suma(S.lamina(np.vstack([Q, [[0.42, y - ra, 0.16], [0.42, y + ra, 0.16]]][0:1]), "negro", normal=(1, 0, 0), et="paso"))
    z = s.bajo_z
    y0, y1 = s.largo_bajo
    xs = 0.74
    q = [(0, y0, z), (xs - 0.1, y0 + 0.05, z)]
    for y in (s.eje_d, s.eje_t):
        q += [(xs, y - ra - 0.02, z), (0.42, y - ra - 0.01, z), (0.42, y + ra + 0.01, z), (xs, y + ra + 0.02, z)]
    q += [(xs - 0.06, y1, z), (0, y1, z)]
    lo, hi = np.array([0, y0]), np.array([xs, y1])
    M.suma(S.lamina(q, lambda P, N: A.uv("bajos", (P[:, 1] - lo[1]) / (hi[1] - lo[1]), P[:, 0] / xs), normal=(0, 0, -1), et="bajos"))
    return M


def escape(s, nivel):
    M = Malla()
    if nivel or not s.escape:
        return M
    x, y, z = s.escape
    M.suma(S.torno([(0.0, 0.021), (0.0, 0.026), (-0.16, 0.026)], 12, "escape", et="escape").mueve(mt(x, y, z) @ mr("z", 90)))
    M.suma(S.torno([(0.0, 0.021), (-0.05, 0.020)], 12, "negro", et="escape")._dentro().mueve(mt(x, y, z) @ mr("z", 90)))
    M.suma(S.bulto((0.50, 0.24, 0.15), 0.4, 0.5, 12, 4, "escape", et="escape").mueve(mt(x * 0.35, y - 0.32, z + 0.0)))
    return M


# --------------------------------------------------------------------------- interior
def butaca(nivel, ancho=0.50, alto=0.60, incl=20, reposa=True, tela="asiento"):
    """Asiento mirando a −y, con el origen en el centro de la banqueta a la altura del hueso de la cadera."""
    M = Malla()
    (nu, nv) = ((18, 7), (6, 3), (6, 2))[nivel]
    w = ancho

    def b_f(P):
        P = P.copy()
        q = np.abs(P[:, 0]) / (w / 2)
        ar = np.clip(P[:, 2] / 0.08, 0, 1)
        P[:, 2] += ar * (0.040 * q ** 3 - 0.012 * (1 - q ** 2)) - 0.05 * np.clip(-P[:, 1] - 0.14, 0, 1) * 0.6
        return P

    def r_f(P):
        P = P.copy()
        q = np.abs(P[:, 0]) / (w / 2)
        fr = np.clip(-P[:, 1] / 0.06, 0, 1)
        t = (P[:, 2] / alto) + 0.5
        P[:, 0] *= 1 - 0.16 * np.clip(t - 0.55, 0, 1) / 0.45 - 0.06 * np.clip(0.3 - t, 0, 1)
        P[:, 1] -= fr * (0.045 * q ** 3 * np.clip(1.5 - 1.4 * t, 0.2, 1) - 0.012 * np.exp(-((t - 0.30) / 0.2) ** 2))
        return P
    ban = [(lambda n, c: (n[:, 2] > 0.35) | ((n[:, 1] < -0.6) & (c[:, 2] > 0)), lambda P: A.uv(tela, 0.5 + P[:, 0] / w * 0.98, 0.02 + 0.40 * (0.5 - (P[:, 1] + 0.03) / 0.56 * 0 - P[:, 1] / 0.56))),
           (None, "asiento_tras")]
    res = [(lambda n, c: n[:, 1] < -0.35, lambda P: A.uv(tela, 0.5 + P[:, 0] / w * 0.98, 0.45 + 0.54 * (P[:, 2] / alto + 0.5))),
           (None, "asiento_tras")]
    M.suma(S.bulto((w, 0.52, 0.17), 0.34, 0.30, nu, nv, ban, b_f, et="asiento", dens=640))
    e = S.bulto((w * 0.98, 0.14, alto), 0.34, 0.42, nu, nv + 1, res, r_f, et="asiento", dens=640)
    gira = mt(0, 0.25, 0.03) @ mr("x", -incl) @ mt(0, 0, alto / 2)
    M.suma(e.mueve(gira))
    if reposa:
        cab = S.bulto((0.26, 0.095, 0.17), 0.42, 0.50, max(6, nu - 6), max(3, nv - 3), [(lambda n, c: n[:, 1] < -0.2, lambda P: A.uv(tela, 0.5 + P[:, 0] / 0.7, 0.80 + P[:, 2])), (None, "asiento_tras")], et="asiento")
        M.suma(cab.mueve(gira @ mt(0, -0.02, alto / 2 + 0.115)))
        if nivel == 0:
            for sg in (-1, 1):
                M.suma(S.tubo([(sg * 0.055, 0, alto / 2 - 0.02), (sg * 0.055, -0.005, alto / 2 + 0.06)], 0.006, 5, "acero", et="asiento", arriba=(0, 1, 0)).mueve(gira))
    return M


def interior(s, nivel):
    M = Malla()
    H = s.hab
    y0, z0, xw = H["y"], H["z"], H["x"]                       # pie de la luna, altura de la cadera, medio ancho
    suelo = H["suelo"]
    # ---- salpicadero: perfil (y, z) desde el pie del parabrisas hasta los pies
    pf = np.array([(-0.17, 0.022), (-0.02, 0.045), (0.10, 0.052), (0.155, 0.025), (0.165, -0.030), (0.150, -0.100), (0.105, -0.190), (0.085, -0.260), (0.020, -0.360), (-0.10, -0.42)])
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pf, axis=0).T))])
    d /= d[-1]
    kc = d[3]
    zt = H["tablero"]
    from .forma import Curva
    cy, cz = Curva(*zip(d, pf[:, 0])), Curva(*zip(d, pf[:, 1]))

    def f(u, v, ab=(0.0, 1.0)):
        t = ab[0] + (ab[1] - ab[0]) * v
        x = (u - 0.5) * 2 * xw
        y, z = cy(t), cz(t)
        cu = H["vol_x"]
        lomo = np.exp(-((x - cu) / 0.17) ** 4)                  # capilla del cuadro de mandos
        cen = np.exp(-(x / 0.15) ** 4)
        z = z + lomo * 0.045 * np.exp(-((t - kc * 0.86) / 0.14) ** 2)
        y = y + lomo * 0.035 * np.exp(-((t - kc) / 0.10) ** 2) + cen * 0.04 * np.exp(-((t - 0.62) / 0.25) ** 2) - 0.06 * (np.abs(x) / xw) ** 4 * np.clip(t / kc, 0, 1) + 0.19 * (np.abs(x) / xw) ** 2 * np.clip(1 - t / kc, 0, 1)
        return np.stack([x, y0 + y, zt + z], 1)
    nu = (20, 10, 4)[nivel]
    M.suma(S.rejilla(lambda u, v: f(u, v, (0, kc)), nu, (5, 3, 2)[nivel], "plastico_int", et="salpicadero", fuera=(0, 0, 1.0), dens=170))
    M.suma(S.rejilla(lambda u, v: f(u, v, (kc, 1)), nu, (7, 3, 2)[nivel], lambda u, v: A.uv("salpicadero", 1 - u, 1 - v), et="salpicadero", fuera=(0, 1.0, 0)))
    # ---- suelo, túnel y mamparo
    M.suma(S.lamina([(-xw, y0 - 0.1, suelo), (xw, y0 - 0.1, suelo), (xw, H["fondo"], suelo), (-xw, H["fondo"], suelo)], "moqueta", et="suelo"))
    M.suma(S.lamina([(-xw, y0 - 0.12, suelo), (xw, y0 - 0.12, suelo), (xw, y0 - 0.12, zt), (-xw, y0 - 0.12, zt)], "negro", normal=(0, 1, 0), et="suelo"))
    for sg in (-1, 1):                                          # costados de los pies, por delante de las puertas
        M.suma(S.lamina([(sg * xw, y0 - 0.12, suelo), (sg * xw, H["pies"], suelo), (sg * (xw + 0.03), H["pies"], zt), (sg * (xw + 0.03), y0 - 0.12, zt)], "moqueta", normal=(-sg, 0, 0), et="suelo"))
    if nivel < 2:
        M.suma(S.caja((0.20, 0.95, 0.24), 0.03, "plastico_int", et="tunel", sin=("-z",)).mueve(mt(0, y0 + 0.62, suelo + 0.10)))
    # ---- asientos
    yb = H["asiento_y"]
    for sg in (1, -1):
        M.suma(butaca(nivel, 0.50, 0.60, 20).mueve(mt(sg * 0.365, yb, z0)))
        if nivel == 0:
            M.suma(S.caja((0.42, 0.42, max(0.05, z0 - suelo - 0.12)), 0.02, "negro", et="asiento", sin=("-z", "+z")).mueve(mt(sg * 0.365, yb, (z0 + suelo) / 2 - 0.05)))
    if H.get("tras_y"):
        yt = H["tras_y"]
        an = 2 * (xw - 0.06)
        M.suma(butaca(nivel, an, 0.58, 24, reposa=False, tela="asiento_tras" if nivel == 2 else "asiento").mueve(mt(0, yt, z0 + 0.03)))
        if nivel < 2:
            for x in (-0.42, 0, 0.42):
                a = np.radians(24)
                cab = S.bulto((0.25, 0.09, 0.13), 0.42, 0.5, 10 if nivel == 0 else 6, 4 if nivel == 0 else 3, "asiento_tras", et="asiento")
                M.suma(cab.mueve(mt(x, yt + 0.25 + 0.63 * np.sin(a), z0 + 0.06 + 0.63 * np.cos(a)) @ mr("x", -18)))
        # bandeja
        b0, b1, zb, xb = H["bandeja"]
        M.suma(S.caja((2 * xb, b1 - b0, 0.02), 0.006, "moqueta", et="bandeja", dens=300).mueve(mt(0, (b0 + b1) / 2, zb)))
    if H.get("mampara"):
        ym, z1 = H["mampara"]
        xa, xb = (min(q, s.costado_x(ym, z) - 0.06) for q, z in ((xw - 0.02, z1 - 0.16), (xw - 0.13, z1)))
        M.suma(S.lamina([(-xw - 0.05, ym, suelo), (xw + 0.05, ym, suelo), (xa, ym, z1 - 0.16), (xb, ym, z1), (-xb, ym, z1), (-xa, ym, z1 - 0.16)], "plast_gris", normal=(0, -1, 0), et="mampara"))
    if nivel == 2:
        return M
    # ---- volante, columna y palancas
    vx, vy, vz = H["vol_x"], y0 + H["vol_dy"], zt + 0.055
    V = Malla()
    a = np.linspace(0, 2 * pi, (30 if nivel == 0 else 12), endpoint=False)
    C = np.stack([0.185 * np.cos(a), np.zeros(len(a)), 0.182 * np.sin(a)], 1)
    V.suma(S.tubo(C, 0.0155, 8 if nivel == 0 else 3, "cuero", et="volante", cierra=True, arriba=(0, 1, 0)))
    V.suma(S.bulto((0.17, 0.05, 0.13), 0.5, 0.6, 14 if nivel == 0 else 8, 4, "plast_osc", et="volante").mueve(mt(0, -0.025, 0)))
    for g in (0, 180, 270):
        V.suma(S.caja((0.13, 0.016, 0.034), 0.005, "plast_gris" if nivel == 0 else "plast_osc", et="volante").mueve(mr("y", -g) @ mt(0.125, -0.012, 0)))
    if nivel == 0:
        for sg in (-1, 1):
            V.suma(S.tubo([(sg * 0.03, -0.075, 0.03), (sg * 0.17, -0.07, 0.06), (sg * 0.20, -0.068, 0.066)], [0.007, 0.0065, 0.008], 5, "plast_osc", et="volante", tapa=True))
    V.suma(S.caja((0.10, 0.22, 0.10), 0.03, "plast_osc", et="volante", sin=("+y",)).mueve(mt(0, -0.15, -0.01)))
    M.suma(V.mueve(mt(vx, vy, vz) @ mr("x", -24)))
    # ---- cuadro, pantalla, consola, palanca
    cu = S.rejilla(lambda u, v: np.stack([(0.5 - u) * 0.34, 0.012 * (v - 0.5) ** 2, (v - 0.5) * 0.125], 1), 2, 1, lambda u, v: A.uv("cuadro", 1 - u, v) if False else A.uv("cuadro", u, v), et="cuadro", fuera=(0, 1.0, 0))
    M.suma(cu.mueve(mt(vx, y0 + 0.158, zt + 0.034) @ mr("x", 22)))
    pa = S.caja((0.20, 0.018, 0.115), 0.005, "negro_brillo", et="pantalla", sin=("-y",))
    pa.suma(S.rejilla(lambda u, v: np.stack([(0.5 - u) * 0.188, np.zeros(len(u)) + 0.0096, (v - 0.5) * 0.103], 1), 1, 1, lambda u, v: A.uv("pantalla", u, v), et="pantalla", fuera=(0, 1.0, 0)))
    M.suma(pa.mueve(mt(0, y0 + 0.215, zt - 0.045) @ mr("x", 10)))
    if nivel == 0:
        M.suma(S.tubo([(0, y0 + 0.45, suelo + 0.20), (0, y0 + 0.47, suelo + 0.34)], [0.022, 0.010], 7, "goma_n", et="palanca", arriba=(1, 0, 0)))
        M.suma(S.bulto((0.045, 0.05, 0.06), 0.8, 1, 10, 6, "cuero", et="palanca").mueve(mt(0, y0 + 0.475, suelo + 0.365)))
        M.suma(S.tubo([(0.05, y0 + 0.92, suelo + 0.22), (0.05, y0 + 0.74, suelo + 0.27)], [0.013, 0.015], 6, "plast_osc", et="palanca", tapa=True))
        # retrovisor de dentro, viseras y cinturones
        er = S.bulto((0.22, 0.03, 0.065), 0.5, 0.6, 12, 4, "plast_osc", et="retro")
        er.suma(S.lamina([(-0.10, 0.0156, -0.026), (0.10, 0.0156, -0.026), (0.10, 0.0156, 0.026), (-0.10, 0.0156, 0.026)], "espejo", normal=(0, 1, 0), et="retro"))
        yr, zr = H["retro"]
        M.suma(er.mueve(mt(0, yr, zr) @ mr("z", 6) @ mr("x", 8)))
        M.suma(S.tubo([(0, yr - 0.01, zr), (0, yr - 0.03, zr + 0.07)], 0.006, 5, "plast_osc", et="retro", arriba=(1, 0, 0)))
        for sg in (-1, 1):
            M.suma(S.caja((0.38, 0.15, 0.016), 0.007, "techo_int", et="visera", sin=("+z",)).mueve(mt(sg * 0.33, yr + 0.075, zr + 0.052) @ mr("x", 8)))
            # cinturón: del montante al anclaje de la hebilla
            xb = sg * (xw - 0.03)
            c = [(xb, yb + 0.52, zt + 0.10), (sg * (xw - 0.10), yb + 0.50, zt - 0.02), (sg * (xw - 0.07), yb + 0.42, z0 + 0.05), (sg * (xw - 0.05), yb + 0.36, suelo + 0.10)]
            P = np.array(c)
            M.suma(S.tubo(P, 1.0, 4, "cinturon", et="cinturon", perfil=[(-0.0015, -0.023), (0.0015, -0.023), (0.0015, 0.023), (-0.0015, 0.023)], arriba=(0, 1, 0)))
    return M


def interior_lado(s, nivel):
    """Reposabrazos, altavoz y manivela de las puertas de un lado."""
    M = Malla()
    if nivel == 2:
        return M
    H = s.hab
    for yc, largo in H["puertas"]:
        x = s.costado_x(yc) - 0.075
        z = H["tablero"] - 0.20
        M.suma(S.bulto((0.075, largo, 0.07), 0.45, 0.5, 14 if nivel == 0 else 8, 5 if nivel == 0 else 3, "plastico_int", et="puerta_int").mueve(mt(x - 0.012, yc + 0.05, z)))
        if nivel == 0:
            M.suma(S.caja((0.018, 0.10, 0.030), 0.006, "aluminio", et="puerta_int").mueve(mt(x - 0.004, yc - largo * 0.28, z + 0.115)))
    return M
