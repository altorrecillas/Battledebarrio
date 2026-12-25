"""Dispersión de la luz del sol en la atmósfera, espectral y con la Tierra redonda: sirve de día y con el sol bajo el horizonte.

Modelo: Rayleigh + aerosol marino + ozono, 18 longitudes de onda (380-720 nm), dispersión simple exacta por muestreo del rayo y múltiple
con la serie geométrica de Hillaire (2020), que en el crepúsculo es la que alumbra lo que ya está en la sombra de la Tierra.
Unidades absolutas: la radiancia sale en cd/m² por canal de sRGB lineal (blanco D65), la irradiancia en lux. Se comprueba solo:

    python3 -P tools/world/miami_platja/cielos/atmosfera.py            → iluminancias a varias alturas del sol, contra las medidas conocidas

Ejes locales: Y arriba, el sol en el azimut 0 (+X). hace_cielo.py lo gira a ejes de juego.
"""
import math

import numpy as np

R0, H_TOP = 6371.0, 100.0                       # km
LAM = np.arange(380.0, 721.0, 20.0)             # nm
NL = len(LAM)

# irradiancia solar fuera de la atmósfera (W/m²/nm, cada 20 nm) y sección eficaz del ozono (1e-25 m²)
SOL = np.interp(LAM, np.arange(360, 721, 10), [
    1.11776, 1.14259, 1.01249, 1.14716, 1.72765, 1.73054, 1.6887, 1.61253, 1.91198, 2.03474, 2.02042, 2.02212, 1.93377, 1.95809, 1.91686,
    1.8298, 1.8685, 1.8931, 1.85149, 1.8504, 1.8341, 1.8345, 1.8147, 1.78158, 1.7533, 1.6965, 1.68194, 1.64654, 1.6048, 1.52143, 1.55622,
    1.5113, 1.474, 1.4482, 1.41018, 1.36775, 1.34188])
O3 = 1e-25 * np.interp(LAM, np.arange(360, 721, 10), [
    0.0118, 0.00218, 0.00282, 0.00664, 0.01527, 0.02763, 0.0552, 0.08451, 0.1582, 0.2316, 0.3669, 0.4924, 0.7752, 0.9016, 1.48, 1.602, 2.139,
    2.755, 3.091, 3.5, 4.266, 4.672, 4.398, 4.701, 5.019, 4.305, 3.74, 3.215, 2.662, 2.238, 1.852, 1.473, 1.209, 0.9423, 0.7455, 0.6566, 0.5105])


def _cmf(l):
    """Funciones de color CIE 1931 (ajuste de Wyman, Sloan y Shirley, 2013)."""
    g = lambda m, a, b: np.exp(-0.5 * ((l - m) / np.where(l < m, a, b)) ** 2)      # noqa: E731
    return np.stack([1.056 * g(599.8, 37.9, 31.0) + 0.362 * g(442.0, 16.0, 26.7) - 0.065 * g(501.1, 20.4, 26.2),
                     0.821 * g(568.8, 46.9, 40.5) + 0.286 * g(530.9, 16.3, 31.1),
                     1.217 * g(437.0, 11.8, 36.0) + 0.681 * g(459.0, 26.0, 13.8)], -1)


XYZ_RGB = np.array([[3.2404542, -1.5371385, -0.4985314], [-0.9692660, 1.8760108, 0.0415560], [0.0556434, -0.2040259, 1.0572252]])
A_RGB = (683.0 * 20.0 * _cmf(LAM)) @ XYZ_RGB.T                    # (longitud de onda, RGB): W/m²/sr/nm → cd/m²
LUMA = np.array([0.2126, 0.7152, 0.0722])


class Atmosfera:
    """turbidez: aerosol respecto a un aire limpio de costa. ozono en unidades Dobson. suelo: albedo medio."""

    def __init__(self, turbidez=1.0, ozono=330.0, suelo=0.15, altura_aerosol=1.2, angstrom=1.1, g=0.76, estratosfera=1.0):
        l = LAM / 1000.0
        self.g, self.suelo = g, suelo
        self.br = 1.1838e-2 * (0.55 / l) ** 4.09                         # Rayleigh a nivel del mar, 1/km
        self.bm = 0.018 * turbidez * (0.55 / l) ** angstrom              # aerosol: 0,018 1/km a 550 nm (visibilidad ~90 km con el aire)
        self.bma = self.bm / 0.94                                        # extinción (albedo de dispersión simple 0,94)
        self.bs = 0.00022 * estratosfera * (0.55 / l) ** 1.2             # capa fina a 17-22 km: el rosado del crepúsculo
        self.bo = O3 * (ozono * 2.687e20 / 15e3) * 1e3                   # ozono en triángulo de 10 a 40 km (15 km equivalentes)
        self.hr, self.hm = 8.0, altura_aerosol
        self._tablas()

    def densidades(self, h):
        h = np.maximum(h, 0.0)
        return (np.exp(-h / self.hr), np.exp(-h / self.hm), np.exp(-((h - 19.5) / 2.6) ** 2), np.clip(1 - np.abs(h - 25.0) / 15.0, 0, None))

    def medios(self, h):
        """(dispersión Rayleigh, dispersión de aerosol, extinción) por longitud de onda a la altura h."""
        r, m, s, o = (q[..., None] for q in self.densidades(h))
        sr, sm = r * self.br, m * self.bm + s * self.bs
        return sr, sm, sr + m * self.bma + s * self.bs + o * self.bo

    # ---------------------------------------------------------------- tablas
    def _tablas(self):
        # profundidad óptica hasta el borde: (altura, coseno cenital). El coseno se reparte alrededor del horizonte de cada altura
        self.nh, self.nm = 72, 384
        self.hs = H_TOP * np.linspace(0, 1, self.nh) ** 2.5
        x = np.linspace(-1, 1, self.nm)
        self.mus = np.sign(x) * np.abs(x) ** 2.2
        n = 260
        t = ((np.arange(n) + 0.5) / n)
        dt = 1.0 / n
        tau = np.zeros((self.nh, self.nm, NL), np.float64)
        for i, h in enumerate(self.hs):
            r = R0 + h
            mu0 = -math.sqrt(max(0.0, 1 - (R0 / r) ** 2))
            self_mu = np.clip(mu0 + self.mus, -1, 1)
            disc = r * r * (self_mu ** 2 - 1) + (R0 + H_TOP) ** 2
            L = -r * self_mu + np.sqrt(np.maximum(disc, 0))
            s = (t ** 2)[None, :] * L[:, None]
            w = (2 * t * dt)[None, :] * L[:, None]
            hh = np.sqrt(r * r + s * s + 2 * r * s * self_mu[:, None]) - R0
            tau[i] = np.einsum('jk,jkl->jl', w, self.medios(hh)[2])
        self.tau = tau
        # dispersión múltiple: (altura, coseno del sol)
        self.nps, self.nph = 96, 24
        self.ph = H_TOP * np.linspace(0, 1, self.nph) ** 2.0
        x = np.linspace(-1, 1, self.nps)
        self.pmu = np.sign(x) * np.abs(x) ** 1.7
        self.psi = np.zeros((self.nph, self.nps, NL))
        # 96 direcciones de Fibonacci
        nd = 96
        k = np.arange(nd) + 0.5
        cy = 1 - 2 * k / nd
        a = k * 2.399963229728653
        sy = np.sqrt(1 - cy * cy)
        D = np.stack([sy * np.cos(a), cy, sy * np.sin(a)], -1)
        for i, h in enumerate(self.ph):
            for j0 in range(0, self.nps, 32):
                mu = self.pmu[j0:j0 + 32]
                S = np.stack([np.sqrt(1 - mu * mu), mu, 0 * mu], -1)
                L2, F = self._orden2(R0 + h, D, S)
                self.psi[i, j0:j0 + 32] = L2 / (1 - np.minimum(F, 0.97))

    def T(self, h, mu):
        """Transmitancia desde la altura h hasta el espacio en la dirección de coseno cenital mu; 0 si pega en la Tierra."""
        h = np.clip(h, 0, H_TOP)
        r = R0 + h
        mu0 = -np.sqrt(np.maximum(0.0, 1 - (R0 / r) ** 2))
        d = np.clip(mu - mu0, -1, 1)
        u = (np.sign(d) * np.abs(d) ** (1 / 2.2) * 0.5 + 0.5) * (self.nm - 1)
        v = (h / H_TOP) ** (1 / 2.5) * (self.nh - 1)
        # limbo del sol (medio grado) y refracción: el paso a la sombra es gradual, no un corte
        borde = np.clip(d / 0.0093 + 0.5, 0, 1)
        return np.exp(-_bil(self.tau, v, u)) * borde[..., None]

    def Psi(self, h, mu):
        x = (np.sign(mu) * np.abs(mu) ** (1 / 1.7) * 0.5 + 0.5) * (self.nps - 1)
        return _bil(self.psi, np.sqrt(np.clip(h / H_TOP, 0, 1)) * (self.nph - 1), x)

    def _tramo(self, r, mu):
        """Longitud del rayo hasta la Tierra o el borde, y si pega en la Tierra."""
        b = r * mu
        dT = b * b - r * r + R0 * R0
        tierra = (dT > 0) & (mu < 0)
        L = np.where(tierra, -b - np.sqrt(np.maximum(dT, 0)), -b + np.sqrt(np.maximum(b * b - r * r + (R0 + H_TOP) ** 2, 0)))
        return np.maximum(L, 0), tierra

    def _orden2(self, r, D, S, n=48):
        L, tierra = self._tramo(r, D[:, 1])
        t = (np.arange(n) + 0.5) / n
        s, w = t ** 2 * L[:, None], 2 * t / n * L[:, None]                       # (dir, paso)
        P = np.array([0, r, 0.0]) + D[:, None, :] * s[..., None]
        q = np.linalg.norm(P, axis=-1)
        h = q - R0
        sr, sm, ex = self.medios(h)
        se = sr + sm
        tr = np.exp(-(np.cumsum(ex * w[..., None], 1) - 0.5 * ex * w[..., None]))
        mus = np.einsum('dpk,sk->dps', P, S) / q[..., None]
        Ts = self.T(np.broadcast_to(h[..., None], mus.shape), mus)                # (dir, paso, sol, λ)
        L2 = np.einsum('dpl,dpl,dp,dpsl->sl', tr, se, w, Ts) / (4 * math.pi) / len(D)
        F = np.einsum('dpl,dpl,dp->l', tr, se, w) / len(D)
        if tierra.any():                                                          # rebote del suelo
            Pt = np.array([0, r, 0.0]) + D[tierra] * L[tierra, None]
            nn = Pt / np.linalg.norm(Pt, axis=-1, keepdims=True)
            m = nn @ S.T
            Tt = np.exp(-(ex * w[..., None]).sum(1))[tierra]
            L2 += np.einsum('dl,dsl,ds->sl', Tt, self.T(0 * m, m), np.maximum(m, 0)) * self.suelo / math.pi / len(D)
            F += Tt.sum(0) * self.suelo / len(D)
        return L2, F

    # ---------------------------------------------------------------- cielo
    def cielo(self, el, az, el_sol, h0=0.03, n=110, tmax=None):
        """Radiancia espectral del cielo sin disco solar. el, az: arrays (rad; az desde el sol). Devuelve W/m²/sr/nm (…, λ)."""
        el, az = np.broadcast_arrays(np.asarray(el, float), np.asarray(az, float))
        f = el.shape
        el, az = el.ravel(), az.ravel()
        D = np.stack([np.cos(el) * np.cos(az), np.sin(el), np.cos(el) * np.sin(az)], -1)
        S = np.array([math.cos(el_sol), math.sin(el_sol), 0.0])
        out = np.empty((len(el), NL))
        r = R0 + h0
        for i in range(0, len(el), 4096):
            d = D[i:i + 4096]
            L, _ = self._tramo(r, d[:, 1])
            if tmax is not None:
                L = np.minimum(L, tmax)
            t = (np.arange(n) + 0.5) / n
            s, w = t ** 2 * L[:, None], 2 * t / n * L[:, None]
            P = np.array([0, r, 0.0]) + d[:, None, :] * s[..., None]
            q = np.linalg.norm(P, axis=-1)
            h = q - R0
            sr, sm, ex = self.medios(h)
            tr = np.exp(-(np.cumsum(ex * w[..., None], 1) - 0.5 * ex * w[..., None]))
            mus = (P @ S) / q
            Ts = self.T(h, mus)
            c = d @ S
            pr = 3 / (16 * math.pi) * (1 + c * c)
            g = self.g
            pm = 3 / (8 * math.pi) * (1 - g * g) * (1 + c * c) / ((2 + g * g) * (1 + g * g - 2 * g * c) ** 1.5)
            ms = self.Psi(h, mus)
            fuente = Ts * (sr * pr[:, None, None] + sm * pm[:, None, None]) + ms * (sr + sm)
            out[i:i + 4096] = np.einsum('dpl,dpl,dp->dl', tr, fuente, w)
        return (out * SOL).reshape(f + (NL,))

    def sol(self, el_sol, h=0.03):
        """Irradiancia normal del sol en RGB (lux por canal) a la altura h (km)."""
        return (self.T(np.array(h), np.array(math.sin(el_sol))) * SOL) @ A_RGB


def _bil(tab, v, u):
    v, u = np.clip(v, 0, tab.shape[0] - 1.0001), np.clip(u, 0, tab.shape[1] - 1.0001)
    i, j = v.astype(int), u.astype(int)
    a, b = (v - i)[..., None], (u - j)[..., None]
    return (tab[i, j] * (1 - b) + tab[i, j + 1] * b) * (1 - a) + (tab[i + 1, j] * (1 - b) + tab[i + 1, j + 1] * b) * a


def rgb(esp):
    return esp @ A_RGB


def malla(n_el=160, n_az=97, bajo=-3.0):
    """Rejilla (elevación, azimut 0-180°) más junta en el horizonte y cerca del sol."""
    x = np.linspace(0, 1, n_el)
    e = np.radians(bajo + (90 - bajo) * x ** 2.0)
    y = np.linspace(0, 1, n_az)
    return e, np.pi * y ** 1.4


def horizontal(E, el, az):
    """Iluminancia horizontal de una rejilla de radiancia (solo la mitad del azimut)."""
    k = el > 0
    e, L = el[k], E[k]
    f = L * (np.sin(e) * np.cos(e))[:, None, None]
    return 2 * np.trapezoid(np.trapezoid(f, az, axis=1), e, axis=0)


if __name__ == '__main__':
    A = Atmosfera()
    el, az = malla(90, 49, 0.0)
    G = np.meshgrid(el, az, indexing='ij')
    print('altura del sol | cielo (lx) | sol directo normal (lx) | color del cenit | color del resplandor a 1° | medido (de memoria)')
    for g, ref in ((40, '100 klx total'), (28.4, '~55-60 klx total'), (5, '~4-5 klx total'), (0, '~400-700'), (-2.8, '~80-110'), (-4, '~30-40'), (-6, '~3-4'), (-9, '~0,15')):
        L = rgb(A.cielo(*G, math.radians(g)))
        E = horizontal(L, el, az)
        s = A.sol(math.radians(g))
        c = L[-1, 0]
        z = L[np.searchsorted(el, math.radians(1.0)), 0]
        print(f'{g:6.1f} | {E @ LUMA:9.2f} | {s @ LUMA:9.0f} | {np.round(c / (c @ LUMA), 2)} {c @ LUMA:.2f} cd/m² | {np.round(z / (z @ LUMA), 2)} {z @ LUMA:.1f} | {ref}')
