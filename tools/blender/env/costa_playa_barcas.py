"""Lámina `mp_barcas`: barcas de madera, patín de pedales, tablas, redes y boyas. Ver costa_playa.py."""
import math
import random

import bmesh
from mathutils import Matrix, Vector

import costa_playa as K
from costa_playa import Molde, arena, caja, copia, core, cuerda, encoge, espejo, export, geo, giro, hx, material, mats, mueve, objeto, ondula, pon, rad, rollo, tablas, tornillo

ATLAS = 'mp_barcas'
cajas = export.col_boxes


def ob(nombre, *a, **k):
    return objeto(ATLAS, nombre, *a, **k)


# ------------------------------------------------------------------------------------------------------------------ materiales
def pintura(n, color, group='main', gasto=.42, rough=.56, madera='#8d7350'):
    """Pintura de barca sobre tabla: capas viejas que asoman, desconchones hasta la madera y arañazos de arrastrarla por la arena."""
    def veta(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        g, _ = nb.noise(nb.comb(nb.mul(x, 2.2), nb.mul(y, 60), 0), scale=1.0, detail=4)
        v = nb.mr(g, .25, .75, .88, 1.07)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
        st.h = nb.add(st.h, nb.mul(g, .5))
    gris = tuple(.55 * c + .16 for c in color)
    return mats.smart(n, color, rough, 0, var=.10, micro=.15, micro_scale=300, bevel=.004, bump_dist=.0022, group=group, layers=[
        veta, mats.fade(amount=.35, lighten=.14, desat=.25), mats.chips(color=gris, amount=gasto * 1.25, rough=.7, metal=0, scale=5, dh=-.25, edge_boost=.5), mats.chips(color=hx(madera), amount=gasto * .98, rough=.85, metal=0, scale=8, dh=-.55, edge_boost=.7),
        mats.scratches(color=gris, amount=.5, rough=.75, metal=0, scale=2.2), mats.streaks(color=tuple(c * .5 for c in color), amount=.35), mats.dirt(amount=.6, dist=.05, color=(.12, .10, .075)), *arena(.16, .6)])


@material
def patente():
    return pintura('patente', hx('#8c3b2a'), gasto=.45, rough=.8)


@material
def patente_azul():
    return pintura('patente_azul', hx('#27506b'), gasto=.45, rough=.8)


@material
def casco_blanco():
    return pintura('casco_blanco', hx('#e2ddd0'), gasto=.40)


@material
def casco_color():
    return pintura('casco_color', (.84, .84, .82), group='paint', gasto=.34)


@material
def dentro_crema():
    return pintura('dentro_crema', hx('#cfc6ae'), gasto=.5)


@material
def dentro_gris():
    return pintura('dentro_gris', hx('#9fb0ad'), gasto=.5)


@material
def regala():
    return K.M._madera('regala', hx('#80532f'), rough=.55, sol=.6, largo='v')


@material
def regala_h():
    return K.M._madera('regala_h', hx('#8a5c36'), rough=.6, sol=.6)


def _malla(n, tonos, fina=150):
    def f(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        w, wc = nb.noise(nb.comb(nb.mul(x, 9), nb.mul(y, 9), 0), scale=1.0, detail=4)
        a, _ = nb.noise(nb.comb(nb.add(nb.mul(x, fina), nb.mul(w, 30)), nb.add(nb.mul(y, 14), nb.mul(w, 6)), 0), scale=1.0, detail=3)
        b, _ = nb.noise(nb.comb(nb.add(nb.mul(x, 12), nb.mul(w, 7)), nb.add(nb.mul(y, fina * .8), nb.mul(w, -28)), 0), scale=1.0, detail=3)
        v = nb.maxf(a, b)
        st.col = nb.ramp(v, [(.48, (.006, .008, .007)), (.56, hx(tonos[0])), (.64, hx(tonos[1])), (.74, hx(tonos[2]))])
        st.h = nb.mul(v, 2.2)
    return mats.smart(n, hx(tonos[1]), .9, 0, var=.18, bevel=0, bump_dist=.014, layers=[f, *arena(.05, .6)])


@material
def red_verde():
    return _malla('red_verde', ('#1e3a33', '#3a5e50', '#7c8f77'))


@material
def red_ocre():
    return _malla('red_ocre', ('#5a4024', '#8f6a3c', '#b99a66'))


@material
def corcho():
    return K.plastico('corcho', hx('#d8862c'), rough=.6, barro=0)


@material
def amarillo():
    """Boya: plástico amarillo comido por el sol, con verdín y salitre en la línea de agua (z = 0)."""
    def agua(nb, st):
        z = nb.sep(nb.P())[2]
        n, _ = nb.noise(scale=14, detail=6)
        k = nb.mul(nb.mr(nb.add(z, nb.mul(nb.sub(n, .5), .10)), .075, .0), .85)
        st.col = nb.mixc(k, st.col, hx('#3c4a22'))
        s = nb.mul(nb.mr(nb.math('ABSOLUTE', nb.sub(nb.add(z, nb.mul(nb.sub(n, .5), .06)), .11)), .03, .0), .5)
        st.col = nb.mixc(s, st.col, hx('#cfc9b4'))
    return mats.smart('amarillo', hx('#e3b012'), .42, 0, var=.05, micro=.10, micro_scale=500, bevel=.004, layers=[mats.fade(amount=.45, lighten=.14, desat=.2), mats.scratches(color=hx('#f0dc90'), amount=.4, rough=.6, metal=0, scale=3), agua, mats.streaks(color=hx('#9c8a4a'), amount=.35), mats.dirt(amount=.4, dist=.04)])


# ------------------------------------------------------------------------------------------------------------------ red, remos, cabos
def red(mat, loc, rx, ry, h, semilla, nx=16, ny=12):
    """Red amontonada: un bulto con pliegues y el borde irregular posado."""
    a = random.Random(semilla)
    f = [a.uniform(0, 6.28) for _ in range(5)]
    filas = []
    for j in range(ny + 1):
        u = j / ny                                                                       # 0 en el borde, 1 en lo alto
        fila = []
        for i in range(nx):
            t = math.tau * i / nx
            r = (1 - u) ** .62 * (1 + .13 * math.sin(3 * t + f[0]) + .08 * math.sin(5 * t + f[1]) + .05 * math.sin(9 * t + u * 7 + f[2]))
            z = h * (math.sin(u * math.pi / 2) ** .8) * (1 + .22 * math.sin(2 * t + f[3]) * (1 - u)) + .035 * math.sin(7 * t + u * 11 + f[4]) * (0 < u < 1)
            fila.append((loc[0] + rx * r * math.cos(t), loc[1] + ry * r * math.sin(t), loc[2] + z - .01))
        filas.append(fila)
    return pon(geo.loft('red', filas, mat, smooth_angle=70), .8)


def flotadores(loc, rx, ry, n, semilla, h=.1, mat=None):
    a = random.Random(semilla)
    o = pon(geo.lathe('flot', [(.010, -.055), (.032, -.045), (.040, -.018), (.040, .018), (.032, .045), (.010, .055)], 8, mat or corcho()), .6)
    m, P = Molde([o]), []
    for i in range(n):
        t = math.tau * i / n + a.uniform(-.2, .2)
        P.append(m((loc[0] + rx * math.cos(t) * a.uniform(.72, .96), loc[1] + ry * math.sin(t) * a.uniform(.72, .96), loc[2] + a.uniform(.5, 1) * h), (a.uniform(50, 130), a.uniform(-30, 30), a.uniform(0, 360))))
    return P


def remo():
    W = regala()
    o = geo.tube('remo', [(0, 0, 0), (0, 0, .12), (0, 0, .125), (0, 0, 1.55), (0, 0, 1.66)], .02, 8, W, radii=[.015, .017, .024, .022, .020], up_hint=(0, 1, 0))
    p = geo.loft('pala', [[(s * w, e, z) for s, e in ((-1, -.004), (-.35, -.011), (.35, -.011), (1, -.004), (1, .004), (.35, .011), (-.35, .011), (-1, .004))] for z, w in ((1.58, .022), (1.72, .045), (2.0, .068), (2.22, .070), (2.27, .058))], casco_blanco(), cap_start=True, cap_end=True, smooth_angle=50)
    return Molde([pon(core.join([pon(o, .9), pon(p, .9)], 'remo'), .9)])


# ------------------------------------------------------------------------------------------------------------------ casco
class Casco:
    """Media carena reglada por dos parámetros: t de popa (−1) a proa (1) y u de quilla (0) a regala (1)."""

    def __init__(self, largo, manga, espejo_popa):
        self.L, self.B, self.pop = largo / 2, manga, espejo_popa

    def manga(self, t):
        if self.pop and t < 0:
            return self.B * (1 - .27 * abs(t) ** 2.0)
        return self.B * max(0, 1 - abs(t) ** 2.5) ** .80

    def S(self, t, u, dentro=0.0):
        k = abs(t)
        b = self.manga(t)
        lleno = self.pop and t < 0
        f = math.sin(min(1, max(0, u)) * math.pi / 2) ** (.80 + (.15 if lleno else 1.1) * k ** 3)
        g = (1 - math.cos(u * math.pi / 2)) if u <= 1 else 1 + (u - 1) * 1.57
        zk = (.05 if lleno else .17) * k ** 6
        zs = .872 + (.012 if lleno else .052) * k ** 2.2                                  # arrufo corto: de lado para el tiro a un metro del suelo en casi todo el largo
        x = t * (self.L - .10 + (.02 if lleno else .10) * u)
        y = b * f
        y = max(y - dentro, .0) if dentro else y + .022
        return Vector((x, -y, zk + (zs - zk) * (g + (1 - g) * .0) + dentro * .9 * (1 - g)))


def _barca(esp, fondo, medio, dentro, red_mat, semilla):
    C = Casco(4.30, .745, esp)
    a = random.Random(semilla)
    N = 22
    T = [-1 + 2 * i / N for i in range(N + 1)]
    T = [t if (esp and t < 0) else math.copysign(abs(t) ** .88, t) for t in T]
    P, DOS = [], []                                                                      # DOS: piezas de un costado que se repiten en el otro
    trazas = [0, .17, .32, .46, .59, .72, .86, 1.0]
    mats_ = [fondo, fondo, fondo, medio, medio, medio, casco_color()]
    for k in range(7):                                                                   # tracas, cada una montada 7 mm sobre la de abajo
        u0, u1 = trazas[k], trazas[k + 1]
        labio = []
        for t in T:
            p = C.S(t, u0)
            labio.append(p)
        def fila(u, fuera):
            r = []
            for t in T:
                p, q = C.S(t, u), C.S(t, min(1, u + .04) if u < .98 else u - .04)
                n = Vector((0, -(abs(q.z - p.z)), -abs(q.y - p.y)))
                n = n.normalized() if n.length > 1e-6 else Vector((0, -1, 0))
                r.append(p + n * fuera)
            return r
        filas = ([fila(u0, 0)] if k else []) + [fila(u0 + .004, .009), fila((u0 + u1) / 2, .006), fila(u1, .0015)]
        DOS.append(pon(geo.loft('traca', filas, mats_[k], closed=False, smooth_angle=24), 1.0))
    DOS.append(pon(geo.loft('dentro', [[C.S(t * .985, u, .030) for t in T] for u in (.0, .25, .5, .75, 1.0)], dentro, closed=False, smooth_angle=60, flip=True), .8))
    # regala y cintón
    def barra(u, fuera, dentro_, arr, aba, mat, peso):
        sec = []
        for i, t in enumerate(T):
            p = C.S(t, u)
            d = (C.S(T[min(N, i + 1)], u) - C.S(T[max(0, i - 1)], u))
            n = Vector((d.y, -d.x, 0)).normalized()
            n = n if n.y < 0 else -n
            p0, p1 = p + n * fuera, p - n * dentro_
            if p1.y > -.004:
                p1.y = -.004
            sec.append([p0 + Vector((0, 0, aba)), p0 + Vector((0, 0, arr - .008)), p0 * .8 + p1 * .2 + Vector((0, 0, arr)), p1 * .8 + p0 * .2 + Vector((0, 0, arr)), p1 + Vector((0, 0, arr - .008)), p1 + Vector((0, 0, aba))])
        o = geo.loft('barra', sec, mat, smooth_angle=30, cap_start=True, cap_end=True)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        return pon(o, peso)
    DOS.append(barra(1.0, .030, .055, .022, -.022, regala(), .9))
    DOS.append(barra(.86, .034, -.004, .016, -.020, regala(), .7))
    # cuadernas
    for t in (-.80, -.62, -.44, -.26, -.08, .10, .28, .46, .64, .80):
        if esp is False and abs(t) > .78:
            continue
        DOS.append(pon(geo.tube('cuaderna', [C.S(t, u, .040) for u in (.05, .3, .5, .7, .85, .99)], .021, 4, dentro, caps=False, smooth_angle=20), .5))
    P += DOS + [espejo(o) for o in DOS]
    # quilla, roda y codaste
    q = [C.S(t, 0) for t in T]
    P.append(pon(geo.loft('quilla', [[(p.x, -.026, p.z + .02), (p.x, -.022, p.z - .055), (p.x, .022, p.z - .055), (p.x, .026, p.z + .02)] for p in q], fondo, closed=False, smooth_angle=20, flip=False), .6))
    for s in ((1,) if esp else (1, -1)):
        pts = [C.S(s, u) for u in (0, .2, .4, .6, .8, 1.0)]
        pts = [Vector((p.x + s * .012, 0, p.z)) for p in pts]
        pts = [pts[0] + Vector((-s * .05, 0, -.055))] + pts
        pts += [pts[-1] + Vector((s * .012, 0, .05)), pts[-1] + Vector((s * .016, 0, .085))]
        P.append(pon(geo.loft('roda', [[(p.x - s * .07, -.036, p.z), (p.x + s * .034, -.026, p.z), (p.x + s * .034, .026, p.z), (p.x - s * .07, .036, p.z)] for p in pts], regala(), smooth_angle=20, cap_end=True, flip=s < 0), .9))
    if esp:
        pts = [C.S(-1, u) for u in (1, .86, .72, .59, .46, .32, .17, .05)]
        for dx, mt, fl in ((-.018, casco_color(), 0), (.022, dentro, 1)):
            bm = bmesh.new()
            uv = bm.loops.layers.uv.new('dUV')
            v = [bm.verts.new((p.x + dx, p.y * (1.01 if not fl else .95), p.z)) for p in pts] + [bm.verts.new((p.x + dx, -p.y * (1.01 if not fl else .95), p.z)) for p in reversed(pts)]
            f = bm.faces.new(v if not fl else v[::-1])
            f.normal_update()
            if (f.normal.x > 0) != bool(fl):
                f.normal_flip()
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.y, lp.vert.co.z)
            P.append(pon(core.obj_from_bmesh('espejo', bm, mt), .9))
        # canto del espejo: tapa los 18 mm que quedan entre la tabla de fuera y el final de las tracas
        borde = [(p.x, p.y, p.z) for p in pts] + [(p.x, -p.y, p.z) for p in reversed(pts)]
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new('dUV')
        A, B_ = ([bm.verts.new((x + dx, y * k, z)) for x, y, z in borde] for dx, k in ((-.018, 1.01), (.020, 1.0)))
        cz = sum(b[2] for b in borde) / len(borde)
        for i in range(len(borde) - 1):
            f = bm.faces.new((A[i], A[i + 1], B_[i + 1], B_[i]))
            f.normal_update()
            c = f.calc_center_median()
            if f.normal.y * c.y + f.normal.z * (c.z - cz) < 0:
                f.normal_flip()
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x, lp.vert.co.z + lp.vert.co.y)
        P.append(pon(core.obj_from_bmesh('canto_espejo', bm, casco_color()), .5))
        p = C.S(-1, 1)
        P.append(caja((.065, 2 * abs(p.y) + .05, .045), (p.x, 0, p.z + .002), regala_h(), .006, 1, .8))
        P.append(caja((.05, .24, .20), (p.x - .035, 0, p.z - .11), regala_h(), .008, 1, .8))            # apoyo del motor
    # panas y bancos
    pa = tablas(regala_h(), 2.5, .115, .018, 3, r=.003, semilla=semilla)
    P += [pa((0, y, .145 + .10 * abs(y)), (math.degrees(.10) * (1 if y > 0 else -1) * (abs(y) > .01), 0, 0), (1 - .25 * abs(y), 1, 1)) for y in (-.27, -.135, 0, .135, .27)]
    bc = tablas(regala_h(), 1.0, .22, .030, 2, r=.005, seg=2, semilla=semilla + 4)
    for t in (-.52, .02, .50):
        b = 2 * (abs(C.S(t, .80, .03).y))
        P.append(bc((C.S(t, .8).x, 0, .475), (0, 0, 90), (b, 1, 1)))
        for s in (-1, 1):
            P.append(caja((.16, .03, .06), (C.S(t, .8).x, s * (b / 2 - .03), .435), regala_h(), 0, 1, .3))
    # cubierta corta de proa (y de popa en la de dos puntas)
    for s in ((1,) if esp else (1, -1)):
        tt = [s * v for v in (.66, .76, .86, .955)]
        fila = [[C.S(t, 1, .03), Vector((C.S(t, 1).x, 0, C.S(t, 1).z + .025)), Vector((C.S(t, 1, .03).x, -C.S(t, 1, .03).y, C.S(t, 1, .03).z))] for t in tt]
        P.append(pon(geo.loft('cubierta', fila, dentro, closed=False, smooth_angle=40, flip=s > 0), .8))
    # toletes y estrobos
    tol = pon(geo.tube('tolete', [(0, 0, 0), (0, 0, .115)], .011, 6, regala()), .5)
    P += [copia(tol, (C.S(t, 1).x, s * (C.S(t, 1).y - .0), C.S(t, 1).z)) for t in (-.18, .32) for s in (-1, 1)]
    core.delete(tol)
    # remos encima de los bancos
    R = remo()
    P += [R(m=Matrix.Translation((-1.02, -.30, .515)) @ giro(0, 0, 3) @ giro(0, 90, 0) @ giro(0, 0, 80)), R(m=Matrix.Translation((1.16, .24, .520)) @ giro(0, 0, 184) @ giro(0, 90, 0) @ giro(0, 0, 96))]
    # red con sus corchos, cabo adujado, cubo y rezón
    x0 = -1.12 if esp else -1.02
    P += [red(red_mat, (x0, .02, .17), .40 if esp else .34, .40 if esp else .27, .40, semilla), *flotadores((x0, .02, .32), .36 if esp else .30, .36 if esp else .24, 12, semilla, .16)]
    P.append(cuerda(K.cabo(), [(x0 + (.42 if esp else .35) * math.cos(t) * (1 + .1 * math.sin(3 * t)), .02 + (.38 if esp else .28) * math.sin(t), .40 + .09 * math.sin(2 * t + 1)) for t in [math.tau * i / 16 for i in range(15)]], .009, 5, .5))
    P.append(rollo(K.cabo(), (1.18, .02, .20), .17, 3.2, .011, semilla))
    cub = K.plastico(f'cubo{semilla}', hx('#2f6d9a' if esp else '#c9572f'), barro=0)
    P += [pon(geo.lathe('cubo', [(0, 0), (.105, 0), (.135, .24), (.142, .245), (.142, .255), (.131, .252), (.103, .02), (0, .015)], 12, cub), .7, False, (.58, -.22, .17), (4, 3, 0))]
    P.append(pon(geo.tube('asa', [(.58 + .138 * math.cos(t), -.22 + .09 - .10 * math.sin(t), .415 - .05 * math.sin(t)) for t in [math.pi * i / 6 for i in range(7)]], .004, 5, K.inox()), .4, True))
    G = K.M.galva()
    re = [geo.tube('cana', [(0, 0, 0), (0, 0, .42)], .011, 6, G)] + [geo.tube('una', [(0, 0, .02), (.07 * math.cos(g), .07 * math.sin(g), .0), (.13 * math.cos(g), .13 * math.sin(g), .05), (.145 * math.cos(g), .145 * math.sin(g), .12)], .008, 5, G) for g in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
    re = pon(core.join(re, 'rezon'), .6)
    P.append(mueve(re, Matrix.Translation((.74, .20, .20)) @ giro(0, 82, 30)))
    # amarra de proa, que cae a la arena
    pr = C.S(1, 1)
    P.append(('amarra', pr))
    # colisión: bañera cerrada por los bancos
    sec = []
    for t in (-1, -.86, -.6, -.3, 0, .3, .6, .86, 1):
        q = [C.S(t, u) for u in (0, .35, .65, 1.0)]
        i1 = C.S(t, 1.0, .06)
        m = [Vector((v.x, -v.y, v.z)) for v in q]
        sec.append([Vector((q[0].x, 0, q[0].z - .05)), q[1], q[2], q[3], i1, Vector((i1.x, i1.y * .9, .45 + (i1.z - .70) * .9)), Vector((i1.x, -i1.y * .9, .45 + (i1.z - .70) * .9)), Vector((i1.x, -i1.y, i1.z)), m[3], m[2], m[1]])
    col = geo.loft('col', sec, None, cap_start=True, cap_end=True, smooth_angle=None)
    return P, col


def suave(p, n=3):
    """Curva suave que pasa por todos los puntos."""
    p = [Vector(q) for q in p]
    out = []
    for i in range(len(p) - 1):
        a, b, c, d = p[max(0, i - 1)], p[i], p[i + 1], p[min(len(p) - 1, i + 2)]
        for k in range(n):
            t = k / n
            out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-1]]


def _vara(P, col, escora, calzos, semilla, cab=1.0):
    """La acuesta sobre una banda, la calza y deja caer la amarra."""
    a = random.Random(semilla)
    m = giro(escora, cab, 0)
    amarra = [p for p in P if isinstance(p, tuple)][0][1]
    P = [mueve(p, m) for p in P if not isinstance(p, tuple)]
    col.data.transform(m)
    mn = min((o.matrix_world @ v.co).z for o in P for v in o.data.vertices)
    dz = Matrix.Translation((0, 0, -mn + calzos - .03))
    P = [mueve(p, dz) for p in P]
    col.data.transform(dz)
    p = dz @ m @ amarra
    y = lambda t: .10 * math.sin(t * 5 + semilla)                                         # noqa: E731
    P.append(cuerda(K.cabo(), suave([(p.x - .05, p.y, p.z + .05), (p.x + .05, p.y - .03, p.z + .02), (p.x + .045, p.y - .06, p.z * .55), (p.x + .02, p.y - .09, .10), (p.x - .06, p.y - .15, .012), (p.x - .30, p.y - .30 + y(1), .010), (p.x - .55, p.y - .34 + y(2), .010), (p.x - .78, p.y - .24 + y(3), .008)]), .011, 6, .6))
    if calzos:
        W = tablas(K.pino(), 1.5, .16, .11, 2, r=.012, seg=1, semilla=semilla + 2)
        P += [W((x, .0, .020), (0, a.uniform(-1, 1), 90 + a.uniform(-6, 6))) for x in (-.95, 1.0)]
    return P, col


@ob('mp_barca_01', 'wood', 'beach', lod=((16, .5), (42, .22)), notas='Barca de pesca de dos puntas, de tabla pintada, varada sobre parales y vencida a una banda, con remos, red, cabo y rezón: 4,40 × 1,70 × 1,15 m. La traca alta se tiñe con `color`. Cubre agachado.')
def barca_01():
    P, col = _barca(False, patente(), casco_blanco(), dentro_crema(), red_verde(), 3)
    return _vara(P, col, 9, .07, 3, .6)


@ob('mp_barca_02', 'wood', 'beach', lod=((16, .5), (42, .22)), notas='Barca de popa cuadrada, azul por debajo, varada sobre parales y vencida a la otra banda. Mismas medidas y misma cobertura; la traca alta y el espejo se tiñen con `color`.')
def barca_02():
    P, col = _barca(True, patente_azul(), casco_blanco(), dentro_gris(), red_ocre(), 8)
    return _vara(P, col, -10, .07, 8, -.6)


# ------------------------------------------------------------------------------------------------------------------ patín
@material
def fibra():
    return K.plastico('fibra', (.84, .84, .82), group='paint', rough=.34, arana=.6, barro=.10)


@material
def fibra_blanca():
    return K.plastico('fibra_blanca', hx('#dfdcd2'), rough=.34, arana=.7, barro=.14)


@material
def fibra_color():
    return K.plastico('fibra_color', hx('#e0b63a'), rough=.32, arana=.6, barro=0)


def _super(w, h, n, e=2.6, zc=0.0, yc=0.0):
    f = lambda v: math.copysign(abs(v) ** (2 / e), v)                                      # noqa: E731
    return [(yc + w / 2 * f(math.cos(t)), zc + h / 2 * f(math.sin(t))) for t in [math.tau * (i + .5) / n for i in range(n)]]


@ob('mp_patin_01', 'plastic', 'beach', lod=((15, .5), (40, .22)), notas='Patín de pedales de fibra con dos flotadores, cuatro asientos y tobogán, sin marca, con la funda de lona echada sobre los asientos: 3,00 × 1,70 × 1,20 m; macizo de lado hasta un metro. El cuerpo se tiñe con `color`.')
def patin():
    F, B, A = fibra(), fibra_blanca(), fibra_color()
    P = []
    # flotadores: proa levantada
    sec = []
    for x, w, h, zc in ((-1.48, .26, .24, .27), (-1.42, .36, .34, .235), (-1.1, .43, .43, .215), (0, .44, .43, .215), (.8, .43, .42, .220), (1.15, .37, .37, .255), (1.38, .24, .26, .32), (1.49, .09, .12, .375)):
        sec.append([(x, y, z) for y, z in _super(w, h, 14, 2.8, zc)])
    fl = pon(geo.loft('flotador', sec, B, cap_start=True, cap_end=True, smooth_angle=55), 1.0)
    P += [copia(fl, (0, -.625, 0)), copia(fl, (0, .625, 0))]
    core.delete(fl)
    junta = pon(geo.loft('junta', [[(x, y, z) for y, z in _super(w + .03, .022, 8, 2.2, zc)] for x, w, zc in ((-1.47, .27, .27), (-1.1, .435, .225), (0, .445, .225), (.8, .435, .23), (1.15, .375, .262), (1.38, .25, .325))], K.M.goma(), smooth_angle=50), .5)
    P += [copia(junta, (0, -.625, 0)), copia(junta, (0, .625, 0))]
    core.delete(junta)
    # cubierta con piso antideslizante y capó de proa
    def losa(n, x0, x1, w, z0, z1, r, mat, peso=1.0):
        o = geo.loft(n, [[(x, y, z) for y, z in geo.rounded_rect_pts(w - k, z1 - z0 - k * .6, r, 3, 0, (z0 + z1) / 2)] for x, k in ((x0, .05), (x0 + .02, .01), (x0 + .05, 0), (x1 - .05, 0), (x1 - .02, .01), (x1, .05))], mat, cap_start=True, cap_end=True, smooth_angle=45)
        return pon(o, peso)
    P.append(losa('cubierta', -1.36, 1.22, 1.62, .36, .50, .05, F))
    P.append(pon(geo.loft('capo', [[(x, y, z) for y, z in geo.rounded_rect_pts(w, h, min(r, h * .48), 4, 0, .44 + h / 2)] for x, w, h, r in ((.56, 1.22, .42, .10), (.58, 1.30, .54, .12), (.66, 1.34, .585, .14), (1.02, 1.34, .585, .15), (1.24, 1.26, .48, .14), (1.38, 1.06, .26, .10), (1.45, .84, .09, .04))], F, cap_start=True, cap_end=True, smooth_angle=45), 1.1))
    # asientos con respaldo
    perf = [(.36, .48), (.36, .655), (.345, .69), (.30, .705), (.10, .668), (-.13, .655), (-.19, .68), (-.235, .76), (-.305, 1.03), (-.335, 1.06), (-.39, 1.06), (-.42, 1.03), (-.42, .48)]
    as_ = pon(geo.extrude('asiento', perf, .50, F, 'XZ', .25, bevel=.022, seg=2, smooth_angle=45), 1.0)
    P += [copia(as_, (0, s * .505, 0)) for s in (-1, 1)]
    core.delete(as_)
    hue = pon(geo.extrude('cojin', [(.28, .700), (.10, .673), (-.12, .661), (-.12, .669), (.10, .682), (.28, .710)], .38, B, 'XZ', .19, bevel=.004, seg=1), .7)
    P += [copia(hue, (0, s * .505, 0)) for s in (-1, 1)]
    core.delete(hue)
    # escalones del centro, torreta y tobogán
    P.append(pon(geo.extrude('escalones', [(.16, .48), (.16, .665), (-.06, .675), (-.07, .855), (-.25, .865), (-.26, 1.045), (-.44, 1.055), (-.44, .48)], .44, B, 'XZ', .22, bevel=.018, seg=2, smooth_angle=45), 1.0))
    P.append(pon(geo.extrude('torreta', [(-.42, .48), (-.42, 1.055), (-1.00, 1.055), (-1.07, 1.03), (-1.40, .58), (-1.40, .48)], .60, F, 'XZ', .30, bevel=.016, seg=2, smooth_angle=45), 1.0))
    eje = [(-.46, 1.085), (-.92, 1.085), (-1.05, 1.05), (-1.18, .90), (-1.32, .705), (-1.42, .595), (-1.50, .56)]
    U = [(-.265, .135), (-.262, .05), (-.225, .008), (-.12, 0), (.12, 0), (.225, .008), (.262, .05), (.265, .135), (.300, .140), (.302, .03), (.24, -.022), (-.24, -.022), (-.302, .03), (-.300, .140)]
    P.append(pon(geo.loft('tobogan', [[(x + dz * (0, .15, .45, .70, .60, .30, 0)[i], y, z + dz) for y, dz in U] for i, (x, z) in enumerate(eje)], A, cap_start=True, cap_end=True, smooth_angle=50, flip=False), 1.1))
    # tapa de la rueda de palas y popa
    P.append(pon(geo.extrude('tapa', [(-.44, .48), (-.44, .84), (-.50, .90), (-1.02, .90), (-1.14, .80), (-1.20, .48)], .38, F, 'XZ', .19, bevel=.018, seg=2, smooth_angle=45), .9))
    t = P.pop()
    P += [copia(t, (0, s * .525, 0)) for s in (-1, 1)]
    core.delete(t)
    # pedales, timón y agarraderos
    N, G = K.inox(), K.M.goma()
    for s in (-1, 1):
        P.append(pon(geo.tube('ciguenal', [(.50, s * .30, .64), (.50, s * .40, .64), (.57, s * .40, .72), (.57, s * .52, .72), (.43, s * .52, .56), (.43, s * .66, .56), (.50, s * .66, .64), (.50, s * .74, .64)], .010, 6, N), .5))
        P += [caja((.075, .095, .022), (x, s * y, z), G, .006, 1, .5) for x, y, z in ((.57, .46, .72), (.43, .59, .56))]
        P.append(pon(geo.tube('pasamano', [(-1.33, s * .745, .47), (-1.32, s * .745, .60), (-.95, s * .745, .615), (-.94, s * .745, .50)], .011, 6, N), .5))
    P += [pon(geo.tube('timon', [(.60, 0, .80), (.50, 0, .90), (.36, 0, .945), (.28, 0, .95)], .012, 6, N), .5), pon(geo.tube('puno', [(.36, 0, .945), (.25, 0, .952)], .019, 8, G), .5)]
    P.append(pon(geo.tube('cornamusa', [(1.42, -.10, .50), (1.45, -.05, .535), (1.45, .05, .535), (1.42, .10, .50)], .010, 6, N), .5))
    P.append(cuerda(K.cabo_azul(), suave([(1.45, .0, .54), (1.48, .03, .46), (1.47, .10, .22), (1.42, .18, .05), (1.30, .30, .010), (1.05, .36, .010), (.92, .24, .010), (1.05, .10, .010), (1.22, .12, .010)], 2), .008, 5, .5))
    # funda de lona echada sobre los asientos y el capó, atada a los costados: llena la silueta y deja el tobogán a la vista
    L = K.lona_color('funda', hx('#6f93a3'), sal=.35)
    perfil = suave([(-.435, 1.070), (-.38, 1.086), (-.20, 1.066), (.10, 1.046), (.40, 1.050), (.66, 1.058), (1.04, 1.056), (1.26, 1.022), (1.41, .850), (1.48, .600)], 2)
    filas, a = [], random.Random(4)
    for i, p in enumerate(perfil):
        x, zt = p[0], p[1] if len(p) == 2 else p[2]
        fila = []
        w = .775 if x < .30 else .775 - .065 * min(1, (x - .30) / .35) - max(0, x - 1.10) * .35
        cae = max(.03, zt - (.600 + .028 * math.sin(i * 1.15)))                       # el bajo hace ondas entre atadura y atadura
        for j in range(17):
            u = -1 + j / 8
            k = abs(u)
            if k <= .70:
                y, z = w * .94 * k / .70, zt - .016 * math.sin(math.pi * k / .70) * (1 if x < .9 else .3)
            elif k <= .80:
                y, z = w * (.94 + .06 * (k - .70) / .10), zt - min(.05, cae * .5) * ((k - .70) / .10) ** 1.6
            else:
                q = (k - .80) / .20
                y, z = w * (1 + .016 * math.sin(i * 1.15 + 1.2) * q + .012 * q), zt - min(.05, cae * .5) - (cae - min(.05, cae * .5)) * q
            fila.append((x + .006 * math.sin(3.1 * i + 2 * j), math.copysign(y, u) if u else 0, z + .004 * math.sin(2.3 * j + i)))
        filas.append(fila)
    fu = pon(geo.loft('funda', filas, L, closed=False, smooth_angle=65), 1.0)
    P += [fu, pon(K.forro(fu, .006), .3)]                                             # con texeles propios: la sombra de los asientos no tiene que salir por encima
    for i in (3, 9, 14):                                                               # cabos que la cruzan y bajan a la cubierta
        f = filas[i]
        P.append(cuerda(K.cabo(), [(f[0][0], f[0][1] * .97, .47)] + [(q[0], q[1] * (1.012 if abs(j - 8) > 6 else 1), q[2] + (.011 if abs(j - 8) < 7 else 0)) for j, q in enumerate(f) if j % 2 == 0 or abs(j - 8) > 5] + [(f[-1][0], f[-1][1] * .97, .47)], .007, 5, .4))
    c = [((0, 0, .25), (2.96, 1.66, .50)), ((.44, 0, .78), (1.76, 1.52, .56)), ((1.35, 0, .65), (.16, 1.30, .32)), ((-.72, 0, .79), (.60, .60, .62)), ((-1.10, 0, .76), (.16, .58, .54)), ((-1.26, 0, .62), (.18, .58, .26)), ((-.80, 0, .69), (.76, 1.43, .42)), ((-.70, 0, 1.12), (.50, .58, .14))]
    return P, cajas(c)


# ------------------------------------------------------------------------------------------------------------------ tablas
def _tabla(n, fondo, franjas, alto, w, semilla):
    """Tabla de pie: contorno, canto redondo y algo de curva de proa. Las franjas, pintadas: (v0, v1) a lo largo y (u0, u1) a lo ancho, en tanto por uno."""
    capas = []
    for (c, u0, u1, v0, v1) in franjas:
        def f(nb, st, u0=u0, u1=u1, v0=v0, v1=v1):
            x, z, _ = nb.sep(nb.uv('dUV'))
            return nb.mul(nb.mul(nb.mr(x, w * u0 - .001, w * u0 + .001), nb.mr(x, w * u1 + .001, w * u1 - .001)), nb.mul(nb.mr(z, alto * v0 - .001, alto * v0 + .001), nb.mr(z, alto * v1 + .001, alto * v1 - .001)))
        capas.append(mats.mask_layer(f, color=hx(c), rough=.3))
    m = mats.smart(n, hx(fondo), .28, 0, var=.04, bevel=0, bump_dist=.001, layers=[*capas, mats.fade(amount=.25, lighten=.08, desat=.15), mats.scratches(color=(.75, .72, .64), amount=.4, rough=.6, metal=0, scale=2), mats.dirt(amount=.35, dist=.05), mats.dust(amount=.18, color=K.ARENA)])
    filas = []
    for j in range(13):
        v = j / 12
        k = max(.0, 1 - abs(2 * v - .96) ** 2.6) ** .62 if v < .48 else max(0, 1 - abs((v - .48) / .52) ** 2.3) ** .74
        k = max(k, .16 if j == 0 else .03 if j == 12 else 0)
        y = .085 * max(0, v - .55) ** 2 / .2 + .03 * max(0, .2 - v) ** 2 / .04
        g = .060 * (.45 + .55 * min(1, k * 1.5))
        filas.append([(w / 2 * k * cx, -y + g / 2 * cy, alto * v) for cx, cy in ((-1, 0), (-.94, -.62), (-.62, -1), (0, -1.06), (.62, -1), (.94, -.62), (1, 0), (.94, .62), (.62, 1), (0, 1.06), (-.62, 1), (-.94, .62))])
    o = pon(geo.loft('tabla', filas, m, cap_start=True, cap_end=True, smooth_angle=60, flip=False), .8)
    uv = o.data.uv_layers['dUV'].data
    for p in o.data.polygons:
        for i in p.loop_indices:
            v = o.data.vertices[o.data.loops[i].vertex_index].co
            uv[i].uv = (v.x, v.z)
    return o


@ob('mp_tablas_surf', 'wood', 'beach', lod=((15, .5), (40, .25)), notas='Armazón de madera con once tablas de colores en dos filas contrapeadas: 2,60 × 0,80 × 2,20 m. Tapa la vista de pie.')
def tablas_surf():
    M_ = [_tabla('tabla_a', '#e4dcc4', (('#c4512f', -.5, .5, .60, .66), ('#1f6f86', -.5, .5, .67, .70), ('#1f6f86', -.02, .02, 0, 1)), 2.12, .54, 1),
          _tabla('tabla_b', '#2e8a93', (('#e9e2cc', -.06, .06, 0, 1), ('#e0a93a', -.5, .5, .08, .20)), 2.02, .52, 2),
          _tabla('tabla_c', '#d9a63c', (('#efe7d2', -.5, .5, .30, .52), ('#8c3b2a', -.5, .5, .40, .42)), 2.16, .56, 3),
          _tabla('tabla_d', '#d8d8d0', (('#d06a4a', .05, .22, 0, 1), ('#26495c', -.22, -.17, 0, 1)), 1.94, .50, 4),
          _tabla('tabla_e', '#b8472f', (('#ead9b4', -.5, .5, .72, 1), ('#ead9b4', -.02, .02, 0, 1)), 2.08, .53, 5)]
    M_ = [copia(o) for o in M_]
    T = Molde(M_)
    a, P = random.Random(4), []
    for i in range(6):
        P.append(T((-1.02 + i * .408, -.17 + a.uniform(-.01, .01), .075), (-5, 0, a.uniform(-3, 3)), k=i))
    for i in range(5):
        P.append(T((-.82 + i * .408, .17, .075), (5, 0, 180 + a.uniform(-3, 3)), k=i + 2))
    V = tablas(K.pino(), 2.6, .10, .05, 2, r=.006, semilla=90)
    P += [V((0, y, .035)) for y in (-.33, -.03, .03, .33)] + [V((0, y, .12), (90, 0, 0), (1, .8, .7)) for y in (-.365, .365)]
    H = tablas(K.pino(), .80, .09, .05, 2, r=.006, semilla=92)
    P += [H((x, 0, .095), (0, 0, 90)) for x in (-1.24, 0, 1.24)]
    Q = tablas(K.pino(), 1.55, .09, .06, 2, r=.006, semilla=94)
    P += [Q((x, 0, .86), (0, -90, 0)) for x in (-1.26, 1.26)]
    P += [V((0, y, 1.52), (90, 0, 0), (1, .9, .9)) for y in (-.03, .03)]
    for x in (-1.26, 1.26):
        P += [Q((x, s * .17, .78), m=Matrix.Translation((x, s * .17, .78)) @ giro(s * 10.5, 0, 0) @ giro(0, -90, 0), escala=(.96, .8, .8)) for s in (-1, 1)]
    return P, cajas([((0, 0, .08), (2.6, .80, .16)), ((0, -.17, 1.0), (2.50, .12, 1.95)), ((0, .17, 1.0), (2.10, .12, 1.95)), ((0, 0, .80), (2.58, .30, 1.55))])


# ------------------------------------------------------------------------------------------------------------------ boyas y redes
@ob('mp_boya', 'plastic', 'beach', lod=((18, .5), (60, .3)), notas='Boya amarilla del límite del baño, 62 cm de diámetro; el origen es la línea de agua.')
def boya():
    A = amarillo()
    P = [pon(geo.lathe('boya', [(0, -.20), (.12, -.19), (.24, -.12), (.305, -.02), (.312, .04), (.300, .12), (.25, .22), (.17, .32), (.10, .40), (.075, .46), (.075, .50), (.055, .52), (0, .525)], 20, A, smooth_angle=50), 1.0)]
    P.append(pon(geo.lathe('costura', [(.309, .020), (.325, .026), (.325, .044), (.309, .050)], 20, A), .6))
    P.append(pon(geo.tube('argolla', [(.055 * math.cos(t), 0, .55 + .055 * math.sin(t)) for t in [math.tau * i / 12 for i in range(12)]], .011, 6, K.inox(), closed=True), .7))
    P.append(cuerda(K.cabo_azul(), [(.0, 0, -.18), (.03, .02, -.4), (.0, .05, -.7), (-.03, .03, -1.0)], .012, 6, .4))
    return P, None


@ob('mp_corchera_4m', 'plastic', 'beach', lod=((18, .5), (50, .3)), notas='Cuatro metros de cabo con seis flotadores, para enlazar boyas: de (−2, 0) a (2, 0), con el origen en la línea de agua. Sin colisión.')
def corchera():
    c = [(-2 + 4 * i / 24, .05 * math.sin(i * math.pi / 6) * math.sin(math.pi * i / 24), .006 + .008 * math.sin(i * 1.1)) for i in range(25)]
    P = [cuerda(K.cabo_azul(), c, .010, 5, .5)]
    o = pon(geo.lathe('flot', [(.012, -.095), (.045, -.080), (.062, -.040), (.062, .040), (.045, .080), (.012, .095)], 10, amarillo()), .8)
    o2 = pon(geo.lathe('flot', [(.012, -.095), (.045, -.080), (.062, -.040), (.062, .040), (.045, .080), (.012, .095)], 10, casco_blanco()), .8)
    m = Molde([mueve(o, giro(0, 90, 0)), mueve(o2, giro(0, 90, 0))])
    for i in (2, 6, 10, 14, 18, 22):
        p, q = Vector(c[i - 1]), Vector(c[i + 1])
        P.append(m(c[i], (0, 0, math.degrees(math.atan2(q.y - p.y, q.x - p.x))), k=0 if i % 8 == 2 else 1 if i % 8 == 6 else 0))
    return P, None


@ob('mp_red_pesca', 'fabric', 'beach', lod=((12, .5), (32, .25)), notas='Red de pesca amontonada en la arena con sus corchos y su cabo: 1,5 × 1,1 × 0,45 m. Sin colisión.')
def red_pesca():
    P = [red(red_verde(), (-.10, 0, 0), .60, .46, .30, 21, 22, 13), red(red_ocre(), (.48, .12, 0), .34, .30, .22, 25, 14, 9)]
    P += flotadores((-.10, 0, .0), .60, .50, 11, 5, .10) + flotadores((-.1, 0, .22), .36, .30, 6, 9, .12)
    P.append(cuerda(K.cabo(), [(-.10 + .62 * math.cos(t) * (1 + .12 * math.sin(3 * t)), .50 * math.sin(t) * (1 + .1 * math.cos(2 * t)), .012 + .05 * max(0, math.sin(2 * t))) for t in [math.tau * i / 20 for i in range(17)]] + [(.62, -.44, .012), (.80, -.40, .012), (.92, -.24, .012)], .010, 5, .5))
    return P, None


# ------------------------------------------------------------------------------------------------------------------ la franja de arena acotada
def _estaca(x, a, alto=.78):
    """Rollizo clavado en la arena, algo vencido, con la cabeza pintada de blanco para que se vea de lejos."""
    ix, iy, r0 = a.uniform(-.035, .035), a.uniform(-.035, .035), a.uniform(.040, .046)
    en = lambda z: (x + ix * z, iy * z, z)                                                # noqa: E731
    o = geo.tube('estaca', [en(z) for z in (-.14, .10, .34, alto - .13)], r0, 9, K.pino_v(), radii=[r0 * 1.03, r0 * 1.01, r0, r0 * .99], up_hint=(0, 1, 0))
    c = geo.tube('cabeza', [en(z) for z in (alto - .13, alto - .012, alto)], r0, 9, casco_blanco(), radii=[r0 * 1.012, r0 * 1.0, r0 * .78], up_hint=(0, 1, 0), caps=True)
    return [pon(o, 1.0), pon(c, 1.0)], en, r0


def _acotado(con):
    a = random.Random(61)
    x = -1.5 if con else 0.0
    P, en, r = _estaca(x, a)
    for z in (.585, .300):                                                                # dos vueltas de cabo al poste a cada altura
        p = en(z)
        P.append(cuerda(K.cabo(), [(p[0] + (r + .007) * math.cos(t), p[1] + (r + .007) * math.sin(t), z - .012 + .024 * t / (2 * math.tau)) for t in [2 * math.tau * i / 16 for i in range(17)]], .009, 5, .6))
        if con:
            cae = .13 if z > .5 else .16                                                  # la catenaria acaba en el poste del tramo siguiente, que está en x = +1,5
            P.append(cuerda(K.cabo(), [(-1.5 + 3 * i / 14, p[1] * (1 - i / 14) - (r + .006) * math.sin(math.pi * min(1, i / 2) / 2) * (1 if i < 13 else .6), z - cae * (1 - (2 * i / 14 - 1) ** 2) + .006 * math.sin(i * 2.1)) for i in range(15)], .011, 6, .9))
    return P, None


@ob('mp_acotado_3m', 'wood', 'beach', lod=((16, .5), (48, .3)), notas='Tres metros de cerca baja de playa: estaca de pino de 78 cm en x = −1,5 y dos cabos que caen hasta la del tramo siguiente, en x = +1,5. Sin colisión: ni frena ni para balas. Se encadena por x; lo cierra mp_acotado_fin.')
def acotado():
    return _acotado(True)


@ob('mp_acotado_fin', 'wood', 'beach', lod=((16, .5), (48, .3)), notas='La estaca suelta que remata una línea de mp_acotado_3m; origen en la estaca. Sin colisión.')
def acotado_fin():
    return _acotado(False)


@ob('mp_cartel_arena', 'wood', 'beach', lod=((16, .5), (48, .35)), notas='Cartel bajo de la franja acotada por regeneración de la arena, inventado: 0,96 × 0,10 × 1,16 m, mira a +z. Sin colisión.')
def cartel_arena():
    a, P = random.Random(77), []
    for s in (-1, 1):
        q, _, _ = _estaca(s * .40, random.Random(70 + s), 1.16)
        P += q
    P += [tablas(K.pino(), .96, .035, .045, 2, r=.004, semilla=71)((0, -.052, z), (90, 0, 0)) for z in (.575, 1.035)]
    w, h, px = .92, .56, 700
    W, H = int(w * px), int(h * px)
    cr, az, ve, ar, ro = hx('#efe8d6'), hx('#1f5f86'), hx('#4d7a45'), hx('#d3a95f'), hx('#b3261e')
    I = [dict(rect=(0, H * .78, W, H), color=az), dict(text='SORRA EN RECUPERACIÓ', font='gothic_demi', size=H * .108, x=W / 2, y=H * .852, color=cr)]
    # dibujo: una duna con matas y una huella tachada
    duna = [(W * .05, H * .30)] + [(W * (.05 + .50 * i / 12), H * (.30 + .20 * math.sin(math.pi * (i / 12) ** .8) ** 1.3)) for i in range(13)] + [(W * .55, H * .30)]
    I.append(dict(poly=duna, color=ar))
    for cx, cy, t in ((.19, .45, 1.0), (.30, .49, 1.15), (.42, .43, .85)):
        for g in (-34, -18, -4, 10, 25, 38):
            dx, dy = math.sin(rad(g)) * H * .22 * t, math.cos(rad(g)) * H * .22 * t
            I.append(dict(poly=[(W * cx - W * .006, H * cy), (W * cx + W * .006, H * cy), (W * cx + dx, H * cy + dy)], color=ve))
    cx, cy, r = W * .78, H * .52, H * .205
    I.append(dict(circle=(cx, cy, r), color=ro, ring=r * .17))
    I.append(dict(poly=[(cx + r * .22 * math.cos(t) + r * .03, cy - r * .12 + r * .40 * math.sin(t)) for t in [math.tau * i / 14 for i in range(14)]], color=hx('#33302c')))
    I += [dict(circle=(cx + r * ex, cy + r * ey, r * er), color=hx('#33302c')) for ex, ey, er in ((-.16, .40, .085), (-.02, .47, .075), (.11, .46, .065), (.22, .41, .055), (.31, .33, .05))]
    d = r * .64
    I.append(dict(poly=[(cx - d - .07 * r, cy + d), (cx - d + .07 * r, cy + d + .07 * r), (cx + d + .07 * r, cy - d), (cx + d - .07 * r, cy - d - .07 * r)], color=ro))
    I += [dict(text='no passeu: deixeu créixer la duna', font='gothic_book', size=H * .078, x=W / 2, y=H * .155, color=hx('#2b2a27')), dict(text='no pasar · playa en regeneración', font='gothic_book', size=H * .066, x=W / 2, y=H * .055, color=hx('#2b2a27'))]
    from costa_playa_duro import cartel
    c = pon(cartel('cartel_arena', w, h, I, cr, pxm=px, rough=.45, desgaste=.0), 3.0)                 # se lee a un metro
    P += [caja((w + .02, .014, h + .02), (0, -.078, .80), casco_blanco(), .003, 1, .35), copia(c, (0, -.0862, .80))]
    core.delete(c)
    t = tornillo(.007, .005, (0, 0, 0))
    P += [copia(t, (sx * .40, -.0858, .80 + sz * .235), (90, 0, 0)) for sx in (-1, 1) for sz in (-1, 1)]
    core.delete(t)
    return P, None
