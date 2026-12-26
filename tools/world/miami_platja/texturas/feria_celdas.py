"""Atlas pintado de la feria de la plaza (material mp_feria): reparto y medidas. Lo dibuja feria_dibujo.py; lo usan pz_feria.py y pz_juego.py.
Opaco, a dos caras; COLOR_0.rgb tiñe y COLOR_0.a = cuánto se enciende (0 en el género; el alfa de la imagen dice qué parte del letrero brilla).
Todo inventado: nombres de cosas, no de marcas. Si cambia una celda hay que volver a dibujar y a compilar: el reparto se mueve entero."""
from signs_mp import Atlas

LLETRES = {                                             # letrero: (texto, fondo, letra, sombra)
    'dolcos': ('LLAMINADURES', '#7d2438', '#ffe9b8', '#3d0d18'), 'joguines': ('JOGUINES', '#1d5a73', '#ffd65a', '#0c2b38'), 'tombola': ('TÓMBOLA', '#8c1f1c', '#ffe08a', '#3f0b0a'),
    'tir': ('TIR AL BLANC', '#20303f', '#f3ead6', '#a8322a'), 'xurros': ('XURRERIA', '#d9a83a', '#7a1f16', '#fff0c4'), 'anecs': ('PESCA D’ÀNECS', '#2f7f86', '#fff3cf', '#153f45'),
    'llaunes': ('TOMBA LLAUNES', '#38623f', '#ffe39a', '#16301c'), 'begudes': ('BEGUDES FRESQUES', '#1f4c7a', '#ffffff', '#0d2440'), 'gofres': ('CREPS I GOFRES', '#efe2c4', '#8a2f22', '#d8a94a'),
    'entrepans': ('ENTREPANS CALENTS', '#8f3f1d', '#ffeccb', '#431a0a'), 'globus': ('PUNXA GLOBUS', '#70406b', '#ffe49b', '#331930'), 'bijuteria': ('BIJUTERIA', '#34464e', '#f1dcae', '#141d21')}

FERIA = Atlas('mp_feria', 2048, 1024, {
    **{'l_' + k: (588, 98, 3.60) for k in LLETRES},                             # letreros de puesto
    'plafo_0': (250, 125, 1.50), 'plafo_1': (250, 125, 1.50), 'plafo_2': (250, 125, 1.50), 'plafo_3': (250, 125, 1.50),      # mostradores pintados
    'g_dolcos': (300, 150, 1.20), 'g_bosses': (300, 150, 1.20), 'g_peluix': (380, 220, 1.60), 'g_joguines': (380, 220, 1.60), 'g_premis': (380, 220, 1.60),
    'g_globus': (250, 188, 1.60), 'g_anecs': (190, 95, .80), 'g_bijuteria': (250, 150, 1.0), 'g_xurros': (190, 114, .60), 'g_gofres': (190, 114, .60), 'g_entrepans': (190, 114, .60),
    'diana': (150, 150, .50), 'llauna': (120, 60, .30), 'cartes': (128, 180, .50), 'carta_b': (128, 180, .50),
    'preu_0': (110, 80, .33), 'preu_1': (110, 80, .33), 'preu_2': (110, 80, .33), 'preu_3': (110, 80, .33),
    'mural_a': (420, 175, 3.6), 'mural_b': (420, 175, 3.6), 'mural_c': (420, 175, 3.6), 'cabina': (128, 96, 1.0), 'sol': (190, 190, 1.5), 'taquilla': (250, 60, 1.25),
})
