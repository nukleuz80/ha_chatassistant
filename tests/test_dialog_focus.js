"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
);
const start = source.indexOf("function caDialog(");
const end = source.indexOf("\n// A readable default name", start);
assert.ok(start >= 0 && end > start);

function makeDialog() {
  let focused;
  const handlers = {};
  const element = (tagName, value = "") => ({
    tagName,
    value,
    focus() { focused = this; },
  });
  const input = element("INPUT", "Name");
  const select = element("SELECT", "rename");
  const dialog = element("DIV");
  const ok = element("BUTTON");
  const back = {
    innerHTML: "",
    querySelector(selector) {
      if (selector === "input") return this.innerHTML.includes("<input ") ? input : null;
      if (selector === "select") return this.innerHTML.includes("<select>") ? select : null;
      if (selector === ".ca-dialog") return dialog;
      if (selector === '[data-act="ok"]') return ok;
      return null;
    },
    addEventListener(type, handler) { handlers[type] = handler; },
    remove() {},
  };
  const context = {
    document: { createElement: () => back },
    caUiStyle() {},
    caEscape: String,
    caT: (text, ...args) => text.replace(/\{(\d+)\}/g, (m, i) => String(args[i] ?? m)),
  };
  const caDialog = vm.runInNewContext(`(${source.slice(start, end)})`, context);
  return {
    open: (options) => caDialog({ appendChild() {} }, options),
    focused: () => focused,
    html: () => back.innerHTML,
    dialog,
    input,
    ok,
    select,
    key: (key) => handlers.keydown({ key, target: dialog, preventDefault() {} }),
    confirm: () => handlers.click({
      target: { closest: () => ({ dataset: { act: "ok" } }) },
    }),
  };
}

test("choice dialog focuses the dialog, not the native select", async () => {
  const ui = makeDialog();
  const result = ui.open({ title: "Friend", options: [{ value: "rename", label: "Rename" }] });
  assert.equal(ui.focused(), ui.dialog);
  assert.match(ui.html(), /role="dialog"[^>]*aria-label="Friend"[^>]*tabindex="-1"/);
  ui.select.value = "share";
  ui.confirm();
  assert.equal(await result, "share");
});

test("input and confirmation dialogs retain their initial focus", async () => {
  const prompt = makeDialog();
  const promptResult = prompt.open({ input: { value: "Name" } });
  assert.equal(prompt.focused(), prompt.input);
  prompt.key("Escape");
  assert.equal(await promptResult, null);

  const confirm = makeDialog();
  const confirmResult = confirm.open({ title: "Confirm" });
  assert.equal(confirm.focused(), confirm.ok);
  confirm.confirm();
  assert.equal(await confirmResult, true);
});

test("invitation dialog accepts twelve digits and legacy six-digit PINs", async () => {
  const start = source.indexOf("pin = await caDialog(root, {");
  assert.ok(start >= 0);
  const options = vm.runInNewContext(
    "(" + source.slice(source.indexOf("{", start), source.indexOf(");", start)) + ")",
    { caT: String },
  );
  for (const pin of ["012345678901", "012345"]) {
    const ui = makeDialog();
    let validate;
    ui.input.addEventListener = (event, handler) => {
      if (event === "input") validate = handler;
    };
    const result = ui.open(options);
    assert.match(ui.html(), /maxlength="12"/);
    assert.match(ui.html(), /placeholder="12-stellige PIN"/);
    for (const value of ["", "12345", "1234567", "12345678901", "1234567890123", "12345a"]) {
      ui.input.value = value;
      validate();
      assert.equal(ui.ok.disabled, true);
      ui.key("Enter");
    }
    ui.input.value = pin;
    validate();
    assert.equal(ui.ok.disabled, false);
    ui.key("Enter");
    assert.equal(await result, pin);
  }
});
