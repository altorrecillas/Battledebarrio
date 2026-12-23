# Battle de Barrio - soldier body: turns the CC0 Quaternius base body into a clothed soldier body.
# The body mesh is reshaped in place (garments = regions of the same skinned mesh, smoothed + inflated)
# so the clothing never separates from the skin during animation.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from bdb_common import (mesh_arrays, set_mesh_co, edges_array, vertex_normals, taubin_smooth,
                        laplacian_smooth, smooth_scalar, bone_weights, group_weight)

# Material slot indices on the body mesh
SKIN, SHIRT, PANTS, BOOTS, GLOVES, SOLE = 0, 1, 2, 3, 4, 5
REGION_NAMES = ['skin', 'shirt', 'pants', 'boots', 'gloves', 'sole']

WAIST_Z = 1.035      # shirt / pants boundary (belt covers it)
BOOT_TOP_Z = 0.205   # pants / boots boundary
WRIST_X = 0.655      # sleeve / glove boundary (|x|)
ROLLED_X = 0.50      # rolled sleeves end just past the elbow


def weld_and_cut(body, sleeves='long'):
    """Merge UV-seam duplicates and cut straight garment boundaries with plane bisects."""
    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)

    def cut(co, no, pred=None):
        geom = [f for f in bm.faces if pred is None or pred(f.calc_center_median())]
        edges = list({e for f in geom for e in f.edges})
        verts = list({v for f in geom for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom + edges + verts, dist=1e-5, plane_co=co, plane_no=no)

    cut(Vector((0, 0, WAIST_Z)), Vector((0, 0, 1)), lambda c: abs(c.x) < 0.3 and abs(c.z - WAIST_Z) < 0.1)
    cut(Vector((0, 0, BOOT_TOP_Z)), Vector((0, 0, 1)), lambda c: abs(c.z - BOOT_TOP_Z) < 0.1)
    for s in (1, -1):
        cut(Vector((s * WRIST_X, 0, 0)), Vector((1, 0, 0)), lambda c, s=s: c.x * s > 0.55 and c.z > 1.25)
        if sleeves == 'rolled':
            cut(Vector((s * ROLLED_X, 0, 0)), Vector((1, 0, 0)), lambda c, s=s: c.x * s > 0.4 and c.z > 1.25)
    # collar: tilted plane, lower at the front
    nrm = Vector((0, -0.33, 1)).normalized()
    cut(Vector((0, 0, 1.528)), nrm, lambda c: abs(c.x) < 0.16 and 1.40 < c.z < 1.65)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(me)
    bm.free()
    me.update()


def classify_vertices(body, sleeves='long'):
    me = body.data
    co = mesh_arrays(me)
    names, W = bone_weights(body)
    head_w = group_weight(names, W, ('Head', 'neck_01'))
    hand_w = group_weight(names, W, ('hand_', 'index_', 'middle_', 'ring_', 'pinky_', 'thumb_'))
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    eps = 1e-4
    reg = np.full(len(co), SHIRT, dtype=np.int32)
    reg[z < WAIST_Z - eps] = PANTS
    reg[z < BOOT_TOP_Z - eps] = BOOTS
    collar_side = (z - 1.528) * 1.0 - (y * -0.33) * -1.0  # signed distance to the collar plane (unnormalized)
    above_collar = (0.33 * -y * -1.0 + (z - 1.528)) > eps  # n = (0,-0.33,1): dot(p-c, n) = -0.33*y + (z-1.528)
    above_collar = (-0.33 * y + (z - 1.528)) > eps
    reg[(head_w > 0.3) & above_collar & (ax < 0.16)] = SKIN
    reg[above_collar & (ax < 0.16) & (z > 1.44)] = SKIN
    reg[(z > 1.62)] = SKIN
    armzone = (z > 1.25) & (ax > 0.25)
    reg[armzone & (ax > WRIST_X + eps)] = GLOVES
    if sleeves == 'rolled':
        reg[armzone & (ax > ROLLED_X + eps) & (ax <= WRIST_X + eps)] = SKIN
    return co, reg, head_w, hand_w


def face_regions(me, vreg, co_rest, sleeves='long'):
    """Classify faces by their rest-pose centroid (clean boundaries along the bisect cuts)."""
    tri = np.empty(len(me.polygons) * 3, dtype=np.int64)
    me.polygons.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    c = co_rest[tri].mean(axis=1)
    r = vreg[tri]
    x, y, z = c[:, 0], c[:, 1], c[:, 2]
    ax = np.abs(x)
    out = np.full(len(tri), SHIRT, dtype=np.int32)
    out[z < WAIST_Z] = PANTS
    out[z < BOOT_TOP_Z] = BOOTS
    # skin where all three verts are skin, or the centroid is above the collar plane and the verts are mostly skin
    allskin = (r == SKIN).sum(axis=1) >= 2
    above_collar = (-0.33 * y + (z - 1.528)) > 0
    out[allskin & (above_collar | (z > 1.62) | (ax > 0.3))] = SKIN
    # neck: purely geometric (the collar plane was bisected -> clean straight boundary)
    out[above_collar & (ax < 0.16) & (z > 1.44)] = SKIN
    armzone = (z > 1.25) & (ax > 0.25)
    out[armzone & (ax > WRIST_X)] = GLOVES
    if sleeves == 'rolled':
        out[armzone & (ax > ROLLED_X) & (ax <= WRIST_X)] = SKIN
    return out


# limb segments in rest pose: (name, head, tail, bone-weight prefixes)
LIMBS = [
    ('upperarm_l', (0.212, 0.065, 1.456), (0.463, 0.073, 1.456)),
    ('lowerarm_l', (0.463, 0.073, 1.456), (0.706, 0.065, 1.456)),
    ('upperarm_r', (-0.212, 0.065, 1.456), (-0.463, 0.073, 1.456)),
    ('lowerarm_r', (-0.463, 0.073, 1.456), (-0.706, 0.065, 1.456)),
    ('thigh_l', (0.114, 0.036, 0.971), (0.114, 0.036, 0.542)),
    ('calf_l', (0.114, 0.036, 0.542), (0.114, 0.088, 0.086)),
    ('thigh_r', (-0.114, 0.036, 0.971), (-0.114, 0.036, 0.542)),
    ('calf_r', (-0.114, 0.036, 0.542), (-0.114, 0.088, 0.086)),
]


def tubeify(co, names, W, mask, strength, extra, nbins_s=14, nbins_a=12):
    """Pull limb cross-sections toward a smooth per-(s,angle) averaged profile -> fabric tubes.
    strength: per-vertex 0..1, extra: per-vertex additional radius (looseness)."""
    out_disp = np.zeros_like(co)
    for name, h, t in LIMBS:
        if name not in names:
            continue
        bi = names.index(name)
        w = W[:, bi] * mask
        sel = w > 0.02
        if sel.sum() < 20:
            continue
        H = np.array(h); T = np.array(t)
        d = T - H; L = np.linalg.norm(d); d = d / L
        # reference perpendicular frame
        ref = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([0, -1.0, 0])
        u = np.cross(d, ref); u /= np.linalg.norm(u)
        v = np.cross(d, u)
        p = co[sel] - H
        s = p @ d
        r = p - s[:, None] * d
        ru, rv = r @ u, r @ v
        rad = np.sqrt(ru ** 2 + rv ** 2) + 1e-9
        ang = np.arctan2(rv, ru)
        sn = np.clip(s / L, -0.25, 1.25)
        si = np.clip(((sn + 0.25) / 1.5 * nbins_s).astype(int), 0, nbins_s - 1)
        ai = ((ang + np.pi) / (2 * np.pi) * nbins_a).astype(int) % nbins_a
        acc = np.zeros((nbins_s, nbins_a)); cnt = np.zeros((nbins_s, nbins_a))
        np.add.at(acc, (si, ai), rad); np.add.at(cnt, (si, ai), 1)
        prof = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)
        # fill empty bins + smooth (along s heavily, along angle lightly)
        for _ in range(3):
            filled = prof.copy()
            for i in range(nbins_s):
                for j in range(nbins_a):
                    if np.isnan(prof[i, j]):
                        nb = [prof[ii % nbins_s if 0 <= ii < nbins_s else i, jj % nbins_a]
                              for ii, jj in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= ii < nbins_s]
                        nb = [x for x in nb if not np.isnan(x)]
                        if nb:
                            filled[i, j] = np.mean(nb)
            prof = filled
        prof = np.nan_to_num(prof, nan=np.nanmean(prof))
        for _ in range(6):
            p2 = prof.copy()
            p2[1:-1] = 0.25 * prof[:-2] + 0.5 * prof[1:-1] + 0.25 * prof[2:]
            prof = p2
        for _ in range(2):
            prof = 0.25 * np.roll(prof, 1, axis=1) + 0.5 * prof + 0.25 * np.roll(prof, -1, axis=1)
        # bilinear sample
        fs = np.clip((sn + 0.25) / 1.5 * nbins_s - 0.5, 0, nbins_s - 1.001)
        fa = (ang + np.pi) / (2 * np.pi) * nbins_a - 0.5
        i0 = np.floor(fs).astype(int); i1 = np.minimum(i0 + 1, nbins_s - 1); ts = fs - i0
        j0 = np.floor(fa).astype(int) % nbins_a; j1 = (j0 + 1) % nbins_a; ta = fa - np.floor(fa)
        target = (prof[i0, j0] * (1 - ts) * (1 - ta) + prof[i1, j0] * ts * (1 - ta) +
                  prof[i0, j1] * (1 - ts) * ta + prof[i1, j1] * ts * ta)
        k = strength[sel]
        newrad = rad + (target - rad) * k + extra[sel]
        disp = r / rad[:, None] * (newrad - rad)[:, None]
        out_disp[sel] += disp * w[sel][:, None]
    return out_disp


def shape_garments(body, sleeves='long', slim=True):
    """Reshape the base body into a clothed soldier silhouette. Returns per-vertex region array."""
    weld_and_cut(body, sleeves)
    me = body.data
    co0, reg, head_w, hand_w = classify_vertices(body, sleeves)
    names, W = bone_weights(body)
    co = co0.copy()
    edges = edges_array(me)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)

    # --- slim the heroic upper body a little (lats / chest width) ---
    if slim:
        tor = (reg == SHIRT) & (ax < 0.30) & (z > 1.05) & (z < 1.52)
        kz = np.clip((z - 1.05) / 0.2, 0, 1) * np.clip((1.52 - z) / 0.1, 0, 1)
        co[:, 0] = np.where(tor, co[:, 0] * (1.0 - 0.06 * kz), co[:, 0])

    # --- limbs -> loose fabric tubes ---
    cloth = ((reg == SHIRT) | (reg == PANTS)).astype(np.float64)
    cloth = smooth_scalar(cloth, edges, iters=3)
    strength = np.clip(cloth * 1.0, 0, 1) * 0.92
    zz = co[:, 2]
    extra = np.zeros(len(co))
    extra = np.where(reg == SHIRT, 0.010, extra)
    # cargo pants: loose at thigh/knee, tapering to the boot
    pants_extra = (0.016 + 0.006 * np.clip(1 - np.abs(zz - 0.55) / 0.25, 0, 1)
                   - 0.007 * np.clip((zz - 0.80) / 0.15, 0, 1) - 0.008 * np.clip((0.32 - zz) / 0.12, 0, 1))
    extra = np.where(reg == PANTS, pants_extra, extra)
    extra = smooth_scalar(extra, edges, iters=2) * cloth
    # forearms of the shirt: slightly looser; upper arm thinner (heroic biceps)
    arm = (z > 1.3) & (ax > 0.22)
    if slim:
        extra = np.where(arm & (reg == SHIRT) & (ax < 0.47), extra - 0.006, extra)
    co = co + tubeify(co, names, W, cloth, strength, extra)

    # --- torso / hips smoothing (remove abs, pecs) ---
    sw = np.zeros(len(co))
    sw[reg == SHIRT] = 1.0
    sw[reg == PANTS] = 0.8
    sw[reg == BOOTS] = 1.0
    sw[reg == GLOVES] = 0.10
    sw = smooth_scalar(sw, edges, iters=3)
    sw[reg == SKIN] = 0.0
    co = taubin_smooth(co, edges, sw, iters=20, lam=0.55, mu=-0.57)

    # boots: heavy smoothing (toes -> toe box)
    bw = np.where(reg == BOOTS, 1.0, 0.0)
    bw = smooth_scalar(bw, edges, iters=2) * (co0[:, 2] < BOOT_TOP_Z + 0.05)
    co = laplacian_smooth(co, edges, bw, iters=30, lam=0.6)

    set_mesh_co(me, co)
    nrm = vertex_normals(me)
    th = np.zeros(len(co))
    th[reg == SHIRT] = 0.006
    th[reg == PANTS] = 0.004
    th[reg == BOOTS] = 0.014
    th[reg == GLOVES] = 0.0035
    th = smooth_scalar(th, edges, iters=2)
    th[reg == SKIN] = 0.0
    co = co + nrm * th[:, None]

    # boots: flat sole, slightly wider at the bottom
    bm_ = reg == BOOTS
    low = bm_ & (co[:, 2] < 0.045)
    co[:, 2] = np.where(bm_, np.maximum(co[:, 2], 0.0), co[:, 2])
    fx = np.sign(co[:, 0]) * 0.114
    co[:, 0] = np.where(low, fx + (co[:, 0] - fx) * 1.07, co[:, 0])
    set_mesh_co(me, co)
    return reg, co0


def assign_materials(body, reg, mats, co_rest, sleeves='long'):
    me = body.data
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    freg = face_regions(me, reg, co_rest, sleeves)
    co = mesh_arrays(me)
    tri = np.empty(len(me.polygons) * 3, dtype=np.int64)
    me.polygons.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    fz = co[tri][:, :, 2].mean(axis=1)
    freg = np.where((freg == BOOTS) & (fz < 0.022), SOLE, freg)
    me.polygons.foreach_set('material_index', freg.astype(np.int32))
    me.update()
    return freg
