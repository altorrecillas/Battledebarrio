// Mandos de juego (Xbox y los demás). Se leen en cada fotograma, antes que nada: el navegador no avisa de los botones, hay que preguntarle.
//   const m = new Mando({ bus, ajustes: settings.mando, input }); m.sondea(dt); m.mantiene('PadA'); m.pulsado('PadMenu'); m.vibra(0.5, 0.2, 80);
// En partida (enJuego(true)) los botones entran en Input con su código (PadA…) y las acciones los llevan en KEYMAP. En los menús, no.
//
// Asignación a mano: guardaAsignacion({ PadA: c, …, PadRight: c, lx, ly, rx, ry }), con lo que devuelve captura() para cada uno. Las palancas se
// piden moviéndolas hacia la derecha (lx, rx) y hacia arriba (ly, ry). Lo que falte se queda como estaba.
import { CODIGOS, PALANCAS, esGatillo, identifica, familiaDe, nombreCorto, traduce, gatillosEn, conAsignacion, valorBoton, valorEje, zonaMuerta, curva } from './mandosConocidos.js';
import { completaMando, ponBotones } from '../config.js';

const N = CODIGOS.length, INDICE = Object.fromEntries(CODIGOS.map((c, i) => [c, i]));
const SI = 0.3, NO = 0.2; // gatillos: se da por pulsado al pasar de SI y por suelto al bajar de NO
const RELOJ = 33, PARADO = 90; // ms entre lecturas con el bucle del juego parado, y sin noticias suyas para darlo por parado
const PERDIDO = 0.3; // s sin verlo para darlo por desconectado
const RELEVO = 0.5; // s callado el mando en uso para que otro lo releve (hay programas que duplican el mismo mando)
const DE_FABRICA = 0.08; // lo que se descuenta a la zona muerta cuando el sistema ya pone la suya (los Xbox por Bluetooth en Linux: un 12,5 % por eje)
const reparto = ({ esquema, zurdo, apuntar, asignaciones }) => JSON.stringify([esquema, zurdo, apuntar, asignaciones]); // lo que cambia qué hace cada botón
const RATON = 80; // píxeles casi seguidos para volver al ratón: un golpe en la mesa no cuenta

/** Lo que se sabe de un mando mientras está enchufado. */
class Ficha {
  constructor(g, ajustes, t) {
    this.id = g.id;
    this.indice = g.index;
    this.mapping = g.mapping || '';
    this.nb = g.buttons.length;
    this.b = new Float32Array(this.nb); // tal como los da el navegador
    this.a = new Float32Array(g.axes.length);
    this.valor = new Float32Array(N); // ya traducidos
    this.puls = new Uint8Array(N);
    this.eje = new Float32Array(4); // lx ly rx ry, con + hacia arriba
    this.quieto = new Float32Array(4); // dónde descansa cada palanca: una que derive no cuenta como usarla
    this.viva = [false, false]; // la palanca se ha movido de verdad desde la última vez que estuvo en el centro
    this.dudoso = new Uint8Array(N); // gatillos que aún no han dicho dónde están
    this.libre = new Uint8Array(this.nb); // botones que se han visto sueltos al asignar: los hay que siempre dicen estar apretados
    this.movido = new Uint8Array(g.axes.length); // ejes que ya han marcado algo: los demás dan 0 aunque descansen en otro sitio
    this.mudo = new Uint8Array(4); // palancas que llegan como botón y aún no han dicho nada
    this.enCero = new Float32Array(2); // s que cada palanca ha estado en el 0 exacto…
    this.racha = new Float32Array(2); // …y los que lleva ahora mismo
    this.suelta = new Float32Array(2); // s parada cerca del centro sin volver al 0: o deriva, o están apuntando muy fino
    this.nucleo = /Linux/.test(navigator.userAgent) && !/Firefox/.test(navigator.userAgent) && /^(02e0|02fd|0b05|0b13|0b2[0-2])$/.test(identifica(g.id).prod); // el sistema pone zona muerta en estos
    this.actividad = false;
    this.usado = -Infinity; // cuándo se tocó por última vez
    this.lee(g);
    this.traduce(ajustes);
    for (const i of [6, 7]) { // a 0 el eje, o a medias justas el botón, es que el sistema aún no lo ha contado: no está medio apretado
      const c = this.mapa[CODIGOS[i]];
      if (c && (c.b !== undefined ? this.mapping === 'standard' && Math.abs(this.b[c.b] - 0.5) < 0.004 : c.reposo < -0.5 && this.a[c.a] === 0)) this.dudoso[i] = 1;
    }
    for (let i = 0; i < 4; i++) { const c = this.mapa[PALANCAS[i]]; if (c?.medio && !this.b[c.b]) this.mudo[i] = 1; }
    this.calcula(0, t);
    this.actividad = this.puls.some(Boolean); // el navegador lo enseña cuando se pulsa algo: es que lo están usando
    if (this.actividad) this.usado = t;
    this.quieto.set(this.eje);
  }

  get nota() { return this.asignado ? 3 : this.nb < 4 ? 0 : this.tipo !== 'supuesta' ? 3 : this.a.length >= 2 ? 1 : 0; }

  get reconocido() { return this.asignado || this.tipo !== 'supuesta'; }

  traduce(ajustes) {
    this.ajustes = ajustes;
    const suyo = ajustes.asignaciones?.[this.id];
    this.ini ??= traduce({ id: this.id, mapping: this.mapping, nb: this.nb, ejes: Array.from(this.a), botones: Array.from(this.b) });
    this.tipo = this.ini.tipo;
    this.asignado = !!suyo && Object.values(suyo).some(Boolean);
    this.mapa = this.asignado ? conAsignacion(this.ini.mapa, suyo) : this.ini.mapa;
  }

  lee(g) {
    const { buttons, axes } = g;
    for (let i = 0; i < this.nb; i++) { const q = buttons[i]; this.b[i] = typeof q === 'number' ? q : q ? q.value || (q.pressed ? 1 : 0) : 0; }
    for (let i = 0; i < this.a.length; i++) { this.a[i] = axes[i] || 0; if (this.a[i]) this.movido[i] = 1; }
    // un desconocido enseña cuáles son sus gatillos al soltarlos: los dos en −1 a la vez
    if (this.tipo === 'supuesta' && !this.gatillos && this.a.length >= 6 && this.a[5] < -0.98 && (this.a[2] < -0.98 || this.a[4] < -0.98)) {
      this.gatillos = gatillosEn(Array.from(this.a));
      this.ini = null;
      this.traduce(this.ajustes);
    }
  }

  /** Zona muerta de la palanca p: la pedida. Para mirar (que pide finura), menos lo que ya haya quitado el sistema, salvo que derive. */
  zona(p, z, mira) { return mira && this.nucleo && this.enCero[p] > 1 && this.suelta[p] < 2 ? Math.min(z, Math.max(0.02, z - DE_FABRICA)) : z; }

  /** Traduce la última lectura y mira si lo están tocando. */
  calcula(dt, t) {
    const { b, a, mapa, valor, puls, eje, quieto } = this;
    this.actividad = false;
    for (let i = 0; i < N; i++) {
      const c = mapa[CODIGOS[i]];
      let v = valorBoton(c, b, a);
      if (this.dudoso[i]) { if (Math.abs(v - 0.5) < 0.004) v = 0; else this.dudoso[i] = 0; }
      valor[i] = v;
      const antes = puls[i];
      puls[i] = v > (antes ? NO : SI) ? 1 : 0;
      if (puls[i] && !antes && (this.reconocido || c.b !== undefined)) this.actividad = true; // en un desconocido un eje puede ser un sensor de movimiento, que no para
    }
    for (let i = 0; i < 4; i++) {
      const c = mapa[PALANCAS[i]];
      if (this.mudo[i] && b[c?.b]) this.mudo[i] = 0;
      eje[i] = this.mudo[i] ? 0 : valorEje(c, b, a);
    }
    const k = Math.min(1, dt * 1.5);
    for (let p = 0; p < 2; p++) {
      const x = eje[p * 2], y = eje[p * 2 + 1], m = Math.hypot(x, y);
      this.racha[p] = m ? 0 : this.racha[p] + dt;
      if (!m) { this.enCero[p] += dt; if (this.racha[p] > 0.3) this.suelta[p] = 0; } else if (m < 0.12 && Math.hypot(x - quieto[p * 2], y - quieto[p * 2 + 1]) < 0.01) this.suelta[p] += dt;
      if (m > 0.4 && Math.hypot(x - quieto[p * 2], y - quieto[p * 2 + 1]) > 0.25) { this.viva[p] = true; if (this.reconocido) this.actividad = true; }
      quieto[p * 2] += (x - quieto[p * 2]) * k;
      quieto[p * 2 + 1] += (y - quieto[p * 2 + 1]) * k;
    }
    if (this.actividad) this.usado = t;
  }
}

export class Mando {
  constructor({ bus, ajustes = null, input = null }) {
    this.bus = bus;
    this.input = null;
    this.activo = false; // lo último que se ha usado es el mando
    this.izq = { x: 0, y: 0 }; // las dos palancas, tras la zona muerta
    this.der = { x: 0, y: 0 };
    this.mueve = { x: 0, y: 0 }; // la que anda y la que mira (cambiadas para zurdos); la de mirar, con su curva
    this.mira = { x: 0, y: 0 };
    this.lt = this.rt = 0;
    this.sonidoParado = false; // lo pone main.js: el navegador no deja sonar hasta que haya una tecla o un clic
    this.alternado = false; // apuntando, con «pulsar para apuntar»
    this.alGuardar = null; // (mando) → guarda los ajustes; lo pone main.js
    this._ajustesPuestos = false;
    this._fichas = new Map(); // índice del navegador → Ficha
    this._f = null; // la del mando en uso
    this._pad = null; // su objeto del navegador
    this._juego = false;
    this._abajo = new Uint8Array(N);
    this._puls = new Uint8Array(N); // en esta lectura
    this._solt = new Uint8Array(N);
    this._quemado = new Uint8Array(N); // lo que ya estaba pulsado al cambiar de contexto: no vale hasta soltarlo
    this._palancaQuemada = [false, false];
    this._en = new Uint8Array(N); // lo que Input tiene por pulsado
    this._oyentes = [];
    this._t = this._bucle = performance.now();
    this._raton = 0;
    this._ausente = 0;
    this._perdido = false;
    this._captura = null;
    this._previo = null; // lo último capturado: hasta que se suelte no se mira nada más
    this._vibra = { hasta: 0, fuerza: 0, desde: 0 };
    this.fallo = '';
    this.ajusta(ajustes);
    if (input) this.conecta(input);
    this._ponCss();
    this._usa('teclado', true);
    this._offs = [];
    const oye = (n, f, o) => { window.addEventListener(n, f, o); this._offs.push(() => window.removeEventListener(n, f, o)); };
    const mano = (e) => { if (e.isTrusted) this._usa('teclado'); };
    oye('keydown', mano, true);
    oye('mousedown', mano, true);
    oye('wheel', mano, { capture: true, passive: true });
    oye('mousemove', (e) => { if (e.isTrusted && this.activo) this._raton += Math.abs(e.movementX) + Math.abs(e.movementY); }, true);
    oye('gamepadconnected', () => this._late()); // hay navegadores que no enseñan nada si nadie escucha esto
    oye('gamepaddisconnected', () => this._late());
    this._reloj = setInterval(() => this._late(), RELOJ);
  }

  /** Reloj propio: solo lee si el bucle del juego está parado (cargas, avisos). */
  _late() {
    const t = performance.now(), b = this._bucle;
    if (t - b < PARADO) return;
    this.sondea(Math.min((t - this._t) / 1000, 0.25));
    this._bucle = b;
  }

  _ponCss() {
    if (document.getElementById('mando-cursor')) return;
    const s = document.createElement('style');
    s.id = 'mando-cursor';
    s.textContent = 'html[data-entrada="mando"], html[data-entrada="mando"] * { cursor: none !important; }';
    document.head.appendChild(s);
  }

  /** Desde aquí los botones entran en este Input cuando se juega. */
  conecta(input) {
    this.input = input;
    input.alReiniciar = () => this._alReiniciar();
  }

  // ------------------------------------------------------------------ lo que se consulta
  get conectado() { return !!this._f; }
  get id() { return this._f?.id || ''; }
  get nombre() { return this._f ? nombreCorto(this._f.id) : ''; }
  get familia() { return this._f ? familiaDe(this._f.id) : 'xbox'; }
  get reconocido() { return !!this._f?.reconocido; }
  /** Dónde está cada control en este mando: { PadA: { b: 0 }, …, lx: { a: 0, s: 1, reposo: 0 } }, o null. */
  get mapa() { return this._f?.mapa || null; }

  mantiene(cod) { return !!this._abajo[INDICE[cod]]; }
  pulsado(cod) { return !!this._puls[INDICE[cod]]; }
  soltado(cod) { return !!this._solt[INDICE[cod]]; }
  /** ¿Se ha pulsado algo en esta lectura? */
  get algo() { return this._puls.some(Boolean); }

  alSondear(fn) {
    this._oyentes = [...this._oyentes, fn];
    return () => { this._oyentes = this._oyentes.filter((f) => f !== fn); };
  }

  // ------------------------------------------------------------------ contexto
  enJuego(si) {
    si = !!si;
    if (si === this._juego) return;
    this._suelta();
    this._quema();
    this._juego = si;
    this.sueltaAlternado();
    if (!si) {
      this._palancaQuemada[0] = this._palancaQuemada[1] = true; // si no, el menú de pausa se movería con la palanca de andar
      this.paraVibracion();
    } else this._palancaQuemada[0] = this._palancaQuemada[1] = false;
    this._palancas();
  }

  get jugando() { return this._juego; }

  /** Con «pulsar para apuntar», deja de apuntar. */
  sueltaAlternado() {
    if (!this.alternado) return;
    this.alternado = false;
    const i = INDICE[this._botonApuntar];
    if (i !== undefined && this._en[i]) this._aInput(i, 0);
  }

  /** Lo que esté pulsado deja de valer hasta soltarlo. */
  quema() { this._suelta(); this._quema(); }

  _quema() {
    for (let i = 0; i < N; i++) {
      if (this._f?.puls[i]) this._quemado[i] = 1;
      this._abajo[i] = this._puls[i] = this._solt[i] = 0;
    }
  }

  /** Suelta en Input todo lo que venga del mando. */
  _suelta() { for (let i = 0; i < N; i++) if (this._en[i]) this._aInput(i, 0); }

  _aInput(i, si) { this._en[i] = si; this.input?.simulate(CODIGOS[i], !!si); }

  /** Input se ha vaciado (se pierde la captura del ratón o la ventana): lo que siga pulsado no vuelve a entrar hasta soltarlo. */
  _alReiniciar() {
    this._en.fill(0);
    this.alternado = false;
    this._quema();
  }

  // ------------------------------------------------------------------ ajustes
  ajusta(s) {
    const antes = this.ajustes;
    this.ajustes = completaMando(s);
    if (antes && JSON.stringify(antes) === JSON.stringify(this.ajustes)) return;
    ponBotones(this.ajustes);
    if (this.ajustes.apuntar !== 'alternar') this.sueltaAlternado();
    this._botonApuntar = this.ajustes.esquema === 'gatillos' ? 'PadLB' : 'PadLT';
    for (const f of this._fichas.values()) f.traduce(this.ajustes);
    if (!antes) return;
    if (reparto(antes) !== reparto(this.ajustes)) { this._quema(); this._suelta(); } // con los demás no: en un deslizador se mantiene la cruceta
    this.bus?.emit('mando:ajustes', {});
  }

  guardaAsignacion(mapa) { this._ponAsignacion(mapa); }

  borraAsignacion() { this._ponAsignacion(null); }

  _ponAsignacion(mapa) {
    if (!this._f) return;
    const asignaciones = { ...this.ajustes.asignaciones };
    if (mapa) asignaciones[this._f.id] = { ...mapa };
    else delete asignaciones[this._f.id];
    const s = { ...this.ajustes, asignaciones };
    if (this.alGuardar) this.alGuardar(s);
    this.ajusta(s);
  }

  // ------------------------------------------------------------------ lectura
  sondea(dt = 0) {
    this._t = this._bucle = performance.now();
    const t = this._t / 1000;
    this._raton *= Math.exp(-dt * 4);
    if (this._raton > RATON) this._usa('teclado');
    this._mira(dt, t);
    const f = this._f;
    if (this._captura) this._capturando(dt);
    for (let i = 0; i < N; i++) {
      const p = f ? f.puls[i] : 0;
      if (p && document.hidden) this._quemado[i] = 1; // con la pestaña oculta el navegador deja de contar: se quedaría pulsado
      if (this._quemado[i] && !p) this._quemado[i] = 0;
      const vale = p && !this._quemado[i] && !this._captura ? 1 : 0;
      this._puls[i] = vale && !this._abajo[i] ? 1 : 0;
      this._solt[i] = !vale && this._abajo[i] ? 1 : 0;
      this._abajo[i] = vale;
    }
    this.lt = f && !this._quemado[6] ? f.valor[6] : 0;
    this.rt = f && !this._quemado[7] ? f.valor[7] : 0;
    if (f?.actividad && !document.hidden) this._usa('mando');
    this._palancas();
    if (this._juego) this._entra();
    for (const fn of this._oyentes) { try { fn(dt); } catch (e) { console.error('[mando]', e); } }
  }

  /** Mira qué mandos hay y cuál se está usando. */
  _mira(dt, t) {
    let hay = null;
    try { hay = navigator.getGamepads?.() ?? null; this.fallo = hay ? '' : 'este navegador no deja leer mandos'; } catch (e) { this.fallo = `el navegador no deja leer mandos (${e.name})`; }
    const { _fichas: fichas } = this;
    let pad = null;
    for (let i = 0; hay && i < hay.length; i++) {
      const g = hay[i];
      if (!g || g.connected === false || !g.buttons || !g.axes) continue;
      let f = fichas.get(g.index);
      if (!f || f.id !== g.id || f.nb !== g.buttons.length || f.a.length !== g.axes.length || f.mapping !== (g.mapping || '')) {
        const era = f && f === this._f && f.id === g.id;
        f = new Ficha(g, this.ajustes, t);
        fichas.set(g.index, f);
        if (era) this._f = f; // el mismo, que ha empezado a enseñar más botones
        else if (!this._f || !this._ausente) for (let j = 0; j < N; j++) if (f.puls[j] && !this._f) this._quemado[j] = 1; // el botón con el que se despierta solo dice «estoy aquí»
      } else { f.lee(g); f.calcula(dt, t); }
      f.visto = t;
      if (f === this._f) pad = g;
    }
    for (const [i, f] of fichas) if (f.visto !== t) { fichas.delete(i); if (f === this._f) this._ausente = 1e-6; }

    // El de siempre, salvo que se toque otro mientras este está callado
    const antes = this._f;
    let otro = null;
    for (const f of fichas.values()) if (f !== antes && f.actividad && (!otro || f.nota > otro.nota)) otro = f;
    if (!antes) {
      if (!otro && !this._perdido) for (const f of fichas.values()) if (f.nota > 0 && (!otro || f.nota > otro.nota)) otro = f;
      if (otro) this._elige(otro);
    } else if (this._ausente) {
      this._ausente += dt;
      if (otro) { this._ausente = 0; this._elige(otro); } else if (this._ausente > PERDIDO) this._pierde();
    } else if (otro && (otro.nota > antes.nota || (t - antes.usado > RELEVO && (otro.nota || !antes.nota)))) this._elige(otro);
    // recién aparecido: el navegador no lo enseña hasta que se pulsa algo, aunque cuando se mira ya esté suelto
    if (this._f && !antes && this._f.reconocido && !this._juego) this._f.actividad = true;
    if (this._f && this._f !== antes) for (let i = 0; i < hay.length; i++) if (hay[i]?.index === this._f.indice) pad = hay[i];
    this._pad = pad;
  }

  _elige(f) {
    const antes = this._f;
    this._f = f;
    this._ausente = 0;
    this._perdido = false;
    if (antes && antes.id === f.id) return;
    this.bus?.emit('mando:conectado', { nombre: this.nombre, reconocido: this.reconocido });
    console.info(`[mando] ${f.id} · ${f.nb} botones y ${f.a.length} ejes · ${f.asignado ? 'asignado a mano' : f.ini.tabla}`);
  }

  _pierde() {
    const nombre = this.nombre, activo = this.activo;
    this._f = this._pad = null;
    this._ausente = 0;
    this._perdido = true;
    this._suelta();
    this._quemado.fill(0);
    this.cancelaCaptura();
    this.bus?.emit('mando:desconectado', { nombre, activo });
    this._usa('teclado');
  }

  _usa(tipo, siempre = false) {
    const m = tipo === 'mando';
    if (m) this._raton = 0;
    if (m === this.activo && !siempre) return;
    this.activo = m;
    this._raton = 0;
    document.documentElement.dataset.entrada = tipo;
    if (!m) this.paraVibracion();
    if (!siempre) this.bus?.emit('input:dispositivo', { tipo });
  }

  _palancas() {
    const f = this._f, s = this.ajustes, { izq, der, mueve, mira } = this, vale = f && !document.hidden && !this._captura;
    const mi = vale ? zonaMuerta(f.eje[0], f.eje[1], f.zona(0, s.zonaIzq, s.zurdo), izq) : (izq.x = izq.y = 0), md = vale ? zonaMuerta(f.eje[2], f.eje[3], f.zona(1, s.zonaDer, !s.zurdo), der) : (der.x = der.y = 0);
    if (f) { if (!mi) f.viva[0] = false; if (!md) f.viva[1] = false; }
    if (this._palancaQuemada[0]) { if (mi) izq.x = izq.y = 0; else this._palancaQuemada[0] = false; }
    if (this._palancaQuemada[1]) { if (md) der.x = der.y = 0; else this._palancaQuemada[1] = false; }
    // con el teclado en la mano, una palanca que derive no mueve a nadie; una que se empuja de verdad, sí
    const a = s.zurdo ? der : izq, b = s.zurdo ? izq : der, va = f && (this.activo || f.viva[s.zurdo ? 1 : 0]) ? 1 : 0, vb = f && (this.activo || f.viva[s.zurdo ? 0 : 1]) ? 1 : 0;
    mueve.x = a.x * va;
    mueve.y = a.y * va;
    const m = Math.hypot(b.x, b.y), k = m > 0 ? (vb * curva(m, s.curva)) / m : 0;
    mira.x = b.x * k;
    mira.y = b.y * k;
  }

  /** Lo que cambia en esta lectura entra en Input como si fueran teclas. */
  _entra() {
    const alterna = this.ajustes.apuntar === 'alternar' ? INDICE[this._botonApuntar] : -1;
    for (let i = 0; i < N; i++) {
      if (i === alterna) {
        if (this._puls[i]) { this.alternado = !this.alternado; this._aInput(i, this.alternado ? 1 : 0); }
      } else if (this._abajo[i] !== this._en[i]) this._aInput(i, this._abajo[i]);
    }
  }

  // ------------------------------------------------------------------ vibración
  /** fuerte: motor grave (0..1) · debil: motor agudo · ms. Una floja no corta a la fuerte que esté sonando. prueba: vibra aunque se tenga el ratón en la mano. */
  vibra(fuerte, debil, ms, { prueba = false } = {}) {
    const k = this.ajustes.vibracion, act = this._pad?.vibrationActuator || this._pad?.hapticActuators?.[0], v = this._vibra;
    if (!(k > 0) || !(this.activo || prueba) || !act) return;
    const f = Math.min(1, Math.max(0, fuerte * k)), d = Math.min(1, Math.max(0, debil * k)), t = performance.now(), fuerza = Math.max(f, d * 0.6);
    if (t < v.hasta && fuerza < v.fuerza * 0.95) return;
    if (t - v.desde < 40 && fuerza <= v.fuerza) return; // por Bluetooth no llega a más
    v.hasta = t + ms;
    v.desde = t;
    v.fuerza = fuerza;
    try {
      const p = act.playEffect ? act.playEffect('dual-rumble', { startDelay: 0, duration: ms, weakMagnitude: d, strongMagnitude: f }) : act.pulse?.(fuerza, ms);
      p?.catch?.(() => {});
    } catch { /* este mando no vibra así */ }
  }

  paraVibracion() {
    if (performance.now() > this._vibra.hasta) return;
    this._vibra.hasta = this._vibra.fuerza = 0;
    const act = this._pad?.vibrationActuator || this._pad?.hapticActuators?.[0];
    try {
      const p = act?.reset ? act.reset() : act?.pulse?.(0, 1);
      p?.catch?.(() => {});
    } catch { /* igual */ }
  }

  // ------------------------------------------------------------------ asignar a mano
  /**
   * Espera al siguiente control que se mueva y lo da como { b } o { a, s, reposo }. null: se ha cancelado (cancelaCaptura(), otra captura, 12 s sin
   * tocar nada o el mando desconectado); entonces además se llama a alCancelar. Mientras tanto los botones no hacen nada más.
   * sujeto: s con un botón apretado para dejarlo; da { sujeto: true }. Es la única salida con el mando, que aquí no hace otra cosa.
   */
  captura({ alCancelar = null, sujeto = Infinity } = {}) {
    this.cancelaCaptura();
    return new Promise((ok) => {
      const f = this._f, q = this._previo;
      if (q && (q.f !== f || performance.now() - q.hora > 1000)) this._previo = null; // aquello ya acabó
      this._captura = { ok, alCancelar, sujeto, f, t: 0, apretado: 0, espera: 0, suelto: 0, b: f ? Float32Array.from(f.b) : null, a: f ? Float32Array.from(f.a) : null, antes: f ? Uint8Array.from(f.movido) : null, cand: null };
      if (this._previo) for (let i = 0; i < f.a.length; i++) if (!q.van.includes(i)) this._captura.a[i] = q.a[i]; // dónde descansan los demás ya se sabe: puede que ya se esté moviendo el siguiente
      this._suelta();
      this._quema();
    });
  }

  cancelaCaptura() {
    const c = this._captura;
    if (!c) return;
    this._captura = this._previo = null;
    c.ok(null);
    c.alCancelar?.();
  }

  _capturando(dt) {
    const c = this._captura, f = this._f;
    c.t += dt;
    if (c.t > 12 || !f) { this.cancelaCaptura(); return; }
    if (c.f !== f || c.b.length !== f.nb || c.a.length !== f.a.length) { c.f = f; c.b = new Float32Array(f.nb); c.a = Float32Array.from(f.a); c.antes = Uint8Array.from(f.movido); c.cand = this._previo = null; } // han cogido otro mando
    let alguno = false;
    for (let i = 0; i < f.nb; i++) { if (f.b[i] < 0.2) f.libre[i] = 1; else if (f.b[i] > 0.6 && f.libre[i]) alguno = true; }
    c.apretado = alguno ? c.apretado + dt : 0;
    if (c.apretado > c.sujeto) { this._captura = this._previo = null; this._quema(); c.ok({ sujeto: true }); return; }
    if (this._previo && !this._yaSuelto(c, f, dt)) return;
    if (!c.cand) {
      let b, a;
      for (let i = 0; i < f.nb; i++) {
        if (c.b[i] > 0.4) { if (f.b[i] < 0.2) c.b[i] = 0; } else if (f.b[i] > 0.6) b ??= i;
      }
      for (let i = 0; i < f.a.length; i++) if (Math.abs(c.a[i]) <= 1.05 ? Math.abs(f.a[i] - c.a[i]) > 0.55 : Math.abs(f.a[i]) <= 1.05) a ??= i;
      if (b === undefined && a === undefined) return;
      c.cand = { b, a, v0: f.a[a], seguro: !!c.a[a] || c.antes[a] === 1, t: 0, centro: 0 };
      return;
    }
    const r = this._decideCaptura(c, f, dt);
    if (!r) return;
    this._captura = null;
    const { b, a: eje, v0 } = c.cand, suyo = r.a !== undefined, van = []; // un gatillo puede ser botón y eje a la vez: se espera a los dos
    for (let i = 0; i < f.a.length; i++) if (i === eje || Math.abs(f.a[i] - c.a[i]) > 0.3) van.push(i);
    this._previo = { f, b, eje, van, reposo: suyo ? r.reposo : c.a[eje], s: suyo ? r.s : Math.sign(v0 - c.a[eje]), a: c.a, hora: performance.now() };
    this._quema();
    c.ok(r);
  }

  /** ¿Se ha soltado ya el último control capturado? Si no, al soltarlo se tomaría por otro y quedaría apretado para siempre. */
  _yaSuelto(c, f, dt) {
    const { b, eje, van, reposo, s } = this._previo, v = f.a[eje];
    const sigue = f.b[b] > 0.3 || (eje !== undefined && (Math.abs(reposo) > 1.05 ? Math.abs(v) <= 1.05 : (v - reposo) * s > 0.3));
    if (sigue) { c.suelto = 0; c.espera += dt; } else c.suelto += dt;
    for (const i of van) c.a[i] = f.a[i];
    if (sigue ? c.espera < 4 : c.suelto < 0.05) return false; // el muelle tarda un poco en parar; y si no se mueve de ahí, es que ahí descansa
    this._previo = null;
    c.antes.set(f.movido);
    return true;
  }

  /** Qué control es el candidato, o null si aún no está claro. */
  _decideCaptura({ cand: k, a: antes, b: previos }, f, dt) {
    k.t += dt;
    if (k.t < 0.12) { // hay gatillos que son botón y eje a la vez: un momento por si llega el otro
      if (k.b === undefined) for (let i = 0; i < f.nb; i++) if (previos[i] < 0.4 && f.b[i] > 0.6) k.b = i;
      if (k.a === undefined) for (let i = 0; i < f.a.length; i++) if (antes[i] < -0.9 && f.a[i] - antes[i] > 0.55) { k.a = i; k.v0 = f.a[i]; k.seguro = true; }
      return null;
    }
    const { b, a, v0 } = k, gatillo = { a, s: 1, reposo: -1 };
    if (a === undefined) return { b };
    const reposo = antes[a], v = f.a[a], palanca = { a, s: v0 > reposo ? 1 : -1, reposo: 0 };
    if (Math.abs(reposo) > 1.05) return { a, s: v0 > 0 ? 1 : -1, reposo, v: Math.round(v0 * 7) / 7 };
    if (k.seguro) return reposo < -0.9 ? gatillo : b !== undefined ? { b } : reposo > 0.9 ? { a, s: -1, reposo: 1 } : palanca;
    if (b !== undefined) return { b };
    // Un eje que nunca había marcado nada: el navegador daba 0 sin saber dónde descansa. Se ve al soltarlo
    if ((v0 < 0 && v > 0.3) || (v0 > 0 && v < -0.7)) return gatillo;
    k.centro = Math.abs(v) < 0.25 ? k.centro + dt : 0;
    return k.centro > 0.06 || k.t > 2.5 ? palanca : null;
  }

  // ------------------------------------------------------------------ qué ve el navegador
  /** El mando en uso tal como lo da el navegador, o null. */
  crudo() {
    const f = this._f;
    return f && { id: f.id, mapping: f.mapping, botones: Array.from(f.b), ejes: Array.from(f.a) };
  }

  lista() {
    return [...this._fichas.values()].map((f) => ({ indice: f.indice, id: f.id, nombre: nombreCorto(f.id), mapping: f.mapping, botones: f.nb, ejes: f.a.length,
      reconocido: f.reconocido, tabla: f.asignado ? 'asignada a mano' : f.ini.tabla, elegido: f === this._f }));
  }

  /** Texto para copiar y mandar cuando algo no va. */
  informe() {
    const n = navigator, l = ['Battle de Barrio · informe del mando', `Navegador: ${n.userAgent}${n.brave ? ' (Brave)' : ''}`, `Sistema: ${n.userAgentData?.platform || n.platform || '?'}`,
      `Lectura de mandos: ${this.fallo || (n.getGamepads ? 'permitida' : 'no existe')}${window.isSecureContext ? '' : ' · página sin https'}`];
    const { asignaciones, ...resto } = this.ajustes;
    l.push(`Ajustes: ${JSON.stringify(resto)}`);
    if (!this._fichas.size) l.push('El navegador no enseña ningún mando. Pulsa un botón del mando con esta ventana delante.');
    for (const f of this._fichas.values()) {
      const { fab, prod } = identifica(f.id), v = (x) => +x.toFixed(2);
      l.push('', `Mando ${f.indice}${f === this._f ? ' (en uso)' : ''}: ${f.id}`, `  fabricante ${fab || '?'} · producto ${prod || '?'} · mapping «${f.mapping}» · ${f.nb} botones · ${f.a.length} ejes`,
        `  traducción: ${f.asignado ? 'asignada a mano' : f.ini.tabla}${f.reconocido ? '' : ' (a ojo)'}`,
        `  botones: ${Array.from(f.b, (x, i) => (x ? `${i}=${v(x)}` : '')).filter(Boolean).join(' ') || 'ninguno pulsado'}`, `  ejes: ${Array.from(f.a, (x, i) => `${i}=${v(x)}`).join(' ')}`,
        `  se lee como: ${CODIGOS.filter((_, i) => f.puls[i]).join(' ') || '—'} · palancas ${Array.from(f.eje, v).join(' ')}`,
        `  mapa: ${[...CODIGOS, ...PALANCAS].map((k) => { const c = f.mapa[k]; return `${k}=${!c ? '—' : c.b !== undefined ? `b${c.b}` : `a${c.a}${c.s > 0 ? '+' : '−'}`}`; }).join(' ')}`);
    }
    if (this._pad) l.push(`Vibración: ${this._pad.vibrationActuator || this._pad.hapticActuators?.[0] ? 'sí' : 'no'}`);
    return l.join('\n');
  }

  dispose() {
    clearInterval(this._reloj);
    for (const off of this._offs) off();
    this._oyentes = [];
  }
}
