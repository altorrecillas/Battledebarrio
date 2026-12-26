// Simulador de partida para el regulador: un equipo de mentira (lo que tarda el JavaScript, lo que trabaja la gráfica y el refresco de la
// pantalla) jugando un rato, con sus muertes, su puntería y sus tirones. Devuelve los cambios hechos y cómo ha ido.
//   js, grafica   ms a carga completa y escala 1: número, o función del segundo de partida
//   alivio        cuánto queda del JavaScript en cada nivel de carga · fijo: parte de la gráfica que no depende de la resolución
//   otro          ms que se lleva algo que no es ni una cosa ni la otra · tirones: s entre parones de 45 a 70 ms, o de `paron`
export function juega(Regulador, o = {}) {
  const { hz = 60, seg = 300, js = 8, grafica = 6, alivio = [1, 0.9, 0.84], fijo = 0.15, otro = 0, tirones = 0, paron = 0, ruido = 0.12, vaiven = 0.12, oculta = null, muere = 45, pausa = 0, semilla = 1, antes, ...conf } = o;
  let s = semilla;
  const azar = () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const r = new Regulador(conf), T = 1000 / hz, ESC = [1, 0.85, 0.7], en = (v, t) => (typeof v === 'function' ? v(t) : v);
  antes?.(r);
  r.partida();
  let t = 0, n = 0, golpe = tirones || Infinity, vivo = true, enCalma = false, visto = null, sig = pausa || Infinity;
  const cola = [], ms = [], cambios = [], hechos = (c, como) => { if (c) cambios.push({ ...c, s: +t.toFixed(1), como }); };
  while (t < seg) {
    const onda = 1 + vaiven * Math.sin(t / 9) + ruido * (azar() - 0.3);
    const e = ESC[r.escala] ** 2, J = en(js, t) * alivio[r.carga] * onda, G = en(grafica, t) * (fijo + (1 - fijo) * e) * (1 + ruido * (azar() - 0.3));
    let dt = Math.ceil(Math.max(J + 0.8, G + 0.3, otro ? otro * onda : 0) / T - 1e-6) * T; // el navegador avisa en cada refresco
    if (t > golpe) { dt += Math.ceil((paron || 45 + 25 * azar()) / T) * T; golpe = t + tirones * (0.6 + 0.8 * azar()); }
    const fase = muere ? t % muere : 0;
    if (muere && fase > muere - 3 !== !vivo) { vivo = !vivo; if (!vivo) enCalma = true; }
    if (enCalma) { enCalma = false; hechos(r.calma(), 'muerto'); }
    if (t > sig) { sig = t + pausa; r.corta(); hechos(r.calma(), 'pausa'); }
    if (oculta && t > oculta && t < oculta + 0.1) { r.corta(); t += 40; continue; } // la pestaña se va y vuelve: el hueco no se mide
    if (r.mide && r.cronometro && ++n % 10 === 0) cola.push([t + 0.05, G]);
    while (cola.length && cola[0][0] < t) r.grafica(cola.shift()[1]); // las lecturas llegan tarde
    const v = r.ultima;
    hechos(r.fotograma(dt, J, { ocupado: vivo && (t % 7) > 4.6 }), 'jugando');
    if (r.ultima !== v && !vivo) enCalma = true;
    if (r.ultima !== visto) visto = r.ultima;
    t += dt / 1000;
    ms.push([t, dt]);
  }
  const fin = ms.filter(([q]) => q > seg - 60).map((q) => q[1]).sort((a, b) => a - b), ini = ms.filter(([q]) => q < 10).map((q) => q[1]);
  const media = (l) => l.reduce((a, b) => a + b, 0) / l.length;
  return { r, cambios, escala: cambios.filter((c) => c.que === 'escala'), carga: cambios.filter((c) => c.que === 'carga'), empieza: media(ini), acaba: media(fin), p90: fin[Math.floor(fin.length * 0.9)], vista: cambios.filter((c) => c.que === 'escala' && c.como === 'jugando').length };
}
export const cuenta = (x) => x.cambios.map((c) => `${c.s}s ${c.que} ${c.de}→${c.a} (${c.por}, ${c.como})`).join(' · ') || 'sin cambios';
