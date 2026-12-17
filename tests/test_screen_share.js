"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"), "utf8",
);
const code = source.slice(source.indexOf("const CA_SCREEN_SHARE_CHANNEL"), source.indexOf("class ConsentDialog"));

function setup(userAgent = "Chrome/130") {
  const calls = [];
  const track = () => ({ readyState: "live", stop() { this.readyState = "ended"; } });
  const video = track(), sound = track(), camera = track();
  const navigator = {
    userAgent,
    mediaDevices: {
      async getDisplayMedia(options) {
        calls.push(options);
        return {
          getTracks: () => [video, sound],
          getVideoTracks: () => [video],
          getAudioTracks: () => [sound],
        };
      },
    },
  };
  class PC {
    signalingState = "stable";
    transceivers = [];
    getTransceivers() { return this.transceivers; }
    createDataChannel() { return { readyState: "open", send() {} }; }
    addTransceiver(kind, { direction }) {
      const sender = { track: null, async replaceTrack(next) { this.track = next; } };
      const t = { sender, receiver: { track: { kind } }, direction };
      this.transceivers.push(t);
      return t;
    }
    addTrack(track) {
      const t = this.addTransceiver(track.kind, { direction: "sendrecv" });
      t.sender.track = track;
      return t.sender;
    }
    description(type) {
      const sdp = this.transceivers.map((t) => 'm=' + t.receiver.track.kind + ' 9 RTP/AVP 0\r\n').join("");
      return { type, sdp };
    }
    async createOffer() { return this.description("offer"); }
    async createAnswer() { return this.description("answer"); }
    async setLocalDescription(desc) {
      this.localDescription = desc;
      if (desc.type === "answer") for (const t of this.transceivers) t.currentDirection = t.direction;
      this.signalingState = desc.type === "offer" ? "have-local-offer" : "stable";
      this.onsignalingstatechange();
    }
    async setRemoteDescription(desc) {
      this.remoteDescription = desc;
      this.signalingState = desc.type === "offer" ? "have-remote-offer" : "stable";
      const lines = [...desc.sdp.matchAll(/^m=(audio|video) /gm)];
      for (const [, kind] of lines.slice(this.transceivers.length)) {
        this.addTransceiver(kind, { direction: "recvonly" });
      }
      for (const t of this.transceivers) t.currentDirection = t.direction;
      this.onsignalingstatechange();
    }
  }
  const context = {
    window: { isSecureContext: true, addEventListener() {} },
    navigator, RTCPeerConnection: PC, RTCSessionDescription: class { constructor(d) { return d; } },
    caT: (text) => text,
  };
  const rtc = vm.runInNewContext(code + "\nnew WebRTCManager()", context);
  camera.kind = "video";
  const mic = { ...track(), kind: "audio" };
  rtc._localStream = { getTracks: () => [mic, camera], getVideoTracks: () => [camera] };
  function add(id, local = false) {
    const pc = rtc._createPeer(id, "", local);
    const peer = rtc._peers.get(id);
    peer.offerer = true;
    peer.supportsScreenAudio = true;
    for (const t of pc.transceivers) t.currentDirection = t.direction;
    rtc.onRenegotiate = (peerId, offer) => {
      rtc.applyRenegotiation(peerId, { ...offer, type: "answer" });
    };
    return peer;
  }
  return { rtc, calls, video, sound, camera, add, context };
}

test("server grants restrict direct calls, rooms, friends and conference guests", () => {
  for (const [id, local] of [
    ["p2p_default", true], ["p2p_default", false], ["station", true],
    ["remote_f_demo", false], ["guest_demo", false], ["remote_f_demo~station", false],
  ]) {
    const { rtc, add } = setup();
    add(id, local);
    assert.equal(rtc.canShareScreen(), true);
    for (const allowed of [true, false]) {
      rtc.screenSettings = { local: allowed, external: false };
      assert.equal(rtc.canShareScreen(), allowed && local);
      rtc.screenSettings = { local: false, external: allowed };
      assert.equal(rtc.canShareScreen(), allowed && !local);
    }
  }
  const mobile = setup("Android Chrome/130");
  mobile.add("station");
  assert.equal(mobile.rtc.canShareScreen(), false);
});

test("screen sharing distinguishes policy, device and receiver limitations", () => {
  const { rtc, add, context } = setup();
  assert.equal(rtc.screenShareBlockReason(), "receiver");
  const peer = add("station", true);
  assert.equal(rtc.screenShareBlockReason(), null);
  peer.videoSender = null;
  assert.equal(rtc.screenShareBlockReason(), "receiver");
  add("guest_demo");
  assert.equal(rtc.screenShareBlockReason(), null);
  rtc.screenSettings.external = false;
  assert.equal(rtc.screenShareBlockReason(), "receiver");
  rtc.screenSettings = { local: false, external: false, enabled: false };
  assert.equal(rtc.screenShareBlockReason(), "off");
  rtc.screenSettings.enabled = true;
  assert.equal(rtc.screenShareBlockReason(), "permission");
  rtc.screenSettings.external = true;
  context.window.isSecureContext = false;
  assert.equal(rtc.screenShareBlockReason(), "insecure");
  context.window.isSecureContext = true;
  context.navigator.mediaDevices = undefined;
  assert.equal(rtc.screenShareBlockReason(), "device");
});

test("sharp defaults, no audio, and per-peer grants in mixed conferences", async () => {
  const { rtc, add, video, camera, calls } = setup();
  const local = add("station"), guest = add("remote_f_demo~other");
  rtc.authorizeScreenShare = async () => ({ local: true, external: false });
  await rtc.toggleScreenShare();
  assert.deepEqual(structuredClone(calls[0]), {
    video: { width: { max: 1920 }, height: { max: 1080 }, frameRate: { max: 15 } },
    audio: false,
  });
  assert.equal(local.videoSender.track, video);
  assert.equal(guest.videoSender.track, camera);
  assert.equal(local.screenAudio, undefined);
  await rtc.stopScreenShare();
  assert.equal(local.videoSender.track, camera);
});

test("smooth mode uses a separate sender and releases it on stop", async () => {
  const { rtc, add, sound, calls } = setup();
  const peer = add("station");
  rtc.screenSettings = { local: true, audio: true, quality: "smooth" };
  rtc.screenAudio = true;
  await rtc.toggleScreenShare();
  assert.deepEqual(structuredClone(calls[0].video), {
    width: { max: 1280 }, height: { max: 720 }, frameRate: { max: 30 },
  });
  assert.equal(calls[0].audio, true);
  assert.equal(calls[0].selfBrowserSurface, "exclude");
  assert.equal(calls[0].systemAudio, "exclude");
  await peer.videoUpdate;
  assert.equal(peer.screenAudio.sender.track, sound);
  await rtc.stopScreenShare();
  assert.equal(peer.screenAudio.sender.track, null);
  assert.equal(sound.readyState, "ended");
});

test("audio requires desktop Chromium, the HA option and the in-call switch", async () => {
  for (const [ua, option, enabled] of [
    ["Firefox/130", true, true], ["Chrome/130", false, true], ["Chrome/130", true, false],
  ]) {
    const { rtc, add, calls, sound } = setup(ua);
    const peer = add("station");
    rtc.screenSettings.audio = option;
    rtc.screenAudio = enabled;
    await rtc.toggleScreenShare();
    assert.equal(calls[0].audio, false);
    assert.equal(peer.screenAudio, undefined);
    assert.equal(sound.readyState, "ended");
  }
});

test("HA denial after picking a display stops capture without replacing the camera", async () => {
  const { rtc, add, camera, video, sound } = setup();
  const peer = add("station");
  rtc.authorizeScreenShare = async () => { throw new Error("denied"); };
  await assert.rejects(rtc.toggleScreenShare(), /denied/);
  assert.equal(peer.videoSender.track, camera);
  assert.equal(video.readyState, "ended");
  assert.equal(sound.readyState, "ended");
});

test("an older peer without a negotiated audio sender receives video only", async () => {
  const { rtc, add, calls, video } = setup();
  const peer = add("station");
  peer.supportsScreenAudio = false;
  rtc.screenSettings.audio = rtc.screenAudio = true;
  await rtc.toggleScreenShare();
  assert.equal(calls[0].audio, false);
  assert.equal(peer.videoSender.track, video);
});

test("ending tab audio detaches just its sender while sharing continues", async () => {
  const { rtc, add, sound, video } = setup();
  const peer = add("station");
  rtc.screenSettings.audio = rtc.screenAudio = true;
  await rtc.toggleScreenShare();
  await peer.videoUpdate;
  sound.onended();
  await peer.videoUpdate;
  assert.equal(peer.screenAudio.sender.track, null);
  assert.equal(peer.videoSender.track, video);
  await rtc.stopScreenShare();
});

test("display playback follows the remote element's volume, mute and pause", () => {
  const { context } = setup();
  context.Audio = class {
    paused = true;
    async play() { this.paused = false; }
    pause() { this.paused = true; }
  };
  context.caDevicePref = () => "";
  const listeners = {};
  const media = {
    srcObject: {}, muted: false, volume: 0.4, paused: false,
    addEventListener(name, callback) { listeners[name] = callback; },
  };
  context.media = media;
  vm.runInContext("caDisplaySounds.set(media.srcObject, {}); caSyncDisplaySound(media);", context);
  const audio = media._caDisplaySound;
  assert.equal(audio.volume, 0.4);
  assert.equal(audio.paused, false);
  media.muted = true;
  listeners.volumechange();
  assert.equal(audio.muted, true);
  listeners.pause();
  assert.equal(audio.paused, true);
  listeners.emptied();
  assert.equal(audio.srcObject, null);
});

test("the audio switch is disabled with an explanation outside Chromium", () => {
  const { rtc, add, context } = setup("Firefox/130");
  add("station");
  rtc.screenSettings.audio = true;
  const control = {
    classList: { toggle() {} }, setAttribute() {}, querySelector() { return this; },
  };
  const audio = { ...control, id: "btnScreenShareAudio", style: {} };
  context.button = { ...control, id: "btnScreenShare", nextElementSibling: audio };
  context.rtc = rtc;
  vm.runInContext("caSyncScreenShareButton(button, rtc)", context);
  assert.equal(audio.hidden, false);
  assert.equal(audio.disabled, true);
  assert.match(audio.title, /Chromium/);
});

function audioLines(desc) {
  return (desc.sdp.match(/^m=audio /gm) || []).length;
}

async function connect(settings = {}, local = false) {
  const sides = [setup(), setup()];
  const id = "p2p_default";
  const offers = [];
  const pending = [];
  for (const { rtc } of sides) {
    Object.assign(rtc.screenSettings, settings);
    rtc.screenAudio = Boolean(settings.audio);
  }
  const [a, b] = sides.map((side) => side.rtc);
  const offer = await a.createOffer(id, local);
  const answer = await b.handleOfferAndCreateAnswer(offer, local);
  await a.handleAnswer(answer);
  assert.equal(audioLines(offer), 1);
  assert.equal(audioLines(answer), 1);
  const caller = a._peers.get(id), callee = b._peers.get(id);
  const channel = caller.pc.createDataChannel();
  b._bindScreenShareChannel(callee, channel);
  caller.screenChannel.send = (data) => channel.onmessage({ data });
  channel.send = (data) => caller.screenChannel.onmessage({ data });
  caller.screenChannel.onopen();
  channel.onopen();
  a.onRenegotiate = (target, desc) => {
    assert.equal(target, id);
    offers.push(desc);
    pending.push(b.applyRenegotiation(id, desc).then((reply) => a.applyRenegotiation(id, reply)));
  };
  return { sides, caller, callee, offers, pending };
}

test("initial SDP and sharing without sound keep one audio line on both sides", async () => {
  for (const local of [false, true]) {
    for (const settings of [{}, { local: false }, { audio: true }]) {
      const { sides, offers, caller, callee } = await connect(settings, local);
      for (const { rtc } of sides) {
        rtc.screenAudio = false;
        await rtc.toggleScreenShare();
        await rtc.stopScreenShare();
      }
      assert.equal(offers.length, 0);
      for (const peer of [caller, callee]) {
        assert.equal(audioLines(peer.pc.localDescription), 1);
        assert.equal(peer.screenAudio, undefined);
      }
    }
  }
});

test("sharing tab audio from either side adds one line, keeps the microphone first and reuses the sender", async () => {
  for (const index of [0, 1]) {
    const { sides, offers, pending, caller, callee } = await connect({ audio: true });
    const { rtc, sound } = sides[index];
    const sender = [caller, callee][index];
    const mic = sender.pc.transceivers[0].sender.track;
    await rtc.toggleScreenShare();
    await new Promise((resolve) => setImmediate(resolve));
    await Promise.all(pending);
    await sender.videoUpdate;
    assert.equal(offers.length, 1);
    assert.equal(audioLines(offers[0]), 2);
    assert.equal(audioLines(callee.pc.localDescription), 2);
    assert.equal(sender.screenAudio.sender.track, sound);
    await rtc.stopScreenShare();
    assert.equal(sender.screenAudio.sender.track, null);
    assert.equal(sender.pc.transceivers[0].sender.track, mic);
    assert.equal(mic.readyState, "live");
    assert.equal(audioLines(sender.pc.localDescription), 2);
  }
});

test("a picker without a live audio track never triggers renegotiation", async () => {
  const { sides, offers } = await connect({ audio: true });
  const { rtc, sound } = sides[0];
  sound.stop();
  await rtc.toggleScreenShare();
  assert.equal(offers.length, 0);
});

test("simultaneous sharing and a later restart use the same second audio line", async () => {
  const { sides, offers, pending, caller, callee } = await connect({ audio: true });
  await Promise.all(sides.map(({ rtc }) => rtc.toggleScreenShare()));
  await new Promise((resolve) => setImmediate(resolve));
  await Promise.all(pending);
  await Promise.all([caller.videoUpdate, callee.videoUpdate]);
  assert.equal(offers.length, 1);
  assert.equal(caller.screenAudio.sender.track, sides[0].sound);
  assert.equal(callee.screenAudio.sender.track, sides[1].sound);
  await Promise.all(sides.map(({ rtc }) => rtc.stopScreenShare()));
  const first = caller.screenAudio;
  const fresh = setup();
  sides[0].context.navigator.mediaDevices = fresh.context.navigator.mediaDevices;
  await sides[0].rtc.toggleScreenShare();
  assert.equal(offers.length, 1);
  assert.equal(caller.screenAudio, first);
  assert.equal(first.sender.track, fresh.sound);
  assert.equal(audioLines(caller.pc.localDescription), 2);
});

test("revoking room sharing stops capture even with the picker open and blocks retries", async () => {
  const start = source.indexOf("  _applyScreenSettings(settings) {");
  const end = source.indexOf("\n  }", source.indexOf("  _onSignalingEvent(event) {", start));
  const Card = vm.runInNewContext(`(class { ${source.slice(start, end)} } })`);
  for (const pending of [true, false]) {
    const { rtc, add, video, camera, calls } = setup();
    const peer = add("p2p_default", false);
    const card = new Card();
    card._call = { is_room: true };
    card._webrtc = rtc;
    card._screenSettings = rtc.screenSettings;
    const capture = rtc.toggleScreenShare();
    if (!pending) {
      await capture;
      assert.equal(peer.videoSender.track, video);
    }
    card._onSignalingEvent({
      event_type: "screen_share_updated",
      screen_share: { ...rtc.screenSettings, external: false },
    });
    await capture;
    await peer.videoUpdate;
    assert.equal(video.readyState, "ended");
    assert.equal(peer.videoSender.track, camera);
    assert.equal(card._screenSettings.external, false);
    assert.equal(rtc.canShareScreen(), false);
    await rtc.toggleScreenShare();
    assert.equal(calls.length, 1);
  }
});
