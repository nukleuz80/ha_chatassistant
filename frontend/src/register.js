if (!customElements.get('chatassistant-bridge-view')) {
  customElements.define('chatassistant-bridge-view', ChatAssistantBridgeView);
}

if (!customElements.get('chatassistant-messenger')) {
  customElements.define('chatassistant-messenger', ChatAssistantMessenger);
}

for (const prop of CA_SHARED_PROPS) {
  Object.defineProperty(ChatAssistantCard.prototype, prop, {
    configurable: true,
    enumerable: false,
    get() {
      return this._stateBag()[prop];
    },
    set(val) {
      this._stateBag()[prop] = val;
    },
  });
}

if (!customElements.get('chatassistant-card')) {
  customElements.define('chatassistant-card', ChatAssistantCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: 'chatassistant-card',
    name: 'ChatAssistant Card',
    description: caT('Modulare E2EE Video- & Sprach-Gegensprechanlage mit beidseitiger Bestätigung, Live-Transkription und Chat.'),
    preview: true,
  });

  console.info(
    `%c CHATASSISTANT %c v${CA_VERSION} geladen `,
    'background: #3b82f6; color: #fff; font-weight: bold; border-radius: 4px 0 0 4px;',
    'background: #10b981; color: #fff; font-weight: bold; border-radius: 0 4px 4px 0;'
  );
}

