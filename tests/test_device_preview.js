"use strict";

// iOS keeps an AudioContext suspended unless it is created inside the tap;
// the level meter in "Mikrofon & Ton" stayed flat on iPhone (v2.75.8).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
).replace(/\r\n/g, "\n");
const start = source.indexOf("  async _startDevicePreview() {");
const end = source.indexOf("\n  }\n", start) + 4;

test("audio context is created and resumed before getUserMedia resolves", async () => {
  const log = [];
  const node = () => ({ connect: (next) => next || node(), gain: { value: 1 }, fftSize: 0, getByteTimeDomainData() {} });
  class FakeCtx {
    constructor() { this.state = "suspended"; log.push("ctx"); }
    resume() { log.push("resume"); this.state = "running"; return Promise.resolve(); }
    close() { return Promise.resolve(); }
    createAnalyser() { return node(); }
    createGain() { return node(); }
    createMediaStreamSource() { log.push("source"); return node(); }
    get destination() { return node(); }
  }
  const stream = { getTracks: () => [], getVideoTracks: () => [] };
  const context = {
    window: { AudioContext: FakeCtx },
    navigator: { mediaDevices: { getUserMedia: () => { log.push("gum"); return Promise.resolve(stream); } } },
    caT: (t) => t,
    setInterval: () => 1,
    Uint8Array,
  };
  vm.createContext(context);
  vm.runInContext(`class C {\n${source.slice(start, end)}\n}\nthis.C = C;`, context);
  const card = new context.C();
  card._isAudioModalOpen = true;
  card._stopDevicePreview = () => {};
  card._fillDeviceSelects = () => {};
  card.shadowRoot = { getElementById: () => null };
  await card._startDevicePreview();
  assert.equal(log.slice(0, 3).join(","), "ctx,resume,gum");
  assert.ok(log.includes("source"));
  assert.equal(card._devPreview.ctx.state, "running");
});
