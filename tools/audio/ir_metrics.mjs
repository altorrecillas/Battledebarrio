// Decay metrics of the procedural reverb presets of src/audio/ReverbIR.js (no browser needed):
// EDT, T20, T30 (Schroeder backward integral), C50 clarity, a brightness proxy (first-difference energy share,
// higher = brighter) and the L/R correlation. Usage: node tools/audio/ir_metrics.mjs
import { makeImpulse } from '../../src/audio/ReverbIR.js';

const ctx = {
  sampleRate: 48000,
  createBuffer(ch, n, sr) {
    const d = Array.from({ length: ch }, () => new Float32Array(n));
    return { numberOfChannels: ch, length: n, sampleRate: sr, duration: n / sr, getChannelData: (c) => d[c] };
  },
};
const rows = [];
for (const k of ['street', 'plaza', 'room', 'street_cal', 'plaza_cal']) {
  const b = makeImpulse(ctx, k);
  const x = b.getChannelData(0), y = b.getChannelData(1), sr = b.sampleRate, n = x.length;
  const e = new Float64Array(n);
  let acc = 0;
  for (let i = n - 1; i >= 0; i--) e[i] = acc += x[i] * x[i] + y[i] * y[i];
  const tAt = (v) => {
    for (let i = 0; i < n; i++) if (10 * Math.log10(e[i] / e[0] + 1e-20) <= v) return i / sr;
    return NaN;
  };
  const t5 = tAt(-5), t10 = tAt(-10), t25 = tAt(-25), t35 = tAt(-35);
  let e50 = 0, tot = 0, hf = 0, xy = 0, xx = 0, yy = 0;
  for (let i = 0; i < n; i++) {
    const p = x[i] * x[i] + y[i] * y[i];
    tot += p;
    if (i < 0.05 * sr) e50 += p;
    if (i) hf += (x[i] - x[i - 1]) ** 2;
    xy += x[i] * y[i];
    xx += x[i] * x[i];
    yy += y[i] * y[i];
  }
  rows.push({
    preset: k,
    len: +(n / sr).toFixed(2),
    EDT: +(6 * t10).toFixed(2),
    T20: +(3 * (t25 - t5)).toFixed(2),
    T30: +(2 * (t35 - t5)).toFixed(2),
    C50: +(10 * Math.log10(e50 / (tot - e50))).toFixed(1),
    bright: +(10 * Math.log10(hf / tot)).toFixed(1),
    LRcorr: +(xy / Math.sqrt(xx * yy)).toFixed(2),
  });
}
console.table(rows);
