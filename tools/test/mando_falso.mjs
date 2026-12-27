// Mandos de mentira para las pruebas: sustituye navigator.getGamepads() antes de que cargue el juego, con el mismo comportamiento que el navegador.
//
//   import { ponMandoFalso } from './mando_falso.mjs';
//   await ponMandoFalso(page);                          // antes de page.goto()
//   await page.evaluate(() => __MANDO.conecta('xbox')); // perfiles: xbox, xbox-bt, xbox-firefox, ps5, raro, raro-ejes
//   await page.evaluate(() => __MANDO.pulsa('A', 80));  // pulsa y suelta (promesa)
//   await page.evaluate(() => __MANDO.baja('RT', 1));   // mantiene (valor 0–1); sube('RT') lo suelta
//   await page.evaluate(() => __MANDO.palanca('L', x, y)); // −1..1, con «y» hacia abajo positiva, como el navegador; palanca('R', …)
//   __MANDO.desconecta(); __MANDO.vibraciones (lista de lo pedido a la vibración)
//
// Como en Chrome, el mando no aparece en la lista (null) ni salta «gamepadconnected» hasta que se pulsa un botón, y cada llamada da objetos nuevos.
const guion = () => {
  const B = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'VIEW', 'MENU', 'LS', 'RS', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'GUIDE'];
  // Cada perfil traduce el estado con nombres a botones y ejes como los entrega el navegador
  const estandar = (e) => ({ b: B.map((k) => e[k] || 0), a: [e.lx, e.ly, e.rx, e.ry] });
  const series = (e) => ({ b: [...B.map((k) => e[k] || 0), e.SHARE || 0], a: [e.lx, e.ly, e.rx, e.ry] }); // Xbox Series por Bluetooth en Linux con Brave: 18 botones (el 17 es Compartir) y 4 ejes
  const hat = (e) => [(e.RIGHT ? 1 : 0) - (e.LEFT ? 1 : 0), (e.DOWN ? 1 : 0) - (e.UP ? 1 : 0)];
  const t = (v) => (v || 0) * 2 - 1;
  const P = {
    xbox: { id: 'Xbox Wireless Controller (STANDARD GAMEPAD Vendor: 045e Product: 0b13)', mapping: 'standard', f: series, vibra: true },
    // Bluetooth en Linux sin traducir: huecos en los botones, gatillos como ejes de −1 a 1 (primero el derecho) y cruceta en dos ejes
    'xbox-bt': { id: 'Xbox Wireless Controller (Vendor: 045e Product: 0b13)', mapping: '', vibra: false,
      f: (e) => ({ b: [e.A, e.B, 0, e.X, e.Y, 0, e.LB, e.RB, 0, 0, e.VIEW, e.MENU, e.GUIDE, e.LS, e.RS].map((v) => v || 0), a: [e.lx, e.ly, e.rx, e.ry, t(e.RT), t(e.LT), ...hat(e)] }) },
    // Firefox en Linux con el controlador xpad
    'xbox-firefox': { id: '045e-02ea-Microsoft X-Box One S pad', mapping: '', vibra: false,
      f: (e) => ({ b: [e.A, e.B, e.X, e.Y, e.LB, e.RB, e.VIEW, e.MENU, e.GUIDE, e.LS, e.RS].map((v) => v || 0), a: [e.lx, e.ly, t(e.LT), e.rx, e.ry, t(e.RT), ...hat(e)] }) },
    ps5: { id: 'DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)', mapping: 'standard', f: estandar, vibra: true },
    // Un mando que no conoce nadie: solo se puede usar asignando los botones a mano
    raro: { id: 'Generic USB Joystick (Vendor: 0079 Product: 0006)', mapping: '', vibra: false,
      f: (e) => ({ b: [e.Y, e.B, e.A, e.X, e.LB, e.RB, e.LT, e.RT, e.VIEW, e.MENU, e.LS, e.RS].map((v) => v || 0), a: [e.lx, e.ly, 0, e.rx, e.ry, ...hat(e)] }) },
    // Otro desconocido, con los gatillos en ejes: descansan en −1, pero el navegador da 0 hasta que se tocan por primera vez
    'raro-ejes': { id: 'Generic USB Gamepad (Vendor: 0079 Product: 0011)', mapping: '', vibra: false,
      f: (e) => ({ b: [e.A, e.B, e.X, e.Y, e.LB, e.RB, e.VIEW, e.MENU, e.LS, e.RS].map((v) => v || 0), a: [e.lx, e.ly, e.LT === undefined ? 0 : t(e.LT), e.rx, e.ry, e.RT === undefined ? 0 : t(e.RT), ...hat(e)] }) },
  };
  let est = null, perfil = null, visto = false, hora = 0; const vibraciones = [];
  const nuevo = () => ({ lx: 0, ly: 0, rx: 0, ry: 0 });
  const foto = () => {
    const { b, a } = perfil.f(est);
    return { id: perfil.id, index: 0, connected: true, mapping: perfil.mapping, timestamp: hora, axes: a.map(Number),
      buttons: b.map((v) => ({ value: v, pressed: v > 0.12, touched: v > 0 })),
      vibrationActuator: perfil.vibra ? { type: 'dual-rumble', effects: ['dual-rumble'], playEffect: async (tipo, o) => { vibraciones.push({ tipo, ...o, t: performance.now() }); return 'complete'; }, reset: async () => 'complete' } : null };
  };
  const avisa = (n) => { const ev = new Event(n); Object.defineProperty(ev, 'gamepad', { value: foto() }); window.dispatchEvent(ev); };
  const cambia = () => { hora = performance.now(); if (perfil && !visto && B.some((k) => est[k])) { visto = true; avisa('gamepadconnected'); } };
  const M = {
    vibraciones,
    conecta(p = 'xbox') { perfil = P[p]; est = nuevo(); visto = false; cambia(); },
    desconecta() { if (!perfil) return; const v = visto; if (v) avisa('gamepaddisconnected'); perfil = est = null; visto = false; },
    baja(k, v = 1) { est[k] = v; cambia(); }, sube(k) { est[k] = 0; cambia(); },
    async pulsa(k, ms = 80) { M.baja(k); await new Promise((r) => setTimeout(r, ms)); M.sube(k); await new Promise((r) => setTimeout(r, 60)); },
    palanca(l, x, y) { est[l === 'L' ? 'lx' : 'rx'] = x; est[l === 'L' ? 'ly' : 'ry'] = y; cambia(); },
    suelta() { est = nuevo(); cambia(); },
  };
  Object.defineProperty(Navigator.prototype, 'getGamepads', { configurable: true, writable: true, value: () => [perfil && visto ? foto() : null, null, null, null] });
  window.__MANDO = M;
};
export const ponMandoFalso = (page) => page.evaluateOnNewDocument(guion);
