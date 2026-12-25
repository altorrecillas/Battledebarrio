"""Luces de noche con números de verdad: lúmenes, temperatura de color y reparto de cada luminaria.

    import fotometria as F
    F.farola(ctx, 'sodio', p=(x, y, z), rumbo=(dx, dz))          # p: centro de la lámpara; rumbo: hacia dónde mira el brazo (la calzada)

Cada función añade a ctx.lights la luz que hornea bake.py (y lightgrid.py) y a ctx.markers el halo que dibuja src/world/luces.js. No gastan
luces en tiempo real. Formato de cada luz (el mismo para quien prefiera escribirla a mano):

    dict(n, p=[x, y, z], color=[r, g, b] lineal de luminancia 1, intensity=candelas/25, distance=m, forma='punto'|'tubo'|'rect'|'foco',
         dir=[x, y, z], eje=[x, y, z], largo=m, alto=m, angulo=grados de lado a lado, perfil='sodio'|…, horno=True, rebote=True)

`horno` = la luz directa va horneada; `rebote` = build_map.py no la exporta al JSON.

UNIDAD DE NOCHE: 1 unidad de luz del juego = 25 lux (de día, 15.000). Así una acera bajo una farola queda cerca de 1, como una fachada a la
sombra de día, y la curva, el bloom y la niebla del juego trabajan en su sitio. El blanco de la cámara está a 4.800 K: el sodio se ve ámbar y
no naranja puro, el led de 4.000 K casi neutro y el cielo azul. Es el mismo blanco con el que se calcula el cielo de noche.
"""
import math

import numpy as np

LUX = 25.0                        # lux de verdad por unidad de luz del juego, de noche
BLANCO = 4800.0                   # K: a qué temperatura está puesto el blanco

# ------------------------------------------------------------------------------------------------ color
_X = lambda l, m, a, b: math.exp(-0.5 * ((l - m) / (a if l < m else b)) ** 2)          # noqa: E731


def _negro(T):
    """RGB lineal (sRGB, D65) de luminancia 1 de un cuerpo negro (funciones de color de Wyman y otros, 2013)."""
    x = y = z = 0.0
    for l in range(380, 721, 5):
        b = (l * 1e-9) ** -5 / (math.exp(0.014388 / (l * 1e-9 * T)) - 1)
        x += b * (1.056 * _X(l, 599.8, 37.9, 31.0) + .362 * _X(l, 442, 16, 26.7) - .065 * _X(l, 501.1, 20.4, 26.2))
        y += b * (.821 * _X(l, 568.8, 46.9, 40.5) + .286 * _X(l, 530.9, 16.3, 31.1))
        z += b * (1.217 * _X(l, 437, 11.8, 36) + .681 * _X(l, 459, 26, 13.8))
    x, z = x / y, z / y
    return np.array([3.2404542 * x - 1.5371385 - .4985314 * z, -.9692660 * x + 1.8760108 + .0415560 * z, .0556434 * x - .2040259 + 1.0572252 * z])


LUMA = np.array([.2126, .7152, .0722])
GAN = 1.0 / _negro(BLANCO)                          # balance de blancos: lo que multiplica cada canal
GAN = GAN / (GAN @ LUMA)


def color(K, gris=0.03):
    """Color de una lámpara de K kelvin con el blanco de la noche; `gris` evita el canal a cero, que ninguna cámara da. 'sodio' = alta presión."""
    if K == 'sodio':
        c, gris = np.array([2.49, .66, 0.0]), 0.10                # cromaticidad (0,53 0,42) de la lámpara de sodio de alta presión
    else:
        c = _negro(float(K))
    c = np.maximum(c * GAN, 0)
    c = c / (c @ LUMA) * (1 - gris) + gris
    return [round(float(v), 4) for v in c / (c @ LUMA)]


# ------------------------------------------------------------------------------------------------ reparto de la luz
def _lobo(g, g0, a, b):
    return np.exp(-((g - g0) / np.where(g < g0, a, b)) ** 2)


def _vial(g, C, corte, atras):
    """Luminaria de calle: dos lóbulos a lo largo de la calzada (C = 0 y 180), menos hacia la acera (C = 270). C = 90: hacia delante."""
    s, c = np.sin(C), np.cos(C)
    largo = np.abs(c) ** 1.4
    punta = 38 + 24 * largo                                   # el máximo sube hasta 62° a lo largo
    f = (.62 + .75 * largo) * _lobo(g, punta, 46, 17) + .42 * np.exp(-(g / 42) ** 2)
    f *= np.where(s < 0, 1 - atras * np.abs(s) * np.clip(g / 45, 0, 1), 1 + .12 * s)
    return f / (1 + np.exp((g - corte) / 2.2))


PERFILES = {     # (γ desde el nadir en grados, C en radianes) → intensidad relativa
    'sodio': lambda g, C: _vial(g, C, 82, .55) + .012 * (g < 100),                     # cubeta de vidrio: algo se escapa hacia los lados
    'led': lambda g, C: _vial(g, C, 74, .70),                                          # lentes: corte limpio
    'disco': lambda g, C: (np.cos(np.radians(np.minimum(g, 90))) ** .55 * (1 + .5 * _lobo(g, 52, 30, 14))) / (1 + np.exp((g - 80) / 2.5)) + .02,
    'aplique': lambda g, C: np.clip(np.cos(np.radians(g)), 0, 1) ** 1.2,
}


def tabla(perfil, ng=73, nc=37):
    """(γ, C, candelas por 1000 lúmenes) de un perfil, ya normalizado a su flujo."""
    g, c = np.linspace(0, 180, ng), np.linspace(0, 360, nc)
    G, Cc = np.meshgrid(g, np.radians(c), indexing='ij')
    I = np.maximum(PERFILES[perfil](G, Cc), 0) * np.ones_like(G)
    gr = np.radians(g)
    phi = np.trapezoid(np.trapezoid(I, np.radians(c), axis=1) * np.sin(gr), gr)
    return g, c, I * 1000.0 / phi


def ies(perfil):
    """El perfil como archivo IES (LM-63, tipo C) para el nodo IES de Cycles; candelas de una lámpara de 1000 lúmenes."""
    g, c, I = tabla(perfil)
    t = ['IESNA:LM-63-2002', f'[TEST] {perfil} (calculado)', 'TILT=NONE', f'1 1000 1 {len(g)} {len(c)} 1 2 0 0 0', '1 1 0']
    fila = lambda v: [' '.join(f'{x:.2f}' for x in v[i:i + 12]) for i in range(0, len(v), 12)]       # noqa: E731
    t += fila(g) + fila(c)
    for h in c:                                   # Cycles cuenta el ángulo horizontal desde −Y y al revés: C = 270 − h
        t += fila(I[:, int(round((270 - h) % 360 / c[1]))])
    return '\n'.join(t) + '\n'


# ------------------------------------------------------------------------------------------------ luminarias
def _r(v, n=3):
    return [round(float(x), n) for x in v]


def _uni(v):
    v = np.array(v, float)
    return v / max(1e-9, np.linalg.norm(v))


def halo(ctx, p, col, candelas, radio=.12, normal=None, ancho=None, alto=None):
    """Halo de algo que brilla. candelas: hacia el que mira; radio: tamaño de lo que brilla (m); normal: solo se ve por delante."""
    d = dict(t='halo', p=_r(p), c=_r(col), i=round(candelas / LUX, 3), r=round(radio, 3))
    if normal is not None:
        d['d'] = _r(normal)
    if ancho:
        d['w'], d['h'] = round(ancho, 2), round(alto or ancho, 2)
    if getattr(ctx, 'markers', None) is not None:
        ctx.markers.append(d)
    return d


def _luz(ctx, n, p, col, cd, dist, forma='punto', **k):
    d = dict(n=n, p=_r(p), color=list(col), intensity=round(cd / LUX, 4), distance=round(dist, 1), forma=forma, horno=True, rebote=True)
    d.update(k)
    ctx.lights.append(d)
    return d


FAROLAS = {          # (lúmenes que salen de la luminaria, temperatura, perfil, tamaño de la boca)
    'sodio': (11500, 'sodio', 'sodio', .16),         # 150 W de sodio, 8-9 m
    'sodio_corta': (4800, 'sodio', 'sodio', .12),    # el brazo corto, 70 W, hacia la acera
    'led': (7600, 4000, 'led', .18),                 # led de 60 W que ha sustituido a la de sodio
    'led_corta': (3400, 3000, 'led', .14),
    'disco': (3300, 3000, 'disco', .24),             # peatonal de 4 m
}


def farola(ctx, tipo, p, rumbo=(0.0, 1.0), flujo=1.0, inclina=8.0):
    """tipo: ver FAROLAS. rumbo (x, z): hacia dónde sale el brazo. inclina: grados que la luminaria mira hacia arriba, hacia la calzada."""
    lm, K, perfil, boca = FAROLAS[tipo]
    col = color(K)
    f = _uni((rumbo[0], 0, rumbo[1]))
    a = math.radians(inclina if perfil != 'disco' else 0.0)
    abajo = np.array([0, -math.cos(a), 0]) + f * math.sin(a)
    halo(ctx, p, col, lm * flujo * .16, boca)
    return _luz(ctx, 'farola_' + tipo, p, col, lm * flujo / (4 * math.pi), 30, 'perfil', perfil=perfil, dir=_r(abajo, 4), frente=_r(f, 4), radio=boca)


def bombilla(ctx, p, lumenes=95.0, K=2200, brillo=True):
    """Bombilla de verbena: filamento led de 1 W."""
    col = color(K)
    if brillo:
        halo(ctx, p, col, lumenes / 12.57, .035)
    return _luz(ctx, 'bombilla', p, col, lumenes / (4 * math.pi), 8, 'punto', radio=.03)


def tubo(ctx, p, eje, largo=1.2, lumenes=2600.0, K=4000, brillo=True):
    """Fluorescente o regleta led vista."""
    col = color(K)
    if brillo:
        halo(ctx, p, col, lumenes / 9.3, .05)
    return _luz(ctx, 'tubo', p, col, lumenes / (4 * math.pi), 9, 'tubo', eje=_r(_uni(eje), 4), largo=largo)


def _panel(ctx, n, p, normal, ancho, alto, col, L, dist, sep, brillo):
    nn = _uni(normal)
    q = np.array(p, float) + nn * sep
    if brillo:
        halo(ctx, q, col, L * ancho * alto * brillo, min(ancho, alto) / 2, nn, ancho, alto)
    # intensity de un rectángulo = candelas de frente (luminancia por superficie)
    return _luz(ctx, n, q, col, L * ancho * alto, dist, 'rect', dir=_r(nn, 4), largo=round(ancho, 3), alto=round(alto, 3))


def rotulo(ctx, p, normal, ancho, alto, col=None, K=6500, luminancia=320.0):
    """Rótulo luminoso: su luz sobre la acera. col: RGB medio de lo que brilla (lineal); si no, blanco de K kelvin."""
    if col is None:
        c = color(K)
    else:
        c = np.maximum(np.array(col, float), .02)
        c = _r(c / (c @ LUMA), 4)
    return _panel(ctx, 'rotulo', p, normal, ancho, alto, c, luminancia, 12, .06, .5)


def escaparate(ctx, p, normal, ancho, alto, K=4000, luminancia=170.0):
    """Lo que sale por la luna de un local encendido. p: centro del hueco, en la cara de FUERA del vidrio (el horno lo trata como opaco)."""
    return _panel(ctx, 'escaparate', p, normal, ancho, alto, color(K), luminancia, 14, .05, 0)


def ventana(ctx, p, normal, ancho, alto, K=2900, luminancia=45.0):
    """Ventana de una casa con la luz puesta."""
    return _panel(ctx, 'ventana', p, normal, ancho, alto, color(K), luminancia, 8, .05, 0)


def cruz(ctx, p, normal, lado=.8, luminancia=900.0):
    """Cruz de farmacia: led verde a dos caras."""
    c = _r(np.array([.05, 1.0, .22]) / (np.array([.05, 1.0, .22]) @ LUMA), 4)
    nn = _uni(normal)
    a = _panel(ctx, 'cruz', p, nn, lado, lado, c, luminancia * .55, 10, .12, .8)
    _panel(ctx, 'cruz', p, -nn, lado, lado, c, luminancia * .55, 10, .12, .8)
    return a


def foco(ctx, p, dir, lumenes=900.0, K=3000, angulo=60.0, brillo=False):
    """Proyector o empotrado de techo. angulo: de lado a lado."""
    col = color(K)
    cd = lumenes / (2 * math.pi * (1 - math.cos(math.radians(angulo / 2))) * .75)
    if brillo:
        halo(ctx, p, col, cd * .3, .05, _uni(dir))
    return _luz(ctx, 'foco', p, col, cd, 14, 'foco', dir=_r(_uni(dir), 4), angulo=angulo, radio=.04)


def interior(ctx, p, tipo='local', lumenes=None, K=None):
    """Luz general de una estancia (punto alto, sin halo)."""
    lm, k = dict(local=(5200, 4000), bazar=(9000, 6000), bar=(2600, 2700), casa=(1100, 2700), oficina=(4200, 4000), portal=(900, 3000), esfera=(3600, 2700))[tipo]
    lm, k = lumenes or lm, K or k
    return _luz(ctx, 'interior_' + tipo, p, color(k), lm / (4 * math.pi), 10, 'punto', radio=.12)


# ------------------------------------------------------------------------------------------------ horno (Blender)
def crea(sc, i, L):
    """Lámparas de Cycles de una luz con `horno`. Devuelve la lista de objetos (nombre bake_practical_*, los que limpia bake.py)."""
    import bpy
    from mathutils import Matrix, Vector
    bl = lambda v: Vector((v[0], -v[2], v[1]))                    # noqa: E731  juego → Blender
    forma, I = L.get('forma', 'punto'), float(L.get('intensity', 1.0))
    out = []

    def lampara(tipo, p, energia, base=None):
        ld = bpy.data.lights.new(f'bake_practical_{i}', tipo)
        ld.energy = energia
        ld.color = tuple(L.get('color', (1, 1, 1)))
        if hasattr(ld, 'use_soft_falloff'):
            ld.use_soft_falloff = False
        ob = bpy.data.objects.new(f'bake_practical_{i}', ld)
        ob.matrix_world = (Matrix.Translation(bl(p)) @ base.to_4x4()) if base else Matrix.Translation(bl(p))
        sc.collection.objects.link(ob)
        out.append(ob)
        return ld

    def marco(z, x=None):
        """Base con el eje local +Z en `z` y el X lo más cerca posible de `x`."""
        z = z.normalized()
        x = x if x is not None and abs(x.normalized().dot(z)) < .98 else (Vector((0, 0, 1)).cross(z) if abs(z.z) < .98 else Vector((1, 0, 0)))
        x = (x - z * x.dot(z)).normalized()
        return Matrix((x, z.cross(x), z)).transposed()

    d = L.get('dir')
    if forma == 'tubo':
        n = max(2, int(round(float(L.get('largo', 1.2)) / .35)))
        e = np.array(L.get('eje', (1, 0, 0)), float)
        for k in range(n):
            q = np.array(L['p']) + e * float(L.get('largo', 1.2)) * ((k + .5) / n - .5)
            lampara('POINT', q, 4 * math.pi * I / n).shadow_soft_size = .02
    elif forma == 'rect' and d is not None:
        e = L.get('eje')
        an, al = float(L.get('largo', 1.0)), float(L.get('alto', 1.0))
        ld = lampara('AREA', L['p'], 4 * math.pi * I * (1 / 4), marco(-bl(d), bl(e) if e else None))       # Cycles: P = π·A·L; I = L·A
        ld.shape, ld.size, ld.size_y = 'RECTANGLE', an, al
    elif forma == 'foco' and d is not None:
        ld = lampara('SPOT', L['p'], 4 * math.pi * I, marco(-bl(d)))
        ld.spot_size, ld.spot_blend, ld.shadow_soft_size = math.radians(float(L.get('angulo', 60))), .55, float(L.get('radio', .04))
    elif forma == 'perfil':
        # nodo IES: el nadir de la luminaria es su −Z; C = 90° (hacia delante) es el +Y local
        ld = lampara('POINT', L['p'], 1.0, marco(-bl(d or (0, -1, 0)), bl(L.get('frente', (0, 0, 1))).cross(-bl(d or (0, -1, 0)))))
        ld.shadow_soft_size = float(L.get('radio', .15))
        nombre = 'ies_' + L['perfil']
        t = bpy.data.texts.get(nombre) or bpy.data.texts.new(nombre)
        if not t.as_string().strip():
            t.write(ies(L['perfil']))
        ld.use_nodes = True
        nt = ld.node_tree
        em = nt.nodes.get('Emission') or nt.nodes.new('ShaderNodeEmission')
        nodo = nt.nodes.new('ShaderNodeTexIES')
        nodo.mode, nodo.ies = 'INTERNAL', t
        nodo.inputs['Strength'].default_value = IES_CYCLES * I * 4 * math.pi / 1000.0       # el archivo es de 1000 lm; I = lúmenes/4π
        nt.links.new(nodo.outputs['Fac'], em.inputs['Strength'])
    else:
        lampara('POINT', L['p'], 4 * math.pi * I).shadow_soft_size = float(L.get('radio', .06))
    return out


IES_CYCLES = 177.83          # medido por prueba_fotometria.py: lo que divide Cycles las candelas del archivo
