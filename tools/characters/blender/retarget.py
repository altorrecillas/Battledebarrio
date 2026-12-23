# Battle de Barrio - offline animation retargeting (Blender) between UE-style humanoid rigs
# (Quaternius UAL / Mesh2Motion -> Quaternius UBC soldier skeleton).
# Method: per bone, the target keeps the source's world-space rotation delta from the rest pose;
# pelvis translation is scaled by the pelvis-height ratio.
import bpy, math
from mathutils import Matrix, Quaternion, Vector

NAME_MAP = {'head': 'Head', 'head_leaf': None}


def tgt_name(src_name, tgt_arm):
    n = NAME_MAP.get(src_name, src_name)
    if n is None:
        return None
    return n if n in tgt_arm.data.bones else None


def rest_world(arm):
    mw = arm.matrix_world
    return {b.name: (mw @ b.matrix_local) for b in arm.data.bones}


SRC_NAME = {'Head': 'head'}
ALIGN = ('spine_', 'neck_', 'Head', 'clavicle_', 'upperarm_', 'lowerarm_', 'hand_', 'thumb_', 'index_', 'middle_',
         'ring_', 'pinky_', 'thigh_', 'calf_', 'foot_', 'ball_')


def reference_pose(src_arm, tgt_arm):
    """Rotaciones de mundo de los huesos del destino colocados como la pose de reposo del origen (T-pose de
    Mesh2Motion): cada hueso se alinea a la dirección del hueso del origen por el arco mínimo, en orden
    jerárquico (la corrección del padre se propaga); en las manos el giro sobre el eje lo fija la línea de
    nudillos (índice → meñique). Con esto el reposo en A del esqueleto nuevo no deforma las animaciones."""
    Rs = rest_world(src_arm)
    Rt = rest_world(tgt_arm)
    Y = Vector((0.0, 1.0, 0.0))
    corr, ref = {}, {}

    def visit(b):
        pc = corr[b.parent.name] if b.parent else Quaternion()
        tn = b.name
        sn = SRC_NAME.get(tn, tn)
        c = pc
        if sn in Rs and tn.startswith(ALIGN):
            dt = pc @ (Rt[tn].to_3x3() @ Y)
            ds = Rs[sn].to_3x3() @ Y
            c = dt.rotation_difference(ds) @ pc
            if tn.startswith('hand_'):
                sd = tn[-1]
                a, z = f'index_01_{sd}', f'pinky_01_{sd}'
                if a in Rs and z in Rs and a in Rt and z in Rt:
                    kt = c @ (Rt[z].to_translation() - Rt[a].to_translation())
                    ks = Rs[z].to_translation() - Rs[a].to_translation()
                    d = ds.normalized()
                    kt = (kt - d * kt.dot(d)).normalized()
                    ks = (ks - d * ks.dot(d)).normalized()
                    ang = math.atan2(d.dot(kt.cross(ks)), kt.dot(ks))
                    c = Quaternion(d, ang) @ c
        corr[tn] = c
        ref[tn] = c @ Rt[tn].to_quaternion()
        for ch in b.children:
            visit(ch)
    for b in tgt_arm.data.bones:
        if b.parent is None:
            visit(b)
    return ref


def bake_retarget(src_arm, action, tgt_arm, name, frame_range=None, fps_in=None, loop=False,
                  pelvis_scale=None, keep_root_motion=False, step=1, lock_root=True, ref=None):
    """Evaluates `action` on src_arm frame by frame and writes a new action on tgt_arm.
    Returns the new action."""
    scene = bpy.context.scene
    if src_arm.animation_data is None:
        src_arm.animation_data_create()
    src_arm.animation_data.action = action
    # Blender 4.4+: slotted actions
    try:
        if action.slots and src_arm.animation_data.action_slot is None:
            src_arm.animation_data.action_slot = action.slots[0]
    except Exception:
        pass
    f0, f1 = frame_range if frame_range else (int(math.floor(action.frame_range[0])), int(math.ceil(action.frame_range[1])))
    Rs = rest_world(src_arm)
    Rt = rest_world(tgt_arm)
    if pelvis_scale is None:
        hs = Rs['pelvis'].to_translation().z if 'pelvis' in Rs else 1.0
        ht = Rt['pelvis'].to_translation().z if 'pelvis' in Rt else 1.0
        pelvis_scale = ht / max(1e-6, hs)
    mapping = []
    for b in src_arm.data.bones:
        tn = tgt_name(b.name, tgt_arm)
        if tn:
            mapping.append((b.name, tn))
    # offsets: Rs^-1 * Rt (rotation only)
    off = {tn: Rs[sn].to_quaternion().inverted() @ (ref[tn] if ref and tn in ref else Rt[tn].to_quaternion())
           for sn, tn in mapping}
    tgt_bones = tgt_arm.data.bones
    mwt = tgt_arm.matrix_world
    # prepare target action
    if tgt_arm.animation_data is None:
        tgt_arm.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    tgt_arm.animation_data.action = act
    frames = list(range(f0, f1 + 1, step))
    if frames[-1] != f1:
        frames.append(f1)
    src_pbs = src_arm.pose.bones
    tgt_pbs = tgt_arm.pose.bones
    rest_pelvis_t = Rt['pelvis'].to_translation() if 'pelvis' in Rt else Vector()
    rest_pelvis_s = Rs['pelvis'].to_translation() if 'pelvis' in Rs else Vector()
    keys = {tn: [] for _, tn in mapping}
    pel_keys = []
    for f in frames:
        scene.frame_set(f)
        mws = src_arm.matrix_world
        world_rot = {}
        for sn, tn in mapping:
            P = (mws @ src_pbs[sn].matrix).to_quaternion()
            world_rot[tn] = P @ off[tn]
        # pelvis position (world) scaled about the rest origin
        if 'pelvis' in src_pbs:
            ps = (mws @ src_pbs['pelvis'].matrix).to_translation()
            if lock_root and not keep_root_motion:
                pass
            delta = ps - rest_pelvis_s
            if not keep_root_motion:
                pass
            pt = rest_pelvis_t + delta * pelvis_scale
            pel_keys.append((f, pt))
        # local rotations
        for sn, tn in mapping:
            bone = tgt_bones[tn]
            Rb = Rt[tn].to_quaternion()
            if bone.parent is not None and bone.parent.name in world_rot:
                Pp = world_rot[bone.parent.name]
                Rp = Rt[bone.parent.name].to_quaternion()
                rest_local = Rp.inverted() @ Rb
                basis = rest_local.inverted() @ (Pp.inverted() @ world_rot[tn])
            elif bone.parent is not None:
                # parent not driven: assume parent at rest
                Rp = Rt[bone.parent.name].to_quaternion()
                rest_local = Rp.inverted() @ Rb
                basis = rest_local.inverted() @ (Rp.inverted() @ world_rot[tn])
            else:
                basis = Rb.inverted() @ (mwt.to_quaternion().inverted() @ world_rot[tn])
            keys[tn].append((f, basis.normalized()))
    # write keyframes
    for tn, lst in keys.items():
        pb = tgt_pbs[tn]
        pb.rotation_mode = 'QUATERNION'
        prev = None
        for f, q in lst:
            if prev is not None and prev.dot(q) < 0:
                q = -q
            prev = q
            pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion', frame=f - f0, group=tn)
    if 'pelvis' in tgt_pbs and pel_keys:
        pb = tgt_pbs['pelvis']
        bone = tgt_bones['pelvis']
        for f, pt in pel_keys:
            # convert desired world head position into the bone's basis location
            parent_m = (mwt @ bone.parent.matrix_local) if bone.parent else mwt
            # pose of parent assumed at rest (root bone never animated here)
            rest_head_world = (mwt @ bone.matrix_local).to_translation()
            d_world = pt - rest_head_world
            # basis location is expressed in the bone's rest frame
            R = (mwt @ bone.matrix_local).to_3x3().normalized()
            pb.location = R.inverted() @ d_world
            pb.keyframe_insert('location', frame=f - f0, group='pelvis')
    tgt_arm.animation_data.action = None
    return act


def clear_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector()
        pb.scale = Vector((1, 1, 1))
