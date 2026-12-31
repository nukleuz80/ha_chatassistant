/**
 * Interpret at the door (administrators, Eufy only).
 *
 * Loaded by the card only when needed. What a visitor says is set as text,
 * never as HTML, and disappears with this view.
 */

export const TEXTS = {
  de: {
    translate: 'Übersetzen', choose: 'Welche Sprache spricht der Besuch?', more: 'Mehr Sprachen', end: 'Übersetzung beenden',
    speakOnly: 'nur Ansagen', visitor: 'Besuch', you: 'Du', type: 'Antwort schreiben', send: 'Senden',
    record: '{0} sprechen', recording: 'Fertig, übersetzen', again: 'Weiter zuhören',
    connecting: 'Klingel wird geweckt …', speaking: 'Die Tür spricht …', listening: 'Hört dem Besuch zu',
    translating: 'Übersetzt …', paused: 'Bereit für deine Antwort',
    pending: 'wird übersetzt', spoken: 'gesprochen', failed: 'nicht gesprochen, bitte noch einmal',
    unheard: 'Nichts verstanden, bitte noch einmal', untranslated: 'Übersetzung nicht möglich',
    hint: 'Automatische Übersetzung, sie kann falsch sein. ChatAssistant speichert nichts davon.',
    broken: 'Die Übersetzung an der Tür wurde unterbrochen.', busy: 'An der Tür spricht schon jemand.',
    rejected: 'Das ging gerade nicht. Bitte noch einmal.', microphone: 'Das Mikrofon ist nicht verfügbar.',
  },
  en: {
    translate: 'Translate', choose: 'Which language does the visitor speak?', more: 'More languages', end: 'End translation',
    speakOnly: 'announcements only', visitor: 'Visitor', you: 'You', type: 'Write an answer', send: 'Send',
    record: 'Speak {0}', recording: 'Done, translate', again: 'Keep listening',
    connecting: 'Waking the doorbell …', speaking: 'The door is speaking …', listening: 'Listening to the visitor',
    translating: 'Translating …', paused: 'Ready for your answer',
    pending: 'being translated', spoken: 'spoken', failed: 'not spoken, please try again',
    unheard: 'Nothing understood, please try again', untranslated: 'Could not be translated',
    hint: 'Automatic translation, it can be wrong. ChatAssistant stores none of it.',
    broken: 'The translation at the door was interrupted.', busy: 'Somebody is already talking at the door.',
    rejected: 'That did not work just now. Please try again.', microphone: 'The microphone is not available.',
  },
};

const RECENT = 'chatassistant_door_languages';
const SHOWN = 6;
export const MAX_SAMPLES = 15 * 16000;

export const CSS = `
  .ca-translate { display: grid; gap: 10px; }
  .ca-translate [hidden] { display: none !important; }
  .ca-translate-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ca-translate-row > button { flex: 1 1 auto; }
  .ca-translate small { color: var(--secondary-text-color); font-size: .75rem; }
  .ca-translate select, .ca-translate input {
    flex: 1 1 140px; min-width: 0; min-height: 44px; padding: 0 10px; box-sizing: border-box;
    font: inherit; font-size: 16px; color: var(--primary-text-color); background: var(--card-background-color);
    border: 1px solid var(--ca-border); border-radius: var(--ca-r-sm);
  }
  .ca-translate-log { display: grid; gap: 8px; max-height: 40vh; overflow-y: auto; }
  .ca-translate-log:empty { display: none; }
  .ca-translate-line { padding: 8px 10px; border-radius: var(--ca-r-sm); background: var(--ca-surface-1); overflow-wrap: anywhere; }
  .ca-translate-line.home { margin-inline-start: 24px; }
  .ca-translate-line.guest { margin-inline-end: 24px; border: 1px solid var(--ca-border); }
  .ca-translate-line p { margin: 2px 0; font-size: var(--ca-fs-md); font-weight: 600; }
  .ca-translate-line.guest p { font-size: 1.15rem; }
  .ca-translate-status { font-weight: 600; font-size: var(--ca-fs-sm); }
`;

/** Names in the language of the card; an unknown code stays a code. */
export function languageName(code, lang) {
  try {
    const name = new Intl.DisplayNames([lang], { type: 'language' }).of(code) || code;
    return name.charAt(0).toLocaleUpperCase(lang) + name.slice(1);
  } catch {
    return code;
  }
}

/** Last used languages first, then the order of the server. */
export function sortLanguages(languages, recent) {
  const rank = (item) => {
    const at = recent.indexOf(item.code);
    return at < 0 ? recent.length : at;
  };
  return [...languages].sort((a, b) => rank(a) - rank(b));
}

function recentLanguages() {
  try {
    const list = JSON.parse(localStorage.getItem(RECENT) || '[]');
    return Array.isArray(list) ? list.filter((code) => typeof code === 'string').slice(0, 5) : [];
  } catch {
    return [];
  }
}

function remember(code) {
  try {
    localStorage.setItem(RECENT, JSON.stringify([code, ...recentLanguages().filter((item) => item !== code)].slice(0, 5)));
  } catch { /* Private windows may refuse storage. */ }
}

/** One answer from the microphone as 16 kHz PCM, at most 15 seconds. */
export async function record(capture, onFull) {
  const context = new AudioContext({ sampleRate: 16000 });
  let stream;
  try {
    [stream] = await Promise.all([
      capture({ audio: { echoCancellation: true, channelCount: 1 } }), context.resume(),
    ]);
  } catch (err) {
    context.close().catch(() => {});
    throw err;
  }
  const samples = new Int16Array(MAX_SAMPLES);
  let length = 0, open = true;
  const source = context.createMediaStreamSource(stream);
  const node = context.createScriptProcessor(2048, 1, 1);
  source.connect(node);
  node.connect(context.destination);
  node.onaudioprocess = (event) => {
    if (!open) return;
    for (const value of event.inputBuffer.getChannelData(0)) {
      if (length === samples.length) break;
      samples[length++] = Math.max(-32768, Math.min(32767, value * 32768));
    }
    if (length === samples.length) onFull();
  };
  return () => {
    open = false;
    node.disconnect();
    source.disconnect();
    stream.getTracks().forEach((track) => track.stop());
    context.close().catch(() => {});
    return new Uint8Array(samples.buffer, 0, length * 2);
  };
}

function element(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

/**
 * Put the translator into `host`.
 *
 * deps: { hass, stationId, camera, lang, capture, base64, toast, onActive, onMute }
 * onActive(true/false): a conversation runs. onMute: keep the door out of the own microphone.
 * Returns { start, dispose }.
 */
export function openTranslate(host, deps) {
  const { camera, capture, base64, toast } = deps;
  const lang = deps.lang === 'de' ? 'de' : 'en';
  const t = TEXTS[lang];
  const offer = camera.translate;
  let live = null, disposed = false;

  const root = element('div', { className: 'ca-set-group ca-translate' });
  const languages = element('div', { className: 'ca-translate-row' });
  languages.setAttribute('role', 'group');
  languages.setAttribute('aria-label', t.choose);
  const question = element('small', { textContent: t.choose });
  const status = element('div', { className: 'ca-translate-status', hidden: true });
  status.setAttribute('role', 'status');
  const log = element('div', { className: 'ca-translate-log' });
  log.setAttribute('role', 'log');
  const answers = element('div', { className: 'ca-camera-quick', hidden: true });
  const free = element('form', { className: 'ca-translate-row', hidden: true });
  const speak = element('button', { type: 'button', textContent: t.record.replace('{0}', languageName(offer.home, lang)) });
  speak.setAttribute('aria-pressed', 'false');
  const input = element('input', { type: 'text', maxLength: 300, placeholder: t.type, autocomplete: 'off' });
  input.setAttribute('aria-label', t.type);
  const again = element('button', { type: 'button', textContent: t.again, hidden: true });
  const stop = element('button', { type: 'button', textContent: t.end, hidden: true });
  const hint = element('small', { textContent: t.hint });
  root.append(question, languages, status, log, again, answers, free, stop, hint);
  host.replaceChildren(element('style', { textContent: CSS }), root);

  const send = async (action, value = '') => {
    if (!live?.event) return false;
    try {
      await deps.hass().callWS({
        type: 'chatassistant/door_translate', station_id: deps.stationId, event_id: live.event, action, value,
      });
      return true;
    } catch {
      if (!disposed) toast(t.rejected, 'error');
      return false;
    }
  };

  const chips = () => {
    const sorted = sortLanguages(offer.languages, recentLanguages());
    const label = (item) => languageName(item.code, lang) + (item.hear ? '' : ` (${t.speakOnly})`);
    languages.replaceChildren(...sorted.slice(0, SHOWN).map((item) => {
      const button = element('button', { type: 'button', textContent: label(item) });
      button.dataset.language = item.code;
      button.setAttribute('aria-pressed', String(live?.language === item.code));
      button.onclick = () => choose(item.code);
      return button;
    }));
    if (sorted.length <= SHOWN) return;
    const select = element('select', {}, element('option', { value: '', textContent: t.more }));
    select.setAttribute('aria-label', t.more);
    select.append(...sorted.slice(SHOWN).map((item) => element('option', { value: item.code, textContent: label(item) })));
    select.onchange = () => { if (select.value) choose(select.value); };
    languages.append(select);
  };

  const draw = (state) => {
    status.hidden = false;
    status.textContent = t[state.phase] || t.connecting;
    log.replaceChildren(...(state.lines || []).map((line) => {
      const mine = line.who === 'home';
      const node = element('div', { className: `ca-translate-line ${mine ? 'home' : 'guest'}` },
        element('small', { textContent: mine ? t.you : t.visitor }));
      const main = line.text || (mine ? '' : line.other);
      if (main) node.append(element('p', { textContent: main, dir: 'auto' }));
      if (line.other && line.other !== main) {
        const other = element('small', { textContent: line.other, dir: 'auto' });
        other.lang = state.language;
        node.append(other);
      }
      const note = {
        translating: t.pending, speaking: t.speaking, spoken: `✓ ${t.spoken}`, failed: t.failed,
        unheard: t.unheard, untranslated: t.untranslated,
      }[line.state];
      if (note) node.append(element('div', {}, element('small', { textContent: note })));
      return node;
    }));
    log.scrollTop = log.scrollHeight;
    const hears = offer.languages.find((item) => item.code === state.language)?.hear;
    again.hidden = state.phase !== 'paused' || !hears;
  };

  const finishRecording = async (keep) => {
    const current = live?.recording;
    if (!current) return;
    live.recording = null;
    speak.setAttribute('aria-pressed', 'false');
    speak.textContent = t.record.replace('{0}', languageName(offer.home, lang));
    deps.onMute?.(false);
    const finish = await current.catch(() => null);
    const pcm = finish?.();
    if (keep && pcm?.length) await send('audio', base64(pcm));
  };

  const end = (state) => {
    const current = live;
    if (!current) return;
    void finishRecording(false);
    live = null;
    current.unsubscribe?.().catch(() => {});
    answers.hidden = free.hidden = again.hidden = stop.hidden = status.hidden = true;
    question.hidden = false;
    if (!disposed) chips();
    deps.onActive?.(false);
    if (state && !disposed) toast(t[state], 'error');
  };

  const update = (current, state) => {
    if (live !== current || disposed) return;
    current.event = state.event_id;
    if (current.language !== state.language) {
      current.language = state.language;
      chips();
    }
    draw(state);
    if (state.phase === 'failed') end('broken');
    else if (state.phase === 'ended') end();
  };

  async function choose(code) {
    if (disposed) return;
    if (live) {
      if (live.language !== code && await send('language', code)) remember(code);
      return;
    }
    remember(code);
    const current = live = { language: code };
    log.replaceChildren();
    question.hidden = true;
    answers.hidden = stop.hidden = status.hidden = false;
    free.hidden = !offer.text;
    status.textContent = t.connecting;
    chips();
    deps.onActive?.(true);
    try {
      const unsubscribe = await deps.hass().connection.subscribeMessage((state) => update(current, state), {
        type: 'chatassistant/door_translate', station_id: deps.stationId, profile_id: camera.id, action: 'start', value: code,
        // A reconnect must not silently open the visitor's microphone again.
      }, { resubscribe: false });
      if (live === current) current.unsubscribe = unsubscribe;
      else unsubscribe().catch(() => {});
    } catch (err) {
      if (live === current) end(err?.code === 'busy' ? 'busy' : 'broken');
    }
  }

  answers.replaceChildren(...offer.phrases.map(({ key, text }) => {
    const button = element('button', { type: 'button', textContent: text });
    button.dataset.phrase = key;
    button.onclick = () => send('phrase', key);
    return button;
  }));
  const submit = element('button', { type: 'submit', textContent: t.send });
  if (offer.voice && window.AudioContext && navigator.mediaDevices?.getUserMedia) free.append(speak);
  free.append(input, submit);
  free.onsubmit = async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (text && await send('text', text) && input.value.trim() === text) input.value = '';
  };
  speak.onclick = async () => {
    if (!live) return;
    if (live.recording) return finishRecording(true);
    const current = live;
    speak.setAttribute('aria-pressed', 'true');
    speak.textContent = t.recording;
    deps.onMute?.(true);
    const recording = current.recording = record(capture, () => finishRecording(true));
    try {
      await recording;
    } catch {
      if (current.recording === recording) {
        await finishRecording(false);
        if (live === current) toast(t.microphone, 'error');
      }
    }
  };
  again.onclick = () => send('listen');
  stop.onclick = () => end();
  const lost = () => end('broken');
  const connection = deps.hass().connection;
  connection.addEventListener?.('disconnected', lost);
  const leave = () => end();
  window.addEventListener('pagehide', leave);
  chips();

  return {
    start: choose,
    dispose() {
      if (disposed) return;
      disposed = true;
      connection.removeEventListener?.('disconnected', lost);
      window.removeEventListener('pagehide', leave);
      end();
      host.replaceChildren();
    },
  };
}
