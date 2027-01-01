"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
).replace(/\r\n/g, "\n");

function section(start, end) {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from);
  assert.ok(from >= 0 && to > from, start);
  return source.slice(from, to);
}

function setup() {
  const asked = [];
  const context = {
    window: { isSecureContext: true, addEventListener() {} },
    navigator: { mediaDevices: { getUserMedia() {} } },
    console: { warn() {}, error() {}, log() {}, debug() {} },
    DOMException, Date, clearTimeout, sessionStorage: { removeItem() {} },
    caT: (text) => text, caToast() {}, caExternalPeer: () => false, caRejectText: () => "",
    CA_CAMERA_SAVER_KEY: "", safeGetStorage: () => "", caCameraVideo: () => ({}), caCameraBitrate() {},
    caResolveDevice: async () => ({ id: "", missing: false }),
    caCapture: (constraints) => new Promise((resolve, reject) => { asked.push({ constraints, resolve, reject }); }),
    RTCPeerConnection: class {
      signalingState = "stable";
      getTransceivers() { return []; }
      addTransceiver() {}
      addTrack() { return {}; }
      createDataChannel() { return {}; }
      async createOffer() { return { type: "offer", sdp: "v=0" }; }
      async setLocalDescription() {}
      close() {}
    },
  };
  const { WebRTCManager, Card } = vm.runInNewContext(`${section("const CA_SCREEN_SHARE_CHANNEL", "class ConsentDialog")}
    class Card {
      ${section("  _captionsOn() {", "  async _toggleCaptions(")}
      ${section("  _cancelCaptionRequest() {", "  /** Field for typed answers")}
      ${section("  async _startCall(", "  _handleIncomingCall(")}
      ${section("  _handleCallRejected(", "  _mediaNoticeHtml(")}
      ${section("  _onCallEndedByPeer(", "  _terminateCall(")}
      ${section("  _terminateCall(", "\n  async _leaveConference(")}
    }
    ({ WebRTCManager, Card })`, context);
  const sent = [];
  const noop = () => {};
  const card = Object.assign(new Card(), {
    _webrtc: new WebRTCManager(), sent, history: [], _peerMutes: new Map(),
    _may: () => true,
    _signaling: { sendOffer: async (...args) => { sent.push(args); }, sendCallEnd: async () => {} },
    _chat: { activate: noop }, _audioSynth: { stop: noop, playBusyTone: noop },
    _addCallHistory(...args) { this.history.push(args); },
  });
  for (const name of ["_initCallModules", "_clearMissedCalls", "_updateView", "_refreshMediaNotice",
    "_noteDeviceFallback", "_noteMissedCall", "_stopDictation", "_stopMuteWatch", "_isEngine", "_isPreviewMode"]) {
    card[name] = noop;
  }
  return { card, asked, sent };
}

const settle = () => new Promise((resolve) => { setImmediate(resolve); });

function stream(kind) {
  const track = { kind, live: true, stop() { this.live = false; } };
  return { track, getTracks: () => [track], getVideoTracks: () => (kind === "video" ? [track] : []) };
}

test("hanging up while the browser asks for the camera sends nothing and frees the camera", async () => {
  const { card, asked, sent } = setup();
  const starting = card._startCall("kitchen", "Kitchen", "video");
  await settle();
  card._terminateCall();
  const late = stream("video");
  asked[0].resolve(late);
  await starting;
  assert.deepEqual(sent, []);
  assert.equal(late.track.live, false);
  assert.equal(card._webrtc._localStream, null);
});

test("the children's phone ignores cancelled offers and local microphone failures", async () => {
  const { card } = setup();
  const notices = [];
  card._layout = "kids";
  card._noteUnanswered = (...args) => notices.push(args);
  card._webrtc.initialize = async () => {};
  card._webrtc.createOffer = async () => ({ type: "offer", sdp: "" });
  let fail;
  card._signaling.sendOffer = () => new Promise((resolve, reject) => { fail = reject; });
  const first = card._startCall("kitchen", "Kitchen", "audio");
  await settle();
  card._terminateCall();
  card._signaling.sendOffer = async () => {};
  await card._startCall("office", "Office", "audio");
  fail(new Error("offline"));
  await first;
  assert.equal(card._call.peerId, "office");
  assert.deepEqual(notices, []);
  card._onCallEndedByPeer({ reason: "busy" });
  assert.deepEqual(notices, [["office", "busy"]]);

  card._webrtc.initialize = async () => { throw new DOMException("denied", "NotAllowedError"); };
  await card._startCall("kitchen", "Kitchen", "audio");
  assert.equal(card._call, null);
  assert.deepEqual(notices, [["office", "busy"]]);
});

test("a late camera never reaches the next audio call", async () => {
  const { card, asked, sent } = setup();
  const first = card._startCall("kitchen", "Kitchen", "video");
  await settle();
  card._terminateCall();
  const second = card._startCall("office", "Office", "audio");
  await settle();
  const late = stream("video"), mic = stream("audio");
  asked[0].resolve(late);
  await first;
  assert.equal(card._call.peerId, "office");
  asked[1].resolve(mic);
  await second;
  assert.equal(late.track.live, false);
  assert.equal(mic.track.live, true);
  assert.equal(card._webrtc._localStream, mic);
  assert.deepEqual(sent.map(([target]) => target), ["office"]);
});

test("a late refusal ends neither the next call nor adds history", async () => {
  const { card, asked } = setup();
  const first = card._startCall("kitchen", "Kitchen", "audio");
  await settle();
  asked[0].resolve(stream("audio"));
  await first;
  card._terminateCall();
  const entries = card.history.length;
  card._handleCallRejected({ callee_id: "kitchen", reason: "declined" });
  assert.equal(card.history.length, entries);

  const second = card._startCall("office", "Office", "audio");
  await settle();
  asked[1].resolve(stream("audio"));
  await second;
  card._handleCallRejected({ callee_id: "kitchen", reason: "declined" });
  assert.equal(card._call.peerId, "office");
  card._handleCallRejected({ callee_id: "office", reason: "declined" });
  assert.equal(card._call, null);
});

test("a reconnected card stops ringing only when Home Assistant has no call", () => {
  const start = source.indexOf("      case 'signaling_resumed':");
  const body = source.slice(start, source.indexOf("      case 'conference_peer_joined'", start));
  const resume = vm.runInNewContext(`(function (event) { switch (event.event_type) { ${body} } })`);
  const run = (call, in_call) => {
    const state = { ended: 0, restarted: 0 };
    resume.call({
      _call: call, _webrtc: { restartAll() { state.restarted += 1; } },
      _onCallEndedByPeer() { state.ended += 1; },
    }, { event_type: "signaling_resumed", in_call });
    return state.ended;
  };
  assert.equal(run({ state: "ringing" }, false), 1);
  assert.equal(run({ state: "calling", offered: true }, false), 1);
  assert.equal(run({ state: "calling" }, false), 0);
  assert.equal(run({ state: "ringing" }, true), 0);
  assert.equal(run({ state: "ringing" }, undefined), 0);
  assert.equal(run({ state: "ringing", is_room: true }, false), 0);
  assert.equal(run({ state: "connected" }, false), 0);
});

test("lost speech results time out without a reconnect and never reuse a socket handler", async () => {
  const timers = new Set();
  const code = section("class CaSttSegment {", "class CaPhoneTranscriber {");
  const { CaSttSegment, TranscriptionEngine } = vm.runInNewContext(
    `${code}\n({ CaSttSegment, TranscriptionEngine })`, {
      caT: (text) => text,
      setTimeout(fn) { timers.add(fn); return fn; },
      clearTimeout(fn) { timers.delete(fn); },
    },
  );
  const sent = [], lines = [];
  const socket = () => ({ readyState: 1, send(data) { sent.push(data); } });
  const hass = { connection: {
    socket: socket(),
    async subscribeMessage(receive) {
      receive({ type: "ready", handler_id: 1 });
      return () => {};
    },
  } };
  const engine = new TranscriptionEngine({ getHass: () => hass, onLocal: (text) => lines.push(text) });
  const segment = async () => {
    const item = new CaSttSegment(engine, ++engine._seq);
    engine._segments.add(item);
    await item.open(hass);
    return item;
  };
  const lost = await segment();
  hass.connection.socket = socket();
  lost.end();
  assert.equal(sent.length, 0);
  const next = await segment();
  next.end();
  assert.equal(sent.length, 1);
  next._onEvent({ type: "result", text: "Next" });
  assert.deepEqual(lines, []);
  assert.equal(timers.size, 1);
  for (const expire of timers) expire();
  lost._onEvent({ type: "result", text: "Late" });
  assert.deepEqual(lines, ["Next"]);
  assert.equal(engine._segments.size, 0);
  assert.equal(timers.size, 0);
});
