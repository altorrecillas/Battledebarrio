"""Carrocerías como superficies implícitas suaves (C2).

La chapa de un coche son unas pocas superficies grandes (costado, frontal, capó, techo, lunas...) unidas por redondeos. Aquí
cada una es una función y se unen con máximos y mínimos suaves de clase C2: F(x, y, z) < 0 dentro, > 0 fuera. De ahí salen la
posición exacta de cualquier punto (lanzando un rayo) y su NORMAL exacta (gradiente), así que los reflejos corren limpios por
toda la chapa tenga la malla los triángulos que tenga.

Ejes de Blender: frente en -Y, izquierda (conductor) en +X, Z hacia arriba, suelo en z = 0. Todo es simétrico en x.
"""
import numpy as np


class Curva:
    """Spline cúbica natural (C2) por puntos (x, y), con prolongación recta fuera del tramo."""
    tabla = False

    def __init__(self, *pts):
        pts = sorted(pts)
        self.x = np.array([p[0] for p in pts], float)
        self.y = np.array([p[1] for p in pts], float)
        n = len(pts)
        self.c = np.zeros(n)
        h = np.diff(self.x)
        if n > 2:
            A = np.zeros((n, n))
            b = np.zeros(n)
            A[0, 0] = A[-1, -1] = 1.0
            for i in range(1, n - 1):
                A[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
                b[i] = 3 * ((self.y[i + 1] - self.y[i]) / h[i] - (self.y[i] - self.y[i - 1]) / h[i - 1])
            self.c = np.linalg.solve(A, b)
        self.b = (self.y[1:] - self.y[:-1]) / h - h * (2 * self.c[:-1] + self.c[1:]) / 3
        self.d = (self.c[1:] - self.c[:-1]) / (3 * h)
        self.m0 = self.b[0]
        hn = h[-1]
        self.m1 = self.b[-1] + 2 * self.c[-2] * hn + 3 * self.d[-1] * hn * hn

    def rapida(self, x):
        """Lo mismo por tabla (para la marcha de los rayos; error < 1e-5)."""
        if not hasattr(self, "_t"):
            self._a, self._b = self.x[0] - 0.5, self.x[-1] + 0.5
            Curva.tabla = False
            self._t = self(np.linspace(self._a, self._b, 2049))
            Curva.tabla = True
        u = np.clip((x - self._a) * (2048 / (self._b - self._a)), 0, 2047.999)
        i = u.astype(np.int32)
        u = u - i
        return self._t[i] * (1 - u) + self._t[i + 1] * u

    def __call__(self, x):
        x = np.asarray(x, float)
        if Curva.tabla and x.size > 64:
            return self.rapida(x)
        i = np.clip(np.searchsorted(self.x, x, side="right") - 1, 0, len(self.x) - 2)
        t = np.clip(x, self.x[0], self.x[-1]) - self.x[i]
        v = self.y[i] + self.b[i] * t + self.c[i] * t * t + self.d[i] * t ** 3
        return v + np.minimum(x - self.x[0], 0) * self.m0 + np.maximum(x - self.x[-1], 0) * self.m1


def smax(a, b, k):
    """Máximo suave C2: solo cambia donde |a - b| < k (redondeo de radio ~0,6 k en una esquina recta)."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * h * k / 6.0


def smin(a, b, k):
    return -smax(-a, -b, k)


def paso(a, b, x):
    """0 → 1 entre a y b, C2 (quíntica)."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * t * (t * (t * 6 - 15) + 10)


class Forma:
    """Superficie implícita con lo que piden los paneles: rayos, normales y simetría."""

    def F(self, x, y, z):
        raise NotImplementedError

    def normal(self, P, h=2e-4):
        P = np.asarray(P, float)
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        g = np.stack([self.F(x + h, y, z) - self.F(x - h, y, z), self.F(x, y + h, z) - self.F(x, y - h, z),
                      self.F(x, y, z + h) - self.F(x, y, z - h)], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1), 1e-12)[:, None]

    def rayo(self, O, D, tmax=4.0, pasos=90, eps=1e-5, afina=26):
        """Primer cruce de cada rayo O + t·D (O fuera). Devuelve (P, ok)."""
        O, D = np.asarray(O, float), np.asarray(D, float)
        n = len(O)
        Curva.tabla = True
        t, vivo, ok = np.zeros(n), np.ones(n, bool), np.zeros(n, bool)
        ta = np.zeros(n)
        for _ in range(pasos):
            i = np.nonzero(vivo)[0]
            if not len(i):
                break
            p = O[i] + D[i] * t[i, None]
            f = self.F(p[:, 0], p[:, 1], p[:, 2])
            dentro = f <= eps
            ok[i[dentro]] = True
            vivo[i[dentro]] = False
            j = i[~dentro]
            ta[j] = t[j]
            t[j] += np.maximum(f[~dentro] * 0.75, 2e-4)
            lejos = t[j] > tmax
            vivo[j[lejos]] = False
        Curva.tabla = False
        # afinado por bisección entre el último punto de fuera y el primero de dentro
        i = np.nonzero(ok)[0]
        a, b = np.maximum(ta[i] - 1e-3, 0), t[i] + 1e-3
        for _ in range(afina):
            m = (a + b) / 2
            p = O[i] + D[i] * m[:, None]
            f = self.F(p[:, 0], p[:, 1], p[:, 2]) > 0
            a = np.where(f, m, a)
            b = np.where(f, b, m)
        t[i] = (a + b) / 2
        return O + D * t[:, None], ok


class Turismo(Forma):
    """Turismo de dos volúmenes (utilitario, todocamino, furgoneta): cuerpo de abajo + cabina + alerón."""

    cab_recto = 0.0
    forro_techo = 0.030                                        # lo que se aparta de la chapa el forro del techo
    basto = 1.0                                                # de cerca, cuánto más abierta puede ser la malla (ángulo y flecha)
    marcos = {}                                                # cercos de rejilla y toma: {hueco: (ancho, alto, color)}

    def __init__(self, **k):
        self.__dict__.update(k)

    # ---------------- lo que piden los paneles
    def suave(self):
        """La misma chapa con las aristas ablandadas: con ella se decide dónde hacen falta más triángulos (las aristas llevan sus guías)."""
        if not hasattr(self, "_suave"):
            import copy
            c = copy.copy(self)
            k0 = self.k_nervio
            c.k_nervio = lambda y: np.maximum(k0(y), 0.16)
            c.k_linea, c.k_cintura = 0.12, 0.09
            self._suave = c
        return self._suave

    def costado_x(self, y, z=None):
        """Medio ancho de la chapa a una altura (por defecto, la del nervio)."""
        P, _ = self.rayo(np.array([[1.6, y, self.nervio(y) if z is None else z]], float), np.array([[-1.0, 0, 0]]), pasos=160)
        return float(P[0, 0])

    def aristas(self):
        """[((y, z) del alzado, medio ancho, partición)]: nervio, línea baja y encuentro del costado con la cabina."""
        y0, y1 = self.eje_d - 0.30, self.eje_t + 0.62
        y = np.linspace(y0, y1, max(2, int((y1 - y0) / 0.11)))
        out = [((y, self.nervio(y)), 0.008, "costado"), ((y, self.linea_baja(y)), 0.014, "costado")]
        ys, zs = [], []
        for yy in np.linspace(self.y_cintura[0], self.y_cintura[1], 20):
            z = np.linspace(self.z_cintura - 0.08, self.z_cintura + 0.14, 90)
            P, _ = self.rayo(np.stack([np.full(90, 1.6), np.full(90, yy), z], 1), np.broadcast_to([-1.0, 0, 0], (90, 3)), pasos=160)
            d = self.cuerpo(*P.T) - self.cabina(*P.T)
            k = np.nonzero((d[:-1] <= 0) & (d[1:] > 0))[0]
            if len(k):
                i = k[0]
                ys.append(yy)
                zs.append(z[i] + (z[i + 1] - z[i]) * d[i] / (d[i] - d[i + 1]))
        if len(ys) > 2:
            out.append(((np.array(ys), np.array(zs)), 0.011, "costado"))
        return out

    # ---------------- cuerpo de abajo
    def costado(self, y, z):
        """Semiancho de la chapa a la altura z."""
        w = self.planta(y)
        zc = self.nervio(y)
        m = w - (z - self.z_panza) ** 2 / (2 * self.r_panza)                       # panza convexa
        u = w - (zc - self.z_panza) ** 2 / (2 * self.r_panza) + self.hombro(y) - (z - zc) * self.caida  # cara de encima del nervio
        s = smin(m, u, self.k_nervio(y))
        # rebaje sobre el estribo: la chapa entra bajo la línea y vuelve a salir
        zl = self.linea_baja(y)
        b = w - (zl - self.z_panza) ** 2 / (2 * self.r_panza) + (z - zl) * self.rebaje_cae
        c = w - self.estribo_entra - (z - self.z_estribo) * self.estribo_cae
        s = smin(s, smax(b, c, 0.05), self.k_linea)
        for (yw, amp) in ((self.eje_d, self.aleta_d), (self.eje_t, self.aleta_t)):
            r = np.hypot(y - yw, z - self.rueda_r)
            s = s + amp * (1 - paso(self.paso_rueda, self.paso_rueda + self.aleta_ancho, r))
        return s

    def cuerpo(self, x, y, z):
        ax = np.sqrt(x * x + 1e-8)
        lado = ax - self.costado(y, z)
        frente = (self.morro(z) + self.morro_planta(ax) - y) * self.k_morro_n
        cola = (y - self.cola(z) + self.cola_planta(ax)) * self.k_cola_n
        t = 1 - (ax / self.w_hombro) ** 2
        arriba = (z - self.hombro_z(y) - self.capo_alto(y) * t)
        if self.capo_nervio is not None:
            arriba = arriba - self.capo_nervio(ax, y)
        f = smax(lado, frente, self.k_esquina_d)
        f = smax(f, cola, self.k_esquina_t)
        f = smax(f, arriba, self.k_hombro(y))
        f = smax(f, self.bajo(y) - z + 0.0 * ax, self.k_bajo)
        return f

    # ---------------- cabina
    def cabina(self, x, y, z):
        ax = np.sqrt(x * x + 1e-8)
        dz = z - self.z_cintura
        if self.cab_recto:                                     # techo alto: por encima de esta altura el costado ya no se cierra más, sube con la caída que lleva
            dz = smin(dz, self.cab_recto + (dz - self.cab_recto) * 0.45, 0.12)
        lado = (ax - (self.cab_planta(y) - dz * self.cab_cae - np.sign(dz) * dz * dz / (2 * self.cab_r))) * self.cab_n
        luna = (self.luna_d(z) + self.luna_planta * ax * ax - y) * self.luna_n
        techo = z - self.techo(y) + self.techo_corona * ax * ax
        tras = (y - self.luna_t(z) + self.luna_t_planta * ax * ax) * self.luna_t_n
        f = smax(lado, luna, self.k_montante_a)
        f = smax(f, tras, self.k_montante_c)
        f = smax(f, techo, self.k_techo(y))
        return smax(f, self.z_cintura - 0.13 - z, 0.04)

    def F(self, x, y, z):
        f = smin(self.cuerpo(x, y, z), self.cabina(x, y, z), self.k_cintura)
        for ex in self.extras:
            f = ex(self, x, y, z, f)
        return f


# --------------------------------------------------------------------------- añadidos
def paragolpes_d(yf, z_alto, k=0.016, k_canto=0.024, fondo=-1.72):
    """Paragolpes delantero que sobresale de la chapa: yf(z) perfil, canto superior en z_alto(ax), con repisa encima."""
    def f(s, x, y, z, F):
        ax = np.sqrt(x * x + 1e-8)
        b = (yf(z) + s.morro_planta(ax) - y) * s.k_morro_n
        b = smax(b, ax - s.costado(y, z) - 0.004, s.k_esquina_d)
        b = smax(b, z - z_alto(ax), k_canto)
        b = smax(b, s.bajo(y) - z, s.k_bajo)
        b = smax(b, y - fondo, 0.05)
        return smin(F, b, k)
    return f


def caja_suave(u, v, caja, r, an):
    """1 dentro de un rectángulo de esquinas redondas (u0, v0, u1, v1), 0 fuera, con una rampa de ancho an hacia dentro."""
    cu, cv, hu, hv = (caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2, (caja[2] - caja[0]) / 2, (caja[3] - caja[1]) / 2
    qx, qy = np.abs(u - cu) - hu + r, np.abs(v - cv) - hv + r
    d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    return paso(0.0, an, -d)


def estampado(cajas, hondo=0.007, r=0.05, an=0.022):
    """Paños hundidos en los costados, como las ventanas ciegas de un furgón: cajas en alzado (y0, z0, y1, z1)."""
    def f(s, x, y, z, F):
        m = 0.0
        for c in cajas:
            m = np.maximum(m, caja_suave(y, z, c, r, an))
        return F + hondo * m * paso(0.50, 0.60, np.abs(x))
    return f


def estampado_cola(cajas, y0, hondo=0.007, r=0.05, an=0.022):
    """Lo mismo en las hojas de atrás: cajas (x0, z0, x1, z1) de la hoja izquierda."""
    def f(s, x, y, z, F):
        m = 0.0
        for c in cajas:
            m = np.maximum(m, caja_suave(np.abs(x), z, c, r, an))
        return F + hondo * m * paso(y0, y0 + 0.05, y)
    return f


def nervios_techo(xs, y0, y1, z0, alto=0.008, ancho=0.030):
    """Nervios a lo largo del techo."""
    def f(s, x, y, z, F):
        ax = np.abs(x)
        m = sum(np.exp(-((ax - q) / ancho) ** 4) for q in xs)
        return F - alto * m * paso(y0, y0 + 0.28, y) * paso(y1, y1 - 0.22, y) * paso(z0, z0 + 0.06, z)
    return f


def paragolpes_t(yf, z_alto, k=0.03, k_canto=0.03, planta=0.16):
    """Paragolpes trasero que sobresale: yf(z) perfil, canto superior en z_alto(ax)."""
    def f(s, x, y, z, F):
        ax = np.sqrt(x * x + 1e-8)
        b = (y - yf(z) + planta * ax ** 2.5)
        b = smax(b, ax - s.costado(y, z) - 0.002, s.k_esquina_t)
        b = smax(b, z - z_alto(ax), k_canto)
        b = smax(b, s.bajo(y) - z, s.k_bajo)
        b = smax(b, 0.9 - y, 0.05)
        return smin(F, b, k)
    return f


def aleron(y0, grueso, planta=0.8, k=0.010, y1=None):
    """Labio que prolonga el techo sobre el portón: nace bajo la chapa en y1, asoma donde el techo cae hacia la luneta y se va
    recogiendo en media luna (planta) hasta fundirse con el montante."""
    y1 = y0 - 0.22 if y1 is None else y1

    def f(s, x, y, z, F):
        ax = np.sqrt(x * x + 1e-8)
        fin = y0 - planta * ax * ax
        t = z - s.techo(y) + s.techo_corona * ax * ax + 0.0015 + 0.10 * np.maximum(y1 - y, 0) ** 1.5 + 0.17 * paso(0.20, 0.50, ax)     # las puntas se hunden en la chapa
        dz = z - s.z_cintura
        lado = (ax - (s.cab_planta(y) - dz * s.cab_cae - dz * dz / (2 * s.cab_r))) * s.cab_n
        a = smax(t, lado + 0.004, s.k_techo(y))
        a = smax(a, y - fin, 0.020)
        a = smax(a, -(t + grueso + 0.75 * (fin - y)), 0.014)            # la cara de abajo baja hacia el cristal: sin huecos tapados
        a = smax(a, y1 - 0.2 - y, 0.02)
        return smin(F, a, k)
    return f
