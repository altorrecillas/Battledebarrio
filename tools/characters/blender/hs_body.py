# Battle de Barrio - soldado realista, cuerpo: humano base MakeHuman hm08 (CC0) con los targets macro del
# cuerpo común, esqueleto game_engine de MPFB2 (CC0, nombres UE) y sus pesos, y las caras por variante
# (targets de raza y de cara aplicados solo a la cabeza: cuello, cuerpo y esqueleto son comunes).
# Todo en coordenadas de Blender (Z arriba, el personaje mira a -Y, metros, suelo en z = 0).
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh_data as MD

SOLE = 0.028           # grosor de suela bajo el talón: el cuerpo se sube esto
BODY = dict(muscle=0.76, weight=0.55, height=0.52, proportions=0.7,
            race={'african': 1 / 3, 'asian': 1 / 3, 'caucasian': 1 / 3})


def sym(key, v):
    """Modificador simétrico l/r: 'cheek/{s}-cheek-bones-incr|decr'."""
    return {key.format(s='l'): v, key.format(s='r'): v}


# Caras: raza (solo cabeza), modificadores de MakeHuman, piel (mezcla de texturas CC0), cejas, ojos, pelo y barba.
# hair: color (sRGB) del pelo / barba; beard: none | stubble | short | full; scalp: buzz | short | shaved
FACES = {
    'f1': dict(race={'caucasian': 0.72, 'african': 0.1, 'asian': 0.18},
               mods={'head/head-oval': 0.25, 'chin/chin-prominent-incr|decr': 0.35, 'chin/chin-width-incr|decr': 0.3,
                     'nose/nose-hump-incr|decr': 0.45, 'nose/nose-scale-vert-incr|decr': 0.2, 'nose/nose-point-down|up': 0.15,
                     'eyebrows/eyebrows-trans-down|up': 0.25, 'mouth/mouth-scale-horiz-incr|decr': 0.1,
                     **sym('cheek/{s}-cheek-bones-incr|decr', 0.2)},
               skin={'young_caucasian_male2': 0.75, 'young_african_male': 0.25}, tone=(1.0, 0.97, 0.95), brows='eyebrow001',
               eyes='brown', hair='#2a1f17', beard='short', scalp='buzz'),
    'f2': dict(race={'african': 0.85, 'caucasian': 0.1, 'asian': 0.05},
               mods={'head/head-round': 0.15, 'nose/nose-flaring-incr|decr': 0.25, 'chin/chin-width-incr|decr': 0.25,
                     'mouth/mouth-lowerlip-volume-incr|decr': 0.15, 'head/head-fat-decr': 0.2, 'neck/neck-scale-horiz-incr|decr': 0.15},
               skin={'young_african_male': 1.0}, tone=(1.0, 1.0, 1.0), brows='eyebrow010', eyes='brown', hair='#0f0c0b',
               beard='stubble', scalp='shaved'),
    'f3': dict(race={'asian': 0.78, 'caucasian': 0.22},
               mods={'head/head-square': 0.25, 'chin/chin-width-incr|decr': 0.15, 'nose/nose-scale-horiz-incr|decr': -0.1,
                     **sym('cheek/{s}-cheek-bones-incr|decr', 0.3), 'eyebrows/eyebrows-angle-up|down': 0.2},
               skin={'young_asian_male': 1.0}, tone=(0.98, 0.95, 0.9), brows='eyebrow012', eyes='brown', hair='#120f0d',
               beard='none', scalp='short'),
    'f4': dict(race={'caucasian': 0.9, 'asian': 0.05, 'african': 0.05},
               mods={'head/head-rectangular': 0.35, 'head/head-age-incr|decr': 0.4, 'chin/chin-cleft-incr|decr': 0.4,
                     'nose/nose-scale-depth-incr|decr': 0.2, 'nose/nose-volume-incr|decr': 0.25, 'forehead/forehead-temple-decr|incr': 0.3,
                     'mouth/mouth-upperlip-volume-decr|incr': 0.2, **sym('cheek/{s}-cheek-volume-decr|incr', 0.25)},
               skin={'middleage_caucasian_male': 1.0}, tone=(0.97, 0.94, 0.92), brows='eyebrow009', eyes='grey', hair='#3b3129',
               beard='full', scalp='buzz'),
    'f5': dict(race={'caucasian': 0.6, 'african': 0.25, 'asian': 0.15},
               mods={'nose/nose-hump-incr|decr': 0.65, 'nose/nose-point-down|up': 0.35, 'nose/nose-scale-vert-incr|decr': 0.25,
                     'head/head-oval': 0.4, 'chin/chin-height-incr|decr': 0.2, 'eyebrows/eyebrows-trans-down|up': 0.35},
               skin={'young_caucasian_male': 0.55, 'middleage_african_male': 0.45}, tone=(0.96, 0.9, 0.84), brows='eyebrow005',
               eyes='brownlight', hair='#16110d', beard='short', scalp='buzz'),
    'f6': dict(race={'caucasian': 0.95, 'asian': 0.05},
               mods={'head/head-oval': 0.2, 'nose/nose-scale-horiz-incr|decr': -0.2, 'nose/nose-point-up|down': 0.15,
                     'mouth/mouth-scale-horiz-incr|decr': -0.1, 'chin/chin-prominent-incr|decr': 0.2, 'neck/neck-scale-horiz-incr|decr': 0.1},
               skin={'young_caucasian_male': 1.0}, tone=(1.0, 0.98, 0.97), brows='eyebrow003', eyes='bluegreen', hair='#4a3826',
               beard='stubble', scalp='buzz'),
}

# Bones del rig game_engine → nombres del runtime (SoldierAvatar espera 'root' y 'Head')
RENAME = {'Root': 'root', 'head': 'Head'}


def bone_order(rig):
    order, seen = [], set()

    def visit(n):
        if n in seen:
            return
        p = rig[n].get('parent') or None
        if p:
            visit(p)
        seen.add(n)
        order.append(n)
    for n in rig:
        visit(n)
    return order


def shape_only(d, co, mask):
    """Quita a un campo de desplazamiento la parte rígida + escala uniforme de la cabeza (Procrustes): los
    targets de raza cambian la estatura y moverían o escalarían la cabeza entera respecto al cuello común."""
    sel = mask > 0.98
    p0 = co[sel]
    p1 = p0 + d[sel]
    c0, c1 = p0.mean(axis=0), p1.mean(axis=0)
    A, Bm = p0 - c0, p1 - c1
    U, S, Vt = np.linalg.svd(Bm.T @ A)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ D @ Vt                     # rota p1 → p0
    s = np.sqrt((A ** 2).sum() / max((Bm ** 2).sum(), 1e-12))
    p1n = c0 + s * ((co + d - c1) @ R)  # (R aplicado como fila: x @ R == (R.T x)ᵀ)
    return p1n - co


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Data:
    """Datos del cuerpo común y de las caras (arrays numpy, coordenadas Blender)."""

    def __init__(self, faces=None):
        faces = faces or FACES
        B = MD.base()
        self.B = B
        self.body_faces = np.array(B.groups['body'], dtype=np.int64)
        self.rig = MD.load_rig('game_engine')
        weights = MD.load_weights('game_engine')
        self.bones_mh = bone_order(self.rig)
        self.bones = [RENAME.get(b, b) for b in self.bones_mh]
        self.bidx = {b: i for i, b in enumerate(self.bones)}
        self.parents = {RENAME.get(n, n): (RENAME.get(self.rig[n].get('parent'), self.rig[n].get('parent'))
                                           if self.rig[n].get('parent') else None) for n in self.bones_mh}
        co_common = MD.apply_targets(B.v, MD.macro_targets(**BODY))
        self.co_common_mh = co_common
        J = MD.rig_joints(self.rig, co_common, B)
        bl = MD.mh_to_blender(co_common)
        self.body_vi = B.group_verts('body')
        zmin = bl[self.body_vi, 2].min()
        self.shift = np.array([0.0, 0.0, SOLE - zmin])
        self.co = bl + self.shift                       # todos los vértices del hm08 (incl. ayudantes)
        self.J = {}
        for n in self.bones_mh:
            h, t, roll, parent = J[n]
            self.J[RENAME.get(n, n)] = (MD.mh_to_blender(h) + self.shift, MD.mh_to_blender(t) + self.shift, roll,
                                        RENAME.get(parent, parent) if parent else None)
        self.W = MD.weight_matrix(weights, len(B.v), self.bones_mh)   # (nverts, nbones)
        self.add_face_bones(co_common)
        # ---- máscara de cabeza (deformaciones de cara): 1 en la cabeza (incl. mandíbula), 0 en la base del cuello
        self.neck_z = float(self.J['neck_01'][0][2])
        self.head_z = float(self.J['Head'][0][2])
        z, y = self.co[:, 2], self.co[:, 1]
        self.zz = z - 0.3 * y            # plano inclinado: más bajo delante (bajo la barbilla) que detrás (nuca)
        self.mask = smoothstep(self.neck_z + 0.004, self.neck_z + 0.046, self.zz)
        # ---- caras
        self.faces = {}
        race0 = BODY['race']
        for fid, F in faces.items():
            tg = []
            for r in ('african', 'asian', 'caucasian'):
                dw = F['race'].get(r, 0.0) - race0.get(r, 0.0)
                if abs(dw) > 1e-4:
                    tg.append((f'macrodetails/{r}-male-young.target', dw))
            d_race = shape_only(MD.apply_targets(np.zeros_like(B.v), tg), co_common, self.mask)
            d_mods = MD.apply_targets(np.zeros_like(B.v), MD.modifier_targets(F['mods']))
            co_f = co_common + (d_race + d_mods) * self.mask[:, None]
            bl_f = MD.mh_to_blender(co_f) + self.shift
            prox = {}
            for kind, path in (('Eyes', os.path.join(MD.SYS, 'eyes', 'high-poly', 'high-poly.mhclo')),
                               ('Brows', os.path.join(MD.SYS, 'eyebrows', F['brows'], F['brows'] + '.mhclo')),
                               ('Lashes', os.path.join(MD.SYS, 'eyelashes', 'eyelashes01', 'eyelashes01.mhclo'))):
                clo = MD.Mhclo(path)
                pos = MD.mh_to_blender(clo.fit(co_f)) + self.shift
                o = clo.obj
                fids = list(range(len(o.fv)))
                if kind == 'Eyes':
                    # sin la cáscara de la córnea (transparente en MakeHuman): el globo ocular ya lleva el iris
                    fids = [i for i in fids if not (o.vt[o.ft[i]][:, 0].mean() > 0.85 and o.vt[o.ft[i]][:, 1].mean() < 0.15)]
                tex = (os.path.join(os.path.dirname(path), F['brows'] + '.png') if kind == 'Brows' else
                       os.path.join(os.path.dirname(path), 'eyelashes01.png') if kind == 'Lashes' else
                       os.path.join(MD.SYS, 'eyes', 'materials', F['eyes'] + '_eye.png'))
                prox[kind] = dict(pos=pos, fv=[o.fv[i] for i in fids], ft=[o.ft[i] for i in fids], vt=o.vt,
                                  W=MD.proxy_weights(clo, self.W), tex=tex)
            self.faces[fid] = dict(co=bl_f, prox=prox, spec=F)

    # ------------------------------------------------------------------ ojos y párpados
    FACE_BONES = (('eye_l', 'eye.L', 'L'), ('eye_r', 'eye.R', 'R'),
                  ('eyelid_up_l', 'orbicularis03.L', 'L'), ('eyelid_up_r', 'orbicularis03.R', 'R'),
                  ('eyelid_lo_l', 'orbicularis04.L', 'L'), ('eyelid_lo_r', 'orbicularis04.R', 'R'))

    def add_face_bones(self, co_common):
        """Huesos de ojos y párpados (hijos de Head, cabeza en el centro del globo) con los pesos del rig 'default'
        de MPFB2 (CC0): globo ocular (eye.L/R), párpado superior (orbicularis03) e inferior (orbicularis04).
        El juego los usa solo de cerca (parpadeo y movimientos sacádicos). Los pesos nuevos toman su parte del
        peso que ya tenía el vértice (la fila se escala por 1 - w): en reposo la malla no cambia."""
        rig = MD.load_rig('default')
        Jd = MD.rig_joints(rig, co_common, self.B)
        wd = MD.load_weights('default')
        cols = []
        for name, src, side in self.FACE_BONES:
            c = MD.mh_to_blender(Jd['eye.' + side][0]) + self.shift
            self.J[name] = (c, c + np.array([0.0, -0.02, 0.0]), 0.0, 'Head')
            self.bones.append(name)
            self.bidx[name] = len(self.bones) - 1
            self.parents[name] = 'Head'
            col = np.zeros(len(self.W))
            a = np.array(wd[src], dtype=np.float64)
            col[a[:, 0].astype(np.int64)] = a[:, 1]
            cols.append(col)
        C = np.stack(cols, axis=1)
        tot = C.sum(axis=1)
        C /= np.maximum(tot, 1.0)[:, None]
        tot = np.minimum(tot, 1.0)
        self.W = np.concatenate([self.W * (1.0 - tot)[:, None], C], axis=1).astype(np.float32)
        print('huesos de ojos/párpados: vértices', int((tot > 0).sum()))

    # ------------------------------------------------------------------ utilidades
    def bone_sum(self, prefixes, W=None):
        W = self.W if W is None else W
        cols = [i for b, i in self.bidx.items() if any(b.startswith(p) for p in prefixes)]
        return W[:, cols].sum(axis=1)

    def joint(self, name, tail=False):
        return np.array(self.J[name][1 if tail else 0])


def make_rig(data, name='Armature'):
    import char_lib as CL
    bl_bones = [(n, data.J[n][0], data.J[n][1], data.J[n][2], data.J[n][3]) for n in data.bones]
    return CL.make_armature(name, bl_bones)
