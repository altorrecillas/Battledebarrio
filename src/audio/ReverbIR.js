// Procedural impulse responses for the environmental reverb send (generated at unlock / map change, no files).
//  - street:     narrow Spanish street — slapbacks off facades + a darkening diffuse tail (the geometry-exact first
//                reflections and the flutter come from the early-reflection network in Acoustics.js)
//  - plaza:      open square — later, sparser reflections off distant facades, longer and darker tail
//  - room:       small interior (bar, flat) — dense early reflections, short tail
//  - street_cal / plaza_cal: mountain village with lime-washed walls (Albanchez) — hard bright walls, very narrow
//                streets: shorter, brighter, denser early part
//  - street_mp / plaza_mp / barranco: Plaza de Tarragona — wide avenue, 90 m square and dry ravine (soft, dark, slow to build up)

function rng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296 * 2 - 1;
  };
}

const PRESETS = {
  street: {
    dur: 2.2, rt60: 1.35, pre: 0.014, rise: 0.035, lpStart: 7500, lpEnd: 1500, diffuse: 0.55,
    // [time s, gain, pan -1..1]: facades left/right, flutter between them, far buildings
    taps: [
      [0.019, 0.6, -0.7], [0.031, 0.5, 0.65], [0.052, 0.42, -0.4], [0.071, 0.38, 0.75], [0.097, 0.33, -0.6],
      [0.124, 0.27, 0.35], [0.158, 0.23, -0.2], [0.205, 0.18, 0.55], [0.262, 0.14, -0.65], [0.331, 0.11, 0.3],
      [0.43, 0.08, -0.35], [0.56, 0.06, 0.5],
    ],
  },
  plaza: {
    dur: 2.6, rt60: 1.7, pre: 0.03, rise: 0.08, lpStart: 6000, lpEnd: 1200, diffuse: 0.45,
    taps: [
      [0.065, 0.35, -0.6], [0.09, 0.3, 0.7], [0.125, 0.28, -0.2], [0.16, 0.25, 0.5], [0.21, 0.2, -0.7], [0.27, 0.16, 0.3],
      [0.35, 0.12, -0.4], [0.46, 0.09, 0.6], [0.6, 0.06, -0.2],
    ],
  },
  street_cal: {
    dur: 1.5, rt60: 0.95, pre: 0.008, rise: 0.02, lpStart: 9500, lpEnd: 2800, diffuse: 0.6,
    taps: [
      [0.012, 0.55, -0.75], [0.02, 0.5, 0.7], [0.033, 0.42, -0.6], [0.046, 0.36, 0.65], [0.061, 0.3, -0.5],
      [0.079, 0.25, 0.55], [0.1, 0.2, -0.4], [0.13, 0.15, 0.4], [0.17, 0.11, -0.3],
    ],
  },
  plaza_cal: {
    dur: 2.0, rt60: 1.25, pre: 0.02, rise: 0.05, lpStart: 8000, lpEnd: 2000, diffuse: 0.45,
    taps: [[0.05, 0.35, -0.6], [0.072, 0.3, 0.65], [0.1, 0.26, -0.3], [0.135, 0.22, 0.5], [0.18, 0.17, -0.6], [0.24, 0.12, 0.4]],
  },
  // the coast plaza: a wide avenue of low houses and garden walls, a 90 m round square, and a dry ravine of earth banks and trees
  street_mp: {
    dur: 1.9, rt60: 1.1, pre: 0.02, rise: 0.05, lpStart: 7000, lpEnd: 1500, diffuse: 0.45,
    taps: [
      [0.041, 0.5, -0.65], [0.058, 0.42, 0.6], [0.088, 0.34, -0.4], [0.121, 0.27, 0.7], [0.164, 0.2, -0.6], [0.215, 0.15, 0.3],
      [0.29, 0.11, -0.3], [0.38, 0.08, 0.5],
    ],
  },
  plaza_mp: {
    dur: 2.8, rt60: 1.75, pre: 0.05, rise: 0.12, lpStart: 5200, lpEnd: 1000, diffuse: 0.38,
    taps: [
      [0.15, 0.3, -0.7], [0.195, 0.26, 0.65], [0.24, 0.24, -0.25], [0.262, 0.2, 0.4], [0.33, 0.15, -0.55], [0.41, 0.12, 0.7],
      [0.52, 0.09, -0.35], [0.68, 0.06, 0.2],
    ],
  },
  barranco: {
    dur: 2.4, rt60: 1.5, pre: 0.03, rise: 0.16, lpStart: 2600, lpEnd: 650, diffuse: 0.6,
    taps: [[0.095, 0.2, -0.8], [0.118, 0.18, 0.8], [0.21, 0.14, -0.6], [0.236, 0.12, 0.65], [0.36, 0.09, 0], [0.55, 0.06, -0.3]],
  },
  room: {
    dur: 1.0, rt60: 0.55, pre: 0.003, rise: 0.012, lpStart: 9000, lpEnd: 2500, diffuse: 0.8,
    taps: [
      [0.004, 0.55, -0.5], [0.006, 0.5, 0.6], [0.009, 0.42, 0.1], [0.012, 0.4, -0.7], [0.015, 0.36, 0.4],
      [0.019, 0.3, -0.2], [0.024, 0.28, 0.7], [0.029, 0.24, -0.6], [0.035, 0.2, 0.2], [0.043, 0.16, -0.3],
    ],
  },
};

const SEED = { street: 0, room: 99, plaza: 31, street_cal: 57, plaza_cal: 73, street_mp: 17, plaza_mp: 41, barranco: 89 };

export function makeImpulse(ctx, kind = 'street') {
  if (!PRESETS[kind]) kind = 'street';
  const P = PRESETS[kind];
  const sr = ctx.sampleRate;
  const n = Math.floor(P.dur * sr);
  const buf = ctx.createBuffer(2, n, sr);
  let energy = 0;
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch);
    const r = rng(1234 + ch * 777 + SEED[kind]);
    let lp = 0;
    const k = -6.907755 / P.rt60;
    for (let i = 0; i < n; i++) {
      const t = i / sr;
      if (t < P.pre) continue;
      const fc = P.lpStart * Math.pow(P.lpEnd / P.lpStart, t / P.dur);
      const a = 1 - Math.exp((-2 * Math.PI * fc) / sr);
      lp += a * (r() - lp);
      const rise = Math.min(1, (t - P.pre) / P.rise);
      const fadeOut = i > n - sr * 0.05 ? (n - i) / (sr * 0.05) : 1;
      d[i] = lp * Math.exp(k * t) * rise * P.diffuse * fadeOut;
    }
    // discrete reflections: tiny band-limited clicks, panned per channel
    for (const [t, g, pan] of P.taps) {
      const chGain = ch === 0 ? Math.sqrt(0.5 * (1 - pan)) : Math.sqrt(0.5 * (1 + pan));
      const i0 = Math.floor((t + r() * 0.0006) * sr);
      const len = Math.floor(0.0025 * sr);
      let y = 0;
      for (let j = 0; j < len && i0 + j < n; j++) {
        const x = (j === 0 ? 1 : 0) + r() * 0.25;
        y += 0.45 * (x - y);
        d[i0 + j] += g * chGain * y * Math.exp(-j / (0.0006 * sr)) * 4;
      }
    }
    for (let i = 0; i < n; i++) energy += d[i] * d[i];
  }
  const s = 1 / Math.sqrt(energy / 2 + 1e-12);
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch);
    for (let i = 0; i < n; i++) d[i] *= s;
  }
  return buf;
}
