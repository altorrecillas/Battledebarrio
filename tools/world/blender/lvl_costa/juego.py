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

BATALLA = (2.5, 1.45)
PASEO = -math.atan2(D.ROSADO[1], D.ROSADO[0])                  # giro que pone el eje x de una pieza a lo largo del paseo

# coches: (id, sustituto, x, z, rumbo hacia delante). En cordón miran como circula el anillo: contrario a las agujas del reloj
COCHES = [('mp_coche_03', 'car_hatch_02', -7.2, -102.0, (-.68, .73)), ('mp_coche_01', 'car_sedan_01', 8.9, -110.2, (-.97, .25)), ('mp_coche_02', 'car_hatch_01', -5.2, -94.2, (-.72, .69)),
          ('mp_coche_02', 'car_sedan_02', 15.75, -122.6, (0, 1)), ('mp_coche_03', 'car_hatch_01', 15.7, -127.9, (0, 1)), ('mp_coche_01', 'car_hatch_02', 15.75, -133.6, (0, 1)),
          ('mp_coche_01', 'car_sedan_01', 41.54, -105.99, (-0.874, -0.485)), ('mp_coche_03', 'car_hatch_02', -45.0, -88.1, (.975, .2256)), ('mp_coche_02', 'car_sedan_02', -51.0, -89.5, (.975, .2256))]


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
            for j in range(3):
                q, r = giro + 1.2 + j * 2.1, 1.05 + .75 * j
                ctx.prop('mp_pinaza_01', x + r * math.cos(q), z + r * math.sin(q), q * 2.3)
            ctx.cobertura(x + .55, z + .2, 1, 0, 1.6)
        elif ok:
            for j in range(3):
                q = giro + j * 2.2
                ctx.prop('mp_hojas_caidas_01', x + 1.0 * math.cos(q), z + 1.0 * math.sin(q), q, dy=.004)
    for a, r in ((-14.0, 45.28), (-16.5, 45.28), (-19.5, 45.28), (-47.0, 45.28)):      # pinocha y hojas arrimadas al bordillo
        x, z = D.polar(a, r)
        ctx.prop('mp_pinaza_rincon' if a > -20 else 'mp_hojas_caidas_rincon', x, z, _yaw((-math.sin(math.radians(a)), math.cos(math.radians(a)))), y=float(D.calzada(x, z, False)) + .004)
    # coches
    for pid, otro, x, z, d in COCHES:
        if _pon(ctx, (pid, otro), x, z, _yaw(d), apoyo=BATALLA) and ctx.en_caja(x, z, 3):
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
            _pon(ctx, (('mp_coche_01', 'mp_coche_02', 'mp_coche_03')[k], ('car_sedan_01', 'car_hatch_01', 'car_sedan_02')[k]), m[0], m[1], _yaw(d) + (math.pi if r.random() < .7 else 0), apoyo=BATALLA)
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
    for x, z in ((-19.6, -88.4), (-19.6, -89.9), (-19.0, -91.4), (-17.5, -94.4)):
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
                B.tube('plastic', [(float(x), float(y) + .009, float(z)) for (x, z), y in zip(P[i:j + 1], Y)], .009, seg=4, color=(.085, .050, .032, 1))
                for k in range(i, j + 1):
                    if (k + fila) % 3 == 0 and (k * 13 + fila * 5) % 17 > 3:
                        ctx.prop('mp_planta_baja_flor' if (k + fila) % 9 == 0 else 'mp_planta_baja', float(P[k, 0]) + .10, float(P[k, 1]) + .06, k * 2.39, escala=.42 + .22 * abs(math.sin(k * 1.9 + fila)), y=float(Y[k - i]))
            i = j + 1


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
