"use strict";

// Two complete cards in separate sandboxes, connected by a stand-in for the
// public PeerJS server: the whole room chat path from key exchange to playback.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
);
const script = new vm.Script(
  `${source}\nthis.card = { RoomSignalingClient, CaChatE2ee, ChatAssistantCard };`,
);

/** Relays like 0.peerjs.com: known shapes only, 17 KB at most, src stamped. */
class Broker {
  constructor() {
    this.peers = new Map();
    this.traffic = [];
    this.dropped = 0;
  }

  relay(from, raw) {
    const msg = JSON.parse(raw);
    if (msg.type === "HEARTBEAT") return;
    if (raw.length > 17000 || msg.type !== "CANDIDATE"
      || !msg.payload?.candidate || !msg.payload.connectionId) {
      this.dropped += 1;
      return;
    }
    this.traffic.push(raw);
    const target = this.peers.get(msg.dst);
    if (target) target.deliver({ ...msg, src: from.id });
    else from.deliver({ type: "EXPIRE", src: msg.dst, dst: from.id });
  }

  socketClass() {
    const broker = this;
    return class FakeWebSocket {
      static OPEN = 1;

      constructor(url) {
        this.id = new URL(url).searchParams.get("id");
        this.readyState = 0;
        setImmediate(() => {
          if (this.readyState !== 0) return;
          this.readyState = 1;
          broker.peers.set(this.id, this);
          this.onopen?.();
          this.deliver({ type: "OPEN" });
        });
      }

      send(raw) { broker.relay(this, raw); }

      deliver(msg) {
        const data = JSON.stringify(msg);
        setImmediate(() => this.onmessage?.({ data }));
      }

      close() {
        this.readyState = 3;
        if (broker.peers.get(this.id) === this) broker.peers.delete(this.id);
      }
    };
  }
}

function makeCard(broker, { role, station, name }) {
  const store = new Map([["ca_role_demo-room", role]]);
  const blobs = new Map();
  const warnings = [];
  const window = new EventTarget();
  window.location = { href: "https://ha.example/" };
  window.localStorage = {
    getItem: (key) => store.get(key) ?? null,
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
  };
  const context = {
    console: { ...console, log() {}, info() {}, warn: (...args) => warnings.push(args) },
    window,
    location: window.location,
    navigator: { language: "de-DE" },
    customElements: { define() {}, get() {}, whenDefined: () => new Promise(() => {}) },
    HTMLElement: class extends EventTarget {},
    FileReader: class {
      async readAsDataURL(blob) {
        this.result = `data:;base64,${Buffer.from(await blob.arrayBuffer()).toString("base64")}`;
        this.onload();
      }
    },
    URL: Object.assign(class extends URL {}, {
      createObjectURL(blob) {
        const url = `blob:${station}-${blobs.size}`;
        blobs.set(url, blob);
        return url;
      },
    }),
    WebSocket: broker.socketClass(),
    crypto: globalThis.crypto,
    Blob, CustomEvent, Event, EventTarget, TextDecoder, TextEncoder,
    atob, btoa, clearTimeout, setTimeout,
    setInterval: () => 1,
    clearInterval() {},
  };
  vm.createContext(context);
  script.runInContext(context);

  const card = Object.create(context.card.ChatAssistantCard.prototype);
  const fields = {
    shadowRoot: null,
    _rt: null,
    _call: null,
    _isConference: false,
    _signaling: null,
    _stations: [],
    _stationId: station,
    _stationName: name,
    _roomId: "demo-room",
    _roomName: "",
    _roomClient: null,
    _directChat: { id: "room_partner", name: "Partner", room: true, direct: true },
    _chatCrypto: new context.card.CaChatE2ee(station),
    _chat: null,
    _chatReply: null,
    // Drawing is not part of this test
    _updateView() {},
    _updateChatList() {},
    _clearChatReply() {},
    _noteIncomingChat() {},
    _onRoomSignalingEvent(event) {
      if (event.event_type === "chat_message") card._receiveChatMessage(event);
    },
  };
  for (const [key, value] of Object.entries(fields)) {
    Object.defineProperty(card, key, { value, writable: true, configurable: true });
  }
  card._initChat();
  card._initRoomClient();
  return {
    card, blobs, warnings, context,
    messages: (thread = "room_partner") => card._chat._threadMessages(thread),
  };
}

async function until(check, what) {
  for (let i = 0; i < 400; i += 1) {
    if (check()) return;
    await new Promise((resolve) => setTimeout(resolve, 5));
  }
  assert.fail(`timed out: ${what}`);
}

async function connectedPair() {
  const broker = new Broker();
  const a = makeCard(broker, { role: "1", station: "station_a", name: "Tablet" });
  await until(() => broker.peers.size === 1, "first side online");
  const b = makeCard(broker, { role: "2", station: "station_b", name: "Handy" });
  await until(
    () => a.card._roomClient._partnerPublicKey && b.card._roomClient._partnerPublicKey,
    "both sides hold the partner key",
  );
  return { broker, a, b };
}

function assertClean({ broker, a, b }) {
  assert.deepEqual(a.warnings, []);
  assert.deepEqual(b.warnings, []);
  assert.equal(broker.dropped, 0);
}

test("both sides of a room receive the public key of the other, never the private one", async () => {
  const pair = await connectedPair();
  const { broker, a, b } = pair;
  const plain = (value) => JSON.parse(JSON.stringify(value));
  assert.deepEqual(
    plain(a.card._roomClient._partnerPublicKey), plain(await b.card._chatCrypto.publicKey()),
  );
  assert.deepEqual(
    plain(b.card._roomClient._partnerPublicKey), plain(await a.card._chatCrypto.publicKey()),
  );
  for (const raw of broker.traffic) {
    const { ca } = JSON.parse(raw).payload;
    if (ca.t === "CHATKEY") {
      assert.deepEqual(Object.keys(ca.p.public_key).sort(), ["crv", "kty", "x", "y"]);
    }
  }
  assertClean(pair);
});

test("text travels encrypted in both directions", async () => {
  const pair = await connectedPair();
  const { broker, a, b } = pair;
  a.card._sendChatMessage("Hallo aus dem Raum");
  await until(() => b.messages().length === 1, "text at b");
  b.card._sendChatMessage("Grüße zurück 👋");
  await until(() => a.messages().length === 2, "answer at a");

  assert.equal(b.messages()[0].text, "Hallo aus dem Raum");
  assert.equal(b.messages()[0].secure, true);
  assert.equal(b.messages()[0].isMe, false);
  assert.equal(a.messages()[1].text, "Grüße zurück 👋");
  assert.equal(a.messages()[0].failed, false);
  const wire = broker.traffic.join("");
  assert.equal(wire.includes("Hallo aus dem Raum"), false);
  assert.equal(wire.includes("zurück"), false);
  assertClean(pair);
});

test("a video and a voice message arrive in pieces and play unchanged", async () => {
  const pair = await connectedPair();
  const { broker, a, b } = pair;
  const video = Buffer.alloc(200000, "geheimes Video ");
  const voice = Buffer.alloc(30000, "geheime Stimme ");
  await a.card._sendChatMedia(new Blob([video], { type: "video/mp4" }));
  await until(() => b.messages()[0]?.media?.src || b.messages()[0]?.media?.error, "video at b");
  await b.card._sendChatMedia(
    new Blob([voice], { type: "audio/webm;codecs=opus" }), { voice: true, duration: 3 },
  );
  await until(() => a.messages()[1]?.media?.src || a.messages()[1]?.media?.error, "voice at a");

  const got = b.messages()[0].media;
  assert.equal(got.error, undefined);
  assert.equal(got.kind, "video");
  assert.equal(b.blobs.get(got.src).type, "video/mp4");
  assert.deepEqual(Buffer.from(await b.blobs.get(got.src).arrayBuffer()), video);
  const heard = a.messages()[1].media;
  assert.equal(heard.kind, "voice");
  assert.equal(heard.duration, 3);
  assert.deepEqual(Buffer.from(await a.blobs.get(heard.src).arrayBuffer()), voice);

  assert.ok(broker.traffic.some((raw) => JSON.parse(raw).payload.ca.t === "_PART"));
  const wire = broker.traffic.join("");
  assert.equal(wire.includes(video.toString("base64").slice(0, 60)), false);
  assertClean(pair);
});

test("the chat during a room call uses the same encrypted path", async () => {
  const pair = await connectedPair();
  const { broker, a, b } = pair;
  for (const side of [a, b]) {
    side.card._directChat = null;
    side.card._call = { peerId: "room_partner", peerName: "Partner", is_room: true };
  }
  a.card._sendChatMessage("Im Gespräch");
  await until(() => b.messages().length === 1, "text during the call");
  assert.equal(b.messages()[0].text, "Im Gespräch");
  assert.equal(broker.traffic.join("").includes("Im Gespräch"), false);
  assertClean(pair);
});

test("a partner who returns with a new key can be written to again", async () => {
  const { broker, a, b } = await connectedPair();
  const oldKey = a.card._roomClient._partnerPublicKey.x;
  b.card._roomClient.disconnect();
  const again = makeCard(broker, { role: "2", station: "station_c", name: "Neues Handy" });
  await until(() => a.card._roomClient._partnerPublicKey.x !== oldKey, "new key at a");
  a.card._sendChatMessage("Wieder da?");
  await until(() => again.messages().length === 1, "text at the new device");
  assert.equal(again.messages()[0].text, "Wieder da?");
  assertClean({ broker, a, b: again });
});

test("without the partner key nothing is sent and the message is marked as failed", async () => {
  const broker = new Broker();
  const a = makeCard(broker, { role: "1", station: "station_a", name: "Tablet" });
  await until(() => broker.peers.size === 1, "online");
  a.card._sendChatMessage("Niemand da");
  await until(() => a.messages()[0].failed, "failed mark");
  assert.equal(broker.traffic.some((raw) => JSON.parse(raw).payload.ca.t === "CHAT"), false);
});

test("a file that cannot be sent in the room is marked as failed", async () => {
  const { a } = await connectedPair();
  a.card._chatCrypto.seal = async () => { throw new Error("no key"); };
  await a.card._sendChatMedia(new Blob(["Ton"], { type: "audio/ogg" }));
  assert.equal(a.messages()[0].failed, true);
});

test("the room chat does not claim to be saved on Home Assistant", () => {
  const { card } = makeCard(new Broker(), { role: "1", station: "station_a", name: "Tablet" });
  const html = () => card._chatDrawerHtml({ title: "Partner", standalone: true });
  assert.match(html(), /Ende-zu-Ende verschlüsselt, nicht gespeichert/);
  assert.doesNotMatch(html(), /Auf Home Assistant gespeichert/);
  card._directChat = { id: "station_b", name: "Handy", room: false, direct: true };
  assert.match(html(), /Auf Home Assistant gespeichert/);
});

test("a room partner can only send the two known call modes", () => {
  const { context } = makeCard(new Broker(), { role: "1", station: "a", name: "A" });
  const { RoomSignalingClient } = context.card;
  const events = [];
  const client = Object.create(RoomSignalingClient.prototype);
  Object.assign(client, { _partnerPeerId: "partner", _roomId: "r", _onEvent: (event) => events.push(event) });
  const seen = (type, field, value) => {
    client._handleMessage({ type, src: "partner", payload: { [field]: value } });
    return events.pop()[field];
  };
  for (const [type, field] of [["OFFER", "call_mode"], ["ANSWER", "accepted_mode"]]) {
    assert.equal(seen(type, field, "audio"), "audio");
    for (const value of ["video", undefined, "", 'x"><b>', ["audio"], { a: 1 }]) assert.equal(seen(type, field, value), "video");
  }
});

test("older entries in the call history cannot add HTML", () => {
  const { context } = makeCard(new Broker(), { role: "1", station: "a", name: "A" });
  const bad = 'x"><b>bad</b>';
  const card = Object.create(context.card.ChatAssistantCard.prototype);
  const entry = { id: bad, timestamp: 1, peerName: bad, mode: bad, status: bad, duration: bad, summary: bad, transcriptFile: bad };
  Object.defineProperties(card, {
    _callLog: { value: null },
    _historyItems: { value: () => [entry, { ...entry, mode: "video", status: "missed" }] },
  });
  const html = card._historyTabHtml();
  assert.ok(html.includes("history-icon-circle audio") && html.includes("history-icon-circle video"));
  assert.ok(html.includes("history-badge missed"));
  assert.ok(!html.includes("<b>bad"));
});
