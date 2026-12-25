import { CA_DOORBELL_CSS, caDoorbellHeadHtml } from '../camera/common.js';
import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';
import { caUiStyle } from '../ui/bytes.js';

export class CaBabyphonePanel {
  panel(html, onClose = () => {}, { title, stop = false, menu = false, sender = false } = {}) {
    // Keep the modal independent of card rerenders, with the same scoped styles as the dock.
    const host = document.createElement('div');
    const root = host.attachShadow({ mode: 'open' });
    caUiStyle(root);
    const d = document.createElement('dialog');
    const name = menu ? caT('Babyphone') : caT('Babyphone und Geräuschwächter (experimentell)');
    d.className = 'doorbell-panel ca-baby' + (menu ? ' baby-menu' : sender ? ' baby-sender' : '');
    d.setAttribute('aria-label', title ? name + ' · ' + title : name);
    d.innerHTML = `<style>
      ${CA_DOORBELL_CSS}
      dialog.ca-baby {max-width:calc(100vw - 36px);padding:0;
        max-height:calc(100dvh - 2*max(18px,var(--safe-area-inset-top,env(safe-area-inset-top,0px)),var(--safe-area-inset-bottom,env(safe-area-inset-bottom,0px))));
        font-family:var(--paper-font-body1_-_font-family,Roboto,system-ui,sans-serif)}
      .ca-baby::backdrop {background:rgba(0,0,0,.5)}
      .doorbell-clock {max-width:45%;text-align:end}
      .doorbell-media {width:100%;max-height:55dvh}
      @media (max-height:620px) { .doorbell-media {max-height:32dvh} }
      .doorbell-status-text {cursor:default}
      .baby-body {padding:0 12px}
      .baby-body p {margin:8px 0}
      .baby-body label {display:flex;align-items:center;gap:8px;min-height:44px}
      .baby-body input {accent-color:var(--primary-color);max-width:40%;margin-left:auto}
      .baby-body select,.baby-body input[type=range] {min-height:44px;margin-left:auto;max-width:100%}
      .baby-body input[type=number],.baby-body input[name=classes] {width:6em;min-height:44px}
      .baby-body summary {cursor:pointer;min-height:44px;line-height:44px}
      .baby-menu {width:min(460px,100%);scroll-padding-bottom:132px}
      .baby-menu .doorbell-head {padding:8px 8px 8px 12px;border-bottom:1px solid var(--divider-color)}
      .baby-menu small {display:block;color:var(--secondary-text-color);font-size:var(--ca-fs-sm);font-weight:400}
      .baby-menu button {font:inherit;cursor:pointer;min-width:44px;min-height:44px}
      .baby-menu [data-close],.baby-menu [data-reset] {border:0;background:none;color:var(--secondary-text-color)}
      .baby-menu [data-close] {font-size:1.25rem}
      .baby-menu [data-watch] {display:flex;align-items:center;text-align:start;gap:8px;width:100%;
        border:0;border-bottom:1px solid var(--divider-color);background:none;color:var(--ca-primary-text)}
      .baby-body label:has([role=switch]) {cursor:pointer}
      .baby-body [role=switch] {appearance:none;flex:none;width:38px;height:22px;border-radius:var(--ca-r-full);
        margin:0 0 0 auto;cursor:pointer;background:var(--secondary-text-color)}
      .baby-body [role=switch]::before {content:"";display:block;width:16px;height:16px;margin:3px;
        border-radius:50%;background:var(--card-background-color)}
      .baby-body [role=switch]:checked {background:var(--primary-color)}
      .baby-body [role=switch]:checked::before {transform:translateX(16px)}
      .baby-menu p {text-wrap:balance}
      .baby-menu .stations,.baby-menu .sounds {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
      .baby-menu .stations label {padding:0 8px;border-radius:var(--ca-r-sm);background:var(--ca-surface-1);
        font-size:var(--ca-fs-sm)}
      .baby-menu .stations span {overflow-wrap:anywhere;min-width:0}
      .baby-menu fieldset {min-width:0;padding:0;margin:0;border:0}
      .baby-menu legend {padding:12px 0 8px;font-weight:500}
      .baby-menu .sounds {grid-template-columns:repeat(3,minmax(0,1fr))}
      .baby-menu [data-detect] {background:none;border:1px solid var(--divider-color);border-radius:var(--ca-r-full);
        color:inherit;font-size:var(--ca-fs-sm)}
      .baby-menu [aria-pressed=true] {border-color:var(--primary-color);font-weight:600;
        background:color-mix(in srgb,var(--primary-color) 14%,transparent)}
      .baby-menu [aria-pressed=true]::before {content:"✓ ";color:var(--ca-primary-text)}
      .baby-menu .fine {margin-top:12px;border-top:1px solid var(--divider-color)}
      .baby-menu .fine details > label,.baby-menu .fine > label {margin:8px 0}
      .baby-menu .fine :is(input[type=number],input[name=classes],input[type=text],input[type=search],select) {box-sizing:border-box;
        background:var(--ca-surface-1);color:inherit;border:1px solid var(--divider-color);
        border-radius:var(--ca-r-sm);padding:0 8px;font:inherit}
      .baby-menu [data-options] {border-bottom:1px solid var(--divider-color);padding-inline-start:8px}
      .baby-menu input[type=range] {max-width:40%}
      .baby-menu .night-options label {flex-wrap:wrap}
      .baby-menu .night-options select {min-width:44px}
      .baby-menu .night-options :is(input[type=text],input[type=search]) {min-height:44px;max-width:100%;flex:1 1 12em;min-width:44px}
      .baby-menu .night-options button {width:100%;border:1px solid var(--divider-color);
        border-radius:var(--ca-r-sm);color:inherit;background:var(--ca-surface-1);overflow-wrap:anywhere}
      .baby-menu :is([data-media-list],[data-picture-list]) {max-height:32dvh;overflow:auto}
      .baby-menu .night-options [data-upload] {margin-top:8px}
      .baby-menu .media-hints {margin:8px 0;padding-inline-start:20px;font-size:var(--ca-fs-sm);color:var(--secondary-text-color)}
      .baby-menu :is([data-media-list],[data-picture-list]) button {text-align:start;padding:6px 12px}
      .baby-menu :is([data-selection],[data-media-status],[data-picture-selection],[data-picture-status]) {overflow-wrap:anywhere}
      .ca-baby .sender-actions .ca-camera-tiles {grid-auto-flow:row;grid-template-columns:repeat(auto-fit,minmax(min(126px,100%),1fr))}
      .baby-menu footer {position:sticky;bottom:0;padding:8px 0 12px;border-top:1px solid var(--divider-color);
        background:var(--card-background-color)}
      .baby-menu footer button {width:100%;margin:8px 0 0;background:var(--ca-primary-fill);font-weight:600}
      .baby-body label:has([data-picture],[data-awake],[data-toggle]),.baby-body [data-push] {font-size:var(--ca-fs-sm)}
      .baby-body [data-picture],.baby-body [data-awake],.baby-body [data-toggle] {order:1}
      .baby-body [data-push] select {min-width:44px;max-width:50%}
      .baby-body .doorbell-btn,.baby-body .ring-reply {margin:4px 0;max-width:100%}
      [data-confirmations] {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:8px}
      [data-confirmations] fieldset {min-width:0;margin:0;border:1px solid var(--divider-color);border-radius:var(--ca-r-sm)}
      .ca-camera-actions {padding:8px}
      .ca-camera-tiles label {display:flex;align-items:center;flex-direction:column;cursor:pointer;text-align:center;
        font-size:var(--ca-fs-sm);gap:4px}
      .ca-camera-actions .ca-camera-tiles label button {
        width:48px;min-height:48px;border-radius:50%;--mdc-icon-size:24px}
      .ca-baby [data-outage] {border:3px solid var(--error-color);margin:8px;padding:12px;font-weight:bold}
      .baby-power {display:flex;align-items:center;gap:8px;margin:8px 12px;padding:8px 12px;
        border:1px solid var(--warning-color,#b67716);border-radius:var(--ca-r-sm)}
      .baby-power ha-icon {flex:none;color:var(--warning-color,#b67716)}
      .baby-power small {display:block;color:var(--secondary-text-color);font-size:var(--ca-fs-sm)}
      .ca-baby [data-ack] {min-height:44px;margin-top:8px}
      .ca-baby [hidden],.ca-camera-tiles label:has(button[hidden]),
      .doorbell-media:has([data-preview][hidden]),.dark .doorbell-media {display:none}
      .baby-remote {border-block:1px solid var(--divider-color);padding:10px 12px 12px;margin-bottom:8px}
      .baby-remote button {font:inherit;color:inherit;background:none;border:0;min-width:44px;min-height:44px;
        padding:0;border-radius:var(--ca-r-full);cursor:pointer}
      .baby-remote button:disabled {opacity:.5;cursor:default}
      .baby-remote [data-play] {background:var(--ca-primary-fill);color:var(--ca-on-accent)}
      .baby-remote .bar {display:grid;grid-template-columns:44px minmax(0,1fr) auto auto;align-items:center;gap:8px}
      .baby-remote [data-title] {font-weight:500;line-height:1.25;overflow:hidden;overflow-wrap:anywhere;
        display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
      .baby-remote small,.baby-remote p {display:block;margin:0;color:var(--secondary-text-color);font-size:var(--ca-fs-sm)}
      .baby-remote [data-error]:not(:empty) {color:var(--error-color);margin-top:6px}
      .baby-remote [data-details] {border-top:1px solid var(--divider-color);margin-top:8px;padding-top:4px}
      .baby-remote .vol {display:grid;grid-template-columns:24px minmax(0,1fr) 3.4em;align-items:center;gap:8px}
      .baby-remote input {width:100%;min-height:44px;margin:0;accent-color:var(--primary-color)}
      .baby-remote output {text-align:end;font-size:var(--ca-fs-sm);font-variant-numeric:tabular-nums}
      .baby-remote .limits {display:flex;justify-content:space-between;margin:-8px 3.9em 8px 32px}
      .baby-remote .chips {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:4px 0 10px}
      .baby-remote .chips button {border:1px solid var(--divider-color);font-size:var(--ca-fs-sm)}
      .baby-remote [aria-pressed=true] {border-color:var(--primary-color);font-weight:600;
        background:color-mix(in srgb,var(--primary-color) 14%,transparent)}
      .baby-remote [data-sources] {margin-top:4px;border:1px solid var(--divider-color);border-radius:var(--ca-r-sm);
        max-height:286px;overflow-y:auto}
      .baby-remote [data-sources] button {display:block;width:100%;padding:0 12px;border-radius:0;text-align:start}
      .baby-remote .motif:not([hidden]) {display:grid;gap:4px;margin-top:10px}
      .baby-remote select {min-height:44px;width:100%;box-sizing:border-box;font:inherit;color:inherit;background:none;
        border:1px solid var(--divider-color);border-radius:var(--ca-r-sm);padding:6px 8px}
      .baby-remote [data-sources] button + button {border-top:1px solid var(--divider-color)}
      .baby-room .climate {display:flex;flex-wrap:wrap;gap:4px 20px;font-size:1.15em;font-weight:600;font-variant-numeric:tabular-nums}
      .baby-room .climate > span {display:flex;align-items:center;gap:6px}
      .baby-room .climate ha-icon {color:var(--secondary-text-color)}
      .baby-room [data-issue]:not(:empty) {color:var(--error-color);font-weight:600;margin-bottom:8px}
      .baby-room [data-lamp-error]:not(:empty) {color:var(--error-color)}
      .baby-room .climate:has(> span:not([hidden])) + [data-lamp] {margin-top:10px}
      .baby-room .chips {margin:8px 0 0}
      .baby-room [data-lamp-switch] {border:1px solid var(--divider-color)}
      .baby-room .ca-lamp-bar {display:block;height:4px;max-width:160px;margin-top:6px;border-radius:2px;overflow:hidden;background:var(--divider-color)}
      .baby-room .ca-lamp-bar[hidden] {display:none}
      .baby-room .ca-lamp-bar b {display:block;height:100%;border-radius:2px;background:var(--primary-color);transform-origin:0 50%;transition:transform 10s linear}
      @media (prefers-reduced-motion:reduce) {.baby-room .ca-lamp-bar b {transition:none}}
      .baby-sender {width:min(520px,100%)}
      .baby-sender .doorbell-head {padding:14px 16px}
      .baby-sender small {display:block;color:var(--secondary-text-color);font-size:var(--ca-fs-sm);font-weight:400;overflow-wrap:anywhere}
      .baby-badge {display:grid;place-items:center;flex:none;width:44px;height:44px;border-radius:50%;
        background:color-mix(in srgb,var(--primary-color) 16%,transparent)}
      .baby-pill {flex:none;display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:var(--ca-r-full);
        font-size:var(--ca-fs-sm);font-weight:600;background:var(--ca-surface-1)}
      .baby-pill::before {content:"";width:8px;height:8px;border-radius:50%;background:var(--secondary-text-color)}
      .baby-pill[data-pill=on] {background:color-mix(in srgb,var(--ca-green) 18%,transparent)}
      .baby-pill[data-pill=on]::before {background:var(--ca-green)}
      .baby-pill[data-pill=paused] {background:color-mix(in srgb,var(--ca-amber) 18%,transparent)}
      .baby-pill[data-pill=paused]::before {background:var(--ca-amber)}
      .baby-sender .doorbell-media,.baby-sender .doorbell-media:has([data-preview][hidden]) {display:block;
        margin:0 auto;aspect-ratio:var(--ratio,4/3);max-height:none;border-radius:var(--ca-r-md);
        width:min(100% - 24px,var(--tall,36dvh)*var(--ratio,1.3333))}
      @media (max-height:620px) { .baby-sender .doorbell-media {--tall:32dvh} }
      .baby-sender .doorbell-media:has([data-preview][hidden]) {aspect-ratio:auto;height:148px;width:calc(100% - 24px);
        background:linear-gradient(160deg,#1b2145,#0b0e20)}
      .baby-sender.dark .doorbell-media {display:none}
      .baby-off {position:absolute;inset:0 0 48px;display:grid;place-content:center;justify-items:center;gap:6px;
        color:#c9d0f0;font-size:var(--ca-fs-sm);--mdc-icon-size:36px}
      .doorbell-media:has([data-preview]:not([hidden])) .baby-off {display:none}
      .baby-media-tools {position:absolute;z-index:3;left:10px;right:10px;bottom:10px;display:flex;
        justify-content:flex-end;align-items:center;gap:8px}
      .baby-media-tools :is(button,select) {font:inherit;font-size:var(--ca-fs-sm);height:44px;color:#fff;border:0;
        background:rgba(15,18,32,.72);border-radius:var(--ca-r-full);cursor:pointer}
      .baby-media-tools button {display:grid;place-items:center;flex:none;width:44px;padding:0;--mdc-icon-size:22px}
      .baby-media-tools select {field-sizing:content;min-width:0;max-width:min(170px,100% - 52px);padding:0 14px;text-overflow:ellipsis}
      .baby-media-tools option {color:#fff;background:#1b1e2e}
      .baby-zoom {top:10px;bottom:auto;pointer-events:none}
      .baby-zoom button {pointer-events:auto}
      .baby-media-tools [data-zoom=reset] {width:auto;min-width:44px;padding:0 12px;font-variant-numeric:tabular-nums}
      .baby-zoom [aria-disabled=true] {opacity:.5}
      .doorbell-media:not([data-phase=live]) .baby-zoom {display:none}
      .doorbell-media:has(.baby-zoom) {touch-action:pan-y;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
      .doorbell-media[data-zoomed] {touch-action:none;cursor:grab}
      .doorbell-media:has(.baby-zoom):focus-visible,.baby-zoom button:focus-visible {outline:3px solid var(--primary-color);outline-offset:-3px}
      .baby-sender :is(button,select,summary):focus-visible {outline:2px solid var(--primary-color);outline-offset:2px}
      .baby-sender .baby-body {padding:0 16px}
      .baby-sender .baby-body p:empty {display:none}
      .baby-sender [data-state=ok] {position:absolute;width:1px;height:1px;margin:0;overflow:hidden;clip-path:inset(50%)}
      .baby-hearing {display:flex;align-items:center;gap:12px;margin:12px 0 4px;--mdc-icon-size:20px}
      .baby-hearing ha-icon {flex:none;color:var(--secondary-text-color)}
      .baby-hearing progress {appearance:none;flex:1;min-width:0;height:8px;border:0;border-radius:var(--ca-r-full);
        overflow:hidden;background:var(--ca-surface-1);color:var(--ca-green)}
      .baby-hearing progress::-webkit-progress-bar {background:var(--ca-surface-1)}
      .baby-hearing progress::-webkit-progress-value {background:var(--ca-green);border-radius:var(--ca-r-full);transition:width .3s ease-out}
      .baby-hearing progress::-moz-progress-bar {background:var(--ca-green);border-radius:var(--ca-r-full)}
      .baby-talk .doorbell-btn {width:100%;min-height:64px;display:flex;align-items:center;justify-content:center;gap:10px;
        touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
      .baby-talk .doorbell-btn > * {pointer-events:none}
      .baby-talk [data-state=on] {background:var(--ca-primary-fill);color:var(--ca-on-accent);border-color:transparent}
      .baby-chips {display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:8px 0;font-size:var(--ca-fs-sm)}
      .baby-chips span {padding:4px 12px;border-radius:var(--ca-r-full);
        background:color-mix(in srgb,var(--primary-color) 14%,transparent)}
      .baby-devices {display:grid;gap:8px}
      .baby-devices:not(:empty) {margin:12px 0}
      .baby-devices strong {font-weight:500;font-size:var(--ca-fs-sm);color:var(--secondary-text-color)}
      .baby-device {display:flex;align-items:center;gap:12px;padding:6px 6px 6px 10px;border-radius:var(--ca-r-md);
        border:1px solid var(--ca-border);background:var(--ca-surface-1)}
      .baby-device .baby-badge {width:36px;height:36px;--mdc-icon-size:20px}
      .baby-device > div {flex:1;min-width:0;overflow-wrap:anywhere}
      .baby-device button {display:grid;place-items:center;flex:none;width:44px;height:44px;padding:0;border:0;
        border-radius:50%;background:none;color:var(--secondary-text-color);cursor:pointer;--mdc-icon-size:20px}
      .baby-sender details {margin-top:4px;color:var(--secondary-text-color);font-size:var(--ca-fs-sm);overflow-wrap:anywhere}
      [data-engine]::before {content:"";display:inline-block;width:8px;height:8px;margin-inline-end:8px;border-radius:50%;
        background:var(--ca-amber)}
      [data-engine=on]::before {background:var(--ca-green)}
      [data-engine=off]::before {background:var(--ca-red)}
      .baby-sender .ca-camera-actions {padding:8px 12px 14px}
      .baby-sender .ca-camera-actions .ca-camera-tiles label button {width:56px;min-height:56px}
      .baby-sender .ca-camera-actions .ca-camera-tiles button.baby-stop {background:var(--ca-red);color:var(--ca-on-accent);border-color:transparent}
      .ca-baby.baby-sender .sender-actions .ca-camera-tiles {
        grid-template-columns:repeat(auto-fit,minmax(66px,1fr));gap:8px 4px}
      .dark {background:black;color:#ddd;--card-background-color:#292929;
        --primary-text-color:#ddd;--ca-primary-text:#ddd;color-scheme:dark}
      .dark::backdrop {background:black}
      .dark button {background:#292929;color:#ddd}
    </style>
    ${menu ? `<div class="doorbell-head">
      <ha-icon icon="mdi:baby-face-outline" aria-hidden="true"></ha-icon>
      <span class="doorbell-title">${name}<small>${caT('experimentell')}</small></span>
      <button type="button" data-close aria-label="${caT('Schließen')}">✕</button>
    </div>` : sender ? `<div class="doorbell-head">
      <span class="baby-badge"><ha-icon icon="mdi:baby-face-outline" aria-hidden="true"></ha-icon></span>
      <span class="doorbell-title">${caT('Babyphone')}<small>${title ? caEscape(title) + ' · ' : ''}${caT('experimentell')}</small></span>
      <span class="baby-pill" data-pill aria-hidden="true">${caT('Startet …')}</span>
    </div>` : caDoorbellHeadHtml('mdi:baby-face-outline', title || name)}
    ${html}
    ${menu || sender ? '' : `<div class="doorbell-actions">
      <button type="button" class="doorbell-btn close" data-close>
        <ha-icon icon="${stop ? 'mdi:stop' : 'mdi:close'}" aria-hidden="true"></ha-icon>
        ${stop ? caT('Stoppen') : caT('Schließen')}
      </button>
    </div>`}`;
    root.appendChild(d);
    document.body.appendChild(host);
    d.querySelector('[data-close]').onclick = () => d.close();
    d.onclose = () => { host.remove(); onClose(); };
    d.showModal();
    d.focus();
    return d;
  }

  error() {
    this.panel(`<p class="baby-body" role="alert">${caT('Babyphone nicht verfügbar. Verbindung und Browserfreigaben prüfen.')}</p>`);
  }
}

