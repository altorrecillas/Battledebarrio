"""Coches del centro del mapa de la costa: mp_coche_01 (utilitario), mp_coche_02 (SUV compacto) y mp_coche_03 (furgoneta de reparto).

    python3 tools/blender/env/costa_vehiculos.py [--trabajo carpeta] [--salida carpeta] [--solo mp_coche_01,...] [--pasos atlas,malla,hojas,glb]

Todo sale de aquí: la carrocería es una superficie matemática (costa_veh/forma.py) recortada en paneles (paneles.py, carroceria.py), las
piezas se construyen en piezas.py y las texturas se dibujan en laminas.py (atlas común) y pintura.py (suciedad y lunas de cada coche).
El furgón de techo alto también tiene aquí su forma (modelos.furgon_alto); lo monta tools/world/miami_platja/vehiculos/furgones.py, con el camión de caja.
Las placas van lisas y sucias, sin letras: public/assets/env/props/plates.json no lleva ningún vehículo mp_*. La colisión es fija (colision.json).
No usa ningún modelo, foto ni marca de fuera. Blender solo hace geometría: no gasta gráfica.
"""
import argparse
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CASA = os.path.expanduser("~")
CORTE = os.path.join(CASA, ".local/share/battledebarrio-taller/miami/corte")
BLENDER = os.environ.get("BLENDER", os.path.join(CASA, ".local/bin/blender"))
TODOS = ["mp_coche_01", "mp_coche_02", "mp_coche_03"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default=os.path.join(CORTE, "coches"))
    ap.add_argument("--salida", default=os.path.join(CORTE, "borrador/assets/env/props"))
    ap.add_argument("--solo", default=",".join(TODOS))
    ap.add_argument("--pasos", default="atlas,malla,hojas,glb")
    ap.add_argument("--rapido", action="store_true", help="oclusión con pocos rayos, para probar")
    o = ap.parse_args()
    ids, pasos = o.solo.split(","), o.pasos.split(",")
    tex = os.path.join(o.trabajo, "tex")
    os.makedirs(tex, exist_ok=True)
    amb = dict(os.environ, OMP_NUM_THREADS="3", OPENBLAS_NUM_THREADS="3")
    nice = ["nice", "-n", "10"]

    def corre(orden):
        r = subprocess.run(nice + orden, cwd=AQUI, env=amb, capture_output=True, text=True)
        for li in (r.stdout + r.stderr).splitlines():
            if li.strip() and not any(q in li for q in ("Blender ", "nanmean", "nanmin", "RuntimeWarning")):
                print(li, flush=True)
        if r.returncode or "Traceback" in r.stderr + r.stdout:
            sys.exit(f"ha fallado: {' '.join(orden[:6])}")
    if "atlas" in pasos:
        corre([sys.executable, "-m", "costa_veh.laminas", tex])
    if "malla" in pasos:
        corre([BLENDER, "-b", "--factory-startup", "-t", "3", "-P", os.path.join(AQUI, "costa_veh/saca.py"), "--", o.trabajo, *ids] + (["--rapido"] if o.rapido else []))
    if "hojas" in pasos:
        for c in ids:
            corre([sys.executable, "-m", "costa_veh.pintura", c, os.path.join(o.trabajo, c + ".hoja.json"), tex])
    if "glb" in pasos:
        corre([sys.executable, "-m", "costa_veh.salida", o.trabajo, o.salida, *ids])
