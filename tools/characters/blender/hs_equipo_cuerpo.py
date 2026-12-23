# Battle de Barrio - equipo táctico: lo que el equipo necesita saber del cuerpo (contornos lisos, huesos, marcas).
# Lee Outfit, Boots, Head_* y Armature de cualquier geo.blend: si el cuerpo cambia, basta con volver a construir.
import bpy, json, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from hs_equipo_lib import *

R_SHIRT, R_SLEEVE, R_GLOVE, R_PANTS = 1, 2, 3, 4


def _co(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def _region(o):
    me = o.data
    if 'region' not in me.attributes:
        return None
    r = np.zeros(len(me.polygons), dtype=np.int32)
    me.attributes['region'].data.foreach_get('value', r)
    return r


def denso(V, F, paso=0.007):
    """Puntos repartidos por las caras (la malla del juego es basta: con solo sus vértices los cortes salen cojos)."""
    out = [V[sorted({i for f in F for i in f})]]
    porlado = {}
    for f in F:
        q = V[list(f)]
        n = int(np.ceil(max(np.linalg.norm(q - np.roll(q, 1, 0), axis=1)) / paso))
        porlado.setdefault((len(f), min(max(n, 1), 12)), []).append(q)
    for (k, n), qs in porlado.items():
        Q = np.array(qs)
        u = (np.arange(n) + .5) / n
        if k == 4:
            a, b = (x.ravel() for x in np.meshgrid(u, u, indexing='ij'))
            w = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], 1)
        else:
            a, b = (x.ravel() for x in np.meshgrid(u, u, indexing='ij'))
            a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
            w = np.stack([1 - a - b, a, b], 1)
            Q = Q[:, :3]
        out.append(np.einsum('nk,mkc->nmc', w, Q).reshape(-1, 3))
    return np.concatenate(out)


class Funda:
    """Contorno convexo de un miembro a lo largo del eje p0→p1: punto(th, s, h). th = 0 al frente, s en metros desde p0."""

    def __init__(self, V, p0, p1, frente=(0, -1, 0), s0=-0.05, s1=0.3, ds=0.008, nth=72, rmax=0.16, suav=3):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        self.p0, self.ax = p0, unit(p1 - p0)
        f = np.asarray(frente, float)
        self.f = unit(f - (f @ self.ax) * self.ax)
        self.l = np.cross(self.ax, self.f)
        self.s = np.arange(s0, s1 + 1e-6, ds)
        self.rmax = rmax
        self.th = np.linspace(-math.pi, math.pi, nth, endpoint=False)
        d = V - p0
        s = d @ self.ax
        X, Y = d @ self.f, d @ self.l
        ok = np.hypot(X, Y) < rmax
        D = np.stack([np.cos(self.th), np.sin(self.th)], 1)
        c = np.cos(self.th[:, None] - self.th[None])
        R = np.zeros((nth, len(self.s)))
        for j, sj in enumerate(self.s):
            q = ok & (np.abs(s - sj) < ds * 1.6)
            if q.sum() < 6:
                R[:, j] = R[:, j - 1] if j else 0
                continue
            sop = (np.stack([X[q], Y[q]], 1) @ D.T).max(axis=0)
            R[:, j] = np.where(c > .05, sop[None] / np.maximum(c, .05), 9).min(axis=1)
        for j in range(len(self.s) - 2, -1, -1):
            if R[:, j].max() <= 0:
                R[:, j] = R[:, j + 1]
        self.R = suaviza(R, suav, cu=True)

    def r(self, th, s):
        n = len(self.th)
        i = (np.asarray(th, float) + math.pi) / (2 * math.pi) * n
        i0 = np.floor(i).astype(int)
        fi = i - i0
        j = np.clip((np.asarray(s, float) - self.s[0]) / (self.s[1] - self.s[0]), 0, len(self.s) - 1.001)
        j0 = np.floor(j).astype(int)
        fj = j - j0
        g = lambda a, b: self.R[a % n, b]
        return (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj

    def punto(self, th, s, h=0.0):
        th, s = np.broadcast_arrays(np.asarray(th, float), np.asarray(s, float))
        r = self.r(th, s) + h
        return self.p0 + s[..., None] * self.ax + (np.cos(th) * r)[..., None] * self.f + (np.sin(th) * r)[..., None] * self.l


class Cuerpo:
    def __init__(self):
        ob = bpy.data.objects
        self.arm = ob['Armature']
        self.info = json.loads(self.arm['info']) if 'info' in self.arm else {}
        self.J = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in self.arm.data.bones}
        self.outfit = ob['Outfit']
        V = _co(self.outfit)
        reg = _region(self.outfit)
        F = [tuple(p.vertices) for p in self.outfit.data.polygons]
        self.V = V
        tor = np.zeros(len(V), bool)
        man = np.zeros(len(V), bool)
        gua = np.zeros(len(V), bool)
        pan = np.zeros(len(V), bool)
        for f, r in zip(F, reg):
            i = list(f)
            if r in (R_SHIRT, R_PANTS):
                tor[i] = True
            if r == R_SLEEVE:
                man[i] = True
            if r == R_GLOVE:
                gua[i] = True
            if r == R_PANTS:
                pan[i] = True
        sel = lambda *rs: denso(V, [f for f, r in zip(F, reg) if r in rs])
        self.vt, self.vm, self.vg, self.vp = sel(R_SHIRT, R_PANTS), sel(R_SLEEVE), sel(R_GLOVE), sel(R_PANTS)
        self.bvh = BVHTree.FromPolygons([tuple(v) for v in V], F)
        self.bvh_tronco = BVHTree.FromPolygons([tuple(v) for v in V], [f for f, r in zip(F, reg) if r in (R_SHIRT, R_PANTS)])
        self.cabezas = sorted([o for o in ob if o.type == 'MESH' and o.name.startswith('Head_f') and 'LOD' not in o.name], key=lambda o: o.name)
        self.Vc = {o.name: denso(_co(o), [tuple(p.vertices) for p in o.data.polygons], .006) for o in self.cabezas}
        self.bvh_c = {o.name: BVHTree.FromPolygons([tuple(v) for v in _co(o)], [tuple(p.vertices) for p in o.data.polygons]) for o in self.cabezas}
        self.tronco = Tronco(self.vt, z0=.92, z1=1.52)
        m = self.info.get('marks', {})
        self.ojo_z = m.get('eye_z', 1.677)
        self.ojo_y = m.get('eye_y', -.136)
        self.cab_c = np.array(m.get('head_c', [0, -.047, 1.683]))
        self.coronilla = m.get('crown_z', 1.791)
        self.oreja = np.array(m.get('ear', [.0918, -.0463, 1.662]))
        self.cintura = self.info.get('waist_z', 1.05)
        self.cuello = self.J['neck_01'][0]
        self.cruce_z = self.J['neck_01'][0][2]

    def rayo(self, o, d, dist=1.0, bvh=None):
        h = (bvh or self.bvh).ray_cast(Vector(o), Vector(d), dist)
        return None if h[0] is None else (np.array(h[0]), np.array(h[1]))
