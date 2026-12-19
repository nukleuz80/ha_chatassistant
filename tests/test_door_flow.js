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
const editor = source.slice(source.indexOf("function caFlowChange("), source.indexOf("function caVisitNames("));
const { caFlowChange, caFlowStep, caFlowError, caFlowRequest } = vm.runInNewContext(
  editor + "\n({ caFlowChange, caFlowStep, caFlowError, caFlowRequest })",
  {
    caEscape: value => String(value ?? "").replaceAll("<", "&lt;").replaceAll('"', "&quot;"),
    caT: (text, n) => text.replace("{0}", n),
  },
);

function draft() {
  return {
    schema: 1, start: "ask", steps: [
      { id: "ask", text: "Hallo?", expect: "text", next: "step1", seconds: 12, timeout: "end",
        rules: [{ keywords: ["DHL"], next: "step1" }], ambiguous: "step1" },
      { id: "step1", text: "Danke", expect: "end", decision: true },
      { id: "end", text: "Ende", expect: "end" },
    ],
  };
}

test("reordering changes neither the start nor branch destinations", () => {
  const flow = draft();
  const ask = flow.steps[0];
  assert.equal(caFlowChange(flow, 0, "move", 1), 1);
  assert.equal(flow.start, "ask");
  assert.equal(flow.steps[1], ask);
  assert.equal(ask.rules[0].next, "step1");
  assert.equal(caFlowChange(flow, 0, "add"), 3);
  assert.equal(flow.steps[3].id, "step2");
});

test("deletion clears links before a new step can reuse the same id", () => {
  const flow = draft();
  caFlowChange(flow, 1, "remove");
  caFlowChange(flow, 0, "add");
  const ask = flow.steps[0];
  assert.equal(ask.next, "");
  assert.equal(ask.ambiguous, "");
  assert.equal(ask.rules[0].next, "");
  assert.equal(ask.timeout, "end");
  caFlowChange(flow, 0, "remove");
  assert.equal(flow.start, "end");
});

test("changing expectations keeps shared fields and discards incompatible branches", () => {
  const flow = draft();
  const ask = flow.steps[0];
  Object.assign(ask, { requires_delivery: true, blocked: "end", retry: "Bitte?" });
  caFlowChange(flow, 0, "expect", "yes_no");
  assert.equal(ask.yes, "step1");
  assert.equal(ask.no, "end");
  assert.equal(ask.next, undefined);
  caFlowChange(flow, 0, "expect", "choice");
  assert.equal(ask.yes, undefined);
  assert.equal(ask.no, undefined);
  assert.equal(ask.next, "step1");
  assert.equal(ask.blocked, "end");
  assert.equal(ask.retry, "Bitte?");
  assert.equal(ask.rules[0].keywords[0], "DHL");
  caFlowChange(flow, 1, "expect", "choice");
  assert.equal(flow.steps[1].decision, undefined);
  assert.equal(flow.steps[1].rules.length, 1);
  caFlowChange(flow, 1, "expect", "end");
  assert.deepEqual(Object.keys(flow.steps[1]), ["id", "text", "expect"]);
});

test("the open step renders errors, escaped text, keywords and labeled controls", () => {
  const flow = draft();
  flow.steps[0].text = "</textarea><script>";
  flow.steps[0].rules[0].keywords = ['"><img>'];
  const html = caFlowStep(flow, flow.steps[0], 0, true, caFlowError("cycle"));
  assert.match(html, /role="alert".*Kreis/);
  assert.match(html, /aria-label="Schritt nach oben"/);
  assert.match(html, /data-do="chip-0"/);
  assert.doesNotMatch(html, /<script>|<img>/);
  assert.match(caFlowError("unreachable"), /nicht erreichbar/);
  assert.match(caFlowError("revision"), /Neuladen/);
});

test("test run sends the unsaved draft and retry state to the admin WebSocket", async () => {
  const data = { profile_id: "front", flow: draft(), current: "ask", repeated: true, answer: "Hermez" };
  const result = await caFlowRequest({ callWS: async msg => {
    assert.equal(msg.type, "chatassistant/door_flow");
    assert.equal(msg.action, "simulate");
    assert.equal(msg.flow, data.flow);
    assert.equal(msg.repeated, true);
    assert.equal(msg.answer, "Hermez");
    return { target: "end", reason: "rule", rule: 0 };
  } }, "simulate", data);
  assert.equal(result.target, "end");
});

test("every German editor label and backend error has an English entry", () => {
  const start = source.indexOf("function caEnTexts()");
  const translations = vm.runInNewContext(
    source.slice(start, source.indexOf("\n}", start) + 2) + "\ncaEnTexts()",
  );
  for (const [, key] of editor.matchAll(/caT\('([^']+)'/g)) {
    assert.ok(translations[key], key);
  }
});

test("offer a new linked step only while the backend limit permits one", () => {
  const flow = draft();
  const render = () => caFlowStep(flow, flow.steps[0], 0, true);
  assert.match(render(), /<option value="\+">/);
  while (flow.steps.length < 40) caFlowChange(flow, 0, "add");
  assert.doesNotMatch(render(), /<option value="\+">/);
  assert.equal(new Set(flow.steps.map(step => step.id)).size, 40);
});

test("editor carries language, requests and retries separately until restart", async () => {
  const dialog = { showModal() {} };
  const input = { focus() {}, scrollIntoView() {} };
  const main = { querySelector: selector => selector === "input" ? input : null };
  const root = {
    querySelector: key => ({ dialog, main })[key] ?? { setAttribute() {} },
  };
  const host = { attachShadow: () => root, isConnected: true };
  const open = vm.runInNewContext(editor + "\ncaFlowEditor", {
    document: { createElement: () => host, body: { append() {} } },
    window: { addEventListener() {} },
    caT: text => text,
    caEscape: text => String(text).replaceAll("<", "&lt;"),
  });
  const calls = [];
  const replies = [
    { flow: draft(), revision: 0 },
    { target: "ask", reason: "start" },
    { target: "ask", reason: "start" },
    { target: "ask", reason: "english", english: true, count: 1, text: "Hello?" },
    { target: "ask", reason: "retry", english: true, count: 1, text: "Again?" },
    { target: "ask", reason: "repeat", english: true, count: 2, repeated: true, text: "Again?" },
    { target: "ask", reason: "repeat", english: true, count: 3, repeated: true, text: "Again?" },
    { target: null, reason: "limit", text: "Wait <here>" },
    { target: "ask", reason: "start" },
  ];
  open({ callWS: async msg => { calls.push(msg); return replies.shift(); } }, { id: "front" });
  await new Promise(resolve => setImmediate(resolve));
  assert.match(main.innerHTML, /data-field="auto_repeat" checked/);
  const toggle = checked => main.oninput({ target: { dataset: { field: "auto_repeat" }, checked } });
  toggle(false);
  const click = action => dialog.onclick({
    target: { closest: () => ({ dataset: { do: action }, closest: () => null }) },
  });
  await click("run");
  assert.equal(calls.at(-1).flow.auto_repeat, false);
  await click("run");
  assert.doesNotMatch(main.innerHTML, /data-field="auto_repeat" checked/);
  toggle(true);
  await click("run");
  const answer = value => {
    input.value = value;
    return click("answer");
  };
  await answer("Hello");
  assert.match(main.innerHTML, /Hello\?/);
  await click("silent");
  await answer("what?");
  assert.match(main.innerHTML, /Again\?/);
  await answer("again");
  await answer("repeat");
  assert.deepEqual(calls.slice(4).map(m => [m.english, m.count, m.repeated]), [
    [true, 1, false], [true, 1, true], [true, 2, true], [true, 3, true],
  ]);
  assert.match(main.innerHTML, /Wait &lt;here>/);
  await click("restart");
  assert.equal(calls.at(-1).english, undefined);
  assert.equal(calls.at(-1).count, undefined);
  assert.doesNotMatch(main.innerHTML, /Again|Wait/);
});
