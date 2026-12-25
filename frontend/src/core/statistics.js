import { caFmt, caK, caT, caTable } from './i18n.js';

/* ===================================================================
 * Messenger tab: Telegram (and later more modules) as a normal chat app
 * =================================================================== */
export const CA_MESSENGER_MODULES = caTable({
  telegram: { label: caK('Telegram'), icon: '✈️', color: '#2aabee' },
  whatsapp: { label: 'WhatsApp', icon: '🟢', color: '#25d366' },
  signal: { label: caK('Signal'), icon: '💬', color: '#3a76f0' },
  matrix: { label: caK('Matrix'), icon: '🟩', color: '#0dbd8b' },
  discord: { label: caK('Discord'), icon: '🎮', color: '#5865f2' },
});

export const CA_MESSENGER_TAB_ICONS = {
  telegram: 'mdi:send-outline',
  whatsapp: 'mdi:whatsapp',
  signal: 'mdi:message-lock-outline',
  matrix: 'mdi:matrix',
  discord: 'mdi:discord',
};

export const CA_MESSENGER_PAIR_HINT = caTable({
  signal: caK('Am Handy: Signal → Einstellungen → Gekoppelte Geräte → ➕, dann diesen Code scannen.'),
});

export function caMsgDayLabel(date) {
  const today = new Date();
  const d0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const d1 = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const diff = Math.round((d0 - d1) / 86400000);
  if (diff === 0) return caT('Heute');
  if (diff === 1) return caT('Gestern');
  return caFmt({ weekday: diff < 7 ? 'long' : undefined, day: '2-digit', month: '2-digit', year: diff > 300 ? 'numeric' : undefined }).format(date);
}

/** Call length for the history: "42 s", "3:05 Min.", "1:02:09 Std." (v2.11.19). */
export function caDuration(seconds) {
  const t = Math.max(0, Math.round(Number(seconds) || 0));
  const h = Math.floor(t / 3600);
  const m = Math.floor((t % 3600) / 60);
  const s = String(t % 60).padStart(2, '0');
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${s} ${caT('Std.')}`;
  if (m > 0) return `${m}:${s} ${caT('Min.')}`;
  return `${t} s`;
}

// ---------- Call log and statistics (v2.22.0) ----------
export const CA_STATS_PERIODS = caTable([
  { id: 'week', label: caK('Woche'), days: 7 },
  { id: 'month', label: caK('Monat'), days: 30 },
  { id: 'year', label: caK('Jahr'), days: 365 },
  { id: 'all', label: caK('Gesamt'), days: 0 },
]);
const CA_STATS_QUIET_DAYS = 14;

// Short talk time: "4 h 12 min", "12 min", "45 s"
export function caTalk(seconds) {
  const t = Math.max(0, Math.round(Number(seconds) || 0));
  const h = Math.floor(t / 3600);
  const m = Math.round((t % 3600) / 60);
  if (h > 0) return m ? `${h} h ${m} min` : `${h} h`;
  if (t >= 60) return `${Math.round(t / 60)} min`;
  return `${t} s`;
}

function caOverlap(a0, a1, b0, b1) {
  return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
}

// One stored record seen from this user: partners, own talk time, status
export function caCallView(record, me) {
  const parts = record.participants || [];
  const mine = parts.filter((p) => !p.remote && (p.id === me.stationId || (me.userId && p.user_id === me.userId)));
  const others = parts.filter((p) => !mine.includes(p));
  const ended = record.ended || record.started;
  const answered = record.answered;
  const own = mine.length ? mine : (me.everything ? parts.filter((p) => !p.remote) : []);
  const ownIds = new Set(own.map((p) => p.id));
  const outgoing = ownIds.has(record.caller);
  const took = own.some((p) => p.answered);
  const window = (p) => [Math.max(p.joined || record.started, answered || ended), p.left || ended];
  let talk = 0;
  if (answered != null && took) {
    const [a0, a1] = window(own.find((p) => p.answered));
    talk = Math.max(0, a1 - a0);
  }
  // Partner credit: time spent together with each other participant
  const partners = [];
  const counterpart = mine.length ? others : parts.filter((p) => p.id !== (own[0] || {}).id);
  for (const p of counterpart) {
    let together = 0;
    if (answered != null && took && p.answered) {
      const [a0, a1] = window(own.find((x) => x.answered));
      const [b0, b1] = window(p);
      together = caOverlap(a0, a1, b0, b1);
    }
    if (together > 0 || record.caller === p.id || !p.remote || record.kind !== 'conference') {
      partners.push({ key: p.friend_id ? `f:${p.friend_id}` : (p.id.startsWith('ext:') ? `n:${p.name}` : p.id), id: p.id, name: p.name, seconds: together, remote: Boolean(p.remote) });
    }
  }
  let status;
  if (answered != null && took) status = 'connected';
  else if (answered != null) status = 'claimed';
  else if (outgoing) status = 'no_answer';
  else if (record.status === 'declined') status = 'rejected';
  else status = 'missed';
  let peerName;
  if (record.kind === 'conference') peerName = caT('Hauskonferenz: {0}', counterpart.map((p) => p.name).join(', '));
  else if (record.kind === 'broadcast' && outgoing && answered == null) peerName = caT('Rundumruf');
  else peerName = counterpart.filter((p) => record.kind !== 'broadcast' || p.answered || p.id === record.caller).map((p) => p.name).join(', ') || caT('Unbekannt');
  if (!mine.length && me.everything) peerName = parts.map((p) => p.name).join(' ↔ ');
  return {
    // The phone doorman's note comes with the call, unlike summaries made on this device.
    summary: record.summary || '',
    guarded: record.kind === 'phone' && Boolean(record.summary),
    id: record.id,
    record,
    timestamp: record.started * 1000,
    peerName,
    mode: record.kind === 'conference' ? 'video' : (record.mode || 'audio'),
    conference: record.kind === 'conference',
    phone: record.kind === 'phone',
    doorSign: record.kind === 'door_sign',
    status,
    duration: Math.round(talk),
    outgoing,
    ring: record.ring_s || 0,
    partners,
    stations: own.map((p) => ({ id: p.id, name: p.name, seconds: p.answered ? Math.max(0, window(p)[1] - window(p)[0]) : 0 })),
    mine: mine.length > 0,
    transcriptFile: record.transcript_file || null,
    transcriptLines: record.transcript_lines || 0,
  };
}

export function caDayKey(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

// "Heute 18:00", "Morgen 07:00", "Fr, 5.12. 07:00"
export function caSchedLabel(ms) {
  const d = new Date(ms);
  const time = caFmt({ hour: '2-digit', minute: '2-digit' }).format(d);
  const day = (x) => caDayKey(x);
  const today = new Date();
  const tomorrow = new Date(today.getTime() + 86400e3);
  if (day(d) === day(today)) return caT('heute {0}', time);
  if (day(d) === day(tomorrow)) return caT('morgen {0}', time);
  return `${caFmt({ weekday: 'short', day: 'numeric', month: 'numeric' }).format(d)} ${time}`;
}

// Messenger counter (v2.23.0): {"2026-12-03": {"telegram|1": {module, chat, name, in, out}}}
export const CA_STATS_SINCE_KEY = 'chatassistant_stats_since';

// The day counters from the day on which this person started to count anew
function caDaysSince(days, since) {
  return Object.fromEntries(Object.entries(days || {}).filter(([day]) => day >= since));
}

export function caMsgStats(days, periodId, since = '', nowMs = Date.now()) {
  const period = CA_STATS_PERIODS.find((p) => p.id === periodId) || CA_STATS_PERIODS[1];
  const keyAgo = (n) => caDayKey(new Date(nowMs - n * 86400e3));
  const from = period.days ? keyAgo(period.days - 1) : '';
  const prevFrom = period.days ? keyAgo(2 * period.days - 1) : '';
  const chats = new Map();
  const modules = {};
  let received = 0;
  let sent = 0;
  let prevTotal = 0;
  Object.entries(caDaysSince(days, since)).forEach(([day, items]) => {
    const current = day >= from;
    const previous = period.days && !current && day >= prevFrom;
    Object.entries(items || {}).forEach(([key, it]) => {
      const n = (Number(it.in) || 0) + (Number(it.out) || 0);
      if (previous) prevTotal += n;
      if (!current) return;
      received += Number(it.in) || 0;
      sent += Number(it.out) || 0;
      modules[it.module] = (modules[it.module] || 0) + n;
      const c = chats.get(key) || { key, module: it.module, name: it.name || it.chat, in: 0, out: 0, total: 0, last: '' };
      c.in += Number(it.in) || 0;
      c.out += Number(it.out) || 0;
      c.total += n;
      if (day >= c.last) { c.last = day; c.name = it.name || c.name; }
      chats.set(key, c);
    });
  });
  const total = received + sent;
  return {
    period, received, sent, total, prevTotal,
    delta: period.days && prevTotal && since <= prevFrom ? Math.round(((total - prevTotal) / prevTotal) * 100) : null,
    chats: [...chats.values()].sort((a, b) => b.total - a.total),
    modules,
    empty: total === 0,
  };
}

// Baby monitor counter: {"2026-12-24": {"station": {name, seconds, starts, failures, alarms: {baby: 2}}}}
export function caBabyStats(days, periodId, since = '', nowMs = Date.now()) {
  const period = CA_STATS_PERIODS.find((p) => p.id === periodId) || CA_STATS_PERIODS[1];
  const today = new Date(nowMs);
  const from = period.days
    ? caDayKey(new Date(today.getFullYear(), today.getMonth(), today.getDate() - period.days + 1)) : '';
  const total = { seconds: 0, starts: 0, failures: 0, alarms: 0 };
  const sounds = {};
  const stations = new Map();
  for (const [day, items] of Object.entries(caDaysSince(days, since)).sort(([a], [b]) => a.localeCompare(b))) {
    if (day < from) continue;
    for (const [id, it] of Object.entries(items || {})) {
      const s = stations.get(id) || { id, seconds: 0, starts: 0, failures: 0, alarms: 0 };
      s.name = it.name || id;
      let alarms = 0;
      for (const [sound, n] of Object.entries(it.alarms || {})) {
        sounds[sound] = (sounds[sound] || 0) + n;
        alarms += n;
      }
      for (const [key, n] of [['seconds', it.seconds], ['starts', it.starts], ['failures', it.failures], ['alarms', alarms]]) {
        s[key] += Number(n) || 0;
        total[key] += Number(n) || 0;
      }
      stations.set(id, s);
    }
  }
  return {
    ...total,
    sounds,
    stations: [...stations.values()].sort((a, b) => b.seconds - a.seconds),
    empty: stations.size === 0,
  };
}

// Everything the statistics tab shows, from the records of one period
export function caCallStats(records, me, periodId, scope, since = '', nowMs = Date.now()) {
  const period = CA_STATS_PERIODS.find((p) => p.id === periodId) || CA_STATS_PERIODS[1];
  const sinceMs = since ? new Date(`${since}T00:00:00`).getTime() : 0;
  const all = records.map((r) => caCallView(r, me)).filter((v) => (scope === 'house' || v.mine) && v.timestamp >= sinceMs);
  const from = period.days ? nowMs - period.days * 86400e3 : 0;
  const prevFrom = period.days ? from - period.days * 86400e3 : 0;
  const inPeriod = all.filter((v) => v.timestamp >= from);
  const prev = period.days ? all.filter((v) => v.timestamp >= prevFrom && v.timestamp < from) : [];
  const sum = (list) => list.reduce((s, v) => s + v.duration, 0);
  const answered = inPeriod.filter((v) => v.status === 'connected');
  const incoming = inPeriod.filter((v) => !v.outgoing && v.status !== 'claimed');
  const incomingTaken = incoming.filter((v) => v.status === 'connected');
  const missed = incoming.filter((v) => v.status === 'missed' || v.status === 'rejected');

  const partnerMap = new Map();
  for (const v of inPeriod) {
    for (const p of v.partners) {
      const e = partnerMap.get(p.key) || { key: p.key, id: p.id, name: p.name, seconds: 0, calls: 0, missed: 0, remote: p.remote, last: 0 };
      e.name = p.name;
      e.id = p.id;
      e.seconds += p.seconds;
      if (p.seconds > 0) e.calls += 1;
      if (!v.outgoing && (v.status === 'missed' || v.status === 'rejected')) e.missed += 1;
      e.last = Math.max(e.last, v.timestamp);
      partnerMap.set(p.key, e);
    }
  }
  const partners = [...partnerMap.values()].filter((p) => p.calls > 0).sort((a, b) => b.seconds - a.seconds);

  // Talk time per day (week/month) or per month (year/all)
  const buckets = [];
  const byMonth = !period.days || period.days > 60;
  const nowDate = new Date(nowMs);
  if (!byMonth) {
    for (let i = period.days - 1; i >= 0; i -= 1) {
      const d = new Date(nowDate.getFullYear(), nowDate.getMonth(), nowDate.getDate() - i);
      buckets.push({ key: caDayKey(d), label: period.days <= 7 ? caFmt({ weekday: 'short' }).format(d) : String(d.getDate()), seconds: 0 });
    }
  } else {
    const first = inPeriod.length ? new Date(Math.min(...inPeriod.map((v) => v.timestamp))) : nowDate;
    const months = period.days ? 12 : Math.min(36, (nowDate.getFullYear() - first.getFullYear()) * 12 + nowDate.getMonth() - first.getMonth() + 1);
    for (let i = Math.max(1, months) - 1; i >= 0; i -= 1) {
      const d = new Date(nowDate.getFullYear(), nowDate.getMonth() - i, 1);
      buckets.push({ key: `${d.getFullYear()}-${d.getMonth()}`, label: caFmt({ month: 'narrow' }).format(d), seconds: 0, title: caFmt({ month: 'long', year: 'numeric' }).format(d) });
    }
  }
  const bucketOf = new Map(buckets.map((b) => [b.key, b]));
  const heat = Array.from({ length: 7 }, () => new Array(24).fill(0));
  for (const v of answered) {
    const d = new Date(v.timestamp);
    const b = bucketOf.get(byMonth ? `${d.getFullYear()}-${d.getMonth()}` : caDayKey(d));
    if (b) b.seconds += v.duration;
    heat[(d.getDay() + 6) % 7][d.getHours()] += v.duration;
  }

  const kinds = { video: 0, audio: 0, conference: 0, broadcast: 0, remote: 0 };
  for (const v of answered) {
    if (v.record.kind === 'conference') kinds.conference += 1;
    else if (v.record.kind === 'broadcast') kinds.broadcast += 1;
    else if (v.partners.some((p) => p.remote)) kinds.remote += 1;
    else if (v.mode === 'video') kinds.video += 1;
    else kinds.audio += 1;
  }

  const stationMap = new Map();
  for (const v of answered) {
    for (const s of v.stations) {
      const e = stationMap.get(s.id) || { id: s.id, name: s.name, seconds: 0, calls: 0 };
      e.name = s.name;
      e.seconds += s.seconds;
      e.calls += 1;
      stationMap.set(s.id, e);
    }
  }

  // Records: longest call, biggest conference, longest run of days with a call
  const longest = answered.reduce((best, v) => (!best || v.duration > best.duration ? v : best), null);
  const biggest = inPeriod.filter((v) => v.conference).reduce((best, v) => (!best || v.record.participants.length > best.record.participants.length ? v : best), null);
  const days = [...new Set(answered.map((v) => caDayKey(new Date(v.timestamp))))].sort();
  let streak = 0;
  let run = 0;
  let last = null;
  for (const key of days) {
    const d = new Date(`${key}T12:00:00`);
    run = last && Math.round((d - last) / 86400e3) === 1 ? run + 1 : 1;
    streak = Math.max(streak, run);
    last = d;
  }

  // Not talked to for a while: across the whole log, not just this period
  const lastContact = new Map();
  for (const v of all) {
    for (const p of v.partners) {
      if (p.seconds <= 0) continue;
      const e = lastContact.get(p.key);
      if (!e || v.timestamp > e.last) lastContact.set(p.key, { key: p.key, id: p.id, name: p.name, last: v.timestamp, remote: p.remote });
    }
  }
  const quiet = [...lastContact.values()]
    .filter((p) => nowMs - p.last > CA_STATS_QUIET_DAYS * 86400e3)
    .sort((a, b) => a.last - b.last);

  const total = sum(answered);
  const prevTotal = sum(prev.filter((v) => v.status === 'connected'));
  return {
    period,
    total,
    prevTotal,
    delta: period.days && prevTotal > 0 && sinceMs <= prevFrom ? Math.round(((total - prevTotal) / prevTotal) * 100) : null,
    calls: answered.length,
    avg: answered.length ? total / answered.length : 0,
    missed: missed.length,
    rate: incoming.length ? Math.round((incomingTaken.length / incoming.length) * 100) : null,
    ring: incomingTaken.length ? incomingTaken.reduce((s, v) => s + v.ring, 0) / incomingTaken.length : 0,
    partners,
    buckets,
    heat,
    kinds,
    stations: [...stationMap.values()].sort((a, b) => b.seconds - a.seconds),
    longest,
    biggest: biggest && biggest.record.participants.length > 2 ? biggest : null,
    streak,
    quiet,
    empty: inPeriod.length === 0,
  };
}

