"""Casas de Albanchez con su planta real: muros, zócalos, huecos, aleros, cubiertas y lo que cuelga de las fachadas.

  casas_plan.py     qué hay en cada casa (datos: estilo → fachadas → huecos y extras). Aquí se retoca una casa concreta
  casas_tejados.py  forma de las cubiertas
  casas_piezas.py   las piezas sueltas (ventana, reja, balcón, puerta, alero…)
  casas.py          las coloca. `casas_del_pueblo(ctx)` devuelve el plan y `puertas(ctx)` los umbrales, para terreno.py

Ver solo unas calles mientras se trabaja: ALB_CASAS_CAJA="x0,z0,x1,z1" limita lo que se dibuja a las partes con el centro dentro.
"""
import math
import os

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import casas_plan as cp
from . import casas_tejados as ct

RADIO = 0.055                       # canto de las esquinas
ROMO = 0.018                        # canto de los huecos
ROTULOS = []                        # huecos para el atlas alb_rotulos: dict(tipo, texto, marco, u, v, w, ancho, alto)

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
                if h.tipo in ('puerta', 'garaje', 'escaparate', 'arco') and h.v0 - f.suelo_en(h.uc) < 0.8:
                    x, zz = f.arista.punto(f.W - h.uc)
                    out.append(dict(x=x, z=zz, y=h.v0, normal=f.arista.normal, ancho=h.u1 - h.u0, tipo=h.tipo, parte=c.parte.id))
    return out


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
        o = b.Op({'balcon': 'balcony', 'ventana': 'window', 'ventanuco': 'window'}.get(h.tipo, 'door'), h.u0, h.v0, h.u1, h.v1)
        o.p['h'] = h
        o.p['abajo'] = h.tipo in ('ventana', 'ventanuco')
        ops.append(o)
        o.p['romo'] = romo if h.v0 - f.suelo_en(h.uc) < 3.4 else 0.0           # más arriba el canto no se distingue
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
            z.esquina_viva(B, zoc[0], c, a.normal, sig.normal, y0, k, RADIO, zoc[1], r, celda, zoc[5])
        else:
            k = y0
        z.esquina_viva(B, mat, c, a.normal, sig.normal, max(y0, k - 0.05), y1, RADIO, tin, r, celda)
    # ---- huecos
    for o in ops:
        _hueco(B, ctx, casa, f, fr, o, ops, mat, tin, zoc, corte, o.p['romo'], r, celda)
    # ---- coronación
    _corona(B, casa, f, fr, d0, d1, vec, r, celda)
    # ---- lo que cuelga
    for e in f.extras:
        _extra(B, ctx, casa, f, fr, e, ops, r, celda)
    if f.detalle > 1 and a.tipo == 'calle' and W > 0.8:
        _desgaste(B, fr, f, st, ops, r)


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


def _hueco(B, ctx, casa, f, fr, o, ops, mat, tin, zoc, corte, romo, r, celda):
    st, h = casa.estilo, o.p['h']
    d, t = h.d, h.tipo
    fino = f.detalle > 1
    if romo:
        z.canto_hueco(B, mat, fr, o, romo, tin, celda)
    k = None
    if corte:
        v = float(np.interp(o.uc, *zip(*corte)))
        if v > o.v0 + 0.05:
            k = (v, zoc[0], zoc[1], zoc[5])
    prof = d.get('fondo') or {'garaje': 0.30, 'puerta': st.fondo, 'arco': 0.5}.get(t, st.fondo - 0.03)
    hierro = d.get('color_reja') or st.hierro
    z.derrame(B, mat, fr, o, prof, tin, celda, romo, abajo=t in ('ventana', 'ventanuco'), corte=k)
    color = d.get('color', st.carp)
    if t in ('ventana', 'ventanuco', 'balcon'):
        if t != 'balcon' and fino:
            z.alfeizar(B, fr, o, celda, d.get('alfeizar', st.alfeizar), prof - 0.05)
        if d.get('cierre') == 'postigo':
            z.postigos(B, fr, o, prof, d.get('madera', cp.POSTIGOS[0][0]), celda, r)
        else:
            ali = d.get('cierre') == 'alicantina' and (d.get('persiana') or 0) > 0.1
            if ali:
                z.alicantina(B, fr, o, d['persiana'], d.get('color_persiana', st.persiana), r, celda)
            z.carpinteria(B, fr, o, prof, color, 0.0 if ali else d.get('persiana', 0.0) or 0.0, d.get('color_persiana', st.persiana), r, celda, d.get('hojas', 2) or 2,
                          d.get('visillo'), peana=0.55 if t == 'balcon' and r.random() < 0.5 else 0.0, mat='alb_madera' if color[0] > 0.25 and color[0] > 2.5 * color[2] else 'paint', simple=not fino or o.v0 - f.suelo_en(o.uc) > 3.7)
        rj = d.get('reja', 'ninguna')
        if t != 'balcon' and rj not in ('ninguna', None):
            if rj == 'panza' and o.h < 1.15:
                rj = 'cresta'
            z.reja(B, fr, o, rj, r, celda, color=hierro)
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
                    z.caja(B, 'alb_madera', fr, u0, u0 + g, o.v0, o.v1, 0.008, 0.045, cp._tinte(q, 'color', 'alb_madera', (0.6, 0.6, 0.6, 1)), 'frltb', celda=celda)
        if t == 'balcon':
            br = d.get('baranda', st.balcon)
            if br == 'antepecho':
                n = max(3, int(o.w / 0.12))
                for i in range(n + 1):
                    z._barra(B, fr, o.u0 + o.w * i / n, o.v0 + 0.06, o.u0 + o.w * i / n, o.v0 + 0.95, 0.02, 0.013, hierro, celda)
                for v in (o.v0 + 0.08, o.v0 + 0.95):
                    z._barra(B, fr, o.u0 - 0.04, v, o.u1 + 0.04, v, 0.028, 0.026, hierro, celda)
            elif not d.get('sin_losa'):
                libre = o.v0 - f.suelo_en(o.uc)
                vu = min(0.55, max(0.36, f.frente * 0.15)) * (1.0 if libre > 2.4 else 0.6)
                losa = d.get('losa')
                if losa:
                    vu, losa = float(losa.get('vuelo') or vu), (max(0.02, losa['u'][0]), min(f.W - 0.02, losa['u'][1]))
                lado = min(o.u0 - 0.08, f.W - o.u1 - 0.08, 0.36)
                a0, a1 = z.balcon(B, fr, o, vu, br, st.canto, r, celda, hierro, st.mensula, cp.c4(tin, 0.98), ext=max(0.06, lado), mat=mat, losa=losa,
                                  paso=0.135 if o.v0 - f.suelo_en(o.uc) < 4.4 else 0.165)
                _macetas(B, fr, a0 + 0.12, a1 - 0.12, o.v0 - 0.03, vu - 0.16, int(d.get('macetas') or 0), r)
                d['vuelo'] = vu
        elif d.get('macetas'):
            _macetas(B, fr, o.u0, o.u1, o.v0, 0.12, 1, r, True)
    elif t == 'garaje':
        z.garaje(B, fr, o, d.get('clase', 'plegada'), color, celda, r, prof - 0.04)
    elif t in ('puerta', 'escaparate'):
        c = d.get('cortina')
        if t == 'escaparate':
            z.carpinteria(B, fr, o, prof - 0.1, color, d.get('persiana') or 0.0, d.get('color_persiana', st.persiana), r, celda, max(1, int(o.w / 0.9)))
        else:
            z.puerta(B, fr, o, d.get('clase', 'madera'), color, celda, r, prof, d.get('dibujo', 'plafones'), int(d.get('hojas') or 1), bool(d.get('montante')),
                     (cp._tinte(d, 'color_cortina', None, None) or r.choice([(0.30, 0.27, 0.24, 1), (0.42, 0.40, 0.37, 1), (0.20, 0.14, 0.10, 1), (0.06, 0.16, 0.10, 1)])) if c else None, bool(d.get('tablon')))
        # umbral: losa que vuela 3 cm y baja hasta el suelo; las mesetas y peldaños de delante son de terreno.py
        g = min(f.suelo_en(o.u0), f.suelo_en(o.u1))
        v = max(o.v0 - 0.045, g - 0.05) if o.v0 - g > 0.16 else min(o.v0 - 0.04, g - 0.05)
        z.caja(B, 'paint', fr, o.u0 - 0.02, o.u1 + 0.02, v, o.v0, -prof, 0.045, z.MARMOL if r.random() < 0.5 else (0.34, 0.32, 0.28, 1), 'frltb' if v > g else 'frlt', celda=celda)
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
        pid = r.choice(['pot_geraniums_01', 'pot_geraniums_01', 'pot_gitanilla_01', 'pot_basil_01'])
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
        if o.tipo != 'medianera' and _convexa(*((a.normal, o.normal) if lado == 0 else (o.normal, a.normal))):
            c = max(-0.5, min(1.0, a.normal[0] * o.normal[0] + a.normal[1] * o.normal[1]))
            e = vuelo * math.sqrt((1 - c) / (1 + c)) if k[3][0] * o.normal[0] + k[3][1] * o.normal[1] > -0.4 else 0.03
            if len(t.planos) < 3:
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
        z.hilera(B, A + U * ini + D * vuelo, U, D, N, n, 0.46, r, celda, st.blanco, 3, tinte=st.teja[1], canto=cp.c4((0.99, 0.97, 0.93), 0.92 if st.blanco else 0.55),
                 canales=tl - f.suelo_en(0.0) < 6.2, relleno=tl - f.suelo_en(0.0) > 5.0, hondo=0.075)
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
        for u in fila(0.21):
            v = en(u)
            z.caja(B, ladrillo[0], fr, u - 0.05, u + 0.05, v - 0.16, v - 0.075, 0.0, 0.25, ladrillo[1], 'frl', celda=celda)
        _perfil(B, 'alb_cal', fr, [(0.0, -0.075), (0.29, -0.075), (0.29, 0.02)], L0, L1, top, cp.c4((0.98, 0.98, 0.97)), celda)
    elif f.corona in ('dientes', 'dientes_vistos'):
        m2, c2 = ladrillo if f.corona == 'dientes_vistos' else (mat, tin)
        _perfil(B, m2, fr, [(0.0, -0.30), (0.04, -0.30), (0.04, -0.26), (0.0, -0.26)], L0, L1, top, c2, celda)
        for v0, v1, k in ((-0.26, -0.165, 0.085), (-0.125, -0.03, 0.17))[0 if tl - f.suelo_en(0.0) < 7 else 1:]:
            P, H = [], []
            for u in fila(0.19):
                v, a_ = en(u), 0.09
                P += [[fr.p(u - a_, v + v0, k - 0.085), fr.p(u, v + v0, k), fr.p(u, v + v1, k), fr.p(u - a_, v + v1, k - 0.085)],
                      [fr.p(u, v + v0, k), fr.p(u + a_, v + v0, k - 0.085), fr.p(u + a_, v + v1, k - 0.085), fr.p(u, v + v1, k)]]
                H += [W_ - U_, W_ + U_]
            z.quads(B, m2, P, None, H, c2, 'vc', celda=celda)
        _perfil(B, m2, fr, [(0.0, -0.165), (0.115, -0.165), (0.115, -0.125), (0.085, -0.125)], L0, L1, top, c2, celda)
        _perfil(B, m2, fr, [(0.0, -0.03), (0.20, -0.03), (0.20, 0.02)], L0, L1, top, c2, celda)
    elif f.corona == 'rasilla':
        for v0, v1, k, x in ((-0.20, -0.125, 0.10, 0.0), (-0.09, -0.015, 0.21, 0.12)):
            for u in fila(0.24):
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
    if h < 0.62 and W > 0.9 and a.tipo != 'medianera' and st.antepecho in ('pilares', 'ladrillo'):
        m2, c2, k = (mat, tin, 0.135) if st.antepecho == 'pilares' else ('brick', (1, 1, 1, 1), 0.125)
        n = max(1, int(W / 2.0 + 0.4))
        for i_ in range(n + 1):
            u = min(max(W * i_ / n, k + 0.01), W - k - 0.01)
            z.caja(B, m2, fr, u - k, u + k, y1, y0 + 0.97, -g / 2 - k, -g / 2 + k, c2, 'frlk', celda=celda)
            z.caja(B, 'paint', fr, u - k - 0.02, u + k + 0.02, y0 + 0.97, y0 + 1.01, -g / 2 - k - 0.02, -g / 2 + k + 0.02, (0.52, 0.50, 0.46, 1) if m2 == 'brick' else (0.66, 0.65, 0.62, 1),
                   'frlktb', celda=celda)
        z.baranda_azotea(B, fr, 0.1, W - 0.1, y1 + e, y0 + 0.92, -g / 2, st.hierro, celda)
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
            z.baranda_azotea(B, fr, *q, y1 + e, y0 + 1.0, -g / 2, st.hierro, celda)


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
    q = cp.simplifica(q, 0.05)
    # esquinas redondeadas: cada codo se corta a un tercio, sin pasar de 18 cm
    out = [q[0]]
    for a, c, e in zip(q, q[1:], q[2:]):
        for o in (a, e):
            L = math.dist(c, o)
            t = min(0.33, 0.18 / max(L, 1e-6))
            out.append((c[0] + (o[0] - c[0]) * t, c[1] + (o[1] - c[1]) * t))
    return out + [q[-1]]


def _extra(B, ctx, casa, f, fr, e, ops, r, celda):
    t, u, v, d = e.tipo, e.u, e.v, e.d
    if t == 'contador':
        z.contador(B, fr, u, v, celda, r)
    elif t == 'caja':
        if d.get('ancho') and d.get('alto'):                               # armario medido en la foto: v es su centro
            w, h, g = float(d['ancho']) / 2, float(d['alto']) / 2, float(d.get('fondo') or 0.05)
            z.caja(B, 'paint', fr, u - w, u + w, v - h, v + h, 0.0, g, (0.50, 0.50, 0.48, 1), 'frltb', celda=celda)
            z.caja(B, 'paint', fr, u - w + 0.03, u + w - 0.03, v - h + 0.03, v + h - 0.03, g, g + 0.012, (0.58, 0.58, 0.56, 1), 'frltb', celda=celda)
        else:
            z.contador(B, fr, u, v, celda, r, True)
    elif t == 'agua':
        z.tapa_agua(B, fr, u, v, celda)
    elif t == 'buzon':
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
        z.bajante(B, fr, u, f.suelo_en(u), y1, d.get('color') if isinstance(d.get('color'), tuple) else (0.60, 0.60, 0.58, 1), celda)
    elif t == 'gargola':
        z.gargola(B, fr, u, v, celda, r)
    elif t == 'cables':
        lin = _ruta(f, d.get('ini', v), d.get('fin', v), r)
        if len(lin) > 1:
            z.cables(B, fr, lin, celda, r, d.get('n'), casa.estilo.muro[1])
    elif t == 'cables_altos':                                             # segundo mazo, más fino y sin unir con el de la casa de al lado
        lin = _ruta(f, d.get('ini', v), d.get('fin', v), r)
        if len(lin) > 1:
            z.cables(B, fr, lin, celda, r, 1, casa.estilo.muro[1])
    elif t == 'dintel_madera':
        w, h = float(d.get('ancho') or 1.4) / 2, float(d.get('alto') or 0.18) / 2
        z.caja(B, 'alb_madera', fr, u - w, u + w, v - h, v + h, 0.0, 0.035, cp.pal('madera_tablon_viejo', '#4b3929', 'alb_madera'), 'frltb', celda=celda)
    elif t == 'aire':
        B.kitprop('ac_unit_01', fr.p(u, v, 0.0), math.atan2(fr.W[0], fr.W[2]), 1.0)
    elif t == 'farol':
        B.kitprop('wall_lantern_01', fr.p(u, v, 0.0), math.atan2(fr.W[0], fr.W[2]), 1.0)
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
        if a.tipo != 'medianera' or a.largo < 0.05:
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
        C = (A[0] + nx * (d - 0.05), A[1] + nz * (d - 0.05))
        va = min(f.tope_en(u) - 0.35, f.suelo_en(u) + r.uniform(4.0, 5.6))
        mazo = next((e.v for e in f.extras if e.tipo == 'cables'), None)
        if mazo and mazo - f.suelo_en(u) > 3.3:
            va = mazo - 0.02
        P = ctx.datos.parte(o.parte)
        vb = min(P.alero - 0.35, float(np.mean([q[1] for q in o.suelo])) + r.uniform(4.0, 5.6))
        if min(va, vb) - f.suelo_en(u) < 3.3:
            continue
        cel = geo.cell_of((A[0] + C[0]) / 2, (A[1] + C[1]) / 2)
        for k in range(r.choice([1, 1, 2])):
            z.cable_aereo(B, (A[0], va - 0.05 * k, A[1]), (C[0], vb - 0.09 * k, C[1]), d * r.uniform(0.02, 0.05), 0.011 if k == 0 else 0.007, cel, seg=3)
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
    Y, F, U0, U1 = 8.42, 2.15, 0.02, 4.72                # cota del suelo, fondo y extremos
    roj, cal = (.92, .56, .43, 1), (1, .99, .97, 1)
    suelo = lambda u, w: float(ctx.suelo(fr.p(u, 0, w)[0], fr.p(u, 0, w)[2]))  # noqa: E731
    b.tapa(B, 'alb_adoquin_rojo', [[(fr.p(u, 0, w)[0], fr.p(u, 0, w)[2]) for u, w in ((U0, 0), (U0, F), (U1, F), (U1, 0))]], Y, (.92, .84, .78, 1))
    hondo = min(suelo(u, w) for u in (U0, U1) for w in (0.1, F)) - .4
    z.caja(B, 'alb_cal', fr, U0, U1, hondo, Y - .12, 0, F, cal, 'frl', 'lm', celda)
    z.caja(B, 'alb_ladrillo', fr, U0 - .02, U1 + .02, Y - .12, Y + .06, F - .20, F + .02, roj, 'frltk', 'vc', celda)
    z.caja(B, 'alb_ladrillo', fr, U0 - .02, U0 + .20, Y - .12, Y + .06, 0, F - .20, roj, 'lrt', 'vc', celda)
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
    for i, (pid, u, w) in enumerate((('shrub_pot_045', .55, .45), ('pot_geraniums_01', 1.0, 1.72), ('pot_gitanilla_01', 1.45, 1.75), ('pot_basil_01', 1.9, 1.70), ('shrub_pot_045', 2.45, 1.62),
                                     ('pot_geraniums_01', 2.95, 1.74), ('pot_basil_01', .5, 1.2), ('pot_gitanilla_01', .52, 1.68), ('pot_geraniums_01', 2.35, .30), ('shrub_pot_045', 4.45, .35))):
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
    cruces = _faroles_y_cables(B, ctx, casas, dentro)
    _une_cables(casas)
    _sin_gemelas(casas)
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
    print('[albanchez] muros de contención sobre tejados bajos:', _contencion(B, ctx.datos, casas, dentro))
    nr = _rotulos(B)
    print(f'[albanchez] casas: {len(casas)} partes, {nf} fachadas, {nh} huecos, {cruces} cables cruzados, {len(ROTULOS)} rótulos ({nr} con atlas)')
