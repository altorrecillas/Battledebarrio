"""Lista de objetos del barrio: cómo se hace cada uno, su colisión y su ficha."""
from . import autobus as B
from . import camiones as C
from . import calle as K
from . import obra as O
from . import telas as T

HACE = {
    'mp_autobus_averiado': dict(f=lambda n: B.autobus(n, True), col=lambda: B.col(True), notas='Autobús urbano inventado, averiado: puerta de delante abierta, sin la rueda delantera derecha, calzado con tacos; 12,0 × 2,55 × 3,1 m', tinte='autobus', lejos=(18, 48), surface='chapa', category='vehicle', aligera={1: (9500, .02), 2: (2600, .06)}),
    'mp_grua_auxilio': dict(f=C.grua, col=C.col_grua, notas='Grúa de auxilio inventada con pluma plegada, taquillas de persiana y cruz de arrastre; 7,9 × 2,5 × 3,15 m', tinte='grua', lejos=(16, 44), surface='metal', category='vehicle', aligera={0: (22600, .004), 1: (7000, .02), 2: (2400, .07)}),
    'mp_camion_caja': dict(f=lambda n: C.camion(n, 8.0), col=lambda: C.col_camion(8.0), notas='Camión de lona con cinchas, inventado; 8,0 × 2,5 × 3,2 m', tinte='camion', lejos=(16, 44), surface='metal', category='vehicle', aligera={0: (20300, .004), 1: (6000, .02), 2: (2200, .07)}),
    'mp_camion_corto': dict(f=lambda n: C.camion(n, 6.0), col=lambda: C.col_camion(6.0), notas='El mismo camión de lona, corto; 6,0 × 2,5 × 3,2 m', tinte='camion', lejos=(16, 44), surface='metal', category='vehicle', aligera={0: (19000, .004), 1: (5600, .02), 2: (2100, .07)}),
    'mp_rueda_bus': dict(f=B.rueda_suelta, col=B.col_rueda, notas='Rueda de autobús tumbada', lejos=(9, 24), surface='plastic', category='prop'),
    'mp_contenedor_obra': dict(f=O.contenedor, col=O.col_contenedor, notas='Contenedor marítimo de veinte pies, de obra: greca real, golpes y óxido; 6,06 × 2,44 × 2,59 m', tinte='obra', lejos=(14, 40), surface='chapa', category='prop', aligera={1: (3200, .01), 2: (900, .05)}),
    'mp_marquesina_roja': dict(f=lambda n: O.marquesina(n, 6.0), col=lambda: O.col_marquesina(6.0), notas='Marquesina de autobús roja con vidrio, banco y plano inventado; 6,0 × 1,6 × 2,6 m', lejos=(12, 32), surface='metal', category='prop'),
    'mp_marquesina_corta': dict(f=lambda n: O.marquesina(n, 4.5), col=lambda: O.col_marquesina(4.5), notas='La misma marquesina, corta; 4,5 × 1,6 × 2,6 m', lejos=(12, 32), surface='metal', category='prop'),
    'mp_puesto_plegado': dict(f=lambda n: T.puesto(n, 0), col=lambda: T.col_puesto(0), notas='Puesto de mercadillo recogido, cerrado por los cuatro lados: techo de rayas desteñidas, lonas atadas, garrafas de lastre; tramo de 3,0 × 2,2 × 2,6 m', tinte='lona', lejos=(12, 32), surface='fabric', category='prop'),
    'mp_puesto_plegado_b': dict(f=lambda n: T.puesto(n, 1), col=lambda: T.col_puesto(1), notas='El mismo puesto con los tableros del mostrador a la vista y su cartel; 3,0 × 2,2 × 2,6 m', tinte='lona', lejos=(12, 32), surface='fabric', category='prop'),
    'mp_puesto_plegado_c': dict(f=lambda n: T.puesto(n, 2), col=lambda: T.col_puesto(2), notas='El mismo puesto con el paño del frente enrollado a media altura, cajas de género detrás y otro cartel; 3,0 × 2,2 × 2,6 m', tinte='lona', lejos=(12, 32), surface='fabric', category='prop'),
    'mp_puesto_plegado_d': dict(f=lambda n: T.puesto(n, 3), col=lambda: T.col_puesto(3), notas='El puesto cerrado, con un cartel de miel y olivas colgado del frente; 3,0 × 2,2 × 2,6 m', tinte='lona', lejos=(12, 32), surface='fabric', category='prop'),
    'mp_lona_obra': dict(f=T.lona_obra, col=T.col_lona_obra, notas='Lona de andamio en dos alturas, atada a los tubos; 4,0 × 4,4 m, plano de atado en z = 0 y panza hacia +z', tinte='lona', lejos=(14, 36), surface='fabric', category='prop'),
    'mp_lona_obra_corta': dict(f=lambda n: T.lona_obra(n, 1.2), col=lambda: T.col_lona_obra(1.2), notas='La misma lona para el testero del andamio; 1,2 × 4,4 m', tinte='lona', lejos=(14, 36), surface='fabric', category='prop'),
    'mp_acopio_lona': dict(f=T.acopio, col=T.col_acopio, notas='Acopio de obra: valla trasladable por los cuatro lados con la lona atada, palés de ladrillo, sacos y tablones dentro; 6,0 × 1,2 × 2,3 m, tapa de arriba abajo', tinte='lona', lejos=(13, 36), surface='brick', category='prop'),
    'mp_saca_poda': dict(f=lambda n: T.saca(n, 0), col=lambda: T.col_saca(0), notas='Saca de rafia de un metro cúbico, llena; las ramas que asoman son mp_poda_a, encima', tinte='saca', lejos=(11, 30), surface='dirt', category='prop'),
    'mp_saca_poda_b': dict(f=lambda n: T.saca(n, 1), col=lambda: T.col_saca(1), notas='Otra saca, vencida hacia un lado y con el cartel de la recogida', tinte='saca', lejos=(11, 30), surface='dirt', category='prop'),
    'mp_maceton_olivo': dict(f=O.maceton, col=O.col_maceton, notas='Macetón redondo gris oscuro, sin el olivo (mp_olivo_joven va aparte, encima); boca de 1,5 m, 1,3 m de alto', lejos=(12, 32), surface='concrete', category='prop'),
    'mp_barrera_plastico': dict(f=O.barrera, col=O.col_barrera, notas='Barrera de polietileno de 1,2 × 0,49 × 0,93 m; no para balas (colocar con noshoot)', tinte='barrera', lejos=(10, 28), surface='plastic', category='prop'),
    'mp_gavion_losa': dict(f=O.gavion, col=O.col_gavion, notas='Gavión de piedra beige con losa blanca; tramo de 2,0 × 0,54 × 1,10 m', lejos=(11, 30), surface='concrete', category='prop'),
    'mp_cepellon': dict(f=O.cepellon, col=O.col_cepellon, notas='Cepellón del pino caído: tierra, raíces y losas de caucho levantadas; el tronco sale hacia +z a 0,62 m', lejos=(14, 36), surface='dirt', category='prop'),
    'mp_farola_inclinada': dict(f=K.farola_inclinada, col=K.col_farola, notas='Báculo azul gris de 9 m vencido 7,5° hacia +z, con brazo bajo hacia −z y el macizo levantado', lejos=(14, 40), surface='metal', category='prop', alcance=1.0),
    'mp_farola_cana': dict(f=K.farola_cana, col=K.col_cana, notas='Farola de caña de pescar con cuatro focos, 8,7 m; se curva hacia +z', lejos=(14, 40), surface='metal', category='prop', alcance=1.0),
    'mp_poste_madera': dict(f=K.poste, col=K.col_poste, notas='Poste de madera de 8,5 m con zanca de hormigón (en −z); cruceta a lo largo de x a 7,95 m y herraje de cables a 8,35 m', lejos=(14, 40), surface='wood', category='prop', alcance=1.0),
    'mp_papelera_perforada': dict(f=K.papelera, col=K.col_papelera, notas='Papelera cilíndrica de chapa perforada, 0,45 × 1,08 m', lejos=(9, 24), surface='metal', category='prop'),
    'mp_bolardo_flexible': dict(f=lambda n: K.flexible(n, True), col=K.col_flexible, notas='Baliza flexible doblada hacia +z, 0,70 m (colocar con noshoot)', tinte='flexible', lejos=(8, 20), surface='plastic', category='prop'),
    'mp_triangulo': dict(f=K.triangulo, notas='Triángulo de emergencia, 0,45 m', lejos=(8, 20), surface='plastic', category='prop'),
    'mp_cubo_obra': dict(f=K.cubo, notas='Cubo de obra tumbado', lejos=(8, 20), surface='plastic', category='prop'),
    'mp_pelota': dict(f=K.pelota, notas='Pelota de playa de 23 cm', tinte='pelota', lejos=(8, 20), surface='plastic', category='prop'),
    'mp_bici_nino': dict(f=K.bici, notas='Bici de niño de 16 pulgadas apoyada: se inclina 19° hacia +z, donde va el muro', tinte='bici', lejos=(9, 24), surface='metal', category='prop'),
    'mp_ropa_suelo': dict(f=K.ropa, notas='Tres prendas empapadas en el suelo', lejos=(9, 22), surface='fabric', category='prop'),
    'mp_cajas_fruta': dict(f=K.cajas, notas='Dos cajas de fruta encajadas, 0,50 × 0,30 × 0,49 m: se empujan y se vuelcan', lejos=(9, 22), surface='wood', category='prop'),
}
