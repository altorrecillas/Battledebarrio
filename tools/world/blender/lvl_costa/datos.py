"""Datos de los mapas de la costa, en ejes de juego y ya limpios. Solo datos: no dibuja nada y no importa bpy.

  altura(x, z)        cota del suelo TERMINADO (calzada con bombeo, bordillo, acera…): lo que usan ctx.suelo y terreno.py
  terreno(x, z)       relieve LiDAR de 50 cm sin edificios, coches ni copas
  superficie(x, z)    lo mismo con todo encima (cubiertas, copas): alturas de edificios y visibilidad

Ejes: x = ΔE·sen β + ΔN·cos β, z = ΔE·cos β − ΔN·sen β (β = giro de la ficha), y = cota sobre el mar.
Los archivos de derived/ salen de los datos en bruto con (Python del sistema, sin red):
  python3 -I tools/world/blender/lvl_costa/datos.py genera [mp_plaza|mp_calas|mp_jaen]
"""
import json
import math
import os
import sys
from functools import lru_cache

if __name__ == '__main__':
    sys.path += [os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]), os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))]
    __package__ = 'lvl_costa'
import numpy as np  # noqa: E402

from lvl_costa import REGIONES, ficha  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
FUENTES = os.path.join(RAIZ, 'tools', 'world', 'miami_platja')
CRUDO = os.path.join(FUENTES, 'raw')
DERIVADOS = os.path.join(FUENTES, 'derived')
PASO = 0.5


# ------------------------------------------------------------------------------------------------ ejes
def a_juego(E, N, region=None):
    """UTM 31N → (x, z)."""
    r = REGIONES[region or ficha().region]
    b, dE, dN = math.radians(r['giro']), np.asarray(E, float) - r['centro'][0], np.asarray(N, float) - r['centro'][1]
    return dE * math.sin(b) + dN * math.cos(b), dE * math.cos(b) - dN * math.sin(b)


def a_utm(x, z, region=None):
    """(x, z) → UTM 31N."""
    r = REGIONES[region or ficha().region]
    b, x, z = math.radians(r['giro']), np.asarray(x, float), np.asarray(z, float)
    return r['centro'][0] + x * math.sin(b) + z * math.cos(b), r['centro'][1] + x * math.cos(b) - z * math.sin(b)


# ------------------------------------------------------------------------------------------------ relieve
def _bilineal(M, c, r):
    c0 = np.clip(np.floor(c).astype(int), 0, M.shape[1] - 2)
    r0 = np.clip(np.floor(r).astype(int), 0, M.shape[0] - 2)
    fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
    return (M[r0, c0] * (1 - fc) + M[r0, c0 + 1] * fc) * (1 - fr) + (M[r0 + 1, c0] * (1 - fc) + M[r0 + 1, c0 + 1] * fc) * fr


def _clave(region=None):
    """Trazado que toca: el de la ficha («plaza» = la plaza entera, pz_trazado.py) o el de su región."""
    f = ficha()
    return f.trazado if region in (None, f.region) and f.trazado else region or f.region


@lru_cache(None)
def _relieve(region):
    d = np.load(os.path.join(DERIVADOS, f'{region}_relieve.npz'))
    return d['suelo'].astype(np.float64) * .002, d['encima'].astype(np.float64) * .02, float(d['x0']), float(d['z0'])


@lru_cache(None)
def _relieve_limpio(clave, region):
    """El relieve sin lo que el LiDAR tomó por suelo y no lo es (las rampas de la pasarela): se rellena con lo de alrededor."""
    M = _relieve(region)
    if clave != 'plaza':
        return M
    from . import pz_trazado
    S = M[0].copy()
    X, Z = np.meshgrid(M[2] + np.arange(S.shape[1]) * PASO, M[3] + np.arange(S.shape[0]) * PASO)
    m = np.zeros(S.shape, bool)
    for r in pz_trazado.RELLENOS:
        m |= _dentro(r, X, Z)
    j, i = np.nonzero(m)
    v = (slice(j.min() - 12, j.max() + 13), slice(i.min() - 12, i.max() + 13))
    A = np.where(m[v], np.nan, S[v])
    A = _rellena(A)
    for _ in range(60):                                   # y se alisa el remiendo, dejando quieto lo de fuera
        P = np.pad(A, 1, 'edge')
        A = np.where(m[v], (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 4, A)
    S[v] = A
    return (S, *M[1:])


def _lee(k, x, z):
    M = _relieve_limpio(_clave(), ficha().region)
    x, z = np.asarray(x, float), np.asarray(z, float)
    v = _bilineal(M[k], (x - M[2]) / PASO, (z - M[3]) / PASO)
    return float(v) if v.ndim == 0 else v


def terreno(x, z):
    return _lee(0, x, z)


def superficie(x, z):
    a = _lee(0, x, z)
    return a + _lee(1, x, z)


# ------------------------------------------------------------------------------------------------ trazado: capas de suelo
# El suelo es una pila de capas pintadas unas sobre otras: en cada punto manda la última que lo contiene. Cada capa es un
# polígono en planta con su tipo (qué fórmula de altura lleva) y su material. Las líneas de bordillo van aparte, dibujadas por
# la cara que ve la calzada. Todo medido sobre la ortofoto de 2025 y el LiDAR; terreno.py solo lo convierte en malla.
AMBITO = {'mp_plaza': (-88.0, -188.0, 88.0, -12.0), 'plaza': (-150.0, -212.0, 150.0, 196.0), 'calas': (-110.0, -200.0, 125.0, 190.0)}      # hasta aquí llega el trazado; fuera, relieve tal cual
ANILLO = (20.0, -67.2, 35.4, 45.5)                       # rotonda de la plaza: centro x, z; radio de la isla y del bordillo de fuera
ROSADO = (.9744, .2250)                                  # rumbo del paseo y del aparcamiento central
FACHADA = (.8202, -.5721)                                # rumbo de la fachada del edificio del oeste: orienta panot y losa
REALCE = .13                                             # lo que levanta la acera sobre la calzada
TIPO_ANCHO = .15                                         # ancho del bordillo


# tono de cada pavimento en la plaza: al sol de la mañana el gris neutro de las texturas tira a azul y se ve lavado
TINTES = dict(mp_losa=(1.02, .96, .87), mp_panot=(1.0, .95, .86), mp_asfalto_viejo=(.88, .84, .78), mp_asfalto_parche=(1.0, .95, .88), mp_rosada=(.92, .85, .78), mp_rojo=(.88, .85, .80),
              mp_tierra=(.84, .80, .74), mp_cesped=(.95, 1.0, .86))
SOLARES = {(-45, -45): 'mp_asfalto_viejo', (48, -125): 'mp_losa', (72, -28): 'mp_losa'}       # un punto de dentro: su pavimento; los demás, tierra


def polar(ang, r, c=ANILLO):
    """Punto del anillo: ang en grados desde −z (tierra adentro), en el sentido de las agujas del reloj visto en el mapa."""
    q = math.radians(ang)
    return c[0] + r * math.sin(q), c[1] - r * math.cos(q)


def arco(a0, a1, r, paso=1.0):
    n = max(1, int(abs(math.radians(a1 - a0)) * r / paso + .5))
    return [polar(a0 + (a1 - a0) * i / n, r) for i in range(n + 1)]


def eje(s, t, c=ANILLO, d=ROSADO):
    """Coordenadas del aparcamiento central: s a lo largo (hacia el nordeste), t de través (hacia la Esfera)."""
    return c[0] + s * d[0] + t * d[1], c[1] + s * d[1] - t * d[0]


def _rejunta(P, tol=.02):
    return [p for i, p in enumerate(P) if i == 0 or math.dist(p, P[i - 1]) > tol]


def _trazado_mp_plaza():
    Ri, Ro = ANILLO[2:]
    T = dict(bordillos=[], capas=[], alcorques=[], tapas=[], sumideros=[], baches=[], zanjas=[], marcas=[])
    # --- bordes de calzada, en el sentido de las agujas del reloj (la calzada queda a la derecha)
    L = dict(
        oeste=[(-90, -100.4), (-60, -93.8), (-40, -89.0), (-35.5, -87.3), (-33, -86.0), (-30, -85.25), (-27, -85.15), (-24.5, -85.9), (-22, -87.2), (-20, -88.55), (-18.7, -89.6),
               (-17.3, -91.9), (-16.0, -94.0)] + arco(-51.8, -9.9, Ro) + [(13.35, -112.55), (14.05, -113.35), (14.4, -114.4), (14.4, -190)],
        norte=[(26.9, -190), (26.9, -114.4), (27.3, -113.2), (28.1, -112.3)] + arco(11.6, 44.0, Ro) + [(53.6, -101.6), (54.8, -104.2), (56.6, -106.9), (59, -109.4), (90, -134.7)],
        este=[(90, -121.7), (69, -104.6), (65.5, -101.4), (62.4, -96.6)] + arco(60, 80, Ro) + [(65.6, -73.4), (68, -72.2), (90, -67.0)],
        sureste=[(90, -36.5), (66, -42.6), (61, -43.2)] + arco(126, 167, Ro) + [(28.2, -21.6), (26.9, -19.6), (26.5, -10)],
        sur=[(14.0, -10), (13.9, -19.8), (12.9, -21.8)] + arco(191, 221, Ro) + [(-13.8, -30.6), (-40, -8.0)],
        suroeste=[(-52, -14.4), (-21, -40.4), (-18.6, -42.0), (-17.4, -43.6), (-17.7, -46), (-20.2, -52), (-22.6, -58.5), (-24.6, -65), (-24.9, -68.8), (-26.5, -72.5), (-30, -76.4), (-34, -78.9), (-38, -80.1),
                  (-60, -85.4), (-90, -92.4)])
    calzada = _rejunta([p for k in ('oeste', 'norte', 'este', 'sureste', 'sur', 'suroeste') for p in L[k]])
    punta = [eje(33.6, 10.9), eje(33.3, 8.6), eje(32.6, 7.9)]
    isla_no = _rejunta(arco(-50.9, 76.0, Ri) + punta + [eje(-27.5, 7.9), eje(-30.6, 7.95), eje(-31.6, 8.5), eje(-31.75, 9.5), eje(-31.0, 10.4), (-8.45, -84.9), (-8.1, -87.0)])
    isla_se = _rejunta([eje(-33.2, -5.6), eje(29.6, -5.6), eje(30.8, -6.4), eje(30.9, -7.6)] + arco(125.4, 261.0, Ri) + [(-14.0, -64.5), eje(-33.4, -8.4), eje(-34.2, -7.4), eje(-34.1, -6.2)])
    # vados: tramos donde el bordillo baja a ras (x, z, radio llano); en 1 m vuelve a su altura
    vados = [(-17.4, -91.8, 2.9), (-8.2, -87.0, 2.6), (14.4, -116.4, 2.3), (26.9, -116.4, 2.3), (54.0, -73.2, 2.6), (50.2, -50.0, 2.6), (-14.0, -65.2, 2.6)]
    T['vados'] = vados
    B = T['bordillos']
    for k in ('oeste', 'norte', 'este', 'sureste', 'sur', 'suroeste'):
        B.append(dict(id=k, linea=_rejunta([(float(a), float(b_)) for a, b_ in L[k]]), cerrado=False, realce=REALCE, amarillo=0.0, rigola=.25))
    mediana = [(20.05, -190), (21.15, -190), (21.15, -123.6), (20.95, -123.05), (20.6, -122.85), (20.25, -123.05), (20.05, -123.6)]
    B.append(dict(id='mediana', linea=mediana, cerrado=True, realce=.10, amarillo=0.0, rigola=0.0))
    B.append(dict(id='isla_no', linea=isla_no, cerrado=True, realce=.155, amarillo=1.0, rigola=0.0))
    B.append(dict(id='isla_se', linea=isla_se, cerrado=True, realce=.155, amarillo=1.0, rigola=0.0))

    capa = lambda id_, tipo, mat, anillo, **k: T['capas'].append(dict(id=id_, tipo=tipo, mat=mat, anillo=[(float(p[0]), float(p[1])) for p in anillo], **k))  # noqa: E731
    x0, z0, x1, z1 = AMBITO['mp_plaza']
    capa('acera', 'acera', 'mp_losa', [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], rumbo=FACHADA)
    C = catastro('mp_plaza')
    for i, an in enumerate(C['parcelas']):
        r = an[0]
        if max(p[0] for p in r) > x0 and min(p[0] for p in r) < x1 and max(p[1] for p in r) > z0 and min(p[1] for p in r) < z1 and not any(math.hypot(p[0] - ANILLO[0], p[1] - ANILLO[1]) < 20 for p in r):
            if min(math.hypot(sum(p[0] for p in r) / len(r) - q[0], sum(p[1] for p in r) / len(r) - q[1]) for q in (eje(0, 22), eje(0, -24))) > 12:
                m = next((m for (px, pz), m in SOLARES.items() if _dentro(r, np.array([px]), np.array([pz]))[0]), 'mp_tierra')
                capa(f'parcela{i}', 'parcela', m, r, rumbo=ROSADO)
    fa = lambda u, w: (-28 + .8202 * u + .5721 * w, -101.1 - .5721 * u + .8202 * w)  # noqa: E731
    capa('acera_oeste', 'acera', 'mp_losa', [fa(-6, 14), fa(-6, -2), fa(50, -2), fa(50, 14)], rumbo=FACHADA)
    # la franja de panot va pegada al bordillo; el resto de la acera es losa
    capa('panot_o', 'acera', 'mp_panot', [(p[0], p[1]) for p in arco(-50.5, -8.0, 48.05, 1.5)] + [(11.9, -115.4), (11.9, -190), (16, -190), (16, -112), polar(-9.9, Ro - .5)] + arco(-9.9, -51.5, Ro - .5, 1.5)
         + [(-15.5, -94.0), (-17.4, -95.7)], rumbo=FACHADA)
    capa('panot_n', 'acera', 'mp_panot', [(25, -190), (30.4, -190), (30.4, -116.2)] + arco(13.5, 44, 48.05, 1.5) + arco(44, 11.6, Ro - .5, 1.5) + [(25, -112.5)], rumbo=(0.0, 1.0))
    capa('rojo_no', 'acera', 'mp_rojo', [(-90, -108.0), (-36.5, -92.9), (-20.6, -89.75), (-19.9, -88.0), (-24, -85.0), (-34, -84.5), (-90, -98.0)], rumbo=ROSADO)
    capa('rojo_so', 'acera', 'mp_rojo', [(-90, -94.0), (-38, -81.5), (-27, -75), (-23.5, -67), (-23, -60), (-28.4, -62.0), (-28.9, -66.2), (-84.3, -78.6), (-90, -80)], rumbo=ROSADO)
    capa('calzada', 'calzada', 'mp_asfalto_viejo', calzada)
    capa('avenida_so', 'calzada', 'mp_asfalto_parche', [(-90, -103), (-34.2, -89.0), (-33.2, -76), (-90, -90)], dentro=('calzada',))
    capa('bici', 'calzada', 'mp_rojo', [(24.55, -190), (26.6, -190), (26.6, -119.6), (24.55, -119.6)], dentro=('calzada',), rumbo=(0.0, 1.0))
    capa('mediana', 'mediana', 'mp_tierra', mediana, dentro=('calzada',))
    # junta entre los dos asfaltos del anillo: corte de sierra casi recto, con dientes de medio palmo donde se ha comido
    rnd = np.random.default_rng(40)
    g = np.linspace(-118, 262, 760)[:-1]
    ond = np.convolve(np.tile(rnd.normal(0, 1, len(g)), 3), np.ones(5) / 5, 'same')[len(g):2 * len(g)] * .028 + .05 * np.sin(g / 9.0) + .03 * np.sin(g / 3.1 + 1)
    T['junta'] = [polar(a, 40.45 + o) for a, o in zip(g, ond)]
    capa('anillo_dentro', 'calzada', 'mp_asfalto_parche', T['junta'], dentro=('calzada',), junta=True)
    capa('aparcamiento', 'calzada', 'mp_asfalto_viejo', [eje(-31.4, 9.4), eje(33.4, 9.4), eje(33.0, 0), eje(31.0, -7.4), eje(-34.0, -7.4), eje(-32.9, 0)], dentro=('calzada', 'anillo_dentro'))
    # reparaciones: zanjas de canalización tapadas con aglomerado distinto y el socavón de cada bache
    T['zanjas'] = [[polar(a, r) for a, r in ((-22.0, 45.05), (-20.9, 45.05), (-20.1, 40.9), (-21.2, 40.9))], [polar(a, 43.3) for a in np.linspace(-40, -27, 12)] + [polar(a, 42.55) for a in np.linspace(-27, -40, 12)],
                   [polar(a, 38.6) for a in np.linspace(2.0, 7.5, 6)] + [polar(a, 37.2) for a in np.linspace(7.5, 2.0, 6)], [(15.0, -122.2), (18.9, -122.0), (18.9, -121.2), (15.0, -121.3)]]
    for i, Q in enumerate(T['zanjas']):
        capa(f'zanja{i}', 'calzada', 'mp_asfalto_parche', Q, dentro=('calzada', 'anillo_dentro'), junta=True, tinte=((.80, .80, .82), (.92, .92, .92), (1.45, 1.42, 1.38), (.72, .72, .74))[i])
    T['baches'] = [(-5.6, -98.6, .42, .042), (4.4, -104.75, .30, .030), (12.6, -108.1, .36, .036), (17.9, -106.0, .22, .022)]
    for i, (bx, bz, br, _) in enumerate(T['baches']):
        an = np.linspace(0, 2 * math.pi, 27)[:-1] + rnd.normal(0, .05, 26)
        q = br * .84 * np.ones(26)
        for _ in range(5):                                # el borde es donde el socavón corta la rasante, con esquirlas
            px, pz = q * np.cos(an), q * np.sin(an)
            q = np.clip(br * .90 - .22 * br * ruido(bx + px + bx, pz, br * .8, 7) - .10 * br * ruido(bx + px, bz + pz, br * .25, 8), br * .4, br * 1.3)
        q = q + rnd.normal(0, .018, 26)
        capa(f'bache{i}', 'calzada', 'mp_asfalto_viejo', list(zip(bx + q * np.cos(an), bz + q * np.sin(an))), dentro=('calzada', 'anillo_dentro', 'zanja1'), tinte=(.60, .57, .52))
    capa('isla_no', 'isla', 'mp_tierra', isla_no)
    capa('isla_se', 'isla', 'mp_cesped', isla_se)
    en = lambda *t: [eje(*p) for p in t]  # noqa: E731
    capa('cesped_no', 'isla', 'mp_cesped', [(18.2, -103.2), (18.4, -100.7), (20, -99.75), (22, -97.85), (23.6, -95.2), (24.5, -92), (24.75, -88.5), (24.2, -85), (23.4, -82.0), eje(36, 15.25), (60, -84), (48, -104), (30, -108)], dentro=('isla_no',))
    capa('paseo_no', 'paseo', 'mp_rosada', en((-34, 15.25), (36, 15.25), (36, 10.85), (-34, 10.85)), dentro=('isla_no',), rumbo=ROSADO)
    capa('camino_esfera', 'paseo', 'mp_losa', [(11.70, -84.70), eje(-3.3, 15.3), eje(1.6, 15.3), (17.10, -83.52), eje(.2, 10.9), eje(-6.2, 10.9)], dentro=('isla_no', 'paseo_no'), rumbo=ROSADO)
    capa('arriate_no', 'arriate', 'mp_tierra', en((-29.6, 10.85), (33.0, 10.85), (33.0, 10.2), (-29.6, 10.2)), dentro=('isla_no',))
    capa('canto_no', 'paseo', 'mp_losa', en((-30.3, 10.2), (36, 10.2), (36, 9.15), (-30.3, 9.15)), dentro=('isla_no',), rumbo=ROSADO)
    capa('paseo_se', 'paseo', 'mp_rosada', en((-36, -8.2), (36, -8.2), (36, -12.5), (-36, -12.5)), dentro=('isla_se',), rumbo=ROSADO)
    # alcorques: centro, lado, árbol (id del kit, sustituto, giro, escala)
    A = T['alcorques']
    f = math.atan2(FACHADA[1], FACHADA[0])
    A += [dict(p=(-2.5, -107.3), lado=1.0, giro=f, arbol=('mp_platano_joven', 'plaza_tree_01', .6, 1.05)), dict(p=(-10.0, -102.6), lado=1.0, giro=f, arbol=('mp_platano_joven', 'plaza_tree_02', 2.1, 1.2)),
          dict(p=(-14.3, -97.8), lado=1.0, giro=f, arbol=('mp_platano_joven', 'plaza_tree_01', 3.9, 1.3)),
          dict(p=(6.3, -114.6), lado=1.5, giro=f, arbol=('mp_pino_01', 'pine_tree_01', .4, 1.0)), dict(p=(1.4, -112.0), lado=1.4, giro=f, arbol=('mp_pino_02', 'pine_tree_02', .55, 1.0)),
          dict(p=(12.35, -120.9), lado=1.4, giro=0.0, arbol=('mp_pino_01', 'pine_tree_01', 3.6, .95)), dict(p=(12.3, -134.0), lado=1.2, giro=0.0, arbol=('mp_pino_01', 'pine_tree_02', 1.6, .9)),
          dict(p=(41.6, -108.2), lado=1.5, giro=.7, arbol=('mp_pino_01', 'pine_tree_01', 5.2, 1.0))]
    # registros (x, z, radio) y sumideros en la rigola (ángulo del anillo)
    T['tapas'] = [(-3.4, -99.2, .33), (9.6, -106.9, .33), (16.8, -104.0, .33), (18.9, -124.6, .33), (-9.7, -95.6, .30)]
    T['tapas_acera'] = [(-7.3, -106.6, .42, .42, f), (9.0, -113.4, .62, .62, f), (3.6, -110.2, .32, .32, f)]
    T['sumideros'] = [-33.0, -13.5]
    # --- marcas viales. queda: fracción de pintura que resiste
    # pasos de peatones: esquina, rumbo de la fila, barras, periodo, ancho, largo (con signo), queda
    T['cebras'] = [((-18.3, -89.1), (.940, .342), 11, .97, .50, -4.9, .62), ((14.8, -118.3), (1.0, 0.0), 12, 1.0, .50, 3.9, .70), ((-34.4, -86.2), (-.24, .97), 7, 1.0, .5, 3.6, .55),
                   (eje(34.0, 13.2), (.974, .225), 9, 1.05, .5, -3.4, .5)]
    q = lambda a0, a1, R_: [polar(a, R_) for a in np.linspace(a0, a1, max(2, int(abs(a1 - a0) / 1.2) + 1))]  # noqa: E731
    R = T['rayas'] = [(q(a, a + 2.9, 39.35), .12, .66) for a in np.arange(-46, 62, 7.7)]
    R += [([polar(a, 45.2), polar(a, 43.45)], .11, .58) for a in (-41.5, -35.0, -28.5, -22.0, -15.5)] + [(q(a - .55, a + .55, 43.45), .11, .55) for a in (-41.5, -35.0, -28.5, -22.0, -15.5)]
    R += [([(x, -111.35), (x + .8, -111.35)], .38, .64) for x in (14.9, 16.1, 17.3, 18.5, 19.6)]
    R += [([(20.6, -122.3), (20.6, -118.8)], .14, .55), ([(20.62, -113.9), (20.9, -112.2), (21.6, -110.9)], .14, .45), ([(24.42, -119.6), (24.42, -188)], .11, .6), ([(16.55, -119.0), (16.55, -160)], .11, .42)]
    R += [([eje(s_, 7.5), eje(s_ + 3.1, 3.2)], .11, .5) for s_ in np.arange(-28, 28.5, 2.95)] + [([eje(s_, -5.2), eje(s_ + 3.1, -1.0)], .11, .5) for s_ in np.arange(-30, 26.5, 2.95)]
    R += [([(-88, -96.4 + .2256 * 0), (-37.5, -84.9)], .11, .5)]
    T['flechas'] = [(polar(-18.8, 37.3), (-.95, .33), 4.0, .74), (polar(-41.0, 41.7), (-.74, .67), 3.6, .64), (polar(16.0, 37.3), (-.96, -.27), 4.0, .7), (eje(2, 1.2), ROSADO, 4.2, .66)]
    T['triangulos'] = [((17.4, -119.5), (0.0, -1.0), 1.2, 3.6, .68)]
    T['manchas'] = [(*polar(a, R_), m_, k_) for a, R_, m_, k_ in ((-39.6, 44.2, .34, .42), (-37.0, 44.5, .22, .35), (-32.4, 44.3, .30, .38), (-25.8, 44.1, .38, .45), (-19.4, 44.4, .26, .38), (-17.3, 44.2, .20, .30), (-30.1, 41.8, .20, .22), (-8.0, 42.4, .24, .25))]
    for i, q in enumerate(A):
        c, e, h = math.cos(q['giro']), math.sin(q['giro']), q['lado'] / 2 + .048
        q['marco'] = [(q['p'][0] + u * c - v * e, q['p'][1] + u * e + v * c) for u, v in ((-h, -h), (h, -h), (h, h), (-h, h))]
        capa(f'alcorque{i}', 'alcorque', 'mp_tierra', q['marco'], dentro=('acera', 'panot_o', 'panot_n', 'acera_oeste'))
    for c in T['capas']:
        c['tinte'] = tuple(p * q for p, q in zip(c.get('tinte', (1, 1, 1)), TINTES.get(c['mat'], (1, 1, 1))))
    return T


def _trazado_plaza():
    from . import pz_trazado
    return pz_trazado.trazado(sys.modules[__name__])


def ambito():
    """Rectángulo (x0, z0, x1, z1) hasta el que llega el suelo trazado del mapa."""
    return AMBITO[_clave()]


@lru_cache(None)
def trazado(region=None):
    """Capas, bordillos y piezas del suelo de la región, o None si aún no se ha trazado (calas y Jaén)."""
    f = globals().get('_trazado_' + _clave(region))
    if not f:
        return None
    T = f()
    for c in T['capas']:
        a = np.array(c['anillo'])
        c['caja'] = (*a.min(0), *a.max(0))
    T['orden'] = {c['id']: i for i, c in enumerate(T['capas'])}
    T['cajas'] = np.array([c['caja'] for c in T['capas']])
    for c in T['capas']:                                   # sobre qué capas se pinta: tabla de sí o no (la última casilla, la −1, es «fuera»)
        c['sobre'] = np.zeros(len(T['capas']) + 1, bool)
        c['sobre'][[T['orden'][q] for q in c.get('dentro', ()) if q in T['orden']]] = True
    return T


def capa_en(x, z):
    """Índice de la capa que manda en cada punto (−1 fuera del trazado). x, z: arrays."""
    T = trazado()
    x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
    k = np.full(x.shape, -1)
    if T is None:
        return k
    todas = range(len(T['capas']))
    if x.size <= 64:                                       # pocos puntos: solo las capas cuya caja toca alguno
        C, X, Z = T['cajas'], x.reshape(-1, 1), z.reshape(-1, 1)
        todas = np.nonzero(((X >= C[:, 0]) & (X <= C[:, 2]) & (Z >= C[:, 1]) & (Z <= C[:, 3])).any(0))[0].tolist()
    for i in todas:
        c = T['capas'][i]
        a, b_, e, g = c['caja']
        m = (x >= a) & (x <= e) & (z >= b_) & (z <= g)
        if c.get('dentro'):
            m &= c['sobre'][k]
        if m.any():
            m[m] = _dentro(c['anillo'], x[m], z[m])
            k[m] = i
    return k


def a_linea(x, z, P, cerrado=False):
    """Distancia a una polilínea y abscisa del punto más cercano. x, z: arrays."""
    P = np.asarray(list(P) + ([P[0]] if cerrado else []), float)
    a, d = P[:-1], np.diff(P, axis=0)
    L = np.maximum(np.hypot(*d.T), 1e-9)
    S = np.concatenate(([0], np.cumsum(L)))[:-1]
    x, z = np.asarray(x, float).ravel(), np.asarray(z, float).ravel()
    D_, U = np.empty(len(x)), np.empty(len(x))
    for i in range(0, len(x), 20000):
        X, Z = x[i:i + 20000, None], z[i:i + 20000, None]
        t = np.clip(((X - a[:, 0]) * d[:, 0] + (Z - a[:, 1]) * d[:, 1]) / L ** 2, 0, 1)
        q = np.hypot(X - a[:, 0] - t * d[:, 0], Z - a[:, 1] - t * d[:, 1])
        j = q.argmin(1)
        r = np.arange(len(j))
        D_[i:i + 20000], U[i:i + 20000] = q[r, j], S[j] + t[r, j] * L[j]
    return D_, U


def _cerca(x, z, P, cerrado=False, m=2.0):
    """Puntos en casillas de m metros por las que pasa la línea, o en sus vecinas."""
    P = np.asarray(P, float)
    if cerrado:
        P = np.concatenate([P, P[:1]])
    S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
    q = np.arange(0, S[-1] + m / 4, m / 4)
    i, j = np.floor(np.interp(q, S, P[:, 0]) / m).astype(int), np.floor(np.interp(q, S, P[:, 1]) / m).astype(int)
    T = np.zeros((int(1400 / m),) * 2, bool)
    o = T.shape[0] // 2
    for a in (-1, 0, 1):
        for c in (-1, 0, 1):
            T[(i + a + o) % T.shape[0], (j + c + o) % T.shape[0]] = True
    return T[(np.floor(x / m).astype(int) + o) % T.shape[0], (np.floor(z / m).astype(int) + o) % T.shape[0]]


def ruido(x, z, escala, semilla=0):
    """Ruido suave en [−1, 1], repetible, de la escala dada en metros."""
    x, z = np.asarray(x, float) / escala, np.asarray(z, float) / escala
    i, j = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    f, g = x - i, z - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)

    def h(a, b_):
        n = (a * 374761393 + b_ * 668265263 + semilla * 1274126177) & 0xffffffff
        n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
        return ((n ^ (n >> 16)) & 0xffff) / 32767.5 - 1
    return (h(i, j) * (1 - f) + h(i + 1, j) * f) * (1 - g) + (h(i, j + 1) * (1 - f) + h(i + 1, j + 1) * f) * g


def _suaviza(M, m, sigma):
    """Media gaussiana de M solo con las celdas m; donde no llega ninguna, se ensancha hasta que llegue."""
    n0, n1 = (int(2 ** math.ceil(math.log2(n + 120))) for n in M.shape)
    kx, kz = np.fft.rfftfreq(n1), np.fft.fftfreq(n0)[:, None]
    A, W_ = (np.fft.rfft2(np.where(m, q, 0.0), (n0, n1)) for q in (M, np.ones_like(M)))
    out, s_ = np.full(M.shape, np.nan), sigma / PASO
    for _ in range(9):
        g = np.exp(-2 * (math.pi * s_) ** 2 * (kx ** 2 + kz ** 2))
        a, w = (np.fft.irfft2(q * g, (n0, n1))[:M.shape[0], :M.shape[1]] for q in (A, W_))
        k = np.isnan(out) & (w > .04)
        out[k] = a[k] / w[k]
        if not np.isnan(out).any():
            break
        s_ *= 1.8
    return np.where(np.isnan(out), M, out)


def _guardado(nombre, region, construye):
    """Resultado de un cálculo largo, guardado en ~/.cache/battledebarrio con la huella de este archivo y de sus datos."""
    import hashlib
    h = hashlib.sha1(open(os.path.abspath(__file__).replace('.pyc', '.py'), 'rb').read())
    for f in (f'{region}_relieve.npz', f'{region}_catastro.json'):
        h.update(open(os.path.join(DERIVADOS, f), 'rb').read())
    if _clave(region) == 'plaza':
        nombre = 'pz_' + nombre
        for f in ('pz_trazado.py', 'pz_barranco.py', 'pz_via.py'):
            h.update(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), 'rb').read())
    d = os.path.join(os.path.expanduser('~'), '.cache', 'battledebarrio', 'costa')
    ruta = os.path.join(d, f'{region}_{nombre}_{h.hexdigest()[:12]}.npz')
    if os.path.exists(ruta):
        with np.load(ruta) as z:
            return {k: z[k] for k in z.files}
    v = construye()
    os.makedirs(d, exist_ok=True)
    tmp = f'{ruta}.{os.getpid()}.tmp.npz'
    np.savez(tmp, **v)
    os.replace(tmp, ruta)
    for f in os.listdir(d):                              # las versiones viejas, fuera (menos las recientes: puede haber otro montando)
        p = os.path.join(d, f)
        if f.startswith(f'{region}_{nombre}_') and p != ruta and os.path.getmtime(p) < os.path.getmtime(ruta) - 3600:
            os.remove(p)
    return v


def _difumina(m, s_):
    n = int(3 * s_) + 1
    g = np.exp(-.5 * (np.arange(-n, n + 1) / s_) ** 2)
    g /= g.sum()
    M = np.pad(m.astype(float), n, 'edge')
    M = np.apply_along_axis(np.convolve, 0, M, g, 'valid')
    return np.apply_along_axis(np.convolve, 1, M, g, 'valid')


@lru_cache(None)
def _finos(region):
    """Suelos con bordillo (acera, parcela, isla, paseo) ya fundidos con su coronación, en rejilla de 25 cm, y la calzada en la de 50."""
    def haz():
        C = _campos(region)
        _calzada_lista[region] = C['calzada']                 # la coronación del bordillo se apoya en ella
        x0, z0, x1, z1 = ambito()
        X, Z = np.meshgrid(np.arange(x0, x1 + .01, .25), np.arange(z0, z1 + .01, .25))
        v = {n: _acera(n, C[n], X.ravel(), Z.ravel()).reshape(X.shape).astype(np.float32) for n in ('acera', 'parcela', 'isla', 'paseo')}
        k = capa_en(X.ravel(), Z.ravel()).reshape(X.shape)
        T = trazado(region)
        for de, a in (('parcela', 'acera'), ('isla', 'paseo')):       # sin bordillo de por medio: la de tierra llega al borde a la cota de la pavimentada
            m = np.isin(k, [i for i, c in enumerate(T['capas']) if c['tipo'] == a or c['tipo'] == {'paseo': 'arriate'}.get(a)])
            w = np.clip(2 * _difumina(m, 1.8), 0, 1)
            w = w * w * (3 - 2 * w)
            v[de] = (v[de] * (1 - w) + v[a] * w).astype(np.float32)
        return dict(v, calzada=C['calzada'].astype(np.float32), **({'ladera': C['ladera'].astype(np.float32)} if 'ladera' in C else {}))
    return _guardado('suelos', region, haz)


@lru_cache(None)
def _campos(region):
    """Cota de cada clase de suelo en la rejilla de 50 cm, suavizada solo con celdas de su clase: la calzada no se ensucia con la
    acera ni la acera con el podio, y cada una sigue valiendo unos metros más allá de su borde."""
    M, _, x0, z0 = _relieve_limpio(_clave(region), region)
    T = trazado(region)
    X, Z = np.meshgrid(x0 + np.arange(M.shape[1]) * PASO, z0 + np.arange(M.shape[0]) * PASO)
    k = capa_en(X.ravel(), Z.ravel()).reshape(X.shape)
    tipo = np.array([c['tipo'] for c in T['capas']] + [''])[k]
    borde = np.full(X.shape, 9.0)
    v = (k >= 0)
    for b_ in T['bordillos']:
        w = v.copy()
        w[v] = _cerca(X[v], Z[v], b_['linea'], b_['cerrado'])
        borde[w] = np.minimum(borde[w], a_linea(X[w], Z[w], b_['linea'], b_['cerrado'])[0])
    casas = np.zeros(X.shape, bool)
    for p in catastro(region)['partes']:
        casas |= _dentro(p['anillos'][0], X, Z)
    lejos = borde > .8
    calz = _suaviza(M, (tipo == 'calzada') & lejos, 1.6)
    ladera = dict(ladera=_suaviza(M, np.ones(M.shape, bool), .7)) if _clave(region) == 'plaza' else {}
    return dict(ladera, calzada=calz, acera=_suaviza(M, (tipo == 'acera') & lejos & ~casas, 1.4), parcela=_suaviza(M, (tipo == 'parcela') & ~casas, 1.6),
                isla=_suaviza(M, ((tipo == 'isla') | (tipo == 'arriate')) & (borde > .6), .45), paseo=_suaviza(M, (tipo == 'paseo') & lejos, 1.5))


def _a_rejilla(M, x, z):
    r = REGIONES[ficha().region]['datos']
    return _bilineal(M, (x - r[0]) / PASO, (z - r[1]) / PASO)


_calzada_lista = {}


def _sm(a, b_, t):
    t = np.clip((np.asarray(t, float) - a) / (b_ - a), 0, 1)
    return t * t * (3 - 2 * t)


def realce(b_, x, z):
    """Altura del bordillo b_ sobre la calzada en los puntos (x, z) de su línea: baja a 1,5 cm en los vados."""
    f = np.ones(np.shape(x))
    for vx, vz, r in list(trazado()['vados']) + list(b_.get('vados', ())):
        f = np.minimum(f, _sm(r, r + 1.0, np.hypot(x - vx, z - vz)))
    return .015 + (b_['realce'] - .015) * f


def calzada(x, z, detalle=True):
    """Cota de la calzada: la medida, más bombeo hacia las dos rigolas, rodera, baches y zanjas hundidas."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    r = ficha().region
    y = _a_rejilla(_calzada_lista.get(r) if r in _calzada_lista else _finos(r)['calzada'], x, z).astype(float)
    R = np.hypot(x - ANILLO[0], z - ANILLO[1])
    Ri, Ro = ANILLO[2:]
    q = np.clip((R - Ri) / (Ro - Ri), 0, 1)
    y = y + np.where((R > Ri - .01) & (R < Ro + .01), .045 * (4 * q * (1 - q)) ** .7 - .030, 0.0)
    if detalle:
        y = y + .0035 * ruido(x, z, 1.7, 3) + .0018 * ruido(x, z, .55, 4)
        T = trazado()
        for bx, bz, r, h in T['baches']:
            d = np.hypot(x - bx, z - bz) / r
            m = d < 1.7
            if np.any(m):
                e = d + .22 * ruido(x + bx, z - bz, r * .8, 7) + .10 * ruido(x, z, r * .25, 8)
                y = y - np.where(m, h * (1 - _sm(.80, .98, e)) * (1 + .25 * ruido(x, z, .09, 9)) + .006 * (1 - _sm(1.0, 1.6, e)), 0.0)
        for Q in T['zanjas']:
            a = np.array(Q)
            m = (x > a[:, 0].min()) & (x < a[:, 0].max()) & (z > a[:, 1].min()) & (z < a[:, 1].max())
            if np.any(m):
                i = np.zeros(np.shape(x), bool)
                i[m] = _dentro(Q, x[m], z[m])
                y = y - np.where(i, .007, 0.0)
        for tx, tz, r in T['tapas']:
            y = y - .010 * (1 - _sm(r * 1.05, r * 2.6, np.hypot(x - tx, z - tz)))
    return y


def _acera(n, campo, x, z):
    """Suelo tras un bordillo: arranca a ras de su coronación y se funde en metro y medio con lo medido."""
    y = _a_rejilla(campo, x, z)
    T = trazado()
    mejor = np.full(np.shape(x), 1e9)
    top = np.zeros(np.shape(x))
    for b_ in T['bordillos']:
        P = np.array(b_['linea'])
        if P[:, 0].min() - 2 > np.max(x) or P[:, 0].max() + 2 < np.min(x) or P[:, 1].min() - 2 > np.max(z) or P[:, 1].max() + 2 < np.min(z):
            continue
        c = _cerca(x, z, P, b_['cerrado'])                    # solo interesan los puntos a menos de metro y medio
        d, s_ = np.full(np.shape(x), 1e9), np.zeros(np.shape(x))
        if c.any():
            d[c], s_[c] = a_linea(x[c], z[c], b_['linea'], b_['cerrado'])
        k = d < mejor
        if k.any():
            Q = np.array(b_['linea'] + ([b_['linea'][0]] if b_['cerrado'] else []))
            S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))))
            px, pz = np.interp(s_[k], S, Q[:, 0]), np.interp(s_[k], S, Q[:, 1])
            top[k] = calzada(px, pz, False) + realce(b_, px, pz)
            mejor[k] = d[k]
    f = 1 - _sm(TIPO_ANCHO, 1.6, mejor)
    return y * (1 - f) + top * f


def altura(x, z):
    """Cota del suelo terminado. Escalares o arrays."""
    if _clave() == 'calas':                                # las calas no llevan capas de calle: su trazado es cl_plano.py
        from . import cl_plano
        return cl_plano.altura(x, z, terreno)
    T = trazado()
    if T is None:
        return terreno(x, z)
    esc = np.ndim(x) == 0 and np.ndim(z) == 0
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    f, x, z = x.shape, x.ravel(), z.ravel()
    k = capa_en(x, z)
    y = np.array(np.atleast_1d(terreno(x, z)), float)
    tipos = np.array([c['tipo'] for c in T['capas']] + [''])[k]
    for t in set(tipos.tolist()) - {''}:
        m = tipos == t
        if m.any():
            y[m] = altura_tipo(t, x[m], z[m])
    return float(y[0]) if esc else y.reshape(f)


def _terraza(x, z):
    """Cota de los suelos en alto: la de la terraza en la que cae el punto o, en su borde, la más cercana."""
    y, mejor = np.zeros(np.shape(x)), np.full(np.shape(x), 1e9)
    for c in trazado()['capas']:
        if c['tipo'] != 'terraza':
            continue
        d = np.where(_dentro(c['anillo'], x, z), 0.0, a_linea(x, z, c['anillo'], True)[0])
        k = d < mejor
        q = c['cota']
        y = np.where(k, q if np.isscalar(q) else q[0] + q[1] * x + q[2] * z, y)
        mejor = np.minimum(mejor, d)
    return y


def altura_tipo(t, x, z):
    """Cota que tendría en (x, z) un suelo del tipo t, aunque ahí mande otra capa: así casan los dos lados de cada borde."""
    if t == 'calzada':
        return calzada(x, z)
    if t == 'mediana':
        return calzada(x, z, False) + .09
    if t == 'alcorque':
        return altura_tipo('acera', x, z) - .045 + .02 * ruido(x, z, .28, 41)
    if t == 'arriate_acera':                              # parterre a ras de la acera, con la tierra un poco hundida
        return altura_tipo('acera', x, z) - .05 + .015 * ruido(x, z, .35, 31)
    if t == 'terraza':
        return _terraza(x, z)
    r, A = ficha().region, ambito()
    if t in ('barranco', 'via'):
        import importlib
        return importlib.import_module('.pz_' + t, __package__).cota(x, z, lambda a, c: _a_rejilla(_finos(r)['ladera'], a, c).astype(float), sys.modules[__name__])
    y = _bilineal(_finos(r)[{'arriate': 'paseo'}.get(t, t)], (x - A[0]) / .25, (z - A[1]) / .25).astype(float)
    if t == 'acera':
        for a in trazado()['alcorques']:                  # las raíces levantan la losa alrededor del tronco
            d = np.hypot(x - a['p'][0], z - a['p'][1]) / a['lado']
            y = y + (.030 if a['lado'] > 1.1 else -.010) * (1 - _sm(.4, 2.1, d))          # suave: las losas que se levantan de verdad son piezas aparte
    elif t == 'arriate':
        y = y - .05 + .015 * ruido(x, z, .35, 31)
    elif t == 'isla':
        y = y + (.014 * ruido(x, z, .9, 33) + .006 * ruido(x, z, .35, 34)) * np.clip((np.abs(y - _bilineal(_finos(r)['paseo'], (x - A[0]) / .25, (z - A[1]) / .25)) / .02), 0, 1)
    return y


# ------------------------------------------------------------------------------------------------ generación de derived/
def _rellena(M):
    """Tapa los huecos sin dato con la media de los vecinos, de fuera hacia dentro."""
    M = M.copy()
    for _ in range(4000):
        h = np.isnan(M)
        if not h.any():
            break
        P = np.pad(M, 1, constant_values=np.nan)
        V = np.stack([P[1 + a:P.shape[0] - 1 + a, 1 + c:P.shape[1] - 1 + c] for a in (-1, 0, 1) for c in (-1, 0, 1) if a or c])
        n = np.isfinite(V).sum(0)
        s = np.where(np.isfinite(V), V, 0).sum(0)
        k = h & (n > 0)
        if not k.any():
            break
        M[k] = s[k] / n[k]
    return M


def _muestrea(archivo, E, N):
    """Bilineal que respeta el «sin dato» (NaN si le falta alguna de las cuatro esquinas)."""
    d = np.load(os.path.join(CRUDO, 'icgc', archivo))
    p, x0, y0 = float(d['paso']), float(d['x0']), float(d['y0'])
    c, r = (E - x0) / p - .5, (y0 - N) / p - .5
    c0, c1, r0, r1 = int(c.min()) - 2, int(c.max()) + 3, int(r.min()) - 2, int(r.max()) + 3
    M = d['z'][max(0, r0):r1, max(0, c0):c1].astype(np.float64)
    return _bilineal(M, c - max(0, c0), r - max(0, r0))


def genera_relieve(region):
    x0, z0, x1, z1 = REGIONES[region]['datos']
    X, Z = np.meshgrid(np.arange(x0, x1 + .01, PASO), np.arange(z0, z1 + .01, PASO))
    E, N = a_utm(X, Z, region)
    t = _muestrea('mdt_litoral_50cm_2025.npz', E, N)
    otro = _muestrea('mdt_territorial_50cm_2021.npz', E, N)
    ambos = np.isfinite(t) & np.isfinite(otro)
    dif = float(np.median((t - otro)[ambos])) if ambos.any() else 0.0
    falta = np.isnan(t)
    t[falta] = otro[falta] + dif                       # tierra adentro, el de 2021 llevado a la cota del de 2025
    s = _muestrea('mds_litoral_50cm_2025.npz', E, N)
    s1 = _muestrea('mds_territorial_1m.npz', E, N)
    k = np.isnan(s) & np.isfinite(t)
    s[k] = s1[k]
    mar = np.isnan(t)
    t = np.where(mar & np.isnan(_dilata_nan(t, 6)), 0.0, t)      # mar abierto: cota 0; las rendijas se cosen
    t = _rellena(t)
    h = np.clip(np.nan_to_num(s - t), 0, 60)
    ruta = os.path.join(DERIVADOS, f'{region}_relieve')
    os.makedirs(DERIVADOS, exist_ok=True)
    np.savez_compressed(ruta + '.tmp.npz', suelo=np.round(t / .002).astype(np.int16), encima=np.round(h / .02).astype(np.int16), x0=x0, z0=z0, paso=PASO)
    os.replace(ruta + '.tmp.npz', ruta + '.npz')
    print(f'{region}: {t.shape[1]} × {t.shape[0]}, cotas {t.min():.2f}..{t.max():.2f}, relleno 2021 {falta.mean() * 100:.1f} % (desfase {dif:+.3f} m), mar {mar.mean() * 100:.1f} %, {os.path.getsize(ruta + ".npz") / 1e6:.2f} MB')


def _dilata_nan(M, n):
    """M con los huecos de menos de n celdas de ancho tapados (solo para distinguir rendija de mar)."""
    M = M.copy()
    for _ in range(n):
        h = np.isnan(M)
        P = np.pad(M, 1, constant_values=np.nan)
        V = np.stack([P[1 + a:P.shape[0] - 1 + a, 1 + c:P.shape[1] - 1 + c] for a, c in ((-1, 0), (1, 0), (0, -1), (0, 1))])
        ok = np.isfinite(V)
        k = h & (ok.sum(0) > 0)
        M[k] = (np.where(ok, V, 0).sum(0) / np.maximum(ok.sum(0), 1))[k]
    return M


def _dentro(anillo, x, z):
    """Punto dentro del anillo; x, z arrays."""
    r = np.asarray(anillo, float)
    if np.size(x) * len(r) < 4000000:                       # pocos puntos: todas las aristas de una vez
        a, X, Z = np.roll(r, 1, 0), np.reshape(x, (-1, 1)), np.reshape(z, (-1, 1))
        k = (a[:, 1] > Z) != (r[:, 1] > Z)
        dz = r[:, 1] - a[:, 1]
        k &= X < (r[:, 0] - a[:, 0]) * (Z - a[:, 1]) / np.where(dz == 0, 1, dz) + a[:, 0]
        return (k.sum(1) % 2 == 1).reshape(np.shape(x))
    c = np.zeros(np.shape(x), bool)
    for (x0, z0), (x1, z1) in zip(np.roll(r, 1, 0), r):
        if z0 != z1:
            c ^= ((z0 > z) != (z1 > z)) & (x < (x1 - x0) * (z - z0) / (z1 - z0) + x0)
    return c


def _miembros(zip_, capa):
    """Entidades de un GML del Catastro, una a una y como texto."""
    import re
    import zipfile
    z = zipfile.ZipFile(zip_)
    n = next(q for q in z.namelist() if q.endswith(capa + '.gml'))
    resto = ''
    with z.open(n) as f:
        while t := f.read(1 << 22):
            trozos = re.split(r'</(?:gml:featureMember|member)>', resto + t.decode('utf-8', 'replace'))
            resto = trozos.pop()
            yield from trozos


def _anillos(txt, region):
    """[[contorno, *huecos], …] de una entidad, en ejes de juego y con area() > 0."""
    import re
    out = []
    for p in re.findall(r'<gml:PolygonPatch>(.*?)</gml:PolygonPatch>', txt, re.S):
        an = []
        for q in re.findall(r'<gml:posList[^>]*>([^<]*)<', p):
            v = np.array(q.split(), float).reshape(-1, 2)
            x, z = a_juego(v[:, 0], v[:, 1], region)
            r = [(round(float(a), 2), round(float(b_), 2)) for a, b_ in zip(x, z)][:-1]
            if len(r) > 2:
                an.append(r)
        if an:
            out.append(an)
    return out


def genera_catastro(region):
    """Huellas con su altura medida en el MDS, y parcelas. Sin direcciones ni números de portal: ni se leen."""
    import re
    x0, z0, x1, z1 = REGIONES[region]['datos']
    r = np.load(os.path.join(DERIVADOS, f'{region}_relieve.npz'))
    S, H = r['suelo'] * .002, r['encima'] * .02
    X, Z = np.meshgrid(np.arange(x0, x1 + .01, PASO), np.arange(z0, z1 + .01, PASO))
    toca = lambda a: max(q[0] for q in a) > x0 and min(q[0] for q in a) < x1 and max(q[1] for q in a) > z0 and min(q[1] for q in a) < z1  # noqa: E731
    bu = os.path.join(CRUDO, 'catastro', 'A.ES.SDGC.BU.43093.zip')
    casa = {}
    for t in _miembros(bu, 'building'):
        m = re.search(r'bu-ext2d:Building gml:id="ES\.SDGC\.BU\.(\w+)"', t)
        if m:
            u, a = re.search(r'currentUse>([^<]+)<', t), re.search(r'<bu-core2d:beginning>(\d{4})', t)
            casa[m[1]] = (u[1].split('_')[-1] if u else None, int(a[1]) if a else None)
    partes = []
    for t in _miembros(bu, 'buildingpart'):
        m = re.search(r'BuildingPart gml:id="ES\.SDGC\.BU\.(\w+)"', t)
        if not m:
            continue
        for k, an in enumerate(_anillos(t, region)):
            if not toca(an[0]):
                continue
            a = np.array(an[0])
            i0, i1 = np.searchsorted(X[0], (a[:, 0].min(), a[:, 0].max())); j0, j1 = np.searchsorted(Z[:, 0], (a[:, 1].min(), a[:, 1].max()))
            v = (slice(j0, j1 + 1), slice(i0, i1 + 1))
            d = _dentro(an[0], X[v], Z[v])
            for hueco in an[1:]:
                d &= ~_dentro(hueco, X[v], Z[v])
            h, s_ = H[v][d], S[v][d]
            plantas = int(re.search(r'numberOfFloorsAboveGround>(\d+)', t)[1])
            q = [round(float(c), 2) for c in np.percentile(h, (20, 50, 85))] if len(h) > 6 else None
            uso, anyo = casa.get(m[1].split('_')[0], (None, None))
            partes.append(dict(id=m[1] + (f'_{k}' if k else ''), anillos=an, plantas=plantas, alto=q, suelo=round(float(np.median(s_)), 2) if len(s_) else None,
                               m2=round(float(d.sum()) * PASO ** 2, 1), uso=uso, anyo=anyo))
    parcelas = []
    for t in _miembros(os.path.join(CRUDO, 'catastro', 'A.ES.SDGC.CP.43093.zip'), 'cadastralparcel'):
        for an in _anillos(t, region):
            if toca(an[0]):
                parcelas.append(an)
    ruta = os.path.join(DERIVADOS, f'{region}_catastro.json')
    with open(ruta + '.tmp~', 'w') as f:
        json.dump(dict(fuente='Dirección General del Catastro (INSPIRE BU y CP); alturas: ICGC, superficie LiDAR 2025', partes=partes, parcelas=parcelas), f, separators=(',', ':'))
    os.replace(ruta + '.tmp~', ruta)
    print(f'{region}: {len(partes)} partes de edificio, {len(parcelas)} parcelas, {os.path.getsize(ruta) / 1e6:.2f} MB')


@lru_cache(None)
def catastro(region=None):
    """dict(partes=[dict(id, anillos, plantas, alto=[p20, p50, p85] sobre el suelo, suelo, m2, uso, anyo)], parcelas=[anillos])."""
    return json.load(open(os.path.join(DERIVADOS, f'{region or ficha().region}_catastro.json')))


def genera_horizonte(region, medio=640.0, celda=16.0):
    """Lo que hay más allá del relieve fino, en rejilla gruesa: cota (MDT de 25 m) y clase de cada celda contada sobre la ortofoto de 2,5 m
    (0 suelo claro, 1 arbolado, 2 tejado rojo, 3 cubierta o pavimento claro, 4 asfalto, 5 mar). Solo sale la clase, no la imagen."""
    from PIL import Image
    n = int(2 * medio / celda)
    c = (np.arange(n) + .5) * celda - medio
    X, Z = np.meshgrid(c, c)
    E, N = a_utm(X, Z, region)
    d = np.load(os.path.join(CRUDO, 'horizonte', 'mdt25_utm.npz'))
    cota = _bilineal(d['z'], (E - float(d['x0'])) / 25.0 - .5, (float(d['y0']) - N) / 25.0 - .5)
    votos = np.zeros((6, n, n))
    fotos = {}
    for a in np.linspace(-.42, .42, 7):
        for b_ in np.linspace(-.42, .42, 7):
            e, m = a_utm(X + a * celda, Z + b_ * celda, region)
            rgb = np.zeros((n, n, 3))
            for x0 in (319000, 327000):
                for y0 in (4534000, 4542000):
                    k = (e >= x0) & (e < x0 + 8000) & (m >= y0) & (m < y0 + 8000)
                    if k.any():
                        if (x0, y0) not in fotos:
                            fotos[x0, y0] = np.asarray(Image.open(os.path.join(CRUDO, 'horizonte', f'orto_2m5_{x0}_{y0}.jpg')).convert('RGB'), float)
                        q = fotos[x0, y0]
                        rgb[k] = q[np.clip(((y0 + 8000 - m[k]) / 2.5).astype(int), 0, q.shape[0] - 1), np.clip(((e[k] - x0) / 2.5).astype(int), 0, q.shape[1] - 1)]
            r, g, b2 = rgb[..., 0], rgb[..., 1], rgb[..., 2]
            L = rgb.mean(-1)
            t = np.where((L < 116) & (g >= r - 5), 1, np.where((r > g * 1.18) & (r > 120), 2, np.where(L > 196, 3, np.where((abs(r - b2) < 18) & (L < 170), 4, 0))))
            t = np.where((cota < .6) & (b2 >= r), 5, t)
            np.add.at(votos, (t, *np.indices(t.shape)), 1)
    clase = np.where(votos[2] > 9, 2, votos.argmax(0)).astype(np.uint8)
    ruta = os.path.join(DERIVADOS, f'{region}_horizonte.npz')
    np.savez_compressed(ruta + '.tmp.npz', cota=np.round(cota * 20).astype(np.int16), clase=clase, tejado=votos[2].astype(np.uint8), medio=medio, celda=celda)
    os.replace(ruta + '.tmp.npz', ruta)
    print(f'{region}: horizonte {n}×{n}, clases', np.bincount(clase.ravel(), minlength=6).tolist())


@lru_cache(None)
def horizonte(region=None):
    d = np.load(os.path.join(DERIVADOS, f'{region or ficha().region}_horizonte.npz'))
    return dict(cota=d['cota'] * .05, clase=d['clase'], tejado=d['tejado'], medio=float(d['medio']), celda=float(d['celda']))


if ficha().region == 'mp_jaen' and __name__ != '__main__':      # las calles del barrio llevan su propio trazado: ja_calles.engancha() pone aquí sus cotas y sus capas
    from . import ja_calles  # noqa: E402,F401


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'genera':
        for r_ in sys.argv[2:] or REGIONES:
            genera_relieve(r_)
            genera_catastro(r_)
            genera_horizonte(r_)
