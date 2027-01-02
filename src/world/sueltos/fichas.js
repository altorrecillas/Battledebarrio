// Qué hace cada pieza del mapa cuando le dan un tiro, le cae una granada cerca o la empujan.
//
// Una fila por modelo. Peso, forma, roce y rebote están en physics/formasSueltas.js: lo que no tenga forma allí no se mueve.
//   que    'rompe' se parte (Trozos.js), y hasta entonces cae y rueda como lo demás · 'mueve' cae, vuelca y rueda entera · 'fijo' no se mueve nunca
//   son    familia de sonido (audio/sueltos.js) · tiros los que aguanta antes de romperse · vel m/s de golpe que lo rompen
//   cede   parte del empuje de la bala que se queda (el resto la atraviesa)
//   cuelga de la pared: no se mueve entero, solo se rompe · chorro si lo perforan sale agua (fx/roturas.js), entre esas dos alturas del modelo
const T = (tiros, vel, o) => ({ que: 'rompe', son: 'tiesto', tiros, vel, cede: 0.5, ...o });
const F = (son, porque) => ({ que: 'fijo', son, porque });

export const FICHAS = {
  // --- se rompen ---------------------------------------------------------------------------------------------------------------
  pot_basil_01: T(1, 2.6),
  pot_geraniums_01: T(1, 2.6),
  pot_gitanilla_01: T(1, 2.6),
  pot_geraniums_wall_01: T(1, 2.6, { cuelga: true }), // el aro se queda en la pared
  aspidistra_pot_01: T(1, 2.2),
  agave_pot_01: T(1, 2.2),
  palm_pot_01: T(2, 2),
  crate_fruit_01: { que: 'rompe', son: 'madera', tiros: 3, vel: 4, cede: 0.3 },
  crate_fruit_02: { que: 'rompe', son: 'madera', tiros: 3, vel: 5, cede: 0.25 },
  // --- se mueven enteras -------------------------------------------------------------------------------------------------------
  terrace_chair_01: { que: 'mueve', son: 'aluminio', cede: 0.5 },
  terrace_table_01: { que: 'mueve', son: 'aluminio', cede: 0.5 },
  mp_silla_terraza: { que: 'mueve', son: 'aluminio', cede: 0.5 },
  mp_mesa_terraza: { que: 'mueve', son: 'aluminio', cede: 0.5 },
  chair_rush_01: { que: 'mueve', son: 'madera', cede: 0.4 },
  butane_bottle_01: { que: 'mueve', son: 'bombona', cede: 1 }, // suena y sale rodando; no revienta
  barrel_oil_01: { que: 'mueve', son: 'bidon', cede: 0.6 },
  barrel_wine_01: { que: 'mueve', son: 'madera', cede: 0.8 },
  pallet_wood_01: { que: 'mueve', son: 'madera', cede: 0.15 },
  tv_old_01: { que: 'mueve', son: 'plastico', cede: 0.6 },
  mp_mesa_verbena: { que: 'mueve', son: 'madera', cede: 0.3 },
  mp_banco_verbena: { que: 'mueve', son: 'madera', cede: 0.3 },
  mp_palet: { que: 'mueve', son: 'madera', cede: 0.15 },
  mp_caixo: { que: 'mueve', son: 'madera', cede: 0.3 },
  mp_hamaca: { que: 'mueve', son: 'plastico', cede: 0.4 },
  mp_silla_playa: { que: 'mueve', son: 'aluminio', cede: 0.4 },
  mp_sombrilla_playa_01: { que: 'mueve', son: 'madera', cede: 0.15 },
  mp_sombrilla_playa_02: { que: 'mueve', son: 'aluminio', cede: 0.15 },
  mp_nevera_playa: { que: 'mueve', son: 'plastico', cede: 0.6 },
  mp_cubo_playa: { que: 'mueve', son: 'plastico', cede: 0.5 },
  mp_balon_playa: { que: 'mueve', son: 'plastico', cede: 0.6 },
  mp_bolsa_playa: { que: 'mueve', son: 'plastico', cede: 0.4 },
  mp_tienda_playa: { que: 'mueve', son: 'plastico', cede: 0.1 },
  // el barrio
  mp_cubo_obra: { que: 'mueve', son: 'plastico', cede: 0.5 },
  mp_triangulo: { que: 'mueve', son: 'plastico', cede: 0.35 },
  mp_pelota: { que: 'mueve', son: 'plastico', cede: 0.6 },
  mp_cajas_fruta: { que: 'mueve', son: 'madera', cede: 0.25 },
  mp_rueda_bus: { que: 'mueve', son: 'plastico', cede: 0.9 },
  mp_bolardo_flexible: { que: 'mueve', son: 'plastico', cede: 0.3 },
  mp_bici_nino: { que: 'mueve', son: 'aluminio', cede: 0.2 },
  // --- fijas, pero el agua sale ------------------------------------------------------------------------------------------------
  water_tank_roof_01: { ...F('concrete', 'mil litros de agua'), chorro: { alto: [0.15, 1.15], fuerza: 1 } },
  solar_heater_01: { ...F('metal', 'anclado al tejado'), chorro: { alto: [1.35, 1.85], fuerza: 0.6 } },
};

// --- fijas del todo: por qué ----------------------------------------------------------------------------------------------------
for (const [porque, son, ids] of [
  ['clavado a la fachada', 'metal', 'ac_unit_01 mailbox_wall_01 satellite_dish_01 wall_lantern_01 wall_lantern_forja_01 laundry_line_01 cable_bundle_2m_01'],
  ['clavado a la fachada', 'plastic', 'meter_box_01'],
  ['anclado al suelo', 'metal', 'bollard_iron_01 street_lamp_01 sign_stop_01 phone_booth_01 litter_bin_01 tv_antenna_01'],
  ['anclado al suelo', 'wood', 'bench_park_01'],
  ['pesa más de 100 kg o cierra el paso: es parapeto y los soldados cuentan con él', 'metal', 'car_hatch_01 car_sedan_01 car_wreck_burned_01 van_delivery_01 scooter_01 skip_rubble_01 concrete_mixer_01 fence_panel_01'],
  ['pesa más de 100 kg o cierra el paso: es parapeto y los soldados cuentan con él', 'concrete', 'jersey_barrier_01 planter_concrete_01'],
  ['pesa más de 100 kg o cierra el paso: es parapeto y los soldados cuentan con él', 'plastic', 'bin_container_blue bin_container_green bin_container_yellow igloo_glass_01'],
  ['varias cosas en un solo modelo: moverlo entero cantaría', 'dirt', 'cement_sacks_01'],
  ['varias cosas en un solo modelo: moverlo entero cantaría', 'fabric', 'tire_stack_01'],
  ['varias cosas en un solo modelo: moverlo entero cantaría', 'wood', 'cardboard_boxes_01'],
  ['mueble grande, uno en el mapa', 'fabric', 'sofa_old_01 armchair_old_01'],
  ['pie de 35 kg y lona abierta: volcado taparía media terraza', 'fabric', 'parasol_01'],
  ['tela que cuelga: se atraviesa', 'fabric', 'door_curtain_01'],
  ['planta con raíz', 'grass', 'agave_01 bougainvillea_wall_02 canna_01 dry_shrub_01 dry_shrub_02 esparto_01 grapevine_wall_02 grass_tuft_01 grass_tuft_02 prickly_pear_02 weed_tuft_01'],
  ['planta de un macetero que es parte del mapa', 'grass', 'shrub_planter_05x15 shrub_planter_08x08 shrub_planter_10x10 shrub_planter_16x16 shrub_planter_22x12 shrub_planter_24x12 shrub_pot_045'],
  ['árbol', 'wood', 'almond_tree_01 almond_tree_02 fig_tree_01 mulberry_tree_01 olive_tree_01 olive_tree_02 orange_tree_01 orange_tree_02 orange_tree_03 pine_tree_01 pine_tree_02 plaza_tree_01 plaza_tree_02'],
]) for (const id of ids.split(' ')) FICHAS[id] = F(son, porque);

/** m a los que una granada de mano (7 m de radio) parte lo frágil que tenga a la vista. Las mayores, en proporción. */
export const ROMPE_GRANADA = 4.5;

/** Empuje de cada bala, o de cada perdigón (N·s): su peso por su velocidad. */
export const EMPUJE_BALA = { toro_ar: 3.6, chispa_smg: 2.9, bravo_pistol: 2.9, trueno_sg: 1.4, halcon_sr: 12 };
