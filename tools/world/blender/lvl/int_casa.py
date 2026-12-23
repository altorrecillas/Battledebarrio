"""Casa del francotirador (lote E2d): tabiques, acabados y muebles de la planta baja y del primer piso.

La estructura (losas, escaleras, azotea) sigue en structures.sniper_house, que llama a envolvente(), suelos_techos() y
peldanos(); los muebles los pone construir(), que llama structures.vestir. Piezas comunes en int_comun.py.

Reparto (m; x este, z sur). Paso de puertas 1,40 m; la ruta oeste-este va por z 9,4…10,8.
  baja:  zaguán x<19 z>8,5 · taller x<20,9 z<8,5 · almacén x>20,9 z<8,5 · paso x>19 z>8,5 · lavadero x>23,5 z>11,5
  alta:  dormitorio x<20,4 z<6,6 · cocina x>20,4 z<6,6 · salón x<21,2 z>6,6 (y el rincón del tirador, z>11,3) · comedor
"""
import math

from . import palette as PAL
from . import props as PR
from .building import REVEAL, reveal
from .geo import Frame, poly_normal, rect_decompose, v_add, v_mul, v_norm, v_sub
from . import int_comun as C
from .int_comun import AI, cuadro, lamina, marco, portada

SUR, ESTE, NORTE, OESTE = 0.0, math.pi / 2, math.pi, -math.pi / 2      # hacia dónde mira el frente de un mueble
H1, H2 = 4.2, 7.35
TB, TA = 3.95, 7.10                                                    # techo de la planta baja y del primer piso
E = 0.12                                                               # grueso de los tabiques
PUERTA = 2.12                                                          # alto libre de las puertas
X0, Z0, X1, Z1 = 14.4, 2.4, 27.6, 14.6
F1 = (16.5, 23.5, 13.0, 14.6)                                          # escalera 1 (a primer piso)
F2 = (17.7, 23.5, 11.3, 12.9)                                          # escalera 2 (a azotea)

NOGAL, ROBLE, PINO, OSCURO = (0.17, 0.085, 0.042), (0.29, 0.165, 0.08), (0.44, 0.275, 0.135), (0.085, 0.045, 0.027)
BLANCO = (0.93, 0.91, 0.85)
ACERO, LATON, CROMO = (0.45, 0.45, 0.46, 0.35), (0.72, 0.5, 0.2, 0.25), (0.8, 0.8, 0.82, 0.12)
NEGRO = (0.03, 0.03, 0.032, 0.5)


# ================================================================================================ ayudas
def cara(dir_, pos):
    """Marco de una pared que mira a «dir_» (N, S, E, O) en el plano pos; v = cota del mundo. Ver u_()."""
    if dir_ == 'S':
        return Frame((0.0, 0.0, pos), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    if dir_ == 'N':
        return Frame((0.0, 0.0, pos), (-1, 0, 0), (0, 1, 0), (0, 0, -1))
    if dir_ == 'E':
        return Frame((pos, 0.0, 0.0), (0, 0, -1), (0, 1, 0), (1, 0, 0))
    return Frame((pos, 0.0, 0.0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))


def u_(dir_, t):
    """Coordenada del mundo (x en N/S, z en E/O) → u del marco de cara()."""
    return t if dir_ in 'SO' else -t


def m3(p, yaw=0.0, cab=0.0, lad=0.0):
    """Marco girado: yaw como marco(); cab inclina la parte alta hacia el frente; lad la vuelca hacia +u."""
    f = marco(p, yaw)
    U, V, W = f.U, f.V, f.W
    c, s = math.cos(cab), math.sin(cab)
    V, W = v_add(v_mul(V, c), v_mul(W, s)), v_sub(v_mul(W, c), v_mul(V, s))
    c, s = math.cos(lad), math.sin(lad)
    U, V = v_sub(v_mul(U, c), v_mul(V, s)), v_add(v_mul(V, c), v_mul(U, s))
    return Frame(tuple(p), U, V, W)


def listones(B, mat, F, x0, x1, y0, y1, z0, z1, c, mode='vc', faces='fkrltb', **k):
    """box_frame con la veta de la madera a lo largo de la pieza."""
    if mat in ('varnish', 'wood'):
        k.setdefault('uvframe', C.veta(F, abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))
    B.box_frame(mat, F, x0, x1, y0, y1, z0, z1, c if len(c) == 4 else (*c, 1.0), mode, faces=faces, **k)


def caja(B, mat, F, x0, x1, y0, y1, z0, z1, c, faces='fkrltb'):
    listones(B, mat, F, x0, x1, y0, y1, z0, z1, c, 'vc', faces)


def cil(B, mat, F, x, y, z, r, h, c, seg=10, caps=(False, True), rt=None, eje=None, inner=False):
    seg = min(seg, 5 if r < 0.012 else 8 if r < 0.05 else seg)
    B.cylinder(mat, F.p(x, y, z), r, h, seg=seg, color=c if len(c) == 4 else (*c, 1.0), mode='vc', caps=caps, radius_top=rt,
               axis=eje, inner=inner)


def tubo(B, mat, F, pts, r, c, seg=5):
    B.tube(mat, [F.p(*p) for p in pts], r, seg=seg, color=c if len(c) == 4 else (*c, 1.0), mode='vc')


def torno(B, mat, F, x, y, z, prof, c, seg=10):
    from .structures import lathe
    r = max(q[0] for q in prof)                                         # menos lados cuanto más pequeña es la pieza
    seg = min(seg, 8 if r < 0.05 else 12) if r <= 0.10 else seg
    lathe(B, mat, F.p(x, y, z), prof, seg, 0.0, c if len(c) == 4 else (*c, 1.0))


def cbox(B, x0, y0, z0, x1, y1, z1, sup='wood', shoot=False):
    B.collider_box((min(x0, x1), y0, min(z0, z1)), (max(x0, x1), y1, max(z0, z1)), surface=sup, solid=True, shoot=shoot)


def col(B, F, yaw, x0, x1, y0, y1, z0, z1, sup='wood', shoot=False):
    PR.col_local(B, F, yaw, x0, x1, y0, y1, z0, z1, sup, shoot=shoot)


def kit(B, pid, p, yaw=0.0, esc=1.0):
    return PR.kit_has(B, pid) and B.kitprop(pid, p, yaw, esc)


def malla(B, mat, P, uv, c, smooth=True, mode='vc'):
    """Rejilla de puntos P[fila][columna] (fila hacia arriba, columna a la derecha vista de frente); uv(s, t) → (u, v)."""
    nv, nu = len(P) - 1, len(P[0]) - 1
    pts = [p for f in P for p in f]
    polys, uvs = [], []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            polys.append((a, a + 1, a + nu + 2, a + nu + 1))
            uvs.append([uv(i / nu, j / nv), uv((i + 1) / nu, j / nv), uv((i + 1) / nu, (j + 1) / nv), uv(i / nu, (j + 1) / nv)])
    B._bucket_for(mat, mode, [pts[len(pts) // 2]]).add_shared(pts, polys, uvs, c if len(c) == 4 else (*c, 1.0), smooth)
    B.tri_count += 2 * len(polys)


def uv_celda(nombre, *parte):
    a, b, c, d = AI.uv(nombre, *parte)
    return lambda s, t: (a + (c - a) * s, b + (d - b) * t)


def uv_tela(ancho=1.0, fila=7, off=0.0):
    """Tela lisa (o a rayas: fila 0-5) del atlas de toldos."""
    a, b = (fila + 0.12) / PAL.AWNING_ROWS, (fila + 0.8) / PAL.AWNING_ROWS
    return lambda s, t: (off + s * ancho, a + (b - a) * t)


def tela(B, P, c, ancho=1.0, fila=7):
    malla(B, 'fabric', P, uv_tela(ancho, fila), c)


def tubo_tela(B, F, pts, r, c, seg=6):
    """Tubo de tela lisa (mangas, correas): B.tube repartiría sus UV por las rayas del atlas de toldos."""
    P, n = [], len(pts)
    for i, p in enumerate(pts):
        a, b = F.p(*pts[max(0, i - 1)]), F.p(*pts[min(n - 1, i + 1)])
        t = v_norm(v_sub(b, a))
        e1 = v_norm(v_sub(F.W, v_mul(t, sum(F.W[k] * t[k] for k in range(3)))))
        e2 = (t[1] * e1[2] - t[2] * e1[1], t[2] * e1[0] - t[0] * e1[2], t[0] * e1[1] - t[1] * e1[0])
        o = F.p(*p)
        P.append([v_add(o, v_add(v_mul(e1, math.cos(q) * r), v_mul(e2, math.sin(q) * r))) for q in [2 * math.pi * k / seg for k in range(seg + 1)]])
    tela(B, P, c, 0.5)


def pantalla(B, F, x, y, z, r, h, rt, c, seg=16):
    """Pantalla de lámpara de tela lisa, abierta por arriba y por abajo."""
    P = [[F.p(x + math.sin(a) * q, yy, z + math.cos(a) * q) for a in [2 * math.pi * i / seg for i in range(seg + 1)]] for (q, yy) in ((r, y), (rt, y + h))]
    tela(B, P, c, 1.0)


def plegado(B, F, sx, sy, sz, c, mat='fabric'):
    """Prenda doblada o paquete blando: un prisma de cantos achaflanados."""
    k = min(sy * 0.3, 0.012)
    P = [[F.p(a * (sx / 2 - d), y, b * (sz / 2 - d)) for (a, b) in ((-1, 1), (1, 1), (1, -1), (-1, -1), (-1, 1))] for (y, d) in ((0, k), (sy * 0.5, 0.0), (sy, k))]
    malla(B, mat, P, uv_tela() if mat == 'fabric' else (lambda a, t: (a, t * sy)), c, False)
    malla(B, mat, [[P[2][0], P[2][1]], [P[2][3], P[2][2]]], uv_tela() if mat == 'fabric' else (lambda a, t: (a * sx, t * sz)), c, False)


def blando(B, mat, F, sx, sy, sz, r, c, n=2, abombe=0.0, escala=1.0):
    """Bloque de cantos redondeados (colchón, cojín, saco, mochila, electrodoméstico): base centrada en el origen de F."""
    def anillo(d, y):
        a, b, rc = sx / 2 - d, sz / 2 - d, max(0.004, r - d * 0.6)
        out = []
        for k, (qx, qz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(n + 1):
                t = math.pi / 2 * (k + j / n)
                out.append(F.p(qx * (a - rc) + math.cos(t) * rc, y, qz * (b - rc) + math.sin(t) * rc))
        return out
    niv = [(r, 0.0), (0.3 * r, 0.3 * r), (0.0, r), (0.0, sy - r), (0.3 * r, sy - 0.3 * r), (r, sy)]
    an = [anillo(d, y) for (d, y) in niv]
    if abombe:
        an.append([v_add(F.p(0, sy + abombe * 0.75, 0), v_mul(v_sub(p, F.p(0, sy, 0)), 0.55)) for p in an[-1]])
    N = len(an[0])
    pts = [p for q in an for p in q] + [F.p(0, sy + abombe, 0), F.p(0, 0, 0)]
    per = 2 * (sx + sz) * escala
    polys, uvs = [], []
    alt = [y * escala for (_, y) in niv] + ([sy * escala + 0.1] if abombe else [])
    for k in range(len(an) - 1):
        for i in range(N):
            j = (i + 1) % N
            polys.append((k * N + j, k * N + i, (k + 1) * N + i, (k + 1) * N + j))
            uvs.append([(-per * (i + 1) / N, alt[k]), (-per * i / N, alt[k]), (-per * i / N, alt[k + 1]), (-per * (i + 1) / N, alt[k + 1])])
    t = (len(an) - 1) * N
    for i in range(N):
        j = (i + 1) % N
        for (a, b, m, y) in ((t + j, t + i, len(pts) - 2, alt[-1]), (i, j, len(pts) - 1, 0.0)):
            polys.append((a, b, m))
            uvs.append([(per * (i + 1) / N, y), (per * i / N, y), (per * (i + 0.5) / N, y + 0.1)])
    if mat == 'fabric':                                                # la tela lisa ocupa una franja del atlas
        f = uv_tela()
        uvs = [[f(u, (abs(v) * 0.9) % 1.0) for (u, v) in q] for q in uvs]
    B._bucket_for(mat, 'vc', [F.p(0, sy / 2, 0)]).add_shared(pts, polys, uvs, c if len(c) == 4 else (*c, 1.0), True)
    B.tri_count += 2 * len(polys)


def almohada(B, F, w, h, g, c, celda=None, n=8, rug=0.95):
    """Cojín, almohada o saco: dos caras abombadas, con canto, esquinas redondas y las arrugas que tiran de ellas; centrado en F, cara a +w."""
    r = PAL.rng_for('casa_almohada', round(F.O[0], 2), round(F.O[1], 2), round(F.O[2], 2))
    f = [r.uniform(0, 6.28) for _ in range(4)]
    T = [-1.0, -0.94] + [-0.94 + 1.88 * i / (n - 2) for i in range(1, n - 2)] + [0.94, 1.0]      # la primera vuelta es el canto
    for lado in (1, -1):
        P = []
        for t in T:
            fila = []
            for s0 in T:
                s = s0 * lado
                e = max(0.0, (1 - abs(s) ** 2.4) * (1 - abs(t) ** 2.4)) ** 0.42
                m = max(abs(s), abs(t))
                k = 1 - 0.055 * (1 - (abs(s) * abs(t))) * m ** 4 - 0.07 * (abs(s) * abs(t)) ** 5
                ar = 0.075 * g * (math.sin(11 * s + 5 * t + f[0]) + math.sin(6 * s - 12 * t + f[1]) + 0.7 * math.sin(17 * s * t + f[2])) * (0.35 + 0.65 * m) * min(1.0, (1 - m) * 9)
                fila.append(F.p(s * w / 2 * k, t * h / 2 * k, lado * (g / 2 * e + ar)))
            P.append(fila)
        if celda:
            malla(B, 'estancias', P, uv_celda(celda), (*c[:3], rug))
        else:
            tela(B, P, c, w)


def disco(B, nombre, fr, u, v, w, r, color=(1, 1, 1), rug=0.4, seg=20):
    """Celda redonda del atlas (reloj, plato, diana) recortada en círculo."""
    a, b, c, d = AI.uv(nombre)
    pts, uvs = [], []
    for i in range(seg):
        t = 2 * math.pi * i / seg
        s, k = math.cos(t), math.sin(t)
        pts.append(fr.p(u + s * r, v + k * r, w))
        uvs.append((a + (c - a) * (0.5 + 0.5 * s), b + (d - b) * (0.5 + 0.5 * k)))
    B.quad_uv('estancias', pts, uvs, (*color, rug), 'vc')


def mueble(B, F, w, h, d, c, mat='varnish', faces='frlt', patas=0.0):
    caja(B, mat, F, -w / 2, w / 2, patas, h, 0.0, d, c, faces + ('b' if patas else ''))
    if patas:
        for x in (-w / 2 + 0.05, w / 2 - 0.05):
            for z in (0.05, d - 0.05):
                cil(B, mat, F, x, 0.0, z, 0.016, patas, c, seg=6, caps=(False, False), rt=0.026)


def hoja_panel(B, F, x0, x1, y0, y1, z, c, mat='varnish', m=0.06, res=0.014, tirador=None, fondo=False):
    """Puerta o frente de cajón sobre el plano z del marco F: cerco resaltado y tablero hundido con su bisel."""
    c = c if len(c) == 4 else (*c, 1.0)
    if m <= 0.03 or x1 - x0 < 2 * m + 0.07 or y1 - y0 < 2 * m + 0.07:   # cajón: frente liso y tirador
        caja(B, mat, F, x0, x1, y0, y1, z, z + res, c, 'frltb')
    else:
        caja(B, mat, F, x0, x0 + m, y0, y1, z, z + res, c, 'fltb')
        caja(B, mat, F, x1 - m, x1, y0, y1, z, z + res, c, 'frtb')
        caja(B, mat, F, x0 + m, x1 - m, y0, y0 + m, z, z + res, c, 'fb')
        caja(B, mat, F, x0 + m, x1 - m, y1 - m, y1, z, z + res, c, 'ft')
        b = min(0.022, m * 0.4)
        bisel(B, mat, F, (x0 + m, x1 - m, y0 + m, y1 - m), (x0 + m + b, x1 - m - b, y0 + m + b, y1 - m - b), z + res, z + 0.003,
              (c[0] * 0.95, c[1] * 0.95, c[2] * 0.95, c[3]))
    if tirador:
        cil(B, 'steel', F, *tirador, z + res, 0.011, 0.022, LATON, seg=6, eje=F.W, rt=0.016)


def bisel(B, mat, F, o, i, w0, w1, c, cara=1):
    """Tablero de dentro (rectángulo i = x0, x1, y0, y1, en el plano w1) y los cuatro planos inclinados que lo unen al cerco (o, plano w0).
    Así la ranura no queda abierta: abierta salía negra, porque la luz va por vértice y sus esquinas caen a la sombra."""
    e = lambda r, w: [F.p(r[0], r[2], w), F.p(r[1], r[2], w), F.p(r[1], r[3], w), F.p(r[0], r[3], w)]
    A, D = e(o, w0), e(i, w1)
    k = (c[0] * 0.74, c[1] * 0.74, c[2] * 0.74, c[3])
    for j in range(4):
        q = [A[j], A[(j + 1) % 4], D[(j + 1) % 4], D[j]]
        B.poly(mat, q if cara > 0 else q[::-1], k, 'vc', frame=F)
    B.poly(mat, D if cara > 0 else D[::-1], c, 'vc', frame=F)


# ================================================================================================ paredes
def recorta(P, k, lim, mayor):
    """Recorta el polígono 2D P por la recta coord[k] = lim (Sutherland-Hodgman)."""
    out = []
    for i, p in enumerate(P):
        q = P[(i + 1) % len(P)]
        dp, dq = (p[k] - lim) * (1 if mayor else -1), (q[k] - lim) * (1 if mayor else -1)
        if dp >= 0:
            out.append(p)
        if dp * dq < 0:
            t = dp / (dp - dq)
            out.append(tuple(p[j] + (q[j] - p[j]) * t for j in range(2)))
    return out


def pared(B, fr, P, suelo, bandas):
    """Polígono (u, v) de una pared, partido en bandas horizontales [(alto sobre el suelo o None, material, color)]."""
    y = suelo
    for (h, mat, c) in bandas:
        y1 = suelo + h if h else 1e3
        q = recorta(recorta(P, 1, y, True), 1, y1, False)
        y = y1
        if len(q) >= 3:
            p3 = [fr.p(u, v) for (u, v) in q]
            n = poly_normal(p3)
            if sum(n[i] * fr.W[i] for i in range(3)) < 0:
                p3.reverse()
            B.poly(mat, p3, c if len(c) == 4 else (*c, 1.0), 'lm', frame=fr)


def rect(a, b, c, d):
    return [(a, b), (c, b), (c, d), (a, d)]


GL = 'glazed'
ZAG = [(0.15, GL, (0.05, 0.13, 0.10, 1)), (1.20, GL, (0.045, 0.10, 0.30, 0.5)), (1.35, GL, (0.50, 0.23, 0.05, 1)), (None, 'plaster', (1.0, 0.93, 0.78))]
TAL = [(1.30, 'plaster_old', (0.55, 0.66, 0.57)), (1.335, 'plaster', (0.16, 0.2, 0.17)), (None, 'plaster_old', (0.97, 0.94, 0.86))]
ALM = [(None, 'plaster_old', (0.97, 0.93, 0.84))]
PAS = [(1.20, 'plaster', (0.86, 0.56, 0.24)), (1.235, 'plaster', (0.30, 0.12, 0.05)), (None, 'plaster', (0.99, 0.96, 0.88))]
LAV = [(1.50, GL, (0.84, 0.84, 0.79, 1)), (1.65, GL, (0.045, 0.13, 0.26, 1)), (None, 'plaster', (0.80, 0.90, 0.92))]
SAL = [(None, 'plaster', (0.93, 0.84, 0.64))]
COM = [(None, 'plaster', (0.80, 0.86, 0.74))]
DOR = [(None, 'plaster', (0.83, 0.90, 0.92))]
COC = [(1.35, GL, (0.86, 0.85, 0.79, 1)), (1.50, GL, (0.10, 0.22, 0.09, 0.5)), (None, 'plaster', (0.98, 0.90, 0.66))]
COCF = [(1.95, GL, (0.86, 0.85, 0.79, 1)), (2.10, GL, (0.10, 0.22, 0.09, 0.5)), (None, 'plaster', (0.98, 0.90, 0.66))]
RODAPIE = {'ZAG': None, 'TAL': (0.10, 0.11, 0.10), 'ALM': (0.2, 0.19, 0.17), 'PAS': (0.17, 0.07, 0.035)}

# tramos de cada fachada por dentro: (desde, hasta, bandas) en x (N, S) o z (O, E)
FACHADA = {
    0: {'N': [(X0, 20.9, TAL), (20.9, X1, ALM)], 'S': [(X0, 23.5, ZAG), (23.5, X1, LAV)],
        'O': [(Z0, 8.5, TAL), (8.5, Z1, ZAG)], 'E': [(Z0, 8.5, ALM), (8.5, 11.5, PAS), (11.5, Z1, LAV)]},
    1: {'N': [(X0, 20.4, DOR), (20.4, X1, COCF)], 'S': [(X0, 17.7, SAL), (17.7, X1, COM)],
        'O': [(Z0, 6.6, DOR), (6.6, Z1, SAL)], 'E': [(Z0, 6.6, COC), (6.6, Z1, COM)]},
}
MIRA = {'N': ('S', Z0), 'S': ('N', Z1), 'O': ('E', X0), 'E': ('O', X1)}      # la cara interior de cada fachada


def envolvente(B, ctx, lot):
    """Caras interiores de los muros de fachada (sustituye a structures.inner_shell: cada cuarto lleva su acabado), con sus
    huecos, los derrames, la carpintería vista desde dentro y las pantallas de sombra ocultas de inner_shell."""
    T, EXT, OCC = 0.4, 0.25, 0.15
    fach = {f['side']: f for f in ctx.facades if f['lot'] == lot.id}
    marcoc = PAL.rgba(lot.st['frame'])
    for piso, (y0, y1) in enumerate(((0.0, TB), (H1, TA))):
        H = {}
        for lado in 'NSOE':
            d, pos = MIRA[lado]
            fi = cara(d, pos)
            hs = H[lado] = []
            f = fach.get({'O': 'W'}.get(lado, lado))
            for o in (f['ops'] if f else ()):
                if o.v1 <= y0 or o.v0 >= y1 or (o.kind == 'shop' and o.p.get('shutter', 0.0) >= 0.99):
                    continue
                fr = f['frame']
                pa, pb = fr.p(o.u0, 0), fr.p(o.u1, 0)
                k = 0 if lado in 'NS' else 2
                a, b = sorted((u_(d, pa[k]), u_(d, pb[k])))
                hs.append((a, max(o.v0, y0), b, min(o.v1, y1), (min(pa[k], pb[k]), max(pa[k], pb[k]))))
                if o.kind in ('window', 'balcony', 'gwindow'):
                    tr = [t for t in FACHADA[piso][lado] if t[0] <= hs[-1][4][0] < t[1]][0][2][-1][2]
                    reveal(B, fr, o, T, 'plaster', tr, bottom=(o.kind != 'balcony'), w_out=-REVEAL)
                    if o.kind != 'balcony':
                        listones(B, 'varnish', fr, o.u0 - 0.05, o.u1 + 0.05, o.v0 - 0.04, o.v0, -T - 0.06, -REVEAL, (*ROBLE, 1), 'vc', faces='ktbrl')
                    else:                                              # umbral
                        listones(B, 'varnish', fr, o.u0, o.u1, o.v0 - 0.05, o.v0, -T, -REVEAL, (*NOGAL, 1), 'vc', faces='tk')
                    carpinteria(B, fr, o, marcoc)
        for lado in 'NSOE':
            d, pos = MIRA[lado]
            fi = cara(d, pos)
            L0, L1 = (X0, X1) if lado in 'NS' else (Z0, Z1)
            for (a, b, bandas) in FACHADA[piso][lado]:
                ua, ub = sorted((u_(d, a), u_(d, b)))
                hs = [(h[0] - ua, h[1] - y0, h[2] - ua, h[3] - y0) for h in H[lado] if h[2] > ua and h[0] < ub]
                for (p, q, r, s) in rect_decompose(ub - ua, y1 - y0, hs):
                    pared(B, fi, rect(ua + p, y0 + q, ua + r, y0 + s), y0, bandas)
            # extremos dentro del muro vecino y pantalla de sombra: ver inner_shell (el sol bajo dibujaba rayas en las esquinas)
            ua, ub = sorted((u_(d, L0), u_(d, L1)))
            blanco = (0.95, 0.92, 0.85, 1)
            for (p, q) in ((ua - EXT, ua), (ub, ub + EXT)):
                B.poly('plaster', [fi.p(p, y0), fi.p(q, y0), fi.p(q, y1), fi.p(p, y1)], blanco, 'vc', frame=fi)
            hs = [(h[0] - ua + EXT, h[1] - y0 + OCC, h[2] - ua + EXT, h[3] - y0 + OCC) for h in H[lado]]
            for (p, q, r, s) in rect_decompose(ub - ua + 2 * EXT, y1 - y0 + 2 * OCC, hs):
                p, r, q, s = p + ua - EXT, r + ua - EXT, q + y0 - OCC, s + y0 - OCC
                B.poly('plaster', [fi.p(p, q, -0.2), fi.p(r, q, -0.2), fi.p(r, s, -0.2), fi.p(p, s, -0.2)], blanco, 'vc', frame=fi)


def carpinteria(B, fr, o, c):
    """La ventana vista desde dentro (window_unit solo tiene caras hacia la calle): cercos, parteluz, travesaño y cremona."""
    if o.p.get('abierta'):                                   # hueco abierto: el cerco y las hojas los pone building.ventana_abierta
        return
    d, m = -REVEAL, 0.055
    um = (o.u0 + o.u1) / 2
    k = (c[0], c[1], c[2], 0.3)
    piezas = [(o.u0, o.u0 + m, o.v0, o.v1), (o.u1 - m, o.u1, o.v0, o.v1), (o.u0 + m, o.u1 - m, o.v1 - m, o.v1),
              (o.u0 + m, o.u1 - m, o.v0, o.v0 + m * 1.6), (um - 0.045, um + 0.045, o.v0 + m, o.v1 - m)]
    if o.h > 2.0:
        piezas += [(o.u0 + m, o.u1 - m, o.v1 - 0.53, o.v1 - 0.47), (o.u0 + m, o.u1 - m, o.v0 + m, o.v0 + 0.55)]
    for (a, b, p, q) in piezas:
        B.box_frame('enamel', fr, a, b, p, q, d - 0.025, d + 0.02, k, 'vc', faces='krltb')
    B.tube('steel', [fr.p(um, o.v0 + 0.15, d - 0.035), fr.p(um, o.v1 - 0.2, d - 0.035)], 0.006, seg=5, color=LATON, mode='vc')
    B.box_frame('steel', fr, um - 0.012, um + 0.07, o.v0 + min(1.05, o.h * 0.45), o.v0 + min(1.05, o.h * 0.45) + 0.02, d - 0.06, d - 0.04, LATON, 'vc')


def tabique(B, eje, pos, a, b, y0, y1, huecos, lado_a, lado_b, ra=None, rb=None, jamba=NOGAL):
    """Tabique de 12 cm a lo largo de x (eje 'x', en z = pos) o de z. huecos [(desde, hasta)]. lado_a: bandas de la cara que
    mira al sur / este; lado_b: la que mira al norte / oeste. ra, rb: color del rodapié."""
    da, db = ('S', 'N') if eje == 'x' else ('E', 'O')
    for (d, s, bandas, rod) in ((da, 1, lado_a, ra), (db, -1, lado_b, rb)):
        fr = cara(d, pos + s * E / 2)
        ua, ub = sorted((u_(d, a), u_(d, b)))
        hs = [(min(u_(d, p), u_(d, q)) - ua, 0.0, max(u_(d, p), u_(d, q)) - ua, PUERTA + 0.03) for (p, q) in huecos]
        for (p, q, r, t) in rect_decompose(ub - ua, y1 - y0, hs):
            pared(B, fr, rect(ua + p, y0 + q, ua + r, y0 + t), y0, bandas)
        if rod:
            x = ua
            for h in sorted(hs) + [(ub - ua, 0, 0, 0)]:
                if ua + h[0] - x > 0.1:
                    zocalillo(B, fr, x, ua + h[0] - (0.07 if h[2] else 0.0), y0, rod)
                x = ua + h[2] + 0.07
    x = a
    for (p, q) in sorted(huecos) + [(b, b)]:
        if p - x > 0.02:
            _cbt(B, eje, pos, x, p, y0, y1)
        if q > p:
            _cbt(B, eje, pos, p, q, y0 + PUERTA, y1)
            cerco(B, eje, pos, p, q, y0, jamba)
        x = q


def _cbt(B, eje, pos, a, b, y0, y1):
    if eje == 'x':
        cbox(B, a, y0, pos - E / 2, b, y1, pos + E / 2, 'plaster')
    else:
        cbox(B, pos - E / 2, y0, a, pos + E / 2, y1, b, 'plaster')


def zocalillo(B, fr, a, b, y, c, h=0.09):
    B.box_frame('flat', fr, a, b, y, y + h, 0.0, 0.014, (*(k * 0.8 for k in c), 0.62), 'vc', faces='ftrl')     # mate: con barniz, a ras de luz parecía chapa


def cerco(B, eje, pos, a, b, y, c):
    """Cerco de puerta en un hueco de tabique: forro de las jambas y tapajuntas por las dos caras."""
    g, w = 0.03, E / 2 + 0.012
    fr = cara('S' if eje == 'x' else 'O', pos)                           # u = x o z
    c = (*c, 1.0)
    h = y + PUERTA
    for (p, q) in ((a, a + g), (b - g, b)):
        listones(B, 'varnish', fr, p, q, y, h, -w, w, c, 'vc', faces='rlfk')
    listones(B, 'varnish', fr, a, b, h, h + 0.03, -w, w, c, 'vc', faces='bfk')
    for s in (1, -1):
        w0, w1 = sorted((s * E / 2, s * (E / 2 + 0.018)))
        cs = 'f' if s > 0 else 'k'
        for (p, q) in ((a - 0.065, a + 0.004), (b - 0.004, b + 0.065)):
            listones(B, 'varnish', fr, p, q, y, h + 0.09, w0, w1, c, 'vc', faces=cs + 'rl')
        listones(B, 'varnish', fr, a - 0.065, b + 0.065, h + 0.02, h + 0.09, w0, w1, c, 'vc', faces=cs + 'tb')


def hoja(B, x, z, dirx, dirz, ancho, y, c, alto=PUERTA - 0.03, mat='varnish', choca=True):
    """Hoja de puerta de cuarterones a dos caras, desde la bisagra (x, z) en la dirección dada."""
    F = Frame((x, y + 0.012, z), (dirx, 0, dirz), (0, 1, 0))
    c = c if len(c) == 4 else (*c, 1.0)
    h, g, m = alto - 0.012, 0.018, 0.085
    caja(B, mat, F, 0, m, 0, h, -g, g, c, 'fklt')
    caja(B, mat, F, ancho - m, ancho, 0, h, -g, g, c, 'fkrt')
    for (p, q, f) in ((0.0, 0.2, 'fkb'), (0.86, 1.0, 'fk'), (h - 0.11, h, 'fkt')):
        caja(B, mat, F, m, ancho - m, p, q, -g, g, c, f)
    k = (c[0] * 0.95, c[1] * 0.95, c[2] * 0.95, c[3])
    for (p, q) in ((0.2, 0.86), (1.0, h - 0.11)):
        for s in (1, -1):
            bisel(B, mat, F, (m, ancho - m, p, q), (m + 0.03, ancho - m - 0.03, p + 0.03, q - 0.03), s * g, s * 0.007, k, s)
    for s in (1, -1):
        zz = s * (g + 0.004)
        caja(B, 'steel', F, ancho - 0.065, ancho - 0.025, 0.93, 1.1, min(zz, zz - s * 0.004), max(zz, zz - s * 0.004), LATON, 'fk')
        tubo(B, 'steel', F, [(ancho - 0.045, 1.04, s * g), (ancho - 0.045, 1.04, s * (g + 0.05)), (ancho - 0.15, 1.035, s * (g + 0.05))], 0.009, LATON, 4)
    if choca:
        p = F.p(ancho / 2, 0, 0)
        B.collider_obox((p[0], y, p[2]), (ancho, alto, 0.05), math.atan2(-F.U[2], F.U[0]), surface='wood', solid=True, shoot=False)


TABICAS = {True: ((0.045, 0.11, 0.27), (0.80, 0.77, 0.68)), False: ((0.36, 0.13, 0.035), (0.80, 0.77, 0.68))}      # azulejo liso de dos colores


def puerta2(B, eje, pos, a, b, y, lado, c, ang=(100, 165), mat='varnish'):
    """Dos hojas (vanos de 1,46 m) que abren hacia lado (+1 sur / este, −1 norte / oeste). ang: grados de apertura de cada una;
    por encima de 150 van pegadas al tabique y no llevan colisión."""
    w = (b - a) / 2 - 0.035
    for (h, s, g) in ((a + 0.03, 1, ang[0]), (b - 0.03, -1, ang[1])):
        t = math.radians(g)
        du, dw = s * math.cos(t), lado * math.sin(t)
        o = pos + lado * (E / 2 + 0.024)
        if eje == 'x':
            hoja(B, h, o, du, dw, w, y, c, mat=mat, choca=g < 150)
        else:
            hoja(B, o, h, dw, du, w, y, c, mat=mat, choca=g < 150)


def hojas_abiertas(B, ctx):
    """Colisión de las hojas de balcón abiertas hacia dentro (building.ventana_abierta las dibuja sin ella): 5 cm de grueso; el paso sigue libre."""
    for f in ctx.facades:
        if f['lot'] != 'E2d':
            continue
        fr = f['frame']
        for o in f['ops']:
            if not o.p.get('abierta'):
                continue
            hw = (o.w - 0.11) / 2
            for s, ang in ((1, math.radians(97)), (-1, math.radians(84))):
                U = tuple(fr.U[i] * math.cos(ang) * s - fr.W[i] * math.sin(ang) for i in range(3))
                p = fr.p(o.u0 + 0.055 if s > 0 else o.u1 - 0.055, o.v0, -REVEAL - 0.02)
                B.collider_obox((p[0] + U[0] * hw / 2, p[1], p[2] + U[2] * hw / 2), (hw, 1.9, 0.05), math.atan2(-U[2], U[0]), surface='wood', solid=True, shoot=False)


def peldanos(B, xa, xb, ya, yb, z0, z1, lados, zocalo=False):
    """Escalera de pueblo: huella de barro, mamperlán de madera y tabica de azulejo liso, un color sí y otro no."""
    n = int(round((yb - ya) / 0.19))
    h, run = (yb - ya) / n, (xb - xa) / n
    k = 0.15 / h
    for i in range(n):
        p, q, y = xa + run * i, xa + run * (i + 1), ya + h * (i + 1)
        lo, hi = min(p, q), max(p, q)
        d = 'O' if run > 0 else 'E'
        fr = cara(d, p)
        u0, u1 = sorted((u_(d, z0), u_(d, z1)))
        for j in range(3):                                              # en tres trozos: la luz va por vértice
            za, zb = z0 + (z1 - z0) * j / 3, z0 + (z1 - z0) * (j + 1) / 3
            B.box('terrace', (lo, y - 0.01, za), (hi, y, zb), BARRO, 'vc', faces='t')
            a, b = u0 + (u1 - u0) * j / 3, u0 + (u1 - u0) * (j + 1) / 3
            B.quad_uv(GL, [fr.p(a, y - h), fr.p(b, y - h), fr.p(b, y), fr.p(a, y)],
                      [((a - u0) * k, 0), ((b - u0) * k, 0), ((b - u0) * k, 0.15), ((a - u0) * k, 0.15)], (*TABICAS[bool(zocalo)][i % 2], 1.0), 'vc')
        listones(B, 'varnish', fr, u0, u1, y - 0.045, y + 0.004, -0.05, 0.022, (*NOGAL, 1), 'vc', faces='ftbk')
        for (sd, c) in lados:
            zz, w = (z0, (0, 0, -1)) if sd == '-z' else (z1, (0, 0, 1))
            tri = [(p, y - h, zz), (p, y, zz), (q, y, zz)]
            if poly_normal(tri)[2] * w[2] < 0:
                tri.reverse()
            if zocalo and max(p, q) < 19.0:                             # al pie, el azulejo del zaguán
                pared(B, cara('N', z0), [(-v[0], v[1]) for v in tri], 0.0, ZAG)
            else:
                B.poly('plaster', tri, (*c, 1), 'vc')


BARRO = (0.76, 0.98, 0.84, 1)         # la baldosa de terraza (roja) apagada a barro cocido, sin que tire a morado


def suelos_techos(B):
    """Pavimentos de cada cuarto, techo de rollizos del primer piso y los cierres de las dos escaleras."""
    def suelo(mat, x0, z0, x1, z1, y, c):
        B.poly(mat, [(x0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0)], c, 'lm')
    # planta baja: el zaguán lleva baldosa hidráulica con su cenefa sobre el solado y el paso, barro; el taller y el almacén, cemento
    zx0, zz0, zx1, zz1, y = X0, 8.56, 18.94, 13.0, 0.012
    osc, dam = (0.10, 0.055, 0.04, 1), (1.0, 0.93, 0.82, 1)
    suelo(GL, zx0, zz0, zx1, zz0 + 0.3, y, osc)
    suelo(GL, zx0, zz1 - 0.3, F1[0], zz1, y, osc)
    suelo(GL, F1[0], zz1 - 0.3, zx1, zz1, y, osc)
    suelo(GL, zx0, zz0 + 0.3, zx0 + 0.3, zz1 - 0.3, y, osc)
    suelo(GL, zx1 - 0.3, zz0 + 0.3, zx1, zz1 - 0.3, y, osc)
    suelo('tile_checker', zx0 + 0.3, zz0 + 0.3, zx1 - 0.3, zz1 - 0.3, y, dam)
    suelo('tile_checker', zx0, zz1, F1[0], Z1, y, dam)
    suelo('concrete_floor', X0, Z0, 20.9, 8.5, y, (1.0, 0.86, 0.70, 1))
    suelo('concrete_floor', 20.9, Z0, X1, 8.5, y, (1.0, 0.86, 0.70, 1))
    suelo('terrace', 19.06, 8.56, X1, 11.44, y, BARRO)                   # paso y lavadero: barro cocido
    suelo('terrace', 19.06, 11.44, 23.5, 13.0, y, BARRO)
    suelo('terrace', 23.5, 11.56, X1, Z1, y, BARRO)
    # primer piso
    y = H1
    cen, m = (0.30, 0.13, 0.06, 1), 0.3                                    # cocina: loseta lisa con su cenefa
    for (a, b, c, d) in ((20.4, Z0, X1, Z0 + m), (20.4, 6.6 - m, X1, 6.6), (20.4, Z0 + m, 20.4 + m, 6.6 - m), (X1 - m, Z0 + m, X1, 6.6 - m)):
        suelo(GL, a, b, c, d, y, cen)
    suelo(GL, 20.4 + m, Z0 + m, X1 - m, 6.6 - m, y, (0.56, 0.50, 0.38, 1))
    suelo('terrace', X0, Z0, 20.4, 6.6, y, BARRO)
    for (a, b, c, d) in rect_decompose(X1 - X0, Z1 - 6.6, [(F2[0] - X0, 12.9 - 6.6, F2[1] - X0, Z1 - 6.6)]):
        suelo('terrace', X0 + a, 6.6 + b, X0 + c, 6.6 + d, y, BARRO)
    # rollizos cada 62 cm, algo torcidos; el hueco de la escalera de la azotea corta tres
    rng = PAL.rng_for('casa_rollizos')
    z = Z0 + 0.32
    while z < Z1 - 0.1:
        tramos = [(X0, F2[0] - 0.02), (F2[1] + 0.02, X1)] if F2[2] - 0.12 < z < F2[3] + 0.12 else [(X0, X1)]
        for (a, b) in tramos:
            n = max(1, int((b - a) / 3.2))
            r = rng.uniform(0.062, 0.078)
            k = rng.uniform(0.75, 1.0)
            pts = [(a + (b - a) * i / n, TA - 0.045 + rng.uniform(-0.012, 0.0), z + rng.uniform(-0.018, 0.018)) for i in range(n + 1)]
            B.tube('wood', pts, r, seg=6, color=(k, 0.9 * k, 0.78 * k, 1), mode='vc')
        z += 0.62
    # escalera 1: costado con el acabado de cada cuarto y testero hacia el lavadero
    fr = cara('N', F1[2])
    alt = lambda x: (x - F1[0]) / (F1[1] - F1[0]) * H1
    x = 19.0
    pared(B, fr, [(-F1[0], 0.0), (-x, 0.0), (-x, alt(x))], 0.0, ZAG)
    pared(B, fr, [(-x, 0.0), (-F1[1], 0.0), (-F1[1], H1), (-x, alt(x))], 0.0, PAS)
    pared(B, cara('E', F1[1]), rect(-F1[3], 0.0, -F1[2], TB), 0.0, LAV)
    # escalera 2: cerrada por debajo (la colisión ya era maciza) hacia el salón, el comedor y el rincón
    fr = cara('N', F2[2])
    alt = lambda x: max(H1, H1 + (F2[1] - x) / (F2[1] - F2[0]) * (H2 - H1) - 0.22)
    xe = F2[1] - 0.22 / (H2 - H1) * (F2[1] - F2[0])
    x = 21.2
    pared(B, fr, [(-x, H1), (-F2[0], H1), (-F2[0], TA), (-F2[0] - 0.05, TA), (-x, alt(x))], H1, SAL)
    pared(B, fr, [(-x, H1), (-x, alt(x)), (-xe, H1)], H1, COM)
    pared(B, cara('O', F2[0]), rect(F2[2], H1, F2[3], TA), H1, SAL)


def mecanismos(B):
    for (d, pos, t, y, k) in (('S', 6.66, 16.55, 1.1, 'interruptor'), ('S', 6.66, 24.3, 1.1, 'interruptor'), ('O', 21.14, 10.58, 1.1, 'interruptor'),
                              ('N', 6.54, 24.35, 1.1, 'interruptor'), ('E', 21.26, 10.6, 1.1, 'interruptor'), ('N', 6.54, 16.8, 1.1, 'interruptor'),
                              ('S', 6.66, 19.75, 0.3, 'enchufe'), ('N', F2[2], 19.7, 0.3, 'enchufe'), ('S', Z0, 22.55, 1.15, 'enchufe'), ('S', Z0, 18.95, 0.3, 'enchufe'),
                              ('S', 8.56, 17.72, 1.1 - H1, 'interruptor'), ('N', 11.44, 23.75, 1.1 - H1, 'interruptor')):
        f = cara(d, pos)
        B.box_frame('flat', f, u_(d, t) - 0.042, u_(d, t) + 0.042, H1 + y - 0.042, H1 + y + 0.042, 0, 0.011, (0.6, 0.58, 0.52, 0.4), 'vc', faces='rltb')
        lamina(B, k, f, u_(d, t), H1 + y, 0.0112, rug=0.35)


def tabiques(B):
    mecanismos(B)
    r = RODAPIE
    # --- planta baja
    tabique(B, 'x', 8.5, X0, 19.0, 0.0, TB, [(16.0, 17.46)], ZAG, TAL, None, r['TAL'])
    tabique(B, 'x', 8.5, 19.0, 20.9, 0.0, TB, [], PAS, TAL, r['PAS'], r['TAL'])
    tabique(B, 'x', 8.5, 20.9, X1, 0.0, TB, [(24.6, 26.06)], PAS, ALM, r['PAS'], r['ALM'])
    tabique(B, 'z', 20.9, Z0, 8.44, 0.0, TB, [(5.6, 7.06)], ALM, TAL, r['ALM'], r['TAL'])
    tabique(B, 'z', 19.0, 8.56, 13.0, 0.0, TB, [(9.37, 10.83)], PAS, ZAG, r['PAS'], None, OSCURO)
    tabique(B, 'x', 11.5, 23.5, X1, 0.0, TB, [(25.5, 26.96)], LAV, PAS, None, r['PAS'])
    pared(B, cara('O', 23.5), rect(11.44, 0.0, 11.56, TB), 0.0, PAS)
    B.box('varnish', (23.485, 0.0, 11.43), (23.51, TB, 11.57), (*NOGAL, 1), 'vc', faces='lkfr')       # guardavivos del canto
    for (e, p, a, b, l, c, g) in (('x', 8.5, 16.0, 17.46, -1, NOGAL, (100, 168)), ('x', 8.5, 24.6, 26.06, -1, ROBLE, (168, 95)),
                                  ('z', 20.9, 5.6, 7.06, 1, ROBLE, (166, 98)), ('x', 11.5, 25.5, 26.96, -1, (0.16, 0.30, 0.34, 0.45), (168, 100))):
        puerta2(B, e, p, a, b, 0.0, l, c, g, 'enamel' if len(c) == 4 else 'varnish')
    # --- primer piso
    z = OSCURO
    tabique(B, 'x', 6.6, X0, 20.4, H1, TA, [(14.9, 16.36)], SAL, DOR, z, z)
    tabique(B, 'x', 6.6, 20.4, 21.2, H1, TA, [], SAL, COC, z, None)
    tabique(B, 'x', 6.6, 21.2, X1, H1, TA, [(22.6, 24.06)], COM, COC, z, None)
    tabique(B, 'z', 20.4, Z0, 6.54, H1, TA, [(4.85, 6.31)], COC, DOR, None, z)
    tabique(B, 'z', 21.2, 6.66, 11.3, H1, TA, [(8.9, 10.36)], COM, SAL, z, z)
    bl = (0.80, 0.79, 0.72, 0.35)
    for (e, p, a, b, l, c, g) in (('x', 6.6, 14.9, 16.36, -1, NOGAL, (168, 96)), ('x', 6.6, 22.6, 24.06, -1, bl, (166, 102)),
                                  ('z', 20.4, 4.85, 6.31, -1, NOGAL, (95, 168)), ('z', 21.2, 8.9, 10.36, 1, NOGAL, (166, 168))):
        puerta2(B, e, p, a, b, H1, l, c, g, 'enamel' if len(c) == 4 else 'varnish')
    # rodapié de los muros de fachada (madera en el piso alto, pintura en el taller y el almacén)
    for (d, pos, a, b, y, c) in (('S', Z0, X0, 20.84, 0, r['TAL']), ('S', Z0, 20.96, X1, 0, r['ALM']), ('E', X0, Z0, 8.44, 0, r['TAL']),
                                 ('O', X1, Z0, 4.5, 0, r['ALM']), ('O', X1, 7.5, 8.44, 0, r['ALM']), ('N', 13.0, 19.06, 23.5, 0, r['PAS']),
                                 ('O', X1, 8.56, 9.38, 0, r['PAS']), ('O', X1, 10.82, 11.44, 0, r['PAS']),
                                 ('S', Z0, X0, 20.34, H1, z), ('E', X0, Z0, 4.16, H1, z), ('E', X0, 5.44, 7.86, H1, z), ('E', X0, 9.14, 11.56, H1, z),
                                 ('E', X0, 12.84, Z1, H1, z), ('N', Z1, X0, 17.6, H1, z), ('N', Z1, 23.5, X1, H1, z), ('O', X1, 6.66, 7.86, H1, z),
                                 ('O', X1, 9.14, 11.56, H1, z), ('O', X1, 12.84, Z1, H1, z), ('N', F2[2], F2[0], 21.14, H1, z), ('O', F2[0], F2[2], F2[3], H1, z)):
        p, q = sorted((u_(d, a), u_(d, b)))
        zocalillo(B, cara(d, pos), p, q, y, c)


# ================================================================================================ muebles y objetos
def cortina(B, d, pos, a, b, y0, y1, c, seed, barra=True, ancho=0.42, fila=7):
    """Dos paños con pliegues a los lados del hueco a…b (coordenadas del mundo), recogidos con alzapaños, y su barra."""
    fr = cara(d, pos)
    ua, ub = sorted((u_(d, a), u_(d, b)))
    rng = PAL.rng_for('casa_cortina', seed)
    for s in (0, 1):
        x0 = ua - 0.30 if s == 0 else ub + 0.30 - ancho
        n, m = 4, 14
        P = []
        ab = rng.uniform(0.62, 0.75)
        for j in range(n + 1):
            t = j / n                                                   # 0 abajo, 1 arriba
            pin = 1 - (1 - ab) * math.exp(-((t - 0.45) / 0.22) ** 2)     # el alzapaño estrecha el paño
            fila_ = []
            for i in range(m + 1):
                q = i / m
                u = x0 + ancho * (q * pin if s == 0 else 1 - (1 - q) * pin)
                w = 0.085 + 0.034 * math.sin(q * 2 * math.pi * 3.5 + rng.uniform(-0.25, 0.25)) * (0.75 + 0.35 * (1 - t))
                fila_.append(fr.p(u, y0 + (y1 - y0) * t, w))
            P.append(fila_)
        tela(B, P, c, 1.2, fila)
        ux = x0 + (0 if s == 0 else ancho)
        yb = y0 + (y1 - y0) * 0.45
        q = [(ux, 0.03, 0.01), (ux + (ancho * 0.36 if s == 0 else -ancho * 0.36), -0.01, 0.145), (ux + (ancho * 0.7 if s == 0 else -ancho * 0.7), 0.05, 0.04)]
        tela(B, [[fr.p(u, yb + v + h, w) for (u, v, w) in q] for h in (-0.025, 0.025)], (c[0] * 0.7, c[1] * 0.7, c[2] * 0.7), 0.4)
    if barra:
        B.tube('varnish', [fr.p(ua - 0.38, y1 + 0.015, 0.085), fr.p(ub + 0.38, y1 + 0.015, 0.085)], 0.015, seg=7, color=(*OSCURO, 1), mode='vc')
        for u in (ua - 0.4, ub + 0.4):
            B.cylinder('varnish', fr.p(u - 0.03, y1 + 0.015, 0.085), 0.026, 0.06, seg=6, color=(*OSCURO, 1), mode='vc', caps=(True, True), axis=fr.U)


def visillo(B, d, pos, a, b, y0, y1, seed):
    """Visillo corto de media altura (cocina), con fruncido."""
    fr = cara(d, pos)
    ua, ub = sorted((u_(d, a), u_(d, b)))
    P = [[fr.p(ua + (ub - ua) * i / 28, y, 0.02 + 0.014 * math.sin(i * 1.9 + j)) for i in range(29)] for j, y in enumerate((y0, (y0 + y1) / 2, y1))]
    tela(B, P, (0.95, 0.93, 0.88), 1.6, 0 if seed else 7)
    B.tube('steel', [fr.p(ua, y1, 0.02), fr.p(ub, y1, 0.02)], 0.005, seg=5, color=LATON, mode='vc')


def silla(B, F, yaw=None, tono=ROBLE):
    """Silla de enea: palos torneados, tres travesaños de respaldo y asiento trenzado. F puede venir volcado (sin colisión)."""
    w, hs = 0.19, 0.44
    for x in (-w, w):
        tubo(B, 'varnish', F, [(x, 0, 0.18), (x, hs + 0.02, 0.18)], 0.017, tono, 4)
        tubo(B, 'varnish', F, [(x, 0, -0.2), (x, hs, -0.18), (x, 0.93, -0.25)], 0.017, tono, 4)
        tubo(B, 'varnish', F, [(x, 0.14, 0.18), (x, 0.14, -0.19)], 0.010, tono, 3)
        tubo(B, 'varnish', F, [(x, 0.28, 0.18), (x, 0.28, -0.18)], 0.010, tono, 3)
    for (y, z) in ((0.18, 0.18), (0.31, 0.18), (0.2, -0.19)):
        tubo(B, 'varnish', F, [(-w, y, z), (w, y, z)], 0.010, tono, 3)
    for (y, h) in ((0.58, 0.05), (0.71, 0.05), (0.84, 0.07)):
        z = -0.18 - (y - hs) * 0.14
        caja(B, 'varnish', F, -w, w, y - h / 2, y + h / 2, z - 0.008, z + 0.008, tono)
    paja = ((0.50, 0.36, 0.17, 0.85), (0.42, 0.29, 0.13, 0.85))
    q = [(-w - 0.02, 0.2), (w + 0.02, 0.2), (w + 0.02, -0.2), (-w - 0.02, -0.2)]
    for i in range(4):
        (xa, za), (xb, zb) = q[i], q[(i + 1) % 4]
        B.poly('flat', [F.p(xa, hs + 0.018, za), F.p(xb, hs + 0.018, zb), F.p(0, hs + 0.006, 0)], paja[i % 2], 'vc')
    caja(B, 'flat', F, -w - 0.02, w + 0.02, hs - 0.02, hs + 0.018, -0.2, 0.2, paja[1], 'fkrlb')
    if yaw is not None:
        col(B, F, yaw, -0.2, 0.2, 0, 0.9, -0.24, 0.2)


def mesa(B, F, w, d, h, c, mat='varnish', pata=0.055, cajon=False):
    caja(B, mat, F, -w / 2, w / 2, h - 0.03, h, -d / 2, d / 2, c)
    a, b = w / 2 - 0.05 - pata, d / 2 - 0.04 - pata
    for x in (-1, 1):
        for z in (-1, 1):
            xa, za = x * a, z * b
            caja(B, mat, F, min(xa, xa + x * pata), max(xa, xa + x * pata), 0, h - 0.03, min(za, za + z * pata), max(za, za + z * pata), c, 'fkrl')
    for z in (-b - pata * 0.7, b + pata * 0.7):
        caja(B, mat, F, -a, a, h - 0.13, h - 0.03, z - 0.01, z + 0.01, c, 'fkb')
    for x in (-a - pata * 0.7, a + pata * 0.7):
        caja(B, mat, F, x - 0.01, x + 0.01, h - 0.13, h - 0.03, -b, b, c, 'rlb')
    if cajon:
        hoja_panel(B, F, -0.2, 0.2, h - 0.125, h - 0.035, b + pata * 0.7 + 0.01, c, mat, 0.012, 0.008, (0, h - 0.08))


def carton(B, F, w, h, d, cel='carton_a', tapa=True):
    """Caja de cartón con la base centrada en F (int_comun.carton): el tono, el lado del rótulo y la cinta salen de su sitio en el mapa."""
    r = PAL.rng_for('casa_carton', round(F.O[0], 2), round(F.O[1], 2), round(F.O[2], 2))
    C.carton(B, F, w, h, d, cel, r.random() < 0.5, C.tinte_carton(r), r.random() < 0.8,
             None if tapa else [r.uniform(1.7, 2.5) for _ in range(4)])


def caja_madera(B, F, w, h, d, rng):
    """Caja de fruta de madera reutilizada: testas, listones con juntas y algo dentro (botes, trapos)."""
    k = rng.uniform(0.75, 1.0)
    c, a, b = (0.50 * k, 0.34 * k, 0.18 * k), w / 2, d / 2
    for x in (-a, a - 0.014):
        caja(B, 'varnish', F, x, x + 0.014, 0, h, -b, b, c, 'rltfk')
    n = 3
    g = h / n
    for i in range(n):
        q = tuple(v * rng.uniform(0.82, 1.12) for v in c)
        for z in (b, -b - 0.008):
            caja(B, 'varnish', F, -a, a, i * g + 0.008, (i + 1) * g - 0.006, z, z + 0.008, q, 'fkt')
    caja(B, 'varnish', F, -a + 0.014, a - 0.014, 0.004, 0.014, -b, b, tuple(v * 0.6 for v in c), 't')
    x = -a + 0.06
    while x < a - 0.07:
        t = rng.random()
        if t < 0.55:
            tarro(B, F, x, 0.014, rng.uniform(-b * 0.4, b * 0.4), 0.042, h * rng.uniform(0.9, 1.25), rng.choice([(0.10, 0.09, 0.07), (0.22, 0.15, 0.06), (0.12, 0.17, 0.15)]))
            x += 0.10
        else:
            plegado(B, marco(F.p(x + 0.04, 0.014, 0), math.atan2(F.W[0], F.W[2]) + rng.uniform(-0.1, 0.1)), 0.15, h * 0.75, d * 0.75, rng.choice([(0.72, 0.68, 0.6), (0.30, 0.38, 0.5), (0.5, 0.2, 0.16)]))
            x += 0.18


def cuerda(B, F, r=0.13, vueltas=4, c=(0.50, 0.40, 0.22, 0.95)):
    """Rollo de cuerda colgado de un clavo: F en el clavo, w hacia fuera de la pared."""
    pts = []
    for i in range(vueltas * 10 + 1):
        a, k = 2 * math.pi * i / 10, (i // 10) % 3
        pts.append((math.sin(a) * (r + 0.006 * k), -r * 1.25 + math.cos(a) * r * 1.3, 0.025 + 0.011 * (i / 10 % 3)))
    tubo(B, 'flat', F, pts, 0.0075, c, 4)
    tubo(B, 'flat', F, [(0.03, -0.25, 0.04), (0.05, -0.42, 0.03), (0.035, -0.60, 0.035)], 0.0075, c, 4)
    cil(B, 'steel', F, 0, 0.01, 0, 0.006, 0.07, ACERO, 5, eje=F.W)


def vitrina(B, F, yaw, w=1.4, seed='vitrina'):
    """Aparador con vitrina encima: puertas de cuarterones abajo y, arriba, baldas con la vajilla buena; sin cristales."""
    rng = PAL.rng_for('casa_vitrina', seed)
    c, h0, h1, d, a = NOGAL, 0.86, 1.98, 0.42, w / 2
    aparador(B, F, yaw, w, h0, d, c, choca=False)
    k = tuple(v * 0.62 for v in c)
    caja(B, 'varnish', F, -a, -a + 0.03, h0, h1, 0, 0.30, c, 'frl')
    caja(B, 'varnish', F, a - 0.03, a, h0, h1, 0, 0.30, c, 'frl')
    caja(B, 'varnish', F, -a, a, h0, h1, 0, 0.012, k, 'f')
    caja(B, 'varnish', F, -a - 0.03, a + 0.03, h1, h1 + 0.05, 0, 0.34, c, 'frltb')
    caja(B, 'varnish', F, -a - 0.015, a + 0.015, h1 - 0.05, h1, 0, 0.32, c, 'frlb')
    caja(B, 'varnish', F, -0.018, 0.018, h0, h1 - 0.05, 0.27, 0.30, c, 'frl')
    for y in (h0 + 0.38, h0 + 0.73):
        caja(B, 'varnish', F, -a + 0.03, a - 0.03, y - 0.02, y, 0.012, 0.27, c, 'ftb')
    for (y, piezas) in ((h0, ((-0.52, 'olla'), (-0.20, 'pila'), (0.22, 'pila'), (0.50, 'taza'), (0.60, 'taza'))),
                        (h0 + 0.38, ((-0.56, 'taza'), (-0.44, 'taza'), (-0.32, 'taza'), (0.12, 'vaso'), (0.21, 'vaso'), (0.30, 'vaso'), (0.39, 'vaso'), (0.56, 'botella')))):
        for (x, t) in piezas:
            vajilla(B, F, x * w / 1.4, y, 0.15, rng, t)
    for i in range(4):                                                  # platos de pie contra la trasera
        x = (-0.51 + 0.34 * i) * w / 1.4
        disco(B, 'plato_a' if i % 2 else 'plato_b', m3(F.p(x, h0 + 0.73 + 0.125, 0.07), yaw, -0.20), 0, 0, 0, 0.12, rug=0.12)
    col(B, F, yaw, -a, a, 0, h0, 0, d)
    col(B, F, yaw, -a, a, h0, h1 + 0.05, 0, 0.32)


def sombras(B, desde):
    """Sombra de contacto de cada mueble (int_comun) y, bajo la mesa camilla y la mesa baja, la que les toca de su lámpara."""
    todos = B.colliders[desde:]
    aux = B.colliders
    cuartos = ((0.012, (X0, 8.56, 18.94, 14.6)), (0.0, (X0, Z0, 20.84, 8.44)), (0.0, (20.96, Z0, X1, 8.44)), (0.012, (19.06, 8.56, X1, 14.6)),
               (H1, (X0, Z0, 20.34, 6.54)), (H1, (20.46, Z0, X1, 6.54)), (H1, (X0, 6.66, 21.14, Z1)), (H1, (21.26, 6.66, X1, Z1)))
    for (y, r) in cuartos:
        S = []
        for q in todos:
            c = q.get('center') or [(q['min'][i] + q['max'][i]) / 2 if i != 1 else q['min'][1] for i in range(3)]
            if r[0] <= c[0] <= r[2] and r[1] <= c[2] <= r[3] and abs(c[1] - y) < 1.0:
                S.append(q)
        B.colliders = S
        C.sombras_de(B, 0, r, 0.5, y)
    B.colliders = aux


COL_BOTE = [(0.55, 0.06, 0.04), (0.05, 0.16, 0.42), (0.75, 0.72, 0.66), (0.62, 0.36, 0.04), (0.06, 0.26, 0.14), (0.30, 0.30, 0.31)]


def bote(B, F, x, y, z, r, h, rng, abierto=False):
    """Bote de pintura: hojalata con su etiqueta, aro y tapa (o abierto, con la pintura dentro y goterones)."""
    c = rng.choice(COL_BOTE)
    cil(B, 'steel', F, x, y, z, r, h * 0.2, ACERO, 16, (False, False))
    cil(B, 'flat', F, x, y + h * 0.2, z, r + 0.0015, h * 0.62, (*c, 0.4), 16, (False, False))
    cil(B, 'steel', F, x, y + h * 0.82, z, r + 0.003, h * 0.18, ACERO, 16, (False, not abierto))
    if abierto:
        cil(B, 'flat', F, x, y + h * 0.9, z, r * 0.98, 0.006, (0.80, 0.78, 0.70, 0.15), 16)
        for a in (0.4, 1.1, 2.0):
            caja(B, 'flat', m3(F.p(x, y, z), a), -0.008, 0.008, h * 0.35, h, r + 0.002, r + 0.005, (0.80, 0.78, 0.70, 0.2), 'frl')


def tarro(B, F, x, y, z, r, h, c, tapa=(0.6, 0.5, 0.2)):
    torno(B, 'flat', F, x, y, z, [(r, 0), (r, h * 0.74), (r * 0.72, h * 0.88)], (*c, 0.1), 6)
    cil(B, 'steel', F, x, y + h * 0.86, z, r * 0.78, h * 0.12, (*tapa, 0.35), 6)


def tira(B, F, cel, x0, x1, y, h, z0, z1, lomo=(0.34, 0.31, 0.26), parte=None):
    """Fila de latas, botes o libros dibujada en el atlas: frente de la celda sobre un bloque del color dado."""
    W = AI.medida(cel)[0]
    u0, v0, u1, v1 = AI.uv(cel, *(parte or (0, 0, min(1.0, (x1 - x0) / W), 1)))
    B.quad_uv('estancias', [F.p(x0, y, z1), F.p(x1, y, z1), F.p(x1, y + h, z1), F.p(x0, y + h, z1)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (1, 1, 1, 0.5), 'vc')
    caja(B, 'flat', F, x0, x1, y, y + h, z0, z1, (*lomo, 0.8), 'rlt')


def estanteria(B, F, yaw, w, d, baldas, cargas, rng, c=(0.20, 0.25, 0.27, 0.6), alto=2.0):
    """Estantería metálica de ángulo ranurado: cuatro montantes, baldas con canto y carga por balda (lista de tipos)."""
    a = w / 2
    for x in (-a, a - 0.035):
        for z in (0.0, d - 0.004):
            caja(B, 'enamel', F, x, x + 0.035, 0, alto, z, z + 0.004, c, 'fk')
        for z in ((0.0, 0.035), (d - 0.035, d)):
            xx = x if x < 0 else x + 0.035
            caja(B, 'enamel', F, xx - 0.002, xx + 0.002, 0, alto, z[0], z[1], c, 'rl')
    for y in baldas:
        caja(B, 'enamel', F, -a + 0.004, a - 0.004, y - 0.03, y, 0.004, d - 0.004, c)
    tubo(B, 'enamel', F, [(-a + 0.02, baldas[1], 0.006), (a - 0.02, baldas[-1], 0.006)], 0.006, c, 4)
    for y, sig, tipo in zip(baldas, baldas[1:] + [alto + 0.25], cargas):
        carga(B, F, -a + 0.05, a - 0.05, y, sig - y - 0.05, d, tipo, rng)
    col(B, F, yaw, -a, a, 0, alto, 0, d, 'metal')


def carga(B, F, x0, x1, y, hueco, d, tipo, rng):
    x = x0
    if tipo == 'cartones':
        while x < x1 - 0.22:
            w = min(rng.uniform(0.26, 0.44), x1 - x)
            carton(B, m3(F.p(x + w / 2, y, d / 2 + rng.uniform(-0.01, 0.03)), math.atan2(F.W[0], F.W[2]) + rng.uniform(-0.05, 0.05)), w - 0.02,
                   min(hueco, rng.uniform(0.2, 0.34)), min(0.34, d - 0.04), rng.choice(['carton_a', 'carton_b']))
            x += w + rng.uniform(0.0, 0.05)
    elif tipo == 'madera':
        while x < x1 - 0.3:
            w = min(rng.uniform(0.40, 0.50), x1 - x)
            caja_madera(B, m3(F.p(x + w / 2, y, d / 2 + rng.uniform(-0.01, 0.02)), math.atan2(F.W[0], F.W[2]) + rng.uniform(-0.04, 0.04)), w - 0.02, min(hueco * 0.7, 0.2), min(0.32, d - 0.06), rng)
            x += w + rng.uniform(0.02, 0.10)
    elif tipo == 'botes':
        while x < x1 - 0.1:
            r = rng.choice([0.065, 0.085, 0.085])
            h = min(hueco, r * rng.uniform(2.0, 2.5))
            z = rng.uniform(r + 0.03, max(r + 0.04, d - r - 0.03))
            bote(B, F, x + r, y, z, r, h, rng)
            if rng.random() < 0.25 and 2 * h < hueco:
                bote(B, F, x + r, y + h, z, r, h, rng)
            x += 2 * r + rng.uniform(0.02, 0.12)
    elif tipo == 'tarros':
        while x < x1 - 0.08:
            r = rng.uniform(0.035, 0.05)
            tarro(B, F, x + r, y, rng.uniform(0.08, d - 0.08), r, min(hueco, rng.uniform(0.11, 0.17)),
                  rng.choice([(0.10, 0.09, 0.07), (0.22, 0.15, 0.06), (0.16, 0.17, 0.15), (0.24, 0.07, 0.03)]))
            x += 2 * r + rng.uniform(0.02, 0.14)
    elif tipo in ('latas_a', 'latas_b', 'botes_a', 'libros_a', 'libros_b'):
        cel = {'botes_a': 'botes'}.get(tipo, tipo)
        w = min(x1 - x0, AI.medida(cel)[0]) - rng.uniform(0, 0.1)
        if cel.startswith('libros'):
            tira(B, F, cel, x0, x0 + w, y, min(hueco, AI.medida(cel)[1]), d * 0.35, d * 0.8)
        else:
            C.fila_latas(B, F, cel, x0, x0 + w, y, d * 0.62, rng)
        if x1 - x0 - w > 0.3:
            carga(B, F, x0 + w + 0.05, x1, y, hueco, d, 'tarros' if cel != 'libros_a' else 'libros_b', rng)
    elif tipo == 'trapos':
        while x < x1 - 0.2:
            w = rng.uniform(0.24, 0.32)
            yy = y
            for k in range(rng.randint(2, 4)):
                h = rng.uniform(0.035, 0.06)
                if yy + h - y > hueco:
                    break
                plegado(B, marco(F.p(x + w / 2, yy, d / 2), math.atan2(F.W[0], F.W[2]) + rng.uniform(-0.06, 0.06)), w, h, min(0.34, d - 0.06),
                        rng.choice([(0.72, 0.68, 0.6), (0.30, 0.38, 0.5), (0.55, 0.2, 0.16), (0.5, 0.52, 0.4), (0.85, 0.84, 0.8)]))
                yy += h
            x += w + rng.uniform(0.02, 0.08)
    elif tipo == 'garrafas':
        while x < x1 - 0.2:
            garrafa_plastico(B, F, x + 0.1, y, d / 2, rng)
            x += rng.uniform(0.25, 0.42)


def garrafa_plastico(B, F, x, y, z, rng):
    c = rng.choice([(0.62, 0.70, 0.74, 0.12), (0.70, 0.70, 0.66, 0.2), (0.20, 0.32, 0.5, 0.25)])
    torno(B, 'flat', F, x, y, z, [(0.09, 0), (0.09, 0.19), (0.072, 0.245), (0.025, 0.295)], c, 12)
    cil(B, 'flat', F, x, y + 0.30, z, 0.027, 0.024, (0.05, 0.15, 0.5, 0.4), 5)
    fr = m3(F.p(x, y + 0.105, z), math.atan2(F.W[0], F.W[2]))
    P = [[fr.p(0.092 * math.sin(t), yy, 0.092 * math.cos(t)) for t in (-0.785, 0.0, 0.785)] for yy in (-0.07, 0.07)]
    malla(B, 'estancias', P, uv_celda('garrafa'), (1, 1, 1, 0.4))


def damajuana(B, F, x, z, s=1.0, mimbre=(0.36, 0.22, 0.10, 0.85)):
    """Garrafa de vidrio con funda de mimbre hasta el hombro."""
    torno(B, 'flat', F, x, 0, z, [(0.13 * s, 0), (0.165 * s, 0.05 * s), (0.175 * s, 0.16 * s), (0.16 * s, 0.27 * s)], mimbre, 14)
    for h in (0.05, 0.155, 0.26):
        cil(B, 'flat', F, x, h * s, z, 0.176 * s, 0.018 * s, (mimbre[0] * 0.7, mimbre[1] * 0.7, mimbre[2] * 0.7, 0.9), 12, (False, False))
    torno(B, 'flat', F, x, 0.27 * s, z, [(0.155 * s, 0), (0.12 * s, 0.06 * s), (0.045 * s, 0.11 * s), (0.032 * s, 0.17 * s)], (0.03, 0.10, 0.05, 0.06), 14)
    cil(B, 'flat', F, x, 0.43 * s, z, 0.024 * s, 0.035 * s, (0.32, 0.2, 0.1, 0.9), 8)


def saco(B, p, yaw, cel, rng, tumbado=True):
    if tumbado:
        almohada(B, m3((p[0], p[1] + 0.085, p[2]), yaw, -math.pi / 2), 0.46, 0.66, 0.2, (1, 1, 1), cel, 6)
    else:
        almohada(B, m3((p[0], p[1] + 0.31, p[2]), yaw, -0.12), 0.46, 0.62, 0.26, (1, 1, 1), cel, 6)


def bicicleta(B, F, c=(0.04, 0.16, 0.10, 0.4)):
    """Bici de paseo de barra baja: x a lo largo, ruedas de 66 cm; F ya viene inclinado contra la pared."""
    R = 0.315
    gris = (0.5, 0.5, 0.52, 0.3)
    for cx in (-0.52, 0.52):
        arco = lambda r, n: [(cx + math.cos(2 * math.pi * i / n) * r, 0.33 + math.sin(2 * math.pi * i / n) * r, 0.0) for i in range(n + 1)]
        tubo(B, 'flat', F, arco(R, 24), 0.019, (0.02, 0.02, 0.02, 0.8), 4)
        tubo(B, 'steel', F, arco(R - 0.022, 24), 0.008, gris, 3)
        for i in range(10):
            a = 2 * math.pi * i / 10
            tubo(B, 'steel', F, [(cx, 0.33, 0.02 if i % 2 else -0.02), (cx + math.cos(a) * (R - 0.02), 0.33 + math.sin(a) * (R - 0.02), 0)], 0.0013, gris, 3)
        cil(B, 'steel', F, cx, 0.33, -0.04, 0.02, 0.08, gris, 8, (True, True), eje=F.W)
        g = [(cx + math.cos(t) * 0.355, 0.33 + math.sin(t) * 0.355, 0.0) for t in [math.radians(a) for a in range(-10 if cx < 0 else 20, 195 if cx < 0 else 170, 20)]]
        for (p, q) in zip(g, g[1:]):
            B.poly('enamel', [F.p(p[0], p[1], -0.028), F.p(p[0], p[1], 0.028), F.p(q[0], q[1], 0.028), F.p(q[0], q[1], -0.028)], c, 'vc')
            B.poly('enamel', [F.p(p[0], p[1], 0.028), F.p(p[0], p[1], -0.028), F.p(q[0], q[1], -0.028), F.p(q[0], q[1], 0.028)], c, 'vc')
    bb, sill, dir0, dir1 = (-0.06, 0.29, 0), (-0.2, 0.72, 0), (0.36, 0.62, 0), (0.33, 0.78, 0)
    for (p, q, r) in ((bb, sill, 0.015), (bb, dir0, 0.017), ((-0.13, 0.5, 0), dir1, 0.014), (dir0, dir1, 0.019), (dir1, (0.31, 0.9, 0), 0.012)):
        tubo(B, 'enamel', F, [p, q], r, c, 6)
    for z in (-0.045, 0.045):
        tubo(B, 'enamel', F, [(bb[0], bb[1], z * 0.5), (-0.52, 0.33, z)], 0.009, c, 5)
        tubo(B, 'enamel', F, [(-0.185, 0.67, z * 0.3), (-0.52, 0.33, z)], 0.007, c, 5)
        tubo(B, 'enamel', F, [(0.365, 0.6, z * 0.4), (0.41, 0.52, z), (0.52, 0.33, z)], 0.010, c, 5)
    tubo(B, 'steel', F, [(0.14, 0.93, -0.27), (0.27, 0.97, -0.2), (0.32, 0.92, 0), (0.27, 0.97, 0.2), (0.14, 0.93, 0.27)], 0.011, CROMO, 6)
    for z in (-0.27, 0.27):
        tubo(B, 'flat', F, [(0.24, 0.96, z * 0.8), (0.11, 0.925, z * 1.02)], 0.016, (0.03, 0.03, 0.03, 0.7), 6)
    tubo(B, 'steel', F, [sill, (-0.225, 0.81, 0)], 0.012, CROMO, 6)
    blando(B, 'flat', m3(F.p(-0.24, 0.80, 0), math.atan2(F.W[0], F.W[2])), 0.27, 0.06, 0.18, 0.028, (0.10, 0.05, 0.03, 0.5), 2)
    cil(B, 'steel', F, bb[0], bb[1], 0.03, 0.09, 0.006, gris, 16, (True, True), eje=F.W)
    for (s, z) in ((1, 0.05), (-1, -0.05)):
        tubo(B, 'steel', F, [(bb[0], bb[1], z), (bb[0] + s * 0.1, bb[1] - s * 0.13, z * 1.6)], 0.007, CROMO, 5)
        q = F.p(bb[0] + s * 0.1, bb[1] - s * 0.13, z * 2.2)
        caja(B, 'flat', Frame(q, F.U, F.V, F.W), -0.045, 0.045, -0.01, 0.01, -0.03, 0.03, (0.03, 0.03, 0.03, 0.7))
    for y in (0.37, 0.265):                                             # cadena
        tubo(B, 'flat', F, [(bb[0], y - 0.01, 0.036), (-0.52, 0.35 if y > 0.3 else 0.31, 0.036)], 0.004, (0.05, 0.045, 0.04, 0.5), 3)
    tubo(B, 'steel', F, [(-0.62, 0.72, -0.06), (-0.28, 0.72, -0.06), (-0.28, 0.72, 0.06), (-0.62, 0.72, 0.06), (-0.62, 0.72, -0.06)], 0.006, gris, 3)
    for z in (-0.05, 0.05):
        tubo(B, 'steel', F, [(-0.6, 0.72, z), (-0.53, 0.35, z)], 0.005, gris, 3)


def prenda(B, F, w, h, c, tipo='camisa', seed=0):
    """Ropa colgada (percha, cuerda o gancho): cuerpo hueco con caída y dos mangas. F en el gancho; cuelga hacia −v."""
    rng = PAL.rng_for('casa_prenda', tipo, seed)
    N = 10
    niv = [(-0.015, 0.24, 0.07), (-0.05, 0.58, 0.09), (-0.11, 0.93, 0.11), (-h * 0.4, 0.86, 0.14), (-h * 0.72, 0.95, 0.15), (-h, 1.04, 0.17)]
    f0 = rng.uniform(0, 6)
    P = []
    for k, (y, a, g) in enumerate(reversed(niv)):
        fila = []
        for i in range(N + 1):
            t = 2 * math.pi * i / N
            pl = 1 + (0.16 * math.sin(3 * t + f0) if k < 3 else 0.0)
            fila.append(F.p(math.sin(t) * w / 2 * a, y, math.cos(t) * g / 2 * pl))
        P.append(fila)
    tela(B, P, c, w * 2)
    if tipo == 'chaqueta':                                             # solapa y delantera
        k = (c[0] * 0.55, c[1] * 0.55, c[2] * 0.55)
        tela(B, [[F.p(0.012 - 0.02 * (y0 > -0.1), y0, z), F.p(0.03 + 0.055 * (y0 > -0.1), y0, z * 0.93)] for (y0, z) in ((-h, 0.092), (-h * 0.72, 0.082), (-h * 0.4, 0.077), (-0.09, 0.062))], k, 0.1)
    if tipo in ('camisa', 'chaqueta'):
        L = h * (0.75 if tipo == 'chaqueta' else 0.62)
        for s in (-1, 1):
            pts = [(s * w * 0.42, -0.10, 0), (s * w * 0.52, -0.10 - L * 0.45, 0.02), (s * w * 0.50, -0.10 - L, 0.05)]
            tubo_tela(B, F, pts, 0.046, (c[0] * 0.92, c[1] * 0.92, c[2] * 0.92))


def pano(B, fr, u0, u1, v0, v1, c, seed, fila=7, onda=0.02):
    """Sábana, toalla o mantel colgado: rejilla con ondas; fr con u a la derecha y v arriba."""
    rng = PAL.rng_for('casa_pano', seed)
    f, g = rng.uniform(0, 6), rng.uniform(1.6, 2.6)
    n, m = 3, 7
    P = [[fr.p(u0 + (u1 - u0) * i / m, v0 + (v1 - v0) * j / n + (0.012 * math.sin(i * 1.3 + f) if j == 0 else 0),
               onda * math.sin(i / m * math.pi * 2 * g + f) * (1 - j / n) ** 0.7) for i in range(m + 1)] for j in range(n + 1)]
    tela(B, P, c, u1 - u0, fila)


def manta(B, p, yaw, w, d, c, seed, alto=0.05, fila=7, celda=None):
    """Manta o ropa echada en el suelo: rejilla con pliegues que se pisan y canto grueso."""
    rng = PAL.rng_for('casa_manta', seed)
    F = marco(p, yaw)
    n, m = (13, 18) if w > 0.7 else (7, 9)
    fs = [(rng.uniform(-1, 1) * 11, rng.uniform(-1, 1) * 11, rng.uniform(0, 6)) for _ in range(5)]
    esc = 0.7 if w > 0.7 else 1.5
    T = lambda q, L: [-L / 2, -L / 2 + 0.014] + [-L / 2 + L * i / (q - 2) for i in range(1, q - 2)] + [L / 2 - 0.014, L / 2]
    X, Z = T(m, w), T(n, d)[::-1]
    P = []
    for j, z in enumerate(Z):
        fila_ = []
        for i, x in enumerate(X):
            y = 0.0
            for q, (a, b_, f) in enumerate(fs):                         # cada pliegue, una cresta estrecha
                y += (1 - abs(math.sin((a * x + b_ * z) * esc + f + 0.35 * math.sin(7 * x - 5 * z + f)))) ** 3 * (0.8, 0.6, 0.45, 0.35, 0.3)[q]
            borde = i in (0, m) or j in (0, n)
            y = 0.003 if borde else 0.016 + alto * min(1.3, y) * (0.45 if i in (1, m - 1) or j in (1, n - 1) else 1.0)
            kx = 0.035 * math.sin(z * 9 + fs[0][2]) + 0.015 * math.sin(z * 23 + fs[1][2])
            kz = 0.030 * math.sin(x * 8 + fs[1][2]) + 0.014 * math.sin(x * 21 + fs[2][2])
            e = 1 - 0.09 * (abs(2 * x / w) * abs(2 * z / d)) ** 6
            fila_.append(F.p((x + kx * (2 * x / w) ** 2) * e, y, (z + kz * (2 * z / d) ** 2) * e))
        P.append(fila_)
    if celda:
        malla(B, 'estancias', P, uv_celda(celda), (*c[:3], 0.95))
    else:
        tela(B, P, c, w, fila)


def ropa_suelo(B, p, yaw, c, seed, w=0.46, d=0.58):
    """Camisa o jersey tirado: el cuerpo arrugado y las dos mangas, cada una por su lado."""
    r = PAL.rng_for('casa_ropa', seed)
    manta(B, p, yaw, w, d, c, seed, 0.075)
    F = marco(p, yaw)
    k = tuple(x * 0.9 for x in c)
    for s in (-1, 1):
        a = r.uniform(0.3, 1.3)
        x, z = s * w * 0.40, -d * 0.36
        P = [(x, 0.040, z), (x + s * 0.16 * math.cos(a), 0.058, z + 0.16 * math.sin(a)), (x + s * (0.27 * math.cos(a) + 0.05), 0.040, z + 0.30 * math.sin(a)),
             (x + s * (0.30 * math.cos(a) - 0.04 * r.random()), 0.034, z + 0.44 * math.sin(a) + 0.05)]
        tubo_tela(B, F, P, 0.040, k, 6)


def echada(B, F, c, seed, w=0.225, delante=0.36, detras=0.30, alto=0.95):
    """Prenda echada sobre el respaldo de una silla(): cae por delante, vuelve por encima del travesaño y cuelga por detrás."""
    r = PAL.rng_for('casa_echada', seed)
    f, g = r.uniform(0, 6), r.uniform(0, 6)
    eje = lambda y: -0.18 - (y - 0.44) * 0.14
    per = [(alto - delante, 0.030, 1.0), (alto - delante * 0.6, 0.030, 0.8), (alto - 0.09, 0.030, 0.4), (alto - 0.02, 0.024, 0.15), (alto + 0.006, 0.0, 0.0),
           (alto - 0.02, -0.028, 0.15), (alto - 0.10, -0.036, 0.5), (alto - detras * 0.6, -0.046, 0.9), (alto - detras, -0.050, 1.2)]
    P = []
    for (y, dz, k) in per:
        s = 1 if dz >= 0 else -1
        fila = []
        for i in range(9):
            u = i / 8 * 2 - 1
            o = k * (0.012 * math.sin(5.2 * u + f + 6 * y) + 0.009 * math.sin(11 * u + g))
            cae = 0.022 * math.sin(3.4 * u + f) * (k >= 1.0)
            fila.append(F.p(u * w * (1 + 0.05 * k * math.sin(g + y * 9)), y + cae, eje(min(y, 0.93)) + dz + s * max(0.0, o)))
        P.append(fila)
    tela(B, P, c, 2 * w)


def papel(B, x, y, z, yaw, cel='periodico', parte=(0, 0, 1, 1), color=(1, 1, 1)):
    """Hoja en el suelo o sobre un mueble (unos milímetros por encima)."""
    W, H = AI.medida(cel)
    W, H = W * (parte[2] - parte[0]), H * (parte[3] - parte[1])
    F = m3((x, y, z), yaw, -math.pi / 2)
    u0, v0, u1, v1 = AI.uv(cel, *parte)
    B.quad_uv('estancias', [F.p(-W / 2, -H / 2, 0.006), F.p(W / 2, -H / 2, 0.004), F.p(W / 2, H / 2, 0.007), F.p(-W / 2, H / 2, 0.005)],
              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (*color, 0.9), 'vc')


def alfombra(B, cel, x, y, z, yaw, esc=1.0):
    W, D = AI.medida(cel)
    W, D = W * esc, D * esc
    F = m3((x, y, z), yaw, -math.pi / 2)
    P = [[F.p(-W / 2 + W * i / 6, -D / 2 + D * j / 4, 0.012 + (0.02 if (i, j) == (6, 0) else 0.0)) for i in range(7)] for j in range(5)]
    malla(B, 'estancias', P, uv_celda(cel), (1, 1, 1, 0.97))
    c = (0.25, 0.18, 0.12, 0.95)
    caja(B, 'flat', F, -W / 2, W / 2, -D / 2, D / 2, 0.0, 0.0118, c, 'rltb')


def maleta(B, p, yaw, c=(0.16, 0.08, 0.05), abierta=False, de_pie=False):
    """Maleta de cuero viejo: cerrada (tumbada o de pie) o abierta con ropa."""
    w, h, d = 0.66, 0.17, 0.44
    F = m3((p[0], p[1] + (d / 2 if de_pie else 0), p[2]), yaw, math.pi / 2 if de_pie else 0.0)
    if de_pie:
        F = Frame(F.p(0, -h / 2, 0), F.U, F.V, F.W)
    cc = (*c, 0.45)
    if not abierta:
        blando(B, 'flat', F, w, h, d, 0.025, cc, 1)
        for x in (-0.2, 0.2):
            caja(B, 'flat', F, x - 0.018, x + 0.018, -0.003, h + 0.003, -d / 2 - 0.004, d / 2 + 0.004, (c[0] * 0.5, c[1] * 0.5, c[2] * 0.5, 0.6), 'fkt')
        s = -1 if de_pie else 1
        tubo(B, 'flat', F, [(-0.08, h / 2, s * d / 2), (-0.07, h / 2, s * (d / 2 + 0.04)), (0.07, h / 2, s * (d / 2 + 0.04)), (0.08, h / 2, s * d / 2)], 0.011, (0.05, 0.03, 0.02, 0.5), 5)
        for x in (-0.24, 0.24):
            caja(B, 'steel', F, x - 0.02, x + 0.02, h / 2 - 0.02, h / 2 + 0.02, s * d / 2 - 0.004, s * d / 2 + 0.004, LATON)
        return F
    forro = (0.45, 0.33, 0.24, 0.9)
    for (p0, p1, q0, q1) in ((-w / 2, w / 2, -d / 2, -d / 2 + 0.012), (-w / 2, w / 2, d / 2 - 0.012, d / 2), (-w / 2, -w / 2 + 0.012, -d / 2, d / 2), (w / 2 - 0.012, w / 2, -d / 2, d / 2)):
        caja(B, 'flat', F, p0, p1, 0.10, 0.11, q0, q1, cc, 't')            # canto
    G = Frame(F.p(0, 0.012, -d / 2 - 0.01), F.U, v_norm(v_add(v_mul(F.V, 0.97), v_mul(F.W, -0.25))))       # la tapa, algo vencida
    for (K, a, b, e, f) in ((F, -d / 2, d / 2, 0.0, 0.11),):
        caja(B, 'flat', K, -w / 2, w / 2, e, f, a, b, cc, 'fkrl')
        caja(B, 'flat', K, -w / 2 + 0.01, w / 2 - 0.01, 0.012, 0.014, a + 0.01, b - 0.01, forro, 't')
        for (q) in ((-w / 2 + 0.01, w / 2 - 0.01, a + 0.01, a + 0.011, 'f'), (-w / 2 + 0.01, w / 2 - 0.01, b - 0.011, b - 0.01, 'k'),
                    (-w / 2 + 0.01, -w / 2 + 0.011, a, b, 'r'), (w / 2 - 0.011, w / 2 - 0.01, a, b, 'l')):
            caja(B, 'flat', K, q[0], q[1], 0.0, 0.11, q[2], q[3], forro, q[4])
    caja(B, 'flat', G, -w / 2, w / 2, 0.0, d, -0.07, 0.0, cc, 'krltb')
    a, b, e, f = -w / 2, w / 2, 0.0, d
    caja(B, 'flat', G, a + 0.012, b - 0.012, 0.012, d - 0.012, -0.062, -0.06, forro, 'f')
    for (q, g) in (((a, a + 0.012, e, f), 'fr'), ((b - 0.012, b, e, f), 'fl'), ((a, b, e, e + 0.012), 'ft'), ((a, b, f - 0.012, f), 'fb')):
        caja(B, 'flat', G, *q, -0.06, 0.0, cc, g)
    rng = PAL.rng_for('casa_maleta', round(p[0], 2))
    for (x, z, sx, sz, ks) in ((-0.17, 0.02, 0.27, 0.33, ((0.40, 0.42, 0.45), (0.78, 0.76, 0.70), (0.30, 0.36, 0.30), (0.75, 0.70, 0.60))),
                               (0.13, -0.07, 0.29, 0.19, ((0.55, 0.50, 0.42), (0.18, 0.25, 0.38), (0.24, 0.32, 0.45))),
                               (0.12, 0.13, 0.25, 0.16, ((0.70, 0.68, 0.62), (0.45, 0.13, 0.12)))):
        yy = 0.014
        for k in ks:                                                    # camisas y jerséis doblados, uno sobre otro
            g = rng.uniform(0.028, 0.04)
            plegado(B, marco(F.p(x + rng.uniform(-0.01, 0.01), yy, z + rng.uniform(-0.01, 0.01)), yaw + rng.uniform(-0.12, 0.12)), sx, g, sz, k)
            yy += g
    return F


def mochila(B, p, yaw):
    """Mochila de lona: cuerpo, bolsillo, tapa, correas y una esterilla enrollada debajo."""
    F = m3(p, yaw, -0.16)
    c = (0.17, 0.17, 0.10)
    blando(B, 'fabric', F, 0.34, 0.46, 0.20, 0.07, c, 1, 0.02)
    blando(B, 'fabric', Frame(F.p(0, 0.05, 0.12), F.U, F.V, F.W), 0.25, 0.22, 0.10, 0.035, (0.14, 0.14, 0.085), 1)
    blando(B, 'fabric', Frame(F.p(0, 0.36, 0.02), F.U, F.V, F.W), 0.35, 0.14, 0.26, 0.05, (0.13, 0.13, 0.08), 1, 0.015)
    for x in (-0.09, 0.09):
        tubo_tela(B, F, [(x, 0.46, 0.13), (x, 0.32, 0.165), (x, 0.24, 0.17)], 0.010, (0.05, 0.05, 0.035), 4)
        tubo_tela(B, F, [(x, 0.44, -0.10), (x * 1.6, 0.30, -0.19), (x * 1.7, 0.12, -0.17), (x * 1.3, 0.04, -0.10)], 0.017, (0.06, 0.06, 0.04), 4)
    G = marco(p, yaw)
    cil(B, 'flat', G, -0.27, 0.075, 0.24, 0.075, 0.54, (0.18, 0.19, 0.20, 0.95), 12, (True, True), eje=G.U)


def aparador(B, F, yaw, w=1.5, h=0.92, d=0.46, c=NOGAL, choca=True):
    """Aparador bajo: tres puertas de cuarterones, tres cajones y tablero volado."""
    mueble(B, F, w, h - 0.03, d - 0.02, c, patas=0.10)
    caja(B, 'varnish', F, -w / 2 - 0.02, w / 2 + 0.02, h - 0.03, h, 0.0, d + 0.01, c)
    t = w / 3
    for i in range(3):
        a = -w / 2 + i * t + 0.012
        hoja_panel(B, F, a, a + t - 0.024, h - 0.19, h - 0.05, d - 0.02, c, m=0.02, tirador=(a + t / 2, h - 0.12))
        hoja_panel(B, F, a, a + t - 0.024, 0.13, h - 0.21, d - 0.02, c, tirador=(a + (t - 0.05 if i != 2 else 0.035), 0.45))
    if choca:
        col(B, F, yaw, -w / 2, w / 2, 0, h, 0, d)


def libreria(B, F, yaw, w, h, d, c, seed):
    """Librería abierta: costados, trasera, baldas con libros, fotos y cachivaches."""
    rng = PAL.rng_for('casa_libreria', seed)
    a = w / 2
    caja(B, 'varnish', F, -a, -a + 0.025, 0, h, 0, d, c, 'frlt')
    caja(B, 'varnish', F, a - 0.025, a, 0, h, 0, d, c, 'frlt')
    caja(B, 'varnish', F, -a, a, 0, h, 0, 0.01, (c[0] * 0.7, c[1] * 0.7, c[2] * 0.7), 'f')
    n = int((h - 0.1) / 0.33)
    ys = [0.08 + i * (h - 0.1) / n for i in range(n + 1)]
    for y in ys:
        caja(B, 'varnish', F, -a + 0.025, a - 0.025, y - 0.022, y, 0.01, d, c, 'ftb')
    caja(B, 'varnish', F, -a + 0.025, a - 0.025, 0, 0.058, d - 0.03, d - 0.02, c, 'f')
    for i, y in enumerate(ys[:-1]):
        x = -a + 0.03
        while x < a - 0.12:
            g = rng.random()
            m = min(rng.uniform(0.18, 0.5), a - 0.03 - x)
            if g < 0.75:
                p0 = rng.uniform(0, 1 - m / 1.1)
                alto = rng.uniform(0.19, 0.24)
                tira(B, F, rng.choice(['libros_a', 'libros_b']), x, x + m, y, alto, 0.02, d - rng.uniform(0.03, 0.09), (0.66, 0.6, 0.48), (p0, 0, p0 + m / 1.1, 1))
            elif g < 0.87:
                k = rng.choice(['foto_abuelos', 'foto_comunion', 'foto_boda'])
                portafotos(B, m3(F.p(x + 0.08, y, d * 0.6), yaw + rng.uniform(-0.25, 0.25), -0.18), k)
                m = 0.19
            else:
                torno(B, 'flat', F, x + 0.07, y, d * 0.5, [(0.035, 0), (0.06, 0.05), (0.055, 0.11), (0.025, 0.15), (0.035, 0.18)],
                      (*rng.choice([(0.10, 0.2, 0.36), (0.6, 0.55, 0.45), (0.35, 0.10, 0.06)]), 0.15), 12)
                m = 0.16
            x += m + rng.uniform(0.0, 0.06)
    col(B, F, yaw, -a, a, 0, h, 0, d)


def portafotos(B, F, cel, esc=0.8):
    W, H = AI.medida(cel)
    W, H = W * esc, H * esc
    c = (0.6, 0.45, 0.2, 0.3) if cel in ('foto_boda', 'foto_comunion') else (0.2, 0.1, 0.05, 0.4)
    G = Frame(F.p(0, H / 2 + 0.015, 0), F.U, F.V, F.W)
    caja(B, 'flat', G, -W / 2 - 0.015, W / 2 + 0.015, -H / 2 - 0.015, H / 2 + 0.015, -0.012, 0.0, c)
    lamina(B, cel, G, 0, 0, 0.003, W, H, rug=0.12)


def tele(B, F, w=0.62):
    """Televisor de tubo encendido: sin señal, con las barras de ajuste (emisivo muy tenue)."""
    h, d = w * 0.78, w * 0.72
    c = (0.035, 0.033, 0.032, 0.35)
    caja(B, 'flat', F, -w / 2, w / 2, 0.02, h, 0.0, 0.09, c, 'rltbk')
    x0, x1, y0, y1 = -w / 2 + 0.05, w / 2 - 0.05, 0.13, h - 0.05
    for q in ((-w / 2, x0, 0.02, h), (x1, w / 2, 0.02, h), (x0, x1, 0.02, y0), (x0, x1, y1, h)):
        caja(B, 'flat', F, q[0], q[1], q[2], q[3], 0.0, 0.09, c, 'f')
    G = Frame(F.p(0, h * 0.5, 0), F.U, F.V, F.W)                          # joroba del tubo
    P = [[G.p(sx * w * e, sy * h * e2, zz) for (sx, sy) in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))] for (e, e2, zz) in ((0.47, 0.44, 0.0), (0.42, 0.38, -d * 0.4), (0.24, 0.2, -d * 0.62))]
    malla(B, 'flat', P[::-1], lambda s, t: (s, t), c, smooth=False)
    B.poly('flat', P[2][:4][::-1], c, 'vc')
    barras = [(0.75, 0.75, 0.72), (0.7, 0.62, 0.06), (0.06, 0.6, 0.62), (0.06, 0.55, 0.08), (0.6, 0.06, 0.5), (0.6, 0.05, 0.04), (0.05, 0.07, 0.6)]
    bw = (x1 - x0) / 7
    comba = lambda x: 0.078 + 0.014 * (1 - (2 * (x - (x0 + x1) / 2) / (x1 - x0)) ** 2)
    ym = y0 + (y1 - y0) * 0.24
    for i, k in enumerate(barras):
        a, b = x0 + i * bw, x0 + (i + 1) * bw
        g = 0.03 + 0.12 * i
        for (p, q, kk) in ((ym, y1, k), (y0, ym, (g, g, g))):
            B.poly('emit', [F.p(a, p, comba(a)), F.p(b, p, comba(b)), F.p(b, q, comba(b)), F.p(a, q, comba(a))], (*kk, 0.016), 'nb')
    for i in range(5):
        cil(B, 'flat', F, x1 - 0.03 - i * 0.05, 0.07, 0.09, 0.012, 0.012, (0.3, 0.3, 0.3, 0.3), 8, eje=F.W)
    for s in (-1, 1):
        tubo(B, 'steel', F, [(0, h, 0.0), (s * 0.24, h + 0.34, 0.0)], 0.003, CROMO, 4)


def sofa(B, F, yaw, w=1.95, c=(0.20, 0.30, 0.24)):
    """Sofá de tres plazas de los ochenta: base, brazos, cojines sueltos y patas; F en el centro del borde trasero."""
    d = 0.86
    c2 = (c[0] * 0.88, c[1] * 0.88, c[2] * 0.88)
    S = lambda x, y, z, cab=0.0: Frame(F.p(x, y, z), F.U, v_norm(v_add(v_mul(F.V, math.cos(cab)), v_mul(F.W, math.sin(cab)))))
    blando(B, 'fabric', S(0, 0.10, d / 2 + 0.02), w - 0.06, 0.22, d - 0.08, 0.04, c2, 1)
    blando(B, 'fabric', S(0, 0.28, 0.13, -0.12), w - 0.1, 0.56, 0.18, 0.07, c2, 1)
    for s in (-1, 1):
        blando(B, 'fabric', S(s * (w / 2 - 0.10), 0.10, d / 2 + 0.02), 0.20, 0.50, d - 0.04, 0.07, c, 1, 0.02)
    t = (w - 0.40) / 3
    for i in range(3):
        x = -w / 2 + 0.20 + t * (i + 0.5)
        k = (1.0, 0.94, 1.05)[i]
        q = tuple(v * k for v in c)
        blando(B, 'fabric', S(x, 0.31, d / 2 + 0.10), t - 0.012, 0.15, d - 0.24, 0.05, q, 2, (0.026, 0.006, 0.020)[i])
        blando(B, 'fabric', S(x, 0.44, 0.27, -0.24), t - 0.018, 0.42, 0.15, 0.055, q, 2, 0.02)
        z, r_ = d - 0.02 + 0.002, tuple(v * 0.62 for v in c)                # ribete de los cantos
        for yy in (0.335, 0.435):
            tubo_tela(B, F, [(x - t / 2 + 0.03, yy, z - 0.012), (x - t / 2 + 0.07, yy, z), (x + t / 2 - 0.07, yy, z), (x + t / 2 - 0.03, yy, z - 0.012)], 0.0055, r_, 4)
    for x in (-w / 2 + 0.1, w / 2 - 0.1):
        for z in (0.1, d - 0.08):
            cil(B, 'varnish', F, x, 0, z, 0.018, 0.11, OSCURO, 8, rt=0.028)
    col(B, F, yaw, -w / 2, w / 2, 0, 0.62, 0.0, d, 'fabric', True)
    col(B, F, yaw, -w / 2, w / 2, 0.62, 0.88, 0.0, 0.26, 'fabric', True)


def butaca(B, F, yaw, c=(0.34, 0.12, 0.07)):
    if kit(B, 'armchair_old_01', F.p(0, 0, 0.42), yaw):
        return
    d, w = 0.8, 0.78
    S = lambda x, y, z, cab=0.0: Frame(F.p(x, y, z), F.U, v_norm(v_add(v_mul(F.V, math.cos(cab)), v_mul(F.W, math.sin(cab)))))
    blando(B, 'fabric', S(0, 0.12, d / 2), w - 0.06, 0.2, d - 0.06, 0.04, c, 2)
    blando(B, 'fabric', S(0, 0.28, 0.14, -0.2), w - 0.12, 0.72, 0.17, 0.07, c, 2, 0.02)
    for s in (-1, 1):
        blando(B, 'fabric', S(s * (w / 2 - 0.08), 0.12, d / 2 + 0.02), 0.16, 0.48, d - 0.04, 0.06, c, 2, 0.015)
        for z in (0.1, d - 0.1):
            cil(B, 'varnish', F, s * (w / 2 - 0.1), 0, z, 0.016, 0.13, OSCURO, 7, rt=0.026)
    blando(B, 'fabric', S(0, 0.31, d / 2 + 0.06), w - 0.32, 0.14, d - 0.24, 0.05, (c[0] * 1.1, c[1] * 1.1, c[2] * 1.1), 2, 0.03)
    col(B, F, yaw, -w / 2, w / 2, 0, 0.6, 0.0, d, 'fabric')
    col(B, F, yaw, -w / 2, w / 2, 0.6, 0.98, 0.0, 0.3, 'fabric')


def camilla(B, p, r=0.52, h=0.74):
    """Mesa camilla: faldas con pliegues hasta el suelo, hule de cuadros encima y el brasero que asoma."""
    F = marco(p)
    N, niv = 40, 2
    P = []
    for j in range(niv + 1):
        t = j / niv
        fila = []
        for i in range(N + 1):
            a = 2 * math.pi * i / N
            k = r + (1 - t) * (0.06 + 0.035 * math.sin(a * 10)) + 0.004
            fila.append(F.p(math.sin(a) * k, 0.012 + (h - 0.012) * t, math.cos(a) * k))
        P.append(fila)
    tela(B, P, (0.27, 0.075, 0.055), 4.0)
    circ = [(math.cos(2 * math.pi * i / 28) * (r + 0.035), math.sin(2 * math.pi * i / 28) * (r + 0.035)) for i in range(28)]
    u0, v0, u1, v1 = AI.uv('hule')
    s = 0.4
    for i in range(-2, 2):
        for j in range(-2, 2):
            q = circ
            for (k, lim, mayor) in ((0, i * s, True), (0, (i + 1) * s, False), (1, j * s, True), (1, (j + 1) * s, False)):
                q = recorta(q, k, lim, mayor) if len(q) >= 3 else q
            if len(q) >= 3:
                pts = [F.p(x, h + 0.006, -z) for (x, z) in q]
                uvs = [(u0 + (u1 - u0) * (x / s - i), v0 + (v1 - v0) * (z / s - j)) for (x, z) in q]
                if poly_normal(pts)[1] < 0:
                    pts, uvs = pts[::-1], uvs[::-1]
                B.quad_uv('estancias', pts, uvs, (1, 1, 1, 0.22), 'vc')
    m = 28                                                              # caída del hule, ondulada
    P = [[F.p(math.sin(2 * math.pi * i / m) * (r + 0.035 + dr + 0.012 * (i % 2) * (dr > 0)), y, math.cos(2 * math.pi * i / m) * (r + 0.035 + dr + 0.012 * (i % 2) * (dr > 0)))
          for i in range(m + 1)] for (dr, y) in ((0.022, h - 0.10), (0.0, h + 0.006))]
    malla(B, 'estancias', P, lambda a, t: (u0 + (u1 - u0) * ((a * 8.7) % 1.0 if a < 1 else 0.7), v0 + (v1 - v0) * 0.25 * t), (1, 1, 1, 0.22))
    B.collider_box((p[0] - r * 0.9, p[1], p[2] - r * 0.9), (p[0] + r * 0.9, p[1] + h, p[2] + r * 0.9), surface='wood', solid=True)


def vajilla(B, F, x, y, z, rng, tipo='plato'):
    lo = (0.80, 0.78, 0.72, 0.15)
    if tipo == 'plato':
        torno(B, 'flat', F, x, y, z, [(0.055, 0), (0.115, 0.018), (0.118, 0.02), (0.075, 0.008), (0.0, 0.008)], lo, 16)
    elif tipo == 'pila':
        n = rng.randint(4, 6)
        torno(B, 'flat', F, x, y, z, [(0.06, 0), (0.115, 0.018)] + [(0.108 + 0.007 * (k % 2), 0.018 + 0.007 * k) for k in range(1, n)] + [(0.075, 0.012 + 0.007 * n - 0.007), (0, 0.012 + 0.007 * n - 0.007)], lo, 16)
    elif tipo == 'vaso':
        cil(B, 'flat', F, x, y, z, 0.026, 0.09, (0.45, 0.5, 0.5, 0.06), 10, (True, False), 0.032, inner=True)
    elif tipo == 'taza':
        cil(B, 'flat', F, x, y, z, 0.03, 0.065, lo, 10, (True, False), 0.04, inner=True)
        tubo(B, 'flat', F, [(x + 0.036, y + 0.05, z), (x + 0.06, y + 0.045, z), (x + 0.058, y + 0.02, z), (x + 0.034, y + 0.015, z)], 0.005, lo, 3)
    elif tipo == 'olla':
        c = rng.choice([(0.45, 0.06, 0.04, 0.3), (0.05, 0.10, 0.22, 0.3), (0.5, 0.5, 0.5, 0.25)])
        torno(B, 'enamel', F, x, y, z, [(0.10, 0), (0.115, 0.02), (0.115, 0.15), (0.122, 0.155), (0.122, 0.165), (0.05, 0.185), (0.0, 0.19)], c, 16)
        torno(B, 'flat', F, x, y + 0.188, z, [(0.012, 0), (0.02, 0.015), (0.014, 0.03), (0, 0.032)], (0.03, 0.03, 0.03, 0.4), 6)
        for s in (-1, 1):
            tubo(B, 'enamel', F, [(x + s * 0.11, y + 0.12, z - 0.035), (x + s * 0.15, y + 0.125, z - 0.03), (x + s * 0.15, y + 0.125, z + 0.03), (x + s * 0.11, y + 0.12, z + 0.035)], 0.007, c, 4)
    elif tipo == 'botella':
        c = rng.choice([(0.02, 0.09, 0.03, 0.05), (0.14, 0.06, 0.015, 0.06), (0.4, 0.45, 0.42, 0.06)])
        torno(B, 'flat', F, x, y, z, [(0.038, 0), (0.038, 0.18), (0.016, 0.235), (0.014, 0.29), (0.017, 0.305)], c, 9)
    elif tipo == 'cazo':
        cil(B, 'steel', F, x, y, z, 0.085, 0.08, ACERO, 12, (True, False), inner=True)
        tubo(B, 'flat', F, [(x + 0.08, y + 0.07, z), (x + 0.24, y + 0.085, z + 0.04)], 0.009, (0.03, 0.03, 0.03, 0.5), 5)


def cocina_bajos(B, F, yaw, x0, x1, tipo, c, rng):
    """Módulo bajo de cocina: zócalo, cuerpo y frentes."""
    d = 0.58
    caja(B, 'enamel', F, x0, x1, 0.10, 0.84, 0.0, d, c, 'frl')
    caja(B, 'flat', F, x0, x1, 0.0, 0.10, 0.0, d - 0.06, (0.06, 0.055, 0.05, 0.7), 'frl')
    if tipo == 'cajones':
        for i in range(4):
            a = 0.115 + i * 0.18
            hoja_panel(B, F, x0 + 0.006, x1 - 0.006, a, a + 0.172, d, c, 'enamel', 0.025, 0.012, ((x0 + x1) / 2, a + 0.09))
    elif tipo == 'puertas':
        n = max(1, int(round((x1 - x0) / 0.45)))
        w = (x1 - x0) / n
        for i in range(n):
            a = x0 + i * w
            hoja_panel(B, F, a + 0.005, a + w - 0.005, 0.115, 0.83, d, c, 'enamel', 0.055, 0.014, (a + (w - 0.05 if i % 2 == 0 else 0.05), 0.72))


# ================================================================================================ cuartos: planta baja
def zaguan_casa(B, rng):
    # arcón con su percha encima, zapatos y paragüero (tabique este, junto a la escalera)
    F = marco((18.94, 0, 12.0), OESTE)
    mueble(B, F, 1.15, 0.46, 0.42, NOGAL, faces='frl')
    caja(B, 'varnish', F, -0.60, 0.60, 0.46, 0.49, 0.0, 0.45, NOGAL)
    for i in range(2):
        hoja_panel(B, F, -0.56 + i * 0.57, -0.01 + i * 0.57, 0.04, 0.44, 0.42, NOGAL)
    col(B, F, OESTE, -0.6, 0.6, 0, 0.49, 0, 0.45)
    fr = cara('O', 18.94)
    listones(B, 'varnish', fr, 11.35, 12.65, 1.72, 1.86, 0.0, 0.022, (*NOGAL, 1), 'vc')
    listones(B, 'varnish', fr, 11.35, 12.65, 1.86, 1.885, 0.0, 0.2, (*NOGAL, 1), 'vc')
    for i in range(6):
        z = 11.45 + i * 0.22
        B.tube('steel', [fr.p(z, 1.80, 0.02), fr.p(z, 1.785, 0.075), fr.p(z, 1.83, 0.09)], 0.007, seg=5, color=LATON, mode='vc')
        B.tube('steel', [fr.p(z, 1.76, 0.02), fr.p(z, 1.725, 0.05), fr.p(z, 1.755, 0.06)], 0.006, seg=5, color=LATON, mode='vc')
    prenda(B, m3((18.80, 1.80, 11.67), OESTE), 0.46, 0.92, (0.055, 0.065, 0.085), 'chaqueta', 1)
    prenda(B, m3((18.81, 1.80, 12.11), OESTE), 0.42, 0.78, (0.27, 0.17, 0.085), 'chaqueta', 2)
    G = marco((18.83, 1.885, 12.45), 0.3)                                # sombrero de paja en la repisa
    torno(B, 'flat', G, 0, 0, 0, [(0.19, 0.0), (0.185, 0.012), (0.095, 0.02), (0.085, 0.10), (0.05, 0.115), (0, 0.115)], (0.55, 0.42, 0.22, 0.9), 10)
    cil(B, 'flat', G, 0, 0.022, 0, 0.0935, 0.022, (0.05, 0.04, 0.04, 0.8), 16, (False, False))
    for (dx, dz, a) in ((-0.62, 0.62, 0.2), (-0.60, 0.50, -0.15)):        # zapatillas al pie
        blando(B, 'flat', marco((18.94 + dx, 0.012, 12.0 + dz), OESTE + a), 0.09, 0.075, 0.26, 0.035, (0.09, 0.05, 0.03, 0.6), 1)
    P = marco((18.70, 0, 11.20), 0)                                      # paragüero
    cil(B, 'enamel', P, 0, 0, 0, 0.10, 0.48, (0.05, 0.13, 0.09, 0.6), 14, (True, False), 0.12, inner=True)
    for (a, c) in ((0.10, (0.02, 0.02, 0.025)), (-0.12, (0.20, 0.03, 0.03))):
        tubo_tela(B, P, [(a * 0.3, 0.06, 0), (a * 0.6, 0.5, 0.03), (a, 0.72, 0.06)], 0.022, c, 5)
        tubo(B, 'varnish', P, [(a, 0.72, 0.06), (a * 1.2, 0.86, 0.075), (a * 1.6, 0.89, 0.09), (a * 1.8, 0.86, 0.10)], 0.009, OSCURO, 5)
    # entre la puerta de la calle y el taller: aspidistra, cuadro y platos
    kit(B, 'aspidistra_pot_01', (14.92, 0.012, 9.02), 0.7, 0.92)
    s = cara('S', 8.56)
    cuadro(B, 'cuadro_pueblo', s, 15.35, 1.95)
    # consola con la correspondencia, llaves y espejo, al otro lado de la puerta del taller
    F = marco((18.22, 0, 8.56), SUR)
    c = OSCURO
    caja(B, 'varnish', F, -0.45, 0.45, 0.80, 0.83, 0.0, 0.30, c)
    caja(B, 'varnish', F, -0.42, 0.42, 0.68, 0.80, 0.01, 0.27, c, 'frlb')
    hoja_panel(B, F, -0.2, 0.2, 0.69, 0.79, 0.27, c, m=0.012, res=0.01, tirador=(0, 0.74))
    for x in (-0.40, 0.40):
        for z in (0.03, 0.25):
            cil(B, 'varnish', F, x, 0, z, 0.014, 0.68, c, 7, (False, False), 0.026)
    col(B, F, SUR, -0.45, 0.45, 0, 0.83, 0, 0.30)
    papel(B, 18.05, 0.83, 8.74, 0.5, 'periodico', (0.1, 0.4, 0.75, 0.75))
    papel(B, 18.2, 0.834, 8.70, -0.3, 'aviso_portal')
    torno(B, 'flat', F, 0.25, 0.83, 0.15, [(0.04, 0), (0.09, 0.03), (0.095, 0.035), (0.05, 0.012), (0, 0.012)], (0.06, 0.12, 0.3, 0.12), 11)
    B.quad_uv('steel', [s.p(17.92, 1.18, 0.022), s.p(18.52, 1.18, 0.022), s.p(18.52, 1.98, 0.022), s.p(17.92, 1.98, 0.022)], [(0, 0), (0.6, 0), (0.6, 0.8), (0, 0.8)], (0.82, 0.84, 0.84, 0.03), 'vc')
    for (a, b, p, q) in ((17.86, 18.58, 1.98, 2.05), (17.86, 18.58, 1.11, 1.18), (17.86, 17.92, 1.18, 1.98), (18.52, 18.58, 1.18, 1.98)):
        B.box_frame('flat', s, a, b, p, q, 0.0, 0.035, (0.36, 0.21, 0.07, 0.35), 'vc')
    # buzón, telefonillo e interruptor en el muro de la calle; cartas por el suelo
    e = cara('E', X0)
    if not kit(B, 'mailbox_wall_01', (X0, 1.45, 11.35), ESTE):
        B.box_frame('enamel', e, -11.50, -11.20, 1.28, 1.62, 0, 0.1, (0.05, 0.14, 0.09, 0.7), 'vc')
    lamina(B, 'telefonillo', e, -10.98, 1.5, 0.03, rug=0.3)
    B.box_frame('flat', e, -11.04, -10.92, 1.37, 1.63, 0, 0.029, (0.6, 0.58, 0.52, 0.4), 'vc')
    for (x, z, a, p) in ((15.25, 11.1, 0.4, (0, 0.5, 1, 1)), (15.5, 10.85, 1.6, (0, 0, 1, 0.5)), (15.1, 11.45, 2.4, (0.2, 0.2, 0.9, 0.6)), (15.75, 11.25, -0.5, (0, 0.6, 0.6, 1))):
        papel(B, x, 0.012, z, a, 'aviso_portal' if p[1] == 0.5 else 'periodico', p, (0.95, 0.94, 0.9))
    # escalera: pasamanos, platos y fotos que suben con ella; una maleta que se quedó al pie
    n = cara('N', Z1)
    alt = lambda x: (x - F1[0]) / (F1[1] - F1[0]) * H1
    B.tube('varnish', [n.p(-x, alt(x) + 0.92, 0.06) for x in (16.3, 19.0, 21.5, 23.2)], 0.022, seg=7, color=(*NOGAL, 1), mode='vc')
    for x in (16.8, 18.9, 21.0, 22.9):
        B.tube('steel', [n.p(-x, alt(x) + 0.86, 0.0), n.p(-x, alt(x) + 0.86, 0.06), n.p(-x, alt(x) + 0.90, 0.06)], 0.007, seg=5, color=LATON, mode='vc')
    for (x, dy, cel) in ((17.0, 1.75, 'plato_a'), (17.65, 1.72, 'plato_b'), (18.3, 1.78, 'plato_a')):
        disco(B, cel, n, -x, alt(x) + dy, 0.022, 0.13, rug=0.15)
        cil(B, 'flat', Frame(n.p(-x, alt(x) + dy, 0), n.U, n.V, n.W), 0, 0, 0, 0.09, 0.02, (0.7, 0.68, 0.6, 0.3), 16, (False, False), 0.13, eje=n.W)
    cuadro(B, 'foto_barrio', n, -19.7, alt(19.7) + 1.75)
    cuadro(B, 'foto_abuelos', n, -20.7, alt(20.7) + 1.72, ancho=0.3, alto=0.375, mat='varnish')
    maleta(B, (15.15, 0.012, 14.15), 2.7, (0.20, 0.10, 0.05), de_pie=True)
    maleta(B, (15.75, 0.012, 14.22), 0.35, (0.06, 0.09, 0.13))
    cbox(B, 14.8, 0, 13.95, 16.05, 0.44, 14.6, 'fabric')


def taller(B, rng):
    # --- banco de trabajo bajo el tablero de herramientas (muro norte)
    F = marco((17.2, 0, Z0), SUR)
    c = PINO
    caja(B, 'varnish', F, -0.95, 0.95, 0.80, 0.87, 0.0, 0.66, c)
    for x in (-0.85, 0.75):
        for z in (0.05, 0.50):
            caja(B, 'varnish', F, x, x + 0.1, 0, 0.80, z, z + 0.1, c, 'fkrl')
    caja(B, 'varnish', F, -0.85, 0.85, 0.20, 0.23, 0.05, 0.60, c)
    caja(B, 'varnish', F, -0.75, 0.75, 0.66, 0.80, 0.54, 0.58, c, 'fkb')
    hoja_panel(B, F, -0.45, 0.05, 0.67, 0.79, 0.58, c, m=0.02, tirador=(-0.2, 0.73))
    col(B, F, SUR, -0.95, 0.95, 0, 0.87, 0, 0.66)
    carga(B, F, -0.8, 0.0, 0.23, 0.35, 0.6, 'cartones', rng)
    bote(B, F, 0.3, 0.23, 0.35, 0.10, 0.22, rng)
    bote(B, F, 0.55, 0.23, 0.30, 0.085, 0.19, rng)
    y = 0.87
    # tornillo de banco
    ac = (0.05, 0.12, 0.20, 0.8)
    G = marco(F.p(0.72, y, 0.50), SUR)
    caja(B, 'enamel', G, -0.07, 0.07, 0, 0.05, -0.12, 0.08, ac)
    caja(B, 'enamel', G, -0.06, 0.06, 0.05, 0.16, -0.10, -0.01, ac)
    caja(B, 'enamel', G, -0.06, 0.06, 0.05, 0.16, 0.05, 0.12, ac)
    caja(B, 'steel', G, -0.075, 0.075, 0.12, 0.165, -0.015, 0.0, ACERO)
    caja(B, 'steel', G, -0.075, 0.075, 0.12, 0.165, 0.035, 0.05, ACERO)
    cil(B, 'steel', G, 0, 0.09, 0.12, 0.014, 0.12, ACERO, 8, eje=G.W)
    tubo(B, 'steel', G, [(-0.09, 0.12, 0.22), (0.09, 0.06, 0.22)], 0.007, ACERO)
    # flexo, radio, tarros de tornillos y trapos
    tubo(B, 'enamel', F, [(-0.75, y, 0.15), (-0.78, y + 0.36, 0.12), (-0.55, y + 0.62, 0.30)], 0.009, (0.35, 0.05, 0.03, 0.6), 6)
    cil(B, 'enamel', F, -0.75, y, 0.15, 0.09, 0.025, (0.35, 0.05, 0.03, 0.6), 14)
    q = v_norm(v_add(v_mul(F.V, -0.8), v_mul(F.W, 0.6)))
    B.cylinder('enamel', F.p(-0.55, y + 0.62, 0.30), 0.03, 0.15, seg=14, color=(0.35, 0.05, 0.03, 0.6), mode='vc', caps=(True, False), radius_top=0.09, axis=q, inner=True)
    G = marco(F.p(-0.30, y, 0.30), 0.25)
    caja(B, 'enamel', G, -0.22, 0.22, 0, 0.17, -0.1, 0.1, (0.45, 0.05, 0.03, 0.9))
    tubo(B, 'steel', G, [(-0.13, 0.17, 0), (-0.12, 0.24, 0), (0.12, 0.24, 0), (0.13, 0.17, 0)], 0.009, ACERO)
    for i in range(5):
        tarro(B, F, 0.02 + i * 0.115, y, 0.09, 0.043, 0.12, [(0.2, 0.19, 0.17), (0.3, 0.24, 0.1), (0.16, 0.17, 0.18)][i % 3])
    manta(B, F.p(0.28, y, 0.42), 0.4, 0.34, 0.24, (0.45, 0.30, 0.25), 'trapo', 0.03)
    # tablero perforado con la silueta de cada herramienta
    s = cara('S', Z0)
    listones(B, 'wood', s, 16.30, 18.10, 1.28, 2.10, 0.0, 0.022, (0.95, 0.85, 0.7, 1), 'vc')
    H = Frame((0, 0, Z0 + 0.03), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    mg = (0.45, 0.10, 0.04)
    for i in range(3):                                                  # martillos
        x = 16.42 + i * 0.15
        tubo(B, 'varnish', H, [(x, 1.62, 0.02), (x, 1.93 - i * 0.03, 0.02)], 0.011, PINO)
        caja(B, 'steel', H, x - 0.05, x + 0.045, 1.92 - i * 0.03, 1.955 - i * 0.03, 0.005, 0.038, ACERO)
    for i in range(6):                                                  # llaves fijas de mayor a menor
        x, L = 16.90 + i * 0.07, 0.27 - i * 0.03
        caja(B, 'steel', H, x - 0.008, x + 0.008, 1.98 - L, 1.98, 0.002, 0.009, ACERO, 'frltb')
        for yy in (1.98 - L, 1.98):
            cil(B, 'steel', H, x, yy, 0.0, 0.019, 0.011, ACERO, 6, eje=(0, 0, 1))
    for i in range(5):                                                  # destornilladores
        x = 16.90 + i * 0.075
        cil(B, 'flat', H, x, 1.50, 0.02, 0.013, 0.09, (*[mg, (0.05, 0.12, 0.35), (0.5, 0.35, 0.03)][i % 3], 0.35), 8, (True, True))
        cil(B, 'steel', H, x, 1.36, 0.02, 0.004, 0.14, ACERO, 6, (True, False))
    pts = [(17.40, 1.88), (17.95, 1.92), (17.95, 1.97), (17.40, 2.01)]      # serrucho
    B.poly('steel', [H.p(a, b, 0.012) for (a, b) in pts], ACERO, 'vc')
    caja(B, 'varnish', H, 17.36, 17.47, 1.86, 2.03, 0.002, 0.026, ROBLE)
    for i in range(3):                                                  # alicates y tenazas
        x = 17.45 + i * 0.13
        for sg in (-1, 1):
            tubo(B, 'flat', H, [(x, 1.70, 0.015), (x + sg * 0.028, 1.62, 0.015), (x + sg * 0.022, 1.53, 0.015)], 0.008, (*mg, 0.4), 5)
        caja(B, 'steel', H, x - 0.014, x + 0.014, 1.69, 1.76, 0.006, 0.024, ACERO)
    tubo(B, 'flat', H, [(17.90 + math.cos(t) * 0.09, 1.60 + math.sin(t) * 0.12, 0.02 + 0.004 * (t % 1)) for t in [i * 0.55 for i in range(26)]], 0.007, (0.55, 0.20, 0.03, 0.5), 4)   # alargadera
    PR.tube_light(B, (16.6, 2.72, 2.75), (17.8, 2.72, 2.75), k=0.35)
    B.box('enamel', (16.55, 2.74, 2.70), (17.85, 2.80, 2.80), (0.7, 0.7, 0.66, 0.4), 'vc')
    for x in (16.7, 17.7):
        B.tube('flat', [(x, 2.80, 2.75), (x, TB, 2.75)], 0.004, seg=4, color=(0.05, 0.05, 0.05, 0.6), mode='vc')
    # --- estanterías
    F = marco((19.75, 0, Z0), SUR)
    estanteria(B, F, SUR, 1.6, 0.45, [0.12, 0.62, 1.08, 1.50, 1.90], ['botes', 'madera', 'tarros', 'botes_a', 'cartones'], rng)
    F = marco((20.84, 0, 4.35), OESTE)
    estanteria(B, F, OESTE, 1.5, 0.42, [0.12, 0.58, 1.05, 1.50, 1.92], ['garrafas', 'cartones', 'madera', 'latas_a', 'trapos'], rng, (0.30, 0.16, 0.08, 0.7))
    # --- en medio: una puerta a medio pintar sobre dos borriquetas
    G = marco((17.25, 0, 5.35), 0.06)
    for x in (-0.68, 0.68):
        for sx in (-0.05, 0.05):
            tubo(B, 'varnish', G, [(x + sx * 4, 0, -0.32), (x + sx, 0.74, -0.26)], 0.022, PINO, 4)
            tubo(B, 'varnish', G, [(x + sx * 4, 0, 0.32), (x + sx, 0.74, 0.26)], 0.022, PINO, 4)
        caja(B, 'varnish', G, x - 0.05, x + 0.05, 0.70, 0.78, -0.42, 0.42, PINO)
    T = Frame(G.p(-1.0, 0.80, -0.36), G.U, G.W, v_mul(G.V, -1.0))       # tablero tumbado: u a lo largo, v a lo ancho, w hacia abajo
    hc = (0.16, 0.30, 0.34, 0.2)
    caja(B, 'enamel', T, 0, 2.0, 0, 0.72, -0.018, 0.018, (0.40, 0.30, 0.20, 0.25))
    caja(B, 'enamel', T, 0, 1.25, 0.0, 0.72, -0.0195, -0.018, hc, 'k')
    for (a, b) in ((0.12, 0.85), (1.0, 1.88)):
        for (p, q, r, t) in ((a, b, 0.12, 0.145), (a, b, 0.575, 0.60), (a, a + 0.025, 0.12, 0.60), (b - 0.025, b, 0.12, 0.60)):
            caja(B, 'enamel', T, p, q, r, t, -0.03, -0.018, hc if (p + q) / 2 < 1.25 else (0.40, 0.30, 0.20, 0.25), 'krltb')
    col(B, G, 0.06, -1.0, 1.0, 0, 0.82, -0.38, 0.38, 'wood')
    bote(B, G, 0.45, 0.82, 0.1, 0.085, 0.18, rng, True)
    tubo(B, 'varnish', G, [(0.62, 0.832, 0.12), (0.78, 0.835, 0.2)], 0.010, ROBLE, 6)      # brocha
    caja(B, 'flat', m3(G.p(0.60, 0.822, 0.11), 0.06 - 0.45), -0.09, 0.0, 0.0, 0.02, -0.025, 0.025, (0.12, 0.24, 0.27, 0.7))
    for (x, z, a) in ((16.5, 5.95, 0.2), (17.05, 6.05, 1.7), (17.6, 5.90, -0.3), (16.75, 4.75, 1.4), (18.0, 5.0, 0.5), (16.2, 5.3, 2.0)):
        papel(B, x, 0.001, z, a, 'periodico', color=(0.92, 0.90, 0.84))
    for (x, z) in ((16.1, 6.0), (15.92, 5.78), (18.35, 5.65)):
        bote(B, marco((0, 0, 0)), x, 0.0, z, 0.10, 0.21, rng)
    # --- la bici contra el muro de la plaza y sacos de yeso en el rincón
    bicicleta(B, m3((14.72, 0, 6.75), ESTE, -0.16))
    cbox(B, 14.4, 0, 5.95, 14.86, 1.0, 7.6, 'metal')
    for (x, y, z, a) in ((14.82, 0.0, 2.95, 1.6), (14.86, 0.16, 2.98, 1.45), (14.80, 0.32, 2.92, 1.7), (15.42, 0.0, 2.85, 0.2)):
        saco(B, (x, y, z), a, 'saco_harina', rng)
    cbox(B, 14.45, 0, 2.6, 15.2, 0.5, 3.3, 'fabric')
    K = marco((15.05, 0, 3.65), 0.5)                                     # cubo de obra con la paleta
    cil(B, 'flat', K, 0, 0, 0, 0.11, 0.27, (0.03, 0.03, 0.03, 0.7), 14, (True, False), 0.15, inner=True)
    cil(B, 'flat', K, 0, 0.17, 0, 0.135, 0.004, (0.45, 0.42, 0.38, 0.95), 14)
    tubo(B, 'varnish', K, [(0.05, 0.16, 0), (0.14, 0.33, 0.03)], 0.012, ROBLE)
    # --- cuadro eléctrico y contador junto a la puerta, con sus tubos; escalera de mano
    n = cara('N', 8.44)
    B.box_frame('flat', n, -18.17, -17.83, 1.36, 1.84, 0, 0.09, (0.55, 0.54, 0.49, 0.4), 'vc', faces='rltb')
    lamina(B, 'cuadro_electrico', n, -18.0, 1.60, 0.09, rug=0.4)
    B.box_frame('flat', n, -18.55, -18.35, 1.45, 1.74, 0, 0.11, (0.04, 0.04, 0.045, 0.3), 'vc', faces='rltb')
    lamina(B, 'contador', n, -18.45, 1.595, 0.11, rug=0.15)
    gr = (0.45, 0.45, 0.44, 0.45)
    for (u, a, b) in ((-18.0, 1.84, TB - 0.02), (-18.45, 1.74, TB - 0.02), (-18.08, 0.35, 1.36)):
        B.tube('flat', [n.p(u, a, 0.02), n.p(u, b, 0.02)], 0.011, seg=6, color=gr, mode='vc')
    B.tube('flat', [n.p(-18.0, 2.3, 0.02), n.p(-17.55, 2.3, 0.02), n.p(-17.55, 1.15, 0.02)], 0.009, seg=5, color=gr, mode='vc')
    lamina(B, 'interruptor', n, -17.56, 1.15, 0.03, rug=0.35)
    lamina(B, 'enchufe', n, -18.08, 0.35, 0.03, rug=0.35)
    escalera_mano(B, m3((19.75, 0, 8.02), NORTE, -0.17), 2.45)
    cbox(B, 19.45, 0, 8.0, 20.05, 2.2, 8.44)
    lamina(B, 'calendario', n, -20.45, 1.6, 0.008, rug=0.6)


def escalera_mano(B, F, L, w=0.42):
    for x in (-w / 2, w / 2):
        caja(B, 'varnish', F, x - 0.02, x + 0.02, 0, L, -0.035, 0.035, PINO)
    n = int(L / 0.29)
    for i in range(n):
        cil(B, 'varnish', F, -w / 2, 0.22 + i * 0.29, 0, 0.015, w, ROBLE, 6, (False, False), eje=F.U)


def barril(B, F, x, z, s=1.0):
    """Tonel tumbado sobre su poyo (eje según +w): duelas de dos tonos, aros, testa hundida y espita."""
    y, L = 0.18 + 0.30 * s, 0.86 * s
    G = Frame(F.p(x, y, z), F.U, F.W, v_mul(F.V, -1))                      # v = eje del tonel
    r = PAL.rng_for('casa_tonel', round(F.p(x, 0, z)[0], 2))
    prof = [(0.237, 0), (0.272, 0.13), (0.294, 0.28), (0.302, 0.43), (0.294, 0.58), (0.272, 0.73), (0.237, 0.86)]
    N = 24
    en = lambda a, q, h: G.p(math.sin(a) * q * s, h * s, math.cos(a) * q * s)
    for i in range(N):
        a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
        k = (1.0, 0.80)[i % 2] * r.uniform(0.86, 1.12)
        malla(B, 'varnish', [[en(a0, q, h), en(a1, q, h)] for (q, h) in prof], lambda t, v, i=i: ((i * 0.37) % 2 + t * 0.075, v * L), (0.25 * k, 0.135 * k, 0.066 * k, 1))
    for h in (0.045, 0.20, 0.66, 0.815):
        q = 0.250 if h < 0.1 or h > 0.76 else 0.287
        cil(B, 'enamel', G, 0, h * s - 0.018, 0, (q + 0.004) * s, 0.036, (0.10, 0.09, 0.085, 0.9), N, (False, False), eje=G.V)
    for (h, sg) in ((0.0, -1), (0.86, 1)):
        A = [2 * math.pi * i / N * sg for i in range(N + 1)]
        c = (0.21, 0.115, 0.056)
        malla(B, 'varnish', [[en(a, q, h - sg * dz) for a in A] for (q, dz) in ((0.237, 0.0), (0.214, 0.0), (0.214, 0.03))], lambda t, v: (v * 0.04, t * 1.4), c, False)
        for j in range(5):                                              # la testa, de cinco tablas
            x0, x1 = -0.214 + 0.428 * j / 5, -0.214 + 0.428 * (j + 1) / 5
            al = lambda q: math.sqrt(max(0.0, 0.228 ** 2 - q * q))
            pts = [(x0, -al(x0)), ((x0 + x1) / 2, -al((x0 + x1) / 2)), (x1, -al(x1)), (x1, al(x1)), ((x0 + x1) / 2, al((x0 + x1) / 2)), (x0, al(x0))]
            pts = [q for k_, q in enumerate(pts) if k_ == 0 or math.dist(q, pts[k_ - 1]) > 1e-6]
            pts = [G.p(a * s, (h - sg * 0.03) * s, -b * s) for (a, b) in pts]
            k = r.uniform(0.8, 1.15)
            n = poly_normal(pts)
            B.poly('varnish', pts if sum(n[q] * G.V[q] for q in range(3)) * sg > 0 else pts[::-1], (c[0] * k, c[1] * k, c[2] * k, 1), 'vc', frame=F)
    for h in (0.2 * L, 0.8 * L):
        K = Frame(F.p(x, 0, z + h), F.U, F.V, F.W)
        caja(B, 'varnish', K, -0.27 * s, 0.27 * s, 0, 0.14, -0.05, 0.05, PINO)
        for sg in (-1, 1):
            caja(B, 'varnish', K, min(sg * 0.17, sg * 0.27) * s, max(sg * 0.17, sg * 0.27) * s, 0.14, 0.24, -0.05, 0.05, PINO, 'fkrlt')
    cil(B, 'steel', F, x, y - 0.15 * s, z + L - 0.03, 0.012, 0.12, LATON, 8, eje=F.W)
    cil(B, 'steel', F, x, y - 0.18 * s, z + L + 0.07, 0.009, 0.08, LATON, 8, (True, True))


def almacen(B, rng):
    F = marco((21.95, 0, Z0), SUR)
    estanteria(B, F, SUR, 1.5, 0.48, [0.12, 0.60, 1.08, 1.55, 1.98], ['garrafas', 'cartones', 'latas_b', 'madera', 'trapos'], rng)
    F = marco((23.55, 0, Z0), SUR)
    estanteria(B, F, SUR, 1.5, 0.48, [0.12, 0.60, 1.08, 1.55, 1.98], ['madera', 'trapos', 'botes_a', 'garrafas', 'cartones'], rng, (0.10, 0.22, 0.16, 0.7))
    # toneles y damajuanas
    F = marco((25.35, 0, Z0 + 0.05), SUR)
    barril(B, F, 0, 0)
    barril(B, F, 0.72, 0.02)
    col(B, F, SUR, -0.3, 1.02, 0, 0.80, 0, 0.88)
    G = marco((26.95, 0, 2.85), SUR)
    damajuana(B, G, 0.0, 0.0, 1.15)
    damajuana(B, G, 0.36, 0.10, 0.95)
    damajuana(B, G, 0.10, 0.42, 1.0, (0.42, 0.28, 0.12, 0.85))
    cbox(B, 26.72, 0, 2.6, 27.6, 0.5, 3.45, 'glass')
    # palé en medio con cajas y sacos: cobertura de medio cuerpo
    yaw = 0.12
    p = (24.0, 0, 5.55)
    PR.euro_pallet(B, marco(p, yaw), 0, 0, (1.1, 0.95, 0.8, 1))
    F = marco((p[0], 0.146, p[2]), yaw)
    for (x, y, z, w, h, d, cel, a) in ((-0.33, 0, 0.0, 0.5, 0.37, 0.70, 'carton_a', 0), (0.2, 0, 0.18, 0.5, 0.37, 0.36, 'carton_b', 0.03),
                                       (0.2, 0, -0.2, 0.5, 0.37, 0.36, 'carton_a', 0), (-0.32, 0.37, 0.1, 0.5, 0.37, 0.38, 'carton_b', 0.12), (0.16, 0.37, 0.0, 0.42, 0.30, 0.36, 'carton_a', -0.1)):
        carton(B, m3(F.p(x, y, z), yaw + a), w, h, d, cel)
    col(B, marco(p, yaw), yaw, -0.6, 0.6, 0, 0.88, -0.4, 0.4, 'wood')
    carton(B, m3((22.9, 0, 6.3), 0.5), 0.5, 0.34, 0.37, 'carton_b', tapa=False)
    cbox(B, 22.62, 0, 6.05, 23.18, 0.34, 6.55, 'wood')
    for (x, y, z, a) in ((21.5, 0, 3.55, 0.0), (21.52, 0.17, 3.58, 0.12), (21.48, 0.34, 3.5, -0.1)):
        saco(B, (x, y, z), a, 'saco_patatas', rng)
    cbox(B, 21.2, 0, 3.2, 21.8, 0.52, 3.9, 'fabric')
    # mueble tapado con una sábana
    F = marco((21.85, 0, 7.95), 0)
    N, a, b = 40, 0.68, 0.36
    P = []
    for (h, k, g) in ((0.015, 1.10, 1.0), (0.45, 1.05, 0.7), (0.90, 1.0, 0.15), (0.965, 0.975, 0.0), (0.985, 0.90, 0.0), (0.985, 0.0, 0.0)):
        fila = []
        for i in range(N + 1):
            t = 2 * math.pi * i / N
            s, c = math.sin(t), math.cos(t)
            q = (abs(s) ** 9 + abs(c) ** 9) ** (-1 / 9)
            pl = 1 + g * (0.035 * math.sin(t * 10 + 1) + 0.03 * math.sin(t * 17) + 0.05 * abs(math.sin(2 * t)) ** 8)      # tablas y picos de las esquinas
            bajo = 0.03 * g * (1 + math.sin(t * 5)) if h < 0.1 else 0.0
            fila.append(F.p(s * q * a * k * pl, h + bajo - (0.03 * math.sin(s * q * 3) if h > 0.9 else 0), c * q * b * k * (1 + (pl - 1) * 1.6)))
        P.append(fila)
    tela(B, P, (0.50, 0.47, 0.40), 3.6)
    cbox(B, 21.12, 0, 7.55, 22.58, 1.05, 8.35, 'fabric', True)
    for (x, yy, z, a, w, h, d, k) in ((23.3, 0, 8.08, 0.1, 0.55, 0.42, 0.45, 'carton_a'), (23.86, 0, 8.05, -0.1, 0.5, 0.36, 0.45, 'carton_b'), (23.36, 0.42, 8.06, -0.15, 0.46, 0.33, 0.4, 'carton_b')):
        carton(B, m3((x, yy, z), a), w, h, d, k)
    cbox(B, 23.0, 0, 7.8, 24.12, 0.42, 8.3)
    for (x, yy, z, a, k) in ((26.75, 0, 8.05, 0.04, 'carton_b'), (27.27, 0, 8.03, -0.06, 'carton_a'), (27.0, 0.40, 8.05, 0.1, 'carton_a')):
        carton(B, m3((x, yy, z), a), 0.48, 0.40, 0.55, k)
    cbox(B, 26.5, 0, 7.76, 27.55, 0.40, 8.33)
    # lo que cuelga: escalera de mano y cuerdas en el tabique, y una balda alta con más cajas
    escalera_mano(B, Frame((21.05, 1.62, 5.35), (0, 1, 0), (0, 0, -1), (-1, 0, 0)), 2.6, 0.36)
    for z in (3.2, 4.9):
        tubo(B, 'steel', cara('E', 20.96), [(-z, 1.80, 0.0), (-z, 1.78, 0.17), (-z, 1.84, 0.18)], 0.008, ACERO, 5)
    cuerda(B, Frame((20.96, 2.55, 3.0), (0, 0, -1), (0, 1, 0), (1, 0, 0)))
    cuerda(B, Frame((20.96, 2.50, 3.45), (0, 0, -1), (0, 1, 0), (1, 0, 0)), 0.10, 4, (0.05, 0.16, 0.34, 0.6))
    G = marco((22.6, 2.16, 8.44), NORTE)
    caja(B, 'varnish', G, -1.35, 1.35, 0, 0.03, 0, 0.36, PINO)
    for x in (-1.1, 0.0, 1.1):
        tubo(B, 'enamel', G, [(x, 0.0, 0.33), (x, -0.30, 0.02)], 0.011, (0.10, 0.10, 0.11, 0.7), 4)
        caja(B, 'enamel', G, x - 0.012, x + 0.012, -0.34, 0.0, 0.0, 0.012, (0.10, 0.10, 0.11, 0.7), 'frl')
    carga(B, G, -1.30, 0.10, 0.03, 0.42, 0.36, 'cartones', PAL.rng_for('casa_altillo'))
    carga(B, G, 0.16, 1.30, 0.03, 0.42, 0.36, 'madera', PAL.rng_for('casa_altillo', 2))
    # persiana del local vista por dentro: paño, guías, tambor y cerrojo
    o = cara('O', X1)
    B.quad_uv('shutter_metal', [o.p(4.5, 0.02, 0.03), o.p(7.5, 0.02, 0.03), o.p(7.5, 3.02, 0.03), o.p(4.5, 3.02, 0.03)], [(4.5, 0), (7.5, 0), (7.5, 3.0), (4.5, 3.0)], (0.75, 0.75, 0.72, 1), 'lm')
    for z in (4.44, 7.5):
        B.box_frame('enamel', o, z, z + 0.06, 0, 3.1, 0, 0.07, (0.30, 0.31, 0.32, 0.6), 'vc', faces='frl')
    B.box_frame('enamel', o, 4.40, 7.60, 3.02, 3.42, 0, 0.34, (0.36, 0.38, 0.37, 0.6), 'vc', faces='frltb')
    B.box_frame('enamel', o, 4.5, 7.5, 0.0, 0.06, 0.02, 0.06, (0.12, 0.12, 0.12, 0.9), 'vc', faces='ftb')
    tubo(B, 'steel', o, [(5.9, 0.62, 0.05), (6.1, 0.62, 0.05)], 0.012, ACERO)
    for (z, h) in ((4.95, 0.62), (7.05, 0.62)):
        tubo(B, 'steel', o, [(z - 0.2, h, 0.045), (z + 0.2, h, 0.045)], 0.011, ACERO)
        caja(B, 'steel', o, z - 0.05, z + 0.05, h - 0.03, h + 0.03, 0.03, 0.058, ACERO)
    tubo(B, 'steel', o, [(7.42, 3.05, 0.2), (7.42, 1.0, 0.2), (7.39, 1.0, 0.2), (7.39, 3.05, 0.2)], 0.006, ACERO, 4)      # cadena


def paso(B, rng):
    s = cara('S', 8.56)
    # cantarera con dos cántaros, reloj, foto del equipo y calendario
    F = marco((21.7, 0, 8.56), SUR)
    for x in (-0.42, 0.42):
        for z in (0.05, 0.36):
            caja(B, 'varnish', F, x - 0.02, x + 0.02, 0, 0.72, z - 0.02, z + 0.02, ROBLE, 'fkrl')
    for y in (0.16, 0.68):
        caja(B, 'varnish', F, -0.46, 0.46, y, y + 0.035, 0.02, 0.40, ROBLE)
    ba = (0.55, 0.33, 0.19, 0.85)
    for (x, y, k) in ((-0.22, 0.715, 1.0), (0.22, 0.715, 0.92), (0.0, 0.195, 0.85)):
        torno(B, 'flat', F, x, y, 0.21, [(0.07 * k, 0), (0.13 * k, 0.09 * k), (0.16 * k, 0.2 * k), (0.13 * k, 0.31 * k), (0.06 * k, 0.38 * k), (0.055 * k, 0.43 * k), (0.075 * k, 0.45 * k), (0.05 * k, 0.45 * k), (0.045 * k, 0.40 * k)], ba, 10)
        tubo(B, 'flat', F, [(x + 0.06 * k, y + 0.42 * k, 0.21), (x + 0.13 * k, y + 0.40 * k, 0.21), (x + 0.15 * k, y + 0.27 * k, 0.21)], 0.012 * k, ba, 5)
    col(B, F, SUR, -0.46, 0.46, 0, 1.0, 0, 0.40)
    disco(B, 'reloj', s, 20.2, 2.35, 0.03, 0.16, rug=0.12)
    B.cylinder('varnish', s.p(20.2, 2.35, 0), 0.185, 0.034, seg=20, color=(*OSCURO, 1), mode='vc', caps=(False, False), axis=s.W)
    P = [[s.p(20.2 + math.cos(-t) * r, 2.35 + math.sin(-t) * r, w) for t in [2 * math.pi * i / 20 for i in range(21)]] for (r, w) in ((0.185, 0.034), (0.158, 0.036))]
    malla(B, 'varnish', P, lambda a, t: (a, t * 0.03), OSCURO)
    cuadro(B, 'foto_equipo', s, 23.3, 1.85)
    lamina(B, 'calendario', s, 24.05, 1.7, 0.008, rug=0.6)
    # banco corrido con cesto de esparto y botas
    F = marco((20.15, 0, 8.56), SUR)
    caja(B, 'varnish', F, -0.62, 0.62, 0.42, 0.455, 0.02, 0.36, PINO)
    for x in (-0.52, 0.52):
        caja(B, 'varnish', F, x - 0.025, x + 0.025, 0, 0.42, 0.05, 0.33, PINO, 'fkrl')
    col(B, F, SUR, -0.62, 0.62, 0, 0.455, 0, 0.36)
    torno(B, 'flat', F, 0.3, 0.455, 0.19, [(0.12, 0), (0.16, 0.10), (0.165, 0.20), (0.155, 0.20), (0.11, 0.03), (0, 0.03)], (0.45, 0.35, 0.17, 0.95), 10)
    tubo(B, 'flat', F, [(0.14, 0.64, 0.19), (0.18, 0.82, 0.19), (0.3, 0.88, 0.19), (0.42, 0.82, 0.19), (0.46, 0.64, 0.19)], 0.010, (0.40, 0.30, 0.14, 0.95), 5)
    for x in (-0.42, -0.31):
        blando(B, 'flat', marco(F.p(x, 0, 0.30), 0.05), 0.09, 0.07, 0.27, 0.03, (0.04, 0.09, 0.05, 0.4), 1)
        cil(B, 'flat', F, x, 0.05, 0.22, 0.045, 0.30, (0.04, 0.09, 0.05, 0.4), 10, (False, False), 0.055, inner=True)
    # alacena bajo la escalera (puertecilla cerrada), bombonas, escoba y fregona
    n = cara('N', 13.0)
    a, b, h = -22.75, -21.95, 1.85
    for (p, q, r, t) in ((a - 0.07, a, 0, h + 0.07), (b, b + 0.07, 0, h + 0.07), (a, b, h, h + 0.07)):
        listones(B, 'varnish', n, p, q, r, t, 0, 0.03, (*ROBLE, 1), 'vc', faces='frlt')
    listones(B, 'varnish', n, a, b, 0.01, h, 0, 0.006, (0.3, 0.19, 0.1, 1), 'vc', faces='f')
    G = Frame((0, 0, 13.0), n.U, n.V, n.W)
    for (r, t) in ((0.02, 0.85), (0.87, h - 0.01)):
        hoja_panel(B, G, a + 0.005, b - 0.005, r, t, 0.006, ROBLE, m=0.08, res=0.018)
    cil(B, 'steel', G, a + 0.05, 0.95, 0.024, 0.02, 0.03, LATON, 10, eje=G.W)
    for (x, z, a) in ((20.95, 12.78, 0.3), (21.30, 12.74, 1.4)):
        bombona(B, (x, 0, z), a)
    tubo(B, 'varnish', n, [(-20.45, 0.12, 0.16), (-20.38, 1.42, 0.03)], 0.011, PINO, 6)
    blando(B, 'flat', marco((20.46, 0, 12.83), 0.1), 0.28, 0.14, 0.05, 0.02, (0.42, 0.30, 0.12, 0.95), 1)
    tubo(B, 'flat', n, [(-20.10, 0.14, 0.15), (-20.12, 1.36, 0.03)], 0.011, (0.1, 0.25, 0.5, 0.4), 6)
    cil(B, 'flat', marco((20.1, 0, 12.8)), 0, 0, 0, 0.11, 0.26, (0.05, 0.2, 0.45, 0.35), 14, (True, False), 0.14, inner=True)
    cuadro(B, 'cuadro_huerta', n, -21.9, 2.55)
    # silla con una chaqueta echada, y la aspidistra del rincón
    silla(B, marco((19.38, 0, 11.75), ESTE), ESTE)
    echada(B, marco((19.38, 0, 11.75), ESTE), (0.25, 0.28, 0.2), 'paso', 0.23, 0.42, 0.38)
    e = cara('E', 19.06)
    cuadro(B, 'cuadro_retrato', e, -11.95, 1.95)
    # zapatero estrecho y cuadro frente a la puerta de la avenida
    F = marco((24.45, 0, 11.44), NORTE)
    aparador(B, F, NORTE, 1.05, 0.80, 0.30, ROBLE)
    torno(B, 'flat', F, 0.32, 0.80, 0.16, [(0.05, 0), (0.076, 0.03), (0.09, 0.075), (0.086, 0.13), (0.06, 0.18), (0.046, 0.205), (0.06, 0.24)], (0.75, 0.74, 0.68, 0.12), 18)
    G = marco(F.p(-0.22, 0.80, 0.15), NORTE + 0.1)
    blando(B, 'varnish', G, 0.38, 0.21, 0.16, 0.02, NOGAL, 1)
    lamina(B, 'radio', G, 0, 0.105, 0.082, rug=0.4)
    cuadro(B, 'cuadro_bodegon', cara('N', 11.44), -24.45, 1.85)


def lavadero(B, rng):
    n = cara('N', Z1)
    # pila de lavar de granito artificial, con su tabla y el grifo
    F = marco((24.25, 0, Z1), NORTE)
    c = (0.95, 0.95, 0.95, 1)
    w, h, d = 1.1, 0.86, 0.62
    for (x0, x1, y0, y1, z0, z1, f) in ((-w / 2, w / 2, 0.50, h, d - 0.06, d, 'fkrltb'), (-w / 2, w / 2, 0.50, h, 0, 0.06, 'ftb'), (-w / 2, -w / 2 + 0.06, 0.50, h, 0.06, d - 0.06, 'rltb'),
                                        (w / 2 - 0.06, w / 2, 0.50, h, 0.06, d - 0.06, 'rltb'), (-0.02, 0.04, 0.50, h - 0.03, 0.06, d - 0.06, 'rltb'),
                                        (-w / 2, -w / 2 + 0.12, 0, 0.50, 0.04, d - 0.06, 'frl'), (w / 2 - 0.12, w / 2, 0, 0.50, 0.04, d - 0.06, 'frl'), (-w / 2 + 0.06, w / 2 - 0.06, 0.50, 0.56, 0.06, d - 0.06, 'tb')):
        caja(B, 'concrete', F, x0, x1, y0, y1, z0, z1, c, f)
    for i in range(9):                                                  # tabla de lavar: ondas inclinadas
        t = i / 9
        z, y = 0.08 + t * 0.44, 0.84 - (1 - t) * 0.0 - t * 0.16
        cil(B, 'concrete', F, -w / 2 + 0.06, y, z, 0.026, 0.46, c, 6, (False, False), eje=F.U)
    caja(B, 'flat', F, 0.05, w / 2 - 0.06, 0.70, 0.702, 0.06, d - 0.06, (0.10, 0.16, 0.17, 0.05), 't')          # agua
    tubo(B, 'steel', F, [(0.27, 1.12, 0), (0.27, 1.12, 0.13), (0.27, 1.05, 0.15)], 0.012, LATON, 7)
    cil(B, 'steel', F, 0.27, 1.12, 0.06, 0.006, 0.05, LATON, 6)
    tubo(B, 'steel', F, [(0.23, 1.175, 0.06), (0.31, 1.175, 0.06)], 0.007, LATON)
    blando(B, 'flat', marco(F.p(-0.42, 0.862, 0.03), NORTE + 0.2), 0.08, 0.035, 0.05, 0.012, (0.35, 0.40, 0.15, 0.5), 1)     # jabón
    col(B, F, NORTE, -w / 2, w / 2, 0, h, 0, d, 'concrete')
    # lavadora
    F = marco((25.22, 0, Z1), NORTE)
    blando(B, 'flat', Frame(F.p(0, 0.012, 0.31), F.U, F.V, F.W), 0.60, 0.84, 0.56, 0.018, (0.78, 0.78, 0.75, 0.25), 1)
    lamina(B, 'lavadora', F, 0, 0.434, 0.5925, 0.575, 0.80, rug=0.2)
    a = [(math.cos(2 * math.pi * i / 20) * 0.165, 0.42 + math.sin(2 * math.pi * i / 20) * 0.165, 0.6) for i in range(21)]
    tubo(B, 'steel', F, a, 0.014, CROMO, 6)
    col(B, F, NORTE, -0.3, 0.3, 0, 0.855, 0, 0.60, 'metal')
    torno(B, 'flat', F, -0.15, 0.852, 0.25, [(0.06, 0), (0.062, 0.18), (0.03, 0.22), (0.03, 0.25)], (0.08, 0.25, 0.6, 0.25), 10)
    cil(B, 'flat', F, 0.10, 0.852, 0.24, 0.085, 0.19, (0.74, 0.72, 0.66, 0.6), 18)            # tambor de detergente, con su asa
    cil(B, 'flat', F, 0.10, 0.905, 0.24, 0.0862, 0.09, (0.06, 0.20, 0.45, 0.55), 18, (False, False))
    cil(B, 'flat', F, 0.10, 1.030, 0.24, 0.089, 0.022, (0.06, 0.20, 0.45, 0.45), 18)
    tubo(B, 'steel', F, [(0.012, 1.01, 0.24), (0.03, 1.10, 0.24), (0.10, 1.135, 0.24), (0.17, 1.10, 0.24), (0.188, 1.01, 0.24)], 0.0035, ACERO, 4)
    # termo eléctrico, con sus latiguillos, y balda con productos
    T = marco((26.35, 1.50, Z1), NORTE)
    blando(B, 'flat', Frame(T.p(0, 0, 0.21), T.U, T.V, T.W), 0.44, 0.74, 0.40, 0.05, (0.76, 0.75, 0.71, 0.35), 2, 0.01)
    caja(B, 'flat', T, -0.13, 0.13, 0.05, 0.13, 0.40, 0.418, (0.10, 0.10, 0.11, 0.45), 'frltb')
    cil(B, 'flat', T, 0.07, 0.09, 0.418, 0.022, 0.014, (0.62, 0.61, 0.58, 0.4), 12, eje=T.W)
    cil(B, 'flat', T, -0.08, 0.09, 0.418, 0.008, 0.003, (0.55, 0.05, 0.02, 0.3), 8, eje=T.W)
    for x in (-0.08, 0.08):
        tubo(B, 'steel', T, [(x, 0.02, 0.16), (x, -0.12, 0.16), (x, -0.20, 0.12), (x, -0.23, 0.0)], 0.008, (0.62, 0.36, 0.24, 0.35) if x < 0 else (0.62, 0.62, 0.62, 0.35), 6)
        cil(B, 'steel', T, x, -0.23, 0.0, 0.026, 0.006, CROMO, 12, eje=T.W)
    lamina(B, 'enchufe', n, -26.75, 1.25, 0.012, rug=0.3)
    F = marco((24.6, 1.72, Z1), NORTE)
    caja(B, 'varnish', F, -0.85, 0.75, 0, 0.025, 0, 0.24, PINO)
    carga(B, F, -0.80, 0.0, 0.025, 0.3, 0.24, 'botes_a', rng)
    # cuerda con ropa menuda sobre la pila, y tendedero plegable junto a la pared
    y = 2.42
    B.tube('flat', [(23.5, y, 14.05), (25.5, y - 0.05, 14.05), (27.6, y, 14.05)], 0.004, seg=4, color=(0.7, 0.7, 0.66, 0.8), mode='vc')
    fr = Frame((0, y - 0.045, 14.05), (-1, 0, 0), (0, 1, 0), (0, 0, -1))
    x = 23.75
    for i, (w, h, c, f) in enumerate(((0.45, 0.62, (0.85, 0.84, 0.8), 7), (0.32, 0.40, (0.35, 0.5, 0.62), 7), (0.42, 0.55, (0.92, 0.9, 0.85), 5), (0.36, 0.46, (0.6, 0.25, 0.22), 7))):
        pano(B, fr, -x - w, -x, -h, 0.004, c, i, f)
        for xx in (x + 0.04, x + w - 0.04):
            B.box('varnish', (xx - 0.006, y - 0.09, 14.035), (xx + 0.006, y - 0.02, 14.065), (*PINO, 1), 'vc')
        x += w + 0.12
    F = marco((27.18, 0, 13.35), ESTE)
    ab = (0.75, 0.75, 0.73, 0.3)
    for s_ in (-0.62, 0.62):
        tubo(B, 'enamel', F, [(s_, 0, -0.27), (s_, 0.98, 0.25)], 0.009, ab)
        tubo(B, 'enamel', F, [(s_, 0, 0.27), (s_, 0.98, -0.25)], 0.009, ab)
    for i in range(8):
        zz = -0.27 + i * 0.54 / 7
        tubo(B, 'enamel', F, [(-0.62, 0.98, zz), (0.62, 0.98, zz)], 0.004, ab, 4)
    for (z, u0, u1, h, c, k) in ((-0.27, -0.55, 0.15, 0.62, (0.80, 0.78, 0.72), 11), (0.04, -0.3, 0.5, 0.55, (0.28, 0.38, 0.48), 12), (0.27, -0.58, -0.08, 0.6, (0.88, 0.86, 0.82), 13), (0.27, 0.05, 0.55, 0.45, (0.65, 0.5, 0.3), 14)):
        pano(B, Frame(F.p(0, 0.985, z), F.U, F.V, F.W), u0, u1, -h, 0.0, c, k)
        z2 = z + (0.077 if z < -0.2 else -0.077)
        pano(B, Frame(F.p(0, 0.985, z2), F.U, F.V, F.W), u0, u1, -h * 0.8, 0.0, c, k + 20)
        tela(B, [[F.p(u0 + (u1 - u0) * i / 3, 0.987, q) for i in range(4)] for q in (max(z, z2), min(z, z2))], c, u1 - u0)
    col(B, F, ESTE, -0.64, 0.64, 0, 0.99, -0.29, 0.29, 'fabric')
    # cesto de la ropa y sumidero
    K = marco((23.95, 0, 13.35))
    torno(B, 'flat', K, 0, 0, 0, [(0.17, 0), (0.22, 0.28), (0.235, 0.29), (0.225, 0.30), (0.21, 0.28)], (0.46, 0.31, 0.15, 0.9), 18)
    manta(B, (23.95, 0.20, 13.35), 0.6, 0.40, 0.38, (0.62, 0.60, 0.66), 'cesto', 0.16)
    B.box('steel', (25.55, 0.002, 12.9), (25.71, 0.006, 13.06), ACERO, 'vc', faces='t')


# ================================================================================================ cuartos: primer piso
def dormitorio(B, rng):
    y = H1
    s = cara('S', Z0)
    cx = 17.55
    F = marco((cx, y, Z0 + 0.02), SUR)
    c = NOGAL
    for (z, h) in ((0.0, 1.05), (1.98, 0.55)):                       # cabecero y piecero
        for x in (-0.72, 0.72):
            caja(B, 'varnish', F, x - 0.035, x + 0.035, 0, h, z, z + 0.07, c, 'fkrlt')
            torno(B, 'varnish', F, x, h, z + 0.035, [(0.02, 0), (0.035, 0.03), (0.025, 0.06), (0, 0.07)], c, 8)
        caja(B, 'varnish', F, -0.69, 0.69, 0.30, h - 0.10, z + 0.02, z + 0.05, c)
        caja(B, 'varnish', F, -0.69, 0.69, h - 0.12, h - 0.05, z + 0.01, z + 0.06, c)
    for x in (-0.70, 0.67):
        caja(B, 'varnish', F, x, x + 0.03, 0.24, 0.38, 0.07, 1.98, c)
    blando(B, 'fabric', Frame(F.p(0, 0.32, 1.03), F.U, F.V, F.W), 1.36, 0.22, 1.90, 0.05, (0.80, 0.78, 0.74), 2, 0.01)
    col(B, F, SUR, -0.75, 0.75, 0, 0.60, 0, 2.06, 'fabric', True)
    col(B, F, SUR, -0.75, 0.75, 0.6, 1.05, 0, 0.09)
    top = 0.545
    # sábana arrugada, colcha echada hacia un lado hasta el suelo y dos almohadas
    def ondas(seed):
        r = PAL.rng_for('casa_cama', seed)
        return [(r.uniform(3, 9), r.uniform(3, 9), r.uniform(0, 6)) for _ in range(4)]

    def bulto(fs, x, z, alto):
        return alto * max(0.05, 0.45 + sum(math.sin(a * x + b * z + f) for (a, b, f) in fs) / 4)

    def pliegue(P0, nx, nz, x0, x1, z0, z1, alto, seed, celda=None, c=(1, 1, 1), sobre=None):
        fs = ondas(seed)
        P = []
        for j in range(nz + 1):
            z = z1 + (z0 - z1) * j / nz
            fila = []
            for i in range(nx + 1):
                x = x0 + (x1 - x0) * i / nx
                yy = top + bulto(fs, x, z, alto) + (bulto(ondas(sobre[0]), x, z, sobre[1]) + 0.014 if sobre else 0.0)
                xx = x
                if abs(x) > 0.69:                                          # cae por el costado
                    e = abs(x) - 0.69
                    xx = math.copysign(0.775 + 0.028 * (1 + math.sin(z * 14 + fs[0][2])) * min(1, e * 3), x)
                    yy = max(0.015, top - e)
                if z > 2.02:
                    yy = min(yy, max(0.30, top + 0.04 - (z - 2.02)))
                fila.append(F.p(xx, yy, z))
            P.append(fila)
        if celda:
            malla(B, 'estancias', P, uv_celda(celda), (*c, 0.95))
        else:
            tela(B, P, c, 1.4)
    pliegue(None, 12, 10, -0.70, 0.70, 0.10, 1.95, 0.045, 'sabana', c=(0.86, 0.85, 0.82))
    pliegue(None, 18, 12, -0.30, 1.20, 0.95, 1.96, 0.045, 'colcha', 'colcha', sobre=('sabana', 0.045))
    almohada(B, m3(F.p(-0.34, top + 0.10, 0.30), 0.12, -math.pi / 2 + 0.25), 0.62, 0.38, 0.17, (0.88, 0.87, 0.84))
    almohada(B, m3(F.p(0.36, top + 0.09, 0.36), -0.3, -math.pi / 2 + 0.1), 0.62, 0.38, 0.16, (0.84, 0.83, 0.80))
    # maleta a medio hacer sobre la cama y ropa tirada
    maleta(B, F.p(-0.30, top + 0.035, 1.55), 0.35, (0.24, 0.11, 0.05), abierta=True)
    ropa_suelo(B, (16.35, y, 5.35), 0.7, (0.32, 0.36, 0.46), 'ropa1')
    ropa_suelo(B, (18.9, y, 5.0), 2.0, (0.62, 0.30, 0.24), 'ropa2', 0.42, 0.52)
    blando(B, 'flat', marco((16.55, y, 4.15), 0.5), 0.09, 0.08, 0.26, 0.035, (0.05, 0.03, 0.025, 0.4), 1)
    alfombra(B, 'alfombra_b', 17.75, y, 5.28, OESTE, 0.9)
    cuadro(B, 'cuadro_marina', s, cx, y + 1.62)
    # mesillas
    for (x, k) in ((16.50, 0), (18.60, 1)):
        G = marco((x, y, Z0), SUR)
        mueble(B, G, 0.42, 0.55, 0.34, NOGAL, patas=0.12)
        caja(B, 'varnish', G, -0.23, 0.23, 0.55, 0.575, 0, 0.37, NOGAL)
        hoja_panel(B, G, -0.19, 0.19, 0.42, 0.54, 0.34, NOGAL, m=0.018, tirador=(0, 0.48))
        hoja_panel(B, G, -0.19, 0.19, 0.14, 0.40, 0.34, NOGAL, m=0.05, tirador=(0.15 - 0.3 * k, 0.28))
        col(B, G, SUR, -0.23, 0.23, 0, 0.58, 0, 0.37)
        if k:                                                           # lámpara
            torno(B, 'flat', G, 0, 0.575, 0.17, [(0.07, 0), (0.075, 0.015), (0.03, 0.04), (0.05, 0.12), (0.02, 0.22), (0.012, 0.24)], (0.10, 0.22, 0.28, 0.15), 11)
            pantalla(B, G, 0, 0.80, 0.17, 0.15, 0.17, 0.09, (0.86, 0.78, 0.62), 12)
        else:
            portafotos(B, m3(G.p(-0.08, 0.575, 0.14), 0.3, -0.2), 'foto_boda')
            vajilla(B, G, 0.10, 0.575, 0.22, rng, 'vaso')
    # armario ropero con una hoja abierta y las perchas a la vista
    G = marco((15.15, y, Z0), SUR)
    w, h, d, c = 1.32, 2.05, 0.55, NOGAL
    for (a, b, p, q, r, t, f) in ((-w / 2, -w / 2 + 0.03, 0.08, h, 0, d, 'frl'), (w / 2 - 0.03, w / 2, 0.08, h, 0, d, 'frl'), (-w / 2, w / 2, 0.05, 0.14, 0, d, 'ftrl'), (-0.015, 0.015, 0.14, h, 0, d, 'frl')):
        caja(B, 'varnish', G, a, b, p, q, r, t, c, f)
    caja(B, 'varnish', G, -w / 2 - 0.03, w / 2 + 0.03, h, h + 0.09, 0, d + 0.04, c, 'frltb')
    caja(B, 'varnish', G, -w / 2, w / 2, 0.1, h, 0, 0.01, (c[0] * 0.5, c[1] * 0.5, c[2] * 0.5), 'f')
    hoja_panel(B, G, 0.012, w / 2 - 0.005, 0.15, h - 0.01, d, c, m=0.09, res=0.02, tirador=(0.05, 1.05), fondo=True)
    t = math.radians(78)
    K = Frame(G.p(-w / 2 + 0.01, 0, d), v_add(v_mul(G.U, math.cos(t)), v_mul(G.W, math.sin(t))), (0, 1, 0))
    hoja_panel(B, K, 0.0, w / 2 - 0.02, 0.15, h - 0.01, 0.0, c, m=0.09, res=0.02, fondo=True)
    L = Frame(K.O, v_mul(K.U, -1), K.V, v_mul(K.W, -1))
    caja(B, 'varnish', L, -w / 2 + 0.02, 0.0, 0.15, h - 0.01, 0.0, 0.002, c, 'frlt')
    tubo(B, 'steel', G, [(-w / 2 + 0.03, 1.82, 0.28), (0, 1.82, 0.28)], 0.011, LATON, 6)
    for i, (x, k, hh) in enumerate(((-0.52, (0.14, 0.15, 0.2), 0.95), (-0.40, (0.6, 0.58, 0.52), 0.72), (-0.30, (0.35, 0.12, 0.12), 1.05), (-0.13, (0.2, 0.26, 0.2), 0.8))):
        prenda(B, m3(G.p(x, 1.80, 0.28), ESTE), 0.42, hh, k, 'vestido', 30 + i)
    col(B, G, SUR, -w / 2, w / 2, 0, h, 0, d)
    # cómoda con espejo, peine, joyero y un cajón a medio cerrar
    F = marco((20.34, y, 3.45), OESTE)
    c = ROBLE
    mueble(B, F, 1.10, 0.84, 0.45, c, patas=0.08)
    caja(B, 'varnish', F, -0.57, 0.57, 0.84, 0.87, 0, 0.48, c)
    for i in range(3):
        a = 0.10 + i * 0.245
        f = 0.13 if i == 1 else 0.0
        if f:
            caja(B, 'varnish', F, -0.52, 0.52, a + 0.02, a + 0.21, 0.45, 0.45 + f, c, 'rlb')
            blando(B, 'fabric', marco(F.p(-0.15, a + 0.10, 0.51), OESTE), 0.6, 0.12, 0.10, 0.04, (0.72, 0.70, 0.75), 1)
        for x0 in (-0.535, 0.005):
            hoja_panel(B, F, x0 if not f else -0.535, 0.535 if f else x0 + 0.53, a, a + 0.235, 0.45 + f, c, m=0.022, tirador=(x0 + 0.265, a + 0.12))
            if f:
                break
    for (p, q, r, t) in ((-0.42, 0.42, 0.92, 0.97), (-0.42, 0.42, 1.60, 1.65), (-0.42, -0.37, 0.92, 1.65), (0.37, 0.42, 0.92, 1.65)):
        caja(B, 'varnish', F, p, q, r, t, 0.03, 0.065, c)
    B.quad_uv('steel', [F.p(-0.37, 0.97, 0.05), F.p(0.37, 0.97, 0.05), F.p(0.37, 1.60, 0.05), F.p(-0.37, 1.60, 0.05)], [(0, 0), (0.74, 0), (0.74, 0.63), (0, 0.63)], (0.82, 0.84, 0.84, 0.03), 'vc')
    disco(B, 'tapete', Frame(F.p(0, 0.875, 0.24), F.U, v_mul(F.W, -1), F.V), 0, 0, 0.0, 0.2, rug=0.95, seg=16)
    portafotos(B, m3(F.p(0.40, 0.87, 0.20), OESTE + 0.3, -0.2), 'foto_comunion', 1.0)
    caja(B, 'varnish', marco(F.p(-0.36, 0.87, 0.24), OESTE + 0.2), -0.1, 0.1, 0, 0.08, -0.06, 0.06, OSCURO)
    torno(B, 'flat', F, -0.05, 0.876, 0.22, [(0.02, 0), (0.028, 0.05), (0.01, 0.075), (0.014, 0.09)], (0.5, 0.3, 0.1, 0.06), 10)
    col(B, F, OESTE, -0.57, 0.57, 0, 0.87, 0, 0.48)
    # silla con ropa, y las cortinas
    silla(B, marco((18.95, y, 6.22), NORTE + 0.15), NORTE + 0.15)
    echada(B, marco((18.95, y, 6.22), NORTE + 0.15), (0.70, 0.68, 0.62), 'dorm')
    cortina(B, 'E', X0, 4.16, 5.44, y + 0.06, y + 2.48, (0.72, 0.76, 0.80), 'dorm')
    cuadro(B, 'foto_abuelos', cara('N', 6.54), -17.3, y + 1.6, ancho=0.32, alto=0.40)


def cocina(B, rng):
    y = H1
    F = marco((0, y, Z0), SUR)                                           # x del mundo
    c = (0.44, 0.54, 0.42, 0.35)
    en = (0.62, 0.60, 0.55, 0.18)
    G = marco((20.86, y, Z0), SUR)
    bl = (0.80, 0.79, 0.73, 0.18)
    blando(B, 'flat', Frame(G.p(0, 0.05, 0.30), G.U, G.V, G.W), 0.60, 1.55, 0.56, 0.05, bl, 2)
    blando(B, 'flat', Frame(G.p(0, 0.09, 0.595), G.U, G.V, G.W), 0.59, 1.02, 0.05, 0.022, bl, 2)
    blando(B, 'flat', Frame(G.p(0, 1.125, 0.595), G.U, G.V, G.W), 0.59, 0.46, 0.05, 0.022, bl, 2)
    for (a, b) in ((0.78, 1.02), (1.17, 1.35)):
        tubo(B, 'steel', G, [(0.23, a, 0.62), (0.23, a, 0.665), (0.23, b, 0.665), (0.23, b, 0.62)], 0.011, CROMO, 6)
    papel_nevera = Frame(G.p(-0.08, 1.35, 0.6215), G.U, G.V, G.W)
    lamina(B, 'aviso_precios', papel_nevera, 0, 0, 0.001, 0.14, 0.19, rug=0.8)
    col(B, G, SUR, -0.31, 0.31, 0, 1.62, 0, 0.64, 'metal')
    # muebles bajos, encimera con el hueco del fregadero y de la cocina de butano
    for (a, b, t) in ((21.24, 21.80, 'cajones'), (21.80, 22.70, 'puertas'), (23.90, 25.30, 'puertas')):
        cocina_bajos(B, F, SUR, a, b, t, c, rng)
    caja(B, 'enamel', F, 22.70, 22.74, 0, 0.84, 0, 0.58, c, 'frl')
    caja(B, 'enamel', F, 23.86, 23.90, 0, 0.84, 0, 0.58, c, 'frl')
    for (a, b, p, q) in ((21.22, 21.92, 0, 0.62), (22.48, 23.24, 0, 0.62), (21.92, 22.48, 0, 0.12), (21.92, 22.48, 0.50, 0.62), (23.86, 25.32, 0, 0.62)):
        n, m = max(1, round((b - a) / 0.24)), 2 if q - p > 0.3 else 1
        for i in range(n):
            u, v = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            caja(B, 'flat', F, u, v, 0.84, 0.88, p, q, en, 'f' + ('l' if i == 0 and (a < 21.5 or a > 23.5) else '') + ('r' if i == n - 1 and b > 23 else ''))
            for j in range(m):
                caja(B, 'flat', F, u, v, 0.84, 0.88, p + (q - p) * j / m, p + (q - p) * (j + 1) / m, en, 't')
    st = (0.6, 0.6, 0.61, 0.25)
    for (a, b, p, q, f) in ((21.92, 22.48, 0.12, 0.125, 'f'), (21.92, 22.48, 0.495, 0.50, 'k'), (21.92, 21.925, 0.12, 0.50, 'r'), (22.475, 22.48, 0.12, 0.50, 'l')):
        caja(B, 'steel', F, a, b, 0.70, 0.882, p, q, st, f)
    caja(B, 'steel', F, 21.92, 22.48, 0.69, 0.70, 0.12, 0.50, st, 't')
    caja(B, 'steel', F, 21.89, 22.51, 0.88, 0.884, 0.09, 0.12, st, 'ft')
    caja(B, 'steel', F, 21.89, 22.51, 0.88, 0.884, 0.50, 0.53, st, 'ft')
    tubo(B, 'steel', F, [(22.2, 0.88, 0.07), (22.2, 1.12, 0.07), (22.2, 1.17, 0.13), (22.2, 1.15, 0.24), (22.2, 1.10, 0.25)], 0.011, CROMO, 7)
    for x in (22.12, 22.28):
        cil(B, 'steel', F, x, 0.88, 0.07, 0.018, 0.05, CROMO, 8)
    for (x, z) in ((22.05, 0.27), (22.12, 0.33)):
        vajilla(B, F, x, 0.70, z, rng, 'plato')
    vajilla(B, F, 22.33, 0.70, 0.30, rng, 'taza')
    # cocina de butano exenta con horno, y la bombona al lado bajo el hueco
    G = marco((23.55, y, Z0), SUR)
    bl = (0.78, 0.77, 0.72, 0.3)
    caja(B, 'enamel', G, -0.30, 0.30, 0.04, 0.84, 0.02, 0.58, bl, 'frl')
    lamina(B, 'horno', G, 0, 0.45, 0.583, 0.58, 0.60, rug=0.2)
    lamina(B, 'cocina', Frame(G.p(0, 0.845, 0.30), G.U, v_mul(G.W, -1), G.V), 0, 0, 0.0, 0.60, 0.56, rug=0.25)
    tubo(B, 'steel', G, [(-0.22, 0.70, 0.58), (-0.22, 0.70, 0.62), (0.22, 0.70, 0.62), (0.22, 0.70, 0.58)], 0.009, CROMO, 6)
    for (x, z) in ((-0.14, 0.18), (0.14, 0.18), (-0.14, 0.43), (0.14, 0.43)):
        for a in (0.0, math.pi / 2):
            K = marco(G.p(x, 0.862, z), a)
            tubo(B, 'enamel', K, [(-0.10, -0.012, 0), (-0.09, 0, 0), (0.09, 0, 0), (0.10, -0.012, 0)], 0.005, (0.03, 0.03, 0.03, 0.8), 4)
    vajilla(B, G, -0.14, 0.868, 0.43, PAL.rng_for('olla', 1), 'olla')
    vajilla(B, G, 0.14, 0.868, 0.18, rng, 'cazo')
    B.poly('enamel', [G.p(-0.32, 0.84, 0.02), G.p(0.32, 0.84, 0.02), G.p(0.32, 1.02, 0.02), G.p(-0.32, 1.02, 0.02)], bl, 'vc')
    bombona(B, (23.05, y, Z0 + 0.30), 0.3)
    tubo(B, 'flat', F, [(23.05, 0.60, 0.30), (23.08, 0.72, 0.20), (23.2, 0.74, 0.06), (23.4, 0.7, 0.03)], 0.009, (0.6, 0.22, 0.02, 0.6), 5)
    # campana y muebles altos
    P = [(23.20, 1.52, 0.50), (23.90, 1.52, 0.50), (23.90, 1.60, 0.50), (23.20, 1.60, 0.50)]
    caja(B, 'enamel', F, 23.22, 23.88, 1.50, 1.60, 0.02, 0.50, bl, 'frlb')
    malla(B, 'enamel', [[F.p(x, yy, z) for (x, z) in q] for (yy, q) in ((1.60, ((23.22, 0.02), (23.22, 0.50), (23.88, 0.50), (23.88, 0.02))), (2.05, ((23.42, 0.02), (23.42, 0.24), (23.68, 0.24), (23.68, 0.02))))], lambda a, t: (a, t), bl, False)
    caja(B, 'enamel', F, 23.42, 23.68, 2.05, TA - H1, 0.02, 0.24, bl, 'frl')
    altos = lambda a, b, f: caja(B, 'enamel', F, a, b, 1.48, 2.18, 0, 0.31, c, f)
    altos(21.24, 22.74, 'frltb')
    altos(24.10, 24.70, 'frltb')
    for (a, w, t) in ((21.24, 0.5, 0.44), (21.74, 0.5, 0.05), (22.24, 0.5, 0.44), (24.10, 0.6, 0.54)):
        hoja_panel(B, F, a + 0.005, a + w - 0.005, 1.485, 2.175, 0.31, c, 'enamel', 0.055, 0.014, (a + t, 1.56))
    a, b, k = 24.70, 25.30, (0.62, 0.60, 0.53, 0.5)                      # el último quedó abierto y a medio vaciar
    altos(b - 0.015, b, 'rlf')
    caja(B, 'enamel', F, a, b, 1.48, 1.50, 0, 0.31, c, 'ftb')
    caja(B, 'enamel', F, a, b, 2.16, 2.18, 0, 0.31, c, 'ftb')
    caja(B, 'enamel', F, a, b, 1.50, 2.16, 0, 0.004, k, 'f')
    caja(B, 'enamel', F, a, b, 1.82, 1.835, 0, 0.29, k, 'ftb')
    K = Frame(F.p(a + 0.01, 0, 0.312), v_norm(v_add(v_mul(F.U, -0.45), v_mul(F.W, 0.89))), (0, 1, 0))
    hoja_panel(B, K, 0, 0.58, 1.485, 2.175, 0, c, 'enamel', 0.055, fondo=True)
    L = Frame(K.O, v_mul(K.U, -1), K.V, v_mul(K.W, -1))
    caja(B, 'enamel', L, -0.58, 0, 1.485, 2.175, 0, 0.002, c, 'frlt')
    vajilla(B, F, 24.98, 1.50, 0.16, rng, 'pila')
    for x in (25.15, 25.22):
        vajilla(B, F, x, 1.50, 0.12 + (x - 25.15), rng, 'vaso')
    C.fila_latas(B, F, 'latas_a', 24.74, 25.10, 1.835, 0.15, PAL.rng_for('casa_latas'), 0.0)
    # repisa con botes, sartenes colgadas y una ristra de ajos
    tubo(B, 'steel', F, [(24.02, 1.36, 0.03), (25.25, 1.36, 0.03)], 0.008, ACERO)
    for i, (x, r) in enumerate(((24.2, 0.11), (24.48, 0.13), (24.80, 0.095))):
        cil(B, 'enamel', F, x, 1.02, 0.025, r, 0.03, (0.025, 0.025, 0.027, 0.7), 16, (True, True), r + 0.015, eje=F.W)
        tubo(B, 'enamel', F, [(x, 1.02 + r, 0.05), (x, 1.36, 0.04)], 0.009, (0.03, 0.03, 0.03, 0.7), 5)
    # sobre la encimera: tarros de barro, tabla con pan, botella, aceitera, platos
    for i, k in enumerate((1.0, 0.85, 0.72)):
        x = 21.36 + i * 0.17
        torno(B, 'flat', F, x, 0.88, 0.16, [(0.065 * k, 0), (0.07 * k, 0.02), (0.07 * k, 0.17 * k), (0.06 * k, 0.18 * k), (0.063 * k, 0.185 * k), (0.063 * k, 0.21 * k), (0.012, 0.22 * k), (0.012, 0.24 * k), (0, 0.245 * k)], (0.70, 0.62, 0.45, 0.2), 11)
    G = marco((24.55, y + 0.88, Z0 + 0.38), 0.15)
    caja(B, 'varnish', G, -0.2, 0.2, 0, 0.022, -0.13, 0.13, ROBLE)
    blando(B, 'flat', marco(G.p(-0.03, 0.02, 0), 0.4), 0.26, 0.085, 0.12, 0.04, (0.42, 0.22, 0.08, 0.8), 2, 0.012)
    caja(B, 'steel', marco(G.p(0.12, 0.024, 0.05), 0.9), -0.10, 0.06, 0, 0.003, -0.012, 0.012, ACERO)
    for (x, z, t) in ((25.12, 0.16, 'botella'), (25.0, 0.13, 'botella'), (24.15, 0.2, 'pila'), (25.16, 0.36, 'vaso'), (22.62, 0.2, 'botella')):
        vajilla(B, F, x, 0.88, z, rng, t)
    lamina(B, 'papel_cuadros', Frame(F.p(22.85, 0.62, 0.625), F.U, F.V, F.W), 0, 0, 0.0, 0.34, 0.44, rug=0.95)     # paño
    cbox(B, 21.22, y, Z0, 25.32, y + 0.88, Z0 + 0.62, 'metal')
    # alacena baja con platos y pucheros en la esquina, y cazuelas de barro
    G = marco((26.65, y, Z0), SUR)
    aparador(B, G, SUR, 1.35, 0.90, 0.42, (0.30, 0.19, 0.11))
    w0 = 26.0
    for yy in (1.32, 1.68):
        caja(B, 'varnish', F, w0, w0 + 1.3, yy, yy + 0.025, 0, 0.22, (0.30, 0.19, 0.11))
        caja(B, 'varnish', F, w0, w0 + 1.3, yy + 0.05, yy + 0.065, 0.20, 0.215, (0.30, 0.19, 0.11))
    for x in (w0, w0 + 1.28):
        caja(B, 'varnish', F, x, x + 0.02, 1.22, 2.0, 0, 0.22, (0.30, 0.19, 0.11))
    for i in range(4):
        K = m3(F.p(w0 + 0.19 + i * 0.29, 1.475, 0.10), 0, -0.22)
        disco(B, 'plato_a' if i % 2 else 'plato_b', K, 0, 0, 0.0, 0.125, rug=0.12)
        disco(B, 'plato_b' if i % 2 else 'plato_a', K, 0, 0.36, 0.0, 0.125, rug=0.12)
    for (x, t) in ((-0.42, 'olla'), (0.05, 'pila'), (0.38, 'olla')):
        vajilla(B, G, x, 0.90, 0.22, rng, t)
    # mesa con el desayuno a medias; una silla en el suelo
    F = marco((25.35, y, 6.13), NORTE)
    mesa(B, F, 1.15, 0.72, 0.76, (0.62, 0.60, 0.53, 0.4), 'enamel')
    u = uv_celda('hule')
    for i in range(3):
        for j in range(2):
            pts = [F.p(-0.585 + i * 0.39, 0.764, 0.37 - j * 0.37), F.p(-0.585 + (i + 1) * 0.39, 0.764, 0.37 - j * 0.37), F.p(-0.585 + (i + 1) * 0.39, 0.764, -j * 0.37), F.p(-0.585 + i * 0.39, 0.764, -j * 0.37)]
            B.quad_uv('estancias', pts, [u(0, 0), u(1, 0), u(1, 0.95), u(0, 0.95)], (1, 1, 1, 0.22), 'vc')
    col(B, F, NORTE, -0.59, 0.59, 0, 0.77, -0.36, 0.37)
    for (x, z, t) in ((-0.3, 0.12, 'plato'), (0.25, 0.05, 'plato'), (-0.12, 0.2, 'taza'), (0.42, 0.18, 'taza'), (0.05, -0.18, 'botella'), (0.10, 0.22, 'vaso')):
        vajilla(B, F, x, 0.766, z, rng, t)
    torno(B, 'flat', F, -0.1, 0.766, -0.12, [(0.05, 0), (0.12, 0.05), (0.13, 0.08), (0.125, 0.08), (0.05, 0.02), (0, 0.02)], (0.08, 0.2, 0.34, 0.15), 10)
    for (a, r_) in ((0.2, 0.055), (2.3, 0.05), (4.3, 0.05), (1.0, 0.0)):
        torno(B, 'flat', F, -0.1 + math.cos(a) * r_, 0.80 + (0.05 if r_ == 0 else 0), -0.12 + math.sin(a) * r_, [(0.0, 0), (0.026, 0.01), (0.037, 0.037), (0.026, 0.064), (0, 0.072)], (0.75, 0.25, 0.02, 0.45), 9)
    papel(B, 25.62, y + 0.766, 6.0, 2.9, 'periodico', (0, 0.5, 1, 1))
    silla(B, marco((25.05, y, 5.52), 0.12), 0.12, PINO)
    silla(B, m3((25.98, y + 0.19, 5.35), 2.4, 0.0, math.pi / 2 - 0.04), None, PINO)
    col(B, marco((25.98, y, 5.35), 2.4), 2.4, 0.0, 0.93, 0, 0.42, -0.22, 0.2)
    visillo(B, 'O', X1 + 0.13, 4.2, 5.4, y + 1.0, y + 1.62, 0)
    lamina(B, 'calendario', cara('O', X1), 6.05, y + 1.75, 0.008, rug=0.6)
    e = cara('E', 20.46)
    for i in range(7):                                                  # ristra de ajos
        a = i * 2.4
        torno(B, 'flat', marco((20.53 + 0.025 * math.cos(a), 0, 4.55 + 0.03 * math.sin(a))), 0, y + 1.78 - i * 0.06, 0, [(0.006, 0), (0.03, 0.022), (0.004, 0.065)], (0.74, 0.68, 0.58, 0.6), 7)
    B.tube('flat', [e.p(-4.55, y + 1.98, 0.02), e.p(-4.55, y + 1.36, 0.06)], 0.008, seg=5, color=(0.4, 0.33, 0.18, 0.9), mode='vc')


def salon(B, rng):
    y = H1
    s = cara('S', 6.66)
    x0 = 18.6
    F = marco((x0, y, 6.70), SUR)
    sofa(B, F, SUR)
    almohada(B, m3(F.p(-0.62, 0.66, 0.50), 0.35, -0.35), 0.44, 0.44, 0.17, (1, 1, 1), 'cojin', 7)
    almohada(B, m3(F.p(0.60, 0.65, 0.48), -0.3, -0.4, 0.15), 0.44, 0.44, 0.17, (0.95, 0.75, 0.6), 'cojin', 7)
    P = []                                                              # colcha de ganchillo echada sobre el respaldo
    for (yy, z) in ((0.70, 0.385), (0.84, 0.335), (0.885, 0.25), (0.88, 0.05), (0.72, 0.0)):
        P.append([F.p(-0.29 + 0.58 * i / 2, yy, z) for i in range(3)])
    malla(B, 'estancias', P, uv_celda('colcha', 0, 0, 0.3, 0.3), (1, 1, 1, 0.95))
    alfombra(B, 'alfombra_a', x0 + 0.1, y, 8.62, 0.0)
    G = marco((x0, y, 8.28), 0.04)                                       # mesa baja
    mesa(B, G, 0.95, 0.46, 0.42, OSCURO, pata=0.045)
    col(B, G, 0.04, -0.475, 0.475, 0, 0.42, -0.23, 0.23)
    for (i, dx, z, a, h) in ((5, -0.24, 8.29, 0.30, 0.004), (0, -0.13, 8.25, -0.22, 0.007), (14, -0.04, 8.31, 0.08, 0.010)):
        portada(B, i, m3((x0 + dx, y + 0.42, z), a, -math.pi / 2), 0.0, 0.0, h, rug=0.4)
    for (x, z, t) in ((0.3, 0.05, 'taza'), (0.36, -0.12, 'vaso')):
        vajilla(B, G, x, 0.42, z, rng, t)
    torno(B, 'flat', G, 0.12, 0.42, 0.1, [(0.05, 0), (0.075, 0.018), (0.045, 0.006), (0, 0.006)], (0.25, 0.10, 0.03, 0.08), 10)
    # lámpara de pie junto al sofá y cuadro grande encima
    K = marco((19.93, y, 6.98))
    cil(B, 'enamel', K, 0, 0, 0, 0.13, 0.025, (0.35, 0.24, 0.08, 0.4), 12)
    cil(B, 'steel', K, 0, 0.02, 0, 0.011, 1.42, LATON, 6)
    pantalla(B, K, 0, 1.30, 0, 0.21, 0.26, 0.12, (0.88, 0.76, 0.55), 14)
    cbox(B, 19.81, y, 6.86, 20.05, y + 1.5, 7.10, 'metal')
    cuadro(B, 'cuadro_huerta', s, x0, y + 1.62, moldura=0.05, color=(0.34, 0.21, 0.08, 1))
    # tele encendida sobre su mueble, con fotos, contra la escalera
    F = marco((18.85, y, F2[2]), NORTE)
    aparador(B, F, NORTE, 1.45, 0.62, 0.45, NOGAL)
    tele_encendida(B, F.p(-0.05, 0.62, 0.0), NORTE + 0.06)
    portafotos(B, m3(F.p(0.52, 0.62, 0.26), NORTE - 0.3, -0.18), 'foto_boda', 1.0)
    portafotos(B, m3(F.p(-0.58, 0.62, 0.20), NORTE + 0.3, -0.18), 'foto_comunion', 1.1)
    n = cara('N', F2[2])
    cuadro(B, 'foto_barrio', n, -18.4, y + 1.72)
    cuadro(B, 'foto_mili', n, -19.15, y + 1.68, ancho=0.2, alto=0.26)
    disco(B, 'plato_b', n, -19.55, y + 1.72, 0.02, 0.13, rug=0.12)
    # librería junto a la puerta del comedor
    F = marco((21.14, y, 7.62), OESTE)
    libreria(B, F, OESTE, 1.35, 2.05, 0.30, NOGAL, 'salon')
    for (x, k) in ((-0.35, 0.36), (0.1, 0.42)):
        carton(B, m3(F.p(x, 2.05, 0.15), OESTE + 0.1), k, 0.2, 0.26, 'carton_a')
    # radiador y cuadro entre los dos balcones
    G = marco((X0, y, 10.35), ESTE)
    bl = (0.78, 0.77, 0.71, 0.3)
    caja(B, 'enamel', G, -0.40, 0.40, 0.13, 0.69, 0.05, 0.135, bl, 'frltb')
    for i in range(10):
        x = -0.36 + i * 0.08
        caja(B, 'enamel', G, x - 0.024, x + 0.024, 0.12, 0.715, 0.045, 0.15, bl, 'frlt')
    for yy in (0.18, 0.66):
        tubo(B, 'enamel', G, [(-0.42, yy, 0.10), (0.42, yy, 0.10)], 0.018, bl, 5)
    tubo(B, 'enamel', G, [(0.42, 0.18, 0.10), (0.48, 0.18, 0.10), (0.48, 0.0, 0.10)], 0.011, bl, 5)
    col(B, G, ESTE, -0.42, 0.42, 0, 0.74, 0, 0.17, 'metal')
    cuadro(B, 'cuadro_marina', cara('E', X0), -10.35, y + 1.6, moldura=0.045)
    cortina(B, 'E', X0, 7.86, 9.14, y + 0.03, y + 2.48, (0.62, 0.40, 0.24), 'salon')
    lampara_techo(B, (x0, TA, 8.9), 0.62)


def tele_encendida(B, p, yaw):
    """La tele del kit (o la propia), encendida y sin emisión: la carta de ajuste, en polígonos emisivos tenues sobre el cristal."""
    F = marco(p, yaw)
    if not kit(B, 'tv_old_01', F.p(0, 0, 0.24), yaw):
        tele(B, marco(F.p(0, 0, 0.30), yaw))
        return
    f = Frame(F.p(-0.0655, 0.259, 0.4585), F.U, F.V, F.W)

    def q(x0, y0, x1, y1, c, w=0.0, g=1.0):
        B.quad_uv('emit', [f.p(x * 0.180, y * 0.134, w) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], [(0, 0), (1, 0), (1, 1), (0, 1)], (*c, 0.013 * g), 'nb')
    barras = [(0.70, 0.70, 0.68), (0.62, 0.56, 0.08), (0.08, 0.52, 0.55), (0.08, 0.48, 0.10), (0.52, 0.08, 0.46), (0.52, 0.06, 0.05), (0.06, 0.08, 0.50)]
    for i, c in enumerate(barras):
        a, b = -1 + 2 * i / 7, -1 + 2 * (i + 1) / 7
        q(a, -0.22, b, 1, c)
        q(a, -0.40, b, -0.22, barras[6 - i] if i % 2 == 0 else (0.03, 0.03, 0.035))
    for i in range(6):                                                  # escala de grises
        g = (0.02, 0.10, 0.22, 0.38, 0.56, 0.75)[i]
        q(-1 + i / 3, -1, -1 + (i + 1) / 3, -0.40, (g, g, g * 1.03))
    q(-0.46, -0.86, 0.46, -0.56, (0.02, 0.02, 0.025), 0.0006)               # rótulo del canal, borroso
    r, x = PAL.rng_for('casa_tele'), -0.40
    while x < 0.36:
        w = r.uniform(0.04, 0.09)
        q(x, -0.76, x + w, -0.66, (0.60, 0.60, 0.58), 0.0011)
        x += w + 0.025


def bombona(B, p, yaw=0.0):
    """Bombona de butano: la del kit; si falta, la de siempre (cuerpo soldado, aro de protección y grifo)."""
    F = marco(p, yaw)
    col(B, F, yaw, -0.13, 0.13, 0, 0.60, -0.13, 0.13, 'metal')
    if kit(B, 'butane_bottle_01', p, yaw):
        return
    c = (0.62, 0.19, 0.018, 0.75)
    torno(B, 'enamel', F, 0, 0, 0, [(0.12, 0), (0.12, 0.03), (0.15, 0.05), (0.15, 0.24), (0.153, 0.25), (0.15, 0.26), (0.15, 0.42), (0.125, 0.475), (0.05, 0.505), (0, 0.51)], c, 11)
    P = [[F.p(math.sin(a) * r, y, math.cos(a) * r) for a in [0.75 + (2 * math.pi - 1.5) * i / 9 for i in range(10)]] for (r, y) in ((0.10, 0.47), (0.105, 0.60))]
    malla(B, 'enamel', P, lambda a, t: (a * 0.5, t * 0.13), c)
    malla(B, 'enamel', [q[::-1] for q in P], lambda a, t: (a * 0.5, t * 0.13), c)
    cil(B, 'steel', F, 0, 0.50, 0, 0.028, 0.07, LATON, 8)


def lampara_techo(B, p, cae, brazos=5):
    """Lámpara de latón de cinco brazos con tulipas y sus bombillas encendidas (la luz es ARANA)."""
    F = marco((p[0], p[1] - cae, p[2]))
    B.tube('steel', [F.p(0, 0.08, 0), F.p(0, cae, 0)], 0.006, seg=5, color=LATON, mode='vc')
    torno(B, 'steel', F, 0, -0.06, 0, [(0, 0), (0.02, 0.015), (0.045, 0.06), (0.025, 0.11), (0.012, 0.16)], LATON, 8)
    torno(B, 'steel', F, 0, cae - 0.03, 0, [(0.012, 0), (0.05, 0.028)], LATON, 10)
    for i in range(brazos):
        a = 2 * math.pi * i / brazos
        c, s = math.cos(a), math.sin(a)
        tubo(B, 'steel', F, [(c * r, h, s * r) for (r, h) in ((0.03, 0.0), (0.12, -0.06), (0.22, -0.04), (0.27, 0.04))], 0.007, LATON, 4)
        torno(B, 'flat', F, c * 0.27, 0.04, s * 0.27, [(0.02, 0), (0.055, 0.04), (0.075, 0.11), (0.055, 0.05), (0, 0.045)], (0.82, 0.76, 0.64, 0.2), 9)
        B.cylinder('emit', F.p(c * 0.27, 0.09, s * 0.27), 0.022, 0.075, seg=6, color=(*PR.WARM, 0.7), mode='nb', caps=(False, True), radius_top=0.012)


def rincon_tirador(B, rng):
    """El puesto: mesa volcada frente al balcón del salón (el que tiene la persiana subida), manta, cojín, mochila y casquillos.
    En el rincón de al lado, a oscuras, durmió y comió."""
    y, zc = H1, 8.64
    G = Frame((15.86, y, zc), (0, 0, 1), (0, 1, 0), (-1, 0, 0))           # u = z, w hacia la calle
    c = (0.24, 0.13, 0.065)
    caja(B, 'varnish', G, -0.56, 0.56, 0.0, 0.78, -0.015, 0.015, c)
    for u in (-0.50, 0.44):
        for v in (0.05, 0.67):
            caja(B, 'varnish', G, u, u + 0.06, v, v + 0.06, -0.70, -0.015, c)
    for v in (0.07, 0.70):
        caja(B, 'varnish', G, -0.44, 0.44, v, v + 0.02, -0.12, -0.015, c)
    for u in (-0.48, 0.47):
        caja(B, 'varnish', G, u, u + 0.02, 0.11, 0.67, -0.12, -0.015, c)
    cbox(B, 15.84, y, zc - 0.56, 15.98, y + 0.78, zc + 0.56, 'wood')
    for z in (zc - 0.47, zc + 0.47):
        cbox(B, 15.98, y, z - 0.03, 16.56, y + 0.73, z + 0.03, 'wood')
    # una manta doblada sobre el canto, para apoyar
    P = []
    for (v, w, f) in ((0.42, 0.035, 1), (0.62, 0.030, 0.6), (0.79, 0.030, 0.2), (0.81, 0.0, 0), (0.79, -0.030, 0.2), (0.55, -0.032, 0.8), (0.34, -0.04, 1)):
        P.append([G.p(-0.34 + 0.62 * i / 7, v + 0.012 * f * math.sin(i * 1.7), w + math.copysign(0.012, w) * f * math.sin(i * 1.3 + v * 9)) for i in range(8)])
    tela(B, P[::-1], (0.24, 0.25, 0.17), 0.7)
    manta(B, (16.42, y, zc + 0.02), 0.12, 1.15, 0.80, (0.26, 0.27, 0.19), 'puesto', 0.05)
    almohada(B, m3((16.98, y + 0.10, zc - 0.12), 0.9, -math.pi / 2 + 0.12), 0.44, 0.44, 0.17, (1, 1, 1), 'cojin', 7)
    mochila(B, (16.42, y, 9.62), 2.5)
    cbox(B, 16.18, y, 9.40, 16.66, y + 0.5, 9.84, 'fabric', True)
    # casquillos: saltan a la derecha del tirador y ruedan por la baldosa
    r = PAL.rng_for('casa_casquillos')
    for i in range(30):
        x, z = (r.gauss(16.55, 0.28), r.gauss(7.72, 0.17)) if i < 23 else (r.uniform(14.7, 15.7), r.uniform(7.9, 9.3))
        a = r.uniform(0, math.pi)
        d = (math.cos(a), 0.0, math.sin(a))
        q = (min(17.3, max(14.6, x)), y + 0.0062, z)
        B.cylinder('steel', q, 0.0058, 0.034, seg=5, color=LATON, mode='vc', caps=(True, False), axis=d)
        B.cylinder('steel', v_add(q, v_mul(d, 0.034)), 0.0042, 0.011, seg=5, color=LATON, mode='vc', caps=(False, False), axis=d)
    papel(B, 16.95, y, 9.15, 2.0, 'periodico')
    # el rincón: butaca corrida contra la escalera, velador, y en el suelo la manta donde durmió
    butaca(B, marco((17.62, y, 12.0), OESTE + 0.12), OESTE + 0.12)
    manta(B, (15.35, y, 13.85), 0.06, 1.80, 0.80, (0.20, 0.17, 0.13), 'cama', 0.02)
    manta(B, (15.62, y + 0.012, 13.80), 0.22, 1.25, 0.86, (0.42, 0.22, 0.13), 'cama2', 0.13)
    almohada(B, m3((14.80, y + 0.11, 13.95), 1.5, -math.pi / 2 + 0.1), 0.58, 0.38, 0.17, (0.80, 0.78, 0.72), None, 8)
    K = marco((0, y, 0))
    for (x, z) in ((16.65, 13.75), (16.52, 13.86), (16.80, 13.62)):       # latas de conserva y dos garrafas de agua
        cil(B, 'steel', K, x, 0, z, 0.037, 0.05 if x > 16.6 else 0.11, ACERO, 10, (True, x < 16.6), inner=x > 16.6)
    garrafa_plastico(B, K, 16.85, 0, 14.28, rng)
    garrafa_plastico(B, K, 17.08, 0, 14.36, rng)
    papel(B, 16.35, y, 13.35, 0.3, 'aviso_portal')
    n = cara('N', Z1)                                                    # plano de la plaza hecho a mano, pegado con cinta
    lamina(B, 'foto_barrio', n, -15.7, y + 1.45, 0.004, 0.62, 0.40, rug=0.9)
    lamina(B, 'periodico', n, -16.35, y + 1.42, 0.004, rug=0.95)
    lamina(B, 'aviso_portal', n, -16.72, y + 1.50, 0.004, rug=0.9)
    for (u, v) in ((-15.98, 1.64), (-15.42, 1.64), (-15.98, 1.27), (-15.42, 1.27), (-16.35, 1.63)):
        B.quad_uv('flat', [n.p(u - 0.035, y + v - 0.01, 0.006), n.p(u + 0.035, y + v - 0.014, 0.006), n.p(u + 0.035, y + v + 0.012, 0.006), n.p(u - 0.035, y + v + 0.016, 0.006)], [(0, 0)] * 4, (0.62, 0.55, 0.38, 0.6), 'vc')
    cortina(B, 'E', X0, 11.56, 12.84, y + 0.03, y + 2.48, (0.62, 0.40, 0.24), 'puesto')


def comedor(B, rng, luz):
    y = H1
    px, pz = luz
    camilla(B, (px, y, pz))
    F = marco((px, y + 0.746, pz))
    disco(B, 'tapete', Frame(F.p(0, 0.006, 0), (1, 0, 0), (0, 0, -1), (0, 1, 0)), 0, 0, 0.0, 0.21, rug=0.95, seg=16)
    torno(B, 'flat', F, 0, 0.008, 0, [(0.045, 0), (0.08, 0.05), (0.075, 0.12), (0.035, 0.18), (0.05, 0.21), (0.045, 0.21), (0.03, 0.18)], (0.10, 0.18, 0.40, 0.12), 11)
    for (a, t) in ((0.5, 'taza'), (2.4, 'taza'), (3.9, 'plato')):
        vajilla(B, F, math.sin(a) * 0.36, 0.006, math.cos(a) * 0.36, rng, t)
    for (a, k) in ((0.35, 0.80), (2.05, 0.78), (4.4, 0.84)):
        yaw = a + math.pi
        silla(B, marco((px + math.sin(a) * k, y, pz + math.cos(a) * k), yaw), yaw, NOGAL)
    # lámpara de tela sobre la mesa, apagada (ver luces)
    y1 = 6.02
    G = marco((px, y1, pz))
    B.tube('flat', [(px, y1 + 0.2, pz), (px, TA, pz)], 0.005, seg=5, color=(0.05, 0.04, 0.03, 0.6), mode='vc')
    pantalla(B, G, 0, -0.02, 0, 0.25, 0.24, 0.15, (0.92, 0.76, 0.50), 18)
    B.cylinder('flat', (px, y1 + 0.02, pz), 0.03, 0.09, seg=8, color=(0.85, 0.82, 0.74, 0.15), mode='vc', caps=(True, True), radius_top=0.02)
    # aparador con radio, fotos y sopera; bodegón encima
    F = marco((21.26, y, 7.75), ESTE)
    h = 0.92
    aparador(B, F, ESTE, 1.55)
    G = marco(F.p(-0.45, h, 0.22), ESTE - 0.1)
    blando(B, 'varnish', G, 0.40, 0.23, 0.18, 0.025, NOGAL, 1)
    lamina(B, 'radio', G, 0, 0.115, 0.092, rug=0.35)
    portafotos(B, m3(F.p(0.0, h, 0.20), ESTE + 0.2, -0.18), 'foto_abuelos', 1.0)
    portafotos(B, m3(F.p(0.26, h, 0.26), ESTE - 0.2, -0.18), 'foto_mili', 1.1)
    torno(B, 'flat', F, 0.55, h, 0.22, [(0.06, 0), (0.05, 0.02), (0.105, 0.06), (0.12, 0.105), (0.128, 0.11), (0.10, 0.145), (0.03, 0.17), (0.013, 0.178), (0.024, 0.195), (0, 0.21)], (0.78, 0.76, 0.70, 0.14), 14)
    cuadro(B, 'cuadro_bodegon', cara('E', 21.26), -7.75, y + 1.72, moldura=0.045, color=(0.34, 0.21, 0.08, 1))
    # librería en la pared de la cocina y máquina de coser entre los dos balcones
    libreria(B, marco((26.85, y, 6.66), SUR), SUR, 1.10, 1.95, 0.30, NOGAL, 'comedor')
    G = marco((X1, y, 10.35), OESTE)
    c = (0.03, 0.03, 0.032, 0.2)
    caja(B, 'varnish', G, -0.46, 0.46, 0.72, 0.755, 0.02, 0.46, ROBLE)
    for x in (-0.40, 0.36):                                             # pies de fundición
        for (p, q) in (((0.06, 0), (0.42, 0.72)), ((0.42, 0), (0.06, 0.72))):
            tubo(B, 'enamel', G, [(x + 0.02, p[1], p[0]), (x + 0.02, q[1], q[0])], 0.014, c, 4)
    caja(B, 'enamel', G, -0.38, 0.38, 0.09, 0.11, 0.14, 0.34, c, 'ftbk')
    caja(B, 'enamel', G, -0.24, 0.22, 0.755, 0.79, 0.12, 0.32, c, 'frlt')
    caja(B, 'enamel', G, 0.10, 0.20, 0.79, 1.02, 0.17, 0.27, c)
    caja(B, 'enamel', G, -0.22, 0.10, 0.95, 1.02, 0.18, 0.26, c)
    caja(B, 'enamel', G, -0.22, -0.14, 0.83, 0.95, 0.18, 0.26, c)
    cil(B, 'steel', G, 0.20, 0.97, 0.22, 0.065, 0.02, CROMO, 12, (True, True), eje=G.U)
    col(B, G, OESTE, -0.46, 0.46, 0, 0.80, 0.0, 0.46)
    cuadro(B, 'cuadro_pueblo', cara('S', 6.66), 25.3, y + 1.65)
    alfombra(B, 'alfombra_a', px, y, pz + 0.05, 0.0)
    # mudanza a medias contra la escalera: cajas, una abierta, la maleta y una alfombra enrollada
    for (x, yy, z, a, w, h, d, k, t) in ((21.62, 0, 11.00, 0.05, 0.56, 0.40, 0.42, 'carton_a', True), (22.24, 0, 10.98, -0.07, 0.50, 0.34, 0.42, 'carton_b', False),
                                         (21.60, 0.40, 11.02, -0.12, 0.44, 0.30, 0.36, 'carton_b', True)):
        carton(B, m3((x, y + yy, z), NORTE + a), w, h, d, k, t)
    cbox(B, 21.32, y, 10.76, 22.52, y + 0.40, 11.24)
    maleta(B, (22.92, y, 11.12), NORTE + 0.06, (0.17, 0.09, 0.05), de_pie=True)
    cil(B, 'fabric', marco((21.42, y, 10.52)), 0, 0, 0, 0.075, 1.30, (0.34, 0.13, 0.09), 12, (False, True), eje=v_norm((-0.05, 1.0, 0.16)))
    # descansillo: vitrina con la vajilla, librería baja en la esquina, fotos y las cortinas de los balcones de la avenida
    vitrina(B, marco((25.75, y, Z1), NORTE), NORTE)
    F = marco((X1, y, 13.75), OESTE)
    libreria(B, F, OESTE, 1.2, 1.4, 0.30, ROBLE, 'descansillo')
    torno(B, 'flat', F, 0.1, 1.4, 0.15, [(0.05, 0), (0.09, 0.07), (0.085, 0.17), (0.04, 0.25), (0.055, 0.29)], (0.42, 0.16, 0.05, 0.2), 16)
    n = cara('N', Z1)
    cuadro(B, 'foto_equipo', n, -24.55, y + 1.72)
    cuadro(B, 'foto_barrio', n, -26.85, y + 1.72)
    cuadro(B, 'cuadro_retrato', cara('O', X1), 10.35, y + 1.72)
    alfombra(B, 'alfombra_b', 26.2, y, 12.2, OESTE)
    for (a, b, k) in ((7.86, 9.14, 'com1'), (11.56, 12.84, 'com2')):
        cortina(B, 'O', X1, a, b, y + 0.03, y + 2.48, (0.66, 0.62, 0.50), k)


# ================================================================================================ entrada
LUZ_BAJA = (21.6, 3.05, 9.9)
ARANA = (18.6, 6.35, 8.9)
CAMILLA = (25.0, 7.95)
# Luces solo de rebote (structures.rebotes): el horno saca de ellas la claridad de los cuartos sin lámpara propia; el motor no las enciende.
REBOTES = (((17.6, 2.7, 5.2), (0.94, 0.97, 1.0), 9.0), ((24.2, 2.7, 5.4), (1.0, 0.93, 0.83), 7.0), ((17.4, 6.1, 4.5), (1.0, 0.92, 0.80), 5.0),
           ((24.0, 6.1, 4.4), (0.97, 0.98, 1.0), 6.5), ((24.6, 6.2, 10.4), (1.0, 0.90, 0.76), 4.5))


def luces(ctx):
    """Las dos luces de la casa (el motor usa 12 en todo el mapa y sin sombras): la bombilla del paso alcanza a los cuartos de
    alrededor, y la lámpara del salón, al puesto del tirador y al dormitorio. La de la camilla se queda apagada."""
    ctx.lights.append(dict(p=[LUZ_BAJA[0], LUZ_BAJA[1] - 0.06, LUZ_BAJA[2]], color=[1.0, 0.8, 0.55], intensity=10.0, distance=17.0))
    ctx.lights.append(dict(p=list(ARANA), color=[1.0, 0.78, 0.50], intensity=8.0, distance=16.0))


def construir(B, ctx, lot=None):
    rng = lambda k: PAL.rng_for('int_casa', k)
    desde = len(B.colliders)
    PR.bulb(B, LUZ_BAJA, TB, PR.WARM, 0.9)
    zaguan_casa(B, rng('zaguan'))
    taller(B, rng('taller'))
    almacen(B, rng('almacen'))
    paso(B, rng('paso'))
    lavadero(B, rng('lavadero'))
    dormitorio(B, rng('dormitorio'))
    cocina(B, rng('cocina'))
    salon(B, rng('salon'))
    rincon_tirador(B, rng('tirador'))
    comedor(B, rng('comedor'), CAMILLA)
    sombras(B, desde)
    hojas_abiertas(B, ctx)
