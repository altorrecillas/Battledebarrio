// Entrada de teclado y ratón con pointer lock y mapeo de acciones.
import { KEYMAP } from '../config.js';

const MOUSE_CODES = ['Mouse0', 'Mouse1', 'Mouse2', 'Mouse3', 'Mouse4'];

export class Input {
  constructor(element, bus) {
    this.element = element;
    this.bus = bus;
    this.down = new Set();
    this._pressed = new Set();
    this._released = new Set();
    this.mouse = { dx: 0, dy: 0, left: false, right: false, middle: false };
    this.wheel = 0;
    this.locked = false;
    this.enabled = true;
    this.keymap = KEYMAP;
    this.alReiniciar = null; // la pone el mando (Mando.js): lo que siga pulsado en él no puede volver a entrar solo
    this._onKeyDown = this._onKeyDown.bind(this);
    this._onKeyUp = this._onKeyUp.bind(this);
    this._onMouseDown = this._onMouseDown.bind(this);
    this._onMouseUp = this._onMouseUp.bind(this);
    this._onMouseMove = this._onMouseMove.bind(this);
    this._onWheel = this._onWheel.bind(this);
    this._onLockChange = this._onLockChange.bind(this);
    this._onBlur = this._onBlur.bind(this);

    window.addEventListener('keydown', this._onKeyDown);
    window.addEventListener('keyup', this._onKeyUp);
    window.addEventListener('mousedown', this._onMouseDown);
    window.addEventListener('mouseup', this._onMouseUp);
    window.addEventListener('mousemove', this._onMouseMove);
    window.addEventListener('wheel', this._onWheel, { passive: false });
    window.addEventListener('blur', this._onBlur);
    document.addEventListener('pointerlockchange', this._onLockChange);
    window.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  // --- Estado crudo ---
  isDown(code) { return this.down.has(code); }
  pressed(code) { return this._pressed.has(code); }
  released(code) { return this._released.has(code); }
  mousePressed(button = 0) { return this._pressed.has(MOUSE_CODES[button]); }

  consumeMouseDelta() {
    const d = { x: this.mouse.dx, y: this.mouse.dy };
    this.mouse.dx = 0;
    this.mouse.dy = 0;
    return d;
  }

  // --- Acciones ---
  action(name) {
    const codes = this.keymap[name];
    if (!codes) return false;
    for (let i = 0; i < codes.length; i++) if (this.down.has(codes[i])) return true;
    return false;
  }

  actionPressed(name) {
    const codes = this.keymap[name];
    if (!codes) return false;
    for (let i = 0; i < codes.length; i++) if (this._pressed.has(codes[i])) return true;
    return false;
  }

  actionReleased(name) {
    const codes = this.keymap[name];
    if (!codes) return false;
    for (let i = 0; i < codes.length; i++) if (this._released.has(codes[i])) return true;
    return false;
  }

  // --- Pointer lock ---
  async requestLock() {
    const el = this.element;
    if (!el || document.pointerLockElement === el) return;
    try {
      // Movimiento sin aceleración del SO cuando está disponible
      await el.requestPointerLock({ unadjustedMovement: true });
    } catch (e) {
      try { await el.requestPointerLock(); } catch (e2) { /* el usuario debe hacer clic */ }
    }
  }

  exitLock() {
    if (document.pointerLockElement) document.exitPointerLock();
  }

  /** Se llama al final de cada frame. */
  endFrame() {
    this._pressed.clear();
    this._released.clear();
    this.wheel = 0;
  }

  /** Inyecta entradas sintéticas (modo autotest / bots de prueba). */
  simulate(code, isDown) {
    if (isDown) {
      if (!this.down.has(code)) this._pressed.add(code);
      this.down.add(code);
    } else {
      if (this.down.has(code)) this._released.add(code);
      this.down.delete(code);
    }
  }

  reset() {
    for (const c of this.down) this._released.add(c);
    this.down.clear();
    this.mouse.left = this.mouse.right = this.mouse.middle = false;
    this.mouse.dx = this.mouse.dy = 0;
    this.alReiniciar?.();
  }

  // --- Manejadores ---
  _onKeyDown(e) {
    if (!this.enabled) return;
    // Evitar scroll / foco del navegador con las teclas de juego
    if (['Tab', 'Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
    if ((e.ctrlKey || e.metaKey) && ['KeyW', 'KeyS', 'KeyD', 'KeyR'].includes(e.code) && this.locked) e.preventDefault();
    if (e.repeat) return;
    if (!this.down.has(e.code)) this._pressed.add(e.code);
    this.down.add(e.code);
  }

  _onKeyUp(e) {
    if (this.down.has(e.code)) this._released.add(e.code);
    this.down.delete(e.code);
  }

  _onMouseDown(e) {
    if (!this.enabled) return;
    const code = MOUSE_CODES[e.button];
    if (!code) return;
    if (!this.down.has(code)) this._pressed.add(code);
    this.down.add(code);
    if (e.button === 0) this.mouse.left = true;
    if (e.button === 1) this.mouse.middle = true;
    if (e.button === 2) this.mouse.right = true;
  }

  _onMouseUp(e) {
    const code = MOUSE_CODES[e.button];
    if (!code) return;
    if (this.down.has(code)) this._released.add(code);
    this.down.delete(code);
    if (e.button === 0) this.mouse.left = false;
    if (e.button === 1) this.mouse.middle = false;
    if (e.button === 2) this.mouse.right = false;
  }

  _onMouseMove(e) {
    if (!this.locked || !this.enabled) return;
    // Filtro de picos espurios (bug conocido de algunos navegadores al bloquear el puntero)
    if (Math.abs(e.movementX) > 600 || Math.abs(e.movementY) > 600) return;
    this.mouse.dx += e.movementX;
    this.mouse.dy += e.movementY;
  }

  _onWheel(e) {
    if (this.locked) e.preventDefault();
    this.wheel += Math.sign(e.deltaY);
  }

  _onBlur() {
    this.reset();
  }

  _onLockChange() {
    const was = this.locked;
    this.locked = document.pointerLockElement === this.element;
    if (!this.locked) this.reset();
    if (was !== this.locked && this.bus) this.bus.emit(this.locked ? 'input:lock' : 'input:unlock', {});
  }

  dispose() {
    window.removeEventListener('keydown', this._onKeyDown);
    window.removeEventListener('keyup', this._onKeyUp);
    window.removeEventListener('mousedown', this._onMouseDown);
    window.removeEventListener('mouseup', this._onMouseUp);
    window.removeEventListener('mousemove', this._onMouseMove);
    window.removeEventListener('wheel', this._onWheel);
    window.removeEventListener('blur', this._onBlur);
    document.removeEventListener('pointerlockchange', this._onLockChange);
  }
}
