"""Hornea un mapa de la costa leyendo a la vez lo publicado y el borrador (kit, texturas, cielos), sin tocar build_map.py ni public/.

    bash gpu.sh blender -P tools/world/miami_platja/cielos/hornea.py -- --map mp_corte_noche [--level lvl_costa.level] [--bake none|fast|full]
            [--out <carpeta>] [--samples N] [--cpu] [--nogrid] [--solo-rejilla] [--hilos 3]
    … --banco        el banco de pruebas en vez de la plaza (sale en <taller>/luz/banco)

Monta en <taller>/luz/raiz una raíz con enlaces: `tools` es la del proyecto y public/assets/env/{hdri,props,textures} junta lo publicado con
el borrador, con los manifiestos fundidos (*.mas.<equipo>.json). build_map.py, bake.py y lightgrid.py trabajan sobre esa raíz.
"""
import atexit
import glob
import json
import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(AQUI, '..', '..', '..', '..'))
TALLER = os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte')
BORRADOR = os.environ.get('BDB_BORRADOR') or os.path.join(TALLER, 'borrador')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv[:-1] else d         # noqa: E731


def raiz(mapa):
    """Raíz de enlaces. Una por mapa y proceso, para que varios horneados a la vez no se pisen; se borra al acabar."""
    todas = os.path.join(TALLER, 'luz', 'raiz')
    for d in glob.glob(os.path.join(todas, '*.[0-9]*')):       # las de procesos que ya no existen
        if not os.path.exists(f'/proc/{d.rsplit(".", 1)[1]}'):
            shutil.rmtree(d, ignore_errors=True)
    R = os.path.join(todas, f'{mapa}.{os.getpid()}')
    shutil.rmtree(R, ignore_errors=True)
    atexit.register(shutil.rmtree, R, ignore_errors=True)
    env = os.path.join(R, 'public', 'assets', 'env')
    os.makedirs(env)
    os.symlink(os.path.join(ROOT, 'tools'), os.path.join(R, 'tools'))
    for c, junta in (('hdri', None), ('props', ('props_manifest', 'props')), ('textures', ('materials', 'materials'))):
        d = os.path.join(env, c)
        os.makedirs(d)
        for origen in (os.path.join(ROOT, 'public', 'assets', 'env', c), os.path.join(BORRADOR, 'assets', 'env', c)):
            for f in sorted(os.listdir(origen)) if os.path.isdir(origen) else ():
                if '.tmp' in f:
                    continue
                q = os.path.join(d, f)
                if os.path.lexists(q):
                    os.remove(q)
                os.symlink(os.path.join(origen, f), q)
        if junta:
            nombre, clave = junta
            j = json.load(open(os.path.join(d, nombre + '.json')))
            base = j.setdefault(clave, {}) if clave in j else j
            for f in sorted(glob.glob(os.path.join(d, nombre + '.mas.*.json'))):
                try:
                    x = json.load(open(f))
                    base.update(x.get(clave, x))
                except ValueError as e:
                    print(f'[hornea] {os.path.basename(f)} no se puede leer todavía: {e}')
            os.remove(os.path.join(d, nombre + '.json'))
            json.dump(j, open(os.path.join(d, nombre + '.json'), 'w'))
    return R


def cristal_transparente(bake):
    """En la plaza, los cristales (planos sin hornear, 2,5 cm por delante de su carpintería) no tapan la luz: los marcos salían negros."""
    real = bake.hide_from_rays

    def oculta(objs):
        real(objs)
        for ob in objs:
            if ob.get('mat') in ('glass', 'mp_ventanas'):
                for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow', 'visible_volume_scatter'):
                    setattr(ob, k, False)
    bake.hide_from_rays = oculta


# Cuánto color del cielo azul queda en lo horneado. Entero, en las calas salían violetas los peldaños y el hormigón en sombra.
COLOR_CIELO = {'mp_calas': .62}


def templa_cielo(bake, k):
    """Solo para el horneado: el mismo cielo, con la misma claridad, a k de su color."""
    real = bake.setup_world

    def pone(sc, *a, **kw):
        real(sc, *a, **kw)
        nt = sc.world.node_tree
        for env in [n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT']:
            salidas = [q.to_socket for q in env.outputs['Color'].links]
            gris, mezcla = nt.nodes.new('ShaderNodeRGBToBW'), nt.nodes.new('ShaderNodeMixRGB')
            mezcla.inputs['Fac'].default_value = k
            nt.links.new(env.outputs['Color'], gris.inputs['Color'])
            nt.links.new(gris.outputs['Val'], mezcla.inputs['Color1'])
            nt.links.new(env.outputs['Color'], mezcla.inputs['Color2'])
            for s in salidas:
                nt.links.new(mezcla.outputs['Color'], s)
            print(f'[hornea] cielo al {k:.0%} de su color en {len(salidas)} entrada(s)')
    bake.setup_world = pone


def main():
    import bpy
    mapa, banco = opt('--map', 'mp_corte_noche'), '--banco' in argv
    nivel = opt('--level', 'miami_platja.cielos.banco' if banco else 'lvl_costa.level')
    out = opt('--out', os.path.join(TALLER, 'luz', 'banco', 'assets', 'env', 'maps') if banco else os.path.join(BORRADOR, 'assets', 'env', 'maps'))
    viejos = os.environ.get('BANCO_MODULOS')               # otra carpeta de la que tomar bake.py y lightgrid.py (para comparar versiones)
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'world', 'blender'))
    if viejos:
        sys.path.insert(0, viejos)
        import bake                                        # noqa: F401  antes de que build_map ponga su carpeta delante
        import lightgrid                                   # noqa: F401
    import build_map as bm
    import bake
    bm.ROOT = raiz(mapa)
    hilos = int(opt('--hilos', '3'))
    ciclos = bake.setup_cycles

    def setup_cycles(sc, cfg):
        ciclos(sc, cfg)
        if sc.cycles.device == 'CPU':
            sc.render.threads_mode, sc.render.threads = 'FIXED', hilos
    bake.setup_cycles = setup_cycles
    if mapa in ('mp_plaza', 'mp_calas', 'mp_jaen'):
        cristal_transparente(bake)
    if mapa in COLOR_CIELO:
        templa_cielo(bake, COLOR_CIELO[mapa])
    os.makedirs(out, exist_ok=True)
    calidad, muestras = opt('--bake', 'full'), opt('--samples')
    comun = ['--map', mapa, '--level', nivel, '--out', out] + (['--samples', muestras] if muestras else []) + (['--cpu'] if '--cpu' in argv else [])
    if '--solo-rejilla' in argv:
        import lightgrid
        sys.argv = [sys.argv[0], '--'] + comun + ([] if muestras else ['--samples', '256' if calidad == 'full' else '64'])
        return lightgrid.main()
    sys.argv = [sys.argv[0], '--'] + comun + ['--bake', calidad, '--nogrid'] + (['--only', opt('--only')] if opt('--only') else [])
    bm.main()
    if calidad != 'none' and '--nogrid' not in argv and not opt('--only'):
        import subprocess
        turno = os.path.join(ROOT, 'tools', 'blender', 'turno_gpu.py')
        cmd = [bpy.app.binary_path, '-b', '--factory-startup', '-t', str(hilos)] + (['-P', turno] if os.environ.get('BDB_GPU_TURN') else [])
        r = subprocess.run(cmd + ['-P', os.path.abspath(__file__), '--'] + comun + ['--bake', calidad, '--solo-rejilla', '--hilos', str(hilos)])
        print(f'[hornea] rejilla de luz: {"bien" if r.returncode == 0 else f"ha fallado ({r.returncode})"}')


if __name__ == '__main__':
    main()
