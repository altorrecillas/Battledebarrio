#!/usr/bin/env bash
# Descarga las fuentes CC0 de los personajes a tools/characters/_cache/ (no se versionan).
#  - Mesh2Motion (CC0 1.0): esqueleto/modelo humano + animaciones (rifle, pistola, locomoción, muertes...)
#    https://github.com/Mesh2Motion/mesh2motion-app  (static/assets/human/, LICENSE-CC0.MD)
#  - Quaternius "Universal Base Characters" [Standard] (CC0 1.0 cuando se descargó; ver docs/assets/CHARACTERS.md):
#    descarga manual desde https://quaternius.com/packs/universalbasecharacters.html → guardar como
#    tools/characters/_cache/ubc_standard.zip y extraer en tools/characters/_cache/ubc/
set -euo pipefail
cd "$(dirname "$0")/_cache"
mkdir -p m2m
RAW=https://raw.githubusercontent.com/Mesh2Motion/mesh2motion-app/main/static/assets/human
curl -fsSL -o m2m/LICENSE-CC0.MD https://raw.githubusercontent.com/Mesh2Motion/mesh2motion-app/main/LICENSE-CC0.MD || true
curl -fsSL -o m2m/skeleton.glb "$RAW/skeleton.glb"
curl -fsSL -o m2m/model.glb "$RAW/model.glb"
for a in rifle-idle rifle-walk rifle-run rifle-fire rifle-reload strafe-left strafe-right walk-backwards walk \
         death-a death-b death-c death-d grenade-throw pistol-idle pistol-walk pistol-fire pistol-reload \
         crouch-idle crouch-walk sprint jog jump-start jump-air jump-land hit-chest hit-head hit-knockback \
         turn-left-90 turn-right-90; do
  curl -fsSL -o "m2m/$a.glb" "$RAW/animations/$a.glb"
done
if [ ! -d ubc ]; then
  if [ -f ubc_standard.zip ]; then mkdir -p ubc && (cd ubc && unzip -q ../ubc_standard.zip); else
    echo "Falta ubc_standard.zip (descarga manual, ver cabecera)"; fi
fi
echo "ok"

# ---------------------------------------------------------------------------------------------------------------
# Soldado realista (build_human.py): MakeHuman (CC0) — solo DATOS, nunca código
#  - mpfb2 (makehumancommunity/mpfb2, LICENSE.ASSETS.md = CC0): base.obj (hm08), grupos de vértices, configuración,
#    espejo, esqueleto y pesos «game_engine» y «default»
#  - targets de makehuman (makehumancommunity/makehuman, LICENSE.ASSETS.md = CC0): data/targets/**.target
#  - assets del sistema CC0: pieles, ojos, cejas, pestañas, pelo, dientes (makehuman_system_assets_cc0.zip)
# Cada descarga va a su propio directorio; los JSON del listado se leen con python3 -I.
mkdir -p mpfb2_data mh_targets mh_sysassets
GH=https://raw.githubusercontent.com/makehumancommunity
for f in LICENSE.md LICENSE.ASSETS.md; do
  curl -fsSL -o "mpfb2_data/$f" "$GH/mpfb2/master/$f"
  curl -fsSL -o "mh_targets/$f" "$GH/makehuman/master/$f"
done
curl -fsSL -o mpfb2_tree.json https://api.github.com/repos/makehumancommunity/mpfb2/git/trees/master?recursive=1
python3 -I -c 'import json,sys
want={"base.obj","basemesh_vertex_groups.json","hm08_config.json","hm08.mirror","rig.game_engine.json",
      "weights.game_engine.json","rig.default.json","weights.default.json"}
seen=set()
for t in json.load(open(sys.argv[1]))["tree"]:
    n=t["path"].rsplit("/",1)[-1]
    if t["type"]=="blob" and n in want and n not in seen and "/rigs/standard/" in t["path"] or (n in ("base.obj","basemesh_vertex_groups.json","hm08_config.json","hm08.mirror") and "/3dobjs/" in t["path"] and n not in seen):
        seen.add(n); print(t["path"])' mpfb2_tree.json | while read -r p; do
  curl -fsSL -o "mpfb2_data/$(basename "$p")" "$GH/mpfb2/master/$p"
done
curl -fsSL -o mh_tree.json https://api.github.com/repos/makehumancommunity/makehuman/git/trees/master?recursive=1
python3 -I -c 'import json,sys
for t in json.load(open(sys.argv[1]))["tree"]:
    p=t["path"]
    if t["type"]=="blob" and p.startswith("makehuman/data/targets/") and p.endswith(".target"): print(p)' mh_tree.json |
while read -r p; do
  d="mh_targets/$(dirname "${p#makehuman/data/targets/}")"; mkdir -p "$d"
  curl -fsSL -o "$d/$(basename "$p")" "$GH/makehuman/master/$p"
done
curl -fsSL -o mh_sysassets/makehuman_system_assets_cc0.zip \
  https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip
mkdir -p mh_sysassets/x && (cd mh_sysassets/x && unzip -q -o ../makehuman_system_assets_cc0.zip)
