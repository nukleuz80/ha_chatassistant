import { CA_EDIT_WINDOW_MS, CA_LONG_PRESS_MS, CA_UNSEND_WINDOW_MS, caMessagePreview } from '../core/chat-format.js';
import { CA_REACTIONS } from '../core/constants.js';
import { caEscape, caSafeImageSrc } from '../core/escape.js';
import { caChatDisplayText } from '../core/helpers.js';
import { caT } from '../core/i18n.js';
import { caChatMediaSrc, caFullyBuffered } from '../core/media-urls.js';
import { caMsgSize } from '../messenger/format.js';
import { caDialog } from '../ui/dialogs.js';

// ==========================================
// 6. ChatOverlay Module
// ==========================================
export class ChatOverlay {
  constructor() {
    this._threads = new Map();
    this._activeThread = 'default';
    this._unread = new Map();
    this._messages = [];
    this.onUnreadChange = null;
  }

  _setUnread(key, count) {
    if (this.unread(key) === count) return;
    if (count) this._unread.set(key, count);
    else this._unread.delete(key);
    this.onUnreadChange?.(this._unread);
  }

  restoreMessages(threadId, items, pin = null) {
    const key = String(threadId || 'default');
    const existing = this._threadMessages(key);
    const seenMids = new Set(existing.map((m) => m.mid).filter(Boolean));
    const restored = [];
    for (const raw of (items || [])) {
      if (!raw || typeof raw !== 'object') continue;
      if (raw.mid && seenMids.has(raw.mid)) continue;
      this._seq = (this._seq || 0) + 1;
      const ts = Number(raw.ts) || Date.now();
      restored.push({
        key: this._seq,
        senderName: raw.senderName || (raw.isMe ? 'Ich' : 'Partner'),
        text: raw.text || null,
        image: raw.image || null,
        media: raw.media || null,
        isMe: Boolean(raw.isMe),
        platform: raw.platform || 'intercom',
        mid: raw.mid || null,
        via: raw.via || null,
        reactions: raw.reactions && typeof raw.reactions === 'object' ? { ...raw.reactions } : {},
        reply: raw.reply || null,
        fwd: Boolean(raw.fwd),
        secure: Boolean(raw.secure),
        from: raw.from || null,
        edited: Boolean(raw.edited),
        deleted: Boolean(raw.deleted),
        ts,
        failed: Boolean(raw.failed),
        time: raw.time || new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        ...(raw.contentKey ? { contentKey: raw.contentKey } : {}),
      });
    }
    if (restored.length) {
      const merged = [...restored, ...existing];
      this._threads.set(key, merged);
      if (key === this._activeThread) this._messages = merged;
    }
    if (pin && !this.pinned(key)) {
      if (!this._pins) this._pins = new Map();
      this._pins.set(key, pin);
    }
    return restored.length > 0 || Boolean(pin);
  }

  clearThread(threadId = this._activeThread) {
    const key = String(threadId || 'default');
    const list = this._threadMessages(key);
    list.forEach((m) => {
      if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    });
    this._threads.delete(key);
    this._setUnread(key, 0);
    if (this._pins) this._pins.delete(key);
    if (key === this._activeThread) this._messages = [];
  }

  _threadMessages(threadId = this._activeThread) {
    const key = String(threadId || 'default');
    if (!this._threads.has(key)) this._threads.set(key, []);
    return this._threads.get(key);
  }

  activate(threadId) {
    const key = String(threadId || 'default');
    this._activeThread = key;
    this._messages = this._threadMessages(key);
    this._setUnread(key, 0);
    return this._messages;
  }

  unread(threadId = this._activeThread) {
    return Number(this._unread.get(String(threadId || 'default')) || 0);
  }

  /** Unread direct chats survive a page reload in the same tab. */
  restoreUnread(threads) {
    this._unread = new Map(threads);
  }

  unreadTotal() {
    return [...this._unread.values()].reduce((sum, value) => sum + Number(value || 0), 0);
  }

  markUnread(threadId) {
    const key = String(threadId || 'default');
    this._setUnread(key, this.unread(key) + 1);
  }

  addMessage(senderName, text, image, isMe, platform = 'intercom', media = null, threadId = this._activeThread, extra = {}) {
    this._seq = (this._seq || 0) + 1;
    const message = {
      key: this._seq,
      senderName,
      text,
      image,
      media,
      isMe,
      platform,
      // Chat extras (v2.50.0): id for reactions, how it was written
      mid: extra.mid || null,
      via: extra.via || null,
      reactions: {},
      // Context menu (v2.51.0)
      reply: extra.reply || null,
      fwd: Boolean(extra.fwd),
      secure: Boolean(extra.secure),
      // Who sent it (station id) – only they may edit or delete it (v2.52.0)
      from: extra.from || null,
      edited: false,
      deleted: false,
      ts: Date.now(),
      failed: false,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    const key = String(threadId || 'default');
    const messages = this._threadMessages(key);
    messages.push(message);
    if (!isMe && key !== this._activeThread) {
      this._setUnread(key, this.unread(key) + 1);
    }
    if (key === this._activeThread) this._messages = messages;
    return message;
  }

  /** Set or remove (emoji '') the reaction of one person; true if the message is known. */
  applyReaction(threadId, mid, who, emoji) {
    const message = this._threadMessages(threadId).find((m) => m.mid === mid);
    if (!message) return false;
    if (emoji) message.reactions[who] = emoji;
    else delete message.reactions[who];
    return true;
  }

  /** Edit by the original sender ('me' for our own); true if applied. */
  applyEdit(threadId, mid, who, text) {
    const m = this._threadMessages(threadId).find((x) => x.mid === mid);
    if (!m || m.deleted || !m.text) return false;
    if (who === 'me' ? !m.isMe : (m.isMe || m.from !== who)) return false;
    m.text = text;
    m.edited = true;
    return true;
  }

  /** "Für alle löschen" by the original sender. */
  applyDelete(threadId, mid, who) {
    const m = this._threadMessages(threadId).find((x) => x.mid === mid);
    if (!m || m.deleted) return false;
    if (who === 'me' ? !m.isMe : (m.isMe || m.from !== who)) return false;
    if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    Object.assign(m, { deleted: true, text: null, image: null, media: null, reply: null, reactions: {} });
    const key = String(threadId || 'default');
    if (this._pins && this._pins.get(key) === mid) this._pins.delete(key);
    return true;
  }

  setPin(threadId, mid) {
    if (!this._pins) this._pins = new Map();
    const key = String(threadId || 'default');
    if (mid) this._pins.set(key, mid);
    else this._pins.delete(key);
  }

  pinned(threadId = this._activeThread) {
    return this._pins ? this._pins.get(String(threadId || 'default')) || null : null;
  }

  /** "Löschen für mich": removes the message from this device only. */
  deleteMessage(threadId, key) {
    const messages = this._threadMessages(threadId);
    const i = messages.findIndex((m) => m.key === key);
    if (i < 0) return false;
    const [m] = messages.splice(i, 1);
    if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    return true;
  }

  _menuHtml(m) {
    const canReact = Boolean(m.mid && !m.failed && !m.deleted && this.onReact);
    const mine = m.reactions ? m.reactions.me : '';
    const src = caChatMediaSrc(m.media);
    const img = caSafeImageSrc(m.image);
    const acts = [];
    const age = Date.now() - (m.ts || 0);
    const live = Boolean(m.mid && !m.deleted && !m.failed);
    if (!m.deleted && this.canReply && this.canReply()) acts.push(['reply', 'mdi:reply-outline', caT('Antworten')]);
    if (m.text) acts.push(['copy', 'mdi:content-copy', caT('Kopieren')]);
    if (m.text || img || src) acts.push(['forward', 'mdi:share-outline', caT('Weiterleiten')]);
    if (img || src) acts.push(['save', 'mdi:download-outline', caT('Speichern')]);
    if (live && m.isMe && m.text && age < CA_EDIT_WINDOW_MS) acts.push(['edit', 'mdi:pencil-outline', caT('Bearbeiten')]);
    if (live) {
      const isPinned = this.pinned() === m.mid;
      acts.push([isPinned ? 'unpin' : 'pin', isPinned ? 'mdi:pin-off-outline' : 'mdi:pin-outline', isPinned ? caT('Loslösen') : caT('Anheften')]);
    }
    if (!m.deleted && this.extraActs) acts.push(...this.extraActs(m));
    acts.push(['info', 'mdi:information-outline', caT('Info')]);
    if (live && m.isMe && age < CA_UNSEND_WINDOW_MS) acts.push(['unsend', 'mdi:delete-forever-outline', caT('Für alle löschen')]);
    acts.push(['delete', 'mdi:delete-outline', caT('Löschen für mich')]);
    return `${canReact ? `<div class="chat-menu-reacts" role="toolbar" aria-label="${caT('Reaktion wählen')}">${CA_REACTIONS.map((e) => `<button type="button" data-react-mid="${this._escape(m.mid)}" data-emoji="${e}" class="${e === mine ? 'mine' : ''}" aria-label="${e}">${e}</button>`).join('')}</div>` : ''}
      <div class="chat-menu-acts" role="menu">${acts.map(([act, icon, label]) => `<button type="button" role="menuitem" data-menu-act="${act}" class="${act === 'delete' || act === 'unsend' ? 'danger' : ''}"><ha-icon icon="${icon}"></ha-icon><span>${label}</span></button>`).join('')}</div>`;
  }

  _openMenu(listElement, bubble) {
    const old = listElement.querySelector('.chat-menu');
    const key = Number(bubble.dataset.key);
    if (old) {
      old.remove();
      if (Number(old.dataset.key) === key) return;
    }
    const message = this._messages.find((m) => m.key === key);
    if (!message) return;
    const menu = document.createElement('div');
    menu.className = `chat-menu ${bubble.classList.contains('outgoing') ? 'outgoing' : 'incoming'}`;
    menu.dataset.key = String(key);
    menu.innerHTML = this._menuHtml(message);
    bubble.insertAdjacentElement('afterend', menu);
    const rect = menu.getBoundingClientRect();
    const box = listElement.getBoundingClientRect();
    if (rect.bottom > box.bottom) listElement.scrollTop += rect.bottom - box.bottom + 8;
    const first = menu.querySelector('button');
    if (first) first.focus({ preventScroll: true });
  }

  _reactionsHtml(m) {
    const counts = new Map();
    Object.values(m.reactions || {}).forEach((e) => counts.set(e, (counts.get(e) || 0) + 1));
    if (!counts.size) return '';
    const mine = (m.reactions || {}).me;
    return `<div class="chat-reactions">${[...counts.entries()].map(([e, n]) => `<button type="button" class="chat-reaction${e === mine ? ' mine' : ''}" data-react-mid="${this._escape(m.mid)}" data-emoji="${this._escape(e)}" title="${e === mine ? caT('Deine Reaktion – antippen zum Entfernen') : caT('Reaktion')}" aria-label="${this._escape(e)} ${n}">${this._escape(e)}${n > 1 ? ` <span>${n}</span>` : ''}</button>`).join('')}</div>`;
  }

  _viaHtml(m) {
    if (m.via === 'voice' && m.text) return ` <ha-icon class="ca-i chat-via" icon="mdi:microphone" title="${caT('Gesprochen (diktiert)')}"></ha-icon>`;
    if (m.via === 'typed' && m.text) return ` <ha-icon class="ca-i chat-via" icon="mdi:keyboard-outline" title="${caT('Geschrieben')}"></ha-icon>`;
    if (m.via === 'camera') return ` <ha-icon class="ca-i chat-via" icon="mdi:camera" title="${caT('Live-Kamerabild')}"></ha-icon>`;
    return '';
  }

  clear(threadId = this._activeThread) {
    const key = String(threadId || 'default');
    const messages = this._threadMessages(key);
    messages.forEach((m) => {
      if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    });
    messages.length = 0;
    this._setUnread(key, 0);
    if (key === this._activeThread) this._messages = messages;
  }

  // Video / voice message bubble (v2.12.0)
  _mediaHtml(m) {
    const md = m.media;
    const src = caChatMediaSrc(md);
    const label = md.kind === 'video' ? '🎬 Video' : (md.kind === 'voice' ? caT('🎤 Sprachnachricht') : '🎵 Audio');
    const dur = md.duration ? ` · ${Math.floor(md.duration / 60)}:${String(Math.round(md.duration % 60)).padStart(2, '0')}` : '';
    const meta = `<div class="chat-media-meta">${label}${dur}${md.size ? ` · ${caMsgSize(md.size)}` : ''}</div>`;
    if (md.error || md.until <= Date.now()) return `${meta}<div class="chat-media-note">${caT('Nicht mehr verfügbar')}</div>`;
    if (!src) return `${meta}<div class="chat-media-note">${m.isMe ? caT('Wird gesendet …') : caT('Wird geladen …')}</div>`;
    const name = md.name || (md.kind === 'video' ? 'video' : caT('sprachnachricht'));
    const player = md.kind === 'video'
      ? `<video class="chat-video" data-key="${m.key}" controls playsinline preload="metadata" src="${this._escape(src)}"></video>`
      : `<audio class="chat-audio" data-key="${m.key}" controls preload="metadata" src="${this._escape(src)}"></audio>`;
    return `${meta}${player}<a class="chat-dl" href="${this._escape(src)}" download="${this._escape(name)}">${caT('Herunterladen')}</a>`;
  }

  renderMessages(listElement) {
    if (!listElement) return;
    // Re-rendering replaces the players: keep a running one going (v2.12.0)
    const playing = new Map();
    listElement.querySelectorAll('audio[data-key], video[data-key]').forEach((el) => {
      if (el.currentTime > 0) playing.set(el.dataset.key, { el, t: el.currentTime, on: !el.paused });
    });
    if (!this._messages.length) {
      listElement.innerHTML = `<div class="chat-empty">${caT('Noch keine Nachrichten. Schreib etwas oder schick ein Foto, Video oder eine Sprachnachricht.')}</div>`;
      return;
    }
    const messagesById = new Map(this._messages.map((m) => [m.mid, m]));
    const pinMid = this.pinned();
    const pinMsg = pinMid ? this._messages.find((x) => x.mid === pinMid && !x.deleted) : null;
    const pinBar = pinMsg
      ? `<div class="chat-pinned" data-jump="${this._escape(pinMid)}" role="button" tabindex="0" title="${caT('Zur angehefteten Nachricht')}"><ha-icon class="ca-i" icon="mdi:pin"></ha-icon><span><b>${this._escape(pinMsg.isMe ? caT('Du') : pinMsg.senderName)}</b> ${this._escape(caMessagePreview(pinMsg))}</span></div>`
      : '';
    listElement.innerHTML = pinBar + this._messages.map((m) => {
      let badge = '';
      if (m.platform === 'telegram') {
        badge = '<span class="ca-msg-badge ca-badge-telegram"><ha-icon class="ca-i" icon="mdi:send-circle-outline"></ha-icon> Telegram</span>';
      } else if (m.platform === 'whatsapp') {
        badge = `<span class="ca-msg-badge ca-badge-whatsapp"><ha-icon class="ca-i" icon="mdi:whatsapp"></ha-icon> WhatsApp</span>`;
      } else if (m.platform === 'signal') {
        badge = '<span class="ca-msg-badge ca-badge-signal"><ha-icon class="ca-i" icon="mdi:message-lock-outline"></ha-icon> Signal</span>';
      } else if (m.platform === 'system') {
        badge = '<span class="ca-msg-badge ca-badge-system"><ha-icon class="ca-i" icon="mdi:home-assistant"></ha-icon> System</span>';
      }
      const hasMenu = Boolean(this.onAction);
      const quotedMessage = m.reply?.mid ? messagesById.get(m.reply.mid) : null;
      const quoteAuthor = (quotedMessage && !quotedMessage.isMe && quotedMessage.senderName) || m.reply?.name || '';
      const quote = m.reply
        ? `<div class="chat-quote"${m.reply.mid ? ` data-jump="${this._escape(m.reply.mid)}" role="button" tabindex="0" title="${caT('Zur Nachricht springen')}"` : ''}><b>${this._escape(quoteAuthor)}</b><span>${this._escape(caChatDisplayText(m.reply))}</span></div>`
        : '';
      return `
        <div class="chat-bubble ${m.isMe ? 'outgoing' : 'incoming'}${hasMenu ? ' can-react' : ''}" data-key="${m.key}"${m.mid ? ` data-mid="${this._escape(m.mid)}"` : ''}>
          ${hasMenu ? `<button type="button" class="chat-react-btn" data-menu-open="${m.key}" title="${caT('Reagieren, antworten, kopieren …')}" aria-label="${caT('Nachrichtenmenü')}" aria-haspopup="menu"><ha-icon icon="mdi:chevron-down"></ha-icon></button>` : ''}
          ${m.fwd ? `<div class="chat-fwd"><ha-icon class="ca-i" icon="mdi:share"></ha-icon> ${caT('Weitergeleitet')}</div>` : ''}
          <div class="chat-sender">
            ${badge}
            ${this._escape(m.isMe && m.senderName === 'Ich' ? caT('Ich') : m.senderName)} • ${m.time}${this._viaHtml(m)}${m.edited && !m.deleted ? ` · <i>${caT('bearbeitet')}</i>` : ''}
          </div>
          ${m.deleted ? `<div class="chat-text chat-deleted"><ha-icon class="ca-i" icon="mdi:cancel"></ha-icon> ${m.isMe ? caT('Du hast diese Nachricht gelöscht') : caT('Diese Nachricht wurde gelöscht')}</div>` : ''}
          ${quote}
          ${m.text ? `<div class="chat-text">${this._escape(caChatDisplayText(m))}</div>` : ''}
          ${caSafeImageSrc(m.image) ? `<img class="chat-img" src="${caSafeImageSrc(m.image)}" alt="${caT('Foto von {0} – antippen zum Vergrößern', this._escape(m.senderName))}" role="button" tabindex="0" />` : ''}
          ${m.media ? this._mediaHtml(m) : ''}
          ${m.failed ? `<div class="chat-failed">${caT('Nicht zugestellt')}</div>` : ''}
          ${this._reactionsHtml(m)}
        </div>
      `;
    }).join('');
    playing.forEach((state, key) => {
      let el = listElement.querySelector(`audio[data-key="${key}"], video[data-key="${key}"]`);
      if (!el) return;
      if (el.getAttribute('src') === state.el.getAttribute('src') || caFullyBuffered(state.el)) {
        el.replaceWith(state.el);
        el = state.el;
      } else el.currentTime = state.t;
      if (state.on) el.play().catch(() => {});
    });
    listElement.scrollTop = listElement.scrollHeight;
    // Photos get their height only once loaded: scroll again then (v2.11.42)
    listElement.querySelectorAll('img.chat-img').forEach((img) => {
      if (!img.complete) {
        img.addEventListener('load', () => { listElement.scrollTop = listElement.scrollHeight; }, { once: true });
      }
    });
    if (!listElement._caReactBound) {
      // Message menu like WhatsApp (v2.51.0): long press, right click or the
      // small arrow; reactions on top, actions below
      listElement._caReactBound = true;
      let press = null;
      const cancelPress = () => { if (press) { clearTimeout(press.timer); press = null; } };
      listElement.addEventListener('pointerdown', (ev) => {
        if (ev.pointerType === 'mouse' || !this.onAction) return;
        const bubble = ev.target.closest && ev.target.closest('.chat-bubble[data-key]');
        if (!bubble || ev.target.closest('audio, video, a, button')) return;
        cancelPress();
        press = {
          x: ev.clientX,
          y: ev.clientY,
          timer: setTimeout(() => {
            press = null;
            listElement._caSuppressClick = Date.now();
            if (navigator.vibrate) navigator.vibrate(15);
            this._openMenu(listElement, bubble);
          }, CA_LONG_PRESS_MS),
        };
      });
      listElement.addEventListener('pointermove', (ev) => {
        if (press && Math.hypot(ev.clientX - press.x, ev.clientY - press.y) > 10) cancelPress();
      });
      ['pointerup', 'pointercancel', 'pointerleave'].forEach((type) => listElement.addEventListener(type, cancelPress));
      listElement.addEventListener('contextmenu', (ev) => {
        const bubble = ev.target.closest && ev.target.closest('.chat-bubble[data-key]');
        if (!bubble || !this.onAction || ev.target.closest('audio, video, a')) return;
        ev.preventDefault();
        cancelPress();
        // iOS fires contextmenu after our own long press: do not toggle it shut
        if (listElement._caSuppressClick && Date.now() - listElement._caSuppressClick < 800) return;
        this._openMenu(listElement, bubble);
      });
      listElement.addEventListener('click', (ev) => {
        const t = ev.target;
        if (listElement._caSuppressClick && Date.now() - listElement._caSuppressClick < 600 && !(t.closest && t.closest('.chat-menu'))) {
          ev.stopPropagation();
          ev.preventDefault();
          return;
        }
        const old = listElement.querySelector('.chat-menu');
        const openBtn = t.closest && t.closest('[data-menu-open]');
        if (openBtn) {
          ev.stopPropagation();
          this._openMenu(listElement, openBtn.closest('.chat-bubble'));
          return;
        }
        const jump = t.closest && t.closest('[data-jump]');
        if (jump) {
          const target = listElement.querySelector(`.chat-bubble[data-mid="${CSS.escape(jump.dataset.jump)}"]`);
          if (target) {
            target.scrollIntoView({ block: 'center', behavior: 'smooth' });
            target.classList.add('flash');
            setTimeout(() => target.classList.remove('flash'), 1200);
          }
          return;
        }
        const pick = t.closest && t.closest('[data-react-mid]');
        if (pick && this.onReact) {
          ev.stopPropagation();
          const mid = pick.dataset.reactMid;
          const message = this._messages.find((m) => m.mid === mid);
          const mine = message && message.reactions ? message.reactions.me : '';
          const emoji = pick.dataset.emoji === mine ? '' : pick.dataset.emoji;
          if (old) old.remove();
          this.onReact(mid, emoji);
          return;
        }
        const act = t.closest && t.closest('[data-menu-act]');
        if (act && old) {
          ev.stopPropagation();
          const message = this._messages.find((m) => m.key === Number(old.dataset.key));
          old.remove();
          if (message && this.onAction) this.onAction(act.dataset.menuAct, message);
          return;
        }
        if (old && !(t.closest && t.closest('.chat-menu'))) old.remove();
      });
      listElement.addEventListener('keydown', (ev) => {
        if (ev.key === 'Escape') {
          const old = listElement.querySelector('.chat-menu');
          if (old) old.remove();
        }
      });
    }
    if (!listElement._caZoomBound) {
      listElement._caZoomBound = true;
      const zoom = (ev) => {
        const img = ev.target.closest && ev.target.closest('img.chat-img');
        if (!img) return;
        if (ev.type === 'keydown' && ev.key !== 'Enter' && ev.key !== ' ') return;
        ev.preventDefault();
        caDialog(listElement.getRootNode(), { title: caT('Foto'), image: img.getAttribute('src'), confirmText: caT('Schließen'), cancelText: '' });
      };
      listElement.addEventListener('click', zoom);
      listElement.addEventListener('keydown', zoom);
    }
  }

  captureSnapshot(videoElement) {
    if (!videoElement) return null;
    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth || 640;
    canvas.height = videoElement.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.85);
  }

  _escape(str) {
    return caEscape(str);
  }
}

