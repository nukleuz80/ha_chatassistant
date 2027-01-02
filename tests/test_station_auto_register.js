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

function section(start, end) {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from);
  assert.ok(from >= 0 && to > from);
  return source.slice(from, to);
}

const bootstrap = [
  source.match(/const CA_GLOBAL_\w+_KEY = .*;/g).join("\n"),
  section("function caDeviceName(", "function caIsPreviewCard("),
  section("function safeGetStorage(", "const CA_SETTINGS_TAB_KEY"),
  section("function caStationIdentity(", "class CaBackgroundRing"),
  section("function caGlobalFrontendHass(", "// English texts for caT()"),
].join("\n");

async function openTab(settings, storage = new Map(), locks) {
  const registrations = [];
  const listeners = {};
  const hass = {
    user: {},
    callWS: async (msg) => {
      assert.equal(msg.type, "chatassistant/privacy/overview");
      assert.equal(msg.reachability_only, true);
      return settings;
    },
    connection: {
      subscribeMessage: async (_, msg) => {
        // The sidebar number subscribes on every page as well (#541).
        if (/unread|xplora/.test(msg.type)) return () => {};
        registrations.push({ ...msg });
        return () => {};
      },
    },
  };
  const context = {
    window: {
      addEventListener(type, handler) { listeners[type] = handler; },
      localStorage: {
        getItem: (key) => storage.get(key),
        setItem: (key, value) => storage.set(key, value),
      },
    },
    document: { querySelector: () => ({ hass }) },
    navigator: { userAgent: "iPad", locks },
    caSetLang: () => {},
    caT: (text) => text,
    clearTimeout,
  };
  vm.runInNewContext(bootstrap, context);
  await new Promise(setImmediate);
  return { storage, registrations, context, listeners };
}

test("disabled or older integration leaves a new HA browser untouched", async () => {
  for (const settings of [{ auto_register: false }, {}]) {
    const { storage, registrations } = await openTab(settings);
    assert.equal(storage.size, 0);
    assert.deepEqual(registrations, []);
  }
});

test("HA page registers only a passive station even with global calls barred", async () => {
  for (const global_reachability of [true, false]) {
    const { storage, registrations, context } = await openTab({
      auto_register: true, global_reachability,
    });
    const id = storage.get("chatassistant_station_id");
    assert.match(id, /^station_/);
    assert.equal(storage.get("chatassistant_station_name"), "iPad");
    assert.equal(storage.get("chatassistant_station_name_auto"), "1");
    assert.equal(storage.has("chatassistant_global_reachability"), false);
    storage.set(`chatassistant_dnd_${id}`, "true");
    const card = context.caMakeInitialState();
    assert.equal(card._stationId, id);
    assert.equal(card._stationName, "iPad");
    assert.equal(card._isDnd, true);
    assert.equal(await context.caStartGlobalDoorbellRuntime(), false);
    assert.deepEqual(registrations, [
      { type: "chatassistant/register", passive: true, station_id: id, name: "iPad" },
    ]);
  }
});

test("parallel tabs share an identity and keep a later manual name", async () => {
  const storage = new Map();
  let queue = Promise.resolve();
  const locks = { request: (_, fn) => (queue = queue.then(fn)) };
  const open = () => openTab({ auto_register: true }, storage, locks);
  const [a, b] = await Promise.all([open(), open()]);
  assert.equal(a.registrations.length, 1);
  assert.deepEqual(a.registrations, b.registrations);
  storage.set("chatassistant_station_name", "Tablet");
  storage.set("chatassistant_station_name_manual", "1");
  const next = await open();
  assert.equal(next.registrations[0].name, "Tablet");
  assert.equal(next.registrations[0].station_id, a.registrations[0].station_id);
});

test("the integration can block ringing even on a device with a local opt-in", async () => {
  const storage = new Map([
    ["chatassistant_global_reachability", JSON.stringify({ enabled: true })],
  ]);
  const { registrations } = await openTab(
    { global_reachability: false, auto_register: true }, storage,
  );
  assert.equal(registrations.length, 1);
  assert.equal(registrations[0].passive, true);
});

test("blocked storage does not create transient duplicate stations", async () => {
  const storage = { get() { throw Error(); }, set() { throw Error(); } };
  const { registrations } = await openTab({ auto_register: true }, storage);
  assert.deepEqual(registrations, []);
});

test("#262 passive tab follows a manual rename in another tab", async () => {
  const { storage, registrations, listeners } = await openTab({ auto_register: true });
  const original = registrations[0];
  for (const [key, newValue] of [
    ["chatassistant_station_name", "Tablet"],
    ["chatassistant_station_name_auto", ""],
    ["chatassistant_station_name_manual", "1"],
  ]) {
    storage.set(key, newValue);
    listeners.storage({ key, newValue });
  }
  await new Promise(setImmediate);
  assert.deepEqual(registrations, [original, { ...original, name: "Tablet" }]);
  listeners.focus();
  await new Promise(setImmediate);
  assert.equal(registrations.length, 2);
});

test("#262 focus catches a passive rename when the storage event was missed", async () => {
  const { storage, registrations, listeners } = await openTab({ auto_register: true });
  const original = registrations[0];
  storage.set("chatassistant_station_name", "Tablet");
  listeners.focus();
  await new Promise(setImmediate);
  assert.deepEqual(registrations, [original, { ...original, name: "Tablet" }]);
});

test("#263 two passive stations alone do not enable ring-all", () => {
  const method = section("  _startTabHtml(localStations) {", "  _outdatedStations(stations) {");
  const card = vm.runInNewContext(`({${method}})`, {
    window: {}, caT: (text) => text, caVersionChip: () => "",
  });
  const empty = () => "";
  Object.assign(card, {
    _roomFriends: () => [], _roomVersionCompat: empty, _selfVersionNote: empty,
    _stationState: () => ({ cls: "offline", text: "Offline" }),
    _isContactMuted: () => false, _stationVersionCompat: empty,
    _escape: (text) => text, _rowMoreCls: empty, _rowMoreBtn: empty,
    _contactChatBtn: empty, _contactCallBtn: empty, _friendsHtml: empty,
    _lastTranscriptHtml: empty, _babyStartTileHtml: empty, _babyLive: () => new Map(), _babyLiveHtml: empty, _babyReviewsHtml: empty, _may: () => true,
    _outdatedNote: empty, _outdatedRow: empty,
  });
  card._stations = ["one", "two"].map((name) => ({
    station_id: name, name, is_remote: false, status: "offline", online: false,
  }));
  const html = card._startTabHtml(card._stations);
  assert.match(html, /one/);
  assert.match(html, /two/);
  assert.equal(html.includes('id="btnBroadcastCall"'), false);

  const active = (name) => ({ station_id: name, name, is_remote: false, status: "idle", online: true });
  card._stations.push(active("three"));
  assert.doesNotMatch(card._startTabHtml(card._stations), /id="btnBroadcastCall"/);
  card._stations.push(active("four"));
  assert.match(card._startTabHtml(card._stations), /id="btnBroadcastCall"/);
});

function stationRuntime() {
  const prefs = { enabled: false, call: false, phone: false, conference: false, doorbell: false };
  const events = [];
  const Runtime = vm.runInNewContext(
    section("class ChatAssistantRuntime {", "function caGetRuntime(") + "\nChatAssistantRuntime",
    { caMakeInitialState: () => ({ _modulesReady: true }), caGlobalReachability: () => prefs, navigator: {}, CaPageReload: class {} },
  );
  const runtime = new Runtime();
  runtime.globalAllowed = true;
  runtime.booted = true;
  runtime.syncModuleNeeds = () => {};
  runtime.engine = { _startStation: () => events.push("start") };
  runtime.dock = {
    isConnected: true,
    clearMessage() {},
    closeDoorbell() {},
    sync() {},
    remove() {
      this.isConnected = false;
      events.push("remove");
    },
  };
  return { runtime, prefs, events };
}

test("turning off global reachability without a card stops the station and blocks late rings", () => {
  for (const coordinated of [true, false]) {
    const { runtime, prefs, events } = stationRuntime();
    prefs.enabled = true;
    runtime.updateStationTabs();
    if (coordinated) runtime.tabs = { stop: () => events.push("stop tabs") };
    prefs.enabled = false;
    runtime.updateStationTabs();
    assert.deepEqual(events, coordinated ? ["start", "stop tabs", "remove"] : ["start", "remove"]);
    for (const kind of ["call", "phone", "conference", "doorbell"]) {
      assert.equal(runtime.allowsIncoming(kind), false);
    }
  }
});

test("disabling global reachability preserves an active call until it ends", () => {
  const { runtime, events } = stationRuntime();
  runtime.state._call = { state: "connected" };
  runtime.updateStationTabs();
  assert.deepEqual(events, []);
  assert.equal(runtime.allowsIncoming("phone"), false);
  runtime.state._call = null;
  runtime.syncDock();
  assert.deepEqual(events, ["remove"]);
});

test("a card station keeps ringing across view changes until global mode is enabled and switched off", () => {
  const { runtime, prefs, events } = stationRuntime();
  runtime.cards.add({ isConnected: true });
  runtime.updateStationTabs();
  runtime.cards.clear();
  runtime.syncDock();
  assert.equal(runtime.allowsIncoming("call"), true);
  prefs.enabled = true;
  runtime.updateStationTabs();
  assert.equal(runtime.allowsIncoming("call"), false);
  prefs.enabled = false;
  runtime.updateStationTabs();
  assert.equal(runtime.allowsIncoming("call"), false);
  assert.deepEqual(events, ["start", "start", "remove"]);
});

test("#381 registration restores the manual badge across reloads and allows reset", async () => {
  const { storage, context } = await openTab({ auto_register: true });
  const commands = [];
  const input = { focus() {}, select() {} };
  const badge = { style: {}, insertAdjacentElement() {} };
  context.document.createElement = () => ({ remove() {}, querySelector: () => ({}) });
  const { Client, Card } = vm.runInNewContext(`
    const CA_VERSION = 'test', CA_PROTOCOL = 1;
    ${section("class SignalingClient {", "class RoomSignalingClient {")}
    class Badge {
      ${section("  _ensureUniqueName() {", "  _renderHeaderBadges() {")}
      _renderHeaderBadges() {}
      _escape(value) { return value; }
    }
    ({ Client: SignalingClient, Card: Badge })
  `, context);
  const card = Object.assign(new Card(), context.caStationIdentity());
  const connection = {
    async sendMessagePromise(msg) {
      commands.push({ ...msg });
      if (msg.type === "chatassistant/register") {
        return { manual_name: "Kitchen", my_label: "Kitchen (User)" };
      }
    },
    async subscribeMessage() { return () => {}; },
    addEventListener() {},
  };
  card._signaling = new Client({ connection }, card._stationId, card._stationName,
    (event) => {
      if (event.event_type !== "init_info") return;
      card._myLabel = event.my_label;
      card._restoreStationName(event.manual_name);
    });
  assert.equal(await card._signaling.init(), true);
  assert.equal(card._shownName(), "Kitchen (User)");
  card._stations = [{ station_id: "a", device_name: "Kitchen" }];
  card._ensureUniqueName();
  assert.equal(commands.some((msg) => msg.type === "chatassistant/rename"), false);
  const reloaded = await openTab({ auto_register: true }, storage);
  assert.equal(reloaded.registrations[0].name, "Kitchen");
  assert.equal(reloaded.context.caStationIdentity()._stationNameManual, true);

  // Legacy stores have no manual marker. Only a browser with an explicit choice imports it.
  card._restoreStationName(null);
  assert.deepEqual(commands.at(-1), {
    type: "chatassistant/rename", station_id: card._stationId, name: "Kitchen", manual: true,
  });
  card.shadowRoot = { getElementById: (id) => id === "stationBadge" ? badge : input };
  card._startRename();
  input.value = "";
  input.onkeydown({ key: "Enter" });
  assert.deepEqual(commands.at(-1), {
    type: "chatassistant/rename", station_id: card._stationId, name: "iPad", manual: false,
  });
  assert.equal(context.caStationIdentity()._stationNameManual, false);
  assert.equal(context.caStationIdentity()._stationNameAuto, true);
});

test("#381 an edit in a second tab reaches the station socket exactly once", async () => {
  const { context } = await openTab({ auto_register: true });
  const { Tabs, Badge } = vm.runInNewContext(`
    ${section("class CaStationTabs {", "class ChatAssistantRuntime {")}
    class Badge {
      ${section("  _applyStationName(", "  // Tap the name chip")}
      _renderHeaderBadges() {}
    }
    ({ Tabs: CaStationTabs, Badge })
  `, context);
  const sent = [];
  function tab(leader) {
    const engine = Object.assign(new Badge(), context.caStationIdentity());
    const tabs = Object.assign(Object.create(Tabs.prototype), {
      leader, station: engine._stationId, user: "test", abort: new AbortController(),
      rt: { engine },
    });
    engine._rt = { tabs };
    if (leader) engine._signaling = { async rename(...args) { sent.push(args); } };
    return tabs;
  }
  const main = tab(true);
  const other = tab(false);
  main.channel = { postMessage: (msg) => other.receive(msg) };
  other.channel = { postMessage: (msg) => main.receive(msg) };
  other.rt.engine._applyStationName("Desk", true);
  assert.equal(main.rt.engine._stationName, "Desk");
  assert.deepEqual(sent, [["Desk", true]]);
  main.rt.engine._applyStationName("iPad", false);
  assert.equal(other.rt.engine._stationNameManual, false);
  assert.deepEqual(sent, [["Desk", true], ["iPad", false]]);
});
