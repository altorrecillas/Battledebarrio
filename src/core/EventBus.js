// Bus de eventos sencillo y rápido (sin asignaciones por emisión).
export class EventBus {
  constructor() {
    this._handlers = new Map();
  }

  on(type, fn) {
    let list = this._handlers.get(type);
    if (!list) {
      list = [];
      this._handlers.set(type, list);
    }
    list.push(fn);
    return () => this.off(type, fn);
  }

  once(type, fn) {
    const off = this.on(type, (payload) => {
      off();
      fn(payload);
    });
    return off;
  }

  off(type, fn) {
    const list = this._handlers.get(type);
    if (!list) return;
    const i = list.indexOf(fn);
    if (i !== -1) list.splice(i, 1);
  }

  emit(type, payload) {
    const list = this._handlers.get(type);
    if (!list || list.length === 0) return;
    // Copia defensiva solo si hay más de un manejador (alguno puede desuscribirse durante la emisión)
    if (list.length === 1) {
      try { list[0](payload); } catch (e) { console.error(`[bus] error en manejador de "${type}"`, e); }
      return;
    }
    const copy = list.slice();
    for (let i = 0; i < copy.length; i++) {
      try { copy[i](payload); } catch (e) { console.error(`[bus] error en manejador de "${type}"`, e); }
    }
  }

  clear() {
    this._handlers.clear();
  }
}
