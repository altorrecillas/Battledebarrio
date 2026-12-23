"""Atlas de rótulos de Albanchez (material `alb_rotulos`): lo dibuja tools/world/albanchez/texturas/rotulos.py y lo coloca el generador.

Misma forma que signs.py: ATLAS en píxeles con el origen arriba a la izquierda, y rect_uv() con v medida desde abajo. Además:
  RECTS[nombre]            rectángulo en píxeles
  TAM[nombre]              tamaño real (ancho, alto) en metros: el cuadrilátero tiene que medir eso para que la letra salga a escala
  rect_uv(nombre | rect)   → (u0, v0, u1, v1)
  celda(tipo, texto)       → lo mismo a partir de lo que ya sabe quien coloca: ('numero', '12'), ('calle', 'cuesta' o 'Calle Norte')…
  contorno(nombre, lados)  señales y reloj: polígono de la pieza en metros, centrado, y sus UV (el resto de la celda no se ve)
El atlas es opaco: lo que va pintado sobre la pared o el suelo, con su transparencia, está en decals_albanchez.py.
"""
import math
import unicodedata

ATLAS = 2048

# clave de datos.CALLES → renglones de la placa (como en las fotos 025, 039, 046 y 054: tres renglones en versales)
CALLES = {
    'cuesta': ('CUESTA', 'DE LOS', 'CAÑOS'), 'plaza': ('PLAZA', 'DE', 'ESPAÑA'), 'garcia': ('CALLE', 'GARCÍA', 'LÓPEZ'),
    'era': ('CALLE', 'PUNTA', 'DE LA ERA'), 'san_gil': ('CALLE', 'SAN GIL'), 'san_fernando': ('CALLE', 'SAN', 'FERNANDO'),
    'parba': ('CALLE', 'LA PARBA'), 'virgen': ('CALLE', 'DE LA', 'VIRGEN'), 'norte': ('CALLE', 'NORTE'),
    'sin_salida': ('CALLE', 'SIN SALIDA'), 'naranjo': ('CALLE', 'NARANJO'), 'san_juan': ('CALLE', 'SAN JUAN'),
    'iglesia': ('CALLE', 'IGLESIA'), 'andalucia': ('AVENIDA', 'DE', 'ANDALUCÍA'),
    'juan_franco': ('CALLE', 'ALCALDE', 'JUAN FRANCO'), 'piedra': ('CALLE', 'PIEDRA'), 'puerta_vera': ('CALLE', 'PUERTA', 'DE VERA'),
    'molina': ('CALLE', 'CANÓNIGO', 'MOLINA ALONSO'), 'centro': ('CALLE', 'CENTRO'), 'central': ('CALLE', 'CENTRAL'),
    'real': ('CALLE', 'REAL'), 'rambla': ('CALLE', 'LA', 'RAMBLA'), 'huerta': ('CALLE', 'HUERTA'),
    'carretera': ('CARRETERA', 'DE', 'CANTORIA'),
}
NUMEROS = 60
# señales de tráfico: forma y lado o diámetro en metros
SENALES = {
    'entrada_prohibida': ('disco', 0.60), 'prohibido_aparcar': ('disco', 0.60), 'direccion_unica': ('cuadro', 0.60),
    'calzada_estrecha': ('triangulo', 0.70), 'glorieta': ('disco', 0.60), 'max_20': ('disco', 0.60), 'ceda': ('triangulo_abajo', 0.70),
    'anchura_2m': ('disco', 0.60),
}
RECTS, TAM = {}, {}


def _pon(nombre, x, y, w, h, ancho, alto=None):
    RECTS[nombre] = (x, y, x + w, y + h)
    TAM[nombre] = (ancho, alto if alto else ancho * h / w)


for _i in range(NUMEROS):
    _pon(f'num_{_i + 1}', _i % 20 * 96, _i // 20 * 128, 96, 128, 0.126, 0.166)              # azulejo crema y pardo (025, 028, 029)
    _pon(f'chapa_{_i + 1}', _i % 32 * 64, 384 + _i // 32 * 84, 64, 84, 0.12, 0.1575)        # chapa esmaltada azul
_pon('buzon_blanco', 1920, 0, 128, 176, 0.26, 0.3575)
_pon('buzon_rojo', 1920, 176, 128, 176, 0.26, 0.3575)
_pon('dorso', 1920, 352, 128, 32, 0.60, 0.15)                                               # chapa gris: dorso de señales y carteles
_pon('pletina', 1792, 468, 256, 84, 0.60, 0.20)                                             # galvanizado viejo: postes y soportes
for _i, _k in enumerate(CALLES):
    _pon(f'calle_{_k}', _i % 8 * 256, 552 + _i // 8 * 154, 256, 154, 0.50, 0.30)
_pon('reloj', 0, 1014, 352, 352, 1.05)
_pon('panel_sendero', 352, 1014, 504, 352, 1.25)
_pon('bando', 856, 1014, 232, 328, 0.297, 0.42)
_pon('cartel_fiestas', 1088, 1014, 240, 340, 0.42, 0.594)
_pon('cartel_verbena', 1328, 1014, 240, 340, 0.42, 0.594)
_pon('tablon', 1568, 1014, 480, 344, 1.45)
for _i, (_k, (_f, _l)) in enumerate(SENALES.items()):
    _pon(f'senal_{_k}', _i * 240, 1366, 240, 240, _l)
_pon('totem', 1920, 1366, 128, 240, 0.28)
_pon('buzon_amarillo', 0, 1606, 224, 260, 0.50, 0.58)
_pon('panel_plaza', 224, 1606, 480, 240, 0.90, 0.45)
_pon('placa_ayuntamiento', 704, 1606, 320, 208, 0.60, 0.39)
_pon('aviso_plaza', 1024, 1606, 216, 224, 0.40, 0.415)
_pon('se_vende', 1240, 1606, 288, 204, 0.42, 0.2975)
_pon('azulejo_sendero', 1528, 1606, 208, 156, 0.30, 0.225)
_pon('buzon_negro', 1736, 1606, 128, 176, 0.26, 0.3575)
_pon('hoja_0', 1864, 1606, 184, 260, 0.21, 0.297)
for _i in range(4):
    _pon(f'hoja_{_i + 1}', _i * 128, 1866, 128, 182, 0.21, 0.297)
for _i, _k in enumerate(('consistorial', 'fuente', 'lavadero', 'consultorio')):
    _pon(f'placa_{_k}', 512 + _i * 384, 1866, 384, 182, 0.80, 0.38)


def rect_uv(rect, inset=1.5):
    """Nombre o rectángulo en píxeles → (u0, v0, u1, v1), con v desde abajo."""
    x0, y0, x1, y1 = RECTS[rect] if isinstance(rect, str) else rect
    s = float(ATLAS)
    return ((x0 + inset) / s, 1.0 - (y1 - inset) / s, (x1 - inset) / s, 1.0 - (y0 + inset) / s)


def _llano(t):
    t = unicodedata.normalize('NFD', str(t).strip().lower())
    return ' '.join(''.join(c for c in t if unicodedata.category(c) != 'Mn').replace('_', ' ').split())


_VIAS = ('calle ', 'callejon ', 'avenida ', 'plaza ', 'carretera ', 'cuesta ', 'cl ', 'pz ', 'av ', 'cj ', 'cr ')
_POR_NOMBRE = {}
for _k, _r in CALLES.items():
    _t = _llano(' '.join(_r))
    _POR_NOMBRE[_llano(_k)] = _POR_NOMBRE[_t] = _k
    for _v in _VIAS:
        if _t.startswith(_v):
            _POR_NOMBRE[_t[len(_v):]] = _k
_POR_NOMBRE.update({'la parra': 'parba', 'parra': 'parba', 'puerta vera': 'puerta_vera', 'molina alonso': 'molina', 'sin salida': 'sin_salida',
                    'carretera de albanchez a cantoria': 'carretera', 'los canos': 'cuesta', 'fuente': 'cuesta', 'fuente de los canos': 'cuesta'})


def nombre_de(tipo, texto, estilo=None):
    """Nombre de la celda, o None si no hay. tipo: numero (estilo azulejo o chapa), calle, senal, buzon, o el nombre directo."""
    if tipo in ('numero', 'portal'):
        n = ''.join(c for c in str(texto or '').split('-')[0] if c.isdigit()).lstrip('0')   # «10A» lleva el 10; «S-N», nada
        k = f"{'chapa' if estilo == 'chapa' else 'num'}_{n}"
    elif tipo in ('calle', 'placa'):
        t = _llano(texto or '')
        c = _POR_NOMBRE.get(t)
        for v in _VIAS:
            if c is None and t.startswith(v):
                c = _POR_NOMBRE.get(t[len(v):])
        k = f'calle_{c}'
    elif tipo in ('senal', 'señal'):
        k = f'senal_{texto}'
    elif tipo == 'buzon':
        k = f'buzon_{texto}'
    else:
        k = texto if texto in RECTS else tipo
    return k if k in RECTS else None


def celda(tipo, texto=None, estilo=None):
    """(u0, v0, u1, v1) o None. Es lo que pide lvl_albanchez/casas.py a través de matlib_alb_rotulos."""
    k = nombre_de(tipo, texto, estilo)
    return rect_uv(k) if k else None


def contorno(nombre, lados=28):
    """Señales y reloj: (puntos, uvs). Puntos (x a la derecha, y arriba) en metros desde el centro, en sentido antihorario; las esquinas de
    triángulos y cuadrados van redondeadas como la chapa."""
    x0, y0, x1, y1 = RECTS[nombre]
    lado = TAM[nombre][0]
    forma = 'disco' if nombre == 'reloj' else SENALES[nombre.replace('senal_', '')][0]
    if forma == 'disco':
        r = 0.5 - 1.5 / (x1 - x0)
        P = [(r * math.cos(2 * math.pi * i / lados), r * math.sin(2 * math.pi * i / lados)) for i in range(lados)]
    else:
        V, rr = vertices(forma)
        P = []
        n = len(V)
        for i, (cx, cy) in enumerate(V):                    # centros de las esquinas redondeadas
            a = math.atan2(cy - sum(v[1] for v in V) / n, cx - sum(v[0] for v in V) / n)
            for j in (-1, 0, 1):
                t = a + j * math.pi / n
                P.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
    w, h, s = x1 - x0, y1 - y0, float(ATLAS)
    return ([(x * lado, y * lado) for x, y in P],
            [((x0 + (0.5 + x) * w) / s, 1.0 - (y0 + (0.5 - y) * h) / s) for x, y in P])


def vertices(forma):
    """Centros de las esquinas (en fracción de la celda, desde su centro, y arriba) y radio de redondeo."""
    if forma == 'cuadro':
        r, m = 0.05, 0.49
        return [(s * (m - r), t * (m - r)) for s, t in ((1, 1), (-1, 1), (-1, -1), (1, -1))], r
    r, m = 0.045, 0.49 - 0.045
    k = 1 if forma == 'triangulo' else -1
    alto = 2 * m * math.sqrt(3) / 2
    V = [(0.0, k * alto / 2), (-m * k, -k * alto / 2), (m * k, -k * alto / 2)]
    return V, r
