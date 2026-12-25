"""Qué hay en cada casa de Albanchez: estilo, fachadas, huecos y añadidos. Solo datos; el dibujo está en casas.py.

    plan(D) → {id de parte: Casa}          Casa → fachadas (una por arista libre) → huecos y extras

Cómo se decide, por orden:
  1. reglas del pueblo (este archivo): ritmo irregular, pocos huecos y pequeños, puerta a la cota de la calle;
  2. derived/fachadas_reales.json: lo medido en las fotos, casa por casa (formato en CONTRATO.md). Sustituye los huecos y extras
     de esa fachada y los campos de estilo que traiga;
  3. AFINADO (abajo): retoques a mano, para corregir una casa concreta sin tocar las reglas.

Cotas: en el plan `v` es la cota absoluta del juego (y), no la altura sobre la calle. `u` va de 0 (extremo izquierdo visto desde
fuera, que es arista.b) a W.
"""
import copy
import json
import math
import os
import re
from dataclasses import dataclass, field

import numpy as np

from . import base as b
from . import casas_tejados as ct

# ------------------------------------------------------------------------------------------------ catálogo (derived/estilo.json)
def _estilo_json():
    f = os.path.join(b.DERIVADOS, 'estilo.json')
    try:
        return json.load(open(f, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


PALETA = _estilo_json().get('paleta', {})
# color medio de cada textura (lineal): de materials.json, para que «color de la foto / media» sea el tinte
BASES = dict(alb_cal=(0.732, 0.722, 0.689), alb_cal_vieja=(0.627, 0.569, 0.486), alb_mamposteria_cal=(0.721, 0.702, 0.659), alb_zocalo=(0.262, 0.260, 0.251),
             alb_laja=(0.188, 0.168, 0.148), alb_madera=(0.207, 0.112, 0.057), alb_teja=(0.209, 0.153, 0.107), alb_ladrillo=(0.514, 0.348, 0.240),
             louver=(0.6575, 0.6575, 0.6575), corrugated=(0.402, 0.450, 0.426), alb_esquisto=(0.303, 0.250, 0.191),
             concrete=(0.36, 0.35, 0.33))
# los suelos colisionan y se desenvuelven en planta (b.SUELOS): en una pared, su material hermano
PARED = dict(alb_cemento='concrete', alb_hormigon='concrete', alb_losa='concrete', alb_canto='alb_laja', alb_tierra='alb_cal_vieja')
_mj = os.path.join(b.DERIVADOS, '..', '..', '..', '..', 'public', 'assets', 'env', 'textures', 'materials.json')
if os.path.exists(_mj):
    _q = json.load(open(_mj, encoding='utf-8'))
    BASES.update({k: tuple(v['avg'][:3]) for k, v in _q.get('materials', _q).items() if k in BASES and v.get('avg')})


PIEDRAS = ('alb_laja', 'alb_esquisto', 'alb_ladrillo')
LUMA = (0.2126, 0.7152, 0.0722)


def doma(t, mat):
    """Color lineal medido en una foto, sin lo que puso la luz de ese día. Las fachadas en sombra salen azuladas y en el juego la sombra vuelve a
    azulear: al zócalo se le quita casi todo ese azul. En la piedra el color medido es el de la pieza, y teñida la junta igual, el mortero salía
    naranja: se queda con la mitad de la saturación."""
    y = sum(a * k for a, k in zip(t, LUMA))
    if y < 1e-4:
        return list(t)
    if mat in ('alb_zocalo', 'alb_laja'):                               # de la foto a pleno sol sale un gris que en el juego, con su grano y su suciedad, quedaba en negro
        k = (0.085 + 0.62 * y) / y
        t = [a * k for a in t]
        y *= k
    if mat == 'alb_zocalo':
        r, g, z = t
        m = (r + g) / 2
        if z < 0.62 * m:                                                    # granito proyectado y demás pardos: igualar rojo y verde los volvía verde oliva
            return [y + (a - y) * 0.62 for a in t]
        return [(r + (m - r) * 0.6) * 1.06, (g + (m - g) * 0.6) * 0.98, 0.93 * min(z, m * (0.95 + 0.12 * max(0.0, z / m - 1.0)))]
    if mat in PIEDRAS:
        return [y * (max(1e-4, a) / y) ** 0.5 * q for a, q in zip(t, (1.06, 1.0, 0.91))]
    return list(t)


def pal(nombre, defecto, mat=None, k=1.0):
    """Color de la paleta como tinte de `mat` (o color directo si es pintura). Si pide más luz de la que da la textura, baja a la vez los tres canales."""
    t = doma(b.hexa(PALETA.get(nombre, defecto), None)[:3], mat)
    if mat in BASES:
        t = [a / max(1e-3, c) for a, c in zip(t, BASES[mat])]
    m = max(1.0, max(t) * k)
    return tuple(max(0.0, v * k / m) for v in t) + (1.0,)


BLANCOS = [(1.0, 1.0, 1.0), (0.97, 0.97, 0.965), (1.0, 0.985, 0.95), (0.95, 0.95, 0.945), (1.0, 0.97, 0.92), (0.93, 0.925, 0.91)]
CREMAS = [(1.0, 0.92, 0.80), (0.98, 0.90, 0.74), (0.95, 0.86, 0.72)]
M_ = 'alb_madera'
CARP = dict(marron=pal('madera_puerta_marron', '#4a2718'), blanca=(0.62, 0.61, 0.58, 1), verde=pal('persiana_cajon_verde', '#2e5145'), miel=pal('madera_miel', '#ae763c'),
            gris=(0.30, 0.31, 0.32, 1), negra=pal('madera_puerta_oscura', '#2c211a'))
ENROLLABLE = [(pal('persiana_marfil', '#b8ac92', 'louver'), 50), (pal('persiana_verde_agua', '#8a9c8e', 'louver'), 14), (pal('persiana_burdeos', '#65301f', 'louver'), 12),
              (pal('persiana_marron', '#8a5c33', 'louver'), 12), (pal('persiana_salmon', '#a88474', 'louver'), 6), ((0.95, 0.94, 0.90, 1), 14)]
ALICANTINA = [(pal('persiana_verde', '#5f7f68', 'louver'), 45), (pal('persiana_verde_clara', '#a9ab95', 'louver'), 35), ((0.40, 0.42, 0.24, 1), 20)]
POSTIGOS = [(pal('madera_miel', '#ae763c', M_), 50), (pal('madera_puerta_marron', '#4a2718', M_), 50)]
VISILLOS = [(0.55, 0.53, 0.48), (0.62, 0.60, 0.56), (0.42, 0.37, 0.30), (0.30, 0.32, 0.34)]
PUERTAS = [(('madera', pal('madera_puerta_marron', '#4a2718', M_), 'plafones'), 24), (('madera', pal('madera_puerta_rojiza', '#73482d', M_), 'cuarterones'), 16),
           (('madera', pal('madera_puerta_oscura', '#2c211a', M_), 'tablas'), 14), (('madera', pal('madera_puerta_pino_viejo', '#96704a', M_), 'tablas'), 9),
           (('madera', pal('madera_tablon_viejo', '#4b3929', M_), 'cuarterones'), 8), (('aluminio', (0.72, 0.73, 0.71, 1), ''), 12), (('aluminio', CARP['marron'], ''), 5),
           (('chapa', (0.105, 0.115, 0.118, 1), ''), 7), (('chapa', pal('hierro_verde', '#1f5a32'), ''), 5)]
GARAJES = [(('seccional', pal('garaje_marron', '#512c18', M_)), 25), (('plegada', pal('garaje_rojo', '#822b25')), 18), (('ondulada', pal('garaje_gris_azul', '#75848a', 'corrugated')), 25),
           (('plegada', pal('garaje_gris_plaza', '#888d91')), 22), (('enrollable', (0.55, 0.55, 0.53, 1)), 10)]
# suelos de azotea: en la ortofoto la mediana es R/G 1,23 (de 1,0 a 1,5) y tan clara como la teja; el baldosín rojo vivo es la excepción
AZOTEAS = [(('alb_ladrillo', (0.46, 0.27, 0.19, 1.0)), 22), (('concrete', (0.70, 0.55, 0.60, 1.0)), 26), (('concrete', (0.78, 0.68, 0.74, 1.0)), 22), (('concrete', (0.64, 0.66, 0.85, 1.0)), 22),
           (('concrete', (0.45, 0.46, 0.60, 1.0)), 8)]
# zócalos: (material, tinte, vuelo, remate, peso)
# enfoscado de cemento sin pintar: la textura concrete tira mucho a amarillo y sin compensar las medianeras salen verde oliva
GRIS_CEMENTO = (0.74, 0.79, 1.0, 1.0)
ZOCALOS = [(('alb_zocalo', pal('zocalo_rugoso_punta_era', '#66625c', 'alb_zocalo', 1.12), 0.025, False), 17), (('alb_zocalo', pal('zocalo_rugoso_virgen', '#5d5a52', 'alb_zocalo', 1.12), 0.025, False), 16),
           (('alb_zocalo', pal('zocalo_gris_azulado', '#74767c', 'alb_zocalo'), 0.012, True), 11), (('alb_zocalo', pal('zocalo_gris_oscuro', '#383835', 'alb_zocalo', 1.15), 0.015, False), 12),
           (('alb_zocalo', pal('zocalo_granito_proyectado', '#65543f', 'alb_zocalo', 1.15), 0.02, True), 9), (('alb_laja', pal('laja_gris_azulada', '#54554f', 'alb_laja', 1.2), 0.03, True), 6),
           (('alb_laja', pal('laja_gris_clara', '#878070', 'alb_laja'), 0.03, True), 5), (('alb_laja', pal('laja_ocre', '#8f6a48', 'alb_laja'), 0.03, False), 5),
           (('alb_cal', pal('zocalo_ocre', '#b58f55', 'alb_cal'), 0.004, False), 4), (None, 13)]


@dataclass
class Hueco:
    """tipo: puerta | ventana | balcon | garaje | escaparate | arco | ventanuco. u0..u1 × v0..v1 (v0 = umbral o alféizar)."""
    tipo: str
    u0: float
    u1: float
    v0: float
    v1: float
    d: dict = field(default_factory=dict)                 # material, color, hojas, reja, persiana, color_persiana, tejadillo, macetas…

    @property
    def uc(self):
        return (self.u0 + self.u1) / 2


@dataclass
class Extra:
    tipo: str                                             # farol | bajante | contador | buzon | cables | portal | placa | toldo | maceta | aire | antena | gargola | caja
    u: float
    v: float
    d: dict = field(default_factory=dict)


@dataclass
class Fachada:
    arista: object
    i: int                                                # índice de la arista en su parte
    W: float
    detalle: int                                          # 2 calle dentro de la zona, 1 patios y bordes, 0 lejos
    suelo: list = field(default_factory=list)             # [(u, y)] cota del suelo al pie
    tope: list = field(default_factory=list)              # [(u, y)] coronación del muro
    huecos: list = field(default_factory=list)
    extras: list = field(default_factory=list)
    zocalo: tuple = None                                  # (material, tinte, alto, a_nivel, remate)
    muro: tuple = None                                    # (material, tinte) si no es el de la casa
    corona: str = None                                    # alero_teja | cornisa | rasilla | pretil
    cornisa: tuple = None                                 # tinte de la moldura si se ha medido (si no, el de la casa)
    frente: float = 9.0                                   # distancia a la fachada de enfrente
    real: bool = False
    ficha: dict = field(default_factory=dict)             # la entrada de fachadas_reales.json tal cual: de ahí salen parches, barandal, cadena, enredadera…
    vis: float = 5.0                                      # metros de calle desde los que se ve la coronación (casas._a_la_vista); 99 = no se ve

    def suelo_en(self, u):
        return float(np.interp(u, [q[0] for q in self.suelo], [q[1] for q in self.suelo]))

    def tope_en(self, u):
        return float(np.interp(u, [q[0] for q in self.tope], [q[1] for q in self.tope]))


@dataclass
class Estilo:
    muro: tuple
    medianera: tuple
    zocalo: tuple
    carp: tuple
    persiana: tuple
    cierre: str                                           # persiana | postigo | visillo
    reja: str
    balcon: str
    mensula: str
    canto: str
    alfeizar: str
    puerta: tuple                                         # (clase, color, dibujo)
    teja: tuple
    chapa: tuple
    azotea: tuple
    blanco: bool                                          # canto de las tejas encalado
    cumbrera_blanca: bool
    corona: str
    cornisa: tuple
    canalon: bool
    remate_pretil: str
    vieja: float
    fondo: float
    hierro: tuple = (0.03, 0.03, 0.032, 1)
    antepecho: str = 'ciego'                              # ciego | pilares | ladrillo | barandal


@dataclass
class Casa:
    parte: object
    ref: str
    estilo: Estilo
    techo: object
    fachadas: list = field(default_factory=list)
    niveles: list = field(default_factory=list)


# esquinas y pilastras de ladrillo a la vista bajo la cal: {(parte, arista): [dict(u, y, lado)]}, medidas en las fotos 025 y 026
CADENAS = {(ct.TORRE, 4): [dict(u=(0.0, 1.0), y=(11.55, 16.55), lado=0)],
           (ct.TORRE, 0): [dict(u=(7.90, 8.62), y=(13.6, 15.98), lado=None), dict(u=(9.58, 10.117), y=(13.2, 16.55), lado=None)]}

# medianeras que asoman sobre el tejado de la casa de al lado y llevan fachada medida (la torre de la foto 025)
SOBRE = {(ct.TORRE, 0)}

# Traseras que dan a la Huerta y se ven enteras desde la carretera: cada cuerpo con su encalado y su bajante (sitio en tanto por uno del ancho),
# que de lejos es lo que separa una casa de otra. {parte: (material, tinte, bajante o None)}
TRASERAS = {
    '2673514WG7227S_part1': ('alb_cal', (1.0, 0.985, 0.95), 0.93), '2673515WG7227S_part1': ('alb_cal', (0.98, 0.90, 0.74), None), '2673515WG7227S_part2': ('alb_mamposteria_cal', (0.96, 0.93, 0.87), 0.06),
    '2673516WG7227S_part1': ('alb_cal_vieja', (0.98, 0.965, 0.93), 0.965), '2673517WG7227S_part1': ('alb_mamposteria_cal', (0.90, 0.86, 0.78), 0.03),
    '2673518WG7227S_part2': ('alb_cal', (0.97, 0.975, 0.97), None), '2673518WG7227S_part1': ('alb_cal_vieja', (0.95, 0.90, 0.80), None),
    '2673519WG7227S_part2': ('alb_cal', (0.96, 0.93, 0.86), 0.5)}

# retoques a mano: {(id de parte, índice de arista o None): dict(campo=valor)} sobre Fachada
AFINADO = {
    # hastial de la nave baja de San Fernando: salía como una losa lisa a la derecha de la calle. Mampostería encalada, ventana con reja y su mazo de cables
    ('2773502WG7227S_part1', 1): dict(muro=('alb_mamposteria_cal', (1.0, 0.985, 0.95, 1.0)), vis=4.0, zocalo=('alb_cal', (0.41, 0.40, 0.375, 1.0), 0.55, False, False, 0.018),
                                      huecos=[Hueco('ventana', 1.75, 2.65, -5.15, -4.05, dict(reja='cresta', cierre='persiana', persiana=0.35, color_persiana=(0.62, 0.56, 0.44, 1), recercado=None, vis=3.0)),
                                              Hueco('ventanuco', 3.75, 4.2, -4.75, -4.2, dict(reja='barrotes', vis=3.5))],
                                      extras=[Extra('mechinal', 0.95, -4.05, {}), Extra('rejilla', 3.2, -6.1, {}), Extra('gargola', 0.45, -3.75, {})]),
}


def pesa(r, op):
    """elige de [(valor, peso), …]."""
    t = r.random() * sum(p for _, p in op)
    for v, p in op:
        t -= p
        if t <= 0:
            return v
    return op[-1][0]


def c4(c, k=1.0):
    return tuple(min(1.0, v * k) for v in c[:3]) + (1.0,)


def estilo(ed, p):
    """Estilo de un inmueble: todas sus partes lo comparten; sale siempre igual para la misma referencia. Frecuencias de estilo.json."""
    r = b.azar('estilo', ed.ref)
    anio = ed.anio or 1950
    mal = ed.estado not in ('functional', 'funcional', None, '')
    vieja = min(1.0, max(0.0, (1975 - anio) / 60)) * 0.7 + 0.3 * r.random() + (0.35 if mal else 0.0)
    k = r.uniform(0.94, 1.0)
    if vieja > 0.72 and r.random() < 0.5:
        m = 'alb_cal_vieja'
    elif vieja > 0.62 and r.random() < 0.28:
        m = 'alb_mamposteria_cal'
    else:
        m = 'alb_cal'
    tin = c4(r.choice(CREMAS) if r.random() < 0.07 else r.choice(BLANCOS), k)
    med = pesa(r, [((m, c4(tin, 0.93)), 50), (('alb_cal_vieja', c4((0.96, 0.95, 0.92))), 18), (('concrete', GRIS_CEMENTO), 16), (('alb_zocalo', c4((1.0, 0.98, 0.92))), 8),
                   (('alb_ladrillo', c4((0.62, 0.42, 0.36))), 5)])
    q = pesa(r, ZOCALOS)
    # (material, tinte, alto en el punto más alto de la acera, a nivel, remate, vuelo)
    zoc = None if q is None else (q[0], c4(q[1], r.uniform(0.92, 1.05)), round(r.uniform(0.5, 0.92), 2), r.random() < 0.76, q[3], q[2])
    cn = pesa(r, [('marron', 40), ('blanca', 24), ('verde', 5), ('miel', 16), ('gris', 7), ('negra', 8)])
    cierre = pesa(r, [('persiana', 60), ('alicantina', 25), ('postigo', 7), ('visillo', 8)])
    return Estilo(
        muro=(m, tin), medianera=med, zocalo=zoc, carp=c4(CARP[cn]), persiana=pesa(r, ALICANTINA if cierre == 'alicantina' else ENROLLABLE), cierre=cierre,
        reja=pesa(r, [('barrotes', 30), ('nudos', 13), ('rombo', 12), ('panza', 8), ('equis', 13), ('celosia', 8), ('cresta', 8), ('dentro', 10)]),
        balcon=pesa(r, [('barrotes', 34), ('nudos', 19), ('volutas', 31), ('corazones', 5), ('panzuda', 11)]),
        mensula=pesa(r, [('curva', 55), ('recta', 22), (None, 23)]), canto=pesa(r, [('marmol', 50), ('obra', 44), ('azulejo', 6)]),
        alfeizar=pesa(r, [('marmol', 40), ('obra', 34), ('teja', 26)]), puerta=pesa(r, PUERTAS),
        teja=('alb_teja', c4(pesa(r, [((1.0, 1.0, 1.0), 55), ((1.0, 0.97, 0.92), 22), ((1.0, 0.80, 0.68), 13), ((0.87, 0.57, 0.47), 7), ((1.0, 0.46, 0.38), 3)]), r.uniform(0.9, 1.0))),
        chapa=('corrugated', c4(r.choice([(0.66, 0.585, 0.60), (0.53, 0.465, 0.46), (0.80, 0.70, 0.70)]))),
        azotea=(lambda q, k: (q[0], c4(q[1], k)))(pesa(r, AZOTEAS), r.uniform(0.85, 1.05)),
        blanco=r.random() < 0.6, cumbrera_blanca=r.random() < 0.5,
        corona=pesa(r, [('dientes', 22), ('dientes_vistos', 10), ('cornisa', 20), ('rasilla', 10), ('alero_teja', 28), ('losa', 8)]),
        cornisa=pesa(r, [(c4((0.95, 0.95, 0.94)), 25), (pal('cornisa_ocre', '#c79a5c', 'alb_cal'), 50), (pal('cornisa_gris_oscura', '#4b4f52', 'alb_cal'), 25)]),
        canalon=r.random() < 0.2, remate_pretil=pesa(r, [('teja', 55), ('obra', 30), ('losa', 15)]), vieja=vieja, fondo=r.uniform(0.19, 0.31),
        hierro=c4(b.hexa(PALETA.get('hierro_verde', '#1f5a32'), None)) if r.random() < 0.15 else c4((0.030, 0.030, 0.032)),
        antepecho=pesa(r, [('ciego', 52), ('pilares', 24), ('ladrillo', 14), ('barandal', 10)]))


# ------------------------------------------------------------------------------------------------ geometría de la fachada
def simplifica(q, tol):
    """Douglas-Peucker sobre [(u, v)]."""
    if len(q) < 3:
        return list(q)
    (u0, v0), (u1, v1) = q[0], q[-1]
    d = [abs(v - (v0 + (v1 - v0) * (u - u0) / max(1e-9, u1 - u0))) for u, v in q]
    i = int(np.argmax(d))
    if d[i] <= tol:
        return [q[0], q[-1]]
    return simplifica(q[:i + 1], tol)[:-1] + simplifica(q[i:], tol)


def linea_suelo(a):
    q = sorted((a.largo - s, y) for s, y in a.suelo)
    return simplifica(q, 0.02) if len(q) > 1 else [(0.0, q[0][1]), (a.largo, q[0][1])]


def linea_tope(t, i, a):
    """coronación del muro a lo largo de la arista."""
    if t.tipo == 'azotea':
        y = t.parte.alero + t.pretil.get(i, 0.0)
        return [(0.0, y), (a.largo, y)]
    n = max(2, int(a.largo / 0.25))
    q = [(a.largo * k / n, t.en(a.punto(a.largo * (1 - k / n)))) for k in range(n + 1)]
    return simplifica(q, 0.015)


class Enfrente:
    """Distancia desde un punto de fachada a la pared de enfrente."""

    def __init__(self, D):
        A = [a for a in D.aristas() if a.tipo in ('calle', 'exterior', 'patio')]
        self.a = np.array([a.a for a in A])
        self.d = np.array([a.b for a in A]) - self.a
        self.ar = A

    def __call__(self, x, zz, nx, nz, tope=14.0):
        ox, oz = x + nx * 0.05 - self.a[:, 0], zz + nz * 0.05 - self.a[:, 1]
        den = nx * self.d[:, 1] - nz * self.d[:, 0]
        with np.errstate(divide='ignore', invalid='ignore'):
            t = (-ox * self.d[:, 1] + oz * self.d[:, 0]) / den
            s = (-ox * nz + oz * nx) / den
        ok = (np.abs(den) > 1e-6) & (t > 0) & (s >= 0) & (s <= 1) & (t < tope)
        if not ok.any():
            return tope, None
        i = int(np.argmin(np.where(ok, t, 1e9)))
        return float(t[i]) + 0.05, self.ar[i]


# ------------------------------------------------------------------------------------------------ reparto de huecos
def _columnas(W, r, detalle):
    """centros de las calles de huecos: pocos y con ritmo irregular."""
    if W < 1.25:
        return []
    m = 0.62
    if W < 2.4:
        return [W / 2 + r.uniform(-0.1, 0.1)] if r.random() < (0.7 if W > 1.7 else 0.35) else []
    paso = r.uniform(1.9, 2.9) if detalle > 1 else r.uniform(2.4, 3.8)
    n = max(1, int((W - 2 * m) / paso + 0.45))
    if n == 1 and W > 3.4 and r.random() < 0.6:
        n = 2
    L = W - 2 * m
    out = []
    for i in range(n):
        out.append(m + L * (i + 0.5) / n + r.uniform(-0.16, 0.16) * L / n)
    return out


def _cabe(hs, u0, u1, v0, v1, m=0.28):
    return all(u1 + m <= h.u0 or u0 - m >= h.u1 or v1 + 0.12 <= h.v0 or v0 - 0.12 >= h.v1 for h in hs)


def _reparte(casa, f, ed, portal, principal):
    """Inventa los huecos de una fachada con las reglas del pueblo."""
    st, a, W, p = casa.estilo, f.arista, f.W, casa.parte
    r = b.azar('huecos', p.id, f.i)
    hs = f.huecos
    col = _columnas(W, r, f.detalle)
    niveles = casa.niveles
    dh = niveles[1] - niveles[0]
    ciega = f.detalle > 1 and not principal and r.random() < (0.30 if W < 3.2 else 0.12)
    if f.detalle < 2 and r.random() < 0.14:
        ciega = True
    calle = a.tipo == 'calle'

    def mete(tipo, u, ancho, v0, v1, **d):
        u0 = min(max(u - ancho / 2, 0.34), W - 0.34 - ancho)
        if u0 < 0.3 or v1 - v0 < 0.35 or v1 > min(f.tope_en(u0), f.tope_en(u0 + ancho)) - 0.24 or not _cabe(hs, u0, u0 + ancho, v0, v1):
            return None
        hs.append(Hueco(tipo, round(u0, 3), round(u0 + ancho, 3), round(v0, 3), round(v1, 3), d))
        return hs[-1]

    def alto_suelo(u, w):
        return max(f.suelo_en(max(0, u - w / 2)), f.suelo_en(min(W, u + w / 2)))

    if p.area > 250 and p.techo.get('cubierta') == 'chapa' and 'industrial' in (ed.uso or ''):       # nave: portón en los testeros y ventanas altas corridas
        if W < 16:
            g = alto_suelo(W / 2, 3.4)
            mete('garaje', W / 2, 3.4, g + 0.02, min(g + 2.8, f.tope_en(W / 2) - 0.5), clase='plegada', color=c4((0.20, 0.27, 0.24)))
        else:
            n = int(W / 4.3)
            for i in range(n):
                t = f.tope_en(W * (i + 0.5) / n)
                if t - alto_suelo(W * (i + 0.5) / n, 2.2) > 1.9:
                    mete('ventana', W * (i + 0.5) / n, 2.2, t - 1.10, t - 0.42, reja='dentro', cierre='visillo', visillo=None, persiana=0.0, hojas=2, planta=1)
        return
    # ---- puerta
    pu = None
    if principal and W > 1.3:
        pu = portal.arista.largo - portal.s if portal else (r.choice(col) if col else W / 2)
        ancho = 0.95 if st.puerta[0] != 'aluminio' else 1.05
        if W > 3.2 and r.random() < 0.22:
            ancho = r.uniform(1.25, 1.5)
        ancho = min(ancho, W - 0.7)
        if ancho > 0.7:
            g = alto_suelo(min(max(pu, 0.34 + ancho / 2), W - 0.34 - ancho / 2), ancho)
            mont = r.random() < 0.22
            h = mete('puerta', pu, ancho, g + r.uniform(0.04, 0.17), g + 0.12 + (2.45 if mont else r.uniform(2.02, 2.14)), montante=mont, hojas=2 if ancho > 1.2 else 1,
                     tejadillo=r.random() < 0.30, cortina=r.random() < 0.30, tablon=r.random() < 0.05, numero=portal.numero if portal else None)
            if h:
                pu = h.uc
    # ---- garaje
    if calle and f.detalle > 1 and W > 4.3 and not ciega and r.random() < (0.45 if ed.uso and 'industrial' in ed.uso.lower() else 0.13):
        u = W - 1.75 if (pu or W) < W / 2 else 1.75
        w = r.uniform(2.3, 2.75)
        g = alto_suelo(u, w)
        lo = min(f.suelo_en(max(0, u - w / 2)), f.suelo_en(min(W, u + w / 2)))
        if g - lo < 0.45:
            mete('garaje', u, w, g + 0.02, g + r.uniform(2.15, 2.4), **dict(zip(('clase', 'color'), pesa(r, GARAJES))))
    if ciega:
        if W > 1.6 and r.random() < 0.7:
            u = r.uniform(0.6, W - 0.6)
            k = [y for y in niveles if y > alto_suelo(u, 0.6) - 0.5]
            if k:
                y = r.choice(k[:2])
                mete('ventanuco', u, r.uniform(0.42, 0.62), max(y + 1.25, alto_suelo(u, 0.6) + 1.3), max(y + 1.25, alto_suelo(u, 0.6) + 1.3) + r.uniform(0.45, 0.7),
                     cierre=r.choice(['postigo', 'visillo']), reja='dentro' if r.random() < 0.4 else 'ninguna')
        return
    apais = r.random() < 0.42                                                # ancho, alto y antepecho que se repiten en la casa
    aw, ah, ap = (r.uniform(1.1, 1.38), r.uniform(0.95, 1.12), 1.0) if apais and W > 2.4 else (r.uniform(0.84, 1.04), r.uniform(1.2, 1.5), 0.78)
    balcones = 0
    for u in col:
        g = alto_suelo(u, aw)
        disp = [y for y in niveles if y > g - 0.65]
        for j, y in enumerate(disp):
            arriba = j == len(disp) - 1
            techo = f.tope_en(u) - (casa.techo.pretil.get(f.i, 0.0) if casa.techo.tipo == 'azotea' else 0.0)
            if y + 1.2 > techo:
                continue
            if j == 0 and y - g < 1.4:                                       # planta de la calle
                if pu is not None and abs(u - pu) < 0.9:
                    continue
                t = pesa(r, [('ventana', 62), ('ventanuco', 14), (None, 24)]) if calle else pesa(r, [('ventana', 45), ('puerta2', 14), (None, 41)])
                s = max(y + ap, g + 0.75)
                if t == 'ventana':
                    mete('ventana', u, aw * r.uniform(0.95, 1.08), s, min(s + ah, techo - 0.3), reja=st.reja if r.random() < 0.86 else 'dentro', planta=0)
                elif t == 'ventanuco':
                    mete('ventanuco', u, r.uniform(0.45, 0.65), s + 0.35, s + 0.35 + r.uniform(0.5, 0.75), reja='dentro', planta=0)
                elif t == 'puerta2':
                    mete('puerta', u, 0.85, g + 0.05, g + 2.08, secundaria=True, hojas=1)
                continue
            libre = y - g
            if calle and f.detalle > 1 and j >= 1 and balcones < 2 and libre > 2.35 and f.frente > 2.3 and y + 2.2 < techo and W > 2.6 and r.random() < (0.44 if j == 1 else 0.12):
                if mete('balcon', u, r.uniform(0.9, 1.05), y + 0.03, y + r.uniform(2.05, 2.15), planta=j, baranda=st.balcon, macetas=r.choice([0, 0, 1, 2, 2, 3])):
                    balcones += 1
                    continue
            if r.random() < (0.13 if calle else 0.4):
                continue
            chica = arriba and len(disp) >= 3 or techo - y < 2.25
            if chica:
                h = min(r.uniform(0.62, 0.85), techo - 0.3 - (y + 0.7))
                s = min(y + 1.15, techo - 0.32 - h)
                mete('ventana' if h > 0.7 else 'ventanuco', u, min(aw, r.uniform(0.62, 0.9)), s, s + h, reja='ninguna', planta=j)
            elif calle and r.random() < 0.13:                               # hueco hasta el suelo con antepecho a haces
                mete('balcon', u, aw, y + 0.05, y + 2.1, planta=j, baranda='antepecho', macetas=0)
            else:
                mete('ventana', u, aw, y + ap, min(y + ap + ah, techo - 0.28), reja=st.reja if r.random() < 0.14 else 'ninguna', planta=j, macetas=1 if r.random() < 0.08 else 0)


def _cierra(casa, f):
    """Completa cada hueco: cierre, persiana, visillo, colores."""
    st = casa.estilo
    r = b.azar('cierres', casa.parte.id, f.i)
    for h in f.huecos:
        d = h.d
        if h.tipo in ('ventana', 'balcon', 'ventanuco'):
            c = d.get('cierre') or (st.cierre if h.tipo != 'ventanuco' else r.choice(['visillo', 'postigo', 'visillo']))
            d['cierre'] = c
            if c in ('persiana', 'alicantina'):
                d.setdefault('persiana', pesa(r, [(1.0, 32), (0.0, 12), (r.uniform(0.15, 0.4), 18), (r.uniform(0.55, 0.88), 38)]))
            elif c == 'visillo':
                d.setdefault('persiana', 0.0)
            d.setdefault('visillo', r.choice(VISILLOS) if r.random() < 0.7 else None)
            d.setdefault('color', st.carp)
            d.setdefault('madera', pesa(r, POSTIGOS))
            d.setdefault('color_persiana', st.persiana)
            d.setdefault('alfeizar', st.alfeizar)
            d.setdefault('hojas', 2 if h.u1 - h.u0 > 0.72 else 1)
            if f.detalle < 2 and d.get('reja') not in (None, 'ninguna'):     # en los patios, reja sencilla a haces
                d['reja'] = 'dentro' if r.random() < 0.4 else 'ninguna'
        elif h.tipo == 'puerta':
            if d.get('secundaria'):
                d.setdefault('clase', 'chapa')
                d.setdefault('color', c4(r.choice([CARP['verde'], (0.105, 0.115, 0.118), CARP['marron'], (0.40, 0.40, 0.38)])))
            d.setdefault('clase', st.puerta[0])
            d.setdefault('color', st.puerta[1])
            d.setdefault('dibujo', st.puerta[2] or 'plafones')


def _adorna(casa, f, principal):
    """Contador, buzón, número, cables, bajante, gárgolas y aire acondicionado."""
    r = b.azar('extras', casa.parte.id, f.i)
    W, ex = f.W, f.extras
    puerta = next((h for h in f.huecos if h.tipo == 'puerta' and not h.d.get('secundaria')), None)

    def libre(u, v, w, h):
        return w < u < W - w and all(u + w < q.u0 - 0.1 or u - w > q.u1 + 0.1 or v + h < q.v0 - 0.1 or v > q.v1 + 0.1 for q in f.huecos)
    lado = r.choice((-1, 1))
    if puerta:
        for s in (lado, -lado):
            u = puerta.uc + s * ((puerta.u1 - puerta.u0) / 2 + 0.24)
            # entre la puerta y el hueco de al lado, si están cerca, va en medio
            q = min((abs((h.u0 if s > 0 else h.u1) - (puerta.u1 if s > 0 else puerta.u0)) for h in f.huecos if h is not puerta and (h.uc - puerta.uc) * s > 0), default=9.0)
            if q < 0.22:
                continue
            u -= s * max(0.0, 0.24 - q / 2)
            if 0.14 < u < W - 0.14:
                ex.append(Extra('portal', round(u, 3), round(puerta.v1 - (0.62 if puerta.d.get('tejadillo') else 0.12), 3), dict(numero=puerta.d.get('numero'))))
                break
        for s in (-lado, lado):
            u = puerta.uc + s * ((puerta.u1 - puerta.u0) / 2 + r.uniform(0.32, 0.5))
            if libre(u, puerta.v0 + 1.2, 0.16, 1.2):
                ex.append(Extra('contador', round(u, 3), round(puerta.v0 + r.uniform(1.15, 1.35), 3), {}))
                break
        if f.zocalo and f.arista.tipo == 'calle' and r.random() < 0.5:
            u = puerta.uc + lado * ((puerta.u1 - puerta.u0) / 2 + r.uniform(0.7, 1.1))
            g = max(f.suelo_en(max(0, u - 0.28)), f.suelo_en(min(W, u + 0.28)))
            if 0.4 < u < W - 0.4 and libre(u, g + 0.1, 0.3, 0.5):
                ex.append(Extra('agua', round(u, 3), round(g + 0.14, 3), {}))
        if r.random() < 0.45:
            u = puerta.uc + lado * ((puerta.u1 - puerta.u0) / 2 + 0.62)
            if libre(u, puerta.v0 + 1.1, 0.2, 0.4):
                ex.append(Extra('buzon', round(u, 3), round(puerta.v0 + 1.15, 3), {}))
    if f.arista.tipo == 'calle' and W > 1.0 and r.random() < 0.9:
        # el mazo va por debajo de los balcones y salta lo que encuentra
        g = max(f.suelo_en(0.0), f.suelo_en(W))
        nv = [y for y in casa.niveles if y > g + 2.2]
        v = (nv[0] - 0.27) if nv else f.tope_en(W / 2) - 0.35
        v = min(v, min(q[1] for q in f.tope) - 0.3)
        ex.append(Extra('cables', 0.0, round(v, 3), dict(n=r.choice([1, 2, 2, 3]))))
    if casa.techo.tipo == 'azotea' and f.detalle > 1 and r.random() < 0.5:
        for k in range(r.choice([1, 2])):
            u = r.uniform(0.3, W - 0.3) if W > 0.7 else W / 2
            if libre(u, casa.parte.alero - 0.1, 0.06, 0.1):
                ex.append(Extra('gargola', round(u, 3), round(casa.parte.alero - 0.06, 3), {}))
    elif f.detalle > 1 and W > 2.4 and r.random() < (0.9 if casa.estilo.canalon else 0.16):
        u = r.choice((0.16, W - 0.16))
        if libre(u, f.suelo_en(u) + 0.1, 0.07, 9.0) or True:
            if all(abs(u - q.uc) > (q.u1 - q.u0) / 2 + 0.12 for q in f.huecos):
                ex.append(Extra('bajante', u, 0.0, dict(color=r.choice([(0.62, 0.62, 0.60, 1), (0.40, 0.41, 0.42, 1), (0.55, 0.54, 0.50, 1)]))))
    if W > 2.2 and r.random() < (0.05 if f.arista.tipo == 'calle' else 0.15):
        for _ in range(4):
            u, v = r.uniform(0.6, W - 0.6), casa.niveles[min(1, len(casa.niveles) - 1)] + r.uniform(0.3, 1.6)
            if libre(u, v, 0.5, 0.75) and v + 0.8 < f.tope_en(u) and v > f.suelo_en(u) + 2.4:
                ex.append(Extra('aire', round(u, 3), round(v, 3), {}))
                break


# ------------------------------------------------------------------------------------------------ lo medido en las fotos
def _reales():
    f = os.path.join(b.DERIVADOS, 'fachadas_reales.json')
    if not os.path.exists(f):
        return []
    try:
        return json.load(open(f, encoding='utf-8')).get('fachadas', [])
    except (ValueError, AttributeError) as e:
        print('[albanchez] fachadas_reales.json no se puede leer:', e)
        return []


def _hexa(c, base=None, mat=None):
    """'#rrggbb' → tinte sobre el color medio de un material (o color directo). Si pide más luz de la que hay, bajan los tres canales a la
    vez: recortar cada uno por su lado cambia el tono (la laja ocre salía verde)."""
    t = doma(b.hexa(c, None)[:3], mat)
    if base is not None:
        t = [a / max(1e-3, k) for a, k in zip(t, base)]
    m = max(1.0, max(t))
    return tuple(max(0.0, v / m) for v in t) + (1.0,)


def _tinte(d, clave, mat, defecto):
    """color '#rrggbb' de un elemento → tinte del material (o color directo si es pintura)."""
    c = d.get(clave)
    if not isinstance(c, str) or not c.startswith('#'):
        return defecto
    return _hexa(c, BASES.get(mat), mat)


def cierre_azotea(q):
    """(pilares [(u, ancho)], material del pilar, hasta, tramos de barandal [(u0, u1)] o None, tipo, color, cota del barandal, cota del pretil) de los campos
    pretil, terraza y barandal de una ficha; None si no lleva."""
    d = q.get('pretil') or q.get('terraza') or q.get('barandal')
    if not isinstance(d, dict) or not d.get('y'):
        return None
    t = ' '.join(str(d.get(k) or '') for k in ('barandal', 'descripcion', 'pilar')).lower()
    tipo = next((n for c, n in (('malla', 'malla'), ('tablas', 'tablas'), ('rombo', 'rombo'), ('dos pasamanos', 'pasamanos'), ('friso', 'friso'), ('tubo', 'tubo')) if c in t), 'barrotes')
    y0, y1 = (float(v) for v in d['y'])
    color = _hexa(d['color']) if str(d.get('color') or '').startswith('#') else None
    if q.get('barandal') and not q.get('pretil'):
        return [], None, None, [d['u']] if d.get('u') else None, tipo, color, y1, y0
    pil = [(float(u), float(d.get('ancho_pilar') or 0.4)) for u in d.get('pilares_u') or ()]
    mat = 'ladrillo' if 'ladrillo' in str(d.get('pilar') or '') else 'cal'
    if d.get('hasta_y'):                                                   # pretil macizo, pilares y barrotes entre medias
        return pil, mat, float(d['hasta_y']), None, tipo, color, float(d['hasta_y']) - 0.14, y1
    if q.get('terraza'):                                                   # canto de la terraza: lo macizo es el borde y encima va el hierro
        m = re.search(r'hasta y (-?\d+[.,]?\d*)', t)
        alto = float(m.group(1).replace(',', '.')) if m else y1 + 0.15
        n = max(2, int(q.get('largo', 6) / 3.0 + 0.5))
        return pil or [(q.get('largo', 6) * i / n, 0.36) for i in range(n + 1)], mat, alto + 0.08, None, tipo, color, alto, y1 if m else y0 + 0.08
    m = [(float(a.replace(',', '.')), float(c.replace(',', '.'))) for a, c in re.findall(r'(\d+[.,]?\d*)-(\d+[.,]?\d*)', t.split('(u')[-1])] if '(u' in t else []
    if m:                                                                  # pretil de fábrica con huecos: lo macizo son «pilares» anchos entre los huecos
        L, x, p2 = float(q.get('largo') or 6.0), 0.0, []
        for a, c in m + [(L, L)]:
            if a - x > 0.1:
                p2.append(((a + x) / 2, a - x))
            x = c
        return p2, 'cal', y1, m, tipo, color, y1 - 0.08, y0 + 0.12
    return None


def _aplica(casa, f, q):
    """Una entrada de fachadas_reales.json sobre una fachada."""
    f.real = True
    f.ficha = q
    st = casa.estilo
    W = f.W
    if casa.techo.tipo == 'azotea' and f.i in casa.techo.pretil:
        k = cierre_azotea(q)
        if k and -0.4 < k[7] - casa.parte.alero < 1.6:
            casa.techo.pretil[f.i] = max(0.06, k[7] - casa.parte.alero)
            f.tope = linea_tope(casa.techo, f.i, f.arista)
    m = q.get('muro') or {}
    if m:
        mat = m.get('material') or st.muro[0]
        mat = PARED.get(mat, mat)
        f.muro = (mat, _tinte(m, 'color', mat, st.muro[1]))
    if 'zocalo' in q:
        s = q['zocalo']
        if s and s.get('alto', 0) > 0.05:
            mat = s.get('material') or 'alb_zocalo'
            mat = PARED.get(mat, mat)
            f.zocalo = (mat, _tinte(s, 'color', mat, (0.7, 0.7, 0.7, 1)), float(s['alto']), bool(s.get('a_nivel')), bool(s.get('remate')), float(s.get('vuelo') or 0.02))
        else:
            f.zocalo = None
    c = q.get('coronacion')
    if c:
        f.corona = c
    f.cornisa = _tinte(q, 'color_cornisa', 'alb_cal', None)
    if 'huecos' in q:
        hs, losas = [], []
        for h in q['huecos']:
            w, al = float(h.get('ancho') or 0.9), float(h.get('alto') or 1.1)
            u = float(h['u'])
            u = min(max(0.12, u), max(0.12, W - w - 0.12))
            g = f.suelo_en(u + w / 2)
            v0 = g + float(h.get('v') or 0.0)
            if h.get('y') and (abs(h['y'][0] - v0) < 1.5 or (casa.parte.id, f.i) in SOBRE):                       # cota absoluta: manda sobre v si el suelo ha cambiado
                v0, al = float(h['y'][0]), float(h['y'][1] - h['y'][0])
            t = h.get('tipo', 'ventana')
            if t in ('puerta', 'garaje', 'escaparate') and float(h.get('v') or 0.0) < 0.5:
                v0 = max(v0, max(f.suelo_en(u), f.suelo_en(u + w)) + 0.03)
            v1 = min(v0 + al, min(f.tope_en(u), f.tope_en(u + w)) - 0.12)
            if v1 - v0 < 0.3 or w > W - 0.15:
                continue
            d = {k: tuple(q) if isinstance(q, list) else q for k, q in h.items() if k != 'color'}
            for k in ('visillo', 'madera', 'color_reja'):                  # «true» o un color en texto donde se espera un tinte
                if isinstance(d.get(k), str) and d[k].startswith('#'):
                    d[k] = _hexa(d[k], BASES['alb_madera'] if k == 'madera' else None)
                elif not (isinstance(d.get(k), tuple) and len(d[k]) >= 3):
                    d.pop(k, None)
            if h.get('visillo') is True:
                d['visillo'] = VISILLOS[0]
            mat = h.get('material')
            if isinstance(h.get('color'), str):
                d['color'] = _hexa(h['color'], BASES.get('alb_madera') if mat == 'alb_madera' and t in ('puerta',) else None)
            if isinstance(h.get('color_persiana'), str):
                d['color_persiana'] = _hexa(h['color_persiana'], (0.6575, 0.6575, 0.6575))
            if t == 'puerta':
                d['clase'] = 'madera' if mat in ('alb_madera', 'wood', 'wood_door') else 'aluminio' if h.get('cristal') else 'chapa' if mat in ('metal_paint', 'corrugated') else st.puerta[0]
            if t == 'garaje':
                d.setdefault('clase', 'ondulada' if mat == 'corrugated' else 'seccional' if mat == 'alb_madera' else 'enrollable' if mat == 'shutter_metal' else 'plegada')
                d.setdefault('color', (0.4, 0.4, 0.4, 1))
            rj = h.get('reja')
            if rj:
                d['reja'] = {'recta': st.reja if st.reja in ('barrotes', 'nudos', 'cresta', 'equis') else 'barrotes', 'rombos': 'celosia'}.get(rj, rj)
            if h.get('persiana') is not None:
                d.setdefault('cierre', 'persiana')
            if t == 'balcon':
                d.setdefault('baranda', st.balcon)
                if d.get('losa'):                                         # balcón corrido: varias puertas, una sola losa
                    k = (*d['losa']['u'], v0)
                    d['sin_losa'] = any(math.dist(k, x) < 0.5 for x in losas)
                    losas.append(k)
            if not _cabe(hs, u, u + w, v0, v1, 0.06):
                continue
            if v0 - g > 2.4 and any('recercados' in str(x.get('descripcion')) for x in q.get('parches') or ()):
                d['recercado'] = '#8f8c84'                                 # cemento sin pintar alrededor de los huecos altos
            hs.append(Hueco(t, u, u + w, v0, v1, d))
        f.huecos = hs
        nums = [e.d for e in f.extras if e.tipo == 'portal' and e.d.get('numero')]
        f.extras = [e for e in f.extras if e.tipo in ('cables', 'gargola')]
        pu = next((h for h in hs if h.tipo == 'puerta'), None)
        if nums and pu and not any(e.get('tipo') == 'portal' for e in q.get('extras') or []):      # el número se queda, junto a la puerta de verdad
            u = pu.u1 + 0.24 if pu.u1 + 0.4 < W else pu.u0 - 0.24
            if 0.14 < u < W - 0.14:
                f.extras.append(Extra('portal', round(u, 3), round(pu.v1 - (0.62 if pu.d.get('tejadillo') else 0.12), 3), nums[0]))
    if any(e.get('tipo') == 'cables' for e in q.get('extras') or []):
        f.extras = [e for e in f.extras if e.tipo != 'cables']
    for e in q.get('extras') or []:
        u = min(max(0.1, float(e.get('u') or 0.0)), W - 0.1)
        if e['tipo'] == 'cables':
            u = 0.0
        v = f.suelo_en(u) + float(e.get('v') or 0.0)
        if e.get('y') is not None and abs(e['y'] - v) < 1.5:
            v = float(e['y'])
        if e['tipo'] in ('agua', 'contador', 'buzon'):                     # lo medido puede pisar un hueco por unos centímetros: se aparta al lado más cercano
            m = 0.24 if e['tipo'] == 'agua' else 0.19
            for h in f.huecos:
                if h.u0 - m + 0.02 < u < h.u1 + m - 0.02 and h.v0 - 0.2 < v < h.v1 + 0.2:
                    u = min((k for k in (h.u0 - m, h.u1 + m) if 0.15 < k < W - 0.15), key=lambda k: abs(k - u), default=u)
                    break
            if any(x.tipo == e['tipo'] and abs(x.u - u) < 0.34 and abs(x.v - v) < 0.4 for x in f.extras) or any(h.u0 - 0.1 < u < h.u1 + 0.1 and h.v0 - 0.2 < v < h.v1 for h in f.huecos):
                continue                                                   # no cabe otro igual en ese lienzo
        f.extras.append(Extra(e['tipo'], u, v, {k: v for k, v in e.items() if k not in ('tipo', 'u', 'v')}))


def _indice_reales(casas):
    """empareja cada entrada con su fachada: misma parte y extremos a menos de 80 cm (en cualquier orden)."""
    n = 0
    for q in _reales():
        c = casas.get(q.get('parte'))
        if not c:
            continue
        m = None
        for f in c.fachadas:
            a = f.arista
            if q.get('a') and q.get('b'):
                d = min(math.dist(a.a, q['a']) + math.dist(a.b, q['b']), math.dist(a.a, q['b']) + math.dist(a.b, q['a']))
                if d < 1.6 and (m is None or d < m[0]):
                    m = d, f
        if m:
            antes = {k: v for k, v in vars(m[1]).items()}
            try:
                _aplica(c, m[1], q)
                n += 1
            except (KeyError, TypeError, ValueError, IndexError) as e:     # una entrada mala no tumba el pueblo: esa fachada se queda con las reglas
                vars(m[1]).update(antes)
                print('[albanchez] fachadas_reales.json:', q.get('parte'), q.get('i'), 'no se puede aplicar:', type(e).__name__, e)
    if n:
        print(f'[albanchez] casas: {n} fachadas con datos de las fotos')
    return n


# ------------------------------------------------------------------------------------------------ plan
def plan(D, reservada=lambda pid: None, zona=True):
    """{id de parte: Casa} de las partes de la zona que dibuja casas.py; con zona=False, las de alrededor (entorno.py)."""
    T = ct.techos()
    enf = Enfrente(D)
    casas = {}
    for ed in D.edificios():
        port = {}
        for q in ed.portales:
            port.setdefault(id(q.arista) if q.arista else None, q)
        tiene = False
        for p in sorted(ed.partes, key=lambda p: -p.area):
            if p.en_zona != zona or reservada(p.id):
                continue
            st = estilo(ed, p)
            t = T[p.id]
            n = max(1, int(p.altura / 2.75 + 0.45))
            dh = p.altura / n if n > 1 else 2.8
            c = Casa(p, ed.ref, st, t, [], [p.cota_pb - 0.10 + dh * k for k in range(-4, n)])
            casas[p.id] = c
            if t.tipo == 'azotea' and zona and st.antepecho != 'ciego' and p.techo.get('cubierta') != 'patio':
                for i, a in enumerate(p.aristas):
                    if i in t.pretil and a.tipo != 'medianera' and a.anillo == 0:
                        t.pretil[i] = 0.45 if st.antepecho == 'barandal' else 0.30
            libres = [(i, a) for i, a in enumerate(p.aristas) if a.tipo != 'medianera']
            if zona:
                for i, a in enumerate(p.aristas):
                    if (p.id, i) in SOBRE and a.vecino in T:               # arranca del tejado del vecino
                        a = copy.copy(a)
                        a.tipo = 'calle'
                        n_ = 6
                        pie = [(a.largo * k / n_, T[a.vecino].en(a.punto(a.largo * (1 - k / n_)))) for k in range(n_ + 1)]
                        c.fachadas.append(Fachada(a, i, a.largo, 2, pie, linea_tope(t, i, a), frente=14.0, corona=st.corona))
            con_portal = [i for i, a in libres if id(a) in port]
            frente_ppal = con_portal[0] if con_portal else None
            if frente_ppal is None and not port and not tiene:
                k = [(a.largo * (1.5 if a.tipo == 'calle' else 0.3), i) for i, a in libres if a.largo > 1.5]
                if k and p.area > 14:
                    frente_ppal = max(k)[1]
            tiene = tiene or frente_ppal is not None
            for i, a in libres:
                if a.largo < 0.04:
                    continue
                x, zz = a.punto(a.largo / 2)
                det = (2 if a.tipo == 'calle' else 1) if zona else 0
                f = Fachada(a, i, a.largo, det, linea_suelo(a), linea_tope(t, i, a))
                f.frente, _ = enf(x, zz, *a.normal)
                f.zocalo = st.zocalo if a.tipo == 'calle' else (None if st.zocalo is None or a.largo < 2 else (*st.zocalo[:2], 0.5, False, False, 0.012))
                f.corona = st.corona if t.tipo == 'teja' else 'pretil' if t.tipo == 'azotea' else 'chapa'
                c.fachadas.append(f)
                ppal = i == frente_ppal
                if max(q[1] for q in f.tope) - min(q[1] for q in f.suelo) > 1.6 and a.largo > 1.2 and a.anillo == 0:
                    _reparte(c, f, ed, port.get(id(a)), ppal)
                _cierra(c, f)
                if a.largo > 0.9 and a.anillo == 0:
                    _adorna(c, f, ppal)
    for pid, (mat, tin, baj) in TRASERAS.items() if zona else ():
        for f in casas[pid].fachadas if pid in casas else ():
            if f.arista.tipo == 'calle' and f.arista.calle not in ('huerta', 'carretera') or f.W < 1.0:
                continue
            f.muro = (mat, c4(tin))
            if baj and f.W > 3:
                u = f.W * baj if 0.1 < baj < 0.9 else 0.22 if baj < 0.5 else f.W - 0.22
                if not any(h.u0 - 0.15 < u < h.u1 + 0.15 for h in f.huecos):
                    f.extras.append(Extra('bajante', u, 0.0, dict(color=(0.55, 0.54, 0.50, 1))))
            for h in f.huecos:                                             # lo bajo, con reja
                if h.tipo == 'ventana' and h.v0 - f.suelo_en(h.uc) < 4.0 and 'reja' not in h.d:
                    h.d['reja'] = 'barrotes'
    if zona:
        _indice_reales(casas)
    for f in casas['2673516WG7227S_part2'].fachadas if '2673516WG7227S_part2' in casas else ():
        if f.i == 2:                                                       # García López 5: las del balcón van dentro del hueco, no colgadas a paño, y cada una a su altura
            for h, k in zip([h for h in f.huecos if h.tipo == 'balcon'], (0.62, 1.0, 0.86)):
                h.d.update(cierre='persiana', persiana=k, fondo=0.27)
            for h, k in zip([h for h in f.huecos if h.tipo == 'ventana' and h.v0 > 18], (1.0, 0.45, 0.92)):
                h.d.update(persiana=k, fondo=0.25)
            for h in f.huecos:
                if h.tipo == 'ventana' and h.v0 < 16:
                    h.d.update(fondo=0.25)
    for (pid, i), d in AFINADO.items():
        for f in casas[pid].fachadas if pid in casas else ():
            if i is None or f.i == i:
                for k, v in d.items():
                    setattr(f, k, v)
    for c in casas.values():
        for f in c.fachadas:
            if f.real:
                _cierra(c, f)
    return casas
