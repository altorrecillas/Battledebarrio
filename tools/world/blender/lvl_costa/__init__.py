"""Mapas de la costa (Miami Platja): esqueleto común. Contrato en docs/maps/miami_platja/CONTRATO.md.

Aquí está la FICHA de cada mapa: lo único que cambia de uno a otro para el esqueleto. Se elige con `--map <id>` (o la
variable BDB_MAPA, para bancos de prueba).
"""
import os
import sys
from types import SimpleNamespace

# Regiones de datos: centro (E, N; EPSG:25831), giro = rumbo de cuadrícula al que mira +x, y caja (x0, z0, x1, z1) con relieve de 50 cm.
REGIONES = {
    'mp_plaza': dict(centro=(326785.6, 4541831.2), giro=33.7, datos=(-170.0, -235.0, 170.0, 215.0)),
    'mp_calas': dict(centro=(327463.0, 4542290.0), giro=127.0, datos=(-175.0, -240.0, 190.0, 240.0)),
    'mp_jaen': dict(centro=(326013.0, 4541009.0), giro=130.0, datos=(-190.0, -205.0, 190.0, 205.0)),
}

# Orden de dibujo. Un módulo que aún no exista se salta sin avisar de error; `suciedad`, si existe, va siempre el último.
_CORTE = ('terreno', 'edificio_oeste', 'bazar', 'esfera', 'entorno', 'juego', 'suciedad')

# la plaza entera: lo del corte y, con prefijo pz_, lo nuevo. Un módulo que aún no exista se salta: se puede apuntar aquí antes de escribirlo
# (pz_v_*: detalle de cada zona; pz_verde: plantas y suelo; pz_feria: la feria vestida; pz_luces: el encendido, detrás de todo lo que lleva lámpara)
_PLAZA = ('terreno', 'pz_trazado', 'pz_barranco', 'pz_via', 'pz_verde', 'edificio_oeste', 'bazar', 'pz_edificios', 'pz_v_oeste', 'pz_v_super', 'pz_v_este', 'pz_v_sur', 'pz_pasarela', 'pz_tapias',
          'pz_v_avenida', 'esfera', 'entorno', 'juego', 'pz_rasgos', 'pz_juego', 'pz_feria', 'pz_luces', 'suciedad')

# contorno jugable del corte: el cuadrado y, por el norte, el soportal y el bazar
_POLI_CORTE = [(-22.0, -125.0), (-6.95, -125.0), (-9.0, -128.0), (3.2, -136.0), (9.0, -126.5), (6.84, -125.0), (22.0, -125.0), (22.0, -81.0), (-22.0, -81.0)]

# contorno jugable de la plaza entera: la caja, menos los jardines que quedan al otro lado de la valla del barranco (esquina suroeste)
_POLI_PLAZA = [(9.3, -127.4), (34.0, -127.4), (38.0, -126.0), (58.0, -122.0), (60.0, -112.2), (61.2, -95.2), (97.0, -126.0), (97.0, -66.0), (94.0, -65.2), (94.0, -34.0), (96.0, -33.0),
               (94.5, 36.3), (94.5, 47.4), (90.8, 47.5), (90.0, 84.0), (89.8, 124.0), (93.0, 124.4), (93.0, 148.5), (-64.0, 148.5), (-64.0, 133.2), (-99.3, 131.7), (-99.3, 86.0),
               (-98.8, 79.7), (-93.7, 75.8), (-91.3, 66.2), (-88.2, 60.1), (-83.2, 56.1), (-80.3, 53.6), (-79.5, 46.2), (-90.0, 45.4), (-90.0, 34.0), (-82.0, 12.8), (-91.7, 1.2),
               (-92.3, -72.0), (-100.0, -78.0), (-100.0, -113.5), (-79.3, -109.4), (-56.0, -104.3), (-56.0, -142.0), (-1.0, -142.0), (3.4, -136.2)]

# texturas grandes de otros mapas → las ligeras de la plaza (10,2 MB → 0,9; level._cambia corrige el tinte)
_LIGEROS = {'plaster': ('mp_revoco', 'color'), 'mp_enfoscado': ('mp_revoco', 'color'), 'terrace': ('mp_rasilla', 'color'), 'gravel': ('mp_grava', 'color'), 'shutter_metal': ('mp_persiana', 'color'),
            'corrugated': ('mp_ondulada', 'color'), 'roof_tiles': ('mp_teja', .65)}

FICHAS = {
    # prueba de corte: 40 × 40 m de la plaza. Las dos comparten geometría; cambian cielo, luces y horneado.
    'mp_corte_noche': dict(nombre='Plaça de Tarragona · noche', region='mp_plaza', momento='noche', caja=(-22.0, -125.0, 22.0, -81.0), poligono=_POLI_CORTE,
                           minimapa=(-40.0, -143.0, 40.0, -63.0), modulos=_CORTE),
    'mp_corte_dia': dict(nombre='Plaça de Tarragona · mañana', region='mp_plaza', momento='dia', caja=(-22.0, -125.0, 22.0, -81.0), poligono=_POLI_CORTE,
                         minimapa=(-40.0, -143.0, 40.0, -63.0), modulos=_CORTE),
    # mapas enteros: por ahora solo suelo, entorno y juego; cada oleada añade sus módulos aquí
    'mp_plaza': dict(nombre='Plaça de Tarragona', region='mp_plaza', trazado='plaza', momento='noche', caja=(-100.0, -150.0, 100.0, 150.0), poligono=_POLI_PLAZA, detalle=(-22.0, -125.0, 22.0, -81.0),
                     minimapa=(-110.0, -160.0, 110.0, 160.0), modulos=_PLAZA, cambia=_LIGEROS),
    'mp_calas': dict(nombre='Les Cales', region='mp_calas', momento='dia', caja=(-105.0, -172.5, 122.0, 172.5),
                     minimapa=(-115.0, -182.0, 132.0, 182.0), modulos=('terreno', 'entorno', 'juego', 'suciedad')),
    'mp_jaen': dict(nombre='Barri de Jaén', region='mp_jaen', momento='dia', caja=(-123.0, -142.0, 123.0, 142.0),
                    minimapa=(-133.0, -152.0, 133.0, 152.0), modulos=('terreno', 'entorno', 'juego', 'suciedad')),
}


def mapa():
    """Id del mapa que se está montando: --map, BDB_MAPA o el corte de noche."""
    a = sys.argv
    m = a[a.index('--map') + 1] if '--map' in a[:-1] else os.environ.get('BDB_MAPA', 'mp_corte_noche')
    return m if m in FICHAS else 'mp_corte_noche'


def ficha(mid=None):
    """Ficha del mapa, con los datos de su región ya puestos: id, nombre, region, centro, giro, datos, caja, poligono, minimapa, momento, modulos,
    trazado (None: el de su región), cambia (materiales que se sustituyen por otros más ligeros) y detalle (caja en la que el suelo lleva todo el despiece; por defecto, la del mapa)."""
    mid = mid or mapa()
    f = FICHAS[mid]
    return SimpleNamespace(id=mid, **{'poligono': None, 'trazado': None, 'cambia': {}, 'detalle': f['caja'], **REGIONES[f['region']], **f})
