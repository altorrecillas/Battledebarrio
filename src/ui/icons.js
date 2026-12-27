// Iconos SVG originales (siluetas planas, color = currentColor).
// Armas: viewBox 0 0 100 32, boca a la derecha. Iconos cuadrados (granada, cabeza, radar…): viewBox 0 0 32 32
// con la clase extra `sq` para poder dimensionarlos aparte.
const SHELL = 'M80 16C76 9 68 9 62 9L36 10l-4 2h-6l-4-4h-4v16h4l4-4h6l4 2 26 1c6 0 14 0 18-7z';

const P = {
  // Fusil de asalto con mira holográfica
  rifle: { d: 'M2 10l6-1 14 1 2-2h10V4h12v4h10l1 1h25v2h10v-1h6v4h-6v-1H82v3H57l-5 1-1 10-4 1-2-11h-4l-4 11h-5l3-11H24l-2 2-14 2-6 1z' },
  // Subfusil compacto con culata de alambre
  smg: { d: 'M4 9h3v2h19l2-3h2V5h10v3h28l2 2h8v1h7v3h-7v1H62l-4 1-1 13h-5l-1-13h-6l-4 11h-5l3-11h-9l-3-2H7v6H4z' },
  // Pistola
  pistol: { d: 'M24 8h2V6.5h2V8h44V6.5h2V8h2l1 2h3v3h-3v3H52l-2 2h-4l-1 2h-3l-4 10H28l5-14h-9z' },
  // Escopeta de corredera con tubo
  shotgun: { d: 'M1 12l5-2 16 1 4-2h18V8h12v1h40v3h-4v1H80v4H58v-2H46l-2 2h-4l-4 10h-5l4-10h-9l-4 2-16 4-5 1z' },
  // Fusil de cerrojo con visor
  sniper: { d: 'M1 11l5-2 14 2 4-1h6V7h3V5l3-1h20l3 1v2h3v3h8v1h27v2H70v2H52l-2 3h-3l-1-3h-4l-4 11h-5l3-11h-6l-6 3-18 3-5 1z' },
  // Cuchillo de combate
  knife: { d: 'M6 13h28l2-2h3v2h5v-1h42l10 3-8 4H44v-1h-5v3h-3l-2-2H6l-2-3z' },
  // Granada de fragmentación
  frag: { sq: true, d: 'M5 19a10 10 0 1 0 20 0a10 10 0 1 0-20 0zM11 6h8v4h-8zM19 5h4l4 4v10h-2v-9l-2-2h-4z', s: '<circle cx="8.5" cy="6" r="3" fill="none" stroke="currentColor" stroke-width="1.6"/>' },
  // Explosión
  blast: { sq: true, d: 'M16 1l3 8 7-5-2 8 8 1-7 5 6 6-8-1 1 8-6-5-4 7-1-8-8 3 4-7-7-4 8-2-4-7 8 3z' },
  // Proyectil de mortero
  mortar: { d: SHELL },
  // Bombardeo: tres proyectiles en caída
  barrage: { d: '', s: `<g transform="translate(2 1) scale(.46)"><path d="${SHELL}"/></g><g transform="translate(30 10) scale(.46)"><path d="${SHELL}"/></g><g transform="translate(58 1) scale(.46)"><path d="${SHELL}"/></g>` },
  // Radar (CHIVATO)
  radar: { sq: true, d: 'M16 16L16 3a13 13 0 0 1 11.3 6.5z', s: '<circle cx="16" cy="16" r="13" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="16" cy="16" r="7" fill="none" stroke="currentColor" stroke-width="1.4" opacity=".7"/><circle cx="16" cy="16" r="2"/>' },
  // Disparo a la cabeza
  head: { sq: true, d: 'M9 11a7 7 0 1 0 14 0a7 7 0 1 0-14 0zM4 31c0-7 5-11 12-11s12 4 12 11z' },
  skull: { sq: true, d: 'M16 2C9 2 4 7 4 13c0 4 2 7 5 8v5h14v-5c3-1 5-4 5-8 0-6-5-11-12-11zm-5 10a3 3 0 1 1 0 6 3 3 0 0 1 0-6zm10 0a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM12 27h2v3h-2zm6 0h2v3h-2z' },
  // Mando de juego y altavoz sin sonido
  mando: { sq: true, d: 'M9 8h14c4 0 6 3 7 9 .8 5-.4 8-2.8 8-2.6 0-4.2-4-6.2-4H11c-2 0-3.6 4-6.2 4C2.4 25 1.2 22 2 17c1-6 3-9 7-9z', s: '<path d="M10.5 11.5v6M7.5 14.5h6" stroke="#101315" stroke-width="2"/><circle cx="20" cy="16.4" r="1.5" fill="#101315"/><circle cx="23.4" cy="12.8" r="1.5" fill="#101315"/>' },
  mudo: { sq: true, d: 'M3 12h6l8-7v22l-8-7H3z', s: '<path d="M21 12l8 8M29 12l-8 8" fill="none" stroke="currentColor" stroke-width="2.6"/>' },
  // Caída
  fall: { sq: true, d: 'M14 3h4v15h6l-8 11-8-11h6z' },
};

const WEAPON_ICON = {
  toro_ar: 'rifle', chispa_smg: 'smg', bravo_pistol: 'pistol', trueno_sg: 'shotgun', halcon_sr: 'sniper',
  frag: 'frag', frag_grenade: 'frag', grenade: 'frag', knife: 'knife', melee: 'knife', explosion: 'blast',
  mortar: 'mortar', barrage: 'barrage', radar: 'radar', fall: 'fall',
};

export function iconPath(name) {
  return (P[name] || P.blast).d;
}

export function icon(name, cls = 'ico') {
  const ic = P[name] || P.blast;
  const vb = ic.sq ? '0 0 32 32' : '0 0 100 32';
  const path = ic.d ? `<path d="${ic.d}"/>` : '';
  return `<svg class="${cls}${ic.sq ? ' sq' : ''}" viewBox="${vb}" fill="currentColor" aria-hidden="true">${path}${ic.s || ''}</svg>`;
}

export function weaponIcon(weaponId, cls = 'ico') {
  return icon(WEAPON_ICON[weaponId] || (weaponId ? 'rifle' : 'blast'), cls);
}
