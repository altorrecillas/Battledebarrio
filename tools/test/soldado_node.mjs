// El soldado de verdad en Node, sin navegador ni gráfica: carga src/ai tal cual (Bot, SoldierAvatar, motor de movimiento, colisiones) con los
// modelos y la base de capturas de public/, y lo mueve con un guion en vez de con el cerebro. Lo usa atraviesa.mjs.
//   const N = await monta({ src, publico });            una vez por proceso o hilo
//   const e = N.escena({ suelo: 'llano' });             suelo: llano | cuesta | escalera
//   const s = await e.soldado({ variante, arma, semilla });  s.paso(dt, orden) · s.bot · s.av
import fs from 'node:fs'; import path from 'node:path'; import { registerHooks } from 'node:module'; import { fileURLToPath, pathToFileURL } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
/** Raíz del proyecto: donde esté node_modules/three, desde este archivo hacia arriba o desde la carpeta de trabajo. */
export const RAIZ = (() => { for (const d0 of [AQUI, process.cwd()]) for (let d = d0; ; d = path.dirname(d)) { if (fs.existsSync(path.join(d, 'node_modules', 'three'))) return d; if (path.dirname(d) === d) break; } throw new Error('no encuentro node_modules/three: lánzame desde la carpeta del proyecto'); })();

/** Azar repetible: el mismo soldado hace siempre lo mismo. */
export function siembra(n) { let s = (n * 48271 + 11) >>> 0; Math.random = () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

export async function monta({ src = path.join(RAIZ, 'src'), publico = path.join(RAIZ, 'public') } = {}) {
  src = path.resolve(src); const URL_SRC = pathToFileURL(src).href + '/';
  // lo que pone Vite: las variables de import.meta.env, y three aunque el código que se prueba esté en otra carpeta
  globalThis.__env = { BASE_URL: '/', DEV: false, PROD: true, MODE: 'test' };
  registerHooks({
    resolve(que, c, sigue) { try { return sigue(que, c); } catch (e) { if (/^(\.|\/|file:|node:)/.test(que)) throw e; return sigue(que, { ...c, parentURL: pathToFileURL(path.join(RAIZ, 'package.json')).href }); } },
    load(url, c, sigue) { if (!url.startsWith(URL_SRC) || !/\.js(\?|$)/.test(url)) return sigue(url, c); return { format: 'module', shortCircuit: true, source: fs.readFileSync(fileURLToPath(url.split('?')[0]), 'utf8').replaceAll('import.meta.env', 'globalThis.__env') }; },
  });
  globalThis.location ??= new URL('http://localhost/'); globalThis.self ??= globalThis; globalThis.window ??= globalThis; globalThis.addEventListener ??= () => {};
  if (!Object.getOwnPropertyDescriptor(globalThis, 'localStorage')?.value) Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: () => null, setItem() {}, removeItem() {} } });
  globalThis.createImageBitmap ??= async () => ({ width: 4, height: 4, close() {} }); globalThis.requestAnimationFrame ??= (f) => setTimeout(f, 0);
  const lienzo = () => ({ width: 0, height: 0, style: {}, getContext: () => new Proxy({}, { get: (o, k) => (k in o ? o[k] : () => ({ width: 0, data: new Uint8ClampedArray(4), addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } }) });
  globalThis.document ??= { createElement: lienzo, createElementNS: lienzo, addEventListener() {} };
  const lee = (u) => fs.readFileSync(path.join(publico, String(u).replace(/^.*?assets\//, 'assets/').replace(/\?.*$/, '')));
  globalThis.fetch = async (u) => { try { return new Response(lee(u)); } catch { return new Response('', { status: 404 }); } };
  const info = console.info; console.info = () => {};

  const trae = (f) => import(pathToFileURL(path.join(src, f)).href);
  const THREE = await import(import.meta.resolve('three/webgpu', pathToFileURL(path.join(RAIZ, 'package.json')).href)).catch(() => trae3('three/webgpu'));
  async function trae3(q) { const { createRequire } = await import('node:module'); return import(pathToFileURL(createRequire(path.join(RAIZ, 'package.json')).resolve(q)).href); }
  const { GLTFLoader } = await trae3('three/addons/loaders/GLTFLoader.js'), { MeshoptDecoder } = await trae3('three/addons/libs/meshopt_decoder.module.js');
  const { SoldierAssets, VARIANTS } = await trae('ai/character/SoldierAssets.js'), { SoldierAvatar } = await trae('ai/character/SoldierAvatar.js'), { Bot } = await trae('ai/Bot.js');
  const { CollisionWorld } = await trae('physics/CollisionWorld.js'), { DIFFICULTIES, MARCHA } = await trae('ai/difficulty.js'), { getWeaponDef } = await trae('weapons/WeaponDefs.js');
  console.info = info;
  const cargador = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder); cargador.register((p) => { p.loadTexture = async () => new THREE.Texture(); return { name: 'SIN_TEXTURAS' }; });
  const glb = new Map();
  const recursos = {
    gltf: (u) => { if (!glb.has(u)) { const b = lee(u); glb.set(u, cargador.parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), '')); } return glb.get(u); },
    json: async (u) => JSON.parse(lee(u)), texture: async () => new THREE.Texture(), exists: async (u) => { try { lee(u); return true; } catch { return false; } },
  };
  const motor = { assets: recursos, scene: new THREE.Scene(), time: { dt: 1 / 60, elapsed: 0, frame: 0, scale: 1 }, camera: new THREE.PerspectiveCamera(75, 1.6, 0.1, 500), subeGeometria() {} };
  motor.camera.position.set(0, 1.5, -4); // cerca: todo el detalle
  const soldados = new SoldierAssets(motor); await soldados.load();

  const HUELLA = 0.3, ALTO = 0.17, PELDANOS = 12, PEND = 0.36; // peldaño de 17 × 30 cm; cuesta de 20°
  /** Suelos de prueba, subiendo hacia -Z (y bajando hacia +Z desde lo alto). alto(x, z): cota; dentro(x, y, z): mm bajo la superficie. */
  const SUELOS = {
    llano: { geo: () => [caja(-40, -0.5, -40, 40, 0, 40)], alto: () => 0, dentro: (x, y) => -y },
    cuesta: { geo: () => { const g = new THREE.PlaneGeometry(80, 80).rotateX(-Math.PI / 2), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, -p.getZ(i) * PEND); g.computeVertexNormals(); return [g]; }, alto: (x, z) => -z * PEND, dentro: (x, y, z) => (-z * PEND - y) / Math.hypot(1, PEND) },
    escalera: {
      geo: () => { const g = [caja(-6, -0.5, -40, 6, 0, 40)]; for (let i = 1; i <= PELDANOS; i++) g.push(caja(-3, (i - 1) * ALTO, i === PELDANOS ? -40 : -1 - PELDANOS * HUELLA, 3, i * ALTO, -1 - (i - 1) * HUELLA)); return g; },
      alto: (x, z) => peldano(z) * ALTO,
      // lo que hay que mover el punto para sacarlo: hacia arriba o hacia fuera del canto que lo tapa
      dentro: (x, y, z) => { const n = peldano(z); let d = n * ALTO - y; if (d <= 0) return d; for (let i = n; i > 0 && (i - 1) * ALTO > y - 1e-9 - ALTO; i--) if (i * ALTO > y) d = Math.min(d, Math.hypot(-1 - (i - 1) * HUELLA - z, Math.max(0, (i - 1) * ALTO - y))); return d; },
    },
  };
  function peldano(z) { return Math.max(0, Math.min(PELDANOS, Math.floor((-z - 1) / HUELLA) + 1)); }
  function caja(x0, y0, z0, x1, y1, z1) { return new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); }
  const mundos = new Map();
  const mundo = (id) => { if (!mundos.has(id)) { const c = new CollisionWorld(), i = console.info; console.info = () => {}; for (const g of SUELOS[id].geo()) c.addGeometry(g, { surface: 'concrete' }); c.finalize(); console.info = i; mundos.set(id, c); } return mundos.get(id); };

  const G = Math.PI / 180, hechos = new Set();
  function escena({ suelo = 'llano' } = {}) {
    const col = mundo(suelo), bus = { on: () => () => {}, emit() {}, off() {} };
    motor.collision = col; motor.bus = bus;
    return {
      suelo: SUELOS[suelo],
      async soldado({ variante = 'lobos_asalto', arma = 'toro_ar', semilla = 1, z = 0, yaw = 0 } = {}) {
        const team = variante.startsWith('lobos') ? 'A' : 'B', v = VARIANTS.FFA.find((x) => x.id === variante);
        // la primera vez se funden mallas y se gasta azar en ello: se hace uno de más, para que el de verdad salga siempre igual
        if (!hechos.has(variante + arma)) { const i = console.info; console.info = () => {}; const p = new SoldierAvatar({ engine: motor, assets: soldados }); await p.build({ team, variant: v }); await p.setWeapon(arma); p.dispose(); console.info = i; hechos.add(variante + arma); }
        siembra(semilla);
        motor.time.elapsed = motor.time.frame = 0;
        const mando = { engine: motor, collision: col, bus, time: motor.time.elapsed, combat: { entities: [] }, nav: { ready: false }, diff: DIFFICULTIES.regular, ctx: { bus, time: 0 }, onBotDamaged() {}, onBotKilled() {} };
        const i = console.info; console.info = () => {};
        const bot = new Bot({ manager: mando, team, name: 'prueba', loadout: { primary: arma, secondary: 'bravo_pistol', grenades: 2 } }), av = new SoldierAvatar({ engine: motor, assets: soldados });
        await av.build({ team, variant: v }); await av.setWeapon(arma); console.info = i;
        if (!av.motor) throw new Error('sin motor de movimiento: falta movimiento.bdm');
        av.addedTo(motor.scene); av.setLod(0, 4); bot.avatar = av;
        av.motor.capa.gT = 1e9; // los gestos de estar quieto, solo cuando los pide el guion
        bot.respawn(new THREE.Vector3(0, SUELOS[suelo].alto(0, z) + 0.01, z), yaw); bot.updateAvatar(0, true);
        let ant = null, dt0 = 0, tiro = 0;
        const s = {
          bot, av, variante: v,
          /** orden: { v m/s, dir ° (0 delante, + izquierda), mira ° (respecto al rumbo de salida), pitch °, apunta 0..1, agacha, esprinta, asomo, cojo 'l'|'r', hace, gesto, gira °/s } */
          paso(dt, o) {
            dt0 += dt; motor.time.frame++; motor.time.elapsed += dt; motor.time.dt = dt; mando.time = mando.ctx.time = motor.time.elapsed;
            const def = getWeaponDef(arma), nueva = o !== ant; if (nueva) { ant = o; s.t = 0; tiro = 0; } s.t += dt;
            if (nueva && (o.hace === 'recarga' || o.hace === 'vacia')) { bot.weapon.ammo = o.hace === 'vacia' ? 0 : Math.floor(def.magSize * 0.4); bot.weapon.reloadT = -1; av.playReload(bot.weapon.startReload(mando.ctx)); }
            if (nueva && o.hace === 'granada') { av.playGrenade(); s.lanza = 1.25; }
            if (nueva && o.gesto) av.motor.capa.gesto = { t: 0, w: 0, ...o.gesto };
            if (nueva && o.golpe) { const a = (o.golpe.de ?? 0) * G + yaw + Math.PI, d = new THREE.Vector3(-Math.sin(a), 0, -Math.cos(a)); bot.impactos && bot._acusa(o.golpe.danyo ?? 26, { dir: d, zone: o.golpe.zona || 'torso', weaponId: 'toro_ar', point: av.b[o.golpe.hueso || 'spine_03'].getWorldPosition(new THREE.Vector3()) }); }
            bot.weapon.update(dt, mando.ctx); if (s.lanza > 0) s.lanza -= dt;
            if (o.cojo) { bot.cojera = 0.8; bot.ladoCojo = o.cojo; if (bot.impactos) { bot.impactos.cojera = 0.8; bot.impactos.lado = o.cojo; } }
            // lo que en la partida decide BotBrain.act
            let ap = o.esprinta ? 0 : o.apunta ?? 0.35; if (bot.weapon.reloading || s.lanza > 0) ap = Math.min(ap, 0.2);
            bot.aiming += (ap - bot.aiming) * (1 - Math.exp(-8 * dt));
            if (o.gira) s.rumbo = (s.rumbo || 0) + o.gira * G * dt; const my = yaw + (s.rumbo || 0) + (o.mira || 0) * G;
            bot.updateAim(dt, my, (o.pitch || 0) * G, 6, 60);
            const a = yaw + (s.rumbo || 0) + (o.dir || 0) * G, vel = o.v || 0; bot.moveSpeed = vel; bot.wantSprint = !!o.esprinta; bot.wantCrouch = !!o.agacha; bot.asomoObj = o.asomo || 0;
            bot.strafeDir.set(-Math.sin(a) * vel, 0, -Math.cos(a) * vel);
            if (o.salta && nueva) { bot.velocity.y = 6; bot.onGround = false; }
            bot.updateMotion(dt);
            if (o.hace === 'dispara' && (tiro -= dt) <= 0 && bot.aiming > 0.8) { tiro = Math.max(60 / (def.rpm || 600), (def.pumpTime || 0) + (def.pumpDelay || 0), (def.boltTime || 0) + (def.boltDelay || 0)); av.fireKick(def.class === 'sniper' || def.class === 'shotgun' ? 1.6 : 1); bot.recoilPitch += 0.35 * G; }
            bot.updateAvatar(dt, true, 1);
          },
          suelta() { av.dispose(); },
        };
        return s;
      },
    };
  }
  return { THREE, escena, soldados, VARIANTS, MARCHA, getWeaponDef, trae, trae3 };
}
