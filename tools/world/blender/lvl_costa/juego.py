"""Lo que convierte el corte en un escenario: objetos de la calle, salidas, coberturas, cámaras de menú, sondas, sonido y minimapa.

Minimapa suelto:  BDB_MAPA=mp_corte_dia python3 -P tools/world/blender/lvl_costa/juego.py --minimapa salida.png
"""
import math
import os
import subprocess
import sys

if not __package__:                                           # como programa: solo dibuja el minimapa
    sys.path += [os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]), os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))]
    __package__ = 'lvl_costa'

from lvl_costa import datos as D  # noqa: E402
from lvl_costa import ficha  # noqa: E402

if '--minimapa' not in sys.argv:                               # el minimapa se dibuja sin las piezas de Blender
    from lvl_costa import base as b

BATALLA = (2.5, 1.45)
PASEO = -math.atan2(D.ROSADO[1], D.ROSADO[0])                  # giro que pone el eje x de una pieza a lo largo del paseo

# coches: (id, sustituto, x, z, rumbo hacia delante). En cordón miran como circula el anillo: contrario a las agujas del reloj
COCHES = [('mp_coche_03', 'car_hatch_02', -7.2, -102.0, (-.68, .73)), ('mp_coche_01', 'car_sedan_01', 8.9, -110.2, (-.97, .25)), ('mp_coche_02', 'car_hatch_01', -5.2, -94.2, (-.72, .69)),
          ('mp_coche_02', 'car_sedan_02', 15.75, -122.6, (0, 1)), ('mp_coche_03', 'car_hatch_01', 15.7, -127.9, (0, 1)), ('mp_coche_01', 'car_hatch_02', 15.75, -133.6, (0, 1)),
          ('mp_coche_01', 'car_sedan_01', 41.54, -105.99, (-0.874, -0.485)), ('mp_coche_03', 'car_hatch_02', -45.0, -88.1, (.975, .2256)), ('mp_coche_02', 'car_sedan_02', -51.0, -89.5, (.975, .2256))]


# colores de chapa (lineales), en la proporción de la calle: casi la mitad blancos, luego grises, negro, azul y algún rojo
CHAPA = [(.60, .60, .585)] * 4 + [(.42, .43, .44)] * 2 + [(.12, .125, .13), (.022, .023, .026), (.030, .055, .13), (.26, .018, .016), (.30, .27, .22)]
CONTENEDORES = [(12.6, -124.0), (12.6, -125.7)]


def _yaw(d):
    return math.atan2(d[0], d[1])


def _pon(ctx, ids, x, z, yaw=0.0, **k):
    """El primero de `ids` que tenga el kit; las luces de su ficha se declaran solas."""
    for pid in (ids if isinstance(ids, (tuple, list)) else (ids,)):
        if ctx.prop(pid, x, z, yaw, **k):
            if ctx.noche:
                y = float(ctx.suelo(x, z)) if k.get('y') is None else k['y']
                _luces(ctx, pid, x, y, z, yaw)
            return pid
    return None


def _luces(ctx, pid, x, y, z, yaw):
    import fotometria as F
    c, s = math.cos(yaw), math.sin(yaw)
    gira = lambda p: (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)  # noqa: E731
    for L in ctx.kit[pid].get('lights') or ctx.kit[pid].get('luces') or ():
        p = gira(L['pos'])
        if L.get('tipo') in F.FAROLAS:
            r = gira((L.get('rumbo', [0, 1])[0], 0, L.get('rumbo', [0, 1])[1]))
            F.farola(ctx, L['tipo'], (x + p[0], y + p[1], z + p[2]), (r[0], r[2]))


# ------------------------------------------------------------------------------------------------ objetos
def objetos(B, ctx):
    e = D.eje
    # arbolado de los alcorques, con sus raíces y su pinocha
    for i, a in enumerate(D.trazado()['alcorques']):
        pid, otro, giro, esc = a['arbol']
        x, z = a['p']
        ok = _pon(ctx, (pid, otro), x, z, giro, escala=esc)
        if ok and ok.startswith('mp_pino'):
            ctx.prop('mp_pino_peana', x, z, giro, escala=esc)
            ctx.cobertura(x + .55, z + .2, 1, 0, 1.6)           # la pinocha y las hojas del suelo son calcas: suciedad.py
    # coches
    for (pid, otro, x, z, d), t_ in zip(COCHES, (0, 4, 8, 7, 0, 5, 9, 1, 6)):
        if _pon(ctx, (pid, otro), x, z, _yaw(d), apoyo=BATALLA, color=CHAPA[t_]) and ctx.en_caja(x, z, 3):
            n = math.hypot(*d)
            t = (d[1] / n, -d[0] / n)
            for k in (1, -1):
                for s in (-1.1, 1.1):
                    ctx.cobertura(x + t[0] * 1.15 * k + d[0] / n * s, z + t[1] * 1.15 * k + d[1] / n * s, t[0] * k, t[1] * k, 1.35)
    r = __import__('random').Random(7)
    for i in range(20):                                        # aparcamiento central, en batería a los dos lados
        s = -28 + 2.95 * i + 1.47
        for lado, t0, t1 in ((1, 6.0, 2.9), (-1, -4.4, -1.3)):
            if r.random() < (.52 if lado > 0 else .60) or s > 24:
                continue
            a, c = (e(s + .75, t0), e(s + 2.95, t1)) if lado > 0 else (e(s + .75, t0), e(s + 2.95, t1))
            d = (c[0] - a[0], c[1] - a[1])
            m = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            k = r.randrange(3)
            _pon(ctx, (('mp_coche_01', 'mp_coche_02', 'mp_coche_03')[k], ('car_sedan_01', 'car_hatch_01', 'car_sedan_02')[k]), m[0], m[1], _yaw(d) + (math.pi if r.random() < .7 else 0), apoyo=BATALLA, color=CHAPA[0 if k == 2 else r.randrange(len(CHAPA))])
    # farolas, bancos y lo demás de la calle
    dentro = lambda x, z: _yaw((D.ANILLO[0] - x, D.ANILLO[1] - z))  # noqa: E731
    _pon(ctx, 'mp_farola_isla', -3.4, -89.5, dentro(-3.4, -89.5) + math.pi)
    _pon(ctx, 'mp_farola_isla', 24.6, -79.8, PASEO)
    _pon(ctx, 'mp_farola_disco', -18.9, -93.0, 0.0)
    _pon(ctx, 'mp_farola_disco', 12.9, -114.6, 0.0)
    _pon(ctx, 'mp_farola_disco', -6.4, -105.9, 0.0)
    for x, z in ((6.8, -84.9), (21.3, -81.4)):
        if _pon(ctx, ('mp_banco_hormigon', 'bench_park_01'), x, z, PASEO + math.pi):
            ctx.cobertura(x + .1, z + .5, 0, 1, .45)
    _pon(ctx, ('mp_papelera', 'litter_bin_01'), 8.6, -84.6, PASEO)
    _pon(ctx, ('mp_papelera', 'litter_bin_01'), -12.4, -99.3, .6)
    if _pon(ctx, ('mp_contenedor', 'bin_container_green'), 12.6, -124.0, math.pi / 2):
        ctx.cobertura(13.6, -124.0, 1, 0, 1.3)
        ctx.cobertura(12.6, -123.0, 0, 1, 1.3)
    if _pon(ctx, ('mp_contenedor', 'bin_container_green'), 12.6, -125.7, math.pi / 2 + .04):
        ctx.cobertura(12.6, -126.9, 0, -1, 1.3)
    for x, z in ((-19.0, -88.4), (-19.5, -89.9), (-19.0, -91.4), (-17.5, -94.4)):
        _pon(ctx, ('mp_bolardo_cupula', 'bollard_iron_01'), x - .35, z - .15, 0.0)
    _pon(ctx, 'mp_senal_ceda', 13.55, -115.0, math.pi)
    # setos del aparcamiento (a tramos), hilera del arriate y mediana de la avenida
    s = -29.2
    while s < 32:
        if int((s + 29.2) / 6.4 * 4) % 4 != 3:
            x, z = e(s, 8.6)
            if not _pon(ctx, 'mp_seto_1m', x, z, PASEO + (math.pi if int(s) % 2 else 0)):
                ctx.prop('mp_adelfa', x, z, s * 2.1, escala=.40 + .04 * math.sin(s * 3))
        s += 1.0
    for i in range(int(40 / .52)):
        if (i * 7) % 11 not in (3, 4):
            x, z = e(-29.2 + i * .52, 10.52 + .05 * math.sin(i * 2.7))
            ctx.prop('mp_planta_baja' if i % 5 else 'mp_planta_baja_flor', x, z, i * 1.9, escala=.62 + .14 * math.sin(i * 1.3))
    for i in range(18):
        ctx.prop('mp_adelfa' if i % 3 else 'mp_planta_baja', 20.6, -124.6 - i * 3.4, i * 2.4, escala=.55 if i % 3 else 1.0)
    # medialuna: adelfas sueltas y plantas jóvenes en hileras con su gotero
    for x, z, k in ((13.2, -100.2, .85), (15.4, -100.6, .75), (27.5, -98.5, .9)):
        if ctx.prop('mp_adelfa', x, z, x, escala=k):
            ctx.cobertura(x, z - 1.1, 0, -1, 1.2)
    _plantacion(B, ctx)
    _hierbas(ctx)
    _fiesta(B, ctx)


def _plantacion(B, ctx):
    import numpy as np
    huecos = [h['anillo'] for h in ctx.zonas_suelo]
    tierra = D.trazado()['orden']['isla_no']
    for fila, R in enumerate((34.3, 33.1, 31.9, 30.7, 29.5, 28.3)):
        A = np.arange(-49.5, -2.0, math.degrees(.42 / R))
        P = np.array([D.polar(a, R + .05 * math.sin(a * 1.7 + fila) + .03 * math.sin(a * 5.1)) for a in A])
        ok = D.capa_en(P[:, 0], P[:, 1]) == tierra
        for h in huecos:
            for dx, dz in ((0, 0), (.75, 0), (-.75, 0), (0, .75), (0, -.75)):
                ok &= ~D._dentro(h, P[:, 0] + dx, P[:, 1] + dz)
        T = (P[:, 0] - D.ANILLO[0]) * D.ROSADO[1] - (P[:, 1] - D.ANILLO[1]) * D.ROSADO[0]
        ok &= T > 16.5
        i = 0
        while i < len(P):
            if not ok[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(P) and ok[j + 1]:
                j += 1
            if j - i > 3:
                Y = ctx.cota(P[i:j + 1, 0], P[i:j + 1, 1])
                r = b.azar('gotero', fila, i)                  # tubo pardo de 16 mm, medio enterrado y con tramos que ya no se ven
                a = 0
                while a < j - i:
                    c = min(j - i, a + r.randrange(5, 16))
                    if c - a > 1:
                        q = [(float(P[i + k, 0]) + r.uniform(-.018, .018), float(Y[k]) + (-.012 if k in (a, c) else r.uniform(-.004, .004)), float(P[i + k, 1]) + r.uniform(-.018, .018)) for k in range(a, c + 1)]
                        B.tube('plastic', q, .008, seg=5, color=(.115, .072, .046, .8))
                    a = c + r.choice((0, 1, 2, 4))
                for k in range(i, j + 1):
                    if (k + fila) % 3 == 0 and (k * 13 + fila * 5) % 17 > 3:
                        ctx.prop('mp_planta_baja_flor' if (k + fila) % 9 == 0 else 'mp_planta_baja', float(P[k, 0]) + .10, float(P[k, 1]) + .06, k * 2.39, escala=.42 + .22 * abs(math.sin(k * 1.9 + fila)), y=float(Y[k - i]))
            i = j + 1


def _hierbas(ctx):
    """Matas sueltas donde el césped se acaba, al pie de los muretes y en las juntas que nadie barre: rompen la línea entre un suelo y otro."""
    import numpy as np
    r = b.azar('hierbas')
    T = D.trazado()
    ces = next(c['anillo'] for c in T['capas'] if c['id'] == 'cesped_no')[:10]
    L = [(ces[i], ces[i + 1]) for i in range(len(ces) - 1)]
    for a, c in L:
        for _ in range(int(math.dist(a, c) * 3.2)):
            t, d = r.random(), r.gauss(0, .38)
            n = math.dist(a, c)
            x, z = a[0] + (c[0] - a[0]) * t - (c[1] - a[1]) / n * d, a[1] + (c[1] - a[1]) * t + (c[0] - a[0]) / n * d
            if ctx.en_caja(x, z, 8) and not any(D._dentro(h['anillo'], np.array([x]), np.array([z]))[0] for h in ctx.zonas_suelo):
                ctx.prop('grass_tuft_01', x, z, r.uniform(0, 6.28), y=float(ctx.cota(x, z)) - .01, escala=r.uniform(.30, .75))
    for _ in range(46):                                      # la tierra de la medialuna, sobre todo hacia el borde
        x, z = D.polar(r.uniform(-48, 14), 35.0 - abs(r.gauss(0, 1.6)))
        k = D.capa_en(x, z)[0]
        if k >= 0 and T['capas'][k]['mat'] == 'mp_tierra' and not any(D._dentro(h['anillo'], np.array([x]), np.array([z]))[0] for h in ctx.zonas_suelo):
            ctx.prop('grass_tuft_01', x, z, r.uniform(0, 6.28), y=float(ctx.cota(x, z)) - .01, escala=r.uniform(.22, .5))


# ------------------------------------------------------------------------------------------------ la verbena, a medio montar
def _fiesta(B, ctx):
    """Mesas largas con mantel de papel, sillas plegadas en su carro, cajas y bombonas: lo que hay en la plaza la tarde de la fiesta."""
    from lvl_costa import carpinteria as K
    r = b.azar('fiesta')

    def marco(s, t, giro=0.0):
        x, z = D.eje(s, t)
        c, d = math.cos(PASEO + giro), math.sin(PASEO + giro)
        return b.Frame((x, float(ctx.cota(x, z)), z), (c, 0.0, -d), (0.0, 1.0, 0.0), (d, 0.0, c)), x, z, PASEO + giro
    pata, haya = K.liso('#6f7477', .4), (1.75, 1.45, 1.2, 1.0)
    for s, t, g in ((-12.65, 13.92, .04), (-9.35, 13.98, -.05)):      # queda libre el paso de 2 m que da al aparcamiento
        f, x, z, yaw = marco(s, t, g)
        # tablero de 2,20 × 0,70 con mantel de papel que cuelga y se levanta en las puntas
        K.bloque(B, 'mp_madera', f, -1.10, 1.10, .715, .742, -.35, .35, .004, haya, 'u', 1)
        P, U, F = [], [], []
        sec = [(-.375, .56), (-.368, .70), (-.354, .7445), (-.12, .7455), (.12, .7455), (.354, .7445), (.368, .70), (.375, .55)]
        n = 14
        for i in range(n + 1):
            u = -1.14 + 2.28 * i / n
            for j, (w, v) in enumerate(sec):
                h = .018 * math.sin(i * 1.9 + j) if j in (0, 7) else 0.0
                P.append(f.p(u, v + (r.uniform(-.03, .03) if j in (0, 7) else 0), w + h))
                U.append((u, w * 1.4))
        m = len(sec)
        F = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n) for j in range(m - 1)]
        from lvl_costa import esfera_piezas as E
        E.emite(B, 'mp_lona', P, F, U, (.93, .91, .86, 0.0), 'vc', True)
        for a in (-1, 1):                                    # caballetes plegables
            for w in (-.27, .27):
                K.tubo(B, f, [(a * .80, .71, w), (a * .62, .02, w)], .012, pata, 6)
                K.tubo(B, f, [(a * .62, .71, w), (a * .80, .02, w)], .012, pata, 6)
            K.tubo(B, f, [(a * .62, .03, -.27), (a * .62, .03, .27)], .012, pata, 6)
            K.tubo(B, f, [(a * .80, .03, -.27), (a * .80, .03, .27)], .012, pata, 6)
        B.collider_obox(f.p(0, 0, 0), (2.2, .75, .70), yaw, 'wood')
        ctx.cobertura(*[f.p(0, 0, .62)[i] for i in (0, 2)], f.W[0], f.W[2], .75)
        ctx.cobertura(*[f.p(0, 0, -.62)[i] for i in (0, 2)], -f.W[0], -f.W[2], .75)
        # encima: vasos apilados, botellas, servilletas
        for _ in range(7):
            u, w = r.uniform(-1.0, 1.0), r.uniform(-.27, .27)
            c = r.choice(((.05, .11, .05), (.16, .07, .02), (.55, .60, .60), (.27, .030, .018)))
            K.cuerpo(B, [f.p(u, .746 + h, w) for h in (0, .17, .21, .255)], [.034, .034, .013, .013], 8, c, .15, umbra=.7)
        for _ in range(5):
            u, w = r.uniform(-1.0, 1.0), r.uniform(-.27, .27)
            K.cil(B, f, u, .746, w, .034, r.choice((.095, .095, .15)), (.86, .86, .84, .5), 9, 'v', rt=.040, tapas=(False, False), dentro=True)
        K.caja(B, f, .30, .43, .746, .80, -.07, .07, (.90, .89, .85, .85), 'frltk')
        for w, a in ((.78, 0), (-.78, math.pi)):             # sillas de plástico, unas arrimadas y otras apartadas
            for u in (-.75, -.12, .52):
                if r.random() < .16:
                    continue
                d = r.uniform(-.06, .30) * (1 if w > 0 else -1)
                K.silla(B, K.sub(f, u + r.uniform(-.08, .08), 0, w + d, yaw=(math.pi if w > 0 else 0) + r.uniform(-.35, .35)), '#e9e6dd' if s < -11 else '#d9b23a', basta=True)
    # cajas de botellas y bombonas detrás de los puestos
    for s, t, pid, k in ((-24.85, 13.75, 'crate_fruit_02', 2), (-21.75, 14.95, 'crate_fruit_02', 1), (-22.15, 15.05, 'butane_bottle_01', 1), (-21.8, 14.35, 'butane_bottle_01', 1)):
        x, z = D.eje(s, t)
        for i in range(k):
            if ctx.prop(pid, x + .02 * i, z, PASEO + r.uniform(-.25, .25), y=float(ctx.cota(x, z)) + (ctx.kit[pid].get('size') or (0, .28, 0))[1] * i) and pid.startswith('butane') and ctx.en_caja(x, z):
                ctx.cobertura(x, z - .5, 0, -1, .6)
    # carro con las sillas plegadas, entre la tarima y la churrería
    f, x, z, yaw = marco(-25.55, 14.70, 1.50)
    K.caja(B, f, -.62, .62, .12, .16, -.27, .27, pata, 'frltkb')
    for a in (-.52, .52):
        for w in (-.22, .22):
            K.cil(B, f, a, .055, w - .015, .055, .03, (.03, .03, .03, .6), 10, 'w', tapas=(True, True))
        K.tubo(B, f, [(a * 1.12, .14, -.24), (a * 1.12, 1.02, -.24), (a * 1.12, 1.02, .24), (a * 1.12, .14, .24)], .013, pata, 6)
    for i in range(11):
        u = -.50 + i * .098
        q = K.sub(f, u, .16, 0, lad=.10 + r.uniform(-.02, .02))
        K.caja(B, q, -.016, .016, .02, .86, -.21, .21, K.liso('#e9e6dd', .5), 'frltk')
        K.tubo(B, q, [(-.018, .0, -.19), (-.018, .90, -.17), (-.018, .90, .17), (-.018, .0, .19)], .009, K.liso('#9a9d9f', .35), 4)
    B.collider_obox(f.p(0, 0, 0), (1.3, 1.05, .55), yaw, 'metal')
    ctx.cobertura(*[f.p(0, 0, .55)[i] for i in (0, 2)], f.W[0], f.W[2], 1.0)
    ctx.cobertura(*[f.p(0, 0, -.55)[i] for i in (0, 2)], -f.W[0], -f.W[2], 1.0)


# ------------------------------------------------------------------------------------------------ salas y tramos de las sondas de reflexión
def salas(ctx):
    """Cajas de ReflectionProbes.js: exteriores ajustados a fachadas y bordes, y las tres estancias en las que se entra o casi."""
    R = lambda id_, tipo, a, c, p: dict(id=id_, kind=tipo, min=[round(v, 2) for v in a], max=[round(v, 2) for v in c], probe=[round(v, 2) for v in p])  # noqa: E731
    out = [R('acera_oeste', 'plaza', (-22.0, 23.0, -108.5), (4.0, 36.0, -89.5), (-3.5, 24.9, -98.6)),
           R('acera_pinos', 'plaza', (-2.5, 23.1, -117.5), (16.5, 36.2, -101.5), (7.4, 24.9, -108.2)),
           R('calle_norte', 'street', (3.0, 23.4, -140.0), (30.5, 35.7, -114.5), (17.4, 25.3, -121.5)),
           R('medialuna', 'plaza', (-9.0, 23.0, -103.5), (34.0, 37.0, -83.6), (9.2, 25.0, -95.2)),
           R('aparcamiento', 'plaza', (-14.0, 22.4, -88.0), (46.0, 37.0, -59.0), (6.0, 24.6, -80.6))]
    # el bazar está girado con la fachada: la caja es la que cabe dentro
    out.append(R('bazar', 'interior', (-3.4, 24.2, -131.8), (2.4, 27.2, -126.0), (-.5, 25.7, -128.9)))
    cx, cz = 13.95, -90.30
    out.append(R('esfera', 'interior', (cx - 2.7, 23.66, cz - 2.7), (cx + 2.7, 26.9, cz + 2.7), (cx, 25.2, cz)))
    return out


# ------------------------------------------------------------------------------------------------ salidas, cámaras, sondas y sonido
def salidas(ctx):
    x, z = (ctx.ficha.caja[0] + ctx.ficha.caja[2]) / 2, (ctx.ficha.caja[1] + ctx.ficha.caja[3]) / 2 + 2

    def sp(px, pz, hacia=None):
        t = hacia or (x, z)
        return dict(p=[round(px, 2), round(float(ctx.suelo(px, pz)), 3), round(pz, 2)], yaw=round(math.atan2(-(t[0] - px), -(t[1] - pz)), 3))
    return dict(A=[sp(18.6, -122.6), sp(11.3, -118.6), sp(17.6, -117.0), sp(20.0, -112.4)],
                B=[sp(-15.6, -86.6), sp(-19.6, -86.6), sp(-18.4, -97.4), sp(-10.5, -89.0)],
                FFA=[sp(18.0, -121.0), sp(9.8, -117.2), sp(-5.4, -107.6), sp(-16.0, -96.0), sp(-17.6, -87.0), sp(1.5, -85.0), sp(18.9, -82.0), sp(20.8, -101.6), sp(5.0, -101.6), sp(-9.0, -90.0)])


def camaras(ctx):
    y = lambda x, z, h: [x, round(float(ctx.suelo(x, z)) + h, 2), z]  # noqa: E731
    return [dict(frm=y(-14.0, -88.0, 1.9), to=y(-12.2, -90.4, 1.9), target=y(9.0, -100.0, 2.0)),
            dict(frm=y(15.8, -110.4, 2.2), to=y(12.8, -106.4, 2.2), target=y(-8.0, -108.0, 2.6)),
            dict(frm=y(7.8, -82.8, 1.6), to=y(10.4, -83.6, 1.6), target=y(14.0, -90.3, 2.2))]


def _minimapa_aparte():
    """Se dibuja con el Python del sistema: el de Blender no trae PIL."""
    if '--out' not in sys.argv:
        return
    ruta = os.path.join(sys.argv[sys.argv.index('--out') + 1], f'{ficha().id}_minimap.png')
    try:
        r = subprocess.run(['python3', '-P', os.path.abspath(__file__), '--minimapa', ruta], env=dict(os.environ, BDB_MAPA=ficha().id), capture_output=True, text=True, timeout=180)
        print(r.stdout.strip() or '[juego] ' + r.stderr.strip()[-400:])
    except Exception as e:
        print('[juego] sin minimapa:', e)


def construir(B, ctx):
    if D.trazado() is None:
        return
    if not hasattr(ctx, 'cota'):
        ctx.cota = D.altura
    objetos(B, ctx)
    ctx.salidas = salidas(ctx)
    ctx.rooms += salas(ctx)
    ctx.camaras_menu = camaras(ctx)
    for x, z in ((2.0, -103.5), (-13.0, -89.5), (16.5, -117.0), (6.0, -86.0), (-7.0, -108.5), (20.0, -96.0)):
        B.probes.append((x, float(ctx.suelo(x, z)) + 1.6, z))
    # acera al pie de los peldaños: se cubre uno detrás del podio y de la esquina de la isla
    for u in (2.0, 9.0, 16.0, 23.0, 30.0, 37.0):
        ctx.cobertura(-28 + .8202 * u + .5721 * 6.9, -101.1 - .5721 * u + .8202 * 6.9, .5721, .8202, .7)
    _minimapa_aparte()


# ------------------------------------------------------------------------------------------------ minimapa
def minimapa(ruta, ppm=10, ss=2):
    from PIL import Image, ImageDraw, ImageFilter
    f_ = ficha()
    X0, Z0, X1, Z1 = f_.minimapa
    k = ppm * ss
    im = Image.new('RGBA', (int((X1 - X0) * k), int((Z1 - Z0) * k)), (30, 32, 34, 235))
    d = ImageDraw.Draw(im)
    f = lambda q: ((q[0] - X0) * k, (q[1] - Z0) * k)  # noqa: E731
    col = dict(mp_losa=(118, 114, 106), mp_panot=(108, 103, 94), mp_asfalto_viejo=(72, 74, 78), mp_asfalto_parche=(58, 60, 65), mp_tierra=(98, 86, 64), mp_cesped=(66, 84, 50), mp_rosada=(132, 104, 94), mp_rojo=(112, 66, 58))
    import numpy as np
    T = D.trazado()                                          # por muestreo: así manda la misma capa que en la malla
    xs, zs = np.arange(X0, X1, 1 / ppm) + .5 / ppm, np.arange(Z0, Z1, 1 / ppm) + .5 / ppm
    X, Z = np.meshgrid(xs, zs)
    K = D.capa_en(X.ravel(), Z.ravel()).reshape(X.shape)
    tabla = np.array([col.get(c['mat'], (90, 90, 90)) + (235,) for c in T['capas']] + [(30, 32, 34, 235)], np.uint8)
    im = Image.fromarray(tabla[K]).resize(im.size, Image.LANCZOS)
    d = ImageDraw.Draw(im)
    for c, dr, n, per, an, L, _ in T['cebras']:
        for i in range(n):
            o = (c[0] + dr[0] * (per * i + an / 2), c[1] + dr[1] * (per * i + an / 2))
            d.line([f(o), f((o[0] - dr[1] * L, o[1] + dr[0] * L))], fill=(170, 170, 165, 255), width=int(an * k))
    for b_ in T['bordillos']:
        P = b_['linea'] + (b_['linea'][:1] if b_['cerrado'] else [])
        d.line([f(p) for p in P], fill=(150, 146, 136, 255) if not b_['amarillo'] else (178, 148, 78, 255), width=max(2, int(.22 * k)))
    casas = [p['anillos'][0] for p in D.catastro()['partes'] if p['m2'] > 8]
    s = Image.new('L', im.size, 0)
    ds = ImageDraw.Draw(s)
    for r in casas:
        ds.polygon([(x + .8 * k, y + .8 * k) for x, y in map(f, r)], fill=120)
    im.alpha_composite(Image.merge('RGBA', [Image.new('L', im.size, 0)] * 3 + [s.filter(ImageFilter.GaussianBlur(k * .35))]))
    d = ImageDraw.Draw(im)
    for r in casas:
        d.polygon([f(q) for q in r], fill=(196, 200, 203, 245), outline=(84, 88, 92, 255))
    cx, cz = 13.95, -90.30                                   # la Esfera orienta más que nada
    d.ellipse([*f((cx - 3.5, cz - 3.5)), *f((cx + 3.5, cz + 3.5))], fill=(226, 208, 170, 255), outline=(120, 104, 78, 255), width=ss * 2)
    for a in T['alcorques']:
        x, z = a['p']
        r = 1.7 if a['lado'] > 1.1 else 1.1
        d.ellipse([*f((x - r, z - r)), *f((x + r, z + r))], fill=(74, 98, 58, 235))
    if f_.poligono:
        fuera = Image.new('RGBA', im.size, (12, 14, 16, 130))
        ImageDraw.Draw(fuera).polygon([f(p) for p in f_.poligono], fill=(0, 0, 0, 0))
        im.alpha_composite(fuera)
    im = im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    im.save(ruta + '.tmp~', 'PNG', optimize=True)
    os.replace(ruta + '.tmp~', ruta)
    print('[juego] minimapa', ruta, im.size, os.path.getsize(ruta) // 1024, 'kB')


if __name__ == '__main__' and '--minimapa' in sys.argv:
    minimapa(sys.argv[sys.argv.index('--minimapa') + 1])
