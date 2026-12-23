"""Turno de GPU automático para cualquier script de Blender: la gráfica se pide solo mientras Cycles hornea o renderiza.

    BDB_GPU_TURN=<carpeta> blender -b --factory-startup -P tools/blender/turno_gpu.py -P <script>.py -- <args>

<carpeta> tiene los cerrojos: gpu.gate (torno: quien espera no deja que se le cuelen), gpu.lock (exclusivo quien mide
rendimiento; compartido los demás) y gpu.bake (un horneado a la vez). Un horneado convive con las capturas cortas si hay
memoria libre (BDB_GPU_MB, 3200 por defecto). Sin la variable, o con Cycles en CPU, no hace nada. Modelar, desplegar UV,
componer texturas y exportar no retienen a nadie: un trabajo largo se trocea solo y entre pasada y pasada entran los demás.
"""
import fcntl
import os
import subprocess
import time

import bpy

DIR = os.environ.get('BDB_GPU_TURN')
ALWAYS = os.environ.get('BDB_GPU_TURN_CPU') == '1'   # solo para probar el protocolo sin usar la gráfica


def _free_mb():
    try:
        return int(subprocess.run(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
                                  capture_output=True, text=True, timeout=20).stdout.split()[0])
    except Exception:
        return 1 << 20


def _uses_gpu():
    sc = bpy.context.scene
    return ALWAYS or sc.render.engine != 'CYCLES' or sc.cycles.device == 'GPU'


class Turno:
    """with Turno(): …   turno de horneado (reentrante: un render dentro de otro no se bloquea)."""
    depth = 0
    fds = []

    def __enter__(self):
        cls = type(self)
        cls.depth += 1
        if cls.depth > 1:
            return self
        t0 = time.time()
        partida = os.path.join(DIR, 'jugando.sh')      # jugar tiene prioridad: se espera a que acabe la partida
        while os.path.exists(partida) and subprocess.run(['bash', partida]).returncode == 0:
            time.sleep(5)
        for name, mode in (('gpu.bake', fcntl.LOCK_EX), ('gpu.gate', fcntl.LOCK_EX), ('gpu.lock', fcntl.LOCK_SH)):
            f = open(os.path.join(DIR, name), 'a')
            fcntl.flock(f, mode)
            cls.fds.append(f)
        # con el torno cogido no entra nadie más: basta con que las capturas en marcha dejen sitio
        need, t1 = int(os.environ.get('BDB_GPU_MB', '3200')), time.time()
        while _free_mb() < need and time.time() - t1 < 300:
            time.sleep(2)
        gate = cls.fds.pop(1)
        fcntl.flock(gate, fcntl.LOCK_UN)
        gate.close()
        self.t = time.time()
        self.wait = self.t - t0
        return self

    def __exit__(self, *exc):
        cls = type(self)
        cls.depth -= 1
        if cls.depth:
            return False
        while cls.fds:
            f = cls.fds.pop()
            fcntl.flock(f, fcntl.LOCK_UN)
            f.close()
        used = time.time() - self.t
        if used > 20 or self.wait > 20:
            print(f'[turno_gpu] espera {self.wait:.0f} s, uso {used:.0f} s', flush=True)
        return False


class _Op:
    """Operador de Blender que toma el turno mientras se ejecuta; lo demás (poll, get_rna_type…) pasa tal cual."""

    def __init__(self, op):
        self._op = op

    def __call__(self, *a, **k):
        if not _uses_gpu():
            return self._op(*a, **k)
        with Turno():
            return self._op(*a, **k)

    def __getattr__(self, n):
        return getattr(self._op, n)


class _Sub:
    def __init__(self, sub, names):
        self._sub = sub
        self._names = names

    def __getattr__(self, n):
        op = getattr(self._sub, n)
        return _Op(op) if n in self._names else op


if DIR and os.path.isdir(DIR):
    # los avisos object_bake_pre/complete de bpy.app.handlers no saltan en segundo plano: se envuelven los operadores
    bpy.ops.object = _Sub(bpy.ops.object, {'bake'})
    bpy.ops.render = _Sub(bpy.ops.render, {'render'})
    print('[turno_gpu] activo:', DIR, flush=True)
