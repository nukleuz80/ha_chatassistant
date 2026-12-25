import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';
import { caDialog } from '../ui/dialogs.js';

// Enter and Space press elements that only look like buttons (role="button"
// on a div), as a real button would; own handlers that already acted win (D10)
export function caKeyActivate(root) {
  root.addEventListener('keydown', (ev) => {
    if (ev.defaultPrevented || (ev.key !== 'Enter' && ev.key !== ' ')) return;
    const el = ev.target;
    if (!el || !el.getAttribute || el.getAttribute('role') !== 'button') return;
    if (/^(BUTTON|A|INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) return;
    ev.preventDefault();
    el.click();
  });
}

export function caConfirmDoorUnlock(root, lock = false) {
  return caDialog(root, {
    title: caT('Tür öffnen?'),
    message: lock ? caT('Das Schloss wird jetzt geöffnet. Öffne nur, wenn die Person am Eingang eindeutig bekannt ist.') : caT('Der Türsummer wird jetzt für 5 Sekunden ausgelöst. Öffne nur, wenn die Person am Eingang eindeutig bekannt ist.'),
    confirmText: caT('Tür öffnen'),
    cancelText: caT('Nicht öffnen'),
    danger: true,
  });
}

export function caCameraStatusHtml() {
  return `<div class="doorbell-status" role="status">
    <span class="doorbell-status-text">${caT('Verbindet …')}</span>
    <button type="button" class="doorbell-play" hidden>${caT('Pausiert – tippen zum Fortsetzen')}</button>
    <div class="doorbell-diag" hidden style="font-size:11px;opacity:.85;margin-top:2px;max-width:260px;word-break:break-word;"></div>
  </div>`;
}

export const CA_CAMERA_CSS = `
  .ca-camera-actions { display: grid; gap: 10px; min-width: 0; }
  .ca-camera-actions button[hidden], .ca-camera-actions:not(:has(button:not([hidden]))),
  .ca-camera-actions section:not(:has(button:not([hidden]))),
  .ca-camera-actions:has(#cameraSound[hidden]) .ca-listen-option { display: none; }
  .ca-camera-actions .ca-section-title {
    display: flex; align-items: center; justify-content: space-between;
    font-size: .7rem; font-weight: 700; text-transform: uppercase; letter-spacing: .09em;
    color: var(--secondary-text-color); margin: 0 2px 5px;
  }
  .ca-camera-actions small { text-transform: none; letter-spacing: normal; font-size: .75rem; }
  .ca-camera-actions .ca-set-group {
    border: 1px solid var(--ca-border); border-radius: var(--ca-r-md);
    background: var(--ca-surface-1); padding: 8px;
  }
  .ca-camera-tiles { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; }
  .ca-camera-quick { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .ca-camera-quick button:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .ca-camera-actions button {
    display: flex; align-items: center; justify-content: center; gap: 6px;
    min-height: 44px; min-width: 44px; padding: 8px; cursor: pointer;
    font: inherit; font-size: var(--ca-fs-sm); font-weight: 600; overflow-wrap: anywhere;
    border-radius: var(--ca-r-sm); border: 1px solid var(--ca-border);
    color: var(--primary-text-color); background: var(--card-background-color);
  }
  .ca-camera-actions button.ca-quick-tile { align-items: center; text-align: center; }
  .ca-camera-actions .ca-camera-tiles button { min-height: 64px; flex-direction: column; }
  .ca-camera-actions button:disabled { opacity: .55; cursor: default; }
  .ca-camera-actions button[aria-pressed=true] {
    background: var(--ca-primary-fill); color: var(--ca-on-accent);
  }
  .ca-camera-actions .ca-listen-option.ca-set-row {
    display: flex; align-items: center; justify-content: space-between;
    min-height: 44px; padding: 4px 4px 0; font-size: var(--ca-fs-sm);
  }
  .ca-listen-option ha-switch {
    --ha-switch-min-touch-size: 44px;
    display: inline-flex; align-items: center; min-width: 44px; min-height: 44px;
  }
  .ca-camera-actions .ca-ring { width: 100%; min-height: 64px; font-size: var(--ca-fs-md); }
  .ca-camera-actions .ca-unlock {
    width: 100%; background: color-mix(in srgb, var(--ca-amber) 15%, transparent);
    border-color: var(--ca-amber);
  }
`;

export const CA_DOORBELL_CSS = `
  .doorbell-panel { pointer-events: auto; width: min(760px, 100%); }
  .doorbell-head { display: flex; align-items: center; gap: 10px; padding: 16px; }
  .doorbell-head ha-icon { --mdc-icon-size: 24px; color: var(--ca-primary-text); }
  .doorbell-title { flex: 1; min-width: 0; font-size: 1.15rem; font-weight: 500; }
  .doorbell-clock { color: var(--secondary-text-color); font-size: var(--ca-fs-sm); font-variant-numeric: tabular-nums; }
  .doorbell-media {
    position: relative;
    aspect-ratio: 4 / 3;
    overflow: hidden;
    background: #000;
  }
  .doorbell-poster, .doorbell-player {
    position: absolute; inset: 0; width: 100%; height: 100%;
  }
  .doorbell-poster { object-fit: cover; transition: opacity .25s ease; }
  .doorbell-player { z-index: 1; opacity: 0; transition: opacity .25s ease; }
  .doorbell-player webrtc-camera { display: block; position: absolute; inset: 0; width: 100%; height: 100%; }
  .doorbell-media[data-phase="live"] .doorbell-player { opacity: 1; }
  .doorbell-media[data-phase="live"] .doorbell-poster { opacity: 0; }
  .doorbell-status {
    position: absolute; left: 10px; bottom: 10px; z-index: 3;
    max-width: calc(100% - 20px);
    box-sizing: border-box; border-radius: var(--ca-r-sm);
    background: var(--card-background-color); color: var(--primary-text-color);
    font-size: var(--ca-fs-sm);
  }
  .doorbell-status-text, .doorbell-play {
    display: inline-flex; align-items: center; justify-content: center;
    min-height: 44px; min-width: 44px; padding: 0 10px; cursor: pointer;
  }
  .doorbell-play {
    border: 0; background: transparent; color: var(--ca-primary-text);
    font: inherit; text-decoration: underline;
  }
  .doorbell-actions, .ring-actions {
    display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; padding: 12px;
  }
  ${CA_CAMERA_CSS}
`;

export function caDoorbellHeadHtml(icon, title, status = '') {
  return `<div class="doorbell-head">
    <ha-icon icon="${icon}" aria-hidden="true"></ha-icon>
    <span class="doorbell-title">${caEscape(title)}</span>
    <span class="doorbell-clock" role="status">${status}</span>
  </div>`;
}

export function caCameraTilesHtml(tiles, options = '') {
  return `<div class="ca-set-group"><div class="ca-camera-tiles">${tiles}</div>${options}</div>`;
}

export function caCameraTalkHtml(canTalk) {
  if (!window.AudioContext || !navigator.mediaDevices?.getUserMedia) return '';
  return `<button type="button" class="ca-quick-tile" id="cameraTalk" aria-pressed="false" ${canTalk ? '' : 'hidden'}>
    <ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Sprechen')}</span></button>`;
}

export function caCameraActionsHtml({ doorbell, talk = '', quick, unlock, popup = false, ring = false }) {
  return `<div class="ca-camera-actions" ${popup ? 'id="ringTalkback"' : ''}>
    ${ring ? `<section><button type="button" class="ca-ring" id="cameraRing">
      <ha-icon icon="mdi:bell-ring"></ha-icon>${caT('Klingeln')}</button></section>` : ''}
    <section>
      <div class="ca-section-title">${doorbell ? caT('Gegensprechen') : caT('Zuhören')}
        ${doorbell ? `<small class="ca-listen-option">${caT('Experimentell')}</small>` : ''}
      </div>
      ${caCameraTilesHtml(`
        <button type="button" class="ca-quick-tile" id="cameraSound" aria-pressed="false" hidden disabled>
          <ha-icon icon="mdi:volume-off"></ha-icon>${caT('Zuhören')}</button>
        ${talk}`, doorbell ? `<div class="ca-set-row ca-listen-option">${caT('Halb-Duplex')}
          <ha-switch id="cameraHalfDuplex" aria-label="${caT('Halb-Duplex')}"></ha-switch></div>` : '')}
    </section>
    ${quick ? `<section>
      <div class="ca-section-title">${caT('Kurzantworten')}</div>
      <div class="ca-set-group ca-camera-quick" id="cameraQuick" role="group" aria-label="${caT('Kurztexte')}"></div>
    </section>` : ''}
    ${unlock || popup ? `<section>
      <div class="ca-section-title">${caT('Tür')}</div>
      <button type="button" class="ca-unlock" id="${popup ? 'doorbellOpen' : 'cameraUnlock'}" ${unlock ? '' : 'hidden'}>
        <ha-icon icon="mdi:door-open"></ha-icon>${caT('Tür öffnen')}</button>
    </section>` : ''}
  </div>`;
}

