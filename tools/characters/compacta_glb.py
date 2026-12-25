#!/usr/bin/env python3
"""Compacta el GLB de los soldados sin pérdida visible: pesos y normales a 16 y 8 bits normalizados (KHR_mesh_quantization, que GLTFLoader lee
directamente), _FLEX a 8 bits, huesos a 8 bits e índices a 16. python3 tools/characters/compacta_glb.py entrada.glb salida.glb"""
import json, struct, sys
import numpy as np

COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NUM = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def main(ent, sal):
    b = open(ent, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    datos = b[20 + n + 8:]

    def lee(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        t, k = COMP[a['componentType']], NUM[a['type']]
        assert 'byteStride' not in v or v['byteStride'] == np.dtype(t).itemsize * k
        return np.frombuffer(datos, t, a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)
    papel = {}
    for m in j['meshes']:
        for p in m['primitives']:
            for k, i in p['attributes'].items():
                papel[i] = k
            papel[p['indices']] = 'indices'
    sale, vistas, pos = [], [], 0
    for i, a in enumerate(j['accessors']):
        x, k = lee(i), papel.get(i)
        paso, norm = None, False
        if k == 'WEIGHTS_0':
            w = x / np.maximum(x.sum(1, keepdims=True), 1e-9)
            q = np.floor(w * 65535).astype(np.int64)
            q[np.arange(len(q)), w.argmax(1)] += 65535 - q.sum(1)                   # suman 1 exacto
            x, norm = q.astype(np.uint16), True
        elif k == 'NORMAL':
            u = x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
            x, norm, paso = np.c_[np.round(u * 32767), np.zeros(len(u))].astype(np.int16), True, 8
        elif k == '_FLEX':
            x, norm = np.round(np.clip(x, -1, 1) * 127).astype(np.int8), True
        elif k == 'JOINTS_0' and x.max() < 256:
            x = x.astype(np.uint8)
        elif k == 'indices' and x.max() < 65535:
            x = x.astype(np.uint16)
        c = np.ascontiguousarray(x).tobytes()
        a['componentType'] = next(q for q, t in COMP.items() if t == x.dtype)
        a.pop('byteOffset', None)
        a.pop('normalized', None)
        if norm:
            a['normalized'] = True
        if k == 'NORMAL':
            a.pop('min', None), a.pop('max', None)
        pos += -pos % 4
        v = dict(buffer=0, byteOffset=pos, byteLength=len(c))
        if paso:
            v['byteStride'] = paso
        if k:
            v['target'] = 34963 if k == 'indices' else 34962
        a['bufferView'] = len(vistas)
        vistas.append(v)
        sale.append((pos, c))
        pos += len(c)
    total = pos + (-pos % 4)
    B = bytearray(total)
    for p, c in sale:
        B[p:p + len(c)] = c
    j['bufferViews'], j['buffers'] = vistas, [dict(byteLength=total)]
    for q in ('extensionsUsed', 'extensionsRequired'):
        j[q] = sorted(set(j.get(q, [])) | {'KHR_mesh_quantization'})
    J = json.dumps(j, separators=(',', ':')).encode()
    J += b' ' * (-len(J) % 4)
    with open(sal, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(J) + total) + struct.pack('<I4s', len(J), b'JSON') + J + struct.pack('<I4s', total, b'BIN\0') + B)
    print(f'{len(b) / 1e6:.1f} → {(28 + len(J) + total) / 1e6:.1f} MB')


main(*sys.argv[1:3])
