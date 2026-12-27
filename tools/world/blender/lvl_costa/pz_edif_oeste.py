"""Edificio del oeste en la plaza entera: lo acabado (edificio_oeste.py) se queda como está y aquí se abre lo que en el corte estaba cerrado.

Portal → pasillo → patio trasero; escalera de dos tramos a las oficinas y a la media azotea; y una escalera de hierro por el patio que hace de
segunda subida. `engancha()` cambia tres funciones de edificio_oeste solo cuando se monta mp_plaza (los mapas del corte no cargan este archivo).
Además, los cuatro anejos del patio: el bar, los dos locales de la avenida, la tira del norte y la caseta.
"""
import math

from . import base as b
from . import carpinteria as K
from . import edificio_oeste as EO
from .pz_edif_comun import baranda, caja, col_muro, col_quad, escalera, gris, losa, luminarias, marco_xz, quad, reves, tabique, umbral

REF = '6720203CF2462S'
FR, Y0, Y1, Y2 = EO.FR, EO.Y_SOP, EO.Y_OFI, EO.Y_CUB           # 24,20 (tiendas) · 27,62 (oficinas) · 31,08 (azotea)
# ------------------------------------------------------------------ medidas: u a lo largo de la fachada (0 = esquina sur), w hacia fuera
U_PAS = (16.5, 19.2)                                          # pasillo del portal: 2,5 m libres
W_CAJA = -11.45                                               # de aquí al fondo, vestíbulo y escalera
U_PIE, U_FIN, ANCHO, HUELLA = 19.45, 23.75, 1.66, .28         # arranque de los tramos, fondo de la meseta, ancho
U_OFI = (11.05, 27.45)                                        # tres módulos de oficina abiertos por detrás
PUERTA_PATIO, PUERTA_HIERRO = (16.70, 18.45), (24.55, 26.25)  # en el muro del fondo
HIERRO = dict(meseta=(24.40, 26.40), ancho=1.68, huella=.28)  # escalera del patio: baja hacia el sur y sube hacia el norte
U_AZOTEA = (10.0, 35.7)                                       # media azotea que se pisa
W_PRETIL, ALTO_PRETIL = -1.30, 2.35                           # pretil retirado del borde, ciego salvo tres aspilleras de 60 cm: con una rendija corrida se veía el mapa entero
T_OFI = 30.55                                                 # techo de las oficinas
COL_PARED, COL_SUELO = (.92, .89, .82, 1), (1.0, .97, .92, 1)
_A, _B = (-6.9, -134.3), (-31.0, -118.3)                      # el muro del fondo
FB, WB = b.marco(_B, _A)                                      # u' = 0 en _A, crece hacia el sur
_ua = (_A[0] - FR.O[0]) * FR.U[0] + (_A[1] - FR.O[2]) * FR.U[2]
_cos = -(FB.U[0] * FR.U[0] + FB.U[2] * FR.U[2])
CORTES = (5.0, 9.4, 14.6, 19.95, 24.5)                        # juntas del muro del fondo, con su pilastra; esquivan las dos puertas


def P(u, w):
    return EO.xz(u, w)


def ub(u):
    """u de la fachada → u' del muro del fondo."""
    return (_ua - u) / _cos


def F_(u, y, w):
    """Punto del muro del fondo a la altura de la u de fachada; w > 0, hacia el patio."""
    return FB.p(ub(u), y, w)


def fondo(u, w=0.0):
    p = F_(u, 0, w)
    return p[0], p[2]


# ------------------------------------------------------------------------------------------------ ganchos en lo acabado
class _Filtra:
    """Constructor que deja pasar todo menos lo que diga `fuera(material, puntos)`."""

    def __init__(self, B, fuera):
        object.__setattr__(self, '_B', B)
        object.__setattr__(self, '_f', fuera)

    def __getattr__(self, k):
        return getattr(self._B, k)

    def __setattr__(self, k, v):
        setattr(self._B, k, v)

    def poly(self, mat, pts, *a, **k):
        if not self._f(mat, pts):
            self._B.poly(mat, pts, *a, **k)


class _Base:
    """El módulo `base` con muro y tapa cambiados mientras se dibuja la cubierta acabada."""

    def __getattr__(self, k):
        return getattr(b, k)

    def tapa(self, B, mat, anillos, *a, **k):
        if anillos[0] is EO.PLANTA:
            anillos = [anillos[0], _hueco()]
        b.tapa(B, mat, anillos, *a, **k)

    def muro(self, B, mat, fr, W, abajo, arriba, huecos=(), *a, **k):
        if abs(W - WB) < .01 and math.dist(fr.O, FB.O) < 40 and abs(fr.W[0] - FB.W[0]) < .01 and math.hypot(fr.O[0] - FB.O[0], fr.O[2] - FB.O[2]) < .01:
            huecos = [*huecos, *_huecos_fondo()]
            corte = [0.0, *CORTES, W]
        else:
            n = max(1, math.ceil(W / 6.0)) if not huecos and 'u' not in k and len(a) < 4 else 1
            corte = [W * i / n for i in range(n + 1)]
        if len(corte) == 2:
            return b.muro(B, mat, fr, W, abajo, arriba, huecos, *a, **k)
        for u0, u1 in zip(corte, corte[1:]):                     # por paños: en un muro de más de 14 m el mapa de luz deja cortes en diagonal
            b.muro(B, mat, fr, W, abajo, arriba, [h for h in huecos if h[0] >= u0 and h[2] <= u1], *a, u=(u0, u1), **k)


def _hueco():
    """Ojo de la escalera en la cubierta."""
    return [P(U_PIE, W_CAJA - .05), P(U_FIN - .05, W_CAJA - .05), fondo(U_FIN - .05, -.28), fondo(U_PIE, -.28)]


def _huecos_fondo():
    return [(ub(PUERTA_PATIO[1]), Y0, ub(PUERTA_PATIO[0]), Y0 + 2.15), (ub(PUERTA_HIERRO[1]), Y1, ub(PUERTA_HIERRO[0]), Y1 + 2.10)]


def libres():
    """Tramos del muro del fondo sin escalera ni puertas: lo que se puede vestir."""
    return [(CORTES[3] + .16, WB)]


def engancha():
    if getattr(EO, 'con_plaza', False):
        return
    EO.con_plaza = True
    ofi, cub = EO._oficinas, EO._cubierta
    a, e = EO.VANO * 3 + .06, EO.VANO * 4 - .06

    def oficinas(B, ctx):                                     # la oficina vacía pierde el tabique del fondo: por ahí se entra
        def fuera(mat, pts):
            uw = [EO.uw(p[0], p[2]) for p in pts]
            return mat == 'plaster' and all(abs(w + 3.5) < .02 for _, w in uw) and min(u for u, _ in uw) > a - .05 and max(u for u, _ in uw) < e + .05
        ofi(_Filtra(B, fuera), ctx)

    def cubierta(B, ctx):
        EO.b = _Base()
        try:
            cub(B, ctx)
        finally:
            EO.b = b
    EO._portal, EO._oficinas, EO._cubierta = portal, oficinas, cubierta


# ------------------------------------------------------------------------------------------------ planta baja
def portal(B, ctx):
    """El portal del corte con las dos hojas abiertas."""
    n, y = ctx.noche, Y0
    u0, u1 = U_PAS
    f = EO.F_T
    hueco = (16.95, y, 18.85, y + 2.55)
    EO._muro_t(B, u0, u1, [hueco], '#d9d0bf')
    col_muro(B, f, EO.LC, [(u0, y - .1), (u1, y - .1), (u1, EO.Y_TECHO), (u0, EO.Y_TECHO)], [(16.95, y - .1 + .1, 18.85, y + 2.10)])
    g, c = f.sub(16.95, y, -.06), K.pint(K.GRANATE)
    K.cerco(B, g, 0, 1.90, 0, 2.55, -.06, .02, .05, c, junta=False, lados='lrt', dorso=True)
    K.caja(B, g, .05, 1.85, 2.10, 2.15, -.05, .01, c, 'ftbk', 'mp_metal_pintado')
    K.vidrio(B, g, .05, 1.85, 2.15, 2.50, -.02, .3, dorso=True)
    K.puerta_vidrio(B, g.sub(.05, 0, -.03), .88, 2.10, 1.50, 'i', K.GRANATE, .25, 'empenyeu', dorso=True)
    K.puerta_vidrio(B, g.sub(1.85, 0, -.03), .88, 2.10, 1.50, 'd', K.GRANATE, .25, None, dorso=True)
    K.bloque(B, 'flat', f, 16.62, 16.78, y + 1.28, y + 1.60, 0, .028, .008, K.liso('#77797b', .4), 'v', 2)
    K.rotulo(B, 'interfon', f, 16.70, y + 1.44, .0285, dorso=False, luz=.5 if n else 0.0)
    K.rotulo(B, 'directori', f, 19.02, y + 1.52, .012, .30, .40)
    if n:
        import fotometria as F
        F.escaparate(ctx, f.p(17.9, y + 1.2, 0), FR.W, 1.6, 2.2, 2900, 55.0)


def _bajo(O):
    B, ctx = O.B, O.ctx
    y, t = Y0, Y0 + 2.95
    a, e = U_PAS[0] + .07, U_PAS[1] - .07
    suelo = [P(a - .05, -EO.FONDO_S), P(e + .05, -EO.FONDO_S), P(e + .05, W_CAJA), P(U_FIN, W_CAJA), fondo(U_FIN), fondo(a - .05)]
    b.tapa(B, 'mp_terrazo', [suelo], y + .003, COL_SUELO, 'lm', giro=math.atan2(-FR.U[2], FR.U[0]))
    techo = [P(a - .05, -EO.FONDO_S - .1), P(e + .05, -EO.FONDO_S - .1), P(e + .05, W_CAJA), P(U_PIE, W_CAJA), fondo(U_PIE), fondo(a - .05)]
    b.tapa(B, 'plaster', [techo], t, (.93, .92, .89, 1), 'lm', abajo=True, colision='plaster')
    fd = lambda u: fondo(u, -.22)  # noqa: E731
    tabique(B, P(a - .07, -EO.FONDO_S - .16), fd(a - .07), y - .02, t, .14, (), COL_PARED)
    tabique(B, P(e + .07, -EO.FONDO_S - .16), P(e + .07, W_CAJA + .07), y - .02, t, .14, (), COL_PARED)
    quad(B, 'plaster', marco_xz(P(U_PIE, W_CAJA), (fd(U_PIE)[0] - P(U_PIE, W_CAJA)[0], fd(U_PIE)[1] - P(U_PIE, W_CAJA)[1])), 0, t, 2.95, Y1, 0, COL_PARED, 'lm')
    # caja de la escalera: de la planta baja al casetón
    for p, q in ((P(e + .07, W_CAJA + .07), P(U_FIN + .07, W_CAJA + .07)), (P(U_FIN + .07, W_CAJA + .07), fd(U_FIN + .07))):
        tabique(B, p, q, y - .02, Y2, .14, (), COL_PARED)
    _dorso_fondo(B, a - .07, U_FIN, y - .02, Y2, [(*PUERTA_PATIO, y, y + 2.15)])
    # buzones y banco
    w = marco_xz(P(a, -4.6), (P(a, -6.6)[0] - P(a, -4.6)[0], P(a, -6.6)[1] - P(a, -4.6)[1]), y)
    caja(B, 'mp_metal_pintado', w, 0, 1.3, .95, 1.75, -.16, .01, K.pint('#7a1f28'), 'fklrtb', 'vc', choca=False)
    luminarias(B, ctx, [P(17.85, -5.6), P(17.85, -10.0), P(17.6, -13.8)], t, 3000, 1100, 'portal', .6, (FR.U[0], FR.U[2]), .20)
    B.probes.append((*P(17.8, -8)[:1], y + 1.5, P(17.8, -8)[1]))
    fr = FB
    umbral(B, ctx, fr, ub(PUERTA_PATIO[1]), ub(PUERTA_PATIO[0]), y)
    _cerco_fondo(B, PUERTA_PATIO, y, 2.15)


def _dorso_fondo(B, u0, u1, y0, y1, puertas):
    """Cara de dentro del muro del fondo entre dos u de fachada, con sus puertas [(u0, u1, v0, v1)], y derrames."""
    g = .22
    f = reves(FB, WB, -g)
    k0, k1 = WB - ub(u0), WB - ub(u1)
    H = [(WB - ub(p[0]), p[2], WB - ub(p[1]), p[3]) for p in puertas]
    b.muro(B, 'plaster', f, WB, y0, y1, H, COL_PARED, 'lm', None, u=(k0, k1))
    col_muro(B, f, WB, [(k0, y0), (k1, y0), (k1, y1), (k0, y1)], H)


def _cerco_fondo(B, pu, y, alto):
    a, e = sorted((ub(pu[0]), ub(pu[1])))
    for p, q in (((a, y), (a, y + alto)), ((a, y + alto), (e, y + alto)), ((e, y + alto), (e, y))):
        B.quad_uv('plaster', [FB.p(*p, 0), FB.p(*p, -.22), FB.p(*q, -.22), FB.p(*q, 0)], [(0, p[1]), (.22, p[1]), (.22, q[1] + .01), (0, q[1] + .01)], gris(COL_PARED, .95), 'vc')
    c = K.liso('#6e1b26', .45)
    B.box_frame('flat', FB, a, a + .05, y, y + alto, -.14, -.08, c, 'vc', 'frlk')
    B.box_frame('flat', FB, e - .05, e, y, y + alto, -.14, -.08, c, 'vc', 'frlk')
    B.box_frame('flat', FB, a, e, y + alto - .05, y + alto, -.14, -.08, c, 'vc', 'fbk')


def _traseras(O):
    """Colisión de las cinco traseras (lo acabado solo las dibuja), con las dos puertas del fondo."""
    P_ = [EO.S1] + EO.FONDO[::-1] + [EO.N1]
    for p, q in zip(P_, P_[1:]):
        fr, W = b.marco(p, q)
        y = min(O.suelo(*p), O.suelo(*q)) - .4
        col_muro(O.B, fr, W, [(0, y), (W, y), (W, EO.Y_PETO), (0, EO.Y_PETO)], _huecos_fondo() if abs(W - WB) < .01 else ())


# ------------------------------------------------------------------------------------------------ escalera, oficinas
def _escalera(O):
    B = O.B
    d = (FR.U[0], FR.U[2])
    wa = W_CAJA - ANCHO / 2 - .02
    wf = max(-15.02, (lambda q: EO.uw(*q)[1])(fondo(U_PIE, -.22)) + .0)
    wb_ = wf + ANCHO / 2 + .02
    for y0, y1 in ((Y0, Y1), (Y1, Y2)):
        media = (y0 + y1) / 2
        n = 10
        _, L = escalera(B, P(U_PIE, wa), d, ANCHO, y0, media, HUELLA, 'mp_terrazo', COL_SUELO, n=n)
        um = U_PIE + L
        escalera(B, P(um, wb_), (-d[0], -d[1]), ANCHO, media, y1, HUELLA, 'mp_terrazo', COL_SUELO, n=n)
        losa(B, [[P(um, W_CAJA), P(U_FIN, W_CAJA), fondo(U_FIN, -.2), fondo(um, -.2)]], media, .16, 'mp_terrazo', COL_SUELO)
        wi, wo = wa - ANCHO / 2 - .03, wb_ + ANCHO / 2 + .03
        A = lambda u, w, y: (P(u, w)[0], y, P(u, w)[1])  # noqa: E731
        baranda(B, [A(U_PIE, wi, y0), A(um, wi, media)], .95, '#2a2a2c')
        baranda(B, [A(um, wo, media), A(U_PIE, wo, y1)], .95, '#2a2a2c')
        if y1 == Y2:                                                                  # guarda el ojo arriba (en el 1.º arranca ahí el tramo siguiente)
            baranda(B, [A(U_PIE, W_CAJA, y1), A(U_PIE, wo, y1)], 1.0, '#2a2a2c')


def _oficinas(O):
    B, ctx = O.B, O.ctx
    y, t = Y1, T_OFI
    a, e = U_OFI
    planta = [P(a, -3.5), P(e, -3.5), fondo(e), fondo(a)]
    # el suelo no pasa por el ojo de la escalera
    b.tapa(B, 'mp_terrazo', [planta, _hueco()], y, COL_SUELO, 'lm', giro=math.atan2(-FR.U[2], FR.U[0]))
    b.tapa(B, 'plaster', [planta, [P(U_PIE - .001, W_CAJA + .07), P(U_FIN + .07, W_CAJA + .07), fondo(U_FIN + .07, -.05), fondo(U_PIE - .001, -.05)]], t, (.93, .92, .89, 1), 'lm', abajo=True, colision='plaster')
    fd = lambda u: fondo(u, -.22)  # noqa: E731
    tabique(B, P(a, -3.5), fd(a), y - .02, t, .14, (), COL_PARED)
    tabique(B, P(e, -3.5), fd(e), y - .02, t, .14, (), COL_PARED)
    tabique(B, P(a, -3.57), P(e, -3.57), y - .02, t, .14, [(18.3 - a, 20.1 - a, 2.2)], COL_PARED)
    _dorso_fondo(B, a, U_PIE, y - .02, t, [])
    _dorso_fondo(B, U_FIN + .07, e, y - .02, t, [(*PUERTA_HIERRO, y, y + 2.10)])
    _cerco_fondo(B, PUERTA_HIERRO, y, 2.10)
    quad(B, 'plaster', marco_xz(P(U_PIE, W_CAJA), (fd(U_PIE)[0] - P(U_PIE, W_CAJA)[0], fd(U_PIE)[1] - P(U_PIE, W_CAJA)[1])), 0, t, 2.95, Y2, 0, COL_PARED, 'lm')
    # sala partida en dos por un tabique con paso ancho; mesas y archivadores a media altura
    tabique(B, P(15.6, -3.6), P(15.6, -8.6), y - .02, t, .12, [(2.4, 4.3, 2.2)], COL_PARED, extremos='q')
    tabique(B, P(23.2, -3.6), P(23.2, -7.2), y - .02, t, .12, (), COL_PARED, extremos='q')
    fu = lambda u, w: marco_xz(P(u, w), (FR.U[0], FR.U[2]), y)  # noqa: E731
    for u, w, L, h, d, mat, col, c in ((13.2, -6.4, 1.6, .75, .8, 'mp_madera', (2.2, 1.9, 1.6, 1), 'fk'), (13.2, -10.4, 1.6, .75, .8, 'mp_madera', (2.2, 1.9, 1.6, 1), 'fk'), (18.6, -9.6, 1.8, 1.05, .45, 'mp_metal_pintado', K.pint('#8b9497'), 'fk'),
                                       (21.4, -8.4, 1.8, 1.05, .45, 'mp_metal_pintado', K.pint('#8b9497'), 'fk'), (25.3, -6.2, 1.6, .75, .8, 'mp_madera', (2.2, 1.9, 1.6, 1), 'fk'), (25.9, -10.6, 1.4, 1.9, .45, 'mp_metal_pintado', K.pint('#6c7478'), ''),
                                       (12.4, -14.6, 1.8, 1.9, .45, 'mp_metal_pintado', K.pint('#6c7478'), '')):
        caja(B, mat, fu(u, w), -L / 2, L / 2, 0, h, -d / 2, d / 2, col, 'frltk', ctx=ctx, cubre=c)
    # la oficina vacía, que da a la plaza: suelo que se pisa y paredes que paran
    v0, v1 = 16.56, 21.94
    col_quad(B, [(*P(v0, -.14)[:1], y, P(v0, -.14)[1]), (P(v1, -.14)[0], y, P(v1, -.14)[1]), (P(v1, -3.6)[0], y, P(v1, -3.6)[1]), (P(v0, -3.6)[0], y, P(v0, -3.6)[1])], 'tile')
    pared = lambda p, q: col_quad(B, [(p[0], y, p[1]), (q[0], y, q[1]), (q[0], y + 2.93, q[1]), (p[0], y + 2.93, p[1])], 'plaster')  # noqa: E731
    pared(P(v0, -.14), P(v0, -3.6)), pared(P(v1, -.14), P(v1, -3.6)), pared(P(v0, -.14), P(v1, -.14))
    ctx.audio['indoor'].append(dict(min=[round(min(p[0] for p in planta), 2), y, round(min(p[1] for p in planta), 2)], max=[round(max(p[0] for p in planta), 2), t, round(max(p[1] for p in planta), 2)]))
    luminarias(B, ctx, [P(13.3, -7.0), P(13.3, -11.8), P(19.2, -6.4), P(21.0, -10.4), P(25.4, -8.0), P(25.6, -12.4), P(17.8, -13.6)], t, 4000, 1900, 'oficina', 1.2, (FR.U[0], FR.U[2]), .16)
    for u, w in ((13.3, -9), (20, -7), (25.4, -10), (19.2, -1.9)):
        B.probes.append((P(u, w)[0], y + 1.5, P(u, w)[1]))


def _hierro(O):
    """Escalera de hierro del patio: suelo → oficinas → azotea. Salva el peto con un escalón por dentro."""
    B, ctx = O.B, O.ctx
    m0, m1 = HIERRO['meseta']
    an, hu = HIERRO['ancho'], HIERRO['huella']
    col, w = K.pint('#5b6367'), .10 + an / 2
    dn = (-FB.U[0], -FB.U[2])                                 # hacia el norte (u de fachada creciente)
    plat = lambda a, e, y: losa(B, [[fondo(a, .02), fondo(e, .02), fondo(e, .10 + an), fondo(a, .10 + an)]], y, .10, 'mp_metal_pintado', col, sup='metal')  # noqa: E731
    plat(m0, m1, Y1)
    # abajo: del patio a la meseta, subiendo hacia el norte
    n = 21
    pie = m0 - hu * (n - 1)
    g = O.suelo(*fondo(pie - .3, w))
    escalera(B, fondo(pie, w), dn, an, g, Y1, hu, 'mp_metal_pintado', col, n=n, zanca=.10)
    alto = EO.Y_PETO + .10
    n2 = 24
    escalera(B, fondo(m1, w), dn, an, Y1, alto, hu, 'mp_metal_pintado', col, n=n2, zanca=.10)
    c0 = m1 + hu * (n2 - 1)
    c1 = c0 + 1.80
    plat(c0, c1, alto)
    q = lambda u, y, w_=.10 + an: (fondo(u, w_)[0], y, fondo(u, w_)[1])  # noqa: E731
    baranda(B, [q(pie, g), q(m0, Y1), q(m1, Y1), q(c0, alto), q(c1, alto)], 1.0, '#4a5256')
    baranda(B, [q(c1, alto), q(c1, alto, .05)], 1.0, '#4a5256')
    for u, y in ((m0 + .06, Y1), (m1 - .06, Y1), (c0 + .06, alto), (c1 - .06, alto)):
        x, z = fondo(u, .04 + an)
        s = O.suelo(x, z)
        B.obox('mp_metal_pintado', (x, s - .1, z), (.09, y - s, .09), 0, col, 'vc', 'frlk')
        B.collider_obox([x, s - .1, z], [.1, y - s, .1], 0, 'metal')
    a, e = sorted((ub(c0 + .02), ub(c1 - .02)))
    caja(B, 'mp_hormigon', FB, a, e, Y2, Y2 + (alto - Y2) / 2, -.95, -.24, (1.4, 1.36, 1.28, 1), 'ktlr', 'vc', sup='concrete')
    return ctx


def _azotea(O):
    """Casetón, pretil alto, cierres a los lados y lo que choca arriba."""
    B, ctx, y = O.B, O.ctx, Y2
    a, e = U_AZOTEA
    piso = [P(a, W_PRETIL - .1), P(e, W_PRETIL - .1), fondo(e, -.2), fondo(a, -.2)]
    p2, t = b.triangula([[tuple(q) for q in piso], _hueco()])
    b.col_tris(B, [(x, y, z) for x, z in p2], [k[::-1] for k in t], 'concrete')
    p2, t = b.triangula([[tuple(q) for q in EO.PLANTA], _hueco()])                   # el resto de la cubierta no es de juego, pero no puede ser un pozo
    b.col_tris(B, [(x, y - .02, z) for x, z in p2], [k[::-1] for k in t], 'concrete')
    col = K.enf('#d8cdbb', .95)
    for (p, q) in ((P(a, W_PRETIL), P(e, W_PRETIL)),):                              # pretil
        L = math.dist(p, q)
        fr = marco_xz(p, (q[0] - p[0], q[1] - p[1]), y)
        caja(B, 'mp_enfoscado', fr, 0, L, -.02, .82, -.12, .12, col, '', 'lm', ctx=ctx, cubre='k', sup='plaster')
        caja(B, 'mp_enfoscado', fr, 0, L, 1.22, ALTO_PRETIL, -.12, .12, col, '', 'lm', sup='plaster')
        asp = [L * k - .30 for k in (.24, .78)]                                  # aspilleras
        for u, v in zip([0] + [s + .60 for s in asp], asp + [L]):
            caja(B, 'mp_enfoscado', fr, u, v, .82, 1.22, -.12, .12, col, '', 'lm', sup='plaster')
        for g, m in ((fr.sub(0, 0, .12), [(s, .82, s + .60, 1.22) for s in asp]), (reves(fr, L, -.12), [(L - s - .60, .82, L - s, 1.22) for s in asp])):     # las dos caras, por paños enteros con sus aspilleras
            k = max(1, math.ceil(L / 5.5))
            cor = [0.0] + [min((x for x in (L * i / k, L * i / k + .8, L * i / k - .8) if all(not h[0] - .1 < x < h[2] + .1 for h in m)), key=lambda x: abs(x - L * i / k)) for i in range(1, k)] + [L]
            for u, v in zip(cor, cor[1:]):
                b.muro(B, 'mp_enfoscado', g, L, -.02, ALTO_PRETIL, [h for h in m if h[0] >= u and h[2] <= v], col, 'lm', None, u=(u + (.012 if u else 0), v))        # la rendija de un centímetro impide que el horneado junte los paños
                if u:                                                              # y se ve como una junta de dilatación
                    B.poly('mp_enfoscado', [g.p(*x) for x in ((u - .02, -.02, -.005), (u + .03, -.02, -.005), (u + .03, ALTO_PRETIL, -.005), (u - .02, ALTO_PRETIL, -.005))], gris(col, .45), 'vc')
        for u in asp:                                                              # y el grueso del muro en cada una
            for q in ([(u, .82, .12), (u + .6, .82, .12), (u + .6, .82, -.12), (u, .82, -.12)], [(u, 1.22, -.12), (u + .6, 1.22, -.12), (u + .6, 1.22, .12), (u, 1.22, .12)],
                      [(u, .82, .12), (u, .82, -.12), (u, 1.22, -.12), (u, 1.22, .12)], [(u + .6, .82, -.12), (u + .6, .82, .12), (u + .6, 1.22, .12), (u + .6, 1.22, -.12)]):
                B.poly('mp_enfoscado', [fr.p(*x) for x in q], col, 'vc')
        B.box_frame('mp_hormigon', fr, -.03, L + .03, ALTO_PRETIL, ALTO_PRETIL + .07, -.16, .16, (1.6, 1.55, 1.46, 1), 'vc', 'fktlr')
        for g in ((0, 0), (0, .02)):                                               # y por encima no se anda: lo que choca sigue hasta los 3,4 m
            q = [fr.p(0, ALTO_PRETIL, g[1]), fr.p(L, ALTO_PRETIL, g[1]), fr.p(L, 3.4, g[1]), fr.p(0, 3.4, g[1])]
            col_quad(B, q if g[1] else q[::-1], 'plaster')
    for u in (a, e):                                                                # celosías de lamas a los dos lados
        p, q = P(u, W_PRETIL), fondo(u, -.2)
        L = math.dist(p, q)
        fr = marco_xz(p, (q[0] - p[0], q[1] - p[1]), y)
        n = max(1, int(L / 3 + .5))
        for i in range(n):
            B.box_frame('louver', fr, L * i / n + .04, L * (i + 1) / n - .04, .10, 2.0, -.03, .03, K.pint('#a9a294'), 'lm', 'fkt')
        for i in range(n + 1):
            B.box_frame('flat', fr, L * i / n - .035, L * i / n + .035, 0, 2.05, -.04, .04, K.liso('#6d675c', .5), 'vc', 'frltk')
        col_quad(B, [fr.p(0, 0, 0), fr.p(L + .6, 0, 0), fr.p(L + .6, 2.9, 0), fr.p(0, 2.9, 0)], 'metal')          # sobresale: no se rodea por encima del peto
        ctx.cover.append(dict(p=[round(fr.p(L / 2, 0, .5)[0], 2), y, round(fr.p(L / 2, 0, .5)[2], 2)], n=[round(fr.W[0], 3), 0.0, round(fr.W[2], 3)], h=2.0))
    # casetón
    u0, u1, top = U_PAS[0] + .1, U_FIN + .1, y + 2.45
    casa = [P(u0, W_CAJA + .12), P(u1, W_CAJA + .12), fondo(u1), fondo(u0)]
    if b.area(casa) < 0:
        casa = casa[::-1]
    for i in range(4):
        fr, W = b.marco(casa[i], casa[(i + 1) % 4])
        delante = fr.W[0] * FR.W[0] + fr.W[2] * FR.W[2] > .9
        pu = [(.35, y, 2.10, y + 2.12)] if delante else []                           # puerta hacia la plaza, junto a la llegada
        b.muro(B, 'mp_enfoscado', fr, W, y - .05, top + .2, pu, col, 'lm', None)
        col_muro(B, fr, W, [(0, y), (W, y), (W, top + 1.5), (0, top + 1.5)], pu)
        g = reves(fr, W, -.12)
        b.muro(B, 'plaster', g, W, y, top, [(W - h[2], h[1], W - h[0], h[3]) for h in pu], COL_PARED, 'lm', None)
        for h in pu:
            c = K.liso('#6e1b26', .45)
            for x0, x1, v0, v1, q in ((h[0] - .05, h[0], h[1], h[3] + .05, 'frk'), (h[2], h[2] + .05, h[1], h[3] + .05, 'flk'), (h[0], h[2], h[3], h[3] + .05, 'fkb')):
                B.box_frame('flat', fr, x0, x1, v0, v1, -.12, .02, c, 'vc', q)
    b.tapa(B, 'plaster', [casa], top, (.92, .91, .88, 1), 'lm', abajo=True)
    b.tapa(B, 'mp_hormigon', [casa], top + .2, (1.0, .62, .46, 1), 'lm', colision='concrete')
    luminarias(B, ctx, [P((u0 + u1) / 2, -13.8)], top, 3000, 900, 'portal', .6, (FR.U[0], FR.U[2]), .2)
    # lo que ya está dibujado arriba y ahora tiene que chocar: claraboyas y bancadas de aire (hasta 1,9 m: subido encima se veía todo por encima del pretil)
    yaw = math.atan2(-FR.U[2], FR.U[0])
    for u, w, sx, h, sz in ((26.6, -9.0, 6.0, 1.9, 4.2), (13.4, -8.2, 2.4, 1.9, 2.4), (14.7, -10.6, 3.4, 1.9, .7), (31.6, -9.8, 3.4, 1.9, .7), (21.2, -4.6, .3, .7, .3), (19.6, -6.0, .1, 3.0, .1)):
        x, z = P(u, w)
        B.collider_obox([x, y, z], [sx, h, sz], yaw, 'metal')
        if sx > 2:
            for s in (-1, 1):
                q = P(u, w + s * (sz / 2 + .45))
                ctx.cover.append(dict(p=[round(q[0], 2), y, round(q[1], 2)], n=[round(s * FR.W[0], 3), 0.0, round(s * FR.W[2], 3)], h=h))
    B.probes.append((P(22, -6)[0], y + 1.6, P(22, -6)[1]))


# ------------------------------------------------------------------------------------------------ anejos del patio
def edificio_oeste(O):
    O.vecino(EO.PLANTA if b.area(EO.PLANTA) > 0 else EO.PLANTA[::-1], EO.Y_PETO, Y2)
    for f in (_traseras, _bajo, _escalera, _oficinas, _hierro, _azotea):
        O.luego(f)
    # local de la avenida, pegado al ala sur; tienda con dos escaparates
    # (lo que se ve detrás de las lunas, los rótulos y los toldos: pz_v_oeste.py)
    luna = lambda col: dict(color=col, luz=False, sucio=.2)  # noqa: E731
    O.parte(REF + '_part4', 4.40, color='#e7dcc4', caras='n', paso=3.0, zoc='#9c8f78', tinte_cub=(.95, .60, .46, 1),
            extra=[('s', 2.3, 'y', 2.8, .05, 2.5, luna('#5b3a26')), ('s', 6.0, 'y', 2.6, .05, 2.5, luna('#3f5a4a'))])
    # bar bajo de la avenida
    O.parte(REF + '_part5', 2.75, peto=.25, color='#efe9da', caras='eo', paso=3.4, zoc='#7e8c86',
            extra=[('s', 2.4, 'y', 2.4, .05, 2.2, luna('#7a2f28')), ('s', 6.1, 'y', 2.6, .05, 2.2, luna('#7a2f28'))])
    # el bar del patio, de una planta, con su porche hacia el jardín
    O.parte(REF + '_part1', 3.06, peto=.30, color='#f0e7d3', caras='nseo', paso=3.1, an=1.3, zoc='#8f6a4a', puerta=[(-42.0, -136.5), (-49.4, -128.5)], puerta_col='#3f5a4a')
    # tira del norte y caseta del jardín
    O.parte(REF + '_part2', 5.0, color='#e2d8c6', caras='eo', paso=3.0, an=1.1)
    O.parte(REF + '_part6', 2.32, peto=.12, color='#c9d2c0', caras='', puerta='s', tinte_cub=(.55, .72, .48, 1))


EDIFICIOS = {REF: edificio_oeste}
