// Cómo suena lo que se cae, se empuja y se rompe.
//
// Entra por el bus de eventos, así que da igual qué física lo mande:
//   suelto:golpe  { clave, son, position, vel, masa, surface }   un choque: vel = m/s contra lo que da; clave = lo que choca (objeto y trozo)
//   suelto:rompe  { son, position, masa }                        se parte
//   suelto:rueda  { clave, son, position, vel, arrastra }        cada fotograma que ruede o se arrastre tocando el suelo
//   suelto:tiro   { son, position, masa }                        le da una bala y no se rompe (encima del impacto de siempre)
//   arma:cae      { arma | entity, position, fuerza, surface }   el arma de un soldado que cae, o la que suelta el jugador
// El volumen sale de la velocidad y el tono, del peso. La variante no se repite dos veces seguidas (lo hace AudioSystem) y cada golpe
// lleva además algo de tono y volumen al azar. Una caja que tiembla en el suelo no puede sonar a ametralladora: por objeto, un golpe
// cada 90 ms como mucho, salvo que venga uno bastante más fuerte, y entre todos, 5 por fotograma.

import { SOUND_FILES } from './soundManifest.js';
import { ARCHIVOS } from './sueltosManifest.js';

Object.assign(SOUND_FILES, ARCHIVOS); // el manifiesto grande lo escribe tools/audio/build.py; estos salen de tools/audio/sueltos.mjs

// familia → [golpe, rotura, rodar, arrastrar, m/s de un golpe a todo volumen, kg de la pieza grabada]
const SON = {
  tiesto: ['suelto.tiesto.golpe', 'suelto.tiesto.rompe', 'suelto.rueda.barro', 'suelto.rueda.barro', 3, 5],
  barro: ['suelto.casco.golpe', null, null, null, 3.5, 0.3], // un casco suelto
  tierra: ['suelto.tierra.golpe', null, null, null, 3.5, 3], // el cepellón
  madera: ['suelto.madera.golpe', 'suelto.madera.rompe', null, 'suelto.arrastra.madera', 4, 3],
  fruta: ['suelto.fruta.golpe', null, null, null, 4, 0.2],
  aluminio: ['suelto.aluminio.golpe', null, 'suelto.arrastra.aluminio', 'suelto.arrastra.aluminio', 4, 4],
  bombona: ['suelto.bombona.golpe', null, 'suelto.rueda.metal', 'suelto.arrastra.aluminio', 3.5, 19],
  bidon: ['suelto.bidon.golpe', null, 'suelto.rueda.metal', 'suelto.arrastra.aluminio', 4, 18],
  agua: [null, null, 'amb.fountain', null, 1, 0], // el chorro de un depósito perforado
  arma: ['suelto.aluminio.golpe', null, null, null, 4.5, 3.4],
  plastico: ['suelto.plastico.golpe', null, null, 'suelto.arrastra.madera', 4, 20],
};
const BLANDO = new Set(['dirt', 'grass', 'fabric', 'foliage', 'sand', 'grava', 'gravel', 'caucho', 'picon']);
const CALLA = 0.45; // m/s: por debajo no se oye
const POR_FOTOGRAMA = 5, BUCLES = 3;

export class SonidoSueltos {
  /** @param audio AudioSystem · @param eventos bus del juego */
  constructor(audio, eventos) {
    this.audio = audio;
    this.ultimo = new Map(); // clave → { t, vel }
    this.bucles = new Map(); // clave → { voz, nombre, vol, quiere, fuerza, tono }
    this.t = 0;
    this.quedan = POR_FOTOGRAMA;
    this._bajas = [['suelto:golpe', this.golpe], ['suelto:rompe', this.rompe], ['suelto:rueda', this.rueda], ['suelto:tiro', this.tiro], ['arma:cae', this.arma], ['match:start', this.calla]].map(([e, f]) => { const g = f.bind(this); eventos.on(e, g); return () => eventos.off(e, g); });
  }

  golpe({ clave, son, position, vel, masa, surface }) {
    const S = SON[son];
    if (!S?.[0] || vel < CALLA) return;
    const u = this.ultimo.get(clave);
    if (u && this.t - u.t < 0.09 && vel < u.vel * 1.6) return;
    if (this.quedan <= 0) return;
    this.quedan--;
    if (u) { u.t = this.t; u.vel = vel; } else this.ultimo.set(clave, { t: this.t, vel });
    const blando = BLANDO.has(surface), v = Math.min(1.25, (vel / S[4]) ** 1.1);
    // en tierra o hierba, el golpe es más de tierra que de barro o de chapa
    if (blando) this.audio.play('suelto.tierra.golpe', { position, volume: v * 0.9, pitch: tono(masa, 3) });
    this.audio.play(S[0], { position, volume: v * (blando ? 0.4 : 1), pitch: tono(masa, S[5]) * (blando ? 0.92 : 1) });
  }

  arma({ arma, entity, position, fuerza, surface, weaponId }) {
    this.golpe({ clave: arma || entity, son: 'arma', position, vel: fuerza, masa: /pistol/.test(weaponId) ? 1.4 : 3.4, surface });
  }

  rompe({ son, position, masa }) {
    const S = SON[son];
    if (S?.[1]) this.audio.play(S[1], { position, volume: Math.min(1.2, 0.75 + (masa ?? 5) * 0.02), pitch: tono(masa, S[5]) });
  }

  tiro({ son, position, masa }) {
    const S = SON[son];
    if (S?.[0] && this.quedan-- > 0) this.audio.play(S[0], { position, volume: 0.8, pitch: tono(masa, S[5]) * 1.06 });
  }

  rueda({ clave, son, position, vel, arrastra = false, masa }) {
    const nombre = SON[son]?.[arrastra ? 3 : 2];
    if (!nombre) return;
    let b = this.bucles.get(clave);
    if (!b) {
      if (vel < 0.3) return;
      if (this.bucles.size >= BUCLES) { // el sitio es del que más suena
        let k = null, flojo = null;
        for (const [q, x] of this.bucles) if (!flojo || x.fuerza < flojo.fuerza) { k = q; flojo = x; }
        if (volumen(vel) < flojo.fuerza * 1.3 + 0.05) return; // y tiene que notarse, o se lo estarían quitando a cada momento
        flojo.voz.stop(0.08);
        this.bucles.delete(k);
      }
      b = { nombre, vol: 0, fuerza: 0, voz: this.audio.play(nombre, { position, volume: 0.001, loop: true, offset: Math.random() * 1.5 }) };
      this.bucles.set(clave, b);
    }
    b.quiere = b.fuerza = volumen(vel);
    b.tono = tono(masa, SON[son][5]) * Math.min(1.35, 0.72 + vel * 0.16); // más deprisa, más agudo
    b.voz.setPosition?.(position);
  }

  /** Una vez por fotograma. */
  update(dt) {
    this.t += dt;
    this.quedan = POR_FOTOGRAMA;
    for (const [k, b] of this.bucles) {
      b.vol += (b.quiere - b.vol) * Math.min(1, dt * 14);
      if (b.quiere === 0 && b.vol < 0.02) { b.voz.stop(0.06); this.bucles.delete(k); continue; }
      b.voz.setVolume(b.vol);
      b.voz.setPitch(b.tono);
      b.fuerza = b.quiere; // con lo que se compara el que llegue
      b.quiere = 0; // si en el próximo fotograma nadie lo renueva, se apaga
    }
    if (this.ultimo.size > 200) for (const [k, u] of this.ultimo) if (this.t - u.t > 1) this.ultimo.delete(k);
  }

  /** Fin de la ronda, pausa larga o cambio de mapa. */
  calla() {
    for (const b of this.bucles.values()) b.voz.stop(0.05);
    this.bucles.clear();
    this.ultimo.clear();
  }

  dispose() { this.calla(); for (const f of this._bajas) f(); this._bajas.length = 0; }
}

const volumen = (vel) => Math.min(1, Math.max(0, vel - 0.15) / 2.5);
/** Más pesado, más grave: la frecuencia baja con la raíz cúbica del peso (la talla). Acotado para que no se note el truco. */
const tono = (masa, suya) => (masa > 0 && suya > 0 ? Math.min(1.35, Math.max(0.78, (suya / masa) ** (1 / 5))) : 1);
