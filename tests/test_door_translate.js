"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const cards = path.join(__dirname, "../custom_components/chatassistant/cards");
const load = () => import(path.join(cards, "door-translate.mjs"));
const source = fs.readFileSync(path.join(cards, "chatassistant-card.js"), "utf8").replace(/\r\n/g, "\n");

test("both languages have the same texts", async () => {
  const { TEXTS } = await load();
  assert.deepEqual(Object.keys(TEXTS.de).sort(), Object.keys(TEXTS.en).sort());
  for (const texts of Object.values(TEXTS)) assert.ok(Object.values(texts).every((text) => text.trim()));
});

test("recent languages come first and names follow the card language", async () => {
  const { sortLanguages, languageName } = await load();
  const list = ["en", "pl", "tr", "ro"].map((code) => ({ code }));
  assert.deepEqual(sortLanguages(list, ["ro", "fr", "pl"]).map((item) => item.code), ["ro", "pl", "en", "tr"]);
  assert.deepEqual(list.map((item) => item.code), ["en", "pl", "tr", "ro"]);
  assert.equal(languageName("pl", "de"), "Polnisch");
  assert.equal(languageName("pl", "en"), "Polish");
  assert.equal(languageName("?", "de"), "?");
});

function dock(globals = {}) {
  const context = {
    console, URL, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
    HTMLElement: class {}, customElements: { define() {}, get() {} }, localStorage: { getItem: () => null },
    navigator: { language: "de" }, document: { addEventListener() {} }, location: { search: "", href: "http://x/" },
    ...globals,
  };
  context.window = context;
  context.addEventListener = () => {};
  vm.runInNewContext(source + "\nthis.Dock = ChatAssistantDock; this.actions = caCameraActionsHtml;", context);
  return context;
}

test("the pop-up timer waits for a translated conversation", () => {
  const timers = [];
  const { Dock } = dock({ setTimeout: (run, ms) => timers.push({ run, ms }) });
  timers.length = 0;
  let closed = 0;
  const host = { _ringAudio: { translating: true }, closeDoorbell: () => { closed += 1; }, _closeDoorbellIn: Dock.prototype._closeDoorbellIn };
  host._closeDoorbellIn(1000);
  timers[0].run();
  assert.equal(closed, 0);
  assert.equal(timers[1].ms, 45000);
  host._ringAudio.translating = false;
  timers[1].run();
  assert.equal(closed, 1);
});

test("ringing again at the same door keeps the conversation, another door still shows up", () => {
  const { Dock } = dock();
  const shown = [];
  const host = {
    _ringAudio: { translating: true }, _doorbell: { event_id: "a", profile_id: "front" },
    _activateDoorbell: (id) => shown.push(id), _renderDoorbellTabs() {},
  };
  Dock.prototype.showDoorbell.call(host, { event_id: "b", profile_id: "front" });
  assert.deepEqual(shown, []);
  host._ringAudio.translating = false;
  Dock.prototype.showDoorbell.call(host, { event_id: "c", profile_id: "front" });
  assert.deepEqual(shown, ["front"]);
});

test("only a doorbell has a place for the translator, and only if the server offers it", () => {
  const { Dock, actions } = dock();
  assert.match(actions({ doorbell: true }), /id="cameraTranslate"/);
  assert.doesNotMatch(actions({ doorbell: false }), /cameraTranslate/);
  const view = { camera: { id: "front" } };
  Dock.prototype._bindTranslate.call({}, view, {});
  assert.equal(view.closeTranslate, undefined);
});
