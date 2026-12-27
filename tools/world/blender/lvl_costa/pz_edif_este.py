"""Lado este de la plaza: la farmacia en la que se entra, los chalets que lleva pegados y el bloque de bandas turquesa con su escalera abierta."""
import math

import numpy as np

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_paleta as P
from .pz_edif_comun import BLANCA, RASILLA, baranda, caja, celosia, escalera, losa, luminarias, marco_xz, pantalla, quad, tabique, umbral

# ================================================================== farmacia
FARMACIA = '6921104CF2462S'
PISO_F, CUB_F, TECHO_F = 22.62, 27.22, 3.10                   # piso, cubierta (LiDAR) y techo de dentro
LOCAL = [(64.08, -31.58), (62.08, -33.84), (65.88, -38.54), (66.63, -39.64), (67.65, -40.50), (85.86, -35.85), (82.94, -24.39), (73.94, -26.68), (66.83, -28.74)]
CHALET = [(51.53, -16.62), (52.96, -22.24), (57.07, -21.19), (59.72, -31.66), (63.84, -30.62), (64.08, -31.58), (66.83, -28.74), (66.45, -27.23), (68.39, -26.74), (66.30, -18.53), (59.46, -20.26), (58.12, -14.94)]
PUERTAS_F = [((64.0, -36.2), 1.80, 2.30), ((78.6, -37.7), 1.80, 2.25), ((84.3, -29.7), 1.80, 2.15)]     # a la plaza, a la lateral y al callejón
LUNAS_F = [((62.75, -34.66), 1.2), ((65.3, -37.82), 1.0), ((70.2, -39.85), 2.6), ((74.2, -38.83), 2.6)]
REBOTICA = 9.6                                                 # a cuántos metros de la esquina empieza la trastienda (a lo largo de la lateral)


def farmacia(O):
    f = O.cuerpo(FARMACIA + '_part1', LOCAL, y=PISO_F, alto=CUB_F - PISO_F, peto=.45, mat='mp_azulejo', color=P.tinte('mp_azulejo', '#f1f0ea'), zoc=None, caras='', tinte_cub=BLANCA,
                 extra=[(p, 'x', w, 0.0, h, dict(color='#d9dcdb')) for p, w, h in PUERTAS_F] + [(p, 'y', w, .55, 1.95, dict(color='#d9dcdb', lum=70.0)) for p, w in LUNAS_F] + [((83.6, -36.45), 'g', 2.4, .02, 2.4, dict(color='#c9cdca'))],
                 interior=dict(muro=.26, techo=TECHO_F, mat='mp_revoco', pared=K.enf('#e4e8e5'), cielo=K.enf('#e8e9e4'), tinte_suelo=(1.05, 1.04, 1.02, 1)))
    # los chalets de detrás: planta baja con patio, casa de dos plantas y cochera blanca
    O.cuerpo(FARMACIA + '_part1c', CHALET, y=22.55, alto=3.55, peto=.40, color='#e9dfce', caras='nseo', paso=3.4, an=1.3, zoc='#a08f78', puerta=[(58.4, -26.5)], tinte_cub=RASILLA)
    O.parte(FARMACIA + '_part2', 3.73, clase='techado', mat='mp_enfoscado', color='#e9dfce')
    O.parte(FARMACIA + '_part3', 6.40, n=2, color='#efe6d6', teja='cuatro', vuelo=.35, pend=.32, caras='nseo', paso=2.7, an=1.15, zoc='#a08f78')
    O.parte(FARMACIA + '_part4', 3.74, peto=.25, color='#f0eee8', caras='s', tinte_cub=BLANCA, extra=[('o', 3.0, 'g', 2.6, None, 2.4)])
    O.luego(_farmacia, f)


def _farmacia(O, c):
    B, ctx, y = O.B, O.ctx, PISO_F
    U, W = (.969, .2475), (-.2475, .969)                      # a lo largo de la lateral; hacia los chalets
    en = lambda s, t: (67.65 + U[0] * s + W[0] * t, -40.50 + U[1] * s + W[1] * t)  # noqa: E731
    for p, w, _ in PUERTAS_F:
        i, u = O.cerca(c, p)
        fr, L = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        umbral(B, ctx, fr, u - w / 2, u + w / 2, y)
    i, u = O.cerca(c, PUERTAS_F[0][0])                         # letrero y cruz verde a la plaza
    fr, L = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    B.box_frame('mp_chapa', fr, .3, L - .3, y + 2.75, y + 3.45, 0, .12, K.pint('#2f7f56'), 'lm', 'ftblr')         # el nombre y la luz, en pz_v_este.py
    k, uk = O.cerca(c, (69.0, -40.15))
    fk, _ = b.marco(c.ring[k], c.ring[(k + 1) % len(c.ring)])
    q = Frame(fk.p(uk, y + 3.45, .75), tuple(-v for v in fk.W), fk.V, fk.U)          # cruz en bandera
    for a0, a1, v0, v1 in ((-.45, .45, -.15, .15), (-.15, .15, .15, .45), (-.15, .15, -.45, -.15)):
        B.box_frame('emit' if ctx.noche else 'flat', q, a0, a1, v0, v1, -.07, .07, (.06, 1.0, .25, .22) if ctx.noche else K.liso('#2f9f66', .4), 'nb' if ctx.noche else 'vc')
    B.box_frame('flat', fk, uk - .03, uk + .03, y + 3.42, y + 3.48, 0, .35, K.liso('#6d7377', .5), 'vc', 'lrtb')
    if ctx.noche:
        import fotometria as F
        F.cruz(ctx, fk.p(uk, y + 3.45, .75), fk.U, .8)
    # dentro: mostrador, estanterías y trastienda con dos pasos
    a, e = en(REBOTICA, .27), en(REBOTICA, 11.55)
    tabique(B, a, e, y - .02, y + TECHO_F, .14, [(1.1, 3.0, 2.2), (8.0, 9.9, 2.2)], K.enf('#e4e8e5'), 'mp_revoco')
    fu = lambda s, t: marco_xz(en(s, t), U, y)  # noqa: E731
    caja(B, 'mp_chapa', fu(5.9, 5.6), -.35, .35, 0, 1.05, -2.6, 2.6, K.pint('#e6eae7'), 'frltk', ctx=ctx, cubre='lr', sup='wood')
    B.box_frame('mp_chapa', fu(5.9, 5.6), -.42, .42, 1.05, 1.10, -2.66, 2.66, K.pint('#2f7f56'), 'vc', 'frltkb')
    for s, t, L_, h, d in ((1.4, 4.4, 1.6, 1.45, .5), (1.6, 7.4, 1.8, 1.45, .5)):    # góndolas bajas
        caja(B, 'mp_chapa', fu(s, t), -L_ / 2, L_ / 2, 0, h, -d / 2, d / 2, K.pint('#dfe3e1'), '', ctx=ctx, cubre='fk', sup='wood')      # se dibuja en pz_v_este.py
    caja(B, 'mp_chapa', fu(REBOTICA - .30, 5.5), -.18, .18, 0, 2.2, -2.2, 2.2, K.pint('#e9ecea'), 'k', sup='wood')
    for s, t, L_, h, d, c_ in ((13.7, 5.6, .5, 2.1, 3.4, ''), (16.9, 1.2, 1.4, 1.05, 1.0, 'frlk'), (16.6, 10.5, 1.8, .95, .8, 'fk'), (12.0, 10.9, 2.2, 2.1, .5, '')):
        caja(B, 'mp_chapa', fu(s, t), -L_ / 2, L_ / 2, 0, h, -d / 2, d / 2, K.pint('#a9b0b0'), '', ctx=ctx, cubre=c_)       # estanterías y cajas: se dibujan en pz_v_este.py
    luminarias(B, ctx, [en(2.5, 3.2), en(2.8, 8.0), en(7.6, 3.2), en(7.6, 8.4), en(12.0, 4.0), en(15.0, 7.5)], y + TECHO_F, 4300, 2600, 'local', 1.5, U, .30)
    for p in (en(3.5, 5.5), en(13.5, 7.5)):
        B.probes.append((p[0], y + 1.5, p[1]))


# ================================================================== bloque turquesa
TURQUESA = '6921105CF2462S'
T_PB, T_PISO = 3.25, 2.95                                     # planta baja y plantas de los cuerpos
BANDA, HUESO, OCRE = '#3f9fb5', '#ecebe4', '#c2ad86'
ZOC = 23.05                                                   # el zócalo ocre acaba a la misma cota en todos los cuerpos
# escalera abierta del testero: hueco entre el cuerpo tercero y el bajo de detrás (partes 1, 5 y 8 del Catastro)
HUECO = [(84.30, 14.89), (91.25, 16.70), (90.75, 18.53), (89.90, 21.69), (84.11, 19.86)]
E_O, E_E, E_T = (84.35, 14.95), (.9684, .2495), (-.2495, .9684)      # esquina noroeste; e: hacia dentro (este); t: hacia el sur
E_Y = (21.25, 24.50, 27.45)                                   # calle, 1.º y 2.º: más arriba no se pasa
E_PIE, E_MESETA, E_ANCHO, E_HUELLA = 3.00, 1.80, 1.70, .28    # arranque de los tramos, fondo de la meseta, ancho y huella
E_CUB = 30.10
CUB_7, CUB_3 = 27.30, 24.90                                   # cubiertas pisables de los bajos: por ahí llega la segunda subida
HIERRO_3 = dict(ancho=1.68, huella=.26, meseta=1.75, z=36.3)               # escalera de hierro del callejón: z del pie, pegada al muro oeste de la parte 3


PUERTAS_H, TECHO_H = [((85.3, 36.57), 1.50, 2.25), ((83.85, 26.2), 1.50, 2.25)], 3.05      # a la calle de Tortosa y al callejón


def turquesa(O):
    com = dict(n=5, pb=T_PB, piso=T_PISO, peto=.55, color=HUESO, zoc=OCRE, carp='#d8dcdc', an=1.4, hv=(1.0, 1.25), luces=.26, tinte_cub=(.62, .26, .22, 1), caras='nseo', balcon='o', puerta_col='#3b4a50')
    T = lambda k, alto=None, **q: O.parte(f'{TURQUESA}_part{k}', alto or O.cat[f'{TURQUESA}_part{k}']['alto'][1], **{**com, 'zoc_h': ZOC - O.cat[f'{TURQUESA}_part{k}']['suelo'], **q})  # noqa: E731
    # el zócalo de estos cuatro lo pone pz_v_este (faja turquesa hasta los alféizares, de un solo tono)
    a, c, d, e = T(18, puerta='e', zoc=None), T(20, puerta='e', zoc=None), T(21, puerta=[(94.2, 5.5)], zoc=None), T(23, puerta='e', zoc=None)
    T(22, balcon='e'), T(19, balcon='e')
    T(4, caras='', balcon='', color='#dfe3e2'), T(2, caras='', balcon='', color='#dfe3e2')
    for k in range(9, 18):                                    # castilletes metidos en el cuerpo
        if f'{TURQUESA}_part{k}' in O.cat:
            T(k, caras='', balcon='', peto=.10)
    T(6, caras='s', balcon='s')
    bajo = dict(color='#e9e4d6', zoc=OCRE, zoc_h=.6, carp='#d8dcdc')
    y3, y7 = (O.cat[f'{TURQUESA}_part{k}']['suelo'] for k in (3, 7))
    # el horno de pan se cruza de la calle al callejón: es la segunda vía del pasillo del extremo este
    f = O.parte(TURQUESA + '_part3', CUB_3 - y3, peto=.34, azotea=True, caras='', **bajo,
                extra=[(p, 'x', w, 0.0, h, dict(color='#d9dcdb')) for p, w, h in PUERTAS_H] + [((88.4, 36.57), 'y', 2.0, .75, 1.75, dict(color='#d9dcdb', lum=90.0)), ((92.6, 36.57), 'e', 3.0, None, 2.4, dict(luz=False))],
                interior=dict(muro=.26, techo=TECHO_H, mat='mp_revoco', pared=K.enf('#efe8d8'), cielo=K.enf('#ece7da'), tinte_suelo=(1.05, 1.0, .94, 1)))
    O.luego(_horno, f)
    O.parte(TURQUESA + '_part7', CUB_7 - y7, peto=0.0, azotea=True, n=2, pb=3.0, caras='o', paso=3.2, **bajo)
    corta = [(.45, 6.0), (6.5, -.45)]
    for q, i, us in ((a, (93.2, -24), corta), (c, (90.5, -8), corta), (d, (86.0, 9.5), [(.5, -.4)]), (d, (87.9, 1.8), [(.4, -.4)]), (e, (88.4, 27.0), [(.4, -.4)])):
        O.luego(_balcones_t, q, i, us)
    for q in (a, c, d, e):
        O.luego(_banda, q)
    O.luego(_escalera_turquesa)
    O.luego(_subida_callejon)


def _balcones_t(O, c, cara, tramos, vuelo=1.10, alto=1.0):
    """Balcones de losa blanca y antepecho de chapa turquesa bien pintada, con pasamanos y montantes."""
    B, pared, canto = O.B, K.pint(BANDA), (1.5, 1.47, 1.4, 1)
    i, _ = O.cerca(c, cara)
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    for pl in (1, 2, 3, 4):
        y = c.y + c.pb + (pl - 1) * c.piso
        for u0, u1 in tramos:
            u0, u1 = (W + u0 if u0 < 0 else u0), (W + u1 if u1 <= 0 else u1)
            B.box_frame('mp_hormigon', fr, u0, u1, y - .18, y, 0, vuelo, canto, 'lm', 'ftblr')
            B.box_frame('mp_chapa', fr, u0, u1, y + .06, y + alto - .05, vuelo - .09, vuelo - .05, pared, 'lm', 'fkb')
            for a, e in ((u0 + .02, u0 + .06), (u1 - .06, u1 - .02)):
                B.box_frame('mp_chapa', fr, a, e, y + .06, y + alto - .05, 0, vuelo - .09, pared, 'vc', 'lrb')
            B.box_frame('flat', fr, u0, u1, y + alto - .05, y + alto, vuelo - .11, vuelo - .02, K.liso('#dcdcd6', .4), 'vc', 'ftkblr')
            for a, e in ((u0, u0 + .08), (u1 - .08, u1)):
                B.box_frame('flat', fr, a, e, y + alto - .05, y + alto, 0, vuelo - .11, K.liso('#dcdcd6', .4), 'vc', 'lrtb')
            m = max(1, int((u1 - u0) / 1.35 + .5))
            for k in range(1, m):
                x = u0 + (u1 - u0) * k / m
                B.box_frame('flat', fr, x - .02, x + .02, y, y + alto - .05, vuelo - .05, vuelo - .035, K.liso('#dcdcd6', .4), 'vc', 'frl')


def _horno(O, c):
    """Horno de pan: mostrador a la calle, obrador detrás con el horno, la mesa y los carros de bandejas, y paso libre pegado a la pared del callejón."""
    B, ctx, y = O.B, O.ctx, c.y
    for p, w, _ in PUERTAS_H:
        i, u = O.cerca(c, p)
        fr, L = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        umbral(B, ctx, fr, u - w / 2, u + w / 2, y)
    i, u = O.cerca(c, (87.4, 36.57))
    fr, L = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    B.box_frame('mp_chapa', fr, u - 3.0, u + 3.0, y + 2.62, y + 3.24, 0, .12, K.pint('#8a5a2f'), 'lm', 'ftblr')     # el nombre y la luz, en pz_v_este.py
    g = lambda x, z: marco_xz((x, z), (1, 0), y)  # noqa: E731
    mad, inox = (1.7, 1.40, 1.05, 1), K.pint('#c3c8c8')
    caja(B, 'mp_madera', g(88.0, 34.0), -1.3, 1.7, 0, 1.05, -.34, .34, mad, 'frltk', ctx=ctx, cubre='fk', sup='wood')
    B.box_frame('flat', g(88.0, 34.0), -1.36, 1.76, 1.05, 1.09, -.40, .40, K.liso('#e8e2d4', .3), 'vc', 'frltkb')
    caja(B, 'mp_madera', g(88.6, 32.2), -1.6, .9, 0, 2.05, -.18, .18, mad, 'krl', ctx=ctx, sup='wood')            # estantería de los panes: baldas y género, en pz_v_este.py
    caja(B, 'mp_chapa', g(87.0, 28.7), -.55, .55, 0, 1.95, -.95, .95, inox, 'frltk', ctx=ctx, cubre='l', sup='metal')     # horno de pisos
    for v in (.55, 1.0, 1.45):
        B.box_frame('emit' if ctx.noche else 'flat', g(87.0, 28.7), -.565, -.55, v, v + .22, -.70, .70, (1.0, .52, .18, .30) if ctx.noche else K.liso('#3a2a1e', .4), 'nb' if ctx.noche else 'vc', 'l')
    caja(B, 'mp_chapa', g(86.3, 31.2), -.45, .45, 0, .92, -.75, .75, inox, 'frltk', ctx=ctx, cubre='lrf', sup='metal')     # mesa de amasar
    luminarias(B, ctx, [(85.4, 34.6), (89.4, 35.2), (85.3, 30.2), (85.6, 26.2)], y + TECHO_H, 3600, 2500, 'local', 1.3, (1.0, 0.0), .28)
    B.probes.append((85.2, y + 1.5, 32.5))


def _banda(O, c):
    """Banda turquesa en la coronación."""
    for _, fr, W, tr in c.visto:
        for u0, u1, base in tr:
            if u1 - u0 > .8:
                quad(O.B, c.mat, fr, u0, c.cima - .95, u1, c.cima - .06, .012, K.enf(BANDA), 'lm')


def _et(e, t):
    return E_O[0] + E_E[0] * e + E_T[0] * t, E_O[1] + E_E[1] * e + E_T[1] * t


def _escalera_turquesa(O):
    """Del callejón al 2.º piso: dos tramos por planta pegados al testero y una galería en L que mira al oeste y sigue hasta el fondo."""
    B, ctx = O.B, O.ctx
    sue, col, tur = (1.25, 1.22, 1.16, 1), K.enf(HUESO), K.enf(BANDA)
    b.tapa(B, 'mp_terrazo', [HUECO], lambda x, z: np.minimum(E_Y[0], O.ctx.suelo(x, z) + .02), (.95, .93, .9, 1), 'lm', paso=1.2)
    y0 = O.suelo(*_et(E_PIE - .5, .8))
    ta, tb = .05 + E_ANCHO / 2, .15 + 1.5 * E_ANCHO
    pt = 2 * E_ANCHO + .25                                    # t donde acaba la escalera y empieza el pasillo
    A = lambda e, t, y: (_et(e, t)[0], y, _et(e, t)[1])  # noqa: E731
    dentro, vuelta = E_E, (-E_E[0], -E_E[1])
    for k in (0, 1):
        ya, yb = (y0, E_Y[1], E_Y[2])[k:k + 2]
        ym, n = (ya + yb) / 2, int(math.ceil((yb - ya) / 2 / .192))
        em = E_PIE + E_HUELLA * (n - 1)
        escalera(B, _et(E_PIE, ta), dentro, E_ANCHO, ya, ym, E_HUELLA, col=sue, n=n)
        fin = min(em + E_MESETA, 7.04)
        losa(B, [[_et(em, 0), _et(fin, 0), _et(fin, pt), _et(em, pt)]], ym, .16, col=sue)
        escalera(B, _et(em, tb), vuelta, E_ANCHO, ym, yb, E_HUELLA, col=sue, n=n)
        gal = [HUECO[0], _et(E_PIE, 0), _et(E_PIE, pt), _et(6.98, pt), HUECO[3], HUECO[4]]
        losa(B, [gal], yb, .18, col=sue)
        baranda(B, [A(E_PIE, .10 + E_ANCHO, ya), A(em, .10 + E_ANCHO, ym)], .95, BANDA)
        baranda(B, [A(em, pt, ym), A(fin, pt, ym)], 1.05, BANDA)
        baranda(B, [A(E_PIE + .05, pt + .03, yb), A(6.95, pt + .03, yb)], 1.05, BANDA)
        baranda(B, [A(E_PIE, .06, yb), A(E_PIE, .10 + E_ANCHO, yb)], 1.05, BANDA) if k else None
        a, e = HUECO[0], HUECO[4]                             # antepecho hacia la calle
        d = (e[0] - a[0], e[1] - a[1])
        p = lambda s, w=.10: (a[0] + d[0] * s + w, yb, a[1] + d[1] * s)  # noqa: E731, B023
        baranda(B, [p(0), p(1)], 1.05, BANDA, macizo=('mp_enfoscado', tur))
        celosia(B, p(0)[::2], p(1)[::2], yb, 2.6, desde=1.05, huecos=[(math.hypot(*d) * .40, math.hypot(*d) * .60, 1.05)])
        for s in (.15, .38, .62, .85):
            q = p(s, .62)
            ctx.cover.append(dict(p=[round(q[0], 2), round(yb, 2), round(q[2], 2)], n=[1.0, 0.0, 0.0], h=1.05))
        for t in (4.10,):                                      # puertas de los pisos, al fondo del pasillo
            q = marco_xz(_et(6.86, t + .5), (-E_T[0], -E_T[1]), yb)
            B.box_frame('mp_metal_pintado', q, 0, .95, 0, 2.08, -.03, .03, K.pint('#5b3a26'), 'vc', 'fktlr')
    for q in (HUECO[0], HUECO[4]):                            # pilares del borde y cubierta
        x, z = q[0] + .16, q[1] + (.20 if q is HUECO[0] else -.20)
        s = O.suelo(x, z)
        B.obox('mp_enfoscado', (x, s - .3, z), (.30, E_CUB - s + .2, .30), .0, col, 'lm', 'frlk')
        B.collider_obox([x, s - .3, z], [.30, E_CUB - s, .30], 0, 'plaster')
    losa(B, [HUECO], E_CUB, .22, col=(1.45, 1.42, 1.36, 1))
    if ctx.noche:
        import fotometria as F
        for y in (E_Y[0], E_Y[1], E_Y[2]):
            x, z = _et(1.5, 2.6)
            F.interior(ctx, (x, y + 2.35, z), 'portal', 900, 3000)
            B.obox('emit', (x, y + 2.62, z), (.3, .06, .3), .26, (1.0, .82, .58, .16), 'nb', 'frlkb')
    B.probes.append((_et(1.2, 3)[0], E_Y[2] + 1.5, _et(1.2, 3)[1]))


def _subida_callejon(O):
    """Segunda subida: escalera de hierro del callejón a la cubierta del local (24,90) y otra corta a la del cuerpo de detrás, a ras del 2.º piso."""
    B, ctx = O.B, O.ctx
    col, an, hu = K.pint('#5f8f9a'), HIERRO_3['ancho'], HIERRO_3['huella']
    xw = lambda z: 83.45 + (83.96 - 83.45) * (36.57 - z) / (36.57 - 23.77)  # noqa: E731
    zp, w = HIERRO_3['z'], .06 + an / 2
    g, top = O.suelo(xw(zp) - w, zp + .3), CUB_3 + .34 + .04
    n = int(math.ceil((top - g) / .175))
    L = hu * (n - 1)
    d = (xw(zp - 1) - xw(zp), -1.0)
    escalera(B, (xw(zp) - w, zp), d, an, g, top, hu, 'mp_metal_pintado', col, n=n, zanca=.10)
    z0, z1 = zp - L, zp - L - HIERRO_3['meseta']
    losa(B, [[(xw(z0) - .04 - an, z0), (xw(z0) + .02, z0), (xw(z1) + .02, z1), (xw(z1) - .04 - an, z1)]], top, .10, 'mp_metal_pintado', col, sup='metal')
    q = lambda z, y: (xw(z) - .06 - an, y, z)  # noqa: E731
    baranda(B, [q(zp, g), q(z0, top), q(z1, top), (xw(z1) - .02, top, z1)], 1.0, BANDA)
    pantalla(B, [q(z0 + L * .4, g + (top - g) * .6), q(z0, top), q(z1, top), (xw(z1) - .05, top, z1)])
    for z in (z0 - .08, z1 + .08):
        x = xw(z) - an
        s = O.suelo(x, z)
        B.obox('mp_metal_pintado', (x, s - .1, z), (.09, top - s, .09), 0, col, 'vc', 'frlk')
        B.collider_obox([x, s - .1, z], [.1, top - s, .1], 0, 'metal')
    caja(B, 'mp_hormigon', marco_xz((xw(z1) + .25, z1), (0, 1), CUB_3), .05, HIERRO_3['meseta'] - .05, 0, .20, -.75, 0, (1.4, 1.38, 1.3, 1), 'frltk', 'vc', sup='concrete')
    # de la cubierta del local a la de detrás
    m = int(math.ceil((CUB_7 - CUB_3) / .175))
    p, dd = (86.40, 24.56), (.33, -.95)                        # el pie, despegado del peto y de la meseta de hierro
    pie = (p[0] - dd[0] * hu * (m - 1), p[1] - dd[1] * hu * (m - 1))
    escalera(B, pie, dd, 1.60, CUB_3, CUB_7, hu, 'mp_metal_pintado', col, n=m, zanca=.10)
    for s in (-1, 1):
        o = (dd[1] * -.81 * s, dd[0] * .81 * s)
        baranda(B, [(pie[0] + o[0], CUB_3, pie[1] + o[1]), (p[0] + o[0], CUB_7, p[1] + o[1])], .95, BANDA)
    # barandillas de la cubierta de detrás (menos la llegada) y coberturas
    y = CUB_7
    baranda(B, [(84.22, y, 19.95), (84.08, y, 23.70), (85.58, y, 24.26)], 2.30, BANDA, macizo=('mp_enfoscado', K.enf(BANDA)))
    baranda(B, [(87.22, y, 24.86), (87.72, y, 25.0), (88.35, y, 22.85), (89.40, y, 23.2)], 1.05, BANDA, tope=1.4)      # detrás hay un patio de luces sin salida: no se salta
    # reja sobre el patio de luces, a ras del peto de la cubierta baja: abajo no hay salida
    losa(B, [[(88.41, 22.94), (89.47, 23.30), (88.46, 27.00), (87.36, 26.67)]], CUB_3 + .34, .08, 'mp_metal_pintado', col, sup='metal')
    caja(B, 'mp_enfoscado', marco_xz((86.4, 21.9), (.954, .301), y), -.9, .9, 0, 1.75, -.5, .5, K.enf(HUESO), 'frltk', ctx=ctx, cubre='frlk', sup='plaster')
    # pantallas en la cubierta baja: al oeste, menos la llegada de la escalera de hierro, que tiene un biombo delante; y al sur
    r = lambda z, w: (xw(z) + w, z)  # noqa: E731
    for p_, q_ in ((r(36.5, .02), r(z0 + .10, .02)), (r(z1 - .10, .02), r(24.6, .02)), (r(z0 + 1.3, 2.1), r(z1 - 1.3, 2.1)), (r(36.53, .02), (95.2, 36.53))):
        celosia(B, p_, q_, CUB_3)
    for x, z, a in ((88.0, 29.4, .3), (92.4, 34.6, 0.0), (86.0, 33.6, .1)):
        caja(B, 'mp_metal_pintado', marco_xz((x, z), (math.cos(a), math.sin(a)), CUB_3), -.9, .9, .1, 1.05, -.45, .45, K.pint('#aeb4b5'), 'frltk', ctx=ctx, cubre='fk', sup='metal')


EDIFICIOS = {FARMACIA: farmacia, TURQUESA: turquesa}
