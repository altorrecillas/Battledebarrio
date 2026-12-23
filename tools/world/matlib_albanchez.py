"""Materiales propios del mapa Albanchez (mismo formato que matlib.py; todos los ids empiezan por `alb_`).

Cada familia vive en su archivo, para que se puedan retocar a la vez sin pisarse:
  matlib_alb_muros.py     cal, mampostería, zócalos, ladrillo, teja, madera
  matlib_alb_suelos.py    adoquín, canto rodado, losas, hormigón, tierra
  matlib_alb_rotulos.py   placas, números, esfera del reloj, tapas y calcas
  matlib_alb_sierra.py    laderas y sierra del fondo
Regenerar solo una familia: python3 -P tools/world/process_textures.py --only alb_cal,alb_teja
"""
MATERIALS = {}
FLAT = {}

for _m in ('matlib_alb_muros', 'matlib_alb_suelos', 'matlib_alb_rotulos', 'matlib_alb_sierra'):
    try:
        _x = __import__(_m)
    except ModuleNotFoundError as _e:
        if _e.name != _m:
            raise
        continue
    for _id in _x.MATERIALS:
        if not _id.startswith('alb_') or _id in MATERIALS:
            raise ValueError(f'{_m}: id no válido o repetido: {_id}')
    MATERIALS.update(_x.MATERIALS)
    FLAT.update(getattr(_x, 'FLAT', {}))
