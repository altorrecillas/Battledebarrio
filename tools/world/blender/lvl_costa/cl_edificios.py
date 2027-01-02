"""Los edificios de las calas: qué partes del Catastro levanta cada módulo. Cada uno declara lo suyo en `declara(O)`, sobre el motor de cl_edif_comun.

CL_SOLO=7525203,7424201 levanta solo esas fincas (los demás siguen contando como vecinos). C (cl_fondo) dibuja lo que no está en RESERVA.
"""
import importlib
import os

from . import datos as D

MODULOS = ('cl_edif_torre', 'cl_edif_garaje', 'cl_edif_oeste', 'cl_edif_norte', 'cl_edif_sur')
SUR = ('7323809CF2472S', '7323810CF2472S', '7323801CF2472S')
CAMPO = (-97.0, -83.0, 95.0, 190.0)                                 # x0, z0, x1, z1: todo lo que tenga aquí su centro es de estos módulos


def _centro(p):
    a = p['anillos'][0]
    return sum(q[0] for q in a) / len(a), sum(q[1] for q in a) / len(a)


def _reserva():
    if D._clave() != 'calas':
        return ()
    x0, z0, x1, z1 = CAMPO
    dentro = lambda x, z: x0 < x < x1 and z0 < z < z1  # noqa: E731
    partes = D.catastro()['partes']
    refs = {p['id'].split('_')[0] for p in partes if dentro(*_centro(p))} | set(SUR)          # por fincas enteras: ninguna a medias
    return tuple(p['id'] for p in partes if p['id'].split('_')[0] in refs)


RESERVA = _reserva()
CRUDAS = ('7525203',)                                               # las que están desconchadas de verdad: siguen con mp_enfoscado, el de la plaza


class _pintado:
    """Mientras dura, todo lo que el motor de la plaza pinta con `mp_enfoscado` (desconchado y con regueros) sale en `mp_pintado`, la pintura sana de las calas: misma media, mismo tinte."""

    def __init__(self, B, O):
        self.B, self.O = B, O

    def __enter__(self):
        real, O = self.B.bucket, self.O
        self.B.bucket = lambda mat, *a, **k: real('mp_pintado' if mat == 'mp_enfoscado' and O.ahora not in CRUDAS else mat, *a, **k)

    def __exit__(self, *_):
        del self.B.bucket


def construir(B, ctx):
    from . import cl_edif_comun as E
    solo = [s for s in os.environ.get('CL_SOLO', '').split(',') if s]
    O = E.Obra(B, ctx, solo or None)
    aqui = os.path.dirname(os.path.abspath(__file__))
    for m in MODULOS:
        if os.path.exists(os.path.join(aqui, m + '.py')):
            importlib.import_module('lvl_costa.' + m).declara(O)
    with _pintado(B, O):
        O.levanta()
    print('[cl_edificios] ' + ', '.join(f'{k or "varios"} {v}' for k, v in sorted(O.cuenta.items(), key=lambda q: -q[1])))
