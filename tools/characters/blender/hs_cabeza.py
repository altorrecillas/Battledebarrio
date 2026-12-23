# Battle de Barrio - cabezas de los soldados (ronda 3). Numpy puro salvo la etapa de Blender (diezmado y exportación).
#
# Base: malla hm08 de MakeHuman (CC0) deformada por hs_body.Data con las 6 caras de CARAS. Encima, un esculpido propio en
# «espacio canónico» (la cabeza común sin deformar): cada rasgo (surcos, bolsas, tendones, nuez, cicatrices…) se define una
# vez por puntos y anchos en metros y se aplica a lo largo de la normal de cada cara, con pesos y asimetría por personaje.
#   malla fina (3 niveles de Catmull-Clark, 274k caras, ~0,6 mm)  → normales, oclusión, curvatura y grosor por téxel
#   malla del juego (~11k triángulos)                             → diezmada desde el nivel 1 con más densidad en la cara
# Ejes de Blender: Z arriba, la cara mira a -Y, +X = izquierda del personaje, metros.
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hs_malla as HM
import hs_fields as HF

sst = HF.smoothstep


def lr(key, l, r=None):
    return {key.format(s='l'): l, key.format(s='r'): l if r is None else r}


# ------------------------------------------------------------------------------------------------ personajes
# race/mods: targets de MakeHuman (solo cabeza). s: intensidades del esculpido propio. Inventados: ninguno copia a nadie.
CARAS = {
    # 34 años, mediterráneo, cuello ancho, nariz rota y desviada, mandíbula cuadrada, barba corta cerrada, cicatriz en la ceja
    'f1': dict(
        race={'caucasian': 0.8, 'african': 0.12, 'asian': 0.08},
        mods={'head/head-square': 0.35, 'head/head-age-incr|decr': 0.25, 'chin/chin-width-incr|decr': 0.55,
              'chin/chin-prominent-incr|decr': 0.35, 'chin/chin-bones-incr|decr': 0.6, 'nose/nose-hump-incr|decr': 0.7,
              'nose/nose-width1-incr|decr': 0.45, 'nose/nose-width2-incr|decr': 0.4, 'nose/nose-trans-in|out': 0.22,
              'nose/nose-volume-incr|decr': 0.25, 'nose/nose-point-width-incr|decr': 0.3,
              'eyebrows/eyebrows-trans-down|up': 0.4, 'eyebrows/eyebrows-trans-forward|backward': 0.5,
              'mouth/mouth-upperlip-volume-incr|decr': -0.25, 'mouth/mouth-scale-horiz-incr|decr': 0.25,
              'neck/neck-scale-horiz-incr|decr': 0.35, **lr('cheek/{s}-cheek-bones-incr|decr', 0.35, 0.25),
              **lr('cheek/{s}-cheek-inner-decr|incr', 0.3, 0.42), **lr('eyes/{s}-eye-height2-incr|decr', 0.18, 0.05),
              **lr('eyes/{s}-eye-trans-up|down', 0.0, 0.12), **lr('eyes/{s}-eye-scale-incr|decr', 0.15)},
        s=dict(frente=0.55, glabela=0.9, gallo=0.5, bolsa=0.45, nasog=0.7, marion=0.35, ceja=1.0, pomulo=0.5, hueco=0.8,
               masetero=1.1, sien=0.7, scm=1.0, nuez=0.9, filtrum=0.8, cuello=0.4, venas=0.6, asim=0.9, parpado=0.5,
               cicatriz='ceja')),
    # 29 años, ascendencia subsahariana, enjuto, pómulos altos, nariz aplastada de boxeador, cabeza afeitada, perilla corta
    'f2': dict(
        race={'african': 0.95, 'caucasian': 0.05},
        mods={'head/head-diamond': 0.12, 'head/head-fat-decr|incr': 0.45, 'nose/nose-flaring-incr|decr': 0.35,
              'nose/nose-compression-compress|uncompress': 0.3, 'nose/nose-point-width-incr|decr': 0.35,
              'nose/nose-width2-incr|decr': 0.3, 'chin/chin-prognathism-incr|decr': 0.15, 'chin/chin-width-incr|decr': 0.35,
              'chin/chin-height-incr|decr': 0.2, 'mouth/mouth-scale-horiz-incr|decr': 0.2,
              'mouth/mouth-lowerlip-volume-incr|decr': 0.15, 'forehead/forehead-nubian-incr|decr': 0.3,
              'neck/neck-scale-horiz-incr|decr': 0.2, **lr('cheek/{s}-cheek-bones-incr|decr', 0.65, 0.55),
              **lr('cheek/{s}-cheek-inner-decr|incr', 0.55, 0.45), **lr('eyes/{s}-eye-height2-incr|decr', 0.1, 0.2),
              **lr('eyes/{s}-eye-corner2-up|down', 0.2, 0.1)},
        s=dict(frente=0.35, glabela=0.55, gallo=0.25, bolsa=0.35, nasog=0.5, marion=0.15, ceja=0.8, pomulo=0.9, hueco=1.1,
               masetero=1.0, sien=1.0, scm=1.2, nuez=1.1, filtrum=1.0, cuello=0.3, venas=0.9, asim=0.7, parpado=0.4,
               cicatriz='labio')),
    # 23 años, asiático oriental, cara ancha y joven, pómulos anchos, algo de acné, ojeras de no dormir, pintura de camuflaje
    'f3': dict(
        race={'asian': 0.95, 'caucasian': 0.05},
        mods={'head/head-round': 0.3, 'head/head-square': 0.2, 'chin/chin-width-incr|decr': 0.3, 'chin/chin-bones-incr|decr': 0.35,
              'nose/nose-scale-horiz-incr|decr': 0.1, 'nose/nose-point-width-incr|decr': 0.25,
              'nose/nose-scale-depth-incr|decr': 0.15, 'eyebrows/eyebrows-angle-up|down': 0.25,
              'eyebrows/eyebrows-trans-forward|backward': 0.25, 'mouth/mouth-scale-horiz-incr|decr': 0.12,
              'neck/neck-scale-horiz-incr|decr': 0.15, **lr('cheek/{s}-cheek-bones-incr|decr', 0.55, 0.45),
              **lr('cheek/{s}-cheek-volume-incr|decr', 0.15, 0.2), **lr('eyes/{s}-eye-epicanthus-in|out', 0.35, 0.3),
              **lr('eyes/{s}-eye-height2-incr|decr', 0.1, 0.0), **lr('eyes/{s}-eye-corner2-up|down', 0.25, 0.3)},
        s=dict(frente=0.12, glabela=0.35, gallo=0.08, bolsa=0.55, nasog=0.3, marion=0.05, ceja=0.45, pomulo=0.5, hueco=0.25,
               masetero=0.8, sien=0.35, scm=0.8, nuez=0.75, filtrum=0.9, cuello=0.2, venas=0.25, asim=0.6, parpado=0.2,
               cicatriz=None)),
    # 52 años, curtido: párpados caídos, bolsas, surcos hondos, nariz gruesa y torcida, barba canosa cerrada, manchas de sol
    'f4': dict(
        race={'caucasian': 0.97, 'asian': 0.03},
        mods={'head/head-rectangular': 0.4, 'head/head-age-incr|decr': 0.8, 'chin/chin-cleft-incr|decr': 0.35,
              'chin/chin-width-incr|decr': 0.2, 'nose/nose-volume-incr|decr': 0.5, 'nose/nose-point-width-incr|decr': 0.55,
              'nose/nose-hump-incr|decr': 0.35, 'nose/nose-point-down|up': 0.35, 'nose/nose-trans-out|in': 0.18,
              'nose/nose-scale-depth-incr|decr': 0.25, 'forehead/forehead-temple-decr|incr': 0.4,
              'forehead/forehead-scale-vert-incr|decr': 0.2, 'mouth/mouth-upperlip-volume-decr|incr': 0.5,
              'mouth/mouth-lowerlip-volume-decr|incr': 0.3, 'mouth/mouth-angles-down|up': 0.35,
              'eyebrows/eyebrows-trans-down|up': 0.35, 'neck/neck-double-incr|decr': 0.3,
              **lr('cheek/{s}-cheek-trans-down|up', 0.35, 0.45), **lr('cheek/{s}-cheek-inner-decr|incr', 0.3, 0.3),
              **lr('eyes/{s}-eye-bag-incr|decr', 0.5, 0.6), **lr('eyes/{s}-eye-eyefold-down|up', 0.4, 0.55),
              **lr('eyes/{s}-eye-corner2-down|up', 0.4, 0.5), **lr('eyes/{s}-eye-height2-incr|decr', 0.15, 0.0)},
        s=dict(frente=1.25, glabela=1.15, gallo=1.25, bolsa=1.2, nasog=1.2, marion=1.0, ceja=0.8, pomulo=0.6, hueco=0.7,
               masetero=0.7, sien=1.1, scm=1.15, nuez=1.0, filtrum=0.55, cuello=1.2, venas=1.0, asim=1.1, parpado=1.2,
               cicatriz=None)),
    # 40 años, levantino, afilado: nariz larga y aguileña, mejillas hundidas, ojos hondos con ojeras, barba recortada
    'f5': dict(
        race={'caucasian': 0.72, 'african': 0.2, 'asian': 0.08},
        mods={'head/head-oval': 0.45, 'head/head-fat-decr|incr': 0.7, 'head/head-age-incr|decr': 0.4,
              'nose/nose-hump-incr|decr': 0.8, 'nose/nose-curve-convex|concave': 0.3, 'nose/nose-point-down|up': 0.35,
              'nose/nose-scale-vert-incr|decr': 0.2, 'nose/nose-scale-depth-incr|decr': 0.12,
              'nose/nose-width2-decr|incr': 0.2, 'chin/chin-height-incr|decr': 0.3, 'chin/chin-triangle': 0.35,
              'chin/chin-prominent-incr|decr': 0.25, 'eyebrows/eyebrows-trans-down|up': 0.5,
              'eyebrows/eyebrows-trans-forward|backward': 0.6, 'mouth/mouth-scale-horiz-incr|decr': -0.05,
              'mouth/mouth-upperlip-volume-decr|incr': 0.25, **lr('cheek/{s}-cheek-bones-incr|decr', 0.45, 0.55),
              **lr('cheek/{s}-cheek-inner-decr|incr', 0.8, 0.7), **lr('eyes/{s}-eye-push1-in|out', 0.35, 0.4),
              **lr('eyes/{s}-eye-height2-incr|decr', 0.22, 0.12)},
        s=dict(frente=0.8, glabela=1.0, gallo=0.75, bolsa=0.9, nasog=1.05, marion=0.6, ceja=1.1, pomulo=1.0, hueco=1.5,
               masetero=0.6, sien=1.3, scm=1.35, nuez=1.35, filtrum=0.7, cuello=0.6, venas=1.1, asim=1.0, parpado=0.7,
               cicatriz=None)),
    # 36 años, nórdico, corpulento: cara llena y colorada, pecas, nariz ancha, papada, cejas rubias, sin afeitar, corte viejo
    'f6': dict(
        race={'caucasian': 1.0},
        mods={'head/head-square': 0.3, 'head/head-fat-incr|decr': 0.45, 'nose/nose-scale-horiz-incr|decr': 0.35,
              'nose/nose-point-up|down': 0.3, 'nose/nose-point-width-incr|decr': 0.45, 'nose/nose-volume-incr|decr': 0.2,
              'nose/nose-nostrils-width-incr|decr': 0.3, 'chin/chin-width-incr|decr': 0.4, 'chin/chin-cleft-incr|decr': 0.5,
              'neck/neck-double-incr|decr': 0.35, 'neck/neck-scale-horiz-incr|decr': 0.5,
              'mouth/mouth-scale-horiz-incr|decr': -0.05, 'mouth/mouth-lowerlip-volume-incr|decr': 0.15,
              'forehead/forehead-trans-forward|backward': 0.2, **lr('cheek/{s}-cheek-volume-incr|decr', 0.4, 0.5),
              **lr('eyes/{s}-eye-height2-incr|decr', 0.0, 0.12), **lr('eyes/{s}-eye-bag-incr|decr', 0.25, 0.2)},
        s=dict(frente=0.5, glabela=0.6, gallo=0.6, bolsa=0.7, nasog=0.6, marion=0.4, ceja=0.6, pomulo=0.2, hueco=0.0,
               masetero=0.8, sien=0.2, scm=0.6, nuez=0.6, filtrum=0.6, cuello=0.8, venas=0.35, asim=0.8, parpado=0.6,
               cicatriz='menton')),
}


# ------------------------------------------------------------------------------------------------ esculpido
class Lienzo:
    """Malla canónica fina con utilidades para definir rasgos por curvas sobre la piel."""

    def __init__(self, P0, N0):
        self.P, self.N = P0, N0
        self.x, self.y, self.z = P0[:, 0], P0[:, 1], P0[:, 2]
        self.front = np.nonzero((self.y < -0.085) & (N0[:, 1] < 0.15))[0]

    def piel(self, xz):
        """Puntos (x, z) vistos de frente → puntos 3D sobre la piel canónica."""
        Q = self.P[self.front]
        out = []
        for x, z in xz:
            d = np.hypot(Q[:, 0] - x, Q[:, 2] - z)
            k = np.nonzero(d < d.min() + 0.0012)[0]
            k = k[Q[k, 1] < Q[k, 1].min() + 0.006]
            out.append(Q[k[np.argmin(d[k])]])
        return np.array(out)

    @staticmethod
    def curva(pts, n=24):
        """Catmull-Rom por los puntos dados."""
        p = np.asarray(pts, dtype=np.float64)
        q = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
        t = np.linspace(0, len(p) - 1, n)
        i = np.minimum(t.astype(int), len(p) - 2)
        u = (t - i)[:, None]
        a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
        return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)

    def coord(self, pts, radio, n=24):
        """(índices, d con signo, t 0..1) respecto a una curva 3D; signo + a la izquierda del avance vista desde fuera."""
        C = self.curva(pts, n)
        lo, hi = C.min(0) - radio, C.max(0) + radio
        k = np.nonzero(((self.P > lo) & (self.P < hi)).all(1))[0]
        if len(k) == 0:
            return k, np.zeros(0), np.zeros(0)
        Q = self.P[k]
        a, b = C[:-1], C[1:]
        ab = b - a
        L2 = np.maximum((ab ** 2).sum(1), 1e-14)
        best = np.full(len(k), 9.0)
        dd = np.zeros(len(k))
        tt = np.zeros(len(k))
        for i in range(len(a)):
            t = np.clip(((Q - a[i]) @ ab[i]) / L2[i], 0, 1)
            e = Q - (a[i] + t[:, None] * ab[i])
            d = np.linalg.norm(e, axis=1)
            m = d < best
            if not m.any():
                continue
            best[m] = d[m]
            s = np.einsum('ij,ij->i', np.cross(self.N[k][m], ab[i][None]), e[m])
            dd[m] = np.where(s >= 0, d[m], -d[m])
            tt[m] = (i + t[m]) / len(a)
        keep = best < radio
        return k[keep], dd[keep], tt[keep]

    def surco(self, H, pts, prof, ancho, labio=0.0, lado=0, punta=(0.15, 0.2), ruido=0.0, semilla=0, afila=1.0):
        """Surco de profundidad prof (m) y semiancho ancho (m). labio: bulto a los lados (fracción de prof);
        lado ±1: el bulto solo a ese lado de la curva (pliegue que cuelga)."""
        k, d, t = self.coord(pts, ancho * 7)
        if len(k) == 0:
            return
        w = sst(0, max(punta[0], 1e-3), t) * sst(1, 1 - max(punta[1], 1e-3), t)
        if ruido:
            w = w * (1 - ruido + 2 * ruido * HF.vnoise3(self.P[k], 110.0, 900 + semilla))
        a = np.abs(d) / ancho
        h = -np.exp(-a ** (2 * afila))
        if labio:
            b = np.exp(-((np.abs(d) - 2.1 * ancho) / (1.35 * ancho)) ** 2)
            if lado:
                b = b * sst(-0.4 * ancho, 0.8 * ancho, d * lado) * 1.0
            h = h + labio * b
        H[k] += prof * w * h

    def cordon(self, H, pts, alto, ancho, punta=(0.15, 0.15)):
        k, d, t = self.coord(pts, ancho * 3.2)
        if len(k):
            H[k] += alto * np.exp(-(d / ancho) ** 2) * sst(0, max(punta[0], 1e-3), t) * sst(1, 1 - max(punta[1], 1e-3), t)

    def bulto(self, H, c, r, alto):
        """Gauss elipsoidal en 3D; c centro, r (rx, ry, rz)."""
        q = (self.P - np.asarray(c)) / np.asarray(r)
        d2 = (q ** 2).sum(1)
        k = d2 < 9
        H[k] += alto * np.exp(-d2[k])


def esculpe(L, spec, semilla):
    """Alturas (m, a lo largo de la normal) de los rasgos grandes y medianos de un personaje sobre la malla canónica fina."""
    s = spec['s']
    rg = np.random.default_rng(1000 + semilla)
    H = np.zeros(len(L.P))
    asi = s['asim']

    def var(a=0.25):
        return 1 + asi * a * rg.uniform(-1, 1)

    for sg in (1.0, -1.0):                              # +1 izquierda del personaje, -1 derecha
        S = lambda pts: L.piel([(sg * x, z) for x, z in pts])
        lado = sg                                       # signo del lado «hacia fuera» en curvas que bajan
        # --- volúmenes óseos y musculares
        L.bulto(H, (sg * 0.024, -0.146, 1.6915), (0.017, 0.02, 0.0055), 0.0021 * s['ceja'] * var())
        L.bulto(H, (sg * 0.043, -0.128, 1.6895), (0.012, 0.02, 0.0065), 0.0013 * s['ceja'] * var())
        L.bulto(H, (sg * 0.031, -0.150, 1.7015), (0.016, 0.02, 0.0045), -0.0007 * s['ceja'])
        L.bulto(H, (sg * 0.053, -0.118, 1.6530), (0.017, 0.022, 0.0085), 0.0021 * s['pomulo'] * var())
        L.bulto(H, (sg * 0.050, -0.106, 1.6240), (0.018, 0.026, 0.0195), -0.0026 * s['hueco'] * var())
        L.bulto(H, (sg * 0.0625, -0.072, 1.6070), (0.02, 0.0155, 0.018), 0.0026 * s['masetero'] * var())
        L.bulto(H, (sg * 0.058, -0.094, 1.6010), (0.02, 0.0055, 0.018), -0.0010 * s['masetero'])
        L.bulto(H, (sg * 0.066, -0.098, 1.7060), (0.024, 0.0190, 0.019), -0.0018 * s['sien'] * var())
        L.bulto(H, (sg * 0.054, -0.088, 1.5830), (0.03, 0.028, 0.006), 0.0011 * s['masetero'])          # filo de la mandíbula
        # --- órbita: hundido entre ceja y párpado, canto interno
        L.bulto(H, (sg * 0.0185, -0.142, 1.6830), (0.0065, 0.012, 0.0055), -0.0013 * (0.5 + 0.5 * s['ceja']))
        L.surco(H, S([(0.0195, 1.6815), (0.0255, 1.6862), (0.034, 1.6872), (0.0425, 1.6838), (0.0475, 1.6795)]),
                0.0007 * (0.6 + 0.7 * s['parpado']) * var(), 0.0010, labio=0.9 + 0.9 * s['parpado'], lado=-lado, punta=(0.1, 0.2))
        # párpado caído por fuera
        L.bulto(H, (sg * 0.0445, -0.132, 1.6845), (0.0075, 0.014, 0.0045), 0.0014 * s['parpado'] * var())
        # --- bolsa y surco lagrimal
        L.bulto(H, (sg * 0.032, -0.141, 1.6655), (0.0125, 0.014, 0.0038), 0.0013 * s['bolsa'] * var())
        L.surco(H, S([(0.0185, 1.6725), (0.0212, 1.6660), (0.0268, 1.6605), (0.0345, 1.6588), (0.0425, 1.6618)]),
                0.0012 * s['bolsa'] * var(), 0.0019, labio=0.35, punta=(0.12, 0.35), ruido=0.15, semilla=1)
        L.surco(H, S([(0.0215, 1.6692), (0.029, 1.6662), (0.0375, 1.6668), (0.0445, 1.6700)]),
                0.00035 * (0.35 + s['bolsa']) * var(), 0.0007, labio=0.5, punta=(0.2, 0.3), ruido=0.3, semilla=2)
        L.surco(H, S([(0.0245, 1.6708), (0.0315, 1.6695), (0.0395, 1.6708)]),
                0.00018 * (0.4 + s['bolsa']), 0.0005, labio=0.5, punta=(0.25, 0.3), ruido=0.4, semilla=3)
        # --- patas de gallo
        for a, le, pr in ((38, 0.013, 0.7), (14, 0.017, 1.0), (-8, 0.017, 0.95), (-31, 0.014, 0.75), (-52, 0.010, 0.45)):
            a = np.radians(a + 5 * asi * rg.uniform(-1, 1))
            x0, z0 = 0.0478, 1.6768
            pts = [(x0 + np.cos(a) * r, z0 + np.sin(a) * r - 0.0012 * (r / le) ** 2) for r in (0.0015, le * 0.35, le * 0.7, le)]
            L.surco(H, S(pts), 0.00050 * pr * s['gallo'] * var(0.4), 0.0008, labio=0.55, punta=(0.2, 0.5), ruido=0.3, semilla=int(a * 9) + 40)
        # --- nasogeniano: mejilla que cae sobre el labio
        L.surco(H, S([(0.0168, 1.6418), (0.0205, 1.6365), (0.0247, 1.6268), (0.0290, 1.6160), (0.0312, 1.6050)]),
                0.0017 * s['nasog'] * var(), 0.0022, labio=0.55, lado=lado, punta=(0.05, 0.45), ruido=0.1, semilla=5)
        L.bulto(H, (sg * 0.0345, -0.137, 1.6260), (0.0085, 0.014, 0.012), 0.0012 * s['nasog'] * var())
        # surco del ala de la nariz
        L.surco(H, S([(0.0125, 1.6455), (0.0163, 1.6418), (0.0180, 1.6370), (0.0168, 1.6318)]), 0.0008, 0.0011, labio=0.3,
                punta=(0.25, 0.25))
        # --- comisura y marioneta
        L.surco(H, S([(0.0232, 1.6052), (0.0262, 1.6012), (0.0275, 1.5935), (0.0262, 1.5850)]), 0.0012 * s['marion'] * var(), 0.0015,
                labio=0.5, lado=lado, punta=(0.1, 0.5), ruido=0.2, semilla=6)
        L.bulto(H, (sg * 0.0262, -0.141, 1.6045), (0.0035, 0.01, 0.0042), 0.0009)                      # nódulo de la comisura
        # --- filtrum
        L.cordon(H, S([(0.0042, 1.6290), (0.0046, 1.6240), (0.0056, 1.6188)]), 0.00050 * s['filtrum'] * var(), 0.0014, punta=(0.35, 0.2))
        # --- glabela
        u = asi * rg.uniform(-0.002, 0.002)
        L.surco(H, S([(0.0085, 1.7060 + u), (0.0066, 1.6990 + u), (0.0063, 1.6935), (0.0078, 1.6885)]), 0.00080 * s['glabela'] * var(0.6), 0.0013,
                labio=0.3, punta=(0.45, 0.45), ruido=0.15, semilla=7 + int(sg))
        # --- cuello: esternocleidomastoideo con sus dos cabezas y la vena yugular externa
        A = np.array([[sg * 0.0585, -0.026, 1.6170], [sg * 0.0560, -0.040, 1.5960], [sg * 0.0475, -0.056, 1.5700],
                      [sg * 0.0350, -0.072, 1.5480], [sg * 0.0200, -0.086, 1.5250], [sg * 0.0110, -0.094, 1.5050]])
        L.cordon(H, A, 0.0024 * s['scm'] * var(0.2), 0.0088, punta=(0.4, 0.02))
        L.cordon(H, A + np.array([-sg * 0.0150, 0.0, 0.002]), -0.0011 * s['scm'], 0.0075, punta=(0.45, 0.02))
        V = A[1:5] + np.array([sg * 0.004, 0.019, 0.002])
        L.cordon(H, V, 0.0008 * s['venas'] * (1.0 if sg > 0 else 0.6), 0.0018, punta=(0.2, 0.2))
        # vena de la sien
        v0 = np.array([[sg * 0.0665, -0.088, 1.690], [sg * 0.0640, -0.100, 1.700], [sg * 0.0655, -0.099, 1.711], [sg * 0.0600, -0.111, 1.722],
                       [sg * 0.0560, -0.115, 1.735]])
        L.cordon(H, v0 + rg.uniform(-0.0015, 0.0015, v0.shape), 0.0006 * s['venas'] * var(0.5), 0.0013, punta=(0.3, 0.4))
        # oreja: canal bajo el antihélix y trago marcados (el modelo base los trae suaves)
    # --- centro
    for x, z, d in ((-0.013, 0.0, 1.0), (0.013, 0.0, 1.0)):
        pass
    L.surco(H, L.piel([(-0.0070, 1.6822), (0.0, 1.6802), (0.0070, 1.6822)]), 0.00045 * s['glabela'], 0.0011, labio=0.3, punta=(0.4, 0.4))
    L.surco(H, L.piel([(-0.015, 1.5868), (-0.006, 1.5905), (0.006, 1.5905), (0.015, 1.5868)]), 0.0010, 0.0024, labio=0.25, punta=(0.35, 0.35))
    # frente: 4 arrugas onduladas y rotas que no llegan a las sienes
    for i, (z0, pr) in enumerate(((1.7075, 0.75), (1.7150, 1.0), (1.7228, 1.0), (1.7312, 0.7))):
        xs = np.linspace(-0.041 - 0.004 * rg.uniform(), 0.041 + 0.004 * rg.uniform(), 9) * rg.uniform(0.7, 1.05)
        dz = 0.0016 * np.cos(xs / 0.041 * np.pi) - 0.0030 * (np.abs(xs) / 0.041) ** 2 + rg.uniform(-0.0009, 0.0009, 9)
        z0 = z0 + rg.uniform(-0.0014, 0.0014)
        L.surco(H, L.piel(np.stack([xs, z0 + dz], 1)), 0.00050 * pr * s['frente'], 0.0012, labio=0.6, punta=(0.25, 0.25), ruido=0.35,
                semilla=20 + i)
    # nuez y pliegues del cuello
    L.bulto(H, (0.0, -0.092, 1.5475), (0.0085, 0.02, 0.0085), 0.0056 * s['nuez'])
    L.bulto(H, (0.0, -0.090, 1.5300), (0.0100, 0.02, 0.0070), 0.0020 * s['nuez'])
    for z0, pr in ((1.5590, 1.0), (1.5410, 0.8)):
        a = np.radians(np.linspace(-62, 62, 9))
        pts = np.stack([0.056 * np.sin(a), -0.036 - 0.056 * np.cos(a), z0 + 0.010 * (1 - np.cos(a)) + rg.uniform(-0.001, 0.001, 9)], 1)
        L.surco(H, proyecta(L, pts), 0.0009 * pr * s['cuello'], 0.0014, labio=0.5, punta=(0.25, 0.25), ruido=0.3, semilla=int(z0 * 100))
    for z0 in (1.6060, 1.5890):                         # pliegues de la nuca
        a = np.radians(np.linspace(-38, 38, 7))
        pts = np.stack([0.056 * np.sin(a), -0.030 + 0.056 * np.cos(a), z0 + rg.uniform(-0.001, 0.001, 7)], 1)
        L.surco(H, proyecta(L, pts), 0.0014 * s['cuello'], 0.0020, labio=0.7, punta=(0.25, 0.25), ruido=0.2, semilla=int(z0 * 100))
    # borde del bermellón: filete claro que perfila el labio
    # irregularidad general de la piel (nada es perfectamente liso ni simétrico)
    nz = HF.fbm3(L.P, 38.0, 2, 300 + semilla) - 0.5
    H += nz * 0.0007 * asi * cara_mask(L)
    H += (HF.fbm3(L.P, 120.0, 2, 310 + semilla) - 0.5) * 0.00035 * cara_mask(L) * (0.5 + 0.5 * s['bolsa'])
    # cicatrices: hendidura con borde
    if s.get('cicatriz') == 'ceja':
        L.surco(H, L.piel([(-0.0405, 1.7020), (-0.0385, 1.6945), (-0.0372, 1.6880)]), 0.0009, 0.0009, labio=0.7, punta=(0.2, 0.1), ruido=0.2)
        L.surco(H, L.piel([(-0.0385, 1.6610), (-0.0402, 1.6530), (-0.0440, 1.6440)]), 0.0006, 0.0008, labio=0.7, punta=(0.1, 0.4), ruido=0.2)
    elif s.get('cicatriz') == 'labio':
        L.surco(H, L.piel([(0.0130, 1.6275), (0.0122, 1.6215), (0.0132, 1.6155), (0.0128, 1.6100)]), 0.0008, 0.0009, labio=0.7,
                punta=(0.2, 0.15), ruido=0.2)
    elif s.get('cicatriz') == 'menton':
        L.surco(H, L.piel([(0.0060, 1.5760), (0.0115, 1.5735), (0.0165, 1.5745)]), 0.0008, 0.0009, labio=0.7, punta=(0.2, 0.2), ruido=0.2)
    return H


def proyecta(L, pts):
    """Puntos 3D aproximados → punto más cercano de la piel canónica."""
    return np.array([L.P[np.argmin(((L.P - p) ** 2).sum(1))] for p in pts])


def cara_mask(L):
    """1 en la cara, 0 en el cuero cabelludo y la nuca."""
    return sst(-0.055, -0.095, L.y) * sst(1.745, 1.725, L.z)


# ------------------------------------------------------------------------------------------------ construcción
class Cabezas:
    """Mallas finas de las 6 caras sobre la topología común. D: hs_body.Data construida con CARAS (campo 'faces')."""
    BAJA = 0.030                                        # cuánto baja el cuello por debajo de la línea antigua (dentro de la ropa)

    def __init__(self, D, niveles=3, caras=None):
        self.D = D
        B = D.B
        sel = [fi for fi in D.body_faces if D.zz[B.fv[fi]].min() > D.neck_z - self.BAJA]
        q = np.array([B.fv[i] for i in sel])
        self.vi = np.unique(q)                          # vértice hm08 de cada vértice base
        m = np.full(len(D.co), -1)
        m[self.vi] = np.arange(len(self.vi))
        self.q = m[q]
        self.ft = np.array([B.ft[i] for i in sel])
        self.zonas(self.ft, B.vt)
        # fuera las cuencas (nunca se ven); la boca se queda entera: al gritar se ve el fondo
        ok = self.zona != 2
        self.q, self.ft, self.zona, self.isla = self.q[ok], self.ft[ok], self.zona[ok], self.isla[ok]
        us = np.unique(self.q)
        m = np.full(len(self.vi), -1)
        m[us] = np.arange(len(us))
        self.vi, self.q = self.vi[us], m[self.q]
        self.topo = [HM.Topo(self.q, len(self.vi))]
        self.lift = []
        for _ in range(niveles):
            T, l = self.topo[-1].subdiv()
            self.topo.append(T)
            self.lift.append(l)
        self.P0 = self.sube(D.co[self.vi])
        self.tr, self.tr_f = self.topo[-1].tris()
        self.N0 = HM.vnormals(self.P0, self.tr)
        self.lienzo = Lienzo(self.P0, self.N0)
        self.caras = {}
        for i, fid in enumerate(caras or D.faces):
            self.caras[fid] = self.cara(fid, i)

    def sube(self, X, liso=True):
        for l in self.lift:
            X = l(X, liso)
        return X

    def zonas(self, ft, vt):
        """Zona de cada cara base por isla UV de MakeHuman: 0 piel, 1 boca, 2 cuenca del ojo."""
        par = np.arange(len(vt))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for f in ft:
            r = find(f[0])
            for k in f[1:]:
                par[find(k)] = r
        lab = np.array([find(f[0]) for f in ft])
        c = vt[ft].mean(1)
        self.zona = np.zeros(len(ft), dtype=np.int64)
        self.isla = np.zeros(len(ft), dtype=np.int64)      # 0 cabeza, 1 cuello, 2 boca
        for l in np.unique(lab):
            s = lab == l
            uv = c[s].mean(0)
            if uv[1] < 0.15 and 0.75 < uv[0] < 0.93:
                self.zona[s] = 1
                self.isla[s] = 2
            elif uv[1] > 0.85:
                self.isla[s] = 1
            elif 0.54 < uv[1] < 0.64 and uv[0] < 0.16:
                self.zona[s] = 2

    def cierra_boca(self, a=0.0011):
        """La subdivisión encoge los labios y deja una rendija: se acercan hasta tocarse (menos en las comisuras)."""
        x, y, z = self.P0.T
        zl = 1.6047 - 1.2 * x ** 2
        w = sst(0.0245, 0.016, np.abs(x)) * sst(-0.128, -0.140, y)
        up = z > zl
        d = np.zeros_like(self.P0)
        d[:, 2] = w * np.where(up, -0.45 * a, a) * np.exp(-((z - zl) / 0.0055) ** 2)
        return d

    def cara(self, fid, i):
        D = self.D
        spec = CARAS[fid]
        # el cráneo que tapan cascos y gorras vuelve al común: el equipo se ajusta una sola vez
        co0, co = D.co[self.vi], D.faces[fid]['co'][self.vi]
        k = sst(1.712, 1.752, co0[:, 2] - 0.25 * np.clip(co0[:, 1] + 0.09, 0, 1) + 0.55 * np.clip(co0[:, 1] + 0.05, 0, 0.05))
        P = self.sube(co0 + (co - co0) * (1 - 0.88 * k)[:, None])
        P = P + self.cierra_boca()
        N = HM.vnormals(P, self.tr)
        H = esculpe(self.lienzo, spec, i)
        # nada de relieve en boca por dentro, cuencas ni base del cuello (que la comparten todas las caras)
        zv = np.zeros(len(self.vi))
        zv[np.unique(self.q[self.zona > 0])] = 1.0
        piel = 1 - np.clip(self.sube(zv, False), 0, 1)
        zz = self.P0[:, 2] - 0.3 * self.P0[:, 1]
        base = sst(D.neck_z - 0.004, D.neck_z + 0.030, zz)
        H = H * piel * base
        P = P + N * H[:, None]
        N = HM.vnormals(P, self.tr)
        return dict(P=P, N=N, H=H, spec=spec, piel=piel > 0.5)


# ------------------------------------------------------------------------------------------------ casilla del atlas
CASILLA = (1365.0, 2048.0)                              # px de cada cara en el atlas de 4096² (3 columnas x 2 filas)
RECT = dict(                                            # px (x0, y0, x1, y1), origen arriba a la izquierda
    piel=(8, 8, 1112, 1484), ojo=(1122, 10, 1352, 240), humedo=(1122, 248, 1352, 270), boca=(1122, 280, 1352, 560),
    dientes=(1122, 570, 1352, 700), lengua=(1122, 708, 1352, 860), cuello=(1122, 870, 1352, 1480),
    guante=(8, 1494, 1060, 2040), pelo=(1070, 1494, 1357, 2040))
# hoja de mechones dentro de RECT['pelo']: fila → (alto px, nº de dibujos)
MECHONES = dict(barba=(0, 130, 4), corta=(134, 96, 4), ceja=(234, 84, 4), pestana=(322, 66, 3), pelo=(392, 154, 4))
CLASE = dict(uniforme=0, piel=1, ojo=2, pelo=3, guante=4)


def a_uv(px):
    """px de la casilla (y hacia abajo) → uv locales de la casilla (v hacia arriba)."""
    px = np.asarray(px, dtype=np.float64)
    return np.stack([px[..., 0] / CASILLA[0], 1 - px[..., 1] / CASILLA[1]], -1)


def al_atlas(uv, cara, clase):
    """uv de casilla → uv del atlas de cabezas; la parte entera de u lleva la clase de material (1 piel, 2 ojo, 3 pelo, 4 guante)."""
    i = int(cara[1:]) - 1
    c, r = i % 3, i // 3
    return np.stack([clase + (c + uv[..., 0]) / 3.0, 1 - (r + 1 - uv[..., 1]) / 2.0], -1)


def mechon_rect(tipo, i):
    y, h, n = MECHONES[tipo]
    x0, y0, x1, _ = RECT['pelo']
    w = (x1 - x0) / n
    return x0 + w * i, y0 + y, x0 + w * (i + 1), y0 + y + h


def encaja(U, rect, giro=0.0, margen=2):
    """Coloca una isla en un rectángulo sin deformarla; devuelve px (y abajo) y la escala px/unidad."""
    c, s = np.cos(giro), np.sin(giro)
    V = U @ np.array([[c, s], [-s, c]])
    V = np.stack([V[:, 0], -V[:, 1]], 1)
    mn, mx = V.min(0), V.max(0)
    x0, y0, x1, y1 = rect
    k = min((x1 - x0 - 2 * margen) / (mx[0] - mn[0]), (y1 - y0 - 2 * margen) / (mx[1] - mn[1]))
    return (V - (mn + mx) / 2) * k + np.array([(x0 + x1) / 2, (y0 + y1) / 2]), k


def densidad(p):
    """Densidad UV deseada por punto canónico: cara y ojos mucho más que el cráneo tapado."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    g = lambda cx, cz, sx, sz: np.exp(-((x - cx) / sx) ** 2 - ((z - cz) / sz) ** 2) * (y < -0.09)
    cara = sst(-0.055, -0.105, y) * sst(1.545, 1.575, z) * sst(1.745, 1.715, z)
    d = 0.42 + 0.95 * cara + 0.5 * g(0.032, 1.676, 0.02, 0.014) + 0.35 * g(0.0, 1.605, 0.03, 0.018)
    oreja = np.exp(-((x - 0.088) / 0.02) ** 2 - ((y + 0.045) / 0.03) ** 2 - ((z - 1.66) / 0.04) ** 2)
    d = np.maximum(d, 0.95 * oreja)
    cuello = sst(1.60, 1.57, z) * sst(1.50, 1.53, z) * (0.5 + 0.25 * sst(0.02, -0.05, y))
    return np.maximum(d, cuello)


def desplegar(C, cache=None):
    """UV de casilla por esquina de cara base (F,4,2) (px). Isla de la cabeza y del cuello con ARAP; la boca, tal cual."""
    if cache and os.path.exists(cache):
        z = np.load(cache)
        if len(z['px']) == len(C.q):
            return z['px'], float(z['esc'])
    B = C.D.B
    P = C.D.co[C.vi]
    px = np.zeros((len(C.q), 4, 2))
    esc = 1.0
    ft = C.ft
    for nombre, sel in (('piel', C.isla == 0), ('cuello', C.isla == 1), ('boca', C.isla == 2)):
        f = ft[sel]
        q = C.q[sel]
        vt = np.unique(f)
        m = np.full(len(B.vt), -1)
        m[vt] = np.arange(len(vt))
        f2 = m[f]
        pv = np.zeros(len(vt), dtype=np.int64)
        pv[f2.ravel()] = q.ravel()
        U = B.vt[vt] - B.vt[vt].mean(0)
        if nombre != 'boca':
            T = HM.Topo(f2, len(vt))
            tr, _ = T.tris()
            p3 = P[pv]
            U, _ = HM.arap_membranas(p3, T, tr, U, densidad(p3[tr].mean(1)), iters=80,
                                     forma=lambda l: 0.55 if abs(p3[l].mean(0)[0]) < 0.01 else 0.6)
            print('  isla', nombre, len(vt), 'volteos', int(HM.flips(U, tr).sum()))
        r = RECT[nombre]
        best = None
        for g in ((0.0,) if nombre == 'piel' else (0.0, np.pi / 2)):
            V, k = encaja(U, r, g)
            if best is None or k > best[1]:
                best = (V, k)
        px[sel] = best[0][f2]
        if nombre == 'piel':
            esc = best[1]
    if cache:
        np.savez(cache, px=px, esc=esc)
    return px, esc


# ------------------------------------------------------------------------------------------------ huesos de la cara
# nombre, huesos del rig «default» de MPFB2 (CC0) cuyos pesos se suman, padre
HUESOS_CARA = [
    ('mandibula', ('jaw', 'tongue00', 'tongue01', 'tongue02', 'tongue03', 'tongue04', 'tongue05.L', 'tongue05.R', 'tongue06.L',
                   'tongue06.R', 'tongue07.L', 'tongue07.R', 'special04'), 'Head'),
    ('labio_inf', ('oris01', 'oris07.L', 'oris07.R'), 'mandibula'),
    ('labio_sup', ('oris05', 'oris03.L', 'oris03.R'), 'Head'),
    ('boca_l', ('levator05.L',), 'Head'), ('boca_r', ('levator05.R',), 'Head'),
    ('nariz_l', ('levator06.L',), 'Head'), ('nariz_r', ('levator06.R',), 'Head'),
    ('ceja_l', ('oculi01.L',), 'Head'), ('ceja_r', ('oculi01.R',), 'Head'),
    ('pomulo_l', ('risorius03.L',), 'Head'), ('pomulo_r', ('risorius03.R',), 'Head'),
]
PIVOTES = dict(mandibula=(0.0, -0.0560, 1.6440), labio_inf=(0.0, -0.1500, 1.5960), labio_sup=(0.0, -0.1530, 1.6150),
               boca_l=(0.0245, -0.1400, 1.6045), nariz_l=(0.0150, -0.1500, 1.6370), ceja_l=(0.0230, -0.1420, 1.6930),
               pomulo_l=(0.0480, -0.1180, 1.6400))


def anade_huesos(D):
    """Añade a hs_body.Data los huesos de expresión (hijos de Head, sin giro en reposo). En reposo nada cambia."""
    import mh_data as MD
    if 'mandibula' in D.bidx:
        return D
    wd = MD.load_weights('default')
    cols = []
    for name, src, padre in HUESOS_CARA:
        k = name[:-2] + '_l' if name.endswith('_r') else name
        c = np.array(PIVOTES[k])
        if name.endswith('_r'):
            c = c * np.array([-1, 1, 1])
        D.J[name] = (c, c + np.array([0.0, -0.015, 0.0]), 0.0, padre)
        D.bones.append(name)
        D.bidx[name] = len(D.bones) - 1
        D.parents[name] = padre
        col = np.zeros(len(D.W))
        for s in src:
            a = np.array(wd.get(s) or np.zeros((0, 2)), dtype=np.float64).reshape(-1, 2)
            col[a[:, 0].astype(np.int64)] += a[:, 1]
        cols.append(col)
    Cw = np.stack(cols, 1)
    # los párpados ya tienen su peso: lo de la cara se suma sin pasar de 1
    lib = 1 - np.clip(D.W[:, [D.bidx[b[0]] for b in D.FACE_BONES]].sum(1), 0, 1)
    tot = Cw.sum(1)
    Cw *= (np.minimum(tot, lib) / np.maximum(tot, 1e-9))[:, None]
    tot = np.minimum(tot, lib)
    cab = [i for b, i in D.bidx.items() if i < D.W.shape[1] and b not in [x[0] for x in D.FACE_BONES]]
    W = D.W.astype(np.float64).copy()
    s = W[:, cab].sum(1)
    W[:, cab] *= (np.maximum(s - tot, 0) / np.maximum(s, 1e-9))[:, None]
    D.W = np.concatenate([W, Cw], 1).astype(np.float32)
    print('huesos de expresión:', len(cols), 'vértices', int((tot > 0).sum()))
    return D


# ------------------------------------------------------------------------------------------------ pelo, ojos y dientes
PELO = {
    # barba: largo (m) por zona, cobertura 0..1; pelo: corte bajo casco/gorra; ceja: grosor, ángulo; canas 0..1
    'f1': dict(color='#241a13', canas=0.015, barba='cerrada', largo=0.0086, ceja=0.95, corte=0.0045, mella=True),
    'f2': dict(color='#0e0b0a', canas=0.0, barba='perilla', largo=0.0035, ceja=0.70, corte=0.0, mella=False),
    'f3': dict(color='#14100e', canas=0.0, barba=None, largo=0.0, ceja=0.65, corte=0.0050, mella=False),
    'f4': dict(color='#4a4038', canas=0.55, barba='cerrada', largo=0.0110, ceja=1.05, corte=0.0070, mella=False),
    'f5': dict(color='#17110d', canas=0.04, barba='cerrada', largo=0.0062, ceja=1.05, corte=0.0050, mella=False),
    'f6': dict(color='#5c3f29', canas=0.0, barba='rala', largo=0.0022, ceja=0.65, corte=0.0040, mella=False),
}


def zona_barba(P0, estilo='cerrada'):
    """Zona de barba (0..1) sobre la cabeza canónica: bigote, perilla, mejillas bajo la línea del pómulo, patillas, papada."""
    x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]
    phi = np.degrees(np.arctan2(x, -(y + 0.047)))
    ez, sn, st, ch = 1.6757, 1.6297, 1.6047, 1.5565
    top = np.interp(phi, [0, 8, 14, 20, 27, 40, 52, 62, 68, 74, 88, 96],
                    [sn - 0.0015, sn - 0.0020, sn - 0.0050, st + 0.0090, st + 0.0020, st + 0.0040, st + 0.0130, ez - 0.040, ez - 0.012, ez + 0.010,
                     ez + 0.012, ez + 0.012])
    top = top + HF.fbm3(P0, 160.0, 3, 41) * 0.0035
    ancho = np.interp(phi, [0, 12, 22, 60, 75], [0.0030, 0.0034, 0.0090, 0.0130, 0.0060])
    up = sst(top + 0.45 * ancho, top - ancho, z)
    bot = np.interp(phi, [0, 30, 60, 90, 100], [ch - 0.024, ch - 0.020, st - 0.052, st - 0.030, ez - 0.03])
    lo = sst(bot - 0.012, bot + 0.012, z + 0.10 * np.clip(-(y + 0.10), 0, 0.05))
    oreja = np.exp(-((x - 0.0915) / 0.022) ** 2 - ((y + 0.045) / 0.0175) ** 2 - ((z - 1.657) / 0.031) ** 2)
    det = sst(99, 90, phi) * (1 - sst(0.30, 0.5, oreja))
    labio = sst(0.85, 1.12, np.hypot(x / 0.0255, (z - (st + 0.0005)) / np.where(z > st, 0.0128, 0.0118)))
    labio = np.where(y < -0.125, labio, 1.0)
    m = up * lo * det * labio
    if estilo == 'perilla':
        g = np.maximum(sst(0.030, 0.021, x) * (z > 1.592) * (x > 0.0165), sst(0.024, 0.012, x) * (z <= 1.592))
        big = sst(0.031, 0.024, x) * (z > st + 0.006) * 0.8
        m = m * np.maximum(np.maximum(g, big), 0.12)
    elif estilo == 'rala':
        m = m * (0.55 + 0.45 * sst(0.055, 0.02, x))
    return m


def zona_pelo(P0):
    """Cuero cabelludo (0..1) por encima de la línea del pelo, sin orejas (canónico)."""
    x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]
    phi = np.degrees(np.arctan2(x, -(y + 0.047)))
    ez = 1.6757
    hl = np.interp(phi, [0, 22, 38, 60, 65, 68, 92, 110, 140, 180], [ez + 0.072, ez + 0.070, ez + 0.060, ez + 0.045, ez + 0.034, ez + 0.004,
                                                                    ez + 0.002, ez - 0.004, ez - 0.060, ez - 0.078])
    hl = hl + (HF.fbm3(P0, 120.0, 3, 42) - 0.5) * 0.008
    s = sst(hl - 0.004, hl + 0.007, z)
    oreja = np.exp(-((x - 0.0915) / 0.024) ** 2 - ((y + 0.046) / 0.021) ** 2 - ((z - 1.662) / 0.031) ** 2)
    return s * (1 - sst(0.35, 0.6, oreja))


def zona_ceja(P0, g=1.0, mella=False):
    """Ceja (0..1) en coordenadas canónicas: arco de la cabeza (dentro) a la cola (fuera)."""
    x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]
    zc = np.interp(x, [0.010, 0.018, 0.028, 0.038, 0.050, 0.054], [1.6905, 1.6915, 1.6945, 1.6965, 1.6920, 1.6895])
    h = np.interp(x, [0.0095, 0.013, 0.020, 0.034, 0.046, 0.0535], [0.0, 0.0042, 0.0048, 0.0040, 0.0024, 0.0003]) * g
    m = sst(1.15, 0.55, np.abs(z - zc) / np.maximum(h, 1e-5)) * (y < -0.10) * (h > 4e-4) * (x < 0.0535)
    if mella:
        m = m * (1 - (P0[:, 0] < 0) * np.exp(-((x - (0.0385 + 0.12 * (z - 1.6945))) / 0.0011) ** 2))
    return m


def flujo(P0, tipo):
    """Dirección en la que crece el pelo (sin proyectar a la piel)."""
    x, y, z = P0[:, 0], P0[:, 1], P0[:, 2]
    sg = np.sign(x) + (x == 0)
    a = np.abs(x)
    if tipo == 'ceja':
        k = sst(0.011, 0.027, a)[:, None]
        v = np.stack([sg * 0.25, 0 * x, np.ones_like(x)], 1) * (1 - k) + np.stack([sg, 0 * x, -0.12 - 5.0 * (a - 0.030)], 1) * k
    elif tipo == 'barba':
        big = sst(1.612, 1.618, z) * (a < 0.03) * (y < -0.12)
        v = np.stack([sg * (0.15 + 0.8 * big * sst(0.002, 0.012, a)), np.full_like(x, -0.10), -np.ones_like(x)], 1)
        bajo = sst(1.575, 1.560, z)
        v = v * (1 - bajo)[:, None] + np.stack([0 * x, np.full_like(x, -0.9), np.full_like(x, -0.45)], 1) * bajo[:, None]
    else:
        c = np.array([0.012, 0.012, 1.79])
        v = P0 - c
        v = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        lado = sst(0.035, 0.065, a)[:, None]
        v = v * (1 - 0.6 * lado) + np.array([0, 0.45, -0.75]) * 0.6 * lado
        v = v + np.array([0, 0, -0.6]) * sst(1.70, 1.64, z)[:, None]
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def puntos(P, tr, dens, n, rg, sep):
    """n puntos sobre la malla con densidad dens (por vértice) y separación mínima sep (dardos sobre rejilla)."""
    t = tr[dens[tr].max(1) > 0.02]
    a = 0.5 * np.linalg.norm(np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]]), axis=1) * dens[t].mean(1)
    k = rg.choice(len(t), size=n * 14, p=a / a.sum())
    b = rg.dirichlet((1, 1, 1), size=len(k))
    X = np.einsum('nk,nkc->nc', b, P[t[k]])
    G, out = {}, []
    for i, x in enumerate(X):
        c = tuple(np.floor(x / sep).astype(int))
        ok = True
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in G.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if ((X[j] - x) ** 2).sum() < sep * sep:
                            ok = False
        if ok:
            G.setdefault(c, []).append(i)
            out.append(i)
            if len(out) >= n:
                break
    out = np.array(out)
    v = t[k[out]]
    return v[np.arange(len(out)), b[out].argmax(1)]     # vértice fino más cercano de cada raíz


class Tarjetas:
    """Acumula tarjetas de pelo: posiciones, normales, uv px, vértice fino de la raíz (para los pesos)."""

    def __init__(self):
        self.P, self.N, self.U, self.R, self.F = [], [], [], [], []
        self.n = 0

    def pon(self, raiz, n, d, lado, largo, ancho, tilt, tipo, dib, seg=1, curva=0.0, flip=False, hunde=0.0006, vmax=1.0, nsk=None):
        """raíz 3D, normal de la piel n, dirección d (tangente), lado, medidas en m. curva: cuánto se tumba hacia la punta."""
        x0, y0, x1, y1 = mechon_rect(tipo, dib)
        x0, x1, y0, y1 = x0 + 1.5, x1 - 1.5, y0 + 1.5, y1 - 1.5
        if flip:
            x0, x1 = x1, x0
        p = raiz - n * hunde
        P, N, U = [], [], []
        a = tilt
        for s in range(seg + 1):
            t = s / seg
            eje = d * np.cos(a) + n * np.sin(a)
            nn = n * np.cos(a) - d * np.sin(a)
            w = ancho * (1.0 if s else 0.92)
            P += [p - lado * w / 2, p + lado * w / 2]
            nm = (nsk if nsk is not None else n) * 0.75 + nn * 0.35
            nm = nm / np.linalg.norm(nm)
            N += [nm - lado * 0.25, nm + lado * 0.25]
            yy = y1 + (y0 - y1) * t * vmax
            U += [(x0, yy), (x1, yy)]
            p = p + eje * largo / seg
            a = a - curva / seg
        b = self.n
        for s in range(seg):
            i = b + 2 * s
            # cara vista desde fuera de la piel
            self.F += [(i, i + 1, i + 3), (i, i + 3, i + 2)]
        self.P += P
        self.N += N
        self.U += U
        self.n += len(P)
        return len(P)

    def datos(self):
        N = np.array(self.N)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        return np.array(self.P), N, np.array(self.U, dtype=np.float64), np.array(self.F, dtype=np.int64), np.array(self.R, dtype=np.int64)


def tangente(v, n):
    v = v - (v * n).sum(-1, keepdims=True) * n
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def contorno_parpados(cara, c, R, nb=40):
    """Contorno de la abertura del ojo visto de frente: (ángulo, vértice fino) por sector; ángulo 0 = +X, pi/2 = arriba."""
    P = cara['P']
    d = P - c
    k = np.nonzero((d[:, 1] < -0.25 * R) & (np.linalg.norm(d, axis=1) < R + 0.0050) & (np.abs(d[:, 0]) < 0.019) & cara['piel'])[0]
    r = np.hypot(d[k, 0], d[k, 2])
    a = np.arctan2(d[k, 2], d[k, 0])
    out = []
    for i in range(nb):
        a0 = -np.pi + 2 * np.pi * (i + 0.5) / nb
        s = np.nonzero(np.abs((a - a0 + np.pi) % (2 * np.pi) - np.pi) < np.pi / nb * 1.3)[0]
        if len(s) == 0:
            continue
        j = s[np.argmin(r[s])]
        out.append((a0, k[j]))
    return out


def pelo_de(C, fid, ojos):
    """Tarjetas de cejas, pestañas, barba y pelo corto de una cara."""
    cara, L = C.caras[fid], C.lienzo
    P, N, P0 = cara['P'], cara['N'], C.P0
    cfg = PELO[fid]
    rg = np.random.default_rng(500 + int(fid[1:]))
    T = Tarjetas()
    solo = cara['piel']
    grupos = {}

    def siembra(nombre, dens, n, sep, tipo, dibs, fn):
        ini = len(T.F)
        dens = np.where(solo, dens, 0.0)
        fl = flujo(P0, {'corta': 'barba', 'pelo': 'pelo'}.get(tipo, tipo))
        for v in puntos(P, C.tr, dens, n, rg, sep):
            nn = N[v]
            d = tangente(fl[v][None], nn[None])[0]
            g = rg.normal(0, 0.22)
            la = np.cross(d, nn)
            d = d * np.cos(g) + la * np.sin(g)
            la = np.cross(d, nn)
            largo, ancho, tilt, seg, curva = fn(v, rg)
            m = T.pon(P[v], nn, d, la, largo, ancho, tilt, tipo, int(rg.integers(dibs)), seg, curva, bool(rg.integers(2)))
            T.R += [v] * m
        grupos[nombre] = (ini, len(T.F))
    # cejas: dos capas de mechones cortos y finos
    dc = zona_ceja(P0, cfg['ceja'], cfg['mella'])
    siembra('ceja', dc, int(150 * cfg['ceja']), 0.0020, 'ceja', 4,
            lambda v, r: (0.0060 * r.uniform(0.8, 1.15), 0.0050, r.uniform(0.16, 0.34), 1, 0.0))
    # barba
    if cfg['barba']:
        db = zona_barba(P0, cfg['barba'])
        lg = cfg['largo']
        x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]
        # más larga en la barbilla y el bigote, más corta en mejillas y patillas; se pela hacia el borde
        kl = 0.62 + 0.55 * sst(0.045, 0.012, x) * sst(1.600, 1.580, z) + 0.12 * sst(0.03, 0.01, x) * (z > 1.6)
        kl *= 0.55 + 0.45 * sst(0.15, 0.7, db)
        tipo = 'barba' if lg > 0.005 else 'corta'
        n, sep = {'cerrada': (1450, 0.0036), 'perilla': (480, 0.0034), 'rala': (640, 0.0042)}[cfg['barba']]
        if lg > 0.008:
            n, sep = 1000, 0.0046
        siembra('barba', np.where(db > 0.16, db, 0) ** 0.7, n, sep, tipo, 4,
                lambda v, r: (max(0.0028, lg * kl[v] * r.uniform(0.8, 1.2)), 0.0078 + 0.25 * lg, r.uniform(0.30, 0.60) if lg > 0.003 else r.uniform(0.25, 0.4),
                              2 if lg > 0.008 else 1, 0.35 if lg > 0.008 else 0.0))
    # pelo corto: solo lo que asoma bajo casco o gorra (sienes, nuca, patillas)
    if cfg['corte'] > 0:
        dp = zona_pelo(P0) * sst(1.745, 1.728, P0[:, 2] - 0.10 * np.clip(P0[:, 1], -0.12, 0.0)) * sst(-0.115, -0.095, P0[:, 1])
        lg = cfg['corte']
        siembra('pelo', dp, 880, 0.0041, 'pelo', 4,
                lambda v, r: (lg * r.uniform(1.0, 1.5) + 0.0060, 0.0094, r.uniform(0.12, 0.26), 1, 0.0))
    # pestañas en abanico desde el borde del párpado
    ini = len(T.F)
    for c, R in ojos:
        sg = np.sign(c[0])
        cont = contorno_parpados(cara, c, R, 44)
        for a, v in cont:
            arriba = np.sin(a) > 0.10
            abajo = np.sin(a) < -0.12
            if not (arriba or abajo):
                continue
            p = P[v]
            rad = p - c
            rad = rad / np.linalg.norm(rad)
            sal = np.array([np.cos(a) * 0.55, -1.0, 0.0])
            d = sal + np.array([0, 0, 0.30 if arriba else -0.55])
            d = d / np.linalg.norm(d)
            la = np.array([-np.sin(a), 0.0, np.cos(a)])
            la = la - (la @ d) * d
            la /= np.linalg.norm(la)
            if arriba:
                la = la if la[0] > 0 else -la
            else:
                la = la if la[0] < 0 else -la
            n = np.cross(la, d)
            lar = (0.0078 if arriba else 0.0042) * (0.75 + 0.35 * (np.cos(a) * sg > 0)) * rg.uniform(0.9, 1.1)
            m = T.pon(p, n, d, la, lar, 0.0034 if arriba else 0.0030, 0.0, 'pestana', int(rg.integers(3)), 2, -0.9 if arriba else 0.6,
                      bool(rg.integers(2)), hunde=-0.0001, nsk=-d * 0.3 + np.array([0, -1.0, 0.2]))
            T.R += [v] * m
    grupos['pestana'] = (ini, len(T.F))
    cara['grupos_pelo'] = grupos
    return T.datos()


IRIS_R, BULTO, TH_MAX = 0.0054, 0.0014, np.radians(98)


def esfera_ojo(D, fid, lado):
    """Centro y radio del globo ocular (esfera por mínimos cuadrados sobre el proxy de MakeHuman)."""
    p = np.asarray(D.faces[fid]['prox']['Eyes']['pos'])
    q = p[np.sign(p[:, 0]) == lado]
    s = np.linalg.lstsq(np.c_[2 * q, np.ones(len(q))], (q ** 2).sum(1), rcond=None)[0]
    return s[:3], float(np.sqrt(s[3] + (s[:3] ** 2).sum()))


def globo(c, R, seg=22, anillos=(0.0, 0.18, 0.36, 0.55, 0.75, 0.92, 1.0, 1.10, 1.45, 2.0, 2.8, 3.7)):
    """Ojo de una pieza: esclerótica + córnea abombada. UV: disco con el iris ampliado."""
    tl = np.arcsin(IRIS_R / R)
    P, U = [], []
    x0, y0, x1, y1 = RECT['ojo']
    cx, cy, rr = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - 3
    for a in anillos:
        th = min(a * tl, TH_MAX)
        r = R + BULTO * max(0.0, 1 - a * a)
        rho = (th / TH_MAX) ** 0.72 * rr
        for i in range(seg if a > 0 else 1):
            ph = 2 * np.pi * i / seg
            P.append((c[0] + r * np.sin(th) * np.cos(ph), c[1] - r * np.cos(th), c[2] + r * np.sin(th) * np.sin(ph)))
            U.append((cx + rho * np.cos(ph), cy - rho * np.sin(ph)))
    F = []
    for i in range(seg):
        F.append((0, 1 + i, 1 + (i + 1) % seg))
    for k in range(1, len(anillos) - 1):
        a, b = 1 + (k - 1) * seg, 1 + k * seg
        for i in range(seg):
            j = (i + 1) % seg
            F += [(a + i, b + i, b + j), (a + i, b + j, a + j)]
    P, F = np.array(P), np.array(F)
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if (n * (P[F].mean(1) - c)).sum() < 0:
        F = F[:, [0, 2, 1]]
    return P, HM.vnormals(P, F), np.array(U), F


def menisco(cara, c, R):
    """Hilo de lágrima sobre el párpado inferior y rincón rosado del lagrimal: tira fina entre párpado y globo."""
    cont = [(a, v) for a, v in contorno_parpados(cara, c, R, 44) if np.sin(a) < 0.25]
    cont.sort(key=lambda q: (q[0] + np.pi / 2 + np.pi) % (2 * np.pi))
    x0, y0, x1, y1 = RECT['humedo']
    P, N, U, V = [], [], [], []
    borde = np.array([cara['P'][v] for _, v in cont])
    for _ in range(3):                                          # el borde elegido vértice a vértice va a saltos: se alisa
        borde[1:-1] = 0.5 * borde[1:-1] + 0.25 * (borde[:-2] + borde[2:])
    for i, (a, v) in enumerate(cont):
        p = borde[i]
        out = np.array([np.cos(a), 0, np.sin(a)])
        q = p - c
        # sobre el globo, 0,7 mm hacia dentro
        r_in = np.hypot(q[0], q[2]) - 0.0007
        y = -np.sqrt(max(R * R - r_in * r_in, 0)) - 0.00012
        g = c + np.array([out[0] * r_in, y, out[2] * r_in])
        b = p + out * 0.0001 + np.array([0, -0.00005, 0])
        m = (g + b) / 2 + np.array([0, -0.00012, 0])
        nn = (g - c) / np.linalg.norm(g - c)
        t = i / max(len(cont) - 1, 1)
        for w, pt, nr in ((0.0, g, nn), (0.5, m, nn * 0.8 - out * 0.55), (1.0, b, nn * 0.6 - out * 0.8)):
            P.append(pt)
            N.append(nr / np.linalg.norm(nr))
            U.append((x0 + 2 + (x1 - x0 - 4) * t, y0 + 2 + (y1 - y0 - 4) * w))
            V.append(v)
    F = []
    for i in range(len(cont) - 1):
        for k in range(2):
            a = 3 * i + k
            F += [(a, a + 1, a + 4), (a, a + 4, a + 3)]
    P, F = np.array(P), np.array(F)
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if n[:, 1].sum() > 0:
        F = F[:, [0, 2, 1]]
    return P, np.array(N), np.array(U, dtype=np.float64), F, np.array(V)


def dientes(D, fid):
    """Arcadas (10 dientes por arriba y por abajo) y lengua a partir del proxy CC0 de MakeHuman, muy simplificadas.
    Devuelve P, N, U(px), F, hueso ('Head' o 'mandibula') por vértice."""
    import mh_data as MD
    clo = MD.Mhclo(os.path.join(MD.SYS, 'teeth', 'teeth_base', 'teeth_base.mhclo'))
    co = MD.mh_to_blender(clo.fit((D.faces[fid]['co'] - D.shift) @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]) * 10)) + D.shift
    o = clo.obj
    par = np.arange(len(o.v))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for f in o.fv:
        r = find(f[0])
        for k in f[1:]:
            par[find(k)] = r
    lab = np.array([find(i) for i in range(len(o.v))])
    piezas = [np.nonzero(lab == l)[0] for l in np.unique(lab)]
    piezas = [p for p in piezas if len(p) < 200]
    zc = np.array([co[p][:, 2].mean() for p in piezas])
    zm = 0.5 * (np.sort(zc)[:14].mean() + np.sort(zc)[14:].mean())
    P, U, F, H = [], [], [], []
    x0, y0, x1, y1 = RECT['dientes']
    for sup in (True, False):
        g = [p for p, z in zip(piezas, zc) if (z > zm) == sup]
        g.sort(key=lambda p: np.arctan2(co[p][:, 0].mean(), -(co[p][:, 1].mean() + 0.105)))
        g = g[2:-2]
        # cinta continua a lo largo del arco: los dientes comparten el borde con el vecino, así no hay huecos ni escalones al ver las muelas del otro lado
        nivel = np.median([co[p][:, 2].min() if sup else co[p][:, 2].max() for p in g])
        enc = nivel + (0.0085 if sup else -0.0085)
        C, T, FR, HW = [], [], [], []
        for p in g:
            q = co[p]
            c = q.mean(0) * np.array([1, 1, 0])
            w, V = np.linalg.eigh(np.cov((q - c)[:, :2].T))
            t = np.array([V[0, 1], V[1, 1], 0.0])
            # tangente del arco: la dirección principal del diente, orientada como el arco (de un lado al otro)
            T.append(t)
            C.append(c)
        C = np.array(C)
        for i, p in enumerate(g):
            a0, a1 = C[max(i - 1, 0)], C[min(i + 1, len(g) - 1)]
            t = (a1 - a0) / np.linalg.norm(a1 - a0)
            fr = np.array([-t[1], t[0], 0.0])
            fr = fr if fr @ (C[i] - np.array([0.0, C[:, 1].max(), 0.0])) > 0 else -fr
            d = co[p] - C[i]
            FR.append(fr)
            HW.append(((d @ t).max() - (d @ t).min()) / 2)
            T[i] = t
            C[i] = C[i] + fr * np.percentile(d @ fr, 92)
        T, FR = np.array(T), np.array(FR)
        S = 0.25 * np.r_[C[:1], C[:-1]] + 0.5 * C + 0.25 * np.r_[C[1:], C[-1:]]       # arco sin dientes salidos
        S[[0, -1]] = C[[0, -1]]
        C = 0.35 * C + 0.65 * S
        lim = np.concatenate([[C[0] - T[0] * HW[0]], 0.5 * (C[1:] + C[:-1]), [C[-1] + T[-1] * HW[-1]]])
        frl = np.concatenate([FR[:1], FR[1:] + FR[:-1], FR[-1:]])
        frl /= np.linalg.norm(frl, axis=1, keepdims=True)
        s = 1.0 if sup else -1.0
        for i in range(len(g)):
            b = len(P)
            uu = (i + np.array([0.0, 0.5, 1.0])) / len(g)
            canino = 0.0005 if abs(i - (len(g) - 1) / 2) in (2.5, 3.0) else 0.0
            for (z, dep, vv) in ((enc + s * 0.0075, -0.0010, 0.02), (enc - s * 0.0025, 0.0, 0.36), (enc - s * 0.0061, -0.0001, 0.72),
                                 (nivel, -0.0009, 0.95), (nivel + s * 0.0004, -0.0042, 0.80)):
                for k, (c, fr) in enumerate(((lim[i], frl[i]), (C[i], FR[i]), (lim[i + 1], frl[i + 1]))):
                    filo = z == nivel
                    P.append(c + fr * (dep - (0.0 if k == 1 else 0.0007)) + np.array([0, 0, z - s * (canino if k == 1 and filo else 0.0) + s * (0.0004 if k != 1 and filo else 0.0)]))
                    U.append((x0 + (x1 - x0) * uu[k], y0 + (y1 - y0) * (vv * 0.5 + (0.0 if sup else 0.5))))
                    H.append('Head' if sup else 'mandibula')
            for r in range(4):
                for k in range(2):
                    a = b + r * 3 + k
                    F += [(a, a + 1, a + 4), (a, a + 4, a + 3)]
    P, F = np.array(P), np.array(F)
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    fuera = (P[F].mean(1) - np.array([0, -0.10, 0])) * np.array([1, 1, 0])
    arr = np.array([h == 'Head' for h in H])[F[:, 0]]
    mord = (np.arange(len(F)) % 16) >= 12                    # las 4 últimas de cada diente: el filo, que mira a la otra arcada
    back = np.where(mord, n[:, 2] * np.where(arr, -1, 1), (n * fuera).sum(1)) < 0
    F[back] = F[back][:, [0, 2, 1]]
    # lengua: lomo sencillo pegado al arco inferior
    lo = P[[i for i, h in enumerate(H) if h == 'mandibula']]
    y_f, zl = lo[:, 1].min() + 0.0075, np.median(lo[:, 2]) - 0.0002
    b, nu, nvv = len(P), 6, 5
    lx0, ly0, lx1, ly1 = RECT['lengua']
    PL, UL, FL = [], [], []
    for j in range(nvv):
        t = j / (nvv - 1)
        for i in range(nu):
            s = i / (nu - 1) * 2 - 1
            w = 0.0165 * np.sqrt(max(0.05, 1 - (1 - t) ** 3 * 0.9))
            PL.append((s * w, y_f + t * 0.034, zl + 0.0055 * np.sin(t * 2.2 + 0.5) - 0.0045 * s * s - 0.0016 * np.exp(-(s / 0.15) ** 2)))
            UL.append((lx0 + (lx1 - lx0) * (0.05 + 0.9 * i / (nu - 1)), ly1 - (ly1 - ly0) * (0.05 + 0.9 * t)))
    for j in range(nvv - 1):
        for i in range(nu - 1):
            a = b + j * nu + i
            FL += [(a, a + 1, a + nu + 1), (a, a + nu + 1, a + nu)]
    P = np.concatenate([P, np.array(PL)])
    U += UL
    H += ['mandibula'] * len(PL)
    FL = np.array(FL)
    n = np.cross(P[FL[:, 1]] - P[FL[:, 0]], P[FL[:, 2]] - P[FL[:, 0]])
    if n[:, 2].sum() < 0:
        FL = FL[:, [0, 2, 1]]
    F = np.concatenate([F, FL])
    return P, HM.vnormals(P, F), np.array(U, dtype=np.float64), F, H
