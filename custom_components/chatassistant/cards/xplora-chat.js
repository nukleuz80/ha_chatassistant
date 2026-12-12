/** Chat for one of the configured Xplora watches. */

const MAX_TEXT_LENGTH = 4096;
const MAX_PHRASE_LENGTH = 120;
const MAX_OWN_PHRASES = 10;
const MAX_MEDIA_BYTES = 1_500_000;
const CLOCK_TOLERANCE_MS = 15_000;
const ACTIVATION_CHECK_MS = 3000;
const ACTIVATION_WINDOW_MS = 60_000;
const METRICS = {
  battery: ['battery', 'mdi:battery', 'amber'],
  charging: ['charging', 'mdi:lightning-bolt-outline', 'amber'],
  state: ['connection', 'mdi:signal', 'teal'],
  step_day: ['stepsToday', 'mdi:shoe-print', 'blue'],
  last_update: ['lastUpdate', 'mdi:cloud-sync-outline', 'blue'],
};
const ENTITY_ICONS = {
  binary_sensor: 'mdi:checkbox-marked-circle-outline', button: 'mdi:gesture-tap-button',
  device_tracker: 'mdi:map-marker-outline', number: 'mdi:counter', select: 'mdi:form-dropdown',
  sensor: 'mdi:pulse', switch: 'mdi:toggle-switch-outline', update: 'mdi:package-up',
};

function canRecordVoice() {
  return !!(globalThis.MediaRecorder && navigator.mediaDevices?.getUserMedia);
}

async function prepareImage(file) {
  if (!file.type.startsWith('image/') || file.size > 12_000_000) throw new Error('image');
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    if (!image.naturalWidth || !image.naturalHeight) throw new Error('image');
    const scale = Math.min(1, 640 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext('2d', { alpha: false });
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.8));
  } finally {
    URL.revokeObjectURL(url);
  }
}

function blobBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',', 2)[1]);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

export class XploraChatController {
  constructor(callWS, onChange, now = Date.now) {
    this.callWS = callWS;
    this.onChange = onChange;
    this.now = now;
    this.autoOpenSingle = false;
    this.threads = [];
    this.rooms = new Map();
    this.selected = '';
    this.suggested = '';
    this.activating = '';
    this.awaitingSensor = '';
    this.activationError = false;
    this.loading = false;
    this.discoveryError = false;
  }

  get room() {
    return this.rooms.get(this.selected);
  }

  get suggestion() {
    return this.threads.find((thread) => thread.entity_id === this.suggested);
  }

  suggest(entityId) {
    this.suggested = entityId;
    if (this.awaitingSensor !== entityId) this.awaitingSensor = '';
    this.activationError = false;
    this.onChange();
  }

  command(action, fields = {}) {
    return this.callWS({ type: `chatassistant/xplora/${action}`, ...fields });
  }

  async open(preferred = this.awaitingSensor || this.selected) {
    if (this.loading) return;
    this.loading = true;
    this.discoveryError = false;
    this.onChange();
    try {
      const result = await this.command('threads');
      this.threads = result.threads;
    } catch {
      this.discoveryError = true;
    } finally {
      this.loading = false;
    }
    if (this.discoveryError) {
      this.onChange();
      return;
    }
    const requested = this.threads.find((thread) => thread.entity_id === preferred);
    const single = this.autoOpenSingle && !preferred && this.threads.length === 1 &&
      this.threads[0].status === 'ready' ? this.threads[0] : null;
    const target = requested || single;
    const suggestion = target || this.suggestion || this.threads[0];
    this.suggested = suggestion?.entity_id || '';
    if (target?.status === 'ready') {
      this.awaitingSensor = '';
      await this.select(target.entity_id);
      return;
    }
    if (!this.threads.some((thread) => thread.entity_id === this.selected && thread.status === 'ready')) {
      this.selected = '';
    }
    this.onChange();
  }

  async add() {
    const thread = this.suggestion;
    if (!thread || this.activating || this.loading) return;
    const entityId = thread.entity_id;
    if (thread.status === 'ready') {
      this.awaitingSensor = '';
      await this.select(entityId);
      return entityId;
    }
    if (thread.status !== 'disabled') return;

    this.activating = entityId;
    this.activationError = false;
    this.onChange();
    try {
      const result = await this.command('enable', { entity_id: entityId });
      if (!result.enabled) {
        this.activationError = true;
        return;
      }
      this.awaitingSensor = entityId;
      await this.open(entityId);
      return entityId;
    } catch {
      this.activationError = true;
    } finally {
      this.activating = '';
      this.onChange();
    }
  }

  async select(entityId) {
    const thread = this.threads.find((item) => item.entity_id === entityId && item.status === 'ready');
    if (!thread) {
      this.selected = '';
      this.onChange();
      return;
    }
    this.selected = entityId;
    if (!this.room) {
      this.rooms.set(entityId, {
        messages: [],
        pending: [],
        draft: '',
        refreshing: false,
        sending: false,
        refreshError: false,
        sendError: false,
      });
    }
    this.room.readOnly = thread.read_only === true;
    this.room.chatActions = thread.chat_actions === true && !this.room.readOnly;
    this.onChange();
    await Promise.all([this.refresh({ showCache: true }), this.loadPhrases(entityId, this.room)]);
  }

  setDraft(text) {
    if (this.room) this.room.draft = text;
  }

  async refresh({ showCache = false } = {}) {
    const entityId = this.selected;
    const room = this.room;
    if (!room || room.refreshing || room.sending) return;
    room.refreshing = true;
    room.refreshError = false;
    this.onChange();
    try {
      if (showCache || room.readOnly) {
        const cached = await this.command('messages', { entity_id: entityId });
        room.messages = cached.messages;
        this.onChange();
      }
      if (!room.readOnly) await this.fetchFresh(entityId, room);
    } catch {
      room.refreshError = true;
    } finally {
      room.refreshing = false;
      this.onChange();
    }
  }

  async fetchFresh(entityId, room) {
    const result = await this.command('messages', { entity_id: entityId, refresh: true });
    room.messages = result.messages;
    room.pending = room.pending.filter((pending, index, entries) => {
      const confirmed = room.messages.find((message) =>
        message.outgoing &&
        message.text === pending.text &&
        message.timestamp_ms >= pending.earliest &&
        !pending.knownIds.has(message.id),
      );
      if (!confirmed) return true;
      for (const other of entries.slice(index + 1)) other.knownIds.add(confirmed.id);
      return false;
    });
  }

  async loadPhrases(entityId, room, force = false) {
    if (!room?.chatActions || room.loadingPhrases || (!force && room.phrases)) return;
    room.loadingPhrases = true;
    try {
      const { phrases } = await this.command('phrases', { entity_id: entityId });
      room.phrases = Array.isArray(phrases) ? phrases.filter((text) => typeof text === 'string') : [];
      room.phrasesError = false;
    } catch {
      room.phrasesError = true;
    } finally {
      room.loadingPhrases = false;
      this.onChange();
    }
  }

  async send(quickText) {
    const entityId = this.selected;
    const room = this.room;
    const text = (quickText ?? room?.draft)?.trim();
    if (!room || !text || text.length > MAX_TEXT_LENGTH || room.readOnly || room.sending || room.refreshing) return;
    const originalDraft = room.draft;
    const pending = {
      text,
      earliest: this.now() - CLOCK_TOLERANCE_MS,
      knownIds: new Set(room.messages.map((message) => message.id)),
    };
    room.sending = true;
    room.sendError = false;
    this.onChange();
    try {
      const result = await this.command('send', { entity_id: entityId, text });
      if (!result.submitted) {
        room.sendError = true;
        return;
      }
      room.pending = [...room.pending, pending];
      if (quickText === undefined && room.draft === originalDraft) room.draft = '';
      this.onChange();
      room.refreshError = false;
      try {
        await this.fetchFresh(entityId, room);
      } catch {
        room.refreshError = true;
      }
    } catch {
      room.sendError = true;
    } finally {
      room.sending = false;
      this.onChange();
    }
  }

  async sendMedia(entityId, mimeType, content) {
    const room = this.room;
    if (entityId !== this.selected || !room?.chatActions || room.sending || room.refreshing) return false;
    room.sending = true;
    room.sendError = false;
    this.onChange();
    try {
      const result = await this.command('send_media', {
        entity_id: entityId, mime_type: mimeType, content_base64: content,
      });
      room.sendError = !result.submitted;
      if (result.submitted) {
        try {
          await this.fetchFresh(entityId, room);
        } catch {
          room.refreshError = true;
        }
      }
      return result.submitted === true;
    } catch (error) {
      room.sendError = error?.code === 'xplora_audio_encoder' ? 'audio' : true;
      return false;
    } finally {
      room.sending = false;
      this.onChange();
    }
  }
}

if (globalThis.customElements && !customElements.get('chatassistant-xplora-chat')) {
  class ChatAssistantXploraChat extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: 'open' });
      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; color: var(--primary-text-color); }
          [hidden] { display: none !important; }
          header, form { display: flex; align-items: end; gap: .75rem; }
          header { flex-wrap: wrap; }
          header label { flex: 1 1 12rem; min-inline-size: 0; }
          .watch-label { display: block; margin-block-end: .375rem; font-size: .875rem; font-weight: 600; }
          button, textarea, select {
            box-sizing: border-box;
            min-block-size: 44px;
            padding: .5rem .75rem;
            border: 1px solid var(--divider-color);
            border-radius: .75rem;
            background: var(--card-background-color);
            color: inherit;
            font: inherit;
          }
          select { inline-size: 100%; }
          textarea { flex: 1; min-inline-size: 0; resize: vertical; }
          button:not(:disabled) { cursor: pointer; }
          button:not(:disabled):hover { filter: brightness(.92); }
          button:disabled { opacity: .6; }
          button[type=submit] {
            color: var(--text-primary-color);
            background: var(--primary-color);
            border-color: transparent;
            font-weight: 600;
          }
          :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
          .watch-tabs {
            display: flex; margin-block: .875rem .5rem; gap: .25rem;
            border-bottom: 1px solid var(--divider-color);
          }
          .watch-tabs button {
            display: inline-flex; gap: .375rem; align-items: center; justify-content: center;
            padding-inline: clamp(.45rem, 3vw, 1rem); border: 0; border-bottom: 2px solid transparent;
            border-radius: .5rem .5rem 0 0; background: transparent;
          }
          .watch-tabs [aria-selected=true] {
            background: color-mix(in srgb, var(--primary-color) 12%, transparent);
            border-bottom-color: var(--primary-color); font-weight: 650;
          }
          .stats-summary { margin: .875rem 0; }
          .stats-summary strong { display: block; font-size: 1.15rem; }
          .stats-summary span { color: var(--secondary-text-color); overflow-wrap: anywhere; }
          .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 10rem), 1fr)); gap: .625rem; }
          .stats-grid button {
            display: grid; gap: .375rem; justify-items: start; align-content: start; min-inline-size: 0;
            text-align: start; border-radius: .875rem; padding: .875rem; overflow-wrap: anywhere;
            --metric-color: var(--primary-color);
          }
          .stats-grid .featured { min-block-size: 8rem; }
          .stats-grid .featured strong { font-size: 1.25rem; }
          .stats-grid [data-tone=teal] { --metric-color: var(--success-color, #2c8a77); }
          .stats-grid [data-tone=amber] { --metric-color: var(--warning-color, #b67716); }
          .stats-grid [data-tone=low] { --metric-color: var(--error-color, #c44); }
          .stats-grid ha-icon {
            --mdc-icon-size: 20px; color: var(--metric-color); border-radius: .625rem;
            padding: .35rem; background: color-mix(in srgb, var(--metric-color) 16%, transparent);
          }
          .stats-grid span, .stats-grid small { color: var(--secondary-text-color); }
          .stats-grid meter { inline-size: 100%; block-size: .75rem; accent-color: var(--metric-color); }
          .other-heading { font-size: 1rem; margin-block: 1.125rem .625rem; }
          .map-toolbar {
            display: flex; flex-wrap: wrap; align-items: end; gap: .625rem;
            margin-block: .875rem .625rem;
          }
          .map-toolbar label { min-inline-size: 0; }
          .map-toolbar span { display: block; margin-block-end: .25rem; font-size: .875rem; }
          .map-summary { color: var(--secondary-text-color); line-height: 1.5; margin-block: .5rem .75rem; }
          .map-summary:empty { display: none; }
          .map-body { overflow: hidden; border-radius: 1rem; }
          .map-body ha-map { display: block; block-size: clamp(18rem, 52dvh, 39rem); }
          ol {
            display: flex;
            flex-direction: column;
            gap: .625rem;
            block-size: clamp(14rem, 50vh, 34rem);
            overflow: auto;
            padding: clamp(.625rem, 2vw, 1.25rem);
            margin: .75rem 0 0;
            list-style: none;
            border: 1px solid var(--divider-color);
            border-radius: 1rem;
            background: var(--secondary-background-color, var(--card-background-color));
          }
          form { padding-block-start: .75rem; }
          .chat-tools, .phrase-list, .phrase-editor, .attachment { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
          .phrase-panel { margin-block-start: .75rem; }
          .phrase-list { margin-block: .5rem; }
          .phrase-list button { max-inline-size: 100%; overflow-wrap: anywhere; }
          .phrase-editor input { min-block-size: 44px; min-inline-size: 0; flex: 1 1 12rem; font: inherit; }
          .phrase-editor details { inline-size: 100%; }
          .attachment { margin-block-start: .75rem; }
          .attachment img { max-inline-size: min(12rem, 70%); max-block-size: 10rem; border-radius: .75rem; }
          .attachment audio { max-inline-size: 100%; }
          li {
            align-self: flex-start;
            max-inline-size: min(80%, 48ch);
            padding: .625rem .875rem;
            border-radius: 1rem 1rem 1rem .25rem;
            background: var(--card-background-color);
            line-height: 1.45;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
          }
          li.outgoing {
            align-self: flex-end;
            border-radius: 1rem 1rem .25rem 1rem;
            background: var(--primary-color);
            color: var(--text-primary-color);
          }
          li.pending { border: 1px dashed currentColor; }
          li img { display: block; max-inline-size: 100%; max-block-size: 16rem; border-radius: .625rem; }
          li audio { display: block; inline-size: min(16rem, 65vw); max-inline-size: 100%; }
          li small, li time {
            display: block;
            margin-block-start: .25rem;
            font-size: .75rem;
            text-align: end;
          }
          .direction { position: absolute; inline-size: 1px; block-size: 1px; overflow: hidden; clip-path: inset(50%); }
          [role=status] { color: var(--secondary-text-color); margin: .5rem 0; }
          [role=status]:empty { margin: 0; }
          @media (max-width: 420px) {
            header { gap: .5rem; }
            header label { flex-basis: 100%; }
            li { max-inline-size: 88%; }
          }
        </style>
        <header>
          <label><span class="watch-label"></span><select></select></label>
          <button type="button" class="add" hidden></button>
          <button type="button" class="refresh"></button>
        </header>
        <div class="watch-tabs" role="tablist">
          <button type="button" id="watch-chat-tab" role="tab" aria-controls="watch-chat">
            <ha-icon icon="mdi:chat-outline" aria-hidden="true"></ha-icon><span></span>
          </button>
          <button type="button" id="watch-stats-tab" role="tab" aria-controls="watch-stats">
            <ha-icon icon="mdi:chart-box-outline" aria-hidden="true"></ha-icon><span></span>
          </button>
          <button type="button" id="watch-map-tab" role="tab" aria-controls="watch-map">
            <ha-icon icon="mdi:map-outline" aria-hidden="true"></ha-icon><span></span>
          </button>
        </div>
        <div id="watch-chat" role="tabpanel" aria-labelledby="watch-chat-tab">
        <p role="status"></p>
        <ol tabindex="0" role="log" aria-live="polite" aria-relevant="additions"></ol>
        <section class="phrase-panel" hidden>
          <div class="phrase-list"></div>
          <details>
            <summary></summary>
            <div class="phrase-editor">
              <input type="text" maxlength="${MAX_PHRASE_LENGTH}">
              <button type="button" class="save-phrase"></button>
            </div>
            <div class="own-phrases phrase-list"></div>
          </details>
        </section>
        <div class="chat-tools" hidden>
          <button type="button" class="pick-image"></button>
          <input type="file" accept="image/*" hidden>
          <button type="button" class="record-voice"><ha-icon icon="mdi:microphone" aria-hidden="true"></ha-icon> <span></span></button>
          <button type="button" class="pick-audio"></button>
          <input type="file" class="audio-file" accept="audio/mp4,audio/m4a,audio/x-m4a,audio/webm,audio/ogg,.m4a,.mp4,.webm,.ogg" hidden>
        </div>
        <div class="attachment" hidden></div>
        <form>
          <textarea rows="2" maxlength="${MAX_TEXT_LENGTH}"></textarea>
          <button type="submit"></button>
        </form>
        </div>
        <div id="watch-stats" role="tabpanel" aria-labelledby="watch-stats-tab" hidden>
          <div class="stats-summary"></div>
          <p role="status"></p>
          <div class="stats-grid highlights"></div>
          <h3 class="other-heading"></h3>
          <div class="stats-grid other-entities"></div>
        </div>
        <div id="watch-map" role="tabpanel" aria-labelledby="watch-map-tab" hidden>
          <div class="map-toolbar" hidden>
            <label><span></span><select></select></label>
          </div>
          <p role="status"></p>
          <p class="map-summary"></p>
          <div class="map-body"></div>
        </div>`;
      this.watch = this.shadowRoot.querySelector('select');
      this.refreshButton = this.shadowRoot.querySelector('.refresh');
      this.addButton = this.shadowRoot.querySelector('.add');
      this.tabs = this.shadowRoot.querySelector('.watch-tabs');
      this.chatTab = this.shadowRoot.getElementById('watch-chat-tab');
      this.statsTab = this.shadowRoot.getElementById('watch-stats-tab');
      this.mapTab = this.shadowRoot.getElementById('watch-map-tab');
      this.chatPanel = this.shadowRoot.getElementById('watch-chat');
      this.statsPanel = this.shadowRoot.getElementById('watch-stats');
      this.mapPanel = this.shadowRoot.getElementById('watch-map');
      this.tabPanels = new Map([
        ['chat', [this.chatTab, this.chatPanel]],
        ['stats', [this.statsTab, this.statsPanel]],
        ['map', [this.mapTab, this.mapPanel]],
      ]);
      this.mapDate = this.mapPanel.querySelector('select');
      this.mapBody = this.mapPanel.querySelector('.map-body');
      this.mapStatus = this.mapPanel.querySelector('[role=status]');
      this.mapSummary = this.mapPanel.querySelector('.map-summary');
      this.status = this.chatPanel.querySelector('[role=status]');
      this.statsStatus = this.statsPanel.querySelector('[role=status]');
      this.activeTab = 'chat';
      this.history = this.shadowRoot.querySelector('ol');
      this.input = this.shadowRoot.querySelector('textarea');
      this.form = this.shadowRoot.querySelector('form');
      this.sendButton = this.form.querySelector('button');
      this.phrasePanel = this.shadowRoot.querySelector('.phrase-panel');
      this.phraseList = this.phrasePanel.querySelector('.phrase-list');
      this.ownList = this.phrasePanel.querySelector('.own-phrases');
      this.phraseInput = this.phrasePanel.querySelector('input');
      this.savePhrase = this.phrasePanel.querySelector('.save-phrase');
      this.chatTools = this.shadowRoot.querySelector('.chat-tools');
      this.pickImage = this.chatTools.querySelector('.pick-image');
      this.fileInput = this.chatTools.querySelector('input');
      this.voiceButton = this.chatTools.querySelector('.record-voice');
      this.pickAudio = this.chatTools.querySelector('.pick-audio');
      this.audioInput = this.chatTools.querySelector('.audio-file');
      this.attachmentSlot = this.shadowRoot.querySelector('.attachment');
      this.mediaQueue = Promise.resolve();
      this.mediaObserver = new IntersectionObserver((entries) => {
        for (const { target, isIntersecting } of entries) {
          if (!isIntersecting) continue;
          this.mediaObserver.unobserve(target);
          target.click();
        }
      }, { root: this.history });
      this.savePhrase.addEventListener('click', () => this.storePhrase());
      this.phraseInput.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && !event.isComposing) {
          event.preventDefault();
          this.storePhrase();
        }
      });
      this.pickImage.addEventListener('click', () => this.fileInput.click());
      this.fileInput.addEventListener('change', () => {
        const file = this.fileInput.files[0];
        this.fileInput.value = '';
        if (file) void this.attachImage(file);
      });
      this.voiceButton.addEventListener('click', () => {
        if (this.recording?.recorder) this.stopRecording();
        else if (!this.recording) void this.recordVoice();
      });
      this.pickAudio.addEventListener('click', () => this.audioInput.click());
      this.audioInput.addEventListener('change', () => {
        const file = this.audioInput.files[0];
        this.audioInput.value = '';
        const { room, selected } = this.controller;
        if (!file || !room?.chatActions || this.recording || this.preparing) return;
        const audioTypes = { m4a: 'audio/mp4', mp4: 'audio/mp4', ogg: 'audio/ogg', webm: 'audio/webm' };
        const type = audioTypes[file.name.split('.').pop()?.toLowerCase()];
        if (type && file.size > 0 && file.size <= MAX_MEDIA_BYTES) {
          room.sendError = '';
          this.setAttachment(selected, new Blob([file], { type }));
        } else {
          room.sendError = 'audio_file';
        }
        this.render();
      });
      this.watch.addEventListener('change', () => this.controller.suggest(this.watch.value));
      for (const [tab, [button]] of this.tabPanels) {
        button.addEventListener('click', () => this.showWatchTab(tab));
      }
      this.mapDate.addEventListener('change', () => void this.loadMovement(this.mapDate.value));
      this.tabs.addEventListener('keydown', (event) => {
        const key = event.key;
        if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(key) || this.statsTab.disabled) return;
        event.preventDefault();
        const tabs = [...this.tabPanels.keys()];
        const current = tabs.indexOf(this.activeTab);
        const offset = key === 'ArrowLeft' ? -1 : 1;
        const tab = key === 'Home' ? tabs[0] : key === 'End' ? tabs.at(-1) :
          tabs[(current + offset + tabs.length) % tabs.length];
        this.showWatchTab(tab);
        this.tabPanels.get(tab)[0].focus();
      });
      this.addButton.addEventListener('click', async () => {
        const entityId = await this.controller.add();
        if (!entityId) return;
        this.onAdd?.(entityId);
        this.activationDeadline = Date.now() + ACTIVATION_WINDOW_MS;
        this.scheduleActivationCheck();
      });
      this.refreshButton.addEventListener('click', () => {
        if (this.activeTab === 'map') {
          void this.loadMovement(this.movement?.day);
          return;
        }
        if (this.activeTab === 'stats') {
          void this.loadOverview();
          return;
        }
        const { room, awaitingSensor } = this.controller;
        if (room && !awaitingSensor) {
          void this.controller.refresh();
          void this.controller.loadPhrases(this.controller.selected, room, true);
        }
        else void this.controller.open();
      });
      this.input.addEventListener('input', () => {
        this.controller.setDraft(this.input.value);
        this.updateSendButton();
      });
      this.form.addEventListener('submit', (event) => {
        event.preventDefault();
        if (this.attachment) void this.sendAttachment();
        else void this.controller.send();
      });
    }

    connectedCallback() {
      clearTimeout(this.detachTimer);
      this.scheduleActivationCheck();
    }

    disconnectedCallback() {
      clearTimeout(this.activationTimer);
      this.activationTimer = null;
      this.detachTimer = setTimeout(() => {
        this.stopRecording(true);
        this.clearAttachment();
        this.mediaObserver.disconnect();
        this.history.replaceChildren();
        this.renderedMessages = null;
        this.renderedMedia = null;
        this.overview = null;
        this.clearMovement();
      }, 0);
    }

    scheduleActivationCheck() {
      if (
        !this.isConnected || this.activationTimer || !this.controller?.awaitingSensor ||
        this.controller.loading || this.controller.activating || !this.activationDeadline || Date.now() >= this.activationDeadline
      ) return;
      this.activationTimer = setTimeout(async () => {
        this.activationTimer = null;
        if (this.controller.awaitingSensor) await this.controller.open();
        this.scheduleActivationCheck();
      }, ACTIVATION_CHECK_MS);
    }

    /** Mount with the parent card's localized labels and authenticated connection. */
    configure({ callWS, texts, locale, preferredEntityId, onAdd, phraseStore, formatEntity, getHass, autoOpenSingle = false }) {
      this.texts = texts;
      this.onAdd = onAdd;
      this.phraseStore = phraseStore;
      this.formatEntity = formatEntity;
      this.getHass = getHass;
      if (!this.times || locale !== this.locale) {
        this.locale = locale;
        this.times = new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' });
        this.numbers = new Intl.NumberFormat(locale);
        this.renderedMessages = null;
      }
      this.shadowRoot.querySelector('.watch-label').textContent = texts.watch;
      this.refreshButton.textContent = texts.refresh;
      this.tabs.setAttribute('aria-label', texts.watch);
      this.chatTab.querySelector('span').textContent = texts.chatTab;
      this.statsTab.querySelector('span').textContent = texts.statsTab;
      this.mapTab.querySelector('span').textContent = texts.mapTab;
      this.mapPanel.querySelector('label span').textContent = texts.mapDay;
      this.statsPanel.querySelector('.other-heading').textContent = texts.otherEntities;
      this.history.setAttribute('aria-label', texts.history);
      this.input.setAttribute('aria-label', texts.draft);
      this.sendButton.textContent = texts.send;
      this.phrasePanel.querySelector('summary').textContent = texts.editPhrases;
      this.phraseInput.setAttribute('aria-label', texts.newPhrase);
      this.phraseInput.placeholder = texts.newPhrase;
      this.savePhrase.textContent = texts.addPhrase;
      this.pickImage.textContent = texts.pickImage;
      const firstOpen = !this.controller;
      this.controller ||= new XploraChatController(callWS, () => this.render());
      this.controller.callWS = callWS;
      this.controller.autoOpenSingle = autoOpenSingle;
      if (firstOpen) return this.controller.open(preferredEntityId);
      this.render();
      return Promise.resolve();
    }

    updateSendButton() {
      const room = this.controller.room;
      this.sendButton.disabled = !room || !(room.draft.trim() || this.attachment) ||
        this.controller.suggested !== this.controller.selected ||
        room.sending || room.refreshing || !!this.recording || !!this.preparing;
    }

    ownPhrases() {
      return this.phraseStore?.read(this.controller.selected) || [];
    }

    storePhrase() {
      const { room, selected } = this.controller;
      const current = this.ownPhrases();
      const value = this.phraseInput.value.trim();
      if (!this.phraseStore || !room || room.readOnly || !value || value.length > MAX_PHRASE_LENGTH ||
          current.length >= MAX_OWN_PHRASES || current.includes(value)) return;
      this.phraseStore.write(selected, [...current, value]);
      this.phraseInput.value = '';
      this.render();
    }

    renderPhrases(room, blocked) {
      this.phrasePanel.hidden = !room || room.readOnly;
      if (this.phrasePanel.hidden) return;
      const own = this.ownPhrases();
      const options = [...new Set([...(room.phrases || []), ...own, ...(this.texts.defaultPhrases || [])])];
      this.phraseList.replaceChildren(...options.map((phrase) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = phrase;
        button.disabled = blocked;
        button.onclick = () => void this.controller.send(phrase);
        return button;
      }));
      this.savePhrase.disabled = own.length >= MAX_OWN_PHRASES;
      this.ownList.replaceChildren(...own.map((phrase) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = this.texts.removePhrase(phrase);
        button.onclick = () => {
          this.phraseStore.write(this.controller.selected, own.filter((value) => value !== phrase));
          this.render();
        };
        return button;
      }));
    }

    clearAttachment() {
      if (this.attachment) URL.revokeObjectURL(this.attachment.url);
      this.attachment = null;
      this.attachmentSlot.replaceChildren();
    }

    setAttachment(entityId, blob) {
      if (!blob?.size || blob.size > MAX_MEDIA_BYTES) throw new Error('attachment');
      if (this.controller.selected !== entityId || !this.isConnected) return;
      this.clearAttachment();
      const url = URL.createObjectURL(blob);
      this.attachment = { entityId, blob, url };
      const preview = document.createElement(blob.type === 'image/jpeg' ? 'img' : 'audio');
      if (preview.localName === 'img') preview.alt = this.texts.imagePreview;
      else preview.controls = true;
      preview.src = url;
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = this.texts.removeAttachment;
      remove.onclick = () => {
        this.clearAttachment();
        this.render();
      };
      this.attachmentSlot.replaceChildren(preview, remove);
    }

    async attachImage(file) {
      const { selected, room } = this.controller;
      if (!room?.chatActions || this.preparing || this.recording) return;
      this.preparing = true;
      room.sendError = false;
      this.render();
      try {
        this.setAttachment(selected, await prepareImage(file));
      } catch {
        room.sendError = true;
      } finally {
        this.preparing = false;
        this.render();
      }
    }

    async recordVoice() {
      const { selected, room } = this.controller;
      if (!room?.chatActions || this.recording || this.preparing) return;
      if (!canRecordVoice()) {
        room.sendError = globalThis.isSecureContext ? 'microphone_unsupported' : 'microphone_https';
        this.render();
        return;
      }
      const recording = { entityId: selected, chunks: [] };
      this.recording = recording;
      room.sendError = false;
      this.render();
      try {
        recording.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (this.recording !== recording || !this.isConnected || selected !== this.controller.selected) {
          recording.stream.getTracks().forEach((track) => track.stop());
          return;
        }
        const mimeType = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4']
          .find((type) => MediaRecorder.isTypeSupported(type));
        if (!mimeType) throw new Error('audio');
        const recorder = new MediaRecorder(recording.stream, { mimeType });
        recording.recorder = recorder;
        recorder.ondataavailable = (event) => {
          if (event.data.size) recording.chunks.push(event.data);
        };
        recorder.onerror = () => {
          room.sendError = 'recording';
          this.stopRecording(true);
          this.render();
        };
        recorder.onstop = () => {
          if (this.recording !== recording) return;
          this.stopRecording(true);
          try {
            this.setAttachment(selected, new Blob(recording.chunks, { type: mimeType.split(';', 1)[0] }));
          } catch {
            room.sendError = 'recording';
          }
          this.render();
        };
        recorder.start();
        recording.timer = setTimeout(() => this.stopRecording(), 15_000);
        this.render();
      } catch (error) {
        if (this.recording !== recording) return;
        this.stopRecording(true);
        room.sendError = error.name === 'NotAllowedError' ? 'microphone_denied' : 'recording';
        this.render();
      }
    }

    stopRecording(cancel = false) {
      const active = this.recording;
      if (!active) return;
      clearTimeout(active.timer);
      if (cancel) this.recording = null;
      if (active.recorder?.state === 'recording') active.recorder.stop();
      active.stream?.getTracks().forEach((track) => track.stop());
    }

    async sendAttachment() {
      const attachment = this.attachment;
      const room = this.controller.room;
      if (!attachment || !room?.chatActions || this.preparing || this.recording) return;
      this.preparing = true;
      this.render();
      try {
        const content = await blobBase64(attachment.blob);
        if (this.attachment !== attachment) return;
        const sent = await this.controller.sendMedia(attachment.entityId, attachment.blob.type, content);
        if (sent && this.attachment === attachment) this.clearAttachment();
      } catch {
        room.sendError = true;
      } finally {
        this.preparing = false;
        this.render();
      }
    }

    render() {
      const {
        threads, selected, suggested, suggestion, room, loading, discoveryError,
        activating, awaitingSensor, activationError,
      } = this.controller;
      const t = this.texts;
      if (this.renderedThreads !== threads) {
        this.watch.replaceChildren(...threads.map((thread) => new Option(
          thread.model && thread.model !== thread.name ? `${thread.name} · ${thread.model}` : thread.name,
          thread.entity_id,
        )));
        this.renderedThreads = threads;
      }
      this.watch.value = suggested;
      this.watch.disabled = loading || !!activating || !threads.length;
      this.addButton.hidden = !suggestion || suggested === selected;
      this.addButton.textContent = suggestion?.status === 'disabled' ? t.enableAndAdd : t.add;
      this.addButton.disabled = loading || !!activating || suggestion?.status === 'unavailable';
      const canShowStats = !!room && selected === suggested;
      this.statsTab.disabled = !canShowStats;
      this.mapTab.disabled = !canShowStats;
      if (!canShowStats) {
        this.activeTab = 'chat';
        if (this.movement) this.clearMovement();
      }
      for (const [tab, [button, panel]] of this.tabPanels) {
        const active = this.activeTab === tab;
        panel.hidden = !active;
        button.setAttribute('aria-selected', String(active));
        button.tabIndex = active ? 0 : -1;
      }
      const updating = {
        chat: room?.refreshing || room?.sending, stats: this.overview?.loading, map: this.movement?.loading,
      };
      this.refreshButton.disabled = loading || !!activating || !!updating[this.activeTab];
      this.history.hidden = !room;
      this.form.hidden = !room || room.readOnly;
      if (this.recording && this.recording.entityId !== selected) this.stopRecording(true);
      if (this.attachment && this.attachment.entityId !== selected) this.clearAttachment();
      const blocked = suggested !== selected || !!(room?.sending || room?.refreshing || this.preparing || this.recording);
      this.renderPhrases(room, blocked);
      this.chatTools.hidden = !room?.chatActions;
      this.pickImage.disabled = blocked;
      this.voiceButton.disabled = blocked && !this.recording?.recorder;
      this.voiceButton.querySelector('ha-icon').setAttribute('icon', this.recording ? 'mdi:stop' : 'mdi:microphone');
      this.voiceButton.querySelector('span').textContent = this.recording ? t.stopVoice : t.recordVoice;
      this.pickAudio.hidden = canRecordVoice() && !['microphone_denied', 'recording', 'audio_file'].includes(room?.sendError);
      this.pickAudio.disabled = blocked;
      this.pickAudio.textContent = t.pickAudio;
      this.attachmentSlot.hidden = !this.attachment;
      if (this.input.value !== (room?.draft || '')) this.input.value = room?.draft || '';
      this.updateSendButton();

      let status = '';
      if (loading || room?.refreshing || activating) status = t.loading;
      else if (activationError) status = t.activationFailed;
      else if (room?.sending) status = t.sending;
      else if (room?.sendError === 'audio') status = t.audioEncoder;
      else if (room?.sendError === 'recording') status = t.recordingFailed;
      else if (room?.sendError === 'microphone_https') status = t.microphoneHttps;
      else if (room?.sendError === 'microphone_unsupported') status = t.microphoneUnsupported;
      else if (room?.sendError === 'microphone_denied') status = t.microphoneDenied;
      else if (room?.sendError === 'audio_file') status = t.audioFileFailed;
      else if (room?.sendError) status = t.sendFailed;
      else if (discoveryError || room?.refreshError) status = t.refreshFailed;
      else if (room?.phrasesError) status = t.phrasesFailed;
      else if (awaitingSensor && suggested === awaitingSensor) status = t.activationPending;
      else if (suggestion?.status === 'unavailable' && suggested !== selected) status = t.watchUnavailable;
      else if (suggestion && suggested !== selected) status = t.watchFound;
      else if (!room) status = t.noWatches;
      else if (!room.messages.length && !room.pending.length) status = t.empty;
      this.status.textContent = status;
      this.scheduleActivationCheck();

      const messages = room?.messages || [];
      const pending = room?.pending || [];
      if (this.renderedMessages === messages && this.renderedPending === pending) return;
      const atEnd = this.history.scrollHeight - this.history.scrollTop - this.history.clientHeight < 48;
      const newRoom = this.renderedRoom !== room;
      const oldTop = this.history.scrollTop;
      this.mediaObserver.disconnect();
      const previous = newRoom ? null : this.renderedMedia;
      this.renderedMedia = new Map();
      this.history.replaceChildren(
        ...messages.map((message) => {
          const bubble = (message.kind && previous?.get(message.id)) || this.bubble(message, false);
          if (message.kind) this.renderedMedia.set(message.id, bubble);
          return bubble;
        }),
        ...pending.map((message) => this.bubble({ ...message, outgoing: true }, true)),
      );
      this.history.scrollTop = newRoom || atEnd ? this.history.scrollHeight : oldTop;
      this.renderedMessages = messages;
      this.renderedPending = pending;
      this.renderedRoom = room;
      for (const button of this.history.querySelectorAll('.load-media[data-auto]')) {
        this.mediaObserver.observe(button);
      }
    }

    showWatchTab(tab) {
      if (tab === this.activeTab || this.tabPanels.get(tab)[0].disabled) return;
      this.activeTab = tab;
      if (tab !== 'chat') {
        this.stopRecording();
        for (const player of this.chatPanel.querySelectorAll('audio')) player.pause();
      }
      if (tab === 'stats') {
        this.clearMovement();
        void this.loadOverview();
      } else if (tab === 'map') {
        void this.loadMovement();
      } else {
        this.clearMovement();
        this.render();
      }
    }

    clearMovement() {
      this.movement = null;
      this.mapBody.replaceChildren();
      this.mapSummary.textContent = '';
      this.mapDate.closest('.map-toolbar').hidden = true;
    }

    async loadMovement(day) {
      const { selected, suggested } = this.controller;
      if (!selected || selected !== suggested) return;
      const move = { day, loading: true };
      this.movement = move;
      const stale = () => this.movement !== move || this.controller.selected !== selected || this.activeTab !== 'map';
      this.mapStatus.textContent = this.texts.loading;
      this.mapBody.replaceChildren();
      this.mapSummary.textContent = '';
      this.render();
      try {
        const data = await this.controller.command('movement', {
          entity_id: selected, ...(day ? { day } : {}),
        });
        if (stale()) return;
        move.day = data.day;
        this.renderMovementLabels(data);
        if (!data.points.length && !data.fix) {
          this.mapStatus.textContent = this.texts.mapEmpty;
          return;
        }
        const { buildMovementMap } = await import('./xplora-map.js' + new URL(import.meta.url).search);
        if (stale()) return;
        const watch = this.controller.threads.find((thread) => thread.entity_id === selected);
        const label = data.day === data.today ? this.texts.mapLatest : this.texts.mapLastOfDay;
        const map = await buildMovementMap(data, this.getHass?.(), watch?.name || this.texts.mapTab, label);
        if (stale()) return;
        this.mapStatus.textContent = map ? '' : this.texts.mapUnavailable;
        if (map) this.mapBody.replaceChildren(map);
      } catch (error) {
        if (stale()) return;
        this.mapStatus.textContent = {
          unauthorized: this.texts.mapDenied, not_found: this.texts.mapNoAccess,
        }[error?.code] || this.texts.mapFailed;
      } finally {
        move.loading = false;
        if (!stale()) this.render();
      }
    }

    renderMovementLabels(data) {
      const dates = new Intl.DateTimeFormat(this.locale, { dateStyle: 'medium', timeZone: 'UTC' });
      this.mapDate.replaceChildren(...data.days.map((day) => {
        const label = dates.format(new Date(day + 'T12:00:00Z'));
        return new Option(day === data.today ? `${this.texts.mapToday} · ${label}` : label, day);
      }));
      this.mapDate.value = data.day;
      this.mapDate.closest('.map-toolbar').hidden = false;
      const details = [];
      if (data.day === data.today && data.fix) {
        const label = this.texts.mapLatest;
        const times = new Intl.DateTimeFormat(this.locale, {
          dateStyle: 'short', timeStyle: 'short', timeZone: data.timezone,
        });
        details.push(data.fix.tm ? `${label} · ${times.format(new Date(data.fix.tm))}` : label);
      }
      details.push(this.texts.mapPoints(this.numbers.format(data.points.length)));
      this.mapSummary.textContent = details.join(' · ');
    }

    async loadOverview() {
      const { selected, suggested } = this.controller;
      if (!selected || selected !== suggested) return;
      const overview = {
        entityId: selected, loading: true,
        data: this.overview?.entityId === selected ? this.overview.data : null,
      };
      this.overview = overview;
      this.renderOverview(overview);
      this.render();
      try {
        overview.data = await this.controller.command('overview', { entity_id: selected });
      } catch {
        overview.data = null;
        overview.error = true;
      } finally {
        overview.loading = false;
        if (this.overview === overview && this.controller.selected === selected) {
          this.renderOverview(overview);
          this.render();
        }
      }
    }

    renderOverview(overview) {
      const t = this.texts;
      const { data, error, loading, entityId } = overview;
      const chart = this.statsPanel;
      const summary = chart.querySelector('.stats-summary');
      const watch = this.controller.threads.find((thread) => thread.entity_id === entityId);
      const name = document.createElement('strong');
      name.textContent = watch?.name || '';
      summary.replaceChildren(name);
      if (watch?.model || data?.firmware) {
        const details = document.createElement('span');
        details.textContent = [watch?.model, data?.firmware && `${t.firmware} ${data.firmware}`].filter(Boolean).join(' · ');
        summary.append(details);
      }
      const entities = data?.entities || [];
      this.statsStatus.textContent = loading ? t.loading : error ? t.statsFailed : entities.length ? '' : t.noEntities;
      const featured = Object.keys(METRICS).flatMap((key) => entities.filter((entity) => entity.metric === key));
      chart.querySelector('.highlights').replaceChildren(...featured.map((entity) => this.statCard(entity)));
      const others = entities.filter((entity) => !entity.metric)
        .sort((a, b) => a.name.localeCompare(b.name, this.locale));
      chart.querySelector('.other-heading').hidden = !others.length || !featured.length;
      chart.querySelector('.other-entities').replaceChildren(...others.map((entity) => this.statCard(entity)));
    }

    statCard(entity) {
      const t = this.texts;
      const { entity_id: id, name, state, unit, metric } = entity;
      const feature = METRICS[metric];
      const domain = id.split('.')[0];
      const button = document.createElement('button');
      button.type = 'button';
      if (feature) {
        button.className = 'featured';
        button.dataset.tone = feature[2];
      }
      const icon = document.createElement('ha-icon');
      icon.setAttribute('icon', feature?.[1] || entity.icon || ENTITY_ICONS[domain] || 'mdi:information-outline');
      icon.setAttribute('aria-hidden', 'true');
      const label = document.createElement('span');
      label.textContent = feature ? t[feature[0]] : name;
      const value = document.createElement('strong');
      const missing = ['unknown', 'unavailable'].includes(state);
      const number = state.trim() ? Number(state) : NaN;
      const formatted = Number.isFinite(number) ? this.numbers.format(number) : state;
      if (missing) value.textContent = t[state];
      else if (metric === 'charging') value.textContent = state === 'on' ? t.chargingOn : t.chargingOff;
      else if (metric === 'state') value.textContent = state === 'on' ? t.online : t.offline;
      else if (metric === 'last_update') value.textContent = t.updateStates[state] || state;
      else if (metric === 'step_day') value.textContent = formatted;
      else value.textContent = this.formatEntity?.(id, state) || [formatted, unit].filter(Boolean).join(' ');
      button.append(icon, label, value);
      if (metric === 'battery' && Number.isFinite(number) && number >= 0 && number <= 100) {
        const meter = document.createElement('meter');
        meter.max = 100;
        meter.value = number;
        meter.setAttribute('aria-label', t.battery);
        if (number <= 20) button.dataset.tone = 'low';
        button.append(meter);
      }
      if (metric === 'last_update' && entity.last_update_time) {
        const date = new Date(entity.last_update_time);
        if (!Number.isNaN(date.getTime())) {
          const time = document.createElement('small');
          time.textContent = this.times.format(date);
          button.append(time);
        }
      }
      button.addEventListener('click', () => this.dispatchEvent(new CustomEvent('hass-more-info', {
        detail: { entityId: id }, bubbles: true, composed: true,
      })));
      return button;
    }

    bubble(message, pending) {
      const entry = document.createElement('li');
      if (message.outgoing) entry.classList.add('outgoing');
      const direction = document.createElement('span');
      direction.className = 'direction';
      direction.textContent = message.outgoing ? this.texts.outgoing : this.texts.incoming;
      entry.append(direction);
      if (message.kind) entry.append(this.mediaButton(message));
      else entry.append(message.text);
      if (pending) {
        entry.classList.add('pending');
        const badge = document.createElement('small');
        badge.textContent = this.texts.unconfirmed;
        entry.append(badge);
      } else if (message.timestamp_ms) {
        const date = new Date(message.timestamp_ms);
        if (!Number.isNaN(date.getTime())) {
          const time = document.createElement('time');
          time.dateTime = date.toISOString();
          time.textContent = this.times.format(date);
          entry.append(time);
        }
      }
      return entry;
    }

    mediaButton(message) {
      const entityId = this.controller.selected;
      const isImage = message.kind === 'image';
      const label = isImage ? this.texts.imageMessage : this.texts.voiceMessage;
      const mimeType = isImage ? 'image/jpeg' : 'audio/mpeg';
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'load-media';
      button.dataset.auto = '';
      button.textContent = label;
      button.addEventListener('click', () => {
        if (button.disabled) return;
        this.mediaObserver.unobserve(button);
        delete button.dataset.auto;
        button.disabled = true;
        this.mediaQueue = this.mediaQueue.then(async () => {
          try {
            if (!button.isConnected || entityId !== this.controller.selected) return;
            const result = await this.controller.command('get_media', {
              entity_id: entityId, message_id: message.id,
            });
            if (!button.isConnected || entityId !== this.controller.selected) return;
            if (result.mime_type !== mimeType || !result.content_base64) throw new Error('media');
            const media = document.createElement(isImage ? 'img' : 'audio');
            if (isImage) media.alt = label;
            else {
              media.controls = true;
              media.preload = 'metadata';
              media.setAttribute('aria-label', label);
            }
            media.addEventListener('error', () => {
              button.textContent = this.texts.mediaFailed;
              media.replaceWith(button);
            }, { once: true });
            media.src = `data:${mimeType};base64,${result.content_base64}`;
            button.replaceWith(media);
          } catch {
            button.textContent = this.texts.mediaFailed;
          } finally {
            button.disabled = false;
          }
        });
      });
      return button;
    }
  }

  customElements.define('chatassistant-xplora-chat', ChatAssistantXploraChat);
}
