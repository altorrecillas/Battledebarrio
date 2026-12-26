// Pestaña Gráficos de Ajustes: calidad, carga del procesador, límite de imágenes, quién está frenando, volver a medir e informe.
// Las filas las pinta SettingsPanel.js con sus propios controles; aquí está lo que es de la calidad automática.
import { el, uiSound } from './dom.js';
import { calidadElegida } from '../config.js';
import { limitesPara, limiteEn } from '../core/Gobernador.js';
import { NOMBRE, NOMBRE_CARGA, CALIDADES } from '../core/Equipo.js';
import { AUTOMATICOS, CARGA } from '../core/Carga.js';
import './ajustesGraficos.css';

const FRENA = {
  procesador: 'frena el procesador', grafica: 'frena la gráfica', pantalla: 'al tope de tu pantalla', limite: 'al límite que has puesto', ritmo: 'ritmo parejo, el que tu equipo sostiene', casi: 'casi siempre al tope, pero algunas se retrasan', ninguno: 'no frenan ni el procesador ni la gráfica',
};

/** Filas de la pestaña. panel: SettingsPanel (con `_seg`, `_emit`, `settings`, `bus`, `engine`) */
export function filasDeCalidad(panel) {
  const { settings: s, engine } = panel, equipo = engine?.equipo, gob = engine?.gobernador, auto = s.autoQuality !== false;
  const puesta = (auto ? 'auto' : '') + s.quality;
  const rehaz = () => { if (panel.el.isConnected && panel.tab === 'graficos') panel.render(); };

  const deQue = auto
    ? `En este equipo, ${NOMBRE[s.quality]}${equipo?.ofrece ? `. Le sobra: puedes probar ${NOMBRE[equipo.ofrece]}` : equipo?.quizaMas ? '. Tu navegador no dice qué gráfica tienes: si va suelto, prueba Alta' : ''}`
    : 'Elegida por ti: el juego no la cambia';
  const calidad = panel._seg({
    label: 'Calidad', hint: deQue, value: auto ? 'auto' : s.quality, options: [['auto', 'Automática'], ...CALIDADES.map((q) => [q, NOMBRE[q]])],
    onPick: (v) => { calidadElegida(); panel._emit(v === 'auto' ? { autoQuality: true, quality: equipo?.recomendada ?? s.quality } : { autoQuality: false, quality: v }); rehaz(); },
  });
  calidad.classList.add('ag-ancha');

  const carga = panel._seg({
    label: 'Carga del procesador', hint: AUTOMATICOS.length < 3 ? 'Sombras de lejos' : 'Sombras y animación de lejos', value: s.carga ?? 'auto',
    options: [['auto', 'Auto'], ...Object.entries(NOMBRE_CARGA).filter(([n]) => AUTOMATICOS.includes(n) || n === s.carga)], onPick: (v) => panel._emit({ carga: v }),
  });
  carga.classList.add('ag-ancha');

  // El que eligió, en esta pantalla: si no reparte bien se aplica el más cercano, y se dice
  const hz = gob?.ritmo.hz || 0, puesto = Math.round(limiteEn(s.limite, hz)), posibles = limitesPara(hz).filter((l) => l !== puesto).concat(puesto || []).sort((a, b) => b - a);
  const limite = panel._seg({
    label: 'Límite de imágenes',
    hint: s.limite === 'auto' ? (hz ? `La más alta que tu equipo sostiene de las que reparten bien tus ${hz} Hz` : 'La más alta que tu equipo sostiene')
      : !hz ? 'Menos calor y menos ruido' : s.limite > 0 && puesto !== s.limite ? `Pusiste ${s.limite}: en esta pantalla, ${puesto || 'sin límite'}`
      : posibles.length ? `Las que reparten bien tus ${hz} Hz` : `En ${hz} Hz ninguno reparte bien las imágenes`,
    value: s.limite === 'auto' ? 'auto' : puesto, options: [['auto', 'Automático'], [0, 'Sin límite'], ...posibles.map((l) => [l, String(l)])], onPick: (v) => { panel._emit({ limite: v }); rehaz(); },
  });
  limite.classList.add('ag-ancha');

  // línea viva
  const dice = el('span', { text: 'Midiendo…' }), viva = el('div.ag-viva', { role: 'status' }, [el('i'), dice]);
  const pon = () => {
    if (gob && (gob.ritmo.hz || 0) !== hz) { rehaz(); return; } // ya se sabe el refresco, o ha cambiado de pantalla
    const a = gob?.ahora;
    const que = a ? `${a.fps} imágenes por segundo · ${FRENA[a.frena]}${a.tirones && a.frena !== 'casi' ? ', con algún tirón' : ''}` : 'Se sabrá en cuanto juegues un poco';
    const escala = engine?.dynScale < 1 ? ` · resolución al ${Math.round(engine.dynScale * 100)} %` : '';
    const nivel = gob?.reg?.mueveCarga && CARGA.nivel !== 'completa' ? ` · carga ${NOMBRE_CARGA[CARGA.nivel].toLowerCase()}` : '';
    const nuevo = `${panel.inGame && a ? 'Antes de la pausa: ' : ''}${que}${escala}${nivel}`;
    if (dice.textContent !== nuevo) dice.textContent = nuevo;
    viva.dataset.frena = a?.frena || '';
  };
  if (gob) {
    gob.mirando = true;
    if (!hz || !panel._refresco) { panel._refresco = true; gob.ritmo.vuelveAMedir?.(); }
    pon();
    const reloj = setInterval(() => {
      if (!viva.isConnected) clearInterval(reloj);
      else if ((s.autoQuality !== false ? 'auto' : '') + s.quality !== puesta) rehaz(); // la han cambiado desde fuera: la tarjeta del menú, o al volver a medir
      else if (viva.offsetParent) { gob.mirando = true; pon(); return; }
      gob.mirando = [...document.querySelectorAll('.ag-viva')].some((v) => v.offsetParent); // quitada, o abierta en el menú y ya jugando
    }, 500);
  }

  // botones
  const aviso = el('div.bdb-note', { role: 'status' });
  const boton = (texto, hace) => {
    const b = el('button.bdb-btn', { type: 'button', text: texto });
    b.addEventListener('click', async () => {
      uiSound(panel.bus, 'click');
      b.disabled = true;
      try { aviso.textContent = (await hace()) || ''; } catch (e) { console.warn('[ajustes]', e); aviso.textContent = 'No ha podido ser'; }
      b.disabled = false;
    });
    return b;
  };
  const informe = el('textarea.ag-informe', { readonly: true, rows: 7, spellcheck: 'false' });
  informe.hidden = true;
  informe.addEventListener('keydown', (e) => e.stopPropagation());
  const botones = el('div.ag-botones', null, [
    boton('Volver a medir mi equipo', async () => {
      const dicho = await equipo.vuelveAMedir();
      rehaz();
      const otro = panel.el.querySelector('.ag-dicho');
      if (otro && otro !== aviso) otro.textContent = dicho;
      return dicho;
    }),
    boton('Copiar informe', async () => {
      informe.value = await equipo.informe();
      informe.hidden = false; // a la vista: se ve qué lleva, y si el navegador no deja copiar se copia a mano
      informe.scrollIntoView({ block: 'nearest' });
      try { await navigator.clipboard.writeText(informe.value); } catch { informe.focus(); informe.select(); return document.execCommand('copy') ? 'Copiado' : 'Selecciónalo y cópialo con Ctrl+C'; }
      return 'Copiado. No lleva tu nombre ni se envía a ningún sitio';
    }),
  ]);
  aviso.classList.add('ag-dicho');
  return { arriba: [calidad, carga, limite, viva], abajo: equipo ? [botones, aviso, informe] : [] };
}
