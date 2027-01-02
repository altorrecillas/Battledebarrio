"""Interior de la oficina municipal del Barri de Jaén: vestíbulo con mostrador de atención, máquina de turnos y bancada, y despachos detrás de los dos
tabiques del trazado.

La planta y los huecos salen de ja_edif_sur (OFI y HUECOS). El mostrador va en su sitio y con su medida (3 × 0,8 × 1,1 m, rumbo 8); el resto se pega a las
paredes: entre la puerta norte, la este y la oeste queda siempre un paso de 1,8 m o más. Textos y carteles, inventados.
"""
import math

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_viste as V
from . import ja_edif_comun as J
from . import ja_edif_sur as S
from .ja_int_norte import bulto, cj, corta, suelto

NEGRO, GRIS, CROMO = K.liso('#1d1e20', .45), K.liso('#8d9295', .4), (.62, .63, .64, .22)
BANDAS = ((0.0, 1.05, 'plaster', K.yeso('#a9b8b3')), (1.05, 2.9, 'plaster', K.yeso('#e4e0d6')))
SUELO, CIELO = ('mp_terrazo', (1.28, 1.26, 1.22, 1)), ('plaster', K.yeso('#e9e7e1'))
TABIQUES = [((-8.8, 37.4), (-6.2, 37.7)), ((-3.9, 38.0), (.6, 38.6))]


class Sala:
    """Forro de la sala: suelo, techo, paredes con sus huecos y derrames. caras[i] = (marco interior, ancho): u de izquierda a derecha visto desde dentro."""

    def __init__(self, B, ctx, y, alto):
        self.B, self.y, self.alto = B, y, alto
        O, R = S.obra(B, ctx), S.OFI['sala']
        R = self.ring = R if b.area(R) > 0 else R[::-1]
        n = len(R)
        self.hue = {i: [] for i in range(n)}
        for p, an, al, cu, *q in S.HUECOS + [(p, an, v1, cu, v0, dn) for p, an, dn, v0, v1, cu, _ in S.VENTANAS]:
            alf, abre = (q[0], (q[1] - an) / 2) if len(q) > 1 else (0.0, 0.0)            # en las ventanas: altura del alféizar y lo que se abocina por dentro a cada lado
            o = J.pano(O, O.cuerpos_ja[cu], p)
            A, D = (o.fr.p(o.u + s * an / 2, 0, -.25) for s in (-1, 1))
            A0, D0 = (o.fr.p(o.u + s * an / 2, 0, 0) for s in (-1, 1))
            I = (-o.fr.W[0], -o.fr.W[2])
            mejor = None
            for i in range(n):
                fr, W = b.marco(R[i], R[(i + 1) % n])
                den = I[0] * fr.W[0] + I[1] * fr.W[2]
                if den > -.5:
                    continue
                cor = []
                for q in (A, D):
                    t = ((fr.O[0] - q[0]) * fr.W[0] + (fr.O[2] - q[2]) * fr.W[2]) / den
                    x, z = q[0] + I[0] * t, q[2] + I[1] * t
                    cor.append(((x - fr.O[0]) * fr.U[0] + (z - fr.O[2]) * fr.U[2], t, x, z))
                if min(c[0] for c in cor) > -.05 and max(c[0] for c in cor) < W + .05 and (mejor is None or cor[0][1] < mejor[1][0][1]):
                    mejor = (i, cor, W)
            i, cor, W = mejor
            f = b.marco(R[i], R[(i + 1) % n])[0]
            s = 1 if cor[1][0] > cor[0][0] else -1
            cor = [(c[0] + k * abre, c[1], c[2] + f.U[0] * k * abre, c[3] + f.U[2] * k * abre) for c, k in zip(cor, (-s, s))]
            self.hue[i].append((*sorted((W - cor[0][0], W - cor[1][0])), alf, al))
            self._derrame(A, D, A0, D0, (cor[0][2], 0, cor[0][3]), (cor[1][2], 0, cor[1][3]), al, alf)
        b.tapa(B, SUELO[0], [R], y, SUELO[1], 'lm', giro=.155, colision='tile')
        b.tapa(B, CIELO[0], [R], y + alto, CIELO[1], 'lm', abajo=True, colision='plaster')
        self.caras = []
        for i in range(n):
            fr, W = b.marco(R[i], R[(i + 1) % n], y)
            f, H = C.reves(fr, W, 0.0), [(u0, v0, u1, v1) for u0, u1, v0, v1 in self.hue[i]]
            self.caras.append((f, W, H))
            self.pinta(f, W, H)
            C.col_muro(B, f, W, [(0, -.05), (W, -.05), (W, alto), (0, alto)], H)
        xs, zs = [p[0] for p in R], [p[1] for p in R]
        ctx.audio['indoor'].append(dict(min=[round(min(xs), 2), round(y - .1, 2), round(min(zs), 2)], max=[round(max(xs), 2), round(y + alto, 2), round(max(zs), 2)]))

    def pinta(self, f, W, H=(), a=0.0, tope=2.9):
        """Dos colores de pintura, filete entre los dos y zócalo."""
        for v0, v1, mat, col in BANDAS:
            for x0, x1, v, w in corta((a, W), (v0, min(v1, tope)), list(H)):
                m = max(1, int((x1 - x0) / 3.4 + .5))
                for k in range(m):
                    s, t = x0 + (x1 - x0) * k / m, x0 + (x1 - x0) * (k + 1) / m
                    self.B.quad_uv(mat, [f.p(s, v, 0), f.p(t, v, 0), f.p(t, w, 0), f.p(s, w, 0)], [(s, v), (t, v), (t, w), (s, w)], col, 'lm')
        for x0, x1, v, w in corta((a, W), (1.035, 1.065), list(H)):
            cj(self.B, f, x0, x1, v, w, 0, .012, K.liso('#6f817c', .6), 'ftb')
        for x0, x1, v, w in corta((a, W), (0, .09), list(H)):
            cj(self.B, f, x0, x1, v, w, 0, .014, (.95, .92, .88, 1), 'ft', 'mp_terrazo')

    def _derrame(self, A, D, A0, D0, A1, D1, al, alf=0.0):
        """Costados, techo y piso (o alféizar) entre la fachada y el forro."""
        B, y = self.B, self.y
        P = lambda q, v: (q[0], y + v, q[2])  # noqa: E731
        for q0, q1 in ((A, A1), (D1, D)):
            L = math.dist((q0[0], q0[2]), (q1[0], q1[2]))
            for v0, v1, mat, col in BANDAS:
                e, v0 = min(v1, al), max(v0, alf)
                if e > v0:
                    B.quad_uv(mat, [P(q0, v0), P(q1, v0), P(q1, e), P(q0, e)], [(0, v0), (L, v0), (L, e), (0, e)], col, 'lm')
            C.col_quad(B, [P(q0, alf - .05), P(q1, alf - .05), P(q1, al), P(q0, al)], 'plaster')
        W, F_ = math.dist((A[0], A[2]), (D[0], D[2])), math.dist((A[0], A[2]), (A1[0], A1[2]))
        Q = [P(A, al), P(A1, al), P(D1, al), P(D, al)]
        B.quad_uv('plaster', Q, [(0, 0), (0, F_), (W, F_), (W, 0)], C.gris(BANDAS[1][3], .95), 'lm')
        C.col_quad(B, Q, 'plaster')
        Q = [P(A0, alf), P(D0, alf), P(D1, alf), P(A1, alf)]
        if alf:                                                                  # mármol gastado, con vuelo por dentro
            B.quad_uv('mp_terrazo', Q, [(q[0], q[2]) for q in Q], (1.5, 1.47, 1.40, 1), 'lm')
            C.col_quad(B, Q, 'tile')
            return
        B.quad_uv(SUELO[0], Q, [(q[0], q[2]) for q in Q], SUELO[1], 'lm')
        C.col_quad(B, Q, 'tile')

    def pared(self, x, z):
        """(marco, u) de la pared más cercana a (x, z); v sobre el piso."""
        mejor = None
        for f, W, _ in self.caras:
            u = (x - f.O[0]) * f.U[0] + (z - f.O[2]) * f.U[2]
            d = abs((x - f.O[0]) * f.W[0] + (z - f.O[2]) * f.W[2]) + max(0, -u, u - W) * 2
            if mejor is None or d < mejor[0]:
                mejor = (d, f, min(W, max(0, u)))
        return mejor[1], mejor[2]


# ------------------------------------------------------------------------------------------------ piezas
def _pantalla(B, f, w=0.0, giro=0.0, encendida=False):
    """Monitor sobre su peana, teclado y ratón. Origen: centro de la mesa; mira a +w."""
    c, s = math.cos(giro), math.sin(giro)
    g = Frame(f.p(0, 0, w), tuple(f.U[k] * c - f.W[k] * s for k in range(3)), f.V, tuple(f.W[k] * c + f.U[k] * s for k in range(3)))
    cj(B, g, -.11, .11, 0, .012, -.08, .09, NEGRO, 'frlt')
    cj(B, g, -.025, .025, .012, .16, -.03, -.005, NEGRO, 'frlk')
    cj(B, g, -.27, .27, .12, .45, -.005, .025, NEGRO, 'frltbk')
    B.quad_uv('flat', [g.p(-.255, .137, .029), g.p(.255, .137, .029), g.p(.255, .435, .029), g.p(-.255, .435, .029)], [(0, 0), (1, 0), (1, 1), (0, 1)], (.10, .16, .22, .15) if encendida else (.016, .018, .020, .12), 'vc')
    cj(B, g, -.22, .22, 0, .018, .17, .31, K.liso('#2b2d30', .6), 'frltk')
    cj(B, g, .28, .34, 0, .025, .19, .29, K.liso('#2b2d30', .5), 'frltk')


def _papeles(B, f, u, w, r, n=3):
    for i in range(n):
        a, g = r.uniform(-.25, .25), f.sub(u + r.uniform(-.06, .06), .0035 + .0045 * i, w + r.uniform(-.05, .05))
        c, s = math.cos(a), math.sin(a)
        Q = [g.p(x * c - z * s, 0, x * s + z * c) for x, z in ((-.105, .148), (.105, .148), (.105, -.148), (-.105, -.148))]
        B.quad_uv('flat', Q, [(0, 0), (.2, 0), (.2, .3), (0, .3)], K.liso(r.choice(('#efece4', '#e6e2d4', '#dfe3e0')), .9), 'vc')


def _archivador(B, ctx, f, u, r, n=4, col='#9aa3a5', W=.46, D=.60):
    """Archivador metálico de n cajones; alguno quedó sin cerrar."""
    c, H = K.pint(col), .10 + .31 * n
    cj(B, f, u - W / 2, u + W / 2, .0, H, 0, D, c, 'frlt', 'mp_metal_pintado')
    for i in range(n):
        v, a = .07 + .31 * i, r.choice((0, 0, 0, 0, .05, .16))
        cj(B, f, u - W / 2 + .012, u + W / 2 - .012, v, v + .295, D, D + .018 + a, C.gris(c, r.uniform(.94, 1.03)), 'frltb', 'mp_metal_pintado')
        cj(B, f, u - .06, u + .06, v + .19, v + .215, D + .018 + a, D + .038 + a, CROMO, 'frltb')
        cj(B, f, u - .045, u + .045, v + .225, v + .262, D + .018 + a, D + .022 + a, K.liso('#e9e6dc', .8), 'f')
    bulto(B, ctx, f, u - W / 2, u + W / 2, 0, H, 0, D + .03, 'metal')
    return H


def _estante(B, ctx, f, u0, u1, r, D=.36, H=1.95):
    """Estantería de chapa con archivadores de palanca y cajas de archivo."""
    c = K.pint('#b4b8b8')
    for u in (u0, u1 - .03):
        cj(B, f, u, u + .03, 0, H, 0, D, c, 'frlt', 'mp_metal_pintado')
    cj(B, f, u0, u1, 0, H, 0, .019, C.gris(c, .85), 'f', 'mp_metal_pintado')
    for k in range(5):
        v = .08 + .385 * k
        cj(B, f, u0 + .03, u1 - .03, v, v + .025, .0, D, c, 'ftb', 'mp_metal_pintado')
        if k == 4:
            continue
        x = u0 + .05
        while x < u1 - .14:
            q = r.random()
            if q < .16:
                x += r.uniform(.08, .25)
                continue
            if q < .36:                                                          # caja de archivo definitivo
                a = .11
                cj(B, f, x, x + a, v + .025, v + .285, .04, D - .02, K.liso(r.choice(('#b08d62', '#a58459', '#c9b89a')), .9), 'frlt')
                cj(B, f, x + .03, x + a - .03, v + .15, v + .23, D - .02, D - .0155, K.liso('#efece2', .9), 'f')
            else:
                a = .075
                cj(B, f, x, x + a, v + .025, v + .335, .05, D - .03, K.liso(r.choice(('#2c4460', '#31363b', '#6d2f2f', '#35584a', '#5b6064')), .7), 'frlt')
                cj(B, f, x + .015, x + a - .015, v + .14, v + .27, D - .03, D - .0255, K.liso('#e6e2d6', .9), 'f')
            x += a + .006
    bulto(B, ctx, f, u0, u1, 0, H, 0, D, 'metal')


def _mostrador(B, ctx, y):
    """3 × 0,8 × 1,1 m en el sitio del trazado: frente de tablero con zócalo retranqueado, sobre de madera, puesto bajo accesible y dos pantallas."""
    a = math.radians(8)
    f = Frame((-4.6, y, 34.6), (-math.cos(a), 0, -math.sin(a)), (0, 1, 0), (math.sin(a), 0, -math.cos(a)))         # w hacia la puerta norte
    frente, tapa = K.liso('#dcd8cd', .55), J.tinta('mp_madera', '#8c6a48')
    cj(B, f, -1.47, 1.47, 0, .10, .02, .32, NEGRO, 'frlk')
    cj(B, f, -1.5, 1.5, .10, 1.055, -.02, .36, frente, 'frlk')
    for u in (-1.5, 1.47):                                                       # costados
        cj(B, f, u, u + .03, 0, 1.055, -.40, -.02, frente, 'frlk')
    for i in range(1, 5):                                                        # juntas de los paneles
        u = -1.5 + 3.0 * i / 5
        cj(B, f, u - .005, u + .005, .10, 1.05, .36, .364, K.liso('#77746c', .8), 'f')
    cj(B, f, -1.5, 1.5, .60, .78, .36, .374, K.liso(S.AZUL, .5), 'ftb')
    V.letras(B, 'INFORMACIÓ', f.sub(-.62, .645, 0), .095, color='#f0eee6', w=.379, res=6)
    cj(B, f, -1.5, 1.5, 1.055, 1.10, -.02, .40, tapa, 'frltbk', 'mp_madera')
    cj(B, f, -1.47, 1.47, .68, .705, -.40, -.02, C.gris(frente, .9), 'kltrb')    # la mesa de trabajo, metida en el mueble: por detrás hay una cobertura del trazado a 54 cm
    cj(B, f, -.02, .02, 0, .68, -.36, -.02, C.gris(frente, .8), 'kfrl')
    bulto(B, ctx, f, -1.5, 1.5, 0, 1.10, -.40, .40, 'wood', 'fk')
    B.colliders[-1]['shoot'] = True                                              # para también las balas: el mueble es de «flat», que no las para, y detrás hay una cobertura
    r = b.azar('mostrador')
    g = Frame(f.p(0, .705, -.09), tuple(-k for k in f.U), f.V, tuple(-k for k in f.W))
    for u in (-.72, .78):
        _pantalla(B, g.sub(u, 0, 0), .0, r.uniform(-.1, .1), u > 0)
        _papeles(B, g.sub(0, 0, 0), u + .42, .05, r, 2)
    # el timbre, y nada por encima del tablero: 'shopglass' para las balas y la vista de los bots, y una mampara a la altura de los ojos tapaba una de cada
    # ocho líneas entre la sala y el patio que el trazado da por libres
    K.cil(B, f, .0, 1.10, .22, .035, .03, CROMO, 10, rt=.02)
    cj(B, f, 1.05, 1.27, 1.10, 1.125, .12, .30, K.liso('#31363b', .6), 'frlt')    # bandeja de impresos
    _papeles(B, f.sub(1.16, 1.125, .21), 0, 0, r, 3)
    for i, t in enumerate(('1', '2')):
        u = -.78 if i == 0 else .78
        cj(B, f, u - .11, u + .11, 1.90, 2.12, .03, .06, K.liso(S.AZUL, .5), 'frltbk')
        V.letras(B, t, f.sub(u - .035, 1.95, 0), .13, color='#f2f0e8', w=.063, res=6)
        for k in (-.09, .09):
            B.tube('flat', [f.p(u + k, 2.12, .045), f.p(u + k, 2.89, .045)], .004, seg=3, color=GRIS)
    return f


def _turnos(B, ctx, f, u):
    """Máquina de turnos sobre columna, con su tique asomando, y el cartel."""
    cj(B, f, u - .17, u + .17, 0, .03, .06, .40, K.liso('#55595c', .5), 'frltk')
    cj(B, f, u - .05, u + .05, .03, .95, .17, .27, K.pint('#9aa0a3'), 'frlk', 'mp_metal_pintado')
    cj(B, f, u - .15, u + .15, .95, 1.34, .12, .33, K.liso('#b23a30', .4), 'frltbk')
    cj(B, f, u - .11, u + .11, 1.13, 1.28, .33, .336, K.liso('#e9e6dc', .6), 'f')
    V.letras(B, 'TORN', f.sub(u - .085, 1.175, 0), .055, color='#26282a', w=.338, res=6)
    K.cil(B, f.sub(0, 0, .33), u, 1.065, .0, .028, .012, K.liso('#2f9a58', .4), 12, eje='w', tapas=(False, True))
    cj(B, f, u - .05, u + .05, .985, 1.0, .33, .34, NEGRO, 'f')
    B.quad_uv('flat', [f.p(u - .03, .93, .365), f.p(u + .03, .93, .365), f.p(u + .03, .99, .338), f.p(u - .03, .99, .338)], [(0, 0), (.06, 0), (.06, .07), (0, .07)], K.liso('#f2f0e8', .9), 'vc')
    bulto(B, ctx, f, u - .17, u + .17, 0, 1.34, .06, .40, 'metal')


def _panel_turnos(B, f, u, v):
    """Indicador del turno: números rojos en un cajón negro."""
    cj(B, f, u - .42, u + .42, v, v + .30, 0, .08, NEGRO, 'fkrltb')      # cuelga del techo en medio de la sala: también se ve por detrás
    V.letras(B, 'A 047', f.sub(u - .33, v + .075, 0), .15, color=(.95, .09, .05, .10), w=.083, mat='emit', res=6)


def _bancada(B, ctx, f, u, n=4):
    """Bancada de espera atornillada al suelo: viga de acero, patas en T y asientos de polipropileno azul."""
    p, W = .56, n * .56
    az = K.liso('#3c5f7a', .45)
    cj(B, f, u - W / 2, u + W / 2, .33, .38, .27, .33, GRIS, 'frltbk')
    for x in (u - W / 2 + .3, u + W / 2 - .3):
        cj(B, f, x - .025, x + .025, .03, .33, .275, .325, GRIS, 'frlk')
        cj(B, f, x - .03, x + .03, 0, .03, .06, .56, GRIS, 'frltk')
    for i in range(n):
        g = f.sub(u - W / 2 + p * (i + .5), 0, .30)
        P_ = [(.235, .405), (.20, .435), (-.14, .415), (-.19, .46), (-.245, .80), (-.235, .82)]                    # perfil (w, v)
        for s in (1, -1):
            for (w0, v0), (w1, v1) in zip(P_, P_[1:]):
                Q = [g.p(-.235, v0, w0), g.p(.235, v0, w0), g.p(.235, v1, w1), g.p(-.235, v1, w1)]
                if s < 0:
                    k = .018
                    Q = [g.p(x, v - (k if abs(w1 - w0) > .1 else .004), w - (k if abs(w1 - w0) < .1 else 0)) for x, v, w in ((.235, v0, w0), (-.235, v0, w0), (-.235, v1, w1), (.235, v1, w1))]
                B.quad_uv('plastic', Q, [(0, 0), (.47, 0), (.47, .2), (0, .2)], C.gris(az, .9 if s < 0 else 1.0), 'vc')
    bulto(B, ctx, f, u - W / 2, u + W / 2, 0, .45, .05, .55, 'metal')
    bulto(B, ctx, f, u - W / 2, u + W / 2, .45, .82, .03, .14, 'metal')


def _mesa(B, ctx, f, u, r, W=1.4, D=.70, on=False):
    """Mesa de despacho pegada a la pared: tablero, patas metálicas, buc de cajones y lo de encima."""
    t = K.liso('#c9b692', .5)
    cj(B, f, u - W / 2, u + W / 2, .715, .74, .02, D, t, 'frltb')
    for x in (u - W / 2 + .03, u + W / 2 - .03):
        cj(B, f, x - .02, x + .02, 0, .715, .05, D - .05, GRIS, 'frlk')
    x = u + W / 2 - .48
    cj(B, f, x, x + .40, .06, .62, .08, D - .06, K.pint('#a9aeae'), 'frlt', 'mp_metal_pintado')
    for i in range(3):
        cj(B, f, x + .01, x + .39, .08 + .18 * i, .245 + .18 * i, D - .06, D - .045, K.pint('#b4b8b8'), 'frltb', 'mp_metal_pintado')
        cj(B, f, x + .14, x + .26, .19 + .18 * i, .205 + .18 * i, D - .045, D - .03, CROMO, 'ftb')
    g = f.sub(0, .74, 0)
    _pantalla(B, g.sub(u - .12, 0, .22), 0, r.uniform(-.25, .25), on)
    _papeles(B, g, u + .42, .42, r, 3)
    cj(B, g, u - W / 2 + .06, u - W / 2 + .30, 0, .07, .10, .42, K.liso('#31363b', .6), 'frlt')
    K.cil(B, g, u - .48, 0, .50, .04, .095, K.liso('#b5433a', .4), 9)
    bulto(B, ctx, f, u - W / 2, u + W / 2, 0, .74, .02, D, 'wood')


def _copiadora(B, ctx, f, u):
    c = K.liso('#d5d6d2', .5)
    cj(B, f, u - .30, u + .30, .04, .62, .04, .62, K.liso('#b9bbb8', .5), 'frlt')
    for i in range(3):
        cj(B, f, u - .28, u + .28, .08 + .175 * i, .235 + .175 * i, .62, .632, c, 'frltb')
        cj(B, f, u - .10, u + .10, .19 + .175 * i, .21 + .175 * i, .632, .64, NEGRO, 'f')
    cj(B, f, u - .31, u + .31, .70, .98, .03, .63, c, 'frltb')
    cj(B, f, u - .29, u + .29, .62, .70, .05, .55, NEGRO, 'frl')
    cj(B, f, u - .30, u + .30, .98, 1.07, .04, .58, K.liso('#4b4f52', .5), 'frlt')
    cj(B, f, u + .08, u + .30, .94, .965, .63, .74, NEGRO, 'frltb')
    bulto(B, ctx, f, u - .31, u + .31, 0, 1.07, .03, .64, 'metal')


def _ventana(B, f, u, v, W, H, sol=False):
    """Ventana vista desde dentro: cerco, alféizar de mármol y persiana echada con la luz colándose entre lamas."""
    c = K.pint(S.VERDE)
    for a, e, v0, v1 in ((u - W / 2, u - W / 2 + .06, v, v + H), (u + W / 2 - .06, u + W / 2, v, v + H), (u - W / 2, u + W / 2, v, v + .06), (u - W / 2, u + W / 2, v + H - .06, v + H), (u - .03, u + .03, v, v + H)):
        cj(B, f, a, e, v0, v1, 0, .035, c, 'frltb', 'mp_metal_pintado')
    for a, e in ((u - W / 2 + .06, u - .03), (u + .03, u + W / 2 - .06)):
        B.quad_uv('mp_persiana', [f.p(a, v + .06, .006), f.p(e, v + .06, .006), f.p(e, v + H - .06, .006), f.p(a, v + H - .06, .006)], [(0, 0), (e - a, 0), (e - a, H), (0, H)], J.tinta('mp_persiana', '#b9b6aa' if not sol else '#dcd6c2'), 'vc')
    n = int(H / .14)
    for i in range(1, n):                                                        # rendijas: lo que llega de fuera
        for a, e in ((u - W / 2 + .08, u - .05), (u + .05, u + W / 2 - .08)):
            y = v + .06 + (H - .12) * i / n
            B.quad_uv('emit', [f.p(a, y, .011), f.p(e, y, .011), f.p(e, y + .006, .011), f.p(a, y + .006, .011)], [(0, 0), (1, 0), (1, 1), (0, 1)], (.95, .97, 1.0, .30 if sol else .12), 'nb')
    cj(B, f, u - W / 2 - .05, u + W / 2 + .05, v - .035, v, 0, .13, (1.6, 1.58, 1.52, 1), 'frltb', 'mp_terrazo')


def _cielo(B, ctx, S_):
    """Falso techo de placas: perfiles en T, dos placas manchadas por la gotera de esta noche y una que se ha caído."""
    import numpy as np
    R, y = S_.ring, S_.y + S_.alto
    a = math.atan2(1.6, 9.9)
    U, W = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    col, p0 = K.liso('#dedcd4', .5), (-8.7, 30.8)
    den = b.desplaza(R, -.01, True)

    def cruza(q, d):
        """Trozo de la recta q + t·d que cae dentro de la sala (planta convexa)."""
        t0, t1 = -1e9, 1e9
        for i in range(len(den)):
            m, e = den[i], den[(i + 1) % len(den)]
            n = (e[1] - m[1], m[0] - e[0])
            k, c = d[0] * n[0] + d[1] * n[1], (m[0] - q[0]) * n[0] + (m[1] - q[1]) * n[1]
            if abs(k) < 1e-6:
                if c < 0:
                    return None
                continue
            if k > 0:
                t1 = min(t1, c / k)
            else:
                t0 = max(t0, c / k)
        return (t0, t1) if t1 - t0 > .1 else None
    for d, n in ((U, W), (W, U)):
        for i in range(-2, 26):
            q = (p0[0] + n[0] * .6 * i, p0[1] + n[1] * .6 * i)
            t = cruza(q, d)
            if not t:
                continue
            A, E = ((q[0] + d[0] * k, q[1] + d[1] * k) for k in t)
            h = .012
            Q = [(A[0] - n[0] * h, y - .010, A[1] - n[1] * h), (A[0] + n[0] * h, y - .010, A[1] + n[1] * h), (E[0] + n[0] * h, y - .010, E[1] + n[1] * h), (E[0] - n[0] * h, y - .010, E[1] - n[1] * h)]
            if np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0]))[1] > 0:
                Q = Q[::-1]
            B.quad_uv('flat', Q, [(0, 0), (.02, 0), (.02, 1), (0, 1)], col, 'vc')
    en = lambda i, j: (p0[0] + U[0] * .6 * i + W[0] * .6 * j, p0[1] + U[1] * .6 * i + W[1] * .6 * j)  # noqa: E731
    for i, j, c in ((4, 14, (.26, .20, .13, .9)), (5, 14, (.34, .28, .20, .9)), (4, 15, (.020, .020, .022, 1))):
        P4 = [en(i + .03, j + .03), en(i + .97, j + .03), en(i + .97, j + .97), en(i + .03, j + .97)]
        Q = [(x, y - .006, z) for x, z in P4]
        if np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0]))[1] > 0:
            Q = Q[::-1]
        B.quad_uv('flat', Q, [(0, 0), (1, 0), (1, 1), (0, 1)], c, 'vc')
    x, z = en(4.5, 15.5)
    return x, z


# ------------------------------------------------------------------------------------------------ montar
def construir(B, ctx):
    if getattr(ctx, 'solo_desgaste', False):
        return
    t0 = B.tri_count
    y, r = S.piso_oficina(ctx), b.azar('ofi_int')
    S_ = Sala(B, ctx, y, S.OFI['techo'])
    for p, q in TABIQUES:                                                        # los dos tabiques del trazado (2,8 m; llegan al techo)
        L = math.dist(p, q)
        d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        fr = C.marco_xz(p, d, y)
        g = .07
        S_.pinta(fr.sub(0, 0, g), L)
        S_.pinta(C.reves(fr, L, -g), L)
        for s in (0.0, L):
            for v0, v1, mat, col in BANDAS:
                P_ = [fr.p(s, v0, -g), fr.p(s, v0, g), fr.p(s, v1, g), fr.p(s, v1, -g)]
                B.quad_uv(mat, P_ if s == 0 else P_[::-1], [(0, v0), (.14, v0), (.14, v1), (0, v1)], col, 'vc')
        c = fr.p(L / 2, 0, 0)
        B.collider_obox([round(k, 3) for k in c], [round(L, 3), 2.9, .14], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'plaster')
    _mostrador(B, ctx, y)
    en = S_.pared
    # vestíbulo: turnos junto a la puerta, bancada en la pared oeste, panel, carteles y planta
    f, u = en(-3.55, 31.6)
    _turnos(B, ctx, f, u)
    K.rotulo(B, 'cartell_oficina_a', f, en(.15, 32.2)[1], 1.72, .012, .55, .76, dorso=False)
    f, u = en(-8.85, 32.85)                                                      # bancada de tres, para dejar sitio a los dos lados de la ventana abierta
    _bancada(B, ctx, f, u, 3)
    _ventana(B, f, en(-8.85, 32.4)[1], 1.25, 1.5, 1.0)
    K.rotulo(B, 'mapa_costa', f, en(-8.9, 33.95)[1], 1.78, .012, 1.05, .75, dorso=False)
    a, e = TABIQUES[0]
    L = math.dist(a, e)
    _tablero(B, C.reves(C.marco_xz(a, ((e[0] - a[0]) / L, (e[1] - a[1]) / L), y), L, -.07), 1.25, 1.60)
    p = (-8.15, 31.5)
    ctx.prop('aspidistra_pot_01', *p, .6, y=y)
    f, u = en(1.15, 33.2)
    _ventana(B, f, u, 1.0, 1.2, 1.25, True)
    f, u = en(.75, 37.6)
    K.rotulo(B, 'cartell_oficina_b', f, u, 1.68, .012, .55, .76, dorso=False)
    # indicador colgado sobre el hueco de los despachos, a la vista desde la bancada
    fr = C.marco_xz((-3.9, 37.90), (-.9931, -.1158), y)
    for k in (.55, 1.25):
        B.tube('flat', [fr.p(k, 2.60, 0), fr.p(k, 2.89, 0)], .006, seg=4, color=GRIS)
    _panel_turnos(B, fr if fr.W[2] < 0 else C.reves(fr, 2.3, 0), 1.15 - .25, 2.30)
    # tras el mostrador: archivadores contra el tabique
    a, e = TABIQUES[1]
    L = math.dist(a, e)
    f = C.reves(C.marco_xz(a, ((e[0] - a[0]) / L, (e[1] - a[1]) / L), y), L, -.07)
    x0 = .45
    for i in range(4):
        h = _archivador(B, ctx, f, x0 + .47 * i, r, 4 if i != 2 else 3, ('#9aa3a5', '#9aa3a5', '#8c9a92', '#9aa3a5')[i], D=.46)
        if i == 2:
            ctx.prop('books_stack_01', *(f.p(x0 + .47 * i, 0, .22)[k] for k in (0, 2)), .8, y=y + h)
    K.rotulo(B, 'calendari', f, x0 + 2.35, 1.75, .01, dorso=False)
    ctx.prop('fan_desk_01', *(f.p(x0 + .47 * 1, 0, .22)[k] for k in (0, 2)), math.pi + .15, y=y + 1.34)
    # despachos: dos mesas a la pared este, estanterías al sur y la fotocopiadora
    f, u = en(.05, 40.5)
    _mesa(B, ctx, f, u, r, on=True)
    _mesa(B, ctx, f, en(-.35, 42.6)[1], r)
    _ventana(B, f, en(-.15, 41.6)[1], 1.25, 1.6, 1.0, True)
    for z in (40.5, 42.6):
        g, v = en(.0, z)
        q = g.p(v - .1, 0, 1.02)
        ctx.prop('mp_silla_terraza', q[0], q[2], math.atan2(-g.W[0], -g.W[2]) + r.uniform(-.7, .7), y=y)
    f, W, _ = min(S_.caras, key=lambda c: -c[0].p(c[1] / 2, 0, 0)[2])
    for a_, e_ in ((1.55, 2.95), (2.98, 4.38)):
        _estante(B, ctx, f, a_, e_, r)
    _copiadora(B, ctx, f, 5.05)
    for x in (-8.0, -6.6):
        _ventana(B, f, en(x, 43.5)[1], 1.6, .7, .6, False)
    f, u = en(-9.05, 38.6)
    K.rotulo(B, 'orari', f, u, 1.65, .01, dorso=False)
    ctx.prop('extinguisher_01', *(f.p(u - .55, 0, .14)[k] for k in (0, 2)), math.atan2(f.W[0], f.W[2]), y=y)
    K.rotulo(B, 'extintor', f, u - .55, 1.35, .01, dorso=False)
    # salida de emergencia sobre cada puerta
    for i, (f, W, H) in enumerate(S_.caras):
        for u0, v0, u1, v1 in H:
            if v0 < .1:
                K.emergencia(B, f.sub((u0 + u1) / 2, v1 + .22, .0))
            else:                                                                # cerco y canto del alféizar
                for a, e, w0, w1 in ((u0 - .05, u0, v0 - .05, v1 + .05), (u1, u1 + .05, v0 - .05, v1 + .05), (u0, u1, v1, v1 + .05)):
                    cj(B, f, a, e, w0, w1, 0, .03, K.pint(S.VERDE), 'frltb', 'mp_metal_pintado')
                cj(B, f, u0 - .09, u1 + .09, v0 - .045, v0 + .004, 0, .06, (1.5, 1.47, 1.40, 1), 'frltb', 'mp_terrazo')
    # techo registrable, con gotera: la placa caída, el charco y el cubo que pusieron debajo
    gx, gz = _cielo(B, ctx, S_)
    pl = suelto(gx + .55, gz + .35, y, .7)
    for s in (1, -1):
        Q = [pl.p(-.29, .012, .29), pl.p(.29, .012, .29), pl.p(.29, .06, -.20), pl.p(-.29, .05, -.25)]
        B.quad_uv('plaster', Q if s > 0 else Q[::-1], [(0, 0), (.6, 0), (.6, .6), (0, .6)], K.yeso('#c9bfa8'), 'vc')
    cubo = suelto(gx, gz, y)
    K.cil(B, cubo, 0, 0, 0, .12, .27, K.liso('#3f6d8c', .4), 12, rt=.15, tapas=(False, False))
    K.cil(B, cubo, 0, .002, 0, .118, .268, K.liso('#35607c', .5), 12, rt=.148, tapas=(False, False), dentro=True)
    K.cil(B, cubo, 0, .12, 0, .13, .002, (.10, .11, .11, .05), 12)
    bulto(B, ctx, cubo, -.13, .13, 0, .27, -.13, .13, 'wood')
    K.calca_suelo(B, 'taca', gx + .1, y + .004, gz + .1, .4, fuerza=.55, ancho=1.3, alto=1.1)
    J.charco(B, gx, gz, y, .55, .45, .3, 1.0)
    for x, z in ((-5.2, 29.95 + 1.9), (.7, 35.45), (-8.6, 41.2)):                  # barro de las pisadas en cada puerta
        K.calca_suelo(B, 'greix_a', x, y + .003, z, r.uniform(0, 3), fuerza=.35, tinte=(.8, .66, .5), ancho=1.1, alto=.9)
    # luces: seis pantallas; la de la gotera, apagada
    C.luminarias(B, ctx, [(-6.6, 33.2), (-2.2, 33.8), (-4.6, 36.2), (-7.2, 40.6), (-2.6, 41.2)], y + S_.alto, 4300, 2600, 'local', 1.2, (math.cos(.155), math.sin(.155)))
    print(f'[int_sur] oficina: {B.tri_count - t0} triángulos, piso {y}')


def _tablero(B, f, u, v):
    S._tablon(B, f.sub(u, v, 0), 1.1, .8)
