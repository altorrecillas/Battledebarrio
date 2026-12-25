"""Acumulador de geometría: posición, normal, UV, oclusión y material por trozo. Todo numpy."""
import numpy as np


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Malla:
    """Trozos (P, N, UV, T, material, etiqueta). ao: factor por vértice (1 = sin tapar), se afina luego trazando rayos."""

    def __init__(self):
        self.tr = []

    def mete(self, P, N, UV, T, mat, etiqueta="", ao=None, cara=None):
        P, N = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
        UV = np.zeros((len(P), 2)) if UV is None else np.asarray(UV, float).reshape(-1, 2)
        T = np.asarray(T, int).reshape(-1, 3)
        if not len(T):
            return self
        ao = np.ones(len(P)) if ao is None else np.broadcast_to(np.asarray(ao, float), (len(P),)).copy()
        self.tr.append(dict(P=P, N=unit(N), UV=UV, T=T, mat=mat, et=etiqueta, ao=ao))
        return self

    def suma(self, otra):
        self.tr += [dict(t) for t in otra.tr]
        return self

    def copia(self):
        m = Malla()
        m.tr = [{k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in t.items()} for t in self.tr]
        return m

    def espejo(self, uv=None):
        """Copia reflejada en x. uv: función para cambiar sus UV (si no, comparte las del otro lado)."""
        m = self.copia()
        for t in m.tr:
            t["P"][:, 0] *= -1
            t["N"][:, 0] *= -1
            t["T"] = t["T"][:, ::-1].copy()
            if uv is not None:
                t["UV"] = uv(t["UV"], t)
        return m

    def mueve(self, M):
        """Matriz 4 × 4 (admite escala desigual: las normales van con la inversa traspuesta)."""
        M = np.asarray(M, float)
        R = M[:3, :3]
        Ni = np.linalg.inv(R).T
        neg = np.linalg.det(R) < 0
        for t in self.tr:
            t["P"] = t["P"] @ R.T + M[:3, 3]
            t["N"] = unit(t["N"] @ Ni.T)
            if neg:
                t["T"] = t["T"][:, ::-1].copy()
        return self

    def tris(self, mat=None):
        return sum(len(t["T"]) for t in self.tr if mat is None or t["mat"] == mat)

    def mats(self):
        return list(dict.fromkeys(t["mat"] for t in self.tr))

    def junta(self, mat=None, filtro=None):
        """Un solo juego de arreglos por material, con los vértices iguales soldados."""
        ts = [t for t in self.tr if (mat is None or t["mat"] == mat) and (filtro is None or filtro(t))]
        if not ts:
            return None
        off, P, N, UV, T, ao = 0, [], [], [], [], []
        for t in ts:
            P.append(t["P"]); N.append(t["N"]); UV.append(t["UV"]); ao.append(t["ao"])
            T.append(t["T"] + off)
            off += len(t["P"])
        P, N, UV, T, ao = np.concatenate(P), np.concatenate(N), np.concatenate(UV), np.concatenate(T), np.concatenate(ao)
        clave = np.concatenate([np.round(P * 2e4), np.round(N * 200), np.round(UV * 8192), np.round(ao[:, None] * 64)], 1).astype(np.int64)
        _, ini, inv = np.unique(clave, axis=0, return_index=True, return_inverse=True)
        T = inv.reshape(-1)[T]
        buenos = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        return dict(P=P[ini], N=N[ini], UV=UV[ini], T=T[buenos], ao=ao[ini])


# --------------------------------------------------------------------------- matrices
def mt(x=0, y=0, z=0):
    M = np.eye(4)
    M[:3, 3] = x, y, z
    return M


def mr(eje, grados):
    a = np.radians(grados)
    c, s = np.cos(a), np.sin(a)
    M = np.eye(4)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[eje]
    M[i, i] = M[j, j] = c
    M[i, j], M[j, i] = -s, s
    return M


def me(x=1, y=None, z=None):
    return np.diag([x, x if y is None else y, x if z is None else z, 1.0])


def base(X, Y, Z, O=(0, 0, 0)):
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = X, Y, Z, O
    return M
