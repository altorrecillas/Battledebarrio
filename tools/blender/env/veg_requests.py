"""Regenera la §9 de docs/requests/world.md (flora de Albanchez) con las cajas y triángulos reales del manifiesto.

Uso:  python3 -I tools/blender/env/veg_requests.py
Solo toca la sección «## 9. Flora de Albanchez …» (la crea al final si no existe). Los ids que aún no estén en
public/assets/env/props/props_manifest.json salen como «(en preparación)».
"""
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MANIFEST = os.path.join(ROOT, "public", "assets", "env", "props", "props_manifest.json")
DOC = os.path.join(ROOT, "docs", "requests", "world.md")

# id, uso, pivote, colisor (texto)
ROWS = [
    ("mulberry_tree_01", "morera de sombra junto a la Fuente de los Caños (copa ancha y baja, ramas colgantes "
     "sobre el pilar)", "base del tronco en el suelo", "tronco"),
    ("plaza_tree_01", "árbol de plaza podado en bola, en hilera (Plaza de España); tronco limpio ~2 m",
     "base del tronco en el suelo (sin alcorque: va en vuestro arriate)", "tronco"),
    ("plaza_tree_02", "la misma hilera, ejemplar más joven / copa más pequeña (alternadlo con el 01)", "igual",
     "tronco"),
    ("almond_tree_01", "almendro (bancales, huertos, bordes de camino)", "base del tronco en el suelo", "tronco"),
    ("almond_tree_02", "almendro pequeño inclinado (ladera)", "igual", "tronco"),
    ("olive_tree_01", "olivo viejo de doble tronco (bancal, era, plaza)", "igual", "troncos"),
    ("olive_tree_02", "olivo mediano", "igual", "tronco"),
    ("fig_tree_01", "higuera baja y ancha (corral, huerto, junto a una pared)", "igual", "troncos"),
    ("prickly_pear_01", "chumbera (linde de bancal, junto a tapias, ramblas)", "centro de la mata en el suelo",
     "casco"),
    ("prickly_pear_02", "chumbera pequeña", "igual", "casco"),
    ("agave_01", "pita (taludes, bordes de camino, ramblas, jardincillos)", "centro de la roseta en el suelo",
     "casco"),
    ("agave_02", "pita con quiote seco de 5,2 m", "igual", "casco"),
    ("esparto_01", "mata de esparto (laderas, cunetas, eras abandonadas)", "centro en el suelo", "—"),
    ("dry_shrub_01", "matorral de romero (laderas, solares)", "centro en el suelo", "—"),
    ("dry_shrub_02", "almohadilla de tomillo / albaida", "centro en el suelo", "—"),
    ("bougainvillea_wall_01", "buganvilla en abanico sobre fachada encalada (4 tallos retorcidos desde el pie del muro, "
     "pegada a la pared, ramas colgando por arriba, claros)", "pie de los tallos en la cara de la pared", "—"),
    ("bougainvillea_wall_02", "buganvilla más pequeña y abierta (alternadla con la 01)", "igual", "—"),
    ("grapevine_wall_01", "parra en abanico sobre fachada o junto a una puerta (2 troncos retorcidos, racimos)",
     "pie de los troncos en la cara de la pared", "—"),
    ("grapevine_wall_02", "parra en cordón (en T): un tronco hasta ~1,9 m y dos brazos horizontales pegados a la "
     "fachada; típica sobre una puerta o una ventana baja", "pie del tronco en la cara de la pared", "—"),
    ("grapevine_pergola_01", "emparrado sobre alambres en patios y puertas: 2 postes de acero, alambres a 2,45 m, "
     "sale 3 m de la pared; sombra moteada debajo", "pie del tronco en la cara de la pared (el emparrado va hacia +Z)",
     "—"),
    ("pot_geraniums_wall_01", "maceta azul con geranios colgada en la pared (aro de hierro)",
     "anclaje de la barra en la pared", "—"),
    ("pot_gitanilla_wall_01", "maceta de barro con gitanillas colgada en la pared", "anclaje de la barra en la "
     "pared", "—"),
    ("pot_basil_01", "maceta de barro con albahaca en bola (umbral de la puerta, poyete, alféizar; junto a los "
     "geranios)", "base de la maceta", "—"),
    ("pine_tree_01", "pino carrasco adulto: tronco inclinado, copa ancha por pisos con huecos (entrada del pueblo "
     "junto a la carretera, taludes, laderas; fotos 013 y 004 del lote 2)", "base del tronco en el suelo", "tronco"),
    ("pine_tree_02", "pino carrasco más joven (laderas, bordes de la carretera, en grupo con el 01)", "igual",
     "tronco"),
    # segunda tanda (props/garden.py): jardín de la iglesia, rincones de macetas, hierba de rincón
    ("palm_pot_01", "palmera pequeña (de dátil enana) en maceta grande de barro: jardín de la iglesia, patios, "
     "esquinas con macetas", "base de la maceta", "maceta (caja)"),
    ("canna_01", "caña de Indias con flor roja, mata en tierra: arriates del jardín de la iglesia, junto a la "
     "barandilla", "centro de la mata sobre la tierra", "—"),
    ("aspidistra_pot_01", "aspidistra de hoja ancha en maceta: rincones de sombra, puertas, jardín", "base de la "
     "maceta", "—"),
    ("agave_pot_01", "pita de borde amarillo en maceta de barro (jardín, umbrales, rincones)", "base de la maceta",
     "maceta (caja)"),
    ("reja_ivy_01", "reja volada de ventana (1,04 × 1,34 m, vuelo 0,13 m) con hiedra que sube desde una maceta de su "
     "bandeja, más una maceta de crasa; para un hueco de ~0,9 × 1,2 m sin reja propia", "centro del borde inferior "
     "de la reja sobre la cara de la pared, a la altura del alféizar", "caja"),
    ("pot_cluster_01", "rincón denso de 10 macetas (1,5 × 0,8 m): aspidistra, palmerita, tres de geranios, crasas, "
     "una pita pequeña; contra una pared o en una esquina", "centro del borde trasero en el suelo, contra la pared",
     "caja 1,5 × 0,8 × 0,34"),
    ("pot_cluster_02", "rincón denso de 10 macetas (1,5 × 0,8 m): caña de Indias, aspidistra, gitanillas sobre una "
     "maceta volcada, pita, crasas (alternadlo con el 01)", "igual", "caja 1,5 × 0,8 × 0,34"),
    ("grass_tuft_01", "mata de hierba verde pequeña: pie de muro con humedad, bordes de escalón, alcorques",
     "centro en el suelo", "—"),
    ("grass_tuft_02", "mata de hierba seca con espigas: pie de muro soleado, bordes de calle, eras", "centro en el "
     "suelo", "—"),
    ("grass_joint_01", "hilera de hierba corta de junta (0,4 m, eje largo X): juntas de adoquín, arranque de muro, "
     "borde de escalón", "centro en el suelo", "—"),
    ("weed_tuft_01", "jaramago (hierba de flor amarilla) de grieta, pie de muro y solar", "centro en el suelo", "—"),
]

HEAD = """## 9. Flora de Albanchez (agente de VEGETACIÓN → agente del MUNDO) — {date}
Flora del segundo mapa (`albanchez`, Sierra de los Filabres: secano de montaña), mismo pipeline que los naranjos
(`tools/blender/env/props/dryland.py`). **Datos reales del manifiesto** (se regenera con
`python3 -I tools/blender/env/veg_requests.py`). Caja = LOD0 en glTF x·y·z (m: ancho × alto × fondo). Los de pared:
**la pared es el plano local z = 0 y la planta crece hacia +Z** (pivote sobre la cara de la fachada, `yaw` de su
normal).

| id | uso | caja x·y·z (m) | tris LOD0 / LOD1 | colisor | pivote |
|---|---|---|---|---|---|
"""

NOTES = """
Notas:
* Ya existentes y válidos para Albanchez: `pot_geraniums_01` (alféizar / balcón), `pot_gitanilla_01` (barandilla)
  y `shrub_pot_045` (maceta de patio).
* Ciprés: no sale en ninguna de las fotos de referencia (sí pinos carrascos en la entrada y en las lomas), así que no
  se ha hecho. Los pinos van con LOD a 44 m (01) y 40 m (02): son los que más se ven de lejos.
* Árboles sin alcorque (tierra, bancal o arriate): `COL` = tronco(s). Variad `yaw` y `scale` 0,85–1,15; olivo y
  almendro admiten inclinarse ±5° en ladera (el pivote es la base del tronco). En la hilera de la plaza alternad
  `plaza_tree_01`/`_02` y el `yaw`, con `scale` 0,92–1,08 para que no se lean clonados.
* Chumbera y pita llevan un casco de colisión grueso (son obstáculos); esparto, matorral, trepadoras y macetas,
  ninguno. La chumbera es rígida (sin viento); el quiote de la pita oscila.
* Coste: cada LOD de cada id es 1 draw por pase (instanciado), da igual cuántas copias. Lo caro es el alfa muy cerca
  de cámara: matas de esparto y romero en grupos sueltos, no en alfombra.
* Lightmap: hojas y brácteas con su alfa (como los naranjos). Revisión en el juego:
  `?vegrow=x,z,y,x|z,regex,yaw` (filas separadas por `;`, ver `src/world/props.js`).
"""


def fmt(v):
    return ("%.2f" % v).replace(".", ",")


def thousands(n):
    return f"{int(n):,}".replace(",", " ")


def main():
    import datetime
    man = json.load(open(MANIFEST))["props"]
    lines = [HEAD.format(date=datetime.date.today().isoformat())]
    missing = []
    for pid, use, piv, col in ROWS:
        e = man.get(pid)
        if not e:
            missing.append(pid)
            lines.append(f"| `{pid}` | {use} | (en preparación) | — | {col} | {piv} |\n")
            continue
        size = "×".join(fmt(v) for v in e["size"])
        tris = f"{thousands(e['tris'])} / {thousands(e.get('lod1Tris') or 0)}"
        col_txt = col if e.get("collider") else "—"
        lines.append(f"| `{pid}` | {use} | {size} | {tris} | {col_txt} | {piv} |\n")
    sec = "".join(lines) + NOTES
    s = open(DOC).read()
    m = re.search(r"## 9\. Flora de Albanchez.*?(?=\n## |\Z)", s, re.S)
    s = (s[:m.start()] + sec.rstrip("\n") + "\n" + s[m.end():]) if m else (s.rstrip("\n") + "\n\n" + sec)
    open(DOC, "w").write(s)
    print("world.md §9 actualizada;", "pendientes:", missing or "ninguno")


if __name__ == "__main__":
    main()
