"""Reparto de las láminas del barrio y cómo se lleva cada pieza a su sitio. Píxeles (x, y, ancho, alto), con y hacia abajo.

Las franjas de todo el ancho repiten en U cada 4 m (512 px por metro); lo demás no repite.
  comun   mp_barrio_*        2048 × 3072, sin teñir, con la oclusión por vértice
  chapa   mp_barrio_chapa_*  2048 × 1024, pintura brillante y mojada; la tiñe el color de la instancia donde alfa = 1
  obra    mp_barrio_obra_*   2048 × 3584, chapa de contenedor, plástico, toldo de rayas y paño de lona (4 × 2 m); igual de teñida. Carteles y ladrillo apilado, sin teñir
  glass   mp_barrio_lunas    1024 × 1024, cristal mojado: arriba ahumado, abajo claro
"""
import numpy as np

TAM = dict(comun=(2048, 3072), chapa=(2048, 1024), obra=(2048, 3584), glass=(1024, 1024))
PXM = 512.0                                                     # píxeles por metro de las franjas
COMUN = dict(
    galva=(0, 0, 2048, 256), azulgris=(0, 256, 2048, 160), rojo=(0, 416, 2048, 224), madera=(0, 640, 2048, 256), tablero=(0, 896, 2048, 256), damero=(0, 1152, 2048, 192),
    gavion=(0, 1344, 2048, 384), oscuro=(0, 1728, 2048, 192), losa=(0, 1920, 2048, 128), vinilo=(0, 2048, 2048, 256),
    mapa=(0, 2304, 640, 768), tierra=(640, 2304, 512, 512), caucho=(1152, 2304, 256, 256), asiento=(1408, 2304, 320, 320), suelo=(1728, 2304, 320, 320),
    panel=(1152, 2560, 256, 256), perforada=(1408, 2624, 320, 448), cartel=(1728, 2624, 320, 224), destino=(1728, 2848, 320, 64), tela=(1728, 2912, 320, 160),
    muestras=(640, 2816, 512, 256), rojiblanco=(1152, 2816, 256, 128), avispa=(1152, 2944, 256, 128),
)
CHAPA = dict(chapa=(0, 0, 2048, 1024))
OBRA = dict(contenedor=(0, 0, 2048, 1024), plastico=(0, 1024, 2048, 512), toldo=(0, 1536, 2048, 512), lona=(0, 2048, 2048, 1024), rotulos=(0, 3072, 1024, 512), ladrillo=(1024, 3072, 1024, 512))
GLASS = dict(ahumado=(0, 0, 1024, 512), claro=(0, 512, 1024, 512))
R = dict(comun=COMUN, chapa=CHAPA, obra=OBRA, glass=GLASS)
DE = {n: h for h, d in R.items() for n in d}                    # región → lámina
MUESTRAS = ['negro', 'goma', 'plast_osc', 'plast_gris', 'plast_claro', 'acero', 'aluminio', 'cromo',
            'blanco', 'rojo', 'rojo_osc', 'ambar', 'ambar_luz', 'verde', 'azul', 'amarillo',
            'hoja_parda', 'hoja_ocre', 'hoja_verde', 'pinocha', 'oxido', 'papel', 'carton', 'cuerda',
            'agua', 'piel_gris', 'naranja', 'celeste', 'crema', 'granate', 'masa', 'vacio']


def uv(region, u, v, borde=2.0):
    """(u, v) de 0 a 1, v hacia arriba, dentro de una región → UV de glTF."""
    L, H = TAM[DE[region]]
    x, y, w, h = R[DE[region]][region]
    u, v = np.clip(u, 0, 1), np.clip(v, 0, 1)
    return np.stack([(x + borde + u * (w - 2 * borde)) / L, (y + borde + (1 - v) * (h - 2 * borde)) / H], -1)


def muestra(nombre, n=1):
    i = MUESTRAS.index(nombre)
    x, y, w, h = COMUN['muestras']
    L, H = TAM['comun']
    return np.broadcast_to(np.array([(x + (i % 8) * 64 + 32) / L, (y + (i // 8) * 64 + 32) / H]), (n, 2)).copy()


def _ejes(n):
    """eje dominante de la normal → los otros dos."""
    e = np.argmax(np.abs(n))
    return [(1, 2), (0, 2), (0, 1)][e]


def franja(region, largo=None, k=1.0, v0=None, v1=None, du=0.0, alto=None, metros=None):
    """UV de una franja que repite en U. largo: eje de la pieza (0, 1, 2) por el que corre U; None: el horizontal de cada cara.
    alto=(z0, z1): la V va de la cota z0 (abajo) a la z1 (arriba) de la pieza. Sin él, la pieza cae centrada en la franja, entre v0 y v1.
    k: metros de lámina por metro de pieza."""
    L, H = TAM[DE[region]]
    x, y, w, h = R[DE[region]][region]
    per = w / L

    def f(P, N):
        P, N = np.asarray(P, float), np.asarray(N, float)
        U = np.zeros((len(P), 2))
        for a in range(3):
            m = np.argmax(np.abs(N) + np.array([2e-3, 1e-3, 0]), 1) == a
            if not m.any():
                continue
            p, q = [(1, 2), (0, 2), (0, 1)][a]
            if largo is not None:
                if largo == q:
                    p, q = q, p
                elif largo == a:                                 # testero: cualquier lado vale
                    pass
            elif a == 2:                                         # cara horizontal: U por el lado más largo
                if np.ptp(P[m, q]) > np.ptp(P[m, p]):
                    p, q = q, p
            s, t = P[m, p] * k, P[m, q] * k
            U[m, 0] = x / L + (s * PXM / L + du + a * 0.173) * (1 if per == 1 else 0)
            if alto is not None and q == 2:
                v = (P[m, 2] - alto[0]) / (alto[1] - alto[0])
                a0, a1 = (0.0 if v0 is None else v0), (1.0 if v1 is None else v1)
                v = a0 + v * (a1 - a0)
            else:
                a0, a1 = (0.04 if v0 is None else v0), (0.96 if v1 is None else v1)
                alt = np.ptp(t) * PXM / h
                e = min(1.0, (a1 - a0) / max(alt, 1e-6))
                hueco = (a1 - a0) - alt * e
                f0 = (abs(float(P[m].mean(0) @ [7.31, 5.17, 3.73])) % 1.0)
                v = a0 + hueco * f0 + (t - t.min()) * PXM / h * e
            U[m, 1] = (y + 1.5 + (1 - np.clip(v, 0, 1)) * (h - 3)) / H
        return U
    return f


def encaja(region, caja, ejes=(0, 2), gira=False, u=(0, 1), v=(0, 1)):
    """UV de una región que no repite: caja = ((a0, b0), (a1, b1)) en metros sobre los ejes dados."""
    (a0, b0), (a1, b1) = caja

    def f(P, N):
        s, t = (P[:, ejes[0]] - a0) / (a1 - a0), (P[:, ejes[1]] - b0) / (b1 - b0)
        if gira:
            s, t = t, s
        return uv(region, u[0] + s * (u[1] - u[0]), v[0] + t * (v[1] - v[0]))
    return f


def liso(nombre):
    return lambda P, N: muestra(nombre, len(P))
