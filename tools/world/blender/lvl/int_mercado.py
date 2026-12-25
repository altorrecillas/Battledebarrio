"""Mercado cubierto y los dos zaguanes. Lo llama structures.vestir; piezas comunes en int_comun.py.

Mercado: seis puestos fijos de obra contra el muro norte, con su pasillo de servicio detrás del mostrador (1,40 m, corrido de
punta a punta: es una ruta de flanqueo, sin callejones), cuatro puestos sueltos en el centro (uno volcado), canaleta, techo y
trastos. El género es geometría: piezas de torno de 18-60 triángulos con el color por vértice (material 'flat': COLOR_0.rgb es
el albedo y COLOR_0.a la rugosidad). La obra del edificio está en structures.market() y structures.zaguan().

Marcos: u a la derecha de quien mira, v arriba, w hacia quien mira. En los puestos fijos w = 0 es el frente del mostrador.
"""
import math

from . import palette as PAL
from . import props as PR
from .geo import Frame, corner_normals, v_cross, v_dot, v_norm, v_sub
from . import int_comun as IC
from .int_comun import cuadro, lamina, marco

PUESTOS_LUZ = (-24.95, -19.55, -14.25, -7.55, -2.25, 4.10)
REBOTES = tuple(((x, 2.1, -67.7), (0.94, 0.97, 1.0), 3.5 if x < -24 else 5.0) for x in PUESTOS_LUZ)     # luces solo de rebote (structures.rebotes)
ZW = -69.18                         # cara del muro norte (structures.market)
ZF = -66.58                         # frente de los mostradores
FONDO, PASO, POYO = 0.80, 1.40, 0.40     # mostrador, pasillo de servicio y poyo del fondo: suman ZF - ZW
ACERO = (0.56, 0.57, 0.58, 0.30)
CROMO = (0.66, 0.66, 0.68, 0.12)
GALVA = (0.42, 0.44, 0.45, 0.48)
CANTO = (0.44, 0.45, 0.45, 0.32)     # frente de los cantos de acero, en 'flat': de metal solo reflejaba el suelo y salía negro
MARMOL = (0.62, 0.61, 0.57, 0.24)
LOSA = (0.66, 0.65, 0.61, 1.0)           # azulejo liso de las encimeras ('glazed')
TABLA = (0.50, 0.335, 0.175, 0.8)        # madera de chopo de las cajas de fruta ('flat')


# ------------------------------------------------------------------------------------------ piezas de base
def sub(F, u=0.0, v=0.0, w=0.0, yaw=0.0, cab=0.0, lad=0.0):
    """Marco hijo: yaw gira en planta, cab inclina el canto delantero hacia abajo, lad ladea a la izquierda."""
    U, V, W = F.U, F.V, F.W

    def mez(a, b, x, y):
        return tuple(a[i] * x + b[i] * y for i in range(3))
    if yaw:
        c, s = math.cos(yaw), math.sin(yaw)
        U, W = mez(U, W, c, -s), mez(U, W, s, c)
    if cab:
        c, s = math.cos(cab), math.sin(cab)
        V, W = mez(V, W, c, s), mez(W, V, c, -s)
    if lad:
        c, s = math.cos(lad), math.sin(lad)
        U, V = mez(U, V, c, s), mez(V, U, c, -s)
    return Frame(F.p(u, v, w), U, V, W)


def caja(B, F, x0, x1, y0, y1, z0, z1, col, caras='frlt', mat='flat', mode='vc'):
    """Bloque en el marco F. Lo que pasa de 2 m se parte a lo largo: la luz va por vértice y con cuatro muestras sale a manchas."""
    V = IC.veta(F, abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)) if mat in ('wood', 'varnish') else None
    n = max(1, round((x1 - x0) / 0.9)) if mode == 'vc' and x1 - x0 > 2.0 and y1 - y0 >= 0.03 else 1
    for i in range(n):
        q = ''.join(k for k in caras if (k != 'l' or i == 0) and (k != 'r' or i == n - 1))
        B.box_frame(mat, F, x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n, y0, y1, z0, z1, col, mode, faces=q, uvframe=V)


def tubo(B, F, pts, r, col=GALVA, seg=6, mat='steel'):
    B.tube(mat, [F.p(*p) for p in pts], r, seg=seg, color=col, mode='vc')


def cil(B, F, u, v, w, r, h, col, seg=10, rt=None, mat='flat', caras=(False, True), dentro=False, eje=None):
    B.cylinder(mat, F.p(u, v, w), r, h, seg=seg, color=col, mode='vc', caps=caras, radius_top=rt, inner=dentro, axis=eje or F.V)


def malla(B, pts, polys, cols, suave=True, mat='flat', uvs=None):
    """Malla suelta con vértices compartidos y un color (y, si se dan, unas uv) por vértice."""
    b = B._bucket_for(mat, 'vc', pts[:1])
    base = b.nverts()
    if b.isl is not None:
        b.isl.extend([0] * len(polys))
    if b.nrm is not None:
        b.nrm.extend(corner_normals([c for p in pts for c in p], polys, [suave] * len(polys)))
    for p in pts:
        b.verts.extend(p)
    for pl in polys:
        b.polys.append(tuple(base + i for i in pl))
        for i in pl:
            b.uv.extend(uvs[i] if uvs else (pts[i][0] + pts[i][2], pts[i][1]))
            b.col.extend(cols[i])
        b.smooth.append(suave)
        b.npoly += 1
        B.tri_count += len(pl) - 2


def mezcla(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def cuerpo(B, cam, radios, seg, col, rug=0.5, ex=1.0, ey=1.0, arriba=(0.0, 1.0, 0.0), media=False, umbra=0.5, mat='flat', eje=None):
    """Huso a lo largo de `cam` con un radio por punto (0 = punta). ex, ey aplastan el anillo a lo ancho y a lo alto; media = solo la
    mitad de arriba (lo que se apoya). eje = dirección fija de los anillos (perfiles de torno que vuelven sobre sí). col = rgb o función (t, lado, alto) → rgb. umbra oscurece lo de abajo (contacto)."""
    n = len(cam)
    f = col if callable(col) else (lambda t, c, s: col)
    pts, raw, ini = [], [], []
    for i in range(n):
        t = eje or v_norm(v_sub(cam[min(i + 1, n - 1)], cam[max(i - 1, 0)]))
        up = arriba if abs(v_dot(t, arriba)) < 0.95 else ((0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0))
        lado = v_norm(v_cross(up, t))
        alto = v_cross(t, lado)
        r = radios[i]
        if r <= 1e-5:
            ini.append((len(pts), 1))
            pts.append(tuple(cam[i]))
            raw.append(f(i / (n - 1), 0.0, 0.0))
            continue
        m = seg + 1 if media else seg
        ini.append((len(pts), m))
        for k in range(m):
            a = -0.22 + (math.pi + 0.44) * k / seg if media else 2 * math.pi * k / seg
            c, s = math.cos(a), math.sin(a)
            pts.append(tuple(cam[i][j] + lado[j] * c * r * ex + alto[j] * s * r * ey for j in range(3)))
            raw.append(f(i / (n - 1), c, s))
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    cols = []
    for p, c in zip(pts, raw):
        k = umbra + (1.0 - umbra) * min(1.0, 1.35 * (p[1] - y0) / max(y1 - y0, 1e-6))
        cols.append((c[0] * k, c[1] * k, c[2] * k, rug))
    polys = []
    for i in range(n - 1):
        (a, na), (b, nb) = ini[i], ini[i + 1]
        m = max(na, nb)
        for k in range(m - 1 if media else m):
            k2 = k + 1 if media else (k + 1) % m
            if na == 1 and nb == 1:
                continue
            if na == 1:
                polys.append((a, b + k2, b + k))
            elif nb == 1:
                polys.append((a + k, a + k2, b))
            else:
                polys.append((a + k, a + k2, b + k2, b + k))
    malla(B, pts, polys, cols, True, mat)


ENTERA = ((-1.0, 0.0), (-0.45, 0.89), (0.45, 0.89), (1.0, 0.0))
REDONDA = ((-1.0, 0.0), (-0.88, 0.48), (-0.48, 0.88), (0.0, 1.0), (0.48, 0.88), (0.88, 0.48), (1.0, 0.0))
CUPULA = ((-0.35, 0.94), (0.30, 0.95), (0.80, 0.60), (1.0, 0.0))
CUPULA_L = ((-0.22, 0.97), (0.55, 0.84), (1.0, 0.0))
CUPULA_F = ((-0.60, 0.80), (0.0, 1.0), (0.60, 0.80), (0.90, 0.44), (1.0, 0.0))      # primer término: redonda a un palmo


def bola(B, c, r, col, seg=6, eje=(0.0, 1.0, 0.0), perfil=CUPULA, punta=None, rug=0.45, ach=1.0, umbra=0.4):
    """Fruta de torno: esfera (o su cúpula) con el color del rabillo en la punta. ach estira o achata a lo largo del eje."""
    e = v_norm(eje)
    f0 = col if callable(col) else (lambda t, a, b: col)
    f = (lambda t, a, b: punta if t > 0.999 else f0(t, a, b)) if punta else f0
    cuerpo(B, [tuple(c[j] + e[j] * h * r * ach for j in range(3)) for h, _ in perfil], [q * r for _, q in perfil], seg, f, rug, umbra=umbra)


def moteado(c1, c2, rng, p=1.0):
    return lambda t, a, b: mezcla(c1, c2, rng.random() * p)


# tipo: radio, color, color de mezcla, color del rabillo, rugosidad, achatado
FRUTAS = {
    'naranja': (0.045, (0.80, 0.27, 0.015), (0.90, 0.38, 0.03), (0.42, 0.30, 0.05), 0.42, 0.97),
    'mandarina': (0.036, (0.85, 0.24, 0.01), (0.92, 0.34, 0.02), (0.16, 0.24, 0.04), 0.40, 0.84),
    'limon': (0.034, (0.86, 0.62, 0.04), (0.93, 0.74, 0.10), (0.55, 0.45, 0.06), 0.42, 1.28),
    'tomate': (0.043, (0.60, 0.030, 0.012), (0.72, 0.09, 0.02), (0.07, 0.15, 0.03), 0.16, 0.82),
    'manzana_r': (0.042, (0.42, 0.018, 0.018), (0.72, 0.32, 0.08), (0.12, 0.08, 0.03), 0.24, 0.92),
    'manzana_v': (0.042, (0.33, 0.46, 0.05), (0.50, 0.58, 0.12), (0.14, 0.09, 0.03), 0.24, 0.92),
    'melocoton': (0.036, (0.80, 0.36, 0.10), (0.58, 0.09, 0.05), (0.30, 0.16, 0.05), 0.75, 0.96),
    'cebolla': (0.044, (0.56, 0.27, 0.08), (0.68, 0.42, 0.18), (0.50, 0.36, 0.18), 0.34, 1.02),
    'patata': (0.044, (0.40, 0.26, 0.12), (0.54, 0.38, 0.19), None, 0.90, 0.80),
    'ajo': (0.026, (0.72, 0.68, 0.60), (0.78, 0.70, 0.66), (0.60, 0.52, 0.40), 0.62, 1.05),
    'aceituna_v': (0.013, (0.22, 0.24, 0.035), (0.32, 0.32, 0.06), None, 0.18, 1.2),
    'aceituna_n': (0.013, (0.025, 0.016, 0.018), (0.06, 0.03, 0.03), None, 0.16, 1.2),
    'cebolleta': (0.014, (0.74, 0.70, 0.58), (0.82, 0.78, 0.66), None, 0.20, 0.9),
    'altramuz': (0.011, (0.76, 0.55, 0.09), (0.84, 0.66, 0.16), None, 0.25, 0.8),
}
ROJO, VERDE, AMAR = (0.55, 0.022, 0.012), (0.06, 0.17, 0.025), (0.82, 0.52, 0.03)


def monton(B, F, w, d, y, tipo, rng, colmo=0.0, seg=6, perfil=CUPULA_L, falta=0.03, k=1.0):
    """Fruta redonda al tresbolillo que llena el rectángulo w × d del marco, con los centros a la altura y; `colmo` = metros que sube
    el montón en el medio. Con colmo lleva encima media capa más, metida en los huecos de la primera."""
    r, c1, c2, rab, rug, ach = FRUTAS[tipo]
    r *= k
    seg = min(seg, 9)
    o = tuple(x * 0.16 for x in c1)                                     # lo de debajo, en sombra
    q = [F.p(a * w / 2, y - 0.30 * r + (colmo * 0.6 if not a else 0.0), b * d / 2) for b in (1, -1) for a in (-1, 0, 1)]
    malla(B, q, [(0, 1, 4, 3), (1, 2, 5, 4)], [(*o, 0.8)] * 6)
    larga_ = tipo in ('limon', 'patata')
    e = 1.25 if tipo == 'limon' else 1.0
    nc = max(1, int((w - 2 * r * e) / (1.94 * r * e) + 0.02) + 1)
    px = (w - 2 * r * e) / max(1, nc - 1)
    nf = max(1, int((d - 2 * r) / (1.70 * r) + 0.05) + 1)
    pz = (d - 2 * r) / max(1, nf - 1)
    sitios = []
    for j in range(nf):
        z = -d / 2 + r + j * pz
        m = nc - (j % 2 if nc > 1 else 0)
        for i in range(m):
            sitios.append(((i - (m - 1) / 2) * px, z, 0.0, falta))
            if colmo > 0.02 and i < m - 1 and j < nf - 1:
                x = (i - (m - 1) / 2 + 0.5) * px
                if (2 * x / w) ** 2 + (2 * (z + pz * 0.35) / d) ** 2 < 0.62:
                    sitios.append((x, z + pz * 0.35, 1.45 * r, 0.22))
    for (x, z, alto, hueco) in sitios:
        if rng.random() < hueco:
            continue
        h = colmo * (1 - (2 * x / w) ** 2) * (1 - (2 * z / d) ** 2) + alto
        c = F.p(x + rng.uniform(-0.07, 0.07) * r, y + h + rng.uniform(-0.12, 0.12) * r, z + rng.uniform(-0.07, 0.07) * r)
        base = mezcla(c1, c2, rng.random())
        if larga_:                                                      # las alargadas, tumbadas
            pt = tipo == 'patata'
            g, q = rng.uniform(0, 3.14) if pt else rng.uniform(-0.6, 0.6), r * (rng.uniform(0.94, 1.16) if pt else rng.uniform(0.90, 1.08))
            if pt:                                                      # piel terrosa: el grano del revoco, teñido
                base, c2b = tuple(v / 0.60 for v in base), tuple(v / 0.60 for v in c2)
            x = tuple(F.U[m] * math.cos(g) + F.W[m] * math.sin(g) for m in range(3))
            punta = (((-1.0, 0.0), (-0.68, 0.70), (0.0, 1.0), (0.62, 0.74), (0.92, 0.26), (1.04, 0.0)) if seg > 7 else ((-1.0, 0.0), (-0.50, 0.86), (0.45, 0.88), (1.02, 0.0))) if tipo == 'limon' else \
                ((-1.08, 0.0), (-0.86, 0.52), (-0.35, 0.93), (0.30, 1.0), (0.84, 0.60), (1.12, 0.0))
            cuerpo(B, [tuple(c[m] + x[m] * q * e * v for m in range(3)) for v, _ in punta], [q * v for _, v in punta], (6 if pt else 5) if seg < 8 else (7 if pt else 6),
                   moteado(base, c2b if pt else c2, rng, 0.4), 1.0 if pt else rug, media=True, umbra=0.45, arriba=F.V, mat='plaster' if pt else 'flat')
            continue
        eje = (rng.uniform(-0.5, 0.5), 1.0, rng.uniform(-0.5, 0.5))
        bola(B, c, r * rng.uniform(0.94, 1.05), moteado(base, mezcla(c1, c2, rng.random()), rng, 0.45), seg, eje, perfil,
             rab if rab and rng.random() < 0.6 else None, rug, ach, umbra=0.32)


def suelta(B, F, u, w, tipo, rng, k=1.0):
    """Una pieza entera, rodada por el suelo."""
    r, c1, c2, rab, rug, ach = FRUTAS[tipo]
    r *= k * rng.uniform(0.92, 1.06)
    eje = v_norm((rng.uniform(-1, 1), rng.uniform(-0.6, 0.8), rng.uniform(-1, 1)))
    bola(B, F.p(u, r * 0.96, w), r, moteado(mezcla(c1, c2, rng.random()), c2, rng), 10, eje, REDONDA, rab, rug, ach, umbra=0.35)


# tipo: largo, radio, perfil (t, radio), color, color de mezcla, color del cabo, desde qué t es cabo, rugosidad
LARGAS = {
    'calabacin': (0.22, 0.026, ((0, 0), (0.05, 0.62), (0.28, 1.0), (0.70, 0.92), (0.93, 0.50), (1.0, 0.45), (1.0, 0.0)), (0.030, 0.095, 0.010), (0.10, 0.20, 0.035), (0.26, 0.30, 0.10), 0.96, 0.28),
    'berenjena': (0.23, 0.044, ((0, 0), (0.05, 0.50), (0.26, 0.98), (0.55, 0.92), (0.80, 0.58), (0.83, 0.64), (0.94, 0.24), (1.0, 0.16), (1.0, 0.0)), (0.022, 0.006, 0.026), (0.05, 0.012, 0.05), (0.07, 0.13, 0.03), 0.82, 0.10),
    'pepino': (0.18, 0.021, ((0, 0), (0.07, 0.68), (0.30, 1.0), (0.72, 0.96), (0.94, 0.62), (1.0, 0.0)), (0.040, 0.12, 0.014), (0.09, 0.20, 0.03), None, 2.0, 0.30),
    'pim_rojo': (0.15, 0.043, ((0, 0), (0.06, 0.46), (0.26, 0.82), (0.62, 1.0), (0.86, 0.90), (0.92, 0.22), (1.08, 0.15), (1.08, 0.0)), ROJO, (0.66, 0.05, 0.02), (0.08, 0.17, 0.03), 0.91, 0.12),
    'pim_verde': (0.18, 0.030, ((0, 0), (0.08, 0.35), (0.35, 0.75), (0.70, 1.0), (0.88, 0.88), (0.93, 0.22), (1.08, 0.16), (1.08, 0.0)), (0.05, 0.16, 0.02), (0.11, 0.25, 0.03), (0.09, 0.17, 0.03), 0.92, 0.14),
    'zanahoria': (0.19, 0.020, ((0, 0), (0.12, 0.26), (0.55, 0.74), (0.90, 1.0), (0.98, 0.70), (1.0, 0.24), (1.09, 0.20)), (0.74, 0.20, 0.015), (0.84, 0.30, 0.04), (0.10, 0.20, 0.03), 0.985, 0.50),
}


def larga(B, F, u, y, w, tipo, rng, ang=0.0, media=True):
    """Verdura alargada echada: calabacín, berenjena, pepino, pimiento, zanahoria."""
    L, R, perfil, c1, c2, cabo, tc, rug = LARGAS[tipo]
    k = rng.uniform(0.90, 1.08)
    n = len(perfil)
    S = sub(F, u, y, w, yaw=ang)
    com = rng.uniform(-0.10, 0.10) * L                                  # un poco combada
    cam = [S.p((t - 0.5) * L * k, 0.0, com * (1 - (2 * t - 1) ** 2)) for t, _ in perfil]
    base = mezcla(c1, c2, rng.random())
    cuerpo(B, cam, [R * p * k for _, p in perfil], 7 if not media else 6, lambda t, a, b: cabo if cabo and perfil[round(t * (n - 1))][0] > tc else mezcla(base, c2, 0.35 * rng.random()),
           rug, media=media, arriba=F.V)


def caja_larga(B, S, wi, di, h, tipo, rng):
    """Llena una caja de verdura alargada: dos columnas que se pisan en el medio, pieza contra pieza, y otra capa encima cruzada."""
    o = {'berenjena': (0.010, 0.005, 0.013), 'zanahoria': (0.26, 0.075, 0.008), 'pim': (0.10, 0.035, 0.008)}.get(tipo, (0.018, 0.050, 0.008))
    B.poly('flat', [S.p(a * wi / 2, h - 0.044, b * di / 2) for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))], (*o, 0.6), 'vc')
    tt = lambda: tipo if tipo != 'pim' else rng.choice(('pim_rojo', 'pim_verde'))
    L, R = LARGAS[tipo][:2] if tipo != 'pim' else (0.165, 0.034)
    n = max(3, int((di - 0.01) / ((1.55 if tipo == 'zanahoria' else 1.70) * R)))
    pz = (di - 2 * R) / (n - 1)
    for capa in (0, 1):
        for s in (-1, 1):
            for q in range(n - capa):
                if capa and (rng.random() < 0.12 or q in (0, n - 2) and rng.random() < 0.5):
                    continue
                x = L * 0.46 + (wi / 2 - L * 1.02) * (rng.random() if capa else (q + (s > 0)) % 2 * 0.8 + 0.2 * rng.random())
                larga(B, S, s * x, h - 0.040 + capa * 1.35 * R + rng.uniform(-0.004, 0.006), -di / 2 + R + (q + 0.5 * capa) * pz,
                      tt(), rng, rng.uniform(-0.16, 0.16) * (1 + capa) + (math.pi if rng.random() < 0.45 else 0.0))


def hoja(B, c, r, rng, verde=(0.10, 0.23, 0.025), claro=(0.40, 0.52, 0.14), nh=3):
    """Lechuga (nh = 3) o col (nh = 2): cogollo y dos vueltas de hojas con el nervio claro; las de la lechuga, rizadas."""
    riza = 1.0 if nh > 2 else 0.35
    f = lambda t, a, b: mezcla(verde, claro, 0.25 + 0.55 * t + 0.30 * rng.random())
    e = v_norm((rng.uniform(-0.2, 0.2), 1.0, rng.uniform(-0.2, 0.2)))
    cam = [tuple(c[j] + e[j] * h * r for j in range(3)) for h in (-0.2, 0.30, 0.66, 0.84)]
    cuerpo(B, cam, [r * 0.86, r * 0.84, r * 0.52, 0.0], 9, f, 0.55, umbra=0.40)
    a0 = rng.uniform(0, 6.28)
    vueltas = ((5, ((0.72, -0.30), (1.04, 0.02), (1.24, 0.24)), 0.72), (4, ((0.66, 0.10), (0.92, 0.52), (0.80, 0.88)), 0.68)) if nh > 2 else ((4, ((0.80, -0.30), (1.04, 0.15), (1.06, 0.52)), 0.86), (3, ((0.80, 0.18), (0.80, 0.56), (0.46, 0.86)), 0.84))
    for v, (m, per, an) in enumerate(vueltas):
        for k in range(m):
            a = a0 + 2 * math.pi * (k + 0.5 * v) / m + rng.uniform(-0.15, 0.15)
            P, C = [], []
            for j, (q, h) in enumerate(per):
                for i in range(5):
                    s = i / 2 - 1
                    z = riza * (0.10 if i % 2 else -0.07) * (j / 2) * rng.uniform(0.6, 1.4)
                    b = a + s * an * (0.75, 1.0, 0.86)[j]
                    qq = q * (1 - 0.10 * s * s) + z * 0.9
                    P.append((c[0] + math.cos(b) * qq * r, c[1] + (h - 0.10 * s * s * j / 2 + z) * r, c[2] + math.sin(b) * qq * r))
                    cc = mezcla(verde, claro, (0.80 if i == 2 else 0.12) * (1 - 0.3 * j) + (0.42 * riza if j == 2 else 0.0) + 0.12 * rng.random())
                    C.append((*(x * (0.55, 0.85, 1.0)[j] for x in cc), 0.6))
            q = [(i * 5 + s, (i + 1) * 5 + s, (i + 1) * 5 + s + 1, i * 5 + s + 1) for i in range(2) for s in range(4)]
            malla(B, P, [t[::-1] for t in q] if nh > 2 and v == 0 else q, C)          # las tendidas se ven por arriba; las que abrazan, por fuera


def cajon(B, F, w=0.5, d=0.33, h=0.15, col=TABLA, plast=None, abierta=True, vistos='fkrl'):
    """Caja de fruta con la base en el origen del marco: de listones o, con `plast`, de plástico calado. abierta=False si lleva otra
    encima (sin fondo ni caras de dentro); vistos = costados que se ven."""
    m, c, e = ('flat', (*plast, 0.45), 0.012) if plast else ('varnish', col, 0.009)
    vr = PAL.rng_for('veta', round(F.O[0], 2), round(F.O[1], 2), round(F.O[2], 2))

    def tab(x0, x1, y0, y1, z0, z1, k, caras):                          # la veta corre a lo largo de la tabla
        V = Frame(F.p(vr.uniform(-3, 3), vr.uniform(-3, 3), vr.uniform(-3, 3)), F.V, F.U, F.W)
        B.box_frame(m, F, x0, x1, y0, y1, z0, z1, k, 'vc', faces=caras, uvframe=None if plast else V)

    din = 'fkt' if abierta else 'fk'
    for s in (-1, 1):
        fuera, lado = ('f', 'r') if s > 0 else ('k', 'l')
        if fuera in vistos or abierta:
            t = PAL.rng_for('tabla', round(F.O[0], 2), round(F.O[1], 2), round(F.O[2], 2), s).uniform(0.72, 1.18)   # cada tabla, su tono
            z0, z1 = sorted((s * d / 2, s * (d / 2 - e)))
            tab(-w / 2, w / 2, 0.004, h * 0.46, z0, z1, (*(x * t for x in c[:3]), c[3]), fuera)
            tab(-w / 2, w / 2, h * 0.58, h, z0, z1, c, din if abierta else fuera)
        if lado in vistos or abierta:
            x0, x1 = sorted((s * (w / 2 - 0.004), s * (w / 2 - 0.018)))
            tab(x0, x1, 0.0, h + 0.010, -d / 2 + 0.006, d / 2 - 0.006, (*(x * 0.85 for x in c[:3]), c[3]), 'lrt' if abierta else lado)
    if abierta:
        o = (*(x * 0.4 for x in plast), 0.6) if plast else (0.10, 0.065, 0.035, 0.9)
        B.poly('flat', [F.p(-w / 2, 0.02, d / 2), F.p(w / 2, 0.02, d / 2), F.p(w / 2, 0.02, -d / 2), F.p(-w / 2, 0.02, -d / 2)], o, 'vc')


def precio(B, F, u, v, w, rng, s=0.105, palo=0.10, gira=None, dorso=True, cual=None):
    """Cartelito de precio pinchado (celda 'precios', una de las 16; cual = (columna, fila desde abajo); (2, 0) es el de «€/ud»). Por detrás,
    cartulina en blanco: el material se ve por las dos caras y las letras salían del revés."""
    i, j = cual or (rng.randrange(4), rng.randrange(4))
    S = sub(F, u, v, w, yaw=rng.uniform(-0.2, 0.2) if gira is None else gira, cab=-0.12)
    lamina(B, 'precios', S, 0.0, palo + s / 2, 0.0, s, s, rug=0.55, parte=(i / 4, j / 4, (i + 1) / 4, (j + 1) / 4))
    if dorso:
        caja(B, S, -s / 2, s / 2, palo, palo + s, -0.002, 0.0, (0.70, 0.68, 0.62, 0.7), 'k')
    if palo > 0.02:
        caja(B, S, -0.004, 0.004, -0.04, palo + 0.01, -0.006, -0.002, (0.62, 0.55, 0.40, 0.7), 'f')


def carton(B, F, w=0.5, h=0.37, d=0.37, rng=None, abierta=False):
    """Caja de cartón (int_comun.carton): tono, lado del rótulo y cinta según su sitio."""
    r = PAL.rng_for('mercado_carton', round(F.O[0], 2), round(F.O[1], 2), round(F.O[2], 2))
    IC.carton(B, F, w, h, d, r.choice(('carton_a', 'carton_b')), r.random() < 0.6, IC.tinte_carton(r), r.random() < 0.8, [r.uniform(1.7, 2.5) for _ in range(4)] if abierta else None)


def grano(B, F, r, h, c1, c2, rng, seg=10, rug=0.9, fino=3.0):
    """Montón de grano, especia o picadillo, con el centro de su base en el origen del marco. Lleva la textura de la grava, menuda
    (`fino` = cuántas veces) y teñida: se ve grano a grano."""
    seg += 4
    P, C, T = [F.p(0, h, 0)], [], []
    ani = ((0.30, 0.90), (0.62, 0.58), (0.86, 0.22), (1.0, -0.05))
    f0 = rng.uniform(0, 6.28)
    for (q, y) in ani:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            g = q * (1 + 0.05 * math.sin(3 * a + f0))
            P.append(F.p(math.cos(a) * r * g, h * (y + rng.uniform(-0.05, 0.05)), math.sin(a) * r * g))
    for i, p in enumerate(P):
        k = 1.0 if i == 0 else (0.98, 0.92, 0.82, 0.62)[(i - 1) // seg]
        c = mezcla(c1, c2, rng.random())
        C.append((c[0] * k / 0.367, c[1] * k / 0.285, c[2] * k / 0.223, 1.0))
        T.append((p[0] * fino, p[2] * fino))
    malla(B, P, [(0, 1 + (i + 1) % seg, 1 + i) for i in range(seg)] + [(1 + j * seg + i, 1 + j * seg + (i + 1) % seg, 1 + (j + 1) * seg + (i + 1) % seg, 1 + (j + 1) * seg + i) for j in range(3) for i in range(seg)],
          C, True, 'gravel', T)


def cubo(B, F, u, v, w, r, h, col, seg=12, mat='flat', asa=True, dentro=True):
    cil(B, F, u, v, w, r * 0.80, h, col, seg, r, mat, (False, False), dentro=dentro)
    if dentro:
        B.cylinder(mat, F.p(u, v + 0.015, w), r * 0.8, 0.002, seg=seg, color=(col[0] * 0.4, col[1] * 0.4, col[2] * 0.4, col[3]), mode='vc', caps=(False, True))
    if asa:
        S = sub(F, u, v + h, w)
        tubo(B, S, [(math.cos(a) * r, -abs(math.sin(a)) * r * 0.75, math.sin(a) * r * 1.05) for a in (0.0, 0.5, 1.1, 1.57, 2.0, 2.6, 3.14)], 0.004, GALVA, 4)


def saco(B, F, u, w, r, h, col, rng, impreso=None):
    """Saco de arpillera de pie, abierto y remangado, con sus arrugas. impreso = celda para el frente."""
    from . import int_comun as IC
    S = sub(F, u, 0.0, w, yaw=rng.uniform(-0.3, 0.3))
    ov = rng.uniform(0.84, 0.92)
    f0, f1, n = rng.uniform(0, 6.28), rng.uniform(0, 6.28), 18
    #       alto  radio  arruga  sombra
    per = ((0.00, 0.86, 0.00, 0.45), (0.05, 0.97, 0.02, 0.62), (0.26, 1.05, 0.02, 0.92), (0.52, 1.02, 0.03, 1.0), (0.76, 0.95, 0.05, 0.94), (0.86, 0.97, 0.05, 0.70),
           (0.90, 1.05, 0.05, 1.05), (0.98, 1.07, 0.05, 1.15), (1.03, 0.99, 0.05, 1.12), (0.99, 0.89, 0.04, 0.80), (0.86, 0.84, 0.03, 0.40))

    def rad(q, g, a):
        return q * r * (1 + g * (math.sin(5 * a + f0) + 0.6 * math.sin(9 * a + f1)) + 0.02 * math.sin(2 * a + f1))
    P, C = [], []
    for (y, q, g, k) in per:
        fp, fc = [], []
        for i in range(n + 1):
            a = -math.pi + 2 * math.pi * i / n
            x = rad(q, g, a)
            fp.append(S.p(math.sin(a) * x, h * y + (0.010 * math.sin(3 * a + f0) if y > 0.8 else 0.0), math.cos(a) * x * ov))
            m = k * (0.86 + 0.14 * math.sin(5 * a + f0 + 1.2)) * (0.93 + 0.07 * math.sin(17 * a + 23 * y))
            fc.append((col[0] * m / 0.62, col[1] * m / 0.58, col[2] * m / 0.50, 0.95))
        P.append(fp)
        C.append(fc)
    uv = IC.uv_lona(6.28 * r * 1.7, h * 1.2)
    IC.rejilla(B, 'fabric', P, C, lambda j, i: uv(i / n, j / 10))
    if impreso:                                                         # lo impreso sigue la curva del saco
        A, K = [], []
        q0, v0, q1, v1 = IC.AI.uv(impreso)
        for j in range(4):
            y = 0.14 + 0.60 * j / 3
            q = 1.0 + 0.05 * math.sin(math.pi * min(1.0, y / 0.62)) - (0.07 if j == 3 else 0.0)
            A.append([S.p(math.sin(a) * rad(q, 0.03, a) * 1.022, h * y, math.cos(a) * rad(q, 0.03, a) * ov * 1.022) for a in (-0.80 + 0.32 * i for i in range(6))])
            K.append([(0.95, 0.92, 0.86, 0.95)] * 6)
        IC.rejilla(B, 'estancias', A, K, lambda j, i: (q0 + (q1 - q0) * i / 5, v0 + (v1 - v0) * j / 3))
    return sub(S, 0.0, h * 0.86, 0.0)


# ------------------------------------------------------------------------------------------ obra de los puestos
PUESTOS = dict(encurtidos=(-26.30, -23.60), carniceria=(-22.20, -16.90), quesos=(-16.90, -11.60), pescaderia=(-10.20, -4.90),
               fruteria=(-4.90, 0.40), panaderia=(1.80, 6.40))
BLANCO = (0.80, 0.79, 0.75, 1.0)


def col_caja(B, x0, x1, y0, y1, z0, z1, sup='tile', shoot=False):
    B.collider_box((x0, y0, z0), (x1, y1, z1), surface=sup, solid=True, shoot=shoot)


def puesto(B, x0, x1, nombre, color, dibujo, encimera=None, mostrador=True, poyo=(0.0, 1.0), zocalo=None):
    """Puesto de obra: pilastras, dintel con el rótulo, tambor de la persiana, mostrador alicatado y poyo con baldas al fondo.
    Devuelve el marco centrado en el frente del mostrador. poyo = tramo (fracción del ancho) que ocupa el del fondo."""
    xc, W = (x0 + x1) / 2, (x1 - x0) / 2
    F = marco((xc, 0.0, ZF))
    atras = -FONDO - PASO - POYO
    pint = (*color, 0.42)
    osc = tuple(c * 0.55 for c in color) + (0.45,)
    # dintel: tablero pintado con cornisa, listón y, detrás, el tambor de la persiana subida
    caja(B, F, -W, W, 2.55, 3.28, -0.30, 0.05, pint, 'krlb')
    for k in range(4):
        caja(B, F, -W + W * k / 2, -W + W * (k + 1) / 2, 2.55, 3.28, -0.30, 0.05, pint, 'f')
    caja(B, F, -W - 0.03, W + 0.03, 3.28, 3.36, -0.33, 0.12, osc, 'fkrltb')
    caja(B, F, -W, W, 2.50, 2.56, -0.02, 0.085, osc, 'frltb')
    caja(B, F, -W + 0.1, W - 0.1, 2.52, 2.86, -0.62, -0.30, (0.75, 0.76, 0.76, 1), 'kbtlr', 'shutter_metal')
    lamina(B, 'puesto_' + nombre, F, 0.0, 2.915, 0.060, rug=0.38)
    filete = (0.62, 0.50, 0.24, 0.4)
    for (a, b, c, d) in ((-1.33, 1.33, 3.20, 3.225), (-1.33, 1.33, 2.605, 2.63), (-1.33, -1.305, 2.63, 3.20), (1.305, 1.33, 2.63, 3.20)):
        caja(B, F, a, b, c, d, 0.05, 0.066, filete, 'frltb')
    for (a, b) in ((-W + 0.10, -1.45), (1.45, W - 0.10)):                   # recuadro pintado a cada lado
        if b - a > 0.5:
            for (p, q, c, d) in ((a, b, 3.17, 3.185), (a, b, 2.645, 2.66), (a, a + 0.015, 2.66, 3.17), (b - 0.015, b, 2.66, 3.17)):
                caja(B, F, p, q, c, d, 0.05, 0.0525, filete, 'f')
    # alicatado del fondo hasta el dintel, con cenefa
    B.poly('glazed', [F.p(-W, 2.25, atras + 0.012), F.p(W, 2.25, atras + 0.012), F.p(W, 2.40, atras + 0.012), F.p(-W, 2.40, atras + 0.012)], (*dibujo, 0.5), 'lm', frame=F)
    caja(B, F, -W, W, 2.40, 2.44, atras, atras + 0.03, osc, 'ftb')
    if mostrador:
        ye = 0.93
        if zocalo:                                                      # azulejo liso y, arriba, una cenefa con dibujo
            B.box_frame('glazed', F, -W + 0.07, W - 0.07, 0.09, 0.74, -FONDO + 0.05, -0.06, (*zocalo, 1.0), 'lm', faces='f')
            B.box_frame('glazed', F, -W + 0.07, W - 0.07, 0.74, ye - 0.04, -FONDO + 0.05, -0.06, (*dibujo, 0.5), 'lm', faces='f')
        else:
            B.box_frame('glazed', F, -W + 0.07, W - 0.07, 0.09, ye - 0.04, -FONDO + 0.05, -0.06, (*dibujo, 0.5), 'lm', faces='f')
        caja(B, F, -W + 0.07, W - 0.07, 0.0, 0.09, -FONDO + 0.05, -0.10, (0.05, 0.05, 0.05, 0.6), 'f')
        caja(B, F, -W + 0.07, W - 0.07, 0.0, ye - 0.04, -FONDO + 0.05, -0.06, (0.62, 0.62, 0.60, 0.4), 'k')
        n = max(3, int(2 * W / 0.75))                                  # puertas de los armarios del lado del tendero
        for i in range(n):
            a = -W + 0.09 + i * (2 * W - 0.18) / n
            b = a + (2 * W - 0.18) / n - 0.02
            for q in (0, 1):
                caja(B, F, a, b, 0.08 + (ye - 0.15) * q / 2, 0.08 + (ye - 0.15) * (q + 1) / 2, -FONDO + 0.035, -FONDO + 0.05, (0.70, 0.70, 0.67, 0.35), 'k')
            caja(B, F, b - 0.06, b - 0.045, 0.45, 0.60, -FONDO + 0.015, -FONDO + 0.035, ACERO, 'k', 'steel')
        if encimera:
            caja(B, F, -W + 0.07, W - 0.07, ye - 0.04, ye, -FONDO, 0.0, encimera[0], 'ktb', encimera[1])
            caja(B, F, -W + 0.07, W - 0.07, ye - 0.04, ye, -FONDO, 0.0, CANTO, 'f')
        else:
            caja(B, F, -W + 0.07, W - 0.07, ye - 0.04, ye, -FONDO, 0.0, MARMOL, 'fkb')
            B.box_frame('glazed', F, -W + 0.07, W - 0.07, ye - 0.04, ye, -FONDO, 0.0, LOSA, 'lm', faces='t')
        col_caja(B, x0, x1, 0.0, ye, ZF - FONDO, ZF)
    # poyo del fondo y dos baldas
    p0, p1 = -W + 2 * W * poyo[0], -W + 2 * W * poyo[1]
    if p1 > p0:
        w1 = atras + POYO
        B.box_frame('glazed', F, p0, p1, 0.0, 0.86, atras, w1 - 0.03, BLANCO, 'lm', faces='frl')
        caja(B, F, p0 - 0.01, p1 + 0.01, 0.86, 0.90, atras, w1, MARMOL, 'f')
        B.box_frame('glazed', F, p0 - 0.01, p1 + 0.01, 0.86, 0.90, atras, w1, LOSA, 'lm', faces='t')
        for y in (1.34, 1.80):
            B.box_frame('wood', F, p0, p1, y, y + 0.03, atras, atras + 0.27, (1.0, 0.86, 0.68, 1), 'lm', faces='ftb', uvframe=Frame(F.p(0.37 * y, 0, 0), F.V, F.U, F.W))
            n = max(2, int((p1 - p0) / 1.7))
            for i in range(n + 1):
                u = p0 + 0.08 + (p1 - p0 - 0.16) * i / n
                tubo(B, F, [(u, y - 0.16, atras + 0.015), (u, y - 0.005, atras + 0.22)], 0.008, (0.05, 0.05, 0.05, 0.5), 4)
        col_caja(B, xc + p0, xc + p1, 0.0, 0.90, ZW, ZW + POYO)
        col_caja(B, xc + p0, xc + p1, 0.90, 1.86, ZW, ZW + 0.27, 'wood')
    col_caja(B, x0, x1, 2.50, 3.36, ZF - 0.62, ZF + 0.1, 'metal')
    return F, W, atras


def pilastra(B, x, cierra=False, color=BLANCO):
    """Pilastra alicatada entre puestos; con `cierra`, tabique hasta el muro con puerta de paso de 1,35 m en el pasillo."""
    F = marco((x, 0.0, ZF))
    B.box_frame('glazed', F, -0.09, 0.09, 0.0, 2.55, -FONDO, 0.02, color, 'lm', faces='fkrl')        # 18 cm: el frente, al mapa de luz
    caja(B, F, -0.12, 0.12, 0.0, 0.14, -FONDO - 0.03, 0.05, (0.30, 0.29, 0.27, 0.6), 'fkrlt')
    col_caja(B, x - 0.09, x + 0.09, 0.0, 2.55, ZF - FONDO, ZF + 0.02)
    if cierra:
        a = -FONDO - PASO
        B.box_frame('glazed', F, -0.09, 0.09, 0.0, 2.55, a - POYO, a, color, 'lm', faces='frl')
        B.box_frame('glazed', F, -0.09, 0.09, 2.12, 2.55, a, -FONDO, color, 'lm', faces='rlb')
        col_caja(B, x - 0.09, x + 0.09, 0.0, 2.55, ZW, ZW + POYO)
        col_caja(B, x - 0.09, x + 0.09, 2.12, 2.55, ZW + POYO, ZF - FONDO)


def fluorescente(B, F, u0, u1, v, w, k=0.20, col=(0.90, 0.96, 1.0)):
    """Regleta de tubo con su carcasa."""
    caja(B, F, u0 - 0.05, u1 + 0.05, v + 0.02, v + 0.075, w - 0.045, w + 0.045, (0.62, 0.62, 0.60, 0.45), 'fkrlt')
    B.tube('emit', [F.p(u0, v, w), F.p(u1, v, w)], 0.014, seg=5, color=(*col, k), mode='nb')


def vitrina(B, F, u0, u1, y=0.93, h=0.38):
    """Vitrina de cristal sobre el mostrador: bandeja y repisa de acero, frente de cristal en dos paños y luz arriba."""
    w0, w1, wt = -FONDO + 0.06, -0.03, -0.44
    caja(B, F, u0, u1, y, y + 0.03, w0, w1, ACERO, 'rlt', 'steel')
    caja(B, F, u0, u1, y, y + 0.03, w0, w1, CANTO, 'f')
    caja(B, F, u0, u1, y + h - 0.025, y + h, w0, wt, ACERO, 'fkrltb', 'steel')
    prof = [(w1, y + 0.03), (w1 - 0.02, y + 0.19), (wt, y + h - 0.012)]
    for (a, b) in zip(prof, prof[1:]):
        B.quad_uv('shopglass', [F.p(u0, a[1], a[0]), F.p(u1, a[1], a[0]), F.p(u1, b[1], b[0]), F.p(u0, b[1], b[0])],
                  [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.12), 'nb')
    for u in (u0 + 0.01, (u0 + u1) / 2, u1 - 0.01):
        tubo(B, F, [(u, p[1], p[0]) for p in prof], 0.009, CROMO, 5)
        tubo(B, F, [(u, y + 0.03, w0 + 0.02), (u, y + h - 0.02, w0 + 0.02)], 0.009, CROMO, 5)
    B.box_frame('emit', F, u0 + 0.06, u1 - 0.06, y + h - 0.034, y + h - 0.026, wt - 0.05, wt - 0.02, (1.0, 0.93, 0.84, 0.10), 'nb', faces='fb')
    x = [F.p(u0, 0, 0)[0], F.p(u1, 0, 0)[0]]
    col_caja(B, min(x), max(x), y, y + h, ZF + w0, ZF + w1, 'glass')


def bandeja(B, F, u, y, w, a, d, col=(0.80, 0.80, 0.77, 0.3), cab=0.0):
    S = sub(F, u, y, w, cab=cab)
    caja(B, S, -a / 2, a / 2, 0.0, 0.012, -d / 2, d / 2, col, 't')
    for s in (-1, 1):
        z0, z1 = sorted((s * d / 2, s * (d / 2 - 0.012)))
        caja(B, S, -a / 2, a / 2, 0.0, 0.03, z0, z1, col, 'fkt')
        x0, x1 = sorted((s * a / 2, s * (a / 2 - 0.012)))
        caja(B, S, x0, x1, 0.0, 0.03, -d / 2, d / 2, col, 'lrt')
    return sub(S, 0, 0.012, 0)


def esfera(B, F, nombre, u, v, w, r, n=12):
    """Celda redonda del atlas (reloj, báscula) recortada en polígono."""
    from .int_comun import AI
    q0, v0, q1, v1 = AI.uv(nombre)
    a = [(math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n)) for k in range(n)]
    B.quad_uv('estancias', [F.p(u + x * r, v + y * r, w) for x, y in a], [(q0 + (q1 - q0) * (0.5 + 0.485 * x), v0 + (v1 - v0) * (0.5 + 0.485 * y)) for x, y in a], (1, 1, 1, 0.12), 'vc')


def bascula(B, F, u, y, w, yaw=0.0, color=(0.55, 0.05, 0.03)):
    """Báscula de mostrador de reloj: cuerpo esmaltado, dos esferas y plato de acero."""
    S = sub(F, u, y, w, yaw=yaw)
    c = (*color, 0.25)
    caja(B, S, -0.19, 0.19, 0.0, 0.05, -0.13, 0.13, (0.10, 0.10, 0.10, 0.4), 'fkrl')
    caja(B, S, -0.18, 0.18, 0.05, 0.12, -0.12, 0.12, c, 'fkrlt')
    caja(B, S, -0.135, 0.135, 0.12, 0.40, -0.05, 0.05, c, 'fkrl')
    cil(B, S, 0, 0.40, -0.05, 0.135, 0.10, c, 12, caras=(True, True), eje=S.W)
    for (T, z) in ((S, 0.055), (sub(S, yaw=math.pi), 0.055)):
        esfera(B, T, 'bascula', 0.0, 0.40, z, 0.118)
    caja(B, S, -0.03, 0.03, 0.53, 0.56, -0.03, 0.03, ACERO, 'fkrl', 'steel')
    caja(B, S, -0.20, 0.20, 0.56, 0.575, -0.15, 0.15, ACERO, 'fkrltb', 'steel')


def balanza(B, F, u, v, w, caida=0.75):
    """Balanza de reloj colgada, con su plato."""
    S = sub(F, u, v, w)
    tubo(B, S, [(0, 0, 0), (0, -0.10, 0)], 0.005, CROMO, 4)
    cil(B, S, 0, -0.24, -0.035, 0.135, 0.07, (0.62, 0.61, 0.56, 0.3), 14, caras=(True, True), eje=S.W)
    esfera(B, S, 'bascula', 0.0, -0.24, 0.037, 0.125)
    y = -caida
    for a in (0.5, 2.6, 4.7):
        tubo(B, S, [(0, -0.37, 0), (math.cos(a) * 0.16, y + 0.05, math.sin(a) * 0.16)], 0.003, CROMO, 3)
    cuerpo(B, [S.p(0, y + h, 0) for h in (-0.02, 0.0, 0.05, 0.052, 0.012)], [0.06, 0.12, 0.17, 0.165, 0.0], 9, ACERO[:3], 0.25, umbra=0.8, mat='steel', eje=S.V, arriba=S.W)


def rollo_papel(B, F, u, y, w, r=0.07, L=0.45, col=(0.46, 0.30, 0.16, 0.85)):
    """Papel de estraza en su portarrollos, con la hoja a medio cortar."""
    for s in (-1, 1):
        caja(B, F, u + s * (L / 2 + 0.02) - 0.01, u + s * (L / 2 + 0.02) + 0.01, y, y + r + 0.05, w - 0.08, w + 0.08, (0.04, 0.04, 0.04, 0.5), 'fkrlt')
    cil(B, F, u - L / 2, y + r + 0.02, w, r, L, col, 9, caras=(True, True), eje=F.U)
    pts = [(-r * 0.2, 2 * r + 0.02), (0.05, r * 1.6), (r + 0.02, 0.03), (r + 0.12, 0.012), (r + 0.17, 0.03)]
    for (a, b) in zip(pts, pts[1:]):
        B.quad_uv('flat', [F.p(u - L / 2 + 0.01, y + b[1], w + b[0]), F.p(u + L / 2 - 0.01, y + b[1], w + b[0]),
                           F.p(u + L / 2 - 0.01, y + a[1], w + a[0]), F.p(u - L / 2 + 0.01, y + a[1], w + a[0])],
                  [(0, 0), (1, 0), (1, 1), (0, 1)], (col[0] * 1.1, col[1] * 1.1, col[2] * 1.1, col[3]), 'vc')


def bolsas(B, F, u, v, w, rng, n=2, col=(0.78, 0.78, 0.76)):
    """Mazo de bolsas de plástico colgado de un gancho."""
    for i in range(n):
        S = sub(F, u + rng.uniform(-0.04, 0.04), v, w + 0.02 * i, yaw=rng.uniform(-0.4, 0.4))
        cuerpo(B, [S.p(0, y, 0) for y in (0.0, -0.08, -0.22, -0.40, -0.42)], [0.012, 0.05, 0.10, 0.12, 0.0], 7,
               lambda t, a, b: mezcla(col, tuple(x * 0.6 for x in col), rng.random()), 0.28, ey=0.35, arriba=S.W, umbra=0.8)


def barra(B, F, u0, u1, v, w):
    """Barra de colgar, con sus tirantes al dintel."""
    tubo(B, F, [(u0, v, w), (u1, v, w)], 0.013, CROMO, 7)
    n = max(2, int((u1 - u0) / 1.6))
    for i in range(n + 1):
        u = u0 + 0.1 + (u1 - u0 - 0.2) * i / n
        tubo(B, F, [(u, v, w), (u, 2.58, w + 0.02)], 0.007, CROMO, 4)


# ------------------------------------------------------------------------------------------ pescadería
def pez(B, F, u, y, w, L, rng, ang=0.0, lomo=(0.07, 0.10, 0.13), panza=(0.66, 0.68, 0.68), alto=0.30, det=True, ladeo=0.0, medio=None):
    """Pescado echado de costado sobre el hielo: lomo oscuro, costado y panza claros, raya de la agalla, cola, aletas y ojo.
    ladeo = cuánto se apoya en el de al lado; medio = color del costado, si no es el de la panza."""
    S = sub(F, u, y, w, yaw=ang, cab=rng.uniform(-0.05, 0.05), lad=ladeo)
    h = L * alto / 2
    ts = (0.0, 0.05, 0.15, 0.245, 0.255, 0.42, 0.62, 0.80, 0.88) if det else (0.0, 0.10, 0.30, 0.62, 0.88)
    rs = (0.0, 0.42, 0.82, 1.0, 0.98, 1.0, 0.76, 0.34, 0.20) if det else (0.0, 0.62, 1.0, 0.80, 0.22)
    com = rng.uniform(-0.05, 0.05) * L
    tono, md = rng.uniform(0.88, 1.10), medio or mezcla(panza, lomo, 0.25)

    def f(t, c, s):                                                        # c: de la panza (-1) al lomo (1)
        q = mezcla(panza, md, min(1.0, max(0.0, (c + 0.75) / 0.5))) if c < -0.05 else mezcla(md, lomo, min(1.0, max(0.0, (c - 0.05) / 0.45)))
        k = tono * rng.uniform(0.94, 1.05)
        if det and 0.40 < t < 0.55 and c < 0.65:                            # agalla: el anillo de delante, en sombra
            q, k = mezcla(q, (0.16, 0.05, 0.05), 0.72 if t < 0.45 else 0.0), k
        return tuple(x * k for x in q)
    cam = [S.p(com * math.sin(math.pi * t), h * 0.25, (0.5 - t) * L) for t in ts]
    cuerpo(B, cam, [h * r for r in rs], 6 if det else 5, f, 0.17, ex=1.0, ey=0.40, arriba=S.V, media=True, umbra=0.72)
    ct, zz = com * math.sin(math.pi * 0.86), (0.5 - 0.86) * L
    lc, lo = (*mezcla(lomo, panza, 0.25), 0.3), (*(x * 0.8 for x in lomo), 0.3)
    P = [S.p(ct, h * 0.32, zz), S.p(ct + h * 0.95, h * 0.2, zz - 0.16 * L), S.p(ct + h * 0.05, h * 0.25, zz - 0.09 * L), S.p(ct - h * 0.95, h * 0.2, zz - 0.16 * L)]
    malla(B, P, [(0, 1, 2), (0, 2, 3)] if v_dot(v_cross(v_sub(P[1], P[0]), v_sub(P[2], P[0])), S.V) > 0 else [(0, 2, 1), (0, 3, 2)], [lc] * 4, False)
    if det:
        sg = 1 if v_dot(v_cross(S.U, S.W), S.V) > 0 else -1
        for pts in (((0.96, 0.14), (1.22, -0.02), (0.80, -0.22)), ((0.10, 0.20), (-0.16, 0.02), (-0.20, 0.17))):      # aleta del lomo y la del pecho
            q = [S.p(ct + h * a, h * (0.10 if a > 0.5 else 0.68), L * b) for a, b in pts]
            n = v_dot(v_cross(v_sub(q[1], q[0]), v_sub(q[2], q[0])), S.V)
            B.poly('flat', q if n > 0 else q[::-1], lo if pts[0][0] > 0.5 else lc, 'vc')
        for (r, yy, c) in ((h * 0.15, 0.545, (0.72, 0.66, 0.40, 0.1)), (h * 0.085, 0.565, (0.01, 0.01, 0.01, 0.05))):
            B.poly('flat', [S.p(h * 0.20 + math.cos(k * 1.0472) * r, h * yy, 0.385 * L - math.sin(k * 1.0472) * r) for k in range(6)], c, 'vc')


def pescaderia(B, F, W, atras, rng):
    # cama de hielo inclinada hacia el cliente: bandeja de acero con borde y superficie rota
    u0, u1, y0, y1, w0, w1 = -W + 0.25, W - 1.15, 0.97, 1.17, -FONDO + 0.07, -0.05
    caja(B, F, u0 - 0.02, u1 + 0.02, 0.93, 1.0, w1, w1 + 0.02, ACERO, 'kt', 'steel')
    caja(B, F, u0 - 0.02, u1 + 0.02, 0.93, 1.0, w1, w1 + 0.02, CANTO, 'f')
    caja(B, F, u0 - 0.02, u1 + 0.02, 0.93, y1 + 0.03, w0 - 0.02, w0, ACERO, 'fkt', 'steel')
    for u in (u0 - 0.02, u1):
        P = [F.p(u, 0.93, w1), F.p(u, 1.0, w1), F.p(u, y1 + 0.03, w0), F.p(u, 0.93, w0)]
        for q in (P, P[::-1]):
            B.poly('steel', q, ACERO, 'vc')
    nu = int(round((u1 - u0) / 0.6))
    paso = (u1 - u0) / nu
    M, N = 3, 4
    hr = PAL.rng_for('hielo')
    alt = {(i, j): hr.uniform(-0.016, 0.030) * (0.4 if j in (0, N) else 1.0) + 0.022 * math.sin(i * 0.9) * math.sin(j * 1.3 + i * 0.35) for i in range(nu * M + 1) for j in range(N + 1)}

    def ph(i, j):
        t = j / N
        return F.p(u0 + i * paso / M, y0 + (y1 - y0) * t + alt[(i, j)] + 0.02 * math.sin(math.pi * t), w1 + (w0 - w1) * t)
    from .int_comun import AI
    ij = [(i, j) for i in range(M + 1) for j in range(N + 1)]
    for c in range(nu):
        uvs = []
        for i, j in ij:
            q0, v0, _, _ = AI.uv('hielo', i / M, j / N, 1, 1)
            uvs.append((q0, v0))
        malla(B, [ph(c * M + i, j) for i, j in ij], [(i * (N + 1) + j, (i + 1) * (N + 1) + j, (i + 1) * (N + 1) + j + 1, i * (N + 1) + j + 1) for i in range(M) for j in range(N)],
              [(*(x * k for x in (0.86, 0.96, 1.0)), 0.25) for k in (0.86 + 5.0 * max(-0.02, min(0.028, alt[(c * M + i, j)])) for i, j in ij)], True, 'estancias', uvs)
    I = sub(F, 0, y0, w1, cab=math.atan2(y1 - y0, w1 - w0))             # marco del plano del hielo (w negativo = hacia atrás)
    Z = lambda t: -t * math.hypot(y1 - y0, w1 - w0)
    y = 0.022
    y = 0.030
    for i in range(17):                                                    # doradas delante y lubinas detrás, en abanico: cada una pisa a la anterior
        pez(B, I, u0 + 0.12 + i * 0.100, y + 0.004 * (i % 2), Z(0.27 + 0.02 * (i % 2)), 0.29, rng, 0.42 + rng.uniform(-0.08, 0.08), (0.055, 0.065, 0.075), (0.66, 0.67, 0.65), 0.38, True, 0.20, (0.40, 0.42, 0.40))
    for i in range(13):
        pez(B, I, u0 + 0.17 + i * 0.128, y + 0.004 * (i % 2), Z(0.72 + 0.02 * (i % 2)), 0.37, rng, -0.34 + rng.uniform(-0.06, 0.06), (0.030, 0.050, 0.070), (0.72, 0.74, 0.74), 0.26, True, -0.18, (0.36, 0.41, 0.45))
    for i in range(5):                                                     # merluzas
        pez(B, I, u0 + 1.90 + i * 0.105, y, Z(0.52), 0.56, rng, 0.14 + rng.uniform(-0.04, 0.04), (0.085, 0.080, 0.080), (0.74, 0.74, 0.72), 0.20, True, 0.15, (0.38, 0.37, 0.36))
    for i in range(16):                                                    # salmonetes
        pez(B, I, u0 + 2.52 + (i % 8) * 0.066, y + 0.004, Z(0.25 + 0.42 * (i // 8)) + rng.uniform(-0.012, 0.012), 0.18, rng, 0.25 + rng.uniform(-0.15, 0.15), (0.40, 0.050, 0.032), (0.76, 0.46, 0.38), 0.27, False, 0.15, (0.62, 0.17, 0.12))
    for i in range(5):                                                     # rodajas de atún y emperador
        c = I.p(u0 + 3.22 + (i % 3) * 0.17, y + 0.01, Z(0.24 + 0.34 * (i // 3)) + rng.uniform(-0.01, 0.01))
        red = (0.42, 0.03, 0.03) if i % 2 else (0.70, 0.45, 0.36)
        cuerpo(B, [c, tuple(c[k] + I.V[k] * 0.022 for k in range(3)), tuple(c[k] + I.V[k] * 0.025 for k in range(3))], [0.078, 0.076, 0.0], 9,
               lambda t, a, b: red if t > 0.9 else (0.10, 0.09, 0.10), 0.22, ey=0.72, umbra=1.0, arriba=I.W)
    for i in range(15):                                                    # gambas
        q = sub(I, u0 + 3.22 + (i % 9) * 0.055, y + 0.004, Z(0.82 + 0.06 * (i // 9)) + rng.uniform(-0.01, 0.01), yaw=rng.uniform(-0.5, 0.5))
        cuerpo(B, [q.p(0.03 * math.cos(a) - 0.015, 0.0, 0.03 * math.sin(a)) for a in (0.0, 1.0, 2.0, 2.9)], [0.004, 0.011, 0.009, 0.0], 4,
               (0.82, 0.32, 0.18), 0.25, media=True, umbra=0.8, arriba=I.V)
    for i in range(6):                                                     # limones partidos
        c = I.p(u0 + 0.25 + i * 0.62 + rng.uniform(-0.05, 0.05), y + 0.012, Z(0.50))
        bola(B, c, 0.028, (0.84, 0.66, 0.08), 7, I.V, ((-0.2, 0.96), (0.35, 0.90), (0.36, 0.0)), (0.88, 0.82, 0.45), 0.3, umbra=0.8)
    for i in range(6):
        precio(B, I, u0 + 0.35 + i * 0.62, 0.02, Z(0.04 if i % 2 else 0.52), rng, palo=0.12)
    # lado libre del mostrador: tajo, cuchillo, báscula y mejillones en su malla
    uL = W - 0.62
    caja(B, F, uL - 0.40, uL + 0.02, 0.93, 0.985, -0.62, -0.16, (0.78, 0.78, 0.74, 0.5), 'fkrlt')
    pez(B, F, uL - 0.19, 0.99, -0.40, 0.42, rng, 1.35, (0.08, 0.10, 0.12), (0.68, 0.69, 0.68), 0.30)
    caja(B, F, uL - 0.30, uL - 0.10, 0.988, 0.992, -0.24, -0.205, CROMO, 'fkrlt', 'steel')
    caja(B, F, uL - 0.42, uL - 0.30, 0.985, 1.005, -0.235, -0.21, (0.03, 0.03, 0.03, 0.5), 'fkrlt')
    bascula(B, F, W - 0.30, 0.93, -0.42, 0.0, (0.66, 0.66, 0.62))
    balanza(B, F, -W + 1.9, 2.50, -0.10, 0.62)
    rollo_papel(B, F, W - 1.0, 0.90, atras + 0.26)
    # fondo: cajas de corcho blanco apiladas, pila con grifo y manguera
    c = (0.80, 0.82, 0.83, 0.75)
    for (u, n, yw) in ((-W + 0.45, 3, 0.03), (-W + 1.05, 2, -0.05), (-W + 1.62, 1, 0.12)):
        for k in range(n):
            S = sub(F, u, 0.90 + k * 0.165, atras + 0.205, yaw=yw + rng.uniform(-0.05, 0.05))
            caja(B, S, -0.27, 0.27, 0.0, 0.12, -0.17, 0.17, c, 'frl')
            caja(B, S, -0.28, 0.28, 0.12, 0.16, -0.18, 0.18, c, 'frltb')
    caja(B, F, 0.15, 0.85, 0.70, 0.902, atras + 0.02, atras + POYO + 0.02, ACERO, 'frl', 'steel')
    caja(B, F, 0.20, 0.80, 0.905, 0.907, atras + 0.06, atras + POYO - 0.03, (0.10, 0.10, 0.11, 0.3), 't', 'steel')
    tubo(B, F, [(0.5, 0.90, atras + 0.05), (0.5, 1.16, atras + 0.05), (0.5, 1.20, atras + 0.10), (0.5, 1.18, atras + 0.17), (0.5, 1.12, atras + 0.18)], 0.011, CROMO, 7)
    mang = [(0.95 + 0.13 * math.cos(a), 1.12 + 0.13 * math.sin(a), atras + 0.03 + 0.006 * a) for a in [k * 0.63 for k in range(22)]]
    tubo(B, F, [(0.62, 1.0, atras + 0.03)] + mang + [(1.12, 0.92, atras + 0.2), (1.16, 0.5, atras + POYO + 0.02), (1.22, 0.02, atras + POYO + 0.12), (1.7, 0.015, atras + POYO + 0.3)],
         0.011, (0.05, 0.20, 0.09, 0.4), 5, 'flat')
    for (u, h) in ((-W + 2.35, 0.0), (-W + 2.75, 0.0)):                    # cubos sobre la balda
        cubo(B, F, u, 1.37, atras + 0.14, 0.12, 0.20, (0.05, 0.16, 0.38, 0.4), 10, asa=False)
    # caja de mejillones y de hielo delante, en el suelo
    S = sub(F, W - 0.55, 0.0, 0.26, yaw=0.08)
    cajon(B, S, 0.52, 0.36, 0.20, plast=(0.06, 0.20, 0.42))
    for i in range(28):
        c = S.p(rng.uniform(-0.22, 0.22), 0.15 + rng.uniform(0, 0.035), rng.uniform(-0.145, 0.145))
        bola(B, c, 0.038, moteado((0.012, 0.014, 0.022), (0.05, 0.05, 0.06), rng), 4, (rng.uniform(-1, 1), 0.7, rng.uniform(-1, 1)), CUPULA_L, None, 0.15, 0.55, umbra=0.5)
    precio(B, S, 0.0, 0.16, 0.10, rng, palo=0.10)
    B.wear.append(dict(t='wet', p=(F.O[0], ZF + 0.55), y=0.0, r=(2.5, 0.7), yaw=0.0, k=0.85, s=7011))
    B.wear.append(dict(t='wet', p=(F.O[0], ZF - 1.45), y=0.0, r=(2.2, 0.55), yaw=0.0, k=0.7, s=7012))


# ------------------------------------------------------------------------------------------ carnicería
def embutido(B, F, u, v, w, L, r, c1, c2, rng, seg=7, comba=0.0, rug=0.6, nudo=True):
    cam = [F.p(u + comba * math.sin(math.pi * t), v - L * t, w) for t in (0.0, 0.05, 0.5, 0.94, 1.0)]
    cuerpo(B, cam, [r * k for k in (0.3, 0.8, 1.0, 0.85, 0.0)], seg, moteado(c1, c2, rng), rug, umbra=0.8)
    if nudo:
        tubo(B, F, [(u, v + 0.06, w), (u, v - 0.01, w)], 0.0025, (0.6, 0.55, 0.42, 0.8), 3, 'flat')


def ristra(B, F, u, v, w, rng, n=4, L=0.13, r=0.019, c1=(0.24, 0.028, 0.012), c2=(0.40, 0.10, 0.05)):
    """Ristra doblada sobre la barra: dos ramales de chorizos atados."""
    for s in (-1, 1):
        y = v - 0.015
        for k in range(n + (s > 0)):
            e = r * rng.uniform(0.9, 1.08)
            cuerpo(B, [F.p(u + s * 0.021 + o, y - L * q, w + s * 0.012) for q, o in ((0.0, 0.0), (0.14, 0.004), (0.86, 0.004), (1.0, 0.0))], [e * 0.3, e, e, e * 0.3], 4, moteado(c1, c2, rng), 0.4, umbra=0.8)
            y -= L * 0.985
    tubo(B, F, [(u - 0.021, v - 0.02, w), (u, v + 0.017, w), (u + 0.021, v - 0.02, w)], 0.003, (0.6, 0.55, 0.42, 0.8), 3, 'flat')


def jamon(B, F, u, v, w, rng, cola=0.0):
    k, t = rng.uniform(0.92, 1.06), rng.uniform(0.85, 1.12)
    c1, c2 = (0.20 * t, 0.080 * t, 0.030 * t), (0.36 * t, 0.19 * t, 0.080 * t)

    def corteza(t, a, b):
        if t > 0.8:
            return (0.075, 0.050, 0.042)
        c = mezcla(c1, c2, 0.7 * rng.random() + (0.3 if b > 0.3 and t < 0.6 else 0.0))
        return tuple(v / 0.60 for v in (mezcla(c, (0.60, 0.55, 0.45), 0.30) if rng.random() > 0.88 else c))
    prof = ((0.0, 0.0), (0.050, 0.008), (0.086, 0.04), (0.108, 0.16), (0.100, 0.30), (0.072, 0.42), (0.040, 0.51), (0.027, 0.58), (0.025, 0.66), (0.030, 0.69), (0.0, 0.76))
    cuerpo(B, [F.p(u + 0.03 * math.sin(h * 3), v - 0.80 + h * k, w) for _, h in prof], [r * k for r, _ in prof], 12, corteza, 1.0, ey=0.72, arriba=F.W, umbra=0.75, mat='plaster')
    tubo(B, F, [(u, v - 0.80 + 0.66 * k, w), (u, v, w)], 0.004, (0.65, 0.60, 0.48, 0.8), 4, 'flat')


def tajada(B, F, u, y, w, a, d, rng, carne=(0.40, 0.040, 0.032), grasa=(0.76, 0.60, 0.50), h=0.02):
    """Filete o chuleta: contorno irregular, magro veteado y ribete de grasa, más ancho por un lado."""
    S = sub(F, u, y, w, yaw=rng.uniform(-0.5, 0.5))
    n = 13
    f0, f1, g0 = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    P, C = [S.p(0.0, h * 1.04, 0.0)], [(*carne, 0.30)]
    for (hh, e, g) in ((1.05, 0.42, 0.0), (1.0, 0.78, 0.0), (0.95, 0.88, 1.0), (0.35, 1.0, 1.0)):
        for i in range(n):
            t = 2 * math.pi * i / n
            q = e * (1.0 + 0.15 * math.sin(2 * t + f1) + 0.09 * math.sin(3 * t + f0) + 0.03 * math.sin(7 * t + a * 90))
            P.append(S.p(a / 2 * q * math.cos(t), h * hh, d / 2 * q * math.sin(t)))
            veta = 0.16 * rng.random() ** 2
            k = 0.88 + 0.12 * math.sin(t + f0) + rng.uniform(-0.05, 0.05)
            C.append((*mezcla(tuple(x * k for x in carne), grasa, max(g * (0.45 + 0.55 * max(0.0, math.sin(t + g0))) * rng.uniform(0.8, 1.0), veta)), 0.30))
    pol = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    pol += [(1 + j * n + i, 1 + j * n + (i + 1) % n, 1 + (j + 1) * n + (i + 1) % n, 1 + (j + 1) * n + i) for j in range(3) for i in range(n)]
    malla(B, P, pol, C)


def perejil(B, F, u, y, w, rng, n=6, r=0.045):
    """Ramito de adorno entre las bandejas."""
    for i in range(n):
        a = i * 2.4 + rng.uniform(-0.4, 0.4)
        S = sub(F, u, y, w, yaw=a)
        k = rng.uniform(0.7, 1.2)
        g = mezcla((0.035, 0.11, 0.015), (0.11, 0.24, 0.04), rng.random())
        P = [S.p(0, 0.0, 0.0), S.p(-0.016 * k, 0.022 * k, r * 0.6 * k), S.p(0.016 * k, 0.022 * k, r * 0.6 * k), S.p(0.0, 0.016 * k, r * k)]
        malla(B, P, [(0, 1, 2), (2, 1, 3)], [(*(x * q for x in g), 0.6) for q in (0.5, 0.9, 1.0, 1.2)])
        malla(B, P, [(0, 2, 1), (2, 3, 1)], [(*(x * q for x in g), 0.6) for q in (0.4, 0.7, 0.8, 1.0)])


def costillar(B, F, u, v, w, rng, a=0.23, h=0.44):
    """Costillar colgado del gancho: tabla combada con las costillas marcadas por las dos caras y la falda de magro por un canto."""
    n, m = 9, 6
    rojo, blan, magro = (0.33, 0.034, 0.028), (0.62, 0.45, 0.36), (0.42, 0.06, 0.045)
    S = sub(F, u, v, w, yaw=rng.uniform(-0.5, 0.5))
    f0, f1 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    borde = [[1.0 + 0.05 * math.sin(i * 0.9 + f) + rng.uniform(-0.03, 0.03) for i in range(2 * n + 1)] for f in (f0, f1)]
    for sg in (1, -1):
        P, K = [], []
        for i in range(2 * n + 1):
            t = i / (2 * n)
            for j in range(m + 1):
                s = j / m * 2 - 1
                an = a / 2 * (0.60 + 0.40 * min(1.0, t * 2.2)) * (1.0 - 0.30 * max(0.0, t - 0.75) * 4 * (s < 0)) * borde[s > 0][i]
                d = 0.012 * s * abs(s)                                       # las costillas caen en diagonal
                P.append(S.p(s * an, -0.03 - h * t - d - 0.02 * t * s, sg * (0.013 + (0.006 if i % 2 else 0.0)) * (1 - 0.75 * s * s) + 0.04 * s * s))
                hueso = (0.62 if i % 2 else 0.05) * max(0.0, 1.0 - (abs(s + 0.15) / 0.95) ** 3)
                c = mezcla(mezcla(rojo, blan, hueso * rng.uniform(0.75, 1.1)), magro if s > 0.5 else blan, 0.55 if s > 0.5 else 0.10 + 0.35 * (abs(s) > 0.9))
                k = rng.uniform(0.82, 1.08)
                K.append((*(x * k for x in c), 0.30))
        q = [(i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1) for i in range(2 * n) for j in range(m)]
        malla(B, P, q if sg > 0 else [p[::-1] for p in q], K)
    tubo(B, F, [(u, v + 0.02, w), (u + 0.02, v - 0.02, w + 0.02), (u, v - 0.05, w + 0.01)], 0.005, CROMO, 4)


def pollo(B, F, u, y, w, rng, ang=0.0):
    S = sub(F, u, y, w, yaw=ang)
    p = moteado((0.76, 0.56, 0.36), (0.80, 0.64, 0.46), rng)
    cuerpo(B, [S.p(0, 0.055, z) for z in (0.13, 0.09, 0.0, -0.08, -0.12)], [0.0, 0.06, 0.088, 0.065, 0.0], 8, p, 0.35, ey=0.80, media=False, umbra=0.5)
    for s in (-1, 1):
        cuerpo(B, [S.p(s * 0.05, 0.05, 0.03), S.p(s * 0.065, 0.075, 0.08), S.p(s * 0.045, 0.085, 0.13), S.p(s * 0.03, 0.08, 0.17)], [0.0, 0.034, 0.018, 0.011], 5, p, 0.35, umbra=0.6)


def carniceria(B, F, W, atras, rng):
    u0, u1 = -W + 0.12, W - 1.45
    vitrina(B, F, u0, u1)
    y = 0.96
    B.quad_uv('flat', [F.p(u0 + 0.02, y + 0.002, -0.05), F.p(u1 - 0.02, y + 0.002, -0.05), F.p(u1 - 0.02, y + 0.002, -0.72), F.p(u0 + 0.02, y + 0.002, -0.72)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], (0.72, 0.73, 0.70, 0.35), 'vc')
    n = 7
    a = (u1 - u0 - 0.08) / n
    for i in range(n):
        S = bandeja(B, F, u0 + 0.04 + a * (i + 0.5), y + 0.032, -0.36, a - 0.03, 0.56, cab=0.10)
        aw = a - 0.10
        if i in (0, 3, 6):                                                 # filetes y chuletas en escamas
            for j in range(10):
                k, q = rng.uniform(0.80, 1.22), 4 - j // 2
                tajada(B, sub(S, -aw / 2 + 0.09 + (j % 2) * (aw - 0.18) + rng.uniform(-0.02, 0.02), 0.022 + 0.005 * (j % 2), -0.225 + 0.096 * q + rng.uniform(-0.010, 0.010), cab=0.17 + rng.uniform(-0.03, 0.03)), 0.0, 0.0, 0.0,
                       0.225 * k, 0.185 * k, rng, {0: (0.56, 0.20, 0.15), 3: (0.34, 0.030, 0.026), 6: (0.44, 0.055, 0.042)}[i], h=0.018 if i else 0.024)
        elif i == 1:                                                       # picadillo
            grano(B, sub(S, -0.02, 0, 0.09), 0.15, 0.09, (0.42, 0.020, 0.018), (0.52, 0.07, 0.05), rng, 14, fino=11.0)
            grano(B, sub(S, 0.03, 0, -0.15), 0.12, 0.07, (0.48, 0.055, 0.045), (0.56, 0.13, 0.10), rng, 14, fino=11.0)
        elif i == 2:                                                       # longaniza en espiral
            cam = [S.p(math.cos(t) * (0.016 + 0.0053 * t), 0.018 + 0.002 * math.sin(3.1 * t), 0.03 + math.sin(t) * (0.016 + 0.0053 * t)) for t in [k * 0.40 for k in range(49)]]
            cuerpo(B, cam, [0.0] + [0.0165] * 47 + [0.0], 6, moteado((0.52, 0.12, 0.07), (0.66, 0.30, 0.22), rng), 0.28, media=True, umbra=0.6)
        elif i == 4:
            pollo(B, S, -0.07, 0.0, 0.08, rng, 0.2)
            pollo(B, S, 0.08, 0.0, -0.12, rng, -0.25)
        else:                                                              # morcillas y chorizo fresco
            for j in range(11):
                c = ((0.035, 0.012, 0.012), (0.08, 0.03, 0.03)) if j < 6 else ((0.42, 0.05, 0.02), (0.56, 0.14, 0.06))
                z = 0.21 - 0.04 * j
                cuerpo(B, [S.p(x * aw, 0.018, z + rng.uniform(-0.005, 0.005)) for x in (-0.42, -0.37, 0.0, 0.37, 0.42)], [0.0, 0.016, 0.018, 0.016, 0.0], 6, moteado(*c, rng), 0.25, media=True, umbra=0.6)
        precio(B, S, rng.uniform(-0.08, 0.08), 0.03, 0.25, rng, s=0.09, palo=0.05)
        for z in (0.24, 0.0, -0.22):                                       # perejil entre bandeja y bandeja
            perejil(B, S, -a / 2 + 0.012, 0.012, z + rng.uniform(-0.04, 0.04), rng)
    # tajo, cuchillas, báscula y papel en la parte libre
    ut = W - 1.02
    caja(B, F, ut - 0.30, ut + 0.28, 0.93, 1.03, -0.70, -0.14, (1.7, 1.35, 0.95, 1), 'fkrlt', 'wood')
    tajada(B, F, ut - 0.08, 1.03, -0.36, 0.30, 0.20, rng, h=0.05)
    caja(B, F, ut + 0.06, ut + 0.16, 1.032, 1.036, -0.46, -0.26, CROMO, 'fkrlt', 'steel')
    caja(B, F, ut + 0.095, ut + 0.125, 1.030, 1.050, -0.26, -0.13, (0.10, 0.05, 0.025, 0.5), 'fkrlt')
    bascula(B, F, W - 0.42, 0.93, -0.40, 0.0)
    # barra con ganchos: ristras, salchichones, jamones y un costillar
    barra(B, F, -W + 0.25, W - 0.25, 2.30, -0.42)
    u = -W + 0.48
    for t in 'rsjrscrsjsrsjrsr':
        if t == 'r':
            ristra(B, F, u, 2.30, -0.42, rng, rng.choice([2, 2, 3]))
            u += 0.17
        elif t == 's':
            embutido(B, F, u, 2.22, -0.42 + rng.uniform(-0.03, 0.03), rng.uniform(0.36, 0.48), 0.030, (0.50, 0.38, 0.32), (0.34, 0.16, 0.12), rng, 6, rng.uniform(-0.02, 0.02), 0.85)
            u += 0.145
        elif t == 'j':
            jamon(B, F, u + 0.10, 2.30, -0.44, rng)
            u += 0.36
        elif t == 'c':
            costillar(B, F, u + 0.10, 2.27, -0.42, rng)
            u += 0.38
        if u > W - 0.4:
            break
    # fondo: cortafiambres, garrafas, tabla y botes de especias
    S = sub(F, -W + 0.75, 0.90, atras + 0.22, yaw=0.15)
    caja(B, S, -0.24, 0.24, 0.0, 0.08, -0.16, 0.14, (0.55, 0.56, 0.57, 0.28), 'frltk')
    cil(B, S, 0.04, 0.20, 0.0, 0.15, 0.015, CROMO, 16, mat='steel', caras=(True, True), eje=S.W)
    caja(B, S, -0.05, 0.13, 0.08, 0.28, -0.12, -0.01, (0.55, 0.56, 0.57, 0.28), 'frltk')
    caja(B, S, -0.24, -0.02, 0.13, 0.15, -0.02, 0.15, ACERO, 'frltb', 'steel')
    estante(B, F, -W + 0.2, W - 0.2, atras, 1.37, 1.83, rng, ('garrafa', 'bote', 'lata'))
    S = sub(F, W - 1.0, 0.90, atras + 0.2)
    caja(B, S, -0.3, 0.3, 0.0, 0.035, -0.17, 0.15, (1.5, 1.2, 0.9, 1), 'frlt', 'wood')
    cuerpo(B, [S.p(x, 0.075, 0.0) for x in (-0.22, -0.18, 0.0, 0.16, 0.20)], [0.0, 0.05, 0.062, 0.05, 0.0], 9, moteado((0.62, 0.30, 0.24), (0.72, 0.42, 0.34), rng), 0.35, ey=0.72, umbra=0.6)
    delantal(B, F, W - 0.35, 1.72, atras + 0.03, rng)


def estante(B, F, u0, u1, atras, y1, y2, rng, clases):
    """Baldas del fondo: botes de cristal con tapa, latas y garrafas en grupos (lo impreso, del atlas)."""
    for y in (y1, y2):
        u = u0 + rng.uniform(0.05, 0.3)
        while u < u1 - 0.35:
            t = rng.choice(clases)
            if t == 'bote':
                col = rng.choice([(0.24, 0.25, 0.05), (0.50, 0.06, 0.03), (0.66, 0.42, 0.10), (0.05, 0.03, 0.03), (0.62, 0.55, 0.38), (0.22, 0.09, 0.03)])
                tapa = rng.choice([(0.55, 0.42, 0.12, 0.25), (0.65, 0.65, 0.63, 0.25), (0.45, 0.04, 0.03, 0.3)])
                for _ in range(rng.randint(2, 3)):
                    if u > u1 - 0.12:
                        break
                    r = 0.05
                    cil(B, F, u + r, y, atras + 0.13, r, 0.135, (*mezcla(col, (0.4, 0.4, 0.35), 0.15 * rng.random()), 0.08), 10, caras=(False, False))
                    cil(B, F, u + r, y + 0.135, atras + 0.13, r * 0.93, 0.022, tapa, 10)
                    u += 2 * r + rng.uniform(0.004, 0.02)
            elif t == 'lata':
                a = min(0.9, u1 - u - 0.05)
                if a > 0.35:
                    IC.fila_latas(B, F, rng.choice(['latas_a', 'latas_b', 'botes']), u, u + a, y, atras + 0.13, PAL.rng_for('estante', round(F.O[0], 1), round(u, 2), y))
                u += a
            else:
                S = sub(F, u + 0.09, y, atras + 0.13)
                caja(B, S, -0.075, 0.075, 0.0, 0.20, -0.055, 0.055, (0.70, 0.70, 0.62, 0.3), 'frl')
                lamina(B, 'garrafa', S, 0.0, 0.10, 0.057, 0.15, 0.20, rug=0.25)
                cil(B, S, 0.03, 0.20, 0, 0.022, 0.045, (0.55, 0.05, 0.03, 0.4), 7)
                u += 0.20
            u += rng.uniform(0.18, 0.62)


def delantal(B, F, u, v, w, rng, col=(0.62, 0.62, 0.60)):
    """Delantal colgado de su percha, con pliegues."""
    n = 6
    P, C = [], []
    for j, (y, a) in enumerate(((0.0, 0.05), (-0.22, 0.16), (-0.75, 0.21))):
        for i in range(n + 1):
            s = i / n * 2 - 1
            P.append(F.p(u + s * a, v + y - 0.03 * abs(s) * (j == 2), w + 0.03 + 0.022 * math.sin(i * 2.1 + j) * (0.4 + 0.6 * j / 2)))
            k = 0.78 + 0.22 * math.sin(i * 2.1 + j)
            C.append((col[0] * k, col[1] * k, col[2] * k, 0.9))
    malla(B, P, [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for j in range(2) for i in range(n)], C)
    tubo(B, F, [(u, v + 0.02, w), (u, v + 0.02, w + 0.05)], 0.008, CROMO, 5)


# ------------------------------------------------------------------------------------------ quesos y embutidos
def queso(B, F, u, y, w, r, h, corteza, pasta, rng, corte=0.0, yaw=0.0, tapa=True, lejos=False):
    """Rueda de queso; `corte` = ángulo que le falta (se ve la pasta en las dos caras del corte); tapa=False si lleva otra encima; lejos = menos lados."""
    S = sub(F, u, y, w, yaw=yaw)
    n, tapa = 11 if lejos else 20, tapa or not lejos                       # de cerca, siempre con tapa: la de abajo asoma por el borde
    full = 2 * math.pi - corte
    m = n if corte == 0 else n + 1
    P, C = [], []
    for (hh, rr, k) in (((0.0, 0.98, 0.6), (0.86 * h, 1.0, 1.0), (h, 0.95, 1.0)) if tapa and not lejos else ((0.0, 0.98, 0.6), (h, 1.0, 1.0))):
        for i in range(m):
            t = corte / 2 + full * i / n
            P.append(S.p(rr * r * math.sin(t), hh, rr * r * math.cos(t)))
            q = k * rng.uniform(0.85, 1.08)
            C.append((corteza[0] * q, corteza[1] * q, corteza[2] * q, 0.6))
    z = 2 if tapa and not lejos else 1
    pol = [(j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i) for j in range(z) for i in range(n)]
    if tapa:
        P.append(S.p(0.0, h, 0.0))
        C.append((*corteza, 0.6))
        pol += [(z * m + i, z * m + (i + 1) % m, len(P) - 1) for i in range(n)]
    malla(B, P, pol, C)
    if corte:
        for i in (0, n):
            t = corte / 2 + full * i / n
            q = [S.p(0, 0, 0), S.p(r * 0.98 * math.sin(t), 0, r * 0.98 * math.cos(t)), S.p(r * 0.98 * math.sin(t), h, r * 0.98 * math.cos(t)), S.p(0, h, 0)]
            B.poly('flat', q[::-1] if i else q, (*pasta, 0.42), 'vc')


CORTEZAS = [((0.42, 0.24, 0.06), (0.78, 0.63, 0.36)), ((0.060, 0.045, 0.035), (0.80, 0.70, 0.48)), ((0.66, 0.40, 0.06), (0.82, 0.60, 0.18)),
            ((0.55, 0.42, 0.24), (0.82, 0.76, 0.58)), ((0.34, 0.09, 0.035), (0.80, 0.68, 0.42)), ((0.74, 0.70, 0.60), (0.84, 0.82, 0.74))]


def quesos(B, F, W, atras, rng):
    vitrina(B, F, -W + 0.12, 0.05)
    y = 0.965
    lam_papel(B, F, -W + 0.16, 0.0, y - 0.003, -0.70, -0.06)
    u = -W + 0.36
    k = 0
    while u < -0.15:                                                       # vitrina: quesos partidos y cuñas
        c, p = CORTEZAS[k % 6]
        r = rng.choice([0.10, 0.12, 0.13])
        queso(B, F, u, y, -0.30, r, rng.uniform(0.07, 0.10), c, p, rng, rng.choice([0.9, 1.4, 2.2]), rng.uniform(-0.5, 0.5))
        queso(B, F, u + 0.05, y, -0.58, 0.10, 0.07, *CORTEZAS[(k * 5 + 2) % 6], rng, rng.choice([0.0, 4.7, 5.0]), rng.uniform(-0.8, 0.8) + math.pi * 0)
        precio(B, F, u - 0.02, y, -0.10, rng, s=0.085, palo=0.03)
        u += 0.31
        k += 1
    # torres de ruedas y tabla en el lado abierto
    for (uu, w, rr, pila) in ((0.42, -0.42, 0.15, (0, 0, 0)), (0.82, -0.52, 0.16, (1, 1)), (0.80, -0.20, 0.10, (5, 5)), (1.22, -0.46, 0.14, (2, 2, 4))):
        yy = 0.93
        for i, q in enumerate(pila):
            h = rng.uniform(0.085, 0.10)
            queso(B, F, uu + rng.uniform(-0.01, 0.01), yy, w + rng.uniform(-0.01, 0.01), rr, h, *CORTEZAS[q], rng, 0.0, rng.uniform(0, 6), i == len(pila) - 1)
            yy += h + 0.002
    precio(B, F, 0.45, 0.93, -0.18, rng, palo=0.05)
    precio(B, F, 1.20, 0.93, -0.22, rng, palo=0.05)
    S = sub(F, 1.72, 0.93, -0.36, yaw=0.2)
    caja(B, S, -0.21, 0.21, 0.0, 0.025, -0.14, 0.14, (1.6, 1.25, 0.85, 1), 'frltk', 'wood')
    queso(B, S, -0.04, 0.025, 0.0, 0.11, 0.075, *CORTEZAS[1], rng, 2.6, 0.4)
    caja(B, S, 0.08, 0.20, 0.026, 0.029, 0.02, 0.045, CROMO, 'frltk', 'steel')
    bascula(B, F, W - 0.36, 0.93, -0.42, 0.0, (0.10, 0.16, 0.30))
    # barra: ristras, salchichones y quesos de pera
    barra(B, F, -W + 0.25, W - 0.25, 2.30, -0.42)
    u = -W + 0.5
    for t in 'pprsspprsspsrpps':
        if t == 'p':
            cc = rng.choice([(0.72, 0.52, 0.20), (0.62, 0.38, 0.10)])
            L = 0.20
            cuerpo(B, [F.p(u, 2.20 - L * h, -0.42) for h in (0.0, 0.14, 0.32, 0.66, 0.90, 1.0)], [0.012, 0.036, 0.02, 0.062, 0.046, 0.0], 8, moteado(cc, tuple(x * 0.8 for x in cc), rng), 0.4, umbra=0.8)
            tubo(B, F, [(u, 2.32, -0.42), (u, 2.19, -0.42)], 0.003, (0.6, 0.55, 0.42, 0.8), 3, 'flat')
            u += 0.16
        elif t == 'r':
            ristra(B, F, u, 2.30, -0.42, rng, 2)
            u += 0.16
        else:
            embutido(B, F, u, 2.22, -0.42, rng.uniform(0.34, 0.46), 0.032, (0.55, 0.44, 0.38), (0.36, 0.18, 0.14), rng, 6, rng.uniform(-0.02, 0.02), 0.85)
            u += 0.14
        if u > W - 0.4:
            break
    # fondo: baldas llenas de ruedas curándose
    for yb in (0.90, 1.37, 1.83):
        u = -W + 0.30
        while u < W - 0.35:
            q = rng.choice((0, 1, 1, 2, 3, 4))
            r = 0.135 if yb > 1 else 0.165
            n = rng.choice((1, 2, 2, 3)) if yb < 1.3 else rng.choice((1, 1, 2))
            for j in range(n):
                queso(B, F, u + rng.uniform(-0.01, 0.01), yb + j * 0.092, atras + r + 0.015, r, 0.09, *CORTEZAS[q], rng, 0.0, rng.uniform(0, 6), j == n - 1 and yb < 1.6, True)
            u += 2 * r + rng.uniform(0.03, 0.42)
    rollo_papel(B, F, W - 0.85, 0.93, -0.60)


def lam_papel(B, F, u0, u1, y, w0, w1):
    """Papel de cuadros de forro: celdas de 40 cm."""
    n = max(1, int(round((u1 - u0) / 0.4)))
    a = (u1 - u0) / n
    for i in range(n):
        S = sub(F, u0 + a * (i + 0.5), y, (w0 + w1) / 2, cab=-math.pi / 2)
        lamina(B, 'papel_cuadros', S, 0.0, 0.0, 0.0, a, abs(w1 - w0), rug=0.7, parte=(0, 0, 1, 1))


# ------------------------------------------------------------------------------------------ encurtidos
def encurtidos(B, F, W, atras, rng):
    clases = ('aceituna_v', 'aceituna_n', 'pepinillo', 'altramuz', 'aceituna_a', 'cebolleta', 'guindilla', 'aceituna_v')
    for k, t in enumerate(clases):
        i, j = k % 4, k // 4
        u = -W + 0.36 + i * 0.50
        S = sub(F, u, 0.93 + 0.10 * j, -0.17 - 0.36 * j)
        r, h = 0.17, 0.17
        cil(B, S, 0, 0, 0, r * 0.86, h, (0.74, 0.74, 0.70, 0.35) if (i + j) % 2 else (0.05, 0.10, 0.26, 0.4), 20, r, caras=(False, False), dentro=True)
        cil(B, S, 0, h - 0.016, 0, r * 1.03, 0.016, (0.78, 0.78, 0.74, 0.4) if (i + j) % 2 else (0.07, 0.13, 0.33, 0.4), 20, caras=(False, False))
        B.poly('flat', [S.p(math.sin(q * 0.31416) * r * 0.97, h - 0.034, math.cos(q * 0.31416) * r * 0.97) for q in range(20)], (0.10, 0.11, 0.025, 0.06), 'vc')
        n = 20 if j else 27
        for q in range(n):                                                 # superficie: piezas en espiral de girasol
            a, d = q * 2.4, math.sqrt((q + 0.5) / n) * r * 0.86
            c = S.p(math.cos(a) * d, h - 0.030 + rng.uniform(0, 0.012) + 0.018 * (1 - d / r), math.sin(a) * d)
            if t in ('pepinillo', 'guindilla'):
                if q >= 15:
                    break
                d = math.sqrt((q + 0.5) / 15) * r * 0.72
                yw = rng.uniform(0, 3.14)
                q0 = S.p(math.cos(a) * d, h - 0.022 + 0.015 * rng.random(), math.sin(a) * d)
                cc = ((0.12, 0.20, 0.03), (0.24, 0.30, 0.06), 0.0125) if t == 'pepinillo' else ((0.46, 0.50, 0.08), (0.62, 0.58, 0.14), 0.009)
                cuerpo(B, [tuple(q0[m] + v * (S.U[m] * math.cos(yw) + S.W[m] * math.sin(yw)) for m in range(3)) for v in (-0.034, -0.02, 0.02, 0.034)],
                       [0.0, cc[2], cc[2], 0.0], 4, moteado(cc[0], cc[1], rng), 0.15, umbra=0.5, media=True)
                continue
            tt = t if t != 'aceituna_a' else rng.choice(('aceituna_v', 'aceituna_v', 'aceituna_n'))
            R, c1, c2, _, rug, ach = FRUTAS[tt]
            bola(B, c, R * 1.55, mezcla(c1, c2, rng.random()), 5 if j else 6, (rng.uniform(-1, 1), 0.5, rng.uniform(-1, 1)), CUPULA_L, None, rug, ach, umbra=0.45)
        precio(B, S, 0.02, h - 0.02, r * 0.85, rng, s=0.09, palo=0.05)
        if k in (1, 6):                                                    # cazo
            tubo(B, S, [(0.02, h - 0.02, 0.0), (0.08, h + 0.16, -0.05)], 0.004, CROMO, 4)
    bascula(B, F, W - 0.33, 0.93, -0.40, 0.0, (0.05, 0.22, 0.10))
    bolsas(B, F, W - 0.75, 2.45, -0.22, rng)
    estante(B, F, -W + 0.12, W - 0.12, atras, 0.90, 1.37, rng, ('bote', 'bote', 'garrafa', 'bote'))
    estante(B, F, -W + 0.12, W - 0.12, atras, 1.83, 1.83, rng, ('lata', 'bote'))
    # bidones azules y un barril delante, en el suelo
    for (u, w, c) in ((-W + 0.30, 0.30, (0.03, 0.12, 0.34)), (-W + 0.92, 0.27, (0.03, 0.12, 0.34))):
        S = sub(F, u, 0.0, w)
        cuerpo(B, [S.p(0, y, 0) for y in (0.0, 0.29, 0.33, 0.37, 0.60)], [0.205, 0.222, 0.236, 0.222, 0.20], 18, c, 0.45, umbra=0.6)
        if u < -W + 0.5:
            cil(B, S, 0, 0.56, 0, 0.225, 0.05, (0.02, 0.02, 0.02, 0.4), 18)
        else:
            B.poly('flat', [S.p(math.sin(q * 0.349066) * 0.199, 0.55, math.cos(q * 0.349066) * 0.199) for q in range(18)], (0.10, 0.11, 0.025, 0.06), 'vc')
            for q in range(20):
                a, d = q * 2.4, math.sqrt((q + 0.5) / 20) * 0.165
                bola(B, S.p(math.cos(a) * d, 0.555 + rng.uniform(0, 0.012), math.sin(a) * d), 0.024, mezcla((0.03, 0.02, 0.02), (0.20, 0.09, 0.07), rng.random()), 5,
                     (rng.uniform(-1, 1), 0.5, rng.uniform(-1, 1)), CUPULA_L, None, 0.15, 1.2)
            precio(B, S, 0.0, 0.56, 0.17, rng, palo=0.08)
    x = F.O[0]
    col_caja(B, x - W + 0.08, x - W + 1.14, 0.0, 0.58, ZF, ZF + 0.50, 'plastic', True)


# ------------------------------------------------------------------------------------------ frutería
def fruteria(B, F, W, atras, rng):
    """Sin mostrador: bancada escalonada con dos filas de cajas inclinadas y repisa de despacho detrás."""
    x = F.O[0]
    u0, u1 = -W + 0.12, W - 0.12
    verde = (0.05, 0.16, 0.06, 0.6)
    B.box_frame('glazed', F, u0, u1, 0.0, 0.42, -FONDO, 0.22, (0.10, 0.30, 0.13, 0.5), 'lm', faces='frl')
    for (y, w1, w0) in ((0.42, 0.22, -0.24), (0.74, -0.24, -0.60)):         # peldaños de la bancada
        caja(B, F, u0, u1, y - 0.06, y, w0, w1, (1.0, 0.85, 0.65, 1), 'ftrl', 'wood')
    caja(B, F, u0, u1, 0.42, 0.68, -0.60, -0.24, verde, 'f')
    caja(B, F, u0, u1, 0.74, 1.04, -FONDO, -0.60, verde, 'fkrl')
    caja(B, F, u0, u1, 0.0, 0.74, -FONDO, -FONDO + 0.01, verde, 'k')
    caja(B, F, u0 - 0.01, u1 + 0.01, 1.04, 1.08, -FONDO - 0.02, -0.56, (1.4, 1.2, 0.95, 1), 'fkrltb', 'wood')
    col_caja(B, x + u0, x + u1, 0.0, 0.62, ZF - FONDO, ZF + 0.22, 'wood')
    col_caja(B, x + u0, x + u1, 0.62, 1.08, ZF - FONDO, ZF - 0.22, 'wood')
    filas = (('naranja', 'berenjena', 'tomate', 'calabacin', 'limon', 'pim', 'manzana_v', 'melon'),
             ('lechuga', 'patata', 'calabaza', 'zanahoria', 'col', 'cebolla', 'pepino', 'manzana_r'))
    n = 8
    a = (u1 - u0) / n
    for j, fila in enumerate(filas):
        for i, t in enumerate(fila):
            pl = {(0, 2): (0.07, 0.22, 0.09), (1, 1): (0.05, 0.05, 0.05), (1, 5): (0.07, 0.22, 0.09), (0, 6): (0.05, 0.05, 0.05)}.get((j, i))
            S = sub(F, u0 + a * (i + 0.5), (0.47, 0.80)[j], (0.015, -0.41)[j], yaw=rng.uniform(-0.03, 0.03), cab=0.42)
            w, d, h = a - 0.03, 0.40, 0.14
            cajon(B, S, w, d, h, TABLA, pl)
            wi, di = w - 0.04, d - 0.03
            if t in FRUTAS:
                monton(B, S, wi, di, h - 0.045, t, rng, 0.035, 8, CUPULA, k=1.10)
            elif t == 'melon':
                for q in range(5):
                    sandia(B, S, (-0.16, 0.13, 0.0, -0.13, 0.15)[q], (h - 0.02, h - 0.03, h + 0.05, h - 0.03, h - 0.01)[q], (0.10, 0.10, 0.0, -0.10, -0.10)[q], rng, True)
            elif t == 'calabaza':
                for q in range(5):
                    calabaza(B, S.p((-0.19, 0.0, 0.19, -0.10, 0.10)[q], h - 0.005, (-0.08, -0.09, -0.07, 0.09, 0.08)[q]), rng.uniform(0.088, 0.108), rng)
            elif t in ('lechuga', 'col'):
                for q in range(6):
                    c = S.p((q % 3 - 1) * wi * 0.33, h - 0.01, (q // 3 - 0.5) * di * 0.5)
                    if t == 'lechuga':
                        hoja(B, c, 0.088, rng)
                    elif q in (1, 4):
                        hoja(B, c, 0.090, rng, (0.20, 0.03, 0.10), (0.42, 0.12, 0.24), 2)      # lombarda
                    else:
                        hoja(B, c, 0.090, rng, (0.17, 0.29, 0.08), (0.55, 0.64, 0.36), 2)
            else:
                caja_larga(B, S, wi, di, h, t, rng)
            precio(B, S, rng.uniform(-0.1, 0.1), h - 0.03, -d / 2 + 0.04, rng, palo=0.13)
    # sandías y melones en el suelo, delante, a un lado; saco de patatas al otro
    S = sub(F, W - 0.62, 0.0, 0.50, yaw=-0.1)
    cajon(B, S, 0.84, 0.46, 0.26, TABLA)
    for (u, y, w, t) in ((-0.24, 0.17, 0.06, 's'), (0.06, 0.18, -0.07, 's'), (0.29, 0.16, 0.06, 's'), (-0.09, 0.30, 0.05, 's'), (0.18, 0.30, 0.03, 'm'), (-0.28, 0.27, -0.09, 'm')):
        sandia(B, S, u, y, w, rng, t == 'm')
    col_caja(B, x + W - 1.06, x + W - 0.18, 0.0, 0.40, ZF + 0.22, ZF + 0.75, 'wood')
    B1 = saco(B, F, -W + 0.34, 0.46, 0.20, 0.52, (0.42, 0.30, 0.17), rng, 'saco_patatas')
    monton(B, B1, 0.30, 0.28, 0.0, 'patata', rng, 0.05, k=1.15)
    col_caja(B, x - W + 0.14, x - W + 0.54, 0.0, 0.55, ZF + 0.22, ZF + 0.66, 'wood')
    # colgados: racimos de plátanos, ristras de ajos y de ñoras, bolsas y balanza
    barra(B, F, -W + 0.25, W - 0.25, 2.28, -0.42)
    for (u, t) in ((-W + 0.6, 'a'), (-W + 0.82, 'a'), (-W + 1.45, 'p'), (-W + 2.2, 'n'), (W - 1.75, 'a'), (W - 1.35, 'p')):
        if t == 'p':
            platanos(B, F, u, 2.16, -0.42, rng)
        else:
            tubo(B, F, [(u, 2.29, -0.42), (u, 1.62, -0.42)], 0.008, (0.55, 0.46, 0.28, 0.9), 4, 'flat')
            for q in range(12 if t == 'a' else 16):
                an = q * 2.1
                r = 0.026 if t == 'a' else 0.019
                e = r * 0.80
                c = F.p(u + math.cos(an) * e, 2.18 - q * (0.042 if t == 'a' else 0.032), -0.42 + math.sin(an) * e)
                c1, c2 = ((0.74, 0.70, 0.62), (0.70, 0.58, 0.56)) if t == 'a' else ((0.22, 0.012, 0.010), (0.34, 0.03, 0.015))
                bola(B, c, r, moteado(c1, c2, rng), 6, (math.cos(an), 0.55, math.sin(an)), ENTERA, (0.55, 0.47, 0.32) if t == 'a' else None, 0.55 if t == 'a' else 0.3, 1.12 if t == 'a' else 1.0, umbra=0.7)
    balanza(B, F, W - 0.62, 2.45, -0.30, 0.72)
    bolsas(B, F, 0.45, 2.28, -0.42, rng)
    bascula(B, F, 0.35, 1.08, -0.69, math.pi, (0.55, 0.05, 0.03))
    # fondo: cajas apiladas y manojos
    for (u, nn) in ((-W + 0.5, 3), (-W + 1.1, 2), (W - 0.6, 2)):
        for k in range(nn):
            S = sub(F, u + rng.uniform(-0.02, 0.02), 0.90 + 0.155 * k if u < 0 else 0.90 + 0.155 * k, atras + 0.20, yaw=rng.uniform(-0.06, 0.06))
            cajon(B, S, 0.5, 0.33, 0.15, TABLA, None, k == nn - 1)
            if k == nn - 1 and u > 0:
                monton(B, S, 0.46, 0.29, 0.11, 'mandarina', rng, 0.03, 5, k=1.25)
    estante(B, F, -0.2, W - 0.2, atras, 1.37, 1.83, rng, ('lata', 'bote'))


def sandia(B, F, u, y, w, rng, melon=False, k=1.0):
    """Sandía a rayas o melón, apoyados: solo la mitad de arriba (y un poco más)."""
    S = sub(F, u, y, w, yaw=rng.uniform(-0.5, 0.5), lad=rng.uniform(-0.2, 0.2))
    if melon:
        c1, c2, L, R, seg = (0.40, 0.36, 0.06), (0.60, 0.55, 0.18), 0.25, 0.088, 10
    else:
        c1, c2, L, R, seg = (0.012, 0.045, 0.010), (0.24, 0.34, 0.11), 0.29, 0.125, 11
    L, R = L * k, R * k
    t0 = 0.55 * rng.random()

    def f(t, a, b):
        if melon:
            return mezcla(c1, c2, 0.25 + 0.75 * rng.random())
        i = round((math.atan2(b, a) + 0.22) / (math.pi + 0.44) * seg) % 2
        return mezcla(c1, c2, (0.75 if i else 0.06) * rng.uniform(0.6, 1.2) + 0.12 * t0)
    cuerpo(B, [S.p(q * L / 2, 0, 0) for q in (-1.0, -0.95, -0.80, -0.45, 0.0, 0.45, 0.80, 0.95, 1.0)], [0.0, R * 0.34, R * 0.63, R * 0.90, R, R * 0.90, R * 0.62, R * 0.32, 0.0], seg, f, 0.30, umbra=0.38, media=True)
    if melon:                                                           # el rabo cortado
        cil(B, S, L / 2 - 0.006, 0.0, 0.0, 0.007, 0.022, (0.16, 0.13, 0.05, 0.9), 5, eje=S.U)


def calabaza(B, c, r, rng):
    """Calabaza de gajos."""
    P, C, n = [], [], 20
    c1, c2 = (0.56, 0.18, 0.02), (0.30, 0.085, 0.013)
    for (h, q) in ((-0.40, 0.88), (0.02, 1.02), (0.42, 0.84), (0.60, 0.46)):
        for i in range(n):
            t = 2 * math.pi * i / n
            g = 1.0 if i % 2 else 0.925
            P.append((c[0] - math.sin(t) * r * q * g, c[1] + h * r * (1.0 if i % 2 else 0.95), c[2] - math.cos(t) * r * q * g))
            k = (0.5 if h < 0 else 1.0) * rng.uniform(0.9, 1.1)
            C.append((*(x * k for x in (c1 if i % 2 else c2)), 0.5))
    P.append((c[0], c[1] + 0.50 * r, c[2]))
    C.append((0.12, 0.10, 0.04, 0.8))
    malla(B, P, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(3) for i in range(n)] + [(3 * n + i, 3 * n + (i + 1) % n, 4 * n) for i in range(n)], C)
    B.cylinder('flat', (c[0], c[1] + 0.48 * r, c[2]), 0.012, 0.045, seg=5, color=(0.16, 0.15, 0.07, 0.9), mode='vc', caps=(False, True), axis=(rng.uniform(-0.4, 0.4), 1.0, rng.uniform(-0.4, 0.4)))


def platanos(B, F, u, v, w, rng):
    """Racimo colgado de un cordel: dos manos de plátanos con sus aristas y las puntas negras."""
    tubo(B, F, [(u, v + 0.12, w), (u, v, w)], 0.004, (0.6, 0.55, 0.42, 0.8), 3, 'flat')
    cil(B, F, u, v - 0.10, w, 0.016, 0.11, (0.30, 0.30, 0.07, 0.7), 7)
    a0 = rng.uniform(0, 6)
    for k in range(9):
        a = a0 + k * 0.72 + rng.uniform(-0.08, 0.08)
        d = (math.cos(a), math.sin(a))
        z = v - 0.02 - 0.052 * (k // 5)
        e = rng.uniform(0.92, 1.10)
        cam = [F.p(u + d[0] * q * e, z + h * e, w + d[1] * q * e) for q, h in ((0.012, 0.0), (0.036, -0.008), (0.066, -0.040), (0.084, -0.090), (0.078, -0.145), (0.064, -0.176), (0.060, -0.186))]
        c = mezcla((0.80, 0.56, 0.035), (0.60, 0.55, 0.07), rng.random())
        cuerpo(B, cam, [0.007, 0.011, 0.0175, 0.0185, 0.0150, 0.006, 0.0], 6, lambda t, a_, b_: (0.09, 0.06, 0.02) if t > 0.80 else (0.34, 0.34, 0.08) if t < 0.1 else tuple(x * (1.0 if a_ * a_ < 0.4 else 0.90) for x in c), 0.42, umbra=0.72)


def cesta(B, F, r=0.17, h=0.25):
    """Cesto de esparto cosido en rollo: vueltas que abultan una a una, con las puntadas; por dentro, en sombra, y el borde doble."""
    g = PAL.rng_for('mercado_cesta', round(F.O[0], 2), round(F.O[2], 2))
    n, v = 20, 8
    c1, c2 = (0.50, 0.31, 0.125), (0.17, 0.090, 0.032)
    for (sg, filas, e) in ((1, 2 * v, 0.0), (-1, 3, -0.012)):
        P, K = [], []
        for j in range(filas + 1):
            t = j / filas
            q = r * (1.0 + 0.25 * math.sin(t * math.pi / 2)) + e + (0.0075 * (j % 2) if sg > 0 else 0.0)
            for i in range(n):
                a = 2 * math.pi * (i + 0.5 * (j // 2 % 2)) / n
                P.append(F.p(math.sin(a) * q, 0.004 + h * t, math.cos(a) * q))
                k = (0.30 + 0.45 * t) if sg < 0 else (0.62 + 0.38 * min(1.0, t * 2.5)) * g.uniform(0.82, 1.10)
                K.append((*(x * k for x in (mezcla(c2, c1, 0.95 if j % 2 else 0.12) if sg > 0 else c1)), 0.88))
        q = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(filas) for i in range(n)]
        malla(B, P, q if sg > 0 else [p[::-1] for p in q], K)
    cil(B, F, 0, 0.004, 0, r * 0.95, 0.004, (0.10, 0.055, 0.02, 0.9), 14)
    q = r * 1.25
    tubo(B, F, [(math.sin(2 * math.pi * k / 20) * q, h + 0.006, math.cos(2 * math.pi * k / 20) * q) for k in range(21)], 0.012, (0.42, 0.25, 0.10, 0.88), 5, 'flat')


# ------------------------------------------------------------------------------------------ panadería
PAN = ((0.52, 0.25, 0.075), (0.70, 0.43, 0.18))


def barra_pan(B, F, a, b, r, rng, media=True, seg=5):
    """Barra de cuarto con las puntas romas y sus cortes, del punto a al b del marco."""
    cerca = seg > 6
    ts, rs = ((0.0, 0.025, 0.09, 0.22, 0.30, 0.42, 0.50, 0.62, 0.70, 0.90, 0.975, 1.0), (0.0, 0.52, 0.84, 1.0, 0.93, 1.03, 0.93, 1.03, 0.93, 0.86, 0.52, 0.0)) if cerca else \
             ((0.0, 0.04, 0.28, 0.50, 0.72, 0.96, 1.0), (0.0, 0.62, 1.0, 0.95, 1.0, 0.60, 0.0))
    corte = (4, 6, 8) if cerca else (3,)
    n = len(ts)
    cam = [F.p(*mezcla(a, b, t)) for t in ts]
    c = mezcla(PAN[0], PAN[1], 0.6 * rng.random())
    cuerpo(B, cam, [r * k for k in rs], seg,
           lambda t, x, s: mezcla(c, (0.78, 0.58, 0.32) if round(t * (n - 1)) in corte and s > 0.1 else (0.40, 0.19, 0.06), (0.75 if round(t * (n - 1)) in corte and s > 0.1 else 0.0) + 0.25 * rng.random()),
           0.75, ey=0.82, media=media, umbra=0.55)


def hogaza(B, F, u, y, w, r, rng, harina=0.5, seg=9):
    c = mezcla(PAN[0], PAN[1], 0.4 * rng.random())
    seg += 5 if seg > 8 else 3
    f = lambda t, a, b: mezcla(c, (0.78, 0.68, 0.50), harina * (1.0 if t > 0.6 else 0.25) * rng.random())
    cuerpo(B, [F.p(u, y + h * r, w) for h in (0.0, 0.16, 0.42, 0.60, 0.66)], [r * 0.88, r, r * 0.86, r * 0.48, 0.0], seg, f, 0.85, umbra=0.45)


def panaderia(B, F, W, atras, rng):
    # media persiana echada en el tercio de levante: cerraron a medias
    c = (0.80, 0.81, 0.80, 1)
    s0, s1 = 0.75, W - 0.08
    caja(B, F, s0, s1, 1.62, 2.56, -0.36, -0.33, c, 'fkb', 'shutter_metal')
    caja(B, F, s0, s1, 1.56, 1.63, -0.375, -0.315, GALVA, 'fkrltb', 'steel')
    for u in (s0 - 0.02, s1 + 0.0):
        caja(B, F, u - 0.02, u + 0.02, 0.93, 2.55, -0.38, -0.31, GALVA, 'fkrl', 'steel')
    col_caja(B, F.O[0] + s0, F.O[0] + s1, 1.56, 2.55, ZF - 0.38, ZF - 0.31, 'metal', True)
    # mostrador: cestas de barras, bandejas de bollería y hogazas
    lam_papel(B, F, -W + 0.12, -W + 1.72, 0.934, -0.74, -0.06)
    for (u, w) in ((-W + 0.42, -0.36), (-W + 0.92, -0.42)):
        S = sub(F, u, 0.93, w)
        cesta(B, S)
        for k in range(9):
            a = k * 2.4
            q = 0.03 + 0.105 * math.sqrt((k + 0.5) / 9)
            e = (math.cos(a) * q, math.sin(a) * q)
            barra_pan(B, S, (e[0] * 0.8, 0.03, e[1] * 0.8), (e[0] * 1.7, 0.50 + rng.uniform(-0.04, 0.04), e[1] * 1.7), 0.031, rng, False, 8)
    for (i, u) in enumerate((-0.72, -0.18, 0.36)):
        S = bandeja(B, F, u, 0.955 + 0.0, -0.36, 0.50, 0.40, (0.16, 0.15, 0.14, 0.4), 0.14)
        vendidas = rng.sample(range(15), 4)
        for k in range(15):
            if k in vendidas:
                continue
            p = (-0.19 + 0.095 * (k % 5) + rng.uniform(-0.006, 0.006), 0.012, -0.12 + 0.12 * (k // 5) + rng.uniform(-0.008, 0.008))
            if i == 0:                                                     # magdalenas en su papel
                cil(B, S, p[0], 0, p[2], 0.022, 0.028, (0.76, 0.70, 0.56, 0.8), 10, 0.031, caras=(False, False))
                bola(B, S.p(p[0], 0.030, p[2]), 0.034, moteado((0.66, 0.38, 0.12), (0.48, 0.22, 0.06), rng), 9, F.V, CUPULA, (0.42, 0.18, 0.05), 0.65, 0.75, umbra=0.7)
            elif i == 1 and k < 12:                                        # medias lunas
                q = sub(S, -0.17 + 0.115 * (k % 4), 0.012, -0.12 + 0.12 * (k // 4), yaw=rng.gauss(0.0, 0.17))
                tb, T = rng.uniform(0.88, 1.10), (-0.45, -0.10, 0.45, 0.62, 1.05, 1.22, 1.57, 1.92, 2.09, 2.52, 2.69, 3.24, 3.59)
                cuerpo(B, [q.p(0.046 * math.cos(t), 0, 0.046 * math.sin(t) - 0.02) for t in T],         # siete gajos: el pliegue, más claro y más hondo
                       [0.0, 0.011, 0.0185, 0.0155, 0.025, 0.021, 0.029, 0.021, 0.025, 0.0155, 0.0185, 0.011, 0.0], 6,
                       lambda t, a, b, tb=tb: tuple(x * tb for x in mezcla((0.33, 0.115, 0.022), (0.66, 0.38, 0.12), 0.75 if round(t * 12) in (3, 5, 7, 9) else 0.55 if b < 0.3 else 0.12)), 0.33, media=True, umbra=0.6)
            elif i == 2 and k < 10:                                        # ensaimadas
                q = S.p(-0.17 + 0.085 * (k % 5) + 0.0, 0.0, -0.09 + 0.17 * (k // 5))
                cuerpo(B, [tuple(q[m] + F.V[m] * h for m in range(3)) for h in (0.0, 0.012, 0.024, 0.030, 0.027, 0.034)], [0.038, 0.043, 0.034, 0.022, 0.016, 0.0], 11,
                       moteado((0.66, 0.40, 0.14), (0.82, 0.74, 0.62), rng), 0.7, umbra=0.6)
        precio(B, S, -0.2, 0.0, -0.17, rng, s=0.09, palo=0.09)
    for (u, w, r) in ((0.92, -0.22, 0.14), (1.22, -0.30, 0.15), (1.02, -0.56, 0.15), (1.36, -0.60, 0.13)):
        hogaza(B, F, u, 0.93, w, r, rng)
    precio(B, F, 1.12, 0.93, -0.08, rng, palo=0.03)
    bascula(B, F, W - 0.42, 0.93, -0.44, 0.0, (0.66, 0.60, 0.42))
    rollo_papel(B, F, -W + 1.62, 0.93, -0.62)
    # fondo: hogazas en las baldas, barras tumbadas, sacos de harina en el poyo
    for yb in (1.37, 1.83):
        u = -W + 0.35
        while u < W - 0.35:
            if rng.random() < 0.62:
                r = rng.uniform(0.105, 0.13)
                hogaza(B, F, u + r, yb, atras + 0.14, r, rng, 0.7, 7)
                u += 2 * r + rng.uniform(0.01, 0.10)
            else:
                for k in range(2):
                    barra_pan(B, F, (u, yb + 0.02 + 0.042 * (k // 3), atras + 0.05 + 0.065 * (k % 3) + 0.03 * (k // 3)), (u + 0.46, yb + 0.02 + 0.042 * (k // 3), atras + 0.05 + 0.065 * (k % 3) + 0.03 * (k // 3)), 0.032, rng)
                u += 0.50
    for (u, yy, g) in ((-W + 0.45, 0.90, 0.0), (-W + 0.95, 0.90, 0.1), (-W + 0.70, 1.05, -0.05)):
        saco_tumbado(B, sub(F, u, yy, atras + 0.20, yaw=g), rng)
    delantal(B, F, W - 0.4, 1.32, atras + 0.03, rng, (0.70, 0.70, 0.66))


def saco_tumbado(B, F, rng, celda='saco_harina', w=0.46, d=0.34, h=0.15):
    """Saco lleno echado: almohada con lo impreso arriba."""
    from .int_comun import AI
    nx, nz = 5, 4
    P = {}
    for i in range(nx + 1):
        for j in range(nz + 1):
            s, t = i / nx * 2 - 1, j / nz * 2 - 1
            P[(i, j)] = F.p(s * w / 2, 0.03 + (h - 0.03) * (max(0.0, 1 - s ** 4) * max(0.0, 1 - t ** 4)) ** 0.5 + rng.uniform(-0.006, 0.006), t * d / 2)
    for i in range(nx):
        for j in range(nz):
            q0, v0, q1, v1 = AI.uv(celda, j / nz, i / nx, (j + 1) / nz, (i + 1) / nx)
            B.quad_uv('estancias', [P[(i, j)], P[(i, j + 1)], P[(i + 1, j + 1)], P[(i + 1, j)]], [(q0, v0), (q1, v0), (q1, v1), (q0, v1)], (0.95, 0.93, 0.88, 0.95), 'vc', smooth=True)
    for (a, b, cc) in (((0, 0), (0, nz), 0), ((nx, nz), (nx, 0), 0), ((nx, 0), (0, 0), 1), ((0, nz), (nx, nz), 1)):
        p, q = P[a], P[b]
        lo = lambda r: (r[0], F.O[1], r[2])
        B.quad_uv('flat', [lo(p), lo(q), q, p], [(0, 0), (1, 0), (1, 1), (0, 1)], (0.42, 0.40, 0.35, 0.95), 'vc')


# ------------------------------------------------------------------------------------------ puestos sueltos
def toldo(B, F, a, d, yf, yb, fila, rng, palos=None, faldon=0.20):
    """Toldo de lona a rayas con bolsa y faldón de ondas. palos = (medio ancho, medio fondo) de los cuatro postes, que caen dentro del
    colisionador del puesto (la lona vuela lo que sobra); sin palos, toldillo colgado del dintel."""
    v0, v1 = fila / PAL.AWNING_ROWS + 0.004, (fila + 0.86) / PAL.AWNING_ROWS
    nu, nw = 6, 3

    def p(i, j):
        s, t = i / nu, j / nw
        bolsa = 0.055 * math.sin(math.pi * s) * math.sin(math.pi * t)
        return F.p(-a / 2 + a * s, yb + (yf - yb) * t - bolsa, -d / 2 + d * t)
    V = [(i, j) for i in range(nu + 1) for j in range(nw + 1)]
    ix = lambda i, j: i * (nw + 1) + j
    malla(B, [p(i, j) for i, j in V], [(ix(i, j + 1), ix(i + 1, j + 1), ix(i + 1, j), ix(i, j)) for i in range(nu) for j in range(nw)], [(1, 1, 1, 1)] * len(V), True, 'fabric',
          [(a * i / nu, v1 + (v0 - v1) * j / nw) for i, j in V])
    n = int(round(a / 0.25))
    for (w, y, sg) in ((d / 2, yf, 1), (-d / 2, yb, -1))[:2 if palos else 1]:
        for i in range(n):
            x0, x1 = -a / 2 + a * i / n, -a / 2 + a * (i + 1) / n
            xm, o = (x0 + x1) / 2, rng.uniform(0.0, 0.025) * sg
            q = [F.p(x0, y, w), F.p(x0, y - faldon * 0.72, w + o), F.p(xm, y - faldon, w + o * 1.3), F.p(x1, y - faldon * 0.72, w + o), F.p(x1, y, w)]
            uv = [(x0 + a / 2, v1), (x0 + a / 2, v0 + 0.02), (xm + a / 2, v0), (x1 + a / 2, v0 + 0.02), (x1 + a / 2, v1)]
            B.quad_uv('fabric', q if sg > 0 else q[::-1], uv if sg > 0 else uv[::-1], (0.92, 0.92, 0.92, 1), 'vc')
    if palos:
        pu, pw = palos
        alto = lambda w: yb + (yf - yb) * (w / d + 0.5) - 0.012
        for s in (-1, 1):
            for w in (pw, -pw):
                tubo(B, F, [(s * pu, 0.0, w), (s * pu, alto(w), w)], 0.016, GALVA, 6)
                caja(B, F, s * pu - 0.05, s * pu + 0.05, 0.0, 0.008, w - 0.05, w + 0.05, GALVA, 't', 'steel')
            tubo(B, F, [(s * pu, alto(-d / 2), -d / 2 + 0.01), (s * pu, alto(d / 2), d / 2 - 0.01)], 0.013, GALVA, 5)
        for w in (d / 2 - 0.02, -d / 2 + 0.02):
            tubo(B, F, [(-a / 2 + 0.02, alto(w), w), (a / 2 - 0.02, alto(w), w)], 0.013, GALVA, 5)


def mesa(B, F, a, d, h, col=(1.25, 1.1, 0.9, 1), pata='wood'):
    """Tablero de borriquetas."""
    for i in range(4):
        z = -d / 2 + d * i / 4
        caja(B, F, -a / 2, a / 2, h - 0.03, h, z + 0.003, z + d / 4 - 0.003, col, 'fkrltb', 'wood')
    for u in (-a / 2 + 0.35, a / 2 - 0.35):
        caja(B, F, u - 0.035, u + 0.035, h - 0.10, h - 0.03, -d / 2 + 0.06, d / 2 - 0.06, col, 'fkrlb', 'wood')
        for s in (-1, 1):
            for t in (-1, 1):
                p, q = F.p(u + t * 0.02, h - 0.05, s * (d / 2 - 0.14)), F.p(u + t * 0.20, 0.0, s * (d / 2 - 0.05))
                B.tube('wood', [p, q], 0.024, seg=4, color=col, mode='vc', smooth=False)
        tubo(B, F, [(u - 0.12, 0.35, -d / 2 + 0.09), (u - 0.12, 0.35, d / 2 - 0.09)], 0.015, col, 4, 'wood')


def flor(B, c, n, r, col, rng):
    """Clavel o margarita abiertos: dos vueltas de pétalos en picos, la de dentro más alta y oscura."""
    n = v_norm(n)
    u = v_norm(v_cross((0.3, 0.2, 1.0), n))
    w = v_cross(n, u)
    a0, m = rng.uniform(0, 6), 12
    cor = (0.66, 0.44, 0.05) if rng.random() < 0.25 else tuple(x * 0.42 for x in col)
    P, C = [tuple(c[k] + n[k] * r * 0.30 for k in range(3))], [(*cor, 0.75)]
    for (q0, h, tono) in ((0.52, 0.42, 0.72), (1.0, 0.10, 1.0)):
        for i in range(m):
            a = a0 + 2 * math.pi * i / m + (0.3 if q0 < 1 else 0.0)
            q = r * q0 * (1.04 if i % 2 else 0.90) * rng.uniform(0.94, 1.06)
            y = r * (h + (0.08 if i % 2 else -0.08) + rng.uniform(-0.05, 0.05))
            P.append(tuple(c[k] + (u[k] * math.cos(a) + w[k] * math.sin(a)) * q + n[k] * y for k in range(3)))
            v = tono * (1.0 if i % 2 else 0.74) * rng.uniform(0.85, 1.1)
            C.append((*(x * v for x in col), 0.75))
    malla(B, P, [(0, 1 + i, 1 + (i + 1) % m) for i in range(m)] + [(1 + i, 1 + m + i, 1 + m + (i + 1) % m, 1 + (i + 1) % m) for i in range(m)], C)


def ramo(B, F, u, y, w, col, rng, h=0.30, r=0.13, n=16):
    """Manojo de flor cortada: masa de tallos en sombra, hojas en punta que asoman y las flores apretadas por encima."""
    f = moteado((0.010, 0.030, 0.007), (0.040, 0.10, 0.018), rng)
    cuerpo(B, [F.p(u, y + k * h, w) for k in (0.0, 0.50, 0.78, 0.90)], [r * 0.42, r * 0.86, r * 0.80, 0.0], 10, f, 0.8, umbra=0.4)
    for i in range(15):                                                 # hojas
        a, q = i * 2.4 + rng.uniform(-0.2, 0.2), rng.uniform(0.75, 1.15)
        d, l = (math.cos(a), math.sin(a)), (-math.sin(a) * 0.016, math.cos(a) * 0.016)
        y0, y1 = y + h * rng.uniform(0.38, 0.62), y + h * rng.uniform(0.66, 0.98)
        g = mezcla((0.030, 0.085, 0.014), (0.11, 0.21, 0.05), rng.random())
        P = [F.p(u + d[0] * r * 0.72, y0, w + d[1] * r * 0.72), F.p(u + d[0] * r * q * 0.98 + l[0], (y0 + y1) / 2, w + d[1] * r * q * 0.98 + l[1]),
             F.p(u + d[0] * r * q * 0.98 - l[0], (y0 + y1) / 2, w + d[1] * r * q * 0.98 - l[1]), F.p(u + d[0] * r * (q + 0.22), y1, w + d[1] * r * (q + 0.22))]
        K = [(*(x * k for x in g), 0.6) for k in (0.5, 0.9, 0.9, 1.15)]
        for pol in ([(0, 1, 2), (2, 1, 3)], [(0, 2, 1), (2, 3, 1)]):
            malla(B, P, pol, K)
    for i in range(n):
        a, d = i * 2.4, math.sqrt((i + 0.3) / n) * r * 1.08
        q = d / r
        c = F.p(u + math.cos(a) * d, y + h * (1.02 - 0.36 * q * q) + rng.uniform(-0.018, 0.022), w + math.sin(a) * d)
        flor(B, c, (math.cos(a) * q * 1.1 * F.U[0] + math.sin(a) * q * 1.1 * F.W[0], 1.0, math.cos(a) * q * 1.1 * F.U[2] + math.sin(a) * q * 1.1 * F.W[2]), rng.uniform(0.033, 0.042),
             mezcla(col, tuple(min(1.0, x * 1.35 + 0.04) for x in col), rng.random()), rng)


def isla_flores(B, F, yaw, rng):
    """Puesto de flores: gradas de madera a dos caras con macetas del kit y cubos de flor cortada."""
    for (y, d) in ((0.32, 1.16), (0.62, 0.74), (0.92, 0.32)):
        caja(B, F, -1.25, 1.25, y - 0.035, y, -d / 2, d / 2, (0.95, 0.85, 0.7, 1), 'fkrlt', 'wood')
        for s in (-1, 1):
            caja(B, F, -1.25, 1.25, y - 0.30, y - 0.035, s * d / 2 - 0.012, s * d / 2 + 0.0, (0.035, 0.10, 0.05, 0.6), 'fk')
        for s in (-1, 1):
            caja(B, F, s * 1.24 - 0.012, s * 1.24 + 0.012, y - 0.32 if y > 0.4 else 0.0, y - 0.035, -d / 2, d / 2, (0.035, 0.10, 0.05, 0.6), 'lr')
    toldo(B, F, 2.8, 1.7, 2.18, 2.46, 0, rng, (1.24, 0.57))
    col = ((0.62, 0.02, 0.03), (0.80, 0.52, 0.03), (0.78, 0.76, 0.70), (0.68, 0.16, 0.30), (0.28, 0.08, 0.42), (0.80, 0.26, 0.03))
    k = 0
    for s in (1, -1):
        for i in range(5):                                                 # grada baja: cubos de cinc
            u = -1.0 + i * 0.5 + rng.uniform(-0.04, 0.04)
            cubo(B, F, u, 0.32, s * 0.47, 0.105, 0.24, (0.50, 0.52, 0.53, 0.42), 16, 'steel', asa=False, dentro=False)
            ramo(B, F, u, 0.42, s * 0.47, col[(k * 5 + i) % 6], rng, 0.34, 0.135)
        k += 1
    ks = [p for p in ('pot_geraniums_01', 'pot_gitanilla_01') if PR.kit_has(B, p)]
    if ks:
        for i in range(8):
            s = 1 if i % 2 else -1
            B.kitprop(ks[0], F.p(-1.02 + i * 0.29, 0.62, s * 0.27), rng.uniform(0, 6.28), 0.62)
        for i in range(4):
            B.kitprop(ks[-1] if i % 2 else ks[0], F.p(-0.93 + i * 0.62, 0.92, 0.0), rng.uniform(0, 6.28), 0.74)
        for (u, w) in ((-1.62, 0.55), (-1.60, -0.35), (1.66, 0.55)):         # en el suelo, a los lados
            B.kitprop(ks[0], F.p(u, 0.0, w), rng.uniform(0, 6.28), 0.85)
    for (u, w, s) in ((-0.5, 0.60, 1), (0.6, 0.60, 1), (0.3, -0.60, -1)):
        precio(B, sub(F, u, 0.17, w * 1.0, yaw=0.0 if s > 0 else math.pi), 0, 0, 0, rng, palo=0.0, s=0.12, cual=(2, 0))
    PR.col_local(B, F, yaw, -1.27, 1.27, 0.0, 0.64, -0.60, 0.60, 'wood', shoot=True)
    PR.col_local(B, F, yaw, -1.27, 1.27, 0.64, 1.25, -0.38, 0.38, 'wood', shoot=False)
    B.wear.append(dict(t='wet', p=(F.O[0], F.O[2]), y=0.0, r=(1.9, 1.15), yaw=0.0, k=0.72, s=7021))


def isla_secos(B, F, yaw, rng):
    """Frutos secos, legumbres y especias: sacos remangados y cajones con su pala."""
    mesa(B, F, 2.4, 0.95, 0.72)
    toldo(B, F, 2.7, 1.5, 2.16, 2.42, 3, rng, (1.20, 0.46))
    esp = [((0.50, 0.05, 0.012), (0.58, 0.09, 0.02)), ((0.70, 0.40, 0.03), (0.78, 0.50, 0.06)), ((0.30, 0.16, 0.06), (0.42, 0.26, 0.12)), ((0.045, 0.035, 0.028), (0.16, 0.13, 0.10)),
           ((0.38, 0.32, 0.12), (0.50, 0.44, 0.20)), ((0.62, 0.50, 0.34), (0.74, 0.64, 0.46)), ((0.42, 0.20, 0.08), (0.58, 0.34, 0.16)), ((0.10, 0.16, 0.05), (0.20, 0.26, 0.09))]
    for i in range(10):                                                    # cajones sobre la mesa, a dos aguas
        s = 1 if i < 5 else -1
        S = sub(F, -0.94 + (i % 5) * 0.47, 0.735, s * 0.235, yaw=0.0 if s > 0 else math.pi, cab=0.14)
        cajon(B, S, 0.44, 0.40, 0.10, (0.34, 0.20, 0.10, 0.7))
        c = esp[(i * 3 + 1) % 8]
        grano(B, sub(S, 0.0, 0.055, 0.0), 0.185, 0.10, *c, rng, 10, fino=(9.0, 3.5, 5.0)[i % 3])
        if i % 3 == 0:                                                     # pala
            tubo(B, S, [(0.04, 0.13, 0.03), (0.13, 0.22, 0.14)], 0.008, (1.4, 1.1, 0.8, 1), 4, 'wood')
        precio(B, S, -0.12, 0.05, -0.17, rng, palo=0.11, dorso=True)
    for i, (u, w) in enumerate(((-0.92, 0.66), (-0.46, 0.68), (0.02, 0.65), (0.50, 0.68), (0.95, 0.66), (-0.70, -0.66), (-0.2, -0.68), (0.72, -0.66))):
        T = saco(B, F, u, w, 0.185, rng.uniform(0.40, 0.48), (0.42, 0.31, 0.18), rng)
        k = i % 4 + (i > 4)
        if k == 3:                                                         # nueces
            grano(B, T, 0.134, 0.028, (0.10, 0.055, 0.02), (0.16, 0.09, 0.04), rng, 9)
            for q in range(18):
                a, d = q * 2.4, math.sqrt((q + 0.5) / 18) * 0.118
                bola(B, T.p(math.cos(a) * d, 0.03 + 0.03 * (1 - d / 0.14) + rng.uniform(0, 0.012), math.sin(a) * d), 0.026, moteado((0.44, 0.27, 0.12), (0.30, 0.16, 0.06), rng), 5, perfil=CUPULA_L, rug=0.8, ach=1.05)
        else:
            grano(B, T, 0.134, 0.070, *esp[(i * 3 + 2) % 8], rng, 10)
        precio(B, sub(T, yaw=0.0 if w > 0 else math.pi), 0.0, 0.02, 0.08, rng, palo=0.10, dorso=True)
    balanza(B, F, 0.85, 2.14, 0.45, 0.66)
    PR.col_local(B, F, yaw, -1.22, 1.22, 0.0, 0.92, -0.48, 0.48, 'wood', shoot=False)
    PR.col_local(B, F, yaw, -1.14, 1.16, 0.0, 0.48, 0.48, 0.86, 'fabric', shoot=True)
    PR.col_local(B, F, yaw, -0.90, 0.92, 0.0, 0.48, -0.86, -0.48, 'fabric', shoot=True)


def isla_melones(B, F, yaw, rng):
    """Melones y sandías a granel en cajones de palé, con una sandía partida encima de una caja."""
    for (u, d) in ((-0.68, 0.0), (0.62, 0.04)):
        S = sub(F, u, 0.0, d, yaw=0.05 if u > 0 else -0.03)
        for s in (-1, 1):                                                  # cajón de tablas, 1,15 × 1,0 × 0,62
            for k in range(3):
                y = 0.13 + k * 0.17
                z0, z1 = sorted((s * 0.50, s * 0.482))
                caja(B, S, -0.575, 0.575, y, y + 0.145, z0, z1, (1.2 - 0.1 * k, 1.05 - 0.09 * k, 0.85 - 0.07 * k, 1), 'fktb', 'wood')
                x0, x1 = sorted((s * 0.575, s * 0.557))
                caja(B, S, x0, x1, y, y + 0.145, -0.482, 0.482, (1.1, 0.96, 0.78, 1), 'lrtb', 'wood')
            for t in (-1, 1):
                caja(B, S, s * 0.53 - 0.035, s * 0.53 + 0.035, 0.0, 0.64, t * 0.45 - 0.03, t * 0.45 + 0.03, (1.0, 0.88, 0.7, 1), 'fkrlt', 'wood')
        caja(B, S, -0.55, 0.55, 0.10, 0.47, -0.48, 0.48, (0.10, 0.095, 0.02, 0.9) if u > 0 else (0.012, 0.03, 0.008, 0.6), 't')
        m = u > 0
        nx, nz, k = (4, 4, 1.25) if m else (4, 3, 1.20)
        for i in range(nx):                                                 # una capa abombada: la de debajo no se ve
            for j in range(nz):
                if rng.random() < 0.06:
                    continue
                x, z = (i + 0.5) / nx * 2 - 1, (j + 0.5) / nz * 2 - 1
                sandia(B, S, x * 0.53 + rng.uniform(-0.015, 0.015), 0.50 + 0.17 * (1 - 0.6 * x * x - 0.5 * z * z) + rng.uniform(-0.015, 0.02), z * 0.46, rng, m, k)
        for t in (0.0, math.pi):
            lamina(B, 'precios', sub(S, 0.0, 0.34, 0.0, yaw=t), 0.0, 0.0, 0.507, 0.30, 0.30, rug=0.6, parte=(0.25 if m else 0.5, 0.5, 0.5 if m else 0.75, 0.75))
    toldo(B, F, 2.9, 1.6, 2.20, 2.50, 1, rng, (1.285, 0.565))
    # media sandía sobre un cajón boca abajo
    S = sub(F, -1.62, 0.0, 0.10, yaw=0.2)
    for k in range(3):
        caja(B, S, -0.25, 0.25, 0.005 + 0.097 * k, 0.092 + 0.097 * k, -0.165, 0.165, (1.1 - 0.12 * k, 0.95 - 0.1 * k, 0.75 - 0.08 * k, 1), 'fkrl', 'wood')
    caja(B, S, -0.25, 0.25, 0.28, 0.30, -0.17, 0.17, (1.1, 0.95, 0.75, 1), 'fkrlt', 'wood')
    for (u, w, a) in ((-0.10, 0.0, 0.2), (0.13, 0.03, -0.4)):
        T = sub(S, u, 0.30, w, yaw=a)
        r = 0.115
        cuerpo(B, [T.p(0, h * r, 0) for h in (0.0, 0.45, 0.85, 0.86)], [r * 0.45, r * 0.88, r, r * 0.93], 13, moteado((0.02, 0.06, 0.012), (0.16, 0.27, 0.06), rng), 0.25, umbra=0.6)
        P = [T.p(0, r * 0.87, 0)]
        C = [(0.72, 0.05, 0.05, 0.2)]
        for (q, c) in ((0.66, (0.66, 0.035, 0.04)), (0.84, (0.76, 0.30, 0.22)), (0.94, (0.62, 0.72, 0.42))):
            for i in range(13):
                t = -2 * math.pi * i / 13
                P.append(T.p(math.cos(t) * r * q, r * 0.862, math.sin(t) * r * q))
                C.append((*c, 0.22))
        malla(B, P, [(0, 1 + i, 1 + (i + 1) % 13) for i in range(13)] + [(1 + k * 13 + i, 1 + (k + 1) * 13 + i, 1 + (k + 1) * 13 + (i + 1) % 13, 1 + k * 13 + (i + 1) % 13)
                                                                       for k in range(2) for i in range(13)], C)
        for i in range(11):                                                # pepitas
            t, q = i * 2.4, r * (0.25 + 0.4 * (i % 3) / 2)
            B.poly('flat', [T.p(math.cos(t) * q + a, r * 0.868, math.sin(t) * q + b) for a, b in ((-0.003, 0.0), (0.0, 0.005), (0.003, 0.0), (0.0, -0.005))], (0.02, 0.012, 0.01, 0.2), 'vc')
    PR.col_local(B, F, yaw, -1.30, 1.30, 0.0, 0.72, -0.58, 0.58, 'wood', shoot=False)
    PR.col_local(B, S, yaw + 0.2, -0.25, 0.25, 0.0, 0.40, -0.17, 0.17, 'wood', shoot=False)


def isla_volcada(B, F, yaw, rng):
    """Puesto tirado en la huida: el tablero de canto, el toldo en el suelo, cajas rotas y la fruta rodando."""
    T = sub(F, 0.0, 0.48, 0.0, cab=1.42)                                    # tablero de canto, la cara de arriba mira al sur
    for i in range(4):
        z = -0.48 + 0.24 * i
        caja(B, T, -1.1, 1.1, -0.015, 0.015, z + 0.003, z + 0.237, (1.25, 1.1, 0.9, 1), 'fkrltb', 'wood')
    for u in (-0.75, 0.75):
        caja(B, T, u - 0.035, u + 0.035, -0.085, -0.015, -0.42, 0.42, (1.1, 0.95, 0.8, 1), 'fkrlb', 'wood')
        for s in (-1, 1):
            B.tube('wood', [T.p(u, -0.05, s * 0.34), T.p(u + 0.06, -0.72, s * 0.42)], 0.023, seg=4, color=(1.1, 0.95, 0.8, 1), mode='vc', smooth=False)
    # toldo caído: lona arrugada en el suelo y dos palos
    v0, v1 = 2 / 8 + 0.004, 2.86 / 8
    nu, nw = 12, 7
    P = {}
    for i in range(nu + 1):
        for j in range(nw + 1):
            s, t = i / nu, j / nw
            y = 0.020 + max(0.0, 0.10 * math.sin(s * 14.0 + t * 5.0) * math.sin(t * 9.0 + s * 3.0) + rng.uniform(-0.03, 0.05)) * (0.35 + 0.65 * math.sin(math.pi * s) * math.sin(math.pi * t))
            P[(i, j)] = F.p(-1.25 + 2.35 * s + 0.12 * math.sin(t * 6), y + 0.55 * max(0.0, 0.16 - t) / 0.16 * (0.5 + 0.5 * math.sin(s * 7)), 0.16 + 1.15 * t + 0.10 * math.sin(s * 8))
    ix = lambda i, j: i * (nw + 1) + j
    V = [(i, j) for i in range(nu + 1) for j in range(nw + 1)]
    malla(B, [P[q] for q in V], [(ix(i, j + 1), ix(i + 1, j + 1), ix(i + 1, j), ix(i, j)) for i in range(nu) for j in range(nw)], [(0.86, 0.84, 0.8, 1)] * len(V), True, 'fabric',
          [(2.35 * i / nu, v0 + (v1 - v0) * j / nw) for i, j in V])
    tubo(B, F, [(-1.5, 0.03, 0.75), (0.75, 0.10, 1.25)], 0.016, GALVA, 6)
    tubo(B, F, [(1.0, 0.02, 0.35), (1.95, 0.45, -0.35), (2.05, 0.46, -0.42)], 0.016, GALVA, 6)
    # cajas: una volcada con la fruta saliendo, otra rota, otra de pie
    S = sub(F, -0.55, 0.17, -0.62, yaw=2.7, cab=1.2)
    cajon(B, S, 0.5, 0.33, 0.15)
    S = sub(F, 0.62, 0.0, -0.66, yaw=0.5)
    cajon(B, S, 0.5, 0.33, 0.15)
    monton(B, S, 0.46, 0.29, 0.06, 'tomate', rng, 0.0, 6, CUPULA_L, 0.45)
    S = sub(F, 1.55, 0.0, 0.62, yaw=1.1)
    cajon(B, S, 0.5, 0.33, 0.15, plast=(0.05, 0.05, 0.05))
    for (u, w, a) in ((-1.35, -0.55, 0.4), (-1.62, -0.2, 1.9), (0.1, -1.2, 0.9)):
        caja(B, sub(F, u, 0.0, w, yaw=a), -0.24, 0.24, 0.0, 0.010, -0.032, 0.032, TABLA, 'fkrlt')
    for i in range(19):
        t = 'naranja' if i < 12 else 'tomate'
        a, d = rng.uniform(2.6, 5.9) if i < 17 else rng.uniform(0, 6.28), 0.25 + 1.6 * rng.random() ** 0.8
        suelta(B, F, -0.5 + math.cos(a) * d * 1.25, -0.72 + math.sin(a) * d * 0.8 if i < 17 else 0.9 + math.sin(a) * 0.5, t, rng, 0.97)
    for (u, w) in ((-0.95, -1.35), (0.38, -1.02), (-1.75, -0.95), (0.9, -1.4)):
        aplastado(B, F, u, w, rng)
    PR.col_local(B, F, yaw, -1.12, 1.12, 0.0, 0.96, -0.16, 0.10, 'wood', shoot=False)
    for u in (-0.75, 0.75):                                                  # las patas, tendidas hacia atrás
        PR.col_local(B, F, yaw, u - 0.05, u + 0.11, 0.0, 0.92, -0.82, -0.16, 'wood', shoot=False)


def aplastado(B, F, u, w, rng, col=(0.26, 0.022, 0.008)):
    """Tomate pisado: pellejo y pulpa pegados al suelo, con el jugo corrido hacia un lado y alguna pepita."""
    n, g = 18, rng.uniform(0, 6.28)
    f0, f1 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    P, K = [F.p(u, 0.013, w)], [(*(x * 1.25 for x in col), 0.10)]
    for (q, h, c) in ((0.024, 0.011, col), (0.043, 0.0065, tuple(x * 0.75 for x in col)), (0.062, 0.003, tuple(x * 0.48 for x in col))):
        for i in range(n):
            t = -2 * math.pi * i / n
            r = q * (1 + 0.13 * math.sin(3 * t + f0) + 0.08 * math.sin(5 * t + f1) + rng.uniform(-0.05, 0.05)) * (1.0 + (0.55 if q > 0.04 else 0.15) * max(0.0, math.cos(t - g)) ** 2)
            P.append(F.p(u + math.cos(t) * r, h * rng.uniform(0.85, 1.2), w + math.sin(t) * r))
            K.append((*c, 0.08 if q < 0.05 else 0.05))
    malla(B, P, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + j * n + i, 1 + (j + 1) * n + i, 1 + (j + 1) * n + (i + 1) % n, 1 + j * n + (i + 1) % n) for j in range(2) for i in range(n)], K)
    for i in range(9):                                                      # pepitas y salpicaduras
        a, d = g + rng.uniform(-0.9, 0.9), rng.uniform(0.09, 0.19)
        r = rng.uniform(0.004, 0.011)
        c = F.p(u + math.cos(a) * d, 0.0025, w + math.sin(a) * d)
        B.poly('flat', [(c[0] + math.cos(k * 1.0472) * r, c[1], c[2] - math.sin(k * 1.0472) * r) for k in range(6)], (*(x * 0.6 for x in col), 0.06), 'vc')
    for i in range(6):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.008, 0.045)
        c = F.p(u + math.cos(a) * d, 0.0135, w + math.sin(a) * d)
        B.poly('flat', [(c[0] + x, c[1], c[2] + z) for x, z in ((-0.003, 0.0), (0.0, 0.0045), (0.003, 0.0), (0.0, -0.0045))], (0.60, 0.42, 0.14, 0.3), 'vc')


# ------------------------------------------------------------------------------------------ trastos y suelo
def rueda(B, F, u, v, w, r, g, eje=None, col=(0.025, 0.025, 0.025, 0.7), seg=12):
    e = eje or F.U
    c = F.p(u, v, w)
    B.cylinder('flat', tuple(c[k] - e[k] * g / 2 for k in range(3)), r, g, seg=seg, color=col, mode='vc', caps=(True, True), axis=e)
    B.cylinder('steel', tuple(c[k] - e[k] * (g / 2 + 0.006) for k in range(3)), r * 0.45, g + 0.012, seg=8, color=GALVA, mode='vc', caps=(True, True), axis=e)


def carretilla(B, F, yaw, rng, cargada=True):
    """Carretilla de almacén, recostada en su carga."""
    S = sub(F, cab=-0.16)
    rojo = (0.42, 0.035, 0.02, 0.35)
    for s in (-1, 1):
        tubo(B, S, [(s * 0.20, 0.10, 0.0), (s * 0.20, 1.12, 0.0), (s * 0.20, 1.22, -0.06), (s * 0.20, 1.25, -0.15)], 0.014, rojo, 7, 'flat')
        tubo(B, S, [(s * 0.20, 1.25, -0.13), (s * 0.20, 1.25, -0.24)], 0.018, (0.03, 0.03, 0.03, 0.7), 7, 'flat')
        rueda(B, S, s * 0.27, 0.12, -0.10, 0.12, 0.05)
        tubo(B, S, [(s * 0.20, 0.42, 0.0), (s * 0.22, 0.13, -0.10)], 0.009, rojo, 5, 'flat')
    for y in (0.35, 0.62, 0.90, 1.12):
        tubo(B, S, [(-0.20, y, 0.0), (0.20, y, 0.0)], 0.010, rojo, 5, 'flat')
    tubo(B, S, [(-0.27, 0.12, -0.10), (0.27, 0.12, -0.10)], 0.009, GALVA, 5)
    caja(B, S, -0.22, 0.22, 0.02, 0.028, 0.0, 0.26, rojo, 'fkrltb')
    if cargada:
        carton(B, sub(S, 0.0, 0.03, 0.19), 0.46, 0.34, 0.34, rng)
        carton(B, sub(S, 0.01, 0.37, 0.18, yaw=0.06), 0.42, 0.30, 0.32, rng)


def fregona(B, F, rng):
    """Cubo de fregar con su escurridor y la fregona dentro."""
    c = (0.60, 0.42, 0.03, 0.4)
    cubo(B, F, 0, 0, 0, 0.16, 0.27, c, 13)
    cil(B, F, 0, 0.16, 0, 0.16, 0.001, (0.05, 0.05, 0.045, 0.05), 13)
    cil(B, F, 0.05, 0.20, 0, 0.06, 0.09, c, 10, 0.09, caras=(False, False), dentro=True)
    tubo(B, F, [(0.05, 0.22, 0.0), (0.22, 1.32, -0.12)], 0.011, (0.09, 0.22, 0.42, 0.4), 6, 'flat')
    cuerpo(B, [F.p(0.05, 0.30, 0.0), F.p(0.045, 0.26, 0.0), F.p(0.04, 0.16, 0.0)], [0.02, 0.05, 0.07], 9, moteado((0.45, 0.44, 0.40), (0.22, 0.21, 0.19), rng), 0.9, umbra=0.7)


def taburete(B, F, h=0.68, col=(0.10, 0.05, 0.025, 1)):
    cil(B, F, 0, h - 0.035, 0, 0.16, 0.035, (0.42, 0.22, 0.10, 1), 14, mat='varnish', caras=(True, True))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        tubo(B, F, [(math.cos(a) * 0.11, h - 0.035, math.sin(a) * 0.11), (math.cos(a) * 0.18, 0.0, math.sin(a) * 0.18)], 0.012, GALVA, 5)
    tubo(B, F, [(math.cos(a) * 0.155, 0.24, math.sin(a) * 0.155) for a in [k * math.pi / 4 for k in range(9)]], 0.007, GALVA, 4)


def papel(B, F, u, w, rng, celda='periodico', a=0.40, d=0.29):
    """Hoja suelta por el suelo, con las puntas levantadas."""
    from .int_comun import AI
    S = sub(F, u, 0.0, w, yaw=rng.uniform(0, 6.28))
    n = 3
    H = [[0.012 + (rng.uniform(0.0, 0.05) if i in (0, n) and j in (0, n) else rng.uniform(0, 0.012)) for j in range(n + 1)] for i in range(n + 1)]
    for i in range(n):
        for j in range(n):
            P = lambda p, q: S.p(-a / 2 + a * p / n, H[p][q], d / 2 - d * q / n)
            q0, v0, q1, v1 = AI.uv(celda, i / n, j / n, (i + 1) / n, (j + 1) / n)
            B.quad_uv('estancias', [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], [(q0, v0), (q1, v0), (q1, v1), (q0, v1)], (0.9, 0.9, 0.86, 0.9), 'vc', smooth=True)


def calca(B, nombre, x, z, a, d, yaw, y=0.011, col=(1, 1, 1, 1)):
    """Mancha del atlas de calcas en el suelo."""
    import decals as DC
    u0, v0, u1, v1 = DC.rect_uv(nombre)
    F = marco((x, y, z), yaw)
    B.quad_uv('decals', [F.p(-a / 2, 0, d / 2), F.p(a / 2, 0, d / 2), F.p(a / 2, 0, -d / 2), F.p(-a / 2, 0, -d / 2)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], col, 'vc')


def canaleta(B, x0, x1, z, rng):
    """Desagüe central: cinta de piedra, canal oscuro y rejilla de pletinas por tramos de un metro."""
    F = marco((x0, 0.0, z))
    L = x1 - x0
    n = int(L / 1.5)
    for s in (-1, 1):
        a, b = sorted((s * 0.13, s * 0.21))
        for k in range(6):
            B.box_frame('stone_smooth', F, L * k / 6, L * (k + 1) / 6, 0.0, 0.012, a, b, (0.62, 0.62, 0.62, 1), 'lm', faces='t')
    caja(B, F, 0.0, L, 0.0, 0.006, -0.13, 0.13, (0.010, 0.010, 0.010, 0.4), 't')
    hierro = (0.20, 0.20, 0.205, 0.5)
    for i in range(n):
        a, b = i * L / n + 0.006, (i + 1) * L / n - 0.006
        h = 0.012 if rng.random() > 0.06 else 0.016
        for w in (-0.128, -0.088, -0.048, -0.008, 0.032, 0.072, 0.108):
            caja(B, F, a, b, h - 0.004, h, w, w + 0.020, hierro, 't', 'steel')
        for u in (a, (a + b) / 2 - 0.012, b - 0.025):
            caja(B, F, u, u + 0.025, h - 0.004, h + 0.0008, -0.128, 0.128, hierro, 't', 'steel')
    B.wear.append(dict(t='band', a=(x0, z), b=(x1, z), y=0.0, w=0.45, ch='A', k=0.62, s=7001))
    B.wear.append(dict(t='band', a=(x0, z), b=(x1, z), y=0.0, w=0.9, ch='R', k=0.5, s=7002))


def ventilador(B, x, y, z, ytop, giro):
    F = marco((x, y, z), giro)
    c = (0.50, 0.47, 0.38, 0.45)
    tubo(B, F, [(0, 0.05, 0), (0, ytop - y, 0)], 0.012, c, 6, 'flat')
    cil(B, F, 0, -0.06, 0, 0.11, 0.13, c, 12, 0.07, caras=(True, True))
    for k in range(3):
        S = sub(F, yaw=k * 2.0944)
        caja(B, S, 0.10, 0.24, -0.004, 0.004, -0.02, 0.02, (0.2, 0.2, 0.2, 0.5), 'tb')
        P = [S.p(0.22, 0.012, -0.055), S.p(0.72, 0.020, -0.075), S.p(0.72, -0.012, 0.075), S.p(0.22, -0.008, 0.055)]
        for q in (P[::-1], P):
            B.poly('flat', q, c, 'vc')


def guirnalda(B, a, b, rng, flecha=0.42, paso=0.40):
    """Banderines de fiesta entre dos columnas, con el convenio de uv de props.bunting (u = metros, v = peso del balanceo)."""
    L, n = math.dist(a, b), 12
    p = lambda t: tuple(a[k] + (b[k] - a[k]) * t - (flecha * 4 * t * (1 - t) if k == 1 else 0.0) for k in range(3))
    peso = lambda t: math.sin(math.pi * t) * 0.45
    anillo = [(0.006 * math.cos(q), 0.006 * math.sin(q)) for q in (1.57, 3.66, 5.76)]
    P, V = [], []
    for i in range(n + 1):
        c = p(i / n)
        for (dz, dy) in anillo:
            P.append((c[0], c[1] + dy, c[2] + dz))
            V.append((L * i / n, peso(i / n)))
    malla(B, P, [(i * 3 + k, i * 3 + 3 + k, i * 3 + 3 + (k + 1) % 3, i * 3 + (k + 1) % 3) for i in range(n) for k in range(3)], [(0.86, 0.84, 0.78, 1.0)] * len(P), True, 'bunting', V)
    cols = ((0.62, 0.03, 0.02), (0.80, 0.56, 0.04), (0.05, 0.16, 0.44), (0.76, 0.74, 0.66), (0.05, 0.28, 0.09))
    m = int(L / paso)
    for i in range(m):
        t0, t1 = (i + 0.18) / m, (i + 0.82) / m
        q0, q1, qm = p(t0), p(t1), p((t0 + t1) / 2)
        punta = (qm[0], qm[1] - 0.29, qm[2] + rng.uniform(-0.03, 0.03))
        medio = (qm[0], qm[1] - 0.10, qm[2] + 0.02)
        c = (*cols[(i + int(a[0])) % 5], 1.0)
        uv = [(L * t0, peso(t0)), (L * t1, peso(t1)), (L * (t0 + t1) / 2, min(1.0, peso(t0) + 0.55)), (L * (t0 + t1) / 2, min(1.0, peso(t0) + 0.2))]
        for pol in ([(0, 3, 1), (0, 2, 3), (3, 2, 1)], [(1, 3, 0), (3, 2, 0), (1, 2, 3)]):
            malla(B, [q0, q1, punta, medio], pol, [c] * 4, True, 'bunting', uv)


def techo(B, rng):
    """Regletas colgadas, cable grapado, ventiladores, banderines y carteles."""
    yc = 5.35
    for (x, z) in ((-25.0, -65.0), (-19.0, -65.0), (-13.0, -65.0), (-7.0, -65.0), (-1.0, -65.0), (5.0, -65.0), (-22.0, -59.8), (-10.0, -59.8), (2.0, -59.8)):
        F = marco((x, yc, z))
        ok = (x, z) not in ((-13.0, -65.0), (2.0, -59.8))                   # dos fundidos
        caja(B, F, -0.65, 0.65, 0.02, 0.06, -0.09, 0.09, (0.62, 0.62, 0.60, 0.5), 'fkrltb')
        for s in (-1, 1):
            B.tube('emit' if ok else 'flat', [F.p(-0.60, 0.0, s * 0.045), F.p(0.60, 0.0, s * 0.045)], 0.014, seg=5, color=(0.90, 0.96, 1.0, 0.30) if ok else (0.6, 0.6, 0.6, 0.3), mode='nb')
            tubo(B, F, [(s * 0.55, 0.06, 0.0), (s * 0.55, 6.5 - yc, 0.0)], 0.004, (0.10, 0.10, 0.10, 0.6), 3, 'flat')
    # manguera eléctrica a lo largo de la viga del muro y bajadas a cada puesto
    G = marco((0.0, 0.0, 0.0))
    for z in (-65.05,):
        x = -27.6
        while x < 7.0:
            PR.cable_span(B, (x, 6.42, z), (x + 6.0 if x + 6 < 7.8 else 7.8, 6.42, z), sag=0.10, r=0.008, n=4)
            x += 6.0
    for (x, y1) in ((-24.9, 3.36), (-19.6, 3.36), (-14.2, 3.36), (-7.6, 3.36), (-2.2, 3.36), (4.1, 3.36)):
        tubo(B, G, [(x + 0.8, y1, ZF - 0.2), (x + 0.8, 4.0, ZF - 0.5), (x + 0.8, 6.3, ZW + 0.12)], 0.007, (0.03, 0.03, 0.03, 0.6), 4, 'flat')
    for (x, z) in ((-16.0, -64.2), (-4.0, -64.2)):
        ventilador(B, x, 5.25, z, 6.5, rng.uniform(0, 2))
    for (x0, x1) in ((-22.0, -16.0), (-16.0, -10.0), (-10.0, -4.0)):
        guirnalda(B, (x0, 5.0, -56.62), (x1, 5.0, -56.62), rng)


def paredes(B, rng):
    """Testeros de levante y poniente: zócalo alicatado, reloj, carteles, extintor y aseos."""
    for (x, yaw, s) in ((-28.0, math.pi / 2, 1), (8.0, -math.pi / 2, -1)):
        F = marco((x, 0.0, -62.9), yaw)                                     # u: hacia el norte en poniente, hacia el sur en levante
        L0, L1 = -6.2, 6.2
        w = 0.03
        for (a, b, c) in ((0.0, 1.35, BLANCO), (1.35, 1.50, (0.05, 0.16, 0.11, 1.0))):
            for k in range(3):
                q0, q1 = L0 + (L1 - L0) * k / 3, L0 + (L1 - L0) * (k + 1) / 3
                B.poly('glazed', [F.p(q0, a, w), F.p(q1, a, w), F.p(q1, b, w), F.p(q0, b, w)], c, 'lm', frame=F)
        caja(B, F, L0, L1, 1.50, 1.54, 0.0, w + 0.015, (0.05, 0.11, 0.08, 0.4), 'ftrl')
        caja(B, F, L0, L1, 0.0, 0.10, 0.0, w + 0.012, (0.10, 0.10, 0.10, 0.5), 'ftrl')
        caja(B, F, L0 - 0.0, L0 + 0.004, 0.0, 1.5, 0.0, w, BLANCO, 'l')
        caja(B, F, L1 - 0.004, L1, 0.0, 1.5, 0.0, w, BLANCO, 'r')
    F = marco((-28.0, 0.0, -62.9), math.pi / 2)
    S = sub(F, 0.0, 2.75, 0.0)
    cil(B, S, 0, 0, 0.0, 0.33, 0.06, (0.05, 0.11, 0.08, 0.4), 20, eje=S.W)
    esfera(B, S, 'reloj', 0.0, 0.0, 0.066, 0.305, 20)
    cuadro(B, 'cartel_verbena', F, -2.0, 2.35, 0.03, 0.02, (0.05, 0.11, 0.08, 1), mat='varnish')
    cuadro(B, 'cartel_partido', F, 2.1, 2.35, 0.03, 0.02, (0.05, 0.11, 0.08, 1))
    extintor(B, sub(F, 3.6, 0.0, 0.03), 1.72)
    F = marco((8.0, 0.0, -62.9), -math.pi / 2)
    lamina(B, 'aseos', F, -2.6, 2.05, 0.012, 0.26, 0.26, rug=0.3)
    lamina(B, 'no_fumar', F, -2.2, 2.05, 0.012, 0.26, 0.26, rug=0.3)
    cuadro(B, 'cartel_flamenco', F, 0.6, 2.3, 0.03, 0.02, (0.05, 0.11, 0.08, 1))
    cuadro(B, 'calendario', F, 1.7, 2.0, 0.0, 0.01, (0.3, 0.3, 0.3, 1), cristal=False)
    extintor(B, sub(F, -3.4, 0.0, 0.03), 1.72)


def extintor(B, F, placa=1.62):
    """Extintor colgado (F en el suelo, al pie del muro) con su placa a la altura dada."""
    S = sub(F, 0.0, 0.62, 0.095)
    cuerpo(B, [S.p(0, y, 0) for y in (0.0, 0.02, 0.40, 0.47, 0.50)], [0.055, 0.072, 0.072, 0.045, 0.022], 9, (0.50, 0.018, 0.012), 0.22, umbra=0.7)
    cil(B, S, 0, 0.50, 0, 0.02, 0.05, (0.04, 0.04, 0.04, 0.4), 8)
    caja(B, S, -0.012, 0.012, 0.545, 0.565, -0.02, 0.11, (0.04, 0.04, 0.04, 0.4), 'fkrltb')
    cil(B, S, 0.0, 0.515, 0.022, 0.016, 0.012, (0.75, 0.75, 0.72, 0.2), 8, eje=S.W)
    tubo(B, S, [(0.02, 0.52, 0.0), (0.08, 0.50, 0.02), (0.10, 0.40, 0.03), (0.092, 0.20, 0.03), (0.085, 0.12, 0.03)], 0.010, (0.02, 0.02, 0.02, 0.6), 5, 'flat')
    caja(B, S, -0.03, 0.03, 0.40, 0.46, -0.095, -0.05, (0.2, 0.2, 0.2, 0.5), 'frltb')
    caja(B, S, -0.045, 0.045, 0.14, 0.30, 0.066, 0.073, (0.72, 0.72, 0.66, 0.5), 'frl')
    lamina(B, 'extintor_placa', F, 0.0, placa, 0.010, 0.21, 0.21, rug=0.25)


def trastos(B, rng):
    G = marco((0.0, 0.0, 0.0))
    # pilas de cajas de fruta del kit y palés: la cobertura de siempre junto a las columnas

    def pila(x, z, yaw, n, palet=True):
        S = marco((x, 0.0, z), yaw)
        y = 0.0
        if palet:
            PR.pallet_stack(B, (x, 0.0, z), yaw, rng, n=1)
            y = 0.146
        r = rng
        for j in range(2):
            for i in range(2):
                for k in range(n - (1 if (i + j) % 2 and n > 2 else 0)):
                    T = sub(S, -0.27 + 0.54 * i + r.uniform(-0.01, 0.01), y + 0.158 * k, -0.18 + 0.36 * j + r.uniform(-0.01, 0.01), yaw=r.uniform(-0.03, 0.03))
                    top = n - (1 if (i + j) % 2 and n > 2 else 0) - 1
                    cajon(B, T, 0.5, 0.33, 0.15, TABLA, None, k == top, ('l' if i == 0 else 'r') + ('k' if j == 0 else 'f'))
                    if k == top and i == 0 and j == 1:
                        monton(B, T, 0.46, 0.29, 0.10, r.choice(('naranja', 'limon', 'tomate', 'manzana_v')), r, 0.0, k=1.1)
        PR.col_local(B, S, yaw, -0.6, 0.6, 0.0, y + 0.158 * n, -0.4, 0.4, 'wood', shoot=False)
    pila(-26.6, -61.62, 0.12, 5)
    pila(6.7, -58.3, -0.2, 5)
    pila(-9.4, -63.9, 0.05, 4)
    pila(-14.9, -57.7, 0.3, 2)
    # carretilla cargada junto a la columna y otra en el pasillo de levante
    x, z = 3.9, -62.9
    carretilla(B, marco((x, 0.0, z), 0.5), 0.5, rng)
    B.collider_obox((x + 0.05, 0.0, z + 0.08), (0.58, 0.95, 0.62), 0.5, surface='metal', solid=True, shoot=False)
    # fregona, taburetes, cubos y cajas de cartón
    fregona(B, marco((-10.45, 0.0, -66.3), 0.4), rng)
    B.collider_obox((-10.45, 0.0, -66.3), (0.34, 0.40, 0.34), 0.4, surface='plastic', solid=True, shoot=False)
    taburete(B, marco((-12.35, 0.0, -65.95), 0.2))
    B.collider_obox((-12.35, 0.0, -65.95), (0.32, 0.68, 0.32), 0.2, surface='wood', solid=True, shoot=False)
    S = sub(marco((-17.55, 0.0, -60.9), 0.6), 0.0, 0.17, 0.0, cab=1.57)      # taburete tirado junto a las flores
    taburete(B, S)
    for (x, z, a, w, h, ab) in ((7.45, -61.0, -1.5, 0.52, 0.40, False), (7.48, -61.6, -1.62, 0.5, 0.37, False), (7.44, -61.28, -1.5, 0.46, 0.33, True)):
        S = marco((x, 0.40 if ab else 0.0, z), a)
        carton(B, S, w, h, 0.38, rng, ab)
    B.collider_box((7.2, 0.0, -61.9), (7.72, 0.72, -60.7), surface='wood', solid=True, shoot=False)
    for (x, z, a) in ((-27.55, -64.02, 1.6), (-27.58, -63.51, 1.5)):
        S = marco((x, 0.0, z), a)
        T = saco(B, S, 0, 0, 0.21, 0.55, (0.42, 0.30, 0.17), rng, 'saco_patatas')
        monton(B, T, 0.30, 0.28, 0.0, 'patata' if z > -63.6 else 'cebolla', rng, 0.05, k=1.15)
    B.collider_box((-27.80, 0.0, -64.24), (-27.33, 0.60, -63.28), surface='fabric', solid=True, shoot=True)
    # suelo: hojas, papeles, fruta rodada y manchas
    for (x, z) in ((-21.3, -65.7), (-15.6, -61.9), (-7.4, -65.9), (-3.4, -61.3), (0.9, -64.2), (-24.2, -60.4)):
        papel(B, G, x, z, rng, 'periodico' if rng.random() < 0.55 else 'papel_cuadros')
    for (x, z, t) in ((-2.9, -65.6, 'naranja'), (-3.6, -65.3, 'limon'), (-1.2, -65.7, 'tomate'), (-0.6, -65.4, 'naranja'), (0.75, -66.2, 'manzana_r'), (-4.6, -64.4, 'naranja'), (-8.6, -63.3, 'mandarina'),
                      (-25.9, -62.7, 'mandarina'), (5.7, -59.2, 'limon'), (-20.9, -59.4, 'naranja')):
        suelta(B, G, x, z, t, rng)
    for (x, z) in ((-1.75, -65.35), (-4.1, -65.8)):
        aplastado(B, G, x, z, rng)
    for (x, z) in ((-3.1, -65.95), (-0.3, -65.9), (-2.3, -64.3), (-10.9, -65.2), (-18.4, -61.7)):    # hojas de verdura pisadas
        hojasuelta(B, G, x, z, rng)
    for (n, x, z, a, d) in (('litter', -2.0, -64.6, 1.9, 0.95), ('litter', -14.6, -64.3, 1.7, 0.85), ('litter', 4.6, -61.0, 1.6, 0.8), ('dirt_a', -7.2, -65.3, 1.8, 1.4), ('dirt_b', -21.0, -65.4, 2.0, 1.3),
                            ('oil_b', -4.2, -64.8, 1.1, 1.0), ('leaves', -19.6, -61.6, 1.8, 1.3), ('dirt_b', 2.6, -62.0, 2.2, 1.5), ('dirt_a', -12.6, -61.2, 2.0, 1.6), ('litter', -23.6, -62.0, 1.5, 0.75)):
        calca(B, n, x, z, a, d, rng.uniform(0, 6.28))
    for (x, z, rx, rz, k, s) in ((-2.25, ZF + 0.6, 2.4, 0.6, 0.45, 7031), (-19.5, ZF + 0.5, 2.3, 0.5, 0.4, 7032), (-24.9, ZF + 0.6, 1.3, 0.5, 0.5, 7033), (4.1, ZF + 0.5, 2.0, 0.5, 0.35, 7034),
                                 (-13.4, -59.6, 1.8, 1.2, 0.5, 7035)):
        B.wear.append(dict(t='dirt', p=(x, z), y=0.0, r=(rx, rz), yaw=0.0, k=k, s=s))


def hojasuelta(B, F, u, w, rng):
    S = sub(F, u, 0.0, w, yaw=rng.uniform(0, 6.28))
    c1, c2 = (0.16, 0.30, 0.05), (0.40, 0.48, 0.16)
    P, C = [], []
    for (z, a) in ((-0.09, 0.02), (-0.03, 0.055), (0.05, 0.06), (0.10, 0.02)):
        for s in (-1, 0, 1):
            P.append(S.p(s * a, 0.010 + (0.022 * rng.random() if s else 0.0), z))
            C.append((*mezcla(c1, c2, 0.8 if s == 0 else 0.3 * rng.random()), 0.5))
    malla(B, P, [(i * 3 + s, i * 3 + s + 3, i * 3 + s + 4, i * 3 + s + 1) for i in range(3) for s in range(2)], C)


def mercado(B, ctx):
    r = lambda n: PAL.rng_for('mercado', n)
    blanco = (0.10, 0.22, 0.42)
    for x in (-26.22, -23.68, -22.12, -11.68, -10.12, 0.32, 1.88, 6.32):
        pilastra(B, x)
    for x in (-16.90, -4.90):
        pilastra(B, x, True)
    # alicatado blanco corrido por todo el muro norte, detrás de los puestos y en los pasos entre ellos
    N = marco((-10.0, 0.0, ZW + 0.012))
    for k in range(6):
        B.poly('glazed', [N.p(-18 + 6 * k, 0.0, 0), N.p(-12 + 6 * k, 0.0, 0), N.p(-12 + 6 * k, 2.25, 0), N.p(-18 + 6 * k, 2.25, 0)], BLANCO, 'lm', frame=N)
    for (a, b) in ((-26.30 - 1.7, -26.30), (-23.60, -22.20), (-11.60, -10.20), (0.40, 1.80), (6.40, 8.0)):
        B.poly('glazed', [N.p(a + 10, 2.25, 0), N.p(b + 10, 2.25, 0), N.p(b + 10, 2.40, 0), N.p(a + 10, 2.40, 0)], (0.05, 0.20, 0.14, 0.5), 'vc', frame=N)
    for (x, cara, nom, z, y) in ((-26.22, 1, 'calendario', -66.95, 1.78), (-23.68, -1, 'aviso_precios', -66.88, 1.70), (-22.12, 1, 'cartel_verbena', -67.0, 1.82), (-16.90, -1, 'loteria', -66.92, 1.62),
                                 (-16.90, -1, 'foto_abuelos', -67.08, 1.92), (-16.90, 1, 'calendario', -67.05, 1.76), (-11.68, -1, 'aviso_precios', -66.86, 1.66), (-10.12, 1, 'foto_boda', -66.95, 1.86),
                                 (-10.12, 1, 'aviso_precios', -67.05, 1.52), (-4.90, -1, 'loteria', -66.96, 1.70), (-4.90, 1, 'foto_barrio', -66.98, 1.80), (0.32, -1, 'calendario', -66.95, 1.76),
                                 (1.88, 1, 'loteria', -66.92, 1.62), (1.88, 1, 'foto_comunion', -67.10, 1.88), (6.32, -1, 'aviso_precios', -66.95, 1.40)):
        G = marco((x + cara * 0.091, y, z), cara * math.pi / 2)
        lamina(B, nom, sub(G, lad=0.02 * ((x * 7 + y * 31) % 3 - 1)), 0.0, 0.0, 0.004, rug=0.55)
    acero = (ACERO, 'steel')
    obra = (('encurtidos', (0.10, 0.20, 0.07), (0.07, 0.22, 0.08), None, True, encurtidos), ('carniceria', (0.34, 0.030, 0.025), (0.40, 0.04, 0.03), acero, True, carniceria),
            ('quesos', (0.42, 0.27, 0.07), (0.44, 0.25, 0.05), None, True, quesos), ('pescaderia', (0.045, 0.14, 0.27), blanco, acero, True, pescaderia),
            ('fruteria', (0.045, 0.19, 0.07), (0.07, 0.26, 0.10), None, False, fruteria), ('panaderia', (0.24, 0.12, 0.045), (0.36, 0.19, 0.07), None, True, panaderia))
    for (nom, color, dib, enc, mos, genero) in obra:
        x0, x1 = PUESTOS[nom]
        F, W, atras = puesto(B, x0, x1, nom, color, dib, enc, mos, zocalo=dict(carniceria=(0.72, 0.71, 0.67), pescaderia=(0.10, 0.27, 0.42), encurtidos=(0.10, 0.24, 0.12),
                                                                                             quesos=(0.62, 0.42, 0.14), panaderia=(0.42, 0.20, 0.09)).get(nom))
        genero(B, F, W, atras, r(nom))
        if nom in ('encurtidos', 'fruteria'):
            toldo(B, sub(F, 0.0, 0.0, 0.60), 2 * W, 1.05, 2.18, 2.50, 0 if nom == 'encurtidos' else 1, r('toldo_' + nom), faldon=0.16)
        fluorescente(B, F, -W + 0.5, -0.12, 2.46, -0.16, 0.16)
        fluorescente(B, F, 0.12, W - 0.5, 2.46, -0.16, 0.16)
        fluorescente(B, F, -0.6, 0.6, 2.30, atras + 0.40, 0.12)
    for (x, z, yaw, fn) in ((-19.0, -60.4, math.pi, isla_flores), (-8.0, -60.4, math.pi, isla_secos), (3.0, -60.4, math.pi, isla_melones), (-13.4, -59.3, 0.25, isla_volcada)):
        fn(B, marco((x, 0.0, z), yaw), yaw, r(fn.__name__))
    canaleta(B, -27.7, 7.7, -64.75, r('canaleta'))
    techo(B, r('techo'))
    paredes(B, r('paredes'))
    trastos(B, r('trastos'))


# ------------------------------------------------------------------------------------------ zaguanes
HOJA = 2.30                          # alto del hueco de la puerta de la escalera
PORTAL = {                           # lo que usa structures.zaguan(): zócalo (material, color, alto), hueco de la puerta (centro, ancho) y luz
    'W1c': dict(zocalo=('glazed', (0.045, 0.15, 0.34, 1.0), 1.20), puerta=(3.0, 1.24), luz=(3.0, 2.28, 1.5, 4.2)),
    'W1e': dict(zocalo=('plaster', (0.20, 0.36, 0.29, 1.0), 1.30), puerta=(3.7, 0.96), luz=(2.2, 2.2, 0.75, 4.2)),
}
LATON = (0.62, 0.46, 0.20, 0.28)
ROBLE = (0.20, 0.095, 0.036, 1.0)
PVC = (0.46, 0.46, 0.44, 0.55)


def puerta_portal(B, F, a, h, hojas, madera=ROBLE):
    """Puerta de la escalera, hundida en su hueco: cerco, hojas con cuarterones abajo y cristal con barrotes arriba."""
    m = 0.06
    for (x0, x1, y0, y1, c) in ((-a / 2, -a / 2 + m, 0.0, h, 'fr'), (a / 2 - m, a / 2, 0.0, h, 'fl'), (-a / 2 + m, a / 2 - m, h - m, h, 'fb')):
        caja(B, F, x0, x1, y0, y1, 0.0, 0.07, madera, c, 'varnish')
    for s in (-1, 1):                                                       # tapajuntas sobre el paramento
        x0, x1 = sorted((s * a / 2, s * (a / 2 + 0.09)))
        caja(B, F, x0, x1, 0.0, h + 0.09, 0.22, 0.245, madera, 'frl', 'varnish')
    caja(B, F, -a / 2, a / 2, h, h + 0.09, 0.22, 0.245, madera, 'ftb', 'varnish')
    caja(B, F, -a / 2, a / 2, 0.0, 0.03, 0.0, 0.25, (0.62, 0.60, 0.56, 0.35), 'ft')
    an = (a - 2 * m) / hojas
    for k in range(hojas):
        x0 = -a / 2 + m + an * k + 0.003
        x1 = x0 + an - 0.006
        H = h - m - 0.004
        q = 0.095                                                           # montantes y peinazos
        for (p0, p1, y0, y1, c) in ((x0, x0 + q, 0.035, H, 'fr'), (x1 - q, x1, 0.035, H, 'fl'), (x0 + q, x1 - q, 0.035, 0.23, 'ft'), (x0 + q, x1 - q, 0.92, 1.04, 'ftb'), (x0 + q, x1 - q, H - 0.11, H, 'fb')):
            caja(B, F, p0, p1, y0, y1, 0.0, 0.045, madera, c, 'varnish')
        P = (x0 + q, x1 - q)
        for (y0, y1) in ((0.265, 0.555), (0.595, 0.885)):                   # cuarterones en punta de diamante achatada
            b, c = 0.035, 0.05
            o = [F.p(P[0] + b, y0, 0.02), F.p(P[1] - b, y0, 0.02), F.p(P[1] - b, y1, 0.02), F.p(P[0] + b, y1, 0.02)]
            e0, e1 = (0.23, 0.575) if y0 < 0.4 else (0.575, 0.92)           # moldura en bisel hasta el cerco: abierta, la ranura salía negra
            e = [F.p(P[0], e0, 0.044), F.p(P[1], e0, 0.044), F.p(P[1], e1, 0.044), F.p(P[0], e1, 0.044)]
            for i in range(4):
                B.poly('varnish', [e[i], e[(i + 1) % 4], o[(i + 1) % 4], o[i]], tuple(x * 0.78 for x in madera[:3]) + (1.0,), 'vc', frame=F)
            n = [F.p(P[0] + b + c, y0 + c, 0.042), F.p(P[1] - b - c, y0 + c, 0.042), F.p(P[1] - b - c, y1 - c, 0.042), F.p(P[0] + b + c, y1 - c, 0.042)]
            B.poly('varnish', n, madera, 'vc', frame=F)
            for i in range(4):
                B.poly('varnish', [o[i], o[(i + 1) % 4], n[(i + 1) % 4], n[i]], madera, 'vc', frame=F)
        B.quad_uv('glass', [F.p(P[0], 1.04, 0.018), F.p(P[1], 1.04, 0.018), F.p(P[1], H - 0.11, 0.018), F.p(P[0], H - 0.11, 0.018)], [(0, 0), (1, 0), (1, 1), (0, 1)], (0.95, 0.90, 0.80, 0.45), 'nb')
        xm = (P[0] + P[1]) / 2
        caja(B, F, xm - 0.012, xm + 0.012, 1.04, H - 0.11, 0.015, 0.04, madera, 'frl', 'varnish')
        for y in (1.04 + (H - 1.15) / 3, 1.04 + 2 * (H - 1.15) / 3):
            caja(B, F, P[0], P[1], y - 0.012, y + 0.012, 0.015, 0.038, madera, 'ftb', 'varnish')
    xh = 0.05 if hojas == 2 else a / 2 - m - 0.05
    caja(B, F, xh - 0.022, xh + 0.022, 0.96, 1.17, 0.045, 0.050, LATON, 'frltb', 'steel')
    tubo(B, F, [(xh, 1.09, 0.05), (xh, 1.09, 0.10), (xh + (0.10 if hojas == 2 else -0.10), 1.085, 0.105)], 0.009, LATON, 6)
    if hojas == 2:                                                          # llamador en la hoja fija
        cil(B, F, -0.055, 1.42, 0.045, 0.028, 0.012, LATON, 9, mat='steel', eje=F.W)
        tubo(B, F, [(-0.055 + 0.038 * math.sin(k * 1.047), 1.385 - 0.038 * math.cos(k * 1.047), 0.066) for k in range(7)], 0.006, LATON, 5)


def felpudo(B, F, u, w, a=0.80, d=0.46):
    """Felpudo de coco, algo girado, con la cenefa más oscura y una punta levantada."""
    r = PAL.rng_for('felpudo', round(F.O[0], 1), round(u, 1))
    S = sub(F, u, 0.0, w, yaw=r.choice((-1, 1)) * r.uniform(0.07, 0.095))
    nx, nz, P, K = 10, 6, [], []
    c1, c2 = (0.185, 0.125, 0.066), (0.115, 0.074, 0.040)
    for i in range(nx + 1):
        for j in range(nz + 1):
            s, t = i / nx * 2 - 1, j / nz * 2 - 1
            e = max(0.0, s * 0.8 + t * 0.7 - 1.12)
            P.append(S.p(s * a / 2 * (1 - 0.15 * e), 0.017 + 0.22 * e * e + r.uniform(-0.001, 0.001), t * d / 2 * (1 - 0.2 * e)))
            K.append((*(x * r.uniform(0.86, 1.1) for x in (c2 if i in (1, nx - 1) or j in (1, nz - 1) else c1)), 0.97))
    malla(B, P, [(i * (nz + 1) + j, i * (nz + 1) + j + 1, (i + 1) * (nz + 1) + j + 1, (i + 1) * (nz + 1) + j) for i in range(nx) for j in range(nz)], K)
    borde = [(i, nz) for i in range(nx + 1)], [(nx, j) for j in range(nz, -1, -1)], [(i, 0) for i in range(nx, -1, -1)], [(0, j) for j in range(nz + 1)]
    for L in borde:
        for (p, q) in zip(L, L[1:]):
            A, C_ = P[p[0] * (nz + 1) + p[1]], P[q[0] * (nz + 1) + q[1]]
            B.poly('flat', [(A[0], max(0.0, A[1] - 0.017), A[2]), (C_[0], max(0.0, C_[1] - 0.017), C_[2]), C_, A], (0.06, 0.04, 0.022, 0.97), 'vc')


def buzones(B, F, u, v, nx=4, ny=3, tinte=(1, 1, 1), semilla=0):
    """Bloque de buzones del portal en su mueble: cada puerta es una de las doce de la celda 'buzones', barajadas en cada portal, con
    alguna carta que asoma por la ranura."""
    r = PAL.rng_for('buzones', semilla)
    S = sub(F, u, v, 0.0)
    a, h = 0.26, 0.64 / 3
    W, H = nx * a / 2, ny * h / 2
    caja(B, S, -W, W, -H, H, 0.0, 0.13, (0.16, 0.075, 0.03, 1), 'rltb', 'varnish')
    caja(B, S, -W - 0.02, W + 0.02, H, H + 0.025, 0.0, 0.15, (0.13, 0.06, 0.025, 1), 'frltb', 'varnish')
    q = [(i, j) for i in range(4) for j in range(3) if (i, j) != (3, 1)]
    r.shuffle(q)
    q = q[:nx * ny - 1]
    q.insert(r.randrange(nx * ny), (3, 1))                                   # uno, sin puerta
    for k, (i, j) in enumerate((q * 2)[:nx * ny]):
        x, y = -W + a * (k % nx + 0.5), -H + h * (k // nx + 0.5)
        g = r.uniform(0.9, 1.0)
        lamina(B, 'buzones', S, x, y, 0.132, a, h, tuple(t * g for t in tinte), 0.42, parte=(i / 4, j / 3, (i + 1) / 4, (j + 1) / 3))
        if (i, j) != (3, 1) and r.random() < 0.32:                             # la ranura, a cuatro quintos de la puerta
            c = r.choice(((0.72, 0.66, 0.30), (0.74, 0.73, 0.70), (0.74, 0.73, 0.70), (0.55, 0.20, 0.14)))
            T = sub(S, x + r.uniform(-0.02, 0.02), y + h * 0.265, 0.128, cab=-0.35, lad=r.uniform(-0.06, 0.06))
            p = [T.p(-0.062, 0.0, 0.0), T.p(0.062, 0.0, 0.0), T.p(0.062, -0.006, 0.055), T.p(-0.062, -0.006, 0.055)]
            B.poly('flat', p[::-1], (*c, 0.6), 'vc')
            B.poly('flat', p, (*(x_ * 0.75 for x_ in c), 0.6), 'vc')


def contadores(B, F, u, v, rng, n=3):
    """Armario de contadores con una hoja abierta: fondo de madera con los contadores y sus hilos."""
    a, h = 0.30 * n, 0.96
    S = sub(F, u, v, 0.0)
    gris = (0.30, 0.33, 0.31, 0.45)
    for (x0, x1, y0, y1, c) in ((-a / 2, a / 2, h - 0.025, h, 'ftb'), (-a / 2, a / 2, 0.0, 0.025, 'ftb'), (-a / 2, -a / 2 + 0.025, 0.0, h, 'frl'), (a / 2 - 0.025, a / 2, 0.0, h, 'frl')):
        caja(B, S, x0, x1, y0, y1, 0.0, 0.17, gris, c)
    B.poly('varnish', [S.p(-a / 2, 0, 0.012), S.p(a / 2, 0, 0.012), S.p(a / 2, h, 0.012), S.p(-a / 2, h, 0.012)], (0.30, 0.19, 0.09, 1), 'vc', frame=S)
    for i in range(n):
        x = -a / 2 + a * (i + 0.5) / n
        caja(B, S, x - 0.095, x + 0.095, 0.50, 0.78, 0.012, 0.075, (0.045, 0.045, 0.05, 0.4), 'rltb')
        lamina(B, 'contador', S, x, 0.64, 0.076, 0.19, 0.28, rug=0.2)
        caja(B, S, x - 0.06, x + 0.06, 0.24, 0.36, 0.012, 0.055, (0.62, 0.61, 0.56, 0.4), 'frltb')
        for (dx, c) in ((-0.03, (0.05, 0.05, 0.05, 0.6)), (0.0, (0.03, 0.08, 0.28, 0.6)), (0.03, (0.24, 0.10, 0.04, 0.6))):
            tubo(B, S, [(x + dx, 0.51, 0.04), (x + dx * 1.6 + rng.uniform(-0.01, 0.01), 0.43, 0.05), (x + dx, 0.35, 0.03)], 0.004, c, 3, 'flat')
    T = sub(S, -a / 2 + 0.004, 0.0, 0.17, yaw=math.pi + 0.22)                # hoja abierta del todo, contra la pared
    caja(B, T, 0.0, a - 0.02, 0.0, h, 0.0, 0.018, gris, 'fkrltb')
    osc = tuple(x * 0.72 for x in gris[:3]) + (0.5,)
    b = a - 0.02
    for (x0, x1, y0, y1) in ((0.0, b, h - 0.05, h), (0.0, b, 0.0, 0.05), (0.0, 0.05, 0.05, h - 0.05), (b - 0.05, b, 0.05, h - 0.05)):
        caja(B, T, x0, x1, y0, y1, -0.012, 0.0, gris, 'kltrb')
    for y in (0.10, 0.80):                                                  # rejillas de ventilación
        for k in range(5):
            caja(B, T, b / 2 - 0.16, b / 2 + 0.16, y + 0.014 * k, y + 0.014 * k + 0.006, -0.001, 0.0, (0.02, 0.02, 0.02, 0.8), 'k')
            caja(B, T, b / 2 - 0.16, b / 2 + 0.16, y + 0.014 * k + 0.006, y + 0.014 * k + 0.011, -0.006, 0.0, osc, 'ktb')
    cil(B, T, b - 0.085, 0.48, 0.0, 0.016, 0.014, CROMO, 9, mat='steel', eje=tuple(-x for x in T.W))
    caja(B, T, b - 0.088, b - 0.082, 0.470, 0.490, -0.016, -0.013, (0.02, 0.02, 0.02, 0.6), 'k')
    for y in (0.14, 0.82):
        caja(B, T, -0.012, 0.012, y - 0.04, y + 0.04, -0.018, 0.0, ACERO, 'kltrb', 'steel')
    lamina(B, 'aviso_portal', sub(T, b / 2, 0.48, -0.003, yaw=math.pi), 0.0, 0.0, 0.0, 0.17, 0.24, rug=0.5)
    PR.ltube(B, 'flat', S, [(-a / 2 + 0.12, h, 0.05), (-a / 2 + 0.12, 2.86 - v, 0.04)], 0.016, color=PVC, seg=6)


def pvc(B, F, pts, r=0.011):
    tubo(B, F, pts, r, PVC, 5, 'flat')


def aparato(B, F, nombre, u, v, a, h, fondo=0.012, col=(0.62, 0.61, 0.56, 0.35)):
    """Interruptor, telefonillo o placa: cuerpo con la celda del atlas en el frente."""
    caja(B, F, u - a / 2, u + a / 2, v - h / 2, v + h / 2, 0.0, fondo, col, 'rltb')
    lamina(B, nombre, F, u, v, fondo + 0.001, a, h, rug=0.3)


def espejo(B, F, u, v, a=0.56, h=0.92):
    for (x0, x1, y0, y1, c) in ((-a / 2 - 0.06, a / 2 + 0.06, h / 2, h / 2 + 0.06, 'ftb'), (-a / 2 - 0.06, a / 2 + 0.06, -h / 2 - 0.06, -h / 2, 'ftb'), (-a / 2 - 0.06, -a / 2, -h / 2, h / 2, 'frl'), (a / 2, a / 2 + 0.06, -h / 2, h / 2, 'frl')):
        caja(B, F, u + x0, u + x1, v + y0, v + y1, 0.0, 0.035, (0.17, 0.085, 0.03, 1), c, 'varnish')
    B.poly('steel', [F.p(u - a / 2, v - h / 2, 0.02), F.p(u + a / 2, v - h / 2, 0.02), F.p(u + a / 2, v + h / 2, 0.02), F.p(u - a / 2, v + h / 2, 0.02)], (0.80, 0.81, 0.80, 0.03), 'vc')


def bici(B, F, rng, col=(0.03, 0.13, 0.10, 0.3)):
    """Bicicleta de paseo apoyada en el muro: u a lo largo, w hacia fuera; ladeada 9° hacia la pared."""
    S = sub(F, cab=-0.15)
    R = 0.335
    goma = (0.022, 0.022, 0.022, 0.8)
    for x in (-0.53, 0.53):
        n = 22
        tubo(B, S, [(x + R * math.cos(6.2832 * k / n), R + 0.016 + R * math.sin(6.2832 * k / n), 0.0) for k in range(n + 1)], 0.018, goma, 4, 'flat')
        tubo(B, S, [(x + (R - 0.025) * math.cos(6.2832 * k / n), R + 0.016 + (R - 0.025) * math.sin(6.2832 * k / n), 0.0) for k in range(n + 1)], 0.009, CROMO, 3)
        for k in range(8):
            t = k * 0.785 + 0.2
            z = 0.018 * (1 if k % 2 else -1)
            tubo(B, S, [(x + 0.02 * math.cos(t + 1), R + 0.016 + 0.02 * math.sin(t + 1), z), (x + (R - 0.03) * math.cos(t), R + 0.016 + (R - 0.03) * math.sin(t), 0.0)], 0.0022, CROMO, 3)
        cil(B, S, x, R + 0.016, -0.04, 0.02, 0.08, CROMO, 7, mat='steel', caras=(True, True), eje=S.W)
        tubo(B, S, [(x + (R + 0.035) * math.cos(t), R + 0.016 + (R + 0.035) * math.sin(t), 0.0) for t in (0.3, 0.85, 1.4, 1.95, 2.5, 3.0)], 0.020, col, 4, 'flat')
    y = R + 0.016
    sillin, pedal, tija, dire = (-0.17, 0.86), (-0.06, 0.29), (-0.145, 0.76), (0.37, 0.80)
    for pts, r in (((tija, pedal), 0.016), ((pedal, (0.41, 0.62)), 0.018), ((tija, (0.385, 0.735)), 0.014), (((-0.53, y), pedal), 0.010), (((-0.53, y), tija), 0.009), ((sillin, tija), 0.012),
                   ((dire, (0.42, 0.60), (0.455, 0.46), (0.53, y)), 0.014)):
        tubo(B, S, [(q[0], q[1], 0.0) for q in pts], r, col, 6, 'flat')
    tubo(B, S, [(0.37, 0.80, 0.0), (0.35, 0.93, 0.0)], 0.011, CROMO, 6)
    tubo(B, S, [(0.17, 0.95, -0.27), (0.30, 0.97, -0.24), (0.37, 0.94, -0.08), (0.37, 0.94, 0.08), (0.30, 0.97, 0.24), (0.17, 0.95, 0.27)], 0.011, CROMO, 6)
    for z in (-1, 1):
        tubo(B, S, [(0.17, 0.95, z * 0.27), (0.27, 0.966, z * 0.248)], 0.017, goma, 6, 'flat')
    cuerpo(B, [S.p(x, h, 0.0) for x, h in ((-0.31, 0.895), (-0.25, 0.90), (-0.14, 0.885), (-0.02, 0.89))], [0.05, 0.095, 0.05, 0.018], 7, (0.10, 0.045, 0.018), 0.45, ey=0.42)
    cil(B, S, pedal[0], pedal[1], 0.03, 0.085, 0.006, CROMO, 14, mat='steel', caras=(True, True), eje=S.W)
    for (d, z) in ((1, 0.05), (-1, -0.05)):
        tubo(B, S, [(pedal[0], pedal[1], z), (pedal[0] + d * 0.06, pedal[1] - d * 0.155, z)], 0.008, CROMO, 4)
        caja(B, S, pedal[0] + d * 0.06 - 0.045, pedal[0] + d * 0.06 + 0.045, pedal[1] - d * 0.155 - 0.01, pedal[1] - d * 0.155 + 0.01, z + (0.01 if d > 0 else -0.09), z + (0.09 if d > 0 else -0.01), goma, 'fkrltb')
    caja(B, S, -0.70, -0.36, 0.735, 0.75, -0.06, 0.06, (0.05, 0.05, 0.05, 0.5), 'fkrltb')           # portabultos
    tubo(B, S, [(-0.62, 0.735, 0.05), (-0.53, y, 0.05)], 0.006, (0.05, 0.05, 0.05, 0.5), 4, 'flat')
    T = sub(S, 0.56, 0.69, 0.0)                                             # cesta de mimbre
    cuerpo(B, [T.p(0, k, 0) for k in (0.0, 0.10, 0.22)], [0.12, 0.145, 0.165], 10, moteado((0.34, 0.20, 0.08), (0.16, 0.085, 0.03), rng), 0.85, ey=1.15, umbra=0.7, eje=T.V, arriba=T.W)
    cil(B, T, 0, 0.0, 0, 0.115, 0.215, (0.12, 0.065, 0.025, 0.9), 10, 0.16, caras=(True, False), dentro=True)


def carrito(B, F, rng):
    """Carro de la compra de loneta con ruedas: bolsa con caída, tapa con vivo, bolsillo y asa."""
    from . import int_comun as IC
    S = sub(F, cab=-0.14)
    for s in (-1, 1):
        tubo(B, S, [(s * 0.17, 0.06, -0.05), (s * 0.17, 0.95, -0.05), (s * 0.13, 1.0, -0.09), (0.0, 1.01, -0.11)], 0.009, CROMO, 6)
        rueda(B, S, s * 0.20, 0.075, -0.05, 0.075, 0.028, seg=11)
    tubo(B, S, [(-0.09, 1.012, -0.108), (0.09, 1.012, -0.108)], 0.016, (0.03, 0.03, 0.03, 0.7), 7, 'flat')
    f0, n = rng.uniform(0, 6.28), 24
    rojo, vivo = (0.20, 0.030, 0.040), (0.55, 0.48, 0.36)
    uv = IC.uv_lona(1.1, 0.75)
    for per, m in ((((0.10, 0.145, 0.105, 0.4), (0.13, 0.165, 0.125, 0.7), (0.30, 0.182, 0.142, 0.95), (0.46, 0.176, 0.146, 1.0), (0.60, 0.172, 0.134, 0.92), (0.72, 0.160, 0.118, 0.55)), 0.035),
                   (((0.665, 0.184, 0.146, 0.75), (0.685, 0.186, 0.148, 1.1), (0.755, 0.176, 0.136, 1.05), (0.785, 0.120, 0.085, 1.1), (0.792, 0.0, 0.0, 1.1)), 0.010)):
        P, C = [], []
        for j, (y, a, d, k) in enumerate(per):
            fp, fc = [], []
            for i in range(n + 1):
                t = -math.pi + 2 * math.pi * i / n
                q = 1.0 / max(abs(math.sin(t)) ** 4 + abs(math.cos(t)) ** 4, 1e-6) ** 0.25
                pl = math.sin(7 * t + f0 + 3 * y) * 0.6 + 0.4 * math.sin(11 * t - f0)
                q *= 1 + m * pl
                fp.append(S.p(math.sin(t) * a * q, y + 0.012 * math.sin(3 * t + f0) * (m > 0.02), 0.10 + math.cos(t) * d * q))
                c = vivo if m < 0.02 and j == 0 else rojo
                kk = k * (0.86 + 0.14 * pl)
                fc.append((c[0] * kk / 0.8, c[1] * kk / 0.8, c[2] * kk / 0.8, 0.95))
            P.append(fp)
            C.append(fc)
        IC.rejilla(B, 'fabric', P, C, lambda j, i: uv(i / n, per[j][0]))
    P = [[S.p(x * (1 - 0.06 * j / 3), 0.24 + 0.22 * j / 3, 0.262 + 0.014 * math.sin(math.pi * j / 3) * (1 - (x / 0.11) ** 2) - 0.012 * (abs(x) > 0.1)) for x in (-0.11, -0.06, 0.0, 0.06, 0.11)] for j in range(4)]
    IC.rejilla(B, 'fabric', P, [[(*(x * (0.7 if i in (0, 4) or j == 0 else 1.15) / 0.8 for x in rojo), 0.95) for i in range(5)] for j in range(4)], lambda j, i: uv(i / 20, j / 12))
    caja(B, S, -0.108, 0.108, 0.455, 0.468, 0.262, 0.270, (*vivo, 0.9), 'frltb')


def paraguero(B, F, rng):
    cil(B, F, 0, 0, 0, 0.115, 0.52, (0.10, 0.10, 0.10, 0.45), 11, 0.125, caras=(False, False), dentro=True)
    for (a, d, c) in ((0.4, 0.05, (0.02, 0.02, 0.025)), (2.6, 0.06, (0.12, 0.02, 0.03)), (4.4, 0.045, (0.03, 0.06, 0.14))):
        x, z = math.cos(a) * d, math.sin(a) * d
        cuerpo(B, [F.p(x * k, y, z * k) for y, k in ((0.05, 0.6), (0.35, 0.9), (0.70, 1.5), (0.73, 1.6))], [0.008, 0.022, 0.030, 0.0], 6, c, 0.7)
        tubo(B, F, [(x * 1.5, 0.70, z * 1.5), (x * 1.75, 0.86, z * 1.75), (x * 2.4, 0.90, z * 2.4), (x * 2.9, 0.86, z * 2.9)], 0.009, (0.16, 0.08, 0.03, 0.4), 5, 'flat')


def farol(B, F, caida):
    """Farol de forja colgado (F en el techo, v hacia arriba): cadena, cuerpo de cuatro cristales y bombilla."""
    hierro = (0.035, 0.034, 0.032, 0.5)
    tubo(B, F, [(0, 0, 0), (0, -caida + 0.42, 0)], 0.007, hierro, 5, 'flat')
    cil(B, F, 0, -0.03, 0, 0.05, 0.03, hierro, 9, caras=(True, False))
    S = sub(F, 0.0, -caida, 0.0, yaw=0.785)
    a, b, h = 0.075, 0.115, 0.27                                            # medio lado de abajo, de arriba y alto del cristal
    caja(B, S, -a - 0.012, a + 0.012, -0.02, 0.0, -a - 0.012, a + 0.012, hierro, 'fkrltb')
    caja(B, S, -b - 0.012, b + 0.012, h, h + 0.018, -b - 0.012, b + 0.012, hierro, 'fkrlb')
    for k in range(4):
        T = sub(S, yaw=k * math.pi / 2)
        B.poly('flat', [T.p(-b - 0.012, h + 0.018, b + 0.012), T.p(b + 0.012, h + 0.018, b + 0.012), T.p(0.03, h + 0.12, 0.03), T.p(-0.03, h + 0.12, 0.03)], hierro, 'vc')
        tubo(B, T, [(a, 0.0, a), (b, h, b)], 0.008, hierro, 4, 'flat')
        # cristal al ácido iluminado por dentro: más claro abajo, donde queda la bombilla
        B.quad_uv('emit', [T.p(-a, 0.0, a - 0.004), T.p(a, 0.0, a - 0.004), T.p(b, h, b - 0.004), T.p(-b, h, b - 0.004)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1.0, 0.66, 0.34, 0.030), 'nb')
    cil(B, S, 0, h + 0.115, 0, 0.028, 0.05, hierro, 7, 0.012)


def enlosado(B, x0, x1, z0, z1, liso, dib, cinta):
    """Baldosa hidráulica de 15 cm: campo liso, cenefa con dibujo y cinta oscura, 12 mm sobre la solera (la colisión sigue siendo la
    del suelo)."""
    y = 0.012

    def q(a, b, c, d, col):
        B.poly('glazed', [(a, y, d), (b, y, d), (b, y, c), (a, y, c)], col, 'lm')

    def marcos(e0, e1, col):
        for r in ((x0 + e0, x1 - e0, z0 + e0, z0 + e1), (x0 + e0, x1 - e0, z1 - e1, z1 - e0), (x0 + e0, x0 + e1, z0 + e1, z1 - e1), (x1 - e1, x1 - e0, z0 + e1, z1 - e1)):
            q(*r, col)
    marcos(0.0, 0.30, (*cinta, 1.0))
    marcos(0.30, 0.45, (*dib, 0.5))
    marcos(0.45, 0.60, (*cinta, 1.0))
    q(x0 + 0.60, x1 - 0.60, z0 + 0.60, z1 - 0.60, (*liso, 1.0))
    for x in (x0, x1):                                                      # canto de los umbrales
        a = [(x, 0.0, z1), (x, 0.0, z0), (x, y, z0), (x, y, z1)]
        B.poly('flat', a if x == x1 else a[::-1], (*(c * 0.6 for c in cinta), 0.5), 'vc')


def zaguan_poniente(B, lot, z0, z1):
    """Portal «bueno»: zócalo de azulejo azul, puerta doble de la escalera, buzones, contadores, espejo y la bici del chaval."""
    r = PAL.rng_for('zaguan', lot.id)
    A, C = marco((lot.x0, 0.0, z0)), marco((lot.x1, 0.0, z1), math.pi)
    for (F, corte) in ((A, (2.38 - 0.09, 3.62 + 0.09)), (C, None)):         # remate del zócalo y rodapié
        for (a, b) in (((0.24, corte[0]), (corte[1], 5.76)) if corte else ((0.24, 5.76),)):
            caja(B, F, a, b, 1.20, 1.235, 0.0, 0.022, (0.035, 0.09, 0.20, 0.25), 'ftrl')
            n = max(1, round((b - a) / 0.6))                                  # una sola fila con dibujo, entre dos cintas
            for i in range(n):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                B.poly('glazed', [F.p(p, 0.90, 0.003), F.p(q, 0.90, 0.003), F.p(q, 1.05, 0.003), F.p(p, 1.05, 0.003)], (0.045, 0.15, 0.34, 0.5), 'vc', frame=F)
            caja(B, F, a, b, 0.0, 0.10, 0.0, 0.012, (0.035, 0.05, 0.08, 0.35), 'ftrl')
    puerta_portal(B, sub(A, 3.0, 0.0, -0.22), 1.24, HOJA, 2)
    felpudo(B, A, 3.0, 0.42, 0.95, 0.50)
    aparato(B, A, 'telefonillo', 0.42, 1.48, 0.14, 0.29, 0.035, (0.45, 0.45, 0.44, 0.3))
    aparato(B, A, 'interruptor', 2.05, 1.38, 0.085, 0.085)
    cuadro(B, 'tablon', A, 1.28, 1.72, 0.04, 0.03, (0.20, 0.10, 0.04, 1), cristal=False)
    buzones(B, A, 4.55, 1.46, semilla=1)
    caja(B, A, 3.85, 3.99, 2.56, 2.66, 0.0, 0.05, PVC, 'frltb')               # caja de empalmes y tubo visto
    pvc(B, A, [(0.0, 2.86, 0.02), (6.0, 2.86, 0.02)])
    pvc(B, A, [(0.42, 2.86, 0.02), (0.42, 1.62, 0.02)])
    pvc(B, A, [(2.05, 2.86, 0.02), (2.05, 1.42, 0.02)])
    pvc(B, A, [(3.92, 2.86, 0.02), (3.92, 2.66, 0.02)])
    lamina(B, 'aviso_portal', A, 5.40, 1.60, 0.006, rug=0.6)
    if PR.kit_has(B, 'aspidistra_pot_01'):
        B.kitprop('aspidistra_pot_01', A.p(5.48, 0.0, 0.42), 0.6, 0.92)
    extintor(B, sub(C, 0.42, 0.0, 0.0))
    aparato(B, C, 'interruptor', 0.95, 1.38, 0.085, 0.085)
    pvc(B, C, [(0.95, 2.80, 0.02), (0.95, 1.42, 0.02)])
    pvc(B, C, [(0.95, 2.80, 0.02), (6.0, 2.80, 0.02)])
    espejo(B, C, 1.72, 1.78)
    bici(B, sub(C, 3.12, 0.0, 0.235), r)
    B.collider_box((lot.x1 - 4.00, 0.0, z1 - 0.42), (lot.x1 - 2.24, 0.98, z1), surface='metal', solid=True, shoot=False)
    contadores(B, C, 5.05, 1.22, r, 3)
    farol(B, marco((lot.x0 + 3.0, 3.0, (z0 + z1) / 2)), 0.80)
    papel(B, A, 1.5, 1.7, r, 'periodico')
    B.wear.append(dict(t='dirt', p=(lot.x0 + 3.0, z0 + 1.0), y=0.0, r=(2.2, 0.7), yaw=0.0, k=0.4, s=7051))


def zaguan_levante(B, lot, z0, z1):
    """Portal modesto: pintura a dos tonos con listón, puerta de una hoja, carro de la compra, paragüero y macetas."""
    r = PAL.rng_for('zaguan', lot.id)
    A, C = marco((lot.x0, 0.0, z0)), marco((lot.x1, 0.0, z1), math.pi)
    for (F, corte) in ((A, (3.7 - 0.48 - 0.09, 3.7 + 0.48 + 0.09)), (C, None)):
        for (a, b) in (((0.24, corte[0]), (corte[1], 5.76)) if corte else ((0.24, 5.76),)):
            caja(B, F, a, b, 1.285, 1.335, 0.0, 0.026, (0.17, 0.085, 0.035, 1), 'ftbrl', 'varnish')
            caja(B, F, a, b, 0.0, 0.12, 0.0, 0.015, (0.11, 0.055, 0.025, 1), 'ftrl', 'varnish')
    puerta_portal(B, sub(A, 3.7, 0.0, -0.22), 0.96, HOJA, 1, (0.045, 0.12, 0.085, 1.0))
    felpudo(B, A, 3.7, 0.40, 0.78, 0.44)
    aparato(B, A, 'telefonillo', 5.62, 1.48, 0.14, 0.29, 0.035, (0.45, 0.45, 0.44, 0.3))
    aparato(B, A, 'interruptor', 4.48, 1.45, 0.085, 0.085)
    buzones(B, A, 1.05, 1.52, 3, 3, (0.62, 0.86, 0.70), 2)
    cuadro(B, 'cuadro_pueblo', A, 2.35, 1.62, 0.04, 0.03, (0.20, 0.10, 0.04, 1))
    lamina(B, 'aviso_portal', A, 5.05, 1.62, 0.006, rug=0.6)
    pvc(B, A, [(0.0, 2.86, 0.02), (6.0, 2.86, 0.02)])
    pvc(B, A, [(5.62, 2.86, 0.02), (5.62, 1.62, 0.02)])
    pvc(B, A, [(4.48, 2.86, 0.02), (4.48, 1.49, 0.02)])
    aparato(B, C, 'cuadro_electrico', 0.62, 1.72, 0.34, 0.48, 0.09, (0.50, 0.50, 0.47, 0.4))
    pvc(B, C, [(0.62, 2.86, 0.03), (0.62, 1.96, 0.03)], 0.016)
    aparato(B, C, 'interruptor', 1.15, 1.45, 0.085, 0.085)
    cuadro(B, 'tablon', C, 2.25, 1.80, 0.04, 0.03, (0.20, 0.10, 0.04, 1), cristal=False)
    carrito(B, sub(C, 3.55, 0.0, 0.16, yaw=0.12), r)
    paraguero(B, sub(C, 4.15, 0.0, 0.17), r)
    B.collider_box((lot.x1 - 4.32, 0.0, z1 - 0.44), (lot.x1 - 3.30, 0.78, z1), surface='fabric', solid=True, shoot=False)
    extintor(B, sub(C, 4.75, 0.0, 0.0))
    lamina(B, 'salida', C, 5.45, 2.25, 0.008, rug=0.3)
    if PR.kit_has(B, 'aspidistra_pot_01'):
        B.kitprop('aspidistra_pot_01', C.p(5.50, 0.0, 0.40), 2.1, 0.85)
    if PR.kit_has(B, 'pot_geraniums_01'):
        B.kitprop('pot_geraniums_01', A.p(0.34, 0.0, 0.28), 1.0, 0.8)
    if PR.kit_has(B, 'wall_lantern_01'):
        F = marco((lot.x0 + 2.2, 2.62, z0))
        B.kitprop('wall_lantern_01', F.p(0.0, -0.05, 0.0), 0.0)
        PR.kit_emit_overlay(B, 'wall_lantern_01', F, off=(0.0, -0.05, 0.0), color=(1.0, 0.66, 0.34, 0.030))
    papel(B, A, 2.2, 1.9, r, 'carton_tapa')
    B.wear.append(dict(t='dirt', p=(lot.x0 + 3.0, z0 + 1.2), y=0.0, r=(2.4, 0.8), yaw=0.0, k=0.5, s=7052))


def construir(B, ctx, lot=None):
    desde = len(B.colliders)
    mercado(B, ctx)
    por = {l.id: l for l in ctx.lots}
    if 'W1c' in por:
        enlosado(B, -37.0, -31.0, -29.0, -26.0, (0.30, 0.125, 0.065), (0.045, 0.12, 0.26), (0.10, 0.045, 0.030))
        zaguan_poniente(B, por['W1c'], -29.0, -26.0)
    if 'W1e' in por:
        zaguan_levante(B, por['W1e'], -29.0, -26.0)
    todos = B.colliders
    for (y, r) in ((0.0, (-28.0, ZW, 8.0, -56.0)), (0.012, (-37.0, -29.0, -31.0, -26.0)), (0.0, (-18.0, -29.0, -12.0, -26.0))):      # sombra de contacto
        B.colliders = [q for q in todos[desde:] if q.get('center') is None and r[0] - 0.01 <= q['min'][0] and q['max'][0] <= r[2] + 0.01 and r[1] - 0.01 <= q['min'][2] and q['max'][2] <= r[3] + 0.01
                       or q.get('center') and r[0] <= q['center'][0] <= r[2] and r[1] <= q['center'][2] <= r[3]]
        IC.sombras_de(B, 0, r, 0.5, y)
    B.colliders = todos
