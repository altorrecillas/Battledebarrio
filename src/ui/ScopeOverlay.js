// Mira telescópica (HALCÓN-338): entorno desenfocado, anillo del ocular, interior del tubo, lente con viñeta, retícula original
// con marcas de corrección, sombra de pupila con paralaje y aviso de respiración. DOM + CSS, fuera del pase de render.
import { tecla } from './glifos.js';

const CSS = `
.bdb-scope { position: fixed; inset: 0; pointer-events: none !important; z-index: 3; opacity: 0; overflow: hidden; }
/* alrededor: lo que ve el ojo fuera de la mira, muy desenfocado y oscuro */
.bdb-scope .sc-out, .bdb-scope .sc-body, .bdb-scope .sc-tube, .bdb-scope .sc-lens, .bdb-scope .sc-pupil { position: absolute; left: 50%; top: 50%; }
.bdb-scope .sc-out { width: 300vmax; height: 300vmax; margin: -150vmax 0 0 -150vmax;
  backdrop-filter: blur(22px) brightness(.30) saturate(.75); -webkit-backdrop-filter: blur(22px) brightness(.30) saturate(.75);
  background: radial-gradient(circle at center, rgba(0,0,0,.92) calc(var(--r) * 1.2), rgba(4,4,5,.30) calc(var(--r) * 1.75));
  -webkit-mask-image: radial-gradient(circle at center, transparent calc(var(--r) * 1.02), #000 calc(var(--r) * 1.06));
  mask-image: radial-gradient(circle at center, transparent calc(var(--r) * 1.02), #000 calc(var(--r) * 1.06)); }
/* anillo del ocular: metal negro con la luz de arriba, fuera de foco por lo cerca que está del ojo */
.bdb-scope .sc-body { width: calc(var(--r) * 2.5); height: calc(var(--r) * 2.5); margin: calc(var(--r) * -1.25) 0 0 calc(var(--r) * -1.25); border-radius: 50%;
  background:
    radial-gradient(circle, transparent 80.5%, rgba(0,0,0,.85) 82%, rgba(0,0,0,0) 86%, rgba(255,255,255,.05) 91%, rgba(0,0,0,.55) 97%),
    conic-gradient(from 0deg, #3b3a38, #24242a 14%, #111113 30%, #0a0a0b 46%, #17150f 58%, #0c0c0d 70%, #1c1c1e 86%, #3b3a38);
  -webkit-mask-image: radial-gradient(circle closest-side, transparent 80%, #000 81.2%, #000 96%, transparent 100%);
  mask-image: radial-gradient(circle closest-side, transparent 80%, #000 81.2%, #000 96%, transparent 100%);
  filter: blur(2.5px); }
/* interior del tubo: pared cónica que se ve entre el ocular y la imagen; recibe un poco de luz por abajo */
.bdb-scope .sc-tube { width: calc(var(--r) * 2.06); height: calc(var(--r) * 2.06); margin: calc(var(--r) * -1.03) 0 0 calc(var(--r) * -1.03); border-radius: 50%;
  background: conic-gradient(from 180deg, #1d1b18, #0b0b0c 22%, #040404 50%, #0b0b0c 78%, #1d1b18);
  -webkit-mask-image: radial-gradient(circle closest-side, transparent 85.5%, rgba(0,0,0,.92) 89%, #000 90.5%);
  mask-image: radial-gradient(circle closest-side, transparent 85.5%, rgba(0,0,0,.92) 89%, #000 90.5%); }
/* lente: oscurece hacia el borde, un hilo de aberración cromática y el reflejo tenue del cielo */
.bdb-scope .sc-lens { width: calc(var(--r) * 1.96); height: calc(var(--r) * 1.96); margin: calc(var(--r) * -.98) 0 0 calc(var(--r) * -.98); border-radius: 50%;
  background:
    radial-gradient(ellipse 60% 34% at 38% 11%, rgba(170,205,235,.10), rgba(170,205,235,0) 70%),
    radial-gradient(circle closest-side, transparent 85%, rgba(255,140,60,.13) 88%, rgba(80,130,255,.14) 90.5%, transparent 93%),
    radial-gradient(circle closest-side, rgba(0,0,0,0) 54%, rgba(6,10,14,.14) 72%, rgba(0,0,0,.46) 86%, rgba(0,0,0,.95) 94%, #000 96%);
}
/* sombra de la pupila: se corre al mover la mira, como cuando el ojo no está centrado */
.bdb-scope .sc-pupil { width: calc(var(--r) * 2.6); height: calc(var(--r) * 2.6); margin: calc(var(--r) * -1.3) 0 0 calc(var(--r) * -1.3); border-radius: 50%;
  background: radial-gradient(circle closest-side, transparent 64%, rgba(0,0,0,.45) 71%, rgba(0,0,0,.92) 78%, #000 80%); clip-path: circle(calc(var(--r) * .95)); }
.bdb-scope svg { position: absolute; left: 50%; top: 50%; width: calc(var(--r) * 2); height: calc(var(--r) * 2); margin: calc(var(--r) * -1) 0 0 calc(var(--r) * -1); overflow: visible; }
.bdb-scope .sc-hint { position: absolute; left: 50%; bottom: 10vh; transform: translateX(-50%); padding: 7px 12px; border-radius: 4px; background: rgba(0,0,0,.42); font: 600 15px/1 'Barlow Condensed', 'Arial Narrow', sans-serif;
  letter-spacing: .18em; text-transform: uppercase; color: rgba(235,230,220,.78); text-shadow: 0 1px 2px #000; display: flex; align-items: center; gap: 12px; white-space: nowrap; }
.bdb-scope .sc-hint kbd { font: 700 13px/1 'Barlow Condensed', sans-serif; padding: 4px 7px; border: 1px solid rgba(235,230,220,.6); border-radius: 3px; }
.bdb-scope .sc-hint .con-mando { --gl: clamp(32px, 3.4vh, 42px); margin: -10px 0; }
.bdb-scope .sc-breath { width: 120px; height: 3px; background: rgba(255,255,255,.14); }
.bdb-scope .sc-breath i { display: block; height: 100%; width: 100%; background: #e9e3d6; transform-origin: left center; }
.bdb-scope .sc-breath.low i { background: #ff5a3a; }
`;

function reticleSVG() {
  const t = [];
  // postes gruesos
  t.push('<g stroke="#050505" stroke-linecap="butt" fill="none">');
  t.push('<path d="M-100 0H-34M34 0H100M0 34V100M0 -100V-34" stroke-width="2.6"/>');
  t.push('<path d="M-34 0H-1.6M1.6 0H34M0 1.6V34M0 -34V-1.6" stroke-width="0.42"/>');
  // marcas mil
  for (let i = 1; i <= 4; i++) {
    const x = i * 7.5;
    const l = i % 2 === 0 ? 2.6 : 1.5;
    t.push(`<path d="M${x} ${-l}V${l}M${-x} ${-l}V${l}M${-l} ${-x}H${l}" stroke-width="0.4"/>`);
  }
  // bajo el centro, las mismas marcas en barras de corrección por caída, cada vez más cortas
  t.push('<path d="M-4.6 7.5H4.6M-3.8 15H3.8M-3 22.5H3M-2.2 30H2.2" stroke-width="0.5"/>');
  t.push('</g>');
  // punto central iluminado
  t.push('<circle r="0.75" fill="#ff3b1f"/>');
  t.push('<circle r="2.2" fill="none" stroke="rgba(255,70,30,.35)" stroke-width="0.4"/>');
  return `<svg viewBox="-100 -100 200 200" preserveAspectRatio="xMidYMid meet">${t.join('')}</svg>`;
}

let _styled = false;

export class ScopeOverlay {
  constructor(parent) {
    if (!_styled) {
      const st = document.createElement('style');
      st.textContent = CSS;
      document.head.appendChild(st);
      _styled = true;
    }
    this.parent = parent || document.getElementById('ui-root') || document.body;
    const el = document.createElement('div');
    el.className = 'bdb-scope';
    el.innerHTML = `<div class="sc-out"></div><div class="sc-lens"></div>${reticleSVG()}<div class="sc-pupil"></div><div class="sc-tube"></div><div class="sc-body"></div>
      <div class="sc-hint">${tecla('holdBreath', { texto: 'SHIFT' })}<span>Aguantar la respiración</span><div class="sc-breath"><i></i></div></div>`;
    this.parent.appendChild(el);
    this.el = el;
    this.out = el.querySelector('.sc-out');
    this.body = el.querySelector('.sc-body');
    this.tube = el.querySelector('.sc-tube');
    this.lens = el.querySelector('.sc-lens');
    this.pupil = el.querySelector('.sc-pupil');
    this.svg = el.querySelector('svg');
    this.hint = el.querySelector('.sc-hint');
    this.breathBar = el.querySelector('.sc-breath');
    this.breathFill = el.querySelector('.sc-breath i');
    this._vis = -1;
    this._r = 0;
    this._last = '';
  }

  /**
   * @param {number} k   0..1 opacidad del conjunto
   * @param {number} sx  desplazamiento horizontal (px, + derecha)
   * @param {number} sy  desplazamiento vertical (px, + arriba)
   * @param {number} breath 0..1 aire restante
   * @param {boolean} holding aguantando la respiración
   */
  set(k, sx = 0, sy = 0, breath = 1, holding = false) {
    if (k <= 0.001) {
      if (this._vis !== 0) {
        this.el.style.opacity = '0';
        this.el.style.display = 'none';
        this._vis = 0;
      }
      return;
    }
    if (this._vis !== 1) {
      this.el.style.display = 'block';
      this._vis = 1;
    }
    const r = Math.round(Math.min(window.innerWidth, window.innerHeight) * 0.47);
    if (r !== this._r) {
      this.el.style.setProperty('--r', `${r}px`);
      this._r = r;
    }
    this.el.style.opacity = k.toFixed(3);
    const tx = `translate(${sx.toFixed(1)}px, ${(-sy).toFixed(1)}px)`;
    this.out.style.transform = tx;
    this.body.style.transform = tx;
    this.lens.style.transform = tx;
    this.svg.style.transform = tx;
    // cada pieza está a una distancia del ojo distinta: el tubo se mueve algo menos que el ocular y la sombra de la pupila, más
    this.tube.style.transform = `translate(${(sx * 0.8).toFixed(1)}px, ${(-sy * 0.8).toFixed(1)}px)`;
    this.pupil.style.transform = `translate(${(sx * 1.9).toFixed(1)}px, ${(-sy * 1.9).toFixed(1)}px)`;
    this.breathFill.style.transform = `scaleX(${Math.max(0, Math.min(1, breath)).toFixed(3)})`;
    const low = breath < 0.25;
    if (low !== this._low) {
      this.breathBar.classList.toggle('low', low);
      this._low = low;
    }
    this.hint.style.opacity = holding ? '0.35' : '1';
  }

  dispose() {
    this.el.remove();
  }
}
