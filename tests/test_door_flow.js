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
const render = vm.runInNewContext(
  source.slice(source.indexOf("function caDoorStatus("), source.indexOf("function caVisitNames(")) +
    "\ncaDoorStatus",
  { caEscape: value => value.replaceAll("<", "&lt;"), caT: text => text },
);
const link = /href="\/config\/integrations\/integration\/chatassistant"/;
const ready = { name: "<Demo>", mode: "autonomous", missing: "" };

test("door status links to options only for incomplete setups", () => {
  assert.match(render([]), /Keine aktive Klingel/);
  assert.match(render([]), link);
  for (const [missing, hint] of Object.entries({
    disabled: /Aktiviere/, pipeline: /Assist-Pipeline/, agent: /Ollama/,
    speech: /Spracherkennung/, voice: /Sprachausgabe/, local: /Wyoming/, connection: /Eufy/,
  })) {
    const html = render([ready, { name: "Test", mode: "assisted", missing }]);
    assert.match(html, hint);
    assert.match(html, link);
    assert.equal(html.match(/<a /g).length, 1);
    assert.doesNotMatch(html, /<Demo>|<input|<form|<button/);
  }
  assert.match(render(null), /nicht verfügbar/);
});

test("configured doorbells show their modes without editors or warnings", () => {
  const html = render([ready, { ...ready, mode: "assisted" }, { ...ready, mode: "off" }]);
  assert.match(html, /Autonom/);
  assert.match(html, /Klassische KI/);
  assert.match(html, /Aus/);
  assert.match(html, /&lt;Demo/);
  assert.doesNotMatch(html, link);
  assert.doesNotMatch(source, /doorForm|caFlowEditor|caVisitEditor|chatassistant\/door_settings/);
  assert.match(source, /type: 'chatassistant\/door_flow', action: 'status'/);
});
