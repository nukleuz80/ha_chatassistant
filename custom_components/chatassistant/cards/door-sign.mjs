/**
 * QR doorbell: talk to a visitor without an account, set up signs, read messages.
 *
 * Loaded by the card only when needed. Everything a visitor or administrator
 * typed is set as text, never as HTML. There is no door opener on purpose:
 * the person ringing may be anywhere.
 */

export const TEXTS = {
  de: {
    title: 'QR-Klingel', ringing: 'Jemand klingelt per QR-Code', accept: 'Annehmen', acceptVideo: 'Mit Bild annehmen', decline: 'Ablehnen',
    connecting: 'Verbindung wird aufgebaut …', connected: 'Verbunden', hangup: 'Auflegen', mute: 'Mikrofon aus', unmute: 'Mikrofon an',
    gone: 'Der Besucher ist nicht mehr da.', taken: 'Der Besuch ist schon beendet oder wurde auf einem anderen Gerät angenommen.',
    relay: 'Keine Verbindung: Der TURN-Server ist nicht erreichbar. Ohne ihn würde der Besucher deine IP-Adresse sehen.',
    failed: 'Die Verbindung ist fehlgeschlagen.', noMic: 'Kein Mikrofon. Du kannst nur zuhören.', close: 'Schließen',
    remote: 'Der Besucher kann überall sein, nicht nur an deiner Tür.',
    intro: 'Besucher scannen das Schild mit der Handykamera und klingeln ohne App und Konto. Antwortet niemand, können sie eine Nachricht hinterlassen.',
    warnTitle: 'Bevor du einschaltest',
    warnAddress: 'Der QR-Code enthält die Internetadresse deines Home Assistant. Wer ihn scannt, findet damit auch deine Anmeldeseite.',
    warn2fa: 'Schalte für alle Konten die Zwei-Faktor-Anmeldung ein: Home Assistant → Profil → Sicherheit.',
    warnPhoto: 'Ein Foto des Schilds reicht, um von überall zu klingeln. Wird es lästig, erstelle einen neuen Code.',
    warnIp: 'Nimmst du an, kann der Besucher deine öffentliche IP-Adresse sehen. Mit einem eigenen TURN-Server passiert das nicht.',
    warnRelay: 'Dein TURN-Server ist eingerichtet. Besucher sehen nur seine Adresse, nicht deine.',
    understood: 'Verstanden, Besucher dürfen diese Seite ohne Anmeldung öffnen',
    noAddress: 'Home Assistant hat keine Adresse aus dem Internet. Trage sie unter Einstellungen → System → Netzwerk ein, sonst gibt es keinen QR-Code.',
    noHttps: 'Die Adresse beginnt nicht mit https. Besucher können dann klingeln und schreiben, aber nicht sprechen.',
    add: 'Neues Schild', name: 'Name auf der Seite', nameHint: 'Sieht jeder, der scannt. Nimm keinen Namen, den Fremde nicht kennen sollen.', namePlaceholder: 'Haustür',
    stations: 'Diese Geräte klingeln', all: 'Alle Geräte', chosen: 'Ausgewählte Geräte', noStations: 'Keine Geräte online',
    save: 'Speichern', create: 'Schild erstellen', edit: 'Bearbeiten', cancel: 'Abbrechen', back: 'Zurück',
    active: 'Aktiv', paused: 'Pausiert', pause: 'Pausieren', resume: 'Fortsetzen',
    print: 'Drucken', png: 'Bild speichern', newCode: 'Neuer Code', remove: 'Löschen', copy: 'Link kopieren', copied: 'Link kopiert',
    newCodeAsk: 'Neuen Code erstellen? Alle gedruckten Schilder gelten sofort nicht mehr, laufende Gespräche enden.',
    removeAsk: 'Schild löschen? Der gedruckte Code gilt dann sofort nicht mehr.',
    printText: 'Zum Klingeln scannen', messages: 'Nachrichten an der Tür', noMessages: 'Keine Nachrichten.', removeAll: 'Alle löschen',
    removeAllAsk: 'Alle Nachrichten an der Tür löschen?', removeMessageAsk: 'Diese Nachricht löschen?', voice: 'Sprachnachricht',
    error: 'Das hat nicht geklappt.', loading: 'Wird geladen …', yes: 'Ja',
  },
  en: {
    title: 'QR doorbell', ringing: 'Somebody rings by QR code', accept: 'Accept', acceptVideo: 'Accept with video', decline: 'Decline',
    connecting: 'Connecting …', connected: 'Connected', hangup: 'Hang up', mute: 'Microphone off', unmute: 'Microphone on',
    gone: 'The visitor has left.', taken: 'The visit has ended or was accepted on another device.',
    relay: 'No connection: the TURN server cannot be reached. Without it the visitor would see your IP address.',
    failed: 'The connection failed.', noMic: 'No microphone. You can only listen.', close: 'Close',
    remote: 'The visitor can be anywhere, not only at your door.',
    intro: 'Visitors scan the sign with their phone camera and ring without an app or account. If nobody answers they can leave a message.',
    warnTitle: 'Before you switch it on',
    warnAddress: 'The QR code contains the internet address of your Home Assistant. Whoever scans it can also find your login page.',
    warn2fa: 'Turn on two-factor authentication for all accounts: Home Assistant → Profile → Security.',
    warnPhoto: 'A photo of the sign is enough to ring from anywhere. If it becomes a nuisance, create a new code.',
    warnIp: 'If you accept, the visitor can see your public IP address. This does not happen with your own TURN server.',
    warnRelay: 'Your TURN server is set up. Visitors only see its address, not yours.',
    understood: 'I understand that visitors may open this page without logging in',
    noAddress: 'Home Assistant has no internet address. Enter it under Settings → System → Network, otherwise there is no QR code.',
    noHttps: 'The address does not start with https. Visitors can then ring and write, but not talk.',
    add: 'New sign', name: 'Name on the page', nameHint: 'Everyone who scans can see it. Do not use a name strangers should not know.', namePlaceholder: 'Front door',
    stations: 'These devices ring', all: 'All devices', chosen: 'Selected devices', noStations: 'No devices online',
    save: 'Save', create: 'Create sign', edit: 'Edit', cancel: 'Cancel', back: 'Back',
    active: 'Active', paused: 'Paused', pause: 'Pause', resume: 'Resume',
    print: 'Print', png: 'Save picture', newCode: 'New code', remove: 'Delete', copy: 'Copy link', copied: 'Link copied',
    newCodeAsk: 'Create a new code? All printed signs stop working at once and running calls end.',
    removeAsk: 'Delete this sign? The printed code stops working at once.',
    printText: 'Scan to ring', messages: 'Messages at the door', noMessages: 'No messages.', removeAll: 'Delete all',
    removeAllAsk: 'Delete all messages at the door?', removeMessageAsk: 'Delete this message?', voice: 'Voice message',
    error: 'That did not work.', loading: 'Loading …', yes: 'Yes',
  },
};

const STYLE = `
  :host { all: initial; font-family: var(--ha-font-family-body, var(--paper-font-body1_-_font-family, Roboto, sans-serif)); font-size: 16px; line-height: 1.45; color: var(--primary-text-color, #212121); }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  .box { background: var(--ha-card-background, var(--card-background-color, #fff)); color: var(--primary-text-color, #212121); border: 1px solid var(--divider-color, #ddd); border-radius: 20px; box-shadow: 0 8px 32px rgb(0 0 0 / .35); padding: 20px; }
  .call { position: fixed; z-index: 2147482000; left: 50%; transform: translateX(-50%); bottom: max(16px, env(safe-area-inset-bottom)); width: min(420px, calc(100vw - 24px)); max-height: calc(100dvh - 32px); overflow: auto; text-align: center; }
  dialog { width: min(560px, calc(100vw - 24px)); max-width: none; max-height: calc(100dvh - 32px); overflow: auto; font: inherit; }
  dialog::backdrop { background: rgb(0 0 0 / .55); }
  h2 { margin: 0; font-size: 1.25rem; overflow-wrap: anywhere; }
  h3 { margin: 0; font-size: 1.05rem; overflow-wrap: anywhere; }
  p { margin: 8px 0; }
  small, .sub { color: var(--secondary-text-color, #666); }
  small { display: block; margin-top: 6px; font-size: .85rem; }
  .head { display: flex; align-items: center; gap: 8px; }
  .head h2 { flex: 1; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  .row > button { flex: 1 1 130px; }
  .item { border: 1px solid var(--divider-color, #ddd); border-radius: 14px; padding: 14px; margin-top: 12px; }
  button { min-height: 44px; padding: 8px 14px; border: 1px solid var(--divider-color, #bbb); border-radius: 22px; background: none; color: inherit; font: inherit; font-weight: 500; cursor: pointer; }
  button.main { border-color: transparent; background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
  button.small { flex: none; }
  button:disabled { opacity: .5; cursor: default; }
  button:focus-visible, input:focus-visible { outline: 3px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
  video { display: block; width: 100%; max-height: 42dvh; margin-top: 12px; border-radius: 14px; background: #000; object-fit: contain; }
  img.qr { display: block; width: 180px; height: 180px; margin: 12px auto; border-radius: 8px; background: #fff; }
  .warn { border-left: 4px solid var(--warning-color, #ffa600); padding: 4px 0 4px 12px; margin-top: 12px; }
  .warn ul { margin: 6px 0; padding-left: 20px; }
  .error { color: var(--error-color, #db4437); }
  label { display: flex; align-items: center; gap: 10px; min-height: 44px; }
  label.field { display: block; margin-top: 12px; }
  input[type=text] { width: 100%; min-height: 44px; margin-top: 4px; padding: 8px 12px; border: 1px solid var(--divider-color, #bbb); border-radius: 10px; background: transparent; color: inherit; font: inherit; }
  input[type=checkbox], input[type=radio] { flex: none; width: 20px; height: 20px; accent-color: var(--primary-color, #03a9f4); }
  audio { width: 100%; margin-top: 8px; }
  .text { white-space: pre-wrap; overflow-wrap: anywhere; }
`;

/** DOM without HTML strings: text can never become markup. */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null) continue;
    if (key in node && key !== 'list') node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

/** The station's half. With a TURN server its own addresses stay private. */
export function connectionConfig(accepted) {
  return {
    iceServers: accepted.ice_servers || [],
    iceTransportPolicy: accepted.relay_only ? 'relay' : 'all',
  };
}

export function gathered(pc, ms = 5000) {
  return new Promise((resolve) => {
    let timer;
    const check = () => {
      if (pc.iceGatheringState !== 'complete') return;
      clearTimeout(timer);
      pc.removeEventListener('icegatheringstatechange', check);
      resolve();
    };
    timer = setTimeout(() => { pc.removeEventListener('icegatheringstatechange', check); resolve(); }, ms);
    pc.addEventListener('icegatheringstatechange', check);
    check();
  });
}

function host() {
  const node = document.createElement('div');
  node.attachShadow({ mode: 'open' }).append(el('style', { textContent: STYLE }));
  document.body.append(node);
  return node;
}

/**
 * Rings and calls on this station.
 * env: hass(), stationId(), german(), blocked(), ring(on), media(video)
 */
export class DoorSignCalls {
  constructor(env) {
    this.env = env;
    this.visit = null;
  }

  get active() {
    return Boolean(this.visit?.accepted);
  }

  get t() {
    return TEXTS[this.env.german() ? 'de' : 'en'];
  }

  send(visit, action, data = {}) {
    return this.env.hass().callWS({
      type: 'chatassistant/door_sign/call', station_id: visit.stationId, visit_id: visit.id, action, ...data,
    });
  }

  handle(event) {
    const visit = this.visit;
    if (event.action === 'ringing') {
      if ((visit && !visit.finished) || this.env.blocked()) return;
      if (visit) this.close(); // only the notice of the last visit
      this.visit = { id: event.visit_id, name: String(event.name || ''), media: event.media, stationId: this.env.stationId() };
      // The end may never arrive, for example when the connection drops
      const { visit: ringing } = this;
      if (event.seconds) {
        ringing.timer = setTimeout(() => {
          if (this.visit === ringing && !ringing.accepted) this.close();
        }, event.seconds * 1000);
      }
      this.render();
      this.env.ring(true);
      return;
    }
    if (event.action === 'sync') {
      // Back again: only visits the server still knows may go on ringing
      if (visit && !visit.accepted && !event.visits.includes(visit.id)) this.close();
      return;
    }
    if (!visit || visit.finished || visit.id !== event.visit_id) return;
    if (event.action === 'answer') void this.answer(visit, event.sdp);
    // While accept is still on its way, "claimed" may be about this station
    else if (['claimed', 'stopped'].includes(event.action) && !visit.accepted) this.close();
    else if (event.action === 'ended') {
      if (visit.accepted) this.finish(this.t.gone);
      else this.close();
    }
  }

  render() {
    const { visit, t } = this;
    visit.host ??= host();
    const button = (text, onclick, className = '') => el('button', { type: 'button', textContent: text, onclick, className });
    const parts = [el('h2', { textContent: visit.name }), el('p', { textContent: visit.status || t.ringing, role: 'status', className: visit.failed ? 'error' : '' })];
    if (visit.finished) parts.push(el('div', { className: 'row' }, button(t.close, () => this.close(), 'main')));
    else if (visit.accepted) {
      if (visit.hint) parts.push(el('small', { textContent: visit.hint }));
      visit.video ??= el('video', { autoplay: true, playsInline: true, hidden: true });
      parts.push(visit.video, el('div', { className: 'row' },
        visit.stream?.getAudioTracks().length ? button(visit.muted ? t.unmute : t.mute, () => this.mute()) : null,
        button(t.hangup, () => this.hangup())));
    } else {
      parts.push(el('small', { textContent: t.remote }), el('div', { className: 'row' },
        button(t.accept, () => this.accept(false), 'main'),
        button(t.acceptVideo, () => this.accept(true)),
        button(t.decline, () => this.decline())));
    }
    const box = el('section', { className: 'box call', role: 'alertdialog', 'aria-label': t.title }, parts);
    visit.box?.remove();
    visit.box = box;
    visit.host.shadowRoot.append(box);
    if (visit.video?.srcObject) visit.video.play().catch(() => {});
  }

  async accept(video) {
    const { visit, t } = this;
    visit.accepted = true;
    clearTimeout(visit.timer);
    visit.status = t.connecting;
    this.env.ring(false);
    this.render();
    // Ask for the microphone inside the click, some browsers need that.
    const media = this.env.media(video);
    media.catch(() => {});
    let accepted;
    try {
      accepted = await this.send(visit, 'accept');
    } catch {
      media.then((stream) => stream?.getTracks().forEach((track) => track.stop()), () => {});
      if (this.visit === visit) this.finish(t.taken);
      return;
    }
    const stream = await media.catch(() => null);
    if (this.visit !== visit || visit.finished) {
      stream?.getTracks().forEach((track) => track.stop());
      return;
    }
    visit.stream = stream;
    if (!stream?.getAudioTracks().length) visit.hint = t.noMic;
    try {
      const pc = visit.pc = new RTCPeerConnection(connectionConfig(accepted));
      const remote = new MediaStream();
      pc.ontrack = ({ track }) => {
        remote.addTrack(track);
        visit.video.srcObject = remote;
        if (track.kind === 'video') track.onunmute = () => { visit.video.hidden = false; };
        visit.video.play().catch(() => {});
      };
      pc.onconnectionstatechange = () => {
        if (this.visit !== visit || visit.finished) return;
        if (pc.connectionState === 'connected') { visit.status = t.connected; this.render(); }
        if (pc.connectionState === 'failed') { this.end(visit); this.finish(t.failed, true); }
      };
      const kinds = accepted.media === 'video' || stream?.getVideoTracks().length ? ['audio', 'video'] : ['audio'];
      for (const kind of kinds) {
        const track = stream?.getTracks().find((item) => item.kind === kind);
        if (track) pc.addTransceiver(track, { direction: 'sendrecv', streams: [stream] });
        else pc.addTransceiver(kind, { direction: 'recvonly' });
      }
      this.render();
      await pc.setLocalDescription(await pc.createOffer());
      await gathered(pc);
      if (this.visit !== visit || visit.finished) return;
      await this.send(visit, 'offer', { sdp: pc.localDescription.sdp });
    } catch (err) {
      if (this.visit !== visit || visit.finished) return;
      if (err?.code !== 'relay_unreachable' && err?.code !== 'gone') this.end(visit);
      this.finish(err?.code === 'relay_unreachable' ? t.relay : err?.code === 'gone' ? t.gone : t.failed, err?.code !== 'gone');
    }
  }

  async answer(visit, sdp) {
    try {
      await visit.pc?.setRemoteDescription({ type: 'answer', sdp });
    } catch {
      if (this.visit !== visit) return;
      this.end(visit);
      this.finish(this.t.failed, true);
    }
  }

  mute() {
    const { visit } = this;
    visit.muted = !visit.muted;
    visit.stream.getAudioTracks().forEach((track) => { track.enabled = !visit.muted; });
    this.render();
  }

  end(visit) {
    visit.hungUp = true;
    return this.send(visit, 'end').catch(() => {});
  }

  hangup() {
    void this.end(this.visit);
    this.close();
  }

  decline() {
    this.hangup();
  }

  stop(visit) {
    this.env.ring(false);
    visit.pc?.close();
    visit.stream?.getTracks().forEach((track) => track.stop());
    if (visit.video) visit.video.srcObject = null;
  }

  /** The call is over, but the reason stays readable. */
  finish(text, failed = false) {
    const { visit } = this;
    this.stop(visit);
    Object.assign(visit, { finished: true, status: text, failed });
    this.render();
    visit.timer = setTimeout(() => { if (this.visit === visit) this.close(); }, 8000);
  }

  close() {
    const { visit } = this;
    if (!visit) return;
    this.visit = null;
    clearTimeout(visit.timer);
    this.stop(visit);
    visit.host?.remove();
  }
}

function openDialog(title, t) {
  const node = host();
  const body = el('div');
  const error = el('p', { className: 'error', role: 'alert', hidden: true });
  const close = el('button', { type: 'button', className: 'small', textContent: t.close });
  const dialog = el('dialog', { className: 'box', 'aria-label': title }, el('div', { className: 'head' }, el('h2', { textContent: title }), close), error, body);
  close.onclick = () => dialog.close();
  dialog.onclose = () => node.remove();
  node.shadowRoot.append(dialog);
  dialog.showModal();
  const run = async (action) => {
    error.hidden = true;
    try {
      await action();
    } catch (err) {
      error.textContent = err?.message || t.error;
      error.hidden = false;
    }
  };
  // Every irreversible step is asked for in the dialog itself.
  const ask = (button, text, action) => {
    button.onclick = () => {
      const yes = el('button', { type: 'button', textContent: t.yes });
      const no = el('button', { type: 'button', textContent: t.cancel });
      const box = el('div', { className: 'warn' }, el('p', { textContent: text }), el('div', { className: 'row' }, yes, no));
      no.onclick = () => { box.remove(); button.disabled = false; button.focus(); };
      yes.onclick = () => { yes.disabled = true; void run(action).then(() => { box.remove(); button.disabled = false; }); };
      button.disabled = true;
      button.parentElement.after(box);
      no.focus();
    };
    return button;
  };
  return { dialog, body, run, ask };
}

/** A clean page with only the sign, so nothing of Home Assistant is printed. */
export function printSign(sign, t) {
  const frame = el('iframe', { title: t.print });
  frame.style.cssText = 'position:fixed;width:0;height:0;border:0;visibility:hidden';
  document.body.append(frame);
  const page = frame.contentDocument;
  const add = (tag, css, text = '') => {
    const node = page.createElement(tag);
    node.style.cssText = css;
    node.textContent = text;
    page.body.append(node);
    return node;
  };
  page.title = sign.name;
  page.body.style.cssText = 'margin:12mm;text-align:center;font-family:sans-serif;color:#000;background:#fff';
  add('h1', 'font-size:32pt;margin:0 0 6mm', sign.name);
  const img = add('img', 'width:90mm;height:90mm');
  add('p', 'font-size:22pt;margin:6mm 0 0', t.printText);
  const done = () => frame.remove();
  img.onload = () => {
    frame.contentWindow.onafterprint = done;
    frame.contentWindow.focus();
    frame.contentWindow.print();
    setTimeout(done, 120000);
  };
  img.src = sign.qr;
  return frame;
}

export async function signPng(sign, t) {
  const img = new Image();
  img.src = sign.qr;
  await img.decode();
  const canvas = el('canvas', { width: 1000, height: 1240 });
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#fff';
  ctx.fillRect(0, 0, 1000, 1240);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(img, 50, 160, 900, 900);
  ctx.fillStyle = '#000';
  ctx.textAlign = 'center';
  ctx.font = 'bold 72px sans-serif';
  ctx.fillText(sign.name, 500, 110, 900);
  ctx.font = '60px sans-serif';
  ctx.fillText(t.printText, 500, 1160, 900);
  return new Promise((resolve) => { canvas.toBlob(resolve, 'image/png'); });
}

/** Set up signs (administrators). stations: [{station_id, name}] */
export async function openSigns({ hass, german, stations }) {
  const t = TEXTS[german ? 'de' : 'en'];
  const { dialog, body, run, ask } = openDialog(t.title, t);
  const call = (type, data = {}) => hass().callWS({ type: `chatassistant/door_sign/${type}`, ...data });
  const button = (text, onclick, className = '') => el('button', { type: 'button', textContent: text, onclick, className });
  let relayOnly = false;

  const list = async () => {
    body.replaceChildren(el('p', { textContent: t.loading }));
    const data = await call('list');
    relayOnly = data.relay_only;
    const items = data.signs.map((sign) => {
      const save = (change) => call('save', { sign_id: sign.id, name: sign.name, stations: sign.stations, paused: sign.paused, ...change });
      const copy = button(t.copy, () => run(async () => { await navigator.clipboard.writeText(sign.url); copy.textContent = t.copied; }));
      return el('section', { className: 'item' },
        el('h3', { textContent: sign.name }),
        el('small', { textContent: sign.paused ? t.paused : t.active }),
        sign.qr ? el('img', { className: 'qr', src: sign.qr, alt: `${t.title}: ${sign.name}` }) : el('p', { className: 'warn', textContent: t.noAddress }),
        sign.url && !sign.url.startsWith('https://') ? el('p', { className: 'warn', textContent: t.noHttps }) : null,
        sign.qr ? el('div', { className: 'row' },
          button(t.print, () => printSign(sign, t), 'main'),
          button(t.png, () => run(async () => {
            const url = URL.createObjectURL(await signPng(sign, t));
            el('a', { href: url, download: 'qr.png' }).click();
            setTimeout(() => URL.revokeObjectURL(url), 10000);
          })),
          navigator.clipboard ? copy : null) : null,
        el('div', { className: 'row' },
          button(sign.paused ? t.resume : t.pause, () => run(async () => { await save({ paused: !sign.paused }); await list(); })),
          button(t.edit, () => edit(sign)),
          ask(button(t.newCode), t.newCodeAsk, async () => { await call('change', { sign_id: sign.id, action: 'new_code' }); await list(); }),
          ask(button(t.remove), t.removeAsk, async () => { await call('change', { sign_id: sign.id, action: 'delete' }); await list(); })));
    });
    body.replaceChildren(el('p', { className: 'sub', textContent: t.intro }), ...items,
      el('div', { className: 'row' }, button(t.add, () => edit(null), items.length ? '' : 'main'), button(t.messages, () => { dialog.close(); void openMessages({ hass, german }); })));
  };

  const edit = (sign) => {
    const name = el('input', { type: 'text', maxLength: 60, value: sign?.name || '', placeholder: t.namePlaceholder });
    const chosen = new Set(sign?.stations || []);
    // Devices that are offline right now stay selected.
    const known = new Map(stations().map((item) => [item.station_id, item.name || item.station_id]));
    chosen.forEach((id) => { if (!known.has(id)) known.set(id, id); });
    const all = el('input', { type: 'radio', name: 'stations', checked: !chosen.size });
    const some = el('input', { type: 'radio', name: 'stations', checked: chosen.size > 0 });
    const boxes = el('div', { hidden: !chosen.size }, known.size ? [...known].map(([id, label]) => {
      const box = el('input', { type: 'checkbox', checked: chosen.has(id) });
      box.onchange = () => { if (box.checked) chosen.add(id); else chosen.delete(id); check(); };
      return el('label', {}, box, label);
    }) : el('small', { textContent: t.noStations }));
    const agreed = el('input', { type: 'checkbox' });
    const save = button(sign ? t.save : t.create, () => run(async () => {
      save.disabled = true;
      try {
        await call('save', {
          ...(sign ? { sign_id: sign.id, paused: sign.paused } : { accept_public: agreed.checked }),
          name: name.value.trim(), stations: some.checked ? [...chosen] : [],
        });
        await list();
      } finally { check(); }
    }), 'main');
    const check = () => { save.disabled = !name.value.trim() || (some.checked && !chosen.size) || (!sign && !agreed.checked); };
    all.onchange = some.onchange = () => { boxes.hidden = !some.checked; check(); };
    name.oninput = agreed.onchange = check;
    body.replaceChildren(
      el('label', { className: 'field' }, t.name, name),
      el('small', { textContent: t.nameHint }),
      el('div', { role: 'radiogroup', 'aria-label': t.stations }, el('p', { textContent: t.stations }), el('label', {}, all, t.all), el('label', {}, some, t.chosen), boxes),
      ...(sign ? [] : [
        el('section', { className: 'warn' }, el('h3', { textContent: t.warnTitle }),
          el('ul', {}, [t.warnAddress, t.warn2fa, t.warnPhoto, relayOnly ? t.warnRelay : t.warnIp].map((text) => el('li', { textContent: text })))),
        el('label', {}, agreed, t.understood),
      ]),
      el('div', { className: 'row' }, save, button(t.cancel, () => run(list))));
    check();
    name.focus();
  };

  await run(list);
  return dialog;
}

/** Messages belong to the household, administrators can delete them. */
export async function openMessages({ hass, german }) {
  const t = TEXTS[german ? 'de' : 'en'];
  const { dialog, body, run, ask } = openDialog(t.messages, t);
  const load = async (data = {}) => {
    const { messages } = await hass().callWS({ type: 'chatassistant/door_sign/messages', ...data });
    const admin = hass().user?.is_admin;
    const time = new Intl.DateTimeFormat(german ? 'de-DE' : hass().locale?.language || 'en', { dateStyle: 'medium', timeStyle: 'short' });
    const remove = (text, question, value) => el('div', { className: 'row' }, ask(el('button', { type: 'button', textContent: text }), question, () => load({ delete: value })));
    body.replaceChildren(...(messages.length ? messages.map((message) => {
      const item = el('section', { className: 'item' },
        el('h3', { textContent: message.sign_name }), el('small', { textContent: time.format(message.created * 1000) }),
        message.text ? el('p', { className: 'text', textContent: message.text }) : null);
      if (message.voice) {
        const audio = el('audio', { controls: true, preload: 'none', 'aria-label': t.voice });
        void run(async () => {
          audio.src = (await hass().callWS({ type: 'auth/sign_path', path: `/api/chatassistant/door_message/${message.id}`, expires: 3600 })).path;
        });
        item.append(audio);
      }
      if (admin) item.append(remove(t.remove, t.removeMessageAsk, message.id));
      return item;
    }) : [el('p', { textContent: t.noMessages })]), ...(admin && messages.length > 1 ? [remove(t.removeAll, t.removeAllAsk, true)] : []));
  };
  await run(load);
  return dialog;
}
