"""Hojas propias de cada coche: qué rectángulo de la textura de pintura y de la de lunas toca a cada vista de la carrocería.

Los costados van en espejo (un solo dibujo para los dos lados); capó, techo, parabrisas y luneta van enteros, para que la suciedad de
arriba no salga simétrica."""
import numpy as np

PINTURA = 1024
LUNAS = 1024
MARGEN = 0.02            # m alrededor de cada vista


class Hoja:
    def __init__(self, s, redes):
        self.s = s
        self.de = {}                                          # región → (hoja, rectángulo)
        pin, lun = {}, {}
        for k, red in redes.items():
            v = s.particiones[k]["vista"]
            for r in red.propias:
                if r not in red.lazos or r in s.plastico or r.startswith("cerco") or r == "vierteaguas":      # van al atlas común
                    continue
                uv = np.concatenate([red.V[[q for q, _ in l]] for l in red.lazos[r]])
                hoja = lun if r in ("luna_dd", "luna_dt", "parabrisas", "luneta", "faro", "piloto", "antiniebla") else pin
                clave = v if hoja is pin or r.startswith("luna_") else r
                entera = v in ("planta", "luna") or r == "luneta"
                a, b = uv.min(0), uv.max(0)
                if clave in hoja:
                    a, b = np.minimum(a, hoja[clave][0]), np.maximum(b, hoja[clave][1])
                hoja[clave] = (a, b, entera, k)
                self.de[r] = ("pintura" if hoja is pin else "lunas", clave)
        self.pintura, self.k_p = self._coloca(pin, PINTURA, sueltas=(0.62, 0.34))
        self.lunas, self.k_l = self._coloca(lun, LUNAS, alto=768)

    def _coloca(self, vistas, lado, sueltas=None, alto=None):
        """Estantes: de mayor a menor alto. Devuelve {clave: dict(o=(x, y) px, a, b, entera, giro)} y píxeles por metro."""
        alto = alto or lado
        cajas = []
        for c, (a, b, ent, k) in vistas.items():
            a, b = a - MARGEN, b + MARGEN
            if ent:
                a[0] = -b[0]
            w, h = b - a
            cajas.append([c, a, b, ent, w, h, h > w, k])
        if sueltas:
            cajas.append(["sueltas", np.zeros(2), np.array(sueltas), False, *sueltas, False, None])
        for q in cajas:
            if q[6]:
                q[4], q[5] = q[5], q[4]
        cajas.sort(key=lambda q: -q[5])

        def prueba(k):
            est, out = [], {}                                  # estantes: [x usado, y, alto]
            y = 0
            for c, a, b, ent, w, h, g, kk in cajas:
                W, H = w * k + 2, h * k + 2
                for e in est:
                    if e[0] + W <= lado and H <= e[2]:
                        break
                else:
                    if y + H > alto or W > lado:
                        return None
                    e = [0, y, H]
                    est.append(e)
                    y += H
                out[c] = dict(o=(e[0] + 1, e[1] + 1), a=a, b=b, entera=ent, giro=g, red=kk)
                e[0] += W
            return out
        lo, hi = 20.0, 2000.0
        for _ in range(40):
            m = (lo + hi) / 2
            if prueba(m):
                lo = m
            else:
                hi = m
        return prueba(lo), lo

    def uv(self, region, V, reflejo=False, clave=None):
        """Coordenadas de vista (metros) → UV de la hoja."""
        hoja, c = self.de[region] if clave is None else ("pintura", clave)
        R, k = (self.pintura, self.k_p) if hoja == "pintura" else (self.lunas, self.k_l)
        t = R[c]
        V = np.array(V, float)
        if reflejo and t["entera"]:
            V[:, 0] *= -1
        q = (V - t["a"]) * k
        if t["giro"]:
            q = q[:, ::-1]
            hy = (t["b"] - t["a"])[0] * k
        else:
            hy = (t["b"] - t["a"])[1] * k
        W, H = (PINTURA, PINTURA) if hoja == "pintura" else (LUNAS, 768)
        return np.stack([(t["o"][0] + q[:, 0]) / W, (t["o"][1] + hy - q[:, 1]) / H], 1)
