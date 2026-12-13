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
const start = source.indexOf("class CaPhoneClient {");
const end = source.indexOf("\n}\n", start) + 2;
assert.ok(start >= 0 && end > start);

function setupEnv() {
  const uas = [];
  class FakeWebSocketInterface {
    constructor(url) { this.url = url; }
  }
  class FakeUA {
    constructor(opts) {
      this.opts = opts;
      this.handlers = {};
      this._registered = false;
      this.unregistered = false;
      this.stopped = false;
      uas.push(this);
    }
    on(ev, fn) { (this.handlers[ev] ||= []).push(fn); }
    isRegistered() { return this._registered; }
    start() {
      this._registered = true;
      for (const fn of this.handlers.registered || []) fn();
    }
    unregister() { this.unregistered = true; this._registered = false; }
    stop() { this.stopped = true; }
  }

  const win = {
    location: { href: "https://ha.local/lovelace/0" },
    addEventListener: () => {},
    removeEventListener: () => {},
    JsSIP: { WebSocketInterface: FakeWebSocketInterface, UA: FakeUA },
  };
  const doc = {
    visibilityState: "visible",
    addEventListener: () => {},
    removeEventListener: () => {},
  };
  const context = {
    URL,
    Set,
    window: win,
    document: doc,
    console,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    CA_PHONE_RETRY_MS: [10, 20, 30],
    CA_PHONE_ICE_WAIT_MS: 1500,
    CA_PHONE_NUMBER_RE: /^[0-9+*#]{1,32}$/,
    caLoadJsSip: async () => win.JsSIP,
  };
  vm.createContext(context);
  vm.runInContext(`${source.slice(start, end)}\nthis.CaPhoneClient = CaPhoneClient;`, context);
  const hass = {
    callWS: async () => ({
      enabled: true,
      ws_path: "/api/chatassistant/phone_ws?token=abc",
      uri: "sip:ca@chatassistant",
      user: "ca",
      password: "secret",
    }),
  };
  return { CaPhoneClient: context.CaPhoneClient, win, uas, hass };
}

test("CaPhoneClient keeps one active SIP registration per tab and hands over on stop", async () => {
  const { CaPhoneClient, win, uas, hass } = setupEnv();
  let c1States = 0;
  let c2States = 0;
  const c1 = new CaPhoneClient(hass, {
    onState: () => { c1States += 1; },
    onCall: () => {},
    onRemoteStream: () => {},
  });
  const c2 = new CaPhoneClient(hass, {
    onState: () => { c2States += 1; },
    onCall: () => {},
    onRemoteStream: () => {},
  });

  await c1.start("1");
  assert.equal(uas.length, 1);
  assert.equal(win.__caPhoneActive, c1);
  assert.equal(c1.registered, true);

  await c2.start("1");
  assert.equal(uas.length, 2);
  assert.equal(uas[0].unregistered, true);
  assert.equal(uas[0].stopped, true);
  assert.equal(win.__caPhoneActive, c2);
  assert.equal(c2.registered, true);
  assert.equal(c1._standby, true);
  assert.equal(c1.registered, true);

  // Stop the second instance -> first instance takes over automatically
  c2.stop();
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(uas[1].unregistered, true);
  assert.equal(uas[1].stopped, true);
  assert.equal(win.__caPhoneActive, c1);
  assert.equal(c1._standby, false);
  assert.equal(c1.registered, true);
  assert.equal(uas.length, 3);
  assert.ok(c1States > 0 && c2States > 0);

  c1.stop();
  assert.equal(win.__caPhoneActive, null);
  assert.equal(win.__caPhoneInstances.size, 0);
});

test("CaPhoneClient reconnects after 403 registrationFailed via backoff and manual reconnect", async () => {
  const { CaPhoneClient, uas, hass } = setupEnv();
  const c1 = new CaPhoneClient(hass, {
    onState: () => {},
    onCall: () => {},
    onRemoteStream: () => {},
  });

  await c1.start("1");
  assert.equal(uas.length, 1);
  // Simulate 403 / max contacts rejection
  uas[0]._registered = false;
  for (const fn of uas[0].handlers.registrationFailed || []) fn({ cause: "Rejected" });
  assert.equal(c1.registered, false);
  assert.equal(c1._ua, null);

  // Manual refresh (reconnect) must open a fresh UA even if retry timer is pending
  await c1.reconnect();
  assert.equal(uas.length, 2);
  assert.equal(c1.registered, true);

  // Automatic backoff after another 403 must also create a fresh UA
  uas[1]._registered = false;
  for (const fn of uas[1].handlers.registrationFailed || []) fn({ cause: "Rejected" });
  await new Promise((r) => setTimeout(r, 30));
  assert.equal(uas.length, 3);
  assert.equal(c1.registered, true);

  c1.stop();
});
