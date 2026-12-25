// The parts of the card that are real modules, imported directly.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const frontend = path.join(__dirname, '..', 'frontend');
const load = name => import(pathToFileURL(path.join(frontend, name)).href);
const core = name => load(`src/core/${name}.js`);

// Texts and dates follow the browser, so every test sets the language itself
const german = async () => (await core('i18n')).caSetLang({ language: 'de' });
const english = async () => (await core('i18n')).caSetLang({ locale: { language: 'en-GB' } });

test('every module loads on its own and exports what its source says', async () => {
  const { readParts } = await load('card.mjs');
  const modules = readParts().filter(part => part.exports.length || part.imports.length);
  assert.ok(modules.length >= 50);
  // The pop-up and the sidebar page register themselves while loading
  const defined = new Map();
  globalThis.HTMLElement ??= class {};
  globalThis.customElements ??= { get: tag => defined.get(tag), define: (tag, element) => { defined.set(tag, element); } };
  for (const { name, exports } of modules) {
    assert.deepEqual(Object.keys(await load(`src/${name}`)).sort(), exports.map(entry => entry.name).sort(), name);
  }
  assert.deepEqual([...defined.keys()], ['chatassistant-dock', 'chatassistant-panel']);
});

test('i18n: texts, placeholders and tables follow the language', async () => {
  const { caT, caK, caTable, caLocale, caIsGerman, caFmt, caSetLang } = await core('i18n');
  await german();
  const table = caTable([{ label: caK('Woche'), id: 'week', deep: { hint: caK('Heute') } }]);
  assert.equal(caT('Woche'), 'Woche');
  assert.equal(caLocale(), 'de-DE');
  const date = new Date(2026, 11, 24);
  assert.equal(caFmt({ month: 'long' }).format(date), 'Dezember');

  await english();
  assert.equal(caIsGerman(), false);
  assert.equal(caT('Woche'), 'Week');
  assert.deepEqual(table, [{ label: 'Week', id: 'week', deep: { hint: 'Today' } }]);
  assert.equal(caFmt({ month: 'long' }).format(date), 'December');
  assert.equal(caT('Kein Eintrag dafür {0} {1}', 'x'), 'Kein Eintrag dafür x {1}');

  caSetLang(null);
  assert.equal(caLocale(), 'en-GB');
  await german();
  assert.equal(table[0].label, 'Woche');
});

test('i18n-en: every text keeps its placeholders', async () => {
  const { caEnTexts } = await core('i18n-en');
  const holes = text => [...new Set(text.match(/\{\d+\}/g))].sort().join();
  const entries = Object.entries(caEnTexts());
  assert.ok(entries.length > 2000);
  assert.deepEqual(entries.filter(([de, en]) => !en || holes(de) !== holes(en)), []);
});

test('version: only plausible fields of a partner are taken over', async () => {
  const { caCleanPeerVersion } = await core('version');
  assert.equal(caCleanPeerVersion('2.0.0'), null);
  assert.equal(caCleanPeerVersion({ version: '<b>1.0.0</b>' }), null);
  assert.deepEqual(caCleanPeerVersion({ version: ' 1.2.3-rc.1 ', protocol: 1, min_protocol: 0, features: ['chat', 'No!', 5] }),
    { version: '1.2.3-rc.1', protocol: 1, min_protocol: null, features: ['chat'] });
});

test('version: the notice fits the difference', async () => {
  const { caVersionCompat, caVersionChip, CA_FEATURES } = await core('version');
  await german();
  const level = (peer, options) => caVersionCompat(peer, '1.1.0', options)?.level ?? null;
  assert.equal(level(null), null);
  assert.equal(level(null, { assumeOld: true }), 'info');
  assert.equal(level({ version: '1.1.0', features: CA_FEATURES }), null);
  assert.equal(level({ version: '1.0.0', features: CA_FEATURES }), 'info');
  assert.equal(level({ version: '9.0.0', min_protocol: 2 }), 'critical');
  const missing = caVersionCompat({ version: '1.0.0', features: ['chat'] }, '1.1.0', { name: 'Küche' });
  assert.equal(missing.level, 'warn');
  assert.match(missing.text, /^Küche nutzt v1\.0\.0\. Dort fehlt noch: Medien im Anruf-Chat/);

  assert.equal(caVersionChip(null), '');
  const chip = caVersionChip({ level: 'warn', short: 'v1', text: '<img src="x">' });
  assert.match(chip, /mdi:alert-outline/);
  assert.match(chip, /title="&lt;img src=&quot;x&quot;&gt;"/);
});

test('escape: only image sources of our own are allowed', async () => {
  const { caEscape, caSafeImageSrc } = await core('escape');
  assert.equal(caEscape(`<a b="c" d='e'>&`), '&lt;a b=&quot;c&quot; d=&#39;e&#39;&gt;&amp;');
  assert.equal(caEscape(null), '');
  assert.equal(caSafeImageSrc('/api/chatassistant/snapshot/a.jpg?authSig=x'), '/api/chatassistant/snapshot/a.jpg?authSig=x');
  for (const bad of ['https://example.com/a.jpg', 'javascript:alert(1)', 'data:image/svg+xml;base64,AA==', null]) assert.equal(caSafeImageSrc(bad), '');
});

const NOW = new Date(2026, 11, 24, 12).getTime();
const at = (day, hour = 10) => new Date(2026, 11, day, hour).getTime() / 1000;
const me = { stationId: 'kitchen' };
const call = (id, day, seconds, extra = {}) => ({
  id, kind: 'call', mode: 'audio', caller: 'kitchen', started: at(day), ring_s: 4,
  answered: seconds ? at(day) + 4 : null, ended: at(day) + 4 + seconds,
  participants: [
    { id: 'kitchen', name: 'Kitchen', joined: at(day), left: at(day) + 4 + seconds, answered: Boolean(seconds) },
    { id: 'hall', name: 'Hall', joined: at(day) + 4, left: at(day) + 4 + seconds, answered: Boolean(seconds) },
  ],
  ...extra,
});

test('statistics: one call as this station sees it', async () => {
  const { caCallView } = await core('statistics');
  const view = caCallView(call('1', 24, 90), me);
  assert.deepEqual([view.status, view.duration, view.peerName, view.outgoing], ['connected', 90, 'Hall', true]);
  assert.deepEqual(view.partners, [{ key: 'hall', id: 'hall', name: 'Hall', seconds: 90, remote: false }]);
  assert.equal(caCallView(call('2', 24, 0), me).status, 'no_answer');
  assert.equal(caCallView(call('3', 24, 0, { caller: 'hall' }), me).status, 'missed');
  assert.equal(caCallView(call('4', 24, 0, { caller: 'hall', status: 'declined' }), me).status, 'rejected');
});

test('statistics: calls of a week, compared with the week before', async () => {
  const { caCallStats } = await core('statistics');
  await german();
  const records = [call('1', 24, 120), call('2', 23, 60), call('3', 22, 0, { caller: 'hall' }), call('4', 15, 90)];
  const week = caCallStats(records, me, 'week', 'mine', '', NOW);
  assert.deepEqual([week.total, week.calls, week.missed, week.prevTotal, week.delta, week.streak], [180, 2, 1, 90, 100, 2]);
  assert.equal(week.buckets.length, 7);
  assert.equal(week.buckets.at(-1).seconds, 120);
  assert.equal(week.longest.id, '1');
  assert.equal(caCallStats(records, me, 'week', 'mine', '2026-12-24', NOW).total, 120);
  assert.equal(caCallStats([], me, 'all', 'mine', '', NOW).empty, true);
});

test('statistics: messages and baby monitor', async () => {
  const { caMsgStats, caBabyStats } = await core('statistics');
  const message = (n, out) => ({ 'signal|1': { module: 'signal', chat: '1', name: 'Alex', in: n, out } });
  const messages = caMsgStats({ '2026-12-24': message(3, 1), '2026-12-16': message(2, 0) }, 'week', '', NOW);
  assert.deepEqual([messages.received, messages.sent, messages.prevTotal, messages.delta], [3, 1, 2, 100]);
  assert.deepEqual(messages.modules, { signal: 4 });

  const baby = caBabyStats({ '2026-12-24': { a: { name: 'Room', seconds: 60, starts: 1, alarms: { baby: 2, dog: 1 } } } }, 'week', '', NOW);
  assert.deepEqual([baby.seconds, baby.starts, baby.failures, baby.alarms], [60, 1, 0, 3]);
  assert.deepEqual(baby.sounds, { baby: 2, dog: 1 });
});

test('statistics: lengths and days in words', async () => {
  const { caDuration, caTalk, caDayKey, caMsgDayLabel, caSchedLabel } = await core('statistics');
  await english();
  assert.deepEqual([42, 185, 3729].map(caDuration), ['42 s', '3:05 min', '1:02:09 h']);
  assert.deepEqual([45, 720, 15120].map(caTalk), ['45 s', '12 min', '4 h 12 min']);
  assert.equal(caDayKey(new Date(2026, 0, 5)), '2026-01-05');
  assert.equal(caMsgDayLabel(new Date()), 'Today');
  assert.match(caSchedLabel(Date.now()), /^today \d{2}:\d{2}$/);
});

test('chat format: extras of a partner are cleaned', async () => {
  const { caCleanChatExtra } = await core('chat-format');
  assert.deepEqual(caCleanChatExtra(null), {});
  assert.deepEqual(caCleanChatExtra({ mid: '<b>', via: 'other', act: 'x', fwd: 1, react: { mid: 'abcdef', emoji: '<i>' },
    edit: { mid: 'abcdef', text: ' ' }, del: { mid: 5 }, more: true }), {});
  assert.deepEqual(caCleanChatExtra({ mid: 'abc123', via: 'voice', act: 'typing', fwd: true, react: { mid: 'abcdef', emoji: '👍' },
    reply: { mid: 'No!', name: 'n'.repeat(99), text: 'Hi' }, del: { mid: 'abcdef' }, pin: { mid: '' } }),
  { mid: 'abc123', via: 'voice', act: 'typing', fwd: true, react: { mid: 'abcdef', emoji: '👍' },
    reply: { mid: null, name: 'n'.repeat(60), text: 'Hi' }, del: { mid: 'abcdef' }, pin: { mid: '' } });
});

test('chat format: one line stands for any message', async () => {
  const { caMessagePreview, caChatMid } = await core('chat-format');
  await german();
  assert.equal(caMessagePreview(null), '');
  assert.equal(caMessagePreview({ deleted: true, text: 'x' }), 'Nachricht gelöscht');
  assert.equal(caMessagePreview({ text: 'a\n  b' }), 'a b');
  assert.equal(caMessagePreview({ image: 'x' }), '📷 Foto');
  assert.equal(caMessagePreview({ media: { kind: 'voice' } }), '🎤 Sprachnachricht');
  assert.match(caChatMid(), /^[0-9a-f]{16}$/);
});

test('codes: a room code has no letters that look alike', async () => {
  const { caRoomCode } = await core('codes-qr');
  assert.match(caRoomCode(), /^ca(-[a-hjkmnp-z2-9]{4}){3}$/);
  assert.notEqual(caRoomCode(), caRoomCode());
});

test('errors: only known media of a room partner get through', async () => {
  const { caCleanRoomMedia } = await core('errors');
  const media = { kind: 'voice', mime: 'AUDIO/WEBM', data: 'AAAA', name: 'n'.repeat(200), duration: -1, extra: 1 };
  assert.deepEqual(caCleanRoomMedia(media), { kind: 'voice', mime: 'audio/webm', name: 'n'.repeat(100), size: 3, duration: null, data: 'AAAA' });
  for (const bad of [{ mime: 'text/html' }, { kind: 'file' }, { data: 'A"><script>' }, { data: 'A'.repeat(4e6) }]) {
    assert.equal(caCleanRoomMedia({ ...media, ...bad }), null);
  }
});

test('bytes: base64 there and back, also for long data', async () => {
  const { caBytesToBase64, caBase64ToBlob } = await load('src/ui/bytes.js');
  const bytes = Uint8Array.from({ length: 70000 }, (_, i) => i % 256);
  const blob = caBase64ToBlob(caBytesToBase64(bytes), 'audio/webm');
  assert.equal(blob.type, 'audio/webm');
  assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), bytes);
});

test('voice message: times, sizes and the upload limit', async () => {
  const { caVoiceTime, caUploadSize, caFileMeter, caVoiceBitrate } = await load('src/audio/voice-message.js');
  await german();
  assert.equal(caVoiceTime(65), '1:05');
  assert.deepEqual([12, 1536, 2.5 * 1024 ** 2].map(caUploadSize), ['12 B', '1,5 KB', '2,5 MB']);
  assert.match(caFileMeter(2048, 1024), /Zu groß · 2 KB \/ 1 KB/);
  assert.doesNotMatch(caFileMeter(512, 1024), /Zu groß/);
  assert.equal(caVoiceBitrate({}), 32000);
});

test('screen sharing: who counts as external, what is said when it is blocked', async () => {
  const { caExternalPeer, caScreenShareHint, caCameraVideo } = await load('src/webrtc/screen-share.js');
  await german();
  for (const id of ['remote_partner', 'remote_f_demo', 'friend_a', 'guest_1', 'st_a~b']) assert.equal(caExternalPeer(id), true, id);
  for (const id of ['st_kitchen', 'p2p_default']) assert.equal(caExternalPeer(id), false, id);
  assert.match(caScreenShareHint('insecure')[0], /sichere Verbindung/);
  assert.match(caScreenShareHint('permission')[1], /Admin/);
  assert.equal(caScreenShareHint('off'), null);
  assert.deepEqual(caCameraVideo(true), { width: { ideal: 640 }, height: { ideal: 360 }, frameRate: { ideal: 15 } });
});

test('phone: numbers as typed and as in the phone book', async () => {
  const { caPhoneNumber, caPhoneKey, CA_PHONE_NUMBER_RE } = await load('src/phone/client.js');
  assert.equal(caPhoneNumber(' 0711 / 12-34 (5)'), '071112345');
  assert.equal(CA_PHONE_NUMBER_RE.test(caPhoneNumber('**610')), true);
  assert.equal(CA_PHONE_NUMBER_RE.test(caPhoneNumber('sip:a@b')), false);
  assert.deepEqual(['+49 711 1234', '0049711 1234', '0711-1234'].map(number => caPhoneKey(number)), Array(3).fill('07111234'));
  assert.equal(caPhoneKey('+43 1 234'), '00431234');
  assert.equal(caPhoneKey('+43 1 234', '43'), '01234');
});

test('camera: names are escaped, the door button needs the right', async () => {
  const { caDoorbellHeadHtml, caCameraActionsHtml } = await load('src/camera/common.js');
  await german();
  assert.match(caDoorbellHeadHtml('mdi:bell', '<img src=x>'), /<span class="doorbell-title">&lt;img src=x&gt;<\/span>/);
  assert.doesNotMatch(caCameraActionsHtml({ doorbell: true, quick: false, unlock: false }), /Tür öffnen/);
  assert.match(caCameraActionsHtml({ doorbell: true, quick: false, unlock: true }), /id="cameraUnlock" >/);
  assert.match(caCameraActionsHtml({ doorbell: true, quick: false, unlock: false, popup: true }), /id="doorbellOpen" hidden>/);
});

test('reading aloud: long messages are cut at sentence ends and lose nothing', async () => {
  const { caReadChunks } = await load('src/messenger/reader.js');
  assert.deepEqual(caReadChunks(''), []);
  assert.deepEqual(caReadChunks('Kurz.'), ['Kurz.']);
  assert.deepEqual(caReadChunks('Eins ist da. Zwei kommt noch! Drei?', 20), ['Eins ist da.', 'Zwei kommt noch!', 'Drei?']);
  assert.deepEqual(caReadChunks('x'.repeat(25), 10).join(''), 'x'.repeat(25));
  const text = 'Ein Satz ohne Ende '.repeat(60).trim();
  const chunks = caReadChunks(text);
  assert.ok(chunks.length > 2 && chunks.every(chunk => chunk.length <= 401));
  assert.equal(chunks.join(' '), text);
});

test('reading aloud: links and formatting are not spelled out', async () => {
  const { caReadDescribe } = await load('src/messenger/reader.js');
  await german();
  assert.equal(caReadDescribe({ text: '*Hallo*\n siehe https://example.org/a?b=1' }), 'Hallo siehe Link');
  assert.equal(caReadDescribe({ media: 'voice', transcript: 'Bin da' }), 'Sprachnachricht: Bin da');
  assert.equal(caReadDescribe({ media: 'document', file: { name: 'Plan.pdf' }, text: 'neu' }), 'Dokument: Plan.pdf. neu');
  assert.equal(caReadDescribe({ media: 'photo' }), 'Foto');
  assert.equal(caReadDescribe({ media: 'other' }), 'Anhang');
  assert.match(caReadDescribe({ text: 'Wort '.repeat(100) }, 300), /^(Wort ){39}Wort … lange Nachricht/);
});

test('baby monitor: room values and sound level in words', async () => {
  const { caClimate } = await load('src/babyphone/night-settings.js');
  const { caSoundLevel } = await load('src/babyphone/sound-level.js');
  await german();
  assert.deepEqual(caClimate({ temperature: 20.44, humidity: 51.6 }), { temperature: '20,4 °C', humidity: '52 %', issue: '' });
  assert.deepEqual(caClimate({ temperature: null, issues: ['toString'] }), { temperature: '– °C', humidity: '', issue: '' });
  assert.deepEqual([0, 0.001, 0.0316, 0.5, 1].map(caSoundLevel), [0, 0, 60, 100, 100]);
});
