"""Chapa, lunas y juntas de un coche a partir de su forma y su dibujo (modelos.py)."""
import numpy as np

from .malla import Malla, unit
from .paneles import JUNTA, NIVEL, Red, densifica, encoge, tesela
from .plano import dist

NEGRO_UV = (-9.0, -9.0)      # marca: va al texel negro del atlas


def _a_vista(s, vista, poli, destino):
    """Lleva un contorno dibujado en una vista al plano de otra, pasando por la chapa."""
    if vista == destino:
        return densifica(poli, 0.006)
    P = s.vistas[vista].a3d(s, densifica(poli, 0.008))
    return s.vistas[destino].uv(P)


def redes(s, nivel):
    """Las particiones del coche: {nombre: Red}."""
    out = {}
    for k, pt in s.particiones.items():
        propias, ajenas, partes = pt["propias"], pt["ajenas"], pt.get("parte", {})
        polis, orden = {}, []
        for q, r in enumerate(s.regiones):                       # de mayor a menor prioridad
            if r["n"] not in propias and r["n"] not in ajenas:
                continue
            suyas = [x["v"] for x in s.regiones if x["n"] == r["n"]]
            if pt["vista"] in suyas and r["v"] != pt["vista"]:      # hay un dibujo hecho para esta vista
                continue
            polis[q] = _a_vista(s, r["v"], r["p"], pt["vista"])
            orden.append(q)

        def clase(cubren, orden=orden, partes=partes):
            noms = {s.regiones[q]["n"] for q in cubren}
            for q in orden:
                if q not in cubren:
                    continue
                n = s.regiones[q]["n"]
                if any(n == d for d, _ in partes):
                    for (dentro, de), nuevo in partes.items():
                        if n == dentro and de in noms:
                            return nuevo
                    continue
                return n
            return None
        out[k] = Red(s, s.vistas[pt["vista"]], polis, clase, nivel, guias(s, k, nivel) if nivel == 0 else ())
        out[k].propias = propias + [n for n in dict.fromkeys(partes.values()) if n != "nada"]      # «nada»: la malla otra partición
    return out


def guias(s, vista, nivel=0):
    """Aristas de la chapa (nervio, línea baja, encuentro cintura-cabina) como polilíneas en una vista."""
    if not hasattr(s, "_aristas"):
        s._aristas = s.aristas()                                 # [(puntos 3D de la vista de alzado, mitad del ancho)]
    out = []
    for (y, z), an, vis in s._aristas:
        if vis != vista:
            continue
        v = s.vistas[s.particiones[vista]["vista"]]
        for dz in ((-an, 0.0, an) if an else (0.0,)):
            P = s.vistas["lado"].a3d(s, np.stack([y, z + dz], 1))
            out.append(v.uv(P))
    for part, vis, pts, hasta in getattr(s, "guias", []):
        if part == vista and nivel <= hasta:
            v = s.vistas[s.particiones[vista]["vista"]]
            out.append(pts if vis == s.particiones[vista]["vista"] else v.uv(s.vistas[vis].a3d(s, pts)))
    return out


def panel(M, s, red, region, nivel, mat="paint", hunde=0.0, estilo=None, uv=None, espejo=False):
    """Malla una región con sus bordes. estilo(vecino) -> dict(mete=m, canto=m, fondo=m) o None (borde soldado)."""
    nv = NIVEL[nivel]
    forma, vista = s, red.v
    lazos = red.lazos.get(region)
    if not lazos:
        print("[panel] vacío:", region)
        return []
    bordes, anillos = [], []
    for l in lazos:
        ids = [q for q, _ in l]
        P0 = red.P[ids].copy()
        eje = np.abs(P0[:, 0]) < 2e-4
        P0[eje, 0] = 0.0
        N0 = forma.normal(P0)
        est = []
        for i in range(len(l)):
            j = (i + 1) % len(l)
            e = None if (eje[i] and eje[j]) else (estilo or por_defecto)(l[i][1], nv)
            est.append(e)
        d = np.array([e["mete"] if e else 0.0 for e in est])
        P2, b, k = encoge(forma, vista, P0, N0, d)
        P2[eje, 0] = 0.0
        bordes.append(P2)
        anillos.append((P2, b, k, est))
    P, N, V, T, idx = tesela(forma, vista, bordes, nivel, guias(s, red.nombre_vista, nivel), s.suave())
    et = region
    M.mete(P - N * hunde, N, V, T, mat, et)
    # cantos
    out = []
    for (P2, b, k, est) in anillos:
        N2 = forma.normal(P2)
        n = len(P2)
        r = np.array([(e or {}).get("canto", 0) for e in est])
        f = np.array([(e or {}).get("fondo", 0) for e in est])
        rv, fv = np.maximum(r, np.roll(r, 1)), np.maximum(f, np.roll(f, 1))
        # en el eje de simetría el canto no sale del plano x = 0
        b = b.copy()
        ej = np.abs(P2[:, 0]) < 1e-6
        b[ej, 0] = 0
        b = unit(b)
        A = P2 - N2 * hunde
        B = A + b * (rv * k)[:, None] - N2 * rv[:, None]
        C = B - N2 * fv[:, None]
        V2 = vista.uv(P2)
        i = np.array([q for q in range(n) if est[q]], int)
        if not len(i):
            out.append(dict(A=A, B=B, C=C, N=N2, b=b, est=est))
            continue
        j = (i + 1) % n
        if (r > 0).any():
            PP, NN, UU = np.concatenate([A, B]), np.concatenate([N2, b]), np.concatenate([V2, V2])
            TT = np.concatenate([np.stack([i, i + n, j], 1), np.stack([j, i + n, j + n], 1)])
            M.mete(PP, NN, UU, TT, mat, et, ao=np.concatenate([np.ones(n), np.full(n, 0.55)]))
        if (f > 0).any():
            PP, NN, UU = np.concatenate([B, C]), np.concatenate([b, b]), np.concatenate([V2, V2])
            TT = np.concatenate([np.stack([i, i + n, j], 1), np.stack([j, i + n, j + n], 1)])
            M.mete(PP, NN, UU, TT, mat, et, ao=np.concatenate([np.full(n, 0.5), np.full(n, 0.12)]))
        out.append(dict(A=A, B=B, C=C, N=N2, b=b, est=est))
    return out


def por_defecto(vecino, nv):
    c = nv["canto"]
    if not nv["fondo"]:
        return None
    return dict(mete=JUNTA / 2 + c, canto=c, fondo=0.0)


def cintas(M, s, red, nivel):
    """Fondo negro de las juntas."""
    nv = NIVEL[nivel]
    if not nv["cinta"]:
        return
    for r in red.propias:
        for ids, vecino in red.cadenas(r):
            if vecino is None or vecino.startswith("paso") or not (r < vecino or (r, vecino) in SOLO_AQUI) or vecino in SELLO or r in SELLO or vecino in HUECOS or "cerco" in r + vecino:
                continue
            P = red.P[ids]
            if np.all(np.abs(P[:, 0]) < 2e-4):
                continue
            N = s.normal(P)
            t = unit(np.gradient(P, axis=0))
            b = np.cross(t, N)
            fo = nv["fondo"]
            A, B = P + b * 0.007 - N * fo, P - b * 0.007 - N * fo
            n = len(P)
            i = np.arange(n - 1)
            T = np.concatenate([np.stack([i, i + n, i + 1], 1), np.stack([i + 1, i + n, i + n + 1], 1)])
            PP = np.concatenate([A, B])
            g = np.cross(PP[T[0, 1]] - PP[T[0, 0]], PP[T[0, 2]] - PP[T[0, 0]])
            if g @ N[0] < 0:
                T = T[:, ::-1]
            M.mete(PP, np.concatenate([N, N]), np.full((2 * n, 2), NEGRO_UV[0]), T, "paint", "negro", ao=0.1)


SOLO_AQUI = {("paragolpes_d", "capo"), ("paragolpes_d", "aleta")}      # juntas que ninguna otra partición cierra
SELLO = {"luna_dd", "luna_dt", "parabrisas", "luneta"}
LUCES = {"faro", "piloto", "antiniebla", "reflectante"}
HUECOS = {"rejilla", "toma", "matricula_t", "difusor"}


def estilo_de(region):
    """Cómo acaba cada borde de una región según lo que tenga al otro lado."""
    def f(vecino, nv):
        c, fo = nv["canto"], nv["fondo"]
        if {region, vecino} == {"aleron", "porton"}:           # la misma pieza vista desde dos lados: solo un faldón contra las rendijas
            return dict(mete=0.0, canto=0.0, fondo=0.010) if fo else None
        if region.startswith("cerco") or region in SELLO:
            if region.startswith("cerco") and vecino in SELLO and c:
                return dict(mete=0.0, canto=0.0, fondo=0.004)
            return None
        if vecino and vecino.startswith("paso"):
            return dict(mete=0.0, canto=max(c * 2, 0.003) if c else 0.0, fondo=nv["pared"]) if fo else None
        if vecino in SELLO or (vecino and vecino.startswith("cerco")):
            return dict(mete=0.0, canto=c, fondo=0.0) if c else None
        if vecino in HUECOS:
            return dict(mete=0.0, canto=c * 1.6, fondo=0.006) if fo else None
        return por_defecto(vecino, nv)
    return f


def viste(s, nivel, R=None):
    """Toda la carrocería de la mitad izquierda en una Malla, más los bordes que necesitan las piezas (faros, tomas, pasos)."""
    M = Malla()
    R = R or redes(s, nivel)
    bordes = {}
    for k, red in R.items():
        red.nombre_vista = k
        for r in dict.fromkeys(red.propias):
            if r not in red.lazos:
                if r not in ("cerco",):
                    print("[viste] sin región", r)
                continue
            if r in HUECOS:                                      # los cierra su pieza
                bordes[r] = [red.P[[q for q, _ in l]] for l in red.lazos[r]]
                continue
            mat = "glass" if r in SELLO else "lente" if r in LUCES else "paint"
            hunde = 0.0035 if r in SELLO else 0.0008 if r.startswith("cerco") else 0.0
            bordes[r] = panel(M, s, red, r, nivel, mat, hunde, estilo_de(r))
        cintas(M, s, red, nivel)
    return M, bordes, R
