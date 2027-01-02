"""trazo.py: del dibujo (piezas en metros) a la rejilla de juego. Cada pieza queda guardada como polígono con su tipo, cota y altura:
de ahí sale lo derivado que lee cl_plano.py (lo escribe definitivo.py). Ejes: +x mar, +z Sirenes, y cota."""
import math
import random

import numpy as np
from base import *  # noqa: F403

B0 = genera()
OJO = 1.65

def sega(a, b, ancho):
    """Rectángulo de un tramo a→b con ese ancho."""
    dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz) or 1; u, v = -dz / L * ancho / 2, dx / L * ancho / 2
    return [(a[0] + u, a[1] + v), (b[0] + u, b[1] + v), (b[0] - u, b[1] - v), (a[0] - u, a[1] - v)]
def caja(x, z, rumbo, largo, ancho):
    """largo a lo largo del rumbo (0 = +z, 90 = +x)."""
    r = math.radians(rumbo); u, w = (math.sin(r), math.cos(r)), (math.cos(r), -math.sin(r)); a, b = largo / 2, ancho / 2
    return [(x + u[0] * i * a + w[0] * j * b, z + u[1] * i * a + w[1] * j * b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
def dist_linea(L):
    """Distancia de cada casilla a la polilínea, y recorrido (0…1) del punto más cercano."""
    d = np.full(XX.shape, 1e9); s = np.zeros(XX.shape); T = sum(math.dist(a[:2], b[:2]) for a, b in zip(L, L[1:])); q = 0
    for a, b in zip(L, L[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]; l2 = dx * dx + dz * dz; t = np.clip(((XX - a[0]) * dx + (ZZ - a[1]) * dz) / l2, 0, 1)
        e = np.hypot(XX - a[0] - t * dx, ZZ - a[1] - t * dz); m = e < d; d[m] = e[m]; s[m] = ((q + t * math.sqrt(l2)) / T)[m]; q += math.sqrt(l2)
    return d, s
def suaviza(S, m, n):
    S = S.copy()
    for _ in range(n):
        A = np.pad(S, 1, 'edge'); S = np.where(m, (A[:-2, 1:-1] + A[2:, 1:-1] + A[1:-1, :-2] + A[1:-1, 2:] + 2 * S) / 6, S)
    return S
def ensancha(m, r):
    """Dilata r casillas (en cruz y diagonal alternas)."""
    for k in range(r):
        a = m.copy(); a[1:] |= m[:-1]; a[:-1] |= m[1:]; a[:, 1:] |= m[:, :-1]; a[:, :-1] |= m[:, 1:]
        if k % 2: a[1:, 1:] |= m[:-1, :-1]; a[:-1, :-1] |= m[1:, 1:]; a[1:, :-1] |= m[:-1, 1:]; a[:-1, 1:] |= m[1:, :-1]
        m = a
    return m

def medio_muro(a, b, ancho):
    """Medio grueso en la rejilla: en diagonal hacen falta dos casillas para que la línea de vista no se cuele entre esquinas."""
    dx, dz = abs(b[0] - a[0]), abs(b[1] - a[1]); return max(ancho / 2 + .02, .27 if min(dx, dz) < .08 * max(dx, dz) else .42)
class Plano:
    """alto: tapa la vista de pie. bajo: cubre agachado (0,9–1,35 m)."""
    def __init__(s, nombre):
        s.nombre = nombre; s.S = B0['suelo'].astype(np.float64).copy(); s.H = np.zeros(XX.shape); s.te0 = np.full(XX.shape, 999.); s.te1 = np.full(XX.shape, -99.)
        s.vel = np.full(XX.shape, 100, np.uint8); s.piezas = []; s.cob = []; s.focos = []; s.lim = np.ones(XX.shape, bool); s.zona = np.zeros(XX.shape, np.uint8); s.ed = B0['edif'].copy(); s.no = np.zeros(XX.shape, bool); s.pinos = []; s.exactas = []
    def cota(s, x, z): return float(s.S[min(NZ - 1, max(0, int((z - Z0) / P))), min(NX - 1, max(0, int((x - X0) / P)))])
    def nota(s, tipo, pol, **k):
        cx, cz = sum(p[0] for p in pol) / len(pol), sum(p[1] for p in pol) / len(pol)
        s.piezas.append(dict(tipo=tipo, poligono=[[round(float(a), 2), round(float(b), 2)] for a, b in pol], cota=round(k.pop('cota', s.cota(cx, cz)), 2), altura=round(k.pop('altura', 0.), 2), **k))
    # --- relieve
    def llano(s, pol, cota=None, borde=0, tipo='llano', **k):
        m = poli(pol); c = float(np.median(s.S[m])) if cota is None else cota; s.S[m] = c; s.exactas.append(dict(tipo=tipo, poligono=pol, cota=c))
        if borde: s.S = suaviza(s.S, ensancha(m, borde) & ~m, borde * 3)
        s.nota(tipo, pol, cota=c, **k); return c
    def escalera(s, L, ancho, tipo='escalera', borde=2, **k):
        """L: [(x, z, cota)…]; la cota va en línea recta entre puntos."""
        L = [(p[0], p[1], s.cota(p[0], p[1]) if len(p) < 3 or p[2] is None else p[2]) for p in L]
        cerca = np.full(XX.shape, 1e9); s.exactas.append(dict(tipo=tipo, linea=L, ancho=ancho, nombre=k.get('nombre')))
        for a, b in zip(L, L[1:]):
            d, t = dist_linea([a, b]); m = (d <= ancho / 2) & (d < cerca - 1e-6); cerca = np.minimum(cerca, d); s.S[m] = (a[2] + (b[2] - a[2]) * t)[m]; s.H[m] = 0; s.no[m] = False; s.ed[m] = 0
            s.nota(tipo, sega(a, b, ancho), cota=min(a[2], b[2]), cota0=round(a[2], 2), cota1=round(b[2], 2), **k)
            g = abs(b[2] - a[2]) / math.dist(a[:2], b[:2])
            if g > .72: print(f'  OJO {s.nombre}: tramo de escalera a {g:.2f} de pendiente', a, b)
        s._esc = getattr(s, '_esc', np.zeros(XX.shape, bool)); d, _ = dist_linea(L); s._esc |= d <= ancho / 2
    # --- lo que estorba
    def bloque(s, pol, alto, tipo, cob=True, **k):
        m = poli(pol); s.H[m] = np.maximum(s.H[m], alto); s.nota(tipo, pol, altura=alto, **k)
        if cob: s.cubre(pol, alto)
    def muro(s, L, alto, ancho=.5, tipo='tapia', cob=True, **k):
        for a, b in zip(L, L[1:]):
            d, _ = dist_linea([a, b]); m = d <= medio_muro(a, b, ancho); s.H[m] = np.maximum(s.H[m], alto); q = sega(a, b, ancho); s.nota(tipo, q, altura=alto, **k)
            if cob: s.cubre(q, alto)
    def cubre(s, pol, alto, sep=3.2):
        """Puntos de cobertura a los lados de la pieza, con la normal hacia quien se cubre."""
        n = len(pol); ar = sum(pol[i - 1][0] * pol[i][1] - pol[i][0] * pol[i - 1][1] for i in range(n)); sg = 1 if ar > 0 else -1
        for i in range(n):
            a, b = pol[i - 1], pol[i]; L = math.dist(a, b)
            if L < .9: continue
            nx, nz = (b[1] - a[1]) / L * sg, -(b[0] - a[0]) / L * sg; q = max(1, int(L / sep + .4))
            for j in range(q): t = (j + .5) / q; s.cob.append([round(a[0] + (b[0] - a[0]) * t + nx * .75, 2), round(a[1] + (b[1] - a[1]) * t + nz * .75, 2), round(nx, 3), round(nz, 3), round(min(alto, 2.5), 2)])
    def hueco(s, pol, cota=None, tipo='paso', **k):
        m = poli(pol); s.H[m] = 0; s.ed[m] = 0; s.no[m] = False
        if cota is not None: s.S[m] = cota; s.exactas.append(dict(tipo=tipo, poligono=pol, cota=cota))
        s.nota(tipo, pol, **k)
    def interior(s, pol, cota, alto=2.7, tope=None, tipo='interior', **k):
        """Sala con techo: se anda por dentro y por encima no se ve a través."""
        m = poli(pol); s.S[m] = cota; s.exactas.append(dict(tipo=tipo, poligono=pol, cota=cota)); s.H[m] = 0; s.ed[m] = 0; s.te0[m] = cota + alto; s.te1[m] = cota + (tope or alto + .4); s.nota(tipo, pol, cota=cota, altura=tope or alto + .4, techo=alto, **k)
    def pinos_lidar(s, sep=5.0, alto=5.0, dentro=None):
        """Troncos en los máximos de copa del LiDAR (posición aproximada)."""
        E = np.where((B0['edif'] > 0), 0, B0['encima']); c = np.argwhere(E > alto); o = sorted(((-E[j, i], j, i) for j, i in c)); q = []
        occ = np.zeros(XX.shape, bool); r = int(sep / P)
        for h, j, i in o:
            if occ[j, i]: continue
            occ[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1] = True; x, z = XX[j, i], ZZ[j, i]
            if dentro is None or dentro(x, z): q.append((float(x), float(z), -h))
        s.pinos += q; return q
    # --- cierre
    def monta(s, limite, sal=()):
        m = poli(limite); s.limite = limite; ed = s.ed > 0; esc = getattr(s, '_esc', np.zeros(XX.shape, bool)); H = s.H.copy()
        for x, z, h in s.pinos:
            j, i = int((z - Z0) / P), int((x - X0) / P)
            if 0 <= j < NZ and 0 <= i < NX and not esc[j, i] and not ed[j, i]: H[j, i] = max(H[j, i], 4.)
        est = (H > .42) | ed | s.no; an = m & ~est
        for ax in (0, 1):
            for d in (1, -1): an &= ~np.roll(est, d, ax)
        T = s.S + H; T[ed] = (s.S + s.ed)[ed]; an &= s.S > -1.05
        s.anda, s.T = an, T
        for k, v in dict(sal).items():
            for x, z in v:
                if not an[int((z - Z0) / P), int((x - X0) / P)]: print(f'  OJO {s.nombre}: la salida {k} ({x:.1f}, {z:.1f}) cae en un estorbo o fuera')
        return an

def componente(an, S, sube=.42):
    """El trozo mayor de suelo unido a pie (mismo criterio que nucleo.mjs)."""
    lab = np.zeros(an.shape, np.int32); J, I = np.nonzero(an); n = 0; mejor, tam = 0, 0; A = an.tolist(); H = S.tolist(); La = [[0] * an.shape[1] for _ in range(an.shape[0])]
    for j, i in zip(J.tolist(), I.tolist()):
        if La[j][i]: continue
        n += 1; La[j][i] = n; q = [(j, i)]
        for a, b in q:
            h = H[a][b]
            for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if 0 <= c < NZ and 0 <= d < NX and A[c][d] and not La[c][d] and abs(H[c][d] - h) <= sube: La[c][d] = n; q.append((c, d))
        if len(q) > tam: mejor, tam = n, len(q)
    return np.array(La) == mejor

# --- orilla y salidas
def linea_orilla():
    """x de la orilla en cada fila (donde el relieve baja de 0,45 m), alisada."""
    S = B0['suelo']; o = np.zeros(NZ)
    for j in range(NZ):
        k = np.nonzero(S[j] > .45)[0]; o[j] = XX[0, k[-1]]
    q = np.convolve(np.pad(o, 12, 'edge'), np.ones(25) / 25, 'valid'); return np.minimum(q, np.convolve(np.pad(o, 6, 'edge'), np.ones(13) / 13, 'valid'))
OR = linea_orilla()
def busca_salidas(an, S, focos, n, sep=3.0, r=random.Random(3)):
    c = np.argwhere(an); x, z = XX[an], ZZ[an]; o = []
    d = np.min([np.hypot(x - a, z - b) for a, b in focos], 0)
    for k in np.argsort(d + np.array([r.random() * 3 for _ in d])):
        if all(math.hypot(x[k] - a, z[k] - b) >= sep for a, b in o) and an[c[k][0] - 1:c[k][0] + 2, c[k][1] - 1:c[k][1] + 2].all(): o.append((float(x[k]), float(z[k])))
        if len(o) >= n: break
    return o
def lejanas(an, n, evita=None):
    x, z = XX[an], ZZ[an]; k = np.argmin(x + z); o = [(float(x[k]), float(z[k]))]; d = np.hypot(x - x[k], z - z[k])
    while len(o) < n: k = int(np.argmax(d)); o.append((float(x[k]), float(z[k]))); d = np.minimum(d, np.hypot(x - x[k], z - z[k]))
    return o
