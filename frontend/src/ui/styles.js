// Safe storage utilities
// ---- Shared UI: design tokens, toasts and dialogs (v2.10.0) ----------------
// Replaces alert/confirm/prompt: those block the whole page, look different
// on every device and are suppressed in some kiosk browsers / the Companion app.
export const CA_TOKENS_CSS = `
  --ca-r-sm: 8px;
  accent-color: var(--primary-color, #3b82f6);
  --ca-r-md: 12px;
  --ca-r-lg: 18px;
  --ca-r-full: 999px;
  --ca-fs-xs: 0.75rem;
  --ca-fs-sm: 0.85rem;
  --ca-fs-md: 1rem;
  --ca-fs-lg: 1.2rem;
  --ca-green: var(--success-color, #10b981);
  --ca-red: var(--error-color, #ef4444);
  --ca-amber: var(--warning-color, #f59e0b);
  --ca-amber-text: color-mix(in srgb, var(--ca-amber) 55%, var(--primary-text-color, #888));
  --ca-on-accent: var(--text-primary-color, #ffffff);
  --ca-surface-1: rgba(127, 127, 127, 0.08);
  --ca-surface-2: rgba(127, 127, 127, 0.14);
  --ca-surface-3: rgba(127, 127, 127, 0.22);
  --ca-border: rgba(127, 127, 127, 0.24);
  --ca-focus: 0 0 0 2px var(--ca-bg, #000), 0 0 0 4px var(--ca-primary, #3b82f6);
  /* Accent and status colours as text or filled buttons, readable on light
     and dark themes (WCAG AA, D10) */
  --ca-primary-text: color-mix(in srgb, var(--primary-color, #3b82f6) 60%, var(--primary-text-color, #888));
  --ca-primary-fill: color-mix(in srgb, var(--primary-color, #3b82f6) 70%, #000);
`;
// Surfaces follow the theme's text colour, so they work on light and dark themes
export const CA_TOKENS_MIX_CSS = `
  @supports (color: color-mix(in srgb, red 50%, blue)) {
    :host {
      --ca-surface-1: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 6%, transparent);
      --ca-surface-2: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 11%, transparent);
      --ca-surface-3: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 18%, transparent);
      --ca-border: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 16%, transparent);
    }
  }
`;
// Landline: dial pad and the call overlay (v2.32.0)
export const CA_PHONE_CSS = `
  .ph-dial { display: flex; flex-direction: column; align-items: center; gap: 12px; margin: 12px 0 16px; }
  .ph-input-row { display: flex; gap: 6px; width: min(320px, 100%); align-items: center; }
  .ph-line-row { position: relative; box-sizing: border-box; width: min(320px, 100%);
    border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); background: var(--ca-surface-1); }
  .ph-line-row:focus-within { border-color: var(--primary-color); box-shadow: var(--ca-focus); }
  .ph-line-summary { display: flex; align-items: center; gap: 10px; min-height: 46px; padding: 0 12px; cursor: pointer; list-style: none; }
  .ph-line-summary::-webkit-details-marker { display: none; }
  .ph-line-summary:focus-visible { outline: none; }
  .ph-line-lbl { display: inline-flex; align-items: center; gap: 6px; color: var(--secondary-text-color); font-size: 0.82rem; font-weight: 600; white-space: nowrap; }
  .ph-line-lbl ha-icon { color: var(--ca-primary-text, var(--primary-color)); }
  .ph-line-current { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--primary-text-color); font-size: 0.9rem; }
  .ph-line-chevron { color: var(--secondary-text-color); transition: transform 0.15s ease; }
  .ph-line-row[open] .ph-line-chevron { transform: rotate(180deg); }
  .ph-line-menu { position: absolute; z-index: 10; top: calc(100% + 6px); left: 0; right: 0; box-sizing: border-box;
    padding: 6px; border: 1px solid var(--ca-border); border-radius: var(--ca-r-md);
    background: var(--card-background-color, var(--ha-card-background, #1c1c1c)); box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25); }
  .ph-line-option { width: 100%; min-height: 48px; padding: 6px 10px; justify-content: flex-start; gap: 10px;
    border-radius: var(--ca-r-sm); background: transparent; color: var(--primary-text-color); text-align: left; }
  .ph-line-option:hover, .ph-line-option:focus-visible { background: var(--ca-surface-2); }
  .ph-line-option[aria-checked="true"] { background: var(--ca-surface-2); color: var(--ca-primary-text, var(--ca-primary)); }
  .ph-line-option-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; overflow: hidden; }
  .ph-line-option-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ph-line-option-status { color: var(--secondary-text-color); font-size: 0.72rem; font-weight: 500; }
  .ph-line-option-check { visibility: hidden; }
  .ph-line-option[aria-checked="true"] .ph-line-option-check { visibility: visible; }
  .ph-input { box-sizing: border-box; flex: 1; min-width: 0; min-height: 48px; font-size: 1.25rem; text-align: center; letter-spacing: 0.03em; padding: 8px 10px;
    border-radius: var(--ca-r-md); border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--primary-text-color); }
  .ph-input::placeholder { color: var(--secondary-text-color); opacity: 0.8; font-size: 1rem; letter-spacing: 0; }
  .ph-input:focus-visible { outline: none; border-color: var(--primary-color); box-shadow: var(--ca-focus); }
  .ph-keys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; width: min(280px, 100%); }
  .ph-keys.small { width: min(220px, 100%); gap: 6px; margin: 4px auto 0; }
  .ph-key { min-height: 52px; border-radius: var(--ca-r-full); border: 1px solid var(--ca-border); background: var(--ca-surface-1);
    color: var(--primary-text-color); font-size: 1.35rem; font-weight: 500; cursor: pointer; display: flex; flex-direction: column;
    align-items: center; justify-content: center; line-height: 1.1; }
  .ph-keys.small .ph-key { min-height: 44px; font-size: 1.1rem; }
  .ph-key small { font-size: 0.6rem; letter-spacing: 0.12em; color: var(--secondary-text-color); min-height: 0.7rem; }
  .ph-key:hover { background: var(--ca-surface-2); }
  .ph-key:active { background: var(--ca-surface-3); }
  .ph-dial-actions { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; justify-content: center; }
  .ph-suggest { width: min(320px, 100%); display: flex; flex-direction: column; gap: 4px; }
  .ph-suggest:empty { display: none; }
  .ph-sug { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 6px 4px 12px; border-radius: var(--ca-r-md);
    border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--primary-text-color); cursor: pointer; text-align: left; font: inherit; }
  .ph-sug:hover { background: var(--ca-surface-2); }
  .ph-sug-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .ph-sug-name { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ph-sug-num { font-size: 0.8rem; color: var(--secondary-text-color); }
  .ph-input-name { min-height: 1.2em; font-size: 0.9rem; color: var(--secondary-text-color); }
  .ph-call-btn { display: inline-flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 26px; border: none;
    border-radius: var(--ca-r-full); background: var(--ca-green); color: var(--ca-on-accent); font-size: 1rem; font-weight: 600; cursor: pointer; }
  .ph-call-btn:disabled, .ph-dial .chip-btn:disabled { opacity: 0.45; cursor: default; }
  #caPhoneLayer { display: none; }
  #caPhoneLayer.open { display: flex; position: fixed; inset: 0; z-index: 1000; align-items: center; justify-content: center;
    background: rgba(0, 0, 0, 0.55); padding: 16px; }
  #caPhoneLayer audio { display: none; }
  .ph-card { width: min(340px, 100%); background: var(--card-background-color, var(--ha-card-background, #1c1c1c));
    color: var(--primary-text-color); border-radius: var(--ca-r-lg); padding: 24px 18px 20px; text-align: center;
    box-shadow: 0 12px 40px rgba(0, 0, 0, 0.4); }
  .ph-icon { width: 64px; height: 64px; margin: 0 auto 10px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    background: var(--ca-surface-2); color: var(--ca-primary-text, var(--primary-color)); --mdc-icon-size: 32px; }
  .ph-icon.ring { width: auto; height: auto; background: transparent; color: var(--ca-primary-text); --mdc-icon-size: 24px; }
  .ph-box:has(.ph-icon.ring) { width: min(340px, 100%); min-width: 0; }
  .ph-name { font-size: 1.3rem; font-weight: 600; word-break: break-word; }
  .ph-sub { color: var(--secondary-text-color); font-size: 0.9rem; margin-top: 2px; }
  .ph-state { color: var(--secondary-text-color); margin: 8px 0 14px; font-variant-numeric: tabular-nums; min-height: 1.2em; }
  .ph-actions { display: flex; gap: 14px; justify-content: center; flex-wrap: wrap; margin-top: 12px; }
  .ph-btn { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 64px; min-height: 64px; padding: 10px 8px;
    border-radius: var(--ca-r-md); border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--primary-text-color);
    cursor: pointer; font-size: 0.75rem; }
  .ph-btn.on { background: var(--ca-surface-3); }
  .ph-btn.accept { background: var(--ca-green); border-color: transparent; color: var(--ca-on-accent); }
  .ph-btn.hangup { background: var(--ca-red); border-color: transparent; color: var(--ca-on-accent); }
  .ph-hold-badge { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: var(--ca-r-full);
    background: var(--ca-amber, #f59e0b); color: #111; font-size: 0.78rem; font-weight: 700; margin-bottom: 6px; }
  .ph-transfer-box { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; text-align: left;
    max-height: 180px; overflow-y: auto; padding: 8px; border-radius: var(--ca-r-md);
    background: var(--ca-surface-1); border: 1px solid var(--ca-border); }
  .ph-transfer-title { font-size: 0.8rem; font-weight: 600; color: var(--secondary-text-color); padding: 0 4px; }
  .ph-transfer-item { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 6px 10px;
    border-radius: var(--ca-r-sm); border: 1px solid var(--ca-border); background: var(--ca-surface-2);
    color: var(--primary-text-color); cursor: pointer; font: inherit; width: 100%; text-align: left; }
  .ph-transfer-item:hover { border-color: var(--primary-color); }
  .ph-transfer-empty { font-size: 0.82rem; color: var(--secondary-text-color); padding: 6px 4px; }
  .ph-key:focus-visible, .ph-btn:focus-visible, .ph-call-btn:focus-visible { outline: none; box-shadow: var(--ca-focus); }
`;
export const CA_UI_CSS = `
  .ca-toasts { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%);
    display: flex; flex-direction: column; gap: 8px; z-index: 10060; pointer-events: none;
    width: min(92vw, 420px); }
  .ca-toast { pointer-events: auto; display: flex; align-items: center; gap: 10px;
    padding: 12px 14px; border-radius: var(--ca-r-md); font-size: var(--ca-fs-sm);
    background: var(--ca-toast-bg, #323232); color: #fff; box-shadow: 0 6px 24px rgba(0,0,0,.35);
    animation: ca-toast-in .18s ease-out; line-height: 1.35; white-space: pre-line; }
  .ca-toast.error { --ca-toast-bg: #b3261e; }
  .ca-toast.success { --ca-toast-bg: #1b7a4b; }
  ha-icon.ca-i { --mdc-icon-size: 1.15em; vertical-align: -0.18em; }
  .ca-toast ha-icon { --mdc-icon-size: 20px; flex: none; }
  .ca-toast span { flex: 1; }
  .ca-toast button { background: none; color: inherit; padding: 4px; min-width: 32px; min-height: 32px;
    border-radius: var(--ca-r-full); justify-content: center; opacity: .8; }
  @keyframes ca-toast-in { from { opacity: 0; transform: translateY(8px); } }
  /* Über dem Klingel-Pop-up (10002), sonst liegt „Tür öffnen?“ unsichtbar darunter. */
  .ca-dialog-backdrop { position: fixed; inset: 0; z-index: 10050; display: flex; align-items: center;
    justify-content: center; background: rgba(0,0,0,.5); padding: 16px; }
  .ca-dialog { width: min(100%, 380px); background: var(--ca-bg, var(--card-background-color, #1c1c1c));
    color: var(--ca-text, var(--primary-text-color, #fff)); border-radius: var(--ca-r-lg);
    padding: 20px; box-shadow: 0 12px 40px rgba(0,0,0,.45); display: flex; flex-direction: column; gap: 14px; }
  .ca-dialog h3 { margin: 0; font-size: var(--ca-fs-md); font-weight: 700; }
  .ca-dialog p { margin: 0; font-size: var(--ca-fs-sm); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-dialog input, .ca-dialog select, .ca-dialog textarea { width: 100%; box-sizing: border-box; padding: 10px 12px;
    border-radius: var(--ca-r-sm); border: 1px solid var(--ca-border); background: var(--ca-surface-1);
    color: inherit; font-size: var(--ca-fs-md); font-family: inherit; }
  .ca-dialog input:focus, .ca-dialog select:focus, .ca-dialog textarea:focus { outline: none; box-shadow: var(--ca-focus); }
  .ca-dialog textarea { resize: vertical; }
  .ca-dialog:has([data-copy]) { max-height: 85vh; overflow: auto; box-sizing: border-box; width: min(100%, 560px); }
  .ca-dialog:has([data-copy]) textarea { min-height: 120px; }
  .ca-toast button.ca-report, #btnErrorReport { min-height: 44px; min-width: 44px; }
  .ca-dialog[data-multiline] .ca-dialog-actions button { min-height: 44px; }
  .ca-choice-dialog { max-height: 90dvh; overflow: auto; }
  .ca-dialog.ca-choice-dialog input, .ca-dialog.ca-choice-dialog button { min-height: 44px; }
  .ca-choice-list { display: grid; gap: 4px; max-height: 42dvh; overflow: auto; }
  .ca-choice-list button { display: grid; gap: 2px; padding: 8px 12px; text-align: start;
    background: transparent; color: var(--primary-text-color); border: 1px solid var(--ca-border);
    border-radius: var(--ca-r-sm); overflow-wrap: anywhere; cursor: pointer; font: inherit; }
  .ca-choice-list button[aria-pressed="true"] { border-color: var(--primary-color);
    background: color-mix(in srgb, var(--primary-color) 14%, transparent); }
  .ca-choice-list button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .ca-choice-list small { color: var(--secondary-text-color); }
  .ca-choice-dialog button:disabled { opacity: .5; cursor: default; }
  .ca-dialog:has(.ca-dialog-pre) { width: min(100%, 560px); }
  .ca-dialog:has(.ca-upload-meter) { max-height: 90dvh; overflow: auto; overflow-wrap: anywhere; }
  .ca-dialog:has(.ca-upload-meter) .ca-dialog-actions button { min-height: 44px; }
  .ca-dialog:has(.ca-dialog-img) { width: min(100%, 720px); }
  .ca-dialog-img { display: block; max-width: 100%; max-height: 70vh; margin: 0 auto; border-radius: 8px; object-fit: contain; }
  .ca-dialog-pre { margin: 0; max-height: 50vh; overflow: auto; white-space: pre-wrap; word-break: break-word;
    font-size: var(--ca-fs-sm); line-height: 1.45; font-family: inherit; padding: 12px; border-radius: var(--ca-r-sm);
    background: var(--ca-surface-1); border: 1px solid var(--ca-border); }
  .ca-dialog .ca-dialog-actions { display: flex; justify-content: flex-end; gap: 8px; }
  .ca-dialog .ca-dialog-actions button { min-height: 40px; padding: 0 16px; border-radius: var(--ca-r-full);
    font-weight: 600; font-size: var(--ca-fs-sm); }
  /* Incoming calls share these styles across the card and dock shadow roots. */
  .ring-panel, .doorbell-panel, .dock-pip:has(.dock-dot.ring), .ph-card:has(.ph-icon.ring),
  .ca-dialog:has(.ca-ring-dialog-actions) {
    box-sizing: border-box;
    background: var(--ha-card-background, var(--card-background-color));
    color: var(--primary-text-color);
    border: 1px solid var(--divider-color);
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, 0 2px 6px #0003);
    overflow: auto;
    overflow-wrap: anywhere;
    max-height: calc(100dvh - 36px);
  }
  .ring-act, .doorbell-btn, .dock-pip:has(.dock-dot.ring) .dock-btn, .ph-card:has(.ph-icon.ring) .ph-btn,
  .call-modal[role="alertdialog"] .consent-buttons button, .ca-dialog .ca-ring-dialog-actions button {
    display: inline-flex; flex-direction: row; align-items: center; justify-content: center;
    min-width: 44px; min-height: 44px; gap: 6px; padding: 6px 12px;
    border: 0; border-radius: var(--ca-r-sm); cursor: pointer;
    font: inherit; font-size: var(--ca-fs-sm); font-weight: 500; --mdc-icon-size: 20px;
    background: color-mix(in srgb, var(--ca-ring-action, var(--success-color, var(--primary-color))) 75%, black);
    color: var(--ca-on-accent);
  }
  .ring-act.hangup, .dock-pip:has(.dock-dot.ring) .dock-btn.hangup,
  .ph-card:has(.ph-icon.ring) .ph-btn.hangup, .call-modal[role="alertdialog"] .btn-danger,
  .ca-dialog .ca-ring-dialog-actions .ca-btn-text {
    --ca-ring-action: var(--error-color);
  }
  .doorbell-btn.close, .ca-ring-notify, .ring-reply, .call-modal[role="alertdialog"] .chip-btn {
    min-height: 44px; min-width: 44px; padding: 6px 10px;
    border: 1px solid var(--divider-color); border-radius: var(--ca-r-sm); cursor: pointer;
    background: transparent; color: var(--primary-text-color);
    font: inherit; font-size: var(--ca-fs-sm); overflow-wrap: anywhere;
  }
  .ca-ring-notify { min-height: 48px; margin: 0 12px 12px; max-width: calc(100% - 24px); }
  .ca-dialog .ca-ring-dialog-actions button { min-height: 48px; }
  .ph-card .ca-ring-notify { margin-top: 12px; }
  .ring-panel button:focus-visible, .doorbell-panel button:focus-visible,
  .dock-pip:has(.dock-dot.ring) button:focus-visible, .ca-ring-notify:focus-visible {
    outline: 2px solid var(--primary-color); outline-offset: 2px;
  }
  .ca-dialog .ca-dialog-actions a.ca-btn-text { display: inline-flex; align-items: center; padding: 0 12px; }
  .ca-dialog .ca-dialog-actions a.ca-btn-text, .ca-dialog .ca-dialog-actions a + button { min-height: 44px; }
  .ca-dialog .ca-btn-text { background: none; color: var(--ca-primary-text, var(--ca-primary)); }
  .ca-dialog .ca-btn-filled { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); }
  .ca-dialog .ca-btn-filled.danger { background: color-mix(in srgb, var(--ca-amber) 60%, black); }
  .ca-dialog.ca-tx-dialog { width: min(100%, 640px); max-height: 92vh; overflow: auto; }
  .ca-tx-dialog .ca-tx-text { max-height: 38vh; }
  .ca-tx-tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ca-dialog .ca-tx-tools select { flex: 1 1 150px; width: auto; min-height: 40px; }
  .ca-tx-tools button, .ca-dialog .ca-dialog-actions button[hidden] { min-height: 40px; padding: 0 14px;
    border-radius: var(--ca-r-full); font-weight: 600; font-size: var(--ca-fs-sm);
    display: inline-flex; align-items: center; gap: 6px; }
  .ca-dialog [hidden] { display: none !important; }
  .ca-dialog:has([data-act="camera"]) .ca-dialog-actions button { min-height: 44px; }
  .ca-dialog .ca-dialog-actions { flex-wrap: wrap; align-items: center; }
  .ca-dialog .ca-tx-foot { justify-content: space-between; border-top: 1px solid var(--ca-border); padding-top: 12px; }
  .ca-tx-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  button:is(.modal-close, .ca-tx-x, .emoji-close, .starred-copy-close, [data-g="vclose"], [data-cam="cancel"]) {
    box-sizing: border-box; width: 44px; height: 44px; min-width: 44px; min-height: 44px;
    aspect-ratio: 1; flex: none; padding: 0; border-radius: 50%; display: inline-flex;
    align-items: center; justify-content: center; outline: none; box-shadow: none;
  }
  button:is(.modal-close, .ca-tx-x, .emoji-close, .starred-copy-close, [data-g="vclose"], [data-cam="cancel"]):focus-visible {
    box-shadow: var(--ca-focus);
  }
  .ca-dialog .ca-tx-x { background: none; color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-tx-dl-group { display: inline-flex; gap: 8px; margin-left: auto; align-items: center; }
  .ca-dialog .ca-tx-dl-group select.ca-tx-format { width: auto; min-height: 40px; padding: 0 10px; }
  .ca-tx-label { font-size: 0.7rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--ca-subtext, var(--secondary-text-color)); margin-bottom: -4px; }
  .ca-tx-tools button:disabled { opacity: 0.6; cursor: wait; }
  .ca-dialog .ca-tx-keywords { min-height: 64px; font-size: 16px; }
  .ca-dialog .ca-tx-hint { margin: 0; font-size: var(--ca-fs-sm); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-tx-result { display: flex; flex-direction: column; gap: 6px; }
  .ca-tx-result .ca-dialog-pre { max-height: 32vh; }
  .ca-txt-people { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ca-txt-person { display: flex; align-items: center; gap: 4px; flex: 1 1 140px; min-width: 0;
    border: 1px solid var(--ca-border); border-radius: var(--ca-r-full); padding: 2px 10px 2px 2px; }
  .ca-txt-person.active { border-color: var(--who); box-shadow: 0 0 0 1px var(--who) inset; }
  .ca-dialog .ca-txt-person input { border: 0; background: none; padding: 6px 4px; min-width: 0; flex: 1; box-shadow: none; }
  .ca-txt-person button, .ca-txt-add { width: 40px; height: 40px; flex: none; border: 0; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
    background: var(--ca-surface-2, rgba(127,127,127,.15)); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-txt-person.active button { background: var(--who); color: var(--ca-on-accent, #fff); }
  .ca-txt-lines { min-height: 120px; max-height: 38vh; overflow: auto; display: flex; flex-direction: column; gap: 6px;
    padding: 10px; border: 1px solid var(--ca-border); border-radius: 12px; font-size: var(--ca-fs-sm); }
  .ca-txt-line { position: relative; padding: 6px 34px 6px 10px; border-left: 3px solid var(--who); border-radius: 6px;
    background: var(--ca-surface-2, rgba(127,127,127,.08)); word-break: break-word; }
  .ca-txt-line b { color: var(--who); }
  .ca-txt-line.live { opacity: .7; font-style: italic; }
  .ca-txt-line button { position: absolute; top: 2px; right: 2px; width: 30px; height: 30px; border: 0; background: none;
    color: var(--ca-subtext, var(--secondary-text-color)); cursor: pointer; --mdc-icon-size: 16px; }
  .ca-txt-empty { color: var(--ca-subtext, var(--secondary-text-color)); text-align: center; margin: auto; }
  .ca-txt-status { font-size: var(--ca-fs-xs, .8rem); color: var(--ca-subtext, var(--secondary-text-color)); min-height: 1em; }
  .ca-dialog .ca-tx-tools .ca-txt-input { flex: 1 1 180px; width: auto; min-height: 40px; }
  .ca-dialog .ca-tx-tools .ca-btn-filled { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); border: 0; cursor: pointer; }
  .ca-dialog .ca-tx-tools .ca-btn-filled.rec { background: color-mix(in srgb, var(--ca-green) 65%, black); }
  .ca-bs-body { display: flex; flex-direction: column; gap: 12px; max-height: 62vh; overflow: auto; }
  .ca-dialog.ca-bs .ca-dialog-actions button { min-height: 44px; }
  .ca-bs-wait { display: flex; align-items: center; gap: 8px; }
  .ca-tx-incomplete { margin: 0; font-size: var(--ca-fs-sm); white-space: pre-line; }
  .ca-bs-note { margin: 0; font-size: var(--ca-fs-sm); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-bs-group { display: flex; flex-direction: column; gap: 6px; }
  .ca-bs-head { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: var(--ca-fs-sm); cursor: pointer; }
  .ca-bs-head small { color: var(--ca-subtext, var(--secondary-text-color)); font-weight: 400; }
  .ca-bs-item { display: flex; gap: 8px; align-items: flex-start; padding: 8px; border: 1px solid var(--ca-border); border-radius: 10px; }
  .ca-bs-item.dup { opacity: .65; }
  .ca-dialog.ca-bs input[type="checkbox"] { width: 22px; height: 22px; min-height: 0; margin: 9px 2px 0; flex: none; padding: 0; accent-color: var(--ca-primary-text, var(--ca-primary)); }
  .ca-dialog.ca-bs .ca-bs-head input[type="checkbox"] { margin-top: 0; }
  .ca-bs-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .ca-dialog .ca-bs-text { padding: 6px 8px; }
  .ca-bs-row { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; }
  .ca-dialog .ca-bs-row select { width: auto; max-width: 100%; padding: 4px 8px; min-height: 34px; }
  .ca-bs-row small, .ca-bs-quote { color: var(--ca-subtext, var(--secondary-text-color)); font-size: .75rem; }
  .ca-bs-quote { font-style: italic; }
  .ca-bs-item.unsure select { outline: 2px solid var(--ca-orange, #f59e0b); outline-offset: 1px; }
  .ca-bs-row .ca-bs-unsure { color: var(--ca-orange, #f59e0b); }
`;

