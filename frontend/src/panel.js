import { caSetLang } from './core/i18n.js';

// Own sidebar page "ChatAssistant" (v2.54.0): the card over the full width
class ChatAssistantPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; min-height: 100vh; background: var(--primary-background-color); }
        .bar { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 12px;
          background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, white);
          font-size: 20px; box-sizing: border-box; }
        .wrap { padding: 12px; max-width: 1100px; margin: 0 auto; box-sizing: border-box; }
        @media (max-width: 600px) { .wrap { padding: 6px; } }
      </style>
      <div class="bar"><ha-menu-button></ha-menu-button><span>ChatAssistant</span></div>
      <div class="wrap"></div>`;
    this._card = document.createElement('chatassistant-card');
    this._card.setConfig({ layout: 'detail' });
    this.shadowRoot.querySelector('.wrap').appendChild(this._card);
  }

  set hass(hass) {
    caSetLang(hass);
    this._hass = hass;
    this._card.hass = hass;
    const btn = this.shadowRoot.querySelector('ha-menu-button');
    if (btn) btn.hass = hass;
  }

  set narrow(narrow) {
    const btn = this.shadowRoot.querySelector('ha-menu-button');
    if (btn) btn.narrow = narrow;
  }

  set panel(_panel) { /* nothing configurable yet */ }
}

if (!customElements.get('chatassistant-panel')) {
  customElements.define('chatassistant-panel', ChatAssistantPanel);
}

