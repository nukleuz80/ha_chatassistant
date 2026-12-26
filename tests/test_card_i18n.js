// Every caT() and caK() text in the card has an English entry with the same placeholders.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { webcrypto } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);
const tableAt = source.indexOf('function caEnTexts() {');
const tableSource = source.slice(tableAt);

function keys() {
  const calls = /\bca[TK]\(\s*('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")/g;
  const literals = [...source.slice(0, tableAt).matchAll(calls)].map(([, literal]) => literal);
  return new Set(vm.runInNewContext(`[${literals.join(', ')}]`));
}

const cardScript = new vm.Script(`${source}
  Object.assign(this, { ChatAssistantCard, ChatAssistantDock, ChatAssistantMessenger, ChatOverlay, ConsentDialog, TranscriptionEngine });
`);

function loadTranslations(language = 'de-DE', globals = {}) {
  const context = {
    localStorage: { getItem: () => null },
    navigator: { language },
    customElements: { get: () => true },
    HTMLElement: class {},
    crypto: webcrypto,
    ...globals,
  };
  cardScript.runInNewContext(context);
  return context;
}

function renderChat(chat) {
  const list = { querySelectorAll: () => [], addEventListener() {} };
  chat.renderMessages(list);
  return list.innerHTML;
}

const placeholders = (s) => (s.match(/\{\d+\}/g) || []).sort().join(',');

test('every translated text has an English entry', () => {
  const table = vm.runInNewContext(`${tableSource}\ncaEnTexts();`);
  const missing = [...keys()].filter((key) => !Object.hasOwn(table, key) || !table[key].trim());
  assert.deepEqual(missing, [], 'Missing English translations');
});

test('English entries keep the placeholders and are HTML-safe', () => {
  const table = vm.runInNewContext(`${tableSource}\ncaEnTexts();`);
  for (const [de, en] of Object.entries(table)) {
    assert.equal(placeholders(en), placeholders(de), de);
    assert.ok(!/[<>"]/.test(en), `unsafe characters in: ${en}`);
  }
});

test('German keeps the source text, other languages get English', () => {
  const { caT, caSetLang } = loadTranslations();
  assert.equal(caT('Abbrechen'), 'Abbrechen');
  caSetLang({ locale: { language: 'fr' } });
  assert.equal(caT('Abbrechen'), 'Cancel');
  assert.equal(caT('Anruf an {0} …', 'Flur'), 'Calling Flur …');
});

test('only doorbell calls show visitor replies in the card and dock', () => {
  const { ChatAssistantCard, ChatAssistantDock } = loadTranslations('de', { document: {} });
  const layer = {
    addEventListener() {}, setAttribute() {}, querySelector: () => null,
    querySelectorAll(selector) {
      if (selector !== '[data-ring-reply]') return [];
      this.buttons = [...this.innerHTML.matchAll(/data-ring-reply="(\d+)"/g)]
        .map(([, ringReply]) => ({ dataset: { ringReply } }));
      return this.buttons;
    },
  };
  const dock = { updateRingAudioHint() {} };
  for (const [event, doorbell] of [
    [{ caller_id: 'station_a' }, false],
    [{ caller_id: 'station_a', profile_id: ' ' }, false],
    [{ caller_id: 'room_partner', is_room: true, source: 'doorbell' }, false],
    [{ caller_id: 'friend_a', profile_id: 'front' }, false],
    [{ caller_id: 'station_b', profile_id: 'front' }, true],
    [{ caller_id: 'station_c', source: 'doorbell' }, true],
  ]) {
    const card = {
      _isDnd: true, _chat: { activate() {} }, _initCallModules() {}, _armRoomRingGuard() {},
      _doorbell: { profile_id: 'other' }, // A simultaneous ring must not affect a station call.
      _updateView: ChatAssistantCard.prototype._updateView,
      _broadcastSync() {}, _selectTranscriptLink() {}, _disposeCameraView() {},
      _renderHeaderBadges() {}, _updateXploraUnread() {}, _renderXploraBanner() {},
      shadowRoot: { getElementById: id => id === 'viewContainer' ? layer : null, querySelector: () => null },
    };
    ChatAssistantCard.prototype._handleIncomingCall.call(card, {
      event_type: 'incoming_call', caller_name: 'Türklingel', call_mode: 'video', ...event,
    });
    assert.match(layer.innerHTML, /btnAcceptVideo.*btnAcceptAudio.*btnReject/s);
    assert.equal(layer.innerHTML.includes('Schnellantwort an Besucher'), doorbell, event.caller_id);
    assert.equal(layer.innerHTML.includes('data-reply='), doorbell, event.caller_id);
    const actions = [];
    ChatAssistantDock.prototype.showRinging.call(dock, layer, {
      call: card._call, actOnRing: (...args) => actions.push(args),
    });
    assert.equal(layer.buttons.length, doorbell ? 3 : 0, event.caller_id);
    if (doorbell) {
      assert.match(layer.innerHTML, /Paket ablegen/);
      layer.buttons[0].onclick();
      assert.deepEqual(actions, [['reply', 'Bitte legen Sie das Paket vor die Haustür. Danke!']]);
    }
  }
  ChatAssistantDock.prototype.showRinging.call(dock, layer, { isPhone: true, phoneCall: {} });
  assert.doesNotMatch(layer.innerHTML, /data-ring-reply=/);
});

test('incoming call names are escaped and quick replies follow the card language', () => {
  const { caSetLang, caRejectText, ConsentDialog } = loadTranslations();
  const german = ConsentDialog.renderIncomingCall('A & <B>', 'video', true);
  assert.match(german, /von <strong>A &amp; &lt;B&gt;<\/strong>/);
  assert.match(german, /data-reply="Bitte legen Sie das Paket vor die Haustür\. Danke!"/);
  assert.equal(caRejectText('Quick reply: Hello: there'), 'Schnellantwort:\nHello: there');

  caSetLang({ locale: { language: 'en' } });
  const english = ConsentDialog.renderIncomingCall('A & <B>', 'video', true);
  assert.match(english, /from <strong>A &amp; &lt;B&gt;<\/strong>/);
  assert.deepEqual([...english.matchAll(/data-reply="([^"]+)"/g)].map(([, reply]) => reply), [
    'Please leave the parcel at the front door. Thank you!',
    'One moment please, I’ll be right there!',
    'We’re unavailable right now. Please try again later.',
  ]);
  assert.equal(caRejectText('Schnellantwort: Hallo: zusammen'), 'Quick reply:\nHallo: zusammen');
});

test('quick replies travel in the compatible format and render in the recipient language', async () => {
  const reply = 'Bin gleich da. <5 min & anrufen: ja';
  const chatText = `⚡ Schnellantwort: ${reply}`;
  const reason = `Schnellantwort: ${reply}`;
  for (const [from, to, room] of [['de', 'en', false], ['en', 'de', true]]) {
    const sender = loadTranslations(from);
    const recipient = loadTranslations(to);
    const sent = {};
    const peerId = room ? 'room_partner' : 'station_a';
    sender.ChatAssistantCard.prototype._sendQuickReply.call({
      _call: { peerId, is_room: room },
      _audioSynth: { stop() {} },
      _signaling: {
        sendChatMessage(id, text) { assert.equal(id, peerId); sent.text = text; },
        async sendReject(id, value) { assert.equal(id, peerId); sent.reason = value; },
      },
      _roomClient: {
        sendSignal(type, payload) { sent[type] = payload; },
      },
      _addCallHistory() {},
      _terminateCall() {},
    }, reply);

    assert.equal(room ? sent.CHAT.text : sent.text, chatText);
    assert.equal(room ? sent.REJECT.reason : sent.reason, reason);
    const chat = new recipient.ChatOverlay();
    chat.activate(peerId);
    const previews = [];
    const card = {
      _chatContact: ({ id }) => id,
      _stations: [],
      _chat: chat,
      _setChatActivity() {},
      _updateChatList() {},
      _noteIncomingChat(_id, _name, text) { previews.push(text); },
    };
    const receive = (text, meta) => recipient.ChatAssistantCard.prototype._receiveChatMessage.call(
      card, { sender_id: peerId, sender_name: 'Station A', text, meta },
    );

    await receive(room ? sent.CHAT.text : sent.text);
    await receive('⚡ Schnellantwort: Push vom Handy');
    await receive('⚡ Quick reply: Older English card');
    await receive('⚡ Schnellantwort: Ordinary text', { mid: 'normal123' });
    const label = to === 'en' ? 'Quick reply' : 'Schnellantwort';
    assert.deepEqual(previews, [
      `⚡ ${label}: ${reply}`,
      `⚡ ${label}: Push vom Handy`,
      `⚡ ${label}: Older English card`,
      '⚡ Schnellantwort: Ordinary text',
    ]);
    const rendered = [...renderChat(chat).matchAll(/<div class="chat-text">([^<]+)<\/div>/g)];
    assert.deepEqual(rendered.map(([, text]) => text), previews.map(recipient.caEscape));
    assert.equal(chat._messages[0].text, chatText);
    assert.equal(recipient.caRejectText(reason), `${label}:\n${reply}`);
  }
});

test('a reply to an own message shows You locally and transmits the station name', async () => {
  const english = loadTranslations('en');
  const german = loadTranslations('de');
  const sender = english.ChatAssistantCard.prototype;
  const chat = new english.ChatOverlay();
  const original = chat.addMessage('Ich', 'First line', null, true, 'intercom', null, 'station_b', { mid: 'original123' });
  let delivered;
  const card = {
    _chat: chat,
    _stationName: 'Station A',
    _myLabel: 'Station A (Test)',
    _shownName: sender._shownName,
    _escape: english.caEscape,
    _uiRoot: () => null,
    _renderReplyBar() {},
    _chatTarget: () => ({ id: 'station_b', direct: true }),
    _clearChatReply() { this._chatReply = null; },
    _updateChatList() {},
    _deliverChatPayload(payload) { delivered = payload; },
  };
  await sender._chatMessageAction.call(card, 'reply', original);
  assert.match(sender._replyBarInner.call(card), /<b>You<\/b><span>First line<\/span>/);
  sender._sendChatMessage.call(card, 'Follow-up');
  assert.deepEqual({ ...delivered.reply }, { mid: 'original123', name: 'Station A (Test)', text: 'First line' });

  const received = new german.ChatOverlay();
  received.activate('station_a');
  const receiver = {
    _chatContact: ({ id }) => id,
    _chat: received,
    _setChatActivity() {},
    _updateChatList() {},
    _noteIncomingChat() {},
  };
  const receive = (text, meta) => german.ChatAssistantCard.prototype._receiveChatMessage.call(
    receiver, { sender_id: 'station_a', sender_name: 'Station A (Test)', text, meta, direct: true },
  );
  // The actual author is available from the payload even if the original is absent.
  await receive(delivered.text, delivered);
  assert.match(renderChat(received), /<b>Station A \(Test\)<\/b><span>First line<\/span>/);
  // A legacy self-label can be resolved when the original is available.
  await receive('First line', { mid: 'original123' });
  await receive('Old follow-up', { reply: { ...delivered.reply, name: 'You' } });
  assert.doesNotMatch(renderChat(received), /<b>You<\/b>/);
});

test('transcription test dialog shows the raw recognition service name', async () => {
  const button = { dataset: { act: 'mic' }, classList: { add() {} } };
  const elements = new Map([
    ['[data-act="mic"]', button],
    ['.ca-txt-status', {}],
    ['.ca-txt-people', {}],
    ['.ca-txt-lines', {}],
    ['.ca-txt-input', { focus() {} }],
    ['[data-act="save"]', {}],
  ]);
  let click;
  const dialog = {
    querySelector: (selector) => elements.get(selector),
    addEventListener(event, handler) { if (event === 'click') click = handler; },
  };
  const { ChatAssistantCard, TranscriptionEngine } = loadTranslations('en', {
    document: { createElement: () => dialog },
    window: { AudioContext: class { state = 'running'; } },
    navigator: {
      language: 'en',
      mediaDevices: { getUserMedia: async () => ({ getAudioTracks: () => [{}] }) },
    },
    setInterval: () => 1,
  });
  TranscriptionEngine.prototype._startHa = async () => {};
  const root = { querySelector: () => ({}), appendChild() {} };
  const hass = {
    connection: {
      sendMessagePromise: async () => ({ available: true, engine_name: 'Local speech engine' }),
    },
  };
  await ChatAssistantCard.prototype._openTxTest.call({
    shadowRoot: root, _hass: hass, _config: { transcription: 'ha' },
  });
  await click({ target: { closest: (selector) => selector === '[data-act]' ? button : null } });
  await new Promise(setImmediate);
  assert.equal(elements.get('.ca-txt-status').textContent, 'Recognition: Local speech engine');
});

test('Help & contact links to the Matrix room and hides Discord in both languages', () => {
  const { ChatAssistantCard, caSetLang } = loadTranslations();
  const card = Object.create(ChatAssistantCard.prototype);
  for (const [language, title] of [['de', 'Matrix-Gruppe'], ['en', 'Matrix group']]) {
    caSetLang({ locale: { language } });
    const html = card._settingsTabHtml([]);
    const help = html.split('id="setPanel-help"')[1];
    assert.ok(help);
    const row = help.split('class="ca-set-row"').find(part => part.includes(title));
    assert.ok(row, title);
    assert.ok(row.includes('href="https://matrix.to/#/#chatassistant:matrix.org"'));
    assert.doesNotMatch(help, /discord/i);
  }
});

test('chat info reads and switches automatic translation in German and English', async () => {
  const { ChatAssistantMessenger, caSetLang } = loadTranslations();
  const card = Object.create(ChatAssistantMessenger.prototype);
  const details = { querySelector: () => null };
  const pane = { querySelector: (selector) => selector === '.g-info' ? details : {} };
  card.shadowRoot = { querySelector: () => pane };
  card._chatAvatar = () => '';
  card._modules = [];
  const info = card._chatInfo = { chat: { module: 'telegram', id: 42 }, kind: 'info' };
  const requests = [];
  card._hass = {
    user: { is_admin: true },
    callWS: async (request) => {
      requests.push({ ...request });
      return { auto: request.auto ?? true };
    },
  };
  card._tl = { enabled: true, auto: true };
  await card._syncChatAuto(info);
  assert.match(details.innerHTML, /Automatisch übersetzen: an/);
  caSetLang({ locale: { language: 'en' } });
  await card._syncChatAuto(info, false);
  assert.match(details.innerHTML, /Translate automatically: off/);
  const read = { type: 'chatassistant/translate/chat_auto', module: 'telegram', chat_id: '42' };
  assert.deepEqual(requests, [read, { ...read, auto: false }]);
  for (const [enabled, auto, admin] of [[false, true, true], [true, false, true], [true, true, false]]) {
    card._tl = { enabled, auto };
    card._hass.user.is_admin = admin;
    await card._syncChatAuto(info);
    card._renderChatInfo();
    assert.doesNotMatch(details.innerHTML, /data-g="chat-auto"/);
  }
  assert.equal(requests.length, 2);
});

test('only translated captions carry the experimental badge in the current language', () => {
  const { TranscriptionEngine, caSetLang } = loadTranslations();
  const engine = Object.create(TranscriptionEngine.prototype);
  const line = { sender: 'Peer', text: 'Hello', final: true };
  engine._lines = [line];
  const container = {};
  engine.renderSubtitles(container);
  assert.doesNotMatch(container.innerHTML, /--warning-color/);
  line.translation = 'Hallo';
  for (const [language, label] of [['de', 'Experimentell'], ['en', 'Experimental']]) {
    caSetLang({ locale: { language } });
    engine.renderSubtitles(container);
    assert.match(container.innerHTML, /--warning-color/);
    assert.ok(container.innerHTML.includes(`>${label}</small>`));
  }
});

test('bridge tabs mark only the family group and escape its accessible name', () => {
  const { ChatAssistantCard, caSetLang } = loadTranslations();
  const card = Object.create(ChatAssistantCard.prototype);
  card._rt = { state: {} };
  Object.assign(card, {
    _messengerAvailable: true,
    _bridges: [{ id: 'group', name: 'A & B' }],
    _unseenTranscriptCount: () => 0,
    _phoneEnabled: () => false,
    _statsAvailable: () => false,
    _xploraTabAvailable: () => false,
  });
  for (const [language, label] of [['de', 'Experimentell'], ['en', 'Experimental']]) {
    caSetLang({ locale: { language } });
    const html = card._homeTabs({ tabs: card._defaultTabs(), hidden: new Set() });
    assert.ok(html.includes(`aria-label="A &amp; B (${label})"`));
    assert.equal(html.split(`>${label}</small>`).length - 1, 1);
  }
});
