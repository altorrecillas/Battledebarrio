"""Motor de los edificios de las calas: el de la plaza (pz_edif_comun.Obra) con ventanas, balcones y portales de día.

    O = Obra(B, ctx)
    c = O.parte('7423306CF2472S_part1', alto=14.6, n=5, color='#e9dfc8', det=0)   # det: 0 cerca (menos de 25 m), 1 a media distancia, 2 lejos
    O.hueco(c, 'n', 2.0, 'v', 1.4, pisos=(1, 2, 3))                               # el mismo hueco en varias plantas
    O.luego(galeria, c, 'n', [(0, 0)], pisos=(1, 2, 3), vuelo=1.3, tipo='barrotes')

Las cotas, los marcos y las caras, como en pz_edif_comun: v es la cota sobre el mar y u va de izquierda a derecha visto desde fuera. Lo que se
pone aquí por encima del muro no quita sitio jugable: a menos de 2,2 m del suelo nada sale más de 30 cm de la pared.
"""
import math

import numpy as np

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_viste as V

MEDIA = {'mp_ondulada': (.7041, .6999, .6803), 'mp_ladrillo': (.2368, .1574, .1149), 'mp_hormigon': (.2652, .2553, .2330), 'mp_piedra': (.3258, .2519, .1705), 'mp_rasilla': (.3347, .0906, .0459),
         'mp_teja': (.3372, .1284, .0726), 'mp_enfoscado': (.6688, .6638, .6488), 'mp_lona': (.7103, .7073, .6934), 'mp_chapa': (.7318, .7280, .7158), 'mp_terrazo': (.3752, .3368, .2836),
         'mp_tabla': (.6659, .6550, .6287), 'mp_madera': (.2204, .1364, .0810), 'mp_tierra': (.3445, .2766, .1910), 'mp_azulejo': (.7353, .7325, .7153), 'mp_grava': (.3700, .2459, .1352),
         'mp_pintado': (.6699, .6649, .6499), 'mp_bloque_pintado': (.5814, .5724, .5514), 'mp_canizo_viejo': (.3810, .2621, .1308)}
CAL, GRIS, NEGRO = '#f0ece2', '#b9b5aa', '#26282b'
VIDRIOS = (.45, .5, .6, .65, .72, .3, .1, .2, .15)


def t(mat, c, k=1.0, a=1.0):
    """Tinte que lleva `mat` al color '#rrggbb' (en «flat», el color tal cual y a = rugosidad)."""
    r = b.hexa(c)
    m = MEDIA.get(mat, (1, 1, 1))
    if mat in ('mp_enfoscado', 'mp_pintado'):                      # el sol da de frente a las fachadas: un blanco de 0,85 se quema y pierde el grano; se para en 0,70
        lum = .2126 * r[0] + .7152 * r[1] + .0722 * r[2]
        k *= 1.0 if lum < .58 else (.58 + (lum - .58) * .40) / lum
    return (r[0] / m[0] * k, r[1] / m[1] * k, r[2] / m[2] * k, a)


flat = lambda c, rug=.55, k=1.0: t('flat', c, k, rug)  # noqa: E731
osc = C.gris


def quad(B, mat, fr, u0, v0, u1, v1, w, col, modo='lm', uv=None):
    """Paño en el plano w, mirando hacia fuera."""
    U = uv or [(fr.u0 + u0, v0), (fr.u0 + u1, v0), (fr.u0 + u1, v1), (fr.u0 + u0, v1)]
    B.quad_uv(mat, [fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)], U, col, modo)


def lamas(B, fr, u0, u1, v0, v1, w, col, paso=.045, modo='vc'):
    """Persiana de lamas tumbadas: la chapa ondulada girada, a `paso` metros por lama."""
    k = .0769 / paso
    B.quad_uv('mp_ondulada', [fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)], [(v0 * k, u0), (v0 * k, u1), (v1 * k, u1), (v1 * k, u0)], col, modo)


def caja(B, mat, fr, u0, u1, v0, v1, w0, w1, col, caras='frltb', modo='lm'):
    B.box_frame(mat, fr, u0, u1, v0, v1, w0, w1, col, modo, caras)


# ------------------------------------------------------------------------------------------------ huecos
def jambas(B, fr, h, p, col, alf=True, mat='mp_enfoscado'):
    L = [((h.u0, h.v0), (h.u0, h.v1)), ((h.u0, h.v1), (h.u1, h.v1)), ((h.u1, h.v1), (h.u1, h.v0))] + ([((h.u1, h.v0), (h.u0, h.v0))] if alf else [])
    for a, e in L:
        T = [(a[0], 0), (a[0], p), (e[0], p), (e[0], 0)] if a[1] == e[1] else [(0, a[1]), (p, a[1]), (p, e[1]), (0, e[1])]
        B.quad_uv(mat, [fr.p(*a, 0), fr.p(*a, -p), fr.p(*e, -p), fr.p(*e, 0)], T, col, 'vc')


def cerco(B, fr, u0, u1, v0, v1, w0, w1, g, col, det=0):
    """Marco visto de frente; de cerca, además, el canto de dentro."""
    for a, e, x, y, k in ((u0, u1, v0, v0 + g, 't'), (u0, u1, v1 - g, v1, 'b'), (u0, u0 + g, v0 + g, v1 - g, 'r'), (u1 - g, u1, v0 + g, v1 - g, 'l')):
        B.box_frame('flat', fr, a, e, x, y, w0, w1, col, 'vc', 'f' + (k if det == 0 else ''))


def ventana(B, fr, h, jam, carp, pers, det, r, fondo=.16, mat='mp_enfoscado', alf=CAL):
    """Ventana o balconera de correderas con persiana de lamas a la altura que toque. h.o: hojas, baja (0 a 1), que, color, persiana (None: sin ella)."""
    o, p = h.o, fondo
    W, H = h.u1 - h.u0, h.v1 - h.v0
    col = flat(o.get('color', carp), .45)
    jambas(B, fr, h, p, jam, det < 2 or h.tipo == 'v', mat)
    n = o.get('hojas') or (1 if W < .8 else 2 if W < 2.4 else 3 if W < 3.1 else 4)
    pers = o.get('persiana', pers)
    baja = o.get('baja', r.choice((0, 0, 0, 0, .12, .2, .35, .5, .7, 1.0, 1.0)) if pers else 0)
    que = r.choice(VIDRIOS)
    vt = h.v1 - H * baja
    if baja < .97:
        if det == 0:
            cerco(B, fr, h.u0, h.u1, h.v0, h.v1, -p, -p + .07, .05, col)
            a = (W - .10) / n
            for i in range(n):
                z = -p + (.045 if i % 2 == 0 else .015)
                u0, u1 = h.u0 + .05 + a * i - (.02 if i else 0), h.u0 + .05 + a * (i + 1) + (.02 if i < n - 1 else 0)
                cerco(B, fr, u0, u1, h.v0 + .05, h.v1 - .05, z - .03, z, .055, col)
                B.quad_uv('glass', [fr.p(x, y, z - .016) for x, y in ((u0 + .05, h.v0 + .1), (u1 - .05, h.v0 + .1), (u1 - .05, h.v1 - .1), (u0 + .05, h.v1 - .1))], [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)], (1, 1, 1, que), 'nb')
        else:
            quad(B, 'flat', fr, h.u0, h.v0, h.u1, h.v1, -p, col, 'vc')
            f = .06
            for i in range(n):
                u0, u1 = h.u0 + W * i / n + f, h.u0 + W * (i + 1) / n - f
                B.quad_uv('glass', [fr.p(x, y, -p + .02) for x, y in ((u0, h.v0 + f), (u1, h.v0 + f), (u1, h.v1 - f), (u0, h.v1 - f))], [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)], (1, 1, 1, que), 'nb')
    if baja:
        c = t('mp_ondulada', pers, r.uniform(.93, 1.03))
        m = 1 if det or W < 1.8 else 2
        for i in range(m):                                                         # en las balconeras, dos persianas a distinta altura
            x0, x1 = h.u0 + W * i / m + .02, h.u0 + W * (i + 1) / m - .02
            y = vt if i == 0 or baja > .97 else min(h.v1 - .08, max(h.v0, vt + r.uniform(-.3, .3)))
            lamas(B, fr, x0, x1, y, h.v1, -p + .085, c)
            if det < 2:
                B.box_frame('flat', fr, x0, x1, y - .035, y, -p + .078, -p + .10, flat(pers, .5, .8), 'vc', 'fb')
    if pers and det == 0:
        for u in (h.u0, h.u1 - .025):
            B.box_frame('flat', fr, u, u + .025, h.v0, h.v1, -p + .07, -p + .11, flat(pers, .5, .9), 'vc', 'frl')
    if h.tipo == 'v' and alf and not o.get('sin_alfeizar'):
        B.box_frame('mp_enfoscado', fr, h.u0 - .05, h.u1 + .05, h.v0 - .055, h.v0 + .004, -p if det == 0 else -.02, .05, K.enf(alf), 'vc', 'ftlrb' if det == 0 else 'ft')


def portal(O, c, fr, h, det=0):
    """Portal de finca: peldaño, puerta de aluminio y vidrio con su fijo, tirador, interfono, buzones por dentro del vidrio y placa de luz."""
    B, o, p = O.B, h.o, h.o.get('fondo', .55)
    W = h.u1 - h.u0
    jam = o.get('jamba', c.tinte)
    jambas(B, fr, h, p, jam, False, c.mat if c.mat == 'mp_ladrillo' and 'jamba' not in o else 'mp_enfoscado')
    alu = flat(o.get('color', '#8d8f90'), .38)
    caja(B, 'mp_terrazo', fr, h.u0 - (.12 if p < .2 else 0), h.u1 + (.12 if p < .2 else 0), h.v0 - .5, h.v0 + .01, -p, .03, t('mp_terrazo', '#b9ad9a'), 'ftlr', 'vc')
    hoja = min(1.05, W - .1)
    f = fr.sub(0, 0, -p)
    if c.choca:                                                                    # una tabla oscura detrás: por las juntas no pasa una bala
        quad(B, 'mp_tabla', f, h.u0, h.v0 - .02, h.u1, h.v1, -.012, t('mp_tabla', '#2b2926'), 'vc')
    for a, e in ((h.u0, h.u0 + hoja), (h.u0 + hoja, h.u1)):
        if e - a < .25:
            continue
        cerco(B, f, a, e, h.v0, h.v1, 0, .06, .06, alu, 0)
        if a == h.u0:
            cerco(B, f, a + .06, e - .06, h.v0 + .02, h.v1 - .5, .0, .05, .07, alu, 0)
            B.box_frame('flat', f, a + .06, e - .06, h.v1 - .5, h.v1 - .44, 0, .06, alu, 'vc', 'fb')
            B.tube('flat', [f.p(e - .14, h.v0 + .75, .05), f.p(e - .14, h.v0 + .78, .10), f.p(e - .14, h.v0 + 1.32, .10), f.p(e - .14, h.v0 + 1.35, .05)], .013, seg=5, color=K.ACERO)
        B.quad_uv('glass', [f.p(a + .05, h.v0 + .05, .012), f.p(e - .05, h.v0 + .05, .012), f.p(e - .05, h.v1 - .05, .012), f.p(a + .05, h.v1 - .05, .012)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .35), 'nb')
    K.rotulo(B, 'interfon', fr, h.u1 + .22, h.v0 + 1.42, .012, None, None, 0, trozo=9)
    if o.get('buzones', True):
        q = fr.sub(h.u1 + .42, h.v0 + .95)
        B.box_frame('flat', q, 0, .96, 0, .68, 0, .10, flat('#8b8e90', .4), 'vc', 'frltb')
        K.rotulo(B, 'bustia', q, .48, .34, .103, .9, .62, 0, trozo=9, dorso=False)
    V.aplique(O, fr, (h.u0 + h.u1) / 2, h.v1 + .22)


class Obra(C.Obra):
    def cuerpo(self, nombre, ring, det=1, base=None, **k):
        """base: cota donde arranca un cuerpo que no llega al suelo (encima de una planta baja que se levanta aparte)."""
        k.setdefault('sucio', .5 if det < 2 else 0)
        k.setdefault('carp', CAL)
        k.setdefault('persiana', '#e9e6dc')
        k.setdefault('choca', det == 0)
        c = super().cuerpo(nombre, ring, **k)
        if isinstance(c.color, str):
            c.tinte = t(c.mat, c.color)                                            # de día el color va tal cual: sin la saturación que pedía la noche
        c.det, c.base = det, base
        return c

    ahora = ''                                                                     # finca que se está levantando

    def levanta(self):
        """Como el de la plaza, diciendo en cada momento de qué finca es lo que se dibuja, y con un macizo oscuro dentro de cada cuerpo."""
        macizo, tareas = self._macizo, self.tareas

        def con(c):
            self.ahora = c.id[:7]
            macizo(c)
            nucleo(self, c)
            if c.det < 2 and c.base is None:                                       # al mapa de desgaste: pie salpicado y húmedo, y churretes por el paño
                for i, (p, q) in enumerate(zip(c.ring, c.ring[1:] + c.ring[:1])):
                    if math.dist(p[:2], q[:2]) > .6:
                        fr, W = b.marco(p, q, 0.0)
                        b.desgaste(self.B, fr, W, (c.id, i))
                        r = b.azar('churretes', c.id, i)
                        for _ in range(int(W / 2.2 + r.random())):
                            self.B.wear.append(dict(t='drip', p=fr.p(r.uniform(.2, W - .2), c.y + r.uniform(2.0, 5.5), 0.0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), w=r.uniform(.1, .7), L=r.uniform(.5, 1.6), k=r.uniform(.3, .65), s=r.randrange(1 << 20)))
        self._macizo = con

        def tarea(fn, a, k):
            ref = k.pop('_ref', '')

            def f(O, *aa, **kk):
                O.ahora = ref[:7]
                fn(O, *aa, **kk)
            return f, a, dict(k, _ref=ref)
        self.tareas = [tarea(*q) for q in tareas]
        super().levanta()
        del self._macizo

    def tramos(self, c, fr, W):
        q = super().tramos(c, fr, W)
        return q if getattr(c, 'base', None) is None else [(u0, u1, c.base if ba is None else ba) for u0, u1, ba in q]

    # ---------------------------------------------------------------- declarar huecos
    def piso(self, c, pl):
        """Cota del suelo de la planta pl (0 = la calle)."""
        return c.y + (0 if pl == 0 else c.pb + (pl - 1) * c.piso)

    def hueco(self, c, cara, u, tipo, an, alto=None, pisos=(0,), v0=None, **o):
        """El mismo hueco en varias plantas. u: metro, lista de metros o función(W) → lista. v0: sobre el suelo de la planta."""
        fr, W = self.pano(c, cara) if not isinstance(cara, tuple) else (None, None)
        i = self.arista(c, cara) if not isinstance(cara, tuple) else self.cerca(c, cara)[0]
        W = W or math.dist(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        v0 = v0 if v0 is not None else {'v': 1.0, 'b': .03, 'p': None}.get(tipo, 0.0)
        alto = alto or {'v': 1.25, 'b': 2.15, 'p': 2.35}.get(tipo, 2.4)
        for uu in (u(W) if callable(u) else u if isinstance(u, (list, tuple)) else [u]):
            for pl in pisos:
                c.extra = (*c.extra, (i, W + uu if uu < 0 else uu, tipo, an, None if v0 is None else self.piso(c, pl) - c.y + v0, alto, dict(o)))

    def _hueco(self, c, fr, W, h, grueso):
        o = h.o
        ml = c.mat if c.mat in ('mp_ladrillo', 'mp_piedra') else 'mp_enfoscado'
        jam = osc(c.tinte, .97)
        if h.tipo in 'vb':
            if c.choca and getattr(c, 'det', 1) == 0 and h.v0 < c.y + 2.4:         # a pie de calle, una tabla detrás del marco: por las juntas de la carpintería no pasa una bala
                quad(self.B, 'mp_tabla', fr, h.u0, h.v0, h.u1, h.v1, -o.get('fondo', .16) - .004, t('mp_tabla', '#2b2926'), 'vc')
            return ventana(self.B, fr, h, jam, c.carp, c.persiana, getattr(c, 'det', 1), h.r, mat=ml, fondo=o.get('fondo', .16))
        if h.tipo == 'p' and o.get('portal'):
            return portal(self, c, fr, h)
        if h.tipo == 'h':                                                          # hueco oscuro: soportal, garaje o loggia sin vista dentro
            p = o.get('fondo', 1.2)
            jambas(self.B, fr, h, p, jam, True, ml)
            return quad(self.B, 'mp_enfoscado', fr, h.u0, h.v0, h.u1, h.v1, -p, t('mp_enfoscado', o.get('dentro', '#8d877b')))
        return super()._hueco(c, fr, W, h, grueso)


def nucleo(O, c, dentro=.95):
    """Por las ventanas no pasa la luz: sin esto el sol cruza el edificio y pinta ventanas en la fachada de enfrente."""
    if c.interior or getattr(c, 'hueco_dentro', False) or len(c.ring) < 4:
        return
    try:
        R = b.desplaza(c.ring, -dentro, True)
    except (ValueError, ZeroDivisionError):
        return
    if b.area(R) < 6 or b.area(R) > b.area(c.ring):
        return
    y0, y1 = (c.base if getattr(c, 'base', None) is not None else c.y) + .1, c.alero - .25
    for p, q in zip(R, R[1:] + R[:1]):
        if math.dist(p, q) > .2:
            fr, W = b.marco(p, q)
            B = O.B
            B.quad_uv('flat', [fr.p(0, y0, 0), fr.p(W, y0, 0), fr.p(W, y1, 0), fr.p(0, y1, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)], flat('#3a3733', .9), 'nb')


def viviendas(O, c, cara, mod, pisos, b_=2.2, v_=1.1, margen=.3, bajo=False, alto=2.15, **o):
    """Ritmo de una fachada de pisos: en cada módulo de `mod` metros, una balconera y una ventana."""
    def us(k):
        def f(W):
            n = max(1, int((W - 2 * margen) / mod + .5))
            a = (W - 2 * margen) / n
            return [margen + a * (i + (k if i % 2 == 0 else 1 - k)) for i in range(n)]      # viviendas en espejo
        return f
    O.hueco(c, cara, us(.34), 'b', b_, alto, pisos, **o)
    if v_:
        O.hueco(c, cara, us(.80), 'v', v_, None, pisos, **o)


# ------------------------------------------------------------------------------------------------ antepechos y balcones
def antepecho(B, fr, u0, u1, y, w, tipo='macizo', alto=1.0, col='#f0ece2', det=1, remate=None, lados='', vuelta=1.2, y1=None):
    """Antepecho de u0 a u1 con la cara de fuera en w, sobre la cota y. tipo: macizo, barrotes, vidrio, chapa, mixto, balaustre o lamas.
    lados: 'l', 'r' o 'lr' para doblar por los extremos hasta la pared (vuelta metros). remate: color de la albardilla."""
    tr = [(fr, u0, u1, w)]
    if 'l' in lados:
        f = Frame(fr.p(u0, 0, 0), fr.W, fr.V, tuple(-q for q in fr.U))
        tr.append((f, max(0.0, w - vuelta), w, 0.0))
    if 'r' in lados:
        f = Frame(fr.p(u1, 0, w), tuple(-q for q in fr.W), fr.V, fr.U)
        tr.append((f, 0.0, min(vuelta, w), 0.0))
    for f, a, e, z in tr:
        _tramo(B, f, a, e, y, z, tipo, alto, col, det, remate)


def _tramo(B, fr, a, e, y, w, tipo, alto, col, det, remate):
    if e - a < .05:
        return
    f = fr.sub(0, y, w)
    c = flat(col, .45)
    L = e - a
    if tipo in ('macizo', 'mixto'):
        h = alto if tipo == 'macizo' else alto * .58
        B.box_frame('mp_enfoscado', f, a, e, 0, h, -.11, 0, t('mp_enfoscado', col), 'lm', 'fk')
        B.box_frame('mp_enfoscado', f, a, e, h, h + .05, -.13, .025, t('mp_enfoscado', remate or col, 1.0 if remate else .96), 'vc', 'ftkb' if det < 2 else 'ft')
        if tipo == 'mixto':
            B.box_frame('flat', f, a, e, alto - .04, alto, -.08, -.04, flat('#e9e6dc' if not remate else remate, .4), 'vc', 'ftkb')
            m = max(1, int(L / 1.6))
            for i in range(m + 1):
                u = a + .05 + (L - .1) * i / m
                B.box_frame('flat', f, u - .015, u + .015, h, alto, -.075, -.045, flat('#e9e6dc', .4), 'vc', 'frlk'[:4 if det == 0 else 1])
        return
    if tipo == 'vidrio':
        n = max(1, int(L / 1.5 + .5))
        for i in range(n):
            q = [(a + L * i / n + .02, .06), (a + L * (i + 1) / n - .02, .06), (a + L * (i + 1) / n - .02, alto - .05), (a + L * i / n + .02, alto - .05)]
            for s, z in ((1, -.02), (-1, -.026)):
                B.quad_uv('mp_vidrio', [f.p(*k, z) for k in q][::s], [k for k in q][::s], t('flat', col, 1, .42), 'nb')
        c = flat(remate or '#dedbd2', .4)
    elif tipo == 'chapa':                                                          # chapa perforada entre montantes, con su hueco abajo
        n = max(1, int(L / 1.25 + .5))
        for i in range(n):
            x0, x1 = a + L * i / n + .025, a + L * (i + 1) / n - .025
            B.box_frame('mp_chapa', f, x0, x1, .10, alto - .07, -.03, -.01, t('mp_chapa', col), 'lm', 'fk')
            if det < 2:
                for v in np.arange(.22, alto - .14, .115 if det == 0 else .23):    # filas de perforado: la sombra de los agujeros
                    B.quad_uv('flat', [f.p(x0 + .06, v, -.008), f.p(x1 - .06, v, -.008), f.p(x1 - .06, v + .022, -.008), f.p(x0 + .06, v + .022, -.008)], [(0, 0), (1, 0), (1, 1), (0, 1)], flat(col, .7, .38), 'vc')
        c = flat(remate or col, .45, .8)
    B.box_frame('flat', f, a, e, alto - .045, alto, -.055, 0, c, 'vc', 'ftkb' if det < 2 else 'ftk')
    if tipo == 'barrotes':
        B.box_frame('flat', f, a, e, .08, .11, -.04, -.01, c, 'vc', 'ft')
        s = {0: .115, 1: .135, 2: .24}[det]
        g = {0: .008, 1: .009, 2: .016}[det]
        n = max(1, int(L / s))
        for i in range(1, n):
            u = a + L * i / n
            if det == 0:
                for x0, w0, x1, w1 in ((u - g, -.034, u, -.016), (u, -.016, u + g, -.034), (u + g, -.034, u - g, -.034)):
                    B.quad_uv('flat', [f.p(x0, .11, w0), f.p(x1, .11, w1), f.p(x1, alto - .045, w1), f.p(x0, alto - .045, w0)], [(0, 0), (.01, 0), (.01, 1), (0, 1)], c, 'vc')
            else:
                for k in (1, -1):
                    B.quad_uv('flat', [f.p(x, v, -.025) for x, v in ((u - g, .11), (u + g, .11), (u + g, alto - .045), (u - g, alto - .045))][::k], [(0, 0), (.01, 0), (.01, 1), (0, 1)][::k], c, 'vc')
    elif tipo == 'lamas':
        for v in np.arange(.10, alto - .1, .17 if det < 2 else .28):
            B.box_frame('flat', f, a, e, v, v + .07, -.04, -.015, c, 'vc', 'fkt' if det == 0 else 'fk')
    elif tipo == 'balaustre':
        cr = t('mp_enfoscado', col)
        B.box_frame('mp_enfoscado', f, a, e, 0, .10, -.15, 0, cr, 'vc', 'ftk')
        B.box_frame('mp_enfoscado', f, a, e, alto - .13, alto, -.17, .02, cr, 'vc', 'ftkb')
        n = max(1, int(L / (.21 if det < 2 else .34)))
        P = ((.10, .035), (.26, .062), (.52, .030), (alto - .13, .045)) if det < 2 else ((.10, .085), (alto - .13, .05))
        for i in range(n):
            x = a + L * (i + .5) / n
            for (v0, r0), (v1, r1) in zip(P, P[1:]):
                for s in ((1, 0), (0, 1), (-1, 0), (0, -1)) if det == 0 else ((1, -1), (1, 1))[2 - max(1, det):]:
                    # balaustre de cuatro caras cerca; lejos, dos en cuña
                    d = (-s[1], s[0]) if det == 0 else None
                    if det == 0:
                        Q = [(x + (s[0] + d[0]) * r0, v0, -.075 + (s[1] + d[1]) * r0), (x + (s[0] - d[0]) * r0, v0, -.075 + (s[1] - d[1]) * r0), (x + (s[0] - d[0]) * r1, v1, -.075 + (s[1] - d[1]) * r1), (x + (s[0] + d[0]) * r1, v1, -.075 + (s[1] + d[1]) * r1)]
                    else:
                        Q = [(x - r0 * s[1], v0, -.075), (x + r0 * s[1], v0, -.075), (x + r1 * s[1], v1, -.075), (x - r1 * s[1], v1, -.075)]
                    B.quad_uv('mp_enfoscado', [f.p(*q) for q in Q], [(q[0], q[1]) for q in Q], cr, 'vc')
    if tipo != 'balaustre':
        m = max(1, int(L / (1.6 if det < 2 else 3.0) + .5))
        for i in range(m + 1):
            u = min(e - .02, max(a + .02, a + L * i / m))
            B.box_frame('flat', f, u - .02, u + .02, 0, alto - .04, -.05, -.005, c, 'vc', 'frlk' if det == 0 else 'fk')


def toldo(B, fr, u0, u1, v, w, sale=.75, cae=1.25, col='#4b7358', det=1, rayas=None, clave=0):
    """Toldo de balcón: del techo (v) en la cara w, cae por delante del antepecho. Con rayas=(otro color), a franjas."""
    r = b.azar('toldo', clave)
    n = max(1, int((u1 - u0) / (.28 if rayas else 1.6)))
    n += (1 - n % 2) if rayas else 0
    k = r.uniform(.82, 1.05)
    p = lambda u, s: fr.p(u, v - cae * s - .04 * math.sin(math.pi * s), w + sale * s)  # noqa: E731
    for i in range(n):
        a, e = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        c = t('mp_lona', rayas if rayas and i % 2 else col, k, .02)
        for s0, s1 in ((0, .5), (.5, 1.0)) if det < 2 else ((0, 1.0),):
            B.quad_uv('mp_lona', [p(a, s1), p(e, s1), p(e, s0), p(a, s0)], [(a, -s1 * cae), (e, -s1 * cae), (e, -s0 * cae), (a, -s0 * cae)], c, 'vc')
        q0, q1 = p(a, 1), p(e, 1)
        B.quad_uv('mp_lona', [(q0[0], q0[1] - .17, q0[2]), (q1[0], q1[1] - .17, q1[2]), q1, q0], [(a, 0), (e, 0), (e, .17), (a, .17)], osc(c, .9), 'vc')
    if det < 2:
        g = flat('#d8d5cb', .4)
        B.tube('flat', [p(u0, 1), p(u1, 1)], .018, seg=4, color=g)
        B.box_frame('flat', fr, u0 - .02, u1 + .02, v - .04, v + .05, w - .05, w + .05, g, 'vc', 'fbt')
        for u in (u0 + .05, u1 - .05):
            B.tube('flat', [fr.p(u, v - cae * .62, w - .02), p(u, 1)], .012, seg=4, color=g)


def mesa_sillas(B, fr, u, y, w, r, det):
    """Mesa y sillas de terraza, muy sencillas: solo se ven entre barrotes o por encima del antepecho."""
    c = flat(r.choice(('#e8e6de', '#e8e6de', '#5d6b57', '#7a5a3c')), .5)
    B.box_frame('flat', fr, u - .36, u + .36, y + .70, y + .73, w - .36, w + .36, c, 'vc', 'ftb' + ('lr' if det == 0 else ''))
    B.box_frame('flat', fr, u - .03, u + .03, y, y + .70, w - .03, w + .03, c, 'vc', 'frl')
    for s in (-1, 1):
        x = u + s * .62
        B.box_frame('flat', fr, x - .21, x + .21, y + .42, y + .46, w - .21, w + .21, c, 'vc', 'ftlr')
        B.box_frame('flat', fr, x + s * .19, x + s * .22, y + .46, y + .88, w - .21, w + .21, c, 'vc', 'flrt')
        for a, d in ((-.19, .19), (.19, .19)):
            B.box_frame('flat', fr, x + a - .012, x + a + .012, y, y + .42, w + d - .012, w + d + .012, c, 'vc', 'f')


def galeria(O, c, cara, tramos, pisos, vuelo=1.4, tipo='macizo', alto=1.0, col=CAL, canto=None, losa=.20, separa=0.0, sep_alto=None, sep_col=None, remate=None, toldos=0.0, toldo_col='#4b7358', rayas=None,
            vida=.5, det=None, cubre=True, lados='lr', suelo_col='#b98a66', techo_col=None, hasta=None, tapa_arriba=False, metido=0.0):
    """Balcones corridos: una losa por planta con su antepecho, separaciones, toldos y lo que la gente deja fuera.

    tramos: [(u0, u1)] (negativo o 0 al final, desde el otro extremo); pisos: números de planta o cotas (con coma). separa: cada cuántos metros va un
    tabique entre vecinos (0: ninguno). cubre: losa de techo sobre el último piso. metido: lo que la losa se mete detrás de la cara (balcón rehundido)."""
    B, det = O.B, c.det if det is None else det
    fr, W = O.pano(c, cara) if not isinstance(cara, tuple) else b.marco(*(lambda i: (c.ring[i], c.ring[(i + 1) % len(c.ring)]))(O.cerca(c, cara)[0]))
    canto = canto or col
    blanco, cc = t('mp_enfoscado', canto), t('mp_enfoscado', techo_col or canto, .97)
    cotas = [(pl, O.piso(c, pl) if isinstance(pl, int) else pl) for pl in pisos]
    salto = c.piso
    for j, (u0, u1) in enumerate(tramos):
        u0, u1 = W + u0 if u0 < 0 else u0, W + u1 if u1 <= 0 else u1
        L = u1 - u0
        n = max(1, int(L / separa + .5)) if separa else 1
        for q, (pl, y) in enumerate(cotas):
            m = max(1, int(L / 9 + .5))
            for i in range(m):                                                     # losa: canto, vientre y, si se puede ver, el solado
                a, e = u0 + L * i / m, u0 + L * (i + 1) / m
                caja(B, 'mp_enfoscado', fr, a, e, y - losa, y, -metido, vuelo, blanco, 'f' + ('l' if i == 0 else '') + ('r' if i == m - 1 else ''))
                quad_h(B, 'mp_enfoscado', fr, a, e, y - losa, 0, vuelo, cc, False)
                if y < 23.5:
                    quad_h(B, 'mp_rasilla', fr, a, e, y, 0, vuelo, t('mp_rasilla', suelo_col), True)
            antepecho(B, fr, u0, u1, y, vuelo - .02, tipo, alto, col, det, remate, lados, vuelo - .03)
            for i in range(n + 1):
                if (i in (0, n)) and (n == 1 or 'x' not in lados):
                    continue
                u = u0 + L * i / n
                h = sep_alto or salto - losa
                caja(B, 'mp_enfoscado', fr, u - .05, u + .05, y, y + h, 0, vuelo - .16, t('mp_enfoscado', sep_col or col), 'frl' + ('t' if h < salto - losa - .05 else ''), 'lm' if det < 2 else 'vc')
            for i in range(n):
                a, e = u0 + L * i / n + .12, u0 + L * (i + 1) / n - .12
                r = b.azar('balcon', c.id, j, pl, i)
                if toldos and r.random() < toldos and e - a > 1.0:
                    an = min(e - a, r.choice((e - a, e - a, 3.2)))
                    x = a + (e - a - an) * r.choice((0, 1))
                    ca = r.choice((.25, .7, 1.1, 1.3, 1.45))
                    toldo(B, fr, x, x + an, y + salto - losa - .06, vuelo - .05, ca * .62, ca, toldo_col, det, rayas, (c.id, j, pl, i))
                if vida and r.random() < vida:
                    cosas(O, fr, a, e, y, vuelo, alto, r, det, (c.id, j, pl, i), tipo)
        if cubre:
            y = cotas[-1][1] + salto
            caja(B, 'mp_enfoscado', fr, u0, u1, y - losa, y + .08, -metido, vuelo + .05, blanco, 'flrt')
            quad_h(B, 'mp_enfoscado', fr, u0, u1, y - losa, 0, vuelo + .05, cc, False)


def quad_h(B, mat, fr, u0, u1, v, w0, w1, col, arriba=True, modo='lm'):
    P = [fr.p(u0, v, w1), fr.p(u1, v, w1), fr.p(u1, v, w0), fr.p(u0, v, w0)]
    T = [(fr.u0 + u0, 0), (fr.u0 + u1, 0), (fr.u0 + u1, w1 - w0), (fr.u0 + u0, w1 - w0)]
    B.quad_uv(mat, P if arriba else P[::-1], T if arriba else T[::-1], col, modo)


def cosas(O, fr, a, e, y, vuelo, alto, r, det, clave, tipo='macizo'):
    """Lo que hay en un balcón habitado, según lo cerca que se vea."""
    B = O.B
    que = r.random()
    if que < .34:
        for k in range(r.choice((1, 1, 2)) if det else r.choice((1, 2))):
            an = r.uniform(.5, .75)
            x = r.uniform(a + .1, max(a + .11, e - an - .1))
            if det == 0:
                V.toalla(B, fr, x + an / 2, y + alto + .056, vuelo - .02, (clave, k), an, r.uniform(.55, .8))
            else:
                c = t('mp_lona', r.choice(('#3f6f96', '#c9603f', '#e9e2cf', '#d9a94a', '#5b8f86', '#a8485a')), 1, 0)
                B.box_frame('mp_lona', fr, x, x + an, y + alto - r.uniform(.5, .75), y + alto + .065, vuelo - .15, vuelo + .012, c, 'vc', 'f')
    elif que < .62 and e - a > 2.2:
        mesa_sillas(B, fr, r.uniform(a + 1.0, e - 1.0), y, vuelo * .5, r, det)
    elif que < .80 and det < 2:
        x = r.uniform(a + .2, max(a + .3, e - 1.2))
        for k in range(r.choice((1, 2, 3))):
            p = fr.p(x + .38 * k, y, vuelo - .42)
            V.maceta(O, p[0], y, p[2], (clave, k), r.uniform(.5, .8) if tipo != 'macizo' else r.uniform(.9, 1.3))
    elif det < 2 and e - a > 2:
        x = r.uniform(a + .2, e - 1.9)
        V.tendedero(B, fr.sub(0, 0, .15), x, x + 1.6, y + alto + .5, vuelo * .55, 1, clave, .8)
    if det < 2 and r.random() < .25:
        p = fr.p(r.choice((a + .6, e - .6)), y + .02, .30)
        O.ctx.prop('ac_unit_01', p[0], p[2], math.atan2(fr.W[0], fr.W[2]), y=p[1])


# ------------------------------------------------------------------------------------------------ cubiertas y desgaste
def alero(O, c, caras, vuelo=.8, canto=.22, col=None, v=None, cuña=0.0):
    """Losa corrida en la coronación. cuña: lo que sube la punta (alero inclinado)."""
    B = O.B
    col = t('mp_enfoscado', col or c.color)
    for k in caras:
        fr, W = O.pano(c, k)
        y = v if v is not None else c.cima
        P = lambda u, a, w: fr.p(u, y + a + cuña * w / vuelo, w)  # noqa: E731, B023
        g = canto
        for Q in ([(0, 0, vuelo), (W, 0, vuelo), (W, g, vuelo), (0, g, vuelo)], [(0, 0, -.1), (W, 0, -.1), (W, 0, vuelo), (0, 0, vuelo)], [(0, g, vuelo), (W, g, vuelo), (W, g, -.3), (0, g, -.3)],
                  [(W, 0, vuelo), (W, 0, -.3), (W, g, -.3), (W, g, vuelo)], [(0, 0, -.3), (0, 0, vuelo), (0, g, vuelo), (0, g, -.3)]):
            B.quad_uv('mp_enfoscado', [P(*q) for q in Q], [(q[0] + q[2] * .01, q[1] + q[2]) for q in Q], col, 'lm')


def caseton(O, c, x, z, dx, dz, alto=2.6, giro=0.0, col=None, puerta=None):
    """Salida de la escalera a la azotea, con su puerta y el remate."""
    B, y = O.B, c.alero
    k = t('mp_enfoscado', col or c.color)
    B.obox('mp_enfoscado', (x, y, z), (dx, alto, dz), giro, k, 'lm', 'frlkt')
    B.obox('mp_enfoscado', (x, y + alto, z), (dx + .2, .12, dz + .2), giro, osc(k, .95), 'vc', 'frlktb')


def trastos(O, c, n=3, det=1, antenas=1):
    """Lo que asoma en una azotea: antenas, aparatos y algún depósito. Sin colisión: no se sube."""
    r = b.azar('trastos', c.id)
    x0, z0, x1, z1 = c.bb
    k = 0
    for _ in range(40):
        if k >= n:
            break
        x, z = r.uniform(x0 + 1.2, x1 - 1.2), r.uniform(z0 + 1.2, z1 - 1.2)
        if not all(b.dentro((x + a, z + e), c.ring) for a in (-.9, .9) for e in (-.9, .9)):
            continue
        k += 1
        if r.random() < .5:
            O.ctx.prop('ac_unit_01', x, z, r.choice((0, 1.571, 3.1416)), y=c.alero)
        else:
            O.B.cylinder('mp_enfoscado', (x, c.alero, z), .48, 1.05, 10, t('mp_enfoscado', '#8fa0a0' if r.random() < .5 else '#d8d4c8'), 'vc', (False, True))
    for m in range(antenas):
        x, z = r.uniform(x0 + 1.5, x1 - 1.5), r.uniform(z0 + 1.5, z1 - 1.5)
        if b.dentro((x, z), c.ring):
            V.antena(O.B, x, c.alero, z, r.uniform(1.8, 2.9), (c.id, m))


def chimenea(B, x, z, y0, y1, a=.62, l=.62, col='#f1efe9', giro=0.0):
    """Chimenea del país: caña blanca, cuatro huecos y tejadillo."""
    k = t('mp_enfoscado', col)
    B.obox('mp_enfoscado', (x, y0, z), (a, y1 - y0, l), giro, k, 'lm', 'frlk')
    B.obox('mp_enfoscado', (x, y1, z), (a + .12, .07, l + .12), giro, k, 'vc', 'frlktb')
    B.obox('flat', (x, y1 + .07, z), (a * .72, .24, l * .72), giro, flat('#2e2a26', .9), 'vc', 'frlk')
    c, s = math.cos(giro), math.sin(giro)
    for i in (-1, 1):
        for j in (-1, 1):
            u, w = i * (a / 2 - .07), j * (l / 2 - .07)
            B.obox('mp_enfoscado', (x + u * c + w * s, y1 + .07, z - u * s + w * c), (.14, .24, .14), giro, k, 'vc', 'frlk')
    B.obox('mp_teja', (x, y1 + .31, z), (a + .14, .07, l + .14), giro, t('mp_teja', '#a5664b'), 'vc', 'frlktb')


def parche(B, fr, u, v, a, h, col, clave, w=.004, mat='mp_hormigon', n=26, halo=True):
    """Remiendo de mortero: rectángulo de llana con las esquinas comidas y el borde lavado, del color de la pared un poco más gris."""
    r = b.azar('parche', clave)
    f, giro = [r.uniform(0, 6.3) for _ in range(3)], r.uniform(-.05, .05)

    def borde(k):
        Q = []
        for i in range(n):
            g = 2 * math.pi * i / n
            q = (abs(math.cos(g)) ** 14 + abs(math.sin(g)) ** 14) ** (1 / 14)
            d = k * (1 + .045 * math.sin(2 * g + f[0]) + .030 * math.sin(5 * g + f[1]) + .018 * math.sin(9 * g + f[2]))
            x, y = a / 2 * d * math.cos(g) / q, h / 2 * d * math.sin(g) / q
            Q.append((u + x - y * giro, v + y + x * giro))
        return Q
    k = r.uniform(.94, 1.06)
    for z, e, c, m in (((w * .5, 1.09, osc(t('mp_enfoscado', '#cfc9bd'), k), 'mp_enfoscado'),) if halo else ()) + ((w, 1.0, t(mat, col, k), mat),):
        Q = borde(e)
        B.quad_uv(m, [fr.p(*q, z) for q in Q], [(fr.u0 + q[0], q[1]) for q in Q], c, 'lm')


def manchas(O, c, cara, n=4, v0=None, v1=None, fuerza=.7):
    """Chorretones bajo la coronación, grietas y desconchones en un paño."""
    fr, W = O.pano(c, cara)
    r = b.azar('manchas', c.id, cara)
    for i in range(n):
        u = W * (i + r.uniform(.2, .8)) / n
        a = min(r.uniform(1.0, 2.0), W * .9)
        u = min(W - a / 2 - .05, max(a / 2 + .05, u))
        K.calca(O.B, r.choice(('xorro_a', 'xorro_b')), fr, u, (v1 or c.cima) - .55 - r.uniform(0, .2) * .1, .006, a, 1.1, r.uniform(.5, 1) * fuerza, trozo=0, espejo=r.random() < .5)
