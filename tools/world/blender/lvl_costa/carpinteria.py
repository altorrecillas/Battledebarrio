"""Carpintería y herrajes de los tres mapas de la costa: persianas, toldos, ventanas, puertas, barandillas, celosías, luminarias, aparatos de
aire, bajantes, letras corpóreas, rótulos y calcas. Es una biblioteca: no construye nada por su cuenta.

    from . import carpinteria as K
    fr, L = b.marco(a, c, y)                                  # u a la derecha visto desde fuera, v arriba, w hacia fuera
    K.persiana_enrollable(B, fr.sub(1, 0, -0.1), 2.6, 2.5, bajada=1.0, color='#8f9498', clave=('taller', 3))
    K.toldo(B, fr.sub(1, 2.9, 0), 4.0, salida=1.6, caida=0.9, estado='medio', colores=('#a02a28', '#efe6d2'), clave=1)

Todas las piezas reciben un marco cuyo origen es la esquina de abajo a la izquierda (salvo toldo, letras y luminarias: se dice en cada una) y una
`clave` cualquiera: con la misma clave sale siempre igual, con otra cambian golpes, suciedad y tonos. Colores en '#rrggbb'.
Materiales: mp_metal_pintado (lacados), flat (lo menudo; COLOR_0.a = rugosidad), steel, mp_lona, shopglass (alfa = suciedad), emit (lo que luce),
mp_rotulos y mp_calcas (atlas de tools/world/signs_mp.py). Nada de aquí pone luces ni colisiones, salvo que se diga: eso, en cada módulo.
"""
import math
import os
import sys

import numpy as np

from lvl.geo import Frame, cell_of, v_cross, v_dot, v_norm, v_sub
from lvl.int_comun import rejilla
from lvl.int_mercado import cuerpo, mezcla, sub  # noqa: F401  (se reexportan)

from . import base as b

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import signs_mp as SG  # noqa: E402

PI = math.pi
MEDIA_METAL = (0.7318, 0.7280, 0.7158)          # color medio de mp_metal_pintado, para que el tinte dé el color pedido
MEDIA_LONA = (0.7103, 0.7073, 0.6934)
MEDIA_ENF = (0.6688, 0.6638, 0.6488)
MEDIA_YESO = (0.6002, 0.5763, 0.5558)            # 'plaster': pintura lisa de interior
GRANATE = '#6e1b26'
ALUMINIO = '#b4b7b9'
GOMA = (0.018, 0.018, 0.019, 0.85)
ACERO = (0.56, 0.57, 0.58, 0.30)
GALVA = (0.42, 0.44, 0.45, 0.46)


# ------------------------------------------------------------------------------------------------ herramientas
def pint(c, k=1.0):
    """Tinte de mp_metal_pintado para que salga del color '#rrggbb'."""
    r = b.hexa(c, MEDIA_METAL)
    return (min(1.0, r[0] * k), min(1.0, r[1] * k), min(1.0, r[2] * k), 1.0)


def tela(c, k=1.0, luz=0.0):
    r = b.hexa(c, MEDIA_LONA)
    return (min(1.0, r[0] * k), min(1.0, r[1] * k), min(1.0, r[2] * k), luz)


def enf(c, k=1.0):
    r = b.hexa(c, MEDIA_ENF)
    return (min(1.0, r[0] * k), min(1.0, r[1] * k), min(1.0, r[2] * k), 1.0)


def yeso(c, k=1.0):
    r = b.hexa(c, MEDIA_YESO)
    return (min(1.0, r[0] * k), min(1.0, r[1] * k), min(1.0, r[2] * k), 1.0)


def liso(c, rug=0.5, k=1.0):
    """Color '#rrggbb' para el material 'flat'."""
    r = b.hexa(c)
    return (r[0] * k, r[1] * k, r[2] * k, rug)


def oscuro(c, k):
    return (c[0] * k, c[1] * k, c[2] * k, c[3])


def caja(B, fr, u0, u1, v0, v1, w0, w1, col, caras='frlt', mat='flat', modo='vc', trozo=1.1):
    """Bloque de cantos vivos. Lo que pasa de `trozo` metros se parte: la luz va por vértice."""
    nu = max(1, int(math.ceil((u1 - u0) / trozo - 0.2))) if modo == 'vc' else 1
    nv = max(1, int(math.ceil((v1 - v0) / trozo - 0.2))) if modo == 'vc' else 1
    for i in range(nu):
        for j in range(nv):
            q = ''.join(k for k in caras if (k != 'l' or i == 0) and (k != 'r' or i == nu - 1) and (k != 'b' or j == 0) and (k != 't' or j == nv - 1))
            if q:
                B.box_frame(mat, fr, u0 + (u1 - u0) * i / nu, u0 + (u1 - u0) * (i + 1) / nu, v0 + (v1 - v0) * j / nv, v0 + (v1 - v0) * (j + 1) / nv, w0, w1, col, modo, faces=q)


def redondeado(x0, x1, y0, y1, r, n=2, cuales='abcd'):
    """Rectángulo de esquinas redondeadas, en sentido positivo y empezando en la esquina de abajo a la derecha (ahí queda la costura de la textura). cuales: a abajo-dcha, b arriba-dcha, c arriba-izda, d abajo-izda."""
    P = []
    for i, (cx, cy, k) in enumerate(((x1 - r, y0 + r, 'a'), (x1 - r, y1 - r, 'b'), (x0 + r, y1 - r, 'c'), (x0 + r, y0 + r, 'd'))):
        a0 = -PI / 2 + i * PI / 2
        if k in cuales:
            P += [(cx + r * math.cos(a0 + PI / 2 * j / n), cy + r * math.sin(a0 + PI / 2 * j / n)) for j in range(n + 1)]
        else:
            P.append(((x1, y0), (x1, y1), (x0, y1), (x0, y0))[i])
    return P


def barra(B, mat, fr, eje, t0, t1, perfil, col, suave=True, tapas=True, trozo=1.0, cerrado=True, modo='vc', cortes=None, uv0=0.0):
    """Perfil extruido a lo largo de un eje del marco. perfil, en sentido positivo: eje 'u' → puntos (v, w); 'v' → (w, u); 'w' → (u, v)."""
    if cerrado and b.area(perfil) * 1.0 < 0:
        perfil = perfil[::-1]
    pos = {'u': lambda t, p: fr.p(t, p[0], p[1]), 'v': lambda t, p: fr.p(p[1], t, p[0]), 'w': lambda t, p: fr.p(p[0], p[1], t)}[eje]
    n = len(perfil)
    T = cortes or [t0 + (t1 - t0) * i / max(1, int(math.ceil((t1 - t0) / trozo - 0.2))) for i in range(max(1, int(math.ceil((t1 - t0) / trozo - 0.2))) + 1)]
    s = [0.0]
    for i in range(n if cerrado else n - 1):
        s.append(s[-1] + math.dist(perfil[i], perfil[(i + 1) % n]))
    pts = [pos(t, p) for t in T for p in perfil]
    de_pie = eje == 'v' and mat not in ('mp_madera', 'wood')                   # los chorretones del enfoscado caen; la veta sigue a la pieza
    polys, uvs = [], []
    for j in range(len(T) - 1):
        for i in range(n if cerrado else n - 1):
            k = (i + 1) % n
            polys.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
            q = [(T[j], s[i]), (T[j], s[i + 1]), (T[j + 1], s[i + 1]), (T[j + 1], s[i])]
            uvs.append([(y + uv0, x) for x, y in q] if de_pie else [(x + uv0, y) for x, y in q])
    c = fr.p(*{'u': (t0, *perfil[0]), 'v': (perfil[0][1], t0, perfil[0][0]), 'w': (*perfil[0], t0)}[eje])
    B.bucket(mat, modo, cell_of(c[0], c[2])).add_shared(pts, polys, uvs, col, suave)
    B.tri_count += 2 * len(polys)
    if tapas and cerrado:
        for t, inv in ((T[0], True), (T[-1], False)):
            q = [pos(t, p) for p in perfil]
            if t == T[0] and tapas == 'fin' or t == T[-1] and tapas == 'ini':
                continue
            B.poly(mat, q[::-1] if inv else q, col, modo)


def bloque(B, mat, fr, u0, u1, v0, v1, w0, w1, r, col, eje='u', n=2, tapas=True, trozo=1.0, cuales='abcd'):
    """Caja con las cuatro aristas largas redondeadas (r metros). eje: el de las aristas."""
    P = {'u': redondeado(v0, v1, w0, w1, r, n, cuales), 'v': redondeado(w0, w1, u0, u1, r, n, cuales), 'w': redondeado(u0, u1, v0, v1, r, n, cuales)}[eje]
    t = {'u': (u0, u1), 'v': (v0, v1), 'w': (w0, w1)}[eje]
    barra(B, mat, fr, eje, *t, P, col, True, tapas, trozo)


def tubo(B, fr, P, r, col=ACERO, seg=6, mat='flat'):
    B.tube(mat, [fr.p(*p) for p in P], r, seg=seg, color=col, mode='vc')


def cil(B, fr, u, v, w, r, h, col, seg=10, eje='v', mat='flat', rt=None, tapas=(False, True), dentro=False):
    e = {'u': fr.U, 'v': fr.V, 'w': fr.W}[eje]
    B.cylinder(mat, fr.p(u, v, w), r, h, seg=seg, color=col, mode='vc', caps=tapas, radius_top=rt, axis=e, inner=dentro)


def lamina(B, mat, fr, u0, u1, v0, v1, w, col, uv=None, modo='vc', trozo=0.0, dorso=False, girar=0):
    """Rectángulo en el plano w. uv = (u0, v0, u1, v1) del atlas; sin ella, metros. trozo > 0 lo parte para que coja la luz."""
    nu, nv = (max(1, int(round((u1 - u0) / trozo))), max(1, int(round((v1 - v0) / trozo)))) if trozo else (1, 1)
    f = (lambda s, t: (uv[0] + (uv[2] - uv[0]) * s, uv[1] + (uv[3] - uv[1]) * t)) if uv else (lambda s, t: (fr.u0 + u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
    if girar:
        f0 = f
        f = lambda s, t: f0(*((s, t), (t, 1 - s), (1 - s, 1 - t), (1 - t, s))[girar % 4])  # noqa: E731
    for i in range(nu):
        for j in range(nv):
            q = [(i / nu, j / nv), ((i + 1) / nu, j / nv), ((i + 1) / nu, (j + 1) / nv), (i / nu, (j + 1) / nv)]
            P = [fr.p(u0 + (u1 - u0) * s, v0 + (v1 - v0) * t, w) for s, t in q]
            T = [f(s, t) for s, t in q]
            if dorso:
                P, T = P[::-1], T[::-1]
            B.quad_uv(mat, P, T, col, modo)


# ------------------------------------------------------------------------------------------------ rótulos, calcas y género impreso
def rotulo(B, nombre, fr, u, v, w=0.0, ancho=None, alto=None, luz=0.0, tinte=(1, 1, 1), trozo=0.8, parte=(0, 0, 1, 1), dorso=True):
    """Celda de mp_rotulos centrada en (u, v). luz: 0 apagado … 1 encendido (COLOR_0.a). Lleva dorso liso de chapa: el material se ve por las dos caras."""
    W, H = SG.ROTULOS.medida(nombre)
    a, h = (ancho or W * (parte[2] - parte[0])) / 2, (alto or H * (parte[3] - parte[1])) / 2
    lamina(B, 'mp_rotulos', fr, u - a, u + a, v - h, v + h, w, (*tinte, luz), SG.ROTULOS.uv(nombre, *parte), 'vc', trozo)
    if dorso:
        lamina(B, 'mp_rotulos', fr, u - a, u + a, v - h, v + h, w - 0.002, (0.9, 0.9, 0.9, 0.0), SG.ROTULOS.uv('xapa', .1, .1, .9, .9), 'vc', 0, True)
    return 2 * a, 2 * h


def calca(B, nombre, fr, u, v, w=0.003, ancho=None, alto=None, fuerza=1.0, tinte=(1, 1, 1), giro=0.0, espejo=False, parte=(0, 0, 1, 1), trozo=0.9):
    """Celda de mp_calcas centrada en (u, v) del marco, pegada a w metros. giro en radianes (positivo, antihorario visto de frente)."""
    W, H = SG.CALCAS.medida(nombre)
    a, h = (ancho or W) / 2, (alto or H) / 2
    u0, v0, u1, v1 = SG.CALCAS.uv(nombre, *parte)
    if espejo:
        u0, u1 = u1, u0
    f = fr.sub(u, v, w)
    if giro:
        f = sub(f, lad=giro)
    lamina(B, 'mp_calcas', f, -a, a, -h, h, 0.0, (*tinte, fuerza), (u0, v0, u1, v1), 'vc', trozo)


def calca_suelo(B, nombre, x, y, z, giro=0.0, w=0.003, fuerza=1.0, **k):
    """La misma, tumbada en un suelo a nivel; giro alrededor de la vertical."""
    c, s = math.cos(giro), math.sin(giro)
    calca(B, nombre, Frame((x, y, z), (c, 0.0, -s), (-s, 0.0, -c), (0.0, 1.0, 0.0)), 0, 0, w, fuerza=fuerza, **k)


def genero(B, nombre, fr, u, v, w=0.0, ancho=None, alto=None, rug=0.7, tinte=(1, 1, 1), parte=(0, 0, 1, 1), girar=0, trozo=0.0):
    """Celda de mp_bazar centrada en (u, v)."""
    W, H = SG.BAZAR.medida(nombre)
    a, h = (ancho or W * (parte[2] - parte[0])) / 2, (alto or H * (parte[3] - parte[1])) / 2
    lamina(B, 'mp_bazar', fr, u - a, u + a, v - h, v + h, w, (*tinte, rug), SG.BAZAR.uv(nombre, *parte), 'vc', trozo, girar=girar)


def cajon_rotulo(B, nombre, fr, u, v, fondo=0.14, luz=0.0, canto=ALUMINIO, ancho=None, alto=None, separa=0.0):
    """Cajón luminoso: la celda en la cara y los costados de aluminio con canto redondeado. (u, v) es el centro; w = 0, el muro."""
    W, H = SG.ROTULOS.medida(nombre)
    W, H = ancho or W, alto or H
    bloque(B, 'flat', fr, u - W / 2, u + W / 2, v - H / 2, v + H / 2, separa, separa + fondo, 0.010, liso(canto, 0.42), 'u', 2, trozo=1.0)
    lamina(B, 'mp_rotulos', fr, u - W / 2, u + W / 2, v - H / 2, v + H / 2, separa + fondo + 0.001, (1, 1, 1, luz), SG.ROTULOS.uv(nombre), 'vc', 0.7)


_TRAZOS = {}
LETRAS = {
    'gotica': '/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf', 'fina': '/usr/share/fonts/extra/Existence-Light.otf', 'romana': '/usr/share/fonts/opentype/urw-base35/P052-Bold.otf',
    'libro': '/usr/share/fonts/opentype/urw-base35/URWBookman-DemiItalic.otf', 'sans': '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
}


def _trazos(texto, fuente, res, bisel):
    """Malla de un texto con 1 m de altura de mayúscula y 1 m de fondo: [(vértices, caras, avance)…]. Necesita Blender."""
    k = (texto, fuente, res, bisel)
    if k not in _TRAZOS:
        import bpy
        c = bpy.data.curves.new('letras', 'FONT')
        c.font = bpy.data.fonts.load(LETRAS.get(fuente, fuente), check_existing=True)
        c.body, c.resolution_u, c.fill_mode, c.extrude = 'H', res, 'BOTH', 0.0
        o = bpy.data.objects.new('letras', c)
        bpy.context.scene.collection.objects.link(o)

        def malla():
            bpy.context.view_layer.update()
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            m = e.to_mesh()
            r = [tuple(v.co) for v in m.vertices], [tuple(p.vertices) for p in m.polygons]
            e.to_mesh_clear()
            return r
        V, _ = malla()
        alto = max(v[1] for v in V) - min(v[1] for v in V)
        c.size = 1.0 / alto
        c.body, c.extrude, c.bevel_depth, c.bevel_resolution = texto, 0.5 - bisel, bisel, 0
        V, P = malla()
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(c)
        x0, x1 = min(v[0] for v in V), max(v[0] for v in V)
        _TRAZOS[k] = [((v[0] - x0), v[1], v[2]) for v in V], P, x1 - x0
    return _TRAZOS[k]


def letras(B, texto, fr, alto, fondo=0.03, color='#2a2a2c', fuente='gotica', w=0.02, ancho=None, mat='flat', rug=0.4, res=3, caido=()):
    """Letras corpóreas: el renglón empieza en u = 0 y se apoya en v = 0 del marco; w = hueco con el muro. Devuelve el ancho.
    caido = {posición: (dv, giro)}: letras vencidas (cada letra se dibuja aparte)."""
    if caido:
        x = 0.0
        for i, ch in enumerate(texto):
            if ch == ' ':
                x += alto * 0.4
                continue
            _, _, L = _trazos(ch, fuente, res, 0.0)
            dv, g = dict(caido).get(i, (0.0, 0.0))
            letras(B, ch, sub(fr, x, dv, 0, lad=g), alto, fondo, color, fuente, w, None, mat, rug, res)
            x += (L + 0.16) * alto
        return x
    try:
        V, P, L = _trazos(texto, fuente, res, 0.0)
    except ImportError:
        return 0.0
    k = alto if not ancho else ancho / L
    col = liso(color, rug) if mat == 'flat' else pint(color)
    b.malla(B, mat, [fr.p(x * k, y * alto, w + (z + 0.5) * fondo) for x, y, z in V], P, [(x * k, y * alto) for x, y, _ in V], col, 'vc', False)
    return L * k


# ------------------------------------------------------------------------------------------------ persianas
def persiana_enrollable(B, fr, W, H, bajada=1.0, tipo='lamas', color='#9a9d9e', guias=True, cajon=False, golpe=None, clave=0, paso=0.078, tirador=True):
    """Cierre metálico de tienda. bajada: 0 recogida … 1 echada. tipo: 'lamas' (ciega, curva), 'micro' (lama con su franja calada) o 'reja' (varilla
    a rompejunta: se ve lo de dentro). golpe = (u, v, hondo) abolladura; el marco es el hueco y w = 0 la cara de la persiana."""
    r = b.azar('persiana', clave)
    col, y0 = pint(color), H * (1 - bajada)
    gu = pint(color, 0.8)
    if guias:
        for s in (0, 1):
            x = 0.0 if s == 0 else W
            d = 1 if s == 0 else -1
            for (a, e, w0, w1) in ((0.0, 0.055, 0.028, 0.034), (0.0, 0.055, -0.034, -0.028), (0.0, 0.006, -0.034, 0.034)):
                q = sorted((x + d * a, x + d * e))
                caja(B, fr, q[0], q[1], 0, H, w0, w1, gu, 'fkrl', 'mp_metal_pintado')
    if cajon:
        bloque(B, 'mp_metal_pintado', fr, -0.04, W + 0.04, H, H + 0.30, -0.05, 0.26, 0.02, pint(color, 0.9), 'u', 2, cuales='ab')
        caja(B, fr, -0.04, W + 0.04, H + 0.298, H + 0.300, -0.05, 0.24, gu, 't', 'mp_metal_pintado')
    if tipo == 'reja':
        n, x0, x1 = max(1, int((H - y0) / 0.082)), 0.03, W - 0.03
        for i in range(n + 1):
            v = y0 + 0.055 + (H - y0 - 0.055) * i / n
            barra(B, 'flat', fr, 'u', x0, x1, [(v + 0.0045 * math.cos(a), 0.0045 * math.sin(a)) for a in (0, PI / 2, PI, 3 * PI / 2)], liso('#8b8f92', 0.4), True, False, 3.3)
            if i < n:
                m = int((x1 - x0) / 0.17)
                h = (H - y0 - 0.055) / n
                for j in range(m):
                    u = x0 + (j + (0.75 if i % 2 else 0.25)) * (x1 - x0) / m
                    B.box_frame('flat', fr, u - 0.010, u + 0.010, v - 0.008, v + h + 0.008, -0.006, 0.006, liso('#83878a', 0.42, r.uniform(0.85, 1.1)), 'vc', faces='frl')
    else:
        n = max(1, int(round((H - y0 - 0.05) / paso)))
        h = (H - y0 - 0.05) / n
        # al recogerse queda un trozo asomando: se dibuja de arriba abajo
        perf = ((0.0, -0.004), (0.10, 0.0045), (0.50, 0.0095), (0.90, 0.0045), (1.0, -0.004)) if paso < 0.1 else ((0.0, -0.004), (0.18, 0.008), (0.82, 0.008), (1.0, -0.004))
        nu = max(2, int(math.ceil(W / (0.9 if paso < 0.1 else 1.4))))
        us = [0.012 + (W - 0.024) * i / nu for i in range(nu + 1)]
        if golpe:
            us = sorted(us + [golpe[0] + d for d in (-0.32, -0.16, 0.0, 0.16, 0.32) if 0.02 < golpe[0] + d < W - 0.02])
        for i in range(n):
            v0 = y0 + 0.05 + h * i
            t = r.uniform(0.94, 1.05) * (0.72 + 0.28 * min(1.0, (v0 - 0.0) / 0.5))       # el polvo de abajo
            P, C = [], []
            for (a, w) in perf:
                f, c = [], []
                for u in us:
                    q = w
                    if golpe:
                        q -= golpe[2] * math.exp(-((u - golpe[0]) / 0.17) ** 2 - ((v0 + a * h - golpe[1]) / 0.13) ** 2)
                    f.append(fr.p(u, v0 + a * h, q))
                    k = t * (0.55 if a in (0.0, 1.0) else 1.0) * (0.9 if u in (us[0], us[-1]) else 1.0)
                    c.append((col[0] * k, col[1] * k * 0.995, col[2] * k * 0.98, 1.0))
                P.append(f)
                C.append(c)
            rejilla(B, 'mp_metal_pintado', P, C, lambda j, m, v0=v0: (us[m] + clave_num(clave), v0 + perf[j][0] * h))
            B.tri_count += 2 * nu * (len(perf) - 1)
            if tipo == 'micro' and i % 2:
                for j in range(int(W / 0.075)):
                    u = 0.045 + j * 0.075
                    B.box_frame('flat', fr, u, u + 0.045, v0 + h * 0.40, v0 + h * 0.62, 0.0100, 0.0106, (0.006, 0.006, 0.007, 0.8), 'vc', faces='f')
    # zócalo de la persiana
    bloque(B, 'mp_metal_pintado', fr, 0.010, W - 0.010, y0, y0 + 0.058, -0.012, 0.016, 0.006, pint(color, 0.82), 'u', 1)
    if tirador:
        for u in (W * 0.30, W * 0.70):
            tubo(B, fr, [(u - 0.06, y0 + 0.030, 0.016), (u - 0.055, y0 + 0.030, 0.042), (u + 0.055, y0 + 0.030, 0.042), (u + 0.06, y0 + 0.030, 0.016)], 0.005, GALVA, 5, 'steel')
        caja(B, fr, W / 2 - 0.05, W / 2 + 0.05, y0 + 0.010, y0 + 0.050, 0.016, 0.030, liso('#5d6063', 0.4), 'frltb')
        cil(B, fr, W / 2, y0 + 0.030, 0.030, 0.011, 0.004, (0.60, 0.50, 0.28, 0.30), 8, 'w')
    return y0


def clave_num(c):
    return (b.azar('uv', c).random() * 7.0)


def persiana_ventana(B, fr, W, H, bajada=0.4, color='#d9d3c4', clave=0, w=0.0):
    """Persiana de ventana: lama de plástico de 45 mm con sus guías; bajada 0-1."""
    r = b.azar('persianita', clave)
    c0 = b.hexa(color)
    if bajada > 0.02:
        L = H * bajada
        n = max(1, int(L / 0.045))
        torcida = r.uniform(-0.012, 0.012) if bajada < 0.95 else 0.0
        for i in range(n + 1):
            v = H - 0.045 * i
            k = r.uniform(0.90, 1.04) * (0.88 if i == n else 1.0)
            c = (c0[0] * k, c0[1] * k, c0[2] * k * 0.97, 0.45)
            dv = [torcida * (i / max(1, n)) * s for s in (-1, 1)]
            nu = max(1, int(W / 1.1))
            P = [[fr.p(W * m / nu, max(0.0, v - 0.045 * q) + dv[0] + (dv[1] - dv[0]) * m / nu, w + z) for m in range(nu + 1)] for q, z in ((1.0, 0.0), (0.55, 0.0075), (0.12, 0.0065), (0.0, 0.0))]
            sombra = (0.45, 1.0, 1.0, 0.55)
            rejilla(B, 'flat', P, [[(c[0] * q, c[1] * q, c[2] * q, c[3])] * (nu + 1) for q in sombra], lambda j, m: (m, j))
            B.tri_count += 6 * nu
        caja(B, fr, 0, W, max(0.0, v - 0.052), max(0.0, v - 0.045) + 0.006, w - 0.004, w + 0.013, (c0[0] * 0.7, c0[1] * 0.7, c0[2] * 0.7, 0.45), 'fb')
    for u in (0.0, W - 0.022):
        caja(B, fr, u, u + 0.022, 0, H, w - 0.006, w + 0.016, (c0[0] * 0.85, c0[1] * 0.85, c0[2] * 0.85, 0.4), 'frl')


# ------------------------------------------------------------------------------------------------ toldo
def toldo(B, fr, W, salida=1.5, caida=0.8, estado='abierto', colores=('#a23a30', '#ece3cf'), franja=0.17, faldon=0.24, gasto=0.5, rotos=True, clave=0, cofre=True, luz=0.0, onda=True):
    """Toldo de brazos invisibles. Origen del marco: extremo izquierdo del tambor, a la altura de su eje, w = 0 en el muro.
    estado: 'abierto', 'medio' (a media salida, la lona hace bolsa) o 'recogido' (solo asoman el faldón y el tambor)."""
    r = b.azar('toldo', clave)
    k = {'abierto': 1.0, 'medio': 0.48, 'recogido': 0.05}[estado]
    S, C_ = max(0.12, salida * k), caida * (k if estado != 'medio' else 0.62)
    n = max(3, 2 * int(round(W / franja / 2)) + 1)
    a = W / n
    f0 = (r.uniform(0, 6), r.uniform(0, 6))
    ruido = lambda s, t: 0.5 + 0.25 * math.sin(s * 5.1 + f0[0] + t * 3) + 0.25 * math.sin(s * 11.7 + f0[1] - t * 5)  # noqa: E731
    bolsa = {'abierto': 0.035, 'medio': 0.17, 'recogido': 0.0}[estado]
    filas = {'abierto': 7, 'medio': 8, 'recogido': 2}[estado]

    def lona(u, t):
        """Punto de la tela: t = 0 en el tambor, 1 en la barra."""
        v = 0.055 - C_ * t - bolsa * 4 * t * (1 - t) * (0.75 + 0.5 * ruido(u, 0.3)) + 0.008 * math.sin(u * 9 + f0[0]) * t * (1 - t) * 4
        return fr.p(u, v, 0.09 + S * t)

    def color(i, u, t, k=1.0):
        c = b.hexa(colores[i % 2], MEDIA_LONA)
        g = gasto * (0.35 + 0.65 * t) * (0.6 + 0.8 * ruido(u, t))              # el sol come el color, más hacia fuera
        gr = sum(c) / 3
        c = [c[j] + (gr * 0.55 + c[j] * 0.80 + 0.045 - c[j]) * min(0.8, g) for j in range(3)]
        m = 1 - gasto * 0.45 * max(0.0, 1 - t / 0.16) - gasto * 0.30 * max(0.0, 1 - abs(t - 0.97) / 0.06) * ruido(u * 3, 1)     # mugre junto al tambor y en la barra
        return tuple(min(1.0, x * m * k) for x in c) + (luz,)
    parche = r.randrange(1, n - 1) if rotos and n > 5 else -1
    for i in range(n):
        us = [a * i, a * (i + 0.5), a * (i + 1)]
        ts = [q / filas for q in range(filas + 1)]
        for cara in (1, -1):
            P = [[tuple(p + (0.0 if cara > 0 else -0.006) * (j == 1) for j, p in enumerate(lona(u, t))) for u in us] for t in (ts[::-1] if cara > 0 else ts)]
            Q = [[color(i, u, t, 1.0 if cara > 0 else 0.86) for u in us] for t in (ts[::-1] if cara > 0 else ts)]
            rejilla(B, 'mp_lona', P, Q, lambda j, m, i=i, ts=ts, cara=cara: (us[m], (ts[::-1] if cara > 0 else ts)[j] * S))
            B.tri_count += 4 * filas
        # faldón: cada franja con su festón y su balanceo
        if rotos and i == (parche + 3) % n and estado != 'recogido':
            continue
        xs = [a * (i + q / 4) for q in range(5)]
        base = [lona(u, 1.0) for u in xs]
        caido = r.random() < 0.10 * gasto
        P = []
        for q in range(3):
            t = q / 2
            fila = []
            for m, p in enumerate(base):
                hon = faldon * t * ((0.76 + 0.24 * math.sin(PI * m / 4)) if onda else 1.0)
                w = 0.030 * t * math.sin(xs[m] * 7.3 + f0[1]) + (0.05 * t if caido else 0.0)
                fila.append((p[0] + fr.W[0] * w, p[1] - 0.012 - hon, p[2] + fr.W[2] * w))
            P.append(fila)
        Q = [[color(i, u, 0.45 + 0.20 * q) for u in xs] for q in range(3)]
        rejilla(B, 'mp_lona', P[::-1], Q[::-1], lambda j, m: (xs[m], j * faldon / 2))
        P2 = [[tuple(p[j] - fr.W[j] * 0.005 for j in range(3)) for p in f] for f in P]
        rejilla(B, 'mp_lona', P2, [[oscuro(c, 0.85) for c in f] for f in Q], lambda j, m: (xs[m], j * faldon / 2))
        B.tri_count += 32
    if parche >= 0 and estado == 'abierto':                                    # remiendo cosido, de otra tela
        u, t = a * (parche + 0.55), r.uniform(0.35, 0.7)
        P = [[lona(u + du, t + dt) for du in (-0.09, 0.09)] for dt in (0.05, -0.05)]
        P = [[(p[0], p[1] + 0.004, p[2]) for p in f] for f in P]
        rejilla(B, 'mp_lona', P, [[tela('#8d8a80', 1.0, luz)] * 2] * 2, lambda j, m: (m * 0.18, j * 0.10))
        B.tri_count += 2
    blanco, gris = liso('#d5d4cd', 0.42), liso('#8d9092', 0.42)
    # barra de carga, tambor y cofre
    pb = lona(0.0, 1.0)
    F = Frame((pb[0], pb[1] - 0.012, pb[2]), fr.U, fr.V, fr.W)
    bloque(B, 'flat', F, -0.012, W + 0.012, -0.032, 0.012, -0.018, 0.020, 0.008, blanco, 'u', 2)
    R = {'abierto': 0.045, 'medio': 0.062, 'recogido': 0.078}[estado]
    for q in range(max(1, int(W / 1.2))):
        m = max(1, int(W / 1.2))
        cil(B, fr, W * q / m, 0.0, 0.10, R, W / m, tela(colores[0], 0.75), 10, 'u', 'mp_lona', tapas=(q == 0, q == m - 1))
    if cofre:
        barra(B, 'flat', fr, 'u', -0.03, W + 0.03, [(0.085, 0.015), (0.075, 0.215), (0.095, 0.220), (0.112, 0.015)], blanco, False, True, 1.1)
        for u in (-0.03, W + 0.006):
            bloque(B, 'flat', fr, u, u + 0.024, -0.095, 0.110, 0.0, 0.215, 0.03, gris, 'u', 2)
    # brazos plegables
    if estado != 'recogido':
        for s in (0, 1):
            u0 = W * (0.16 if s == 0 else 0.84)
            d = 1 if s == 0 else -1
            A = (u0, -0.10, 0.07)
            Z = (u0 + d * 0.02, -C_ + 0.02, 0.09 + S - 0.01)
            L = math.hypot(salida, 0.12) / 2 + 0.05                          # largo de cada tramo: al plegar, el codo se abre hacia dentro
            mm = [(p + q) / 2 for p, q in zip(A, Z)]
            abre = math.sqrt(max(0.0004, L * L - (math.dist(A, Z) / 2) ** 2))
            E = (mm[0] + d * abre, mm[1] - 0.02, mm[2])
            tubo(B, fr, [A, E], 0.019, blanco, 8)
            tubo(B, fr, [E, Z], 0.015, blanco, 8)
            cil(B, fr, E[0], E[1] - 0.026, E[2], 0.027, 0.052, gris, 8, 'v')
            bloque(B, 'flat', fr, u0 - 0.05, u0 + 0.05, -0.16, -0.04, 0.0, 0.075, 0.012, gris, 'u', 1)
    if cofre and estado != 'recogido' and clave is not None:                   # manivela
        u = W - 0.10
        tubo(B, fr, [(u, -0.05, 0.12), (u, -0.12, 0.10), (u + 0.01, -0.62, 0.045)], 0.006, gris, 5)
        tubo(B, fr, [(u + 0.01, -0.62, 0.045), (u + 0.01, -0.64, 0.10), (u + 0.01, -0.74, 0.10)], 0.006, gris, 5)


# ------------------------------------------------------------------------------------------------ ventanas y puertas
def vidrio(B, fr, u0, u1, v0, v1, w=0.0, sucio=0.25, dorso=False, trozo=1.2):
    lamina(B, 'shopglass', fr, u0, u1, v0, v1, w, (1.0, 1.0, 1.0, sucio), None, 'vc', trozo)
    if dorso:
        lamina(B, 'shopglass', fr, u0, u1, v0, v1, w - 0.004, (1.0, 1.0, 1.0, sucio), None, 'vc', trozo, True)


def cerco(B, fr, u0, u1, v0, v1, w0, w1, g, col, mat='mp_metal_pintado', r=0.004, lados='lrtb', junta=True, dorso=False):
    """Marco de perfil g × (w1 − w0) con el canto matado y la goma del vidrio. Sin dorso solo lleva lo que se ve desde fuera (frente y cara
    del vidrio); dorso=True para puertas y ventanas que se ven por los dos lados."""
    def pieza(eje, t0, t1, a, c, dentro):
        if dorso:
            q = redondeado(a, c, w0, w1, r, 1) if eje == 'u' else redondeado(w0, w1, a, c, r, 1)
            barra(B, mat, fr, eje, t0, t1, q, col, False, eje == 'u', 1.4)
            return
        q = [(c, w0), (c, w1 - r), (c - r, w1), (a + r, w1), (a, w1 - r)] if dentro == 'c' else [(c, w1 - r), (c - r, w1), (a + r, w1), (a, w1 - r), (a, w0)]
        if eje == 'v':
            q = [(w, x) for x, w in q[::-1]]
        barra(B, mat, fr, eje, t0, t1, q, col, False, False, 1.4, False)
    if 'b' in lados:
        pieza('u', u0, u1, v0, v0 + g, 'c')
    if 't' in lados:
        pieza('u', u0, u1, v1 - g, v1, 'a')
    a, c = v0 + (g if 'b' in lados else 0), v1 - (g if 't' in lados else 0)
    if 'l' in lados:
        pieza('v', a, c, u0, u0 + g, 'c')
    if 'r' in lados:
        pieza('v', a, c, u1 - g, u1, 'a')
    if junta:
        m, e = (w0 + w1) / 2, 0.005
        x0, x1 = u0 + (g if 'l' in lados else 0), u1 - (g if 'r' in lados else 0)
        for q in ((x0, x1, a, a + e), (x0, x1, c - e, c), (x0, x0 + e, a + e, c - e), (x1 - e, x1, a + e, c - e)):
            caja(B, fr, *q, m - 0.004, m + 0.004, GOMA, 'fk' if dorso else 'f', trozo=9)


def ventana_corredera(B, fr, W, H, hojas=2, color=GRANATE, sucio=0.3, abierta=0.0, clave=0, tirador=True):
    """Corredera de dos carriles que llena el hueco W × H; w = 0 es la cara de fuera del cerco. abierta: 0-1, la hoja de la izquierda se corre."""
    c = pint(color)
    cerco(B, fr, 0, W, 0, H, -0.075, 0.0, 0.040, c, junta=False)
    for z in (-0.028, -0.052):                                                  # carriles
        caja(B, fr, 0.04, W - 0.04, 0.040, 0.047, z - 0.002, z + 0.002, liso('#9a9d9f', 0.4), 'ft')
    a = (W - 0.08) / hojas
    for i in range(hojas):
        fuera = i % 2 == 0
        w1 = -0.012 if fuera else -0.040
        x0 = 0.040 + a * i - (0.022 if i else 0) + (abierta * a * 0.9 if i == 0 else 0)
        x1 = x0 + a + (0.022 if i else 0) + (0.022 if i < hojas - 1 else 0)
        cerco(B, fr, x0, min(x1, W - 0.036) if not abierta else x1, 0.046, H - 0.040, w1 - 0.024, w1, 0.042, c)
        vidrio(B, fr, x0 + 0.042, x1 - 0.042, 0.088, H - 0.082, w1 - 0.012, sucio * b.azar('sucio', clave, i).uniform(0.6, 1.4))
        if tirador and hojas > 1:
            x = x1 - 0.021 if i == 0 else x0 + 0.021
            bloque(B, 'flat', fr, x - 0.009, x + 0.009, H * 0.46, H * 0.46 + 0.11, w1, w1 + 0.007, 0.003, liso('#1c1c1e', 0.35), 'v', 1)


def puerta_vidrio(B, fr, W, H, abre=0.0, mano='i', color=ALUMINIO, sucio=0.2, placa=None, barra_=True, cierra=True, dorso=False):
    """Hoja de aluminio y vidrio. Origen: esquina de abajo de las bisagras; mano 'i' = bisagras a la izquierda visto desde fuera; abre en radianes
    (positivo, hacia dentro). Devuelve el marco de la hoja."""
    s = 1 if mano == 'i' else -1
    F = sub(fr, yaw=abre * s) if s > 0 else sub(fr, yaw=-abre)
    G = F if s > 0 else F.sub(-W)
    c = pint(color)
    cerco(B, G, 0.004, W - 0.004, 0.012, H - 0.006, -0.040, 0.0, 0.070, c, dorso=dorso)
    barra(B, 'mp_metal_pintado', G, 'u', 0.074, W - 0.074, redondeado(0.082, 0.24, -0.036, -0.004, 0.004, 1), c, True, False)
    vidrio(B, G, 0.074, W - 0.074, 0.24, H - 0.076, -0.020, sucio, dorso)
    x = W - 0.115 if s > 0 else 0.115
    if barra_:
        for w, d in ((0.0, 1), (-0.040, -1)):
            tubo(B, G, [(x, 0.80, w), (x, 0.80, w + d * 0.055), (x, 1.42, w + d * 0.055), (x, 1.42, w)], 0.014, ACERO, 8, 'steel')
    if placa:
        rotulo(B, placa, G, x + (-0.13 if s > 0 else 0.13), 1.12, -0.014, dorso=False)
    if cierra:                                                                  # muelle cierrapuertas y burlete
        caja(B, G, 0.09 if s > 0 else W - 0.33, 0.33 if s > 0 else W - 0.09, H - 0.075, H - 0.020, -0.092, -0.040, liso('#7d8083', 0.4), 'kltbr')
    caja(B, G, 0.01, W - 0.01, 0.002, 0.014, -0.030, -0.010, GOMA, 'fk', trozo=9)
    return G


def puerta_chapa(B, fr, W, H, color='#7d8286', clave=0, rejilla_=True, tirador='dcha'):
    """Puerta metálica ciega de servicio, con su cerco, lamas de ventilación y manilla."""
    c = pint(color)
    cerco(B, fr, 0, W, 0, H, -0.09, 0.012, 0.045, pint(color, 0.85), junta=False, lados='lrt')
    bloque(B, 'mp_metal_pintado', fr, 0.048, W - 0.048, 0.008, H - 0.048, -0.045, -0.006, 0.004, c, 'v', 1)
    if rejilla_:
        for i in range(7):
            v = 0.22 + i * 0.036
            barra(B, 'flat', fr, 'u', W / 2 - 0.20, W / 2 + 0.20, [(v, -0.006), (v + 0.004, 0.008), (v + 0.026, -0.006)], oscuro(liso(color, 0.5), 0.9), False, False)
            caja(B, fr, W / 2 - 0.20, W / 2 + 0.20, v - 0.008, v, -0.006, -0.0045, (0.01, 0.01, 0.01, 0.9), 'f')
    x = W - 0.11 if tirador == 'dcha' else 0.11
    d = -1 if tirador == 'dcha' else 1
    bloque(B, 'flat', fr, x - 0.02, x + 0.02, 0.93, 1.13, -0.006, 0.002, 0.004, liso('#26272a', 0.35), 'v', 1)
    tubo(B, fr, [(x, 1.06, 0.0), (x, 1.06, 0.045), (x + d * 0.115, 1.06, 0.048)], 0.009, liso('#26272a', 0.35), 7)
    cil(B, fr, x, 0.97, 0.002, 0.008, 0.006, (0.62, 0.52, 0.30, 0.3), 8, 'w')


# ------------------------------------------------------------------------------------------------ cortinas de oficina
def estor(B, fr, W, H, bajada=0.5, color='#e2dccb', clave=0, luz=0.0):
    """Estor enrollable de tela, con su tambor, la barra de abajo y la cadena. w = 0: la tela."""
    r = b.azar('estor', clave)
    cil(B, fr, 0.02, H - 0.03, 0.0, 0.022, W - 0.04, liso(color, 0.8, 0.8), 8, 'u', tapas=(True, True))
    y = H - 0.03 - (H - 0.05) * bajada
    t = r.uniform(-0.01, 0.01)
    n = max(1, int((H - y) / 0.5))
    P = [[fr.p(0.03 + (W - 0.06) * i / 2, y + (H - 0.03 - y) * j / n + t * (i - 1) * (1 - j / n), 0.02 + 0.004 * math.sin(i * 2.0 + j * 1.7)) for i in range(3)] for j in range(n + 1)]
    for cara in (1, -1):
        Q = P if cara > 0 else [[tuple(p[m] - fr.W[m] * 0.003 for m in range(3)) for p in f] for f in P[::-1]]
        rejilla(B, 'mp_lona', Q, [[tela(color, 1.0 if cara > 0 else 0.9, luz)] * 3] * (n + 1), lambda j, i: (i * W / 2, j * 0.5))
        B.tri_count += 4 * n
    f = sub(fr, W / 2, y, 0.02, lad=t * 2 / W)
    bloque(B, 'flat', f, -W / 2 + 0.03, W / 2 - 0.03, -0.022, 0.004, -0.008, 0.008, 0.004, liso(color, 0.5, 0.75), 'u', 1)
    tubo(B, fr, [(W - 0.012, H - 0.03, 0.02), (W - 0.012, H * 0.32, 0.012)], 0.0016, liso('#efeee8', 0.5), 3)


def veneciana(B, fr, W, H, bajada=0.6, giro=0.6, color='#cfcdc6', clave=0, paso=0.045):
    """Veneciana de lama fina: giro 0 = lama horizontal (se ve a través), 1,3 = cerrada. Alguna lama torcida."""
    r = b.azar('veneciana', clave)
    c = liso(color, 0.4)
    bloque(B, 'flat', fr, 0.01, W - 0.01, H - 0.035, H, -0.018, 0.018, 0.004, oscuro(c, 0.9), 'u', 1)
    y = H - 0.04 - (H - 0.06) * bajada
    n = max(1, int((H - 0.05 - y) / paso))
    for i in range(n):
        v = H - 0.05 - paso * (i + 0.5)
        g = giro + r.gauss(0, 0.05) + (0.5 if r.random() < 0.04 else 0.0)
        du = r.uniform(-0.004, 0.004)
        s, k = 0.020 * math.sin(g), 0.020 * math.cos(g)
        t = r.gauss(0, 0.004) if r.random() < 0.12 else 0.0
        q = [fr.p(0.014 + du, v - s - t, k), fr.p(W - 0.014 + du, v - s + t, k), fr.p(W - 0.014 + du, v + s + t, -k), fr.p(0.014 + du, v + s - t, -k)]
        for P, m in ((q, 1.0), (q[::-1], 0.8)):
            B.quad_uv('flat', P, [(0, 0), (1, 0), (1, 1), (0, 1)], oscuro(c, m * r.uniform(0.92, 1.03)), 'vc')
    bloque(B, 'flat', fr, 0.012, W - 0.012, y, y + 0.016, -0.012, 0.012, 0.003, oscuro(c, 0.85), 'u', 1)
    for u in (W * 0.16, W * 0.84):
        caja(B, fr, u - 0.0015, u + 0.0015, y, H - 0.03, 0.019, 0.0195, oscuro(c, 0.7), 'f', trozo=9)
    tubo(B, fr, [(0.05, H - 0.04, 0.022), (0.052, H - 0.04 - 0.55 * H, 0.024)], 0.003, (0.7, 0.7, 0.68, 0.2), 4)


def lamas_verticales(B, fr, W, H, abre=0.3, giro=0.5, color='#ddd6c4', clave=0):
    """Cortina de lamas verticales de tela; abre: parte recogida a un lado."""
    r = b.azar('lamas', clave)
    c = liso(color, 0.85)
    bloque(B, 'flat', fr, 0.0, W, H - 0.03, H, -0.02, 0.02, 0.004, liso('#dcdcd8', 0.4), 'u', 1)
    n = max(3, int(W / 0.105))
    lado = r.random() < 0.5
    for i in range(n):
        x = (i + 0.5) / n
        x = abre * 0 + x * (1 - abre)
        u = W * (x if lado else 1 - x)
        g = giro + r.gauss(0, 0.10) + (0.9 if abre > 0.1 and x < 0 else 0)
        s, k = 0.060 * math.cos(g), 0.060 * math.sin(g)
        if r.random() < 0.03:
            continue
        t = r.gauss(0, 0.01)
        q = [fr.p(u - s, 0.03, -k + t), fr.p(u + s, 0.03, k + t), fr.p(u + s, H - 0.03, k), fr.p(u - s, H - 0.03, -k)]
        m = r.uniform(0.90, 1.04)
        B.quad_uv('flat', q, [(0, 0), (1, 0), (1, 1), (0, 1)], oscuro(c, m), 'vc')
        B.quad_uv('flat', q[::-1], [(0, 0), (1, 0), (1, 1), (0, 1)], oscuro(c, m * 0.85), 'vc')


# ------------------------------------------------------------------------------------------------ barandillas, rejas y celosías
def barandilla(B, linea, tipo='barrotes', alto=1.0, color='#e8e6df', clave=0, colision=True):
    """Barandilla por una polilínea 3D (cotas del apoyo). tipo: 'barrotes' (cuadradillo de 14 mm), 'tubo' (tres tubos horizontales, de paseo),
    'vidrio' (montantes de acero y luna) o 'chapa' (pletinas verticales anchas, de los setenta)."""
    P = [tuple(p) for p in linea]
    c = liso(color, 0.42)
    m = 'steel' if tipo == 'vidrio' else 'flat'
    cc = ACERO if tipo == 'vidrio' else c
    up = lambda p, h: (p[0], p[1] + h, p[2])  # noqa: E731
    B.tube(m, [up(p, alto) for p in P], 0.024, seg=10, color=cc)
    for p, q in ((P[0], P[1]), (P[-1], P[-2])):                                    # tapas del pasamanos
        d = [p[k] - q[k] for k in range(3)]
        n = math.sqrt(sum(x * x for x in d))
        B.cylinder(m, up(p, alto), 0.024, 0.006, seg=10, color=cc, mode='vc', caps=(False, True), radius_top=0.017, axis=tuple(x / n for x in d))
    if tipo == 'tubo':
        for h in (0.36, 0.68):
            B.tube(m, [up(p, alto * h) for p in P], 0.017, seg=8, color=cc)
    elif tipo in ('barrotes', 'chapa'):
        for h in (0.09, alto - 0.10):
            B.tube(m, [up(p, h) for p in P], 0.011, seg=5, color=cc)
    for a, q in zip(P, P[1:]):
        L = math.hypot(q[0] - a[0], q[2] - a[2])
        yaw = math.atan2(-(q[2] - a[2]), q[0] - a[0])
        en = lambda t: tuple(a[k] + (q[k] - a[k]) * t for k in range(3))  # noqa: E731
        n = max(1, int(L / 1.4 + 0.5))
        for i in range(n + 1):
            o = en(i / n)
            f = Frame(o, (math.cos(yaw), 0.0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0.0, math.cos(yaw)))
            cil(B, f, 0, 0, 0, 0.019, alto, cc, 8, 'v', m)
            cil(B, f, 0, 0, 0, 0.046, 0.010, cc, 10, 'v', m)
        if tipo in ('barrotes', 'chapa'):
            k, g = (max(1, int(L / 0.115)), 0.014) if tipo == 'barrotes' else (max(1, int(L / 0.16)), 0.060)
            for i in range(1, k):
                o = en(i / k)
                B.obox(m, (o[0], o[1] + 0.09, o[2]), (g, alto - 0.19, 0.014 if tipo == 'barrotes' else 0.006), yaw, cc, 'vc', 'frlk')
        if tipo == 'vidrio':
            f = Frame(a, (math.cos(yaw), (q[1] - a[1]) / max(L, 1e-6), -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0.0, math.cos(yaw)))
            for i in range(n):
                vidrio(B, f, L * i / n + 0.05, L * (i + 1) / n - 0.05, 0.10, alto - 0.09, 0.0, 0.35, True)
        if colision:
            b.col_tris(B, [a, q, up(q, alto), up(a, alto)], [(0, 1, 2), (0, 2, 3)], 'metal')


def reja(B, fr, W, H, color='#1d1d1f', sep=0.12, vuelo=0.05):
    """Reja de cuadradillo pegada al hueco, con dos pletinas."""
    c = liso(color, 0.45)
    for v in (0.08, H / 2, H - 0.08):
        caja(B, fr, -0.03, W + 0.03, v - 0.015, v + 0.015, vuelo - 0.004, vuelo + 0.004, c, 'fktb')
    n = max(2, int(W / sep))
    for i in range(n + 1):
        u = W * i / n
        caja(B, fr, u - 0.007, u + 0.007, 0.0, H, vuelo - 0.007, vuelo + 0.007, c, 'fkrl', trozo=1.4)


def celosia(B, fr, W, H, tipo='rombo', color='#e4ddcf', pieza=0.20, fondo=0.09, mat='mp_hormigon', tinte=(1.9, 1.85, 1.8, 1.0)):
    """Celosía de bloque de mortero: 'rombo', 'ojo' (redondo) o 'lamas'. Se ve a través; sin colisión (ponla aparte)."""
    nu, nv = max(1, int(round(W / pieza))), max(1, int(round(H / pieza)))
    a, h = W / nu, H / nv
    c = tuple(min(1.0, x) for x in tinte[:3]) + (1.0,)
    if tipo == 'lamas':
        for j in range(int(H / 0.09)):
            v = 0.045 + j * 0.09
            barra(B, mat, fr, 'u', 0, W, [(v - 0.03, 0.0), (v - 0.012, 0.0), (v + 0.03, -fondo), (v + 0.012, -fondo)][::-1], c, False, False)
        return
    m = 4 if tipo == 'rombo' else 10
    for i in range(nu):
        for j in range(nv):
            f = fr.sub(a * (i + 0.5), h * (j + 0.5), 0.0)
            ext = [(-a / 2, -h / 2), (a / 2, -h / 2), (a / 2, h / 2), (-a / 2, h / 2)]
            r0 = 0.40
            hue = [(math.cos(2 * PI * k / m) * a * r0, math.sin(2 * PI * k / m) * h * r0) for k in range(m)]
            for w, inv in ((0.0, False), (-fondo, True)):
                pts, tris = b.triangula([ext, hue[::-1]])
                b.malla(B, mat, [f.p(*p, w) for p in pts], [t[::-1] for t in tris] if inv else tris, pts, c, 'vc')
            q = [f.p(*p, 0.0) for p in hue] + [f.p(*p, -fondo) for p in hue]
            b.malla(B, mat, q, [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)], [(k * 0.05, 0.0) for k in range(m)] + [(k * 0.05, fondo) for k in range(m)], oscuro(c, 0.8), 'vc', tipo == 'ojo')


# ------------------------------------------------------------------------------------------------ luminarias
def tubo_techo(B, fr, largo=1.24, luz=1.0, color=(0.80, 0.93, 1.0), tubos=1, pantalla=False, caido=0.0):
    """Regleta de fluorescente. Marco: centro de la regleta en el techo, u a lo largo, v hacia arriba (el techo es v = 0). luz: 0 apagada."""
    f = sub(fr, lad=caido) if caido else fr
    c = liso('#e6e5df', 0.4)
    ancho = 0.030 * (tubos + 0.6)
    if pantalla:
        barra(B, 'flat', f, 'u', -largo / 2, largo / 2, [(-0.045, -0.085), (-0.012, -0.03), (-0.012, 0.03), (-0.045, 0.085), (-0.041, 0.088), (0.0, 0.034), (0.0, -0.034), (-0.041, -0.088)], c, False, True, 0.7)
    bloque(B, 'flat', f, -largo / 2, largo / 2, -0.048, 0.0, -ancho, ancho, 0.008, c, 'u', 1, trozo=0.7)
    k = 0.36 * luz
    for i in range(tubos):
        w = (i - (tubos - 1) / 2) * 0.055
        for s in (-1, 1):
            caja(B, f, s * (largo / 2 - 0.012) - 0.010, s * (largo / 2 - 0.012) + 0.010, -0.084, -0.046, w - 0.016, w + 0.016, c, 'frlkb')
        cil(B, f, -largo / 2 + 0.02, -0.068, w, 0.0130, largo - 0.04, (*color, k) if luz else (0.62, 0.63, 0.62, 0.25), 8, 'u', 'emit' if luz else 'flat', tapas=(False, False))


def plafon(B, fr, lado=0.30, luz=1.0, color=(1.0, 0.86, 0.66), redondo=False, sucio=0.3, luz_max=0.22):
    """Plafón de techo: marco lacado y difusor. Marco: centro en el techo, v arriba (el techo es v = 0)."""
    a = lado / 2
    if redondo:
        cil(B, fr, 0, -0.055, 0, a, 0.055, liso('#dcdad2', 0.4), 20, 'v', tapas=(False, False))
        P = [fr.p(0, -0.078, 0)]
        for r, v in ((0.55, -0.074), (0.96, -0.056)):
            P += [fr.p(a * r * math.cos(2 * PI * i / 20), v, a * r * math.sin(2 * PI * i / 20)) for i in range(20)]
        T = [(0, 1 + i, 1 + (i + 1) % 20) for i in range(20)] + [(1 + i, 21 + i, 21 + (i + 1) % 20, 1 + (i + 1) % 20) for i in range(20)]
        b.malla(B, 'emit' if luz else 'flat', P, T, [(0, 0)] * len(P), (*color, luz_max * luz) if luz else liso('#c9c4b2', 0.35), 'vc', True)
        return
    for u0, u1, w0, w1 in ((-a, a, a - 0.022, a), (-a, a, -a, -a + 0.022), (-a, -a + 0.022, -a, a), (a - 0.022, a, -a, a)):
        caja(B, fr, u0, u1, -0.05, 0.0, w0, w1, liso('#d2d0c7', 0.45), 'fkrlb')
    q = [fr.p(-a + .02, -0.043, -a + .02), fr.p(a - .02, -0.043, -a + .02), fr.p(a - .02, -0.043, a - .02), fr.p(-a + .02, -0.043, a - .02)]
    B.quad_uv('emit' if luz else 'flat', q, [(0, 0), (1, 0), (1, 1), (0, 1)], (*color, luz_max * luz) if luz else liso('#c4c0b0', 0.35), 'vc')


def emergencia(B, fr, luz=0.06):
    """Luz de emergencia de pared (0,30 × 0,11)."""
    bloque(B, 'flat', fr, -0.15, 0.15, -0.055, 0.055, 0.0, 0.035, 0.008, liso('#e8e7e2', 0.45), 'u', 2)
    bloque(B, 'emit', fr, -0.125, 0.085, -0.036, 0.036, 0.034, 0.052, 0.008, (1.0, 0.97, 0.90, luz), 'u', 1)
    cil(B, fr, 0.118, -0.02, 0.034, 0.004, 0.004, (0.1, 1.0, 0.25, 0.10), 6, 'w', 'emit')


def camara(B, fr, color='#e9e9e6'):
    """Cámara de vigilancia de bala, con su brazo; w = 0 es la pared."""
    c = liso(color, 0.4)
    cil(B, fr, 0, 0, 0, 0.034, 0.014, c, 12, 'w')
    tubo(B, fr, [(0, 0, 0.012), (0, -0.01, 0.07), (0, 0.028, 0.10)], 0.010, c, 6)
    f = sub(fr, 0, 0.055, 0.10, yaw=0.35, cab=0.35)
    bloque(B, 'flat', f, -0.028, 0.028, -0.026, 0.026, -0.05, 0.11, 0.010, c, 'w', 2)
    caja(B, f, -0.032, 0.032, 0.027, 0.031, -0.04, 0.135, c, 'frltb')
    cil(B, f, 0, 0, 0.110, 0.019, 0.003, (0.012, 0.012, 0.016, 0.12), 10, 'w')


# ------------------------------------------------------------------------------------------------ instalaciones
def aire(B, fr, W=0.82, H=0.58, F_=0.30, clave=0, fino=True, color='#dedbd0', patas=True):
    """Máquina exterior de aire. Origen: centro de la trasera, abajo; w = 0 en el muro (o el fondo) y el ventilador mira a +w."""
    r = b.azar('aire', clave)
    k = r.uniform(0.82, 1.0)
    c = liso(color, 0.5, k)
    w0 = 0.09 if patas else 0.0
    bloque(B, 'mp_metal_pintado', fr, -W / 2, W / 2, 0.0, H, w0, w0 + F_, 0.018, pint(color, k), 'v', 2, tapas=False)
    caja(B, fr, -W / 2 + .012, W / 2 - .012, H - 0.001, H, w0 + .012, w0 + F_ - .012, pint(color, k), 't', 'mp_metal_pintado')
    caja(B, fr, -W / 2 + .012, W / 2 - .012, 0.0, 0.001, w0 + .012, w0 + F_ - .012, oscuro(c, 0.5), 'b')
    cx, cy, R, w = -W * 0.13, H * 0.50, H * 0.42, w0 + F_
    n = 20 if fino else 12
    B.poly('flat', [fr.p(cx + R * math.cos(2 * PI * i / n), cy + R * math.sin(2 * PI * i / n), w + 0.0015) for i in range(n)], (0.012, 0.012, 0.013, 0.8), 'vc')
    for i in range(4 if fino else 3):                                             # palas
        a = 2 * PI * i / (4 if fino else 3) + r.random() * 6
        q = [(0.05, -0.25), (0.92, -0.10), (0.96, 0.42), (0.10, 0.45)]
        B.poly('flat', [fr.p(cx + R * m * math.cos(a + g), cy + R * m * math.sin(a + g), w + 0.003 + 0.002 * (g > 0)) for m, g in q], (0.055, 0.055, 0.058, 0.5), 'vc')
    gris = liso('#2b2c2e', 0.45) if r.random() < 0.6 else oscuro(c, 0.85)
    for i in range(1, (7 if fino else 3)):
        q = R * i / (6 if fino else 2)
        B.tube('flat', [fr.p(cx + q * math.cos(2 * PI * j / n), cy + q * math.sin(2 * PI * j / n), w + 0.010) for j in range(n + 1)], 0.0022, seg=3, color=gris)
    for i in range(6 if fino else 3):
        a = PI * i / (6 if fino else 3)
        tubo(B, fr, [(cx - R * math.cos(a), cy - R * math.sin(a), w + 0.013), (cx + R * math.cos(a), cy + R * math.sin(a), w + 0.013)], 0.0022, gris, 3)
    if fino:                                                                      # tapa de conexiones y rejilla del costado
        bloque(B, 'flat', fr, W / 2 - 0.002, W / 2 + 0.028, H * 0.30, H * 0.62, w0 + 0.05, w0 + F_ - 0.08, 0.008, oscuro(c, 0.95), 'u', 1)
        for i in range(9):
            v = H * 0.14 + i * H * 0.085
            caja(B, fr, -W / 2 - 0.0012, -W / 2 - 0.0006, v, v + 0.012, w0 + 0.05, w0 + F_ - 0.05, (0.03, 0.03, 0.03, 0.8), 'l')
        lamina(B, 'flat', fr, W * 0.28, W * 0.42, H * 0.10, H * 0.17, w + 0.001, liso('#5a6b8a', 0.4))
        tubo(B, fr, [(W / 2 + 0.02, H * 0.40, w0 + 0.10), (W / 2 + 0.09, H * 0.38, w0 + 0.09), (W / 2 + 0.10, H * 0.62, 0.05), (W / 2 + 0.06, H * 0.9, 0.03), (W / 2 + 0.05, H * 1.05, -0.02)], 0.016, liso('#cfc8b4', 0.9), 6)
    if patas:
        for u in (-W * 0.32, W * 0.32):
            g = liso('#8d9092', 0.5)
            caja(B, fr, u - 0.018, u + 0.018, -0.035, 0.0, 0.0, w0 + F_ + 0.02, g, 'frltb')
            caja(B, fr, u - 0.018, u + 0.018, -0.24, 0.0, 0.0, 0.005, g, 'frlb')
            tubo(B, fr, [(u, -0.22, 0.004), (u, -0.02, w0 + F_ * 0.7)], 0.008, g, 4)


def bajante(B, fr, u, v0, v1, w=0.055, r=0.045, color='#cfc6b4', zapato=1.2, codo=0.0, clave=0, suelo_=True):
    """Bajante de pluviales con abrazaderas; el tramo de abajo (zapato m), de fundición. codo > 0: arriba entra en el muro a esa distancia."""
    q = b.azar('bajante', clave)
    c = pint(color)
    hierro = liso('#4a3a33', 0.6)
    z = min(zapato, (v1 - v0) * 0.6)
    P = [(u, v0 + z, w), (u, v1 - codo, w)] if not codo else [(u, v0 + z, w), (u, v1 - codo, w), (u, v1 - codo * 0.45, w - 0.02), (u, v1, -0.02)]
    M = []
    for a, e in zip(P, P[1:]):
        n = max(1, int(math.dist(a, e) / 0.9))
        M += [tuple(a[k] + (e[k] - a[k]) * i / n for k in range(3)) for i in range(n)]
    B.tube('mp_metal_pintado', [fr.p(*p) for p in M + [P[-1]]], r, seg=10, color=c)
    if z > 0.1:
        E = [(u, v0 + z + 0.04, w), (u, v0 + z * 0.5, w), (u, v0 + 0.16, w)] + ([(u, v0 + 0.07, w + 0.015), (u, v0 + 0.035, w + 0.09)] if suelo_ else [(u, v0, w)])
        B.tube('flat', [fr.p(*p) for p in E], r + 0.007, seg=10, color=hierro)
        a, e = (np.array(fr.p(*p)) for p in E[-2:])                                # boca: el negro de dentro
        d = (e - a) / np.linalg.norm(e - a)
        B.cylinder('flat', tuple(e - d * 0.012), r + 0.006, 0.006, seg=10, color=(0.012, 0.011, 0.010, 0.9), mode='vc', caps=(False, True), axis=tuple(d))
        cil(B, fr, u, v0 + z - 0.02, w, r + 0.015, 0.06, hierro, 10, 'v')
    n = max(2, int((v1 - v0) / 1.5))
    for i in range(n):
        v = v0 + 0.35 + (v1 - v0 - 0.7) * i / (n - 1) + q.uniform(-0.08, 0.08)
        cil(B, fr, u, v, w, r + 0.006, 0.026, liso('#77797b', 0.5), 10, 'v', tapas=(True, True))
        caja(B, fr, u - 0.012, u + 0.012, v, v + 0.026, 0.0, w - r + 0.01, liso('#77797b', 0.5), 'rltb')
    for i in range(1, int((v1 - v0) / 2.8) + 1):                                   # manguitos
        v = v0 + z + i * 2.6
        if v < v1 - 0.3:
            cil(B, fr, u, v, w, r + 0.004, 0.09, oscuro(liso(color, 0.5), 0.95), 10, 'v', tapas=(True, True))


def tubo_electrico(B, fr, P, r=0.010, color='#b9b6ad', grapas=0.6):
    """Tubo o canaleta vista con sus grapas y cajas de registro en los quiebros."""
    c = liso(color, 0.5)
    tubo(B, fr, P, r, c, 6)
    for a, e in zip(P, P[1:]):
        L = math.dist(a, e)
        for i in range(1, int(L / grapas) + 1):
            t = i * grapas / L
            q = [a[k] + (e[k] - a[k]) * t for k in range(3)]
            caja(B, fr, q[0] - r - 0.004, q[0] + r + 0.004, q[1] - r - 0.004, q[1] + r + 0.004, q[2] - r - 0.002, q[2] + r + 0.002, oscuro(c, 0.8), 'frltb')


def caja_registro(B, fr, u, v, lado=0.11, w=0.0, color='#c9c6bc'):
    bloque(B, 'flat', fr, u - lado / 2, u + lado / 2, v - lado / 2, v + lado / 2, w, w + 0.045, 0.008, liso(color, 0.5), 'u', 2)
    for a in (-1, 1):
        for e in (-1, 1):
            cil(B, fr, u + a * lado * 0.38, v + e * lado * 0.38, w + 0.045, 0.004, 0.0015, liso('#77756e', 0.4), 6, 'w')


def extractor(B, x, y, z, r=0.16, h=0.75, color='#9da1a3', clave=0):
    """Chimenea de ventilación con sombrerete, en cubierta."""
    f = Frame((x, y, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    c = liso(color, 0.42)
    cil(B, f, 0, 0, 0, r, h, c, 14, 'v', tapas=(False, False))
    cil(B, f, 0, h - 0.05, 0, r - 0.002, 0.01, (0.02, 0.02, 0.02, 0.9), 14, 'v')   # la boca, en negro
    cil(B, f, 0, 0, 0, r + 0.05, 0.05, oscuro(c, 0.7), 14, 'v')
    for i in range(3):
        a = 2 * PI * i / 3
        tubo(B, f, [(r * math.cos(a), h - 0.03, r * math.sin(a)), (r * 1.25 * math.cos(a), h + 0.10, r * 1.25 * math.sin(a))], 0.006, c, 4)
    cil(B, f, 0, h + 0.09, 0, r * 1.55, 0.12, c, 14, 'v', rt=0.02, tapas=(True, False))


def silla(B, fr, color='#e8e4da', col_asiento=None, patas='#9a9d9f', basta=False):
    """Silla de terraza apilable (asiento y respaldo de lamas). Origen: centro en el suelo, mira a +w."""
    c, p = liso(col_asiento or color, 0.5), liso(patas, 0.35)
    for s in (-1, 1):
        x = s * 0.21
        tubo(B, fr, [(x, 0.0, 0.23), (x, 0.44, 0.19), (x, 0.65, 0.17), (x, 0.66, -0.16)], 0.011, p, 4 if basta else 6)
        tubo(B, fr, [(x * 1.02, 0.0, -0.27), (x, 0.44, -0.19), (x * 0.98, 0.86, -0.27)], 0.011, p, 4 if basta else 6)
    for i in range(5):
        w = 0.19 - i * 0.090
        if basta:
            caja(B, fr, -0.205, 0.205, 0.436 + 0.004 * abs(i - 2), 0.452 + 0.004 * abs(i - 2), w - 0.038, w + 0.038, c, 'ftbk')
            continue
        bloque(B, 'flat', fr, -0.205, 0.205, 0.436 + 0.004 * abs(i - 2), 0.452 + 0.004 * abs(i - 2), w - 0.038, w + 0.038, 0.006, c, 'u', 1)
    for i in range(3):
        v = 0.60 + i * 0.105
        f = sub(fr, 0, v, -0.215 - 0.020 * i, cab=-0.18)
        if basta:
            caja(B, f, -0.205, 0.205, -0.040, 0.040, -0.007, 0.007, c, 'ftbk')
            continue
        bloque(B, 'flat', f, -0.205, 0.205, -0.040, 0.040, -0.007, 0.007, 0.005, c, 'u', 1)


def mesa(B, fr, lado=0.70, color='#cfd2d3', alto=0.73):
    """Mesa de velador cuadrada con pie central. Origen: centro en el suelo."""
    c = liso(color, 0.3)
    bloque(B, 'flat', fr, -lado / 2, lado / 2, alto - 0.028, alto, -lado / 2, lado / 2, 0.012, c, 'u', 2)
    cil(B, fr, 0, 0.03, 0, 0.032, alto - 0.05, liso('#77797b', 0.35), 10)
    for i in range(4):
        a = PI / 4 + i * PI / 2
        tubo(B, fr, [(0, 0.045, 0), (0.30 * math.cos(a), 0.018, 0.30 * math.sin(a))], 0.018, liso('#77797b', 0.35), 6)
