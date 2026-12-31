'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const code = source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));

function load(globals = {}) {
  const ctx = {
    clearInterval, clearTimeout, setTimeout() {}, setInterval() {}, CA_VERSION: 'test', window: new EventTarget(),
    caT: (text, ...args) => text.replace(/\{(\d)\}/g, (_, i) => args[i]), ...globals,
  };
  vm.runInNewContext(code + '\nObject.assign(this, { CaSleepMusic, CaSleepSpeaker, CaBabyScreensaver, CaBabyRemote, caNightSettings, caNightHtml });', ctx);
  return ctx;
}
const plain = value => JSON.parse(JSON.stringify(value));
const settle = () => new Promise(resolve => { setImmediate(resolve); });

function audioContext() {
  const node = () => ({ connect: target => target, disconnect() {} });
  const automation = () => ({
    value: 0, events: [],
    setValueAtTime(...args) { this.events.push(['set', ...args]); },
    linearRampToValueAtTime(...args) { this.events.push(['ramp', ...args]); },
    cancelScheduledValues() { this.events.length = 0; },
    setTargetAtTime(...args) { this.events.push(['target', ...args]); },
  });
  return {
    state: 'running', currentTime: 10, destination: node(), resume: async () => {},
    createGain: () => ({ ...node(), gain: automation() }),
    createMediaElementSource: audio => ({ ...node(), audio }),
    createBuffer: (channels, size) => ({ getChannelData: () => new Float32Array(size) }),
    createBufferSource: () => ({ ...node(), start() {}, stop(time) { this.stopAt = time; } }),
  };
}

const SOUNDS = ['box', 'pink', 'ocean', 'rain', 'heart', 'wind', 'brook', 'fire', 'crickets', 'purr', 'train',
  'songs', 'brahms', 'stars', 'kindlein', 'moon', 'flowers', 'prince', 'twinkle', 'tired', 'jacques', 'lune', 'land', 'schubert'];
const speaker = 'media_player.test_speaker';
const tracks = ['one', 'two', 'three'].map(title => ({
  title, media_content_id: 'media-source://test/' + title, media_content_type: 'audio/mpeg', can_play: true,
}));

function sender(night = {}, globals = {}) {
  const context = load({
    Audio: class { async play() {} pause() {} removeAttribute() {} load() {} }, ...globals,
  });
  const fields = { '[data-sky]': { focus() {}, setAttribute() {}, firstElementChild: { style: {} } } };
  fields['[data-controls]'] = { hidden: true, querySelector: key => fields[key] ??= {} };
  fields['.sky svg'] = { toggleAttribute() {} };
  const calls = [], reports = [];
  const session = {
    context: audioContext(), token: 'live',
    panel: { querySelector: key => fields[key] ??= { focus() {} }, classList: { add() {}, remove() {} } },
    stream: { getAudioTracks: () => [{ getSettings: () => ({ echoCancellation: true }) }] },
    card: { _stationId: 'cam', _hass: {
      states: { [speaker]: { state: 'playing', attributes: { media_title: 'Lullaby' } } },
      async callWS(request) {
        calls.push(request);
        if (request.type === 'media_source/browse_media') return { children: tracks };
        return request.type === 'media_source/resolve_media' ? { url: '/' + request.media_content_id } : true;
      },
    } },
  };
  let saved = 0;
  const settings = context.caNightSettings(night);
  const saver = new context.CaBabyScreensaver(session, settings, () => { saved++; }, async state => { reports.push(plain(state)); });
  return { saver, settings, reports, calls, fields, session, context, saved: () => saved };
}

test('quieter from a push steps down from the level set here and never raises it', async () => {
  const { saver, settings, reports } = sender({ volumeMin: 5, volumeMax: 40 });
  await settle();
  const quieter = async () => {
    await saver.control({ command: 'quieter', step: 15 });
    await settle();
    return settings.volume;
  };
  assert.equal(await quieter(), 25, 'nothing plays');
  await saver.control({ command: 'play' });
  await settle();
  for (const step of [undefined, -15, 0, '15']) {
    await saver.control({ command: 'quieter', step });
    assert.equal(settings.volume, 25);
  }
  assert.equal(await quieter(), 10);
  assert.equal(reports.at(-1).volume, 10);
  assert.equal(await quieter(), 5);
  assert.equal(await quieter(), 5);
  // The slider moved here, but Home Assistant has not heard of it yet.
  settings.volume = 3;
  assert.equal(await quieter(), 3);
});

test('a speaker mirrors the volume applied by Home Assistant without a second write', async () => {
  const { saver, settings, session, calls, reports, fields } = sender({
    source: 'speaker', player: speaker, mediaId: 'radio', volume: 50, volumeMin: 5,
  });
  await saver.control({ command: 'play' });
  await settle();
  session.card._hass.states[speaker].attributes.volume_level = 0.1;
  calls.length = 0;
  await saver.control({ command: 'quieter', step: 15 });
  assert.equal(settings.volume, 50, 'a stale relative command cannot set speaker volume');
  await saver.control({ command: 'speaker_volume', volume: 5 });
  await settle();
  assert.equal(settings.volume, 5);
  assert.equal(fields['[data-volume]'].value, 5);
  assert.equal(reports.at(-1).volume, 5);
  assert.deepEqual(calls, []);
  saver.close();
});

test('volume limits are ordered and always contain the volume', () => {
  const { caNightSettings, caNightHtml } = load();
  const limits = raw => { const n = caNightSettings(raw); return [n.volumeMin, n.volume, n.volumeMax]; };
  assert.deepEqual(limits({}), [1, 25, 100]);
  assert.deepEqual(limits({ volumeMin: 30, volumeMax: 60 }), [30, 30, 60]);
  assert.deepEqual(limits({ volumeMin: 50, volumeMax: 20, volume: 90 }), [50, 50, 50]);
  assert.deepEqual(limits({ volumeMin: 0, volumeMax: 101, volume: 80 }), [1, 80, 100]);
  assert.match(caNightHtml(caNightSettings({ volumeMin: 5, volumeMax: 40 })), /data-volume type="range" min="5" max="40"/);
});

test('a parent controls playback, volume, sound and timer; the sender mirrors every change', async () => {
  const { saver, settings, reports, fields, saved } = sender({ volumeMin: 5, volumeMax: 40, minutes: 15 });
  await settle();
  assert.deepEqual(reports, [{
    playing: false, sound: 'box', title: 'Spieluhr', volume: 25, volume_min: 5, volume_max: 40, error: '',
    minutes: 15, sources: SOUNDS, skip: true, scene: 'stars', remaining: 0,
  }]);
  await saver.control({ command: 'play' });
  await settle();
  assert.equal(reports.at(-1).playing, true);
  assert.equal(reports.at(-1).remaining, 900);
  assert.equal(fields['[data-song]'].textContent, 'Spieluhr');
  assert.equal(fields['[data-song]'].className, 'shown');
  for (const [volume, expected] of [[90, 40], [1, 5], [30, 30]]) {
    await saver.control({ command: 'volume', volume });
    await settle();
    assert.equal(settings.volume, expected);
    assert.equal(fields['[data-volume]'].value, expected);
    assert.equal(reports.at(-1).volume, expected);
    assert.equal(saver.music.volume.events.at(-1)[1], expected / 100);
  }
  const first = saver.music;
  await saver.control({ command: 'timer', minutes: 60 });
  await settle();
  assert.equal(saver.music, first, 'the timer does not interrupt the music');
  assert.equal(first.source.stopAt, 3610);
  assert.equal(reports.at(-1).remaining, 3600);
  await saver.control({ command: 'timer', minutes: 0 });
  assert.ok(first.source.stopAt > 1e7);
  await settle();
  assert.equal(reports.at(-1).remaining, 0);

  await saver.control({ command: 'next' });
  await settle();
  assert.equal(settings.sound, 'pink');
  assert.notEqual(saver.music, first);
  assert.equal(first.stopping, true);
  first.finish(); // the old sound ends after its fade and must not report a stop
  await settle();
  assert.equal(reports.at(-1).playing, true);
  assert.equal(reports.at(-1).sound, 'pink');
  await saver.control({ command: 'next' });
  assert.equal(settings.sound, 'ocean');
  // The same choices are in the control bar of the sender.
  fields['[data-sound]'].value = 'rain';
  assert.equal(typeof fields['[data-sound]'].onchange, 'function');
  await saver.control({ command: 'scene', scene: 'sheep' });
  await settle();
  assert.equal(settings.scene, 'sheep');
  assert.equal(reports.at(-1).scene, 'sheep');
  assert.equal(fields['[data-motif]'].value, 'sheep');
  assert.equal(reports.at(-1).playing, true, 'the music goes on');
  await saver.control({ command: 'source', sound: 'library' }); // nothing chosen on the sender
  assert.equal(settings.source, 'sound');
  assert.ok(saved() > 5);

  await saver.control({ command: 'stop' });
  saver.music.finish();
  await settle();
  assert.equal(reports.at(-1).playing, false);
  assert.equal(fields['[data-song]'].className, '');
  const count = reports.length;
  saver.close();
  await saver.report();
  saver.changed();
  assert.equal(reports.length, count + 1);
});

test('own music reports each title, skips across the end and ignores an aborted start', async () => {
  const { saver, reports, calls, settings } = sender({
    source: 'library', libraryId: 'media-source://test', libraryTitle: 'Songs', folder: true, minutes: 0,
  });
  await saver.control({ command: 'play' });
  await settle();
  const titles = () => reports.filter(r => r.playing).map(r => r.title);
  assert.equal(reports.at(-1).title, 'one');
  for (const title of ['two', 'three', 'one']) {
    await saver.control({ command: 'next' });
    await settle();
    assert.equal(reports.at(-1).title, title);
  }
  await saver.control({ command: 'previous' });
  await settle();
  assert.equal(titles().at(-1), 'three');
  const { audio } = saver.music.source;
  let abort;
  audio.play = () => new Promise((_, reject) => { abort = reject; });
  const slow = saver.control({ command: 'next' });
  await settle();
  audio.play = async () => {};
  await saver.control({ command: 'next' });
  abort(Error('AbortError'));
  await slow;
  await settle();
  assert.equal(saver.music.active, true);
  assert.equal(reports.at(-1).title, 'two');
  assert.equal(reports.at(-1).error, '');
  assert.doesNotMatch(JSON.stringify(reports), /media-source/);
  assert.ok(calls.length);
  settings.folder = false;
  saver.changed();
  await settle();
  assert.equal(reports.at(-1).skip, false);
  saver.close();
});

test('leaving the speaker waits until the server has freed it; the last choice wins', async () => {
  const { saver, settings, session, calls, reports } = sender({
    source: 'speaker', player: speaker, mediaId: 'radio', minutes: 30,
  });
  await saver.control({ command: 'play' });
  await settle();
  assert.equal(reports.at(-1).title, 'Lullaby');
  assert.equal(reports.at(-1).skip, false);
  assert.deepEqual(reports.at(-1).sources, [...SOUNDS, 'speaker']);
  await saver.control({ command: 'timer', minutes: 15 });
  await settle();
  assert.deepEqual([calls.at(-1).action, calls.at(-1).minutes], ['timer', 15]);
  assert.equal(reports.at(-1).remaining, 900);
  const { callWS } = session.card._hass;
  let free;
  session.card._hass.callWS = request => request.action === 'stop'
    ? new Promise(resolve => { free = () => resolve(true); }) : callWS(request);
  const first = saver.control({ command: 'source', sound: 'pink' });
  await saver.control({ command: 'source', sound: 'ocean' });
  free();
  await first;
  await settle();
  assert.equal(settings.sound, 'ocean');
  assert.equal(reports.at(-1).sound, 'ocean');
  assert.equal(reports.at(-1).playing, true);
  saver.close();
});

test('a moving slider keeps one report in flight and finally sends the latest value', async () => {
  const { saver, context } = sender();
  await settle();
  const sent = [];
  let release;
  saver.send = state => { sent.push(state.volume); return new Promise(resolve => { release = resolve; }); };
  for (const volume of [30, 40, 50]) saver.control({ command: 'volume', volume });
  assert.deepEqual(sent, [30]);
  release();
  await settle();
  assert.deepEqual(sent, [30, 50]);
  release();
  saver.send = async () => { throw Error('offline'); };
  await settle();
  saver.control({ command: 'volume', volume: 60 });
  await settle();
  saver.send = async state => { sent.push(state.volume); };
  await saver.report(); // a parent connects
  assert.equal(sent.at(-1), 60);
  assert.ok(context);
  saver.close();
});

function parent() {
  const timers = [], commands = [], now = { value: 1e6 };
  const element = dataset => ({
    dataset, hidden: false, attributes: {}, icon: {},
    setAttribute(key, value) { this.attributes[key] = value; },
    querySelector() { return { setAttribute: (key, value) => { this.icon[key] = value; } }; },
    replaceChildren(...items) { this.items = items; },
    parentElement: { hidden: true },
  });
  const { CaBabyRemote } = load({
    Date: { now: () => now.value }, document: { createElement: () => element({}) },
    setTimeout(fn, ms) { timers.push([ms, fn]); return timers.length; },
  });
  const fields = { '[data-details]': Object.assign(element({}), { hidden: true }) };
  const minutes = [15, 30, 60, 0].map(n => element({ minutes: String(n) }));
  const panel = { querySelector: key => fields[key] ??= element({}) };
  fields['[data-remote]'] = Object.assign(element({}), { querySelector: panel.querySelector, querySelectorAll: () => minutes });
  let answer = true;
  const remote = new CaBabyRemote(panel, async data => { commands.push(plain(data)); return answer; });
  return { remote, fields, minutes, timers, commands, now, refuse: () => { answer = false; } };
}

const state = {
  playing: true, sound: 'ocean', title: 'Ocean waves', volume: 24, volume_min: 5, volume_max: 40, remaining: 1340,
  error: '', minutes: 30, sources: ['box', 'pink', 'ocean', 'library'], skip: true,
};

test('the parent shows the mirrored player and counts the timer down', () => {
  const { remote, fields, minutes, timers, now } = parent();
  remote.show(state);
  assert.equal(fields['[data-remote]'].hidden, false);
  assert.equal(fields['[data-title]'].textContent, 'Meeresrauschen', 'built-in sounds use the local language');
  assert.equal(fields['[data-left]'].textContent, 'noch 23 min');
  assert.equal(fields['[data-motif]'].parentElement.hidden, true, 'an older sender has no scene');
  remote.show({ ...state, scene: 'moon' });
  assert.equal(fields['[data-motif]'].parentElement.hidden, false);
  assert.equal(fields['[data-motif]'].value, 'moon');
  assert.doesNotMatch(fields['[data-motif]'].innerHTML, /"own"/);
  remote.show({ ...state, scene: 'own', own_scene: true });
  assert.match(fields['[data-motif]'].innerHTML, /value="own" selected/);
  remote.show({ ...state, scene: 'moon' });
  assert.doesNotMatch(fields['[data-motif]'].innerHTML, /"own"/);
  assert.equal(fields['[data-play]'].attributes['aria-label'], 'Musik stoppen');
  assert.equal(fields['[data-play]'].icon.icon, 'mdi:stop');
  assert.deepEqual([fields['[data-level]'].min, fields['[data-level]'].value, fields['[data-level]'].max], [5, 24, 40]);
  assert.deepEqual(minutes.map(b => b.attributes['aria-pressed']), ['false', 'true', 'false', 'false']);
  const list = fields['[data-sources]'].items;
  assert.deepEqual(list.map(b => b.textContent), ['Spieluhr', 'Rosa Rauschen', 'Meeresrauschen', 'Eigene Musik']);
  assert.equal(list[2].attributes['aria-pressed'], 'true');
  now.value += 61000;
  timers.at(-1)[1]();
  assert.equal(fields['[data-left]'].textContent, 'noch 22 min');
  remote.show({ ...state, sound: 'songs', title: 'Sleep, Baby, Sleep' });
  assert.equal(fields['[data-title]'].textContent, 'Sleep, Baby, Sleep', 'the song, not "all songs"');
  remote.show({ ...state, sound: 'library', title: 'Song', remaining: 0, minutes: 0, skip: false });
  assert.equal(fields['[data-sources]'].items, list, 'the list keeps its focus');
  assert.equal(fields['[data-title]'].textContent, 'Song');
  assert.equal(fields['[data-left]'].textContent, 'Läuft ohne Timer');
  assert.equal(fields['[data-next]'].hidden, true);
  remote.show({ ...state, playing: false, remaining: 0, error: 'No sound' });
  assert.equal(fields['[data-left]'].textContent, 'Aus');
  assert.equal(fields['[data-error]'].textContent, 'No sound');
  remote.show({ playing: false, sound: 'box', title: '', volume: 5, volume_min: 1, volume_max: 9, remaining: 0, error: '' });
  remote.hide();
  assert.equal(fields['[data-remote]'].hidden, true);
});

test('the parent sends commands, throttles the slider and reports a refused command', async () => {
  const { remote, fields, minutes, timers, commands, now, refuse } = parent();
  remote.show(state);
  fields['[data-play]'].onclick();
  fields['[data-next]'].onclick();
  minutes[0].onclick();
  fields['[data-sources]'].items[1].onclick();
  assert.deepEqual(commands.splice(0), [
    { command: 'stop' }, { command: 'next' }, { command: 'timer', minutes: 15 }, { command: 'source', sound: 'pink' },
  ]);
  const level = fields['[data-level]'];
  for (const value of ['25', '30', '35']) { level.value = value; level.oninput(); }
  remote.show(state); // an older state must not pull the slider back
  assert.equal(level.value, '35');
  const slides = timers.filter(([ms]) => ms === 150);
  assert.equal(slides.length, 1);
  slides[0][1]();
  assert.deepEqual(commands, [{ command: 'volume', volume: 35 }]);
  now.value += 2000;
  remote.show({ ...state, volume: 12 });
  assert.equal(level.value, 12);
  fields['[data-more]'].onclick();
  assert.equal(fields['[data-details]'].hidden, false);
  assert.equal(fields['[data-more]'].attributes['aria-expanded'], 'true');
  refuse();
  await remote.command({ command: 'play' });
  assert.match(fields['[data-error]'].textContent, /nicht gesteuert/);
});

test('song titles appear, change and leave in every scene, still with reduced motion', async () => {
  const { drawTitle, scenes } = await import('../custom_components/chatassistant/cards/babyphone/scenes.mjs');
  const draw = (name, text, age, gone, still, t = 30) => {
    const letters = [];
    const c = {
      globalAlpha: 1, save() {}, restore() {}, measureText: s => ({ width: s.length * 20 }),
      fillText(s, x, y) {
        assert.ok([x, y, this.globalAlpha].every(Number.isFinite));
        letters.push([s, x, y, this.globalAlpha]);
      },
    };
    drawTitle(c, name, 800, 600, t, text, age, gone, still);
    return letters;
  };
  for (const name of Object.keys(scenes)) {
    const shown = draw(name, 'Good night little star', 60, 0, false);
    assert.match(shown.map(l => l[0]).join(''), /Good night/);
    assert.ok(shown.every(l => l[3] > 0.7 && l[3] < 0.9), 'dimmed');
    assert.ok(draw(name, 'Good night', 0.1, 0, false).every(l => l[3] < 0.2), 'starts invisible');
    assert.ok(draw(name, 'Good night', 60, 1.5, false).every(l => l[3] < 0.4), 'fades out');
    assert.deepEqual(draw(name, 'Good night', 60, 3, false), []);
    assert.deepEqual(draw(name, '', 60, 0, false), []);
    assert.notDeepEqual(draw(name, 'Good', 60, 0, false, 30), draw(name, 'Good', 61, 0, false, 33));
    assert.deepEqual(draw(name, 'Good', 0, 0, true, 30), draw(name, 'Good', 9, 0, true, 33));
  }
});

test('song titles stay below the room climate and inside the picture', async () => {
  const { drawTitle, scenes } = await import('../custom_components/chatassistant/cards/babyphone/scenes.mjs');
  const long = 'A very long title of a lullaby that somebody has found in the own media library '.repeat(3);
  for (const [w, h, top] of [[780, 1688, 380], [1688, 780, 230], [640, 1136, 420]]) {
    const size = Math.min(w, h) / 100 * (h > w ? 8 : 6);
    for (const name of Object.keys(scenes)) for (const text of ['Moon', long]) for (const still of [false, true]) {
      for (let age = still ? 40 : 0.5; age < 50; age += 1.7) {
        const c = {
          save() {}, restore() {}, measureText: s => ({ width: s.length * size * 0.55 }),
          fillText(s, x, y) {
            assert.ok(y - size * 0.9 >= top, `${name} ${w}x${h} at ${age}: ${y} over the climate`);
            // Rising letters come from below, so only the settled title counts.
            if (age > 30) assert.ok(y <= h, `${name} ${w}x${h}: ${y} outside`);
          },
        };
        drawTitle(c, name, w, h, age, text, age, 0, still, top);
      }
    }
  }
});
