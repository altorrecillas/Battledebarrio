"""Especificación de los agarres (dato de entrada de lab.py): palma, normal, codo, hombro y contacto de cada dedo, por arma
y gesto. «arma» = mano izquierda, «arma:R» = derecha. El resultado resuelto está en _build/arms/hi/poses.json."""
"""HALCÓN y TRUENO (misma receta que el TORO, T7)."""
# HALCÓN: guardamanos de 4,8 × 8 cm (z .038 a .118); la mano vieja estaba 9 cm más adelante de lo que da el brazo
H1 = {'caja': (0, .32, .035), 'palma': (.006, .315, .032), 'normal': (.20, .10, .97), 'dir': (.53, .845, -.08),
      'hombro': (-.307, -.31, .023), 'codo': (-.17, .01, -.16),
      'pulgar_dir': (0, .98, .18), 'pulgar_dir_sigma': 9., 'pulgar_en': (-.024, .380, .052), 'contacto': {'tenar': 2., 'bases': 2.}}
# TRUENO: bomba de 4,6 × 4 cm (y .365 a .525, z -.013 a .027); el brazo no llega estirado, así que solo se pide su dirección
S1 = {'caja': (0, .43, -.01), 'palma': (-.004, .408, -.012), 'palma_sigma': (12., 5., 14.), 'normal': (.32, .10, .94), 'dir': (.70, .70, .0),
      'hombro': (-.30, -.17, -.032), 'codo': (-.13, .12, -.15),
      'pulgar_dir': (0, .98, .12), 'pulgar_dir_sigma': 9., 'pulgar_en': (-.024, .475, .010), 'contacto': {'tenar': 2., 'bases': 2.}}
_n = {'pip': (48., 16., 25., 92.), 'dip': (26., 12., 10., 52.)}
H1['natural'] = S1['natural'] = _n
POSES_X1 = {'halcon_sr': H1, 'trueno_sg': S1}
# gestos. HALCÓN 'mag': solo asoman 3 cm de cargador; se coge por debajo, dedos a la derecha y pulgar a la izquierda
_g = {'giro': (60., 40., -70., 92.), 'flex': (0., 14., -33., 33.)}
H1['gestos'] = {'mag': {'pieza': ('Mag',), 'caja': (0, .155, -.04), 'palma': (-.004, .150, -.032), 'normal': (.25, .0, .97), 'dir': (.62, .78, .05), 'giro': 60.,
                        'pulgar_dir': (.1, .9, .35), 'pulgar_dir_sigma': 25., 'pulgar_en': (-.016, .195, -.014), 'natural': _g, 'codo': (-.22, -.08, -.20), 'hombro': H1['hombro']}}
# TRUENO: 'mag' = pinza del cartucho por la punta, que asoma bajo la cartuchera; 'ch' = cartucho tumbado bajo la ventana, el pulgar lo empuja
import math as _m
CART = (0., .150, -.012); _a = _m.radians(12)          # sitio del nodo Shell al empezar a empujar y cuánto sube la punta (Viewmodel: parts.shellPort); el culote (arriba en la cartuchera) queda atrás
_R = [[1, 0, 0], [0, -_m.sin(_a), -_m.cos(_a)], [0, _m.cos(_a), -_m.sin(_a)]]
_c0 = (-.0285, .157, .032); _T = [[*_R[i], CART[i] - sum(_R[i][j] * _c0[j] for j in range(3))] for i in range(3)]
_p3 = {'middle': .7, 'ring': 0., 'pinky': 0., 'palma': 0., 'tenar': 0., 'bases': 0.}
S1['gestos'] = {
    'mag': {'pieza': ('Shell',), 'caja': (-.03, .15, .01), 'palma': (-.075, .115, -.030), 'palma_sigma': (20., 20., 20.), 'normal': (.85, -.1, .35), 'dir': (.35, .65, .67), 'normal_sigma': 30., 'dir_sigma': 30.,
            'yema_en': {'index': (-.030, .168, .020, 4.), 'middle': (-.030, .168, .008, 7.)}, 'pulgar_en': (-.035, .146, .014), 'pulgar_en_sigma': (4., 4., 6.), 'contacto': _p3,
            'natural': _g, 'codo': (-.24, -.08, -.18), 'hombro': (-.327, -.35, -.032)},
    'ch': {'pieza': ('Shell',), 'pieza_T': _T, 'caja': (-.03, .13, -.03), 'palma': (-.035, .100, -.055), 'palma_sigma': (20., 20., 20.), 'normal': (.30, .20, .93), 'dir': (.45, .85, .10), 'normal_sigma': 30., 'dir_sigma': 30.,
           'yema_en': {'index': (.004, .166, -.018, 5.), 'middle': (.006, .148, -.022, 7.)}, 'pulgar_en': (-.002, .110, -.019), 'pulgar_en_sigma': (4., 4., 4.), 'contacto': _p3,
           'natural': _g, 'codo': (-.24, -.10, -.18), 'hombro': (-.327, -.35, -.032)}}
VAR_X1 = {}


# x2: CHISPA, BRAVO, granada (cuchillo: sin mano izquierda propia)
S_CHISPA = (-.259, -.339, -.042)
import math
_n = lambda a, z=.05, dz=.10: {'normal': (math.cos(math.radians(a)), -math.sin(math.radians(a)), z), 'dir': (math.sin(math.radians(a)), math.cos(math.radians(a)), dz)}
# CHISPA: puño alrededor de la empuñadura vertical, pulgar por detrás hasta la yema del corazón
CH = {'hombro': S_CHISPA, 'caja': (0, .235, -.015), 'palma': (-.018, .213, -.021), **_n(24),
      'natural': {'mcp': (58., 16., 21., 80.), 'pip': (74., 16., 15., 98.), 'dip': (36., 12., 6., 60.), 'cascada': (3., 3., 3.), 'flex': (-14., 12., -33., 33.), 'desv': (6., 7., -17., 18.), 'desv_libre': 12.,
                  'giro': (20., 35., -70., 92.)},
      'pulgar': ((14., 9., -14., 32.), (8., 14., -28., 28.), (-18., 18., -45., 40.), (38., 8., 4., 55.), (42., 9., 6., 62.)), 'pulgar_dir': (.85, .1, -.35), 'pulgar_en': (.018, .215, -.004), 'pulgar_dir_sigma': 25.,
      'contacto': {'tenar': .8, 'bases': 1.5, 'palma': 1.}}
CH['gestos'] = {
    'mag': {'hombro': S_CHISPA, 'pieza': ('Mag',), 'caja': (0, .10, -.07), 'palma': (-.017, .090, -.080), 'normal': (.98, -.15, .10), 'dir': (.10, .92, .38),
            'pulgar_dir': (.1, .15, .98), 'pulgar_en': (-.014, .080, -.045), 'giro': 10., 'natural': {'giro': (10., 40., -70., 92.), 'flex': (0., 14., -33., 33.)}, 'codo': (-.20, -.13, -.20)},
    'ch': {'hombro': S_CHISPA, 'pieza': ('ChargingHandle',), 'caja': (-.03, .11, .07), 'palma': (-.060, .080, .060), 'normal': (.75, -.55, -.35), 'dir': (.60, .60, .50),
           'yema_en': {'index': (-.024, .141, .078, 4.), 'middle': (-.026, .139, .062, 9.)}, 'contacto': {'middle': .5, 'ring': .1, 'pinky': 0., 'thumb': .5, 'palma': 0., 'tenar': 0., 'bases': 0.},
           'estorbo_w': 3., 'pulgar_dir': (.75, -.1, .5), 'pulgar_dir_sigma': 25., 'natural': {'giro': (10., 40., -70., 92.), 'flex': (0., 14., -33., 33.)}, 'codo': (-.24, -.02, -.10)},
}
# BRAVO, mano derecha: palma alta en el lomo, índice en el gatillo, pulgar tendido a lo largo del armazón (bajo la corredera)
BR_R = {'lado': 'R', 'hombro': (.10, -.58, -.25), 'caja': (0, 0, .015), 'palma': (-.005, -.040, .006), 'normal': (-.93, .35, -.08), 'dir': (.35, .93, -.08), 'abanico': (14., 14., 10.), 'palma_sigma': (7., 9., 9.),
        'natural': {'flex': (-15., 12., -33., 33.), 'desv': (8., 7., -17., 18.), 'desv_libre': 12., 'giro': (15., 30., -70., 92.), 'mcp': (52., 18., 5., 76.), 'pip': (66., 18., 15., 95.), 'dip': (32., 12., 6., 55.)},
        'dedos': {'index': {'mcp': 24., 'pip': 46., 'dip': 24.}}, 'cascada_w': (0., 1., 1.), 'yema_en': {'index': (0., .071, .025, 4.)}, 'codo': (.07, -.34, -.055),
        'pulgar': ((4., 12., -14., 30.), (0., 12., -28., 28.), (0., 16., -45., 45.), (18., 9., 0., 45.), (18., 9., 2., 55.)), 'pulgar_dir': (.02, 1., 0.), 'pulgar_en': (-.013, .042, .030), 'pulgar_dir_sigma': 8., 'pulgar_en_sigma': (6., 12., 6.),
        'contacto': {'tenar': 1., 'bases': 1., 'palma': 1.3}}
# BRAVO, mano izquierda: tapa el hueco del panel izquierdo, los dedos sobre los de la derecha y el pulgar bajo y por delante del otro
BR_L = {'con': ('Arm_R',), 'hombro': (-.288, -.45, -.12), 'caja': (0, .02, .0), 'palma': (-.034, .010, -.024), 'normal': (.90, -.40, .05), 'dir': (.36, .87, -.30), 'abanico': (20., 20., 12.),
        'natural': {'flex': (-10., 12., -33., 33.), 'desv': (2., 7., -17., 18.), 'giro': (25., 35., -70., 92.), 'mcp': (50., 18., 15., 76.), 'pip': (56., 18., 15., 92.), 'dip': (28., 12., 6., 52.)}, 'codo': (-.17, -.25, -.12),
        'pulgar': ((4., 12., -14., 30.), (0., 12., -28., 28.), (0., 16., -45., 45.), (16., 9., 0., 45.), (18., 9., 2., 55.)), 'pulgar_dir': (.08, 1., .12), 'pulgar_en': (-.014, .082, .020), 'pulgar_dir_sigma': 10., 'pulgar_en_sigma': (6., 14., 7.),
        'punto_en': [('index_02', .5, 0., (0., .068, -.006), 3.)],          # el índice, bajo el guardamonte
        'contacto': {'tenar': 1., 'bases': 1., 'palma': 1.}}
BR_L['gestos'] = {
    # cargador: la palma empuja la base desde abajo, dedos hacia delante medio cerrados
    'mag': {'con': ('Arm_R',), 'pieza': ('Mag',), 'hombro': (-.288, -.45, -.12), 'caja': (0, .0, -.05), 'palma': (.0, -.010, -.078), 'normal': (.10, .10, .98), 'dir': (.35, .93, -.05), 'abanico': (20., 20., 12.),
            'natural': {'flex': (-8., 14., -33., 33.), 'giro': (60., 40., -90., 110.), 'mcp': (34., 14., 10., 72.), 'pip': (40., 16., 15., 92.), 'dip': (22., 10., 6., 52.)}, 'codo': (-.17, -.25, -.16),
            'contacto': {'index': 0., 'middle': 0., 'ring': 0., 'pinky': 0., 'thumb': 0., 'tenar': 0., 'bases': 0., 'palma': 1.2}, 'pulgar_dir': (.25, .95, .10), 'pulgar_dir_sigma': 6., 'pulgar_en': (-.018, .030, -.090), 'pulgar': ((12., 8., -14., 32.), (-20., 8., -28., 28.), (0., 8., -45., 45.), (15., 8., 0., 50.), (15., 8., 2., 60.))},
}
# granada: el índice izquierdo, metido en la anilla y enganchándola; pulgar contra el índice y el resto de la mano recogido
_ani, _m = (-.067, .014, .054), (.451, .551, .702)          # centro y eje del hueco de la anilla (frag.py RING_C, -RING_N)
_eje = lambda d: tuple(c + d * e for c, e in zip(_ani, _m))
FR = {'libre': False, 'con': ('Arm_R',), 'sin': ('Pin',), 'hombro': (-.284, -.40, -.10), 'caja': (-.09, .0, .02), 'palma': (-.125, -.004, -.004), 'palma_sigma': (30., 30., 30.), 'normal': (.56, .46, -.69), 'normal_sigma': 30., 'dir': (.25, .35, .90), 'dir_sigma': 25., 'abanico': (30., 30., 20.),
      'punto_en': [('index_02', .25, 0., _eje(-.006), 2.5), ('index_02', .95, 0., _eje(.011), 4.)],
      'dedos': {'index': {'mcp': 30., 'pip': 70., 'dip': 45.}}, 'cascada_w': (.15, 1., 1.),
      'natural': {'flex': (-10., 12., -33., 33.), 'desv': (0., 7., -17., 18.), 'giro': (20., 60., -90., 100.), 'mcp': (62., 14., 5., 80.), 'pip': (72., 14., 15., 95.), 'dip': (36., 10., 6., 55.)}, 'codo': (-.24, -.24, -.17),
      'pulgar': ((12., 7., -14., 32.), (-8., 7., -28., 28.), (0., 7., -45., 45.), (36., 7., 0., 50.), (40., 7., 2., 60.)),
      'contacto': {k: 0. for k in ('index', 'middle', 'ring', 'pinky', 'thumb', 'tenar', 'bases', 'palma')}}
POSES_X2 = {'chispa_smg': CH, 'bravo_pistol:R': BR_R, 'bravo_pistol': BR_L, 'frag': FR}


"""x4: manos derechas de TORO, CHISPA, TRUENO y granada (BRAVO: poses_x2) y retoques de la crítica."""
# mano derecha en una empuñadura de pistola: membrana del pulgar tras el cajón, índice en el gatillo y pulgar tendido por la izquierda
CH_R = dict(BR_R, hombro=(.10, -.50, -.20), palma=(-.004, -.038, .004), codo=(.07, -.33, -.10), yema_en={'index': (0., .052, .036, 4.)}, pulgar_en=(-.017, .040, .034))
TO_R = dict(CH_R, palma=(-.004, -.034, .010), yema_en={'index': (0., .069, .042, 4.)}, pulgar_en=(-.017, .044, .040))
# escopeta de culata inglesa: la mano envuelve la garganta, más tumbada
_ng = dict(BR_R['natural'], giro=(-60., 60., -140., 92.), desv=(12., 8., -17., 24.), desv_libre=18.)
TR_R = dict(CH_R, natural=_ng, codo=(.15, -.26, -.17), palma=(.012, -.036, .006), palma_sigma=(6., 8., 8.), normal=(-.99, .04, .10), normal_sigma=10., dir=(.06, .86, -.50), dir_sigma=10., yema_en={'index': (.004, .108, -.008, 6.)},
            pulgar_en=(-.024, .030, .030), pulgar_dir=(-.35, .90, .0), pulgar_dir_sigma=25.)
# granada: puño sobre el cuerpo y la palanca
FR_R = {'libre': False, 'lado': 'R', 'sin': ('Pin', 'Ring'), 'hombro': (.05, -.50, -.20), 'caja': (0, 0, .015), 'palma': (-.004, -.010, -.004), 'normal': (-.99, .05, 0.), 'dir': (.05, .96, .25), 'abanico': (20., 20., 14.), 'codo': (.08, -.27, -.17),
        'natural': {'flex': (-14., 12., -33., 33.), 'desv': (5., 7., -17., 18.), 'desv_libre': 12., 'giro': (15., 40., -90., 100.), 'mcp': (55., 18., 20., 80.), 'pip': (55., 18., 15., 92.), 'dip': (28., 12., 6., 52.)},
        'pulgar': ((8., 12., -14., 30.), (0., 12., -28., 28.), (0., 16., -45., 45.), (25., 9., 0., 48.), (28., 9., 2., 58.)), 'contacto': {'tenar': 1., 'bases': 1.2, 'palma': 1.3}}
POSES_X4 = {'chispa_smg:R': CH_R, 'toro_ar:R': TO_R, 'trueno_sg:R': TR_R, 'frag:R': FR_R}
# CHISPA, izquierda: la palma apoya de verdad en la empuñadura (1,4 -> 9 cm2)
CH.update(palma=(-.0144, .2114, -.0208), palma_sigma=(6., 8., 10.), contacto={'tenar': 1.2, 'bases': 2., 'palma': 2.5})
# HALCÓN: palma más baja y girada, dedos cerrados sobre el lado derecho en vez de rectos
H1.update(palma=(-.006, .315, .026), normal=(.52, .10, .85), natural=dict(H1['natural'], pip=(55., 12., 30., 92.), abd=(0., 2., -6., 6.)))
# TRUENO: tercio trasero de la bomba y hombro de verdad (vm.hip.z -0,265, hombro izquierdo adelantado 5 cm)
S1.update(hombro=(-.325, -.245, -.035), codo=(-.19, .08, -.13), palma=(-.004, .385, -.012))
VAR_X4 = {}
_y = {'index': (-.019, -.011, .099, 4.), 'middle': (-.020, -.008, .086, 9.)}
_n = {'giro': (10., 40., -70., 92.), 'flex': (0., 14., -33., 33.), 'mcp': (55., 18., 15., 90.), 'pip': (75., 18., 15., 98.), 'cascada': (8., 10., 4.)}
_k = {'middle': .5, 'ring': 0., 'pinky': 0., 'thumb': 2.5, 'palma': 0., 'tenar': 0., 'bases': 0.}
VAR_X4['toro_ar.ch'] = [dict(estorbo_w=5., yema_en=_y, contacto=_k, natural=_n, pulgar_en=p, pulgar_en_sigma=(3., 4., 3.), pulgar_dir_sigma=40., palma=pa)
   for p, pa in (((-.024, -.022, .088), (-.066, -.042, .098)), ((-.024, -.030, .096), (-.066, -.046, .095)), ((-.020, -.024, .086), (-.070, -.045, .088)), ((-.026, -.026, .090), (-.075, -.040, .100)))]


T7 = {'caja': (0, .32, .06), 'palma': (.002, .315, .052), 'normal': (.32, .10, .94), 'dir': (.53, .845, -.08),
      'pulgar_dir': (0, .98, .18), 'pulgar_dir_sigma': 9., 'pulgar_en': (-.024, .380, .074), 'contacto': {'tenar': 2., 'bases': 2.}}
T7['gestos'] = {
    # cargador: palma en su cara izquierda, dedos por delante y a la derecha, pulgar hacia arriba
    'mag': {'pieza': ('Mag',), 'caja': (0, .13, -.06), 'palma': (-.016, .128, -.105), 'normal': (.98, -.15, .10), 'dir': (.10, .92, .38),
            'pulgar_dir': (.1, .15, .98), 'pulgar_en': (-.013, .105, -.055), 'giro': 10., 'natural': {'giro': (10., 40., -70., 92.), 'flex': (0., 14., -33., 33.)},
            'codo': (-.22, -.10, -.22)},
    # maneta trasera: índice y corazón enganchan el ala izquierda por delante, palma hacia atrás, pulgar arriba
    'ch': {'pieza': ('ChargingHandle',), 'caja': (-.02, -.02, .08), 'palma': (-.060, -.040, .100), 'normal': (.25, -.80, -.35), 'dir': (.93, .20, .10),
           'yema_en': {'index': (-.012, -.010, .100, 4.), 'middle': (-.012, -.008, .090, 8.)}, 'contacto': {'middle': .5, 'ring': .1, 'pinky': 0., 'thumb': .5, 'palma': 0., 'tenar': 0., 'bases': 0.},
           'estorbo_w': 3., 'pulgar_dir': (.75, -.1, .5), 'pulgar_dir_sigma': 25., 'natural': {'giro': (10., 40., -70., 92.), 'flex': (0., 14., -33., 33.)}, 'codo': (-.24, -.06, -.08)},
}
POSES = {'toro_ar': dict(T7)}
_y = {'index': (-.019, -.011, .099, 4.), 'middle': (-.020, -.008, .086, 9.)}
VAR = {'toro_ar.ch': [dict(estorbo_w=3.), dict(estorbo_w=3., yema_en=_y), dict(estorbo_w=3., yema_en=_y, palma=(-.075, -.035, .095), normal=(.45, -.75, -.30)),
   dict(estorbo_w=3., yema_en=_y, palma=(-.070, -.050, .085), normal=(.30, -.85, -.10), dir=(.90, .25, .25))]}
POSES.update(POSES_X1); VAR.update(VAR_X1)
POSES.update(POSES_X2)
VAR.update(VAR_X4)
POSES.update(POSES_X4)
