"""Los 34 edificios de la plaza entera: aquí solo está el registro. Cada edificio es una función con sus medidas arriba, en el archivo de su zona:

  pz_edif_oeste.py    edificio del oeste (portal, escalera, oficinas, media azotea) y los anejos de su patio
  pz_edif_hilera.py   hilera norte, pizzería y vivero          pz_edif_super.py   supermercado
  pz_edif_este.py     farmacia, chalets y bloque turquesa      pz_edif_sur.py     apartamentos, bar de la esquina, servicios y casas de Tortosa
  pz_edif_avenida.py  casas y bloques de las avenidas          pz_edif_comun.py   el motor (Obra) y las piezas: escalera, tabique, losa, baranda…

PZ_SOLO=6921105,6820101 compila solo esos edificios (con sus vecinos presentes para las medianeras). El edificio del oeste y el bazar, ya acabados,
siguen en edificio_oeste.py y bazar.py.
"""
import os

from . import base as b
from . import datos as D
from . import ficha
from . import pz_edif_avenida, pz_edif_este, pz_edif_hilera, pz_edif_oeste, pz_edif_sur, pz_edif_super
from .pz_edif_comun import Obra

ZONAS = (pz_edif_oeste, pz_edif_hilera, pz_edif_super, pz_edif_este, pz_edif_sur, pz_edif_avenida)
EDIFICIOS = {ref: f for m in ZONAS for ref, f in m.EDIFICIOS.items()}


def partes():
    """Partes del Catastro que se dibujan aquí (la 3 del edificio del oeste, no)."""
    return [p for p in D.catastro('mp_plaza')['partes'] if p['id'].split('_')[0] in EDIFICIOS and p['id'] != '6720203CF2462S_part3']


RESERVA = {p['id'] for p in partes()}
ZONAS_SUELO = [dict(id=p['id'], anillo=[tuple(q) for q in p['anillos'][0]]) for p in partes() if p['m2'] > 1]
PASOS = []                                                    # puertas que se cruzan: (edificio, [x, y, z], ancho). Se rellena al construir

if ficha().id == 'mp_plaza':
    pz_edif_oeste.engancha()


def obra(B, ctx):
    """Declara los edificios sin dibujarlos."""
    solo = [s for s in os.environ.get('PZ_SOLO', '').split(',') if s]
    O = Obra(B, ctx, solo)
    for ref, f in EDIFICIOS.items():
        n = len(O.tareas)
        f(O)
        for t in O.tareas[n:]:
            t[2]['_ref'] = ref
    otros = [p for p in D.catastro()['partes'] if p['id'].split('_')[0] not in EDIFICIOS and p['alto']]
    for p in otros:                                           # lo de fuera, para no levantar medianeras que no se ven
        r = b.limpia([tuple(q) for q in p['anillos'][0]], .12)
        if len(r) > 2 and min(abs(q[0]) for q in r) < 140 and min(abs(q[1]) for q in r) < 190:
            O.vecino(r if b.area(r) > 0 else r[::-1], p['suelo'] + min(p['alto'][1], 3.7 * max(1, p['plantas']) + 1.8) if p['suelo'] is not None else 0)
    return O


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    O = obra(B, ctx)
    O.levanta()
    PASOS[:] = O.pasos
    print(f'[edificios] {len(EDIFICIOS)} edificios, {len(O.cuerpos)} cuerpos, {len(O.pasos)} pasos, {O.nluces} luces de ventana')
    print('[edificios] triángulos:', ', '.join(f'{k[:7]} {v}' for k, v in sorted(O.cuenta.items(), key=lambda t: -t[1])))
