"""Puesto de fruta en la acera (props.stall): tablero de borriquetas con dos filas de cajas, toldo, báscula y género en el suelo.
Usa las piezas de int_mercado: la fruta es geometría con color por vértice. (El modelo del kit, market_stall_01, traía la fruta negra.)

Marco: u a la derecha de quien compra, v arriba, w hacia quien compra."""
import math

from . import int_mercado as M
from . import palette as PAL
from . import props as PR

FILAS = (('naranja', 'tomate', 'limon', 'manzana_v', 'melocoton'),
         ('berenjena', 'pim', 'cebolla', 'zanahoria', 'manzana_r'))
FONDO_LARGA = {'zanahoria': (0.24, 0.07, 0.008), 'berenjena': (0.010, 0.004, 0.012), 'pim': (0.07, 0.05, 0.008)}


def _genero(B, S, w, d, h, tipo, rng):
    if tipo in M.FRUTAS:
        return M.monton(B, S, w, d, h - 0.045, tipo, rng, 0.05, 11, M.CUPULA_F, k=1.1)
    B.poly('flat', [S.p(a * w / 2, h - 0.055, b * d / 2) for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))], (*FONDO_LARGA[tipo], 0.6), 'vc')
    n = {'zanahoria': 22, 'pim': 14, 'berenjena': 10}[tipo]
    for q in range(n):
        t = tipo if tipo != 'pim' else ('pim_rojo' if q % 2 else 'pim_verde')
        M.larga(B, S, (-0.108 if q % 2 else 0.108) + rng.uniform(-0.02, 0.02), h - 0.045 + 0.022 * (q // 2 % 3 == 1),
                -d / 2 + 0.035 + (q // 2 + 0.5 * (q % 2)) / (n / 2) * (d - 0.05), t, rng, rng.uniform(-0.25, 0.25))


def construir(B, pos, yaw, w=2.6):
    F = PR.pframe(pos, yaw)
    rng = PAL.rng_for('puesto_calle', round(pos[0], 1), round(pos[2], 1))
    d, h = 1.0, 0.74
    M.mesa(B, F, w - 0.04, d, h)
    # tapete verde que cuelga por delante, y un cajón corrido que levanta la fila de atrás
    verde = (0.045, 0.15, 0.055, 0.85)
    M.caja(B, F, -w / 2 + 0.01, w / 2 - 0.01, h, h + 0.006, -d / 2 + 0.01, d / 2 + 0.012, verde, 't')
    n = 26
    for i in range(n):
        x0, x1 = (-w / 2 + 0.01 + (w - 0.02) * k / n for k in (i, i + 1))
        z0, z1 = (d / 2 + 0.014 + 0.007 * math.sin(k * 1.9) for k in (i, i + 1))
        B.poly('flat', [F.p(x0, h - 0.24, z0 * 1.012), F.p(x1, h - 0.24, z1 * 1.012), F.p(x1, h + 0.006, d / 2 + 0.012), F.p(x0, h + 0.006, d / 2 + 0.012)], verde, 'vc')
    M.caja(B, F, -w / 2 + 0.10, w / 2 - 0.50, h, h + 0.17, -d / 2 + 0.03, -0.06, (1.0, 0.86, 0.66, 1), 'frlt', 'wood')
    a = (w - 0.10) / 5
    for j, fila in enumerate(FILAS):
        for i, tipo in enumerate(fila):
            if j and i == 4:
                continue                                                    # ese sitio es el de la báscula
            S = M.sub(F, -w / 2 + 0.05 + a * (i + 0.5), (h + 0.055, h + 0.225)[j], (0.225, -0.27)[j], yaw=rng.uniform(-0.03, 0.03), cab=0.26)
            cw, cd, ch = a - 0.025, 0.38, 0.14
            M.cajon(B, S, cw, cd, ch, M.TABLA, {1: (0.07, 0.22, 0.09), 3: (0.05, 0.05, 0.05)}.get(i) if j == 0 else None)
            _genero(B, S, cw - 0.04, cd - 0.03, ch, tipo, rng)
            M.precio(B, S, rng.uniform(-0.08, 0.08), ch - 0.03, -cd / 2 + 0.04, rng, palo=0.13)
    M.bascula(B, F, w / 2 - 0.27, h + 0.006, -0.25, 0.10)
    M.toldo(B, F, w + 0.30, 1.75, 2.18, 2.48, 2, rng, (w / 2 - 0.015, d / 2 - 0.02))
    M.bolsas(B, F, w / 2 - 0.10, 1.72, d / 2 - 0.02, rng, 2)
    # en el suelo: cajas apiladas a un lado, saco de patatas y una naranja que se escapó
    for k in range(3):
        S = M.sub(F, -w / 2 + 0.36 + rng.uniform(-0.02, 0.02), 0.155 * k, 0.12, yaw=rng.uniform(-0.05, 0.05))
        M.cajon(B, S, 0.50, 0.33, 0.15, M.TABLA, None, k == 2)
        if k == 2:
            M.monton(B, S, 0.46, 0.29, 0.11, 'mandarina', rng, 0.03, 10, M.CUPULA_F, k=1.2)
    s = M.saco(B, F, w / 2 - 0.40, 0.12, 0.19, 0.46, (0.42, 0.30, 0.17), rng, 'saco_patatas')
    M.monton(B, s, 0.29, 0.27, 0.0, 'patata', rng, 0.05, k=1.15)
    M.suelta(B, F, -0.35, d / 2 + 0.33, 'naranja', rng, 1.1)
    PR.col_local(B, F, yaw, -w / 2, w / 2, 0.0, 1.1, -d / 2, d / 2, 'wood', shoot=True)
