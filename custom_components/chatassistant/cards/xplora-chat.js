/** Chat for one of the configured Xplora watches. */

const MAX_TEXT_LENGTH = 4096;
const MAX_PHRASE_LENGTH = 120;
const MAX_OWN_PHRASES = 10;
const MAX_MEDIA_BYTES = 1_500_000;
const CLOCK_TOLERANCE_MS = 15_000;
const ACTIVATION_CHECK_MS = 3000;
const ACTIVATION_WINDOW_MS = 60_000;
const BATTERY_STALE_MS = 2 * 60 * 60 * 1000;
const METRICS = {
  battery: ['battery', 'mdi:battery', 'amber'],
  charging: ['charging', 'mdi:lightning-bolt-outline', 'amber'],
  state: ['connection', 'mdi:signal', 'teal'],
  safezone: ['safezone', 'mdi:shield-home-outline', 'teal'],
  current_safezone: ['currentSafezone', 'mdi:map-marker-radius-outline', 'teal'],
  step_day: ['stepsToday', 'mdi:shoe-print', 'blue'],
  distance: ['homeDistance', 'mdi:home-map-marker', 'blue'],
  xcoin: ['xcoins', 'mdi:circle-multiple-outline', 'amber'],
  last_call: ['lastCall', 'mdi:phone-log-outline', 'blue'],
  last_update: ['lastUpdate', 'mdi:cloud-sync-outline', 'blue'],
};
const XPLORA_EMOJIS = Object.freeze({
  M1001: '😄', M1002: '😏', M1003: '😘', M1004: '😅', M1005: '😂',
  M1006: '😭', M1007: '😍', M1008: '😎', M1009: '😜', M1010: '😳',
  M1011: '🥱', M1012: '👏', M1013: '😡', M1014: '👍', M1015: '😏',
  M1016: '😓', M1017: '🍧', M1018: '😮', M1020: '🎁', M1022: '☺️',
  M1024: '🌹',
});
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

const AMR_RATE = 8000;

// Xplora watches only play AMR-NB voice messages and Home Assistant's ffmpeg has no AMR
// encoder, so the recording is converted here: decode, mix down to mono 8 kHz, encode.
async function monoSamples(blob, rate, limit = Infinity) {
  const Context = globalThis.AudioContext || globalThis.webkitAudioContext;
  if (!Context || !globalThis.OfflineAudioContext) throw new Error('amr');
  const context = new Context();
  let decoded;
  try {
    decoded = await context.decodeAudioData(await blob.arrayBuffer());
  } finally {
    void context.close?.();
  }
  const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(Math.min(decoded.duration, limit) * rate)), rate);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  source.start();
  const samples = (await offline.startRendering()).getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.max(-1, Math.min(1, samples[i]));
  return samples;
}

export async function arrivalAudio(blob) {
  const samples = await monoSamples(blob, 16000, 15);
  const bytes = new DataView(new ArrayBuffer(samples.length * 2));
  samples.forEach((value, i) => bytes.setInt16(i * 2, Math.round(value * 32767), true));
  return blobBase64(new Blob([bytes]));
}

export async function toAmr(blob) {
  if (!globalThis.Worker) throw new Error('amr');
  const samples = await monoSamples(blob, AMR_RATE);
  const worker = new Worker(new URL('./amrnb-worker.js' + new URL(import.meta.url).search, import.meta.url));
  try {
    const amr = await new Promise((resolve, reject) => {
      worker.onmessage = (event) => resolve(event.data?.amr);
      worker.onerror = reject;
      worker.postMessage({ command: 'encode', samples, sampleRate: AMR_RATE });
    });
    if (!amr || amr.length <= 6) throw new Error('amr');
    return new Blob([amr], { type: 'audio/amr' });
  } finally {
    worker.terminate();
  }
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

  // One day's track: the overview comes from ChatAssistant, the points from
  // the websocket command that the Xplora integration offers for cards.
  async movement(fields) {
    const { history, ...data } = await this.command('movement', fields);
    data.points ||= [];
    if (!history) return data;
    let rows = [];
    try {
      ({ points: rows } = await this.callWS({
        type: 'xplora_watch/location_history', ...history, day: data.day,
      }));
    } catch (error) {
      // Missing in old versions or not loaded: the last position still helps.
      if (!['unknown_command', 'not_found'].includes(error?.code)) throw new Error('history');
    }
    const within = (value, limit) => Number.isFinite(value) && Math.abs(value) <= limit;
    for (const { lat, lng, tm } of rows || []) {
      if (!within(lat, 90) || !within(lng, 180) || !(tm > 0 && tm < 4102444800000)) continue;
      data.points.push({ lat, lng, tm: tm < 1e12 ? tm * 1000 : tm });
    }
    const last = data.points.at(-1);
    if (data.day === data.today && last && (!data.fix || last.tm > (data.fix.tm || 0))) data.fix = last;
    return data;
  }

  async open(preferred = this.awaitingSensor || this.selected) {
    if (this.loading) {
      if (preferred) this.pendingWatch = preferred;
      return;
    }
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
    preferred = this.pendingWatch || preferred;
    this.pendingWatch = '';
    if (this.discoveryError) {
      this.onChange();
      return;
    }
    const requested = this.threads.find((thread) =>
      thread.entity_id === preferred || (preferred && thread.thread_id === preferred));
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

  async markVisibleRead(visible) {
    const room = this.room;
    if (!visible || !room || room.markingRead || room.readMessages === room.messages) return;
    const messages = room.messages;
    const incoming = messages.filter((message) => !message.notice && !message.outgoing && message.timestamp_ms > 0);
    const timestamp = Math.max(0, ...incoming.map((message) => message.timestamp_ms));
    const ids = incoming.filter((message) => message.timestamp_ms === timestamp)
      .map((message) => message.id).sort();
    const cursor = JSON.stringify([timestamp, ids]);
    if (!timestamp || room.readCursor === cursor) {
      room.readMessages = messages;
      return;
    }
    room.markingRead = true;
    try {
      await this.command('mark_read', {
        entity_id: this.selected, timestamp_ms: timestamp, message_ids: ids,
      });
      room.readCursor = cursor;
      room.readMessages = messages;
    } catch {
      return;
    } finally {
      room.markingRead = false;
    }
    if (room.messages !== messages) this.onChange();
  }

  refreshCached(entityId) {
    const room = this.room;
    if (!room || this.selected !== entityId) return;
    if (room.refreshing || room.sending) {
      room.cacheDirty = true;
      return;
    }
    void this.refresh({ cacheOnly: true });
  }

  async refresh({ showCache = false, cacheOnly = false } = {}) {
    const entityId = this.selected;
    const room = this.room;
    if (!room || room.refreshing || room.sending) return;
    room.refreshing = true;
    room.refreshError = false;
    this.onChange();
    try {
      if (cacheOnly || showCache || room.readOnly) {
        const cached = await this.command('messages', { entity_id: entityId });
        room.messages = cached.messages;
        this.onChange();
      }
      if (!cacheOnly && !room.readOnly) await this.fetchFresh(entityId, room);
    } catch {
      room.refreshError = true;
    } finally {
      room.refreshing = false;
      this.onChange();
      this.refreshDirtyCache(entityId, room);
    }
  }

  refreshDirtyCache(entityId, room) {
    if (!room.cacheDirty) return;
    room.cacheDirty = false;
    this.refreshCached(entityId);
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
      this.refreshDirtyCache(entityId, room);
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
      this.refreshDirtyCache(entityId, room);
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
          :host {
            display: block; color: var(--primary-text-color);
            --chat-surface: var(--card-background-color, var(--primary-background-color));
            --chat-tint: color-mix(in srgb, var(--primary-color) 9%, var(--chat-surface));
            --chat-edge: color-mix(in srgb, var(--primary-color) 24%, var(--divider-color));
          }
          [hidden] { display: none !important; }
          header { display: flex; container-type: inline-size; gap: .375rem; }
          header select { flex: 1 1 0; min-inline-size: 0; text-overflow: ellipsis; }
          header > :is(button, a) {
            display: inline-flex; align-items: center; justify-content: center;
            gap: .375rem; flex: none; white-space: nowrap; min-inline-size: 44px;
          }
          @container (max-width: 46rem) {
            header > :is(button, a) { inline-size: 44px; padding-inline: 0; }
            header > :is(button, a) span { display: none; }
          }
          .watch-caption {
            display: flex; align-items: center; flex-wrap: wrap; gap: .25rem .625rem;
            margin-block-end: .375rem; font-size: .875rem;
          }
          .watch-label { font-weight: 600; }
          .watch-summary, .watch-summary > span {
            display: inline-flex; align-items: center; gap: .25rem;
          }
          .watch-summary { gap: .625rem; color: var(--secondary-text-color); font-size: .8125rem; }
          .watch-summary ha-icon { --mdc-icon-size: 17px; }
          .watch-online ha-icon { --mdc-icon-size: 13px; }
          .watch-summary [data-reachable] { color: var(--success-color, #369968); }
          .watch-battery, .watch-updated { white-space: nowrap; font-variant-numeric: tabular-nums; }
          .watch-battery { color: var(--primary-text-color); }
          .watch-battery[data-stale] { color: var(--secondary-text-color); }
          .watch-battery[data-charging] ha-icon { color: var(--warning-color, #b67716); }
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
          button:not(:disabled) { cursor: pointer; }
          button:not(:disabled):hover { filter: brightness(.92); }
          button:disabled { opacity: .6; }
          .integration-link {
            display: inline-flex; align-items: center; gap: .375rem;
            box-sizing: border-box; min-block-size: 44px; padding: .5rem .75rem;
            border: 1px solid var(--divider-color); border-radius: .75rem;
            color: inherit; background: var(--chat-surface); text-decoration: none;
          }
          .integration-link:hover { border-color: var(--primary-color); }
          .call-watch, .call-options > * { display: inline-flex; align-items: center; gap: .45rem; }
          .call-watch { background: var(--chat-tint); border-color: var(--chat-edge); }
          .call-dialog {
            box-sizing: border-box; inline-size: min(28rem, calc(100vw - 2rem));
            padding: 1rem; border: 1px solid var(--divider-color);
            border-radius: 1rem; background: var(--chat-surface); color: inherit;
          }
          .call-dialog::backdrop { background: #10172599; }
          .call-dialog h3 { margin: 0 0 .625rem; }
          .call-options { display: grid; gap: .5rem; }
          .call-options button { text-align: start; }
          .call-close { margin-block-start: .75rem; }
          button[type=submit] {
            color: var(--text-primary-color, white);
            background: var(--primary-color);
            border-color: transparent;
            font-weight: 600;
          }
          :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
          .watch-tabs {
            display: flex; margin-block: .875rem .625rem; gap: .25rem;
            padding: .25rem; border: 1px solid var(--divider-color);
            border-radius: 1rem; background: var(--chat-surface); overflow-x: auto;
          }
          .watch-tabs button {
            display: inline-flex; gap: .375rem; align-items: center; justify-content: center;
            flex: 1 0 auto;
            padding-inline: .35rem; border: 1px solid transparent;
            border-radius: .7rem; background: transparent;
          }
          .watch-tabs [aria-selected=true] {
            background: var(--chat-tint); border-color: var(--chat-edge); font-weight: 650;
          }
          #watch-stats { container-type: inline-size; }
          .stats-summary { margin: .875rem 0; }
          .stats-summary strong { display: block; font-size: 1.15rem; }
          .stats-summary span { color: var(--secondary-text-color); overflow-wrap: anywhere; }
          .watch-actions { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 .875rem; }
          .watch-actions button {
            display: inline-flex; align-items: center; gap: 6px;
            border: 1px solid var(--divider-color); border-radius: 999px;
            background: var(--secondary-background-color); color: var(--primary-text-color);
            padding: 6px 12px; font: inherit; font-size: .85rem; cursor: pointer;
          }
          .watch-actions button.danger { color: var(--error-color, #db4437); }
          .watch-actions button:disabled { opacity: .5; cursor: default; }
          .schedule-bulk { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; }
          .schedule-presets { display: flex; flex-wrap: wrap; gap: 6px; margin: 4px 0; }
          .schedule-presets button { font-size: .8rem; padding: 3px 8px; }
          .bubble-emoticon { font-size: 2rem; line-height: 1.1; }
          .media-wrap { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; }
          .visual-media { inline-size: 280px; max-inline-size: 100%; block-size: 192px; }
          .visual-media :is(button, video) {
            display: flex; align-items: center; justify-content: center;
            inline-size: 100%; block-size: 100%; padding: 0; border: 0; background: transparent;
            object-fit: scale-down; border-radius: .625rem;
          }
          .visual-media button:not(:disabled) { cursor: zoom-in; }
          .visual-media img { flex: none; max-inline-size: 100%; max-block-size: 100%; border-radius: .625rem; }
          /* Keep room for the download action, including in read-only conversations. */
          li:has(.visual-media) .bubble-side { display: flex; flex-direction: column; min-inline-size: 44px; }
          li:has(.visual-media) .bubble-side > * { width: 44px; height: 44px; }
          .bubble-side {
            flex: 0 0 auto;
            display: inline-flex; align-items: center; gap: .25rem;
          }
          .bubble-side:empty { display: none; }
          .bubble-del, .bubble-dl {
            flex: 0 0 auto;
            display: inline-flex; align-items: center; justify-content: center;
            width: 32px; height: 32px; min-block-size: 32px; padding: 0;
            border-radius: 50%;
            background: var(--chat-surface);
            border: 1px solid var(--divider-color);
            color: var(--secondary-text-color);
            text-decoration: none;
            box-sizing: border-box;
            cursor: pointer;
          }
          .bubble-del ha-icon, .bubble-dl ha-icon { --mdc-icon-size: 16px; }
          .bubble-del:hover:not(:disabled) { color: var(--error-color, #db4437); border-color: currentColor; }
          .bubble-dl:hover { color: var(--primary-color); border-color: currentColor; }
          .bubble-del:disabled { opacity: .5; cursor: default; }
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
          .stats-grid [data-tone=muted] { --metric-color: var(--secondary-text-color); }
          .stats-grid [data-tone=muted] strong { color: var(--metric-color); }
          .stats-grid ha-icon {
            --mdc-icon-size: 20px; color: var(--metric-color); border-radius: .625rem;
            padding: .35rem; background: color-mix(in srgb, var(--metric-color) 16%, transparent);
          }
          .stats-grid span, .stats-grid small { color: var(--secondary-text-color); }
          .stats-grid meter { inline-size: 100%; block-size: .75rem; accent-color: var(--metric-color); }
          .other-heading { font-size: 1rem; margin-block: 1.125rem .625rem; }
          @container (max-width: 32rem) {
            .stats-grid {
              grid-template-columns: repeat(auto-fit, minmax(min(100%, 8.5rem), 1fr));
              gap: .5rem;
            }
            .stats-grid button {
              grid-template-columns: auto minmax(0, 1fr);
              align-items: center;
              align-content: center;
              column-gap: .5rem;
              row-gap: .125rem;
              min-block-size: 3.75rem;
              padding: .5rem .625rem;
              border-radius: .75rem;
            }
            .stats-grid .featured { min-block-size: 5.25rem; }
            .stats-grid .featured strong { font-size: 1.05rem; }
            .stats-grid ha-icon {
              grid-column: 1;
              grid-row: span 2;
              --mdc-icon-size: 18px;
              padding: .25rem;
            }
            .stats-grid button > span {
              font-size: .75rem;
              line-height: 1.25;
            }
            .stats-grid button > strong { line-height: 1.2; }
            .stats-grid small, .stats-grid meter { grid-column: 2; }
            .stats-grid small { font-size: .6875rem; }
            .stats-grid meter { block-size: .5rem; }
            .other-heading { margin-block: .875rem .5rem; }
          }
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
          .school-times { margin-block: .875rem; display: grid; gap: .625rem; }
          .school-time {
            display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: .625rem;
            padding: .75rem; border: 1px solid var(--divider-color);
            border-radius: .875rem; background: var(--chat-surface);
          }
          .school-time[data-enabled] { border-color: var(--chat-edge); background: var(--chat-tint); }
          .school-time-details { min-inline-size: 0; overflow-wrap: anywhere; }
          .school-time-details strong { display: block; font-size: 1.075rem; font-variant-numeric: tabular-nums; }
          .school-time-details small { color: var(--secondary-text-color); }
          .school-time button { flex: 0 0 auto; min-inline-size: 4.25rem; }
          .school-time button[aria-checked=true] {
            background: var(--primary-color); border-color: transparent; color: var(--text-primary-color, white);
          }
          .schedule-actions, .schedule-fields, .schedule-days {
            display: flex; align-items: center; flex-wrap: wrap; gap: .375rem;
          }
          .schedule-add {
            justify-self: start; display: inline-flex; align-items: center; gap: .375rem;
            min-block-size: 2.75rem;
          }
          .schedule-add ha-icon { --mdc-icon-size: 1.125rem; }
          .schedule-editor { flex-basis: 100%; display: grid; gap: .625rem; }
          .schedule-fields label { display: grid; gap: .25rem; min-inline-size: 0; }
          .schedule-fields input {
            box-sizing: border-box; max-inline-size: 100%; min-block-size: 2.75rem;
            padding: .375rem .625rem; border-radius: .625rem; border: 1px solid var(--divider-color);
            background: var(--chat-surface); color: var(--primary-text-color); font: inherit;
          }
          .schedule-days { min-inline-size: 0; margin: 0; border: 0; padding: 0; }
          .schedule-days label {
            display: inline-flex; gap: .25rem; align-items: center; min-block-size: 2.75rem;
            padding-inline: .375rem; cursor: pointer;
          }
          .schedule-days input { accent-color: var(--primary-color); }
          ol {
            display: flex;
            flex-direction: column;
            gap: .625rem;
            block-size: clamp(10rem, 38vh, 32rem);
            overflow: auto;
            padding: clamp(.625rem, 2vw, 1.25rem);
            margin: .625rem 0 0;
            list-style: none;
            border: 1px solid var(--divider-color);
            border-radius: 1rem;
            background: linear-gradient(155deg, var(--chat-tint), var(--secondary-background-color, var(--chat-surface)));
          }
          .chat-tools, .phrase-list, .phrase-editor, .attachment { display: flex; flex-wrap: wrap; align-items: center; gap: .375rem; }
          .phrase-panel {
            position: absolute; z-index: 1; box-sizing: border-box;
            inset-inline-end: 0; inset-block-end: calc(100% + var(--phrase-offset, 6px));
            inline-size: min(100%, 32rem); max-block-size: min(22rem, var(--phrase-space, 50dvh));
            overflow-y: auto; overscroll-behavior: contain;
            padding: .625rem .75rem .75rem; border-radius: 1rem;
            border: 1px solid var(--chat-edge); background: var(--chat-surface);
            box-shadow: var(--ha-card-box-shadow, 0 .25rem 1rem #0003);
          }
          .phrase-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .25rem; }
          .phrase-heading h3 { font-size: .95rem; margin: 0; }
          .phrase-heading button, .phrase-list button { display: inline-flex; align-items: center; gap: .4rem; }
          .manage-phrases { background: transparent; border-color: transparent; padding-inline: .45rem; }
          .manage-phrases[aria-expanded=true] { border-color: var(--chat-edge); background: var(--chat-surface); }
          .phrase-list button {
            max-inline-size: 100%; text-align: start; overflow-wrap: anywhere;
            border-radius: 999px; padding-inline: .85rem; background: var(--chat-surface);
          }
          .own-phrases button { border-color: var(--chat-edge); font-weight: 600; }
          .phrase-empty, .suggestions-label { color: var(--secondary-text-color); font-size: .8125rem; margin: .125rem 0; }
          .phrase-suggestions { margin-block-start: .625rem; border-top: 1px solid var(--divider-color); padding-block-start: .5rem; }
          .phrase-suggestions .phrase-list { padding-block-start: .25rem; }
          .phrase-suggestions button { font-size: .875rem; }
          .phrase-manager { margin-block-start: .625rem; display: grid; gap: .375rem; }
          .phrase-editor input {
            min-block-size: 44px; min-inline-size: 0; flex: 1 1 9rem; font: inherit;
            font-size: 1rem; color: inherit; background: var(--chat-surface);
            border: 1px solid var(--chat-edge); border-radius: .75rem; padding-inline: .75rem;
          }
          .phrase-remove button { font-size: .8125rem; }
          .arrivals { margin-block: .75rem; overflow-wrap: anywhere; }
          .arrivals summary { cursor: pointer; min-height: 44px; line-height: 44px; font-weight: 600; }
          .arrivals form, .arrival-items { display: grid; gap: .625rem; min-width: 0; }
          .arrivals label, .arrival-row { display: flex; align-items: center; flex-wrap: wrap; gap: .5rem; min-height: 44px; }
          .arrivals select, .arrivals textarea, .arrivals input:not([type=checkbox]) {
            min-height: 44px; min-width: 0; flex: 1 1 10rem; max-width: 100%;
            font: inherit; color: var(--primary-text-color); background: var(--card-background-color);
          }
          .arrivals fieldset, .arrivals :is(select, textarea, input:not([type=checkbox])) {
            box-sizing: border-box; border: 1px solid var(--divider-color);
            border-radius: .75rem; min-width: 0; padding: .5rem .625rem;
          }
          .arrival-check fieldset { display: grid; gap: .625rem; margin: 0; padding: .75rem; }
          .arrival-check legend { font-weight: 600; }
          .arrival-check small { color: var(--secondary-text-color); }
          .arrival-check .arrival-grid {
            display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr));
            gap: .625rem; align-items: end;
          }
          .arrival-check label:not(.arrival-switch) { display: grid; min-width: 0; gap: .25rem; }
          .arrival-check :is(input, select) { width: 100%; height: 44px; }
          .arrival-check .arrival-switch { justify-content: space-between; flex-wrap: nowrap; cursor: pointer; }
          .arrival-switch input[role=switch] {
            appearance: none; flex: none; width: 44px; height: 26px; margin: 0; cursor: pointer;
            border-radius: 1rem; background: var(--secondary-text-color);
          }
          .arrival-switch input:checked { background: var(--primary-color); }
          .arrival-switch input::before {
            content: ''; display: block; margin: 3px; width: 20px; height: 20px;
            border-radius: 50%; background: var(--card-background-color);
          }
          .arrival-switch input:checked::before { margin-inline-start: 21px; }
          .arrival-items > div { padding-block: .5rem; border-bottom: 1px solid var(--divider-color); }
          .composer {
            margin-block-start: .625rem; padding: .5rem;
            border: 1px solid var(--divider-color); border-radius: 1.125rem;
            background: var(--chat-surface);
            box-shadow: 0 .25rem 1rem #1018200d;
          }
          .composer:focus-within { border-color: var(--chat-edge); }
          .composer-field { position: relative; display: flex; align-items: flex-start; gap: .375rem; }
          .composer textarea {
            flex: 1; min-inline-size: 0; min-block-size: 3.5rem; max-block-size: 9rem;
            padding: .625rem .625rem .375rem; resize: vertical; field-sizing: content;
            border: 0; background: transparent; font-size: 1rem; line-height: 1.4;
          }
          .toggle-phrases {
            display: inline-flex; align-items: center; justify-content: center;
            min-inline-size: 44px; padding: 0; background: var(--chat-tint); border-color: transparent;
          }
          .toggle-phrases[aria-expanded=true] { border-color: var(--chat-edge); }
          .composer-bar { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: flex-end; gap: .375rem; }
          .chat-tools { margin-inline-end: auto; }
          .chat-tools button, .composer-bar button[type=submit] {
            display: inline-flex; align-items: center; justify-content: center; gap: .45rem;
          }
          .chat-tools button { min-inline-size: 44px; background: var(--chat-tint); border-color: transparent; }
          .record-voice[aria-pressed=true] {
            color: var(--error-color, #b63345); border-color: currentColor;
          }
          .attachment { margin: .125rem .375rem .5rem; padding-block-end: .375rem; border-bottom: 1px solid var(--divider-color); }
          .attachment img { max-inline-size: min(12rem, 70%); max-block-size: 10rem; border-radius: .75rem; }
          .attachment audio { max-inline-size: 100%; }
          li {
            align-self: flex-start;
            display: flex;
            align-items: center;
            gap: .375rem;
            max-inline-size: min(88%, 54ch);
          }
          li.notice {
            align-self: center; flex-wrap: wrap; justify-content: center;
            text-align: center; overflow-wrap: anywhere; color: var(--secondary-text-color);
          }
          li.notice button { min-block-size: 44px; }
          li.outgoing {
            align-self: flex-end;
            flex-direction: row-reverse;
          }
          .bubble-box {
            min-inline-size: 0;
            padding: .625rem .875rem;
            border-radius: 1rem 1rem 1rem .25rem;
            background: var(--chat-surface);
            border: 1px solid var(--divider-color);
            line-height: 1.45;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
          }
          li.outgoing .bubble-box {
            border-radius: 1rem 1rem .25rem 1rem;
            background: var(--chat-tint);
            border-color: var(--chat-edge);
          }
          li.pending .bubble-box { border-style: dashed; }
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
          @media (max-width: 700px) {
            .phrase-panel { inline-size: 100%; }
          }
          @media (max-width: 400px) {
            .watch-charging {
              position: absolute; inline-size: 1px; block-size: 1px;
              overflow: hidden; clip-path: inset(50%); white-space: nowrap;
            }
          }
          @media (max-width: 420px) {
            li { max-inline-size: 88%; }
            .watch-tabs ha-icon { display: none; }
            .watch-tabs button { font-size: .875rem; padding-inline: .2rem; }
            .chat-tools button span {
              position: absolute; width: 1px; height: 1px;
              overflow: hidden; clip-path: inset(50%); white-space: nowrap;
            }
          }
        </style>
        <span class="watch-caption">
          <span class="watch-label" id="watch-label"></span>
          <span class="watch-summary">
            <span class="watch-battery" hidden>
              <ha-icon aria-hidden="true"></ha-icon>
              <span><span class="watch-battery-percent"></span><span class="watch-charging"></span><span class="watch-battery-age"></span></span>
            </span>
            <span class="watch-online" role="img" hidden><ha-icon aria-hidden="true"></ha-icon></span>
            <span class="watch-updated" hidden><ha-icon icon="mdi:clock-outline" aria-hidden="true"></ha-icon><span></span></span>
          </span>
        </span>
        <header>
          <select aria-labelledby="watch-label"></select>
          <button type="button" class="refresh">
            <ha-icon icon="mdi:refresh" aria-hidden="true"></ha-icon><span></span>
          </button>
          <button type="button" class="call-watch" aria-haspopup="dialog" hidden>
            <ha-icon icon="mdi:phone" aria-hidden="true"></ha-icon><span></span>
          </button>
          <a class="integration-link" href="/config/integrations/integration/xplora_watch" target="_blank" rel="noopener" hidden>
            <ha-icon icon="mdi:cog" aria-hidden="true"></ha-icon><span></span>
          </a>
        </header>
        <button type="button" class="add" hidden></button>
        <dialog class="call-dialog" aria-labelledby="call-title">
          <h3 id="call-title"></h3>
          <p role="status"></p>
          <div class="call-options"></div>
          <button class="call-close" type="button" autofocus></button>
        </dialog>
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
          <button type="button" id="watch-school-tab" role="tab" aria-controls="watch-school">
            <ha-icon icon="mdi:school-outline" aria-hidden="true"></ha-icon><span></span>
          </button>
          <button type="button" id="watch-reminders-tab" role="tab" aria-controls="watch-reminders">
            <ha-icon icon="mdi:bell-outline" aria-hidden="true"></ha-icon><span></span>
          </button>
        </div>
        <div id="watch-chat" role="tabpanel" aria-labelledby="watch-chat-tab">
        <p role="status"></p>
        <ol tabindex="0" role="log" aria-live="polite" aria-relevant="additions"></ol>
        <form class="composer">
          <div class="attachment" hidden></div>
          <div class="composer-field">
            <textarea rows="2" maxlength="${MAX_TEXT_LENGTH}"></textarea>
            <button type="button" class="toggle-phrases" aria-controls="phrase-panel" aria-expanded="false" hidden>
              <ha-icon icon="mdi:message-flash-outline" aria-hidden="true"></ha-icon>
            </button>
            <section class="phrase-panel" id="phrase-panel" tabindex="-1" hidden>
              <div class="phrase-heading">
                <h3 id="own-phrases-title"></h3>
                <button type="button" class="manage-phrases" aria-controls="phrase-manager" aria-expanded="false">
                  <ha-icon aria-hidden="true"></ha-icon><span></span>
                </button>
              </div>
              <div class="own-phrases phrase-list" role="group" aria-labelledby="own-phrases-title"></div>
              <p class="phrase-empty" hidden></p>
              <div class="phrase-manager" id="phrase-manager" hidden>
                <div class="phrase-editor">
                  <input type="text" maxlength="${MAX_PHRASE_LENGTH}">
                  <button type="button" class="save-phrase"></button>
                </div>
                <div class="phrase-remove phrase-list"></div>
              </div>
              <div class="phrase-suggestions">
                <p class="suggestions-label" id="phrase-suggestions-title"></p>
                <div class="phrase-list" role="group" aria-labelledby="phrase-suggestions-title"></div>
              </div>
            </section>
          </div>
          <div class="composer-bar">
            <div class="chat-tools" hidden>
              <button type="button" class="pick-image"><ha-icon icon="mdi:image-outline" aria-hidden="true"></ha-icon><span></span></button>
              <input type="file" accept="image/*" hidden>
              <button type="button" class="record-voice" aria-pressed="false"><ha-icon icon="mdi:microphone-outline" aria-hidden="true"></ha-icon><span></span></button>
              <button type="button" class="pick-audio"><ha-icon icon="mdi:file-music-outline" aria-hidden="true"></ha-icon><span></span></button>
              <input type="file" class="audio-file" accept="audio/mp4,audio/m4a,audio/x-m4a,audio/webm,audio/ogg,.m4a,.mp4,.webm,.ogg" hidden>
            </div>
            <button type="submit"><ha-icon icon="mdi:send" aria-hidden="true"></ha-icon><span></span></button>
          </div>
        </form>
        <details class="arrivals" hidden><summary></summary><div></div></details>
        </div>
        <div id="watch-stats" role="tabpanel" aria-labelledby="watch-stats-tab" hidden>
          <div class="stats-summary"></div>
          <div class="watch-actions"></div>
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
        </div>
        <div id="watch-school" role="tabpanel" aria-labelledby="watch-school-tab" hidden>
          <p role="status"></p>
          <div class="school-times"></div>
        </div>
        <div id="watch-reminders" role="tabpanel" aria-labelledby="watch-reminders-tab" hidden>
          <p role="status"></p>
          <div class="school-times"></div>
        </div>`;
      this.watch = this.shadowRoot.querySelector('select');
      this.watchBattery = this.shadowRoot.querySelector('.watch-battery');
      this.watchOnline = this.shadowRoot.querySelector('.watch-online');
      this.watchUpdated = this.shadowRoot.querySelector('.watch-updated');
      this.refreshButton = this.shadowRoot.querySelector('.refresh');
      this.integrationLink = this.shadowRoot.querySelector('.integration-link');
      this.callWatch = this.shadowRoot.querySelector('.call-watch');
      this.callDialog = this.shadowRoot.querySelector('.call-dialog');
      this.callStatus = this.callDialog.querySelector('[role=status]');
      this.callOptions = this.callDialog.querySelector('.call-options');
      this.callClose = this.callDialog.querySelector('.call-close');
      this.addButton = this.shadowRoot.querySelector('.add');
      this.tabs = this.shadowRoot.querySelector('.watch-tabs');
      this.chatTab = this.shadowRoot.getElementById('watch-chat-tab');
      this.statsTab = this.shadowRoot.getElementById('watch-stats-tab');
      this.mapTab = this.shadowRoot.getElementById('watch-map-tab');
      this.schoolTab = this.shadowRoot.getElementById('watch-school-tab');
      this.chatPanel = this.shadowRoot.getElementById('watch-chat');
      this.statsPanel = this.shadowRoot.getElementById('watch-stats');
      this.mapPanel = this.shadowRoot.getElementById('watch-map');
      this.schoolPanel = this.shadowRoot.getElementById('watch-school');
      this.remindersTab = this.shadowRoot.getElementById('watch-reminders-tab');
      this.tabPanels = new Map([
        ['chat', [this.chatTab, this.chatPanel]],
        ['stats', [this.statsTab, this.statsPanel]],
        ['map', [this.mapTab, this.mapPanel]],
        ['school', [this.schoolTab, this.schoolPanel]],
        ['reminders', [this.remindersTab, this.shadowRoot.getElementById('watch-reminders')]],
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
      this.arrivals = this.shadowRoot.querySelector('.arrivals');
      this.arrivals.ontoggle = () => {
        if (this.arrivals.open && this.arrivalWatch && !this.arrivals.querySelector('form')) {
          this.buildArrivals();
        } else if (!this.arrivals.open) {
          if (this.recording?.onClip) this.stopRecording(true);
          this.arrivals.querySelector('div').replaceChildren();
        }
      };
      this.sendButton = this.form.querySelector('button[type=submit]');
      this.phraseToggle = this.form.querySelector('.toggle-phrases');
      this.phrasePanel = this.shadowRoot.querySelector('.phrase-panel');
      this.phraseList = this.phrasePanel.querySelector('.phrase-suggestions .phrase-list');
      this.ownList = this.phrasePanel.querySelector('.own-phrases');
      this.phraseManager = this.phrasePanel.querySelector('.phrase-manager');
      this.managePhrases = this.phrasePanel.querySelector('.manage-phrases');
      this.removeList = this.phrasePanel.querySelector('.phrase-remove');
      this.phraseEmpty = this.phrasePanel.querySelector('.phrase-empty');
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
      this.callWatch.addEventListener('click', () => void this.openCallOptions());
      this.callClose.addEventListener('click', () => this.callDialog.close());
      this.callDialog.addEventListener('close', () => {
        if (this.callDialog.open) return;
        this.callRequest = null;
        this.callOptions.replaceChildren();
        if (!this.callWatch.hidden) this.callWatch.focus();
      });
      this.phraseToggle.addEventListener('click', () => this.setPhrasePanel(this.phrasePanel.hidden));
      this.chatPanel.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape' || event.isComposing || this.phrasePanel.hidden) return;
        event.preventDefault();
        event.stopPropagation();
        this.setPhrasePanel(false);
      });
      this.managePhrases.addEventListener('click', () => this.setPhraseEditor(this.phraseManager.hidden));
      this.phraseInput.addEventListener('input', () => this.updatePhraseSave());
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
        if (['school', 'reminders'].includes(this.activeTab)) {
          void this.loadSchedules();
          return;
        }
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
      this.chatVisibility = new IntersectionObserver(([entry]) => {
        this.chatInView = entry.isIntersecting;
        this.syncVisibleRead();
      });
      this.chatVisibility.observe(this.history);
      this.onChatVisibility ||= () => this.syncVisibleRead();
      document.addEventListener('visibilitychange', this.onChatVisibility);
      this.scheduleActivationCheck();
      this.watchSummaryTimer = setInterval(() => this.updateWatchSummary(), 15_000);
    }

    disconnectedCallback() {
      this.setPhrasePanel(false, false);
      this.chatVisibility.disconnect();
      document.removeEventListener('visibilitychange', this.onChatVisibility);
      clearTimeout(this.activationTimer);
      this.activationTimer = null;
      clearInterval(this.watchSummaryTimer);
      this.detachTimer = setTimeout(() => {
        this.chatInView = false;
        this.setVisibleWatch('');
        this.stopRecording(true);
        this.clearAttachment();
        this.mediaObserver.disconnect();
        this.history.replaceChildren();
        this.renderedMessages = null;
        this.renderedMedia = null;
        this.overview = null;
        this.clearMovement();
        this.clearSchedules();
        if (this.callDialog.open) this.callDialog.close();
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
    configure({
      callWS, texts, locale, preferredEntityId, onAdd, phraseStore, formatEntity, showPhoto,
      getHass, getCallLines, dialWatch, subscribeVisibleWatch, autoOpenSingle = false, arrivalClip,
    }) {
      this.texts = texts;
      this.onAdd = onAdd;
      this.showPhoto = showPhoto;
      this.phraseStore = phraseStore;
      this.formatEntity = formatEntity;
      this.getHass = getHass;
      if (arrivalClip) {
        this.importClip = arrivalClip;
        this.activeTab = 'chat';
      }
      this.getCallLines = getCallLines;
      this.dialWatch = dialWatch;
      this.subscribeVisibleWatch = subscribeVisibleWatch;
      if (!this.times || locale !== this.locale) {
        this.locale = locale;
        this.times = new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' });
        this.numbers = new Intl.NumberFormat(locale);
        this.relativeTime = new Intl.RelativeTimeFormat(locale, { style: 'short', numeric: 'always' });
        this.renderedMessages = null;
      }
      this.shadowRoot.querySelector('.watch-label').textContent = texts.watch;
      for (const [action, label] of [
        [this.refreshButton, texts.refresh], [this.callWatch, texts.callWatch],
        [this.integrationLink, texts.integrationLink],
      ]) {
        action.querySelector('span').textContent = action.title = label;
        action.setAttribute('aria-label', label);
      }
      this.integrationLink.hidden = getHass?.()?.user?.is_admin !== true;
      this.callDialog.querySelector('h3').textContent = texts.callOptions;
      this.callClose.textContent = texts.closeCall;
      this.tabs.setAttribute('aria-label', texts.watch);
      this.chatTab.querySelector('span').textContent = texts.chatTab;
      this.statsTab.querySelector('span').textContent = texts.statsTab;
      this.mapTab.querySelector('span').textContent = texts.mapTab;
      this.schoolTab.querySelector('span').textContent = texts.schoolTab;
      this.remindersTab.querySelector('span').textContent = texts.remindersTab;
      this.mapPanel.querySelector('label span').textContent = texts.mapDay;
      this.statsPanel.querySelector('.other-heading').textContent = texts.otherEntities;
      this.history.setAttribute('aria-label', texts.history);
      this.input.setAttribute('aria-label', texts.draft);
      this.input.placeholder = texts.writeMessage;
      this.sendButton.querySelector('span').textContent = texts.send;
      this.phraseToggle.title = texts.quickPhrases;
      this.phraseToggle.setAttribute('aria-label', texts.quickPhrases);
      this.phrasePanel.setAttribute('aria-label', texts.quickPhrases);
      this.phrasePanel.querySelector('#own-phrases-title').textContent = texts.ownPhrases;
      this.phrasePanel.querySelector('#phrase-suggestions-title').textContent = texts.suggestedPhrases;
      this.phraseEmpty.textContent = texts.noOwnPhrases;
      this.phraseInput.setAttribute('aria-label', texts.newPhrase);
      this.phraseInput.placeholder = texts.newPhrase;
      this.savePhrase.textContent = texts.addPhrase;
      this.pickImage.querySelector('span').textContent = texts.pickImage;
      this.pickImage.title = texts.pickImage;
      this.pickAudio.querySelector('span').textContent = texts.pickAudio;
      this.pickAudio.title = texts.pickAudio;
      const firstOpen = !this.controller;
      this.controller ||= new XploraChatController(callWS, () => this.render());
      this.controller.callWS = callWS;
      this.controller.autoOpenSingle = autoOpenSingle;
      if (firstOpen) return this.controller.open(preferredEntityId);
      this.render();
      if (['school', 'reminders'].includes(this.activeTab) && !this.scheduleView) {
        return this.loadSchedules();
      }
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

    setPhrasePanel(open, restoreFocus = true) {
      if (this.phrasePanel.hidden === !open) return;
      this.phrasePanel.hidden = !open;
      this.phraseToggle.setAttribute('aria-expanded', String(open));
      if (!open) {
        this.phrasePanelEvents.abort();
        this.phraseManager.hidden = true;
        this.managePhrases.setAttribute('aria-expanded', 'false');
        if (restoreFocus) this.input.focus({ preventScroll: true });
        return;
      }

      this.phrasePanelEvents = new AbortController();
      const { signal } = this.phrasePanelEvents;
      document.addEventListener('click', (event) => {
        if (!event.isTrusted) return; // The history also clicks its media buttons automatically.
        const path = event.composedPath();
        if (!path.includes(this.phrasePanel) && !path.includes(this.phraseToggle)) {
          this.setPhrasePanel(false);
        }
      }, { capture: true, signal });
      const position = () => this.positionPhrasePanel();
      const resize = () => {
        position();
        if (this.shadowRoot.activeElement === this.phraseInput) {
          const inputBottom = this.phraseInput.getBoundingClientRect().bottom;
          const panelBottom = this.phrasePanel.getBoundingClientRect().bottom;
          this.phrasePanel.scrollTop += Math.max(0, inputBottom - panelBottom + 6);
        }
      };
      window.addEventListener('scroll', position, { capture: true, passive: true, signal });
      window.addEventListener('resize', resize, { signal });
      window.visualViewport?.addEventListener('scroll', position, { signal });
      window.visualViewport?.addEventListener('resize', resize, { signal });
      this.render();
      this.phrasePanel.scrollTop = 0;
      this.phrasePanel.focus({ preventScroll: true });
    }

    positionPhrasePanel() {
      const viewport = window.visualViewport;
      const top = viewport?.offsetTop ?? 0;
      const height = viewport?.height ?? window.innerHeight;
      const anchor = this.phrasePanel.parentElement.getBoundingClientRect().top;
      // The soft keyboard can cover the composer while the phrase editor has focus.
      const bottom = Math.min(top + height, Math.max(anchor, top + Math.min(height / 2, 160))) - 6;
      this.phrasePanel.style.setProperty('--phrase-offset', `${anchor - bottom}px`);
      this.phrasePanel.style.setProperty('--phrase-space', `${Math.max(0, bottom - top - 6)}px`);
    }

    setPhraseEditor(open) {
      this.phraseManager.hidden = !open;
      this.managePhrases.setAttribute('aria-expanded', String(open));
      this.render();
      if (open && !this.phraseInput.disabled) this.phraseInput.focus();
    }

    updatePhraseSave() {
      const own = this.ownPhrases();
      const value = this.phraseInput.value.trim();
      const full = own.length >= MAX_OWN_PHRASES;
      this.phraseInput.disabled = full;
      this.savePhrase.disabled = full || !value || own.includes(value);
    }

    storePhrase() {
      const { room, selected, suggested } = this.controller;
      const current = this.ownPhrases();
      const value = this.phraseInput.value.trim();
      if (!this.phraseStore || !room || room.readOnly || selected !== suggested ||
          !value || value.length > MAX_PHRASE_LENGTH ||
          current.length >= MAX_OWN_PHRASES || current.includes(value)) return;
      this.phraseStore.write(selected, [...current, value]);
      this.phraseInput.value = '';
      this.render();
    }

    renderPhrases(room, blocked) {
      const { selected, suggested } = this.controller;
      this.phraseToggle.hidden = !room || room.readOnly || selected !== suggested;
      if (this.phraseWatch !== selected || this.phraseToggle.hidden) {
        this.phraseWatch = selected;
        this.setPhrasePanel(false, false);
        this.phraseInput.value = '';
      }
      if (this.activeTab !== 'chat') this.setPhrasePanel(false, false);
      if (this.phrasePanel.hidden) return;
      const own = this.ownPhrases();
      const options = [...new Set([...(room.phrases || []), ...(this.texts.defaultPhrases || [])])]
        .filter((phrase) => !own.includes(phrase));
      this.phraseEmpty.hidden = own.length > 0 || !this.phraseStore;
      this.managePhrases.hidden = !this.phraseStore;
      const editing = !this.phraseManager.hidden;
      const t = this.texts;
      this.managePhrases.querySelector('ha-icon').setAttribute('icon', editing
        ? 'mdi:check' : own.length ? 'mdi:pencil-outline' : 'mdi:plus');
      this.managePhrases.querySelector('span').textContent = editing ? t.finishPhrases : t.managePhrases;
      this.phraseList.parentElement.hidden = !options.length;
      this.updatePhraseSave();

      const key = JSON.stringify([selected, own, options, editing, this.locale]);
      if (this.phraseRenderKey !== key) {
        this.phraseRenderKey = key;
        this.ownList.replaceChildren(...own.map((phrase) => this.phraseButton(phrase)));
        this.phraseList.replaceChildren(...options.map((phrase) => this.phraseButton(phrase)));
        this.removeList.replaceChildren(...(editing ? own.map((phrase) => {
          const button = document.createElement('button');
          button.type = 'button';
          button.textContent = t.removePhrase(phrase);
          button.onclick = () => {
            this.phraseStore.write(selected, own.filter((value) => value !== phrase));
            this.render();
            this.phraseInput.focus();
          };
          return button;
        }) : []));
      }
      for (const button of this.phrasePanel.querySelectorAll('.own-phrases button, .phrase-suggestions button')) {
        button.disabled = blocked;
      }
    }

    phraseButton(phrase) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = phrase;
      button.onclick = () => {
        this.setPhrasePanel(false);
        void this.controller.send(phrase);
      };
      return button;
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

    syncArrivals(watch) {
      const panel = this.arrivals;
      if (!panel) return;
      panel.hidden = !watch;
      panel.querySelector('summary').textContent = this.texts.arrivalTitle;
      if (watch !== this.arrivalWatch) {
        this.arrivalWatch = watch;
        panel.open = false;
        panel.querySelector('div').replaceChildren();
      }
      if (watch && this.importClip?.watch === watch) {
        panel.open = true;
        this.buildArrivals();
      }
      const record = panel.querySelector('.arrival-record');
      if (record) {
        record.textContent = this.recording?.onClip ? this.texts.stopVoice : this.texts.recordVoice;
        record.disabled = !!this.recording && !this.recording.onClip;
      }
    }

    buildArrivals() {
      const watch = this.arrivalWatch;
      const t = this.texts;
      const root = this.arrivals.querySelector('div');
      root.replaceChildren();
      const add = (parent, tag, text = '', cls = '') => {
        const node = document.createElement(tag);
        node.textContent = text;
        node.className = cls;
        parent.append(node);
        return node;
      };
      const button = (parent, label, click) => {
        const btn = add(parent, 'button', label);
        btn.type = 'button';
        btn.onclick = click;
        return btn;
      };
      const input = (parent, label, type, cls = '') => {
        const field = add(add(parent, 'label', label, cls), 'input');
        field.type = type;
        return field;
      };
      const states = this.getHass().states;
      const name = id => states[id]?.attributes.friendly_name || id;
      const choices = (label, domain, extra, parent = form) => {
        const select = add(add(parent, 'label', label), 'select');
        extra.forEach(([text, value]) => select.add(new Option(text, value)));
        for (const id of Object.keys(states).filter(id => id.startsWith(domain + '.')).sort()) {
          select.add(new Option(name(id), id));
        }
        return select;
      };
      const checkPanel = add(root, 'div');
      add(root, 'p', t.arrivalHint);
      const enabled = input(root, t.arrivalEnable, 'checkbox');
      const list = add(root, 'div', '', 'arrival-items');
      const form = add(root, 'form');
      add(form, 'strong', t.arrivalNew);
      const player = choices(t.arrivalPlayer, 'media_player', [[t.arrivalPlayer, '']]);
      player.required = true;
      const text = add(add(form, 'label', t.draft), 'textarea');
      text.maxLength = 280;
      let clip = this.importClip?.watch === watch ? this.importClip.blob : null;
      if (clip) this.importClip = null;
      const tools = add(form, 'div', '', 'arrival-row');
      const record = button(tools, t.recordVoice, () => {
        if (this.recording?.onClip) this.stopRecording();
        else void this.recordVoice(blob => { clip = blob; updateClip(); });
      });
      record.className = 'arrival-record';
      const remove = button(tools, t.removeAttachment, () => { clip = null; updateClip(); });
      const preview = add(form, 'audio');
      preview.controls = true;
      preview.style.maxWidth = '100%';
      const updateClip = () => {
        text.disabled = !!clip;
        remove.hidden = preview.hidden = !clip;
        preview.removeAttribute('src');
        if (clip) {
          const current = clip;
          void blobBase64(clip).then(data => {
            if (current === clip) preview.src = 'data:' + current.type + ';base64,' + data;
          });
        }
      };
      updateClip();
      const presence = choices(t.arrivalPresence, 'person', [[t.arrivalAnyone, ''], [t.arrivalEmpty, 'empty']]);
      const times = add(form, 'div', '', 'arrival-row');
      const start = input(times, t.scheduleStart, 'time');
      const end = input(times, t.scheduleEnd, 'time');
      const days = add(form, 'fieldset', '', 'arrival-row');
      add(days, 'legend', t.scheduleDays);
      const labels = Array.from({ length: 7 }, (_, i) =>
        new Date(2024, 0, 1 + i).toLocaleDateString(this.locale, { weekday: 'short' }));
      const checks = labels.map(label => input(days, label, 'checkbox'));
      const buildCheck = ({ check, parents, regions, labels: l }) => {
        checkPanel.replaceChildren();
        const editor = add(checkPanel, 'form', '', 'arrival-check');
        const group = title => {
          const section = add(editor, 'fieldset');
          add(section, 'legend', title);
          return section;
        };
        const toggle = (parent, title, checked) => {
          const field = input(parent, title, 'checkbox', 'arrival-switch');
          field.setAttribute('role', 'switch');
          field.checked = !!checked;
          return field;
        };
        add(editor, 'div', l.hint);
        const active = toggle(editor, l.enable, check?.enabled);
        const accounts = l.parents ? group(l.parents) : editor;
        if (l.access) add(accounts, 'small', l.access);
        const parentGrid = l.parents ? add(accounts, 'div', '', 'arrival-grid') : accounts;
        const users = [0, 1].map(i => {
          const label = l.parent + ' ' + (i + 1);
          const select = add(add(parentGrid, 'label', label), 'select');
          select.add(new Option('—', ''));
          for (const [id, name] of Object.entries(parents)) select.add(new Option(name, id));
          select.value = check?.parents[i] || '';
          return select;
        });
        const schedule = group(l.plan);
        add(schedule, 'small', l.days);
        const week = add(schedule, 'div', '', 'arrival-grid');
        const plan = labels.map((label, i) => {
          const field = input(week, label, 'time');
          field.value = check?.plan[i] || '';
          return field;
        });
        const fields = {};
        const entity = (parent, key, domain) => {
          const field = fields[key] = choices(l[key], domain, [['—', '']], parent);
          const value = check?.[key] || '';
          if (value && !states[value]) field.add(new Option(value, value));
          field.value = value;
          return field;
        };
        // Older backends only accept the original calendar field.
        const breaks = regions ? group(l.breaks) : editor;
        if (regions) {
          const holidays = fields.holidays = toggle(breaks, l.holidays, check?.holidays);
          const region = fields.region = add(add(breaks, 'label', l.region), 'select');
          region.add(new Option('—', ''));
          for (const [code, name] of Object.entries(regions)) region.add(new Option(name, code));
          region.value = check?.region || '';
          region.required = true;
          const calendar = entity(breaks, 'school_calendar', 'calendar');
          holidays.onchange = () => { region.disabled = calendar.disabled = !holidays.checked; };
          holidays.onchange();
          add(breaks, 'small', l.source);
        }
        if (!regions || check?.calendar) entity(breaks, 'calendar', 'calendar');
        const timing = l.timing ? group(l.timing) : editor;
        const minutes = add(timing, 'div', '', 'arrival-grid');
        for (const [key, initial] of Object.entries({ buffer: 15, travel: 0, delay: 10, limit: 60 })) {
          const field = fields[key] = input(minutes, l[key], 'number');
          field.min = ['delay', 'limit'].includes(key) ? 1 : 0;
          field.max = 1440;
          field.required = true;
          field.value = check?.[key] ?? initial;
        }
        for (const key of ['phrase', 'question']) {
          const field = fields[key] = input(timing, l[key], 'text');
          field.maxLength = 280;
          field.value = check?.[key] || l['default_' + key];
        }
        entity(timing, 'echo', 'media_player');
        add(editor, 'button', t.scheduleSave).type = 'submit';
        editor.onsubmit = event => {
          event.preventDefault();
          const data = {
            enabled: active.checked,
            parents: users.map(field => field.value).filter(Boolean),
            plan: plan.map(field => field.value),
          };
          for (const [key, field] of Object.entries(fields)) {
            if (field.type === 'checkbox') data[key] = field.checked;
            else data[key] = field.type === 'number' ? Number(field.value) : field.value;
          }
          return run('check', { check: data });
        };
      };
      const expires = input(form, t.arrivalExpires, 'date');
      const repeat = input(form, t.arrivalRepeat, 'checkbox');
      const save = add(form, 'button', t.scheduleSave);
      save.type = 'submit';
      const status = add(root, 'p');
      status.setAttribute('role', 'status');
      let busy = false;
      const run = async (action, fields = {}) => {
        if (busy || watch !== this.arrivalWatch || !root.contains(form)) return;
        busy = true;
        status.textContent = t.loading;
        enabled.disabled = save.disabled = true;
        try {
          const result = await this.controller.command('arrivals', { entity_id: watch, action, language: this.locale?.startsWith('de') ? 'de' : 'en', ...fields });
          if (!root.contains(form)) return;
          if (result.labels && (action === 'list' || action === 'check')) buildCheck(result);
          enabled.checked = result.enabled;
          list.replaceChildren();
          result.items.forEach((item, index) => {
            const row = add(list, 'div');
            add(row, 'strong', item.text || t.voiceMessage);
            add(row, 'p', [name(item.player), item.repeat ? t.arrivalRepeat : t.arrivalOnce,
              item.presence === 'empty' ? t.arrivalEmpty : item.presence && name(item.presence),
              item.days.map(i => labels[i]).join(', ') || t.presetEveryDay,
              item.start || item.end ? (item.start || '00:00') + ' – ' + (item.end || '24:00') : '',
              item.expires && t.arrivalExpires + ' ' + item.expires].filter(Boolean).join(' · '));
            const actions = add(row, 'div', '', 'arrival-row');
            const act = action => run(action, { key: item.key });
            button(actions, t.arrivalUp, () => act('up')).disabled = !index;
            button(actions, t.arrivalDown, () => act('down')).disabled = index === result.items.length - 1;
            button(actions, t.arrivalTest, () => act('test'));
            button(actions, t.scheduleDelete, () => { if (confirm(t.scheduleDeleteConfirm)) void act('delete'); });
          });
          if (action === 'add') { text.value = ''; clip = null; updateClip(); }
          status.textContent = action === 'list' ? '' : t.actionOk;
        } catch {
          if (action === 'enable' || action === 'disable') enabled.checked = !enabled.checked;
          status.textContent = t.arrivalFailed;
        } finally {
          busy = enabled.disabled = save.disabled = false;
        }
      };
      enabled.onchange = () => run(enabled.checked ? 'enable' : 'disable');
      form.onsubmit = async event => {
        event.preventDefault();
        if (busy || this.recording || (!clip && !text.value.trim())) {
          status.textContent = t.arrivalFailed;
          return;
        }
        const item = { player: player.value, presence: presence.value, start: start.value, end: end.value,
          days: checks.flatMap((c, i) => c.checked ? [i] : []), expires: expires.value, repeat: repeat.checked };
        try {
          if (clip) {
            save.disabled = true;
            const source = clip;
            item.audio = await arrivalAudio(source);
            if (source !== clip) return;
          } else item.text = text.value.trim();
          await run('add', { item });
        } catch { status.textContent = t.recordingFailed; }
        finally { save.disabled = false; }
      };
      void run('list');
    }

    async recordVoice(onClip) {
      const { selected, room } = this.controller;
      if ((!room?.chatActions && !onClip) || this.recording || this.preparing) return;
      if (!canRecordVoice()) {
        room.sendError = globalThis.isSecureContext ? 'microphone_unsupported' : 'microphone_https';
        this.render();
        return;
      }
      const recording = { entityId: selected, chunks: [], onClip };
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
            const blob = new Blob(recording.chunks, { type: mimeType.split(';', 1)[0] });
            if (onClip) onClip(blob);
            else this.setAttachment(selected, blob);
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
        let blob = attachment.blob;
        if (blob.type.startsWith('audio/') && blob.type !== 'audio/amr') {
          try {
            blob = await toAmr(blob);
          } catch {
            // Keep the original; the server still tries its own conversion.
          }
        }
        const content = await blobBase64(blob);
        if (this.attachment !== attachment) return;
        const sent = await this.controller.sendMedia(attachment.entityId, blob.type, content);
        if (sent && this.attachment === attachment) this.clearAttachment();
      } catch {
        room.sendError = true;
      } finally {
        this.preparing = false;
        this.render();
      }
    }

    updateUnread(unread) {
      this.unread = unread;
      this.updateWatchOptions();
    }

    updateWatchOptions() {
      if (!this.controller) return;
      const { threads, suggested } = this.controller;
      const label = (thread) => {
        const name = thread.model && thread.model !== thread.name ? `${thread.name} · ${thread.model}` : thread.name;
        const count = this.unread?.get(thread.entity_id) || 0;
        return count ? `${name} (${count})` : name;
      };
      if (this.renderedThreads !== threads) {
        this.watch.replaceChildren(...threads.map((thread) => new Option(label(thread), thread.entity_id)));
        this.renderedThreads = threads;
      } else {
        threads.forEach((thread, index) => {
          const option = this.watch.options[index];
          const text = label(thread);
          if (option.text !== text) option.text = text;
        });
      }
      this.watch.value = suggested;
    }

    syncVisibleRead() {
      const visible = this.isConnected && this.chatInView && !document.hidden &&
        this.activeTab === 'chat' && this.controller?.selected === this.controller?.suggested;
      void this.controller?.markVisibleRead(visible);
      this.setVisibleWatch(visible ? this.controller?.selected : '');
    }

    setVisibleWatch(entityId) {
      const current = this.visibleWatch;
      if (current?.entityId === entityId) return;
      this.visibleWatch = null;
      if (current?.unsubscribe) {
        void Promise.resolve().then(current.unsubscribe).catch(() => {});
      }
      if (!entityId || !this.subscribeVisibleWatch) return;
      const subscription = { entityId };
      this.visibleWatch = subscription;
      void this.subscribeVisibleWatch(entityId).then((unsubscribe) => {
        if (this.visibleWatch === subscription) subscription.unsubscribe = unsubscribe;
        else return unsubscribe();
      }).catch(() => {
        if (this.visibleWatch === subscription) this.visibleWatch = null;
      });
    }

    render() {
      const {
        threads, selected, suggested, suggestion, room, loading, discoveryError,
        activating, awaitingSensor, activationError,
      } = this.controller;
      const t = this.texts;
      this.updateWatchOptions();
      this.updateWatchSummary();
      this.watch.disabled = loading || !!activating || !threads.length;
      this.addButton.hidden = !suggestion || suggested === selected;
      this.addButton.textContent = suggestion?.status === 'disabled' ? t.enableAndAdd : t.add;
      this.addButton.disabled = loading || !!activating || suggestion?.status === 'unavailable';
      const canShowStats = !!room && selected === suggested;
      this.syncArrivals(canShowStats && this.getHass?.()?.user?.is_admin ? selected : '');
      this.callWatch.hidden = !canShowStats || room.readOnly;
      if (this.callDialog.open && (this.callWatch.hidden || this.callRequest?.entityId !== selected)) {
        this.callDialog.close();
      }
      this.statsTab.disabled = !canShowStats;
      this.mapTab.disabled = !canShowStats;
      this.schoolTab.disabled = !canShowStats;
      this.remindersTab.disabled = !canShowStats;
      if (!canShowStats) {
        this.activeTab = 'chat';
        if (this.movement) this.clearMovement();
        if (this.scheduleView) this.clearSchedules();
      }
      for (const [tab, [button, panel]] of this.tabPanels) {
        const active = this.activeTab === tab;
        panel.hidden = !active;
        button.setAttribute('aria-selected', String(active));
        button.tabIndex = active ? 0 : -1;
      }
      const updating = {
        chat: room?.refreshing || room?.sending, stats: this.overview?.loading, map: this.movement?.loading,
        school: this.scheduleView?.loading, reminders: this.scheduleView?.loading,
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
      this.voiceButton.querySelector('ha-icon').setAttribute('icon', this.recording ? 'mdi:stop' : 'mdi:microphone-outline');
      const voiceLabel = this.recording ? t.stopVoice : t.recordVoice;
      this.voiceButton.querySelector('span').textContent = voiceLabel;
      this.voiceButton.title = voiceLabel;
      this.voiceButton.setAttribute('aria-pressed', String(!!this.recording));
      this.pickAudio.hidden = canRecordVoice() && !['microphone_denied', 'recording', 'audio_file'].includes(room?.sendError);
      this.pickAudio.disabled = blocked;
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
      if (!this.phrasePanel.hidden) this.positionPhrasePanel();
      this.scheduleActivationCheck();

      const messages = room?.messages || [];
      const pending = room?.pending || [];
      if (this.renderedMessages === messages && this.renderedPending === pending) {
        this.syncVisibleRead();
        return;
      }
      const newRoom = this.renderedRoom !== room;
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
      this.scrollToLatest();
      this.renderedMessages = messages;
      this.renderedPending = pending;
      this.renderedRoom = room;
      for (const button of this.history.querySelectorAll('.load-media[data-auto]')) {
        this.mediaObserver.observe(button);
      }
      this.syncVisibleRead();
    }

    scrollToLatest() {
      if (this.activeTab === 'chat') this.history.scrollTop = this.history.scrollHeight;
    }

    formatRelativeTime(timestamp) {
      const minutes = Math.max(0, Math.floor((Date.now() - timestamp) / 60_000));
      if (minutes >= 1440) return this.relativeTime.format(-Math.floor(minutes / 1440), 'day');
      if (minutes >= 60) return this.relativeTime.format(-Math.floor(minutes / 60), 'hour');
      return this.relativeTime.format(-minutes, 'minute');
    }

    staleBatteryAge(batteryTime, lastTracking) {
      const measured = Date.parse(batteryTime);
      const timestamp = Number.isFinite(measured) ? measured : lastTracking;
      return Date.now() - timestamp > BATTERY_STALE_MS ? this.formatRelativeTime(timestamp) : '';
    }

    updateWatchSummary(hass = this.getHass?.()) {
      if (!this.controller || !this.texts) return;
      const { status_entities: entities } = this.controller.suggestion || {};
      const states = hass?.states;
      const lastTracking = Date.parse(states?.[entities?.tracker]?.attributes?.['last tracking']);
      const batteryState = states?.[entities?.battery];
      const raw = batteryState?.state;
      const battery = raw?.trim() ? Number(raw) : NaN;
      this.watchBattery.hidden = !Number.isFinite(battery) || battery < 0 || battery > 100;
      if (!this.watchBattery.hidden) {
        const step = Math.floor(battery / 10) * 10;
        const charging = states?.[entities?.charging]?.state === 'on';
        const icon = charging
          ? (step ? `mdi:battery-charging-${step}` : 'mdi:battery-charging-outline')
          : step === 100 ? 'mdi:battery' : step ? `mdi:battery-${step}` : 'mdi:battery-outline';
        const age = this.staleBatteryAge(batteryState.attributes?.battery_time, lastTracking);
        this.watchBattery.toggleAttribute('data-stale', Boolean(age));
        this.watchBattery.toggleAttribute('data-charging', charging);
        this.watchBattery.querySelector('ha-icon').setAttribute('icon', icon);
        this.watchBattery.querySelector('.watch-battery-percent').textContent = `${this.numbers.format(battery)} %`;
        this.watchBattery.querySelector('.watch-charging').textContent = charging ? ` · ${this.texts.chargingOn}` : '';
        this.watchBattery.querySelector('.watch-battery-age').textContent = age ? ` · ${age}` : '';
        this.watchBattery.title = charging ? `${this.texts.battery} · ${this.texts.chargingOn}` : this.texts.battery;
      }
      const update = states?.[entities?.last_update];
      const state = states?.[entities?.state]?.state;
      const noResponse = update?.state === 'no_response';
      const reachable = state === 'on' && !noResponse;
      this.watchOnline.hidden = !noResponse && state !== 'on' && state !== 'off';
      if (!this.watchOnline.hidden) {
        this.watchOnline.toggleAttribute('data-reachable', reachable);
        this.watchOnline.querySelector('ha-icon').setAttribute('icon', reachable
          ? 'mdi:circle' : 'mdi:checkbox-blank-circle-outline');
        const status = reachable ? this.texts.online : this.texts.offline;
        this.watchOnline.setAttribute('aria-label', status);
        this.watchOnline.title = status;
      }
      let updated = lastTracking;
      const reported = update?.attributes?.last_update_time;
      if (!Number.isFinite(updated) && reported && update.state !== 'unavailable') {
        // Older Xplora versions publish a timezone-less timestamp. HA's state update is UTC.
        updated = Date.parse(/(?:Z|[+-]\d{2}:\d{2})$/i.test(reported) ? reported : update.last_updated);
      }
      this.watchUpdated.hidden = !Number.isFinite(updated);
      if (!this.watchUpdated.hidden) {
        this.watchUpdated.querySelector('span').textContent = this.formatRelativeTime(updated);
        this.watchUpdated.title = `${this.texts.lastUpdate} · ${this.times.format(updated)}`;
      }
    }

    showWatchTab(tab) {
      if (tab === this.activeTab) {
        this.scrollToLatest();
        return;
      }
      if (this.tabPanels.get(tab)[0].disabled) return;
      this.activeTab = tab;
      if (tab !== 'chat') {
        this.stopRecording();
        for (const player of this.chatPanel.querySelectorAll('audio')) player.pause();
      }
      this.clearSchedules();
      if (tab === 'stats') {
        this.clearMovement();
        void this.loadOverview();
      } else if (tab === 'map') {
        void this.loadMovement();
      } else if (tab === 'school' || tab === 'reminders') {
        this.clearMovement();
        void this.loadSchedules();
      } else {
        this.clearMovement();
        this.render();
        this.scrollToLatest();
      }
    }

    async openCallOptions() {
      const { selected, suggested, room } = this.controller;
      if (!room || room.readOnly || selected !== suggested || this.callDialog.open) return;
      const request = { entityId: selected };
      this.callRequest = request;
      this.callStatus.textContent = this.texts.loading;
      this.callOptions.replaceChildren();
      this.callDialog.showModal();
      const active = () => this.callDialog.open && this.callRequest === request &&
        this.controller.selected === selected && this.controller.suggested === selected;
      try {
        const { number } = await this.controller.command('call_target', { entity_id: selected });
        if (!active()) return;
        if (!/^\+?[0-9]{5,15}$/.test(number)) {
          this.callStatus.textContent = this.texts.callMissing;
          return;
        }
        const native = document.createElement('a');
        native.className = 'integration-link';
        native.href = `tel:${number}`;
        native.textContent = this.texts.callDevice;
        native.addEventListener('click', (event) => {
          if (!active()) return;
          event.preventDefault();
          // Die Companion-App öffnet tel: nur aus einem neuen Fenster heraus;
          // im Browser übernimmt das System den Link direkt.
          if (/Home ?Assistant\//i.test(navigator.userAgent)) window.open(native.href, '_blank');
          else window.location.href = native.href;
          this.callStatus.textContent = this.texts.callDeviceHint?.(number) || '';
        });
        const lines = (this.getCallLines?.() || []).map((line) => {
          const button = document.createElement('button');
          button.type = 'button';
          button.textContent = this.texts.callLine(line.label);
          if (!line.ready) button.textContent += ` · ${this.texts.offline}`;
          button.disabled = !line.ready;
          button.addEventListener('click', () => {
            if (!active()) return;
            this.callDialog.close();
            this.dialWatch?.(number, line.id);
          });
          return button;
        });
        this.callStatus.textContent = '';
        this.callOptions.replaceChildren(native, ...lines);
      } catch (error) {
        if (active()) this.callStatus.textContent = error?.code === 'not_found'
          ? this.texts.callMissing : this.texts.callFailed;
      }
    }

    clearSchedules() {
      if (!this.scheduleView) return;
      const panel = this.tabPanels.get(this.scheduleView.tab)[1];
      panel.querySelector('[role=status]').textContent = '';
      panel.querySelector('.school-times').replaceChildren();
      this.scheduleView = null;
    }

    async loadSchedules(change) {
      const { selected, suggested } = this.controller;
      const tab = this.activeTab;
      if (!selected || selected !== suggested || this.scheduleView?.loading) return;
      const state = {
        tab, data: this.scheduleView?.data, draft: this.scheduleView?.draft, loading: true,
        focus: this.shadowRoot.activeElement?.dataset.scheduleAction,
      };
      this.scheduleView = state;
      this.renderSchedules();
      this.render();
      try {
        state.data = await this.controller.command(tab === 'school' ? 'school_times' : 'reminders', {
          entity_id: selected, ...change,
        });
        const canKeepDraft = state.draft?.id == null ? state.data.can_create : state.data.can_edit;
        if (!canKeepDraft || change?.edit || change?.create) state.draft = null;
        if (change?.create) state.focus = 'add';
        if (change?.edit) state.focus = `edit:${change.silent_id ?? change.alarm_id}`;
      } catch (error) {
        const prefix = tab === 'school' ? 'school' : 'reminders';
        state.disabled = error?.code === 'xplora_schedules_disabled';
        state.error = state.disabled ? this.texts.scheduleDisabled : change
          ? this.texts[change.create ? 'scheduleCreateFailed' : 'schoolWriteFailed']
          : this.texts[prefix + (error?.code === 'not_found' ? 'Unavailable' : 'ReadFailed')];
        if (!change) state.data = null;
      } finally {
        state.loading = false;
        if (this.scheduleView === state && this.controller.selected === selected) {
          this.renderSchedules();
          this.render();
        }
      }
    }

    async enableSchedules() {
      const state = this.scheduleView;
      if (!state || state.loading) return;
      const entity_id = this.controller.selected;
      state.loading = true;
      this.renderSchedules();
      try {
        await this.controller.command('enable', {
          entity_id, schedules: state.tab === 'school' ? 'silents' : 'alarms',
        });
        state.disabled = false;
        state.error = this.texts.scheduleEnabling;
      } catch {
        state.error = this.texts.activationFailed;
      }
      state.loading = false;
      if (this.scheduleView === state && this.controller.selected === entity_id) this.renderSchedules();
    }

    renderSchedules(focusEditor = false) {
      const { tab, data, draft, loading, error, focus } = this.scheduleView;
      const t = this.texts;
      const reminder = tab === 'reminders';
      const idKey = reminder ? 'alarm_id' : 'silent_id';
      const panel = this.tabPanels.get(tab)[1];
      const list = panel.querySelector('.school-times');
      panel.querySelector('[role=status]').textContent = loading ? t.loading : error ||
        (!data?.schedules?.length ? t[reminder ? 'remindersEmpty' : 'schoolEmpty'] : '');
      const weekdays = new Intl.DateTimeFormat(this.locale, { weekday: 'short', timeZone: 'UTC' });
      const dayLabels = [1, 2, 3, 4, 5, 6, 0].map((day) => ({
        index: day,
        key: ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'][day],
        label: weekdays.format(new Date(Date.UTC(2021, 7, 1 + day))),
      }));
      const rows = (data?.schedules || []).map((schedule) => {
        const row = document.createElement('div');
        row.className = 'school-time';
        row.toggleAttribute('data-enabled', schedule.enabled);
        const details = document.createElement('div');
        details.className = 'school-time-details';
        const hours = document.createElement('strong');
        hours.textContent = reminder
          ? [schedule.name, schedule.start].filter(Boolean).join(' · ')
          : `${schedule.start} – ${schedule.end}`;
        const days = document.createElement('small');
        days.textContent = dayLabels.filter(({ index }) => schedule.week[index] === '1')
          .map(({ label }) => label).join(' · ');
        details.append(hours, days);
        const actions = document.createElement('div');
        actions.className = 'schedule-actions';
        const toggle = document.createElement(data.can_control ? 'button' : 'span');
        toggle.textContent = schedule.enabled ? t.schoolOn : t.schoolOff;
        if (data.can_control) {
          toggle.type = 'button';
          toggle.dataset.scheduleAction = `toggle:${schedule.id}`;
          toggle.setAttribute('role', 'switch');
          toggle.setAttribute('aria-checked', String(schedule.enabled));
          toggle.setAttribute('aria-label', [hours.textContent, days.textContent].filter(Boolean).join(' · '));
          toggle.disabled = loading;
          toggle.addEventListener('click', () => void this.loadSchedules({
            [idKey]: schedule.id, enabled: !schedule.enabled,
          }));
        }
        actions.append(toggle);
        if (data.can_edit) {
          const edit = document.createElement('button');
          edit.type = 'button';
          edit.dataset.scheduleAction = `edit:${schedule.id}`;
          edit.textContent = t.scheduleEdit;
          edit.setAttribute('aria-label', `${t.scheduleEdit} · ${hours.textContent}`);
          edit.setAttribute('aria-expanded', String(draft?.id === schedule.id));
          edit.disabled = loading;
          edit.addEventListener('click', () => {
            this.scheduleView.draft = {
              id: schedule.id, start: schedule.start,
              ...(reminder ? { name: schedule.name } : { end: schedule.end }),
              weekdays: dayLabels.filter(({ index }) => schedule.week[index] === '1').map(({ key }) => key),
            };
            this.scheduleView.error = null;
            this.scheduleView.focus = edit.dataset.scheduleAction;
            this.renderSchedules(true);
          });
          actions.append(edit);
        }
        if (data.can_delete) {
          const del = document.createElement('button');
          del.type = 'button';
          del.dataset.scheduleAction = `delete:${schedule.id}`;
          del.textContent = t.scheduleDelete;
          del.setAttribute('aria-label', `${t.scheduleDelete} · ${hours.textContent}`);
          del.disabled = loading;
          del.addEventListener('click', () => {
            if (typeof globalThis.confirm === 'function' && !globalThis.confirm(t.scheduleDeleteConfirm)) return;
            void this.loadSchedules({ [idKey]: schedule.id, delete: true });
          });
          actions.append(del);
        }
        row.append(details, actions);
        if (data.can_edit && draft?.id === schedule.id) {
          row.append(this.makeScheduleEditor(draft, reminder, dayLabels, loading));
        }
        return row;
      });
      if (data?.can_bulk && data.schedules?.length) {
        const bulk = document.createElement('div');
        bulk.className = 'schedule-bulk';
        for (const mode of ['on', 'off']) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.textContent = mode === 'on' ? t.scheduleAllOn : t.scheduleAllOff;
          btn.disabled = loading;
          btn.addEventListener('click', () => void this.loadSchedules({ bulk: mode }));
          bulk.append(btn);
        }
        rows.unshift(bulk);
      }
      if (data?.can_create) {
        const creating = Boolean(draft && draft.id == null);
        const add = document.createElement('button');
        add.type = 'button';
        add.className = 'schedule-add';
        add.dataset.scheduleAction = 'add';
        add.setAttribute('aria-expanded', String(creating));
        add.innerHTML = '<ha-icon icon="mdi:plus" aria-hidden="true"></ha-icon>';
        add.append(reminder ? t.reminderAdd : t.schoolAdd);
        add.disabled = loading || creating;
        add.addEventListener('click', () => {
          this.scheduleView.draft = {
            start: '', weekdays: [], ...(reminder ? { name: '' } : { end: '' }),
          };
          this.scheduleView.error = null;
          this.renderSchedules(true);
        });
        rows.unshift(add);
        if (creating) {
          const container = document.createElement('div');
          container.className = 'school-time';
          container.append(this.makeScheduleEditor(draft, reminder, dayLabels, loading));
          rows.splice(1, 0, container);
        }
      }
      if (this.scheduleView.disabled && this.getHass?.()?.user?.is_admin) {
        const enable = document.createElement('button');
        enable.type = 'button';
        enable.className = 'schedule-add';
        enable.textContent = t.scheduleEnable;
        enable.disabled = loading;
        enable.addEventListener('click', () => void this.enableSchedules());
        rows.push(enable);
      }
      list.replaceChildren(...rows);
      if (focusEditor) list.querySelector('.schedule-editor input')?.focus();
      else if (!loading && focus) {
        [...list.querySelectorAll('button')].find((button) => button.dataset.scheduleAction === focus)?.focus();
      }
    }

    makeScheduleEditor(draft, reminder, dayLabels, loading) {
      const t = this.texts;
      const form = document.createElement('form');
      form.className = 'schedule-editor';
      const fields = document.createElement('div');
      fields.className = 'schedule-fields';
      const inputs = reminder
        ? [['name', t.scheduleName, 'text'], ['start', t.scheduleTime, 'time']]
        : [['start', t.scheduleStart, 'time'], ['end', t.scheduleEnd, 'time']];
      for (const [key, caption, type] of inputs) {
        const label = document.createElement('label');
        const input = document.createElement('input');
        input.type = type;
        input.value = draft[key];
        input.disabled = loading;
        input.required = type === 'time';
        if (key === 'name') input.maxLength = 120;
        input.addEventListener('input', () => { draft[key] = input.value; });
        label.append(caption, input);
        fields.append(label);
      }
      const days = document.createElement('fieldset');
      days.disabled = loading;
      days.className = 'schedule-days';
      const legend = document.createElement('legend');
      legend.textContent = t.scheduleDays;
      days.append(legend);
      for (const { key, label: caption } of dayLabels) {
        const label = document.createElement('label');
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.value = key;
        input.checked = draft.weekdays.includes(key);
        input.addEventListener('change', () => {
          draft.weekdays = Array.from(days.querySelectorAll(':checked'), (item) => item.value);
        });
        label.append(input, caption);
        days.append(label);
      }
      const presets = document.createElement('div');
      presets.className = 'schedule-presets';
      const presetDefs = [
        [t.presetEveryDay, dayLabels.map((d) => d.key)],
        [t.presetWeekdays, ['mon', 'tue', 'wed', 'thu', 'fri']],
        [t.presetWeekend, ['sat', 'sun']],
      ];
      for (const [caption, list] of presetDefs) {
        const pbtn = document.createElement('button');
        pbtn.type = 'button';
        pbtn.textContent = caption;
        pbtn.disabled = loading;
        pbtn.addEventListener('click', () => {
          draft.weekdays = [...list];
          for (const cb of days.querySelectorAll('input[type=checkbox]')) {
            cb.checked = list.includes(cb.value);
          }
        });
        presets.append(pbtn);
      }
      days.append(presets);
      const actions = document.createElement('div');
      actions.className = 'schedule-actions';
      const save = document.createElement('button');
      save.type = 'submit';
      save.textContent = t.scheduleSave;
      save.dataset.scheduleAction = `save:${draft.id ?? 'new'}`;
      save.disabled = loading;
      const cancel = document.createElement('button');
      cancel.type = 'button';
      cancel.textContent = t.scheduleCancel;
      cancel.disabled = loading;
      cancel.addEventListener('click', () => {
        this.scheduleView.draft = null;
        this.scheduleView.error = null;
        this.scheduleView.focus = draft.id == null ? 'add' : `edit:${draft.id}`;
        this.renderSchedules();
      });
      actions.append(save, cancel);
      form.append(fields, days, actions);
      form.addEventListener('submit', (event) => {
        event.preventDefault();
        const { id, ...fields } = draft;
        if (reminder) fields.name = fields.name.trim();
        void this.loadSchedules(id == null
          ? { create: fields }
          : { [reminder ? 'alarm_id' : 'silent_id']: id, edit: fields });
      });
      return form;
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
        const data = await this.controller.movement({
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
      const days = Array.isArray(data.days) && data.days.length ? data.days : [data.today || data.day];
      this.mapDate.replaceChildren(...days.map((day) => {
        const label = dates.format(new Date(day + 'T12:00:00Z'));
        return new Option(day === data.today ? `${this.texts.mapToday} · ${label}` : label, day);
      }));
      this.mapDate.value = data.day;
      this.mapDate.closest('.map-toolbar').hidden = data.history_available === false;
      const details = [];
      if (data.day === data.today && data.fix) {
        const label = this.texts.mapLatest;
        const times = new Intl.DateTimeFormat(this.locale, {
          dateStyle: 'short', timeStyle: 'short', timeZone: data.timezone,
        });
        details.push(data.fix.tm ? `${label} · ${times.format(new Date(data.fix.tm))}` : label);
      }
      if (data.poi) details.push(data.poi);
      if (data.address) details.push(data.address);
      if (data.distance != null && data.distance !== '') {
        details.push(`${this.texts.homeDistance}: ${this.numbers.format(Number(data.distance) || 0)} m`);
      }
      if (data.history_available !== false) {
        details.push(this.texts.mapPoints(this.numbers.format(data.points.length)));
      }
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
      const actionsBox = chart.querySelector('.watch-actions');
      if (actionsBox) {
        const canControl = !this.controller.room?.readOnly;
        const isAdmin = Boolean(this.getHass?.()?.user?.is_admin);
        const actionDefs = canControl ? [
          ['see', t.actionLocate, 'mdi:crosshairs-gps', false],
          ['refresh_functions', t.actionRefreshFunctions, 'mdi:refresh', false],
          ['refresh_notifications', t.actionCheckNotifications, 'mdi:bell-check-outline', false],
          ...(isAdmin ? [
            ['reboot', t.actionReboot, 'mdi:restart', true],
            ['shutdown', t.actionShutdown, 'mdi:power', true],
          ] : []),
        ] : [];
        actionsBox.replaceChildren(...actionDefs.map(([act, label, iconName, danger]) => {
          const btn = document.createElement('button');
          btn.type = 'button';
          if (danger) btn.className = 'danger';
          const ic = document.createElement('ha-icon');
          ic.setAttribute('icon', iconName);
          ic.setAttribute('aria-hidden', 'true');
          btn.append(ic, label);
          btn.addEventListener('click', async () => {
            if (danger && typeof globalThis.confirm === 'function' && !globalThis.confirm(`${label}?`)) return;
            btn.disabled = true;
            try {
              await this.controller.command('action', { entity_id: entityId, action: act });
              this.statsStatus.textContent = t.actionOk;
              if (act === 'see' || act === 'refresh_functions') void this.loadOverview();
            } catch {
              this.statsStatus.textContent = t.actionFailed;
            } finally {
              btn.disabled = false;
            }
          });
          return btn;
        }));
      }
      this.statsStatus.textContent = loading ? t.loading : error ? t.statsFailed : entities.length ? '' : t.noEntities;
      const featured = Object.keys(METRICS).flatMap((key) => entities.filter((entity) => entity.metric === key));
      const noResponse = entities.some(({ metric, state }) => metric === 'last_update' && state === 'no_response');
      const lastTracking = Date.parse(data?.last_tracking);
      chart.querySelector('.highlights').replaceChildren(
        ...featured.map((entity) => this.statCard(entity, noResponse, lastTracking)),
      );
      const others = entities.filter((entity) => !entity.metric)
        .sort((a, b) => a.name.localeCompare(b.name, this.locale));
      chart.querySelector('.other-heading').hidden = !others.length || !featured.length;
      chart.querySelector('.other-entities').replaceChildren(...others.map((entity) => this.statCard(entity)));
    }

    statCard(entity, noResponse, lastTracking) {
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
      if (metric === 'state' && (!missing || noResponse)) {
        const reachable = state === 'on' && !noResponse;
        value.textContent = reachable ? t.online : t.offline;
        if (!reachable) button.dataset.tone = 'muted';
      } else if (missing) value.textContent = t[state];
      else if (metric === 'charging') {
        value.textContent = state === 'on' ? t.chargingOn : t.chargingOff;
        if (state === 'on') icon.setAttribute('icon', 'mdi:battery-charging');
        else button.dataset.tone = 'muted';
      } else if (metric === 'safezone') value.textContent = state === 'on' ? t.safezoneIn : t.safezoneOut;
      else if (metric === 'last_update') value.textContent = t.updateStates[state] || state;
      else if (metric === 'step_day') value.textContent = formatted;
      else value.textContent = this.formatEntity?.(id, state) || [formatted, unit].filter(Boolean).join(' ');
      button.append(icon, label, value);
      if (metric === 'battery' && Number.isFinite(number) && number >= 0 && number <= 100) {
        const age = this.staleBatteryAge(entity.battery_time, lastTracking);
        if (age) {
          value.textContent = `${this.numbers.format(number)} % · ${age}`;
          button.dataset.tone = 'muted';
        } else {
          const meter = document.createElement('meter');
          meter.max = 100;
          meter.value = number;
          meter.setAttribute('aria-label', t.battery);
          if (number <= 20) button.dataset.tone = 'low';
          button.append(meter);
        }
      }
      if (metric === 'last_update') {
        const hasFix = Number.isFinite(lastTracking);
        const updated = hasFix ? lastTracking : Date.parse(entity.last_update_time);
        if (Number.isFinite(updated)) {
          const time = document.createElement('small');
          time.title = this.times.format(updated);
          time.textContent = hasFix ? this.formatRelativeTime(updated) : time.title;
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
      if (message.notice) {
        entry.className = 'notice';
        entry.textContent = message.text;
        if (message.call && !this.controller.room?.readOnly) {
          const call = document.createElement('button');
          call.type = 'button';
          call.textContent = this.texts.callWatch;
          call.onclick = () => void this.openCallOptions();
          entry.append(call);
        }
        return entry;
      }
      if (message.outgoing) entry.classList.add('outgoing');
      const box = document.createElement('div');
      box.className = 'bubble-box';
      const direction = document.createElement('span');
      direction.className = 'direction';
      direction.textContent = message.outgoing ? this.texts.outgoing : this.texts.incoming;
      box.append(direction);
      if (message.kind === 'emoticon') {
        const emo = document.createElement('span');
        emo.className = 'bubble-emoticon';
        emo.textContent = XPLORA_EMOJIS[message.emoticon_id] || '🙂';
        box.append(emo);
      } else if (message.kind) {
        box.append(this.mediaButton(message));
      } else {
        box.append(message.text);
      }
      if (pending) {
        entry.classList.add('pending');
        const badge = document.createElement('small');
        badge.textContent = this.texts.unconfirmed;
        box.append(badge);
      } else if (message.timestamp_ms) {
        const date = new Date(message.timestamp_ms);
        if (!Number.isNaN(date.getTime())) {
          const time = document.createElement('time');
          time.dateTime = date.toISOString();
          time.textContent = this.times.format(date);
          box.append(time);
        }
      }
      entry.append(box);
      if (!pending) {
        const side = document.createElement('div');
        side.className = 'bubble-side';
        if (message.id && !this.controller.room?.readOnly) {
          const delBtn = document.createElement('button');
          delBtn.type = 'button';
          delBtn.className = 'bubble-del';
          delBtn.title = this.texts.deleteMessage;
          delBtn.setAttribute('aria-label', this.texts.deleteMessage);
          const delIcon = document.createElement('ha-icon');
          delIcon.setAttribute('icon', 'mdi:delete-outline');
          delIcon.setAttribute('aria-hidden', 'true');
          delBtn.append(delIcon);
          delBtn.addEventListener('click', async () => {
            delBtn.disabled = true;
            try {
              await this.controller.command('delete_message', {
                entity_id: this.controller.selected, message_id: message.id,
              });
              await this.controller.refresh();
            } catch {
              delBtn.disabled = false;
            }
          });
          side.append(delBtn);
        }
        entry.append(side);
      }
      return entry;
    }

    mediaButton(message) {
      const entityId = this.controller.selected;
      const isImage = message.kind === 'image';
      const isVideo = message.kind === 'video';
      const label = isImage ? this.texts.imageMessage : (isVideo ? this.texts.videoMessage : this.texts.voiceMessage);
      const mimeType = isImage ? 'image/jpeg' : (isVideo ? 'video/mp4' : 'audio/mpeg');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = isImage || isVideo ? 'load-media visual-media' : 'load-media';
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
            const actualMime = result.mime_type || mimeType;
            if (!result.content_base64) throw new Error('media');
            const wrap = document.createElement('div');
            wrap.className = isImage || isVideo ? 'media-wrap visual-media' : 'media-wrap';
            const media = document.createElement(isImage ? 'img' : (isVideo ? 'video' : 'audio'));
            if (isImage) {
              media.alt = label;
              const preview = document.createElement('button');
              preview.type = 'button';
              preview.setAttribute('aria-haspopup', 'dialog');
              preview.addEventListener('click', () => this.showPhoto(preview));
              preview.append(media);
              wrap.append(preview);
            } else {
              media.controls = true;
              media.preload = 'metadata';
              if (isVideo) media.playsInline = true;
              media.setAttribute('aria-label', label);
              wrap.append(media);
            }
            const dl = document.createElement('a');
            dl.className = 'bubble-dl';
            dl.href = `data:${actualMime};base64,${result.content_base64}`;
            dl.download = `xplora-${message.id}.${isImage ? 'jpg' : (isVideo ? 'mp4' : 'mp3')}`;
            dl.title = this.texts.downloadMedia;
            dl.setAttribute('aria-label', this.texts.downloadMedia);
            const dlIcon = document.createElement('ha-icon');
            dlIcon.setAttribute('icon', 'mdi:download-outline');
            dlIcon.setAttribute('aria-hidden', 'true');
            dl.append(dlIcon);
            media.addEventListener('error', () => {
              dl.remove();
              button.textContent = this.texts.mediaFailed;
              wrap.replaceWith(button);
            }, { once: true });
            media.src = dl.href;
            const entry = button.closest('li');
            const side = entry?.querySelector('.bubble-side');
            button.replaceWith(wrap);
            if (side) {
              side.append(dl);
            } else {
              wrap.append(dl);
            }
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
