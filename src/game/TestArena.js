// Arena de pruebas del integrador: se usa solo si todavía no existe src/world/World.js.
// Cumple el contrato World de ARCHITECTURE.md con geometría sencilla, cielo físico y sombras en cascada.
import * as THREE from 'three/webgpu';
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
import { SkyMesh } from 'three/addons/objects/SkyMesh.js';

function makeTileTexture(c1, c2, lines = '#00000040', size = 512, cells = 8) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = size;
  const g = cv.getContext('2d');
  const s = size / cells;
  for (let y = 0; y < cells; y++) {
    for (let x = 0; x < cells; x++) {
      g.fillStyle = (x + y) % 2 ? c1 : c2;
      g.fillRect(x * s, y * s, s, s);
      // ruido
      for (let i = 0; i < 40; i++) {
        g.fillStyle = `rgba(0,0,0,${Math.random() * 0.05})`;
        g.fillRect(x * s + Math.random() * s, y * s + Math.random() * s, 2 + Math.random() * 6, 2 + Math.random() * 6);
      }
    }
  }
  g.strokeStyle = lines;
  g.lineWidth = 3;
  for (let i = 0; i <= cells; i++) {
    g.beginPath(); g.moveTo(i * s, 0); g.lineTo(i * s, size); g.stroke();
    g.beginPath(); g.moveTo(0, i * s); g.lineTo(size, i * s); g.stroke();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}

export async function createTestArena(engine) {
  const { scene, renderer, collision, preset } = engine;
  const root = new THREE.Group();
  root.name = 'testArena';
  scene.add(root);

  // Cielo físico + entorno PMREM
  const sky = new SkyMesh();
  sky.scale.setScalar(4000);
  sky.rayleigh.value = 1.6;
  sky.mieCoefficient.value = 0.006 * 4.5 / 2;
  sky.mieDirectionalG.value = 0.86;
  const elevation = THREE.MathUtils.degToRad(22);
  const azimuth = THREE.MathUtils.degToRad(215);
  const sunDir = new THREE.Vector3().setFromSphericalCoords(1, Math.PI / 2 - elevation, azimuth);
  sky.sunPosition.value.copy(sunDir);
  root.add(sky);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  const sky2 = new SkyMesh();
  sky2.scale.setScalar(1000);
  sky2.rayleigh.value = 1.6;
  sky2.mieCoefficient.value = 0.006 * 4.5 / 2;
  sky2.mieDirectionalG.value = 0.86;
  sky2.sunPosition.value.copy(sunDir);
  envScene.add(sky2);
  const envRT = pmrem.fromScene(envScene);
  scene.environment = envRT.texture;
  scene.environmentIntensity = 0.12; // el sol del cielo ya está en la PMREM: IBL bajo para no contar dos veces

  // Sol con sombras en cascada
  const sun = new THREE.DirectionalLight(0xffd9a8, 4.2);
  sun.position.copy(sunDir).multiplyScalar(120);
  sun.target.position.set(0, 0, 0);
  sun.castShadow = true;
  sun.shadow.mapSize.set(preset.shadowMapSize, preset.shadowMapSize);
  sun.shadow.camera.near = 1;
  sun.shadow.camera.far = 400;
  sun.shadow.bias = -0.0003;
  sun.shadow.normalBias = 0.02;
  const csm = new CSMShadowNode(sun, { cascades: preset.cascades, maxFar: preset.shadowFar, mode: 'practical', lightMargin: 60 });
  csm.fade = true;
  sun.shadow.shadowNode = csm;
  root.add(sun);
  root.add(sun.target);

  scene.fog = new THREE.FogExp2(0xd9c6a8, 0.0022);

  // Suelo
  const groundTex = makeTileTexture('#7d7468', '#857b6e', '#00000030', 512, 4);
  groundTex.repeat.set(40, 40);
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(160, 160).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ map: groundTex, roughness: 0.92, metalness: 0 }),
  );
  ground.receiveShadow = true;
  ground.userData.surface = 'asphalt';
  root.add(ground);
  collision.addMesh(ground, { surface: 'asphalt' });

  // "Edificios" y coberturas
  const palette = [0xc9a06a, 0xd8b98f, 0xb5705a, 0xe3d6c0, 0x9fb3c2, 0xcf8f6b];
  const wallTex = makeTileTexture('#ffffff', '#f2f2f2', '#00000018', 512, 8);
  const rng = (() => { let s = 1234; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
  const addBox = (w, h, d, x, y, z, color, surface = 'plaster', rot = 0) => {
    const tex = wallTex.clone();
    tex.repeat.set(Math.max(1, w / 3), Math.max(1, h / 3));
    tex.needsUpdate = true;
    const m = new THREE.Mesh(
      new THREE.BoxGeometry(w, h, d),
      new THREE.MeshStandardMaterial({ color, map: tex, roughness: 0.88, metalness: 0 }),
    );
    m.position.set(x, y + h / 2, z);
    m.rotation.y = rot;
    m.castShadow = true;
    m.receiveShadow = true;
    m.userData.surface = surface;
    root.add(m);
    collision.addMesh(m, { surface });
    return m;
  };
  // Manzanas perimetrales
  for (let i = 0; i < 14; i++) {
    const side = i % 4;
    const t = (Math.floor(i / 4) / 3.5 - 0.5) * 110 + (rng() - 0.5) * 8;
    const h = 8 + rng() * 10;
    const w = 14 + rng() * 10;
    const d = 12 + rng() * 6;
    const col = palette[Math.floor(rng() * palette.length)];
    if (side === 0) addBox(w, h, d, t, 0, -62, col);
    if (side === 1) addBox(w, h, d, t, 0, 62, col);
    if (side === 2) addBox(d, h, w, -62, 0, t, col);
    if (side === 3) addBox(d, h, w, 62, 0, t, col);
  }
  // Bloques centrales y coberturas
  addBox(10, 7, 10, -20, 0, -15, palette[0]);
  addBox(12, 9, 8, 22, 0, 12, palette[2]);
  addBox(6, 4, 14, 0, 0, 28, palette[3]);
  addBox(16, 5, 6, 5, 0, -32, palette[4]);
  for (let i = 0; i < 22; i++) {
    const x = (rng() - 0.5) * 90;
    const z = (rng() - 0.5) * 90;
    if (Math.hypot(x, z) < 6) continue;
    const s = 0.9 + rng() * 1.2;
    addBox(s * 1.6, 0.9 + rng() * 0.6, s, x, 0, z, 0x6f6a62, 'concrete', rng() * Math.PI);
  }
  // Escaleras y rampa hacia una plataforma
  const platform = addBox(8, 3, 8, -35, 0, 20, palette[1]);
  void platform;
  for (let i = 0; i < 12; i++) addBox(2.4, 0.25 * (i + 1), 0.32, -35, 0, 24.2 + i * 0.32 + 0.16, 0x8a8278, 'concrete');
  const ramp = new THREE.Mesh(new THREE.BoxGeometry(4, 0.3, 12), new THREE.MeshStandardMaterial({ color: 0x777066, roughness: 0.9 }));
  ramp.position.set(30, 1.4, -12);
  ramp.rotation.x = -0.24;
  ramp.castShadow = ramp.receiveShadow = true;
  ramp.userData.surface = 'metal';
  root.add(ramp);
  collision.addMesh(ramp, { surface: 'metal' });

  // Objetos metálicos brillantes para comprobar reflejos
  const ball = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: 1, roughness: 0.12 }));
  ball.position.set(4, 1, -6);
  ball.castShadow = true;
  ball.userData.surface = 'metal';
  root.add(ball);
  collision.addMesh(ball, { surface: 'metal' });

  // Límites invisibles
  const bounds = new THREE.Box3(new THREE.Vector3(-70, -5, -70), new THREE.Vector3(70, 40, 70));
  const wallGeo = new THREE.BoxGeometry(140, 40, 1);
  for (const [x, z, r] of [[0, -70, 0], [0, 70, 0], [-70, 0, Math.PI / 2], [70, 0, Math.PI / 2]]) {
    const g = wallGeo.clone().rotateY(r).translate(x, 20, z);
    collision.addGeometry(g, { surface: 'concrete', shootable: false });
  }

  const sp = (x, z, yaw) => ({ position: new THREE.Vector3(x, 0.05, z), yaw });
  const spawnPoints = {
    A: [sp(-8, 50, 0), sp(0, 52, 0), sp(8, 50, 0), sp(-16, 48, 0.2), sp(16, 48, -0.2), sp(-4, 44, 0), sp(4, 44, 0), sp(0, 40, 0)],
    B: [sp(-8, -50, Math.PI), sp(0, -52, Math.PI), sp(8, -50, Math.PI), sp(-16, -48, Math.PI), sp(16, -48, Math.PI), sp(-4, -44, Math.PI), sp(4, -44, Math.PI), sp(0, -40, Math.PI)],
  };
  spawnPoints.FFA = [...spawnPoints.A, ...spawnPoints.B, sp(-40, 0, Math.PI / 2), sp(40, 0, -Math.PI / 2), sp(0, 0, 0), sp(-30, -30, 0)];

  return {
    id: 'test_arena',
    name: 'Arena de pruebas',
    root,
    sun,
    environment: scene.environment,
    spawnPoints,
    navMeshSources: root.children.filter((c) => c.isMesh && c !== ball && c !== sky),
    coverPoints: [],
    bounds,
    minimap: null,
    update() {},
    dispose() {
      scene.remove(root);
      envRT.dispose?.();
      pmrem.dispose();
    },
  };
}
