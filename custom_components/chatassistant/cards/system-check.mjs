/**
 * System check for this device: measure video calls, then suggest what helps.
 *
 * Loaded by the card only when needed. Everything stays in this browser: ten
 * short summaries without names or addresses. A missing value is never read as
 * good or bad, and nothing here may ever disturb a call.
 */

export const STORE_KEY = 'chatassistant_system_check';
export const SAMPLE_MS = 5000;
export const MIN_SECONDS = 60;
// A connection starts small and grows; that throttling is normal.
const WARMUP_MS = 30000;
const MIN_LIMITED_SECONDS = 30;
const MAX_CALLS = 10;
const MAX_AGE_MS = 30 * 86400000;
const MIN_PACKETS = 1000;
/** From this value on a call is conspicuous (docs/KONZEPT_systemcheck.md). */
export const LIMITS = { cpu: 30, bandwidth: 30, dropped: 5, loss: 3, rtt: 300 };
const BATTERY_LOW = 30;
const NUMBERS = ['cpu', 'bandwidth', 'dropped', 'loss', 'rtt', 'width', 'height', 'fps'];
const WIKI = 'https://github.com/nukleuz80/ha_chatassistant/wiki/';

export const TEXTS = {
  de: {
    title: 'Systemcheck', close: 'Schließen', again: 'Neu prüfen', checking: 'Wird geprüft …',
    noCalls: 'Dieses Gerät · noch kein Videoanruf gemessen', oneCall: 'Dieses Gerät · 1 Videoanruf gemessen', calls: 'Dieses Gerät · {0} Videoanrufe gemessen',
    allGood: 'Zurzeit gibt es keine Vorschläge.',
    apply: 'Übernehmen', undo: 'Rückgängig', hide: 'Ausblenden', show: 'Wieder anzeigen', ask: 'Jetzt fragen', guide: 'Anleitung öffnen',
    applied: '„Sparsam“ ist eingeschaltet und gilt ab dem nächsten Videoanruf.',
    good: 'In Ordnung', unknown: 'Nicht messbar', hidden: 'Ausgeblendet',
    camera: 'Kamerabild bei Videoanrufen', standard: 'Standard', saver: 'Sparsam',
    real: 'Zuletzt lieferte die Kamera {0}.', realSize: '{0} × {1}', realFps: '{0} × {1} mit {2} Bildern pro Sekunde',
    realLater: 'Den echten Wert siehst du hier nach dem nächsten Videoanruf ab einer Minute.',
    realBigger: 'Diese Kamera liefert mehr als verlangt, „Sparsam“ hilft hier nur wenig.',
    cpu: 'Kamerabild ist zu groß für dieses Gerät', cpuValue: '{0} % der Zeit gedrosselt',
    cpuText: 'Das Gerät kommt mit dem Verarbeiten nicht nach. „Sparsam“ sendet 640 × 360 mit 15 Bildern pro Sekunde.',
    cpuSaver: 'Auch „Sparsam“ ist für dieses Gerät zu viel. Schalte Videofilter aus oder rufe ohne Kamera an.',
    bandwidth: 'Leitung ist zu schmal für das Kamerabild', bandwidthValue: '{0} % der Zeit gedrosselt',
    bandwidthText: '„Sparsam“ sendet 640 × 360 mit 15 Bildern pro Sekunde und braucht weniger Bandbreite.',
    bandwidthSaver: 'Auch „Sparsam“ ist für diese Verbindung zu viel. Stell das Gerät testweise näher an den Router.',
    dropped: 'Empfangenes Video ruckelt', droppedValue: '{0} % der Bilder verworfen',
    droppedText: 'Das Gerät kann nicht alle Bilder zeigen. Es hilft, wenn die Gegenstelle „Sparsam“ einschaltet.',
    loss: 'Verbindung ist unzuverlässig', lossValue: '{0} % Paketverlust',
    lossText: 'Ton und Bild können aussetzen. Möglich ist schwaches WLAN auf einer der beiden Seiten. Stell das Gerät testweise näher an den Router.',
    rtt: 'Gespräche kommen verzögert an', rttValue: '{0} ms hin und zurück',
    rttText: 'Ab etwa 300 ms fällt man sich leicht ins Wort. Prüfe, ob ein VPN oder das Mobilfunknetz dazwischen liegt.',
    rttRelay: 'Die Verbindung lief über einen Vermittlungsserver (TURN). Das kostet Zeit. Prüfe, ob beide Geräte im selben Netz sind, wenn beide zu Hause stehen.',
    battery: 'Akku reicht vielleicht nicht für die Nacht', batteryValue: '{0} %, lädt nicht',
    batteryText: 'Dieses Gerät wurde als Babyphone gestartet. Schließ das Ladekabel an.',
    secure: 'Verbindung ist nicht sicher', secureValue: 'kein HTTPS',
    secureText: 'Der Browser sperrt Mikrofon und Kamera. Du kannst nur zuhören. Öffne Home Assistant über HTTPS.',
    microphone: 'Mikrofon ist gesperrt', cameraAccess: 'Kamera ist gesperrt', notifications: 'Mitteilungen sind gesperrt',
    blocked: 'im Browser blockiert',
    microphoneText: 'Andere hören dich nicht. Erlaube das Mikrofon in den Einstellungen des Browsers oder der App für diese Seite.',
    cameraAccessText: 'Andere sehen dich nicht. Erlaube die Kamera in den Einstellungen des Browsers oder der App für diese Seite.',
    notificationsText: 'Anrufe in einem verdeckten Tab kannst du übersehen. Erlaube Mitteilungen in den Einstellungen des Browsers für diese Seite.',
    names: {
      cpu: 'Rechenleistung', bandwidth: 'Bandbreite beim Senden', dropped: 'Empfangenes Video', loss: 'Paketverlust', rtt: 'Verzögerung',
      battery: 'Akku', secure: 'Sichere Verbindung', microphone: 'Mikrofon', cameraAccess: 'Kamera', notifications: 'Mitteilungen', wifi: 'WLAN-Empfang',
    },
    fewCalls: 'Dafür braucht es zwei Videoanrufe ab einer Minute.', fewSaver: 'Mit der aktuellen Kameraeinstellung fehlen noch Videoanrufe ab einer Minute.',
    noValue: 'Dieser Browser nennt den Wert nicht.', notAsked: 'Der Browser hat noch nicht gefragt.', inCall: 'Das geht erst nach dem laufenden Gespräch.',
    noWifi: 'Kein Browser nennt die Signalstärke.', granted: 'erlaubt', secureGood: 'HTTPS', batteryGood: '{0} %', batteryCharging: '{0} %, lädt',
    askFailed: 'Die Freigabe wurde nicht erteilt.',
    privacy: 'Die Messwerte bleiben in diesem Browser, höchstens zehn Anrufe und 30 Tage. Namen und Adressen werden nicht gespeichert. Von selbst ändert sich nichts.',
    clear: 'Messwerte löschen', cleared: 'Messwerte gelöscht.',
  },
  en: {
    title: 'System check', close: 'Close', again: 'Check again', checking: 'Checking …',
    noCalls: 'This device · no video call measured yet', oneCall: 'This device · 1 video call measured', calls: 'This device · {0} video calls measured',
    allGood: 'There are no suggestions right now.',
    apply: 'Apply', undo: 'Undo', hide: 'Hide', show: 'Show again', ask: 'Ask now', guide: 'Open guide',
    applied: '“Economical” is on and applies from the next video call.',
    good: 'All good', unknown: 'Not measurable', hidden: 'Hidden',
    camera: 'Camera picture in video calls', standard: 'Standard', saver: 'Economical',
    real: 'Last time the camera delivered {0}.', realSize: '{0} × {1}', realFps: '{0} × {1} at {2} frames per second',
    realLater: 'The real value appears here after the next video call of at least one minute.',
    realBigger: 'This camera delivers more than requested, so “Economical” helps only a little here.',
    cpu: 'Camera picture is too large for this device', cpuValue: 'throttled {0}% of the time',
    cpuText: 'The device cannot keep up with processing. “Economical” sends 640 × 360 at 15 frames per second.',
    cpuSaver: 'Even “Economical” is too much for this device. Turn off video filters or call without the camera.',
    bandwidth: 'Connection is too slow for the camera picture', bandwidthValue: 'throttled {0}% of the time',
    bandwidthText: '“Economical” sends 640 × 360 at 15 frames per second and needs less bandwidth.',
    bandwidthSaver: 'Even “Economical” is too much for this connection. Try moving the device closer to the router.',
    dropped: 'Received video stutters', droppedValue: '{0}% of frames dropped',
    droppedText: 'The device cannot show every frame. It helps if the other side turns on “Economical”.',
    loss: 'Connection is unreliable', lossValue: '{0}% packet loss',
    lossText: 'Sound and picture may drop out. Weak Wi-Fi on either side is possible. Try moving the device closer to the router.',
    rtt: 'Calls arrive with a delay', rttValue: '{0} ms round trip',
    rttText: 'From about 300 ms people start talking over each other. Check whether a VPN or a mobile network is in between.',
    rttRelay: 'The connection went through a relay server (TURN), which costs time. If both devices are at home, check whether they are on the same network.',
    battery: 'Battery may not last the night', batteryValue: '{0}%, not charging',
    batteryText: 'This device was started as a baby monitor. Plug in the charger.',
    secure: 'Connection is not secure', secureValue: 'no HTTPS',
    secureText: 'The browser blocks the microphone and camera, so you can only listen. Open Home Assistant over HTTPS.',
    microphone: 'Microphone is blocked', cameraAccess: 'Camera is blocked', notifications: 'Notifications are blocked',
    blocked: 'blocked in the browser',
    microphoneText: 'Others cannot hear you. Allow the microphone for this page in the browser or app settings.',
    cameraAccessText: 'Others cannot see you. Allow the camera for this page in the browser or app settings.',
    notificationsText: 'You may miss calls in a hidden tab. Allow notifications for this page in the browser settings.',
    names: {
      cpu: 'Processing power', bandwidth: 'Bandwidth when sending', dropped: 'Received video', loss: 'Packet loss', rtt: 'Delay',
      battery: 'Battery', secure: 'Secure connection', microphone: 'Microphone', cameraAccess: 'Camera', notifications: 'Notifications', wifi: 'Wi-Fi signal',
    },
    fewCalls: 'This needs two video calls of at least one minute.', fewSaver: 'There are not enough video calls of at least one minute with the current camera setting.',
    noValue: 'This browser does not report the value.', notAsked: 'The browser has not asked yet.', inCall: 'This works only after the current call.',
    noWifi: 'No browser reports the signal strength.', granted: 'allowed', secureGood: 'HTTPS', batteryGood: '{0}%', batteryCharging: '{0}%, charging',
    askFailed: 'Access was not granted.',
    privacy: 'Measurements stay in this browser, at most ten calls and 30 days. Names and addresses are not stored. Nothing changes by itself.',
    clear: 'Delete measurements', cleared: 'Measurements deleted.',
  },
};

// ---------- Store ----------

const number = (value) => (typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null);
const plain = (value) => (value && typeof value === 'object' && !Array.isArray(value) ? value : {});

/** The measurements of this browser. Anything unexpected or too old is left out. */
export function readStore(now = Date.now()) {
  let raw;
  try { raw = JSON.parse(localStorage.getItem(STORE_KEY)); } catch { /* blocked or damaged */ }
  raw = plain(raw);
  const calls = (Array.isArray(raw.calls) ? raw.calls : [])
    .filter((call) => number(call?.at) !== null && number(call.seconds) !== null && now - call.at < MAX_AGE_MS)
    .slice(-MAX_CALLS)
    .map((call) => ({
      at: call.at, seconds: call.seconds, saver: call.saver === true, relay: call.relay === true,
      ...Object.fromEntries(NUMBERS.map((key) => [key, number(call[key])])),
    }));
  const hidden = Object.fromEntries(Object.entries(plain(raw.hidden)).filter(([, value]) => number(value) !== null));
  return { calls, hidden, open: { calls: raw.open?.calls === true, device: raw.open?.device === true } };
}

function writeStore(store) {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(store)); } catch { /* private mode: nothing is kept */ }
}

// ---------- Measuring ----------

/** One connection at one moment, reduced to the few counters that are needed. */
export function snapshot(stats, at) {
  const result = { at, out: null, reason: null, spent: null, frames: null, dropped: null, lost: null, received: null, rtt: null, relay: false };
  const add = (key, value) => { if (typeof value === 'number') result[key] = (result[key] ?? 0) + value; };
  const byId = new Map();
  let pairId = null;
  stats.forEach((report) => {
    byId.set(report.id, report);
    const video = (report.kind || report.mediaType) === 'video';
    if (report.type === 'transport' && report.selectedCandidatePairId) pairId = report.selectedCandidatePairId;
    else if (report.type === 'outbound-rtp' && video) {
      add('out', report.framesEncoded ?? report.bytesSent);
      if (report.qualityLimitationReason) result.reason = report.qualityLimitationReason;
      if (report.qualityLimitationDurations) result.spent = { ...report.qualityLimitationDurations };
    } else if (report.type === 'inbound-rtp') {
      add('lost', report.packetsLost);
      add('received', report.packetsReceived);
      if (!video) return;
      add('dropped', report.framesDropped);
      add('frames', report.framesReceived ?? (report.framesDecoded === undefined ? undefined : report.framesDecoded + (report.framesDropped || 0)));
    }
  });
  const pair = byId.get(pairId) || [...byId.values()].find((report) => report.type === 'candidate-pair'
    && (report.selected || (report.nominated && report.state === 'succeeded')));
  if (typeof pair?.currentRoundTripTime === 'number') result.rtt = pair.currentRoundTripTime * 1000;
  result.relay = [pair?.localCandidateId, pair?.remoteCandidateId].some((id) => byId.get(id)?.candidateType === 'relay');
  return result;
}

export function emptyTotals() {
  return { seconds: 0, inSeconds: 0, limited: { none: 0, cpu: 0, bandwidth: 0, other: 0 }, frames: 0, dropped: 0, droppedKnown: false, lost: 0, received: 0, rtt: 0, rttCount: 0, relay: 0 };
}

// Counters start again after a new negotiation; such a step says nothing.
const grown = (now, before) => (now === null || before === null || now < before ? null : now - before);

/** Add what happened between two snapshots. ownCamera: our picture is the camera and past the start. Returns the seconds with video. */
export function addStep(totals, before, now, ownCamera) {
  const seconds = (now.at - before.at) / 1000;
  if (seconds <= 0 || seconds > 4 * SAMPLE_MS / 1000) return 0;
  const sent = grown(now.out, before.out);
  const frames = grown(now.frames, before.frames);
  if (ownCamera && sent > 0) {
    if (now.spent && before.spent) {
      for (const key of Object.keys(totals.limited)) totals.limited[key] += grown(number(now.spent[key]), number(before.spent[key])) ?? 0;
    } else if (now.reason in totals.limited) totals.limited[now.reason] += seconds;
  }
  if (frames > 0) {
    const dropped = grown(now.dropped, before.dropped);
    totals.inSeconds += seconds;
    if (dropped !== null) {
      totals.frames += frames;
      totals.dropped += Math.min(dropped, frames);
      totals.droppedKnown = true;
    }
  }
  const received = grown(now.received, before.received);
  const lost = grown(now.lost, before.lost);
  if (received !== null && lost !== null) {
    totals.received += received;
    totals.lost += lost;
  }
  if (now.rtt !== null) {
    totals.rtt += now.rtt;
    totals.rttCount += 1;
    if (now.relay) totals.relay += 1;
  }
  return sent > 0 || frames > 0 ? seconds : 0;
}

/** What is kept of a call; null if it was too short to say anything. */
export function summarize(totals, { at, saver, camera, trustNone }) {
  if (totals.seconds < MIN_SECONDS) return null;
  const { cpu, bandwidth, none, other } = totals.limited;
  const limited = cpu + bandwidth + none + other;
  // Only Chromium is known to report the reason reliably. Elsewhere "never
  // throttled" may just mean "not reported".
  const known = limited >= MIN_LIMITED_SECONDS && (trustNone || cpu + bandwidth > 0);
  const percent = (part, whole) => Math.round((part / whole) * 1000) / 10;
  return {
    at, seconds: Math.round(totals.seconds), saver,
    cpu: known ? percent(cpu, limited) : null,
    bandwidth: known ? percent(bandwidth, limited) : null,
    dropped: totals.droppedKnown && totals.inSeconds >= MIN_SECONDS ? percent(totals.dropped, totals.frames) : null,
    loss: totals.received >= MIN_PACKETS ? percent(totals.lost, totals.lost + totals.received) : null,
    rtt: totals.rttCount ? Math.round(totals.rtt / totals.rttCount) : null,
    relay: totals.relay * 2 > totals.rttCount,
    width: number(camera?.width), height: number(camera?.height),
    fps: number(camera?.frameRate) === null ? null : Math.round(camera.frameRate),
  };
}

/**
 * Watch a video call. connections() lists the open RTCPeerConnections, camera()
 * is the camera track while its picture is really being sent, otherwise null.
 */
export function measureCall({ connections, camera, saver }) {
  const totals = emptyTotals();
  let last = new Map();
  let settings = null;
  let busy = false;
  let done = false;
  const since = new WeakMap(); // when each connection was first seen
  const forget = () => { last = new Map(); };
  const sample = async () => {
    if (busy || done) return;
    // Hidden pages throttle timers and drop frames on purpose.
    if (document.visibilityState === 'hidden') { forget(); return; }
    busy = true;
    const known = last;
    const track = camera();
    if (track) settings = track.getSettings?.() ?? settings;
    let ran = 0;
    const next = new Map();
    await Promise.all(connections().map(async (pc) => {
      try {
        const now = snapshot(await pc.getStats(), performance.now());
        next.set(pc, now);
        if (!since.has(pc)) since.set(pc, now.at);
        const settled = now.at - since.get(pc) > WARMUP_MS;
        const before = known.get(pc);
        // In a conference the seconds count once, not once per person.
        if (before && last === known && !done) ran = Math.max(ran, addStep(totals, before, now, Boolean(track) && settled));
      } catch { /* closed meanwhile or not supported: no value */ }
    }));
    totals.seconds += ran;
    if (last === known) last = next;
    busy = false;
  };
  const safeSample = () => sample().catch(() => { busy = false; });
  const timer = setInterval(safeSample, SAMPLE_MS);
  const stop = () => {
    if (done) return;
    done = true;
    clearInterval(timer);
    document.removeEventListener('visibilitychange', forget);
    window.removeEventListener('pagehide', stop);
    const call = summarize(totals, {
      at: Date.now(), saver, camera: settings, trustNone: /Chrom(e|ium)\//.test(navigator.userAgent),
    });
    if (!call) return;
    const store = readStore();
    store.calls = [...store.calls, call].slice(-MAX_CALLS);
    store.open.calls = evaluateCalls(store.calls, saver).some((check) => needsAttention(check, store.hidden));
    writeStore(store);
  };
  document.addEventListener('visibilitychange', forget);
  window.addEventListener('pagehide', stop);
  void safeSample();
  return { stop };
}

// ---------- Judging ----------

/** Two of the last three calls must be conspicuous; one outlier says nothing. */
export function evaluateCalls(calls, saver) {
  return Object.entries(LIMITS).map(([id, limit]) => {
    const depends = id === 'cpu' || id === 'bandwidth';
    const relevant = depends ? calls.filter((call) => call.saver === saver) : calls;
    const measured = relevant.filter((call) => call[id] !== null).slice(-3);
    if (measured.length < 2) {
      const reason = relevant.length >= 2 ? 'noValue' : depends && calls.length >= 2 ? 'fewSaver' : 'fewCalls';
      return { id, state: 'unknown', reason };
    }
    const conspicuous = measured.filter((call) => (id === 'cpu' || id === 'bandwidth' ? call[id] >= limit : call[id] > limit));
    const shown = conspicuous.length >= 2 ? conspicuous : measured;
    const value = shown.reduce((sum, call) => sum + call[id], 0) / shown.length;
    return {
      id, state: conspicuous.length >= 2 ? 'warn' : 'ok', value,
      ...(id === 'rtt' ? { relay: shown.filter((call) => call.relay).length * 2 > shown.length } : {}),
    };
  });
}

/** device: { secure, microphone, cameraAccess, notifications, battery }; a missing key is not checked, null is unknown. */
export function evaluateDevice(device) {
  const checks = [{ id: 'secure', state: device.secure ? 'ok' : 'warn', value: 1 }];
  for (const id of ['microphone', 'cameraAccess', 'notifications']) {
    // Without HTTPS the browser blocks them anyway; one hint is enough.
    if (!(id in device) || !device.secure) continue;
    const state = { granted: 'ok', denied: 'warn' }[device[id]] || 'unknown';
    checks.push({ id, state, value: 1, reason: ['prompt', 'default'].includes(device[id]) ? 'notAsked' : 'noValue' });
  }
  if ('battery' in device) {
    const { level = null, charging = null } = device.battery || {};
    const low = level !== null && level < BATTERY_LOW;
    checks.push({
      id: 'battery', level, charging, value: level === null ? 0 : 100 - level, reason: 'noValue',
      state: level === null || (low && charging === null) ? 'unknown' : low && !charging ? 'warn' : 'ok',
    });
  }
  checks.push({ id: 'wifi', state: 'unknown', reason: 'noWifi' });
  return checks;
}

/** A hidden suggestion comes back once its value is clearly worse. */
export function needsAttention(check, hidden) {
  if (check.state !== 'warn') return false;
  const before = hidden[check.id];
  if (before === undefined) return true;
  return check.value >= (check.id === 'battery' ? before + 10 : before * 1.5);
}

async function permission(name) {
  try { return (await navigator.permissions.query({ name })).state; } catch { return null; }
}

/** battery: function for a device that is used as baby monitor, otherwise undefined. */
export async function readDevice(battery) {
  const device = { secure: window.isSecureContext !== false };
  if (device.secure) [device.microphone, device.cameraAccess] = await Promise.all([permission('microphone'), permission('camera')]);
  // The Home Assistant apps have their own push and no browser notifications.
  if (typeof Notification === 'function') device.notifications = Notification.permission;
  if (battery) device.battery = await Promise.resolve().then(battery).catch(() => null);
  return device;
}

// ---------- Dialog ----------

const STYLE = `
  :host { all: initial; color-scheme: inherit; font-family: var(--ha-font-family-body, Roboto, "Noto Sans", sans-serif); font-size: 16px; line-height: 1.45; }
  * { box-sizing: border-box; }
  dialog {
    --line: color-mix(in srgb, var(--primary-text-color, #212121) 18%, transparent);
    --soft: color-mix(in srgb, var(--primary-text-color, #212121) 6%, transparent);
    --accent: var(--primary-color, #03a9f4);
    --fill: color-mix(in srgb, var(--accent) 70%, #000);
    --warn: var(--warning-color, #ffa600);
    width: min(640px, calc(100vw - 32px)); max-width: none; max-height: min(760px, calc(100dvh - 32px)); padding: 0;
    border: 1px solid var(--line); border-radius: 18px; overflow: hidden;
    background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121);
  }
  dialog[open] { display: grid; grid-template-rows: auto minmax(0, 1fr); }
  dialog::backdrop { background: rgba(0, 0, 0, .5); }
  header { display: flex; align-items: center; gap: 12px; padding: 12px 12px 12px 20px; border-bottom: 1px solid var(--line); }
  header div { flex: 1; min-width: 0; }
  h2, h3, p, ul { margin: 0; }
  h2 { font-size: 1.2rem; font-weight: 500; }
  h3 { font-size: 1.02rem; font-weight: 600; }
  small, .hint { color: var(--secondary-text-color, #5f6368); font-size: .88rem; }
  main { overflow-y: auto; padding: 0 20px 20px; }
  section { display: grid; gap: 8px; padding: 16px 0; border-bottom: 1px solid var(--line); justify-items: start; }
  section > p { overflow-wrap: anywhere; }
  .value {
    padding: 2px 10px; border: 1px solid var(--warn); border-radius: 6px; font-size: .88rem;
    background: color-mix(in srgb, var(--warn) 18%, transparent);
  }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; width: 100%; }
  button, a.button {
    display: inline-flex; align-items: center; justify-content: center; min-width: 44px; min-height: 44px; padding: 8px 18px;
    border: 1px solid var(--line); border-radius: 22px; cursor: pointer; text-decoration: none;
    background: var(--card-background-color, #fff); color: inherit; font: inherit; font-size: .92rem; font-weight: 500;
  }
  button.main { border-color: transparent; background: var(--fill); color: #fff; }
  button:disabled { opacity: .55; cursor: default; }
  button.close { padding: 0; border-color: transparent; font-size: 1.5rem; line-height: 1; }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  h3:focus { outline: none; }
  details { border-bottom: 1px solid var(--line); }
  summary { min-height: 48px; padding: 12px 0; cursor: pointer; }
  ul { padding: 0 0 12px; list-style: none; }
  li { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; padding: 8px 0; }
  li span { flex: 1; min-width: 180px; }
  li small { display: block; }
  footer { display: grid; gap: 12px; padding-top: 16px; justify-items: start; }
  @media (max-width: 700px) {
    dialog { width: 100vw; height: 100dvh; max-height: none; margin: 0; border: 0; border-radius: 0; }
    main { padding: 0 16px calc(16px + env(safe-area-inset-bottom)); }
    header { padding-left: 16px; }
    .actions > * { flex: 1; }
  }
`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null) continue;
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter(Boolean));
  return node;
}

/**
 * german, saver: { get(), set(on) }, battery (baby monitor only), inCall(),
 * ask(kind): ask the browser for microphone or camera, changed(): refresh the card.
 */
export async function openCheck({ german, saver, battery, inCall, ask, changed }) {
  const t = TEXTS[german ? 'de' : 'en'];
  const fill = (text, ...values) => values.reduce((result, value, index) => result.replace(`{${index}}`, value), text);
  const format = (value, digits = 1) => value.toLocaleString(german ? 'de' : 'en', { maximumFractionDigits: digits });
  const button = (text, onclick, props = {}) => el('button', { type: 'button', textContent: text, onclick, ...props });

  const host = document.createElement('div');
  const subtitle = el('small');
  const main = el('main');
  const status = el('p', { className: 'hint', role: 'status' });
  const dialog = el('dialog', { 'aria-label': t.title },
    el('header', {}, el('div', {}, el('h2', { textContent: t.title }), subtitle),
      button('×', () => dialog.close(), { className: 'close', 'aria-label': t.close })), main);
  host.attachShadow({ mode: 'open' }).append(el('style', { textContent: STYLE }), dialog);
  document.body.append(host);
  dialog.onclose = () => { host.remove(); changed(); };
  main.append(el('p', { textContent: t.checking, role: 'status' }));
  dialog.showModal();

  let applied = null; // the suggestion that was just accepted, kept for "Undo"
  const expanded = new Set();
  const HIGH = { cpu: 1, bandwidth: 1, dropped: 1, loss: 1, rtt: 0 };

  const valueText = (check) => {
    if (check.id in HIGH) return fill(t[`${check.id}Value`], format(check.value, HIGH[check.id]));
    if (check.id === 'battery') return fill(t.batteryValue, check.level);
    return check.id === 'secure' ? t.secureValue : t.blocked;
  };
  const goodText = (check) => {
    if (check.id in HIGH) return valueText(check);
    if (check.id === 'battery') return fill(check.charging ? t.batteryCharging : t.batteryGood, check.level);
    return check.id === 'secure' ? t.secureGood : t.granted;
  };
  const saverHelps = (check) => (check.id === 'cpu' || check.id === 'bandwidth') && !saver.get();
  const adviceText = (check) => {
    if (check.id === 'rtt' && check.relay) return t.rttRelay;
    if ((check.id === 'cpu' || check.id === 'bandwidth') && saver.get()) return t[`${check.id}Saver`];
    return t[`${check.id}Text`];
  };
  const change = (edit) => { const store = readStore(); edit(store); writeStore(store); };

  const suggestion = (check) => el('section', { 'data-check': check.id },
    el('h3', { textContent: t[check.id] }),
    el('span', { className: 'value', textContent: valueText(check) }),
    el('p', { className: 'hint', textContent: adviceText(check) }),
    el('div', { className: 'actions' },
      saverHelps(check) && button(t.apply, () => {
        applied = check;
        saver.set(true);
        void draw('[data-undo]');
      }, { className: 'main' }),
      check.id === 'secure' && el('a', {
        className: 'button', href: WIKI + (german ? 'Fehlerbehebung-und-FAQ' : 'Troubleshooting-and-FAQ'),
        target: '_blank', rel: 'noopener noreferrer', textContent: t.guide,
      }),
      button(t.hide, () => {
        change((store) => { store.hidden[check.id] = check.value; });
        void draw('h3');
      })));

  const acceptedView = () => el('section', { 'data-check': applied.id },
    el('h3', { textContent: t[applied.id] }),
    el('p', { className: 'hint', textContent: t.applied }),
    el('div', { className: 'actions' }, button(t.undo, () => {
      const { id } = applied;
      applied = null;
      saver.set(false);
      void draw(`[data-check="${id}"] button`);
    }, { 'data-undo': '' })));

  const cameraView = (calls) => {
    const call = calls.at(-1);
    const real = call && call.saver === saver.get() && call.width && call.height ? call : null;
    const size = real && fill(real.fps ? t.realFps : t.realSize, real.width, real.height, real.fps);
    return el('section', { 'data-camera': '' },
      el('h3', { textContent: `${t.camera}: ${saver.get() ? t.saver : t.standard}` }),
      el('p', { className: 'hint', textContent: real ? fill(t.real, size) : t.realLater }),
      real?.saver && real.width * real.height > 640 * 360 * 1.5 && el('p', { className: 'hint', textContent: t.realBigger }));
  };

  const group = (key, title, checks, row) => {
    if (!checks.length) return null;
    const details = el('details', { open: expanded.has(key), 'data-group': key },
      el('summary', { textContent: `${title} · ${checks.length}` }), el('ul', {}, checks.map(row)));
    details.ontoggle = () => { if (details.open) expanded.add(key); else expanded.delete(key); };
    return details;
  };
  const row = (check, detail, action) => el('li', { 'data-check': check.id },
    el('span', { textContent: t.names[check.id] }, el('small', { textContent: detail })), action);

  const askButton = (check) => {
    if (check.reason !== 'notAsked' || (check.id !== 'microphone' && check.id !== 'cameraAccess')) return null;
    // On iPhones a second request would silence the microphone of the call.
    if (inCall()) return el('small', { textContent: t.inCall });
    return button(t.ask, async () => {
      if (inCall()) { void draw('h3'); return; }
      const granted = await ask(check.id === 'microphone' ? 'audio' : 'video');
      await draw('h3');
      if (!granted) status.textContent = t.askFailed;
    });
  };

  async function draw(focus) {
    const device = await readDevice(battery);
    if (!dialog.open) return;
    const store = readStore();
    const forCalls = evaluateCalls(store.calls, saver.get());
    const forDevice = evaluateDevice(device);
    // A solved yes/no problem must show up again if it returns.
    for (const { id, state } of forDevice) if (state === 'ok') delete store.hidden[id];
    const open = (check) => needsAttention(check, store.hidden);
    store.open = { calls: forCalls.some(open), device: forDevice.some(open) };
    writeStore(store);
    const checks = [...forCalls, ...forDevice];
    const suggestions = checks.filter((check) => open(check) && check.id !== applied?.id);
    const { length } = store.calls;
    subtitle.textContent = !length ? t.noCalls : length === 1 ? t.oneCall : fill(t.calls, length);
    status.textContent = '';
    main.replaceChildren(...[
      applied && acceptedView(), ...suggestions.map(suggestion),
      !applied && !suggestions.length && el('section', { 'data-none': '' }, el('h3', { textContent: t.allGood })),
      cameraView(store.calls),
      group('ok', t.good, checks.filter((check) => check.state === 'ok'), (check) => row(check, goodText(check))),
      group('unknown', t.unknown, checks.filter((check) => check.state === 'unknown' && check.id !== applied?.id),
        (check) => row(check, t[check.reason], askButton(check))),
      group('hidden', t.hidden, checks.filter((check) => check.state === 'warn' && !open(check)), (check) => row(check, valueText(check),
        button(t.show, () => { change((next) => { delete next.hidden[check.id]; }); void draw('h3'); }))),
      el('footer', {}, el('p', { className: 'hint', textContent: t.privacy }),
        el('div', { className: 'actions' }, button(t.again, () => draw('[data-again]'), { 'data-again': '' }),
          length > 0 && button(t.clear, async () => {
            change((next) => { next.calls = []; next.hidden = {}; });
            applied = null;
            await draw('[data-again]');
            status.textContent = t.cleared;
          }, { 'data-clear': '' })), status),
    ].filter(Boolean));
    if (!focus) return;
    const target = main.querySelector(focus) || main.querySelector('h3');
    if (target.localName === 'h3') target.tabIndex = -1;
    target.focus();
  }
  await draw();
}
