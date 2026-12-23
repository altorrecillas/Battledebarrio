# Esqueleto del soldado leído de soldier_hr.glb y equivalencias con cualquier esqueleto de captura.
import re
import numpy as np
from leer import Glb, _fk
from mate import qnorm

# huesos que guarda la base (los dedos, ojos y auxiliares los pone el motor)
ROLES = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'Head',
         'clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l', 'clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r',
         'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r']
PADRE = {'pelvis': None, 'spine_01': 'pelvis', 'spine_02': 'spine_01', 'spine_03': 'spine_02', 'neck_01': 'spine_03', 'Head': 'neck_01'}
for _s in 'lr':
    PADRE.update({f'clavicle_{_s}': 'spine_03', f'upperarm_{_s}': f'clavicle_{_s}', f'lowerarm_{_s}': f'upperarm_{_s}', f'hand_{_s}': f'lowerarm_{_s}',
                  f'thigh_{_s}': 'pelvis', f'calf_{_s}': f'thigh_{_s}', f'foot_{_s}': f'calf_{_s}', f'ball_{_s}': f'foot_{_s}'})


class Rig:
    """Reposo del soldado en el espacio del modelo (Y arriba, mira a +Z, su izquierda es +X)."""

    def __init__(self, glb):
        with open(glb, 'rb') as f:
            g = Glb(f.read())
        n, p, q, t, _s, _ = g.jerarquia()
        self.nombres, self.padres = n, p
        self.lq = qnorm(q); self.lt = t
        G, P = _fk(p, self.lq[None], t[None])
        self.G = {k: G[0, i] for i, k in enumerate(n)}
        self.P = {k: P[0, i] for i, k in enumerate(n)}
        self.LQ = {k: self.lq[i] for i, k in enumerate(n)}
        self.LT = {k: t[i] for i, k in enumerate(n)}
        self.PAD = {k: (n[p[i]] if p[i] >= 0 else None) for i, k in enumerate(n)}
        for r in ROLES:
            if r not in self.G:
                raise SystemExit(f'falta el hueso {r} en {glb}')
            if self.PAD[r] != PADRE[r] and r != 'pelvis':
                raise SystemExit(f'jerarquía inesperada: {r} cuelga de {self.PAD[r]}')
        self.muslo = np.linalg.norm(self.P['calf_l'] - self.P['thigh_l'])
        self.gemelo = np.linalg.norm(self.P['foot_l'] - self.P['calf_l'])
        self.tobillo = self.P['foot_l'][1]
        self.bola = self.P['ball_l'][1]


def _norm(n):
    n = n.lower()
    n = re.sub(r'^(mixamorig\d*:|bip\d+[ _]|def-|character1_|skel:|subject:)', '', n)
    m = re.match(r'^(.*?)[._ ]?(l|r|left|right)$', n)
    if m and re.search(r'[._ ](l|r|left|right)$', n):
        n = ('left' if m.group(2)[0] == 'l' else 'right') + m.group(1)
    m = re.match(r'^(l|r)[_. ](.*)$', n)
    if m:
        n = ('left' if m.group(1) == 'l' else 'right') + m.group(2)
    n = re.sub(r'[^a-z0-9]', '', n)
    m = re.match(r'^([lr])(hip|knee|ankle|toe|collar|shoulder|elbow|wrist|thigh|shin|foot|hand|humerus|radius|femur|tibia|clavicle|uparm|forearm|hipjoint)', n)
    if m:
        n = ('left' if m.group(1) == 'l' else 'right') + n[1:]
    return n


_LADO = {
    'thigh': ['upleg', 'thigh', 'upperleg', 'femur', 'hip'],
    'calf': ['calf', 'shin', 'lowerleg', 'lowleg', 'knee', 'tibia', 'leg'],
    'foot': ['foot', 'ankle'],
    'ball': ['toebase', 'ball', 'toe', 'toes'],
    'hand': ['hand', 'wrist'],
    'lowerarm': ['forearm', 'lowerarm', 'lowarm', 'elbow', 'radius'],
}
_CLAV = ['collar', 'clavicle', 'collarbone']


def mapa(mov, forzado=None):
    """Rol → articulación del origen. Por nombres (UE, Mixamo, CMU, 100STYLE, LAFAN…) y comprobado con la jerarquía."""
    n = [_norm(x) for x in mov.nombres]
    ix = {}
    for i, x in enumerate(n):
        ix.setdefault(x, i)
    M = {}
    for s, L in (('l', 'left'), ('r', 'right')):
        for rol, al in _LADO.items():
            for a in al:
                if L + a in ix:
                    M[f'{rol}_{s}'] = ix[L + a]
                    break
        cl = next((ix[L + a] for a in _CLAV if L + a in ix), None)
        br = next((ix[L + a] for a in ('upperarm', 'arm', 'uparm', 'humerus') if L + a in ix), None)
        ho = ix.get(L + 'shoulder')
        if cl is None and br is not None:
            cl = ho
        if br is None:
            br = ho
        if cl is not None:
            M[f'clavicle_{s}'] = cl
        if br is not None:
            M[f'upperarm_{s}'] = br
    for a in ('pelvis', 'hips', 'hip', 'root'):
        if a in ix:
            M['pelvis'] = ix[a]
            break
    for a in ('head',):
        if a in ix:
            M['Head'] = ix[a]
    cuello = [ix[a] for a in ('neck01', 'neck', 'neck1') if a in ix]
    if cuello:
        M['neck_01'] = min(cuello)
    if forzado:
        for r, x in forzado.items():
            M[r] = mov.nombres.index(x)
    for r in ('pelvis', 'thigh_l', 'calf_l', 'foot_l', 'thigh_r', 'calf_r', 'foot_r', 'upperarm_l', 'lowerarm_l', 'upperarm_r', 'lowerarm_r', 'Head'):
        if r not in M:
            raise ValueError(f'no encuentro «{r}» en {mov.nombre}: {mov.nombres}. Añade «mapa» a la fuente.')
    # cadena de la columna: de la pelvis al primer antepasado común de los brazos
    def sube(i):
        c = []
        while i >= 0:
            c.append(i); i = mov.padres[i]
        return c
    comun = set(sube(M['upperarm_l'])) & set(sube(M['upperarm_r'])) & set(sube(M['Head']))
    pecho = max(comun, key=lambda i: len(sube(i)))
    cad = []
    i = pecho
    while i >= 0 and i != M['pelvis']:
        cad.append(i); i = mov.padres[i]
    M['_columna'] = cad[::-1] or [M['pelvis']]
    return M
