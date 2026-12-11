/** Text chat for one of the configured Xplora watches. */

const MAX_TEXT_LENGTH = 4096;
const CLOCK_TOLERANCE_MS = 15_000;
const ACTIVATION_CHECK_MS = 3000;
const ACTIVATION_WINDOW_MS = 60_000;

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
    this.onChange();
    await this.refresh({ showCache: true });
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

  async send() {
    const entityId = this.selected;
    const room = this.room;
    const text = room?.draft.trim();
    if (!text || text.length > MAX_TEXT_LENGTH || room.readOnly || room.sending || room.refreshing) return;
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
      if (room.draft === originalDraft) room.draft = '';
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
        <p role="status"></p>
        <ol tabindex="0" role="log" aria-live="polite" aria-relevant="additions"></ol>
        <form>
          <textarea rows="2" maxlength="${MAX_TEXT_LENGTH}"></textarea>
          <button type="submit"></button>
        </form>`;
      this.watch = this.shadowRoot.querySelector('select');
      this.refreshButton = this.shadowRoot.querySelector('.refresh');
      this.addButton = this.shadowRoot.querySelector('.add');
      this.status = this.shadowRoot.querySelector('[role=status]');
      this.history = this.shadowRoot.querySelector('ol');
      this.input = this.shadowRoot.querySelector('textarea');
      this.form = this.shadowRoot.querySelector('form');
      this.sendButton = this.form.querySelector('button');
      this.watch.addEventListener('change', () => this.controller.suggest(this.watch.value));
      this.addButton.addEventListener('click', async () => {
        const entityId = await this.controller.add();
        if (!entityId) return;
        this.onAdd?.(entityId);
        this.activationDeadline = Date.now() + ACTIVATION_WINDOW_MS;
        this.scheduleActivationCheck();
      });
      this.refreshButton.addEventListener('click', () => {
        const { room, awaitingSensor } = this.controller;
        if (room && !awaitingSensor) void this.controller.refresh();
        else void this.controller.open();
      });
      this.input.addEventListener('input', () => {
        this.controller.setDraft(this.input.value);
        this.updateSendButton();
      });
      this.form.addEventListener('submit', (event) => {
        event.preventDefault();
        void this.controller.send();
      });
    }

    connectedCallback() {
      this.scheduleActivationCheck();
    }

    disconnectedCallback() {
      clearTimeout(this.activationTimer);
      this.activationTimer = null;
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
    configure({ callWS, texts, locale, preferredEntityId, onAdd, autoOpenSingle = false }) {
      this.texts = texts;
      this.onAdd = onAdd;
      if (!this.times || locale !== this.locale) {
        this.locale = locale;
        this.times = new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' });
        this.renderedMessages = null;
      }
      this.shadowRoot.querySelector('.watch-label').textContent = texts.watch;
      this.refreshButton.textContent = texts.refresh;
      this.history.setAttribute('aria-label', texts.history);
      this.input.setAttribute('aria-label', texts.draft);
      this.sendButton.textContent = texts.send;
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
      this.sendButton.disabled = !room || !room.draft.trim() || room.sending || room.refreshing;
    }

    render() {
      const {
        threads, selected, suggested, suggestion, room, loading, discoveryError,
        activating, awaitingSensor, activationError,
      } = this.controller;
      const t = this.texts;
      if (this.renderedThreads !== threads) {
        this.watch.replaceChildren(...threads.map((thread) => new Option(thread.name, thread.entity_id)));
        this.renderedThreads = threads;
      }
      this.watch.value = suggested;
      this.watch.disabled = loading || !!activating || !threads.length;
      this.addButton.hidden = !suggestion || suggested === selected;
      this.addButton.textContent = suggestion?.status === 'disabled' ? t.enableAndAdd : t.add;
      this.addButton.disabled = loading || !!activating || suggestion?.status === 'unavailable';
      this.refreshButton.disabled = loading || !!(activating || room?.refreshing || room?.sending);
      this.history.hidden = !room;
      this.form.hidden = !room || room.readOnly;
      if (this.input.value !== (room?.draft || '')) this.input.value = room?.draft || '';
      this.updateSendButton();

      let status = '';
      if (loading || room?.refreshing || activating) status = t.loading;
      else if (activationError) status = t.activationFailed;
      else if (room?.sending) status = t.sending;
      else if (room?.sendError) status = t.sendFailed;
      else if (discoveryError || room?.refreshError) status = t.refreshFailed;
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
      this.history.replaceChildren(
        ...messages.map((message) => this.bubble(message, false)),
        ...pending.map((message) => this.bubble({ ...message, outgoing: true }, true)),
      );
      this.history.scrollTop = newRoom || atEnd ? this.history.scrollHeight : oldTop;
      this.renderedMessages = messages;
      this.renderedPending = pending;
      this.renderedRoom = room;
    }

    bubble(message, pending) {
      const entry = document.createElement('li');
      if (message.outgoing) entry.classList.add('outgoing');
      const direction = document.createElement('span');
      direction.className = 'direction';
      direction.textContent = message.outgoing ? this.texts.outgoing : this.texts.incoming;
      entry.append(direction, message.text);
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
  }

  customElements.define('chatassistant-xplora-chat', ChatAssistantXploraChat);
}
