"""Reparto del atlas común (mp_coches_*.webp, 2048 × 2048): rectángulos en píxeles (x, y, ancho, alto), con y hacia abajo."""
import numpy as np

LADO = 2048
R = dict(
    rodadura=(0, 0, 2048, 160), flanco=(0, 160, 2048, 160),
    asiento=(0, 320, 512, 512), asiento_tras=(512, 320, 384, 512), panel_puerta=(896, 320, 768, 512), llanta_a=(1664, 320, 192, 192), llanta_b=(1856, 320, 192, 192), llanta_c=(1664, 512, 192, 192), altavoz=(1856, 512, 192, 192),
    tela=(1664, 704, 128, 128), goma=(1792, 704, 128, 128), cuero=(1920, 704, 128, 128),
    salpicadero=(0, 832, 1536, 384), cuadro=(1536, 832, 512, 192), pantalla=(1536, 1024, 256, 192), disco=(1792, 1024, 192, 192),
    aro_luz=(1984, 1024, 64, 192),
    bajos=(0, 1216, 512, 512), moqueta=(512, 1216, 384, 384), techo_int=(896, 1216, 384, 384), plastico=(1280, 1216, 512, 512),
    plastico_int=(1792, 1216, 256, 512), faro_lejos=(512, 1600, 256, 128), reflector=(768, 1600, 256, 128), chapa_neg=(1024, 1600, 256, 128),
    faro_fondo=(0, 1728, 512, 320), piloto_fondo=(512, 1728, 512, 320), placa=(1024, 1728, 640, 138), rejilla=(1024, 1872, 640, 176),
    muestras=(1664, 1728, 384, 320),
)
# colores lisos con algo de grano: 6 × 5 casillas de 64 px dentro de «muestras»
MUESTRAS = ["negro", "goma_n", "plast_osc", "plast_gris", "plast_claro", "acero",
            "aluminio", "cromo", "espejo", "blanco", "rojo", "rojo_osc",
            "ambar", "blanco_led", "gris_met", "bronce", "pinza", "tierra",
            "cinturon", "laton", "vidrio_neg", "tapiz_claro", "madera", "lupa",
            "negro_brillo", "oxido", "escape", "caja_filtro", "cable", "papel"]


def uv(region, u, v, borde=2.0):
    """(u, v) de 0 a 1, con v hacia arriba, dentro de una región → UV de glTF (v hacia abajo)."""
    x, y, w, h = R[region]
    u, v = np.clip(u, 0, 1), np.clip(v, 0, 1)
    return np.stack([(x + borde + u * (w - 2 * borde)) / LADO, (y + borde + (1 - v) * (h - 2 * borde)) / LADO], -1)


def muestra(nombre, n=1):
    i = MUESTRAS.index(nombre)
    x, y, w, h = R["muestras"]
    p = [(x + (i % 6) * 64 + 32) / LADO, (y + (i // 6) * 64 + 32) / LADO]
    return np.broadcast_to(np.array(p), (n, 2)).copy()


def metros(region, a, b, dens=700.0):
    """Coordenadas en metros → UV de una región lisa (plástico, moqueta...): centradas y encogidas si no caben."""
    x, y, w, h = R[region]
    a, b = np.asarray(a, float), np.asarray(b, float)
    ra, rb = max(np.ptp(a), 1e-6), max(np.ptp(b), 1e-6)
    k = min(dens, (w - 6) / ra, (h - 6) / rb)
    # sitio dentro de la región según la posición, para que no se vea repetido
    fa, fb = (a.mean() * 7.31) % 1, (b.mean() * 5.17) % 1
    ox = x + 3 + (w - 6 - ra * k) * fa
    oy = y + 3 + (h - 6 - rb * k) * fb
    return np.stack([(ox + (a - a.min()) * k) / LADO, (oy + (b.max() - b) * k) / LADO], -1)
