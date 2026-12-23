"use strict";

// Unread messages of all modules as a number in the HA sidebar (#541).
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

const code = [
  section("const CA_SIDEBAR_UNREAD_KEY", "const caSidebarUnread = new"),
  section("class ChatOverlay {", "\n  addMessage(") + "\n}",
  "this.CaSidebarUnread = CaSidebarUnread; this.ChatOverlay = ChatOverlay;",
].join("\n");

const tick = () => new Promise(setImmediate);

function element(id = "") {
  const attrs = {};
  return {
    id, children: [], parentNode: null, style: {}, textContent: "", className: "", slot: "", attrs,
    setAttribute(key, value) { attrs[key] = value; },
    getAttribute: (key) => attrs[key] ?? null,
    removeAttribute(key) { delete attrs[key]; },
    append(child) { child.parentNode = this; this.children.push(child); },
    remove() { this.parentNode.children.splice(this.parentNode.children.indexOf(this), 1); },
    querySelector(selector) {
      const slot = /slot="(\w+)"/.exec(selector)[1];
      return this.children.find((child) => child.slot === slot) || null;
    },
  };
}

function setup({ items = ["chatassistant-app", "energy"], storage = new Map(), sidebar = true, fail = {} } = {}) {
  const page = { items: items.map((id) => element(`sidebar-panel-${id}`)), sidebar };
  const observers = [];
  const root = {
    getElementById: (id) => page.items.find((item) => item.id === id) || null,
    querySelectorAll: () => page.items.flatMap((item) => [...item.children]),
  };
  const session = new Map();
  const timers = [];
  const subs = {};
  const calls = [];
  const events = {};
  let threads = [];
  const connection = {
    addEventListener: (type, fn) => { events[type] = fn; },
    removeEventListener: (type) => { delete events[type]; },
    subscribeMessage: async (callback, message, options) => {
      assert.equal(options.resubscribe, false);
      calls.push(message.type);
      if (fail[message.type]) throw { code: fail[message.type] };
      subs[message.type] = callback;
      return () => { calls.push(`stop ${message.type}`); };
    },
    sendMessagePromise: async ({ type }) => {
      calls.push(type);
      return { threads };
    },
  };
  const context = {
    window: {
      sessionStorage: { getItem: (k) => session.get(k) ?? null, setItem: (k, v) => session.set(k, v) },
      location: { pathname: "/tablet/0" },
    },
    document: {
      createElement: () => element(),
      querySelector: () => ({ shadowRoot: { querySelector: () => ({ shadowRoot: {
        querySelector: () => (page.sidebar ? { shadowRoot: root } : null),
      } }) } }),
    },
    MutationObserver: class {
      constructor(fn) { this.fn = fn; observers.push(this); }
      observe() { this.on = true; }
      disconnect() { this.on = false; }
    },
    safeGetStorage: (k, d) => storage.get(k) || d,
    safeSetStorage: (k, v) => storage.set(k, v),
    caGlobalFrontendHass: () => ({ connection }),
    caT: (text, ...args) => args.reduce((out, value, i) => out.replace(`{${i}}`, value), text),
    setTimeout: (fn, ms) => { timers.push({ fn, ms }); return timers.length; },
    clearTimeout: () => {},
  };
  vm.runInNewContext(code, context);
  const unread = new context.CaSidebarUnread();
  const shown = () => Object.fromEntries(page.items.filter((item) => item.children.length)
    .map((item) => [item.id.slice(14), item.children.map((child) => child.textContent)]));
  return {
    unread, page, observers, storage, session, timers, subs, calls, events, connection, context, shown,
    setThreads: (list) => { threads = list; },
  };
}

test("one sum for messengers, watches and direct chats follows every change", async () => {
  const t = setup();
  t.setThreads([{ unread: 2 }, { unread: 1 }, {}]);
  t.unread.start({ connection: t.connection });
  t.unread.start({ connection: t.connection });
  await tick();
  assert.equal(t.calls.length, 2, "only one subscription per page");
  t.subs["chatassistant/messenger/subscribe_unread"]({ total: 4 });
  t.subs["chatassistant/xplora/subscribe_threads"]({ refresh: true });
  await tick();
  t.unread.setChats(new Map([["kitchen", 1], ["all", 5], ["room_partner", 5]]), "me");
  assert.deepEqual(t.shown(), { "chatassistant-app": ["8", "8"] });
  const [start, end] = t.page.items[0].children;
  assert.deepEqual([start.slot, end.slot, start.attrs["aria-hidden"]], ["start", "end", "true"]);
  assert.equal(end.attrs["aria-label"], "8 ungelesene Nachrichten");
  t.setThreads([]);
  t.subs["chatassistant/xplora/subscribe_threads"]({});
  await tick();
  assert.deepEqual(t.shown(), { "chatassistant-app": ["5", "5"] });
  t.unread.setChats(new Map(), "me");
  t.subs["chatassistant/messenger/subscribe_unread"]({ total: 120 });
  assert.deepEqual(t.shown(), { "chatassistant-app": ["99+", "99+"] });
  t.subs["chatassistant/messenger/subscribe_unread"]({ total: 0 });
  assert.deepEqual(t.shown(), {});
  assert.equal(t.observers[0].on, false);
});

test("the number moves along when HA reuses or replaces sidebar entries", () => {
  const t = setup();
  t.unread.set("messenger", 3);
  [t.page.items[0].id, t.page.items[1].id] = [t.page.items[1].id, t.page.items[0].id];
  t.observers[0].fn();
  assert.deepEqual(t.shown(), { "chatassistant-app": ["3", "3"] });
  t.page.items = [element("sidebar-panel-chatassistant-app")];
  t.observers[0].fn();
  t.observers[0].fn();
  assert.deepEqual(t.shown(), { "chatassistant-app": ["3", "3"] });
  t.page.items = [element("sidebar-panel-energy")];
  t.observers[0].fn();
  assert.deepEqual(t.shown(), {});
});

test("without the own page the number sits on the dashboard with the card", () => {
  const t = setup({ items: ["energy", "tablet"] });
  t.unread.set("messenger", 1);
  assert.deepEqual(t.shown(), {});
  t.unread.notePage();
  assert.deepEqual(t.shown(), { tablet: ["1", "1"] });
  assert.equal(t.page.items[1].children[1].attrs["aria-label"], "1 ungelesene Nachricht");
  // A second dashboard with a card does not pull the number away.
  t.context.window.location.pathname = "/energy";
  t.unread.notePage();
  assert.deepEqual(t.shown(), { tablet: ["1", "1"] });
});

test("a late or missing sidebar never raises an error", () => {
  const t = setup({ sidebar: false });
  t.unread.set("messenger", 2);
  t.unread.set("messenger", 3);
  assert.equal(t.timers.length, 1);
  t.page.sidebar = true;
  t.timers[0].fn();
  assert.deepEqual(t.shown(), { "chatassistant-app": ["3", "3"] });
});

test("the Custom Sidebar plugin does not hide the number", () => {
  const { page, unread } = setup();
  const [own, energy] = page.items;
  unread.set("messenger", 4);
  assert.equal(own.attrs["data-notification"], "true");
  delete own.attrs["data-notification"]; // the plugin takes it away again
  unread.render();
  assert.equal(own.attrs["data-notification"], "true");
  assert.equal(energy.attrs["data-notification"], undefined);
  unread.set("messenger", 0);
  assert.equal(own.attrs["data-notification"], undefined);
});

test("switching off removes the number and ends the subscriptions", async () => {
  const t = setup();
  t.unread.start({ connection: t.connection });
  await tick();
  t.unread.set("messenger", 2);
  t.unread.setEnabled(false);
  assert.deepEqual(t.shown(), {});
  assert.equal(t.calls.filter((call) => call.startsWith("stop")).length, 2);
  assert.equal(t.events.ready, undefined);
  t.unread.start({ connection: t.connection });
  await tick();
  assert.equal(t.calls.length, 4);
  t.unread.setEnabled(true);
  await tick();
  assert.equal(t.calls.length, 6);
});

test("reconnects subscribe again, missing rights do not retry", async () => {
  const fail = {
    "chatassistant/messenger/subscribe_unread": "unauthorized",
    "chatassistant/xplora/subscribe_threads": "unknown_command",
  };
  const t = setup({ fail });
  t.unread.start({ connection: t.connection });
  await tick();
  assert.deepEqual(t.timers.map((timer) => timer.ms), [30000]);
  delete fail["chatassistant/xplora/subscribe_threads"];
  t.events.ready();
  await tick();
  assert.ok(t.subs["chatassistant/xplora/subscribe_threads"]);
  const before = t.calls.length;
  t.timers[0].fn();
  await tick();
  assert.equal(t.calls.length, before, "the retry of the old connection is void");
});

test("unread direct chats survive a reload of the same tab", () => {
  const t = setup();
  const chat = new t.context.ChatOverlay();
  chat.onUnreadChange = (threads) => t.unread.setChats(threads, "me");
  chat.markUnread("kitchen");
  chat.markUnread("kitchen");
  assert.deepEqual(t.shown(), { "chatassistant-app": ["2", "2"] });
  const again = new t.context.CaSidebarUnread();
  const restored = new t.context.ChatOverlay();
  restored.restoreUnread(again.savedChats("me"));
  assert.equal(restored.unread("kitchen"), 2);
  assert.equal(again.total, 2);
  assert.equal(new t.context.CaSidebarUnread().savedChats("other").length, 0);
  chat.activate("kitchen");
  assert.deepEqual(t.shown(), {});
});
