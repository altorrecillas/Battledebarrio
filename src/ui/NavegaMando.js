// Menús con el mando y con las flechas del teclado: foco visible, movimiento por posición y barra de ayuda abajo.
//   const nav = new NavegaMando({ mando, bus });   hay uno por página: si ya existe, el constructor devuelve ese y le pone lo que se le pase
//   nav.olvida(raiz)      la próxima vez que se abra esa pantalla, el foco empieza donde toca y no donde se dejó
//   nav.aviso(texto)      aviso discreto arriba, solo en los menús (en partida los da el HUD)
//
// No sabe de pantallas concretas: mira cuál es la capa visible de más arriba y lee del documento lo que hace falta:
//   data-foco="1"        dónde empieza el foco (el número más bajo que se vea)
//   data-volver="Texto"  lo que se pulsa con B o Esc, y cómo se llama en la barra
//   data-ayuda="Texto"   qué hace A sobre ese elemento (si no, «Elegir»)
//   data-luego="css"     adónde va el foco después de elegirlo
//   data-arriba="css"    adónde va con la dirección arriba, si no es lo que tiene encima
//   data-captura         en la capa: el mando está ocupado (se prueba o se asignan botones) y no mueve el menú
//   raiz.atajos = { PadX: ['Texto', fn] }
import { el, uiRoot, uiSound } from './dom.js';
import { boton, enlazaGlifos } from './glifos.js';
import './mando.css';

const SE_PULSA = 'button, input, [role="switch"], a[href]';
const FLECHA = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' };
const ESPERA = 380, REPITE = 115, REPITE_VALOR = 60; // ms al mantener una dirección
const VIGILA = ['PadA', 'PadB', 'PadX', 'PadY', 'PadLB', 'PadRB', 'PadMenu'];

const seVe = (e) => e.isConnected && e.getClientRects().length > 0;
const esTexto = (e) => e?.tagName === 'TEXTAREA' || (e?.tagName === 'INPUT' && e.type === 'text');
const pegado = (e) => getComputedStyle(e).position === 'sticky';
const esValor = (e) => e?.tagName === 'INPUT' && e.type === 'range';
const calma = matchMedia('(prefers-reduced-motion: reduce)');

export class NavegaMando {
  static actual = null;

  constructor({ mando = null, bus = null } = {}) {
    const ya = NavegaMando.actual;
    if (ya) { ya.conecta({ mando, bus }); return ya; }
    NavegaMando.actual = this;
    this.mando = null;
    this.bus = null;
    this.modo = null; // quién mueve el foco: 'mando', 'teclas' o null (ratón: no se ve nada)
    this.foco = null;
    this.raiz = null; // capa de arriba
    this.tipo = '';
    this._donde = new WeakMap(); // capa → dónde estaba el foco
    this._quieto = true; // no se ha movido desde que se abrió la capa: si llega algo mejor (las tarjetas de mapa), el foco va allí
    this._dir = null;
    this._veces = 0;
    this._cuando = 0;
    this._traga = false;
    this.perdido = -1e9; // cuándo se desconectó el mando que se estaba usando (lo dice el menú de pausa)
    this._oculto = -1e9;

    // listas vivas: mirar cuál es la capa no cuesta nada durante la partida
    const clase = (c) => document.getElementsByClassName(c);
    this._v = { enteras: clase('av-entera'), tarjetas: clase('av-tarjeta'), menus: clase('bdb-menu'), pausas: clase('bdb-pause') };

    this.barra = el('div.bdb-ui.nm-barra', { 'aria-hidden': 'true' });
    document.body.appendChild(this.barra); // fuera de #ui-root: también se ve sobre la pantalla de carga
    this._firmaBarra = '';

    addEventListener('keydown', (e) => this._tecla(e), true);
    addEventListener('keyup', (e) => { if (e.code === this._teclaViva) this._teclaViva = null; }, true);
    addEventListener('pointermove', (e) => { if (this.modo === 'teclas' && Math.abs(e.movementX) + Math.abs(e.movementY) > 2) this._esconde(); }, { passive: true });
    addEventListener('pointerdown', () => { this._tapado = this.modo === 'mando'; if (this.modo === 'teclas') this._esconde(); }, true);
    // con el mando los menús no atienden al puntero (mando.css): el clic con el que se vuelve al ratón caería en lo de detrás
    addEventListener('click', (e) => {
      if (!this._tapado || !e.isTrusted) return;
      this._tapado = false;
      const b = this.raiz && document.elementFromPoint(e.clientX, e.clientY)?.closest(SE_PULSA);
      if (b && !b.contains(e.target)) b.click();
    }, true);
    addEventListener('resize', () => { if (this.modo && this.foco) this._asegura(this.foco, false); });
    this._ojo = new MutationObserver(() => this._cuida());
    this.conecta({ mando, bus });
  }

  /** Mando y bus pueden llegar después: sin ellos funciona el teclado. */
  conecta({ mando, bus }) {
    if (bus && bus !== this.bus) {
      this.bus = bus;
      bus.on('mando:conectado', (e) => this.aviso(`Mando conectado: ${e?.nombre || 'sin nombre'}`, e?.reconocido === false ? 'Faltan por asignar sus botones' : ''));
      bus.on('mando:desconectado', (e) => { if (e?.activo !== false) this.perdido = performance.now(); this.aviso('Mando desconectado', e?.nombre || ''); this._mira(); });
      bus.on('input:dispositivo', () => this._mira());
    }
    if (mando && mando !== this.mando) {
      this.mando = mando;
      this._quita?.();
      this._quita = mando.alSondear(() => this._sondea());
    }
    enlazaGlifos({ mando: this.mando, bus: this.bus });
    this._mira();
  }

  olvida(raiz) {
    this._donde.delete(raiz);
    if (raiz === this.raiz) this.raiz = null;
  }

  // ------------------------------------------------------------------ capas
  /** Deja en this.tipo y devuelve la capa visible de más arriba. null: jugando, o cargando sin nada que pulsar. */
  _capa() {
    const { enteras, menus, pausas } = this._v;
    if (enteras.length) { this.tipo = 'aviso'; return enteras[enteras.length - 1]; }
    const carga = (this._carga ??= document.getElementById('loading'));
    if (carga && !carga.classList.contains('hidden')) {
      const b = (this._reintentar ??= document.getElementById('loading-retry'));
      this.tipo = b?.style.display === 'block' ? 'carga' : 'tapada';
      return this.tipo === 'carga' ? carga : null;
    }
    const clic = (this._clic ??= document.getElementById('click-to-play'));
    if (clic?.style.display === 'flex') { this.tipo = 'clic'; return clic; }
    const enPausa = pausas[0]?.classList.contains('open'), r = enPausa ? pausas[0] : menus[0]?.classList.contains('open') ? menus[0] : null;
    this.tipo = enPausa ? 'pausa' : r ? 'menu' : '';
    for (let h = r?.lastElementChild; h; h = h.previousElementSibling) if (h.matches('.bdb-confirm, .bdb-panel')) return h;
    return r;
  }

  /** Pone al día la capa y el modo. */
  _mira() {
    const raiz = this._capa();
    const conMando = !!this.mando?.activo;
    if (conMando && this.modo !== 'mando') {
      // El primer toque solo enseña el foco: nadie sabía aún qué iba a pulsar. Salvo si hay una única cosa que hacer, o si se acaba de esconder
      this._traga = this.tipo !== 'clic' && this.tipo !== 'carga' && this.tipo !== 'aviso' && performance.now() - this._oculto > 1500;
      this._modo('mando');
    } else if (!conMando && this.modo === 'mando' && this.mando) this._esconde();
    if (raiz !== this.raiz) {
      this.raiz = raiz;
      if (!raiz) this._cartel?.remove(); // de vuelta a la partida, los avisos son del HUD
      this._suelta();
      this._dir = null;
      this._quieto = true;
      this._ojo.disconnect();
      if (raiz) this._ojo.observe(raiz, { childList: true, subtree: true });
    }
    if (this.modo && raiz && !this.foco) this._empieza();
    if (raiz || this._firmaBarra) this._ayuda(); // jugando no hay nada que hacer aquí
  }

  _modo(m) {
    this.modo = m;
    document.documentElement.dataset.navega = m;
    const a = document.activeElement;
    if (a && a !== document.body && this.raiz?.contains(a) && !esTexto(a)) { // lo último que se pulsó con el ratón
      if (!this.foco && this._sirve(a)) this.foco = a;
      a.blur();
    }
    this.foco?.classList.add('nm-foco');
  }

  _esconde() {
    this.modo = null;
    this._oculto = performance.now();
    delete document.documentElement.dataset.navega;
    this.foco?.classList.remove('nm-foco');
    this._ayuda();
  }

  _sirve(e) { return e.matches(SE_PULSA) && !e.disabled && !e.matches('.p-close') && seVe(e); }

  /** Todo lo que se puede enfocar en la capa. La tarjeta de avisos no tapa el menú: cuenta como una parte más. */
  _lista() {
    if (!this.raiz) return [];
    const l = [...this.raiz.querySelectorAll(SE_PULSA)];
    if (this.tipo === 'menu' || this.tipo === 'pausa') for (const t of this._v.tarjetas) l.push(...t.querySelectorAll(SE_PULSA));
    return l.filter((e) => this._sirve(e));
  }

  _empieza() {
    if (this.tipo === 'clic') return;
    const antes = this._donde.get(this.raiz);
    if (antes) { const e = this._parecido(antes); if (e) { this._quieto = false; this._pon(e, { suave: false }); return; } }
    const e = this._inicial();
    if (e) this._pon(e, { suave: false });
  }

  _inicial() {
    const l = this._lista().filter((e) => this.raiz.contains(e));
    let mejor = null, n = Infinity;
    for (const e of l) if (e.dataset.foco && Number(e.dataset.foco) < n) { n = Number(e.dataset.foco); mejor = e; }
    return this._elegida(mejor || l.find((e) => !e.closest('.bdb-tabs')) || l[0] || null);
  }

  /** A un grupo de opciones se entra por la elegida: con la primera, una A de más la cambiaría. */
  _elegida(e) {
    const g = e?.closest('.bdb-seg, .bdb-tabs');
    return (g && [...g.children].find((x) => x.classList.contains('sel') && this._sirve(x))) || e;
  }

  // ------------------------------------------------------------------ foco
  /** Lo que hace falta para reconocer un elemento si lo rehacen. */
  _huella(e) {
    const r = e.getBoundingClientRect(), fila = e.closest('.bdb-row');
    return { e, x: r.left + r.width / 2, y: r.top + r.height / 2, fila: fila?.querySelector('label')?.firstChild?.textContent || '', texto: e.textContent, que: e.tagName + (e.type || '') };
  }

  _parecido(h) {
    const l = this._lista();
    if (l.includes(h.e)) return h.e;
    const fila = l.filter((e) => e.tagName + (e.type || '') === h.que && (e.closest('.bdb-row')?.querySelector('label')?.firstChild?.textContent || '') === h.fila);
    const igual = fila.find((e) => e.textContent === h.texto);
    if (igual) return igual;
    if (h.fila && fila.length) return fila.find((e) => e.classList.contains('sel')) || fila[0];
    let mejor = null, d = 160; // lo que haya quedado en su sitio
    for (const e of l) {
      const r = e.getBoundingClientRect(), k = Math.hypot(r.left + r.width / 2 - h.x, r.top + r.height / 2 - h.y);
      if (k < d) { d = k; mejor = e; }
    }
    return mejor;
  }

  _suelta() {
    this.foco?.classList.remove('nm-foco');
    this.foco = null;
  }

  _pon(e, { sonido = false, suave = true } = {}) {
    if (this.foco !== e) {
      if (esTexto(document.activeElement)) document.activeElement.blur(); // así se guarda lo escrito
      this._suelta();
      this.foco = e;
      if (sonido) uiSound(this.bus, 'hover');
    }
    if (this.modo) e.classList.add('nm-foco');
    this._donde.set(this.raiz, this._huella(e));
    this._asegura(e, suave);
    this._ayuda();
  }

  /** El contenido ha cambiado: si se han llevado lo enfocado se busca lo que ocupa su lugar. */
  _cuida() {
    if (!this.modo) return;
    if (this._capa() !== this.raiz) { this._mira(); return; }
    if (this.foco && seVe(this.foco)) {
      const mejor = this._quieto ? this._inicial() : null;
      if (mejor?.dataset.foco && mejor !== this.foco && Number(mejor.dataset.foco) < Number(this.foco.dataset.foco || 99)) this._pon(mejor, { suave: false });
      else this._asegura(this.foco, false);
      return;
    }
    const h = this._donde.get(this.raiz);
    this._suelta();
    const e = (h && this._parecido(h)) || this._inicial();
    if (e) this._pon(e, { suave: false });
    else this._ayuda();
  }

  _panel(e = this.raiz) { return e?.closest?.('.bdb-panel') || null; }

  /** Desplaza el panel lo justo para que se vea entero, con el título de su grupo, sin que lo tape el botón pegado abajo. */
  _asegura(e, suave = true) {
    const p = this._panel(e);
    if (!p || p.scrollHeight <= p.clientHeight + 1 || pegado(e)) return;
    const m = p.getBoundingClientRect(), q = (e.closest('.bdb-row') || e).getBoundingClientRect(), pie = [...p.querySelectorAll('.bdb-go')].find(pegado);
    const alto = m.top + 46, bajo = m.bottom - 18 - (pie && pie !== e ? pie.offsetHeight + 6 : 0);
    let d = 0;
    if (q.bottom > bajo) d = q.bottom - bajo;
    if (q.top - d < alto) d = q.top - alto;
    if (Math.abs(d) < 1) return;
    let a = p.scrollTop + d;
    if (d < 0 && a < 70) a = 0; // casi arriba: que se vea el título
    this._rueda(p, a, suave);
  }

  _rueda(p, a, suave) { p.scrollTo({ top: a, behavior: suave && !calma.matches ? 'smooth' : 'instant' }); }

  /** Sitio de un elemento. En vertical, un control cuenta como su fila entera; el botón pegado abajo, como si estuviera al final del panel. */
  _sitio(e, vertical) {
    const r = ((vertical && e.closest('.bdb-row')) || e).getBoundingClientRect(), c = { l: r.left, r: r.right, t: r.top, b: r.bottom };
    if (e.classList.contains('bdb-go') && pegado(e)) {
      const p = this._panel(e);
      if (p) { c.b = p.getBoundingClientRect().top - p.scrollTop + p.scrollHeight - 28; c.t = c.b - r.height; }
    }
    c.x = (c.l + c.r) / 2;
    c.y = (c.t + c.b) / 2;
    return c;
  }

  _vecino(dir) {
    const vertical = dir === 'up' || dir === 'down', mas = dir === 'down' || dir === 'right';
    const enTarjeta = (e) => !!e.closest('.av-tarjeta');
    const f = this.foco, a = this._sitio(f, vertical), deTarjeta = enTarjeta(f);
    let mejor = null, nota = Infinity;
    for (const e of this._lista()) {
      if (e === f || (vertical && e.closest('.bdb-row') && e.closest('.bdb-row') === f.closest('.bdb-row'))) continue;
      const b = this._sitio(e, vertical);
      const avance = vertical ? b.y - a.y : b.x - a.x;
      if (mas ? avance < 4 : avance > -4) continue;
      const largo = Math.max(0, vertical ? (mas ? b.t - a.b : a.t - b.b) : (mas ? b.l - a.r : a.l - b.r));
      const hueco = Math.max(0, vertical ? Math.max(b.l - a.r, a.l - b.r) : Math.max(b.t - a.b, a.t - b.b));
      if (!vertical && hueco > 12 && enTarjeta(e) === deTarjeta) continue; // de lado no se cambia de renglón
      const n = largo + hueco * 2.5 + 0.15 * Math.abs(vertical ? b.x - a.x : b.y - a.y);
      if (n < nota) { nota = n; mejor = e; }
    }
    return mejor?.closest('.bdb-seg, .bdb-tabs')?.contains(f) ? mejor : this._elegida(mejor);
  }

  /** veces: cuántas repeticiones lleva al mantener (0, la primera). */
  mueve(dir, veces = 0) {
    this._quieto = false;
    let f = this.foco;
    if (!f || !seVe(f)) {
      const p = this._panel();
      if (!this._lista().length) { if (p && (dir === 'up' || dir === 'down')) this._rueda(p, p.scrollTop + (dir === 'down' ? 90 : -90), true); return; }
      this._suelta();
      this._empieza();
      return;
    }
    const lado = dir === 'left' ? -1 : dir === 'right' ? 1 : 0;
    if (lado) {
      if (esValor(f)) { this._valor(f, lado, veces); return; }
      if (f.getAttribute('role') === 'switch') { if (veces === 0 && f.classList.contains('on') !== lado > 0) f.click(); return; }
      const g = f.closest('.bdb-seg, .bdb-tabs');
      if (g) {
        let v = f;
        do v = lado < 0 ? v.previousElementSibling : v.nextElementSibling; while (v && !this._sirve(v));
        if (!v) return;
        if (g.matches('.bdb-tabs')) this._pestana(v, true);
        else this._pon(v, { sonido: true });
        return;
      }
    }
    // se ha desplazado con la palanca derecha y el foco ya no se ve: se sigue desde lo que hay a la vista
    const p = this._panel(f);
    if (p && !lado) {
      const m = p.getBoundingClientRect(), dentro = (e) => { const r = e.getBoundingClientRect(), y = (r.top + r.bottom) / 2; return y > m.top && y < m.bottom; };
      if (!dentro(f)) {
        const l = this._lista().filter((e) => p.contains(e) && !e.closest('.bdb-tabs') && dentro(e));
        const e = dir === 'down' ? l[0] : l[l.length - 1];
        if (e) { this._pon(e, { sonido: true }); return; }
      }
    }
    const fijo = dir === 'up' && f.dataset.arriba && this.raiz.querySelector(f.dataset.arriba);
    const v = fijo && this._sirve(fijo) ? fijo : this._vecino(dir);
    if (v) { this._pon(v, { sonido: true }); return; }
    if (lado) return;
    if (f.closest('.m-nav') && veces === 0) { // un menú corto da la vuelta
      const l = this._lista().filter((e) => e.closest('.m-nav'));
      this._pon(dir === 'down' ? l[0] : l[l.length - 1], { sonido: true });
    } else if (p) this._rueda(p, dir === 'down' ? p.scrollHeight : 0, true); // que se vea lo que haya antes o después
  }

  _valor(e, lado, veces) {
    const min = Number(e.min), max = Number(e.max), paso = Number(e.step) || 1;
    const pasos = Math.max(1, Math.min(1 + Math.floor(veces / 4), Math.floor((max - min) / 12 / paso)));
    const v = Math.min(max, Math.max(min, Number(e.value) + lado * paso * pasos));
    if (v === Number(e.value)) return;
    e.value = v;
    e.dispatchEvent(new Event('input', { bubbles: true }));
  }

  /** Cambia de pestaña. enPestanas: el foco se queda en ellas; si no, va al primer ajuste. */
  _pestana(b, enPestanas) {
    b.click(); // el panel se rehace entero
    this._suelta();
    const p = this._panel();
    if (p) this._rueda(p, 0, false);
    const e = enPestanas ? this._lista().find((x) => x.matches('.bdb-tab.sel') && this.raiz.contains(x)) : this._inicial();
    this._soloPestanas = !enPestanas && !!e?.matches('.bdb-tab'); // en esta no hay nada más (Controles): en la siguiente se vuelve a los ajustes
    if (e) this._pon(e, { suave: false });
  }

  _pestanas(lado) {
    const sel = this.raiz.querySelector('.bdb-tabs .sel');
    if (!sel) return;
    const l = [...sel.parentElement.children], b = l[(l.indexOf(sel) + lado + l.length) % l.length];
    if (b !== sel) this._pestana(b, !this._soloPestanas && !!this.foco?.closest('.bdb-tabs'));
  }

  // ------------------------------------------------------------------ elegir y volver
  elige() {
    if (this.tipo === 'clic') { this._clic.click(); return; }
    const f = this.foco;
    if (!f || !this._sirve(f)) return;
    this._quieto = false;
    if (esTexto(f)) { f.focus(); f.select(); return; }
    if (esValor(f)) { f.closest('.bdb-row')?.querySelector('button')?.click(); return; } // la vibración se prueba
    const { luego } = f.dataset, raiz = this.raiz;
    f.click();
    this._mira();
    if (this.raiz !== raiz) return;
    const e = luego && raiz.querySelector(luego);
    if (e && this._sirve(e)) this._pon(e);
    else this._cuida();
  }

  /** Lo que se pulsa con B o Esc. En la pantalla de carga, solo si se ofrece (su botón está siempre, escondido). */
  _vuelta() {
    const b = this.raiz?.querySelector('[data-volver]');
    return b && (this.tipo !== 'carga' || seVe(b)) ? b : null;
  }

  vuelve() {
    const t = document.activeElement;
    if (esTexto(t)) { t.blur(); return true; }
    const card = this.modo && this.foco && seVe(this.foco) && this.foco.closest('.av-tarjeta');
    const b = card ? card.querySelector('button:last-of-type') : this._vuelta();
    if (!b) return false;
    b.click();
    this._mira();
    this._cuida();
    return true;
  }

  // ------------------------------------------------------------------ mando
  _sondea() {
    const m = this.mando, antes = this.raiz;
    this._mira();
    if (this.raiz !== antes) this._traga = true; // la pantalla ha cambiado por su cuenta: lo que esté pulsado era para la anterior
    if (!this.raiz || this.modo !== 'mando') return;
    const t = performance.now(), ocupado = this.raiz.dataset.captura != null || !!this.raiz.querySelector('[data-captura]');
    if (ocupado) {
      this._traga = true;
      if (this.raiz.dataset.captura != null) this.foco?.classList.remove('nm-foco'); // la A no lo pulsaría
      return;
    }
    this.foco?.classList.add('nm-foco');
    const dir = this._direccion(m);
    if (this._traga) { // lo que ya estaba pulsado al aparecer el foco, hasta que se suelte
      let algo = !!dir;
      for (const c of VIGILA) algo ||= m.mantiene(c);
      if (!algo) this._traga = false;
      return;
    }
    if (dir !== this._dir) {
      this._dir = dir;
      this._veces = 0;
      this._cuando = t + ESPERA;
      if (dir) this.mueve(dir, 0);
    } else if (dir && t >= this._cuando) {
      this._cuando = t + (esValor(this.foco) && (dir === 'left' || dir === 'right') ? REPITE_VALOR : REPITE);
      this.mueve(dir, ++this._veces);
    }
    const y = m.der?.y || 0, p = Math.abs(y) > 0.15 && this._panel();
    if (p) {
      const dt = Math.min(0.12, (t - (this._antes || t)) / 1000);
      p.scrollBy({ top: -y * Math.abs(y) * 1500 * dt, behavior: 'instant' });
    }
    this._antes = t;

    if (m.pulsado('PadA')) this.elige();
    else if (m.pulsado('PadB')) this.vuelve();
    else if (m.pulsado('PadLB')) this._pestanas(-1);
    else if (m.pulsado('PadRB')) this._pestanas(1);
    else if (m.pulsado('PadX')) this._atajo('PadX');
    else if (m.pulsado('PadY')) this._atajo('PadY');
    else if (m.pulsado('PadMenu') && this.tipo === 'pausa') this._v.pausas[0].querySelector('.m-item[data-volver]')?.click();
  }

  _direccion(m) {
    if (m.mantiene('PadUp')) return 'up';
    if (m.mantiene('PadDown')) return 'down';
    if (m.mantiene('PadLeft')) return 'left';
    if (m.mantiene('PadRight')) return 'right';
    const { x, y } = m.izq || { x: 0, y: 0 }, ax = Math.abs(x), ay = Math.abs(y), antes = this._dir;
    if (Math.max(ax, ay) < (antes ? 0.38 : 0.55)) return null;
    // con la palanca en diagonal manda la dirección que ya llevaba
    const deLado = antes === 'left' || antes === 'right' ? ax * 1.4 > ay : ax > ay * (antes ? 1.4 : 1);
    return deLado ? (x < 0 ? 'left' : 'right') : (y > 0 ? 'up' : 'down');
  }

  _atajo(cod) {
    const t = cod === 'PadY' && this._v.tarjetas[0];
    if (t && (this.tipo === 'menu' || this.tipo === 'pausa')) {
      const b = !this.foco?.closest('.av-tarjeta') && t.querySelector('button');
      if (b) { this._quieto = false; this._pon(b, { sonido: true }); } else { this._suelta(); this._donde.delete(this.raiz); this._empieza(); }
      return;
    }
    this.raiz.atajos?.[cod]?.[1]();
    this._mira();
  }

  // ------------------------------------------------------------------ teclado
  _tecla(e) {
    const dir = FLECHA[e.code];
    if (!dir && e.code !== 'Enter' && e.code !== 'NumpadEnter' && e.code !== 'Escape') return;
    if (e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.repeat && this._teclaViva !== e.code) return; // ya venía pulsada de la partida
    if (!e.repeat) { this._teclaViva = e.code; this._vecesTecla = 0; } else this._vecesTecla++;
    const raiz = this._capa();
    if (!raiz) return;
    if (this.tipo === 'clic') { if (!dir && e.code !== 'Escape' && !e.repeat) this.elige(); return; }
    const t = e.target;
    if (esTexto(t)) {
      if (t.tagName === 'TEXTAREA' ? e.code !== 'Escape' : dir === 'left' || dir === 'right') return; // escribiendo, son del texto
      if (!dir) { t.blur(); e.preventDefault(); return; }
    }
    if (e.code === 'Escape') {
      if (e.repeat) return;
      if (this.tipo === 'pausa' && raiz === this._v.pausas[0]) return; // sin un clic o Intro el navegador no devuelve el ratón: se sigue con «Continuar»
      if (raiz !== this.raiz) this._mira();
      if (this.vuelve()) e.preventDefault();
      return;
    }
    if (this.modo !== 'teclas') {
      if (!dir) { // Intro sobre lo que tenga el foco del navegador ya funciona solo
        if (this.modo !== 'mando') return;
      }
      const venia = this.modo === 'mando' || performance.now() - this._oculto < 1500;
      if (esTexto(t)) this.foco = t;
      this.raiz === raiz || this._mira();
      this._modo('teclas');
      if (!this.foco) this._empieza();
      e.preventDefault();
      if (!venia) { if (this.foco) this._pon(this.foco); return; } // la primera solo enseña dónde está
    }
    e.preventDefault();
    this._mira();
    if (dir) {
      this.mueve(dir, this._vecesTecla);
      if (this.modo === 'teclas' && this.foco?.tagName === 'INPUT' && this.foco.type === 'text') this.foco.focus();
    } else if (!e.repeat) this.elige();
  }

  // ------------------------------------------------------------------ barra de ayuda y avisos
  _ayuda() {
    const l = [];
    if (this.modo === 'mando' && this.raiz) {
      const f = this.foco, r = this.raiz, prueba = r.dataset.captura || r.querySelector('[data-captura]')?.dataset.captura;
      if (r.dataset.captura != null || prueba != null) { if (prueba) l.push(['PadB', prueba]); }
      else if (this.tipo === 'clic') l.push(['PadA', 'Jugar']);
      else {
        if (esValor(f)) { l.push(['PadLeft PadRight', 'Cambiar']); const b = f.closest('.bdb-row')?.querySelector('button'); if (b) l.push(['PadA', b.textContent]); }
        else if (f && !f.matches('.bdb-tab.sel')) l.push(['PadA', f.dataset.ayuda || (f.getAttribute('role') === 'switch' ? 'Cambiar' : esTexto(f) ? 'Escribir' : f.matches('.bdb-btn, #loading-retry, #loading-volver') ? f.textContent : 'Elegir')]);
        else { const p = this._panel(); if (p && p.scrollHeight > p.clientHeight + 4) l.push(['PadR', 'Desplazar']); }
        const v = this._vuelta(), card = f?.closest('.av-tarjeta');
        if (card) l.push(['PadB', card.querySelector('button:last-of-type').textContent]);
        else if (v) l.push(['PadB', v.dataset.volver || 'Volver']);
        if (r.querySelector('.bdb-tabs')) l.push(['PadLB PadRB', 'Pestaña']);
        for (const c in r.atajos) l.push([c, r.atajos[c][0]]);
        if (this._v.tarjetas.length && !card && (this.tipo === 'menu' || this.tipo === 'pausa')) l.push(['PadY', 'Ir al aviso']);
      }
    }
    const firma = l.join('|');
    if (firma === this._firmaBarra) return;
    this._firmaBarra = firma;
    this.barra.classList.toggle('on', l.length > 0);
    if (!l.length) return;
    this.barra.replaceChildren(...l.map(([cods, texto]) => el('span', null, [...cods.split(' ').map((c) => el('i', { 'data-boton': c, html: boton(c) })), el('b', { text: texto })])));
  }

  aviso(texto, mas = '') {
    this._cartel?.remove(); // el de antes ya no es verdad
    // un momento después: si se ha desconectado jugando, el núcleo pone la pausa y ya hay menú debajo
    setTimeout(() => {
      if (!this._capa() || this.tipo === 'clic') return;
      const c = (this._cartel = el('div.bdb-ui.nm-cartel', { role: 'status' }, [el('b', { text: texto }), mas ? el('span', { text: mas }) : null]));
      uiRoot().appendChild(c);
      setTimeout(() => c.remove(), 4200);
    }, 150);
  }
}
