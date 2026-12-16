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
    getTransceivers() { return this.transceivers; }
    addTrack(track) { return { track, async replaceTrack(next) { this.track = next; } }; }
  }
  const context = {
    window: { isSecureContext: true, addEventListener() {} },
    navigator, RTCPeerConnection: PC, caT: (text) => text,
  };
  const rtc = vm.runInNewContext(code + "\nnew WebRTCManager()", context);
  rtc._localStream = { getTracks: () => [], getVideoTracks: () => [camera] };
  function add(id, local = false) {
    const pc = rtc._createPeer(id, "", local);
    const peer = rtc._peers.get(id);
    peer.videoSender = pc.addTrack(camera);
    peer.screenAudio = { currentDirection: "sendrecv", sender: pc.addTrack(null) };
    pc.transceivers = [{ sender: peer.videoSender, currentDirection: "sendrecv" }, peer.screenAudio];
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
  assert.equal(local.screenAudio.sender.track, null);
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
    assert.equal(peer.screenAudio.sender.track, null);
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
  delete peer.screenAudio;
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
