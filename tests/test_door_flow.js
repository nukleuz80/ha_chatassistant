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

test("door status names the next missing item and where to add it", () => {
  assert.match(render([]), /Keine aktive Klingel/);
  assert.match(render([]), link);
  for (const [missing, hint, place, href] of [
    ["disabled", /Schalte die klassische KI ein/, /🤖 Klassische KI/, link],
    ["pipeline", /Sprachassistenten/, /🤖 Klassische KI/, link],
    ["own_pipeline", /Sprachassistenten/, /🔔 Klingeln/, link],
    ["connection", /Serveradresse/, /🔔 Klingeln/, link],
    ["serial", /Seriennummer/, /🔔 Klingeln/, link],
    ["storage", /Prüfe das Protokoll/, /🤖 Klassische KI/, link],
    ["no_pipeline", /Richte einen Sprachassistenten/, /Sprachassistenten/, voice],
    ["voice", /Sprachausgabe/, /Sprachassistenten/, voice],
    ["speech", /Spracherkennung/, /Sprachassistenten/, voice],
    ["agent", /lokalen Gesprächsassistenten/, /Sprachassistenten/, voice],
    ["local", /lokale Dienste/, /Sprachassistenten/, voice],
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
  assert.match(both, /Nicht bereit[^]*Seriennummer/);
  assert.doesNotMatch(both, /Spracherkennung/);
  assert.equal(both.match(/<a /g).length, 1);
  assert.match(render(null), /nicht verfügbar/);
});

test("door status of an older Home Assistant part names the first missing item", () => {
  const old = (mode, missing) => render([{ name: "Test", mode, missing }]);
  assert.match(old("assisted", "agent"), /lokalen Gesprächsassistenten/);
  assert.match(old("assisted", "pipeline"), /Sprachassistenten[^]*🤖 Klassische KI/);
  assert.match(old("autonomous", "pipeline"), /Sprachassistenten[^]*🔔 Klingeln/);
  assert.match(old("autonomous", "connection"), link);
  assert.match(old("autonomous", "connection"), /Serveradresse und Seriennummer/);
  for (const mode of ["autonomous", "assisted"]) assert.doesNotMatch(old(mode, ""), /<a /);
});

test("the two kinds of door assistant are listed apart, without editors or warnings", () => {
  const html = render([{ ...ready, name: "C", mode: "off" }, { ...ready, name: "B", mode: "assisted" }, ready]);
  assert.match(html, /Autonom \(Klingel\)[^]*&lt;Demo[^]*Klassische KI \(Station\)[^]*B[^]*Ohne Türassistent[^]*C/);
  assert.match(html, link);
  assert.match(html, /Bereit/);
  assert.doesNotMatch(render([ready]), /Klassische KI|Ohne Türassistent/);
  assert.doesNotMatch(source, /doorForm|caFlowEditor|caVisitEditor|chatassistant\/door_settings/);
  assert.match(source, /request\('status'\)/);
});

test("playback requires a unique enabled profile and camera access for this station", async () => {
  const settings = vm.runInNewContext(
    source.slice(source.indexOf("async function caDoorSettings("), source.indexOf("function caVisitStatus(")) +
      "\ncaDoorSettings",
  );
  const profile = { ...ready, id: "front", enabled: true };
  const authorized = { kind: "doorbell", id: "front" };
  const received = async (list, cameras, active) => {
    const hass = {
      async callWS(request) {
        if (request.type === "chatassistant/cameras") {
          assert.equal(request.station_id, "local");
          if (!cameras) throw Error("offline");
          return { cameras };
        }
        return request.action === "status" ? [ready] : list;
      },
    };
    return render(await settings(hass, "local", active));
  };
  for (const [list, cameras] of [
    [[profile, { ...profile, id: "another" }], [authorized]],
    [[{ ...profile, enabled: false }], [authorized]],
    [[profile], [{ ...authorized, kind: "camera" }]],
    [[profile], []],
    [[profile], null],
  ]) assert.doesNotMatch(await received(list, cameras), /data-door-test/);
  const busy = await received([profile], [authorized], "front");
  assert.match(busy, /Gespräch läuft/);
  assert.doesNotMatch(busy, /data-door-test|Bereit/);
  assert.match(await received([profile], [authorized]), /data-door-test="front"/);
});

test("profiles with the same name are matched by their ID", async () => {
  const settings = vm.runInNewContext(
    source.slice(source.indexOf("async function caDoorSettings("), source.indexOf("function caVisitStatus(")) +
      "\ncaDoorSettings",
  );
  const front = { ...ready, name: "Door", id: "front", enabled: true };
  const back = { ...front, id: "back" };
  const cameras = [{ kind: "doorbell", id: "front" }, { kind: "doorbell", id: "back" }];
  const hass = rows => ({
    async callWS(request) {
      if (request.type === "chatassistant/cameras") return { cameras };
      return request.action === "status" ? rows : [front, back];
    },
  });
  const rows = [{ ...ready, name: "Door", id: "back" }, { ...ready, name: "Door", id: "front" }];
  const profiles = await settings(hass(rows), "local", "front");
  assert.deepEqual(profiles.map(p => [p.testId, p.active]), [["back", false], ["front", true]]);
  // A disabled or unknown ID is never matched by its name instead.
  const others = await settings(hass([{ ...rows[0], id: "gone" }]), "local", "");
  assert.equal(others[0].testId, undefined);
  // An older backend without IDs still refuses to guess between duplicate names.
  const old = await settings(hass(rows.map(({ id, ...row }) => row)), "local", "front");
  assert.deepEqual(old.map(p => p.testId), [undefined, undefined]);
  assert.match(render(profiles), /data-door-test="back"[^]*Gespräch läuft/);
  assert.doesNotMatch(render(profiles), /data-door-test="front"/);
});

test("English door states and actions use the card translation table", () => {
  const ctx = {
    navigator: { language: "en" }, HTMLElement: class {}, customElements: { get: () => true },
  };
  vm.runInNewContext(source, ctx);
  const html = ctx.caDoorStatus([{ ...ready, testId: "front" }]);
  assert.match(html, /Ready[^]*Play greeting at the doorbell/);
  assert.match(ctx.caDoorStatus([{ ...ready, missing_all: ["serial"] }]), /Not ready[^]*serial number/);
  assert.equal(ctx.caVisitStatus({ phase: "autonomous" }), "In conversation");
  assert.equal(ctx.caVisitStatus({ phase: "autonomous", activity: "listen" }), "Assistant listening");
  assert.equal(ctx.caVisitStatus({ phase: "ended", outcome: "unanswered" }), "Nobody answered");
  assert.equal(ctx.caVisitStatus({ phase: "ended" }), "Conversation ended");
});
