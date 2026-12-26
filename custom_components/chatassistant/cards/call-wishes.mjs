/**
 * Waiting calls: the wish in the contact row and the question on the other device.
 *
 * Loaded by the card only when needed. Names are set as text, never as HTML.
 * Home Assistant decides when both are free; "now" places a normal call, so
 * microphone and camera open only after this tap.
 */

export const TEXTS = {
  de: {
    ask: '{0} möchte mit dir sprechen. Passt es gerade?', askVideo: '{0} möchte dich per Video sprechen. Passt es gerade?',
    now: 'Jetzt anrufen', later: 'In 10 Minuten', notToday: 'Heute nicht', close: 'Schließen',
    offer: '{0} ist gerade nicht erreichbar. Verbinden, sobald ihr beide Zeit habt?', yes: 'Ja, verbinden', no: 'Nein',
    added: 'Gemerkt: Sobald ihr beide Zeit habt, wird {0} gefragt.', cancelled: 'Der wartende Anruf ist gelöscht.',
    over: 'Der wartende Anruf an {0} ist für heute beendet.', someone: 'Jemand',
    wish_not_today: 'Heute nicht mehr. Morgen kannst du es wieder versuchen.',
    wish_limit: 'Es warten schon fünf Anrufe. Lösche zuerst einen davon.',
    wish_not_possible: 'Für diese Station geht das nicht.', wish_over: 'Die Frage ist nicht mehr offen.',
    wish_waiting: 'Gerade ist besetzt. Du wirst noch einmal gefragt.', failed: 'Das hat nicht geklappt. Versuche es noch einmal.',
  },
  en: {
    ask: '{0} would like to talk to you. Is now a good time?', askVideo: '{0} would like a video call with you. Is now a good time?',
    now: 'Call now', later: 'In 10 minutes', notToday: 'Not today', close: 'Close',
    offer: '{0} is not available right now. Connect you as soon as you both have time?', yes: 'Yes, connect', no: 'No',
    added: 'Noted: {0} is asked as soon as you both have time.', cancelled: 'The waiting call is deleted.',
    over: 'The waiting call to {0} is over for today.', someone: 'Someone',
    wish_not_today: 'Not today any more. You can try again tomorrow.',
    wish_limit: 'Five calls are waiting already. Delete one of them first.',
    wish_not_possible: 'This is not possible for this station.', wish_over: 'The question is no longer open.',
    wish_waiting: 'The line is busy right now. You will be asked again.', failed: 'That did not work. Please try again.',
  },
};

const STYLE = `
.ca-wish { position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%);
  z-index: 10055; box-sizing: border-box; width: min(calc(100vw - 24px), 440px); padding: 16px; border-radius: 20px;
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #000); box-shadow: 0 6px 28px rgba(0,0,0,.35); }
.ca-wish p { margin: 0 0 12px; font-weight: 500; line-height: 1.4; overflow-wrap: anywhere; }
.ca-wish div { display: flex; flex-wrap: wrap; gap: 8px; }
.ca-wish button { flex: 1 1 auto; min-height: 44px; padding: 8px 14px; border: none; border-radius: 22px; cursor: pointer;
  font: inherit; background: var(--secondary-background-color, #eee); color: inherit; }
.ca-wish button.main { flex-basis: 100%; background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); font-weight: 600; }
.ca-wish button:focus-visible { outline: 3px solid var(--primary-text-color, #000); outline-offset: 2px; }
/* A notice, such as "busy", must not cover the question. */
.ca-toasts:has(~ .ca-wish), .ca-wish ~ .ca-toasts { top: max(16px, env(safe-area-inset-top)); bottom: auto; }`;

export class CallWishes {
  /** host: { ws(message), root(), call(id, name, mode), busy(), change(list), toast(text, kind) } */
  constructor(host, german) {
    this.host = host;
    this.t = TEXTS[german ? 'de' : 'en'];
    this.list = [];
    this.bar = null;
  }

  text(key, name) {
    return this.t[key].replace('{0}', () => name || this.t.someone);
  }

  failed(err) {
    this.host.toast(this.t[String(err?.code).startsWith('wish_') ? err.code : ''] ?? this.t.failed, 'error');
  }

  update(list) {
    this.list = Array.isArray(list) ? list : [];
    this.host.change(this.list);
  }

  /** After every connection: the open wishes, and a question that came meanwhile. */
  async sync() {
    const { wishes, question } = await this.host.ws({ type: 'chatassistant/call_wish/list' });
    this.update(wishes);
    if (question) this.ask(question);
    else if (this.bar?.wish) this.close();
  }

  event(event) {
    if (event.action === 'list') this.update(event.wishes);
    else if (event.action === 'ask') this.ask(event);
    else if (event.action === 'close' && this.bar?.wish === event.wish_id) this.close();
    else if (event.action === 'over') this.host.toast(this.text('over', event.target_name), 'info');
  }

  close() {
    this.bar?.el.remove();
    this.bar = null;
  }

  show(text, buttons, wish) {
    const root = this.host.root();
    if (!root) return;
    this.close();
    const el = document.createElement('div');
    el.className = 'ca-wish';
    el.setAttribute('role', 'alertdialog');
    el.setAttribute('aria-label', text);
    const style = document.createElement('style');
    style.textContent = STYLE;
    const line = document.createElement('p');
    line.textContent = text;
    const row = document.createElement('div');
    for (const [label, action, main] of buttons) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      if (main) button.className = 'main';
      button.addEventListener('click', () => { this.close(); void action?.(); });
      row.append(button);
    }
    el.append(style, line, row);
    root.append(el);
    this.bar = { el, wish };
  }

  /** During a call nobody is interrupted: without an answer it asks again later. */
  ask(question) {
    if (this.host.busy()) return;
    const answer = (value) => () => this.answer(question, value);
    this.show(this.text(question.call_mode === 'video' ? 'askVideo' : 'ask', question.caller_name), [
      [this.t.now, answer('now'), true], [this.t.later, answer('later')], [this.t.notToday, answer('not_today')],
    ], question.wish_id);
  }

  /** The mode comes from the question: it is what the person has agreed to. */
  async answer({ wish_id, caller_name, call_mode }, answer) {
    try {
      const { call } = await this.host.ws({ type: 'chatassistant/call_wish/answer', wish_id, answer });
      if (call) this.host.call(call.target_id, caller_name || this.t.someone, call_mode === 'video' ? 'video' : 'audio');
    } catch (err) { this.failed(err); }
  }

  /** The other side could not take the call. */
  offer(target, name, mode) {
    if (this.bar || this.list.some((wish) => wish.target_id === target)) return;
    this.show(this.text('offer', name), [[this.t.yes, () => this.add(target, name, mode), true], [this.t.no]]);
  }

  async add(target_id, name, call_mode) {
    try {
      await this.host.ws({ type: 'chatassistant/call_wish/add', target_id, call_mode });
      this.host.toast(this.text('added', name), 'success');
    } catch (err) { this.failed(err); }
  }

  async cancel(wish_id) {
    try {
      await this.host.ws({ type: 'chatassistant/call_wish/cancel', wish_id });
      this.host.toast(this.t.cancelled, 'info');
    } catch (err) { this.failed(err); }
  }
}
