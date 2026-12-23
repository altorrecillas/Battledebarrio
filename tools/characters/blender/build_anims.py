# Battle de Barrio - retargets the CC0 Mesh2Motion animation set onto the soldier skeleton
# (Quaternius UBC rig) and exports public/assets/characters/soldier_anims.glb + soldier_anims.json.
#
#   blender -b --factory-startup -P tools/characters/blender/build_anims.py -- [--preview out_prefix] [--no-export]
#
import bpy, os, sys, json, math
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
from bdb_common import *  # noqa
import retarget as RT

ARGS = argv_after_dashes()
M2M = os.path.join(CACHE, 'm2m')
OUT_CHAR = os.path.join(ROOT, 'public', 'assets', 'characters')

# (source file, exported clip name, loop, kind)
CLIPS = [
    ('rifle-idle', 'idle', True, 'stance'),
    ('rifle-walk', 'walk_fwd', True, 'loco'),
    ('rifle-run', 'run_fwd', True, 'loco'),
    ('sprint', 'sprint', True, 'loco'),
    ('strafe-left', 'strafe_l', True, 'loco'),
    ('strafe-right', 'strafe_r', True, 'loco'),
    ('walk-backwards', 'walk_back', True, 'loco'),
    ('crouch-idle', 'crouch_idle', True, 'stance'),
    ('crouch-walk', 'crouch_fwd', True, 'loco'),
    ('rifle-fire', 'fire', False, 'action'),
    ('rifle-reload', 'reload', False, 'action'),
    ('jump-start', 'jump_start', False, 'action'),
    ('jump-air', 'jump_air', True, 'stance'),
    ('jump-land', 'jump_land', False, 'action'),
    ('hit-chest', 'hit_chest', False, 'action'),
    ('hit-head', 'hit_head', False, 'action'),
    ('hit-knockback', 'hit_knock', False, 'action'),
    ('death-a', 'death_a', False, 'death'),
    ('death-b', 'death_b', False, 'death'),
    ('death-c', 'death_c', False, 'death'),
    ('death-d', 'death_d', False, 'death'),
    ('grenade-throw', 'grenade', False, 'action'),
    ('pistol-idle', 'pistol_idle', True, 'stance'),
    ('pistol-walk', 'pistol_walk', True, 'loco'),
    ('pistol-fire', 'pistol_fire', False, 'action'),
    ('pistol-reload', 'pistol_reload', False, 'action'),
    ('turn-left-90', 'turn_l', False, 'action'),
    ('turn-right-90', 'turn_r', False, 'action'),
    ('walk', 'walk_plain', True, 'loco'),
    ('jog', 'jog', True, 'loco'),
]


HR = '--rig' in ARGS and ARGS[ARGS.index('--rig') + 1] == 'hr'
OUT_NAME = 'soldier_hr_anims' if HR else 'soldier_anims'


def import_target():
    if HR:
        # esqueleto del soldado realista: el mismo código que build_human.py (reposo idéntico al de soldier_hr.glb)
        import hs_body as HB
        return HB.make_rig(HB.Data())
    objs = import_gltf(UBC_MALE)
    arm = [o for o in objs if o.type == 'ARMATURE'][0]
    for o in objs:
        if o is not arm:
            bpy.data.objects.remove(o)
    arm.name = 'Armature'
    return arm


def source_action(src):
    ad = src.animation_data
    act = ad.action if ad and ad.action else None
    if act is None and ad:
        for t in ad.nla_tracks:
            for s in t.strips:
                act = s.action
    if ad:
        for t in list(ad.nla_tracks):
            ad.nla_tracks.remove(t)
    return act


def foot_speed(arm, act, fps):
    """Native ground speed of a locomotion cycle: speed of the planted foot (lowest foot) in m/s."""
    arm.animation_data.action = act
    try:
        arm.animation_data.action_slot = act.slots[0]
    except Exception:
        pass
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    pts = {'foot_l': [], 'foot_r': []}
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        for b in pts:
            pts[b].append((arm.matrix_world @ arm.pose.bones[b].head).copy())
    speeds = []
    for i in range(len(pts['foot_l']) - 1):
        zl, zr = pts['foot_l'][i].z, pts['foot_r'][i].z
        b = 'foot_l' if zl < zr else 'foot_r'
        if min(zl, zr) > 0.16:
            continue
        d = pts[b][i + 1] - pts[b][i]
        d.z = 0
        speeds.append(d.length * fps)
    speeds.sort()
    if not speeds:
        return 0.0, (0, 0), 0.0
    med = speeds[len(speeds) // 2]
    # direction of travel (opposite of planted-foot motion), character space (Blender: -Y forward)
    dsum = Vector((0, 0, 0))
    for i in range(len(pts['foot_l']) - 1):
        zl, zr = pts['foot_l'][i].z, pts['foot_r'][i].z
        b = 'foot_l' if zl < zr else 'foot_r'
        if min(zl, zr) > 0.16:
            continue
        d = pts[b][i + 1] - pts[b][i]
        dsum -= Vector((d.x, d.y, 0))
    if dsum.length > 1e-6:
        dsum.normalize()
    # phase reference: normalized time where the LEFT foot is furthest along the travel direction (heel strike)
    best, phase0 = -1e9, 0.0
    n = len(pts['foot_l'])
    for i in range(n):
        p = pts['foot_l'][i]
        proj = p.x * dsum.x + p.y * dsum.y
        if proj > best:
            best, phase0 = proj, i / max(1, n - 1)
    arm.animation_data.action = None
    return med, (dsum.x, dsum.y), phase0


def main():
    reset_scene()
    scene = bpy.context.scene
    fps = scene.render.fps / scene.render.fps_base
    arm = import_target()
    RT.clear_pose(arm)
    meta = {}
    acts = []
    ref_pose = None
    only = None
    if '--only' in ARGS:
        only = ARGS[ARGS.index('--only') + 1].split(',')
    for src_name, name, loop, kind in CLIPS:
        if only and name not in only:
            continue
        path = os.path.join(M2M, src_name + '.glb')
        if not os.path.exists(path):
            print('MISSING', path)
            continue
        new = import_gltf(path)
        src = [o for o in new if o.type == 'ARMATURE'][0]
        act = source_action(src)
        if HR and ref_pose is None:
            ref_pose = RT.reference_pose(src, arm)
        act_new = RT.bake_retarget(src, act, arm, name, ref=ref_pose if HR else None)
        for o in new:
            bpy.data.objects.remove(o)
        bpy.data.actions.remove(act)
        RT.clear_pose(arm)
        dur = (act_new.frame_range[1] - act_new.frame_range[0]) / fps
        info = {'duration': round(dur, 4), 'loop': loop, 'kind': kind, 'source': f'mesh2motion:{src_name}'}
        if kind == 'loco':
            sp, d, ph = foot_speed(arm, act_new, fps)
            info['speed'] = round(sp, 3)
            info['phase0'] = round(ph, 3)
            # Blender (x right?, -y forward) -> game local (x right, z forward): character faces -Y in Blender.
            info['dir'] = [round(-d[0], 3), round(-d[1], 3)]
        meta[name] = info
        acts.append(act_new)
        print('CLIP', name, json.dumps(info))
    # NLA tracks so the exporter sees every action
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = None
    for a in acts:
        tr = ad.nla_tracks.new()
        tr.name = a.name
        st = tr.strips.new(a.name, int(a.frame_range[0]), a)
        tr.mute = False
    prev = arg_val('--preview')
    if prev:
        render_previews(arm, acts, prev)
    if arg_val('--save'):
        for a in acts:
            a.use_fake_user = True
        bpy.ops.wm.save_as_mainfile(filepath=arg_val('--save'))
    if '--no-export' not in ARGS:
        os.makedirs(OUT_CHAR, exist_ok=True)
        for o in bpy.context.scene.objects:
            o.select_set(False)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT_CHAR, OUT_NAME + '.glb'), export_format='GLB', use_selection=True,
                                  export_animations=True, export_animation_mode='NLA_TRACKS', export_skins=True,
                                  export_force_sampling=True, export_frame_step=1, export_optimize_animation_size=True,
                                  export_anim_single_armature=True, export_reset_pose_bones=True, export_def_bones=False,
                                  export_materials='NONE', export_yup=True)
        with open(os.path.join(OUT_CHAR, OUT_NAME + '.json'), 'w') as f:
            json.dump({'fps': fps, 'clips': meta,
                       'credits': 'Animations: Mesh2Motion (CC0, github.com/Mesh2Motion/mesh2motion-app), retargeted.'}, f, indent=1)
        print('EXPORTED anims', len(acts))


def arg_val(name):
    if name in ARGS:
        i = ARGS.index(name)
        if i + 1 < len(ARGS):
            return ARGS[i + 1]
    return None


def render_previews(arm, acts, prefix):
    pass


if __name__ == '__main__':
    main()
