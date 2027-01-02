"""Cielos propios de los mapas de la costa, calculados de cero (sin fotos): atmósfera, nubes, estrellas, sierras, mar y pueblo lejano.

    python3 -P tools/world/miami_platja/cielos/hace_cielo.py noche|dia [--prueba] [--sin-nubes] [--mapa <id>] [--gpu <gpu.sh>] [--solo-nubes]

  --solo-nubes  calcula las nubes en la gráfica, las guarda y acaba; la pasada siguiente las aprovecha (así no se retiene el turno de procesador esperando gráfica)

  noche  hora azul del 23 de junio a las 21:45 (sol a −2,8°)          dia  mañana del 15 de septiembre a las 10:15 (sol a 28,4°)
  dia --mapa mp_calas   el mismo día a las 10:45 (sol a 33,5°, por el mar): lo suyo está en PROPIO y en LUGARES

Salida (mismos nombres y formato que process_hdri.py y process_fondo.py), en el borrador:
  assets/env/hdri/<mapa>_sky_2k.hdr   luz e IBL, sin disco solar         <mapa>_fondo_8k.jpg   lo que se ve, log2 por canal, de +90° a −2°
  assets/env/hdri/<mapa>_sky.json     dirección, color e irradiancia     tools/world/_gen/<mapa>_sky_bake_1k.hdr   para el horno

UNIDADES. De día 1 unidad = 15.000 lux, como en los otros mapas. De noche 1 unidad = 25 lux de farola (fotometria.py), con el blanco a 4.800 K,
y el cielo se baja a CIELO_NOCHE unidades: a esa hora daría unos 150 lux y taparía las farolas; así queda con el equilibrio de diez minutos
después, que es cuando se hacen las fotos de hora azul, sin perder el color ni el resplandor del momento.
"""
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(AQUI, '..', '..', '..', '..'))
for p in (AQUI, os.path.join(ROOT, 'tools', 'world'), os.path.join(ROOT, 'tools', 'world', 'blender')):
    sys.path.insert(0, p)
import astros  # noqa: E402
import atmosfera as A  # noqa: E402
import fotometria as F  # noqa: E402
import horizonte as H  # noqa: E402
from hdrio import write_hdr  # noqa: E402

TALLER = os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte')
BORRADOR = os.environ.get('BDB_BORRADOR') or os.path.join(TALLER, 'borrador')
opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv[:-1] else d      # noqa: E731
CUAL = 'noche' if 'noche' in sys.argv else 'dia'
PRUEBA = '--prueba' in sys.argv                        # a un cuarto de resolución
MAPA = opt('--mapa', f'mp_corte_{CUAL}')
TRAB = os.path.join(TALLER, 'luz', 'cielo_' + CUAL + ('' if MAPA.startswith('mp_corte') else '_' + MAPA))
GPU = opt('--gpu', os.environ.get('BDB_GPU') or os.path.join(TALLER, '..', '..', 'gpu.sh'))
# centro de los ejes y rumbo de +x de los mapas que no están en la plaza (docs/maps/miami_platja/PLAN.md §2.1)
LUGARES = dict(mp_calas=dict(centro=(327463.0, 4542290.0), giro=127.0), mp_jaen=dict(centro=(326013.0, 4541009.0), giro=130.0))
# desde dónde se ve el horizonte (ejes de juego): en la plaza, el tablero de la pasarela; en las calas, el paseo (20 m: la línea del mar cae 0,13°)
OJOS = dict(mp_plaza=(18.7, 25.8, 140.0), mp_calas=(0.0, 20.0, 100.0), mp_jaen=(26.0, 27.6, -15.0))
# caja (x0, z0, x1, z1) que ya dibuja la malla del mapa (lvl_costa/cl_fondo.py): dentro no se pinta tierra, solo mar
# (con un quinto número, el suelo de dentro no baja de esa parte de su cota: en el barrio no hay mar que enseñar; lvl_costa/ja_fondo.py)
MALLAS = dict(mp_calas=(-760.0, -1500.0, 400.0, 1500.0), mp_jaen=(-640.0, -860.0, 420.0, 700.0, .8))
OJO = OJOS.get(MAPA, (0.0, 25.0, -103.0))
# hacia dónde se ve el mar limpio: rumbo del centro del claro (grados desde +x hacia +z), medio ancho y transición. En los mapas de prueba no hay ninguno
CLAROS = dict(mp_plaza=(88.5, 32.0, 14.0))
BAJO, ALTO_H = 2.0, 8.0
CIELO_NOCHE = 0.27                                     # irradiancia horizontal del cielo de noche, en unidades del juego
CIELO_DIA = 1.22                                       # el cielo de día, algo por encima del calculado: a la par del de los otros mapas
W = 2048 if PRUEBA else 8192
GAN_DIA = 1 / F._negro(5300.0)                          # de día, la cámara en 5.300 K: el sol de media mañana, cálido pero no de tarde
GAN_DIA = GAN_DIA / (GAN_DIA @ F.LUMA)

CONF = dict(
    noche=dict(
        cuando=(2025, 6, 23, 19.75), aire=dict(turbidez=1.7, ozono=340.0, suelo=.12, estratosfera=1.6), log2=(-9.0, 2.5), viveza=1.20,
        nubes=dict(
            # altocúmulos sueltos hacia el poniente, a contraluz, y cirros altos a los que todavía les llega el sol
            uMapa=[[3.6, 4.15, .30, 9.0], [1.35, 1.9, .12, 22.0]], uForma=[[7.5, .55, 1.7, 3.0], [9.0, .5, 1.5, 11.0]],
            uCirro=[9.6, .36, .46, .55], uCirro2=[7.4, .20, .32, .9], uReparto=[.044, -.999, .22, 60.0])),
    dia=dict(
        cuando=(2025, 9, 15, 8.25), aire=dict(turbidez=2.1, ozono=300.0, suelo=.18), log2=(-5.0, 3.5), viveza=1.02,
        nubes=dict(
            # cúmulos de buen tiempo creciendo sobre las sierras, el mar despejado, y un velo de cirros
            uMapa=[[1.15, 2.35, .30, 42.0], [4.6, 4.95, .22, 7.0]], uForma=[[4.6, .92, 1.0, 5.0], [5.0, .55, 1.8, 23.0]],
            uCirro=[9.8, .32, .50, .35], uCirro2=[8.2, .16, .34, .8], uReparto=[-.60, -.80, .30, 22.0])),
)[CUAL]
# lo que cambia en un mapa respecto a la luz de su momento
PROPIO = dict(
    mp_calas=dict(
        cuando=(2025, 9, 15, 8.75), aire=dict(turbidez=2.1, ozono=300.0, suelo=.16), log2=(-5.0, 3.5), viveza=1.02, calima=4.2, azul=(1.07, 1.19, 1.06),
        foto=((0, 1, 1, 1), (1, 1, 1, 1), (4, .97, 1.02, 1.12), (9, .96, 1.09, 1.25), (20, 1.0, 1.11, 1.19), (35, 1.18, 1.24, 1.22), (90, 1.25, 1.28, 1.22)),
        nubes=dict(
            # cúmulos pequeños de buen tiempo tierra adentro, alguno suelto sobre el mar, y un velo de cirros muy ligero
            uMapa=[[1.05, 2.25, .27, 46.0], [4.6, 4.95, .08, 6.0]], uForma=[[3.4, .90, 1.0, 9.0], [5.0, .55, 1.8, 31.0]],
            uCirro=[9.8, .15, .40, 1.9], uCirro2=[8.2, .08, .30, 2.3], uReparto=[-.96, -.28, .26, 20.0])),
    # 14 de febrero a las 11:00, la mañana después del temporal: aire recién lavado, nubes rotas con claros
    mp_jaen=dict(
        cuando=(2025, 2, 14, 10.0), aire=dict(turbidez=1.55, ozono=330.0, suelo=.14), log2=(-5.0, 3.5), viveza=1.03, calima=1.5, azul=(1.02, 1.07, 1.05),
        nubes=dict(
            # cúmulos rotos a 1.000 m por todo el cielo, con claros anchos y el sol en uno de ellos, restos de la capa media y cirros deshilachados
            uMapa=[[.95, 2.6, .64, 44.0], [3.3, 3.95, .32, 11.0]], uForma=[[2.4, .95, 1.0, 12.0], [6.0, .78, 1.6, 27.0]],
            uCirro=[9.4, .14, .36, 1.2], uCirro2=[7.9, .07, .28, 1.6], uReparto=[-.80, -.60, .04, 16.0])),
)
CONF = CONF | PROPIO.get(MAPA, {})
LUMA = A.LUMA


def cronica(*a):
    print(f'[cielo {CUAL} {time.time() - T0:5.0f} s]', *a, flush=True)


def viveza(c):
    """Un poco más de color que el que saldría en una cámara a secas: exponente sobre la cromaticidad, sin tocar la luminancia."""
    y = np.maximum(c @ LUMA, 1e-12)[..., None]
    q = np.power(np.maximum(c / y, 1e-4), CONF['viveza'])
    return q / (q @ LUMA)[..., None] * y


class Rejilla:
    """Radiancia del cielo en (elevación, |azimut desde el sol|), interpolada. Simétrica respecto al plano del sol."""

    def __init__(self, atm, el_sol):
        self.e = np.radians(np.concatenate([np.linspace(-3, -.3, 10), np.linspace(-.25, 3, 40), 3 + 87 * np.linspace(0, 1, 110)[1:] ** 1.6]))
        self.x = np.linspace(0, 1, 129)
        self.az = math.pi * self.x ** 1.6
        G = np.meshgrid(self.e, self.az, indexing='ij')
        self.L = viveza(np.maximum(A.rgb(atm.cielo(*G, el_sol)), 0))

    def __call__(self, el, azs):
        a = np.abs((np.asarray(azs) + math.pi) % (2 * math.pi) - math.pi)
        i = np.interp(el, self.e, np.arange(len(self.e)))
        return A._bil(self.L, i, (a / math.pi) ** (1 / 1.6) * (len(self.x) - 1))


def main():
    os.makedirs(TRAB, exist_ok=True)
    if MAPA in LUGARES:
        astros.GIRO_X = H.GIRO = LUGARES[MAPA]['giro']
        H.EC, H.NC = LUGARES[MAPA]['centro']
    jd = astros.dia_juliano(*CONF['cuando'])
    alt, azv = astros.sol(jd)
    azj = astros.az_juego(azv)
    a, e = math.radians(azj), math.radians(alt)
    sol = np.array([math.sin(a) * math.cos(e), math.sin(e), -math.cos(a) * math.cos(e)])
    phis = math.atan2(sol[2], sol[0])
    noche = alt < 0
    cronica(f'sol a {alt:.2f}°, azimut verdadero {azv:.2f}°, de juego {azj:.2f}°')
    atm = A.Atmosfera(**CONF['aire'])
    R = Rejilla(atm, e)
    gan = F.GAN if noche else GAN_DIA
    el0, az0 = A.malla(160, 97, 0.0)
    G = np.meshgrid(el0, az0, indexing='ij')
    Eh = A.horizontal(R(*G), el0, az0)                                       # lux del cielo sobre el suelo
    k = (CIELO_NOCHE / ((Eh * gan) @ LUMA) if noche else CIELO_DIA / 15000.0) * gan  # de cd/m² a unidades del juego
    Esol = atm.sol(e) / CIELO_DIA if not noche else np.zeros(3)
    cronica(f'cielo {Eh @ LUMA:.0f} lux, sol {Esol @ LUMA:.0f} lux; escala {k.round(8)}')

    # ---------------------------------------------------------------- irradiancia según la normal, para sierras y suelo
    AZ = np.linspace(0, 2 * math.pi, 37)
    nn = np.stack([np.cos(AZ), 0 * AZ, np.sin(AZ)], -1)                       # normales horizontales; azimut desde el sol
    e2, a2 = np.radians(np.linspace(.5, 89.5, 60)), np.radians(np.arange(2.5, 360, 5))
    G2 = np.meshgrid(e2, a2, indexing='ij')
    D2 = np.stack([np.cos(G2[0]) * np.cos(G2[1]), np.sin(G2[0]), np.cos(G2[0]) * np.sin(G2[1])], -1)
    dw = (np.cos(G2[0]) * (e2[1] - e2[0]) * (a2[1] - a2[0]))[..., None]
    L2 = R(*G2) * dw
    Ev = np.einsum('ijk,nij->nk', L2, np.maximum(np.einsum('ijk,nk->nij', D2, nn), 0))        # paredes verticales
    alb_s = .16
    Ev += alb_s * (Eh + Esol * max(0, math.sin(e))) / 2                       # rebote del terreno

    sol_enu = None if noche else np.array([math.cos(e) * math.sin(math.radians(azv + astros.CONVERGENCIA)), math.cos(e) * math.cos(math.radians(azv + astros.CONVERGENCIA)), math.sin(e)])
    rumbo_sol = math.radians(azv + astros.CONVERGENCIA)

    def E_cielo(n):                                                          # n en ENU de cuadrícula
        up = np.clip(n[..., 2], 0, 1)[..., None]
        r = (np.arctan2(n[..., 0], n[..., 1]) - rumbo_sol) % (2 * math.pi)
        i = r / (2 * math.pi) * 36
        i0 = np.minimum(i.astype(int), 35)
        f = (i - i0)[..., None]
        return (Eh * up ** 2 + (Ev[i0] * (1 - f) + Ev[i0 + 1] * f) * (1 - up ** 2)) * k

    # ---------------------------------------------------------------- tablas de aire: lo que se interpone hasta cada distancia
    nA, nE, nD = 25, 44, 26
    ea = np.radians(np.linspace(0, 1, nE) ** 2 * 93 - 3)
    aa = math.pi * np.linspace(0, 1, nA) ** 1.4
    dd = 2 * 2.0 ** (np.linspace(0, 1, nD) * 8)
    aire, trans = np.zeros((nD, nE, nA, 3)), np.zeros((nD, nE, 3))
    Ga = np.meshgrid(ea, aa, indexing='ij')
    for i, d in enumerate(dd):
        aire[i] = viveza(np.maximum(A.rgb(atm.cielo(*Ga, e, n=60, tmax=d)), 0))
        t = (np.arange(60) + .5) / 60 * d
        h = .03 + t * np.sin(ea)[:, None] + t * t * np.cos(ea)[:, None] ** 2 / (2 * A.R0)
        tau = (atm.medios(h)[2] * (d / 60)).sum(1)
        w = A.SOL[:, None] * A.A_RGB
        trans[i] = np.exp(-tau) @ w / w.sum(0)
    trans = np.clip(trans, 0, 1)

    def en_tabla(tab, el, azs, d):
        x = [np.clip(np.log2(np.maximum(d, 2.0) / 2) / 8, 0, 1) * (nD - 1), np.sqrt(np.clip((np.degrees(el) + 3) / 93, 0, 1)) * (nE - 1)]
        if azs is not None:
            q = np.abs((azs + math.pi) % (2 * math.pi) - math.pi)
            x.append((q / math.pi) ** (1 / 1.4) * (nA - 1))
        i = [np.minimum(v.astype(int), n - 2) for v, n in zip(x, tab.shape)]
        f = [(v - w)[..., None] for v, w in zip(x, i)]
        r = 0
        for m in range(2 ** len(x)):
            b = [(m >> q) & 1 for q in range(len(x))]
            w = 1
            for q in range(len(x)):
                w = w * (f[q] if b[q] else 1 - f[q])
            r = r + tab[tuple(i[q] + b[q] for q in range(len(x)))] * w
        return r

    # a menos de 2 km la tabla se queda corta: de ahí a cero, exponencial
    def t_aire(el, d):
        t = en_tabla(trans, el, None, d)
        return np.where((d < 2)[..., None], t ** (d[..., None] / 2), t)

    def l_aire(el, phi, d):
        v = en_tabla(aire, el, phi - phis, d)
        t2 = en_tabla(trans, el, None, np.maximum(d, 2))
        f = np.where(d < 2, 1, 0)[..., None]
        return np.where(f, v * (1 - t2 ** (d[..., None] / 2)) / np.maximum(1 - t2, 1e-6), v) * k
    cronica('tablas de aire')

    # ---------------------------------------------------------------- fondo limpio
    alto = int(round(W * (90 + BAJO) / 360 / 4)) * 4
    el = np.radians(90 - (np.arange(alto) + .5) / alto * (90 + BAJO))
    phi = ((np.arange(W) + .5) / W - .5) * 2 * math.pi
    cielo = np.empty((alto, W, 3), np.float32)
    for i in range(0, alto, 256):
        cielo[i:i + 256] = R(np.broadcast_to(np.maximum(el[i:i + 256], -.004)[:, None], (len(el[i:i + 256]), W)), np.broadcast_to(phi - phis, (len(el[i:i + 256]), W)))

    if 'azul' in CONF:                                                         # retoque del azul por encima de la calima (sin tocar horizonte ni nubes)
        t = np.clip((np.degrees(el) - 3) / 24, 0, 1)
        cielo *= 1 + (t * t * (3 - 2 * t))[:, None, None] * (np.array(CONF['azul'], np.float32) - 1)

    # ---------------------------------------------------------------- nubes (gráfica)
    L, T = nubes(atm, R, e, sol, Eh, Esol, aire, trans, (nD, nE, nA), alto) if '--sin-nubes' not in sys.argv else (0, np.ones((alto, W), np.float32))
    if noche:
        cielo += estrellas(jd, el, alto, atm) / k.astype(np.float32)
    cielo = (cielo * T[..., None] + L) * k.astype(np.float32)
    cronica('cielo compuesto')

    # ---------------------------------------------------------------- horizonte
    luz = dict(sol=sol_enu, sol_juego=sol, E_sol=lambda h: atm.sol(e, h) / CIELO_DIA * k if not noche else 0, E_cielo=E_cielo, noche=noche, lamparas=1 / F.LUX,
               cielo=lambda q, p: R(q, p - phis) * k, aire=l_aire, trans=t_aire, calima=CONF.get('calima', 1.0))
    pan, cub, _ = H.panorama(W, ALTO_H, BAJO, OJO, luz, 3 if not PRUEBA else 2, claro=CLAROS.get(MAPA), malla=MALLAS.get(MAPA))
    f0 = int(round((90 - ALTO_H) / (90 + BAJO) * alto))
    # el panorama tiene su propio paso vertical: se lleva al del fondo
    y = (ALTO_H - np.degrees(el[f0:])) / (ALTO_H + BAJO) * pan.shape[0] - .5
    y = np.clip(y, 0, pan.shape[0] - 1.001)
    i = y.astype(int)
    f = (y - i)[:, None].astype(np.float32)
    pan, cub = pan[i] * (1 - f[..., None]) + pan[i + 1] * f[..., None], cub[i] * (1 - f) + cub[i + 1] * f
    cielo[f0:] = cielo[f0:] * (1 - cub[..., None]) + pan
    cronica('horizonte')
    escribe(cielo, alto, sol, alt, azj, Esol * k, k, Eh, noche)


def nubes(atm, R, e, sol, Eh, Esol, aire, trans, forma, alto):
    nD, nE, nA = forma
    def guarda(nombre, a):
        q = np.ones(a.shape[:-1] + (4,), np.float32)
        q[..., :3] = a
        q.tofile(os.path.join(TRAB, nombre + '.f32'))
    # sol y claridad del cielo que recibe una nube según la altura del sol allí y la cota
    x = np.linspace(0, 1, 512) * 2 - 1
    mu = np.sign(x) * np.abs(x) ** 2.2
    h = 15 * np.linspace(0, 1, 64) ** 2
    Hh, Mu = np.meshgrid(h, mu, indexing='ij')
    guarda('sol', A.rgb(atm.T(Hh, Mu) * A.SOL) / (1 if Esol.max() == 0 else CIELO_DIA))
    psi = A.rgb(atm.Psi(Hh, Mu) * A.SOL)
    ref = A.rgb(atm.Psi(np.array(0.0), np.array(math.sin(e))) * A.SOL)
    guarda('amb', psi * ((Eh @ LUMA) / math.pi / (ref @ LUMA)) * .9)
    guarda('aire', aire)
    guarda('trans', trans.transpose(1, 0, 2).transpose(1, 0, 2))
    suelo = .16 * (Eh + Esol * max(0, math.sin(e))) / math.pi
    orden = dict(ancho=W, alto=alto, bajo=BAJO, muestras=2 if PRUEBA else 6,
                 tablas=dict(uSol=dict(archivo='sol.f32', tam=[512, 64]), uAmb=dict(archivo='amb.f32', tam=[512, 64]),
                             uAire=dict(archivo='aire.f32', tam=[nA, nE, nD]), uTrans=dict(archivo='trans.f32', tam=[nE, nD])),
                 uniformes=dict(uSunDir=sol.tolist(), uSuelo=suelo.tolist(), **CONF['nubes']))
    json.dump(orden, open(os.path.join(TRAB, 'orden.json'), 'w'))
    guardadas = os.path.join(TRAB, 'nubes.f32')
    if not os.path.exists(guardadas) or os.path.getsize(guardadas) != alto * W * 16:
        r = subprocess.run(['bash', GPU, 'light', 'node', os.path.join(AQUI, 'nubes.mjs'), TRAB], cwd=ROOT)
        if r.returncode:
            raise SystemExit('no han salido las nubes')
    if '--solo-nubes' in sys.argv:
        raise SystemExit(0)
    q = np.fromfile(os.path.join(TRAB, 'nubes.f32'), np.float32).reshape(alto, W, 4)
    os.remove(os.path.join(TRAB, 'nubes.f32'))
    cronica(f'nubes: cubren {(1 - q[..., 3]).mean() * 100:.0f} %, valores raros {(~np.isfinite(q)).sum()}')
    q = np.nan_to_num(q, nan=0, posinf=0, neginf=0)
    return q[..., :3], q[..., 3]


def estrellas(jd, el, alto, atm):
    """Primeras estrellas, en unidades del juego: brillo relativo de catálogo con la extinción del aire."""
    out = np.zeros((alto, W, 3), np.float32)
    al, az, mag, col = astros.estrellas(jd, astros.PLANETAS_2025_06_23)
    # de aquí a la magnitud 4 hay cientos más: se completan con un reparto al azar que respeta cuántas hay de cada una
    rng = np.random.default_rng(623)
    n = 260
    m = 3.0 + 1.7 * rng.random(n) ** .45
    al = np.r_[al, np.degrees(np.arcsin(rng.random(n)))]
    az, mag = np.r_[az, rng.random(n) * 360], np.r_[mag, m]
    col = np.concatenate([col, [astros.color_estrella(b) for b in rng.normal(.55, .45, n).clip(-.2, 1.7)]])
    paso, g = math.radians(90 + BAJO) / alto, np.arange(-4, 5)
    for a, b, m, c in zip(np.radians(al), np.radians(az), mag, col):
        if a < .05:
            continue
        ph = math.atan2(-math.cos(b), math.sin(b))
        cx, cy = (ph / (2 * math.pi) + .5) * W, (math.pi / 2 - a) / paso
        s = 1.05 if not PRUEBA else .7
        ex = 1 / max(.12, math.cos(a))                                        # en el equirrectangular se ensancha hacia arriba
        i = min(int(4 * ex), 24)
        yy, xx = np.meshgrid(int(cy) + g, int(cx) + np.arange(-i, i + 1), indexing='ij')
        w = np.exp(-(((yy + .5 - cy) / s) ** 2 + ((xx + .5 - cx) / (s * ex)) ** 2) / 2)
        brillo = 1.15 * 10 ** (-.4 * m * .80) * math.exp(-.22 / math.sin(a))    # escala comprimida: la de verdad deja ver solo dos o tres
        ok = (yy >= 0) & (yy < alto)
        np.add.at(out, (yy[ok], xx[ok] % W), (w[ok] * brillo)[:, None] * (c * .6 + .4))
    return out


def escribe(cielo, alto, sol, alt, azj, Esol, k, Eh, noche):
    hd = os.path.join(BORRADOR, 'assets', 'env', 'hdri')
    gen = os.path.join(ROOT, 'tools', 'world', '_gen')
    os.makedirs(hd, exist_ok=True)
    os.makedirs(gen, exist_ok=True)
    lo, hi = CONF['log2']
    foto = cielo
    if 'foto' in CONF:                                     # revelado del fondo que se ve, por altura: no toca la luz que da el cielo (el HDR)
        g = np.array(CONF['foto'], float)
        foto = cielo * np.stack([np.interp(90 - (np.arange(alto) + .5) / alto * (90 + BAJO), g[:, 0], g[:, q]) for q in (1, 2, 3)], -1)[:, None].astype(np.float32)
    v = np.clip((np.log2(np.maximum(foto, 1e-6)) - lo) / (hi - lo), 0, 1) * 255
    rng = np.random.default_rng(7)
    v += (rng.random(v.shape[:2] + (1,), np.float32) - rng.random(v.shape[:2] + (1,), np.float32)) * .5
    nombre = f'{MAPA}_fondo_8k.jpg'
    sal = os.path.join(hd, nombre)
    im = Image.fromarray(np.clip(v + .5, 0, 255).astype(np.uint8))
    if PRUEBA:
        im.save(os.path.join(TRAB, 'prueba_log.png'))
    else:
        im.save(sal + '.tmp', 'JPEG', quality=94, subsampling=0, optimize=True)
        os.replace(sal + '.tmp', sal)

    def reduce(w):
        h = w // 2
        r = np.zeros((h, w, 3), np.float32)
        cx = cielo.reshape(alto, w, W // w, 3).mean(2)
        # filas: media por área entre los bordes de cada una
        ac = np.concatenate([np.zeros((1, w, 3)), np.cumsum(cx, 0, dtype=np.float64)])
        b = np.clip(np.arange(h + 1) * 180 / h / (90 + BAJO) * alto, 0, alto)
        q = b.astype(int)
        A_ = ac[q] + (b - q)[:, None, None] * (ac[np.minimum(q + 1, alto)] - ac[q])
        dif = (b[1:] - b[:-1])[:, None, None]
        n = (dif[:, 0, 0] > .5 * 180 / h / (90 + BAJO) * alto).sum()
        r[:n] = ((A_[1:] - A_[:-1]) / np.maximum(dif, 1e-9))[:n]
        # debajo: el suelo, que se funde con el horizonte en siete grados
        elr = 90 - (np.arange(h) + .5) / h * 180
        dw = np.cos(np.radians(elr)) * np.sin(np.radians(np.maximum(elr, 0))) * (math.pi / h) * (2 * math.pi / w)
        e_cielo = (r[elr > 0] * dw[elr > 0][:, None, None]).sum((0, 1))
        e_tot = e_cielo + Esol * max(0, sol[1])
        suelo = np.array([.20, .17, .14]) * e_tot / math.pi
        if noche:
            suelo = suelo + np.array([1.5, .85, .30]) * .16 * .22 / math.pi      # y lo que devuelven las calles alumbradas
        t = np.clip((-np.radians(elr[n:]) - math.radians(BAJO)) / .10, 0, 1)[:, None, None]
        filo = r[n - 1:n].mean(1, keepdims=True) * .5 + r[n - 1:n] * .5
        r[n:] = filo * (1 - t) + suelo * t
        return r, e_cielo
    r, e_cielo = reduce(2048)
    ruta = os.path.join(hd, f'{MAPA}_sky_2k.hdr')
    if PRUEBA:
        ruta = os.path.join(TRAB, 'prueba_2k.hdr')
    write_hdr(ruta + '.tmp', r)
    os.replace(ruta + '.tmp', ruta)
    if not PRUEBA:
        q = os.path.join(gen, f'{MAPA}_sky_bake_1k.hdr')
        write_hdr(q + '.tmp', reduce(1024)[0])
        os.replace(q + '.tmp', q)
    c = Esol / max(Esol.max(), 1e-9) if not noche else np.array([1.0, .6, .3])
    info = dict(
        source='calculado: tools/world/miami_platja/cielos/hace_cielo.py (relieve: IGN e ICGC, CC BY 4.0)',
        sunAzimuthDeg=round(azj, 3), sunElevationDeg=round(alt, 3), sunDirection=[round(float(v), 5) for v in sol],
        sunColorHdri=[round(float(v), 4) for v in c], sunIrradiance=[round(float(v), 3) for v in Esol],
        skyIrradianceHorizontal=[round(float(v), 4) for v in e_cielo],
        sunToSkyRatio=round(float((Esol @ LUMA) * max(0, sol[1]) / (e_cielo @ LUMA)), 3),
        horizon=[round(float(v), 4) for v in r[505:512].mean((0, 1))], zenith=[round(float(v), 4) for v in r[2].mean(0)],
        luxPorUnidad=F.LUX if noche else 15000,
        halo=0.0 if noche else .22,
        fondo=dict(source='el mismo cálculo, a 8K', file=nombre, log2=[lo, hi], bajo=BAJO, corte=[-.0345, -.0325], ganancia=1.0))
    ruta = os.path.join(hd, f'{MAPA}_sky.json') if not PRUEBA else os.path.join(TRAB, 'prueba.json')
    json.dump(info, open(ruta + '.tmp', 'w'), indent=1)
    os.replace(ruta + '.tmp', ruta)
    vista(cielo, alto)
    cronica(json.dumps(info)[:900])
    if not PRUEBA:
        cronica(f'{nombre} {os.path.getsize(sal) / 1e6:.2f} MB, fuera de rango {float((cielo < 2 ** lo).mean()):.4f} / {float((cielo > 2 ** hi).mean()):.5f}')


def vista(cielo, alto):
    """Vistas en perspectiva hacia los cuatro lados, con una curva parecida a la del juego."""
    vw, vh, fov = 960, 540, math.radians(80)
    x = np.tan(fov / 2) * (np.arange(vw) + .5 - vw / 2) / (vw / 2)
    y = -np.tan(fov / 2) * (np.arange(vh) + .5 - vh / 2) / (vw / 2)
    X, Y = np.meshgrid(x, y)
    expo = 1.6 * (1.6 if 'noche' == CUAL else .85)
    hojas = []
    for az in (0, 90, 180, 270):
        for cab in (16,):
            c, s = math.cos(math.radians(cab)), math.sin(math.radians(cab))
            d = np.stack([X, Y * c + s, Y * s * 1.0 - c], -1)                # mira a −z, con la cámara cabeceada
            d = np.stack([X, Y * c + s, -(c - Y * s)], -1)
            a = math.radians(az)
            q = np.stack([d[..., 0] * math.cos(a) - d[..., 2] * math.sin(a), d[..., 1], d[..., 0] * math.sin(a) + d[..., 2] * math.cos(a)], -1)
            q /= np.linalg.norm(q, axis=-1, keepdims=True)
            f = (90 - np.degrees(np.arcsin(q[..., 1]))) / (90 + BAJO) * alto - .5
            g = (np.arctan2(q[..., 2], q[..., 0]) / (2 * math.pi) + .5) * W - .5
            k = f > alto - 2
            im = H._bil(cielo, f, g % (W - 1)) * expo
            im = im * (1 + im / 9) / (1 + im)                               # curva sencilla con hombro
            im = np.where(k[..., None], .02, im)
            hojas.append((np.clip(im, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
    Image.fromarray(np.concatenate([np.concatenate(hojas[:2], 1), np.concatenate(hojas[2:], 1)], 0)).save(os.path.join(TRAB, 'vistas.png'))


T0 = time.time()
if __name__ == '__main__':
    main()
