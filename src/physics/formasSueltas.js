// Formas de choque de los objetos sueltos (Sueltos.js), a mano sobre las medidas de cada modelo del kit. Metros y kilos, en los ejes del
// modelo (pivote en la base). Cada pieza es
//   ['caja', x0, y0, z0, x1, y1, z1]            ['tronco', y0, y1, r0, r1, cx = 0, cz = 0]  (cono truncado en pie; r0 abajo)
//   ['bola', x, y, z, r]
// Las esquinas de las cajas son las puntas de las patas y del respaldo: así, tumbada, la silla apoya donde apoya la de verdad.
// `cdm`, centro de masas; `giro`, radios de giro alrededor de cada eje (m), medidos en la chapa del modelo; con `macizo` salen de la primera pieza, que es la que pesa.
//   roce, bote: rozamiento y rebote · rueda: resistencia a rodar (lo que frena un cilindro en el empedrado) · chapa: área que coge la onda, por
//   metro cuadrado de silueta (una silla de lamas deja pasar la mitad)
//   hincado: está clavado en el suelo. Mientras siga en su sitio no lo tira quien pasa ni lo que rueda hasta él (se choca con el palo); sí una bala o una explosión
// Lo que suena, lo que se rompe y con qué, en world/sueltos/fichas.js.
export const FORMAS = {
  terrace_chair_01: { masa: 3.2, cdm: [0, 0.47, -0.03], giro: [0.266, 0.239, 0.234], roce: 0.45, bote: 0.22, chapa: 0.55, piezas: [['caja', -0.232, 0, -0.238, -0.1, 0.665, 0.27], ['caja', 0.1, 0, -0.238, 0.232, 0.665, 0.27], ['caja', -0.21, 0.42, -0.2, 0.21, 0.462, 0.26], ['caja', -0.229, 0.74, -0.287, 0.229, 0.873, -0.225], ['caja', -0.21, 0.46, -0.245, 0.21, 0.74, -0.2]] },
  mp_silla_terraza: { masa: 3.4, cdm: [0, 0.47, -0.07], giro: [0.259, 0.254, 0.239], roce: 0.45, bote: 0.22, chapa: 0.6, piezas: [['caja', -0.26, 0, -0.29, -0.12, 0.668, 0.27], ['caja', 0.12, 0, -0.29, 0.26, 0.668, 0.27], ['caja', -0.24, 0.385, -0.22, 0.24, 0.425, 0.25], ['caja', -0.222, 0.72, -0.302, 0.222, 0.852, -0.245], ['caja', -0.22, 0.42, -0.268, 0.22, 0.72, -0.212]] },
  chair_rush_01: { masa: 3.6, cdm: [0, 0.42, -0.01], giro: [0.258, 0.225, 0.249], roce: 0.5, bote: 0.15, chapa: 0.6, piezas: [['caja', -0.228, 0, -0.165, 0.228, 0.462, 0.243], ['caja', -0.203, 0.4, -0.244, 0.203, 0.942, -0.17]] },
  terrace_table_01: { masa: 8, cdm: [0, 0.42, 0], giro: [0.3, 0.193, 0.3], roce: 0.45, bote: 0.16, chapa: 0.7, piezas: [['tronco', 0.688, 0.724, 0.3, 0.3], ['caja', -0.208, 0, -0.208, 0.208, 0.05, 0.208], ['tronco', 0.05, 0.688, 0.028, 0.028]] },
  mp_mesa_terraza: { masa: 9, cdm: [0, 0.48, 0], giro: [0.294, 0.202, 0.294], roce: 0.45, bote: 0.16, chapa: 0.7, piezas: [['caja', -0.353, 0.715, -0.353, 0.353, 0.738, 0.353], ['caja', -0.335, 0, -0.028, 0.335, 0.045, 0.028], ['caja', -0.028, 0, -0.335, 0.028, 0.045, 0.335], ['tronco', 0.045, 0.715, 0.03, 0.03]] },
  parasol_01: { masa: 32, roce: 0.5, bote: 0.05, chapa: 0.5, cdm: [0, 0.32, 0], giro: [0.75, 0.35, 0.75], piezas: [['caja', -0.238, 0, -0.238, 0.238, 0.075, 0.238], ['tronco', 0.075, 1.98, 0.026, 0.026], ['tronco', 1.98, 2.17, 1.4, 1.42], ['tronco', 2.17, 2.62, 1.42, 0.05]] },
  crate_fruit_01: { masa: 7.2, roce: 0.5, bote: 0.1, chapa: 1, macizo: 1, piezas: [['caja', -0.25, 0, -0.161, 0.25, 0.278, 0.161]] },
  crate_fruit_02: { masa: 2.2, cdm: [0, 0.103, 0], giro: [0.142, 0.204, 0.185], roce: 0.5, bote: 0.2, chapa: 0.7, piezas: [['caja', -0.25, 0, -0.161, 0.25, 0.27, 0.161]] },
  pallet_wood_01: { masa: 21, roce: 0.55, bote: 0.1, chapa: 0.7, macizo: 1, piezas: [['caja', -0.604, 0, -0.4, 0.604, 0.144, 0.4]] },
  butane_bottle_01: { masa: 19, cdm: [0, 0.3, 0], giro: [0.2, 0.12, 0.2], roce: 0.4, bote: 0.14, chapa: 1, rueda: 0.03, piezas: [['tronco', 0.05, 0.475, 0.151, 0.151], ['tronco', 0, 0.06, 0.135, 0.146], ['tronco', 0.47, 0.615, 0.12, 0.094]] },
  barrel_oil_01: { masa: 18, cdm: [0, 0.445, 0], giro: [0.36, 0.265, 0.36], roce: 0.4, bote: 0.18, chapa: 1, rueda: 0.02, piezas: [['tronco', 0, 0.882, 0.297, 0.297]] },
  barrel_wine_01: { masa: 48, cdm: [0, 0.437, 0], giro: [0.34, 0.3, 0.34], roce: 0.45, bote: 0.08, chapa: 1, rueda: 0.03, piezas: [['tronco', 0, 0.36, 0.316, 0.377], ['tronco', 0.36, 0.51, 0.377, 0.377], ['tronco', 0.51, 0.871, 0.377, 0.316]] },
  tire_stack_01: { masa: 40, roce: 0.8, bote: 0.2, chapa: 1, macizo: 1, piezas: [['tronco', 0, 0.76, 0.37, 0.37, 0, 0]] },
  cardboard_boxes_01: { masa: 9, roce: 0.45, bote: 0.05, chapa: 1, macizo: 1, piezas: [['caja', -0.595, 0, -0.475, 0.595, 0.292, 0.475], ['caja', -0.595, 0.292, -0.475, 0.595, 0.41, 0.005], ['caja', -0.48, 0.41, -0.413, -0.008, 0.703, -0.02]] },
  pot_basil_01: { masa: 7.3, roce: 0.6, bote: 0.06, chapa: 1, macizo: 1, rueda: 0.12, piezas: [['tronco', 0, 0.204, 0.088, 0.13, 0.029, -0.006], ['bola', 0.005, 0.34, 0, 0.14]] },
  pot_geraniums_01: { masa: 11.4, roce: 0.6, bote: 0.06, chapa: 1, macizo: 1, rueda: 0.12, piezas: [['tronco', 0, 0.245, 0.102, 0.15, 0.032, 0.009], ['bola', 0.01, 0.34, 0.005, 0.13]] },
  pot_gitanilla_01: { masa: 9.1, roce: 0.6, bote: 0.06, chapa: 1, macizo: 1, rueda: 0.12, piezas: [['tronco', 0, 0.22, 0.095, 0.14], ['bola', 0, 0.26, 0, 0.13]] },
  aspidistra_pot_01: { masa: 24.5, roce: 0.6, bote: 0.05, chapa: 1, macizo: 1, rueda: 0.12, piezas: [['tronco', 0, 0.325, 0.129, 0.19], ['bola', 0, 0.6, 0, 0.17]] },
  agave_pot_01: { masa: 28.9, roce: 0.6, bote: 0.05, chapa: 1, macizo: 1, rueda: 0.12, piezas: [['tronco', 0, 0.3, 0.136, 0.198], ['bola', 0, 0.42, 0, 0.2]] },
  palm_pot_01: { masa: 41, roce: 0.6, bote: 0.05, chapa: 1, macizo: 1, rueda: 0.12, piezas: [['tronco', 0, 0.4, 0.15, 0.219], ['bola', 0, 0.85, 0, 0.3]] },
  tv_old_01: { masa: 22, roce: 0.5, bote: 0.05, chapa: 1, macizo: 1, piezas: [['caja', -0.3, 0, -0.235, 0.3, 0.456, 0.235]] },
  // la verbena: el centro de masas de la mesa, en el tablero; las patas, dos caballetes a 80 cm del centro
  mp_mesa_verbena: { masa: 14, cdm: [0, 0.58, 0], giro: [0.31, 0.68, 0.7], roce: 0.5, bote: 0.1, chapa: 0.8, piezas: [['caja', -1.1, 0.7, -0.36, 1.1, 0.74, 0.36], ['caja', -0.86, 0, -0.3, -0.8, 0.7, 0.3], ['caja', 0.8, 0, -0.3, 0.86, 0.7, 0.3]] },
  mp_banco_verbena: { masa: 6, cdm: [0, 0.37, 0], giro: [0.17, 0.66, 0.68], roce: 0.5, bote: 0.12, chapa: 0.8, piezas: [['caja', -1.1, 0.42, -0.125, 1.1, 0.46, 0.125], ['caja', -0.86, 0, -0.11, -0.8, 0.42, 0.11], ['caja', 0.8, 0, -0.11, 0.86, 0.42, 0.11]] },
  mp_palet: { masa: 20, roce: 0.55, bote: 0.1, chapa: 0.7, macizo: 1, piezas: [['caja', -0.604, 0, -0.4, 0.604, 0.144, 0.4]] },
  mp_caixo: { masa: 5, roce: 0.5, bote: 0.12, chapa: 0.8, macizo: 1, piezas: [['caja', -0.3, 0, -0.2, 0.3, 0.32, 0.2]] },
  // la playa
  mp_hamaca: { masa: 7, cdm: [-0.05, 0.34, 0], giro: [0.24, 0.6, 0.58], roce: 0.55, bote: 0.1, chapa: 0.7, piezas: [['caja', -0.3, 0.29, -0.33, 0.96, 0.36, 0.33], ['caja', -0.94, 0.5, -0.3, -0.3, 0.82, 0.3], ['caja', 0.77, 0, -0.33, 0.83, 0.3, 0.33], ['caja', -0.19, 0, -0.33, -0.13, 0.3, 0.33], ['caja', -0.83, 0, -0.33, -0.77, 0.5, 0.33]] },
  mp_silla_playa: { masa: 2.6, cdm: [0, 0.32, -0.06], giro: [0.26, 0.25, 0.24], roce: 0.5, bote: 0.15, chapa: 0.6, piezas: [['caja', -0.29, 0.04, -0.25, 0.29, 0.07, 0.29], ['caja', -0.27, 0.19, -0.2, 0.27, 0.29, 0.27], ['caja', -0.28, 0.46, -0.36, 0.28, 0.77, -0.22], ['caja', -0.3, 0.45, -0.25, 0.3, 0.5, 0.25]] },
  mp_sombrilla_playa_01: { masa: 3.5, hincado: 1, cdm: [0, 1.15, 0.1], giro: [0.72, 0.32, 0.72], roce: 0.6, bote: 0.05, chapa: 0.5, piezas: [['tronco', -0.06, 1.75, 0.02, 0.02], ['tronco', 1.8, 2.12, 0.92, 0.08, 0.04, 0.12]] },
  mp_sombrilla_playa_02: { masa: 3, hincado: 1, cdm: [0, 1.15, 0.1], giro: [0.72, 0.32, 0.72], roce: 0.6, bote: 0.05, chapa: 0.5, piezas: [['tronco', -0.06, 1.6, 0.02, 0.02], ['tronco', 1.62, 1.95, 0.85, 0.08, 0, 0.2]] },
  mp_nevera_playa: { masa: 8, roce: 0.5, bote: 0.12, chapa: 1, macizo: 1, piezas: [['caja', -0.21, 0, -0.14, 0.21, 0.345, 0.14]] },
  mp_cubo_playa: { masa: 0.6, cdm: [0, 0.09, 0], giro: [0.08, 0.08, 0.08], roce: 0.5, bote: 0.25, chapa: 1, rueda: 0.1, piezas: [['tronco', 0, 0.166, 0.066, 0.096]] },
  mp_balon_playa: { masa: 0.3, cdm: [0, 0.18, 0], giro: [0.14, 0.14, 0.14], roce: 0.5, bote: 0.6, chapa: 1, rueda: 0.1, piezas: [['bola', 0, 0.18, 0, 0.18]] },
  mp_bolsa_playa: { masa: 3, roce: 0.7, bote: 0.03, chapa: 1, macizo: 1, piezas: [['caja', -0.2, 0, -0.12, 0.2, 0.34, 0.12]] },
  mp_tienda_playa: { masa: 5, cdm: [0, 0.35, 0.05], giro: [0.5, 0.65, 0.65], roce: 0.7, bote: 0.03, chapa: 0.8, piezas: [['caja', -0.95, 0, -0.45, 0.95, 0.05, 0.65], ['caja', -0.6, 0.05, -0.4, 0.6, 0.85, 0.5]] },
  // el barrio. El cubo está tumbado (la boca hacia +z) y rueda sobre dos aros; la bici, apoyada: se inclina 19° hacia +z
  mp_cubo_obra: { masa: 1.1, cdm: [0, 0.14, 0.02], giro: [0.12, 0.11, 0.1], roce: 0.5, bote: 0.25, chapa: 1, rueda: 0.06, piezas: [['bola', 0, 0.15, -0.05, 0.113], ['bola', 0, 0.148, 0.01, 0.146]] },
  mp_triangulo: { masa: 1.3, cdm: [0, 0.09, 0], giro: [0.13, 0.14, 0.15], roce: 0.55, bote: 0.1, chapa: 0.5, piezas: [['caja', -0.11, 0.005, -0.15, 0.11, 0.03, 0.15], ['caja', -0.235, 0.03, -0.008, 0.235, 0.11, 0.008], ['caja', -0.06, 0.11, -0.008, 0.06, 0.445, 0.008]] },
  mp_pelota: { masa: 0.12, cdm: [0, 0.115, 0], giro: [0.092, 0.092, 0.092], roce: 0.5, bote: 0.62, chapa: 1, rueda: 0.02, piezas: [['bola', 0, 0.115, 0, 0.114]] },
  mp_cajas_fruta: { masa: 3.4, cdm: [0, 0.22, 0], giro: [0.17, 0.2, 0.2], roce: 0.5, bote: 0.12, chapa: 0.7, piezas: [['caja', -0.25, 0, -0.15, 0.25, 0.245, 0.15], ['caja', -0.255, 0.25, -0.165, 0.27, 0.487, 0.15]] },
  mp_rueda_bus: { masa: 42, cdm: [0, 0.14, 0], giro: [0.26, 0.35, 0.26], roce: 0.8, bote: 0.15, chapa: 1, rueda: 0.05, piezas: [['tronco', 0, 0.28, 0.478, 0.478]] },
  mp_bolardo_flexible: { masa: 2.4, cdm: [0, 0.12, 0.02], giro: [0.22, 0.07, 0.22], roce: 0.6, bote: 0.2, chapa: 0.6, piezas: [['tronco', 0, 0.06, 0.097, 0.085], ['caja', -0.045, 0.06, -0.045, 0.045, 0.45, 0.08], ['caja', -0.045, 0.45, 0.03, 0.045, 0.76, 0.26]] },
  mp_bici_nino: { masa: 8.5, cdm: [0, 0.33, 0.1], giro: [0.21, 0.31, 0.34], roce: 0.5, bote: 0.1, chapa: 0.35, piezas: [['caja', -0.52, 0, -0.06, 0.55, 0.39, 0.16], ['caja', -0.24, 0.39, 0.08, 0.3, 0.72, 0.4]] },
  // cuelga de la pared: aquí solo está para que las balas sepan a qué dan (no se mueve entera)
  pot_geraniums_wall_01: { masa: 6.2, roce: 0.6, bote: 0.06, chapa: 1, macizo: 1, piezas: [['tronco', -0.172, 0.028, 0.08, 0.12, 0, 0.155], ['bola', 0, 0.12, 0.155, 0.13]] },
};
