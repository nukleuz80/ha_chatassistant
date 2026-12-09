import * as mdi from '/assets/mdi.js';

const params = new URLSearchParams(location.search);
const darkMode = params.get('theme') === 'dark';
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
const cameraCommands = [];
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
const doorbell = {
  id: 'demo_front', kind: 'doorbell', name: 'Haustür', camera_entity: 'camera.demo_front',
  image_entity: 'image.demo_ring', stream: 'demo_front', has_unlock: true,
};
const yard = { id: 'demo_yard', kind: 'camera', name: 'Hof', camera_entity: 'camera.demo_yard' };
let cameras = params.has('cameras') ? [doorbell, yard] : [];
let ringCount = 0;

if (params.has('cameras') || params.has('doorbell')) {
  customElements.define('webrtc-camera', class extends HTMLElement {
    setConfig(config) { this.config = config; }
    connectedCallback() {
      this.video = this.appendChild(document.createElement('video'));
    }
    ondisconnect() { this.closed = true; }
  });
  customElements.define('partial-panel-resolver', class extends HTMLElement {
    _getRoutes() {
      return { routes: { lovelace: { load: () => {
        window.loadCardHelpers = async () => ({ createCardElement() {
          customElements.define('ha-camera-stream', class extends HTMLElement {
            connectedCallback() { this.append(document.createElement('video')); }
          });
        } });
      } } } };
    }
  });
}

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
    case 'chatassistant/cameras':
      return { cameras };
    case 'chatassistant/camera_history':
      return { events: [
        { timestamp: Date.UTC(2026, 0, 15, 8, 24) / 1000, action: 'push', result: 'sent' },
        { timestamp: Date.UTC(2026, 0, 15, 8, 24) / 1000, action: 'ring', stations: 2 },
      ] };
    case 'chatassistant/camera_prepare':
    case 'chatassistant/camera_unlock':
      cameraCommands.push(message);
      return {};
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
if (params.has('cameras') || params.has('doorbell')) {
  for (const entity of [doorbell.camera_entity, doorbell.image_entity, yard.camera_entity]) {
    hass.states[entity] = { state: 'idle', attributes: { entity_picture: '/assets/camera-poster.png' } };
  }
}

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
  cameraCommands,
  updateCameras(ids, reconnect = false) {
    cameras = [doorbell, yard].filter((item) => ids.includes(item.id));
    if (reconnect) hass.connection.dispatchEvent(new Event('ready'));
    else emit({ event_type: 'cameras_updated' });
  },
  ringDoorbell() {
    emit({
      ...doorbell,
      title: doorbell.name,
      event_type: 'doorbell_incoming',
      event_id: `demo_front:ring-${++ringCount}`,
      profile_id: doorbell.id,
      timeout_seconds: 45,
      unlock_script: 'script.demo_unlock',
    });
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
