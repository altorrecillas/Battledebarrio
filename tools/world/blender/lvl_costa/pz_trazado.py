"""Trazado de la plaza entera (mp_plaza): bordillos, capas de suelo, calles por su nombre, edificios y mobiliario fijo del pavimento.

Solo datos, sin bpy. Lo lee datos.py cuando la ficha del mapa pide el trazado «plaza»; los dos mapas del corte siguen con el suyo. Medido sobre
la ortofoto y el LiDAR de 2025. Lo que rodea a la Esfera y al edificio del oeste (x −22..22, z −125..−81) es, punto por punto, lo del corte.

  CALLES[nombre]      eje (polilínea), ancho de calzada y aceras a cada lado; calle(nombre), en_calle(nombre, s, lado) para colocar cosas
  EDIFICIOS[nombre]   partes del Catastro de cada edificio con nombre; huella(nombre) da sus contornos
  TERRAZAS, RELLENOS  suelos en alto con su muro, y manchas del relieve que no son suelo (rampas de la pasarela)
"""
import math

AMBITO = (-150.0, -212.0, 150.0, 196.0)                 # hasta aquí llega el suelo trazado; fuera, relieve tal cual
PEND = .26                                              # la avenida de Barcelona cruza la trama con esta pendiente en planta (dz/dx)


def so_norte(x):
    """Borde norte de la calzada de la avenida de Barcelona, tramo suroeste."""
    return -100.3 + PEND * (x + 90.0)


def so_sur(x):
    return -93.07 + PEND * (x + 90.0)


# ------------------------------------------------------------------------------------------------ calles por su nombre
# eje: polilínea por el centro de la calzada, en el sentido en que se nombra. calzada: ancho entre bordillos. izq, der: ancho de la acera a cada
# lado mirando en ese sentido (hasta la fachada o la tapia). rasante: sin bordillo (plataforma única).
CALLES = {
    'mar_tierra': dict(nombre='avenida del Mar, tierra adentro', eje=[(20.6, -114.0), (20.6, -212.0)], calzada=12.5, izq=4.3, der=4.0),
    'mar': dict(nombre='avenida del Mar, bajada al mar', eje=[(20.0, -20.0), (19.2, 10.0), (19.0, 30.0), (18.6, 52.0), (18.1, 112.0)], calzada=12.3, izq=3.5, der=3.5),
    'barcelona_so': dict(nombre='avenida de Barcelona, suroeste', eje=[(-40.0, -83.7), (-150.0, -112.3)], calzada=7.0, izq=14.0, der=11.3, rasante=True),
    'barcelona_ne': dict(nombre='avenida de Barcelona, noreste', eje=[(67.0, -56.0), (150.0, -34.9)], calzada=26.7, izq=2.7, der=2.4),
    'espenyals_norte': dict(nombre='calle Espenyals, norte', eje=[(63.5, -106.5), (90.0, -128.2), (150.0, -177.1)], calzada=10.0, izq=2.2, der=2.0),
    'espenyals_sur': dict(nombre='calle Espenyals, sur', eje=[(-17.2, -34.4), (-40.0, -15.9), (-62.0, 2.2), (-81.8, 18.5)], calzada=7.4, izq=3.4, der=4.6),
    'tortosa': dict(nombre='calle de Tortosa', eje=[(150.0, 43.3), (100.0, 42.3), (50.0, 41.4), (7.0, 40.7), (-40.0, 39.7), (-100.0, 39.1)], calzada=7.6, izq=2.0, der=1.6),
    'marina': dict(nombre='calle de la Marina', eje=[(-97.3, 20.0), (-97.2, -74.0), (-98.2, -94.0)], calzada=7.9, izq=1.9, der=1.6),
    'passeig': dict(nombre='passeig del Mediterrani', eje=[(-6.0, 124.0), (18.0, 125.8), (50.0, 129.4), (74.0, 131.1), (110.0, 133.8), (150.0, 136.6)], calzada=8.4, izq=2.7, der=2.0),
    'anillo': dict(nombre='anillo de la plaza', eje=[(20.0 + 40.45 * math.sin(math.radians(a)), -67.2 - 40.45 * math.cos(math.radians(a))) for a in range(0, 361, 6)], calzada=10.1, izq=4.0, der=0.0),
}

# edificios con nombre: partes del Catastro (la referencia de su parcela y el número de parte). Los que faltan aquí los pone entorno.py
_P = lambda ref, *n: tuple(f'{ref}_part{i}' for i in n)  # noqa: E731
EDIFICIOS = {
    'edificio_oeste': _P('6720203CF2462S', 3),
    'hilera_norte': _P('6721501CF2462S', 1, 2, 6),
    'vivero': _P('6721501CF2462S', 3, 4, 5),
    'supermercado': _P('6820101CF2462S', 1, 2),
    'apartamentos': _P('6820707CF2462S', 1, 2, 3, 4, 5),
    'servicios': _P('6820705CF2461N', 1),
    'bar_esquina': _P('6820708CF2462S', 1, 2, 3, 4, 5),
    'farmacia': _P('6921104CF2462S', 1, 2, 3, 4),
    'turquesa': _P('6921105CF2462S', *range(1, 24)),
    'bloque_tortosa': _P('6919208CF2461N', 1, 2, 3, 4, 5, 6),
    'bloque_mar_o': _P('6919201CF2461N', 1, 2, 3),
    'bloque_mar_e': _P('6920606CF2462S', 1, 2, 3, 4, 5, 6, 7),
    'bloque_barranco': _P('6919207CF2461N', 1, 2),
    'casa_banda_rosa': _P('6720205CF2462S', 1, 2),
    'casa_coral': _P('6720207CF2462S', 1, 2, 3, 4, 5, 6),
    'estanco': _P('6720208CF2462S', 1, 2, 3),
    'casa_patio': _P('6720203CF2462S', 1),
    'anejo_oeste': _P('6720203CF2462S', 4, 5),
}

# suelos en alto, con muro alrededor: contorno, cota (número o plano a + b·x + c·z) y pavimento. Un módulo que ponga ahí su propia zona de suelo la tapa.
TERRAZAS = []
# bultos del relieve que no son suelo: las rampas de la pasarela. Se rellenan con lo que hay alrededor
RELLENOS = [[(3.0, 130.2), (34.0, 131.2), (34.0, 139.4), (3.0, 139.0)], [(11.5, 138.4), (24.0, 138.4), (24.0, 143.2), (35.0, 143.6), (35.0, 153.4), (3.0, 152.4), (3.0, 144.0), (11.5, 144.0)]]
# contorno del barranco (su cota la da pz_barranco) y de la antigua vía (pz_via)
BARRANCO = [(-78.6, 46.9), (-57.4, 46.9), (-57.0, 60.0), (-56.2, 78.0), (-56.0, 89.0), (-57.6, 95.0), (-59.6, 104.0), (-59.8, 112.0), (-57.0, 119.0), (-53.6, 125.0), (-53.4, 131.5), (-62.0, 132.6),
            (-72.0, 132.4), (-97.0, 131.9), (-101.0, 129.0), (-102.0, 122.0), (-103.0, 112.0), (-105.6, 106.0), (-104.8, 100.0), (-102.6, 92.0), (-99.6, 80.0), (-92.6, 76.0), (-90.0, 66.0), (-87.0, 60.0), (-82.0, 56.0), (-79.4, 53.5)]
VIA_NORTE = [(-150.0, 129.2), (-97.0, 131.9), (-72.0, 132.4), (-62.0, 132.6), (-53.4, 131.5), (-20.0, 134.3), (0.0, 136.0), (34.0, 138.9), (60.0, 140.0), (80.0, 140.6), (110.0, 142.4), (150.0, 145.0)]
VIA_SUR = [(-150.0, 140.9), (-104.0, 143.3), (-48.0, 146.1), (2.7, 149.1), (60.0, 152.4), (110.0, 155.4), (150.0, 157.8)]


def trazado(D):
    """Lo mismo que devuelve datos._trazado_mp_plaza, para el mapa entero. D es el módulo de datos (polar, arco, eje…)."""
    from . import pz_barranco, pz_via
    polar, arco, eje, ANILLO = D.polar, D.arco, D.eje, D.ANILLO
    Ri, Ro = ANILLO[2:]
    base = D._trazado_mp_plaza()                          # el corte: de aquí salen las dos islas y todo su detalle
    de = {c['id']: c for c in base['capas']}
    T = dict(bordillos=[], capas=[])
    x0, z0, x1, z1 = AMBITO
    # --- bordes de calzada, con la calzada a la derecha: juntos dan la vuelta a toda la red de calles en el sentido de las agujas del reloj
    L = dict(
        oeste=[(x0, so_norte(x0)), (-110, so_norte(-110)), (-60, so_norte(-60)), (-42, so_norte(-42)), (-37.5, -86.60), (-33, -85.75), (-30, -85.25), (-27, -85.15), (-24.5, -85.9), (-22, -87.2), (-20, -88.55),
               (-18.7, -89.6), (-17.3, -91.9), (-16.0, -94.0)] + arco(-51.8, -9.9, Ro) + [(13.35, -112.55), (14.05, -113.35), (14.4, -114.4), (14.4, z0)],
        norte=[(26.9, z0), (26.9, -114.4), (27.3, -113.2), (28.1, -112.3)] + arco(11.6, 44.0, Ro) + [(53.6, -101.6), (54.8, -104.2), (56.6, -106.9), (59, -109.4), (90, -134.7), (x1, -183.7)],
        este=[(x1, -170.6), (90, -121.7), (69, -104.6), (65.5, -101.4), (62.4, -96.6)] + arco(60, 80, Ro) + [(65.5, -72.9), (67.0, -70.6), (69.8, -69.2), (90, -64.1), (x1, -48.9)],
        sureste=[(x1, -21.3), (90, -36.5), (66, -42.6), (61, -43.2)] + arco(126, 167, Ro) + [(28.2, -21.6), (26.9, -19.6), (26.2, -10), (25.5, 10), (25.3, 30), (25.7, 33.6), (27.0, 36.2), (29.6, 37.3), (50, 37.6), (100, 38.6), (x1, 39.6)],
        mar_este=[(x1, 47.1), (100, 46.1), (50, 45.2), (32, 44.9), (28.2, 45.7), (25.6, 48.0), (24.8, 51.5), (24.2, 112), (24.9, 117), (27.0, 121.0), (30.4, 123.6), (50, 125.1), (74, 126.9), (110, 129.4), (x1, 132.2)],
        mar_oeste=[(x1, 141.0), (110, 138.2), (74, 135.3), (50, 133.6), (33, 131.4), (3, 128.9), (-6, 128.3), (-8.4, 126.6), (-9.2, 124.0), (-8.4, 121.6), (-6, 119.9), (2, 119.6), (6, 119.2), (9.5, 117.2), (11.4, 113.6), (12.0, 108),
                   (12.4, 52), (11.6, 48.0), (9.4, 45.6), (6, 44.7), (-40, 43.5), (-80, 43.3), (-100, 43.2), (-103.5, 44.2), (-107, 47.6), (x0, 91.0)],
        marina_oeste=[(x0, 78.6), (-108.7, 37.0), (-104.0, 32.3), (-101.8, 28.5), (-101.1, 24.0), (-101.2, -70), (-101.6, -76), (-102.4, -82), (-102.9, -90), (-103.6, -95.0), (-105.6, so_sur(-105.6)), (-110, so_sur(-110)), (x0, so_sur(x0))])
    orden = ('oeste', 'norte', 'este', 'sureste', 'mar_este', 'mar_oeste', 'marina_oeste')
    calzada = D._rejunta([p for k in orden for p in L[k]])
    # --- manzanas rodeadas de calle por todas partes (también a derechas: la manzana queda dentro)
    man_super = [(-93.7, -80.0), (-93.4, -89.5), (-91.9, -92.4), (-89.0, so_sur(-89)), (-60, so_sur(-60)), (-42, so_sur(-42)), (-38, -79.75), (-34, -78.6), (-30, -76.4), (-26.5, -72.5), (-24.9, -68.8), (-24.6, -65.0), (-22.6, -58.5),
                 (-20.2, -52.0), (-17.7, -46.0), (-16.7, -42.6), (-16.9, -40.8), (-18.2, -38.9), (-20.3, -37.1), (-40, -20.8), (-63.3, -1.5), (-78, 10.7), (-84.5, 16.1), (-86.6, 16.5), (-88.6, 15.2), (-92.4, 10.0), (-93.3, 5.0),
                 (-93.3, -70.0), (-93.6, -75.0)]
    man_sur = D._rejunta([(-79.0, 20.8), (-60, 5.2), (-40, -11.0), (-20, -26.7), (-15, -30.6), (-12.2, -32.2)] + arco(221, 191, Ro) + [(12.9, -21.8), (13.8, -19.8), (13.5, -10), (12.9, 10), (12.7, 30), (12.0, 33.6), (10.4, 35.9), (7.6, 36.7), (5, 36.6),
                          (-40, 35.8), (-83, 35.1), (-88, 34.2), (-92, 32.0), (-93.4, 29.4), (-92.0, 27.2), (-88.6, 25.9), (-84.0, 24.6)])
    f = lambda P: D._rejunta([(float(a), float(c)) for a, c in P])  # noqa: E731
    B = T['bordillos']
    rasante_so = [(-125.0, -100.0, 81.0)]                 # plataforma única: el bordillo se hunde a ras al oeste de x ≈ −45
    vados_b = dict(oeste=rasante_so, marina_oeste=[(-125.0, -100.0, 38.0)], mar_oeste=[(-12.0, 124.0, 10.0)])
    for k in orden:
        B.append(dict(id=k, linea=f(L[k]), cerrado=False, realce=D.REALCE, amarillo=0.0, rigola=.25, vados=vados_b.get(k, ())))
    vm = [(-94.0 + 14 * i, so_sur(-94.0 + 14 * i) + 1.0, 9.0) for i in range(4)] + [(-94.0, -86.0, 6.0)]
    B.append(dict(id='super', linea=f(man_super), cerrado=True, realce=D.REALCE, amarillo=0.0, rigola=.25, vados=vm))
    B.append(dict(id='sur', linea=f(man_sur), cerrado=True, realce=D.REALCE, amarillo=0.0, rigola=.25))
    mediana = [(20.05, z0), (21.15, z0), (21.15, -123.6), (20.95, -123.05), (20.6, -122.85), (20.25, -123.05), (20.05, -123.6)]
    B.append(dict(id='mediana', linea=mediana, cerrado=True, realce=.10, amarillo=0.0, rigola=0.0))
    # medianas de seto que separan los laterales de la carretera vieja (tramo noreste)
    setos = []
    d = (.9692, .2463)
    for i, (a, c) in enumerate((((80.5, -60.4), 20.4), ((103.0, -54.7), 26.0), ((131.5, -47.4), 18.5), ((73.5, -47.5), 11.2), ((87.2, -44.0), 6.2), ((95.8, -41.8), 30.0), ((128.0, -33.6), 22.0))):
        e = (a[0] + d[0] * c, a[1] + d[1] * c)
        q = lambda p, s, t: (p[0] + d[0] * s - d[1] * t, p[1] + d[1] * s + d[0] * t)  # noqa: E731
        an = [q(a, .35, -.7), q(e, -.35, -.7), q(e, 0, -.35), q(e, 0, .35), q(e, -.35, .7), q(a, .35, .7), q(a, 0, .35), q(a, 0, -.35)]
        setos.append(an)
        B.append(dict(id=f'seto{i}', linea=f(an), cerrado=True, realce=.13, amarillo=0.0, rigola=0.0))
    T['setos_ne'] = setos
    for k in ('isla_no', 'isla_se'):
        B.append(next(q for q in base['bordillos'] if q['id'] == k))
    # vados: tramos donde el bordillo baja a ras (x, z, radio llano)
    T['vados'] = [(-17.4, -91.8, 2.9), (-8.2, -87.0, 2.6), (14.4, -116.4, 2.3), (26.9, -116.4, 2.3), (54.0, -73.2, 2.6), (50.2, -50.0, 2.6), (-14.0, -65.2, 2.6),
                  (66.0, -71.8, 2.6), (62.0, -43.2, 3.2), (56.5, -39.6, 2.0), (-24.6, -65.0, 2.6), (-19.0, -38.4, 2.4), (-13.4, -31.6, 2.4), (13.7, -17.0, 2.4), (26.7, -17.0, 2.4),
                  (12.5, 32.6, 2.2), (25.5, 32.6, 2.2), (5.5, 36.6, 2.0), (5.5, 44.7, 2.0), (32.0, 37.4, 2.0), (32.0, 44.9, 2.0), (12.2, 50.2, 2.0), (24.9, 50.2, 2.0),
                  (-83.4, 35.2, 2.2), (-83.4, 43.3, 2.2), (-84.8, 16.0, 2.4), (-80.6, 22.4, 2.4), (-101.3, -72.0, 2.4), (-93.4, -72.0, 2.4), (-105.2, 45.6, 2.4), (-106.5, 34.8, 2.4),
                  (-65.0, -.1, 4.2), (-36.5, -13.8, 1.8), (-52.0, -1.0, 2.4), (14.4, -140.0, 2.0), (12.0, 105.0, 2.0), (24.2, 105.0, 2.0), (55.0, -107.0, 1.8), (64.4, -99.8, 1.8)]

    capa = lambda id_, tipo, mat, anillo, **k: T['capas'].append(dict(id=id_, tipo=tipo, mat=mat, anillo=[(float(p[0]), float(p[1])) for p in anillo], **k))  # noqa: E731
    copia = lambda id_, **k: T['capas'].append(dict(de[id_], **k))  # noqa: E731
    capa('acera', 'acera', 'mp_panot', [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], rumbo=(0.0, 1.0))
    capa('calzada', 'calzada', 'mp_asfalto_viejo', calzada)
    capa('man_super', 'acera', 'mp_losa', man_super, dentro=('calzada',), rumbo=(.9678, .2517))
    capa('man_sur', 'acera', 'mp_panot', man_sur, dentro=('calzada',), rumbo=(0.0, 1.0))
    aceras = ('acera', 'man_super', 'man_sur')
    capa('losa_plaza', 'acera', 'mp_losa', [polar(a, 62.0) for a in range(-70, 236, 6)], dentro=('acera', 'man_sur'), rumbo=D.FACHADA)
    aceras += ('losa_plaza',)
    # parcelas: tierra de jardín salvo las que se citan
    i = 0
    for i, an in enumerate(D.catastro('mp_plaza')['parcelas']):
        r = an[0]
        if not (max(p[0] for p in r) > x0 and min(p[0] for p in r) < x1 and max(p[1] for p in r) > z0 and min(p[1] for p in r) < z1) or any(math.hypot(p[0] - ANILLO[0], p[1] - ANILLO[1]) < 20 for p in r):
            continue
        if min(math.hypot(sum(p[0] for p in r) / len(r) - q[0], sum(p[1] for p in r) / len(r) - q[1]) for q in (eje(0, 22), eje(0, -24))) <= 12:
            continue
        if D._dentro(r, D.np.array([-75.0]), D.np.array([90.0]))[0] or D._dentro(r, D.np.array([-30.0]), D.np.array([140.0]))[0] or D._dentro(r, D.np.array([20.0]), D.np.array([140.0]))[0]:
            continue                                       # el barranco y la vía llevan su propia capa
        m = next((m for (px, pz), m in SOLARES.items() if D._dentro(r, D.np.array([px]), D.np.array([pz]))[0]), 'mp_tierra')
        capa(f'parcela{i}', 'parcela', m, r, rumbo=(0.0, 1.0), dentro=aceras)
    parcelas = tuple(c['id'] for c in T['capas'] if c['id'].startswith('parcela'))
    todo = aceras + parcelas
    # --- supermercado: aparcamiento, franja de tierra al este y acera de la avenida
    capa('aparca_super', 'parcela', 'mp_asfalto_viejo', [(-91.7, -70.6), (-86.3, -77.9), (-62.3, -71.9), (-62.3, -12.8), (-57.6, -12.8), (-58.6, -6.4), (-65.8, -.6), (-70.6, 1.6), (-81.8, 10.9), (-85.0, 8.4), (-91.7, .6)], dentro=todo, rumbo=(0.0, 1.0))
    capa('verde_super', 'parcela', 'mp_cesped', [(-32.6, -64.0), (-28.8, -64.6), (-26.6, -56.0), (-22.6, -42.6), (-23.4, -39.0), (-26.4, -36.4), (-32.6, -36.2)], dentro=todo)
    # --- avenida del Mar y Tortosa: la parcela del Catastro se come la acera del lado este
    capa('acera_mar', 'acera', 'mp_panot', [(24.0, -21.0), (29.0, -21.0), (28.9, 33.2), (31.2, 36.1), (x1, 38.0), (x1, 41.0), (24.0, 41.0)], dentro=parcelas, rumbo=(0.0, 1.0))
    aceras += ('acera_mar',)
    # rincón arbolado entre Espenyals y Tortosa, explanada de tierra al final del passeig
    capa('rincon', 'parcela', 'mp_tierra', [(-90.6, 28.6), (-85.6, 27.4), (-79.6, 23.8), (-73.4, 18.6), (-66.0, 22.6), (-58.6, 33.2), (-86.6, 33.2), (-90.4, 31.0)], dentro=todo)
    capa('explanada', 'acera', 'mp_tierra', [(-53.6, 118.4), (-30.0, 118.0), (-9.6, 119.2), (-6.0, 118.2), (-6.0, 129.8), (3.0, 130.4), (3.0, 137.5), (0.0, 136.0), (-20.0, 134.3), (-53.4, 131.5), (-54.0, 125.0)], dentro=todo)
    # --- plaza: lo del corte
    copia('acera_oeste', dentro=todo)
    copia('panot_o', dentro=todo + ('acera_oeste',), anillo=[(p[0], max(p[1], z0)) for p in de['panot_o']['anillo']])
    copia('panot_n', dentro=todo + ('acera_oeste',), anillo=[(p[0], max(p[1], z0)) for p in de['panot_n']['anillo']])
    pav = todo + ('acera_oeste', 'panot_o', 'panot_n')
    # --- plataforma única de la avenida de Barcelona, tramo suroeste
    X = (x0, -110.0, -86.0, -64.0, -58.0, -42.0)
    capa('rojo_no', 'acera', 'mp_rojo', [(x, so_norte(x) - 6.5) for x in X] + [(-36.5, -92.9), (-20.6, -89.75), (-19.9, -88.0), (-24, -85.0), (-34, -84.5), (-42.0, -86.0), (x0, so_norte(x0) + 1.0)], dentro=pav, rumbo=D.ROSADO)
    capa('rojo_so', 'acera', 'mp_rojo', [(x0, so_sur(x0) - 1.0), (-42.0, so_sur(-42) - 1.0), (-38, -81.5), (-27, -75), (-23.5, -67), (-23, -60), (-28.4, -62.0), (-29.4, -65.6)] + [(x, so_sur(x) + 11.0) for x in X[::-1]], dentro=pav, rumbo=D.ROSADO)
    capa('rojo_marina', 'calzada', 'mp_rojo', [(-104.4, -97.6), (-91.0, -94.2), (-93.0, -83.0), (-93.0, -81.6), (-103.0, -84.2)], dentro=('calzada',), rumbo=D.ROSADO)
    capa('bahia_n1', 'acera', 'mp_asfalto_viejo', _franja(so_norte, -86.0, -64.0, -2.17, .3), dentro=('rojo_no',))
    capa('bahia_n2', 'acera', 'mp_asfalto_viejo', _franja(so_norte, -124.0, -98.0, -2.17, .3), dentro=('rojo_no',))
    capa('bahia_s1', 'acera', 'mp_asfalto_viejo', _franja(so_sur, -87.0, -66.0, -.3, 2.4), dentro=('rojo_so',))
    capa('bahia_s2', 'acera', 'mp_asfalto_viejo', _franja(so_sur, -61.0, -43.0, -.3, 2.4), dentro=('rojo_so',))
    capa('parterre_n', 'arriate_acera', 'mp_tierra', _franja(so_norte, -54.2, -43.5, -2.1, -.25), dentro=('rojo_no',))
    capa('parterre_s', 'arriate_acera', 'mp_tierra', _franja(so_sur, -66.0, -64.0, .25, 2.3), dentro=('rojo_so',))
    capa('parterre_so', 'arriate_acera', 'mp_tierra', _franja(so_sur, -128.0, -105.5, .6, 7.0), dentro=('rojo_so',))
    # --- calzadas: asfalto nuevo, carriles bici, anillo y aparcamiento central
    capa('avenida_so', 'calzada', 'mp_asfalto_parche', [(x0, so_norte(x0) - 1), (-42, so_norte(-42) - 1), (-34.2, -89.0), (-33.2, -76), (-42, so_sur(-42) + 1), (x0, so_sur(x0) + 1)], dentro=('calzada',))
    copia('bici', anillo=[(24.55, z0), (26.6, z0), (26.6, -119.6), (24.55, -119.6)])
    capa('mediana', 'mediana', 'mp_tierra', mediana, dentro=('calzada', 'bici'))
    for i, an in enumerate(setos):
        capa(f'seto{i}', 'mediana', 'mp_tierra', an, dentro=('calzada',))
    T['junta'] = base['junta']
    capa('ne_nuevo', 'calzada', 'mp_asfalto_parche', [(71.8, -57.4), (x1, -38.1), (x1, -30.4), (69.9, -49.8)], dentro=('calzada',))
    copia('anillo_dentro')
    copia('aparcamiento')
    T['zanjas'] = base['zanjas']
    for i in range(len(T['zanjas'])):
        copia(f'zanja{i}')
    T['baches'] = base['baches']
    for i in range(len(T['baches'])):
        copia(f'bache{i}')
    for k in ('isla_no', 'isla_se', 'cesped_no', 'paseo_no', 'camino_esfera', 'arriate_no', 'canto_no', 'paseo_se'):
        copia(k)
    _calvas(D, capa)
    # --- mar: vía, calzada de la costa y explanada de losa; barranco
    capa('costa', 'acera', 'mp_losa', [(x0, 139.0)] + VIA_SUR + [(x1, z1), (x0, z1)], dentro=todo, rumbo=(.998, .055))
    capa('costa_calzada', 'calzada', 'mp_asfalto_parche', VIA_SUR + [(p[0], p[1] + 7.2) for p in VIA_SUR[::-1]], dentro=('costa',) + todo)
    capa('via', 'via', 'mp_tierra', VIA_NORTE + VIA_SUR[::-1], dentro=todo + ('explanada',), tinte=(.66, .70, .80), canto='mp_hormigon')
    capa('balasto', 'via', 'gravel', pz_via.balasto(D), dentro=('via',), tinte=(.62, .84, 1.0))
    capa('barranco', 'barranco', 'mp_tierra', BARRANCO, dentro=todo + ('explanada', 'via'), tinte=(.72, .66, .56))
    for i, an in enumerate(pz_barranco.manchas(D)):
        capa(f'monte{i}', 'barranco', 'mp_cesped', an, dentro=('barranco',), tinte=(1.0, .70, .66))
    T['guias'], T['finos'] = pz_barranco.guias() + pz_via.guias(), pz_via.finos()
    for i, t in enumerate(TERRAZAS):
        capa(f"terraza_{t['id']}", 'terraza', t.get('mat', 'mp_losa'), t['anillo'], dentro=pav, cota=t['cota'], rumbo=t.get('rumbo', (0.0, 1.0)))
    # --- alcorques, registros y sumideros
    T['alcorques'] = [dict(q) for q in base['alcorques']] + _alcorques()
    T['tapas'], T['tapas_acera'], T['sumideros'], T['manchas'] = base['tapas'], base['tapas_acera'], base['sumideros'], base['manchas']
    _marcas(D, T, base)
    for i, q in enumerate(T['alcorques']):
        c, e, h = math.cos(q['giro']), math.sin(q['giro']), q['lado'] / 2 + .048
        q['marco'] = [(q['p'][0] + u * c - v * e, q['p'][1] + u * e + v * c) for u, v in ((-h, -h), (h, -h), (h, h), (-h, h))]
        capa(f'alcorque{i}', 'alcorque', 'mp_tierra', q['marco'], dentro=pav + ('acera_mar', 'rojo_no', 'rojo_so'))
    copiadas = {id(c) for c in T['capas'] if c['id'] in de and c['id'] not in ('acera', 'calzada', 'mediana', 'rojo_no', 'rojo_so', 'avenida_so') and not c['id'].startswith(('parcela', 'alcorque'))}
    for c in T['capas']:                                   # las copiadas del corte ya traen su tono puesto
        if id(c) not in copiadas:
            c['tinte'] = tuple(p * q for p, q in zip(c.get('tinte', (1, 1, 1)), D.TINTES.get(c['mat'], (1, 1, 1))))
    return T


# un punto de dentro de cada parcela: su pavimento. Las demás, tierra de jardín
SOLARES = {(48, -125): 'mp_losa', (72, -28): 'mp_losa', (-20, -12): 'mp_losa', (-45, 9): 'mp_asfalto_viejo', (0, -5): 'mp_losa', (-5, 57): 'mp_losa', (-7, 74): 'mp_losa', (-39, 62): 'mp_losa', (44, 88): 'mp_losa', (95, 0): 'mp_losa',
           (54, 14): 'mp_losa', (-15, 5): 'mp_tierra', (34, 25): 'mp_cesped', (43, 112): 'mp_cesped', (-12, 100): 'mp_cesped', (-65, 60): 'mp_cesped', (-3, 27): 'mp_losa', (-18, 25): 'mp_losa', (-36, 27): 'mp_losa'}


def desplaza(P, d):
    """Polilínea en planta paralela a P a distancia d hacia su izquierda en el mapa ((dz, −dx)). Como la de base.py, pero sin Blender."""
    out = []
    for i, p in enumerate(P):
        a, c = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        out.append((p[0] + (c[1] - a[1]) / L * d, p[1] - (c[0] - a[0]) / L * d))
    return out


def _franja(borde, xa, xb, t0, t1):
    """Banda paralela a la avenida, entre las abscisas xa y xb, de t0 a t1 metros por debajo (+z) de la línea `borde`."""
    return [(xa, borde(xa) + t0), (xb, borde(xb) + t0), (xb, borde(xb) + t1), (xa, borde(xa) + t1)]


def _alcorques():
    """Los de fuera del corte. Árbol: id del kit, sustituto, giro y escala."""
    P = lambda *a: ('mp_platano_joven', 'plaza_tree_01') + a  # noqa: E731
    N = lambda n, *a: (f'mp_pino_0{n}', f'pine_tree_0{n}') + a  # noqa: E731
    out = []

    def pon(x, z, lado, arbol, giro=0.0):
        out.append(dict(p=(float(x), float(z)), lado=lado, giro=giro, arbol=arbol))
    # avenida del Mar: moreras y plátanos cada 11-13 m, alternadas; pegados al bordillo para dejar 2 m de paso
    for i, z in enumerate((-4.0, 9.0, 21.0, 60.0, 72.0, 85.0, 98.0)):
        x = 12.9 - (z > 40) * .6
        pon(x - .95, z, 1.0, P(i * 1.3, .85))
    for i, z in enumerate((-7.0, 6.0, 19.0, 57.0, 70.0, 83.0, 96.0)):
        x = 25.4 - (z > 40) * .8
        pon(x + .95, z, 1.0, P(i * 2.1 + 1, .85))
    # Tortosa: pinos que salen de la acera
    for x, z, k in ((62.0, 46.7, 1), (80.0, 46.2, 1), (-16.0, 34.8, 1), (-63.0, 44.6, 2)):
        pon(x, z, 1.0, N(k, x * .7, .95))
    # avenida de Barcelona suroeste: arbolitos en la banda roja
    for i, x in enumerate((-103.0, -92.0, -70.5, -60.5)):
        pon(x, so_norte(x) - 3.3, 1.0, P(i * 1.7, .8), -.255)
    for i, x in enumerate((-97.0, -76.0, -64.0, -52.0)):
        pon(x, so_sur(x) + 3.5, 1.0, P(i * 1.1 + 2, .8), -.255)
    # plaza: pinos de la acera norte, este y sur
    for x, z, n, k in ((33.4, -114.8, 1, 1.0), (61.4, -87.4, 2, 1.05), (66.2, -79.6, 1, .95), (58.6, -36.4, 2, .95), (43.6, -24.6, 1, 1.0), (-2.2, -26.4, 2, 1.0), (-13.2, -28.4, 1, .85)):
        pon(x, z, 1.5, N(n, x, k))
    return out


def _mancha(r, x, z, a, c, giro=0.0, n=54, comido=.10, crece=0.0):
    """Contorno comido de semiejes a × c (metros): ondas de varias escalas, como se pela un césped; crece: metros de más hacia fuera."""
    F = [r.uniform(0, 6.28) for _ in range(5)]
    J = [r.uniform(-comido, comido) for _ in range(n)]
    ca, sa = math.cos(giro), math.sin(giro)
    P = []
    for k in range(n):
        t = 2 * math.pi * k / n
        q = 1 + .15 * math.sin(2 * t + F[0]) + .11 * math.sin(3 * t + F[1]) + .08 * math.sin(5 * t + F[2]) + .06 * math.sin(9 * t + F[3]) + .05 * math.sin(14 * t + F[4])
        u, v = (a * q + J[k] + crece) * math.cos(t), (c * q + J[k] + crece) * math.sin(t)
        P.append((x + u * ca - v * sa, z + u * sa + v * ca))
    return P


def _calvas(D, capa):
    """Césped pisado hasta la tierra en el corro (delante del escenario, por donde se cruza y entre las mesas) y parches y zanjas del asfalto en las calles."""
    import random
    r = random.Random(2606)
    for i, (x, z, a, c, g) in enumerate(((19.6, -35.0, 5.6, 1.5, .02), (25.4, -45.4, 1.1, 5.0, .30), (13.2, -44.0, 1.0, 4.2, -.42), (6.2, -49.0, 2.2, 1.2, .3), (31.6, -40.6, 1.9, 1.1, -.5), (36.0, -51.0, 1.2, 2.3, .4),
                                         (17.6, -51.6, 2.6, .9, .2), (0.4, -47.4, 1.3, 1.9, .6), (24.0, -39.2, 1.0, .8, 0), (43.0, -55.6, 1.6, 1.0, .1))):
        sem = r.random()
        capa(f'rala{i}', 'isla', 'mp_cesped', _mancha(random.Random(sem), x, z, a, c, g, crece=.48), dentro=('isla_se',), tinte=(1.0, .80, .60))
        capa(f'calva{i}', 'isla', 'mp_tierra', _mancha(random.Random(sem), x, z, a, c, g), dentro=(f'rala{i}',), tinte=(.62, .57, .46))
    n = 0
    for x0, z0, x1, z1, an in ((16.9, -9.0, 16.3, 24.0, .62), (22.6, 2.0, 22.4, 12.6, 1.5), (18.4, 24.6, 25.0, 24.8, .55), (-28.0, 42.2, 1.6, 42.7, .60), (-52.0, 38.2, -43.0, 38.3, 1.7), (31.0, 43.4, 47.0, 43.7, .55), (15.4, 60.0, 15.2, 92.0, .60),
                               (20.8, 76.0, 20.7, 83.4, 1.9), (16.0, 103.0, 22.0, 103.2, .55), (-24.6, -26.6, -44.0, -11.0, .60), (-58.6, .8, -63.0, 4.4, 1.6), (-97.6, -30.0, -97.8, 6.0, .62), (66.0, 40.9, 71.4, 41.0, 1.5)):
        L = math.hypot(x1 - x0, z1 - z0)
        d, m = ((x1 - x0) / L, (z1 - z0) / L), max(2, int(L / 2.2))
        lado = lambda s: [(x0 + (x1 - x0) * k / m - d[1] * s * (an / 2 + r.uniform(-.04, .04)), z0 + (z1 - z0) * k / m + d[0] * s * (an / 2 + r.uniform(-.04, .04))) for k in range(m + 1)]  # noqa: E731, B023
        capa(f'parche{n}', 'calzada', 'mp_asfalto_parche', lado(1) + lado(-1)[::-1], dentro=('calzada',), tinte=(.80, .80, .82))
        n += 1


def _marcas(D, T, base):
    polar, eje = D.polar, D.eje
    q = lambda a0, a1, R_: [polar(a, R_) for a in D.np.linspace(a0, a1, max(2, int(abs(a1 - a0) / 1.2) + 1))]  # noqa: E731
    u = (.9678, .2516)                                     # avenida de Barcelona suroeste
    b = (.9692, .2463)                                     # tramo noreste
    e = (.7710, -.6368)                                    # Espenyals sur, hacia la plaza
    n = (.7745, -.6326)                                    # Espenyals norte, hacia fuera
    # pasos de peatones: esquina, rumbo de la fila, barras, periodo, ancho, largo (con signo: hacia (−dz, dx)), queda
    T['cebras'] = base['cebras'][:2] + [((-35.6, -86.0), (-.25, .97), 7, 1.0, .5, 3.8, .55), (eje(34.0, 13.2), (.974, .225), 11, 1.05, .5, -4.4, .55),
                  ((-24.4, -66.4), (.995, .06), 10, 1.02, .5, 4.2, .55), ((50.4, -49.2), (.80, .60), 9, 1.02, .5, 4.6, .55), ((63.6, -48.6), (.97, .2463), 5, 1.0, .5, 5.2, .6), ((69.4, -68.6), (-.20, .98), 6, 1.0, .5, -4.4, .6),
                  ((-15.8, -31.2), (-.6368, -.7710), 7, 1.05, .5, -4.4, .6), ((14.0, -19.2), (1.0, 0.0), 13, 1.0, .5, 4.4, .65), ((13.0, 33.0), (1.0, 0.0), 13, .98, .5, 3.8, .65), ((3.6, 37.0), (0.0, 1.0), 8, .98, .5, -3.8, .6),
                  ((33.4, 37.6), (0.0, 1.0), 8, .96, .5, 3.8, .6), ((-81.4, 35.5), (0.0, 1.0), 8, 1.0, .5, 4.2, .65), ((-85.0, 16.4), (.6368, .7710), 8, .98, .5, 4.6, .65), ((-101.0, -78.0), (1.0, 0.0), 8, .98, .5, 4.4, .6),
                  ((-90.2, so_norte(-90.2) + .3), (-.25, .97), 7, 1.0, .5, 4.0, .6), ((-109.0, 38.6), (.74, .67), 9, 1.0, .5, 4.2, .6)]
    R = T['rayas'] = [r for r in base['rayas'] if min(p[1] for p in r[0]) > -189.0 and not (len(r[0]) == 2 and r[0][0][0] < -80)]
    linea = lambda P, an, k: R.append(([(float(a), float(c)) for a, c in P], an, k))  # noqa: E731

    def trazos(a, c, largo, hueco, an, k):
        L = math.dist(a, c)
        s = 0.0
        while s < L:
            s1 = min(L, s + largo)
            linea([(a[0] + (c[0] - a[0]) * v / L, a[1] + (c[1] - a[1]) * v / L) for v in (s, s1)], an, k)
            s += largo + hueco
    # anillo completo: discontinua entre carriles (el corte ya trae de −46° a 62°) y plazas en cordón junto al bordillo de fuera
    for a in D.np.arange(69.4, 306, 7.7):
        linea(q(a, a + 2.9, 39.35), .12, .6)
    for a0, a1 in ((21.0, 40.0), (146.0, 162.0), (197.0, 215.0)):
        for a in D.np.arange(a0, a1 + .1, 6.4):
            linea([polar(a, 45.2), polar(a, 43.45)], .11, .5)
    # avenida de Barcelona suroeste: borde blanco a los dos lados, eje a trazos, ciclobanda y rotonda pintada
    for f_, t in ((so_norte, .28), (so_sur, -.28)):
        linea([(x, f_(x) + t) for x in (-138.0, -110.0, -91.5)], .15, .8)
        linea([(x, f_(x) + t) for x in (-85.0, -60.0, -43.0)], .15, .8)
    trazos((-138.0, (so_norte(-138) + so_sur(-138)) / 2), (-92.0, (so_norte(-92) + so_sur(-92)) / 2), 2.0, 3.5, .11, .7)
    trazos((-84.0, (so_norte(-84) + so_sur(-84)) / 2), (-38.0, (so_norte(-38) + so_sur(-38)) / 2), 2.0, 3.5, .11, .7)
    for t in (6.3, 8.7):
        linea([(x, so_sur(x) + t) for x in (-138.0, -105.0)], .10, .75)
        linea([(x, so_sur(x) + t) for x in (-90.0, -60.0, -43.6)], .10, .75)
    trazos((-90.0, so_sur(-90) + 7.5), (-44.0, so_sur(-44) + 7.5), 1.0, 2.0, .10, .7)
    linea([(-40.7 + 2.1 * math.cos(a * math.pi / 10), -74.9 + 2.1 * math.sin(a * math.pi / 10)) for a in range(21)], .10, .7)
    # carretera vieja, tramo noreste: carriles y arcenes
    ne = lambda s, t: (70.0 + b[0] * s - b[1] * t, -57.0 + b[1] * s + b[0] * t)  # noqa: E731
    for t, k in ((0.0, .75), (3.75, .6), (7.45, .75)):
        (linea([ne(2, t), ne(40, t), ne(80, t)], .13, k) if t != 3.75 else trazos(ne(2, t), ne(80, t), 3.0, 6.0, .12, k))
    # avenida del Mar hacia el mar: eje a trazos y cordones de aparcamiento
    for (a, c) in (((19.8, -12.5), (19.0, 31.0)), ((18.6, 53.0), (18.0, 114.0))):
        trazos(a, c, 2.0, 3.0, .11, .65)
        for dx in (-4.15, 4.15):
            trazos((a[0] + dx, a[1]), (c[0] + dx * .985, c[1] - (6 if c[1] > 100 else 0)), 1.0, 1.0, .10, .55)
        for i in range(int((c[1] - a[1]) / 5.2)):          # separación entre coches aparcados
            z = a[1] + 5.2 * (i + 1)
            x = a[0] + (c[0] - a[0]) * (z - a[1]) / (c[1] - a[1])
            if z < c[1] - 4:
                linea([(x - 6.0, z), (x - 4.15, z)], .10, .5)
                linea([(x + 4.15, z), (x + 6.0, z)], .10, .5)
    # Tortosa y Marina
    for a, c in (((150.0, 44.0), (38.5, 41.95)), ((2.0, 41.4), (-76.0, 40.0))):
        trazos(a, c, 2.0, 3.4, .11, .6)
    trazos((96.0, 40.8), (38.5, 39.7), 1.0, 1.4, .10, .5)
    trazos((-1.0, 38.9), (-72.0, 37.5), 1.0, 1.4, .10, .5)
    for x in (-99.1, -95.4):
        trazos((x, 12.0), (x, -66.0), 1.0, 1.4, .10, .5)
    # Espenyals sur y norte
    trazos((-24.0, -28.9), (-76.0, 13.9), 2.0, 3.4, .11, .6)
    trazos((70.0, -111.8), (138.0, -167.3), 2.0, 3.4, .11, .5)
    # passeig
    trazos((26.0, 128.2), (74.0, 132.1), 2.0, 3.4, .11, .6)
    trazos((74.0, 132.1), (140.0, 136.9), 2.0, 3.4, .11, .6)
    # aparcamiento del supermercado: tres filas en batería, plazas reservadas y las de la fachada del edificio
    for z in D.np.arange(-66.0, -2.0, 2.45):
        linea([(-90.9, z), (-86.4, z)], .10, .7)
    for z in D.np.arange(-63.5, -9.0, 2.45):
        linea([(-81.6, z), (-72.2, z)], .10, .7)
    linea([(-76.9, -63.5), (-76.9, -10.0)], .10, .7)
    for z in D.np.arange(-48.4, -13.0, 2.45):
        linea([(-66.9, z), (-62.7, z)], .10, .7)
    T['flechas'] = [f_ for f_ in base['flechas']] + [(polar(150.0, 37.3), (.87, .50), 4.0, .6), (polar(205.0, 41.7), (-.91, .42), 4.0, .6), (polar(95.0, 37.3), (-.09, 1.0), 4.0, .6), ((-97.2, -40.0), (0.0, -1.0), 4.0, .6), ((-97.2, 2.0), (0.0, -1.0), 4.0, .6),
                                                   ((-84.0, -40.0), (0.0, 1.0), 3.0, .6), ((-69.6, -44.0), (0.0, -1.0), 3.0, .6)]
    T['triangulos'] = list(base['triangulos']) + [((17.0, 29.8), (0.0, -1.0), 1.2, 3.6, .65), ((21.4, 53.6), (0.0, 1.0), 1.2, 3.6, .65), ((15.4, 114.6), (0.0, -1.0), 1.2, 3.6, .65), ((-74.4, 14.8), (.771, -.637), 1.2, 3.4, .6)]


# ------------------------------------------------------------------------------------------------ para los demás módulos
def calle(nombre):
    """Ficha de la calle con su eje, sus anchos y su longitud."""
    c = dict(CALLES[nombre])
    c['largo'] = sum(math.dist(p, q) for p, q in zip(c['eje'], c['eje'][1:]))
    return c


def en_calle(nombre, s, lado=0.0):
    """Punto a s metros del principio de la calle y `lado` metros a la derecha del eje (izquierda, negativo). Devuelve (x, z, rumbo), con el
    rumbo como vector unitario en el sentido de la calle."""
    E = CALLES[nombre]['eje']
    for i, (p, q) in enumerate(zip(E, E[1:])):
        L = math.dist(p, q)
        if s <= L or i == len(E) - 2:
            d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
            return p[0] + d[0] * s - d[1] * lado, p[1] + d[1] * s + d[0] * lado, d
        s -= L


def huella(nombre):
    """Contornos del Catastro [[contorno, *huecos], …] de un edificio con nombre, en ejes de juego (area > 0)."""
    from . import datos as D
    de = {p['id']: p for p in D.catastro('mp_plaza')['partes']}
    return [de[i]['anillos'] for i in EDIFICIOS[nombre] if i in de]


def construir(B, ctx):
    """Seto recortado de las medianas que separan los laterales de la carretera vieja (avenida de Barcelona, tramo noreste): piezas de un metro."""
    from . import datos as D
    n = 0
    for an in D.trazado().get('setos_ne', ()):
        a, c = [((an[i][0] + an[j][0]) / 2, (an[i][1] + an[j][1]) / 2) for i, j in ((0, 5), (1, 4))]
        L = math.dist(a, c)
        d = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        k = int(L - .2)
        for i in range(k):
            s = (L - k) / 2 + .5 + i
            x, z = a[0] + d[0] * s, a[1] + d[1] * s
            if x < 112:                                    # más allá no se llega y casi no se ve
                n += bool(ctx.prop('mp_seto_1m', x, z, -math.atan2(d[1], d[0]) + (math.pi if (i * 5 + int(a[0])) % 3 == 1 else 0)))
    print(f'[trazado] {n} m de seto en los laterales de la avenida')
