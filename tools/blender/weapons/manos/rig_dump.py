"""rig_dump.py: blender -b -P rig_dump.py ; saca a rig.npz el reposo del esqueleto de build_arms.py"""
import sys, os
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI + '/..')
import bpy, numpy as np, bdb_arms as A
objs = A.append_arms()
out = {}
for k in ('R', 'L'):
    b = objs['Rig_' + k].data.bones
    out[k + '_rest'] = np.array([np.array(b[n].matrix_local) for n in A.GROUPS]); out[k + '_len'] = np.array([b[n].length for n in A.GROUPS])
    print(k, [(n, b[n].parent.name if b[n].parent else None) for n in A.GROUPS])
np.savez(AQUI + '/rig.npz', **out)
