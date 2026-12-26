# Battle de Barrio - equipo táctico: montaje. Construye todos los componentes sobre el cuerpo que haya en un geo.blend, los
# despliega en un atlas común, hace los LOD, reparte pesos y crea los huesos con balanceo (jig_*).
#
#   blender -b --factory-startup -P tools/characters/blender/hs_equipo.py -- --etapa todo --cuerpo DIR/geo.blend --trabajo DIR2
#     etapas: geo (mallas + atlas → DIR2/equipo.blend, equipo.npz) · horno (mapas en bruto → DIR2/horno/*.npy)
#   python3 -I tools/characters/blender/hs_equipo_texturas.py --trabajo DIR2          (color A/B, normal, ORM → DIR2/tex)
#
# Desde build_human.py:  import hs_equipo; piezas = hs_equipo.monta(DIR2)   (añade G_*, G_*_LOD1, G_*_LOD2 y los huesos jig_*
# al .blend abierto; ver monta()).
import bpy, bmesh, sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from hs_equipo_lib import *
import hs_equipo_cuerpo as CU
import hs_equipo_bolsas as BO
import hs_equipo_chaleco as CH
import hs_equipo_cinturon as CI
import hs_equipo_cabeza as CA

RES = 4096
MX = np.diag([-1.0, 1, 1, 1])

# variantes: piezas de equipo de cada soldado (la cara la pone build_human / SoldierAssets)
BASE = ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_Armband']
VARIANTES = {
    # Lobos: cabeza limpia (casco de corte alto pintado o gorra, cascos de radio a la vista, cara y cuello al aire) y espalda plana, sin mochila
    'lobos_asalto': BASE + ['G_MagsOpen', 'G_PistolMags', 'G_Radio', 'G_Antenna', 'G_PTT', 'G_IFAK', 'G_Tourniquet', 'G_Holster', 'G_KneePads',
                            'G_HelmetHigh', 'G_HeadsetH', 'G_Glasses'],
    'lobos_operador': BASE + ['G_MagsOpen', 'G_Admin', 'G_PistolMags', 'G_Radio', 'G_PTT', 'G_IFAK', 'G_Tourniquet', 'G_ZipTies', 'G_Holster',
                              'G_Cap', 'G_Headset'],
    'lobos_fusilero': BASE + ['G_MagsOpen', 'G_PistolMags', 'G_Dump', 'G_IFAK', 'G_ZipTies', 'G_Tourniquet', 'G_KneePads', 'G_HelmetHigh', 'G_HeadsetH', 'G_NVG'],
    # Cuervos: cabeza de tela (casco con funda y cubrenuca, o chambergo), cara siempre tapada y mochila los tres
    'cuervos_asalto': BASE + ['G_MagsFlap', 'G_Utility', 'G_Dump', 'G_IFAK', 'G_Tourniquet', 'G_KneePads', 'G_Pack', 'G_HelmetCover', 'G_NeckFlap', 'G_ChinGaiter', 'G_Gaiter',
                              'G_Glasses'],
    'cuervos_operador': BASE + ['G_MagsFlap', 'G_Utility', 'G_Radio', 'G_Antenna', 'G_PistolMags', 'G_IFAK', 'G_ZipTies', 'G_Holster', 'G_Pack', 'G_Boonie', 'G_Gaiter'],
    'cuervos_fusilero': BASE + ['G_MagsFlap', 'G_Utility', 'G_Dump', 'G_IFAK', 'G_ZipTies', 'G_Holster', 'G_KneePads', 'G_Pack', 'G_HelmetCover', 'G_NeckFlap', 'G_ChinMask', 'G_Goggles',
                                'G_Balaclava', 'G_GaiterDown'],
}
CARA_PASAMONTANAS = 'Head_f6'


# ------------------------------------------------------------------ pesos
def rota(eje, t):
    """Matriz 3x3 de giro alrededor de un eje unitario."""
    x, y, z = eje
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * (K @ K)


def _campo(a):
    return {'FLOAT_COLOR': 'color', 'FLOAT_VECTOR': 'vector', 'FLOAT': 'value', 'QUATERNION': 'value'}[a.data_type]


class Pesos:
    """Reparto de pesos: rígidos, copiados de la camisa / pantalón / cara (baricéntricos) y mezclas."""

    def __init__(self, cu):
        self.cu = cu
        self.huesos = [b.name for b in cu.arm.data.bones]
        self.rodilla = 'corr_knee_l' in self.huesos
        self.fuentes = {}
        for nom, obs in (('piel', [cu.outfit]), ('cara', [cu.outfit] + [o for o in cu.cabezas if o.name == CARA_PASAMONTANAS])):
            Vs, Fs, Ws, n = [], [], [], 0
            for o in obs:
                V = CU._co(o)
                Vs.append(V)
                Fs += [tuple(i + n for i in p.vertices) for p in o.data.polygons]
                W = np.zeros((len(V), len(self.huesos)))
                mp = {g.index: self.huesos.index(g.name) for g in o.vertex_groups if g.name in self.huesos}
                for v in o.data.vertices:
                    for g in v.groups:
                        if g.group in mp:
                            W[v.index, mp[g.group]] += g.weight
                Ws.append(W)
                n += len(V)
            V, W = np.concatenate(Vs), np.concatenate(Ws)
            # los huesos de la cara no mueven tela: su peso pasa a Head
            H = self.huesos.index('Head')
            for i, b in enumerate(self.huesos):
                p = cu.arm.data.bones[b].parent
                if i != H and p is not None and self._cuelga(b, 'Head'):
                    W[:, H] += W[:, i]
                    W[:, i] = 0
            # correctores y giros: el equipo sigue al hueso que acompañan, salvo que se pidan a mano
            self.fuentes[nom] = (V, Fs, BVHTree.FromPolygons([tuple(v) for v in V], Fs), W / np.maximum(W.sum(1, keepdims=True), 1e-9))

        # pliegues simulados del uniforme (hs_uniforme.py): lo blando que lo abraza los hereda
        me = cu.outfit.data
        self.tdelta = self.tflex = None
        if '_DELTA' in me.attributes and '_FLEX' in me.attributes:
            q = np.zeros(len(me.vertices) * 4)
            me.attributes['_DELTA'].data.foreach_get(_campo(me.attributes['_DELTA']), q)
            q = q.reshape(-1, 4)
            self.tdelta = np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1)            # de ejes glTF a Blender
            q = np.zeros(len(me.vertices) * 4)
            me.attributes['_FLEX'].data.foreach_get(_campo(me.attributes['_FLEX']), q)
            self.tflex = q.reshape(-1, 4)
            self.tV = CU._co(cu.outfit)
            self.tN = np.array([v.normal[:] for v in me.vertices])
            self.kd = KDTree(len(self.tV))
            for i, p in enumerate(self.tV):
                self.kd.insert(p, i)
            self.kd.balance()

    def tela(self, co, k, base=None, radio=.026, suave=.020):
        """(delta en ejes glTF, flex) para que una cinta siga los pliegues de la tela que tapa, montada sobre los que más salen.
        k = cuánto (0..1); donde k = 0 manda `base` = (traslación, flex) rígida (la cazoleta de la rodillera) o nada."""
        n_ = len(co)
        dl, fx = np.zeros((n_, 4)), np.zeros((n_, 4))
        if self.tdelta is None:
            return dl, fx
        co = np.asarray(co, float)
        d, f = np.zeros((n_, 3)), np.zeros((n_, 4))
        for i in np.nonzero(k > .01)[0]:
            q = self.kd.find_range(Vector(co[i]), radio) or [self.kd.find(Vector(co[i]))]
            j = np.array([x[1] for x in q])
            w = np.exp(-(np.array([x[2] for x in q]) / (radio * .6)) ** 2) + 1e-6
            w /= w.sum()
            n = unit((self.tN[j] * w[:, None]).sum(0))
            m = (self.tdelta[j] * w[:, None]).sum(0)
            d[i] = m + n * max(0.0, float((self.tdelta[j] @ n).max() - m @ n)) * .95
            f[i] = (self.tflex[j] * w[:, None]).sum(0)
        # una cinta no se arruga como la tela de debajo: se promedia a lo largo de ella misma
        q = np.nonzero(k > .01)[0]
        if len(q):
            D2 = np.linalg.norm(co[q][:, None] - co[q][None], axis=2)
            w = np.exp(-(D2 / suave) ** 2)
            w /= w.sum(1, keepdims=True)
            for _ in range(2):
                d[q], f[q] = w @ d[q], w @ f[q]
        kk = np.asarray(k, float)[:, None]
        if base is not None:
            T, F = base(co)
            d, f = d * kk + T * (1 - kk), f * kk + F * (1 - kk)
        else:
            d = d * kk
        dl[:, :3] = np.stack([d[:, 0], d[:, 2], -d[:, 1]], 1)
        return dl, f

    def rodilla_tela(self, a, ax, s, giro=1.47):
        """Traslación rígida de la cazoleta al flexionar del todo (giro, rad): lo que se mueve la tela que cubre, vista desde corr_knee.
        Cuenta la mezcla de huesos (la tela se encoge hacia la articulación) y los pliegues simulados; se apoya en lo que más sale."""
        if self.tdelta is None:
            return np.zeros(3), np.zeros(4)
        W = self.fuentes['piel'][3]
        q = self.tV - a
        h = q @ ax
        r = q - h[:, None] * ax
        rn = np.linalg.norm(r, axis=1)
        m = (np.abs(h) < .050) & (rn < .16) & (-r[:, 1] > .75 * rn)
        eje = unit(np.array([1.0, 0, 0]) - ax * ax[0])                # bisagra de la rodilla
        abajo = np.array(['calf' in x or 'foot' in x or 'ball' in x for x in self.huesos])
        medio = np.array(['corr_knee' in x for x in self.huesos])
        wc, wm = W[m][:, abajo & ~medio].sum(1)[:, None], W[m][:, medio].sum(1)[:, None]
        # el sentido bueno es el que lleva la pantorrilla hacia atrás (+Y)
        sg = 1.0 if (rota(eje, giro) @ ax)[1] > 0 else -1.0
        F = np.zeros(4)
        F[1 if s == 'l' else 3] = -1.0                                # telaMaterial.js: negativo = pierna; 1 rodilla_i, 3 rodilla_d
        n = unit(self.tN[m].mean(0))
        T = []
        for k in (.5, 1.0):
            Rc, Rm = rota(eje, sg * giro * k), rota(eje, sg * giro * k / 2)
            p = q[m] + self.tdelta[m] * (-self.tflex[m][:, [1 if s == 'l' else 3]]).clip(0) * k
            v = p * (1 - wc - wm) + (p @ Rc.T) * wc + (p @ Rm.T) * wm
            d = v @ Rm - q[m]                                         # en el marco de corr_knee
            t = d.mean(0)
            T.append((t + n * (np.percentile(d @ n, 70) - t @ n)) / k)
        # a media flexión la tela sale más de lo que da la recta: manda la que deja la cazoleta más fuera, a medias
        t = T[1] + n * max(0.0, (T[0] - T[1]) @ n) * .25
        return t, F

    def _cuelga(self, b, raiz):
        p = self.cu.arm.data.bones[b]
        while p is not None:
            if p.name == raiz:
                return True
            p = p.parent
        return False

    def rig(self, d, n):
        W = np.zeros((n, len(self.huesos)))
        for k, w in d.items():
            W[:, self.huesos.index(k)] = w
        return W / W.sum(1, keepdims=True)

    def piel(self, co, rigidez=0.0, fuente='piel', quita=()):
        V, F, bvh, W = self.fuentes[fuente]
        out = np.zeros((len(co), W.shape[1]))
        for i, p in enumerate(co):
            q, _, fi, _ = bvh.find_nearest(Vector(p))
            f = F[fi]
            P = V[list(f)]
            d = 1 / (np.linalg.norm(P - np.array(q), axis=1) + 1e-4) ** 2
            out[i] = (W[list(f)] * d[:, None]).sum(0) / d.sum()
        for a, b in quita:                                  # (hueso, hueso que hereda su peso)
            ia, ib = self.huesos.index(a), self.huesos.index(b)
            out[:, ib] += out[:, ia]
            out[:, ia] = 0
        if rigidez:
            out = out * (1 - rigidez) + out.mean(0, keepdims=True) * rigidez
        return out / out.sum(1, keepdims=True)

    @staticmethod
    def limpia(W, n=4, minimo=.02):
        W = np.where(W < minimo, 0, W)
        if W.shape[1] > n:
            corte = np.sort(W, axis=1)[:, -n][:, None]
            W = np.where(W < corte, 0, W)
        return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


TIPO_TELA = 'FLOAT_COLOR'                                   # se cambia al del uniforme si es otro
PECHO = {'spine_03': .78, 'spine_02': .22}
PELVIS = {'pelvis': 1.0}


def huesos_balanceo(cu, sitios):
    """Huesos auxiliares con balanceo (cabeza = punto del que cuelga, hacia donde cae la cola)."""
    out = []
    for n, (padre, cab, cola, par) in sitios.items():
        out.append(dict(nombre=n, padre=padre, cabeza=[float(x) for x in cab], cola=[float(x) for x in cola], **par))
    return out


# ------------------------------------------------------------------ catálogo de componentes
class C:
    """Un componente: alta + baja + colocaciones [(pieza, matriz o None, pesos)]. lod = (proporción LOD1, LOD2); None = desaparece."""

    def __init__(self, nombre, A, B, inst, lod=(.45, .14), jaula=.0035, tela=None, rigida=None, suave=.020):
        self.nombre, self.A, self.B, self.inst, self.lod, self.jaula = nombre, A, B, inst, lod, jaula
        self.suave = suave                                   # m: a lo largo de cuánto se promedia lo que sigue a la tela
        self.rigida = rigida                                 # rigida(co) → (traslación, flex) donde tela = 0
        self.tela = tela                                     # tela(co) → 0..1: cuánto sigue los pliegues del uniforme


def construye(cu, solo=None, log=print):
    t0 = time.time()
    P = Pesos(cu)
    hz = cu.huesos if hasattr(cu, 'huesos') else None
    L = []
    pecho = lambda co: P.rig(PECHO, len(co))
    pelvis = lambda co: P.rig(PELVIS, len(co))
    cabeza = lambda co: P.rig({'Head': 1}, len(co))
    jig = lambda n: (lambda co: {'jig': n})
    I = np.eye(4)
    pd, A, B = CH.placa_delantera(cu)
    L.append(C('placa_delantera', A, B, [('G_PlateFront', None, pecho)], (.42, ('casco', 12))))
    pt, A, B = CH.placa_trasera(cu)
    L.append(C('placa_trasera', A, B, [('G_PlateBack', None, pecho)], (.36, ('casco', 12))))
    A, B, (Ch, Nh, Th) = CH.hombreras(cu, pd, pt)
    tirante = A

    def w_hombro(co):
        W = P.piel(co, .0, quita=(('upperarm_l', 'clavicle_l'), ('upperarm_r', 'clavicle_r')))
        s = np.sign(co[:, 0].mean())
        i = np.linalg.norm(co[:, None] - Ch[None] * [s, 1, 1], axis=2).argmin(1)
        d = i / (len(Ch) - 1)
        lado = (co[:, 0] - Ch[i, 0] * s) * s                              # m hacia el brazo desde el eje de la cincha
        # reparto entre pecho y clavícula: los cabos van con las placas; sobre el hombro manda la camisa que hay debajo, más por fuera que
        # por dentro, para que al encarar el arma la almohadilla suba con el hombro sin despegarse de la placa
        k = sstep(.16, .40, d) * sstep(.86, .64, d) * (.70 + .28 * sstep(-.020, .026, lado))
        w_hombro.k = k
        return W * k[:, None] + P.rig(PECHO, len(co)) * (1 - k[:, None])
    L.append(C('hombrera', A, B, [('G_Straps', None, w_hombro), ('G_Straps', MX, w_hombro)], (.338, .19), tela=lambda co: (w_hombro(co), w_hombro.k)[1]))
    S, Se, A, B, f = CH.faja(cu, pd, pt)

    def w_faja(co):
        return P.rig(PECHO, len(co)) * .7 + P.piel(co, .6, quita=(('upperarm_l', 'spine_03'), ('upperarm_r', 'spine_03'), ('clavicle_l', 'spine_03'), ('clavicle_r', 'spine_03'))) * .3
    L.append(C('faja', A, B, [('G_Cummerbund', None, w_faja), ('G_Cummerbund', MX, w_faja)], (.40, .16)))
    cint, A, B = CI.cinturon(cu)
    w_cint = lambda co: P.rig({'pelvis': .85, 'spine_01': .15}, len(co))
    L.append(C('cinturon', A, B, [('G_Belt', None, w_cint)], (.279, .099)))
    # ---- cargadores
    A, B, _ = BO.portacargador_abierto()
    L.append(C('mag_abierto', A, B, [('G_MagsOpen', pd.sitio(a, .012, alto=.130), pecho) for a in (-.084, 0, .084)], (.42, ('casco', 8))))
    A, B, _ = BO.portacargador_tapa()
    L.append(C('mag_tapa', A, B, [('G_MagsFlap', pd.sitio(a, .010, alto=.140), pecho) for a in (-.086, 0, .086)], (.36, ('casco', 8))))
    A, B, _ = BO.bolsa_admin()
    L.append(C('admin', A, B, [('G_Admin', pd.sitio(0, pd.H - .126, alto=.105), pecho)], (.5, ('casco', 8))))
    # ---- radio, antena y pulsador
    A, B, _, pa = BO.bolsa_radio()
    Mr = en_sup(Se, f['L'] * .66, .022, .0020)
    L.append(C('radio', A, B, [('G_Radio', Mr, w_faja)], (.45, ('casco', 10))))
    A, B = BO.antena()
    Ma = Mr @ tras(*pa)
    L.append(C('antena', A, B, [('G_Antenna', Ma, jig('jig_antena'))], (.6, .3), jaula=.003))
    A, B = pulsador(pd, Mr @ tras(*pa), Ch, Nh, Se, f)
    L.append(C('pulsador', A, B, [('G_PTT', None, pecho)], (.35, None), jaula=.003))
    # ---- bolsas del cinturón
    A, B, _ = BO.porta_pistola()
    L.append(C('porta_pistola', A, B, [('G_PistolMags', cint.sitio(76, -.078), pelvis)], (.45, ('casco', 8))))
    A, B, _ = BO.botiquin()
    Mb = cint.sitio(180, -.102)
    L.append(C('botiquin', A, B, [('G_IFAK', Mb, jig('jig_botiquin'))], (.5, ('casco', 8))))
    A, B = BO.bolsa_descarga()
    Md = cint.sitio(127, -.074)
    L.append(C('descarga', A, B, [('G_Dump', Md, jig('jig_descarga'))], (.6, ('casco', 10))))
    A, B, _ = BO.bolsa_utilidad()
    Mu = MX @ en_sup(Se, f['L'] * .66, .006, .0020) @ MX
    L.append(C('utilidad', A, B, [('G_Utility', Mu, w_faja)], (.42, ('casco', 8))))
    A, B = BO.torniquete()
    L.append(C('torniquete', A, B, [('G_Tourniquet', cint.sitio(-58, -.002, .0150), pelvis, BO.curva())], (.4, ('casco', 8)), jaula=.003))
    # bridas y mosquetón cuelgan juntos detrás a la derecha
    A, B = BO.bridas()
    Mz = cint.sitio(-137, 0, .0165)
    a2, b2 = BO.mosqueton()
    Mm = tras(.052, -.022, .003)
    A.une(a2, Mm)
    B.une(b2, Mm)
    L.append(C('bridas', A, B, [('G_ZipTies', Mz, jig('jig_bridas'))], (.35, None), jaula=.003))
    # ---- pierna
    A, B = CI.funda_pistola()
    Mf, Ac, Bc, F = CI.pernera(cu, cint)
    L.append(C('funda_pistola', A, B, [('G_Holster', Mf, jig('jig_funda'))], (.5, ('casco', 12))))
    zc = cint.sitio(-88)[2, 3]

    def w_pernera(co):
        W = P.piel(co, .05)
        k = sstep(Mf[2, 3] + .10, zc - .01, co[:, 2])[:, None]
        return W * (1 - k) + P.rig(PELVIS, len(co)) * k
    L.append(C('pernera', Ac, Bc, [('G_Holster', None, w_pernera)], (.55, None), jaula=.003, tela=lambda co: sstep(Mf[2, 3] + .10, Mf[2, 3] + .075, co[:, 2])))
    A, B, ce = CI.rodillera(cu, 'l')

    def detras(co):
        s = 'l' if co[:, 0].mean() > 0 else 'r'
        a, b = cu.J['calf_' + s]
        ax = unit(b - a)
        q = co - a
        q = unit(q - (q @ ax)[:, None] * ax)
        return sstep(.42, -.10, -q[:, 1])
    Tr = {}
    for s_ in 'lr':
        a_, b_ = cu.J['calf_' + s_]
        Tr[s_] = P.rodilla_tela(a_, unit(b_ - a_), s_)
        print('   cazoleta', s_, 'acompaña a la tela (mm)', np.round(Tr[s_][0] * 1000, 1))

    def w_rodilla(co):
        s = 'l' if co[:, 0].mean() > 0 else 'r'
        if P.rodilla:                                        # la cazoleta va con la rodilla; las cintas, por detrás, con la tela
            k = detras(co)[:, None]
            return P.rig({f'corr_knee_{s}': 1}, len(co)) * (1 - k) + P.piel(co, .05) * k
        return P.rig({f'thigh_{s}': .5, f'calf_{s}': .5}, len(co))
    L.append(C('rodillera', A, B, [('G_KneePads', None, w_rodilla, ce[0]), ('G_KneePads', MX, w_rodilla, ce[1])], (.310, ('casco', 13)), tela=detras, rigida=lambda co: Tr['l' if co[:, 0].mean() > 0 else 'r']))
    A, B, ce = CI.brazalete(cu)

    def w_brazo(co):
        s = 'l' if co[:, 0].mean() > 0 else 'r'
        return P.piel(co, .05)
    L.append(C('brazalete', A, B, [('G_Armband', None, w_brazo, ce[0]), ('G_Armband', MX, w_brazo, ce[1])], (.303, .165), tela=lambda co: np.ones(len(co)), suave=.024))
    # ---- mochila
    A, B, _ = CH.mochila()
    Mp = pt.sitio(0, -.028, .0035, alto=.36)
    L.append(C('mochila', A, B, [('G_Pack', Mp, jig('jig_mochila'))], (.34, ('casco', 14))))
    A, B = enganches_mochila(Mp, Ch, Nh)
    L.append(C('enganche_mochila', A, B, [('G_Pack', None, pecho), ('G_Pack', MX, pecho)], (.6, None), jaula=.003))
    log('tronco', round(time.time() - t0, 1))
    # ---- cabeza
    w_tela = lambda co: P.piel(co, 0, 'cara', quita=(('clavicle_l', 'spine_03'), ('clavicle_r', 'spine_03'), ('upperarm_l', 'spine_03'), ('upperarm_r', 'spine_03')))

    def w_braga(co):
        """Como la camisa, salvo lo que queda bajo la hombrera, que va con ella: con pesos distintos la atravesaba al encarar el arma."""
        co = np.asarray(co, float)
        W, w_braga.k = w_tela(co), np.zeros(len(co))
        for s in (-1, 1):
            d = np.linalg.norm(co[:, None] - Ch[None] * [s, 1, 1], axis=2).min(1)
            k = sstep(.055, .025, d) * (co[:, 0] * s > .02)
            j = np.nonzero(k > 0)[0]
            if len(j):
                W[j] = W[j] * (1 - k[j])[:, None] + w_hombro(co[j]) * k[j][:, None]
                w_braga.k[j] = k[j] * w_hombro.k
        return W
    t_braga = lambda co: (w_braga(co), w_braga.k)[1]
    Aa, Ba = CA.braga(cu, True)
    ajusta_tela(cu, Aa, Ba, ('Head_f5', 'Head_f3'))            # la llevan subida dos caras
    bajo_hombrera(Aa, Ba, Ch, Nh, Th)
    L.append(C('braga_alta', Aa, Ba, [('G_Gaiter', None, w_braga)], (.20, .06), tela=t_braga, jaula=.0050))
    A, B = CA.braga(cu, False, 9)
    Ap, Bp = CA.pasamontanas(cu, CARA_PASAMONTANAS)
    ajusta_tela(cu, Ap, Bp, (CARA_PASAMONTANAS,), cuello=False)
    ajusta_tela(cu, A, B, ('Head_f2', 'Head_f3', CARA_PASAMONTANAS), np.concatenate(Ap.V)[::7])
    bajo_hombrera(A, B, Ch, Nh, Th)
    L.append(C('braga_baja', A, B, [('G_GaiterDown', None, w_braga)], (.18, .055), tela=t_braga, jaula=.0050))
    L.append(C('pasamontanas', Ap, Bp, [('G_Balaclava', None, w_tela)], (.40, .12), jaula=.0045))
    arbol = lambda a: BVHTree.FromPolygons(np.concatenate(a.V).tolist(), [tuple(map(int, f)) for f in a.Q[0]])
    telas = {'braga': arbol(Aa), 'mascara': arbol(Ap)}
    V, A, B = CA.casco_alto(cu)
    L.append(C('casco_alto', A, B, [('G_HelmetHigh', None, cabeza)], (.223, .085), jaula=.0045))
    A, B = CA.visor_plegado()
    L.append(C('visor', A, B, [('G_NVG', en_sup(V.sup(0, cu.ojo_z + .083), 0, 0, .0062), cabeza)], (.338, .120)))

    def w_cascos(co):
        """el cable baja de la cabeza al chaleco"""
        k = sstep(cu.ojo_z - .070, cu.cuello[2] - .02, co[:, 2]) * (co[:, 1] > cu.ojo_y + .075)
        return P.rig({'Head': 1}, len(co)) * (1 - k)[:, None] + P.rig({'neck_01': .4, 'spine_03': .6}, len(co)) * k[:, None]
    A, B = CA.cascos_radio(cu, False, V)
    L.append(C('cascos_casco', A, B, [('G_HeadsetH', None, w_cascos)], (.288, .086)))
    Vg, Ag, Bg = CA.gorra(cu)
    A, B = CA.cascos_radio(cu, True, Vg)
    L.append(C('cascos_diadema', A, B, [('G_Headset', None, w_cascos)], (.272, .082)))
    Vf, A, B, _ = CA.casco_funda(cu)
    L.append(C('casco_funda', A, B, [('G_HelmetCover', None, cabeza)], (.223, .085), jaula=.0055))
    for nom, pza in (('braga', 'G_ChinGaiter'), ('mascara', 'G_ChinMask')):      # barboquejo del casco de Cuervos, por encima de la tela
        cu.sobre = [telas[nom]]
        A, B = Alta(), Baja()
        CA.barboquejo(cu, Vf, A, B, az_d=56, az_t=120)
        cu.sobre = []
        L.append(C('barboquejo_' + nom, A, B, [(pza, None, cabeza)], (.45, .14), jaula=.0040))
    # cubrenuca de los Cuervos, colgado del casco con funda
    espejo = Alta()
    espejo.une(tirante, MX)
    sobre_ = lambda a: BVHTree.FromPolygons(np.concatenate(a.V).tolist(), [tuple(map(int, f)) for q in a.Q for f in q])
    A, B = CA.cubrenuca(cu, Vf, [sobre_(tirante), sobre_(espejo), telas['braga'], telas['mascara']])

    def w_nuca(co):
        """arriba va con el casco; el bajo se reparte entre cabeza, cuello y pecho, como un paño que roza los hombros"""
        k = sstep(cu.ojo_z - .045, cu.ojo_z - .150, co[:, 2])[:, None]
        return P.rig({'Head': 1}, len(co)) * (1 - .62 * k) + P.rig({'neck_01': .55, 'spine_03': .45}, len(co)) * .62 * k
    L.append(C('cubrenuca', A, B, [('G_NeckFlap', None, w_nuca)], (.42, .16), jaula=.0050))
    A, B = CA.antiparras(cu, Vf)
    L.append(C('antiparras', A, B, [('G_Goggles', None, cabeza)], (.310, .124)))
    L.append(C('gorra', Ag, Bg, [('G_Cap', None, cabeza)], (.211, .085)))
    _, A, B = CA.chambergo(cu)
    L.append(C('chambergo', A, B, [('G_Boonie', None, cabeza)], (.224, .085), jaula=.0045))
    A, B = CA.gafas(cu)
    L.append(C('gafas', A, B, [('G_Glasses', None, cabeza)], (.5, .22), jaula=.003))
    log('cabeza', round(time.time() - t0, 1))
    pto = lambda M, *q: (M @ np.array([*q, 1.0]))[:3]
    J = huesos_balanceo(cu, {
        'jig_mochila': ('spine_03', pto(Mp, 0, .37, 0), pto(Mp, 0, .22, .02), dict(hz=3.4, amort=.42, tope=.045)),
        'jig_antena': ('spine_03', pto(Ma, 0, 0, 0), pto(Ma, 0, .16, 0), dict(hz=5.2, amort=.10, tope=.30)),
        'jig_descarga': ('pelvis', pto(Md, 0, .075, 0), pto(Md, 0, -.05, .02), dict(hz=2.3, amort=.22, tope=.22)),
        'jig_botiquin': ('pelvis', pto(Mb, 0, .10, 0), pto(Mb, 0, -.02, .02), dict(hz=3.2, amort=.38, tope=.07)),
        'jig_bridas': ('pelvis', pto(Mz, 0, .01, 0), pto(Mz, 0, -.12, 0), dict(hz=2.7, amort=.16, tope=.30)),
        'jig_funda': ('thigh_r', pto(Mf, 0, .085, 0), pto(Mf, 0, -.10, .02), dict(hz=4.4, amort=.45, tope=.05)),
    })
    if solo:
        L = [c for c in L if c.nombre in solo]
    return L, P, J


def bajo_hombrera(A, B, Ch, Nh, Th):
    """La falda de la braga se mete por debajo de las almohadillas de los tirantes: sin esto las cruzaba con un canto dentado."""
    n = len(Ch)
    i0, i1 = int(.25 * n), int(.76 * n)
    C, N, T = Ch[i0:i1], unit(Nh[i0:i1]), unit(Th[i0:i1])
    Bn = unit(np.cross(T, N))

    def baja(V):
        V = np.array(V, float)
        s = np.where(V[:, 0] < 0, -1.0, 1.0)
        Q = V * np.stack([s, 0 * s + 1, 0 * s + 1], 1)
        cerca = np.nonzero(np.linalg.norm(Q[:, None] - C[None, ::4], axis=2).min(1) < .095)[0]
        for k in range(0, len(cerca), 4000):
            i = cerca[k:k + 4000]
            d = Q[i][:, None] - C[None]
            j = np.abs((d * T[None]).sum(2)).argmin(1)
            d = Q[i] - C[j]
            h, l = (d * N[j]).sum(1), np.abs((d * Bn[j]).sum(1))
            fin = np.abs((d * T[j]).sum(1)) < .012                              # más allá de los cabos no se toca
            tapa = -.0030 + .034 * np.clip((l - .0305) / .019, 0, None) ** 1.5
            m = fin & (h > tapa) & (l < .0500) & (h < .05)
            Q[i[m]] += N[j[m]] * (tapa - h)[m][:, None]
            # y el bajo acaba bajo el centro de la almohadilla: lo que seguía hacia el brazo se recoge (sin arista) hacia el cuello
            haz = np.where(Bn[j, 0] > 0, 1.0, -1.0)
            y = ((Q[i] - C[j]) * Bn[j]).sum(1) * haz
            m = fin & (y > -.014) & (y < .09) & (np.abs(h) < .05)
            Q[i[m]] += Bn[j[m]] * (haz * (-.014 + .012 * (1 - np.exp(-(y + .014) / .012)) - y))[m][:, None]
        return Q * np.stack([s, 0 * s + 1, 0 * s + 1], 1)
    A.V = [baja(v) for v in A.V]
    for t in B.t:
        t['V'] = baja(np.asarray(t['V'], float))


def ajusta_tela(cu, A, B, caras, mas=None, cuello=True):
    """Braga y pasamontañas: ni nariz, ni orejas, ni barba de las caras que los llevan asoman por la tela (alta y baja a la vez)."""
    eje = CA._tubo_cuello(cu, None)
    ctr = lambda Q: np.stack([0 * Q[:, 2], eje(Q[:, 2]), Q[:, 2]], -1)
    P = [cu.Vc[c] for c in caras]
    for c in caras:
        h = bpy.data.objects.get(c.replace('Head_', 'Hair_'))
        if h is not None:                                     # barba y pelo, sin las cejas (van en la abertura)
            q = np.array([v.co for v in h.data.vertices])
            P.append(q[np.abs(q[:, 2] - cu.ojo_z) > .034])
    if mas is not None:
        P.append(mas)
    P = np.concatenate(P)
    P = P[(P[:, 2] > cu.cuello[2] - .03) & (P[:, 2] < cu.ojo_z + .045)]
    if cuello:                                                # el cuello de la camisa queda por dentro
        q = cu.vt[cu.vt[:, 2] > cu.cuello[2] - .015]
        P = np.vstack([P, q[np.hypot(q[:, 0], q[:, 1] - eje(q[:, 2])) < .105]])
    n = ajusta(A, B, ctr, P)
    print('   tela sobre', caras, 'empujes', n, flush=True)


# ------------------------------------------------------------------ piezas que unen otras
def pulsador(pd, Mr, Ch, Nh, Se, f):
    """Pulsador de radio en la hombrera izquierda y cable rizado hasta la emisora."""
    A, B = Alta(), Baja()
    S = pd.ext
    P0, N0 = Ch[20] + Nh[20] * .0052, Nh[20]
    T = unit(Ch[22] - Ch[18])
    up = T
    M = mat4(pd.sitio(.086, pd.H - .060, .001)[:3, 3], *(pd.sitio(.086, pd.H - .060)[:3, :3].T))
    A.bm(bm_extruye(redondea([(-.014, -.030), (.014, -.030), (.017, -.010), (.017, .022), (.010, .030), (-.010, .030), (-.017, .022), (-.017, -.010)], .005), .0165, .0038, 4), 'polimero', M)
    A.bm(bm_torno([(0, .0055), (.0085, .0050), (.0098, .0036), (.0102, 0)][::-1], 30), 'goma', M @ tras(0, .007, .0160))
    A.bm(bm_torno([(.0112, .0022), (.0126, .0018), (.0130, 0)][::-1], 30), 'polimero', M @ tras(0, .007, .0160))
    A.bm(bm_caja(.016, .0060, .0030, .0012, 2), 'goma', M @ tras(0, -.016, .0168))
    for s in (-1, 1):
        A.une(tornillo(.0020), M @ tras(s * .0105, .0245, .0160))
    B.bm(bm_extruye(redondea([(-.014, -.030), (.014, -.030), (.017, -.010), (.017, .022), (.010, .030), (-.010, .030), (-.017, .022), (-.017, -.010)], 0, n=0), .0170, .0032, 1, bisel_abajo=False), M, quita=lambda f: f.normal.z < -.9)
    B.bm(bm_torno([(0, .0058), (.0092, .0046), (.0125, 0)][::-1], 10), M @ tras(0, .007, .0165))
    # cable rizado: del pulsador a la emisora por el costado de la placa
    a = (M @ np.array([.004, -.031, .009, 1]))[:3]
    b = (Mr @ np.array([-.010, .002, .004, 1]))[:3]
    # baja pegado al canto de la placa y sigue el borde de arriba de la faja, por debajo del brazo
    y = pd.H - .150
    e1 = pd.sitio(pd.W0 - .012, y + .045, .004)[:3, 3]
    e2 = pd.sitio(pd.W0 - .002, y - .035, .001)[:3, 3]
    fa = []
    for q in (.20, .32, .44):
        P_, N_ = Se.ev(np.float64(f['L'] * q), np.float64(f['alto'] - .010))
        fa.append(P_ + N_ * .0062)
    C_ = camino(np.array([a, a - pd.up * .014 + pd.n * .002, e1, e2, *fa, b + (fa[-1] - b) * .25 + np.array([0, 0, .016]), b + np.array([0, 0, .008]), b]), .0008, suav=24)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C_, axis=0), axis=1))])
    T, N, Bn = marcos(C_)
    amp = .0036 * sstep(.018, .034, s) * sstep(s[-1] - .012, s[-1] - .030, s)
    fase = s / .0046 * 2 * math.pi
    H = C_ + (N * np.cos(fase)[:, None] + Bn * np.sin(fase)[:, None]) * amp[:, None]
    q = np.linspace(0, 1, 2200)
    sH = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(H, axis=0), axis=1))])
    H = np.stack([np.interp(q * sH[-1], sH, H[:, k]) for k in range(3)], 1)
    tubo(A, H, .00135, 'goma', seg=8)
    k = np.linspace(0, len(C_) - 1, 15).astype(int)
    B.tubo(C_[k], .0048, seg=6, escala=np.maximum(amp[k] / .0036, .36))
    return A, B


def enganches_mochila(Mp, Ch, Nh):
    """Cincha corta con hebilla que sujeta la mochila a la hombrera (lado +X; el otro es su espejo)."""
    A, B = Alta(), Baja()
    # el eje x de la espalda apunta a −X: el lado +X del cuerpo es x negativa de la mochila
    p0 = (Mp @ np.array([-.082, .372, .030, 1]))[:3]
    i = 66
    p1, n1 = Ch[i] + Nh[i] * .0098, Nh[i]
    p2 = Ch[i - 9] + Nh[i - 9] * .0098
    C_ = camino(np.array([p0 + [0, 0, -.004], p0 + [0, .004, .010], .5 * (p0 + p1) + [0, .010, .012], p1, p2]), .002, suav=6)
    N = unit(np.array([0, .75, .75]) * np.ones((len(C_), 3)) + n1 * np.linspace(0, 1.5, len(C_))[:, None])
    cinta(A, C_, N, .025, .0018, borde=.0035)
    j = int(len(C_) * .55)
    T = unit(C_[j + 1] - C_[j - 1])
    H = hebilla_rapida(.025)
    M = mat4(C_[j] + N[j] * .0016, np.cross(T, N[j]), T, N[j])
    A.une(H, M)
    k = np.linspace(0, len(C_) - 1, 7).astype(int)
    B.cinta(C_[k], N[k], .0255, .0022, dorso=True)
    B.bm(bm_caja(.034, .038, .0080, .002, 1), M @ tras(0, .004, .0036), dens=.8)
    return A, B


# ------------------------------------------------------------------ despliegue y atlas
def despliega(V, F, ang=54):
    """Cartas por crecimiento de regiones sobre la dirección media (para cajas y tornos): [(caras, uv por esquina)]."""
    fn = []
    for f in F:
        q = V[f]
        n = np.zeros(3)
        for i in range(1, len(f) - 1):
            n += np.cross(q[i] - q[0], q[i + 1] - q[0])
        fn.append(n)
    fn = np.array(fn)
    ar = np.linalg.norm(fn, axis=1) * .5
    nn = unit(fn)
    ed = {}
    for k, f in enumerate(F):
        for a, b in zip(f, f[1:] + f[:1]):
            ed.setdefault((min(a, b), max(a, b)), []).append(k)
    vec = [[] for _ in F]
    for l in ed.values():
        for a in l:
            vec[a] += [b for b in l if b != a]
    libre = np.ones(len(F), bool)
    out = []
    c0 = math.cos(math.radians(ang))
    for s in np.argsort(-ar):
        if not libre[s]:
            continue
        libre[s] = False
        gr, cola, m = [s], [s], fn[s].copy()
        while cola:
            i = cola.pop(0)
            for j in vec[i]:
                if libre[j] and nn[j] @ unit(m) > c0 and nn[j] @ nn[s] > c0 * .9:
                    libre[j] = False
                    gr.append(j)
                    cola.append(j)
                    m = m + fn[j]
        n = unit(m)
        x = np.cross([0, 0, 1.0] if abs(n[2]) < .8 else [0, 1.0, 0], n)
        x = unit(x)
        y = np.cross(n, x)
        ids = sorted({i for k in gr for i in F[k]})
        Q = np.stack([V[ids] @ x, V[ids] @ y], 1)
        # giro de área mínima
        h = goma2d(Q)
        mej = None
        for a, b in zip(h, np.roll(h, -1, 0)):
            t = math.atan2(*(b - a)[::-1])
            R = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
            q = h @ R.T
            s_ = np.ptp(q, axis=0)
            if mej is None or s_[0] * s_[1] < mej[0]:
                mej = (s_[0] * s_[1], R)
        R = mej[1] if mej else np.eye(2)
        uv = {i: tuple(p) for i, p in zip(ids, Q @ R.T)}
        out.append((gr, [[uv[i] for i in F[k]] for k in gr]))
    return out


def malla_baja(B):
    """Junta los trozos de una Baja: V, F (listas), UV en metros por esquina, carta por cara, densidad por carta."""
    V, F, U, K, D, n = [], [], [], [], [], 0
    for t in B.t:
        v = np.asarray(t['V'], float)
        if t['U'] is not None:
            for f, u in zip(t['F'], t['U']):
                F.append([i + n for i in f])
                U.append([tuple(map(float, p)) for p in u])
                K.append(len(D))
            D.append(t['dens'])
        else:
            for gr, us in despliega(v, t['F']):
                for k, u in zip(gr, us):
                    F.append([i + n for i in t['F'][k]])
                    U.append(u)
                    K.append(len(D))
                D.append(t['dens'])
        V.append(v)
        n += len(v)
    V = np.concatenate(V)
    # fuera caras con vértices repetidos o puntos coincidentes, y caras gemelas (Blender no las admite)
    vistas, ok = set(), []
    for i, f in enumerate(F):
        s = [k for k in range(len(f)) if np.abs(V[f[k]] - V[f[k - 1]]).max() > 2e-6]
        F[i], U[i] = [f[k] for k in s], [U[i][k] for k in s]
        cl = tuple(sorted(F[i]))
        ok.append(len(set(F[i])) == len(F[i]) >= 3 and cl not in vistas)
        vistas.add(cl)
    if not np.isfinite(V).all():
        raise ValueError('vértices no finitos')
    F, U, K = [f for f, o in zip(F, ok) if o], [u for u, o in zip(U, ok) if o], np.array(K)[np.array(ok)]
    # se renumeran las cartas que queden
    q, K = np.unique(K, return_inverse=True)
    return V, F, U, K.ravel(), np.array(D)[q]


def empaqueta(rects, W, H):
    """Horizonte (skyline) con giro de 90°: rects [(w, h)] en píxeles → [(x, y, girado)] o None si no caben."""
    orden = sorted(range(len(rects)), key=lambda i: (-max(rects[i]), -min(rects[i])))
    cielo = [(0, 0, W)]                                 # x, y, ancho
    out = [None] * len(rects)
    for i in orden:
        mejor = None
        for gir in (0, 1):
            w, h = rects[i] if not gir else rects[i][::-1]
            for k in range(len(cielo)):
                x = cielo[k][0]
                if x + w > W:
                    break
                y, r, j, perd = 0, w, k, 0
                while r > 0:
                    y = max(y, cielo[j][1])
                    r -= cielo[j][2]
                    j += 1
                if y + h > H:
                    continue
                r, j = w, k
                while r > 0:
                    perd += (y - cielo[j][1]) * min(r, cielo[j][2])
                    r -= cielo[j][2]
                    j += 1
                c = (y + h, perd, x)
                if mejor is None or c < mejor[0]:
                    mejor = (c, x, y, w, h, gir, k)
        if mejor is None:
            return None
        _, x, y, w, h, gir, k = mejor
        out[i] = (x, y, gir)
        nuevo = [s for s in cielo if s[0] + s[2] <= x]
        nuevo.append((x, y + h, w))
        for s in cielo:
            a, b = max(s[0], x + w), s[0] + s[2]
            if b > x + w:
                nuevo.append((a, s[1], b - a))
        nuevo.sort()
        cielo = []
        for s in nuevo:
            if cielo and cielo[-1][1] == s[1]:
                cielo[-1] = (cielo[-1][0], s[1], cielo[-1][2] + s[2])
            else:
                cielo.append(s)
    return out


def atlas(bajas, res=RES, pad=3, log=print):
    """Coloca las cartas de todos los componentes. bajas = {nombre: (V, F, U, K, D)}. Añade UV 0..1 por esquina; devuelve px/m."""
    cartas = []
    for nom, (V, F, U, K, D) in bajas.items():
        for c in range(len(D)):
            ids = np.nonzero(K == c)[0]
            q = np.array([p for i in ids for p in U[i]])
            cartas.append((nom, c, ids, q.min(0), np.ptp(q, axis=0) * D[c]))
    area = sum(s[0] * s[1] for *_, s in cartas)
    lo, hi = 400.0, math.sqrt(res * res / area) * 1.05

    def prueba(d):
        r = [(max(3, int(math.ceil(s[0] * d))) + 2 * pad, max(3, int(math.ceil(s[1] * d))) + 2 * pad) for *_, s in cartas]
        return empaqueta(r, res, res)
    mejor = None
    for _ in range(9):
        d = (lo + hi) / 2 if mejor else hi * .86
        p = prueba(d)
        if p:
            lo, mejor = d, (d, p)
        else:
            hi = d
        if mejor and hi / lo < 1.006:
            break
    d, p = mejor
    out = {nom: [None] * len(b[1]) for nom, b in bajas.items()}
    esc = {nom: np.zeros(len(b[4])) for nom, b in bajas.items()}
    for (nom, c, ids, q0, s), (x, y, gir) in zip(cartas, p):
        D = bajas[nom][4][c]
        U = bajas[nom][2]
        esc[nom][c] = d * D
        h = max(3, int(math.ceil(s[1] * d)))
        for i in ids:
            r = []
            for u, v in U[i]:
                a, b = (u - q0[0]) * D * d, (v - q0[1]) * D * d
                if gir:                                   # 90°: (a, b) → (h − b, a), conserva la orientación
                    a, b = h - b, a
                r.append(((x + pad + a) / res, (y + pad + b) / res))
            out[nom][i] = r
    log(f'atlas: {len(cartas)} cartas, {area:.3f} m², {d:.0f} px/m, ocupación {area * d * d / res / res:.2f}')
    return out, esc, d


# ------------------------------------------------------------------ normales, LOD y objetos
def suelda(V, tol=4e-5):
    k = np.round(V / tol).astype(np.int64)
    _, inv = np.unique(k, axis=0, return_inverse=True)
    return inv.ravel()


def normales(V, F, K, ang=50):
    """Normales por esquina ponderadas por área; parte en las costuras de UV con más de `ang` grados."""
    w = suelda(V)
    fn = np.zeros((len(F), 3))
    for k, f in enumerate(F):
        q = V[f]
        fn[k] = np.cross(q[2] - q[0], (q[3] if len(f) == 4 else q[1]) - (q[1] if len(f) == 4 else q[0])) * (.5 if len(f) == 4 else -.5) if len(f) <= 4 else 0
        if len(f) == 4:
            fn[k] = .5 * np.cross(q[2] - q[0], q[3] - q[1])
        elif len(f) == 3:
            fn[k] = .5 * np.cross(q[1] - q[0], q[2] - q[0])
        else:
            n = np.zeros(3)
            for i in range(1, len(f) - 1):
                n += np.cross(q[i] - q[0], q[i + 1] - q[0])
            fn[k] = .5 * n
    nn = unit(fn)
    por = {}
    for k, f in enumerate(F):
        for i in f:
            por.setdefault(w[i], []).append(k)
    c = math.cos(math.radians(ang))
    out = []
    for k, f in enumerate(F):
        r = []
        for i in f:
            l = por[w[i]]
            g = [j for j in l if K[j] == K[k] or nn[j] @ nn[k] > c]
            n = fn[g].sum(0)
            m = np.linalg.norm(n)
            r.append(n / m if m > 1e-12 and (n @ nn[k]) > -.2 * m else nn[k])
        out.append(r)
    return out


def objeto(nom, V, F, UV=None, N=None, K=None):
    me = bpy.data.meshes.new(nom)
    F = [list(map(int, f)) for f in F]
    me.from_pydata([tuple(v) for v in V], [], F)
    if UV is not None:
        l = me.uv_layers.new(name='atlas')
        l.data.foreach_set('uv', np.array([p for u in UV for p in u], dtype=np.float32).ravel())
    if K is not None:
        at = me.attributes.new('carta', 'INT', 'FACE')
        at.data.foreach_set('value', np.asarray(K, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), dtype=bool))
    if N is not None:
        me.update()
        q = np.array([n for r in N for n in r], float)
        if len(q) != len(me.loops) or not np.isfinite(q).all():
            raise ValueError(f'{nom}: normales {len(q)} / esquinas {len(me.loops)}')
        me.normals_split_custom_set([tuple(map(float, n)) for n in q])
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def diezma(V, F, UV, K, r):
    """Diezma un componente (soldado) conservando UV y carta; después recupera el volumen perdido."""
    w = suelda(V)
    u, ini = np.unique(w, return_index=True)
    Vs = V[ini]
    F2, U2, K2 = [], [], []
    for f, q, k in zip(F, UV, K):
        g = [int(w[i]) for i in f]
        s = [i for i in range(len(g)) if g[i] != g[i - 1]]
        if len({g[i] for i in s}) < 3:
            continue
        F2.append([g[i] for i in s])
        U2.append([q[i] for i in s])
        K2.append(int(k))
    ob = objeto('_d', Vs, F2, U2, None, K2)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()
    # las costuras de UV se marcan para que el diezmado las respete
    m = ob.modifiers.new('d', 'DECIMATE')
    m.ratio = r
    m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V3 = np.array([v.co[:] for v in me.vertices], float).reshape(-1, 3)
    uvl = me.uv_layers['atlas'].data
    F3 = [list(p.vertices) for p in me.polygons]
    U3 = [[tuple(uvl[i].uv) for i in p.loop_indices] for p in me.polygons]
    K3 = np.zeros(len(F3), np.int32)
    me.attributes['carta'].data.foreach_get('value', K3)
    # triángulos cuyas esquinas saltan de carta: se quedan con la carta de la cara (UV recortada a su caja)
    caja = {}
    for u_, k in zip(UV, K):
        a = np.array(u_)
        lo, hi = caja.get(k, (a.min(0), a.max(0)))
        caja[k] = (np.minimum(lo, a.min(0)), np.maximum(hi, a.max(0)))
    U3 = [[tuple(np.clip(p, *caja[k])) for p in u_] for u_, k in zip(U3, K3)]
    vistas, ok = set(), []
    for f in F3:                                    # caras gemelas tras diezmar
        cl = tuple(sorted(f))
        ok.append(len(set(f)) == len(f) and cl not in vistas)
        vistas.add(cl)
    F3, U3, K3 = [f for f, o in zip(F3, ok) if o], [u_ for u_, o in zip(U3, ok) if o], K3[np.array(ok)]
    # volumen: el diezmado encoge lo redondo; se estira por ejes hasta igualar el reparto de distancias al centro
    if len(V3) > 8:
        c = .5 * (Vs.min(0) + Vs.max(0))
        e = np.ptp(Vs, axis=0) / np.maximum(np.ptp(V3, axis=0), 1e-6)
        c3 = .5 * (V3.min(0) + V3.max(0))
        V3 = (V3 - c3) * np.clip(e, 1, 1.12) + c
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return V3, F3, U3, K3


def envuelve(V, F, UV, K, nv, usa=None):
    """Nivel lejano de una pieza maciza: envolvente convexa de nv vértices (los que más volumen dan). Cada cara toma la carta que tiene delante."""
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform, intersect_point_tri
    Q = V if usa is None else V[usa]
    c, e = .5 * (Q.min(0) + Q.max(0)), np.maximum(np.ptp(Q, axis=0), 1e-4)
    ids = []
    for d in np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float):
        ids.append(int((((Q - c) / e) @ d).argmax()))
    ids = list(dict.fromkeys(ids))

    def casco(ids):
        bm = bmesh.new()
        vs = [bm.verts.new(Q[i]) for i in ids]
        r = bmesh.ops.convex_hull(bm, input=vs)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        m = {v: k for k, v in enumerate(vs)}
        T = [[ids[m[v]] for v in f.verts] for f in bm.faces]
        bm.free()
        T = np.array(T)
        n = np.cross(Q[T[:, 1]] - Q[T[:, 0]], Q[T[:, 2]] - Q[T[:, 0]])
        g = Q[ids].mean(0)
        mal = ((Q[T[:, 0]] - g) * n).sum(1) < 0
        T[mal] = T[mal][:, ::-1]
        n[mal] *= -1
        ok = np.linalg.norm(n, axis=1) > 1e-10
        return T[ok], unit(n[ok])
    T, n = casco(ids)
    while len(ids) < nv:
        d = ((Q[:, None] - Q[T[:, 0]][None]) * n[None]).sum(2).max(1)
        i = int(d.argmax())
        if d[i] < .002 or i in ids:
            break
        ids.append(i)
        T, n = casco(ids)
    # carta y UV de cada cara
    tri, duena = [], []
    for k, f in enumerate(F):
        for i in range(1, len(f) - 1):
            tri.append((f[0], f[i], f[i + 1]))
            duena.append((k, 0, i, i + 1))
    arb = BVHTree.FromPolygons(V.tolist(), tri)
    por = {}
    for j, (k, *_) in enumerate(duena):
        por.setdefault(int(K[k]), []).append(j)
    arboles = {}
    V3, F3, U3, K3 = [], [], [], []
    for t, m in zip(T, n):
        P = Q[t]
        votos = {}
        for w in ((1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4), (2, 2, 1), (1, 2, 2), (2, 1, 2)):
            p = np.array(w, float) @ P / sum(w)
            h = arb.ray_cast(Vector(p + m * .004), Vector(-m), .08)
            if h[0] is not None and h[1].dot(Vector(m)) > .35:
                k = int(K[duena[h[2]][0]])
                votos[k] = votos.get(k, 0) + 1
        if votos:
            k = max(votos, key=votos.get)
        else:
            k = int(K[duena[arb.find_nearest(Vector(P.mean(0)))[2]][0]])
        if k not in arboles:
            arboles[k] = BVHTree.FromPolygons(V.tolist(), [tri[j] for j in por[k]])
        us = []
        for p in P:
            q, _, j, _ = arboles[k].find_nearest(Vector(p))
            j = por[k][j]
            f, a, b, c_ = duena[j]
            A_, B_, C_ = (Vector(V[i]) for i in tri[j])
            u = [Vector((*UV[f][i], 0)) for i in (a, b, c_)]
            x = barycentric_transform(q, A_, B_, C_, *u)
            us.append((x.x, x.y))
        F3.append([len(V3) + i for i in range(3)])
        V3 += list(P)
        U3.append(us)
        K3.append(k)
    return np.array(V3), F3, U3, np.array(K3, np.int32)


def etapa_geo(trabajo, cuerpo, solo=None):
    t0 = time.time()
    os.makedirs(trabajo, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=cuerpo)
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and (o.name.startswith('G_') or o.name.split('_')[0] in ('Eyes', 'Brows', 'Lashes')):
            bpy.data.objects.remove(o)
    cu = CU.Cuerpo()
    L, P, J = construye(cu, solo)
    bajas = {c.nombre: malla_baja(c.B) for c in L}
    UV, esc, dens = atlas(bajas)
    # huesos con balanceo
    import char_lib as CL
    CL.deselect_all()
    CL.activate(cu.arm)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = cu.arm.data.edit_bones
    for j in J:
        if j['nombre'] in eb:
            eb.remove(eb[j['nombre']])
        b = eb.new(j['nombre'])
        b.head, b.tail = Vector(j['cabeza']), Vector(j['cola'])
        b.parent = eb[j['padre']]
        b.use_connect = False
        b.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    huesos = P.huesos + [j['nombre'] for j in J]
    # mallas por pieza y LOD
    piezas = {}
    datos = {}
    for n, c in enumerate(L):
        V, F, U, K, D = bajas[c.nombre]
        niveles = {0: (V, F, UV[c.nombre], K)}
        for l in (1, 2):
            r = c.lod[l - 1]
            if r is not None:
                if isinstance(r, tuple):                         # de lejos, una caja llena vale más que una malla diezmada: el diezmado la hacía jirones
                    niveles[l] = envuelve(V, F, UV[c.nombre], K, r[1], (c.tela(V) < .3) if c.tela else None)
                    continue
                r *= (.80, .72)[l - 1]
                niveles[l] = diezma(V, F, UV[c.nombre], K, r)
        nor = {l: normales(q[0], q[1], q[3], 50 if l == 0 else 70) for l, q in niveles.items()}
        datos[c.nombre] = dict(n=n, V=V, F=F, UV=UV[c.nombre], N=nor[0], K=K, esc=esc[c.nombre])
        for k, (pieza, M, pes, *cen) in enumerate(c.inst):
            Mx = np.eye(4) if M is None else np.asarray(M, float)
            flip = np.linalg.det(Mx[:3, :3]) < 0
            Rn = np.linalg.inv(Mx[:3, :3]).T
            for l, (v, f, u, kk) in niveles.items():
                v1 = cen[0](v) if cen else v
                v2 = v1 @ Mx[:3, :3].T + Mx[:3, 3]
                nl = normales(v1, f, kk, 50 if l == 0 else 70) if cen and getattr(cen[0], 'renormal', False) else nor[l]
                n2 = [[unit(Rn @ x) for x in r] for r in nl]
                f2, u2 = f, u
                if flip:
                    f2, u2, n2 = [x[::-1] for x in f], [x[::-1] for x in u], [x[::-1] for x in n2]
                w = pes(v2)
                if isinstance(w, dict):
                    W = np.zeros((len(v2), len(huesos)))
                    W[:, huesos.index(w['jig'])] = 1
                else:
                    W = np.pad(Pesos.limpia(w), ((0, 0), (0, len(J))))
                piezas.setdefault((pieza, l), []).append((v2, f2, u2, n2, W, n, k, kk, P.tela(v2, c.tela(v2), c.rigida, suave=c.suave) if c.tela else None))
    tris = {}
    info = json.loads(cu.arm['info']) if 'info' in cu.arm else {}
    for (pieza, l), tr in piezas.items():
        nom = pieza + (f'_LOD{l}' if l else '')
        V, F, U, N, W, CI_, off, TE = [], [], [], [], [], [], 0, []
        for v, f, u, nn, w, n, k, kk, te in tr:
            TE.append(te if te else (np.zeros((len(v), 4)), np.zeros((len(v), 4))))
            V.append(v)
            F += [[i + off for i in x] for x in f]
            U += u
            N += nn
            W.append(w)
            CI_ += [n * 100 + k] * len(f)
            off += len(v)
        V, W = np.concatenate(V), np.concatenate(W)
        ob = objeto(nom, V, F, U, N)
        at = ob.data.attributes.new('comp', 'INT', 'FACE')
        at.data.foreach_set('value', np.array(CI_, dtype=np.int32))
        pon_pesos(ob, W, huesos)
        if any(t[8] for t in tr):                            # misma convención que el uniforme (telaMaterial.js)
            for j, nm in enumerate(('_DELTA', '_FLEX')):
                at = ob.data.attributes.new(nm, TIPO_TELA, 'POINT')
                at.data.foreach_set(_campo(at), np.concatenate([t[j] for t in TE]).astype(np.float32).ravel())
        CL.bind(ob, cu.arm)
        tris[nom] = sum(len(x) - 2 for x in F)
    # brazalete y rodilleras, ceñidos a la tela en movimiento (posturas reales del motor)
    import hs_equipo_cenir as CE
    if os.path.exists(CE.POSTURAS) and {'G_Armband', 'G_KneePads'} <= set(p for p, _ in piezas) and P.tdelta is not None:
        CE.cine(bpy.data.objects.get, cu.arm, cu.outfit, CE.angulos())
    # malla alta: se guarda para el horno
    np.savez(os.path.join(trabajo, 'atlas.npz'), dens=dens, nombres=np.array([c.nombre for c in L]))
    guarda = {}
    for c in L:
        A = c.A
        guarda[c.nombre + '|V'] = np.concatenate(A.V).astype(np.float32)
        guarda[c.nombre + '|Q'] = (np.concatenate(A.Q) if A.Q else np.zeros((0, 4))).astype(np.int32)
        guarda[c.nombre + '|QM'] = (np.concatenate(A.QM) if A.Q else np.zeros(0)).astype(np.uint8)
        guarda[c.nombre + '|QU'] = (np.concatenate(A.QU) if A.Q else np.zeros((0, 4, 2))).astype(np.float32)
        guarda[c.nombre + '|T'] = (np.concatenate(A.T) if A.T else np.zeros((0, 3))).astype(np.int32)
        guarda[c.nombre + '|TM'] = (np.concatenate(A.TM) if A.T else np.zeros(0)).astype(np.uint8)
        guarda[c.nombre + '|TU'] = (np.concatenate(A.TU) if A.T else np.zeros((0, 3, 2))).astype(np.float32)
    np.savez(os.path.join(trabajo, 'alta.npz'), **guarda)
    import pickle
    with open(os.path.join(trabajo, 'baja.pkl'), 'wb') as f:
        pickle.dump(dict(datos=datos, jaula={c.nombre: c.jaula for c in L}, dens=dens), f)
    tot = {v: [sum(tris.get(p + s, 0) for p in ps) for s in ('', '_LOD1', '_LOD2')] for v, ps in VARIANTES.items()}
    man = dict(dens=dens, tris=tris, por_variante=tot, jig={j['nombre']: {k: j[k] for k in ('hz', 'amort', 'tope')} for j in J}, huesos_jig=J, variantes=VARIANTES)
    with open(os.path.join(trabajo, 'equipo.json'), 'w') as f:
        json.dump(man, f, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(trabajo, 'equipo.blend'))
    print('caras de la alta', sum(c.A.ncaras() for c in L))
    print('triángulos por variante', json.dumps(tot))
    print('EQUIPO GEO OK', round(time.time() - t0, 1))


def pon_pesos(ob, W, huesos):
    for j in np.nonzero(W.max(0) > 0)[0]:
        g = ob.vertex_groups.new(name=huesos[j])
        w = W[:, j]
        for v in np.unique(np.round(w[w > 0], 4)):
            g.add([int(i) for i in np.nonzero(np.abs(np.round(w, 4) - v) < 1e-9)[0]], float(v), 'REPLACE')


def monta(trabajo):
    """Para build_human.py: trae al .blend abierto las piezas G_* (con LOD) y los huesos jig_* de DIR/equipo.blend.
    Devuelve {'piezas': [...], 'jig': {...}, 'variantes': {...}}."""
    man = json.load(open(os.path.join(trabajo, 'equipo.json')))
    arm = bpy.data.objects['Armature']
    import char_lib as CL
    CL.activate(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    for j in man['huesos_jig']:
        if j['nombre'] in eb:
            eb.remove(eb[j['nombre']])
        b = eb.new(j['nombre'])
        b.head, b.tail, b.parent = Vector(j['cabeza']), Vector(j['cola']), eb[j['padre']]
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('G_')]:
        bpy.data.objects.remove(o)
    with bpy.data.libraries.load(os.path.join(trabajo, 'equipo.blend')) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith('G_')]
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        for m in list(o.modifiers):
            o.modifiers.remove(m)
        o.parent = None
        CL.bind(o, arm)
    return dict(piezas=[o.name for o in dst.objects], jig=man['jig'], variantes=man['variantes'])


def _arg(n, d=None):
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return a[a.index(n) + 1] if n in a else d


if __name__ == '__main__':
    et = _arg('--etapa', 'todo')
    tr = _arg('--trabajo', '/tmp/bdb_equipo')
    if et in ('geo', 'todo'):
        etapa_geo(tr, _arg('--cuerpo'), (_arg('--solo') or '').split(',') if _arg('--solo') else None)
    if et in ('horno', 'todo'):
        import hs_equipo_horno
        hs_equipo_horno.hornea(tr, int(_arg('--res', RES)))
