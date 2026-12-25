import { caEscape } from '../core/escape.js';
import { caExperimentalBadge } from '../core/helpers.js';
import { caT } from '../core/i18n.js';
import { CA_MESSENGER_MODULES, CA_MESSENGER_TAB_ICONS } from '../core/statistics.js';
import { caMsgTime } from './format.js';
import { caDialog, caToast } from '../ui/dialogs.js';

// ==========================================
// Family group (#439): a bridge joins chats of different messengers.
// Its tab shows them as one history and writes to all of them.
// ==========================================
const CA_BRIDGE_STYLE = `
  :host { display: block; }
  .bridge { display: flex; flex-direction: column; height: var(--ca-messenger-height, min(72vh, 640px)); min-height: 360px; }
  .head { display: flex; align-items: center; gap: 8px; padding: 8px 4px; border-bottom: 1px solid var(--divider-color); }
  .head .title { font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .members { display: flex; flex-wrap: wrap; gap: 6px; padding: 6px 4px; }
  .member { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; padding: 0 10px; border-radius: 16px; min-height: 44px; min-width: 0; overflow-wrap: anywhere;
    background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .member.off { opacity: .5; text-decoration: line-through; }
  .member ha-icon { --mdc-icon-size: 14px; }
  .list { flex: 1; overflow-y: auto; padding: 8px 4px; display: flex; flex-direction: column; gap: 6px; }
  .msg { max-width: 85%; padding: 6px 10px; border-radius: 12px; background: var(--secondary-background-color);
    color: var(--primary-text-color); align-self: flex-start; overflow-wrap: anywhere; }
  .msg .body { white-space: pre-wrap; }
  .msg.out { align-self: flex-end; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); }
  .meta { font-size: 11px; opacity: .75; display: flex; gap: 6px; align-items: center; margin-bottom: 2px; }
  .meta ha-icon { --mdc-icon-size: 12px; }
  .hint { color: var(--secondary-text-color); text-align: center; padding: 24px 8px; }
  form.compose { display: flex; gap: 6px; padding: 8px 4px; border-top: 1px solid var(--divider-color); }
  textarea { flex: 1; resize: none; min-height: 40px; max-height: 140px; font: inherit; padding: 8px 10px; border-radius: 12px;
    border: 1px solid var(--divider-color); background: var(--card-background-color); color: var(--primary-text-color); }
  button { min-width: 44px; min-height: 44px; border-radius: 22px; border: none; cursor: pointer; font: inherit;
    background: transparent; color: var(--primary-text-color); }
  button.send { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); }
  button:disabled { opacity: .5; cursor: default; }
`;

const CA_BRIDGE_DIALOG_STYLE = `
  dialog.ca-bridge-dialog { border: none; border-radius: 16px; padding: 0; max-width: min(520px, 94vw); width: 100%;
    background: var(--card-background-color); color: var(--primary-text-color); box-shadow: 0 8px 32px rgba(0,0,0,.35); }
  dialog.ca-bridge-dialog::backdrop { background: rgba(0,0,0,.45); }
  .ca-bridge-dialog form { display: flex; flex-direction: column; gap: 10px; padding: 16px; max-height: 86vh; overflow-y: auto; }
  .ca-bridge-dialog h3 { margin: 0 0 4px; }
  .ca-bridge-dialog label.field { display: flex; flex-direction: column; gap: 4px; font-size: 14px; }
  .ca-bridge-dialog input[type=text] { font: inherit; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: var(--primary-text-color); }
  .ca-bridge-dialog .help { font-size: 12px; color: var(--secondary-text-color); margin: 0; }
  .ca-bridge-dialog .chats { display: flex; flex-direction: column; gap: 2px; max-height: 40vh; overflow-y: auto;
    border: 1px solid var(--divider-color); border-radius: 8px; padding: 4px; }
  .ca-bridge-dialog .chat { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 6px; overflow-wrap: anywhere; cursor: pointer; }
  .ca-bridge-dialog .chat ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .ca-bridge-dialog .check { display: flex; align-items: center; gap: 8px; }
  .ca-bridge-dialog .error { color: var(--error-color); margin: 0; min-height: 1em; }
  .ca-bridge-dialog .actions { display: flex; gap: 8px; justify-content: flex-end; flex-wrap: wrap; }
  .ca-bridge-dialog .actions .delete { margin-right: auto; color: var(--ca-amber-text); }
  .ca-bridge-dialog button { min-height: 44px; padding: 0 16px; border-radius: 20px; border: none; cursor: pointer; font: inherit;
    background: transparent; color: var(--ca-primary-text, var(--primary-color)); }
  .ca-bridge-dialog button.save { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); }
  .ca-bridge-dialog button:disabled { opacity: .5; cursor: default; }
`;

function caBridgeModuleName(key) {
  return (CA_MESSENGER_MODULES[key] || {}).label || key;
}

function caBridgeState(state) {
  const [icon, label] = ({
    invited: ['email-outline', caT('Eingeladen')],
    active: ['check-circle-outline', caT('Aktiv')],
    declined: ['close-circle-outline', caT('Abgelehnt')],
    expired: ['clock-alert-outline', caT('Abgelaufen')],
    left: ['exit-run', caT('Ausgetreten')],
  })[state] || ['help-circle-outline', caT('Unbekannt')];
  return `<ha-icon icon="mdi:${icon}" aria-hidden="true"></ha-icon> ${label}`;
}

// Opens the create/edit dialog. Resolves with the saved bridge, 'deleted' or null.
export async function caBridgeDialog(root, hass, bridge = null) {
  let chats = [];
  let loadError = '';
  try {
    const res = await hass.callWS({ type: 'chatassistant/messenger/chats', limit: 200 });
    chats = (res.chats || []).filter((c) => !String(c.id).startsWith('import_'));
  } catch (err) {
    loadError = (err && err.message) || caT('Fehler');
  }
  const members = new Map((bridge?.members || []).map((m) => [`${m.module}|${m.chat_id}`, m]));
  // Bridged chats stay selectable even when the chat list no longer shows them
  for (const m of members.values()) {
    if (!chats.some((c) => c.module === m.module && String(c.id) === m.chat_id)) {
      chats.push({ module: m.module, id: m.chat_id, name: m.title || m.chat_id });
    }
  }
  // Like caDialog: the card that owns the messenger can be the hidden engine,
  // a modal opened there blocks the page without showing up
  if (root && root.host && typeof root.host._uiRoot === 'function') root = root.host._uiRoot() || root;
  return new Promise((resolve) => {
    const host = root.isConnected === false || !root.host?.isConnected ? document.body : root;
    const dialog = document.createElement('dialog');
    dialog.className = 'ca-bridge-dialog';
    dialog.setAttribute('aria-labelledby', 'ca-bridge-title');
    dialog.innerHTML = `<style>${CA_BRIDGE_DIALOG_STYLE}</style>
      <form method="dialog">
        <h3 id="ca-bridge-title">${bridge ? caT('Brücke bearbeiten') : caT('Brücke anlegen')} ${caExperimentalBadge()}</h3>
        <p class="help">${caT('Alle Mitglieder werden zuerst um Zustimmung gebeten. Erst nach dem Beitritt werden neue Nachrichten zwischen den aktiven Chats weitergeleitet.')}</p>
        <label class="field">${caT('Name')}
          <input type="text" name="name" maxlength="40" required value="${caEscape(bridge?.name || '')}" placeholder="${caT('z. B. Familie')}">
        </label>
        <label class="field">${caT('Dein Name in den Chats (optional)')}
          <input type="text" name="self_name" maxlength="40" value="${caEscape(bridge?.self_name || '')}" placeholder="${caT('z. B. Jan')}">
        </label>
        <p class="help">${caT('Mit Namen werden auch Nachrichten weitergereicht, die du am Handy in einen der Chats schreibst.')}</p>
        <fieldset style="border:none;padding:0;margin:0">
          <legend>${caT('Chats (2 bis 8)')}</legend>
          <div class="chats">${loadError ? `<p class="error">${caEscape(loadError)}</p>` : chats.map((c) => {
            const key = `${c.module}|${c.id}`;
            const m = members.get(key);
            const retry = ['declined', 'expired', 'left'].includes(m?.state);
            const limited = m?.reinvite_after * 1000 > Date.now();
            return `<div><label class="chat"><input type="checkbox" name="chat" value="${caEscape(key)}" ${m ? 'checked' : ''}>
              <ha-icon icon="${CA_MESSENGER_TAB_ICONS[c.module] || 'mdi:chat-outline'}" aria-hidden="true"></ha-icon>
              <span>${caEscape(c.name || '')} · ${caEscape(caBridgeModuleName(c.module))} · ${caEscape(String(c.id))}
                ${m ? `<br>${caBridgeState(m.state)}` : ''}
                ${m?.enabled === false ? `<em>(${caT('pausiert')})</em>` : ''}</span></label>
              ${retry ? `<label class="chat"><input type="checkbox" name="reinvite" value="${caEscape(key)}" ${limited ? 'disabled' : ''}>
                ${limited ? caT('Nur eine erneute Einladung pro 24 Stunden.') : caT('Beim Speichern erneut einladen')}</label>` : ''}</div>`;
          }).join('') || `<p class="help">${caT('Noch keine Chats.')}</p>`}</div>
        </fieldset>
        <label class="check"><input type="checkbox" name="media" ${bridge?.media === false ? '' : 'checked'}> ${caT('Fotos und Videos mitschicken')}</label>
        <p class="error" role="alert"></p>
        <div class="actions">
          ${bridge ? `<button type="button" class="delete">${caT('Löschen')}</button>` : ''}
          <button type="button" class="cancel">${caT('Abbrechen')}</button>
          <button type="submit" class="save">${caT('Speichern')}</button>
        </div>
      </form>`;
    host.appendChild(dialog);
    const form = dialog.querySelector('form');
    const error = form.querySelector('.error');
    const save = form.querySelector('.save');
    let result = null;
    const finish = () => { dialog.close(); };
    dialog.addEventListener('close', () => { dialog.remove(); resolve(result); });
    form.querySelector('.cancel').addEventListener('click', finish);
    const update = () => {
      const count = form.querySelectorAll('input[name=chat]:checked').length;
      save.disabled = !form.elements.name.value.trim() || count < 2 || count > 8;
      error.textContent = count > 8 ? caT('Höchstens 8 Chats.') : '';
    };
    form.addEventListener('input', update);
    form.addEventListener('change', update);
    update();
    form.querySelector('.delete')?.addEventListener('click', async () => {
      const ok = await caDialog(root, { title: caT('Brücke löschen?'), message: caT('Die Chats bleiben erhalten, es wird nur nichts mehr weitergereicht.'), confirmText: caT('Löschen'), danger: true });
      if (!ok) return;
      try {
        await hass.callWS({ type: 'chatassistant/bridge/delete', bridge_id: bridge.id });
        result = 'deleted';
        finish();
      } catch (err) {
        error.textContent = (err && err.message) || caT('Fehler');
      }
    });
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      save.disabled = true;
      const reinvite = new Set([...form.querySelectorAll('input[name=reinvite]:checked')].map((el) => el.value));
      const picked = [...form.querySelectorAll('input[name=chat]:checked')].map((el) => {
        const [module, ...rest] = el.value.split('|');
        const chatId = rest.join('|');
        const chat = chats.find((c) => c.module === module && String(c.id) === chatId);
        const old = members.get(el.value);
        return { module, chat_id: chatId, reinvite: reinvite.has(el.value), title: (chat?.name || old?.title || '').slice(0, 80), enabled: old ? old.enabled !== false : true };
      });
      const req = {
        type: 'chatassistant/bridge/save',
        name: form.elements.name.value.trim(),
        self_name: form.elements.self_name.value.trim(),
        media: form.elements.media.checked,
        members: picked,
      };
      if (bridge) req.bridge_id = bridge.id;
      try {
        result = await hass.callWS(req);
        finish();
      } catch (err) {
        update();
        error.textContent = err?.message === 'bridge_cooldown' ? caT('Nur eine erneute Einladung pro 24 Stunden.') : err?.message || caT('Fehler');
      }
    });
    try {
      dialog.showModal();
    } catch (err) {
      dialog.remove();
      resolve(null);
      return;
    }
    if (!dialog.getClientRects().length) dialog.close();
    form.elements.name.focus();
  });
}

export class ChatAssistantBridgeView extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this._bridge = null;
    this._items = new Map();
    this._unsub = null;
    this._loadToken = 0;
    this._refreshToken = 0;
    this._verified = false;
    this._sending = false;
    this.onEdit = null;
  }

  set hass(hass) {
    this._hass = hass;
  }

  set bridge(bridge) {
    if (JSON.stringify(bridge) === JSON.stringify(this._bridge)) return;
    const input = this._bridge?.id === bridge?.id && this.shadowRoot.querySelector('textarea');
    ++this._loadToken;
    this._items.clear();
    this._bridge = bridge;
    if (this.isConnected) {
      this._render();
      if (input && bridge && !this._sending) this.shadowRoot.querySelector('textarea').value = input.value;
      this._load();
    }
  }

  connectedCallback() {
    this._render();
    this._subscribe();
    this._refresh(true);
    this._timer = setInterval(() => this._refresh(), 30000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    ++this._loadToken;
    ++this._refreshToken;
    this._verified = false;
    const unsub = this._unsub;
    this._unsub = null;
    unsub?.then((fn) => fn()).catch(() => {});
  }

  async _refresh(load = false) {
    const current = this._bridge;
    if (!current) return;
    // Invalidate pending history reads immediately on consent changes.
    if (load) {
      this._verified = false;
      ++this._loadToken;
      this._items.clear();
      this._renderList(true);
    }
    const token = ++this._refreshToken;
    try {
      const bridges = await this._hass.callWS({ type: 'chatassistant/bridge/list' });
      if (!this.isConnected || token !== this._refreshToken || current !== this._bridge) return;
      const reload = !this._verified;
      this._verified = true;
      const next = bridges.find((b) => b.id === current.id);
      if (!next) {
        this.bridge = null;
        return;
      }
      if (JSON.stringify(next) !== JSON.stringify(current)) {
        this.bridge = next;
        this.onChange?.(next);
      } else if (reload) {
        this._load();
      }
    } catch {
      if (token === this._refreshToken && current === this._bridge) {
        this._verified = false;
        ++this._loadToken;
        this._items.clear();
        this._renderList(true);
      }
    }
  }

  _members() {
    return (this._bridge?.members || []).filter((m) => m.state === 'active' && m.enabled !== false);
  }

  _member(module, chatId) {
    return this._members().find((m) => m.module === module && m.chat_id === String(chatId));
  }

  _subscribe() {
    if (this._unsub || !this._hass) return;
    this._unsub = this._hass.connection.subscribeMessage(
      (event) => {
        if (event?.type !== 'message' || !event.message) return;
        const m = event.message;
        if (!this._bridge?.members.some((x) => x.module === m.module && x.chat_id === String(m.chat_id))) return;
        const text = String(m.text || '').trim();
        if (!m.out && !m.media && (/^stopp?$/i.test(text) ||
            (!this._member(m.module, m.chat_id) && /^(ja|yes|ja bitte|ok|nein|no)$/i.test(text)))) {
          this._refresh(true);
          return;
        }
        if (!this._verified || !this._member(m.module, m.chat_id)) return;
        this._add(m);
        this._renderList(true);
      },
      { type: 'chatassistant/messenger/subscribe' },
    );
    this._unsub.catch(() => {});
  }

  _add(m) {
    const member = this._member(m.module, m.chat_id);
    if (!member?.active_since || caBridgeTs(m) < member.active_since * 1000) return;
    if (m.deleted || m.ephemeral || m.view_once || m.group_event) return;
    this._items.set(`${m.module}|${m.chat_id}|${m.id}`, m);
  }

  async _load() {
    const token = ++this._loadToken;
    this._items = new Map();
    this._renderList(true);
    if (!this._verified) return;
    const results = await Promise.allSettled(this._members().map((m) => this._hass.callWS({
      type: 'chatassistant/messenger/messages', module: m.module, chat_id: m.chat_id, limit: 40,
    }).then((res) => (res.messages || []).map((msg) => ({ ...msg, module: m.module, chat_id: m.chat_id })))));
    if (token !== this._loadToken) return;
    for (const r of results) if (r.status === 'fulfilled') r.value.forEach((msg) => this._add(msg));
    this._failed = results.filter((r) => r.status === 'rejected').length;
    this._renderList(true);
  }

  // The bridge writes "Name: text" into the other chats and the same text into all
  // chats on send; the merged history shows each message once.
  _timeline() {
    const items = [...this._items.values()].sort((a, b) => caBridgeTs(a) - caBridgeTs(b));
    const incoming = items.filter((m) => !m.out);
    const seenOut = new Set();
    return items.filter((m) => {
      if (!m.out) return true;
      const text = String(m.text || '');
      if (incoming.some((i) => i.sender && text.startsWith(`${i.sender}: `) && Math.abs(caBridgeTs(i) - caBridgeTs(m)) < 300000)) return false;
      const key = `${text}|${Math.round(caBridgeTs(m) / 60000)}`;
      if (seenOut.has(key)) return false;
      seenOut.add(key);
      return true;
    });
  }

  _render() {
    const b = this._bridge;
    if (!b) {
      this.shadowRoot.innerHTML = '';
      return;
    }
    this.shadowRoot.innerHTML = `<style>${CA_BRIDGE_STYLE}</style>
      <div class="bridge">
        <div class="head">
          <ha-icon icon="mdi:account-group-outline" aria-hidden="true"></ha-icon>
          <span class="title">${caEscape(b.name)}</span>
          ${caExperimentalBadge()}
          <button type="button" class="edit" title="${caT('Brücke bearbeiten')}" aria-label="${caT('Brücke bearbeiten')}"><ha-icon icon="mdi:cog-outline"></ha-icon></button>
        </div>
        <div class="members">${(b.members || []).map((m, i) => `<button type="button" class="member ${m.enabled === false ? 'off' : ''}" data-i="${i}"
          ${m.state !== 'active' ? 'disabled' : `aria-pressed="${m.enabled !== false}" title="${m.enabled === false ? caT('Weiterleiten fortsetzen') : caT('Weiterleiten pausieren')}"`}>
          <ha-icon icon="${CA_MESSENGER_TAB_ICONS[m.module] || 'mdi:chat-outline'}" aria-hidden="true"></ha-icon>${caEscape(m.title || m.chat_id)} · ${caBridgeState(m.state)}</button>`).join('')}</div>
        <div class="list" role="log" aria-live="polite"></div>
        <form class="compose">
          <textarea rows="1" maxlength="4000" placeholder="${caT('An alle Chats schreiben …')}" aria-label="${caT('An alle Chats schreiben')}"></textarea>
          <button type="submit" class="send" title="${caT('Senden')}" aria-label="${caT('Senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
        </form>
      </div>`;
    const root = this.shadowRoot;
    root.querySelector('.edit').addEventListener('click', () => this.onEdit?.(this._bridge));
    root.querySelector('.members').addEventListener('click', (ev) => {
      const chip = ev.target.closest('.member');
      if (chip) this._toggleMember(Number(chip.dataset.i));
    });
    const input = root.querySelector('textarea');
    input.disabled = root.querySelector('.send').disabled = !this._members().length;
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) {
        ev.preventDefault();
        root.querySelector('form.compose').requestSubmit();
      }
    });
    root.querySelector('form.compose').addEventListener('submit', (ev) => {
      ev.preventDefault();
      this._send(input);
    });
  }

  // Tap a chat to pause or resume passing messages on to and from it
  async _toggleMember(index) {
    const b = this._bridge;
    const member = b?.members?.[index];
    if (member?.state !== 'active') return;
    const members = b.members.map((m, i) => ({
      module: m.module, chat_id: m.chat_id, title: m.title || '', enabled: i === index ? m.enabled === false : m.enabled !== false,
    }));
    try {
      const saved = await this._hass.callWS({
        type: 'chatassistant/bridge/save', bridge_id: b.id, name: b.name, self_name: b.self_name || '', media: b.media !== false, members,
      });
      this.bridge = saved;
      this.onChange?.(saved);
    } catch (err) {
      caToast(this.shadowRoot, (err && err.message) || caT('Fehler'), 'error');
    }
  }

  _renderList(stick) {
    const list = this.shadowRoot.querySelector('.list');
    if (!list) return;
    const items = this._timeline();
    if (!items.length) {
      list.innerHTML = `<div class="hint">${this._failed ? caT('Messenger nicht erreichbar.') : caT('Noch keine Nachrichten. Du schreibst nur an aktive Chats.')}</div>`;
      return;
    }
    list.innerHTML = items.slice(-200).map((m) => {
      const member = this._member(m.module, m.chat_id);
      const who = m.out ? caT('Du') : (m.sender || member?.title || '');
      const body = m.text || (m.media ? caT('[Medien]') : '');
      return `<div class="msg ${m.out ? 'out' : ''}">
        <div class="meta"><ha-icon icon="${CA_MESSENGER_TAB_ICONS[m.module] || 'mdi:chat-outline'}" aria-hidden="true"></ha-icon>
          <span>${caEscape(who)}${member?.title && !m.out && member.title !== who ? ` · ${caEscape(member.title)}` : ''}</span>
          <span>${caEscape(caMsgTime(m.ts, true))}</span></div><div class="body">${caEscape(body)}</div></div>`;
    }).join('');
    if (stick) list.scrollTop = list.scrollHeight;
  }

  async _send(input) {
    const text = input.value.trim();
    if (!text || this._sending) return;
    this._sending = true;
    const button = this.shadowRoot.querySelector('.send');
    button.disabled = true;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/bridge/send', bridge_id: this._bridge.id, text });
      input.value = '';
      const total = this._members().length;
      if (res && res.sent < total) {
        caToast(this.shadowRoot, caT('An {0} von {1} Chats gesendet.', res.sent, total), 'error');
      }
    } catch (err) {
      caToast(this.shadowRoot, (err && err.message) || caT('Fehler'), 'error');
    } finally {
      this._sending = false;
      button.disabled = false;
      input.focus();
    }
  }
}

function caBridgeTs(m) {
  const t = typeof m.ts === 'number' ? m.ts * (m.ts < 1e12 ? 1000 : 1) : Date.parse(m.ts || '');
  return Number.isFinite(t) ? t : 0;
}

