"""Atlas impresos de los mapas de la costa: reparto, medidas y materiales. Los dibuja tools/world/signs_mp_dibujo.py.

  mp_rotulos  letreros, pantallas, carteles rígidos y placas. Opaco y a dos caras. El ALFA del color es la máscara de EMISIÓN (no es
              transparencia): lo que luce de noche. COLOR_0.rgb tiñe, COLOR_0.a es la fuerza de la luz (0 = apagado).
  mp_calcas   carteles de papel, pegatinas, vinilos, pintadas, chorretones, humedad, óxido, suelo sucio. El alfa es la cobertura.
  mp_bazar    género impreso (toallas, postales, cartelas, etiquetas, bolsas). Opaco, a dos caras; COLOR_0.a = rugosidad.

Todo inventado: ni marcas, ni comercios, ni teléfonos, ni personas. Catalán y castellano, como en el pueblo.

  A = signs_mp.ROTULOS (o CALCAS, BAZAR)
  A.uv('banc')                    (u0, v0, u1, v1), con v desde abajo;  A.uv('banc', a, b, c, d) = la parte a..c a lo ancho y b..d a lo alto
  A.medida('banc')                (ancho, alto) en metros: a ese tamaño la letra sale a escala
Si añades o cambias una celda hay que volver a dibujar (signs_mp_dibujo.py) Y a compilar el nivel: el reparto se mueve entero.
"""


class Atlas:
    """El reparto se calcula aquí y es siempre el mismo para la misma tabla. Celdas: nombre → (ancho px, alto px, ancho m)."""

    def __init__(self, material, W, H, celdas, hueco=4):
        self.material, self.W, self.H, self.celdas, self.hueco = material, W, H, celdas, hueco
        ordenes = (lambda k: (-max(k[1][:2]), -min(k[1][:2]), k[0]), lambda k: (-k[1][0] * k[1][1], k[0]), lambda k: (-k[1][0], -k[1][1], k[0]),
                   lambda k: (-k[1][1], -k[1][0], k[0]), lambda k: (-k[1][0] - k[1][1], k[0]))
        casos = [(o, c) for o in ordenes for c in (0, 1, 2)]
        self.rect = next(filter(None, (self._reparte(sorted(celdas.items(), key=o), c) for o, c in casos)), None)
        if self.rect is None:
            raise ValueError(f'{material}: no cabe (ocupa {sum((w + hueco) * (h + hueco) for w, h, _ in celdas.values()) / (W * H):.0%} del atlas)')

    def _reparte(self, lista, criterio):
        """Rectángulos libres máximos: cada celda va al hueco que mejor le ajusta. None si no caben todas."""
        q, rect = self.hueco, {}
        libres = [(q, q, self.W - q, self.H - q)]          # x0, y0, x1, y1
        for n, (w, h, _) in lista:
            w, h = w + q, h + q
            C = [(((min(x1 - x0 - w, y1 - y0 - h), max(x1 - x0 - w, y1 - y0 - h)), (y0 + h, x0), ((x1 - x0) * (y1 - y0) - w * h, x0))[criterio], x0, y0)
                 for x0, y0, x1, y1 in libres if x1 - x0 >= w and y1 - y0 >= h]
            if not C:
                return None
            _, x, y = min(C)
            rect[n] = (x, y, w - q, h - q)
            L = []
            for (x0, y0, x1, y1) in libres:
                if x >= x1 or x + w <= x0 or y >= y1 or y + h <= y0:
                    L.append((x0, y0, x1, y1))
                    continue
                L += [r for r in ((x0, y0, x, y1), (x + w, y0, x1, y1), (x0, y0, x1, y), (x0, y + h, x1, y1)) if r[2] - r[0] > q and r[3] - r[1] > q]
            libres = [r for i, r in enumerate(L) if not any(i != j and s[0] <= r[0] and s[1] <= r[1] and s[2] >= r[2] and s[3] >= r[3] and (s != r or j < i) for j, s in enumerate(L))]
        return rect

    def medida(self, n):
        w, h, m = self.celdas[n]
        return m, m * h / w

    def uv(self, n, a=0.0, b=0.0, c=1.0, d=1.0):
        x, y, w, h = self.rect[n]
        m = 0.75
        u = lambda t: (x + m + (w - 2 * m) * t) / self.W  # noqa: E731
        v = lambda t: 1.0 - (y + h - m - (h - 2 * m) * t) / self.H  # noqa: E731
        return u(a), v(b), u(c), v(d)


ROTULOS = Atlas('mp_rotulos', 2048, 2560, {
    # letreros de fachada
    'medusa': (1800, 224, 5.10), 'medusa_b': (1800, 224, 5.10), 'gavina': (1560, 190, 4.60), 'banc': (1360, 176, 4.20), 'hora_sub': (640, 60, 1.60),
    'banc_liso': (176, 176, 0.543), 'llum_groga': (176, 224, 0.499), 'caixer': (400, 116, 0.95), 'medusa_canto': (400, 400, 0.85),
    # aparatos y pantallas
    'caixer_frontal': (384, 620, 0.74), 'pantalla_a': (236, 140, 0.52), 'pantalla_b': (236, 140, 0.52), 'nevera_capcal': (360, 104, 0.62),
    'congelador': (640, 312, 1.24), 'interfon': (104, 224, 0.13), 'bustia': (432, 312, 0.90), 'sortida': (232, 116, 0.32), 'obert_led': (320, 140, 0.56),
    # carteles rígidos
    'gelats': (400, 572, 0.60), 'menu': (400, 572, 0.60), 'pissarra': (360, 504, 0.55), 'directori': (270, 360, 0.42), 'lloguer': (400, 282, 0.70),
    'traspas': (400, 282, 0.70), 'platja_avis': (270, 360, 0.42), 'orari': (200, 270, 0.28), 'tancat': (230, 150, 0.28), 'obert': (230, 150, 0.28),
    'empenyeu': (176, 60, 0.16), 'estireu': (176, 60, 0.16), 'camera': (150, 150, 0.17), 'extintor': (130, 130, 0.17), 'risc': (110, 100, 0.12),
    'oferta_0': (200, 144, 0.30), 'oferta_1': (200, 144, 0.30), 'oferta_2': (200, 144, 0.30), 'oferta_3': (200, 144, 0.30), 'oferta_4': (200, 144, 0.30), 'oferta_5': (200, 144, 0.30),
    'cartell_oficina_a': (260, 360, 0.60), 'cartell_oficina_b': (260, 360, 0.60), 'calendari': (180, 250, 0.32), 'mapa_costa': (360, 257, 1.05),
    'xapa': (128, 128, 0.40), 'galva': (128, 128, 0.40),
    # franjas de las tiendas de enfrente: se ven a más de 15 m
    'f_forn': (600, 88, 3.20), 'f_ones': (600, 88, 3.20), 'f_sindria': (600, 88, 3.20), 'f_roda': (600, 88, 3.20), 'f_farmacia': (600, 88, 3.20), 'f_salobre': (600, 88, 3.20),
})

CALCAS = Atlas('mp_calcas', 2048, 2560, {
    # papel
    'revetlla': (372, 528, 0.50), 'revetlla_rota': (372, 528, 0.50), 'havaneres': (300, 424, 0.42), 'correfoc': (300, 424, 0.42), 'restes': (420, 300, 0.60),
    'full_a': (150, 212, 0.21), 'full_b': (150, 212, 0.21), 'adhesius': (300, 200, 0.42),
    # vinilos y pintadas
    'vinil_horari': (260, 330, 0.36), 'vinil_rebaixes': (640, 180, 1.50), 'vinil_salabror': (400, 110, 0.80), 'pintada_a': (560, 260, 1.60), 'pintada_b': (420, 240, 1.00),
    # agua, sol y óxido
    'xorro_a': (1016, 300, 3.40), 'xorro_b': (1016, 300, 3.40), 'xorro_baixant': (150, 420, 0.42), 'xorro_ampit': (440, 260, 1.20), 'ovell_a': (190, 280, 0.32),
    'ovell_b': (100, 190, 0.17), 'ovell_linia': (640, 120, 1.40), 'humitat': (900, 260, 1.90), 'esquitx': (900, 130, 1.90), 'aire_negre': (240, 300, 0.70),
    'esquerda_a': (560, 160, 1.20), 'escrostonat': (260, 240, 0.50), 'fregat': (420, 130, 0.90), 'vidre_brut': (420, 300, 1.00),
    # suelo
    'greix_a': (260, 260, 0.60), 'greix_b': (220, 180, 0.50), 'xiclets': (320, 320, 0.80), 'burilles': (260, 260, 0.50), 'gelat_caigut': (150, 150, 0.26),
    'pinassa': (560, 200, 1.20), 'cinta_groga': (520, 40, 1.30), 'opac': (24, 24, 0.10),
    # restos sueltos de la calle (los reparte lvl_costa/suciedad.py)
    'fulles': (560, 420, 1.35), 'agulles': (560, 420, 1.35), 'confeti': (500, 376, 1.20), 'papers': (420, 420, 1.00), 'taca': (320, 320, 1.70), 'regalim': (200, 420, 0.70),
    'rodada': (640, 84, 2.20),
})

BAZAR = Atlas('mp_bazar', 2048, 2048, {
    'tovallola_0': (332, 672, 0.75), 'tovallola_1': (332, 672, 0.75), 'tovallola_2': (332, 672, 0.75), 'tovallola_3': (332, 672, 0.75),
    'tovallola_4': (332, 672, 0.75), 'tovallola_5': (332, 672, 0.75),
    'postals': (600, 428, 0.60), 'imants': (340, 442, 0.42), 'ulleres': (340, 442, 0.42), 'polseres': (260, 360, 0.30),
    'surf_0': (208, 416, 0.50), 'surf_1': (208, 416, 0.50), 'surf_2': (208, 416, 0.50),
    'cartela_0': (150, 200, 0.17), 'cartela_1': (150, 200, 0.17), 'cartela_2': (150, 200, 0.17), 'cartela_3': (150, 200, 0.17), 'cartela_4': (150, 200, 0.17), 'cartela_5': (150, 200, 0.17),
    'capsa_0': (230, 230, 0.32), 'capsa_1': (230, 230, 0.32), 'capsa_2': (230, 230, 0.32), 'capsa_3': (230, 230, 0.32),
    'samarreta_0': (200, 200, 0.28), 'samarreta_1': (200, 200, 0.28), 'samarreta_2': (200, 200, 0.28), 'samarreta_3': (200, 200, 0.28),
    'revistes': (560, 187, 0.84), 'llaunes': (512, 128, 0.84), 'ampolles': (512, 96, 1.00), 'cremes': (384, 128, 0.42), 'gelats_paper': (420, 132, 0.66), 'bosses': (560, 186, 1.00),
    'palla': (256, 256, 0.24), 'vimet': (256, 256, 0.32), 'pareo_0': (256, 256, 0.60), 'pareo_1': (256, 256, 0.60), 'pareo_2': (256, 256, 0.60),
    'preus': (256, 128, 0.32), 'carto': (240, 176, 0.45), 'blanc': (32, 32, 0.10),
})

MATERIALS = {
    'mp_rotulos': dict(tile=1.0, surface='metal', tint=True, rough=1.0, normal=1.0, like='signs', emite=True),
    'mp_calcas': dict(tile=1.0, surface='concrete', tint=True, rough=1.0, normal=1.0, like='decals'),
    'mp_bazar': dict(tile=1.0, surface='fabric', tint=True, rough=1.0, normal=1.0, like='estancias'),
}

if __name__ == '__main__':
    for a in (ROTULOS, CALCAS, BAZAR):
        s = sum(w * h for w, h, _ in a.celdas.values())
        print(f'{a.material}: {a.W} × {a.H}, {100 * s / (a.W * a.H):.0f} % ocupado; '
              f'px/m de {min(w / m for w, _, m in a.celdas.values()):.0f} a {max(w / m for w, _, m in a.celdas.values()):.0f}')
