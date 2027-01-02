"""Lo que se ve hacia el nordeste: el ladrillo naranja con piscina (7525706), el beige alto (7525711), el crema de persianas marinas (7525202), los de detrás y la urbanización blanca del cabo, entera."""
import math

from . import base as b
from . import cl_edif_comun as E
from .cl_edif_comun import t, flat, caja, quad, quad_h

CASAS = ('7525713CF2472N', '7525705CF2472N', '7525704CF2472N', '7525702CF2472N', '7525701CF2472N')


def declara(O):
    _naranja(O)
    _beige(O)
    _marino(O)
    _detras(O)
    _blancas(O)


def _naranja(O):
    lad, cr = '#b0592f', '#eee2c9'
    c = O.cuerpo('7525706_a', [(1.5, 4.8), (12.9, .7), (23.6, 29.5), (9.7, 34.5)], det=1, y=17.7, alto=16.7, n=6, pb=3.0, piso=2.75, peto=1.0, color=lad, mat='mp_ladrillo', caras='', sucio=0, carp='#ece6d8', persiana='#eee6d2')
    d = O.cuerpo('7525706_b', [(20.7, -2.1), (35.0, 7.5), (30.0, 14.4), (14.2, 4.2), (12.9, .7)], det=1, y=17.7, alto=16.7, n=6, pb=3.0, piso=2.75, peto=1.0, color=lad, mat='mp_ladrillo', caras='', sucio=0, carp='#ece6d8', persiana='#eee6d2')
    E.viviendas(O, c, 'e', 5.6, (0, 1, 2, 3, 4, 5), 2.4, 1.2)
    E.viviendas(O, c, 's', 5.0, (1, 2, 3, 4, 5), 2.2, 1.1)
    E.viviendas(O, c, 'o', 6.0, (1, 2, 3, 4, 5), 2.2, 1.1)
    E.viviendas(O, d, 's', 5.6, (0, 1, 2, 3, 4, 5), 2.4, 1.2)
    E.viviendas(O, d, 'e', 5.0, (1, 2, 3, 4, 5), 2.2, 1.1)

    def viste(O):
        k = dict(tipo='macizo', alto=.95, col=cr, canto=cr, toldos=.35, toldo_col='#c77b3b', rayas='#efe3c9', vida=.6, losa=.22)
        E.galeria(O, c, 'e', [(.3, -.3)], (1, 2, 3, 4, 5), 1.5, separa=5.6, **k)
        E.galeria(O, c, 's', [(.3, -.3)], (1, 2, 3, 4, 5), 1.4, separa=5.0, **k)
        E.galeria(O, c, 'o', [(.3, -.3)], (1, 2, 3, 4, 5), 1.2, separa=6.0, **{**k, 'det': 2})
        E.galeria(O, d, 's', [(2.0, -.3)], (1, 2, 3, 4, 5), 1.5, separa=5.6, **k)
        E.galeria(O, d, 'e', [(.3, -.3)], (1, 2, 3, 4, 5), 1.3, separa=5.0, **k)
        for q, cs in ((c, 'eso'), (d, 'se')):
            for a in cs:
                fr, W = O.pano(q, a)
                caja(O.B, 'mp_enfoscado', fr, 0, W, q.cima - .28, q.cima + .03, 0, .08, t('mp_enfoscado', cr), 'ftb', 'vc')
        E.caseton(O, c, 11.0, 15.0, 4.2, 5.0, 2.7, -.35, cr)
        E.caseton(O, d, 24.5, 5.8, 5.0, 4.0, 2.7, -.6, cr)
        E.trastos(O, c, 4, antenas=2)
        # la piscina del jardín, entre el edificio y el borde
        B = O.B
        P = [(27.5, 22.0), (37.0, 18.5), (39.0, 24.0), (29.5, 27.5)]
        y = O.suelo(33, 23)
        b.tapa(B, 'flat', [P], y + .04, flat('#4fb0b8', .06), 'vc')
        for p, q in zip(P, P[1:] + P[:1]):
            fr, W = b.marco(p, q)
            caja(B, 'mp_hormigon', fr, -.35, W + .35, y - .3, y + .12, 0, .4, t('mp_hormigon', '#d9cdb8'), 'ftkrl', 'vc')
    O.luego(viste, _ref='7525706')


def _beige(O):
    col, cl = '#d2c3a8', '#e9dfca'
    R = [(-22.0, -7.2), (-27.3, -7.2), (-27.3, -11.4), (-22.0, -11.4), (-22.0, -33.4), (-27.3, -33.4), (-27.3, -38.0), (-15.0, -38.0), (-14.9, -33.8), (-11.2, -33.8), (-11.3, -26.7), (-9.3, -26.7), (-9.3, -18.0), (-11.3, -18.0), (-11.3, -11.4), (-15.1, -11.3), (-15.2, -7.2)]
    c = O.cuerpo('7525711_torre', R, det=1, y=17.9, alto=18.0, n=6, pb=3.1, piso=2.95, peto=.9, color=col, caras='', sucio=0, carp='#e4e0d4', persiana='#d9cdb4')
    for p, L in (((-18.6, -7.2), 12.1), ((-10.3, -22.3), 8.7), ((-11.3, -14.5), 6.6), ((-11.3, -30.0), 7.1), ((-24.6, -11.4), 5.3)):
        n = max(1, int(L / 4.3))
        O.hueco(c, p, [L * (i + .36) / n for i in range(n)], 'b', 2.1, pisos=(1, 2, 3, 4, 5))
        O.hueco(c, p, [L * (i + .82) / n for i in range(n)], 'v', 1.0, pisos=(1, 2, 3, 4, 5))
    O.hueco(c, (-27.3, -9.3), [2.1], 'v', 1.2, pisos=(1, 2, 3, 4, 5))
    O.hueco(c, (-22.0, -22.0), lambda W: [W * (i + .5) / 6 for i in range(6)], 'v', 1.3, pisos=(0, 1, 2, 3, 4, 5))
    O.hueco(c, (-27.3, -35.7), [1.2, 3.4], 'v', 1.1, pisos=(1, 2, 3, 4, 5))
    for nombre, r in (('p1', [(-31.5, 1.0), (-31.4, -4.0), (-10.3, -4.2), (1.2, -4.7), (-8.0, .1), (-12.4, 1.2)]), ('p3', [(.2, -8.8), (9.7, -29.2), (14.1, -27.1), (4.8, -6.9)])):
        O.cuerpo('7525711_' + nombre, r, det=2, y=17.8, alto=2.2, peto=.3, color=cl, caras='', choca=False)

    def viste(O):
        k = dict(tipo='macizo', alto=.95, col=cl, canto=cl, toldos=.3, toldo_col='#8a6a45', vida=.5)
        E.galeria(O, c, (-18.6, -7.2), [(.2, -.2)], (1, 2, 3, 4, 5), 1.3, separa=6.0, **k)
        E.galeria(O, c, (-10.3, -22.3), [(.1, -.1)], (1, 2, 3, 4, 5), 1.2, separa=4.3, **k)
        for p in ((-11.3, -14.5), (-11.3, -30.0)):
            E.galeria(O, c, p, [(.1, -.1)], (1, 2, 3, 4, 5), 1.9, **k)
        E.galeria(O, c, (-24.6, -11.4), [(0, -.1)], (1, 2, 3, 4, 5), 1.2, **{**k, 'det': 2})
        E.caseton(O, c, -17.0, -23.0, 5.0, 6.0, 2.8)
        E.trastos(O, c, 6, antenas=3)
    O.luego(viste, _ref='7525711')


def _marino(O):
    col, mar = '#ece0c6', '#33477a'
    c = O.cuerpo('7525202_cuerpo', [(-62.8, -34.3), (-47.8, -31.9), (-47.9, -23.4), (-50.6, -23.4), (-50.7, -17.5), (-57.0, -15.7), (-62.0, -15.7)], det=1, y=18.0, alto=11.4, n=4, pb=3.0, piso=2.8, peto=.95, color=col, caras='', sucio=0, carp='#e8e6de', persiana=mar)
    i = [O.cerca(c, p)[0] for p in ((-47.8, -27.5), (-50.6, -20.5), (-53.8, -16.6), (-59.5, -15.7))]
    O.hueco(c, i[0], [2.2, 6.2], 'b', 2.1, pisos=(1, 2, 3), baja=.35)
    O.hueco(c, i[1], [2.9], 'b', 2.1, pisos=(1, 2, 3))
    O.hueco(c, i[2], [1.7, 4.8], 'v', 1.3, pisos=(1, 2, 3))
    O.hueco(c, i[3], [2.5], 'b', 2.2, pisos=(1, 2, 3))

    def viste(O):
        k = dict(tipo='mixto', alto=1.0, col=col, canto='#f3ead6', toldos=.3, toldo_col=mar, rayas='#efe9da', vida=.6)
        for a, v in ((i[0], 1.3), (i[1], 1.2), (i[3], 1.3)):
            E.galeria(O, c, a, [(.1, -.1)], (1, 2, 3), v, **k)
        B, y = O.B, c.alero                                                        # pérgola blanca del ático
        bl = t('mp_enfoscado', '#f3efe4')
        for x in (-57.5, -53.4, -49.3):
            for z in (-30.5, -25.0):
                B.obox('mp_enfoscado', (x, y, z), (.22, 2.5, .22), 0, bl, 'vc', 'frlk')
        for q in range(12):
            B.obox('mp_enfoscado', (-53.4, y + 2.5, -31.0 + .55 * q), (9.4, .16, .09), 0, bl, 'vc', 'frlkb')
        E.caseton(O, c, -59.0, -25.0, 4.0, 5.0, 2.6)
    O.luego(viste, _ref='7525202')


def _detras(O):
    """Segunda fila: se ven por encima de las tapias y entre los de delante."""
    g = dict(det=2, caras='seno', choca=False, carp='#e4e0d4')
    c = O.cuerpo('7525206_a', [(-92.0, -33.0), (-79.5, -33.1), (-77.3, -23.4), (-77.3, -11.0), (-92.0, -11.0)], y=19.5, alto=11.9, n=4, pb=3.0, piso=2.9, peto=.9, color='#ecdcbc', paso=3.3, persiana='#d8c7a2', **{**g, 'caras': 'on'})
    E.viviendas(O, c, 's', 4.8, (1, 2, 3), 2.2, 1.1)
    E.viviendas(O, c, 'e', 4.8, (1, 2, 3), 2.2, 1.1)
    a = O.cuerpo('7525201_a', [(-46.5, -47.9), (-62.2, -48.5), (-62.1, -58.0), (-46.5, -59.0)], y=16.3, alto=12.6, n=4, pb=3.1, piso=2.9, peto=.9, color='#d3a866', paso=3.0, persiana='#efe6d2', **g)
    O.cuerpo('7525209_a', [(-70.6, -44.6), (-86.8, -44.9), (-86.7, -56.0), (-70.5, -57.2)], y=18.0, alto=9.3, n=3, pb=3.0, piso=2.9, peto=.8, color='#e6dfd0', paso=3.2, persiana='#8a6a4c', **g)
    O.cuerpo('7525712_a', [(18.3, -30.0), (12.5, -27.5), (10.5, -31.6), (16.7, -34.0)], y=17.4, alto=4.2, n=1, peto=.4, color='#e9e2d2', paso=3.0, persiana='#8a6a4c', **g)

    def viste(O):
        k = dict(tipo='macizo', alto=.95, col='#d98f52', canto='#f0e4ca', toldos=.25, toldo_col='#c98a4a', vida=.4, det=2)
        E.galeria(O, c, 's', [(.2, -.2)], (1, 2, 3), 1.3, separa=4.8, **k)
        E.galeria(O, c, 'e', [(.2, -.2)], (1, 2, 3), 1.3, separa=4.8, **k)
        fr, W = O.pano(a, 'e')                                                      # los ojos de buey del ocre
        for pl in range(1, 4):
            for u in (W * .25, W * .75):
                O.B.cylinder('flat', fr.p(u, O.piso(a, pl) + .6, .012), .42, .03, 12, flat('#efe6d2', .5), 'vc', (False, True), axis=fr.W)
        E.trastos(O, c, 3, 2)
        E.trastos(O, a, 2, 2)
    O.luego(viste, _ref='7525206')


# ------------------------------------------------------------------------------------------------ urbanización blanca
def _blancas(O):
    """Cinco hileras de casas blancas de dos plantas con torreones de tres: revoco blanco, teja a cuatro aguas, arcos hacia el mar, balaustres y chimeneas altas."""
    for ref in CASAS:
        for p in O.cat.values():
            if not p['id'].startswith(ref) or p['m2'] < 19 or p['plantas'] < 1:
                continue
            r = b.azar('blanca', p['id'])
            alto = (3.0 if p['plantas'] < 2 else 5.9 if p['plantas'] == 2 else 8.4) + r.uniform(-.15, .2)
            c = O.cuerpo(p['id'], O.anillo(p['id']), det=2, y=p['suelo'], alto=alto, n=max(1, p['plantas']), pb=2.95, piso=2.75, teja='cuatro', vuelo=.32, pend=.36, color='#f3f0e8', caras='', carp='#3b2a22', persiana='#4b3528', choca=False, sucio=0)
            n = len(c.ring)
            for i in range(n):
                a, e = c.ring[i], c.ring[(i + 1) % n]
                W = math.dist(a, e)
                if W < 1.9:
                    continue
                nx, nz = (e[1] - a[1]) / W, -(e[0] - a[0]) / W
                mar = nx * .75 + nz * .65 > .35                                     # mira a la cala o al mar
                if mar and W > 3.2:
                    O.hueco(c, i, [W * .5], 'h', min(3.6, W - 1.0), 2.2, (0,), .05, fondo=1.1, dentro='#b9b2a3')
                    if c.n > 1:
                        O.hueco(c, i, [W * .5], 'b', min(1.8, W - 1.4), 2.05, tuple(range(1, c.n)), persiana=None if r.random() < .5 else '#4b3528')
                else:
                    O.hueco(c, i, [W * .5] if W < 4.4 else [W * .28, W * .72], 'v', .95, 1.1, tuple(range(c.n)))
                c.__dict__.setdefault('mar', []).append((i, W)) if mar and W > 3.2 else None
            O.luego(_casa, c, _ref=ref[:7])


def _casa(O, c):
    B = O.B
    r = b.azar('casa', c.id)
    for i, W in getattr(c, 'mar', ()):
        fr, _ = O.pano(c, i)
        if not O.tramos(c, fr, W):
            continue
        a = min(3.6, W - 1.0) / 2
        for pl in range(1, c.n):
            y = O.piso(c, pl)
            caja(B, 'mp_enfoscado', fr, .25, W - .25, y - .16, y, 0, 1.25, t('mp_enfoscado', '#f3f0e8'), 'ftblr', 'vc')
            E.antepecho(B, fr, .25, W - .25, y, 1.23, 'balaustre', .9, '#f3f0e8', 2, None, 'lr', 1.2)
        # el arco: dos enjutas blancas que redondean el hueco de abajo
        v1 = c.y + 2.25
        u = W / 2
        for s in (-1, 1):
            P = [(u + s * a, v1 - .62)] + [(u + s * a * math.cos(q), v1 - .62 + .6 * math.sin(q)) for q in (.35, .75, 1.15, 1.571)] + [(u + s * a, v1 + .01)]
            Q = [fr.p(*p, .006) for p in P]
            B.quad_uv('mp_enfoscado', Q if s < 0 else Q[::-1], [(p[0], p[1]) for p in (P if s < 0 else P[::-1])], c.tinte, 'vc')
    if r.random() < .55:
        x = sum(q[0] for q in c.ring) / len(c.ring) + r.uniform(-1, 1)
        z = sum(q[1] for q in c.ring) / len(c.ring) + r.uniform(-1, 1)
        E.chimenea(B, x, z, c.alero + .3, c.alero + r.uniform(2.1, 2.7), .58, .58, giro=math.atan2(c.ring[1][1] - c.ring[0][1], c.ring[1][0] - c.ring[0][0]) * -1)
