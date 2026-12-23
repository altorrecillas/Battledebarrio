#!/usr/bin/env python3
"""Download the CC0 source assets used by the level "calle_del_sol".

    python3 -P tools/world/fetch_assets.py [--models] [--textures] [--hdri]

Sources: Poly Haven (https://polyhaven.com, CC0) through its public API
(api.polyhaven.com / dl.polyhaven.org). Everything is cached in tools/world/_cache
and never downloaded twice. An info.json per asset keeps authors / real-world size
(used for UV scale and for the credits in docs/assets/WORLD.md).
"""
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '_cache')
UA = {'User-Agent': 'bdb-level-pipeline/1.0'}

# texture id -> resolution downloaded (the runtime copies may be downscaled later)
TEXTURES = {
    # facades
    'white_stucco': '2k', 'damaged_plaster': '2k', 'sandstone_blocks_05': '2k',
    'sandstone_blocks_04': '1k', 'red_brick': '2k', 'clay_roof_tiles_02': '2k',
    'terracotta_floor_tiles': '1k',
    # ground
    'cobblestone_square': '2k', 'concrete_pavers_02': '2k', 'square_concrete_pavers': '2k',
    'asphalt_01': '2k', 'granite_tile_03': '1k', 'gravel_floor': '1k', 'park_dirt': '1k',
    'concrete_wall_008': '1k', 'concrete_floor_worn_001': '1k',
    # metal / wood / misc
    'painted_metal_shutter': '1k', 'green_metal_rust': '1k', 'rusty_metal_02': '1k',
    'corrugated_iron': '1k', 'weathered_planks': '1k', 'wooden_garage_door': '1k',
    'worn_tile_floor': '1k', 'checkered_pavement_tiles': '1k', 'rough_linen': '1k',
}
MAPS = {'Diffuse': 'diff', 'nor_gl': 'nor_gl', 'arm': 'arm'}
HDRIS = {'qwantani_late_afternoon_puresky': ['1k', '2k']}
MODELS = {
    'exterior_aircon_unit': '1k', 'concrete_road_barrier_02': '1k', 'utility_box_02': '1k',
    'street_lamp_02': '1k', 'modular_street_seating': '1k', 'plastic_monobloc_chair_01': '1k',
    'outdoor_table_chair_set_01': '1k', 'potted_plant_01': '1k', 'potted_plant_02': '1k',
    'planter_pot_clay': '1k', 'planter_box_01': '1k', 'cardboard_box_01': '1k', 'trashbag': '1k',
    'wooden_crate_01': '1k', 'plastic_crate_01': '1k', 'Barrel_01': '1k', 'cement_bag': '1k',
    'covered_car': '1k', 'island_tree_01': '1k', 'jacaranda_tree': '1k', 'wooden_ladder': '1k',
    'old_tyre': '1k',
}

_allinfo = None


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def allinfo():
    global _allinfo
    if _allinfo is None:
        _allinfo = get_json('https://api.polyhaven.com/assets?t=all')
    return _allinfo


def download(url, dst):
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + '.part'
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(tmp, 'wb') as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dst)
    print('  downloaded', os.path.relpath(dst, HERE))
    return True


def write_info(d, aid, kind, extra=None):
    meta = allinfo().get(aid, {})
    info = {'id': aid, 'type': kind, 'name': meta.get('name'), 'authors': meta.get('authors'),
            'dimensions_mm': meta.get('dimensions'), 'license': 'CC0',
            'source': f'https://polyhaven.com/a/{aid}'}
    if extra:
        info.update(extra)
    with open(os.path.join(d, 'info.json'), 'w') as f:
        json.dump(info, f, indent=1)


def fetch_textures():
    for tid, res in TEXTURES.items():
        d = os.path.join(CACHE, 'tex', tid)
        os.makedirs(d, exist_ok=True)
        files = get_json(f'https://api.polyhaven.com/files/{tid}')
        for key, short in MAPS.items():
            ent = files.get(key, {}).get(res, {}).get('jpg')
            if not ent:
                print('  (missing', key, 'for', tid, ')')
                continue
            download(ent['url'], os.path.join(d, f'{tid}_{short}_{res}.jpg'))
        write_info(d, tid, 'texture', {'res': res})


def fetch_hdris():
    for hid, resl in HDRIS.items():
        d = os.path.join(CACHE, 'hdri')
        os.makedirs(d, exist_ok=True)
        files = get_json(f'https://api.polyhaven.com/files/{hid}')
        for res in resl:
            ent = files['hdri'][res]['hdr']
            download(ent['url'], os.path.join(d, f'{hid}_{res}.hdr'))
        sub = os.path.join(d, hid)
        os.makedirs(sub, exist_ok=True)
        write_info(sub, hid, 'hdri')


def fetch_models():
    for mid, res in MODELS.items():
        d = os.path.join(CACHE, 'models', mid)
        os.makedirs(d, exist_ok=True)
        files = get_json(f'https://api.polyhaven.com/files/{mid}')
        g = files['gltf'][res]['gltf']
        download(g['url'], os.path.join(d, os.path.basename(g['url'])))
        for rel, ent in g.get('include', {}).items():
            download(ent['url'], os.path.join(d, rel))
        write_info(d, mid, 'model', {'res': res})


def main():
    args = set(sys.argv[1:])
    everything = not args
    if everything or '--textures' in args:
        fetch_textures()
    if everything or '--hdri' in args:
        fetch_hdris()
    if everything or '--models' in args:
        fetch_models()
    print('done')


if __name__ == '__main__':
    main()
