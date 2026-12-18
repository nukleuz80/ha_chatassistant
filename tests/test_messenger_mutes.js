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

function methods(className, names) {
  const start = source.indexOf(`class ChatAssistant${className} `);
  assert.ok(start >= 0);
  return names.map((name) => {
    const from = source.indexOf(`\n  ${name}(`, start);
    const end = source.indexOf("\n  }", from);
    assert.ok(from > start && end > from, name);
    return source.slice(from, end + 4);
  }).join(",\n");
}

const cardMethods = methods("Card", [
  "_showMessengerMessage", "_isMutedTarget", "_onSignalingEvent",
]);
const runtimeMethods = methods("Runtime", ["wantsMessageToasts", "showMessage"]);
const messengerMethods = methods("Messenger", ["_onEvent", "_findChat", "_msgPreview"]);

function recipient() {
  const prefs = { enabled: true, messages: true };
  const clock = { now: 1000000 };
  const { card, runtime, messenger } = vm.runInNewContext(`({
    card: { ${cardMethods} },
    runtime: { ${runtimeMethods} },
    messenger: { ${messengerMethods} },
  })`, {
    caGlobalReachability: () => prefs,
    Date: { now: () => clock.now },
    CA_MSG_MEDIA_LABELS: {},
  });
  const shown = [];
  runtime.state = {};
  runtime.dashboardCards = () => [];
  runtime.dock = { showMessage: (sender) => shown.push(sender) };
  card._rt = runtime;
  const chats = {};
  card._updateView = () => {};
  card._messengerEl = messenger;
  function updateMutes(entries) {
    card._onSignalingEvent({ event_type: "mutes_updated", mutes: { chats: entries } });
  }
  updateMutes(chats);
  const chat = { module: "whatsapp", id: "room" };
  Object.assign(messenger, {
    _chats: [chat],
    _loadChats: test.mock.fn(),
    _scheduleChatInfoRefresh() {},
    _isMessageDeleted: () => false,
    _isOpen: () => false,
    _renderList() {},
    _emitUnread() {},
    onIncomingMessage: (message, row) => card._showMessengerMessage(message, row),
  });
  function receive(message) {
    shown.length = 0;
    messenger._onEvent({ type: "message", module: chat.module, message });
    return shown.slice();
  }
  return { receive, prefs, clock, chats, chat, runtime, updateMutes, loadChats: messenger._loadChats };
}

for (const [kind, payload] of Object.entries({
  text: { text: "Test" },
  file: { media: "document", file: { name: "test.pdf" } },
  poll: { poll: { question: "Test?", options: [{ text: "A" }, { text: "B" }] } },
})) {
  const message = { id: kind, chat_id: "room", sender: "Test", ...payload };
  test(`${kind}: per-user mute expires at its deadline, permanent mute until removed`, () => {
    const a = recipient();
    const b = recipient();
    const target = "whatsapp:room";
    a.chats[target] = a.clock.now / 1000 + 8 * 3600;
    assert.deepEqual(a.receive(message), []);
    assert.deepEqual(b.receive(message), ["Test"]);

    b.chats[target] = null;
    a.clock.now += 8 * 3600 * 1000 - 1;
    assert.deepEqual(a.receive(message), []);
    a.clock.now += 1;
    b.clock.now = a.clock.now;
    assert.deepEqual(a.receive(message), ["Test"]);
    assert.deepEqual(b.receive(message), []);
    b.updateMutes({});
    assert.deepEqual(b.receive(message), ["Test"]);
  });

  test(`${kind}: expiry clears a personal mute cached by the chat list`, () => {
    const user = recipient();
    user.updateMutes({ "whatsapp:room": user.clock.now / 1000 + 1 });
    Object.assign(user.chat, { ca_muted: true, muted: true });
    assert.deepEqual(user.receive(message), []);
    user.clock.now += 1000;
    assert.deepEqual(user.receive(message), ["Test"]);
    assert.equal(user.loadChats.mock.callCount(), 0);
    user.updateMutes({});
    assert.equal(user.loadChats.mock.callCount(), 1);
    assert.deepEqual(user.receive(message), ["Test"]);

    // A provider mute can remain after the refreshed list drops the personal mute.
    Object.assign(user.chat, { ca_muted: false, muted: true });
    assert.deepEqual(user.receive(message), []);
  });

  test(`${kind}: notifications require permission, opt-in and an unmuted chat`, () => {
    const user = recipient();
    for (const [object, key, value] of [
      [user.runtime, "globalAllowed", false],
      [user.prefs, "enabled", false],
      [user.prefs, "messages", false],
      [user.chat, "muted", true],
    ]) {
      const previous = object[key];
      object[key] = value;
      assert.deepEqual(user.receive(message), [], key);
      object[key] = previous;
      assert.deepEqual(user.receive(message), ["Test"], key);
    }
  });
}
