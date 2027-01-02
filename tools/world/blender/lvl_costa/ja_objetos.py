"""Barri de Jaén: todo lo suelto. Los obstáculos del trazado (autobús, grúa, camiones, contenedores, puestos, setos, macetones, gaviones, pino caído), cada uno
en su sitio y con sus puntos de cobertura, las vallas de plástico que cierran las calles, farolas, moreras y lo que dejó el temporal.

  piezas del trazado   las da ja_tapias.piezas(): si una se mueve allí, aquí se mueve sola
  cota(x, z)           suelo acabado: la goma dentro de la plaza, aceras y calzadas fuera
Objetos: tools/blender/env/costa_barrio.py, costa_bar/verde.py y costa_bar/seto.py. Lo que el kit todavía no tenga sale como volumen liso de la misma medida: nunca falta una cobertura.
"""
import math
from functools import lru_cache

from . import base as b
from . import ja_calles as C
from . import ja_plaza as Z
from . import ja_temporal
from .ja_tapias import piezas

PI = math.pi
CHAPA = [(.62, .62, .60), (.20, .21, .22), (.50, .51, .52), (.030, .055, .13), (.26, .018, .016), (.70, .69, .66), (.10, .16, .15)]
CREMA, GRANATE, VERDE_BUS = [.62, .60, .52], [.24, .030, .036], [.10, .30, .22]
OCRE, AZUL, VERDE, TEJA, GRIS = [.46, .20, .035], [.045, .13, .27], [.045, .17, .10], [.33, .075, .035], [.32, .34, .34]
LONA = [[.036, .105, .215], [.040, .140, .085], [.47, .41, .29], [.20, .032, .032], [.20, .215, .225], [.37, .185, .042]]      # azul, verde, crema, granate, gris y ocre
LONA_CAMION = [[.74, .74, .71], [.05, .13, .26], [.34, .35, .36], [.045, .17, .10]]
BARRERA = [[.40, .58, .38], [.23, .50, .66], [.055, .30, .13], [.74, .74, .71]]
ROJO, VERDE_FLEX = [.50, .03, .025], [.05, .30, .12]
HOJA_OLIVO = [1.20, 1.10, 1.30]
CORRE = {('camion', -46.7, -31.2): (-.30, 0.0)}               # lo que se aparta unos centímetros de su sitio del trazado: aquí, para cerrar la rendija con la tapia
LIBRE = [(5.5, 8.5, -10.6, -4.0), (11.6, 13.2, -10.8, -8.4)]  # (x0, x1, z0, z1) donde no cae ninguna menudencia: el paso central y los pies del columpio
MENUDOS = ('mp_cubo_obra', 'mp_palet', 'mp_caixo', 'mp_triangulo', 'mp_ropa_suelo')
MACIZOS = ('mp_rueda_bus',)                                   # la rueda del autobús para balas y pasos hasta que alguien la mueve


@lru_cache(None)
def cota(x, z):
    return float(Z.altura(x, z) if b.dentro_anillos([Z.PLAZA], x, z) else C.altura(x, z))


# ------------------------------------------------------------------------------------------------ geometría de las piezas
class Sitio:
    """Una pieza del trazado: centro, largo (u) y fondo (w) como vectores, y en(u, w) → (x, z)."""

    def __init__(s, p):
        dx, dz = CORRE.get((p.get('clase'), p['x'], p['z']), (0.0, 0.0))
        s.p, s.x, s.z, s.largo, s.fondo, s.alto = p, p['x'] + dx, p['z'] + dz, p['largo'], p['fondo'], p['alto']
        a = math.radians(p['rumbo'])
        s.u, s.w, s.a = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)), a
        s.yaw_z, s.yaw_x = PI / 2 - a, -a                      # giro de un objeto con el largo en z, y con el largo en x

    def en(s, u, w=0.0):
        return s.x + s.u[0] * u + s.w[0] * w, s.z + s.u[1] * u + s.w[1] * w

    def cotas(s, u0=None, u1=None):
        u0, u1 = (-s.largo / 2 if u0 is None else u0), (s.largo / 2 if u1 is None else u1)
        n = max(2, int((u1 - u0) / .8) + 1)
        Y = [cota(*s.en(u0 + (u1 - u0) * i / (n - 1), w * s.fondo * .45)) for i in range(n) for w in (-1, 0, 1)]
        return min(Y), max(Y)


def _dist(q, x, z):
    """Distancia a un contorno cerrado; negativa por dentro."""
    m = 9e9
    for (x0, z0), (x1, z1) in zip(q, q[1:] + q[:1]):
        t = max(0.0, min(1.0, ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / max(1e-9, (x1 - x0) ** 2 + (z1 - z0) ** 2)))
        m = min(m, math.hypot(x - x0 - t * (x1 - x0), z - z0 - t * (z1 - z0)))
    return -m if bool(b.dentro_anillos([q], x, z)) else m


def _liso(B, s, mat='mp_metal_pintado', sup='metal'):
    y0, y1 = s.cotas()
    B.obox(mat, (s.x, y0 - .1, s.z), (s.largo, y1 + s.alto - y0 + .1, s.fondo), s.yaw_x, (.8, .8, .78, 1), 'vc')
    B.collider_obox((s.x, y0 - .1, s.z), (s.largo, y1 + s.alto - y0 + .1, s.fondo), s.yaw_x, sup)


def _pon(B, ctx, s, pid, yaw, apoyo=None, mat='mp_metal_pintado', sup='metal', **k):
    """El objeto del kit en el centro de la pieza, o su volumen. A plomo se apoya en lo más bajo de su huella."""
    if pid in ctx.kit:
        return ctx.prop(pid, s.x, s.z, yaw, **(dict(apoyo=apoyo, suelo=cota, y=cota(s.x, s.z)) if apoyo else dict(y=s.cotas()[0] + .01)), **k)
    ctx.prop(pid, s.x, s.z)                                   # para que lo apunte como pendiente
    _liso(B, s, mat, sup)


# ------------------------------------------------------------------------------------------------ vehículos y obra
def autobus(B, ctx, s, i):
    """Cruzado en la avenida: el morro al este y las puertas abiertas a la plaza. Triángulos en las dos manos y la rueda que le quitaron, al lado."""
    yaw = s.yaw_z if math.sin(s.yaw_z) > 0 else s.yaw_z + PI
    _pon(B, ctx, s, 'mp_autobus_averiado', yaw, (5.9, 2.05), color=CREMA)
    f, d = (math.sin(yaw), math.cos(yaw)), (-math.cos(yaw), math.sin(yaw))      # hacia delante y hacia su derecha
    en = lambda a, c: (s.x + f[0] * a + d[0] * c, s.z + f[1] * a + d[1] * c)  # noqa: E731
    suelta(ctx, 'mp_rueda_bus', *en(2.0, 2.35), yaw + .7)
    suelta(ctx, 'mp_cubo_obra', *en(4.0, 2.2), 1.1)
    for p, g in ((en(1.0, 6.6), 0.0), (en(2.6, -7.4), PI), (en(-2.8, 5.4), .4)):
        suelta(ctx, 'mp_triangulo', *p, g)


def camion(B, ctx, s, i):
    largo = s.largo > 7
    yaw = s.yaw_z + (PI if i % 2 else 0.0)
    _pon(B, ctx, s, 'mp_camion_caja' if largo else 'mp_camion_corto', yaw, (4.3, 1.9) if largo else (3.1, 1.9), color=LONA_CAMION[i % 4])


def grua(B, ctx, s, i):
    _pon(B, ctx, s, 'mp_grua_auxilio', s.yaw_z, (4.2, 1.9), color=[.72, .40, .025])


def contenedor(B, ctx, s, i):
    col = [TEJA, OCRE, AZUL, GRIS, VERDE, AZUL][i % 6]
    _pon(B, ctx, s, 'mp_contenedor_obra', s.yaw_z + (PI if i % 2 else 0.0), (5.4, 2.0), color=col)
    r = b.azar('jaen', 'contenedor', i)
    lado = r.choice((-1, 1))
    for k in (-1, 1):                                          # cada cosa en su mitad: dos palés montados uno en otro saltan en cuanto se tocan
        pid, u = r.choice(('mp_cubo_obra', 'mp_palet', 'mp_hojas_caidas_01')), k * r.uniform(.14, .38) * s.largo
        palet = pid == 'mp_palet'
        suelta(ctx, pid, *s.en(u, lado * k * (s.fondo / 2 + (r.uniform(.62, .8) if palet else r.uniform(.35, .6)))), s.yaw_x + r.uniform(-.2, .2) if palet else r.uniform(0, 6.28))


def coche(B, ctx, s, i):
    yaw = s.yaw_z + (PI if i % 3 == 1 else 0.0)
    _pon(B, ctx, s, ('mp_coche_02', 'mp_coche_01', 'mp_coche_03')[i % 3], yaw, (2.5, 1.45), color=[round(v, 3) for v in CHAPA[(i * 2 + 1) % len(CHAPA)]])


def furgoneta(B, ctx, s, i):
    """El furgón del kit viene sin colisión: caja, cabina y morro, para que las balas paren donde se ve la chapa."""
    yaw = s.yaw_z + (PI if i % 2 else 0.0)
    _pon(B, ctx, s, 'mp_furgon_01', yaw, (3.35, 1.7), color=[round(v, 3) for v in CHAPA[(i * 3) % len(CHAPA)]])
    if 'mp_furgon_01' not in ctx.kit:
        return
    y, f = sum(s.cotas()) / 2, (math.sin(yaw), math.cos(yaw))
    for a0, a1, h0, h1, an in ((-2.56, 1.20, .32, 2.52, 1.96), (1.20, 1.78, .32, 2.02, 1.86), (1.78, 2.52, .28, 1.22, 1.84)):
        m = (a0 + a1) / 2
        B.collider_obox((s.x + f[0] * m, round(y + h0, 3), s.z + f[1] * m), (an, h1 - h0, a1 - a0), round(yaw, 5), 'metal', shoot=True)


def andamio(B, ctx, s, i):
    """Cuerpos de andamio hasta la altura del trazado, con una lona atada por cada lado largo y otra estrecha en cada testero, hasta el suelo: ni se ve ni se entra."""
    y = s.cotas()[0]
    if 'mp_andamio_4m' in ctx.kit:
        h = ctx.kit['mp_andamio_4m']['size'][1]
        n = max(1, round(s.alto / h))
        for k in range(n):
            ctx.prop('mp_andamio_4m', s.x, s.z, s.yaw_x, y=y + .01, dy=k * (s.alto - h) / max(1, n - 1))
    else:
        ctx.prop('mp_andamio_4m', s.x, s.z)                   # para que lo apunte como pendiente
        for u in (-1.95, 0, 1.95):                            # mientras, los pies y dos pisos de tablón
            for w in (-.56, .56):
                x, z = s.en(u, w)
                B.cylinder('mp_metal_pintado', (x, y - .02, z), .024, s.alto + .05, 8, (.62, .63, .64, 1), 'vc', (False, True))
                B.collider_obox((x, y, z), (.05, s.alto, .05), s.yaw_x, 'metal')
        for h in (2.0, 4.0):
            B.obox('mp_madera', (s.x, y + h, s.z), (3.9, .045, 1.06), s.yaw_x, (1, .95, .85, 1), 'vc')
            B.collider_obox((s.x, y + h, s.z), (3.9, .045, 1.06), s.yaw_x, 'wood')
    for w, g in ((.63, 0.0), (-.63, PI)):
        ctx.prop('mp_lona_obra', *s.en(0, w), s.yaw_x + (g if s.w[1] * w * math.cos(s.yaw_x + g) + s.w[0] * w * math.sin(s.yaw_x + g) > 0 else g + PI), y=y, color=LONA[1])
    for sg in (-1, 1):                                        # el oeste era una ratonera para los bots; el este, por simetría
        ctx.prop('mp_lona_obra_corta', *s.en(sg * 2.03), math.atan2(s.u[0] * sg, s.u[1] * sg), y=y, color=LONA[1])


def marquesina(B, ctx, s, i):
    """Abierta a la calzada más cercana."""
    yaw = s.yaw_x
    frente = lambda g: C.en_calzada(s.x + math.sin(g) * 9, s.z + math.cos(g) * 9)[0]  # noqa: E731
    if not frente(yaw) and frente(yaw + PI):
        yaw += PI
    _pon(B, ctx, s, 'mp_marquesina_roja' if s.largo > 5.2 else 'mp_marquesina_corta', yaw, (1.1, s.largo - .6))


def puesto(B, ctx, s, i):
    """Tramos de 3 m, uno detrás de otro, cada uno con su lona."""
    n, r = max(1, round(s.largo / 3)), b.azar('jaen', 'puesto', i)
    c = r.randrange(6)
    for k in range(n):
        x, z = s.en((k + .5) * 3 - n * 1.5)
        pid = 'mp_puesto_plegado' + ('', '_d', '_b', '', '_c', '_d', '_b')[(k + i * 2) % 7]
        g = s.yaw_x + (PI if (k * 7 + i) % 4 < 2 else 0.0)
        if pid not in ctx.kit:
            return _liso(B, s, 'mp_tabla', 'wood')
        ctx.prop(pid, x, z, g, y=cota(x, z), apoyo=(2.1, 2.9), suelo=cota, color=[round(v * r.uniform(.90, 1.12), 3) for v in LONA[(c + k * 2 + (k // 3)) % 6]])


SETOS = ('mp_seto_alto', 'mp_seto_alto_b', 'mp_seto_alto_c', 'mp_seto_alto_d')
CORTEN = (.41, .245, .255)                                     # 'rust' es óxido naranja claro: así queda pardo oscuro, como los filos de la plaza
CODOS = [(-5.3, 15.08, 0.0), (6.1, 14.35, 0.0)]               # donde dos hileras casi se tocan: una mata cerrada las une (rendijas de 30 y 80 cm)


def _llano(x, z, h=.45):
    """Normal del suelo acabado: para tumbar lo que va pegado a él."""
    return [round(v, 4) for v in b.geo.v_norm(((cota(x - h, z) - cota(x + h, z)) / (2 * h), 1.0, (cota(x, z - h) - cota(x, z + h)) / (2 * h)))]


def _arriate(B, x, z, L, A, yaw, y0, canto, t):
    """Jardinera baja de corten: cuatro chapas de doce milímetros y la tierra."""
    ca, sa = math.cos(yaw), math.sin(yaw)
    en = lambda a, c: (x + ca * a + sa * c, z - sa * a + ca * c)  # noqa: E731
    for a, c, la, lc in ((0, A / 2 - .006, L, .012), (0, -A / 2 + .006, L, .012), (L / 2 - .006, 0, .012, A - .024), (-L / 2 + .006, 0, .012, A - .024)):
        q = en(a, c)
        B.obox('rust', (q[0], y0 - .12, q[1]), (la, canto - y0 + .12, lc), yaw, tuple(round(v * t, 3) for v in CORTEN) + (1,), 'vc')
    Q = [en(a, c) for a, c in ((-L / 2, -A / 2), (L / 2, -A / 2), (L / 2, A / 2), (-L / 2, A / 2))]
    b.tapa(B, 'mp_tierra', [Q if b.area(Q) > 0 else Q[::-1]], canto - .05, modo='vc')
    B.collider_obox((x, y0 - .12, z), (L, canto - y0 + .12, A), yaw, 'metal')


def setoalto(B, ctx, s, i):
    """Seto viejo de pitósporo en una jardinera baja de corten. En cuesta, la jardinera baja a escalones de 30 cm. Cada metro es una variante distinta de la de al lado,
    girada a suertes, un poco más alta o más baja; los extremos, redondeados. El trazado llama a algunos de otra manera: valla de obra con lona, ramas y sacas de poda."""
    que = s.p.get('nombre', '')
    if 'lona' in que and 'mp_acopio_lona' in ctx.kit:
        return acopio(B, ctx, s, i)
    if 'poda' in que and 'mp_poda_b' in ctx.kit:
        return poda(B, ctx, s, i)
    n = max(1, round(s.largo))
    paso, k, antes, r = s.largo / n, 0, None, b.azar('jaen', 'seto', i)
    fase = r.uniform(0, 6.28)
    while k < n:
        m = n
        while m > k + 1 and s.cotas(-s.largo / 2 + k * paso, -s.largo / 2 + m * paso)[1] - s.cotas(-s.largo / 2 + k * paso, -s.largo / 2 + m * paso)[0] > .30:
            m -= 1
        u0, u1 = -s.largo / 2 + k * paso, -s.largo / 2 + m * paso
        y0, y1 = s.cotas(u0, u1)
        canto = y1 + .17
        _arriate(B, *s.en((u0 + u1) / 2), u1 - u0 - .01, s.fondo - .03, s.yaw_x, y0, canto, r.uniform(.85, 1.1))
        for j in range(k, m):
            px, pz = s.en(-s.largo / 2 + (j + .5) * paso + r.uniform(-.03, .03), r.uniform(-.03, .03))
            pid = r.choice([q for q in SETOS if q != antes])
            antes = pid
            e = 1.01 + .03 * math.sin(j * 1.15 + fase) + r.uniform(-.01, .03)                        # sube y baja despacio a lo largo de la hilera
            if not ctx.prop(pid, px, pz, s.yaw_x + (PI if r.random() < .5 else 0.0) + r.uniform(-.045, .045), y=canto - .10, escala=max(.985, e) * max(1.0, paso)):
                B.collider_obox((px, canto - .05, pz), (paso, 2.15, 1.12), s.yaw_x, 'grass', shoot=True)
        for u, g in ((u0 + .02, PI), (u1 - .02, 0.0)):        # los testeros, cerrados de hoja
            ctx.prop('mp_seto_alto_fin', *s.en(u), s.yaw_x + g + r.uniform(-.06, .06), y=canto - .10, escala=r.uniform(.98, 1.05))
        k = m
    for lado in (-1, 1):                                      # lo que ha caído al pie
        for j in range(int(s.largo)):
            if r.random() < .58:
                x, z = s.en(-s.largo / 2 + j + r.uniform(.1, .9), lado * (s.fondo / 2 + r.uniform(.12, .42)))
                suelta(ctx, 'mp_seto_pie', x, z, r.uniform(0, 6.28), dy=.006, escala=r.uniform(.75, 1.15), up=_llano(x, z))


def codos(B, ctx):
    for x, z, g in CODOS:
        Y = [cota(x + a, z + c) for a in (-.5, .5) for c in (-.5, .5)]
        _arriate(B, x, z, 1.05, 1.05, g, min(Y), max(Y) + .17, .95)
        ctx.prop('mp_seto_alto_esq', x, z, g, y=max(Y) + .07)


ACOPIOS = {}


def acopio(B, ctx, s, i):
    """«Valla de obra con lona»: el acopio vallado de una obra, macizo de ladrillo por dentro. Cada uno con su color y mirando a un lado."""
    k = ACOPIOS.setdefault(i, len(ACOPIOS))
    ctx.prop('mp_acopio_lona', s.x, s.z, s.yaw_x + (PI if k % 2 else 0.0), y=cota(s.x, s.z), apoyo=(1.0, 5.4), suelo=cota, color=[LONA[0], LONA[2], LONA[1]][k % 3])
    r = b.azar('jaen', 'acopio', i)
    x, z = s.en(r.uniform(-.35, .35) * s.largo, r.choice((-1, 1)) * (s.fondo / 2 + r.uniform(.25, .35)))
    suelta(ctx, 'mp_cubo_obra', x, z, r.uniform(0, 6.28))


def poda(B, ctx, s, i):
    """«Ramas y sacas de poda»: el montón de ramas de pie en una punta y las sacas de la brigada detrás, una contra otra. Por dentro, un bloque macizo de 2,2 m: ni balas ni vista."""
    r = b.azar('jaen', 'poda', i)
    sg = r.choice((-1, 1))
    u = -s.largo / 2 + .94
    x, z = s.en(sg * u)
    ctx.prop('mp_poda_b', x, z, s.yaw_x + r.choice((0, PI)), y=cota(x, z) - .02)
    u += .94
    n = max(1, round((s.largo / 2 - u) / .99))
    for k in range(n):
        x, z = s.en(sg * (u + (k + .5) * (s.largo / 2 - u) / n), r.uniform(-.04, .04))
        v = (i + k) % 2
        g = s.yaw_x + (PI if k % 2 else 0.0) + r.uniform(-.08, .08)
        ctx.prop('mp_saca_poda_b' if v else 'mp_saca_poda', x, z, g, y=cota(x, z) - .01, color=[.58, .55, .47] if v else [.66, .65, .60])
        ctx.prop('mp_poda_a', x, z, r.uniform(0, 6.28), y=cota(x, z), dy=.86 if v else .92, escala=r.uniform(1.0, 1.06))
    y0, y1 = s.cotas()
    B.collider_obox((s.x, y0, s.z), (s.largo - .16, y1 - y0 + 2.20, .88), s.yaw_x, 'wood', shoot=True)
    for _ in range(5):                                        # ramas que se han soltado
        x, z = s.en(r.uniform(-.5, .5) * s.largo, r.choice((-1, 1)) * (s.fondo / 2 + r.uniform(.15, .6)))
        suelta(ctx, r.choice(('mp_rama_caida_b', 'mp_seto_pie', 'mp_seto_pie')), x, z, r.uniform(0, 6.28), dy=.006, up=_llano(x, z))


def murete(B, ctx, s, i):
    n = max(1, round(s.largo / 2))
    for k in range(n):
        x, z = s.en((k + .5) * 2 - n)
        if 'mp_gavion_losa' not in ctx.kit:
            return _liso(B, s, 'mp_hormigon', 'concrete')
        q = [cota(*s.en((k + .5) * 2 - n + a, c)) for a in (-.95, 0, .95) for c in (-.22, .22)]
        ctx.prop('mp_gavion_losa', x, z, s.yaw_x + (PI if (k + i) % 2 else 0.0), y=min(q) + min(.05, (max(q) - min(q)) * .4) - .01)


def maceton(B, ctx, s, i):
    y = s.cotas()[0]
    g = b.azar('jaen', 'maceton', i).uniform(0, 6.28)
    _pon(B, ctx, s, 'mp_maceton_olivo', g, mat='mp_hormigon', sup='concrete')
    ctx.prop('mp_olivo_joven', s.x, s.z, g * 2.3, y=y + 1.20, escala=.94 + .04 * (i % 4), color=HOJA_OLIVO)


def jardinera(B, ctx, s, i):
    if _pon(B, ctx, s, 'mp_jardinera', s.yaw_x, mat='mp_hormigon', sup='concrete', escala=1.06):
        for u, pid, e in ((-.85, 'mp_lavanda', 1.0), (-.25, 'mp_santolina', 1.0), (.35, 'mp_lavanda', .9), (.9, 'mp_lavanda', 1.05)):
            ctx.prop(pid, *s.en(u), u * 5, y=s.cotas()[0] + .96, escala=e)


def banco(B, ctx, s, i):
    _pon(B, ctx, s, 'mp_banco_bloque', s.yaw_x, mat='mp_hormigon', sup='concrete')


def pila(B, ctx, s, i):
    if 'mp_pales_obra' in ctx.kit:
        return _pon(B, ctx, s, 'mp_pales_obra', s.yaw_x)
    for u, g in ((-.62, .03), (.63, PI - .04)):
        x, z = s.en(u)
        ctx.prop('mp_palet_pila', x, z, s.yaw_x + g, y=cota(x, z))
    B.collider_obox((s.x, s.cotas()[0], s.z), (2.48, 1.16, .88), s.yaw_x, 'wood', shoot=True)


def basura(B, ctx, s, i):
    ctx.prop('mp_contenedor', *s.en(-.25), s.yaw_x + .06, y=cota(*s.en(-.25)))
    ctx.prop('cardboard_boxes_01', *s.en(.95, .1), s.yaw_x + 1.4, y=cota(*s.en(.95, .1)), escala=.8)
    suelta(ctx, 'mp_cajas_fruta', *s.en(.2, 1.15), 2.0)


HACE = dict(autobus=autobus, camion=camion, grua=grua, contenedor=contenedor, coche=coche, furgoneta=furgoneta, andamio=andamio, marquesina=marquesina, puesto=puesto, setoalto=setoalto, murete=murete,
            maceton=maceton, jardinera=jardinera, banco=banco, pila=pila, basura=basura)
# aparcadas por fuera del límite, a la vista: (x, z, rumbo, color). La del centro de salud corta la única línea de tiro de más de 80 m, la de la acera de levante
APARCADAS = [(52.9, 4.0, 90, 4)]
AJENAS = ('mostrador', 'mesa', 'torno', 'estante', 'columna')   # de los interiores y de la pérgola


# ------------------------------------------------------------------------------------------------ árboles
CAIDO = (-22.5, -15.6, PI + .02)                              # pie del cepellón y hacia dónde cayó


def pino_caido(B, ctx):
    """Cepellón, tronco partido y copa: tres objetos con el mismo sitio y la misma inclinación. La copa corta el paso y la vista, pero no las balas.
    Los modelos son de tools/blender/env/costa_temporal.py y el hoyo y la goma rota, de ja_temporal.py (equipo de la plaza)."""
    x, z, g = CAIDO
    f, d = (math.sin(g), math.cos(g)), (math.cos(g), -math.sin(g))
    a, c = cota(x + f[0] * 1.9, z + f[1] * 1.9), cota(x + f[0] * 12.5, z + f[1] * 12.5)
    k = (c - a) / 10.6                                        # el árbol descansa en dos puntos: junto al cepellón y en la copa
    up = b.geo.v_norm((-f[0] * k, 1.0, -f[1] * k))
    y = a - 1.9 * k
    ctx.prop('mp_pino_cepellon', x, z, g, y=y)
    for x0, x1, v0, v1 in ((-1.22, 1.12, 1.30, 1.85), (-1.02, .45, 1.85, 2.15)):       # la tierra de arriba sobresale de la colisión de la pieza: aquí las balas también se clavan en ella
        m = (x0 + x1) / 2
        B.collider_obox([round(x + d[0] * m - f[0] * .12, 3), round(y + v0, 3), round(z + d[1] * m - f[1] * .12, 3)], [round(x1 - x0, 3), round(v1 - v0, 3), .40], round(g, 4), 'dirt', False, True)
    ctx.prop('mp_pino_tronco', x, z, g, y=y, up=[round(v, 4) for v in up])
    ctx.prop('mp_pino_ramaje', x, z, g, y=y, up=[round(v, 4) for v in up], noshoot=True)
    r = b.azar('jaen', 'caido')
    for _ in range(9):
        u, w = r.uniform(3.5, 8.3), r.choice((-1, 1)) * r.uniform(.8, 2.4)
        px, pz = x + f[0] * u + d[0] * w, z + f[1] * u + d[1] * w
        suelta(ctx, r.choice(('mp_rama_caida', 'mp_rama_caida_b', 'mp_pinaza_01', 'mp_pinaza_01')), px, pz, r.uniform(0, 6.28))
    return [(x + d[0] * w + f[0] * u, z + d[1] * w + f[1] * u) for u, w in ((-1, -1.9), (-1, 1.9), (8, 1.9), (8, 5), (15.4, 5), (15.4, -2.4), (8, -2.4))]


def arboles(ctx, todas):
    """Los pinos que siguen en pie (menos los del pinar, que van con la oficina) y las moreras desmochadas de los alcorques."""
    n = 0
    for p in piezas()['piezas']:
        if p.get('clase') == 'tronco' and p['rumbo'] == 0 and not any(math.dist((p['x'], p['z']), q) < 1.5 for q in _pinar()):
            ctx.prop('mp_pino_02' if n % 2 else 'mp_pino_01', p['x'], p['z'], 1.9 * n + .6, y=cota(p['x'], p['z']) - .05, escala=(.80, .78, .74)[n % 3])
            r = b.azar('pinaza', n)
            for _ in range(7):
                a, d = r.uniform(0, 6.28), r.uniform(.5, 3.4)
                suelta(ctx, 'mp_rama_caida_b' if r.random() < .16 else 'mp_pinaza_01', p['x'] + d * math.cos(a), p['z'] + d * math.sin(a), r.uniform(0, 6.28), escala=r.uniform(.9, 1.5))
            n += 1
    for i, q in enumerate(C.ALCORQUES):
        x, z = q[0], q[1]
        if min(_dist(k, x, z) for k in todas) < .35:
            print(f'[ja_objetos] alcorque ({x}, {z}) sin árbol: lo ocupa una pieza del trazado')
            continue
        ctx.prop('mp_morera_invierno_b' if i % 2 else 'mp_morera_invierno', x, z, 2.4 * i, y=cota(x, z) - .03, escala=(1.0, .94, 1.05)[i % 3])


def _pinar():
    from . import ja_edif_sur as S
    return [q[:2] for q in getattr(S, 'PINOS', ())]


# ------------------------------------------------------------------------------------------------ calle
# por dónde corre la obra: líneas de barrera justo por fuera del límite, donde la calle quedaría abierta
CORTES = [[(-51.6, -66.7), (-39.4, -66.7)], [(-44.3, -26.4), (-44.3, 12.6)], [(23.0, -56.7), (54.0, -53.7)], [(49.2, -19.6), (49.2, 10.8)], [(11.2, 34.2), (24.0, 31.7), (41.5, 32.9)], [(60.1, -27.2), (59.3, -21.9), (49.2, -19.9)],
          [(61.1, 21.0), (59.3, 37.4)], [(-56.2, 48.7), (-46.0, 48.7)], [(11.0, 34.3), (6.6, 39.0)]]
# báculos: x, z aproximados (se arriman a 65 cm del bordillo), tipo
FAROLAS = [(28.4, -31.0, 'cana'), (26.9, -15.2, 'cana'), (24.9, 1.6, 'inclinada'), (23.0, 14.6, 'cana'), (38.2, -50.6, 'cana'), (36.9, -12.6, 'cana'), (35.9, 7.6, 'cana'), (-43.0, -24.0, 'cana'), (-42.8, 9.6, 'inclinada'), (-41.2, -56.6, 'cana')]
PAPELERAS = [(20.0, -9.3, 1.5), (43.6, -11.6, -1.5), (-28.6, -25.2, 0.0), (12.8, 27.0, .4), (-38.9, 15.0, .9), (19.7, -36.6, 1.6), (2.0, 17.7, 0.0)]


def suelta(ctx, pid, x, z, yaw=0.0, dy=.004, **k):
    """Menudencia que no estorba: sin colisión, salvo la que tiene bulto; en los pasos estrechos no cae nada. La pinaza no es un objeto sino una calca tendida en el
    suelo (ja_temporal.suelto)."""
    for x0, x1, z0, z1 in LIBRE:
        if x0 < x < x1 and z0 < z < z1:
            if pid in MENUDOS:
                return False
            z = z0 - .05                                      # lo que ya estaba pensado ahí se corre al norte
    if pid == 'mp_pinaza_01' and ja_temporal.suelto(x, z, yaw, k.get('escala', 1.0)):
        return True
    return ctx.prop(pid, x, z, yaw, y=cota(x, z), dy=dy, **({} if pid in MACIZOS else dict(nocol=True)) | k)


def _al_bordillo(x, z):
    """Dónde queda de verdad un báculo de FAROLAS: a 65 cm del bordillo, sobre la acera. (x, z, gradiente)"""
    for _ in range(8):
        e, h = float(C.borde(x, z)), .25
        gx, gz = (float(C.borde(x + h, z)) - float(C.borde(x - h, z))) / (2 * h), (float(C.borde(x, z + h)) - float(C.borde(x, z - h))) / (2 * h)
        s = -1 if C.en_calzada(x, z)[0] else 1
        m = max(.2, math.hypot(gx, gz))
        x, z = x + gx / m * (.65 - s * e) * s, z + gz / m * (.65 - s * e) * s
    return x, z, gx, gz


def cortes(ctx, todas):
    n = 0
    postes = []
    for x, z, t in FAROLAS:                                   # medio módulo (60 cm) más el poste; la inclinada, con su corona de piedras, algo más
        x, z, _, _ = _al_bordillo(x, z)
        postes.append((x, z, .86 if t == 'inclinada' else .74))
    for L in CORTES:
        for (x0, z0), (x1, z1) in zip(L, L[1:]):
            d = math.dist((x0, z0), (x1, z1))
            m = int(d / 1.27)
            r = b.azar('corte', x0, z0)
            c = r.randrange(4)
            for k in range(m):
                t = (k + .5) / m
                if r.random() < .42:
                    c = (c + r.choice((1, 2, 3))) % 4          # van por remesas: cuatro o cinco del mismo color
                x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
                if min(_dist(q, x, z) for q in todas) < .55:
                    continue
                if any(math.hypot(x - q[0], z - q[1]) < q[2] for q in postes):
                    continue
                g = -math.atan2(z1 - z0, x1 - x0) + r.gauss(0, .035) + (PI if r.random() < .5 else 0)
                nx, nz = (z1 - z0) / d, -(x1 - x0) / d
                o = r.gauss(0, .05)
                n += bool(ctx.prop('mp_barrera_plastico', x + nx * o, z + nz * o, g, y=cota(x, z), apoyo=(.44, 1.1), suelo=cota, color=BARRERA[c], noshoot=True))
    return n


def calle(ctx, todas):
    for x, z, t in FAROLAS:
        x, z, gx, gz = _al_bordillo(x, z)
        if min(_dist(q, x, z) for q in todas) < .4:
            print(f'[ja_objetos] farola ({x:.1f}, {z:.1f}) sin sitio')
            continue
        ctx.prop('mp_farola_' + t, x, z, math.atan2(-gx, -gz), y=cota(x, z))
    for x, z, g in PAPELERAS:
        ctx.prop('mp_papelera_perforada', x, z, g, y=cota(x, z))
    r = b.azar('jaen', 'flexibles')
    # balizas: el borde del asfalto pintado y el carril bici
    for L, paso in ((C.al_lado(C.tramo(C.TACT_O, 29.5, 46), 4.6), 1.9), ([(39.9, 3.0), (39.0, 9.0), (37.6, 14.2)], 1.6), ([(40.9, -50.0), (40.4, -41.0), (39.7, -33.0)], 2.0)):
        L = [tuple(p) for p in L]
        for (x0, z0), (x1, z1) in zip(L, L[1:]):
            m = max(1, int(math.dist((x0, z0), (x1, z1)) / paso))
            for k in range(m):
                x, z = x0 + (x1 - x0) * (k + .5) / m, z0 + (z1 - z0) * (k + .5) / m
                if min(_dist(q, x, z) for q in todas) > .5 and r.random() > .12:
                    suelta(ctx, 'mp_bolardo_flexible', x, z, r.uniform(0, 6.28), dy=0.0, color=VERDE_FLEX if x < 20 else ROJO)


def vida(B, ctx, S, todas):
    """Lo que se voló, lo que se quedó a medias y lo que nadie ha vuelto a buscar."""
    r = b.azar('jaen', 'vida')
    gav = [s for s in S if s.p['clase'] == 'murete']
    if gav:                                                   # la bici, apoyada en el gavión más cercano al cráter
        s = min(gav, key=lambda q: math.hypot(q.x + 8, q.z + 2) if Z.b.dentro_anillos([Z.PLAZA], q.x, q.z) else 99)
        lado = 1 if (s.x + 8) * s.w[0] + (s.z + 2) * s.w[1] < 0 else -1
        x, z = s.en(.5, lado * (s.fondo / 2 + .29))
        suelta(ctx, 'mp_bici_nino', x, z, math.atan2(-s.w[0] * lado, -s.w[1] * lado), dy=0.0, color=[.62, .11, .22])
    suelta(ctx, 'mp_pelota', 10.9, -7.7, 1.0, dy=0.0, color=[.80, .55, .03])
    for x, z, g in ((-34.6, -15.0, .6), (15.9, -19.2, 2.0), (39.3, 6.5, 1.0), (-41.0, 29.2, 2.4), (21.9, -47.6, .2)):
        suelta(ctx, 'mp_ropa_suelo', x, z, g)
    for s in S:
        if s.p['clase'] == 'puesto':
            k = -1 if s.w[0] * (s.x + 8) + s.w[1] * (s.z + 2) < 0 else 1
            for u in (-.28, .33):
                suelta(ctx, r.choice(('mp_cajas_fruta', 'mp_cajas_fruta', 'mp_caixo')), *s.en(u * s.largo, k * (s.fondo / 2 + .75)), r.uniform(0, 6.28))
    for x, z, g, n in ((19.9, 6.0, .3, 5), (20.5, 5.4, -.5, 3)):                          # sillas apiladas al lado de un puesto
        for i in range(n):
            suelta(ctx, 'mp_silla_terraza', x + .035 * i * math.sin(g), z + .035 * i * math.cos(g), g + r.uniform(-.02, .02), dy=.085 * i)
    for x, z, pid in ((48.2, -24.0, 'mp_cubo_obra'), (40.4, -23.9, 'mp_cubo_obra'), (35.2, 15.9, 'mp_cubo_obra'), (11.0, 21.6, 'mp_cubo_obra'), (23.6, -27.9, 'mp_palet'), (36.0, -23.7, 'mp_palet'), (31.6, 19.4, 'mp_palet'), (42.2, -23.6, 'cement_sacks_01')):
        if min(_dist(q, x, z) for q in todas) > .25:
            suelta(ctx, pid, x, z, r.uniform(0, 6.28))
    for _ in range(26):                                       # ramas y pinaza por toda la zona, más cuanto más cerca de los pinos
        px, pz = r.choice(((-19.4, 13.5), (-22, -24), (-39.1, -33), (-30, 24), (18, -28), (2, -24)))
        x, z = px + r.gauss(0, 6), pz + r.gauss(0, 5)
        if min(_dist(q, x, z) for q in todas) > .9 and bool(b.dentro_anillos([C.LIMITE], x, z)):
            suelta(ctx, r.choice(('mp_rama_caida', 'mp_rama_caida_b', 'mp_hojas_caidas_01', 'mp_pinaza_01')), x, z, r.uniform(0, 6.28), escala=r.uniform(.8, 1.1))
    for s in S:                                               # hojas arrimadas al pie de lo grande, por el lado de donde venía el aire, y su humedad
        if s.largo >= 3 and s.p['clase'] in ('contenedor', 'puesto', 'setoalto', 'murete'):      # solo contra lo que cierra hasta el suelo
            lado = 1 if s.w[0] * .8 + s.w[1] * .6 < 0 else -1
            for k in range(int(s.largo // 3)):
                x, z = s.en(r.uniform(-.42, .42) * s.largo, lado * (s.fondo / 2 + .05))
                if r.random() < .75:
                    suelta(ctx, 'mp_hojas_caidas_rincon', x, z, math.atan2(s.w[0] * lado, s.w[1] * lado), escala=r.uniform(.6, .95))
        y = cota(s.x, s.z)
        B.wear.append(dict(t='wet', p=(s.x, s.z), r=(s.largo * .62, s.fondo * .8), yaw=s.yaw_x, k=.55, s=r.randrange(1 << 20), y=y))


# ------------------------------------------------------------------------------------------------ coberturas
def coberturas(ctx, suyas, copa):
    """Los puntos del trazado que se cubren con algo de este módulo, más los de la copa y el tronco caídos."""
    n = 0
    for x, _, z, nx, nz, h in piezas()['coberturas']:
        if min(_dist(q, x, z) for q in suyas + [copa]) < 1.3:
            ctx.cover.append(dict(p=[round(x, 2), round(cota(x, z), 2), round(z, 2)], n=[round(nx, 3), 0.0, round(nz, 3)], h=round(h, 2)))
            n += 1
    return n


def construir(B, ctx):
    T = piezas()['piezas']
    salas = [p['poli'] for p in T if p['tipo'] == 'sala']
    S, cuenta = [], {}
    for p in T:
        c = p.get('clase')
        if p['tipo'] != 'pieza' or c in AJENAS or c == 'tronco' or any(bool(b.dentro_anillos([q], p['x'], p['z'])) for q in salas):
            continue
        if c not in HACE:
            print(f'[ja_objetos] pieza sin dueño: {c} en ({p["x"]}, {p["z"]})')
            continue
        s = Sitio(p)
        i = cuenta[c] = cuenta.get(c, -1) + 1
        HACE[c](B, ctx, s, i)
        S.append(s)
    for x, z, rumbo, k in APARCADAS:
        furgoneta(B, ctx, Sitio(dict(x=x, z=z, rumbo=rumbo, largo=5.2, fondo=2.0, alto=2.5, clase='furgoneta')), k)
    suyas = [[tuple(v) for v in s.p['poli']] for s in S]
    codos(B, ctx)
    copa = pino_caido(B, ctx)
    muros = [[tuple(v) for v in p['poli']] for p in T if p['tipo'] == 'muro' or (p['tipo'] == 'edificio' and min(math.hypot(v[0], v[1] + 8) for v in p['poli']) < 75)]
    todas = suyas + [copa] + muros
    arboles(ctx, todas)
    n = cortes(ctx, todas)
    calle(ctx, todas)
    vida(B, ctx, S, todas)
    k = coberturas(ctx, suyas, copa)
    print(f'[ja_objetos] {len(S)} piezas del trazado {dict((a, c + 1) for a, c in cuenta.items())}, {n} barreras, {k} coberturas')
