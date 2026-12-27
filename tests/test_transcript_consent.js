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
const from = source.indexOf("  _onTranscriptConsent(event) {");
const to = source.indexOf("  // Button and consent prompt", from);
assert.ok(from >= 0 && to > from);
const Card = vm.runInNewContext(`(class { ${source.slice(from, to)} })`, {
  caT: (text) => text, caToast() {}, Set,
});

function card(state) {
  return Object.assign(new Card(), {
    _call: {}, _txState: state, _isConference: true, started: 0,
    _renderTxUi() {}, _startOwnTranscription() { this._txState = "on"; this.started += 1; },
  });
}

test("another participant's consent never starts the own transcription", () => {
  const third = card("off");
  third._onTranscriptConsent({ action: "request", sender_name: "A" });
  third._onTranscriptConsent({ action: "accept", sender_name: "B" });
  assert.equal(third._txState, "asked");
  assert.equal(third.started, 0);
});

test("the person who asked starts after the first consent", () => {
  const asking = card("requested");
  asking._onTranscriptConsent({ action: "accept", sender_name: "B" });
  assert.equal(asking._txState, "on");
  assert.equal(asking.started, 1);
});
