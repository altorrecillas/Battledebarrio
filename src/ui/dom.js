// Utilidades DOM compartidas por menús y HUD.
import '@fontsource/barlow-condensed/400.css';
import '@fontsource/barlow-condensed/500.css';
import '@fontsource/barlow-condensed/600.css';
import '@fontsource/barlow-condensed/700.css';
import '@fontsource/teko/400.css';
import '@fontsource/teko/500.css';
import '@fontsource/teko/600.css';
import './styles.css';

/** Crea un elemento: el('div.clase.otra', { attr }, hijos|texto). */
export function el(spec, attrs = null, children = null) {
  const [tag, ...classes] = spec.split('.');
  const node = document.createElement(tag || 'div');
  if (classes.length) node.className = classes.join(' ');
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'html') node.innerHTML = v;
      else if (k === 'text') node.textContent = v;
      else if (k === 'style' && typeof v === 'object') Object.assign(node.style, v);
      else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
      else if (k === 'dataset') Object.assign(node.dataset, v);
      else node.setAttribute(k, v === true ? '' : v);
    }
  }
  if (children != null) {
    for (const c of Array.isArray(children) ? children : [children]) {
      if (c == null || c === false) continue;
      node.appendChild(typeof c === 'string' || typeof c === 'number' ? document.createTextNode(String(c)) : c);
    }
  }
  return node;
}

export function uiRoot() {
  return document.getElementById('ui-root') || document.body;
}

export function fmtTime(sec) {
  if (!Number.isFinite(sec)) return '∞';
  sec = Math.max(0, Math.ceil(sec));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/** Escapa texto para innerHTML. */
export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/** Pequeño sonido de interfaz sin assets: el sistema de audio puede escucharlo vía bus 'ui:sound'. */
export function uiSound(bus, id) {
  bus?.emit?.('ui:sound', { id });
}

export const TEAM_UI = {
  A: { name: 'LOS LOBOS', short: 'LOBOS', color: '#3d7bff', text: '#8fb2ff' },
  B: { name: 'LOS CUERVOS', short: 'CUERVOS', color: '#ff6a2a', text: '#ffad85' },
};
