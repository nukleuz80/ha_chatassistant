import * as mdi from '/assets/mdi.js';

const darkMode = new URLSearchParams(location.search).get('theme') === 'dark';
document.documentElement.classList.toggle('dark', darkMode);

customElements.define('ha-icon', class extends HTMLElement {
  static observedAttributes = ['icon'];

  connectedCallback() {
    this.style.display = 'inline-flex';
    this.style.width = 'var(--mdc-icon-size, 24px)';
    this.style.height = 'var(--mdc-icon-size, 24px)';
    this.style.verticalAlign = 'middle';
    this.render();
  }

  attributeChangedCallback() {
    this.render();
  }

  set icon(value) {
    this.setAttribute('icon', value);
  }

  render() {
    const name = this.getAttribute('icon')?.replace(/^mdi:/, '');
    const key = name?.split('-').map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join('');
    const path = mdi[`mdi${key}`];
    this.innerHTML = path
      ? `<svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true"><path fill="currentColor" d="${path}"/></svg>`
      : '';
  }
});

const stationId = 'ui_demo_tablet';
const peerId = 'ui_demo_workshop';
const peerName = 'Demo-Werkstatt';
const subscriptions = new Map();
const receivedChatTexts = new Set();
const peerCrypto = new CaChatE2ee(peerId);
const peerPublicKey = await peerCrypto.publicKey();
const station = (id, name, extra = {}) => ({
  station_id: id,
  name,
  device_name: name,
  status: 'idle',
  online: true,
  presence: 'online',
  last_seen: Date.now() / 1000,
  ...extra,
});
const stations = [
  station(stationId, 'Demo-Tablet'),
  station(peerId, peerName, { public_key: peerPublicKey }),
  station('ui_demo_studio', 'Demo-Atelier', { presence: 'away' }),
];

async function callWS(message) {
  switch (message.type) {
    case 'chatassistant/register':
      return {
        stations: stations.map((item) => ({
          ...item,
          version: message.version,
          protocol: message.protocol,
        })),
        my_label: stations[0].name,
      };
    case 'chatassistant/chat_keys':
      return { keys: { [peerId]: peerPublicKey } };
    case 'chatassistant/chat_message':
      if (message.direct && message.target_id === peerId && message.encrypted) {
        const { payload } = await peerCrypto.open(message.encrypted, peerId);
        if (typeof payload.text === 'string') receivedChatTexts.add(payload.text);
      }
      return {};
    default:
      return {};
  }
}

const hass = {
  states: {
    'sensor.ui_demo_temperature': {
      state: '21',
      attributes: { friendly_name: 'Demo-Raumtemperatur', unit_of_measurement: '°C' },
    },
    'sensor.ui_demo_humidity': {
      state: '45',
      attributes: { friendly_name: 'Demo-Luftfeuchtigkeit', unit_of_measurement: '%' },
    },
  },
  user: { is_admin: true, name: 'Demo-Nutzer', id: 'ui_demo_user' },
  language: 'de',
  locale: { language: 'de', time_format: '24' },
  themes: { darkMode },
  callWS,
  callService: async () => ({}),
  callApi: async () => ({}),
  connection: Object.assign(new EventTarget(), {
    sendMessagePromise: callWS,
    async subscribeMessage(callback, message) {
      subscriptions.set(message.type, callback);
      return () => subscriptions.delete(message.type);
    },
  }),
};

const eventSubscription = 'chatassistant/subscribe_events';
function emit(event) {
  const callback = subscriptions.get(eventSubscription);
  if (!callback) throw new Error('ChatAssistant hat die Mock-Signalisierung noch nicht abonniert.');
  callback(event);
}

const host = document.querySelector('home-assistant');
host.hass = hass;
const card = document.createElement('chatassistant-card');
card.setConfig({ station_id: stationId, station_name: stations[0].name });
card.hass = hass;
host.querySelector('main').append(card);

window.uiMock = {
  get connected() {
    return subscriptions.has(eventSubscription);
  },
  hasReceivedChat(text) {
    return receivedChatTexts.has(text);
  },
  ring() {
    // Simulate leaving the ChatAssistant dashboard before the incoming call.
    card.remove();
    const dashboard = document.querySelector('#dashboard');
    for (const { state, attributes } of Object.values(hass.states)) {
      const row = document.createElement('div');
      row.textContent = `${attributes.friendly_name} · ${state} ${attributes.unit_of_measurement}`;
      dashboard.append(row);
    }
    dashboard.hidden = false;
    emit({ event_type: 'incoming_call', caller_id: peerId, caller_name: peerName, call_mode: 'video' });
  },
  receiveChat(text, mid) {
    emit({
      event_type: 'chat_message',
      sender_id: peerId,
      sender_name: peerName,
      direct: true,
      text,
      meta: { mid },
    });
  },
};
