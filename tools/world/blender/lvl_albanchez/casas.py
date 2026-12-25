"""Casas de Albanchez con su planta real: muros, zócalos, huecos, aleros, cubiertas y lo que cuelga de las fachadas.

  casas_plan.py     qué hay en cada casa (datos: estilo → fachadas → huecos y extras). Aquí se retoca una casa concreta
  casas_tejados.py  forma de las cubiertas
  casas_piezas.py   las piezas sueltas (ventana, reja, balcón, puerta, alero…)
  casas.py          las coloca. `casas_del_pueblo(ctx)` devuelve el plan y `puertas(ctx)` los umbrales, para terreno.py

Ver solo unas calles mientras se trabaja: ALB_CASAS_CAJA="x0,z0,x1,z1" limita lo que se dibuja a las partes con el centro dentro.
"""
import math
import os
import re

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import casas_plan as cp
from . import casas_tejados as ct

RADIO = 0.055                       # canto de las esquinas
ROMO = 0.018                        # canto de los huecos
ROTULOS = []                        # huecos para el atlas alb_rotulos: dict(tipo, texto, marco, u, v, w, ancho, alto)

# Objetos del kit pegados a las fachadas. El motor no recorta por distancia estos objetos (props.js: la versión de lejos se pinta siempre), así que
# solo se ponen donde el jugador los tiene a un palmo, los primeros de cada lista por cercanía al centro del mapa; el resto son piezas propias.
CUPO = dict(meter_box=46, mailbox_wall_01=16, door_curtain_01=22, cable=60)
CERCA, MEDIA = 8.0, 30.0            # metros desde los que se ve un hueco: hasta CERCA lleva todo el detalle; más allá de MEDIA, lo justo

_plan = None


def casas_del_pueblo(ctx):
    global _plan
    if _plan is None:
        _plan = cp.plan(ctx.datos, ctx.reservada)
    return _plan


def puertas(ctx):
    """[dict(x, z, y, normal, ancho, tipo, parte)] de todas las puertas a la calle y a los patios: y es la cota del umbral."""
    out = []
    for c in casas_del_pueblo(ctx).values():
        for f in c.fachadas:
            for h in f.huecos:
                q = next((k for k in DELANTE if k['parte'] == c.parte.id and k['i'] == f.i and any(a - 0.2 < h.uc < b_ + 0.2 for a, b_ in k['tapa'])), None)
                if h.tipo in ('puerta', 'garaje', 'escaparate', 'arco') and (h.v0 - f.suelo_en(h.uc) < 0.8 or q):
                    x, zz = f.arista.punto(f.W - h.uc)
                    y = h.v0
                    if q and h.tipo != 'garaje':                           # la puerta sale a un rellano de los de _delante: terreno.py no pone el suyo
                        y = min(f.suelo_en(h.u0), f.suelo_en(h.u1)) + 0.08
                    out.append(dict(x=x, z=zz, y=y, normal=f.arista.normal, ancho=h.u1 - h.u0, tipo=h.tipo, parte=c.parte.id))
    return out


# ------------------------------------------------------------------------------------------------ qué se ve desde la calle
def _a_la_vista(ctx, casas, T, tope=45.0, paso=2.2):
    """Apunta en cada hueco (d['vis']) y en cada coronación (f.vis) desde cuántos metros de calle se llega a ver: 99 si no se ve. Se tiran rayos desde
    los ojos de alguien que anda por las calles contra los muros y tejados de todo el pueblo. El detalle se reparte con esto."""
    try:
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
    except ImportError:                                                   # fuera de Blender no se dibuja: basta con lo que diga la arista
        return
    V, F = [], []
    for t in T.values():
        p = t.parte
        for a in p.aristas:
            y0, k = (min(q[1] for q in a.suelo) if a.suelo else p.suelo_min) - 1.0, len(V)
            V += [(a.a[0], y0, a.a[1]), (a.b[0], y0, a.b[1]), (a.b[0], t.en(a.b), a.b[1]), (a.a[0], t.en(a.a), a.a[1])]
            F.append((k, k + 1, k + 2, k + 3))
        pts, tris = b.triangula(p.anillos)
        k = len(V)
        V += [(x, t.en((x, w)), w) for x, w in pts]
        F += [tuple(k + i for i in q) for q in tris]
    arbol = BVHTree.FromPolygons(V, F)
    E = []
    for q in ctx.datos.zonas_suelo():
        if q.tipo in ('campo', 'barranco', 'talud', 'muro', 'patio'):     # por ahí no se anda (juego.NO_PISA)
            continue
        R = np.array(q.anillos[0])
        X, Z = (k.ravel() for k in np.meshgrid(np.arange(R[:, 0].min() + .3, R[:, 0].max(), paso), np.arange(R[:, 1].min() + .3, R[:, 1].max(), paso)))
        m = b.dentro_anillos(q.anillos, X, Z) & (np.abs(X) < 104) & (np.abs(Z) < 134)
        if m.any():
            E.append(np.stack([X[m], np.broadcast_to(ctx.datos.altura_zona(q.id, X[m], Z[m]), (int(m.sum()),)) + 1.65, Z[m]], 1))
    if not E:
        return
    E = np.concatenate(E)

    def desde(pt, n, tandas=80):
        pt = np.array(pt)
        d = E - pt
        L = np.linalg.norm(d, axis=1)
        i = np.flatnonzero((L < tope) & (d @ n > 0.08 * L))
        i = i[np.argsort(L[i])]
        if len(i) > tandas:                                               # las más cercanas todas; de las demás, salteadas
            i = np.concatenate([i[:tandas // 2], i[tandas // 2::max(1, (len(i) - tandas // 2) // (tandas // 2))]])
        o = Vector(pt)
        return next((float(L[j]) for j in i if arbol.ray_cast(o, Vector(d[j] / L[j]), float(L[j]))[0] is None), 99.0)
    for c in casas.values():
        for f in c.fachadas:
            n = np.array((f.arista.normal[0], 0.0, f.arista.normal[1]))
            fr, _ = b.marco(f.arista.a, f.arista.b, 0.0)
            for h in f.huecos:
                h.d['vis'] = min(desde(fr.p(h.uc, (h.v0 + h.v1) / 2, 0.12), n), desde(fr.p(h.uc, h.v1 - 0.1, 0.5), n))
            f.vis = min(desde(fr.p(u, f.tope_en(u) - 0.05, 0.3), n) for u in ((0.2, f.W / 2, f.W - 0.2) if f.W > 1.5 else (f.W / 2,)))


def _reparte_kit(ctx, casas, dentro):
    """Marca los extras que se dibujan con un objeto del kit (e.d['kit']) hasta agotar CUPO, de más cerca a más lejos del centro del mapa."""
    todo = []
    for c in casas.values():
        for f in c.fachadas:
            if f.detalle < 2 or not dentro(c.parte):
                continue
            x, w = f.arista.punto(f.W / 2)
            d = math.hypot(x, w) - (12.0 if f.real else 0.0)
            todo += [(d, i, c, f, e) for i, e in enumerate(f.extras) if e.tipo in ('contador', 'buzon', 'cables')]
            todo += [(d, -1 - i, c, f, h) for i, h in enumerate(f.huecos) if h.tipo == 'puerta' and h.d.get('cortina') and h.u1 - h.u0 < 1.12]
    gasto = dict.fromkeys(CUPO, 0)
    for d, _, c, f, e in sorted(todo, key=lambda q: (q[0], q[2].parte.id, q[1])):
        k = {'contador': 'meter_box', 'buzon': 'mailbox_wall_01', 'cables': 'cable', 'puerta': 'door_curtain_01'}[e.tipo]
        if gasto[k] < CUPO[k] and not (k == 'mailbox_wall_01' and e.d.get('color')):
            if k == 'cable':                                              # solo los mazos negros trenzados (025, 032) van con la pieza del kit
                if b.azar('mazo negro', c.parte.id, f.i).random() > 0.45:
                    continue
                gasto[k] += max(0, int(f.W / 3))
            else:
                gasto[k] += 1
            e.d['kit'] = True


# ------------------------------------------------------------------------------------------------ dibujo de una casa
class _Vecinas:
    """Aristas anterior y siguiente en el contorno, para redondear esquinas y cerrar antepechos."""

    def __init__(self, p):
        self.v = {}
        anillos = {}
        for i, a in enumerate(p.aristas):
            anillos.setdefault(a.anillo, []).append((a.indice, i))
        for q in anillos.values():
            q = [i for _, i in sorted(q)]
            for k, i in enumerate(q):
                self.v[i] = q[k - 1], q[(k + 1) % len(q)]

    def __getitem__(self, i):
        return self.v[i]


def _convexa(na, nb):
    return na[0] * nb[1] - na[1] * nb[0] > 0.17


def _recortes(p, i, a, vec):
    """(d0, d1): cuánto se queda corto el paño en cada extremo por el canto redondeado (d0, el izquierdo visto desde fuera)."""
    if (p.id, i) in cp.SOBRE:                                              # su esquina va viva: la forra el ladrillo de cp.CADENAS
        return 0.0, 0.0
    ant, sig = p.aristas[vec[i][0]], p.aristas[vec[i][1]]
    d1 = b.recorte_esquina(ant.normal, a.normal, RADIO) if ant.tipo != 'medianera' and _convexa(ant.normal, a.normal) else 0.0
    d0 = b.recorte_esquina(a.normal, sig.normal, RADIO) if sig.tipo != 'medianera' and _convexa(a.normal, sig.normal) else 0.0
    lim = a.largo * 0.3
    return min(d0, lim), min(d1, lim)


def _faja(q, u0, u1):
    """trozo de la polilínea [(u, v)] entre u0 y u1."""
    U, V = [k[0] for k in q], [k[1] for k in q]
    return [(u0, float(np.interp(u0, U, V)))] + [k for k in q if u0 + 1e-3 < k[0] < u1 - 1e-3] + [(u1, float(np.interp(u1, U, V)))]


def _pano(B, mat, tinte, fr, bajo, alto, huecos, modo, celda):
    """Polígono de muro entre dos polilíneas (mismo principio y fin en u) con sus huecos."""
    alto = [(u, max(v, float(np.interp(u, *zip(*bajo))) + 0.002)) for u, v in alto]
    if max(v for _, v in alto) - min(v for _, v in bajo) < 0.02 or bajo[-1][0] - bajo[0][0] < 0.01:
        return
    pts, tris = b.triangula([bajo + alto[::-1]] + [[(o.u0, o.v0), (o.u1, o.v0), (o.u1, o.v1), (o.u0, o.v1)] for o in huecos])
    b.malla(B, mat, [fr.p(*q) for q in pts], tris, [(fr.u0 + q[0], q[1]) for q in pts], tinte, modo, celda=celda)


def _colision(B, fr, bajo, alto):
    """Paño de colisión con los menos triángulos posibles: por abajo recto y enterrado, por arriba la coronación."""
    v = min(q[1] for q in bajo) - 0.3
    pts, tris = b.triangula([[(bajo[0][0], v), (bajo[-1][0], v)] + cp.simplifica(alto, 0.12)[::-1]])
    b.col_tris(B, [fr.p(*q) for q in pts], tris, 'plaster')


def dibuja_fachada(B, ctx, casa, f, vec, celda):
    p, st, a, t = casa.parte, casa.estilo, f.arista, casa.techo
    W = f.W
    fr, _ = b.marco(a.a, a.b, 0.0)
    r = b.azar('dibujo', p.id, f.i)
    mat, tin = f.muro or st.muro
    d0, d1 = _recortes(p, f.i, a, vec)
    suelo, tope = _faja(f.suelo, d0, W - d1), _faja(f.tope, d0, W - d1)
    if max(v for _, v in tope) < min(v for _, v in suelo) + 0.05:
        return
    pie = [(u, v - b.ENTERRADO) for u, v in suelo]
    _colision(B, fr, pie, tope)
    romo = ROMO if f.detalle > 1 else 0.0
    ops = []
    for h in f.huecos:
        if h.d.get('vis', 5.0) > 90 and h.v0 - f.suelo_en(h.uc) > 0.3:     # patios de luces: no se ven desde ningún punto que se pise
            continue
        o = b.Op({'balcon': 'balcony', 'ventana': 'window', 'ventanuco': 'window'}.get(h.tipo, 'door'), h.u0, h.v0, h.u1, h.v1)
        o.p['h'] = h
        o.p['abajo'] = h.tipo in ('ventana', 'ventanuco')
        ops.append(o)
        if h.d.get('chaflan') and romo:                                    # hueco abocinado
            o.p['romo'] = min(0.12, float(h.d['chaflan']))
            continue
        o.p['romo'] = romo if h.v0 - f.suelo_en(h.uc) < 2.6 else 0.0           # más arriba el canto no se distingue
    hol = [z.romo(o, o.p['romo']) if o.p['romo'] else o for o in ops]
    # ---- zócalo y paño
    zoc = f.zocalo if f.detalle > 0 else None
    corte = None
    if zoc and max(v for _, v in tope) - min(v for _, v in suelo) > zoc[2] + 0.8:
        zm, zt, za, nivel, remate, zv = zoc
        base_z = max(v for _, v in suelo)
        nivel = nivel and base_z - min(v for _, v in suelo) + za < 2.25        # a nivel, salvo que abajo quedara más alto que una persona
        cor = [(d0, base_z + za), (W - d1, base_z + za)] if nivel else [(u, v + za) for u, v in suelo]
        cor = [(u, min(v, float(np.interp(u, *zip(*tope))) - 0.1)) for u, v in cor]
        fz = fr.sub(0.0, 0.0, zv)
        fz.u0 = fr.u0
        _pano(B, zm, zt, fz, pie, cor, ops, 'lm', celda)
        # canto de arriba (y su filete, si lleva)
        x = d0
        cortes = sorted((o.u0, o.u1) for o in ops if o.v0 < float(np.interp(o.uc, *zip(*cor))) < o.v1)
        for c0, c1 in cortes + [(W - d1, W - d1)]:
            if c0 - x > 0.03:
                q = _faja(cor, x, c0)
                for (ua, va), (ub, vb) in zip(q, q[1:]):
                    g = 0.034 if remate else 0.0
                    P = [[fr.p(ua, va + g, 0.0), fr.p(ub, vb + g, 0.0), fr.p(ub, vb + g, zv + g * 0.5), fr.p(ua, va + g, zv + g * 0.5)]]
                    H = [(0, 1, 0)]
                    if g:
                        P += [[fr.p(ua, va, zv + g * 0.5), fr.p(ub, vb, zv + g * 0.5), fr.p(ub, vb + g, zv + g * 0.5), fr.p(ua, va + g, zv + g * 0.5)],
                              [fr.p(ua, va, zv), fr.p(ub, vb, zv), fr.p(ub, vb, zv + g * 0.5), fr.p(ua, va, zv + g * 0.5)]]
                        H += [fr.W, (0, -1, 0)]
                    z.quads(B, 'paint' if remate else zm, P, None, H, (0.60, 0.58, 0.54, 1) if remate else zt, 'vc', celda=celda)
            x = max(x, c1)
        z.quads(B, zm, [[fr.p(u, v0, 0.0), fr.p(u, v0, zv), fr.p(u, v1, zv), fr.p(u, v1, 0.0)] for u, v0, v1 in ((d0, pie[0][1], cor[0][1]), (W - d1, pie[-1][1], cor[-1][1]))],
                None, [[-q for q in fr.U], fr.U], zt, 'vc', celda=celda)
        bajo = [(u, v - 0.05) for u, v in cor]
        corte = cor
        _pano(B, mat, tin, fr, bajo, tope, hol, 'lm', celda)
    else:
        _pano(B, mat, tin, fr, pie, tope, hol, 'lm', celda)
    # ---- esquinas
    j = vec[f.i][1]
    sig = p.aristas[j]
    if d0 > 0:
        c = a.b
        y1 = min(f.tope_en(0.0), t.en(c) + (t.pretil.get(j, 0.0) if t.tipo == 'azotea' else 0.0) + (0.0 if t.tipo != 'azotea' else 0.0))
        y0 = f.suelo_en(0.0) - b.ENTERRADO
        k = corte[0][1] if corte else y0
        otra = next((g for g in casa.fachadas if g.i == j), None)
        if corte and otra and otra.zocalo:
            z.esquina_viva(B, zoc[0], c, a.normal, sig.normal, y0, k, RADIO, zoc[1], r, celda, zoc[5], simple=f.vis > 14)
        else:
            k = y0
        z.esquina_viva(B, mat, c, a.normal, sig.normal, max(y0, k - 0.05), y1, RADIO, tin, r, celda, simple=f.detalle < 2 or f.vis > 14)
    # ---- huecos
    for o in ops:
        _hueco(B, ctx, casa, f, fr, o, ops, mat, tin, zoc, corte, o.p['romo'], r, celda)
    if f.ficha or (p.id, f.i) in cp.CADENAS:
        _de_la_ficha(B, ctx, casa, f, fr, ops, zoc, corte, tin, r, celda)
    # ---- coronación
    _corona(B, casa, f, fr, d0, d1, vec, r, celda)
    # ---- lo que cuelga
    for e in f.extras:
        _extra(B, ctx, casa, f, fr, e, ops, r, celda)
    if (f.detalle > 1 and a.tipo == 'calle' or p.id in cp.TRASERAS) and W > 0.8:
        _desgaste(B, fr, f, st, ops, r)


ENFOSCADO = (0.41, 0.40, 0.375, 1)                                          # cemento sin pintar sobre el grano de la cal


def _de_la_ficha(B, ctx, casa, f, fr, ops, zoc, corte, tin, r, celda):
    """Lo que la ficha de la foto trae y no es hueco ni extra: ladrillo a la vista bajo la cal, parches de cemento o de bloque y enredaderas."""
    q, p, W = f.ficha, casa.parte, f.W
    cad = list(cp.CADENAS.get((p.id, f.i), ()))
    k = q.get('cadena')
    if isinstance(k, dict) and k.get('u'):
        c = re.search(r'#[0-9a-f]{6}', str(k.get('descripcion') or '') + str(k.get('color') or ''))
        u0, u1 = (float(v) for v in k['u'])
        z.cadena(B, fr, max(0.0, u0), min(W, u1), f.suelo_en(u0) - 0.05, f.tope_en(u0) - 0.05, 0 if u0 < 0.2 else 1, b.hexa(c.group(0), cp.BASES['alb_cal']) if c else (0.55, 0.40, 0.33, 1), celda, r,
                 hilada=0.28, w=0.022, diente=0.11, grupo=1)
    for k in cad:
        z.cadena(B, fr, *k['u'], *k['y'], k['lado'], cp.c4((0.97, 0.955, 0.93)), celda, r)
    if (p.id, f.i) == (ct.TORRE, 0):                                       # impostas de la torre y su tubo de chimenea
        for y, tr in ((14.60, ((7.86, W + 0.02),)), (15.98, ((7.86, 8.66), (9.54, W + 0.02)))):
            for u0, u1 in tr:
                z.bloque(B, 'alb_cal', fr, u0, u1, y - 0.05, y + 0.05, 0.0, 0.05, cp.c4((0.96, 0.95, 0.92)), celda, 0.012)
        x, _, w = fr.p(8.9, 0, -0.9)
        y = casa.techo.en((x, w))
        z.tubo(B, 'paint', [(x, y - 0.2, w), (x, 18.05, w)], 0.10, 9, (0.44, 0.45, 0.46, 1), celda=celda)
        B.cylinder('paint', (x, 18.02, w), 0.17, 0.07, 9, (0.12, 0.12, 0.12, 1), 'vc', (True, True), 0.13, cellpt=(x, 0, w))
        B.cylinder('paint', (x, 18.13, w), 0.19, 0.09, 9, (0.10, 0.10, 0.10, 1), 'vc', (True, True), 0.11, cellpt=(x, 0, w))
    if (p.id, f.i) == (ct.TORRE, 4):
        for y in (14.60, 15.98):
            z.bloque(B, 'alb_cal', fr, -0.04, 0.84, y - 0.05, y + 0.05, 0.0, 0.05, cp.c4((0.96, 0.95, 0.92)), celda, 0.012)
    for k in q.get('parches') or ():
        if not k.get('u') or not k.get('y'):
            continue
        (u0, u1), (v0, v1) = k['u'], k['y']
        u0, u1 = max(0.03, u0), min(W - 0.03, u1)
        t = str(k.get('material') or '') + ' ' + str(k.get('descripcion') or '')
        bloque = 'bloque' in t
        mat = 'alb_cal'                                                   # enfoscado, bloque o cal: el mismo grano, cada uno con su color
        c = cp._hexa(k['color'], cp.BASES[mat], mat) if k.get('color') else ENFOSCADO
        if k.get('material'):                                             # medio hastial de cada cosa: llega hasta la esquina
            u0, u1 = 0.03 if u0 < 1.5 else u0 - (0.0 if bloque else 0.16), W - 0.03 if W - u1 < 1.5 else u1       # la mitad de cal monta sobre la de bloque: entre las dos asomaba el paño, negro del horneado
        x = u0
        v0 = max(v0, min(f.suelo_en(u0), f.suelo_en(u1)) - 0.1) if v0 > f.suelo_en((u0 + u1) / 2) - 1 else v0
        v1 = min(v1, f.tope_en(u0) - 0.06, f.tope_en(u1) - 0.06) + (0.06 if k.get('material') else 0.0)
        corta = sorted((o.u0 - 0.03, o.u1 + 0.03) for o in ops if o.u1 > u0 and o.u0 < u1 and o.v1 > v0 and o.v0 < v1 and not (o.v0 > v0 + 0.05 and o.v1 < v1 - 0.05))
        for a, c1 in corta + [(u1, u1)]:
            if a - x > (0.3 if k.get('material') else max(0.3, min(0.7, 0.42 * (v1 - v0)))):        # una tira alta y estrecha se leía como una hoja pegada a la pared
                dentro_ = [o for o in ops if o.u0 > x + 0.02 and o.u1 < a - 0.02 and o.v0 > v0 and o.v1 < v1]
                z.mancha(B, fr, x, a, v0, v1, mat, c, celda, r, (f.zocalo[5] if zoc else 0.0) + (0.012 if k.get('material') and not bloque else 0.007), (0, 0, 0, 0) if bloque else (0, 0, 0, 1) if k.get('material') else (0, 1, 1, 1), dentro_, bloque and f.vis < 25)
            x = max(x, c1)
    e = q.get('enredadera')
    for k in ([e] if isinstance(e, dict) else e or ()):
        flor = 'trepadora' in str(k.get('descripcion'))
        u = sum(k['u']) / 2                                               # el tronco sale entre las puertas, no delante de una
        u = min((u + s * i * 0.1 for i in range(16) for s in (-1, 1) if not any(o.v0 - f.suelo_en(o.uc) < 0.6 and o.u0 - 0.3 < u + s * i * 0.1 < o.u1 + 0.3 for o in ops)), key=lambda x: abs(x - u), default=u)
        _trepa(B, fr, f, u, k['y'][1], abs(k['u'][1] - k['u'][0]), 'bougainvillea_wall_02' if flor else 'grapevine_wall_02', ops)


def _trepa(B, fr, f, u, alto, ancho, pid, ops=()):
    """Planta trepadora del kit pegada al muro, con el pie en el suelo; su copa nunca tapa una puerta (de ventana, solo el borde)."""
    w0, h0 = {'bougainvillea_wall_02': (2.90, 3.17), 'grapevine_wall_02': (4.24, 3.37)}[pid]
    g = f.suelo_en(u)
    e0 = min(1.6, max(0.55, ((ancho / w0) + (alto - g) / h0) / 2))
    for k in range(9):                                                    # cada vez más chica y, con cada tamaño, el sitio libre más cercano
        e = e0 * (1.0 - 0.07 * k)
        m = w0 * e / 2
        for x in sorted(np.arange(0.35, max(0.4, f.W - 0.3), 0.1), key=lambda q: abs(q - u)):
            if abs(x - u) > 4.0:
                break
            sin_puerta = not any(o.v0 - f.suelo_en(o.uc) < 0.8 and o.u0 - 0.06 < x + m and o.u1 + 0.06 > x - m for o in ops)
            if sin_puerta and not any(o.v0 - g < h0 * e and o.u0 + 0.15 < x + m * 0.8 and o.u1 - 0.15 > x - m * 0.8 for o in ops):
                B.kitprop(pid, fr.p(x, f.suelo_en(x) - 0.03, 0.01), math.atan2(fr.W[0], fr.W[2]), round(e, 3), nocol=True)
                return


def _desgaste(B, fr, f, st, ops, r):
    s = lambda: r.randrange(1 << 20)  # noqa: E731
    U, N, W = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2]), f.W
    p0 = fr.p(0.0, f.suelo_en(0.0), 0.0)
    v = min(1.0, st.vieja)
    B.wear.append(dict(t='splash', p0=p0, U=U, W=N, len=W, h=(0.12, 0.4 + 0.25 * v), k=r.uniform(0.6, 0.95), s=s()))
    B.wear.append(dict(t='foot', p0=p0, U=U, W=N, len=W, d=r.uniform(0.3, 0.6), k=r.uniform(0.45, 0.75), s=s()))
    if v > 0.45 or r.random() < 0.35:
        B.wear.append(dict(t='damp', p0=p0, U=U, W=N, len=W, h=(0.4, 0.8 + 0.8 * v), k=0.45 + 0.5 * v, s=s()))
    for o in ops:
        if o.kind != 'door' and r.random() < 0.5 + 0.4 * v:
            B.wear.append(dict(t='drip', p=fr.p(o.uc, o.v0 - 0.05, 0.0), U=U, W=N, w=o.w + (0.5 if o.kind == 'balcony' else 0.12), L=r.uniform(0.5, 1.6), k=r.uniform(0.3, 0.7), s=s()))
    n = int(W * (0.25 + 0.5 * v))                                          # churretes que bajan de la coronación (028, 030)
    for _ in range(n):
        u = r.uniform(0.2, W - 0.2)
        B.wear.append(dict(t='drip', p=fr.p(u, f.tope_en(u) - 0.12, 0.0), U=U, W=N, w=r.uniform(0.3, 1.1), L=r.uniform(0.5, 1.9), k=r.uniform(0.25, 0.65), s=s()))


def _hondo_libre(p, fr, u0, u1, w, tope):
    """Cuánto se puede entrar desde la fachada, entre u0 y u1, sin salirse de la casa."""
    d = 0.0
    for k in range(1, int(tope / 0.2) + 1):
        q = [fr.p(u, 0.0, w - 0.2 * k) for u in (u0, (u0 + u1) / 2, u1)]
        if not all(bool(b.dentro_anillos(p.anillos, x[0], x[2])) for x in q):
            break
        d = 0.2 * k
    return max(0.0, d - 0.12)


def _sala(B, casa, f, fr, o, w, r, celda, clase, hondo, tela=None, cinta=None):
    """Habitación detrás del hueco, si cabe. Devuelve el fondo que ha tenido, o 0."""
    p = casa.parte
    m = 0.12 if clase == 'zaguan' else 0.35
    for g in (m, 0.05):
        t = _hondo_libre(p, fr, o.u0 - g - 0.1, o.u1 + g + 0.1, w, hondo)
        if t >= (1.2 if clase == 'zaguan' else 0.55):
            t = min(t, hondo)
            z.estancia(B, fr, o, w, t, (g, g), o.v0 if clase == 'zaguan' else o.v0 - 0.85, r, celda, clase, tela, cinta)
            return t
    return 0.0


def _hueco(B, ctx, casa, f, fr, o, ops, mat, tin, zoc, corte, romo, r, celda):
    st, h = casa.estilo, o.p['h']
    d, t = h.d, h.tipo
    fino = f.detalle > 1
    libre = o.v0 - f.suelo_en(o.uc)
    vis = d.get('vis', 5.0 if fino else 20.0)
    cerca = vis < CERCA and libre < 2.4 and f.detalle > 0                 # a un palmo de quien pasa
    if vis > MEDIA:                                                       # patios de luces y traseras que no se ven desde ninguna calle
        fino = cerca = False
        romo = 0.0
    if vis > 90 and t in ('ventana', 'ventanuco', 'balcon'):
        d = {k: v for k, v in d.items() if k not in ('reja', 'recercado', 'contraventanas', 'macetas', 'baranda', 'losa', 'cierre')}
        d.update(baranda='antepecho', cierre=h.d.get('cierre') if h.d.get('cierre') != 'alicantina' else 'persiana')
        z.derrame(B, mat, fr, o, st.fondo, tin, celda, 0.0, abajo=True)
        z.carpinteria(B, fr, o, st.fondo, d.get('color', st.carp), d.get('persiana') or 0.0, d.get('color_persiana', st.persiana), r, celda, 1 if o.w < 0.8 else 2, d.get('visillo'), simple=True)
        return
    if vis > 90 and t == 'puerta':                                        # tampoco la ve nadie: hoja lisa en su hueco
        z.derrame(B, mat, fr, o, st.fondo, tin, celda, 0.0, abajo=True)
        z.quads(B, 'paint', [[fr.p(o.u0, o.v0, -st.fondo), fr.p(o.u1, o.v0, -st.fondo), fr.p(o.u1, o.v1, -st.fondo), fr.p(o.u0, o.v1, -st.fondo)]], None, fr.W, d.get('color', st.carp), 'vc', celda=celda)
        return
    if romo:
        z.canto_hueco(B, mat, fr, o, romo, tin, celda)
    k = None
    if corte:
        v = float(np.interp(o.uc, *zip(*corte)))
        if v > o.v0 + 0.05:
            k = (v, zoc[0], zoc[1], zoc[5])
    prof = d.get('fondo') or {'garaje': 0.30, 'puerta': st.fondo, 'arco': 0.5}.get(t, st.fondo - 0.03)
    hierro = d.get('color_reja') or st.hierro
    jam = str(d.get('jambas') or '')
    if jam:                                                               # jambas forradas de piedra o de mármol
        c = re.search(r'#[0-9a-f]{6}', jam)
        mj = ('alb_laja', cp._hexa(c.group(0), cp.BASES['alb_laja'], 'alb_laja') if c else (1, 1, 1, 1)) if 'laja' in jam else ('paint', (0.62, 0.50, 0.45, 1) if 'rosado' in jam else z.MARMOL)
        z.derrame(B, mj[0], fr, o, prof, mj[1], celda, 0.0, abajo=False)
        if fino:
            z.aro(B, mj[0], fr, o.u0 - 0.10, o.u1 + 0.10, o.v0, o.v1 + 0.10, 0.10, 0.022, mj[1], celda, lados='rtl', canto=0.022)
    else:
        z.derrame(B, mat, fr, o, prof, tin, celda, romo, abajo=t in ('ventana', 'ventanuco'), corte=k)
    if d.get('arco') and t != 'arco' and vis <= MEDIA:
        z.arco(B, mat, fr, o, prof - 0.02, tin, celda, 'rebajado' in str(d['arco']), 12 if fino else 6)
    color = d.get('color', st.carp)
    if d.get('paves'):
        z.alfeizar(B, fr, o, celda, d.get('alfeizar', st.alfeizar), prof - 0.05, cerca=cerca)
        z.paves(B, fr, o, prof, celda)
    elif t in ('ventana', 'ventanuco', 'balcon'):
        if t != 'balcon' and fino:
            z.alfeizar(B, fr, o, celda, d.get('alfeizar', st.alfeizar), prof - 0.05, cerca=cerca)
        if d.get('cierre') == 'postigo':
            z.postigos(B, fr, o, prof, d.get('madera', cp.POSTIGOS[0][0]), celda, r, cerca=cerca)
        else:
            ali = d.get('cierre') == 'alicantina' and (d.get('persiana') or 0) > 0.1
            if ali:
                z.alicantina(B, fr, o, d['persiana'], d.get('color_persiana', st.persiana), r, celda, cerca=cerca, hondo=prof if d.get('reja') not in ('ninguna', None, 'dentro') and o.h > 0.6 else 0.0)
            per = 0.0 if ali else d.get('persiana', 0.0) or 0.0
            tapa = d['persiana'] if ali else per                          # lo que de verdad queda tapado
            guias = cerca and d.get('cierre') == 'persiana'
            sala = 0.0
            if cerca and tapa < 0.62 and o.w > 0.5 and r.random() < 0.72:
                clase = 'cocina' if t == 'ventanuco' or r.random() < 0.3 else r.choice(('salon', 'salon', 'alcoba'))
                sala = _sala(B, casa, f, fr, o, -prof + 0.012, r, celda, clase, r.uniform(1.3, 2.0),
                             d.get('visillo') or cp.VISILLOS[0] if r.random() < 0.72 and t != 'ventanuco' else None, r.choice((-1, 1)) if guias else None)
            z.carpinteria(B, fr, o, prof, color, per, d.get('color_persiana', st.persiana), r, celda, d.get('hojas', 2) or 2,
                          d.get('visillo'), peana=0.55 if t == 'balcon' and r.random() < 0.5 else 0.0, mat='alb_madera' if color[0] > 0.25 and color[0] > 2.5 * color[2] else 'paint',
                          simple=not fino and not cerca or libre > 3.7 and not cerca, cerca=cerca, guias=guias, sala=sala > 0)
        rj = d.get('reja', 'ninguna')
        if t != 'balcon' and rj not in ('ninguna', None):
            if rj == 'panza' and o.h < 1.15:
                rj = 'cresta'
            z.reja(B, fr, o, rj if vis <= MEDIA else 'dentro', r, celda, color=hierro, cerca=cerca and rj != 'dentro')
        rec = d.get('recercado')
        if rec:
            c = b.hexa(rec, cp.BASES['alb_cal']) if isinstance(rec, str) and rec.startswith('#') else (0.10, 0.11, 0.13, 1)
            g = 0.13
            for q in ((o.u0 - g, o.u0, o.v0 - (g if t != 'balcon' else 0), o.v1 + g), (o.u1, o.u1 + g, o.v0 - (g if t != 'balcon' else 0), o.v1 + g), (o.u0, o.u1, o.v1, o.v1 + g)):
                z.caja(B, 'alb_cal', fr, *q, 0.0, 0.03, c, 'frltb', celda=celda)
        if d.get('contraventanas'):                                       # hojas abiertas contra la pared
            q = d['contraventanas']
            g = max(0.2, (float(q.get('ancho_total') or o.w * 2) - o.w) / 2)
            for u0 in (o.u0 - g, o.u1):
                if u0 > 0.02 and u0 + g < f.W - 0.02:
                    z.contraventana(B, fr, u0, u0 + g, o.v0, o.v1, cp._tinte(q, 'color', 'alb_madera', (0.6, 0.6, 0.6, 1)), celda)
        if t == 'balcon':
            br = d.get('baranda', st.balcon)
            if br == 'antepecho':
                n = max(3, int(o.w / 0.12))
                for i in range(n + 1):
                    z._barra(B, fr, o.u0 + o.w * i / n, o.v0 + 0.06, o.u0 + o.w * i / n, o.v0 + 0.95, 0.02, 0.013, hierro, celda)
                for v in (o.v0 + 0.08, o.v0 + 0.95):
                    z._barra(B, fr, o.u0 - 0.04, v, o.u1 + 0.04, v, 0.028, 0.026, hierro, celda)
            elif not d.get('sin_losa'):
                vu = min(0.55, max(0.36, f.frente * 0.15)) * (1.0 if libre > 2.4 else 0.6)
                losa = d.get('losa')
                if losa:
                    vu, losa = float(losa.get('vuelo') or vu), (max(0.02, losa['u'][0]), min(f.W - 0.02, losa['u'][1]))
                lado = min(o.u0 - 0.08, f.W - o.u1 - 0.08, 0.36)
                a0, a1 = z.balcon(B, fr, o, vu, br, st.canto, r, celda, hierro, st.mensula, cp.c4(tin, 0.98), ext=max(0.06, lado), mat=mat, losa=losa,
                                  paso=0.135 if libre < 3.6 else 0.17, alta=libre > 2.3)
                _macetas(B, fr, a0 + 0.12, a1 - 0.12, o.v0 - 0.03, vu - 0.16, int(d.get('macetas') or 0), r)
                d['vuelo'] = vu
                q = d.get('jaula')
                if isinstance(q, dict) and q.get('hasta_y'):               # balcón enjaulado: la baranda sigue hasta arriba en barrotes, con sus costados
                    x0, x1 = (min(f.W - 0.05, max(0.05, float(v))) for v in q['u'])
                    y0, y1, w1 = o.v0 + 0.95, float(q['hasta_y']), vu - 0.05
                    for v in (y1, (y0 + y1) / 2):
                        z._barra(B, fr, x0, v, x1, v, w1, 0.022, hierro, celda)
                        for u in (x0, x1):
                            z.caja(B, 'iron', fr, u - 0.008, u + 0.008, v - 0.011, v + 0.011, 0.0, w1, hierro, 'lrtb', celda=celda)
                    n_ = max(4, int((x1 - x0) / 0.14 + 0.5))
                    for i in range(n_ + 1):
                        u = x0 + (x1 - x0) * i / n_
                        z._barra(B, fr, u, y0, u, y1, w1 + 0.002, 0.014, hierro, celda)
                    for u, n0 in ((x0, -1), (x1, 1)):
                        for i in range(1, 4):
                            w = w1 * i / 4
                            z.quads(B, 'iron', [[fr.p(u, y0, w - 0.007), fr.p(u, y0, w + 0.007), fr.p(u, y1, w + 0.007), fr.p(u, y1, w - 0.007)]] * 2, None, [np.array(fr.U), -np.array(fr.U)], hierro, 'vc', celda=celda)
        elif d.get('macetas'):
            _macetas(B, fr, o.u0, o.u1, o.v0, 0.12, 1, r, True)
    elif t == 'garaje':
        z.garaje(B, fr, o, d.get('clase', 'plegada'), color, celda, r, prof - 0.04)
        # solera del rebaje: sin ella, entre el portón y la rampa de la calle se veía el vacío
        z.caja(B, 'paint', fr, o.u0, o.u1, min(f.suelo_en(o.u0), f.suelo_en(o.u1)) - 0.12, o.v0 + 0.004, 0.02 - prof, 0.015, (0.33, 0.31, 0.28, 1), 'ft', celda=celda)
    elif t in ('puerta', 'escaparate'):
        c = d.get('cortina')
        if t == 'escaparate':
            z.carpinteria(B, fr, o, prof - 0.1, color, d.get('persiana') or 0.0, d.get('color_persiana', st.persiana), r, celda, max(1, int(o.w / 0.9)))
        else:
            ab = 0.0
            if d.get('abierta') and cerca:                                # zaguán: la hoja abierta y la entrada con su solería, su zócalo y la puerta de dentro
                ab = _sala(B, casa, f, fr, o, -prof - 0.02, r, celda, 'zaguan', r.uniform(1.9, 2.7))
                if ab > 1.6:
                    q = fr.p(o.u0 + 0.20 if r.random() < 0.5 else o.u1 - 0.20, o.v0 + 0.01, -prof - ab + 0.35)
                    B.kitprop(r.choice(('aspidistra_pot_01', 'pot_basil_01', 'aspidistra_pot_01', 'pot_geraniums_01')), q, r.uniform(0, 6.28), .9, nocol=True)
            z.puerta(B, fr, o, d.get('clase', 'madera'), color, celda, r, prof, d.get('dibujo', 'plafones'), int(d.get('hojas') or 1), bool(d.get('montante')),
                     (cp._tinte(d, 'color_cortina', None, None) or r.choice(z.CORTINAS)) if c else None, bool(d.get('tablon')),
                     cerca=cerca, abierta=ab > 0, colgada=bool(d.get('kit')))
            if d.get('kit') and c:                                        # cortina de canutillo del kit, colgada del dintel (3 cm por delante de la hoja)
                k_ = min(1.18, max(0.85, (o.w - 0.02) / 0.93))
                B.kitprop('door_curtain_01', fr.p(o.uc + 0.01 * k_, min(o.v1 - 0.005, o.v0 + 2.13 * k_ + 0.03), -0.125 if d.get('tablon') else -0.09), math.atan2(fr.W[0], fr.W[2]), k_, nocol=True)
        # umbral: losa que vuela 3 cm y baja hasta el suelo; las mesetas y peldaños de delante son de terreno.py
        g = min(f.suelo_en(o.u0), f.suelo_en(o.u1))
        v = max(o.v0 - 0.045, g - 0.05) if o.v0 - g > 0.16 else min(o.v0 - 0.04, g - 0.05)
        cu = z.MARMOL if r.random() < 0.5 else (0.34, 0.32, 0.28, 1)
        if cerca:                                                         # con el canto matado, gastado de pisarlo
            z.caja(B, 'paint', fr, o.u0 - 0.02, o.u1 + 0.02, v, o.v0 - 0.008, -prof, 0.045, cu, 'frlb' if v > g else 'frl', celda=celda)
            z.quads(B, 'paint', [[fr.p(o.u0 - 0.02, o.v0 - 0.008, 0.045), fr.p(o.u1 + 0.02, o.v0 - 0.008, 0.045), fr.p(o.u1 + 0.02, o.v0, 0.030), fr.p(o.u0 - 0.02, o.v0, 0.030)],
                                 [fr.p(o.u0 - 0.02, o.v0, 0.030), fr.p(o.u1 + 0.02, o.v0, 0.030), fr.p(o.u1 + 0.02, o.v0, -prof), fr.p(o.u0 - 0.02, o.v0, -prof)]], None,
                    [np.array(fr.W) + np.array(fr.V), fr.V], cu, celda=celda)
        else:
            z.caja(B, 'paint', fr, o.u0 - 0.02, o.u1 + 0.02, v, o.v0, -prof, 0.045, cu, 'frltb' if v > g else 'frlt', celda=celda)
        if v > g:                                                         # umbral alto: por debajo de la losa sigue el zócalo o el muro
            zm, zt = (zoc[0], zoc[1]) if zoc and corte else (mat, tin)
            z.caja(B, zm, fr, o.u0 - 0.01, o.u1 + 0.01, g - 0.10, v, -0.05, zoc[5] if zoc and corte else 0.0, zt, 'f', celda=celda)
        if d.get('tejadillo') and fino:
            m, top = 0.22, o.v1 + 0.42
            if o.u0 > m + 0.05 and o.u1 < f.W - m - 0.05 and all(q is o or q.v0 > top + 0.12 or q.v1 < o.v1 or q.u1 < o.u0 - m or q.u0 > o.u1 + m for q in ops):
                z.tejadillo(B, fr, o.u0 - m, o.u1 + m, top, r, celda, vuelo=min(0.6, f.frente * 0.17))
    elif t == 'arco':
        z.quads(B, 'paint', [[fr.p(o.u0, o.v0, -prof), fr.p(o.u1, o.v0, -prof), fr.p(o.u1, o.v1, -prof), fr.p(o.u0, o.v1, -prof)]], None, fr.W, (0.03, 0.03, 0.03, 1), celda=celda)


def _macetas(B, fr, u0, u1, v, w, n, r, repisa=False):
    yaw = math.atan2(fr.W[0], fr.W[2])
    for i in range(n):
        u = u0 + (u1 - u0) * (i + 0.5 + r.uniform(-0.2, 0.2)) / n
        if r.random() < 0.35:                                             # no todos los tiestos de la repisa están ocupados
            continue
        pid = r.choice(['pot_geraniums_01', 'pot_gitanilla_01', 'pot_basil_01'])
        B.kitprop(pid, fr.p(u, v, w), yaw + r.uniform(-1.5, 1.5), r.uniform(0.6, 0.75) if repisa else r.uniform(0.72, 1.0))


# ------------------------------------------------------------------------------------------------ coronación
def _perfil(B, mat, fr, q, u0, u1, vb, tinte, celda):
    """Moldura corrida: q = [(vuelo, alto)] de abajo arriba, bajo la línea vb = [(u, v)]."""
    P, H, T = [], [], []
    en = lambda u: float(np.interp(u, *zip(*vb)))  # noqa: E731
    us = [u0] + [k[0] for k in vb if u0 + 0.01 < k[0] < u1 - 0.01] + [u1]
    W, L = np.array(fr.W), 0.0
    for (w0, h0), (w1, h1) in zip(q, q[1:]):
        n = W * (h1 - h0) + np.array((0, 1.0, 0)) * (w0 - w1)
        k = math.hypot(w1 - w0, h1 - h0)
        for a, c in zip(us, us[1:]):
            P.append([fr.p(a, en(a) + h0, w0), fr.p(c, en(c) + h0, w0), fr.p(c, en(c) + h1, w1), fr.p(a, en(a) + h1, w1)])
            H.append(n)
            T.append([(a, L), (c, L), (c, L + k), (a, L + k)])
        L += k
    U = np.array(fr.U)
    for u, s in ((u0, -1), (u1, 1)):                                       # tapas de los extremos
        c = [(w, en(u) + h) for w, h in q]
        for i in range(1, len(c) - 1):
            P.append([fr.p(u, c[0][1], c[0][0]), fr.p(u, c[i][1], c[i][0]), fr.p(u, c[i + 1][1], c[i + 1][0]), fr.p(u, c[i + 1][1], c[0][0])])
            H.append(U * s)
            T.append([(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)])
    z.quads(B, mat, P, T, H, tinte, 'vc', celda=celda)


def _corona(B, casa, f, fr, d0, d1, vec, r, celda):
    t, st, a, p, W = casa.techo, casa.estilo, f.arista, casa.parte, f.W
    mat, tin = f.muro or st.muro
    if t.tipo == 'azotea':
        _antepecho(B, casa, f.i, a, vec, st, mat, tin, r, celda, f)
        return
    m = a.punto(W / 2)
    k = min(t.planos, key=lambda q: q[0] * m[0] + q[1] * m[1] + q[2])
    cae = k[3][0] * a.normal[0] + k[3][1] * a.normal[1]
    fino = f.detalle > 1
    tejas = t.tipo == 'teja'
    if cae < 0.62 or len(f.tope) > 2 and tejas and cae < 0.8:
        # hastial o testero alto: remate de tejas tumbadas siguiendo la pendiente
        for (u0, v0), (u1, v1) in zip(f.tope, f.tope[1:]):
            if tejas:
                # cama de mortero que vuela bajo la hilera: sin ella, desde la calle se ve el cielo por debajo de las tejas
                _perfil(B, 'alb_cal', fr, [(0.0, -0.055), (0.080, -0.045), (0.097, 0.034)] if fino else [(0.0, -0.03), (0.097, 0.034)], u0, u1, [(u0, v0), (u1, v1)],
                        cp.c4((0.97, 0.96, 0.93)) if st.blanco else (0.62, 0.57, 0.50, 1), celda)
                z.media_cana(B, fr.p(u0, v0 + 0.01, 0.015), fr.p(u1, v1 + 0.01, 0.015), (0, 1, 0), r, celda, 0.095, st.blanco and r.random() < 0.6, st.teja[1], 3 if fino and v0 - f.suelo_en(u0) < 5 else 2, 0.42 if fino else 0.9)
            else:
                # remate de chapa que sigue la pendiente
                c = lambda u, v, w: fr.p(u, v, w)  # noqa: E731
                z.quads(B, 'paint', [[c(u0, v0 - .06, .05), c(u1, v1 - .06, .05), c(u1, v1 + .03, .05), c(u0, v0 + .03, .05)],
                                     [c(u0, v0 + .03, .05), c(u1, v1 + .03, .05), c(u1, v1 + .03, -.05), c(u0, v0 + .03, -.05)],
                                     [c(u0, v0 - .06, 0), c(u1, v1 - .06, 0), c(u1, v1 - .06, .05), c(u0, v0 - .06, .05)]],
                        None, [fr.W, (0, 1, 0), (0, -1, 0)], (0.4, 0.4, 0.38, 1), 'vc', celda=celda)
        return
    g = math.hypot(k[0], k[1])
    al = math.atan(g)
    D = np.array((a.normal[0] * math.cos(al), -math.sin(al), a.normal[1] * math.cos(al)))
    N = np.array((a.normal[0] * math.sin(al), math.cos(al), a.normal[1] * math.sin(al)))
    tl, tr_ = f.tope_en(0.0), f.tope_en(W)
    A, C = np.array(fr.p(0.0, tl, 0.0)), np.array(fr.p(W, tr_, 0.0))
    L = float(np.linalg.norm(C - A))
    U = (C - A) / L
    vuelo = {'cornisa': 0.42, 'rasilla': 0.36, 'dientes': 0.37, 'dientes_vistos': 0.35, 'losa': 0.30}.get(f.corona, 0.17 + 0.06 * r.random()) if fino else 0.14
    if not tejas:
        vuelo = 0.16
    # esquina con otro alero: los dos se alargan hasta la bisectriz
    e0 = e1 = 0.0
    for lado, j in ((0, vec[f.i][1]), (1, vec[f.i][0])):
        o = p.aristas[j]
        torre = (p.id, j) in cp.SOBRE or (p.id, f.i) in cp.SOBRE
        if (o.tipo != 'medianera' or torre) and _convexa(*((a.normal, o.normal) if lado == 0 else (o.normal, a.normal))):
            c = max(-0.5, min(1.0, a.normal[0] * o.normal[0] + a.normal[1] * o.normal[1]))
            e = vuelo * math.sqrt((1 - c) / (1 + c)) if k[3][0] * o.normal[0] + k[3][1] * o.normal[1] > -0.4 else 0.03
            if len(t.planos) < 3 and not torre:
                e = min(e, 0.10)
            if lado == 0:
                e0 = e
            else:
                e1 = e
    # faldón que sigue hasta la boca, con la misma textura
    ue, ve = ct.fase(t, k)
    Uf, Vf, esc = ct.marco_faldon(k)
    uv = lambda P: (P[0] * Uf[0] + P[2] * Uf[1] - ue, (P[0] * Vf[0] + P[2] * Vf[1] - ve) * esc)  # noqa: E731
    fin = vuelo - (0.02 if fino and tejas else 0.0)
    a0, a1 = A - U * e0, C + U * e1
    q = [a0 + D * fin, a1 + D * fin, a1, a0]
    m_, tt = st.teja if tejas else st.chapa
    z.quads(B, m_, [q], [[uv(s) for s in q]], N, tt, 'vc', celda=celda)
    bajo_c = (0.20, 0.16, 0.12, 1) if not st.blanco else (0.46, 0.44, 0.40, 1)
    G = N * (0.012 if fino and tejas else 0.045)
    z.quads(B, 'paint', [[s - G for s in q]], None, -N, bajo_c, 'vc', celda=celda)
    if not fino or not tejas:
        z.quads(B, 'paint', [[q[0] - G, q[1] - G, q[1], q[0]]], None, D, (0.42, 0.24, 0.16, 1) if tejas else (0.45, 0.45, 0.43, 1), 'vc', celda=celda)
    for s, u in ((q[0], -1), (q[1], 1)):
        w = q[3] if u < 0 else q[2]
        z.quads(B, 'paint', [[s - G, w - G, w, s]], None, U * u, bajo_c, 'vc', celda=celda)
    if tejas and fino:
        n = int((L + e0 + e1) / z.T_TEJA + 0.2)
        n0 = int(L / z.T_TEJA)
        o = (L - n0 * z.T_TEJA) / 2
        ini = o - math.floor((o + e0) / z.T_TEJA + 0.05) * z.T_TEJA
        n = max(1, int((L + e1 - ini) / z.T_TEJA + 0.1))
        alto = tl - f.suelo_en(0.0)
        z.hilera(B, A + U * ini + D * vuelo, U, D, N, n, 0.46, r, celda, st.blanco, 3, tinte=st.teja[1], canto=cp.c4((0.99, 0.97, 0.93), 0.92 if st.blanco else 0.55),
                 canales=alto < 4.0 and f.vis < 14, relleno=alto > 3.5 or f.vis > 9, hondo=0.075, lejos=2 if f.vis > 16 else f.vis > 7.5 or alto > 5.4)
    # molduras bajo el alero (estilo.json: pico de gorrión, cornisa con canecillos, filas de rasilla, losa)
    top = [(u, v - 0.03) for u, v in f.tope]
    ladrillo = ('alb_ladrillo', cp.pal('rasilla_alero', '#8a6a4c', 'alb_ladrillo', 1.3))
    L0, L1 = d0, W - d1
    fila = lambda paso: [L0 + (L1 - L0) * (i + 0.5) / m for m in [max(2, int((L1 - L0) / paso))] for i in range(m)]  # noqa: E731
    en = lambda u: float(np.interp(u, *zip(*top)))  # noqa: E731
    U_, W_ = np.array(fr.U), np.array(fr.W)
    if not fino:
        pass
    elif f.corona == 'cornisa':
        q = [(0.0, -0.46), (0.03, -0.46), (0.035, -0.40), (0.075, -0.34), (0.085, -0.25), (0.14, -0.19), (0.14, -0.165), (0.0, -0.165)]
        _perfil(B, 'alb_cal', fr, q, L0, L1, top, f.cornisa or st.cornisa, celda)
        for u in fila(0.21 if tl - f.suelo_en(0.0) < 5.2 else 0.26):
            v = en(u)
            z.caja(B, ladrillo[0], fr, u - 0.05, u + 0.05, v - 0.16, v - 0.075, 0.0, 0.25, ladrillo[1], 'frl', celda=celda)
        _perfil(B, 'alb_cal', fr, [(0.0, -0.075), (0.29, -0.075), (0.29, 0.02)], L0, L1, top, cp.c4((0.98, 0.98, 0.97)), celda)
    elif f.corona in ('dientes', 'dientes_vistos'):
        m2, c2 = ladrillo if f.corona == 'dientes_vistos' else (mat, tin)
        _perfil(B, m2, fr, [(0.0, -0.30), (0.04, -0.30), (0.04, -0.26), (0.0, -0.26)], L0, L1, top, c2, celda)
        for v0, v1, k in ((-0.26, -0.165, 0.085), (-0.125, -0.03, 0.17))[0 if tl - f.suelo_en(0.0) < 5.2 or f.ficha else 1:]:
            P, H = [], []
            pd = 0.19 if tl - f.suelo_en(0.0) < 5.2 or f.ficha else 0.225
            for u in fila(pd):
                v, a_ = en(u), pd * 0.474
                P += [[fr.p(u - a_, v + v0, k - 0.085), fr.p(u, v + v0, k), fr.p(u, v + v1, k), fr.p(u - a_, v + v1, k - 0.085)],
                      [fr.p(u, v + v0, k), fr.p(u + a_, v + v0, k - 0.085), fr.p(u + a_, v + v1, k - 0.085), fr.p(u, v + v1, k)]]
                H += [W_ - U_, W_ + U_]
            z.quads(B, m2, P, None, H, c2, 'vc', celda=celda)
        _perfil(B, m2, fr, [(0.0, -0.165), (0.115, -0.165), (0.115, -0.125), (0.085, -0.125)], L0, L1, top, c2, celda)
        _perfil(B, m2, fr, [(0.0, -0.03), (0.20, -0.03), (0.20, 0.02)], L0, L1, top, c2, celda)
    elif f.corona == 'rasilla':
        for v0, v1, k, x in ((-0.20, -0.125, 0.10, 0.0), (-0.09, -0.015, 0.21, 0.12)):
            for u in fila(0.24 if tl - f.suelo_en(0.0) < 5.2 else 0.29):
                u = min(u + x, L1 - 0.06)
                v = en(u)
                z.caja(B, ladrillo[0], fr, u - 0.058, u + 0.058, v + v0, v + v1, 0.0, k, ladrillo[1], 'frl', celda=celda)
            _perfil(B, 'alb_cal', fr, [(0.0, v0 - 0.03), (k + 0.01, v0 - 0.03), (k + 0.01, v0), (0.0, v0)], L0, L1, top, cp.c4((0.97, 0.97, 0.96)), celda)
    elif f.corona == 'losa':
        c = f.cornisa or (st.cornisa if st.cornisa[2] < 0.3 else cp.c4((0.97, 0.96, 0.94)))
        _perfil(B, 'alb_cal', fr, [(0.0, -0.11), (0.24, -0.11), (0.24, 0.03)], L0, L1, top, c, celda)
    if fino and st.canalon:
        c = (0.60, 0.60, 0.58, 1)
        o = A + D * (vuelo + 0.02) - np.array((0, 0.05, 0))
        w = np.array(fr.W)
        P, H = [], []
        an = [math.pi * i / 4 for i in range(5)]
        for x, y in zip(an, an[1:]):
            q = [o + w * (0.06 - 0.06 * math.cos(s)) + np.array((0, -0.065 * math.sin(s), 0)) for s in (x, y)]
            P.append([q[0], q[0] + U * L, q[1] + U * L, q[1]])
            H.append(-w * math.cos((x + y) / 2) - np.array((0, math.sin((x + y) / 2), 0)))
        z.quads(B, 'paint', P, None, H, c, 'vc', celda=celda)


def _antepecho(B, casa, i, a, vec, st, mat, tin, r, celda, f=None):
    """Cara interior y albardilla del antepecho de una azotea; con barandilla de hierro si es de los bajos."""
    t, p = casa.techo, casa.parte
    h = t.pretil.get(i, 0.0)
    if h <= 0:
        return
    y0, y1 = p.alero, p.alero + h
    fr, W = b.marco(a.a, a.b, 0.0)
    g = 0.17
    fuera = []
    # extremos interiores: a inglete con el antepecho vecino, o a escuadra si no lo hay
    for lado, j in ((0, vec[i][1]), (1, vec[i][0])):
        o = p.aristas[j]
        n0, n1 = np.array(a.normal), np.array(o.normal)
        c = float(n0 @ n1)
        s = float(n0[0] * n1[1] - n0[1] * n1[0]) * (1 if lado == 0 else -1)
        x = 0.0
        if t.pretil.get(j, 0.0) > 0 and abs(s) > 0.08:
            x = g * (1 - c) / s                                            # positivo en esquina convexa: la cara de dentro es más corta
        fuera.append(max(-0.6, min(W * 0.45, x)))
    u0, u1 = fuera[0], W - fuera[1]
    N = np.array(fr.W)
    z.quads(B, mat, [[fr.p(u1, y0 - 0.02, -g), fr.p(u0, y0 - 0.02, -g), fr.p(u0, y1, -g), fr.p(u1, y1, -g)]], None, -N, tin, 'lm' if W * h > 1.5 else 'vc', celda=celda)
    b.col_tris(B, [fr.p(u1, y0, -g), fr.p(u0, y0, -g), fr.p(u0, y1, -g), fr.p(u1, y1, -g), fr.p(0, y1, 0), fr.p(W, y1, 0)], [(0, 1, 2), (0, 2, 3), (3, 2, 4), (3, 4, 5)], 'plaster')
    q = st.remate_pretil
    m2, c2, v, e = {'teja': ('paint', (0.33, 0.15, 0.09, 1), 0.035, 0.035), 'losa': ('paint', (0.52, 0.50, 0.46, 1), 0.035, 0.045)}.get(q, (mat, tin, 0.0, 0.012))
    L = [(0.0 - (v if fuera[0] > 0 else 0), W + (v if fuera[1] > 0 else 0)), (u0, u1)]
    P = [[fr.p(L[0][0], y1 + e, v), fr.p(L[0][1], y1 + e, v), fr.p(L[1][1], y1 + e, -g - v), fr.p(L[1][0], y1 + e, -g - v)]]
    H = [(0, 1, 0)]
    if v:
        P += [[fr.p(L[0][0], y1, v), fr.p(L[0][1], y1, v), fr.p(L[0][1], y1 + e, v), fr.p(L[0][0], y1 + e, v)], [fr.p(L[1][0], y1, -g - v), fr.p(L[1][1], y1, -g - v), fr.p(L[1][1], y1 + e, -g - v), fr.p(L[1][0], y1 + e, -g - v)],
              [fr.p(L[0][0], y1, 0), fr.p(L[0][1], y1, 0), fr.p(L[0][1], y1, v), fr.p(L[0][0], y1, v)]]
        H += [N, -N, (0, -1, 0)]
    else:
        P.append([fr.p(0, y1, 0), fr.p(W, y1, 0), fr.p(W, y1 + e, 0), fr.p(0, y1 + e, 0)])
        H.append(N)
    z.quads(B, m2, P, None, H, c2, 'vc', celda=celda)
    k = cp.cierre_azotea(f.ficha) if f is not None and f.ficha else None
    if f is not None and f.vis > 90:                                       # no se ve desde ninguna calle: basta el antepecho
        return
    if k:
        _cierre_medido(B, fr, W, y1 + e, -g / 2, k, mat, tin, st, celda, f)
    elif h < 0.62 and W > 0.9 and a.tipo != 'medianera' and st.antepecho in ('pilares', 'ladrillo'):
        m2, c2, k = (mat, tin, 0.135) if st.antepecho == 'pilares' else ('alb_ladrillo', (0.80, 0.52, 0.42, 1), 0.125)
        n = max(1, int(W / 2.0 + 0.4))
        for i_ in range(n + 1):
            u = min(max(W * i_ / n, k + 0.01), W - k - 0.01)
            z.caja(B, m2, fr, u - k, u + k, y1, y0 + 0.97, -g / 2 - k, -g / 2 + k, c2, 'frlk', celda=celda)
            z.caja(B, 'paint', fr, u - k - 0.02, u + k + 0.02, y0 + 0.97, y0 + 1.01, -g / 2 - k - 0.02, -g / 2 + k + 0.02, (0.52, 0.50, 0.46, 1) if m2 == 'alb_ladrillo' else (0.66, 0.65, 0.62, 1),
                   'frlktb', celda=celda)
        z.baranda_azotea(B, fr, 0.1, W - 0.1, y1 + e, y0 + 0.92, -g / 2, st.hierro, celda, _paso(f))
    elif h < 0.62 and W > 0.9 and a.tipo != 'medianera':
        q = (max(0.06, u0 * 0.5), W - max(0.06, fuera[1] * 0.5))
        if h > 0.4:                                                            # dos tubos sobre el pretil
            for v in (y0 + 0.72, y0 + 0.98):
                z.tubo(B, 'iron', [fr.p(q[0], v, -g / 2), fr.p(q[1], v, -g / 2)], 0.018, 4, st.hierro, celda=celda)
            n = max(1, int(W / 1.8 + 0.5))
            for i_ in range(n + 1):
                u = q[0] + (q[1] - q[0]) * i_ / n
                z.tubo(B, 'iron', [fr.p(u, y1, -g / 2), fr.p(u, y0 + 0.98, -g / 2)], 0.018, 4, st.hierro, celda=celda)
        else:
            z.baranda_azotea(B, fr, *q, y1 + e, y0 + 1.0, -g / 2, st.hierro, celda, _paso(f))


def _paso(f):
    """separación de los barrotes de la azotea: los cercanos, con sus tres caras; los de lejos, más claros y planos"""
    return 0.45 if f is None or f.vis > 16 else 0.188 if f.vis < 5 else 0.2


def _cierre_medido(B, fr, W, y1, w, k, mat, tin, st, celda, f):
    """Pilares y barandal de una azotea tal como salen en las fotos (cp.cierre_azotea)."""
    pil, mp, hasta, tramos, tipo, color, alto, _ = k
    color = color or st.hierro
    P = []
    for u, a in pil:
        u0, u1 = max(0.0, u - a / 2), min(W, u + a / 2)
        if u0 <= 0.0:
            u1 = max(u1, min(a, W))
        if u1 >= W:
            u0 = min(u0, max(0.0, W - a))
        P.append((u0, u1))
        m2, c2, g = ('alb_ladrillo', (0.80, 0.52, 0.42, 1), 0.17) if mp == 'ladrillo' else (mat, tin, 0.11 if a > 0.5 else 0.19)
        z.caja(B, m2, fr, u0, u1, y1 - 0.02, hasta, w - g, w + min(g, 0.10), c2, 'frlk', celda=celda)
        z.caja(B, 'paint', fr, u0 - 0.025, u1 + 0.025, hasta, hasta + 0.045, w - g - 0.025, w + min(g, 0.10) + 0.025, (0.62, 0.60, 0.55, 1), 'frlktb', celda=celda)
    if tramos is None:
        x, tramos = 0.05, []
        for u0, u1 in sorted(P) + [(W - 0.05, W)]:
            if u0 - x > 0.25:
                tramos.append((x, u0))
            x = max(x, u1)
    for u0, u1 in tramos:
        u0, u1 = max(0.04, float(u0)), min(W - 0.04, float(u1))
        if u1 - u0 > 0.2 and alto - y1 > 0.15:
            z.baranda_real(B, fr, u0, u1, y1, alto, w, tipo, color, celda)


# ------------------------------------------------------------------------------------------------ añadidos
def _bajo_alero(f, u):
    """Cota más alta por la que puede ir un cable: por debajo de la moldura del alero."""
    return f.tope_en(u) - {'cornisa': 0.56, 'dientes': 0.40, 'dientes_vistos': 0.40, 'rasilla': 0.32, 'losa': 0.20}.get(f.corona, 0.15)


def _ruta(f, ini, fin, r):
    """Recorrido del mazo por la fachada: el camino más corto de un extremo a otro sin pisar huecos, balcones ni tejadillos (programación dinámica sobre una malla)."""
    W = f.W
    nu = max(2, int(W / 0.22))
    U = np.linspace(0.0, W, nu + 1)
    ini, fin = min(ini, _bajo_alero(f, 0.0)), min(fin, _bajo_alero(f, W))
    lo = max(f.suelo_en(0.0), f.suelo_en(W)) + 1.9
    hi = min(_bajo_alero(f, q[0]) for q in f.tope)
    lo = min(lo, ini, fin, hi - 0.4)
    V = np.arange(lo, max(hi, ini, fin) + 0.05, 0.07)
    if len(V) < 2:
        return [(0.0, ini), (W, fin)]
    meta = ini + (fin - ini) * U / W
    C = 0.10 * np.abs(V[None] - meta[:, None])
    for h in f.huecos:
        m = 0.13
        caj = [(h.u0 - m, h.u1 + m, h.v0 - 0.14, h.v1 + 0.10)]
        if h.tipo == 'balcon' and h.d.get('baranda') != 'antepecho':
            l0, l1 = h.d['losa']['u'] if h.d.get('losa') else (h.u0 - 0.36, h.u1 + 0.36)
            caj.append((l0 - 0.06, l1 + 0.06, h.v0 - 0.22, h.v0 + 1.02))
        if h.tipo == 'puerta' and h.d.get('tejadillo'):
            caj.append((h.u0 - 0.28, h.u1 + 0.28, h.v1 - 0.5, h.v1 + 0.62))
        for u0, u1, v0, v1 in caj:
            C += 6.0 * ((U[:, None] > u0) & (U[:, None] < u1) & (V[None] > v0) & (V[None] < v1))
    for e in f.extras:
        if e.tipo == 'placa':
            C += 6.0 * ((np.abs(U - e.u) < 0.40)[:, None] & (np.abs(V[None] - e.v) < 0.27))
    dv = np.abs(V[None] - V[:, None])
    paso = dv + 0.9 * dv * dv / (W / nu)
    J, atras = 40.0 * np.abs(V - ini), []
    for k in range(1, nu + 1):
        S = J[:, None] + paso
        atras.append(S.argmin(0))
        J = S.min(0) + C[k]
    k = int((J + 40.0 * np.abs(V - fin)).argmin())
    ruta = [k]
    for a in reversed(atras):
        k = int(a[k])
        ruta.append(k)
    q = [(float(u), float(V[k])) for u, k in zip(U, ruta[::-1])]
    q[0], q[-1] = (0.0, ini), (W, fin)
    q = cp.simplifica(q, 0.075)
    return q                                                              # los codos los redondea la pieza (casas_piezas.curva)


def _mazo_kit(B, fr, lin, r):
    """Tramos rectos del mazo con las piezas trenzadas del kit (cable_bundle_2m; la de 4 m sobra: otra pieza distinta son más dibujos) y lo que queda entre ellas, para la pieza propia."""
    yaw, U, sueltos = math.atan2(fr.W[0], fr.W[2]), np.array(fr.U), []
    q = [np.array(k) for k in lin]
    codo = 0.0
    act = [q[0]]
    for i, (a, c) in enumerate(zip(q, q[1:])):
        L = float(np.hypot(*(c - a)))
        n2 = int((L - 0.10) / 2.0)
        if n2 <= 0:
            act.append(c)
            continue
        e = (c - a) / L
        s = (L - 2.0 * n2) / 2
        s = max(0.0, s)
        p0 = a + e * (s + codo)
        act.append(p0 + e * 0.03)
        if np.hypot(*(act[-1] - act[0])) > 0.02:
            sueltos.append(act)
        for g, pid in [(2.0, 'cable_bundle_2m_01')] * n2:
            # +X local = U: `up` se inclina con la pendiente del tramo
            B.kitprop(pid, fr.p(p0[0], p0[1], 0.0), yaw, 1.0, nocol=True, up=[round(float(k), 4) for k in (e[0] * np.array((0.0, 1.0, 0.0)) - e[1] * U)])
            p0 = p0 + e * g
        act = [p0 - e * 0.03, c]
    if np.hypot(*(act[-1] - act[0])) > 0.02:
        sueltos.append(act)
    return sueltos


def _mazo(B, casa, f, fr, lin, r, celda, n, kit=False):
    cerca = min(v - f.suelo_en(u) for u, v in lin) < 3.7 and f.detalle > 1
    neg = b.azar('mazo negro', str(f.arista.calle or casa.parte.id)).random() <= 0.45      # por calles: si no, cambiaba de negro a blanco en cada medianera
    muro = (f.muro or casa.estilo.muro)[1]
    if kit and neg:
        for q in _mazo_kit(B, fr, lin, r):
            z.cables(B, fr, [tuple(k) for k in q], celda, r, 1, muro, True, True)
        return
    z.cables(B, fr, lin, celda, r, n, muro, cerca, neg)


def _extra(B, ctx, casa, f, fr, e, ops, r, celda):
    t, u, v, d = e.tipo, e.u, e.v, e.d
    yaw = math.atan2(fr.W[0], fr.W[2])
    if t == 'contador':
        if d.get('kit'):
            B.kitprop('meter_box_01', fr.p(u, v + 0.26, 0.004), yaw, 1.0, nocol=True)
        else:
            z.contador(B, fr, u, v, celda, r)
    elif t == 'caja':
        w, h, g = float(d.get('ancho') or 0.5), float(d.get('alto') or 0.62), float(d.get('fondo') or 0.05)
        z.armario(B, fr, u, v if d.get('ancho') and d.get('alto') else v + 0.31, w, h, g, (0.54, 0.535, 0.50, 1), celda, r, 2 if w > 0.75 else 1)
    elif t == 'agua':
        z.tapa_agua(B, fr, u, v, celda)
    elif t == 'timbre':
        z.timbre(B, fr, u, v, celda, r)
    elif t == 'buzon':
        if d.get('kit'):
            B.kitprop('mailbox_wall_01', fr.p(u, v + 0.17, 0.003), yaw, 1.0, nocol=True)
        else:
            z.buzon(B, fr, u, v, celda, r, cp._tinte(d, 'color', None, None))
    elif t == 'portal':
        numero = str(d.get('numero') or d.get('texto') or '')
        if not any(q.isdigit() for q in numero):                 # «S-N»: sin azulejo
            return
        z.placa_portal(B, fr, u, v, celda)
        ROTULOS.append(dict(tipo='numero', texto=numero, marco=fr, u=u, v=v, w=0.0115, ancho=0.126, alto=0.166))
    elif t == 'placa':
        z.placa_calle(B, fr, u, v, celda)
        ROTULOS.append(dict(tipo='calle', texto=d.get('texto') or f.arista.calle, marco=fr, u=u, v=v, w=0.0185, ancho=0.5, alto=0.3))
    elif t == 'bajante':
        y1 = f.tope_en(u) - (0.12 if casa.techo.tipo == 'teja' else 0.6)
        z.bajante(B, fr, u, f.suelo_en(u), y1, d.get('color') if isinstance(d.get('color'), tuple) else cp._hexa(d['color']) if str(d.get('color')).startswith('#') else (0.60, 0.60, 0.58, 1), celda,
                  cerca=f.detalle > 1)
    elif t == 'gargola':
        z.gargola(B, fr, u, v, celda, r)
    elif t == 'cables':
        lin = _ruta(f, d.get('ini', v), d.get('fin', v), r)
        if len(lin) > 1:
            for lado, k in (('sube_ini', 0), ('sube_fin', -1)):
                q = 0.07 if k == 0 else f.W - 0.07
                if d.get(lado) and not any(h.u0 - 0.1 < q < h.u1 + 0.1 and h.v1 > lin[k][1] for h in f.huecos) and f.tope_en(q) - lin[k][1] > .5:
                    z.cables(B, fr, [(q, lin[k][1]), (q, f.tope_en(q) - 0.03)], celda, b.azar('sube', casa.parte.id, f.i, k), 1, casa.estilo.muro[1], negro=True)
            _mazo(B, casa, f, fr, lin, r, celda, d.get('n'), bool(d.get('kit')))
            if f.detalle > 1:
                for lado, k in (('muere_ini', 0), ('muere_fin', -1)):
                    if d.get(lado):
                        z.caja_empalme(B, fr, 0.075 if k == 0 else f.W - 0.075, lin[k][1], celda)
    elif t == 'cables_altos':                                             # segundo mazo, más fino y sin unir con el de la casa de al lado
        lin = _ruta(f, d.get('ini', v), d.get('fin', v), r)
        if len(lin) > 1:
            z.cables(B, fr, lin, celda, r, 1, casa.estilo.muro[1], negro=True)
            if f.detalle > 1:
                for k in (0, -1):
                    z.caja_empalme(B, fr, min(max(lin[k][0], 0.075), f.W - 0.075), lin[k][1], celda)
    elif t == 'dintel_madera':
        w, h = float(d.get('ancho') or 1.4) / 2, float(d.get('alto') or 0.18) / 2
        z.caja(B, 'alb_madera', fr, u - w, u + w, v - h, v + h, 0.0, 0.035, cp.pal('madera_tablon_viejo', '#4b3929', 'alb_madera'), 'frltb', celda=celda)
    elif t == 'aire':
        B.kitprop('ac_unit_01', fr.p(u, v, 0.0), yaw, 1.0)
        z.canaleta_aire(B, fr, u, v, f.suelo_en(u), celda, r, f.W, ops)
    elif t == 'farol':                                                    # el brazo nace abajo y el farol queda por encima de la placa: la luz, a la altura medida
        B.kitprop('wall_lantern_forja_01', fr.p(u, max(v - 0.75, f.suelo_en(u) + 2.7), 0.0), yaw, 1.0)
    elif t == 'foco':                                                     # proyector pequeño sobre su brazo
        z.caja(B, 'iron', fr, u - 0.02, u + 0.02, v - 0.03, v + 0.03, 0.0, 0.10, (0.05, 0.05, 0.05, 1), 'lrtb', celda=celda)
        z.bloque(B, 'iron', fr, u - 0.10, u + 0.10, v - 0.09, v + 0.06, 0.08, 0.15, (0.05, 0.05, 0.05, 1), celda, 0.012, 'frltb')
        z.caja(B, 'paint', fr, u - 0.08, u + 0.08, v - 0.07, v + 0.04, 0.10, 0.152, (0.55, 0.57, 0.58, 0.2), 'f', celda=celda)
    elif t == 'mechinal':                                                 # hueco de andamio sin tapar
        z.caja(B, 'paint', fr, u - 0.06, u + 0.06, v - 0.06, v + 0.06, 0.0, 0.003, (0.03, 0.028, 0.025, 1), 'f', celda=celda)
    elif t == 'azulejo':
        a = float(d.get('ancho') or 0.20) / 2
        z.caja(B, 'plastic', fr, u - a, u + a, v - a, v + a, 0.0, 0.009, (0.62, 0.60, 0.52, 1), 'frltb', celda=celda)
        z.aro(B, 'plastic', fr, u - a + 0.012, u + a - 0.012, v - a + 0.012, v + a - 0.012, 0.012, 0.0095, (0.08, 0.16, 0.34, 1), celda)
        z.caja(B, 'plastic', fr, u - a * 0.42, u + a * 0.42, v - a * 0.42, v + a * 0.42, 0.0, 0.0095, (0.10, 0.22, 0.42, 1), 'f', celda=celda)
    elif t == 'rejilla':
        a, h = float(d.get('ancho') or 0.24) / 2, float(d.get('alto') or 0.17) / 2
        z.caja(B, 'paint', fr, u - a, u + a, v - h, v + h, 0.0, 0.004, (0.05, 0.05, 0.05, 1), 'f', celda=celda)
        z.aro(B, 'paint', fr, u - a - 0.015, u + a + 0.015, v - h - 0.015, v + h + 0.015, 0.02, 0.012, (0.52, 0.51, 0.48, 1), celda, canto=0.012)
        n_ = max(3, int(h / 0.018))
        for i in range(n_):
            y = v - h + 2 * h * (i + 0.5) / n_
            z.quads(B, 'paint', [[fr.p(u - a, y - 0.008, 0.012), fr.p(u + a, y - 0.008, 0.012), fr.p(u + a, y + 0.006, 0.004), fr.p(u - a, y + 0.006, 0.004)]], None, np.array(fr.W) + np.array(fr.V), (0.50, 0.49, 0.46, 1), celda=celda)
    elif t == 'enredadera':
        _trepa(B, fr, f, u, v + float(d.get('alto') or 2.0) / 2, float(d.get('ancho') or 2.4), 'grapevine_wall_02')
    elif t in ('parche_ladrillo', 'parche_cemento'):
        a, h = float(d.get('ancho') or 1.2) / 2, float(d.get('alto') or 1.0) / 2
        lad = t == 'parche_ladrillo'
        q = [o for o in ops if o.u0 > u - a + 0.02 and o.u1 < u + a - 0.02 and o.v0 > v - h and o.v1 < v + h]
        if min(f.W - 0.03, u + a) - max(0.03, u - a) > max(0.3, min(0.7, 0.84 * h)) and not any(o.u1 > u - a and o.u0 < u + a and o.v1 > v - h and o.v0 < v + h and o not in q for o in ops):
            z.mancha(B, fr, max(0.03, u - a), min(f.W - 0.03, u + a), max(v - h, f.suelo_en(u) - 0.05), v + h, 'alb_ladrillo' if lad else 'alb_cal', (1.0, 0.78, 0.66, 1) if lad else ENFOSCADO, celda, r, ondas=(1, 1, 1, 1), huecos=q)
    elif t == 'peldano':
        a, y = float(d.get('ancho') or 1.2) / 2, v
        if y - f.suelo_en(u) < 0.42:
            z.quads(B, 'alb_cemento', [[fr.p(u - a, y, 0.0), fr.p(u + a, y, 0.0), fr.p(u + a, y, 0.34), fr.p(u - a, y, 0.34)]], None, (0, 1, 0), (0.95, 0.93, 0.88, 1), 'lm', celda=celda)
            z.caja(B, 'concrete', fr, u - a, u + a, f.suelo_en(u) - 0.3, y - 0.001, 0.0, 0.34, (0.80, 0.82, 1.0, 1), 'frl', celda=celda)
    elif t == 'indalo':                                                   # la figura de la tierra, en pletina negra
        h, k_ = float(d.get('alto') or 0.55), dict(w=0.012, color=(0.03, 0.03, 0.03, 1), celda=celda)
        ln = lambda *q, g=0.026: z._barra(B, fr, u + q[0] * h, v + q[1] * h, u + q[2] * h, v + q[3] * h, 0.012, g, (0.03, 0.03, 0.03, 1), celda)  # noqa: E731
        ln(0, -0.10, 0, 0.36)
        ln(0, -0.10, -0.17, -0.5)
        ln(0, -0.10, 0.17, -0.5)
        ln(-0.27, 0.16, 0.27, 0.16)
        ln(-0.27, 0.16, -0.27, 0.30)
        ln(0.27, 0.16, 0.27, 0.30)
        z.cinta_plana(B, fr, [(u + 0.27 * h * math.cos(i * math.pi / 10), v + (0.30 + 0.20 * math.sin(i * math.pi / 10)) * h) for i in range(11)], 0.024, k_['w'], k_['color'], celda)
    elif t == 'relieve':
        pass
    elif t == 'antena':
        B.kitprop('satellite_dish_01', fr.p(u, v, 0.0), math.atan2(fr.W[0], fr.W[2]), 1.0)
    elif t == 'maceta':
        B.kitprop('pot_geraniums_wall_01', fr.p(u, v, 0.0), math.atan2(fr.W[0], fr.W[2]), 1.0)
    elif t == 'toldo':
        w = float(d.get('ancho') or 1.6)
        c, x0, x1 = d['color'] if isinstance(d.get('color'), tuple) else (0.05, 0.13, 0.08, 1), u - w / 2, u + w / 2
        P = [[fr.p(x0, v - 0.45, 0.85), fr.p(x1, v - 0.45, 0.85), fr.p(x1, v, 0.03), fr.p(x0, v, 0.03)], [fr.p(x0, v - 0.66, 0.855), fr.p(x1, v - 0.66, 0.855), fr.p(x1, v - 0.45, 0.85), fr.p(x0, v - 0.45, 0.85)]]
        n_ = max(2, int(w / 0.3))                                         # lona y faldón, por las dos caras, con el borde del faldón en ondas
        P[1:] = [[fr.p(x0 + w * i / n_, v - 0.62, 0.86), fr.p(x0 + w * (i + 1) / n_, v - 0.62, 0.86), fr.p(x0 + w * (i + 1) / n_, v - 0.45, 0.85), fr.p(x0 + w * i / n_, v - 0.45, 0.85)] for i in range(n_)]
        P += [[fr.p(x0 + w * i / n_, v - 0.62, 0.86), fr.p(x0 + w * (i + 0.3) / n_, v - 0.68, 0.86), fr.p(x0 + w * (i + 0.7) / n_, v - 0.68, 0.86), fr.p(x0 + w * (i + 1) / n_, v - 0.62, 0.86)] for i in range(n_)]
        arr, fre = np.array((0, 1.0, 0)) + 0.5 * np.array(fr.W), np.array(fr.W)
        H = [arr] + [fre] * (2 * n_)
        z.quads(B, 'paint', P + P, None, H + [-h for h in H], (*c[:3], 1), 'vc', celda=celda)
        for x in (x0 + 0.02, x1 - 0.02):                                  # brazos
            z.tubo(B, 'iron', [fr.p(x, v - 0.85, 0.02), fr.p(x, v - 0.47, 0.83)], 0.011, 4, celda=celda)


def _medianeras(B, casa, vec, T, reservada, celda):
    """Lo que asoma del muro por encima del tejado o la terraza del vecino, con su remate."""
    p, st, t = casa.parte, casa.estilo, casa.techo
    for i, a in enumerate(p.aristas):
        if a.tipo != 'medianera' or a.largo < 0.05 or (p.id, i) in cp.SOBRE:
            continue
        v = T.get(a.vecino)
        r = b.azar('medianera', p.id, i)
        fr, W = b.marco(a.a, a.b, 0.0)
        n = max(2, min(40, int(W / 0.3) + 1))
        us = [W * k / n for k in range(n + 1)]
        P = [a.punto(W - u) for u in us]
        X, Z = np.array([q[0] for q in P]), np.array([q[1] for q in P])
        mio = t.h(X, Z) + (t.pretil.get(i, 0.0) if t.tipo == 'azotea' else 0.0)
        mio = np.broadcast_to(mio, X.shape)
        if v is None:
            suyo = np.full(X.shape, p.suelo_min - 0.3)
        else:
            suyo = np.broadcast_to(v.h(X, Z), X.shape) - 0.15
            if reservada(a.vecino):
                suyo = suyo - 1.5
        libre = mio - suyo - 0.15
        k = 0
        while k < n:
            if max(libre[k], libre[k + 1]) <= 0.03:
                k += 1
                continue
            m = k
            while m < n and max(libre[m], libre[m + 1]) > 0.03:
                m += 1
            bajo = cp.simplifica([(us[q], float(min(suyo[q], mio[q] - 0.01))) for q in range(k, m + 1)], 0.03)
            alto = cp.simplifica([(us[q], float(mio[q])) for q in range(k, m + 1)], 0.02)
            alto_m = float(np.max(libre[k:m + 1]))
            mat, tin = st.medianera if not a.interna and alto_m > 0.9 else st.muro
            hs = _ventanucos(casa, us[k], us[m], bajo, alto, r) if alto_m > 2.3 else ()
            for o in hs:
                z.derrame(B, mat, fr, o, 0.22, tin, celda)
                z.carpinteria(B, fr, o, 0.22, st.carp, o.p['persiana'], st.persiana, r, celda, 1 if o.w < 0.7 else 2, r.choice(cp.VISILLOS), simple=True)
                z.alfeizar(B, fr, o, celda, st.alfeizar, 0.17, 'ft')
            _pano(B, mat, tin, fr, bajo, alto, hs, 'lm' if alto_m * (us[m] - us[k]) > 1.0 else 'vc', celda)
            if alto_m > 0.25:
                pts, tris = b.triangula([bajo + cp.simplifica(alto, 0.15)[::-1]])
                b.col_tris(B, [fr.p(*q) for q in pts], tris, 'plaster')
            if t.tipo != 'azotea' and alto_m > 0.06:
                for (u0, v0), (u1, v1) in zip(alto, alto[1:]):
                    z.media_cana(B, fr.p(u0, v0 + 0.005, 0.0), fr.p(u1, v1 + 0.005, 0.0), (0, 1, 0), r, celda, 0.09, st.blanco, st.teja[1], 2, 2.0)
            if alto_m > 1.2 and not a.interna and us[m] - us[k] > 1.5:
                # la mancha: humedad donde el tejado del vecino vierte contra el muro y churretes desde la coronación
                U, N = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2])
                for _ in range(int((us[m] - us[k]) * 0.6) + 1):
                    u = r.uniform(us[k] + 0.2, us[m] - 0.2)
                    B.wear.append(dict(t='drip', p=fr.p(u, float(np.interp(u, *zip(*alto))) - 0.05, 0.0), U=U, W=N, w=r.uniform(0.4, 1.4), L=r.uniform(0.7, 2.4), k=r.uniform(0.35, 0.8), s=r.randrange(1 << 20)))
                    u = r.uniform(us[k] + 0.2, us[m] - 0.2)
                    B.wear.append(dict(t='dspot', p=fr.p(u, float(np.interp(u, *zip(*bajo))) + 0.15, 0.0), U=U, W=N, w=r.uniform(0.5, 1.5), h=r.uniform(0.4, 1.0), k=r.uniform(0.4, 0.8), s=r.randrange(1 << 20)))
            k = m
        if t.tipo == 'azotea':
            _antepecho(B, casa, i, a, vec, st, *st.muro, r, celda)


def _ventanucos(casa, u0, u1, bajo, alto, r):
    """Huecos pequeños en lo que asoma sobre el vecino: el casco visto desde la carretera (L2-004) no tiene medianeras del todo ciegas."""
    out = []
    n = int((u1 - u0) / 2.3)
    if n < 1 or r.random() < 0.12:
        return out
    en = lambda q, u: float(np.interp(u, *zip(*q)))  # noqa: E731
    for y in casa.niveles:
        for i in range(n):
            if r.random() < 0.28:
                continue
            w, h = r.choice([(0.55, 0.6), (0.7, 0.9), (0.9, 1.1), (0.9, 1.15)])
            u = u0 + (u1 - u0) * (i + 0.5) / n + r.uniform(-0.4, 0.4)
            v = y + 1.0
            if u - w / 2 < u0 + 0.3 or u + w / 2 > u1 - 0.3 or v < max(en(bajo, u - w / 2), en(bajo, u + w / 2)) + 0.5 or v + h > min(en(alto, u - w / 2), en(alto, u + w / 2)) - 0.35:
                continue
            out.append(b.Op('window', u - w / 2, v, u + w / 2, v + h, persiana=r.choice([0.0, 0.0, 0.35, 0.7, 1.0])))
    return out


def _encima(B, ctx, casa, celda):
    """Chimeneas, depósitos, antenas, placas solares y tendederos."""
    p, t, st = casa.parte, casa.techo, casa.estilo
    r = b.azar('encima', p.id)
    if p.area < 16 or p.techo.get('cubierta') == 'patio':
        return
    A = np.array(p.anillos[0])
    c = A.mean(0)

    def sitio(m=0.9):
        for _ in range(25):
            q = (r.uniform(A[:, 0].min(), A[:, 0].max()), r.uniform(A[:, 1].min(), A[:, 1].max()))
            if not bool(b.dentro_anillos(p.anillos, *q)):
                continue
            if min(_dist(q, e.a, e.b) for e in p.aristas) > m:
                return q
        return None
    if t.tipo != 'azotea':
        if r.random() < 0.42:
            q = sitio(0.5)
            if q:
                ct.chimenea(B, q[0], t.en(q), q[1], st, r, celda)
        if r.random() < 0.16:
            q = sitio(0.8)
            if q:
                B.kitprop('tv_antenna_01', (q[0], t.en(q) - 0.25, q[1]), r.uniform(0, 6.28), r.uniform(0.85, 1.0))
        return
    y = p.alero
    usados = [c * 0 + 1e6]
    for pid, prob, m in (('water_tank_roof_01', 0.24, 1.1), ('solar_heater_01', 0.13, 1.5), ('tv_antenna_01', 0.28, 0.7)):
        if r.random() < prob:
            q = sitio(m)
            if q and all(math.dist(q, w) > 2.2 for w in usados):
                usados.append(np.array(q))
                B.kitprop(pid, (q[0], y, q[1]), 0.0 if pid == 'solar_heater_01' else r.uniform(0, 6.28), 1.0)
    if r.random() < 0.25:
        q = sitio(0.5)
        if q and all(math.dist(q, w) > 1.6 for w in usados):
            ct.chimenea(B, q[0], y, q[1], st, r, celda)
    if r.random() < 0.10 and p.area > 25:                                   # tendedero: dos postes y dos cuerdas (foto 028)
        q = sitio(1.6)
        if q:
            g = r.uniform(0, 3.14)
            e = np.array((math.cos(g), math.sin(g))) * 1.4
            pt = [(q[0] - e[0], q[1] - e[1]), (q[0] + e[0], q[1] + e[1])]
            for x, w in pt:
                z.tubo(B, 'paint', [(x, y, w), (x, y + 1.9, w)], 0.02, 5, (0.35, 0.36, 0.37, 1), celda=celda)
            for h in (1.86, 1.6):
                z.cable_aereo(B, (pt[0][0], y + h, pt[0][1]), (pt[1][0], y + h, pt[1][1]), 0.05, 0.004, celda, (0.4, 0.4, 0.4, 1), 3)


def _dist(q, a, c):
    d = (c[0] - a[0], c[1] - a[1])
    t = max(0.0, min(1.0, ((q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1]) / max(1e-9, d[0] ** 2 + d[1] ** 2)))
    return math.hypot(q[0] - a[0] - d[0] * t, q[1] - a[1] - d[1] * t)


# ------------------------------------------------------------------------------------------------ de calle a calle
def _faroles_y_cables(B, ctx, casas, dentro):
    """Farol clásico cada 16-20 m, alternando de acera; placas en las bocacalles; cables de lado a lado."""
    enf = cp.Enfrente(ctx.datos)
    F = [(c, f) for c in casas.values() for f in c.fachadas if f.detalle > 1 and f.W > 1.6]
    puestos = [(c.parte.id, f, e.u) for c, f in F for e in f.extras if e.tipo == 'farol']
    pos = [np.array(f.arista.punto(f.W - u)) for _, f, u in puestos]
    orden = sorted(F, key=lambda q: (str(q[1].arista.calle), b.azar('farol', q[0].parte.id, q[1].i).random()))
    for c, f in orden:
        if f.real or f.arista.calle is None:
            continue
        r = b.azar('farol2', c.parte.id, f.i)
        for u in ([0.45, f.W - 0.45] if r.random() < 0.5 else [f.W - 0.45, 0.45]) + [f.W / 2]:
            x = np.array(f.arista.punto(f.W - u))
            if any(math.dist(x, q) < 16.5 for q in pos):
                continue
            v = f.suelo_en(u) + r.uniform(3.7, 4.2)
            if v + 0.9 > f.tope_en(u) or any(h.u0 - 0.35 < u < h.u1 + 0.35 and h.v0 - 0.7 < v < h.v1 + 0.5 for h in f.huecos):
                continue
            f.extras.append(cp.Extra('farol', u, v, {}))
            pos.append(x)
            break
    # placas de calle: la primera fachada de cada punta de la calle
    hechas = {(f.arista.calle, i) for _, f in F for i, e in enumerate(f.extras) if e.tipo == 'placa'}
    for calle in sorted({f.arista.calle for _, f in F if f.arista.calle}):
        if any(k[0] == calle for k in hechas):
            continue
        g = [(c, f) for c, f in F if f.arista.calle == calle and f.W > 2.0 and not f.real]
        if len(g) < 2:
            continue
        M = np.array([f.arista.punto(f.W / 2) for _, f in g])
        d = M - M.mean(0)
        w = np.linalg.svd(d, full_matrices=False)[2][0]
        s = d @ w
        for k in {int(np.argmin(s)), int(np.argmax(s))}:
            c, f = g[k]
            for u in (0.55, f.W - 0.55):
                v = f.suelo_en(u) + 2.75
                if v + 0.3 < f.tope_en(u) and not any(h.u0 - 0.33 < u < h.u1 + 0.33 and h.v0 - 0.4 < v < h.v1 + 0.4 for h in f.huecos):
                    f.extras.append(cp.Extra('placa', u, v, {}))
                    break
    # cables que cruzan
    n = 0
    hechos = []
    pared = {id(f.arista): f for c in casas.values() for f in c.fachadas}

    def fuera_de_huecos(f, u, v):
        """la altura más cercana a v en la que el gancho cae en pared y no en una ventana o un balcón"""
        tapa = [(h.v0 - 0.15, h.v1 + 0.2) for h in f.huecos if h.u0 - 0.2 < u < h.u1 + 0.2] + [(h.v0 - 0.3, h.v0 + 1.05) for h in f.huecos if h.tipo == 'balcon' and h.u0 - 0.5 < u < h.u1 + 0.5]
        tapa += [(h.v0 - 0.3, float(h.d['jaula']['hasta_y']) + 0.25) for h in f.huecos if isinstance(h.d.get('jaula'), dict) and h.d['jaula'].get('hasta_y') and h.u0 - 0.9 < u < h.u1 + 0.9]   # sin atravesar los barrotes
        c = [v] + [q + s for a, d in tapa for q, s in ((a, -0.02), (d, 0.02))]
        c = [q for q in c if not any(a < q < d for a, d in tapa) and f.suelo_en(u) + 3.3 < q < f.tope_en(u) - 0.25]
        return min(c, key=lambda q: abs(q - v)) if c else None

    for c, f in orden:
        if not dentro(c.parte):
            continue
        r = b.azar('cruza', c.parte.id, f.i)
        if n >= 70 or f.frente > 11 or f.frente < 2.0 or r.random() > 0.5:
            continue
        u = r.choice((0.2, f.W - 0.2, r.uniform(0.3, f.W - 0.3)))
        A = f.arista.punto(f.W - u, 0.03)
        if any(math.dist(A, q) < 6.0 for q in hechos):
            continue
        g = r.uniform(-0.6, 0.6)
        nx, nz = f.arista.normal
        nx, nz = nx * math.cos(g) - nz * math.sin(g), nx * math.sin(g) + nz * math.cos(g)
        d, o = enf(A[0], A[1], nx, nz)
        if o is None or d < 2.0 or d > 12:
            continue
        C = (A[0] + nx * (d + 0.01), A[1] + nz * (d + 0.01))
        va = min(f.tope_en(u) - 0.35, f.suelo_en(u) + r.uniform(4.0, 5.6))
        mazo = next((e.v for e in f.extras if e.tipo == 'cables'), None)
        if mazo and mazo - f.suelo_en(u) > 3.3:
            va = mazo - 0.02
        P = ctx.datos.parte(o.parte)
        vb = min(P.alero - 0.35, float(np.mean([q[1] for q in o.suelo])) + r.uniform(4.0, 5.6))
        va = fuera_de_huecos(f, u, va)
        g = pared.get(id(o))
        if g is not None:
            uo = g.W - math.dist(C, o.a)
            vb = fuera_de_huecos(g, uo, vb)
        if va is None or vb is None or min(va, vb) - f.suelo_en(u) < 3.3:
            continue
        cel = geo.cell_of((A[0] + C[0]) / 2, (A[1] + C[1]) / 2)
        for p, y, m in ((A, va, f.arista.normal), (C, vb, o.normal)):
            q = 0.03 if p is A else 0.0
            z.caja_empalme(B, geo.Frame((p[0] - m[0] * q, y - 0.03, p[1] - m[1] * q), (m[1], 0.0, -m[0]), (0, 1, 0), (m[0], 0.0, m[1])), 0.0, 0.0, cel)
        for k in range(r.choice([1, 1, 2])):
            z.cable_aereo(B, (A[0] - f.arista.normal[0] * 0.04, va - 0.05 * k, A[1] - f.arista.normal[1] * 0.04), (C[0], vb - 0.09 * k, C[1]), d * r.uniform(0.02, 0.05), 0.011 if k == 0 else 0.007, cel, seg=3)
        hechos.append(A)
        n += 1
    return n


def _sin_gemelas(casas):
    """Dos bajantes pegadas en la raya de dos casas: se queda una."""
    vistas = []
    for c in casas.values():
        for f in c.fachadas:
            for e in [e for e in f.extras if e.tipo == 'bajante']:
                q = f.arista.punto(f.W - e.u)
                if any(math.dist(q, w) < 1.1 for w in vistas):
                    f.extras.remove(e)
                else:
                    vistas.append(q)


def _une_cables(casas):
    """El mazo pasa de una casa a la siguiente: en la raya entre las dos va a media altura entre ambas, así baja con la calle sin escalones."""
    en = {}
    F = [(f, e) for c in casas.values() for f in c.fachadas for e in f.extras if e.tipo == 'cables']
    k = lambda q: (round(q[0], 1), round(q[1], 1))  # noqa: E731
    for f, e in F:
        en.setdefault(k(f.arista.b), (f, e))
    for f, e in F:
        o = en.get(k(f.arista.a))
        if o and o[0] is not f:
            g, x = o
            m = (e.v + x.v) / 2
            m = min(max(m, f.suelo_en(f.W) + 2.2, g.suelo_en(0.0) + 2.2), _bajo_alero(f, f.W), _bajo_alero(g, 0.0))
            e.d['fin'] = x.d['ini'] = m
    # si la pared sigue recta en otra casa sin cables, el mazo quedaba cortado en seco: ahí sube pegado a la raya hasta el alero
    todas = [f for c in casas.values() for f in c.fachadas if f.vis < 60]
    con = {id(f) for f, e in F}
    for f, e in F:
        for lado, p in (('sube_fin', f.arista.a), ('sube_ini', f.arista.b)):
            for g in todas:
                if g is f or id(g) in con or np.dot(g.arista.normal, f.arista.normal) < .88:
                    continue
                if math.dist(p, g.arista.b if lado == 'sube_fin' else g.arista.a) < .12:
                    e.d[lado] = True
    ini = {k(f.arista.a) for f, e in F}
    for f, e in F:                                                        # el que no sigue ni sube muere en una caja
        e.d['muere_fin'] = not e.d.get('sube_fin') and k(f.arista.a) not in en
        e.d['muere_ini'] = not e.d.get('sube_ini') and k(f.arista.b) not in ini


def _rotulos(B):
    """Números de portal y nombres de calle con el atlas alb_rotulos, cuando exista (matlib_alb_rotulos.celda(tipo, texto) → u0, v0, u1, v1)."""
    try:
        import matlib_alb_rotulos as R
        celda = R.celda
    except (ImportError, AttributeError):
        return 0
    n = 0
    for q in ROTULOS:
        c = celda(q['tipo'], q['texto']) if q['texto'] else None
        if not c:
            continue
        fr, u, v, w, a, h = q['marco'], q['u'], q['v'], q['w'], q['ancho'] / 2, q['alto'] / 2
        z.quads(B, 'alb_rotulos', [[fr.p(u - a, v - h, w), fr.p(u + a, v - h, w), fr.p(u + a, v + h, w), fr.p(u - a, v + h, w)]],
                [[(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])]], fr.W, (1, 1, 1, 1), 'vc')
        n += 1
    return n


def _portales(casas):
    """Lo que hay junto a la puerta: timbre en la jamba libre, y qué puertas están abiertas de par en par (una de cada diez, con sitio para el zaguán)."""
    for c in casas.values():
        for f in c.fachadas:
            for i, h in enumerate(f.huecos):
                if h.tipo != 'puerta' or f.detalle < 2 or h.d.get('vis', 5.0) > CERCA or h.d.get('secundaria'):
                    continue
                r = b.azar('portal', c.parte.id, f.i, i)
                if r.random() < 0.85:
                    v = h.v0 + r.uniform(1.25, 1.42)
                    for u in ((h.u1 + 0.12, h.u0 - 0.12) if r.random() < 0.5 else (h.u0 - 0.12, h.u1 + 0.12)):
                        if 0.09 < u < f.W - 0.09 and all(abs(e.u - u) > (0.36 if e.tipo in ('caja', 'agua') else 0.24) or abs(e.v + 0.2 - v) > 0.55 for e in f.extras if e.tipo != 'cables') \
                                and all(q is h or u + 0.07 < q.u0 or u - 0.07 > q.u1 or v > q.v1 + 0.1 or v < q.v0 - 0.1 for q in f.huecos):
                            f.extras.append(cp.Extra('timbre', u, v, {}))
                            break
                if r.random() < 0.13 and not h.d.get('cortina') and not h.d.get('tablon') and h.d.get('clase') == 'madera' and h.u1 - h.u0 < 1.6 and h.v0 - f.suelo_en(h.uc) < 0.6:
                    h.d['abierta'] = True


# Rellanos, rampas, escaleras y terrazas de obra delante de la fachada (campo «delante» de fachadas_reales.json, afinado sobre las fotos). u desde b, cotas
# absolutas. losa: tramos (u0, u1, y0, y1) de la plataforma; peldanos: (u0, u1, y0, y1, n) de escalera a lo largo del muro; vuelo; piso y muro: material y
# tinte; baranda: polilíneas (u, w); tapa: qué puertas quedan servidas por ella (las demás las nivela terreno.py).
_ROJO, _HORM, _HORMO = ('alb_adoquin_rojo', (0.95, 0.88, 0.82, 1)), ('alb_cemento', (0.98, 0.96, 0.92, 1)), ('alb_cemento', (0.62, 0.60, 0.56, 1))
_MURO_CAL, _MURO_H, _MURO_HO = ('alb_cal', (0.97, 0.96, 0.93, 1)), ('concrete', (0.80, 0.82, 1.0, 1)), ('concrete', (0.55, 0.57, 0.69, 1))
_ZOC = ('alb_zocalo', cp._hexa('#66625c', cp.BASES['alb_zocalo'], 'alb_zocalo'))
_LAJA, _LAJAC = ('alb_laja', cp._hexa('#5d5e58', cp.BASES['alb_laja'], 'alb_laja')), ('alb_laja', cp._hexa('#a08a66', cp.BASES['alb_laja'], 'alb_laja'))
# el andén de 2671404 y su vecina (foto 015) lo hace fuente.anden_vera
DELANTE = [
    dict(parte='2772117WG7227S_part4', i=1, losa=[(2.4, 7.05, 11.49, 11.49)], vuelo=1.1, piso=_ROJO, muro=_ZOC, baranda=[[(2.46, 0.06), (2.46, 1.04), (5.75, 1.04)]], tapa=[(2.4, 7.2)], macetas=[(2.05, 0.35, 'aspidistra_pot_01', 1.0)]),
    dict(parte='2772117WG7227S_part3', i=1, tapa=[(-0.2, 1.3)]),            # el final de la misma plataforma
    dict(parte='2772905WG7227S_part1', i=3, losa=[(2.3, 5.2, -1.25, -1.25)], canto=0.17, macizo=3.75, curva=1.1, vuelo=1.15, peldanos=[(0.05, 2.3, -2.98, -1.25, 9)], ancho=1.0,
         piso=_ROJO, muro=_LAJAC, baranda=[[(0.10, 0.95), (2.3, 0.95), (2.3, 1.10), (4.10, 1.10), (4.62, 0.97), (4.98, 0.64), (5.14, 0.10)]], tapa=[(4.2, 5.1)]),
    dict(parte='2671406WG7227S_part2', i=2, losa=[(13.05, 14.3, 3.93, 3.93)], peldanos=[(6.95, 9.3, 1.28, 2.62, 8), (9.3, 13.05, 2.62, 3.93, 8)], vuelo=1.12, ancho=1.12, piso=_ROJO, muro=_LAJA,
         pretil=[(6.95, 2.05), (9.3, 3.45), (13.0, 4.55), (14.25, 4.55)], tapa=[(13.1, 14.3)]),
    dict(parte='2772914WG7227S_part1', i=3, losa=[(-1.0, 1.16, 8.36, 7.98)], vuelo=1.0, piso=_ROJO, muro=_MURO_CAL, tapa=[]),
    dict(parte='2772901WG7227S_part1', i=2, losa=[(-0.3, 3.31, -4.48, -4.44)], vuelo=1.15, piso=_ROJO, muro=_MURO_H, tapa=[(1.7, 2.8)],
         macetas=[(0.0, 0.45, 'pot_geraniums_01', 1.5), (0.35, 0.85, 'agave_pot_01', 1.0), (0.75, 0.30, 'pot_basil_01', 1.5)]),
    dict(parte='2772928WG7227S_part2', i=5, losa=[(4.6, 10.45, -1.98, -1.94)], vuelo=1.0, piso=_HORMO, muro=_MURO_HO, tapa=[(6.4, 7.6)]),
    dict(parte='2772927WG7227S_part2', i=1, losa=[(0.03, 4.17, -0.80, -0.80)], vuelo=0.9, piso=_HORMO, muro=_MURO_HO, tapa=[(0.3, 1.5)]),
    dict(parte='2773804WG7227S_part2', i=1, losa=[(1.4, 6.2, -9.92, -9.92)], vuelo=1.1, piso=_ROJO, muro=('alb_ladrillo', (0.80, 0.52, 0.42, 1)),
         baranda=[[(2.55, 1.04), (6.14, 1.04), (6.14, 0.06)]], tapa=[(3.9, 5.1)], macetas=[(5.65, 0.45, 'aspidistra_pot_01', 1.1)]),
]


def _delante(B, ctx, casas, dentro):
    """Dibuja las plataformas de DELANTE, con su colisión: el piso es material de suelo (colisiona solo), los costados van como paño y los pretiles también."""
    n = 0
    for k in DELANTE:
        c = casas.get(k['parte'])
        f = next((q for q in c.fachadas if q.i == k['i']), None) if c else None
        if not f or not k.get('losa') or not dentro(c.parte):
            continue
        fr, _ = b.marco(f.arista.a, f.arista.b, 0.0)
        celda, r = geo.cell_of(*c.parte.centro), b.azar('delante', c.parte.id)
        suelo = lambda u, w: float(ctx.suelo(fr.p(u, 0, w)[0], fr.p(u, 0, w)[2]))  # noqa: E731
        U, W, A = np.array(fr.U), np.array(fr.W), np.array((0.0, 1.0, 0.0))
        (mp, tp), (mm, tm), F = k['piso'], k['muro'], k['vuelo']
        G = 0.018                                                          # canto matado del borde

        def paño(q0, q1, y0, y1, hacia, hondo=None):
            """costado vertical de q0 a q1 (u, w), con la coronación de y0 a y1 y el pie enterrado"""
            L = math.dist(q0, q1)
            m = max(1, int(L / 0.9))
            o_ = (q0[0] * (q1[0] - q0[0]) + q0[1] * (q1[1] - q0[1])) / max(L, 1e-6)      # la textura sigue de un paño al de al lado
            for i in range(m):
                a, d = i / m, (i + 1) / m
                p0, p1 = [tuple(q0[j] + (q1[j] - q0[j]) * t for j in (0, 1)) for t in (a, d)]
                h0, h1 = y0 + (y1 - y0) * a, y0 + (y1 - y0) * d
                b0, b1 = (suelo(*p0) - 0.25, suelo(*p1) - 0.25) if hondo is None else (h0 - hondo, h1 - hondo)
                if h0 <= b0 and h1 <= b1:
                    continue
                P = [fr.p(p0[0], b0, p0[1]), fr.p(p1[0], b1, p1[1]), fr.p(p1[0], h1, p1[1]), fr.p(p0[0], h0, p0[1])]
                z.quads(B, mm, [P], [[(o_ + L * a, b0), (o_ + L * d, b1), (o_ + L * d, h1), (o_ + L * a, h0)]], hacia, tm, 'lm', celda=celda)
                b.col_tris(B, P, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'plaster')
        # ---- losa
        cu, mac = k.get('curva'), k.get('macizo')
        for u0, u1, y0, y1 in k['losa']:
            y = lambda u: y0 + (y1 - y0) * (u - u0) / (u1 - u0)  # noqa: B023, E731
            borde = [(u0, F), (u1, F), (u1, -0.04)]
            if cu:                                                         # la esquina de fuera, en cuarto de círculo
                borde = [(u0, F), (u1 - cu, F)] + [(u1 - cu + cu * math.sin(i * math.pi / 12), F - cu + cu * math.cos(i * math.pi / 12)) for i in range(1, 7)] + [(u1, -0.04)]
            planta = [(u0, -0.04)] + borde
            pts, tris = b.triangula([planta])
            b.malla(B, mp, [fr.p(q[0], y(q[0]), q[1]) for q in pts], [t[::-1] for t in tris] if _hacia_arriba(fr, pts, tris) < 0 else tris, [(fr.p(q[0], 0, q[1])[0], fr.p(q[0], 0, q[1])[2]) for q in pts], tp, 'lm', celda=celda)
            if k.get('canto'):                                             # voladizo: losa con su canto, maciza solo hasta «macizo»
                g = k['canto']
                for q0, q1 in zip(borde, borde[1:]):
                    d = np.array(q1) - np.array(q0)
                    P = [fr.p(q0[0], y(q0[0]) - g, q0[1]), fr.p(q1[0], y(q1[0]) - g, q1[1]), fr.p(q1[0], y(q1[0]), q1[1]), fr.p(q0[0], y(q0[0]), q0[1])]
                    z.quads(B, 'alb_cal', [P], None, U * -d[1] + W * d[0], cp.c4((0.95, 0.93, 0.88)), 'vc', celda=celda)
                b.malla(B, 'alb_cal', [fr.p(q[0], y(q[0]) - g, q[1]) for q in pts], tris if _hacia_arriba(fr, pts, tris) < 0 else [t[::-1] for t in tris], [q for q in pts], cp.c4((0.95, 0.93, 0.88)), 'vc', celda=celda)
                b.col_tris(B, [fr.p(q[0], y(q[0]) - g, q[1]) for q in pts], tris, 'concrete')
                paño((u0, F - 0.05), (mac, F - 0.05), y(u0) - g, y(mac) - g, W)
                paño((mac, F - 0.05), (mac, 0.0), y(mac) - g, y(mac) - g, U)
                paño((u0, F - 0.05), (u0, 0.0), y(u0) - g, y(u0) - g, -U)
            else:
                paño((u0, F), (u1, F), y(u0) - G, y(u1) - G, W)
                paño((u0, 0.0), (u0, F), y(u0) - G, y(u0) - G, -U)
                paño((u1, F), (u1, 0.0), y(u1) - G, y(u1) - G, U)
                for q0, q1, h in (((u0, F), (u1, F), W), ((u0, 0.0), (u0, F), -U), ((u1, F), (u1, 0.0), U)):      # canto matado
                    m = [fr.p(q[0], y(q[0]) - G, q[1]) for q in (q0, q1)]
                    d = [tuple(np.array(fr.p(q[0], y(q[0]) + 0.002, q[1])) - h * G) for q in (q1, q0)]
                    z.quads(B, 'paint' if mm != 'alb_cal' else mm, [m + d], None, h + A, (0.40, 0.385, 0.35, 1) if mm != 'alb_cal' else tm, 'vc', celda=celda)
        # ---- escalera pegada al muro
        an = k.get('ancho', F)
        cota = {}
        for u0, u1, y0, y1, m in k.get('peldanos', ()):
            s = 1 if u1 > u0 else -1
            for i in range(m):
                a, d, y = u0 + (u1 - u0) * i / m, u0 + (u1 - u0) * (i + 1) / m, y0 + (y1 - y0) * (i + 1) / m
                if i == m - 1 and s * (d - k['losa'][0][0]) > -0.01 and len(k['peldanos']) == 1:
                    y = y1
                q = [fr.p(a - s * 0.02, y, -0.04), fr.p(a - s * 0.02, y, an), fr.p(d, y, an), fr.p(d, y, -0.04)]
                z.quads(B, mp, [q], [[(p[0], p[2]) for p in q]], A, tp, 'lm', celda=celda)
                g = (y1 - y0) / m
                z.quads(B, 'concrete', [[fr.p(a, y - g - 0.02, 0), fr.p(a, y - g - 0.02, an), fr.p(a, y - 0.035, an), fr.p(a, y - 0.035, 0)],
                                        [fr.p(a - s * 0.02, y - 0.035, 0), fr.p(a - s * 0.02, y - 0.035, an), fr.p(a - s * 0.02, y, an), fr.p(a - s * 0.02, y, 0)]], None, -U * s, (0.77, 0.79, 0.94, 1), 'vc', celda=celda)
                if not k.get('pretil'):
                    paño((min(a, d), an), (max(a, d), an), y, y, W)
                cota[(round(min(a, d), 3), round(max(a, d), 3))] = y
        en = lambda u: max([q[2] + (q[3] - q[2]) * (u - q[0]) / (q[1] - q[0]) for q in k['losa'] if q[0] - 0.01 <= u <= q[1] + 0.01] + [y for (a, d), y in cota.items() if a - 0.01 <= u <= d + 0.01], default=None)  # noqa: E731
        # ---- pretil macizo de laja con su pasamanos
        if k.get('pretil'):
            q, g = k['pretil'], 0.17
            for (a, ya), (d, yd) in zip(q, q[1:]):
                paño((a, F + g), (d, F + g), ya, yd, W)
                paño((a, F), (d, F), ya, yd, -W)
                z.quads(B, 'paint', [[fr.p(a, ya, F - 0.02), fr.p(d, yd, F - 0.02), fr.p(d, yd, F + g + 0.02), fr.p(a, ya, F + g + 0.02)], [fr.p(a, ya - 0.04, F + g + 0.02), fr.p(d, yd - 0.04, F + g + 0.02), fr.p(d, yd, F + g + 0.02), fr.p(a, ya, F + g + 0.02)],
                                     [fr.p(a, ya - 0.04, F - 0.02), fr.p(d, yd - 0.04, F - 0.02), fr.p(d, yd, F - 0.02), fr.p(a, ya, F - 0.02)]], None, [A, W, -W], (0.33, 0.33, 0.31, 1), 'vc', celda=celda)
                b.col_tris(B, [fr.p(a, ya, F), fr.p(d, yd, F), fr.p(d, yd, F + g), fr.p(a, ya, F + g)], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'stone')
            paño((q[0][0], F), (q[0][0], F + g), q[0][1], q[0][1], -U)
            paño((q[-1][0], F), (q[-1][0], F + g), q[-1][1], q[-1][1], U)
            L = [fr.p(u, y + 0.20, F + g / 2) for u, y in q[:-1]]
            z.tubo(B, 'iron', L, 0.021, 6, celda=celda)
            for (a, ya), (d, yd) in zip(q[:-1], q[1:-1]):
                m = max(1, int((d - a) / 1.3 + 0.5))
                for i in range(m + 1):
                    t = i / m
                    z.tubo(B, 'iron', [fr.p(a + (d - a) * t, ya + (yd - ya) * t - 0.02, F + g / 2), fr.p(a + (d - a) * t, ya + (yd - ya) * t + 0.20, F + g / 2)], 0.012, 4, celda=celda)
        # ---- baranda de barrotes con nudo
        for q in k.get('baranda', ()):
            L = []
            for u, w in q:
                if k.get('peldanos') and any(min(p[0], p[1]) - 0.01 <= u < max(p[0], p[1]) - 0.01 for p in k['peldanos']) and k['peldanos'][0][1] > k['peldanos'][0][0]:
                    p = k['peldanos'][0]
                    y = p[2] + (p[3] - p[2]) * (u - p[0]) / (p[1] - p[0]) + 0.05
                else:
                    y = en(u)
                L.append(fr.p(u, y, w))
            b.baranda(B, L, 0.92, sep=0.125)
            for p0, p1 in zip(L, L[1:]):
                D_ = np.array(p1) - np.array(p0)
                l_ = float(np.hypot(D_[0], D_[2]))
                m = max(1, int(l_ / 0.125))
                y_ = math.atan2(-D_[2], D_[0])
                for i in range(1, m, 2):
                    x = np.array(p0) + D_ * i / m
                    B.obox('iron', (float(x[0]), float(x[1]) + 0.45, float(x[2])), (0.026, 0.055, 0.026), y_, b.HIERRO, 'vc', 'frlktb')
        for u, w, pid, e in k.get('macetas', ()):
            q = fr.p(u, (en(u) if en(u) is not None else suelo(u, w)), w)
            ctx.prop(pid, q[0], q[2], r.uniform(0, 6.28), y=q[1], escala=e)
        n += 1
    return n


def _hacia_arriba(fr, pts, tris):
    a, c, d = (np.array(fr.p(pts[i][0], 0.0, pts[i][1])) for i in tris[0][:3])
    return float(np.cross(c - a, d - a)[1])


PATIO_CASA1 = '2772101WG7227S_part1'


def patio_delantero(B, ctx):
    """El patio de la casa n.º 1 de la Punta de la Era (fotos 025 y 026): terraza a la cota de la puerta sobre la calle que baja, con murete encalado,
    banda y pilares de ladrillo, verja negra y macetas."""
    p = ctx.datos.parte(PATIO_CASA1)
    if p is None:
        return
    a = p.aristas[0]
    fr, _ = b.marco(a.a, a.b, 0.0)
    celda = geo.cell_of(*p.centro)
    Y, F, U0, U1 = 8.42, 2.15, 0.0, 4.72                # cota del suelo, fondo y extremos
    roj, cal = (.92, .56, .43, 1), (1, .99, .97, 1)
    suelo = lambda u, w: float(ctx.suelo(fr.p(u, 0, w)[0], fr.p(u, 0, w)[2]))  # noqa: E731
    b.tapa(B, 'alb_adoquin_rojo', [[(fr.p(u, 0, w)[0], fr.p(u, 0, w)[2]) for u, w in ((U0, 0), (U0, F), (U1, F), (U1, 0))]], Y, (.92, .84, .78, 1))
    hondo = min(suelo(u, w) for u in (U0, U1) for w in (0.1, F)) - .4
    z.caja(B, 'alb_cal', fr, U0, U1, hondo, Y - .12, 0, F, cal, 'frl', 'lm', celda)
    z.caja(B, 'alb_cal', fr, U0 - .012, U0 + .10, hondo, Y - .12, -.10, .06, cal, 'flk', 'vc', celda)      # monta sobre la fachada: la esquina de la casa va redondeada y quedaba una rendija
    z.caja(B, 'alb_ladrillo', fr, U0 - .02, U1 + .02, Y - .12, Y + .06, F - .20, F + .02, roj, 'frltk', 'vc', celda)
    z.caja(B, 'alb_ladrillo', fr, U0 - .02, U0 + .20, Y - .12, Y + .06, -.10, F - .20, roj, 'lrtk', 'vc', celda)
    paso = (3.86, 4.50)                                  # la entrada, entre los dos pilares de arriba
    for u, w, h in ((U0 + .17, F - .19, 9.70), (3.62, F - .19, 9.55), (U1 - .02, F - .19, 9.60)):
        z.caja(B, 'alb_ladrillo', fr, u - .21, u + .21, Y, h, w - .21, w + .21, roj, 'frlk', 'vc', celda)
        z.caja(B, 'alb_ladrillo', fr, u - .25, u + .25, h, h + .07, w - .25, w + .25, roj, 'frlktb', 'vc', celda)
        q = fr.p(u, h + .07, w)
        ctx.prop('pot_geraniums_01' if u > 1 else 'agave_01', q[0], q[2], u * 1.7, y=q[1], escala=1.25 if u > 1 else .42)
    v = lambda u, w, y=Y + .06: fr.p(u, y, w)  # noqa: E731
    b.baranda(B, [v(U0 + .38, F - .10), v(3.41, F - .10)], .88, colision=False)
    b.baranda(B, [v(U0 + .08, .10), v(U0 + .08, F - .40)], .88, colision=False)
    # colisión: caja maciza, verja cerrada y peldaño de la entrada
    def pared(q, y0, y1):
        P = [fr.p(q[0], y0, q[1]), fr.p(q[2], y0, q[3]), fr.p(q[2], y1, q[3]), fr.p(q[0], y1, q[1])]
        b.col_tris(B, P, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'plaster')
    for q in ((U0, F, U1, F), (U0, 0, U0, F), (U1, 0, U1, F)):
        pared(q, hondo, Y - .01)
    pared((U0, F - .05, paso[0], F - .05), Y - .1, Y + .95)
    pared((U0 + .05, 0, U0 + .05, F), Y - .1, Y + .95)
    pared((paso[1], F - .05, U1, F - .05), Y - .1, 9.6)
    y1 = (Y + suelo((paso[0] + paso[1]) / 2, F + .3)) / 2
    z.caja(B, 'alb_cal', fr, *paso, hondo, y1 - .03, F, F + .34, cal, 'frl', 'vc', celda)
    b.tapa(B, 'alb_adoquin_rojo', [[(fr.p(u, 0, w)[0], fr.p(u, 0, w)[2]) for u, w in ((paso[0], F), (paso[0], F + .34), (paso[1], F + .34), (paso[1], F))]], y1, (.92, .84, .78, 1))
    r = b.azar('patio de la casa 1')
    for i, (pid, u, w) in enumerate((('palm_pot_01', .75, .75), ('pot_geraniums_01', 1.0, 1.72), ('pot_gitanilla_01', 1.45, 1.75), ('pot_basil_01', 1.9, 1.70), ('aspidistra_pot_01', 2.45, 1.62),
                                     ('pot_geraniums_01', 2.95, 1.74), ('pot_basil_01', .5, 1.2), ('pot_gitanilla_01', .52, 1.68), ('pot_geraniums_01', 2.35, .30), ('agave_pot_01', 4.45, .45))):
        q = fr.p(u, Y, w)
        ctx.prop(pid, q[0], q[2], r.uniform(0, 6.28), y=q[1], escala=r.uniform(.9, 1.25))


def _contencion(B, D, casas, dentro):
    """Muro de contención sobre los tejados y azoteas que quedan por debajo del suelo de al lado (bancales, patios altos): sin él, desde la
    azotea se veía el vacío por debajo del terreno y se podía entrar andando."""
    zonas = [(q, np.array(q.anillos[0], float)) for q in D.zonas_suelo(campo=True)]
    cajas = [(*q.min(0), *q.max(0)) for _, q in zonas]
    n_ = 0
    for c in casas.values():
        p, t, st = c.parte, c.techo, c.estilo
        if not dentro(p):
            continue
        celda = geo.cell_of(*p.centro)
        for i, a in enumerate(p.aristas):
            if a.tipo == 'medianera' or a.largo < .3:
                continue
            fr, W = b.marco(a.a, a.b, 0.0)
            n = max(2, min(40, int(W / .5) + 1))
            us = np.linspace(0, W, n + 1)
            P = np.array([a.punto(W - min(max(u, .03), W - .03)) for u in us])
            X, Z = P[:, 0] + a.normal[0] * .06, P[:, 1] + a.normal[1] * .06
            fuera = np.full(len(us), -99.0)
            for (q, _), k in zip(zonas, cajas):
                m = (X > k[0]) & (X < k[2]) & (Z > k[1]) & (Z < k[3])
                if m.any():
                    m[m] = b.dentro_anillos(q.anillos, X[m], Z[m])
                if m.any():
                    fuera[m] = np.maximum(fuera[m], -3.55 if q.tipo == 'muro' else D.altura_zona(q.id, X[m], Z[m]))     # muro: su coronación
            mio = np.broadcast_to(np.asarray(t.h(P[:, 0], P[:, 1]), float), X.shape)
            alto = fuera - mio
            k = 0
            while k < n:
                if max(alto[k], alto[k + 1]) < .12 or min(fuera[k], fuera[k + 1]) < -90:
                    k += 1
                    continue
                m = k
                while m < n and max(alto[m], alto[m + 1]) >= .12 and min(fuera[m], fuera[m + 1]) > -90:
                    m += 1
                v0 = np.minimum(mio[k:m + 1], fuera[k:m + 1]) - .12
                cuad = [[fr.p(us[k + j + 1], v0[j + 1], -.004), fr.p(us[k + j], v0[j], -.004), fr.p(us[k + j], fuera[k + j] + .01, -.004), fr.p(us[k + j + 1], fuera[k + j + 1] + .01, -.004)] for j in range(m - k)]
                uvs = [[(-us[k + j + 1], q[0][1]), (-us[k + j], q[1][1]), (-us[k + j], q[2][1]), (-us[k + j + 1], q[3][1])] for j, q in enumerate(cuad)]
                z.quads(B, st.medianera[0], cuad, uvs, tuple(-w for w in fr.W), st.medianera[1], 'vc', celda=celda)
                for q in (cuad[0], cuad[-1]) if m - k == 1 else ([cuad[-1][0], cuad[0][1], cuad[0][2], cuad[-1][3]],):
                    b.col_tris(B, q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'plaster')
                n_ += 1
                k = m
    return n_


def construir(B, ctx):
    ROTULOS.clear()
    casas = casas_del_pueblo(ctx)
    caja = [float(v) for v in os.environ.get('ALB_CASAS_CAJA', '').split(',') if v]
    dentro = lambda p: not caja or caja[0] < p.centro[0] < caja[2] and caja[1] < p.centro[1] < caja[3]  # noqa: E731
    T = ct.techos()
    _a_la_vista(ctx, casas, T)
    cruces = _faroles_y_cables(B, ctx, casas, dentro)
    _une_cables(casas)
    _sin_gemelas(casas)
    _portales(casas)
    _reparte_kit(ctx, casas, dentro)
    nf = nh = 0
    for c in casas.values():
        p = c.parte
        if not dentro(p):
            continue
        celda = geo.cell_of(*p.centro)
        vec = _Vecinas(p)
        ct.dibuja(B, c.techo, c.estilo, celda)
        for f in c.fachadas:
            dibuja_fachada(B, ctx, c, f, vec, celda)
            nf += 1
            nh += len(f.huecos)
        _medianeras(B, c, vec, T, ctx.reservada, celda)
        _encima(B, ctx, c, celda)
    if dentro(ctx.datos.parte(PATIO_CASA1)):
        patio_delantero(B, ctx)
    print('[albanchez] plataformas delante de las puertas:', _delante(B, ctx, casas, dentro))
    print('[albanchez] muros de contención sobre tejados bajos:', _contencion(B, ctx.datos, casas, dentro))
    nr = _rotulos(B)
    print(f'[albanchez] casas: {len(casas)} partes, {nf} fachadas, {nh} huecos, {cruces} cables cruzados, {len(ROTULOS)} rótulos ({nr} con atlas)')
