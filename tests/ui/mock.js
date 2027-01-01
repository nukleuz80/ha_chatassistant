import * as mdi from '/assets/mdi.js';

const params = new URLSearchParams(location.search);
const darkMode = params.get('theme') === 'dark';
document.documentElement.classList.toggle('dark', darkMode);

const messengers = params.has('messengers') ? [
  { key: 'discord', name: 'Discord', status: 'connected', capabilities: ['media_send', 'voice_send'] },
  { key: 'text_only', name: 'Textchat', status: 'connected', capabilities: [] },
  { key: 'telegram', name: 'Telegram', status: 'connected' },
] : [];
if (params.has('facebook')) {
  messengers.push({ key: 'facebook', name: 'Facebook', status: 'connected', capabilities: ['media_send'] });
}
const reactionsEnabled = params.has('reactions');
const reactionPollEnabled = params.has('reaction_poll');
const activityEnabled = params.has('activity');
const editsEnabled = params.has('edits');
const deletionsEnabled = params.has('deletions');
const batchEnabled = params.has('batch');
if (batchEnabled) messengers.find(({ key }) => key === 'telegram').capabilities = ['delete_for_all', 'forward', 'member_tags'];
const parityEnabled = params.has('parity');
const parityCommands = [];
const parityStatus = [
  { module: 'telegram', id: '7', chat_id: 'story:1', author_id: 'a', author: 'Anna <Demo>', out: false, ts: '2026-01-15T08:10:00Z', text: 'Frischer Schnee', media: 'photo' },
  { module: 'telegram', id: '9', chat_id: 'story:2', author_id: '', author: '', out: true, ts: '2026-01-15T07:00:00Z', text: 'Mein Beitrag', media: null },
];
if (parityEnabled) messengers.find(({ key }) => key === 'telegram').capabilities = [
  'media_send', 'disappearing', 'view_once', 'status', 'status_photo',
];
const forwardsEnabled = params.has('forwards');
const searchInfoEnabled = params.has('search_info');
const groupCreateEnabled = params.has('group_create');
const richAttachments = params.has('rich_attachments');
const linkPreviewMode = params.get('link_previews');
if (richAttachments) {
  messengers.find(({ key }) => key === 'telegram').capabilities = ['media_send', 'contact_send', 'sticker_send'];
  messengers.find(({ key }) => key === 'discord').capabilities = ['media_send', 'contact_send'];
}
if (reactionsEnabled) {
  messengers.push({ key: 'whatsapp', name: 'WhatsApp', status: 'connected', capabilities: ['reactions'] });
}
if (reactionPollEnabled) {
  messengers.find(({ key }) => key === 'telegram').capabilities = ['reactions'];
}
if (activityEnabled) {
  const module = messengers.find(({ key }) => key === 'telegram');
  module.capabilities = ['typing', 'presence'];
  module.send_typing = false;
}
if (editsEnabled) {
  messengers.find(({ key }) => key === 'telegram').capabilities = ['edit'];
}
if (deletionsEnabled) {
  messengers.find(({ key }) => key === 'telegram').capabilities = ['delete_for_all'];
}
if (forwardsEnabled) {
  messengers.find(({ key }) => key === 'telegram').capabilities = ['forward', 'media_send'];
  messengers.push({ key: 'signal', name: 'Signal', status: 'connected', capabilities: ['media_send'] });
}
if (groupCreateEnabled) {
  messengers.find(({ key }) => key === 'telegram').capabilities = ['group_create'];
  messengers.push({ key: 'matrix', name: 'Matrix', status: 'connected', capabilities: ['group_create'] });
}
const reactionCommands = [];
const reactionPolls = [];
const typingCommands = [];
const editCommands = [];
const deleteCommands = [];
const forwardCommands = [];
const searchQueries = [];
const linkPreviewCommands = [];
const linkPreviewPending = [];
const globalSearchCommands = [];
const groupCommands = [];
const createdGroups = [];
let groupError = '';
let groupCreateError = false;
const groupContacts = params.has('group_contacts') ? [
  { module: 'telegram', id: 'demo-contact', name: 'Kontakt <Muster>', kind: 'user' },
  { module: 'telegram', id: 'demo-member', name: 'Demo-Mitglied', kind: 'user' },
  { module: 'telegram', id: 'import_demo', name: 'Archivkontakt', kind: 'user' },
  { module: 'discord', id: 'demo-other', name: 'Anderer Messenger', kind: 'user' },
] : [];
const richCommands = [];
let richError = '';
const bookContact = { id: 'a'.repeat(64), name: 'Telefonbuch <Muster>', number: '+1 202 555 0100' };
const richPoll = {
  id: 'demo-poll', question: 'Wann treffen wir uns <Muster>?', multiple_answers: false, closed: false, total_votes: 3,
  options: [{ id: 'one', text: 'Morgen', votes: 1 }, { id: 'two', text: 'Freitag <Muster>', votes: 2 }],
};
const richMessage = (module, id, sort, contents) => ({
  module, chat_id: 'demo-chat', id, sort, ts: '2026-01-15T09:30:00Z', text: '', out: false, ...contents,
});
function richHistory(module) {
  const poll = richMessage(module, 'poll', 1, { poll: richPoll, text: richPoll.question });
  if (module === 'discord') return [poll];
  if (module !== 'telegram') return [];
  return [
    richMessage(module, 'contact', 0, {
      contact: { name: 'Werkstatt <Muster>', numbers: ['+1 202 555 0101', '+1 202 555 0102'] },
      media: 'document', file: { name: 'contact.vcf', mime: 'text/vcard' },
    }),
    poll,
    richMessage(module, 'sticker', 2, { kind: 'sticker', media: 'sticker', file: { mime: 'image/webp' } }),
    richMessage(module, 'gif-video', 3, { kind: 'gif', media: 'video', file: { mime: 'video/webm' } }),
    richMessage(module, 'gif-image', 4, { kind: 'gif', media: 'photo', file: { mime: 'image/gif' } }),
  ];
}
const searchPending = new Map();
const infoChats = {
  discord: { name: 'Leserunde', kind: 'direct', pinned: true },
  text_only: { name: 'Geschützter Gruppenchat', kind: 'group', can_manage: false, is_admin: true, members: [] },
  telegram: {
    name: 'Werkstattgruppe', kind: 'group', description: 'Termine und Material für die Werkstatt.',
    can_manage: true, is_admin: true, counts: { media: 1, documents: 1, links: 1 },
    members: [{ id: 'demo-admin', name: 'Demo-Admin', admin: true }, { id: 'demo-member', name: 'Demo-Mitglied' }],
  },
};
if (groupCreateEnabled) infoChats.matrix = { name: 'Matrix <Kontakt>', kind: 'user' };
const searchTime = '2026-01-15T09:00:00Z';
const globalHits = [
  { module: 'telegram', chat_name: 'Werkstattgruppe', message_id: 'text-hit', kind: 'text',
    text: '🔧 Werkstatt: Der <Treffpunkt> steht fest.', anchor: 41 },
  { module: 'discord', chat_name: 'Leserunde', message_id: 'second-hit', kind: 'text',
    text: 'Leseliste für die Werkstatt', anchor: '42' },
  { module: 'telegram', chat_name: 'Werkstattgruppe', message_id: 'photo-hit', kind: 'media',
    text: 'Werkstatt am Vormittag', media: 'video', anchor: 43 },
  { module: 'telegram', chat_name: 'Werkstattgruppe', message_id: 'link-hit', kind: 'link',
    text: 'Werkstatt: https://example.test/termine', anchor: 44 },
  { module: 'telegram', chat_name: 'Werkstattgruppe', message_id: 'doc-hit', kind: 'document',
    text: 'Werkstatt-Plan.pdf', media: 'document', file: { name: 'Werkstatt-Plan.pdf' }, anchor: 45 },
  { module: 'whatsapp', chat_id: 'import_demo', chat_name: 'Archivgruppe', message_id: 'archive-hit',
    kind: 'text', text: 'Archivtreffer', anchor: 'arch:1768467600:5' },
].map((hit) => ({ chat_id: 'demo-chat', ts: searchTime, sender: 'Demo-Konto', ...hit }));

function globalHitMessage(hit) {
  return {
    id: hit.message_id, module: hit.module, chat_id: hit.chat_id, ts: hit.ts,
    sender: hit.sender, text: hit.text, media: hit.media, file: hit.file, anchor: hit.anchor,
  };
}
const linkPreviewMessages = [
  { id: 'older', text: 'Früher https://example.test/older' },
  ...Array.from({ length: 28 }, (_, i) => ({ id: `plain-${i}`, text: 'Nachricht ohne Link' })),
  ...(linkPreviewMode === 'queue'
    ? Array.from({ length: 5 }, (_, i) => ({ id: `queued-${i}`, text: `https://example.test/queued-${i}` }))
    : [
      { id: 'incoming', text: 'Siehe (https://example.test/first), auch https://example.test/second',
        link: { url: 'https://example.test/second', title: 'Vorschau vom Anbieter' } },
      { id: 'outgoing', text: 'Antwort mit https://example.test/first', out: true },
    ]),
];
const editMessages = [
  { id: 'foreign', text: 'Fremder Text', out: false },
  { id: 'expired', text: 'Alte eigene Nachricht', out: true, edit_allowed: true,
    edit_until: Date.UTC(2026, 0, 15, 9, 29) },
  { id: 'own', text: 'Eigener Entwurf', out: true, edit_allowed: true,
    edit_until: Date.UTC(2026, 0, 15, 9, 40) },
].map((message) => ({
  ...message, module: 'telegram', chat_id: 'demo-chat', ts: '2026-01-15T09:30:00Z',
}));
const deletionMessages = editMessages.map((message) => ({
  ...message,
  delete_allowed: message.out,
  delete_until: message.edit_until,
  ...(message.id === 'own' ? { media: 'document', file: { name: 'Entwurf.pdf' } } : {}),
  ...(message.id === 'foreign' ? { media: 'photo' } : {}),
}));
const reactionMessage = {
  id: 'demo-message', module: 'whatsapp', chat_id: 'demo-chat', text: 'Nachricht mit Reaktionen',
  ts: '2026-01-15T09:30:00Z', reactions: { '👍': ['Mika <Demo>', 'Noah'] },
  reaction_counts: { '👍': 2 }, own_reactions: [],
};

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
const registrations = [];
const cameraCommands = [];
const declineCommands = [];
const answerCommands = [];
const hangupCommands = [];
const roomSignals = [];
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
if (params.has('kids')) {
  stations.push(station('remote_f_demo', 'Demo-Freund', { is_remote: true, friend_id: 'demo' }));
}
const sharedSensors = [
  { key: 'a', name: 'Garten', entity_id: 'sensor.ui_demo_temperature' },
  { key: 'b', name: 'Luftfeuchte', entity_id: 'sensor.ui_demo_humidity' },
  { key: 'c', name: 'Fenster', entity_id: 'binary_sensor.ui_demo_window' },
  { key: 'd', name: 'Wassertank', entity_id: 'sensor.ui_demo_tank' },
];
if (params.has('shared_sensors')) {
  if (params.get('shared_sensors') === 'few') {
    sharedSensors.shift();
    sharedSensors[0].name = 'GreenhouseTemperatureAndHumidityReadings';
  }
  stations.pop();
  stations.push(station('friend_home', 'Demo-Garten', { is_remote: true, friend_id: 'home', shared: true }),
    station('friend_other', 'Demo-Hof', { is_remote: true, friend_id: 'other', shared: true }));
}
const doorbell = {
  id: 'demo_front', kind: 'doorbell', name: 'Haustür', camera_entity: 'camera.demo_front',
  image_entity: 'image.demo_ring', stream: 'demo_front', has_unlock: true, can_talk: true,
  ...(params.has('translate') ? {
    adapter: 'eufy', talkback: true, listen: true, quick: ['Komme gleich'],
    translate: {
      home: 'de', text: true, voice: true, languages: [{ code: 'pl', hear: true }, { code: 'en', hear: true }],
      phrases: [{ key: 'leave', text: 'Bitte legen Sie das Paket vor die Tür.' }],
    },
  } : {}),
};
const yard = { id: 'demo_yard', kind: 'camera', name: 'Hof', camera_entity: 'camera.demo_yard' };
let cameras = params.has('cameras') ? [doorbell, yard] : [];
let ringCount = 0;

function mockCameraVideo() {
  const video = document.createElement('video');
  video.controls = true;
  video.muted = true;
  video.poster = '/assets/camera-poster.png';
  video.style.cssText = 'display:block;width:100%;height:100%;object-fit:contain';
  let paused = true;
  let readyState = 0;
  let currentTime = 0;
  Object.defineProperties(video, {
    audioTracks: { value: [{ kind: 'main' }] },
    paused: { get: () => paused },
    readyState: { get: () => readyState },
    currentTime: { get: () => currentTime },
  });
  video.mock = {
    playCalls: [],
    playing() {
      paused = false;
      readyState = 3;
      video.dispatchEvent(new Event('playing'));
    },
    pause() {
      paused = true;
      video.dispatchEvent(new Event('pause'));
    },
    tick(seconds) {
      currentTime += seconds;
      video.dispatchEvent(new Event('timeupdate'));
    },
  };
  video.play = async () => {
    video.mock.playCalls.push(video.muted);
    if (video.mock.block === 'all' || (video.mock.block === 'unmuted' && !video.muted)) {
      throw new DOMException('Playback blocked', 'NotAllowedError');
    }
    if (readyState >= 2) video.mock.playing();
  };
  return video;
}

if (params.has('cameras') || params.has('doorbell')) {
  customElements.define('webrtc-camera', class extends HTMLElement {
    setConfig(config) { this.config = config; }
    connectedCallback() {
      const root = this.attachShadow({ mode: 'open' });
      root.innerHTML = `
        <style>
          .status, .mode, .controls, .live-indicator { position: absolute; color: white; background: black; }
          .status { bottom: 8px; left: 8px; }
          .mode { top: 8px; right: 8px; }
          .controls { top: 8px; left: 8px; }
          .live-indicator { bottom: 8px; left: 80px; }
        </style>
        <div class="header"><span class="status">Übertragung</span><span class="mode">RTC</span></div>
        <div class="controls"><button>Vollbild</button><button>Bild-in-Bild</button><button>Ton aus</button></div>
        <span class="live-indicator">LIVE</span>`;
      const style = document.createElement('style');
      style.textContent = this.config.style;
      root.append(style);
      this.video = root.appendChild(mockCameraVideo());
    }
    ondisconnect() { this.closed = true; }
  });
  customElements.define('partial-panel-resolver', class extends HTMLElement {
    _getRoutes() {
      return { routes: { lovelace: { load: () => {
        window.loadCardHelpers = async () => ({ createCardElement() {
          customElements.define('ha-camera-stream', class extends HTMLElement {
            connectedCallback() {
              const root = this.attachShadow({ mode: 'open' });
              const player = root.appendChild(document.createElement('ha-web-rtc-player'));
              player.style.display = 'contents';
              player.attachShadow({ mode: 'open' }).appendChild(mockCameraVideo());
            }
          });
        } });
      } } } };
    }
  });
}

const xploraEntity = 'sensor.ui_demo_watch_message';
const xploraCalls = [];
const xploraMessages = [{
  id: 'initial', text: 'Nachricht von der Testuhr', timestamp_ms: Date.now(), outgoing: false,
}];

const suggestionFilename = 'call_1767225600000_0123456789abcdef.txt';
const suggestionCommands = [];
let brainstormSuggestions = [
  { suggestion_id: 0, text: 'Werkraum aufräumen', kind: 'task', category: 'Inbox', quote: 'Den Werkraum aufräumen.' },
  { suggestion_id: 1, text: 'Material bestellen', kind: 'shopping', category: 'Inbox', duplicate: true },
];
let brainstormCategories = ['Inbox'];

const wsCommands = [];
let globalReachability = !params.has('no_global_reachability');

async function callWS(message) {
  wsCommands.push(message.type);
  if (parityEnabled) {
    if (/call_reject|chat_timer_set|send_once_text|status_(send|delete)$/.test(message.type) && message.type.includes('/messenger/')) {
      parityCommands.push(message);
      if (message.type.endsWith('status_delete')) parityStatus.pop();
      return { seconds: message.seconds };
    }
    if (message.type === 'chatassistant/messenger/status_list') return { items: parityStatus, errors: [] };
    if (message.type === 'chatassistant/messenger/calls') return { calls: [] };
    if (message.type === 'chatassistant/messenger/chat_info') {
      return { name: 'Telegram', kind: 'direct', chat_timer: 86400, chat_timer_options: [0, 86400, 604800, 7776000] };
    }
  }
  switch (message.type) {
    case 'chatassistant/friends/list': {
      if (!params.has('shared_sensors')) return { friends: [] };
      const { tiles, order } = JSON.parse(localStorage.getItem('mockDisplay') || '{}');
      const sensors = order ? order.map(key => sharedSensors.find(s => s.key === key)).filter(Boolean) : sharedSensors;
      return { tiles, friends: [{ friend_id: 'home', sensors }, { friend_id: 'other' }] };
    }
    case 'chatassistant/friends/display':
      localStorage.setItem('mockDisplay', JSON.stringify({
        ...JSON.parse(localStorage.getItem('mockDisplay') || '{}'), ...message,
      }));
      return null;
    case 'chatassistant/away_reply/get':
      if (window.awayState === null) throw new Error('unknown_command');
      window.awayState ??= { chat: null, revisions: { chat: 'initial' }, people: [], active: [] };
      return structuredClone(window.awayState);
    case 'chatassistant/privacy/overview':
      return { global_reachability: globalReachability };
    case 'frontend/get_user_data': {
      // Server-side user profile: survives reloads and cleared browser storage.
      const data = JSON.parse(localStorage.getItem('uiMockUserData') || '{}');
      return { value: data[message.key] ?? null };
    }
    case 'frontend/set_user_data': {
      const data = JSON.parse(localStorage.getItem('uiMockUserData') || '{}');
      data[message.key] = message.value;
      localStorage.setItem('uiMockUserData', JSON.stringify(data));
      return null;
    }
    case 'chatassistant/transcript/list':
      return { transcripts: params.has('transcript_suggestions') ? [
        { filename: 'call_1767225601000_fedcba9876543210.txt', title: 'Neueres Testgespräch', lines: 1, started: 1767225601 },
        { filename: suggestionFilename, link_id: '0123456789abcdef', title: 'Testgespräch', lines: 2, started: 1767225600, suggestion_count: brainstormSuggestions.length },
      ] : [] };
    case 'chatassistant/transcript/get':
      return { text: 'Testgespräch\n\nBeispiel: Protokolltext' };
    case 'chatassistant/brainstorm/suggestions':
      suggestionCommands.push(message);
      if (message.discard) brainstormSuggestions = [];
      return { items: structuredClone(brainstormSuggestions), categories: [...brainstormCategories], persons: [] };
    case 'chatassistant/brainstorm/add':
      suggestionCommands.push(message);
      brainstormSuggestions = [];
      return { added: message.items.length };
    case 'chatassistant/xplora/threads':
      xploraCalls.push(message);
      return { threads: params.has('xplora') &&
        (!params.has('xplora_viewer') || params.has('xplora_shared')) ? [
        { entity_id: xploraEntity, name: 'Testuhr', status: 'ready' },
        ...(params.has('xplora_multiple') ? [
          { entity_id: 'sensor.ui_demo_second_watch_message', name: 'Weitere Testuhr', status: 'ready' },
        ] : []),
      ] : [] };
    case 'chatassistant/xplora/messages':
      xploraCalls.push(message);
      return { messages: [...xploraMessages] };
    case 'chatassistant/xplora/send':
      xploraCalls.push(message);
      xploraMessages.push({ id: 'sent', text: message.text, timestamp_ms: Date.now(), outgoing: true });
      return { submitted: true };
    case 'chatassistant/register': {
      const { station_id: id, name } = message;
      const label = id === stationId ? stations[0].name : `${name} (${hass.user.name})`;
      registrations.push({ id, name, label, resume: message.resume });
      return {
        stations: [station(id, label, { device_name: name }), ...stations.slice(1)].map((item) => ({
          ...item,
          version: message.version,
          protocol: message.protocol,
        })),
        my_label: label,
        phone_enabled: params.has('phone'),
        areas: params.has('areas') ? params.get('areas').split(',').filter(Boolean) : undefined,
      };
    }
    case 'chatassistant/phone/config':
      return { enabled: params.has('phone') };
    case 'chatassistant/call_answer':
      answerCommands.push(message);
      return {};
    case 'chatassistant/call_end':
      hangupCommands.push(message);
      return {};
    case 'chatassistant/call_reject':
    case 'chatassistant/conference/decline_friend':
      declineCommands.push(message);
      return {};
    case 'chatassistant/chat_keys':
      return { keys: { [peerId]: peerPublicKey } };
    case 'chatassistant/cameras':
      return { cameras };
    case 'chatassistant/phone/contacts':
      return { enabled: richAttachments, contacts: richAttachments ? [bookContact] : [] };
    case 'chatassistant/phone/dialing':
      richCommands.push(message);
      return {};
    case 'chatassistant/bridge/list':
      return [];
    case 'chatassistant/messenger/modules':
      return messengers;
    case 'chatassistant/messenger/chats':
      return { chats: [...messengers.map(({ key, name }) => ({
        module: key, id: groupCreateEnabled && key === 'matrix' ? '!demo-room:example.test' : 'demo-chat',
        name, kind: 'user', unread: 0,
        ...(searchInfoEnabled ? { ...infoChats[key] } : {}),
        ...(deletionsEnabled ? { last_message_id: 'own', last_text: 'Eigener Entwurf' } : {}),
        ...(activityEnabled && key === 'telegram' ? {
          last_text: 'Demo-Vorschau', presence: { online: true },
        } : {}),
      })).filter(({ module }) => !searchInfoEnabled || infoChats[module]), ...(forwardsEnabled ? [{
        module: 'telegram', id: 'destination', name: 'Ausflugsgruppe', kind: 'group', unread: 0,
      }] : []), ...groupContacts, ...createdGroups] };
    case 'chatassistant/messenger/participants':
      return { participants: message.chat_id === '!demo-room:example.test'
        ? [{ id: '@demo-contact:example.test', name: 'Matrix <Kontakt>' }] : [] };
    case 'chatassistant/messenger/messages':
      if (richAttachments) return { messages: richHistory(message.module) };
      if (searchInfoEnabled) {
        const hit = globalHits.find((item) => item.module === message.module && item.chat_id === message.chat_id
          && (item.anchor === message.before || (item.message_id === 'archive-hit' && message.before === 'arch:1768467600:6')));
        return { messages: hit ? [globalHitMessage(hit)] : [] };
      }
      if (linkPreviewMode) return { messages: linkPreviewMessages.map((item) => ({
        module: message.module, chat_id: message.chat_id, ts: '2026-01-15T09:30:00Z', ...item,
      })) };
      if (batchEnabled) return { messages: ['first', 'second', 'foreign'].map((id) => ({
        id, module: message.module, chat_id: message.chat_id, text: id, ts: searchTime,
        out: id !== 'foreign', delete_allowed: id !== 'foreign',
      })) };
      if (forwardsEnabled) return { messages: [{
        id: 'incoming-forward', module: message.module, chat_id: message.chat_id,
        text: 'Datum für den Ausflug', ts: '2026-01-15T09:30:00Z', out: false,
        forwarded: message.module === 'telegram',
      }] };
      if (deletionsEnabled) return { messages: deletionMessages.map((item) => ({ ...item, module: message.module })) };
      if (editsEnabled) return { messages: editMessages.map((item) => ({ ...item, module: message.module })) };
      if (reactionPollEnabled && message.module === 'telegram') {
        const fixture = { ...reactionMessage, module: 'telegram' };
        if (message.before) return { messages: [] };
        return { messages: [
          { ...fixture, id: 1, text: 'Oben im Verlauf' },
          ...Array.from({ length: 28 }, (_, index) => ({
            ...fixture, id: index + 10, text: 'Ohne Reaktionen', reaction_counts: undefined,
            reactions: undefined,
          })),
          { ...fixture, id: 42, text: 'Sichtbare fremde Nachricht' },
          { ...fixture, id: 43, text: 'Sichtbare eigene Nachricht', out: true },
        ] };
      }
      return { messages: reactionsEnabled ? [{ ...reactionMessage, module: message.module }] : [] };
    case 'chatassistant/messenger/link_preview':
      linkPreviewCommands.push(message.url);
      if (linkPreviewMode === 'queue') await new Promise((resolve) => linkPreviewPending.push(resolve));
      if (linkPreviewMode === 'error') throw Object.assign(new Error('Mock-Fehler'), { code: 'link_preview_failed' });
      return {
        enabled: linkPreviewMode !== 'disabled', url: 'https://example.test/canonical',
        title: 'Vorschau <Demo>', site_name: 'Beispielseite', description: 'Eine Beschreibung zur Seite.',
        image: message.url.endsWith('/older') ? 'https://example.test/remote.gif'
          : 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7',
      };
    case 'chatassistant/messenger/search':
      searchQueries.push(message.query);
      return { messages: (deletionsEnabled ? deletionMessages : editMessages)
        .filter(({ text }) => text.includes(message.query)) };
    case 'chatassistant/messenger/search_all': {
      globalSearchCommands.push(message);
      if (message.query === 'Langsam') {
        return new Promise((resolve) => searchPending.set(message.query, resolve));
      }
      if (message.query === 'Fehler') throw new Error('Mock-Fehler');
      const hits = globalHits.filter((hit) => message.kinds.includes(hit.kind)
        && hit.text.toLowerCase().includes(message.query.toLowerCase()));
      const more = message.query === 'Leseliste' && !message.before;
      return {
        messages: more ? [] : hits.map(({ text, ...hit }) => {
          const index = text.toLowerCase().indexOf(message.query.toLowerCase());
          const start = Array.from(text.slice(0, index)).length;
          return { ...hit, snippet: { text, matches: [{ start, end: start + message.query.length }] } };
        }),
        has_more: more, next_before: more ? 'demo-next' : null,
      };
    }
    case 'chatassistant/messenger/chat_info': {
      const info = infoChats[message.module];
      return structuredClone({ can_manage: false, is_admin: false, muted: false, ...info });
    }
    case 'chatassistant/messenger/group_create': {
      groupCommands.push(message);
      if (groupCreateError) {
        groupCreateError = false;
        throw new Error('Mock-Fehler');
      }
      const { module, name, description } = message;
      const chat_id = module === 'matrix' ? '!demo-group:example.test' : 'demo-group';
      createdGroups.push({ module, id: chat_id, name, kind: 'group', unread: 0 });
      return { chat_id, name, description };
    }
    case 'chatassistant/messenger/group_update': {
      groupCommands.push(message);
      if (groupError) {
        const detail = groupError;
        groupError = '';
        throw Object.assign(new Error(detail), { code: 'messenger_error' });
      }
      const { name, description } = message;
      const updated = {
        ...('name' in message ? { name } : {}),
        ...('description' in message ? { description } : {}),
      };
      Object.assign(infoChats[message.module], updated);
      return { updated };
    }
    case 'chatassistant/messenger/group_members': {
      groupCommands.push(message);
      const info = infoChats[message.module];
      if (message.action === 'remove') info.members = info.members.filter(({ id }) => !message.member_ids.includes(id));
      else info.members.push(...message.member_ids.map((id) => ({ id, name: groupContacts.find((contact) =>
        contact.module === message.module && contact.id === id)?.name || id })));
      return {};
    }
    case 'chatassistant/messenger/group_member_tag':
      groupCommands.push(message);
      infoChats[message.module].members.find(({ id }) => id === message.member_id).tag = message.tag;
      subscriptions.get('chatassistant/messenger/subscribe')({
        type: 'message', module: message.module,
        message: { id: 'tag-event', module: message.module, chat_id: message.chat_id, text: '', out: true,
          group_event: { type: 'member_tag_changed', target: message.member_id, value: message.tag } },
      });
      return { tag: message.tag };
    case 'chatassistant/messenger/group_admin':
      groupCommands.push(message);
      infoChats[message.module].members.find(({ id }) => id === message.member_id).admin = message.admin;
      return {};
    case 'chatassistant/messenger/group_leave':
      groupCommands.push(message);
      delete infoChats[message.module];
      return { left: true };
    case 'chatassistant/mutes/set':
      if (searchInfoEnabled) groupCommands.push(message);
      return { chats: {} };
    case 'chatassistant/messenger/media':
      if (searchInfoEnabled) return {
        items: globalHits.filter((hit) => hit.module === message.module && hit.chat_id === message.chat_id
          && hit.kind === { media: 'media', docs: 'document', links: 'link' }[message.kind]).map(globalHitMessage),
        next: null,
      };
      return { items: deletionMessages.filter(({ media }) => media === 'photo'), next: null };
    case 'chatassistant/delete_snapshot':
      window.deletedRing = message.filename;
      return { success: true };
    case 'auth/sign_path':
      if (message.path.startsWith('/api/chatassistant/snapshot/door_')) return { path: '/assets/camera-poster.png' };
      if (parityEnabled) return { path: '/assets/camera-poster.png' };
      if (richAttachments) {
        const id = message.path.split('/').at(-1);
        const filename = {
          sticker: 'mock-sticker.webp', 'sent-sticker': 'mock-sticker.webp',
          'gif-image': 'mock-animation.gif', 'gif-video': 'mock-animation.webm', 'sent-gif': 'mock-animation.webm',
        }[id];
        if (filename) return { path: `/assets/${filename}` };
      }
      return { path: '/mock-media' };
    case 'chatassistant/messenger/send_contact':
    case 'chatassistant/messenger/send_sticker':
    case 'chatassistant/messenger/poll_create':
    case 'chatassistant/messenger/poll_vote': {
      richCommands.push(message);
      if (richError) {
        const error = richError;
        richError = '';
        throw new Error(error);
      }
      if (message.type.endsWith('/poll_vote')) return { voted: true, option_ids: message.option_ids };
      if (message.type.endsWith('/send_contact')) {
        const contact = message.contact_id ? { name: bookContact.name, numbers: [bookContact.number] }
          : { name: message.name, numbers: message.numbers };
        return { message: richMessage(message.module, `sent-contact-${richCommands.length}`, 10, { out: true, contact }) };
      }
      if (message.type.endsWith('/send_sticker')) {
        return { message: richMessage(message.module, 'sent-sticker', 12, {
          out: true, kind: 'sticker', media: 'sticker', file: { mime: 'image/webp' },
        }) };
      }
      const poll = {
        id: 'sent-poll', question: message.question, multiple_answers: message.multiple_answers, total_votes: 0,
        options: message.options.map((text, index) => ({ id: String(index), text, votes: 0 })),
      };
      return { message: richMessage(message.module, 'sent-poll', 11, { out: true, poll }) };
    }
    case 'chatassistant/messenger/delete_many':
      deleteCommands.push(message);
      return { results: message.message_ids.map((id) => ({ id, ok: id !== 'second' })) };
    case 'chatassistant/messenger/forward_many':
      forwardCommands.push(message);
      return { results: message.message_ids.map((id) => ({ id, ok: true })) };
    case 'chatassistant/messenger/delete_for_all':
      deleteCommands.push(message);
      emitDelete(message.message_id);
      return {};
    case 'chatassistant/messenger/forward':
      forwardCommands.push(message);
      return {};
    case 'chatassistant/messenger/edit':
      editCommands.push(message);
      emitEdit(message.message_id, message.text);
      return {};
    case 'chatassistant/messenger/react':
      reactionCommands.push(message);
      emitReactions(
        message.remove ? { '👍': 2 } : { '👍': 2, [message.emoji]: 1 },
        message.remove ? [] : [message.emoji],
      );
      return {};
    case 'chatassistant/messenger/typing':
      typingCommands.push(message);
      return { sent: true };
    case 'chatassistant/messenger/poll_reactions':
      reactionPolls.push(message);
      return {
        42: { reactions: { '👍': ['Mika', 'Noah', 'Kim'] }, reaction_counts: { '👍': 3 }, own_reactions: [] },
      };
    case 'chatassistant/door_flow':
      if (message.action !== 'status') throw new Error('Expected read-only door status');
      return window.uiMock.doorStatus;
    case 'chatassistant/door_visit':
      if (message.action === 'relay') {
        window.uiRelay = { id: message.event_id, size: atob(message.pcm).length };
      }
      return {};
    case 'chatassistant/camera_history':
      return { events: [
        ...(window.ringPhoto ? [{ action: 'messenger', ring_id: 'a', results: ['sent', 'failed'] }] : []),
        { timestamp: Date.UTC(2026, 0, 14, 23, 26) / 1000, action: 'push', result: 'sent', ring_id: 'a' },
        { timestamp: Date.UTC(2026, 0, 14, 23, 24) / 1000, action: 'ring', stations: 0, ring_id: 'a', snapshot: window.ringPhoto },
        { timestamp: Date.UTC(2026, 0, 14, 17, 24, 1) / 1000, action: 'push', result: 'failed' },
        { timestamp: Date.UTC(2026, 0, 14, 17, 24) / 1000, action: 'ring', stations: 2 },
        ...(params.has('ca_ring') ? [{
          timestamp: Date.UTC(2026, 0, 14, 16, 24) / 1000, action: 'ring', stations: 3, ring_id: 'b',
        }] : []),
      ] };
    case 'chatassistant/doorbell_setup/options':
      return {
        cameras: [
          { entity_id: 'camera.demo_front', name: 'Einfahrt', trigger: 'binary_sensor.demo_visitor' },
          { entity_id: 'camera.demo_yard', name: 'Hof', trigger: '' },
        ],
        triggers: [
          { entity_id: 'binary_sensor.demo_visitor', name: 'Einfahrt Besucher' },
          { entity_id: 'input_button.demo_bell', name: 'Klingeltaste' },
          { entity_id: 'event.demo_door', name: 'Tür Ereignis', event_types: ['motion', 'ring'], event_type: 'ring' },
        ],
        scripts: [{ entity_id: 'script.demo_unlock', name: 'Türsummer' }],
        locks: [{ entity_id: 'lock.demo_front', name: 'Schloss <b>Haustür</b>', can_open: true }],
        stations: [{ station_id: 'ui_demo_tablet', name: 'Küche' }, { station_id: 'ui_demo_workshop', name: 'Werkstatt' }],
      };
    case 'chatassistant/doorbell_setup/test':
    case 'chatassistant/doorbell_setup/save':
      cameraCommands.push(message);
      return { stations: 2 };
    case 'chatassistant/camera_prepare':
    case 'chatassistant/camera_ring':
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
  user: {
    is_admin: !params.has('xplora_viewer'), name: 'Demo-Nutzer',
    id: params.has('xplora_viewer') ? 'ui_demo_member' : 'ui_demo_user',
  },
  language: params.has('en') ? 'en' : 'de',
  locale: { language: params.has('en') ? 'en' : 'de', time_format: '24' },
  themes: { darkMode },
  callWS,
  callService: async () => ({}),
  callApi: async () => ({}),
  connection: Object.assign(new EventTarget(), {
    sendMessagePromise: callWS,
    async subscribeMessage(callback, message) {
      if (message.type === 'chatassistant/door_visit' && message.action === 'live') {
        window.uiLiveProfile = message.profile_id;
        callback({ phase: 'intercom', event_id: 'demo', speaking: true });
      }
      if (message.type === 'chatassistant/door_translate') {
        callback({ phase: 'listening', event_id: 'talk', language: message.value, lines: [
          { who: 'guest', text: 'Ich habe ein Paket.', other: 'Mam paczkę.', state: 'done' },
        ] });
      }
      subscriptions.set(message.type, callback);
      return async () => subscriptions.delete(message.type);
    },
  }),
};
if (params.has('shared_sensors')) {
  hass.states['binary_sensor.ui_demo_window'] = { state: 'off' };
  hass.states['sensor.ui_demo_tank'] = { state: 'unavailable' };
}
if (parityEnabled) {
  hass.fetchWithAuth = async (path, { body }) => {
    parityCommands.push({ path, fields: [...body.keys()] });
    return Response.json({ message: null });
  };
}
if (richAttachments) {
  hass.fetchWithAuth = async (path, { method, body }) => {
    const file = body.get('file');
    richCommands.push({ path, method, name: file.name, mime: file.type, reply_to: body.get('reply_to') });
    return Response.json({ message: richMessage('telegram', 'sent-gif', 13, {
      out: true, kind: 'gif', media: 'video', file: { mime: 'video/webm' },
    }) });
  };
}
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

function emitReactions(counts, own = [], names = reactionMessage.reactions) {
  subscriptions.get('chatassistant/messenger/subscribe')({
    type: 'reactions', module: 'whatsapp', chat_id: 'demo-chat', message_id: reactionMessage.id,
    reaction_counts: counts, own_reactions: own, reactions: names,
  });
}

function emitEdit(id, text, { updateIndex = true, ...fields } = {}) {
  const edited_at = '2026-01-15T09:32:00Z';
  if (updateIndex) {
    Object.assign(editMessages.find((message) => message.id === id), { text, edited_at, ...fields });
  }
  subscriptions.get('chatassistant/messenger/subscribe')({
    type: 'edited', module: 'telegram', chat_id: 'demo-chat', message_id: id, text, edited_at, ...fields,
  });
}

function emitDelete(id) {
  // Deliberately keep stale responses from the gateway.
  subscriptions.get('chatassistant/messenger/subscribe')({
    type: 'deleted', module: 'telegram', chat_id: 'demo-chat', message_id: id,
  });
}

const host = document.querySelector('home-assistant');
host.hass = hass;
if (params.has('no_card')) {
  document.querySelector('#dashboard').hidden = false;
} else {
  const card = document.createElement('chatassistant-card');
  card.setConfig({
    station_id: stationId, station_name: stations[0].name,
    ...(params.has('kids') ? {
      layout: 'kids',
      contacts: params.get('kids') === 'empty' ? undefined : [
        { station: peerId, name: 'Mama', photo: '/assets/camera-poster.png' },
        { station: 'remote_f_demo', name: 'Papa', mode: 'audio' },
        { station: 'ui_demo_studio', name: 'Oma', photo: 'person.unknown' },
        { name: 'Ohne Ziel' },
        ...(params.get('kids') === 'phone' ? [{ number: '+1 202 555-0101', name: 'Opa' }] : []),
      ],
    } : {}),
  });
  card.hass = hass;
  host.querySelector('main').append(card);
}

window.uiMock = {
  clearSensors() {
    sharedSensors.length = 0;
    emit({ event_type: 'friends_changed' });
  },
  parityCommands,
  emitMessenger(event) { subscriptions.get('chatassistant/messenger/subscribe')(event); },
  doorStatus: [],
  setBrainstormCategories: (categories) => { brainstormCategories = categories; },
  get connected() {
    return subscriptions.has(eventSubscription);
  },
  registrations,
  wsCommands,
  globalSearchCommands,
  groupCommands,
  rejectGroupUpdateOnce(message) { groupError = message; },
  rejectGroupCreateOnce() { groupCreateError = true; },
  updateGroupInfo(updates) { Object.assign(infoChats.telegram, updates); },
  richCommands,
  rejectRichCommandOnce(message) { richError = message; },
  emitPollUpdate(module, message_id, updates) {
    subscriptions.get('chatassistant/messenger/subscribe')({
      type: 'poll_update', module, chat_id: 'demo-chat', message_id, poll: { ...richPoll, ...updates },
    });
  },
  resolveSlowSearch() {
    searchPending.get('Langsam')?.({
      messages: [{ ...globalHits[0], snippet: { text: 'Verspäteter Treffer', matches: [] } }],
    });
  },
  get messengerSubscribed() { return subscriptions.has('chatassistant/messenger/subscribe'); },
  setAreas(areas) {
    emit({ event_type: 'access_updated', areas, phone_enabled: params.has('phone') });
  },
  setGlobalReachability(enabled) {
    globalReachability = enabled;
    emit({ event_type: 'global_reachability', enabled });
  },
  declineCommands,
  answerCommands,
  hangupCommands,
  roomSignals,
  hasReceivedChat(text) {
    return receivedChatTexts.has(text);
  },
  suggestionCommands,
  cameraCommands,
  reactionCommands,
  reactionPolls,
  emit,
  emitReactions,
  typingCommands,
  editCommands,
  emitEdit,
  deleteCommands,
  forwardCommands,
  emitDelete,
  searchQueries,
  linkPreviewCommands,
  releaseLinkPreviews() {
    for (const resolve of linkPreviewPending.splice(0)) resolve();
  },
  emitActivity(event) {
    subscriptions.get('chatassistant/messenger/subscribe')({
      module: 'telegram', chat_id: 'demo-chat', ...event,
    });
  },
  enableTyping() {
    const module = messengers.find(({ key }) => key === 'telegram');
    module.send_typing = true;
    this.emitActivity({ type: 'status', ...module });
  },
  xploraCalls,
  disableTalk() {
    cameras = [{ ...doorbell, can_talk: false }, yard];
    emit({ event_type: 'cameras_updated' });
  },
  useCardButton() {
    cameras = [{ ...doorbell, can_talk: false, card_button: true, has_unlock: false }, yard];
    emit({ event_type: 'cameras_updated' });
  },
  updateCameras(ids, reconnect = false) {
    cameras = [doorbell, yard].filter((item) => ids.includes(item.id));
    if (reconnect) hass.connection.dispatchEvent(new Event('ready'));
    else emit({ event_type: 'cameras_updated' });
  },
  subscribed: (type) => subscriptions.has(type),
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
  ring(options = {}) {
    emit({ event_type: 'incoming_call', caller_id: peerId, caller_name: peerName, call_mode: 'video', ...options });
  },
  ringRoom() {
    const engine = window.__caRuntime.engine;
    engine._roomClient = {
      sendSignal: (type, payload) => roomSignals.push({ type, ...payload }),
    };
    engine._onRoomSignalingEvent({
      event_type: 'incoming_call', caller_id: 'room_partner', caller_name: peerName, call_mode: 'video', is_room: true,
    });
  },
  endCall() {
    emit({ event_type: 'call_ended', sender_id: peerId });
  },
  claimCallOnPhone() {
    emit({ event_type: 'call_claimed_by_peer', claimed_by: 'push' });
  },
  iceCandidate(candidate) {
    emit({ event_type: 'ice_candidate', sender_id: peerId, candidate });
  },
  inviteToConference() {
    emit({ event_type: 'conference_invite', inviter_name: peerName, friend_id: 'friend_demo', friend_name: 'Demo-Haus' });
  },
  ringPhone() {
    const handlers = new Map();
    const phone = window.__caRuntime.state._phone;
    let response;
    phone._newSession({ originator: 'remote', session: {
      remote_identity: { display_name: peerName },
      on: (event, handler) => handlers.set(event, handler),
      terminate(options) {
        response = options.status_code;
        handlers.get('ended')?.();
      },
    } });
    return response;
  },
  leaveCard() {
    // Simulate leaving the ChatAssistant dashboard before the incoming call.
    host.querySelector('chatassistant-card')?.remove();
    const dashboard = document.querySelector('#dashboard');
    for (const { state, attributes } of Object.values(hass.states)) {
      const row = document.createElement('div');
      row.textContent = `${attributes.friendly_name} · ${state} ${attributes.unit_of_measurement}`;
      dashboard.append(row);
    }
    dashboard.hidden = false;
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
  receiveMessenger(text, extra = {}) {
    subscriptions.get('chatassistant/messenger/subscribe')({
      type: 'message',
      message: { id: 'g4-demo', module: 'telegram', chat_id: 'demo-chat', sender: 'Demo-Absender', text, ...extra },
    });
  },
  setChatNotificationFilters({ contact = false, chat = false, quiet = false } = {}) {
    emit({
      event_type: 'mutes_updated',
      mutes: { contacts: contact ? { [peerId]: null } : {}, chats: chat ? { 'telegram:demo-chat': null } : {} },
    });
    emit({ event_type: 'stations_updated', stations: [{ ...stations[0], quiet }, ...stations.slice(1)] });
  },
};
