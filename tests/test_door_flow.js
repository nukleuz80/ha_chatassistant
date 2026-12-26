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
const voice = /href="\/config\/voice-assistants\/assistants"/;
const ready = { name: "<Demo>", mode: "autonomous", missing: "", missing_all: [] };

test("door status names everything missing and where to add it", () => {
  assert.match(render([]), /Keine aktive Klingel/);
  assert.match(render([]), link);
  for (const [missing, hint, place, href] of [
    ["disabled", /Schalte die klassische KI ein/, /🤖 Klassische KI/, link],
    ["pipeline", /Assist-Pipeline/, /🤖 Klassische KI/, link],
    ["own_pipeline", /Assist-Pipeline/, /🔔 Klingeln/, link],
    ["connection", /Eufy-WS-URL/, /🔔 Klingeln/, link],
    ["serial", /Seriennummer/, /🔔 Klingeln/, link],
    ["storage", /Prüfe das Protokoll/, /🤖 Klassische KI/, link],
    ["no_pipeline", /Lege zuerst eine Assist-Pipeline/, /Sprachassistenten/, voice],
    ["voice", /Sprachausgabe/, /Sprachassistenten/, voice],
    ["speech", /Spracherkennung/, /Sprachassistenten/, voice],
    ["agent", /Ollama/, /Sprachassistenten/, voice],
    ["local", /Wyoming/, /Sprachassistenten/, voice],
    ["later", /nicht verfügbar/, /🔔 Klingeln/, link],
  ]) {
    const html = render([ready, { name: "Test", mode: "assisted", missing: "later", missing_all: [missing] }]);
    assert.match(html, hint);
    assert.match(html, place);
    assert.match(html, href);
    assert.equal(html.match(/<a /g).length, 1);
    assert.doesNotMatch(html, /<Demo>|<input|<form|<button/);
  }
  const both = render([{ ...ready, missing: "speech", missing_all: ["serial", "speech"] }]);
  assert.match(both, /Seriennummer[^]*Spracherkennung/);
  assert.equal(both.match(/<a /g).length, 2);
  assert.match(render(null), /nicht verfügbar/);
});

test("door status of an older Home Assistant part names the first missing item", () => {
  const old = (mode, missing) => render([{ name: "Test", mode, missing }]);
  assert.match(old("assisted", "agent"), /Ollama/);
  assert.match(old("assisted", "pipeline"), /Assist-Pipeline[^]*🤖 Klassische KI/);
  assert.match(old("autonomous", "pipeline"), /Assist-Pipeline[^]*🔔 Klingeln/);
  assert.match(old("autonomous", "connection"), link);
  assert.match(old("autonomous", "connection"), /Adresse des Eufy-Servers und die Seriennummer/);
  for (const mode of ["autonomous", "assisted", "off"]) assert.doesNotMatch(old(mode, ""), /<a /);
});

test("the two kinds of door assistant are listed apart, without editors or warnings", () => {
  const html = render([{ ...ready, name: "C", mode: "off" }, { ...ready, name: "B", mode: "assisted" }, ready]);
  assert.match(html, /Autonom \(Klingel\)[^]*&lt;Demo[^]*Klassische KI \(Station\)[^]*B[^]*Ohne Türassistent[^]*C/);
  assert.doesNotMatch(html, /<a /);
  assert.doesNotMatch(render([ready]), /Klassische KI|Ohne Türassistent/);
  assert.doesNotMatch(source, /doorForm|caFlowEditor|caVisitEditor|chatassistant\/door_settings/);
  assert.match(source, /type: 'chatassistant\/door_flow', action: 'status'/);
});
