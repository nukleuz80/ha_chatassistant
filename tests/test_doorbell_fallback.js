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
);
const start = source.indexOf("  async _mountDoorbellPlayer(");
const end = source.indexOf("  _setDoorbellStatus(text) {", start);
assert.ok(start >= 0 && end > start);
const consts = source.match(/const CA_DOORBELL_[A-Z_]+ = \d+;/g).join("\n");

function makeEngine() {
  const clock = { now: 0 };
  const context = {
    clock,
    caT: (text) => text,
    performance: {},
    setInterval: () => 1,
    clearInterval: () => {},
  };
  vm.createContext(context);
  vm.runInContext(
    `${consts}\nDate.now = () => clock.now;\nthis.Engine = class {\n${source.slice(start, end)}\n_setDoorbellStatus(t) { this.status = t; }\n};`,
    context,
  );
  const children = [];
  const media = { dataset: {} };
  const host = {
    replaceChildren() { children.length = 0; },
    appendChild(el) { children.push(el); },
  };
  const engine = new context.Engine();
  engine.shadowRoot = {
    querySelector: (sel) => (sel === ".doorbell-player" ? host : sel === ".doorbell-media" ? media : null),
  };
  engine._doorbell = { stream: "eufy_door", camera_entity: "camera.door", event_id: "e1" };
  engine._doorbellLastFrame = 0;
  engine._doorbellCameraFallback = false;
  context.document = {
    createElement: () => {
      const el = {
        dataset: {},
        video: { currentTime: 0, readyState: 0 },
        removed: false,
        setConfig(cfg) { this.config = cfg; },
        addEventListener() {},
        querySelector() { return this.video; },
        remove() { this.removed = true; },
      };
      return el;
    },
  };
  return { engine, clock, children, media };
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
  const { engine, clock, children, media } = makeEngine();
  await engine._mountDoorbellPlayer(false);
  clock.now = 16000;
  engine._watchDoorbellPlayer();
  clock.now = 30000;
  engine._watchDoorbellPlayer();
  assert.match(engine.status, /Standbild bleibt aktiv/);

  children[0].video.currentTime = 1;
  children[0].video.readyState = 4;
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
