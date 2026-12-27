// Noche: halos de lo que brilla, contraluz de los soldados y relleno del arma. Solo se carga en los mapas con `look.luz` (maps.js).
//
// La luz de farolas, rótulos, escaparates y bombillas va HORNEADA (tools/world/blender/fotometria.py): lightmap, vértices y rejilla. Aquí no se
// enciende ninguna luz. Lo que se añade es lo que el horno no puede dar:
// - Halos: el velo que deja una lámpara en el ojo y en la lente. Tamaño ANGULAR (como el de verdad, no crece al acercarse) y brillo según la
//   iluminancia que llega a la cámara, con la caída 1/θ² de Stiles y Holladay. Un solo dibujo para todos. Se apagan poco a poco cuando algo tapa
//   la lámpara: un rayo por halo, unos pocos por frame.
// - `figura` (LightGrid.js): contraluz y mínimo de luz solo en las mallas con esqueleto, para que ningún soldado se pierda contra una pared.
import * as THREE from 'three/webgpu';
import { Fn, attribute, cameraPosition, cameraWorldMatrix, float, length, max, mix, positionGeometry, smoothstep, uniform, vec3, vec4, varying } from 'three/tsl';
import { fxOnlyColor } from '../fx/fxMRT.js';
import { fxLighting } from '../fx/Particles.js';
import { figura } from '../render/LightGrid.js';

const RAYOS = 6; // halos que se comprueban por frame
const _p = new THREE.Vector3();
const _d = new THREE.Vector3();

export function creaLuces(engine, root, data, { S = 1, luz = {} } = {}) {
  const lista = (data.markers || []).filter((m) => m.t === 'halo');
  const soltar = [];
  let actualiza = null;

  // ---------------- soldados y arma
  figura.activa = (luz.contraluz ?? 0) > 0 || (luz.minimo ?? 0) > 0; // se mira al compilar el material
  figura.contraluz.value = luz.contraluz ?? 0;
  figura.minimo.value = (luz.minimo ?? 0) * S;
  for (const t of ['A', 'B']) figura.traje[t].value.setRGB(...(luz.trajes?.[t] ?? [1, 1, 1]));
  const relleno = engine.vmFillK;
  if (luz.rellenoArma !== undefined) engine.vmFillK = relleno * luz.rellenoArma;
  soltar.push(() => {
    engine.vmFillK = relleno;
    figura.activa = false;
  });

  // ---------------- humo y polvo: FXSystem los ilumina con el sol; sin él quedaban encendidos en mitad de la noche
  fxLighting.onda = luz.onda ?? 1;
  fxLighting.destello = luz.destello ?? 1; // con el ojo hecho a la noche, un disparo alumbra más
  fxLighting.humo = luz.humo ? new THREE.Color(...luz.humo).multiplyScalar(S) : null; // lo aplica FXSystem.syncLighting
  soltar.push(() => { fxLighting.onda = fxLighting.destello = 1; fxLighting.humo = null; });

  // ---------------- halos
  const n = lista.length;
  if (n && luz.halo !== 0) {
    const geo = new THREE.InstancedBufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    geo.setIndex([0, 1, 2, 0, 2, 3]);
    const A = new Float32Array(n * 4), B = new Float32Array(n * 4), C = new Float32Array(n * 4);
    lista.forEach((h, i) => {
      A.set([...h.p, h.r ?? 0.1], i * 4);
      B.set([...h.c, h.i], i * 4);
      C.set([...(h.d ?? [0, 0, 0]), 0], i * 4);
    });
    geo.setAttribute('hPos', new THREE.InstancedBufferAttribute(A, 4));
    geo.setAttribute('hCol', new THREE.InstancedBufferAttribute(B, 4));
    const aDir = new THREE.InstancedBufferAttribute(C, 4); // dirección (0 = hacia todos lados) y visibilidad
    aDir.setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('hDir', aDir);
    geo.instanceCount = n;
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);

    const u = { fuerza: uniform((luz.halo ?? 1) * S), angulo: uniform(luz.haloGrados ?? 3.2) };
    const mat = new THREE.MeshBasicNodeMaterial();
    mat.name = 'halos';
    mat.transparent = true;
    mat.depthWrite = false;
    mat.depthTest = false; // de si se ve se encarga el rayo: un cartel transparente cortaría contra la pared de detrás
    mat.blending = THREE.AdditiveBlending;
    mat.fog = false;
    fxOnlyColor(mat);
    const hp = attribute('hPos', 'vec4'), hc = attribute('hCol', 'vec4'), hd = attribute('hDir', 'vec4');
    const dist = length(cameraPosition.sub(hp.xyz));
    const haciaMi = cameraPosition.sub(hp.xyz).div(max(dist, 0.01));
    const frente = hd.xyz.dot(hd.xyz).greaterThan(0.1).select(smoothstep(0.02, 0.5, hd.xyz.dot(haciaMi)), float(1));
    // iluminancia en la cámara (unidades del juego); de cerca no pasa de la de tres metros
    const E = hc.w.div(max(dist.mul(dist), 9.0)).mul(frente).mul(hd.w).mul(u.fuerza);
    const vE = varying(E, 'vHaloE');
    const vCol = varying(hc.rgb, 'vHaloC');
    const vXY = varying(positionGeometry.xy, 'vHaloXY');
    // lo que ocupa la lámpara (grados): dentro de ella no hay halo, ya brilla la pieza
    const vNuc = varying(hp.w.div(max(dist, 0.3)).mul(57.3).clamp(0.12, 1.6), 'vHaloN');
    mat.positionNode = Fn(() => {
      // cuadrado de cara a la cámara, algo por delante de la lámpara, de `angulo` grados de radio más lo que ocupa ella
      const d = max(dist.sub(hp.w).sub(0.05), 0.12);
      const radio = u.angulo.add(vNuc).mul(Math.PI / 180).tan().mul(d).mul(vE.greaterThan(1e-4).select(1, 0));
      const c = cameraPosition.sub(haciaMi.mul(d));
      return c.add(cameraWorldMatrix.mul(vec4(positionGeometry.xy.mul(radio), 0, 0)).xyz);
    })();
    mat.colorNode = Fn(() => {
      const r = length(vXY);
      const th = r.mul(u.angulo.add(vNuc)); // grados desde el centro
      const borde = smoothstep(1.0, 0.25, r);
      const velo = vE.div(th.mul(th).add(vNuc.mul(vNuc)).add(0.05)).mul(borde);
      return vec4(mix(vCol, vec3(1), 0.12).mul(velo.min(1.6)), 1);
    })();
    mat.opacityNode = float(1);
    const malla = new THREE.Mesh(geo, mat);
    malla.name = 'halos';
    malla.frustumCulled = false;
    malla.renderOrder = 60;
    malla.userData.noCollide = true;
    malla.castShadow = malla.receiveShadow = false;
    root.add(malla);

    // cúpula de lona (marcador `esfera`): deja pasar las balas, así que el rayo de disparo no la ve, pero la vista sí la tapa
    const domo = (data.markers || []).find((m) => m.t === 'esfera');
    const tapaDomo = (o, d, fin) => {
      if (!domo) return false;
      const x = o.x - domo.p[0], y = o.y - domo.p[1] - 0.27, z = o.z - domo.p[2];
      const b = x * d.x + y * d.y + z * d.z, q = b * b - (x * x + y * y + z * z - domo.r * domo.r);
      if (q <= 0) return false;
      const k = Math.sqrt(q);
      return [-b - k, -b + k].some((t) => t > 0.05 && t < fin && o.y + d.y * t > domo.p[1] + 1.7); // más abajo hay vidrio
    };
    const ve = new Uint8Array(n), vis = new Float32Array(n);
    let k = 0, primera = true;
    const mira = (i) => {
      const cam = engine.camera.getWorldPosition(_p);
      _d.fromArray(lista[i].p).sub(cam);
      const D = _d.length();
      if (D > 120) return 0;
      const fin = D - (lista[i].r ?? 0.1) - 0.35; // la pantalla de la farola no cuenta como obstáculo
      if (fin < 0.2) return 1;
      _d.divideScalar(D);
      if (tapaDomo(cam, _d, fin)) return 0;
      return engine.collision?.raycast ? (engine.collision.raycast(cam, _d, fin) ? 0 : 1) : 1;
    };
    actualiza = (dt) => {
      const m = primera ? n : Math.min(RAYOS, n);
      for (let j = 0; j < m; j++, k = (k + 1) % n) ve[k] = mira(k);
      const a = primera ? 1 : 1 - Math.exp(-dt * 14);
      let cambia = primera;
      for (let i = 0; i < n; i++) {
        const v = vis[i] + (ve[i] - vis[i]) * a;
        if (Math.abs(v - vis[i]) > 1e-3) { vis[i] = v; C[i * 4 + 3] = v; cambia = true; }
      }
      if (cambia) aDir.needsUpdate = true;
      primera = false;
    };
    soltar.push(() => { malla.removeFromParent(); geo.dispose(); mat.dispose(); });
    creaLuces.ultima = { u, malla };
  }

  return {
    halos: n,
    update(dt) { actualiza?.(dt); },
    dispose() { for (const f of soltar) f(); },
  };
}
