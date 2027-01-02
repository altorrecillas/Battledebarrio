"""El paseo y la playa de las calas vestidos: todo lo que ha puesto la mano del hombre y no es obra de fábrica.

Casi todo son objetos del kit (tools/blender/env/costa_playa.py): el mapa solo lleva dónde van. Reglas:
  · lo que es cobertura lo coloca cl_juego.py con el trazado en la mano; aquí solo los dos costados del mirador y la jardinera de los bancales, a su medida exacta
  · lo demás no estorba: pegado a un muro o a un seto, fuera de lo que se pisa, o suelto y pequeño; `libre` lo comprueba contra las piezas del trazado
  · la valla del borde va con noshoot: frena a quien se asoma, no las balas
  · nada igual dos veces seguidas: color, giro y postura por pieza (azar repetible)
"""
import math

from . import base as b
from . import cl_plano as P

C = b.hexa                                                 # '#rrggbb' → lineal
# colores de lona y plástico, desvaídos por un verano entero
LONAS = ['#c8452f', '#1f7f92', '#e0a52c', '#2f5d92', '#4f8f63', '#d8d2c0', '#b8556a', '#e07a3c']
TOALLAS = ['#e2664a', '#3fa3b8', '#ecc35c', '#6f9ccf', '#8fbf86', '#dd8ba4', '#f0ead8', '#a98cc4']
PLASTICOS = ['#2c78b0', '#c9402f', '#3f9a5f', '#e2a923', '#d86a9a', '#4aa6b8']
BARCAS = ['#2f78a8', '#2f8f6f', '#c4532f']


def tinte(s, r=None, v=.10):
    """Color lineal de un objeto teñido, con una pizca de diferencia entre piezas."""
    c = C(s)[:3]
    k = 1 + (r.uniform(-v, v) if r else 0)
    return tuple(round(min(1.0, q * k), 4) for q in c)


class Sitio:
    """Dónde hay hueco: las piezas del trazado, la cota de la malla ya hecha y lo que se va poniendo."""

    def __init__(self, ctx):
        self.ctx, self.puestos, self.malos = ctx, [], []
        self.cota = getattr(ctx, 'cota', None) or ctx.suelo
        self.cajas = []
        for c, x, z, rumbo in P.COBERTURAS + [('caseta', 9.5, 143.0, 90)]:
            l, a, _ = P.MEDIDAS[c]
            r = math.radians(rumbo)
            self.cajas.append((x, z, math.sin(r), math.cos(r), l / 2, a / 2))
        q = math.radians(9.9)
        self.cajas.append((-44.4, 74.4, math.cos(q), -math.sin(q), 2.3, .6))      # la jardinera de los bancales, que es PIEZA y no COBERTURA

    def y(self, x, z):
        return float(self.cota(x, z))

    def libre(self, x, z, r):
        """Nada del trazado suelto a menos de r, ni nada puesto aquí."""
        for cx, cz, ux, uz, l, a in self.cajas:
            s, t = (x - cx) * ux + (z - cz) * uz, (x - cx) * uz - (z - cz) * ux
            if math.hypot(max(0, abs(s) - l), max(0, abs(t) - a)) < r:
                return False
        return all(math.hypot(x - q[0], z - q[1]) >= r + q[2] for q in self.puestos)

    def tiende(self, x, z, yaw, ancho, largo):
        """Algo plano tendido en la arena (`largo` corre por la x del objeto): plano que mejor se ajusta al suelo de debajo, levantado lo que asoma el bache más alto."""
        import numpy as np
        s, c = math.sin(yaw), math.cos(yaw)
        Q = [(x + c * a * largo + s * t * ancho, z - s * a * largo + c * t * ancho) for a in (-.47, -.31, -.16, 0, .16, .31, .47) for t in (-.45, -.22, 0, .22, .45)]
        A = np.array([(px - x, pz - z, 1.0) for px, pz in Q])
        Y = np.array([self.y(*q) for q in Q])
        (a, t, y), *_ = np.linalg.lstsq(A, Y, rcond=None)
        n = math.sqrt(1 + a * a + t * t)
        return dict(y=float(y + min(.06, (Y - A @ (a, t, y)).max())), up=[round(float(-a / n), 4), round(1 / n, 4), round(float(-t / n), 4)])

    def pon(self, pid, x, z, yaw=0.0, r=None, ocupa=0.0, **k):
        """r: margen que tiene que haber libre (si no lo hay, no se pone y se apunta); ocupa: radio que se reserva."""
        if r is not None and not self.libre(x, z, r):
            self.malos.append((pid, round(x, 1), round(z, 1)))
            return False
        if 'apoyo' in k:
            k['suelo'] = self.cota
        elif 'y' not in k:
            k['y'] = self.y(x, z)
        if ocupa:
            self.puestos.append((x, z, ocupa))
        return self.ctx.prop(pid, x, z, yaw, **k)


def junto(a, c, t, d, hacia):
    """Punto a `d` de la línea a→c, por el lado del punto `hacia`, y el giro con el que un objeto le da la espalda a esa línea."""
    dx, dz = c[0] - a[0], c[1] - a[1]
    L = math.hypot(dx, dz)
    n = (-dz / L, dx / L)
    if (hacia[0] - a[0]) * n[0] + (hacia[1] - a[1]) * n[1] < 0:
        n = (-n[0], -n[1])
    return a[0] + dx * t + n[0] * d, a[1] + dz * t + n[1] * d, math.atan2(n[0], n[1])


def reparte(L, paso, cierra=False):
    """Puntos cada `paso` a lo largo de una polilínea: (x, z, dx, dz). Con cierra, el paso se ajusta para acabar justo en el último."""
    D = [math.dist(p, q) for p, q in zip(L, L[1:])]
    tot = sum(D)
    n = max(1, round(tot / paso) if cierra else int(tot / paso))
    paso = tot / n if cierra else paso
    out, i, a = [], 0, 0.0
    for k in range(n + 1):
        s = min(k * paso, tot)
        while i < len(D) - 1 and s > a + D[i]:
            a += D[i]
            i += 1
        f = (s - a) / max(D[i], 1e-9)
        p, q = L[i], L[i + 1]
        out.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, (q[0] - p[0]) / max(D[i], 1e-9), (q[1] - p[1]) / max(D[i], 1e-9)))
    return out


def curva(Q, paso):
    """Catmull-Rom por los puntos, remuestreada a paso fijo."""
    Q = [Q[0]] + list(Q) + [Q[-1]]
    out = []
    for i in range(1, len(Q) - 2):
        a, p, q, d = Q[i - 1:i + 3]
        for k in range(12):
            t = k / 12
            out.append(tuple(.5 * (2 * p[j] + (q[j] - a[j]) * t + (2 * a[j] - 5 * p[j] + 4 * q[j] - d[j]) * t * t + (3 * p[j] - a[j] - 3 * q[j] + d[j]) * t ** 3) for j in (0, 1)))
    return reparte(out + [tuple(Q[-2])], paso, True)


def bordes_parterre():
    """Por cada parterre, la arista larga que da al paseo y la que da al mar: [(a, c) paseo], [(a, c) mar]."""
    dentro, fuera = [], []
    for p in P.de_tipo('parterre'):
        a, e, c, d = p['poligono'][:4]
        if math.dist(a, e) < math.dist(e, c):
            a, e, c, d = e, c, d, a
        L = [(a, e), (d, c)]
        m = [((u[0] + v[0]) / 2, (u[1] + v[1]) / 2) for u, v in L]
        eje = ((m[0][0] + m[1][0]) / 2, (m[0][1] + m[1][1]) / 2)
        mira = lambda q: P.rejilla('anda')[P.casilla(eje[0] + (q[0] - eje[0]) * 1.6, eje[1] + (q[1] - eje[1]) * 1.6)]  # noqa: E731
        k = 0 if mira(m[0]) >= mira(m[1]) else 1
        dentro.append(L[k])
        fuera.append(L[1 - k])
    return dentro, fuera


# ------------------------------------------------------------------------------------------------ valla del borde
def _cima(ctx, S, x, z):
    """Lo primero que se pisa bajando del cielo, roca incluida."""
    try:
        from . import cl_terreno
        q = cl_terreno.cima(x, z)
        if q:
            return float(q[0])
    except Exception:
        pass
    return S.y(x, z)


def valla(ctx, S, L, tierra):
    """Tramos de dos metros con el poste clavado donde toca. `tierra`: un punto del lado de quien se asoma; los postes se vencen hacia el otro."""
    Q = reparte(L, 2.0, True)
    dx, dz = Q[len(Q) // 2][2:]
    m = Q[len(Q) // 2]
    if (tierra[0] - m[0]) * -dz + (tierra[1] - m[1]) * dx < 0:          # el frente (−dz, dx) tiene que mirar a tierra
        Q = reparte(L[::-1], 2.0, True)
    Y = [_cima(ctx, S, q[0], q[1]) for q in Q]
    n = 0
    for i, ((x0, z0, *_), (x1, z1, *_)) in enumerate(zip(Q, Q[1:])):
        d = math.hypot(x1 - x0, z1 - z0)
        if abs(Y[i + 1] - Y[i]) > .55 * d:                               # donde la peña da un salto, la valla se corta
            continue
        yaw = math.atan2(-(z1 - z0), x1 - x0)
        t = ((x1 - x0) / d, (Y[i + 1] - Y[i]) / d, (z1 - z0) / d)
        k = math.sqrt(1 + t[1] ** 2)
        up = (-t[0] * t[1] / k, 1 / k, -t[2] * t[1] / k)
        ctx.prop('mp_valla_madera_2m', (x0 + x1) / 2, (z0 + z1) / 2, yaw, y=(Y[i] + Y[i + 1]) / 2 - .02, up=[round(v, 4) for v in up], noshoot=True)
        n += 1
        if i == len(Q) - 2 or abs(Y[min(i + 2, len(Y) - 1)] - Y[i + 1]) > .55 * 2:
            ctx.prop('mp_valla_madera_fin', x1, z1, yaw, y=Y[i + 1] - .02, noshoot=True)
    return n


def cresta(desde, hacia, cota, atras=1.1, paso=.25, tope=40):
    """De un punto de tierra se anda hacia el mar hasta que el suelo baja de `cota`, y se vuelve `atras` metros."""
    d = math.dist(desde, hacia)
    u = ((hacia[0] - desde[0]) / d, (hacia[1] - desde[1]) / d)
    s = 0.0
    while s < tope and float(P.suelo(desde[0] + u[0] * s, desde[1] + u[1] * s)) > cota:
        s += paso
    return desde[0] + u[0] * (s - atras), desde[1] + u[1] * (s - atras)


def vallas(ctx, S):
    n = 0
    # lo alto del acantilado del norte, que se ve desde toda la cala
    L = [cresta((x, 50.0), (x + k, 80.0), h) for x, k, h in ((-19, 0, 17.0), (-14, 0, 17.0), (-8, 0, 16.9), (-2, 0, 16.8), (4, 0, 16.8), (10, 0, 16.7), (16, 2, 16.6), (20, 5, 16.5), (22, 12, 16.4), (22, 22, 16.3))]
    n += valla(ctx, S, L, (0.0, 45.0))
    # por delante de los parterres del sur, donde queda borde que pisar
    _, mar = bordes_parterre()
    L = sorted({(round(q[0], 2), round(q[1], 2)) for a, c in mar for q in (a, c) if q[0] > -10.5 and q[1] > 118}, key=lambda q: q[0])
    J = []
    for p in L:                                                         # cada junta trae dos esquinas: la media, y medio metro hacia el mar
        if J and math.dist(J[-1], p) < 1.2:
            J[-1] = ((J[-1][0] + p[0]) / 2, (J[-1][1] + p[1]) / 2)
        else:
            J.append(p)
    n += valla(ctx, S, [(x + .22, z - .42) for x, z in J], (0.0, 150.0))
    # la peña de la punta sur, sobre el segundo lóbulo
    L = [cresta((8.0, z), (40.0, z + k), h) for z, k, h in ((150.5, 0, 15.6), (155.5, 0, 15.6), (160.5, 0, 15.6), (165.5, 2, 15.4), (169.5, 3, 15.2))]
    n += valla(ctx, S, L, (5.0, 160.0))
    # en el borde del foso de la escalera de Sirenes, detrás de la celosía: cuatro metros de caída que no se ven venir
    n += valla(ctx, S, [(-51.08, 107.95), (-51.08, 111.55)], (-60.0, 110.0))
    return n


# ------------------------------------------------------------------------------------------------ mirador, bancales, pérgolas
def mirador(ctx, S):
    """Los dos costados del trazado (2,00 × 0,60 × 2,30 m) y el catalejo en el rincón: el sitio de en medio queda libre."""
    for z, yaw in ((94.2, 0.0), (97.4, math.pi)):
        ctx.prop('mp_panel_mirador', -50.4, z, yaw, y=float(ctx.suelo(-50.4, z)))
    S.pon('mp_catalejo', -51.18, 96.74, math.radians(97))


def verde(ctx, x, z, y, r, escala, ids=('mp_planta_baja', 'mp_esparto', 'mp_planta_baja_flor')):
    """Una mata baja en una jardinera: no asoma más de un palmo largo por encima del borde."""
    pid = r.choice([i for i in ids if i in ctx.kit] or ids)
    alto = (ctx.kit.get(pid, {}).get('size') or (1, .7, 1))[1]
    ctx.prop(pid, x, z, r.uniform(0, 6.283), y=y, escala=round(escala / alto * r.uniform(.85, 1.15), 3), nocol=True)


def jardineras(ctx, S):
    """La de los bancales, y las plantas de todas las demás, que las coloca cl_juego a la cota que da su misma cuenta."""
    yaw = math.radians(9.9)
    x, z = -44.4, 74.4
    y = float(ctx.suelo(x, z))
    ctx.prop('mp_jardinera_larga', x, z, yaw, y=y)
    r = b.azar('calas', 'bancales')
    for k in range(7):
        s, t = -1.9 + .63 * k, r.uniform(-.25, .25)
        verde(ctx, x + math.cos(yaw) * s + math.sin(yaw) * t, z - math.sin(yaw) * s + math.cos(yaw) * t, y + 1.27, r, .38)
    try:
        from .cl_juego import _baja
    except ImportError:
        _baja = None
    n = 0
    for i, (c, x, z, rumbo) in enumerate(P.COBERTURAS):
        if c not in ('jardinera', 'panel_alto'):
            continue
        l, a, _ = P.MEDIDAS[c]
        q = math.radians(rumbo)
        u, w = (math.sin(q), math.cos(q)), (math.cos(q), -math.sin(q))
        if _baja:
            lo, hi = _baja(ctx, x, z, rumbo, l, a)
            y = lo + min(.12, (hi - lo) * .3)
        else:
            y = float(ctx.suelo(x, z))
        r = b.azar('calas', 'mata', i)
        filas = [(0.0, .93, .36, 4)] if c == 'jardinera' else [(-.48, .41, .42, 3), (.48, .41, .42, 3)]
        for t, h, e, m in filas:
            for k in range(m):
                if r.random() < .14:
                    continue
                s = (k + .5) / m * (l - .5) - (l - .5) / 2 + r.uniform(-.14, .14)
                verde(ctx, x + u[0] * s + w[0] * t, z + u[1] * s + w[1] * t, y + h, r, e)
                n += 1
    return n


def pergolas(ctx, S):
    """En voladizo: el pie sale del seto de la mediana (o de la cabeza del parterre) y los listones rayan el paseo. No quitan paso ni vista."""
    n = 0
    for (x0, z0), (x1, z1) in (((-57.4, 108.0), (-57.4, 117.0)), ((-57.4, 94.75), (-57.4, 103.75)), ((-57.38, 90.0), (-57.02, 81.0))):
        yaw = math.atan2(-(z1 - z0), x1 - x0)
        if math.sin(yaw) < 0:
            yaw += math.pi                                              # el brazo, hacia el mar
        for k in range(3):
            f = (k + .5) / 3
            x, z = x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
            n += bool(ctx.prop('mp_pergola_3m', x, z, yaw, y=float(ctx.suelo(x, z))))
    for z in (58.6, 61.6, 64.6):
        n += bool(ctx.prop('mp_pergola_3m', -24.36, z, -math.pi / 2, y=float(ctx.suelo(-24.5, z))))
    return n


# ------------------------------------------------------------------------------------------------ paseo
TAPIAS = [((-50.0, 123.0), (-45.0, 130.0), (-45, 120)), ((-37.0, 134.0), (-20.0, 137.0), (-28, 125)), ((-20.0, 137.0), (-4.0, 136.5), (-12, 128)), ((-4.0, 136.5), (1.0, 145.0), (8, 138)),
          ((14.15, 147.5), (14.15, 160.0), (8, 153)), ((-73.5, 110.0), (-73.5, 99.0), (-65, 105)), ((-73.5, 131.5), (-73.5, 114.0), (-65, 120)), ((-73.5, 96.0), (-73.25, 84.0), (-65, 90)),
          ((-48.0, 66.0), (-55.0, 71.5), (-46, 76)), ((-57.4, 146.5), (-58.0, 134.0), (-65, 140)), ((-46.4, 37.5), (-46.0, 7.0), (-52, 22)), ((-47.0, 40.25), (-31.0, 40.25), (-38, 50)), ((-23.5, 52.0), (-23.5, 57.0), (-30, 55))]


def paseo(ctx, S):
    r = b.azar('calas', 'paseo')
    # farolas: la base toca la tapia y el brazo sale hacia el paseo
    for k, t in ((0, .62), (1, .22), (1, .80), (2, .62), (3, .55), (4, .45), (5, .5), (6, .35), (7, .55), (8, .55), (9, .45), (10, .42), (10, .80), (11, .42), (12, .5)):
        a, c, h = TAPIAS[k]
        x, z, yaw = junto(a, c, t, .46, h)
        S.pon('mp_farola_corten', x, z, yaw, r=.35, ocupa=.3)
    # balizas al pie de los parterres, alumbrando el suelo
    dentro, _ = bordes_parterre()
    k = 0
    for a, c in dentro:
        L = math.dist(a, c)
        h = (-60, 95) if a[0] < -45 and a[1] < 96 else (-45, 60) if a[1] < 90 else (-20, 135)
        for i in range(max(1, int(L / 4.6))):
            x, z, yaw = junto(a, c, (i + .5) / max(1, int(L / 4.6)), .12, h)
            S.pon('mp_baliza_corten', x, z, yaw, r=.25, ocupa=.15)
            k += 1
    # bolardos en la raya entre calzada y paseo, y en los pasos de la mediana
    for x, z, dx, dz in reparte([(-39.0, 60.5), (-40.9, 69.0), (-43.9, 74.1), (-49.0, 77.8), (-55.2, 79.55)], 1.65):
        S.pon('mp_bolardo_media', x, z, r.uniform(0, 6.28), r=.55, ocupa=.3)
    for x, z in ((-57.4, 105.2), (-57.4, 106.8), (-57.4, 91.7), (-57.4, 93.3), (-57.3, 121.4), (-57.25, 122.9)):
        S.pon('mp_bolardo_media', x, z, r.uniform(0, 6.28), r=.3, ocupa=.3)
    # papeleras, arrimadas; la de la tapia de la hiedra, en el paño limpio junto a la verja
    for k, t, d in ((1, .30, .42), (2, .30, .42), (3, .20, .42), (5, .22, .42), (7, .08, .42), (8, .80, .42), (11, .62, .42), (9, .70, .42)):
        a, c, h = TAPIAS[k]
        x, z, yaw = junto(a, c, t, d, h)
        S.pon('mp_papelera_lamas', x, z, yaw + r.uniform(-.4, .4), r=.3, ocupa=.3)
    S.pon('mp_papelera_lamas', -52.25, 112.6, r.uniform(0, 6), r=.3, ocupa=.3)
    # bancos de listones contra un muro que ya cubre: no dan parapeto nuevo
    for x, z, yaw in ((-24.62, 60.1, -math.pi / 2), (-24.62, 63.1, -math.pi / 2), (-72.92, 90.2, math.pi / 2), (-72.92, 126.4, math.pi / 2)):
        S.pon('mp_banco_listones', x, z, yaw, r=.6, ocupa=.9)
    # rejas de desagüe
    for L in ([(-50.7, 98.28), (-47.7, 98.28)], [(-56.9, 117.75), (-52.9, 117.75)], [(-32.75, 41.5), (-32.75, 44.5)], [(-32.75, 48.0), (-32.75, 51.0)], [(1.9, 138.3), (7.9, 138.3)]):
        n = round(math.dist(*L))
        for i in range(n):
            f = (i + .5) / n
            x, z = L[0][0] + (L[1][0] - L[0][0]) * f, L[0][1] + (L[1][1] - L[0][1]) * f
            S.pon('mp_reja_1m', x, z, math.atan2(-(L[1][1] - L[0][1]), L[1][0] - L[0][0]), apoyo=(.26, .98), dy=.003)
    # señales: arriba de la escalera, contra la celosía; en la bajada al segundo lóbulo, contra el seto; y el panel grande, contra la tapia del aparcamiento
    S.pon('mp_senal_playa', -52.02, 110.4, -math.pi / 2)
    S.pon('mp_senal_playa', 20.2, 145.82, math.pi, r=.3)
    a, c, h = TAPIAS[9]
    x, z, yaw = junto(a, c, .25, .56, h)
    S.pon('mp_panel_info', x, z, yaw, r=.8, ocupa=1.5)


# ------------------------------------------------------------------------------------------------ playa
def grupo(ctx, S, n, x, z, que, hacia=0.0, sombrilla=0):
    """Un corro de septiembre. La sombra de la mañana cae tierra adentro: la sombrilla va del lado del mar y las toallas detrás. Ejes: u, tierra adentro; w, a lo largo de la orilla."""
    r = b.azar('calas', 'grupo', n)
    a = hacia + r.uniform(-.18, .18)
    u, w = (-math.cos(a), math.sin(a)), (math.sin(a), math.cos(a))
    en = lambda s, t: (x + u[0] * s + w[0] * t, z + u[1] * s + w[1] * t)  # noqa: E731
    lar = math.atan2(-u[1], u[0])                                        # giro con el que el largo (x del objeto) corre tierra adentro
    lona = r.sample(LONAS, 2)
    toa = r.sample(TOALLAS, 4)
    pla = r.sample(PLASTICOS, 3)
    if sombrilla:
        S.pon(f'mp_sombrilla_playa_0{sombrilla}', x, z, math.atan2(-u[0], -u[1]) + r.uniform(-.25, .25) + (0 if sombrilla == 2 else .4), r=.25, ocupa=.3, color=tinte(lona[0], r))
    i = 0
    for q in que:
        t, s, l = q[0], q[1], q[2]
        px, pz = en(s + r.uniform(-.10, .10), l + r.uniform(-.10, .10))
        g = r.uniform(-.16, .16)
        if t == 'toalla':
            k = r.choice((1, 1, 2, 2, 3)) if len(q) < 4 else q[3]
            yt = lar + g + (math.pi if r.random() < .5 else 0)
            S.pon(f'mp_toalla_0{k}', px, pz, yt, r=.55, ocupa=.45, dy=.004, **S.tiende(px, pz, yt, *((.95, 1.75), (.9, 1.7), (1.5, 2.0))[k - 1]), **({} if k == 3 else dict(color=tinte(toa[i % 4], r))))
            if r.random() < .7:
                qx, qz = en(s + r.uniform(.9, 1.1), l + r.choice((-.66, .66)))
                S.pon('mp_sandalias', qx, qz, r.uniform(0, 6.28), r=.12, apoyo=(.2, .25), color=tinte(r.choice(PLASTICOS + ['#3a3a3c', '#8a6a48']), r))
            i += 1
        elif t == 'hamaca':
            S.pon('mp_hamaca', px, pz, math.pi + lar + g * .4, r=.6, ocupa=.7, apoyo=(.6, 1.5), color=tinte(lona[1], r))
        elif t == 'silla':
            S.pon('mp_silla_playa', px, pz, math.atan2(-u[0], -u[1]) + g * 2.2, r=.32, ocupa=.35, apoyo=(.5, .5), color=tinte(lona[1], r, .2))
        elif t == 'tienda':
            S.pon('mp_tienda_playa', px, pz, math.atan2(-u[0], -u[1]) + g, r=.9, ocupa=1.1, apoyo=(.9, 1.6), color=tinte(lona[0], r))
        else:
            pid = dict(nevera='mp_nevera_playa', bolsa='mp_bolsa_playa', cubo='mp_cubo_playa', balon='mp_balon_playa', castillo='mp_castillo_arena')[t]
            o = {} if t in ('balon', 'castillo') else dict(color=tinte(pla[i % 3] if t != 'bolsa' else toa[3], r))
            if t != 'balon':
                o['apoyo'] = (.3, .3) if t != 'castillo' else (.5, .5)
            S.pon(pid, px, pz, r.uniform(0, 6.28), r=.20, ocupa=.18, **o)
            i += t in ('nevera', 'cubo')


def playa(ctx, S):
    # pasarela de tablas, del pie de la escalera a la arena mojada
    Q = curva([(8.7, 105.5), (10.19, 104.16), (11.81, 102.99), (13.56, 102.02), (15.41, 101.27), (17.33, 100.75), (22.0, 100.35), (32.0, 100.5), (42.0, 99.9), (50.0, 99.0), (56.0, 99.2), (61.4, 101.1)], 2.0)
    r = b.azar('calas', 'pasarela')
    for i, ((x0, z0, *_), (x1, z1, *_)) in enumerate(zip(Q, Q[1:])):
        x, z = (x0 + x1) / 2, (z0 + z1) / 2
        yaw = math.atan2(-(z1 - z0), x1 - x0) + (math.pi if r.random() < .5 else 0)
        S.pon('mp_pasarela_2m', x, z, yaw, apoyo=(1.2, 1.9), dy=.022 - .010 * r.random(), nocol=True)       # la arena de verdad tiene 3–7 cm de huellas
        S.puestos.append((x, z, .95))
    # las sandalias de quien ha bajado, al pie de la escalera
    for k, (x, z, g) in enumerate(((8.15, 103.6, 2.2), (8.75, 103.25, 1.7), (7.55, 103.95, 2.9), (9.55, 102.35, .6), (7.2, 104.25, 2.4))):
        S.pon('mp_sandalias', x, z, g, apoyo=(.2, .25), color=tinte(('#c9402f', '#2c5f8f', '#3a3a3c', '#e2a923', '#4aa69a')[k], r))
    S.pon('mp_ducha_playa', 19.4, 107.0, math.radians(-160), r=.6, ocupa=.9, apoyo=(1.0, 1.0))
    S.pon('mp_papelera_lamas', 20.9, 103.2, .4, r=.3, ocupa=.3, dy=-.05)
    S.pon('mp_papelera_lamas', 51.9, 148.9, 1.1, r=.3, ocupa=.3, dy=-.05)
    S.pon('mp_torre_vigia', 69.2, 94.6, math.pi / 2, r=.8, ocupa=1.2, dy=-.06, color=tinte('#c8452f'))
    S.pon('mp_senal_playa', 11.9, 106.9, math.radians(-62), r=.5, ocupa=.8, dy=-.08)
    # redes y cabos junto a las barcas
    for k, (x, z) in enumerate(((62.4, 93.3), (42.6, 103.2), (17.9, 103.2), (40.2, 115.6), (67.0, 105.2))):
        S.pon('mp_red_pesca', x, z, 1.3 + 2.1 * k, r=.45, ocupa=.9, apoyo=(.8, 1.1))
    # corros: todos al lado de una roca o de una barca que ya tapa, lejos de por donde se cruza la arena
    g = lambda *a, **k: grupo(ctx, S, *a, **k)  # noqa: E731
    g(1, 47.2, 89.6, [('toalla', 2.0, -.6), ('toalla', 2.1, .65), ('nevera', .7, .75), ('bolsa', 1.0, -1.35), ('cubo', -1.0, .9)], sombrilla=1)
    g(2, 58.9, 84.3, [('toalla', 1.9, .1, 3), ('silla', .9, -1.3), ('nevera', .55, .45), ('balon', -1.5, 1.2)], .1, sombrilla=2)
    g(3, 37.0, 88.6, [('toalla', 1.9, -.5), ('silla', .9, .8), ('bolsa', .45, -.6)], -.2, sombrilla=1)
    g(4, 23.6, 90.2, [('toalla', 1.9, .0, 3), ('bolsa', .7, .9)], .1, sombrilla=2)
    g(5, 46.8, 112.4, [('toalla', 1.9, -.55), ('toalla', 1.95, .6), ('nevera', .6, -1.0), ('silla', .7, 1.5), ('castillo', -1.7, .5), ('cubo', -1.2, 1.1)], sombrilla=2)
    g(6, 60.6, 76.9, [('toalla', 1.9, .5), ('toalla', 2.0, -.7), ('bolsa', .8, 1.3)], .15, sombrilla=1)
    g(7, 46.2, 75.0, [('tienda', .0, .0), ('toalla', -2.35, .7), ('cubo', -1.7, -.9), ('castillo', -2.9, -1.0)], .1)
    g(8, 68.9, 88.9, [('hamaca', 1.45, -.75), ('hamaca', 1.45, .75), ('bolsa', .7, .0)], sombrilla=1)
    g(9, 53.0, 147.0, [('toalla', 1.0, .0), ('nevera', -.2, .8)], .3)
    g(10, 61.4, 157.2, [('toalla', 1.9, .5), ('toalla', 1.9, -.75), ('silla', .5, -1.3), ('nevera', .55, .9), ('balon', -1.0, -1.2)], sombrilla=2)
    g(11, 15.6, 82.3, [('tienda', .0, .0), ('bolsa', -1.3, .9), ('toalla', -1.9, -.4)], -.5)
    g(12, 66.9, 111.6, [('toalla', .0, .0), ('bolsa', 1.1, .5)], .2)
    g(13, 37.6, 76.6, [('toalla', 1.9, .0), ('silla', .8, .9)], .1, sombrilla=2)
    # al otro lado del límite: el quiosco, los vestuarios, las tablas y la red, que se ven y no cambian ni un paso ni una línea de tiro
    S.pon('mp_quiosco_playa', 51.2, 166.6, math.radians(152), ocupa=2.6, dy=-.04, color=tinte('#c8452f'))
    S.pon('mp_vestuario', 44.3, 163.4, math.radians(118), ocupa=2.2, dy=-.04)
    S.pon('mp_tablas_surf', 46.6, 167.8, math.radians(140), ocupa=1.5, dy=-.03)
    S.pon('mp_red_voley', 60.6, 168.2, math.radians(4), ocupa=.5)
    g(14, 62.6, 163.9, [('toalla', 1.9, .5), ('toalla', 1.9, -.7), ('nevera', .6, .8), ('bolsa', .8, -1.3)], sombrilla=1)
    g(15, 57.0, 164.2, [('silla', .2, -.5), ('silla', .1, .5), ('nevera', .1, .0)], .2, sombrilla=0)
    r = b.azar('calas', 'mesas')
    for x, z in ((54.6, 164.0), (54.9, 169.9)):
        S.pon('mp_mesa_terraza', x, z, r.uniform(0, 1.5), ocupa=.5)
        for k in range(3):
            a = k * 2.09 + r.uniform(-.3, .3)
            S.pon('mp_silla_terraza', x + .68 * math.sin(a), z + .68 * math.cos(a), a + math.pi + r.uniform(-.3, .3))


def orilla_limite(paso=.5):
    """El lado del mar del límite, muestreado: [(x, z, nx, nz)…] con la normal hacia fuera, de −z a +z. Sigue a cl_plano.LIMITE si cambia."""
    L, out = P.LIMITE, []
    giro = sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(L, L[1:] + L[:1]))
    for a, c in zip(L, L[1:] + L[:1]):
        d = math.dist(a, c)
        n = ((c[1] - a[1]) / d, -(c[0] - a[0]) / d) if giro > 0 else (-(c[1] - a[1]) / d, (c[0] - a[0]) / d)
        if max(a[0], c[0]) < 62 or n[0] < .25 or min(a[1], c[1]) < 7:
            continue
        k = max(1, round(d / paso))
        out += [(a[0] + (c[0] - a[0]) * q / k, a[1] + (c[1] - a[1]) * q / k, *n) for q in range(k)]
    return sorted(out, key=lambda p: p[1])


def tandas(Q, vale, minimo):
    """Trozos seguidos de Q que cumplen `vale`, de al menos `minimo` puntos."""
    out, t = [], []
    for q in Q + [None]:
        if q is not None and vale(q):
            t.append(q)
        elif t:
            if len(t) >= minimo:
                out.append(t)
            t = []
    return out


SUR = [(43.3, 154.42), (48.0, 161.0), (72.6, 161.0), (75.0, 159.63)]          # el borde sur de la playa (P.LIMITE), de la ladera al agua


def acotado(ctx, S):
    """Donde el límite cruza arena seca (la punta de en medio, con el agua a más de ocho metros) se ve por qué no se pasa: una franja cerrada con estacas y cabo
    mientras se recupera la arena, con carteles y matas recién plantadas. Nada de esto frena ni para balas: el cierre es el límite."""
    n, m = 0, 0
    penas = [(q := p['poligono'], sum(v[0] for v in q) / len(q), sum(v[1] for v in q) / len(q)) for p in P.de_tipo('roca de fondo', 'cresta de roca')]
    en_roca = lambda x, z, k=1.06: any(P.dentro([(cx + (a - cx) * k, cz + (c - cz) * k) for a, c in q], x, z) for q, cx, cz in penas)  # noqa: E731
    # el borde sur de la playa también es arena seca: la misma cuerda, hasta mojarse, delante del quiosco y la red
    sur = []
    for (x0, z0), (x1, z1) in zip(SUR, SUR[1:]):
        d = math.dist((x0, z0), (x1, z1))
        sur += [(x0 + (x1 - x0) * k / round(2 * d), z0 + (z1 - z0) * k / round(2 * d), -(z1 - z0) / d, (x1 - x0) / d) for k in range(round(2 * d))]
    # donde el límite pasa por encima del lomo del espolón ya cierra la roca: la cuerda muere en ella y sigue al otro lado
    for t in [sur] + tandas(orilla_limite(), lambda q: q[1] > 66 and float(P.fondo(q[0] + .15, q[1])) > -.32 and not en_roca(q[0], q[1], .97), 8):
        Q = reparte([(x + nx * .40, z + nz * .40) for x, z, nx, nz in t], 2.7, True)      # el cuerpo ocupa 34 cm: se para antes de rozarla
        Y = [S.y(q[0], q[1]) for q in Q]
        for i, ((x0, z0, *_), (x1, z1, *_)) in enumerate(zip(Q, Q[1:])):
            d = math.hypot(x1 - x0, z1 - z0)
            a = ((x1 - x0) / d, (Y[i + 1] - Y[i]) / d, (z1 - z0) / d)
            k = math.sqrt(1 + a[1] ** 2)
            ctx.prop('mp_acotado_3m', (x0 + x1) / 2, (z0 + z1) / 2, math.atan2(-(z1 - z0), x1 - x0), y=(Y[i] + Y[i + 1]) / 2 - .03, escala=round(d / 3, 3),
                     up=[round(-a[0] * a[1] / k, 4), round(1 / k, 4), round(-a[2] * a[1] / k, 4)], nocol=True)
            n += 1
        ctx.prop('mp_acotado_fin', Q[-1][0], Q[-1][1], 0.0, y=Y[-1] - .03, nocol=True)
        r = b.azar('calas', 'acotado', round(t[0][1]))
        for px, pz in ((72.0, 106.5), (69.5, 139.0)):                                      # carteles por dentro de la cuerda, mirando a quien llega
            x, z, nx, nz = min(t, key=lambda q: math.dist(q[:2], (px, pz)))
            if math.dist((x, z), (px, pz)) < 2:
                S.pon('mp_cartel_arena', x + nx * .95, z + nz * .95, math.atan2(-nx, -nz) + r.uniform(-.14, .14), ocupa=.6, dy=-.04, nocol=True)
        for i in range(0, 0 if t is sur else len(t), 2):                                                     # planteles de mata, en hileras torcidas
            x, z, nx, nz = t[i]
            for f in range(5):
                s = 2.1 + 1.25 * f + r.uniform(-.28, .28)
                px, pz = x + nx * s + r.uniform(-.3, .3), z + nz * s + r.uniform(-.3, .3)
                if r.random() < .52 or float(P.suelo(px, pz)) < .62 or en_roca(px, pz, 1.15) or not S.libre(px, pz, .35):
                    continue
                pid = 'mp_hierba_02' if r.random() < .25 else 'mp_esparto'
                ctx.prop(pid, px, pz, r.uniform(0, 6.28), y=S.y(px, pz) - .03, escala=round(r.uniform(.30, .52) if pid == 'mp_esparto' else r.uniform(1.1, 1.7), 3), nocol=True)
                m += 1
    return n, m


def boyas(ctx, S):
    """La raya amarilla del baño: va justo por fuera del límite, donde hay agua de sobra para flotar. Se corta donde el límite queda en seco (ahí manda `acotado`) y
    delante de la barra del espolón, que casi asoma."""
    n = 0
    Q = orilla_limite(4.0)
    tramos, t, antes = [], [], None
    for x0, z, nx, nz in Q:
        s = 1.1 if z > 68 else 3.0                                      # la punta del espolón tiene penas por fuera de su planta
        while s < 9 and max(float(P.fondo(x0 + nx * s, z + nz * s)), float(P.suelo(x0 + nx * s, z + nz * s))) > -.62:
            s += .4
        p = (x0 + nx * s, z + nz * s)
        if s >= 9 or antes and math.dist(p, antes) > 9:
            if len(t) > 2:
                tramos.append(t)
            t = []
        if s < 9:
            t.append(p)
            antes = p
    if len(t) > 2:
        tramos.append(t)
    r = b.azar('calas', 'boyas')
    for t in tramos:
        for _ in range(3):                                              # la cuerda no hace picos
            t = [t[0]] + [(max(p[0] - .4, (a[0] + 2 * p[0] + c[0]) / 4), (a[1] + 2 * p[1] + c[1]) / 4) for a, p, c in zip(t, t[1:], t[2:])] + [t[-1]]
        Q = reparte(t, 4.0, True)
        for i, q in enumerate(Q):
            if i % 3 == 0 or i == len(Q) - 1:
                a = r.uniform(0, 6.28)
                k = .10 * r.random()
                ctx.prop('mp_boya', q[0], q[1], a, y=round(-.03 * r.random(), 3), up=[round(k * math.sin(a * 3), 3), round(math.sqrt(1 - k * k), 4), round(k * math.cos(a * 3), 3)])
                n += 1
            if i < len(Q) - 1:
                p = Q[i + 1]
                ctx.prop('mp_corchera_4m', (q[0] + p[0]) / 2, (q[1] + p[1]) / 2, math.atan2(-(p[1] - q[1]), p[0] - q[0]) + (math.pi if r.random() < .5 else 0), y=0.0, escala=round(math.dist(p[:2], q[:2]) / 4, 3), nocol=True)
    return n


# ------------------------------------------------------------------------------------------------
def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    n0 = len(ctx.props)
    S = Sitio(ctx)
    mirador(ctx, S)
    m = jardineras(ctx, S)
    pe = pergolas(ctx, S)
    paseo(ctx, S)
    playa(ctx, S)
    v = vallas(ctx, S)
    by = boyas(ctx, S)
    ac, ma = acotado(ctx, S)
    print(f'[paseo] {len(ctx.props) - n0} objetos: {v} tramos de valla, {pe} de pérgola, {m} matas, {by} boyas, {ac} tramos acotados con {ma} matas' + (f'; sin sitio: {S.malos}' if S.malos else ''))
