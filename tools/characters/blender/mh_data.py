# Battle de Barrio - lectura de los datos CC0 de MakeHuman (malla base hm08, targets, proxies .mhclo, rig
# game_engine de MPFB2 y sus pesos). Solo numpy: se usa dentro de Blender y también con python3 -I fuera.
#
# Espacio MakeHuman: Y arriba, +Z hacia delante, unidades en decímetros.
# Espacio Blender del proyecto: Z arriba, -Y hacia delante (el personaje mira a -Y), metros.
#   blender = (x, -z, y) * 0.1
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
CACHE = os.path.join(ROOT, 'tools', 'characters', '_cache')
MPFB = os.path.join(CACHE, 'mpfb2_data')          # base.obj, rig.game_engine.json, weights.game_engine.json
TARGETS = os.path.join(CACHE, 'mh_targets')       # targets de texto del repo de MakeHuman
SYS = os.path.join(CACHE, 'mh_sysassets', 'x')    # pack de assets del sistema (CC0): pieles, cejas, ojos...
BASE_OBJ = os.path.join(MPFB, 'base.obj')


def mh_to_blender(co):
    co = np.asarray(co, dtype=np.float64)
    out = np.empty_like(co)
    out[..., 0] = co[..., 0] * 0.1
    out[..., 1] = -co[..., 2] * 0.1
    out[..., 2] = co[..., 1] * 0.1
    return out


# ----------------------------------------------------------------------------------------------- OBJ
class Obj:
    """OBJ mínimo: v, vt, caras (índices de vértice y de UV), grupo de cada cara."""

    def __init__(self, path):
        v, vt = [], []
        fv, ft, fg = [], [], []
        group = None
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            for line in f:
                if not line or line[0] == '#':
                    continue
                if line.startswith('v '):
                    p = line.split()
                    v.append((float(p[1]), float(p[2]), float(p[3])))
                elif line.startswith('vt '):
                    p = line.split()
                    vt.append((float(p[1]), float(p[2])))
                elif line.startswith('f '):
                    p = line.split()[1:]
                    a, b = [], []
                    for tok in p:
                        s = tok.split('/')
                        a.append(int(s[0]) - 1)
                        b.append(int(s[1]) - 1 if len(s) > 1 and s[1] else -1)
                    fv.append(a)
                    ft.append(b)
                    fg.append(group)
                elif line.startswith('g '):
                    group = line[2:].strip()
        self.v = np.array(v, dtype=np.float64)
        self.vt = np.array(vt, dtype=np.float64) if vt else np.zeros((0, 2))
        self.fv = fv
        self.ft = ft
        self.fg = fg
        self.groups = {}
        for i, g in enumerate(fg):
            self.groups.setdefault(g, []).append(i)

    def group_verts(self, name):
        s = set()
        for fi in self.groups.get(name, []):
            s.update(self.fv[fi])
        return np.array(sorted(s), dtype=np.int64)


_BASE = None


def base():
    global _BASE
    if _BASE is None:
        _BASE = Obj(BASE_OBJ)
    return _BASE


# ----------------------------------------------------------------------------------------------- targets
_TCACHE = {}


def load_target(rel):
    """rel: ruta relativa a la carpeta de targets ('macrodetails/caucasian-male-young.target')."""
    if rel in _TCACHE:
        return _TCACHE[rel]
    path = os.path.join(TARGETS, rel)
    idx, d = [], []
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            if not line.strip() or line[0] == '#':
                continue
            p = line.split()
            idx.append(int(p[0]))
            d.append((float(p[1]), float(p[2]), float(p[3])))
    t = (np.array(idx, dtype=np.int64), np.array(d, dtype=np.float64).reshape(-1, 3))
    _TCACHE[rel] = t
    return t


def apply_targets(coords, targets):
    """targets: lista de (ruta relativa, peso). Devuelve una copia deformada (espacio MH)."""
    co = coords.copy()
    for rel, w in targets:
        if abs(w) < 1e-6:
            continue
        idx, d = load_target(rel)
        np.add.at(co, idx, d * w)
    return co


def _tri(v, lo, mid, hi):
    """Reparto 0..0.5..1 entre tres claves (mín/medio/máx), como los modificadores macro de MakeHuman."""
    if v < 0.5:
        return {lo: 1.0 - v / 0.5, mid: v / 0.5}
    return {mid: 1.0 - (v - 0.5) / 0.5, hi: (v - 0.5) / 0.5}


def macro_targets(muscle=0.5, weight=0.5, height=0.5, proportions=0.5, race=None):
    """Hombre joven (25 años): mezcla de los targets macro de MakeHuman.
    race: dict african/asian/caucasian (suma 1)."""
    race = race or {'african': 1 / 3, 'asian': 1 / 3, 'caucasian': 1 / 3}
    M = _tri(muscle, 'minmuscle', 'averagemuscle', 'maxmuscle')
    W = _tri(weight, 'minweight', 'averageweight', 'maxweight')
    out = []
    for m, wm in M.items():
        for w, ww in W.items():
            k = wm * ww
            if k < 1e-6:
                continue
            out.append((f'macrodetails/universal-male-young-{m}-{w}.target', k))
            if height > 0.5:
                out.append((f'macrodetails/height/male-young-{m}-{w}-maxheight.target', k * (height - 0.5) * 2))
            elif height < 0.5:
                out.append((f'macrodetails/height/male-young-{m}-{w}-minheight.target', k * (0.5 - height) * 2))
            if proportions > 0.5:
                out.append((f'macrodetails/proportions/male-young-{m}-{w}-idealproportions.target', k * (proportions - 0.5) * 2))
            elif proportions < 0.5:
                out.append((f'macrodetails/proportions/male-young-{m}-{w}-uncommonproportions.target', k * (0.5 - proportions) * 2))
    for r, wr in race.items():
        if wr > 1e-6:
            out.append((f'macrodetails/{r}-male-young.target', wr))
    return out


def modifier_targets(mods):
    """mods: {'nose/nose-trans-up|down': 0.4, 'head/head-oval': 0.6, ...}. Los bipolares 'a|b' usan a con
    valor > 0 y b con valor < 0 (prefijo común)."""
    out = []
    for key, val in mods.items():
        if '|' in key:
            a, b = key.split('|')
            d = os.path.dirname(a)
            stem = os.path.basename(a)
            pre = stem.rsplit('-', 1)[0]
            rel = f'{d}/{stem}.target' if val > 0 else f'{d}/{pre}-{b}.target'
            out.append((rel, abs(val)))
        else:
            out.append((key + '.target', val))
    return out


# ----------------------------------------------------------------------------------------------- proxies (.mhclo)
class Mhclo:
    def __init__(self, path):
        self.dir = os.path.dirname(path)
        self.scales = {}
        self.refs, self.w, self.off = [], [], []
        self.obj_file = None
        self.delete_verts = []
        mode = None
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            for line in f:
                s = line.strip()
                if not s or s[0] == '#':
                    continue
                p = s.split()
                if mode == 'verts':
                    if p[0].isdigit() or (p[0].startswith('-') is False and p[0].replace('.', '', 1).isdigit()):
                        if len(p) == 1:
                            i = int(p[0])
                            self.refs.append((i, i, i))
                            self.w.append((1.0, 0.0, 0.0))
                            self.off.append((0.0, 0.0, 0.0))
                        else:
                            self.refs.append((int(p[0]), int(p[1]), int(p[2])))
                            self.w.append((float(p[3]), float(p[4]), float(p[5])))
                            self.off.append((float(p[6]), float(p[7]), float(p[8])) if len(p) >= 9 else (0.0, 0.0, 0.0))
                        continue
                    mode = None
                if p[0] == 'verts':
                    mode = 'verts'
                elif p[0] in ('x_scale', 'y_scale', 'z_scale'):
                    self.scales[p[0][0]] = (int(p[1]), int(p[2]), float(p[3]))
                elif p[0] == 'obj_file':
                    self.obj_file = os.path.join(self.dir, p[1])
                elif p[0] == 'delete_verts':
                    mode = None
        self.refs = np.array(self.refs, dtype=np.int64)
        self.w = np.array(self.w, dtype=np.float64)
        self.off = np.array(self.off, dtype=np.float64)
        self.obj = Obj(self.obj_file) if self.obj_file else None

    def fit(self, coords):
        """Posiciones del proxy (espacio MH) sobre la malla base deformada."""
        sc = np.ones(3)
        for k, ax in (('x', 0), ('y', 1), ('z', 2)):
            if k in self.scales:
                i, j, d = self.scales[k]
                sc[ax] = abs(coords[i][ax] - coords[j][ax]) / d
        pos = (coords[self.refs] * self.w[..., None]).sum(axis=1) + self.off * sc
        return pos


# ----------------------------------------------------------------------------------------------- rig + pesos
def load_rig(name='game_engine'):
    with open(os.path.join(MPFB, f'rig.{name}.json')) as f:
        return json.load(f)


def load_weights(name='game_engine'):
    with open(os.path.join(MPFB, f'weights.{name}.json')) as f:
        return json.load(f)['weights']


def joint_point(spec, coords, obj):
    st = spec.get('strategy')
    if st == 'CUBE':
        vi = obj.group_verts(spec['cube_name'])
        if len(vi):
            return coords[vi].mean(axis=0)
    elif st in ('MEAN', 'VERTEX'):
        vi = spec.get('vertex_indices') or [spec.get('vertex_index')]
        return coords[np.array(vi)].mean(axis=0)
    # default_position viene ya en espacio Blender (metros): convertir a MH
    d = spec['default_position']
    return np.array([d[0] * 10.0, d[2] * 10.0, -d[1] * 10.0])


def rig_joints(rig, coords, obj=None):
    """{bone: (head_mh, tail_mh, roll, parent)}"""
    obj = obj or base()
    out = {}
    for name, b in rig.items():
        out[name] = (joint_point(b['head'], coords, obj), joint_point(b['tail'], coords, obj), b.get('roll', 0.0), b.get('parent') or None)
    return out


def weight_matrix(weights, nverts, bones):
    """Matriz (nverts, nbones) con los pesos del rig (vértices de la malla base, incluidos los ayudantes)."""
    W = np.zeros((nverts, len(bones)), dtype=np.float32)
    bi = {b: i for i, b in enumerate(bones)}
    for b, lst in weights.items():
        if b not in bi or not lst:
            continue
        a = np.array(lst, dtype=np.float64)
        W[a[:, 0].astype(np.int64), bi[b]] += a[:, 1]
    return W


def proxy_weights(clo, W):
    """Pesos de un proxy interpolados desde sus 3 vértices de referencia."""
    pw = (W[clo.refs] * clo.w[..., None]).sum(axis=1)
    s = pw.sum(axis=1, keepdims=True)
    return pw / np.maximum(s, 1e-8)
