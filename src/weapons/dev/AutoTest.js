// Modo de prueba automática del arma (solo se activa con parámetros de URL). Inyecta entradas con
// input.simulate() y puede congelar el tiempo para capturar fotogramas exactos.
//
//   autofire=1|hold|burst|tap   disparo (mantener / ráfagas / disparos sueltos)   firefor=S  tapint=S
//   ads=1|T                     apuntar desde T (s)          wstart=T  inicio de las pruebas (def. 1.2)
//   wreload=T  nade=T [cook=S]  knife=T  inspect=T  switch=T  slot2=1  jump=T  breath=T
//   move=1  sprint=1  crouch=1  strafe=1  turn=gradosPorSegundo
//   freeze=T                    congela el tiempo en T (engine.time.scale = 0)
//   freezeOnShot=N [freezeDelay=S]  congela tras el disparo N
//   slowmo=0.25                 cámara lenta
//   keys=KeyR@2:0.1,Mouse0@3:1  teclas genéricas (código@inicio[:duración])
const PARAMS = ['autofire', 'ads', 'wreload', 'nade', 'knife', 'inspect', 'switch', 'slot2', 'jump', 'breath', 'move', 'sprint', 'crouch', 'strafe', 'turn', 'freeze', 'freezeOnShot', 'slowmo', 'keys', 'wtest'];

export class AutoTest {
  static fromURL(ws) {
    if (typeof location === 'undefined') return null;
    const p = new URLSearchParams(location.search);
    if (!PARAMS.some((k) => p.has(k))) return null;
    return new AutoTest(ws, p);
  }

  constructor(ws, p) {
    this.ws = ws;
    this.p = p;
    this.t = 0;
    this.shots = 0;
    this.frozen = false;
    this.freezeAt = p.has('freeze') ? Number(p.get('freeze')) : Infinity;
    this.freezeOnShot = p.has('freezeOnShot') ? Number(p.get('freezeOnShot')) : 0;
    this.freezeDelay = Number(p.get('freezeDelay') || 0);
    this.start = Number(p.get('wstart') || 1.2);
    this.events = [];
    const num = (k, d) => (p.has(k) ? Number(p.get(k) || d) : null);
    const at = (k, code, dur = 0.06) => {
      const v = num(k, this.start);
      if (v != null && Number.isFinite(v)) this.events.push({ code, t: v, dur, done: false, down: false });
    };
    at('wreload', 'KeyR');
    at('knife', 'KeyV');
    at('inspect', 'KeyI');
    at('switch', 'KeyQ');
    at('jump', 'Space', 0.1);
    if (p.has('nade')) at('nade', 'KeyG', Math.max(0.06, Number(p.get('cook') || 0) + 0.3));
    if (p.has('slot2')) this.events.push({ code: 'Digit2', t: 0.05, dur: 0.05, done: false, down: false });
    if (p.has('breath')) at('breath', 'ShiftLeft', 60);
    if (p.has('keys')) {
      for (const tok of p.get('keys').split(',')) {
        const m = tok.match(/^(\w+)@([\d.]+)(?::([\d.]+))?$/);
        if (m) this.events.push({ code: m[1], t: Number(m[2]), dur: Number(m[3] || 0.06), done: false, down: false });
      }
    }
    this.fire = p.get('autofire');
    this.fireFor = Number(p.get('firefor') || 1e9);
    this.tapInt = Number(p.get('tapint') || 0.32);
    this.ads = p.has('ads') ? (p.get('ads') === '1' || p.get('ads') === '' ? this.start - 0.4 : Number(p.get('ads'))) : null;
    this.turn = Number(p.get('turn') || 0);
    if (p.has('slowmo')) ws.engine.time.scale = Number(p.get('slowmo')) || 0.25;
    if (typeof window !== 'undefined') window.__BDB_WEAPONS = ws;
    console.info('[weapons] autotest activo', Object.fromEntries(p.entries()));
  }

  onShot() {
    this.shots++;
    if (this.freezeOnShot && this.shots === this.freezeOnShot) this.freezeAt = Math.min(this.freezeAt, this.t + this.freezeDelay);
  }

  update(dt) {
    if (this.frozen) return;
    const input = this.ws.input;
    this.t += dt;
    const t = this.t;
    const hold = (code, on) => {
      if (on !== input.down.has(code)) input.simulate(code, on);
    };
    // disparo
    if (this.fire) {
      const ft = t - this.start;
      let on = false;
      if (ft >= 0 && ft < this.fireFor) {
        if (this.fire === 'burst') on = ft % 1.25 < 0.36;
        else if (this.fire === 'tap') on = ft % this.tapInt < 0.05;
        else on = true;
      }
      hold('Mouse0', on);
    }
    if (this.ads != null) hold('Mouse2', t >= this.ads);
    if (this.p.has('move') || this.p.has('sprint')) hold('KeyW', t >= 0.3);
    if (this.p.has('sprint')) hold('ShiftLeft', t >= 0.3);
    if (this.p.has('crouch')) hold('KeyC', t >= 0.3);
    if (this.p.has('strafe')) {
      const s = Math.floor(t / 1.1) % 2 === 0;
      hold('KeyD', t >= 0.3 && s);
      hold('KeyA', t >= 0.3 && !s);
    }
    if (this.turn) {
      const sens = 0.0022 * (this.ws.engine.settings?.sensitivity || 1);
      input.mouse.dx += (Math.sin(t * 1.3) * this.turn * Math.PI / 180 * dt) / sens;
    }
    for (const e of this.events) {
      if (e.done) continue;
      if (!e.down && t >= e.t) {
        input.simulate(e.code, true);
        e.down = true;
      } else if (e.down && t >= e.t + e.dur) {
        input.simulate(e.code, false);
        e.done = true;
      }
    }
    if (t >= this.freezeAt) {
      this.frozen = true;
      this.ws.engine.time.scale = 0;
      if (typeof window !== 'undefined') window.__BDB_WFROZEN = true;
      console.info(`[weapons] congelado en t=${t.toFixed(2)} s, disparos=${this.shots}`);
    }
  }

  dispose() {}
}
