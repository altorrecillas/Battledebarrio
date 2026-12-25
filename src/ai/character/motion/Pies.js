// Pies que pisan: cada pie que la captura da por apoyado se queda clavado en su punto del mundo (talón, bola o punta: el más bajo), con el
// desfase apagándose al levantarlo; el suelo de debajo (plano de la cuesta o rayo) manda en la altura y la inclinación
// de la planta, y la pelvis baja lo justo para que las piernas lleguen. Parado, si el cuerpo gira o se mueve bajo unos
// pies clavados, da un paso corto de recolocación con un pie cada vez.
import { clamp, suave, envuelve, qMul, qEje, qEntre, qMezcla, qRot, hip } from './mate.js';
import { PIERNA, H } from './Cuerpo.js';

const TOPE_PLANTA = (32 * Math.PI) / 180;
const _p = new Float64Array(9), _q = new Float64Array(4), _qi = Float64Array.of(0, 0, 0, 1);

export class Pies {
  constructor(cuerpo) {
    this.c = cuerpo;
    this.pie = [0, 1].map(() => ({ apoya: false, cual: 'bola', ax: 0, az: 0, ay: 0, ayaw: 0, ox: 0, oz: 0, vx: 0, vz: 0, oy: 0, voy: 0, h: 0, paso: -1, x0: 0, z0: 0, y0: 0, tx: 0, ty: 0, tz: 0, nx: 0, ny: 1, nz: 0, seg: 9, tot: 0, bl: 0, wx: 0, wz: 0, tarde: 0, suelta: 0, lc: 0.8, esc: 0, ex: 0, ez: 0, vh: 0, sup: null, pl: null, hs: 0, as: 0, ll: 0, gx: 0, gz: 0, wgx: 0, wgz: 0, px: 0, pz: 0, med: false, fit: false, falt: 0, fbx: 0, fbz: 0, mxw: 0, mzw: 0, mcu: '', rev: false, sub: false, veces: 0, mx: 0, mz: 0, bx: 0, bz: 0, lead: 0, mundo: false, alza: 0.05, hd: null, mal: 0, wx0: 0, wz0: 0, wy0: 0 }));
    this.baja = 0; this.extra = 0; this.rod = 0; this.quietos = 0; this.yAnt = null;
    
    this.activo = true;
  }

  reinicia() {
    for (const p of this.pie) { p.apoya = false; p.ox = p.oz = p.vx = p.vz = p.oy = p.voy = 0; p.paso = -1; p.h = 0; p.esc = p.ex = p.ez = p.vh = 0; p.sup = p.pl = null; p.mx = p.mz = p.lead = 0; p.mundo = false; p.as = p.ll = p.gx = p.gz = p.wgx = p.wgz = 0; p.med = p.rev = false; }
    this.baja = this.extra = this.rod = 0; this.yAnt = null;
  }

  /**
   * Suelo de mundo en (X, Z) si es un sitio donde se puede pisar, o null. Lo que se aparta poco del plano de la raíz vale;
   * lo que se aparta más tiene que ser una escalera (a medio camino, media altura): un bolardo, una jardinera o el vacío no lo son.
   */
  _pisable(ctx, X, Z, gx, gz, lx, lz, fx, fz) {
    const g = ctx.suelo(X, Z);
    if (g == null) return null;
    const ex = X - ctx.x, ez = Z - ctx.z, pl = gx * (ex * lx + ez * lz) + gz * (ex * fx + ez * fz), d = g - ctx.y - ctx.hs - pl;
    if (Math.abs(d) < 0.24) return g;
    if (Math.abs(d) > Math.min(0.75, 0.28 + 0.75 * hip(ex, ez))) return null;
    const q = ctx.suelo(ctx.x + ex / 2, ctx.z + ez / 2);
    return q != null && Math.abs(q - ctx.y - ctx.hs - pl / 2 - d / 2) < 0.19 ? g : null;
  }

  /** Escalón entre la bola y la puntera (subiendo) o entre la bola y el talón (bajando): cuánto hay que correr el pie para pisar libre. */
  _bordillo(p, ctx, wx, wz, m, a, lx, lz, fx, fz, gx, gz) {
    const dx = -Math.sin(a), dz = -Math.cos(a);
    const bx = wx, bz = wz, m0 = m, pend = gx * (dx * lx + dz * lz) + gz * (dx * fx + dz * fz);
    const alto = (d) => { const q = ctx.suelo(bx + dx * d, bz + dz * d); return q != null && q - m0 - pend * d > 0.05 && q - m0 < 0.4; };
    let e = 0;
    for (const lado of [PUNTA + 0.03, -LARGO - 0.02]) { // con holgura: el sitio exacto se sabe al pisar
      if (!alto(lado)) continue;
      let a0 = 0, a1 = lado;
      for (let i = 0; i < 3; i++) { const c = (a0 + a1) / 2; if (alto(c)) a1 = c; else a0 = c; }
      // o se retira, o se mete en el escalón de arriba: lo que quede más cerca
      const fuera = a0 - lado - Math.sign(lado) * 0.008, dentro = a1 + Math.sign(lado) * 0.012;
      e += Math.abs(dentro) < Math.abs(fuera) * 0.7 ? dentro : fuera;
    }
    e = clamp(e, -0.1, 0.13);
    p.ex = e * (dx * lx + dz * lz); p.ez = e * (dx * fx + dz * fz);
  }

  /** Dónde caerá un pie que está recolocándose: [x, z, giro] de mundo. */
  _cae(p, ctx, px, pz, yawM, t) {
    const g = clamp((ctx.wy || 0) * t, -1.2, 1.2) + p.lead, a = ctx.yaw + g, s = Math.sin(a), c = Math.cos(a), x = px + p.mx, z = pz + p.mz;
    CAE[0] = ctx.x + ctx.vx * t - c * x - s * z; CAE[1] = ctx.z + ctx.vz * t + s * x - c * z; CAE[2] = yawM + g;
    return CAE;
  }

  /**
   * Suela entera con la bola en (x, z) de mundo: cuántos de sus seis puntos pisan (6 = todos). Deja en this.alt la altura de la suela en la
   * bola y en this.gX/gZ su inclinación: la del terreno que tiene debajo o, a caballo de un canto, la de la cuesta apoyada en lo más alto.
   */
  _planta(ctx, x, z, a, ref) {
    const dx = -Math.sin(a), dz = -Math.cos(a), h = _h;
    let hueco = false;
    for (let i = 0; i < 6; i++) {
      const u = SUELA[i * 2], v = SUELA[i * 2 + 1], q = ctx.suelo(x + dx * u - dz * v, z + dz * u + dx * v);
      h[i] = q == null || q - ref > 0.4 || q - ref < -0.6 ? -1e9 : q; if (h[i] < -1e8) hueco = true;
    }
    if (!hueco) {
      const pu = (h[2] - h[3]) / 0.295, pv = ((h[0] - h[1]) / 0.09 + (h[4] - h[5]) / 0.1) / 2;
      if (Math.abs(pu) < 0.75 && Math.abs(pv) < 0.75) {
        let top = -1e9, min = 1e9;
        for (let i = 0; i < 6; i++) { const e = h[i] - pu * SUELA[i * 2] - pv * SUELA[i * 2 + 1]; if (e > top) top = e; if (e < min) min = e; }
        if (top - min < 0.045) { this.alt = top - (top - min) * 0.3; this.gX = pu * dx - pv * dz; this.gZ = pu * dz + pv * dx; return 6; }
      }
    }
    const c = ctx.n && ctx.n.y > 0.2, nx = c ? -ctx.n.x / ctx.n.y : 0, nz = c ? -ctx.n.z / ctx.n.y : 0;
    let top = -1e9, n = 0;
    for (let i = 0; i < 6; i++) { const u = SUELA[i * 2], v = SUELA[i * 2 + 1]; h[i] -= nx * (dx * u - dz * v) + nz * (dz * u + dx * v); if (h[i] > top) top = h[i]; }
    for (let i = 0; i < 6; i++) if (top - h[i] < 0.035) n++;
    if (n < 3) { // solo una esquina arriba: manda el nivel donde está casi toda la suela
      for (let i = 0; i < 6; i++) { let k = 0; for (let j = 0; j < 6; j++) if (h[j] > -1e8 && Math.abs(h[i] - h[j]) < 0.035) k++; if (k > n) { n = k; top = h[i]; } }
    }
    this.alt = top; this.gX = nx; this.gZ = nz;
    return Math.min(5, n);
  }

  /** De pie junto a un canto: el pie cae entero arriba o entero abajo, en el sitio más cercano; no a caballo. */
  _canto(p, ctx, px, pz, yawM, lx, lz, fx, fz, otro) {
    p.mx = p.bx; p.mz = p.bz; p.hd = null;
    if (!ctx.suelo) return;
    const D = this._cae(p, ctx, px, pz, yawM, p.dur), x = D[0], z = D[1], a = D[2], ref = ctx.y + ctx.hs;
    let mejor = this._planta(ctx, x, z, a, ref), alt = this.alt, bx = 0, bz = 0;
    if (mejor < 6) {
      busca: for (const rr of RADIOS) for (let i = 0; i < 8; i++) {
        const ex = Math.cos(i * 0.7854) * rr, ez = Math.sin(i * 0.7854) * rr, X = x + ex * lx + ez * fx, Z = z + ex * lz + ez * fz;
        if (hip(X - otro.ax, Z - otro.az) < 0.17) continue; // no encima del otro pie
        const k = this._planta(ctx, X, Z, a, ref);
        if (k > mejor) { mejor = k; alt = this.alt; bx = ex; bz = ez; if (k === 6) break busca; }
      }
    }
    p.mx += bx; p.mz += bz;
    if (alt > -1e8) p.hd = alt;
  }

  /**
   * ctx: { x, y, z, yaw (raíz en el mundo), dt, bits (contactos), quieto (bool), rapidez, n: {x,y,z} normal del suelo,
   *        suelo(xm, zm) → altura de mundo o null, hs (suelo bajo la raíz respecto a y), vx, vz, agacha (m que baja la pelvis), enSuelo (0..1) }
   */
  resuelve(ctx) {
    const c = this.c, G = c.G, P = c.P, dt = ctx.dt;
    const sy = Math.sin(ctx.yaw), cy = Math.cos(ctx.yaw);
    const fx = -sy, fz = -cy, lx = -cy, lz = sy; // adelante e izquierda en el mundo
    const n = ctx.n, cuesta = n && n.y > 0.2 && n.y < 0.9995;
    // gradiente del plano en ejes del cuerpo
    let gx = 0, gz = 0;
    if (cuesta) { gx = -(n.x * lx + n.z * lz) / n.y; gz = -(n.x * fx + n.z * fz) / n.y; }
    const w = ctx.enSuelo;
    const S = this.pie;
    // las alturas guardadas son respecto a la raíz: si la raíz sube, el suelo que pisaban se queda donde estaba
    const sube = this.yAnt === null ? 0 : ctx.y - this.yAnt; this.yAnt = ctx.y;
    if (Math.abs(sube) < 0.5) { S[0].h -= sube; S[1].h -= sube;
      // la cadera reparte el escalón, con tope: corriendo escaleras arriba se iba acumulando y subían casi de rodillas
      const q = suave(0.6, 1.8, ctx.rapidez), b = this.baja - sube * 0.5;
      if (sube > 0 ? b < this.baja : b > this.baja) this.baja = sube > 0 ? Math.max(b, Math.min(this.baja, -0.34 + 0.26 * q)) : Math.min(b, Math.max(this.baja, 0.34 - 0.26 * q)); }
    for (let s = 0; s < 2; s++) {
      const p = S[s], o = S[1 - s], f = PIERNA[s][2], b = PIERNA[s][3];
      const bits = (ctx.bits >> (s * 2)) & 3;
      let quiere = bits !== 0 || ctx.quieto, cayo = false;
      if (w < 0.5 || !this.activo) quiere = false;
      // apoya lo que esté más bajo: el talón al llegar, la bola después (con holgura para no dudar)
      let cual = 'bola';
      if (!ctx.quieto) {
        c.apoyo(s, 'talon', _p, 0); const yt = _p[1]; c.apoyo(s, 'bola', _p, 0);
        const yb = _p[1]; c.apoyo(s, 'punta', _p, 0);
        if (yt < yb - (p.apoya && p.cual === 'talon' ? 0.003 : 0.009)) cual = 'talon';
        else if (_p[1] < yb - (p.apoya && p.cual === 'punta' ? 0.002 : 0.007)) cual = 'punta'; // al despegar gira sobre los dedos
      }
      c.apoyo(s, cual, _p, 0);
      const px = _p[0], pz = _p[2];
      p.lc = hip(P[f * 3] - P[PIERNA[s][0] * 3], P[f * 3 + 1] - P[PIERNA[s][0] * 3 + 1], P[f * 3 + 2] - P[PIERNA[s][0] * 3 + 2]); // cadera-tobillo en la captura
      // dirección del pie en el cuerpo: empeine más dedos (de puntillas el empeine cae a plomo y solo dicen algo los dedos)
      qRot(_p, 3, G, b * 4, c.r.dedos[s], 0);
      const yawPie = Math.atan2(P[b * 3] - P[f * 3] + _p[3] * 0.1, P[b * 3 + 2] - P[f * 3 + 2] + _p[5] * 0.1);
      const yawM = ctx.yaw + yawPie;
      p.seg += dt; p.tot = p.apoya ? p.tot + dt : 0; // desde el último cambio de punto y desde que pisa
      if (p.suelta > 0) { p.suelta -= dt; quiere = false; } // no llegaba: se ha despegado antes de tiempo
      // --- paso de recolocación (parado)
      if (p.paso >= 0) {
        p.paso += dt / p.dur;
        if (p.mundo) { // parado: de donde estaba a donde va a caer (con el giro que aún le queda al cuerpo), en el mundo
          const k = suave(p.sub ? 0.34 : 0.08, p.sub ? 0.96 : 0.9, p.paso), D = this._cae(p, ctx, px, pz, yawM, Math.max(0, 1 - p.paso) * p.dur);
          const wx = p.wx0 + (D[0] - p.wx0) * k - ctx.x, wz = p.wz0 + (D[1] - p.wz0) * k - ctx.z;
          p.ox = wx * lx + wz * lz - px; p.oz = wx * fx + wz * fz - pz; p.oy = envuelve(p.wy0 + envuelve(D[2] - p.wy0) * k - yawM);
        } else { const k = suave(0, 1, p.paso); p.ox = p.x0 * (1 - k); p.oz = p.z0 * (1 - k); p.oy = p.y0 * (1 - k); }
        p.vx = p.vz = p.voy = 0;
        if (p.paso >= 1) { p.paso = -1; cayo = p.mundo; }
        quiere = p.paso < 0 && quiere;
      }
      // tras un salto de toma el pie puede venir aún deprisa cuando la captura ya lo da por apoyado: se espera a que frene
      {
        const qx = px + p.ox, qz = pz + p.oz, wx = ctx.x + qx * lx + qz * fx, wz = ctx.z + qx * lz + qz * fz;
        if (quiere && !p.apoya && dt > 0 && p.tarde < 0.12 && hip(wx - p.wx, wz - p.wz) > 2.6 * dt) { quiere = false; p.tarde += dt; } else if (p.apoya || !quiere) p.tarde = 0;
        p.wx = wx; p.wz = wz;
      }
      if (quiere) {
        if (!p.apoya || p.cual !== cual) {
          // empieza a apoyar (o pasa de talón a bola): el ancla es donde está ahora mismo
          if (p.apoya) { // ya estaba clavado por el otro punto: primero lo que manda ese, y luego se cambia de punto
            c.apoyo(s, p.cual, _p, 0);
            const dx = p.ax - ctx.x, dz = p.az - ctx.z;
            p.oy = envuelve(p.ayaw - yawM);
            const k = Math.sin(p.oy), m = Math.cos(p.oy), ex = px - _p[0], ez = pz - _p[2];
            p.ox = dx * lx + dz * lz + m * ex + k * ez - px; p.oz = dx * fx + dz * fz - k * ex + m * ez - pz;
          }
          p.apoya = true; p.cual = cual;
          const qx = px + p.ox, qz = pz + p.oz;
          p.ax = ctx.x + qx * lx + qz * fx; p.az = ctx.z + qx * lz + qz * fz;
          p.ayaw = yawM + p.oy; p.seg = 0;
          if (cayo && ctx.suelo) { // tras un paso de recolocación: la altura de la planta donde de verdad ha caído
            const k = this._planta(ctx, p.ax, p.az, p.ayaw, ctx.y + ctx.hs);
            p.hd = k > 2 ? this.alt : null; p.rev = k > 5 || p.veces > 2;
          }
        }
        const dx = p.ax - ctx.x, dz = p.az - ctx.z;
        const qx = dx * lx + dz * lz, qz = dx * fx + dz * fz;
        let ox = qx - px, oz = qz - pz, oy = envuelve(p.ayaw - yawM);
        const lento = ctx.rapidez < 0.3;
        // de pie se mide respecto a donde debería estar (que en un bordillo no es justo donde lo pone la captura)
        const d = lento ? hip(ox - p.mx, oz - p.mz) : hip(ox, oz), gira = lento && Math.abs(ctx.wy || 0) > 0.35;
        let fuera = false;
        const mal = d + Math.abs(oy) * 0.3, turno = o.paso < 0 && o.apoya && p.seg > (gira ? 0.05 : 0.12) && (!(o.mal > mal) || !(o.mal > 0.1));
        p.mal = mal;
        if (!lento) { p.rev = false; p.veces = 0; p.mx = p.bx; p.mz = p.bz; } else if (turno && !p.rev && p.seg > 0.2 && ctx.suelo) { // quieto: ¿la planta entera pisa?
          p.rev = true; if (this._planta(ctx, ctx.x + (px + ox) * lx + (pz + oz) * fx, ctx.z + (px + ox) * lz + (pz + oz) * fz, p.ayaw, ctx.y + ctx.hs) < 6) { fuera = true; p.veces++; }
        }
        if (lento && p.seg > 0.05 && (fuera || (turno && (d > (p.pide ? 0.05 : 0.11) || Math.abs(oy) > (gira ? 0.32 : 0.4))) || d > 0.26)) {
          // clavado pero lejos de su sitio: paso corto; girando, el pie cae ya orientado hacia donde acabará el cuerpo
          p.pide = p.rev = false; p.paso = 0; p.mundo = true; p.dur = clamp(0.24 + d * 0.4, 0.24, 0.4); p.apoya = false;
          p.wx0 = p.ax; p.wz0 = p.az; p.wy0 = p.ayaw; p.alza = clamp(0.03 + d * 0.12 + Math.abs(oy) * 0.02, 0.035, 0.06);
          p.lead = gira ? clamp((ctx.falta || 0) * 0.5, -0.6, 0.6) : 0;
          this._canto(p, ctx, px, pz, yawM, lx, lz, fx, fz, o);
          p.sub = p.hd !== null && p.hd - ctx.y - p.h > 0.05; if (p.sub) p.dur += 0.14; // sube al escalón: primero arriba y luego adelante
        } else if (!lento && (d > 0.15 || Math.abs(oy) > 0.45) && p.tot > 0.03) {
          // en marcha el cuerpo se ha ido más de lo que da la pierna: el pie se levanta antes de tiempo
          p.paso = 0; p.mundo = false; p.dur = 0.15; p.x0 = ox; p.z0 = oz; p.y0 = oy; p.alza = 0.05; p.apoya = false;
        } else {
          const lim = lento ? 0.3 : 0.17;
          if (d > lim) { // más no se estira: el ancla cede (se nota menos que una pierna de goma)
            const k = lim / d; ox *= k; oz *= k;
            p.ax = ctx.x + (px + ox) * lx + (pz + oz) * fx; p.az = ctx.z + (px + ox) * lz + (pz + oz) * fz;
          }
          if (lento && Math.abs(oy) > 0.5) { // el que se queda pivota sobre la bola, sin prisa
            const v = Math.min(3, (Math.abs(oy) - 0.5) * 14) * dt * Math.sign(oy); oy -= v; p.ayaw = envuelve(p.ayaw - v);
          }
          const ly = lento ? 1.05 : 0.45;
          if (Math.abs(oy) > ly) { oy = Math.sign(oy) * ly; p.ayaw = yawM + oy; }
        }
        p.ox = ox; p.oz = oz; p.oy = oy; p.vx = p.vz = p.voy = 0;
      } else {
        p.apoya = false;
        if (p.paso < 0) {
          // en el aire: el desfase se apaga con un muelle crítico (vida media 0,07 s)
          // (en una escalera no se apaga a cero, sino a lo que hace falta para no meter la puntera en la contrahuella)
          const y = (2 * Math.LN2) / (p.ex || p.ez ? clamp((ctx.pisa?.[s].t || 0) * 0.3, 0.022, 0.045) : 0.07), e = Math.exp(-y * dt);
          p.ox -= p.ex; p.oz -= p.ez;
          for (const [a, v] of EJES) { const j = p[v] + p[a] * y; p[a] = e * (p[a] + j * dt); p[v] = e * (p[v] - j * y * dt); }
          p.ox += p.ex; p.oz += p.ez;
        }
      }
      // --- pie girado y desplazado
      const cua = p.apoya ? p.cual : 'bola';
      c.apoyo(s, cua, _p, 0);
      if (Math.abs(p.oy) > 1e-4) {
        qEje(_q, 0, 0, 1, 0, p.oy);
        const k = Math.sin(p.oy), m = Math.cos(p.oy);
        const ex = P[f * 3] - _p[0], ez = P[f * 3 + 2] - _p[2];
        P[f * 3] = _p[0] + m * ex + k * ez; P[f * 3 + 2] = _p[2] - k * ex + m * ez;
        qMul(G, f * 4, _q, 0, G, f * 4); qMul(G, b * 4, _q, 0, G, b * 4);
      }
      let tx = P[f * 3] + p.ox, ty = P[f * 3 + 1], tz = P[f * 3 + 2] + p.oz;
      if (!p.apoya) { p.sup = null; if (p.paso < 0) p.hd = null; }
      if (p.paso >= 0) { const k = clamp(p.paso, 0, 1); ty += Math.sin(Math.PI * Math.pow(k, 0.8)) * p.alza; }
      // --- suelo de debajo
      const ux = _p[0] + p.ox, uz = _p[2] + p.oz;
      let h = gx * ux + gz * uz + ctx.hs;
      if (ctx.suelo) {
        const wx = ctx.x + ux * lx + uz * fx, wz = ctx.z + ux * lz + uz * fz;
        const m = this._pisable(ctx, wx, wz, gx, gz, lx, lz, fx, fz), h0 = h;
        if (m != null && Math.abs(m - ctx.y - h0) > 0.05) p.esc = 0.7; else p.esc -= dt; // hay escalones cerca
        if (m != null) h = m - ctx.y;
        if (p.paso >= 0 && p.mundo && p.hd !== null) { 
          const a = yawM + p.oy, q = p.hd - ctx.y, t = ctx.suelo(wx - Math.sin(a) * PUNTA, wz - Math.cos(a) * PUNTA);
          h = Math.max(h, q); if (t != null && t - ctx.y - h < 0.3) h = Math.max(h, t - ctx.y);
          if (h > p.h) p.h += (h - p.h) * (1 - Math.exp(-dt * 24));
        } // sube antes de llegar al escalón
        if (!p.apoya && ctx.rapidez > 0.4) {
          // en vuelo mira adónde va: así el pie ya está alto cuando llega el escalón
          const k = clamp(0.1 + ctx.rapidez * 0.05, 0.12, 0.34) / ctx.rapidez;
          const m2 = this._pisable(ctx, wx + ctx.vx * k, wz + ctx.vz * k, gx, gz, lx, lz, fx, fz);
          if (m2 != null) h = Math.max(h, m2 - ctx.y);
          if (m2 != null && Math.abs(m2 - ctx.y - h0 - (gx * (ctx.vx * lx + ctx.vz * lz) + gz * (ctx.vx * fx + ctx.vz * fz)) * k) > 0.06) p.esc = 0.7;
        }
        { // ¿va a pisar en un escalón? un rayo bajo la puntera, donde caerá
          const D = ctx.pisa?.[s];
          if (p.esc <= 0 && !p.apoya && D?.hay && D.t < 0.3 && m != null) {
            const dx = -Math.sin(D.yaw) * PUNTA, dz = -Math.cos(D.yaw) * PUNTA, ex = D.x + dx - ctx.x, ez = D.z + dz - ctx.z, q = this._pisable(ctx, D.x + dx, D.z + dz, gx, gz, lx, lz, fx, fz);
            if (q != null && Math.abs(q - ctx.y - ctx.hs - gx * (ex * lx + ez * lz) - gz * (ex * fx + ez * fz)) > 0.06) p.esc = 0.7;
          }
        }
        if (p.apoya && ctx.rapidez < 0.3 && p.hd !== null && m != null) h = p.hd - ctx.y;
        else if (p.esc > 0 && m != null) {
          if (p.apoya) {
            // la suela es rígida: descansa en lo más alto que tenga debajo entre el talón y la bola, y ahí se queda mientras pisa
            if (p.sup === null) {
              const a = yawM + p.oy, dx = -Math.sin(a), dz = -Math.cos(a), t = cua === 'talon' ? 0 : cua === 'bola' ? -LARGO : -LARGO - 0.075;
              p.sup = m;
              for (const d of [t, t + LARGO]) if (d) { const q = ctx.suelo(wx + dx * d, wz + dz * d); if (q != null && q > p.sup && q - m < 0.25) p.sup = q; }
            }
            h = p.sup - ctx.y;
          } else {
            const D = ctx.pisa?.[s], a = yawM + p.oy;
            if (D?.hay) {
              const q = this._pisable(ctx, D.x, D.z, gx, gz, lx, lz, fx, fz);
              if (q != null && Math.abs(q - m) < 0.6) { if (q - ctx.y > h && D.t < 0.22) h = q - ctx.y; if (D.t < 0.4) this._bordillo(p, ctx, D.x, D.z, q, D.yaw, lx, lz, fx, fz, gx, gz); }
            }
            const q = ctx.suelo(wx - Math.sin(a) * -LARGO, wz - Math.cos(a) * -LARGO);
            if (q != null && q - m < 0.25) h = Math.max(h, q - ctx.y); // bajando, el talón libra el canto de atrás
          }
        } else p.ex = p.ez = 0;
      }
      // --- lo que pisa este pie: seis rayos bajo la suela, una vez por pisada
      if (!p.apoya) p.med = p.fit = false;
      else if (ctx.suelo) {
        const X = ctx.x + ux * lx + uz * fx, Z = ctx.z + ux * lz + uz * fz;
        if (!p.med || Math.abs(X - p.mxw) + Math.abs(Z - p.mzw) > 0.07 && p.cual === p.mcu) {
          const a = yawM + p.oy, t = cua === 'talon' ? LARGO : cua === 'punta' ? -0.075 : 0, bxw = X - Math.sin(a) * t, bzw = Z - Math.cos(a) * t;
          const k = this._planta(ctx, bxw, bzw, a, ctx.y + ctx.hs + gx * ux + gz * uz);
          p.med = true; p.mxw = X; p.mzw = Z; p.mcu = p.cual; p.fit = k === 6 || (ctx.rapidez < 0.3 && this.alt > -1e8); p.px = this.gX; p.pz = this.gZ; p.falt = this.alt; p.fbx = bxw; p.fbz = bzw;
        }
        if (p.fit) h = p.falt + p.px * (X - p.fbx) + p.pz * (Z - p.fbz) - ctx.y;
      } else { p.px = gx * lx + gz * fx; p.pz = gx * lz + gz * fz; }
      h *= w;
      {
        const k = 1 - Math.exp(-dt * (p.apoya ? 28 : 12)), mx = p.apoya ? p.px : gx * lx + gz * fx, mz = p.apoya ? p.pz : gx * lz + gz * fz;
        p.wgx += (mx - p.wgx) * k; p.wgz += (mz - p.wgz) * k; p.gx = p.wgx * lx + p.wgz * lz; p.gz = p.wgx * fx + p.wgz * fz;
      }
      // lo que cambia por moverse el pie sobre la cuesta se sigue al momento; solo se suaviza lo que se aparta de ella
      {
        const X = ctx.x + ux * lx + uz * fx, Z = ctx.z + ux * lz + uz * fz;
        if (p.pl !== null && w > 0.5) { const d = (gx * lx + gz * fx) * (X - p.pl) + (gx * lz + gz * fz) * (Z - p.hs); if (Math.abs(d) < 0.1) p.h += d; }
        p.pl = X; p.hs = Z;
      }
      if (Math.abs(h - p.h) > 0.8 || !ctx.suelo) { p.h = h; p.vh = 0; } else if (p.apoya) {
        const a = p.h; p.h += (h - p.h) * (1 - Math.exp(-dt * 40)); p.vh = dt > 0 ? (p.h - a) / dt : 0;
      } else { // en el aire, muelle crítico: sube y baja sin tirones
        const y = 21 + Math.min(4.6, ctx.rapidez) * 2.2, e = Math.exp(-y * dt), d = p.h - h, j = p.vh + d * y;
        p.h = h + e * (d + j * dt); p.vh = e * (p.vh - j * y * dt);
      }
      const alto = Math.max(0, _p[1]); // altura de la bola sobre el suelo en la captura
      // en el aire, sobre un escalón que sube: el pie pasa por encima
      if (!p.apoya && h > p.h && !ctx.suelo) ty += Math.min(0.12, h - p.h) * suave(0.01, 0.06, alto);
      ty += p.h;
      // --- de pie, la planta entera en el suelo (salvo de puntillas o con la rodilla en tierra, que en la captura van muy inclinadas)
      p.ll += ((ctx.quieto ? 1 : 0) - p.ll) * (1 - Math.exp(-dt * 10));
      const bx = _p[0], by = _p[1], bz = _p[2]; // punto de apoyo antes de tocar la orientación
      let giro = false;
      if (p.ll > 0.01) {
        c.apoyo(s, 'talon', _p, 0); const y0 = _p[1]; c.apoyo(s, 'bola', _p, 0);
        const k = p.ll * (1 - suave(0.24, 0.46, Math.abs(y0 - _p[1]) / LARGO));
        if (k > 0.01) {
          const yr = c.r.yawPie[s];
          qRot(_p, 3, G, b * 4, c.r.dedos[s], 0);
          qEje(_q, 0, 0, 1, 0, Math.atan2(P[b * 3] - P[f * 3] + _p[3] * 0.1, P[b * 3 + 2] - P[f * 3 + 2] + _p[5] * 0.1) + (p.apoya || p.paso >= 0 ? 0 : 0) - yr);
          for (const i of [f, b]) { qMul(_qi, 0, _q, 0, c.r.G, i * 4); qMezcla(G, i * 4, G, i * 4, _qi, 0, k); }
          giro = true;
        }
      }
      // --- planta con la pendiente (cerca del suelo)
      const gm = hip(p.gx, p.gz);
      if (gm > 0.004) {
        const k = 1 - suave(0.04, 0.2, alto) * 0.75, t = Math.min(Math.atan(gm), TOPE_PLANTA) * k * w;
        if (t > 1e-3) {
          qEje(_q, 0, -p.gz / gm, 0, p.gx / gm, t); // eje horizontal perpendicular a la subida
          qMul(G, f * 4, _q, 0, G, f * 4); qMul(G, b * 4, _q, 0, G, b * 4);
          giro = true;
        }
      }
      if (giro) { // el pie gira sobre su punto de apoyo, no sobre el tobillo
        const x0 = P[f * 3], y0 = P[f * 3 + 1], z0 = P[f * 3 + 2];
        c.pos(b); c.apoyo(s, cua, _p, 0);
        tx += bx - _p[0]; ty += by - _p[1]; tz += bz - _p[2];
        void x0; void y0; void z0;
      }
      // --- asiento: la suela de la bota (lo más bajo entre talón, bola y puntera) descansa en su suelo mientras pisa; la captura la
      //     deja a veces a unos centímetros. En el aire, si va deprisa, lo libra con holgura: ni roza ni flota.
      {
        P[f * 3] = tx; P[f * 3 + 1] = ty; P[f * 3 + 2] = tz; c.pos(b);
        let bajo = 1e9, vp = 0;
        const canto = p.esc > 0 && !p.apoya && ctx.suelo && w > 0.5; // en el aire junto a un canto: el suelo de verdad bajo cada punto, ahora y un poco más adelante
        for (let i = 0; i < 3; i++) {
          c.apoyo(s, PUNTOS[i], _p, 0);
          let g = p.h + (p.gx * (_p[0] - ux) + p.gz * (_p[2] - uz)) * w;
          const X = ctx.x + _p[0] * lx + _p[2] * fx, Z = ctx.z + _p[0] * lz + _p[2] * fz;
          if (i === 1) { vp = dt > 0 && p.sx !== undefined ? hip(X - p.sx, Z - p.sz) / dt : 0; p.sx = X; p.sz = Z; p.dx = X - (p.X ?? X); p.dz = Z - (p.Z ?? Z); p.X = X; p.Z = Z; }
          if (canto) {
            const q = ctx.suelo(X, Z); if (q != null && q - ctx.y - g < 0.35) g = Math.max(g, q - ctx.y);
            if (i !== 0 && dt > 0) { const k = 0.05 / dt, q2 = ctx.suelo(X + (p.dx || 0) * k, Z + (p.dz || 0) * k); if (q2 != null && q2 - ctx.y - g < 0.25) g = Math.max(g, q2 - ctx.y - 0.02); }
          }
          bajo = Math.min(bajo, _p[1] - g);
        }
        if (w < 0.5) p.as += (0 - p.as) * (1 - Math.exp(-dt * 14));
        else if (p.apoya) { const m = clamp(-bajo, -0.16, 0.16); p.as += (m - p.as) * (1 - Math.exp(-dt * 38)); if (bajo + p.as < -0.004) p.as = Math.min(0.16, -bajo - 0.004); if (s && ctx.rodilla) p.as = Math.max(p.as, Math.min(0.16, 0.013 - bajo)); /* con la rodilla en tierra apoya la puntera de canto */ } else {
          const m = Math.max(0, 0.024 * suave(0.12, 0.7, vp) - bajo); p.as += (m - p.as) * (1 - Math.exp(-dt * (m > p.as ? 40 : 12)));
          if (bajo + p.as < 0) p.as = Math.min(0.16, -bajo);
        }
        ty += p.as;
      }
      p.tx = tx; p.ty = ty; p.tz = tz;
    }
    // --- pelvis: baja hacia el pie que tiene el suelo más bajo y, si hace falta, hasta que las dos piernas lleguen
    //     (manda el que apoya: el que va por el aire apenas cuenta)
    const h0 = S[0].h * (S[0].apoya ? 1 : 0.2), h1 = S[1].h * (S[1].apoya ? 1 : 0.2);
    //     andando o corriendo la cadera apenas se hunde: subiendo, el pie de atrás se despega antes; parado, se reparte
    const corre = suave(0.6, 1.8, ctx.rapidez), sb = clamp((ctx.pend || 0) * 3, -1, 1);
    const hm = Math.min(h0, h1, 0), min = Math.max(hm * (0.75 - 0.3 * corre), -0.34 + corre * (0.21 + 0.05 * sb)) + Math.max(0, Math.min(h0, h1)) * 0.8;
    this.baja += (min - this.baja) * (1 - Math.exp(-dt * 8));
    let dy = this.baja - (ctx.agacha || 0) - this.rod;
    const Lm = (c.r.muslo + c.r.gemelo) * c.e * 0.997;
    let falta = 0;
    for (let s = 0; s < 2; s++) {
      const p = S[s], t = PIERNA[s][0];
      const ex = p.tx - P[t * 3] - (ctx.lado || 0), ez = p.tz - P[t * 3 + 2], r2 = Lm * Lm - ex * ex - ez * ez;
      const top = p.ty + (r2 > 0 ? Math.sqrt(r2) : 0);
      const nec = P[t * 3 + 1] + dy - top;
      const tope = 0.2 - 0.11 * corre;
      if (nec > tope + 0.03 && p.apoya && corre > 0.3 && p.tot > 0.05) p.suelta = 0.14;
      if (nec > 0) falta = Math.max(falta, Math.min(tope, nec * (p.apoya ? 1 : 0.35)));
    }
    this.extra += (falta - this.extra) * (1 - Math.exp(-dt * (falta > this.extra ? 45 : 9)));
    dy -= this.extra;
    c.p[1] += dy;
    const lado = ctx.lado || 0; c.p[0] += lado;
    for (let i = 0; i < 16; i++) { P[i * 3 + 1] += dy; P[i * 3] += lado; }
    // --- IK, sin atravesar el suelo
    for (let s = 0; s < 2; s++) {
      const p = S[s], [, , f] = PIERNA[s];
      // altura del talón y de la bola con la orientación final
      P[f * 3] = p.tx; P[f * 3 + 1] = p.ty; P[f * 3 + 2] = p.tz;
      // en el aire la pierna no se pliega mucho más que en la captura, aunque el suelo suba: el pie baja lo que pueda
      if (p.bl > 0.01) {
        const t = PIERNA[s][0] * 3, ex = p.tx - P[t], ez = p.tz - P[t + 2], m = Math.max(0.3 * c.e, Math.min(0.8 * p.lc, 0.62 * c.e)), v = m * m - ex * ex - ez * ez;
        if (v > 0) { const y = P[t + 1] - Math.sqrt(v), ab = p.h + 0.12 * c.e; if (p.ty > y) p.ty += (Math.max(y, Math.min(ab, p.ty)) - p.ty) * p.bl; }
        P[f * 3 + 1] = p.ty;
      }
      p.bl += ((p.apoya ? 0 : 1) - p.bl) * (1 - Math.exp(-dt * (p.apoya ? 45 : 14)));
      c.piernaIK(s, p.tx, p.ty, p.tz, p.bl);
    }
    // --- rodilla derecha en tierra: la cadera sube o baja hasta que la rodilla (o su rodillera) descansa en el suelo que tiene debajo
    if (dt > 0) {
      let e = -this.rod;
      if (ctx.rodilla) {
        const k = PIERNA[1][1] * 3, x = P[k], z = P[k + 2], q = ctx.suelo ? ctx.suelo(ctx.x + x * lx + z * fx, ctx.z + x * lz + z * fz) : null, pl = gx * x + gz * z + ctx.hs;
        const g = q != null && Math.abs(q - ctx.y - pl) < 0.25 ? q - ctx.y : pl, a = P[k + 1] - g - ctx.rodilla;
        if (a < 0.2) e = a;
      }
      this.rod = clamp(this.rod + e * (1 - Math.exp(-dt * 7)), -0.18, 0.14);
    }
    this.dy = dy;
  }
}

const LARGO = 0.2, PUNTA = 0.088; // de la bola al talón y a la puntera de la bota
const CAE = new Float64Array(3);
const _h = new Float64Array(6);
const SUELA = [0, 0.045, 0, -0.045, 0.09, 0, -0.205, 0, -0.11, 0.05, -0.11, -0.05]; // adelante y al lado, desde la bola
const RADIOS = [0.05, 0.1, 0.15, 0.2];
const PUNTOS = ['talon', 'bola', 'punta'];
const EJES = [['ox', 'vx'], ['oz', 'vz'], ['oy', 'voy']];
void qEntre; void H;
