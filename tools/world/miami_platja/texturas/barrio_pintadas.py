"""Lámina `mp_pintadas` del barrio: 26 celdas de 2048 × 2048 dibujadas aquí, sin letra de nadie ni palabras que digan nada: garabatos, letras inventadas,
bichos de mar, dos avisos a brocha, marcas de obra, parches de rodillo y un tachón. La llama barrio_sur.py.

Las firmas, las plantillas y los parches van en blanco roto: el color lo pone el mapa en COLOR_0, así cada copia sale distinta.
"""
import os

import numpy as np

from lienzo import F, FUENTE, lin, paso
from matlib_mp_barrio_sur import PINTADAS

N = 2048
CLARO = '#eceae3'

# letras de rotular, en un cuadro de 1 × 1 con la y hacia abajo: trazos que se recorren con curva; dos puntos casi iguales hacen pico
MANO = {
    'K': [[(.18, 0), (.12, 1.02)], [(.82, -.04), (.24, .5), (.30, .5), (.95, 1.05)]], 'A': [[(.02, 1.02), (.42, -.05), (.47, -.05), (.78, 1.05)], [(.02, .68), (.98, .52)]],
    'L': [[(.25, -.1), (.15, .93), (.2, .98), (.9, .86)]], 'M': [[(.02, 1.02), (.2, -.02), (.23, -.01), (.47, .62), (.50, .62), (.80, -.08), (.83, -.07), (.95, 1.04)]],
    'O': [[(.62, .02), (.2, .2), (.08, .62), (.4, 1.0), (.85, .72), (.82, .22), (.5, .0), (.3, .1)]], 'Z': [[(.05, .08), (.85, .0), (.87, .03), (.08, .93), (.1, .97), (.98, .88)]],
    'U': [[(.1, 0), (.1, .6), (.35, .98), (.7, .75), (.85, -.02), (.84, .05), (.84, .8), (1.0, 1.0)]], 'R': [[(.2, 1.04), (.22, .02), (.25, .0), (.75, .1), (.72, .42), (.28, .52), (.32, .54), (.95, 1.06)]],
    'S': [[(.88, .12), (.5, -.02), (.18, .22), (.5, .48), (.82, .74), (.45, 1.02), (.02, .84)]], 'T': [[(.0, .1), (.98, -.04)], [(.52, 0), (.42, 1.05)]],
    'X': [[(.08, 0), (.9, 1.04)], [(.92, -.06), (.02, 1.06)]], 'I': [[(.5, .0), (.42, 1.0)]], 'P': [[(.2, 1.14), (.24, .02), (.27, .0), (.85, .14), (.7, .5), (.26, .56)]],
    'N': [[(.08, 1.02), (.16, .02), (.19, .01), (.77, .98), (.80, .98), (.92, -.08)]], 'B': [[(.18, 1.0), (.2, .02), (.23, .0), (.72, .08), (.66, .42), (.28, .48), (.31, .49), (.85, .62), (.76, .96), (.14, 1.0)]],
    'E': [[(.9, .04), (.24, .05), (.21, .08), (.16, .94), (.19, .98), (.92, .9)], [(.2, .5), (.75, .44)]], 'H': [[(.14, 0), (.12, 1.0)], [(.86, 0), (.88, 1.0)], [(.14, .5), (.86, .48)]],
    'D': [[(.16, 1.0), (.16, .02), (.19, .0), (.62, .06), (.90, .46), (.62, .94), (.16, 1.0)]], 'C': [[(.90, .16), (.52, -.02), (.14, .32), (.14, .70), (.50, 1.02), (.92, .84)]],
    '0': [[(.5, .0), (.16, .24), (.16, .76), (.5, 1.0), (.84, .76), (.84, .24), (.5, .0)]], '6': [[(.80, .04), (.32, .24), (.14, .68), (.44, 1.0), (.82, .78), (.62, .50), (.18, .62)]], ',': [[(.5, .9), (.36, 1.16)]],
    '7': [[(.06, .05), (.90, .0), (.90, .04), (.42, 1.05)], [(.26, .55), (.84, .47)]],
}


def curva(q, n=14):
    """Curva que pasa por todos los puntos (Catmull-Rom centrípeta)."""
    q = [np.array(p, float) for p in q]
    if len(q) < 3:
        t = np.linspace(0, 1, n)[:, None]
        return q[0] * (1 - t) + q[1] * t
    cerr = np.hypot(*(q[0] - q[-1])) < 1e-6
    q = [q[-2] if cerr else 2 * q[0] - q[1]] + q + [q[1] if cerr else 2 * q[-1] - q[-2]]
    out = []
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        k = [0.0]
        for p, r in ((a, b), (b, c), (c, d)):
            k.append(k[-1] + max(1e-4, np.hypot(*(r - p)) ** .5))
        t = np.linspace(k[1], k[2], n, endpoint=False)[:, None]
        L = lambda p, r, i, j: (k[j] - t) / (k[j] - k[i]) * p + (t - k[i]) / (k[j] - k[i]) * r  # noqa: E731,B023
        a1, a2, a3 = L(a, b, 0, 1), L(b, c, 1, 2), L(c, d, 2, 3)
        b1, b2 = L(a1, a2, 0, 2), L(a2, a3, 1, 3)
        out.append((k[2] - t) / (k[2] - k[1]) * b1 + (t - k[1]) / (k[2] - k[1]) * b2)
    return np.concatenate(out + [q[-2][None]])


def _casco(p):
    """Envolvente convexa (Andrew)."""
    p = sorted(map(tuple, p))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])  # noqa: E731
    lo, hi = [], []
    for c, s in ((lo, p), (hi, p[::-1])):
        for q in s:
            while len(c) > 1 and cr(c[-2], c[-1], q) <= 0:
                c.pop()
            c.append(q)
    return lo[:-1] + hi[:-1]


class Celda:
    """Una celda de la lámina: coordenadas en píxeles, origen arriba a la izquierda."""

    def __init__(s, H, nombre):
        from PIL import Image, ImageDraw, ImageFilter
        s.I, s.D, s.Fl = Image, ImageDraw, ImageFilter
        x0, y0, x1, y1, _ = PINTADAS[nombre]
        s.s = np.s_[round(y0 * N):round(y1 * N), round(x0 * N):round(x1 * N)]
        s.H, s.az = H, np.random.default_rng(abs(hash_(nombre)))
        s.h, s.w = H.A[s.s].shape
        s.Y, s.X = np.mgrid[0:s.h, 0:s.w].astype(F)

    def masca(s, dibuja, blando=1.0):
        """dibuja(d, k): pinta en un lienzo al doble (k = 2); devuelve la máscara de 0 a 1 con el borde ablandado."""
        im = s.I.new('L', (s.w * 2, s.h * 2), 0)
        dibuja(s.D.Draw(im), 2)
        im = im.filter(s.Fl.GaussianBlur(blando * 2)) if blando else im
        return np.asarray(im.resize((s.w, s.h), s.I.BOX), F) / 255

    def trazos(s, L, r, chato=1.0, ang=-.7, blando=1.2, vivo=.0, punta=.0):
        """Trazos ya curvados, a plumilla elíptica de radio r (chato: el corto entre el largo). vivo: cuánto engorda al ir despacio; punta: adelgaza el final."""
        c, e = np.cos(ang), np.sin(ang)
        pl = np.array([(c * np.cos(a) - e * chato * np.sin(a), e * np.cos(a) + c * chato * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 14, endpoint=False)])

        def d_(d, k):
            for q in L:
                q = np.asarray(q, float)
                v = np.hypot(*np.diff(q, axis=0).T)
                v = np.convolve(np.r_[v[:1], v, v[-1:]], np.ones(5) / 5, 'same')[:len(q)]
                m = 1 + vivo * (1 - np.clip(v / (np.median(v) * 1.8 + 1e-6), 0, 1.4))
                t = np.linspace(0, 1, len(q))
                m = m * (1 - punta * np.clip((t - .55) / .45, 0, 1))
                for i in range(len(q) - 1):
                    d.polygon([(p[0] * k, p[1] * k) for p in _casco(np.concatenate([q[i] + pl * r * m[i], q[i + 1] + pl * r * m[i + 1]]))], fill=255)
        return s.masca(d_, blando)

    def area(s, P, blando=1.0):
        return s.masca(lambda d, k: d.polygon([(x * k, y * k) for x, y in P], fill=255), blando)

    def disco(s, x, y, rx, ry=None, blando=.8):
        ry = ry or rx
        return s.masca(lambda d, k: d.ellipse([(x - rx) * k, (y - ry) * k, (x + rx) * k, (y + ry) * k], fill=255), blando)

    def pinta(s, m, c, cubre=.95, sec=.22):
        """Capa de pintura: sec, lo que se transparenta el grano del muro."""
        H, a = s.H, s.H.A[s.s]
        m = np.clip(m, 0, 1) * np.clip(cubre - sec * paso(.4, 1.9, H.R[s.s] + .5 * H.G[s.s]), 0, 1)
        n = m + a * (1 - m)
        H.C[s.s] = (lin(c) * (1 + .05 * H.G[s.s])[..., None] * m[..., None] + H.C[s.s] * (a * (1 - m))[..., None]) / np.maximum(n, 1e-4)[..., None]
        H.A[s.s] = n

    def nube(s, m, c, r=14, k=.35):
        """El polvillo que se escapa de la boquilla alrededor de un trazo."""
        im = s.I.fromarray((m * 255).astype(np.uint8)).filter(s.Fl.GaussianBlur(r))
        s.pinta(np.asarray(im, F) / 255 * k * paso(.2, 1.3, s.H.R[s.s]) * 2.2, c, .8, .1)

    def gotas(s, L, c, n, largo=(.08, .26), r=(1.3, 2.4), cubre=.85):
        """Chorretones que nacen del propio trazo, donde la mano se para: puntas, picos y partes bajas."""
        P = []
        for q in L:
            q = np.asarray(q, float)
            P += [q[0], q[-1]] + [q[i] for i in range(6, len(q) - 6, 5) if q[i][1] > max(q[i - 6][1], q[i + 6][1]) - 1]
        s.az.shuffle(P)
        for x, y in P[:n]:
            l, g, f = s.az.uniform(*largo) * s.h, s.az.uniform(*r), s.az.uniform(0, 6)
            l = min(l, s.h - y - 10)
            if l < 8:
                continue
            m = paso(g + .9, g - .7, np.abs(s.X - x - .9 * np.sin(s.Y / 27 + f))) * (s.Y > y) * paso(y + l, y + l - 5, s.Y)
            s.pinta(np.maximum(m, paso(g * 1.5 + 1, g * 1.5 - .6, np.hypot(s.X - x - .9 * np.sin((y + l) / 27 + f), s.Y - y - l + 4))), c, cubre, .1)


def hash_(t):
    v = 2166136261
    for c in t.encode():
        v = (v ^ c) * 16777619 & 0xffffffff
    return v


def palabra(az, txt, x, y, an, al, junta=0.0, incl=.0, baila=0.0, sube=0.0, crece=0.0, tuerce=0.0):
    """Una palabra a mano: lista de letras, cada una con sus trazos en píxeles. incl: cursiva; sube: la línea se va arriba; crece: cada letra mayor."""
    out, px = [], x
    for i, ch in enumerate(txt):
        if ch == ' ':
            px += an * .62
            continue
        k = 1 + crece * (i / max(1, len(txt) - 1) - .5) * 2 + az.uniform(-.04, .04)
        t, dy = az.normal(0, tuerce), az.uniform(-baila, baila) - sube * (px - x)
        w = an * (.36 if ch in 'I,' else 1)
        L = []
        for q in MANO[ch]:
            P = []
            for u, v in q:
                u, v = (u - .5) * w * k, (v - .5) * al * k
                u, v = u * np.cos(t) - v * np.sin(t), v * np.cos(t) + u * np.sin(t)
                P.append((px + w / 2 + u - incl * v, y + al / 2 + v + dy))
            L.append(P)
        out.append(L)
        px += w * k + junta
    return out


class Hoja:
    def __init__(s, semilla=6511):
        from PIL import Image
        az = np.random.default_rng(semilla)
        s.ruido = lambda k: np.asarray(Image.fromarray(az.normal(0, 1, (N // k + 2, N // k + 2)).astype(F)).resize((N, N), Image.BICUBIC))
        s.R, s.G, s.A = s.ruido(2) * .6 + s.ruido(5) * .6, s.ruido(24), np.zeros((N, N), F)
        s.Ra = np.asarray(Image.fromarray(az.normal(0, 1, (N // 3 + 2, N // 70 + 2)).astype(F)).resize((N, N), Image.BICUBIC))           # vetas a lo ancho: cerdas de brocha
        s.C = np.zeros((N, N, 3), F) + lin('#808080')


# ------------------------------------------------------------------------------------------------ las piezas grandes
def _gorda(c, txt, x, y, an, al, junta, g, sombra, contorno, relleno, brillo, az, **k):
    """Letras gordas que se pisan: sombra, contorno, relleno y brillo. g: radios (sombra, contorno, relleno)."""
    L = [[curva(q) for q in l] for l in palabra(az, txt, x, y, an, al, junta, **k)]
    if sombra:
        for l in L:
            c.pinta(c.trazos([q + np.array(sombra[1]) for q in l], g[0], blando=1.6), sombra[0], .96, .15)
    for l in L:
        c.pinta(c.trazos(l, g[1], blando=1.3), contorno, .97, .1)
        m = c.trazos(l, g[2], blando=1.3)
        relleno(m, l)
        if brillo:
            q = np.concatenate(l) - np.array([g[2] * .42, g[2] * .48])
            h = c.trazos([q[i:i + 9] for i in range(0, len(q) - 9, 9)][:1] + [q[len(q) // 2:len(q) // 2 + 7]], g[2] * .13, blando=.8)
            c.pinta(h * m, brillo, .92, .15)
    return L


def brisa(c):
    az = c.az
    orla = np.minimum(np.minimum(c.X, c.w - c.X), np.minimum(c.Y, c.h - c.Y)) + 9 * c.H.G[c.s]
    nub = c.trazos([curva([(90, 290), (300, 110), (560, 310), (760, 110), (930, 280)])], 128, blando=14)
    c.pinta(nub * paso(4, 36, orla) * (1 + .3 * c.H.G[c.s]), '#b9c9c4', .55, .45)

    def relleno(m, l):
        y = c.Y / c.h + .05 * c.H.G[c.s]
        c.pinta(m, '#e9a13a', .96, .12)
        c.pinta(m * paso(.35, .80, y), '#c43f54', .95, .2)
        c.pinta(m * paso(.10, .0, np.abs((c.X * .5 + c.Y) % 92 / 92 - .5)) * paso(.5, .8, y), '#7f2746', .5, .3)
    L = _gorda(c, 'BRISA', 78, 92, 150, 200, 24, (54, 50, 40), ('#1b2a33', (15, 15)), '#14181c', relleno, '#f6ecd6', az, baila=14, tuerce=.07)
    c.gotas([q for l in L for q in l], '#14181c', 7)


def ola(c):
    """Una ola que rompe, con la espuma en goterones y un sol detrás."""
    w, h, az = c.w, c.h, c.az
    c.pinta(c.disco(w * .80, h * .37, 74, blando=1.4), '#e8b23c', .95, .25)
    c.pinta(c.trazos([curva([(w * .80 + 108 * np.cos(a), h * .37 + 108 * np.sin(a)), (w * .80 + 128 * np.cos(a), h * .37 + 128 * np.sin(a))], 4) for a in np.arange(.3, 6.3, .52)], 6), '#e8b23c', .9, .3)
    lomo = curva([(20, h - 26), (170, h * .76), (330, h * .40), (520, h * .18), (690, h * .23), (764, h * .46), (700, h * .62), (610, h * .58), (600, h * .46), (668, h * .44)], 12)
    vientre = curva([(600, h * .40), (540, h * .54), (560, h * .80), (700, h * .90), (w - 24, h - 40)], 10)
    cuerpo = np.concatenate([lomo[:-24], vientre, [(w - 24, h - 12), (20, h - 12)]])
    m = c.area(cuerpo, 1.4)
    c.pinta(c.trazos([cuerpo], 13, blando=1.3), '#16242f', .96, .12)
    c.pinta(m, '#1f5f86', .96, .18)
    for i, (k, t) in enumerate(((.16, '#2f86a6'), (.30, '#58b0b8'), (.44, '#a8d8cf'))):                 # las vueltas del agua, paralelas al lomo
        q = lomo[8:-26]
        d = (np.array([600, h * .95]) - q) * k * .62
        c.pinta(c.trazos([q + d], 11 - 2 * i, blando=1.2, punta=.6) * m, t, .92, .25)
    for i in range(5):
        y = h * (.84 + .035 * i)
        q = np.stack([np.linspace(60 + 50 * i, w - 60, 60), y + 7 * np.sin(np.linspace(0, 17 + i, 60) + i)], 1)
        c.pinta(c.trazos([q], 3.2, blando=1) * m, '#a8d8cf', .8, .3)
    esp = [(330 + 42 * i + az.uniform(-8, 8), y + az.uniform(-9, 9), az.uniform(20, 33)) for i, y in enumerate((h * .39, h * .31, h * .25, h * .20, h * .175, h * .175, h * .20, h * .23, h * .30))]
    esp += [(742, h * .36, 30), (764, h * .47, 27), (738, h * .58, 29), (690, h * .64, 24), (640, h * .60, 20)]
    for r, t in ((9, '#16242f'), (0, '#f1f0e8')):
        for x, y, k in esp:
            c.pinta(c.disco(x, y, k + r, blando=1.2), t, .96, .12)
    for x, y, k in esp[2::3]:
        c.pinta(c.disco(x - k * .2, y + k * .2, k * .5, blando=2), '#c3dcd9', .7, .3)
    for _ in range(11):
        c.pinta(c.disco(az.uniform(560, 900), az.uniform(h * .05, h * .34), az.uniform(3, 8)), '#f1f0e8', .9, .2)
    c.gotas([cuerpo[::3]], '#16242f', 5)


def pez(c):
    w, h, az = c.w, c.h, c.az
    boca, cola = 56, w - 150
    lomo = curva([(boca, h * .52), (boca + 90, h * .24), (boca + 220, h * .15), (cola - 40, h * .36), (cola + 10, h * .44)], 14)
    pan = curva([(cola + 10, h * .56), (cola - 60, h * .68), (boca + 200, h * .88), (boca + 80, h * .76), (boca, h * .56)], 14)
    cuerpo = np.concatenate([lomo, pan])
    al = [curva(q, 10) for q in ([(cola, h * .46), (w - 64, h * .14), (w - 40, h * .17), (w - 92, h * .50), (w - 34, h * .84), (w - 62, h * .87), (cola, h * .55)],
                                 [(boca + 130, h * .20), (boca + 190, h * .05), (boca + 210, h * .05), (cola - 70, h * .17), (cola - 60, h * .34), (boca + 220, h * .22)],
                                 [(boca + 190, h * .86), (boca + 200, h * .965), (boca + 224, h * .96), (cola - 110, h * .76)])]
    for q in al:
        c.pinta(c.trazos([np.concatenate([q, q[:1]])], 11), '#101c22', .97, .1)
        m = c.area(q)
        c.pinta(m, '#d8553f', .95, .2)
        o = q.mean(0)
        c.pinta(c.trazos([np.stack([o + (q[i] - o) * t for t in np.linspace(.2, .9, 6)]) for i in range(2, len(q) - 2, 5)], 2.6) * m, '#f0b45e', .85, .3)
    c.pinta(c.trazos([np.concatenate([cuerpo, cuerpo[:1]])], 12), '#101c22', .97, .1)
    m = c.area(cuerpo)
    c.pinta(m, '#2d9a8f', .96, .18)
    c.pinta(m * paso(.48, .80, c.Y / h + .04 * c.H.G[c.s]), '#e8cf6a', .92, .2)
    dentro = m * paso(boca + 128, boca + 140, c.X)
    esc = [np.stack([x + 21 * np.cos(np.linspace(-1.35, 1.35, 9)), y + 21 * np.sin(np.linspace(-1.35, 1.35, 9))], 1) for i, x in enumerate(np.arange(boca + 120, cola + 10, 31)) for y in np.arange(20 + 16 * (i % 2), h, 33)]
    c.pinta(c.trazos(esc, 2.9) * dentro, '#14564f', .8, .3)
    c.pinta(c.trazos([curva([(boca + 124, h * .25), (boca + 158, h * .50), (boca + 120, h * .76)])], 5) * m, '#101c22', .95, .1)
    for r, t, dx in ((31, '#101c22', 0), (25, '#f4efdf', 0), (12, '#101c22', -6)):
        c.pinta(c.disco(boca + 72 + dx, h * .42, r), t, .97, .1)
    c.pinta(c.trazos([curva([(boca + 4, h * .59), (boca + 34, h * .62), (boca + 58, h * .58)])], 4.5), '#101c22', .95, .1)
    for x, y, r in ((30, h * .30, 13), (16, h * .17, 8), (44, h * .10, 10)):
        c.pinta(np.clip(c.disco(x, y, r) - c.disco(x, y, r - 4), 0, 1), '#dff0ea', .9, .2)
    c.gotas([cuerpo[::2]], '#101c22', 4)
    del az


def pulpo(c):
    w, h, az = c.w, c.h, c.az
    X, Y = c.X, c.Y
    cx, pat = w * .5, []
    for i in range(8):
        a = (i - 3.5) * .30
        x0, y0, r = cx + np.sin(a) * 92, h * .56 + 18 * np.cos(a), az.uniform(.86, 1.25)
        pat.append(curva([(x0, y0), (x0 + 52 * a * r, y0 + 62), (x0 + 84 * a * r + 9, y0 + 104 * r), (x0 + 122 * a * r, y0 + 96), (x0 + 130 * a * r + 8 * np.sign(a), y0 + 52 + 16 * r)]))
    cab = c.disco(cx, h * .35, 108, 116, .6)
    for g, t in ((10, '#201829'), (0, '#6a4a93')):
        m = np.maximum(c.trazos(pat, 17 + g, punta=.45), c.disco(cx, h * .35, 104 + g, 112 + g, 1))
        c.pinta(m, t, .96, .16)
    c.pinta(m * paso(.1, 1.5, c.H.G[c.s] + (X - cx) / 170), '#9a78bd', .6, .3)
    ven = [(p[i] + np.array([0, 7])) for p in pat[1:-1:2] for i in range(10, len(p) - 8, 7)]
    for x, y in ven:
        c.pinta(c.disco(x, y, 5.5), '#d9c3e4', .85, .2)
    for ox, k in ((-44, 1.0), (46, .84)):
        for r, t, dx, dy in ((31, '#201829', 0, 0), (26, '#f2eddc', 0, 0), (11, '#201829', 7, 8)):
            c.pinta(c.disco(cx + ox + dx, h * .36 + dy, r * k, r * 1.16 * k), t, .97, .1)
    c.pinta(c.trazos([curva([(cx - 30, h * .535), (cx, h * .565), (cx + 36, h * .52)])], 5), '#201829', .96, .1)
    c.gotas([p for p in pat], '#201829', 4)
    del cab, Y


def sal(c):
    """Letras de un minuto: relleno blanco, contorno azul, sin acabar."""
    def relleno(m, l):
        seco = paso(.7, 2.0, np.abs(c.H.Ra[c.s]) + .5 * c.H.G[c.s])
        c.pinta(m * (1 - .7 * seco), '#e9ebe8', .92, .25)
    L = _gorda(c, 'SAL', 78, 108, 128, 204, 6, (0, 57, 48), None, '#264a86', relleno, None, c.az, baila=12, tuerce=.09)
    c.pinta(c.trazos([curva([(40, c.h - 50), (210, c.h - 34), (360, c.h - 52), (c.w - 40, c.h - 36)])], 5), '#264a86', .9, .2)
    c.gotas([q for l in L for q in l], '#264a86', 6, r=(1.6, 2.8))


def tizas(c):
    w, h = c.w, c.h
    g = paso(-.35, .85, c.H.R[c.s] + .35)
    for t, L, r in (('#d98a9c', [curva([(84, 176), (48, 116), (96, 72), (134, 112), (138, 112), (172, 70), (220, 110), (190, 178), (136, 236), (84, 176)])], 4.2),
                    ('#e9d27a', [curva([(w - 122, 96), (w - 88, 62), (w - 52, 96), (w - 86, 134), (w - 122, 96)])] + [np.array([(w - 88 + 56 * np.cos(a), 97 + 56 * np.sin(a)), (w - 88 + 82 * np.cos(a), 97 + 82 * np.sin(a))]) for a in np.arange(.2, 6.2, .7)], 4.2),
                    ('#8fb7cf', [curva([(24, h - 46), (84, h - 74), (140, h - 44), (204, h - 74), (262, h - 44), (326, h - 74), (w - 26, h - 48)]), curva([(168, h - 86), (176, h - 130), (180, h - 133), (306, h - 131), (308, h - 128), (290, h - 82)]),
                                 np.array([(240, h - 132), (240, h - 206)]), curva([(242, h - 204), (292, h - 146), (290, h - 143), (244, h - 145)])], 4.2),
                    ('#e8e6df', [curva([(300, 210), (300, 290), (302, 292), (352, 290), (352, 288), (352, 212), (350, 210), (300, 210)], 6), np.array([(286, 214), (326, 172)]), np.array([(326, 172), (368, 214)]), np.array([(326, 292), (326, 252)])], 3.6)):
        c.pinta(c.trazos(L, r, blando=.7) * g, t, .8, .35)


# ------------------------------------------------------------------------------------------------ avisos a brocha y a rodillo
def _brocha(c, filas, t, r, az):
    """Letras de brocha plana: entran cargadas y salen secas."""
    for txt, x, y, an, al, junta in filas:
        for l in palabra(az, txt, x, y, an, al, junta, baila=4, tuerce=.025):
            L = [curva(q, 12) for q in l]
            m = c.trazos(L, r, .62, -.35, .8)
            fin = np.zeros_like(m)
            for q in L:
                e = q[-max(3, len(q) // 4):]
                fin = np.maximum(fin, c.trazos([e], r * 1.15, blando=6))
            seco = paso(.2, 1.3, c.H.Ra[c.s] + .35 * c.H.R[c.s]) * np.clip(fin + .18, 0, 1)
            c.pinta(m * (1 - .85 * seco), t, .95, .12)
            c.gotas(L, t, int(az.random() < .34), (.05, .17), (1.6, 2.6))


def prohibido(c):
    _brocha(c, [('PROHIBIDO', 46, 34, 74, 96, 15), ('APARCAR', 118, 168, 78, 98, 17)], CLARO, 12.5, c.az)


def escombros(c):
    _brocha(c, [('NO', 190, 30, 82, 100, 20), ('ESCOMBROS', 30, 166, 45, 88, 10)], CLARO, 9.5, c.az)


def rodillo(c):
    """«EL BARRI», con el rodillo de pintar fachadas: palos rectos, todos del mismo ancho, que salpican por el borde."""
    az = c.az
    B_ = dict(E=[[(.1, 0), (.1, 1)], [(.1, .04), (.9, .04)], [(.1, .5), (.74, .5)], [(.1, .96), (.9, .96)]], L=[[(.1, 0), (.1, 1)], [(.1, .96), (.9, .96)]], B=[[(.1, 0), (.1, 1)], [(.1, .04), (.7, .04)], [(.1, .5), (.8, .5)], [(.1, .96), (.78, .96)], [(.84, .08), (.84, .42)], [(.9, .56), (.9, .92)]],
              A=[[(.1, .06), (.1, 1)], [(.9, .06), (.9, 1)], [(.14, .03), (.86, .03)], [(.1, .58), (.9, .58)]], R=[[(.1, 0), (.1, 1)], [(.1, .04), (.8, .04)], [(.88, .1), (.88, .44)], [(.1, .5), (.8, .5)], [(.50, .54), (.92, 1)]], I=[[(.5, 0), (.5, 1)]])
    x = 24
    for ch in 'EL BARRI':
        if ch == ' ':
            x += 54
            continue
        w = 34 if ch == 'I' else 92
        t, dy = az.normal(0, .02), az.uniform(-6, 6)
        for q in B_[ch]:
            P = [(x + w * u + (v - .5) * -t * 150, 34 + dy + 158 * v + (u - .5) * t * 90 + az.uniform(-2, 2)) for u, v in q]
            m = c.masca(lambda d, k: d.line([(a * k, b * k) for a, b in P], fill=255, width=27 * k), .7)  # noqa: B023
            seco = paso(.8, 2.0, np.abs(c.H.R[c.s]) + .55 * c.H.G[c.s] + .2 * c.H.Ra[c.s])
            c.pinta(m * (1 - .75 * seco), CLARO, .93, .15)
            c.gotas([np.array(P)], CLARO, int(az.random() < .25), (.06, .16), (1.3, 2.2))
        x += w + 27


# ------------------------------------------------------------------------------------------------ bichos de una línea y plantillas
def caracol(c):
    a = np.linspace(.2, 5.1 * np.pi, 90)
    con = np.stack([c.w * .60 + (10 + 5.7 * a) * np.cos(a), c.h * .42 + (10 + 5.7 * a) * np.sin(a)], 1)
    L = [con, curva([(c.w * .90, c.h * .82), (c.w * .60, c.h * .80), (c.w * .24, c.h * .84), (c.w * .10, c.h * .74), (c.w * .10, c.h * .52), (c.w * .19, c.h * .44), (c.w * .30, c.h * .54), (c.w * .32, c.h * .66)]), curva([(c.w * .12, c.h * .46), (c.w * .08, c.h * .30), (c.w * .04, c.h * .22)]),
         curva([(c.w * .18, c.h * .44), (c.w * .19, c.h * .28), (c.w * .23, c.h * .19)]), curva([(c.w * .11, c.h * .68), (c.w * .17, c.h * .72), (c.w * .23, c.h * .67)])]
    m = c.trazos(L, 7.5, blando=2.2, vivo=.25)
    for x, y in ((.04, .20), (.235, .17)):
        m = np.maximum(m, c.disco(c.w * x, c.h * y, 11, blando=1.5))
    c.nube(m, CLARO)
    c.pinta(m, CLARO, .94, .2)
    c.gotas(L[:2], CLARO, 5)


def gato(c):
    w, h = c.w * .88, c.h
    L = [curva([(w * .30, h * .30), (w * .24, h * .07), (w * .28, h * .06), (w * .44, h * .20), (w * .58, h * .20), (w * .74, h * .05), (w * .78, h * .07), (w * .74, h * .32), (w * .62, h * .46), (w * .76, h * .70), (w * .74, h * .92), (w * .30, h * .93), (w * .24, h * .72), (w * .38, h * .47), (w * .29, h * .30)]),
         curva([(w * .74, h * .90), (w * .93, h * .80), (w * .90, h * .58), (w * .80, h * .52)]), curva([(w * .45, h * .36), (w * .51, h * .40), (w * .58, h * .35)]), np.array([(w * .22, h * .35), (w * .06, h * .31)]), np.array([(w * .23, h * .39), (w * .07, h * .41)]), np.array([(w * .78, h * .36), (w * .94, h * .33)])]
    m = c.trazos(L, 6, blando=2, vivo=.2)
    for x in (.40, .62):
        m = np.maximum(m, c.disco(w * x, h * .28, 7, 10, 1.2))
    c.nube(m, CLARO, 12)
    c.pinta(m, CLARO, .94, .2)
    c.gotas(L[:2], CLARO, 4)


def _halo(c, x, y, rx, ry):
    c.pinta(paso(1.0, .55, np.hypot((c.X - x) / rx, (c.Y - y) / ry)) * paso(.2, 1.5, c.H.R[c.s]), CLARO, .30, .2)


def gaviota(c):
    w, h = c.w, c.h
    _halo(c, w / 2, h / 2, w * .50, h * .52)
    al = np.concatenate([curva([(18, h * .42), (84, h * .17), (150, h * .26), (w * .47, h * .48)], 10), curva([(w * .53, h * .48), (w - 150, h * .26), (w - 84, h * .15), (w - 18, h * .40)], 10),
                         curva([(w - 86, h * .32), (w - 150, h * .42), (w * .56, h * .70), (w * .5, h * .78), (w * .44, h * .70), (150, h * .42), (86, h * .33), (18, h * .42)], 10)])
    m = c.area(al, .5)
    m = m * (1 - c.masca(lambda d, k: [d.line([(a * k, b_ * k) for a, b_ in q], fill=255, width=5 * k) for q in (((108, h * .1), (126, h * .6)), ((w - 108, h * .1), (w - 126, h * .6)))], .4))       # los puentes de la plantilla
    c.pinta(m, CLARO, .95, .25)
    for j in range(2):
        c.pinta(paso(6, 4, np.abs(c.Y - h * (.84 + .09 * j) - 5 * np.sin(c.X / 21 + j))) * (c.X > 90 + 40 * j) * (c.X < w - 90 - 40 * j) * (np.abs(c.X - w / 2) > 4), CLARO, .9, .3)


def peces(c):
    """Tres peces de plantilla, uno a contracorriente."""
    w, h = c.w, c.h
    _halo(c, w / 2, h / 2, w * .52, h * .52)
    for x, y, k, s in ((106, 70, 1.0, 1), (284, 62, .86, 1), (208, 168, 1.08, -1)):
        f = lambda q: [(x + s * u * k, y + v * k) for u, v in q]  # noqa: E731,B023
        cu = curva([(-78, 0), (-40, -33), (10, -34), (52, -7), (52, 7), (10, 34), (-40, 33), (-78, 0)], 10)
        m = np.maximum(c.area(f(cu), .5), c.area(f([(57, -6), (88, -34), (78, 0), (88, 34), (57, 6)]), .5))
        m = m * (1 - c.disco(*f([(-50, -8)])[0], 7 * k, blando=.5)) * (1 - c.masca(lambda d, q: d.line([(a * q, b_ * q) for a, b_ in f(curva([(-28, -30), (-16, 0), (-28, 30)], 8))], fill=255, width=6 * q), .4))  # noqa: B023
        c.pinta(m, CLARO, .95, .25)


def corazon(c):
    w, h = c.w, c.h
    L = [curva([(w * .48, h * .88), (w * .27, h * .55), (w * .28, h * .22), (w * .40, h * .15), (w * .49, h * .34), (w * .50, h * .35), (w * .60, h * .13), (w * .73, h * .22), (w * .70, h * .56), (w * .46, h * .92)]), curva([(w * .05, h * .80), (w * .34, h * .60)], 8), curva([(w * .67, h * .37), (w * .94, h * .18)], 8),
         curva([(w * .86, h * .13), (w * .95, h * .17), (w * .95, h * .18), (w * .90, h * .36)], 6), np.array([(w * .05, h * .80), (w * .03, h * .62)]), np.array([(w * .05, h * .80), (w * .16, h * .88)])]
    m = c.trazos(L, 6.5, blando=2.1, vivo=.25)
    c.nube(m, CLARO)
    c.pinta(m, CLARO, .94, .2)
    c.gotas(L[:1], CLARO, 3)


def marca(c):
    """Lo que apunta una cuadrilla en la tapia: la flecha, la hondura de la zanja y dos rayas."""
    w, h = c.w, c.h
    L = [np.array([(w * .20, h * .10), (w * .19, h * .80)]), np.array([(w * .06, h * .58), (w * .19, h * .84)]), np.array([(w * .19, h * .84), (w * .33, h * .56)]), np.array([(w * .04, h * .93), (w * .36, h * .92)])]
    L += [curva(q) for l in palabra(c.az, '0,60', w * .41, h * .30, 40, 76, 6, tuerce=.05) for q in l]
    m = c.trazos(L, 5, blando=2, vivo=.3)
    c.nube(m, CLARO, 10, .5)
    c.pinta(m, CLARO, .92, .2)
    c.gotas(L, CLARO, 2)


# ------------------------------------------------------------------------------------------------ firmas
def _firma(c, L, r, chato=1.0, ang=-.7, blando=1.9, vivo=.35, n=4, polvo=.35):
    L = [curva(q) for q in L]
    m = c.trazos(L, r, chato, ang, blando, vivo)
    if polvo:
        c.nube(m, CLARO, 12, polvo)
    c.pinta(m, CLARO, .94, .2)
    c.gotas(L, CLARO, n)


def _plano(P):
    return [q for l in P for q in l]


def firma_a(c):
    L = _plano(palabra(c.az, 'KALMO', 40, 52, 74, 104, 4, .22, 3, .05, .10, .03))
    _firma(c, L + [[(34, 196), (180, 176), (360, 184), (474, 150), (474, 149), (440, 142)], [(474, 150), (452, 178)]], 8.5, .34, -.75, .9, .15, 5, 0)


def firma_b(c):
    L = _plano(palabra(c.az, 'ZURK', 60, 70, 92, 112, -4, .10, 3, 0, -.10, .03))
    _firma(c, L + [[(176, 58), (168, 24), (170, 23), (196, 44), (198, 44), (216, 18), (218, 18), (234, 44), (236, 44), (264, 22), (264, 24), (254, 58)], [(96, 206), (290, 196), (440, 210)]], 6.2, n=5)


def firma_c(c):
    """Cursiva corrida de un solo trazo, con sus lazos."""
    q = [(26, 150), (70, 96), (92, 92), (84, 146), (100, 158), (134, 106), (160, 88), (136, 130), (150, 160), (184, 128), (206, 64), (226, 34), (236, 66), (206, 128), (214, 158), (250, 120), (276, 92), (262, 132), (274, 158), (308, 128), (336, 40), (352, 24), (356, 60), (318, 190), (296, 212), (286, 190), (340, 136), (396, 118), (440, 126), (486, 96)]
    _firma(c, [q, [(150, 62), (154, 66)], [(390, 86), (396, 88)]], 5.6, n=5)


def firma_d(c):
    L = _plano(palabra(c.az, 'TXIP', 70, 56, 88, 122, 6, .16, 4, .03, 0, .05))
    est = [[(x + r * np.cos(a + .3), y + r * np.sin(a + .3)) for a in (-1.57, .94, 3.46, 5.97, 2.2, -1.57)] for x, y, r in ((42, 52, 24), (474, 176, 20))]
    _firma(c, L, 8.0, .38, .5, .9, .1, 4, 0)
    c.pinta(c.trazos([np.array(q) for q in est], 3.4, blando=.8), CLARO, .94, .2)


def firma_e(c):
    L = _plano(palabra(c.az, 'NUBO', 46, 62, 94, 104, 2, -.06, 5, .04, .06, .04))
    _firma(c, L + [[(360, 42), (400, 26), (446, 32), (430, 48), (384, 52), (360, 42)], [(40, 200), (250, 190), (420, 204), (300, 214), (120, 210)]], 7.0, blando=2.4, n=6)


def firma_f(c):
    """Dos letras montadas dentro de un aro sin cerrar."""
    a = np.linspace(-.6, 5.3, 34)
    L = [[(170 + 250 * t[0], 40 + 150 * t[1]) for t in q] for q in ([(.34, .10), (.12, .0), (.0, .20), (.18, .44), (.34, .70), (.16, .98), (-.04, .80)], [(.30, .02), (.48, .98), (.50, .98), (.74, -.04)])]
    _firma(c, L + [[(256 + 190 * np.cos(t), 116 + 96 * np.sin(t)) for t in a]], 7.4, .5, -.5, 1.2, .2, 5, .15)


def firma_g(c):
    L = _plano(palabra(c.az, 'E7', 120, 40, 104, 132, 6, .18, 0, .02, .08, .02))
    _firma(c, L + [[(30, 184), (110, 206), (300, 186), (486, 196), (488, 194), (420, 166)], [(360, 60), (392, 54)], [(366, 92), (402, 88)], [(372, 124), (412, 122)]], 9.0, .30, -.9, .9, .1, 4, 0)


def firma_h(c):
    """La que no lee ni quien la hizo."""
    az, q = c.az, []
    for i in range(13):
        x = 40 + 33 * i
        q += [(x + az.uniform(-6, 6), 148 + az.uniform(-16, 26)), (x + 20 + az.uniform(-4, 10), 62 + az.uniform(-36, 34))]
    _firma(c, [q, [(60, 60), (200, 38), (430, 52)], [(70, 200), (260, 188), (470, 206), (330, 214)]], 5.2, n=4)


# ------------------------------------------------------------------------------------------------ lo que se tapa
def parche(c):
    """Pasadas de rodillo una al lado de otra, con el bote que había por casa."""
    az, x = c.az, 24
    while x < c.w - 62:
        y0, y1 = az.uniform(12, 34), c.h - az.uniform(16, 44)
        m = c.masca(lambda d, k: d.rectangle([x * k, y0 * k, (x + 56) * k, y1 * k], fill=255), .9)  # noqa: B023
        seco = paso(.9, 2.1, np.abs(c.H.R[c.s]) + .5 * c.H.G[c.s]) * paso(y1 - 60, y1, c.Y + 12 * c.H.G[c.s])
        c.pinta(m * (1 - .8 * seco), '#dedbd1' if az.random() < .5 else '#e6e3da', .95, .06)
        x += az.uniform(34, 47)
    c.gotas([np.array([(40, c.h - 46), (c.w - 50, c.h - 40)])], CLARO, 2, (.05, .12), (1.4, 2.2))


def zigzag(c):
    """Cuatro brochazos de rodillo en diagonal, sin levantar la mano: debajo se adivina lo que había."""
    az = c.az
    P = [(40, 48), (150, 176), (230, 40), (344, 180), (424, 44), (c.w - 48, 172)]
    for a, b_ in zip(P, P[1:]):
        m = c.masca(lambda d, k: d.line([(a[0] * k, a[1] * k), (b_[0] * k, b_[1] * k)], fill=255, width=58 * k), 1.0)  # noqa: B023
        d_ = np.hypot(c.X - b_[0], c.Y - b_[1]) / np.hypot(a[0] - b_[0], a[1] - b_[1])
        seco = paso(.5, 1.7, np.abs(c.H.R[c.s]) + .4 * c.H.G[c.s]) * paso(.55, .05, d_)
        c.pinta(m * (1 - .75 * seco), '#e2dfd5', .93, .10)
    del az


def tachon(c):
    """Espray encima de lo de otro: un garabato a lo ancho y dos rayas."""
    az, w, h = c.az, c.w, c.h
    q = [(24 + (w - 60) * i / 15, h * (.24 if i % 2 else .74) + az.uniform(-18, 18)) for i in range(16)]
    _firma(c, [q, [(20, h * .52), (w * .5, h * .44), (w - 22, h * .55)], [(w - 40, h * .36), (w * .4, h * .60), (34, h * .50)]], 6.4, n=6)


TODAS = dict(brisa=brisa, ola=ola, pez=pez, pulpo=pulpo, sal=sal, tizas=tizas, prohibido=prohibido, escombros=escombros, caracol=caracol, gato=gato, rodillo=rodillo, gaviota=gaviota, peces=peces, marca=marca, corazon=corazon,
             firma_a=firma_a, firma_b=firma_b, firma_c=firma_c, firma_d=firma_d, firma_e=firma_e, firma_f=firma_f, firma_g=firma_g, firma_h=firma_h, parche=parche, zigzag=zigzag, tachon=tachon)


def pintadas(_k=1):
    from PIL import Image
    H = Hoja()
    for n, f in TODAS.items():
        f(Celda(H, n))

    def caja(a, r):                                                            # fuera de la tinta, el color de la tinta más cercana: sin halos al reducir
        for ax in (0, 1):
            c = np.cumsum(np.concatenate([np.zeros_like(a.take([0], ax)), a], ax), ax, dtype=np.float64)
            n_ = a.shape[ax]
            i0, i1 = np.clip(np.arange(n_) - r, 0, n_), np.clip(np.arange(n_) + r + 1, 0, n_)
            a = ((c.take(i1, ax) - c.take(i0, ax)) / (2 * r + 1)).astype(F)
        return a
    col = H.C
    c8 = np.clip(np.where(col <= .0031308, col * 12.92, 1.055 * np.power(np.maximum(col, 1e-9), 1 / 2.4) - .055), 0, 1) * 255
    q = (H.A > .15).astype(F)
    p = c8.astype(F) * q[..., None]
    for r in (4, 12, 40):
        bp, bq = np.stack([caja(p[..., i], r) for i in range(3)], -1), caja(q, r)
        v = (q < .01) & (bq > 1e-4)
        p[v] = (bp / np.maximum(bq, 1e-4)[..., None])[v]
        q = np.maximum(q, v)
    p[q < .01] = 120
    os.makedirs(FUENTE, exist_ok=True)
    Image.fromarray(np.dstack([p.astype(np.uint8), (np.clip(H.A, 0, 1) * 255).astype(np.uint8)]), 'RGBA').save(os.path.join(FUENTE, 'mp_pintadas.png'))
