"""El edificio de ladrillo con el garaje de puertas granate (7525709): se entra en el garaje, que es una de las salidas del mapa.

Hueco exacto del trazado: (−31…−13,5, 40,4…51,8) a 17,90 con 2,70 de alto; puertas en x = −31, z 41,4…44,6 y 48…51; muros en x = −26,35 (46…51,4) y x = −23 (40,6…43,4).
"""
import math

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_viste as V
from . import cl_edif_comun as E
from .cl_edif_comun import t, flat, caja, quad, quad_h

REFS = ('7525709CF2472S',)
Y, TECHO = 17.90, 2.70
F1, PISO = Y + 3.05, 2.85
LAD, ALB, ROJO, GRANATE, CREMA = '#a9502f', '#e0b184', '#9c3a36', '#6e1b26', '#ead9bd'
XO, XE, ZN, ZS = -31.2, -13.2, 40.2, 52.0                          # caras de fuera del cuerpo del garaje
PUERTAS = ((41.3, 44.7), (47.9, 50.95))


def _arco(cx, cz, r, a0, a1, n=5):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cz + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def declara(O):
    r = .75
    esq = _arco(XO + r, ZS - r, r, math.pi, math.pi / 2)            # esquina redonda hacia el paseo
    ring = [(XO, ZN), (XE, ZN), (XE, ZS)] + esq[::-1]
    gris_h = t('mp_hormigon', '#a7a196')
    pb = O.cuerpo('7525709_garaje', ring, det=0, y=Y, alto=3.05, peto=0, color=LAD, mat='mp_ladrillo', caras='', sucio=0, zoc=None, cubierta=False, puerta=None, choca=True, topa=0, carp=GRANATE,
                  interior=dict(muro=.45, techo=TECHO, suelo='mp_hormigon', tinte_suelo=gris_h, mat='mp_enfoscado', pared=t('mp_enfoscado', '#d9d4c6'), cielo=t('mp_enfoscado', '#c9c5b9')))
    for z0, z1 in PUERTAS:
        pb.extra = (*pb.extra, ((XO - .1, (z0 + z1) / 2), 'x', z1 - z0, 0.0, 2.46, dict(cerco=False)))
    O.hueco(pb, 's', -3.1, 'p', 1.9, 2.3, color='#7c2f2b', portal=True, fondo=.42)
    for u in (3.0, 7.2):
        O.hueco(pb, 's', u, 'v', 1.5, .5, v0=2.1, hojas=3, baja=0, persiana=None, color=GRANATE)
    s_ = .006                                                       # las plantas de viviendas, 6 mm por fuera del ladrillo del bajo: se montan 10 cm y en el mismo plano parpadeaban
    alto = [(XO - s_, ZN - s_), (XE + s_, ZN - s_), (XE + s_, ZS + s_)] + _arco(XO + r, ZS - r, r + s_, math.pi, math.pi / 2)[::-1]
    al = O.cuerpo('7525709_alto', alto, det=0, base=F1, y=F1, alto=PISO * 3, n=3, pb=PISO, piso=PISO, peto=1.15, color=ALB, caras='', sucio=0, carp='#e8e3d6', persiana='#e4dccb', choca=False)
    O.hueco(al, 's', [2.2, 7.2, 12.2], 'b', 2.3, pisos=(0, 1, 2))
    O.hueco(al, 's', [4.6, 9.7], 'v', 1.1, pisos=(0, 1, 2))
    O.hueco(al, 'o', [2.0, 6.6], 'b', 2.1, pisos=(0, 1, 2))
    O.hueco(al, 'o', [4.4, 8.9], 'v', 1.0, pisos=(0, 1, 2))
    O.hueco(al, 'e', [2.0, 5.5, 9.0], 'v', 1.3, pisos=(0, 1, 2))
    # el ala del norte: cuatro plantas a lo largo de la calle, con el cuerpo de la terraza baja
    no = O.cuerpo('7525709_norte', [(-27.4, 12.8), (-14.4, 13.0), (-14.4, ZN), (-27.4, ZN)], det=1, y=18.05, alto=11.5, n=4, pb=2.95, piso=PISO, peto=1.1, color=ALB, caras='', sucio=0, carp='#e8e3d6', persiana='#e4dccb', choca=False)
    O.hueco(no, 'o', lambda W: [W * (i + .30) / 5 for i in range(5)], 'b', 2.2, pisos=(1, 2, 3))
    O.hueco(no, 'o', lambda W: [W * (i + .74) / 5 for i in range(5)], 'v', 1.1, pisos=(0, 1, 2, 3))
    O.hueco(no, 'e', lambda W: [W * (i + .30) / 5 for i in range(5)], 'b', 2.2, pisos=(0, 1, 2, 3))
    O.hueco(no, 'e', lambda W: [W * (i + .74) / 5 for i in range(5)], 'v', 1.1, pisos=(0, 1, 2, 3))
    O.cuerpo('7525709_punta', [(-23.2, 7.4), (-13.4, 7.5), (-13.4, 13.0), (-23.2, 12.8)], det=2, y=18.05, alto=10.4, n=3, pb=3.0, piso=2.9, peto=.9, color=LAD, mat='mp_ladrillo', paso=3.2, caras='neo', choca=False)
    O.cuerpo('7525709_terraza', [(-32.2, 13.3), (-29.2, 13.3), (-29.3, 40.0), (-32.2, 40.0)], det=1, y=18.05, alto=.9, peto=.75, color=LAD, mat='mp_ladrillo', caras='', zoc=None, sucio=0, choca=False)
    O.luego(fachada, pb, al, no, _ref='7525709')
    O.luego(garaje, pb, _ref='7525709')


def _ladrillo(O, c, fr, u0, u1, v0, v1, w=.09, w0=0.0, caras='frl', k=1.0):
    caja(O.B, 'mp_ladrillo', fr, u0, u1, v0, v1, w0, w, t('mp_ladrillo', LAD, k), caras)


def fachada(O, pb, al, no):
    B = O.B
    chapa = dict(tipo='chapa', alto=1.0, col=ROJO, remate='#7b2b29', canto=CREMA, separa=5.0, toldos=.35, toldo_col='#c77a45', rayas='#eadfc8', vida=.75)
    E.galeria(O, al, 's', [(1.1, -1.05)], (0, 1, 2), 1.25, **chapa)
    E.galeria(O, al, 'o', [(.15, -1.05)], (0, 1, 2), 1.15, lados='lr', **{**chapa, 'separa': 5.5})
    E.galeria(O, no, 'o', [(1.0, -.6)], (1, 2, 3), 1.2, **{**chapa, 'separa': 5.2})
    E.galeria(O, no, 'e', [(.6, -.6)], (1, 2, 3), 1.5, **{**chapa, 'separa': 5.2})
    # ladrillo: la esquina redonda de arriba abajo, machones entre pisos, testeros y el peto corrido
    top = al.cima
    i0 = [i for i, p in enumerate(al.ring) if math.dist(p, (XO, ZS - .75)) < .01 or math.dist(p, (XO + .75, ZS)) < .01]
    i0, i1 = min(i0), max(i0)
    arc = al.ring[i0:i1 + 1]
    if b.area(al.ring) > 0:
        arc = arc[::-1]                                                           # de izquierda a derecha visto desde fuera
    ext = b.desplaza(arc[::-1], .09)[::-1]
    b.cinta(B, 'mp_ladrillo', [(x, F1 - .3, z) for x, z in ext], [(x, top + .02, z) for x, z in ext], t('mp_ladrillo', '#9c4a34'), 'lm', True)
    for c, cara, hs in ((al, 's', (0.0, 5.75, 10.95, -.0)), (al, 'o', (5.45,))):
        fr, W = O.pano(c, cara)
        for u in hs:
            u = W - .30 if u == 0 and hs.index(u) > 0 else u
            _ladrillo(O, c, fr, u, u + .32, F1, top, .10)
    fr, W = O.pano(al, 'e')
    _ladrillo(O, al, fr, 0, W, F1, F1 + .35, .05, caras='ft')
    for f, W in (O.pano(al, 's'), O.pano(al, 'o'), O.pano(no, 'o'), O.pano(no, 'e')):
        v = al.alero if abs(f.p(0, 0)[2] - ZS) < .2 or abs(f.p(W, 0)[2] - ZN) < .2 and f.W[0] < -.5 and f.p(0, 0)[0] < -30 else no.alero
        _ladrillo(O, al, f, 0, W, v + .1, v + (al.cima - al.alero if v == al.alero else no.cima - no.alero) + .01, .07, caras='fb')
    for cara in 'oe':
        fr, W = O.pano(no, cara)
        for i in range(6):
            u = min(W - .34, W * i / 5)
            _ladrillo(O, no, fr, u, u + .34, 18.0, no.cima, .10)
    for c, cara in ((al, 's'), (al, 'o'), (no, 'e'), (no, 'o')):
        E.manchas(O, c, cara, 3, fuerza=.6)
    # imposta de hormigón sobre la planta baja, rótulo del vado y rejillas de ventilación
    fs, Ws = O.pano(pb, 's')
    fo, Wo = O.pano(pb, 'o')
    for f, W in ((fs, Ws), (fo, Wo)):
        caja(B, 'mp_hormigon', f, 0, W, F1 - .36, F1 - .06, 0, .05, t('mp_hormigon', '#c9c0ae'), 'ftb')
    U = lambda z: fo.p(0, 0)[2] - z if fo.U[2] < 0 else z - fo.p(0, 0)[2]  # noqa: E731
    for k, (z0, z1) in enumerate(PUERTAS):
        a, e = sorted((U(z0), U(z1)))
        marco = t('mp_chapa', GRANATE)
        caja(B, 'mp_chapa', fo, a - .09, a + .05, Y + .05, Y + 2.56, -.20, .05, marco, 'frlk', 'vc')
        caja(B, 'mp_chapa', fo, e - .05, e + .09, Y + .05, Y + 2.56, -.20, .05, marco, 'frlk', 'vc')
        caja(B, 'mp_chapa', fo, a + .05, e - .05, Y + 2.42, Y + 2.56, -.20, .05, marco, 'fkb', 'vc')
        _basculante(O, fo, a + .07, e - .07)
        C.col_quad(B, [fo.p(a, Y + 2.46, 0), fo.p(e, Y + 2.46, 0), fo.p(e, F1, 0), fo.p(a, F1, 0)], 'brick')
        # rampa de la acera a la solera
        y0 = O.suelo(XO - .85, (z0 + z1) / 2)
        P = [fo.p(a, y0 + .004, .80), fo.p(e, y0 + .004, .80), fo.p(e, Y + .004, 0), fo.p(a, Y + .004, 0)]
        B.quad_uv('mp_hormigon', P, [(0, 0), (e - a, 0), (e - a, .85), (0, .85)], t('mp_hormigon', '#9f998c'), 'lm')
        C.col_quad(B, P)
        for u, d in ((a, 1), (e, -1)):
            q = [fo.p(u, y0 - .3, .80), fo.p(u, y0 + .004, .80), fo.p(u, Y + .004, 0), fo.p(u, Y - .3, 0)]
            B.quad_uv('mp_hormigon', q if d > 0 else q[::-1], [(0, 0), (0, .3), (.8, .3), (.8, 0)], t('mp_hormigon', '#8f897c'), 'vc')
        quad(B, 'mp_hormigon', fo, a, y0 - .3, e, y0 + .004, .80, t('mp_hormigon', '#8f897c'), 'vc')
        quad_h(B, 'mp_hormigon', fo, a, e, Y + .002, -.46, 0, t('mp_hormigon', '#9f998c'))
        for u in (a - .09, e + .09):                                              # guardacantos pisados por los coches
            B.cylinder('flat', fo.p(u, Y + .05, .12), .07, .55, 8, flat('#c9a227' if k else '#8f9294', .5), 'vc', (False, True), radius_top=.06)
    K.letras(B, 'GUAL PERMANENT', fo.sub((U(PUERTAS[0][0]) + U(PUERTAS[0][1])) / 2 - .95, Y + 2.66, .052), .13, .004, '#e9e4d8', ancho=1.9, res=2)
    f = fo.sub(U(46.3), Y + 1.55, .0)
    K.bloque(B, 'flat', f, -.20, .20, 0, .52, 0, .02, .006, flat('#e9e6dd', .5), 'u', 1)
    B.cylinder('flat', f.p(0, .31, .02), .165, .004, 20, flat('#a32a26', .5), 'vc', (False, True), axis=f.W)
    B.cylinder('flat', f.p(0, .31, .024), .125, .002, 20, flat('#2f4f8c', .5), 'vc', (False, True), axis=f.W)
    B.box_frame('flat', E.Frame(f.p(0, .31, .027), (f.U[0] * .707, .707, f.U[2] * .707), (-f.U[0] * .707, .707, -f.U[2] * .707), f.W), -.13, .13, -.02, .02, 0, .002, flat('#a32a26', .5), 'vc', 'f')
    K.letras(B, 'GUAL', f.sub(-.13, .05, .021), .075, .002, '#2a2a2c', ancho=.26, res=2)
    V.bajante(B, fs, .45 + .9, O.suelo(-30.0, 52.3), F1 - .4, '#8d5a44', .07, .05, clave='gar')
    V.contadores(B, fs, 1.9, O.suelo(-28.5, 52.3) + .75, 2, 'gar', .6)
    K.calca(B, 'humitat', fs, 3.2, O.suelo(-28, 52.3) + .3, .006, 2.2, .6, .7, trozo=0)
    K.calca(B, 'pintada_a', fo, U(46.3), Y + .95, .006, 1.7, .9, .55, trozo=0)
    E.caseton(O, al, -18.5, 46.0, 4.2, 3.4, 2.5, col=LAD)
    E.trastos(O, no, 5)


def _basculante(O, fr, a, e):
    """Puerta basculante granate, abierta: la hoja queda tumbada bajo el techo y asoma un palmo a la calle. Con sus brazos, guías y contrapeso."""
    B = O.B
    g, m = t('mp_chapa', GRANATE), flat('#8f9294', .4)
    v0, v1 = Y + 2.33, Y + 2.38
    n = 9
    for i in range(n):                                                             # nervios de la hoja, que es lo que se ve desde abajo
        u0, u1 = a + (e - a) * i / n, a + (e - a) * (i + 1) / n
        B.box_frame('mp_chapa', fr, u0 + .008, u1 - .008, v0, v1, -1.55, .72, g, 'vc', 'bt' + ('l' if i == 0 else '') + ('r' if i == n - 1 else ''))
        B.box_frame('flat', fr, u0 - .008, u0 + .008, v0 + .012, v1, -1.55, .70, flat(GRANATE, .6, .5), 'vc', 'b')
    for w0, w1 in ((.70, .76), (-1.58, -1.52)):
        B.box_frame('mp_chapa', fr, a, e, v0 - .02, v1 + .02, w0, w1, g, 'vc', 'fkltrb')
    for u, s in ((a - .03, 1), (e + .03, -1)):
        B.tube('flat', [fr.p(u + s * .05, Y + 1.25, -.30), fr.p(u + s * .05, v0, -.95)], .016, seg=5, color=m)
        B.box_frame('flat', fr, u - .03, u + .03, v1, v1 + .05, -2.0, -.45, m, 'vc', 'frlb')
        B.box_frame('flat', fr, min(u, u + s * .10), max(u, u + s * .10), Y + .02, Y + 2.3, -.58, -.47, flat(GRANATE, .55, .8), 'vc', 'frlk')


# ------------------------------------------------------------------------------------------------ dentro
def garaje(O, pb):
    B, ctx = O.B, O.ctx
    r = b.azar('garaje')
    gota = t('mp_enfoscado', '#d9d4c6')
    # los dos muros del trazado, rematados en pilar con banda amarilla y negra
    for (x, z0, z1, g, punta) in ((-26.35, 46.0, 51.55, .50, 46.0), (-23.0, 40.65, 43.4, .40, 43.4)):
        C.tabique(B, (x, z0), (x, z1), Y - .02, Y + TECHO, g, (), gota, 'mp_enfoscado', 'pq')
        s = 1 if punta == z0 else -1
        zc = punta + s * .24
        a = g + .06
        B.obox('mp_hormigon', (x, Y - .02, zc), (a, TECHO + .02, .5), 0, t('mp_hormigon', '#b3ada1'), 'lm', 'frlk')
        for k in range(6):
            B.obox('flat', (x, Y + .12 + .16 * k, zc), (a + .012, .16, .512), 0, flat('#c9a227' if k % 2 else '#232426', .6), 'vc', 'frlk')
        B.collider_obox([x, Y, zc], [a, TECHO, .5], 0.0, 'concrete')
    fn = Frame((-30.75, Y, ZN + .45), (1, 0, 0), (0, 1, 0), (0, 0, 1))             # pared norte, mirando al sur
    fs = Frame((-13.65, Y, ZS - .45), (-1, 0, 0), (0, 1, 0), (0, 0, -1))           # pared sur, mirando al norte
    fe = Frame((-13.65, Y, ZN + .45), (0, 0, 1), (0, 1, 0), (-1, 0, 0))            # pared del fondo (este)
    fw = Frame((-30.75, Y, ZS - .45), (0, 0, -1), (0, 1, 0), (1, 0, 0))            # pared de las puertas
    for f, L, cortes in ((fn, 17.1, ()), (fs, 17.1, ()), (fe, 10.9, ()), (fw, 10.9, ((.5, 3.6), (6.85, 10.25)))):
        x = 0.0
        for c0, c1 in (*cortes, (L, L)):                                           # franja baja pintada de gris y raya granate
            if c0 - x > .05:
                caja(B, 'mp_enfoscado', f, x, c0, 0, 1.05, 0, .006, t('mp_enfoscado', '#9d9a92'), 'f')
                B.box_frame('flat', f, x, c0, 1.05, 1.12, 0, .008, flat('#7a2a2e', .6), 'vc', 'ft')
            x = c1
    # los muros de en medio, por las dos caras: la misma franja, y algo colgado en cada una
    oo, ee, o2, e2 = (Frame((x, Y, z), (0, 0, u), (0, 1, 0), (w, 0, 0)) for x, z, u, w in ((-26.60, 46.49, 1, -1), (-26.10, 51.40, -1, 1), (-23.20, 40.86, 1, -1), (-22.80, 42.90, -1, 1)))
    for f, L in ((oo, 4.9), (ee, 4.9), (o2, 2.04), (e2, 2.04)):
        caja(B, 'mp_enfoscado', f, 0, L, 0, 1.05, 0, .006, t('mp_enfoscado', '#9d9a92'), 'f')
        B.box_frame('flat', f, 0, L, 1.05, 1.12, 0, .008, flat('#7a2a2e', .6), 'vc', 'ft')
    V.letras(B, 'SORTIDA', ee.sub(1.15, 1.52, .008), .26, 0, '#7a2a2e', ancho=1.9, res=3)
    roja = flat('#7a2a2e', .6)                                                     # flecha pintada hacia el hueco que lleva a las puertas
    quad(B, 'flat', ee, 3.28, 1.63, 3.74, 1.67, .008, roja, 'vc')
    for d in (-1, 1):
        P = [ee.p(u, 1.65 + d * v, .0085) for u, v in ((3.76, 0), (3.54, .17), (3.49, .14), (3.69, 0))]
        B.quad_uv('flat', P[::-1] if d < 0 else P, [(0, 0), (1, 0), (1, 1), (0, 1)], roja, 'vc')
    _bici(B, oo.sub(1.72, 1.12, 0), '#3d6b52')
    K.rotulo(B, 'extintor', oo.sub(.55, 1.9, 0), 0, 0, .01, .3, .3, trozo=9, dorso=False)
    ctx.prop('extinguisher_01', -26.72, 47.05, -1.571, y=Y)
    for u, v, a, h, c in ((3.55, 1.25, .46, .62, '#b9bcbd'), (4.10, 1.38, .34, .46, '#c9c6bc')):
        K.bloque(B, 'flat', oo, u, u + a, v, v + h, 0, .14, .008, flat(c, .5), 'v', 1, True, 2)
        _tapa_armario(B, oo, u, v, a, h, .14, c)
        B.box_frame('flat', oo, u + a / 2 - .02, u + a / 2 + .02, v + h, TECHO, 0, .035, flat('#a9a69c', .5), 'vc', 'frl')
    B.tube('flat', [oo.p(0, TECHO - .30, .02), oo.p(4.9, TECHO - .30, .02)], .012, seg=5, color=flat('#b9b6ad', .5))
    for f, n, u, v, an, h in ((oo, 'humitat', 1.2, .34, 2.2, .6), (ee, 'xorro_a', 1.0, TECHO - .55, 1.4, 1.0), (ee, 'fregat', 3.6, .55, 1.6, .7), (o2, 'fregat', 1.0, .5, 1.4, .7), (e2, 'humitat', 1.0, .34, 1.8, .6), (o2, 'xorro_b', 1.3, TECHO - .5, 1.2, .9)):
        K.calca(B, n, f, u, v, .012, an, h, .75, trozo=0)
    K.rotulo(B, 'risc', o2, .6, 1.62, .004, .18, .165, trozo=9, dorso=False)
    K.caja_registro(B, o2, .6, 1.35, .16)
    B.tube('flat', [o2.p(.6, 1.43, .018), o2.p(.6, TECHO - .1, .018)], .011, seg=5, color=flat('#b9b6ad', .5))
    K.caja_registro(B, e2, 1.2, 1.5, .12)
    B.tube('flat', [e2.p(1.2, 1.56, .018), e2.p(1.2, TECHO - .1, .018)], .011, seg=5, color=flat('#b9b6ad', .5))
    for f, us in ((fs, (1.2, 5.2, 8.6)), (fn, (11.0, 15.2)), (fe, (5.4,))):        # pilastras
        for u in us:
            caja(B, 'mp_hormigon', f, u - .2, u + .2, 0, TECHO, 0, .16, t('mp_hormigon', '#b3ada1'), 'frl')
            B.box_frame('flat', f, u - .205, u + .205, .15, .62, 0, .166, flat('#c9a227', .6), 'vc', 'frlt')
    # jácenas y el paso de tubos por el techo
    for x in (-26.35, -23.0, -18.2):
        caja(B, 'mp_hormigon', C.marco_xz((x, ZN + .45), (0, 1), Y), 0, 10.9, TECHO - .10, TECHO, -.2, .2, t('mp_hormigon', '#b9b3a7'), 'fkb')
    pvc, gal, roj = flat('#9a5a34', .5), flat('#a2a6a8', .35), flat('#9c2b26', .5)
    for z, rr, col, y in ((50.9, .055, pvc, .20), (50.72, .035, flat('#cfcac0', .5), .17), (41.15, .06, pvc, .22)):
        B.tube('flat', [(-30.6, Y + TECHO - y, z), (-22.0, Y + TECHO - y - .03, z), (-13.8, Y + TECHO - y - .06, z)], rr, seg=8, color=col)
        for x in (-29.0, -25.2, -21.4, -17.6, -14.6):
            B.box_frame('flat', C.marco_xz((x, z), (1, 0), Y), -.012, .012, TECHO - y - rr - .05, TECHO, -rr - .012, rr + .012, gal, 'vc', 'lr')
    B.tube('flat', [(-16.0, Y + TECHO - .25, 50.9), (-16.0, Y + 1.5, 51.3), (-16.0, Y, 51.42)], .055, seg=8, color=pvc)
    B.tube('flat', [(-30.4, Y + TECHO - .12, 45.6), (-22.5, Y + TECHO - .12, 45.6), (-22.5, Y + TECHO - .12, 50.2), (-14.2, Y + TECHO - .12, 50.2)], .022, seg=6, color=roj)
    f = C.marco_xz((-22.4, 49.35), (1, 0), Y)                                       # conducto de ventilación con sus rejillas
    K.bloque(B, 'mp_chapa', f, 0, 8.6, TECHO - .29, TECHO - .03, -.2, .2, .01, t('mp_chapa', '#b7bbbd'), 'u', 1, True, 1.2)
    for u in (1.2, 3.6, 6.0):
        B.box_frame('flat', f, u, u + .5, TECHO - .25, TECHO - .08, -.204, -.2, flat('#3d4042', .5), 'vc', 'k')
        for i in range(5):
            B.box_frame('flat', f, u, u + .5, TECHO - .24 + .034 * i, TECHO - .228 + .034 * i, -.215, -.2, gal, 'vc', 'kb')
    # fluorescentes: los encendidos, con su luz en el horno
    for k, (x, z) in enumerate(((-28.7, 43.0), (-28.7, 49.4), (-24.7, 45.0), (-20.6, 42.6), (-20.6, 47.4), (-16.0, 42.6), (-16.0, 47.4))):
        on = k != 3
        K.tubo_techo(B, C.marco_xz((x, z), (1, 0), Y + TECHO - (.1 if k in (2,) else 0)), 1.24, .9 if on else .06, tubos=2 if k % 2 else 1, pantalla=True)
        if on:
            ctx.luz(x, Y + TECHO - .28, z, (.93, .97, 1.0), 9.0, 8.5, solo_noche=False)
    # plazas pintadas, flecha y rodadas
    ray = (1.1, 1.08, 1.0, 1)
    for x in (-21.9, -19.45, -17.0, -14.55):
        quad_suelo(B, 'mp_pintura', x, 48.9, .10, 4.9, ray)
    quad_suelo(B, 'mp_pintura', -18.2, 46.45, 7.45, .10, ray)
    for x in (-20.3, -17.85, -15.4):
        quad_suelo(B, 'mp_pintura', x, 42.9, .10, 4.3, ray)
    for n, x, z, g, an in (('rodada', -28.6, 43.0, 1.57, 4.0), ('rodada', -24.8, 44.9, 1.9, 4.2), ('rodada', -20.6, 45.2, 1.5, 4.0), ('rodada', -29.0, 49.5, 1.57, 3.2), ('taca', -18.2, 48.9, .4, 1.6), ('taca', -20.7, 49.6, 1.9, 1.1), ('taca', -16.2, 42.4, 2.8, 1.3), ('fulles', -30.3, 44.2, .3, 1.4)):
        K.calca_suelo(B, n, x, Y + .004, z, g, ancho=an, alto=an * (.55 if n == 'rodada' else .8), fuerza=.85)
    for x in (-20.7, -18.2, -15.8):                                                # topes de goma al fondo de las plazas
        K.bloque(B, 'flat', C.marco_xz((x - .8, 50.75), (1, 0), Y), 0, 1.6, 0, .09, -.06, .06, .02, flat('#232426', .8), 'u', 1)
    # puertas: trasteros, escalera y ascensor
    for u, n in ((9.4, 'TRASTERS'), (13.2, ''), (14.35, '')):
        _puerta(B, fn, u, '#8f979a' if n != 'TRASTERS' else '#6f7f78', n)
    _puerta(B, fe, 7.2, '#a8312b', 'ESCALA', vidrio=True)
    K.emergencia(B, fe.sub(8.52, 2.20, 0), .05)
    K.emergencia(B, fn.sub(10.52, 2.20, 0), .05)
    # contra las paredes, sin salir más de 45 cm: estantería, bicis, ruedas, cajas, cuadros
    q = fe.sub(.5, 0, 0)
    _estante(O, q, 3.4, r)
    for pid, x, z, yaw, esc in (('tire_stack_01', -14.05, 47.0, 0.4, .62), ('extinguisher_01', -23.9, 51.42, 3.1416, 1.0), ('extinguisher_01', -25.95, 46.9, 1.571, 1.0), ('ladder_wood_01', -29.0, 40.8, 0.0, .9), ('toolbox_01', -14.0, 44.9, 1.3, 1.0)):
        ctx.prop(pid, x, z, yaw, y=Y, escala=esc)
    K.rotulo(B, 'extintor', fs.sub(10.25, 1.9, 0), 0, 0, .01, .3, .3, trozo=9, dorso=False)
    _bici(B, fs.sub(2.0, 1.05, .0), '#2f5f86')
    _bici(B, fs.sub(3.5, 1.12, .0), '#a5402b')
    _cuadro(B, fw.sub(4.1, 0, 0))
    _manguera(B, fs.sub(11.6, 1.0, 0))
    for u, a, h, c in ((6.0, .42, .34, '#b08a5c'), (6.45, .36, .28, '#b58f62'), (6.12, .38, .30, '#a98355')):
        y = 0 if c != '#a98355' else .34
        caja(B, 'mp_enfoscado', fs, u, u + a, y, y + h, .02, .38, t('mp_enfoscado', c), 'frlt', 'vc')
    for f, u, n, an, h in ((fs, 7.0, 'humitat', 2.4, .6), (fn, 4.0, 'xorro_a', 1.6, 1.1), (fe, 9.3, 'xorro_b', 1.4, 1.1), (fn, 12.2, 'fregat', 1.4, .6)):
        K.calca(B, n, f, u, h / 2 + .05 if n in ('humitat', 'fregat') else TECHO - .6, .012, an, h, .7, trozo=0)
    # tubos de la instalación eléctrica y sus cajas
    for f, P in ((fn, [(1.0, TECHO - .25), (1.0, 1.4)]), (fn, [(.6, TECHO - .25), (16.8, TECHO - .25)]), (fs, [(.4, TECHO - .45), (12.0, TECHO - .45)]), (fe, [(4.6, TECHO - .2), (4.6, 1.3)])):
        B.tube('flat', [f.p(u, v, .018) for u, v in P], .011, seg=5, color=flat('#b9b6ad', .5))
        K.caja_registro(B, f, *P[-1], .12)


def quad_suelo(B, mat, x, z, dx, dz, col, y=Y + .004):
    P = [(x - dx / 2, y, z + dz / 2), (x + dx / 2, y, z + dz / 2), (x + dx / 2, y, z - dz / 2), (x - dx / 2, y, z - dz / 2)]
    B.quad_uv(mat, P, [(p[0], -p[2]) for p in P], col, 'vc')


def _puerta(B, f, u, col, texto='', an=.82, h=2.05, vidrio=False):
    c = t('mp_chapa', col)
    E.cerco(B, f, u - .05, u + an + .05, 0, h + .05, 0, .05, .05, flat(col, .5, .75), 0)
    caja(B, 'mp_chapa', f, u, u + an, .01, h, 0, .022, c, 'f', 'vc')
    if vidrio:
        caja(B, 'flat', f, u + .22, u + an - .22, 1.15, 1.75, .022, .026, (.04, .05, .055, .12), 'f', 'vc')
    else:
        for i in range(6):
            B.box_frame('flat', f, u + .16, u + an - .16, .22 + .05 * i, .24 + .05 * i, .022, .03, flat(col, .5, .6), 'vc', 'fb')
    B.box_frame('flat', f, u + an - .12, u + an - .08, .98, 1.16, .022, .03, K.ACERO, 'vc', 'frltb')
    B.tube('flat', [f.p(u + an - .10, 1.08, .03), f.p(u + an - .10, 1.08, .07), f.p(u + an - .23, 1.08, .07)], .010, seg=5, color=K.ACERO)
    if texto:
        K.letras(B, texto, f.sub(u + an / 2 - .28, h + .14, .004), .10, .002, '#3b3d40', ancho=.56, res=1)


def _estante(O, f, L, r):
    """Estantería de ángulo ranurado con cajas, botes y trastos."""
    B = O.B
    gal = flat('#8f9698', .4)
    for i in range(4):
        u = L * i / 3
        for w in (.02, .40):
            B.box_frame('flat', f, max(0, u - .02), min(L, u + .02), 0, 2.0, w - .015, w + .015, gal, 'vc', 'frlk')
    for v in (.12, .72, 1.32, 1.92):
        caja(B, 'mp_chapa', f, 0, L, v, v + .03, .0, .42, t('mp_chapa', '#9aa0a2'), 'ftb', 'vc')
        u = .08
        while u < L - .3 and v < 1.9:
            a, h = r.uniform(.18, .45), r.uniform(.14, .42)
            k = r.random()
            if k < .55:
                caja(B, 'mp_enfoscado', f, u, u + a, v + .03, v + .03 + h, .04, .38, t('mp_enfoscado', r.choice(('#b08a5c', '#a98355', '#bfa27a', '#c9c5ba')), r.uniform(.8, 1.05)), 'frlt', 'vc')
            elif k < .85:
                B.cylinder('flat', f.p(u + .1, v + .03, .2), .09, min(.3, h), 9, flat(r.choice(('#a5402b', '#2f5f86', '#c9c5ba', '#4b6a5e', '#c9a227')), .4), 'vc', (False, True))
                a = .2
            u += a + r.uniform(.03, .2)
    c = f.p(L / 2, 0, .21)
    B.collider_obox([round(q, 3) for q in c], [round(L, 2), 2.0, .42], round(math.atan2(-f.U[2], f.U[0]), 5), 'metal')


def _tapa_armario(B, f, u, v, a, h, w, c):
    """La puerta de un armario de contadores: su junta, tres ranuras de aire arriba y abajo, mirilla, cerradura y bisagras."""
    osc_, x0, x1, y0, y1 = flat('#3b3d3f', .7), u + .028, u + a - .028, v + .028, v + h - .028
    B.box_frame('flat', f, x0, x1, y0, y1, w, w + .001, osc_, 'vc', 'f')
    B.box_frame('flat', f, x0 + .005, x1 - .005, y0 + .005, y1 - .005, w, w + .007, flat(c, .45, .93), 'vc', 'frltb')
    m = (x0 + x1) / 2
    for s in (y1 - .05, y0 + .05):
        for i in range(3):
            B.box_frame('flat', f, m - a * .2, m + a * .2, s - .017 + .013 * i, s - .011 + .013 * i, w + .007, w + .008, osc_, 'vc', 'f')
    if h > .6:
        B.box_frame('flat', f, m - a * .24, m + a * .24, v + h * .58, v + h * .76, w + .007, w + .011, osc_, 'vc', 'frltb')
        B.box_frame('flat', f, m - a * .24 + .012, m + a * .24 - .012, v + h * .58 + .012, v + h * .76 - .012, w + .011, w + .012, (.05, .06, .065, .12), 'vc', 'f')
    B.cylinder('flat', f.p(x1 - .045, v + h * .46, w + .007), .011, .006, 8, K.ACERO, 'vc', (False, True), axis=f.W)
    for s in (.2, .8):
        B.box_frame('flat', f, x0 - .012, x0 + .006, v + h * s - .03, v + h * s + .03, w, w + .012, K.ACERO, 'vc', 'frltb')


def _bici(B, f, col):
    """Bicicleta colgada de la pared por las ruedas."""
    c, n = flat(col, .4), flat('#1f2022', .7)
    for u in (0, 1.02):
        P = [f.p(u + .33 * math.cos(a), .33 * math.sin(a), .10) for a in (2 * math.pi * i / 26 for i in range(27))]
        B.tube('flat', P, .016, seg=5, color=n)
        for i in range(9):
            a = math.pi * i / 9
            B.tube('flat', [f.p(u - .32 * math.cos(a), -.32 * math.sin(a), .10), f.p(u + .32 * math.cos(a), .32 * math.sin(a), .10)], .002, seg=3, color=K.ACERO)
    A = dict(t=(0, 0), d=(1.02, 0), p=(.42, -.04), s=(.30, .50), m=(.86, .48))
    for x, y in (('t', 'p'), ('t', 's'), ('p', 's'), ('p', 'm'), ('s', 'm'), ('m', 'd')):
        B.tube('flat', [f.p(*A[x], .10), f.p(*A[y], .10)], .016, seg=6, color=c)
    B.tube('flat', [f.p(.30, .50, .10), f.p(.28, .60, .10)], .012, seg=5, color=n)
    B.box_frame('flat', f, .15, .40, .59, .63, .05, .15, n, 'vc', 'frltb')
    B.tube('flat', [f.p(.86, .48, .10), f.p(.84, .60, .10), f.p(.84, .60, .34)], .012, seg=5, color=n)
    for u in (0, 1.02):
        B.tube('flat', [f.p(u, .42, 0), f.p(u, .42, .14), f.p(u, .36, .14)], .012, seg=5, color=K.ACERO)


def _cuadro(B, f):
    """Armarios de contadores y el cuadro de la finca."""
    for u, v, a, h, c in ((0, .55, .78, 1.25, '#c9c6bc'), (.84, .75, .62, .85, '#b9bcbd'), (1.52, .9, .36, .5, '#8f979a')):
        K.bloque(B, 'flat', f, u, u + a, v, v + h, 0, .17, .008, flat(c, .5), 'v', 1, True, 2)
        _tapa_armario(B, f, u, v, a, h, .17, c)
    K.rotulo(B, 'risc', f, .39, 1.45, .177, .18, .165, trozo=9, dorso=False)
    for u in (.2, .5, 1.1, 1.7):
        B.box_frame('flat', f, u - .025, u + .025, 1.35 if u > 1.5 else 1.58, TECHO, 0, .04, flat('#a9a69c', .5), 'vc', 'frl')


def _manguera(B, f):
    """Boca de incendio en su armario de cristal."""
    roj = flat('#a32a26', .4)
    K.bloque(B, 'flat', f, 0, .68, 0, .78, 0, .20, .01, roj, 'v', 1, True, 2)
    B.box_frame('flat', f, .06, .62, .06, .72, .20, .203, flat('#1d2022', .15), 'vc', 'f')
    P = [f.p(.34 + (.10 + .018 * i / 7) * math.cos(i * .8), .39 + (.10 + .018 * i / 7) * math.sin(i * .8), .206) for i in range(28)]
    B.tube('flat', P, .009, seg=4, color=flat('#d9d4c6', .6))
