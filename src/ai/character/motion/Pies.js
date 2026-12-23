// Pies que pisan: cada pie que la captura da por apoyado se queda clavado en su punto del mundo (talón, bola o punta: el más bajo), con el
// desfase apagándose al levantarlo; el suelo de debajo (plano de la cuesta o rayo) manda en la altura y la inclinación
// de la planta, y la pelvis baja lo justo para que las piernas lleguen. Parado, si el cuerpo gira o se mueve bajo unos
// pies clavados, da un paso corto de recolocación con un pie cada vez.
import { clamp, suave, envuelve, qMul, qEje, qEntre, qMezcla, qRot } from './mate.js';
import { PIERNA, H } from './Cuerpo.js';

const TOPE_PLANTA = (32 * Math.PI) / 180;
const _p = new Float64Array(9), _q = new Float64Array(4), _qi = Float64Array.of(0, 0, 0, 1);

export class Pies {
  constructor(cuerpo) {
    this.c = cuerpo;
    this.pie = [0, 1].map(() => ({ apoya: false, cual: 'bola', ax: 0, az: 0, ay: 0, ayaw: 0, ox: 0, oz: 0, vx: 0, vz: 0, oy: 0, voy: 0, h: 0, paso: -1, x0: 0, z0: 0, y0: 0, tx: 0, ty: 0, tz: 0, nx: 0, ny: 1, nz: 0, seg: 9, tot: 0, bl: 0, wx: 0, wz: 0, tarde: 0, suelta: 0, lc: 0.8, esc: 0, ex: 0, ez: 0, vh: 0, sup: null, pl: null, hs: 0 }));
    this.baja = 0; this.extra = 0; this.quietos = 0; this.yAnt = null;
    
    this.activo = true;
  }

  reinicia() {
    for (const p of this.pie) { p.apoya = false; p.ox = p.oz = p.vx = p.vz = p.oy = p.voy = 0; p.paso = -1; p.h = 0; p.esc = p.ex = p.ez = p.vh = 0; p.sup = p.pl = null; }
    this.baja = this.extra = 0; this.yAnt = null;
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
    if (Math.abs(d) > Math.min(0.75, 0.28 + 0.75 * Math.hypot(ex, ez))) return null;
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
    if (Math.abs(sube) < 0.5) { S[0].h -= sube; S[1].h -= sube; this.baja -= sube * 0.5; }
    for (let s = 0; s < 2; s++) {
      const p = S[s], o = S[1 - s], f = PIERNA[s][2], b = PIERNA[s][3];
      const bits = (ctx.bits >> (s * 2)) & 3;
      let quiere = bits !== 0 || ctx.quieto;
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
      p.lc = Math.hypot(P[f * 3] - P[PIERNA[s][0] * 3], P[f * 3 + 1] - P[PIERNA[s][0] * 3 + 1], P[f * 3 + 2] - P[PIERNA[s][0] * 3 + 2]); // cadera-tobillo en la captura
      // dirección del pie en el cuerpo: empeine más dedos (de puntillas el empeine cae a plomo y solo dicen algo los dedos)
      qRot(_p, 3, G, b * 4, c.r.dedos[s], 0);
      const yawPie = Math.atan2(P[b * 3] - P[f * 3] + _p[3] * 0.1, P[b * 3 + 2] - P[f * 3 + 2] + _p[5] * 0.1);
      const yawM = ctx.yaw + yawPie;
      p.seg += dt; p.tot = p.apoya ? p.tot + dt : 0; // desde el último cambio de punto y desde que pisa
      if (p.suelta > 0) { p.suelta -= dt; quiere = false; } // no llegaba: se ha despegado antes de tiempo
      // --- paso de recolocación (parado)
      if (p.paso >= 0) {
        p.paso += dt / p.dur;
        const k = suave(0, 1, p.paso);
        p.ox = p.x0 * (1 - k); p.oz = p.z0 * (1 - k); p.oy = p.y0 * (1 - k);
        p.vx = p.vz = p.voy = 0;
        if (p.paso >= 1) p.paso = -1;
        quiere = p.paso < 0 && quiere;
      }
      // tras un salto de toma el pie puede venir aún deprisa cuando la captura ya lo da por apoyado: se espera a que frene
      {
        const qx = px + p.ox, qz = pz + p.oz, wx = ctx.x + qx * lx + qz * fx, wz = ctx.z + qx * lz + qz * fz;
        if (quiere && !p.apoya && dt > 0 && p.tarde < 0.12 && Math.hypot(wx - p.wx, wz - p.wz) > 2.6 * dt) { quiere = false; p.tarde += dt; } else if (p.apoya || !quiere) p.tarde = 0;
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
        }
        const dx = p.ax - ctx.x, dz = p.az - ctx.z;
        const qx = dx * lx + dz * lz, qz = dx * fx + dz * fz;
        let ox = qx - px, oz = qz - pz, oy = envuelve(p.ayaw - yawM);
        const d = Math.hypot(ox, oz);
        const lento = ctx.rapidez < 0.3;
        if (lento && p.seg > 0.08 && ((o.paso < 0 && o.apoya && p.seg > 0.12 && (d > 0.12 || Math.abs(oy) > 0.42)) || d > 0.19)) {
          // clavado pero lejos de su sitio: paso corto
          p.paso = 0; p.dur = clamp(0.26 + d * 0.35, 0.26, 0.42); p.x0 = ox; p.z0 = oz; p.y0 = oy; p.apoya = false;
        } else if (!lento && (d > 0.15 || Math.abs(oy) > 0.45) && p.tot > 0.03) {
          // en marcha el cuerpo se ha ido más de lo que da la pierna: el pie se levanta antes de tiempo
          p.paso = 0; p.dur = 0.15; p.x0 = ox; p.z0 = oz; p.y0 = oy; p.apoya = false;
        } else {
          const lim = lento ? 0.3 : 0.17;
          if (d > lim) { // más no se estira: el ancla cede (se nota menos que una pierna de goma)
            const k = lim / d; ox *= k; oz *= k;
            p.ax = ctx.x + (px + ox) * lx + (pz + oz) * fx; p.az = ctx.z + (px + ox) * lz + (pz + oz) * fz;
          }
          const ly = lento ? 0.9 : 0.45;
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
      if (!p.apoya) p.sup = null;
      if (p.paso >= 0) ty += Math.sin(Math.PI * clamp(p.paso, 0, 1)) * 0.055;
      // --- suelo de debajo
      const ux = _p[0] + p.ox, uz = _p[2] + p.oz;
      let h = gx * ux + gz * uz + ctx.hs;
      if (ctx.suelo) {
        const wx = ctx.x + ux * lx + uz * fx, wz = ctx.z + ux * lz + uz * fz;
        const m = this._pisable(ctx, wx, wz, gx, gz, lx, lz, fx, fz), h0 = h;
        if (m != null && Math.abs(m - ctx.y - h0) > 0.05) p.esc = 0.7; else p.esc -= dt; // hay escalones cerca
        if (m != null) h = m - ctx.y;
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
        if (p.esc > 0 && m != null) {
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
      h *= w;
      // lo que cambia por moverse el pie sobre la cuesta se sigue al momento; solo se suaviza lo que se aparta de ella
      const pl = (gx * ux + gz * uz) * w, hs = ctx.hs * w;
      if (p.pl !== null && Math.abs(pl - p.pl) < 0.1) p.h += pl - p.pl + (Math.abs(hs - p.hs) < 0.03 ? hs - p.hs : 0);
      p.pl = pl; p.hs = hs;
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
      // --- planta con la pendiente (cerca del suelo)
      if (cuesta) {
        const k = 1 - suave(0.04, 0.2, alto) * 0.75;
        let ax = -gx, az = -gz;
        const m = Math.hypot(ax, az), t = Math.min(Math.atan(m), TOPE_PLANTA) * k * w;
        if (t > 1e-3) {
          ax /= m; az /= m;
          qEje(_q, 0, az, 0, -ax, t); // eje horizontal perpendicular a la subida
          // gira alrededor del punto de apoyo
          const rx = tx - ux, ry = ty - p.h - _p[1], rz = tz - uz;
          _p[3] = rx; _p[4] = ry; _p[5] = rz;
          rota(_q, _p, 3);
          tx = ux + _p[3]; ty = p.h + _p[1] + _p[4]; tz = uz + _p[5];
          qMul(G, f * 4, _q, 0, G, f * 4); qMul(G, b * 4, _q, 0, G, b * 4);
        }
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
    let dy = this.baja - (ctx.agacha || 0);
    const Lm = (c.r.muslo + c.r.gemelo) * c.e * 0.997;
    let falta = 0;
    for (let s = 0; s < 2; s++) {
      const p = S[s], t = PIERNA[s][0];
      const ex = p.tx - P[t * 3], ez = p.tz - P[t * 3 + 2], r2 = Lm * Lm - ex * ex - ez * ez;
      const top = p.ty + (r2 > 0 ? Math.sqrt(r2) : 0);
      const nec = P[t * 3 + 1] + dy - top;
      const tope = 0.2 - 0.11 * corre;
      if (nec > tope + 0.03 && p.apoya && corre > 0.3 && p.tot > 0.05) p.suelta = 0.14;
      if (nec > 0) falta = Math.max(falta, Math.min(tope, nec * (p.apoya ? 1 : 0.35)));
    }
    this.extra += (falta - this.extra) * (1 - Math.exp(-dt * (falta > this.extra ? 45 : 9)));
    dy -= this.extra;
    c.p[1] += dy;
    for (let i = 0; i < 16; i++) P[i * 3 + 1] += dy;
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
      let sube = 0;
      for (const cu of ['talon', 'bola', 'punta']) {
        c.apoyo(s, cu, _p, 0);
        const g = p.h + (cuesta ? (gx * (_p[0] - p.tx) + gz * (_p[2] - p.tz)) * w * 0.5 : 0);
        sube = Math.max(sube, g - _p[1]);
      }
      if (sube > 0 && w > 0.5) p.ty += Math.min(sube, 0.12);
      p.bl += ((p.apoya ? 0 : 1) - p.bl) * (1 - Math.exp(-dt * (p.apoya ? 45 : 14)));
      c.piernaIK(s, p.tx, p.ty, p.tz, p.bl);
    }
    this.dy = dy;
  }
}

const LARGO = 0.2, PUNTA = 0.088; // de la bola al talón y a la puntera de la bota
const EJES = [['ox', 'vx'], ['oz', 'vz'], ['oy', 'voy']];
function rota(q, v, i) {
  const x = v[i], y = v[i + 1], z = v[i + 2];
  const tx = 2 * (q[1] * z - q[2] * y), ty = 2 * (q[2] * x - q[0] * z), tz = 2 * (q[0] * y - q[1] * x);
  v[i] = x + q[3] * tx + q[1] * tz - q[2] * ty;
  v[i + 1] = y + q[3] * ty + q[2] * tx - q[0] * tz;
  v[i + 2] = z + q[3] * tz + q[0] * ty - q[1] * tx;
}
void qEntre; void qMezcla; void _qi; void H;
