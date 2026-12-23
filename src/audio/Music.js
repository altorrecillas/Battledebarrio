// Menu theme + stingers. The theme is wanted while the menu is open (ui:menu), and is unloaded a few
// seconds after it stops to save memory (~15 MB decoded).
export class MusicDirector {
  constructor(audio) {
    this.a = audio;
    this.menuWanted = false;
    this.menu = null;
    this._unloadAt = 0;
  }

  setMenu(open) {
    this.menuWanted = open;
    this._apply();
  }

  onUnlock() {
    this._apply();
  }

  _apply() {
    const a = this.a;
    if (!a.ctx) return;
    if (this.menuWanted) {
      this._unloadAt = 0;
      if (!this.menu || !this.menu.playing) this.menu = a.play('music.menu', { loop: true, fadeIn: 2.5, volume: 0.9 });
    } else if (this.menu) {
      this.menu.stop(1.8);
      this.menu = null;
      this._unloadAt = a.now() + 4;
    }
  }

  /** Plays a stinger over everything, ducking music and ambience for its length. */
  stinger(name, duck = 1) {
    const a = this.a;
    if (!a.ctx) return null;
    const dur = a.duration(name) || 3;
    a.duck('music', 1 - 0.7 * duck, dur);
    a.duck('ambience', 1 - 0.45 * duck, dur * 0.8);
    return a.play(name, { volume: 1, priority: 100 });
  }

  update() {
    if (this._unloadAt && this.a.now() > this._unloadAt) {
      this._unloadAt = 0;
      if (!this.menuWanted) this.a.bank.unload('music.menu');
    }
  }
}
