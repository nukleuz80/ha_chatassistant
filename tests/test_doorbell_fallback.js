"use strict";

// The go2rtc doorbell stream must not be dropped after 8 s: the HA camera
// joins in parallel and whichever shows a picture first wins (v2.63.3).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
).replace(/\r\n/g, "\n");
const start = source.indexOf("class CaCameraPlayer {");
const end = source.indexOf("\n}\n", start) + 2;
assert.ok(start >= 0 && end > start);
const consts = source.match(/const CA_DOORBELL_[A-Z_]+ = \d+;/g).join("\n");
const fnStart = source.indexOf("function caDoorbellDelays(");
const fnEnd = source.indexOf("\n}\n", fnStart) + 3;
assert.ok(fnStart >= 0);
const delaysFn = source.slice(fnStart, fnEnd);

function makeEngine(timeoutSeconds = 45) {
  const clock = { now: 0 };
  const diagLogs = [];
  const context = {
    AbortController,
    clock,
    console: { info: (...args) => diagLogs.push(args) },
    caT: (text) => text,
    caPlaybackSession: () => {},
    performance: {},
    setInterval: () => 1,
    clearInterval: () => {},
  };
  vm.createContext(context);
  vm.runInContext(
    `${consts}\n${delaysFn}\nDate.now = () => clock.now;\n${source.slice(start, end)}\nthis.Engine = CaCameraPlayer;`,
    context,
  );
  const children = [];
  const host = {
    appendChild(el) { children.push(el); },
  };
  const media = Object.assign(new EventTarget(), {
    dataset: {},
    querySelector: (selector) => selector === ".doorbell-player" ? host : null,
  });
  const status = {};
  const nodes = {
    ".doorbell-player": host, ".doorbell-media": media,
    ".doorbell-status-text": status, ".doorbell-play": {},
  };
  const engine = new context.Engine({ querySelector: (sel) => nodes[sel] }, {
    stream: "eufy_door", camera_entity: "camera.door", event_id: "e1", timeout_seconds: timeoutSeconds,
  });
  context.document = {
    createElement: (localName) => {
      const el = {
        localName,
        dataset: {},
        video: Object.assign(new EventTarget(), { currentTime: 0, readyState: 0, paused: true }),
        isConnected: true,
        removed: false,
        setConfig(cfg) { this.config = cfg; },
        querySelector() { return this.video; },
        remove() { this.removed = true; this.isConnected = false; },
      };
      return el;
    },
  };
  return { engine, clock, children, media, status, context, diagLogs };
}

test("go2rtc keeps running after 8 s and the camera joins only after 15 s", async () => {
  const { engine, clock, children } = makeEngine();
  await engine._mountDoorbellPlayer(false);
  assert.equal(children.length, 1);
  assert.equal(children[0].config.url, "eufy_door");

  clock.now = 9000;
  engine._watchDoorbellPlayer();
  assert.equal(children.length, 1, "no fallback at 9 s");
  assert.equal(children[0].removed, false);

  clock.now = 15500;
  engine._watchDoorbellPlayer();
  assert.equal(children.length, 2, "camera joins in parallel");
  assert.equal(children[1].config.entity, "camera.door");
  assert.equal(children[0].removed, false, "go2rtc is not torn down");
});

test("a late go2rtc picture still wins and drops the camera player", async () => {
  const { engine, clock, children, media, status } = makeEngine();
  await engine._mountDoorbellPlayer(false);
  clock.now = 16000;
  engine._watchDoorbellPlayer();
  clock.now = 16000;
  engine._watchDoorbellPlayer();
  clock.now = 30000;
  engine._watchDoorbellPlayer();
  assert.equal(status.textContent, "Standbild · aktualisiert alle 2 s");

  children[0].video.currentTime = 1;
  children[0].video.readyState = 4;
  engine._watchDoorbellPlayer();
  assert.equal(status.textContent, "Standbild · aktualisiert alle 2 s", "a paused video cannot win");

  children[0].video.paused = false;
  children[0].video.currentTime = 2;
  engine._watchDoorbellPlayer();
  assert.equal(media.dataset.phase, "live");
  assert.equal(engine._doorbellPlayer, children[0]);
  assert.equal(children[1].removed, true);
  assert.equal(children[0].removed, false);
});

test("without a go2rtc stream the camera player is the only one", async () => {
  const { engine, clock, children } = makeEngine();
  engine._doorbell.stream = "";
  await engine._mountDoorbellPlayer(false);
  assert.equal(children[0].config.entity, "camera.door");
  clock.now = 20000;
  engine._watchDoorbellPlayer();
  assert.equal(children.length, 1);
});

test("a short ring window (12 s) still gets the camera before it closes", async () => {
  const { engine, clock, children, context } = makeEngine(12);
  assert.deepEqual({ ...context.caDoorbellDelays(12) }, { fallback: 7200, giveUp: 10000 });
  assert.deepEqual({ ...context.caDoorbellDelays(10) }, { fallback: 6000, giveUp: 8000 });
  assert.deepEqual({ ...context.caDoorbellDelays(45) }, { fallback: 15000, giveUp: 25000 });
  await engine._mountDoorbellPlayer(false);
  clock.now = 7500;
  engine._watchDoorbellPlayer();
  assert.equal(children.length, 2, "camera joins at 7.5 s in a 12 s window");
});

test("the HA camera can win and the go2rtc player is dropped", async () => {
  const { engine, clock, children, media } = makeEngine(12);
  await engine._mountDoorbellPlayer(false);
  clock.now = 8000;
  engine._watchDoorbellPlayer();
  children[1].video.currentTime = 1;
  children[1].video.readyState = 4;
  children[1].video.paused = false;
  engine._watchDoorbellPlayer();
  assert.equal(media.dataset.phase, "live");
  assert.equal(engine._doorbellPlayer, children[1]);
  assert.equal(children[0].removed, true);
  assert.equal(children[1].removed, false);
});

test("go2rtc can still win when its module loads after the HA fallback mounts", async () => {
  const { engine, clock, children, context } = makeEngine();
  const load = Promise.withResolvers();
  context.caLoadWebRtcCamera = () => load.promise;
  context.caLocalImagePath = () => "";
  context.customElements = { get: () => true };
  engine._nativeCamera = true;
  engine._getHass = () => ({ states: { "camera.door": { state: "idle" } } });
  engine.start();

  clock.now = 16000;
  engine._watchDoorbellPlayer();
  assert.equal(children[0].localName, "ha-camera-stream");
  load.resolve();
  await load.promise;
  assert.equal(children[1].localName, "webrtc-camera");
  assert.equal(children[0].removed, false);

  children[1].video.paused = false;
  children[1].video.readyState = 4;
  children[1].video.currentTime = 1;
  engine._watchDoorbellPlayer();
  assert.equal(engine._doorbellPlayer, children[1]);
  assert.equal(children[0].removed, true);
});

test("diagnosis captures NotAllowedError on video.play(), logs on give-up, and finds deep shadow video", async () => {
  const { engine, clock, children, media, diagLogs } = makeEngine();
  await engine._mountDoorbellPlayer(false);
  // Replace video with a deep nested shadowRoot video whose play() rejects with NotAllowedError
  const deepVideo = Object.assign(new EventTarget(), {
    currentTime: 0,
    readyState: 1,
    networkState: 2,
    paused: true,
    play: () => Promise.reject(Object.assign(new Error("blocked"), { name: "NotAllowedError" })),
  });
  children[0].querySelector = () => null;
  children[0].shadowRoot = {
    querySelector: () => null,
    children: [{ shadowRoot: { querySelector: () => deepVideo, children: [] } }],
  };
  engine._observeDoorbellVideo(children[0]);
  await new Promise((r) => setTimeout(r, 10));

  clock.now = 16000;
  engine._watchDoorbellPlayer();
  clock.now = 30000;
  engine._watchDoorbellPlayer();
  assert.equal(diagLogs.length, 1);
  const diag = engine.getDiagnosis();
  assert.equal(diag.players[0].hasVideo, true);
  assert.equal(diag.players[0].playResult, "NotAllowedError");
  assert.match(diag.summary, /play=NotAllowedError/);

  // Already-playing video discovered late immediately switches to live
  const liveVideo = Object.assign(new EventTarget(), {
    currentTime: 1,
    readyState: 4,
    paused: false,
    ended: false,
  });
  children[0].shadowRoot = { querySelector: () => liveVideo };
  engine._observeDoorbellVideo(children[0]);
  assert.equal(media.dataset.phase, "live");
});

test("door confirm dialog and toasts sit above the doorbell pop-up (v2.75.7)", () => {
  const z = (re) => Number(source.match(re)[1]);
  const doorbell = z(/\.dock-doorbell-layer \{[^}]*?z-index: (\d+);/);
  assert.ok(z(/\.ca-dialog-backdrop \{[^}]*?z-index: (\d+);/) > doorbell);
  assert.ok(z(/\.ca-toasts \{[^}]*?z-index: (\d+);/) > doorbell);
});

test("confirmed unlock still runs after the pop-up was closed (v2.75.7)", async () => {
  const fnStart = source.indexOf("  async _unlockDoorbell() {");
  const fnEnd = source.indexOf("\n  }\n", fnStart) + 4;
  const calls = [];
  const context = {
    caT: (text) => text,
    caToast: () => {},
    performance: {},
    setTimeout: () => 0,
    caConfirmDoorUnlock: async () => {
      dock._doorbell = null; // user closed the pop-up while the dialog was open
      return true;
    },
  };
  vm.createContext(context);
  vm.runInContext(`class Dock {\n${source.slice(fnStart, fnEnd)}\n}\nthis.Dock = Dock;`, context);
  const dock = new context.Dock();
  context.dock = dock;
  dock._doorbell = { event_id: "e1", unlock_script: "script.tuer" };
  dock.shadowRoot = { getElementById: () => null };
  dock.closeDoorbell = () => {};
  dock._rt = { state: { _hass: { callService: async (...args) => calls.push(args) } } };
  await dock._unlockDoorbell();
  assert.equal(JSON.stringify(calls), JSON.stringify([["script", "turn_on", { entity_id: "script.tuer" }]]));
});

const visitStatus = source.slice(source.indexOf("function caVisitStatus("), source.indexOf("function caVisitNames("));

test("one click corrects the live visit type without speaking or unlocking", async () => {
  class Element {
    constructor() { this.children = []; }
    append(item) { this.children.push(item); }
    replaceChildren() { this.children = []; }
    setAttribute(name, value) { this[name] = value; }
  }
  const names = source.slice(source.indexOf("function caVisitNames("), source.indexOf("function caChatMid("));
  const watch = source.slice(source.indexOf("  async _watchVisit("), source.indexOf("  _renderDoorbell() {"));
  const dock = vm.runInNewContext(visitStatus + names + "\n({" + watch + "})", {
    caT: text => text, clearTimeout,
    document: { createElement: () => new Element() },
    window: { addEventListener() {}, removeEventListener() {} },
  });
  const calls = [];
  let publish;
  const hass = {
    user: { is_admin: true },
    callWS: async message => calls.push({ ...message }),
    connection: {
      subscribeMessage: async update => { publish = update; return async () => {}; },
    },
  };
  dock._rt = { state: { _hass: hass, _stationId: "test" } };
  dock._doorbell = { event_id: "visit" };
  const host = new Element();
  const status = {};
  host.parentElement = { querySelector: () => status };
  await dock._watchVisit(host);
  const state = { phase: "listen", owner: false, lines: ["hello", "reply"], choices: ["unknown", "parcel"], quick: [] };
  await publish({ ...state, kind: "unknown" });
  assert.equal(status.textContent, "Assistent hört zu");
  const group = host.children.find(item => item.role === "group");
  assert.deepEqual(group.children.map(btn => btn.textContent), ["Paket"]);
  group.children[0].onclick();
  assert.deepEqual(calls, [{ type: "chatassistant/door_visit", station_id: "test", event_id: "visit", action: "select", kind: "parcel" }]);
  await publish({ ...state, kind: "parcel", quick: ["Danke!"] });
  assert.equal(host.children[0].textContent, "Besuchsart · Paket");
  assert.ok(host.children.some(item => item.textContent === "Danke!"));
  dock._disposeVisit();
});

test("timer starts the door microphone once and takeover relays PCM in both directions", async () => {
  class Element {
    constructor() { this.children = []; }
    append(item) { this.children.push(item); }
    replaceChildren() { this.children = []; }
    setAttribute() {}
  }
  const watch = source.slice(source.indexOf("  async _watchVisit("), source.indexOf("  _renderDoorbell() {"));
  for (const owner of [true, false]) {
    const calls = [], played = [];
    let publish, processor, stopped = false;
    const track = { addEventListener() {}, stop() { stopped = true; } };
    const stream = { getTracks: () => [track], getAudioTracks: () => [track] };
    class AudioContext {
      currentTime = 0;
      async resume() {}
      async close() {}
      createMediaStreamSource() { return { connect() {}, disconnect() {} }; }
      createScriptProcessor() { return processor = this.createMediaStreamSource(); }
      createBuffer(_, length) { return { duration: length / 16000, getChannelData: () => new Float32Array(length) }; }
      createBufferSource() { return { connect() {}, start() { played.push(this.buffer); } }; }
    }
    const dock = vm.runInNewContext(visitStatus + "\n({" + watch + "})", {
      AudioContext, clearTimeout, atob, caT: text => text, caPlaybackSession: () => {},
      caBytesToBase64: bytes => Buffer.from(bytes).toString("base64"),
      document: { createElement: () => new Element() },
      caCapture: async () => stream,
      window: { addEventListener() {}, removeEventListener() {} },
    });
    const intercom = { phase: "intercom", owner, peer: !owner, speaking: owner, lines: [] };
    const hass = {
      user: { is_admin: true },
      callWS: async message => {
        calls.push(message);
        if (message.action === "talk") await publish(intercom);
      },
      connection: { subscribeMessage: async update => { publish = update; return async () => {}; } },
    };
    dock._rt = { state: { _hass: hass, _stationId: "test" } };
    dock._doorbell = { event_id: "visit" };
    const host = new Element();
    host.parentElement = { querySelector: () => ({}) };
    await dock._watchVisit(host);
    await publish({ phase: "ready", lines: [] });
    assert.equal(calls.length, 0);
    if (owner) {
      await publish({ automatic: true });
      await publish({ automatic: true });
      assert.deepEqual(calls.map(c => c.action), ["start"]);
      await publish(intercom);
    } else {
      await publish({ phase: "listen", owner: false, can_talk: true, lines: [], quick: [] });
      host.children.find(item => item.textContent === "Annehmen").onclick();
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(calls[0].action, "talk");
      host.children.find(item => item.textContent === "Sprechen").onclick();
      assert.equal(calls.at(-1).action, "switch");
      await publish({ ...intercom, speaking: true });
    }
    assert.equal(track.enabled, true);
    processor.onaudioprocess({ target: processor, inputBuffer: { getChannelData: () => new Float32Array(2048).fill(0.5) } });
    const { action, pcm } = calls.at(-1);
    assert.equal(action, "relay");
    assert.equal(Buffer.from(pcm, "base64").readInt16LE(), 16384);
    await publish({ ...intercom, speaking: false });
    assert.equal(track.enabled, false);
    await publish({ pcm });
    assert.equal(played.length, 1);
    dock._disposeVisit();
    assert.equal(stopped, true);
  }
});

function cameraMarkup() {
  const context = {
    customElements: { get: () => true }, HTMLElement: class {}, navigator: {},
    URLSearchParams, setTimeout, clearTimeout,
  };
  vm.runInNewContext(source + "\nthis.Card = ChatAssistantCard; this.Dock = ChatAssistantDock;", context);
  context.window = { AudioContext: class {} };
  context.navigator.mediaDevices = { getUserMedia() {} };
  const card = {
    _rt: { dock: {} }, _hass: { user: { is_admin: true } }, _cameraHistoryKey: () => "history",
  };
  const render = camera => context.Card.prototype._cameraTabHtml.call(card, camera);
  return { context, card, render };
}

test("camera groups keep fullscreen in the picture and gate talk, replies and unlock", () => {
  const { render, context, card } = cameraMarkup();
  const bell = { kind: "doorbell", can_talk: true, talkback: true, has_unlock: true };
  const html = render(bell);
  assert.match(html, /id="cameraFullscreen" aria-label="Vollbild"[^]*?<\/button>\s*<\/div>/);
  assert.match(html, /ca-section-title">Gegensprechen[^]*?Experimentell[^]*?id="cameraSound"/);
  assert.match(html, /id="cameraTalk"[^>]*aria-pressed="false"\s*>/);
  assert.match(html, /<ha-switch id="cameraHalfDuplex"/);
  assert.match(html, /ca-section-title">Kurzantworten[^]*?id="cameraQuick"/);
  assert.match(html, /ca-section-title">Tür<\/div>\s*<button[^>]*id="cameraUnlock"/);
  assert.match(html, /ca-camera-history ca-set-group[^]*?ca-section-title" id="cameraHistoryTitle"/);

  const limited = render({ kind: "doorbell", can_talk: false });
  assert.match(limited, /id="cameraTalk"[^>]*hidden/);
  assert.doesNotMatch(limited, /cameraQuick|cameraUnlock|Kurzantworten/);
  assert.doesNotMatch(render({ kind: "camera" }), /cameraTalk|cameraHalfDuplex|cameraHistoryTitle/);
  context.navigator.mediaDevices = undefined;
  assert.doesNotMatch(render(bell), /cameraTalk/);
  card._hass.user.is_admin = false;
  assert.doesNotMatch(render(bell), /cameraQuick/);
});

test("popup groups keep the sound binding and hide the door action without a script", () => {
  const { context } = cameraMarkup();
  const layer = { querySelector: () => ({}) };
  const dock = {
    shadowRoot: { getElementById: () => layer }, _doorbell: { title: "Test" }, _renderDoorbellTabs() {},
  };
  const render = () => context.Dock.prototype._renderDoorbell.call(dock);
  render();
  assert.match(layer.innerHTML, /id="ringTalkback"[^]*?Gegensprechen[^]*?id="cameraSound"[^]*?Kurzantworten/);
  assert.match(layer.innerHTML, /id="doorbellOpen" hidden/);
  dock._doorbell.unlock_script = true;
  render();
  assert.match(layer.innerHTML, /id="doorbellOpen"\s*>/);
});

test("popup binds the discovered speaker and preserves the quick reply order", async () => {
  const { context } = cameraMarkup();
  context.document = { createElement: () => ({}) };
  const camera = {
    id: "bell", talkback: true, listen: true, can_talk: true,
    quick: ["Komme gleich", "Bitte morgen wiederkommen", "Ich übernehme"],
  };
  const talk = { hidden: true, querySelector: () => ({}) };
  const buttons = [];
  const quick = { append: btn => buttons.push(btn), querySelectorAll: () => buttons };
  const host = {
    isConnected: true,
    querySelector: selector => ({ "#cameraTalk": talk, "#cameraQuick": quick })[selector],
  };
  let selection;
  const dock = {
    _rt: { state: { _hass: { user: { is_admin: true } } }, cameras: [camera] },
    _doorbellVideoSession: { _syncSound() {} },
    _bindTalkback: context.Dock.prototype._bindTalkback,
    _bindTranslate() {},
    _watchVisit: (_, live) => { selection = live.index; },
  };
  await context.Dock.prototype._ringTalkback.call(dock, host, camera.id);
  assert.equal(talk.hidden, false);
  assert.equal(typeof talk.onclick, "function");
  assert.deepEqual(buttons.map(btn => btn.textContent), camera.quick);
  buttons[2].onclick();
  assert.equal(selection, 2);
});

function makeSoundEngine() {
  const fixture = makeEngine();
  const { engine, context } = fixture;
  context.window = new EventTarget();
  const half = new EventTarget();
  const button = Object.assign(new EventTarget(), {
    setAttribute(name, value) { this[name] = value; },
    querySelector() { return this; },
  });
  const query = engine.shadowRoot.querySelector;
  engine.shadowRoot.querySelector = sel => ({
    "#cameraSound": button, "#cameraHalfDuplex": half,
  })[sel] || query(sel);
  return { ...fixture, half, button };
}

test("popup disables listening without audio and respects half duplex on a late track", async () => {
  const { engine, children, button, half } = makeSoundEngine();
  engine.bindSound("station", false);
  await engine._mountDoorbellPlayer();
  assert.equal(children[0].config.media, "video,audio");
  const video = children[0].video;
  Object.assign(video, { paused: false, readyState: 4, currentTime: 1,
    srcObject: { getAudioTracks: () => [] } });
  engine._watchDoorbellPlayer();
  assert.equal(button.disabled, true);
  assert.equal(button.hidden, true);
  assert.equal(button.title, "Kamera liefert keinen Ton");
  video.srcObject.getAudioTracks = () => [{ readyState: "live" }];
  engine._watchDoorbellPlayer();
  assert.equal(button.disabled, false);
  assert.equal(button.hidden, false);
  button.dispatchEvent(new Event("click"));
  assert.equal(video.muted, false);
  engine.speaking = true;
  half.checked = true;
  half.dispatchEvent(new Event("change"));
  assert.equal(video.muted, true);
  assert.equal(button["aria-pressed"], "true");
  engine.speaking = false;
  engine._syncSound();
  assert.equal(video.muted, false);
  video.srcObject.getAudioTracks = () => [{ readyState: "ended" }];
  engine._watchDoorbellPlayer();
  assert.equal(button.disabled, true);
  assert.equal(button.hidden, true);
  assert.equal(video.muted, true);
});

for (const popup of [true, false]) {
  test(`Eufy audio in ${popup ? "popup" : "camera tab"} is opt-in and released on end`, async () => {
    const { engine, context, button, half } = makeSoundEngine();
    let onMessage, unsubscribed, closed;
    const starts = [];
    const gains = [];
    context.atob = atob;
    context.window.AudioContext = context.AudioContext = class {
      currentTime = 0;
      createGain() {
        const node = { gain: { setTargetAtTime(value) { this.value = value; } }, connect: next => next };
        gains.push(node);
        return node;
      }
      createDynamicsCompressor() { return { threshold: {}, ratio: {}, connect: next => next }; }
      async resume() {}
      async close() { closed = true; }
      createBuffer() { return { duration: .0625, getChannelData: () => new Float32Array(1000) }; }
      createBufferSource() { return { connect() {}, start(at) { starts.push(at); } }; }
    };
    engine._nativeCamera = !popup;
    engine._doorbell[popup ? "profile_id" : "id"] = "mock";
    engine._getHass = () => ({ connection: {
      async subscribeMessage(receive, request) {
        assert.equal(request.type, "chatassistant/camera_prepare");
        assert.equal(request.station_id, "station");
        assert.equal(request.profile_id, "mock");
        assert.equal(request.listen, true);
        onMessage = receive;
        return async () => { unsubscribed = true; };
      },
    } });
    engine.bindSound("station", true);
    assert.equal(button.disabled, false);
    assert.equal(button.hidden, false);
    assert.equal(onMessage, undefined);
    button.dispatchEvent(new Event("click"));
    await new Promise(resolve => setImmediate(resolve));
    onMessage({ pcm: "AAE=" });
    assert.deepEqual(starts, [.08]);
    // A near-silent Eufy packet is boosted, but at most 24-fold.
    assert.equal(gains[1].gain.value, 24);
    engine.speaking = true;
    half.checked = true;
    half.dispatchEvent(new Event("change"));
    onMessage({ pcm: "AAE=" });
    assert.equal(starts.length, 1);
    half.checked = false;
    half.dispatchEvent(new Event("change"));
    onMessage({ pcm: "AAE=" });
    assert.equal(starts.length, 2);
    if (popup) {
      onMessage({ ended: true });
      assert.equal(button.disabled, true);
      assert.equal(button.hidden, true);
    } else {
      button.dispatchEvent(new Event("click"));
      assert.equal(button["aria-pressed"], "false");
    }
    assert.ok(unsubscribed && closed);
    onMessage({ pcm: "AAE=" });
    assert.equal(starts.length, 2);
  });
}

test("the microphone releases a playback session left by a baby monitor or doorbell", async () => {
  const code = source.slice(source.indexOf("function caPlaybackSession("), source.indexOf("async function caMonitorDescription("));
  const audioSession = { type: "playback" };
  const mediaDevices = {
    async getUserMedia({ audio }) {
      if (audio && !["auto", "play-and-record"].includes(audioSession.type)) throw new Error("InvalidStateError");
      return "stream";
    },
  };
  const capture = vm.runInNewContext(code + "\ncaCapture", { navigator: { audioSession, mediaDevices } });
  await capture({ video: true });
  assert.equal(audioSession.type, "playback", "a camera alone keeps the sound");
  assert.equal(await capture({ audio: true }), "stream");
  assert.equal(audioSession.type, "auto");
  assert.doesNotMatch(source, /getUserMedia\(\{\s*audio: (?!false)/, "every microphone start uses caCapture");
});

test("iOS playback session survives the silent switch and leaves calls alone", () => {
  const code = source.slice(source.indexOf("function caPlaybackSession("), source.indexOf("async function caMonitorDescription("));
  const audioSession = { type: "auto" };
  const set = vm.runInNewContext(code + "\ncaPlaybackSession", { navigator: { audioSession } });
  set(true);
  assert.equal(audioSession.type, "playback");
  set(false);
  assert.equal(audioSession.type, "auto");
  audioSession.type = "play-and-record";
  set(true);
  set(false);
  assert.equal(audioSession.type, "play-and-record");
  assert.doesNotThrow(() => vm.runInNewContext(code + "\ncaPlaybackSession(true)", {}));
});

test("opening too long after the ring says so instead of a general error", async () => {
  const part = (start) => source.slice(source.indexOf(start), source.indexOf("\n  }\n", source.indexOf(start)) + 4);
  for (const [code, hint] of [["not_ringing", "Öffnen geht nur kurz nach dem Klingeln."], ["unlock_failed", "Türöffner hat nicht reagiert"]]) {
    const toasts = [];
    const context = vm.createContext({
      caT: text => text, caToast: (_root, text, kind) => toasts.push([text, kind]), caConfirmDoorUnlock: async () => true,
    });
    const card = vm.runInContext(`({\n${part("  async _unlockDoorbell() {")},\n${part("  async _unlockCameraView(")}\n})`, context);
    const refuse = async () => { throw { code, message: "x" }; };
    card.shadowRoot = { getElementById: () => null };
    card._rt = { state: { _hass: { callWS: refuse }, _stationId: "st_a" } };
    card._doorbell = { event_id: "e1", unlock_lock: true, profile_id: "p1" };
    await card._unlockDoorbell();
    card._cameraView = { camera: { unlock_lock: true } };
    card._cameraCommand = refuse;
    await card._unlockCameraView(card._cameraView, {});
    assert.equal(toasts.length, 2);
    for (const [text, kind] of toasts) {
      assert.ok(text.startsWith(hint), text);
      assert.equal(kind, code === "not_ringing" ? "info" : "error");
    }
    assert.equal(card._doorbellUnlocking, false);
  }
});

test("linked camera has one doorbell tab, text speech and one view during a ring", () => {
  const { context, card, render } = cameraMarkup();
  const camera = { kind: "doorbell", id: "bell", name: "Demo", speech_camera_id: "yard", can_talk: true };
  card._rt.cameras = [camera];
  card._hass.user.is_admin = false;
  Object.assign(card, {
    _unseenTranscriptCount: () => 0, _may: key => key === "cameras",
    _statsAvailable: () => false, _xploraTabAvailable: () => false,
    _cameraIcon: context.Card.prototype._cameraIcon,
    _refreshTabBar() {}, _loadCameraHistory() {},
    _cameraView: { camera, root: { isConnected: true }, player: {} },
  });
  const tabs = context.Card.prototype._defaultTabs.call(card);
  assert.deepEqual(Array.from(tabs, tab => tab.id), ["cam:bell"]);
  assert.match(render(camera), /id="cameraTalk"[^>]*aria-pressed="false"\s*>/);
  assert.match(render(camera), /id="cameraSay"/);
  context.document = { hidden: false };
  context.setTimeout = () => 1;
  assert.equal(context.Card.prototype._showCameraRing.call(card, {
    profile_id: "bell", event_id: "ring",
  }), true, "the current view handles the ring without a second player");
});

test("device openers require confirmation in the popup and the camera tab", async () => {
  const part = start => source.slice(source.indexOf(start), source.indexOf("\n  }\n", source.indexOf(start)) + 4);
  const calls = [], questions = [];
  let consent = false;
  const card = vm.runInNewContext(`(() => {
    ${source.slice(source.indexOf("function caConfirmDoorUnlock("), source.indexOf("function caCameraStatusHtml("))}
    return {
      ${part("  async _unlockDoorbell() {")},
      ${part("  async _unlockCameraView(")},
      ${part("  _cameraCommand(type, view) {")}
    };
  })()`, {
    caDialog: async (_, options) => { questions.push(options); return consent; },
    caT: String, caToast() {}, performance: {}, setTimeout() {},
  });
  card.shadowRoot = { getElementById: () => null };
  card._hass = { callWS: async command => calls.push(command) };
  card._stationId = "desk";
  card._rt = { state: card };
  card._doorbell = { event_id: "ring", profile_id: "bell", unlock_device: true };
  card._cameraView = { camera: { id: "bell", unlock_device: true } };
  for (consent of [false, true]) {
    await card._unlockDoorbell();
    await card._unlockCameraView(card._cameraView, {});
    assert.equal(calls.length, consent ? 2 : 0);
  }
  assert.equal(questions.length, 4);
  assert.ok(questions.every(q => q.danger && !q.message.includes("5 Sekunden")));
  for (const command of calls) assert.deepEqual({ ...command }, {
    type: "chatassistant/camera_unlock", station_id: "desk", profile_id: "bell",
  });
});

test("linked ring popup uses the original camera for live and typed speech", async () => {
  const { context } = cameraMarkup();
  const camera = { id: "bell", linked_camera: true, speech_camera_id: "yard", can_talk: true };
  const talk = { hidden: true, querySelector: () => ({}), setAttribute() {} };
  const input = { value: "Hello" }, send = {};
  const form = { querySelector: key => key === "input" ? input : send };
  const slot = { insertAdjacentHTML(where, html) { assert.match(html, /id="cameraSay"/); } };
  const host = {
    isConnected: true,
    querySelector: key => ({ "#cameraTalk": talk, "#cameraTranslate": slot, "#cameraSay": form })[key],
  };
  const dock = {
    _rt: { state: { _hass: { user: { is_admin: false } }, _stationId: "desk" }, cameras: [camera] },
    _doorbellVideoSession: { _syncSound() {} },
  };
  const calls = [];
  context.caSpeakThroughCamera = args => { calls.push(args); return args.onEnd; };
  await context.Dock.prototype._ringTalkback.call(dock, host, camera.id);
  assert.equal(talk.hidden, false);
  talk.onclick();
  talk.onclick();
  form.onsubmit({ preventDefault() {} });
  assert.deepEqual(calls.map(c => [c.cameraId, c.stationId, c.text]), [
    ["yard", "desk", undefined], ["yard", "desk", "Hello"],
  ]);
  // An existing profile can also offer provider-specific quick replies.
  dock._rt.state._hass.user.is_admin = true;
  camera.talkback = true;
  camera.quick = ["Demo"];
  const buttons = [];
  const select = host.querySelector;
  host.querySelector = key => key === "#cameraQuick"
    ? { append: btn => buttons.push(btn) } : select(key);
  context.document = { createElement: () => ({}) };
  dock._bindTalkback = context.Dock.prototype._bindTalkback;
  dock._bindTranslate = () => {};
  await context.Dock.prototype._ringTalkback.call(dock, host, camera.id);
  assert.deepEqual(buttons.map(btn => btn.textContent), camera.quick);
  talk.onclick();
  assert.equal(calls[2].cameraId, "yard");
});

test("a linked card ring keeps the opener in the popup and pauses the other player", () => {
  const { context, card } = cameraMarkup();
  context.document = { hidden: false };
  card._cameraView = {
    camera: { kind: "doorbell", id: "bell", linked_camera: true, card_button: true },
    root: { isConnected: true }, player: {},
  };
  card._pauseCameraView = () => { card._cameraView.player = null; };
  assert.equal(context.Card.prototype._showCameraRing.call(card, { profile_id: "bell" }), false);
  assert.equal(card._cameraView.player, null);
  card._cameraView.camera.card_button = false;
  card._cameraView.player = {};
  card._hass.user.is_admin = true;
  assert.equal(context.Card.prototype._showCameraRing.call(card, {
    profile_id: "bell", door_assistant: true,
  }), false);
  assert.equal(card._cameraView.player, null);
});
