// Vehículos aparcados del kit: pintura con laca y una matrícula distinta en cada coche.
import * as THREE from 'three/webgpu';
import { attribute, float, materialNormal, mix, smoothstep, texture, uv, varying, varyingProperty, vec2, vec3, vec4 } from 'three/tsl';
import { BakedEnvNode, LevelMaterial } from './materials.js';

const TINT = varyingProperty('vec3', 'vInstanceColor'); // color de la instancia, tal como lo escribe InstancedMesh

/**
 * Pintura de coche. La textura viene en neutro y la tiñe el color de la instancia, pero solo donde hay pintura (alfa del color
 * base): el polvo y el óxido conservan el suyo. Encima, una capa de laca lisa donde la chapa está cuidada; donde la rugosidad
 * horneada es alta (laca quemada, polvo, goma, plástico) no la hay.
 */
export class CarPaintMaterial extends THREE.MeshPhysicalNodeMaterial {
  static get type() {
    return 'CarPaintMaterial';
  }

  constructor(src, envDiffuse) {
    super();
    this.name = src.name;
    this.color.copy(src.color);
    this.normalMap = src.normalMap;
    if (src.normalScale) this.normalScale.copy(src.normalScale);
    this.roughness = src.roughness;
    this.metalness = src.metalness;
    this.roughnessMap = src.roughnessMap;
    this.metalnessMap = src.metalnessMap;
    this.aoMap = src.aoMap;
    this.emissive.copy(src.emissive);
    this.emissiveMap = src.emissiveMap;
    this.side = src.side;
    this.envDiffuseNode = envDiffuse;
    const t = texture(src.map);
    // el motor multiplica después por el color de la instancia: donde no hay pintura se divide antes
    // (en la chapa limpia la máscara se queda en 0,85-0,95: sin estirarla, un rojo salía rosa)
    this.colorNode = vec4(t.rgb.mul(mix(vec3(1).div(TINT.max(0.02)), vec3(1), smoothstep(0.1, 0.85, t.a))), 1);
    const r = float(src.roughness).mul(src.roughnessMap ? texture(src.roughnessMap).g : 1);
    const laca = smoothstep(0.25, 0.45, r).oneMinus();
    this.clearcoatNode = laca;
    this.clearcoatRoughnessNode = r.mul(0.75).max(0.06);
    this.clearcoatNormalNode = materialNormal; // las juntas de las puertas están en el mapa de normales
    this.roughnessNode = mix(r, r.max(0.38), laca); // bajo la laca, el pigmento es mate
  }

  setupEnvironment(builder) {
    const env = this.envNode || builder.environmentNode;
    return env ? new BakedEnvNode(env, this.envDiffuseNode, null) : null;
  }
}

// ---------------------------------------------------------------- matrículas
const COLS = 4, ROWS = 9, CW = 512, CH = 113; // 36 matrículas inventadas, 1 px ≈ 1 mm
const L1 = 'BCDFGHJKLMNPRSTVXZ';

function rng(seed) {
  return () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; };
}

/** Mismo diseño inventado que la placa horneada (_vmat.py plate_graphic): campo blanco, banda verde con un sol y dos grupos. */
function plateAtlas() {
  const cv = document.createElement('canvas');
  cv.width = COLS * CW;
  cv.height = ROWS * 128;
  const g = cv.getContext('2d');
  const rnd = rng(20817);
  const pick = (s) => s[Math.floor(rnd() * s.length)];
  const num = () => String(Math.floor(rnd() * 100)).padStart(2, '0');
  const texto = (s, cx, max) => { // ancho fijo, como los troqueles de verdad
    const w = g.measureText(s).width;
    g.save();
    g.translate(cx, 0);
    g.scale(Math.min(1.25, max / w), 1);
    g.fillText(s, 0, 60);
    g.restore();
  };
  for (let i = 0; i < COLS * ROWS; i++) {
    g.save();
    g.translate((i % COLS) * CW, Math.floor(i / COLS) * 128);
    g.fillStyle = '#dcdcd7';
    g.fillRect(0, 0, CW, 128);
    g.fillStyle = '#141414';
    g.beginPath(); g.roundRect(4, 4, CW - 8, CH - 8, 7); g.fill();
    g.fillStyle = '#edede8';
    g.beginPath(); g.roundRect(7, 7, CW - 14, CH - 14, 5); g.fill();
    g.fillStyle = '#0a4a37';
    g.fillRect(7, 7, 51, CH - 14);
    g.fillStyle = g.strokeStyle = '#f5d12e';
    g.lineWidth = 2.5;
    g.beginPath(); g.arc(32.5, 40, 11, 0, 7); g.fill();
    g.beginPath(); g.arc(32.5, 40, 17, 0, 7); g.stroke();
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillStyle = '#f2f2f0';
    g.font = '700 27px "Liberation Sans", Arial, sans-serif';
    g.fillText('CS', 32.5, 82);
    g.fillStyle = g.strokeStyle = '#121212';
    g.font = '700 88px "Barlow Condensed", "Liberation Sans Narrow", "Arial Narrow", "Liberation Sans", Arial, sans-serif';
    texto(`${pick(L1)}${num()}`, 162, 168);
    texto(`${num()}${pick(L1)}${pick(L1)}`, 396, 200);
    g.beginPath(); g.arc(278, 56, 8, 0, 7); g.fill();
    g.beginPath(); g.arc(278, 56, 14, 0, 7); g.stroke();
    // tornillos, polvo que sube desde abajo, salpicaduras y algún roce
    for (const x of [100, 455]) { g.fillStyle = '#6f6f6a'; g.beginPath(); g.arc(x, 16, 4, 0, 7); g.fill(); }
    const k = 0.1 + rnd() * 0.35;
    const pol = g.createLinearGradient(0, CH, 0, 20);
    pol.addColorStop(0, `rgba(108,92,70,${k})`);
    pol.addColorStop(1, 'rgba(108,92,70,0)');
    g.fillStyle = pol;
    g.fillRect(0, 0, CW, CH);
    for (let n = 0; n < 260 * k; n++) {
      g.fillStyle = `rgba(78,64,48,${0.1 + rnd() * 0.35})`;
      g.beginPath(); g.arc(rnd() * CW, CH - rnd() ** 1.6 * CH, 0.5 + rnd() * 1.6, 0, 7); g.fill();
    }
    g.strokeStyle = 'rgba(90,90,88,0.35)';
    g.lineWidth = 1;
    for (let n = 0; n < 5; n++) {
      const x = rnd() * CW, y = rnd() * CH;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd() - 0.5) * 60, y + (rnd() - 0.5) * 12); g.stroke();
    }
    g.restore();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  t.flipY = false;
  return t;
}

/**
 * Una malla con todas las matrículas del mapa, 2,5 mm por delante de las horneadas.
 * @param autos [{ id, m: Matrix4 }] vehículos colocados
 * @param data plates.json: { size: [ancho, alto], plates: { id: [{ p, n }] } } (tools/blender/env/props/_plates.mjs)
 */
export function createPlates(autos, data, envDiffuse, positionNode) {
  const lista = [];
  const X = new THREE.Vector3(), Y = new THREE.Vector3(), Z = new THREE.Vector3(), P = new THREE.Vector3();
  // por posición, para que cada coche lleve siempre la misma (los modelos terminan de cargar en cualquier orden)
  const e = (a) => a.m.elements;
  autos.sort((a, b) => e(a)[12] - e(b)[12] || e(a)[14] - e(b)[14]);
  // caben 36 sin repetir; el paso de 23 separa las que se repiten
  autos.forEach((a, k) => {
    for (const { p, n } of data.plates[a.id] || []) {
      Z.fromArray(n);
      X.set(0, 1, 0).cross(Z).normalize();
      Y.crossVectors(Z, X);
      const m = new THREE.Matrix4().makeBasis(X, Y, Z).setPosition(P.fromArray(p).addScaledVector(Z, 0.0025));
      lista.push({ m: m.premultiply(a.m), cell: (k * 23) % (COLS * ROWS) });
    }
  });
  if (!lista.length) return null;
  const geo = new THREE.PlaneGeometry(data.size[0] - 0.004, data.size[1] - 0.004);
  geo.setAttribute('aCell', new THREE.InstancedBufferAttribute(new Float32Array(lista.map((l) => l.cell)), 1));
  const map = plateAtlas();
  const mat = new LevelMaterial();
  mat.name = 'matriculas';
  const cell = varying(attribute('aCell', 'float'), 'vPlacaCelda').add(0.5).floor();
  const st = vec2(uv().x, uv().y.oneMinus().mul(CH / 128)).add(vec2(cell.mod(COLS), cell.div(COLS).floor())).div(vec2(COLS, ROWS));
  mat.colorNode = texture(map, st);
  mat.roughness = 0.42;
  mat.metalness = 0;
  mat.envDiffuseNode = envDiffuse;
  mat.positionNode = positionNode;
  mat.polygonOffset = true;
  mat.polygonOffsetFactor = -1;
  mat.polygonOffsetUnits = -4;
  const inst = new THREE.InstancedMesh(geo, mat, lista.length);
  inst.name = 'matriculas';
  lista.forEach((l, i) => inst.setMatrixAt(i, l.m));
  inst.castShadow = false;
  inst.receiveShadow = true;
  inst.userData.surface = 'metal';
  inst.computeBoundingSphere();
  return { inst, dispose() { geo.dispose(); mat.dispose(); map.dispose(); } };
}
