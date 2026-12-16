"use strict";

// The Phone tab shows how many landline calls were missed since the user last
// opened it and highlights the tab like the Xplora tab (v2.77.0-beta.6).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
).replace(/\r\n/g, "\n");

function method(name) {
  const start = source.indexOf(`\n  ${name}(`);
  assert.ok(start > 0, name);
  const end = source.indexOf("\n  }\n", start) + 4;
  return source.slice(start, end);
}

function makeCard({ remote = 0, records }) {
  const storage = new Map();
  const saved = [];
  const classes = new Set();
  const tab = {
    title: "", attrs: {}, animations: 0,
    label: { textContent: "" }, count: { textContent: "" },
    querySelector(sel) { return sel === ".tab-label" ? this.label : this.count; },
    classList: { toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) },
    setAttribute(k, v) { this.attrs[k] = v; },
    animate() { this.animations += 1; return { cancel() {} }; },
  };
  const context = {
    caT: (t, ...a) => a.reduce((s, v, i) => s.replace(`{${i}}`, v), t),
    safeGetStorage: (k, d) => (storage.has(k) ? storage.get(k) : d),
    safeSetStorage: (k, v) => storage.set(k, v),
    console,
    window: { matchMedia: () => ({ matches: false }) },
  };
  vm.createContext(context);
  const names = ["_seenStore", "_phoneMissedRecords", "_phoneMissedCount", "_markPhoneMissedSeen", "_phoneTabLabel", "_updatePhoneTab"];
  vm.runInContext(`class C {\n${names.map(method).join("\n")}\n}\nthis.C = C;`, context);
  const card = new context.C();
  const connection = {};
  card._hass = {
    user: { id: "u1" },
    connection,
    callWS: (msg) => {
      if (msg.type === "frontend/get_user_data") return Promise.resolve({ value: remote });
      saved.push(msg.value);
      return Promise.resolve();
    },
  };
  card._phoneEnabled = () => true;
  card._queueView = () => {};
  card._markTranscriptsSeen = () => {};
  card._currentTab = "stations";
  card._callLog = { records };
  card.shadowRoot = { getElementById: (id) => (id === "tabPhone" ? tab : null) };
  return { card, tab, classes, saved };
}

const now = Math.floor(Date.now() / 1000);
const recs = [
  { kind: "phone", status: "missed", direction: "in", started: now - 8 * 86400 },
  { kind: "phone", status: "missed", direction: "in", started: now - 100 },
  { kind: "phone", status: "missed", direction: "in", started: now - 200 },
  { kind: "phone", status: "answered", direction: "in", started: now - 250 },
  { kind: "phone", status: "no_answer", direction: "out", started: now - 280 },
  { kind: "call", status: "missed", direction: "in", started: now - 50 },
];

test("counts only missed incoming landline calls of the last week after the read mark", async () => {
  const { card } = makeCard({ remote: now - 150, records: recs });
  assert.equal(card._phoneMissedCount(), 2); // profile not loaded yet
  await new Promise((r) => setImmediate(r));
  assert.equal(card._phoneMissedCount(), 1); // profile mark 250 applied
});

test("tab shows count, highlight and pulses once on a new missed call", () => {
  const { card, tab, classes } = makeCard({ records: recs.slice(2) });
  card._updatePhoneTab();
  assert.equal(tab.count.textContent, 1);
  assert.equal(tab.label.textContent, "Telefon (1)");
  assert.ok(classes.has("ca-phone-unread"));
  assert.equal(tab.animations, 0); // first draw does not pulse
  card._callLog = { records: recs };
  card._updatePhoneTab();
  assert.equal(tab.count.textContent, 2);
  assert.equal(tab.animations, 1);
});

test("opening the tab stores the newest missed call and clears the badge", () => {
  const { card, tab, classes, saved } = makeCard({ records: recs });
  card._markPhoneMissedSeen();
  assert.deepEqual(saved, [now - 100]);
  assert.equal(card._phoneMissedCount(), 0);
  assert.equal(tab.count.textContent, "");
  assert.equal(tab.label.textContent, "Telefon");
  assert.ok(!classes.has("ca-phone-unread"));
});
