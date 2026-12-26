// La parte de Equipo.js de tools/test/calidad.mjs: aparato, clase de partida, ajustes guardados, decisión tras la prueba corta e informe.
const P = (s) => new URLSearchParams(s);
export default function equipo({ E, es, parte, cierra }) {
  parte('quién manda: la dirección o el juego');
  for (const [q, manda] of [
    ['', false], ['map=albanchez', false], ['fps=1', false], ['dynres=0', false], ['quality=nada', false], ['auto=0', true], ['quality=low', true], ['quality=low&auto=1', true],
    ['dev=1&auto=1', false], ['dev=1&auto=1&quality=ultra', true],
    // cómo abren el juego las pruebas del proyecto: en ninguna puede elegir otra calidad
    ['quality=medium&dynres=0&map=calle_del_sol', true], ['dev=1&fps=1&quality=high', true], ['fps=1&quality=high', true], ['dev=1&nobots=1&quality=high&dynres=0', true], ['dev=1&quality=low&dynres=0', true],
    ['matlab=1&quality=ultra&dynres=0&ss=0', true], ['dev=1&nobots=1', true], ['dev=1', true], ['bench=20', true], ['cam=1,2,3', true], ['freecam=1', true],
  ]) es(`?${q}`, E.mandaLaDireccion(P(q)), manda);
  cierra();

  parte('ajustes guardados por versiones anteriores');
  for (const [que, de, q, auto] of [
    ['nunca se ha guardado nada', {}, undefined, true], ['alta, guardada sin que nadie la eligiera', { quality: 'high', fov: 90 }, 'high', true], ['baja, elegida', { quality: 'low' }, 'low', false], ['ultra, elegida', { quality: 'ultra' }, 'ultra', false],
    ['marca nueva: alta elegida', { quality: 'high', autoQuality: false }, 'high', false], ['marca nueva: media automática', { quality: 'medium', autoQuality: true }, 'medium', true], ['calidad que no existe', { quality: 'extrema' }, undefined, true], ['marca rota', { quality: 'medium', autoQuality: 'sí' }, 'medium', false],
  ]) { const m = E.migra(de); es(que, [m.quality, m.autoQuality], [q, auto]); if (de.fov) es('lo demás no se toca', m.fov, 90); }
  es('carga y límite rotos', [E.migra({ carga: 'x' }).carga, E.migra({ limite: 'x' }).limite, E.migra({ carga: 'minima', limite: 72 }).carga, E.migra({ carga: 'minima', limite: 72 }).limite], [undefined, undefined, 'minima', 72]);
  { const de = { quality: 'high' }; E.migra(de); es('no cambia lo que se le da', de, { quality: 'high' }); }
  cierra();

  parte('aparato, sistema y navegador');
  const W = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36', M = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Safari/605.1.15';
  for (const [que, o, tipo, so, nav] of [
    ['Windows, Chrome', { ua: W, plataforma: 'Win32' }, 'ordenador', 'Windows', 'Chrome 143'], ['Windows con pantalla táctil', { ua: W, plataforma: 'Win32', toques: 10 }, 'ordenador', 'Windows', 'Chrome 143'], ['Edge', { ua: `${W} Edg/143.0.0.0`, plataforma: 'Windows' }, 'ordenador', 'Windows', 'Edge 143'],
    ['Mac, Safari', { ua: M, plataforma: 'MacIntel' }, 'ordenador', 'Mac', 'Safari 26'], ['iPad que se hace pasar por Mac', { ua: M, plataforma: 'MacIntel', toques: 5 }, 'tableta', 'Mac', 'Safari 26'],
    ['iPhone', { ua: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1', plataforma: 'iPhone', toques: 5 }, 'movil', 'iOS', 'Safari 26'],
    ['Android', { ua: 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36', plataforma: 'Linux armv81', toques: 5, movil: true }, 'movil', 'Android', 'Chrome 143'],
    ['tableta Android', { ua: 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36', plataforma: 'Linux armv81', toques: 5 }, 'tableta', 'Android', 'Chrome 143'],
    ['Linux, Firefox', { ua: 'Mozilla/5.0 (X11; Linux x86_64; rv:146.0) Gecko/20100101 Firefox/146.0', plataforma: 'Linux x86_64' }, 'ordenador', 'Linux', 'Firefox 146'], ['Chromebook', { ua: W.replace('Windows NT 10.0; Win64; x64', 'X11; CrOS x86_64 14541.0.0'), plataforma: 'Linux x86_64' }, 'ordenador', 'ChromeOS', 'Chrome 143'],
  ]) es(que, [E.tipoDeAparato(o), E.sistemaDe(o), E.navegadorDe(o.ua)], [tipo, so, nav]);
  cierra();

  parte('con qué se empieza');
  for (const [que, o, calidad, carga] of [
    ['integrada', { clase: 'baja', nucleos: 8 }, 'low', 'completa'], ['media', { clase: 'media', nucleos: 12 }, 'medium', 'completa'], ['buena', { clase: 'alta', nucleos: 16 }, 'high', 'completa'], ['sin nombre', { clase: null, nucleos: 8 }, 'medium', 'completa'],
    ['buena gráfica, cuatro hilos', { clase: 'alta', nucleos: 4 }, 'high', 'aliviada'], ['el navegador dice procesador de nivel 2', { clase: 'media', nucleos: 16, nivelCpu: 2 }, 'medium', 'aliviada'], ['y de nivel 4 con cuatro hilos', { clase: 'media', nucleos: 4, nivelCpu: 4 }, 'medium', 'completa'],
    ['no se sabe nada', {}, 'medium', 'completa'], ['dibuja el procesador', { clase: 'sin', nucleos: 8 }, 'medium', 'completa'],
  ]) { const r = E.dePartida(o); es(que, [r.calidad, r.carga], [calidad, carga]); }
  cierra();

  parte('decisión tras la prueba corta');
  const K = E.PARTIDA, j = (ms) => ms / K.js, g = (ms) => ms / K.grafica; // en ms de partida
  for (const [que, o, calidad, carga, ofrece] of [
    ['cabe todo', { calidad: 'high', carga: 'completa', js: j(9), grafica: g(9) }, 'high', 'completa', null], ['no cabe el procesador', { calidad: 'high', carga: 'completa', js: j(18), grafica: g(9) }, 'high', 'aliviada', null], ['ni aliviado: no baja más antes de jugar', { calidad: 'high', carga: 'aliviada', js: j(30), grafica: g(9) }, 'high', 'aliviada', null],
    ['gráfica pasada por poco: de eso se encarga el regulador', { calidad: 'high', carga: 'completa', js: j(9), grafica: g(16) }, 'high', 'completa', null], ['gráfica muy pasada', { calidad: 'high', carga: 'completa', js: j(9), grafica: g(18) }, 'medium', 'completa', null], ['muchísimo: un escalón y no más', { calidad: 'high', carga: 'completa', js: j(9), grafica: g(60) }, 'medium', 'completa', null],
    ['en Baja la meta son 30', { calidad: 'low', carga: 'completa', js: j(9), grafica: g(25) }, 'low', 'completa', null], ['en Baja no hay más que bajar', { calidad: 'low', carga: 'completa', js: j(9), grafica: g(60) }, 'low', 'completa', null], ['los dos', { calidad: 'medium', carga: 'completa', js: j(20), grafica: g(30) }, 'low', 'aliviada', null],
    ['a Media le sobra: se ofrece Alta', { calidad: 'medium', carga: 'completa', js: j(9), grafica: g(5) }, 'medium', 'completa', 'high'], ['a Alta le sobra algo: Ultra no', { calidad: 'high', carga: 'completa', js: j(9), grafica: g(6) }, 'high', 'completa', null], ['a Alta le sobra mucho: se ofrece Ultra', { calidad: 'high', carga: 'completa', js: j(9), grafica: g(3) }, 'high', 'completa', 'ultra'],
    ['sin cronómetro, va lento y el procesador descansa', { calidad: 'high', carga: 'completa', js: 6, ms: 40, hz: 60 }, 'medium', 'completa', null], ['sin cronómetro, va lento por el procesador', { calidad: 'high', carga: 'completa', js: 30, ms: 34, hz: 60 }, 'high', 'aliviada', null], ['sin cronómetro, va bien: ni baja ni ofrece', { calidad: 'medium', carga: 'completa', js: 4, ms: 16.7, hz: 60 }, 'medium', 'completa', null],
    ['sin cronómetro, pantalla de 30', { calidad: 'medium', carga: 'completa', js: 4, ms: 33.3, hz: 30 }, 'medium', 'completa', null],
    ['lentísimo: baja y alivia sin saber quién frena', { calidad: 'medium', carga: 'completa', js: 300, ms: 420, hz: 60, lento: true }, 'low', 'aliviada', null], ['lentísimo en Baja', { calidad: 'low', carga: 'aliviada', js: 9, ms: 420, hz: 60, lento: true }, 'low', 'aliviada', null],
  ]) { const r = E.decide(o); es(que, [r.calidad, r.carga, r.ofrece], [calidad, carga, ofrece]); }
  { // Ultra no sale nunca sola, y la prueba baja como mucho un escalón
    let ultra = 0, saltos = 0;
    for (const calidad of ['low', 'medium', 'high']) for (let G = 0.5; G < 90; G += 1.5) for (const J of [2, 9, 40]) { const r = E.decide({ calidad, carga: 'completa', js: J, grafica: G }), n = E.CALIDADES.indexOf(calidad) - E.CALIDADES.indexOf(r.calidad); if (r.calidad === 'ultra') ultra++; if (n < 0 || n > 1) saltos++; }
    es('Ultra nunca sola', ultra, 0); es('nunca sube ni baja dos de una vez', saltos, 0);
  }
  cierra();

  parte('lo recordado');
  const r = { rev: E.REVISION, gpu: 'X', motor: 'WebGPU', calidad: 'medium', carga: 'aliviada' };
  for (const [que, v, ok] of [['vale', r, true], ['otra gráfica', { ...r, gpu: 'Y' }, false], ['otro motor', { ...r, motor: 'WebGL2' }, false], ['el juego dibuja distinto', { ...r, rev: E.REVISION - 1 }, false], ['nada', null, false], ['vacío', {}, false], ['roto', { ...r, calidad: 'x' }, false], ['ultra no se recuerda como automática', { ...r, calidad: 'ultra' }, false]]) es(que, E.recuerdoVale(v, 'X', 'WebGPU'), ok);
  for (const [que, o, ok] of [['portátil Windows con Intel', { sistema: 'Windows', tipo: 'ordenador', marca: 'intel', integrada: true }, true], ['Windows con GeForce', { sistema: 'Windows', tipo: 'ordenador', marca: 'nvidia', integrada: false }, false], ['Linux con Intel', { sistema: 'Linux', tipo: 'ordenador', marca: 'intel', integrada: true }, false], ['Mac', { sistema: 'Mac', tipo: 'ordenador', marca: 'apple', integrada: true }, false]]) es(`aviso de dos gráficas: ${que}`, E.quizaDosGraficas(o), ok);
  cierra();

  parte('informe');
  const base = { version: 'v0.44', grafica: 'NVIDIA GeForce RTX 3060 Ti', familia: 'nvidia ampere', sistema: 'Windows', navegador: 'Chrome 143', tipo: 'ordenador', nucleos: 16, nivelCpu: 0, memoria: 32, ventana: '1920×1080', densidad: 1, hz: 144, lienzo: '1920×1080', motor: 'WebGPU', calidad: 'high', auto: true, carga: 'completa', cargaAuto: true, escala: 1, limite: 0, prueba: null, partida: null, texturasMB: 900, ligeras: false, dibujos: 1200, triangulos: 3.2e6, caidas: 0 };
  const llena = E.redacta({ ...base, prueba: { js: 6.12, grafica: null, con: 'high' }, partida: { mapa: 'Albanchez', seg: 312, media: 9, p50: 8.4, p90: 13.4, p99: 21, lentos: [12, 1], js: [6, 9, 14], grafica: null, frena: { procesador: 10, grafica: 0, ninguno: 0, nada: 90 }, cambios: [{ s: 40, que: 'carga', de: 'completa', a: 'aliviada', por: 'procesador' }], creados: 0 } });
  es('sin partida ni prueba, seis líneas', E.redacta(base).split('\n').length, 6);
  es('completo: ni «undefined» ni «NaN»', /undefined|NaN|null|\[object/.test(llena), false);
  es('con coma decimal', /p90 13,4/.test(llena), true);
  if (process.argv.includes('--detalle')) console.log(llena);
  cierra();
}
