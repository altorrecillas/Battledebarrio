"""Supermercado de la avenida (inventado: «Gregal»): sala de venta y trastienda en las que se entra, y la azotea, a la que se sube por dentro
y por la escalera de hierro del muelle. Planta y alturas, del Catastro y el LiDAR; la distribución es inventada."""
import math

from . import base as b
from . import carpinteria as K
from .pz_edif_comun import baranda, caja, col_muro, col_quad, escalera, losa, luminarias, marco_xz, pantalla, quad, reves, tabique, umbral

REF = '6820101CF2462S'
# ------------------------------------------------------------------ medidas (cotas sobre el mar; planta en ejes de juego)
PISO, TECHO, CUBIERTA, PETO = 22.50, 4.20, 28.13, .55
BLANCO, AZUL, GRIS = '#eceeed', '#1f4f94', '#9aa0a3'
TABIQUE_Z = -36.0                                            # de aquí hacia el mar, trastienda
# puertas y lunas: punto de la fachada, clase, ancho, alféizar, alto
PUERTAS = [((-62.2, -44.0), 2.40, 2.40), ((-38.6, -63.6), 2.00, 2.40), ((-33.7, -39.6), 1.80, 2.20), ((-51.2, -19.6), 1.80, 2.20)]
LUNAS = [((-59.0, -69.3), 3.0), ((-55.3, -68.3), 3.0), ((-51.6, -67.2), 3.0), ((-47.9, -66.2), 3.0), ((-44.2, -65.2), 3.0), ((-62.2, -48.9), 3.4), ((-62.2, -39.4), 3.4)]
MUELLE = (-45.3, -24.5)                                      # portón de la descarga
# caja de la escalera interior: x0, x1, z0, z1. Dentro, dos tramos de metro y medio con meseta al este
CAJA = (-51.0, -43.3, -32.15, -28.75)
ALTO_CAJA = 2.45
# escalera de hierro del muelle: u de la fachada SE (0 = esquina de la calle, 27,3 = esquina de la plaza)
HIERRO = dict(pie=25.6, ancho=1.70, huella=.27, meseta=1.8)
GONDOLAS_Z = (-59.6, -56.0, -52.4, -48.8)                    # filas de estanterías; pasillos de 2,5 m
LUCES = [(-56, -63), (-48, -62), (-40, -60), (-56, -54), (-48, -54), (-39, -54), (-57, -46), (-48, -46), (-39, -46), (-52, -39), (-40, -39)]
LUCES_T = [(-58, -33.4), (-39.5, -33.4), (-52.5, -25.0), (-46.5, -27.0)]


def supermercado(O):
    x0, x1, z0, z1 = CAJA
    hueco = [(x0 + 1.45, z0 + .10), (x1 - .10, z0 + .10), (x1 - .10, z1 - .10), (x0 + 1.45, z1 - .10)]
    puertas = [(p, 'x', w, 0.0, h, dict(color='#c9cdd0')) for p, w, h in PUERTAS]
    lunas = [(p, 'y', w, .45 if p[1] < -60 else .30, 2.75, dict(color=AZUL, lum=60.0)) for p, w in LUNAS]
    # el muelle: hueco de persiana cerrado, solo se ve
    s = O.cuerpo(REF + '_part1', O.anillo(REF + '_part1'), y=PISO, alto=CUBIERTA - PISO, peto=PETO, color=BLANCO, zoc=GRIS, zoc_h=.70, caras='', persiana=None,
                 tinte_cub=(1.5, 1.5, 1.48, 1), azotea=dict(hueco=[hueco]), extra=puertas + lunas + [(MUELLE, 'g', 3.4, -.02, 3.1, dict(color='#c3c7c8'))],
                 interior=dict(muro=.28, techo=TECHO, pared=(.95, .96, .96, 1), tinte_suelo=(1.05, 1.03, 1.0, 1), hueco_techo=[hueco]))
    O.cuerpo(REF + '_part2', O.anillo(REF + '_part2'), alto=7.02, peto=.45, n=2, pb=3.6, piso=3.0, color='#dfe3e4', zoc=GRIS, caras='os', paso=4.2, an=1.6, hv=(1.3, .9), carp=AZUL,
             tinte_cub=(1.5, 1.5, 1.48, 1), puerta='s', puerta_col='#6d7377')
    O.luego(_fachada, s)
    O.luego(_sala)
    O.luego(_trastienda)
    O.luego(_escalera_interior)
    O.luego(_escalera_hierro, s)
    O.luego(_azotea)
    O.luego(_pantallas, s)
    for p, w, h in PUERTAS:
        i, u = O.cerca(s, p)
        O.luego(_umbral, s, i, u, w)


def _umbral(O, c, i, u, w):
    fr, _ = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    umbral(O.B, O.ctx, fr, u - w / 2, u + w / 2, PISO)


def _fachada(O, c):
    """Franja azul, letras y marquesinas de las dos entradas."""
    B, noche = O.B, O.ctx.noche
    azul = K.pint(AZUL)
    for p, w, h in PUERTAS[:2]:                                                    # marquesina
        i, u = O.cerca(c, p)
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        B.box_frame('mp_metal_pintado', fr, u - w / 2 - 1.0, u + w / 2 + 1.0, PISO + 2.85, PISO + 3.10, 0, 1.6, azul, 'lm', 'ftblr')
        B.box_frame('emit', fr, u - w / 2 - .4, u + w / 2 + .4, PISO + 2.845, PISO + 2.85, .5, .9, (1.0, .97, .92, .28 if noche else .02), 'nb', 'b')
    i, _ = O.cerca(c, (-48.0, -66.2))
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    quad(B, 'mp_metal_pintado', fr, .4, PISO + 4.15, W - .4, PISO + 5.25, .035, azul, 'lm')
    K.letras(B, 'GREGAL', fr.sub(W * .5 - 4.2, PISO + 4.40, .04), .62, .05, '#f3f4f2', 'gotica', .02, ancho=5.6)
    j, _ = O.cerca(c, (-62.2, -50.0))
    f2, W2 = b.marco(c.ring[j], c.ring[(j + 1) % len(c.ring)])
    u = O.cerca(c, (-62.2, -44.0))[1]
    quad(B, 'mp_metal_pintado', f2, u - 9.5, PISO + 4.15, u + 9.5, PISO + 5.25, .035, azul, 'lm')
    K.letras(B, 'GREGAL', f2.sub(u - 2.8, PISO + 4.40, .04), .62, .05, '#f3f4f2', 'gotica', .02, ancho=5.6)
    if noche:
        import fotometria as F
        for f, x in ((fr, W * .5), (f2, u)):
            F.rotulo(O.ctx, f.p(x, PISO + 4.7, .12), f.W, 6.0, .8, K=5500, luminancia=140.0)


def _gondola(O, x0, x1, z, alto=1.65, fondo=.95):
    """Estantería de dos caras: cuerpo, baldas marcadas y género en bloques. Se cubre uno detrás."""
    B, r = O.B, b.azar('gondola', round(x0), round(z))
    fr = marco_xz(((x0 + x1) / 2, z), (1, 0), PISO)
    a, f = (x1 - x0) / 2, fondo / 2
    caja(B, 'mp_metal_pintado', fr, -a, a, 0, alto, -.05, .05, K.pint('#d5d8d8'), 'fkt', 'vc', choca=False)
    caja(B, 'mp_metal_pintado', fr, -a, a, 0, .18, -f, f, K.pint('#6f777b'), 'fklr', 'vc', choca=False)
    B.collider_obox([round((x0 + x1) / 2, 3), PISO, z], [round(2 * a, 3), alto, fondo], 0.0, 'metal')
    for s in (-1, 1):
        for v in (.18, .60, 1.02, 1.40):
            w0, w1 = sorted((s * .05, s * f))
            B.box_frame('mp_metal_pintado', fr, -a, a, v - .03, v, w0, w1, K.pint('#e2e4e3'), 'vc', 'ft' if s > 0 else 'kt')
            u = -a + .05
            while u < a - .3 and v < 1.4:                                          # cajas y envases, agrupados por color
                w = min(r.uniform(.5, 1.1), a - .05 - u)
                h = r.uniform(.24, .34)
                q = sorted((s * .06, s * (f - r.uniform(.04, .16))))
                B.box_frame('flat', fr, u, u + w, v, v + h, q[0], q[1], K.liso(r.choice(('#b8442f', '#d9a036', '#e8e2cf', '#3f7f4f', '#2f5f93', '#c9c4b6', '#7a4a2a', '#d8d9d4')), .55), 'vc', ('f' if s > 0 else 'k') + 't')
                u += w + r.uniform(.03, .2)
    for s in (-1, 1):                                                              # cabeceras
        B.box_frame('mp_metal_pintado', fr, s * a - .02, s * a + .02, 0, alto, -f, f, K.pint('#e2e4e3'), 'vc', 'lr')
        O.ctx.cover.append(dict(p=[round(fr.O[0] + s * (a + .45), 2), PISO, z], n=[s, 0.0, 0.0], h=alto))


def _sala(O):
    B, ctx = O.B, O.ctx
    tabique(B, (-61.86, TABIQUE_Z), (-33.98, TABIQUE_Z), PISO, PISO + TECHO, .16, [(2.0, 4.0, 2.3), (21.4, 23.4, 2.3)], (.94, .95, .95, 1))
    for z in GONDOLAS_Z:                                                           # filas partidas por un pasillo central de 2,6 m
        _gondola(O, -54.0, -47.4, z)
        _gondola(O, -44.8, -38.2 if z > -58 else -39.6, z)
    fr = marco_xz((-46.1, -44.9), (1, 0), PISO)
    for x0, x1 in ((-7.6, -1.6), (1.4, 7.2)):                                      # arcones de congelados: a media altura
        caja(B, 'mp_metal_pintado', fr, x0, x1, 0, .92, -.55, .55, K.pint('#e9ebea'), 'frltk', ctx=ctx, cubre='fk', sup='metal')
        B.box_frame('flat', fr, x0 + .12, x1 - .12, .92, .925, -.42, .42, K.liso('#26343a', .1), 'vc', 't')
        B.box_frame('mp_metal_pintado', fr, x0, x1, .30, .42, -.555, .555, K.pint(AZUL), 'vc', 'fk')
    w = marco_xz((-34.0, -60.0), (0, 1), PISO)                                      # neveras murales en el muro ciego: u = z + 60, w hacia −x
    caja(B, 'mp_metal_pintado', w, .4, 18.6, 0, 2.05, .02, .80, K.pint('#d9dcdc'), 'flrt', ctx=ctx, sup='metal')
    for i in range(7):
        B.box_frame('emit' if ctx.noche else 'flat', w, .5 + i * 2.6, 2.95 + i * 2.6, .45, 1.85, .80, .81, (.90, .96, 1.0, .05) if ctx.noche else K.liso('#aebcc2', .2), 'nb' if ctx.noche else 'vc', 'f')
    s = marco_xz((-60.6, TABIQUE_Z - .10), (1, 0), PISO)                            # mostrador de carne y pescado contra el tabique (u = x + 60,6; w hacia −z negativo)
    for a, e in ((4.6, 12.4), (13.8, 20.0)):
        caja(B, 'mp_azulejo', s, a, e, 0, 1.05, -2.35, -1.55, (1, 1, 1, 1), 'frltk', ctx=ctx, cubre='k')
        B.box_frame('flat', s, a, e, 1.05, 1.35, -2.33, -2.31, K.liso('#cfe0e2', .08), 'vc', 'fk')
    for i, z in enumerate((-62.6, -59.9, -57.2, -54.5)):                            # cajas de cobro, junto a la entrada del aparcamiento
        c = marco_xz((-58.6, z), (1, 0), PISO)
        caja(B, 'mp_metal_pintado', c, -1.1, 1.1, 0, .88, -.36, .36, K.pint('#cfd3d4'), 'frltk', ctx=ctx, cubre='lr', sup='metal')
        B.box_frame('flat', c, -1.0, .4, .88, .885, -.25, .25, K.liso('#1b1c1e', .6), 'vc', 't')
        caja(B, 'flat', c, .55, .85, .88, 1.32, -.16, .12, K.liso('#25272a', .4), 'frltk', 'vc', choca=False)
        if ctx.noche:
            B.box_frame('emit', c, -.2, .2, 1.95, 2.15, -.03, .03, (.35, .85, .45, .12) if i in (1, 2) else (.5, .5, .5, .004), 'nb', 'frlk')
    for x, z in ((-53.0, -64.2), (-48.2, -63.2)):
        g = marco_xz((x, z), (.965, .262), PISO)
        caja(B, 'mp_madera', g, -1.7, 1.7, 0, .85, -.6, .6, (1.6, 1.35, 1.1, 1), 'frltk', ctx=ctx, cubre='fk')
        for k, col in enumerate(('#c8562a', '#d9a62f', '#5f8c3a', '#a52c2c', '#7a9a45')):
            B.box_frame('flat', g, -1.6 + .64 * k, -1.02 + .64 * k, .85, .97, -.5, .5, K.liso(col, .6), 'vc', 'frltk')
    for x, z in ((-56.4, -46.6), (-35.9, -38.2)):                                   # palés de agua
        g = marco_xz((x, z), (1, 0), PISO)
        caja(B, 'flat', g, -.6, .6, 0, 1.25, -.4, .4, K.liso('#7fa3b5', .25), 'frltk', ctx=ctx, cubre='frlk')
    for x, z in ((-46.1, -56.0), (-46.1, -46.9), (-57.6, -50.6)):                   # pilares
        B.obox('mp_enfoscado', (x, PISO, z), (.38, TECHO, .38), 0, K.enf(BLANCO), 'lm', 'frlk')
        B.collider_obox([x, PISO, z], [.38, TECHO, .38], 0, 'concrete')
    luminarias(B, ctx, LUCES, PISO + TECHO, 4600, 4600, 'local', 4.6, (1, 0), .32)
    for x, z in ((-56, -60), (-46, -50), (-38, -42), (-58, -41)):
        B.probes.append((x, PISO + 1.5, z))
    ctx.sonido('amb.ac_unit', -36.0, PISO + 1.5, -52.0, .35, 9)


def _trastienda(O):
    B, ctx = O.B, O.ctx
    for x, z, w, d, h, c in ((-58.0, -31.6, 3.0, 1.0, 2.2, '#8f979b'), (-37.6, -34.2, 2.2, .9, 2.2, '#8f979b'), (-41.6, -30.2, 1.2, 1.0, 1.25, '#a98a5c'), (-50.2, -26.2, 1.2, 1.0, 1.10, '#a98a5c'), (-46.6, -26.6, 1.2, 1.2, 1.4, '#a98a5c'), (-55.4, -26.6, 1.2, .8, 1.15, '#a98a5c')):
        g = marco_xz((x, z), (1, 0), PISO)
        caja(B, 'mp_metal_pintado' if h > 2 else 'mp_madera', g, -w / 2, w / 2, 0, h, -d / 2, d / 2, K.pint(c) if h > 2 else (1.7, 1.45, 1.15, 1), 'frltk', ctx=ctx, cubre='' if h > 2 else 'frlk')
    luminarias(B, ctx, LUCES_T, PISO + TECHO, 4000, 2600, 'local', 1.5, (1, 0), .25)
    B.probes += [(-55.0, PISO + 1.5, -33.0), (-42.0, PISO + 1.5, -31.0)]


def _escalera_interior(O):
    """De la trastienda a la azotea: dos tramos, meseta al este y casetón arriba."""
    B, ctx = O.B, O.ctx
    x0, x1, z0, z1 = CAJA
    H, media = CUBIERTA - PISO, PISO + (CUBIERTA - PISO) / 2
    pie, an = x0 + 1.45, 1.50
    n = int(math.ceil(H / 2 / .176))
    hu = (x1 - .10 - 1.60 - pie) / (n - 1)
    za, zb = z1 - .10 - an / 2, z0 + .10 + an / 2
    escalera(B, (pie, za), (1, 0), an, PISO, media, hu, 'mp_terrazo', (1, 1, 1, 1), n=n)
    escalera(B, (pie + hu * (n - 1), zb), (-1, 0), an, media, CUBIERTA, hu, 'mp_terrazo', (1, 1, 1, 1), n=n)
    xm = pie + hu * (n - 1)
    losa(B, [[(xm, z0 + .08), (x1 - .08, z0 + .08), (x1 - .08, z1 - .08), (xm, z1 - .08)]], media, .16, 'mp_terrazo', (1, 1, 1, 1))
    y1 = PISO + TECHO
    # muros de la caja: abajo, en la trastienda (abierta por el oeste); arriba, el casetón con su puerta al oeste
    for p, q in (((x0 + 1.45, z1), (x1, z1)), ((x1, z1), (x1, z0)), ((x1, z0), (x0 + 1.45, z0))):
        tabique(B, p, q, PISO, CUBIERTA, .14, (), (.93, .93, .92, 1))
    quad(B, 'plaster', marco_xz((x0 + 1.45, z0), (0, 1), 0), 0, y1, z1 - z0, CUBIERTA, 0, (.9, .9, .9, 1), 'lm')
    f = marco_xz((x0 + 1.45, z1), (0, -1), 0)
    quad(B, 'plaster', f, 0, y1, z1 - z0, CUBIERTA, 0, (.9, .9, .9, 1), 'lm')
    baranda(B, [(pie, PISO, za - an / 2 - .02), (xm, media, za - an / 2 - .02)], .95, '#3a4a5a')
    baranda(B, [(pie, CUBIERTA, zb + an / 2 + .02), (xm, media, zb + an / 2 + .02)][::-1], .95, '#3a4a5a')
    baranda(B, [(pie, CUBIERTA, zb + an / 2 + .06), (pie, CUBIERTA, z1 - .1)], 1.0, '#3a4a5a')
    casa, top = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], CUBIERTA + ALTO_CAJA
    col = K.enf('#e2e5e4')
    for i in range(4):
        p, q = casa[i], casa[(i + 1) % 4]
        fr, W = b.marco(p, q)
        pu = [(W - 1.95, CUBIERTA, W - .25, CUBIERTA + 2.12)] if i == 3 else []    # al oeste
        b.muro(B, 'mp_enfoscado', fr, W, CUBIERTA - .05, top + .2, pu, col, 'lm', None)
        col_muro(B, fr, W, [(0, CUBIERTA), (W, CUBIERTA), (W, top + 1.5), (0, top + 1.5)], pu)
        g = reves(fr, W, -.12)
        b.muro(B, 'plaster', g, W, CUBIERTA, top, [(W - h[2], h[1], W - h[0], h[3]) for h in pu], (.92, .92, .91, 1), 'lm', None)
        for h in pu:
            B.box_frame('flat', fr, h[0] - .05, h[0], h[1], h[3] + .05, -.12, .02, K.liso('#6d7377', .5), 'vc', 'frk')
            B.box_frame('flat', fr, h[2], h[2] + .05, h[1], h[3] + .05, -.12, .02, K.liso('#6d7377', .5), 'vc', 'flk')
            B.box_frame('flat', fr, h[0], h[2], h[3], h[3] + .05, -.12, .02, K.liso('#6d7377', .5), 'vc', 'fkb')
    b.tapa(B, 'plaster', [casa], top, (.92, .92, .91, 1), 'lm', abajo=True)
    b.tapa(B, 'mp_hormigon', [casa], top + .2, (1.5, 1.5, 1.48, 1), 'lm', colision='concrete')
    luminarias(B, ctx, [((x0 + x1) / 2, (z0 + z1) / 2)], top, 4000, 1500, 'local', 1.2, (1, 0), .2)


def _escalera_hierro(O, c):
    """Por fuera, pegada a la fachada de la calle: dos tramos con meseta; arriba salva el peto."""
    B, ctx = O.B, O.ctx
    i, _ = O.cerca(c, (-44.0, -25.6))
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    an, hu = HIERRO['ancho'], HIERRO['huella']
    w = .08 + an / 2
    en = lambda u, w_: fr.p(u, 0, w_)  # noqa: E731
    u = HIERRO['pie']
    y0 = O.suelo(*[en(u, w)[k] for k in (0, 2)])
    arriba = c.cima + .04
    n = int(math.ceil((arriba - y0) / .178))
    n1 = n // 2
    t = (arriba - y0) / n
    d = (-fr.U[0], -fr.U[2])
    col = K.pint('#8f979b')
    p = en(u, w)
    _, L1 = escalera(B, (p[0], p[2]), d, an, y0, y0 + n1 * t, hu, 'mp_metal_pintado', col, n=n1, zanca=.10)
    m0 = u - L1
    ym = y0 + n1 * t
    m1 = m0 - HIERRO['meseta']
    losa(B, [[(en(k, v)[0], en(k, v)[2]) for k, v in ((m0, .08), (m0, .08 + an), (m1, .08 + an), (m1, .08))]], ym, .10, 'mp_metal_pintado', col, sup='metal')
    p = en(m1, w)
    _, L2 = escalera(B, (p[0], p[2]), d, an, ym, arriba, hu, 'mp_metal_pintado', col, n=n - n1, zanca=.10)
    a0 = m1 - L2
    a1 = a0 - 1.80
    losa(B, [[(en(k, v)[0], en(k, v)[2]) for k, v in ((a0, -.02), (a0, .08 + an), (a1, .08 + an), (a1, -.02))]], arriba, .10, 'mp_metal_pintado', col, sup='metal')
    f = .08 + an
    q = lambda u_, y: (en(u_, f)[0], y, en(u_, f)[2])  # noqa: E731
    baranda(B, [q(u, y0), q(m0, ym), q(m1, ym), q(a0, arriba), q(a1, arriba)], 1.0, '#6d7377')
    pantalla(B, [q(m1, ym), q(a0, arriba), q(a1, arriba)])                          # por fuera: desde aquí se veía la plaza de punta a punta
    e = en(a1, .08 + an), en(a1, .02)
    baranda(B, [(e[0][0], arriba, e[0][2]), (e[1][0], arriba, e[1][2])], 1.0, '#6d7377')
    for k in (m0 - .1, m1 + .1, a0 - .1, a1 + .1):                                  # pies derechos
        yy = ym if k > m1 else arriba
        z = en(k, f - .06)
        g = O.suelo(z[0], z[2])
        B.obox('mp_metal_pintado', (z[0], g - .1, z[2]), (.09, yy - g, .09), 0, col, 'vc', 'frlk')
        B.collider_obox([z[0], g - .1, z[2]], [.1, yy - g, .1], 0, 'metal')
    # por dentro del peto, un escalón de obra
    s = fr.sub(0, 0, 0)
    caja(B, 'mp_hormigon', s, a1 + .02, a0 - .02, CUBIERTA, CUBIERTA + (arriba - CUBIERTA) / 2, -.95, -.20, (1.4, 1.38, 1.32, 1), 'ktlr', 'vc', sup='concrete')
    O.super_salida = (a0, a1)


def _azotea(O):
    """Bancada de máquinas con su celosía de lamas, claraboyas y conductos: lo que da cobertura arriba."""
    B, ctx, y = O.B, O.ctx, CUBIERTA
    lama = K.pint('#b9bec0')
    pan = [((-51.0, -27.4), (-51.0, -24.6)), ((-49.6, -23.3), (-46.4, -23.3)), ((-43.4, -28.0), (-43.4, -26.6))]
    for p, q in pan:
        L = math.dist(p, q)
        fr = marco_xz(p, (q[0] - p[0], q[1] - p[1]), y)
        caja(B, 'louver', fr, 0, L, .12, 1.75, -.04, .04, lama, 'fktlr', 'lm', ctx=ctx, cubre='fk', sup='metal')
    for x, z, a in ((-49.0, -25.6, 0.0), (-47.4, -25.6, 0.0), (-45.8, -26.2, 0.0), (-49.0, -27.0, math.pi), (-47.4, -27.0, math.pi)):
        ctx.prop('ac_unit_01', x, z, a, y=y + .02)
    for x, z in ((-56.0, -62.0), (-46.0, -58.0), (-56.0, -50.0), (-40.0, -50.0), (-54.0, -39.5), (-39.0, -39.0)):      # claraboyas: a la altura de un agachado
        fr = marco_xz((x, z), (1, 0), y)
        caja(B, 'mp_enfoscado', fr, -1.5, 1.5, 0, .75, -.8, .8, K.enf('#dfe2e1'), 'frlk', 'lm', ctx=ctx, cubre='frlk', sup='concrete')
        B.box_frame('emit' if ctx.noche else 'flat', fr, -1.42, 1.42, .75, .78, -.72, .72, (1.0, .97, .9, .035) if ctx.noche else K.liso('#dfe6e6', .2), 'nb' if ctx.noche else 'vc', 'tfrlk')
    fr = marco_xz((-60.6, -56.0), (0, 1), y)                                        # conducto de ventilación
    caja(B, 'mp_metal_pintado', fr, 0, 9.0, .15, .80, -.35, .35, K.pint('#a9b0b3'), 'frltkb', 'lm', ctx=ctx, cubre='fk', sup='metal')
    for u in (.3, 4.5, 8.7):
        B.box_frame('flat', fr, u - .05, u + .05, 0, .15, -.3, .3, K.liso('#6d7377', .5), 'vc', 'frlk')
    B.probes.append((-48.0, y + 1.6, -45.0))


def _pantallas(O, c):
    """Pantallas de lamas de 2,75 m sobre el peto, como las que esconden la maquinaria: sin ellas, desde aquí se veía el mapa entero (líneas
    de 200 m). Lo que choca sube a 3,9 m para que no se pueda andar por encima. Al desembarcar de la escalera de hierro hay un biombo."""
    B, ctx, y, DE, ALTO = O.B, O.ctx, CUBIERTA, .06, 2.75
    lama, poste = K.pint('#c3c8c9'), K.liso('#6d7377', .5)
    k, _ = O.cerca(c, (-44.0, -25.6))
    a0, a1 = sorted(O.super_salida)

    def pano(fr, u0, u1, w):
        n = max(1, int((u1 - u0) / 2.6 + .5))
        for j in range(n):
            x0, x1 = u0 + (u1 - u0) * j / n, u0 + (u1 - u0) * (j + 1) / n
            B.box_frame('louver', fr, x0 + .03, x1 - .03, .10, ALTO, w - .03, w + .03, lama, 'lm', 'fkt')
            B.box_frame('flat', fr, x0 - .03, x0 + .03, 0, ALTO + .03, w - .05, w + .05, poste, 'vc', 'frlkt')
        B.box_frame('flat', fr, u1 - .03, u1 + .03, 0, ALTO + .03, w - .05, w + .05, poste, 'vc', 'frlkt')
        q = [fr.p(u0, 0, w), fr.p(u1, 0, w), fr.p(u1, 3.9, w), fr.p(u0, 3.9, w)]
        col_quad(B, q, 'metal')
        col_quad(B, q[::-1], 'metal')
        m = max(1, int((u1 - u0) / 7))
        for j in range(m):
            q = fr.p(u0 + (u1 - u0) * (j + .5) / m, 0, w - .55)
            ctx.cover.append(dict(p=[round(q[0], 2), y, round(q[2], 2)], n=[round(-fr.W[0], 3), 0.0, round(-fr.W[2], 3)], h=2.0))
    for i in range(len(c.ring)):
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)], y)
        if W < 1.5:
            continue
        tr = [(DE, W - DE)] if i != k else [(DE, a0 - .05), (a1 + .05, W - DE)]
        for u0, u1 in tr:
            if u1 - u0 > .4:
                pano(fr, u0, u1, -DE)
        if i == k:
            pano(fr, a0 - 2.6, a1 + 2.6, -DE - 2.3)



EDIFICIOS = {REF: supermercado}

