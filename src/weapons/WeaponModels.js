// Modelos de armas en 1ª persona.
// 1) Si public/assets/weapons/weapons_manifest.json incluye el arma, se carga su GLB
//    (contrato: docs/assets/WEAPONS.md; nodos Muzzle, ADS, Eject, LeftHand, Mag, Bolt, Pump, Arms/Arm_R/Arm_L;
//    cañón hacia −Z, origen en la empuñadura).
// 2) Si no, se construye un modelo procedural provisional con los MISMOS nodos.
// Si el GLB no trae brazos, se añaden brazos procedurales (guantes + mangas).
import * as THREE from 'three/webgpu';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { applyArmsMaterial, applyWeaponMaterials } from './weaponMaterials.js';
import { descarga } from '../core/descarga.js';

const BASE = (import.meta.env && import.meta.env.BASE_URL) || '/';
const MANIFEST_URL = `${BASE}assets/weapons/weapons_manifest.json`;
export const NODE_NAMES = ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Mag', 'Bolt', 'Pump', 'Arms', 'Arm_R', 'Arm_L', 'Slide', 'Trigger', 'Sight', 'Reticle', 'Lens', 'ChargingHandle', 'Shell'];

let _manifest = null;
let _manifestPromise = null;

export async function loadManifest(force = false) {
  if (_manifest && !force) return _manifest;
  if (_manifestPromise && !force) return _manifestPromise;
  _manifestPromise = descarga(`${MANIFEST_URL}?t=${Date.now()}`, 'json')
    .catch((e) => {
      if (!e.corte) return {};
      _manifestPromise = null; // se ha cortado la red: la próxima vez se vuelve a pedir
      throw e;
    })
    .then((m) => {
      _manifest = m || {};
      return _manifest;
    });
  return _manifestPromise;
}

// ------------------------------------------------------------------------------------------------
// Materiales compartidos de los modelos provisionales

let _mats = null;
function mats() {
  if (_mats) return _mats;
  const std = (o) => new THREE.MeshStandardMaterial(o);
  _mats = {
    polymer: std({ color: 0x1a1b1d, roughness: 0.62, metalness: 0.05 }),
    polymerTan: std({ color: 0x7d6a4f, roughness: 0.7, metalness: 0.02 }),
    polymerOd: std({ color: 0x4a4c3a, roughness: 0.7, metalness: 0.02 }),
    metal: std({ color: 0x2a2c2f, roughness: 0.36, metalness: 0.85 }),
    metalDark: std({ color: 0x161719, roughness: 0.42, metalness: 0.8 }),
    metalWorn: std({ color: 0x55585c, roughness: 0.3, metalness: 0.9 }),
    wood: std({ color: 0x6b3f22, roughness: 0.55, metalness: 0.0 }),
    rubber: std({ color: 0x0e0e0f, roughness: 0.85, metalness: 0.0 }),
    glass: std({ color: 0x0b1620, roughness: 0.05, metalness: 0.6, transparent: true, opacity: 0.55 }),
    lensCoat: std({ color: 0x10202a, roughness: 0.08, metalness: 0.9, emissive: 0x05121a }),
    redDot: std({ color: 0x000000, emissive: new THREE.Color(14, 0.6, 0.35), roughness: 1 }),
    holo: std({ color: 0x000000, emissive: new THREE.Color(9, 1.2, 0.5), roughness: 1, transparent: true, opacity: 0.95 }),
    tritium: std({ color: 0x000000, emissive: new THREE.Color(0.4, 3.0, 0.6), roughness: 1 }),
    glove: std({ color: 0x6f604b, roughness: 0.82, metalness: 0.0 }),
    gloveKnuckle: std({ color: 0x3b342b, roughness: 0.62, metalness: 0.0 }),
    sleeve: std({ color: 0x4d5040, roughness: 0.93, metalness: 0.0 }),
    sleeveDark: std({ color: 0x383a29, roughness: 0.95, metalness: 0.0 }),
    skin: std({ color: 0xa8775a, roughness: 0.62, metalness: 0.0 }),
    armband: std({ color: 0x2f6bff, roughness: 0.7, metalness: 0.0, emissive: 0x061230 }),
    grenade: std({ color: 0x3f4630, roughness: 0.62, metalness: 0.15 }),
    blade: std({ color: 0x7d8186, roughness: 0.38, metalness: 1.0 }),
    brass: std({ color: 0xc9a04a, roughness: 0.3, metalness: 1.0 }),
  };
  return _mats;
}

let _armsTeam = 'A'; // bando de los brazos de primera persona (setArmsTeam)

/** Ajusta el color del brazalete (equipo). Con `team` ('A' | 'B') fija también la tela de los brazos. */
export function setArmbandColor(hex, team) {
  mats().armband.color.set(hex);
  // WeaponSystem pasa color y bando; quien solo pase el color (laboratorios) lo deduce del naranja del bando B
  setArmsTeam(team ?? (String(hex).toLowerCase() === '#ff6a2a' ? 'B' : 'A'));
}

/**
 * Bando del jugador para los brazos de primera persona ('A' | 'B'; cualquier otro valor = 'A'): la manga y los
 * guantes son los del uniforme de su bando (WEAPONS.md §4). Llamar antes de cargar los modelos.
 */
export function setArmsTeam(team) {
  _armsTeam = team === 'B' ? 'B' : 'A';
}

// ------------------------------------------------------------------------------------------------
// Ayudantes de construcción

function rbox(w, h, d, r = 0.003) {
  const rr = Math.min(r, w * 0.45, h * 0.45, d * 0.45);
  return new RoundedBoxGeometry(w, h, d, 2, rr);
}

function add(parent, geo, mat, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, name) {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.rotation.set(rx, ry, rz);
  if (name) m.name = name;
  parent.add(m);
  return m;
}

function node(parent, name, x = 0, y = 0, z = 0) {
  const g = new THREE.Group();
  g.name = name;
  g.position.set(x, y, z);
  parent.add(g);
  return g;
}

/** Cilindro a lo largo de Z. */
function cylZ(r1, r2, len, seg = 16) {
  return new THREE.CylinderGeometry(r2, r1, len, seg).rotateX(-Math.PI / 2);
}

const D = THREE.MathUtils.degToRad;

// ------------------------------------------------------------------------------------------------
// Modelos procedurales

function buildToro() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'toro_ar';
  // receptor inferior + superior
  add(root, rbox(0.048, 0.05, 0.3, 0.004), M.metal, 0, 0.022, -0.1);
  add(root, rbox(0.05, 0.034, 0.4, 0.004), M.metal, 0, 0.063, -0.13);
  add(root, rbox(0.03, 0.008, 0.38, 0.002), M.metalDark, 0, 0.083, -0.14); // raíl
  for (let i = 0; i < 16; i++) add(root, rbox(0.032, 0.004, 0.012, 0.001), M.metalDark, 0, 0.089, -0.31 + i * 0.022);
  // guardamanos
  const hg = add(root, rbox(0.056, 0.058, 0.3, 0.008), M.polymer, 0, 0.045, -0.47);
  void hg;
  for (let i = 0; i < 5; i++) add(root, rbox(0.058, 0.012, 0.035, 0.003), M.metalDark, 0, 0.045, -0.37 - i * 0.05);
  // cañón y bocacha
  add(root, cylZ(0.0085, 0.0085, 0.2), M.metalDark, 0, 0.05, -0.71);
  add(root, cylZ(0.013, 0.012, 0.055, 12), M.metalDark, 0, 0.05, -0.835);
  for (let i = 0; i < 3; i++) add(root, rbox(0.004, 0.026, 0.008, 0.001), M.metal, 0, 0.05, -0.82 - i * 0.012);
  // empuñadura (inclinada)
  add(root, rbox(0.03, 0.11, 0.046, 0.008), M.polymer, 0, -0.045, 0.018, D(16), 0, 0);
  // guardamonte y gatillo
  add(root, rbox(0.012, 0.004, 0.06, 0.001), M.metalDark, 0, -0.012, -0.045);
  add(root, rbox(0.006, 0.02, 0.006, 0.001), M.metalWorn, 0, -0.004, -0.035, D(-15), 0, 0, 'Trigger');
  // culata
  add(root, rbox(0.042, 0.06, 0.2, 0.008), M.polymer, 0, 0.03, 0.17);
  add(root, rbox(0.044, 0.09, 0.05, 0.01), M.polymer, 0, 0.02, 0.27);
  add(root, rbox(0.046, 0.094, 0.014, 0.004), M.rubber, 0, 0.02, 0.298);
  // cargador (nodo Mag con pivote arriba, en el brocal)
  const mag = node(root, 'Mag', 0, -0.003, -0.15);
  add(mag, rbox(0.026, 0.13, 0.068, 0.004), M.polymerTan, 0, -0.06, -0.004, D(-12), 0, 0);
  add(mag, rbox(0.03, 0.012, 0.074, 0.003), M.polymer, 0, -0.125, -0.018, D(-12), 0, 0);
  // brocal
  add(root, rbox(0.034, 0.03, 0.08, 0.004), M.metal, 0, -0.005, -0.15);
  // palanca de carga / cerrojo (Bolt) a la derecha
  const bolt = node(root, 'Bolt', 0.027, 0.062, -0.04);
  add(bolt, rbox(0.012, 0.012, 0.03, 0.003), M.metalWorn, 0.004, 0, 0);
  // ventana de expulsión
  add(root, rbox(0.002, 0.016, 0.05, 0.0008), M.metalDark, 0.0255, 0.05, -0.06);
  // mira de punto rojo
  add(root, rbox(0.03, 0.014, 0.06, 0.003), M.metalDark, 0, 0.093, -0.12);
  const hous = add(root, cylZ(0.019, 0.019, 0.05, 20), M.metal, 0, 0.122, -0.12);
  void hous;
  add(root, new THREE.CircleGeometry(0.0165, 24), M.glass, 0, 0.122, -0.0945);
  add(root, new THREE.CircleGeometry(0.0165, 24).rotateY(Math.PI), M.lensCoat, 0, 0.122, -0.1455);
  add(root, new THREE.SphereGeometry(0.00065, 8, 6), M.redDot, 0, 0.122, -0.12, 0, 0, 0, 'Reticle');
  add(root, rbox(0.012, 0.012, 0.016, 0.002), M.metal, 0.021, 0.122, -0.12); // dial
  // nodos del contrato
  node(root, 'Muzzle', 0, 0.05, -0.865);
  node(root, 'ADS', 0, 0.122, 0.085);
  node(root, 'Eject', 0.03, 0.05, -0.06);
  node(root, 'LeftHand', 0, 0.004, -0.46);
  return root;
}

function buildChispa() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'chispa_smg';
  add(root, rbox(0.044, 0.07, 0.29, 0.006), M.polymerOd, 0, 0.035, -0.08);
  add(root, rbox(0.026, 0.008, 0.2, 0.002), M.metalDark, 0, 0.074, -0.08);
  add(root, cylZ(0.019, 0.019, 0.13, 16), M.metal, 0, 0.045, -0.29);
  for (let i = 0; i < 4; i++) add(root, rbox(0.04, 0.006, 0.014, 0.002), M.metalDark, 0, 0.045, -0.25 - i * 0.025, 0, 0, 0);
  add(root, cylZ(0.0075, 0.0075, 0.06), M.metalDark, 0, 0.045, -0.38);
  add(root, rbox(0.03, 0.105, 0.045, 0.008), M.polymer, 0, -0.045, 0.016, D(14), 0, 0);
  add(root, rbox(0.012, 0.004, 0.055, 0.001), M.metalDark, 0, -0.012, -0.04);
  add(root, rbox(0.006, 0.018, 0.006, 0.001), M.metalWorn, 0, -0.003, -0.032, D(-15), 0, 0, 'Trigger');
  // tope de mano delantero
  add(root, rbox(0.02, 0.05, 0.02, 0.004), M.polymer, 0, -0.008, -0.22);
  // culata plegable (varillas)
  add(root, rbox(0.008, 0.008, 0.22, 0.002), M.metalDark, 0.016, 0.04, 0.17);
  add(root, rbox(0.008, 0.008, 0.22, 0.002), M.metalDark, -0.016, 0.04, 0.17);
  add(root, rbox(0.044, 0.07, 0.012, 0.003), M.rubber, 0, 0.03, 0.28);
  // cargador recto largo
  const mag = node(root, 'Mag', 0, -0.0, -0.1);
  add(mag, rbox(0.024, 0.17, 0.036, 0.003), M.metal, 0, -0.085, 0);
  add(mag, rbox(0.028, 0.01, 0.04, 0.002), M.polymer, 0, -0.172, 0);
  add(root, rbox(0.03, 0.03, 0.046, 0.004), M.polymerOd, 0, -0.008, -0.1);
  const bolt = node(root, 'Bolt', -0.025, 0.06, -0.12);
  add(bolt, rbox(0.012, 0.01, 0.022, 0.002), M.metalWorn, -0.004, 0, 0);
  // mira holográfica
  add(root, rbox(0.036, 0.012, 0.06, 0.003), M.metalDark, 0, 0.083, -0.08);
  add(root, rbox(0.004, 0.04, 0.05, 0.0015), M.metalDark, 0.017, 0.105, -0.08);
  add(root, rbox(0.004, 0.04, 0.05, 0.0015), M.metalDark, -0.017, 0.105, -0.08);
  add(root, rbox(0.038, 0.005, 0.05, 0.0015), M.metalDark, 0, 0.127, -0.08);
  add(root, new THREE.PlaneGeometry(0.03, 0.036), M.glass, 0, 0.106, -0.06);
  const ring = new THREE.RingGeometry(0.0026, 0.0032, 28);
  add(root, ring, M.holo, 0, 0.11, -0.08, 0, 0, 0, 'Reticle');
  add(root, new THREE.CircleGeometry(0.0006, 10), M.holo, 0, 0.11, -0.0799);
  node(root, 'Muzzle', 0, 0.045, -0.41);
  node(root, 'ADS', 0, 0.11, 0.09);
  node(root, 'Eject', 0.026, 0.05, -0.08);
  node(root, 'LeftHand', 0, 0.012, -0.28);
  return root;
}

function buildBravo() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'bravo_pistol';
  const slide = node(root, 'Bolt', 0, 0, 0); // la corredera es el "Bolt"
  add(slide, rbox(0.03, 0.033, 0.195, 0.004), M.metal, 0, 0.042, -0.072);
  for (let i = 0; i < 6; i++) add(slide, rbox(0.031, 0.022, 0.003, 0.0008), M.metalDark, 0, 0.042, 0.005 - i * 0.006);
  add(slide, rbox(0.004, 0.007, 0.004, 0.001), M.metalDark, 0, 0.062, -0.162); // punto de mira
  add(slide, new THREE.SphereGeometry(0.0012, 8, 6), M.tritium, 0, 0.0645, -0.1595);
  add(slide, rbox(0.012, 0.007, 0.006, 0.001), M.metalDark, 0, 0.062, 0.016); // alza
  add(slide, rbox(0.002, 0.0016, 0.002, 0.0004), M.tritium, 0.0042, 0.064, 0.0195);
  add(slide, rbox(0.002, 0.0016, 0.002, 0.0004), M.tritium, -0.0042, 0.064, 0.0195);
  add(root, rbox(0.028, 0.024, 0.16, 0.004), M.polymer, 0, 0.014, -0.065);
  add(root, cylZ(0.006, 0.006, 0.01), M.metalDark, 0, 0.045, -0.172);
  add(root, rbox(0.03, 0.11, 0.05, 0.008), M.polymer, 0, -0.044, 0.016, D(18), 0, 0);
  add(root, rbox(0.012, 0.004, 0.05, 0.001), M.polymer, 0, -0.01, -0.035);
  add(root, rbox(0.006, 0.016, 0.006, 0.001), M.metalWorn, 0, -0.0, -0.028, D(-12), 0, 0, 'Trigger');
  const mag = node(root, 'Mag', 0, -0.03, 0.02);
  add(mag, rbox(0.024, 0.09, 0.034, 0.003), M.metalDark, 0, -0.035, 0, D(18), 0, 0);
  add(mag, rbox(0.03, 0.01, 0.048, 0.003), M.polymer, 0, -0.08, 0.015, D(18), 0, 0);
  node(root, 'Muzzle', 0, 0.045, -0.178);
  node(root, 'ADS', 0, 0.0645, 0.21);
  node(root, 'Eject', 0.02, 0.05, -0.04);
  node(root, 'LeftHand', -0.03, -0.045, 0.012);
  return root;
}

function buildTrueno() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'trueno_sg';
  add(root, rbox(0.05, 0.072, 0.24, 0.006), M.metal, 0, 0.034, -0.07);
  add(root, cylZ(0.0125, 0.0125, 0.52, 16), M.metalDark, 0, 0.058, -0.45);
  add(root, cylZ(0.011, 0.011, 0.42, 14), M.metal, 0, 0.026, -0.4);
  add(root, cylZ(0.013, 0.013, 0.02, 14), M.metalDark, 0, 0.026, -0.61);
  // punto de mira (poste con tritio) y alza de anillo fantasma
  add(root, rbox(0.004, 0.02, 0.005, 0.001), M.metalDark, 0, 0.08, -0.69);
  add(root, new THREE.SphereGeometry(0.0016, 8, 6), M.tritium, 0, 0.0885, -0.6875);
  add(root, rbox(0.032, 0.006, 0.024, 0.002), M.metalDark, 0, 0.073, 0.0);
  add(root, rbox(0.004, 0.026, 0.012, 0.001), M.metalDark, 0.0125, 0.086, 0.0);
  add(root, rbox(0.004, 0.026, 0.012, 0.001), M.metalDark, -0.0125, 0.086, 0.0);
  add(root, rbox(0.006, 0.01, 0.01, 0.001), M.metalDark, 0, 0.079, 0.0);
  add(root, new THREE.TorusGeometry(0.0068, 0.0017, 8, 20), M.metalDark, 0, 0.09, 0.0);
  add(root, rbox(0.006, 0.004, 0.1, 0.001), M.metalDark, 0, 0.072, -0.05);
  // corredera (Pump)
  const pump = node(root, 'Pump', 0, 0.026, -0.36);
  add(pump, rbox(0.054, 0.052, 0.17, 0.012), M.polymer, 0, 0, 0);
  for (let i = 0; i < 6; i++) add(pump, rbox(0.056, 0.004, 0.012, 0.001), M.rubber, 0, -0.012 + (i % 2) * 0.02, -0.06 + Math.floor(i / 2) * 0.05);
  // culata de madera con empuñadura
  add(root, rbox(0.04, 0.07, 0.12, 0.01), M.wood, 0, -0.015, 0.07, D(14), 0, 0);
  add(root, rbox(0.044, 0.08, 0.2, 0.012), M.wood, 0, 0.0, 0.2, D(4), 0, 0);
  add(root, rbox(0.046, 0.092, 0.016, 0.004), M.rubber, 0, -0.002, 0.305);
  add(root, rbox(0.03, 0.1, 0.04, 0.008), M.wood, 0, -0.045, 0.012, D(20), 0, 0);
  add(root, rbox(0.012, 0.004, 0.06, 0.001), M.metalDark, 0, -0.008, -0.04);
  add(root, rbox(0.006, 0.018, 0.006, 0.001), M.metalWorn, 0, 0.0, -0.03, D(-15), 0, 0, 'Trigger');
  const bolt = node(root, 'Bolt', 0.024, 0.045, -0.06);
  add(bolt, rbox(0.003, 0.02, 0.06, 0.001), M.metalWorn, 0, 0, 0);
  // cartucho visible en la ventana de carga (Mag = cartucho que se inserta)
  const mag = node(root, 'Mag', 0, -0.006, -0.08);
  const shell = add(mag, cylZ(0.0105, 0.0105, 0.07, 12), new THREE.MeshStandardMaterial({ color: 0x8a1410, roughness: 0.5 }), 0, 0, 0.0);
  add(shell, cylZ(0.011, 0.011, 0.016, 12), M.brass, 0, 0, 0.034);
  mag.visible = false;
  node(root, 'Muzzle', 0, 0.058, -0.715);
  node(root, 'ADS', 0, 0.09, 0.25);
  node(root, 'Eject', 0.027, 0.045, -0.06);
  node(root, 'LeftHand', 0, 0.002, -0.36);
  return root;
}

function buildHalcon() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'halcon_sr';
  // chasis / culata
  add(root, rbox(0.056, 0.06, 0.48, 0.01), M.polymerTan, 0, 0.012, -0.16);
  add(root, rbox(0.05, 0.1, 0.2, 0.012), M.polymerTan, 0, 0.0, 0.17);
  add(root, rbox(0.05, 0.11, 0.016, 0.005), M.rubber, 0, -0.005, 0.276);
  add(root, rbox(0.036, 0.03, 0.12, 0.006), M.polymerTan, 0, 0.065, 0.17); // carrillera
  add(root, rbox(0.032, 0.105, 0.045, 0.008), M.polymer, 0, -0.045, 0.02, D(12), 0, 0);
  add(root, rbox(0.012, 0.004, 0.06, 0.001), M.metalDark, 0, -0.012, -0.04);
  add(root, rbox(0.006, 0.018, 0.006, 0.001), M.metalWorn, 0, -0.002, -0.03, D(-15), 0, 0, 'Trigger');
  // receptor y cañón
  add(root, cylZ(0.018, 0.018, 0.24, 16), M.metal, 0, 0.048, -0.04);
  add(root, cylZ(0.0135, 0.01, 0.62, 16), M.metalDark, 0, 0.048, -0.47);
  add(root, rbox(0.036, 0.03, 0.075, 0.004), M.metalDark, 0, 0.048, -0.815);
  for (let i = 0; i < 3; i++) add(root, rbox(0.038, 0.008, 0.008, 0.001), M.metal, 0, 0.048, -0.795 - i * 0.02);
  // cerrojo
  const bolt = node(root, 'Bolt', 0.02, 0.048, 0.04);
  add(bolt, cylZ(0.0035, 0.0035, 0.05, 8).rotateY(Math.PI / 2), M.metalWorn, 0.022, 0, 0);
  add(bolt, new THREE.SphereGeometry(0.009, 12, 10), M.metalDark, 0.048, -0.004, 0.004);
  // visor
  add(root, cylZ(0.0155, 0.0155, 0.3, 24), M.metalDark, 0, 0.112, -0.09);
  add(root, cylZ(0.0155, 0.026, 0.06, 24), M.metalDark, 0, 0.112, -0.27);
  add(root, cylZ(0.026, 0.026, 0.04, 24), M.metalDark, 0, 0.112, -0.32);
  add(root, cylZ(0.021, 0.0155, 0.05, 24), M.metalDark, 0, 0.112, 0.085);
  add(root, new THREE.CircleGeometry(0.024, 24).rotateY(Math.PI), M.lensCoat, 0, 0.112, -0.341);
  add(root, new THREE.CircleGeometry(0.019, 24), M.lensCoat, 0, 0.112, 0.111);
  add(root, new THREE.CylinderGeometry(0.011, 0.011, 0.025, 14), M.metal, 0, 0.137, -0.09);
  add(root, new THREE.CylinderGeometry(0.011, 0.011, 0.025, 14).rotateZ(Math.PI / 2), M.metal, 0.026, 0.112, -0.09);
  add(root, rbox(0.024, 0.03, 0.02, 0.003), M.metal, 0, 0.082, -0.18);
  add(root, rbox(0.024, 0.03, 0.02, 0.003), M.metal, 0, 0.082, 0.0);
  // cargador
  const mag = node(root, 'Mag', 0, -0.015, -0.09);
  add(mag, rbox(0.03, 0.06, 0.085, 0.004), M.metalDark, 0, -0.025, 0);
  // bípode plegado
  add(root, rbox(0.006, 0.006, 0.16, 0.002), M.metalDark, 0.014, -0.025, -0.38);
  add(root, rbox(0.006, 0.006, 0.16, 0.002), M.metalDark, -0.014, -0.025, -0.38);
  node(root, 'Muzzle', 0, 0.048, -0.86);
  node(root, 'ADS', 0, 0.112, 0.2);
  node(root, 'Eject', 0.026, 0.055, -0.02);
  node(root, 'LeftHand', 0, -0.012, -0.33);
  return root;
}

export function buildKnife() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'knife';
  const blade = new THREE.BufferGeometry();
  // hoja: perfil con punta, grosor 3 mm
  const L = 0.17, W = 0.028, T = 0.0016;
  const v = new Float32Array([
    -T, 0, 0, -T, W, 0, -T, W * 0.85, -L * 0.8, -T, W * 0.35, -L,
    T, 0, 0, T, W, 0, T, W * 0.85, -L * 0.8, T, W * 0.35, -L,
  ]);
  blade.setAttribute('position', new THREE.BufferAttribute(v, 3));
  blade.setIndex([0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 4, 7, 0, 7, 3, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 0, 1, 5, 0, 5, 4]);
  blade.computeVertexNormals();
  add(root, blade, M.blade, 0, -0.014, -0.06);
  add(root, rbox(0.012, 0.042, 0.012, 0.002), M.metalDark, 0, 0.0, -0.055);
  add(root, rbox(0.022, 0.028, 0.11, 0.008), M.rubber, 0, 0.0, 0.0);
  add(root, rbox(0.024, 0.03, 0.012, 0.004), M.metalDark, 0, 0.0, 0.058);
  return root;
}

export function buildGrenadeMesh() {
  const M = mats();
  const root = new THREE.Group();
  root.name = 'frag';
  const body = add(root, new THREE.SphereGeometry(0.032, 18, 14), M.grenade, 0, 0, 0);
  body.scale.set(1, 1.22, 1);
  for (let i = 0; i < 3; i++) add(root, new THREE.TorusGeometry(0.0325 - Math.abs(i - 1) * 0.006, 0.0012, 6, 24).rotateX(Math.PI / 2), M.grenade, 0, (i - 1) * 0.02, 0);
  add(root, new THREE.CylinderGeometry(0.011, 0.012, 0.018, 12), M.metal, 0, 0.044, 0);
  add(root, rbox(0.012, 0.075, 0.006, 0.002), M.metal, 0.014, 0.012, 0, 0, 0, D(-8), 'Spoon');
  const ring = add(root, new THREE.TorusGeometry(0.011, 0.0018, 6, 18), M.metalWorn, -0.016, 0.05, 0, 0, Math.PI / 2, 0, 'PinRing');
  void ring;
  return root;
}

// ------------------------------------------------------------------------------------------------
// Brazos procedurales
//
// Manos enguantadas que agarran de verdad: se mide la sección del guardamanos / empuñadura del modelo
// (sea GLB o provisional) y los dedos se colocan alrededor. Cada mano se fusiona en una malla por
// material (pocas llamadas de dibujo). Antebrazos cónicos con manga, puño del guante y brazalete del equipo.

const _pm = new THREE.Matrix4();
const _pq = new THREE.Quaternion();
const _pe = new THREE.Euler();
const _ps = new THREE.Vector3(1, 1, 1);
const _pp = new THREE.Vector3();
const _pa = new THREE.Vector3();
const _pb = new THREE.Vector3();
const _Y = new THREE.Vector3(0, 1, 0);

/** Lista de piezas (geometría ya transformada + material) con espejo opcional en X. */
class Parts {
  constructor(side = 1) {
    this.side = side;
    this.items = [];
    this.frame = null; // Matrix4 opcional aplicada después (marco de la empuñadura)
  }

  _push(g, mat) {
    if (this.frame) g.applyMatrix4(this.frame);
    this.items.push({ g, mat });
  }

  box(mat, w, h, d, r, x, y, z, rx = 0, ry = 0, rz = 0) {
    const s = this.side;
    const g = rbox(w, h, d, r);
    _pe.set(rx, ry * s, rz * s, 'XYZ');
    _pq.setFromEuler(_pe);
    _pm.compose(_pp.set(x * s, y, z), _pq, _ps);
    g.applyMatrix4(_pm);
    this._push(g, mat);
  }

  /** Cápsula entre dos puntos. */
  cap(mat, a, b, r) {
    const s = this.side;
    _pa.set(a[0] * s, a[1], a[2]);
    _pb.set(b[0] * s, b[1], b[2]);
    const len = _pa.distanceTo(_pb);
    const g = new THREE.CapsuleGeometry(r, Math.max(0.001, len), 3, 8);
    _pq.setFromUnitVectors(_Y, _pp.copy(_pb).sub(_pa).normalize());
    _pm.compose(_pp.copy(_pa).add(_pb).multiplyScalar(0.5), _pq, _ps);
    g.applyMatrix4(_pm);
    this._push(g, mat);
  }

  /** Dedo: cadena de cápsulas que se afinan. */
  finger(mat, pts, r) {
    for (let i = 0; i < pts.length - 1; i++) this.cap(mat, pts[i], pts[i + 1], r * (1 - i * 0.07));
  }

  build(name) {
    const byMat = new Map();
    for (const it of this.items) {
      if (!byMat.has(it.mat)) byMat.set(it.mat, []);
      // homogeneizar atributos para fusionar
      const g = it.g;
      for (const k of Object.keys(g.attributes)) if (k !== 'position' && k !== 'normal' && k !== 'uv') g.deleteAttribute(k);
      byMat.get(it.mat).push(g.index ? g.toNonIndexed() : g);
    }
    const grp = new THREE.Group();
    grp.name = name;
    for (const [mat, list] of byMat) {
      const merged = mergeGeometries(list, false);
      for (const g of list) g.dispose();
      if (!merged) continue;
      merged.computeBoundingSphere();
      const m = new THREE.Mesh(merged, mat);
      m.frustumCulled = false;
      grp.add(m);
    }
    return grp;
  }
}

/**
 * Sección del modelo en un tramo de Z (espacio de `root`): límites de los vértices de las mallas
 * (excluye cargador, brazos y piezas pequeñas sueltas). Devuelve { xmin, xmax, ymin, ymax } o null.
 */
export function measureSection(root, z, halfLen = 0.012, filter = null) {
  root.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const m = new THREE.Matrix4();
  const v = new THREE.Vector3();
  let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity, n = 0;
  root.traverse((o) => {
    if (!o.isMesh || !o.geometry?.attributes?.position) return;
    let p = o;
    while (p && p !== root) {
      if (/^(Mag|Arms|Arm_L|Arm_R|Lens|Reticle|Trigger)/i.test(p.name || '')) return;
      p = p.parent;
    }
    if (filter && !filter(o)) return;
    m.multiplyMatrices(inv, o.matrixWorld);
    const pos = o.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(m);
      if (Math.abs(v.z - z) > halfLen) continue;
      n++;
      if (v.x < xmin) xmin = v.x;
      if (v.x > xmax) xmax = v.x;
      if (v.y < ymin) ymin = v.y;
      if (v.y > ymax) ymax = v.y;
    }
  });
  return n > 2 ? { xmin, xmax, ymin, ymax } : null;
}

/** Igual pero por franja de Y (para la empuñadura): límites en X y Z. */
export function measureSectionY(root, y, halfLen = 0.008, zRange = [-0.12, 0.12]) {
  root.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const m = new THREE.Matrix4();
  const v = new THREE.Vector3();
  let xmin = Infinity, xmax = -Infinity, zmin = Infinity, zmax = -Infinity, n = 0;
  root.traverse((o) => {
    if (!o.isMesh || !o.geometry?.attributes?.position) return;
    let p = o;
    while (p && p !== root) {
      if (/^(Mag|Arms|Arm_L|Arm_R|Trigger)/i.test(p.name || '')) return;
      p = p.parent;
    }
    m.multiplyMatrices(inv, o.matrixWorld);
    const pos = o.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(m);
      if (Math.abs(v.y - y) > halfLen || v.z < zRange[0] || v.z > zRange[1]) continue;
      n++;
      if (v.x < xmin) xmin = v.x;
      if (v.x > xmax) xmax = v.x;
      if (v.z < zmin) zmin = v.z;
      if (v.z > zmax) zmax = v.z;
    }
  });
  return n > 2 ? { xmin, xmax, zmin, zmax } : null;
}

/**
 * Mano que empuña una pieza vertical (empuñadura de pistola, mango del cuchillo, granada).
 * Marco local: la pieza a lo largo de Y (arriba = +Y), delante = −Z, centro en el origen.
 * side = 1 mano derecha (palma a la derecha, dedos rodean por delante hasta la izquierda), −1 izquierda.
 * gw = semiancho (X), gd = semifondo (Z). trigger = punto del gatillo en el marco (o null).
 */
function gripHand(M, { side = 1, gw = 0.015, gd = 0.024, top = 0.035, trigger = null, frame = null, indexWrap = false } = {}) {
  const P = new Parts(side);
  P.frame = frame;
  const G = M.glove, K = M.gloveKnuckle;
  // palma (lado derecho + parte trasera)
  P.box(G, 0.026, 0.088, 0.066, 0.012, gw + 0.012, -0.006, 0.006, 0, 0, 0);
  P.box(G, 0.036, 0.07, 0.03, 0.012, gw * 0.4 + 0.006, -0.008, gd + 0.006, 0, 0.25, 0); // talón de la mano detrás
  // dorso / nudillos (lado derecho, delante)
  P.box(K, 0.018, 0.07, 0.022, 0.008, gw + 0.018, -0.012, -gd + 0.006, 0, 0, 0);
  // membrana pulgar-índice arriba detrás
  P.box(G, 0.04, 0.028, 0.034, 0.012, 0.004, top - 0.004, gd - 0.002, 0.2, 0, 0);
  // dedos corazón, anular, meñique: rodean la empuñadura por delante hasta el lado contrario
  const ys = [top - 0.024, top - 0.044, top - 0.063];
  const rs = [0.0088, 0.0084, 0.0076];
  for (let i = 0; i < 3; i++) {
    const y = ys[i];
    const r = rs[i];
    const ext = 1 - i * 0.12;
    P.finger(G, [
      [gw + 0.012, y, -gd + 0.012],
      [gw * 0.6, y - 0.002, -gd - r * 0.9],
      [-gw * 0.6, y - 0.003, -gd - r * 0.8],
      [-gw - r * 0.7, y - 0.004, -gd + 0.016 * ext],
      [-gw - r * 0.6, y - 0.004, -gd + 0.03 * ext],
    ], r);
  }
  // índice: al gatillo si lo hay; envolviendo (cuchillo, granada); o recto por el lateral
  if (indexWrap) {
    const y = top - 0.006;
    P.finger(G, [[gw + 0.012, y, -gd + 0.012], [gw * 0.6, y, -gd - 0.0085], [-gw * 0.6, y - 0.001, -gd - 0.008], [-gw - 0.006, y - 0.002, -gd + 0.018], [-gw - 0.005, y - 0.002, -gd + 0.032]], 0.0088);
  } else if (trigger) {
    const tx = trigger.x * side, ty = trigger.y, tz = trigger.z;
    P.finger(G, [
      [gw + 0.01, top - 0.006, -gd + 0.004],
      [gw * 0.5 + 0.004, (top + ty) * 0.5, (tz - gd) * 0.5 - 0.004],
      [tx + 0.004, ty + 0.002, tz - 0.002],
      [tx, ty - 0.012, tz + 0.006],
    ], 0.0088);
  } else {
    P.finger(G, [[gw + 0.01, top - 0.006, -gd + 0.004], [gw + 0.006, top - 0.004, -gd - 0.03], [gw + 0.005, top - 0.006, -gd - 0.05]], 0.0088);
  }
  // pulgar por el lado contrario, apuntando hacia delante
  P.finger(G, [
    [0.004, top - 0.004, gd - 0.006],
    [-gw - 0.006, top + 0.002, gd * 0.2],
    [-gw - 0.009, top + 0.004, -gd * 0.5],
    [-gw - 0.008, top + 0.004, -gd - 0.012],
  ], 0.0095);
  return P;
}

/**
 * Mano de apoyo bajo un guardamanos/corredera de sección (hw semiancho, hh alto) con el fondo en y = 0.
 * Pulgar por el lado izquierdo (visible), dedos rodeando el lado derecho hacia arriba.
 */
function supportHand(M, { hw = 0.021, hh = 0.06 } = {}) {
  const P = new Parts(1);
  const G = M.glove, K = M.gloveKnuckle;
  // palma bajo el guardamanos
  P.box(G, hw * 2 + 0.022, 0.024, 0.084, 0.011, -0.004, -0.014, 0.004, 0, 0, 0.12);
  // eminencia tenar por el lado izquierdo (abajo)
  P.box(G, 0.026, 0.046, 0.07, 0.012, -hw - 0.009, -0.004, 0.012, 0, 0, -0.22);
  // nudillos en la arista inferior derecha
  P.box(K, 0.018, 0.02, 0.082, 0.008, hw + 0.007, -0.012, 0.002, 0, 0, 0.5);
  // dedos por el lado derecho, hacia arriba
  const zs = [-0.031, -0.0105, 0.01, 0.029];
  const rs = [0.0086, 0.0088, 0.0084, 0.0076];
  const reach = Math.min(hh * 0.95, 0.058);
  for (let i = 0; i < 4; i++) {
    const z = zs[i];
    const r = rs[i];
    const k = i === 3 ? 0.82 : 1;
    P.finger(G, [
      [hw + 0.002, -0.013, z],
      [hw + r * 0.95, 0.008, z - 0.002],
      [hw + r * 0.9, reach * 0.62 * k, z - 0.003],
      [hw + r * 0.3, reach * 0.9 * k, z - 0.003],
    ], r);
  }
  // pulgar por el lado izquierdo, hacia delante
  P.finger(G, [
    [-hw - 0.012, 0.0, 0.03],
    [-hw - 0.01, 0.012, -0.012],
    [-hw - 0.0095, 0.016, -0.05],
    [-hw - 0.0085, 0.017, -0.072],
  ], 0.0098);
  return P;
}

/** Mano de apoyo de la pistola: envuelve la mano derecha desde la izquierda. */
function pistolSupportHand(M, { gw = 0.015, gd = 0.024, top = 0.035, frame = null } = {}) {
  const P = new Parts(1);
  P.frame = frame;
  const G = M.glove, K = M.gloveKnuckle;
  // palma sobre el lado izquierdo de la empuñadura (cubre las puntas de los dedos derechos)
  P.box(G, 0.026, 0.078, 0.07, 0.012, -gw - 0.028, -0.018, 0.004, 0, 0.12, 0);
  P.box(K, 0.018, 0.05, 0.022, 0.008, -gw - 0.03, -0.028, -gd - 0.012, 0, 0.6, 0);
  // dedos por delante, sobre los dedos de la mano derecha
  const ys = [top - 0.03, top - 0.049, top - 0.066, top - 0.082];
  for (let i = 0; i < 4; i++) {
    const y = ys[i];
    const r = i === 3 ? 0.0076 : 0.0086;
    P.finger(G, [
      [-gw - 0.022, y, -gd - 0.006],
      [-gw * 0.2, y - 0.002, -gd - 0.026],
      [gw + 0.004, y - 0.003, -gd - 0.022],
      [gw + 0.018, y - 0.004, -gd - 0.004],
    ], r);
  }
  // pulgar hacia delante por el lado izquierdo del armazón
  P.finger(G, [
    [-gw - 0.026, top - 0.012, 0.0],
    [-gw - 0.016, top + 0.002, -gd - 0.01],
    [-gw - 0.012, top + 0.006, -gd - 0.045],
    [-gw - 0.011, top + 0.007, -gd - 0.068],
  ], 0.0096);
  return P;
}

function buildForearm(M, { len = 0.42, armband = false, wristR = 0.031 } = {}) {
  // antebrazo a lo largo de +Z local (desde la muñeca hacia el codo)
  const g = new THREE.Group();
  g.name = 'forearm';
  add(g, cylZ(wristR + 0.003, wristR, 0.07, 14), M.glove, 0, 0, 0.035); // puño del guante
  add(g, cylZ(wristR + 0.011, wristR + 0.009, 0.03, 16), M.sleeveDark, 0, 0, 0.072); // vuelta de la manga
  add(g, cylZ(wristR + 0.021, wristR + 0.008, len, 16), M.sleeve, 0, 0, 0.08 + len / 2);
  if (armband) add(g, cylZ(wristR + 0.0195, wristR + 0.0175, 0.045, 16), M.armband, 0, 0, 0.08 + len * 0.62);
  return g;
}

/**
 * Brazos provisionales. Arm_R: mano en la empuñadura (origen del arma). Arm_L: mano en LeftHand.
 * Cada brazo tiene un antebrazo que apunta a un codo fijo (lookAt), para que al mover la mano
 * (recarga, corredera) el antebrazo la siga con naturalidad.
 * @param {THREE.Object3D} weaponRoot
 * @param {THREE.Vector3} leftHandPos punto LeftHand (espacio de weaponRoot)
 * @param {'rifle'|'pistol'|'knife'|'grenade'} kind
 * @param {object} [dims] { hw, yb, yt, gw, gd, gripTop, gripAngle, trigger }
 */
export function buildArms(weaponRoot, leftHandPos, kind = 'rifle', dims = {}) {
  const M = mats();
  const arms = new THREE.Group();
  arms.name = 'Arms';
  const gw = dims.gw ?? 0.015;
  const gd = dims.gd ?? 0.024;
  const top = dims.gripTop ?? 0.01;
  const ang = dims.gripAngle ?? D(-16);
  const gc = dims.gripCenter || new THREE.Vector3(0, -0.028, 0.008);
  const frame = new THREE.Matrix4().compose(gc, new THREE.Quaternion().setFromEuler(new THREE.Euler(ang, 0, 0)), new THREE.Vector3(1, 1, 1));
  const inv = new THREE.Matrix4().copy(frame).invert();

  if (kind === 'knife' || kind === 'grenade') {
    // una sola mano que empuña (cuchillo: derecha; granada: izquierda)
    const side = kind === 'knife' ? 1 : -1;
    const A = new THREE.Group();
    A.name = side > 0 ? 'Arm_R' : 'Arm_L';
    arms.add(A);
    const hand = gripHand(M, { side, gw, gd, top: top - gc.y, frame, indexWrap: true }).build(side > 0 ? 'handR' : 'handL');
    A.add(hand);
    const fore = buildForearm(M, { len: 0.44, armband: side < 0 });
    fore.position.copy(new THREE.Vector3((gw + 0.004) * side, -0.05, gd + 0.01).applyMatrix4(frame));
    A.add(fore);
    A.userData.forearm = fore;
    A.userData.elbow = new THREE.Vector3(0.12 * side, -0.24, 0.4);
    weaponRoot.add(arms);
    aimForearms(arms);
    return arms;
  }

  // ---- derecho (empuñadura)
  const R = new THREE.Group();
  R.name = 'Arm_R';
  arms.add(R);
  let trig = null;
  if (dims.trigger) trig = dims.trigger.clone().applyMatrix4(inv);
  const rh = gripHand(M, { side: 1, gw, gd, top: top - gc.y, trigger: trig, frame }).build('handR');
  R.add(rh);
  const foreR = buildForearm(M, { len: 0.42 });
  // muñeca: detrás y debajo de la empuñadura
  const wristR = new THREE.Vector3(gw + 0.004, -0.05, gd + 0.01).applyMatrix4(frame);
  foreR.position.copy(wristR);
  R.add(foreR);
  R.userData.forearm = foreR;
  R.userData.elbow = kind === 'pistol' ? new THREE.Vector3(0.12, -0.24, 0.4) : new THREE.Vector3(0.16, -0.3, 0.36);

  // ---- izquierdo
  const L = new THREE.Group();
  L.name = 'Arm_L';
  arms.add(L);
  L.position.copy(leftHandPos);
  let foreL;
  if (kind === 'pistol') {
    // la mano de apoyo se construye en el espacio del arma y se compensa la posición del nodo
    const ph = pistolSupportHand(M, { gw, gd, top: top - gc.y, frame }).build('handL');
    ph.position.copy(leftHandPos).negate();
    L.add(ph);
    foreL = buildForearm(M, { len: 0.45, armband: true });
    foreL.position.copy(new THREE.Vector3(-gw - 0.035, -0.055, gd + 0.005).applyMatrix4(frame)).sub(leftHandPos);
    L.userData.elbow = new THREE.Vector3(-0.16, -0.24, 0.4);
  } else {
    const hw = dims.hw ?? 0.022;
    const yb = dims.yb ?? leftHandPos.y - 0.025;
    const yt = dims.yt ?? leftHandPos.y + 0.03;
    const sh = supportHand(M, { hw, hh: yt - yb }).build('handL');
    sh.position.set(-leftHandPos.x, yb - leftHandPos.y, 0);
    L.add(sh);
    foreL = buildForearm(M, { len: 0.46, armband: true });
    foreL.position.set(-hw - 0.012 - leftHandPos.x, yb - leftHandPos.y - 0.02, 0.045);
    L.userData.elbow = new THREE.Vector3(-0.3, -0.26, 0.16 + leftHandPos.z * -0.25);
  }
  L.add(foreL);
  L.userData.forearm = foreL;
  weaponRoot.add(arms);
  aimForearms(arms);
  return arms;
}

const _tv = new THREE.Vector3();
const _tq = new THREE.Quaternion();
const _tm = new THREE.Matrix4();
const _up = new THREE.Vector3(0, 1, 0);
const _zero = new THREE.Vector3(0, 0, 0);

/** Orienta cada antebrazo procedural hacia su codo (en el espacio del arma). */
export function aimForearms(arms) {
  for (const arm of arms.children) {
    const fore = arm.userData.forearm;
    const elbow = arm.userData.elbow;
    if (!fore || !elbow) continue;
    // codo en el espacio del brazo
    _tv.copy(elbow).sub(arm.position).sub(fore.position);
    const len = _tv.length();
    if (len < 1e-4) continue;
    _tv.divideScalar(len).negate();
    // +Z local del antebrazo → dirección al codo
    _tm.lookAt(_zero, _tv, _up);
    _tq.setFromRotationMatrix(_tm);
    fore.quaternion.copy(_tq);
  }
}

// ------------------------------------------------------------------------------------------------

const BUILDERS = {
  toro_ar: buildToro,
  chispa_smg: buildChispa,
  bravo_pistol: buildBravo,
  trueno_sg: buildTrueno,
  halcon_sr: buildHalcon,
};

function findNode(root, name) {
  let found = root.getObjectByName(name);
  if (found) return found;
  const low = name.toLowerCase();
  root.traverse((o) => {
    if (found) return;
    const n = (o.name || '').toLowerCase();
    if (n === low || n.startsWith(low + '.') || n.startsWith(low + '_') || n.endsWith('_' + low)) found = o;
  });
  return found || null;
}

/** Prepara las mallas para el viewmodel. */
// Brazos: las texturas 4K de M_arms viven UNA sola vez en assets/weapons/arms.glb (WEAPONS.md §4). Los GLB de las
// armas traen M_arms sin texturas, así no se descargan ni se suben a la GPU una vez por arma. Hay un juego por
// bando (misma geometría, normal y ORM; cambia el color): arms.glb = bando A, arms_b.glb = bando B. Solo se carga
// el del bando del jugador (setArmsTeam).
const _armsMat = {};
function sharedArmsMaterial(engine) {
  const team = _armsTeam;
  const file = team === 'B' ? 'arms_b.glb' : 'arms.glb';
  _armsMat[team] ??= engine.assets.gltf(`${BASE}assets/weapons/${file}`).then((g) => {
    let m = null;
    (g.scene || g).traverse((o) => { if (!m && o.isMesh && o.material?.name === 'M_arms') m = o.material; });
    return m;
  }).catch((e) => {
    console.warn(`[weapons] no se pudo cargar ${file}: brazos sin textura`, e);
    if (e.corte) delete _armsMat[team];
    return null;
  });
  return _armsMat[team];
}

async function applySharedArms(engine, root) {
  const list = [];
  root.traverse((o) => { if (o.isMesh && o.material?.name === 'M_arms' && !o.material.map) list.push(o); });
  if (!list.length || !engine?.assets?.gltf) return;
  const m = await sharedArmsMaterial(engine);
  if (!m) return;
  for (const o of list) o.material = m;
  await applyArmsMaterial(engine, list);
}

/**
 * Mano con gestos (docs/assets/WEAPONS.md §4.2): la malla del GLB es la mano sujetando el arma; con sus pesos y las
 * articulaciones de extras.piel se monta aquí un esqueleto colgado del propio nodo, cuya postura cero es esa. Deja en el
 * nodo `gestures`: { nombre: { pos: palma en el arma, quat: giro de la mano, q: [giro de cada hueso] } }.
 */
const HAND_PARENT = [-1, 0, 0, 2, 3, 0, 5, 6, 0, 8, 9, 0, 11, 12, 0, 14, 15]; // muñeca, antebrazo, 4 dedos × 3, pulgar × 3
const _v3 = new THREE.Vector3();
function skinArm(o) {
  const d = o?.userData.piel;
  if (!d || !o.isMesh || !o.geometry.attributes.skinIndex) return;
  const m = THREE.Mesh.prototype.copy.call(new THREE.SkinnedMesh(o.geometry, o.material), o, false);
  const bones = d.centro.map((c, i) => {
    const b = new THREE.Bone();
    const p = HAND_PARENT[i];
    b.position.fromArray(c);
    if (p >= 0) b.position.sub(_v3.fromArray(d.centro[p]));
    return b;
  });
  bones.forEach((b, i) => (i ? bones[HAND_PARENT[i]] : m).add(b));
  const parent = o.parent;
  o.removeFromParent();
  parent.add(m);
  m.updateWorldMatrix(true, true);
  m.bind(new THREE.Skeleton(bones));
  m.gestures = {};
  for (const k in d.gestos) {
    const g = d.gestos[k];
    m.gestures[k] = { pos: new THREE.Vector3(...g.pos), quat: new THREE.Quaternion(...g.giro), q: g.q.map((q) => new THREE.Quaternion(...q)) };
  }
}
function prepareMeshes(root) {
  root.traverse((o) => {
    if (o.isMesh) {
      o.frustumCulled = false;
      o.castShadow = o.receiveShadow = ![].concat(o.material).some((m) => m?.transparent); // sombra propia (Engine.vmSun)
    }
  });
}

/** Mide guardamanos y empuñadura del modelo para colocar las manos (con valores seguros). */
function measureGrips(root, nodes, lh, def) {
  const dims = {};
  const cl = (v, a, b) => Math.max(a, Math.min(b, v));
  // guardamanos / corredera en el punto de la mano izquierda
  if (def.class !== 'pistol') {
    const sec = measureSection(root, lh.z, 0.014);
    if (sec) {
      dims.hw = cl(Math.max(-sec.xmin, sec.xmax), 0.012, 0.035);
      dims.yb = cl(sec.ymin, lh.y - 0.07, lh.y + 0.005);
      dims.yt = cl(sec.ymax, dims.yb + 0.02, dims.yb + 0.09);
    }
  }
  // empuñadura: dos franjas para sacar centro, fondo y ángulo
  const a = measureSectionY(root, -0.025, 0.006, [-0.07, 0.09]);
  const b = measureSectionY(root, -0.05, 0.006, [-0.07, 0.11]);
  if (a && b) {
    const za = (a.zmin + a.zmax) / 2, zb = (b.zmin + b.zmax) / 2;
    dims.gw = cl(Math.max(-a.xmin, a.xmax), 0.01, 0.024);
    dims.gd = cl((a.zmax - a.zmin) / 2, 0.016, 0.034);
    const slope = (zb - za) / (-0.025 + 0.05); // dz por metro bajando
    dims.gripAngle = -Math.atan(cl(slope, -0.1, 0.6));
    dims.gripCenter = new THREE.Vector3(0, -0.03, za + (zb - za) * 0.2);
  }
  dims.gripTop = 0.012;
  if (nodes.Trigger) {
    const t = nodes.Trigger.getWorldPosition(new THREE.Vector3());
    root.worldToLocal(t);
    // el gatillo del GLB cuelga de su pivote; apuntamos a la parte baja de la hoja
    const tb = new THREE.Box3().setFromObject(nodes.Trigger);
    if (!tb.isEmpty()) {
      const c = tb.getCenter(new THREE.Vector3());
      root.worldToLocal(c);
      t.set(0, c.y - 0.004, c.z - 0.002);
    }
    dims.trigger = t;
  }
  return dims;
}

/**
 * Carga (o construye) el modelo de un arma.
 * @returns {Promise<{ id, root, nodes, rest, source, hasArms, arms }>}
 */
export async function loadWeaponModel(engine, def) {
  const id = def.model || def.id;
  const manifest = await loadManifest();
  let root = null;
  let source = 'procedural';
  const entry = manifest[id];
  if (entry && entry.file && engine?.assets?.gltf) {
    try {
      const url = `${BASE}assets/weapons/${entry.file}`;
      const gltf = await engine.assets.gltf(url);
      root = engine.assets.cloneGltf ? engine.assets.cloneGltf(gltf) : gltf.scene.clone(true);
      skinArm(root.getObjectByName('Arm_L'));
      skinArm(root.getObjectByName('Arm_R'));
      await Promise.all([applySharedArms(engine, root), applyWeaponMaterials(engine, root, id)]);
      source = 'glb';
    } catch (e) {
      if (e.corte) throw e; // no es que falte el modelo: es la red (main.js ofrece reintentar)
      console.warn(`[weapons] no se pudo cargar el GLB de ${id}, uso el provisional`, e);
      root = null;
    }
  }
  if (!root) {
    const b = BUILDERS[id] || buildToro;
    root = b();
  }
  const holder = new THREE.Group();
  holder.name = `vm_${def.id}`;
  holder.add(root);

  const nodes = {};
  for (const n of NODE_NAMES) nodes[n] = findNode(root, n);
  // nodos mínimos imprescindibles
  const ensure = (name, x, y, z) => {
    if (!nodes[name]) nodes[name] = node(root, name, x, y, z);
  };
  ensure('Muzzle', 0, 0.05, -0.7);
  ensure('ADS', 0, 0.1, 0.1);
  ensure('Eject', 0.03, 0.05, -0.05);
  ensure('LeftHand', 0, 0, -0.35);

  // variante de la mano derecha cerrada sobre el pomo (HALCÓN, WEAPONS.md §4.1): oculta hasta el ciclo de cerrojo
  nodes.Arm_R_Bolt = root.getObjectByName('Arm_R_Bolt') || null;
  if (nodes.Arm_R_Bolt) nodes.Arm_R_Bolt.visible = false;

  let hasArms = !!(nodes.Arm_L || nodes.Arm_R || nodes.Arms);
  let arms = nodes.Arms || null;
  if (!hasArms) {
    root.updateMatrixWorld(true);
    const lh = nodes.LeftHand.getWorldPosition(new THREE.Vector3());
    root.worldToLocal(lh);
    const dims = measureGrips(root, nodes, lh, def);
    arms = buildArms(root, lh, def.class === 'pistol' ? 'pistol' : 'rifle', dims);
    nodes.Arms = arms;
    nodes.Arm_R = arms.getObjectByName('Arm_R');
    nodes.Arm_L = arms.getObjectByName('Arm_L');
  }
  prepareMeshes(holder);

  // poses de reposo de los nodos animables
  const rest = new Map();
  for (const n of ['Mag', 'Bolt', 'Pump', 'Arm_L', 'Arm_R', 'Slide', 'ChargingHandle', 'Shell']) {
    const o = nodes[n];
    if (o) rest.set(n, { pos: o.position.clone(), quat: o.quaternion.clone(), visible: o.visible });
  }

  // posición de los nodos en el espacio del modelo (para alinear ADS y colocar efectos)
  root.updateMatrixWorld(true);
  const local = (o) => {
    const v = o.getWorldPosition(new THREE.Vector3());
    return holder.worldToLocal(v);
  };
  const points = {
    ads: local(nodes.ADS),
    muzzle: local(nodes.Muzzle),
    eject: local(nodes.Eject),
    leftHand: local(nodes.LeftHand),
  };
  const baked = source === 'glb' && hasArms;
  return { id: def.id, def, holder, root, nodes, rest, points, source, hasArms: baked, arms, armRig: baked ? bakedArmRig(nodes) : null, boltKnob: boltKnob(nodes.Bolt) };
}

/**
 * Cuchillo (knife.glb) y granada (frag.glb) definitivos: raíz con origen en la palma derecha y brazos horneados
 * (docs/assets/WEAPONS.md §9.1 y §9.2). Devuelve null si no hay GLB: el viewmodel usa entonces los procedurales.
 * @returns {Promise<null|{ id, root, nodes, rest, armRig, source }>}
 */
export async function loadGearModel(engine, id) {
  const manifest = await loadManifest();
  const entry = manifest[id];
  if (!entry || !entry.file || !engine?.assets?.gltf) return null;
  try {
    const gltf = await engine.assets.gltf(`${BASE}assets/weapons/${entry.file}`);
    const root = engine.assets.cloneGltf ? engine.assets.cloneGltf(gltf) : gltf.scene.clone(true);
    await Promise.all([applySharedArms(engine, root), applyWeaponMaterials(engine, root, id)]);
    root.name = `vm_${id}`;
    const nodes = {};
    for (const n of ['Body', 'Blade', 'Tip', 'Arms', 'Arm_R', 'Arm_L', 'LeftHand', 'Pin', 'Ring', 'Spoon']) nodes[n] = root.getObjectByName(n) || null;
    prepareMeshes(root);
    const rest = new Map();
    for (const n of ['Body', 'Blade', 'Arm_R', 'Arm_L', 'LeftHand', 'Pin', 'Spoon']) {
      const o = nodes[n];
      if (o) rest.set(n, { pos: o.position.clone(), quat: o.quaternion.clone() });
    }
    root.updateMatrixWorld(true);
    return { id, root, nodes, rest, armRig: bakedArmRig(nodes), source: 'glb' };
  } catch (e) {
    console.warn(`[weapons] no se pudo cargar ${entry.file}; uso el modelo provisional`, e);
    return null;
  }
}

/**
 * Brazos horneados del GLB (mallas estáticas sin huesos): para moverlos sin que el antebrazo se traslade
 * entero, se calcula la mano (origen del nodo = palma) y el codo (centro del final de la manga, el extremo
 * más alejado de la palma) en el espacio del padre. El viewmodel gira el brazo alrededor de ese codo.
 */
function bakedArmRig(nodes) {
  const rig = {};
  for (const name of ['Arm_L', 'Arm_R']) {
    const nd = nodes[name];
    if (!nd) continue;
    const meshes = [];
    nd.traverse((o) => { if (o.isMesh && o.geometry?.attributes?.position) meshes.push(o); });
    if (!meshes.length) continue;
    nd.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(nd.matrixWorld).invert();
    const pts = [];
    const v = new THREE.Vector3();
    let maxD = 0;
    for (const m of meshes) {
      const mm = new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld);
      const pos = m.geometry.attributes.position;
      const step = Math.max(1, Math.floor(pos.count / 4000));
      for (let i = 0; i < pos.count; i += step) {
        v.fromBufferAttribute(pos, i).applyMatrix4(mm);
        const d = v.length();
        if (d > maxD) maxD = d;
        pts.push(v.x, v.y, v.z, d);
      }
    }
    if (maxD < 0.08) continue;
    const e = new THREE.Vector3();
    let n = 0;
    for (let i = 0; i < pts.length; i += 4) {
      if (pts[i + 3] >= maxD * 0.9) { e.x += pts[i]; e.y += pts[i + 1]; e.z += pts[i + 2]; n++; }
    }
    e.divideScalar(Math.max(1, n));
    // a espacio del padre (las mismas coordenadas que la pose de reposo del nodo)
    const hand = nd.position.clone();
    const elbow = e.applyQuaternion(nd.quaternion).add(nd.position);
    rig[name] = { hand, elbow, len: hand.distanceTo(elbow) };
  }
  return rig;
}

/** Pomo de la palanca del cerrojo (extremo lateral +X de la malla Bolt), en el espacio local del Bolt. */
function boltKnob(bolt) {
  if (!bolt) return null;
  const meshes = [];
  bolt.traverse((o) => { if (o.isMesh && o.geometry?.attributes?.position) meshes.push(o); });
  if (!meshes.length) return null;
  bolt.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(bolt.matrixWorld).invert();
  const v = new THREE.Vector3();
  let maxX = -1;
  const pts = [];
  for (const m of meshes) {
    const mm = new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld);
    const pos = m.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(mm);
      if (v.x > maxX) maxX = v.x;
      pts.push(v.x, v.y, v.z);
    }
  }
  if (maxX < 0.03) return null; // sin palanca lateral (fusil, subfusil, pistola)
  const k = new THREE.Vector3();
  let n = 0;
  for (let i = 0; i < pts.length; i += 3) {
    if (pts[i] >= maxX - 0.012) { k.x += pts[i]; k.y += pts[i + 1]; k.z += pts[i + 2]; n++; }
  }
  return n ? k.divideScalar(n) : null;
}
