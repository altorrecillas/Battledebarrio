# Battle de Barrio - soldier texture baking (Cycles).
# Procedural materials (team camo, MOLLE webbing, fabric folds, knit, shemagh, painted helmet...) are
# baked into two texture sets:
#   body  (base-character UV layout): color per team+skin tone, shared normal + ORM
#   gear  (atlas of every gear piece / hair / eyes, smart-UV packed): color per team, shared normal + ORM
import bpy, math, os
import numpy as np
from bdb_common import hex_lin

TEAMS = {
    # gear/hard/webbing: albedo de nailon real (el negro está en 0,03-0,06 lineal; pizarra y coyote bastante más)
    'lobos': {
        # gris pizarra casi neutro: a la sombra el cielo ya lo enfría (con azul en la textura parecía pintado)
        'camo': ['#626364', '#4a4b4d', '#848586', '#323335'],   # base, medio, claro, oscuro («Barrio» gris)
        'gear': '#55575b', 'hard': '#5e6064', 'accent': '#2f6bff', 'scarf': '#4a4c4f', 'scarf2': '#2a2b2d',
        'boots': '#333335', 'gloves': '#343538', 'knit': '#3c3d40', 'velcro': '#54565a', 'webbing': '#47494d',
        'thread': '#76787b', 'dust': '#8b877d', 'poly': '#323335',
    },
    'cuervos': {
        'camo': ['#8b7c63', '#6d5f4b', '#a5977c', '#4c4237'],   # base, medio, claro, oscuro («Barrio» árido)
        'gear': '#7b6a50', 'hard': '#857456', 'accent': '#ff6a2a', 'scarf': '#b3a486', 'scarf2': '#3a2e26',
        'boots': '#5a4936', 'gloves': '#3b342c', 'knit': '#3a352f', 'velcro': '#76664f', 'webbing': '#6c5c45',
        'thread': '#9a8a6e', 'dust': '#b9a688', 'poly': '#3a342d',
    },
}
SKIN_TONES = {'a': (1.0, 1.0, 1.0), 'b': (0.56, 0.44, 0.36)}
HAIR_TINT = '#2a211a'


# ----------------------------------------------------------------------------- tiny node DSL
class NT:
    def __init__(self, mat):
        mat.use_nodes = True
        self.mat = mat
        self.t = mat.node_tree
        self.t.nodes.clear()
        self.x = 0

    def n(self, kind, **props):
        node = self.t.nodes.new(kind)
        node.location = (self.x, 0)
        self.x += 30
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        self.t.links.new(a, b)

    def val(self, v):
        nd = self.n('ShaderNodeValue')
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def rgb(self, hexcol):
        nd = self.n('ShaderNodeRGB')
        c = hex_lin(hexcol) if isinstance(hexcol, str) else hexcol
        nd.outputs[0].default_value = (c[0], c[1], c[2], 1.0)
        return nd.outputs[0]

    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                nd.inputs[i].default_value = x
            else:
                self.link(x, nd.inputs[i])
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.n('ShaderNodeVectorMath', operation=op)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (tuple, list)):
                nd.inputs[i].default_value = x
            else:
                self.link(x, nd.inputs[i])
        if scale is not None:
            nd.inputs[3].default_value = scale
        return nd.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else nd.outputs[0]

    def sep(self, v):
        nd = self.n('ShaderNodeSeparateXYZ')
        self.link(v, nd.inputs[0])
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]

    def comb(self, x, y, z):
        nd = self.n('ShaderNodeCombineXYZ')
        for i, s in enumerate((x, y, z)):
            if isinstance(s, (int, float)):
                nd.inputs[i].default_value = s
            else:
                self.link(s, nd.inputs[i])
        return nd.outputs[0]

    def noise(self, vec, scale=1.0, detail=3.0, rough=0.5, distortion=0.0, dims='3D'):
        nd = self.n('ShaderNodeTexNoise')
        nd.noise_dimensions = dims
        self.link(vec, nd.inputs['Vector'])
        nd.inputs['Scale'].default_value = scale
        nd.inputs['Detail'].default_value = detail
        nd.inputs['Roughness'].default_value = rough
        nd.inputs['Distortion'].default_value = distortion
        return nd.outputs['Fac']

    def mix(self, fac, a, b):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type='MIX')
        for sock, x in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
            if isinstance(x, (int, float)):
                sock.default_value = x
            elif isinstance(x, tuple):
                sock.default_value = x
            else:
                self.link(x, sock)
        return nd.outputs[2]

    def mulc(self, col, fac):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        nd.inputs[0].default_value = 1.0
        self.link(col, nd.inputs[6])
        if isinstance(fac, (int, float)):
            nd.inputs[7].default_value = (fac, fac, fac, 1)
        elif isinstance(fac, tuple):
            nd.inputs[7].default_value = fac
        else:
            self.link(fac, nd.inputs[7])
        return nd.outputs[2]

    def smooth(self, x, e0, e1):
        nd = self.n('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        self.link(x, nd.inputs['Value'])
        nd.inputs['From Min'].default_value = e0
        nd.inputs['From Max'].default_value = e1
        return nd.outputs['Result']

    def coords(self):
        tc = self.n('ShaderNodeTexCoord')
        return tc.outputs['Object']

    def geometry(self):
        return self.n('ShaderNodeNewGeometry')

    def image(self, img, uv_name=None, noncolor=False):
        nd = self.n('ShaderNodeTexImage')
        nd.image = img
        if noncolor and img is not None:
            img.colorspace_settings.name = 'Non-Color'
        if uv_name:
            uvn = self.n('ShaderNodeUVMap')
            uvn.uv_map = uv_name
            self.link(uvn.outputs[0], nd.inputs['Vector'])
        return nd

    def ao(self, distance):
        nd = self.n('ShaderNodeAmbientOcclusion', only_local=True, samples=16)
        nd.inputs['Distance'].default_value = distance
        return nd.outputs['AO']

    def bump(self, height, strength=0.5, distance=0.003, normal=None):
        nd = self.n('ShaderNodeBump')
        self.link(height, nd.inputs['Height'])
        nd.inputs['Strength'].default_value = strength
        nd.inputs['Distance'].default_value = distance
        if normal is not None:
            self.link(normal, nd.inputs['Normal'])
        return nd.outputs['Normal']

    def finish(self, color, rough, metal, ao, normal=None, ao_in_color=0.35, alpha=None):
        """Creates the three pass outputs; returns dict pass->shader socket and the output node."""
        out = self.n('ShaderNodeOutputMaterial', target='CYCLES')
        # color (optionally darkened by AO)
        aoc = self.mix(ao_in_color, (1, 1, 1, 1), ao) if ao is not None else None
        col = self.mulc(color, aoc) if aoc is not None else color
        em_c = self.n('ShaderNodeEmission')
        self.link(col, em_c.inputs['Color'])
        # ORM
        r_ = rough if not isinstance(rough, (int, float)) else self.val(rough)
        m_ = metal if not isinstance(metal, (int, float)) else self.val(metal)
        a_ = ao if ao is not None else self.val(1.0)
        orm = self.comb(a_, r_, m_)
        em_o = self.n('ShaderNodeEmission')
        self.link(orm, em_o.inputs['Color'])
        # normal
        bsdf = self.n('ShaderNodeBsdfPrincipled')
        if normal is not None:
            self.link(normal, bsdf.inputs['Normal'])
        self.link(em_c.outputs[0], out.inputs['Surface'])
        target = self.n('ShaderNodeTexImage')
        self.t.nodes.active = target
        self.mat['_passes'] = {}
        em_a = self.n('ShaderNodeEmission')
        if alpha is not None:
            self.link(alpha, em_a.inputs['Color'])
        else:
            em_a.inputs['Color'].default_value = (1, 1, 1, 1)
        self.passes = {'color': em_c.outputs[0], 'orm': em_o.outputs[0], 'normal': bsdf.outputs[0],
                       'alpha': em_a.outputs[0]}
        return out, target


PASS_SOCKETS = {}  # material name -> (tree helper, output node, target node)


def set_pass(mat, pas, image):
    nt, out, target = PASS_SOCKETS[mat.name]
    nt.t.links.new(nt.passes[pas], out.inputs['Surface'])
    target.image = image
    nt.t.nodes.active = target


# ----------------------------------------------------------------------------- procedural building blocks
def camo(nt, p, cols, scale=4.2, seed=0.0):
    """Camuflaje «Barrio» (el mismo diseño que el uniforme, synth_textures.camo_barrio) en nodos: manchas de tono
    medio de 8-12 cm, manchas oscuras de 4-7 cm y motas claras/oscuras de 1-3 cm alargadas en vertical, con bordes
    dentados. `scale` se ignora (escala real fija)."""
    off = nt.vmath('ADD', p, (seed, seed * 0.7, seed * 1.3))
    big = nt.noise(nt.vmath('SCALE', off, scale=5.0), 1.0, 4.0, 0.55, 0.35)
    mid = nt.noise(nt.vmath('MULTIPLY', nt.vmath('ADD', off, (13.1, 7.7, 3.3)), (13.0, 13.0, 9.8)), 1.0, 4.0, 0.55, 0.3)
    sm1 = nt.noise(nt.vmath('MULTIPLY', nt.vmath('ADD', off, (31.7, 17.3, 9.1)), (34.0, 34.0, 14.0)), 1.0, 3.0, 0.5, 0.2)
    sm2 = nt.noise(nt.vmath('MULTIPLY', nt.vmath('ADD', off, (5.3, 41.9, 23.7)), (40.0, 40.0, 17.0)), 1.0, 3.0, 0.5, 0.2)
    c = nt.rgb(cols[0])
    c = nt.mix(nt.smooth(big, 0.505, 0.515), c, nt.rgb(cols[1]))
    light = nt.math('MULTIPLY', nt.smooth(sm1, 0.6, 0.61), nt.smooth(mid, 0.58, 0.57))
    c = nt.mix(light, c, nt.rgb(cols[2]))
    c = nt.mix(nt.smooth(mid, 0.585, 0.595), c, nt.rgb(cols[3]))
    c = nt.mix(nt.math('MULTIPLY', nt.smooth(sm2, 0.625, 0.635), nt.smooth(big, 0.49, 0.5)), c, nt.rgb(cols[3]))
    # tinta irregular y moteado del tejido
    ink = nt.noise(nt.vmath('SCALE', p, scale=55.0), 1.0, 2.0, 0.5)
    c = nt.mulc(c, nt.math('MULTIPLY_ADD', ink, 0.1, 0.95))
    mot = nt.noise(nt.vmath('SCALE', p, scale=90.0), 1.0, 2.0, 0.5)
    mot = nt.math('MULTIPLY_ADD', mot, 0.16, 0.92)
    return nt.mulc(c, mot)


def fabric_height(nt, p, body_mode=True):
    """Fold / wrinkle height field for the uniform (T-pose object space)."""
    x, y, z = nt.sep(p)
    ax = nt.math('ABSOLUTE', x)
    # arm folds: rings along X, leg folds: rings along Z
    fa = nt.noise(nt.vmath('MULTIPLY', p, (17.0, 3.0, 3.0)), 1.0, 3.0, 0.5, 0.6)
    fl = nt.noise(nt.vmath('MULTIPLY', p, (3.0, 3.0, 12.0)), 1.0, 3.0, 0.5, 0.6)
    ft = nt.noise(nt.vmath('MULTIPLY', p, (7.0, 7.0, 9.0)), 1.0, 2.0, 0.5, 0.4)
    arm = nt.math('MULTIPLY', nt.smooth(ax, 0.21, 0.27), nt.smooth(z, 1.25, 1.3))
    legs = nt.math('MULTIPLY', nt.math('SUBTRACT', 1.0, nt.smooth(z, 0.95, 1.05)), nt.math('SUBTRACT', 1.0, arm))
    tor = nt.math('SUBTRACT', 1.0, nt.math('ADD', arm, legs), clamp=True)
    # joint emphasis: elbow (|x|~0.46), inner elbow, knee (z~0.54), ankle bunching (z~0.26), crotch
    elbow = nt.math('EXPONENT', nt.math('MULTIPLY', -1.0, nt.math('POWER', nt.math('DIVIDE', nt.math('SUBTRACT', ax, 0.46), 0.07), 2.0)))
    knee = nt.math('EXPONENT', nt.math('MULTIPLY', -1.0, nt.math('POWER', nt.math('DIVIDE', nt.math('SUBTRACT', z, 0.55), 0.09), 2.0)))
    ankle = nt.math('EXPONENT', nt.math('MULTIPLY', -1.0, nt.math('POWER', nt.math('DIVIDE', nt.math('SUBTRACT', z, 0.27), 0.06), 2.0)))
    hip = nt.math('EXPONENT', nt.math('MULTIPLY', -1.0, nt.math('POWER', nt.math('DIVIDE', nt.math('SUBTRACT', z, 0.90), 0.07), 2.0)))
    ka = nt.math('MULTIPLY_ADD', elbow, 0.9, 0.35)
    kl = nt.math('ADD', nt.math('ADD', nt.math('MULTIPLY', knee, 0.8), nt.math('MULTIPLY', ankle, 1.0)), nt.math('ADD', nt.math('MULTIPLY', hip, 0.5), 0.3))
    h = nt.math('ADD', nt.math('MULTIPLY', nt.math('MULTIPLY', fa, ka), arm),
                nt.math('MULTIPLY', nt.math('MULTIPLY', fl, kl), legs))
    h = nt.math('ADD', h, nt.math('MULTIPLY', nt.math('MULTIPLY', ft, 0.35), tor))
    # micro weave
    weave = nt.noise(nt.vmath('SCALE', p, scale=700.0), 1.0, 1.0, 0.5)
    h = nt.math('ADD', h, nt.math('MULTIPLY', weave, 0.04))
    return h, (x, y, z, ax)


def rect_mask(nt, a, a0, a1, b, b0, b1, soft=0.004):
    m1 = nt.math('MULTIPLY', nt.smooth(a, a0 - soft, a0 + soft), nt.math('SUBTRACT', 1.0, nt.smooth(a, a1 - soft, a1 + soft)))
    m2 = nt.math('MULTIPLY', nt.smooth(b, b0 - soft, b0 + soft), nt.math('SUBTRACT', 1.0, nt.smooth(b, b1 - soft, b1 + soft)))
    return nt.math('MULTIPLY', m1, m2)


def edge_line(nt, mask, width=0.25):
    """Thin ridge along the border of a soft mask (seam)."""
    d = nt.math('ABSOLUTE', nt.math('SUBTRACT', mask, 0.5))
    return nt.math('SUBTRACT', 1.0, nt.smooth(d, 0.0, width))


# ----------------------------------------------------------------------------- body materials
def body_material(name, region, team, tone, skin_imgs):
    T = TEAMS[team]
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = NT(mat)
    p = nt.coords()
    if region == 'skin':
        col_img, nrm_img, rgh_img = skin_imgs
        tc = nt.image(col_img)
        col = nt.mulc(tc.outputs['Color'], tuple(list(SKIN_TONES[tone]) + [1.0]))
        nm = nt.n('ShaderNodeNormalMap')
        ti = nt.image(nrm_img, noncolor=True)
        nt.link(ti.outputs['Color'], nm.inputs['Color'])
        tr = nt.image(rgh_img, noncolor=True)
        rough = nt.math('MULTIPLY_ADD', tr.outputs['Color'], 0.9, 0.08)
        ao = nt.ao(0.12)
        out, target = nt.finish(col, rough, 0.0, ao, nm.outputs[0], ao_in_color=0.25)
    elif region in ('shirt', 'pants'):
        col = camo(nt, p, T['camo'])
        h, (x, y, z, ax) = fabric_height(nt, p)
        if region == 'pants':
            # knee reinforcement patches (front of the knees)
            kp = rect_mask(nt, z, 0.44, 0.665, nt.math('MULTIPLY', y, -1.0), 0.005, 0.5, soft=0.006)
            col = nt.mulc(col, nt.math('MULTIPLY_ADD', kp, -0.12, 1.0))
            h = nt.math('ADD', h, nt.math('MULTIPLY', edge_line(nt, kp), 0.5))
            h = nt.math('ADD', h, nt.math('MULTIPLY', kp, 0.15))
            # seat reinforcement
            sp = rect_mask(nt, z, 0.80, 0.98, y, 0.06, 0.5, soft=0.01)
            col = nt.mulc(col, nt.math('MULTIPLY_ADD', sp, -0.08, 1.0))
            h = nt.math('ADD', h, nt.math('MULTIPLY', edge_line(nt, sp), 0.4))
        else:
            # sleeve pockets on the upper arms (lateral = top side in T-pose) + elbow patches
            sp = rect_mask(nt, ax, 0.235, 0.33, z, 1.478, 1.6, soft=0.004)
            sp = nt.math('MULTIPLY', sp, rect_mask(nt, y, -0.035, 0.06, z, 0.0, 9.0, soft=0.004))
            col = nt.mulc(col, nt.math('MULTIPLY_ADD', sp, -0.10, 1.0))
            h = nt.math('ADD', h, nt.math('MULTIPLY', edge_line(nt, sp), 0.7))
            vel = nt.math('MULTIPLY', rect_mask(nt, ax, 0.25, 0.30, z, 1.49, 1.6, soft=0.002),
                          rect_mask(nt, y, -0.02, 0.035, z, 0.0, 9.0, soft=0.002))
            col = nt.mix(nt.math('MULTIPLY', vel, 0.85), col, nt.rgb(T['velcro']))
            ep = rect_mask(nt, ax, 0.40, 0.53, y, 0.06, 0.5, soft=0.006)
            col = nt.mulc(col, nt.math('MULTIPLY_ADD', ep, -0.1, 1.0))
            h = nt.math('ADD', h, nt.math('MULTIPLY', edge_line(nt, ep), 0.5))
            # torso side panels (breathable fabric, solid colour) - under the plate carrier
            side = nt.math('MULTIPLY', nt.smooth(z, 1.06, 1.08), nt.math('SUBTRACT', 1.0, nt.smooth(ax, 0.2, 0.22)))
            col = nt.mix(nt.math('MULTIPLY', side, 0.7), col, nt.rgb(T['camo'][3]))
        nrm = nt.bump(h, strength=0.55, distance=0.006)
        ao = nt.ao(0.10)
        out, target = nt.finish(col, 0.88, 0.0, ao, nrm, ao_in_color=0.45)
    elif region == 'boots':
        x, y, z = nt.sep(p)
        base = nt.rgb(T['boots'])
        mot = nt.noise(nt.vmath('SCALE', p, scale=60.0), 1.0, 3.0, 0.6)
        col = nt.mulc(base, nt.math('MULTIPLY_ADD', mot, 0.25, 0.85))
        # laces on the front of the shaft
        lx = nt.math('ABSOLUTE', nt.math('SUBTRACT', nt.math('ABSOLUTE', x), 0.114))
        lm = nt.math('MULTIPLY', nt.math('SUBTRACT', 1.0, nt.smooth(lx, 0.016, 0.022)),
                     nt.math('MULTIPLY', nt.smooth(z, 0.085, 0.095), nt.math('SUBTRACT', 1.0, nt.smooth(y, 0.03, 0.05))))
        lm = nt.math('MULTIPLY', lm, nt.math('SUBTRACT', 1.0, nt.smooth(z, 0.20, 0.21)))
        cross = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', nt.math('ADD', z, nt.math('MULTIPLY', lx, 0.6)), 520.0)))
        lace = nt.math('MULTIPLY', lm, nt.smooth(cross, 0.55, 0.8))
        col = nt.mix(lace, col, nt.rgb('#141414'))
        col = nt.mix(nt.math('MULTIPLY', lm, 0.5), col, nt.mulc(nt.rgb(T['boots']), 0.6))
        h = nt.math('ADD', nt.math('MULTIPLY', mot, 0.2), nt.math('MULTIPLY', lace, 0.6))
        # toe cap seam
        toe = nt.smooth(nt.math('MULTIPLY', y, -1.0), 0.11, 0.115)
        h = nt.math('ADD', h, nt.math('MULTIPLY', edge_line(nt, toe), 0.4))
        nrm = nt.bump(h, strength=0.45, distance=0.004)
        out, target = nt.finish(col, nt.math('MULTIPLY_ADD', mot, 0.2, 0.55), 0.0, nt.ao(0.06), nrm, ao_in_color=0.4)
    elif region == 'gloves':
        mot = nt.noise(nt.vmath('SCALE', p, scale=120.0), 1.0, 2.0, 0.5)
        x, y, z = nt.sep(p)
        ax = nt.math('ABSOLUTE', x)
        knuck = nt.math('MULTIPLY', rect_mask(nt, ax, 0.735, 0.80, z, 1.465, 1.6, soft=0.004), 1.0)
        col = nt.mix(nt.math('MULTIPLY', knuck, 0.6), nt.rgb(T['gloves']), nt.rgb('#101010'))
        col = nt.mulc(col, nt.math('MULTIPLY_ADD', mot, 0.2, 0.9))
        h = nt.math('ADD', nt.math('MULTIPLY', mot, 0.2), nt.math('MULTIPLY', knuck, 0.4))
        nrm = nt.bump(h, strength=0.4, distance=0.003)
        out, target = nt.finish(col, 0.7, 0.0, nt.ao(0.05), nrm, ao_in_color=0.4)
    else:  # sole
        out, target = nt.finish(nt.rgb('#131313'), 0.92, 0.0, nt.ao(0.05), None)
    PASS_SOCKETS[mat.name] = (nt, out, target)
    return mat


# ----------------------------------------------------------------------------- gear materials
def gear_material(mat, kind, team, imgs=None):
    T = TEAMS[team]
    nt = NT(mat)
    p = nt.coords()
    geo = nt.geometry()
    x, y, z = nt.sep(p)
    if kind in ('gear', 'webbing'):
        # cordura mate + cinchas MOLLE de nailon (canto con brillo), presillas cosidas con hilo claro,
        # cantos y costuras gastados, polvo en lo bajo y en las caras que miran arriba
        base = nt.rgb(T['gear'])
        mot = nt.noise(nt.vmath('SCALE', p, scale=45.0), 1.0, 3.0, 0.55)
        blot = nt.noise(nt.vmath('SCALE', p, scale=9.0), 1.0, 2.0, 0.5)               # descolorido por zonas
        col = nt.mulc(base, nt.math('MULTIPLY_ADD', mot, 0.18, 0.9))
        col = nt.mulc(col, nt.math('MULTIPLY_ADD', blot, 0.16, 0.92))
        nrmv = geo.outputs['Normal']
        nx, ny, nz_ = nt.sep(nrmv)
        nz = nt.math('ABSOLUTE', nz_)
        vert = nt.math('SUBTRACT', 1.0, nt.smooth(nz, 0.55, 0.75))
        row = nt.math('FRACT', nt.math('DIVIDE', z, 0.0254))                             # 25,4 mm de paso
        band = nt.math('MULTIPLY', nt.smooth(row, 0.12, 0.16), nt.math('SUBTRACT', 1.0, nt.smooth(row, 0.70, 0.74)))
        u = nt.math('ADD', x, nt.math('MULTIPLY', y, 0.7))
        tack = nt.math('FRACT', nt.math('DIVIDE', u, 0.038))                             # presillas cada 38 mm
        tack = nt.math('SUBTRACT', 1.0, nt.smooth(nt.math('ABSOLUTE', nt.math('SUBTRACT', tack, 0.5)), 0.44, 0.47))
        molle = nt.math('MULTIPLY', band, vert)
        # canto de la cincha: línea clara arriba y abajo de cada fila (el nailon tejido brilla en el borde)
        e1 = nt.math('SUBTRACT', 1.0, nt.smooth(nt.math('ABSOLUTE', nt.math('SUBTRACT', row, 0.165)), 0.0, 0.03))
        e2 = nt.math('SUBTRACT', 1.0, nt.smooth(nt.math('ABSOLUTE', nt.math('SUBTRACT', row, 0.695)), 0.0, 0.03))
        edge = nt.math('MULTIPLY', nt.math('MAXIMUM', e1, e2), vert)
        web = nt.mulc(nt.rgb(T['webbing']), nt.math('MULTIPLY_ADD', mot, 0.16, 0.92))
        # trama de la cincha: rayado fino horizontal
        ribs = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', z, math.pi / 0.003)))
        web = nt.mulc(web, nt.math('MULTIPLY_ADD', ribs, 0.12, 0.92))
        col = nt.mix(molle, col, web)
        col = nt.mix(nt.math('MULTIPLY', edge, 0.45), col, nt.mulc(nt.rgb(T['webbing']), 1.9))
        thread = nt.math('MULTIPLY', tack, molle)
        col = nt.mix(nt.math('MULTIPLY', thread, 0.7), col, nt.rgb(T['thread']))
        # costuras: líneas de pespunte paralelas a los cantos (curvatura) en los paneles
        pt = geo.outputs['Pointiness']
        seam = nt.math('MULTIPLY', nt.smooth(pt, 0.515, 0.535), nt.math('SUBTRACT', 1.0, nt.smooth(pt, 0.55, 0.6)))
        col = nt.mix(nt.math('MULTIPLY', seam, 0.35), col, nt.rgb(T['thread']))
        # desgaste en cantos: más claro y desaturado
        wear = nt.math('MULTIPLY', nt.smooth(pt, 0.53, 0.6), nt.smooth(nt.noise(nt.vmath('SCALE', p, scale=30.0), 1.0, 4.0, 0.6), 0.4, 0.58))
        col = nt.mix(nt.math('MULTIPLY', wear, 0.55), col, nt.mulc(nt.rgb(T['gear']), 1.9))
        # polvo: más abajo (riñonera, bolsillos de pierna, rodilleras) y en las caras que miran arriba
        dn = nt.noise(nt.vmath('SCALE', p, scale=14.0), 1.0, 4.0, 0.6)
        low = nt.smooth(z, 1.05, 0.35)
        upf = nt.smooth(nz_, 0.2, 0.8)
        dust = nt.math('MULTIPLY', nt.math('ADD', nt.math('MULTIPLY', low, 0.5), nt.math('MULTIPLY', upf, 0.45)),
                       nt.smooth(dn, 0.35, 0.7))
        dust = nt.math('MINIMUM', nt.math('ADD', dust, 0.04), 0.55)
        col = nt.mix(nt.math('MULTIPLY', dust, 0.6), col, nt.rgb(T['dust']))
        weave = nt.noise(nt.vmath('SCALE', p, scale=900.0), 1.0, 1.0, 0.5)
        h = nt.math('ADD', nt.math('MULTIPLY', molle, 0.8), nt.math('MULTIPLY', weave, 0.12))
        h = nt.math('ADD', h, nt.math('MULTIPLY', nt.math('MULTIPLY', ribs, molle), 0.12))
        h = nt.math('ADD', h, nt.math('MULTIPLY', thread, 0.25))
        h = nt.math('SUBTRACT', h, nt.math('MULTIPLY', seam, 0.3))
        nrm = nt.bump(h, strength=0.55, distance=0.0015)
        # rugosidad: cordura muy mate, cincha satinada, hilo algo más liso, polvo mate
        lerp = lambda t, a, b: nt.math('MULTIPLY_ADD', nt.math('SUBTRACT', b, a), t, a)
        rough = nt.math('MULTIPLY_ADD', mot, 0.06, 0.86)
        rough = lerp(molle, rough, 0.62)
        rough = lerp(nt.math('MULTIPLY', edge, 0.6), rough, 0.48)
        rough = lerp(dust, rough, 0.95)
        out, target = nt.finish(col, rough, 0.0, nt.ao(0.05), nrm, ao_in_color=0.25)
    elif kind == 'hard':
        # casco / placas pintadas: pintura mate con desconchones claros en cantos, rozaduras y polvo arriba
        base = nt.rgb(T['hard'])
        mot = nt.noise(nt.vmath('SCALE', p, scale=25.0), 1.0, 4.0, 0.55)
        col = nt.mulc(base, nt.math('MULTIPLY_ADD', mot, 0.16, 0.9))
        spk = nt.noise(nt.vmath('SCALE', p, scale=700.0), 1.0, 2.0, 0.5)
        pt = geo.outputs['Pointiness']
        chip = nt.smooth(nt.noise(nt.vmath('SCALE', p, scale=55.0), 1.0, 5.0, 0.7), 0.55, 0.62)
        wear = nt.math('MULTIPLY', nt.smooth(pt, 0.52, 0.6), nt.smooth(nt.noise(nt.vmath('SCALE', p, scale=40.0), 1.0, 4.0, 0.6), 0.45, 0.6))
        wear = nt.math('MAXIMUM', wear, nt.math('MULTIPLY', chip, 0.6))
        col = nt.mix(nt.math('MULTIPLY', wear, 0.6), col, nt.mulc(nt.rgb(T['hard']), 1.8))
        scr = nt.noise(nt.vmath('MULTIPLY', p, (260.0, 260.0, 18.0)), 1.0, 2.0, 0.5)     # rozaduras alargadas
        col = nt.mulc(col, nt.math('MULTIPLY_ADD', nt.smooth(scr, 0.62, 0.7), 0.18, 1.0))
        nz_ = nt.sep(geo.outputs['Normal'])[2]
        dust = nt.math('MULTIPLY', nt.smooth(nz_, 0.3, 0.9), nt.smooth(nt.noise(nt.vmath('SCALE', p, scale=16.0), 1.0, 4.0, 0.6), 0.4, 0.7))
        col = nt.mix(nt.math('MULTIPLY', dust, 0.35), col, nt.rgb(T['dust']))
        nrm = nt.bump(nt.math('ADD', nt.math('MULTIPLY', spk, 0.3), nt.math('MULTIPLY', chip, -0.4)), strength=0.25, distance=0.001)
        rough = nt.math('ADD', nt.math('MULTIPLY_ADD', mot, 0.1, 0.6), nt.math('MULTIPLY', dust, 0.25))
        out, target = nt.finish(col, rough, 0.0, nt.ao(0.05), nrm, ao_in_color=0.25)
    elif kind == 'poly':
        mot = nt.noise(nt.vmath('SCALE', p, scale=80.0), 1.0, 3.0, 0.5)
        # plástico inyectado (hebillas, fastex): negro/oscuro algo brillante, cantos rozados más claros
        col = nt.mulc(nt.rgb(T['poly']), nt.math('MULTIPLY_ADD', mot, 0.2, 0.9))
        pt = geo.outputs['Pointiness']
        col = nt.mix(nt.math('MULTIPLY', nt.smooth(pt, 0.53, 0.62), 0.5), col, nt.mulc(nt.rgb(T['poly']), 2.2))
        nrm = nt.bump(nt.math('MULTIPLY', mot, 0.2), strength=0.2, distance=0.001)
        out, target = nt.finish(col, nt.math('MULTIPLY_ADD', mot, 0.08, 0.4), 0.0, nt.ao(0.04), nrm, ao_in_color=0.3)
    elif kind == 'velcro':
        mot = nt.noise(nt.vmath('SCALE', p, scale=600.0), 1.0, 2.0, 0.6)
        col = nt.mulc(nt.rgb(T['velcro']), nt.math('MULTIPLY_ADD', mot, 0.3, 0.85))
        nrm = nt.bump(mot, strength=0.4, distance=0.001)
        out, target = nt.finish(col, 0.95, 0.0, nt.ao(0.04), nrm)
    elif kind == 'knit':
        ang = nt.math('ARCTAN2', x, nt.math('MULTIPLY', y, -1.0))
        rib = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', ang, 90.0)))
        mot = nt.noise(nt.vmath('SCALE', p, scale=200.0), 1.0, 2.0, 0.5)
        col = nt.mulc(nt.rgb(T['knit']), nt.math('MULTIPLY_ADD', rib, 0.2, 0.85))
        nrm = nt.bump(nt.math('ADD', nt.math('MULTIPLY', rib, 0.6), nt.math('MULTIPLY', mot, 0.2)), strength=0.35, distance=0.0012)
        out, target = nt.finish(col, 0.95, 0.0, nt.ao(0.06), nrm, ao_in_color=0.4)
    elif kind == 'scarf':
        ang = nt.math('ARCTAN2', x, nt.math('MULTIPLY', y, -1.0))
        u = nt.math('MULTIPLY', ang, 0.095)
        if team == 'cuervos':
            # shemagh: tan with dark woven grid and a border band near the bottom
            gu = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', u, math.pi / 0.022)))
            gv = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', z, math.pi / 0.022)))
            line = nt.math('MAXIMUM', nt.math('SUBTRACT', 1.0, nt.smooth(gu, 0.0, 0.16)), nt.math('SUBTRACT', 1.0, nt.smooth(gv, 0.0, 0.16)))
            border = nt.math('MULTIPLY', nt.smooth(z, 1.505, 1.51), nt.math('SUBTRACT', 1.0, nt.smooth(z, 1.53, 1.535)))
            col = nt.mix(nt.math('MAXIMUM', nt.math('MULTIPLY', line, 0.9), border), nt.rgb(T['scarf']), nt.rgb(T['scarf2']))
        else:
            mot = nt.noise(nt.vmath('SCALE', p, scale=18.0), 1.0, 3.0, 0.5)
            col = nt.mix(nt.smooth(mot, 0.5, 0.56), nt.rgb(T['scarf']), nt.rgb(T['scarf2']))
        fine = nt.noise(nt.vmath('SCALE', p, scale=400.0), 1.0, 2.0, 0.5)
        col = nt.mulc(col, nt.math('MULTIPLY_ADD', fine, 0.2, 0.9))
        folds = nt.noise(nt.vmath('MULTIPLY', p, (4.0, 4.0, 22.0)), 1.0, 3.0, 0.5, 0.8)
        nrm = nt.bump(nt.math('ADD', folds, nt.math('MULTIPLY', fine, 0.1)), strength=0.5, distance=0.004)
        out, target = nt.finish(col, 0.93, 0.0, nt.ao(0.06), nrm, ao_in_color=0.5)
    elif kind == 'accent':
        mot = nt.noise(nt.vmath('SCALE', p, scale=300.0), 1.0, 2.0, 0.5)
        col = nt.mulc(nt.rgb(T['accent']), nt.math('MULTIPLY_ADD', mot, 0.15, 0.92))
        out, target = nt.finish(col, 0.75, 0.0, nt.ao(0.03), nt.bump(mot, 0.2, 0.001), ao_in_color=0.2)
    elif kind == 'lens':
        out, target = nt.finish(nt.rgb('#0b0e12'), 0.06, 0.6, None, None)
    elif kind == 'metal':
        out, target = nt.finish(nt.rgb('#5d6064'), 0.38, 0.9, nt.ao(0.03), None)
    elif kind == 'sole':
        mot = nt.noise(nt.vmath('SCALE', p, scale=150.0), 1.0, 2.0, 0.5)
        lug = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', z, 900.0)))
        out, target = nt.finish(nt.mulc(nt.rgb('#262626'), nt.math('MULTIPLY_ADD', mot, 0.2, 0.9)), 0.8, 0.0, nt.ao(0.03),
                                nt.bump(nt.math('MULTIPLY', lug, 0.5), 0.4, 0.002))
    elif kind == 'cap':
        # patrol cap in the team camo, finer fabric relief, darker under the brim seam
        pal = [hex_lin(h) for h in T['camo']]
        mean = [sum(c[j] for c in pal) / len(pal) for j in range(3)]
        pal = [tuple(mean[j] + (c[j] - mean[j]) * 0.72 for j in range(3)) for c in pal]   # igual que el uniforme
        col = camo(nt, nt.vmath('SCALE', p, scale=3.3), pal)
        weave = nt.noise(nt.vmath('SCALE', p, scale=700.0), 1.0, 1.0, 0.5)
        seams = nt.math('ABSOLUTE', nt.math('SINE', nt.math('MULTIPLY', nt.math('ARCTAN2', x, nt.math('MULTIPLY', y, -1.0)), 3.0)))
        seam = nt.math('SUBTRACT', 1.0, nt.smooth(seams, 0.0, 0.05))
        col = nt.mulc(col, nt.math('MULTIPLY_ADD', seam, -0.25, 1.0))
        nrm = nt.bump(nt.math('ADD', nt.math('MULTIPLY', weave, 0.3), nt.math('MULTIPLY', seam, 0.5)), 0.35, 0.0015)
        out, target = nt.finish(col, 0.9, 0.0, nt.ao(0.04), nrm, ao_in_color=0.45)
    elif kind in ('shirt', 'pants'):
        col = camo(nt, p, T['camo'])
        h, _ = fabric_height(nt, p)
        out, target = nt.finish(col, 0.88, 0.0, nt.ao(0.05), nt.bump(h, 0.5, 0.006), ao_in_color=0.45)
    elif kind == 'hair':
        img = imgs.get('hair') if imgs else None
        tint = nt.rgb(HAIR_TINT)
        if img is not None:
            ti = nt.image(img, uv_name='orig')
            lum = nt.n('ShaderNodeRGBToBW')
            nt.link(ti.outputs['Color'], lum.inputs[0])
            # low-contrast strands: the UBC hair texture is mapped in patches; keep it subtle
            col = nt.mulc(tint, nt.math('MULTIPLY_ADD', lum.outputs[0], 0.45, 0.72))
        else:
            col = tint
        out, target = nt.finish(col, 0.72, 0.0, nt.ao(0.02), None, ao_in_color=0.3)
    elif kind == 'img':
        # textura propia (ojos / cejas / pestañas de MakeHuman) por su UV original, con alfa
        ti = nt.image(imgs['img'], uv_name='orig')
        k = imgs.get('img_kind', '')
        if k == 'eyes':
            # oclusión de los párpados sobre el globo: sombra bajo el párpado superior (y las pestañas), algo bajo
            # el inferior y en los lagrimales; la córnea muy lisa para que refleje el cielo
            col = ti.outputs['Color']
            occ = None
            ec = imgs.get('eye_c')
            if ec:
                (cl, cr), r = ec
                t = nt.math('MULTIPLY_ADD', nt.math('SIGN', x), 0.5, 0.5)          # 1 en el ojo izquierdo (+X)
                cx = nt.math('MULTIPLY_ADD', t, cl[0] - cr[0], cr[0])
                cy = nt.math('MULTIPLY_ADD', t, cl[1] - cr[1], cr[1])
                cz = nt.math('MULTIPLY_ADD', t, cl[2] - cr[2], cr[2])
                el = nt.math('DIVIDE', nt.math('SUBTRACT', z, cz), r)                 # altura sobre el centro / radio
                lat = nt.math('DIVIDE', nt.math('ABSOLUTE', nt.math('SUBTRACT', x, cx)), r)
                lid = nt.smooth(el, 0.02, 0.4)
                low = nt.smooth(el, -0.25, -0.5)
                corner = nt.smooth(lat, 0.42, 0.72)
                occ = nt.math('SUBTRACT', 1.0, nt.math('ADD', nt.math('ADD', nt.math('MULTIPLY', lid, 0.6),
                                                                                nt.math('MULTIPLY', low, 0.25)),
                                                       nt.math('MULTIPLY', corner, 0.35)))
                occ = nt.math('MAXIMUM', occ, 0.22)
                col = nt.mulc(col, occ)
            out, target = nt.finish(col, 0.03, 0.0, occ, None, ao_in_color=0.0)
        else:
            # cejas y pestañas: hebras nítidas (las finas pasan el recorte alfa) teñidas del color del pelo de la
            # cara, con variación por hebra (puntas más claras) a partir de la propia textura
            lumn = nt.n('ShaderNodeRGBToBW')
            nt.link(ti.outputs['Color'], lumn.inputs[0])
            tint = imgs.get('tint') or (0.02, 0.016, 0.012)
            var = nt.noise(nt.vmath('SCALE', p, scale=900.0), 1.0, 2.0, 0.5)
            col = nt.mulc(nt.rgb((tint[0], tint[1], tint[2])), nt.math('MULTIPLY_ADD', lumn.outputs[0], 1.2, 0.6))
            col = nt.mulc(col, nt.math('MULTIPLY_ADD', var, 0.3, 0.85))
            a = nt.smooth(ti.outputs['Alpha'], 0.22, 0.46)
            out, target = nt.finish(col, 0.5 if k == 'lashes' else 0.55, 0.0, None, None, ao_in_color=0.0, alpha=a)
    elif kind == 'eyes':
        img = imgs.get('eyes') if imgs else None
        if img is not None:
            ti = nt.image(img, uv_name='orig')
            col = ti.outputs['Color']
        else:
            col = nt.rgb('#3a2a20')
        out, target = nt.finish(col, 0.15, 0.0, None, None)
    else:
        out, target = nt.finish(nt.rgb('#808080'), 0.8, 0.0, None, None)
    PASS_SOCKETS[mat.name] = (nt, out, target)
    return mat


# ----------------------------------------------------------------------------- UV atlas + bake driver
def ensure_atlas_uv(objs):
    for o in objs:
        me = o.data
        if len(me.uv_layers) > 0 and me.uv_layers[0].name != 'atlas':
            me.uv_layers[0].name = 'orig'
        if 'atlas' not in me.uv_layers:
            me.uv_layers.new(name='atlas')
        me.uv_layers.active = me.uv_layers['atlas']
        if 'orig' in me.uv_layers:
            me.uv_layers['orig'].active_render = True
        else:
            me.uv_layers['atlas'].active_render = True
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0035, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, margin=0.0035)
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=0.0035)
    bpy.ops.object.mode_set(mode='OBJECT')


def new_image(name, res, noncolor=False):
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color' if noncolor else 'sRGB'
    return img


def bake(objs, mats, pas, image, samples=1, margin=8):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    for m in mats:
        set_pass(m, pas, image)
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.hide_render = False
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(type='EMIT' if pas in ('color', 'orm', 'alpha') else 'NORMAL', margin=margin, use_clear=True, target='IMAGE_TEXTURES')
    if pas == 'normal':
        kw.update(normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z')
    bpy.ops.object.bake(**kw)


def save_image(img, path):
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
