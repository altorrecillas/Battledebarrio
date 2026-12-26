// La parte de Gobernador.js que toca el motor, con un motor y un reloj de mentira: qué se dibuja, cuándo se cronometra y quién manda.
export default function gobernador({ Gobernador, CARGA, es, parte, cierra }) {
  let ahora = 0;
  Object.defineProperty(globalThis, 'performance', { configurable: true, writable: true, value: { now: () => ahora } });
  globalThis.document ??= { hidden: false, addEventListener() {}, removeEventListener() {} };
  const info = console.info;
  /** Un motor con lo justo. js y grafica en ms, a escala 1. */
  const motor = (direccion, { js = 8, grafica = 6, webgpu = true, cronometro = true, ...ajustes } = {}) => {
    const oye = {}, e = {
      params: new URLSearchParams(direccion), settings: { quality: 'high', autoQuality: true, carga: 'auto', limite: 0, ...ajustes }, paused: false, dynScale: 1, tamanos: 0, vueltas: 0, medidos: 0, botones: {},
      bus: { on: (ev, f) => { (oye[ev] ??= []).push(f); return () => { oye[ev] = oye[ev].filter((x) => x !== f); }; }, emit: (ev, p) => { for (const f of oye[ev] || []) f(p); } },
      world: { sky: { csm: { cascades: 4, list: [1, 1, 2, 4].map((every, i) => ({ i, every })) } } }, input: { action: (b) => !!e.botones[b] }, _applySize: () => { e.tamanos++; }, pipeline: Object.create({ render: () => {} }),
    };
    const crono = () => { e.medidos++; return Promise.resolve({ delta: grafica * e.dynScale ** 2 / (webgpu ? 2 : 1) }); };
    const be = { isWebGPUBackend: webgpu, hasTimestamp: cronometro, beginTimer: () => 1, endTimer: crono, beginRender() {} };
    let fn = null;
    e.renderer = { backend: be, _pipelines: { caches: new Map() }, setAnimationLoop: (f) => { fn = f; } };
    e.pinta = () => { e.vueltas++; if (webgpu) { be.beginRender(); be.beginRender(); } e.pipeline.render(); ahora += js; };
    const g = (e.gobernador = new Gobernador(e));
    g.conecta(e.renderer);
    e.renderer.setAnimationLoop(e.pinta);
    /** seg de aviso en aviso: el navegador llama en cada refresco libre */
    e.corre = async (seg, hz = 60) => {
      const T = 1000 / hz, fin = ahora + seg * 1000;
      while (ahora < fin) {
        const t = (Math.floor(ahora / T + 1e-6) + 1) * T, v = e.vueltas;
        ahora = t; fn(t);
        if (e.vueltas > v) ahora = Math.max(ahora, t + Math.max(js + 0.5, grafica * e.dynScale ** 2) - 0.01);
        if (e.vueltas % 10 === 0) await null;
      }
      await null; await null;
    };
    e.dispara = (ev, p) => e.bus.emit(ev, p);
    return e;
  };
  console.info = () => {};
  return (async () => {
    parte('en el motor');
    let e = motor('');
    e.dispara('match:start'); await e.corre(20);
    es('60 Hz sin límite: se dibuja en cada aviso', Math.round(e.vueltas / 20), 60); es('si va bien, no se cronometra nada', e.medidos, 0);
    e.paused = true; e.dispara('ui:pause', { paused: true }); let v = e.vueltas; await e.corre(4); es('en pausa, 30', Math.round((e.vueltas - v) / 4), 30); es('y se sabe el refresco', e.gobernador.ritmo.hz, 60);
    e.paused = false; e.dispara('ui:pause', { paused: false }); e.settings.limite = 30; v = e.vueltas; await e.corre(4); es('límite de 30', Math.round((e.vueltas - v) / 4), 30);
    e.settings.limite = 72; v = e.vueltas; await e.corre(4); es('72 en una pantalla de 60 no se aplica', Math.round((e.vueltas - v) / 4), 60);
    e = motor('dev=1'); e.paused = true; await e.corre(4); es('en las pruebas la pausa no baja a 30', Math.round(e.vueltas / 4), 60);

    e = motor('', { js: 9, grafica: 26 }); e.dispara('match:start'); await e.corre(90);
    es('frena la gráfica: baja la escala y no la carga', [e.dynScale < 1, CARGA.nivel, e.tamanos <= 2, e.tamanos >= 1], [true, 'completa', true, true]);
    e.dispara('engine:quality', {}); e.gobernador.calidadNueva(); es('calidad nueva: escala entera', e.gobernador.reg.escala, 0);
    e = motor('', { js: 9, grafica: 26 }); e.botones.ads = true; e.dispara('match:start'); await e.corre(60); es('apuntando no se toca', e.tamanos, 0); e.botones.ads = false; await e.corre(5); es('y al dejar de apuntar, sí', e.tamanos, 1);
    e.settings.autoQuality = false; await e.corre(3); es('si el jugador elige calidad, vuelve entera y ahí se queda', [e.dynScale, e.gobernador.reg.mueveEscala], [1, false]); v = e.tamanos; await e.corre(60); es('ni un cambio más', e.tamanos, v);

    e = motor('', { js: 21, grafica: 7 }); const bots = { max: 4 }; e.gobernador.munecos = () => bots; e.dispara('match:start'); await e.corre(90);
    es('frena el procesador: baja la carga y no la escala', [e.dynScale, e.tamanos, CARGA.nivel !== 'completa', bots.max < 4, e.world.sky.csm.list.map((c) => c.every)], [1, 0, true, true, [1, 2, 4, 8]]);
    e.world = { sky: { csm: { cascades: 4, list: [1, 1, 2, 4].map((every, i) => ({ i, every })) } } }; await e.corre(3); es('mapa o sombras nuevas: se vuelve a aplicar', e.world.sky.csm.list.map((c) => c.every), [1, 2, 4, 8]);
    e.settings.carga = 'completa'; await e.corre(3); es('carga elegida a mano', [CARGA.nivel, e.world.sky.csm.list.map((c) => c.every), bots.max], ['completa', [1, 1, 2, 4], 4]); await e.corre(60); es('y no se mueve', CARGA.nivel, 'completa');

    for (const [que, dir, mide] of [['calidad en la dirección', 'quality=high'], ['pruebas', 'dev=1&nobots=1'], ['dynres=0', 'quality=medium&dynres=0'], ['capturas', 'dev=1&cam=1,2,3'], ['sin dev y con dynres=0', 'dynres=0']]) {
      for (const c of [{ js: 9, grafica: 40 }, { js: 40, grafica: 7 }]) { e = motor(dir, c); e.dispara('match:start'); await e.corre(90); es(`?${dir} (${que}), con ${c.js} y ${c.grafica} ms: no se mueve nada`, [e.dynScale, e.tamanos, CARGA.nivel], [1, 0, 'completa']); }
    }
    e = motor('dev=1&quality=high&dynres=1', { js: 9, grafica: 26 }); e.dispara('match:start'); await e.corre(90); es('?dynres=1 corrige aunque mande la dirección (banco)', e.dynScale < 1, true);
    e = motor('carga=minima'); await e.corre(2); es('?carga=minima', CARGA.nivel, 'minima'); e.gobernador.ponNivel('completa'); es('ponNivel para el banco', CARGA.nivel, 'completa');
    e = motor('', { js: 9, grafica: 26, webgpu: false }); e.dispara('match:start'); await e.corre(90); es('WebGL2: un cronómetro alrededor de lo pintado', [e.medidos > 5, e.dynScale < 1, Object.hasOwn(e.pipeline, 'render')], [true, true, false]);
    e = motor('', { js: 9, grafica: 26, cronometro: false }); e.dispara('match:start'); await e.corre(60); es('sin cronómetro: ni se pide', [e.medidos, e.dynScale < 1], [0, true]);
    e = motor('', { js: 21 }); await e.corre(60); es('en el menú solo se mide', [e.gobernador.reg.cambios.length, !!e.gobernador.ahora], [0, true]);
    e = motor('', { js: 21 }); e.dispara('match:start'); await e.corre(8); ahora += 60000; await e.corre(1); es('hueco de un minuto (pestaña oculta): la ventana se tira', e.gobernador.reg._n < 61, true); es('y no cuenta como tiempo de juego', e.gobernador.reg.t < 10, true);
    e = motor(''); e.dispara('match:start'); await e.corre(30); const p = e.gobernador.partida; es('medidas de la partida', [Math.round(p.ms.media * 10) / 10, p.ms.n > 1700, p.frena.nada > 10], [16.7, true, true]); es('línea viva', e.gobernador.ahora, { fps: 60, frena: 'ninguno', tirones: false });
    e.paused = true; await e.corre(2); e.paused = false; await e.corre(4); es('línea viva, sabiendo el refresco', e.gobernador.ahora, { fps: 60, frena: 'pantalla', tirones: false });
    for (const [que, u, hz, sale] of [['un refresco de más muy de vez en cuando', { media: 17.4, mitad: 16.7, ms: 16.7, js: 11, grafica: 9 }, 60, 'pantalla'], ['un refresco de más de vez en cuando', { media: 18.3, mitad: 16.7, ms: 16.7, js: 11, grafica: 9 }, 60, 'casi'], ['a tirones por el procesador', { media: 21.1, mitad: 16.7, ms: 33.3, js: 20.2, grafica: 8.3 }, 60, 'procesador'], ['a tirones por la gráfica', { media: 25, mitad: 16.7, ms: 33.3, js: 9, grafica: 18 }, 60, 'grafica'],
      ['144 Hz a 80', { media: 12.5, mitad: 13.9, ms: 13.9, js: 11, grafica: 8 }, 144, 'procesador'], ['sin saber el refresco, por el procesador', { media: 25, mitad: 25, ms: 27, js: 23, grafica: null }, 0, 'procesador'], ['ni uno ni otro', { media: 33, mitad: 33.3, ms: 33.3, js: 6, grafica: 6 }, 60, 'ninguno']]) { e.gobernador.reg.ultima = u; e.gobernador.ritmo.hz = hz; es(`línea viva: ${que}`, e.gobernador.ahora.frena, sale); }
    e.gobernador.dispose(); v = e.gobernador.partida; e.dispara('match:start'); es('al soltarlo deja de escuchar', e.gobernador.partida === v, true);
    console.info = info;
    cierra();
  })();
}
