"""Zonas de reflexión de calle_del_sol → `rooms` del JSON del mapa.

Una entrada por sala interior entrable y por tramo de calle / plaza:
    { id, kind: 'interior' | 'street' | 'plaza', min: [x,y,z], max: [x,y,z], probe: [x,y,z], openings: [[x,y,z]] }
`openings` (solo interiores) = centro de cada hueco de paso hacia fuera o hacia otra sala (puerta abierta, arco,
paso sin hoja, boca de escalera abierta al cielo), a 1,2 m sobre el suelo: lo usa el audio para que lo de dentro
se oiga por la puerta (docs/requests/audio.md, «Mundo»). Se detectan solos con los colisores (find_openings).
`probe` = punto de captura a 1,6 m sobre el suelo de la zona, comprobado contra los colisores sólidos (si cae
dentro de algo se desplaza en espiral hasta 3 m). El integrador captura ahí sondas de reflexión en tiempo de
ejecución (docs/requests/world.md). Orden: interiores primero (si dos cajas se solapan, gana la primera).

La parte genérica (comprobar y desplazar la sonda) está en `finish_zones()`; otro mapa solo tiene que dar su
lista de cajas (ver docs/assets/WORLD.md → «Cómo construir y hornear un mapa nuevo»).
"""
import math

from . import layout as LY

EYE = 1.6          # altura de captura sobre el suelo de la zona
SKY = 14.0         # techo de las cajas exteriores (por encima de las cornisas)

# salas interiores: (id, min, max, suelo[, sonda]) — suelo = y del piso donde se mide la altura de la sonda
INTERIORS = [
    ('bar', (-31.5, 0.0, -3.6), (-18.4, 3.9, 7.6), 0.0),
    ('bar_fondo', (-36.6, 0.0, -3.6), (-31.5, 3.9, 7.6), 0.0),
    # la casa, por cuartos (tabiques de int_casa): el motor solo tiene dos ranuras de sala a la vez, así que el zaguán, el
    # paso y el lavadero, abiertos entre sí, comparten la suya
    ('casa_taller', (14.4, 0.0, 2.4), (20.9, 3.95, 8.5), 0.0),
    ('casa_almacen', (20.9, 0.0, 2.4), (27.6, 3.95, 8.5), 0.0),
    ('casa_francotirador_baja', (14.4, 0.0, 8.5), (27.6, 3.95, 14.6), 0.0),
    ('casa_dormitorio', (14.4, 4.2, 2.4), (20.4, 7.1, 6.6), 4.2),
    ('casa_cocina', (20.4, 4.2, 2.4), (27.6, 7.1, 6.6), 4.2),
    ('casa_francotirador_alta', (14.4, 4.2, 6.6), (21.2, 7.1, 14.6), 4.2),       # salón y puesto del tirador
    ('casa_comedor', (21.2, 4.2, 6.6), (27.6, 7.1, 14.6), 4.2),
    ('zaguan_oeste', (-37.0, 0.0, -29.0), (-31.0, 3.0, -26.0), 0.0),
    ('zaguan_este', (-18.0, 0.0, -29.0), (-12.0, 3.0, -26.0), 0.0),
    ('arco', (14.0, 0.0, -12.5), (28.0, 3.8, -8.5), 0.0),
    ('mercado_oeste', (-28.0, 0.0, -70.0), (-10.0, 6.6, -56.5), 0.0),
    ('mercado_este', (-10.0, 0.0, -70.0), (8.0, 6.6, -56.5), 0.0),
    ('metro', (16.2, -3.2, -55.4), (18.8, 0.0, -48.0), -3.0, (17.5, -1.4, -54.7)),   # rellano de abajo
]


def _split(rect, n, axis):
    """Parte (x0, z0, x1, z1) en n tramos iguales a lo largo de 'x' o 'z'."""
    x0, z0, x1, z1 = rect
    out = []
    for i in range(n):
        if axis == 'x':
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            out.append((a, z0, b, z1))
        else:
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            out.append((x0, a, x1, b))
    return out


def outdoor_zones():
    """(id, kind, rect, suelo) de calles y plazas, sin solaparse."""
    z = []
    sq = LY.SQUARE                                    # la plazuela norte se queda las esquinas
    west = (LY.WEST_ST[0], sq[3], LY.WEST_ST[2], LY.WEST_ST[3])
    ave = (LY.AVENUE[0], sq[3], LY.AVENUE[2], LY.AVENUE[3])
    for i, r in enumerate(_split(west, 4, 'z')):
        z.append((f'calle_oeste_{i + 1}', 'street', r, 0.0))
    for i, r in enumerate(_split(ave, 4, 'z')):
        z.append((f'avenida_{i + 1}', 'street', r, 0.15))
    z.append(('calle_norte', 'street', LY.NORTH_ST, 0.0))
    z.append(('calle_sur', 'street', LY.SOUTH_ST, 0.0))
    px0, pz0, px1, pz1 = LY.PLAZA
    zm = (pz0 + pz1) / 2
    z.append(('plaza_norte', 'plaza', (px0, pz0, px1, zm), 0.0))
    z.append(('plaza_sur', 'plaza', (px0, zm, px1, pz1), 0.0))
    for i, r in enumerate(_split(sq, 3, 'x')):
        z.append((f'plazuela_{i + 1}', 'plaza', r, 0.0))
    for i, r in enumerate(_split(LY.ALLEY, 2, 'x')):
        z.append((f'callejon_{i + 1}', 'street', r, 0.0))
    z.append(('patio', 'plaza', LY.PATIO, 0.0))
    pk = (LY.PARKING[0], 44.0, LY.PARKING[2], LY.PARKING[3])
    yd = (LY.YARD[0], 44.0, LY.YARD[2], LY.YARD[3])
    for i, r in enumerate(_split(pk, 2, 'x')):
        z.append((f'aparcamiento_{i + 1}', 'plaza', r, 0.0))
    for i, r in enumerate(_split(yd, 2, 'x')):
        z.append((f'solar_{i + 1}', 'plaza', r, 0.0))
    return z


def _inside(p, c, margin=0.25):
    """¿El punto p está dentro (con margen) de un colisor sólido box / obox?"""
    x, y, z = p
    if c['kind'] == 'box':
        mn, mx = c['min'], c['max']
        return (mn[0] - margin <= x <= mx[0] + margin and mn[1] - margin <= y <= mx[1] + margin
                and mn[2] - margin <= z <= mx[2] + margin)
    if c['kind'] == 'obox':
        cx, cy, cz = c['center']
        sx, sy, sz = c['size']
        yaw = c.get('yaw', 0.0)
        dx, dz = x - cx, z - cz
        co, si = math.cos(yaw), math.sin(yaw)
        lx = dx * co - dz * si
        lz = dx * si + dz * co
        return abs(lx) <= sx / 2 + margin and abs(lz) <= sz / 2 + margin and cy - margin <= y <= cy + sy + margin
    return False


def _near(c, mn, mx, pad):
    """¿El colisor c toca la caja (mn, mx) ampliada en pad? (filtro previo, por su caja envolvente)"""
    if c['kind'] == 'box':
        a, b = c['min'], c['max']
    else:
        cx, cy, cz = c['center']
        sx, sy, sz = c['size']
        r = math.hypot(sx, sz) / 2
        a, b = (cx - r, cy, cz - r), (cx + r, cy + sy, cz + r)
    return all(a[i] <= mx[i] + pad and b[i] >= mn[i] - pad for i in range(3))


def find_openings(mn, mx, floor, solid, step=0.2, depth=0.6, min_w=0.6, eye=1.2):
    """Huecos de paso de una sala interior (mn, mx con suelo `floor`): en cada cara vertical, posiciones donde el
    segmento que la cruza de dentro a fuera (±depth) no toca colisores sólidos ni a 1,0 ni a 1,7 m del suelo;
    las seguidas de al menos min_w de ancho son un hueco. La tapa cuenta si está libre (escalera al cielo).
    → [[x, y, z]] con el centro de cada hueco a `eye` sobre el suelo (la tapa, a la altura de la tapa)."""
    near = [c for c in solid if _near(c, mn, mx, depth + 0.3)]

    def free(pts):
        return not any(_inside(p, c, 0.05) for p in pts for c in near)

    out = []
    offs = [k * 0.1 for k in range(-int(depth * 10), int(depth * 10) + 1)]
    for axis, plane, lo, hi in (('x', mn[0], mn[2], mx[2]), ('x', mx[0], mn[2], mx[2]),
                                ('z', mn[2], mn[0], mx[0]), ('z', mx[2], mn[0], mx[0])):
        n = int((hi - lo - 0.3) / step) + 1
        ts = [lo + 0.15 + i * step for i in range(max(n, 0))]
        ok = []
        for t in ts:
            good = True
            for h in (floor + 1.0, floor + 1.7):
                pts = [(plane + o, h, t) if axis == 'x' else (t, h, plane + o) for o in offs]
                if not free(pts):
                    good = False
                    break
            ok.append(good)
        i = 0
        while i < len(ts):
            if not ok[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(ts) and ok[j + 1]:
                j += 1
            if ts[j] - ts[i] + step >= min_w:
                tc = (ts[i] + ts[j]) / 2
                out.append([plane, floor + eye, tc] if axis == 'x' else [tc, floor + eye, plane])
            i = j + 1
    # tapa abierta (escalera del metro): rejilla de 0,4 m, segmento vertical libre de -0,5 a +1,5 m
    cells = []
    x = mn[0] + 0.2
    while x < mx[0] - 0.1:
        z = mn[2] + 0.2
        while z < mx[2] - 0.1:
            if free([(x, mx[1] + o, z) for o in (-0.5, -0.25, 0.0, 0.5, 1.0, 1.5)]):
                cells.append((x, z))
            z += 0.4
        x += 0.4
    if len(cells) >= 6:
        out.append([sum(c[0] for c in cells) / len(cells), mx[1], sum(c[1] for c in cells) / len(cells)])
    return [[round(v, 2) for v in p] for p in out]


def finish_zones(boxes, colliders, extra_blockers=(), openings=True):
    """boxes: [(id, kind, min, max, suelo)] → lista JSON con la sonda comprobada.
    extra_blockers: [(x, z, radio, y0, y1)] (copas, fuentes...) que la sonda también evita.
    openings: calcula los huecos de paso de las salas interiores (find_openings)."""
    solid = [c for c in colliders if c.get('solid', True) and c['kind'] in ('box', 'obox')]

    def free(p, mn, mx):
        if not (mn[0] + 0.3 <= p[0] <= mx[0] - 0.3 and mn[2] + 0.3 <= p[2] <= mx[2] - 0.3):
            return False
        if any(_inside(p, c) for c in solid):
            return False
        return not any((p[0] - bx) ** 2 + (p[2] - bz) ** 2 < r * r and y0 <= p[1] <= y1 for (bx, bz, r, y0, y1) in extra_blockers)

    out = []
    for box in boxes:
        zid, kind, mn, mx, floor = box[:5]
        c = box[5] if len(box) > 5 and box[5] else ((mn[0] + mx[0]) / 2, floor + EYE, (mn[2] + mx[2]) / 2)
        probe = None
        for ring in range(0, 13):                       # espiral de 0,25 m de paso hasta 3 m
            r = ring * 0.25
            steps = 1 if ring == 0 else 8 + ring * 4
            for k in range(steps):
                a = 2 * math.pi * k / steps
                p = (c[0] + r * math.cos(a), c[1], c[2] + r * math.sin(a))
                if free(p, mn, mx):
                    probe = p
                    break
            if probe:
                break
        if probe is None:
            print(f'[zones] AVISO: sin sitio libre para la sonda de {zid}, se deja en el centro')
            probe = c
        z = dict(id=zid, kind=kind, min=[round(v, 2) for v in mn], max=[round(v, 2) for v in mx],
                 probe=[round(v, 2) for v in probe])
        if openings and kind == 'interior':
            z['openings'] = find_openings(mn, mx, floor, solid)
        out.append(z)
    return out


def build(B):
    from . import props as PR
    boxes = [(e[0], 'interior', e[1], e[2], e[3], e[4] if len(e) > 4 else None) for e in INTERIORS]
    for (zid, kind, (x0, z0, x1, z1), fl) in outdoor_zones():
        boxes.append((zid, kind, (x0, fl - 0.5, z0), (x1, SKY, z1), fl))
    blockers = [(cc[0], cc[2], r, cc[1] - r - 2.0, cc[1] + r) for (k, cc, r) in PR.OBSTACLES if k == 'tree']
    blockers.append((-2.0, 0.0, 3.6, -1.0, 4.0))       # fuente de la plaza
    return finish_zones(boxes, B.colliders, blockers)
