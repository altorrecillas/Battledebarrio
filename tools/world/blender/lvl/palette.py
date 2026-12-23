"""Colour palettes (LINEAR rgb multipliers applied to the material albedo)."""
import random

# facade paint tints relative to the white stucco texture (avg albedo ~0.66)
FACADE = {
    'ocre':        (0.93, 0.62, 0.28),
    'ocre_dark':   (0.80, 0.50, 0.22),
    'terracota':   (0.80, 0.36, 0.20),
    'rosa':        (1.00, 0.70, 0.60),
    'salmon':      (0.98, 0.56, 0.40),
    'azul':        (0.55, 0.74, 0.88),
    'blanco':      (1.00, 0.97, 0.88),
    'crema':       (1.00, 0.88, 0.66),
    'amarillo':    (1.00, 0.78, 0.32),
    'verde':       (0.66, 0.82, 0.70),
    'beige':       (0.86, 0.76, 0.60),
}

TRIM = {   # window surrounds / cornices / bands
    'blanco': (1.05, 1.02, 0.95),
    'crema': (1.0, 0.90, 0.72),
    'piedra': (0.86, 0.78, 0.64),
    'gris': (0.78, 0.78, 0.76),
}

SHUTTER = {   # louvered wooden shutters / blinds (multipliers on a light grey louver texture)
    'verde': (0.16, 0.34, 0.20),
    'verde_claro': (0.30, 0.50, 0.32),
    'marron': (0.30, 0.17, 0.09),
    'azul': (0.16, 0.30, 0.48),
    'blanco': (0.85, 0.83, 0.78),
    'beige': (0.70, 0.60, 0.45),
    'gris': (0.45, 0.46, 0.46),
    'burdeos': (0.38, 0.09, 0.08),
}

FRAME = {   # window frames (flat 'paint' material, albedo directly)
    'blanco': (0.70, 0.69, 0.66),
    'marron': (0.12, 0.07, 0.04),
    'verde': (0.06, 0.16, 0.09),
    'aluminio': (0.45, 0.46, 0.47),
    'negro': (0.03, 0.03, 0.03),
}

AWNING_ROWS = 8   # fabric atlas: 8 horizontal colourways (see make_textures.py)


def pick(rng, d):
    k = rng.choice(sorted(d.keys()))
    return k, d[k]


def jitter(c, rng, amt=0.05):
    f = 1.0 + (rng.random() - 0.5) * 2 * amt
    return (min(1.0, c[0] * f), min(1.0, c[1] * f), min(1.0, c[2] * f))


def rgba(c, a=1.0):
    return (min(1.0, c[0]), min(1.0, c[1]), min(1.0, c[2]), a)


def rng_for(*keys):
    return random.Random('|'.join(str(k) for k in keys))
