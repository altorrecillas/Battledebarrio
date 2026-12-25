"""La entrada norte de Albanchez: carretera, puente, glorieta, el gran muro con su graderío y el mirador de Calle Norte,
la Fuente de los Caños, el lavadero con su parque, y las dos obras del llano (H10 y H11).

Medido sobre las fotos (vistas.json) y la ortofoto. Marco de la fuente: u a lo largo del muro (0 en el extremo NE), w hacia
la hondonada. El bar H09 lo dibuja casas.py con sus fachadas medidas: aquí solo va su terraza.
"""
import math

import numpy as np

from . import base as b

RESERVA = {'04004A00100435_part1'}                       # el lavadero: en el Catastro está girado; aquí va como se ve en la ortofoto
ENTERAS = ('carretera', 'apartadero', 'acera_roja', 'glorieta_anillo', 'fuente', 'rampa_fuente', 'pie_muro',
           'graderio_1', 'graderio_2', 'graderio_3', 'graderio_4', 'graderio_4.2', 'mirador')
# hondonada del lavadero: patio de cantos al pie de la fuente y parque, con el pilón
PARQUE = [(-40.2, -78.8), (-44.2, -80.6), (-50.0, -81.2), (-57.0, -83.5), (-57.5, -91.0), (-53.5, -99.5), (-47.0, -105.5), (-38.0, -107.5),
          (-31.5, -106.0), (-29.6, -98.0), (-30.2, -93.4), (-33.8, -89.6), (-36.6, -83.6)]
MONUMENTO = (-144.5, 156.5, math.radians(-35))           # su sitio de verdad, en la carretera de abajo (no está en la glorieta)

GLORIETA, R_ANILLO, R_ISLA = (-66.3, -45.0), 5.15, 2.8
FA, FB = (-36.42, -77.30), (-24.70, -88.70)               # el muro de la fuente, de SO a NE
NEGRO = b.HIERRO
CAL = (0.97, 0.96, 0.93, 1.0)
GALV = (0.60, 0.61, 0.62, 1.0)


BAL, R_BAL = (37.4, -60.4), 5.83                          # H10: el foso redondo del llano
BALSA = [(BAL[0] + (R_BAL + .02) * math.cos(2 * math.pi * i / 36), BAL[1] + (R_BAL + .02) * math.sin(2 * math.pi * i / 36)) for i in range(36)]


# la franja entre la carretera y el muro de la calle de la Huerta (foto 055): borde del asfalto y pie del muro
# los vértices exactos de la calzada: a unos centímetros de ellos quedaba entre los dos una tira de tierra a la cota del campo, en el aire
PASEO = [(-67.638, -32.548), (-75.245, -22.876), (-77.396, -20.077), (-79.455, -17.267), (-81.485, -14.327), (-83.485, -11.207), (-87.495, -4.807), (-89.526, -1.716), (-91.616, 1.414), (-93.826, 4.764), (-96.196, 8.454)]
PIE_HUERTA = [(-80.28, 9.77), (-79.69, 5.92), (-79.4, 4.0), (-78.57, .23), (-77.73, -3.53), (-76.9, -7.3), (-76.06, -11.17), (-75.21, -15.03), (-74.56, -16.9), (-72.8, -20.5), (-71.04, -24.1), (-69.28, -27.7), (-68.4, -29.5)]


def _arcen(D):
    """El cebreado de la entrada se sale de la calzada del Catastro: asfalto hasta el guardarraíl. (anillo, borde común, borde de fuera)"""
    r = [tuple(map(float, p[:2])) for p in D.zona('carretera').anillos[0]]
    i, j = (min(range(len(r)), key=lambda k: math.dist(r[k], q)) for q in ((-91.9, -10.2), (-80.2, -42.0)))
    comun = r[i:j + 1] if i < j else r[j:i + 1][::-1]
    fuera = [(-81.5, -38.0), (-83.75, -29.2), (-89.2, -20.2), (-94.7, -11.6)]
    return comun + fuera, comun, fuera


def _acera_puente(D):
    """Pasado el puente la calzada y la acera de la ortofoto son más anchas que la zona del Catastro: (anillo, borde de la zona, borde
    del asfalto, borde de fuera)."""
    r = [tuple(map(float, p[:2])) for p in D.zona('carretera').anillos[0]]
    i = min(range(len(r)), key=lambda k: math.dist(r[k], (10.23, -111.04)))
    j = min(range(len(r)), key=lambda k: math.dist(r[k], (19.48, -139.01)))
    dentro = r[i:j - 1:-1] if i > j else r[i:j + 1]
    asfalto = [(10.23, -111.04), (11.25, -112.05), (12.75, -113.75), (14.3, -116.2), (16.1, -120.0), (17.6, -125.0), (18.75, -130.0), (19.6, -136.0), (19.95, -138.9)]
    fuera = [(13.84, -109.54), (15.6, -112.4), (17.7, -116.5), (19.5, -121.5), (21.0, -127.0), (22.1, -132.5), (22.8, -138.5)]
    return dentro + fuera[::-1], dentro, asfalto, fuera


class _Zonas:
    """ZONAS_SUELO se calcula al recorrerla: importar el módulo no obliga a leer los datos."""

    def __iter__(self):
        from . import datos as D
        for i in ENTERAS:
            yield dict(id=i, anillo=[tuple(map(float, p[:2])) for p in D.zona(i).anillos[0]])
        for i, r in (('parque_lavadero', PARQUE), ('paseo_huerta', PASEO + PIE_HUERTA), ('arcen_cebreado', _arcen(D)[0]), ('acera_puente', _acera_puente(D)[0]), ('balsa', BALSA)):
            yield dict(id=i, anillo=r if b.area(r) > 0 else r[::-1])

    def __len__(self):
        return len(ENTERAS) + 5


ZONAS_SUELO = _Zonas()


# ------------------------------------------------------------------------------------------------ geometría
def _v(p):
    return tuple(float(c) for c in p)


def _cobertura(o, p, n, alto, y):
    """Sitio de cobertura con su cota (ctx.cobertura la toma de datos.altura(), que en la hondonada no es la del suelo dibujado)."""
    o.ctx.cobertura(p[0], p[1], n[0], n[1], alto)
    o.ctx.cover[-1]['p'][1] = round(float(y), 2)


def _tope(B, medio, medida, yaw, sup):
    """Caja de choque girada dada por su centro (collider_obox cuenta la y desde la base)."""
    B.collider_obox((medio[0], medio[1] - medida[1] / 2, medio[2]), medida, yaw, sup)


def _nor(a, c):
    """Normal en planta hacia la izquierda del mapa ((dz, −dx)): el lado + de b.desplaza."""
    L = math.dist(a[:2], c[:2])
    return (c[1] - a[1]) / L, -(c[0] - a[0]) / L


def _por(eje, paso):
    """Polilínea en planta con un punto cada `paso` metros, sin perder los vértices."""
    out = [tuple(eje[0][:2])]
    for a, c in zip(eje, eje[1:]):
        k = max(1, int(math.dist(a[:2], c[:2]) / paso + .5))
        out += [(a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k) for i in range(1, k + 1)]
    return out


def _suave(eje, vueltas=2):
    """Redondea las esquinas (Chaikin) sin mover los extremos."""
    P = [tuple(p[:2]) for p in eje]
    for _ in range(vueltas):
        Q = [P[0]]
        for a, c in zip(P, P[1:]):
            Q += [(a[0] * .75 + c[0] * .25, a[1] * .75 + c[1] * .25), (a[0] * .25 + c[0] * .75, a[1] * .25 + c[1] * .75)]
        P = Q + [P[-1]]
    return P


def _largo(eje):
    return [0.0] + np.cumsum([math.dist(a[:2], c[:2]) for a, c in zip(eje, eje[1:])]).tolist()


def _a_lo_largo(eje, s):
    """Punto y dirección a s metros del principio."""
    L = _largo(eje)
    i = min(max(int(np.searchsorted(L, s, 'right')) - 1, 0), len(eje) - 2)
    a, c = eje[i], eje[i + 1]
    t = (s - L[i]) / max(1e-9, L[i + 1] - L[i])
    d = math.dist(a[:2], c[:2])
    return (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t), ((c[0] - a[0]) / d, (c[1] - a[1]) / d)


def _alza(eje, ys):
    return [(float(p[0]), float(y), float(p[1])) for p, y in zip(eje, ys)]


def _faja(B, mat, ab, ar, lado, tinte=b.BLANCO, modo='lm', col=None, u0=0.0, suave=False):
    """Banda vertical a lo largo de una polilínea, vista desde su lado + ((dz, −dx)) o −."""
    ab, ar = [_v(p) for p in ab], [_v(p) for p in ar]
    b.cinta(B, mat, ab[::-1] if lado > 0 else ab, ar[::-1] if lado > 0 else ar, tinte, modo, suave, col, u0)


class Obra:
    """Lo que comparten las piezas de este módulo."""

    def __init__(self, B, ctx):
        from . import casas_piezas as K
        from . import terreno as Te
        from . import terreno_piezas as pz
        self.B, self.ctx, self.D, self.K, self.Te, self.pz = B, ctx, ctx.datos, K, Te, pz

    def y(self, x, z):
        return float(self.D.altura(x, z))

    def yz(self, zona, eje):
        A = np.array([p[:2] for p in eje], float)
        return np.asarray(self.D.altura_zona(zona, A[:, 0], A[:, 1]), float).tolist()

    # -- piezas menudas ----------------------------------------------------------------------------------
    def caja(self, mat, fr, u0, u1, v0, v1, w0, w1, color=b.BLANCO, caras='frltb', modo='vc'):
        self.K.caja(self.B, mat, fr, u0, u1, v0, v1, w0, w1, color, caras, modo)

    def bloque(self, mat, x, y, z, sx, sy, sz, yaw=0.0, color=b.BLANCO, caras='frlkt', modo='vc'):
        self.B.obox(mat, (x, y, z), (sx, sy, sz), yaw, color, modo, caras)

    def tubo(self, mat, linea, r, seg=5, color=NEGRO, modo='vc'):
        self.K.tubo(self.B, mat, linea, r, seg, color, modo)

    def barrotes(self, mat, P, alto, lado, yaw, color=NEGRO):
        """Muchos barrotes cuadrados a la vez: P (n, 3) al pie, alto escalar o (n,)."""
        P = np.asarray(P, float).reshape(-1, 3)
        n = len(P)
        if not n:
            return
        yaw, alto, h = np.broadcast_to(yaw, (n,)), np.broadcast_to(alto, (n,)), lado / 2
        U = np.stack([np.cos(yaw), np.zeros(n), -np.sin(yaw)], 1) * h
        W = np.stack([np.sin(yaw), np.zeros(n), np.cos(yaw)], 1) * h
        Y = np.stack([np.zeros(n), alto, np.zeros(n)], 1)
        Q, H = [], []
        for p, q in ((U, W), (W, -U), (-U, -W), (-W, U)):      # cara hacia q, a lo largo de p
            a, c = P + W * 0 + q - p, P + q + p
            Q.append(np.stack([a, c, c + Y, a + Y], 1))
            H.append(q)
        self.K.quads(self.B, mat, np.concatenate(Q), None, np.concatenate(H), color, 'vc')

    def baranda(self, linea, alto=.98, sep=.135, postes=2.0, nudos=False, color=NEGRO, col=True, rizo=False):
        """Barandilla negra de barrote cuadrado: pasamanos, dos pletinas, postes más altos y, en las del parque, nudos a media altura."""
        L3 = [np.asarray(p, float) for p in self.pz.aligera_linea(linea)]
        up = lambda h: [p + (0, h, 0) for p in L3]  # noqa: E731
        self.tubo('iron', up(alto), .021, 6, color)
        self.tubo('iron', up(alto - .11), .011, 4, color)
        self.tubo('iron', up(.10), .012, 4, color)
        L = [0.0] + np.cumsum([float(np.linalg.norm(q - p)) for p, q in zip(L3, L3[1:])]).tolist()
        A = np.array(L3)
        en = lambda s: np.stack([np.interp(s, L, A[:, k]) for k in range(3)], 1)  # noqa: E731
        d = lambda s: en(np.minimum(s + .02, L[-1])) - en(np.maximum(s - .02, 0))  # noqa: E731
        yaw = lambda s: np.arctan2(-d(s)[:, 2], d(s)[:, 0])  # noqa: E731
        n = max(1, int(L[-1] / postes + .5))
        sp = np.linspace(0, L[-1], n + 1)
        self.barrotes('iron', en(sp) - (0, .06, 0), alto + .11, .042, yaw(sp), color)
        m = max(1, int(L[-1] / sep))
        s = np.linspace(0, L[-1], m + 1)[1:-1]
        s = s[np.abs(s[:, None] - sp[None]).min(1) > .04]
        self.barrotes('iron', en(s) + (0, .10, 0), alto - .21, .013, yaw(s), color)
        if nudos:                                         # el nudo forjado: dos troncos de pirámide pegados
            p, r = en(s) + (0, alto * .5, 0), .020
            Q, H = [], []
            for g in range(4):
                a0, a1 = g * math.pi / 2, (g + 1) * math.pi / 2
                e0, e1 = np.array((math.cos(a0), 0, math.sin(a0))) * r, np.array((math.cos(a1), 0, math.sin(a1))) * r
                for h in (.035, -.035):
                    Q.append(np.stack([p + e0, p + e1, p + e1 * .3 + (0, h, 0), p + e0 * .3 + (0, h, 0)], 1))
                    H.append(np.broadcast_to(e0 + e1, p.shape))
            self.K.quads(self.B, 'iron', np.concatenate(Q), None, np.concatenate(H), color, 'vc')
        if col:
            for p, q in zip(L3, L3[1:]):
                v = [_v(p), _v(q), _v(q + (0, alto, 0)), _v(p + (0, alto, 0))]
                b.col_tris(self.B, v, [(0, 1, 2), (0, 2, 3)], 'metal')

    def muro(self, eje, yb, ya, top, d0, d1, mat='alb_mamposteria_cal', tinte=b.BLANCO, tapa=('alb_cal', CAL, .06, .03), modo='lm',
             mat2=None, tinte2=None, romo=False, testas=(True, True), sup='plaster', hondo=.35):
        """Muro a lo largo de `eje`: cara baja a d0 (lado +) sobre yb, cara alta a d1 sobre ya, coronado en top. tapa: material, tinte,
        canto y vuelo de la albardilla (None: coronado con su propio material). romo: albardilla redondeada."""
        B, n = self.B, len(eje)
        top = np.broadcast_to(np.asarray(top, float), (n,)).copy()
        yb, ya = (np.broadcast_to(np.asarray(k, float), (n,)) for k in (yb, ya))
        p, q = b.desplaza(eje, d0), b.desplaza(eje, d1)
        mt, tt, canto, vuelo = tapa or (mat, tinte, .02, 0.0)
        t = top - canto
        _faja(B, mat, _alza(p, np.minimum(yb - hondo, t - .02)), _alza(p, t), 1, tinte, modo, sup)
        if (t - ya).max() > -.02:
            _faja(B, mat2 or mat, _alza(q, np.minimum(ya - hondo, t - .02)), _alza(q, t), -1, tinte2 or tinte, modo, sup)
        for k, si in zip((0, -1), testas):
            if si:
                y0 = min(yb[k], ya[k]) - hondo
                P = [(*p[k],), (*q[k],)]
                n_ = _nor(eje[0], eje[1]) if k == 0 else _nor(eje[-2], eje[-1])
                h = (n_[1], 0, -n_[0]) if k == 0 else (-n_[1], 0, n_[0])      # hacia fuera del extremo
                self.K.quads(B, mat, [[(P[0][0], y0, P[0][1]), (P[1][0], y0, P[1][1]), (P[1][0], t[k], P[1][1]), (P[0][0], t[k], P[0][1])]], None, [h], tinte)
                v = [(P[0][0], y0, P[0][1]), (P[1][0], y0, P[1][1]), (P[1][0], t[k], P[1][1]), (P[0][0], t[k], P[0][1])]
                b.col_tris(B, v, [(0, 1, 2), (0, 2, 3)], sup)
        a0, a1 = d0 + vuelo, d1 - vuelo
        if romo:
            r = canto * .5
            pf = [(d0, 0), (a0, 0), (a0, canto - r), (a0 - r * .3, canto - r * .3), (a0 - r, canto), (a1 + r, canto), (a1 + r * .3, canto - r * .3), (a1, canto - r), (a1, 0), (d1, 0)]
        else:
            pf = [(d0, 0), (a0, 0), (a0, canto), (a1, canto), (a1, 0), (d1, 0)]
        if vuelo <= 0:
            pf = pf[1:-1]
        self.pz.barre(B, mt, eje, pf, t.tolist(), tt)
        for k, s in ((0, 1), (-1, -1)):                    # testas de la albardilla
            P, Q = b.desplaza(eje, a0)[k], b.desplaza(eje, a1)[k]
            n_ = _nor(eje[0], eje[1]) if k == 0 else _nor(eje[-2], eje[-1])
            h = (n_[1] * s, 0, -n_[0] * s)
            self.K.quads(B, mt, [[(P[0], t[k], P[1]), (Q[0], t[k], Q[1]), (Q[0], t[k] + canto, Q[1]), (P[0], t[k] + canto, P[1])]], None, [h], tt)
        P, Q = _alza(b.desplaza(eje, a0), top), _alza(b.desplaza(eje, a1), top)
        b.col_tris(B, P + Q, [f for i in range(n - 1) for f in ((i + 1, i, n + i), (i + 1, n + i, n + i + 1))], 'concrete')
        return top

    def calca(self, nombre, fr, u, v, w=.004, ancho=None, alto=None, color=b.BLANCO, dx=(1, 0), rep=1):
        """Calca del atlas pegada a un marco (centro u, v). rep: periodos a lo largo en las periódicas."""
        import decals_albanchez as C
        A, H = C.TAM[nombre]
        A, H = (ancho or A) / 2, (alto or H) / 2
        u0, v0, u1, v1 = C.rect_uv(nombre)
        P, T = [], []
        for i in range(rep):
            a, c = -A + 2 * A * i / rep, -A + 2 * A * (i + 1) / rep
            P.append([fr.p(u + s * dx[0] - t * dx[1], v + s * dx[1] + t * dx[0], w) for s, t in ((a, -H), (c, -H), (c, H), (a, H))])
            T.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        self.K.quads(self.B, 'alb_calcas', P, T, fr.W, color, 'vc')

    def calca_suelo(self, nombre, x, z, giro=0.0, ancho=None, alto=None, color=b.BLANCO, y=None, alza=.008):
        """Calca en el suelo, inclinada con él."""
        import decals_albanchez as C
        A, H = C.TAM[nombre]
        A, H = (ancho or A) / 2, (alto or H) / 2
        c, s = math.cos(giro), math.sin(giro)
        f = y or (lambda x, z: self.D.altura(x, z))
        P = [(x + i * A * c + j * H * s, 0.0, z - i * A * s + j * H * c) for i, j in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        P = [(p[0], float(f(p[0], p[2])) + alza, p[2]) for p in P]
        u0, v0, u1, v1 = C.rect_uv(nombre)
        self.K.quads(self.B, 'alb_calcas', [P], [[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]], (0, 1, 0), color, 'vc')

    def rotulo(self, nombre, fr, u, v, w=.0, ancho=None, alto=None):
        import signs_albanchez as R
        A, H = R.TAM[nombre]
        A, H = (ancho or A) / 2, (alto or H) / 2
        u0, v0, u1, v1 = R.rect_uv(nombre)
        self.K.quads(self.B, 'alb_rotulos', [[fr.p(u - A, v - H, w), fr.p(u + A, v - H, w), fr.p(u + A, v + H, w), fr.p(u - A, v + H, w)]],
                     [[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]], fr.W)


# ------------------------------------------------------------------------------------------------ suelos
class _Rebaja:
    """datos.py con el asfalto 8 mm más bajo lejos de los bordes: la malla corta por la cuerda y se comía la pintura que va pegada a altura()."""

    def __init__(self, D, Te):
        r = [tuple(p[:2]) for p in D.zona('carretera').anillos[0]]
        self._D, self._d, self._b = D, Te.dist_segmentos, np.array([(*a, *c) for a, c in zip(r, r[1:] + r[:1])], float)

    def __getattr__(self, k):
        return getattr(self._D, k)

    def altura_zona(self, i, x, z, *a):
        y = self._D.altura_zona(i, x, z, *a)
        if i != 'carretera':
            return y
        X, Z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
        k = .008 * np.clip(self._d(X.ravel(), Z.ravel(), self._b) / .3, 0, 1).reshape(X.shape)
        return y - (k if np.ndim(x) else float(k[0]))


def _suelo(o, ids, mats=(), huecos=()):
    """Las zonas de datos.py que pone este módulo, con la malla, el aparejo y el gasto de terreno.py (bordes cosidos entre ellas)."""
    Te, D = o.Te, o.D
    S = Te.Suelo.__new__(Te.Suelo)
    S.B, S.ctx, S.D = o.B, o.ctx, _Rebaja(D, Te)
    S.tramos, S.ajenas, S.reservadas, S._limpia, S.zonas = D.tramos(), [], set(), {}, []
    S.partes_seg = np.array([(*a, *c) for p in D.partes() if Te._toca(p.anillos[0], Te.LEJOS) for r in p.anillos for a, c in zip(r, r[1:] + r[:1])], float)
    S.muros, S.cara_muro = [], []
    mats = dict(mats)
    for z in D.zonas_suelo(campo=True):
        if z.id not in ids:
            continue
        q = Te._Zona()
        q.z, q.id, q.tipo, q.caja = z, z.id, z.tipo, Te.Suelo._caja(z.anillos[0])
        q.mat, q.parches, q.rayas = mats.get(z.id, z.material), [], []
        q.huecos = [dict(anillo=h) for i, h in huecos if i == z.id]
        S.zonas.append(q)
    S.por_id = {q.id: q for q in S.zonas}
    S._bordes()
    return S


def suelos(o):
    ledge = _cornisa(o)
    S = _suelo(o, ENTERAS, dict(rampa_fuente='asphalt', pie_muro='asphalt', graderio_1='alb_tierra'),
               [('fuente', PILAS_HUECO), ('graderio_1', ledge['hueco'])])
    for q in S.zonas:
        if q.id != 'glorieta_anillo':
            S.malla(q)
    o.S, o.cornisa = S, ledge
    return S


# ------------------------------------------------------------------------------------------------ el gran muro de la carretera
Y_CORNISA = -3.55                                        # rellano de la mampostería, un escalón por debajo del resto (fotos 013 y 040)


def _gran_muro(o):
    """Pie y coronación del gran muro remuestreados de N a S, con su normal hacia la carretera."""
    m = next(q for q in o.D.muros() if q.id == 'muro_carretera')
    F, C = (np.array([(p[0], p[2], p[1]) for p in q], float) for q in (m.pie, m.coronacion))
    if F[0, 2] > F[-1, 2]:
        F, C = F[::-1], C[::-1]
    M = (F + C)[:, [0, 2]] / 2
    for _ in range(3):                                    # el dibujo del borde hace dientes: el muro corre en curva seguida
        for X in (F, C):
            X[1:-1] = X[1:-1] * .5 + (X[:-2] + X[2:]) * .25
    L = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(M, axis=0).T))))
    n = int(L[-1] / .4) + 1
    s = np.linspace(0, L[-1], n)
    f, c = (np.stack([np.interp(s, L, q[:, k]) for k in range(3)], 1) for q in (F, C))
    t = np.gradient(c + f, axis=0)
    t[:, 1] = 0
    t /= np.linalg.norm(t, axis=1)[:, None]
    nh = np.stack([-t[:, 2], np.zeros(n), t[:, 0]], 1)
    if (nh * (f - c)).sum() < 0:
        nh = -nh
    return dict(s=s, f=f, c=c, t=t, n=nh, L=L[-1], esq=12.95)                    # el quiebro, medido en la foto 040


def _cornisa(o):
    """Rellano sobre la mampostería: el muro de laja de arriba arranca del quiebro y se retira hasta 1,15 m hacia el norte."""
    g = _gran_muro(o)
    s, c, nh = g['s'], g['c'], g['n']
    k = s <= g['esq'] + .01
    w = 1.15 * np.clip((g['esq'] - s[k]) / (g['esq'] * .55), 0, 1) ** .8
    borde = c[k][:, [0, 2]] + nh[k][:, [0, 2]] * .02
    laja = c[k][:, [0, 2]] - nh[k][:, [0, 2]] * w[:, None]
    fuera = c[k][:, [0, 2]] + nh[k][:, [0, 2]] * .9        # el hueco se pasa del borde para no dejar astillas
    return dict(g=g, borde=borde, laja=laja, w=w, hueco=[_v(p) for p in laja] + [_v(p) for p in fuera[::-1]])


def _de_gunita(c):
    """pardo de la gunita → tinte sobre alb_gunita, que ya trae su color."""
    return np.clip(np.asarray(c, float)[..., :3] / (.46, .35, .235) * .80, 0, 1) ** (1.0, 1.05, 1.18)


def gran_muro(o):
    """Mampostería ocre con bandas de hormigón ancladas en el norte, gunita parda con surcos en el sur; encima, muro de laja y barandilla."""
    B, K = o.B, o.K
    ruido, emite = o.Te.ruido, o.Te.emite
    g = o.cornisa['g']
    s, f, c, t, nh, L, esq = (g[k] for k in ('s', 'f', 'c', 't', 'n', 'L', 'esq'))
    n, tope = len(s), np.where(s <= esq, Y_CORNISA - .02, -3.72)
    H0 = c[:, 1] - f[:, 1]
    k = ((tope - f[:, 1]) / H0)[:, None]                  # la cara, hasta la imposta de laja
    f = f - (0, .35, 0)
    top = g['f'] * (1 - k) + c * k
    m = 30
    v = np.linspace(0, 1, m)
    P = f[:, None] * (1 - v[None, :, None]) + top[:, None] * v[None, :, None]
    alto = np.linalg.norm(top - f, axis=1)
    su, hv = np.repeat(s, m), (alto[:, None] * v[None]).ravel()
    pied = np.repeat(s <= esq, m)
    surco = np.sin(hv * 9.0 + 5 * ruido(su, hv, 2.3, 38) + su * .35)
    bulto = np.where(pied, .07 * (ruido(su, hv, 1.1, 31) - .5), .20 * (ruido(su, hv, 2.6, 32) - .5) + .07 * (ruido(su, hv, .7, 33) - .5) + .022 * surco)
    bulto *= np.clip(np.minimum(np.tile(v, n), 1 - np.tile(v, n)) * 8, 0, 1)
    P = P.reshape(-1, 3) + np.repeat(nh, m, 0) * bulto[:, None]
    q = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel()
    T = np.concatenate([np.stack([q, q + m, q + m + 1], 1), np.stack([q, q + m + 1, q + 1], 1)])
    if np.cross(P[T[0, 1]] - P[T[0, 0]], P[T[0, 2]] - P[T[0, 0]]) @ nh[0] < 0:
        T = T[:, ::-1]
    N = np.zeros_like(P)
    gg = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    for i in range(3):
        np.add.at(N, T[:, i], gg)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    UV = np.stack([su, hv], 1)
    es = pied[T].all(1)
    baja = np.clip(1 - hv / 1.3, 0, 1)
    gota = np.clip(ruido(su * 1.8, hv * .16, 1.0, 36) * 2.0 - 1.05, 0, 1)
    for si, mat in ((True, 'alb_esquisto'), (False, 'alb_gunita')):     # nada de material de suelo en vertical: su lightmap va proyectado en planta
        T2 = T[es == si]
        us, inv = np.unique(T2, return_inverse=True)
        if si:
            col = (.90 + .30 * ruido(su, hv, 1.9, 34) - .16 * baja - .20 * gota)[:, None] * np.array([1.0, .83, .585])      # piedra ocre (foto 040)
        else:                                             # parda, con fajas claras tendidas (la gunita se descascara en lenguas) y chorreones
            faja = np.clip(ruido(su * .30, hv * 2.6, 1.0, 35) * 2.6 - 1.45, 0, 1) * np.clip(ruido(su, hv, 2.4, 39) * 1.6 - .3, 0, 1)
            col = (.72 + .34 * ruido(su, hv, 3.0, 37) + .16 * (ruido(su, hv, .8, 44) - .5) - .20 * baja)[:, None] * np.array([.43, .315, .20])
            col = col + (np.array([.56, .455, .33]) - col) * (.55 * faja)[:, None]
            costra = np.clip(ruido(su * .5, hv * 1.3, 1.4, 40) * 2.4 - 1.35, 0, 1)
            col = col * (1 - .22 * costra)[:, None]
            col = _de_gunita(col * (1 - .34 * gota)[:, None])
        emite(B, mat, 'lm', P[us], inv.reshape(T2.shape), UV[us] * (.70 if si else 1), np.clip(col[us], 0, 1), N[us])      # mampuestos de dos palmos
    r = list(range(0, n, 4)) + ([n - 1] if (n - 1) % 4 else [])
    F2 = g['f'] * (1 - k) + c * k
    pts = [_v(a[i]) for i in r for a in (f, F2)]
    b.col_tris(B, pts, [x for i in range(len(r) - 1) for x in ((2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1), (2 * i + 3, 2 * i + 2, 2 * i), (2 * i + 1, 2 * i + 3, 2 * i))], 'concrete')

    # el muro muere contra la casa del bar: sin esta testa quedaba una cuña hueca por la que se entraba detrás de la mampostería
    esqn = np.array((-39.80, 0, -58.76))
    for i in range(6):
        (a0, a1), (y0, y1) = [f[0] + (F2[0] - f[0]) * h for h in (i / 6, (i + 1) / 6)], [f[0, 1] + (F2[0, 1] - f[0, 1]) * h for h in (i / 6, (i + 1) / 6)]
        q = [tuple(a0), (esqn[0], y0, esqn[2]), (esqn[0], y1, esqn[2]), tuple(a1)]
        w = [math.hypot(p[0] - esqn[0], p[2] - esqn[2]) for p in q]
        K.quads(B, 'alb_esquisto', [q], [[(-w[j] * .7, q[j][1] * .7) for j in range(4)]], (-.3, 0, -1), (.96, .80, .56, 1))
    q = [_v(f[0]), (esqn[0], f[0, 1], esqn[2]), (esqn[0], F2[0, 1], esqn[2]), _v(F2[0])]
    b.col_tris(B, q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'concrete')

    def en(x, h, w=0.0):
        """punto de la cara: metros a lo largo, metros de alto sobre el pie, saliente."""
        a, d = (np.array([np.interp(x, s, X[:, j]) for j in range(3)]) for X in (f, F2))
        return a + (d - a) * (h + .35) / np.linalg.norm(d - a) + np.array([np.interp(x, s, nh[:, j]) for j in range(3)]) * w
    o.cara_muro = en
    M3 = P.reshape(n, m, 3)
    o.fin_gunita = M3[-1].copy()

    def piel(x, h, w=.012):
        """punto de la superficie de verdad, con sus bultos."""
        i = float(np.clip(np.interp(x, s, np.arange(n)), 0, n - 1.001))
        e = float(np.clip((h + .35) / np.interp(x, s, alto), 0, .9999)) * (m - 1)
        a, c_, u_, v_ = int(i), int(e), i - int(i), e - int(e)
        q = (M3[a, c_] * (1 - u_) + M3[a + 1, c_] * u_) * (1 - v_) + (M3[a, c_ + 1] * (1 - u_) + M3[a + 1, c_ + 1] * u_) * v_
        return q + np.array([np.interp(x, s, nh[:, j]) for j in range(3)]) * w
    _gunita(o, piel, esq, L, nh, s, np.interp, alto)
    # bandas con sus placas: ocho, hasta 40 cm de la coronación; hormigón encofrado con el canto vivo y chorreón de óxido bajo cada bulón
    rr = b.azar('bandas del gran muro')
    nb, paso = 7, 1.85                                   # posiciones medidas en la foto 040
    gris = (.50, .455, .40, 1)
    for i in range(nb):
        x = esq - .35 - paso * i
        tn = np.array([np.interp(x, s, t[:, j]) for j in range(3)])
        w = np.array([np.interp(x, s, nh[:, j]) for j in range(3)])
        hh = float(np.interp(x, s, alto)) - .35 - .38
        a, d = en(x, -.30), en(x, hh)
        e = [(-.17, -.05), (-.165, .12), (-.15, .135), (.15, .135), (.165, .12), (.17, -.05)]
        A, C = [a + tn * p + w * q for p, q in e], [d + tn * p + w * q for p, q in e]
        c0 = tuple(c_ * rr.uniform(.86, 1.0) for c_ in gris[:3]) + (1,)
        for j in range(5):
            u = e[j][0] + 3 * i
            u2 = u + math.dist(e[j], e[j + 1])
            o.K.quads(B, 'alb_cal', [[A[j], A[j + 1], C[j + 1], C[j]]], [[(u, 0), (u2, 0), (u2, hh), (u, hh)]], [w * (e[j][1] + e[j + 1][1]) + tn * (e[j][0] + e[j + 1][0])], c0, 'lm' if j == 2 else 'vc')
        o.K.quads(B, 'concrete', [[C[0], C[1], C[4], C[5]], [C[1], C[2], C[3], C[4]]], None, (0, 1, 0), c0)
        y = .75 + rr.uniform(0, .5)
        while y < hh - .35:
            p = en(x, y, .135)
            o.pz._placa(B, p, tn, w, tuple(c_ * .94 for c_ in c0[:3]) + (1,), .17, 'alb_cal', (.30, .25, .20, 1))
            fr = b.geo.Frame(_v(p), _v(tn if np.cross(tn, (0, 1.0, 0)) @ w > 0 else -tn), (0, 1, 0), _v(w))
            o.calca('oxido_b', fr, .0, -.42, .004)
            y += rr.uniform(2.0, 2.45)
    for i in range(int(esq * 1.2)):                        # mechinales: tubo de PVC asomado
        x = rr.uniform(1.0, esq - .4)
        p, w = en(x, rr.uniform(.8, 6.6), -.04), np.array([np.interp(x, s, nh[:, j]) for j in range(3)])
        B.cylinder('plastic', _v(p), .03, .14, seg=6, color=(.10, .10, .10, 1), mode='vc', axis=_v(w), caps=(False, True))
        if i % 2 == 0:
            fr = b.geo.Frame(_v(p), _v(np.cross((0, 1.0, 0), w)), (0, 1, 0), _v(w))
            la = rr.uniform(.7, 1.3)
            o.calca('churrete_gargola', fr, 0, -la / 2 - .02, .075, .34, la, (.42, .36, .27, .85))
    # cable tendido con flecha y faroles de brazo
    ganchos = [0.6, 6.5, 12.0, esq - .8, esq + 5.5, esq + 11.5, esq + 17.0, L - .6]
    alto_c = lambda x: 4.1 - .05 * x  # noqa: E731
    for a, d in zip(ganchos, ganchos[1:]):
        o.tubo('plastic', [en(a + (d - a) * u, alto_c(a + (d - a) * u) - 1.0 * u * (1 - u), .16) for u in np.linspace(0, 1, 7)], .013, 4, (.035, .035, .035, 1))
        w = np.array([np.interp(a, s, nh[:, j]) for j in range(3)])
        o.tubo('iron', [en(a, alto_c(a), -.02), en(a, alto_c(a), .17)], .008, 4)
    for x in (esq + 1.1, esq + 14.0):
        p, w = en(x, 4.10, .02), np.array([np.interp(x, s, nh[:, j]) for j in range(3)])
        o.ctx.prop('wall_lantern_forja_01', float(p[0]), float(p[2]), math.atan2(w[0], w[2]), y=float(p[1]))
    # zócalo de hormigón proyectado al pie de la gunita, comido por abajo
    for i in range(6):
        x = rr.uniform(esq + 1, L - 1)
        p = en(x, .5, .05)
        w, tn = (np.array([np.interp(x, s, X[:, j]) for j in range(3)]) for X in (nh, t))
        fr = b.geo.Frame(_v(p), _v(tn if np.cross(tn, (0, 1.0, 0)) @ w > 0 else -tn), (0, 1, 0), _v(w))
        o.calca('humedad_a', fr, 0, 0, .02, ancho=2.4, alto=1.0)

    # testa sur: la gunita dobla y muere en la ladera
    a, d, w3 = f[-1], F2[-1], np.array([nh[-1][0], 0, nh[-1][2]])
    aa, dd = a - w3 * 3.2, d - w3 * 2.6
    q = [_v(a), _v(aa), _v(dd), _v(d)]
    o.K.quads(B, 'alb_gunita', [q], [[(0, 0), (3.2, 0), (2.6, alto[-1]), (0, alto[-1])]], t[-1], (*_de_gunita((.37, .275, .185)), 1), 'lm')
    b.col_tris(B, q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'concrete')

    # imposta y rellano de la mampostería, con su barandilla
    lj = o.cornisa
    borde, laja = [_v(p) for p in lj['borde']], [_v(p) for p in lj['laja']]
    nk = len(borde)
    gl = (.93, .97, 1, 1)
    pp = [(p[0], p[1]) for p in borde]
    lado = 1 if np.dot(_nor(pp[0], pp[1]), nh[0][[0, 2]]) > 0 else -1
    ab = lambda d, y: _alza(b.desplaza(pp, d * lado), [y] * nk)  # noqa: E731
    _faja(B, 'alb_esquisto', ab(.05, Y_CORNISA - .42), ab(.05, Y_CORNISA + .02), lado, gl, 'lm')
    o.K.quads(B, 'alb_esquisto', [[a, c_, d, e] for a, c_, d, e in zip(ab(.05, Y_CORNISA - .42), ab(.05, Y_CORNISA - .42)[1:], ab(-.05, Y_CORNISA - .42)[1:], ab(-.05, Y_CORNISA - .42))], None, (0, -1, 0), gl)
    for a, c_, d, e in zip(ab(.05, Y_CORNISA + .02), ab(.05, Y_CORNISA + .02)[1:], laja[1:], laja):
        o.K.quads(B, 'alb_cemento', [[a, c_, (d[0], Y_CORNISA + .02, d[1]), (e[0], Y_CORNISA + .02, e[1])]], [[(p[0], p[-1]) for p in (a, c_, (d[0], 0, d[1]), (e[0], 0, e[1]))]], (0, 1, 0), (.95, .9, .82, 1))
    pts = ab(.05, Y_CORNISA + .02) + [(p[0], Y_CORNISA + .02, p[1]) for p in laja]
    b.col_tris(B, pts, [q for i in range(nk - 1) for q in ((i, i + 1, nk + i + 1), (i, nk + i + 1, nk + i))], 'concrete')
    fin = max(2, int(nk * .86))
    o.baranda(ab(-.10, Y_CORNISA + .02)[:fin:3] + [ab(-.10, Y_CORNISA + .02)[fin]], alto=1.0)
    # muro de laja: sigue el retranqueo y después corre a ras de la gunita
    sur = [_v(p) for p in (c[:, [0, 2]] + nh[:, [0, 2]] * .03)[nk:]]
    ej = [tuple(p) for p in laja] + sur
    ej = [ej[i] for i in o.pz.aligera([(p[0], p[1]) for p in ej], (.02, .02))]
    ej = _por(ej, 2.4)
    base_ = [Y_CORNISA if i < 1 or _largo(ej)[i] < esq * .95 else -3.74 for i in range(len(ej))]
    lado2 = lado
    d0, d1 = (.0, -.45) if lado2 > 0 else (0.0, .45)
    if lado2 < 0:
        ej, base_ = ej[::-1], base_[::-1]
        d0, d1 = 0.0, -.45
    y1 = -1.95
    o.muro(ej, base_, [-2.1] * len(ej), y1, d0, d1, 'alb_esquisto', (.93, .97, 1, 1), ('alb_cemento', (1, .97, .9, 1), .05, .02), hondo=.12)
    li = _alza(b.desplaza(ej, -.2), [y1] * len(ej))
    o.baranda(li, alto=1.02)
    _pilastrillas(o, ej, base_, [y1 - .06] * len(ej), 0.0, 2.6)
    # el matorral que cuelga del quiebro y de la esquina norte
    p = en(3.6, 6.9, -.25)
    o.ctx.prop('fig_tree_01', float(p[0]), float(p[2]), .6, y=Y_CORNISA - .5, escala=.78)
    for x, y, e, pid in ((esq + .2, 7.6, 1.0, 'esparto_01'), (esq + .9, 6.4, .8, 'dry_shrub_01'), (esq + .3, 5.7, .7, 'dry_shrub_02'), (esq + 9, 6.7, .8, 'esparto_01'), (esq + 15.5, 6.6, .7, 'dry_shrub_02')):
        p = en(x, y, .02)
        o.ctx.prop(pid, float(p[0]), float(p[2]), x, y=float(p[1]) - .1, escala=e)


def _gunita(o, piel, esq, L, nh, s, interp, alto):
    """Lo que tiene de cerca una gunita vieja: juntas de las tongadas, mechinales con su lengua de cal y óxido, manchas y matas en las grietas."""
    import decals_albanchez as C
    B, K = o.B, o.K
    r = b.azar('gunita del gran muro')
    hh = lambda x: float(interp(x, s, alto)) - .45  # noqa: E731
    nor = lambda x: np.array([interp(x, s, nh[:, j]) for j in range(3)])  # noqa: E731

    def raya(P, w):
        """junta de tongada: grieta del atlas que sigue la piel; P = [(x, h)]"""
        if len(P) > 2:
            o.pz.grieta(B, [piel(x, h, .0) for x, h in P], [nor(x) for x, _ in P], ('gunita', round(P[0][0], 2), round(P[0][1], 2)), .46, (.50, .40, .30), .95, alza=.022)

    def mancha(nom, x, h, an, al, color=(1, 1, 1, 1), nx=2, ny=2, w=.026, funde=(1, 0)):
        """calca que sigue los bultos: centro (x, h). funde: los costados (y el canto de arriba) se pierden en alfa."""
        u0, v0, u1, v1 = C.rect_uv(nom)
        izq = np.cross(piel(x + .2, h) - piel(x, h), (0, 1.0, 0)) @ nor(x) > 0        # ¿x crece hacia la derecha mirando el muro?
        if not izq:
            u0, u1 = u1, u0
        P, UV, CC, F = [], [], [], []
        for i in range(nx + 1):
            for j in range(ny + 1):
                P.append(piel(x + (i / nx - .5) * an, max(-.3, h + (j / ny - .5) * al), w))
                UV.append((u0 + (u1 - u0) * i / nx, v0 + (v1 - v0) * j / ny))
                a = (0 if funde[0] and i in (0, nx) else 1) * (0 if funde[1] and j == ny else 1)
                CC.append((*color[:3], color[3] * a))
        for i in range(nx):
            for j in range(ny):
                a = i * (ny + 1) + j
                F += [(a, a + ny + 1, a + ny + 2), (a, a + ny + 2, a + 1)]
        q = np.cross(P[F[0][1]] - P[F[0][0]], P[F[0][2]] - P[F[0][0]])
        if q @ nor(x) < 0:
            F = [k[::-1] for k in F]
        o.Te.emite(B, 'alb_calcas', 'vc', np.array(P), F, UV, np.array(CC), np.tile(nor(x), (len(P), 1)))
    x0, x1 = esq + .15, L - .3
    # tongadas: dos juntas casi a nivel y una vertical cada 5 m
    for h0 in (2.25, 4.55):
        fase, P = r.uniform(0, 6), []
        for x in np.arange(x0, x1, .45):
            h = h0 + .16 * math.sin(x * .55 + fase) + .07 * math.sin(x * 1.9 + fase) + r.uniform(-.03, .03)
            if h < hh(x) - .3:
                P.append((x, h))
        raya(P, .032)
    x = x0 + 4.4
    while x < x1 - 1:
        raya([(x + .07 * math.sin(h * 1.7 + x) + r.uniform(-.02, .02), h) for h in np.arange(.05, hh(x) - .1, .4)], .028)
        mancha('humedad_b', x, .34, 3.2, .95, (.62, .55, .45, .85), 4, 2)
        x += r.uniform(4.6, 5.6)
    # mechinales
    for fila, h0 in enumerate((1.15, 3.3, 5.4)):
        x = x0 + 1.2 + (1.4 if fila % 2 else 0)
        while x < x1:
            h = h0 + r.uniform(-.15, .15)
            if h < hh(x) - .4:
                p, w = piel(x, h, -.05), nor(x)
                B.cylinder('plastic', _v(p), .038, .15, seg=7, color=(.13, .12, .11, 1) if r.random() < .7 else (.32, .30, .27, 1), mode='vc', axis=_v(w), caps=(False, False))
                q = piel(x, h, .015)
                t = np.cross((0, 1.0, 0), w)
                t /= np.linalg.norm(t)
                v = np.cross(w, t)
                a = np.linspace(0, 2 * math.pi, 9)[:-1]                    # la boca, negra
                b.malla(B, 'plastic', [_v(q + w * .02 + (t * math.cos(k) + v * math.sin(k)) * .034) for k in a], [tuple(range(8))], [(math.cos(k), math.sin(k)) for k in a], (.012, .011, .010, 1), 'vc')
                la = r.uniform(.8, 1.7)
                mancha(r.choice(('churrete_gargola', 'churrete_bajante')), x, h - la / 2 + .02, .34, la, r.choice([(.95, .88, .74, .95), (.45, .38, .28, .9), (.60, .42, .24, .9)]), 1, 3, funde=(0, 0))
                if r.random() < .45:
                    q = piel(x + r.uniform(-.1, .1), h - .06, -.02)
                    o.ctx.prop(r.choice(('grass_tuft_02', 'weed_tuft_01', 'grass_tuft_01')), float(q[0]), float(q[2]), r.uniform(0, 6.2), y=float(q[1]) - .02, escala=r.uniform(.9, 1.5))
            x += r.uniform(2.6, 3.3)
    # desconches y lamparones
    for _ in range(9):
        x, nom = r.uniform(x0 + 1, x1 - 1), r.choice(('grieta_a', 'grieta_mapa', 'humedad_a', 'humedad_b'))
        an, al = (1.5, 1.3) if nom.startswith('grieta') else (2.8, 1.1)
        mancha(nom, x, r.uniform(.5, max(.6, hh(x) - 1.2)) if nom.startswith('grieta') else .42, an, al, (.8, .74, .62, .9), 4, 2, funde=(not nom.startswith('grieta'), 0))
    # matas en las grietas y al pie
    for _ in range(13):
        x, h = r.uniform(x0, x1), r.choice((2.25, 4.55, 0, 0, r.uniform(1, 6)))
        if h > hh(x) - .5:
            continue
        q = piel(x, h, .02 if h else .10)
        o.ctx.prop(r.choice(('esparto_01', 'dry_shrub_02', 'grass_tuft_02', 'grass_tuft_02', 'weed_tuft_01')), float(q[0]), float(q[2]), r.uniform(0, 6.2), y=float(q[1]) - .05, escala=r.uniform(.45, .85) if h else r.uniform(.5, 1.0))


def _pilastrillas(o, eje, yb, yt, d, cada, ancho=.16):
    """Fajas verticales de mortero claro que parten los muros de laja del graderío (foto 055)."""
    L = _largo(eje)
    n = max(1, int(L[-1] / cada))
    P, T, H = [], [], []
    for i in range(n):
        s = (i + .5) * L[-1] / n
        p, t = _a_lo_largo(eje, s)
        nn = (t[1], -t[0])
        y0, y1 = float(np.interp(s, L, yb)) - .05, float(np.interp(s, L, yt))
        a, c = [(p[0] + t[0] * k * ancho / 2 + nn[0] * (d + .012), p[1] + t[1] * k * ancho / 2 + nn[1] * (d + .012)) for k in (-1, 1)]
        P.append([(a[0], y0, a[1]), (c[0], y0, c[1]), (c[0], y1, c[1]), (a[0], y1, a[1])])
        T.append([(s, y0), (s + ancho, y0), (s + ancho, y1), (s, y1)])
        H.append((nn[0], 0, nn[1]))
    o.K.quads(o.B, 'alb_cal_vieja', P, T, H, (1, .97, .9, 1))


def graderio(o):
    """Las terrazas ajardinadas: muros de laja con fajas de mortero, barandilla en cada una y, al sur, las testas sobre la gunita."""
    D, B = o.D, o.B
    M = {m.id: m for m in D.muros()}
    hechos = set()
    for mid in ('contencion_graderio_1_graderio_2_179', 'contencion_graderio_2_graderio_3_216', 'contencion_graderio_3_graderio_4_97', 'contencion_graderio_3_graderio_4.2_215',
                'contencion_graderio_3_mirador_180', 'contencion_graderio_2_mirador_182', 'contencion_graderio_1_talud_102', 'contencion_talud_graderio_1_103',
                'contencion_graderio_3_talud_104', 'contencion_graderio_2_talud_107', 'contencion_graderio_4_talud_96'):
        m = M.get(mid)
        if m is None:
            print('[fuente] falta el muro', mid)
            continue
        hechos.add(mid)
        P = [(p[0], p[1], p[2], c[2]) for p, c in zip(m.pie, m.coronacion)]
        P = [P[i] for i in o.pz.aligera(P, (.04, .04, .1, .1))]
        ej = _por([(p[0], p[1]) for p in P], 3.0)
        L0, L1 = _largo([p[:2] for p in P]), _largo(ej)
        yb, yt = (np.interp(L1, L0, [p[k] for p in P]) for k in (2, 3))
        # ¿a qué lado está lo bajo?
        c, t = _a_lo_largo(ej, L1[-1] / 2)
        n = (t[1], -t[0])
        bajo = D.zona(m.abajo) if m.abajo else None
        if bajo is not None and not b.dentro_anillos(bajo.anillos, c[0] + n[0] * .3, c[1] + n[1] * .3) and b.dentro_anillos(bajo.anillos, c[0] - n[0] * .3, c[1] - n[1] * .3):
            ej, yb, yt = ej[::-1], yb[::-1], yt[::-1]
        talud = 'talud' in mid
        if talud:                                         # la testa asoma lo justo sobre la gunita
            yt = np.minimum(yt, yb + 1.6)
        y1 = yt + (.0 if not talud else .05)
        mirador = 'mirador' in mid
        if mirador:
            yt = np.maximum(yt, np.array(o.yz('mirador', ej)) + .06)
            yt = np.minimum(yt, np.array(o.yz('mirador', ej)) + .12)
            y1 = yt
        o.muro(ej, yb, yt - .06, y1, .02, -.38, 'alb_esquisto', (.93, .97, 1, 1), ('alb_cemento', (1, .97, .9, 1), .05, .02), hondo=.12, modo='lm')
        if not talud:
            _pilastrillas(o, ej, yb, y1 - .06, .02, 2.7)
        o.baranda(_alza(b.desplaza(ej, -.18), y1), alto=1.0, sep=.15 if not talud else .16)
    o.hechos |= hechos
    # el mirador: pretil encalado hacia la terraza 4.2, dos bancos y macetas
    m = M.get('pretil_graderio_4.2_mirador_181')
    if m is not None:
        o.hechos.add(m.id)
        ej = [(p[0], p[1]) for p in m.pie]
        ej = [ej[i] for i in o.pz.aligera(ej, (.04, .04))]
        ej = _por(ej, 2.0)
        y = np.array(o.yz('mirador', ej))
        o.muro(ej, y, y, y + .55, .15, -.15, 'alb_cal', CAL, ('alb_cemento', (1, .97, .9, 1), .05, .02))
        o.baranda(_alza(ej, y + .55), alto=.6, sep=.15)
    r = b.azar('plantas del graderío')
    A = {z: D.zona(z).anillos for z in ('graderio_1', 'graderio_2', 'graderio_3', 'graderio_4', 'graderio_4.2')}
    puestas = []
    for zid, cuantas in (('graderio_1', 11), ('graderio_2', 9), ('graderio_3', 8), ('graderio_4', 5), ('graderio_4.2', 5)):
        R = np.array(A[zid][0])
        yy = float(np.mean(D.altura_zona(zid, R[:, 0], R[:, 1])))
        seg = np.array([(*p, *q) for p, q in zip(R, np.roll(R, -1, 0))])
        k = 0
        for _ in range(400):
            x, z = r.uniform(*sorted((R[:, 0].min(), R[:, 0].max()))), r.uniform(R[:, 1].min(), R[:, 1].max())
            if not b.dentro_anillos(A[zid], x, z) or o.Te.dist_segmentos(np.array([x]), np.array([z]), seg)[0] < .62 or any(math.dist((x, z), q) < 1.9 for q in puestas):
                continue
            if zid == 'graderio_1' and b.dentro_anillos([o.cornisa['hueco']], x, z):
                continue
            pid = r.choice(('agave_01', 'dry_shrub_01', 'dry_shrub_02', 'esparto_01', 'shrub_planter_08x08', 'esparto_01', 'dry_shrub_02'))
            o.ctx.prop(pid, x, z, r.uniform(0, 6.28), y=yy - .03, escala=(.42 if pid == 'agave_01' else .85) * r.uniform(.8, 1.15))
            puestas.append((x, z))
            k += 1
            if k >= cuantas:
                break
    o.ctx.prop('olive_tree_02', -46.9, -31.5, 1.0, y=float(D.altura_zona('graderio_4', -46.9, -31.5)), escala=.72)


def muro_sur(o):
    """El tramo de mampostería con bandas que sigue al gran muro sobre la calle de la Huerta (derecha de la foto 055)."""
    B, D = o.B, o.D
    pie = [(-59.55, -25.35), (-60.7, -21.5), (-61.75, -17.6), (-62.3, -13.7), (-62.85, -9.8)]
    pie = _por(pie, 1.3)[::-1]                            # el lado + de la polilínea mira a la calle
    y0 = np.array([o.y(x - .35, z) for x, z in pie])
    y0 = np.minimum(y0, np.interp([p[1] for p in pie], (-25.35, -9.8), (-10.1, -8.3)) + .4)
    zz = np.array([p[1] for p in pie])
    y1 = np.interp(zz, (-25.35, -21, -9.8), (-5.0, -4.9, -5.4))
    cab = b.desplaza(pie, -.42)                           # talud 1:10
    ab, ar = _alza(pie, y0 - .4), _alza(cab, y1)
    if np.dot(_nor(pie[0], pie[1]), (-1, 0)) < 0:
        raise ValueError('muro_sur al revés')
    _faja(B, 'alb_esquisto', ab, ar, 1, (.96, .90, .78, 1), 'lm', 'concrete')
    # remate y lo que tapa por detrás: gunita que sube al talud
    at = b.desplaza(pie, -3.1)
    ya = np.array([max(float(D.altura(*p)), y) for p, y in zip(at, y1)])
    n = len(pie)
    pts = _alza(cab, y1) + _alza(at, ya + .02)
    b.malla(B, 'alb_cal_vieja', pts, [(i + 1, i, n + i) for i in range(n - 1)] + [(i + 1, n + i, n + i + 1) for i in range(n - 1)], [(p[0], p[2]) for p in pts], (.57, .465, .33, 1), 'lm', True)
    b.col_tris(B, pts, [(i + 1, i, n + i) for i in range(n - 1)] + [(i + 1, n + i, n + i + 1) for i in range(n - 1)], 'concrete')
    o.K.quads(B, 'alb_esquisto', [[(*_v(ab[0]),), _v(ar[0]), _v(pts[n]), (pts[n][0], ab[0][1], pts[n][2])]], None, (0, 0, 1), (.96, .90, .78, 1))
    G = getattr(o, 'fin_gunita', None)
    if G is not None:                                     # la gunita recuesta y la mampostería no: entre las dos quedaba una cuña abierta
        a, c, d = (np.array(X[-1], float) for X in (ab, ar, _alza(at, ya + .02)))
        alto_g = G[-1][1]
        en = lambda y: a + (c - a) * max(0, (y - a[1]) / (c[1] - a[1])) if y <= c[1] else c + (d - c) * min(1, (y - c[1]) / max(.1, alto_g - c[1]))  # noqa: E731
        baja = np.array((0, .9, 0))                       # la proyección dobla la esquina y se mete bajo el pavimento
        ys = sorted({*(float(G[i][1]) for i in range(len(G))), float(np.clip(c[1], G[0][1], alto_g))})       # con una fila en la esquina de la mampostería
        en_g = lambda y: np.array([np.interp(y, G[:, 1], G[:, k]) for k in range(3)])  # noqa: E731
        F = [(G[0] - baja, en(G[0][1]) - baja)] + [(en_g(y), en(y)) for y in ys]
        t = np.array([0, .16, .38, .62, .84, 1.0])
        comba = np.array([0, .10, .17, .16, .09, 0])      # redondeada hacia la calle, con las aguas de la manga
        P = np.array([[p + (q - p) * k for k in t] for p, q in F])
        fu = np.array((-1.0, 0, -.35)) / math.hypot(1, .35)
        P += fu * (comba * (.65 + .8 * o.Te.ruido(P[..., 1], np.tile(t * 2, (len(F), 1)), .9, 71)))[..., None]
        fd = P[:, 0] - P[:, -1]                           # y el borde se mete por detrás de la gunita: canto con canto se colaba la luz
        P[:, 0] += .05 * fd / np.maximum(np.linalg.norm(fd, axis=1, keepdims=True), .05) - .03 * fu
        N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        N *= np.where((N @ fu) < 0, -1.0, 1.0)[..., None]
        m, w = len(t), np.concatenate([np.zeros((len(F), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=-1), axis=1)], 1)
        T = [q for i in range(len(F) - 1) for j in range(m - 1) for q in ((i * m + j, i * m + j + 1, (i + 1) * m + j + 1), (i * m + j, (i + 1) * m + j + 1, (i + 1) * m + j))]
        X, Y = P.reshape(-1, 3), N.reshape(-1, 3)
        if np.cross(X[T[0][1]] - X[T[0][0]], X[T[0][2]] - X[T[0][0]]) @ Y[T[0][0]] < 0:
            T = [q[::-1] for q in T]
        g = (.80 + .36 * o.Te.ruido(X[:, 1], w.ravel(), .8, 72))[:, None] * np.array((.60, .49, .35))
        o.Te.emite(B, 'alb_gunita', 'lm', X, T, np.stack([w.ravel(), X[:, 1]], 1), _de_gunita(g), Y)
        b.col_tris(B, [_v(G[0]), _v(en(G[0][1])), _v(en(alto_g)), _v(G[-1])], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'concrete')
    L = _largo(pie)
    gris = b.hexa('#c9c2b4', (.312, .279, .186))
    k = int(L[-1] / 2.0)
    for i in range(k):
        s = (i + .5) * L[-1] / k
        a, d = (np.array([np.interp(s, L, [p[j] for p in X]) for j in range(3)]) for X in (ab, ar))
        (_, t) = _a_lo_largo(pie, s)
        t3, w = np.array((t[0], 0, t[1])), np.array((t[1], 0, -t[0]))
        d = d - (d - a) * .06
        e = [(-.17, -.05), (-.16, .12), (.16, .12), (.17, -.05)]
        A, C = [a + t3 * p + w * q for p, q in e], [d + t3 * p + w * q for p, q in e]
        h = float(np.linalg.norm(d - a))
        for j in range(3):
            u = 40 + 3 * i + e[j][0]
            u2 = u + math.dist(e[j], e[j + 1])
            o.K.quads(B, 'concrete', [[A[j], A[j + 1], C[j + 1], C[j]]], [[(u, 0), (u2, 0), (u2, h), (u, h)]], [w * (e[j][1] + e[j + 1][1]) + t3 * (e[j][0] + e[j + 1][0])], gris, 'lm' if j == 1 else 'vc')
        o.K.quads(B, 'concrete', [[C[0], C[1], C[2], C[3]]], None, (0, 1, 0), gris)
        for y in (1.3, 3.3):
            if y < h - .5:
                o.pz._placa(B, a + (d - a) * y / h + w * .12, t3, w, b.hexa('#8f8a80', (.5, .5, .5)))


def paseo(o):
    """Lo que hay a la derecha al llegar por la carretera (foto 055): paseo de tierra apisonada con su bordillo, el ribazo y el muro
    encalado de la calle de la Huerta con sus machones, manchado de abajo arriba."""
    B, D, Te = o.B, o.D, o.Te
    m = next(q for q in D.muros() if q.id.startswith('contencion_campo_04004A00300078_huerta') and any(math.dist(p[:2], PIE_HUERTA[5]) < 2 for p in q.pie))
    cor = np.array([(p[1], p[2]) for p in m.coronacion if -35 < p[1] < 14])
    cor = cor[np.argsort(cor[:, 0])]
    seg = lambda P: np.array([(*a, *c) for a, c in zip(P, P[1:])], float)  # noqa: E731
    via, pie, sur = seg(PASEO), seg([*PIE_HUERTA, PASEO[0]]), seg([PASEO[-1], PIE_HUERTA[0]])
    fino = [p for a, c in zip(PASEO, PASEO[1:]) for p in Te.parte_arista(a, c)] + [PASEO[-1]]
    F = np.array(fino)
    Lf, yf = np.array(_largo(fino)), _ycar(o, fino)

    def y(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        s, _ = Te.proyecta(F, Lf, x, z)
        d = Te.dist_segmentos(x, z, via)
        base = np.interp(s, Lf, yf)
        v = base + .02 * np.clip(d / .5, 0, 1) + np.where(d > 1.85, .10 + .055 * (d - 1.85), 0) + .10 * (Te.ruido(x, z, 2.6, 91) - .5) * np.clip((d - 2) / 2, 0, 1)
        k = np.clip(Te.dist_segmentos(x, z, sur) / 4.0, 0, 1)
        k = k * k * (3 - 2 * k)
        v = np.asarray(D.altura(x, z), float) * (1 - k) + v * k
        q = np.clip(d / .05, 0, 1)
        return base * (1 - q) + v * q
    R = PASEO + PIE_HUERTA
    ej = _por(b.desplaza(PASEO, 1.8 if b.dentro_anillos([R], *b.desplaza(PASEO, 1.0)[4]) else -1.8)[1:-1], 1.2)
    corte = [p for p in ej if b.dentro_anillos([R], *p)]
    filo = [p for a, c in zip(R, R[1:] + R[:1]) for p in Te.parte_arista(tuple(a), tuple(c))]
    raya = _por(corte, .55) if len(corte) > 1 else []            # la junta entre la solera y la tierra va por aristas de la malla: si no, sale en dientes de sierra
    rej = np.array(_rejilla(R, 1.3), float).reshape(-1, 2)
    rej = rej[np.abs(Te.dist_segmentos(rej[:, 0], rej[:, 1], via) - 1.8) > .6]
    p2, T = b.triangula([filo], [tuple(q) for q in rej.tolist()], [(a, c) for a, c in zip(raya, raya[1:])])
    A = np.array(p2)
    ya = y(A[:, 0], A[:, 1])
    pts = [(float(p[0]), float(h), float(p[1])) for p, h in zip(p2, ya)]
    T = np.array(_arriba(pts, T))
    n1, n2 = Te.ruido(A[:, 0], A[:, 1], 3.4, 92), Te.ruido(A[:, 0], A[:, 1], 1.1, 93)
    d = Te.dist_segmentos(A[:, 0], A[:, 1], via)
    col = (.82 + .16 * n1 + .07 * (n2 - .5))[:, None] * np.where(d[:, None] < 1.9, np.array([[1.0, .94, .84]]), np.array([[1.0, .97, .88]]))
    e = .3
    N = np.stack([y(A[:, 0] - e, A[:, 1]) - y(A[:, 0] + e, A[:, 1]), np.full(len(A), 2 * e), y(A[:, 0], A[:, 1] - e) - y(A[:, 0], A[:, 1] + e)], 1)
    N = np.where((d < .3)[:, None], (0, 1, 0), N / np.linalg.norm(N, axis=1)[:, None])
    dt = Te.dist_segmentos(*A[T].mean(1).T, via) < 1.8
    if len(corte) > 3:                                      # antes de que nazca el bordillo el paseo es todo solera: la tierra asomaba en tres dientes contra el muro
        s0 = float(Te.proyecta(F, Lf, *np.array(corte[:2]).T)[0].min())
        dt |= Te.proyecta(F, Lf, *A[T].mean(1).T)[0] < s0 + .15
    for si, mt in ((True, 'alb_cemento'), (False, 'alb_tierra')):
        t = T[dt == si]
        us, inv = np.unique(t, return_inverse=True)
        Te.emite(B, mt, 'lm', np.array(pts)[us], inv.reshape(t.shape), A[us], col[us], N[us])
    # bordillo de atrás
    if len(corte) > 3:
        C = np.array(corte)
        yc = y(C[:, 0], C[:, 1])
        o.muro(corte, yc, yc, yc + .13, .06, -.06, 'alb_hormigon', (1, .96, .88, 1), None, modo='vc', hondo=.15)
    # muro con machones, por delante del que lleva la calle
    P = _por([*PIE_HUERTA[:-1], PIE_HUERTA[-1]], 1.5)
    if _nor(P[0], P[1])[0] > 0:
        P = P[::-1]
    A = np.array(P)
    yt = np.interp(A[:, 1], cor[:, 0], cor[:, 1]) + .02
    yb = y(A[:, 0], A[:, 1])
    yt = np.maximum(yt, yb + .15)
    yb = np.minimum(yb, y(*np.array(b.desplaza(P, .75)).T))          # al pie, por delante: en un punto el eje cae ya en el bancal de arriba y el muro quedaba en el aire
    sucio = (1, .97, .90, 1)
    o.muro(P, yb, yt - .05, yt, .60, .02, 'alb_cal_vieja', sucio, ('alb_cal_vieja', (1, .98, .93, 1), .06, .02), romo=True, testas=(True, True))
    L = _largo(P)
    r = b.azar('machones')
    for s in np.arange(3.0, L[-1] - 7.0, 5.6):
        p, t = _a_lo_largo(P, s)
        n = np.array((t[1], -t[0]))
        h1 = float(np.interp(s, L, yt)) - .10
        h0 = float(np.interp(s, L, yb))
        if h1 - h0 < .9:
            continue
        c = np.array(p) + n * .58
        f = b.geo.Frame((c[0], 0, c[1]), (n[1], 0, -n[0]), (0, 1, 0), (n[0], 0, n[1]))
        a_, w0, w1 = .46, .62, .20                          # zarpa tendida: más ancha y salida por abajo
        q = lambda u, v, w: f.p(u, v, w)  # noqa: E731,B023
        for pts4, h in (([(-a_, h0 - .4, w0), (a_, h0 - .4, w0), (a_ * .86, h1, w1), (-a_ * .86, h1, w1)], f.W), ([(a_, h0 - .4, w0), (a_, h0 - .4, 0), (a_ * .86, h1, 0), (a_ * .86, h1, w1)], f.U),
                        ([(-a_, h0 - .4, w0), (-a_, h0 - .4, 0), (-a_ * .86, h1, 0), (-a_ * .86, h1, w1)], tuple(-c_ for c_ in f.U)), ([(-a_ * .86, h1, w1), (a_ * .86, h1, w1), (a_ * .86, h1 + .06, 0), (-a_ * .86, h1 + .06, 0)], (0, 1, 0))):
            o.K.quads(B, 'alb_cal_vieja', [[q(*k) for k in pts4]], [[(0, 0), (.9, 0), (.9, h1 - h0), (0, h1 - h0)]], h, sucio, 'vc')
        _tope(B, f.p(0, (h0 + h1) / 2, .2), (.9, h1 - h0, .5), math.atan2(-f.U[2], f.U[0]), 'plaster')
    for k in range(9):                                      # la humedad sube del ribazo; churretes bajo la albardilla
        s = L[-1] * (k + .5) / 9 + r.uniform(-1, 1)
        p, t = _a_lo_largo(P, s)
        n = np.array((t[1], -t[0]))
        h1, h0 = float(np.interp(s, L, yt)), float(np.interp(s, L, yb))
        f = b.geo.Frame((p[0] + n[0] * .60, h0, p[1] + n[1] * .60), (n[1], 0, -n[0]), (0, 1, 0), (n[0], 0, n[1]))
        o.calca(r.choice(('humedad_a', 'humedad_b')), f, 0, .42, .006, 3.0, .95)
        if h1 - h0 > 1.4:
            o.calca(r.choice(('churrete_gargola', 'churrete_bajante')), f, r.uniform(.8, 1.6), h1 - h0 - .62, .006, .7, 1.1)
    for k in range(7):                                      # desconchones de abajo y cables de la calle que cuelgan por el muro (foto 055)
        s = L[-1] * (k + .5) / 7 + r.uniform(-1.5, 1.5)
        p, t = _a_lo_largo(P, s)
        n = np.array((t[1], -t[0]))
        h1, h0 = float(np.interp(s, L, yt)), float(np.interp(s, L, yb))
        f = b.geo.Frame((p[0] + n[0] * .60, h0, p[1] + n[1] * .60), (n[1], 0, -n[0]), (0, 1, 0), (n[0], 0, n[1]))
        o.calca('desconchon_bajo', f, 0, .55, .008, r.uniform(1.6, 2.6), 1.15)
        o.calca('verdin_muro', f, r.uniform(-1, 1), .16, .010, 2.2, .34)
    for s0, s1, cae in ((4.0, 7.6, .75), (8.0, 12.8, .55), (13.6, 15.2, 1.0), (20.0, 24.5, .6), (25.0, 27.4, .9)):
        q = np.linspace(0, 1, 9)
        for d, k in ((0, 1.0), (.03, .8)):
            linea = []
            for u in q:
                p, t = _a_lo_largo(P, min(s0 + (s1 - s0) * u, L[-1] - .1))
                n = np.array((t[1], -t[0])) * (.63 + d)
                linea.append((p[0] + n[0], float(np.interp(s0 + (s1 - s0) * u, L, yt)) - .16 - cae * k * 4 * u * (1 - u), p[1] + n[1]))
            o.tubo('plastic', linea, .011, 4, (.05, .05, .05, 1))
    for i in range(26):                                     # matas del ribazo
        t = r.random()
        p, d_ = _a_lo_largo(P, L[-1] * t)
        n = np.array((d_[1], -d_[0]))
        w = r.uniform(1.3, 4.5)
        x, z = p[0] + n[0] * w, p[1] + n[1] * w
        if b.dentro_anillos([R], x, z) and Te.dist_segmentos(np.array([x]), np.array([z]), via)[0] > 2.6:
            o.ctx.prop(r.choice(('dry_shrub_01', 'dry_shrub_02', 'esparto_01')), x, z, r.uniform(0, 6.28), y=float(y(np.array([x]), np.array([z]))[0]) - .03, escala=r.uniform(.45, .8))


def orilla(o):
    """La tierra se come el borde del camino que baja a la rambla: el asfalto acababa en un canto recto, como una loseta puesta encima."""
    D = o.D
    E = [(-31.5, -106.0), (-35.12, -112.44), (-36.0, -114.0), (-31.0, -114.5), (-28.0, -108.5), (-24.6, -101.0)]
    q, punta = [], []
    for i, (a, c) in enumerate(zip(E, E[1:])):
        n = max(1, int(math.dist(a, c) / .5))
        for k in range(n):
            q.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
            punta.append(1.0 if i == 2 else 0.0)
    q, punta = np.array(q + [E[-1]]), np.array(punta + [0.0])
    t = np.gradient(q, axis=0)
    nn = np.stack([-t[:, 1], t[:, 0]], 1)
    nn /= np.hypot(*nn.T)[:, None]
    if (np.array((-31.0, -109.5)) - q[8]) @ nn[8] < 0:
        nn = -nn                                          # hacia dentro del camino
    n1, n2 = o.Te.ruido(q[:, 0], q[:, 1], .9, 71), o.Te.ruido(q[:, 0], q[:, 1], 2.6, 72)
    w = .06 + .55 * n1 * n2 + punta * (.25 + 1.1 * n1)
    w[0] = w[-1] = .04
    dentro, fuera = q + nn * w[:, None], q - nn * (.45 + .4 * n2)[:, None]
    yq = D.altura_zona('rampa_fuente', q[:, 0], q[:, 1])
    yd = D.altura_zona('rampa_fuente', dentro[:, 0], dentro[:, 1])
    yf = np.minimum(D.altura(fuera[:, 0], fuera[:, 1]), yq)
    X = np.concatenate([fuera, q, dentro])
    P = np.stack([X[:, 0], np.concatenate([yf - .03, yq + .025, yd + .002]), X[:, 1]], 1)
    m = len(q)
    T = [t_ for k in range(2) for i in range(m - 1) for t_ in ((k * m + i, k * m + i + 1, (k + 1) * m + i), (k * m + i + 1, (k + 1) * m + i + 1, (k + 1) * m + i))]
    T = np.array(_arriba([tuple(v) for v in P.tolist()], T))
    z = type('Z', (), dict(mat='alb_tierra', tipo='campo', id='orilla'))
    c = o.S._tinte(z, X[:, 0], X[:, 1], None, None, False)
    N = np.asarray(D.normal_suelo(X[:, 0], X[:, 1]), float).reshape(-1, 3)
    o.Te.emite(o.B, 'alb_tierra', 'vc', P, T, X, c, N)


def arcen(o):
    B, D = o.B, o.D
    R, comun, fuera = _arcen(D)
    C = [p for a, c in zip(comun, comun[1:]) for p in o.Te.parte_arista(a, c)] + [comun[-1]]
    A, L, yc = np.array(C), np.array(_largo(C)), _ycar(o, C)

    def y(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        s, _ = o.Te.proyecta(A, L, x.ravel(), z.ravel())
        return np.interp(s, L, yc).reshape(x.shape)
    F = _por([comun[-1], *fuera, comun[0]], 1.2)
    r1 = C + F[1:-1]
    if b.area(r1) < 0:
        r1 = r1[::-1]
    p2, T = b.triangula([r1], _rejilla(r1, 1.6))
    q = np.array(p2)
    d = o.Te.dist_segmentos(q[:, 0], q[:, 1], np.array([(*a, *c) for a, c in zip(C, C[1:])], float))
    h = y(q[:, 0], q[:, 1]) - .008 * np.clip(d / .3, 0, 1)
    pts = [(float(a), float(k), float(c)) for (a, c), k in zip(p2, h)]
    g = .80 + .12 * o.Te.ruido(q[:, 0], q[:, 1], 3.0, 95)
    o.Te.emite(B, 'asphalt', 'lm', np.array(pts), np.array(_arriba(pts, T)), q, g[:, None] * np.array([[.92, .98, 1.0]]), np.tile((0, 1.0, 0), (len(q), 1)))
    # el cebreado, otra vez: el de terreno.py va a la cota del terreno natural, que aquí queda debajo
    class Pinta:
        zonas, tramos = [type('Z', (), dict(mat='asphalt', tipo='asfalto', id='', z=None))], {}
    Pinta.B, Pinta.D = B, type('D', (), dict(altura=staticmethod(lambda x, z: y(x, z)), marcas_viales=staticmethod(
        lambda: [k for k in D.marcas_viales() if k['tipo'] == 'cebreado' and np.hypot(*(np.mean(k['anillo'], 0) - np.mean(fuera, 0))) < 9])))
    o.pz.pintura(Pinta)
    fy = y(*np.array(F).T) - .008
    s = 1 if not b.dentro_anillos([R], *(np.array(F[6]) + np.array(_nor(F[6], F[7])) * .4)) else -1
    fo = np.array([min(o.y(*(np.array(p) + np.array(_nor(a, c)) * s * .4)), k) for p, a, c, k in zip(F, F[:-1] + F[-2:-1], F[1:] + F[-1:], fy)]) - .4
    _faja(B, 'alb_tierra', _alza(F, fo), _alza(F, fy), s, (.9, .85, .75, 1), 'vc', 'dirt')


def bordillo_acera(o):
    """Bordillo de hormigón entre la acera roja y la calzada."""
    B, D = o.B, o.D
    P = [(-31.3, -70.7), (-25.3, -78.3), (-20.0, -82.7), (-11.3, -90.3), (-2.7, -97.7), (6.7, -107.7), (10.23, -111.04)]
    ej = [p for a, c in zip(P, P[1:]) for p in _por([a, c], 1.0)[:-1]] + [P[-1]]
    yc = _ycar(o, ej)
    ya = np.array([float(D.altura_zona('acera_roja', *p)) for p in ej])
    s = 1 if D.dentro_poligono(D.zona('carretera').anillos, *(np.array(ej[12]) + np.array(_nor(ej[12], ej[13])) * .5)) else -1
    f0, f1, d1 = b.desplaza(ej, .02 * s), b.desplaza(ej, .008 * s), b.desplaza(ej, -.13 * s)
    r = b.azar('bordillo')
    k = np.array([r.uniform(.84, 1.0) for _ in ej[1:]])
    c = np.stack([k, k * .985, k * .95, np.ones(len(k))], 1)
    for (p, h0), (q, h1), w in (((f0, yc - .05), (f1, ya - .012), (0, .2, 0)), ((f1, ya - .012), (b.desplaza(ej, -.012 * s), ya + .006), (0, 1, 0)), ((b.desplaza(ej, -.012 * s), ya + .006), (d1, ya + .006), (0, 1, 0))):
        A, C = _alza(p, h0), _alza(q, h1)
        n = np.array([(*(np.array(_nor(a, e)) * s), 0) for a, e in zip(ej, ej[1:])])
        H = np.stack([n[:, 0], np.full(len(n), w[1] * 2), n[:, 1]], 1)
        o.K.quads(B, 'alb_hormigon', [[a, e, g, t] for a, e, g, t in zip(A, A[1:], C[1:], C)], None, H, c)


def rincon_bar(o):
    """El suelo del rincón entre el arranque del gran muro y la casa del bar: el muro dibujado nace más adentro que su zona y quedaba un agujero
    delante de la puerta (se caía al vacío)."""
    R = [(-41.6, -59.8), (-41.43, -60.44), (-39.6, -58.5), (-40.4, -57.4), (-41.4, -57.6), (-41.05, -58.75)]
    y = lambda x, z: o.D.altura_zona('carretera', x, z) - .012  # noqa: E731
    b.tapa(o.B, 'asphalt', [R], y, (.70, .83, .92, 1), 'vc')


def cierres(o):
    """Entre un suelo de aquí y uno de terreno.py con otra cota quedaba una rendija por la que se veía el vacío: cada módulo cose solo los
    suyos. Una cara vertical las tapa, del material del suelo que queda por encima."""
    D, Te = o.D, o.Te
    mios, r4 = set(ENTERAS), Te._r4
    de = {}
    for z in D.zonas_suelo(campo=True):
        for r in z.anillos:
            for a, c in zip(r, r[1:] + r[:1]):
                de[(r4(a), r4(c))] = z
    ar = {}
    for z in [q.z for q in o.S.zonas]:
        for r in z.anillos:
            for a, c in zip(r, r[1:] + r[:1]):
                v = de.get((r4(c), r4(a)))
                if v is None or v.id in mios or v.id in ('glorieta_isla', 'muro_carretera') or not (Te._en(Te.CAJA, *a[:2]) or Te._en(Te.CAJA, *c[:2])):
                    continue
                q = [tuple(p) for p in Te.parte_arista(tuple(a[:2]), tuple(c[:2]))] + [tuple(c[:2])]
                ar.setdefault((z.id, v.id), []).extend(zip(q, q[1:]))
    muros = [np.array([p[:2] for p in m.pie]) for m in D.muros()]

    def tapado(P):
        d = np.full(len(P), 9.0)
        for a in muros:
            for u, v in zip(a[:-1], a[1:]):
                w = v - u
                t = np.clip((P - u) @ w / max(w @ w, 1e-9), 0, 1)
                d = np.minimum(d, np.hypot(*(P - u - t[:, None] * w).T))
        return d < .12
    mats = {'alb_adoquin_rojo': ('curb', .95), 'asphalt': ('asphalt', .62), 'alb_tierra': ('alb_tierra', .8), 'alb_bancal': ('alb_bancal', .8), 'alb_canto': ('alb_cemento', .8)}
    por = {q.id: q.mat for q in o.S.zonas}
    n = 0
    for (za, zb), L in ar.items():
        A, C = np.array([q[0] for q in L]), np.array([q[1] for q in L])
        ya, yc, ha, hc = (Te.empalme(D, i, p[:, 0], p[:, 1]) for i, p in ((za, A), (za, C), (zb, A), (zb, C)))
        ok = (np.maximum(np.abs(ya - ha), np.abs(yc - hc)) > .006) & ~tapado((A + C) / 2)
        ok &= Te.dist_segmentos(*((A + C) / 2).T, np.array([(*a, *c) for a, c in zip(PASEO, PASEO[1:])], float)) > .30      # el paseo ya nace a ras del asfalto
        for k in np.flatnonzero(ok):
            sube = ya[k] + yc[k] > ha[k] + hc[k]              # ¿queda por encima el de aquí?
            mat, g = mats.get(por[za] if sube else D.zona(zb).material, ('alb_cemento', .8))
            p, q = (C[k], A[k]) if sube else (A[k], C[k])     # visto desde el lado bajo, el extremo izquierdo primero
            (p0, p1), (q0, q1) = ((min(yc[k], hc[k]), max(yc[k], hc[k])), (min(ya[k], ha[k]), max(ya[k], ha[k])))[::1 if sube else -1]
            u = p[0] * .71 + p[1] * .71
            l = float(np.hypot(*(q - p)))
            b.malla(o.B, mat, [(p[0], p0 - .06, p[1]), (q[0], q0 - .06, q[1]), (q[0], q1, q[1]), (p[0], p1, p[1])], [(0, 1, 2), (0, 2, 3)],
                    [(u, p0), (u + l, q0), (u + l, q1), (u, p1)], (g, g * .98, g * .95, 1), 'vc')
            n += 1
    print(f'[fuente] {n} rendijas cerradas con los suelos de terreno.py')


def heredados(o):
    """Los demás muros y tapias que tocan estos suelos: terreno.py no los dibuja, así que van aquí con su misma pieza."""
    S = o.S
    ids = {z.id: z for z in o.D.zonas_suelo(campo=True)}
    mios = set(ENTERAS) | {'glorieta_isla'}
    lej = o.Te.LEJOS
    for m in o.D.muros():
        if m.id in o.hechos or not (m.abajo in mios or m.arriba in mios):
            continue
        P = [(p[0], p[1], p[2], c[2]) for p, c in zip(m.pie, m.coronacion)]
        P = [p for p in P if lej[0] < p[0] < lej[2] and lej[1] < p[1] < lej[3]]
        if len(P) > 1:
            o.pz._tramo(S, m, P, ids, o.Te.CAJA)


# ------------------------------------------------------------------------------------------------ la Fuente de los Caños
def _marco_fuente():
    """u = 0 en el extremo NE del muro, w hacia la hondonada, v = cota."""
    return b.marco(FA, FB, 0.0)


F0, F_L = _marco_fuente()
U_LAP = F_L - 10.2                                        # eje de la lápida y de los caños
P0, P1 = U_LAP - 1.42, U_LAP + 1.42                       # la franja de las pilas
W0, W1 = .63, 1.36
Y_NE, Y_SO = -14.95, -14.68                               # cota de la franja en sus dos extremos: casi a nivel, hundida al SO
PILAS_HUECO = [(F0.p(u, 0, w)[0], F0.p(u, 0, w)[2]) for u, w in ((P0, .3), (P1, .3), (P1, W1 + .16), (P0, W1 + .16))]
PILAS_HUECO = PILAS_HUECO if b.area(PILAS_HUECO) > 0 else PILAS_HUECO[::-1]


def _texto(o, fr, lineas, u, v, w, alto, mat, color, paso=1.55, grueso=0.0, anchos=None, negrita=0.0):
    """Letra de molde del propio Blender hecha malla: líneas centradas en u, la primera en v, de `alto` metros. grueso: relieve."""
    try:
        import bpy
    except ImportError:
        return
    from mathutils.geometry import tessellate_polygon  # noqa: F401  (comprueba que hay Blender de verdad)
    for i, t in enumerate(lineas):
        c = bpy.data.curves.new('rotulo', 'FONT')
        c.body, c.align_x, c.size, c.resolution_u, c.extrude = t, 'CENTER', alto * 1.38, 3 if negrita else 1, grueso / 2
        c.offset, c.space_character = negrita * alto, 1 + negrita * 2.2
        ob = bpy.data.objects.new('rotulo', c)
        me = ob.to_mesh()
        P = np.array([tuple(q.co) for q in me.vertices], float).reshape(-1, 3)
        k = 1.0
        if anchos and len(P):
            k = min(1.0, anchos / max(1e-6, np.ptp(P[:, 0])))
        if len(P):
            P[:, 0] -= (P[:, 0].max() + P[:, 0].min()) / 2
            me.calc_loop_triangles()
            T = [tuple(q.vertices) for q in me.loop_triangles]
            pts = [_v(fr.p(u + x * k, v - i * alto * paso + y, w + z + grueso / 2)) for x, y, z in P]
            T = [q for q in T if grueso or True]
            if not grueso:                                # la letra plana sale por las dos caras: solo la de delante
                T = [q for q in T if np.cross(P[q[1]] - P[q[0]], P[q[2]] - P[q[0]])[2] > 0] or T
            b.malla(o.B, mat, pts, T, [(float(x), float(y)) for x, y, _ in P], color, 'vc')
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(c)


def cuneta(o, eje, lado, y, clave, ancho=.42):
    """Tierra y grava arrimadas al pie de un muro por el lado de la calzada, más altas contra la pared y con el borde de fuera a mordiscos, y
    alguna mata: el asfalto no llega a cuchillo hasta la cal (foto 013)."""
    ej = _por(eje, .35)
    r = b.azar('cuneta', clave)
    n = len(ej)
    s = np.array(_largo(ej))
    nn = np.array([_nor(p, q) for p, q in zip(ej, ej[1:])] + [_nor(ej[-2], ej[-1])], float) * lado
    sem = r.randrange(1 << 12)
    ru = lambda e, k: np.asarray(o.Te.ruido(s + sem, np.full(n, .5), e, k), float)  # noqa: E731
    w = ancho * (.62 + .75 * ru(1.4, 151) + .35 * (ru(.5, 152) - .5))
    E = np.array(ej, float)[:, :2]
    P, UV, C = [], [], []
    for f, h in ((-.10, .075), (.35, .045), (.78, .016), (1.0, -.004)):
        X = E + nn * (w * f if f > 0 else np.full(n, f))[:, None]
        P.append(np.stack([X[:, 0], np.asarray(y(X[:, 0], X[:, 1]), float) + h * (.7 + .6 * ru(.9, 153)), X[:, 1]], 1))
        UV.append(X)
        C.append(np.stack([(.86 - .16 * f) * (.85 + .3 * ru(.7, 154 + int(f * 9)))] * 3, 1) * (1, .93, .82))
    P, UV, C = np.concatenate(P), np.concatenate(UV), np.clip(np.concatenate(C), 0, 1)
    T = [t for j in range(3) for i in range(n - 1) for t in ((j * n + i, j * n + i + 1, (j + 1) * n + i + 1), (j * n + i, (j + 1) * n + i + 1, (j + 1) * n + i))]
    o.Te.emite(o.B, 'alb_tierra', 'vc', P, _arriba(P, T), UV, C, np.tile((0, 1.0, 0), (len(P), 1)))
    for x in np.arange(.8, s[-1] - .5, 1.5):
        if r.random() < .62:
            i = int(np.searchsorted(s, x + r.uniform(-.5, .5)).clip(0, n - 1))
            q = E[i] + nn[i] * r.uniform(.05, .22)
            o.ctx.prop(r.choice(('grass_tuft_01', 'grass_tuft_02', 'weed_tuft_01', 'dry_shrub_02')), float(q[0]), float(q[1]), r.uniform(0, 6.2), y=float(y(q[:1], q[1:])[0]) + .02, escala=round(r.uniform(.55, 1.0), 2))


def _y_franja(u):
    return float(np.interp(u, (P0, P1), (Y_NE, Y_SO)))


def fuente(o):
    B, D, K = o.B, o.D, o.K
    fr, L = F0, F_L
    g = lambda u, w=1.0: float(D.altura_zona('fuente', *(np.array([fr.p(u, 0, w)[i]]) for i in (0, 2)))[0])  # noqa: E731
    carr = lambda u: float(D.altura_zona('carretera', *(np.array([fr.p(u, 0, -.6)[i]]) for i in (0, 2)))[0])  # noqa: E731
    # -- el muro: mampostería con restos de revoco por la fuente, encalado por la carretera, albardilla blanca
    uu = np.linspace(0, L, 14)
    ej = [(fr.p(u, 0, 0)[0], fr.p(u, 0, 0)[2]) for u in uu]
    if np.dot(_nor(ej[0], ej[1]), (fr.W[0], fr.W[2])) < 0:
        ej, uu = ej[::-1], uu[::-1]
    top = np.array([-12.88 + .93 + (.0 if u > 2 else -.18 * (2 - u)) for u in uu])
    o.muro(ej, [g(u, .3) for u in uu], [carr(u) for u in uu], top, .0, -.42, 'alb_esquisto', (1, .95, .84, 1), ('alb_cal', CAL, .10, .035), mat2='alb_mamposteria_cal', tinte2=CAL, romo=True, hondo=.65)
    r = b.azar('muro de la fuente')
    cuneta(o, b.desplaza(ej, -.42), -1, lambda x, z: D.altura_zona('carretera', x, z), 'muro de la fuente')
    for i, (n, u, v, a, h) in enumerate((('humedad_a', 3.6, -13.7, 3.4, 1.5), ('humedad_b', 7.0, -13.3, 3.4, 1.4), ('verdin_muro', 2.0, -14.4, 2.2, .9), ('churrete_alero_a', 9.2, -13.0, 2.8, 1.6), ('cal_gotas', 6.4, -13.2, .8, .8))):
        o.calca(n, fr, u, v, .006, a, h)
    for u, v, s in ((11.9, -12.55, 1.1), (8.3, -12.2, .9), (.9, -13.6, 1.2)):       # hiedra que se descuelga de la coronación
        p = fr.p(u, v, .12)
        o.ctx.prop('shrub_planter_10x10', p[0], p[2], r.uniform(0, 6), y=v - .55, escala=s * .8)

    # -- poyo corrido encalado, a escalones, con tapa parda y su moldura
    tapa_c, blanco = (.53, .53, .50, 1), (.96, .95, .92, 1)

    def poyo(u0, u1, y, w1=.75, w0=0.0, bajo=None):
        us = np.linspace(u0, u1, 5)
        ab = [((u, (bajo(u) if bajo else g(u, w1)) - .3)) for u in us]
        b.muro(B, 'alb_cal', fr.sub(0, 0, w1), L, ab, y - .05, u=(u0, u1), tinte=blanco, colision='plaster')
        for u, h in ((u0, 'l'), (u1, 'r')):
            o.caja('alb_cal', fr, u0, u1, min(q[1] for q in ab), y - .05, w0, w1, blanco, h)
            q = [fr.p(u, min(k[1] for k in ab), 0), fr.p(u, min(k[1] for k in ab), w1), fr.p(u, y, w1), fr.p(u, y, 0)]
            b.col_tris(B, q, [(0, 1, 2), (0, 2, 3)], 'plaster')
        o.caja('alb_losa', fr, u0, u1, y - .05, y, w0, w1 + .035, tapa_c, 'flrb')
        o.caja('alb_losa', fr, u0, u1, y - .05, y, w0, w1 + .035, tapa_c, 't', 'lm')
        b.col_tris(B, [fr.p(u0, y, 0), fr.p(u1, y, 0), fr.p(u1, y, w1 + .035), fr.p(u0, y, w1 + .035)], [(0, 1, 2), (0, 2, 3)], 'tile')
        o.caja('alb_cal', fr, u0, u1, y - .10, y - .05, w1, w1 + .018, blanco, 'flrb')
    Y0 = -14.24
    poyo(.35, P0, Y0)
    poyo(P1, P1 + 1.35, Y0)
    poyo(P1 + 1.42, P1 + 4.0, -13.68)
    poyo(P1 + 4.07, P1 + 6.6, -13.17)
    # paño rehundido del que salen los caños
    poyo(P0, P1, Y0, W0, bajo=lambda u: _y_franja(u))
    for u, si in ((P0, 'r'), (P1, 'l')):
        o.caja('alb_cal', fr, *((u - .3, u) if si == 'r' else (u, u + .3)), Y_NE - .35, Y0 - .05, W0 - .02, .75, (.86, .84, .78, 1), si)
    for u, si in ((P0, 1), (P1, -1)):
        q = [fr.p(u + si * .002, y, w) for y, w in ((Y0 - .052, W0 + .036), (Y0 - .052, .785), (Y0, .785), (Y0, W0 + .036))]
        o.K.quads(B, 'alb_losa', [q], [[(0, 0), (.12, 0), (.12, .05), (0, .05)]], tuple(si * c for c in fr.U), tapa_c, 'vc')
    for u0, u1 in ((P0 + .12, U_LAP - .72), (U_LAP - .60, U_LAP + .60), (U_LAP + .72, P1 - .12)):     # recuadros de moldura
        for q in ((u0, u1, Y0 - .13, Y0 - .115), (u0, u1, Y0 - .24, Y0 - .225), (u0, u0 + .015, Y0 - .24, Y0 - .115), (u1 - .015, u1, Y0 - .24, Y0 - .115)):
            o.caja('alb_cal', fr, *q, W0, W0 + .012, blanco, 'flrtb')
    o.calca('humedad_b', fr, U_LAP, Y_NE + .30, W0 + .004, P1 - P0, .62)
    o.calca('verdin_muro', fr, U_LAP, Y_NE + .20, W0 + .006, P1 - P0, .5)
    for k, (u, a) in enumerate(((P0 + .55, 1.0), (P0 + 1.62, 1.1), (P1 - .5, .95))):       # la cal comida por el agua en el pie del paño
        o.calca(('desconchon_bajo', 'desconchon_a', 'desconchon_bajo')[k], fr, u, _y_franja(u) + (.15, .20, .14)[k], W0 + .003, a, (.36, .26, .34)[k], (.92, .86, .76, .85))
    # el poyo no se friega: tierra contra el muro, hojas de la morera y la tapa del registro
    giro = math.atan2(-fr.U[2], fr.U[0])
    en_ = lambda u, w: (fr.p(u, 0, w)[0], fr.p(u, 0, w)[2])  # noqa: E731
    for k, u in enumerate((.9, 2.5, 4.1, 5.0, 7.3, 8.4)):
        o.calca_suelo(('tierra_rincon', 'tierra_rincon_b')[k % 2], *en_(u, .17), giro, 1.6, .30, (.80, .74, .64, .9), y=lambda *_: Y0, alza=.004)
    for u, w, a in ((1.3, .42, .8), (3.4, .40, .7), (P0 + .8, .36, .55), (P1 - .3, .33, .6)):
        o.calca_suelo('hojas_a', *en_(u, w), u * 2.1, a, a * .8, y=lambda *_: Y0, alza=.006)
    o.calca_suelo('verdin_suelo', *en_(P1 + 1.05, .34), giro + .4, .7, .55, (.7, .68, .6, .8), y=lambda *_: Y0, alza=.005)
    q = [fr.p(u, Y0 + .003, w) for u, w in ((P1 + .28, .12), (P1 + 1.02, .12), (P1 + 1.02, .70), (P1 + .28, .70))]
    o.K.quads(B, 'alb_cemento', [q], [[(0, 0), (.74, 0), (.74, .58), (0, .58)]], (0, 1, 0), (.55, .53, .48, 1), 'vc')
    o.calca_suelo('tapa_alumbrado', *en_(P1 + .65, .41), giro, .62, .50, y=lambda *_: Y0, alza=.008)

    # -- la franja de piedra con las cuatro pilas, a ras del suelo
    pilas = [U_LAP + k * .62 for k in (-1.5, -.5, .5, 1.5)]
    seg, wc = 22, 1.0
    an = [2 * math.pi * i / seg for i in range(seg)]
    piedra = np.array((.78, .71, .60))
    hoyo = lambda uc, r_: [(uc + r_ * math.cos(a), wc + r_ * .96 * math.sin(a)) for a in an]  # noqa: E731
    c = [(P0, W0 - .03), (P1, W0 - .03), (P1, W1), (P0, W1)]
    p2, T = b.triangula([c] + [hoyo(u, .232) for u in pilas], [(u, w) for i, u in enumerate(np.linspace(P0 + .12, P1 - .12, 16)) for w in ((.70, 1.0, 1.29) if i % 2 else (.76, 1.26))])
    Q2 = np.array(p2, float)
    pts = [_v(fr.p(u, _y_franja(u), w)) for u, w in p2]

    def mojada(u, w):
        """tinte de la piedra: gris pardo seco, oscura y verdosa donde salpica el chorro y a lo largo del paño"""
        u, w = np.asarray(u, float), np.asarray(w, float)
        d = np.min([np.hypot((u - q) * 1.15, w - (wc - .03)) for q in pilas], 0)
        m = np.clip(1 - (d - .20) / .17, 0, 1) * (.75 + .5 * o.Te.ruido(u, w, .11, 61))
        m = np.clip(np.maximum(m, np.clip(1 - (w - W0) / .13, 0, 1) * .8), 0, 1)[..., None]
        s = (.80 + .34 * o.Te.ruido(u, w, .33, 62))[..., None]
        return np.clip(piedra * s * (1 - m) + np.array((.40, .385, .29)) * m, 0, 1)
    pend = _v((fr.U[0] * -(Y_SO - Y_NE), P1 - P0, fr.U[2] * -(Y_SO - Y_NE)))
    pend = np.array(pend) / np.linalg.norm(pend)
    o.Te.emite(B, 'alb_cemento', 'lm', pts, _arriba(pts, T), Q2, mojada(Q2[:, 0], Q2[:, 1]), np.broadcast_to(pend, (len(pts), 3)))
    b.col_tris(B, [fr.p(P0, Y_NE, W0), fr.p(P1, Y_SO, W0), fr.p(P1, Y_SO, W1 + .16), fr.p(P0, Y_NE, W1 + .16)], [(0, 1, 2), (0, 2, 3)], 'concrete')
    for i, uc in enumerate(pilas):
        y = _y_franja(uc)
        # brocal gastado: un labio que apenas levanta, romo, y la taza hasta el fondo; todo con las normales suavizadas (foto 056)
        perf = np.array([(.305, -.003), (.282, .010), (.258, .015), (.236, .004), (.222, -.022), (.196, -.075), (.172, -.125), (.158, -.19), (.150, -.33)])
        osc = np.array([1.0, .98, .92, .80, .66, .50, .36, .24, .14])
        M = len(perf)
        rr = np.array([[1 + .05 * (o.Te.ruido(math.cos(a) * 1.3 + 3 * i, math.sin(a) * 1.3, .55, 63) - .5) * (1 if h > -.1 else .3) for a in an] for _, h in perf])
        AN = np.array(an)
        U_ = uc + perf[:, :1] * rr * np.cos(AN)
        W_ = wc + perf[:, :1] * rr * .96 * np.sin(AN)
        gast = np.array([o.Te.ruido(math.cos(a) * 2 + 5 * i, math.sin(a) * 2, .8, 64) for a in an])
        H_ = perf[:, 1:] * np.where(perf[:, 1:] > 0, .35 + 1.1 * gast, 1.0)
        base_y = np.where(perf[:, 1:] > -.03, np.interp(U_, (P0, P1), (Y_NE, Y_SO)), y)
        Pp = np.array(fr.p(0, 0, 0)) + U_[..., None] * np.array(fr.U) + W_[..., None] * np.array(fr.W)
        Pp[..., 1] = base_y + H_
        dv, da = np.gradient(Pp, axis=0), np.roll(Pp, -1, 1) - np.roll(Pp, 1, 1)
        Nn = np.cross(dv, da)
        Nn /= np.maximum(np.linalg.norm(Nn, axis=-1, keepdims=True), 1e-9)
        if Nn[1, :, 1].mean() < 0:
            Nn = -Nn
        Cc = mojada(U_, W_) * osc[:, None, None] * np.array((1, 1.01, .93)) + 0
        F = [t for j in range(M - 1) for k in range(seg) for t in ((j * seg + k, j * seg + (k + 1) % seg, (j + 1) * seg + (k + 1) % seg), (j * seg + k, (j + 1) * seg + (k + 1) % seg, (j + 1) * seg + k))]
        PF, NF = Pp.reshape(-1, 3), Nn.reshape(-1, 3)
        g0 = np.cross(PF[F[0][1]] - PF[F[0][0]], PF[F[0][2]] - PF[F[0][0]])
        if g0 @ NF[F[0][0]] < 0:
            F = [t[::-1] for t in F]
        prof = np.cumsum(np.concatenate(([0], np.hypot(*np.diff(perf, axis=0).T))))
        UVp = np.stack([np.where(prof[:, None] < .09, U_, np.broadcast_to(AN * .2, U_.shape)), np.where(prof[:, None] < .09, W_, prof[:, None])], -1).reshape(-1, 2)
        o.Te.emite(B, 'alb_cemento', 'vc', PF, F, UVp, Cc.reshape(-1, 3), NF)
        K.quads(B, 'alb_cemento', [[fr.p(uc - .16, y - .33, wc - .16), fr.p(uc + .16, y - .33, wc - .16), fr.p(uc + .16, y - .33, wc + .16), fr.p(uc - .16, y - .33, wc + .16)]], None, (0, 1, 0), (.13, .14, .09, 1))
        B.poly('water', [fr.p(u, y - .115, w) for u, w in _sentido(hoyo(uc, .180), fr)], (1, 1, 1, 1), 'nb')
        # el caño: codo de latón gastado con su florón de mortero; el chorro cae en parábola al centro de la pila
        vy = Y0 - .33
        B.cylinder('steel', fr.p(uc, vy, W0 - .01), .036, .022, seg=10, color=(.42, .36, .24, 1), mode='vc', axis=fr.W, caps=(False, True))
        B.cylinder('steel', fr.p(uc, vy, W0), .017, .125, seg=8, color=(.52, .43, .26, 1), mode='vc', axis=fr.W, caps=(False, False))
        B.cylinder('steel', fr.p(uc, vy, W0 + .1255), .0135, .0, seg=8, color=(.04, .04, .03, 1), mode='vc', axis=fr.W, caps=(False, True))
        cae = vy - (y - .115)
        t1 = math.sqrt(2 * cae / 9.8)
        x1 = wc - (W0 + .122)
        ch = []
        for q in np.linspace(0, 1, 9):
            ch.append(fr.p(uc + .004 * math.sin(7 * q + i), vy - cae * q * q, W0 + .122 + x1 * q))
        _chorro(o, ch, [.0125 - .0045 * q for q in np.linspace(0, 1, 9)])
        for rr, k in ((.045, .010), (.085, .004)):          # las ondas donde rompe
            Q = []
            for j in range(12):
                a0, a1 = 2 * math.pi * j / 12, 2 * math.pi * (j + 1) / 12
                w_ = .017
                Q.append([fr.p(uc + (rr - w_) * math.cos(a0), y - .115, wc + (rr - w_) * math.sin(a0)), fr.p(uc + (rr - w_) * math.cos(a1), y - .115, wc + (rr - w_) * math.sin(a1)),
                          fr.p(uc + rr * math.cos(a1), y - .115 + k, wc + rr * math.sin(a1)), fr.p(uc + rr * math.cos(a0), y - .115 + k, wc + rr * math.sin(a0))])
            K.quads(B, 'water', Q, None, (0, 1, 0), (1, 1, 1, 1), 'nb')
        o.calca('churrete_gargola', fr, uc, vy - .22, W0 + .008, .26, .46, (.75, .85, .65, 1))
        p = fr.p(uc + .31, 0, W0 + .13)                     # verdín entre pila y pila, al pie del paño: donde siempre está mojado
        o.calca_suelo('verdin_suelo', p[0], p[2], giro + math.pi * (i % 2), .60, .26, y=lambda x, z, u=uc + .31: _y_franja(u), alza=.006)
    # bordillo delantero y fondo del foso por los costados
    o.caja('curb', fr, P0, P1, Y_NE - .4, Y_NE + .0, W1, W1 + .16, (.62, .57, .49, 1), 'k')
    q = [(P0, Y_NE), (P1, Y_SO)]
    pt = lambda u, y, w: fr.p(u, y, w)  # noqa: E731
    K.quads(B, 'alb_cemento', [[pt(P0, Y_NE + .035, W1), pt(P1, Y_SO + .035, W1), pt(P1, Y_SO + .035, W1 + .16), pt(P0, Y_NE + .035, W1 + .16)],
                        [pt(P0, Y_NE - .1, W1), pt(P1, Y_SO - .1, W1), pt(P1, Y_SO + .035, W1), pt(P0, Y_NE + .035, W1)],
                        [pt(P0, Y_NE - .2, W1 + .16), pt(P1, Y_SO - .2, W1 + .16), pt(P1, Y_SO + .035, W1 + .16), pt(P0, Y_NE + .035, W1 + .16)]],
            None, [(0, 1, 0), tuple(-c for c in fr.W), fr.W], (.66, .61, .53, 1))
    for u, h in ((P1, 1), (P0, -1)):                      # el suelo queda por encima en el lado SO
        ys = [max(g(u, w), _y_franja(u)) + .004 for w in (.3, 1.0, W1 + .17)]
        K.quads(B, 'alb_cemento', [[pt(u, _y_franja(u) - .012, W0 + .005), pt(u, _y_franja(u) - .012, W1 + .17), pt(u, ys[2], W1 + .17), pt(u, ys[0], W0 + .005)]], None, np.array(fr.U) * -h, (.66, .62, .54, 1))
        K.quads(B, 'alb_cemento', [[pt(u, ys[0], .3), pt(u, ys[2], W1 + .17), pt(u + h * .14, ys[2], W1 + .17), pt(u + h * .14, ys[0], .3)]], None, (0, 1, 0), (.66, .61, .53, 1))
    p = fr.p(P1 + .42, 0, 1.12)
    o.calca_suelo('rejilla', p[0], p[2], math.atan2(-fr.U[2], fr.U[0]) + math.pi / 2, .8, .34, y=lambda x, z: D.altura_zona('fuente', np.array([x]), np.array([z]))[0])

    _lapida(o, fr.sub(U_LAP, Y0, 0.0))
    _alrededor_fuente(o, g)
    p = fr.p(U_LAP, Y0, 1.1)
    o.ctx.sonido('amb.pilar', p[0], p[1] - .2, p[2], .9, 17)
    q = fr.p(U_LAP, 0, 2.2)
    o.ctx.cobertura(*[fr.p(P1 + 3.0, 0, 1.15)[i] for i in (0, 2)], fr.W[0], fr.W[2], .6)
    o.ctx.markers.append(dict(kind='agua', p=[round(q[0], 2), round(Y_NE, 2), round(q[2], 2)]))


def _arriba(pts, T):
    """Triángulos con la cara hacia arriba."""
    out = []
    for t in T:
        a, c, d = (np.array(pts[i]) for i in t)
        out.append(t if np.cross(c - a, d - a)[1] > 0 else t[::-1])
    return out


def _sentido(uw, fr):
    P = [fr.p(u, 0, w) for u, w in uw]
    a = sum(p[2] * q[0] - p[0] * q[2] for p, q in zip(P, P[1:] + P[:1]))
    return uw if a > 0 else uw[::-1]


def _chorro(o, linea, radios, seg=6):
    """Hilo de agua de grosor variable (material del agua, sin hornear)."""
    P = np.array(linea, float)
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    e1 = np.cross(t, (0.31, .2, .93))
    e1 /= np.linalg.norm(e1, axis=1)[:, None]
    e2 = np.cross(t, e1)
    a = np.arange(seg) * 2 * math.pi / seg
    R = P[:, None] + (e1[:, None] * np.cos(a)[None, :, None] + e2[:, None] * np.sin(a)[None, :, None]) * np.array(radios)[:, None, None]
    Q, H = [], []
    for i in range(len(P) - 1):
        for j in range(seg):
            k = (j + 1) % seg
            Q.append([R[i, j], R[i, k], R[i + 1, k], R[i + 1, j]])
            H.append(R[i, j] + R[i, k] - 2 * P[i])
    o.K.quads(o.B, 'water', Q, None, H, (1, 1, 1, 1), 'nb')


def _lapida(o, fr):
    """Lápida de mármol en relieve: composición propia a partir del esquema real (cuerpo con cartela, medio punto con colgaduras y dos pilastras)."""
    B = o.B
    m, som = (.90, .89, .85, 1), (.72, .70, .64, 1)
    e = .07
    # cuerpo
    b.muro(B, 'alb_cal', fr.sub(-1.0, 0, e), 2.0, 0.0, .80, tinte=m, colision=None)
    o.caja('alb_cal', fr, -1.0, 1.0, 0, .80, 0, e, m, 'lrt')
    # marco de la cartela: dos junquillos y el campo rehundido, esquinas con rosetas
    for a, h0, h1, w0, w1, gr in ((.60, .045, .745, e, e + .022, .024), (.555, .09, .70, e, e + .010, .012)):
        for q in ((-a, a, h0, h0 + gr), (-a, a, h1 - gr, h1), (-a, -a + gr, h0, h1), (a - gr, a, h0, h1)):
            o.caja('alb_cal', fr, *q, w0, w1, m, 'flrtb')
    for su in (-1, 1):
        for h in (.145, .645):
            for r_, a in ((.052, .012), (.030, .020), (.010, .026)):
                B.cylinder('alb_cal', fr.p(su * .50, h, e), r_, a, seg=14, color=m if r_ != .030 else som, mode='vc', axis=fr.W, caps=(False, True))
    for i in range(12):                                   # greca de dientes entre las rosetas
        u = -.385 + i * .07
        for h in (.115, .665):
            o.caja('alb_cal', fr, u - .018, u + .018, h, h + .014, e, e + .009, m, 'ftlrb')
    _texto(o, fr, ['FUENTE DE LOS CAÑOS', 'QUE EL PUEBLO DE ALBÁNCHEZ', 'LEVANTÓ DE NUEVO', 'EL AÑO DE 1880', 'BEBED Y SEGUID CAMINO'], 0, .545, e + .002, .046, 'alb_cal', som, 1.95, 0.0, .86)
    # grieta vieja que baja del hombro
    o.calca('grieta_v', fr, .83, .52, e + .003, .22, .62)
    # medio punto
    R = .72
    z0 = .80
    W = 2 * R
    arr = [(R - R * math.cos(math.pi * i / 24), z0 + .05 + (R - .05) * math.sin(math.pi * i / 24)) for i in range(25)]
    f2 = fr.sub(-R, 0, e - .01)
    b.muro(B, 'alb_cal', f2, W, z0, [(max(0, u), v) for u, v in arr], tinte=(.84, .83, .79, 1), colision=None)
    A = [f2.p(u, v, 0) for u, v in arr]
    C = [f2.p(u, v, -(e - .01)) for u, v in arr]
    o.K.quads(B, 'alb_cal', [[p, q, s, t] for p, q, s, t in zip(A, A[1:], C[1:], C)], None, [np.array(p) - np.array(fr.p(0, z0, 0)) for p in A[:-1]], m)
    aro = lambda k: [fr.p((u - R) * k, z0 + (v - z0) * k, e) for u, v in arr]  # noqa: E731
    o.tubo('alb_cal', aro(.965), .020, 6, m)
    o.tubo('alb_cal', aro(.90), .009, 4, m)
    # friso de hojas
    o.caja('alb_cal', fr, -R + .02, R - .02, z0, z0 + .016, e - .01, e + .014, m, 'ftlrb')
    o.caja('alb_cal', fr, -R + .04, R - .04, z0 + .13, z0 + .142, e - .01, e + .012, m, 'ftlrb')
    for i in range(9):
        u = -.56 + i * .14
        for k, (dx, h) in enumerate(((0, .095), (-.032, .07), (.032, .07))):
            q = [fr.p(u + dx * .2, z0 + .02, e), fr.p(u + dx + .014, z0 + .02 + h * .55, e + .012), fr.p(u + dx * 1.3, z0 + .02 + h, e), fr.p(u + dx - .014, z0 + .02 + h * .55, e + .012)]
            o.K.quads(B, 'alb_cal', [q], None, fr.W, m)
    # colgaduras: tres pliegues que caen del centro a cada lado, y la caída con su borla
    for su in (-1, 1):
        for k in range(4):
            a, h = .055 * k, .05 * k
            pl = [fr.p(su * (.04 + .44 * t), z0 + .60 - .02 * k - (.20 + h) * math.sin(math.pi * t * .82) - .13 * t, e - .004 + .006 * k % .012) for t in np.linspace(0, 1, 8)]
            o.tubo('alb_cal', pl, .017 - .0015 * k, 5, m if k % 2 else som)
        for k in range(3):
            o.tubo('alb_cal', [fr.p(su * (.47 + .022 * (k - 1)), z0 + .47, e), fr.p(su * (.475 + .034 * (k - 1)), z0 + .23, e)], .013, 5, m if k != 1 else som)
        B.cylinder('alb_cal', fr.p(su * .475, z0 + .165, e + .004), .024, .05, seg=8, color=m, mode='vc', radius_top=.010)
        B.cylinder('alb_cal', fr.p(su * .475, z0 + .48, e - .005), .026, .02, seg=10, color=m, mode='vc', axis=fr.W, caps=(False, True))
    # tarja central con tres ondas de agua y el cántaro
    ov = [(.105 * math.cos(2 * math.pi * i / 20), .125 * math.sin(2 * math.pi * i / 20)) for i in range(21)]
    o.tubo('alb_cal', [fr.p(u, z0 + .34 + v, e) for u, v in ov], .012, 5, m)
    for j in range(3):
        o.tubo('alb_cal', [fr.p(-.075 + .15 * t, z0 + .245 + .026 * j + .006 * math.sin(t * 19), e - .004) for t in np.linspace(0, 1, 12)], .006, 4, m)
    for (h0, r0), (h1, r1) in zip(((.325, .018), (.34, .034), (.37, .042), (.40, .030), (.415, .014), (.43, .020)), ((.34, .034), (.37, .042), (.40, .030), (.415, .014), (.43, .020), (.435, .020))):
        o.K.quads(B, 'alb_cal', [[fr.p(-r0, z0 + h0, e + .002), fr.p(r0, z0 + h0, e + .002), fr.p(r1, z0 + h1, e + .002), fr.p(-r1, z0 + h1, e + .002)]], None, fr.W, som)
    # pilastras lisas con el paño hundido
    for su in (-1, 1):
        c = su * 1.19
        gris, f = (.70, .67, .60, 1), .045
        for q in ((c - .17, c - .09, 0, 1.08), (c + .09, c + .17, 0, 1.08), (c - .09, c + .09, .96, 1.08), (c - .09, c + .09, 0, .10)):
            o.caja('alb_cemento', fr, *q, 0, f, (1, .97, .92, 1), 'flrtb')
        o.caja('alb_cemento', fr, c - .09, c + .09, .10, .96, 0, .012, gris, 'f')
        o.caja('alb_cemento', fr, c - .19, c + .19, 1.08, 1.12, 0, .06, (1, .97, .92, 1), 'flrtb')
    q = [fr.p(-1.36, 0, .0), fr.p(1.36, 0, 0), fr.p(1.36, 1.1, 0), fr.p(-1.36, 1.1, 0)]
    b.col_tris(B, [fr.p(-1.0, 0, e), fr.p(1.0, 0, e), fr.p(.72, 1.5, e), fr.p(-.72, 1.5, e)], [(0, 1, 2), (0, 2, 3)], 'tile')
    del q
    o.calca('hojas_rincon', fr.sub(0, .005, 0), 0, .10, .05, 1.9, .2)


def _alrededor_fuente(o, g):
    B, D, ctx, fr = o.B, o.D, o.ctx, F0
    pt = lambda u, w: (fr.p(u, 0, w)[0], fr.p(u, 0, w)[2])  # noqa: E731
    ys = lambda x, z: float(D.altura(x, z))  # noqa: E731
    # -- pretil del oeste: contención hacia el patio de cantos, encalado por la fuente
    ej = _por([(-42.66, -74.26), (-42.8, -75.4), (-40.2, -78.8), (-36.6, -83.6), (-33.8, -89.6), (-31.7, -91.9)], 1.6)
    A = np.array(ej)
    n = np.array([_nor(p, q) for p, q in zip(ej, ej[1:])] + [_nor(ej[-2], ej[-1])])
    dentro = b.dentro_anillos(D.zona('fuente').anillos, *(A[3] + n[3] * .4))
    lado = -1 if dentro else 1                              # hacia dónde cae
    f = np.array(D.altura_zona('fuente', A[:, 0] - n[:, 0] * lado * .5, A[:, 1] - n[:, 1] * lado * .5))
    c = np.array([_y_patio(o, *(p + k * lado * .4)) for p, k in zip(A, n)])
    c = np.minimum(c, f)
    s = np.array(_largo(ej))
    top = f + np.interp(s, (0, s[-1] - 5, s[-1]), (.88, .88, .42))
    top = np.minimum.accumulate(top)
    cara = dict(mat='alb_mamposteria_cal', tinte=(.93, .90, .84, 1), mat2='alb_cal', tinte2=CAL)
    if lado > 0:
        o.muro(ej, c, f, top, .18, -.18, tapa=('alb_cal', CAL, .09, .05), romo=True, **cara)
    else:
        o.muro(ej, f, c, top, .18, -.18, mat='alb_cal', tinte=CAL, mat2='alb_mamposteria_cal', tinte2=cara['tinte'], tapa=('alb_cal', CAL, .09, .05), romo=True)
    for k in (4, 7):
        ctx.cobertura(*(A[k] - n[k] * lado * .75), *(-n[k] * lado), .9)
    # poyo de obra al pie del pretil, a la sombra
    m = min(range(len(ej)), key=lambda i: math.dist(ej[i], (-38.3, -81.3)))
    q0, q1 = A[m - 1] - n[m - 1] * lado * .42, A[m + 1] - n[m + 1] * lado * .42
    yb = [float(D.altura_zona('fuente', np.array([q[0]]), np.array([q[1]]))[0]) for q in (q0, q1)]
    o.muro([tuple(q0), tuple(q1)], yb, yb, max(yb) + .40, .22, -.22, 'alb_cal', CAL, ('alb_losa', (.8, .7, .58, 1), .05, .03))
    # -- muro bajo que contiene el talud de la carretera al otro lado de la pista (contenciones 209-211)
    ej = _por([(-24.62, -88.95), (-25.6, -92.8), (-24.0, -95.5), (-24.2, -97.3)], 1.3)
    A = np.array(ej)
    n = np.array([_nor(p, q) for p, q in zip(ej, ej[1:])] + [_nor(ej[-2], ej[-1])])
    lb = np.array(D.altura_zona('libre.7', A[:, 0], A[:, 1]))
    fo = np.minimum(np.array([ys(*(p - k * .5)) for p, k in zip(A, n)]), np.array([ys(*(p + k * .5)) for p, k in zip(A, n)]))
    oeste = n[2][0] < 0
    e2 = ej if oeste else ej[::-1]
    lb, fo = (lb, fo) if oeste else (lb[::-1], fo[::-1])
    o.muro(e2, fo, lb, np.maximum(lb + .14, fo + .35), .0, -.35, 'alb_esquisto', (1, .95, .84, 1), ('alb_cemento', (.95, .9, .82, 1), .04, .02))
    # -- bolardos cónicos de hormigón lavado, arqueta de alumbrado y arqueta blanca con su puertecilla (fotos 061 y 066)
    for i, (x, z) in enumerate(((-27.9, -97.4), (-28.6, -100.3), (-29.9, -103.2))):
        _bolardo(o, x, z, i)
    x, z = -27.95, -98.35
    y = ys(x, z)
    o.bloque('alb_cemento', x, y - .2, z, .84, .30, .84, .25, (1, .98, .93, 1))
    b.col_tris(B, [(x - .42, y + .1, z - .42), (x + .42, y + .1, z - .42), (x + .42, y + .1, z + .42), (x - .42, y + .1, z + .42)], [(2, 1, 0), (3, 2, 0)], 'concrete')
    o.calca_suelo('tapa_alumbrado', x, z, .25, y=lambda *_: y + .10, alza=.006)
    x, z = -27.8, -99.25
    o.bloque('alb_cal', x, y - .3, z, .72, .92, .52, .25, CAL)
    o.bloque('alb_cemento', x, y + .62, z, .80, .05, .60, .25, (1, .98, .93, 1), 'frlktb')
    _tope(B, (x, y + .15, z), (.72, 1.0, .52), .25, 'plaster')
    f = b.geo.Frame((x, y, z), (math.cos(.25), 0, -math.sin(.25)), (0, 1, 0), (math.sin(.25), 0, math.cos(.25)))
    o.caja('plastic', f, -.18, .18, .14, .52, .26, .275, (.03, .03, .03, 1))
    # -- la morera grande y la hojarasca que suelta; farola fernandina junto al murete
    x, z = pt(1.6, 3.1)
    ctx.prop('mulberry_tree_01', x, z, .9, escala=1.14, y=ys(x, z) - .02)
    _alcorque(o, x, z, .62)
    x, z = pt(-7.4, 6.4)
    ctx.prop('mulberry_tree_01', x, z, 2.7, escala=1.0)
    _alcorque(o, x, z, .55)
    r = b.azar('hojas de la fuente')
    for _ in range(9):
        u, w = r.uniform(.5, 9), r.uniform(1.8, 4.4)
        x, z = pt(u, w)
        o.calca_suelo('hojas_a', x, z, r.uniform(0, 6.28), r.uniform(.8, 1.4), r.uniform(.8, 1.3), y=lambda a, c: D.altura(a, c), alza=.010)
    for u, w, a, h in ((P0 - .8, .95, 1.6, .45), (P1 + 2.6, .95, 1.6, .4), (P1 + 5.4, .95, 1.6, .4)):
        x, z = pt(u, w)
        o.calca_suelo('hojas_rincon', x, z, math.atan2(-fr.U[2], fr.U[0]), a, h, alza=.010)
    ctx.prop('street_lamp_01', -40.9, -79.3 + .75, 0.0, y=ys(-40.6, -77.9))
    ctx.prop('bench_park_01', *pt(10.6, 4.35), math.atan2(-fr.W[0], -fr.W[2]))
    ctx.prop('litter_bin_01', *pt(12.3, 4.1), 1.0)


def _alcorque(o, x, z, r_):
    """Aro bajo encalado alrededor del tronco."""
    B, seg = o.B, 18
    y = max(o.y(x + r_ * c, z + r_ * s) for c, s in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    an = [2 * math.pi * i / seg for i in range(seg + 1)]
    P = lambda r, h: [(x + r * math.cos(a), h, z + r * math.sin(a)) for a in an]  # noqa: E731
    e = [(r_ + .10, y - .5), (r_ + .09, y + .13), (r_ + .06, y + .15), (r_ - .03, y + .15), (r_ - .05, y + .12), (r_ - .05, y - .2)]
    for (r0, h0), (r1, h1) in zip(e, e[1:]):
        A, C = P(r0, h0), P(r1, h1)
        w = (h1 - h0, r0 - r1)                             # normal en (radio, alto)
        H = [np.array((math.cos((a + c) / 2) * w[0], w[1], math.sin((a + c) / 2) * w[0])) for a, c in zip(an, an[1:])]
        o.K.quads(B, 'alb_cal', [[p, q, s, t] for p, q, s, t in zip(A, A[1:], C[1:], C)], None, H, CAL)
    b.tapa(B, 'alb_tierra', [[(p[0], p[2]) for p in P(r_ - .05, 0)[:-1]]], y + .02, (.6, .55, .5, 1), 'vc')
    B.cylinder('alb_cal', (x, y - .4, z), .01, .01, seg=3, mode='vc', caps=(False, False))
    b.col_tris(B, P(r_ + .09, y - .3) + P(r_ + .09, y + .14), [t for i in range(seg) for t in ((i, i + 1, seg + 2 + i), (i, seg + 2 + i, seg + 1 + i))], 'plaster')


def _bolardo(o, x, z, i):
    B, seg = o.B, 20
    r = b.azar('bolardo', i)
    y = o.y(x, z)
    ruido = o.Te.ruido
    e = [(.265, -.15), (.268, .055), (.250, .070), (.245, .085), (.205, .30), (.160, .52), (.118, .72), (.098, .80), (.070, .845), (.0, .835)]
    an = np.arange(seg + 1) * 2 * math.pi / seg
    fila = []
    for k, (ra, h) in enumerate(e):
        q = ra * (1 + (.05 * (ruido(np.cos(an) * 3 + i * 7, np.sin(an) * 3 + h * 6, .5, 5) - .5) if k > 3 else 0))
        dh = np.where((k > 6), -.05 * np.maximum(0, np.cos(an - 1.1 - i)) ** 3, 0)      # la cresta, partida por un lado
        fila.append(np.stack([x + q * np.cos(an), y + h + dh, z + q * np.sin(an)], 1))
    Q, H, N, M = [], [], [], []
    for k in range(len(e) - 1):
        (r0, h0), (r1, h1) = e[k], e[k + 1]
        w = np.array((h1 - h0, r0 - r1))
        w = w / np.linalg.norm(w)
        nn = np.stack([np.cos(an) * w[0], np.full(seg + 1, w[1]), np.sin(an) * w[0]], 1)
        for j in range(seg):
            q = [fila[k][j], fila[k][j + 1], fila[k + 1][j + 1], fila[k + 1][j]]
            Q.append(q)
            N.append([nn[j], nn[j + 1], nn[j + 1], nn[j]])
            H.append(nn[j] + nn[j + 1])
            M.append((.93, .86, .74, 1) if k < 2 else (.74, .92, 1.0, 1) if h0 < .5 else (.60, .82, .78, 1))
    M = np.array(M)
    UV = [[(j * .08, 0), (j * .08 + .08, 0), (j * .08 + .08, .2), (j * .08, .2)] for k in range(len(e) - 1) for j in range(seg)]
    UV = [[(u, v + .2 * (i_ // seg)) for u, v in q] for i_, q in enumerate(UV)]
    o.K.quads(B, 'gravel', Q[2 * seg:], UV[2 * seg:], H[2 * seg:], M[2 * seg:], 'vc', np.array(N[2 * seg:]))
    o.K.quads(B, 'alb_cemento', Q[:2 * seg], UV[:2 * seg], H[:2 * seg], M[:2 * seg], 'vc', np.array(N[:2 * seg]))
    B.collider_box((x - .16, y - .1, z - .16), (x + .16, y + .82, z + .16), 'concrete')
    del r


def _y_patio(o, x, z):
    """Cota del suelo que pone este módulo en la hondonada del lavadero."""
    return float(_cota_parque(o)(np.array([x]), np.array([z]), None)[0])


# ------------------------------------------------------------------------------------------------ hondonada del lavadero
LAV = [(-38.9, -103.26), (-34.0, -100.96), (-39.5, -89.4), (-44.4, -91.7)]          # D, C, B, A: planta de la ortofoto
Y_LAV = -17.28                                           # piso del lavadero
M_EJE = [(-41.4, -90.29), (-44.3, -83.5), (-45.5, -82.3), (-47.6, -81.75)]           # murete entre los cantos y el parque
CANTOS = [(-40.2, -78.8), (-36.6, -83.6), (-33.8, -89.6), (-30.2, -93.4), (-29.6, -98.0), (-30.86, -103.3), LAV[1], LAV[2], *M_EJE, (-50.0, -81.2), (-44.2, -80.6)]
VERDE = [(-50.0, -81.2), (-57.0, -83.5), (-57.5, -91.0), (-53.5, -99.5), (-47.0, -105.5), (-38.0, -107.5), (-31.5, -106.0), (-30.86, -103.3),
         LAV[1], LAV[0], LAV[3], *M_EJE]
PILON, R_PILON = (-46.8, -88.3), 2.5


def _cota_parque(o):
    """y(x, z, cantos=bool o None): el relieve del LiDAR limpio de los borrones de muros, cosido al terreno en el borde."""
    if getattr(o, '_cp', None):
        return o._cp
    D, Te = o.D, o.Te
    cierra = lambda r: r + r[:1]  # noqa: E731
    P = cierra(PARQUE)
    fuera = np.array([(*a, *c) for a, c in zip(P, P[1:]) if (a, c) not in ((PARQUE[-1], PARQUE[0]), (PARQUE[-2], PARQUE[-1]), (PARQUE[-3], PARQUE[-2]))
                      and (c, a) not in ((PARQUE[-1], PARQUE[0]), (PARQUE[-2], PARQUE[-1]), (PARQUE[-3], PARQUE[-2]))], float)
    lav = np.array([(*LAV[1], *LAV[2])], float)

    def f(x, z, cantos=None):
        x, z = np.asarray(x, float), np.asarray(z, float)
        alt = np.asarray(D.altura_zona('campo_04004A00100435', x, z), float)
        if cantos is None:
            c = b.dentro_anillos([CANTOS], x, z)
        else:
            c = np.full(x.shape, bool(cantos))
        lo = np.interp(x, (-50, -45.6), (-18.02, -17.15))
        hi = np.interp(z, (-96, -93.4, -92, -90, -88, -86), (-15.6, -15.75, -16.1, -16.7, -16.98, -17.05))
        k = np.clip((-98 - z) / 4, 0, 1)
        t = np.clip(alt, lo, np.maximum(hi, lo + .02)) * (1 - k) + alt * k
        d = Te.dist_segmentos(x, z, lav)
        w = np.clip(1 - (d - .5) / 1.7, 0, 1)
        w = w * w * (3 - 2 * w)
        t = t * (1 - w) + (Y_LAV - .03) * w
        v = np.where(z > -94, np.minimum(alt, -18.02), alt)
        v = np.where((z > -94) & (x > -52), np.maximum(v, -18.16), v)
        y = np.where(c, t, v)
        w = np.clip(Te.dist_segmentos(x, z, fuera) / 1.3, 0, 1)
        w = w * w * (3 - 2 * w)
        return alt * (1 - w) + y * w
    o._cp = f
    return f


def _revol(o, mat, c, perfil, seg=24, color=b.BLANCO, modo='vc', suave=True, ruido=None, arco=(0, 2 * math.pi), uv=1.0):
    """Superficie de revolución: perfil [(radio, cota)] recorrido con lo macizo a la derecha de la marcha (sube por fuera, vuelve por dentro)."""
    x, z = c
    an = np.linspace(*arco, seg + 1)
    C, S = np.cos(an), np.sin(an)
    P = np.array(perfil, float)
    d = np.diff(P, axis=0)
    L = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
    w = np.stack([d[:, 1], -d[:, 0]], 1) / L[:, None]
    acum = np.concatenate([[0], np.cumsum(L)])
    Q, H, N, T = [], [], [], []
    punto_ = lambda i: np.stack([x + P[i, 0] * (C if ruido is None else C * ruido(an, P[i, 1])), np.full(seg + 1, P[i, 1]), z + P[i, 0] * (S if ruido is None else S * ruido(an, P[i, 1]))], 1)  # noqa: E731
    for i in range(len(P) - 1):
        A, D_ = punto_(i), punto_(i + 1)
        n = np.stack([C * w[i, 0], np.full(seg + 1, w[i, 1]), S * w[i, 0]], 1)
        R = max(P[i, 0], P[i + 1, 0])
        Q.append(np.stack([A[:-1], A[1:], D_[1:], D_[:-1]], 1))
        N.append(np.stack([n[:-1], n[1:], n[1:], n[:-1]], 1))
        H.append(n[:-1] + n[1:])
        u0, u1 = an[:-1] * R * uv, an[1:] * R * uv
        T.append(np.stack([np.stack([u0, np.full(seg, acum[i])], 1), np.stack([u1, np.full(seg, acum[i])], 1), np.stack([u1, np.full(seg, acum[i + 1])], 1), np.stack([u0, np.full(seg, acum[i + 1])], 1)], 1))
    o.K.quads(o.B, mat, np.concatenate(Q), np.concatenate(T), np.concatenate(H), color, modo, np.concatenate(N) if suave else None)


def _col_cilindro(o, c, r, y0, y1, seg=12, sup='concrete', tapa=False):
    P = [(c[0] + r * math.cos(2 * math.pi * i / seg), c[1] + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    v = [(p[0], y0, p[1]) for p in P] + [(p[0], y1, p[1]) for p in P]
    t = [q for i in range(seg) for q in ((i, (i + 1) % seg, seg + (i + 1) % seg), (i, seg + (i + 1) % seg, seg + i))]
    if tapa:
        t += [(seg, seg + i + 1, seg + i) for i in range(1, seg - 1)]
    b.col_tris(o.B, v, t, sup)


def _viga(o, A, C, ancho, alto, color=(.62, .50, .40, 1), mat='alb_madera', caras=4):
    """Madero de sección rectangular entre dos puntos (eje en el centro de la cara de arriba)."""
    A, C = np.asarray(A, float), np.asarray(C, float)
    t = (C - A) / np.linalg.norm(C - A)
    s = np.cross(t, (0, 1.0, 0))
    s = s / np.linalg.norm(s) * ancho / 2
    n = np.cross(s, t)
    n = n / np.linalg.norm(n) * alto
    n = n if n[1] > 0 else -n
    L = float(np.linalg.norm(C - A))
    q = lambda P: [P + s, P - s, P - s - n, P + s - n]  # noqa: E731
    a, c = q(A), q(C)
    Q, H, T = [], [], []
    for i, h in ((0, n), (1, -s), (2, -n), (3, s)):
        j = (i + 1) % 4
        w = float(np.linalg.norm(a[j] - a[i]))
        Q.append([a[i], a[j], c[j], c[i]])
        H.append(h)
        T.append([(0, 0), (w, 0), (w, L), (0, L)])
    if caras == 6:
        Q += [a, c]
        H += [-t, t]
        T += [[(0, 0), (ancho, 0), (ancho, alto), (0, alto)]] * 2
    o.K.quads(o.B, mat, Q, T, H, color)


def parque(o):
    B, ctx, D = o.B, o.ctx, o.D
    f = _cota_parque(o)
    ruido = o.Te.ruido
    filo = lambda R: [p for a, c in zip(R, R[1:] + R[:1]) for p in o.Te.parte_arista(tuple(a), tuple(c))]  # noqa: E731
    for R, cantos, mat in ((CANTOS, True, 'alb_canto'), (VERDE, False, 'alb_tierra')):
        R = R if b.area(R) > 0 else R[::-1]
        p2, T = b.triangula([filo(R)], _rejilla(R, 1.1))
        A = np.array(p2)
        y = f(A[:, 0], A[:, 1], cantos)
        pts = [(float(p[0]), float(h), float(p[1])) for p, h in zip(p2, y)]
        T = _arriba(pts, T)
        d = .3
        N = np.stack([f(A[:, 0] - d, A[:, 1], cantos) - f(A[:, 0] + d, A[:, 1], cantos), np.full(len(A), 2 * d), f(A[:, 0], A[:, 1] - d, cantos) - f(A[:, 0], A[:, 1] + d, cantos)], 1)
        N /= np.linalg.norm(N, axis=1)[:, None]
        n1, n2 = ruido(A[:, 0], A[:, 1], 3.1, 61), ruido(A[:, 0], A[:, 1], 1.2, 62)
        if cantos:
            col = (.84 + .16 * n1)[:, None] * np.array([1.0, 1.0, 1.0])
        else:
            col = (.80 + .20 * n1 + .08 * (n2 - .5))[:, None] * np.array([1.0, .98, .93])
        if cantos:
            o.Te.emite(B, mat, 'lm', pts, T, A, col, N)
        else:                                             # grava blanquecina alrededor de los juegos y el pilón; tierra hacia los bordes
            c = A[np.array(T)].mean(1)
            g_ = np.hypot((c[:, 0] + 48.5) / 7.5, (c[:, 1] + 89) / 7.0) + .25 * (ruido(c[:, 0], c[:, 1], 2.2, 63) - .5) < 1
            T = np.array(T)
            for si, m_, k in ((True, 'alb_cemento', 1.0), (False, 'alb_tierra', 1.0)):
                t = T[g_ == si]
                us, inv = np.unique(t, return_inverse=True)
                o.Te.emite(B, m_, 'lm', np.array(pts)[us], inv.reshape(t.shape), A[us], col[us] * k, N[us])
    # canto del pavimento donde la fuente y la pista quedan por encima
    ej = _por([PARQUE[-1], PARQUE[-2], PARQUE[-3], PARQUE[-4], (-30.86, -103.3)], 1.0)
    A = np.array(ej)
    yb = f(A[:, 0], A[:, 1], True)
    yt = np.array([float(D.altura_zona('fuente' if p[1] > -93.4 else 'rampa_fuente', *p)) for p in ej])
    k = np.abs(yt - yb).max() > .01
    if k:
        P, Q_ = _alza(ej, np.minimum(yb, yt) - .05), _alza(ej, np.maximum(yb, yt) + .004)
        for lado in (1, -1):
            _faja(B, 'alb_cemento', P, Q_, lado, (.95, .9, .82, 1), 'vc', 'concrete')
    # murete de piedra con albardilla blanca y baranda de nudos
    ej = _por(_suave(M_EJE, 2), .9)
    ej = [ej[i] for i in o.pz.aligera(ej, (.02, .02))]
    n = [_nor(p, q) for p, q in zip(ej, ej[1:])] + [_nor(ej[-2], ej[-1])]
    A, n = np.array(ej), np.array(n)
    hacia = b.dentro_anillos([CANTOS], *(A[1] + n[1] * .3))      # el lado + mira a los cantos
    if not hacia:
        ej, A, n = ej[::-1], A[::-1], -n[::-1]
    yc, yp = f(A[:, 0] + n[:, 0] * .3, A[:, 1] + n[:, 1] * .3, True), f(A[:, 0] - n[:, 0] * .3, A[:, 1] - n[:, 1] * .3, False)
    top = np.full(len(ej), float(np.max(yc)) + .72)
    o.muro(ej, yc, yp, top, .17, -.17, 'alb_esquisto', (.96, .92, .84, 1), ('alb_cal', CAL, .09, .06), mat2='alb_mamposteria_cal', tinte2=CAL, romo=True)
    o.baranda(_alza(ej, top), alto=.88, sep=.15, postes=1.9, nudos=True)
    for i in (2, len(ej) // 2):
        _cobertura(o, (A[i][0] + n[i][0] * .7, A[i][1] + n[i][1] * .7), n[i], .8, yc[i])
    # la acequia que baja el agua de la fuente al lavadero
    ac = [(-42.75, -83.75), (-41.75, -86.6), (-40.38, -89.80)]
    ac = _por(_suave(ac, 1), 1.2)
    A = np.array(ac)
    ya = f(A[:, 0], A[:, 1], True)
    ya = np.interp(_largo(ac), (0, _largo(ac)[-1]), (float(ya.max()) + .30, float(ya.max()) + .24))
    yg = f(A[:, 0], A[:, 1], True)
    for d0, d1 in ((.30, .18), (-.18, -.30)):
        o.muro(ac, yg, yg, ya, d0, d1, 'alb_cal', CAL, None, modo='vc', hondo=.1)
    izq, der = b.desplaza(ac, .185), b.desplaza(ac, -.185)
    for i in range(len(ac) - 1):
        o.K.quads(B, 'alb_cemento', [[(*_v((izq[i][0], ya[i] - .2, izq[i][1])),), _v((izq[i + 1][0], ya[i + 1] - .2, izq[i + 1][1])), _v((der[i + 1][0], ya[i + 1] - .2, der[i + 1][1])), _v((der[i][0], ya[i] - .2, der[i][1]))]], None, (0, 1, 0), (.42, .44, .34, 1))
        o.K.quads(B, 'water', [[_v((izq[i][0], ya[i] - .075, izq[i][1])), _v((izq[i + 1][0], ya[i + 1] - .075, izq[i + 1][1])), _v((der[i + 1][0], ya[i + 1] - .075, der[i + 1][1])), _v((der[i][0], ya[i] - .075, der[i][1]))]], None, (0, 1, 0), (1, 1, 1, 1), 'nb')
    x, z = -42.95, -83.2
    o.bloque('alb_cemento', x, float(yg[0]) - .2, z, .75, .62, .75, .38, (1, .97, .92, 1))
    _tope(B, (x, float(yg[0]) + .1, z), (.75, .65, .75), .38, 'concrete')
    o.calca_suelo('tapa_agua', x, z, .38, .6, .6, y=lambda *_: float(yg[0]) + .42, alza=.004)
    for u in (.35, .7):
        p, _t = _a_lo_largo(ac, _largo(ac)[-1] * u)
        o.calca_suelo('verdin_suelo', p[0] + .42, p[1] + .1, u * 4, 1.0, .8, y=lambda x, z: f(np.array([x]), np.array([z]), True)[0])
    # jardinera de obra en el codo, con adelfa
    x, z = -40.3, -86.9
    o.bloque('alb_cemento', x + 1.05, _y_patio(o, x + 1.05, z) - .2, z, .12, .46, 1.7, .2, (1, .97, .92, 1))
    for k, e in ((-.36, .74), (.36, .66)):                # dos matas, para no cargar un modelo más por una sola
        ctx.prop('shrub_planter_10x10', x + .55 + k * math.cos(.38), z - .1 + k * math.sin(.38), k * 9, y=_y_patio(o, x + .5, z) - .05, escala=e)

    # -- el pilón redondo
    y0 = float(f(np.array([PILON[0]]), np.array([PILON[1]]), False)[0])
    R, yt = R_PILON, y0 + .66
    _revol(o, 'alb_cal', PILON, [(R, y0 - .35), (R, yt - .05), (R + .035, yt - .05), (R + .035, yt - .012), (R + .02, yt), (R - .28, yt), (R - .30, yt - .015), (R - .30, y0 + .28)], 40, CAL)
    _revol(o, 'alb_cemento', PILON, [(R - .30, y0 + .28), (R - .32, y0 - .10), (.0, y0 - .10)], 40, (.42, .46, .36, 1), suave=False)
    B.poly('water', [(PILON[0] + (R - .30) * math.cos(a), yt - .17, PILON[1] + (R - .30) * math.sin(a)) for a in np.linspace(2 * math.pi, 0, 41)[:-1]], (1, 1, 1, 1), 'nb')
    _col_cilindro(o, PILON, R + .02, y0 - .2, yt, 14, 'plaster')
    aro = [(PILON[0] + (R - .13) * math.cos(a), yt, PILON[1] + (R - .13) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 29)]
    o.baranda(aro, alto=.80, sep=.15, postes=2.4, nudos=True)
    rz = lambda a, h: 1 + .30 * (ruido(np.cos(a) * 2 + 9, np.sin(a) * 2 + h * 3.0, .8, 71) - .5)  # noqa: E731
    _revol(o, 'alb_esquisto', PILON, [(.42, y0 - .1), (.36, y0 + .25), (.27, y0 + .62), (.17, y0 + .98), (.07, y0 + 1.12), (0, y0 + 1.13)], 11, (.86, .80, .68, 1), ruido=rz)
    p0 = (PILON[0], y0 + 1.10, PILON[1])
    for a in (.4, 2.5, 4.6):
        q = np.linspace(0, 1, 7)
        _chorro(o, [(p0[0] + math.cos(a) * .52 * t, p0[1] + .10 * t * 2.2 - .84 * t * t, p0[2] + math.sin(a) * .52 * t) for t in q], [.011 - .004 * t for t in q], 5)
    r = b.azar('pilón')
    for i in range(5):
        a = r.uniform(0, 6.28)
        fr = b.geo.Frame((PILON[0] + R * math.cos(a), y0, PILON[1] + R * math.sin(a)), (math.sin(a), 0, -math.cos(a)), (0, 1, 0), (math.cos(a), 0, math.sin(a)))
        o.calca(r.choice(('verdin_muro', 'churrete_gargola', 'desconchon_bajo')), fr, 0, .26, .045, .5, .5)

    _lavadero(o, f)
    _juegos(o, f)
    # cierre del parque: bordillo de hormigón hacia la rambla, y árboles
    ej = _por([(-56.3, -84.2), (-56.8, -90.8), (-53.0, -98.9)], 2.0)
    A = np.array(ej)
    y = f(A[:, 0], A[:, 1], False)
    o.muro(ej, y, y, y + .38, .12, -.12, 'concrete', (1, 1, 1, 1), None, modo='vc')
    for pid, x, z, e, g in (('pine_tree_02', -53.6, -86.4, 1.0, .4), ('fig_tree_01', -48.7, -98.2, 1.0, 2.0), ('fig_tree_01', -44.0, -106.0, 1.05, 4.0), ('mulberry_tree_01', -37.2, -105.4, .85, 1.0),
                            ('shrub_planter_10x10', -44.6, -81.6, 1.4, .3), ('shrub_planter_10x10', -47.6, -80.5, 1.15, 1.2), ('shrub_planter_10x10', -46.7, -80.7, 1.0, 4.2), ('dry_shrub_01', -51.5, -83.4, 1.0, 1.0), ('esparto_01', -55.0, -95.0, 1.0, 1.0)):
        ctx.prop(pid, x, z, g, y=float(f(np.array([x]), np.array([z]), None)[0]) - .03, escala=e)
    ctx.prop('street_lamp_01', -44.9, -84.6, 0, y=float(f(np.array([-44.9]), np.array([-84.6]), False)[0]))


def _rejilla(R, paso):
    A = np.array(R)
    (x0, z0), (x1, z1) = A.min(0), A.max(0)
    X, Z = np.meshgrid(np.arange(x0 + paso / 3, x1, paso), np.arange(z0 + paso / 3, z1, paso))
    X = X + (np.round(Z / paso) % 2) * paso / 2
    X, Z = X.ravel(), Z.ravel()
    m = b.dentro_anillos([R], X, Z)
    X, Z = X[m], Z[m]
    for a, c in zip(A, np.roll(A, -1, 0)):
        d = c - a
        t = np.clip(((X - a[0]) * d[0] + (Z - a[1]) * d[1]) / max(1e-9, d @ d), 0, 1)
        k = np.hypot(X - a[0] - t * d[0], Z - a[1] - t * d[1]) > paso * .4
        X, Z = X[k], Z[k]
    return list(zip(X.tolist(), Z.tolist()))


def _lavadero(o, f):
    """Nave encalada a dos aguas, ciega por tres lados y abierta al patio de cantos por el este, con las pilas corridas en medio."""
    B, K, ctx = o.B, o.K, o.ctx
    R = LAV
    assert b.area(R) > 0
    al, g = -14.98, .35
    ancho = math.dist(R[0], R[1])
    sube = ancho / 2 * .33
    r = b.azar('lavadero')
    cal = (.97, .96, .93, 1)
    dint = [(R[i][0] + (R[j][0] - R[i][0]) * 0, R[i][1]) for i, j in ((0, 1), (1, 2), (2, 3), (3, 0))]
    dint = b.desplaza(R, -g, True)
    for i, nombre in enumerate(('N', 'E', 'S', 'O')):
        a, c = R[i], R[(i + 1) % 4]
        fr, W = b.marco(a, c, 0.0)
        nx, nz = fr.W[0], fr.W[2]
        yb = [(W * k / 6, float(f(np.array([fr.p(W * k / 6, 0, .15)[0]]), np.array([fr.p(W * k / 6, 0, .15)[2]]), nombre == 'E')[0]) - .4) for k in range(7)]
        alto = [(0, al), (W / 2, al + sube), (W, al)] if nombre in 'NS' else al
        hu = []
        if nombre == 'E':
            hu = [(.50, Y_LAV, 4.12, -15.32), (4.55, Y_LAV, 8.25, -15.32), (8.68, Y_LAV, W - .50, -15.32)]
        elif nombre == 'O':
            hu = [(2.2, -16.0, 2.8, -15.5), (W - 2.8, -16.0, W - 2.2, -15.5)]
        b.muro(B, 'alb_cal', fr, W, yb, alto, hu, cal, colision=None if hu and nombre == 'E' else 'plaster')
        ai, ci = dint[i], dint[(i + 1) % 4]
        fi, Wi = b.marco(ci, ai, 0.0)                      # la cara de dentro, mirando al revés
        alti = [(0, al - .02), (Wi / 2, al + sube * .93), (Wi, al - .02)] if nombre in 'NS' else al - .02
        hi = [(Wi - (h[2] - g), h[1], Wi - (h[0] - g), h[3]) for h in hu]
        b.muro(B, 'alb_cal', fi, Wi, Y_LAV - .1, alti, hi, (.92, .91, .87, 1), colision=None if nombre == 'E' else 'plaster')
        for h in hu:
            for (u0, v0, u1, v1), d in (((h[0], h[1], h[0], h[3]), 1), ((h[2], h[1], h[2], h[3]), -1)):
                K.quads(B, 'alb_cal', [[fr.p(u0, v0 - .1, 0), fr.p(u0, v0 - .1, -g), fr.p(u0, v1, -g), fr.p(u0, v1, 0)]], None, np.array(fr.U) * d, cal)
            K.quads(B, 'alb_cal', [[fr.p(h[0], h[3], 0), fr.p(h[2], h[3], 0), fr.p(h[2], h[3], -g), fr.p(h[0], h[3], -g)]], None, (0, -1, 0), cal)
            if nombre == 'O':
                K.quads(B, 'alb_losa', [[fr.p(h[0], h[1], .03), fr.p(h[2], h[1], .03), fr.p(h[2], h[1], -g), fr.p(h[0], h[1], -g)]], None, (0, 1, 0), (.8, .7, .6, 1))
                for k in range(1, 4):
                    u = h[0] + (h[2] - h[0]) * k / 4
                    o.barrotes('iron', [fr.p(u, h[1], -.12)], h[3] - h[1], .016, math.atan2(-fr.U[2], fr.U[0]))
        if nombre == 'E':
            for u0, u1 in ((0, .5), (4.12, 4.55), (8.25, 8.68), (W - .5, W)):
                c_ = fr.p((u0 + u1) / 2, Y_LAV + 1.1, -g / 2)
                _tope(B, c_, (u1 - u0, 2.6, g), math.atan2(-fr.U[2], fr.U[0]), 'plaster')
            # escalón de hormigón de lado a lado
            o.caja('alb_hormigon', fr, 0, W, Y_LAV - .5, Y_LAV + .02, -g, .06, (1, .97, .92, 1), 'fkt')
            o.rotulo('placa_lavadero', fr, W / 2, -15.13, .012, .62, .295)
            fE, WE = fr, W
        elif nombre == 'S':
            o.calca('humedad_a', fr, 1.6, -17.7, .006, 2.4, 1.1)
            o.calca('desconchon_bajo', fr, 4.3, -17.6, .008)
            o.calca('grieta_a', fr, 3.4, -16.1, .006)
            fS, WS = fr, W
        else:
            o.calca('humedad_b', fr, W * .4, -17.8, .006, 3.4, 1.1)
        if nombre != 'E':
            b.desgaste(B, fr.sub(0, yb[3][1] + .4, 0), W, ('lavadero', i))
        del nx, nz
    # piso
    b.tapa(B, 'alb_hormigon', [dint], lambda x, z: np.full(np.shape(x), Y_LAV), (.88, .86, .82, 1), 'lm')
    # -- cubierta: dos faldones con alero, tablero de madera por debajo, parejuelos y tirantes
    A3 = lambda p, y: np.array((p[0], y, p[1]), float)  # noqa: E731
    D_, C, Bp, A = (np.array(p) for p in R)
    lar = (A - D_) / np.linalg.norm(A - D_)                 # a lo largo, de N a S
    anc = (C - D_) / np.linalg.norm(C - D_)                 # a lo ancho, de O a E
    m0, m1 = (D_ + C) / 2 - lar * .16, (A + Bp) / 2 + lar * .16
    yc = al + sube + .10
    cae = .33
    Lr = float(np.linalg.norm(m1 - m0))
    vuelo = ancho / 2 + .28
    celda = b.geo.cell_of(*((D_ + Bp) / 2))
    for sg in (1, -1):
        d3 = np.array((anc[0] * sg, -cae, anc[1] * sg))
        T = d3 / np.linalg.norm(d3)
        lm = np.array((lar[0], 0, lar[1]))
        up = np.cross(lm, T)
        up = up if up[1] > 0 else -up
        P0_, P1_ = A3(m0, yc), A3(m1, yc)
        q0, q1 = P0_ + d3 * vuelo, P1_ + d3 * vuelo
        Lf = float(np.linalg.norm(d3 * vuelo))
        nn = 6
        for k in range(nn):                                 # paños para que el lightmap y el gasto no salgan en una sola cara
            u0, u1 = Lr * k / nn, Lr * (k + 1) / nn
            K.quads(B, 'alb_teja', [[P0_ + lm * u0, P0_ + lm * u1, q0 + lm * u1, q0 + lm * u0]], [[(u0, 0), (u1, 0), (u1, Lf), (u0, Lf)]], up, (1, .92, .84, 1) if (k + (sg > 0)) % 2 else (.93, .86, .80, 1), 'lm')
        K.quads(B, 'alb_madera', [[P0_ - up * .055, P1_ - up * .055, q1 - up * .055, q0 - up * .055]], [[(0, 0), (0, Lr), (Lf, Lr), (Lf, 0)]], -up, (.75, .62, .5, 1), 'vc')
        K.quads(B, 'alb_cal', [[q0, q1, q1 - up * .055, q0 - up * .055]], None, T, cal)
        U_, orig = (lm, q0) if np.cross(lm, T) @ up < 0 else (-lm, q1)
        n = int(Lr / .235)
        K.hilera(B, orig + up * .012, U_, T, up, n, .42, r, celda, blanco=True, seg=4, paso=Lr / n, tinte=(1, .90, .80, 1))
        b.col_tris(B, [_v(P0_), _v(P1_), _v(q1), _v(q0)], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'tile')
        for e0, e1 in ((P0_, q0), (P1_, q1)):               # testeros
            K.media_cana(B, e1 + up * .015, e0 + up * .015, up, r, celda, .10, tinte=(1, .9, .8, 1), seg=3)
            h_ = -lm if e0 is P0_ else lm
            K.quads(B, 'alb_cal', [[e0, e1, e1 - up * .055, e0 - up * .055]], None, h_, cal)
        k = int(Lr / .62)
        for i in range(1, k):
            p = P0_ + lm * (Lr * i / k) - up * .055
            _viga(o, p + d3 * .02, p + d3 * (vuelo - .03), .075, .09, (.52, .41, .32, 1))
    K.media_cana(B, A3(m0, yc + .02), A3(m1, yc + .02), (0, 1.0, 0), r, celda, .115, tinte=(1, .9, .8, 1), seg=4)
    _viga(o, A3(m0, yc - .15) + np.array((lar[0], 0, lar[1])) * .2, A3(m1, yc - .15) - np.array((lar[0], 0, lar[1])) * .2, .15, .17, (.50, .39, .30, 1))
    for i in range(1, 5):                                  # tirantes con su pendolón
        p = m0 + (m1 - m0) * i / 5
        e = ancho / 2 - .2
        _viga(o, A3(p - anc * e, al - .02), A3(p + anc * e, al - .02), .15, .18, (.50, .39, .30, 1))
        x, z = p
        o.bloque('alb_madera', x, al - .03, z, .11, sube - .08, .11, math.atan2(-anc[1], anc[0]), (.50, .39, .30, 1), 'frlk')

    # -- las pilas: vaso corrido de cemento con losas de lavar estriadas a los dos lados
    ce = (D_ + Bp) / 2
    L2 = 4.4                                               # media longitud
    fp = b.geo.Frame((float(ce[0]), Y_LAV, float(ce[1])), (float(lar[0]), 0, float(lar[1])), (0, 1, 0), None)
    cem, mojado = (1, .97, .92, 1), (.62, .62, .52, 1)
    for sg in (1, -1):
        w = lambda k: sg * k  # noqa: E731,B023
        W3 = np.array(fp.W) * sg
        q = lambda *P: [fp.p(u, v, sg * t) for u, v, t in P]  # noqa: E731,B023
        K.quads(B, 'alb_cal', [q((-L2, -.05, .92), (L2, -.05, .92), (L2, .72, .92), (-L2, .72, .92))], [[(0, 0), (2 * L2, 0), (2 * L2, .77), (0, .77)]], W3, cal, 'lm')
        K.quads(B, 'alb_cemento', [q((-L2, .72, .955), (L2, .72, .955), (L2, .79, .955), (-L2, .79, .955)), q((-L2, .72, .92), (L2, .72, .92), (L2, .72, .955), (-L2, .72, .955)),
                                   q((-L2, .79, .955), (L2, .79, .955), (L2, .79, .86), (-L2, .79, .86))], None, [W3, (0, -1, 0), (0, 1, 0)], cem)
        n = 7
        for i in range(n):
            u0, u1 = -L2 + 2 * L2 * i / n, -L2 + 2 * L2 * (i + 1) / n
            K.quads(B, 'alb_cemento', [q((u0, .79, .86), (u0 + .07, .79, .86), (u0 + .07, .62, .47), (u0, .62, .47)), q((u1 - .07, .79, .86), (u1, .79, .86), (u1, .62, .47), (u1 - .07, .62, .47))], None, (0, 1, 0), cem)
            m, Q, H, C_ = 9, [], [], []
            for j in range(m):                              # estrías
                t0, t1 = j / m, (j + 1) / m
                tm = (t0 + t1) / 2
                e_ = lambda t, h: (.79 - .17 * t + h, .86 - .39 * t)  # noqa: E731
                (v0, w0), (vm, wm), (v1, w1) = e_(t0, -.012), e_(tm, .010), e_(t1, -.012)
                Q += [q((u0 + .07, v0, w0), (u1 - .07, v0, w0), (u1 - .07, vm, wm), (u0 + .07, vm, wm)), q((u0 + .07, vm, wm), (u1 - .07, vm, wm), (u1 - .07, v1, w1), (u0 + .07, v1, w1))]
                H += [(0, 1, 0), (0, 1, 0)]
                k = 1 - .5 * tm
                C_ += [(k, k * .99, k * .93, 1)] * 2
            K.quads(B, 'alb_cemento', Q, None, H, np.array(C_))
        K.quads(B, 'alb_cemento', [q((-L2, .62, .47), (L2, .62, .47), (L2, .10, .45), (-L2, .10, .45))], None, -W3, (.40, .42, .32, 1))
        del w
    K.quads(B, 'alb_cemento', [[fp.p(-L2, .10, -.45), fp.p(L2, .10, -.45), fp.p(L2, .10, .45), fp.p(-L2, .10, .45)]], None, (0, 1, 0), (.30, .33, .26, 1))
    for u, s in ((-L2, -1), (L2, 1)):
        for w0, w1 in ((-.92, -.45), (.45, .92)):
            K.quads(B, 'alb_cal', [[fp.p(u, -.05, w0), fp.p(u, -.05, w1), fp.p(u, .79, w1), fp.p(u, .79, w0)]], None, np.array(fp.U) * s, cal)
        o.caja('alb_cemento', fp, *((u - .12, u) if s > 0 else (u, u + .12)), -.05, .79, -.47, .47, cem, 'lrt')
    o.caja('alb_cemento', fp, -.07, .07, .1, .70, -.47, .47, mojado, 'lrt')
    K.quads(B, 'water', [[fp.p(a, .565, -.47), fp.p(c, .565, -.47), fp.p(c, .565, .47), fp.p(a, .565, .47)] for a, c in ((-L2 + .12, -.07), (.07, L2 - .12))], None, (0, 1, 0), (1, 1, 1, 1), 'nb')
    _tope(B, fp.p(0, .39, 0), (2 * L2, .8, 1.88), math.atan2(-fp.U[2], fp.U[0]), 'concrete')
    for w0 in (1, -1):
        p = fp.p(1.5 * w0, 0, 1.55 * w0)
        _cobertura(o, (p[0], p[2]), (fp.W[0] * w0, fp.W[2] * w0), .8, Y_LAV)
    # el agua entra por el hastial: canalillo de teja y chorro al vaso (el vaso empieza a 1,5 m del muro)
    s_ = 1 if fp.p(1, 0, 0)[2] > fp.p(0, 0, 0)[2] else -1
    u0 = s_ * (L2 + 1.35)
    o.caja('alb_cemento', fp, *sorted((u0, s_ * (L2 - .10))), .80, .84, -.10, .10, cem, 'flrtbk')
    for w0 in (-.10, .07):
        o.caja('alb_cemento', fp, *sorted((u0, s_ * (L2 - .10))), .84, .93, w0, w0 + .03, cem, 'flrtk')
    for u in (s_ * (L2 + .35), s_ * (L2 + 1.0)):
        o.caja('alb_ladrillo', fp, u - .07, u + .07, 0, .80, -.10, .10, (1, .95, .9, 1), 'flrk')
    K.quads(B, 'water', [[fp.p(u0, .895, -.07), fp.p(s_ * (L2 - .10), .885, -.07), fp.p(s_ * (L2 - .10), .885, .07), fp.p(u0, .895, .07)]], None, (0, 1, 0), (1, 1, 1, 1), 'nb')
    q = np.linspace(0, 1, 6)
    for w0 in (-.03, .0, .03):
        _chorro(o, [fp.p(s_ * (L2 - .10 - .16 * t), .885 - .33 * t * t, w0) for t in q], [.017 - .006 * t for t in q], 5)
    p = fp.p(0, .6, 0)
    ctx.sonido('amb.pilar', p[0], p[1], p[2], .5, 11)
    ctx.markers.append(dict(kind='lavadero', p=[round(c, 2) for c in p]))
    del fE, WE, fS, WS


def _juegos(o, f):
    """Tobogán, columpio y la barra del balancín, con la pintura comida por el sol (foto 052)."""
    B = o.B
    y = lambda x, z: float(f(np.array([x]), np.array([z]), False)[0])  # noqa: E731
    rojo, morado, verde, amar = (.42, .045, .035, 1), (.36, .33, .55, 1), (.05, .16, .09, 1), (.75, .50, .06, 1)
    # tobogán
    x, z, g = -51.6, -90.0, -1.05                            # mira al sureste, hacia la fuente
    y0 = y(x, z)
    fr = b.geo.Frame((x, y0, z), (math.cos(g), 0, -math.sin(g)), (0, 1, 0), (math.sin(g), 0, math.cos(g)))
    yaw = g
    o.barrotes('paint', [fr.p(u, -.2, w) for u in (-.42, .42) for w in (-.85, .05)], [2.75] * 4, .07, yaw, rojo)
    o.caja('plastic', fr, -.45, .45, 1.22, 1.30, -.90, .10, (.18, .18, .20, 1), 'flrktb')
    for u in (-.42, .42):
        for h in (1.62, 2.0):
            o.tubo('paint', [fr.p(u, h, -.85), fr.p(u, h, .05)], .018, 5, amar if h < 1.8 else rojo)
    o.caja('plastic', fr, -.55, .55, 2.45, 2.52, -1.0, .2, rojo, 'flrktb')
    for i in range(5):
        o.tubo('paint', [fr.p(-.36, .22 + .23 * i, -.95 - .11 * (4 - i)), fr.p(.36, .22 + .23 * i, -.95 - .11 * (4 - i))], .017, 5, rojo)
    for u in (-.38, .38):
        o.tubo('paint', [fr.p(u, 1.3, -.92), fr.p(u, 0, -1.50)], .022, 5, rojo)
    t = np.linspace(0, 1, 11)
    zz, hh = .08 + 2.55 * t, 1.30 - 1.12 * np.clip(t / .86, 0, 1) ** 1.12
    hh[-2:] = .18, .17
    for (w0, h0), (w1, h1) in zip(zip(zz, hh), zip(zz[1:], hh[1:])):
        n = (0, 1, 0)
        o.K.quads(B, 'plastic', [[fr.p(-.24, h0, w0), fr.p(.24, h0, w0), fr.p(.24, h1, w1), fr.p(-.24, h1, w1)]], None, n, morado)
        o.K.quads(B, 'plastic', [[fr.p(-.24, h0 - .04, w0), fr.p(.24, h0 - .04, w0), fr.p(.24, h1 - .04, w1), fr.p(-.24, h1 - .04, w1)]], None, (0, -1, 0), morado)
        for s in (-1, 1):
            for w_, d in ((.24, -s), (.28, s)):
                o.K.quads(B, 'plastic', [[fr.p(s * w_, h0 - .04, w0), fr.p(s * w_, h1 - .04, w1), fr.p(s * w_, h1 + .17, w1), fr.p(s * w_, h0 + .17, w0)]], None, np.array(fr.U) * d, morado)
            o.K.quads(B, 'plastic', [[fr.p(s * .24, h0 + .17, w0), fr.p(s * .28, h0 + .17, w0), fr.p(s * .28, h1 + .17, w1), fr.p(s * .24, h1 + .17, w1)]], None, (0, 1, 0), morado)
    _tope(B, fr.p(0, 1.2, -.40), (.95, 2.5, 1.0), yaw, 'metal')
    v = [fr.p(-.28, 1.35, .1), fr.p(.28, 1.35, .1), fr.p(.28, .2, 2.6), fr.p(-.28, .2, 2.6)]
    b.col_tris(B, v, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'plastic')
    # columpio
    x, z, g = -54.2, -87.6, .35
    y0 = y(x, z)
    fr = b.geo.Frame((x, y0, z), (math.cos(g), 0, -math.sin(g)), (0, 1, 0), (math.sin(g), 0, math.cos(g)))
    for u in (-1.55, 1.55):
        for w in (-.75, .75):
            o.tubo('paint', [fr.p(u, 2.15, 0), fr.p(u, -.1, w)], .026, 6, verde)
    o.tubo('paint', [fr.p(-1.65, 2.16, 0), fr.p(1.65, 2.16, 0)], .030, 6, rojo)
    for u, a in ((-.75, .05), (.75, -.12)):
        for s in (-.2, .2):
            o.tubo('steel', [fr.p(u + s, 2.14, 0), fr.p(u + s, .48, math.sin(a) * 1.66)], .006, 4, (.6, .6, .6, 1))
        o.caja('plastic', fr, u - .23, u + .23, .43, .47, math.sin(a) * 1.7 - .09, math.sin(a) * 1.7 + .09, (.05, .05, .05, 1), 'flrktb')
    for u in (-1.55, 1.55):
        p = fr.p(u, 1.0, 0)
        _tope(B, p, (.12, 2.2, .9), g, 'metal')
    # balancín suelto
    x, z = -47.0, -92.2
    y0 = y(x, z)
    o.tubo('paint', [(x - 1.5, y0 + .16, z + .6), (x + 1.5, y0 + .86, z - .6)], .04, 6, rojo)
    o.bloque('paint', x, y0 - .1, z, .16, .60, .16, .4, verde)


# ------------------------------------------------------------------------------------------------ carretera: puente, acera y pintura
WA, WB = (-9.6, -103.6), (7.6, -121.3)                    # frente oeste del puente
EA, EB = (13.84, -109.54), (-2.7, -94.3)                  # frente este


def _ycar(o, P):
    A = np.array([p[:2] for p in P], float)
    return np.asarray(o.D.altura_zona('carretera', A[:, 0], A[:, 1]), float)


def puente(o):
    """Arco rebajado de hormigón sobre la pista del barranco (foto 010), imposta corrida y pretiles de mampostería con albardilla blanca."""
    B, K, D = o.B, o.K, o.D
    a, ys, fl, yb = 4.7, -16.75, 2.45, -19.4
    fw, Lw = b.marco(WA, WB, 0.0)
    fe, Le = b.marco(EA, EB, 0.0)
    cw, ce, ww, we = Lw - 6.5, 9.26, .52, .06
    hor, osc = (.98, .94, .86, 1), (.62, .58, .52, 1)
    y0 = -12.92
    frentes = ((fw, Lw, cw, ww), (fe, Le, ce, we))
    for fr, L, c, w in frentes:
        f2 = fr.sub(0, 0, w)
        f2.u0 = fr.u0
        suelo = [(0, -16.2), (max(.5, c - a - 5), -17.6), (c - a - .5, yb), (min(L - .1, c + a + .5), yb), (L, -17.2 if L - c < 9 else -16.2)]
        b.muro(B, 'plaster', f2, L, suelo, y0, [b.arco(c - a, yb - .5, c + a, ys, fl, 16)], (.53, .53, .50, 1))
        # rosca del arco, un dedo por delante del tímpano
        t = [math.pi * i / 16 for i in range(17)]
        A = [f2.p(c + a * math.cos(q), ys + fl * math.sin(q), .05) for q in t]
        C = [f2.p(c + (a + .42) * math.cos(q), ys + (fl + .42) * math.sin(q), .05) for q in t]
        C0 = [f2.p(c + (a + .42) * math.cos(q), ys + (fl + .42) * math.sin(q), 0) for q in t]
        K.quads(B, 'alb_hormigon', [[p, q, r_, s] for p, q, r_, s in zip(A, A[1:], C[1:], C)], [[(i * .6, 0), (i * .6 + .6, 0), (i * .6 + .6, .42), (i * .6, .42)] for i in range(16)], fr.W, hor)
        K.quads(B, 'alb_hormigon', [[p, q, r_, s] for p, q, r_, s in zip(C, C[1:], C0[1:], C0)], None, (0, 1, 0), hor)
        # imposta
        o.caja('alb_hormigon', f2, .5, L - .5, y0 - .16, y0 + .04, 0, .11, hor, 'flrtb')
        r = b.azar('puente', L)
        for i in range(5):
            u = r.uniform(1.5, L - 1.5)
            if abs(u - c) > a * .5 or True:
                o.calca('churrete_gargola', f2, u, y0 - .75, .055 if abs(u - c) < a + .4 else .006, .8, 1.3)
        for u in (c - a - .9, c + a + .7):
            o.calca('humedad_a', f2, u, yb + 1.9, .006, 2.4, 1.4)
    # bóveda y estribos, de frente a frente
    pf = [(-a, yb), (-a, ys)] + [(-a * math.cos(math.pi * i / 16), ys + fl * math.sin(math.pi * i / 16)) for i in range(1, 16)] + [(a, ys), (a, yb)]
    PW = np.array([fw.p(cw + s, v, ww + .05) for s, v in pf])
    PE = np.array([fe.p(ce - s, v, we + .05) for s, v in pf])
    m = 6
    G = np.array([PW * (1 - k / m) + PE * k / m for k in range(m + 1)])
    M = (G[:, :1] + G[:, -1:]) / 2 + (0, 1.6, 0)
    s = np.concatenate(([0], np.cumsum([math.dist(p, q) for p, q in zip(pf, pf[1:])])))
    Q, H, T, N, C = [], [], [], [], []
    lar = float(np.linalg.norm(PW[0] - PE[0]))
    for k in range(m):
        for i in range(len(pf) - 1):
            Q.append([G[k, i], G[k, i + 1], G[k + 1, i + 1], G[k + 1, i]])
            H.append(M[k, 0] - (G[k, i] + G[k, i + 1]) / 2)
            u0, u1 = lar * k / m, lar * (k + 1) / m
            T.append([(u0, s[i]), (u0, s[i + 1]), (u1, s[i + 1]), (u1, s[i])])
            C.append(osc if 0 < i < len(pf) - 2 else hor)
    K.quads(B, 'alb_hormigon', Q, T, H, np.array(C) * (.9, .9, .9, 1), 'vc')
    v = [_v(p) for g in (PW, PE) for p in g]
    n = len(pf)
    b.col_tris(B, v, [t for i in range(n - 1) for t in ((i, i + 1, n + i + 1), (i, n + i + 1, n + i), (n + i + 1, i + 1, i), (n + i, n + i + 1, i))], 'concrete')
    # piso de la pista por debajo
    ns, nt = 9, 8
    pts, uv = [], []
    for j in range(nt):
        t = j / (nt - 1)
        for i in range(ns):
            q = -a - .05 + (2 * a + .1) * i / (ns - 1)
            p, e = np.array(fw.p(cw + q, 0, ww + .3)), np.array(fe.p(ce - q, 0, we + .3))
            yw = min(float(D.altura_zona('barranco.2', p[0], p[2])), -17.4)
            ye = min(float(D.altura_zona('campo_04004A00300540', e[0], e[2])), -17.2)
            x = p * (1 - t) + e * t
            pts.append((float(x[0]), yw * (1 - t) + ye * t + .03 * math.sin(q * 2.3 + t * 5), float(x[2])))
            uv.append((float(x[0]), float(x[2])))
    T = [q for j in range(nt - 1) for i in range(ns - 1) for q in ((j * ns + i, j * ns + i + 1, (j + 1) * ns + i + 1), (j * ns + i, (j + 1) * ns + i + 1, (j + 1) * ns + i))]
    b.malla(B, 'alb_tierra', pts, _arriba(pts, T), uv, (1, .97, .92, 1), 'lm', True)
    # tablero: lo que queda entre el asfalto (o la acera) y el frente, y los pretiles con sus machones
    for (fr, L, c, w), zona in zip(frentes, ('carretera', 'acera_roja')):
        nu = 14
        uu = np.linspace(0, L, nu)
        dentro = [fr.p(u, 0, -.55) for u in uu]
        yy = _ycar(o, [(p[0], p[2]) for p in dentro]) if zona == 'carretera' else np.array([float(D.altura_zona('acera_roja', p[0], p[2])) for p in dentro])
        ej = [(fr.p(u, 0, 0)[0], fr.p(u, 0, 0)[2]) for u in uu]
        fu = [fr.p(u, y - .012, w) for u, y in zip(uu, yy)]
        de = [fr.p(u, y - .012, -.32) for u, y in zip(uu, yy)]
        K.quads(B, 'alb_cemento', [[p, q, r_, s_] for p, q, r_, s_ in zip(fu, fu[1:], de[1:], de)], None, (0, 1, 0), (.95, .9, .83, 1))
        b.col_tris(B, [_v(p) for p in fu + de], [t for i in range(nu - 1) for t in ((i, i + 1, nu + i + 1), (i, nu + i + 1, nu + i), (nu + i + 1, i + 1, i), (nu + i, nu + i + 1, i))], 'concrete')
        if _nor(ej[0], ej[1])[0] * fr.W[0] + _nor(ej[0], ej[1])[1] * fr.W[2] < 0:
            ej, yy = ej[::-1], yy[::-1]
        for i0, i1 in ((0, nu // 2), (nu // 2, nu - 1)):
            e2, y2 = ej[i0:i1 + 1], yy[i0:i1 + 1]
            o.muro(e2, y2 - .05, y2, y2 + .86, w + .02, w - .40, 'alb_esquisto', (1, .95, .84, 1), ('alb_cal', CAL, .11, .04), romo=True, testas=(False, False))
        for i in (0, nu // 2, nu - 1):
            p = np.array(ej[i]) + np.array((fr.W[0], fr.W[2])) * (w - .19)
            yaw = math.atan2(fr.W[0], fr.W[2])
            # remates blancos de punta redonda, a la altura del pretil (foto L2-004)
            o.bloque('alb_cal', p[0], yy[i] - .3, p[1], .60, 1.08, .52, yaw, CAL, 'frlk')
            f = b.geo.Frame((p[0], yy[i] + .78, p[1]), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
            t = [math.pi * k / 8 for k in range(9)]
            Q = [[f.p(.30 * math.cos(t0), .16 * math.sin(t0), .26), f.p(.30 * math.cos(t1), .16 * math.sin(t1), .26), f.p(.30 * math.cos(t1), .16 * math.sin(t1), -.26), f.p(.30 * math.cos(t0), .16 * math.sin(t0), -.26)]
                 for t0, t1 in zip(t, t[1:])]
            K.quads(B, 'alb_cal', Q, None, [np.array(f.U) * math.cos((t0 + t1) / 2) + (0, math.sin((t0 + t1) / 2), 0) for t0, t1 in zip(t, t[1:])], CAL)
            for w_ in (.26, -.26):
                b.malla(B, 'alb_cal', [_v(f.p(.30 * math.cos(k), .16 * math.sin(k), w_)) for k in t], [tuple(range(9))[::1 if w_ > 0 else -1]], [(math.cos(k) * .3, math.sin(k) * .16) for k in t], CAL, 'vc')
            _tope(B, (p[0], yy[i] + .40, p[1]), (.60, 1.1, .52), yaw, 'plaster')
        for i in (3, nu - 4):
            p = np.array(ej[i]) - np.array((fr.W[0], fr.W[2])) * (.72 - w)
            o.ctx.cobertura(p[0], p[1], -fr.W[0], -fr.W[2], .9)
    # la acera sigue hacia la fuente sobre su contención de mampostería
    ej = _por([EB, (-7.4, -90.25), (-12.0, -86.3)], 1.6)
    A = np.array(ej)
    n = np.array([_nor(p, q) for p, q in zip(ej, ej[1:])] + [_nor(ej[-2], ej[-1])])
    ac = np.array(D.altura_zona('acera_roja', A[:, 0], A[:, 1]))
    fo = np.minimum(np.array([o.y(*(p + k * .6)) for p, k in zip(A, n)]), ac)
    fo[0] = min(fo[0], -15.5)
    o.muro(ej, fo, ac, ac + np.interp(_largo(ej), (0, _largo(ej)[-1]), (.86, .50)), .06, -.32, 'alb_esquisto', (1, .95, .84, 1), ('alb_cal', CAL, .10, .04), romo=True, testas=(False, True))


def acera_puente(o):
    """Ensanche de la calzada y acera roja al norte del puente, con el murete blanco que sujeta el talud."""
    B, D = o.B, o.D
    anillo, dentro, asf, fuera = _acera_puente(D)
    L = _largo(dentro)
    A = np.array(dentro)
    ya = _ycar(o, dentro)

    def y(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        s, _ = o.Te.proyecta(A, np.array(L), x.ravel(), z.ravel())
        return np.interp(s, L, ya).reshape(x.shape)
    sub = lambda P: _por(P, 1.6)  # noqa: E731
    filo = [p for a, c in zip(dentro, dentro[1:]) for p in o.Te.parte_arista(a, c)] + [dentro[-1]]
    r1 = filo + sub(asf)[::-1][:-1]
    r2 = sub(asf) + sub(fuera)[::-1]
    r1, r2 = (r if b.area(r) > 0 else r[::-1] for r in (r1, r2))
    b.tapa(B, 'asphalt', [r1], lambda x, z: y(x, z), (.80, .95, 1.0, 1), 'lm')
    b.tapa(B, 'alb_adoquin_rojo', [r2], lambda x, z: y(x, z) + .13, (.96, .80, .70, 1), 'lm', giro=1.1)
    e = sub(asf)
    ey = y(*np.array(e).T)
    s = 1 if np.dot(_nor(e[2], e[3]), np.array(fuera[2]) - np.array(e[3])) > 0 else -1
    P, Q = b.desplaza(e, -.10 * s), e                      # bordillo por la parte del asfalto
    _faja(B, 'curb', _alza(P, ey - .1), _alza(P, ey + .13), -s, (1, .98, .95, 1), 'vc')
    o.K.quads(B, 'curb', [[p, q, r_, t] for p, q, r_, t in zip(_alza(P, ey + .13), _alza(P, ey + .13)[1:], _alza(Q, ey + .135)[1:], _alza(Q, ey + .135))], None, (0, 1, 0), (1, .98, .95, 1))
    # murete del talud
    f0, f1 = np.array(fuera[0]), np.array(fuera[1])
    f = [tuple(f0 + (f1 - f0) * .32 / np.hypot(*(f1 - f0)))] + sub(fuera)[1:]
    n = np.array([_nor(p, q) for p, q in zip(f, f[1:])] + [_nor(f[-2], f[-1])])
    if np.dot(n[2], np.array(e[4]) - np.array(f[2])) < 0:
        f, n = f[::-1], -n[::-1]
    fy = y(*np.array(f).T) + .13
    at = np.array([o.y(*(np.array(p) - k * .75)) for p, k in zip(f, n)])
    o.muro(f, fy, at, np.clip(at + .12, fy + .45, fy + 1.25), .0, -.28, 'alb_cal_vieja', (1, .98, .95, 1), ('alb_cal', CAL, .08, .03), romo=True)
    o.y_ap = y


def _linea(o, eje, ancho, y=None, alza=.007, corta=None, trazo=None, tono=1.0, paso=.5):
    """Raya de pintura a lo largo de un eje, con la misma calca gastada que los cebreados (terreno_piezas.raya). corta: anillos donde no se
    pinta; trazo: (raya, hueco)."""
    y = y or (lambda x, z: _ycar(o, np.stack([x, z], 1)))
    A = np.array([p[:2] for p in eje], float)
    L = _largo(eje)
    if not trazo and len(A) > 3:                                   # la mano de la máquina no hace quiebros: el eje se remuestrea y se alisa
        q = np.linspace(0, L[-1], max(4, int(L[-1] / .4) + 1))
        X = np.stack([np.interp(q, L, A[:, k]) for k in (0, 1)], 1)
        cerrada = math.dist(A[0], A[-1]) < .05
        g = np.exp(-.5 * (np.arange(-7, 8) / 3.0) ** 2)
        g /= g.sum()
        if not cerrada:
            A = np.stack([np.convolve(np.pad(X[:, k], 7, mode='reflect', reflect_type='odd'), g, 'valid') for k in (0, 1)], 1)
        L = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(A, axis=0).T))))
    en = lambda q: np.stack([np.interp(q, L, A[:, k]) for k in (0, 1)], -1)  # noqa: E731
    tr = [(a, a + trazo[0]) for a in np.arange(0, L[-1] - trazo[0], sum(trazo))] if trazo else [(0.0, L[-1])]
    r = b.azar('linea', round(eje[0][0], 1), round(eje[0][1], 1))
    for a, c in tr:
        q = np.linspace(a, c, max(2, int((c - a) / paso + .5) + 1))
        P = en(q)
        d = en(np.minimum(q + .3, L[-1])) - en(np.maximum(q - .3, 0))
        if not trazo and math.dist(P[0], P[-1]) < .05:             # aro cerrado: la normal del cierre es la misma por los dos lados
            d[0] = d[-1] = (d[1] + d[-2]) / 2
        d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        H = np.stack([d[:, 1], -d[:, 0]], 1) * ancho / 2
        m = (P[1:] + P[:-1]) / 2
        ok = np.array([not (corta and any(b.dentro_anillos([k_], *t) for k_ in corta)) for t in m])
        Y = np.stack([np.asarray(y(M[:, 0], M[:, 1]), float) for M in (P + H, P - H)])
        o.pz.raya(o.B, P + H, P - H, Y, (round(a, 2), round(eje[0][0], 2), round(eje[0][1], 2)), r.uniform(.86, 1.0) * tono, alza=alza, ok=ok)


def pintura(o):
    """Bordes y eje continuos, aro de la glorieta y ceda el paso (los cebreados y el paso de peatones los pinta terreno.py)."""
    D = o.D
    caja = o.Te.LEJOS
    paso = [q['anillo'] for q in D.marcas_viales() if q['tipo'] == 'paso_cebra']
    s2 = lambda P: _por(_suave(P, 2), 1.0)  # noqa: E731
    _, _, asf, _ = _acera_puente(D)
    oeste = s2([(-66.5, -57.0), (-61.8, -58.9), (-53.5, -63.6), (-45.6, -68.0), (-42.2, -71.7), (-35.7, -78.0), (-30.3, -83.2), (-24.7, -88.7), (-18.3, -95.3), (-9.3, -103.7), (-4.41, -109.57), (7.6, -121.3), (11.8, -133.0), (13.5, -140.1)])
    este = s2([(-31.3, -70.7), (-25.3, -78.3), (-20.0, -82.7), (-11.3, -90.3), (-2.7, -97.7), (6.7, -107.7), (10.23, -111.04), *asf[2:]])
    muro = s2([(-33.1, -68.16), (-41.43, -60.44), (-45.1, -54.4), (-51.2, -48.9), (-54.3, -44.4), (-55.6, -41.6), (-56.3, -40.4)])
    ya = lambda x, z: np.where(b.dentro_anillos(D.zona('carretera').anillos, x, z), _ycar(o, np.stack([x, z], 1)), o.y_ap(x, z))  # noqa: E731
    _linea(o, b.desplaza(oeste, -.42), .13, ya, corta=paso)
    _linea(o, b.desplaza(este, .42), .13, ya, corta=paso + [[(8.6, -109.3), (11.6, -109.3), (12.6, -113.4), (8.6, -113.4)]])    # sin pisar la junta con el ensanche
    _linea(o, b.desplaza(muro, .55 if D.dentro_poligono(D.zona('carretera').anillos, *(np.array(muro[6]) + np.array(_nor(muro[6], muro[7])) * .6)) else -.55), .13, corta=paso)
    # eje: a media distancia de las dos rayas, desde pasado el paso de peatones
    O, E = np.array(b.desplaza(oeste, -.42)), np.array(b.desplaza(este, .42))
    eje = [tuple((p + E[np.argmin(np.hypot(*(E - p).T))]) / 2) for p in O if p[1] < -79.5]
    eje = _suave(eje[::4], 2)
    _linea(o, eje, .11, ya)
    _linea(o, [(-41.2, -66.6), (-36.4, -71.2), (-33.4, -74.2), eje[0]], .11, corta=paso, trazo=(1.5, 1.2))
    so_o = s2([(-80.1, -27.2), (-84.0, -21.7), (-91.9, -10.2), (-102.5, 5.0), (-111.7, 24.2), (-124.0, 47.0)])
    so_e = s2([(-75.25, -22.88), (-79.45, -17.27), (-83.48, -11.21), (-89.53, -1.72), (-96.2, 8.45), (-105.0, 23.3), (-112.96, 38.02), (-119.0, 49.0)])
    lado = lambda P, d: b.desplaza(P, d if b.dentro_anillos(D.zona('carretera').anillos, *(np.array(P[9]) + np.array(_nor(P[9], P[10])) * .6)) else -d)  # noqa: E731
    _linea(o, lado(so_o, .35), .13)
    _linea(o, lado(so_e, .42), .13)
    O, E = np.array(so_o), np.array(so_e)
    eje = [tuple((p + E[np.argmin(np.hypot(*(E - p).T))]) / 2) for p in O]
    _linea(o, _suave(eje[::4], 1), .11)
    # aro de la glorieta y líneas de ceda
    c, an = GLORIETA, np.linspace(0, 2 * math.pi, 97)
    _linea(o, [(c[0] + 5.50 * math.cos(a), c[1] + 5.50 * math.sin(a)) for a in an], .15, tono=.85, paso=.36)
    for p, q in (((-59.2, -39.6), (-62.3, -36.9)), ((-57.8, -47.0), (-55.2, -42.6)), ((-74.2, -37.6), (-79.0, -35.6)), ((-63.6, -54.6), (-66.0, -56.6))):
        _linea(o, [p, q], .34, trazo=(.55, .38))
    r = b.azar('asfalto')
    for x, z, n in ((-71.0, -37.8, 'aceite_a'), (-58.0, -65.0, 'aceite_a'), (-54.6, -66.0, 'aceite_b'), (-75.0, -41.0, 'grieta_a'), (-49.0, -60.6, 'aceite_b'), (-66.5, -51.5, 'aceite_b')):
        g = r.uniform(0, 6)
        o.calca_suelo(n, x, z, g, alza=.008)
    firme(o, ya)


def firme(o, ya):
    """El asfalto usado: grietas selladas con betún, zanjas reasfaltadas y remiendos con su junta, y la tierra del arcén comiéndose el borde
    (fotos 013, 040 y 055). Todo en el mismo `asphalt` de la calzada, en tiras a ras."""
    D, B, Te = o.D, o.B, o.Te
    asf = [z for z in D.zonas_suelo() if z.tipo == 'asfalto' and z.id in ('carretera', 'huerta')]
    pinta = [q['anillo'] for q in D.marcas_viales()]
    r = b.azar('firme')
    en_asf = lambda x, z: any(b.dentro_anillos(q.anillos, x, z) for q in asf)  # noqa: E731

    def cinta(P, w, tono, alza, u=0.0, mat='asphalt'):
        """tira de ancho w (número o lista) por el eje P"""
        P = np.array(P, float)
        t = np.gradient(P, axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        n = np.stack([t[:, 1], -t[:, 0]], 1) * (np.asarray(w, float) * np.ones(len(P)))[:, None] / 2
        X = np.concatenate([P + n, P - n])
        Y = np.asarray(ya(X[:, 0], X[:, 1]), float) + alza
        m = len(P)
        T = [t_ for i in range(m - 1) for t_ in ((i, i + 1, m + i + 1), (i, m + i + 1, m + i))]
        A = np.stack([X[:, 0], Y, X[:, 1]], 1)
        if np.cross(A[T[0][1]] - A[T[0][0]], A[T[0][2]] - A[T[0][0]])[1] < 0:
            T = [k[::-1] for k in T]
        Te.emite(B, mat, 'vc', A, T, X + u, np.tile(np.array(tono, float), (len(A), 1)), np.tile((0, 1.0, 0), (len(A), 1)))
    # zanjas: tira larga de aglomerado más negro, con el betún rebosando por las dos juntas
    betun = (.20, .24, .30)
    ejes = {'carretera': None, 'huerta': None}
    for t in ('carretera', 'huerta', 'carretera_so'):
        T_ = o.S.tramos.get(t)
        if T_ is not None:
            ejes[t] = np.array(T_.eje)[:, :2]
    zanjas = [('carretera', 14, 62, 1.35, .62), ('carretera', 74, 96, -1.7, .55), ('huerta', 20, 58, -.9, .60), ('carretera_so', 20, 60, 1.1, .7)]
    for tid, s0, s1, d, w in zanjas:
        E = ejes.get(tid)
        if E is None:
            continue
        L = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(E, axis=0).T))))
        s = np.arange(s0, min(s1, L[-1] - 2), .9)
        if len(s) < 4:
            continue
        P = np.stack([np.interp(s, L, E[:, k]) for k in (0, 1)], 1)
        k = np.ones(7) / 7
        P = np.stack([np.convolve(np.pad(P[:, j], 3, mode='reflect', reflect_type='odd'), k, 'valid') for j in (0, 1)], 1)
        P = np.array(b.desplaza([tuple(p) for p in P], d))
        i = 0
        while i < len(P):                            # tramos enteros sobre el asfalto
            j = i
            while j < len(P) and en_asf(*P[j]) and en_asf(P[j][0] + .5, P[j][1]) and en_asf(P[j][0] - .5, P[j][1]):
                j += 1
            if j - i > 4:
                Q = P[i:j]
                cinta(Q, w, (.46, .56, .66), .0035, 1.3)
                for lado in (1, -1):
                    cinta(b.desplaza([tuple(p) for p in Q], lado * w / 2), [.035 + .03 * r.random() for _ in Q], betun, .005)
            i = j + 1
    # remiendos rectangulares, casi siempre alineados con la calle
    for x, z, a, c, g, tono in ((-52.3, -52.9, 2.6, 1.7, .92, .66), (-29.3, -78.6, 1.9, 1.2, .82, .72), (-19.6, -87.3, 3.1, 1.5, .84, .60), (-4.6, -103.0, 2.2, 1.6, .80, .82), (-66.8, -46.0, 2.4, 2.0, .3, .70),
                               (-73.5, -26.5, 1.8, 1.3, .95, .64), (-88.0, -12.0, 2.8, 1.4, .98, .74), (-39.0, -70.0, 1.4, 1.1, .8, .58)):
        u, v = np.array((math.sin(g), -math.cos(g))), np.array((math.cos(g), math.sin(g)))
        q = [np.array((x, z)) + u * (i * a / 2) + v * (j * c / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if not all(en_asf(*p) for p in q):
            continue
        m = np.array((x, z))
        cinta([m - u * a / 2, m, m + u * a / 2], c, (tono * .70, tono * .82, tono * .94), .004, 2.1)
        for p, k in zip(q, q[1:] + q[:1]):
            n = max(2, int(math.dist(p, k) / .5) + 1)
            cinta([p + (k - p) * i / (n - 1) for i in range(n)], [.03 + .03 * r.random() for _ in range(n)], betun, .0055)
    # grietas selladas: cordones negros que serpentean, sobre todo a lo largo de las rodadas y de lado a lado
    for tid, cuantas in (('carretera', 26), ('huerta', 9), ('carretera_so', 12), ('glorieta', 8)):
        T_ = o.S.tramos.get(tid)
        if T_ is None:
            continue
        E = np.array(T_.eje)[:, :2]
        L = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(E, axis=0).T))))
        for _ in range(cuantas):
            s = r.uniform(3, L[-1] - 3)
            p = np.array([np.interp(s, L, E[:, k]) for k in (0, 1)])
            t = np.array([np.interp(s + 1, L, E[:, k]) for k in (0, 1)]) - np.array([np.interp(s - 1, L, E[:, k]) for k in (0, 1)])
            t /= max(1e-9, np.hypot(*t))
            p = p + np.array((t[1], -t[0])) * r.uniform(-3.2, 3.2)
            g = math.atan2(t[1], t[0]) + (r.uniform(-.25, .25) if r.random() < .55 else math.pi / 2 + r.uniform(-.35, .35))
            Q, giro = [p], 0.0
            for _k in range(r.randint(5, 14)):
                giro = giro * .55 + r.uniform(-.55, .55)
                Q.append(Q[-1] + np.array((math.cos(g + giro), math.sin(g + giro))) * r.uniform(.28, .5))
            while Q and not (en_asf(*Q[-1]) and not any(b.dentro_anillos([k], *Q[-1]) for k in pinta)):
                Q.pop()
            if len(Q) < 4 or not all(en_asf(*q) for q in Q) or any(b.dentro_anillos([k], *q) for q in Q for k in pinta):
                continue
            w = [r.uniform(.035, .075) for _ in Q]
            w[0] = w[-1] = .012
            cinta(Q, w, betun, .0045)
    # arcén: tierra y grava que se come el canto del asfalto
    oe = _por(_suave([(-66.5, -57.0), (-61.8, -58.9), (-53.5, -63.6), (-45.6, -68.0), (-42.2, -71.7), (-35.7, -78.0), (-30.3, -83.2), (-24.7, -88.7), (-18.3, -95.3), (-9.3, -103.7)], 2), 1.0)
    es = _por(_suave([(-31.3, -70.7), (-25.3, -78.3), (-20.0, -82.7), (-11.3, -90.3), (-2.7, -97.7), (6.7, -107.7)], 2), 1.0)
    so_o = _por(_suave([(-80.1, -27.2), (-84.0, -21.7), (-91.9, -10.2), (-102.5, 5.0), (-111.7, 24.2)], 2), 1.0)
    so_e = _por(_suave([(-75.25, -22.88), (-79.45, -17.27), (-83.48, -11.21), (-89.53, -1.72), (-96.2, 8.45), (-105.0, 23.3)], 2), 1.0)
    mu = _por(_suave([(-33.1, -68.16), (-41.43, -60.44), (-45.1, -54.4), (-51.2, -48.9), (-54.3, -44.4), (-55.9, -40.9)], 2), 1.0)
    hu = _por(_suave([(-65.2, -24.0), (-67.3, -19.4), (-69.5, -13.0), (-71.5, -5.0)], 1), 1.0)
    for i, (E, an, al) in enumerate(((oe, .75, (.45, 1.0)), (es, .45, (.3, .8)), (so_o, .9, (.5, 1.0)), (so_e, 1.0, (.6, 1.0)), (mu, .60, (.45, .95)))):
        k = len(E) // 2
        n = np.array(_nor(E[k], E[k + 1]))
        lado = 1 if en_asf(*(np.array(E[k]) + n * .8)) else -1
        o.pz.tira_calca(o.S, ('tierra_rincon', 'tierra_rincon_b'), b.desplaza(E, -.03 * lado), ya, lado, an, f'arcén {i}', al, (.92, .84, .72), .010, .86, 1.25)
    del hu


def bionda(o, eje, cerca, y=None, lado=1):
    """Guardarraíl galvanizado de doble onda con sus postes cada 4 m y las puntas hincadas en el suelo. lado: por dónde se ve la onda."""
    B, K = o.B, o.K
    ej = _por(eje, 2.0)
    A = np.array(ej)
    g = np.asarray(y(A[:, 0], A[:, 1]) if y else [o.y(*p) for p in ej], float)
    for _ in range(3):
        g[1:-1] = g[1:-1] * .4 + (g[:-2] + g[2:]) * .3
    L = np.array(_largo(ej))
    h = np.full(len(ej), .44)
    if 0 in cerca:
        h = np.minimum(h, -.32 + .76 * np.clip(L / 3.5, 0, 1))
    if 1 in cerca:
        h = np.minimum(h, -.32 + .76 * np.clip((L[-1] - L) / 3.5, 0, 1))
    pf = [(0, 0), (.055, .035), (.055, .085), (.0, .135), (.0, .175), (.055, .225), (.055, .275), (0, .31)]
    for lad in (1, -1):
        Q, H = [], []
        for (d0, z0), (d1, z1) in zip(pf, pf[1:]):
            P0_, P1_ = b.desplaza(ej, lado * (d0 + (.0 if lad > 0 else -.006))), b.desplaza(ej, lado * (d1 + (.0 if lad > 0 else -.006)))
            a, c = _alza(P0_, g + h + z0), _alza(P1_, g + h + z1)
            for i in range(len(ej) - 1):
                n = np.array(_nor(ej[i], ej[i + 1])) * lado * lad
                Q.append([a[i], a[i + 1], c[i + 1], c[i]])
                H.append((n[0] * .3, 0, n[1] * .3))
        H = [np.array(k) + 0 for k in H]
        K.quads(B, 'steel', Q, None, H, (.62, .63, .64, 1))
    s = np.arange(2.0, L[-1] - 1, 4.0)
    for k in s:
        p, t = _a_lo_largo(ej, k)
        n = (t[1] * lado, -t[0] * lado)
        y0 = float(np.interp(k, L, g))
        yaw = math.atan2(-t[1], t[0])
        o.bloque('steel', p[0] - n[0] * .10, y0 - .2, p[1] - n[1] * .10, .10, .90 + float(np.interp(k, L, h)) - .44, .05, yaw, (.54, .55, .56, 1))
        o.bloque('steel', p[0] - n[0] * .045, y0 + float(np.interp(k, L, h)) + .08, p[1] - n[1] * .045, .10, .15, .08, yaw, (.54, .55, .56, 1), 'frlktb')
    for i in range(len(ej) - 1):
        P0_, P1_ = (np.array((ej[k][0], g[k], ej[k][1], h[k] + .31)) for k in (i, i + 1))
        n = 1 if min(P0_[3], P1_[3]) > .62 else 5            # en la punta que se hunde: o se pasa por encima o para del todo, sin medias tintas
        for k in range(n):
            u, w = (P0_ + (P1_ - P0_) * j / n for j in (k, k + 1))
            if (u[3] + w[3]) / 2 < .22:
                continue
            v = [(u[0], u[1], u[2]), (w[0], w[1], w[2]), (w[0], w[1] + max(.62, w[3]), w[2]), (u[0], u[1] + max(.62, u[3]), u[2])]
            b.col_tris(B, [_v(p) for p in v], [(0, 1, 2), (0, 2, 3)], 'metal')


def senal(o, x, z, yaw, placas, alto=2.45, y=None):
    """Poste galvanizado con sus placas; yaw 0 = mira al sur. placas: [(nombre, cota del centro)]."""
    import signs_albanchez as R
    y0 = o.y(x, z) if y is None else y
    B = o.B
    B.cylinder('steel', (x, y0 - .3, z), .030, alto + .3, seg=8, color=(.60, .61, .62, 1), mode='vc', caps=(False, True))
    fr = b.geo.Frame((x, y0, z), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
    for nombre, v in placas:
        P, T = R.contorno('senal_' + nombre, 20)
        e = .045
        f_ = [_v(fr.p(p[0], v + p[1], e)) for p in P]
        d_ = [_v(fr.p(p[0], v + p[1], e - .018)) for p in P]
        n = len(P)
        b.malla(B, 'alb_rotulos', f_, [tuple(range(n))], T, b.BLANCO, 'vc')
        u0, v0, u1, v1 = R.rect_uv('dorso')
        m = max(abs(c) for p in P for c in p)
        b.malla(B, 'alb_rotulos', d_, [tuple(range(n))[::-1]], [(u0 + (u1 - u0) * (.5 + p[0] / m * .48), v0 + (v1 - v0) * (.5 + p[1] / m * .48)) for p in P], b.BLANCO, 'vc')
        o.K.quads(B, 'steel', [[f_[i], f_[(i + 1) % n], d_[(i + 1) % n], d_[i]] for i in range(n)], None, [np.array(fr.U) * (P[i][0] + P[(i + 1) % n][0]) + np.array((0, P[i][1] + P[(i + 1) % n][1], 0)) for i in range(n)], (.7, .7, .7, 1))
        for h in (-.14, .14):
            o.caja('steel', fr, -.05, .05, v + h - .015, v + h + .015, -.035, e - .018, (.7, .7, .7, 1), 'flrtbk')
    B.collider_box((x - .05, y0, z - .05), (x + .05, y0 + alto, z + .05), 'metal')


def viario(o):
    """Guardarraíles, señales, cartel de la glorieta, contenedores, marquesina y farolas."""
    B, D, ctx = o.B, o.D, o.ctx
    ya = lambda x, z: np.array([float(D.altura(*p)) for p in zip(x, z)])  # noqa: E731
    # entre la calzada y la acera del puente
    e = _suave([(-5.4, -95.45), (-2.7, -97.75), (2.0, -102.75), (6.7, -107.72), (10.37, -110.86), (11.42, -111.88), (12.92, -113.6), (14.1, -115.4), (14.95, -117.2)], 1)
    n = _nor(e[2], e[3])
    bionda(o, e, (0, 1), lambda x, z: np.where((x > 9.5) & (z < -110.4), o.y_ap(x, z), ya(x, z)), 1 if n[0] < 0 else -1)
    # la curva del suroeste (foto 055): por dentro, junto a la calle de la Huerta, y por fuera
    d = _por([(-78.4, -15.2), (-81.6, -12.4), (-84.35, -10.65), (-88.4, -4.25), (-92.5, 1.97), (-97.0, 8.9)], 2.0)
    bionda(o, d, (0,), None, 1 if _nor(d[4], d[5])[0] < 0 else -1)
    d = _por(_suave([(-81.9, -36.5), (-83.55, -29.3), (-89.0, -20.2), (-94.75, -11.2), (-101.0, -1.0)], 1), 2.0)
    bionda(o, d, (0,), None, 1 if _nor(d[2], d[3])[0] > 0 else -1)
    # borde noroeste de la glorieta: guardarraíl y, hacia los contenedores, valla negra sobre un bordillo
    d = _suave([(-79.9, -42.3), (-79.3, -45.6), (-76.0, -51.0), (-71.9, -55.05), (-69.4, -56.0)], 1)
    bionda(o, d, (0,), None, 1 if np.dot(_nor(d[3], d[4]), np.array(GLORIETA) - np.array(d[3])) > 0 else -1)
    o.hechos |= {m.id for m in D.muros() if m.id.startswith(('pretil_campo_04004A00109010_carretera', 'pretil_campo_04004A00100435_apartadero', 'pretil_libre.7_carretera', 'contencion_libre_carretera', 'contencion_campo_04004A00300540_acera_roja',
                                                                                                        'contencion_barranco.2_carretera', 'contencion_libre.3_acera_roja', 'contencion_barranco_acera_roja', 'tapia_patio_2774602WG7227S_acera_roja', 'contencion_campo_04004A00300540.2_acera_roja', 'tapia_carretera_patio_2774602'))}
    d = _por([(-69.0, -56.4), (-68.55, -60.05), (-57.0, -67.65), (-48.0, -72.65), (-44.1, -73.75)], 2.0)
    A = np.array(d)
    y = np.array([o.y(*(p + (np.array((-58, -61)) - p) * .02)) for p in A])
    n = 1 if np.dot(_nor(d[4], d[5]), (-.5, -.86)) > 0 else -1
    dd = d if n > 0 else d[::-1]
    yy = y if n > 0 else y[::-1]
    o.muro(dd, yy - .9, yy, yy + .16, .14, -.10, 'concrete', (1, 1, 1, 1), None)
    o.baranda(_alza(dd, yy + .16), alto=.95, sep=.13, postes=2.4)
    # contenedores y coches del apartadero (foto 013)
    g = math.atan2(.55, .835)
    for i, (pid, x, z) in enumerate((('bin_container_blue', -67.0, -59.75), ('bin_container_yellow', -65.45, -60.75), ('bin_container_green', -63.9, -61.75))):
        ctx.prop(pid, x, z, g + (.05, -.03, .02)[i], apoyo=(1.0, 1.0))
    for pid, x, z, a in (('car_hatch_01', -59.9, -62.6, g + .1), ('car_sedan_01', -56.8, -64.5, g - .02 + math.pi)):
        if pid not in ctx.kit:
            pid = 'car_hatch_01'
        ctx.prop(pid, x, z, a, apoyo=(2.5, 1.45))
    _marquesina(o, -51.4, -69.35, math.atan2(.5, .866))
    # señales
    cx, cz = GLORIETA
    U, W = (.788, .616), (-.616, .788)
    p_ = lambda u, w: (cx + U[0] * u + W[0] * w, cz + U[1] * u + W[1] * w)  # noqa: E731
    yg = o.y(cx, cz - 6.5) + .12
    vista = math.atan2(W[0], W[1])
    senal(o, *p_(-3.75, .75), vista + .10, [('glorieta', 2.05)], 2.32, yg)
    senal(o, *p_(2.35, 2.15), vista - .12, [('glorieta', 2.05)], 2.32, yg)
    senal(o, *p_(-2.55, -2.6), vista + math.pi - .35, [('glorieta', 2.05)], 2.32, yg)
    senal(o, *p_(2.95, -2.4), vista + math.pi + .45, [('glorieta', 2.05)], 2.32, yg)
    sur, norte = math.radians(-33), math.radians(147)
    senal(o, -61.2, -35.4, math.radians(170), [('ceda', 2.15)], 2.5)
    senal(o, -58.35, -40.1, math.radians(20), [('ceda', 2.15)], 2.5)
    senal(o, -78.0, -34.4, sur, [('ceda', 2.15)], 2.5)
    senal(o, -44.9, -66.9, math.radians(125), [('ceda', 2.15), ('max_20', 1.45)], 2.5)
    senal(o, -13.9, -98.9, math.radians(135), [('max_20', 2.15)], 2.45, o.y(-13.2, -98.2))
    del norte
    _cartel(o)
    # farola de madera junto al puente, y su cable; panel del sendero en la rampa; tótem de acero junto a la pista
    x, z = -15.6, -97.9
    y = o.y(x, z)
    B.cylinder('wood', (x, y - .5, z), .12, 7.6, seg=9, color=(.75, .62, .50, 1), mode='vc', radius_top=.085, caps=(False, True))
    o.tubo('steel', [(x, y + 6.6, z), (x + .55, y + 7.0, z + .5), (x + 1.05, y + 7.05, z + .95)], .022, 6, (.6, .6, .6, 1))
    o.bloque('plastic', x + 1.25, y + 6.93, z + 1.12, .56, .10, .22, -.73, (.55, .55, .54, 1), 'frlktb')
    B.collider_box((x - .1, y, z - .1), (x + .1, y + 6, z + .1), 'wood')
    x, z = -35.4, -76.05
    _panel(o, -39.6, -76.2, math.atan2(.72, -.69) + math.pi)
    x, z = -22.6, -103.3
    y = o.y(x, z)
    fr = b.geo.Frame((x, y, z), (math.cos(-1.2), 0, -math.sin(-1.2)), (0, 1, 0), (math.sin(-1.2), 0, math.cos(-1.2)))
    o.caja('rust', fr, -.21, .21, -.2, 1.55, -.03, .03, (1, .9, .85, 1), 'flrtk')
    o.rotulo('totem', fr, .02, 1.02, .034, .30, .56)
    _tope(B, fr.p(0, .7, 0), (.42, 1.7, .08), -1.2, 'metal')


def _panel(o, x, z, yaw):
    """Panel del sendero sobre dos postes de madera."""
    y = o.y(x, z)
    fr = b.geo.Frame((x, y, z), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
    for u in (-.70, .70):
        o.B.cylinder('wood', fr.p(u, -.4, 0), .06, 2.45, seg=8, color=(.70, .55, .42, 1), mode='vc', caps=(False, True))
    o.caja('alb_madera', fr, -.68, .68, .93, 1.92, -.02, .02, (.75, .6, .48, 1), 'ftbk')
    o.rotulo('panel_sendero', fr, 0, 1.42, .024, 1.25)
    A, C = fr.p(-.95, 2.12, .32), fr.p(.95, 2.12, .32)
    D_, E = fr.p(-.95, 2.12, -.32), fr.p(.95, 2.12, -.32)
    M, N = fr.p(-.95, 2.30, 0), fr.p(.95, 2.30, 0)
    o.K.quads(o.B, 'alb_madera', [[A, C, N, M], [D_, E, N, M], [A, C, N, M], [D_, E, N, M]], None, [(0, 1, 0), (0, 1, 0), (0, -1, 0), (0, -1, 0)], (.62, .5, .4, 1))
    _tope(o.B, fr.p(0, 1.0, 0), (1.5, 2.0, .12), yaw, 'wood')


def _marquesina(o, x, z, yaw):
    """Marquesina verde del autobús, de perfiles cuadrados y paños de chapa y cristal."""
    y = o.y(x, z)
    fr = b.geo.Frame((x, y, z), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
    v = (.03, .19, .09, 1)
    for u in (-1.5, 1.5):
        for w in (-.65, .65):
            o.caja('paint', fr, u - .035, u + .035, -.2, 2.35, w - .035, w + .035, v, 'flrk')
        for h in (.18, 1.0, 2.0):
            o.caja('paint', fr, u - .025, u + .025, h, h + .05, -.65, .65, v, 'lrtb')
        o.K.quads(o.B, 'glass', [[fr.p(u, .23, -.62), fr.p(u, .23, .62), fr.p(u, 2.0, .62), fr.p(u, 2.0, -.62)]] * 2, None, [fr.U, tuple(-c for c in fr.U)], (.7, .9, .8, .35))
    for h in (.18, 1.0, 2.0):
        o.caja('paint', fr, -1.5, 1.5, h, h + .05, -.675, -.625, v, 'ftbk')
    o.caja('paint', fr, -1.46, 1.46, .23, 1.0, -.655, -.645, v, 'fk')
    o.K.quads(o.B, 'glass', [[fr.p(-1.46, 1.05, -.65), fr.p(1.46, 1.05, -.65), fr.p(1.46, 2.0, -.65), fr.p(-1.46, 2.0, -.65)]] * 2, None, [fr.W, tuple(-c for c in fr.W)], (.7, .9, .8, .35))
    o.caja('paint', fr, -1.72, 1.72, 2.35, 2.58, -.85, .95, v, 'flrtbk')
    o.caja('alb_madera', fr, -1.2, 1.2, .42, .47, -.56, -.20, (.8, .65, .5, 1), 'flrtb')
    for u in (-.9, .9):
        o.caja('paint', fr, u - .03, u + .03, -.05, .42, -.42, -.34, v, 'flrk')
    _tope(o.B, fr.p(0, 1.1, -.65), (3.1, 2.4, .08), yaw, 'metal')
    for u in (-1.5, 1.5):
        _tope(o.B, fr.p(u, 1.1, 0), (.08, 2.4, 1.35), yaw, 'metal')
    _tope(o.B, fr.p(0, 2.46, .05), (3.4, .22, 1.8), yaw, 'metal')


def _cartel(o):
    """Preaviso de la glorieta: tablero blanco con el croquis y los destinos, en dos postes (foto 055)."""
    B = o.B
    x, z = -85.75, -6.15
    y = o.y(x, z)
    yaw = math.atan2(-.80, .60)
    fr = b.geo.Frame((x, y, z), (math.cos(yaw), 0, -math.sin(yaw)), (0, 1, 0), (math.sin(yaw), 0, math.cos(yaw)))
    for u in (-.52, .52):
        o.caja('steel', fr, u - .05, u + .05, -.3, 3.9, -.10, -.03, (.56, .57, .58, 1), 'flrtk')
        _tope(B, fr.p(u, 1.8, -.06), (.12, 3.8, .10), yaw, 'metal')
    W, v0, v1 = .98, 1.95, 3.85
    bl, ng = (1, 1, .97, 1), (.04, .04, .042, 1)
    r_ = lambda W, v0, v1, r: [(W - r + r * math.cos(a), v1 - r + r * math.sin(a)) for a in np.linspace(0, math.pi / 2, 5)] + [(-W + r + r * math.cos(a), v1 - r + r * math.sin(a)) for a in np.linspace(math.pi / 2, math.pi, 5)] + \
        [(-W + r + r * math.cos(a), v0 + r + r * math.sin(a)) for a in np.linspace(math.pi, 1.5 * math.pi, 5)] + [(W - r + r * math.cos(a), v0 + r + r * math.sin(a)) for a in np.linspace(1.5 * math.pi, 2 * math.pi, 5)]  # noqa: E731

    def placa(P, w, col, mat='paint'):
        b.malla(B, mat, [_v(fr.p(*p, w)) for p in P], [tuple(range(len(P)))], P, col, 'vc')
    placa(r_(W, v0, v1, .09), .0, ng)
    placa(r_(W - .035, v0 + .035, v1 - .035, .07), .004, bl)
    b.malla(B, 'steel', [_v(fr.p(*p, -.025)) for p in r_(W, v0, v1, .09)], [tuple(range(20))[::-1]], r_(W, v0, v1, .09), (.6, .6, .62, 1), 'vc')
    o.caja('steel', fr, -W, W, v0 + .09, v1 - .09, -.025, 0, (.6, .6, .62, 1), 'lr')
    o.caja('steel', fr, -W + .09, W - .09, v0, v1, -.025, 0, (.6, .6, .62, 1), 'tb')
    c, R0, R1 = (-.42, 2.72), .20, .30                     # croquis: aro abierto y tres salidas
    a = np.linspace(math.radians(-60), math.radians(250), 24)
    P = lambda r, t: fr.p(c[0] + r * math.cos(t), c[1] + r * math.sin(t), .008)  # noqa: E731
    o.K.quads(B, 'paint', [[P(R0, s), P(R0, t), P(R1, t), P(R1, s)] for s, t in zip(a, a[1:])], None, fr.W, ng)
    raya = lambda u0, v0_, u1, v1_, g: (lambda d: [fr.p(u0 - d[1] * g, v0_ + d[0] * g, .008), fr.p(u0 + d[1] * g, v0_ - d[0] * g, .008), fr.p(u1 + d[1] * g, v1_ - d[0] * g, .008), fr.p(u1 - d[1] * g, v1_ + d[0] * g, .008)])(np.array((u1 - u0, v1_ - v0_)) / math.hypot(u1 - u0, v1_ - v0_))  # noqa: E731
    o.K.quads(B, 'paint', [raya(c[0], 2.06, c[0], 2.46, .05), raya(c[0], 3.0, c[0], 3.34, .05), raya(c[0] + .16, 2.55, c[0] + .42, 2.28, .05)], None, fr.W, ng)
    for (u, v), t in (((c[0], 3.34), math.pi / 2), ((c[0] + .42, 2.28), -math.pi / 4)):
        q = [(u + .13 * math.cos(t), v + .13 * math.sin(t)), (u + .10 * math.cos(t + 2.2), v + .10 * math.sin(t + 2.2)), (u + .10 * math.cos(t - 2.2), v + .10 * math.sin(t - 2.2))]
        b.malla(B, 'paint', [_v(fr.p(*p, .008)) for p in q], [(0, 1, 2)], q, ng, 'vc')
    placa(r_(.24, 3.58, 3.76, .03) if False else [(-.30, 3.57), (.30, 3.57), (.30, 3.75), (-.30, 3.75)], .008, (.95, .62, .04, 1))
    _texto(o, fr, ['A-1100'], 0, 3.615, .011, .105, 'paint', ng, negrita=.05)
    _texto(o, fr, ['LÍJAR', 'CANTORIA'], .33, 3.32, .009, .135, 'paint', ng, 1.6, 0.0, .95, .05)
    _texto(o, fr, ['centro', 'urbano'], .42, 2.44, .009, .13, 'paint', ng, 1.6, negrita=.05)


# ------------------------------------------------------------------------------------------------ la glorieta
LETRAS = {  # trazos de pluma: origen en la línea base, 1 = altura de la x
    'A': (1.38, [[(-.10, .06), (.06, -.03), (.22, .10), (.55, .85), (.98, 1.72)], [(.60, 1.50), (.78, 1.72), (.98, 1.74), (1.06, 1.0), (1.14, .16), (1.26, .0), (1.44, .12)], [(.34, .60), (.72, .66), (1.12, .64)]]),
    'l': (.44, [[(.08, 1.70), (.24, 1.86), (.24, 1.4), (.16, .28), (.24, .0), (.44, .12)]]),
    'b': (.84, [[(.08, 1.70), (.24, 1.86), (.24, 1.4), (.15, .30), (.22, .02), (.44, .0), (.70, .34), (.70, .76), (.52, .98), (.20, .66)]]),
    'a': (.96, [[(.74, .88), (.46, 1.0), (.16, .66), (.12, .18), (.30, .0), (.58, .30), (.74, .94)], [(.76, .96), (.70, .22), (.80, .0), (1.0, .14)]]),
    'n': (.94, [[(-.02, .84), (.12, .98), (.15, .55), (.12, .0)], [(.14, .52), (.40, .96), (.60, .92), (.58, .22), (.70, .0), (.90, .14)]]),
    'c': (.72, [[(.66, .84), (.46, 1.0), (.17, .68), (.14, .20), (.38, .0), (.68, .20)]]),
    'h': (.94, [[(.08, 1.70), (.24, 1.86), (.22, 1.2), (.14, .0)], [(.16, .50), (.42, .96), (.62, .92), (.58, .22), (.70, .0), (.90, .14)]]),
    'e': (.72, [[(.14, .48), (.44, .58), (.62, .80), (.46, 1.0), (.18, .70), (.14, .22), (.36, .0), (.68, .20)]]),
    'z': (.84, [[(.06, .82), (.20, .96), (.68, .94), (.36, .50), (.02, .04), (.34, .10), (.58, -.02), (.80, .14)]]),
}


def _curva(P, n=5):
    """Catmull-Rom por los puntos de un trazo."""
    P = np.array(P, float)
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for i in range(1, len(Q) - 2):
        a, c, d, e = Q[i - 1:i + 3]
        for k in range(n):
            t = k / n
            out.append(.5 * (2 * c + (d - a) * t + (2 * a - 5 * c + 4 * d - e) * t * t + (3 * c - a - 3 * d + e) * t ** 3))
    return np.array(out + [P[-1]])


def _letrero(o, fr):
    """«Albánchez» en chapa blanca recortada: pluma ancha a 40 grados, sobre barra con volutas y tres pies."""
    esc, ev, bl, g = .368, .295, (1, 1, .97, 1), .045
    ancho = sum(LETRAS[c][0] for c in 'Albanchez')
    x = -ancho / 2
    Q, H = [], []

    def trazo(T):
        d = np.gradient(T, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        w = .030 + .078 * np.abs(d[:, 0] * math.sin(math.radians(40)) - d[:, 1] * math.cos(math.radians(40)))
        n = np.stack([-d[:, 1], d[:, 0]], 1) * w[:, None]
        L, R = (T + n) * (esc, ev), (T - n) * (esc, ev)
        for i in range(len(T) - 1):
            f = lambda p, k: fr.p(p[0], .34 + p[1], k)  # noqa: E731
            Q.extend([[f(L[i], g), f(L[i + 1], g), f(R[i + 1], g), f(R[i], g)], [f(L[i], 0), f(L[i + 1], 0), f(R[i + 1], 0), f(R[i], 0)],
                      [f(L[i], 0), f(L[i + 1], 0), f(L[i + 1], g), f(L[i], g)], [f(R[i], 0), f(R[i + 1], 0), f(R[i + 1], g), f(R[i], g)]])
            m = np.array(fr.U) * n[i, 0] + np.array((0, n[i, 1], 0))
            H.extend([fr.W, tuple(-c for c in fr.W), m, -m])
    for c in 'Albanchez':
        a, tr = LETRAS[c]
        for T in tr:
            T = _curva(T, 3)
            T = np.stack([T[:, 0] + x + .16 * T[:, 1], T[:, 1]], 1)
            trazo(T)
        x += a
    o.K.quads(o.B, 'paint', Q, None, H, bl)
    e = ancho / 2 * esc + .12
    o.caja('paint', fr, -e, e, .28, .312, 0, g, bl, 'flrtbk')
    vol = lambda cu, cv, r, s, a0: [fr.p(cu + s * r * (1 - t * .8) * math.cos(a0 + 7.5 * t), cv + r * (1 - t * .8) * math.sin(a0 + 7.5 * t), g / 2) for t in np.linspace(0, 1, 16)]  # noqa: E731
    for s in (-1, 1):
        o.tubo('paint', vol(s * e, .355, .062, s, -math.pi / 2), .014, 5, bl)
    for u in (-e * .72, 0, e * .72):
        o.caja('paint', fr, u - .022, u + .022, -.12, .29, 0, g, bl, 'flrk')
        o.tubo('paint', vol(u + .075, .19, .068, 1, math.pi), .012, 5, bl)
        o.tubo('paint', vol(u - .075, .19, .068, -1, math.pi), .012, 5, bl)
    _tope(o.B, fr.p(0, .45, g / 2), (2 * e, 1.0, .1), math.atan2(-fr.U[2], fr.U[0]), 'metal')


def glorieta(o):
    B, D, K = o.B, o.D, o.K
    cx, cz = GLORIETA
    an = np.linspace(0, 2 * math.pi, 66)
    yb = np.array([float(D.altura_zona('carretera', cx + 5.2 * math.cos(a), cz + 5.2 * math.sin(a))) for a in an])
    yb[-1] = yb[0]
    ym = float(yb.mean())
    y = lambda r, a: (np.interp(a, an, yb) * np.clip((r - 2.9) / 2.2, 0, 1) + ym * np.clip((5.1 - r) / 2.2, 0, 1))  # noqa: E731
    X = lambda r, h: np.stack([cx + r * np.cos(an), y(r, an) + h, cz + r * np.sin(an)], 1)  # noqa: E731
    rr = b.azar('bordillo de la glorieta')
    tono = np.array([rr.uniform(.80, 1.0) for _ in range(65)])
    aros = [(5.19, -.12, 0), (5.17, .035, 0), (4.93, .105, 0), (4.86, .11, 0)]
    for (r0, h0, _), (r1, h1, _) in zip(aros, aros[1:]):
        A, C = X(r0, h0), X(r1, h1)
        g0 = np.radians(.22)                               # junta abierta entre piezas
        P, H, T = [], [], []
        for i in range(65):
            f = lambda M, s: M[i] + (M[i + 1] - M[i]) * s  # noqa: E731,B023
            P.append([f(A, g0 * 8), f(A, 1 - g0 * 8), f(C, 1 - g0 * 8), f(C, g0 * 8)])
            H.append((math.cos(an[i]) * .5, 1, math.sin(an[i]) * .5))
            T.append([(i * .5, 0), (i * .5 + .48, 0), (i * .5 + .48, .25), (i * .5, .25)])
        K.quads(B, 'alb_cal', P, T, H, np.stack([tono * .60, tono * .59, tono * .57, np.ones(65)], 1))
        K.quads(B, 'curb', np.stack([A[:-1], A[1:], C[1:], C[:-1]], 1) - (0, .006, 0), None, (0, 1, 0), (.42, .40, .38, 1))
    # corona de adoquín gris en espiga, algo bombeada
    radios = [4.86, 4.2, 3.5, 2.93]
    sup = [.11, .145, .17, .18]
    pts, uv = [], []
    for r, h in zip(radios, sup):
        q = X(r, h)
        pts += [_v(p) for p in q]
        uv += [(p[0], p[2]) for p in q]
    n = len(an)
    T = [t for k in range(3) for i in range(n - 1) for t in ((k * n + i, k * n + i + 1, (k + 1) * n + i + 1), (k * n + i, (k + 1) * n + i + 1, (k + 1) * n + i))]
    b.malla(B, 'alb_adoquin_gris', pts, _arriba(pts, T), uv, (1, .97, .97, 1), 'lm', True)
    # césped artificial
    P, C = [], []
    rs = [2.95, 2.2, 1.2, 0.0]
    hs = [.185, .27, .32, .34]
    pts, uv = [], []
    for r, h in zip(rs, hs):
        q = X(r, h)
        pts += [_v(p) for p in q]
        uv += [(p[0] * 4, p[2] * 4) for p in q]
    b.malla(B, 'alb_zocalo', pts, _arriba(pts, T), uv, (.22, .40, .085, 1), 'vc', True)      # grano menudo y mate: con la grava, el brillo del suelo gastado lo dejaba como un cristal
    k = 13
    q = [_v(p) for p in X(5.17, .035)[::5]] + [_v(p) for p in X(4.86, .11)[::5]] + [_v(p) for p in X(2.93, .18)[::5]] + [_v(p) for p in X(.1, .34)[::5]]
    m = len(q) // 4
    b.col_tris(B, q, _arriba(q, [t for j in range(3) for i in range(m - 1) for t in ((j * m + i, j * m + i + 1, (j + 1) * m + i + 1), (j * m + i, (j + 1) * m + i + 1, (j + 1) * m + i))]), 'concrete')
    del P, C, k
    # rótulos a los dos lados, acueducto en miniatura y báculo
    U, W = (.788, 0, .616), (-.616, 0, .788)
    base = ym + .30
    marco = lambda u, w, s: b.geo.Frame((cx + U[0] * u + W[0] * w, base, cz + U[2] * u + W[2] * w), tuple(c * s for c in U), (0, 1, 0), tuple(c * s for c in W))  # noqa: E731
    _letrero(o, marco(.05, 1.80, 1))
    _letrero(o, marco(.0, -1.85, -1))
    _acueducto(o, marco(.25, -.60, 1))
    p = marco(-.12, .22, 1).p(0, 0, 0)
    B.cylinder('steel', (p[0], base - .3, p[2]), .085, 9.3, seg=12, color=(.60, .61, .62, 1), mode='vc', radius_top=.055, caps=(False, True))
    B.cylinder('steel', (p[0], base - .05, p[2]), .17, .05, seg=8, color=(.7, .7, .7, 1), mode='vc')
    o.caja('steel', b.geo.Frame((p[0], base, p[2]), U, (0, 1, 0), W), -.045, .045, .75, 1.15, .06, .088, (.62, .62, .62, 1), 'flrtb')
    for s in (-1, 1):
        q = [(p[0] + U[0] * s * k, base + 8.95 + .10 * k, p[2] + U[2] * s * k) for k in (0, .5, 1.1)]
        o.tubo('steel', q, .024, 6, (.8, .8, .8, 1))
        o.bloque('plastic', q[-1][0] + U[0] * s * .3, q[-1][1] - .03, q[-1][2] + U[2] * s * .3, .72, .09, .26, math.atan2(-U[2], U[0]), (.42, .43, .44, 1), 'frlktb')
    B.collider_box((p[0] - .1, base, p[2] - .1), (p[0] + .1, base + 6, p[2] + .1), 'metal')


def _acueducto(o, fr):
    """Los Arcos en miniatura: seis pilares y cinco arcos de mampostería (el del centro, mayor), con las impostas y las zarpas tendidas."""
    B, e = o.B, .5
    W, H, g = 2.32, 1.24, .32
    huecos = [(.17, .36, .84, .095), (.565, .745, .84, .09), (.93, 1.315, .84, .19), (1.53, 1.73, .84, .10), (1.91, 2.11, .84, .10)]
    huecos = [tuple(k / e for k in h) for h in huecos]     # la piedra del material va a mitad de tamaño: marco a escala 0,5 y medidas dobles
    W, H = W / e, H / e

    def chico(O, U, W_):
        f = b.geo.Frame(O, U, (0, 1, 0), W_)
        f.U, f.V = tuple(c * e for c in f.U), (0.0, e, 0.0)
        return f
    f0 = chico(fr.p(-W * e / 2, 0, g / 2), fr.U, fr.W)
    f1 = chico(fr.p(W * e / 2, 0, -g / 2), tuple(-c for c in fr.U), tuple(-c for c in fr.W))
    ho = [b.arco(a, -.4, c, y, h, 8) for a, c, y, h in huecos]
    pi = (1, .93, .80, 1)
    b.muro(B, 'alb_esquisto', f0, W, -.3, H, ho, pi, colision=None)
    b.muro(B, 'alb_esquisto', f1, W, -.3, H, [[(W - u, v) for u, v in h][::-1] for h in ho], pi, colision=None)
    W2, H2 = W * e, H * e
    o.caja('alb_esquisto', fr, -W2 / 2, W2 / 2, -.15, H2, -g / 2, g / 2, pi, 'lr')
    o.caja('alb_cemento', fr, -W2 / 2 - .015, W2 / 2 + .015, H2, H2 + .03, -g / 2 - .015, g / 2 + .015, (.95, .88, .76, 1), 'flrtbk')
    for (a, c, y, h), q in zip(huecos, ho):
        P = q[1:] + q[:1]
        cen = np.array(f0.p((a + c) / 2, y, -g / 2))
        A, C = [f0.p(u, v, 0) for u, v in P], [f0.p(u, v, -g) for u, v in P]
        Q = [[p, r_, s, t] for p, r_, s, t in zip(A, A[1:], C[1:], C)]
        o.K.quads(B, 'alb_esquisto', Q, None, [cen - np.array(k[0]) for k in Q], (.80, .72, .60, 1))
    f2 = fr.sub(-W2 / 2, 0, g / 2)
    xs = [0] + [v * e for h in huecos for v in h[:2]] + [W2]
    y = huecos[0][2] * e
    for a, c in zip(xs[::2], xs[1::2]):                      # impostas y zarpas
        o.caja('alb_esquisto', f2, a - .018, c + .018, y - .05, y - .005, -g - .02, .02, pi, 'flrtbk')
        for s in (1, -1):
            w0, w1 = (0, .13) if s > 0 else (-g, -g - .13)
            q = [f2.p(a, .16, w0), f2.p(c, .16, w0), f2.p(c + .03, -.1, w1), f2.p(a - .03, -.1, w1)]
            o.K.quads(B, 'alb_esquisto', [q], None, np.array(fr.W) * s + (0, .4, 0), (.86, .80, .70, 1))
    _tope(B, fr.p(0, .6, 0), (W2, 1.35, g), math.atan2(-fr.U[2], fr.U[0]), 'concrete')


# ------------------------------------------------------------------------------------------------ las dos obras del llano
LOSA = [(0.33, -69.9), (20.1, -87.9), (22.3, -87.7), (32.1, -78.2), (27.6, -67.1), (21.7, -61.6), (19.2, -64.6), (13.4, -59.6), (10.3, -62.7), (7.8, -64.9), (3.9, -67.1)]
FILAS = [([(5.9, -76), (8.8, -78.7), (11.3, -81.4), (13.9, -84.1), (16.3, -86.6)], True), ([(3.8, -68.3), (6.3, -70.3), (8.9, -73.2)], True), ([(16.3, -81), (19.1, -83.1)], True),
         ([(8.3, -65.6), (11.1, -68.4), (13.7, -71), (16.3, -73.7), (18.9, -76.3), (21.4, -78.9), (24.1, -81.4)], True),
         ([(10.6, -62.9), (13.5, -65.6), (16.1, -68.4), (18.7, -71), (18.7, -65.7), (21.2, -68.3), (21.6, -63.2), (13.4, -61.0)], False)]


def obras(o):
    """H11, la estructura de hormigón a medio hacer: losa sobre pilares, segundo orden de pilares con sus jácenas y las esperas oxidadas al aire;
    y H10, el foso redondo de hormigón con su pasarela."""
    B, D, K = o.B, o.D, o.K
    R = LOSA if b.area(LOSA) > 0 else LOSA[::-1]
    yl, e = -14.35, .30
    c = (.98, .94, .87, 1)
    b.tapa(B, 'alb_hormigon', [R], yl, c, 'lm', giro=.74, colision=None, paso=0)
    b.tapa(B, 'alb_hormigon', [R], yl - e, (.8, .77, .72, 1), 'vc', abajo=True, giro=.74)
    P = R + R[:1]
    _faja(B, 'alb_hormigon', _alza(P, [yl - e] * len(P)), _alza(P, [yl] * len(P)), 1, c, 'vc', 'concrete')
    r = b.azar('H11')
    ds = np.array(R)
    for fila, viga in FILAS:
        for x, z in fila:
            y0 = o.y(x, z)
            m = np.min(o.Te.dist_segmentos(np.array([x]), np.array([z]), np.array([(*a, *q) for a, q in zip(R, R[1:] + R[:1])])))
            if not b.dentro_anillos([R], x, z) or m < .2:
                k = ds.mean(0) - (x, z)
                x, z = np.array((x, z)) + k / np.hypot(*k) * .45
            o.bloque('alb_hormigon', x, y0 - .3, z, .30, yl - e - y0 + .3, .30, .74, c, 'frlk')
            _tope(B, (x, (y0 + yl) / 2, z), (.30, yl - y0, .30), .74, 'concrete')
            h = 2.35 + (0 if viga else r.uniform(-.35, .1))
            o.bloque('alb_hormigon', x, yl, z, .28, h, .28, .74, c, 'frlk' if viga else 'frlkt')
            if not viga or r.random() < .4:
                y1 = yl + h + (.45 if viga else 0)
                o.barrotes('rust', [(x + a, y1 - .02, z + q) for a in (-.09, .09) for q in (-.09, .09)], [r.uniform(.45, .75) for _ in range(4)], .014, .74, (.8, .6, .5, 1))
        if viga:
            a, q = np.array(fila[0], float), np.array(fila[-1], float)
            t = (q - a) / np.hypot(*(q - a))
            A, C = a - t * .5, q + t * .5
            _viga(o, (A[0], yl + 2.80, A[1]), (C[0], yl + 2.80, C[1]), .34, .45, c, 'alb_hormigon', 6)
            _viga(o, (A[0], yl - e, A[1]), (C[0], yl - e, C[1]), .34, .35, (.9, .86, .8, 1), 'alb_hormigon', 6)
    for i in range(16):                                    # chorreones de las esperas y del borde de la losa
        j = r.randrange(len(R))
        a, q = np.array(R[j]), np.array(R[(j + 1) % len(R)])
        if math.dist(a, q) < 2:
            continue
        p = a + (q - a) * r.uniform(.1, .9)
        n = _nor(a, q)
        fr = b.geo.Frame((p[0], yl - .15, p[1]), (n[1], 0, -n[0]), (0, 1, 0), (n[0], 0, n[1]))
        o.calca(r.choice(('oxido_b', 'oxido_c')), fr, 0, 0, .005, .10, .30)
    for x, z, pid in ((6.8, -73.0, 'pallet_wood_01'), (15.2, -77.6, 'pallet_wood_01'), (19.6, -73.9, 'concrete_mixer_01'), (12.0, -74.6, 'dry_shrub_01'), (23.4, -74.2, 'dry_shrub_02')):
        if pid in o.ctx.kit:
            o.ctx.prop(pid, x, z, r.uniform(0, 6.28))
    # -- H10
    x, z = BAL
    yy = [o.y(x + (R_BAL + .7) * math.cos(a), z + (R_BAL + .7) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)[:-1]]
    yt, yf = float(np.max(yy)) + .30, -20.9
    ho = (.95, .92, .86, 1)
    _revol(o, 'alb_hormigon', BAL, [(R_BAL + .06, min(yy) - .4), (R_BAL + .06, yt), (R_BAL - .22, yt), (R_BAL - .22, yf)], 40, ho, suave=False)
    _revol(o, 'alb_hormigon', BAL, [(R_BAL - .20, yf), (0.0, yf)], 24, (.35, .36, .3, 1), suave=False)
    ci = (37.1, -60.7)
    _revol(o, 'alb_hormigon', ci, [(2.6, yf), (2.6, yt - .1), (2.36, yt - .1), (2.36, yf + .2)], 28, ho, suave=False)
    for (cc, r1) in ((BAL, R_BAL - .22), (ci, 2.36)):
        B.poly('water', [(cc[0] + r1 * math.cos(a), yf + (1.25 if cc is BAL else 1.7), cc[1] + r1 * math.sin(a)) for a in np.linspace(2 * math.pi, 0, 33)[:-1]], (1, 1, 1, 1), 'nb')
    _col_cilindro(o, BAL, R_BAL + .06, min(yy) - .3, yt, 18)
    _col_cilindro(o, ci, 2.6, yf, yt - .1, 12)
    b.col_tris(B, [(x - 6, yf + .6, z - 6), (x + 6, yf + .6, z - 6), (x + 6, yf + .6, z + 6), (x - 6, yf + .6, z + 6)], [(2, 1, 0), (3, 2, 0)], 'water')
    o.bloque('alb_hormigon', 37.7, yt - .06, (-66.3 - 60.7) / 2, 1.0, .14, 5.8, 0, ho, 'frlktb')             # pasarela
    b.col_tris(B, [(37.2, yt + .08, -66.4), (38.2, yt + .08, -66.4), (38.2, yt + .08, -60.6), (37.2, yt + .08, -60.6)], [(2, 1, 0), (3, 2, 0)], 'concrete')
    for u in (37.24, 38.16):
        o.baranda([(u, yt + .08, -66.3), (u, yt + .08, -61.0)], alto=1.0, barrotes=None) if False else o.baranda([(u, yt + .08, -66.3), (u, yt + .08, -61.0)], alto=1.0, sep=1.4, postes=1.4)
    q = np.array([(35.1, -59.9), (38.9, -59.9), (38.9, -54.7), (35.1, -54.7)])
    o.bloque('alb_hormigon', 37.0, yt - .5, -57.3, 3.8, .30, 5.2, 0, ho, 'frlktb', 'vc')
    del q
    an = np.linspace(-math.pi / 2 + .16, 1.5 * math.pi - .06, 37)                                              # barandilla, abierta en la pasarela
    o.baranda([(x + (R_BAL - .08) * math.cos(a), yt, z + (R_BAL - .08) * math.sin(a)) for a in an], alto=1.0, sep=.9, postes=1.8, color=(.10, .16, .20, 1))
    # corro de tierra y piedra al sur de la obra
    cc = (19.8, -55.4)
    y = [o.y(cc[0] + 3.9 * math.cos(a), cc[1] + 3.9 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 21)]
    ej = [(cc[0] + 3.9 * math.cos(a), cc[1] + 3.9 * math.sin(a)) for a in np.linspace(0, 2 * math.pi * .86, 19)]
    yy = np.array([o.y(*p) for p in ej])
    s = 1 if np.dot(_nor(ej[0], ej[1]), np.array(ej[0]) - np.array(cc)) > 0 else -1
    ej, yy = (ej, yy) if s > 0 else (ej[::-1], yy[::-1])
    o.muro(ej, yy, yy, yy + .30, .22, -.22, 'alb_esquisto', (.95, .88, .76, 1), None, modo='vc')
    del y


# ------------------------------------------------------------------------------------------------ Puerta de Vera: andén, escalera y terraza (foto 015)
def anden_vera(o):
    """Al pie de las dos casas de la izquierda según se baja: rellano de la primera puerta, tramo de escalera con su barandilla negra de dos
    barras y terraza encalada con baranda de nudos delante de la segunda, que está 1,4 m por encima de la calle."""
    B, D, K = o.B, o.D, o.K
    A0, A1, C1 = np.array((-.35, 118.38)), np.array((6.02, 120.25)), np.array((9.28, 121.40))
    L0, L1 = float(np.hypot(*(A1 - A0))), float(np.hypot(*(C1 - A1)))
    t0, t1 = (A1 - A0) / L0, (C1 - A1) / L1
    ANCHO = 1.30

    def pt(s, d):
        """planta: s metros a lo largo de las fachadas, d hacia la calle"""
        q = A0 + t0 * s if s < L0 else A1 + t1 * (s - L0)
        k = min(1, max(0, (s - L0 + .4) / .8))
        t = t0 * (1 - k) + t1 * k
        n = np.array((t[1], -t[0])) / np.hypot(*t)
        return q + n * d
    suelo = lambda s, d: float(D.altura(*pt(s, d)))  # noqa: E731
    ALTA, MEDIA = 8.312, 6.985
    N, HU = 8, .28
    r = b.azar('andén de Vera')
    ta = (ALTA - MEDIA) / N
    piso = [(1.05, 3.30, ALTA)] + [(3.30 + HU * k, 3.30 + HU * (k + 1), ALTA - ta * (k + 1)) for k in range(N - 1)]
    s0 = 3.30 + HU * (N - 1)
    piso += [(s0, L0 + 1.52, MEDIA), (L0 + 1.52, L0 + 1.80, MEDIA - .165), (L0 + 1.80, L0 + 2.08, MEDIA - .33), (L0 + 2.08, L0 + 3.20, MEDIA - .495)]
    fin = piso[-1][1]
    cem, CALV = (.62, .60, .55, 1), (.97, .96, .93, 1)
    P3 = lambda s, d, y: (*(lambda q: (float(q[0]), y, float(q[1])))(pt(s, d)),)  # noqa: E731
    for i, (a, c, y) in enumerate(piso):
        g = r.uniform(.86, 1.0)
        corte = [a, *([L0] if a < L0 - .05 < c - .1 else []), c]
        for u, v in zip(corte, corte[1:]):
            esc = c - a < .5
            f0 = .055 if esc or v == c and i + 1 < len(piso) else 0                    # mamperlán de cemento en el filo
            q = [P3(u, 0, y), P3(v - f0, 0, y), P3(v - f0, ANCHO - .12, y), P3(u, ANCHO - .12, y)]
            K.quads(B, 'alb_adoquin_rojo', [q], [[(u, 0), (v - f0, 0), (v - f0, ANCHO - .12), (u, ANCHO - .12)]], (0, 1, 0), (.90 * g, .76 * g, .68 * g, 1), 'lm')
            K.quads(B, 'alb_cemento', [[P3(u, ANCHO - .12, y), P3(v, ANCHO - .12, y), P3(v, ANCHO, y), P3(u, ANCHO, y)]], [[(u, 0), (v, 0), (v, .12), (u, .12)]], (0, 1, 0), cem, 'lm')
            if f0:
                K.quads(B, 'alb_cemento', [[P3(v - f0, 0, y), P3(v, 0, y), P3(v, ANCHO - .12, y), P3(v - f0, ANCHO - .12, y)]], [[(0, 0), (f0, 0), (f0, 1.2), (0, 1.2)]], (0, 1, 0), (.70, .68, .62, 1), 'lm')
            # costado a la calle: encalado, con el pie sucio
            m = max(1, int((v - u) / .8 + .5))
            for j in range(m):
                x0, x1 = u + (v - u) * j / m, u + (v - u) * (j + 1) / m
                b0, b1 = (min(suelo(x, ANCHO + .03), y) for x in (x0, x1))
                if max(y - b0, y - b1) < .015:
                    continue
                alto = [min(k + .32, (k + y) / 2) for k in (b0, b1)]
                n = pt(x0, 1) - pt(x0, 0)
                lam = 'lm' if c - a > .5 else 'vc'
                K.quads(B, 'alb_cal', [[P3(x0, ANCHO, b0 - .10), P3(x1, ANCHO, b1 - .10), P3(x1, ANCHO, alto[1]), P3(x0, ANCHO, alto[0])]], [[(x0, b0), (x1, b1), (x1, alto[1]), (x0, alto[0])]], (n[0], 0, n[1]), (.74, .70, .62, 1), lam)
                K.quads(B, 'alb_cal', [[P3(x0, ANCHO, alto[0]), P3(x1, ANCHO, alto[1]), P3(x1, ANCHO, y), P3(x0, ANCHO, y)]], [[(x0, alto[0]), (x1, alto[1]), (x1, y), (x0, y)]], (n[0], 0, n[1]), CALV, lam)
                v3 = [P3(x0, ANCHO, b0 - .1), P3(x1, ANCHO, b1 - .1), P3(x1, ANCHO, y), P3(x0, ANCHO, y)]
                b.col_tris(B, v3, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'plaster')
        if i + 1 < len(piso):                        # tabica, hacia abajo de la calle
            y2 = piso[i + 1][2]
            t = pt(c + .1, 0) - pt(c, 0)
            K.quads(B, 'alb_cal' if r.random() < .5 else 'concrete', [[P3(c, 0, y2 - .01), P3(c, ANCHO, y2 - .01), P3(c, ANCHO, y), P3(c, 0, y)]], [[(0, y2), (ANCHO, y2), (ANCHO, y), (0, y)]], (t[0], 0, t[1]), (.60, .57, .52, 1), 'vc')
    # testa de abajo y murete de arranque arriba
    y, t = piso[-1][2], pt(fin + .1, 0) - pt(fin, 0)
    q = [P3(fin, 0, suelo(fin, .05) - .15), P3(fin, ANCHO, suelo(fin, ANCHO) - .15), P3(fin, ANCHO, y), P3(fin, 0, y)]
    K.quads(B, 'alb_cal', [q], [[(0, q[0][1]), (ANCHO, q[1][1]), (ANCHO, y), (0, y)]], (t[0], 0, t[1]), CALV, 'lm')
    b.col_tris(B, q, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'plaster')
    fr = b.geo.Frame(P3((s0 + fin) / 2, ANCHO, 5.2), _v((t1[0], 0, t1[1])), (0, 1, 0), _v((t1[1], 0, -t1[0])))
    o.calca('verdin_muro', fr, 0, -.1, .006, 2.4, .5, (.8, .8, .72, .8))
    o.calca('churrete_gargola', fr, -.9, 1.1, .006, .4, 1.3, (.8, .75, .66, .7))
    # escalera: dos barras rectas y pies derechos; terraza: barrotes con nudos
    E = [P3(2.35, ANCHO - .06, ALTA), P3(3.28, ANCHO - .06, ALTA), P3(s0 + .02, ANCHO - .06, MEDIA)]
    up = lambda h: [(p[0], p[1] + h, p[2]) for p in E]  # noqa: E731
    o.tubo('iron', up(.96), .024, 6)
    o.tubo('iron', up(.50), .016, 5)
    pies = [E[0], E[1], tuple((np.array(E[1]) + E[2]) / 2), ]
    o.barrotes('iron', [(p[0], p[1] - .05, p[2]) for p in pies], 1.03, .034, math.atan2(-t0[1], t0[0]))
    b.col_tris(B, [E[0], E[1], up(.96)[1], up(.96)[0]], [(0, 1, 2), (0, 2, 3)], 'metal')
    b.col_tris(B, [E[1], E[2], up(.96)[2], up(.96)[1]], [(0, 1, 2), (0, 2, 3)], 'metal')
    linea = [P3(s0 + .02, ANCHO - .06, MEDIA), P3(L0, ANCHO - .06, MEDIA), P3(L0 + 1.50, ANCHO - .06, MEDIA), P3(L0 + 2.10, ANCHO - .06, MEDIA - .495), P3(fin - .06, ANCHO - .06, MEDIA - .495), P3(fin - .06, .05, MEDIA - .495)]
    o.baranda(linea, alto=.98, sep=.125, postes=1.6, nudos=True)
    # lo de la foto: la bombona junto a la escalera y una maceta en el rincón
    for pid, s, d, y in (('butane_bottle_01', L0 + 2.45, .28, MEDIA - .495), ('pot_geraniums_01', L0 + 2.9, .32, MEDIA - .495), ('pot_basil_01', 2.95 + .1, .22, ALTA)):
        q = pt(s, d)
        o.ctx.prop(pid, float(q[0]), float(q[1]), r.uniform(0, 6.2), y=y)


# ------------------------------------------------------------------------------------------------ el monumento al agricultor
def monumento(o):
    """Labrador inclinado sobre la azada, en piedra blanca, sobre pedestal chapado. Figura original."""
    B, D = o.B, o.D
    x, z, g = MONUMENTO
    y0 = max(float(D.altura(x, z)), float(D.altura_fuera(x, z)))
    pi = (.95, .94, .90, 1)
    o.bloque('alb_laja', x, y0 - 1.0, z, 1.25, 1.18, 1.25, g, (1, .95, .88, 1))
    o.bloque('alb_laja', x, y0 + .18, z, 1.0, .90, 1.0, g, (1, .95, .88, 1))
    o.bloque('alb_cal', x, y0 + 1.08, z, 1.14, .10, 1.14, g, pi, 'frlktb')
    y1 = y0 + 1.18
    U, W = np.array((math.cos(g), 0, -math.sin(g))), np.array((math.sin(g), 0, math.cos(g)))
    P = lambda u, v, w: np.array((x, y1 + v, z)) + U * u + W * w  # noqa: E731

    def miembro(pts, radios, seg=9, col=pi):
        """tubo de sección variable: la figura se compone de estos volúmenes"""
        A = np.array([P(*p) for p in pts])
        k = max(8, 4 * len(A))
        t = np.linspace(0, len(A) - 1, k)
        C = np.stack([np.interp(t, np.arange(len(A)), A[:, i]) for i in range(3)], 1)
        C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
        R = np.interp(t, np.arange(len(A)), radios)
        d = np.gradient(C, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        e1 = np.cross(d, W + U * .01)
        e1 /= np.maximum(np.linalg.norm(e1, axis=1), 1e-6)[:, None]
        e2 = np.cross(d, e1)
        an = np.arange(seg + 1) * 2 * math.pi / seg
        N = e1[:, None] * np.cos(an)[None, :, None] + e2[:, None] * np.sin(an)[None, :, None]
        X = C[:, None] + N * R[:, None, None]
        q = lambda M: np.stack([M[:-1, :-1], M[:-1, 1:], M[1:, 1:], M[1:, :-1]], 2).reshape(-1, 4, 3)  # noqa: E731
        n = q(N)
        o.K.quads(B, 'alb_cal', q(X), None, n.mean(1), col, 'vc', n)
        for i, s in ((0, -1), (-1, 1)):
            o.K.quads(B, 'alb_cal', [[X[i, j], X[i, j + 1], C[i], C[i]] for j in range(seg)], None, d[i] * s, col, 'vc')
    miembro([(-.17, .0, -.05), (-.17, .10, -.05), (-.16, .45, .06), (-.12, .84, -.06)], [.075, .07, .09, .115])         # piernas
    miembro([(.16, .0, -.30), (.16, .10, -.28), (.17, .46, -.12), (.12, .84, -.06)], [.075, .07, .09, .115])
    miembro([(-.17, .045, -.12), (-.17, .045, .16)], [.065, .05], 8)
    miembro([(.16, .045, -.36), (.16, .045, -.08)], [.065, .05], 8)
    miembro([(0, .78, -.08), (0, .95, -.04), (0, 1.18, .10), (0, 1.40, .26), (0, 1.47, .32)], [.185, .20, .20, .185, .10], 12)   # tronco inclinado
    miembro([(0, 1.44, .30), (0, 1.56, .40)], [.075, .07], 8)
    miembro([(0, 1.52, .38), (0, 1.62, .45), (0, 1.74, .47), (0, 1.80, .47)], [.07, .10, .098, .05], 10)                         # cabeza
    miembro([(-.20, 1.38, .24), (-.30, 1.12, .34), (-.10, .98, .62)], [.085, .068, .052], 8)                                   # brazos a la azada
    miembro([(.20, 1.38, .24), (.32, 1.16, .30), (.12, .86, .50)], [.085, .068, .052], 8)
    c = P(0, 1.72, .47)                                                                                                       # sombrero de ala
    ax = np.array((0, 1.0, 0)) + W * .30
    B.cylinder('alb_cal', _v(c), .235, .022, seg=18, color=pi, mode='vc', axis=_v(ax), caps=(True, True))
    B.cylinder('alb_cal', _v(c + ax * .02), .125, .12, seg=14, color=pi, mode='vc', axis=_v(ax), radius_top=.095, caps=(False, True))
    m0, m1 = P(.30, 1.32, .30), P(-.34, .10, .98)                                                                             # azada
    o.tubo('alb_cal', [m0, m1], .022, 8, pi)
    q = [P(-.42, .13, .98), P(-.26, .07, 1.02), P(-.30, -.0, .74), P(-.46, .06, .70)]
    o.K.quads(B, 'alb_cal', [q, q], None, [(0, 1, 0), (0, -1, 0)], pi)
    miembro([(-.30, .0, .72), (-.12, .05, .78), (.15, .06, .70), (.34, .0, .56)], [.05, .12, .11, .05], 8, (.85, .80, .70, 1))   # el terrón


def terraza_bar(o):
    """Las mesas del bar en el ensanche de la Cuesta, a la sombra."""
    ctx = o.ctx
    for x, z, g in ((-30.4, -67.6, .3), (-28.9, -66.0, 1.0)):
        ctx.prop('terrace_table_01', x, z, g)
        for k in range(2):
            a = g + k * math.pi
            ctx.prop('terrace_chair_01', x + .62 * math.sin(a), z + .62 * math.cos(a), a + math.pi)
    ctx.prop('parasol_01', -29.65, -66.8, .2, escala=.95)


def construir(B, ctx):
    o = Obra(B, ctx)
    o.hechos = {'muro_carretera', 'contencion_fuente_carretera_174', 'contencion_campo_04004A00100435_fuente_206', 'contencion_fuente_libre.7_209',
                'contencion_rampa_fuente_libre.7_210', 'contencion_rampa_fuente_libre.7_211', 'contencion_carretera_huerta_177'}
    suelos(o)
    gran_muro(o)
    graderio(o)
    muro_sur(o)
    paseo(o)
    cierres(o)
    rincon_bar(o)
    orilla(o)
    arcen(o)
    bordillo_acera(o)
    fuente(o)
    parque(o)
    puente(o)
    acera_puente(o)
    pintura(o)
    viario(o)
    glorieta(o)
    obras(o)
    anden_vera(o)
    monumento(o)
    terraza_bar(o)
    heredados(o)
