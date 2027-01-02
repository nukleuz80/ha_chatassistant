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

function setup({ hidden = false, initialChoice } = {}) {
  const storage = new Map();
  if (initialChoice !== undefined) storage.set("chatassistant_camera_view_duration", initialChoice);

  let nextId = 1;
  const timers = new Map();
  const doc = { hidden };
  const makeEl = () => ({
    hidden: false,
    disabled: false,
    textContent: "",
    dataset: {},
    setAttribute() {},
    querySelector: makeEl,
    querySelectorAll: () => [],
  });

  const context = {
    CA_CAMERA_SAVER_KEY: "chatassistant_camera_saver",
    safeGetStorage: (key, fallback = "") => (storage.has(key) ? storage.get(key) : fallback),
    safeSetStorage: (key, value) => storage.set(key, String(value)),
    caT: (text) => text,
    caEscape: (text) => String(text),
    document: doc,
    console: { debug() {} },
    setTimeout: (fn, ms) => {
      const id = nextId++;
      timers.set(id, { fn, ms });
      return id;
    },
    clearTimeout: (id) => {
      timers.delete(id);
    },
    CaCameraPlayer: class {
      constructor() {
        this.started = false;
        this.stopped = false;
      }
      bindSound() {}
      start() { this.started = true; }
      stop() { this.stopped = true; }
    },
  };

  const code = `
    ${section("const CA_CAMERA_VIEW_MS =", "\n// Short ring windows")}
    class Card {
      ${section("  _startCameraView(view) {", "  _disposeCameraView() {")}
      ${section("  _systemCheckRows() {", "\n  // Settings in sub-tabs")}
    }
    ({ CA_CAMERA_VIEW_KEY, CA_CAMERA_VIEW_DURATIONS, caCameraViewChoice, caCameraViewMs, Card })
  `;
  const { CA_CAMERA_VIEW_KEY, caCameraViewChoice, caCameraViewMs, Card } = vm.runInNewContext(code, context);

  const card = new Card();
  const view = {
    camera: { id: "cam1", kind: "camera", listen: false },
    root: makeEl(),
    live: null,
    translating: false,
    talking: false,
  };
  card._cameraView = view;
  card._cameraPaused = false;
  card._cameraCommand = async () => {};

  return { card, view, doc, storage, timers, CA_CAMERA_VIEW_KEY, caCameraViewChoice, caCameraViewMs };
}

test("default and unknown stored values fall back to 2 minutes (120000 ms)", () => {
  const def = setup();
  assert.equal(def.caCameraViewChoice(), "2m");
  assert.equal(def.caCameraViewMs(), 120000);
  def.card._startCameraView(def.view);
  assert.equal(def.timers.size, 1);
  const [timer] = [...def.timers.values()];
  assert.equal(timer.ms, 120000);
  timer.fn();
  assert.equal(def.card._cameraPaused, true);

  for (const bad of ["", "99m", "forever", "null"]) {
    const unk = setup({ initialChoice: bad });
    assert.equal(unk.caCameraViewChoice(), "2m");
    assert.equal(unk.caCameraViewMs(), 120000);
  }
});

test("each choice (2m, 10m, open) configures timer accordingly", () => {
  const ten = setup({ initialChoice: "10m" });
  assert.equal(ten.caCameraViewChoice(), "10m");
  assert.equal(ten.caCameraViewMs(), 600000);
  ten.card._startCameraView(ten.view);
  assert.equal(ten.timers.size, 1);
  assert.equal([...ten.timers.values()][0].ms, 600000);

  const open = setup({ initialChoice: "open" });
  assert.equal(open.caCameraViewChoice(), "open");
  assert.equal(open.caCameraViewMs(), 0);
  open.card._startCameraView(open.view);
  assert.equal(open.timers.size, 0, "no timer scheduled when set to open");
  assert.equal(open.card._cameraPaused, false);
});

test("changing choice while view is running updates timer immediately without reload", () => {
  const { card, storage, timers, CA_CAMERA_VIEW_KEY } = setup({ initialChoice: "2m" });
  card._startCameraView(card._cameraView);
  assert.equal([...timers.values()][0].ms, 120000);

  // Switch 2m -> 10m
  storage.set(CA_CAMERA_VIEW_KEY, "10m");
  card._scheduleCameraViewPause();
  assert.equal(timers.size, 1);
  assert.equal([...timers.values()][0].ms, 600000);

  // Switch 10m -> open (cancels timer)
  storage.set(CA_CAMERA_VIEW_KEY, "open");
  card._scheduleCameraViewPause();
  assert.equal(timers.size, 0);

  // Switch open -> 2m (re-arms timer on running view)
  storage.set(CA_CAMERA_VIEW_KEY, "2m");
  card._scheduleCameraViewPause();
  assert.equal(timers.size, 1);
  assert.equal([...timers.values()][0].ms, 120000);
});

test("hidden page does not start live view", () => {
  const { card, view, timers } = setup({ hidden: true, initialChoice: "10m" });
  card._startCameraView(view);
  assert.equal(view.player, undefined);
  assert.equal(timers.size, 0);
});

test("talking (view.live) postpones pause until talk ends", () => {
  const { card, view, timers } = setup({ initialChoice: "2m" });
  card._startCameraView(view);
  view.live = { dispose() {} };

  const first = [...timers.values()][0];
  timers.clear();
  first.fn();
  assert.equal(card._cameraPaused, false, "must not pause while user holds talk button");
  assert.equal(timers.size, 1, "postponed timer scheduled");
  assert.equal([...timers.values()][0].ms, 120000);

  // User finishes talking -> next timer fires and pauses
  view.live = null;
  const second = [...timers.values()][0];
  timers.clear();
  second.fn();
  assert.equal(card._cameraPaused, true);
});

test("settings UI row renders 3 choices with mobile-safe 44px styles and translations", () => {
  const { card } = setup({ initialChoice: "10m" });
  const html = card._systemCheckRows();
  assert.match(html, /role="radiogroup" aria-labelledby="cameraViewLabel"/);
  assert.match(html, /data-camera-view="2m"/);
  assert.match(html, /data-camera-view="10m"[^>]*aria-checked="true"/);
  assert.match(html, /data-camera-view="open"/);
  assert.match(source, /\.ca-set-choices \.chip-btn \{[^}]*min-height:\s*44px/);
  assert.match(source, /'Livebild läuft':\s*'Live view runs for'/);
  assert.match(source, /'Solange die Ansicht offen ist':\s*'While the view is open'/);
});

test("a forgotten microphone at a doorbell closes after five minutes", () => {
  const timers = new Map();
  let nextId = 1;
  let live;
  const Dock = vm.runInNewContext(`
    ${section("const CA_CAMERA_TALK_MS =", "\nconst CA_CAMERA_VIEW_KEY")}
    (class {
      ${section("  _bindTalkback(view, talk, quick) {", "  /** Offer to interpret at the door.")}
    })
  `, {
    caT: (text) => text,
    setTimeout: (fn, ms) => { timers.set(nextId, { fn, ms }); return nextId++; },
    clearTimeout: (id) => timers.delete(id),
  });
  const dock = new Dock();
  dock._watchVisit = (_visit, started) => {
    live = started;
    live.dispose = () => live.onEnd();
  };
  const label = { textContent: "" };
  const talk = { querySelector: () => label, setAttribute() {} };
  const view = { camera: { id: "door" }, live: null, player: { _syncSound() {} } };
  dock._bindTalkback(view, talk, null);

  talk.onclick();
  live.onAir();
  assert.equal(timers.size, 1);
  const [limit] = [...timers.values()];
  assert.equal(limit.ms, 300000);
  limit.fn();
  assert.equal(view.live, null, "the microphone is closed");
  assert.equal(view.player.speaking, false);

  talk.onclick();
  live.onAir();
  talk.onclick();
  assert.equal(view.live, null);
  assert.equal(timers.size, 0, "stopping by hand clears the limit");
});

test("history retries initial and pending requests and stops on completion", async () => {
  const timers = new Set();
  const table = { querySelectorAll: () => [] };
  const view = { root: { querySelector: s => s === ".ca-camera-events" ? table : {} } };
  const card = vm.runInNewContext(`({${section("  async _loadCameraHistory(view)", "  async _ringCamera(view, button)")}})`, {
    caFmt: () => ({ format: () => "" }),
    caEscape: x => x,
    caT: x => x,
    CA_SNAPSHOT_PREFIX: "/api/",
    setTimeout: fn => { timers.add(fn); return fn; },
    clearTimeout: fn => timers.delete(fn),
  });
  card._cameraView = view;
  let calls = 0;
  card._cameraCommand = async () => {
    if (++calls === 1 || calls === 3) throw Error();
    return { events: [
      { action: "ring", timestamp: 1, snapshot_reason: calls === 2 ? "pending" : "timeout" },
      { action: "ring", timestamp: 2, snapshot_reason: "save_failed" },
    ] };
  };
  await card._loadCameraHistory(view);
  for (let i = 0; i < 3; i++) {
    assert.equal(timers.size, 1);
    const [retry] = timers;
    timers.delete(retry);
    await retry();
  }
  assert.equal(timers.size, 0);
  assert.match(table.innerHTML, /Kein neues Bild rechtzeitig/);
  assert.match(table.innerHTML, /Bild konnte nicht gespeichert werden/);

  // An older request must not restore a pending row after a newer response.
  let finish;
  card._cameraCommand = () => new Promise(resolve => { finish = resolve; });
  const slow = card._loadCameraHistory(view);
  card._cameraCommand = async () => ({ events: [] });
  await card._loadCameraHistory(view);
  finish({ events: [{ action: "ring", timestamp: 1, snapshot_reason: "pending" }] });
  await slow;
  assert.equal(table.innerHTML, "");
  assert.equal(timers.size, 0);
});

for (const initial of ["pending", "offline"]) {
  test(`ring history keeps late delivery refresh after ${initial}`, async () => {
    let now = 0;
    const timers = new Map();
    const calls = [];
    const table = { querySelectorAll: () => [] };
    const view = {
      camera: { kind: "doorbell", id: "door" },
      root: { isConnected: true, querySelector: s => s === ".ca-camera-events" ? table : {} },
    };
    const card = vm.runInNewContext(`({
      ${section("  _disposeCameraView() {", "  _showCameraRing(event) {")},
      ${section("  _showCameraRing(event) {", "  async _loadCameraHistory(view)")},
      ${section("  async _loadCameraHistory(view)", "  async _ringCamera(view, button)")}
    })`, {
      document: { hidden: false },
      caFmt: () => ({ format: () => "" }),
      caEscape: x => x,
      caT: x => x,
      CA_SNAPSHOT_PREFIX: "/api/",
      setTimeout: (fn, delay) => { timers.set(fn, now + delay); return fn; },
      clearTimeout: fn => timers.delete(fn),
    });
    card._cameraView = view;
    card._refreshTabBar = card._pauseCameraView = () => {};
    card._cameraCommand = async () => {
      calls.push(now);
      if (initial === "offline" && now < 10000) throw Error();
      const ring = { action: "ring", ring_id: "r", timestamp: 1 };
      if (initial === "pending") {
        if (now < 10000) ring.snapshot_reason = "pending";
        else ring.snapshot = "/api/picture";
      }
      const events = [ring];
      if (now >= 18000) events.push({ action: "messenger", ring_id: "r", results: ["sent"] });
      return { events };
    };
    card._showCameraRing({ profile_id: "door", event_id: "1" });
    async function tick() {
      const [fn, time] = [...timers].sort((a, b) => a[1] - b[1])[0];
      timers.delete(fn);
      now = time;
      await fn();
      await new Promise(resolve => setImmediate(resolve));
    }
    for (let i = 0; i < 3; i++) await tick();
    assert.deepEqual(calls, [6000, 16000, 22000]);
    assert.match(table.innerHTML, /Übergeben/);
    now = 0;
    card._showCameraRing({ profile_id: "door", event_id: "2" });
    await tick();
    card._disposeCameraView();
    assert.equal(timers.size, 0);
  });
}
