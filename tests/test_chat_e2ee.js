"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/chatassistant/cards/chatassistant-card.js"),
  "utf8",
);
const start = source.indexOf("function caBytesToBase64(");
const end = source.indexOf("\n/** Media a room partner sent", start);
assert.ok(start >= 0 && end > start);

function makeCrypto() {
  const store = new Map();
  const context = {
    atob,
    btoa,
    Blob,
    TextDecoder,
    TextEncoder,
    Uint8Array,
    crypto: crypto.webcrypto,
    safeGetStorage: (_key, fallback = "") => store.get(_key) ?? fallback,
    safeSetStorage: (key, value) => store.set(key, value),
    window: { localStorage: { getItem: (key) => store.get(key) ?? null } },
    caT: (text, ...args) => text.replace(/\{(\d+)\}/g, (m, i) => String(args[i] ?? m)),
  };
  vm.createContext(context);
  vm.runInContext(`${source.slice(start, end)}\nthis.CaChatE2ee = CaChatE2ee; this.tools = { CaKeyTrust, caSafetyNumber, caSdpFingerprints };`, context);
  context.CaChatE2ee.store = store;
  context.CaChatE2ee.tools = context.tools;
  return context.CaChatE2ee;
}

test("direct chat payload and file stay encrypted for the recipient", async () => {
  const CaChatE2ee = makeCrypto();
  const sender = new CaChatE2ee("station_a");
  const recipient = new CaChatE2ee("station_b");
  const recipientKey = await recipient.publicKey();
  const session = await sender.prepare({ station_b: recipientKey });
  const envelope = await sender.seal(session, {
    text: "Nur wir zwei",
    image: null,
    media: null,
  });

  assert.notEqual(JSON.stringify(envelope), expectPlainText());
  assert.equal(envelope.ciphertext.includes("Nur wir zwei"), false);

  const opened = await recipient.open(
    envelope,
    "station_b",
    await sender.publicKey(),
  );
  assert.equal(opened.payload.text, "Nur wir zwei");

  const encryptedFile = await sender.encryptBlob(session, new Blob(["secret media"]));
  const decryptedFile = await recipient.decryptBlob(
    opened.contentKey,
    encryptedFile.blob,
    encryptedFile.iv,
  );
  assert.equal(await decryptedFile.text(), "secret media");
});

test("encrypted chat refuses a changed sender key or tampering", async () => {
  const CaChatE2ee = makeCrypto();
  const sender = new CaChatE2ee("station_a");
  const recipient = new CaChatE2ee("station_b");
  const attacker = new CaChatE2ee("station_c");
  const session = await sender.prepare({ station_b: await recipient.publicKey() });
  const envelope = await sender.seal(session, { text: "Privat", media: null });

  await assert.rejects(
    recipient.open(envelope, "station_b", await attacker.publicKey()),
    /unerwartet geändert/,
  );

  envelope.ciphertext = `${envelope.ciphertext.slice(0, -2)}AA`;
  await assert.rejects(recipient.open(envelope, "station_b"), /operation/i);
});

test("both devices show the same safety number, a swapped key changes it", async () => {
  const CaChatE2ee = makeCrypto();
  const { CaKeyTrust, caSafetyNumber } = CaChatE2ee.tools;
  const digits = async (id) => CaKeyTrust.digits(await new CaChatE2ee(id).publicKey());
  const [a, b, c] = [await digits("a"), await digits("b"), await digits("c")];
  const number = caSafetyNumber(a, b);
  assert.equal(number.length, 12);
  assert.ok(number.every((group) => /^\d{5}$/.test(group)));
  assert.deepEqual([...number], [...caSafetyNumber(b, a)]);
  assert.notDeepEqual([...number], [...caSafetyNumber(a, c)]);
  // Fixed value: a new version must not change numbers that were compared.
  const zero = Buffer.alloc(32).toString("base64url");
  const hash = crypto.createHash("sha256").update("ChatAssistant chat key v1\n").update(Buffer.alloc(64)).digest();
  const expected = [0, 5, 10, 15, 20, 25]
    .map((at) => String(hash.readUIntBE(at, 5) % 100000).padStart(5, "0")).join("");
  assert.equal(await CaKeyTrust.digits({ x: zero, y: zero }), expected);
  assert.throws(() => CaKeyTrust.digits({ x: "AAAA", y: zero }), /Invalid public key/);
});

const flags = (state) => [state.changed, state.changedOwn, state.blocked].map(Number).join("");
const ticks = (state) => state.partners.map((item) => Number(item.compared)).join("");
const all = (state) => state.partners.map((item) => item.digits);

test("a changed key warns, and blocks a contact that was compared", async () => {
  const CaChatE2ee = makeCrypto();
  const key = (id) => new CaChatE2ee(id).publicKey();
  const [friend, swapped, tablet, extra] = [await key("f"), await key("m"), await key("t"), await key("e")];
  const me = new CaChatE2ee("me");
  const own = { me: await me.publicKey(), tablet };

  let state = await me.checkKeys("f", { f: friend }, own);
  assert.equal(flags(state), "000");
  assert.deepEqual([state.partners.length, state.own.map((item) => item.id).join()], [1, "tablet"]);
  assert.equal(flags(await me.checkKeys("f", { f: swapped }, own)), "100");
  assert.equal(flags(await me.checkKeys("f", { f: swapped }, own)), "100", "stays until accepted");

  state = await me.checkKeys("f", { f: friend }, own);
  me.trust.setCompared("f", state, all(state));
  assert.equal(ticks(await me.checkKeys("f", { f: friend }, own)), "1");

  // A new device of the contact: no check mark, nothing is sent.
  const added = await me.checkKeys("f", { f: friend, g: swapped }, own);
  assert.deepEqual([flags(added), ticks(added)], ["101", "00"]);
  // The same for another device of the own account.
  state = await me.checkKeys("f", { f: friend }, { ...own, extra });
  assert.deepEqual([flags(state), ticks(state)], ["011", "0"]);

  // Accepting lets messages through, the earlier comparison stays gone.
  me.acceptKeys("f", added);
  state = await me.checkKeys("f", { f: friend, g: swapped }, own);
  assert.deepEqual([flags(state), ticks(state)], ["000", "00"]);
  assert.equal(ticks(await me.checkKeys("f", { f: friend }, own)), "0");
  // The contact stays protected although it was accepted without comparing.
  assert.equal(flags(await me.checkKeys("f", { f: friend, h: extra }, own)), "101");
  // Accepted and compared in one go.
  state = await me.checkKeys("f", { f: friend, h: extra }, own);
  me.acceptKeys("f", state, [state.partners[1].digits]);
  assert.equal(ticks(await me.checkKeys("f", { f: friend, h: extra }, own)), "01");
  // Taking back the last check mark ends the protection.
  state = await me.checkKeys("f", { f: friend, h: extra }, own);
  me.trust.setCompared("f", state, []);
  assert.equal(flags(await me.checkKeys("f", { f: swapped, i: tablet }, own)), "100");
});

test("a comparison ends when the own key changes", async () => {
  const CaChatE2ee = makeCrypto();
  const friend = await new CaChatE2ee("f").publicKey();
  const me = new CaChatE2ee("me");
  const state = await me.checkKeys("f", { f: friend }, {});
  me.trust.setCompared("f", state, all(state));
  const before = CaChatE2ee.store.get("chatassistant_e2ee_me");
  CaChatE2ee.store.delete("chatassistant_e2ee_me");
  const renewed = new CaChatE2ee("me");
  assert.equal(ticks(await renewed.checkKeys("f", { f: friend }, {})), "0");
  CaChatE2ee.store.set("chatassistant_e2ee_me", before);
  assert.equal(ticks(await new CaChatE2ee("me").checkKeys("f", { f: friend }, {})), "1", "same keys again");
});

test("the first further device of the own account counts as new", async () => {
  const CaChatE2ee = makeCrypto();
  const [friend, second] = [await new CaChatE2ee("f").publicKey(), await new CaChatE2ee("s").publicKey()];
  const me = new CaChatE2ee("me");
  const own = { me: await me.publicKey() };
  // A room has no other devices and must not decide what the account has.
  await me.checkKeys("room:1", { room_partner: friend }, null);
  assert.equal(me.trust.entry("@own"), null);
  await me.checkKeys("f", { f: friend }, own);
  assert.equal(flags(await me.checkKeys("f", { f: friend }, { ...own, second })), "010");
  let state = await me.checkKeys("f", { f: friend }, own);
  me.trust.setCompared("f", state, all(state));
  state = await me.checkKeys("f", { f: friend }, { ...own, second });
  assert.deepEqual([flags(state), ticks(state)], ["011", "0"]);
  // Accepted in another chat: this one still asks, its comparison was without it.
  me.acceptKeys("g", await me.checkKeys("g", { g: friend }, { ...own, second }));
  assert.equal(flags(await me.checkKeys("g", { g: friend }, { ...own, second })), "000");
  assert.equal(flags(await me.checkKeys("f", { f: friend }, { ...own, second })), "011");
});

test("a known device that was not shown while comparing asks again", async () => {
  const CaChatE2ee = makeCrypto();
  const [phone, tablet] = [await new CaChatE2ee("p").publicKey(), await new CaChatE2ee("t").publicKey()];
  const me = new CaChatE2ee("me");
  await me.checkKeys("f", { phone, tablet }, {});
  let state = await me.checkKeys("f", { phone }, {});
  me.trust.setCompared("f", state, all(state));
  state = await me.checkKeys("f", { phone, tablet }, {});
  assert.deepEqual([flags(state), ticks(state)], ["101", "00"]);
});

test("devices that take turns are confirmed once", async () => {
  const CaChatE2ee = makeCrypto();
  const [phone, tablet] = [await new CaChatE2ee("p").publicKey(), await new CaChatE2ee("t").publicKey()];
  const me = new CaChatE2ee("me");
  let state = await me.checkKeys("f", { phone }, {});
  me.trust.setCompared("f", state, all(state));
  state = await me.checkKeys("f", { tablet }, {});
  assert.equal(flags(state), "101");
  me.acceptKeys("f", state, all(state));
  for (const keys of [{ phone }, { tablet }, { phone }, { phone, tablet }]) {
    assert.equal(flags(await me.checkKeys("f", keys, {})), "000");
  }
  // Compared one after the other, both count together.
  state = await me.checkKeys("f", { phone }, {});
  assert.equal(ticks(state), "0");
  me.trust.setCompared("f", state, all(state));
  assert.equal(ticks(await me.checkKeys("f", { phone, tablet }, {})), "11");
});

test("only the keys that were shown are accepted", async () => {
  const CaChatE2ee = makeCrypto();
  const { CaKeyTrust } = CaChatE2ee.tools;
  const key = (id) => new CaChatE2ee(id).publicKey();
  const [friend, tablet, stranger, extra] = [await key("f"), await key("t"), await key("s"), await key("e")];
  const me = new CaChatE2ee("me");
  let state = await me.checkKeys("f", { friend }, {});
  me.trust.setCompared("f", state, all(state));
  const shown = await me.checkKeys("f", { friend, tablet }, {});
  me.noteSender("f", await CaKeyTrust.digits(stranger));
  assert.equal(me.state("f").partners.at(-1).sender, true, "visible at once, without a new answer");
  me.acceptKeys("f", shown, all(shown));
  state = me.state("f");
  assert.deepEqual([flags(state), state.partners.length], ["101", 3]);
  me.acceptKeys("f", state);
  assert.equal(flags(me.state("f")), "000");
  // An answer that is no longer the newest one does not open the lock.
  const older = me.nextCheck();
  await me.checkKeys("f", { friend, tablet, extra }, {});
  const late = await me.checkKeys("f", { friend }, {}, older);
  assert.deepEqual([late.blocked, me.maySend("f", late)], [false, false]);
});

test("a full browser storage neither opens nor jams the lock", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const [friend, tablet] = [await new CaChatE2ee("f").publicKey(), await new CaChatE2ee("t").publicKey()];
  const me = new CaChatE2ee("me", "account");
  let state = await me.checkKeys("f", { friend }, {});
  const set = store.set;
  store.set = () => store;
  me.trust.setCompared("f", state, all(state));
  assert.equal(me.trust.unsaved, true);
  state = await me.checkKeys("f", { friend, tablet }, {});
  assert.equal(flags(state), "101");
  me.acceptKeys("f", state, all(state));
  state = await me.checkKeys("f", { friend, tablet }, {});
  assert.deepEqual([flags(state), ticks(state)], ["000", "11"]);
  store.set = set;
  me.trust.setCompared("f", state, all(state));
  assert.equal(me.trust.unsaved, false);
  assert.equal(ticks(await new CaChatE2ee("me", "account").checkKeys("f", { friend, tablet }, {})), "11");
});

test("a comparison stays valid when the storage can no longer be read", async () => {
  const CaChatE2ee = makeCrypto();
  const { store } = CaChatE2ee;
  const [friend, stranger] = [await new CaChatE2ee("f").publicKey(), await new CaChatE2ee("s").publicKey()];
  const me = new CaChatE2ee("me");
  const state = await me.checkKeys("f", { friend }, {});
  me.trust.setCompared("f", state, all(state));
  const { get } = store;
  for (const read of [() => { throw new Error("denied"); }, () => "{", () => "[1]"]) {
    store.get = read;
    assert.equal(ticks(await me.checkKeys("f", { friend }, {})), "1");
    assert.equal(flags(await me.checkKeys("f", { friend, stranger }, {})), "101");
    assert.equal(me.maySend("f", me.state("f")), false);
  }
  store.get = get;
});

test("deleted browser data does not come back", async () => {
  const CaChatE2ee = makeCrypto();
  const friend = await new CaChatE2ee("f").publicKey();
  const me = new CaChatE2ee("me");
  const other = new CaChatE2ee("me");
  const state = await me.checkKeys("f", { friend }, {});
  me.trust.setCompared("f", state, all(state));
  assert.equal(ticks(await other.checkKeys("f", { friend }, {})), "1");
  CaChatE2ee.store.delete("chatassistant_safety_anon_me");
  me.forgetContacts();
  await me.checkKeys("g", { friend }, {});
  assert.equal(me.trust.entry("f"), null);
  assert.equal(other.trust.entry("f"), null, "another tab forgets as well");
});

test("each Home Assistant account has its own comparisons", async () => {
  const CaChatE2ee = makeCrypto();
  const friend = await new CaChatE2ee("f").publicKey();
  const one = new CaChatE2ee("me", "account_one");
  const state = await one.checkKeys("f", { f: friend }, {});
  one.trust.setCompared("f", state, all(state));
  assert.equal(ticks(await new CaChatE2ee("me", "account_one").checkKeys("f", { f: friend }, {})), "1");
  assert.equal(ticks(await new CaChatE2ee("me", "account_two").checkKeys("f", { f: friend }, {})), "0");
});

test("a late older answer does not replace a newer warning", async () => {
  const CaChatE2ee = makeCrypto();
  const [friend, swapped] = [await new CaChatE2ee("f").publicKey(), await new CaChatE2ee("m").publicKey()];
  const me = new CaChatE2ee("me");
  await me.checkKeys("f", { f: friend }, {});
  const older = me.nextCheck();
  await me.checkKeys("f", { f: friend, g: swapped }, {});
  await me.checkKeys("f", { f: friend }, {}, older);
  assert.equal(me.state("f").changed, true);
});

test("a message from a key that was never offered is shown until it is accepted", async () => {
  const CaChatE2ee = makeCrypto();
  const { CaKeyTrust } = CaChatE2ee.tools;
  const key = (id) => new CaChatE2ee(id).publicKey();
  const [friend, stranger] = [await key("f"), await key("s")];
  const me = new CaChatE2ee("me");
  me.noteSender("f", await CaKeyTrust.digits(friend));
  assert.equal((await me.checkKeys("f", { f: friend }, {})).changed, false);
  me.noteSender("f", await CaKeyTrust.digits(stranger));
  const state = await me.checkKeys("f", { f: friend }, {});
  assert.deepEqual([state.changed, state.partners[1].sender], [true, true]);
  me.acceptKeys("f", state);
  assert.deepEqual([(await me.checkKeys("f", { f: friend }, {})).changed, me.state("f").partners.length], [false, 1]);
  // Also when the very first message comes from a key the server does not offer.
  me.noteSender("new", await CaKeyTrust.digits(stranger));
  assert.equal((await me.checkKeys("new", {}, {})).changed, true);
  assert.equal((await me.checkKeys("new", { f: friend }, {})).changed, true);
});

test("the list of known keys holds public digits only and survives damage", async () => {
  const CaChatE2ee = makeCrypto();
  const me = new CaChatE2ee("me", "account");
  const friend = await new CaChatE2ee("f").publicKey();
  await me.checkKeys("f", { f: friend }, {});
  const name = "chatassistant_safety_account_me";
  assert.match(CaChatE2ee.store.get(name), /^\[\["f",\["\d{30}"\],\[\],"",\[\],0\],\["@own",\[\],\[\],"",\[\],0\]\]$/);
  for (const broken of ["{", "[1]", "null", '[["f",3]]']) {
    CaChatE2ee.store.set(name, broken);
    assert.equal((await me.checkKeys("f", { f: friend }, {})).changed, false);
  }
  const state = await me.checkKeys("f", { f: friend }, {});
  me.trust.setCompared("f", state, all(state));
  me.trust.update("f", (entry) => { for (let i = 0; i < 250; i++) entry.known.add(String(i).padStart(30, "0")); });
  assert.equal(me.trust.entry("f").known.size, 200);
  for (let i = 0; i < 310; i++) me.trust.update(`c${i}`, () => {});
  assert.equal(ticks(await me.checkKeys("f", { f: friend }, {})), "1", "compared contacts are kept");
  assert.ok(me.trust.entry("@own"));
});

test("call fingerprints are read from every media line, in any notation", () => {
  const { caSdpFingerprints } = makeCrypto().tools;
  const line = "a=fingerprint:sha-256 AB:CD:EF";
  assert.equal(caSdpFingerprints(`v=0\r\n${line}\r\nm=video\r\n${line}\r\n`), "sha-256 AB:CD:EF");
  assert.equal(caSdpFingerprints("a=fingerprint:SHA-256 ab:cd:ef\n"), "sha-256 AB:CD:EF");
  // A second certificate in the offer has to change the number.
  assert.equal(caSdpFingerprints(`${line}\na=fingerprint:sha-256 01:02:03`), "sha-256 01:02:03\nsha-256 AB:CD:EF");
  assert.equal(caSdpFingerprints(undefined), "");
});

test("all intercom chat surfaces use the shared drawer and direct action", () => {
  assert.match(source, /data-chat="\$\{this\._escape\(targetId\)\}"/);
  assert.match(source, /_chatDrawerHtml\(\{ title: caT\('Konferenz-Chat & Medien'\)/);
  assert.match(source, /_chatDrawerHtml\(\{ title: caT\('Chat & Medien · E2EE'\)/);
  // v2.51.1: the direct chat shows only the contact name (compact header)
  assert.match(source, /_chatDrawerHtml\(\{\n\s+title: this\._directChat\.name,/);
  assert.match(source, /standalone: true/);
  // direct chats stay end-to-end encrypted
  assert.match(source, /const secure = Boolean\(target\.direct \|\| !this\._isConference\);/);
});

function expectPlainText() {
  return "Nur wir zwei";
}
