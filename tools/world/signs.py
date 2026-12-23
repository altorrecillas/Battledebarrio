"""Sign atlas layout shared by make_textures.py (draws it) and the level builder (maps UVs).

Atlas: 2048 x 2048 px, UV origin bottom-left (three.js flipY convention: v = 1 - y/2048).
All names are original / fictional ("Barrio Las Flores").
"""
ATLAS = 2048

# Fascia boards above shop fronts: (text, subtitle, style)
# style: bg colour, fg colour, font key, frame
FASCIA = [
    ('PANADERÍA LA ESPIGA', 'HORNO DE LEÑA · DESDE 1962', dict(bg='#6b2f1a', fg='#f3dcae', font='script', frame='#c9a45c')),
    ('FRUTERÍA HNOS. GIL', 'FRUTAS Y VERDURAS', dict(bg='#2f5d2a', fg='#f5f0d8', font='bold', frame='#e8d27a')),
    ('FERRETERÍA EL CLAVO', 'BRICOLAJE · LLAVES · PINTURA', dict(bg='#1f3c66', fg='#ffffff', font='narrow', frame='#d0d0d0')),
    ('CERVECERÍA LA PARRA', 'TAPAS · RACIONES · TERRAZA', dict(bg='#14140f', fg='#e9c46a', font='serif', frame='#8a6a2a')),
    ('FARMACIA', 'LDO. A. SERRANO', dict(bg='#0f6b3a', fg='#ffffff', font='narrow', frame='#0b4a28')),
    ('PELUQUERÍA RIZOS', 'SEÑORAS Y CABALLEROS', dict(bg='#f1e3d3', fg='#7a2b4a', font='script', frame='#7a2b4a')),
    ('ULTRAMARINOS PACO', 'VINOS · CONSERVAS · EMBUTIDOS', dict(bg='#e9d9b0', fg='#5a1e12', font='serif', frame='#5a1e12')),
    ('TABACOS Nº 7', 'EXPENDEDURÍA · SELLOS · RECARGAS', dict(bg='#5b3a1c', fg='#f2c230', font='narrow', frame='#f2c230')),
    ('LOCUTORIO LAS FLORES', 'ENVÍOS · INTERNET · TELÉFONO', dict(bg='#f2c14e', fg='#1d1d1d', font='bold', frame='#1d1d1d')),
    ('ZAPATERÍA MARÍN', 'CALZADO Y REPARACIÓN', dict(bg='#2b2b2b', fg='#e0c08a', font='serif', frame='#e0c08a')),
    ('MERCERÍA LA AGUJA', 'LANAS · BOTONES · ARREGLOS', dict(bg='#a7c4c2', fg='#3a2a4a', font='script', frame='#3a2a4a')),
    ('KEBAB EL SULTÁN', 'PIZZAS · DÜRÜM · PARA LLEVAR', dict(bg='#b5121b', fg='#ffe08a', font='bold', frame='#ffe08a')),
    ('BAZAR LA ESTRELLA', 'TODO PARA EL HOGAR', dict(bg='#d9381e', fg='#ffffff', font='bold', frame='#ffd23f')),
    ('CHURRERÍA LA ROSI', 'CHOCOLATE CON CHURROS', dict(bg='#f7e7c6', fg='#8a3b12', font='script', frame='#8a3b12')),
    ('LIBRERÍA PAPELES', 'PRENSA · LIBROS · PAPELERÍA', dict(bg='#283845', fg='#f2efe6', font='serif', frame='#c7b07a')),
    ('TALLER MECÁNICO', 'NEUMÁTICOS · CHAPA Y PINTURA', dict(bg='#d8d8d0', fg='#c0151b', font='narrow', frame='#c0151b')),
    ('SE ALQUILA', 'LOCAL COMERCIAL · 600 000 000', dict(bg='#fff36b', fg='#d0101a', font='bold', frame='#d0101a')),
    ('MERCADO DE LAS FLORES', 'ABASTOS · PESCADERÍA · CARNICERÍA', dict(bg='#173b2c', fg='#f0d58a', font='serif', frame='#c9a45c')),
    ('CONSTRUCCIONES RUIZ', 'REHABILITACIÓN DE FACHADAS', dict(bg='#f2b705', fg='#1a1a1a', font='narrow', frame='#1a1a1a')),
    ('BAR EL RINCÓN', 'DESAYUNOS · MENÚ DEL DÍA', dict(bg='#7a1f1f', fg='#f6e7c8', font='serif', frame='#e6c27a')),
]
FASCIA_W, FASCIA_H = 1024, 160
FASCIA_COLS = 2


def fascia_rect(i):
    col = i % FASCIA_COLS
    row = i // FASCIA_COLS
    x0 = col * FASCIA_W
    y0 = row * FASCIA_H
    return x0, y0, x0 + FASCIA_W, y0 + FASCIA_H


# Blade (projecting) signs, square 256 px: (kind, text)
BLADE = [
    ('cross', 'FARMACIA'), ('text', 'BAR'), ('text', 'PAN'), ('tabaco', 'TABACOS'),
    ('text', 'HOSTAL'), ('text', 'KEBAB'), ('text', 'LOTERÍA'), ('text', 'CAFÉ'),
]
BLADE_SIZE = 256
BLADE_Y0 = 10 * FASCIA_H  # 1600


def blade_rect(i):
    x0 = i * BLADE_SIZE
    return x0, BLADE_Y0, x0 + BLADE_SIZE, BLADE_Y0 + BLADE_SIZE


# Street name plaques (ceramic tiles), 256 x 128
PLAQUES = ['CALLE DEL SOL', 'PLAZA MAYOR', 'AVDA. DE LOS ALMENDROS', 'CALLEJÓN DE LAS ÁNIMAS',
           'CALLE DEL POZO', 'PASAJE DEL ARCO', 'PLAZA DEL MERCADO', 'CALLE DE LA OBRA']
PLAQUE_W, PLAQUE_H = 256, 128
PLAQUE_Y0 = BLADE_Y0 + BLADE_SIZE  # 1856


def plaque_rect(i):
    x0 = i * PLAQUE_W
    return x0, PLAQUE_Y0, x0 + PLAQUE_W, PLAQUE_Y0 + PLAQUE_H


# Misc strip (64 px): metro logo, parking, house numbers
MISC_Y0 = PLAQUE_Y0 + PLAQUE_H  # 1984
MISC = ['metro', 'parking', 'num1', 'num2', 'num3', 'num4', 'num5', 'num6',
        'num7', 'num8', 'num9', 'num10', 'num11', 'num12', 'num13', 'num14',
        'num15', 'num16', 'num17', 'num18', 'num19', 'num20', 'num21', 'num22',
        'num23', 'num24', 'num25', 'num26', 'num27', 'num28', 'num29', 'num30']
MISC_W, MISC_H = 64, 64


def misc_rect(i):
    x0 = i * MISC_W
    return x0, MISC_Y0, x0 + MISC_W, MISC_Y0 + MISC_H


def rect_uv(rect, inset=2):
    """pixel rect -> (u0, v0, u1, v1) with a small inset (bottom-left origin)."""
    x0, y0, x1, y1 = rect
    s = float(ATLAS)
    return ((x0 + inset) / s, 1.0 - (y1 - inset) / s, (x1 - inset) / s, 1.0 - (y0 + inset) / s)
